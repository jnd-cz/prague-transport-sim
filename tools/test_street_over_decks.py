# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bench/street_over_decks.py: what counts as a lower road drawn on the surface over it (#1638).

    python -P -E tools/test_street_over_decks.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import street_over_decks as sod  # noqa: E402


class Wrong(unittest.TestCase):
    def test_a_lifted_road_on_a_track(self):
        # (Nádraží Modřany: U Kina's road at 191.5 m, drawn at the tram's 197.0 m)
        self.assertEqual(sod.wrong(197.0, "road", 191.5, [197.0], ["tram"]), "tram")

    def test_a_road_that_stays_below(self):
        self.assertIsNone(sod.wrong(191.5, "road", 191.5, [197.0], ["tram"]))

    def test_the_same_kind_is_no_fault(self):
        self.assertIsNone(sod.wrong(193.2, "road", 187.8, [193.2], ["road"]))
        self.assertIsNone(sod.wrong(193.2, "paved", 187.8, [193.2], ["sidewalk"]))

    def test_nothing_passes_below(self):
        self.assertIsNone(sod.wrong(197.0, "road", 196.9, [197.0], ["paved"]))

    def test_a_bridges_outline_counts_alone(self):
        self.assertIsNone(sod.wrong(197.0, "road", 191.5, [197.0, 197.0], ["deck", "road"]))
        self.assertEqual(sod.wrong(197.0, "road", 191.5, [197.0], ["deck"]), "deck")

    def test_a_track_bed_is_no_road(self):
        self.assertIsNone(sod.wrong(197.0, "", 191.5, [197.0], ["road"]))

    def test_no_lidar_says_nothing(self):
        self.assertIsNone(sod.wrong(197.0, "road", float("nan"), [197.0], ["tram"]))


class Places(unittest.TestCase):
    def test_near_together_far_apart(self):
        got = sod.places([(0.0, 0.0), (10.0, 0.0), (11.0, 0.0), (500.0, 0.0)])
        self.assertEqual([len(p) for p in got], [3, 1])
        self.assertEqual(sod.places([]), [])


if __name__ == "__main__":
    unittest.main()
