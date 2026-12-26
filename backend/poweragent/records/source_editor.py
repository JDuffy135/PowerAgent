"""Read, correct, restore and permanently delete individual training records."""
from datetime import date
from decimal import Decimal
from hashlib import sha256
from hmac import digest
import json
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, StrictBool, ValidationError, model_validator
from psycopg.rows import dict_row

from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.records.body_entry import SITES, Nutrition, WeighIn, custom_sites, estimated_calories
from poweragent.training.periods import (
    DateReview, RECORD_TABLES, TOKEN, WorkoutDraft, apply_boundaries, assign_workout, check_plan, permitted,
    prior_result, remember, require_row, revision_check, rows, with_token, workout_plan,
)
from poweragent.accounts.profiles import Input, Length, LongText, RecordedDate, ShortText, latest_candidates, latest_reading, weigh_ins_on
from poweragent.records.source_history import REVISION_KEYS, capture
from poweragent.records.workout_entry import (
    UNPROGRAMMED, WorkoutEntry, counted_reps, editable_workout, encode, issue, normalize_entries, shared_sessions, workout_record,
)

router = APIRouter(prefix="/api/sources")
Kind = Literal["workouts", "bodyweight", "measurements", "nutrition"]
TABLES = {"workouts": "workouts", **RECORD_TABLES}


class MeasurementCorrection(Input):
    logged_on: RecordedDate
    site: ShortText
    measurement: Length
    side: Literal["left", "right", "both"] | None = None
    flexed: StrictBool | None = None
    approximate: StrictBool = False
    notes: LongText | None = None


class Restore(Input):
    revision: int
    field: str
    member: UUID | None = None


class Change(Input):
    revision: int
    action: Literal["edit", "restore", "delete"]
    fields: dict[str, Any] = Field(default_factory=dict)
    workout: WorkoutEntry | None = None
    restore: Restore | None = None
    reviewed_dates: list[DateReview] = Field(default_factory=list)
    workout_assignment: Literal["keep", "assign", "unassign"] = "keep"
    workout_block: UUID | None = None
    latest: dict[date, UUID] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_action(self):
        if (self.action == "restore") != (self.restore is not None):
            raise ValueError("Choose a previous field value to restore.")
        if self.action != "edit" and (self.fields or self.workout):
            raise ValueError("Submit edits separately from restoration or deletion.")
        return self


class Confirmation(Input):
    draft: Change
    token: str = TOKEN
    submission_id: UUID


def values_for(kind, row):
    if kind == "workouts":
        return editable_workout(row)
    keys = ["logged_on", "notes"]
    if kind == "bodyweight":
        values = {key: row[key] for key in [*keys, "recorded_at", "approximate"]}
        values["weight"] = {"value": row["weight"], "unit": row["unit"]}
        return encode(values)
    if kind == "measurements":
        values = {key: row[key] for key in [*keys, "site", "side", "flexed", "approximate"]}
        return encode({**values, "measurement": {"value": row["measurement"], "unit": row["unit"]}})
    return encode({key: row[key] for key in [*keys, "supplied_kcal", "protein_g", "carbohydrate_g", "fat_g"]})


def record(account, kind, key):
    if kind == "workouts":
        return workout_record(account, key)
    return require_row(rows(account, f"SELECT * FROM {TABLES[kind]} WHERE user_id=%s AND id=%s",
                            (key,)), key, "Source")


def history(account, kind, key):
    column = REVISION_KEYS[kind]
    items = rows(account, f"""
        SELECT revision, recorded_at, snapshot, origin FROM source_revisions
        WHERE user_id=%s AND {column}=%s ORDER BY revision
    """, (key,))
    if kind == "nutrition":
        old = rows(account, """
            SELECT revision, replaced_at AS recorded_at, 'nutrition replacement' AS origin, jsonb_build_object(
                'logged_on',previous->>'logged_on', 'notes',previous->>'notes',
                'supplied_kcal',previous->>'supplied_kcal', 'protein_g',previous->>'protein_g',
                'carbohydrate_g',previous->>'carbohydrate_g', 'fat_g',previous->>'fat_g') AS snapshot
            FROM nutrition_revisions WHERE user_id=%s AND nutrition_id=%s ORDER BY revision
        """, (key,))
        items = sorted({item["revision"]: item for item in [*old, *items]}.values(),
                       key=lambda item: item["revision"])
    return items


