"""Synthetic importer challenges over the disposable HTTPS stack. Each case uses its own account."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from analytics_checks import done, lift, shown
from chat_checks import ask
from search_checks import Searcher, signup


class Importer(Searcher):
    def matched(self, review, **answers):
        """Create each unknown exercise and give the listed answers. Any other question is left open."""
        answers = dict(exercise="create", program="accept") | answers
        while q := next((q for q in review["questions"] if q["code"] in answers), None):
            value = answers[q["code"]]
            if value not in {x["value"] for x in q["choices"]} and not q.get("edit"):
                value = q["choices"][0]["value"]
            review = self.step(review, "answer", q["id"], value=value)
        return review

    def load(self, text, kind="workouts", **answers):
        return self.save(self.matched(self.start(text, kind), **answers))

    def approve(self, review, *decisions):
        ready = review
        for n in range(len(decisions)):
            ready = self.post(ready, "preview", *decisions[:n + 1])
        return self.post(ready, "approve", *decisions)

    def records(self, day, kind="workouts", last=None):
        return self.use(f"sources?kind={kind}&first={day}&last={last or day}")["records"]

    def workout(self, day):
        row, = self.records(day)
        return self.use("workouts/" + row["id"])


def codes(review):
    return [q["code"] for q in review["questions"]]


def loads(activity):
    return [(float(s["load"]), s["load_unit"], s["full_reps"]) if s["load"] is not None else (None, None, s["full_reps"])
            for s in activity["sets"]]


def answer(review, code, value):
    q = next(q for q in review["questions"] if q["code"] == code)
    return dict(action="answer", ids=[q["id"]], value=value)


def notes_against_results(c):
    face = "2024-05-0{} Practice\nCable face pulls (38.5x3)\nReps: 15,14,12\nNotes: 2x15 with 38.5,\n33x1"
    ready = c.matched(c.start(face.format(1)))
    q, = ready["questions"]
    assert q["code"] == "continuation" and q["proposed"] == {"load": "33"} and q["target"] == {"position": 3}
    c.save(c.answer(ready, "continuation", "accept"))
    listed = [(38.5, "lb", 15), (38.5, "lb", 14)]
    assert loads(c.workout("2024-05-01")["activities"][0]) == [*listed, (33.0, "lb", 12)]
    # Deferred, the listed sets count as written until the correction is approved. No fourth set appears.
    saved = c.load(face.format(2))
    assert loads(c.workout("2024-05-02")["activities"][0]) == [*listed, (38.5, "lb", 12)]
    assert not c.approve(saved, answer(saved, "continuation", "accept"))["questions"]
    assert loads(c.workout("2024-05-02")["activities"][0]) == [*listed, (33.0, "lb", 12)]

    pec = "2024-05-0{} Practice\nReverse pec deck (60x2)\nReps: 12,12\nNotes: used a different machine, 20 kg for 10 and 9"
    saved = c.load(pec.format(3))
    held, = c.workout("2024-05-03")["activities"]
    assert codes(saved) == ["substitution"] and not any(s["full_reps"] for s in held["sets"])
    choice = answer(saved, "substitution", "accept")
    proposed = c.post(saved, "preview", choice)
    assert codes(proposed) == ["exercise"]
    identity = answer(proposed, "exercise", "create")
    c.approve(saved, choice, identity)
    used, = c.workout("2024-05-03")["activities"]
    assert loads(used) == [(20.0, "kg", 10), (20.0, "kg", 9)] and used["name"] == "Reverse pec deck · substitute", used
    c.load(pec.format(4), substitution="accept")
    assert loads(c.workout("2024-05-04")["activities"][0]) == [(20.0, "kg", 10), (20.0, "kg", 9)]
    c.load(pec.format(5), substitution="listed")
    assert loads(c.workout("2024-05-05")["activities"][0]) == [(60.0, "lb", 12)] * 2

    # Mar 23 style. The unit and the count are separate, and plate denominations add no performance.
    text = """2024-05-06 Practice
