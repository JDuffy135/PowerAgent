"""Account-scoped analytics. Trends and Chat call the same selection and calculations."""
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
import json
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import Field

from poweragent.analytics import training_math as tm
from poweragent.accounts.auth import ExpectedAccount, Owner
from poweragent.training.exercises import EMPTY_MUSCLES, Muscle, Role
from poweragent.training.periods import Input, RECORD_TABLES, Scope, period_rows, permitted, require_row, rows, state
from poweragent.accounts.profiles import CalendarDate, latest_reading
from poweragent.core.units import METRIC, display_quantity

router = APIRouter(prefix="/api/analytics")
SLOTS = ("squat", "bench", "deadlift")
SLOT_EQUIPMENT = {"squat": ("belt",), "bench": ("elbow_wraps",), "deadlift": ("straps", "belt")}
RANGE = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}):([0-9]{4}-[0-9]{2}-[0-9]{2})")
Use = Literal["used", "not_used"]
Count = Annotated[int, Field(ge=1, le=2147483647)]  # Query strings need the lenient form of Number.
Rating = Annotated[Decimal, Field(ge=0, le=10, max_digits=6, decimal_places=4)]
SET_FIELDS = ("position", "round_number", "purpose", "notes", "execution_side", "resistance", "setting", "setting_kind",
              "reported_reps", "full_reps", "partial", "partial_fraction", "missed", "outcome", "result_text",
              "duration_input", "approximate_duration", "approximate_distance", "straps", "belt", "elbow_wraps")


class Equipment(Input):
    straps: Use | None = None
    belt: Use | None = None
    elbow_wraps: Use | None = None

    def equipment(self, fields=tm.EQUIPMENT):
        return {field: getattr(self, field) == "used" for field in fields if getattr(self, field)}


class SetFilters(Equipment):
    exercise_id: list[UUID] = Field(default_factory=list, max_length=100)
    role: Role | Literal["unclassified"] | None = None
    muscle: Muscle | None = None
    muscle_list: Literal["either", "primary", "secondary"] = "either"
    activity: Literal["all", "exercise", "cardio"] = "all"
    purpose: list[Literal["warmup", "top", "backdown", "working", "unlabeled"]] = Field(default_factory=list)
    min_rpe: Rating | None = None


class Dates(Input):
    first: CalendarDate | None = None
    last: CalendarDate | None = None
    block_id: UUID | None = None
    phase_id: UUID | None = None
    scope: Scope = "assigned"


class BodyQuery(Dates):
    # Which records set the start when no first date is chosen.
    kind: Literal["bodyweight", "measurements", "nutrition"] | None = None


class Selection(SetFilters, Dates):
    week: Count | None = None
    day: list[Count] = Field(default_factory=list)


class TrainingQuery(Selection):
    include_sets: bool = False
    effort_threshold: Rating = Decimal(8)


class StrengthQuery(Selection):
    reps: list[Annotated[int, Field(ge=1, le=1000)]] = Field(default_factory=lambda: list(range(1, 11)), max_length=50)


class AnnualQuery(Equipment):
    first: CalendarDate | None = None
    last: CalendarDate | None = None


class CompareQuery(SetFilters):
    period: list[str] = Field(min_length=1, max_length=12)
    scope: Scope = "assigned"
    include_sets: bool = False


def plain_json(value):
    if isinstance(value, (UUID, Decimal)):
        return str(value)
    return value.isoformat()


def respond(data):
    """Write the response once. FastAPI's encoder walks large evidence twice."""
    return Response(json.dumps(data, default=plain_json, ensure_ascii=False), media_type="application/json")


# Presentation. Rounding happens here only.

def exact(value):
    """At least 28 significant digits, without trailing zeros or an exponent."""
    with localcontext() as context:
        context.prec = 34
        number = (Decimal(value.numerator) / value.denominator).normalize()
        return format(number, "f")


def quantity(value, unit, system, entered=None, entered_unit=None, suffix=""):
    """Exact canonical value beside a rounded value in the display unit."""
    if value is None:
        return None
    text = exact(abs(value))
    shown = display_quantity(Decimal(text), unit, system, entered=entered, unit=entered_unit)
    sign = "-" if value < 0 else ""
    return {"value": sign + text, "unit": unit + suffix,
            "display": {"value": sign + shown["value"], "unit": shown["unit"] + suffix}}


def plain(value, places=2):
    if value is None:
        return None
    text = exact(value)
    shown = Decimal(text).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return {"value": text, "display": format(shown.normalize() if shown else Decimal(0), "f")}


