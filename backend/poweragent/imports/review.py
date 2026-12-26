"""Durable review checkpoints, optimistic summaries and replayable save receipts."""
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.accounts.profiles import recorded_date
from poweragent.imports.plan import TYPES, build_plan, check, prepare, token
from poweragent.imports.text import parse_text
from poweragent.imports.write import Writer
from poweragent.training.periods import Input, permitted, rows

router = APIRouter(prefix="/api/imports")
KINDS = {v: k for k, v in TYPES.items()}


class BlockSpec(Input):
    name: str | None = Field(None, max_length=160)
    starts_on: date | None = None
    ends_on: date | None = None
    goal: str | None = Field(None, max_length=20000)
    notes: str | None = Field(None, max_length=20000)


class Decision(Input):
    action: Literal["answer", "date", "deleted", "correct", "units", "position", "summary", "back", "reset_dates", "attach"]
    ids: list[str] = Field(default_factory=list, max_length=20000)
    value: str = Field(default="", max_length=20000)
    alias: bool = False
    remember: bool = False
    block: str | None = None
    details: BlockSpec | None = None


class Command(Input):
    revision: int
    action: Literal["review", "save", "cancel", "preview", "approve"]
    decisions: list[Decision] = Field(default_factory=list, max_length=100)
    token: str | None = None


def stale():
    raise HTTPException(409, "The review or saved history changed. Resume to compare the latest values before saving.")


