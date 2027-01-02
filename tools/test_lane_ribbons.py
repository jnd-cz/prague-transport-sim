# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lanes as ribbons on the orthophoto and their numbers (tools/lane_ribbons.py, #1681): python -P -E tools/test_lane_ribbons.py"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import lane_ribbons as L  # noqa: E402

BOX = [[-5, -50], [5, -50], [5, 50], [-5, 50]]
PLACE = {"slug": "p", "name": "P", "at": [0, 0], "half": 20}
ENDS = 2.0     # m: the half steps at the two or four ends of what is counted


def area(ring, kind="road", level=0):
    return {"c": kind, "l": level, "r": [list(p) for p in ring]}


def lane(x0, x1, ln=0, kind="drive", level=0):
    ys = np.arange(-30, 30.5, 0.5)
    side = lambda x: np.stack([np.full(len(ys), x), ys], axis=1).tolist()   # noqa: E731
    return {"ln": ln, "kind": kind, "dir": 1, "level": level, "on": [0] * len(ys), "left": side(x0), "right": side(x1), "mid": side((x0 + x1) / 2)}


def path(mid, a=0, b=1):
    q = np.asarray(mid, dtype=float)
    n = L.normals(q) * L.CAR_HALF
    return {"list": "connectors", "a": a, "b": b, "kind": "drive", "dir": 1, "level": 0, "mid": q.tolist(), "left": (q - n).tolist(), "right": (q + n).tolist()}


def count(lanes, paths=(), areas=None, **place):
    return L.judge({"build": "x", "lanes": lanes, "paths": list(paths)}, L.Survey(areas or [area(BOX)]), {**PLACE, **place})


class Numbers(unittest.TestCase):
    def test_lanes_that_share_an_edge_on_the_road_have_no_fault(self):
        n = count([lane(-5, 0), lane(0, 5, 1)])
        self.assertAlmostEqual(n["lane edge m"], 160, delta=ENDS)
        self.assertEqual((n["off road m"], n["over a lane m"], n["narrow lanes"]), (0.0, 0.0, 0))

    def test_an_edge_over_the_kerb_is_counted_where_the_survey_knows_the_ground(self):
        walk = area([[5, -50], [9, -50], [9, 50], [5, 50]], "walk")
        self.assertAlmostEqual(count([lane(0, 5.5)], areas=[area(BOX), walk])["off road m"], 40, delta=ENDS)
        self.assertEqual(count([lane(0, 5.5)])["off road m"], 0.0)             # (nothing surveyed there: no verdict)
        self.assertEqual(count([lane(0, 5.1)], areas=[area(BOX), walk])["off road m"], 0.0)   # (within the survey's own error)

    def test_parking_on_the_sidewalk_is_counted_apart(self):
        walk = area([[5, -50], [9, -50], [9, 50], [5, 50]], "walk")
        n = count([lane(3, 6, kind="parking")], areas=[area(BOX), walk])
        self.assertEqual(n["off road m"], 0.0)
        self.assertAlmostEqual(n["parking off road m"], 40, delta=ENDS)

    def test_a_bridge_is_not_off_the_road(self):
        walk, bridge = area([[5, -50], [30, -50], [30, 50], [5, 50]], "walk"), area([[10, -50], [20, -50], [20, 50], [10, 50]], level=1)
        self.assertEqual(count([lane(12, 15)], areas=[area(BOX), walk, bridge])["off road m"], 0.0)
        self.assertGreater(count([lane(12, 15)], areas=[area(BOX), walk])["off road m"], 79)

    def test_lanes_over_each_other_and_narrow_ones(self):
        n = count([lane(-3, 1), lane(0, 2, 1)])
        self.assertEqual(n["narrow lanes"], 1)
        self.assertAlmostEqual(n["over a lane m"], 80, delta=ENDS)
        self.assertAlmostEqual(n["narrow lane m"], 40, delta=ENDS)

    def test_only_the_region_is_counted(self):
        self.assertAlmostEqual(count([lane(-5, 0)], region=[[-9, 0], [9, 0], [9, 10], [-9, 10]])["lane edge m"], 20, delta=ENDS)

    def test_a_path_has_its_radius_and_its_room_to_the_kerb(self):
        t = np.linspace(0, np.pi / 2, 60)
        n = count([lane(-5, 0), lane(0, 5, 1)], [path(np.stack([10 * np.cos(t) - 8, 10 * np.sin(t)], axis=1))])["paths"]["0-1"]
        self.assertAlmostEqual(n["radius m"], 10, delta=0.3)
        self.assertLess(n["room m"], 0)                                       # (it ends 3 m west of the road)
        n = count([lane(-5, 0), lane(0, 5, 1)], [path([[2, v] for v in range(-15, 16)])])["paths"]["0-1"]
        self.assertAlmostEqual(n["room m"], 3 - 0.9, delta=0.02)


class Lanes(unittest.TestCase):
    def test_a_lane_on_the_rails_is_drawn_as_its_strip(self):
        left, right = L.strip_edges([100, 150], [300, 300], ([-50, -50], [250, 250]), [0, 1])
        self.assertEqual((left, right), ([-50, -50], [250, 250]))             # (the second is the strip's, not 0 to 300)
        self.assertEqual(L.strip_edges([100, 150], [300, 300]), ([-50, 0], [250, 300]))


class Places(unittest.TestCase):
    def test_a_street_is_covered_from_end_to_end(self):
        at = np.asarray(L.along([[[0, 0], [300, 0]], [[300, 0], [400, 100]]], 50))
        for q in ([0, 0], [150, 0], [300, 0], [400, 100]):
            self.assertLessEqual(np.abs(at - q).max(axis=1).min(), 50)
        self.assertLess(len(at), 8)

    def test_a_name_becomes_a_file_name(self):
        self.assertEqual(L.slug("Karlovo náměstí / Resslova"), "karlovo-namesti-resslova")

    def test_numbers_alone_come_without_a_photo(self):
        with tempfile.TemporaryDirectory() as d:
            for name, doc in (("places", [PLACE]), ("lanes", {"p": {"build": "x", "lanes": [lane(-5, 0)], "paths": []}})):
                with open(os.path.join(d, name + ".json"), "w", encoding="utf-8") as f:
                    json.dump(doc, f)
            was = L.survey, L.extract
            L.survey, L.extract = lambda: L.Survey([area(BOX)]), lambda path, places: {}
            try:
                L.main(["--places", os.path.join(d, "places.json"), "--lanes", "a=" + os.path.join(d, "lanes.json"), "--numbers", "--out", d])
            finally:
                L.survey, L.extract = was
            with open(os.path.join(d, "numbers.json"), encoding="utf-8") as f:
                self.assertAlmostEqual(json.load(f)["p"]["a"]["lane edge m"], 80, delta=ENDS)
            self.assertFalse([n for n in os.listdir(d) if n.endswith(".jpg")])


if __name__ == "__main__":
    unittest.main()
