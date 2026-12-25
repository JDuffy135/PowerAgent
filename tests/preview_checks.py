"""Synthetic coverage, source alignment and selected-type regression cases."""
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
        from import_text import parse_text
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

    def test_synthetic_scale(self):
        dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(285)]
        lines = [line for d in dates + dates[:13] for line in (f"{d} Practice", "Row (20kg)", "Reps: 5")]
        out = self.parse("\n".join(lines + ["---"] * (4947 - len(lines))))
        self.assertEqual((len(out["records"]), len(out["questions"]), out["coverage"]["passages"]), (298, 13, 4947))


if __name__ == "__main__":
    unittest.main()
