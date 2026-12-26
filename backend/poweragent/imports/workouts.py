"""Parse workout occurrences while retaining unresolved source positions."""
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
import re

from poweragent.imports import effort
from poweragent.imports.text import NUMBER, WEIGHT_UNIT, date_prefix, measure, normalized_key, weight_unit

REPS = re.compile(r"^(?:reps?|results?|sets?)\s*:\s*(.*)$", re.I)
NOTES = re.compile(r"^(?:notes?|comments?)\s*:\s*(.*)$", re.I)
TIME = re.compile(r"^(?:time|duration|elapsed)\s*:\s*(.*)$", re.I)
DISTANCE = re.compile(r"^distance\s*:\s*(.*)$", re.I)
TITLE = re.compile(r"^(?:exercise|movement|activity|workout)\s*:\s*(.*)$", re.I)
GROUP = re.compile(r"^(superset|circuit|ss)\s*[:–-]\s*(.*)$", re.I)
END_GROUP = re.compile(r"^end\s+(?:superset|circuit|group)\b", re.I)
LOAD = re.compile(
    rf"^(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT}|[A-Za-z]+?(?=\s*[x×]\s*\d)|[A-Za-z]+$)?"
    r"(?:\s*(?P<meaning>per hand|per side|added|assistance|total))?"
    r"(?:\s*[x×]+\s*(?P<count>\d{1,3}))?\s*(?P<variant>deficit|spoto|paused)?$", re.I)
BODY_MOVEMENT = re.compile(r"\b(?:pull[- ]?ups?|chin[- ]?ups?|dips?|dead(?:[- ]arm)?[- ]hangs?|planks?)\b", re.I)
FIXED = re.compile(r"\bfinger extensions?\b|\bfixed(?: resistance)?\b", re.I)
BARBELL = re.compile(r"\b(?:bench|squats?|deadlifts?)\b", re.I)
CARDIO_NAME = re.compile(r"\b(bike|biking|cycling|ride|running|run|walk(?:ing)?|shoveling|rowing|cardio)\b", re.I)
DETAIL = re.compile(r"^(?:start(?:ed)?|end(?:ed)?)(?: time)?\s*:\s*(.+)$", re.I)
CLOCK_TIME = re.compile(r"^(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?:\s*[ap]m)?$", re.I)
DURATION = re.compile(rf"^(?P<approx>[~≈])?\s*(?:(?P<clock>\d{{1,3}}:[0-5]\d(?::[0-5]\d(?:\.\d+)?)?)"
                      rf"|(?P<amount>{NUMBER})\s*(?P<unit>secs?|seconds?|s|mins?|minutes?|m|h|hrs?|hours?))$", re.I)
DISTANCE_VALUE = re.compile(rf"^(?P<approx>[~≈])?\s*(?P<amount>{NUMBER})\s*(?P<unit>mi|miles?|km|kilometers?|m|meters?)$", re.I)
EMPTY = {"", "n/a", "na", "unknown", "-", "?", "??", "???"}
TIMED = re.compile(rf"^[~≈]?\s*{NUMBER}\s*(?:s|secs?|seconds?)$", re.I)
PAIR = re.compile(r"\s*\+\s*|\s+[/&]\s+|\s+SS\s+", re.I)
RESULT = re.compile(rf"^(?P<reps>{NUMBER})(?:\s*\+\s*\d+)?$")
NA_SAFE = re.compile(r"N/A", re.I)
SUBSTITUTE = re.compile(rf"(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT})\s*(?:for|[x×])\s*"
                        r"(?P<reps>\d{1,3}(?:(?:\s*,\s*and\s+|\s*,\s*|\s+and\s+)\d{1,3})*)\b(?!\s*(?:kg|lb|sec|min))", re.I)
ORDINALS = {word: n for n, words in enumerate((("first", "1st"), ("second", "2nd"), ("third", "3rd"),
                                               ("fourth", "4th"), ("fifth", "5th"), ("sixth", "6th")), 1) for word in words}
SET_NAMED = re.compile(r"\b(?:(?P<nth>\d+)(?:st|nd|rd|th)|(?P<word>last|first|second|third|fourth|fifth|sixth)) set\b", re.I)
# "The third set was really 33" states another load. A rep count or a rating after the number doesn't.
SET_LOAD = re.compile(rf"\bset\b[^\d,.;]*?\b(?:was|used|at|with|had)\b[^\d,.;]*?(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT})?"
                      r"(?!\w|\.\d|\s*(?:reps?|rir|rpe|s|secs?|seconds?|min)\b)[\s.]*$", re.I)


