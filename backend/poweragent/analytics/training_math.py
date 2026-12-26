"""Exact training calculations over accepted sets. No database access and no rounding.

Loads are recomputed from the entered quantity as fractions, so ties and records never
depend on the scale of a stored decimal. Each function reports the sets it used and a
reason for every set it left out.
"""
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
import re

from poweragent.core.units import METRIC

LB_PER_KG = 1 / Fraction(METRIC["lb"][1])
MI_PER = {"mi": Fraction(1), "km": 1 / Fraction(METRIC["mi"][1]), "m": 1 / Fraction(METRIC["mi"][1]) / 1000}
EQUIPMENT = ("straps", "belt", "elbow_wraps")
ASSUMED_ROLES = {"accessory", "hypertrophy", "strength", "health"}
WINDOW = 28
GAP_DAYS = 7
# An approximate date this close to an endpoint could belong on its other side.
APPROXIMATE_REACH = 14
ASSESSMENT = re.compile(r"\b(?:RPE|RIR)\b", re.IGNORECASE)
TARGET = re.compile(r"\b(?:target|goal|plan(?:ned)?|prescribed|supposed)\b[^.;\n]*?\b(?:RPE|RIR)\b", re.IGNORECASE)


def pounds(value, unit):
    return Fraction(value) * (LB_PER_KG if unit == "kg" else 1)


def outcome(row):
    """What the evidence establishes, independent of whether a duration was recorded."""
    if row["outcome"] in ("skipped", "unknown"):
        return "unconfirmed"
    if row["full_reps"]:
        return "completed"
    if row["missed"]:
        return "missed"
    if row["partial"]:
        return "partial" if row["full_reps"] == 0 else "uncertain"
    if row["duration_seconds"] or row["distance"]:
        return "timed"
    if row["full_reps"] == 0:
        return "zero_reps"
    return "uncertain" if row["outcome"] == "completed" or row["reported_reps"] else "unconfirmed"


def noted_assessment(row):
    """A rating left in a note still needs interpretation. It cannot be assumed away."""
    return bool(row["rpe_input"]) or any(ASSESSMENT.search(TARGET.sub("", text or ""))
                                         for text in (row["notes"], row["activity_notes"]))


def prepare(row, settings):
    """Attach the dated classification and exact quantities to one saved set."""
    muscles = settings["muscles"]
    result = outcome(row)
    return {
        **row, "role": settings["type"], "primary": muscles["primary"], "secondary": muscles["secondary"],
        "links": settings["links"], "result": result, "performed": result != "unconfirmed",
        "load_lb": None if row["load"] is None else pounds(row["load"], row["load_unit"]),
        "seconds": None if row["duration_seconds"] is None else Fraction(row["duration_seconds"]),
        "miles": None if row["distance"] is None else Fraction(row["distance"]) * MI_PER[row["distance_unit"]],
    }


def attempt_only(row):
    return row["result"] in ("missed", "partial", "zero_reps") and not (row["seconds"] or row["miles"])


def grouped(excluded):
    reasons = defaultdict(list)
    for row, reason in excluded:
        reasons[reason].append(row["id"])
    return [{"reason": reason, "count": len(ids), "set_ids": ids} for reason, ids in sorted(reasons.items())]


# Effort

def effort(row, threshold=Fraction(8)):
    """Classify a set against a threshold without treating a qualified rating as exact."""
    kind = row["rpe_kind"]
    if kind is None:
        if noted_assessment(row):
            return "needs_review"
        if row["role"] in ASSUMED_ROLES:
            return "assumed" if threshold <= 8 else "assumed_uncertain"
        return "unknown"
    low = Fraction(row["rpe"])
    if kind == "exact":
        return "reported" if low >= threshold else "below"
    if kind == "range":
        return "reported" if low >= threshold else "below" if Fraction(row["rpe_end"]) < threshold else "uncertain"
    if kind in (">", ">="):
        return "reported" if low >= threshold else "uncertain"
    if kind == "<":
        return "below" if low <= threshold else "uncertain"
    if kind == "<=":
        return "below" if low < threshold else "uncertain"
    return "uncertain"  # Approximations have no defined tolerance.


