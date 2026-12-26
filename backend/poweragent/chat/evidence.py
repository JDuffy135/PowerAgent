"""Render service results directly. Neither model supplies quantities, quotes or links."""
from datetime import date
from decimal import Decimal
import json
import re
from uuid import UUID

from poweragent.accounts.auth import account_info
from poweragent.accounts.profiles import read_profile
from poweragent.analytics import services as a
from poweragent.chat.selection import BODY, GEAR, exercise_label
from poweragent.records.source_editor import record
from poweragent.search import services as search


def show(value):
    if value is None:
        return "unavailable"
    display = value["display"]
    return f"{display['value']} {display['unit']}" if isinstance(display, dict) else display


def change(value):
    if not value:
        return "change unavailable"
    amount = value["difference"]
    return ("+" if Decimal(amount["value"]) > 0 else "") + show(amount)


def reasons(groups):
    return ", ".join(f"{x['count']} {x['reason'].replace('_', ' ')}" for x in groups)


def citation(kind, row, day=None):
    return {"kind": kind, "id": str(row["id"]), "revision": row["revision"],
            "date": str(day or row.get("on") or row.get("logged_on") or row.get("starts_on")),
            "approximate": bool(row.get("approximate_date") or row.get("defaulted_day"))}


def describe(row, estimates=None):
    load = row["load"]
    parts = [f"{row['exercise']} · set {row['position']}"]
    if load:
        parts.append(("≈" if load["approximate"] else "") + show(load) + " " + load["convention"].replace("_", " "))
    if row.get("execution_side"):
        parts.append(row["execution_side"])
    if row["full_reps"] is not None:
        parts.append(f"{row['full_reps']} full reps")
    parts.append(row["result"])
    if row["result_text"]:
        parts.append(row["result_text"])
    if row["partial"] and row["result"] != "partial":
        parts.append("partial work")
    if row["missed"] and row["result"] != "missed":
        parts.append("miss recorded")
    if row["duration_input"]:
        duration = row["duration_input"]
        parts.append(("≈" if row["approximate_duration"] else "") + duration +
                     (" seconds" if re.fullmatch(r"[0-9.]+", duration) else ""))
    if row["distance"]:
        parts.append(("≈" if row["approximate_distance"] else "") + show(row["distance"]))
    for key in ("purpose", "setting", "equipment"):
        if row[key]:
            parts.append(str(row[key]))
    if rating := row["effort"]["rating"]:
        parts.append(f"Effort {rating}")
    for key in GEAR:
        if row[key] is not None:
            parts.append(("" if row[key] else "no ") + key.replace("_", " "))
    if estimates:
        for key, label in (("unadjusted", "Unadjusted"), ("adjusted", "RPE-adjusted")):
            item = estimates[key]
            if "e1rm" in item:
                parts.append(f"{label} e1RM {show(item['e1rm'])} ({item['formula']}, {item['calculation_reps']} calculation reps)")
            elif "e1rm" in estimates["unadjusted"]:
                parts.append(f"{label} e1RM unavailable ({item['unavailable'].replace('_', ' ')})")
    return " · ".join(parts)