# A heading can open with its block, then its program week and day, then the clock times.
PROGRAM = re.compile(r"^(?P<block>.*?)[\s,:-]*\bw(?P<week>\d{1,3})\s*d(?P<days>\d{1,3}(?:\s*[-,/&+]\s*\d{1,3})*)", re.I)
BLOCK = re.compile(r"^(?P<block>[a-z]+\s+block(?:\s*\d+)?|block\s*\d+)\b[\s,:-]*", re.I)
TIMES = re.compile(r"\s*@\s*(?P<times>(?:~?\s*\d{1,2}:\d{2}|\?+|N/A).*)$", re.I)
CLOCK = re.compile(r"(?P<approx>~)?\s*(?P<time>\d{1,2}:\d{2})\s*(?P<half>[ap]m)?\s*(?P<doubt>\?)?", re.I)


@dataclass
class Occurrence:
    heading: object
    title: str
    loads: str = ""
    detail: str | None = None
    members: list = field(default_factory=list)
    reps: str | None = None
    duration: str | None = None
    distance: str | None = None
    notes: str = ""
    sources: dict = field(default_factory=dict)
    group: str | None = None
    group_kind: str | None = None
    # A following line could not be read, so a missing result is not proof that none was recorded.
    unread: bool = False
    continuations: list = field(default_factory=list)
    # Ratings on a line of their own, kept with the notes.
    ratings: list = field(default_factory=list)

    @property
    def remarks(self):
        return "\n".join(filter(None, [self.notes, *(source.text for source in self.ratings)]))

    def field(self, name, value, source):
        setattr(self, name, value)
        self.sources[name] = source


@dataclass
class Session:
    record: dict
    source: object
    occurrences: list = field(default_factory=list)


def split_members(value):
    """Split a heading into exercises, each with the load written beside it."""
    masked, depth = [], 0
    for char in value:
        depth -= char == ")" and depth > 0
        masked.append("\0" if depth else char)
        depth += char == "("
    masked = "".join(masked)
    members, start = [], 0
    for end, following in [match.span() for match in PAIR.finditer(masked)] + [(len(value), None)]:
        members.append(member(value[start:end].strip(), masked[start:end].strip()))
        start = following
    return members


def readable(loads):
    return bool(tokens := load_tokens(loads)) and all(parse_load(token)[0]["kind"] != "unresolved" for token in tokens)


def member(text, masked):
    """Return the exercise name, its loads and any descriptive text in parentheses."""
    opened = masked.rfind("(")
    if opened > 0 and re.fullmatch(r"\(\0*\)?", masked[opened:]):
        name = text[:opened].strip()
        content = text[opened + 1:].removesuffix(")").strip()
        if not content.strip("?. "):
            return name, "", None
        if CARDIO_NAME.search(name) and not readable(content):
            return name, "", content
        if re.search(r"\d|\b(?:band|fixed|bodyweight|level)\b", content, re.I):
            return name, content, None
    elif match := re.fullmatch(r"([^:]+):\s*(.+)", text):
        if readable(match[2]):
            return match[1].strip(), match[2], None
    return text, "", None


def header(source, next_item):
    value = source.text
    titled = TITLE.match(value)
    if titled:
        value = titled[1]
    members = split_members(value)
    # Prose can contain parentheses and colons. Without results below it, require loads that read as loads.
    if not titled and not any(readable(loads) for _, loads, _ in members) and (next_item is None or not (
            REPS.match(next_item.text) or TIME.match(next_item.text) or DISTANCE.match(next_item.text))):
        return None
    if len(members) == 1:
        name, loads, detail = members[0]
        return dict(title=name, loads=loads, detail=detail, members=members)
    return dict(title=" / ".join(name for name, _, _ in members), members=members)


def unread_field(value, occurrence, following):
    """A label with bare numbers right after a loaded heading can be a result in other words, not an exercise."""
    return bool(not occurrence.sources and any(loads for _, loads, _ in occurrence.members)
                and "(" in occurrence.heading.text and re.fullmatch(rf"[^:(]+:\s*{NUMBER}(?:\s*,\s*{NUMBER})*,?", value)
                and not (following and (REPS.match(following.text) or TIME.match(following.text)
                                        or DISTANCE.match(following.text))))


def clock_times(text):
    """Keep exact clock times. Approximate or doubtful ones stay in the source heading only."""
    first, *rest = re.split(r"\s+to\s+|(?<=m)\s+(?=\d)", text.strip(" )"), maxsplit=1, flags=re.I)
    result = {}
    for key, part in zip(("start_time", "end_time"), (first, *rest)):
        match = CLOCK.match(part)
        if match and match["half"] and not match["approx"] and not match["doubt"] and CLOCK_TIME.fullmatch(
                value := f'{match["time"]} {match["half"].upper()}'):
            result[key] = value
    return result


