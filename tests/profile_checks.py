"""Synthetic Phase 05 checks run through the HTTPS smoke harness."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date, timedelta


def verify_setup(request, sql, alpha, beta):
    def profile(cookie, username, path="", body=None, status=200):
        return request("profile" + path, body, cookie, status=status, account=username)

    profile("", "alpha", status=401)
    profile(beta, "alpha", status=409)
    baseline = profile(alpha, "alpha")
    today = date.fromisoformat(baseline["today"])
    birthday = today.replace(year=today.year - 30, day=min(today.day, 28))
    earlier = date.fromisoformat(baseline["signup_date"]) - timedelta(days=2)
    setup = dict(birth_date=birthday.isoformat(), gender="Synthetic response",
                 height=dict(value="180", unit="cm"), display_units="imperial",
                 initial_weight=dict(value="92.50", unit="kg"), weigh_date=earlier.isoformat(),
                 squat="high_bar", deadlift="sumo")
    for field in ("birth_date", "gender", "height", "display_units", "initial_weight"):
        missing = {key: value for key, value in setup.items() if key != field}
        assert field in profile(alpha, "alpha", "/setup", missing, 422)["fields"]

    for invalid in ("2026-02-30", (today + timedelta(days=1)).isoformat(), 0):
        profile(alpha, "alpha", "/setup", dict(setup, birth_date=invalid), 422)
    assert not profile(alpha, "alpha")["setup_complete"]

    # Fail after the completion gate, profile and exercise writes. A retry must
    # be able to perform setup, and neither failed nor concurrent saves may add weight.
    sql("ALTER TABLE weigh_ins ADD CONSTRAINT synthetic_write_failure CHECK (weight <> 92.50)")
    profile(alpha, "alpha", "/setup", setup, 503)
    assert sql("SELECT count(*) FROM accounts WHERE setup_complete") == "0"
    for table in ("profiles", "exercises", "weigh_ins"):
        assert sql(f"SELECT count(*) FROM {table}") == "0"
    sql("ALTER TABLE weigh_ins DROP CONSTRAINT synthetic_write_failure")

    def complete(_):
        return profile(alpha, "alpha", "/setup", setup)

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(complete, range(2))) == [{"setup_complete": True}] * 2
    profile(alpha, "alpha", "/setup", dict(setup, initial_weight=dict(value="120", unit="lb")))
    assert sql("SELECT count(*) FROM weigh_ins") == "1"
    saved = profile(alpha, "alpha")
    assert saved["setup_complete"] and saved["age"] == 30
    assert saved["gender"] == setup["gender"]
    assert saved["birth_date"] == birthday.isoformat()
    assert not saved["classifications"]
    assert saved["background"]["lifetime_natural"] is None and saved["background"]["on_cycle"] is None
    assert saved["competition_lifts"] and [lift["name"] for lift in saved["competition_lifts"]] == [
        "High-bar squat", "Bench press", "Sumo deadlift"]
    weigh = saved["current_weight"]
    assert weigh["date"] == earlier.isoformat() and weigh["time"] is None
    assert weigh["original"] == {"value": "92.50", "unit": "kg"}
    assert weigh["display"] == {"value": "203.9", "unit": "lb"}
    assert saved["import_weight_unit"] == "lb"
    assert profile(beta, "beta")["current_weight"] is None
    profile(beta, "alpha", "/settings", {}, 422)  # Input validation does not echo private values.

    other_setup = {key: value for key, value in setup.items() if key not in ("squat", "deadlift", "weigh_date")}
    profile(beta, "beta", "/setup", dict(other_setup, gender="Another response"))
    other = profile(beta, "beta")
    assert other["current_weight"]["date"] == other["signup_date"]
    assert [lift["name"] for lift in other["competition_lifts"]] == ["Bench press"]
    assert other["squat"] is None and other["deadlift"] is None

    for height, readings, expected in (
        ("100", ("51", "23.2", "98"), ("average",) * 3),
        ("100", ("54", "24.2", "103"), ("average",) * 3),
        ("100", ("50.99", "23.19", "97.99"), ("short",) * 3),
        ("100", ("54.01", "24.21", "103.01"), ("long",) * 3),
    ):
        answers = {key: {"measurement": {"value": value, "unit": "cm"}} for key, value in
                   zip(("torso", "femur", "wingspan"), readings)}
        preview = profile(alpha, "alpha", "/preview",
                          dict(height=dict(value=height, unit="cm"), proportions=answers))
        assert tuple(preview[key]["category"] for key in answers) == expected
    mixed = profile(alpha, "alpha", "/preview",
                    dict(height=dict(value="4", feet=5, unit="in"),
                         proportions={"torso": {"measurement": {"value": "82.9056", "unit": "cm"}}}))
    assert mixed["torso"]["category"] == "average"  # Exactly 51% across different units.

    edit = {key: value for key, value in setup.items() if key not in ("initial_weight", "weigh_date")}
    edit.update(revision=saved["revision"], import_weight_unit="kg",
                proportions={"femur": {"measurement": {"value": "45", "unit": "cm"}},
                             "wingspan": {"self_reported": "short"}},
                thresholds={"femur": {"lower": "22", "upper": "25"}},
                background=dict(lifting_years="3.5", weight_class=dict(value="83", unit="kg"),
                                sports=[dict(name="Synthetic sport", years="4"), dict(name="Another sport", years="2")],
                                lifetime_natural=False, on_cycle=True, current_drugs="Synthetic current",
                                drug_history="Synthetic past", notes="Synthetic alpha"))
    profile(beta, "alpha", "/settings", edit, 409)
    for lower, upper in (("25", "25"), ("0", "25"), ("23", "Infinity"), ("26", "25")):
        broken = deepcopy(edit)
        broken["thresholds"]["femur"] = {"lower": lower, "upper": upper}
        profile(alpha, "alpha", "/settings", broken, 422)
    current = profile(alpha, "alpha", "/settings", edit)
    assert current["classifications"]["femur"] == dict(category="average", ratio="25.00",
                                                        method="measured", rule="custom")
    assert current["background"]["current_drugs"] == "Synthetic current"
    assert current["background"]["sports"] == edit["background"]["sports"]
    assert current["background"]["weight_class"] == edit["background"]["weight_class"]
    profile(alpha, "alpha", "/settings", edit, 409)
    for units, expected in [("metric", "92.5"), ("imperial", "203.9")] * 2:
        edit.update(revision=current["revision"], display_units=units)
        current = profile(alpha, "alpha", "/settings", edit)
        assert current["current_weight"]["display"]["value"] == expected
        assert current["current_weight"]["id"] == weigh["id"]
        assert current["current_weight"]["original"] == weigh["original"]
        assert current["import_weight_unit"] == "kg"
        assert current["classifications"]["femur"]["category"] == "average"
    edit.update(revision=current["revision"], thresholds={})
    edit["background"]["on_cycle"] = False
    current = profile(alpha, "alpha", "/settings", edit)
    assert current["classifications"]["femur"]["category"] == "long"
    assert current["background"]["current_drugs"] is None
    assert current["background"]["drug_history"] == "Synthetic past"
    edit["height"]["value"] = "190"
    edit.update(revision=current["revision"])
    current = profile(alpha, "alpha", "/settings", edit)
    assert current["classifications"]["femur"]["category"] == "average"
    assert current["classifications"]["wingspan"] == dict(category="short", method="self_reported")
    assert current["competition_lifts"] == saved["competition_lifts"]
    assert profile(beta, "beta") == other

    pending_edit = dict(revision=other["revision"], birth_date=other["birth_date"], gender=other["gender"],
                        height=other["height"], display_units=other["display_units"],
                        squat="low_bar", deadlift="conventional")
    selected = profile(beta, "beta", "/settings", pending_edit)
    assert [lift["name"] for lift in selected["competition_lifts"]] == [
        "Low-bar squat", "Bench press", "Conventional deadlift"]
    assert selected["competition_lifts"][1] == other["competition_lifts"][0]
    assert sql("SELECT count(*) FROM weigh_ins WHERE revision <> 1") == "0"
    # The birthday is tomorrow, then today.
    for day, age in (("current_date + 1", 29), ("current_date", 30)):
        sql(f"""UPDATE profiles SET birth_date=({day} - interval '30 years')::date
                WHERE user_id=(SELECT user_id FROM credentials WHERE username='alpha')""")
        assert profile(alpha, "alpha")["age"] == age
    sql(f"""UPDATE profiles SET birth_date='{birthday}'
            WHERE user_id=(SELECT user_id FROM credentials WHERE username='alpha')""")
    print("Profile setup, concurrent retry, rollback, units, thresholds and owner isolation passed")
