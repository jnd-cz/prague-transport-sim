# SPDX-License-Identifier: AGPL-3.0-or-later
"""A bridge model cut for the tiles (tools/tile_bridges.py, #1059): python -P -E tools/test_tile_bridges.py.
No data needed: a straight track, blocks and slabs over it, a made-up ground."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_bridges as tb  # noqa: E402
import wire  # noqa: E402

N = 5.34
STRAIGHT = tb.half_width(float("inf"))


def tracks(wire_h=N):
    xs = [float(x) for x in range(-100, 101, 2)]
    return tb.Tracks([(7, [(x, 0.0) for x in xs], [200.0] * len(xs), [wire_h] * len(xs))])


def slab(x0, x1, y0, y1, z):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [a, b, c, a, c, d]


def area(T):
    T = np.asarray(T, float).reshape(-1, 3, 3)
    return float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2)


def no_ground(xs, ys):
    e = np.zeros(0)
    return e.astype(int), e, e.astype(str), e.astype(str)


def ground(*surfaces):
    """`levels` of level surfaces [(x0, x1, y0, y1, z, kind, class)]."""
    def levels(xs, ys):
        pt, z, kind, cls = [], [], [], []
        for i, (x, y) in enumerate(zip(np.asarray(xs).tolist(), np.asarray(ys).tolist())):
            for x0, x1, y0, y1, zs, k, c in surfaces:
                if x0 <= x <= x1 and y0 <= y <= y1:
                    pt.append(i), z.append(zs), kind.append(k), cls.append(c)
        return np.array(pt, int), np.array(z, float), np.array(kind, str), np.array(cls, str)
    return levels


def cutter(levels=no_ground, lifted=(), wire_h=N, on_deck=None):
    return tb.Cutter(tracks(wire_h), tb.Lifts(list(lifted)), levels, on_deck)


class Edges(unittest.TestCase):
    def test_sunken_rim_keeps_outer_faces_and_high_parts(self):
        import tile_decks
        decks = tile_decks.Decks([{"c": "sidewalk", "l": 1,
                                  "r": [[0, 5, 210], [10, 5, 210.2], [10, 8, 210.2], [0, 8, 210]]}])
        cutter = tb.Cutter(tracks(), tb.Lifts([]), no_ground, paving=tb.PavingEdges(decks))
        # A face 30 cm outside even the last sidewalk triangle, with a repeated corner.
        p, q = (2, 8.3, 210.36), (4, 8.3, 210.71)
        u, v = (4, 8.3, 209), (2, 8.3, 209)
        out = cutter.cut([p, q, u, p, u, v])
        self.assertEqual(len(out), 6)
        np.testing.assert_allclose(sorted(out[:, 2]), [209, 209, 209, 209.99, 209.99, 210.03])
        self.assertEqual(cutter.counts["corners under the paving edge"], 3)
        for y, z in ((8.3, 214), (9, 210.4), (8.3, 208)):
            other = slab(2, 4, y, y + 1, z)
            np.testing.assert_allclose(sorted(map(tuple, cutter.cut(other))), sorted(other))


class NotOver(unittest.TestCase):
    def test_nothing_of_a_model_over_a_track_its_structure_does_not_cross(self):
        # (a landing 4 m wide across track 7, from y -6 to 6 at 6.5 m over the rails, and a deck beside it at x 30: within
        # the place's reach the part over the track goes at any height, the rest stays; past the reach nothing goes)
        c = tb.Cutter(tracks(), tb.Lifts([]), no_ground, None, [(0.0, 0.0, 15.0, {7})])
        out = c.cut(slab(-2, 2, -6, 6, 206.5)).reshape(-1, 3, 3)
        mid = out.mean(axis=1)
        self.assertGreater(c.counts["over a track not crossed"], 0)
        self.assertFalse((np.abs(mid[:, 1]) < STRAIGHT + tb.MODEL_SIDE - 0.3).any())
        self.assertAlmostEqual(area(out), 4 * 12 - 4 * 2 * (STRAIGHT + tb.MODEL_SIDE), delta=1.0)
        far = c.cut(slab(28, 32, -6, 6, 206.5))
        self.assertAlmostEqual(area(far), 48.0, delta=1e-6)                      # (past the reach: the bridge's own)
        low = c.cut(slab(-2, 2, -6, 6, 199.4)).reshape(-1, 3, 3)               # (0.6 m under the rails: not over it)
        self.assertAlmostEqual(area(low), 48.0, delta=1e-6)


class TramsSpace(unittest.TestCase):
    def test_the_half_width_is_the_cars_sweep_and_the_side(self):
        self.assertAlmostEqual(STRAIGHT, 1.25 + tb.MODEL_SIDE)
        self.assertAlmostEqual(tb.half_width(20.0), 1.25 + tb.SWING / 20 + tb.MODEL_SIDE)
        self.assertEqual(tb.half_width(5.0), tb.half_width(15.0))            # (no tighter than 15 m)

    def test_a_slab_across_the_track_in_the_cars_body_is_cut_at_the_space_s_sides(self):
        C = cutter()
        out = C.cut(slab(0, 4, -6, 6, 202.0)).reshape(-1, 3, 3)
        self.assertAlmostEqual(area(out), 4 * (12 - 2 * STRAIGHT), places=6)   # (a clean cut: all of it but the space's width)
        self.assertTrue((np.abs(out[:, :, 1]) >= STRAIGHT - 1e-9).all())
        self.assertGreater(C.counts["clipped"], 0)

    def test_a_slab_over_the_wire_stays_whole_and_one_at_the_collector_is_cut_a_metre_a_side(self):
        self.assertAlmostEqual(area(cutter().cut(slab(0, 4, -6, 6, 206.0))), 48.0, places=6)
        out = cutter().cut(slab(0, 4, -6, 6, 204.5)).reshape(-1, 3, 3)
        self.assertAlmostEqual(area(out), 4 * (12 - 2 * wire.COLLECTOR), places=6)
        self.assertTrue((np.abs(out[:, :, 1]) >= wire.COLLECTOR - 1e-9).all())

    def test_where_the_wire_is_lower_the_slab_over_it_is_not_cut(self):
        # (the wire rule brought the wire under this slab: 4.5 m under, the wire 4.35 m; the collector ends 0.1 m over it)
        self.assertAlmostEqual(area(cutter(wire_h=4.35).cut(slab(0, 4, -6, 6, 204.5))), 48.0, places=6)

    def test_a_block_s_sides_are_cut_along_their_faces_and_nothing_is_left_in_the_space(self):
        # a wall across the track from the ground to 3 m over the rails
        wall = [(2.0, -6.0, 199.0), (2.0, 6.0, 199.0), (2.0, 6.0, 203.0), (2.0, -6.0, 199.0), (2.0, 6.0, 203.0), (2.0, -6.0, 203.0)]
        C = cutter()
        side, tb.BED_SIDE = tb.BED_SIDE, 0.0     # (the cut alone: the bed's rule below)
        try:
            out = C.cut(wall).reshape(-1, 3, 3)
        finally:
            tb.BED_SIDE = side
        hole = 2 * STRAIGHT * (203.0 - 200.02)
        self.assertAlmostEqual(area(out), 12 * 4 - hole, places=6)
        mid = out.mean(axis=1)
        self.assertFalse(any(C.tracks.inside(x, y, z) for x, y, z in mid.tolist()))
        # (with it, what is left within BED_SIDE m of the track lies under the bed or from REACH m over the rails up)
        out = C.cut(wall).reshape(-1, 3)
        near = np.abs(out[:, 1]) <= tb.BED_SIDE
        self.assertTrue(((out[near, 2] <= 200.0 - tb.MODEL_UNDER + 1e-6) | (out[near, 2] >= 200.0 + tb.REACH - 1e-6)).all())

    def test_far_from_every_track_a_model_is_as_it_was(self):
        P = slab(0, 30, 80, 110, 202.0)
        C = cutter()
        out = C.cut(P)
        self.assertEqual(out.tolist(), np.asarray(P, float).tolist())
        self.assertEqual(C.counts["pieces asked"], 0)

    def test_a_piece_no_rule_changes_is_written_unsplit(self):
        # a long slab over the wire, across the track: asked piece by piece, changed nowhere
        C = cutter()
        out = C.cut(slab(-30, 30, -20, 20, 207.0)).reshape(-1, 3, 3)
        self.assertGreater(C.counts["pieces asked"], 0)
        self.assertEqual(C.counts["pieces changed"], 0)
        self.assertAlmostEqual(area(out), 60 * 40, places=6)
        self.assertGreater(float(np.linalg.norm(out[:, 1] - out[:, 0], axis=1).max()), tb.SPLIT)   # (no piece of 1.5 m)


class Ground(unittest.TestCase):
    def test_a_top_lying_in_a_street_goes_under_it_and_what_stands_higher_stays(self):
        street = ground((-50, 50, 20, 60, 201.0, "survey", "road"))
        C = cutter(street)
        self.assertEqual(len(C.cut(slab(0, 6, 30, 40, 201.3))), 0)                    # (wholly in the street: under it, gone)
        self.assertGreater(C.counts["wholly under the ground"], 0)
        high = cutter(street).cut(slab(0, 6, 30, 40, 201.0 + tb.REACH + 0.1)).reshape(-1, 3)
        self.assertTrue(np.allclose(high[:, 2], 201.0 + tb.REACH + 0.1))

    def test_a_block_s_side_standing_in_a_street_keeps_its_upper_part_and_ends_under_the_surface(self):
        street = ground((-50, 50, 20, 60, 201.0, "survey", "road"))
        side = [(0.0, 30.0, 201.2), (6.0, 30.0, 201.2), (6.0, 30.0, 205.0), (0.0, 30.0, 201.2), (6.0, 30.0, 205.0), (0.0, 30.0, 205.0)]
        out = cutter(street).cut(side).reshape(-1, 3)
        self.assertAlmostEqual(float(out[:, 2].min()), 201.0 - tb.MODEL_UNDER)
        self.assertAlmostEqual(float(out[:, 2].max()), 205.0)

    def test_grass_and_water_are_no_street(self):
        out = cutter(ground((-50, 50, 20, 60, 201.0, "survey", "green"), (-50, 50, 20, 60, 195.0, "terrain", "water"))).cut(slab(0, 6, 30, 40, 201.3))
        self.assertTrue(np.allclose(out[:, 2], 201.3))
        self.assertAlmostEqual(area(out), 60.0, places=6)

    def test_the_corner_takes_the_highest_surface_it_lies_in(self):
        two = ground((-50, 50, 20, 60, 201.0, "survey", "road"), (-50, 50, 20, 60, 201.2, "bed", ""))
        T, _, some, whole = tb.under_ground(np.asarray(slab(0, 6, 30, 40, 201.3), float).reshape(-1, 3, 3), two)
        self.assertTrue(np.allclose(T[:, :, 2], 201.2 - tb.MODEL_UNDER))
        self.assertTrue(some.all() and whole.all())

    def test_pavement_side_fascia_survives_the_clearance_cut(self):
        # The bridge equipment stands on the footway after the cut. The road and the underside
        # of its slab must remain the same with a footway at the edge.
        road = ground((-50, 50, 3, 5, 200.0, "survey", "road"), (-50, 50, 5, 8, 200.16, "survey", "sidewalk"))
        c = cutter(road, on_deck=lambda xy: np.ones(len(xy), bool))
        self.assertEqual(len(c.cut(slab(0, 4, 3.5, 4.5, 201))), 0)
        lower = c.cut(slab(0, 4, 7, 8, 198.5))
        self.assertAlmostEqual(area(lower), 4.0)
        self.assertTrue(np.allclose(lower.reshape(-1, 3)[:, 2], 198.5))

    def test_nothing_of_a_model_in_the_vehicles_space_over_a_decks_carriageway(self):
        road = ground((-50, 50, 20, 60, 210.0, "survey", "road"))
        deck = lambda xy: np.ones(len(xy), bool)     # noqa: E731  (the survey has the place as a deck)
        C = cutter(road, on_deck=deck)
        self.assertEqual(len(C.cut(slab(0, 6, 30, 40, 212.0))), 0)                              # (2 m over the deck's road: gone)
        self.assertGreater(C.counts["over a deck's carriageway"], 0)
        self.assertGreater(len(cutter(road, on_deck=deck).cut(slab(0, 6, 30, 40, 215.0))), 0)   # (over the vehicles: the bridge's own)
        street = lambda xy: np.zeros(len(xy), bool)  # noqa: E731
        self.assertGreater(len(cutter(road, on_deck=street).cut(slab(0, 6, 30, 40, 212.0))), 0)  # (a street on the ground: an abutment stays)


class Bed(unittest.TestCase):
    def test_a_models_top_in_the_trams_sweep_lies_under_the_bed(self):
        # (a deck's top 0.08 m over a bed 0.17 m under the rails, as on line 37's bridge: within BED_SIDE m of the track
        # it comes down to MODEL_UNDER under the bed; a parapet 4 m off stays)
        c = cutter()
        c.tracks.E[7]["lift"] = [0.17] * len(c.tracks.E[7]["z"])
        out = c.cut(slab(0, 4, -2, 2, 199.91)).reshape(-1, 3)
        self.assertTrue(np.allclose(out[:, 2], 200.0 - 0.17 - tb.MODEL_UNDER))
        self.assertGreater(c.counts["corners under the bed"], 0)
        out = c.cut(slab(0, 4, 4, 5, 201.0)).reshape(-1, 3)
        self.assertTrue(np.allclose(out[:, 2], 201.0))


class Undersides(unittest.TestCase):
    def test_an_underside_near_a_lifted_place_comes_up_as_far_as_its_slab_allows(self):
        # the wire rule asked for 204.45 at a point under the slab (the rail at 200); the slab is 4.0 to 5.0 m over the rails
        lifted = [[2.0, 0.0, 200000, 204450, 204450]]
        box = slab(0, 4, 3, 9, 204.0) + slab(0, 4, 3, 9, 205.0)
        out = cutter(lifted=lifted).cut(box).reshape(-1, 3)
        zs = sorted(set(np.round(out[:, 2], 3).tolist()))
        self.assertEqual(zs, [204.45, 205.0])                                        # (the underside up to what was asked)
        thin = slab(0, 4, 3, 9, 204.0) + slab(0, 4, 3, 9, 204.5)
        out = cutter(lifted=lifted).cut(thin).reshape(-1, 3)
        self.assertEqual(sorted(set(np.round(out[:, 2], 3).tolist())), [204.2, 204.5])   # (SLAB_LEFT m of slab stay)

    def test_near_a_measured_clearance_the_whole_model_comes_up_by_its_shift(self):
        # (data/truth.json measuredClearances: the wire rule shifted the model 0.5 m; near the track its underside, its
        # top and a landing's foot come up whole)
        lifted = [[2.0, 0.0, 200000, 204150, 204150, 500]]
        thin = slab(0, 4, 3, 5, 203.65) + slab(0, 4, 3, 5, 204.15)
        out = cutter(lifted=lifted).cut(thin).reshape(-1, 3)
        self.assertEqual(sorted(set(np.round(out[:, 2], 3).tolist())), [204.15, 204.65])
        foot = cutter(lifted=lifted).cut(slab(0, 4, 3.5, 5, 199.8)).reshape(-1, 3)    # (past the bed's rule)
        self.assertTrue(np.allclose(foot[:, 2], 200.3))

    def test_a_measured_shift_fades_to_the_models_far_end(self):
        # (a walkway from over the track to 30 m away, at 204.15: whole to LIFT_WHOLE m from the lifted point, half way
        # at 9 m, nothing from LIFT_REACH m)
        lifted = [[0.0, 0.0, 200000, 204150, 204150, 500]]
        self.assertEqual([tb.shifted(d) for d in (0.0, tb.LIFT_WHOLE, 9.0, wire.LIFT_REACH, 20.0)], [1.0, 1.0, 0.5, 0.0, 0.0])
        out = cutter(lifted=lifted, wire_h=4.0).cut(slab(-1, 1, 0, 30, 204.15)).reshape(-1, 3)
        by = {round(float(p[1]), 2): round(float(p[2]), 3) for p in out if abs(p[0] - 1) < 1e-6}
        self.assertEqual(by[0.0], 204.65)
        self.assertEqual(by[30.0], 204.15)
        self.assertTrue(all(204.15 <= z <= 204.65 for z in by.values()))

    def test_a_pier_s_foot_and_a_far_model_are_not_lifted(self):
        lifted = [[2.0, 0.0, 200000, 204450, 204450]]
        foot = cutter(lifted=lifted).cut(slab(0, 4, 3, 9, 202.0)).reshape(-1, 3)      # (lower than LIFT_FROM over the rails)
        self.assertTrue(np.allclose(foot[:, 2], 202.0))
        far = cutter(lifted=lifted).cut(slab(0, 4, 3 + wire.LIFT_REACH + 2, 30, 204.0)).reshape(-1, 3)
        self.assertTrue(np.allclose(far[:, 2], 204.0))


if __name__ == "__main__":
    unittest.main()
