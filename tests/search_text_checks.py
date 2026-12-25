"""Search wording rules. Run with PYTHONPATH=backend python3 tests/search_text_checks.py."""
import unittest

from poweragent.search import wording


class WordingChecks(unittest.TestCase):
    def test_passages_cover_the_note_and_keep_offsets(self):
        text = ("Synthetic warmup moved well - left knee felt fine, second set slowed down (rested four minutes)\n"
                "Third set was cut short. " + "x" * 230 + " the end of the note")
        spans = wording.passages(text)
        covered = set()
        for start, end in spans:
            self.assertLessEqual(end - start, wording.PASSAGE)
            self.assertEqual(text[start:end], text[start:end].strip())
            covered |= set(range(start, end))
        self.assertTrue(all(text[place].isspace() for place in range(len(text)) if place not in covered))
        self.assertEqual(spans, sorted(set(spans)))
        self.assertEqual(wording.passages("short"), [(0, 5)])
        self.assertEqual(wording.passages(" \n -- "), [])

    def denied(self, text, term):
        start = text.index(term)
        return wording.denied(text, start, start + len(term))

    def test_denials_apply_to_their_own_clause(self):
        for text, term in [
            ("no shoulder pain at all", "pain"), ("wasnt tired today", "tired"), ("I wasn't feeling tired", "tired"),
            ("didn’t have any pain", "pain"), ("never felt fatigued", "fatigued"), ("shoulder was pain-free", "pain"),
            ("no elbow, or knee pain", "pain"), ("zero pain", "pain"),
        ]:
            self.assertTrue(self.denied(text, term), text)
        for text, term in [
            ("no knee issues but shoulder pain", "pain"), ("Did not sleep. Tired all day", "Tired"),
            ("didnt sleep well so tired today", "tired"), ("no warmup, shoulder pain", "pain"),
            ("went in tired", "tired"), ("want less pain", "pain"), ("not only tired", "tired"),
            ("no belt on the warmup sets with that long pause and pain", "pain"),
        ]:
            self.assertFalse(self.denied(text, term), text)

    def test_phrases_and_words_are_separate(self):
        self.assertEqual(wording.parse('“moved  well” bench "no pain"'), (["moved  well", "no pain"], "bench"))
        pattern = wording.phrase_pattern("Didn't move well")
        self.assertTrue(pattern.search("it didn’t\nmove  WELL."))
        self.assertFalse(pattern.search("didn't move wells"))
        self.assertTrue(wording.phrase_pattern("(3).").search("chest pad (3). fine"))

    def test_tiredness_wording(self):
        for text in ("so tired", "almost falling asleep", "worn-out", "Fatigued", "felt run down", "no energy"):
            self.assertTrue(wording.TIREDNESS.search(text), text)
        for text in ("worn sleeves", "good sleep", "entire rep", "retired the shoes", "ran down the block"):
            self.assertFalse(wording.TIREDNESS.search(text), text)

    def test_excerpts_stay_inside_the_note(self):
        text = " ".join(f"word{number}" for number in range(200))
        start = text.index("word150")
        left, right = wording.excerpt(text, start, start + 7)
        self.assertIn("word150", text[left:right])
        self.assertLessEqual(right - left, 300)
        self.assertFalse(text[left:right].startswith(" ") or text[left:right].endswith(" "))
        self.assertEqual(wording.excerpt("short", 0, 5), (0, 5))


if __name__ == "__main__":
    unittest.main()