def session_heading(rest):
    """Separate the description, program labels and clock times of a dated heading."""
    text = rest.strip()
    if text.startswith("("):
        text = text[1:].removesuffix(")").strip()
    times = {}
    if match := TIMES.search(text):
        times, text = clock_times(match["times"]), text[:match.start()].strip()
    block = week = None
    days = []
    description = text
    if program := PROGRAM.match(text):
        block, week = program["block"].strip() or None, int(program["week"])
        numbers = [int(n) for n in re.findall(r"\d+", program["days"])]
        days = list(range(numbers[0], numbers[1] + 1)) if (
            "-" in program["days"] and len(numbers) == 2 and numbers[0] < numbers[1] <= numbers[0] + 6) else numbers
        description = text[program.end("block"):].strip(" ,:-") if block else text
    else:
        if match := BLOCK.match(text) or re.search(r"\b(?P<block>(?:[\w-]+\s+)?block\s*\d+)", text, re.I):
            block = match["block"]
            if match.start() == 0:
                description = text[match.end():].strip()
        if match := re.search(r"\b(?:w(?:eek)?\s*)(\d{1,3})\b", text, re.I):
            week = int(match[1])
        if match := re.search(r"\b(?:days?|d)\s*(\d{1,3}(?:\s*[,/&+]\s*\d{1,3})*)", text, re.I):
            days = [int(day) for day in re.findall(r"\d+", match[1])]
    unassigned = bool(re.search(r"\bunprogrammed\b|\bunassigned\b", text, re.I))
    if unassigned:
        block, week, days, description = None, None, [], text
    return dict(label=(description or text or "Workout")[:160], block_label=block, week=week, days=days,
                unassigned=unassigned, **times)


def sessions_from_source(preview, items):
    sessions = []
    session = occurrence = group = None
    for i, source in enumerate(items):
        if source.disposition != "unrecognized":
            if source.disposition == "outside":
                session = occurrence = group = None
            continue
        value = source.text
        dated, rest = date_prefix(value, source.year)
        if dated is not None:
            record = {"id": source.id, "sources": [source.id], "notes": [], "activities": [],
                      **dated, **session_heading(rest)}
            if source.inferred:
                record["year_inferred"] = True
            if source.date_check:
                record["date_check"] = source.date_check
            session = Session(record, source)
            sessions.append(session)
            occurrence = group = None
            source.disposition = "parsed"
            if not dated["logged_on"] or dated["date_precision"] == "approximate" or source.date_check:
                preview.ask("workout_date", "Confirm the workout date.", source, record=source.id)
            if CARDIO_NAME.search(rest):
                occurrence = Occurrence(source, record["label"])
                session.occurrences.append(occurrence)
            continue
        if (match := GROUP.match(value)) and session:
            name = "circuit" if match[1].casefold() == "circuit" else "superset"
            members = split_members(match[2]) if match[2] else []
            if len(members) > 1:
                occurrence = Occurrence(source, " / ".join(title for title, _, _ in members), members=members,
                                        group=source.id, group_kind=name)
                session.occurrences.append(occurrence)
                group = None
            else:
                group = (source.id, name)
                occurrence = None
            source.disposition = "parsed"
            session.record["sources"].append(source.id)
            continue
        if END_GROUP.match(value) and group:
            group = occurrence = None
            source.disposition, source.reason = "omitted", "End of exercise group"
            continue
        if (match := DETAIL.match(value)) and session:
            if CLOCK_TIME.fullmatch(match[1]):
                session.record["start_time" if value.lower().startswith("start") else "end_time"] = match[1]
                session.record["sources"].append(source.id)
                source.disposition = "parsed"
            else:
                preview.ask("clock_time", "Confirm the recorded time of day.", source, record=session.source.id)
            continue
        field = next(((name, match[1]) for name, pattern in
                      (("reps", REPS), ("duration", TIME), ("distance", DISTANCE), ("notes", NOTES))
                      if (match := pattern.match(value))), None)
        if field:
            name, content = field
            if occurrence:
                if name in occurrence.sources:
                    preview.ask("repeated_field", "Review the additional value for this exercise.", source,
                                record=session.source.id, related=(occurrence.sources[name],))
                else:
                    occurrence.field(name, content, source)
                    source.disposition = "parsed"
            elif name == "notes" and session:
                session.record["notes"].append(content)
                session.record["sources"].append(source.id)
                source.disposition = "parsed"
            continue
        if session and (effort.FIELD.match(value) or occurrence and any(p.search(value) for _, p in effort.MENTIONS)
                        and not (SET_LOAD.search(value) or header(source, None))):
            source.disposition = "parsed"
            if occurrence:
                occurrence.ratings.append(source)
            else:
                session.record["notes"].append(value)
                session.record["sources"].append(source.id)
            continue
        following = items[i + 1] if i + 1 < len(items) else None
        heading = header(source, following)
        if heading and occurrence and unread_field(value, occurrence, following):
            heading = None
        if not heading:
            if session and occurrence and (LOAD.fullmatch(value) or SET_NAMED.search(value)):
                preview.ask("continuation", "Review this possible correction to the preceding set.", source,
                            record=session.source.id, related=(occurrence.heading,))
                occurrence.continuations.append((preview.questions[-1], value))
            elif occurrence and not occurrence.sources:
                occurrence.unread = True
            continue
        if session is None:
            session = Session({"id": source.id, "label": "Undated workout", "logged_on": None,
                               "date_precision": None, "sources": [], "notes": [], "activities": []}, source)
            sessions.append(session)
            preview.ask("workout_date", "Provide the date of this workout.", source, record=source.id)
        elif source.disposition != "review":
            source.disposition = "parsed"
        occurrence = Occurrence(source, **heading, group=group[0] if group else None,
                                group_kind=group[1] if group else None)
        session.occurrences.append(occurrence)
    return sessions


