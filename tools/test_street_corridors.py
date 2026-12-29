# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/street_corridors.py on streets made up here: which streets lie between read junctions, the sample's shares, the long view's line, a
point's place in a picture, and what counts as a lane over a kerb.

    python -P -E tools/test_street_corridors.py
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_corridors as sc  # noqa: E402


def line(*pts):
    return np.asarray(pts, float)


class Between(unittest.TestCase):
    # 1 and 4 are read junctions: 1-2-3-4 a street, 3-5-6 a street that ends nowhere
    E = {10: (1, 2, line((0, 0), (40, 0))), 11: (2, 3, line((40, 0), (80, 0))), 12: (3, 4, line((80, 0), (120, 0))),
         13: (3, 5, line((80, 0), (80, 50))), 14: (5, 6, line((80, 50), (80, 90)))}

    def test_what_ends_nowhere_falls_off(self):
        self.assertEqual(sorted(sc.between(self.E, {1, 4})), [10, 11, 12])

    def test_a_read_end_holds_it(self):
        self.assertEqual(sorted(sc.between(self.E, {1, 4, 6})), [10, 11, 12, 13, 14])

    def test_no_section_runs_through_a_read_junction(self):
        ids = lambda stops: sorted(sorted(c[0]) for c in sc.sr.chains(sc.cut_at({k: self.E[k] for k in (10, 11, 12)}, stops)))   # noqa: E731
        self.assertEqual(ids({1, 4}), [[10, 11, 12]])
        self.assertEqual(ids({1, 3, 4}), [[10, 11], [12]])


class Sample(unittest.TestCase):
    def doc(self):
        return {"pictures": [{"n": 6001 + i, "class": "tertiary" if i % 4 else "primary"} for i in range(400)]}

    def test_each_class_has_its_share(self):
        self.assertEqual(sc.shares({"a": 300, "b": 100}, 100), {"a": 75, "b": 25})
        self.assertEqual(sum(sc.shares({"a": 1, "b": 1, "c": 1}, 100).values()), 100)
        got = sc.drawn(self.doc(), 40, 7)["pictures"]
        self.assertEqual([sum(p["class"] == k for p in got) for k in ("primary", "tertiary")], [10, 30])

    def test_the_seed_draws_the_same(self):
        self.assertEqual(sc.drawn(self.doc(), 40, 7), sc.drawn(self.doc(), 40, 7))
        self.assertNotEqual(sc.drawn(self.doc(), 40, 7), sc.drawn(self.doc(), 40, 8))


class Streets(unittest.TestCase):
    def test_a_class_s_sections_by_street(self):
        pics = [{"n": 1, "class": "primary", "line": [[0, 0], [50, 0]]}, {"n": 2, "class": "primary", "line": [[50, 0], [90, 0]]},
                {"n": 3, "class": "tertiary", "line": [[90, 0], [120, 0]]}, {"n": 4, "class": "secondary", "line": [[300, 0], [340, 0]]}]
        got = sc.of_classes({"flight": "leafoff", "pictures": pics}, ("primary", "secondary"))["pictures"]
        self.assertEqual([(p["n"], p["new"]) for p in got], [(1, True), (2, False), (4, True)])


class Lines(unittest.TestCase):
    def test_the_long_view_goes_on_along_the_next_section(self):
        a = {"n": 1, "line": [[0, 0], [25, 0], [50, 0]]}
        b = {"n": 2, "line": [[90, 30], [70, 10], [50, 0]]}      # (drawn the other way round)
        got, before = sc.onward([a, b], a, far=30)
        self.assertGreaterEqual(before, 30)
        self.assertTrue((got == (70, 10)).all(axis=1).any())
        self.assertLess(got[0][0], -29)

    def test_a_point_in_the_picture(self):
        y, x, way = sc.place([[0, 0], [10, 0], [20, 0]], (12, -3))
        self.assertEqual((round(y, 6), round(x, 6), way.tolist()), (12, 3, [1, 0]))
        y, x, _ = sc.place([[0, 0], [10, 0], [20, 0]], (24, 2))
        self.assertEqual((round(y, 6), round(x, 6)), (24, -2))


class Strays(unittest.TestCase):
    MINE = [["parking", 0, -5, -3, "cars"], ["drive", -1, -3, 0, "paint"], ["drive", 1, 0, 3, "paint"]]

    def test_lanes_as_read_stray_nowhere(self):
        self.assertEqual(sc.strays(self.MINE, self.MINE)["any"], 0)

    def test_a_lane_on_parked_cars_and_one_past_the_kerb(self):
        got = sc.strays(self.MINE, [("drive", -1, -4, 0), ("drive", 1, 0.4, 3.6)])
        self.assertEqual((got["lanes"], got["parked cars"], got["the kerb"], got["any"]), (2, 1, 1, 2))

    def test_the_picture_s_side_is_no_kerb(self):
        cut = [["drive", 1, 10, 18, "cut"]]
        self.assertEqual(sc.strays(cut, [("drive", 1, 12, 20)])["any"], 0)


class Survey(unittest.TestCase):
    def test_a_lane_partly_off_the_road_and_one_the_survey_does_not_know(self):
        road = np.array([True] * 24 + [False] * 6)
        self.assertAlmostEqual(sc.off_the_road(road), 0.6)
        self.assertIsNone(sc.off_the_road(np.array([True] * 5 + [False] * 25)))


class Table(unittest.TestCase):
    def test_by_attribute(self):
        rows = [(1, 5, None, f, [], []) for f in ({}, {"width": "0.7 m"}, {"lane count": "x"}, {"parking extra": "1"})]
        n = sc.tally(rows)
        self.assertEqual((n["rows"], n["right"], n["same lanes"], n["parking"], n["lanes, bus, cycle and parking"]), (4, 1, 3, 3, 2))

    def test_works_are_two_readers_word(self):
        r = {"A": {1: {"works": 1}, 2: {"works": 1}}, "B": {1: {"works": 1}, 2: {"works": 0}}}
        self.assertEqual(sc.in_works(None, r), {1})


if __name__ == "__main__":
    unittest.main()
