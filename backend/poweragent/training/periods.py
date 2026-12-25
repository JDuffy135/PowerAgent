"""Owner-scoped training periods and reviewable workout assignment changes."""
from datetime import date
from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from poweragent.accounts.auth import ExpectedAccount, Owner, account_info
from poweragent.accounts.profiles import CalendarDate

router = APIRouter(prefix="/api/periods")
Kind = Literal["blocks", "phases"]
Scope = Literal["assigned", "calendar"]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Note = Annotated[str, StringConstraints(max_length=20000)]
Number = Annotated[int, Field(strict=True, ge=1, le=2147483647)]
TOKEN = Field(pattern=r"^[a-f0-9]{64}$")
RECORD_TABLES = {"bodyweight": "weigh_ins", "nutrition": "nutrition", "measurements": "circumferences"}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Program(Input):
    week: Number | None = None
    days: list[Number] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_days(self):
        if self.days and self.week is None:
            raise ValueError("Choose a program week before entering program days.")
        if len(self.days) != len(set(self.days)):
            raise ValueError("List each program day once.")
        return self


class Reassignment(Program):
    workout_id: UUID
    block_id: UUID | None = None

    @model_validator(mode="after")
    def require_block_for_labels(self):
        if self.block_id is None and self.week is not None:
            raise ValueError("Program labels require a block.")
        return self


class PeriodDraft(Input):
    id: UUID | None = None
    revision: int | None = None
    name: Label
    starts_on: CalendarDate
    ends_on: CalendarDate | None = None
    goal: Note | None = None
    notes: Note | None = None
    decisions: list[Reassignment] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_range(self):
        if (self.id is None) != (self.revision is None):
            raise ValueError("Load the saved period before editing it.")
        if self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("The end date must be on or after the start date.")
        return self


class DateReview(Input):
    id: UUID
    revision: int


class WorkoutDraft(Input):
    revision: int
    logged_on: CalendarDate
    approximate_date: bool = False
    action: Literal["keep", "assign", "unassign"]
    block_id: UUID | None = None
    program: Program | None = None
    shared_date_review: list[DateReview] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_assignment(self):
        if (self.action == "assign") != (self.block_id is not None):
            raise ValueError("Choose a block for an explicit assignment.")
        if self.action == "unassign" and self.program is not None:
            raise ValueError("Program labels require a block.")
        return self


class PeriodConfirmation(Input):
    draft: PeriodDraft
    token: str = TOKEN
    submission_id: UUID


class WorkoutConfirmation(Input):
    draft: WorkoutDraft
    token: str = TOKEN
    submission_id: UUID


def permitted(account, expected, *, lock=False):
    info = account_info(account, expected)
    if not info["setup_complete"]:
        raise HTTPException(409, "Finish profile setup first.")
    if lock:
        # Take this lock before preview/confirmation or a workout membership write.
        account.db.execute("SELECT user_id FROM accounts WHERE user_id=%s FOR UPDATE", (account.user_id,))
    return info["today"]


def rows(account, query, args=()):
    with account.db.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(query, (account.user_id, *args)).fetchall()


def period_rows(account, kind):
    # The table name is restricted to the two values accepted by Kind.
    coverage = "" if kind == "phases" else """,
        (SELECT min(w.logged_on) FROM workouts w WHERE (w.user_id,w.block_id)=(p.user_id,p.id))
            AS first_workout,
        (SELECT max(w.logged_on) FROM workouts w WHERE (w.user_id,w.block_id)=(p.user_id,p.id))
            AS last_workout"""
    return rows(account, f"""
        SELECT p.*{coverage} FROM {kind} p WHERE p.user_id=%s
        ORDER BY p.starts_on DESC, p.name, p.id
    """)


def require_row(collection, key, label):
    for row in collection:
        if row["id"] == key:
            return row
    raise HTTPException(404, f"{label} unavailable.")


def state(period, today):
    if period["starts_on"] > today:
        return "upcoming"
    if period["ends_on"] is not None and period["ends_on"] < today:
        return "completed"
    return "ongoing"


def covers(period, day):
    return period["starts_on"] <= day and (period["ends_on"] is None or day <= period["ends_on"])


def overlaps(period, others):
    result = []
    for other in others:
        if period.get("id") and period["id"] == other["id"]:
            continue
        first = max(period["starts_on"], other["starts_on"])
        bounds = [end for end in (period["ends_on"], other["ends_on"]) if end is not None]
        last = min(bounds) if bounds else None
        if last is None or first <= last:
            result.append({"id": other["id"], "name": other["name"], "revision": other["revision"],
                           "starts_on": first, "ends_on": last})
    return result


