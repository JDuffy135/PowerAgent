"""Manual body records, with account-scoped previews and atomic, retryable saves."""
from datetime import date
from decimal import localcontext
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StrictBool, model_validator
from psycopg.rows import dict_row

from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.training.periods import TOKEN, check_plan, permitted, prior_result, remember, rows, with_token
from poweragent.accounts.profiles import (
    CalendarDate, Duration, Input, Length, LongText, Quantity, ShortText,
    latest_candidates, latest_reading, weigh_ins_on,
)
from poweragent.records.workout_entry import ClockTime, encode

router = APIRouter(prefix="/api/body-entry")
SITES = {
    "Neck": False, "Shoulders": False, "Chest": False, "Upper arms": True,
    "Forearms": True, "Wrists": True, "Waist": False, "Hips": False,
    "Thighs": True, "Calves": True, "Ankles": True,
}


class DatedEntry(Input):
    logged_on: CalendarDate
    notes: LongText | None = None


class WeighIn(DatedEntry):
    kind: Literal["bodyweight"]
    weight: Quantity
    recorded_at: ClockTime | None = None
    approximate: StrictBool = False


class Circumference(Length):
    side: Literal["left", "right", "both"] | None = None
    flexed: StrictBool | None = None
    approximate: StrictBool = False


class Measurement(DatedEntry):
    kind: Literal["measurements"]
    site: ShortText
    readings: list[Circumference] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def validate_sides(self):
        if len(self.readings) == 2 and {row.side for row in self.readings} != {"left", "right"}:
            raise ValueError("Enter one left and one right measurement for independent sides.")
        if SITES.get(self.site.title()) is False and any(row.side for row in self.readings):
            raise ValueError("Choose a limb or custom site for side-specific measurements.")
        return self


class Nutrition(DatedEntry):
    kind: Literal["nutrition"]
    supplied_kcal: Duration | None = None
    protein_g: Duration | None = None
    carbohydrate_g: Duration | None = None
    fat_g: Duration | None = None

    @model_validator(mode="after")
    def complete(self):
        if self.supplied_kcal is None and None in (self.protein_g, self.carbohydrate_g, self.fat_g):
            raise ValueError("Enter calories or all three macros.")
        return self


Draft = Annotated[WeighIn | Measurement | Nutrition, Field(discriminator="kind")]


class Confirmation(Input):
    draft: Draft
    token: str = TOKEN
    submission_id: UUID
    latest: UUID | Literal["new"] | None = None
    replace: StrictBool = False


def custom_sites(account):
    return [row["site"] for row in rows(account, """
        SELECT DISTINCT site FROM circumferences WHERE user_id=%s ORDER BY site
    """) if row["site"].casefold() not in {name.casefold() for name in SITES}]


