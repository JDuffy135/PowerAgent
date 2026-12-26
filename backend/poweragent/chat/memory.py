"""Owner-scoped memory and provenance. Callers hold the account lock."""
from datetime import date
from hashlib import sha256
import json
import re
from uuid import UUID

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from poweragent.search import services as search
from poweragent.training.exercises import preferences
from poweragent.training.periods import period_rows, rows


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def version(account, plan, links):
    """Watch membership, including newly qualifying rows, not just former winners.
    No prompts, embeddings or generated analysis are needed to check a revision.
    """
    filters = plan.get("filters", {})
    ids = {UUID(link["id"]) for link in links}
    exercises = [UUID(key) for key in filters.get("exercise_id", [])]
    watch = []
    periods = filters.get("period", [])
    blocks = {str(p["id"]): p for kind in ("blocks", "phases") for p in period_rows(account, kind)}
    for spec in periods or [""]:
        first, last = filters.get("first"), filters.get("last", plan["anchor"])
        block = filters.get("block_id")
        if spec:
            kind, key = spec.split(":")
            if kind in ("phase", "block"):
                block = key if kind == "block" else None
                period = blocks.get(key)
                if not period:
                    return None
                first, last = period["starts_on"], period["ends_on"] or date.today()
                watch.append(period["revision"])
            else:
                first, last = kind, key
        if slots := plan.get("slots"):
            history = rows(account, """SELECT slot,exercise_id,effective_on::text FROM competition_preferences
                WHERE user_id=%s AND slot=ANY(%s) AND effective_on<=%s ORDER BY slot,effective_on""", (slots, last))
            watch.append(history)
            exercises = list({x["exercise_id"] for x in history})
        if plan["tool"] not in ("notes", "source") and not plan.get("source"):
            watch.append(rows(account, """SELECT DISTINCT w.id,w.revision FROM workouts w
                JOIN activities a ON (a.user_id,a.workout_id)=(w.user_id,w.id)
                WHERE w.user_id=%s AND w.logged_on BETWEEN coalesce(%s,'-infinity'::date) AND %s
                AND (%s::uuid IS NULL OR w.block_id=%s)
                AND (%s OR a.exercise_id=ANY(%s)) ORDER BY w.id""",
                (first, last, block, block, not exercises, exercises)))
            watch.append(rows(account, """SELECT e.id,e.revision,s.setting,s.effective_on::text,s.value
                FROM exercises e LEFT JOIN exercise_settings s ON (s.user_id,s.exercise_id)=(e.user_id,e.id)
                WHERE e.user_id=%s AND e.id=ANY(%s) AND s.effective_on<=%s ORDER BY 1,3,4""", (exercises, last)))
        if plan["tool"] == "compare" or plan.get("extra") == "body":
            for table in ("weigh_ins", "nutrition"):
                watch.append(rows(account, f"""SELECT id,revision FROM {table} WHERE user_id=%s AND
                    logged_on BETWEEN coalesce(%s,'-infinity'::date) AND %s ORDER BY id""", (first, last)))
    if plan["tool"] == "notes" or plan.get("extra") == "notes":
        watch.append(rows(account, """SELECT id,revision FROM memories WHERE user_id=%s AND
            ((kind='correction' AND note_id=ANY(%s)) OR (kind='meaning' AND
            (exercise_id IS NULL OR %s OR exercise_id=ANY(%s)))) ORDER BY id""",
            ([UUID(s["note_id"]) for s in links if s.get("note_id")], not exercises, exercises)))
    for table in ("workouts", "weigh_ins", "nutrition", "circumferences", "blocks", "phases", "memories"):
        watch.append(rows(account, f"SELECT id,revision FROM {table} WHERE user_id=%s AND id=ANY(%s) ORDER BY id",
                          (list(ids),)))
    return digest(watch)


def links_for(reply):
    return list({(s["kind"], s["id"], s.get("set_id"), s.get("activity_id")): s
                 for line in reply["lines"] + reply["evidence"] for s in line["sources"]
                 if s["kind"] not in ("memories", "conversations")}.values())


def refresh(account):
    account.db.execute("""UPDATE memories m SET status='needs_review'
        WHERE user_id=%s AND kind='correction' AND status='active' AND NOT EXISTS (
            SELECT FROM training_notes n WHERE (n.user_id,n.note_id,n.field)=(m.user_id,m.note_id,m.field)
            AND n.digest::text=m.evidence_version)""", (account.user_id,))
    for item in rows(account, """SELECT id,scope,evidence,evidence_version FROM memories
            WHERE user_id=%s AND status='active' AND kind='interpretation'"""):
        if not item["evidence_version"] or version(account, item["scope"], item["evidence"]) != item["evidence_version"]:
            account.db.execute("UPDATE memories SET status='needs_review' WHERE user_id=%s AND id=%s",
                               (account.user_id, item["id"]))


