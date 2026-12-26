"""Synthetic A11–A12 calculations. Run with PYTHONPATH=backend python3 tests/training_math_checks.py.

Expected values are written by hand or recomputed here with decimal arithmetic. None of
them come from the module under test.
"""
from datetime import date, timedelta
from decimal import Decimal, getcontext
from fractions import Fraction as F
from itertools import count
import random
import unittest

from poweragent.analytics import training_math as tm

getcontext().prec = 40
ids = count(1)
KG = Decimal("0.45359237")


def make(day="2026-06-01", load=None, reps=None, *, unit="lb", meaning="total", role="competition", workout=None,
         primary=(), secondary=(), rpe=None, exercise="lift", **fields):
    """One saved row, shaped like the query result. RPE is (value, kind, upper)."""
    day = date.fromisoformat(day)
    value, kind, upper = rpe or (None, None, None)
    reported = None if reps is None else Decimal(str(reps))
    row = dict(
        id=next(ids), workout_id=workout or f"w{day}", exercise_id=exercise, kind="exercise", logged_on=day,
        approximate_date=False, notes=None, activity_notes=None, purpose=None, execution_side=None,
        resistance="unknown" if load is None else "weight", setting=None, setting_kind=None,
        load=None if load is None else Decimal(str(load)), load_unit=unit, load_meaning=meaning if load is not None else None,
        approximate_load=False, reported_reps=reported, full_reps=None if reps is None else int(reported),
        partial=None if reps is None else reported != int(reported), missed=None, outcome=None,
        duration_seconds=None, approximate_duration=False, distance=None, distance_unit=None, approximate_distance=False,
        straps=None, belt=None, elbow_wraps=None, rpe=None if value is None else Decimal(str(value)), rpe_kind=kind,
        rpe_end=None if upper is None else Decimal(str(upper)), rpe_input=None if value is None else str(value))
    assert fields.keys() <= row.keys()
    settings = {"type": role, "muscles": {"primary": list(primary), "secondary": list(secondary)}, "links": set()}
    return tm.prepare({**row, **fields}, settings)


def exact(value):
    return value, "exact", None


def missed(day, load, **fields):
    return make(day, load, 0, missed=True, outcome="missed", **fields)


def e1rm(series, row):
    result, reason = series(row)
    return result["value"] if result else reason


def near(value, expected, places=1):
    return round(float(value), places) == expected