Bench press (95KGx1, 85x4)
Reps: 1,5,5,5,5,6
Notes: loaded with 20 kg plates and a 15 kg plate each side"""
    r = c.matched(c.start(text), exercise="")
    assert sorted(codes(r)) == ["load_unit", "set_count"]
    saved = c.save(c.answer(r, "load_unit", "kg"))
    assert codes(saved) == ["set_count"]
    # Only the unmatched top single is certain while the count is open.
    assert loads(c.workout("2024-05-06")["activities"][0]) == [(95.0, "kg", 1)]
    c.approve(saved, answer(saved, "set_count", "listed"))
    sets = loads(c.workout("2024-05-06")["activities"][0])
    assert [reps for *_, reps in sets] == [1, 5, 5, 5, 5, 6] and [s[:2] for s in sets[:5]] == [(95.0, "kg")] + [(85.0, "kg")] * 4
    print("Continuations, substitutions, units and count conflicts passed", flush=True)


def pair_inside_a_group(c):
    """A pair listed inside a superset saves as part of it, also while one unit is still open."""
    text = """2024-05-0{} Practice
Superset:
Bench press (100 lb)
Reps: 5,5
Curl (50 lb) + Pushdown (60{})
Reps: 10/12, 9/11
Lateral raise (20 lb)
Reps: 15,15
End superset"""
    for day, unit in ((8, " lb"), (9, "G")):
        saved = c.load(text.format(day, unit))
        activities = c.workout(f"2024-05-0{day}")["activities"]
        assert [a["name"] for a in activities] == ["Bench press", "Curl", "Pushdown", "Lateral raise"]
        assert len({a["group_id"] for a in activities}) == 1 and activities[0]["group_kind"] == "superset"
        assert [[s["full_reps"] for s in a["sets"]] for a in activities] == [[5, 5], [10, 9], [12, 11], [15, 15]]
    assert codes(saved) == ["load_unit"]
    c.approve(saved, answer(saved, "load_unit", "lb"))
    assert loads(c.workout("2024-05-09")["activities"][2]) == [(60.0, "lb", 12), (60.0, "lb", 11)]
    print("A pair inside a superset kept one group through deferral and approval", flush=True)


def effort_ratings(c):
    """A rating in the text reaches a set only after confirmation, also when it is approved later."""
    text = """2024-06-0{} Practice