WORKOUT_ROWS = """
    SELECT w.id,w.revision,w.logged_on,w.approximate_date,w.description,w.block_id,w.week,
           w.explicitly_unassigned, b.name AS block_name,
           ARRAY(SELECT day FROM program_days d
                 WHERE (d.user_id,d.workout_id)=(w.user_id,w.id) ORDER BY day) AS days
    FROM workouts w LEFT JOIN blocks b ON (b.user_id,b.id)=(w.user_id,w.block_id)
    WHERE w.user_id=%s
"""


def workouts(account, clause="", args=()):
    return rows(account, WORKOUT_ROWS + clause + " ORDER BY w.logged_on,w.id", args)


def workout(account, key):
    return require_row(workouts(account, " AND w.id=%s", (key,)), key, "Workout")


@router.get("")
def index(account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    return {
        "today": today,
        **{kind: [{**row, "status": state(row, today)} for row in period_rows(account, kind)]
           for kind in ("blocks", "phases")},
    }


@router.get("/workouts")
def list_workouts(account: Owner, expected: ExpectedAccount, block_id: UUID | None = None,
                  week: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
                  day: Annotated[list[int] | None, Query()] = None):
    permitted(account, expected)
    clause, args = "", ()
    if block_id:
        require_row(period_rows(account, "blocks"), block_id, "Block")
        clause, args = " AND w.block_id=%s", (block_id,)
    if week is not None:
        clause += " AND w.week=%s"
        args += (week,)
    if day:
        if any(value < 1 or value > 2147483647 for value in day):
            raise HTTPException(422, "Program days must be positive integers.")
        clause += """ AND EXISTS (SELECT 1 FROM program_days d
                    WHERE (d.user_id,d.workout_id)=(w.user_id,w.id) AND d.day=ANY(%s))"""
        args += (day,)
    return workouts(account, clause, args)


@router.get("/workouts/{key}")
def read_workout(key: UUID, account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    return workout(account, key)


def suggest_membership(blocks, logged_on, approximate_date=False, explicitly_unassigned=False):
    """Default only a new assignment. Callers must retain a saved choice."""
    covering = [block for block in blocks if covers(block, logged_on)]
    if explicitly_unassigned:
        return {"block_id": None, "requires_choice": False, "covering": covering}
    requires_choice = approximate_date and bool(blocks) or len(covering) > 1
    return {"block_id": covering[0]["id"] if len(covering) == 1 and not requires_choice else None,
            "requires_choice": requires_choice, "covering": covering}


@router.get("/suggest")
def suggest(on: date, account: Owner, expected: ExpectedAccount, approximate: bool = False,
            explicitly_unassigned: bool = False):
    permitted(account, expected)
    return suggest_membership(period_rows(account, "blocks"), on, approximate, explicitly_unassigned)


def coverage(account, kind, period, scope, today):
    first = period["starts_on"]
    last = min(period["ends_on"] or today, today)
    records = {key: [] for key in ("workouts", *RECORD_TABLES)}
    if first <= last:
        extra = " AND w.block_id=%s" if scope == "assigned" else ""
        args = (period["id"],) if extra else ()
        records["workouts"] = workouts(account, " AND w.logged_on BETWEEN %s AND %s" + extra,
                                       (first, last, *args))
        for name, table in RECORD_TABLES.items():
            records[name] = rows(account, f"""
                SELECT id,logged_on FROM {table} WHERE user_id=%s AND logged_on BETWEEN %s AND %s
                ORDER BY logged_on,id
            """, (first, last))
    session_dates = {record["logged_on"] for record in records["workouts"]}
    numbered = {(record["block_id"], record["week"], day)
                for record in records["workouts"] for day in record["days"]}
    summaries = {}
    for name, items in records.items():
        days = [item["logged_on"] for item in items]
        summaries[name] = {"count": len(items), "first": min(days, default=None), "last": max(days, default=None)}
    return {
        "period": {**period, "status": state(period, today)}, "kind": kind, "scope": scope,
        "today": today, "elapsed_through": last if first <= last else None,
        "training_dates": len(session_dates), "program_days": len(numbered),
        "counts": summaries, "records": records,
    }


@router.get("/{kind}/{key}/coverage")
def period_coverage(kind: Kind, key: UUID, account: Owner, expected: ExpectedAccount,
                    scope: Scope = "calendar"):
    today = permitted(account, expected)
    period = require_row(period_rows(account, kind), key, "Period")
    if kind == "phases" and scope == "assigned":
        raise HTTPException(422, "Phases use calendar dates.")
    return coverage(account, kind, period, scope, today)


def revision_check(current, revision):
    if current["revision"] != revision:
        raise HTTPException(409, "The saved record changed. Reload it and review your edits.")


def expanded(block, day):
    return {**block, "starts_on": min(block["starts_on"], day),
            "ends_on": max(block["ends_on"], day) if block["ends_on"] else None}


def boundary_edits(originals, proposed):
    return [{"before": before, "after": proposed[key],
             "overlaps": overlaps(proposed[key], proposed.values())}
            for key, before in originals.items()
            if (before["starts_on"], before["ends_on"]) !=
               (proposed[key]["starts_on"], proposed[key]["ends_on"])]


def period_plan(account, kind, draft, today):
    if kind == "blocks" and draft.starts_on > today:
        raise HTTPException(422, "A training block must have started.")
    if kind == "phases" and (draft.goal is not None or draft.decisions):
        raise HTTPException(422, "Phases have dates and notes.")
    periods = period_rows(account, kind)
    before = require_row(periods, draft.id, "Period") if draft.id else None
    if before:
        revision_check(before, draft.revision)
    after = draft.model_dump(include={"id", "name", "starts_on", "ends_on", "goal", "notes"})
    if before:
        after["revision"] = before["revision"]
    displaced = []
    if kind == "blocks" and before:
        displaced = [row for row in workouts(account, " AND w.block_id=%s", (draft.id,))
                     if not covers(after, row["logged_on"])]
    affected = {row["id"]: row for row in displaced}
    decisions = {item.workout_id: item for item in draft.decisions}
    if len(decisions) != len(draft.decisions) or not decisions.keys() <= affected.keys():
        raise HTTPException(422, "Review the listed workouts before confirming the boundary changes.")
    proposed = {row["id"]: row for row in periods}
    if before:
        proposed[draft.id] = after
    originals = {}
    resolved = []
    for source, item in decisions.items():
        target = None
        if item.block_id:
            if item.block_id == draft.id:
                raise HTTPException(422, "Choose another block or revise the boundary.")
            target = require_row(periods, item.block_id, "Block")
            originals[target["id"]] = target
            proposed[target["id"]] = expanded(proposed[target["id"]], affected[source]["logged_on"])
        resolved.append({**item.model_dump(), "target": target})
    return {
        "today": today, "before": before, "after": after, "displaced": displaced,
        "overlaps": overlaps(after, proposed.values()) if kind == "blocks" else overlaps(after, periods),
        "boundary_edits": boundary_edits(originals, proposed), "decisions": resolved,
        "ready": affected.keys() == decisions.keys(),
    }


def workout_plan(account, key, draft, today):
    before = workout(account, key)
    revision_check(before, draft.revision)
    if draft.logged_on > today:
        raise HTTPException(422, "Use a workout date on or before today.")
    if before["explicitly_unassigned"] and draft.logged_on != before["logged_on"] and draft.action == "assign":
        raise HTTPException(422, "Keep the explicit unassignment when correcting the date.")
    shared = (workouts(account, " AND w.logged_on=%s AND w.id<>%s", (draft.logged_on, key))
              if draft.logged_on != before["logged_on"] else [])
    acknowledged = {(row.id, row.revision) for row in draft.shared_date_review}
    if {(row["id"], row["revision"]) for row in shared} != acknowledged:
        return {"today": today, "before": before, "shared_date": shared,
                "requires_date_review": True, "ready": False}

    blocks = period_rows(account, "blocks")
    selected = before["block_id"] if draft.action == "keep" else draft.block_id
    block = require_row(blocks, selected, "Block") if selected else None
    if draft.program is not None and not block:
        raise HTTPException(422, "Program labels require a block.")
    if selected and selected != before["block_id"] and draft.program is None:
        raise HTTPException(422, "Review the week and program days for the new block.")
    if block and draft.action == "keep" and draft.approximate_date and (
        draft.logged_on != before["logged_on"] or not before["approximate_date"]
    ):
        raise HTTPException(422, "Confirm a block or unassign the workout for the approximate date.")

    explicit = draft.action == "unassign" or (draft.action == "keep" and before["explicitly_unassigned"])
    week, days = (draft.program.week, draft.program.days) if draft.program else (before["week"], before["days"])
    after = {**before, "logged_on": draft.logged_on, "approximate_date": draft.approximate_date,
             "block_id": selected, "block_name": block["name"] if block else None, "explicitly_unassigned": explicit,
             "week": week if block else None, "days": sorted(days) if block else []}
    adjusted = {row["id"]: row for row in blocks}
    if block:
        adjusted[block["id"]] = expanded(block, draft.logged_on)
    return {
        "today": today, "before": before, "after": after, "block": block, "shared_date": shared,
        "covering": [row for row in blocks if covers(row, draft.logged_on)],
        "boundary_edits": boundary_edits({block["id"]: block} if block else {}, adjusted),
        "requires_date_review": False, "ready": True,
    }


def with_token(plan):
    # A deterministic version of the proposed consequences. The authenticated
    # confirm handler independently recomputes it under the same account lock.
    encoded = json.dumps(jsonable_encoder(plan), sort_keys=True, separators=(",", ":"))
    return {**plan, "token": sha256(encoded.encode()).hexdigest()}


def check_plan(plan, token):
    if not plan["ready"] or with_token(plan)["token"] != token:
        raise HTTPException(409, "The preview changed or still needs a decision. Preview it again.")


def prior_result(account, submission, operation):
    found = account.db.execute("""
        SELECT operation,result,invalidated FROM period_submissions WHERE user_id=%s AND submission_id=%s
    """, (account.user_id, submission)).fetchone()
    if found and found[2]:
        raise HTTPException(404, "This source is unavailable.")
    if found and found[0] != operation:
        raise HTTPException(409, "This submission already belongs to a different change.")
    return found[1] if found else None


def remember(account, submission, operation, result, *, workout_id=None):
    data = jsonable_encoder(result)
    account.db.execute("""
        INSERT INTO period_submissions (user_id,submission_id,operation,result,workout_id)
        VALUES (%s,%s,%s,%s,%s)
    """, (account.user_id, submission, operation, Jsonb(data), workout_id))
    return data


def apply_boundaries(account, edits):
    for edit in edits:
        block = edit["after"]
        account.db.execute("UPDATE blocks SET starts_on=%s,ends_on=%s WHERE user_id=%s AND id=%s",
                           (block["starts_on"], block["ends_on"], account.user_id, block["id"]))


def assign_workout(account, key, *, logged_on, approximate_date, block_id, explicitly_unassigned, week, days):
    from poweragent.records.source_history import capture_workout
    capture_workout(account, key)
    db = account.db
    db.execute("""
        UPDATE workouts SET logged_on=%s,approximate_date=%s,block_id=%s,explicitly_unassigned=%s,week=%s
        WHERE user_id=%s AND id=%s
    """, (logged_on, approximate_date, block_id, explicitly_unassigned, week, account.user_id, key))
    db.execute("""
        DELETE FROM program_days WHERE user_id=%s AND workout_id=%s
        AND (week IS DISTINCT FROM %s OR NOT day=ANY(%s))
    """, (account.user_id, key, week, days))
    for day in days:
        db.execute("INSERT INTO program_days VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (account.user_id, key, week, day))


@router.post("/workouts/{key}/preview")
def preview_workout(key: UUID, draft: WorkoutDraft, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    return with_token(workout_plan(account, key, draft, today))


@router.post("/workouts/{key}/save")
def save_workout(key: UUID, data: WorkoutConfirmation, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    operation = f"workout:{key}"
    if prior := prior_result(account, data.submission_id, operation):
        return prior
    plan = workout_plan(account, key, data.draft, today)
    check_plan(plan, data.token)
    apply_boundaries(account, plan["boundary_edits"])
    after = plan["after"]
    assign_workout(account, key, **{field: after[field] for field in
                   ("logged_on", "approximate_date", "block_id", "explicitly_unassigned", "week", "days")})
    return remember(account, data.submission_id, operation, workout(account, key), workout_id=key)


@router.post("/{kind}/preview")
def preview_period(kind: Kind, draft: PeriodDraft, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    return with_token(period_plan(account, kind, draft, today))


@router.post("/{kind}/save")
def save_period(kind: Kind, data: PeriodConfirmation, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    draft = data.draft
    operation = f"{kind}:{draft.id or 'new'}"
    if prior := prior_result(account, data.submission_id, operation):
        return prior
    plan = period_plan(account, kind, draft, today)
    check_plan(plan, data.token)
    fields = ["name", "starts_on", "ends_on", "notes"]
    if kind == "blocks":
        fields.append("goal")
    values = tuple(getattr(draft, name) for name in fields)
    if draft.id:
        fields_sql = ",".join(f"{field}=%s" for field in fields)
        account.db.execute(f"UPDATE {kind} SET {fields_sql} WHERE user_id=%s AND id=%s",
                           (*values, account.user_id, draft.id))
        key = draft.id
    else:
        columns = ",".join(fields)
        placeholders = ",".join(["%s"] * len(fields))
        key = account.db.execute(f"INSERT INTO {kind}(user_id,{columns}) VALUES (%s,{placeholders}) RETURNING id",
                                 (account.user_id, *values)).fetchone()[0]
    apply_boundaries(account, plan["boundary_edits"])
    for old in plan["displaced"]:
        decision = next(item for item in draft.decisions if item.workout_id == old["id"])
        assign_workout(account, old["id"], logged_on=old["logged_on"], approximate_date=old["approximate_date"],
                       block_id=decision.block_id, explicitly_unassigned=decision.block_id is None,
                       week=decision.week, days=decision.days)
    return remember(account, data.submission_id, operation,
                    require_row(period_rows(account, kind), key, "Period"))