class Estimates(unittest.TestCase):
    def test_a12_reference(self):
        row = make(load=225, reps=5, rpe=exact(8))
        adjusted = tm.adjusted(row)[0]
        self.assertEqual((adjusted["count"], adjusted["formula"], adjusted["value"]), (7, "brzycki", 270))
        plain = tm.unadjusted(row)[0]
        self.assertEqual((plain["count"], plain["formula"], plain["value"]), (5, "epley", F(525, 2)))
        volume = tm.volume([row])
        self.assertEqual((volume["full_reps"], volume["load_volume"][0]["value"]), (5, 1125))

    def test_effort_alone_changes_only_the_adjusted_series(self):
        expected = {None: "effort_missing", exact(10): F(525, 2), exact("9.5"): F(1065, 4), exact(9): F(225 * 36, 31),
                    exact(5): 300, exact("4.9"): "adjusted_reps_above_ten", exact(0): "adjusted_reps_above_ten",
                    (8, "approximate", None): "effort_approximate", (5, "<", None): "effort_bounded",
                    (8, "range", 9): "effort_range"}
        for rating, value in expected.items():
            row = make(load=225, reps=5, rpe=rating)
            self.assertEqual(e1rm(tm.adjusted, row), value, rating)
            self.assertEqual(e1rm(tm.unadjusted, row), F(525, 2))
            self.assertEqual(tm.completed_load(row)[0], 225)
            self.assertEqual(tm.volume([row])["load_volume"][0]["value"], 1125)

    def test_formula_boundaries(self):
        for reps, rpe, plain, adjusted in [(9, 9, 289.3, 300.0), (9, 8, 289.3, None), (11, 10, None, None),
                                           (2, 10, 240.0, 240.0), (6, 10, 261.3, 261.3), (10, 10, 300.0, 300.0)]:
            row = make(load=225, reps=reps, rpe=exact(rpe))
            for series, wanted in ((tm.unadjusted, plain), (tm.adjusted, adjusted)):
                result = series(row)[0]
                self.assertTrue(result is None if wanted is None else near(result["value"], wanted), (reps, rpe))
            self.assertEqual(tm.volume([row])["full_reps"], reps)
        self.assertGreater(tm.estimate(F(225), F(5))["value"], tm.estimate(F(225), F(6))["value"])

    def test_estimates_never_rise_to_an_observed_single(self):
        rows = [make(load=405, reps=1), make(load=315, reps=5)]
        self.assertEqual(tm.best(rows, tm.MEASURES["heaviest_single"])["value"], 405)
        self.assertEqual(tm.best(rows, tm.MEASURES["unadjusted_e1rm"])["value"], F(735, 2))
        self.assertIsNone(tm.best(rows, tm.MEASURES["adjusted_e1rm"]))
        rows[1] = make(load=315, reps=5, rpe=exact(8))
        self.assertEqual(tm.best(rows, tm.MEASURES["adjusted_e1rm"])["value"], 378)
        self.assertEqual(tm.best(rows, tm.MEASURES["unadjusted_e1rm"])["value"], F(735, 2))

    def test_ineligible_sets(self):
        cases = {
            "warmup": make(load=225, reps=5, purpose="warmup"), "contains_partial": make(load=225, reps="5.5"),
            "contains_miss": make(load=225, reps=5, missed=True, outcome="missed"),
            "reps_uncertain": make(load=225, reps=5, full_reps=4),
            "assistance": make(load=30, reps=5, meaning="assistance"), "load_not_total": make(load=45, reps=5, meaning="added"),
            "load_unknown": make(reps=5), "performed_single": make(load=225, reps=1), "zero_load": make(load=0, reps=5),
            "result_unconfirmed": make(load=225, outcome="unknown"),
        }
        for reason, row in cases.items():
            self.assertEqual(tm.unadjusted(row), (None, reason))
            self.assertEqual(tm.adjusted(row), (None, reason))

    def test_random_sets_against_decimal_formulas(self):
        source = random.Random(14)
        for _ in range(3000):
            load, unit = Decimal(source.randrange(200, 6000)) / 10, source.choice(("lb", "kg"))
            reps, rating = source.randint(1, 13), Decimal(source.randrange(0, 101)) / 10
            row = make(load=load, unit=unit, reps=reps, rpe=exact(rating))
            weight = load / KG if unit == "kg" else load
            for series, r in ((tm.unadjusted, Decimal(reps)), (tm.adjusted, reps + 10 - rating)):
                wanted = None
                if 2 <= reps <= 10 and r <= 10:
                    wanted = weight * (1 + r / 30) if r < 6 else weight * 36 / (37 - r)
                found = series(row)[0]
                self.assertEqual(found is None, wanted is None)
                if found:
                    value = Decimal(found["value"].numerator) / found["value"].denominator
                    self.assertLess(abs(value - wanted), Decimal("1e-30"))