class Evidence:
    def __init__(self, account, expected, plan):
        self.account, self.expected, self.plan = account, expected, plan
        self.lines, self.details, self.gaps = [], [], list(plan["notes"])
        self.improvements, self.tools = [], []
        self.filters = dict(plan["filters"])
        self.anchor = date.fromisoformat(plan["anchor"])
        self.system, = account.db.execute("SELECT display_units FROM profiles WHERE user_id=%s",
                                          (account.user_id,)).fetchone()
        self.scope = []
        self.sets, self.workouts, self.estimates = {}, {}, {}

    def add(self, text, sources=(), *, detail=False):
        item = {"text": text, "sources": list(sources)}
        (self.details if detail else self.lines).append(item)
        return item

    def answer(self):
        return {"lines": self.lines, "evidence": self.details, "gaps": list(dict.fromkeys(self.gaps)),
                "scope": self.scope, "tools": self.tools, "expanded": self.plan["detail"]}

    def query(self, name, model, function, **params):
        self.tools.append(name)
        data = json.loads(function(model(**params), self.account, self.expected).body)
        self.sets.update(data.get("sets", {}))
        self.estimates.update(data.get("estimates", {}))
        self.workouts.update(data.get("workouts", {}))
        return data

    def links(self, ids):
        for key in ids:
            row = self.sets[key]
            yield {**citation("workouts", self.workouts[row["workout_id"]]), "set": row["position"],
                   "set_id": key, "activity_id": row["activity_id"]}

    def best(self, label, result, detail=False):
        if result:
            self.add(f"{label} · {show(result['value'])}", self.links(result["set_ids"]), detail=detail)
        else:
            self.add(label + " unavailable", detail=detail)

    def contributors(self, ids, prominent=False):
        for key in dict.fromkeys(ids):
            row = self.sets[key]
            self.add(describe(row, self.estimates.get(key)), self.links([key]), detail=not prominent)
            if self.workouts[row["workout_id"]]["pending_review"]:
                gap = "Some import details await review. Only confirmed values count."
                if gap not in self.gaps:
                    self.gaps.append(gap)

    def annual(self):
        data = self.query("annual", a.AnnualQuery, a.annual, **only(self.filters, a.AnnualQuery))
        self.scope.append(f"{data['first']} to {data['last']} · completed singles · first and last 28 days")
        used = set()
        for lift in data["lifts"]:
            if lift["slot"] not in self.plan["slots"]:
                continue
            if lift["status"] == "pending":
                self.gaps.append(f"Choose a competition {lift['slot']} in Profile.")
            if lift["status"] == "switched":
                self.gaps.append(f"Competition {lift['slot']} changed. Each exercise is shown separately.")
            for item in lift["exercises"]:
                name = item["exercise"]["name"]
                if lift["status"] == "switched":
                    name += f" ({item['competition_from']} to {item['competition_through']})"
                for key, label in (("heaviest_single", "single"), ("unadjusted_e1rm", "unadjusted e1RM"),
                                   ("adjusted_e1rm", "RPE-adjusted e1RM")):
                    series = item["series"][key]
                    detail = key != "heaviest_single"
                    left, right = (series[side]["best"] for side in ("opening", "closing"))
                    ids = [sid for result in (left, right) if result for sid in result["set_ids"]]
                    self.add(f"{name} {label} · {change(series['change'])} · "
                             f"{show(left['value'] if left else None)} → {show(right['value'] if right else None)}",
                             self.links(ids), detail=detail)
                    if not detail and series["change"] and Decimal(series["change"]["difference"]["value"]) > 0:
                        self.improvements.append(self.lines[-1])
                    for side in ("opening", "closing"):
                        window = series[side]
                        if not detail:
                            self.add(f"{name} {side} · {window['first']} to {window['last']}", detail=True)
                        if window["nearest"]:
                            self.best(f"Nearest {label} outside {side} window", window["nearest"], True)
                    for field in ("peak", "latest"):
                        self.best(f"{name} {field} {label}", series[field], detail)
                    if series["date_questions"]:
                        self.gaps.append(f"{name} has approximate dates near a window boundary. Confirm dates before concluding.")
                for gear, diff in item["equipment_differences"].items():
                    def equipment(values):
                        return "/".join({True: "used", False: "unused", None: "unknown"}[v] for v in values)
                    self.add(f"{name} · {gear.replace('_', ' ')} {equipment(diff['opening'])} → {equipment(diff['closing'])}")
                excluded = reasons(item["excluded"]["heaviest_single"] + item["not_comparable"] + item["excluded_by_filters"])
                if excluded:
                    self.add(f"{name} single exclusions · {excluded}", detail=True)
                used.update(k for k, row in data["sets"].items() if row["exercise_id"] == item["exercise"]["id"])
        self.contributors(k for k in data["sets"] if k in used)

    def period(self, period):
        text = f"{period['first'] or 'Earliest saved'} to {period['last'] or self.anchor} · {period['scope']}"
        for x in period["named"]:
            end = x["ends_on"]
            text = f"{x['name']} · {text}"
            if not end or end >= str(self.anchor):
                text += " · Ongoing, partial coverage" + (f" · scheduled end {end}" if end else "")
            self.add(x["name"] + (f" · Goal · {x['goal']}" if x["goal"] else ""), [citation(x["kind"], x)])
        self.scope.append(text)
        return text

    def body(self, data, kind, prefix="", context=False):
        if kind == "nutrition":
            nutrition = data["nutrition"]
            records = nutrition["records"]
            for meal in records:
                values = ", ".join(f"{key.removesuffix('_g')} {show(value)}" for key, value in meal["values"].items() if value)
                self.add(values + (" · estimated kcal" if meal["estimated"] else " · supplied kcal"),
                         [citation(kind, meal)], detail=context or len(records) > 3)
            for key, metric in nutrition["metrics"].items():
                if metric["dates"]:
                    self.add(f"{prefix}Average {key.removesuffix('_g')} · {show(metric['average'])} over {metric['dates']} dates"
                             + (f" · {metric['estimated_dates']} estimated" if key == "kcal" else ""),
                             [citation(kind, r) for r in records if r["values"][key]][:3], detail=context and key != "kcal")
            if not records:
                self.gaps.append(prefix + "No saved nutrition in range.")
            return
        groups = [data["bodyweight"]] if kind == "bodyweight" else data["circumference"]
        if self.plan.get("site") and kind == "measurements":
            groups = [x for x in groups if x["site"] == self.plan["site"]]
        if not groups or not any(g["readings"] for g in groups):
            self.gaps.append(prefix + f"No saved {kind} in range.")
        for group in groups:
            label = "Bodyweight" if kind == "bodyweight" else " · ".join(filter(None, (
                group["site"], group["side"], {True: "flexed", False: "relaxed", None: ""}[group["flexed"]])))
            entries = group["readings"]
            if len(entries) > 1 and not self.plan.get("source"):
                self.add(f"{prefix}{label} · {change(group['change'])} across {len(entries)} readings",
                         [citation(kind, r) for r in entries if group["change"] and
                          (r["id"] in [group["change"][k]["id"] for k in ("from", "to")] if kind == "bodyweight"
                           else r in (entries[0], entries[-1]))])
            for row in entries:
                if self.plan.get("source") and row["id"] != self.plan["source"]["id"]:
                    continue
                self.add(f"{label} · {'≈' if row['approximate'] else ''}{show(row)}" +
                         (" · day defaulted" if row.get("defaulted_day") else ""), [citation(kind, row)],
                         detail=len(entries) > 3 and row not in (entries[0], entries[-1]))

    def body_read(self, tool):
        for filters in self.plan.get("body_ranges", [self.filters]):
            data = self.query("body", a.BodyQuery, a.body, **{**only(filters, a.Dates), "kind": tool})
            self.period(data["period"])
            if tool == "bodyweight" and not self.plan.get("source") and not set(filters).intersection(
                    {"first", "block_id", "phase_id"}) and filters.get("last") == str(self.anchor):
                profile = read_profile(self.account, account_info(self.account, self.expected))
                current = profile["current_weight"]
                if profile["weight_ambiguous"]:
                    self.gaps.append("Latest weigh-in is ambiguous. Check the order in Profile.")
                if current:
                    row = next((x for x in data["bodyweight"]["readings"] if x["id"] == str(current["id"])), None)
                    if row:
                        self.add(f"Current weight · {show(row)}", [citation(tool, row)])
                        if self.plan["latest"]:
                            return
            self.body(data, tool)

    def recall(self):
        filters = self.filters
        data = self.query("recall", search.RecallQuery, search.recall,
                          exercise_id=filters["exercise_id"][0], **{k: filters[k] for k in ("first", "last") if k in filters})
        self.scope.append(f"{exercise_label(data['exercise'])} · {filters.get('first', 'Earliest saved')} to {filters['last']}")
        if pin := data.get("preferred"):
            self.add("Preferred setup · " + pin["statement"], [citation("memories", pin, pin["discussed"])])
        performed = data["last_performed"]
        if not performed:
            self.gaps.append("No saved performance for this exercise in range.")
        if not data["last_setup"] or data["setup_unrecorded_since"]:
            self.gaps.append("Setup unrecorded for the latest performance." if performed else "No saved setup found.")
        if data["last_performed_order_unclear"] or data["last_setup_order_unclear"]:
            self.gaps.append("Order is unclear. These are the possible latest entries.")
        seen = set()
        for row in performed + data["last_setup"]:
            key = row["source"]["id"]
            if key in seen:
                continue
            seen.add(key)
            source = {**row["source"], "date": row["logged_on"], "approximate": row["approximate_date"]}
            self.add("Latest performance" if row in performed else "Last documented setup", [source])
            work = self.query("training", a.TrainingQuery, a.training, first=row["logged_on"], last=row["logged_on"],
                              exercise_id=filters["exercise_id"], include_sets=True)
            for entry in row["entries"]:
                for note in (entry["notes"], entry["equipment"], *(s.get("notes") for s in entry["sets"])):
                    if note:
                        self.add(f"Recorded · “{note}”", [{**source, "activity_id": entry["activity_id"]}])
                self.contributors([s["id"] for s in entry["sets"] if s["id"] in work["sets"]], row in performed)

    def notes(self, vectors):
        params = only(self.filters, search.SearchQuery)
        params.update(query=self.plan["topic"], limit=12)
        self.tools.append("search")
        data = json.loads(search.read_notes(search.SearchQuery(**params), self.account, self.expected, vectors).body)
        coverage = data["coverage"]
        meaning = coverage["meaning"]
        self.scope.append(f"{params.get('first', 'Earliest saved')} to {params.get('last', self.anchor)}")
        self.scope.append(f"Training notes · {coverage['notes_searched']} searched · meaning {meaning['status']} "
                          f"({meaning['compared']}/{meaning['notes']})")
        if meaning["status"] != "complete":
            self.gaps.append("Meaning search is incomplete. Keyword results are still available. Retry to check again.")
        if not data["results"]:
            self.gaps.append("No matches in the available search. Missing commentary leaves the experience unknown.")
        else:
            self.gaps.append("Ranked passages cannot establish frequency. Check the wording and the subject of each excerpt.")
        if data["more"]:
            self.gaps.append("Showing a selection. Narrow by date or exercise in Search for more.")
        labels = {"related": "Possible interpretation only", "denied": "Possible denial · verify wording",
                  "mixed": "Mixed wording", "mentioned": "Mentioned"}
        for index, item in enumerate(data["results"]):
            exercise = item["exercise"]
            link = {**item["source"], "date": item["date"], "approximate": item["approximate_date"],
                    **item["location"]}
            meaning = item.get("interpretation")
            label = labels[item["wording"]]
            links = [link]
            if meaning:
                label = ("User-corrected" if meaning["kind"] == "correction" else "Saved meaning") + " · " + meaning["statement"]
                links.append(citation("memories", meaning, meaning["discussed"]))
            line = self.add(label + (f" · {exercise_label(exercise)}" if exercise else "") +
                            f" · “{item['excerpt']}”", links, detail=index >= 5)
            if not meaning and item["wording"] == "related":
                line["inference"] = True
        self.add(f"{data['counts']['notes_matching_words']} notes matched by wording", detail=True)


