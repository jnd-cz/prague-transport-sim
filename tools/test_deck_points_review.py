# SPDX-License-Identifier: AGPL-3.0-or-later
"""The review set of the survey's points on decks (tools/deck_points_review.py, #1174): python -P -E
tools/test_deck_points_review.py. No data needed."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deck_points_review as R  # noqa: E402
import tile_features as tf  # noqa: E402

SQ = lambda x0, x1, z, l, c: {"l": l, "c": c, "r": [[x0, 0, z], [x1, 0, z], [x1, 40, z], [x0, 40, z]]}   # noqa: E731
POINT = {"id": "manhole:dtmp:1", "kind": "manhole", "group": "cover", "x": 30.0, "y": 20.0, "gz": 200.0, "deck": "road",
         "dz": 210.0, "j": 0, "under": "open"}


class Set(unittest.TestCase):
    def test_a_card_shows_the_point_and_the_decks_outline_and_asks_where_it_lies(self):
        decks = tf.Decks([SQ(20, 60, 210.0, 1, "road")])
        c = R.card(POINT, "open/cover", 12, decks)
        self.assertEqual((c["kind"], c["id"], c["class"], c["options"]), (R.KIND, "manhole:dtmp:1", "open/cover", [R.ON, R.UNDER, R.UNSURE]))
        self.assertEqual((c["marks"][0]["x"], c["marks"][0]["y"], len(c["lines"][0]["pts"])), (30.0, 20.0, 5))
        self.assertIn("10.0 m up", c["info"])
        self.assertIn("12 points", c["info"])

    def test_an_answer_is_a_fact_by_the_points_id(self):
        c = R.card(POINT, "open/cover", 12, tf.Decks([SQ(20, 60, 210.0, 1, "road")]))
        on = R.fact(c, {"v": R.ON}, "2026-12-10")
        self.assertEqual((on["id"], on["on"], on["kept"], on["kind"]), ("manhole:dtmp:1", "deck", True, "manhole"))
        self.assertEqual((R.fact(c, {"v": R.UNDER}, "x")["on"], R.fact(c, {"v": R.UNSURE}, "x")), ("ground", "unsure"))
        self.assertIn("not one of", R.fact(c, {"v": "elsewhere"}, "x"))

    def test_the_verdicts_keep_the_rule_where_the_answer_says_on_the_deck(self):
        truth = {R.SECTION: {"facts": [{"id": "a", "on": "deck"}, {"id": "b", "on": "ground"}, {"id": "z", "on": "deck"}]}}
        self.assertEqual(R.verdicts([{"id": "a"}, {"id": "b"}, {"id": "c"}], truth), {"a": True, "b": False})


if __name__ == "__main__":
    unittest.main()
