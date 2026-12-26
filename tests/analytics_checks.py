"""Synthetic A11–A12 services over the disposable HTTPS stack.

Expected values come from the written specification, hand arithmetic, or separate SQL
over the stored rows. The service never supplies its own expectation.
"""
from decimal import Decimal, getcontext
from fractions import Fraction
import secrets
from urllib.parse import urlencode
from uuid import uuid4

from import_checks import Client

getcontext().prec = 40
KG = Decimal("0.45359237")
YEAR = dict(last="2026-12-24")


class Lifter(Client):
    def ask(self, path, status=200, **query):
        return self.use("analytics/" + path + "?" + urlencode(query, doseq=True), status=status)

    def log(self, day, *entries, **fields):
        draft = dict(logged_on=day, entries=list(entries)) | fields
        plan = self.use("workouts/preview", draft)
        if plan["stage"] == "dates":
            draft["shared_date_review"] = [dict(id=row["id"], revision=row["revision"]) for row in plan["shared"]]
            plan = self.use("workouts/preview", draft)
        assert plan["ready"], plan
        return self.use("workouts/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))["id"]

    def correct(self, key, update):
        """Change a saved workout through the source editor."""
        path = "sources/workouts/" + key
        opened = self.use(path)
        workout = opened["values"]
        update(workout)
        draft = dict(revision=opened["revision"], action="edit", workout=workout)
        plan = self.use(path + "/preview", draft)
        assert plan["ready"], plan
        return self.use(path + "/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))

    def body(self, **draft):
        plan = self.use("body-entry/preview", draft)
        return self.use("body-entry/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))["ids"]

    def period(self, kind, name, first, last=None, **fields):
        draft = dict(name=name, starts_on=first, ends_on=last) | fields
        plan = self.use(f"periods/{kind}/preview", draft)
        return self.use(f"periods/{kind}/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))["id"]


def lift(exercise, *sets, **fields):
    return dict(kind="exercise", exercise_id=exercise, sets=list(sets)) | fields


def done(load, reps=1, unit="lb", **fields):
    return dict(load=dict(value=str(load), unit=unit), reps=str(reps)) | fields


def missed(load, **fields):
    return done(load, 0, outcome="missed", **fields)


def number(item):
    return Decimal(item["value"])


def shown(item):
    item = item if "display" in item else item["value"]
    return item["display"]["value"] + " " + item["display"]["unit"]


def reasons(items):
    return {item["reason"]: item["count"] for item in items}


def single(result, slot, name="heaviest_single"):
    item, = [item for item in result["lifts"] if item["slot"] == slot]
    return item["exercises"][0]["series"][name]


def verify_analytics(request, host, sql, foreign):
    name = "analytics-alpha"
    cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                      code=host("scripts/account", "invite")))
    c = Lifter(request, name, cookie)
    c.use("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height={"value": "180", "unit": "cm"},
          display_units="imperial", initial_weight={"value": "140", "unit": "lb"}, weigh_date="2025-06-01",
          squat="low_bar", deadlift="conventional"))
    owner = sql(f"SELECT user_id FROM credentials WHERE username='{name}'")
    known = {row["starter_key"]: row["id"] for row in c.use("workouts/form")["exercises"]}
    squat, bench, pull, sumo, curl, press, hold, chin = (known[key] for key in (
        "low_bar", "bench", "conventional", "sumo", "leg_curl", "incline_dumbbell_press", "barbell_hold", "pullup"))
    assert c.ask("annual", **YEAR)["lifts"][0]["exercises"][0]["series"]["heaviest_single"]["peak"] is None
    assert c.ask("training")["volume"]["sets"] == 0

    # A11. The complete controlled history, with a distracting single beyond each boundary.
    c.log("2025-12-24", lift(squat, done(340)))
    bench_open = c.log("2025-12-27", lift(bench, done(210)))
    c.log("2025-12-29", lift(pull, done(160, unit="kg")))
    c.log("2026-01-01", lift(squat, done(315)))
    beyond = c.log("2026-01-22", lift(squat, done(330)))
    c.log("2026-06-17", lift(pull, done(455, "0.99", outcome="missed")))
    c.log("2026-09-17", lift(bench, done(255)))
    c.log("2026-09-18", lift(squat, done(405)))
    nov16 = c.log("2026-11-16", lift(bench, done(225), done(210, 3), *(done(190, 3) for _ in range(3)),
                                     notes="Synthetic plan was 235 and a 275 unrack"))
    c.log("2026-11-26", lift(squat, done(395)))
    c.log("2026-12-01", lift(squat, done(390)), started_at="00:09")
    c.log("2026-12-07", lift(bench, done(255)))
    c.log("2026-12-08", lift(squat, done(405, 1, full_reps=0, outcome="partial"), *(done(365) for _ in range(3))))
    c.log("2026-12-15", lift(squat, done(375)),
          lift(bench, done(250), missed(265), dict(load=dict(value="275", unit="lb"), outcome="unknown", reported_result="N/A")),
          lift(pull, done(405, straps=True), done(455, straps=True), missed(500, straps=True), missed(500, straps=True)))
    result = c.ask("annual", **YEAR)
    assert (result["first"], result["last"]) == ("2025-12-25", "2026-12-24")
    expected = {"squat": ("315 lb", "390 lb", "75 lb", "405 lb", ["2026-09-18"], "375 lb"),
                "bench": ("210 lb", "255 lb", "45 lb", "255 lb", ["2026-09-17", "2026-12-07"], "250 lb"),
                "deadlift": ("352.7 lb", "455 lb", "102.3 lb", "455 lb", ["2026-12-15"], "455 lb")}
    for slot, (opening, closing, change, peak, dates, latest) in expected.items():
        found = single(result, slot)
        assert (found["opening"]["first"], found["opening"]["last"]) == ("2025-12-25", "2026-01-21")
        assert (found["closing"]["first"], found["closing"]["last"]) == ("2026-11-27", "2026-12-24")
        assert [shown(found["opening"]["best"]), shown(found["closing"]["best"]), shown(found["change"]["difference"])] == [
            opening, closing, change], slot
        assert (shown(found["peak"]), found["peak"]["dates"], shown(found["latest"])) == (peak, dates, latest)
        assert found["latest"]["dates"] == ["2026-12-15"]
        for best in (found["opening"]["best"], found["closing"]["best"], found["peak"], found["latest"]):
            for key in best["set_ids"]:
                source = result["sets"][key]
                assert source["on"] in best["dates"]
                stored = c.use("workouts/" + source["workout_id"])
                kept, = [s for a in stored["activities"] for s in a["sets"] if s["id"] == key]
                assert kept["full_reps"] == 1 and stored["logged_on"] == source["on"]
                assert c.use(result["workouts"][source["workout_id"]]["source"].removeprefix("/api/"))["revision"] == (
                    result["workouts"][source["workout_id"]]["revision"])
    difference = number(single(result, "deadlift")["change"]["difference"])
    assert abs(difference - (455 - 160 / KG)) < Decimal("1e-28")
    pulls = result["lifts"][2]["exercises"][0]
    assert pulls["equipment_differences"] == {"straps": {"opening": [None], "closing": [True]}}
    assert shown(pulls["heaviest_attempt"]) == "500 lb" and len(pulls["heaviest_attempt"]["set_ids"]) == 2
    benches = result["lifts"][1]["exercises"][0]
    assert reasons(benches["excluded"]["heaviest_single"]) == {
        "different_rep_count": 4, "no_completed_rep": 1, "result_unconfirmed": 1}
    partial, = result["lifts"][0]["exercises"][0]["unsuccessful_attempts"]
    assert result["sets"][partial]["result"] == "partial" and result["sets"][partial]["reported_reps"] == "1"
    strapless = c.ask("annual", **YEAR, straps="not_used")
    assert strapless["lifts"][1]["filters_not_applicable"] == ["straps"]
    assert single(strapless, "deadlift")["change"] is None and single(strapless, "bench")["change"]
    assert reasons(strapless["lifts"][2]["exercises"][0]["excluded_by_filters"]) == {"straps_different": 4, "straps_unknown": 2}
    calendar = c.ask("annual", first="2025-01-01", last="2025-12-31")
    assert single(calendar, "squat")["opening"]["first"] == "2025-01-01"
    assert shown(single(calendar, "squat")["closing"]["best"]) == "340 lb"
    c.ask("annual", first="2026-12-01", last="2026-12-24", status=422)
    c.ask("annual", straps="sometimes", status=422)
    c.ask("annual", unknown="1", status=422)

    # A corrected date moves a single into the opening window. Removing a source opens a gap.
    def move(workout):
        workout["logged_on"] = "2026-01-21"
    c.correct(beyond, move)
    assert shown(single(c.ask("annual", **YEAR), "squat")["change"]["difference"]) == "60 lb"
    c.edit("sources/workouts/" + beyond, "delete")
    c.edit("sources/workouts/" + bench_open, "delete")
    gap = single(c.ask("annual", **YEAR), "bench")
    assert gap["change"] is None and gap["unavailable"] == ["opening"] and gap["opening"]["best"] is None
    assert shown(gap["opening"]["nearest"]) == "255 lb" and gap["opening"]["nearest"]["dates"] == ["2026-09-17"]
    assert shown(single(c.ask("annual", **YEAR), "squat")["change"]["difference"]) == "75 lb"
    print("A11 windows, bests, ties, peaks, sources, filters, date correction and missing endpoint passed", flush=True)

    def strength(exercise, **query):
        result = c.ask("strength", exercise_id=exercise, **query)
        return result, result["exercises"][0]

    # A12. Change only the effort of one saved set.
    estimate_day = c.log("2026-08-05", lift(press, done(225, 5, rpe="8")))
    def estimates(rating):
        def rate(workout):
            workout["entries"][0]["sets"][0]["rpe"] = rating
            if rating is None:
                workout["entries"][0]["sets"][0].pop("rpe")
        if rating != "8":
            c.correct(estimate_day, rate)
        result, _ = strength(press)
        (key, found), = result["estimates"].items()
        assert found["performed_reps"] == result["sets"][key]["full_reps"] == 5
        assert (found["unadjusted"]["formula"], shown(found["unadjusted"]["e1rm"])) == ("epley", "262.5 lb")
        volume = c.ask("training", exercise_id=press)["volume"]
        assert volume["full_reps"] == 5 and shown(volume["load_volume"][0]["value"]) == "1125 lb·reps"
        return found["adjusted"]
    first = estimates("8")
    assert (first["calculation_reps"], first["formula"], shown(first["e1rm"])) == ("7", "brzycki", "270 lb")
    half = estimates("9.5")
    assert (half["calculation_reps"], half["formula"], half["e1rm"]["value"]) == ("5.5", "epley", "266.25")
    assert shown(estimates("9")["e1rm"]) == "261.3 lb"
    for rating, reason in [("<5", "effort_bounded"), ("~8", "effort_approximate"), ("8–9", "effort_range"),
                           ("0", "adjusted_reps_above_ten"), (None, "effort_missing")]:
        assert estimates(rating) == {"unavailable": reason}

    # Independent series, equipment conditions and records outside the visible range.
    c.log("2026-08-10", lift(sumo, done(405), done(315, 5), done(225, 9, rpe="9"), done(225, 9, rpe="8"), done(225, 11, rpe="10")))
    _, found = strength(sumo)
    measures = found["series"][0]["measures"]
    assert [shown(measures[key]["overall"]) for key in ("heaviest_single", "unadjusted_e1rm", "adjusted_e1rm")] == [
        "405 lb", "367.5 lb", "300 lb"]
    assert reasons(measures["adjusted_e1rm"]["excluded"]) == {
        "above_ten_reps": 1, "adjusted_reps_above_ten": 1, "effort_missing": 1, "performed_single": 1}
    c.log("2026-08-11", lift(sumo, done(455, straps=True, belt=True), done(445, straps=False), done(450)))
    for query, best in [({}, "455 lb"), (dict(straps="not_used"), "445 lb"), (dict(straps="used", belt="used"), "455 lb")]:
        assert shown(strength(sumo, **query)[1]["series"][0]["measures"]["heaviest_single"]["overall"]) == best
    _, later = strength(bench, first="2026-12-01", last="2026-12-24")
    best = later["series"][0]["measures"]["heaviest_single"]
    assert [event["kind"] for event in best["events"]] == ["tie"] and shown(best["period"]) == "255 lb"
    assert best["events"][0]["previous"]["dates"] == ["2026-09-17"]
    print("A12 effort variants, formulas, independent series, strap filters and prior records passed", flush=True)

    # Volume against hand values and a separate SQL total.
    nov = c.ask("training", first="2026-11-16", last="2026-11-16", exercise_id=bench)["volume"]
    assert (nov["sets"], nov["full_reps"], shown(nov["load_volume"][0]["value"])) == (5, 13, "2565 lb·reps")
    c.log("2026-08-12", lift(chin, done(0, 12), done(45, 5), dict(load=dict(value="30", unit="lb", meaning="assistance"), reps="8")),
          lift(hold, *(dict(load=dict(value="405", unit="lb"), duration=seconds) for seconds in ("10", "7", "4"))),
          lift(press, done("92.5", "8.5", unit="kg", purpose="top"), done(60, 10, purpose="warmup")))
    totals = c.ask("training", include_sets="true")
    volume = totals["volume"]
    counted = "full_reps>0 AND purpose IS DISTINCT FROM 'warmup' AND outcome IS DISTINCT FROM 'unknown'"
    sets, reps, load = sql(f"""SELECT count(*),sum(full_reps),sum(load_lb*full_reps) FILTER (WHERE load_meaning='total')
        FROM activity_sets WHERE user_id='{owner}' AND {counted}""").split("|")
    assert (volume["sets"], volume["full_reps"]) == (int(sets), int(reps))
    loads = {item["convention"]: item for item in volume["load_volume"]}
    assert abs(number(loads["total"]["value"]) - Decimal(load)) < Decimal("1e-15")
    assert shown(loads["added"]["value"]) == "225 lb·reps" and loads["added"]["sets"] == 2
    assert reasons(volume["load_not_counted"]) == {"assistance": 1}
    assert reasons(volume["excluded"])["timed_without_reps"] == 3 and reasons(volume["excluded"])["warmup"] == 1
    assert len(volume["set_ids"]) == len(set(volume["set_ids"])) == sum(row["sets"] for row in totals["sessions"])
    assert set(volume["set_ids"]) <= totals["sets"].keys()
    timed, = totals["timed"]
    assert timed["seconds"]["display"] == "21" and timed["longest"][0]["seconds"]["display"] == "10"
    c.use(f"exercises/{press}/settings", dict(mode="all", setting="muscles", muscles=dict(
        primary=["Pecs", "Front delts"], secondary=["Triceps"]),
        revision=c.use("exercises")["revision"]))
    day = dict(first="2026-08-12", last="2026-08-12")
    muscles = {row["muscle"]: (row["primary_sets"], row["secondary_sets"])
               for row in c.ask("training", exercise_id=press, **day)["volume"]["muscles"]}
    assert muscles == {"Pecs": (1, 0), "Front delts": (1, 0), "Triceps": (0, 1)}
    assert c.ask("training", exercise_id=press, muscle="Triceps", muscle_list="primary", **day)["volume"]["sets"] == 0
    assert c.ask("training", exercise_id=press, purpose="warmup", **day)["volume"]["sets"] == 1

    # Dated types control assumed effort. A recorded rating overrides it.
    effort_day = c.log("2026-08-14", lift(squat, done(300, 4), done(300, 4)), lift(curl, done(90, 12), done(90, 12)))
    day = dict(first="2026-08-14", last="2026-08-14")
    effort = c.ask("training", **day)["effort"]
    assert effort["sets_at_or_above"] == len(effort["assumed"]) == 2 and len(effort["unknown"]) == 2
    assert c.ask("training", min_rpe="8", **day)["volume"]["full_reps"] == 24
    assert c.ask("training", min_rpe="9", **day)["volume"]["sets"] == 0
    def rate(workout):
        for item in workout["entries"][1]["sets"]:
            item["rpe"] = "7"
    c.correct(effort_day, rate)
    after = c.ask("training", **day)
    assert after["effort"]["sets_at_or_above"] == 0 and after["volume"]["full_reps"] == 32
    c.use(f"exercises/{squat}/settings", dict(mode="dated", effective_on="2026-08-14", setting="type", role="strength",
                                              revision=c.use("exercises")["revision"]))
    assert c.ask("training", **day)["effort"]["sets_at_or_above"] == 2
    assert c.ask("training", first="2026-12-01", last="2026-12-01")["effort"]["sets_at_or_above"] == 1
    assert not c.ask("training", first="2026-01-01", last="2026-01-01")["effort"]["assumed"]
    c.use(f"exercises/{squat}/settings", dict(mode="all", setting="type", role="competition",
                                              revision=c.use("exercises")["revision"]))
    c.use(f"exercises/{curl}/settings", dict(mode="dated", effective_on="2026-08-10", setting="link", target_id=squat,
                                             linked=True, revision=c.use("exercises")["revision"]))
    supported = c.ask("support/" + squat, **day)["groups"]
    assert {key: group["volume"]["sets"] for key, group in supported.items()} == {"lift": 2, "accessory": 2}
    print("Volume, muscle columns, effort assumptions, dated roles and linked work passed", flush=True)

    # Unequal and overlapping periods, merged days and shared dates. Curls isolate the totals.
    ride = c.use("exercises", dict(name="Synthetic comparison ride"))["id"]
    block = c.period("blocks", "Synthetic short block", "2025-03-01", "2025-03-14", goal="Synthetic goal")
    phase = c.period("phases", "Synthetic long phase", "2025-03-10", "2025-04-06")
    for index in range(1, 13, 2):
        extra = dict(week=1, days=[4, 5]) if index == 1 else {}
        c.log(f"2025-03-{index:02d}", lift(curl, done(50, 10), done(50, 10)), **extra)
    for index in range(15, 25):
        c.log(f"2025-03-{index}", lift(curl, done(50, 10)))
    c.log("2025-03-03", dict(kind="cardio", exercise_id=ride, sets=[dict(duration="34:30")]),
          description="unprogrammed ride", assignment="unassign")
    c.log("2025-03-05", dict(kind="cardio", exercise_id=ride, sets=[dict(duration="28:00")]))
    compared = c.ask("compare", period=[f"block:{block}", "2025-03-10:2025-04-06", f"phase:{phase}"], exercise_id=curl)
    short, interval, long = compared["periods"]
    assert [p["period"]["elapsed_days"] for p in (short, interval, long)] == [14, 28, 28]
    assert short["frequency"]["training_date_count"] == 6 and short["frequency"]["dates_per_week"]["value"] == "3"
    assert short["period"]["named"][0]["goal"] == "Synthetic goal" and short["frequency"]["program_days"] == 2
    assert short["period"]["sessions_outside_block"]["count"] == 1
    assert long["frequency"]["training_date_count"] == 11 and long["volume"]["sets"] == 12
    assert interval["volume"] == long["volume"] and len(compared["overlaps"]) == 3
    assert short["volume"]["sets"] == 12 and compared["combined"]["sets"] == 22
    assert compared["combined"]["full_reps"] == 220 and compared["combined"]["training_dates"] == 16
    changes = {item["measure"]: item for item in compared["changes"][0]["measures"]}
    assert (changes["sets"]["earlier"]["value"], changes["training_dates"]["later"]["value"]) == ("12", "11")
    assert shown(changes["heaviest_load"]["earlier"]) == shown(changes["heaviest_load"]["later"]) == "50 lb"
    assert changes["sets"]["change"]["difference"]["value"] == "0" and changes["training_dates"]["change"]["percent"]["display"] == "83.3"
    assert "heaviest_single" not in changes and changes["heaviest_load"]["exercise_id"] == curl
    merged = [c.ask("training", block_id=block, week=1, day=day) for day in ([4], [5], [4, 5])]
    assert [item["volume"]["sets"] for item in merged] == [2, 2, 2]
    whole = dict(first="2025-03-01", last="2025-03-14")
    rides = c.ask("training", activity="cardio", **whole)
    assert rides["timed"][0]["seconds"]["value"] == "3750" and rides["timed"][0]["pace"] is None
    assert (rides["frequency"]["sessions"], rides["frequency"]["training_date_count"]) == (2, 2)
    # Chart points keep both sessions of a shared date and leave unlogged dates out.
    charted = c.ask("training", **whole)
    shared = [row for row in charted["workouts"].values() if row["on"] == "2025-03-03"]
    assert sorted((row["work"][0]["exercise"], row["work"][0]["seconds"] and row["work"][0]["seconds"]["value"],
                   row["work"][0]["distance"]) for row in shared) == [
        ("Lying leg curl", None, None), ("Synthetic comparison ride", "2070", None)]
    assert [(row["on"], row["sets"], row["full_reps"]) for row in charted["dates"]] == [
        (f"2025-03-{day:02d}", 2, 20) for day in range(1, 13, 2)]
    assert [(row["first"], row["last"], row["training_dates"], row["sessions"]) for row in charted["frequency"]["weeks"]] == [
        ("2025-03-01", "2025-03-02", 1, 1), ("2025-03-03", "2025-03-09", 4, 6), ("2025-03-10", "2025-03-14", 1, 1)]
    assert [(row["on"], row["seconds"]["value"], row["distance"]) for row in charted["timed"][0]["dates"]] == [
        ("2025-03-03", "2070", None), ("2025-03-05", "1680", None)]
    both = charted["frequency"]
    assert (both["sessions"], both["training_date_count"]) == (8, 6)
    assert c.ask("training", activity="exercise", **whole)["frequency"]["sessions"] == 6
    c.ask("compare", period=["block:not-a-key"], status=422)

    # Body context uses dated records alone.
    for day, weight in (("2025-03-02", "150"), ("2025-03-12", "148.5")):
        c.body(kind="bodyweight", logged_on=day, weight=dict(value=weight, unit="lb"))
    c.body(kind="bodyweight", logged_on="2025-04-01", weight=dict(value="147.2", unit="lb"))
    sql(f"UPDATE weigh_ins SET date_precision='month' WHERE user_id='{owner}' AND logged_on='2025-04-01'")
    for day, size in (("2025-03-02", "14.125"), ("2025-03-12", "15")):
        c.body(kind="measurements", logged_on=day, site="Upper arms", readings=[dict(value=size, unit="in", side="both")])
    c.body(kind="measurements", logged_on="2025-03-12", site="Upper arms",
           readings=[dict(value="16", unit="in", side="both", flexed=True)])
    c.body(kind="nutrition", logged_on="2025-03-02", protein_g="150", carbohydrate_g="250", fat_g="60")
    c.body(kind="nutrition", logged_on="2025-03-03", supplied_kcal="0")
    c.body(kind="nutrition", logged_on="2025-03-04", supplied_kcal="2200", protein_g="100")
    context = c.ask("body", block_id=block)
    assert context["period"]["scope"] == "calendar" and shown(context["bodyweight"]["change"]["difference"]) == "-1.5 lb"
    arms = {row["flexed"]: row for row in context["circumference"]}
    assert shown(arms[None]["change"]["difference"]) == "0.875 in" and arms[None]["missing_context"] == ["flexed"]
    assert arms[True]["change_unavailable"] == "needs_two_dates"
    food = context["nutrition"]["metrics"]
    assert food["kcal"]["dates"] == 3 and food["kcal"]["estimated_dates"] == 1
    assert Fraction(food["kcal"]["total"]["value"]) == 2140 + 0 + 2200 and shown(food["kcal"]["average"]) == "1447 kcal"
    assert [(row["on"], row["values"]["kcal"]["display"]["value"], row["estimated"], row["values"]["fat_g"] is None)
            for row in context["nutrition"]["records"]] == [
        ("2025-03-02", "2140", True, False), ("2025-03-03", "0", False, True), ("2025-03-04", "2200", False, True)]
    assert food["protein_g"]["dates"] == 2 and shown(food["protein_g"]["average"]) == "125 g"
    april = c.ask("body", first="2025-04-01", last="2025-04-30")["bodyweight"]
    assert april["change"] is None and april["readings"][0]["defaulted_day"]
    assert compared["periods"][0]["body"]["bodyweight"]["readings"] == []
    # With no first date, each chart starts at its own first record.
    c.body(kind="bodyweight", logged_on="2025-02-01", weight=dict(value="151", unit="lb"))
    first = {kind: c.ask("body", kind=kind)["period"]["first"] for kind in ("bodyweight", "measurements", "nutrition")}
    assert first["measurements"] == first["nutrition"] == "2025-03-02"
    assert c.ask("body")["period"]["first"] == first["bodyweight"] == "2025-02-01", first
    print("Unequal and overlapping periods, merged days, rides and body context passed", flush=True)

    # Deferred import values enter only after approval. The Mar 16 shape has synthetic wording.
    text = """2024-03-14 Lift
Bench press (90kgx1, 82.5Gx4)
Reps: 1,8,8,7,7
Notes: Also did a 100 kg single."""
    review = c.start(text)
    while any(q["code"] not in {"load_unit", "extra_set"} for q in review["questions"]):
        q = next(q for q in review["questions"] if q["code"] not in {"load_unit", "extra_set"})
        review = c.step(review, "answer", q["id"], value=bench if q["code"] == "exercise" else q["choices"][0]["value"])
    query = dict(first="2024-03-14", last="2024-03-14", exercise_id=bench)
    assert c.ask("training", **query)["volume"]["sets"] == 0
    saved = c.save(review)
    before = c.ask("training", **query)
    assert (before["volume"]["sets"], before["volume"]["full_reps"]) == (5, 31)
    assert (before["volume"]["load_volume"][0]["sets"], before["volume"]["load_volume"][0]["of_sets"]) == (1, 5)
    assert reasons(before["volume"]["load_not_counted"]) == {"load_unknown": 4}
    assert len(before["coverage"]["sessions_with_pending_review"]) == 1
    def top():
        return strength(bench, first="2024-03-14", last="2024-03-14")[1]["series"][0]["measures"]["heaviest_single"]
    assert shown(top()["period"]) == "198.4 lb"
    for code, value, expected in (("load_unit", "kg", (5, 31, 5)), ("extra_set", "accept", (6, 32, 6))):
        q = next(q for q in saved["questions"] if q["code"] == code)
        decision = dict(action="answer", ids=[q["id"]], value=value)
        preview = c.post(saved, "preview", decision)
        saved = c.post(preview, "approve", decision)
        volume = c.ask("training", **query)["volume"]
        assert (volume["sets"], volume["full_reps"], volume["load_volume"][0]["sets"]) == expected
        assert shown(top()["period"]) == ("198.4 lb" if code == "load_unit" else "220.5 lb")
    total = (90 + Decimal("82.5") * 30 + 100) / KG
    assert abs(number(volume["load_volume"][0]["value"]) - total) < Decimal("1e-25")
    print("Partial import evidence and recomputation after each deferred approval passed", flush=True)

    # Display units change presentation only.
    imperial = c.ask("annual", **YEAR)
    sql(f"UPDATE profiles SET display_units='metric' WHERE user_id='{owner}'")
    metric = c.ask("annual", **YEAR)
    assert shown(single(metric, "deadlift")["opening"]["best"]) == "160 kg"
    assert single(metric, "squat")["peak"]["value"]["value"] == single(imperial, "squat")["peak"]["value"]["value"]
    sql(f"UPDATE profiles SET display_units='imperial' WHERE user_id='{owner}'")
    assert c.ask("annual", **YEAR) == imperial

    # A switched preference keeps both histories and withholds a combined change.
    body = dict(mode="dated", effective_on="2026-07-01", slot="deadlift", exercise_id=sumo)
    plan = c.use("exercises/competition/preview", body)
    links = [dict(exercise_id=item["exercise_id"], target_id=item["target_id"], action="keep") for item in plan["links"]]
    c.use("exercises/competition/confirm", dict(body, revision=plan["revision"], links=links))
    switched = c.ask("annual", **YEAR)["lifts"][2]
    assert switched["status"] == "switched"
    assert [(row["exercise"]["id"], row["competition_from"], row["competition_through"]) for row in switched["exercises"]] == [
        (pull, "2025-12-25", "2026-06-30"), (sumo, "2026-07-01", "2026-12-24")]
    assert all(row["series"]["heaviest_single"]["change"] is None for row in switched["exercises"])
    roles = strength(sumo, first="2026-01-01", last="2026-12-24")[1]["types"]
    assert [(row["type"], row["first"]) for row in roles] == [("variation", "2026-01-01"), ("competition", "2026-07-01")]

    choices = c.ask("options")
    assert {row["id"]: row["type"] for row in choices["exercises"]}[sumo] == "competition"
    assert next(row["sets"] for row in choices["exercises"] if row["id"] == ride) == 2
    assert [choices[kind][0]["name"] for kind in ("blocks", "phases")] == ["Synthetic short block", "Synthetic long phase"]
    other = Lifter(request, "beta", foreign)
    assert other.ask("options")["blocks"] != choices["blocks"]
    other.ask("strength", exercise_id=bench, status=404)
    other.ask("training", block_id=block, status=404)
    other.ask("support/" + bench, status=404)
    assert single(other.ask("annual", **YEAR), "bench")["peak"] is None
    request("analytics/annual", account=name, status=401)
    request("analytics/annual", cookie=cookie, account="beta", status=409)
    assert nov16 not in other.ask("training")["workouts"]
    print("Unit display, dated preference switch and account isolation passed", flush=True)
    return [name, cookie, c.ask("annual", **YEAR)]


def resume_analytics(request, state):
    name, cookie, before = state
    assert Lifter(request, name, cookie).ask("annual", **YEAR) == before
    print("Annual results match after restart")