def only(values, model):
    return {k: v for k, v in values.items() if k in model.model_fields}


def summary(e, data, label=""):
    volume, freq = data["volume"], data["frequency"]
    sources = [citation("workouts", e.workouts[k]) for k in freq["workout_ids"]]
    if not sources:
        e.gaps.append(label + "No matching saved performance.")
    else:
        e.add(f"{label}{freq['training_date_count']} training days · {freq['sessions']} sessions · "
              f"{volume['sets']} working sets · {volume['full_reps']} full reps", sources[:3])
        e.add(f"{label}Per week · {show(freq['dates_per_week'])} days · {show(freq['sessions_per_week'])} sessions · "
              f"{show(data['sets_per_week'])} sets", detail=not label)
    for load in volume["load_volume"]:
        e.add(f"{label}{show(load['value'])} · {load['convention']} · {load['sets']} of {load['of_sets']} sets",
              list(e.links(load["set_ids"][:2])), detail=bool(label))
    for muscle in volume["muscles"]:
        e.add(f"{muscle['muscle']} · {muscle['primary_sets']} primary sets · {muscle['secondary_sets']} secondary sets",
              detail=True)
    effort = data["effort"]
    e.add(f"{label}RPE ≥ {show(effort['threshold'])} · {len(effort['reported'])} reported · "
          f"{len(effort['assumed'])} assumed · {len(effort['unknown'])} unknown", detail=True)
    for gap in freq["unlogged_spans"]:
        e.add(f"No matching work logged {gap['first']} to {gap['last']}", detail=True)
    for items in (volume["excluded"], volume["load_not_counted"], data["excluded_by_filters"]):
        if items:
            e.add(f"{label}Excluded · {reasons(items)}", detail=True)
    if data["coverage"]["approximate_dates_near_endpoints"]:
        e.gaps.append("Confirm approximate dates near the endpoints before drawing conclusions.")


