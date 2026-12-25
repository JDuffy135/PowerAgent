"""Phase 07 acceptance checks through the disposable HTTPS stack."""
from datetime import date, timedelta
import secrets
from uuid import uuid4


def verify_periods(request, host, sql):
    def setup(name):
        cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                          code=host("scripts/account", "invite")))
        request("profile/setup", dict(birth_date="1997-02-10", gender="Synthetic",
                                      height=dict(value="180", unit="cm"), display_units="metric",
                                      initial_weight=dict(value="90", unit="kg")), cookie, account=name)
        return cookie

    name = "periods-alpha"
    cookie = setup(name)
    foreign = setup("periods-beta")

    def api(path="", body=None, status=200):
        return request("periods" + path, body, cookie, status=status, account=name)

    def commit(path, draft, plan, status=200, submission=None):
        return api(path + "/save", dict(draft=draft, token=plan["token"],
                                       submission_id=submission or str(uuid4())), status)

    def save(path, draft):
        return commit(path, draft, api(path + "/preview", draft))

    def saved_workout(key):
        return api(f"/workouts/{key}")

    today = date.fromisoformat(api()["today"])

    def day(offset=0):
        return (today + timedelta(days=offset)).isoformat()

    draft = dict(name="Strength", starts_on=day(-20), goal="Practice", notes="Synthetic context")
    api("/blocks/preview", dict(draft, starts_on=day(1)), 422)
    api("/blocks/preview", dict(draft, ends_on=day(-21)), 422)
    first_plan = api("/blocks/preview", draft)
    assert first_plan["ready"] and first_plan["overlaps"] == [] and api()["blocks"] == []
    submission = str(uuid4())
    first = commit("/blocks", draft, first_plan, submission=submission)
    assert commit("/blocks", dict(draft, name="Retry"), first_plan, submission=submission) == first
    block_id = first["id"]
    closing_draft = dict(name="Strength", starts_on=day(-11), ends_on=day(-5))
    preview = api("/blocks/preview", closing_draft)
    assert [(row["id"], row["starts_on"], row["ends_on"]) for row in preview["overlaps"]] == [
        (block_id, day(-11), day(-5))]
    second = commit("/blocks", closing_draft, preview)
    other_id = second["id"]
    today_block = save("/blocks", dict(name="Ends today", starts_on=day(), ends_on=day()))
    assert {row["id"]: row["status"] for row in api()["blocks"]} == {
        block_id: "ongoing", other_id: "completed", today_block["id"]: "ongoing",
    }
    assert api(f"/suggest?on={day(-18)}")["block_id"] == block_id
    assert api(f"/suggest?on={day(-18)}&explicitly_unassigned=true")["block_id"] is None
    assert api(f"/suggest?on={day(-18)}&approximate=true")["requires_choice"]
    assert api(f"/suggest?on={day(-9)}")["requires_choice"]
    assert api(f"/suggest?on={day(-23)}")["block_id"] is None

    request(f"periods/blocks/{block_id}/coverage", cookie=foreign, status=404, account="periods-beta")
    request("periods", cookie=foreign, status=409, account=name)
    assert request("periods", cookie=foreign, account="periods-beta")["blocks"] == []

    owner = sql("SELECT user_id FROM credentials WHERE username='periods-alpha'")
    exercise = sql(f"SELECT id FROM exercises WHERE user_id='{owner}' AND starter_key='bench'")

    def fixture(offset, description, assigned=None, week=None, days=()):
        membership = f"'{assigned}'" if assigned else "NULL"
        key = sql(f"""INSERT INTO workouts(user_id,logged_on,description,notes,block_id,week)
          VALUES ('{owner}','{day(offset)}','{description}','Synthetic retained note',{membership},{week or 'NULL'})
          RETURNING id""")
        activity = sql(f"""INSERT INTO activities(user_id,workout_id,exercise_id,position)
          VALUES ('{owner}','{key}','{exercise}',1) RETURNING id""")
        sql(f"""INSERT INTO activity_sets(user_id,workout_id,activity_id,position,full_reps,resistance,load,load_unit,load_meaning)
          VALUES ('{owner}','{key}','{activity}',1,5,'weight',135,'lb','total')""")
        for num in days:
            sql(f"INSERT INTO program_days VALUES ('{owner}','{key}',{week},{num})")
        return key

    continued_1 = fixture(-18, "w3d1", block_id, 3, (1,))
    continued_2 = fixture(-17, "w3d1 CONTINUED", block_id, 3, (1,))
    merged = fixture(-15, "w3d4-5", block_id, 3, (4, 5))
    maxout = fixture(-14, "MAX OUT DAY", block_id)
    cardio = fixture(-18, "CARDIO")
    unprogrammed = fixture(-18, "unprogrammed cardio")
    independent = fixture(-13, "Independent session")
    block_path = f"/blocks/{block_id}/coverage"
    program = api(f"/workouts?block_id={block_id}&week=3&day=4&day=5")
    assert [row["id"] for row in program] == [merged] and program[0]["days"] == [4, 5]
    assert [row["id"] for row in api(f"/workouts?block_id={block_id}&week=3&day=1")] == [continued_1, continued_2]
    before = api(block_path + "?scope=assigned")
    assert before["counts"]["workouts"]["count"] == 4
    assert before["training_dates"] == 4 and before["program_days"] == 3
    assert saved_workout(maxout)["days"] == [] and saved_workout(maxout)["week"] is None

    def workout_draft(key, **fields):
        saved = saved_workout(key)
        return dict(revision=saved["revision"], logged_on=saved["logged_on"], action="keep") | fields

    def update_workout(key, **fields):
        return save(f"/workouts/{key}", workout_draft(key, **fields))

    assigned = update_workout(cardio, action="assign", block_id=block_id, program={})
    assert assigned["block_id"] == block_id and assigned["week"] is None and assigned["days"] == []
    assert update_workout(unprogrammed, action="unassign")["explicitly_unassigned"]
    assert saved_workout(unprogrammed)["description"] == "unprogrammed cardio"
    assert saved_workout(independent)["block_id"] is None and not saved_workout(independent)["explicitly_unassigned"]

    later = fixture(-3, "Late session")
    update_workout(later, action="assign", block_id=block_id, program=dict(week=4, days=[3]))
    extended_coverage = api(block_path + "?scope=assigned")
    assert extended_coverage["period"]["last_workout"] == day(-3)
    assert extended_coverage["period"]["ends_on"] is None and extended_coverage["training_dates"] == 5
    assert extended_coverage["program_days"] == 4

    earlier = fixture(-22, "Earlier work")
    assignment = workout_draft(earlier, action="assign", block_id=block_id, program={})
    plan = api(f"/workouts/{earlier}/preview", assignment)
    assert plan["boundary_edits"][0]["after"]["starts_on"] == day(-22)
    assert plan["boundary_edits"][0]["after"]["ends_on"] is None
    assert saved_workout(earlier)["block_id"] is None and api(block_path)["period"]["starts_on"] == day(-20)
    commit(f"/workouts/{earlier}", assignment, plan)
    assert saved_workout(earlier)["block_id"] == block_id
    assert saved_workout(unprogrammed)["explicitly_unassigned"]
    assert saved_workout(independent)["block_id"] is None

    # A different block covering an already-used date does not move history.
    assert saved_workout(later)["block_id"] == block_id
    prior = api(block_path)["period"]
    close = dict(id=block_id, revision=prior["revision"], name=prior["name"], starts_on=prior["starts_on"],
                 ends_on=day(-15), goal=prior["goal"], notes=prior["notes"])
    plan = api("/blocks/preview", close)
    assert not plan["ready"] and {row["id"] for row in plan["displaced"]} == {maxout, later}
    commit("/blocks", close, plan, 409)
    assert saved_workout(maxout)["block_id"] == block_id and api(block_path)["period"]["ends_on"] is None
    close["decisions"] = [dict(workout_id=maxout, block_id=other_id, week=1),
                          dict(workout_id=later)]
    plan = api("/blocks/preview", close)
    assert plan["ready"]
    assert plan["boundary_edits"][0]["after"]["starts_on"] == day(-14)
    sql(f"""ALTER TABLE workouts ADD CONSTRAINT synthetic_period_failure
          CHECK (id <> '{later}' OR NOT explicitly_unassigned)""")
    commit("/blocks", close, plan, 503)
    assert api(block_path)["period"]["ends_on"] is None
    assert api(f"/blocks/{other_id}/coverage")["period"]["starts_on"] == day(-11)
    assert saved_workout(maxout)["block_id"] == block_id
    sql("ALTER TABLE workouts DROP CONSTRAINT synthetic_period_failure")
    commit("/blocks", close, plan)
    assert saved_workout(maxout)["block_id"] == other_id and saved_workout(maxout)["week"] == 1
    detached = saved_workout(later)
    assert detached["explicitly_unassigned"] and detached["week"] is None and detached["days"] == []
    assert sql(f"SELECT notes FROM workouts WHERE id='{later}'") == "Synthetic retained note"
    assert sql(f"SELECT count(*) FROM activity_sets WHERE workout_id='{later}' AND load=135") == "1"

    move = workout_draft(continued_2, logged_on=day(-13))
    route = f"/workouts/{continued_2}"
    plan = api(route + "/preview", move)
    assert plan["requires_date_review"] and [row["id"] for row in plan["shared_date"]] == [independent]
    commit(route, move, plan, 409)
    move["shared_date_review"] = [{key: plan["shared_date"][0][key] for key in ("id", "revision")}]
    plan = api(route + "/preview", move)
    assert plan["ready"] and plan["after"]["block_id"] == block_id
    assert plan["boundary_edits"][0]["after"]["ends_on"] == day(-13)
    assert plan["boundary_edits"][0]["overlaps"][0]["id"] == other_id
    assert saved_workout(continued_2)["logged_on"] == day(-17)
    commit(route, move, plan)
    assert saved_workout(continued_2)["logged_on"] == day(-13)
    assert saved_workout(continued_2)["description"] == "w3d1 CONTINUED"
    assert len([row for row in api("/workouts") if row["logged_on"] == day(-13)]) == 2
    api(f"/workouts/{unprogrammed}/preview",
        workout_draft(unprogrammed, logged_on=day(-16), action="assign", block_id=block_id, program={}), 422)
    ex = update_workout(unprogrammed, logged_on=day(-16))
    assert ex["explicitly_unassigned"] and ex["block_id"] is None

    # A new overlap after preview invalidates an earlier boundary confirmation.
    currently = api(block_path)["period"]
    edit = dict(id=block_id, revision=currently["revision"], name=currently["name"],
                starts_on=currently["starts_on"], ends_on=None)
    stale = api("/blocks/preview", edit)
    save("/blocks", dict(name="New overlap", starts_on=day(-2)))
    commit("/blocks", edit, stale, 409)
    assert api(block_path)["period"]["ends_on"] == day(-13)

    closed = save("/phases", dict(name="Closed comparison", starts_on=day(-18), ends_on=day(-15)))
    ongoing = save("/phases", dict(name="Open comparison", starts_on=day(-16)))
    sql(f"""INSERT INTO weigh_ins(user_id,logged_on,weight,unit) VALUES ('{owner}','{day(-15)}',91,'kg');
          INSERT INTO nutrition(user_id,logged_on,supplied_kcal) VALUES ('{owner}','{day(-15)}',2000);
          INSERT INTO circumferences(user_id,logged_on,measurement,unit,site)
          VALUES ('{owner}','{day(-15)}',35,'cm','arm')""")
    left = api(f"/phases/{closed['id']}/coverage")
    right = api(f"/phases/{ongoing['id']}/coverage")
    assert [view["elapsed_through"] for view in (left, right)] == [day(-15), day()]
    assert right["period"]["ends_on"] is None
    for result in (left, right):
        assert merged in {row["id"] for row in result["records"]["workouts"]}
        for kind in ("bodyweight", "nutrition", "measurements"):
            assert day(-15) in {row["logged_on"] for row in result["records"][kind]}
    assert saved_workout(merged)["days"] == [4, 5] and saved_workout(merged)["block_id"] == block_id
    right_edit = dict(id=ongoing["id"], revision=ongoing["revision"], name=ongoing["name"],
                      starts_on=day(-15), ends_on=day(2))
    save("/phases", right_edit)
    assert api(f"/phases/{ongoing['id']}/coverage")["elapsed_through"] == day()
    assert saved_workout(merged)["block_id"] == block_id
    assigned = api(block_path + "?scope=assigned")
    calendar = api(block_path + "?scope=calendar")
    assert assigned["counts"]["workouts"]["count"] < calendar["counts"]["workouts"]["count"]
    print("Training ranges, membership review, program days, atomic saves and phase comparisons passed")
    return [cookie, closed["id"], merged]
