"""A08 and A09 manual workout checks against a disposable HTTPS stack."""
from datetime import date, timedelta
from decimal import Decimal
import secrets
from uuid import uuid4


def verify_workouts(request, host, sql, foreign):
    name = "manual-alpha"
    cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                      code=host("scripts/account", "invite")))
    request("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height=dict(value="180", unit="cm"),
                                  display_units="metric", initial_weight=dict(value="90", unit="kg"),
                                  squat="high_bar", deadlift="conventional"), cookie, account=name)

    def api(path="", body=None, status=200):
        return request("workouts" + path, body, cookie, status=status, account=name)

    def library(data):
        return request("exercises", data, cookie, account=name)["id"]

    def confirm(draft, plan, status=200, submission=None):
        return api("/save", dict(draft=draft, token=plan["token"],
                                 submission_id=submission or str(uuid4())), status)

    def save(draft):
        plan = api("/preview", draft)
        assert plan["ready"]
        return api("/" + confirm(draft, plan)["id"])

    def exercise(id_, results, **fields):
        return dict(kind="exercise", exercise_id=id_, sets=results) | fields

    def weighted(load, reps=None, **fields):
        return dict(load=dict(value=str(load), unit="lb"), reps=None if reps is None else str(reps)) | fields

    def rounded(series):
        return [dict(result, round_number=index) for index, result in enumerate(series, 1)]

    options = api("/form")
    known = {row["starter_key"]: row["id"] for row in options["exercises"]}
    today = date.fromisoformat(options["today"])
    assert date.fromisoformat(options["proposed_date"]) in (today, today - timedelta(days=1))

    def day(offset):
        return (today + timedelta(days=offset)).isoformat()

    def draft(offset, entries, **fields):
        return dict(logged_on=day(offset), entries=entries) | fields

    first = dict(name="Synthetic program", starts_on=day(-65), goal="Practice")
    plan = request("periods/blocks/preview", first, cookie, account=name)
    block = request("periods/blocks/save", dict(draft=first, token=plan["token"], submission_id=str(uuid4())),
                    cookie, account=name)["id"]
    bike = library(dict(name="Synthetic bicycle ride"))
    finger = library(dict(name="Synthetic finger extensions", resistance="fixed"))
    roller = library(dict(name="Synthetic wrist roller", resistance="fixed"))
    crush = library(dict(name="Synthetic grip trainer", resistance="fixed"))
    smith = library(dict(name="Synthetic incline Smith bench", resistance="weight"))
    bands = library(dict(name="Synthetic band pull-apart", resistance="band"))

    # Superset members are intentionally submitted in the reordered sequence.
    paired = dict(kind="superset", members=[
        exercise(known["pullup"], rounded([weighted(0, n) for n in (16, 14, 10)])),
        exercise(smith, rounded([weighted(load, reps) for load, reps in ((140, 6), (120, 8), (110, 7))])),
    ])
    merged = save(draft(-50, [paired], week=3, days=[4, 5], started_at="23:06", ended_at="01:12",
                        description="w3d4-5", notes="Synthetic late session"))
    assert merged["logged_on"] == merged["original_logged_on"] == day(-50)
    assert merged["time_of_day"] == "Night" and merged["block_id"] == block and merged["days"] == [4, 5]
    pullups, bench = merged["activities"]
    assert pullups["exercise_id"] == known["pullup"] and bench["exercise_id"] == smith
    assert pullups["group_kind"] == "superset" and pullups["group_id"] == bench["group_id"]
    assert [row["full_reps"] for row in pullups["sets"]] == [16, 14, 10]
    assert [(row["round_number"], row["full_reps"]) for row in bench["sets"]] == [(1, 6), (2, 8), (3, 7)]
    assert all(row["load"] == "0" and row["load_meaning"] == "added" for row in pullups["sets"])

    circuit = dict(kind="circuit", members=[
        exercise(roller, rounded([{"reps": "3"}, {"outcome": "skipped"}, {"reps": "3"}, {"reps": "3"}])),
        exercise(finger, rounded([{"reps": "25"}] * 4)),
        exercise(crush, rounded([{"reps": "5"}, {"reps": "6"}, {"reps": "5"}, {"reps": "5"}])),
    ])
    circuit_draft = draft(-70, [circuit], assignment="assign", block_id=block, description="Circuit")
    circuit_plan = api("/preview", circuit_draft)
    assert circuit_plan["boundary_edits"][0]["after"]["starts_on"] == day(-70)
    assert circuit_plan["boundary_edits"][0]["after"]["ends_on"] is None
    sql("ALTER TABLE activity_sets ADD CONSTRAINT synthetic_manual_failure CHECK (reported_reps <> 25)")
    retry = str(uuid4())
    confirm(circuit_draft, circuit_plan, 503, retry)
    assert request("periods", cookie=cookie, account=name)["blocks"][0]["starts_on"] == day(-65)
    assert sql("SELECT count(*) FROM workouts WHERE description='Circuit'") == "0"
    sql("ALTER TABLE activity_sets DROP CONSTRAINT synthetic_manual_failure")
    outcome = confirm(circuit_draft, circuit_plan, submission=retry)
    assert confirm(circuit_draft | {"description": "Lost reply"}, circuit_plan, submission=retry) == outcome
    record = api("/" + outcome["id"])
    assert request("periods", cookie=cookie, account=name)["blocks"][0]["starts_on"] == day(-70)
    roller_result, fixed, grip = [activity["sets"] for activity in record["activities"]]
    assert [row["round_number"] for row in roller_result] == [1, 2, 3, 4]
    assert roller_result[1]["outcome"] == "skipped" and roller_result[1]["full_reps"] is None
    assert [row["full_reps"] for row in fixed] == [25] * 4
    assert all(row["resistance"] == "fixed" and row["load"] is None for row in fixed)
    assert [row["full_reps"] for row in grip] == [5, 6, 5, 5]
    request("workouts/" + outcome["id"], cookie=foreign, account="alpha", status=404)

    attempts = save(draft(-20, [
        exercise(known["conventional"], [
            weighted(405, 1, straps=True, belt=False, outcome="completed"),
            weighted(455, 1, straps=True, purpose="top", rpe="~9.5"),
            weighted(500, 0, straps=True, outcome="missed"), weighted(500, 0, straps=True, outcome="missed"),
            weighted(455, "0.99", straps=False, outcome="missed", rpe="<5"),
        ]),
        exercise(known["bench"], [
            weighted(250, 1, elbow_wraps=True, rpe="10", outcome="completed"),
            weighted(265, 0, elbow_wraps=False, outcome="missed"),
            weighted(275, outcome="unknown", reported_result="N/A"),
        ]),
    ], started_at="00:09", description="Synthetic attempts"))
    assert attempts["logged_on"] == day(-20) and attempts["time_of_day"] == "Night"
    deadlifts, benches = [activity["sets"] for activity in attempts["activities"]]
    assert [(row["full_reps"], row["missed"]) for row in deadlifts] == [(1, False), (1, None), (0, True), (0, True), (0, True)]
    assert deadlifts[2]["id"] != deadlifts[3]["id"] and deadlifts[2]["load"] == deadlifts[3]["load"] == "500"
    assert deadlifts[-1]["reported_reps"] == deadlifts[-1]["partial_fraction"] == "0.99"
    assert deadlifts[-1]["rpe_kind"] == "<" and deadlifts[-1]["rpe_input"] == "<5"
    assert [row["straps"] for row in deadlifts] == [True, True, True, True, False]
    assert deadlifts[0]["belt"] is False and deadlifts[1]["belt"] is None
    assert [(row["full_reps"], row["missed"]) for row in benches] == [(1, False), (0, True), (None, None)]
    assert benches[2]["result_text"] == "N/A" and benches[2]["reported_reps"] is None

    # Shared dates are reviewed before auto membership. A new collision invalidates an earlier preview.
    cycling = dict(kind="cardio", exercise_id=bike, equipment="Synthetic upright bike",
                   sets=[dict(duration="29:30", approximate_duration=True, intensity="Light to moderate",
                              notes="Two loops")])
    same_day = draft(-20, [cycling], description="CARDIO", ended_at="17:47")
    plan = api("/preview", same_day)
    assert plan["stage"] == "dates" and len(plan["shared"]) == 1
    assert plan["shared"][0]["started_at"] == "00:09:00" and plan["shared"][0]["activities"]
    confirm(same_day, plan, 409)
    same_day["shared_date_review"] = [{"id": attempts["id"], "revision": attempts["revision"]}]
    stale = api("/preview", same_day)
    assert stale["ready"]
    ride = api("/" + confirm(same_day, stale)["id"])
    confirm(same_day, stale, 409)
    record = ride["activities"][0]["sets"][0]
    assert ride["block_id"] == block and ride["time_of_day"] == "Afternoon" and ride["week"] is None
    assert record["duration_input"] == "29:30" and Decimal(record["duration_seconds"]) == 1770
    assert record["approximate_duration"] and record["distance"] is None and record["intensity"] == "Light to moderate"
    assert ride["activities"][0]["kind"] == "cardio"

    unplanned = save(draft(-19, [exercise(bands, [dict(setting="Red", reps="8.5", rpe="8–9")])],
                           description="Unprogrammed band work"))
    assert unplanned["explicitly_unassigned"] and unplanned["block_id"] is None and unplanned["time_of_day"] is None
    band_set = unplanned["activities"][0]["sets"][0]
    assert band_set["setting_kind"] == "band" and band_set["load"] is None and band_set["full_reps"] == 8
    assert band_set["partial_fraction"] == "0.5" and band_set["rpe_kind"] == "range"

    evidence = save(draft(-16, [exercise(known["barbell_hold"], [weighted(405, duration="4"),
                    dict(load=dict(value="92.50", unit="kg"), duration="6.25")]),
                               exercise(known["bench"], [weighted(100)]),
                               exercise(smith, [weighted(100)], notes="Synthetic result left unknown"),
                               exercise(finger, [], skipped=True, notes="Synthetic reason")]))
    hold, notes_only, skipped = evidence["activities"]
    assert hold["sets"][0]["duration_seconds"] == "4" and hold["sets"][0]["full_reps"] is None
    assert hold["sets"][1]["load"] == "92.50" and hold["sets"][1]["load_unit"] == "kg"
    assert hold["sets"][1]["duration_seconds"] == "6.25"
    assert notes_only["exercise_id"] == smith and notes_only["sets"][0]["full_reps"] is None
    assert skipped["skipped"] and skipped["sets"] == []
    for malformed in ("RPE 75%", "11", "<0", ">10", "9–7"):
        response = api("/preview", draft(-12, [exercise(smith, [weighted(100, 2, rpe=malformed)])]), 422)
        assert response["detail"]["field"].endswith(".rpe")
    api("/preview", draft(-12, [exercise(smith, [weighted(100)])]), 422)
    api("/preview", draft(-12, [exercise(smith, [weighted(100, 2, duration="-4")])]), 422)
    api("/preview", draft(-12, [exercise(smith, [weighted(100, 2)])], assignment="unassign", week=3), 422)
    api("/preview", draft(-12, [exercise(smith, [dict(load=dict(value="0", unit="lb", meaning="assistance"), reps="1")])]), 422)
    second = dict(name="Overlapping program", starts_on=day(-10))
    block_plan = request("periods/blocks/preview", second, cookie, account=name)
    alternate = request("periods/blocks/save", dict(draft=second, token=block_plan["token"], submission_id=str(uuid4())),
                        cookie, account=name)["id"]
    partial = draft(-7, [exercise(smith, [weighted(405, 1, full_reps=0, outcome="partial")])],
                    approximate_date=True)
    conflict = api("/preview", partial)
    assert conflict["stage"] == "assignment" and {row["id"] for row in conflict["covering"]} == {block, alternate}
    assert not conflict["ready"]
    exact = save(partial | {"assignment": "assign", "block_id": alternate})
    result = exact["activities"][0]["sets"][0]
    assert exact["approximate_date"] and exact["block_id"] == alternate
    assert result["reported_reps"] == "1" and result["full_reps"] == 0
    assert result["partial"] and result["partial_fraction"] is None and result["missed"] is False
    print("Manual workout dates, A08 groups, A09 attempts, units, rollback and retry passed")
    return [cookie, outcome["id"]]