def excerpts(account, key, kind="workouts"):
    if kind != "workouts":
        return rows(account, f"""
            SELECT id,excerpt,original_date FROM source_occurrences
            WHERE user_id=%s AND {REVISION_KEYS[kind]}=%s ORDER BY id
        """, (key,))
    return rows(account, """
        SELECT s.id,s.excerpt,s.original_date FROM workout_sources w JOIN source_occurrences s
        ON (s.user_id,s.id)=(w.user_id,w.occurrence_id)
        WHERE w.user_id=%s AND w.workout_id=%s ORDER BY s.id
    """, (key,))


@router.get("")
def source_list(kind: Kind, account: Owner, expected: ExpectedAccount,
                first: date | None = None, last: date | None = None, span: Literal["all", "28", "year"] = "all",
                offset: Annotated[int, Query(ge=0)] = 0):
    permitted(account, expected)
    label = {
        "workouts": "concat(CASE WHEN approximate_date THEN 'Approximate date · ' END, coalesce(nullif(description,''),'Workout'))",
        "bodyweight": "weight || ' ' || unit",
        "measurements": "site || ' · ' || measurement || ' ' || unit || coalesce(' · ' || side,'')",
        "nutrition": "coalesce(supplied_kcal,estimated_kcal) || ' kcal' || CASE WHEN supplied_kcal IS NULL THEN ' · Estimated' ELSE '' END",
    }[kind]
    start = {"all": "'-infinity'::date", "28": "current_date - 27", "year": "(current_date - interval '12 months')::date + 1"}[span]
    finish = "'infinity'::date" if span == "all" else "current_date"
    results = rows(account, f"""
        SELECT id,logged_on,{label} AS label FROM {TABLES[kind]}
        WHERE user_id=%s AND logged_on >= coalesce(%s, {start})
          AND logged_on <= coalesce(%s, {finish})
        ORDER BY logged_on DESC,id LIMIT 51 OFFSET %s
    """, (first, last, offset))
    return {"records": results[:50], "more": len(results) > 50}


