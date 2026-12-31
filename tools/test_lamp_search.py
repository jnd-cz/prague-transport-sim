# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/lamp_search.py: the windows, the records and the two readings of each.  python -P -E tools/test_lamp_search.py"""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import lamp_search as S  # noqa: E402

LEGEND = {"apr": {"way": 10.0, "shade": False}, "aug": {"way": 25.0, "shade": False}}
LAMP = {"at": [2.0, -5.0], "hang": "column", "form": "arm", "family": "street", "ground": "street", "sure": "high", "by": ["foot", "shadow"], "flights": ["apr"],
        "tip": [3.5, 4.0], "on": "apr", "note": ""}


def window(n, at, rings=(), hidden=False):
    return {"n": n, "at": list(at), "set": "lit", "track": 50.0, "source": "way 1", "rings": [list(q) for q in rings], "hidden": hidden}


class Windows(unittest.TestCase):
    def test_every_point_lies_in_a_window(self):
        pts = [(x, 0.4 * x) for x in np.arange(0, 300, 5.0)]
        got = S.cover(pts)
        self.assertTrue(all(any(max(abs(x - a), abs(y - b)) <= S.STEP / 2 for a, b in got) for x, y in pts))
        self.assertLess(len(got), 18)

    def test_a_street_without_lamps(self):
        lines = [("lit", shapely.LineString([(0, 0), (300, 0)]), "way 1"), ("street", shapely.LineString([(0, 500), (40, 500)]), "way 2"),
                 ("street", shapely.LineString([(0, 900), (300, 900)]), "way 3")]
        got = S.bare(lines, [(0, 0), (30, 5)], shapely.LineString([(0, -10), (300, -10)]))
        self.assertEqual(set(got), {"lit"})      # (way 2 is too short, way 3 too far from a track)
        self.assertGreater(min(p[0] for p in got["lit"]), 59)

    def test_where_lamps_went_together(self):
        rows = [{"at": [x, 0], "stands": w} for x, w in ((0, "none"), (20, "none"), (40, "none"), (45, "there"), (500, "none"), (510, "there"))]
        self.assertEqual(S.groups(rows), [(0, 0), (20, 0), (40, 0)])

    def test_the_lamps_that_stand(self):
        rows = [{"id": "a", "at": [0, 0], "stands": "there", "sure": "high"}, {"id": "b", "at": [9, 0], "stands": "none"},
                {"id": "c", "at": [20, 0], "stands": ["off", 2, 0], "sure": "medium", "foot": [22, 0]}, {"id": "d", "at": [30, 0], "stands": "?"}]
        feet, places = S.standing(rows, [{"id": i, "at": [x, 0]} for i, x in (("a", 0), ("b", 9), ("c", 20), ("d", 30), ("e", 40))])
        self.assertEqual(feet, [[0, 0], [22, 0]])
        self.assertEqual(places, [[0, 0], [22, 0], [30, 0], [40, 0]])


class Records(unittest.TestCase):
    def test_a_good_one(self):
        self.assertEqual(S.problems(LAMP, window(1, (0, 0)), LEGEND), [])
        self.assertAlmostEqual(S.high(LAMP, LEGEND), 8.5, delta=1.5)

    def test_bad_ones(self):
        for change, word in (({"at": [2.0, 19.0]}, "at:"), ({"hang": "post"}, "hang"), ({"by": []}, "by"), ({"flights": ["apr24"]}, "flights"), ({"tip": [9.0, -5.0]}, "tip"),
                             ({"tip": [2.1, -4.7]}, "high?"), ({"tip": [3.5, 4.0], "on": None}, "tip")):
            self.assertTrue(any(word in t for t in S.problems({**LAMP, **change}, window(1, (0, 0)), LEGEND)), change)

    def test_a_ringed_lamp_is_known(self):
        w = window(1, (100, 100), [(102.3, 95.2)])
        self.assertTrue(S.problems(LAMP, w, LEGEND))
        self.assertEqual(S.problems(LAMP, {**w, "hidden": True}, LEGEND), [])


