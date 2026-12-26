"""Account-scoped retrieval over saved training notes. Results quote sources and draw no conclusions."""
from collections import Counter, defaultdict
from math import log
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field, StringConstraints, field_validator, model_validator

from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.accounts.profiles import CalendarDate
from poweragent.analytics.services import Equipment, respond
from poweragent.models.runtime import ModelError, models
from poweragent.records.workout_entry import editable_set
from poweragent.search import index, wording, meanings
from poweragent.training.exercises import GENERIC, alias_key, display_name_key, exercise
from poweragent.training.periods import Input, period_rows, permitted, require_row, rows

router = APIRouter(prefix="/api/search")
Kind = Literal["workouts", "bodyweight", "measurements", "nutrition", "blocks", "phases"]
QUERY_TIMEOUT = 15
# Unrelated questions peak near 0.56 with this model on a full training log.
MEANING_FLOOR = {"nomic-embed-text": 0.57}
WORDS_NEEDED = 0.5  # Share of the query's distinctive words, weighted by rarity.
TIRED = "tiredness wording"
# A lone word such as “fatigue” compares poorly with a sentence, so this question is compared too.
TIRED_QUESTION = "When did I feel tired going into training?"
RANK_OFFSET = 60
IDENTITY = ("name", "manufacturer", "machine", "grip", "execution", "distinguishing_label")
SETUP = re.compile(
    r"\b(?:set[\s-]?up|settings?|seat|pads?|pins?|holes?|notch(?:es)?|pegs?|selector|handles?|lever|foot\s?plate|platform"
    r"|back\s?rest|height|incline|angle|degrees?|stance|attachment|cable at|position)\b", re.I)
UNORDERED_DAYS = 14


class SearchQuery(Equipment):
    sources: list[Literal["training_notes", "conversations", "memories"]] = Field(
        default_factory=lambda: ["training_notes"], min_length=1, max_length=3)
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    kinds: list[Kind] = Field(default_factory=list, max_length=6)
    exercise_id: list[UUID] = Field(default_factory=list, max_length=100)
    first: CalendarDate | None = None
    last: CalendarDate | None = None
    block_id: UUID | None = None
    phase_id: UUID | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0, le=100000)] = 0

    @field_validator("query")
    @classmethod
    def searchable(cls, value):
        if "\x00" in value or not re.search(r"\w", value):
            raise ValueError("Enter a word to search for.")
        return value

    @model_validator(mode="after")
    def ordered(self):
        if self.first and self.last and self.last < self.first:
            raise ValueError("The last date must be on or after the first.")
        return self


class RecallQuery(Input):
    exercise_id: UUID
    first: CalendarDate | None = None
    last: CalendarDate | None = None


def query_vectors(texts):
    """Embed before taking any lock. Search continues with keywords when this fails."""
    try:
        return models.embed([index.model_text(text, "query") for text in texts], timeout=QUERY_TIMEOUT), None
    except ModelError as error:
        return [], error.category


def lexemes(account, text):
    return account.db.execute("SELECT tsvector_to_array(to_tsvector('english',%s))", (text,)).fetchone()[0]


def library(account):
    """Current exercise names and aliases. Renames and new aliases apply to old notes at once."""
    fields = ",".join("e." + field for field in IDENTITY)
    return {row["id"]: row for row in rows(account, f"""
        SELECT e.id,e.revision,{fields},a.labels AS aliases,
            tsvector_to_array(to_tsvector('english',concat_ws(' ',{fields}))) AS words,
            tsvector_to_array(to_tsvector('english',array_to_string(a.labels,' '))) AS alias_words
        FROM exercises e CROSS JOIN LATERAL (
            SELECT coalesce(array_agg(label ORDER BY alias_key),ARRAY[]::text[]) AS labels
            FROM exercise_aliases WHERE (user_id,exercise_id)=(e.user_id,e.id)
        ) a WHERE e.user_id=%s
    """)}


