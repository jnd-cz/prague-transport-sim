# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where walkers go beside a street (#1189, tools/walk_places.py): python -P -E tools/test_walk_places.py (no data needed)."""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk_places as wp  # noqa: E402

TRACK = shapely.LineString([(0, 0), (0, 60)])


def graph(*edges):
    """A footway graph of edges (a, b, points, on, way[, side]); every node its own number."""
    E = {k: [] for k in ("a", "b", "way", "length", "xy", "cls", "on", "level", "walk", "side")}
    for a, b, p, on, way, *side in edges:
        mm = np.round(np.asarray(p, float) * 1000).astype(int)
        E["xy"].append(np.vstack([mm[:1], np.diff(mm, axis=0)]).ravel().tolist())
        E["length"].append(int(shapely.LineString(p).length * 1000))
        for k, v in (("a", a), ("b", b), ("way", way), ("cls", 0), ("on", on), ("level", 0), ("walk", 1), ("side", side[0] if side else None)):
            E[k].append(v)
    return {"classes": ["footway"], "edges": E}


def places(F, road=lambda x, y: (x > -8) & (x < 8), tags=None):
    return wp.Places(F, [TRACK], road, tags)


class Sides(unittest.TestCase):
    """A half of a street 4 m right of a track, its road 8 m either side of the track."""
    F = graph((0, 1, [(4, 0), (4, 60)], 3, 1))

    def fixed(self, left, right, given=False, **kw):
        n = 21
        P = places(self.F, **kw)
        return P.sides(np.array([True]), {0: [[left] * n, [right] * n]})[0] if not given else \
            places(graph((0, 1, [(4, 0), (4, 60)], 3, 1, [[left] * n, [right] * n])), **kw).sides(np.array([True]), {})[0]

    def test_the_inner_side_on_the_tracks_is_none_and_the_outer_goes_to_the_kerb(self):
        left, right, lanes = self.fixed(400, 250)
        self.assertEqual(set(left), {0})
        self.assertEqual(set(right), {500})   # (6.5 m is on the road: the kerb at 8 m and WALK_IN past it)
        self.assertTrue(lanes)

    def test_a_place_past_the_kerb_stays(self):
        self.assertEqual(set(self.fixed(0, 600)[1]), {600})

    def test_the_surveys_side_on_the_road_is_none_and_is_not_moved(self):
        self.assertIsNone(self.fixed(400, 250, given=True))
        left, right, lanes = self.fixed(400, 600, given=True)
        self.assertEqual((set(left), set(right), lanes), ({0}, {600}, False))

    def test_no_place_over_the_track(self):
        # (no road known: the place on the rails would move out past them, to the other half's side)
        left, _, _ = self.fixed(400, 600, road=lambda x, y: np.zeros(len(x), bool))
        self.assertEqual(set(left), {0})