def plain(value):
    """Drop a trailing comment, such as the number of loops ridden."""
    return re.sub(r"\s*\([^()]*\)?\s*$", "", value).strip()


def quantity(duration, distance=False):
    if duration is None or duration.casefold().strip() in EMPTY:
        return None
    duration = plain(duration)
    if not (match := (DISTANCE_VALUE if distance else DURATION).fullmatch(duration)):
        return None
    if distance:
        unit = match["unit"].lower()
        unit = "km" if unit.startswith("k") else "mi" if unit.startswith("mi") else "m"
        return measure(match["amount"], unit, approximate=bool(match["approx"]))
    if match["clock"]:
        seconds = sum(Decimal(chunk) * 60 ** i for i, chunk in enumerate(reversed(match["clock"].split(":"))))
    else:
        unit = match["unit"].lower()
        seconds = Decimal(match["amount"]) * (3600 if unit.startswith("h") else 60 if unit.startswith("m") else 1)
    return measure(str(seconds), "s", approximate=bool(match["approx"])) | {"original": duration}


def load_tokens(loads):
    # Parenthetical conversions do not create a load or result position.
    clean = re.sub(r"\s*\([^()]*(?:\)|$)", "", loads)
    return [value.strip() for value in clean.split(",") if value.strip()]


def parse_load(value):
    if match := LOAD.fullmatch(value):
        unit = match["unit"]
        count = int(match["count"] or 1)
        result = {"value": match["value"], "unit": weight_unit(unit) if unit and re.fullmatch(WEIGHT_UNIT, unit, re.I) else None,
                  "malformed_unit": unit if unit and not re.fullmatch(WEIGHT_UNIT, unit, re.I) else None,
                  "kind": "weight", "meaning": match["meaning"], "variant": match["variant"],
                  "original": value}
        return result, count
    if re.fullmatch(r"(?:level\s+\d+|.*\bband\b)", value, re.I):
        return {"kind": "setting", "label": value}, 0
    if re.fullmatch(r"(?:fixed(?: resistance)?|bodyweight|bw)", value, re.I):
        return {"kind": "fixed" if value.lower().startswith("fixed") else "bodyweight"}, 0
    return {"kind": "unresolved", "original": value}, 1


def observed_units(sessions):
    units = defaultdict(set)
    for session in sessions:
        for item in session.occurrences:
            for title, loads, _ in item.members:
                for token in load_tokens(loads):
                    data, _ = parse_load(token)
                    if data.get("unit"):
                        units[normalized_key(title)].add(data["unit"])
    return units