def identity(item):
    return {"id": item["id"], **{field: item[field] for field in IDENTITY}, "aliases": item["aliases"]}


def spoken(label):
    return display_name_key(re.sub(r"[^\w\s-]", " ", label))


def named_exercises(items, query, words):
    """Exercises the search text may name. Nothing is merged or filtered on the lifter's behalf."""
    text = f" {spoken(query)} "
    exact = {}
    for item in items.values():
        names = {spoken(label) for label in (item["name"], *item["aliases"])} - {""}
        found = [name for name in names if f" {name} " in text]
        if found:
            exact[item["id"]] = max(found, key=len)
    # “Low row” inside “Arsenal low row” names only the longer one.
    exact = {key: name for key, name in exact.items()
             if not any(name != other and f" {name} " in f" {other} " for other in exact.values())}
    if exact:
        chosen, basis = list(exact), "name"
        ambiguous = max(Counter(exact.values()).values()) > 1 or any(name in GENERIC for name in exact.values())
    else:
        words = set(words)
        shared = Counter(word for item in items.values() for word in set(item["words"]) | set(item["alias_words"]))
        scores = {}
        for key, item in items.items():
            overlap = words & (set(item["words"]) | set(item["alias_words"]))
            if overlap and len(overlap) >= min(2, len(words)):
                scores[key] = round(sum(log(1 + len(items) / shared[word]) for word in overlap), 6)
        best = max(scores.values(), default=None)
        chosen, basis = [key for key, score in scores.items() if score == best], "partial"
        ambiguous = len(chosen) > 1
    chosen.sort(key=lambda key: (items[key]["name"].casefold(), str(key)))
    return {"basis": basis if chosen else None, "ambiguous": ambiguous,
            "matches": [identity(items[key]) for key in chosen]}


def conditions(account, data):
    """Turn explicit filters into SQL. Each one narrows the notes before any ranking."""
    clause, args = "", []
    if "training_notes" in data.sources:
        clause += " AND (n.kind NOT IN ('memories','conversations') OR n.kind=ANY(%s))"
    else:
        clause += " AND n.kind=ANY(%s)"
    args.append(data.sources)
    if data.kinds:
        clause += " AND n.kind=ANY(%s)"
        args.append(data.kinds)
    dates = [(data.first, data.last)]
    if data.phase_id:
        phase = require_row(period_rows(account, "phases"), data.phase_id, "Phase")
        dates.append((phase["starts_on"], phase["ends_on"]))
        clause += " AND (n.kind<>'phases' OR n.source_id=%s)"
        args.append(data.phase_id)
    if data.block_id:
        require_row(period_rows(account, "blocks"), data.block_id, "Block")
        clause += " AND n.block_id=%s"
        args.append(data.block_id)
    for first, last in dates:
        if first:
            clause += " AND coalesce(n.last_on,'infinity')>=%s"
            args.append(first)
        if last:
            clause += " AND n.first_on<=%s"
            args.append(last)
    if data.exercise_id:
        for key in data.exercise_id:
            exercise(account, key)
        clause += " AND n.exercise_id=ANY(%s)"
        args.append(data.exercise_id)
    if equipment := data.equipment():
        # Keep the pieces of equipment together on one recorded set.
        used = " AND ".join(f"s.{field}=%s" for field in equipment)
        clause += f""" AND EXISTS (SELECT FROM activity_sets s WHERE s.user_id=n.user_id
            AND s.activity_id=n.activity_id AND (n.set_id IS NULL OR s.id=n.set_id) AND {used})"""
        args.extend(equipment.values())
    return clause, args


