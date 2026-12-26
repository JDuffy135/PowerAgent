"""Fixed host dates and synthetic ties for the Chat operator."""
from datetime import date
import unittest

from poweragent.chat.dates import BLOCKS, dates, experiment_window, recent


class Calendar(unittest.TestCase):
    def test_phrases(self):
        anchor = date(2026, 12, 24)
        for phrase, first, last in (
            ("past few days", "2026-12-22", "2026-12-24"),
            ("past few weeks", "2026-12-04", "2026-12-24"),
            ("last week", "2026-12-14", "2026-12-20"),
            ("this week", "2026-12-21", "2026-12-24"),
            ("past three months", "2026-09-25", "2026-12-24"),
            ("this past year", "2025-12-25", "2026-12-24"),
            ("past 12 months", "2025-12-25", "2026-12-24"),
            ("last year", "2025-01-01", "2025-12-31"),
            ("this year", "2026-01-01", "2026-12-24"),
            ("Nov 20–Dec 5, 2026", "2026-11-20", "2026-12-05"),
            ("Dec 15", "2026-12-15", "2026-12-15"),
        ):
            with self.subTest(phrase):
                self.assertEqual(tuple(map(str, dates(phrase, anchor))), (first, last))
        self.assertEqual(dates("past month", date(2024, 3, 31))[0], date(2024, 3, 1))
        self.assertIsNone(dates("program week 3", anchor))

    def test_experiment_window(self):
        discussed, today = date(2026, 12, 5), date(2027, 2, 10)
        jan = dict(starts_on=date(2027, 1, 1), ends_on=date(2027, 1, 31))
        feb = dict(starts_on=date(2027, 2, 1), ends_on=None)
        def window(text, blocks=()):
            return experiment_window(text, discussed, today, blocks)
        self.assertEqual(window("starting Dec 1"), (date(2026, 12, 1), today, None))
        self.assertEqual(window("starting 2027-01-05"), (date(2027, 1, 5), today, None))
        self.assertEqual(window("starting 2026-12-01 through 2026-12-15"),
                         (date(2026, 12, 1), date(2026, 12, 15), None))
        self.assertEqual(window("next block", [feb, jan]), (jan["starts_on"], jan["ends_on"], jan))
        self.assertIsNone(window("next block", [feb, jan, jan.copy()]))
        self.assertIsNone(window("next block"))
        self.assertEqual(window("twice a week"), (date(2026, 12, 6), today, None))

    def test_blocks(self):
        anchor = date(2026, 11, 30)
        blocks = [dict(id=i, starts_on=date(2026, i+5, 16), ends_on=date(2026, i+6, 15)) for i in range(1, 7)]

        def selection(phrase="last few blocks", choice=None):
            chosen, tied, missing = recent(blocks, anchor, BLOCKS.search(phrase), choice)
            return [p["id"] for p in chosen], [p["id"] for p in tied], missing
        self.assertEqual(selection(), ([4, 5, 6], [], 0))
        self.assertEqual(selection("last three completed blocks"), ([3, 4, 5], [], 0))
        self.assertEqual(selection("last completed block"), ([5], [], 0))
        self.assertEqual(selection("last 8 blocks")[2], 2)
        blocks.append(dict(id=7, starts_on=anchor, ends_on=anchor))
        self.assertEqual(selection(), ([], [6, 7], 0))
        self.assertEqual(selection(choice="7"), ([4, 5, 7], [], 0))
        blocks.pop()
        blocks[2]["ends_on"] = blocks[3]["ends_on"]
        self.assertEqual(selection()[1], [3, 4])
        self.assertEqual(selection(choice="4")[0], [4, 5, 6])


if __name__ == "__main__":
    unittest.main()