def select_sets(rows, *, equipment=None, purposes=None, min_rpe=None, role=None, muscle=None, muscle_list="either"):
    """Apply filters together at set level. Unknown values match neither choice."""
    kept, excluded = [], []
    for row in rows:
        reason = None
        for field, wanted in (equipment or {}).items():
            if row[field] is not wanted:
                reason = f"{field}_{'unknown' if row[field] is None else 'different'}"
                break
        if not reason and purposes and (row["purpose"] or "unlabeled") not in purposes:
            reason = "purpose_different"
        if not reason and role and role != (row["role"] or "unclassified"):
            reason = "type_different" if row["role"] else "type_unclassified"
        if not reason and muscle:
            chosen = {"primary": row["primary"], "secondary": row["secondary"]}.get(
                muscle_list, row["primary"] + row["secondary"])
            if muscle not in chosen:
                reason = "muscle_different" if row["primary"] or row["secondary"] else "muscles_unclassified"
        if not reason and min_rpe is not None:
            state = effort(row, min_rpe)
            if state not in ("reported", "assumed"):
                reason = "effort_" + state
        if reason:
            excluded.append((row, reason))
        else:
            kept.append(row)
    return kept, excluded


# Strength

def load_issue(row):
    if row["load_lb"] is None:
        return {"setting": "equipment_setting", "fixed": "fixed_resistance"}.get(row["resistance"], "load_unknown")
    return "assistance" if row["load_meaning"] == "assistance" else None


def series_key(row):
    """Only loads with the same convention, and the same side when recorded, compare."""
    side = row["execution_side"] if row["execution_side"] in ("left", "right") else None
    return row["load_meaning"], side


def estimate(load, count):
    if 2 <= count < 6:
        return {"count": count, "formula": "epley", "value": load * (1 + count / 30)}
    if 6 <= count <= 10:
        return {"count": count, "formula": "brzycki", "value": load * 36 / (37 - count)}
    return None


def estimate_issue(row):
    if not row["performed"]:
        return "result_unconfirmed"
    if issue := load_issue(row):
        return issue
    if row["load_meaning"] != "total":
        return "load_not_total"
    if not row["load_lb"]:
        return "zero_load"
    if row["purpose"] == "warmup":
        return "warmup"
    if row["missed"] or row["result"] in ("missed", "zero_reps"):
        return "contains_miss"
    if row["partial"]:
        return "contains_partial"
    reps = row["full_reps"]
    if not reps or row["reported_reps"] is not None and row["reported_reps"] != reps:
        return "reps_uncertain"
    if reps == 1:
        return "performed_single"
    return "above_ten_reps" if reps > 10 else None


def unadjusted(row):
    issue = estimate_issue(row)
    return (None, issue) if issue else (estimate(row["load_lb"], Fraction(row["full_reps"])), None)


def adjusted(row):
    if issue := estimate_issue(row):
        return None, issue
    if row["rpe_kind"] != "exact":
        return None, {None: "effort_missing", "approximate": "effort_approximate",
                      "range": "effort_range"}.get(row["rpe_kind"], "effort_bounded")
    result = estimate(row["load_lb"], row["full_reps"] + 10 - Fraction(row["rpe"]))
    return result, None if result else "adjusted_reps_above_ten"


def completed_load(row, reps=1, exact=False):
    if not row["performed"]:
        return None, "result_unconfirmed"
    if row["full_reps"] is None:
        return None, "reps_uncertain" if row["result"] == "uncertain" else "no_rep_count"
    if not row["full_reps"]:
        return None, "no_completed_rep"
    if issue := load_issue(row):
        return None, issue
    if row["full_reps"] < reps or exact and row["full_reps"] != reps:
        return None, "different_rep_count"
    return row["load_lb"], None


def attempted_load(row):
    if not row["performed"] or row["result"] == "timed":
        return None, "no_confirmed_attempt"
    issue = load_issue(row)
    return (None, issue) if issue else (row["load_lb"], None)


def estimated(series):
    def value(row):
        result, reason = series(row)
        return (result["value"], None) if result else (None, reason)
    return value


MEASURES = {
    "heaviest_load": completed_load,
    "heaviest_single": lambda row: completed_load(row, 1, True),
    "heaviest_attempt": attempted_load,
    "unadjusted_e1rm": estimated(unadjusted),
    "adjusted_e1rm": estimated(adjusted),
}
SERIES = ("heaviest_single", "unadjusted_e1rm", "adjusted_e1rm")