Hatfield press (225x1, 205x2)
Reps: 1,5,5
Notes: {}"""
    def effort(day):
        return [s["rpe_input"] for s in c.workout(f"2024-06-0{day}")["activities"][0]["sets"]]
    ready = c.matched(c.start(text.format(1, "top set RPE 8, last set 1 maybe 2 RIR")))
    q, = ready["questions"]
    assert (q["code"], q["group"], [x["value"] for x in q["choices"]]) == ("rpe", "rpe", ["accept", "skip"]), q
    c.save(c.answer(ready, "rpe", "accept"))
    assert effort(1) == ["8", None, "8–9"] and "maybe 2 RIR" in c.workout("2024-06-01")["activities"][0]["notes"]

    # Declined or corrected.
    c.save(c.answer(c.matched(c.start(text.format(2, "last set RPE 8"))), "rpe", "skip"))
    c.save(c.answer(c.matched(c.start(text.format(3, "last set RPE 8"))), "rpe", "8.5"))
    assert effort(2) == [None] * 3 and effort(3) == [None, None, "8.5"]

    # A note that names no set asks which. Deferred, the work is saved unrated until approval.
    saved = c.save(c.matched(c.start(text.format(4, "RPE 9"))))
    q, = saved["questions"]
    assert q["code"] == "rpe" and [x["value"] for x in q["choices"]] == ["all", "first", "last", "skip"], q
    assert effort(4) == [None] * 3
    assert not c.approve(saved, answer(saved, "rpe", "last"))["questions"]
    assert effort(4) == [None, None, "9"]
    ready = c.matched(c.start(text.format(5, "RPE 9")))
    c.post(ready, "review", answer(ready, "rpe", "9, 11, 8"), status=422)
    c.save(c.answer(c.use("imports/" + ready["id"]), "rpe", "9, -, 8"))
    assert effort(5) == ["9", None, "8"]
    # A confirmed rating feeds the adjusted estimate. 205 for five with two in reserve counts as seven.
    bench = c.workout("2024-06-05")["activities"][0]["exercise_id"]
    def adjusted(day):
        found = c.ask("strength", first=day, last=day, exercise_id=bench)["exercises"][0]["series"][0]
        return [p["adjusted_e1rm"] and shown(p["adjusted_e1rm"]) for p in found["sessions"]]
    assert (adjusted("2024-06-05"), adjusted("2024-06-02")) == (["246 lb"], [None])
    print("Imported RPE and RIR waited for confirmation, correction, scope and later approval", flush=True)


def mistyped_years(c):
    """A mistyped year is suggested from the file, reviewed, and never saved on its own."""
    entry = "{} Practice\nHatfield press (100 lb)\nReps: 5\n"
    text = "".join(entry.format(day) for day in ("12/1/2025", "12/5/0202", "12/8/2025", "12/9/2006", "12/11/2025"))
    r = c.start(text)
    dates = [q for q in r["questions"] if q["code"] == "date"]
    assert len(dates) == 2 and all(q["choices"][0]["value"] == "suggest" for q in dates), dates
    assert "0202" in dates[0]["message"] and "2025-12-05" in dates[0]["message"], dates[0]
    early = c.save(c.matched(c.start(text)))
    assert {row["logged_on"] for row in c.records("2000-01-01", last="2026-01-31")} == {"2025-12-01", "2025-12-08", "2025-12-11"}
    c.approve(early, answer(early, "date", "suggest"))
    assert len(c.records("2025-12-05")) == 1 and not c.records("2006-12-09")

    # Keep a real old date, or type another. A second impossible year is refused.
    r = c.start("Bodyweight\n12/1/2025: 190 lb\n12/3/2006: 170 lb\n12/5/2025: 189 lb\n12/6/0202: 188 lb", "bodyweight")
    r = c.answer(r, "date", "accept")
    c.post(r, "review", answer(r, "date", "0203-12-06"), status=422)
    c.save(c.answer(c.use("imports/" + r["id"]), "date", "2025-12-07"))
    assert [row["logged_on"] for row in c.records("2006-12-03", "bodyweight", "2025-12-31")][::-1] == [
        "2006-12-03", "2025-06-01", "2025-12-01", "2025-12-05", "2025-12-07"]  # June is the signup weigh-in.
    # The tab names a file without headings.
    c.load("Jan 4, 2025: 185 lb\nJan 11, 2025: 184 lb", "bodyweight")
    assert len(c.records("2025-01-01", "bodyweight", "2025-01-31")) == 2
    print("Mistyped years were suggested, kept, corrected or deferred, and an unlabeled weight list imported", flush=True)


def import_year(c):
    """The import year completes every date written without one, also when an entry is corrected."""
    def start(text, kind="workouts", year=2025, status=200):
        return c.use("imports/preview", dict(text=text, kind=kind, stage=True, import_year=year), status)
    entry = "{} Practice\nHatfield press (100 lb)\nReps: {}\n"
    text = entry.format("3/9", 5) + entry.format("3/4", 5) + entry.format("3/2/2024", 5)
    r = start(text)
    assert r["import_year"] == 2025 and "date" not in codes(r), codes(r)
    assert [x["logged_on"] for x in r["records"]] == ["2025-03-09", "2025-03-04", "2024-03-02"]
    r = c.step(r, "correct", r["records"][0]["id"], value=entry.format("3/10", 6))
    r = c.step(c.use("imports/" + r["id"]), "correct", r["records"][2]["id"], value=entry.format("3/3", 7))
    assert [(x["logged_on"], bool(x.get("year_from_import"))) for x in r["records"]] == [
        ("2025-03-10", True), ("2025-03-04", True), ("2024-03-03", False)]
    saved = c.save(c.matched(r))
    assert saved["import_year"] == 2025
    assert len(c.records("2025-03-01", last="2025-03-31")) == 2 and len(c.records("2024-03-03")) == 1

    # Without an import year, a correction keeps the year the entry already has. An undecided date still needs one.
    r = c.start(entry.format("4/9", 5) + entry.format("4/4/2025", 5))
    r = c.step(r, "correct", r["records"][0]["id"], value=entry.format("4/9", 8))
    assert (r["import_year"], r["records"][0]["logged_on"], r["records"][0].get("year_inferred")) == (None, "2025-04-09", True)
    r = c.start("Mar 9: 150g protein 250g carbs 60g fat\nMar 10: 150g protein 250g carbs 60g fat", "nutrition")
    assert codes(r) == ["date"] * 2
    edit = dict(action="correct", ids=[r["records"][0]["id"]], value="Mar 9: 160g protein 250g carbs 60g fat")
    c.post(r, "review", edit, status=422)
    r = start("Mar 9: 150g protein 250g carbs 60g fat\nMar 10, 0225: 150g protein 250g carbs 60g fat", "nutrition")
    assert codes(r) == ["date"]
    c.approve(c.save(r), dict(action="correct", ids=[next(x["id"] for x in r["records"] if x["action"] == "withheld")],
                              value="Mar 10: 170g protein 250g carbs 60g fat"))
    assert [x["logged_on"] for x in c.records("2025-03-01", "nutrition", "2025-03-31")] == ["2025-03-10", "2025-03-09"]
    for year in (202, 2999):
        start(text, year=year, status=422)
    print("An import year completed dates, corrections and deferred entries, and left typed years alone", flush=True)


def unread_text(c):
    """Nothing the parser cannot read disappears. Results under other labels stay visible."""
    text = """2024-05-10 Practice
