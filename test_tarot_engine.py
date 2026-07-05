"""
Stdlib-only tests. Run with: python3 -m unittest test_tarot_engine.py -v

Covers the four things this engine promises to get right:
  1. A fresh deck flattens to exactly 78 cards.
  2. resolve_spread() falls back sanely with no llm_call.
  3. draw() completes even with garbage/duplicate/out-of-range picks.
  4. card_context() grounds all four (arcana x deck-style) combinations
     correctly — in particular, that a pip-style deck drawing a court
     card doesn't produce a broken "traditionally means <empty>" line.
     This one is a regression test: an earlier version of this logic
     (before extraction) shipped exactly this bug.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from tarot_engine import load_tarot_data, flatten_deck, resolve_spread, draw, card_context

DATA_DIR = Path(__file__).parent


class TestTarotEngine(unittest.TestCase):
    def setUp(self):
        self.data = load_tarot_data(DATA_DIR)
        self.flat_deck = flatten_deck(self.data["cards"])
        self.rider_waite = next(d for d in self.data["decks"] if d["id"] == "rider_waite")
        self.marseille = next(d for d in self.data["decks"] if d["id"] == "marseille_antique")

    def test_full_deck_size(self):
        self.assertEqual(len(self.flat_deck), 78)
        majors = [c for c in self.flat_deck if c["arcana"] == "major"]
        minors = [c for c in self.flat_deck if c["arcana"] == "minor"]
        self.assertEqual(len(majors), 22)
        self.assertEqual(len(minors), 56)

    def test_all_major_arcana_have_imagery(self):
        for c in self.flat_deck:
            if c["arcana"] == "major":
                self.assertTrue(c["imagery"].strip(), msg=f"{c['name']} has no imagery")

    def test_resolve_spread_known(self):
        display, positions = resolve_spread(self.data["spreads"], "Celtic Cross")
        self.assertEqual(len(positions), 10)

    def test_resolve_spread_unknown_no_llm_falls_back(self):
        display, positions = resolve_spread(self.data["spreads"], "Something Nobody Wrote Down")
        self.assertEqual(positions, ["Past", "Present", "Future"])

    def test_draw_pads_invalid_picks(self):
        positions = ["A", "B", "C"]
        # Garbage: out of range, duplicate, and too few.
        result = draw(self.flat_deck, positions, picks=[999, 999, -1])
        self.assertEqual(len(result), 3)
        names = {r["name"] for r in result}
        self.assertEqual(len(names), 3)  # no duplicate cards

    def test_card_context_pip_deck_numbered_card(self):
        entry = {
            "position": "1", "name": "Five of Swords", "orientation": "upright",
            "meaning": "conflict", "arcana": "minor", "rank": "Five", "suit": "swords",
            "element": "air", "domain": "intellect, conflict, communication, truth",
        }
        text = card_context(entry, self.marseille, self.data["cards"])
        self.assertIn("Five traditionally means", text)
        self.assertNotIn("traditionally means ;", text)  # no empty clause

    def test_card_context_pip_deck_court_card_not_broken(self):
        """Regression test: a pip-style deck drawing a court card used to
        look up a rank that doesn't exist in number_symbolism and produce
        a sentence with an empty clause. Court cards must always get the
        narrative treatment, never the number_symbolism lookup."""
        entry = {
            "position": "1", "name": "Queen of Cups", "orientation": "upright",
            "meaning": "compassion", "arcana": "minor", "rank": "Queen", "suit": "cups",
            "element": "water", "domain": "emotion, relationships, intuition",
        }
        text = card_context(entry, self.marseille, self.data["cards"])
        self.assertNotIn("traditionally means ;", text)
        self.assertNotIn("traditionally means \n", text)
        self.assertIn("illustrated with a figure", text)

    def test_card_context_illustrated_deck_any_minor(self):
        entry = {
            "position": "1", "name": "Queen of Cups", "orientation": "upright",
            "meaning": "compassion", "arcana": "minor", "rank": "Queen", "suit": "cups",
            "element": "water", "domain": "emotion, relationships, intuition",
        }
        text = card_context(entry, self.rider_waite, self.data["cards"])
        self.assertIn("fully illustrated with a scene", text)

    def test_card_context_major_arcana_includes_imagery(self):
        entry = {
            "position": "1", "name": "The Fool", "orientation": "upright",
            "meaning": "new beginnings", "arcana": "major",
            "imagery": "a traveller stepping toward a cliff's edge",
        }
        text = card_context(entry, self.rider_waite, self.data["cards"])
        self.assertIn("The card shows:", text)
        self.assertIn("cliff's edge", text)


if __name__ == "__main__":
    unittest.main()