class Records(unittest.TestCase):
    first, last = date(2026, 1, 1), date(2026, 12, 24)

    def strength(self, rows, selected=None):
        return tm.strength(rows, rows if selected is None else selected, self.first, self.last)

    def test_rep_and_estimate_records_are_independent(self):
        def bests(*sets):
            rows = [make(f"2026-02-0{i}", load, reps, rpe=exact(10)) for i, (load, reps) in enumerate(sets, 1)]
            series, = self.strength(rows)["series"]
            return series, next(r for r in series["rep_records"]["at_least"] if r["reps"] == 2)
        series, doubles = bests((220, 2), (225, 3))
        self.assertEqual([(e["kind"], e["value"]) for e in doubles["events"]], [("baseline", 220), ("record", 225)])
        self.assertEqual([(e["kind"], round(float(e["value"]), 1)) for e in series["measures"]["adjusted_e1rm"]["events"]],
                         [("baseline", 234.7), ("record", 247.5)])
        series, doubles = bests((220, 2), (215, 4))
        self.assertEqual([e["value"] for e in doubles["events"]], [220])
        self.assertTrue(near(series["measures"]["unadjusted_e1rm"]["overall"]["value"], 243.7))
        exact_doubles = next(r for r in series["rep_records"]["exact"] if r["reps"] == 2)
        self.assertEqual(exact_doubles["overall"]["value"], 220)

    def test_prior_history_ties_and_backfill(self):
        outside = make("2025-03-01", 260, 1)
        rows = [make("2026-02-01", 255, 1), make("2026-03-01", 260, 1), make("2026-04-01", 265, 1), make("2026-04-01", 265, 1)]
        events = tm.record_events(rows, tm.MEASURES["heaviest_single"], self.first, self.last)
        self.assertEqual([e["kind"] for e in events], ["baseline", "record", "record"])
        events = tm.record_events([outside, *rows], tm.MEASURES["heaviest_single"], self.first, self.last)
        self.assertEqual([(e["kind"], e["value"], len(e["set_ids"])) for e in events], [("tie", 260, 1), ("record", 265, 2)])
        self.assertEqual(events[1]["increase"], 5)

    def test_equal_loads_tie_across_units_and_scales(self):
        rows = [make("2026-02-01", "100", 1, unit="kg"), make("2026-02-02", "100.000", 1, unit="kg"),
                make("2026-02-03", "45.359237", 1, unit="kg"), make("2026-02-04", 100, 1)]
        top = tm.best(rows, tm.MEASURES["heaviest_single"])
        self.assertEqual(top["set_ids"], [rows[0]["id"], rows[1]["id"]])
        self.assertEqual(rows[2]["load_lb"], rows[3]["load_lb"])

    def test_equipment_filters(self):
        rows = [make(load=455, reps=1, straps=True), make(load=445, reps=1, straps=False), make(load=450, reps=1)]
        single = tm.MEASURES["heaviest_single"]
        self.assertEqual(tm.best(rows, single)["value"], 455)
        for wanted, value, reasons in ((False, 445, ["straps_different", "straps_unknown"]), (True, 455, ["straps_different", "straps_unknown"])):
            kept, dropped = tm.select_sets(rows, equipment={"straps": wanted})
            self.assertEqual(tm.best(kept, single)["value"], value)
            self.assertEqual(sorted(reason for _, reason in dropped), reasons)

    def test_conventions_and_sides_stay_separate(self):
        rows = [make(load=0, reps=12, meaning="added"), make(load=45, reps=5, meaning="added"),
                make(load=30, reps=9, meaning="assistance"), make(load=60, reps=8, meaning="per_side", unit="kg"),
                make(load=50, reps=8, execution_side="left"), make(load=55, reps=8, execution_side="right"),
                make(reps=10, resistance="setting", setting="Red ", setting_kind="band"),
                make(reps=12, resistance="setting", setting="red", setting_kind="band"),
                make(reps=25, resistance="fixed")]
        result = self.strength(rows)
        self.assertEqual({(s["convention"], s["side"]): s["measures"]["heaviest_load"]["overall"]["value"]
                          for s in result["series"]},
                         {("added", None): 45, ("per_side", None): 60 / F(str(KG)), ("total", "left"): 50, ("total", "right"): 55})
        self.assertEqual([(o["kind"], o["overall"]["value"]) for o in result["other_resistance"]],
                         [("assistance", 9), ("fixed", 25), ("setting", 12)])

    def test_attempts_and_unknown_results(self):
        rows = [make("2026-12-07", 255, 1), make("2026-12-15", 250, 1), missed("2026-12-15", 265),
                make("2026-12-15", 275, outcome="unknown"), make("2026-06-17", 270, "0.99", missed=True, outcome="missed")]
        self.assertEqual(rows[-1]["full_reps"], 0)
        best = lambda name, chosen=rows: tm.best(chosen, tm.MEASURES[name])["value"]
        self.assertEqual((best("heaviest_single"), best("heaviest_load")), (255, 255))
        self.assertEqual(best("heaviest_attempt", rows[:4]), 265)
        self.assertEqual(best("heaviest_attempt"), 270)
        self.assertEqual(tm.volume(rows)["sets"], 2)