@router.get("/{kind}/{key}")
def source_detail(kind: Kind, key: UUID, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    row = record(account, kind, key)
    old = history(account, kind, key)
    value = values_for(kind, row)
    return encode({
        "id": key, "kind": kind, "revision": row["revision"], "values": value,
        "original": old[0]["snapshot"] if old else value, "history": old,
        "source": excerpts(account, key, kind), "date_precision": row.get("date_precision"),
        "activities": [{"id": item["id"], "name": item["name"]} for item in row.get("activities", [])],
        "original_logged_on": row.get("original_logged_on"), "estimated_kcal": row.get("estimated_kcal"),
    })


def find_node(values, key):
    if key is None:
        return values
    for entry in values.get("entries", []):
        if entry.get("id") == key:
            return entry
        for activity in entry.get("members", [entry]):
            if activity.get("id") == key:
                return activity
            for result in activity.get("sets", []):
                if result.get("id") == key:
                    return result
    return None


def restored_values(account, kind, key, change, current):
    source = next((item["snapshot"] for item in history(account, kind, key)
                   if item["revision"] == change.revision), None)
    if source is None:
        issue("restore", "The earlier revision is unavailable.")
    before = find_node(source, str(change.member) if change.member else None)
    target = find_node(current, str(change.member) if change.member else None)
    field = change.field
    if before is None or target is None:
        issue("restore", "This value belongs to an exercise, set or group that has been removed.")
    if field in {"entries", "members", "sets", "id", "kind", "assignment"}:
        issue("restore", "Choose an individual recorded value.")
    if field not in before and field not in target:
        issue("restore", "This revision has no such value.")
    if field in {"reps", "outcome"} and "full_reps" in target:
        reps = None if target.get("reps") is None else Decimal(target["reps"])
        if target["full_reps"] == counted_reps(reps, target.get("outcome")):
            # The counted reps came from the value being replaced. Count the restored result again.
            del target["full_reps"]
    target[field] = before.get(field)
    if kind == "workouts" and target is current and field == "block_id":
        current["assignment"] = before["assignment"]
    return current


def model_values(model, values):
    try:
        return model.model_validate(values)
    except ValidationError as error:
        first = error.errors()[0]
        issue(".".join(str(part) for part in first["loc"]), first["msg"])


def ordering_plan(account, row, draft, choices):
    unchanged_time = (row["logged_on"], row["recorded_at"]) == (draft.logged_on, draft.recorded_at)
    reviews = []
    for day in sorted({row["logged_on"], draft.logged_on}):
        with account.db.cursor(row_factory=dict_row) as cursor:
            existing = weigh_ins_on(cursor, account.user_id, day)
        selected, ambiguous = latest_reading(existing)
        if unchanged_time and not ambiguous:
            return []
        proposed = [item for item in existing if item["id"] != row["id"]]
        if day == draft.logged_on:
            proposed.append({**row, "logged_on": day, "recorded_at": draft.recorded_at,
                             "weight": draft.weight.value, "unit": draft.weight.unit, "notes": draft.notes})
        candidates = latest_candidates(proposed)
        ids = {item["id"] for item in candidates}
        if len(ids) <= 1:
            continue
        chosen = choices.get(day)
        if not chosen and day != draft.logged_on and selected and selected["id"] in ids:
            chosen = selected["id"]
        if chosen not in ids:
            chosen = None
        reviews.append({"date": day, "candidates": sorted(candidates, key=lambda item: item["id"]),
                        "latest": chosen})
    return reviews


def deletion_order(account, row, choices):
    day = row["logged_on"]
    with account.db.cursor(row_factory=dict_row) as cursor:
        existing = weigh_ins_on(cursor, account.user_id, day)
    remaining = [item for item in existing if item["id"] != row["id"]]
    _, ambiguous = latest_reading(remaining)
    if not ambiguous:
        return []
    candidates = latest_candidates(remaining)
    latest = choices.get(day)
    return [{"date": day, "candidates": candidates, "latest": latest
             if any(item["id"] == latest for item in candidates) else None}]


def body_plan(account, kind, row, values, change):
    key = row["id"]
    ordering = []
    estimated = None
    if kind == "bodyweight":
        draft = model_values(WeighIn, {**values, "kind": kind})
        ordering = ordering_plan(account, row, draft, change.latest)
        columns = dict(logged_on=draft.logged_on, recorded_at=draft.recorded_at,
                       notes=draft.notes, approximate=draft.approximate,
                       weight=draft.weight.value, unit=draft.weight.unit)
        if row["logged_on"] != draft.logged_on:
            columns["date_precision"] = "exact"
    elif kind == "measurements":
        draft = model_values(MeasurementCorrection, values)
        names = {site.casefold(): site for site in [*custom_sites(account), *SITES]}
        site = names.get(draft.site.casefold(), draft.site)
        if SITES.get(site) is False and draft.side:
            issue("side", "Choose a limb or custom site for side-specific measurements.")
        columns = draft.model_dump(exclude={"measurement"}) | {
            "site": site, "measurement": draft.measurement.value, "unit": draft.measurement.unit,
        }
        if row["logged_on"] != draft.logged_on:
            columns["approximate_date"] = False
    else:
        draft = model_values(Nutrition, {**values, "kind": kind})
        dates = rows(account, "SELECT id FROM nutrition WHERE user_id=%s AND logged_on=%s AND id<>%s",
                     (draft.logged_on, key))
        if dates:
            issue("logged_on", "That date already has a nutrition summary. Choose a different date.")
        columns = draft.model_dump(exclude={"kind"})
        estimated = estimated_calories(draft)
    return {"estimated_kcal": estimated, "ready": all(item["latest"] for item in ordering), "ordering": ordering, "columns": columns,
            "after": draft.model_dump(mode="json", exclude={"kind"})}


def workout_change_plan(account, original, draft, change, today):
    key = original["id"]
    restoring = change.action == "restore"
    action = change.workout_assignment if restoring else (
        "keep" if draft.assignment == "auto"
        else draft.assignment)
    block = change.workout_block if restoring else draft.block_id
    if restoring and change.restore.field == "block_id":
        action = draft.assignment if draft.assignment != "auto" else "unassign"
        block = draft.block_id
    if action != "assign":
        block = None
    program = {"week": draft.week, "days": draft.days}
    if restoring and action == "assign" and block != original["block_id"]:
        program = {"week": None, "days": []}
    if action == "unassign" or (action == "keep" and original["block_id"] is None):
        program = None
    assignment = model_values(WorkoutDraft, {
        "revision": change.revision, "logged_on": draft.logged_on.isoformat(), "approximate_date": draft.approximate_date,
        "action": action, "block_id": block, "program": program,
        "shared_date_review": [item.model_dump() for item in change.reviewed_dates] if restoring else draft.shared_date_review,
    })
    plan = workout_plan(account, key, assignment, today)
    if not plan["ready"]:
        shared = [item for item in shared_sessions(account, draft.logged_on) if item["id"] != key]
        return {"ready": False, "stage": "dates", "shared": shared}
    if UNPROGRAMMED.match(draft.description.strip()) and plan["after"]["block_id"]:
        issue("assignment", "Leave explicitly unprogrammed workouts unassigned.")
    entries, omitted_sets, omitted_activities = normalize_entries(account, draft, original)
    plan.update(stage="review", entries=entries, omitted_sets=omitted_sets, omitted_activities=omitted_activities,
                session=draft.model_dump(), explicitly_unassigned=plan["after"]["explicitly_unassigned"])
    return plan


def prepare(account, kind, key, change, today):
    row = record(account, kind, key)
    revision_check(row, change.revision)
    before = values_for(kind, row)
    if change.action == "delete":
        ordering = deletion_order(account, row, change.latest) if kind == "bodyweight" else []
        return row, {"ready": all(item["latest"] for item in ordering), "before": before, "revision": row["revision"],
                     "action": "delete", "ordering": ordering,
                     "source": excerpts(account, key, kind)}
    values = values_for(kind, row)
    if change.action == "restore":
        values = restored_values(account, kind, key, change.restore, values)
    if kind == "workouts":
        if change.fields or (change.action == "edit" and change.workout is None):
            issue("workout", "Provide a workout draft.")
        draft = change.workout or model_values(WorkoutEntry, values)
        plan = workout_change_plan(account, row, draft, change, today)
    else:
        if change.workout is not None or not change.fields.keys() <= before.keys():
            issue("fields", "Choose editable fields for this record.")
        plan = body_plan(account, kind, row, values | change.fields, change)
    return row, {**plan, "before": before, "revision": row["revision"], "action": change.action}


@router.post("/{kind}/{key}/preview")
def preview(kind: Kind, key: UUID, draft: Change, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    _, plan = prepare(account, kind, key, draft, today)
    return with_token(encode(plan))


def update_values(db, table, owner, key, values):
    columns = ",".join(f"{column}=%s" for column in values)
    db.execute(f"UPDATE {table} SET {columns} WHERE user_id=%s AND id=%s", (*values.values(), owner, key))


def insert_values(db, table, fields):
    columns = ",".join(fields)
    slots = ",".join(["%s"] * len(fields))
    return db.execute(f"INSERT INTO {table}({columns}) VALUES ({slots}) RETURNING id",
                      tuple(fields.values())).fetchone()[0]


def apply_body(account, kind, row, plan):
    db, owner, key = account.db, account.user_id, row["id"]
    if kind == "bodyweight" and plan["columns"]["logged_on"] != row["logged_on"]:
        prune_weigh_in_order(account, key)
    update_values(db, TABLES[kind], owner, key, plan["columns"])
    apply_order(account, plan["ordering"])


def apply_order(account, reviews):
    for review in reviews:
        account.db.execute("""
            INSERT INTO weigh_in_order(user_id,logged_on,latest_id,candidates) VALUES (%s,%s,%s,%s)
            ON CONFLICT (user_id,logged_on) DO UPDATE SET latest_id=excluded.latest_id,candidates=excluded.candidates
        """, (account.user_id, review["date"], review["latest"], [item["id"] for item in review["candidates"]]))


def apply_workout(account, row, plan):
    db, owner, key = account.db, account.user_id, row["id"]
    after = plan["after"]
    apply_boundaries(account, plan["boundary_edits"])
    assign_workout(account, key, **{field: after[field] for field in
                   ("logged_on", "approximate_date", "block_id", "explicitly_unassigned", "week", "days")})
    update_values(db, "workouts", owner, key, {field: plan["session"][field] for field in
                                              ("description", "started_at", "ended_at", "notes")})
    retained_activities, retained_groups = [], []
    previous = {item["id"]: item for item in row["activities"]}
    position = 0
    for entry in plan["entries"]:
        group = None
        if "members" in entry:
            group = entry.get("id")
            if group:
                db.execute("UPDATE activity_groups SET kind=%s WHERE user_id=%s AND id=%s AND kind<>%s",
                           (entry["kind"], owner, group, entry["kind"]))
            else:
                group = insert_values(db, "activity_groups", dict(user_id=owner, workout_id=key, kind=entry["kind"]))
            retained_groups.append(group)
        for member in entry.get("members", [entry]):
            position += 1
            activity_fields = {field: member[field] for field in ("exercise_id", "kind", "notes", "equipment", "skipped")}
            activity_fields.update(position=position, group_id=group)
            activity = member.get("id")
            if activity:
                edited = {field: value for field, value in activity_fields.items() if previous[activity][field] != value}
                if edited:
                    update_values(db, "activities", owner, activity, edited)
            else:
                activity = insert_values(db, "activities", dict(user_id=owner, workout_id=key, **activity_fields))
            retained_activities.append(activity)
            old_sets = {item["id"]: item for item in previous.get(activity, {}).get("sets", [])}
            retained_sets = []
            for index, result in enumerate(member["sets"], 1):
                set_id = result.get("id")
                quantities = {field: value for field, value in result.items() if field != "id"}
                quantities.update(position=index, group_id=group)
                if set_id:
                    edited = {field: value for field, value in quantities.items() if encode(old_sets[set_id][field]) != encode(value)}
                    if edited:
                        update_values(db, "activity_sets", owner, set_id, edited)
                else:
                    set_id = insert_values(db, "activity_sets",
                                           dict(user_id=owner, workout_id=key, activity_id=activity, **quantities))
                retained_sets.append(set_id)
            db.execute("DELETE FROM activity_sets WHERE user_id=%s AND activity_id=%s AND NOT id=ANY(%s)",
                       (owner, activity, retained_sets))
    db.execute("DELETE FROM activities WHERE user_id=%s AND workout_id=%s AND NOT id=ANY(%s)",
               (owner, key, retained_activities))
    db.execute("DELETE FROM activity_groups WHERE user_id=%s AND workout_id=%s AND NOT id=ANY(%s)",
               (owner, key, retained_groups))


def without_ids(value):
    if isinstance(value, list):
        return [without_ids(item) for item in value]
    if isinstance(value, dict):
        return {key: without_ids(item) for key, item in value.items() if key != "id"}
    return value


def fingerprint_source(account, kind, evidence):
    secret = account.db.execute("SELECT secret FROM source_fingerprint_key").fetchone()[0]
    payload = json.dumps([str(account.user_id), kind, evidence], sort_keys=True, separators=(",", ":"))
    return digest(secret.bytes, payload.encode(), sha256)


def prune_weigh_in_order(account, key):
    db, owner = account.db, account.user_id
    db.execute("""
        DELETE FROM weigh_in_order WHERE user_id=%s AND
        (latest_id=%s OR (%s=ANY(candidates) AND cardinality(candidates)<=2))
    """, (owner, key, key))
    db.execute("""
        UPDATE weigh_in_order SET candidates=array_remove(candidates,%s)
        WHERE user_id=%s AND %s=ANY(candidates)
    """, (key, owner, key))


def delete_source(account, kind, key, original, sources):
    db, owner = account.db, account.user_id
    # A clarification belongs to a single occurrence. A separately saved
    # meaning, pin or decision can stand without that occurrence.
    db.execute("""DELETE FROM memories WHERE user_id=%s AND kind='correction'
        AND evidence->0->>'id'=%s""", (owner, str(key)))
    # An inference that quotes this record goes with it, and so do replies that repeated it.
    quoting = [found for found, in db.execute("""DELETE FROM memories WHERE user_id=%s
        AND kind='interpretation' AND scope->'quotes' ? %s RETURNING id""", (owner, str(key)))]
    db.execute("""UPDATE memories SET status='needs_review' WHERE user_id=%s AND kind='interpretation'
        AND EXISTS (SELECT FROM jsonb_array_elements(evidence) s WHERE s->>'id'=%s)""", (owner, str(key)))
    # Retire dependent replies atomically. A future follow-up uses only the scope.
    db.execute("""
        UPDATE chat_requests SET reply=NULL,status='outdated'
        WHERE user_id=%s AND dependencies && %s
    """, (owner, [key, *quoting]))
    comparable = [{"excerpt": item["excerpt"], "original_date": item["original_date"]} for item in sources]
    comparable.append(without_ids(original))
    db.execute(f"""
        INSERT INTO deleted_source_markers
        SELECT user_id,%s,fingerprint FROM source_occurrences
        WHERE user_id=%s AND {REVISION_KEYS[kind]}=%s AND fingerprint IS NOT NULL
        ON CONFLICT DO NOTHING
    """, (kind, owner, key))
    for evidence in comparable:
        db.execute("INSERT INTO deleted_source_markers VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                   (owner, kind, fingerprint_source(account, kind, evidence)))
    db.execute("""
        UPDATE period_submissions SET operation='deleted-source',result='{}',invalidated=true,workout_id=NULL
        WHERE user_id=%s AND (workout_id=%s OR result->>'id'=%s OR (result->'ids') ? %s)
    """, (owner, key, str(key), str(key)))
    if kind == "bodyweight":
        prune_weigh_in_order(account, key)
    db.execute(f"DELETE FROM {TABLES[kind]} WHERE user_id=%s AND id=%s", (owner, key))
    if sources:
        db.execute("""
            DELETE FROM source_occurrences s USING uploads u
            WHERE s.user_id=%s AND s.id=ANY(%s) AND (u.user_id,u.id)=(s.user_id,s.upload_id)
              AND u.private_file IS NULL
              AND NOT EXISTS (SELECT FROM workout_sources w WHERE (w.user_id,w.occurrence_id)=(s.user_id,s.id))
        """, (owner, [item["id"] for item in sources]))


@router.post("/{kind}/{key}/save")
def save(kind: Kind, key: UUID, data: Confirmation, account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected, lock=True)
    operation = f"source-{kind}"
    if prior := prior_result(account, data.submission_id, operation):
        if prior == {"deleted": True}:
            if data.draft.action != "delete":
                raise HTTPException(409, "This submission already belongs to a different change.")
            return prior
        if prior["id"] != str(key):
            raise HTTPException(409, "This submission belongs to a different source.")
        return prior
    row, plan = prepare(account, kind, key, data.draft, today)
    check_plan(encode(plan), data.token)
    if data.draft.action == "delete":
        old = history(account, kind, key)
        original = old[0]["snapshot"] if old else plan["before"]
        if kind == "workouts" and row["original_logged_on"]:
            original = {**original, "logged_on": row["original_logged_on"].isoformat()}
        delete_source(account, kind, key, original, plan["source"])
        apply_order(account, plan["ordering"])
        # Keep only the outcome for a retry. The deleted record's ID is not retained.
        return remember(account, data.submission_id, operation, {"deleted": True})
    capture(account, kind, key, row["revision"], plan["before"], data.draft.action)
    if kind == "workouts":
        apply_workout(account, row, plan)
    else:
        apply_body(account, kind, row, plan)
    saved = record(account, kind, key)
    return remember(account, data.submission_id, operation, {"id": key, "logged_on": saved["logged_on"],
                    "revision": saved["revision"], "description": saved.get("description", "")},
                    workout_id=key if kind == "workouts" else None)
