"""Synthetic A19–A20 record-level correction and deletion checks."""
from copy import deepcopy
from datetime import date, timedelta
import secrets
from uuid import uuid4


def verify_sources(request, host, sql, foreign):
    name = "source-alpha"
    credentials = dict(username=name, password=secrets.token_urlsafe())
    cookie = request("register", dict(credentials, code=host("scripts/account", "invite")))
    client_two = request("login", credentials)
    today = date.fromisoformat(request("profile", cookie=cookie, account=name)["today"])
    older = (today - timedelta(days=2)).isoformat()
    more_recent = (today - timedelta(days=1)).isoformat()
    request("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height={"value": "180", "unit": "cm"},
                                 display_units="imperial", initial_weight={"value": "190", "unit": "lb"},
                                 weigh_date=older, squat="high_bar", deadlift="conventional"), cookie, account=name)

    def use(path, body=None, status=200, session=cookie, account=name):
        return request(path, body, session, status=status, account=account)

    def entry(path, draft, **save):
        plan = use(path + "/preview", draft)
        assert plan["ready"]
        payload = dict(draft=draft, token=plan["token"], submission_id=str(uuid4()), **save)
        return use(path + "/save", payload), payload

    def preview(path, revision, action="edit", **fields):
        draft = dict(revision=revision, action=action, **fields)
        return draft, use(path + "/preview", draft)

    def confirm(path, draft, plan, status=200, session=cookie, submission=None):
        return use(path + "/save", dict(draft=draft, token=plan["token"], submission_id=submission or str(uuid4())),
                   status, session)

    def body(draft):
        review = use("body-entry/preview", draft)
        payload = dict(draft=draft, token=review["token"], submission_id=str(uuid4()))
        return use("body-entry/save", payload)["ids"][0], payload

    def weight():
        return use("profile")["current_weight"]["original"]

    key, original_submission = body(dict(kind="bodyweight", logged_on=more_recent, weight={"value": "2000", "unit": "lb"}))
    path = "sources/bodyweight/" + key
    opened = use(path)
    assert opened["values"]["weight"] == {"value": "2000", "unit": "lb"}
    assert use("sources?kind=bodyweight")["records"][0]["id"] == key
    assert use("sources?kind=bodyweight&first=" + today.isoformat())["records"] == []
    use(path, status=404, session=foreign, account="beta")
    # The rolling year starts the day after this date a year ago, as in Trends and Chat.
    edges = sql(f"""INSERT INTO nutrition(user_id,logged_on,supplied_kcal)
        SELECT user_id,(current_date - interval '12 months')::date + n,2000 FROM credentials, generate_series(0,1) n
        WHERE username='{name}' RETURNING logged_on""").split()
    assert [row["logged_on"] for row in use("sources?kind=nutrition&span=year")["records"]] == [max(edges)]
    sql(f"DELETE FROM nutrition WHERE user_id=(SELECT user_id FROM credentials WHERE username='{name}')")

    first, first_review = preview(path, opened["revision"], fields={"weight": {"value": "200", "unit": "lb"}})
    stale, stale_review = preview(path, opened["revision"], fields={"notes": "Synthetic concurrent note"})
    confirm(path, first, first_review)
    assert weight() == {"value": "200", "unit": "lb"}
    confirm(path, stale, stale_review, 409, client_two)
    assert use(path)["values"]["notes"] is None
    stale["revision"] = use(path)["revision"]
    confirm(path, stale, use(path + "/preview", stale), session=client_two)

    draft, plan = preview(path, use(path)["revision"], fields={"weight": {"value": "201", "unit": "lb"}})
    confirm(path, draft, plan)
    note, plan = preview(path, use(path)["revision"], fields={"notes": "Synthetic later note"})
    confirm(path, note, plan)
    current = use(path)
    prior = next(item for item in current["history"] if item["snapshot"]["weight"]["value"] == "200")
    restore, plan = preview(path, current["revision"], "restore", restore={"revision": prior["revision"], "field": "weight"})
    assert plan["before"]["weight"]["value"] == "201" and plan["after"]["weight"]["value"] == "200"
    revision = confirm(path, restore, plan)["revision"]
    restored = use(path)
    assert restored["revision"] == revision > current["revision"]
    assert restored["values"]["notes"] == "Synthetic later note"
    assert restored["original"]["weight"]["value"] == "2000"
    assert weight()["value"] == "200"

    deletion, plan = preview(path, revision, "delete")
    assert use(path)["revision"] == revision  # Closing a preview has no side effects.
    edit, review = preview(path, revision, fields={"notes": "Synthetic after deletion preview"})
    confirm(path, edit, review)
    confirm(path, deletion, plan, status=409)
    deletion, plan = preview(path, use(path)["revision"], "delete")
    assert confirm(path, deletion, plan) == {"deleted": True}
    use(path, status=404)
    use(path + "/preview", restore, status=404)
    use("body-entry/save", original_submission, status=404)
    assert weight()["value"] == "190"
    assert sql(f"SELECT count(*) FROM source_revisions WHERE weight_id='{key}'") == "0"
    assert sql("SELECT kind || ':' || octet_length(fingerprint) FROM deleted_source_markers") == "bodyweight:32"

    def ambiguous_weigh(value, latest=None):
        draft = dict(kind="bodyweight", logged_on=more_recent, weight={"value": value, "unit": "lb"})
        review = use("body-entry/preview", draft)
        assert bool(latest) == review["requires_order"]
        return use("body-entry/save", dict(draft=draft, token=review["token"],
                   submission_id=str(uuid4()), latest=latest))["ids"][0]

    first_read = ambiguous_weigh("195")
    ambiguous_weigh("196", "new")
    last_read = ambiguous_weigh("197", "new")
    last_path = "sources/bodyweight/" + last_read
    revision = use(last_path)["revision"]
    deletion, plan = preview(last_path, revision, "delete")
    assert not plan["ready"] and len(plan["ordering"][0]["candidates"]) == 2
    confirm(last_path, deletion, plan, status=409)
    deletion, plan = preview(last_path, revision, "delete", latest={more_recent: first_read})
    confirm(last_path, deletion, plan)
    assert weight()["value"] == "195"

    independent = dict(kind="measurements", logged_on=more_recent, site="Upper arms",
                       readings=[{"value": "14.125", "unit": "in", "side": "left"},
                                 {"value": "36.00", "unit": "cm", "side": "right", "flexed": True}])
    payload = dict(draft=independent, token=use("body-entry/preview", independent)["token"], submission_id=str(uuid4()))
    left, right = use("body-entry/save", payload)["ids"]
    path_measurement = "sources/measurements/" + left
    start = use(path_measurement)
    edit, plan = preview(path_measurement, start["revision"], fields={
        "flexed": False, "measurement": {"value": "35.25", "unit": "cm"},
    })
    confirm(path_measurement, edit, plan)
    restore, plan = preview(path_measurement, use(path_measurement)["revision"], "restore",
                            restore={"revision": start["revision"], "field": "measurement"})
    confirm(path_measurement, restore, plan)
    restored = use(path_measurement)["values"]
    assert restored["measurement"] == {"value": "14.125", "unit": "in"} and restored["flexed"] is False
    deletion, plan = preview(path_measurement, use(path_measurement)["revision"], "delete")
    confirm(path_measurement, deletion, plan)
    assert use("sources/measurements/" + right)["values"]["measurement"] == {"value": "36.00", "unit": "cm"}
    use("body-entry/save", payload, status=404)

    nutrition_key, _ = body(dict(kind="nutrition", logged_on=more_recent, protein_g="150", carbohydrate_g="250", fat_g="60"))
    body(dict(kind="nutrition", logged_on=older, supplied_kcal="2200"))
    path_nutrition = "sources/nutrition/" + nutrition_key
    assert use(path_nutrition)["estimated_kcal"] == "2140"
    # A mistyped year is refused with the likely date.
    refused = use(path_nutrition + "/preview", dict(revision=use(path_nutrition)["revision"], action="edit",
                                                    fields={"logged_on": "0202" + older[4:]}), 422)
    assert "The year 0202 looks mistyped. Did you mean " in refused["detail"]["message"], refused
    dest = dict(revision=use(path_nutrition)["revision"], action="edit", fields={"logged_on": older})
    use(path_nutrition + "/preview", dest, status=422)
    edit, plan = preview(path_nutrition, use(path_nutrition)["revision"], fields={"fat_g": "0"})
    confirm(path_nutrition, edit, plan)
    assert use(path_nutrition)["estimated_kcal"] == "1600"
    deletion, plan = preview(path_nutrition, use(path_nutrition)["revision"], "delete")
    confirm(path_nutrition, deletion, plan)
    use(path_nutrition, status=404)

    # Reorder a circuit and its rounds, edit one set, move a member out, add a replacement.
    options = use("workouts/form")
    lifts = [row["id"] for row in options["exercises"][:3]]
    members = [
        dict(kind="exercise", exercise_id=lift, sets=[
            {"load": {"value": "50.25", "unit": "kg"}, "reps": "8", "round_number": 1, "notes": f"Synthetic set {index}"},
            {"resistance": "fixed", "reps": "10", "round_number": 2},
        ]) for index, lift in enumerate(lifts)
    ]
    workout = dict(logged_on=older, description="Synthetic source workout", notes="Synthetic workout",
                   assignment="unassign", entries=[dict(kind="circuit", members=members)])
    created, create = entry("workouts", workout)
    wkey = created["id"]
    wpath = "sources/workouts/" + wkey
    # Share one excerpt with a distinct workout. Only exclusive evidence may be deleted.
    other, _ = entry("workouts", dict(workout, logged_on=more_recent))
    owner = f"(SELECT user_id FROM credentials WHERE username='{name}')"
    sql(f"""
        WITH upload AS (INSERT INTO uploads(user_id,record_type) VALUES ({owner},'workout') RETURNING id,user_id),
        evidence AS (
            INSERT INTO source_occurrences(user_id,upload_id,excerpt)
            SELECT user_id,id,excerpt FROM upload CROSS JOIN (VALUES ('Synthetic shared'),('Synthetic exclusive')) x(excerpt)
            RETURNING id,user_id,excerpt
        )
        INSERT INTO workout_sources
        SELECT user_id,'{wkey}'::uuid,id FROM evidence
        UNION ALL SELECT user_id,'{other["id"]}'::uuid,id FROM evidence WHERE excerpt='Synthetic shared'
    """)
    opened = use(wpath)
    changed = deepcopy(opened["values"])
    group = changed["entries"][0]
    first, second, third = group["members"]
    loose = group["members"].pop()
    for result in loose["sets"]:
        result.pop("round_number")
    changed["entries"].insert(0, loose)
    group["kind"] = "superset"
    group["members"].reverse()
    addition = deepcopy(first)
    addition.pop("id")
    for result in addition["sets"]:
        result.pop("id")
    group["members"].append(addition)
    first["sets"].reverse()
    first["sets"][0]["reps"] = "12"
    first["sets"][0]["full_reps"] = 12
    first["sets"][1]["round_number"] = 3
    removed_set = second["sets"].pop()["id"]
    update, plan = preview(wpath, opened["revision"], workout=changed)
    assert plan["ready"] and plan["entries"][1]["kind"] == "superset"
    submit_id = str(uuid4())
    sql("ALTER TABLE activity_sets ADD CONSTRAINT synthetic_source_failure CHECK (reported_reps <> 12)")
    confirm(wpath, update, plan, status=503, submission=submit_id)
    assert use(wpath)["revision"] == opened["revision"]
    sql("ALTER TABLE activity_sets DROP CONSTRAINT synthetic_source_failure")
    saved = confirm(wpath, update, plan, submission=submit_id)
    assert confirm(wpath, update, plan, submission=submit_id) == saved
    results = use("workouts/" + wkey)["activities"]
    assert [item["id"] for item in results[:3]] == [third["id"], second["id"], first["id"]]
    assert results[0]["group_id"] is None and results[1]["group_kind"] == "superset"
    assert len(results[1]["sets"]) == 1 and sql(f"SELECT count(*) FROM activity_sets WHERE id='{removed_set}'") == "0"
    assert [row["id"] for row in results[2]["sets"]] == [item["id"] for item in first["sets"]]
    assert results[2]["sets"][0]["reported_reps"] == "12"
    assert results[2]["sets"][1]["load"] == "50.25"
    assert results[2]["sets"][1]["notes"] == "Synthetic set 0"
    assert results[2]["sets"][1]["round_number"] == 3

    current = use(wpath)
    prior = current["history"][0]["revision"]
    restore, plan = preview(wpath, current["revision"], "restore",
                            restore={"revision": prior, "field": "reps", "member": first["sets"][0]["id"]})
    confirm(wpath, restore, plan)
    restored = use("workouts/" + wkey)["activities"][2]["sets"][0]
    # The counted reps followed from the corrected value, so they follow the restored one too.
    assert (restored["reported_reps"], restored["full_reps"]) == ("10", 10)

    moved = use(wpath)
    move = dict(moved["values"], logged_on=more_recent)
    draft, plan = preview(wpath, moved["revision"], workout=move)
    assert not plan["ready"] and plan["shared"][0]["id"] == other["id"]
    move["shared_date_review"] = [{"id": item["id"], "revision": item["revision"]} for item in plan["shared"]]
    draft, plan = preview(wpath, moved["revision"], workout=move)
    confirm(wpath, draft, plan)
    assert use(wpath)["original_logged_on"] == older
    deletion, plan = preview(wpath, use(wpath)["revision"], "delete")
    submit_id = str(uuid4())
    confirm(wpath, deletion, plan, submission=submit_id)
    # A lost response is recovered without reporting a failure, and the ID allows nothing else.
    assert confirm(wpath, deletion, plan, submission=submit_id) == {"deleted": True}
    confirm(wpath, update, plan, status=409, submission=submit_id)
    use("workouts/" + wkey, status=404)
    use("workouts/save", create, status=404)
    assert len(use("sources/workouts/" + other["id"])["source"]) == 1
    assert sql("SELECT count(*) FROM source_occurrences WHERE excerpt='Synthetic exclusive'") == "0"
    assert sql(f"SELECT count(*) FROM activity_sets WHERE workout_id='{wkey}'") == "0"
    print("Record A19–A20 correction, concurrent edit, restoration, structure, deletion and retry checks passed")
    return cookie, key