class Present:
    def __init__(self, system):
        self.system = system

    def weight(self, value):
        return quantity(value, "lb", self.system)

    def best(self, result, measure="weight"):
        if result is None:
            return None
        value = result["value"]
        shown = self.weight(value) if measure == "weight" else plain(value)
        return {**result, "value": shown}

    def event(self, event, measure="weight"):
        value = self.weight if measure == "weight" else plain
        return {**event, "value": value(event["value"]), "previous": self.best(event["previous"], measure),
                "increase": value(event["increase"]) if event["increase"] is not None else None}

    def group(self, item, measure="weight"):
        """A record group holds the overall best, period best and dated labels."""
        return {**item, "overall": self.best(item["overall"], measure), "period": self.best(item["period"], measure),
                **({"events": [self.event(e, measure) for e in item["events"]]} if "events" in item else {})}

    def change(self, value, unit="lb", suffix=""):
        if value is None:
            return None
        return {"difference": quantity(value["difference"], unit, self.system, suffix=suffix)
                if unit else plain(value["difference"]), "percent": plain(value["percent"], 1)}

    def strength(self, result):
        series = []
        for item in result["series"]:
            series.append({
                **item, "measures": {name: self.group(value) for name, value in item["measures"].items()},
                "rep_records": {mode: [self.group(value) for value in values]
                                for mode, values in item["rep_records"].items()},
                "reps_at_load": [{**self.group(value, "reps"), "load": self.weight(value["load"])}
                                 for value in item["reps_at_load"]],
                "sessions": [{**point, **{name: self.best(point[name]) for name in tm.SERIES}}
                             for point in item["sessions"]],
            })
        other = [{**self.group(item, "reps"), "amount": self.weight(item["amount"])
                  if item["kind"] == "assistance" else item["amount"]} for item in result["other_resistance"]]
        return {**result, "series": series, "other_resistance": other}

    def endpoints(self, result):
        windows = {name: {**result[name], "best": self.best(result[name]["best"]),
                          "nearest": self.best(result[name]["nearest"])} for name in ("opening", "closing")}
        return {**result, **windows, "change": self.change(result["change"]),
                "peak": self.best(result["peak"]), "latest": self.best(result["latest"])}

    def annual(self, result):
        return {**result, "series": {name: self.endpoints(value) for name, value in result["series"].items()},
                "heaviest_attempt": self.best(result["heaviest_attempt"]),
                "same_rep_comparisons": [{**item, "opening": self.best(item["opening"]),
                                          "closing": self.best(item["closing"]), "change": self.change(item["change"])}
                                         for item in result["same_rep_comparisons"]]}

    def volume(self, result):
        return {**result, "load_volume": [{**item, "value": quantity(item["value"], "lb", self.system, suffix="·reps")}
                                          for item in result["load_volume"]]}

    def frequency(self, result):
        return {**result, **{key: plain(result[key]) for key in ("dates_per_week", "sessions_per_week")}}

    def timed(self, items):
        shown = []
        for item in items:
            pace = item["seconds_per_mile"]
            metric = self.system == "metric"
            shown.append({
                **item, "seconds": plain(item["seconds"]), "distance": quantity(item["miles"], "mi", self.system),
                "pace": None if pace is None else {
                    "seconds_per_mile": exact(pace), "display": {
                        "seconds": plain(pace / Fraction(METRIC["mi"][1]) if metric else pace)["display"],
                        "per": "km" if metric else "mi"}},
                "longest": [{**effort, "load": self.weight(effort["load"]), "seconds": plain(effort["value"])}
                            for effort in item["longest"]],
            })
            shown[-1]["dates"] = [{**day, "seconds": plain(day["seconds"]),
                                   "distance": quantity(day["miles"], "mi", self.system)} for day in item["dates"]]
            for day in shown[-1]["dates"]:
                day.pop("miles")
            for key in ("miles", "seconds_per_mile"):
                shown[-1].pop(key)
            for effort in shown[-1]["longest"]:
                effort.pop("value")
        return shown

    def estimates(self, sets):
        """How each estimate was calculated, keyed by the performed set."""
        found = {}
        for row in sets:
            entry = {"performed_reps": row["full_reps"]}
            for name, series in (("unadjusted", tm.unadjusted), ("adjusted", tm.adjusted)):
                result, reason = series(row)
                entry[name] = ({"calculation_reps": exact(result["count"]), "formula": result["formula"],
                                "e1rm": self.weight(result["value"])} if result else {"unavailable": reason})
            found[str(row["id"])] = entry
        return found

    def evidence(self, sets):
        found = {}
        for row in sets:
            effort = {"rating": row["rpe_input"], "kind": row["rpe_kind"], "value": row["rpe"], "upper": row["rpe_end"],
                      "status": "reported" if row["rpe_kind"] else tm.effort(row)}
            found[str(row["id"])] = {
                "workout_id": row["workout_id"], "activity_id": row["activity_id"], "exercise_id": row["exercise_id"],
                "exercise": row["exercise"], "on": row["logged_on"], "approximate_date": row["approximate_date"],
                "activity_position": row["activity_position"], "type": row["role"], "result": row["result"],
                "activity_notes": row["activity_notes"], "equipment": row["equipment"],
                "load": None if row["load"] is None else {
                    **quantity(row["load_lb"], "lb", self.system, row["load"], row["load_unit"]),
                    "entered": {"value": row["load"], "unit": row["load_unit"]},
                    "convention": row["load_meaning"], "approximate": row["approximate_load"]},
                "distance": None if row["distance"] is None else {
                    **quantity(row["miles"], "mi", self.system, row["distance"], row["distance_unit"]),
                    "entered": {"value": row["distance"], "unit": row["distance_unit"]}},
                "effort": effort, **{field: row[field] for field in SET_FIELDS},
            }
        return found


# Reading saved history

class Timeline:
    """Dated values that begin at negative infinity for imported history."""
    def __init__(self):
        self.days, self.values = [], []

    def add(self, day, value):
        self.days.append(day)
        self.values.append(value)

    def at(self, day, default=None):
        index = bisect_right(self.days, day) - 1
        return self.values[index] if index >= 0 else default


def effective(value):
    return date.min if value == "-infinity" else date.fromisoformat(value)


