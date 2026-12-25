"""Phase 06 acceptance checks against independent synthetic accounts over HTTPS."""
from collections import Counter
from datetime import date, timedelta
import secrets
from uuid import uuid4


def verify_exercises(request, host, sql, a, b):
    def library(cookie, username, path="", body=None, status=200):
        return request("exercises" + path, body, cookie, status=status, account=username)

    def alpha(path="", body=None, status=200):
        return library(a, "alpha", path, body, status)

    def profile(cookie, username, path="", body=None):
        return request("profile" + path, body, cookie, account=username)

    def check_initial(cookie, username, squat, deadlift):
        data = library(cookie, username, "?on=2005-01-01")
        starters = {item["starter_key"]: item for item in data["exercises"]}
        expected = {"bench", squat, deadlift} - {None}
        assert len(starters) == 36
        assert {item["starter_key"] for item in data["preferences"]} == expected
        assert {key for key, item in starters.items() if item["type"] == "competition"} == expected
        groups = Counter()
        for item in starters.values():
            detail = library(cookie, username, f"/{item['id']}?on=2005-01-01")
            groups.update(detail["muscles"]["primary"])
        assert len(groups) == 18 and set(groups.values()) == {2}
        return starters

    alpha_items = check_initial(a, "alpha", "high_bar", "sumo")
    beta_items = check_initial(b, "beta", "low_bar", "conventional")
    for name, squat, deadlift in [("low-conventional", "low_bar", "conventional"), ("low-sumo", "low_bar", "sumo"), ("high-conventional", "high_bar", "conventional"),
                                 ("pending", None, None)]:
        cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                          code=host("scripts/account", "invite")))
        setup = dict(birth_date="1997-02-10", gender="Synthetic", height=dict(value="180", unit="cm"),
                     display_units="metric", initial_weight=dict(value="90", unit="kg"),
                     squat=squat, deadlift=deadlift)
        profile(cookie, name, "/setup", setup)
        check_initial(cookie, name, squat, deadlift)
        if name == "pending":
            assert library(cookie, name, "/match?name=DEADLIFTS&on=2005-01-01")["requires_review"]
            assert library(cookie, name, "/match?name=DEADLIFTS&on=2005-01-01")["preference"] is None
            saved = profile(cookie, name)
            settings = {k: v for k, v in setup.items() if k != "initial_weight"}
            settings.update(revision=saved["revision"], squat="high_bar", deadlift="sumo")
            profile(cookie, name, "/settings", settings)
            check_initial(cookie, name, "high_bar", "sumo")

    def key(starter):
        return alpha_items[starter]["id"]

    def detail(id_, day=None):
        return alpha(f"/{id_}" + (f"?on={day}" if day else ""))

    def setting(id_, **body):
        preview = alpha(f"/{id_}/settings/preview", body)
        alpha(f"/{id_}/settings", dict(body, revision=preview["revision"]))
        return preview

    alpha(status=200)
    library("", "alpha", status=401)
    library(b, "alpha", status=409)
    library(b, "beta", "/" + key("bench"), status=404)
    alpha(f"/{key('leg_curl')}/settings/preview",
          dict(mode="all", setting="link", target_id=beta_items["bench"]["id"], linked=True), 404)

    assert alpha("/match?name=LOW%20BAR%20SQUATS&on=2005-01-01") == {
        "matches": [key("low_bar")], "requires_review": False}
    rename = dict(revision=alpha_items["high_bar"]["revision"], name="Renamed high bar", resistance="weight",
                  aliases=["High bar squats"])
    alpha(f"/{key('high_bar')}/identity", rename, 422)
    alpha(f"/{key('high_bar')}/identity", dict(rename, confirm_aliases=True))
    result = alpha("?q=HIGH%20BAR%20SQUATS")["exercises"]
    assert [(item["id"], item["name"]) for item in result] == [(key("high_bar"), "Renamed high bar")]
    alpha(f"/{key('high_bar')}/identity", dict(rename, confirm_aliases=True), 409)
    alpha("", dict(name="Duplicate alias", aliases=["high  bar squats"], confirm_aliases=True), 409)

    first = dict(name="Synthetic T-bar row", manufacturer="Synthetic", machine="T-bar", grip="High",
                 distinguishing_label="North station", execution="bilateral", resistance="weight",
                 import_weight_unit="kg", aliases=["HIGH ROW"], confirm_aliases=True)
    alpha("", first, 422)
    high = alpha("", dict(first, confirm_unit=True))["id"]
    angled = alpha("", dict(name=first["name"], manufacturer=first["manufacturer"],
                            machine=first["machine"], grip="45-degree", resistance="setting"))["id"]
    neutral = alpha("", dict(name="Neutral-grip pull-up", grip="Neutral", bodyweight=True, resistance="weight"))["id"]
    fixed_input = dict(name="Finger extensions", resistance="fixed", creation_key=str(uuid4()))
    fixed = alpha("", fixed_input)["id"]
    assert alpha("", dict(fixed_input, name="Retry cannot replace the name"))["id"] == fixed
    assert [item["id"] for item in alpha("?q=Finger%20extensions")["exercises"]] == [fixed]
    band = alpha("", dict(name="Band pull-apart", resistance="band"))["id"]
    assert detail(high)["import_weight_unit"] == "kg" and detail(high)["grip"] == "High"
    assert detail(angled)["import_weight_unit"] is None and detail(angled)["grip"] == "45-degree"
    assert detail(neutral)["load_meaning"] == "added" and detail(key("pullup"))["load_meaning"] == "added"
    assert detail(high)["type"] is None and detail(high)["muscles"] == {"primary": [], "secondary": []}
    assert [detail(id_)["resistance"] for id_ in (fixed, band)] == ["fixed", "band"]
    assert alpha("/match?name=Synthetic%20T-bar%20row&on=2005-01-01")["requires_review"]
    assert alpha("/match?name=HIGH%20ROW&on=2005-01-01") == {"matches": [high], "requires_review": False}

    sumo, conventional, accessory, bench = (key(name) for name in ("sumo", "conventional", "leg_curl", "bench"))
    alpha(f"/{sumo}/identity", dict(name="Sumo deadlift", revision=detail(sumo)["revision"],
                                   aliases=["DEADLIFTS"], confirm_aliases=True, resistance="weight"))
    setting(accessory, mode="all", setting="link", target_id=sumo, linked=True)
    setting(accessory, mode="all", setting="link", target_id=bench, linked=True)
    setting(conventional, mode="all", setting="link", target_id=sumo, linked=True)
    setting(key("overhead_press"), mode="all", setting="type", role="competition")

    today = date.fromisoformat(alpha()["today"])
    early, boundary, later = (str(today - timedelta(days=days)) for days in (90, 60, 30))
    setting(high, mode="dated", effective_on=later, setting="muscles",
            muscles={"primary": ["Lats"], "secondary": ["Upper back"]})
    setting(high, mode="dated", effective_on=boundary, setting="muscles",
            muscles={"primary": ["Upper back"], "secondary": ["Lats"]})
    assert detail(high, early)["muscles"]["primary"] == []
    assert detail(high, boundary)["muscles"]["primary"] == ["Upper back"]
    assert detail(high, later)["muscles"]["primary"] == ["Lats"]
    alpha(f"/{high}/settings/preview", dict(mode="all", setting="muscles",
                                           muscles={"primary": ["Lats"], "secondary": ["Lats"]}), 422)
    setting(high, mode="all", setting="type", role="accessory")
    assert detail(high, later)["muscles"]["primary"] == ["Lats"]
    setting(key("pullup"), mode="all", setting="type", role="strength")

    body = dict(mode="dated", effective_on=boundary, slot="deadlift", exercise_id=conventional)
    plan = alpha("/competition/preview", body)
    assert plan["outgoing"] == "Sumo deadlift" and plan["incoming"] == "Conventional deadlift"
    assert plan["alias_conflicts"] == ["DEADLIFTS"] and len(plan["links"]) == 2
    alpha("/competition/confirm", dict(body, revision=plan["revision"]), 422)
    setting(fixed, mode="all", setting="type", role="health")
    alpha("/competition/confirm", dict(body, revision=plan["revision"]), 409)
    plan = alpha("/competition/preview", body)
    decisions = [dict(exercise_id=item["exercise_id"], target_id=item["target_id"],
                      action="redirect" if item["exercise_id"] == accessory else "end",
                      redirect_to=conventional if item["exercise_id"] == accessory else None)
                 for item in plan["links"]]
    alpha("/competition/confirm", dict(body, revision=plan["revision"], links=decisions))

    assert detail(sumo, early)["type"] == "competition" and detail(conventional, early)["type"] == "variation"
    assert detail(sumo, boundary)["type"] == "variation" and detail(conventional, boundary)["type"] == "competition"
    assert {item["id"] for item in detail(accessory, early)["links"]} == {bench, sumo}
    assert {item["id"] for item in detail(accessory, boundary)["links"]} == {bench, conventional}
    assert {item["id"] for item in detail(conventional, early)["links"]} == {sumo}
    assert detail(conventional, boundary)["links"] == []
    assert detail(key("overhead_press"), boundary)["type"] == "competition"
    assert profile(a, "alpha")["deadlift"] == "conventional"
    assert alpha(f"/match?name=DEADLIFTS&on={early}")["preference"]["id"] == sumo
    conflict = alpha(f"/match?name=DEADLIFTS&on={boundary}")
    assert conflict["alias"] == sumo and conflict["alias_conflict"] and conflict["requires_review"]
    assert conflict["preference"]["id"] == conventional

    # Insert a backfill after the preference switch. Exercise IDs and recorded
    # details remain unchanged while settings are resolved on the recorded date.
    owner = sql("SELECT user_id FROM credentials WHERE username='alpha'")
    workout = sql(f"SELECT id FROM workouts WHERE user_id='{owner}'")
    sql(f"""UPDATE workouts SET logged_on='{early}' WHERE id='{workout}';
            INSERT INTO activities(user_id,workout_id,exercise_id,position,notes) VALUES
            ('{owner}','{workout}','{conventional}',1,'Synthetic earlier note'),
            ('{owner}','{workout}','{key('pullup')}',2,'Synthetic same-grip work'),
            ('{owner}','{workout}','{neutral}',3,'Synthetic neutral grip work')""")
    activity = sql(f"SELECT id FROM activities WHERE exercise_id='{key('pullup')}'")
    sql(f"""INSERT INTO activity_sets(user_id,workout_id,activity_id,position,full_reps,resistance,load,load_unit,load_meaning)
        VALUES ('{owner}','{workout}','{activity}',1,5,'weight',0,'lb','added'),
               ('{owner}','{workout}','{activity}',2,5,'weight',45,'lb','added')""")
    assert detail(conventional, early)["type"] == "variation"

    correction = dict(mode="all", slot="deadlift", exercise_id=conventional)
    plan = alpha("/competition/preview", correction)
    assert [row["on"] for row in plan["replaces"]] == ["-infinity", boundary]
    assert any(early in row["workout_dates"] for row in plan["changes"])
    decisions = [dict(exercise_id=item["exercise_id"], target_id=item["target_id"], action="keep")
                 for item in plan["links"]]
    alpha("/competition/confirm", dict(correction, revision=plan["revision"], links=decisions))
    assert detail(conventional, early)["type"] == detail(conventional, boundary)["type"] == "competition"
    assert sql(f"SELECT notes FROM activities WHERE exercise_id='{conventional}'") == "Synthetic earlier note"
    assert sql(f"SELECT string_agg(load::text, ',' ORDER BY position) FROM activity_sets WHERE activity_id='{activity}'") == "0,45"
    assert library(b, "beta", "?q=HIGH%20ROW")["exercises"] == []
    assert len(library(b, "beta")["exercises"]) == 36
    print("Exercise starters, signup combinations, identity, dated edits, link decisions and backfill passed")
