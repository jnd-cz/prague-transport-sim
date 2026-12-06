# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram heads where they stand (tools/city_heads.py, #1035): python -P -E tools/test_city_heads.py.

Made-up points in metres round a head on a straight track along x: the pole in the window, the right side first;
the crossings a head guards along a route to past its junction's middle; an answer made a fact, kept or against."""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_heads as ch  # noqa: E402


def tree(pts):
    P = np.asarray(pts, float).reshape(-1, 2)
    return P, [("signal", f"p{i}") for i in range(len(P))], shapely.STRtree(shapely.points(P))


class Net:
    """Straight edges along x, each 200 m."""
    length = [200.0, 200.0, 200.0]

    def at(self, e, m):
        return (200.0 * e + m, 0.0)

    def heading(self, e, m):
        return (1.0, 0.0)


class Pole(unittest.TestCase):
    def test_the_right_side_first_in_the_window(self):
        # (the tram at (0, 0) runs +x: its right is -y; a point 4 m past it 3 m right, one 2 m past 3 m left)
        P, ids, t = tree([(4, -3), (2, 3)])
        i, along, lat, side = ch.pole_of(0, 0, 1, 0, P, ids, t)
        self.assertEqual((ids[i][1], round(along, 1), round(lat, 1), side), ("p0", 4.0, 3.0, 1))
        # (only the left one: taken there)
        P, ids, t = tree([(2, 3)])
        self.assertEqual(ch.pole_of(0, 0, 1, 0, P, ids, t)[3], -1)

    def test_outside_the_window_none(self):
        # (on the track itself, 20 m past, 10 m out, 8 m behind)
        P, ids, t = tree([(3, 0.2), (20, -3), (4, -10), (-8, -3)])
        self.assertIsNone(ch.pole_of(0, 0, 1, 0, P, ids, t))


class Guards(unittest.TestCase):
    def test_the_crossings_ahead_to_past_the_junctions_middle(self):
        # (the head at edge 0 m 150 running +; the route on over edges 0 and 1; the junction's middle at edge 1 m 10:
        # it guards the crossings from 150 on to 25 m past that, on both edges; not one behind it nor one far on)
        rec = {"at": [0, 150.0], "dir": 1, "cross": [1, 10.0]}
        routes_on = {(0, 1): [[(0, 1, 0.0, 200.0), (1, 1, 0.0, 200.0), (2, 1, 0.0, 200.0)]]}
        crossings_on = {0: [(140.0, 0), (160.0, 1), (195.0, 2)], 1: [(20.0, 3), (34.0, 4), (80.0, 5)]}
        got = ch.guarded(rec, Net(), routes_on, crossings_on)
        self.assertEqual(sorted((k, round(v)) for k, v in got.items()), [(1, 10), (2, 45), (3, 70), (4, 84)])
        # (no route through it: along its own edge, GUARD_NONE m: the one 10 m on, not the one 45 m on)
        got = ch.guarded({"at": [0, 150.0], "dir": 1}, Net(), {}, crossings_on)
        self.assertEqual(sorted(got), [1])


class Answers(unittest.TestCase):
    def setUp(self):
        self.res = {"net": Net(), "heads": [{"id": "5@0+", "at": [0, 100.0], "dir": 1}]}
        self.card = {"id": "5@0+", "node": 5, "edge": 0, "dir": 1, "toward": [1.0, 0.0], "x": 100.0, "y": 0.0,
                     "class": "survey", "pole": [104.0, -3.0], "options": [ch.RIGHT, ch.ELSE, ch.NONE_HERE, ch.UNSURE]}

    def test_an_answer_is_a_fact_kept_or_against_its_rule(self):
        f = ch.fact(self.card, {"v": ch.RIGHT}, "2026-12-06", self.res)
        self.assertEqual((f["pole"], f["head"], f["kept"], f["class"]), ([104.0, -3.0], True, True, "pole:survey"))
        f = ch.fact(self.card, {"v": ch.ELSE, "px": 90.0, "py": 6.0}, "d", self.res)
        self.assertEqual((f["pole"], f["kept"]), ([90.0, 6.0], False))
        f = ch.fact(self.card, {"v": ch.NONE_HERE}, "d", self.res)
        self.assertEqual((f["head"], f["kept"], "pole" in f), (False, False, False))
        self.assertEqual(ch.fact(self.card, {"v": ch.ELSE}, "d", self.res), "its head was not placed")
        self.assertEqual(ch.fact(self.card, {"v": ch.UNSURE}, "d", self.res), "unsure")
        # (a head of no known pole placed in the window keeps its class's rule: a pole of its own there)
        none = {**self.card, "class": "none", "options": [ch.ELSE, ch.NONE_HERE, ch.UNSURE]}
        del none["pole"]
        self.assertTrue(ch.fact(none, {"v": ch.ELSE, "px": 106.0, "py": -2.5}, "d", self.res)["kept"])
        self.assertFalse(ch.fact(none, {"v": ch.ELSE, "px": 140.0, "py": -2.5}, "d", self.res)["kept"])
        self.assertEqual(ch.verdicts({"tramSignals": {"facts": [f, {"id": "x", "class": "mapped", "head": True}]}}),
                         {"5@0+": False})


if __name__ == "__main__":
    unittest.main(verbosity=2)