def resolve_loads(preview, source, title, entries, notes, workout, environment, *, member=1, first=0):
    preferences, observed, override, default = environment
    key = normalized_key(title)
    explicit = {load["unit"] for load, _ in entries if load.get("unit")}
    if not explicit and re.search(r"\b(?:is|was|used|in)\s+\d+(?:\.\d+)?\s*kg\b", notes, re.I):
        if not re.search(r"\b(?:last week|last time|previous|plate|plates|instead)\b", notes, re.I):
            explicit = {"kg"}
    result = []
    for slot, (entry, count) in enumerate(entries, first):
        data = dict(entry, slot=slot)
        if data["kind"] == "weight":
            meaning = data["meaning"]
            data["meaning"] = (meaning.lower().replace(" ", "_") if meaning else
                               "assistance" if re.search(r"\bassisted\b", title, re.I) else
                               "added" if BODY_MOVEMENT.search(title) else "total")
            if data["unit"]:
                data["basis"] = "explicit"
            elif source.unit and re.fullmatch(WEIGHT_UNIT, source.unit, re.I) and not data["malformed_unit"]:
                data.update(unit=weight_unit(source.unit), basis="section")
            else:
                configured = preferences.get(key)
                contextual = next(iter(explicit)) if len(explicit) == 1 else None
                if configured in {"fixed", "setting", "bodyweight"}:
                    configured = None
                fallback = configured or override or default
                conflict = len(explicit) > 1 or (observed[key] and fallback not in observed[key] and not configured)
                # Barbell lifts change units between sessions. A machine usually keeps one.
                suggestion = contextual or (next(iter(observed[key])) if len(observed[key]) == 1
                                            and not BARBELL.search(title) else None)
                if data["malformed_unit"] or contextual or conflict or (key in preferences and configured is None):
                    data["basis"] = "pending"
                    preview.ask("load_unit", f"Confirm the unit or exercise identity for {title}.", source,
                                record=workout, target={"slot": slot, "member": member, "load": data["original"], "sets": count},
                                proposed={"value": data["value"], "unit": suggestion} if suggestion else None)
                else:
                    data["basis"] = "exercise" if configured else "upload" if override else "account"
                    data["unit"] = fallback
        elif data["kind"] == "unresolved":
            preview.ask("load", f"Confirm the load described for {title}.", source, record=workout,
                        target={"slot": slot, "member": member, "load": data["original"]})
        result.append((data, count))
    return result


def reported_result(raw):
    value = raw.strip()
    if value.casefold() in EMPTY:
        return {"reported_reps": None, "full_reps": None, "outcome": None, "original_result": value}
    if not (match := RESULT.fullmatch(value)):
        return None
    reps = Decimal(match["reps"])
    full = int(reps)
    return {"reported_reps": match["reps"], "full_reps": full, "outcome":
            "missed" if reps == 0 else "partial" if reps != full else "completed", "original_result": value,
            "set_note": value if "+" in value else None}


def split_result(value):
    return [token.strip() for token in value.strip().rstrip(",").split(",")] if value.strip().rstrip(",") else []


def equipment(title, notes):
    tests = {"straps": (r"deadlift|\bDL\b", r"strap(?:less|s)?"),
             "belt": (r"squat|deadlift|\bDL\b", r"belt(?:less)?"),
             "elbow_wraps": (r"bench|press", r"elbow wraps?")}
    result = {}
    for key, (lift, item) in tests.items():
        if not re.search(lift, title, re.I) or not re.search(r"\b(?:all|every)\b[^.]*\b" + item + r"\b", notes, re.I):
            continue
        result[key] = not bool(re.search(r"\b(?:no|without)\s+" + item + r"\b|\b(?:beltless|strapless)\b", notes, re.I))
    return result


def make_activity(item, title, kind="exercise", group=None, member=1):
    return {"id": item.heading.id, "label": title, "kind": kind, "member": member,
            "group": group or item.group, "group_kind": item.group_kind or ("superset" if group else None),
            "notes": item.remarks or None, "sources": list(dict.fromkeys(
                [item.heading.id, *(source.id for source in (*item.sources.values(), *item.ratings))])), "sets": []}


def parse_cardio(preview, workout, item):
    source = item.sources.get("duration", item.heading)
    activity = make_activity(item, item.title, "cardio")
    activity["duration"] = quantity(item.duration)
    activity["distance"] = quantity(item.distance, distance=True)
    comments = [item.detail] if item.detail else []
    for field in ("duration", "distance"):
        value = getattr(item, field)
        if value and plain(value) != value.strip():
            comments.append(f"{field.capitalize()}: {value.strip()}")
        if value and plain(value).casefold() not in EMPTY and not activity[field]:
            preview.ask("cardio_quantity", f"Confirm the cardio {field}.", item.sources[field],
                        record=workout, target={"field": field}, related=(source,))
    # Intensity and route have no field of their own on an import. Keep them with the note.
    activity["notes"] = "\n".join([*comments, *filter(None, [item.remarks])]) or None
    return activity


