"""Model-free workout entry. Review and save use the same account transaction rules."""
from datetime import date, time, timedelta
from decimal import Decimal
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BeforeValidator, Field, StrictBool, StringConstraints, model_validator

from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.training.exercises import exercise, list_exercises, resolved_settings
from poweragent.training.periods import (
    DateReview, Input, Number, Program, TOKEN, apply_boundaries, boundary_edits, check_plan,
    expanded, period_rows, permitted, prior_result, remember, require_row, rows,
    suggest_membership, with_token,
)
from poweragent.accounts.profiles import RecordedDate

router = APIRouter(prefix="/api/workouts")
Note = Annotated[str, StringConstraints(max_length=20000)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=28, decimal_places=12)]
NonnegativeInt = Annotated[int, Field(strict=True, ge=0, le=2147483647)]
Outcome = Literal["completed", "partial", "missed", "skipped", "unknown"]
Resistance = Literal["auto", "weight", "setting", "band", "fixed", "unknown"]
Meaning = Literal["total", "per_hand", "per_side", "added", "assistance"]
RATING_NUMBER = r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
RATING = re.compile(rf"(?:(~|≈|<=|>=|<|>|≤|≥)\s*)?({RATING_NUMBER})(?:\s*[-–—]\s*({RATING_NUMBER}))?")
DURATION = re.compile(r"[0-9]{1,12}(?::[0-5][0-9]){0,2}(?:\.[0-9]{1,12})?")
UNPROGRAMMED = re.compile(r"^unprogrammed(?:\b|_)", re.IGNORECASE)


def clock_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?", value):
        raise ValueError("Use a local clock time.")
    return value


ClockTime = Annotated[time, BeforeValidator(clock_time)]


class Load(Input):
    value: Amount
    unit: Literal["lb", "kg"]
    meaning: Meaning | None = None
    approximate: StrictBool = False


class Distance(Input):
    value: Amount
    unit: Literal["mi", "km", "m"]
    approximate: StrictBool = False


class Result(Input):
    id: UUID | None = None
    resistance: Resistance = "auto"
    load: Load | None = None
    setting: Label | None = None
    reps: Amount | None = None
    full_reps: NonnegativeInt | None = None
    outcome: Outcome | None = None
    reported_result: Label | None = None
    round_number: Number | None = None
    purpose: Literal["warmup", "top", "backdown", "working"] | None = None
    rpe: Label | None = None
    notes: Note | None = None
    straps: StrictBool | None = None
    belt: StrictBool | None = None
    elbow_wraps: StrictBool | None = None
    execution_side: Literal["left", "right", "both", "alternating"] | None = None
    duration: Label | None = None
    approximate_duration: StrictBool = False
    distance: Distance | None = None
    intensity: Label | None = None


class Activity(Input):
    id: UUID | None = None
    kind: Literal["exercise", "cardio"]
    exercise_id: UUID | None = None
    notes: Note | None = None
    equipment: Note | None = None
    skipped: StrictBool = False
    sets: list[Result] = Field(default_factory=list)


class Group(Input):
    id: UUID | None = None
    kind: Literal["superset", "circuit"]
    members: list[Activity]


class WorkoutEntry(Program):
    logged_on: RecordedDate
    approximate_date: StrictBool = False
    started_at: ClockTime | None = None
    ended_at: ClockTime | None = None
    description: str = Field(default="", max_length=160)
    notes: Note | None = None
    assignment: Literal["auto", "assign", "unassign"] = "auto"
    block_id: UUID | None = None
    shared_date_review: list[DateReview] = Field(default_factory=list)
    entries: list[Annotated[Activity | Group, Field(discriminator="kind")]]

    @model_validator(mode="after")
    def block_choice(self):
        if (self.assignment == "assign") != (self.block_id is not None):
            raise ValueError("Choose a block for the explicit assignment.")
        if self.assignment == "unassign" and self.week is not None:
            raise ValueError("Program labels require a block.")
        return self


class Confirmation(Input):
    draft: WorkoutEntry
    token: str = TOKEN
    submission_id: UUID


