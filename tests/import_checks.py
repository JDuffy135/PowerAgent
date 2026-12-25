"""Synthetic import review checks for the disposable HTTPS stack only."""
import secrets
from uuid import uuid4

from preview_checks import MIXED


class Client:
    def __init__(self, request, name, cookie):
        self.request = request
        self.name = name
        self.cookie = cookie

    def use(self, path, data=None, status=200):
        return self.request(path, data, self.cookie, account=self.name, status=status)

    def start(self, text, kind="workouts"):
        return self.use("imports/preview", dict(text=text, kind=kind, stage=True))

    def post(self, review, action, *decisions, status=200):
        return self.use("imports/" + review["id"], dict(revision=review["revision"], action=action,
                        token=review["token"], decisions=decisions), status)

    def step(self, review, action, *ids, value=""):
        return self.post(review, "review", dict(action=action, ids=ids, value=value))

    def answer(self, review, code, value=None):
        q = next(q for q in review["questions"] if q["code"] == code)
        return self.step(review, "answer", q["id"], value=value or q["choices"][0]["value"])

    def save(self, review):
        return self.post(self.step(review, "summary"), "save")

    def edit(self, path, action, **kwargs):
        draft = dict(revision=self.use(path)["revision"], action=action, **kwargs)
        plan = self.use(path + "/preview", draft)
        return self.use(path + "/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))


def verify_imports(request, host, sql, foreign):
    name = "import-" + secrets.token_hex(4)
    cookie = request("register", dict(username=name, password=secrets.token_urlsafe(),
                                    code=host("scripts/account", "invite")))
    c = Client(request, name, cookie)
    c.use("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height={"value": "180", "unit": "cm"},
          display_units="imperial", initial_weight={"value": "190", "unit": "lb"},
          weigh_date="2021-05-02", squat="high_bar", deadlift="conventional"))
    owner = sql(f"SELECT user_id FROM credentials WHERE username='{name}'")

    def count(table):
        return int(sql(f"SELECT count(*) FROM {table} WHERE user_id='{owner}'"))

    for kind, total in (("nutrition", 2), ("bodyweight", 2), ("measurements", 2)):
        r = c.start(MIXED, kind)
        request("imports/" + r["id"], cookie=foreign, account="beta", status=404)
        assert r["totals"]["new"] == total, r["totals"]
        saved = c.save(r)
        assert saved["receipt"]["totals"]["new"] == total
        assert c.use("imports/" + r["id"])["receipt"] == saved["receipt"]
        assert sql(f"SELECT review IS NULL FROM uploads WHERE id='{r['id']}'") == "t"
    assert count("weigh_ins") == 3 and count("circumferences") == count("nutrition") == 2
    assert sql(f"SELECT estimated_kcal FROM nutrition WHERE user_id='{owner}' ORDER BY logged_on LIMIT 1") == "2140"
    assert sql(f"SELECT date_precision FROM weigh_ins WHERE user_id='{owner}' AND logged_on='2024-02-01'") == "month"
    other = Client(request, "beta", foreign)
    private = other.start(MIXED, "nutrition")
    assert private["totals"]["new"] == 2
    other.post(private, "cancel")
    assert not any(row["id"] == r["id"] for row in other.use("imports"))
    print("Body data and nutrition saved independently with selected evidence", flush=True)
    reading = "Bodyweight\n2024-06-11 2000 lb"
    c.save(c.start(reading, "bodyweight"))
    key = sql(f"SELECT id FROM weigh_ins WHERE user_id='{owner}' AND weight=2000")
    path = "sources/bodyweight/" + key
    c.edit(path, "edit", fields={"weight": {"value": "200", "unit": "lb"}})
    repeat = c.start(reading, "bodyweight")
    assert repeat["totals"]["unchanged"] == 1
    c.save(repeat)
    assert c.use(path)["values"]["weight"]["value"] == "200"
    c.edit(path, "delete")
    deleted = c.start(reading, "bodyweight")
    assert deleted["totals"]["omitted"] == 1 and deleted["records"][0]["deleted"]
    c.save(deleted)
    assert count("weigh_ins") == 3
    again = c.start(reading, "bodyweight")
    c.save(c.step(again, "deleted", again["records"][0]["id"], value="new"))
    assert count("weigh_ins") == 4 and c.start(reading, "bodyweight")["totals"]["unchanged"] == 1
    print("Correction protection, unselected deletion markers and explicit re-entry passed", flush=True)
    lifts = """2024-03-14 Block 8
Bench press (90kgx1, 82.5Gx4)
Reps: 1,8,8,7,7
Notes: Also did a 100 kg single."""
    ride = "2024-03-14 Bike ride\nTime: 24:15"
    r = c.start(lifts + "\n" + ride)
    assert [q["code"] for q in r["questions"]] == ["shared_date"]
    r = c.step(r, "date", r["records"][1]["id"], value="2024-03-15")
    r = c.answer(r, "block", "create")
    r = c.answer(r, "exercise")
    r = c.answer(r, "exercise", "create")
    summary = c.step(r, "summary")
    assert count("workouts") == count("blocks") == 0
    assert summary["totals"]["unresolved"] == 2, summary["questions"]
    sql("""CREATE FUNCTION fail_last() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN RAISE EXCEPTION 'synthetic'; END $$;
           CREATE TRIGGER fail_last BEFORE UPDATE OF receipt ON uploads
           FOR EACH ROW EXECUTE FUNCTION fail_last()""")
    try:
        c.post(summary, "save", status=503)
        assert count("workouts") == count("blocks") == 0
        assert c.use("imports/" + r["id"])["revision"] == summary["revision"]
    finally:
        sql("DROP TRIGGER fail_last ON uploads; DROP FUNCTION fail_last()")
    c.post(summary, "save")  # Simulate losing the successful response.
    saved = c.post(summary, "save")
    assert count("workouts") == 2 and count("blocks") == 1
    key = sql(f"SELECT id FROM workouts WHERE user_id='{owner}' AND logged_on='2024-03-14'")
    def sets():
        return c.use("workouts/" + key)["activities"][0]["sets"]
    assert len(sets()) == 5 and sum(s["full_reps"] for s in sets()) == 31
    assert sum(s["load"] is not None for s in sets()) == 1
    repeat = c.start(ride + "\n" + lifts)
    assert repeat["totals"]["unchanged"] == 2 and not repeat["questions"]
    assert repeat["records"][1]["linked"]["pending"]
    c.save(repeat)
    for code, value in [("load_unit", "kg"), ("extra_set", "accept")]:
        q = next(q for q in saved["questions"] if q["code"] == code)
        decision = dict(action="answer", ids=[q["id"]], value=value)
        preview = c.post(saved, "preview", decision)
        assert len(sets()) == 5
        saved = c.post(preview, "approve", decision)
        c.post(preview, "approve", decision, status=409)
        assert sum(s["load"] is not None for s in sets()) == (5 if code == "load_unit" else 6)
    assert len(sets()) == 6 and not saved["questions"]
    assert c.start(lifts)["totals"]["unchanged"] == 1
    later = c.start(lifts + "\n2024-03-16 Block 8\nDumbbell curl (15lb)\nReps: 10")
    assert later["totals"]["unchanged"] == later["totals"]["new"] == 1
    c.save(later)
    assert count("blocks") == 1 and count("workouts") == 3
    assert sql(f"SELECT count(*) FROM workouts WHERE user_id='{owner}' AND block_id IS NOT NULL") == "3"
    print("Date review, atomic rollback, replay, deferred units and extra set, cumulative block passed", flush=True)
    additional_cases(c, sql, owner)
    scale_case(c, sql, owner)
    text = "\n".join(f"2023-08-{day:02d}\nDumbbell curl (20)\nReps: 5" for day in range(1, 13))
    r = c.step(c.start(text), "units")
    ids = [q["id"] for q in r["questions"]]
    assert len(ids) == 12
    r = c.step(r, "answer", *ids[:2], value="kg")
    r = c.step(r, "answer", ids[2], value="kg")
    r = c.step(r, "position", value="3")
    cancel = c.start(text)
    c.post(cancel, "cancel")
    c.use("imports/" + cancel["id"], status=404)
    return [name, cookie, r["id"]]


