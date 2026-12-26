"""Synthetic manual A10 scenarios and body entry persistence over HTTPS."""
from datetime import date, timedelta
from decimal import Decimal
import secrets
from uuid import uuid4


def verify_body_entry(request, host, sql, other):
    name = "body-alpha"
    cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                     code=host("scripts/account", "invite")))
    setup = dict(birth_date="1998-01-10", gender="Synthetic", height=dict(value="180", unit="cm"),
                 display_units="imperial")
    request("profile/setup", dict(setup, initial_weight=dict(value="90", unit="kg")), cookie, account=name)

    def api(path, body=None, status=200, *, session=cookie, account=name):
        return request("body-entry/" + path, body, session, status=status, account=account)

    def profile():
        return request("profile", cookie=cookie, account=name)

    def confirm(draft, plan, *, status=200, submission=None, **decisions):
        return api("save", dict(draft=draft, token=plan["token"],
                                submission_id=submission or str(uuid4()), **decisions), status)

    owner = f"(SELECT user_id FROM credentials WHERE username='{name}')"
    today = api("form")["today"]
    assert today == host("date", "+%F")
    tomorrow = (date.fromisoformat(today) + timedelta(days=1)).isoformat()
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    before = profile()["current_weight"]
    api("form", status=401, session="")
    api("form", status=409, session=other)

    def weigh(value, when=None, unit="lb", day=tomorrow):
        return dict(kind="bodyweight", logged_on=day, recorded_at=when, weight=dict(value=value, unit=unit))

    # Dates precede clock times. Insertion order has no effect on known times.
    evening = weigh("91.20", "20:00", "kg")
    evening_id = confirm(evening, api("preview", evening))["ids"][0]
    morning = weigh("190.5", "07:30")
    plan = api("preview", morning)
    assert not plan["requires_order"]
    confirm(morning, plan)
    assert profile()["current_weight"]["id"] == evening_id != before["id"]

    # A tied latest time requires a choice. The earlier timed reading is excluded.
    tied = weigh("201.125", "20:00")
    plan = api("preview", tied)
    assert plan["requires_order"] and {row["id"] for row in plan["candidates"]} == {"new", evening_id}
    confirm(tied, plan, status=422)
    confirm(tied, plan, status=422, latest=before["id"])
    confirm(tied, plan, latest=evening_id)
    assert profile()["current_weight"]["id"] == evening_id
    earlier = weigh("192", "06:00")
    plan = api("preview", earlier)
    assert not plan["requires_order"]
    confirm(earlier, plan)
    assert profile()["current_weight"]["id"] == evening_id

    untimed = weigh("91.3750", unit="kg") | {"notes": "Synthetic before breakfast"}
    plan = api("preview", untimed)
    assert plan["requires_order"] and len(plan["candidates"]) == 3
    submission = str(uuid4())
    result = confirm(untimed, plan, submission=submission, latest="new")
    assert result == confirm(untimed, plan, submission=submission, latest="new")
    assert result["ids"] == [result["current_weight_id"]]
    latest = profile()["current_weight"]
    assert latest["id"] == result["current_weight_id"]
    past = weigh("195", "23:59", day=yesterday)
    confirm(past, api("preview", past))
    assert profile()["current_weight"] == latest

    nutrition = dict(kind="nutrition", logged_on=today, protein_g="150", carbohydrate_g="250", fat_g="60")
    plan = api("preview", nutrition)
    assert plan["incoming"]["estimated_kcal"] == "2140"
    assert not plan["requires_replacement"]
    original_id = confirm(nutrition, plan)["ids"][0]
    assert sql(f"SELECT estimated_kcal FROM nutrition WHERE user_id={owner}") == "2140"

    supplied = dict(nutrition, supplied_kcal="2200", notes="Synthetic nutrition note")
    replacement = api("preview", supplied)
    assert replacement["requires_replacement"] and replacement["existing"]["estimated_kcal"] == "2140"
    assert replacement["incoming"]["supplied_kcal"] == "2200" and replacement["incoming"]["estimated_kcal"] is None
    confirm(supplied, replacement, status=422)
    assert sql(f"SELECT estimated_kcal FROM nutrition WHERE user_id={owner}") == "2140"
    assert confirm(supplied, replacement, replace=True)["ids"] == [original_id]
    confirm(supplied, replacement, replace=True, status=409)
    repeat = api("preview", supplied)
    assert not repeat["requires_replacement"]
    assert not api("preview", dict(supplied, protein_g="150.0"))["requires_replacement"]
    # A mistyped year is refused with the likely date instead of being saved.
    refused = api("preview", dict(supplied, logged_on="0202" + yesterday[4:]), 422)
    assert refused["detail"]["field"] == "logged_on" and yesterday in refused["detail"]["message"], refused
    unsaved = dict(supplied, notes="Synthetic\x00note")
    confirm(unsaved, api("preview", unsaved), status=422, replace=True)
    confirm(supplied, repeat)
    assert sql(f"SELECT count(*) || ':' || sum(supplied_kcal) FROM nutrition WHERE user_id={owner}") == "1:2200"
    assert sql(f"SELECT previous->>'estimated_kcal' FROM nutrition_revisions WHERE user_id={owner}") == "2140"

    # Blank fat needs calories. Explicit zero completes the macro estimate.
    assert api("preview", dict(nutrition, logged_on=yesterday, fat_g=None), 422)
    zero = dict(nutrition, logged_on=yesterday, fat_g="0")
    plan = api("preview", zero)
    assert plan["incoming"]["estimated_kcal"] == "1600"
    confirm(zero, plan)
    calories_only = dict(kind="nutrition", logged_on=tomorrow, supplied_kcal="0")
    confirm(calories_only, api("preview", calories_only))
    assert sql(f"""SELECT supplied_kcal || ':' || (fat_g IS NULL) || ':' || (estimated_kcal IS NULL)
                FROM nutrition WHERE user_id={owner} AND logged_on='{tomorrow}'""") == "0:true:true"
    foreign_plan = api("preview", supplied, session=other, account="beta")
    assert foreign_plan["existing"] is None

    shared = dict(kind="measurements", logged_on=today, site="Upper arms",
                  readings=[dict(value="14.125", unit="in", side="both", flexed=True)])
    assert len(confirm(shared, api("preview", shared))["ids"]) == 1
    independent = dict(shared, readings=[
        dict(value="34.500", unit="cm", side="left", flexed=False),
        dict(value="13.25", unit="in", side="right", approximate=True),
    ])
    plan = api("preview", independent)
    sql("ALTER TABLE circumferences ADD CONSTRAINT synthetic_side_failure CHECK (measurement <> 13.25)")
    confirm(independent, plan, status=503)
    assert sql(f"SELECT count(*) FROM circumferences WHERE user_id={owner}") == "1"
    sql("ALTER TABLE circumferences DROP CONSTRAINT synthetic_side_failure")
    assert len(set(confirm(independent, plan)["ids"])) == 2
    custom = dict(shared, site="Legs", notes="Synthetic ambiguous tape placement",
                  readings=[dict(value="22.125", unit="in", approximate=True)])
    confirm(custom, api("preview", custom))
    assert {"name": "Legs", "bilateral": True} in api("form")["sites"]
    assert api("preview", dict(custom, site="legs"))["site"] == "Legs"
    assert not any(row["name"] == "Legs" for row in api("form", session=other, account="beta")["sites"])

    measurement_sql = f"""
        SELECT side,measurement,unit,flexed,approximate,measurement_in FROM circumferences
        WHERE user_id={owner} AND site='Upper arms' ORDER BY side
    """
    inputs = sql(measurement_sql)
    assert [row.split("|")[:5] for row in inputs.splitlines()] == [
        ["both", "14.125", "in", "t", "f"], ["left", "34.500", "cm", "f", "f"],
        ["right", "13.25", "in", "", "t"],
    ]
    assert abs(Decimal(inputs.splitlines()[1].split("|")[-1]) * Decimal("2.54") - Decimal("34.500")) < Decimal("1e-20")
    for units, unit, value in [("metric", "kg", "91.4"), ("imperial", "lb", "201.4")] * 2:
        data = dict(setup, display_units=units, revision=profile()["revision"])
        shown = request("profile/settings", data, cookie, account=name)["current_weight"]
        assert shown["display"] == {"unit": unit, "value": value}
        assert shown["original"] == {"unit": "kg", "value": "91.3750"}
        assert shown["id"] == latest["id"] and sql(measurement_sql) == inputs
    print("Manual A10 nutrition, weigh-in order, circumference, units, atomic save and isolation passed")
    return cookie, latest["id"]