def eligible_notes(account, data, words, embedded):
    """Read current notes in one statement. A passage of an earlier wording never joins."""
    clause, args = conditions(account, data)
    dimension = len(embedded[0]) if embedded else 0
    # The best match with either form of the question counts.
    first, second = [*map(index.vector, embedded), None, None][:2]
    return rows(account, f"""
        WITH owned AS (SELECT * FROM search_notes WHERE user_id=%s)
        SELECT n.*,p.starts,p.ends,p.similarity,r.conversation_id,m.status AS memory_status,
            ARRAY(SELECT unnest(tsvector_to_array(to_tsvector('english',n.content)))
                  INTERSECT SELECT unnest(%s::text[])) AS matched
        FROM owned n
        LEFT JOIN chat_requests r ON n.kind='conversations' AND (r.user_id,r.id)=(n.user_id,n.source_id)
        LEFT JOIN memories m ON n.kind='memories' AND (m.user_id,m.id)=(n.user_id,n.source_id)
        LEFT JOIN LATERAL (
            SELECT starts,ends,CASE WHEN vector_dims(embedding)=%s THEN greatest(
                1-(embedding <=> %s::vector),1-(embedding <=> %s::vector)) END AS similarity
            FROM search_passages WHERE (user_id,note_id,field,digest,method)=(n.user_id,n.note_id,n.field,n.digest,%s)
            ORDER BY similarity DESC NULLS LAST,starts LIMIT 1
        ) p ON n.by_meaning
        WHERE true{clause}
    """, (words, dimension, first, second, index.method(), *args))


def rank(notes, items, phrases, words, tired):
    """Combine wording and meaning by rank, because their scores share no scale."""
    patterns = [wording.phrase_pattern(phrase) for phrase in phrases]
    terms = set(words) | ({TIRED} if tired else set())
    model = models.choices["embedding"].model or ""
    floor = next((value for name, value in MEANING_FLOOR.items() if name in model), 0)
    for note in notes:
        item = items.get(note["exercise_id"])
        note["phrases"] = [pattern.search(note["content"]) for pattern in patterns]
        labels = "\n".join((item["name"], *item["aliases"])) if item else ""
        note["quoted"] = all(match or pattern.search(labels) for match, pattern in zip(note["phrases"], patterns))
        note["own"] = set(note["matched"]) | (
            {TIRED} if tired and wording.TIREDNESS.search(note["content"]) else set())
        named = set(item["words"]) | set(item["alias_words"]) if item else set()
        note["terms"] = note["own"] | (terms & named)
    if patterns:
        notes = [note for note in notes if note["quoted"]]
    seen = Counter(term for note in notes for term in note["terms"])
    weight = {term: log(1 + len(notes) / count) for term, count in seen.items()}
    total = sum(weight.values())
    # The best notes match every word that occurs anywhere. Absent words are ignored.
    for note in notes:
        note["share"] = sum(weight[term] for term in note["terms"]) / total if total else 0
        # A tiredness report answers “When did I feel worn out?” The word “feel” alone does not.
        note["by_words"] = note.get("meaning_match", False) or bool(patterns) or (TIRED in note["terms"] if tired else note["share"] >= WORDS_NEEDED)
        note["by_similarity"] = note["similarity"] is not None and note["similarity"] >= floor
    found = [note for note in notes if note["by_words"] or note["by_similarity"]]
    scores = defaultdict(float)
    orders = (("by_words", lambda note: (-note["share"], -(note["similarity"] or 0))),
              ("by_similarity", lambda note: -note["similarity"]))
    for flag, order in orders:
        for place, note in enumerate(sorted((note for note in found if note[flag]), key=order)):
            scores[note["note_id"], note["field"]] += 1 / (RANK_OFFSET + place)
    # Recent notes come first only when relevance is equal.
    found.sort(key=lambda note: str(note["note_id"]) + note["field"])
    found.sort(key=lambda note: note["first_on"], reverse=True)
    found.sort(key=lambda note: scores[note["note_id"], note["field"]], reverse=True)
    return found


