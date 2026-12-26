"""Synthetic coverage, source alignment and selected-type regression cases."""
from collections import Counter
from datetime import date, timedelta
import unittest

MIXED = """Bodyweight 2024 (lb)
Jan: 172
Feb: 173
2024-01-01 175
Measurements
2024-01-14
Arms both 13.25 in
Chest ~39 in
Legs 45 cm
Nutrition
2024-01-14 150g protein 250g carbs 60g fat
2024-01-15 2200 kcal 0g fat
Workouts
2024-03-14 Practice
Bench press (90kgx1, 82.5Gx4)
Reps: 1,8,8,7,7
Notes: Also did a 100 kg single. Weight today 170 lb
Unclassified fragment
2024-03-14 Bike ride
Time: 24:15
Distance: unknown
"""


# Newest first, dashed fields, no years on most dates, one title year. All values are invented.
GYM_LOG = """*** LIFTING 2024
12/28/23 - ??/??/??

MEASUREMENTS:
* 1/14/24
Arms: 13.5” (both sides)

BODYWEIGHT TRACKING (in pounds, beginning of each month):
JAN: 171.5
FEB: 172.5 (+1.0) [peak weight was ~174 pounds]
————————>>

1/9 (block 2 w2d4-5 @11:31 PM to 1:02 AM)
* BENCH PRESS (190x1, 170x2) / PULLUPS (0)
- Reps: 1/12, 5/11, 4/10
- Notes: fine
* ADDUCTORS (120x2, 110x1) / ABDUCTORS (160)
- Reps: 15/14, 12/11, N/A
- Notes:
* LOW BAR SQUAT (300x1, 260x2)
- Reps: 1, 3, 3
- Notes: top set was a few inches too high
* DEAD ARM HANGS (0)
- Reps: 40s, 35s
- Notes: use the wide handles instead of the narrow ones

1/3 (CARDIO)
* BIKE RIDE (light - moderate)
- Distance: ??? (2 loops around the park)
- Time: 21:30
- Notes: easy

1/2 (offseason w1d2-kinda @~9:15 PM to 10:20 PM)
* BENCH PRESS (90KGx1 (~198lbs), 80KGx1, (~176lbs), 75KGx2paused (~165lbs))
- Reps: 1, 3, 4, 4
- Notes: FORM: elbows in
* CABLE FACEPULLS (30)
- Reps: 15, 15
- Notes: 2x15 with 30x1,
- 25x1
* LEG CURLS (90x2, 80x1)
- Reps: N/A
- Notes: no time
* REVIEW NOTES:
- Things to change: sleep more (at least 8 hours), and eat

12/28/23 (block 1 w9d1)
* ROWS (100)
- Reps: 8, , 7
- Notes:
- [ ]
"""


def verify_previews(request, sql, cookie):
    def counts():
        return sql("SELECT " + ",".join(f"(SELECT count(*) FROM {table})" for table in
                   ("uploads", "workouts", "weigh_ins", "nutrition", "circumferences", "source_occurrences")))
    before = counts()
    for kind, total in zip(("workouts", "nutrition", "bodyweight", "measurements"), (2, 2, 2, 3)):
        payload = dict(kind=kind, text=MIXED)
        result = request("imports/preview", payload, cookie, account="alpha")
        assert len(result["records"]) == total, kind
        coverage = result["coverage"]
        assert sum(coverage["counts"].values()) == coverage["passages"] == len(MIXED.splitlines())
        assert len(result["passages"]) + coverage["counts"]["outside"] == coverage["passages"]
        if kind != "workouts":
            assert "Unclassified fragment" not in str(result)
    request("imports/preview", payload, cookie, account="beta", status=409)
    request("imports/preview", dict(payload, text="x\0y"), cookie, account="alpha", status=400)
    assert before == counts()
    print("All four account-scoped previews reconciled. No live or staging writes.")