def reconcile_notes(preview, item, workout, activities):
    if not item.notes:
        return
    source = item.sources["notes"]
    notes = item.notes
    current = [row for activity in activities for row in activity["sets"]]
    wrong_depth = re.search(r"\b(?:above depth|(?:did(?:n['’]?t| not) hit|failed to reach|missed) depth|"
                            r"(?:stopped|cut (?:it )?)(?: well)? high|was high|inch(?:es)? too high|"
                            r"(?:two|three|[23]) reds?(?: lights?)? in competition)\b", notes, re.I)
    missed_lockout = re.search(r"\b(?:lost (?:my )?grip|(?:failed|missed) (?:at |the )?lockout)\b", notes, re.I)
    # "Instead of" also appears in form cues and load changes. Require another machine doing the work.
    substitution = re.search(r"\b(?:(?:used|did|on|with) (?:a|the) (?:different|wrong|other) machine|"
                             r"used (?:a|the|another) [^.,]{0,60}\binstead\b(?! of)|"
                             r"just (?:did|used) the (?:normal|regular|other)\b[^.]{0,40}\bmachine)\b", notes, re.I)
    if missed_lockout:
        fractions = [row for row in current if row.get("outcome") == "partial" and row.get("full_reps") == 0]
        if len(fractions) == 1:
            fractions[0]["outcome"] = "missed"
    if wrong_depth and re.search(r"squat", item.title, re.I):
        targets = current[:1] if len(current) == 1 or re.search(r"\b(?:top set|single|first|\d{2,4})\b", notes, re.I) else current
        for row in targets:
            row["pending_result"] = True
        preview.ask("contradictory_result", "The notes dispute the listed squat result. Confirm the affected set.",
                    source, record=workout, target={"set_positions": [row["position"] for row in targets]},
                    proposed={"outcome": "partial", "full_reps": 0} if len(targets) == 1 else None,
                    related=(item.heading, item.sources.get("reps", item.heading)))
    if substitution and current:
        for row in current:
            row["pending_result"] = True
        performed = SUBSTITUTE.search(notes) if len(activities) == 1 else None
        preview.ask("substitution", "Review the possible exercise substitution before accepting results.", source,
                    record=workout, proposed={
                        "load": performed["value"], "unit": weight_unit(performed["unit"]),
                        "reps": ", ".join(re.findall(r"\d+", performed["reps"]))} if performed else None, related=(item.heading, item.sources.get("reps", item.heading)))
    if extra := re.search(rf"\b(?:also|extra|additional|separate)\b[^.\n]{{0,55}}?"
                         rf"(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT})\s*(?:single|[x×]\s*1)\b", notes, re.I):
        if not re.search(r"\b(?:planned|unrack|wanted|warm-up goal)\b", extra[0], re.I):
            preview.ask("extra_set", "Review the single mentioned in the note as a separate proposal.", source,
                        record=workout, proposed={"load": extra["value"], "unit": weight_unit(extra["unit"]),
                                                  "reported_reps": "1"}, related=(item.heading,))


def propose_continuations(item, activities):
    """Offer the load of a trailing line as a change to one listed set. It never adds a set."""
    rows = [row for activity in activities for row in activity["sets"]]
    for question, value in item.continuations:
        question["heading"] = item.heading.id
        named = SET_NAMED.search(value)
        load = LOAD.fullmatch(value) or (SET_LOAD.search(value) if named else None)
        if not load or not rows or len(item.members) > 1:
            continue
        position = len(rows)
        if named and named["word"] != "last":
            position = int(named["nth"]) if named["nth"] else ORDINALS[named["word"].lower()]
        unit = load["unit"]
        count = int(load.groupdict().get("count") or 1)
        if (count != 1 or not 1 <= position <= len(rows) or rows[position - 1]["load"]["kind"] != "weight"
                or unit and not re.fullmatch(WEIGHT_UNIT, unit, re.I)
                or not unit and load["value"] == rows[position - 1].get("reported_reps")):
            continue
        question["message"] = f"Review this possible correction to the load of set {position}."
        question["target"] = {"position": rows[position - 1]["position"]}
        question["proposed"] = {"load": load["value"], **({"unit": weight_unit(unit)} if unit else {})}


def spoken(ratings, titles):
    """Name each set with its rating, or say it once when every set shares it."""
    several = len({item["member"] for item in ratings}) > 1
    runs = []
    for item in sorted(ratings, key=lambda r: (r["member"], r["position"])):
        last = runs[-1] if runs else None
        if last and (last[0], last[3]) == (item["member"], item["rpe"]) and last[2] == item["position"] - 1:
            last[2] = item["position"]
        else:
            runs.append([item["member"], item["position"], item["position"], item["rpe"]])
    return ", ".join(f'{titles[member - 1] + " s" if several else "S"}et{f"s {first}–{last}" if last > first else f" {first}"} · RPE {rpe}'
                     for member, first, last, rpe in runs)