class History:
    """Current accepted records, read once under a shared account lock.

    Every history writer takes the account row exclusively, so the separate reads below
    describe one state. Pending import values never reach the tables read here.
    """
    def __init__(self, account, today, exercises=None):
        self.account, self.today = account, today
        account.db.execute("SELECT 1 FROM accounts WHERE user_id=%s FOR SHARE", (account.user_id,))
        self.system = account.db.execute("SELECT display_units FROM profiles WHERE user_id=%s",
                                         (account.user_id,)).fetchone()[0]
        self.present = Present(self.system)
        self.blocks = period_rows(account, "blocks")
        self.phases = period_rows(account, "phases")
        self.exercises = {row["id"]: row for row in rows(account, """
            SELECT id,name,manufacturer,machine,grip,execution,distinguishing_label,starter_key
            FROM exercises WHERE user_id=%s ORDER BY lower(name),id""")}
        for key in exercises or ():
            require_row(self.exercises.values(), key, "Exercise")
        self.settings()
        self.workouts = {row["id"]: row for row in rows(account, """
            SELECT w.id,w.revision,w.logged_on,w.approximate_date,w.description,w.block_id,w.week,
                w.explicitly_unassigned,
                ARRAY(SELECT day FROM program_days d WHERE (d.user_id,d.workout_id)=(w.user_id,w.id) ORDER BY day) AS days,
                EXISTS (SELECT FROM source_occurrences o WHERE (o.user_id,o.workout_id)=(w.user_id,w.id)
                        AND o.pending IS NOT NULL) AS pending_review
            FROM workouts w WHERE w.user_id=%s AND w.logged_on<=%s ORDER BY w.logged_on,w.id""", (today,))}
        # Read each table once and match rows here. A database join of these tables turned
        # quadratic when its statistics were stale, which is the state right after an import.
        chosen = set(exercises) if exercises is not None else None
        activities = {row["id"]: row for row in rows(account, """
            SELECT id,workout_id,exercise_id,kind,position,notes,equipment FROM activities WHERE user_id=%s""")
            if row["workout_id"] in self.workouts and (chosen is None or row["exercise_id"] in chosen)}
        found = []
        for row in rows(account, "SELECT * FROM activity_sets WHERE user_id=%s") if activities else ():
            if activity := activities.get(row["activity_id"]):
                workout = self.workouts[row["workout_id"]]
                found.append({**row, "exercise_id": activity["exercise_id"], "kind": activity["kind"],
                              "activity_position": activity["position"], "activity_notes": activity["notes"],
                              "equipment": activity["equipment"], "logged_on": workout["logged_on"],
                              "exercise": self.exercises[activity["exercise_id"]]["name"],
                              "approximate_date": workout["approximate_date"]})
        found.sort(key=lambda row: (row["logged_on"], row["workout_id"], row["activity_position"], row["position"]))
        self.sets = [tm.prepare(row, self.settings_on(row["exercise_id"], row["logged_on"])) for row in found]

    def settings(self):
        self.timelines = defaultdict(Timeline)
        for row in rows(self.account, """
                SELECT exercise_id,setting,effective_on::text AS on_date,value FROM exercise_settings
                WHERE user_id=%s ORDER BY exercise_settings.effective_on"""):
            self.timelines[row["exercise_id"], row["setting"]].add(effective(row["on_date"]), row["value"])
        self.links = defaultdict(lambda: defaultdict(Timeline))
        for row in rows(self.account, """
                SELECT exercise_id,target_id,effective_on::text AS on_date,linked FROM exercise_links
                WHERE user_id=%s ORDER BY exercise_links.effective_on"""):
            self.links[row["exercise_id"]][row["target_id"]].add(effective(row["on_date"]), row["linked"])

    def settings_on(self, exercise, day):
        links = self.links[exercise] if exercise in self.links else {}
        muscles = self.timelines.get((exercise, "muscles"))
        role = self.timelines.get((exercise, "type"))
        return {"type": role.at(day) if role else None,
                "muscles": muscles.at(day, EMPTY_MUSCLES) if muscles else EMPTY_MUSCLES,
                "links": {target for target, timeline in links.items() if timeline.at(day, False)}}

    def roles(self, exercise, first, last):
        """Label the dates on which an exercise held each type."""
        timeline = self.timelines.get((exercise, "type"))
        starts = [day for day in (timeline.days if timeline else []) if first < day <= last]
        spans = []
        for start, end in zip([first, *starts], [*(day - timedelta(days=1) for day in starts), last]):
            role = timeline.at(start) if timeline else None
            if spans and spans[-1]["type"] == role:
                spans[-1]["last"] = end
            else:
                spans.append({"type": role, "first": start, "last": end})
        return spans

    def identity(self, key):
        return self.exercises[key]

    def withheld(self, kind="workout"):
        return self.account.db.execute("""
            SELECT count(*) FROM source_occurrences s JOIN uploads u ON (u.user_id,u.id)=(s.user_id,s.upload_id)
            WHERE s.user_id=%s AND s.pending IS NOT NULL AND u.record_type=%s
            AND num_nonnulls(s.workout_id,s.weight_id,s.measurement_id,s.nutrition_id)=0
        """, (self.account.user_id, kind)).fetchone()[0]