def memories(account):
    refresh(account)
    return rows(account, """SELECT m.*,e.name AS exercise,
        coalesce((SELECT jsonb_agg(jsonb_build_object('id',r.id,'kind','conversations','date',r.anchor,
                    'conversation_id',r.conversation_id) ORDER BY r.submitted)
            FROM memory_support s JOIN chat_requests r ON (r.user_id,r.id)=(s.user_id,s.request_id)
            WHERE (s.user_id,s.memory_id)=(m.user_id,m.id)),'[]') AS messages
        FROM memories m LEFT JOIN exercises e ON (e.user_id,e.id)=(m.user_id,m.exercise_id)
        WHERE m.user_id=%s ORDER BY m.discussed DESC,m.id""")


def get(account, key):
    result = rows(account, "SELECT * FROM memories WHERE user_id=%s AND id=%s", (key,))
    if not result:
        raise HTTPException(404, "Memory unavailable.")
    return result[0]


def exclude(account, keys, *, remove=False):
    """Propagate through quoted answers. Forget keeps readable turns.
    Deletion also retires derived replies so a quoted copy cannot outlive its source.
    """
    affected = rows(account, """WITH RECURSIVE chain AS (
        SELECT id FROM chat_requests WHERE user_id=%s AND (id=ANY(%s) OR dependencies && %s::uuid[])
        UNION SELECT r.id FROM chain c JOIN chat_requests r ON c.id=ANY(r.dependencies) WHERE r.user_id=%s)
        SELECT id FROM chain""", (keys, keys, account.user_id))
    ids = [x["id"] for x in affected]
    if not ids:
        return
    clear = "reply=NULL,status='outdated'" if remove else "status=CASE WHEN status='active' THEN 'stopped' ELSE status END"
    account.db.execute(f"UPDATE chat_requests SET excluded=true,{clear} WHERE user_id=%s AND id=ANY(%s)",
                       (account.user_id, ids))
    account.db.execute("DELETE FROM search_passages WHERE user_id=%s AND request_id=ANY(%s)",
                       (account.user_id, ids))


def suppress(account, key):
    support = rows(account, "SELECT request_id FROM memory_support WHERE user_id=%s AND memory_id=%s", (key,))
    exclude(account, [key, *(x["request_id"] for x in support)])


# Words that make a commitment about training, food or recovery. Library names count too.
TRAINING = re.compile(r"""\b(?:train\w*|workouts?|lift(?:s|ing)?|sets?|reps?|rpe|rir|volume|intensity|frequency|deload\w*|blocks?|phases?
    |cutting|bulk\w*|peaking|(?:a|the|my|next|this)\ meet|compet\w*|program\w*|split|warm[- ]?ups?|backdowns?|singles?|doubles?|triples?
    |accessor\w*|hypertrophy|strength|cardio|running|runs|bik(?:e|ing)|cycling|rides?|rows?|rowing|stretch\w*|mobility|rest\ days?
    |sleep\ (?:more|earlier|at\ least)|protein|carb\w*|calories|kcal|macros?|eat(?:ing)?|diet\w*|creatine|body\ ?weight|bench\w*
    |squat\w*|deadlift\w*|press\w*|curls?|pull\w*|push\w*|dips?|chin\w*|lunges?|extensions?|raises?|fl(?:y|ies|yes)|holds?|hangs?|planks?
    |grip|stance|sumo|conventional|(?:high|low)[- ]bar|paus\w*|tempo|belt\w*|straps?|wraps?|sleeves|dumbbells?|barbells?|cables?|machines?
    |technique|brac(?:e|ing)|exercises?|\d+(?:\.\d+)?\ ?(?:kgs?|lbs?|pounds))\b""", re.I | re.X)
# Using the app or asking to see something is a request, even when it names a lift.
REQUEST = re.compile(r"^(?:(?:yes|ok|okay)[,!.] )?(?:i(?:'ll| will| plan to|'m going to| am going to|'d)|i like to)(?: just| also)? "
                     r"(?:check|see|know|hear|look|view|ask|log|enter|upload|import|send|show|tell|let|get back|come back|be back|"
                     r"read|review|compare|find|understand|think|wait)\b|^i like (?:how|that|this|these|those|your|it)\b", re.I)