@router.get("/form")
def form(account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    today = date.today()
    units = account.db.execute("SELECT display_units FROM profiles WHERE user_id=%s",
                               (account.user_id,)).fetchone()[0]
    sites = [{"name": name, "bilateral": sides} for name, sides in SITES.items()]
    sites.extend({"name": name, "bilateral": True} for name in custom_sites(account))
    return {"today": today, "display_units": units, "sites": sites}


def weigh_in_plan(account, draft):
    with account.db.cursor(row_factory=dict_row) as cursor:
        existing = weigh_ins_on(cursor, account.user_id, draft.logged_on)
    incoming = {"id": "new", "recorded_at": draft.recorded_at, "weight": draft.weight.value,
                "unit": draft.weight.unit, "notes": draft.notes, "approximate": draft.approximate}
    candidates = latest_candidates([incoming, *existing])
    selected, ambiguous = latest_reading(existing) if incoming not in candidates else (
        (incoming, False) if len(candidates) == 1 else (None, True))
    return {"candidates": candidates, "requires_order": ambiguous,
            "latest": selected["id"] if selected else None}


def estimated_calories(draft):
    if draft.supplied_kcal is not None:
        return None
    with localcontext() as context:
        context.prec = 32
        return 4 * draft.protein_g + 4 * draft.carbohydrate_g + 9 * draft.fat_g


def nutrition_plan(account, draft):
    incoming = draft.model_dump(exclude={"kind"}) | {"estimated_kcal": estimated_calories(draft)}
    existing = rows(account, """
        SELECT id, revision, logged_on, notes, supplied_kcal, protein_g, carbohydrate_g, fat_g, estimated_kcal
        FROM nutrition WHERE user_id=%s AND logged_on=%s
    """, (draft.logged_on,))
    saved = existing[0] if existing else None
    return {"incoming": incoming, "existing": saved,
            "requires_replacement": saved is not None and
            any(encode(saved[field]) != encode(value) for field, value in incoming.items()
                if field != "estimated_kcal")}


def preview_plan(account, draft):
    plan = {"ready": True, "draft": draft.model_dump(mode="json")}
    if isinstance(draft, WeighIn):
        plan.update(weigh_in_plan(account, draft))
    elif isinstance(draft, Nutrition):
        plan.update(nutrition_plan(account, draft))
    else:
        names = {site.casefold(): site for site in [*custom_sites(account), *SITES]}
        plan["site"] = names.get(draft.site.casefold(), draft.site)
    return encode(plan)


@router.post("/preview")
def preview(draft: Draft, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    return with_token(preview_plan(account, draft))


def save_weight(account, draft, plan, choice):
    candidates = [row["id"] for row in plan["candidates"]]
    if plan["requires_order"] and str(choice) not in candidates:
        raise HTTPException(422, {"field": "latest", "message": "Choose which weigh-in came last."})
    db, owner = account.db, account.user_id
    key = db.execute("""
        INSERT INTO weigh_ins(user_id, logged_on, recorded_at, weight, unit, approximate, notes)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (owner, draft.logged_on, draft.recorded_at, draft.weight.value, draft.weight.unit,
          draft.approximate, draft.notes)).fetchone()[0]
    latest = choice if plan["requires_order"] else plan["latest"]
    if latest == "new":
        latest = key
    if plan["requires_order"]:
        db.execute("""
            INSERT INTO weigh_in_order(user_id,logged_on,latest_id,candidates)
            VALUES (%s,%s,%s,%s) ON CONFLICT (user_id,logged_on) DO UPDATE
            SET latest_id=excluded.latest_id,candidates=excluded.candidates
        """, (owner, draft.logged_on, latest, [key if item == "new" else UUID(item) for item in candidates]))
    newest_day = db.execute("SELECT max(logged_on) FROM weigh_ins WHERE user_id=%s", (owner,)).fetchone()[0]
    return {"ids": [key], "current_weight_id": latest if draft.logged_on == newest_day else None}


def save_measurements(account, draft, site):
    ids = []
    for reading in draft.readings:
        ids.append(account.db.execute("""
            INSERT INTO circumferences(user_id,logged_on,site,side,flexed,measurement,unit,approximate,notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """, (account.user_id, draft.logged_on, site, reading.side, reading.flexed, reading.value,
              reading.unit, reading.approximate, draft.notes)).fetchone()[0])
    return {"ids": ids}


def save_nutrition(account, draft, plan, replace):
    db, owner = account.db, account.user_id
    values = (draft.protein_g, draft.carbohydrate_g, draft.fat_g, draft.supplied_kcal, draft.notes)
    if saved := plan["existing"]:
        key = saved["id"]
        if plan["requires_replacement"]:
            if not replace:
                raise HTTPException(422, {"field": "replace", "message": "Confirm replacement of the saved summary."})
            db.execute("""
                INSERT INTO nutrition_revisions(user_id,nutrition_id,revision,previous)
                SELECT user_id,id,revision,to_jsonb(nutrition) - ARRAY['user_id','id','revision']
                FROM nutrition WHERE user_id=%s AND id=%s
            """, (owner, key))
            db.execute("""
                UPDATE nutrition SET protein_g=%s,carbohydrate_g=%s,fat_g=%s,supplied_kcal=%s,notes=%s
                WHERE user_id=%s AND id=%s
            """, (*values, owner, key))
    else:
        key = db.execute("""
            INSERT INTO nutrition(user_id,logged_on,protein_g,carbohydrate_g,fat_g,supplied_kcal,notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """, (owner, draft.logged_on, *values)).fetchone()[0]
    return {"ids": [key]}


@router.post("/save")
def save(data: Confirmation, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    draft = data.draft
    operation = "manual-" + draft.kind
    if prior := prior_result(account, data.submission_id, operation):
        return prior
    plan = preview_plan(account, draft)
    check_plan(plan, data.token)
    if isinstance(draft, WeighIn):
        result = save_weight(account, draft, plan, data.latest)
    elif isinstance(draft, Measurement):
        result = save_measurements(account, draft, plan["site"])
    else:
        result = save_nutrition(account, draft, plan, data.replace)
    return remember(account, data.submission_id, operation, result)