def best(rows, measure):
    """The greatest value with every tied source."""
    values = [(measure(row)[0], row) for row in rows]
    values = [(value, row) for value, row in values if value is not None]
    if not values:
        return None
    top = max(value for value, _ in values)
    ties = [row for value, row in values if value == top]
    return {"value": top, "set_ids": [row["id"] for row in ties],
            "dates": sorted({row["logged_on"] for row in ties})}


def exclusions(rows, measure):
    return grouped((row, reason) for row in rows if (reason := measure(row)[1]))


def record_events(rows, measure, first, last):
    """Label each date's best against earlier dates, including dates before the range."""
    by_date = defaultdict(list)
    for row in rows:
        by_date[row["logged_on"]].append(row)
    prior, events = None, []
    for day in sorted(by_date):
        result = best(by_date[day], measure)
        if not result:
            continue
        kind = ("baseline" if prior is None else "record" if result["value"] > prior["value"]
                else "tie" if result["value"] == prior["value"] else None)
        if kind and first <= day <= last:
            events.append({"kind": kind, "on": day, "value": result["value"], "set_ids": result["set_ids"],
                           "previous": prior,
                           "increase": result["value"] - prior["value"] if kind == "record" else None})
        if kind in ("baseline", "record"):
            prior = result
    return events


