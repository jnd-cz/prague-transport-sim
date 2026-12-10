# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trees' rules in the build (tools/tile_trees.py, #31): python -P -E tools/test_tile_trees.py. No data needed."""
import math
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_trees as tt  # noqa: E402


def roof(x0, y0, x1, y1, z):
    """A flat roof's two triangles, as a placed building's points."""
    return np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y0, z], [x1, y1, z], [x0, y1, z]], float)


FLAT = lambda xs, ys: np.full(len(xs), 200.0)   # noqa: E731
NO_ROOFS = tt.Roofs([])
FAR = tt.Tracks([shapely.LineString([(1000, 1000), (1100, 1000)])])


class RoofsAndTracks(unittest.TestCase):
    def test_the_highest_roof_over_a_point_and_none_beside_it(self):
        r = tt.Roofs([roof(0, 0, 10, 10, 212.0), roof(2, 2, 6, 6, 220.0),
                      np.array([[20, 0, 200], [20, 0, 210], [20, 5, 210]], float)])   # (a wall: no roof)
        self.assertAlmostEqual(r.over(4, 4), 220.0)
        self.assertAlmostEqual(r.over(8, 8), 212.0)
        self.assertIsNone(r.over(12, 4))
        self.assertIsNone(r.over(20, 2))
        self.assertTrue(r.under(8, 8, 201.0))
        self.assertFalse(r.under(8, 8, 213.0))

    def test_a_tracks_distance_and_its_rail_beside_a_point(self):
        t = tt.Tracks([shapely.LineString([(0, 0), (100, 0)])], [[230.0 + i for i in range(51)]], 2.0)
        self.assertAlmostEqual(t.dist(50, 3), 3.0)
        self.assertEqual(t.dist(50, 80), math.inf)
        self.assertAlmostEqual(t.rail(50, 3), 255.0)
        self.assertIsNone(t.rail(50, 20))
        # (a pair: the higher of the two at one level; a track on a bridge over them is another level)
        pair = [shapely.LineString([(0, 0), (100, 0)]), shapely.LineString([(0, 3), (100, 3)]), shapely.LineString([(0, 6), (100, 6)])]
        t = tt.Tracks(pair, [[230.0] * 51, [230.2] * 51, [236.0] * 51], 2.0)
        self.assertAlmostEqual(t.rail(50, -4), 230.2)
        self.assertAlmostEqual(t.rail(50, 2.5), 230.2)


