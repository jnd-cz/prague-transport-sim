# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bench/street_over_decks.py: what counts as a lower road drawn on the surface over it (#1638).

    python -P -E tools/test_street_over_decks.py"""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import numpy as np  # noqa: E402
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


class Beside(unittest.TestCase):
    def test_a_street_sunk_under_both_the_survey_and_the_raster(self):
        # (beside Divadelní's passage; an outline on a deck's top over a low street; a raster smeared over the floor)
        self.assertEqual(sod.sunk(np.array([190.1, 189.0, 189.0, 193.0]), np.array([193.2, 193.2, 189.1, 193.2]),
                                  np.array([193.4, 189.1, 193.2, 193.4])).tolist(), [True, False, False, False])
        self.assertFalse(sod.sunk(np.array([190.0]), np.array([np.nan]), np.array([193.0]))[0])
        # (a lane at a wall's foot, where both have the wall and the raster further out the lane: not sunk; raised, a hump)
        on = np.array([[192.0, 189.1, 189.1], [193.2, 193.2, 193.3]])
        self.assertEqual(sod.sunk(np.full(2, 189.1), np.full(2, 192.0), np.full(2, 193.0), on).tolist(), [False, True])
        self.assertEqual(sod.hump(np.array([190.9, 193.2]), np.array([[189.2, 189.1, 189.1], [193.2, 193.2, 193.3]])).tolist(), [True, False])


class Places(unittest.TestCase):
    def test_near_together_far_apart(self):
        got = sod.places([(0.0, 0.0), (10.0, 0.0), (11.0, 0.0), (500.0, 0.0)])
        self.assertEqual([len(p) for p in got], [3, 1])
        self.assertEqual(sod.places([]), [])


class Whole(unittest.TestCase):
    """--places: the street over a passage (#1638)."""

    class Drawn:
        def __init__(self, gap):
            self.gap = gap

        def heights(self, x, y):   # (a passage's floor at 188 under a street at 193, the street missing over `gap`)
            return [[188.0, 193.0] if not self.gap[0] <= v < self.gap[1] else [188.0] for v in x]

    class Decks:
        cls = ["road", "deck"]

        def hits(self, x, y):
            k = [i for i, v in enumerate(x) if -5 <= v <= 5]
            return (sod.np.array(k * 2), sod.np.array([0] * len(k) + [1] * len(k)), sod.np.array([193.0] * len(k) + [190.0] * len(k)))

    PLACE = {"at": [0, 0], "reach": 8, "over": [{"name": "along", "from": [-8, 0], "to": [8, 0]}]}

    def test_a_whole_street_and_one_with_a_gap(self):
        self.assertEqual(sod.whole(self.PLACE, self.Drawn((9, 9)), self.Decks()), ({"along": 0.0}, 0.0, sod.whole(self.PLACE, self.Drawn((9, 9)), self.Decks())[2]))
        steps, m2, seen = sod.whole(self.PLACE, self.Drawn((-1, 1)), self.Decks())
        self.assertAlmostEqual(steps["along"], 5.0)
        self.assertGreater(m2, 25)
        self.assertGreater(seen, m2)
        # (the hairline where the deck meets the ground is no gap)
        self.assertEqual(sod.whole(self.PLACE, self.Drawn((-0.01, 0.01)), self.Decks())[0], {"along": 0.0})

    @unittest.skipUnless(os.path.exists(os.path.join(sod.ROOT, "data", "tiles.json")), "no data/tiles.json")
    def test_the_streets_over_the_citys_passages_are_whole(self):
        self.assertEqual(sod.check_places(log=lambda *a: None), [])

    def test_a_place_with_no_street_and_a_known_gap(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "data"))
            with open(os.path.join(d, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"groundPlaces": {"a": {"at": [0, 0], "reach": 8, "over": []}, "b": self.PLACE},
                           "streetsOverPassages": {"places": {"p": {"at": [0, 0]}}}}, f)
            with open(os.path.join(d, "data", "city.dtm.json"), "w", encoding="utf-8") as f:
                json.dump({"areas": []}, f)
            for hole, seen, known, said in ((0, 9, {}, None), (0, 0, {}, "nothing was checked"), (9, 99, {}, "limit 3"),
                                            (9, 99, {"p": (9, "#1")}, None), (15, 99, {"p": (9, "#1")}, "limit 12"),
                                            (0, 99, {"p": (9, "#1")}, "take it out")):
                got = lambda place, drawn, decks: ({}, 0, 1) if place["over"] else ({}, hole, seen)  # noqa: B023, E731
                with unittest.mock.patch.multiple(sod, ROOT=d, whole=got, Drawn=lambda root: None, KNOWN=known):
                    bad = sod.check_places(d, log=lambda *a: None)
                self.assertEqual(len(bad), int(said is not None), (hole, seen, known, bad))
                self.assertIn(said or "", "".join(bad))

    def test_no_places_is_a_fault(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "data"))
            for truth in ({}, {"groundPlaces": {"a": {"at": [0, 0]}}, "streetsOverPassages": {"places": {"b": {"at": [0, 0]}}}}):
                with open(os.path.join(d, "data", "truth.json"), "w", encoding="utf-8") as f:
                    json.dump(truth, f)
                with unittest.mock.patch.object(sod, "ROOT", d):
                    self.assertIn("nothing was checked", sod.check_places(log=lambda *a: None)[0])


if __name__ == "__main__":
    unittest.main()