def resume_import(request, state):
    name, cookie, key = state
    c = Client(request, name, cookie)
    r = c.use("imports/" + key)
    assert r["position"] == 3 and len(r["questions"]) == 9
    r = c.step(r, "answer", *(q["id"] for q in r["questions"]), value="lb")
    assert [row["activities"][0]["sets"][0]["load"]["unit"] for row in r["records"]] == ["kg"] * 3 + ["lb"] * 9
    assert c.save(r)["receipt"]["totals"]["new"] == 12
    print("Durable grouped decisions, exceptions and resume after restart passed")


def additional_cases(c, sql, owner):
    def source(kind, day):
        return c.use(f"sources?kind={kind}&first={day}&last={day}")["records"]

    def decide_all(r):
        while r["questions"]:
            q = r["questions"][0]
            assert q["code"] in {"exercise", "program"}, q["code"]
            r = c.answer(r, q["code"])
        return r

    header = "2024-04-22 Block 8 week 3 days 4+5"
    groups = header + """
Superset: Incline machine + Pullups
Reps: 6/16,8/14,7/10
Circuit: Wrist work + Reverse wrist work + Finger extensions
Reps: 7/7/25,8/8/25,9/9/25,10/10/25
Deadlift (405lbx1,455lbx1,500lbx2)
Reps: 1,1,0,0
Notes: All sets used straps
Bench press (250lb,265lb,275lb)
Reps: 1,0,N/A"""
    c.save(decide_all(c.start(groups)))
    key = source("workouts", "2024-04-22")[0]["id"]
    workout = c.use("workouts/" + key)
    assert workout["days"] == [4, 5]
    a, b, x, y, z, deadlift, bench = workout["activities"]
    assert x["group_id"] == y["group_id"] == z["group_id"] != a["group_id"] == b["group_id"]
    assert [s["full_reps"] for s in a["sets"]] == [6, 8, 7]
    assert [s["full_reps"] for s in b["sets"]] == [16, 14, 10]
    assert [s["round_number"] for s in z["sets"]] == [1, 2, 3, 4]
    assert all(s["resistance"] == "fixed" and s["full_reps"] == 25 for s in z["sets"])
    assert [s["outcome"] for s in deadlift["sets"]] == ["completed", "completed", "missed", "missed"]
    assert all(s["straps"] for s in deadlift["sets"])
    assert [s["full_reps"] for s in bench["sets"]] == [1, 0, None]
    assert bench["sets"][-1]["result_text"] == "N/A"
    print("Import A08–09 group order, merged days, fixed resistance, failed and unknown outcomes passed", flush=True)

    def approve(r, decision):
        preview = c.post(r, "preview", decision)
        return c.post(preview, "approve", decision)

    # Hold a replacement with different child counts without modifying the saved structure.
    baseline = "2022-04-12 Test\nDumbbell curl (20lb)\nReps: 10"
    c.save(c.start(baseline))
    key = source("workouts", "2022-04-12")[0]["id"]
    before = c.use("workouts/" + key)
    revised = baseline + "\nWrist curl (25kgx1,20Gx2)\nReps: 8,7,6"
    changed = c.answer(c.start(revised), "shared_date")
    updated = c.answer(changed, "match", "update:" + key)
    pending = c.save(updated)
    assert c.use("workouts/" + key) == before
    assert [q["code"] for q in pending["questions"]] == ["load_unit"]
    approve(pending, dict(action="answer", ids=[pending["questions"][0]["id"]], value="kg"))
    assert len(c.use("workouts/" + key)["activities"]) == 2

    # Two independent summaries of an empty date cannot both commit blindly.
    first = c.start(baseline.replace("04-12", "04-13"))
    second = c.start(baseline.replace("04-12", "04-13").replace("10", "11"))
    second = c.step(second, "summary")
    c.save(first)
    c.post(second, "save", status=409)
    assert c.use("imports/" + second["id"])["questions"][0]["code"] == "shared_date"
    c.post(second, "cancel")

    # Declining an extra set doesn't touch the live workout or its revision.
    extra = baseline.replace("04-12", "04-14") + "\nNotes: Also did a 25 lb single"
    pending = c.save(c.start(extra))
    key = source("workouts", "2022-04-14")[0]["id"]
    revision = c.use("workouts/" + key)["revision"]
    decision = dict(action="answer", ids=[pending["questions"][0]["id"]], value="skip")
    approve(pending, decision)
    assert c.use("workouts/" + key)["revision"] == revision
    assert not c.start(extra)["questions"]

    # A saved session date edit remains staged until the explicit save.
    new = "2022-04-14 Independent\nDumbbell curl (20lb)\nReps: 10"
    staged = c.step(c.start(new), "date", key, value="2022-04-15")
    assert c.use("workouts/" + key)["logged_on"] == "2022-04-14"
    c.save(staged)
    assert c.use("workouts/" + key)["logged_on"] == "2022-04-15"
    assert len(source("workouts", "2022-04-14")) == 1
    print("Held replacement, competing summaries, decline without revision and staged date move passed", flush=True)

    # A log in the owner's layout: dashed fields, no year, a load on both superset members, a blank position.
    from preview_checks import GYM_LOG
    r = c.start(GYM_LOG)
    c.post(r, "cancel")
    text = """2/6 (unprogrammed @11:31 PM to 1:02 AM)
* BENCH PRESS (190x1, 170x2) / PULLUPS (0)
- Reps: 1/12, 5/11, 4/10
- Notes: fine
* LEG CURLS (90)
- Reps: 9, , 8
- Notes:
* WRIST CURLS (15) / FINGER CURLS (30)
- Reps:
- Notes: ran out of time
* BARBELL HOLDS (200)
- Reps: 9s, 7s
- Notes:
* INCLINE PRESS (40KGx1, 35Gx1) / BAND PULL APARTS
- Reps: 9/20, 8/18
- Notes:
2/4/22 (unprogrammed)
* ROWS (100)
- Reps: 8
"""
    pending = r = c.start(text)
    while any(q["code"] == "exercise" for q in r["questions"]):
        q = next(q for q in r["questions"] if q["code"] == "exercise")
        r = c.step(r, "answer", q["id"], value=q["choices"][0]["value"])
    assert [q["code"] for q in r["questions"]] == ["load_unit"], r["questions"]
    pending = c.save(r)
    key = source("workouts", "2022-02-06")[0]["id"]
    workout = c.use("workouts/" + key)
    acts = workout["activities"]
    bench, pullups, curls, wrist, finger, holds, incline, band = acts

    def pounds(a):
        return [s["load"] and (str(int(float(s["load"]))), s["load_unit"], s["load_meaning"]) for s in a["sets"]]
    assert pounds(bench) == [("190", "lb", "total")] + [("170", "lb", "total")] * 2, pounds(bench)
    assert pounds(pullups) == [("0", "lb", "added")] * 3
    assert [s["full_reps"] for s in curls["sets"]] == [9, 8]
    assert pounds(wrist) == [("15", "lb", "total")] and pounds(finger) == [("30", "lb", "total")]
    assert wrist["group_id"] == finger["group_id"] and wrist["sets"][0]["full_reps"] is None
    assert [s["duration_input"] for s in holds["sets"]] == ["9", "7"] and pounds(holds)[0][0] == "200"
    assert workout["started_at"].startswith("23:31") and workout["ended_at"].startswith("01:02")
    assert [p and p[0] for p in pounds(incline)] == ["40", None] and len(band["sets"]) == 2
    unit = dict(action="answer", ids=[pending["questions"][0]["id"]], value="kg")
    approve(pending, unit)
    assert pounds(c.use("workouts/" + key)["activities"][6]) == [("40", "kg", "total"), ("35", "kg", "total")]
    assert c.start(text)["totals"]["unchanged"] == 2
    print("Owner layout with superset loads, inferred years, timed holds and blank positions passed", flush=True)

    collision = c.start("2024-04-22 Ride\nTime: 30:12")
    deferred = c.save(collision)
    assert len(source("workouts", "2024-04-22")) == 1
    assert deferred["questions"][0]["code"] == "shared_date"
    edit = dict(action="date", ids=[deferred["records"][0]["id"]], value="2024-04-23")
    preview = c.post(deferred, "preview", edit)
    q = preview["questions"][0]
    assert q["code"] == "exercise"
    choice = dict(action="answer", ids=[q["id"]], value="create")
    ready = c.post(preview, "preview", edit, choice)
    assert not ready["questions"]
    c.post(ready, "approve", edit, choice)
    assert len(source("workouts", "2024-04-23")) == 1

    r = c.start("2024-04-22 Dumbbell curl\nDumbbell curl (20lb)\nReps: 6")
    r = c.answer(r, "shared_date", "confirm")
    assert r["questions"][0]["code"] == "match"
    c.save(c.answer(r, "match", "new"))
    assert len(source("workouts", "2024-04-22")) == 2
    approx = "04/~24/24 Test\nDumbbell curl (15lb)\nReps: 10"
    r = c.answer(c.start(approx), "date", "accept")
    c.save(c.answer(r, "block", "unassign"))
    key = source("workouts", "2024-04-24")[0]["id"]
    assert c.use("workouts/" + key)["approximate_date"]
    c.edit("sources/workouts/" + key, "delete")
    r = c.answer(c.start(approx), "date", "accept")
    assert r["records"][0]["deleted"] and r["totals"]["omitted"] == 1
    c.save(r)
    print("Deferred date edits, shared dates, approximation and workout deletion passed", flush=True)
    two_readings = "Bodyweight\n2024-09-03 181 lb\n2024-09-03 184 lb"
    r = c.start(two_readings, "bodyweight")
    c.save(c.answer(r, "order", r["records"][1]["id"]))
    assert c.use("profile")["current_weight"]["original"]["value"] == "184"
    for kind, day, text in [("measurements", "2024-05-01", "Measurements\n2024-05-01 Chest 40 in"),
                            ("nutrition", "2024-05-01", "Nutrition\n2024-05-01 2100 kcal")]:
        c.save(c.start(text, kind))
        path = "sources/" + kind + "/" + source(kind, day)[0]["id"]
        assert c.use(path)["source"][0]["excerpt"]
        c.edit(path, "delete")
        repeat = c.start(text, kind)
        assert repeat["records"][0]["deleted"]
        c.save(repeat)
        assert not source(kind, day)

    one = "Nutrition\n2024-07-01 1700 kcal"
    changed = one.replace("1700", "1900")
    c.save(c.start(one, "nutrition"))
    r = c.start(changed, "nutrition")
    key = source("nutrition", "2024-07-01")[0]["id"]
    path = "sources/nutrition/" + key
    r = c.step(c.answer(r, "match", "update:" + key), "summary")
    c.edit(path, "edit", fields={"notes": "Concurrent edit"})
    c.post(r, "save", status=409)
    r = c.use("imports/" + r["id"])
    assert r["records"][0]["original"]["values"]["notes"] is None
    assert r["records"][0]["candidates"][0]["values"]["notes"] == "Concurrent edit"
    r = c.step(c.answer(r, "match", "update:" + key), "summary")
    c.edit(path, "delete")
    c.post(r, "save", status=409)
    r = c.use("imports/" + r["id"])
    assert r["totals"]["omitted"] == 1
    c.save(r)
    assert not source("nutrition", "2024-07-01")
    pair = c.start("Nutrition\n2024-07-03 1700 kcal\n2024-07-03 1800 kcal", "nutrition")
    c.save(c.answer(pair, "match", "last"))
    assert len(source("nutrition", "2024-07-03")) == 1
    raw = "Unexpected synthetic paragraph"
    pending = c.save(c.start(raw))
    assert pending["questions"][0]["code"] == "unrecognized"
    decision = dict(action="answer", ids=[pending["questions"][0]["id"]], value="skip")
    assert not approve(pending, decision)["questions"]
    assert not c.start(raw)["questions"]
    next_block = "2024-04-21 Block 9\nDumbbell curl (25lb)\nReps: 10"
    r = c.answer(c.start(next_block), "block", "create")
    c.post(c.answer(r, "closure", "skip"), "cancel")
    assert sql(f"SELECT count(*) FROM blocks WHERE user_id='{owner}' AND ends_on IS NOT NULL") == "0"
    r = c.answer(c.answer(c.start(next_block), "block", "create"), "closure", "close")
    assert any(q["code"] == "displaced" for q in r["questions"])
    while r["questions"]:
        r = c.answer(r, "displaced", "none")
    c.save(r)
    assert sql(f"SELECT count(*) FROM blocks WHERE user_id='{owner}' AND ends_on='2024-04-20'") == "1"
    print("Concurrent correction and deletion, daily summaries and declined unmatched text passed", flush=True)