class PreviewTests(unittest.TestCase):
    def parse(self, text, kind="workouts", **kw):
        from poweragent.imports.text import parse_text
        out = parse_text(kind, text, **kw)
        counts = out["coverage"]["counts"]
        self.assertEqual(len(out["passages"]) + counts["outside"], sum(counts.values()))
        self.assertEqual(out["coverage"]["lines"], sum(bool(x.strip()) for x in text.splitlines()))
        return out

    def test_tabs(self):
        result = self.parse(MIXED)
        self.assertEqual([q["code"] for q in result["questions"]], ["load_unit", "extra_set", "shared_date"])
        self.assertEqual(result["questions"][0]["proposed"]["unit"], "kg")
        self.assertEqual(result["coverage"]["counts"]["unrecognized"], 1)
        self.assertEqual(len(next(p for p in result["passages"] if "adjacent" in p)["adjacent"]), 2)
        self.assertEqual(result["records"][1]["activities"][0]["duration"]["value"], "1455")
        self.assertEqual([r["weight"]["value"] for r in self.parse(MIXED, "bodyweight")["records"]], ["173", "175"])
        self.assertEqual(len(self.parse(MIXED, "bodyweight", occupied_dates={"2024-02-01"})["records"]), 1)
        a, b = self.parse(MIXED, "nutrition")["records"]
        self.assertEqual((a["estimated_kcal"], b["supplied_kcal"], b["fat_g"]), ("2140", "2200", "0"))
        a, b, c = self.parse(MIXED, "measurements")["records"]
        self.assertEqual(a["readings"][0]["side"], "both")
        self.assertTrue(b["readings"][0]["approximate"])
        self.assertEqual(c["label"], "Legs")

    def test_group_and_attempts(self):
        out = self.parse("""12/~23/24 Block 3 week 4 days 2+3
Superset: Incline press + Pullups
Reps: 5/12, 7/N/A, 11
Deadlift (180kgx1, 190kgx2)
Reps: 1, 0, 0.99
Notes: All sets used straps. Lost grip
Squat (240x1, 200x3)
Reps: 1,2,2
Notes: Top set was high
Curls (12)
Reps: 12, qp,
""")
        record = out["records"][0]
        self.assertEqual(record["days"], [2, 3])
        first, second, deadlift, squat, curls = record["activities"]
        self.assertEqual(second["sets"][1]["original_result"], "N/A")
        self.assertEqual([s["outcome"] for s in deadlift["sets"]], ["completed", "missed", "missed"])
        self.assertTrue(all(s["straps"] for s in deadlift["sets"]))
        self.assertEqual({q["code"] for q in out["questions"]},
                         {"workout_date", "pairing", "set_count", "contradictory_result", "set_result"})
        self.assertTrue(squat["sets"][0]["pending_result"])
        self.assertEqual(curls["sets"][0]["full_reps"], 12)

    def test_units_and_omissions(self):
        out = self.parse("""2024-01-01
Press (120lb, 115)
Reps: 4,4
Row (40)
Reps: 10
Weighted pullups (20)
Reps: 5
Curls (20)
Reps:
Notes:
Finger extensions (fixed)
Reps: 25,25,25,25
""", exercise_units={"row": "kg"}, override="lb")
        a, b, c, d = out["records"][0]["activities"]
        self.assertEqual(b["sets"][0]["load"]["unit"], "kg")
        self.assertEqual(c["sets"][0]["load"]["meaning"], "added")
        self.assertEqual(d["sets"][3]["load"]["kind"], "fixed")
        self.assertEqual(out["coverage"]["counts"]["omitted"], 3)

    def test_gym_log(self):
        out = self.parse(GYM_LOG)
        first, ride, second, oldest = out["records"]
        self.assertEqual([r["logged_on"] for r in out["records"]],
                         ["2024-01-09", "2024-01-03", "2024-01-02", "2023-12-28"])
        self.assertEqual([bool(r.get("year_inferred")) for r in out["records"]], [True, True, True, False])
        self.assertEqual([(r["label"], r["block_label"], r["week"], r["days"]) for r in out["records"]],
                         [("w2d4-5", "block 2", 2, [4, 5]), ("CARDIO", None, None, []),
                          ("w1d2-kinda", "offseason", 1, [2]), ("w9d1", "block 1", 9, [1])])
        self.assertEqual((first["start_time"], first["end_time"]), ("11:31 PM", "1:02 AM"))
        self.assertNotIn("start_time", second)

        def loads(activity):
            return [s["load"].get("value") for s in activity["sets"]]
        bench, pullups, adductors, abductors, squat, hang = first["activities"]
        self.assertEqual((bench["label"], loads(bench)), ("BENCH PRESS", ["190", "170", "170"]))
        self.assertEqual((pullups["label"], loads(pullups)), ("PULLUPS", ["0"] * 3))
        self.assertEqual({s["load"]["meaning"] for s in pullups["sets"]}, {"added"})
        self.assertEqual([s["full_reps"] for s in pullups["sets"]], [12, 11, 10])
        self.assertEqual((loads(adductors), loads(abductors)), (["120", "120"], ["160", "160"]))
        self.assertEqual([bool(s.get("pending_result")) for s in squat["sets"]], [True, False, False])
        self.assertEqual([s["duration"]["value"] for s in hang["sets"]], ["40", "35"])
        self.assertFalse(any(s.get("full_reps") for s in hang["sets"]))

        bike, = ride["activities"]
        self.assertEqual((bike["label"], bike["duration"]["value"], bike["distance"]), ("BIKE RIDE", "1290", None))
        self.assertIn("2 loops", bike["notes"])
        self.assertIn("light - moderate", bike["notes"])
        heavy, paused, *_ = second["activities"]
        self.assertEqual((heavy["label"], loads(heavy)), ("BENCH PRESS", ["90", "80"]))
        self.assertEqual((paused["label"], loads(paused)), ("BENCH PRESS · paused", ["75", "75"]))
        self.assertEqual(Counter(q["code"] for q in out["questions"]), {
            "load_unit": 2, "pairing": 1, "contradictory_result": 1, "continuation": 1})
        self.assertEqual([p["excerpt"][:8] for p in out["passages"] if p["disposition"] == "unrecognized"],
                         ["* REVIEW", "- Things"])
        self.assertEqual([r["weight"]["value"] for r in self.parse(GYM_LOG, "bodyweight")["records"]], ["171.5", "172.5"])
        reading, = self.parse(GYM_LOG, "measurements")["records"]
        self.assertEqual((reading["logged_on"], reading["readings"][0]["unit"]), ("2024-01-14", "in"))

    def test_a_pair_inside_a_superset(self):
        """One group keeps its written order. It was split into two before, and the save was refused."""
        out = self.parse("""2024-05-01 Practice
Superset:
Bench press (100 lb)
Reps: 5,5
Curl (50 lb) + Pushdown (60 lb)
Reps: 10/12, 9/11
Lateral raise (20 lb)
Reps: 15,15
End superset
Row (90 lb) + Pullover (40 lb)
Reps: 8/9
""")
        activities = out["records"][0]["activities"]
        self.assertEqual([a["label"] for a in activities],
                         ["Bench press", "Curl", "Pushdown", "Lateral raise", "Row", "Pullover"])
        self.assertEqual(len({a["group"] for a in activities[:4]}), 1)
        self.assertEqual(len({a["group"] for a in activities}), 2)
        self.assertEqual({a["group_kind"] for a in activities}, {"superset"})

    def test_unloaded_holds_stay_strength_work(self):
        out = self.parse("2024-05-01 Practice\nPlank\nTime: 1:30, 60 s\nBike\nTime: 24:15")
        plank, bike = out["records"][0]["activities"]
        self.assertEqual((plank["kind"], [s["duration"]["value"] for s in plank["sets"]]), ("exercise", ["90", "60"]))
        self.assertEqual((bike["kind"], out["questions"]), ("cardio", []))

    def test_an_impossible_year_is_asked_about(self):
        for day in ("1/2/202", "2/30/2024", "1/2/1024"):
            out = self.parse(f"{day} Practice\nRow (20 kg)\nReps: 5")
            self.assertEqual((out["records"][0]["logged_on"], out["questions"][0]["code"]), (None, "workout_date"))

    def test_inferred_years(self):
        def years(text):
            return [r["logged_on"] and r["logged_on"][:4] for r in self.parse(text)["records"]]
        def log(*dates):
            return "\n".join(f"{d} (gym)\n* ROWS (100)\n- Reps: 8" for d in dates)
        self.assertEqual(years(log("1/4", "12/30", "12/28/22")), ["2023", "2022", "2022"])
        self.assertEqual(years(log("12/28/22", "12/30", "1/4")), ["2022", "2022", "2023"])
        self.assertEqual(years("Lifting 2023\n" + log("3/9", "3/4")), ["2023", "2023"])
        # No anchor, a crossed New Year, a title that disagrees, a long gap and conflicting neighbors all ask.
        self.assertEqual(years(log("3/9", "3/4")), [None, None])
        self.assertEqual(years("Lifting 2023\n" + log("1/4", "12/30")), [None, None])
        self.assertEqual(years("Lifting 2023\n" + log("3/9", "3/4/21")), [None, "2021"])
        self.assertEqual(years(log("8/20", "1/4/22")), [None, "2022"])
        self.assertEqual(years(log("2/1/21", "3/1", "4/1/23")), ["2021", None, "2023"])
        ahead = date.today() + timedelta(days=9)
        self.assertEqual(years(log(f"{ahead.month}/{ahead.day}", date.today().strftime("%m/%d/%Y")))[0], None)

    def test_import_year(self):
        def read(text, kind="workouts", year=2023):
            return [(r["logged_on"], bool(r.get("year_from_import"))) for r in self.parse(text, kind, import_year=year)["records"]]
        def log(*dates):
            return "\n".join(f"{d} (gym)\n* ROWS (100)\n- Reps: 8" for d in dates)
        # Every date without a year takes it, whatever its neighbors or the title suggest. Typed years stay.
        self.assertEqual(read(log("3/9", "3/4")), [("2023-03-09", True), ("2023-03-04", True)])
        self.assertEqual(read("Lifting 2022\n" + log("1/4", "12/30", "12/28/22")),
                         [("2023-01-04", True), ("2023-12-30", True), ("2022-12-28", False)])
        self.assertEqual(read("Workouts\n2022\n" + log("3/9")), [("2022-03-09", False)])
        for kind, value in (("nutrition", "150g protein 250g carbs 60g fat"), ("bodyweight", "171 lb"), ("measurements", "Chest 39 in")):
            self.assertEqual(read(f"Mar 9: {value}\nMar 8, 2022: {value}\n3/7\n{value}", kind),
                             [("2023-03-09", True), ("2022-03-08", False), ("2023-03-07", True)])
        self.assertEqual(read("Bodyweight\nJAN: 171 lb\nFEB 2022: 172 lb", "bodyweight"),
                         [("2023-01-01", True), ("2022-02-01", False)])
        self.assertEqual(read("Bodyweight\nMar 9: 171 lb", "bodyweight", None), [(None, False)])
        # An impossible day, a mistyped year and a future date are still questioned.
        self.assertEqual(read(log("2/29", "3/4/0202")), [(None, False), (None, False)])
        ahead = date.today() + timedelta(days=9)
        out = self.parse(log(f"{ahead.month}/{ahead.day}"), import_year=ahead.year)
        self.assertEqual((out["records"][0]["date_check"]["reason"], out["import_year"]), ("future", ahead.year))
        self.assertEqual([q["code"] for q in out["questions"]], ["workout_date"])

    def test_a_label_before_its_date(self):
        text = """Bodyweight Jan 1, 2024: 171 lb
Measurements 2024-01-14: Arms 13 in
Nutrition 2024-01-15: 150g protein 250g carbs 60g fat

2024-05-06 Practice
Bench press (100 lb x1)
Reps: 5
Bodyweight Jan 1, 2024: a note inside the workout
"""
        out = self.parse(text)
        self.assertEqual((len(out["records"]), out["questions"]), (1, []))
        for kind, day in (("bodyweight", "2024-01-01"), ("measurements", "2024-01-14"), ("nutrition", "2024-01-15")):
            record, = self.parse(text, kind)["records"]
            self.assertEqual(record["logged_on"], day)

    def test_text_the_parser_cannot_read(self):
        out = self.parse("""2024-05-06 Practice
Press de banca (80kg)
Repeticiones: 5,5
Notas: codo un poco raro
Sentadilla (100kg)
Reps: 5,5
Notes: me sentí cansado, but moved well
Row (40)
Curl: 20
Reps: 9
Bench: 100
Squat: 140
""")
        self.assertEqual([p["excerpt"] for p in out["passages"] if p["disposition"] == "unrecognized"],
                         ["Press de banca (80kg)", "Repeticiones: 5,5", "Notas: codo un poco raro"])
        squat, curl = out["records"][0]["activities"]
        self.assertEqual((squat["notes"], len(squat["sets"])), ("me sentí cansado, but moved well", 2))
        self.assertEqual((curl["label"], curl["sets"][0]["full_reps"]), ("Curl", 9))
        # Headings alone still hold no exercise.
        self.assertEqual([p["excerpt"] for p in out["passages"] if p["disposition"] == "omitted"],
                         ["Row (40)", "Bench: 100", "Squat: 140"])

    def test_proposed_corrections(self):
        def ask(line, sets="38.5x3", reps="15,14,12"):
            out = self.parse(f"2024-05-06 Practice\nFace pulls ({sets})\nReps: {reps}\nNotes: fine\n{line}")
            self.assertEqual(len(out["records"][0]["activities"][0]["sets"]), 3)
            q, = out["questions"]
            self.assertEqual(q["code"], "continuation")
            return q["target"] and q["target"]["position"], q["proposed"]
        for line, position, proposed in (
                ("33x1", 3, {"load": "33"}), ("third set was really 33", 3, {"load": "33"}),
                ("2nd set was 15 kg", 2, {"load": "15", "unit": "kg"}), ("last set was at 33 lb.", 3, {"load": "33", "unit": "lb"}),
                # Reps, ratings, several sets or a set that isn't listed give no load to propose.
                ("third set was 12", None, None), ("third set was 10 reps", None, None),
                ("33x2", None, None), ("fifth set was 33", None, None), ("last set felt slow", None, None)):
            with self.subTest(line):
                self.assertEqual(ask(line), (position, proposed))

        def substitute(note):
            out = self.parse(f"2024-05-06 Practice\nPec deck (60x2)\nReps: 12,12\nNotes: {note}")
            return [(q["code"], q["proposed"]) for q in out["questions"]]
        self.assertEqual(substitute("used a different machine, 20 kg for 10 and 9"),
                         [("substitution", {"load": "20", "unit": "kg", "reps": "10, 9"})])
        self.assertEqual(substitute("used a different machine"), [("substitution", None)])
        self.assertEqual(substitute("elbows out instead of tucked, 20 kg for 10 last time"), [])

    def test_selected_tab_names_a_file_without_headings(self):
        def read(kind, text):
            out = self.parse(text, kind)
            return [r["logged_on"] for r in out["records"]], out["coverage"]["counts"]
        days, counts = read("bodyweight", "My log\nJan 1, 2026: 191 lb\n1/8/26 190.4 lb\nJan 15, 2026: forgot\n")
        self.assertEqual((days, counts["unrecognized"], counts["outside"]), (["2026-01-01", "2026-01-08"], 1, 1))
        self.assertEqual(read("nutrition", "Jan 14 2026 2200 kcal\n1/15/26 150g protein 250g carbs 60g fat")[0],
                         ["2026-01-14", "2026-01-15"])
        self.assertEqual(read("measurements", "1/14/26\nArms both 14 in\nChest 40 in\n1/20/26 Waist 33 in")[0],
                         ["2026-01-14", "2026-01-14", "2026-01-20"])
        # A calorie count after a day is a quantity, not a year.
        self.assertEqual(self.parse("Jan 14 2000 kcal", "nutrition")["records"][0]["supplied_kcal"], "2000")
        # A file the tab cannot read still offers another tab, and workouts never become weigh-ins.
        self.assertEqual(read("nutrition", "Jan 1, 2026: 191 lb")[1]["outside"], 1)
        gym = "1/5/26 Practice\nBench (100)\nReps: 5\n1/6/26 171 lb\n1/7/26 Legs\nSquat (200)\nReps: 5\n1/8/26 rest day"
        days, counts = read("bodyweight", gym)
        self.assertEqual((days, counts["outside"], counts["unrecognized"]), (["2026-01-06"], 7, 0))
        # A heading still decides.
        self.assertEqual(read("bodyweight", "Workouts\nJan 1, 2024: 191 lb")[0], [])

    def test_year_suggestions(self):
        def check(*days, kind="workouts", entry="{} Push\nBench (100)\nReps: 5"):
            out = self.parse("\n".join(entry.format(day) for day in days), kind)
            return [(r["logged_on"], (r.get("date_check") or {}).get("reason"), (r.get("date_check") or {}).get("suggested"))
                    for r in out["records"]]
        clear = lambda day: (day, None, None)
        for typed in ("12/5/0202", "0202-12-05", "Dec 5, 0202", "12/5/20226", "Dec 5 20226", "12/5/0026", "202-12-05"):
            with self.subTest(typed):
                self.assertEqual(check("12/1/2025", typed, "12/8/2025"),
                                 [clear("2025-12-01"), (None, "year", "2025-12-05"), clear("2025-12-08")])
        # A valid year that breaks a close run is questioned. A few neighbors can share the mistake.
        self.assertEqual(check("12/1/2025", "12/5/2006", "12/8/2025")[1], ("2006-12-05", "far", "2025-12-05"))
        self.assertEqual(check("12/29/2024", "1/2/2024", "1/4/2024", "1/8/2025")[1:3],
                         [("2024-01-02", "far", "2025-01-02"), ("2024-01-04", "far", "2025-01-04")])
        self.assertEqual(check("12/1/2025", "12/5/2095", "12/8/2025")[1], ("2095-12-05", "future", "2025-12-05"))
        # Ordinary gaps, New Year and old logs stay as written.
        for days in (("1/9/2026", "1/2/2025", "11/4/2024", "5/8/2019"), ("12/30/2024", "1/2/2025"), ("5/8/2006", "5/9/2006")):
            self.assertTrue(all(not reason for _, reason, _ in check(*days)), days)
        # A mistyped year never sets the year of its neighbors.
        self.assertEqual(check("12/1/2025", "12/3", "12/5/0202", "12/6"),
                         [clear("2025-12-01"), clear("2025-12-03"), (None, "year", "2025-12-05"), clear("2025-12-06")])
        self.assertEqual(check("2/30/2025"), [clear(None)])
        # Alone in a file, the latest date it could be is offered.
        today = date.today()
        (_, reason, found), = check(f"{today:%m/%d}/0202")
        self.assertEqual((reason, found), ("year", today.isoformat()))
        self.assertEqual(check("Jan 2, 2025", "Jan 9, 0205", kind="bodyweight", entry="{}: 190 lb")[1], (None, "year", "2025-01-09"))

    def test_ratings(self):
        def ask(note, sets="225x1, 205x3", reps="1,5,5,5", title="Bench press"):
            out = self.parse(f"2024-05-06 Practice\n{title} ({sets})\nReps: {reps}\n{note}")
            rows = [s for a in out["records"][0]["activities"] for s in a["sets"]]
            self.assertFalse(any("rpe" in s or "noted_rpe" in s for s in rows))
            found = []
            for q in out["questions"]:
                self.assertEqual(q["code"], "rpe")
                found.append({f'{r["member"]}.{r["position"]}': r["rpe"] for r in q["ratings"]} if q.get("ratings")
                             else (q["proposed"] or {}).get("rpe"))
            return found
        every = lambda value: {f"1.{n}": value for n in range(1, 5)}
        for note, expected in (
                ("Last set was 1 maybe 2 RIR", [{"1.4": "8–9"}]), ("less than RPE 5 on the 225 single", [{"1.1": "<5"}]),
                ("top set RPE 8.5, backdowns RPE ~7", [{"1.1": "8.5", "1.2": "~7", "1.3": "~7", "1.4": "~7"}]),
                ("Target RPE 8, actual RPE 9 on the top set", [{"1.1": "9"}]), ("at least 2 RIR on all sets", [every("≤8")]),
                ("0 RIR last set", [{"1.4": "10"}]), ("Last set was tough, RPE 9", [{"1.4": "9"}]),
                ("225x1 RPE 8 then 205s at RPE 6", [{"1.1": "8", "1.2": "6", "1.3": "6", "1.4": "6"}]),
                ("RPE 8, 7, 7.5, 9", [{"1.1": "8", "1.2": "7", "1.3": "7.5", "1.4": "9"}]),
                ("last set RPE 8. Last set RPE 9", [{"1.4": "8"}, {"1.4": "9"}]),
                # The sets are unclear, so the rating is not tied to any.
                ("RPE 8", ["8"]), ("RPE 8, 7", [None]),
                # Not a rating of this work.
                ("RPE 11", []), ("RPE 70% of e1RM", []), ("target RPE 7-8", []), ("last week was RPE 8", []),
                ("wasn't RPE 9", []), ("slept 8 hours, 5 sets", [])):
            with self.subTest(note):
                self.assertEqual(ask("Notes: " + note), expected)
        self.assertEqual(ask("RIR: 2, 3, 2-3, N/A"), [{"1.1": "8", "1.2": "7", "1.3": "7–8"}])
        self.assertEqual(ask("last set was 1 maybe 2 RIR"), [{"1.4": "8–9"}])
        self.assertEqual(ask("", reps="1 @8, 5 (2 RIR), 5, 5@RPE 9"), [{"1.1": "8", "1.2": "8", "1.4": "9"}])
        pair = dict(title="Bench (225x2) / Row", sets="100x2", reps="5/8, 5/8")
        self.assertEqual(ask("RPE: 8/7, 9/8", **pair), [{"1.1": "8", "2.1": "7", "1.2": "9", "2.2": "8"}])
        self.assertEqual(ask("Notes: RPE 8 on the last set", **pair), ["8"])
        out = self.parse("2024-05-06 Practice\nBench (100)\nReps: 5 @8\nRPE: 8\nNotes: fine")
        item, = out["records"][0]["activities"]
        self.assertEqual((item["notes"], item["sets"][0]["original_result"], item["sets"][0]["full_reps"]), ("fine\nRPE: 8", "5 @8", 5))

    def test_synthetic_scale(self):
        dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(285)]
        lines = [line for d in dates + dates[:13] for line in (f"{d} Practice", "Row (20kg)", "Reps: 5")]
        out = self.parse("\n".join(lines + ["---"] * (4947 - len(lines))))
        self.assertEqual((len(out["records"]), len(out["questions"]), out["coverage"]["passages"]), (298, 13, 4947))


if __name__ == "__main__":
    unittest.main()