def stems(account, notes):
    found = {word.lower() for note in notes for word in wording.WORD.findall(note["content"])}
    return dict(account.db.execute("""
        SELECT word,tsvector_to_array(to_tsvector('english',word)) FROM unnest(%s::text[]) word
    """, (list(found),)).fetchall())


def highlights(note, words, stemmed, tired):
    """Locate the matched words and flag the ones the surrounding wording denies."""
    text, wanted = note["content"], set(words)
    spans = {match.span() for match in note["phrases"] if match}
    spans |= {match.span() for match in wording.WORD.finditer(text) if wanted & set(stemmed[match.group().lower()])}
    if tired:
        spans |= {match.span() for match in wording.TIREDNESS.finditer(text)}
    kept = []
    for start, end in sorted(spans, key=lambda span: (span[0], -span[1])):
        if not kept or start >= kept[-1][1]:
            kept.append((start, end))
    return [{"start": start, "end": end, "text": text[start:end], "denied": wording.denied(text, start, end)}
            for start, end in kept]


def context(account, notes):
    """Read the current record around each result so a note is never shown on its own."""
    workouts = list({note["source_id"] for note in notes if note["kind"] == "workouts"})
    activities = list({note["activity_id"] for note in notes if note["activity_id"]})
    sessions = {row["id"]: row for row in rows(account, """
        SELECT w.id,w.approximate_date,w.description,w.started_at,w.ended_at,w.week,w.block_id,b.name AS block_name,
            ARRAY(SELECT day FROM program_days d WHERE (d.user_id,d.workout_id)=(w.user_id,w.id) ORDER BY day) AS days,
            EXISTS (SELECT FROM source_occurrences o
                    WHERE (o.user_id,o.workout_id)=(w.user_id,w.id) AND o.pending IS NOT NULL) AS unresolved_import
        FROM workouts w LEFT JOIN blocks b ON (b.user_id,b.id)=(w.user_id,w.block_id)
        WHERE w.user_id=%s AND w.id=ANY(%s)
    """, (workouts,))}
    return sessions, activity_sets(account, activities)


def activity_sets(account, activities):
    results = defaultdict(list)
    for row in rows(account, """
        SELECT * FROM activity_sets WHERE user_id=%s AND activity_id=ANY(%s) ORDER BY activity_id,position
    """, (activities,)):
        results[row["activity_id"]].append(editable_set(row))
    return results


BODY_DATES = {
    "bodyweight": "SELECT id,date_precision<>'exact' FROM weigh_ins WHERE user_id=%s AND id=ANY(%s)",
    "measurements": "SELECT id,approximate_date FROM circumferences WHERE user_id=%s AND id=ANY(%s)",
}


def approximate_dates(account, notes, sessions):
    found = {key: row["approximate_date"] for key, row in sessions.items()}
    for kind, query in BODY_DATES.items():
        keys = [note["source_id"] for note in notes if note["kind"] == kind]
        if keys:
            found.update(account.db.execute(query, (account.user_id, keys)).fetchall())
    return found