def proposed_date(now):
    return now.date() - timedelta(days=now.hour < 4)


def time_of_day(start, end):
    moment = start if start is not None else end
    if moment is None:
        return None
    if 4 <= moment.hour < 12:
        return "Morning"
    if 12 <= moment.hour < 18:
        return "Afternoon"
    return "Night"


def issue(field, message):
    raise HTTPException(422, {"field": field, "message": message})


def rating(value, field):
    if value is None:
        return None, None, None
    match = RATING.fullmatch(value)
    if not match:
        issue(field, "Enter a rating from 0 to 10, a range such as 8–9, or a bound such as <5.")
    prefix, first, last = match.groups()
    lower = Decimal(first)
    upper = Decimal(last) if last else None
    if lower > 10 or (upper is not None and (prefix or upper < lower or upper > 10)):
        issue(field, "Use ordered RPE values from 0 to 10.")
    if prefix == "<" and lower == 0 or prefix == ">" and lower == 10:
        issue(field, "The bound must include at least one possible rating.")
    qualifiers = {"~": "approximate", "≈": "approximate", "≤": "<=", "≥": ">="}
    qualifier = "range" if upper is not None else qualifiers.get(prefix, prefix or "exact")
    return lower, qualifier, upper


def physical(set_, identity, kind, path):
    mode = set_.resistance
    preferred = identity["resistance"]
    if mode == "auto":
        if set_.load is not None:
            mode = "weight"
        elif set_.setting is not None:
            mode = "band" if preferred == "band" else "setting"
        else:
            mode = preferred if preferred == "fixed" else "unknown"
    if kind == "cardio" and (mode != "unknown" or set_.reps is not None or set_.full_reps is not None):
        issue(path, "Use duration or distance for cardio results.")
    load = set_.load
    if (mode == "weight") != (load is not None):
        issue(path + ".load", "Enter a weight and unit, or choose a different resistance.")
    if (mode in {"setting", "band"}) != (set_.setting is not None):
        issue(path + ".setting", "Enter a setting or band label, or choose a different resistance.")
    meaning = None
    if load:
        meaning = load.meaning or identity["load_meaning"] or ("added" if identity["bodyweight"] else "total")
        if meaning == "assistance" and not load.value:
            issue(path + ".load", "Assistance must be a positive quantity.")
    return {
        "resistance": "setting" if mode == "band" else mode,
        "setting_kind": {"band": "band", "setting": "machine"}.get(mode),
        "setting": set_.setting, "load": load.value if load else None, "load_unit": load.unit if load else None,
        "load_meaning": meaning, "approximate_load": bool(load and load.approximate),
    }


def set_evidence(set_):
    return any(value is not None for value in (
        set_.reps, set_.full_reps, set_.outcome, set_.reported_result, set_.duration, set_.distance, set_.intensity
    )) or bool(set_.notes and set_.notes.strip())


def counted_reps(reps, outcome):
    """Full reps that follow from a reported result alone. None means they need confirmation."""
    if reps is not None and (outcome not in {"partial", "skipped", "unknown"} or
                             outcome == "partial" and reps != int(reps)):
        return int(reps)
    return 0 if outcome == "missed" else None