class Pairs(unittest.TestCase):
    def test_nearest_first_and_once(self):
        self.assertEqual(S.matched([[0, 0], [1, 0]], [[0.9, 0], [9, 9]]), [(1, 0)])

    def test_two_readers(self):
        at = lambda x, y, **k: {**LAMP, "at": [x, y], "tip": None, "on": None, **k}  # noqa: E731
        plan = {"windows": [window(1, (0, 0)), window(2, (30, 0)), window(3, (500, 0), [(505, 0), (490, 3)], True), window(4, (900, 0))]}
        one = {1: {"lamps": [at(0, 0), at(10, 10), at(17, 0)]}, 2: {"lamps": [at(-13, 0)]}, 3: {"lamps": [at(5, 0.5), at(0, 9)]}, 4: {"lamps": [at(0, 0)]}}
        two = {1: {"lamps": [at(0.6, 0, form="top"), at(17, 1)]}, 2: {"lamps": [at(-13, 1), at(5, 5)]}, 3: {"lamps": [at(5, 0)]}}
        both, single, score = S.paired(plan, one, two, dict.fromkeys(range(1, 5), LEGEND), [(10, 11), (5000, 0)])
        self.assertEqual([(r["at"], r["form"]) for r in both], [([0.3, 0.0], "?"), ([17.0, 0.5], "arm")])      # (window 2 has the second again)
        self.assertEqual([r["at"] for r in single], [[35.0, 5.0]])      # ([10, 10] is the archive's own; window 4 has one reading)
        self.assertEqual([score[k] for k in (("A", "known"), ("A", "found"), ("A", "more"), ("both", "found"), "windows")], [2, 1, 1, 1, 1])

    def test_the_third_reading_settles_a_single(self):
        at = lambda x, y, **k: {**LAMP, "at": [x, y], "tip": None, "on": None, **k}  # noqa: E731
        plan = {"windows": [window(1, (0, 0))]}
        one = {1: {"lamps": [at(0, 0), at(8, 0), at(0, 8), at(-8, 0, sure="low")]}}
        two = {1: {"lamps": [at(-8, 0, sure="low")]}}
        self.assertEqual([p["at"] for p in S.asked([(99, 99)], plan, one, two)], [[-8, 0], [0, 0], [8, 0], [0, 8]])
        self.assertEqual([p["at"] for p in S.asked([(8, 1)], plan, one, two, [{"at": [0, 0]}])], [[-8, 0], [0, 8]])
        third = [([0, 0], {"stands": ["off", 1, 0], "sure": "high", "foot": [1.0, 0.2]}), ([8, 0], {"stands": "none", "sure": None, "foot": None}),
                 ([0, 8], {"stands": "there", "sure": "low", "foot": [0, 8]}), ([-8, 0], {"stands": "there", "sure": "medium", "foot": [-8, 0]})]
        both, single, score = S.paired(plan, one, two, {1: LEGEND}, [(99, 99)], third)
        self.assertEqual([(r["at"], r["readings"]) for r in both], [([-8, 0], 3), ([1.0, 0.2], 2)])
        self.assertEqual([r["at"] for r in single], [[0, 8]])
        self.assertEqual(score["refused"], 1)

    def test_the_last_readers_word_on_a_find_marked_low(self):
        at = lambda x, y, **k: {**LAMP, "at": [x, y], "tip": None, "on": None, "hang": "?", **k}  # noqa: E731
        plan = {"windows": [window(1, (0, 0)), window(2, (1, 0))]}
        one = {1: {"lamps": [at(0, 0), at(8, 0), at(0, 8), at(-8, 0), at(0, -8)]}, 2: {"lamps": [at(7, 0.2)]}}      # (window 2 has the second again)
        final = [{"find": [8.0, 0.0], "state": "lamp", "on": "wire", "foot": [8.3, 0.0]}, {"find": [0.0, 8.0], "state": "refused"}, {"find": [-8.0, 0.0], "state": "open"},
                 {"find": [0.0, -8.0], "state": "lamp", "on": "bollard", "foot": [0.0, -8.0]}]
        both, single, _ = S.paired(plan, one, one, {1: LEGEND, 2: LEGEND}, [(99, 99)], final=final)
        self.assertEqual([(r["at"], r["hang"], r.get("final")) for r in both], [([0.0, 0.0], "?", None), ([8.3, 0.0], "span", "lamp")])
        self.assertEqual(sorted((r["at"], r["final"]) for r in single), [([-8.0, 0.0], "open"), ([0.0, -8.0], "lamp"), ([0.0, 8.0], "refused")])

    def test_a_lamp_two_readers_saw_beside_a_gone_one(self):
        row = lambda n, x, readers, **k: {"id": f"dtmp:{n}", "track": 5.0, "beside": {"at": [x, 0.0], "readers": readers, **k}}  # noqa: E731
        got = S.besides([row(1, 0.0, 2, form="arm", family="street"), row(2, 50.0, 1), row(3, 97.0, 2), {"id": "dtmp:4", "track": 5.0}, row(5, 200.0, 2, form="span", family="?")], [(99, 0)])
        self.assertEqual([(f["source"], f["form"], f["hang"], f["set"]) for f in got], [("dtmp:1", "arm", "?", "beside"), ("dtmp:5", "?", "span", "beside")])

    def test_a_mast_of_the_overhead_line_needs_the_third_reading(self):
        at = lambda x, y: {**LAMP, "at": [x, y], "tip": None, "on": None}  # noqa: E731
        plan, both = {"windows": [window(1, (0, 0))]}, {1: {"lamps": [at(0, 0), at(9, 0)]}}
        poles = [(0.5, 0.5), (9, 1)]
        self.assertEqual([p["at"] for p in S.asked([(99, 99)], plan, both, both, (), poles)], [[0, 0], [9, 0]])
        third = [([0, 0], {"stands": "there", "form": "arm", "sure": "high", "foot": [0, 0]}), ([9, 0], {"stands": "there", "form": "?", "sure": "high", "foot": [9, 0]})]
        found, single, _ = S.paired(plan, both, both, {1: LEGEND}, [(99, 99)], third, poles)
        self.assertEqual([(r["at"], r["pole"]) for r in found + single], [([0, 0], True), ([9, 0], True)])
        self.assertEqual(len(found), 1)
        new = {1: {"lamps": [{**at(0, 0), "hang": "mast", "form": "?"}]}}      # (on no list)
        self.assertEqual([p["at"] for p in S.asked([(99, 99)], plan, new, {1: {"lamps": [at(0, 0)]}})], [[0, 0]])


if __name__ == "__main__":
    unittest.main()