def decide(plan, command):
    state = plan.state
    action, keys, value = command.action, command.ids, command.value.strip()
    entries = {e["id"]: e for e in plan.entries}
    selected = set()
    if action in {"back", "summary"}:
        state["summary"] = action == "summary"
    elif action == "position":
        check(value.isdigit() and len(value) <= 6, "Choose a review position.")
        state["position"] = int(value)
    elif action == "units":
        state["review_units"] = True
    elif action == "reset_dates":
        state.update(moves={}, confirmed=[])
    elif action == "answer":
        questions = {q["id"]: q for q in plan.questions}
        check(keys and all(k in questions for k in keys), "Review only outstanding questions.")
        group = questions[keys[0]].get("group")
        check(len(keys) == 1 or group and all(questions[k].get("group") == group for k in keys),
              "Select compatible questions from this upload.")
        for key in keys:
            q = questions[key]
            allowed = {c["value"] for c in q["choices"]}
            check(value in allowed or (q.get("edit") and value) or (q.get("library") and value in plan.library),
                  "Choose a displayed option or enter a correction.")
            if q["code"] == "shared_date":
                state["confirmed"].append(q["signature"])
                selected.update(m["id"] for m in q["members"] if not m.get("saved"))
                continue
            e = entries[q["record"]]
            selected.add(e["id"])
            item = e["item"]
            if q["code"] == "order":
                selected.update(k for k in entries if any(opt["value"] == k for opt in q["choices"]))
            if q["code"] == "closure" and value not in allowed:
                try:
                    value = date.fromisoformat(value).isoformat()
                except ValueError:
                    raise HTTPException(422, "Enter an end date.") from None
            if q["code"] == "block" and value == "create" and command.details:
                item["block_spec"] = command.details.model_dump(mode="json", exclude_none=True)
            if q["code"] == "match" and value.startswith(("keep:", "update:")):
                item["reviewed"] = plan.current(value.split(":")[1])
            if q["code"] == "conflict":
                if value == "keep":
                    item["declined"] = True
                else:
                    item["base"] = e["current"]
                    item.pop("ids", None)
            elif q["code"] == "date" and value not in allowed:
                set_date(item, value)
            else:
                item["answers"][q["key"]] = dict(value=value, alias=command.alias and bool(q.get("library")),
                                                    remember=command.remember and value in {"kg", "lb"})
    else:
        check(len(keys) == 1, "Select one record.")
        key = keys[0]
        if action == "date" and key in plan.saved and plan.kind_workout:
            check(any(q["code"] == "shared_date" and any(m["id"] == key for m in q["members"])
                      for q in plan.questions), "Choose a workout in the displayed date group.")
            row = plan.saved[key]
            covering = [b["id"] for b in plan.blocks if b["starts_on"] <= value <= (b["ends_on"] or "9999-12-31")]
            move = dict(revision=row["revision"])
            set_date(move, value)
            if command.block:
                check(command.block in covering or command.block == "none", "Choose a block covering that date.")
                move.update(block_id=None if command.block == "none" else command.block, unassigned=command.block == "none")
            elif row["explicitly_unassigned"]:
                move.update(unassigned=True)
            else:
                check(len(covering) <= 1, "Choose one of the overlapping blocks.")
                move["block_id"] = next(iter(covering), None)
            if move.get("block_id") and move["block_id"] == row["block_id"]:
                move.update(week=row["week"], days=[d for d, in plan.account.db.execute(
                    "SELECT day FROM program_days WHERE user_id=%s AND workout_id=%s ORDER BY day",
                    (plan.account.user_id, key))])
            state["moves"][key] = move
            selected.update(entries)
        else:
            check(key in entries and not entries[key].get("linked"), "Choose a staged record.")
            item = entries[key]["item"]
            selected.add(key)
            if action == "deleted":
                check(entries[key].get("deleted"), "Choose an individual deletion match.")
                if value == "new":
                    item["answers"]["deleted"] = {"value": "new"}
                else:
                    item["answers"].pop("deleted", None)
            elif action == "date":
                check(not item.get("target"), "Edit the saved date through its source.")
                set_date(item, value)
            elif action == "attach":
                check(item["record"].get("fragment") and value in entries and value != key and
                      entries[value]["action"] in {"new", "update"}, "Select a ready record.")
                entries[value]["item"].setdefault("notes", []).append(item["excerpt"])
                item["answers"]["fragment"] = {"value": "skip"}
                selected.add(value)
            else:
                check(not item.get("target"), "Edit a live record through the source editor.")
                section = dict(workouts="Workouts", nutrition="Nutrition", measurements="Measurements",
                               bodyweight="Bodyweight")[plan.kind]
                before = entries[key]["record"]
                kept = settled_year(before, item)
                fixed = parse_text(plan.kind, section + "\n" + value, import_year=kept or state.get("import_year"),
                                   account_unit=(state.get("fallback") or {}).get("unit", "lb"))
                check(len(fixed["records"]) == 1 and not fixed["questions"] and
                      not fixed["coverage"]["counts"]["unrecognized"] and not fixed["coverage"]["counts"]["outside"]
                      and len(fixed["records"][0].get("readings", [])) <= 1,
                      "Enter one complete dated entry with clear units and results.")
                fixed = dict(fixed["records"][0], id=key)
                if kept and fixed.pop("year_from_import", False):
                    fixed.update({name: True for name in ("year_from_import", "year_inferred") if before.get(name)})
                item.update(replacement=fixed, issues=[], answers={})
                item.pop("date", None)
    if action not in {"position", "summary"}:
        state["summary"] = False
    return selected


def settled_year(record, item):
    """The year this entry already has, unless its date is still in question."""
    decided = item["answers"].get("date", {}).get("value")
    if record.get("logged_on") and decided != "skip" and (decided or not record.get("date_check")):
        return int(record["logged_on"][:4])


def set_date(item, value):
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "Enter a valid date.") from None
    try:
        item["date"] = recorded_date(day).isoformat()
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    if "answers" in item:
        item["answers"]["date"] = {"value": value}


def view(plan, key, revision, receipt=None):
    report = plan.report()
    return dict(report, id=str(key), revision=revision, receipt=receipt, token=token(report))


def start(account, preview):
    state = prepare(account, preview)
    if not state["items"]:
        return preview
    plan = build_plan(account, state)
    key, revision = account.db.execute("""
        INSERT INTO uploads(user_id,record_type,review) VALUES (%s,%s,%s) RETURNING id,revision
    """, (account.user_id, TYPES[state["kind"]], Jsonb(state))).fetchone()
    return view(plan, key, revision)