def normalized_set(set_, identity, kind, path, grouped):
    rpe, rpe_kind, rpe_end = rating(set_.rpe, path + ".rpe")
    if set_.duration is not None and not DURATION.fullmatch(set_.duration):
        issue(path + ".duration", "Enter seconds, MM:SS, or HH:MM:SS.")
    if set_.approximate_duration and set_.duration is None:
        issue(path + ".duration", "Enter a duration to mark it approximate.")
    quantities = physical(set_, identity, kind, path)
    if grouped != (set_.round_number is not None):
        issue(path + ".round_number", "Enter a round number for a grouped result." if grouped else
              "Ungrouped results have no round number.")
    full = set_.full_reps
    fraction = None
    if set_.reps is not None:
        whole = int(set_.reps)
        if whole > 2147483647:
            issue(path + ".reps", "The rep count is too large.")
        fraction = set_.reps - whole or None
    if full is None:
        full = counted_reps(set_.reps, set_.outcome)
    if set_.outcome in {"skipped", "unknown"} and (
        full is not None or set_.duration is not None or set_.distance is not None
        or (set_.outcome == "skipped" and set_.reps is not None)
    ):
        issue(path + ".outcome", "Use original result text for an unconfirmed result, or choose the confirmed outcome.")
    if set_.outcome == "unknown":
        fraction = None
    partial = (True if set_.outcome == "partial" or fraction is not None else
               False if set_.outcome == "completed" or (set_.reps is not None and set_.outcome != "unknown") else None)
    missed = True if set_.outcome == "missed" else False if set_.outcome in {"completed", "partial"} else None
    distance = set_.distance
    return {
        **quantities, "round_number": set_.round_number, "purpose": set_.purpose, "notes": set_.notes,
        "straps": set_.straps, "belt": set_.belt, "elbow_wraps": set_.elbow_wraps,
        "execution_side": set_.execution_side, "reported_reps": set_.reps, "full_reps": full,
        "partial": partial, "partial_fraction": fraction, "missed": missed, "outcome": set_.outcome,
        "result_text": set_.reported_result, "duration_input": set_.duration,
        "approximate_duration": set_.approximate_duration, "distance": distance.value if distance else None,
        "distance_unit": distance.unit if distance else None, "approximate_distance": bool(distance and distance.approximate),
        "intensity": set_.intensity, "rpe": rpe, "rpe_kind": rpe_kind, "rpe_end": rpe_end, "rpe_input": set_.rpe,
    }


def normalize_activity(account, source, path, grouped, existing=None):
    has_notes = bool(source.notes and source.notes.strip())
    original_sets = {row["id"]: row for row in existing["sets"]} if existing else {}
    evidence = [set_.id in original_sets or set_evidence(set_) or (has_notes and (set_.load is not None or set_.setting is not None))
                for set_ in source.sets]
    for index, result in enumerate(source.sets):
        if result.rpe is not None and not evidence[index]:
            rating(result.rpe, f"{path}.sets.{index}.rpe")
    if source.skipped and any(evidence):
        issue(path + ".skipped", "Keep a skipped exercise as a note or record its individual results.")
    if not (source.skipped or has_notes or any(evidence)):
        return None, len(source.sets)
    if source.exercise_id is None:
        issue(path + ".exercise_id", "Choose an exercise or cardio activity from the library.")
    identity = exercise(account, source.exercise_id)
    parsed = []
    rounds = set()
    for index, (result, usable) in enumerate(zip(source.sets, evidence)):
        if not usable:
            continue
        set_path = f"{path}.sets.{index}"
        if grouped and result.round_number in rounds:
            issue(set_path + ".round_number", "Use a separate round for each result of this member.")
        rounds.add(result.round_number)
        values = normalized_set(result, identity, source.kind, set_path, grouped)
        original = original_sets.get(result.id)
        if original:
            before = editable_set(original)
            proposed = result.model_dump(mode="json", exclude_none=True)
            before.pop("round_number", None)
            proposed.pop("round_number", None)
            if before == proposed:
                values = {field: original[field] for field in values} | {"round_number": result.round_number}
        parsed.append({**values, "id": result.id} if result.id else values)
    normalized = {"kind": source.kind, "exercise_id": source.exercise_id, "name": identity["name"],
                  "exercise_revision": identity["revision"], "notes": source.notes,
                  "equipment": source.equipment, "skipped": source.skipped, "sets": parsed}
    if source.id:
        normalized["id"] = source.id
    return normalized, len(evidence) - sum(evidence)