def present(note, items, words, stemmed, tired, sessions, sets, approximate, wordings):
    text = note["content"]
    # A stray shared word such as “feeling” is no mention of the subject.
    marks = highlights(note, words, stemmed, tired) if note["by_words"] else []
    if marks:
        start, end = marks[0]["start"], marks[0]["end"]
        if note["by_similarity"] and any(note["starts"] <= mark["start"] < note["ends"] for mark in marks):
            start, end = note["starts"], note["ends"]
    elif note["by_similarity"]:
        start, end = note["starts"], note["ends"]
    else:
        start = end = 0
    left, right = wording.excerpt(text, start, end)
    denials = {mark["denied"] for mark in marks}
    session = sessions.get(note["source_id"]) if note["kind"] == "workouts" else None
    return {
        "source": {"kind": note["kind"], "id": note["source_id"], "revision": note["revision"]},
        "conversation_id": note["conversation_id"], "status": note["memory_status"],
        "interpretation": note.get("interpretation"),
        "location": {"note_id": note["note_id"], "activity_id": note["activity_id"], "set_id": note["set_id"], "field": note["field"],
                     "start": left, "end": right},
        "date": note["first_on"], "end_date": note["last_on"] if note["kind"] in {"blocks", "phases"} else None,
        "approximate_date": approximate.get(note["source_id"], False),
        "excerpt": text[left:right], "shortened": right - left < len(text), "highlights": marks,
        # Meaning alone never shows that the lifter reported something.
        "wording": ("mixed" if len(denials) > 1 else "denied" if True in denials else "mentioned") if marks else "related",
        "matched_by": [name for name, used in (
            ("personal_meaning", note.get("meaning_match")), ("exact_phrase", any(note["phrases"])), ("words", note["by_words"] and bool(set(words) & note["own"])),
            ("tiredness_wording", TIRED in note["own"]), ("exercise", note["by_words"] and bool(note["terms"] - note["own"])),
            ("meaning", note["by_similarity"])) if used],
        "exercise": identity(items[note["exercise_id"]]) if note["exercise_id"] else None,
        "sets": sets.get(note["activity_id"], []) if note["activity_id"] else [],
        "session": {key: value for key, value in session.items() if key not in {"id", "approximate_date"}} if session else None,
        # Copied-forward cues are one remark repeated, not separate confirmations.
        "same_wording_on": sorted(day for key, day in wordings[wording.same_wording(text)] if key != note["note_id"]),
    }


def coverage(notes, embedded, failure):
    readable = [note for note in notes if note["by_meaning"]]
    ready = sum(note["starts"] is not None for note in readable)
    compared = sum(note["similarity"] is not None for note in readable)
    if not embedded:
        state = "unavailable"
    else:
        state, failure = ("complete", None) if compared == len(readable) else ("partial", "indexing")
    return {"sources": ["training_notes"], "notes_searched": len(notes),
            "meaning": {"status": state, "reason": failure, "notes": len(readable), "indexed": ready,
                        "compared": compared}}