Bench press (100kgx2)
Reps: 5,5
Zercher thing nobody knows
Row machine (50kg)
Reps: 8,banana
Notes: ok
Press de banca (80kg)
Repeticiones: 5,5

A closing paragraph about nothing in particular."""
    r = c.matched(c.start(text))
    assert codes(r).count("unrecognized") == 4 and codes(r).count("set_result") == 1, codes(r)
    held = [x["excerpt"] for x in r["records"] if x.get("fragment")]
    assert held == ["Zercher thing nobody knows", "Press de banca (80kg)", "Repeticiones: 5,5",
                    "A closing paragraph about nothing in particular."]
    assert sum(r["coverage"]["counts"].values()) == r["coverage"]["passages"] == 11 - 1
    by_text = {x["excerpt"]: x["id"] for x in r["records"]}

    def about(review, passage):
        return next(q["id"] for q in review["questions"] if q["record"] == by_text[passage])
    fixed = "2024-05-11 Practice\nBench press (80kgx2)\nReps: 5,5"
    r = c.step(r, "correct", by_text["Press de banca (80kg)"], value=fixed)
    r = c.step(r, "attach", by_text["Zercher thing nobody knows"], value=r["records"][0]["id"])
    r = c.step(r, "answer", about(r, "Repeticiones: 5,5"), value="skip")
    r = c.matched(r)
    assert sorted(codes(r)) == ["set_result", "unrecognized"], codes(r)
    # The rest is finished after a restart in resume_challenges.
    return c.step(r, "position", value="1")["id"]


def read_failures(c, host):
    out = host("docker", "compose", "exec", "-T", "api", "python", "-c", """
from poweragent.imports.plan import prepare
from poweragent.imports.text import parse_text
preview = parse_text("workouts", "2024-01-01 Practice\\nRow (20kg)\\nReps: 5")
for change in (lambda p: p["passages"].pop(), lambda p: p["coverage"].update(passages=4)):
    broken = parse_text("workouts", "2024-01-01 Practice\\nRow (20kg)\\nReps: 5")
    change(broken)
    try:
        prepare(None, broken)
    except Exception as error:
        print(error.detail)