def compare(e):
    data = e.query("compare", a.CompareQuery, a.compare, **only(e.filters, a.CompareQuery), include_sets=True)
    for period in data["periods"]:
        e.period(period["period"])
        label = period["period"]["label"] + " · "
        summary(e, period, label)
        for series in period["strength"]:
            for measure in a.tm.SERIES:
                value = series["bests"][measure]
                if value:
                    e.best(f"{label}{series['exercise']['name']} {measure.replace('_', ' ')}", value)
        if e.plan["investigate"] or e.plan["suggest"] or e.plan["tool"] == "experiment":
            for kind in ("bodyweight", "nutrition"):
                e.body(period["body"], kind, label, True)
    for pair in data["changes"]:
        before, after = (data["periods"][pair[key]] for key in ("earlier", "later"))
        for metric in pair["measures"]:
            key, delta = metric["measure"], metric["change"]
            if key not in a.tm.SERIES or not delta:
                continue
            def ids(period):
                return next(x["bests"][key]["set_ids"] for x in period["strength"]
                            if (x["exercise"]["id"], x["convention"], x["side"]) ==
                            (metric["exercise_id"], metric["convention"], metric["side"]))
            first, last = ids(before), ids(after)
            item = e.add(f"{before['period']['label']} → {after['period']['label']} · "
                         f"{e.sets[last[0]]['exercise']} {key.replace('_', ' ')} · {change(delta)}", e.links(first + last))
            if Decimal(delta["difference"]["value"]) > 0:
                e.improvements.append(item)
    if data["overlaps"]:
        e.gaps.append("Periods overlap. Shared sessions can appear in both periods.")
    e.contributors(e.sets)