class Period:
    """An inclusive calendar range with optional block membership."""
    def __init__(self, history, dates, *, key=None, label=None):
        today = history.today
        first, last = dates.first, dates.last
        if first and last and first > last:
            raise HTTPException(422, "The first date must be on or before the last date.")
        self.named = []
        for kind, chosen in (("blocks", dates.block_id), ("phases", dates.phase_id)):
            if chosen:
                item = require_row(getattr(history, kind), chosen, "Period")
                self.named.append({"kind": kind, **{field: item.get(field) for field in (
                    "id", "revision", "name", "starts_on", "ends_on", "goal")}, "status": state(item, today)})
                first = max(first, item["starts_on"]) if first else item["starts_on"]
                if item["ends_on"]:
                    last = min(last, item["ends_on"]) if last else item["ends_on"]
        self.scheduled_last = last
        self.last = min(last or today, today)
        self.block = dates.block_id if dates.scope == "assigned" else None
        self.scope = "assigned" if self.block else "calendar"
        self.first, self.first_basis = first, "selected" if first else "earliest_record"
        self.key, self.label = key, label

    def bounds(self, earliest):
        if self.first is None:
            self.first = earliest
        return self

    def includes(self, row):
        return (self.first is None or self.first <= row["logged_on"]) and row["logged_on"] <= self.last

    def describe(self, history):
        days = tm.elapsed_days(self.first, self.last)
        result = {"key": self.key, "label": self.label, "first": self.first, "last": self.last if days else None,
                  "first_basis": self.first_basis, "elapsed_days": days, "scope": self.scope, "named": self.named,
                  "scheduled_last": self.scheduled_last, "through_today": self.last == history.today}
        if any(item["kind"] == "blocks" for item in self.named):
            block = next(item["id"] for item in self.named if item["kind"] == "blocks")
            outside = [row for row in history.workouts.values() if self.includes(row) and row["block_id"] != block]
            result["sessions_outside_block"] = {"count": len(outside), "workout_ids": [row["id"] for row in outside]}
        return result


def chosen_workouts(history, period, query):
    result = {}
    days = set(getattr(query, "day", ()))
    week = getattr(query, "week", None)
    for key, row in history.workouts.items():
        if not period.includes(row) or period.block and row["block_id"] != period.block:
            continue
        if week is not None and row["week"] != week or days and not days & set(row["days"]):
            continue
        result[key] = row
    return result


def set_filters(query):
    return dict(equipment=query.equipment(), purposes=set(query.purpose), role=query.role, muscle=query.muscle,
                muscle_list=query.muscle_list, min_rpe=None if query.min_rpe is None else Fraction(query.min_rpe))


def in_scope(sets, workouts, query):
    exercises = set(query.exercise_id)
    return [row for row in sets if row["workout_id"] in workouts
            and (not exercises or row["exercise_id"] in exercises)
            and query.activity in ("all", row["kind"])]


def active_filters(query):
    return query.model_dump(mode="json", exclude_none=True, exclude_defaults=True,
                            exclude={"first", "last", "include_sets", "effort_threshold", "period", "reps"})


def show_work(history, items):
    """Enough of one exercise to tell two sessions on a date apart."""
    def total(field):
        known = [row[field] for row in items if row[field] is not None]
        return sum(known) if known else None
    return {"exercise": items[0]["exercise"], "kind": items[0]["kind"], "sets": len(items),
            "seconds": plain(total("seconds")), "distance": quantity(total("miles"), "mi", history.system)}


def workout_evidence(history, keys):
    names = {block["id"]: block["name"] for block in history.blocks}
    result, work = {}, defaultdict(list)
    for row in history.sets:
        if row["workout_id"] in keys:
            work[row["workout_id"]].append(row)
    for key in sorted(keys, key=lambda key: (history.workouts[key]["logged_on"], str(key))):
        row = history.workouts[key]
        result[str(key)] = {"id": key, "revision": row["revision"], "on": row["logged_on"],
                            "approximate_date": row["approximate_date"], "description": row["description"],
                            "block_id": row["block_id"], "block": names.get(row["block_id"]), "week": row["week"],
                            "days": row["days"], "pending_review": row["pending_review"],
                            "work": [show_work(history, items) for items in
                                     tm.by_key(work[key], lambda row: row["exercise_id"]).values()],
                            "source": f"/api/sources/workouts/{key}"}
    return result


def boundary_dates(history, period):
    """Approximate dates that could fall on the other side of an endpoint."""
    if not period.first:
        return []
    return [{"workout_id": key, "on": row["logged_on"], "included": period.includes(row)}
            for key, row in history.workouts.items() if row["approximate_date"] and
            min(abs((row["logged_on"] - edge).days) for edge in (period.first, period.last)) <= tm.APPROXIMATE_REACH]


def training_result(history, period, query, threshold=Fraction(8), sets=None):
    """Exact totals for a period. Every set and session contributes once."""
    workouts = chosen_workouts(history, period, query)
    period.bounds(min((row["logged_on"] for row in workouts.values()), default=None))
    scoped = in_scope(history.sets if sets is None else sets, workouts, query)
    kept, dropped = tm.select_sets(scoped, **set_filters(query))
    warmups = "warmup" in query.purpose
    totals = tm.volume(kept, include_warmups=warmups)
    counted = set(totals["set_ids"])
    qualified = [row for row in kept if row["id"] in counted]
    return {"workouts": workouts, "kept": kept, "dropped": dropped, "volume": totals,
            "effort": tm.effort_summary(qualified, threshold),
            "frequency": tm.frequency(kept, workouts, period.first, period.last), "timed": tm.timed_work(kept),
            "qualified": qualified}


def without_ids(item):
    return {key: value for key, value in item.items() if key != "set_ids"}