@router.get("")
def list_imports(account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    return [dict(id=row["id"], kind=KINDS[row["record_type"]], started=row["started_at"],
                 saved=row["saved"], unresolved=row["unresolved"]) for row in rows(account, """
        SELECT u.id,u.record_type,u.started_at,u.receipt IS NOT NULL AS saved,
            EXISTS(SELECT FROM source_occurrences s WHERE (s.user_id,s.upload_id)=(u.user_id,u.id)
                   AND s.pending IS NOT NULL) AS unresolved
        FROM uploads u WHERE user_id=%s AND (review IS NOT NULL OR receipt IS NOT NULL)
        ORDER BY started_at DESC,id""")]


def load(account, key):
    row = account.db.execute("""SELECT revision,record_type,review,receipt FROM uploads
        WHERE user_id=%s AND id=%s AND (review IS NOT NULL OR receipt IS NOT NULL)""",
        (account.user_id, key)).fetchone()
    if not row:
        raise HTTPException(404, "Import unavailable.")
    revision, kind, state, receipt = row
    if receipt:
        items = []
        passages = {}
        for occurrence, item in account.db.execute("""SELECT id,pending FROM source_occurrences
            WHERE user_id=%s AND upload_id=%s AND pending IS NOT NULL ORDER BY id""", (account.user_id, key)):
            item["occurrence"] = str(occurrence)
            items.append(item)
            for p in item.pop("passages", []):
                passages[p["id"]] = p
        items.sort(key=lambda item: item["sequence"])
        moves = {k: m for item in items for k, m in item.get("moves", {}).items()}
        state = dict(items=items, passages=list(passages.values()), coverage=receipt["coverage"],
                     fallback=receipt["fallback"], import_year=receipt.get("import_year"),
                     review_units=receipt["review_units"], kind=KINDS[kind],
                     position=0, moves=moves, confirmed=receipt.get("confirmed", []), summary=False)
    return revision, state, receipt


@router.get("/{key}")
def resume(key: UUID, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    revision, state, receipt = load(account, key)
    return view(build_plan(account, state), key, revision, receipt)


@router.post("/{key}")
def change(key: UUID, command: Command, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    revision, state, receipt = load(account, key)
    db, owner = account.db, account.user_id
    if receipt and command.action == "save":
        return view(build_plan(account, state), key, revision, receipt)
    if command.revision != revision:
        stale()
    if command.action == "cancel":
        check(not receipt, "This import is already saved.")
        db.execute("DELETE FROM uploads WHERE user_id=%s AND id=%s", (owner, key))
        return {"cancelled": True}
    check(bool(receipt) == (command.action in {"preview", "approve"}), "Choose the current review step.")
    plan = build_plan(account, state)
    if command.action in {"save", "review"} and command.token != token(plan.report()):
        stale()
    selected = set()
    if command.action != "save":
        for index, decision in enumerate(command.decisions):
            if command.action == "preview" and index == len(command.decisions) - 1 and command.token != token(plan.report()):
                stale()
            selected.update(decide(plan, decision))
            plan = build_plan(account, state)
    if command.action == "preview":
        return view(plan, key, revision, receipt)
    if command.action == "review":
        revision, = db.execute("UPDATE uploads SET review=%s WHERE user_id=%s AND id=%s RETURNING revision",
                               (Jsonb(state), owner, key)).fetchone()
        return view(plan, key, revision)
    if command.action == "approve":
        check(selected, "Preview the pending decision before approval.")
        if command.token != token(plan.report()):
            stale()
        if plan.moves:
            selected.update(e["id"] for e in plan.entries if e["item"].get("moves"))
    else:
        check(state["summary"] and not command.decisions, "Inspect the final summary before saving.")
    report = plan.report()
    if receipt and all(d.action == "position" or d.action == "answer" and d.value == "skip"
                       for d in command.decisions):
        # Declining a deferred proposal must not create a revision on a partial workout.
        for entry in plan.entries:
            if entry["id"] in selected and entry["item"].get("target"):
                entry["action"] = "unchanged"
    Writer(plan, key).apply(selected if receipt else None)
    if not receipt:
        receipt = dict(totals=report["totals"], coverage=report["coverage"], fallback=state["fallback"],
                       import_year=state.get("import_year"), review_units=report["review_units"], confirmed=state["confirmed"])
    db.execute("UPDATE uploads SET review=NULL,receipt=%s WHERE user_id=%s AND id=%s", (Jsonb(receipt), owner, key))
    revision, state, receipt = load(account, key)
    return view(build_plan(account, state), key, revision, receipt)