def normalize_entries(account, draft, original=None):
    originals = validate_entry_ids(draft, original)
    entries = []
    omitted_sets = omitted_activities = 0
    for index, entry in enumerate(draft.entries):
        if isinstance(entry, Activity):
            children = [(entry, f"entries.{index}")]
        else:
            children = [(child, f"entries.{index}.members.{member}") for member, child in enumerate(entry.members)]
        members = []
        for child, path in children:
            normalized, omitted = normalize_activity(account, child, path, isinstance(entry, Group), originals.get(child.id))
            omitted_sets += omitted
            if normalized is None:
                omitted_activities += 1
            else:
                members.append(normalized)
        if isinstance(entry, Group):
            if len(members) < 2:
                issue(f"entries.{index}", "A group needs at least two members with results, notes, or an explicit skip.")
            entries.append({"kind": entry.kind, "members": members, **({"id": entry.id} if entry.id else {})})
        else:
            entries.extend(members)
    if not entries and not (draft.notes and draft.notes.strip()):
        issue("entries", "Enter a result, a skipped exercise, or a session note before saving.")
    return entries, omitted_sets, omitted_activities


def shared_sessions(account, day):
    return rows(account, """
        SELECT w.id,w.revision,w.description,w.logged_on,w.original_logged_on,w.started_at,w.ended_at,
               coalesce(w.started_at,w.ended_at) AS clock_time,
               ARRAY(SELECT e.name FROM activities a JOIN exercises e ON (a.user_id,a.exercise_id)=(e.user_id,e.id)
                     WHERE (a.user_id,a.workout_id)=(w.user_id,w.id) ORDER BY a.position) AS activities,
               ARRAY(SELECT s.duration_input FROM activity_sets s
                     JOIN activities a ON (a.user_id,a.id)=(s.user_id,s.activity_id)
                     WHERE (s.user_id,s.workout_id)=(w.user_id,w.id) AND s.duration_input IS NOT NULL
                     ORDER BY a.position,s.position) AS durations
        FROM workouts w WHERE w.user_id=%s AND w.logged_on=%s ORDER BY clock_time NULLS LAST,w.id
    """, (day,))


def preview_plan(account, draft, today):
    if draft.logged_on > today:
        issue("logged_on", "Use a workout date on or before today.")
    shared = shared_sessions(account, draft.logged_on)
    ready_dates = {(row["id"], row["revision"]) for row in shared} == {
        (row.id, row.revision) for row in draft.shared_date_review}
    if not ready_dates:
        return {"ready": False, "stage": "dates", "shared": shared}

    blocks = period_rows(account, "blocks")
    unprogrammed = bool(UNPROGRAMMED.match(draft.description.strip()))
    if unprogrammed and draft.assignment == "assign":
        issue("assignment", "Leave explicitly unprogrammed workouts unassigned.")
    explicit = draft.assignment == "unassign" or unprogrammed
    suggestion = suggest_membership(blocks, draft.logged_on, draft.approximate_date, explicit)
    if draft.assignment == "auto" and suggestion["requires_choice"]:
        return {"ready": False, "stage": "assignment", "covering": suggestion["covering"]}
    block_key = draft.block_id if draft.assignment == "assign" else suggestion["block_id"]
    block = require_row(blocks, block_key, "Block") if block_key else None
    if draft.week is not None and not block:
        issue("assignment", "Choose a block before entering program labels.")

    adjusted = {row["id"]: row for row in blocks}
    if block:
        adjusted[block["id"]] = expanded(block, draft.logged_on)
    entries, omitted_sets, omitted_activities = normalize_entries(account, draft)
    return {
        "ready": True, "stage": "review", "shared": shared, "block": block,
        "explicitly_unassigned": explicit, "covering": suggestion["covering"],
        "boundary_edits": boundary_edits({block["id"]: block} if block else {}, adjusted),
        "entries": entries, "omitted_sets": omitted_sets, "omitted_activities": omitted_activities,
        "session": draft.model_dump(include={
            "logged_on", "description", "approximate_date", "started_at", "ended_at", "week", "days", "notes",
        }),
        "time_of_day": time_of_day(draft.started_at, draft.ended_at),
    }


def encode(data):
    return jsonable_encoder(data, custom_encoder={Decimal: str})