def by_key(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[key(row)].append(row)
    return result


def most_reps(row):
    return (Fraction(row["full_reps"]), None) if row["performed"] and row["full_reps"] else (None, "no_completed_rep")


def strength(history, selected, first, last, reps=range(1, 11)):
    """All comparable series for one exercise. History shares the selection's set filters."""
    chosen = {row["id"] for row in selected}
    series = []
    usable = [row for row in history if load_issue(row) is None]
    for key, rows in sorted(by_key(usable, series_key).items(), key=lambda item: (item[0][0], item[0][1] or "")):
        inside = [row for row in rows if row["id"] in chosen]
        measures = {name: {
            "overall": best(rows, measure), "period": best(inside, measure),
            "events": [event for event in record_events(rows, measure, first, last)
                       if chosen & set(event["set_ids"])],
            "excluded": exclusions(inside, measure),
        } for name, measure in MEASURES.items()}
        rep_records = {}
        for mode in ("at_least", "exact"):
            rep_records[mode] = []
            for count in reps:
                def measure(row, count=count, exact=mode == "exact"):
                    return completed_load(row, count, exact)
                if overall := best(rows, measure):
                    events = record_events(rows, measure, first, last)
                    rep_records[mode].append({"reps": count, "overall": overall, "period": best(inside, measure),
                                              "events": [e for e in events if chosen & set(e["set_ids"])]})
        loads = by_key((row for row in rows if row["full_reps"]), lambda row: row["load_lb"])
        sessions = []
        for workout, items in by_key(inside, lambda row: row["workout_id"]).items():
            sessions.append({"workout_id": workout, "on": items[0]["logged_on"],
                             **{name: best(items, MEASURES[name]) for name in SERIES}})
        series.append({
            "convention": key[0], "side": key[1], "measures": measures, "rep_records": rep_records,
            "reps_at_load": [{"load": load, "overall": best(items, most_reps),
                              "period": best([r for r in items if r["id"] in chosen], most_reps),
                              "events": [e for e in record_events(items, most_reps, first, last)
                                         if chosen & set(e["set_ids"])]}
                             for load, items in sorted(loads.items(), reverse=True)],
            "sessions": sorted(sessions, key=lambda item: (item["on"], str(item["workout_id"]))),
        })
    return {"series": series, "other_resistance": other_resistance(history, chosen),
            "excluded": grouped((row, "result_unconfirmed" if not row["performed"] else issue)
                                for row in selected if (issue := load_issue(row)) or not row["performed"])}


def other_resistance(history, chosen):
    """Compare reps at the same assistance, setting or fixed resistance. Never rank settings."""
    def key(row):
        if row["load_meaning"] == "assistance":
            return "assistance", row["load_lb"], None, series_key(row)[1]
        if row["resistance"] == "setting":
            return "setting", " ".join(row["setting"].casefold().split()), row["setting_kind"], series_key(row)[1]
        if row["resistance"] == "fixed":
            return "fixed", None, None, series_key(row)[1]
        return None
    groups = by_key((row for row in history if key(row) and row["full_reps"]), key)
    result = [{"kind": kind, "amount": amount, "setting_kind": label, "side": side,
               "overall": best(rows, most_reps),
               "period": best([row for row in rows if row["id"] in chosen], most_reps)}
              for (kind, amount, label, side), rows in groups.items()]
    return sorted(result, key=lambda item: (item["kind"], str(item["side"]), item["amount"] if item["kind"] == "assistance"
                                            else 0, str(item["amount"])))


# Volume, effort, frequency and time

def volume(rows, *, include_warmups=False):
    """Count each set once. Confirmed full reps alone qualify."""
    counted, excluded = [], []
    for row in rows:
        reason = None
        if not row["performed"]:
            reason = "result_unconfirmed"
        elif row["purpose"] == "warmup" and not include_warmups:
            reason = "warmup"
        elif not row["full_reps"]:
            reason = ("reps_uncertain" if row["result"] == "uncertain" else "timed_without_reps"
                      if row["seconds"] or row["miles"] else "partial_only" if row["result"] == "partial"
                      else "unsuccessful_attempt")
        if reason:
            excluded.append((row, reason))
        else:
            counted.append(row)
    loads = []
    for meaning, items in sorted(by_key((r for r in counted if load_issue(r) is None),
                                        lambda row: row["load_meaning"]).items()):
        loads.append({"convention": meaning, "value": sum(r["load_lb"] * r["full_reps"] for r in items),
                      "sets": len(items), "of_sets": len(counted), "set_ids": [r["id"] for r in items],
                      "approximate_sets": sum(r["approximate_load"] for r in items)})
    purposes = defaultdict(int)
    for row in counted:
        purposes[row["purpose"] or "unlabeled"] += 1
    muscles = defaultdict(lambda: {"primary": [], "secondary": []})
    for row in counted:
        for column in ("primary", "secondary"):
            for muscle in row[column]:
                muscles[muscle][column].append(row["id"])
    unclassified = [row["id"] for row in counted if not (row["primary"] or row["secondary"])]
    return {
        "sets": len(counted), "set_ids": [row["id"] for row in counted],
        "full_reps": sum(row["full_reps"] for row in counted),
        "sets_with_partial_work": [row["id"] for row in counted if row["partial"]],
        "separate_side_sets": sum(row["execution_side"] in ("left", "right") for row in counted),
        "purposes": dict(purposes), "load_volume": loads,
        "load_not_counted": grouped((row, issue) for row in counted if (issue := load_issue(row))),
        "muscles": [{"muscle": muscle, "primary_sets": len(columns["primary"]),
                     "secondary_sets": len(columns["secondary"]), "primary_set_ids": columns["primary"],
                     "secondary_set_ids": columns["secondary"]} for muscle, columns in sorted(muscles.items())],
        "muscles_unclassified": {"sets": len(unclassified), "set_ids": unclassified},
        "excluded": grouped(excluded),
    }


def effort_summary(rows, threshold=Fraction(8)):
    states = by_key(rows, lambda row: effort(row, threshold))
    ids = {state: [row["id"] for row in items] for state, items in states.items()}
    reported, assumed = ids.get("reported", []), ids.get("assumed", [])
    return {"threshold": threshold, "sets_at_or_above": len(reported) + len(assumed),
            "reported": reported, "assumed": assumed,
            **{state: ids.get(state, []) for state in
               ("below", "uncertain", "assumed_uncertain", "needs_review", "unknown")}}


def elapsed_days(first, last):
    return (last - first).days + 1 if first and last and first <= last else 0


def rate(count, days):
    return Fraction(7 * count, days) if days else None


def unlogged_spans(dates, first, last):
    """Long stretches without a record. They are missing evidence, never confirmed rest."""
    if not elapsed_days(first, last):
        return []
    spans, start = [], first
    for day in [*sorted(dates), last + timedelta(days=1)]:
        if (day - start).days >= GAP_DAYS:
            spans.append({"first": start, "last": day - timedelta(days=1), "days": (day - start).days})
        start = day + timedelta(days=1)
    return spans


def weeks(performed, first, last):
    """Calendar weeks from Monday, clipped to the period. Weeks without a record stay absent."""
    result = []
    for start, items in sorted(by_key(performed, lambda row: row["logged_on"] - timedelta(
            days=row["logged_on"].weekday())).items()):
        result.append({"first": max(start, first), "last": min(start + timedelta(days=6), last),
                       "training_dates": len({row["logged_on"] for row in items}),
                       "sessions": len({row["workout_id"] for row in items}),
                       "workout_ids": list(dict.fromkeys(row["workout_id"] for row in items))})
    return result


def frequency(rows, workouts, first, last):
    """Distinct dates and sessions with evidence of performance."""
    performed = [row for row in rows if row["performed"]]
    dates = {row["logged_on"] for row in performed}
    sessions = {row["workout_id"] for row in performed}
    trained = {row["logged_on"] for row in performed if not attempt_only(row)}
    numbered = {(workouts[key]["block_id"], workouts[key]["week"], day)
                for key in sessions for day in workouts[key]["days"]}
    days = elapsed_days(first, last)
    return {"training_dates": sorted(dates), "training_date_count": len(dates),
            "sessions": len(sessions), "workout_ids": sorted(sessions, key=lambda key: (workouts[key]["logged_on"], str(key))),
            "attempt_only_dates": sorted(dates - trained), "program_days": len(numbered),
            "dates_per_week": rate(len(dates), days), "sessions_per_week": rate(len(sessions), days),
            "weeks": weeks(performed, first, last), "unlogged_spans": unlogged_spans(dates, first, last)}


def timed_work(rows):
    """Totals per activity. Pace uses only efforts with both quantities."""
    result = []
    for (exercise, kind), items in by_key((r for r in rows if r["performed"]),
                                          lambda row: (row["exercise_id"], row["kind"])).items():
        timed = [row for row in items if row["seconds"] is not None]
        distant = [row for row in items if row["miles"] is not None]
        if not (timed or distant or kind == "cardio"):
            continue
        matched = [row for row in timed if row["seconds"] and row["miles"]]
        longest = []
        def setup(row):
            return (*series_key(row), row["resistance"], row["load_lb"],
                    " ".join((row["setting"] or "").casefold().split()), row["setting_kind"])
        for (meaning, side, resistance, load, setting, setting_kind), efforts in by_key(timed, setup).items():
            longest.append({"convention": meaning, "side": side, "resistance": resistance, "load": load,
                            "setting": setting or None, "setting_kind": setting_kind,
                            **best(efforts, lambda row: (row["seconds"], None))})
        dates = [{"on": on, "workout_ids": list(dict.fromkeys(row["workout_id"] for row in efforts)),
                  "seconds": sum(row["seconds"] for row in efforts if row["seconds"] is not None)
                  if any(row["seconds"] is not None for row in efforts) else None,
                  "miles": sum(row["miles"] for row in efforts if row["miles"] is not None)
                  if any(row["miles"] is not None for row in efforts) else None}
                 for on, efforts in by_key(items, lambda row: row["logged_on"]).items()]
        result.append({
            "exercise_id": exercise, "kind": kind, "efforts": len(items), "dates": dates,
            "seconds": sum(row["seconds"] for row in timed) if timed else None,
            "timed_efforts": len(timed), "timed_set_ids": [row["id"] for row in timed],
            "miles": sum(row["miles"] for row in distant) if distant else None,
            "distance_efforts": len(distant), "distance_set_ids": [row["id"] for row in distant],
            "approximate_set_ids": [row["id"] for row in items
                                    if row["approximate_duration"] or row["approximate_distance"]],
            "seconds_per_mile": (sum(r["seconds"] for r in matched) / sum(r["miles"] for r in matched)
                                 if matched else None),
            "pace_set_ids": [row["id"] for row in matched], "longest": longest,
        })
    return result


def change(earlier, later):
    if earlier is None or later is None:
        return None
    return {"difference": later - earlier,
            "percent": 100 * (later - earlier) / Fraction(earlier) if earlier > 0 else None}


# Annual progress

def rolling_year(through):
    if through.year == 1:
        return date.min, through
    try:
        previous = through.replace(year=through.year - 1)
    except ValueError:  # February 29
        previous = through.replace(year=through.year - 1, day=28)
    return previous + timedelta(days=1), through


def within(rows, first, last):
    return [row for row in rows if first <= row["logged_on"] <= last]


def nearest(rows, measure, first, last):
    """An observation outside a window, shown separately from the missing endpoint."""
    candidates = [row for row in rows if measure(row)[0] is not None]
    if not candidates:
        return None
    distance = lambda row: max((first - row["logged_on"]).days, (row["logged_on"] - last).days, 0)
    closest = min(distance(row) for row in candidates)
    near = [row for row in candidates if distance(row) == closest]
    day = max(row["logged_on"] for row in near)
    return {**best([row for row in near if row["logged_on"] == day], measure), "days_away": closest}


def date_questions(rows, measure, windows):
    """Approximate dates near an endpoint that could change a window's best."""
    found = []
    for name, first, last in windows:
        current = best(within(rows, first, last), measure)
        for row in rows:
            value = measure(row)[0]
            if not row["approximate_date"] or value is None or current and value < current["value"]:
                continue
            if min(abs((row["logged_on"] - edge).days) for edge in (first, last)) <= APPROXIMATE_REACH:
                found.append({"window": name, "set_id": row["id"], "on": row["logged_on"]})
    return found


def endpoints(rows, history, measure, first, last):
    """Compare the best in the opening and closing windows."""
    opening = (first, first + timedelta(days=WINDOW - 1))
    closing = (last - timedelta(days=WINDOW - 1), last)
    interval = within(rows, first, last)
    result = {}
    for name, window in (("opening", opening), ("closing", closing)):
        found = best(within(interval, *window), measure)
        result[name] = {"first": window[0], "last": window[1], "best": found,
                        "nearest": None if found else nearest(history, measure, *window)}
    start, end = result["opening"]["best"], result["closing"]["best"]
    result["change"] = change(start["value"], end["value"]) if start and end else None
    result["unavailable"] = [name for name in ("opening", "closing") if not result[name]["best"]]
    result["peak"] = best(interval, measure)
    eligible = [row for row in interval if measure(row)[0] is not None]
    latest = max((row["logged_on"] for row in eligible), default=None)
    result["latest"] = best([row for row in eligible if row["logged_on"] == latest], measure)
    result["date_questions"] = date_questions(history, measure, [("opening", *opening), ("closing", *closing)])
    return result


def annual_lift(history, active, first, last):
    """One competition exercise. History has the filters applied. Active limits role dates."""
    rows = [row for row in history if active[0] <= row["logged_on"] <= active[1]]
    comparable = [row for row in rows if load_issue(row) is None and series_key(row) == ("total", None)]
    earlier = [row for row in history if load_issue(row) is None and series_key(row) == ("total", None)]
    interval = within(rows, first, last)
    result = {name: endpoints(comparable, earlier, MEASURES[name], first, last) for name in SERIES}
    single = result["heaviest_single"]
    sets = {row["id"]: row for row in comparable}
    differences = {}
    if single["change"]:
        start, end = (single[name]["best"]["set_ids"] for name in ("opening", "closing"))
        for field in EQUIPMENT:
            before, after = ({sets[key][field] for key in ids} for ids in (start, end))
            if before != after:
                differences[field] = {"opening": sorted(before, key=str), "closing": sorted(after, key=str)}
    opening = within(comparable, single["opening"]["first"], single["opening"]["last"])
    closing = within(comparable, single["closing"]["first"], single["closing"]["last"])
    multi = []
    counts = [{row["full_reps"] for row in part if row["full_reps"] and row["full_reps"] > 1}
              for part in (opening, closing)]
    for reps in sorted(counts[0] & counts[1]):
        def measure(row, reps=reps):
            return completed_load(row, reps, True)
        start, end = best(opening, measure), best(closing, measure)
        multi.append({"reps": reps, "opening": start, "closing": end, "change": change(start["value"], end["value"])})
    unsuccessful = [row for row in interval if attempt_only(row) or row["missed"]]
    return {
        "series": result, "equipment_differences": differences, "same_rep_comparisons": multi,
        "unsuccessful_attempts": [row["id"] for row in unsuccessful],
        "heaviest_attempt": best([r for r in comparable if first <= r["logged_on"] <= last], attempted_load),
        "excluded": {name: exclusions([r for r in interval if r["id"] in sets], MEASURES[name]) for name in SERIES},
        "not_comparable": grouped((row, load_issue(row) or ("separate_side" if row["load_meaning"] == "total"
                                                            else "load_not_total")) for row in interval
                                  if row["id"] not in sets),
    }