""")
    assert out.splitlines() == ["Incomplete coverage. Rescan the file."] * 2, out
    # Another tab ignores the same text without a prompt.
    quiet = c.start("Workouts\n2024-05-10 Practice\nZercher thing nobody knows\nMeasurements\n2024-05-10 Chest 40 in",
                    "measurements")
    assert not quiet["questions"] and len(quiet["records"]) == 1 and "Zercher" not in str(quiet)
    c.post(quiet, "cancel")
    print("Incomplete coverage and quiet unrelated text passed", flush=True)


def paused_defaults(c):
    """Defaults that change during a pause never rewrite the captured interpretation silently."""
    key = c.use("exercises", dict(name="Synthetic low row", resistance="weight"))["id"]

    def unit(value):
        c.use(f"exercises/{key}/identity", dict(name="Synthetic low row", resistance="weight", import_weight_unit=value,
              confirm_unit=True, revision=c.use("exercises/" + key)["revision"]))
    text = "2024-06-0{} Practice\nSynthetic low row (40x2)\nReps: 10,9"
    r = c.start(text.format(1))
    assert not r["questions"] and r["records"][0]["activities"][0]["sets"][0]["load"]["unit"] == "lb"
    unit("kg")
    r = c.use("imports/" + r["id"])
    assert codes(r) == ["fallback"], codes(r)
    saved = c.save(r)
    assert loads(c.workout("2024-06-01")["activities"][0]) == [(None, None, 10), (None, None, 9)]
    c.approve(saved, answer(saved, "fallback", "kg"))
    assert loads(c.workout("2024-06-01")["activities"][0]) == [(40.0, "kg", 10), (40.0, "kg", 9)]
    r = c.start(text.format(2))
    assert not r["questions"] and r["records"][0]["activities"][0]["sets"][0]["load"]["unit"] == "kg"
    unit(None)
    r = c.use("imports/" + r["id"])
    assert codes(r) == ["fallback"], codes(r)
    c.save(c.answer(r, "fallback", "lb"))
    assert loads(c.workout("2024-06-02")["activities"][0]) == [(40.0, "lb", 10), (40.0, "lb", 9)]

    # An upload override is captured with the file. Changing Profile during the pause has no effect on it.
    mixed = "2024-06-0{} Practice\nWeighted pullups (45)\nReps: 5\nOverhead press (90kg)\nReps: 3\nBench press (135)\nReps: 5\nRow machine (82.5G)\nReps: 5"

    def profile(**fields):
        saved = c.use("profile")
        c.use("profile/settings", dict(revision=saved["revision"], birth_date="1998-01-10", gender="Synthetic",
              height=dict(value="180", unit="cm"), squat="low_bar", deadlift="conventional", **fields))
    r = c.use("imports/preview", dict(text=mixed.format(3), kind="workouts", stage=True, weight_unit="kg"))
    profile(display_units="metric", import_weight_unit="lb")
    r = c.matched(c.use("imports/" + r["id"]), exercise="")
    assert codes(r) == ["load_unit"], codes(r)
    c.save(r)

    def saved_loads(day):
        return [(s["load"] and float(s["load"]), s["load_unit"], s["load_meaning"])
                for a in c.workout(day)["activities"] for s in a["sets"]]
    assert saved_loads("2024-06-03") == [(45.0, "kg", "added"), (90.0, "kg", "total"), (135.0, "kg", "total"), (None, None, None)]
    assert c.use("profile")["import_weight_unit"] == "lb"
    c.load(mixed.format(4), exercise="")
    assert saved_loads("2024-06-04") == [(45.0, "lb", "added"), (90.0, "kg", "total"), (135.0, "lb", "total"), (None, None, None)]
    profile(display_units="imperial", import_weight_unit="lb")
    print("Exercise and Profile defaults changed during a pause passed", flush=True)


def deleted_copies(c, other):
    """Identical occurrences keep their count when one of them was deleted."""
    pair = "Bodyweight\n2024-07-01 180 lb @ 07:00\n2024-07-01 180 lb @ 07:00"
    r = c.start(pair, "bodyweight")
    c.save(c.answer(c.answer(r, "match", "new"), "order"))
    first, second = c.records("2024-07-01", "bodyweight")
    again = c.start(pair, "bodyweight")
    assert again["totals"]["unchanged"] == 2 and not again["questions"]
    c.post(again, "cancel")
    c.edit("sources/bodyweight/" + first["id"], "delete")
    r = c.start(pair, "bodyweight")
    assert (r["totals"]["unchanged"], r["totals"]["omitted"], len(r["questions"])) == (1, 1, 0), r["totals"]
    kept, gone = r["records"]
    assert kept["target"] == second["id"] and gone["deleted"]
    c.post(r, "review", dict(action="deleted", ids=[kept["id"], gone["id"]], value="new"), status=422)
    c.save(r)
    assert [x["id"] for x in c.records("2024-07-01", "bodyweight")] == [second["id"]]
    r = c.start(pair, "bodyweight")
    r = c.step(r, "deleted", r["records"][1]["id"], value="new")
    r = c.answer(r, "match", "new")
    c.save(c.matched(r, order=second["id"]))
    found = {x["id"] for x in c.records("2024-07-01", "bodyweight")}
    assert len(found) == 2 and first["id"] not in found

    lifts = "2024-07-02 Practice\nBench press (100lb)\nReps: 5"
    both = lifts + "\n" + lifts
    r = c.matched(c.answer(c.start(both), "shared_date"), exercise="")
    c.save(c.matched(c.answer(r, "match", "new"), exercise=""))
    assert len(c.records("2024-07-02")) == 2
    c.edit("sources/workouts/" + c.records("2024-07-02")[0]["id"], "delete")
    # The shared date is settled before the deleted copy is recognized.
    r = c.answer(c.start(both), "shared_date")
    assert (r["totals"]["unchanged"], r["totals"]["omitted"], len(r["questions"])) == (1, 1, 0), r["totals"]
    c.save(r)
    assert len(c.records("2024-07-02")) == 1
    third = c.answer(c.start(both + "\n" + lifts), "shared_date")
    assert (third["totals"]["unchanged"], third["totals"]["omitted"]) == (1, 2)
    c.post(third, "cancel")

    # A record typed into a form and deleted matches the same values from a file on all three body tabs.
    c.body(kind="bodyweight", logged_on="2024-07-05", weight=dict(value="181.5", unit="lb"))
    c.body(kind="nutrition", logged_on="2024-07-05", supplied_kcal="2100")
    c.body(kind="measurements", logged_on="2024-07-05", site="Chest", readings=[dict(value="40", unit="in")])
    for kind, text in (("bodyweight", "Bodyweight\n2024-07-05 181.5 lb"), ("nutrition", "Nutrition\n2024-07-05 2100 kcal"),
                       ("measurements", "Measurements\n2024-07-05 Chest 40 in")):
        row, = c.records("2024-07-05", kind)
        c.edit(f"sources/{kind}/{row['id']}", "delete")
        r = c.start(text, kind)
        assert r["records"][0].get("deleted") and r["totals"]["omitted"] == 1, (kind, r["totals"])
        c.save(r)
        assert not c.records("2024-07-05", kind)
        separate = other.start(text, kind)
        assert not separate["records"][0].get("deleted")
        other.post(separate, "cancel")
        r = c.start(text, kind)
        c.save(c.step(r, "deleted", r["records"][0]["id"], value="new"))
        fresh, = c.records("2024-07-05", kind)
        assert fresh["id"] != row["id"]
        c.use(f"sources/{kind}/{row['id']}", status=404)
    print("Repeated copies, deleted copies and deleted manual entries passed", flush=True)


def rides(c):
    """Two pairs share labels. Corrections survive a reordered upload and a second collision."""
    ride = "{} Bike ride\nTime: {}"
    one, two = ride.format("2024-04-19", "34:30"), ride.format("2024-04-19", "28:00")
    three, four = ride.format("2024-07-19", "31:10"), ride.format("2024-07-19", "22:05")
    r = c.start("\n".join((one, two, three, four)))
    assert codes(r) == ["shared_date"] * 2 and {q["date"] for q in r["questions"]} == {"2024-04-19", "2024-07-19"}
    ids = [x["id"] for x in r["records"]]
    r = c.step(r, "date", ids[1], value="2024-04-20")
    r = c.step(r, "date", ids[3], value="2024-04-20")
    assert codes(r)[0] == "shared_date" and r["questions"][0]["date"] == "2024-04-20", codes(r)
    r = c.step(r, "date", ids[3], value="2024-07-20")
    c.save(c.matched(r))
    days = {x["logged_on"] for x in c.records("2024-04-19", last="2024-07-31") if x["logged_on"] in (
        "2024-04-19", "2024-04-20", "2024-07-19", "2024-07-20")}
    assert len(days) == 4
    saved = [c.use("workouts/" + x["id"])["activities"][0]["sets"][0]["duration_input"]
             for x in c.records("2024-04-19", last="2024-04-20")]
    assert sorted(saved) == ["28:00", "34:30"], saved
    again = c.start("\n".join((four, two, three, one)))
    assert again["totals"]["unchanged"] == 4 and not again["questions"]
    c.post(again, "cancel")
    # A saved date also holds a manual entry until it is reviewed, and two submissions cannot both pass.
    bench = next(x["id"] for x in c.use("workouts/form")["exercises"] if x["starter_key"] == "bench")
    draft = dict(logged_on="2024-04-19", entries=[lift(bench, done(100, 5))])
    plan = c.use("workouts/preview", draft)
    assert plan["stage"] == "dates" and len(plan["shared"]) == 1
    draft["logged_on"] = "2024-04-25"
    plan = c.use("workouts/preview", draft)
    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(lambda _: c.request("workouts/save", dict(draft=draft, token=plan["token"],
                         submission_id=str(uuid4())), c.cookie, account=c.name, status=(200, 409)), range(2)))
    assert results == [200, 409] and len(c.records("2024-04-25")) == 1
    print("Ride pairs, corrected collisions, reordered upload and simultaneous saves passed", flush=True)


def blocks(c, sql):
    session = "2024-0{} {}\nDumbbell curl ({}lb)\nReps: 10"
    prefix = [session.format(f"8-0{day}", "Block 1", day) for day in (1, 3)]
    more = [session.format(f"8-0{day}", "Block 1", day) for day in (5, 7)]

    def saved():
        return sorted((b["name"], b["starts_on"], b["ends_on"]) for b in c.use("periods")["blocks"] if b["name"].startswith("Block"))
    c.load("\n".join(prefix), block="create", exercise="create")
    r = c.start("\n".join(prefix + more))
    assert (r["totals"]["unchanged"], r["totals"]["new"]) == (2, 2) and "block" not in codes(r), codes(r)
    c.save(c.matched(r))
    assert saved() == [("Block 1", "2024-08-01", None)]

    # Declining the proposed closure leaves both blocks open and assigns the new session explicitly.
    following = session.format("8-20", "Block 2", 9)
    c.load(following, block="create", closure="skip")
    assert saved() == [("Block 1", "2024-08-01", None), ("Block 2", "2024-08-20", None)]
    overlap = c.matched(c.start(session.format("8-22", "Practice", 9)))
    assert codes(overlap) == ["block"] and len(overlap["questions"][0]["choices"]) == 4
    c.save(c.matched(overlap, block="unassign"))
    assert c.workout("2024-08-22")["block_id"] is None

    # Two paused reviews propose to close the same blocks. Only the first can commit its plan.
    def new_block(name, day):
        r = c.matched(c.start(session.format(day, name, 9)), block="create", closure="close", displaced="none")
        return c.step(r, "summary")
    first, second = new_block("Block 3", "9-01"), new_block("Block 4", "9-05")
    assert len(first["closures"]) == len(second["closures"]) == 2
    c.post(first, "save")
    c.post(second, "save", status=409)
    assert [b[2] for b in saved()] == ["2024-08-31", "2024-08-31", None]
    second = c.use("imports/" + second["id"])
    assert "closure" in codes(second)
    c.save(c.matched(second, closure="close", displaced="none"))
    assert saved()[2:] == [("Block 3", "2024-09-01", "2024-09-04"), ("Block 4", "2024-09-05", None)]

    # A boundary edited in the period form while an import waits is compared again.
    waiting = new_block("Block 5", "9-10")
    current = next(b for b in c.use("periods")["blocks"] if b["name"] == "Block 4")
    draft = dict(id=current["id"], revision=current["revision"], name="Block 4", starts_on="2024-09-05", ends_on="2024-09-12")
    plan = c.use("periods/blocks/preview", draft)
    c.use("periods/blocks/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))
    c.post(waiting, "save", status=409)
    c.post(c.use("imports/" + waiting["id"]), "cancel")
    assert saved()[3] == ("Block 4", "2024-09-05", "2024-09-12")
    print("Cumulative blocks, declined closure and concurrent boundary edits passed", flush=True)


def monthly(c, request, host):
    """A03. An occupied month start keeps its value and the other eleven are added."""
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    text = "Bodyweight 2024 (lb)\n" + "\n".join(f"{name}: {138 + n}" for n, name in enumerate(names))
    mixed = text + "\nMeasurements\n2024-01-14 Arms both 14.125 in\nWorkouts\n2024-01-14 Practice\nRow (20kg)\nReps: 5\nNotes: weight today 150 lb"
    free, occupied = (signup(request, host, name) for name in ("months-free", "months-occupied"))
    occupied.body(kind="bodyweight", logged_on="2024-01-01", weight=dict(value="170", unit="lb"))
    for client, added in ((free, 12), (occupied, 11)):
        client = Importer(request, client.name, client.cookie)
        r = client.start(mixed, "bodyweight")
        assert r["totals"]["new"] == added and not r["questions"], r["totals"]
        client.save(r)
        rows = client.records("2024-01-01", "bodyweight", last="2024-12-31")
        assert len(rows) == 12 and not client.records("2024-01-01", last="2024-12-31")
        january, = client.records("2024-01-01", "bodyweight")
        value = client.use("sources/bodyweight/" + january["id"])["values"]["weight"]["value"]
        assert float(value) == (138 if added == 12 else 170)
    print("A03 twelve free and eleven remaining month starts passed", flush=True)


def pending_edit(c):
    """A07. Cancelling an edit keeps the item. Declining it keeps the set out after another upload."""
    text = "2024-10-01 Practice\nBench press (90kgx1)\nReps: 1\nNotes: Also did a 100 kg single."
    saved = c.load(text, exercise="")
    assert codes(saved) == ["extra_set"]
    edited = c.post(saved, "preview", answer(saved, "extra_set", "102.5 kg x 1"))
    assert len(edited["records"][0]["activities"][0]["sets"]) == 2
    assert c.use("imports/" + saved["id"])["questions"] == saved["questions"]
    assert len(c.workout("2024-10-01")["activities"][0]["sets"]) == 1
    c.approve(saved, answer(saved, "extra_set", "skip"))
    again = c.start(text)
    assert again["totals"]["unchanged"] == 1 and not again["questions"]
    c.save(again)
    assert len(c.workout("2024-10-01")["activities"][0]["sets"]) == 1

    # An open block choice and a new exercise without type or muscles leave the performance itself usable.
    text = "2024-10-03 Block 9\nBrand new lift (50lb)\nReps: 10"
    c.period("blocks", "Overlap A", "2024-10-03", "2024-10-04")
    c.period("blocks", "Overlap B", "2024-10-03", "2024-10-04")
    saved = c.save(c.matched(c.start(text)))
    assert codes(saved) == ["block"] and c.workout("2024-10-03")["block_id"] is None
    result = c.ask("training", first="2024-10-03", last="2024-10-03")
    assert result["volume"]["sets"] == 1, result["volume"]
    print("A07 cancelled edit, decline, reupload and deferred membership passed", flush=True)


def approximate_day(c):
    """A04. An approximate date keeps its year and its mark in review, Trends and Chat."""
    r = c.start("12/~24/25 Practice\nHatfield row (60lbx2)\nReps: 8,8\nNotes: Seat on 4")
    row, = r["records"]
    assert (row["logged_on"], row["date_precision"]) == ("2025-12-24", "approximate"), row
    c.save(c.matched(r, date="accept"))
    assert c.workout("2025-12-24")["approximate_date"]
    result = c.ask("training", first="2025-12-01", last="2025-12-31")
    assert [x["approximate_date"] for x in result["workouts"].values()] == [True], result["workouts"]
    reply = ask(c, "How did I set up the Hatfield row last time?", fresh=True)
    cited = [x for line in reply["lines"] for x in line["sources"]]
    assert cited and all(x["date"] == "2025-12-24" and x["approximate"] for x in cited), reply
    print("A04 approximate date through review, Trends and Chat passed", flush=True)


def verify_challenges(request, host, sql, foreign):
    def account(name):
        c = signup(request, host, name)
        return Importer(request, name, c.cookie)
    c, other = account("challenge-alpha"), account("challenge-beta")
    notes_against_results(c)
    pair_inside_a_group(account("challenge-groups"))
    effort_ratings(account("challenge-effort"))
    mistyped_years(account("challenge-years"))
    import_year(account("challenge-import-year"))
    paused = unread_text(c)
    read_failures(c, host)
    paused_defaults(c)
    deleted_copies(c, other)
    rides(c)
    pending_edit(c)
    approximate_day(account("challenge-dates"))
    blocks(account("challenge-blocks"), sql)
    monthly(c, request, host)
    return [c.cookie, paused]


def resume_challenges(request, state):
    cookie, key = state
    c = Importer(request, "challenge-alpha", cookie)
    r = c.use("imports/" + key)
    assert r["position"] == 1 and sorted(codes(r)) == ["set_result", "unrecognized"]
    r = c.answer(r, "set_result", "7")
    saved = c.save(r)
    assert codes(saved) == ["unrecognized"] and "closing paragraph" in saved["records"][0]["excerpt"]
    workout = c.workout("2024-05-10")
    assert "Zercher" in workout["notes"] and loads(workout["activities"][1]) == [(50.0, "kg", 8), (50.0, "kg", 7)]
    assert loads(c.workout("2024-05-11")["activities"][0]) == [(80.0, "kg", 5)] * 2
    assert "Bench press" not in str(saved["passages"])
    print("Corrected, attached, dismissed and bypassed passages after restart passed")