@router.get("/form")
def form_options(account: Owner, expected: ExpectedAccount, on: date | None = None):
    today = permitted(account, expected)
    now, display = account.db.execute("""
        SELECT localtimestamp, (SELECT display_units FROM profiles WHERE user_id=%s)
    """, (account.user_id,)).fetchone()
    chosen = on or proposed_date(now)
    library = list_exercises(account, expected, on=chosen)
    return {"today": today, "proposed_date": proposed_date(now), "display_units": display,
            "exercises": library["exercises"], "blocks": period_rows(account, "blocks")}


@router.post("/preview")
def preview(draft: WorkoutEntry, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    return with_token(encode(preview_plan(account, draft, today)))


def insert_activity(account, workout_id, position, source, group_id=None):
    db = account.db
    owner = account.user_id
    activity_id = db.execute("""
        INSERT INTO activities(user_id,workout_id,exercise_id,kind,position,notes,equipment,skipped,group_id)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (owner, workout_id, source["exercise_id"], source["kind"], position, source["notes"],
          source["equipment"], source["skipped"], group_id)).fetchone()[0]
    for number, result in enumerate(source["sets"], 1):
        fields = {"user_id": owner, "workout_id": workout_id, "activity_id": activity_id,
                  "position": number, "group_id": group_id, **result}
        columns = ",".join(fields)
        values = ",".join(f"%({key})s" for key in fields)
        db.execute(f"INSERT INTO activity_sets ({columns}) VALUES ({values})", fields)


@router.post("/save")
def save(data: Confirmation, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    operation = "create-manual-workout"
    if prior := prior_result(account, data.submission_id, operation):
        return prior
    draft = data.draft
    plan = preview_plan(account, draft, today)
    check_plan(encode(plan), data.token)
    apply_boundaries(account, plan["boundary_edits"])
    block = plan["block"]["id"] if plan["block"] else None
    key = insert_workout(account, draft, plan, block, draft.logged_on)
    return remember(account, data.submission_id, operation,
                    {"id": key, "logged_on": draft.logged_on, "description": draft.description}, workout_id=key)


def insert_workout(account, draft, plan, block, original_date):
    owner = account.user_id
    db = account.db
    key = db.execute("""
        INSERT INTO workouts(user_id,logged_on,original_logged_on,approximate_date,description,
            started_at,ended_at,notes,block_id,explicitly_unassigned,week)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (owner, draft.logged_on, original_date, draft.approximate_date, draft.description,
          draft.started_at, draft.ended_at, draft.notes, block, plan["explicitly_unassigned"], draft.week)).fetchone()[0]
    for day in draft.days:
        db.execute("INSERT INTO program_days VALUES (%s,%s,%s,%s)", (owner, key, draft.week, day))
    position = 0
    for source in plan["entries"]:
        group_id = None
        members = [source]
        if "members" in source:
            group_id = db.execute("""
                INSERT INTO activity_groups(user_id,workout_id,kind) VALUES (%s,%s,%s) RETURNING id
            """, (owner, key, source["kind"])).fetchone()[0]
            members = source["members"]
        for member in members:
            position += 1
            insert_activity(account, key, position, member, group_id)
    return key


@router.get("/{key}")
def detail(key: UUID, account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    workout = workout_record(account, key)
    for activity in workout["activities"]:
        activity["classification"] = resolved_settings(account, activity["exercise_id"], workout["logged_on"])["type"]
    return encode(workout)


def workout_record(account, key):
    workout = require_row(rows(account, """
        SELECT w.*, b.name AS block_name,
            ARRAY(SELECT day FROM program_days d WHERE (d.user_id,d.workout_id)=(w.user_id,w.id) ORDER BY day) AS days
        FROM workouts w LEFT JOIN blocks b ON (w.user_id,w.block_id)=(b.user_id,b.id)
        WHERE w.user_id=%s AND w.id=%s
    """, (key,)), key, "Workout")
    activities = rows(account, """
        SELECT a.*,e.name,g.kind AS group_kind FROM activities a
        JOIN exercises e ON (a.user_id,a.exercise_id)=(e.user_id,e.id)
        LEFT JOIN activity_groups g ON (a.user_id,a.group_id)=(g.user_id,g.id)
        WHERE a.user_id=%s AND a.workout_id=%s ORDER BY a.position
    """, (key,))
    sets = rows(account, """
        SELECT * FROM activity_sets WHERE user_id=%s AND workout_id=%s ORDER BY activity_id,position
    """, (key,))
    by_activity = {}
    for result in sets:
        by_activity.setdefault(result["activity_id"], []).append(result)
    for activity in activities:
        activity["sets"] = by_activity.get(activity["id"], [])
    return {**workout, "activities": activities, "time_of_day": time_of_day(workout["started_at"], workout["ended_at"])}


def editable_set(row):
    fields = {
        "reported_reps": "reps", "full_reps": "full_reps", "outcome": "outcome",
        "result_text": "reported_result", "round_number": "round_number", "purpose": "purpose",
        "notes": "notes", "straps": "straps", "belt": "belt", "elbow_wraps": "elbow_wraps",
        "execution_side": "execution_side", "duration_input": "duration",
        "approximate_duration": "approximate_duration", "intensity": "intensity", "setting": "setting",
    }
    result = {target: row[source] for source, target in fields.items() if row[source] is not None}
    result["id"] = row["id"]
    result["resistance"] = "band" if row["setting_kind"] == "band" else row["resistance"] or "unknown"
    if row["load"] is not None:
        result["load"] = {"value": row["load"], "unit": row["load_unit"],
                          "meaning": row["load_meaning"], "approximate": row["approximate_load"]}
    if row["distance"] is not None:
        result["distance"] = {"value": row["distance"], "unit": row["distance_unit"],
                              "approximate": row["approximate_distance"]}
    if row["rpe_input"] is not None:
        result["rpe"] = row["rpe_input"]
    elif row["rpe"] is not None:
        prefix = {"approximate": "~", "exact": "", "range": ""}.get(row["rpe_kind"], row["rpe_kind"])
        result["rpe"] = f"{prefix}{row['rpe']}" + (f"–{row['rpe_end']}" if row["rpe_end"] is not None else "")
    if "outcome" not in result:
        if row["missed"]:
            result["outcome"] = "missed"
        elif row["partial"]:
            result["outcome"] = "partial"
    return encode(result)


def editable_workout(row):
    result = {key: row[key] for key in (
        "logged_on", "approximate_date", "started_at", "ended_at", "description", "notes", "week", "days", "block_id",
    )}
    result["assignment"] = "assign" if row["block_id"] else "unassign" if row["explicitly_unassigned"] else "auto"
    entries, groups = [], {}
    for activity in row["activities"]:
        member = {key: activity[key] for key in ("id", "kind", "exercise_id", "notes", "equipment", "skipped")}
        member["sets"] = [editable_set(item) for item in activity["sets"]]
        group = activity["group_id"]
        if group:
            if group not in groups:
                groups[group] = {"id": group, "kind": activity["group_kind"], "members": []}
                entries.append(groups[group])
            groups[group]["members"].append(member)
        else:
            entries.append(member)
    return encode({**result, "entries": entries})


def validate_entry_ids(draft, original):
    activities = {item["id"]: item for item in original["activities"]} if original else {}
    groups = {item["group_id"] for item in activities.values() if item["group_id"]}
    seen_activities, seen_groups = set(), set()
    for entry in draft.entries:
        if isinstance(entry, Group) and entry.id:
            if entry.id not in groups or entry.id in seen_groups:
                issue("entries", "A group can only appear once in its saved workout.")
            seen_groups.add(entry.id)
        for activity in entry.members if isinstance(entry, Group) else [entry]:
            if activity.id:
                if activity.id not in activities or activity.id in seen_activities:
                    issue("entries", "An exercise occurrence can only appear once in its saved workout.")
                seen_activities.add(activity.id)
            valid_sets = {item["id"] for item in activities[activity.id]["sets"]} if activity.id else set()
            set_ids = [item.id for item in activity.sets if item.id]
            if not set(set_ids) <= valid_sets or len(set(set_ids)) != len(set_ids):
                issue("entries", "A saved set must stay with its exercise occurrence.")
    return activities