def strength(e):
    filters = only(e.filters, a.StrengthQuery)
    if "reps" in e.plan:
        filters["reps"] = [e.plan["reps"]]
    data = e.query("strength", a.StrengthQuery, a.strength, **filters)
    e.period(data["period"])
    selected = set()
    metric = e.plan.get("metric")
    for item in data["exercises"]:
        for series in item["series"]:
            label = f"{item['exercise']['name']} · {series['convention']} {series['side'] or ''}".strip()
            sessions = series["sessions"]
            if not sessions:
                continue
            selected.update(x["workout_id"] for x in sessions)
            if "reps" in e.plan:
                mode = "exact" if e.plan["exact"] else "at_least"
                result = next((x["period"] for x in series["rep_records"][mode] if x["reps"] == e.plan["reps"]), None)
                e.best(f"{label} · {mode.replace('_',' ')} {e.plan['reps']} reps", result)
            for key, group in series["measures"].items():
                if e.plan["latest"] and key == "heaviest_single":
                    latest = [x for x in sessions if x[key]]
                    for x in latest:
                        if x["on"] == latest[-1]["on"]:
                            e.best(f"{label} · latest date, best single", x[key])
                detail = key != metric if metric and metric != "estimates" else key == "heaviest_attempt"
                e.best(f"{label} · {key.replace('_', ' ')}", group["period"], detail)
                if group["excluded"]:
                    e.add(f"{key.replace('_', ' ')} exclusions · {reasons(group['excluded'])}", detail=True)
    if data["excluded_by_filters"]:
        e.add("Excluded by filters · " + reasons(data["excluded_by_filters"]), detail=True)
    dropped = {key for x in data["excluded_by_filters"] for key in x["set_ids"]}
    ids = [key for key, x in data["sets"].items() if x["workout_id"] in selected and key not in dropped]
    if data["approximate_dates_near_endpoints"]:
        e.gaps.append("Confirm approximate dates near a boundary before drawing conclusions.")
    if not ids:
        e.gaps.append("No comparable load in the selected history. Check exercise, dates and equipment.")
    e.contributors(ids, len(ids) <= 6)


def training(e):
    filters = only(e.filters, a.TrainingQuery)
    data = e.query("training", a.TrainingQuery, a.training, **filters, include_sets=True)
    e.period(data["period"])
    if not e.plan["timed"]:
        summary(e, data)
    dropped = {key for x in data["excluded_by_filters"] for key in x["set_ids"]}
    ids = [key for key in data["sets"] if key not in dropped]
    if e.plan["timed"]:
        load = re.search(r"(\d+(?:\.\d+)?)\s*(lbs?|kg)\b", e.plan["topic"], re.I)
        if load:
            amount = a.tm.pounds(Decimal(load[1]), load[2].lower().rstrip("s"))
            ids = [k for k in ids if (v := e.sets[k]["load"]) and a.tm.pounds(
                Decimal(v["entered"]["value"]), v["entered"]["unit"]) == amount]
        ids = [k for k in ids if e.sets[k]["duration_input"]]
        if not ids:
            e.gaps.append("No timed sets at that selection.")
    for item in data["timed"]:
        if e.plan["timed"]:
            continue
        e.add(f"Time · {show(item['seconds'])} seconds · Distance · {show(item['distance'])} "
              f"({item['distance_efforts']} of {item['efforts']} efforts)")
    e.contributors(ids, e.plan["timed"] or len(ids) <= 5)
    if e.plan["timed"] and ids:
        timed_context(e, ids)