class Streets(unittest.TestCase):
    def test_a_tram_track_for_buses_is_no_pavement(self):
        self.assertTrue(wp.tram_way({"highway": "service", "railway": "tram"}))
        self.assertTrue(wp.tram_way({"highway": "busway", "embedded_rails": "tram"}))
        self.assertFalse(wp.tram_way({"highway": "residential", "embedded_rails": "tram"}))
        self.assertFalse(wp.tram_way({"highway": "service"}))
        self.assertFalse(wp.tram_way({"highway": "service", "railway": "tram", "foot": "yes"}))

    def test_a_street_with_a_footway_beside_is_left_out(self):
        # (the street 0-1, its footway 2-3 beside it, joined at both ends: the street goes, and the joins, left ending on the road)
        F = graph((0, 1, [(4, 0), (4, 60)], 2, 1), (2, 3, [(10, 0), (10, 60)], 0, 2),
                  (0, 2, [(4, 0), (10, 0)], 0, 3), (1, 3, [(4, 60), (10, 60)], 0, 4))
        now, sides, by, c = places(F).fix(np.ones(4, bool), {})
        self.assertEqual(now.tolist(), [False, True, False, False])
        self.assertEqual((sides, by), ({}, set()))

    def test_a_street_with_no_footway_beside_keeps_its_walkers_at_its_edge(self):
        F = graph((0, 1, [(4, 0), (4, 60)], 2, 1))
        P = places(F)
        self.assertEqual(P.tram_streets(np.array([True])), {0})
        now, sides, by, _ = P.fix(np.array([True]), {0: [[400] * 21, [250] * 21]})
        self.assertEqual((now.tolist(), set(sides[0][0]), set(sides[0][1]), by), ([True], {0}, {500}, {0}))


    def test_a_side_with_a_footway_of_its_own_is_that_footways(self):
        # (the half's outer side by its lanes, and the footway 5 m further out: the street is left out, with the joins)
        F = graph((0, 1, [(4, 0), (4, 60)], 3, 1), (2, 3, [(12, 0), (12, 60)], 0, 2),
                  (0, 2, [(4, 0), (12, 0)], 0, 3), (1, 3, [(4, 60), (12, 60)], 0, 4))
        now, sides, _, _ = places(F).fix(np.ones(4, bool), {0: [[400] * 21, [250] * 21]})
        self.assertEqual((now.tolist(), sides), ([False, True, False, False], {}))

    def test_a_piece_left_ending_in_the_junction_goes(self):
        # (a side street 1-4 into the junction at 1, its far end on the footway 2-3 by 4-3)
        F = graph((0, 1, [(4, 0), (4, 60)], 2, 1), (2, 3, [(10, 0), (10, 60)], 0, 2), (0, 2, [(4, 0), (10, 0)], 0, 3),
                  (1, 4, [(4, 60), (12, 70)], 2, 5), (4, 3, [(12, 70), (10, 60)], 0, 4))
        now, _, _, c = places(F).fix(np.ones(5, bool), {})
        self.assertEqual(now.tolist(), [False, True, False, False, True])

    def test_a_footway_left_ending_on_the_road_goes(self):
        # (the street 0-1 is left out for the footway 2-3 beside it; 2-0 led from the footway to its line, 3-4 leads off it)
        F = graph((0, 1, [(4, 0), (4, 60)], 2, 1), (2, 3, [(10, 0), (10, 60)], 0, 2), (2, 0, [(10, 0), (4, 0)], 0, 3),
                  (3, 4, [(10, 60), (20, 60)], 0, 4))
        now, _, _, c = places(F).fix(np.ones(4, bool), {})
        self.assertEqual(now.tolist(), [False, True, False, True])
        self.assertGreater(c["km pieces of a footway left ending on the road"], 0)
        # (off the road its end stays: a path to a lawn)
        now = places(F, road=lambda x, y: (x > -8) & (x < 3)).fix(np.ones(4, bool), {})[0]
        self.assertEqual(now.tolist(), [False, True, True, True])

    def test_a_dead_end_over_the_track_goes(self):
        E = {"a": [0, 1, 1], "b": [1, 2, 3], "length": [90000, 30000, 30000]}   # (two dead ends at 1, 1-3 over a track)
        self.assertEqual(wp.stubs(E, np.ones(3, bool), np.ones(3, bool), {0, 1, 2}, {2}), {2})
        self.assertEqual(wp.stubs(E, np.ones(3, bool), np.ones(3, bool), {0, 1, 2}), set())

    def test_the_kerbs_steps_are_walked_evenly(self):
        d = wp.evenly([5, 5, 5, 7, 5, 5, 5, 5, 5, 0, 5])
        self.assertLess(np.abs(np.diff(d)).max(), 0.5)
        self.assertGreaterEqual(d[3], 6.9)


class LeftOut(unittest.TestCase):
    E = {"a": [0, 2, 1, 0, 3], "b": [1, 3, 2, 3, 4]}   # (footways 0-1 and 2-3; streets 1-2, 0-3 and 3-4)
    ALL = np.ones(5, bool)

    def test_the_least_street_joining_two_footways_stays(self):
        self.assertEqual(wp.left_out(self.E, self.ALL, {2, 3, 4}, lambda i: {2: 5, 3: 9, 4: 1}[i]), {2})
        self.assertEqual(wp.left_out(self.E, self.ALL, {2, 3, 4}, lambda i: {2: 50, 3: 9, 4: 1}[i]), {3})

    def test_a_street_leading_nowhere_else_goes(self):
        self.assertNotIn(4, wp.left_out(self.E, self.ALL, {2, 3, 4}, lambda i: 1))


if __name__ == "__main__":
    unittest.main()