def propose_ratings(preview, item, workout, activities, titles):
    """Ask before any rating in the text becomes a set's RPE."""
    sets = [(activity["member"], row) for activity in activities for row in activity["sets"]]
    known = [dict(member=member, position=row["position"], rpe=value, words=row["original_result"])
             for member, row in sets if (value := row.pop("noted_rpe", None))]
    beside = bool(known)
    performed = [effort.Row(member, row["position"], row["load"].get("value")) for member, row in sets
                 if row.get("pending_result") or row.get("duration") or row.get("full_reps") is not None]
    noted, unclear = effort.scan(item.remarks, performed, titles)
    known += [rating for rating in noted if rating not in known]
    source = next(iter(item.ratings), None) or item.sources.get("notes") if noted or unclear else None
    source = source or item.sources.get("reps") or item.sources.get("duration") or item.heading
    related = tuple({s.id: s for s in (item.heading, *([item.sources["reps"]] if beside and "reps" in item.sources else []))
                     if s is not source}.values())
    name = " / ".join(titles)

    def ask(message, words, rpe, **detail):
        words = " · ".join(dict.fromkeys(" ".join(word.split()) for word in words))
        preview.ask("rpe", f"{message} Written as “{words}”.", source, record=workout,
                    proposed={"rpe": rpe} if rpe else None, related=related)
        preview.questions[-1].update(detail)

    # Two different ratings for one set cannot both be right, so each is its own question.
    groups = []
    for rating in known:
        key = rating["member"], rating["position"]
        group = next((g for g in groups if key not in {(r["member"], r["position"]) for r in g}), None)
        if group is None:
            groups.append(group := [])
        group.append(rating)
    for group in groups:
        group.sort(key=lambda r: (r["position"], r["member"]))
        ratings = [{key: r[key] for key in ("member", "position", "rpe")} for r in group]
        ask(f"Save effort for {name}? {spoken(ratings, titles)}.", [r["words"] for r in group],
            ", ".join(dict.fromkeys(r["rpe"] for r in group)), ratings=ratings)
    for rating in unclear:
        ask(f"Which sets of {name} does RPE {rating['rpe']} describe?" if rating["rpe"] else
            f"Match these ratings to the sets of {name}.", [rating["words"]], rating["rpe"], positions=rating["positions"])


@dataclass
class LoadPlan:
    title: str
    written: str
    expanded: list
    default: dict
    mismatch: bool
    prefix: int

    def load(self, index):
        load = self.expanded[index] if index < len(self.expanded) else self.default
        return {"kind": "pending", "candidate": load} if self.mismatch and index >= self.prefix else load


def load_plan(title, written, loads, results, performed):
    """Match one exercise's own loads to the result positions."""
    expanded = [entry for entry, count in loads for _ in range(count)]
    single = loads[0][0] if len(loads) == 1 and loads[0][1] <= 1 else None
    default = single or {"kind": "fixed" if FIXED.search(title) else
                         "bodyweight" if BODY_MOVEMENT.search(title) else "unknown"}
    known = bool(expanded) and (len(loads) > 1 or any(count != 1 for _, count in loads)
                                or bool(re.search(r"[x×]\s*\d", written)))
    mismatch = known and results > 0 and performed and len(expanded) != results
    prefix = 1 if mismatch and len(loads) > 1 and loads[0][1] == 1 and results > 1 else 0
    return LoadPlan(title, written, expanded, default, mismatch, prefix)