class Annual(unittest.TestCase):
    first, last = date(2025, 12, 25), date(2026, 12, 24)

    def test_rolling_dates(self):
        self.assertEqual(tm.rolling_year(date(2026, 12, 24)), (self.first, self.last))
        self.assertEqual(tm.rolling_year(date(2028, 2, 29))[0], date(2027, 3, 1))

    def lift(self, rows, equipment=None, active=(date.min, date.max)):
        kept, _ = tm.select_sets(rows, equipment=equipment)
        return tm.annual_lift(kept, active, self.first, self.last)

    def check(self, rows, opening, closing, change, peak, peak_dates, latest):
        single = self.lift(rows)["series"]["heaviest_single"]
        self.assertEqual((single["opening"]["best"]["value"], single["closing"]["best"]["value"]), (opening, closing))
        self.assertEqual(single["change"]["difference"], change)
        self.assertEqual((single["peak"]["value"], [str(day) for day in single["peak"]["dates"]]), (peak, peak_dates))
        self.assertEqual((single["latest"]["value"], str(single["latest"]["dates"][0])), (latest, "2026-12-15"))

    def test_a11_reference(self):
        squat = [make("2026-01-01", 315, 1), make("2026-09-18", 405, 1), make("2026-12-01", 390, 1),
                 make("2026-12-08", 405, 1, full_reps=0, partial=True, outcome="partial"),
                 *(make("2026-12-08", 365, 1) for _ in range(3)), make("2026-12-15", 375, 1)]
        bench = [make("2025-12-27", 210, 1), make("2026-09-17", 255, 1), make("2026-12-07", 255, 1),
                 make("2026-12-15", 250, 1), missed("2026-12-15", 265), make("2026-12-15", 275, outcome="unknown")]
        pull = [make("2025-12-29", 160, 1, unit="kg"), make("2026-12-15", 405, 1, straps=True),
                make("2026-12-15", 455, 1, straps=True), missed("2026-12-15", 500), missed("2026-12-15", 500)]
        self.check(squat, 315, 390, 75, 405, ["2026-09-18"], 375)
        self.check(bench, 210, 255, 45, 255, ["2026-09-17", "2026-12-07"], 250)
        change = 455 - F(160) / F("0.45359237")
        self.check(pull, 160 / F("0.45359237"), 455, change, 455, ["2026-12-15"], 455)
        self.assertTrue(near(change, 102.3))
        self.assertEqual(self.lift(squat)["unsuccessful_attempts"], [squat[3]["id"]])
        result = self.lift(pull)
        self.assertEqual(result["equipment_differences"], {"straps": {"opening": [None], "closing": [True]}})
        self.assertEqual(result["heaviest_attempt"]["value"], 500)
        strapless = self.lift(pull, {"straps": False})["series"]["heaviest_single"]
        self.assertEqual(strapless["unavailable"], ["opening", "closing"])
        missing = self.lift(bench[1:])["series"]["heaviest_single"]
        self.assertIsNone(missing["change"])
        self.assertEqual(missing["unavailable"], ["opening"])
        self.assertEqual((missing["opening"]["nearest"]["value"], str(missing["opening"]["nearest"]["dates"][0])),
                         (255, "2026-09-17"))

    def test_window_boundaries(self):
        middle = [make("2026-01-05", 200, 1), make("2026-12-05", 220, 1)]
        for day, side in [("2025-12-24", None), ("2025-12-25", "opening"), ("2026-01-21", "opening"), ("2026-01-22", None),
                          ("2026-11-26", None), ("2026-11-27", "closing"), ("2026-12-24", "closing")]:
            single = self.lift([*middle, make(day, 300, 1)])["series"]["heaviest_single"]
            self.assertEqual((single["opening"]["best"]["value"], single["closing"]["best"]["value"]),
                             (300 if side == "opening" else 200, 300 if side == "closing" else 220), day)
            self.assertEqual(single["peak"]["value"], 220 if day == "2025-12-24" else 300)

    def test_uncertain_dates_and_role_limits(self):
        rows = [make("2026-01-05", 200, 1), make("2025-12-24", 230, 1, approximate_date=True),
                make("2026-01-20", 150, 1, approximate_date=True), make("2026-12-05", 220, 1)]
        questions = self.lift(rows)["series"]["heaviest_single"]["date_questions"]
        self.assertEqual([(q["window"], q["set_id"]) for q in questions], [("opening", rows[1]["id"])])
        limited = self.lift(rows, active=(date(2026, 7, 1), date(2026, 12, 24)))["series"]["heaviest_single"]
        self.assertEqual(limited["unavailable"], ["opening"])

    def test_same_rep_comparison(self):
        rows = [make("2026-01-05", 200, 3), make("2026-01-06", 190, 5), make("2026-12-05", 215, 3)]
        result = self.lift(rows)
        self.assertEqual([(c["reps"], c["change"]["difference"]) for c in result["same_rep_comparisons"]], [(3, 15)])
        self.assertEqual(result["series"]["unadjusted_e1rm"]["opening"]["best"]["value"], F(665, 3))