@router.post("")
def search(data: SearchQuery, account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    phrases, remaining = wording.parse(data.query)
    tired = bool(wording.TIREDNESS.search(remaining))
    vectors = query_vectors([data.query, *([TIRED_QUESTION] if tired else [])])
    if "memories" in data.sources:
        from poweragent.chat.memory import refresh
        permitted(account, expected, lock=True)
        refresh(account)
    return read_notes(data, account, expected, vectors)


def read_notes(data, account, expected, vectors):
    """Reuse the same query embedding when rechecking sources before a Chat reply."""
    phrases, remaining = wording.parse(data.query)
    tired = bool(wording.TIREDNESS.search(remaining))
    embedded, failure = vectors
    # Hold the account lock so the notes and their surrounding records agree.
    permitted(account, expected, lock=True)
    # Every tiredness wording counts as the same term, so “fatigue” finds “tired”.
    words = lexemes(account, wording.TIREDNESS.sub(" ", remaining))
    items = library(account)
    notes = eligible_notes(account, data, words, embedded)
    meanings.annotate(account, notes, wording.WORD.findall(remaining.casefold()))
    found = rank(notes, items, phrases, words, tired)
    page = found[data.offset:data.offset + data.limit]
    stemmed = stems(account, page)
    sessions, sets = context(account, page)
    approximate = approximate_dates(account, page, sessions)
    wordings = defaultdict(list)
    for note in notes:
        wordings[wording.same_wording(note["content"])].append((note["note_id"], note["first_on"]))
    by_words = [note for note in found if note["by_words"]]
    return respond({
        "results": [present(note, items, words, stemmed, tired, sessions, sets, approximate, wordings) for note in page],
        "total": len(found), "offset": data.offset, "more": data.offset + len(page) < len(found),
        # A count of notes under a stated rule. It is never a count of how often something happened.
        "counts": {"notes_matching_words": len(by_words),
                   "sources_matching_words": len({note["source_id"] for note in by_words}),
                   "notes_related_by_meaning_only": len(found) - len(by_words)},
        "exercises": named_exercises(items, data.query, lexemes(account, data.query)),
        "coverage": {**coverage(notes, embedded, failure), "sources": data.sources},
    })


def definitely_later(one, other):
    """Whether two sessions have a known order. File order and upload time prove nothing."""
    gap = (one["logged_on"] - other["logged_on"]).days
    if one["approximate_date"] or other["approximate_date"]:
        return gap > UNORDERED_DAYS
    if gap:
        return gap > 0
    times = [row["started_at"] or row["ended_at"] for row in (one, other)]
    # A session before 4 AM may belong to the start or the end of its logged date.
    if None in times or (times[0].hour < 4) != (times[1].hour < 4):
        return False
    return times[0] > times[1]


def latest(sessions):
    """Every session that no other one is known to follow."""
    return [one for one in sessions if not any(definitely_later(other, one) for other in sessions)]


@router.post("/recall")
def recall(data: RecallQuery, account: Owner, expected: ExpectedAccount):
    """The last performance of one exercise and the last setup note, which can be different sessions."""
    permitted(account, expected, lock=True)
    exercise(account, data.exercise_id)
    activities = rows(account, """
        SELECT a.id,a.workout_id,a.position,a.notes,a.equipment,a.skipped,w.revision,w.logged_on,w.approximate_date,
            w.started_at,w.ended_at,w.description,w.block_id,b.name AS block_name
        FROM activities a JOIN workouts w ON (w.user_id,w.id)=(a.user_id,a.workout_id)
        LEFT JOIN blocks b ON (b.user_id,b.id)=(w.user_id,w.block_id)
        WHERE a.user_id=%s AND a.exercise_id=%s AND w.logged_on BETWEEN coalesce(%s,'-infinity'::date)
            AND coalesce(%s,'infinity'::date) ORDER BY w.logged_on DESC,w.id,a.position
    """, (data.exercise_id, data.first, data.last))
    results = activity_sets(account, [row["id"] for row in activities])
    sessions = {}
    for row in activities:
        session = sessions.setdefault(row["workout_id"], {
            "source": {"kind": "workouts", "id": row["workout_id"], "revision": row["revision"]}, "performed": False,
            "setup": False, "entries": [], **{key: row[key] for key in (
                "logged_on", "approximate_date", "started_at", "ended_at", "description", "block_id", "block_name")}})
        sets = results.get(row["id"], [])
        texts = [text for text in (row["notes"], row["equipment"], *(item.get("notes") for item in sets)) if text]
        session["performed"] |= not row["skipped"] and any(item.get("outcome") != "skipped" for item in sets)
        session["setup"] |= any(SETUP.search(text) for text in texts)
        session["entries"].append({"activity_id": row["id"], "notes": row["notes"], "equipment": row["equipment"],
                                   "skipped": row["skipped"], "sets": sets})
    performed = latest([row for row in sessions.values() if row["performed"]])
    setups = latest([row for row in sessions.values() if row["setup"]])
    recorded = {row["source"]["id"] for row in setups}
    pins = rows(account, """SELECT id,revision,statement,discussed FROM memories
        WHERE user_id=%s AND kind='pin' AND exercise_id=%s""", (data.exercise_id,))
    return respond({
        "preferred": pins[0] if pins else None,
        "exercise": identity(library(account)[data.exercise_id]), "sessions": len(sessions),
        "last_performed": performed, "last_performed_order_unclear": len(performed) > 1,
        "last_setup": setups, "last_setup_order_unclear": len(setups) > 1,
        # Later sessions that say nothing about setup leave it unrecorded, not unchanged.
        "setup_unrecorded_since": sorted({row["logged_on"] for row in performed if row["source"]["id"] not in recorded})
        if setups else [],
    })