class Plant(unittest.TestCase):
    def test_a_tree_in_the_open_is_sized_by_its_place_or_as_tall_as_the_model_reads_it_where_that_is_more(self):
        recs, log = tt.plant([[10, 10, 0], [50, 50, 1], [90, 90, 0]], FLAT, NO_ROOFS, FAR,
                             canopy=lambda xs, ys, zs: np.array([np.nan, 18.08, 6.5]))
        (a, b, c) = recs
        self.assertEqual(a[:4], [10, 10, 0, 200.0])
        self.assertTrue(tt.PLACE[0] * tt.TOP_AT_1 <= a[5] <= tt.PLACE[1] * tt.TOP_AT_1)   # (by its place: 10 to 15 m)
        self.assertAlmostEqual(b[5], 18.08, places=2)                          # (its top where the model has more: size 2)
        self.assertAlmostEqual(b[6], tt.CROWN * 1.1 * 2, places=2)
        self.assertGreaterEqual(c[5], tt.PLACE[0] * tt.TOP_AT_1 - 0.01)        # (the model's 6.5 m does not lower it)
        self.assertEqual((log["trees by their place"], log["trees raised to the model's height"]), (2, 1))
        # (the same at every build)
        self.assertEqual(tt.plant([[10, 10, 0]], FLAT, NO_ROOFS, FAR)[0][0], a)

    def test_a_height_the_model_cannot_mean_is_not_taken(self):
        recs, log = tt.plant([[10, 10, 0], [50, 50, 0]], FLAT, NO_ROOFS, FAR, canopy=lambda xs, ys, zs: np.array([0.4, 80.0]))
        self.assertEqual(log["trees by their place"], 2)
        self.assertTrue(all(r[5] <= tt.PLACE[1] * tt.TOP_AT_1 + 0.01 for r in recs))

    def test_under_a_roof_on_a_track_and_twice_in_a_cell(self):
        roofs = tt.Roofs([roof(0, 0, 10, 10, 212.0)])
        track = tt.Tracks([shapely.LineString([(0, 50), (100, 50)])])
        recs, log = tt.plant([[5, 5, 0], [30, 51, 0], [33, 51.5, 2], [60, 20, 0], [60.2, 20.1, 0], [80, 20, 2]], FLAT, roofs, track)
        self.assertEqual([r[:3] for r in recs], [[60, 20, 0], [80, 20, 2]])
        self.assertEqual(len(recs[1]), 5)                                      # (a bush: its size alone)
        self.assertEqual((log["under a roof"], log["on a track"], log["a bush on a track"], log["a second plant in its cell"]), (1, 1, 1, 1))

    def test_a_crown_is_narrowed_at_a_facade_and_goes_where_none_fits(self):
        # a roof 30 m up from x = 12 on: a tree 3 m before it keeps a narrower crown, one 0.5 m before it has no room
        roofs = tt.Roofs([roof(12, -50, 60, 50, 230.0)])
        size2 = lambda xs, ys, zs: np.full(len(xs), 2 * tt.TOP_AT_1)   # noqa: E731
        recs, log = tt.plant([[9, 0, 0], [11.5, 20, 0]], FLAT, roofs, FAR, canopy=size2)
        self.assertEqual(len(recs), 1)
        self.assertLess(recs[0][6], tt.CROWN * 1.1 * 2)
        self.assertLessEqual(recs[0][6], 3.0 + 1e-6)
        self.assertEqual((log["narrowed at a facade"], log["no room at a facade"]), (1, 1))

    def test_a_crown_over_the_trams_band_starts_over_the_wire(self):
        track = tt.Tracks([shapely.LineString([(0, 0), (100, 0)])], [[201.0] * 51], 2.0)
        recs, log = tt.plant([[50, 3.5, 0], [50, 30, 0]], FLAT, NO_ROOFS, track, canopy=lambda xs, ys, zs: np.full(len(xs), tt.TOP_AT_1))
        near, far = recs
        self.assertAlmostEqual(near[4], 201.0 + tt.WIRE_CLEAR - 200.0, places=2)    # (its bottom: 6.5 m over the rail)
        wide = tt.CROWN * 1.1 * tt.LIFT_WIDE
        self.assertTrue(tt.PLACE[0] * wide - 0.01 <= near[6] <= tt.PLACE[1] * wide + 0.01)   # (wider by LIFT_WIDE, at its size)
        self.assertLess(far[4], 4.0)                                                 # (away from the track: from its own low bottom)
        self.assertEqual(log["lifted over the wire"], 1)

    def test_a_woods_trees_are_its_own_at_every_build_and_keep_off_the_track(self):
        # (a 60 m x 60 m wood: 40 trees at a tree per 90 m2; a 10 ha one: 400, thinner; one under 90 m2: none)
        small = [[100, 100], [160, 100], [160, 160], [100, 160]]
        a = tt.wood_trees([small])
        self.assertTrue(28 <= len(a) <= 52, len(a))
        self.assertTrue(all(100 <= x <= 160 and 100 <= y <= 160 and k == tt.WOOD for x, y, k in a))
        self.assertEqual(tt.wood_trees([small[::-1]]), a)                         # (whichever way the ring runs)
        big = [[1000, 0], [1400, 0], [1400, 250], [1000, 250]]
        self.assertTrue(340 <= len(tt.wood_trees([big])) <= 460)
        self.assertEqual(tt.wood_trees([[[0, 0], [9, 0], [9, 9], [0, 9]]]), [])
        # (an L-shaped wood has none in its notch)
        ell = [[0, 0], [100, 0], [100, 40], [40, 40], [40, 100], [0, 100]]
        self.assertFalse([t for t in tt.wood_trees([ell]) if t[0] > 41 and t[1] > 41])
        # (planted: 6 m from a track, not 2.2; counted)
        track = tt.Tracks([shapely.LineString([(100, 130), (160, 130)])])
        recs, log = tt.plant(a, FLAT, NO_ROOFS, track)
        self.assertTrue(recs and all(abs(r[1] - 130) >= tt.WOOD_TRACK and r[2] == tt.WOOD and len(r) == 7 for r in recs))
        self.assertEqual(log["a wood's trees"], len(recs))
        self.assertEqual(log["a wood's tree by a track"] + log["a wood's tree too near another"], len(a) - len(recs))

    def test_of_two_trees_too_near_each_other_one_goes_and_bushes_stand_together(self):
        # (the maintainer, 2026-12-10: a larger tree needs more room, bushes stay together. Two register trees 1.55 m
        # apart, in two cells of the 1.5 m grid: one goes, the larger crown stays; 6 m apart both stand; two bushes
        # 1.6 m apart both stand; a wood's tree 1.55 m from a register tree goes, whichever comes first)
        alone = {x: tt.plant([[x, 10, 0]], FLAT, NO_ROOFS, FAR)[0][0][6] for x in (10, 11.55)}
        recs, log = tt.plant([[10, 10, 0], [11.55, 10, 0], [40, 10, 0], [46, 10, 0], [70, 10, 2], [71.6, 10, 2],
                              [100, 10, tt.WOOD], [101.55, 10, 0]], FLAT, NO_ROOFS, FAR)
        self.assertEqual(log["a second plant in its cell"], 0)
        self.assertEqual([(r[0], r[2]) for r in recs if r[0] > 30], [(40, 0), (46, 0), (70, 2), (71.6, 2), (101.55, 0)])
        (kept,) = [r for r in recs if r[0] < 30]
        self.assertEqual(kept[6], max(alone.values()))
        self.assertEqual((log["the register's tree too near another"], log["a wood's tree too near another"]), (1, 1))
        self.assertEqual(log["trees by their place"], 4)   # (the trees that stand, not the ones that went)
        # (the measure: the larger crown's radius times APART)
        self.assertEqual(tt.thin([[0, 0, 0, 0, 0, 0, 4.0], [1.9, 0, 0, 0, 0, 0, 3.0], [2.1, 0, 0, 0, 0, 0, 3.0]], [0, 1, 2]), {1})

    def test_a_rows_sample_by_a_register_tree_goes_and_one_on_a_carriageway_moves_off_it(self):
        road = lambda x, y: "road" if 0 <= y <= 6 else "sidewalk"   # noqa: E731
        recs, log = tt.plant([[10, 20, 0], [12, 21, 4], [40, 5, 4], [70, 20, 4]], FLAT, NO_ROOFS, FAR, surface=road)
        self.assertEqual([r[2] for r in recs], [0, 4, 4])
        moved = recs[1]
        self.assertFalse(0 <= moved[1] <= 6)                                       # (off the carriageway)
        self.assertLessEqual(math.hypot(moved[0] - 40, moved[1] - 5), tt.ROW_SNAP + 1e-6)
        self.assertEqual((log["row sample of a register tree"], log["row sample moved off a carriageway"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