def classify(account, text):
    """Recognize a preference or a training commitment. An ordinary remark stays an ordinary message."""
    kind = wording_kind(text)
    if not kind or REQUEST.match(text.strip().replace("’", "'")):
        return
    explicit = kind == "preference" and not re.match(r"i (?:like|favor)\b", text.strip(), re.I)
    if explicit or TRAINING.search(text) or named(account, text):
        return kind


def wording_kind(text):
    # Accept first-person commitments only. Quoting, wondering and trying
    # to recall an earlier choice never add another source of support.
    text = text.strip().lower().replace("’", "'")
    if re.search(r'''[?"“”]|\b(maybe|might|possibly|perhaps|if|considering|thinking|unsure|probably|could|should|tentatively|consider|think about|wondering|not sure)\b''', text):
        return
    if re.match(r"^(?:i (?:prefer|like|favor|prioritize|want to prioritize)|my (?:priority|preference|goal) is) .+", text):
        return "preference"
    if re.match(r"^(?:i(?:'m| am) (?:dropping|stopping|abandoning|no longer)|i (?:stopped|abandoned|won't|decided against)) .+", text):
        return "abandon"
    if re.match(r"^(?:(?:yes|ok|okay)[,!.] )?(?:i(?:'ll| will| decided to|'ve decided to| have decided to| plan to| choose to|'m going to| am going to)) .+", text):
        return "decision"


def named(account, text):
    items = search.library(account)
    found = search.named_exercises(items, text, search.lexemes(account, text))
    matches = found["matches"]
    if not matches:
        words = set(search.lexemes(account, text))
        # A single distinctive accessory noun can resolve a plural or short form.
        matches = [x for x in items.values() if words.intersection(x["words"]) - {"press", "row", "bar", "leg"}]
    if len(matches) > 1:
        # A named target lift is not the accessory being adopted.
        accessory = [x for x in matches if not re.search(r"\b(bench|squat|deadlift)\b", x["name"], re.I)]
        if len(accessory) == 1:
            return accessory[0]["id"]
    if len(matches) == 1:
        return matches[0]["id"]
    slots = [p["id"] for p in preferences(account, date.today()) if re.search(r"\b"+p["slot"]+r"\b", text, re.I)]
    return slots[0] if len(slots) == 1 and not matches else None


def support(account, key, request):
    account.db.execute("INSERT INTO memory_support VALUES (%s,%s,%s)", (account.user_id, key, request))


def capture(account, request, text, anchor, kind):
    exercise = named(account, text)
    if kind == "abandon":
        if exercise:
            account.db.execute("""UPDATE memories SET status='historical' WHERE user_id=%s
                AND exercise_id=%s AND kind='decision' AND status='active'""", (account.user_id, exercise))
        return exercise
    same = rows(account, """SELECT id FROM memories WHERE user_id=%s AND kind=%s AND statement=%s
        AND exercise_id IS NOT DISTINCT FROM %s AND status='active' AND origin='Lifter'""", (kind, text, exercise))
    if same:
        key = same[0]["id"]
    else:
        key, = account.db.execute("""INSERT INTO memories(user_id,kind,statement,origin,exercise_id,discussed)
            VALUES (%s,%s,%s,'Lifter',%s,%s) RETURNING id""", (account.user_id, kind, text, exercise, anchor)).fetchone()
    support(account, key, request)
    return exercise


def clarify(account, previous, request, text):
    """An explicit explanation can refer to exactly one previously cited note.
    Ambiguity or changed wording requires a new selection in Search."""
    match = re.match(r"^(?:that note meant|by that i meant|i meant)\s+(.+)", text, re.I | re.S)
    if not match or "?" in text:
        return None
    links = []
    if previous and not previous["excluded"] and previous["reply"]:
        links = [s for s in links_for(previous["reply"]) if s.get("note_id")]
    if len(links) != 1:
        return False
    link = links[0]
    found = rows(account, """SELECT * FROM training_notes WHERE user_id=%s AND note_id=%s
                 AND field=%s AND revision=%s""", (UUID(link["note_id"]), link["field"], link["revision"]))
    if not found:
        return False
    note = found[0]
    wording = note["content"][link["start"]:link["end"]]
    key = account.db.execute("""INSERT INTO memories(user_id,kind,statement,origin,wording,exercise_id,
        note_id,field,evidence,evidence_version) VALUES (%s,'correction',%s,'Lifter',%s,%s,%s,%s,%s,%s)
        ON CONFLICT DO NOTHING RETURNING id""", (account.user_id, match[1], wording, note["exercise_id"],
        note["note_id"], note["field"], Jsonb([link]), str(note["digest"]))).fetchone()
    if not key:
        return False
    support(account, key[0], request)
    return True