def show_training(history, period, query, result):
    present = history.present
    workouts, kept, qualified = result["workouts"], result["kept"], result["qualified"]
    exercises, sessions = [], []
    for key, items in tm.by_key(kept, lambda row: row["exercise_id"]).items():
        totals = present.volume(tm.volume(items, include_warmups="warmup" in query.purpose))
        exercises.append({
            "exercise": history.identity(key), "types": sorted({row["role"] or "unclassified" for row in items}),
            "sets": totals["sets"], "full_reps": totals["full_reps"],
            "load_volume": [without_ids(item) for item in totals["load_volume"]],
            "training_dates": len({row["logged_on"] for row in items if row["performed"]})})
    for key, items in tm.by_key(qualified, lambda row: row["workout_id"]).items():
        totals = tm.volume(items, include_warmups=True)
        sessions.append({"workout_id": key, "on": workouts[key]["logged_on"], "sets": totals["sets"],
                         "full_reps": totals["full_reps"], "set_ids": totals["set_ids"],
                         "load_volume": present.volume(totals)["load_volume"]})
    # One charted date can hold several sessions.
    dates = []
    for on, items in tm.by_key(qualified, lambda row: row["logged_on"]).items():
        totals = tm.volume(items, include_warmups=True)
        dates.append({"on": on, "workout_ids": list(dict.fromkeys(row["workout_id"] for row in items)),
                      "sets": totals["sets"], "full_reps": totals["full_reps"],
                      "load_volume": [without_ids(item) for item in present.volume(totals)["load_volume"]]})
    performed = set(result["frequency"]["workout_ids"])
    days = tm.elapsed_days(period.first, period.last)
    logged = [row["logged_on"] for row in workouts.values()]
    return {
        "period": period.describe(history), "volume": present.volume(result["volume"]),
        "sets_per_week": plain(tm.rate(result["volume"]["sets"], days)),
        "effort": {**result["effort"], "threshold": plain(result["effort"]["threshold"])},
        "frequency": present.frequency(result["frequency"]), "timed": present.timed(result["timed"]),
        "exercises": sorted(exercises, key=lambda item: item["exercise"]["name"].lower()), "sessions": sessions,
        "dates": dates,
        "excluded_by_filters": tm.grouped(result["dropped"]),
        "coverage": {
            "saved_sessions": len(workouts), "first_saved": min(logged, default=None),
            "last_saved": max(logged, default=None),
            "sessions_without_matching_work": [key for key in workouts if key not in performed],
            "sessions_with_pending_review": [key for key, row in workouts.items() if row["pending_review"]],
            "approximate_dates_near_endpoints": boundary_dates(history, period),
        },
    }


def base(history, query):
    return {"today": history.today, "display_units": history.system, "filters": active_filters(query),
            "withheld_imports": history.withheld()}


@router.get("/options")
def options(account: Owner, expected: ExpectedAccount):
    """Choices for the Trends filters, with how much accepted work each exercise has."""
    today = permitted(account, expected)
    exercises = rows(account, """
        SELECT e.id,e.name,e.starter_key,e.grip,e.machine,e.distinguishing_label,count(s.id) AS sets,(
            SELECT value #>> '{}' FROM exercise_settings t WHERE (t.user_id,t.exercise_id)=(e.user_id,e.id)
            AND setting='type' AND effective_on<=current_date ORDER BY t.effective_on DESC LIMIT 1) AS type
        FROM exercises e LEFT JOIN activities a ON (a.user_id,a.exercise_id)=(e.user_id,e.id)
        LEFT JOIN activity_sets s ON (s.user_id,s.activity_id)=(a.user_id,a.id)
        WHERE e.user_id=%s GROUP BY e.id ORDER BY lower(e.name),e.id""")
    periods = {kind: [{**{key: item[key] for key in ("id", "name", "starts_on", "ends_on")},
                       "status": state(item, today)} for item in period_rows(account, kind)]
               for kind in ("blocks", "phases")}
    return respond({"today": today, "exercises": exercises, **periods})