def scale_case(c, sql, owner):
    from datetime import date, timedelta
    sample = "2020-10-01 Synthetic\nDumbbell curl (10lb)\nReps: 5"
    c.save(c.start(sample))
    prior = c.use("sources?kind=workouts&first=2020-10-01&last=2020-10-01")["records"][0]["id"]
    entries = [sample.replace("Reps: 5", "Reps: 8")]
    entries += [f"{date(2018, 1, 1) + timedelta(days=i)} Block 31\nDumbbell curl (20lb)\nReps: 5"
                for i in range(499)]
    entries.append("Unexpected synthetic tail")
    r = c.start("\n".join(entries))
    r = c.answer(r, "shared_date")
    r = c.answer(r, "match", "update:" + prior)
    ids = [q["id"] for q in r["questions"] if q["code"] == "block"]
    assert len(ids) == 499
    r = c.step(r, "answer", *ids, value="create")
    r = c.step(r, "summary")
    assert (r["totals"]["new"], r["totals"]["update"], r["totals"]["unresolved"]) == (499, 1, 1)
    def snapshot():
        return sql(f"""SELECT count(*),sum(revision),
            (SELECT count(*) FROM blocks WHERE user_id='{owner}'),
            (SELECT count(*) FROM source_occurrences WHERE user_id='{owner}')
            FROM workouts WHERE user_id='{owner}'""")
    before = snapshot()
    sql("""CREATE FUNCTION reject_commit() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN RAISE EXCEPTION 'synthetic'; END $$;
           CREATE TRIGGER reject_commit BEFORE UPDATE OF receipt ON uploads
           FOR EACH ROW EXECUTE FUNCTION reject_commit()""")
    try:
        c.post(r, "save", status=503)
        assert snapshot() == before
    finally:
        sql("DROP TRIGGER reject_commit ON uploads; DROP FUNCTION reject_commit()")
    c.post(r, "save")
    result = c.post(r, "save")
    assert len(result["questions"]) == 1
    assert int(snapshot().split("|")[0]) == int(before.split("|")[0]) + 499
    assert c.use("workouts/" + prior)["activities"][0]["sets"][0]["full_reps"] == 8
    print("500-workout late failure, correction, block, pending excerpt and lost acknowledgement passed", flush=True)