class Training(unittest.TestCase):
    def test_nov_16_bench(self):
        rows = [make("2026-11-16", load, reps) for load, reps in ((225, 1), (210, 3), (190, 3), (190, 3), (190, 3))]
        result = tm.volume([*rows, make("2026-11-16", 225, 4, purpose="warmup")])
        self.assertEqual((result["sets"], result["full_reps"], result["load_volume"][0]["value"]), (5, 13, 2565))
        self.assertEqual(result["purposes"], {"unlabeled": 5})
        self.assertEqual([(e["reason"], e["count"]) for e in result["excluded"]], [("warmup", 1)])

    def test_muscles_partials_and_load_coverage(self):
        row = make(load=100, reps="8.5", primary=("Quads", "Glutes"), secondary=("Hamstrings",))
        result = tm.volume([row, make(reps=25, resistance="fixed"), make(load=30, reps=5, meaning="assistance"),
                            make(load=10, reps=5, meaning="added"), make(reps=6)])
        self.assertEqual(result["sets"], 5)
        self.assertEqual({m["muscle"]: (m["primary_sets"], m["secondary_sets"]) for m in result["muscles"]},
                         {"Quads": (1, 0), "Glutes": (1, 0), "Hamstrings": (0, 1)})
        self.assertEqual(result["muscles_unclassified"]["sets"], 4)
        self.assertEqual(result["sets_with_partial_work"], [row["id"]])
        self.assertEqual({v["convention"]: (v["value"], v["sets"], v["of_sets"]) for v in result["load_volume"]},
                         {"total": (800, 1, 5), "added": (50, 1, 5)})
        self.assertEqual({e["reason"] for e in result["load_not_counted"]}, {"assistance", "fixed_resistance", "load_unknown"})

    def test_excluded_results(self):
        rows = [missed("2026-06-01", 500), make(load=455, reps="0.99"), make(load=300, outcome="unknown"),
                make(outcome="skipped"), make(load=405, duration_seconds=Decimal(4)),
                make(load=95, reps=6, full_reps=None, partial=True, outcome="partial")]
        result = tm.volume(rows)
        self.assertEqual((result["sets"], result["full_reps"], result["load_volume"]), (0, 0, []))
        self.assertEqual({e["reason"]: e["count"] for e in result["excluded"]}, {
            "unsuccessful_attempt": 1, "partial_only": 1, "result_unconfirmed": 2, "timed_without_reps": 1, "reps_uncertain": 1})

    def test_effort_threshold(self):
        states = {(8, "exact", None): "reported", ("7.9", "exact", None): "below", (8, "range", 9): "reported",
                  (7, "range", 8): "uncertain", (6, "range", 7): "below", (5, "<", None): "below", (8, "<", None): "below",
                  (8, "<=", None): "uncertain", (9, ">", None): "reported", (7, ">=", None): "uncertain",
                  (8, "approximate", None): "uncertain"}
        for rating, expected in states.items():
            self.assertEqual(tm.effort(make(load=1, reps=1, rpe=rating, role="accessory")), expected, rating)
        for role, expected in {"competition": "unknown", "variation": "unknown", None: "unknown", "accessory": "assumed",
                               "hypertrophy": "assumed", "strength": "assumed", "health": "assumed"}.items():
            self.assertEqual(tm.effort(make(load=1, reps=1, role=role)), expected)
        curl = make(load=1, reps=1, role="accessory")
        self.assertEqual(tm.effort(curl, F(9)), "assumed_uncertain")
        self.assertIsNone(curl["rpe"])
        for note, expected in {"RPE 11": "needs_review", "Target RPE 8": "assumed", "target RPE 8, was RPE 7": "needs_review",
                               "Slow lowering": "assumed"}.items():
            self.assertEqual(tm.effort(make(load=1, reps=1, role="accessory", activity_notes=note)), expected, note)

    def test_rolling_year_edges(self):
        self.assertEqual(tm.rolling_year(date(2026, 12, 24)), (date(2025, 12, 25), date(2026, 12, 24)))
        self.assertEqual(tm.rolling_year(date(2024, 2, 29)), (date(2023, 3, 1), date(2024, 2, 29)))
        # A date field reports year 1 while a year is being typed.
        self.assertEqual(tm.rolling_year(date(1, 12, 1)), (date.min, date(1, 12, 1)))

    def test_frequency_and_spans(self):
        rows = [make("2026-03-02", 100, 5, workout="a"), make("2026-03-02", 100, 5, workout="b"),
                missed("2026-03-04", 500, workout="c"), make("2026-03-05", 100, outcome="skipped", workout="d")]
        workouts = {key: dict(block_id="k", week=3, days=days, logged_on=day) for key, days, day in (
            ("a", [4, 5], date(2026, 3, 2)), ("b", [4], date(2026, 3, 2)), ("c", [], date(2026, 3, 4)), ("d", [], date(2026, 3, 5)))}
        result = tm.frequency(rows, workouts, date(2026, 3, 2), date(2026, 3, 8))
        self.assertEqual((result["sessions"], result["training_date_count"], result["program_days"]), (3, 2, 2))
        self.assertEqual(result["attempt_only_dates"], [date(2026, 3, 4)])
        self.assertEqual((result["dates_per_week"], result["sessions_per_week"]), (2, 3))
        self.assertEqual((tm.rate(6, 14), tm.rate(12, 28), tm.rate(1, 0)), (3, 3, None))
        spans = tm.unlogged_spans([date(2026, 1, 1), date(2026, 1, 9)], date(2026, 1, 1), date(2026, 1, 15))
        self.assertEqual([(s["first"], s["last"], s["days"]) for s in spans], [(date(2026, 1, 2), date(2026, 1, 8), 7)])

    def test_timed_work(self):
        ride = lambda day, seconds, **f: make(day, exercise="ride", kind="cardio", duration_seconds=Decimal(seconds), **f)
        rides, = tm.timed_work([ride("2026-07-18", 2070), ride("2026-07-19", 1680)])
        self.assertEqual((rides["seconds"], rides["miles"], rides["seconds_per_mile"]), (3750, None, None))
        mixed, = tm.timed_work([ride("2026-07-18", 1020, distance=Decimal("1.5"), distance_unit="mi"), ride("2026-07-19", 600)])
        self.assertEqual((mixed["seconds"], mixed["miles"], mixed["seconds_per_mile"], mixed["distance_efforts"]), (1620, F(3, 2), 680, 1))
        holds, = tm.timed_work([make(load=405, duration_seconds=Decimal(s)) for s in (10, 7, 4)] +
                               [make(load=365, duration_seconds=Decimal(20))])
        self.assertEqual({e["load"]: e["value"] for e in holds["longest"]}, {405: 10, 365: 20})
        self.assertEqual(tm.volume([make(load=405, duration_seconds=Decimal(4))])["sets"], 0)

    def test_change(self):
        self.assertEqual(tm.change(F(200), F(250)), {"difference": 50, "percent": 25})
        self.assertIsNone(tm.change(F(0), F(5))["percent"])
        self.assertIsNone(tm.change(None, F(5)))


if __name__ == "__main__":
    unittest.main()