@router.get("/training")
def training(query: Annotated[TrainingQuery, Query()], account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    history = History(account, today, query.exercise_id or None)
    period = Period(history, query)
    result = training_result(history, period, query, Fraction(query.effort_threshold))
    used = [row for row, _ in result["dropped"]] + result["kept"]
    return respond({**base(history, query), **show_training(history, period, query, result),
                   "workouts": workout_evidence(history, result["workouts"]),
                   **({"sets": history.present.evidence(used)} if query.include_sets else {})})


@router.get("/strength")
def strength(query: Annotated[StrengthQuery, Query()], account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    if not query.exercise_id:
        raise HTTPException(422, "Choose at least one exercise.")
    history = History(account, today, query.exercise_id)
    period = Period(history, query)
    workouts = chosen_workouts(history, period, query)
    period.bounds(min((row["logged_on"] for row in in_scope(history.sets, workouts, query)), default=None))
    comparable, dropped = tm.select_sets(in_scope(history.sets, history.workouts, query), **set_filters(query))
    results, used = [], {}
    for key in dict.fromkeys(query.exercise_id):
        mine = [row for row in comparable if row["exercise_id"] == key]
        selected = [row for row in mine if row["workout_id"] in workouts]
        first = period.first or today
        found = tm.strength(mine, selected, first, period.last, sorted(set(query.reps)))
        results.append({"exercise": history.identity(key), "types": history.roles(key, first, period.last)
                        if first <= period.last else [], **history.present.strength(found)})
        # Prior records can sit outside the range, so their sources come along.
        used.update({row["id"]: row for row in mine})
    outside = [(row, reason) for row, reason in dropped if row["workout_id"] in workouts]
    used.update({row["id"]: row for row, _ in outside})
    evidence = list(used.values())
    return respond({**base(history, query), "period": period.describe(history), "exercises": results,
                   "excluded_by_filters": tm.grouped(outside),
                   "approximate_dates_near_endpoints": boundary_dates(history, period),
                   "estimates": history.present.estimates(evidence), "sets": history.present.evidence(evidence),
                   "workouts": workout_evidence(history, {row["workout_id"] for row in evidence})})


def competition_spans(history, slot, first, last):
    """Which exercise held a slot on each date in the range."""
    found = rows(history.account, """
        SELECT exercise_id,effective_on::text AS on_date FROM competition_preferences
        WHERE user_id=%s AND slot=%s ORDER BY competition_preferences.effective_on""", (slot,))
    spans = []
    for index, row in enumerate(found):
        start = max(effective(row["on_date"]), first)
        end = min(effective(found[index + 1]["on_date"]) - timedelta(days=1), last) if index + 1 < len(found) else last
        if start > end:
            continue
        if spans and spans[-1]["exercise_id"] == row["exercise_id"]:
            spans[-1]["last"] = end
        else:
            spans.append({"exercise_id": row["exercise_id"], "first": start, "last": end})
    return spans


@router.get("/annual")
def annual(query: Annotated[AnnualQuery, Query()], account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    last = query.last or today
    first = query.first or tm.rolling_year(last)[0]
    if last > today:
        raise HTTPException(422, "Choose an end date on or before today.")
    if tm.elapsed_days(first, last) < 2 * tm.WINDOW:
        raise HTTPException(422, f"Choose at least {2 * tm.WINDOW} days so the opening and closing windows stay separate.")
    history = History(account, today)
    lifts, used = [], {}
    for slot in SLOTS:
        spans = competition_spans(history, slot, first, last)
        applied = query.equipment(SLOT_EQUIPMENT[slot])
        skipped = sorted(query.equipment().keys() - applied.keys())
        results = []
        for span in spans:
            mine, dropped = tm.select_sets([row for row in history.sets if row["exercise_id"] == span["exercise_id"]],
                                           equipment=applied)
            active = (date.min, today) if len(spans) == 1 else (span["first"], span["last"])
            result = tm.annual_lift(mine, active, first, last)
            dropped = [(row, reason) for row, reason in dropped
                       if first <= row["logged_on"] <= last and active[0] <= row["logged_on"] <= active[1]]
            interval = [row for row in mine if first <= row["logged_on"] <= last]
            results.append({**history.present.annual(result), "exercise": history.identity(span["exercise_id"]),
                            "competition_from": span["first"], "competition_through": span["last"],
                            "excluded_by_filters": tm.grouped(dropped)})
            referenced = {key for series in result["series"].values() for name in ("opening", "closing")
                          if series[name]["nearest"] for key in series[name]["nearest"]["set_ids"]}
            referenced |= {item["set_id"] for series in result["series"].values() for item in series["date_questions"]}
            used.update({row["id"]: row for row in [*interval, *(row for row, _ in dropped)]})
            used.update({row["id"]: row for row in mine if row["id"] in referenced})
        lifts.append({"slot": slot, "status": "pending" if not spans else "switched" if len(spans) > 1 else "single",
                      "filters_applied": applied, "filters_not_applicable": skipped, "exercises": results})
    evidence = sorted(used.values(), key=lambda row: (row["logged_on"], str(row["workout_id"]),
                                                      row["activity_position"], row["position"]))
    logged = [row["logged_on"] for row in history.workouts.values() if first <= row["logged_on"] <= last]
    return respond({**base(history, query), "first": first, "last": last, "window_days": tm.WINDOW, "lifts": lifts,
                   "coverage": {"first_saved": min(logged, default=None), "last_saved": max(logged, default=None),
                                "saved_sessions": len(logged)},
                   "estimates": history.present.estimates(evidence), "sets": history.present.evidence(evidence),
                   "workouts": workout_evidence(history, {row["workout_id"] for row in evidence})})


@router.get("/support/{exercise_id}")
def support(exercise_id: UUID, query: Annotated[TrainingQuery, Query()], account: Owner, expected: ExpectedAccount):
    """Separate the lift from work linked to it on each training date."""
    today = permitted(account, expected)
    history = History(account, today)
    require_row(history.exercises.values(), exercise_id, "Exercise")
    period = Period(history, query)
    threshold = Fraction(query.effort_threshold)
    related = [row for row in history.sets if row["exercise_id"] == exercise_id or exercise_id in row["links"]]
    combined = training_result(history, period, query, threshold, related)
    groups = {"lift": [row for row in related if row["exercise_id"] == exercise_id]}
    for row in related:
        if row["exercise_id"] != exercise_id:
            groups.setdefault(row["role"] or "unclassified", []).append(row)
    result = {}
    for name, items in groups.items():
        result[name] = show_training(history, period, query,
                                     training_result(history, period, query, threshold, items))
        for key in ("period", "coverage"):
            result[name].pop(key)
    used = [row for row, _ in combined["dropped"]] + combined["kept"]
    return respond({**base(history, query), "exercise": history.identity(exercise_id),
                   "period": period.describe(history), "groups": result,
                   "workouts": workout_evidence(history, {row["workout_id"] for row in used}),
                   **({"sets": history.present.evidence(used)} if query.include_sets else {})})


# Body context

NUTRIENTS = (("kcal", "kcal"), ("protein_g", "g"), ("carbohydrate_g", "g"), ("fat_g", "g"))


def calories(row):
    return row["estimated_kcal"] if row["supplied_kcal"] is None else row["supplied_kcal"]


def body_context(history, first, last):
    """Dated records in an interval. Profile weight and notes never fill a gap."""
    account, present, system = history.account, history.present, history.system
    if not tm.elapsed_days(first, last):
        first, last = history.today, history.today - timedelta(days=1)
    span = (first, last)

    def source(kind, row):
        return {"id": row["id"], "revision": row["revision"], "on": row["logged_on"], "notes": row["notes"],
                "source": f"/api/sources/{kind}/{row['id']}"}

    weights = rows(account, """
        SELECT w.*,o.latest_id,o.candidates FROM weigh_ins w LEFT JOIN weigh_in_order o USING (user_id,logged_on)
        WHERE w.user_id=%s AND w.logged_on BETWEEN %s AND %s ORDER BY w.logged_on,w.recorded_at NULLS LAST,w.id""", span)
    by_date = tm.by_key(weights, lambda row: row["logged_on"])
    weight = {"readings": [{**source("bodyweight", row), "recorded_at": row["recorded_at"],
                            "date_precision": row["date_precision"], "defaulted_day": row["date_precision"] == "month",
                            "approximate": row["approximate"],
                            **quantity(tm.pounds(row["weight"], row["unit"]), "lb", system, row["weight"], row["unit"]),
                            "entered": {"value": row["weight"], "unit": row["unit"]}} for row in weights],
              "dates": len(by_date), "change": None, "change_unavailable": None}
    if len(by_date) < 2:
        weight["change_unavailable"] = "needs_two_dates"
    else:
        ends = [latest_reading(by_date[day])[0] for day in (min(by_date), max(by_date))]
        if None in ends:
            weight["change_unavailable"] = "reading_order"
        else:
            weight["change"] = {
                "from": {"id": ends[0]["id"], "on": ends[0]["logged_on"]},
                "to": {"id": ends[1]["id"], "on": ends[1]["logged_on"]},
                "defaulted_day": any(row["date_precision"] == "month" for row in ends),
                "approximate": any(row["approximate"] or row["date_precision"] == "approximate" for row in ends),
                **present.change(tm.change(*(tm.pounds(row["weight"], row["unit"]) for row in ends)))}

    sites = []
    found = rows(account, """SELECT * FROM circumferences WHERE user_id=%s AND logged_on BETWEEN %s AND %s
                             ORDER BY logged_on,id""", span)
    inches = lambda row: Fraction(row["measurement"]) / (Fraction(METRIC["in"][1]) if row["unit"] == "cm" else 1)
    for (_, side, flexed), items in tm.by_key(found, lambda row: (
            " ".join(row["site"].casefold().split()), row["side"], row["flexed"])).items():
        dates = tm.by_key(items, lambda row: row["logged_on"])
        ends = [dates[min(dates)], dates[max(dates)]]
        settled = len(dates) > 1 and all(len({inches(row) for row in end}) == 1 for end in ends)
        difference = tm.change(*(inches(end[0]) for end in ends)) if settled else None
        sites.append({
            "site": items[-1]["site"], "side": side, "flexed": flexed,
            "missing_context": [name for name, value in (("side", side), ("flexed", flexed)) if value is None],
            "readings": [{**source("measurements", row), "approximate": row["approximate"],
                          "approximate_date": row["approximate_date"],
                          **quantity(inches(row), "in", system, row["measurement"], row["unit"]),
                          "entered": {"value": row["measurement"], "unit": row["unit"]}} for row in items],
            "change": {**present.change(difference, "in"),
                       "approximate": any(row["approximate"] for end in ends for row in end)} if difference else None,
            "change_unavailable": None if settled else "needs_two_dates" if len(dates) < 2 else "conflicting_readings"})

    food = rows(account, """SELECT * FROM nutrition WHERE user_id=%s AND logged_on BETWEEN %s AND %s
                            ORDER BY logged_on""", span)
    metrics = {}
    for name, unit in NUTRIENTS:
        values = []
        for row in food:
            value = calories(row) if name == "kcal" else row[name]
            if value is not None:
                values.append((row, Fraction(value)))
        total = sum((value for _, value in values), Fraction(0))
        metrics[name] = {"dates": len(values), "source_ids": [row["id"] for row, _ in values],
                         "total": quantity(total, unit, system) if values else None,
                         "average": quantity(total / len(values), unit, system) if values else None}
    metrics["kcal"]["estimated_dates"] = sum(row["supplied_kcal"] is None for row in food)
    return {"bodyweight": weight, "circumference": sites, "nutrition": {
        "dates": len(food), "elapsed_days": tm.elapsed_days(first, last), "metrics": metrics,
        "records": [{**source("nutrition", row), "estimated": row["supplied_kcal"] is None,
                     "values": {name: None if (value := calories(row) if name == "kcal" else row[name]) is None
                                else quantity(Fraction(value), unit, system)
                                for name, unit in NUTRIENTS}} for row in food]}}


@router.get("/body")
def body(query: Annotated[BodyQuery, Query()], account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    history = History(account, today, [])
    period = Period(history, query)
    if period.first is None:
        found = [account.db.execute(f"SELECT min(logged_on) FROM {table} WHERE user_id=%s",
                                    (account.user_id,)).fetchone()[0]
                 for kind, table in RECORD_TABLES.items() if query.kind in {None, kind}]
        period.bounds(min(filter(None, found), default=None))
    # Body records have no block membership, so a block contributes its dates only.
    period.scope = "calendar"
    return respond({"today": today, "display_units": history.system, "period": period.describe(history),
                   "withheld_imports": {kind: history.withheld(kind) for kind in
                                        ("bodyweight", "circumference", "nutrition")},
                   **body_context(history, period.first, period.last)})


# Comparisons

def parse_period(history, text, scope, index):
    kind, _, value = text.partition(":")
    try:
        if kind in ("block", "phase"):
            dates = Dates(**{kind + "_id": UUID(value)}, scope=scope)
        elif match := RANGE.fullmatch(text):
            dates = Dates(first=match[1], last=match[2])
        else:
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Use block:id, phase:id, or a first:last date range.") from None
    period = Period(history, dates, key=index)
    if period.first > history.today:
        raise HTTPException(422, "Choose periods that have started.")
    period.label = period.named[0]["name"] if period.named else f"{period.first} to {period.last}"
    return period


def comparison_values(result, period, series):
    days = tm.elapsed_days(period.first, period.last)
    volume, frequency = result["volume"], result["frequency"]
    values = {("sessions", None): Fraction(frequency["sessions"]),
              ("training_dates", None): Fraction(frequency["training_date_count"]),
              ("dates_per_week", None): frequency["dates_per_week"],
              ("sets", None): Fraction(volume["sets"]), ("sets_per_week", None): tm.rate(volume["sets"], days),
              ("full_reps", None): Fraction(volume["full_reps"])}
    for item in volume["load_volume"]:
        values["load_volume:" + item["convention"], "lb·reps"] = item["value"]
    for exercise, convention, side, bests in series:
        for name, found in bests.items():
            if found:
                values[(name, "lb", exercise, convention, side)] = found["value"]
    return values


@router.get("/compare")
def compare(query: Annotated[CompareQuery, Query()], account: Owner, expected: ExpectedAccount):
    today = permitted(account, expected)
    history = History(account, today, query.exercise_id or None)
    present = history.present
    periods = [parse_period(history, text, query.scope, index) for index, text in enumerate(query.period)]
    shown, values, union, used = [], {}, {}, {}
    for period in periods:
        result = training_result(history, period, query)
        series = []
        for exercise in dict.fromkeys(query.exercise_id):
            items = [row for row in result["kept"] if row["exercise_id"] == exercise and tm.load_issue(row) is None]
            for (convention, side), group in tm.by_key(items, tm.series_key).items():
                series.append((exercise, convention, side, {name: tm.best(group, measure)
                                                            for name, measure in tm.MEASURES.items()}))
        values[period.key] = comparison_values(result, period, series)
        union.update({row["id"]: row for row in result["kept"]})
        used.update({row["id"]: row for row in result["kept"]})
        used.update({row["id"]: row for row, _ in result["dropped"]})
        shown.append({**show_training(history, period, query, result),
                      "strength": [{"exercise": history.identity(exercise), "convention": convention, "side": side,
                                    "types": history.roles(exercise, period.first, period.last),
                                    "bests": {name: present.best(found) for name, found in bests.items()}}
                                   for exercise, convention, side, bests in series],
                      "body": body_context(history, period.first, period.last)})
    changes = []
    ordered = sorted(periods, key=lambda period: (period.first, period.last))
    for before, after in zip(ordered, ordered[1:]):
        earlier, later = values[before.key], values[after.key]
        measures = []
        for key in dict.fromkeys([*earlier, *later]):
            name, unit, *identity = key
            difference = tm.change(earlier.get(key), later.get(key))
            entry = {"measure": name, "unavailable": None if difference else [
                period.key for period, found in ((before, earlier), (after, later)) if found.get(key) is None]}
            if identity:
                entry.update(exercise_id=identity[0], convention=identity[1], side=identity[2])
            suffix = "·reps" if unit == "lb·reps" else ""
            for side, found in (("earlier", earlier), ("later", later)):
                entry[side] = quantity(found.get(key), "lb", history.system, suffix=suffix) if unit else plain(found.get(key))
            entry["change"] = present.change(difference, "lb" if unit else None, suffix)
            measures.append(entry)
        changes.append({"earlier": before.key, "later": after.key, "measures": measures})
    shared = []
    for index, one in enumerate(periods):
        for two in periods[index + 1:]:
            first, last = max(one.first, two.first), min(one.last, two.last)
            if first <= last:
                shared.append({"periods": [one.key, two.key], "first": first, "last": last})
    combined = tm.volume(union.values(), include_warmups="warmup" in query.purpose)
    exposure = tm.frequency(union.values(), history.workouts, min(p.first for p in periods), max(p.last for p in periods))
    return respond({**base(history, query), "periods": shown, "changes": changes, "overlaps": shared,
                   "combined": {**{key: combined[key] for key in ("sets", "full_reps", "set_ids")},
                                "load_volume": present.volume(combined)["load_volume"],
                                "sessions": exposure["sessions"], "training_dates": exposure["training_date_count"]},
                   "workouts": workout_evidence(history, {row["workout_id"] for row in used.values()}),
                   **({"sets": present.evidence(used.values()), "estimates": present.estimates(used.values())}
                      if query.include_sets else {})})
