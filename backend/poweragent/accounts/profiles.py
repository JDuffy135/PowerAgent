"""Account-scoped profile reads, previews and atomic first-login setup."""
from datetime import date
import re
from decimal import Decimal, localcontext
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import (AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictBool,
                      StringConstraints, model_validator)

from poweragent.accounts.auth import ExpectedAccount, Owner, account_info
from poweragent.core.units import display_quantity

router = APIRouter(prefix="/api/profile")
Positive = Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=12)]
Duration = Annotated[Decimal, Field(ge=0, max_digits=24, decimal_places=12)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
LongText = Annotated[str, StringConstraints(max_length=20000)]
Category = Literal["short", "average", "long"]
Proportion = Literal["torso", "femur", "wingspan"]
DisplayUnits = Literal["imperial", "metric"]
WeightUnit = Literal["lb", "kg"]
Squat = Literal["low_bar", "high_bar"]
Deadlift = Literal["conventional", "sumo"]

DEFAULTS = {
    "torso": (Decimal("51"), Decimal("54")),
    "femur": (Decimal("23.2"), Decimal("24.2")),
    "wingspan": (Decimal("98"), Decimal("103")),
}
LIFTS = {
    "low_bar": "Low-bar squat", "high_bar": "High-bar squat", "bench": "Bench press",
    "conventional": "Conventional deadlift", "sumo": "Sumo deadlift",
}


def calendar_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Enter a calendar date.")
    return value


CalendarDate = Annotated[date, BeforeValidator(calendar_date)]


def likely_date(value, today=None):
    """The latest occurrence of the same month and day. Leap days can reach further back."""
    today = today or date.today()
    for year in range(today.year, today.year - 9, -1):
        try:
            found = value.replace(year=year)
        except ValueError:
            continue
        if found <= today:
            return found


def recorded_date(value):
    """Refuse a mistyped year such as 0202 and name the likely date for the person to choose."""
    if not 1900 <= value.year <= 2099:
        raise ValueError(f"The year {value.year:04} looks mistyped. Did you mean {likely_date(value)}?")
    return value


RecordedDate = Annotated[CalendarDate, AfterValidator(recorded_date)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Quantity(Input):
    value: Positive
    unit: WeightUnit


class Length(Input):
    value: Positive
    unit: Literal["in", "cm"]


class Height(Input):
    value: Duration
    unit: Literal["in", "cm"]
    feet: int | None = Field(default=None, ge=0, le=999)

    @model_validator(mode="after")
    def valid_parts(self):
        if self.feet is not None and (self.unit != "in" or self.value >= 12):
            raise ValueError("Enter fewer than 12 inches with feet.")
        if not self.feet and not self.value:
            raise ValueError("Enter a positive height.")
        return self


class Sport(Input):
    name: ShortText
    years: Duration


class Background(Input):
    lifting_years: Duration | None = None
    sports: list[Sport] = Field(default_factory=list, max_length=100)
    weight_class: Quantity | None = None
    notes: LongText | None = None
    lifetime_natural: StrictBool | None = None
    on_cycle: StrictBool | None = None
    current_drugs: LongText | None = None
    drug_history: LongText | None = None


class ProportionAnswer(Input):
    measurement: Length | None = None
    self_reported: Category | None = None

    @model_validator(mode="after")
    def one_method(self):
        if self.measurement is not None and self.self_reported is not None:
            raise ValueError("Choose a measurement or a self-reported category.")
        return self


class Limits(Input):
    lower: Positive
    upper: Positive

    @model_validator(mode="after")
    def ordered(self):
        if self.lower >= self.upper:
            raise ValueError("The upper limit must exceed the lower limit.")
        return self


class Proportions(Input):
    height: Height
    proportions: dict[Proportion, ProportionAnswer] = Field(default_factory=dict)
    thresholds: dict[Proportion, Limits] = Field(default_factory=dict)


class Settings(Proportions):
    birth_date: CalendarDate
    gender: ShortText
    display_units: DisplayUnits
    import_weight_unit: WeightUnit = "lb"
    background: Background = Field(default_factory=Background)
    squat: Squat | None = None
    deadlift: Deadlift | None = None


class Setup(Settings):
    initial_weight: Quantity
    weigh_date: RecordedDate | None = None


class Edit(Settings):
    revision: int | None


def problem(field, message):
    raise HTTPException(422, {"field": field, "message": message})


def age_on(birth, today):
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def classify(height, proportions, thresholds):
    results = {}
    with localcontext() as context:
        context.prec = 100
        height_cm = (height.value + 12 * (height.feet or 0)) * (
            Decimal("2.54") if height.unit == "in" else 1)
        for key, answer in proportions.items():
            custom = thresholds.get(key)
            lower, upper = (custom.lower, custom.upper) if custom else DEFAULTS[key]
            if answer.measurement:
                length = answer.measurement
                scaled = 100 * length.value * (Decimal("2.54") if length.unit == "in" else 1)
                category = "short" if scaled < lower * height_cm else (
                    "long" if scaled > upper * height_cm else "average")
                results[key] = dict(category=category, method="measured",
                                    rule="custom" if custom else "default",
                                    ratio=format(scaled / height_cm, ".2f"))
            elif answer.self_reported:
                results[key] = dict(category=answer.self_reported, method="self_reported")
    return results


def weigh_ins_on(cursor, owner, day=None):
    return cursor.execute("""
        SELECT w.id, w.revision, w.logged_on, w.recorded_at, w.weight, w.unit, w.weight_lb, w.notes,
            w.approximate, o.latest_id, o.candidates
        FROM weigh_ins w LEFT JOIN weigh_in_order o USING (user_id, logged_on)
        WHERE w.user_id=%(owner)s AND w.logged_on=coalesce(%(day)s, (
            SELECT max(logged_on) FROM weigh_ins WHERE user_id=%(owner)s))
        ORDER BY w.recorded_at DESC NULLS LAST, w.id
    """, {"owner": owner, "day": day}).fetchall()


def latest_candidates(readings):
    latest_time = max((row["recorded_at"] for row in readings if row["recorded_at"] is not None),
                      default=None)
    return [row for row in readings if row["recorded_at"] in (None, latest_time)]


def latest_reading(readings):
    candidates = latest_candidates(readings)
    if len(candidates) < 2:
        return (candidates[0] if candidates else None), False
    ids = {row["id"] for row in candidates}
    for row in candidates:
        if row["id"] == row["latest_id"] and ids <= set(row["candidates"]):
            return row, False
    return None, True


def read_profile(account, info):
    with account.db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute("""
            SELECT p.*, s.id AS active_squat, b.id AS active_bench,
                d.id AS active_deadlift, s.starter_key AS squat, d.starter_key AS deadlift,
                s.name AS squat_name, b.name AS bench_name, d.name AS deadlift_name
            FROM profiles p
            LEFT JOIN exercises s ON s.user_id=p.user_id AND s.id=(
                SELECT exercise_id FROM competition_preferences
                WHERE user_id=p.user_id AND slot='squat' AND effective_on <= current_date
                ORDER BY effective_on DESC LIMIT 1)
            LEFT JOIN exercises b ON b.user_id=p.user_id AND b.id=(
                SELECT exercise_id FROM competition_preferences
                WHERE user_id=p.user_id AND slot='bench' AND effective_on <= current_date
                ORDER BY effective_on DESC LIMIT 1)
            LEFT JOIN exercises d ON d.user_id=p.user_id AND d.id=(
                SELECT exercise_id FROM competition_preferences
                WHERE user_id=p.user_id AND slot='deadlift' AND effective_on <= current_date
                ORDER BY effective_on DESC LIMIT 1)
            WHERE p.user_id=%s
        """, (account.user_id,)).fetchone() or {}
        readings = weigh_ins_on(cursor, account.user_id)
        reading, ambiguous = latest_reading(readings)
    system = row.get("display_units")
    height = None
    shown_height = None
    if row.get("height") is not None:
        height = Height(value=row["height"], unit=row["height_unit"], feet=row["height_feet"])
        shown_height = display_quantity(row["height_in"], "in", system,
                                        entered=height.value if height.feet is None else None,
                                        unit=height.unit)
    proportions = row.get("proportions", {})
    thresholds = row.get("proportion_thresholds", {})
    proportion_displays = {}
    for key, answer in proportions.items():
        if measurement := answer.get("measurement"):
            proportion_displays[key] = display_quantity(
                row[f"{key}_in"], "in", system, entered=Decimal(measurement["value"]),
                unit=measurement["unit"])
    background = row.get("background", {})
    weight_class = background.get("weight_class")
    class_display = display_quantity(
        row["weight_class_lb"], "lb", system, entered=Decimal(weight_class["value"]),
        unit=weight_class["unit"]) if weight_class else None
    birth = row.get("birth_date")
    current = None
    if reading:
        current = {
            "id": reading["id"], "date": reading["logged_on"], "time": reading["recorded_at"],
            "original": {"value": str(reading["weight"]), "unit": reading["unit"]},
            "display": display_quantity(reading["weight_lb"], "lb", system,
                                        entered=reading["weight"], unit=reading["unit"]),
        }
    return {
        "today": info["today"], "signup_date": info["signup_date"],
        "setup_complete": info["setup_complete"], "revision": row.get("revision"),
        "birth_date": birth, "age": age_on(birth, info["today"]) if birth else None,
        "gender": row.get("gender"), "height": height.model_dump(mode="json") if height else None,
        "height_display": shown_height, "display_units": system,
        "import_weight_unit": row.get("import_weight_unit", "lb"),
        "background": background, "proportions": proportions, "thresholds": thresholds,
        "proportion_displays": proportion_displays, "weight_class_display": class_display,
        "defaults": {key: dict(lower=str(bounds[0]), upper=str(bounds[1])) for key, bounds in DEFAULTS.items()},
        "classifications": classify(
            height, {k: ProportionAnswer(**v) for k, v in proportions.items()},
            {k: Limits(**v) for k, v in thresholds.items()}) if height else {},
        "current_weight": current, "weight_ambiguous": ambiguous,
        "squat": row.get("squat"), "deadlift": row.get("deadlift"),
        "competition_lifts": [
            {"id": row[f"active_{slot}"], "name": row[f"{slot}_name"]}
            for slot in ("squat", "bench", "deadlift") if row.get(f"active_{slot}")
        ],
    }


def ensure_lift(account, key):
    if key is None:
        return None
    db = account.db
    inserted = db.execute("""
        INSERT INTO exercises(user_id, starter_key, name) VALUES (%s,%s,%s)
        ON CONFLICT (user_id, starter_key) DO NOTHING RETURNING id
    """, (account.user_id, key, LIFTS[key])).fetchone()
    if inserted:
        return inserted[0]
    return db.execute("SELECT id FROM exercises WHERE user_id=%s AND starter_key=%s",
                      (account.user_id, key)).fetchone()[0]


def save_profile(account, data, info):
    if data.birth_date > info["today"]:
        problem("birth_date", "Enter a birth date on or before today.")
    db = account.db
    existing = db.execute("""
        SELECT revision, competition_squat, competition_bench, competition_deadlift
        FROM profiles WHERE user_id=%s FOR UPDATE
    """, (account.user_id,)).fetchone()
    if isinstance(data, Edit) and data.revision != (existing[0] if existing else None):
        raise HTTPException(409, "Profile changed in another session. Reload Profile to see the latest settings.")
    chosen = []
    added = []
    for field, key, current in zip(
        ("squat", "bench", "deadlift"), (data.squat, "bench", data.deadlift),
        existing[1:] if existing else (None, None, None),
    ):
        if current and field != "bench":
            prior = db.execute("""
                SELECT e.starter_key FROM competition_preferences p JOIN exercises e
                    ON (e.user_id,e.id)=(p.user_id,p.exercise_id)
                WHERE p.user_id=%s AND p.slot=%s AND p.effective_on <= current_date
                ORDER BY p.effective_on DESC LIMIT 1
            """, (account.user_id, field)).fetchone()[0]
            if key != prior:
                problem(field, "An existing competition lift requires a dated role change in the exercise library.")
        chosen.append(current or ensure_lift(account, key))
        if not current and chosen[-1]:
            added.append((field, chosen[-1]))

    background = data.background.model_dump(mode="json")
    if data.background.on_cycle is not True:
        background["current_drugs"] = None
    db.execute("""
        INSERT INTO profiles(user_id, birth_date, gender, height, height_unit, height_feet,
            display_units, import_weight_unit, background, proportions, proportion_thresholds,
            competition_squat, competition_bench, competition_deadlift)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (user_id) DO UPDATE SET birth_date=EXCLUDED.birth_date, gender=EXCLUDED.gender,
            height=EXCLUDED.height, height_unit=EXCLUDED.height_unit, height_feet=EXCLUDED.height_feet,
            display_units=EXCLUDED.display_units, import_weight_unit=EXCLUDED.import_weight_unit,
            background=EXCLUDED.background, proportions=EXCLUDED.proportions,
            proportion_thresholds=EXCLUDED.proportion_thresholds,
            competition_squat=EXCLUDED.competition_squat, competition_bench=EXCLUDED.competition_bench,
            competition_deadlift=EXCLUDED.competition_deadlift
    """, (account.user_id, data.birth_date, data.gender, data.height.value, data.height.unit,
          data.height.feet, data.display_units, data.import_weight_unit, Jsonb(background),
          Jsonb({key: value.model_dump(mode="json") for key, value in data.proportions.items()}),
          Jsonb({key: value.model_dump(mode="json") for key, value in data.thresholds.items()}),
          *chosen))
    if isinstance(data, Setup):
        db.execute("SELECT seed_exercise_library(%s)", (account.user_id,))
    elif added:
        for slot, lift in added:
            db.execute("""
                INSERT INTO competition_preferences VALUES (%s,%s,'-infinity',%s)
                ON CONFLICT DO NOTHING
            """, (account.user_id, slot, lift))
            db.execute("""
                INSERT INTO exercise_settings VALUES (%s,%s,'type','-infinity','"competition"')
                ON CONFLICT (user_id,exercise_id,setting,effective_on) DO UPDATE SET value=EXCLUDED.value
            """, (account.user_id, lift))
        db.execute("UPDATE accounts SET library_revision=library_revision+1 WHERE user_id=%s",
                   (account.user_id,))


@router.get("")
def profile(account: Owner, expected: ExpectedAccount):
    return read_profile(account, account_info(account, expected))


@router.post("/setup")
def setup(data: Setup, account: Owner, expected: ExpectedAccount):
    info = account_info(account, expected)
    # The account row serializes setup across tabs and API processes. Any
    # failure rolls back this gate, the selected identities and the weigh-in.
    first = account.db.execute("""
        UPDATE accounts SET setup_complete=true
        WHERE user_id=%s AND NOT setup_complete RETURNING user_id
    """, (account.user_id,)).fetchone()
    if first:
        logged_on = data.weigh_date or info["signup_date"]
        if logged_on > info["signup_date"]:
            problem("weigh_date", "Use the signup date or an earlier measurement date.")
        save_profile(account, data, info)
        account.db.execute("""
            INSERT INTO weigh_ins(user_id, logged_on, weight, unit) VALUES (%s,%s,%s,%s)
        """, (account.user_id, logged_on, data.initial_weight.value, data.initial_weight.unit))
    return {"setup_complete": True}


@router.post("/settings")
def settings(data: Edit, account: Owner, expected: ExpectedAccount):
    info = account_info(account, expected)
    if not info["setup_complete"]:
        raise HTTPException(409, "Finish profile setup first.")
    account.db.execute("SELECT user_id FROM accounts WHERE user_id=%s FOR UPDATE", (account.user_id,))
    save_profile(account, data, info)
    return read_profile(account, info)


@router.post("/preview")
def preview(data: Proportions, account: Owner, expected: ExpectedAccount):
    account_info(account, expected)
    return classify(data.height, data.proportions, data.thresholds)