def parse_sets(preview, workout, item, environment):
    if item.reps is None and item.duration is not None and (
            CARDIO_NAME.search(item.title) or not item.loads and not BODY_MOVEMENT.search(item.title)):
        return [parse_cardio(preview, workout, item)]
    if item.reps is None and item.distance is not None:
        return [parse_cardio(preview, workout, item)]
    members = item.members or [(item.title, item.loads, item.detail)]
    titles = [title for title, _, _ in members]
    paired = len(members) > 1
    result_source = item.sources.get("reps", item.sources.get("duration", item.heading))
    tokens = split_result(item.reps if item.reps is not None else item.duration or "")
    if not tokens and not item.remarks and item.duration is None:
        for source in (item.heading, *item.sources.values()):
            if item.unread and source.disposition == "parsed":
                source.disposition = "unrecognized"
            elif source.disposition != "review":
                source.disposition, source.reason = "omitted", "No results or notes for this exercise"
        return []
    # With nothing but N/A there is no result to line up with the listed loads.
    performed = any(token.casefold() not in EMPTY for token in tokens)
    plans = []
    slot = 0
    for number, (title, written, _) in enumerate(members, 1):
        entries = [parse_load(value) for value in load_tokens(written)]
        loads = resolve_loads(preview, item.heading, title, entries, item.notes, workout, environment,
                              member=number, first=slot)
        slot += len(entries)
        plans.append(load_plan(title, written, loads, len(tokens), performed))
    skip = bool(re.search(r"\b(?:skipped(?: entirely| this exercise)?|did(?:n['’]?t| not) do (?:this|any))\b", item.notes, re.I)
                and all(value.casefold() in EMPTY for value in tokens))
    # A pair inside a superset or circuit belongs to that group.
    group = item.heading.id if paired and not item.group else None
    activities = [make_activity(item, title, group=group, member=number) for number, title in enumerate(titles, 1)]
    if skip:
        for activity in activities:
            activity["skipped"] = True
        return activities
    for plan in plans:
        if plan.mismatch:
            preview.ask("set_count", f"{len(plan.expanded)} listed sets and {len(tokens)} result positions"
                        f"{' for ' + plan.title if paired else ''}. Confirm alignment.", result_source, record=workout,
                        target={"member": plans.index(plan) + 1},
                        related=(item.heading, item.sources.get("notes", item.heading)))
    active_variant = None
    exercise = activities[0]
    gear = equipment(item.title, item.notes)
    for index, token in enumerate(tokens):
        values = NA_SAFE.sub("NA", token).split("/") if paired else [token]
        if paired and len(values) != len(titles):
            preview.ask("pairing", f"Confirm which members the result in round {index + 1} belongs to.",
                        result_source, record=workout, target={"round": index + 1, "result": token},
                        related=(item.heading,))
            continue
        for member, value in enumerate(values):
            written = value.strip()
            value, noted = effort.split_rating(written)
            if paired and value.casefold() == "na":
                value = written = "N/A"
            load = plans[member].load(index)
            variant = load.get("variant")
            if not paired and variant != active_variant:
                variant_title = f"{item.title} · {variant}" if variant else item.title
                exercise = make_activity(item, variant_title)
                activities.append(exercise)
                active_variant = variant
            result = reported_result(value) if item.reps is not None and not TIMED.fullmatch(value) else (
                {"duration": span, "original_result": value} if (span := quantity(value)) else None)
            if result is None:
                preview.ask("set_result", f"Confirm the result at position {index + 1}.", result_source,
                            record=workout, target={"position": index + 1, "member": member + 1, "result": value})
                result = {"original_result": value, "pending_result": True}
            if noted:
                result.update(original_result=written, noted_rpe=noted)
            activity = activities[member] if paired else exercise
            activity["sets"].append({"position": index + 1,
                                     "round": index + 1 if paired or item.group else None,
                                     "load": load, **result, **gear})
    if not tokens and item.remarks:
        for activity, plan in zip(activities, plans):
            rows = plan.expanded or ([plan.default] if plan.written else [])
            activity["sets"] = [{"position": index, "round": index if paired or item.group else None, "load": load,
                                 "full_reps": None, "outcome": None} for index, load in enumerate(rows, 1)]
    activities = [activity for activity in activities if activity["sets"] or activity["notes"]]
    reconcile_notes(preview, item, workout, activities)
    propose_ratings(preview, item, workout, activities, titles)
    return activities


def parse_workouts(preview, items, preferences, override, default):
    sessions = sessions_from_source(preview, items)
    observed = observed_units(sessions)
    by_date = defaultdict(list)
    for session in sessions:
        record = session.record
        # "CARDIO" in the date heading only names an activity when nothing below it does.
        named = [o for o in session.occurrences if o.heading is not session.source or o.sources]
        for occurrence in named or session.occurrences:
            start = len(preview.questions)
            activities = parse_sets(preview, record["id"], occurrence, (preferences, observed, override, default))
            for question in preview.questions[start:]:
                question["heading"] = occurrence.heading.id
            propose_continuations(occurrence, activities)
            for activity in activities:
                # More than one activity can share a heading (paired or variant work).
                activity["position"] = len(record["activities"]) + 1
                activity["id"] = f"{occurrence.heading.id}-{activity['position']}"
                record["activities"].append(activity)
        if not record["activities"]:
            preview.ask("session_content", "This heading has no usable workout activity yet.", session.source,
                        record=record["id"])
        if record["logged_on"]:
            by_date[record["logged_on"]].append(session)
        preview.records.append(record)
    for date, group in by_date.items():
        if len(group) > 1:
            preview.ask("shared_date", "Review these separate sessions with the same source date.", group[0].source,
                        target={"date": date, "records": [session.record["id"] for session in group]},
                        related=tuple(session.source for session in group[1:]))