def timed_context(e, ids):
    # Do not let the hold's exercise or load filter hide preceding deadlift work.
    before = {}
    for key in ids:
        row = e.sets[key]
        before.setdefault(row["workout_id"], row["activity_position"])
    preceding = []
    for workout, position in before.items():
        saved = record(e.account, "workouts", UUID(workout))
        source = citation("workouts", saved)
        if saved.get("notes"):
            e.add(f"Session note · “{saved['notes']}”", [source])
        for entry in saved["activities"]:
            deadlift = "deadlift" in (entry["name"] or "").lower() and entry["position"] < position
            if deadlift:
                preceding.extend(s["id"] for s in entry["sets"])
            if not deadlift and not any(str(s["id"]) in ids for s in entry["sets"]):
                continue
            link = {**source, "activity_id": str(entry["id"])}
            if entry["notes"]:
                e.add(f"{entry['name']} note · “{entry['notes']}”", [link])
            for item in entry["sets"]:
                if item["notes"] and (deadlift or str(item["id"]) in ids):
                    e.add(f"{entry['name']} note · “{item['notes']}”", [{**link, "set_id": str(item["id"])}])
    if preceding:
        history = a.History(e.account, e.anchor)
        selected = [row for row in history.sets if row["id"] in preceding]
        e.sets.update(json.loads(a.respond(history.present.evidence(selected)).body))
        for key in map(str, preceding):
            e.add("Earlier in the session · " + describe(e.sets[key]), e.links([key]), detail=True)


def source(e):
    ref = e.plan["source"]
    saved = record(e.account, ref["kind"], UUID(ref["id"]))
    e.tools.append("source")
    if ref["kind"] == "workouts":
        work = a.History(e.account, e.anchor)
        selected = [row for row in work.sets if row["workout_id"] == saved["id"]]
        e.sets = json.loads(a.respond(work.present.evidence(selected)).body)
        e.estimates = json.loads(a.respond(work.present.estimates(selected)).body)
        e.workouts = json.loads(a.respond(a.workout_evidence(work, {saved["id"]})).body)
        e.contributors(e.sets, True)
        if saved.get("notes"):
            e.add(f"Session note · “{saved['notes']}”", [citation("workouts", saved)])
    else:
        e.filters = dict.fromkeys(("first", "last"), str(saved["logged_on"]))
        e.body_read(ref["kind"])


def read(e, vectors=None, extra=None):
    plan, filters = e.plan, e.filters
    if filters.get("exercise_id"):
        items = search.library(e.account)
        e.scope.extend(exercise_label(items[UUID(key)]) for key in filters["exercise_id"])
    for key in (*GEAR, "purpose", "min_rpe", "week", "day"):
        if key in filters:
            e.scope.append(f"{key} {filters[key]}".replace("_", " "))
    if "clarify" in plan or "gap" in plan:
        if "gap" in plan:
            e.gaps.append(plan["gap"])
        return
    tool = plan["tool"]
    if plan.get("source"):
        source(e)
    elif tool in BODY:
        e.body_read(tool)
    elif tool in ("annual", "recall"):
        getattr(e, tool)()
    elif tool in ("compare", "strength", "training"):
        {"compare": compare, "training": training, "strength": strength}[tool](e)
    elif tool != "notes":
        e.gaps.append("Please name the training result, exercise or notes to look up.")
    if tool == "notes" or extra == "notes":
        if filters.get("period"):
            for period in filters["period"]:
                kind, _, value = period.partition(":")
                if kind in ("block", "phase"):
                    e.filters = {**filters, kind + "_id": value}
                else:
                    e.filters = {**filters, "first": kind, "last": value}
                e.notes(vectors)
            e.filters = filters
        else:
            e.notes(vectors)
    if extra == "body" and tool not in BODY:
        data = e.query("body", a.BodyQuery, a.body, **only(filters, a.Dates))
        for kind in ("nutrition", "bodyweight"):
            e.body(data, kind, context=True)
    if plan["investigate"] and tool in ("compare", "annual", "strength") and not plan.get("source"):
        background = read_profile(e.account, account_info(e.account, e.expected))["background"]
        if history := background.get("drug_history"):
            e.add(f"Profile · past history only, check dates before relating to training · “{history}”", detail=True)
        if background.get("on_cycle") is True and background.get("current_drugs") and filters.get("last") == str(e.anchor):
            e.add(f"Profile · current use only · “{background['current_drugs']}”", detail=True)
