# SPDX-License-Identifier: AGPL-3.0-or-later
"""What lies on the ground along the railways (tools/railway_marks.py): the yellow plates, where a fouling point marker is due, and the marker.

    python -P -E tools/test_railway_marks.py
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import railway_marks as M  # noqa: E402
import support_reading as SR  # noqa: E402

QUIET = {"log": lambda *_, **__: None}


def ground(v, *things):
    """A frame's photo: brown ballast with a little grain, and (u, v, wide, high, colour) things on it."""
    a = np.full((v.h, v.w, 3), (96, 84, 74), np.uint8) + np.random.default_rng(1).integers(0, 6, (v.h, v.w, 3), np.uint8)
    for u, w, wide, high, colour in things:
        k = v.scale
        a[int((v.high / 2 - w - high / 2) * k):int((v.high / 2 - w + high / 2) * k), int((u - wide / 2) * k):int((u + wide / 2) * k)] = colour
    return a


class Plates(unittest.TestCase):
    v = SR.View(0.0, 0.0, 1.0, 0.0, 120.0, 34.0, 12)

    def test_yellow(self):
        """A yellow plate is one; a rusty strip along the track, a white slab and a lorry are none."""
        got = M.yellow(ground(self.v, (30, 2, 1.2, 0.8, (230, 190, 90)), (60, 2, 30, 0.8, (130, 90, 60)), (90, 2, 1.2, 0.8, (230, 228, 226)), (50, -10, 6, 3, (230, 190, 90))), self.v)
        self.assertEqual([(round(q[0]), round(q[1])) for q in got], [(30, 2)])
        self.assertAlmostEqual(got[0][2], 0.96, delta=0.2)

    def test_settled(self):
        a, b, lone, small = (30.0, 2.0, 0.9, 40), (33.0, 2.1, 0.9, 40), (70.0, 2.0, 0.9, 40), (90.0, 2.0, 0.15, 40)
        self.assertEqual([(q[0], f, p) for q, f, p in M.settled({"leafoff": [a, b, lone], "summer": []})], [(30.0, "april", True), (33.0, "april", True)])
        self.assertEqual([(q[0], f, p) for q, f, p in M.settled({"leafoff": [lone, small], "summer": [(70.3, 2.0, 0.9, 40), small]})], [(70.0, "both", False)])

    def test_once(self):
        """Two rows' seam shows a plate twice: the row it lies further inside of has it."""
        got = M.once([{"picture": 1001, "row": "a", "at": [10.0, 5.0], "m2": 1.0, "edge": 2.0}, {"picture": 1001, "row": "b", "at": [10.4, 5.1], "m2": 1.0, "edge": 4.0}, {"picture": 1001, "row": "b", "at": [13.0, 5.0], "m2": 0.3, "edge": 7.0}])
        self.assertEqual([(q["row"], q["at"]) for q in got], [("b", [10.4, 5.1]), ("b", [13.0, 5.0])])
        self.assertEqual([q["k"] for q in got], ["plate", "small"])
        self.assertNotIn("edge", got[0])


class Spots(unittest.TestCase):
    """A track along x, and one that leaves it at 0 by 1 in 10, drawn in two ways."""
    lines = [[(-60.0, 0.0), (0.0, 0.0), (200.0, 0.0)], [(0.0, 0.0), (20.0, 2.0)], [(20.0, 2.0), (120.0, 12.0)]]

    def test_due(self):
        got = M.spots(M.Net(self.lines), [(0.0, 0.0)])
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0]["at"][0], 39.3, delta=1)
        self.assertAlmostEqual(got[0]["at"][1], 1.97, delta=0.1)
        self.assertGreater(got[0]["heading"][0], 0.99)                 # (away from the points)

    def test_none(self):
        self.assertEqual(M.spots(M.Net(self.lines[:1]), [(0.0, 0.0)]), [])      # (no turnout)
        self.assertEqual(M.spots(M.Net(self.lines[:2]), [(0.0, 0.0)]), [])      # (it ends before the tracks are apart)

    def test_along(self):
        way = M.Net(self.lines).along(1, 0, 1, 60)
        self.assertGreaterEqual(way.length, 60)
        self.assertAlmostEqual(math.dist((0, 0), way.coords[-1]), way.length, delta=0.1)


class Marker(unittest.TestCase):
    v = SR.View(0.0, 0.0, 1.0, 0.0, *M.SPOT)
    dots = [(12.0, w, 0.25, 0.25, (235, 235, 235)) for w in (-0.45, 0.0, 0.45)]

    def seen(self, april, august):
        return {"leafoff": M.white(ground(self.v, *april), self.v), "summer": M.white(ground(self.v, *august), self.v)}

    def test_dots(self):
        got = M.marker(self.seen(self.dots, self.dots), 24.0)
        self.assertEqual(got[3], "both")
        self.assertLess(math.dist(got[:2], (12.0, 0.0)), 0.3)
        self.assertTrue(M.sure({"score": got[2], "flights": got[3]}))

    def test_one_flight(self):
        got = M.marker(self.seen(self.dots, []), 24.0)
        self.assertEqual(got[3], "april")
        self.assertFalse(M.sure({"score": got[2], "flights": got[3]}))
        self.assertIsNone(M.marker(self.seen([], []), 24.0))

    def test_not_one(self):
        """A rail along the gap, a bar 6 m long across it, and one beside a track are no marker in the gap."""
        for thing in ((12.0, 0.0, 20.0, 0.12, (235, 235, 235)), (12.0, 0.0, 0.25, 6.0, (235, 235, 235)), (12.0, 3.0, 0.25, 1.2, (235, 235, 235))):
            got = M.marker(self.seen([thing], [thing]), 24.0)
            self.assertFalse(got and M.sure({"score": got[2], "flights": got[3]}), thing)


class Readers(unittest.TestCase):
    places = [{"at": [100.0 * i, 0.0], "heading": [1.0, 0.0], "from": 40.0, "points": [100.0 * i - 40, 0.0]} for i in range(4)]
    found = [{"at": [1.0, 0.1], "score": 90.0, "flights": "both"}, {}, {"at": [203.0, 0.1], "score": 20.0, "flights": "both"}, None]

    def test_by_place(self):
        """What is sure stays the photo's; the open ones are the reader's; where nobody could say it is said."""
        made = M.as_pictures(self.places[1:3])
        read = {"V": {7001: {"a": [], "b": [[14.0, 0.2, "dots", "high"], [3.0, -3.1, "dots", "medium"]]}}}
        got = M.by_place(self.places, self.found, made, read)
        self.assertEqual([(q["by"], q["at"]) for q in got], [("photo", [1.0, 0.1]), ("V", None), ("V", [202.0, 0.2]), (None, None)])
        read["V"][7001]["b"] = "hidden"
        self.assertEqual(M.by_place(self.places, self.found, made, read)[2]["by"], None)

    def test_check(self):
        made = M.as_pictures(self.places[:2])
        good = {"n": 7001, "places": {"a": [[12.0, 0.0, "dots", "high"]], "b": "hidden"}}
        self.assertEqual(M.checked({"pictures": [good]}, made, **QUIET), 0)
        for bad in ({"a": []}, {"a": [], "b": [[30.0, 0.0, "dots", "high"]]}, {"a": [], "b": [[12.0, 0.0, "white", "high"]]}, {"a": [], "b": "none"}):
            self.assertEqual(M.checked({"pictures": [{"n": 7001, "places": bad}]}, made, **QUIET), 1, bad)


if __name__ == "__main__":
    unittest.main()
