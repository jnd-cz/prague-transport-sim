# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tunnels per tile (tools/tile_tunnels.py, #1059, #1152): python -P -E tools/test_tile_tunnels.py.
No data needed: a straight track under made-up ground."""
import math
import os
import struct
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_tunnels as tt  # noqa: E402

PTS = [(0.0, 0.0), (40.0, 0.0)]
Z = [200.0, 200.0]
TWO = [(1, 0.0, 40.0, PTS, Z), (2, 0.0, 40.0, [(0.0, 3.0), (40.0, 3.0)], Z)]
ROAD = {"c": "road", "l": -1, "r": [[0, -2, 0], [40, -2, 0], [40, 5, 0], [0, 5, 0]]}
WALK = {"c": "sidewalk", "l": -1, "r": [[0, 5, 0], [40, 5, 0], [40, 7, 0], [0, 7, 0]]}


def hill(h=215.0, north_only=False):
    """The ground: h over the track; with north_only none of it south of y = -3 (the river's side)."""
    def ground(xs, ys):
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        z = np.full(len(xs), h)
        return np.where(ys < -3.0, 199.0, z) if north_only else z
    return ground


def shades(colour):
    """A colour at every light the inside takes (tt.light)."""
    return {tuple(round(c * k / tt.SHADES) for c in colour) for k in range(1, tt.SHADES + 1)}


def pts_of(runs, colour):
    """The points of a colour's runs, at any light."""
    return np.asarray([p for c, _, P in runs if c in shades(colour) for p in P], float).reshape(-1, 3)


def made(group=TWO, under=(), ground=None, facts=()):
    return tt.shaped(tt.plan(group, list(under)), ground or hill(), facts)


class Which(unittest.TestCase):
    def test_a_stretch_of_an_edge_between_its_metres(self):
        p, z = tt.stretch([(0.0, 0.0), (10.0, 0.0), (30.0, 0.0)], [200.0, 201.0, 203.0], 5.0, 20.0)
        self.assertEqual(p, [(5.0, 0.0), (10.0, 0.0), (20.0, 0.0)])
        self.assertEqual(z, [200.5, 201.0, 202.0])

    def test_an_edges_runs_near_end_to_end_are_one_stretch_and_a_hall_is_none(self):
        # (OSM's ways lie 3-5 m off the tracks underground and the runs break: Barrandov's 1066-1069 and 1163-1165)
        self.assertEqual(tt.joined([[0, 10], [13, 40], [60, 80]]), [[0, 40], [60, 80]])
        self.assertEqual(tt.joined([[0, 10], [13, 40]], ["hall", "tube"]), [[13, 40]])
        self.assertEqual(tt.joined([]), [])

    def test_stretches_beside_a_longer_one_are_its_tunnels_other_tracks(self):
        a = (1, 0.0, 40.0, PTS, Z)
        b = (2, 5.0, 35.0, [(5.0, 3.0), (35.0, 3.0)], Z)
        far = (3, 0.0, 30.0, [(0.0, 80.0), (30.0, 80.0)], Z)
        self.assertEqual([[s[0] for s in grp] for grp in tt.groups([b, far, a])], [[1, 2], [3]])
        # (the other track in two pieces, its middle missed: edge 230 under Barrandov's roundabout)
        c, d = (2, 0.0, 10.0, [(0.0, 3.0), (10.0, 3.0)], Z), (2, 30.0, 40.0, [(30.0, 3.0), (40.0, 3.0)], Z)
        self.assertEqual([[s[0] for s in grp] for grp in tt.groups([c, d, a])], [[1, 2, 2]])
        # (a tunnel on along the same track, end to end, is another)
        on = (1, 60.0, 90.0, [(60.0, 0.0), (90.0, 0.0)], Z)
        self.assertEqual(len(tt.groups([a, on])), 2)

    def test_a_deck_over_most_of_it_makes_an_underpass(self):
        A = tt.Axis(PTS, Z)
        deck = tt._polys([{"r": [[5, -10, 0], [35, -10, 0], [35, 10, 0], [5, 10, 0]]}])
        self.assertGreater(tt.under_deck(A, deck), tt.DECK_SHARE)
        self.assertEqual(tt.under_deck(A, []), 0.0)
        self.assertLess(tt.under_deck(A, tt._polys([{"r": [[0, -10, 0], [8, -10, 0], [8, 10, 0], [0, 10, 0]]}])), tt.DECK_SHARE)

    def test_the_surveys_levels(self):
        areas = [ROAD, WALK, {"c": "green", "l": -1, "r": ROAD["r"]}, {"c": "road", "l": 1, "r": ROAD["r"]},
                 {"c": "road", "l": 0, "r": ROAD["r"]}, {"c": "road", "l": -1, "r": [[0, 0, 0]]}]
        under, decks = tt.survey_levels({"areas": areas})
        self.assertEqual(under, [ROAD, WALK])
        self.assertEqual(decks, [areas[3]])


class InPlan(unittest.TestCase):
    def test_with_no_survey_the_tube_is_fitted_round_its_tracks(self):
        p = tt.plan(TWO)
        self.assertEqual(p.source, "fitted")
        self.assertTrue(np.allclose(p.lo, -tt.SIDE) and np.allclose(p.hi, 3.0 + tt.SIDE))
        self.assertEqual((p.edges, len(p.A.p), round(p.m, 6)), ([1, 2], 21, 40.0))       # (a ring every 2 m of the 40)

    def test_the_surveys_underground_areas_are_its_floor_and_its_width(self):
        p = tt.plan(TWO, [ROAD, WALK])
        self.assertEqual(p.source, "surveyed")
        self.assertTrue(np.allclose(p.lo, -2.0 - tt.PAST) and np.allclose(p.hi, 7.0 + tt.PAST))  # (the road and the footway beside it)
        self.assertEqual(p.floor, [ROAD, WALK])
        far = {"c": "road", "l": -1, "r": [[0, 60, 0], [40, 60, 0], [40, 70, 0]]}
        self.assertEqual(tt.plan(TWO, [far]).source, "fitted")                  # (another place's floor is not this tunnel's)
        short = {"c": "road", "l": -1, "r": [[0, -2, 0], [15, -2, 0], [15, 5, 0], [0, 5, 0]]}
        self.assertEqual(tt.plan(TWO, [short]).source, "fitted")                # (a floor under less than SURVEYED of it)
        # (a floor drawn round at its ends: the mouths are as wide as the tube)
        rounded = {"c": "road", "l": -1, "r": [[0, -1, 0], [4, -2, 0], [36, -2, 0], [40, -1, 0], [40, 1, 0], [36, 5, 0], [4, 5, 0], [0, 1, 0]]}
        r = tt.plan(TWO, [rounded])
        self.assertTrue(np.allclose(r.lo, -2.0 - tt.PAST) and np.allclose(r.hi, 5.0 + tt.PAST))
        narrow = {"c": "tram", "l": -1, "r": [[0, -0.5, 0], [40, -0.5, 0], [40, 0.5, 0], [0, 0.5, 0]]}
        q = tt.plan(TWO, [narrow])
        self.assertTrue(np.allclose(q.lo, -tt.CLEAR) and np.allclose(q.hi, tt.CLEAR))      # (no nearer the track than CLEAR)

    def test_what_the_ground_reads_of_it(self):
        import shapely
        p = tt.plan(TWO)
        w = 3.0 + 2 * tt.SIDE
        self.assertAlmostEqual(p.outline().area, 40.0 * w, places=6)
        self.assertEqual([(round(a[0], 6), round(b[0], 6)) for a, b in p.mouths()], [(0.0, 0.0), (40.0, 40.0)])
        ap = p.approaches()
        self.assertEqual([round(g.area, 6) for g in ap], [tt.APPROACH * (w + 1.0)] * 2)
        self.assertTrue(ap[0].contains(shapely.Point(-5, 1)) and ap[1].contains(shapely.Point(45, 1)))
        self.assertFalse(any(g.contains(shapely.Point(20, 1)) for g in ap))
        z, i = p.rail([0.0, 39.5], [1.0, 1.0])
        self.assertEqual((z.tolist(), i.tolist()), ([200.0, 200.0], [0, 20]))


class Shape(unittest.TestCase):
    def test_round_under_a_hill_and_square_under_a_street(self):
        p = made(ground=hill(215.0))
        half = (3.0 + 2 * tt.SIDE) / 2
        self.assertEqual((p.shape, p.shape_from), ("round", "rule"))
        self.assertTrue(np.allclose(p.top, tt.SPRING + min(half, tt.RISE)))
        q = made(ground=hill(207.0))
        self.assertEqual((q.shape, q.shape_from, q.over), ("square", "rule", 7.0))
        self.assertTrue(np.allclose(q.top, tt.BOX))
        self.assertTrue(np.allclose(made(ground=hill(204.6)).top, 4.6 - tt.ROOF_UNDER))      # (lower where the street leaves less)
        self.assertTrue(np.allclose(made(ground=hill(202.0)).top, tt.BOX))   # (ground that reads low: it is raised over the box)
        self.assertTrue(np.allclose(made(ground=lambda xs, ys: np.full(len(np.asarray(xs)), np.nan)).top, tt.BOX))

    def test_the_roof_stays_under_the_ground_that_covers_it_whatever_reads_low_beside(self):
        # (a mouth askew: the street's 5.7 m over the axis and one wall, the cutting's floor at the other wall)
        def ground(xs, ys):
            return np.where(np.asarray(ys, float) > 4.0, 200.0, 205.7)
        p = made(ground=ground)
        self.assertTrue(np.allclose(p.top, 5.7 - tt.ROOF_UNDER))

    def test_a_boxes_roof_runs_level_to_its_mouths(self):
        def ground(xs, ys):   # (the lidar's slope into the west mouth: 4.5 m of cover at the mouth, 7 m from 10 m in)
            return 204.5 + np.clip(np.asarray(xs, float), 0.0, 10.0) / 4.0
        self.assertTrue(np.allclose(made(ground=ground).top, tt.BOX))
        short = [(1, 0.0, 16.0, [(0.0, 0.0), (16.0, 0.0)], Z)]
        self.assertLess(float(made(group=short, ground=ground).top.min()), tt.BOX)   # (shorter than its two mouths: as read)

    def test_the_roof_the_wire_hangs_under(self):
        p = made(ground=hill(204.6))                                   # (a box 4.2 m clear under 4.6 m of street)
        tri = np.asarray(tt.roof(p), float)
        self.assertEqual(tri.shape, (2 * 20, 3, 3))                    # (the flat roof alone: two a ring's stretch)
        self.assertTrue(np.allclose(tri[:, :, 2], 204.2))
        vault = np.asarray(tt.roof(made(ground=hill(215.0))), float)
        self.assertGreater(float(vault[:, :, 2].min()), 203.0)         # (a vault's upper part, not its walls)

    def test_a_fact_overrules_the_rule(self):
        p = made(ground=hill(207.0), facts=[{"at": [20.0, 5.0], "shape": "round", "name": "the old one"}])
        self.assertEqual((p.shape, p.shape_from, p.name), ("round", "fact", "the old one"))
        self.assertEqual(p.what()["name"], "the old one")
        q = made(ground=hill(207.0), facts=[{"at": [20.0, 90.0], "shape": "round"}])           # (another place's)
        self.assertEqual((q.shape, q.shape_from, q.name), ("square", "rule", None))

    def test_a_square_tube_is_a_box_on_a_strip_at_the_rails(self):
        p = made(ground=hill(207.0))
        runs = tt.tunnel(p, hill(207.0))
        box = pts_of(runs, tt.BOXED)
        self.assertAlmostEqual(float(box[:, 2].max()), 200.0 + tt.BOX)
        self.assertAlmostEqual(float(box[:, 2].min()), 199.7)
        self.assertEqual(sorted(set(np.round(box[:, 1], 6).tolist())), [-tt.SIDE, 3.0 + tt.SIDE])   # (two walls and a flat roof)
        floor = pts_of(runs, tt.FLOOR["road"])
        self.assertTrue(np.allclose(floor[:, 2], 200.0 - tt.ROAD_UNDER))
        self.assertAlmostEqual(float(floor[:, 1].min()), -tt.SIDE)
        self.assertAlmostEqual(float(floor[:, 1].max()), 3.0 + tt.SIDE)

    def test_a_round_tube_is_a_vault_springing_low(self):
        p = made(ground=hill(215.0))
        vault = pts_of(tt.tunnel(p, hill(215.0)), tt.VAULT)
        half = (3.0 + 2 * tt.SIDE) / 2
        self.assertAlmostEqual(float(vault[:, 2].max()), 200.0 + tt.SPRING + min(half, tt.RISE), places=6)
        self.assertAlmostEqual(float(vault[:, 2].min()), 199.7)
        self.assertGreater(len(set(np.round(vault[:, 1], 3).tolist())), 10)

    def test_the_inside_darkens_with_its_depth_from_a_mouth(self):
        self.assertEqual((tt.light(0.0), tt.light(1e4)), (1.0, tt.DARK))
        self.assertTrue(all(tt.light(d) >= tt.light(d + 3.0) for d in range(0, 60, 3)))
        long = [(1, 0.0, 120.0, [(0.0, 0.0), (120.0, 0.0)], Z)]
        runs = tt.tunnel(made(group=long, ground=hill(207.0)), hill(207.0))
        mid = [c for c, inside, P in runs if inside and any(abs(q[0] - 60.0) < 1.0 for q in P)]
        end = [c for c, inside, P in runs if inside and any(q[0] < 1.0 for q in P)]
        self.assertIn(tuple(round(c * 0.9) for c in tt.BOXED), end)           # (a metre in: nine tenths of the day)
        self.assertEqual(set(mid), {tuple(round(c * tt.DARK) for c in tt.BOXED), tuple(round(c * tt.DARK) for c in tt.FLOOR["road"])})
        self.assertEqual([c for c, inside, _ in runs if not inside], [tt.HEADWALL])   # (the portal's face in the weather, its own colour)

    def test_the_surveys_floor_lies_at_the_rails(self):
        p = made(under=[ROAD, WALK])
        runs = tt.tunnel(p, hill())
        self.assertTrue(np.allclose(pts_of(runs, tt.FLOOR["road"])[:, 2], 200.0 - tt.ROAD_UNDER))   # (the rails' heads out of it)
        self.assertTrue(np.allclose(pts_of(runs, tt.FLOOR["other"])[:, 2], 200.0 + tt.KERB_OVER))

    def test_the_portal_reaches_the_ground_and_a_rock_face_ends_where_the_hill_does(self):
        g = hill(215.0, north_only=True)
        p = made(ground=hill(215.0))
        stone = pts_of(tt.tunnel(p, g), tt.STONE)
        lo, hi = -tt.SIDE, 3.0 + tt.SIDE
        self.assertAlmostEqual(float(stone[:, 2].max()), 215.05)                     # (up to the ground over the vault)
        self.assertGreater(float(stone[:, 1].max()), hi + tt.HEAD_SIDE + tt.REACH - 2.1)   # (the hill's side: REACH m of face)
        # (the river's side: none past the headwall's coping)
        self.assertGreaterEqual(float(stone[:, 1].min()), lo - tt.HEAD_SIDE - tt.COPE_OVER - 1e-9)
        self.assertEqual(sorted(set(np.round(stone[:, 0], 3).tolist())), [0.0, 40.0])   # (at the two ends only)

    def test_a_round_tubes_portal_is_a_headwall_with_its_arch_and_coping(self):
        p = made(ground=hill(215.0))
        runs = tt.tunnel(p, hill(215.0))
        lo, hi = -tt.SIDE, 3.0 + tt.SIDE
        head, arch, cope = (pts_of(runs, c) for c in (tt.ASHLAR, tt.ARCH, tt.COPING))
        top = 200.0 + float(p.top[0]) + tt.HEAD_OVER
        front = head[np.isclose(head[:, 0], -tt.HEAD_OUT)]                         # (out of the rock's face at x 0)
        self.assertAlmostEqual(float(front[:, 1].min()), lo - tt.HEAD_SIDE)
        self.assertAlmostEqual(float(front[:, 1].max()), hi + tt.HEAD_SIDE)
        self.assertAlmostEqual(float(front[:, 2].max()), top)
        self.assertTrue(np.isclose(head[:, 0], 40.0 + tt.HEAD_OUT).any())         # (and at the other end, out of x 40)
        # (the arch's ring round the opening, its reveal back to the rock's face; the coping over the top, overhanging)
        self.assertAlmostEqual(float(arch[:, 2].max()), 200.0 + float(p.top[0]) + tt.ARCH_RING, delta=0.05)
        self.assertEqual(set(np.round(arch[:, 0], 3).tolist()) & {0.0, -tt.HEAD_OUT}, {0.0, -tt.HEAD_OUT})
        self.assertAlmostEqual(float(cope[np.abs(cope[:, 0]) < 1.0][:, 2].max()), top + tt.COPE)
        self.assertAlmostEqual(float(cope[np.abs(cope[:, 0]) < 1.0][:, 0].min()), -tt.HEAD_OUT - tt.COPE_OVER)
        # (nothing of the headwall in the opening: the vault's mouth is open from the rails to its crown)
        import shapely
        hole = shapely.Polygon(tt.profile(p, 0))
        for P in (head, arch):
            T = P.reshape(-1, 3, 3)
            c = T[np.isclose(T[:, :, 0], -tt.HEAD_OUT).all(1)].mean(1)          # (the triangles in the headwall's face)
            self.assertFalse(shapely.contains_xy(hole, c[:, 1], c[:, 2] - 200.0).any())

    def test_a_portals_triangles_do_not_hang_on_a_cosines_last_bit(self):
        # (its arch is the same to both sides of its middle: the two diagonals of a square there are as good as each other,
        # and the portal of Vysehrad's tunnel had other triangles on Windows than on Linux, #1618)
        p, was = made(ground=hill(215.0)), tt.profile

        def off(p, i):
            """The section with every arc point off by the last bit, either way."""
            return [(math.nextafter(x, math.inf if k % 3 else -math.inf), math.nextafter(z, math.inf if k % 2 else -math.inf))
                    if 1 < k < 13 else (x, z) for k, (x, z) in enumerate(was(p, i))]
        own = tt.tunnel(p, hill(215.0))
        tt.profile = off
        try:
            other = tt.tunnel(p, hill(215.0))
        finally:
            tt.profile = was
        for (c, _, P), (_, _, Q) in zip(own, other, strict=True):
            np.testing.assert_allclose(np.asarray(P, float), np.asarray(Q, float), atol=1e-9, err_msg=str(c))

    def test_a_portals_pieces_are_triangulated_on_a_tenth_of_a_millimetre(self):
        # (the arch's outer edge is a buffer's: its corners come from the C library's sines, #1618)
        import shapely
        seen, was = [], shapely.constrained_delaunay_triangles

        def looked(poly):
            seen.append(shapely.get_coordinates(poly))
            return was(poly)
        with mock.patch.object(shapely, "constrained_delaunay_triangles", looked):
            tt.tunnel(made(ground=hill(215.0)), hill(215.0))
        c = np.concatenate(seen)
        self.assertGreater(len(c), 40)
        np.testing.assert_array_equal(c, np.round(c, 4))

    def test_the_wing_walls_hold_the_hill_beside_the_cut_and_end_where_it_does(self):
        def ground(xs, ys):
            # (the hill north of the track for 5 m out of the start's mouth, all along the end's; the river's side low)
            xs, ys = np.asarray(xs, float), np.asarray(ys, float)
            return np.where(ys < -3.0, 199.0, np.where((xs > -5.0) | (xs > 20.0), 215.0, 200.2))
        p = made(ground=hill(215.0))
        runs = tt.tunnel(p, ground)
        head = pts_of(runs, tt.ASHLAR)
        hi = 3.0 + tt.SIDE + tt.WING_PAD
        wing = head[np.isclose(head[:, 1], hi - 0.03)]                              # (the north wing's face, inside the cut)
        start, end = wing[wing[:, 0] < 0], wing[wing[:, 0] > 40]
        self.assertAlmostEqual(float(start[:, 0].max()), -tt.HEAD_OUT)              # (from the headwall's face)
        self.assertGreater(float(start[:, 0].min()), -5.0 - tt.WING_STEP)           # (to where the hill beside ends)
        self.assertAlmostEqual(float(end[:, 0].max()), 40.0 + tt.APPROACH, places=6)  # (all the cut's length)
        self.assertAlmostEqual(float(start[:, 2].max()), 200.0 + float(p.top[0]) + tt.HEAD_OVER)  # (no higher than the headwall)
        lo = -tt.SIDE - tt.WING_PAD
        self.assertFalse(np.isclose(head[:, 1], lo + 0.03).any())                  # (the river's side: no wing wall)
        self.assertEqual(len(tt.wing_lines(p)), 4)                                 # (each cut's two sides)
        self.assertAlmostEqual(p.outline().area, p.whole(tt.VAULT_WALL).area)      # (the ground stands on the vault's walls too)
        self.assertGreater(p.outline().area, p.whole().area)

    def test_a_square_tube_has_no_headwall_nor_wings(self):
        runs = tt.tunnel(made(ground=hill(207.0)), hill(207.0))
        self.assertEqual([len(pts_of(runs, c)) for c in (tt.ASHLAR, tt.ARCH, tt.COPING)], [0, 0, 0])

    def test_a_square_tubes_portal_is_its_own_width_the_cutting_walls_are_the_grounds(self):
        p = made(ground=hill(207.0))
        wall = pts_of(tt.tunnel(p, hill(207.0)), tt.HEADWALL)
        self.assertAlmostEqual(float(wall[:, 2].max()), 207.05)
        self.assertAlmostEqual(float(wall[:, 1].min()), -tt.SIDE)
        self.assertAlmostEqual(float(wall[:, 1].max()), 3.0 + tt.SIDE)
        self.assertAlmostEqual(float(wall[:, 2].min()), 199.7)                       # (beside the mouth from the walls' feet)


def u_wall(apex=3.0, low=-2.0, high=5.0, out=-12.0, z=207.0, start=0.0):
    """A wall round mouth a's cutting (the tube runs along x from 0, its tracks at y 0 and 3): its arms at y low and
    high from x out to start, a half ellipse between them whose apex is `apex` m into the tube."""
    c, r = (low + high) / 2, (high - low) / 2
    arc = [(start + (apex - start) * math.cos(a), c + r * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 19)]
    return [(out, low, z)] + [(x, y, z) for x, y in arc] + [(out, high, z)]


class Opening(unittest.TestCase):
    def setUp(self):
        self.U = u_wall()
        self.walls = lambda box: [np.asarray(self.U)]

    def test_a_surveyed_wall_round_a_mouths_cutting_opens_it(self):
        import shapely
        p = tt.opened(made(ground=hill(207.0)), (), self.walls)
        self.assertEqual(p.opening_from, ["survey", None])
        q = p.openings[0]
        half = math.pi * 3.0 * 3.5 / 2
        self.assertAlmostEqual(q.area, 12.0 * 7.0 + half, delta=0.2)
        w = 3.0 + 2 * tt.SIDE
        self.assertAlmostEqual(p.outline().area, 40.0 * w - half, delta=0.2)       # (no roof over its end in the tube)
        self.assertAlmostEqual(p.whole().area, 40.0 * w, places=6)
        m = p.mouths()
        self.assertEqual(len(m), 2)
        a = np.asarray(m[0])
        self.assertGreater(float(a[:, 0].min()), -1e-5)                           # (the face stands on its part in the tube)
        self.assertAlmostEqual(float(a[:, 0].max()), 3.0, places=3)
        self.assertEqual(round(m[1][0][0], 6), 40.0)                               # (the other mouth: the line across)
        ap = p.approaches()
        self.assertIs(ap[0], q)
        self.assertTrue(ap[0].contains(shapely.Point(1.0, 1.5)) and not ap[0].contains(shapely.Point(-5.0, 5.0)))
        self.assertEqual(p.what()["openings"], ["survey", None])

    def test_a_line_across_the_mouth_or_a_round_tube_takes_none(self):
        across = lambda box: [np.array([(0.5, -3.0, 207.0), (0.5, 6.0, 207.0)])]    # (a headwall's line)
        self.assertEqual(tt.opened(made(ground=hill(207.0)), (), across).opening_from, [None, None])
        far = lambda box: [np.asarray(u_wall(apex=3.0, low=10.0, high=16.0))]       # (a wall beside, off the track)
        self.assertEqual(tt.opened(made(ground=hill(207.0)), (), far).opening_from, [None, None])
        self.assertEqual(tt.opened(made(ground=hill(215.0)), (), self.walls).opening_from, [None, None])

    def test_a_fact_opens_a_mouth_the_survey_leaves(self):
        fact = {"at": [0.0, 1.5], "opening": [[x, y] for x, y, _ in self.U], "source": "traced"}
        p = tt.opened(made(ground=hill(207.0)), [fact], lambda box: [])
        self.assertEqual(p.opening_from, ["fact", None])
        elsewhere = {**fact, "opening": [[x + 200.0, y] for x, y, _ in self.U]}
        self.assertEqual(tt.opened(made(ground=hill(207.0)), [elsewhere], None).opening_from, [None, None])
        both = tt.opened(made(ground=hill(207.0)), [fact], self.walls)
        self.assertEqual(both.opening_from, ["survey", None])                      # (the survey's first)

    def test_the_box_reaches_out_under_a_rounded_end_over_the_tracks(self):
        # (the half ellipse starts 2 m out of OSM's portal: at the portal its sides stand 1.53 m from the tracks, 0.5 m
        # further out 1.74 m, CLEAR or more: the box reaches out to there, and its end beside the opening is clear)
        U = u_wall(apex=2.0, low=-2.0, high=5.0, start=-2.0)
        p = tt.opened(made(ground=hill(207.0)), (), lambda box: [np.asarray(U)])
        self.assertEqual((p.opening_from, p.ext), (["survey", None], [0.5, 0.0]))
        self.assertAlmostEqual(float(p.A.p[0, 0]), -0.5)
        self.assertAlmostEqual(p.whole().area, 40.5 * (3.0 + 2 * tt.SIDE), places=6)
        face = pts_of(tt.tunnel(p, hill(207.0)), tt.HEADWALL)
        end = face[np.abs(face[:, 0] + 0.5) < 1e-6]
        self.assertTrue(len(end) and np.all((end[:, 1] <= -1.7 + 1e-6) | (end[:, 1] >= 4.7 - 1e-6)))
        narrow = u_wall(low=-1.5, high=4.5)                                          # (never CLEAR of them: no cutting's end)
        self.assertEqual(tt.opened(made(ground=hill(207.0)), (), lambda box: [np.asarray(narrow)]).opening_from, [None, None])

    def test_in_the_opening_the_cutting_round_it_the_box(self):
        import shapely
        p = tt.opened(made(ground=hill(207.0)), (), self.walls)
        runs = tt.tunnel(p, hill(207.0))
        q = p.openings[0].buffer(-0.01)
        box = pts_of(runs, tt.BOXED).reshape(-1, 3, 3)
        top = box[np.all(np.abs(box[:, :, 2] - (200.0 + tt.BOX)) < 1e-6, axis=1)]
        area = sum(shapely.Polygon(t[:, :2]).area for t in top)
        self.assertAlmostEqual(area, p.outline().area, delta=0.05)                # (the roof is the roofed outline's)
        mids = box.mean(1)
        self.assertFalse(any(q.contains(shapely.Point(x, y)) for x, y, _ in mids))  # (no wall, no roof in the opening)
        floor = pts_of(runs, tt.FLOOR["road"]).reshape(-1, 3, 3).mean(1)
        self.assertFalse(any(q.contains(shapely.Point(x, y)) for x, y, _ in floor))
        face = pts_of(runs, tt.HEADWALL)
        on_u = face[np.abs(face[:, 0]) > 0.01]
        on_u = on_u[on_u[:, 0] < 10.0]
        self.assertAlmostEqual(float(on_u[:, 0].max()), 3.0, places=3)             # (the face on the half circle ...)
        self.assertAlmostEqual(float(on_u[:, 2].min()), 200.0 + tt.BOX)            # (... from the roof up)
        self.assertAlmostEqual(float(on_u[:, 2].max()), 207.05)
        end = face[np.abs(face[:, 0]) < 1e-6]
        self.assertAlmostEqual(float(end[:, 2].min()), 199.7)                      # (the box's end beside it, from the floor)
        self.assertTrue(np.all((end[:, 1] < -1.9) | (end[:, 1] > 4.9)))
        tri = np.asarray(tt.roof(p), float)
        self.assertFalse(any(q.contains(shapely.Point(*t[:, :2].mean(0))) for t in tri))

    def test_the_ground_at_the_rails_in_an_opening_is_no_ground_in_the_tube(self):
        import shapely
        p = tt.opened(made(ground=hill(207.0)), (), self.walls)
        q = p.openings[0]

        def ground(xs, ys):   # (the cutting's floor in the opening, the street over the box elsewhere)
            return np.where(shapely.contains_xy(q, np.asarray(xs, float), np.asarray(ys, float)), 200.0, 207.0)
        self.assertEqual(tt.measure(p, ground)["inside"], 0.0)
        self.assertGreater(tt.measure(made(ground=hill(207.0)), ground)["inside"], 1.0)


class Agree(unittest.TestCase):
    def test_the_metres_where_the_ground_lies_in_the_tube_or_over_the_rails_before_a_mouth(self):
        before, after = ([(-30.0, 0.0), (0.0, 0.0)], Z), ([(40.0, 0.0), (70.0, 0.0)], Z)
        group = [(1, 30.0, 70.0, PTS, Z, before, after)]

        def ground(xs, ys):   # (a slope down into the west mouth from 6 m inside; the east cutting's floor 10 m late)
            xs = np.asarray(xs, float)
            return np.where(xs < 0, 200.0, np.where(xs < 6, 200.0 + xs, np.where(xs <= 50, 207.0, 200.0)))
        p = tt.shaped(tt.plan(group), hill(207.0))
        m = tt.measure(p, ground)
        self.assertEqual(m["inside"], 4.0)        # (rings at 2 and 4 m: the ground under the roof)
        self.assertGreater(m["outside"], 8.0)     # (the rails under the ground from the east portal to 50 m)
        self.assertLess(m["outside"], 11.0)
        flat = tt.measure(p, lambda xs, ys: np.where((np.asarray(xs) >= 0) & (np.asarray(xs) <= 40), 207.0, 200.0))
        self.assertEqual(flat, {"inside": 0.0, "outside": 0.0})
        self.assertEqual(tt.measure(tt.shaped(tt.plan(TWO), hill(207.0)), hill(207.0))["outside"], 0.0)   # (no track known outside)


class File(unittest.TestCase):
    def test_a_tiles_file_holds_its_runs_and_what_each_tunnel_is(self):
        p = made(group=TWO[:1], ground=hill(207.0))
        runs = tt.tunnel(p, hill(207.0))
        header, payload = tile_file.unpack(tt.tunnels_file("e0_n0", "g1", [runs], (-250.0, -250.0, 250.0, 250.0), [p.what()]))
        v = np.array(struct.unpack(f"<{len(payload) // 4}f", payload)).reshape(-1, 3) + np.asarray(header["o"])
        self.assertEqual(sum(r[0] for r in header["runs"]), len(v))
        self.assertEqual([tuple(r[1:4]) for r in header["runs"]], [c for c, _, _ in runs])
        self.assertEqual([r[4] for r in header["runs"]], [1] * (len(runs) - 1) + [0])   # (the tube and the floor inside, the portal out)
        want = np.asarray([p for _, _, P in runs for p in P], float)
        self.assertLess(float(np.abs(v - want).max()), 1e-3)
        self.assertEqual(len(v) % 3, 0)
        self.assertTrue(all(math.isfinite(x) for x in v.ravel().tolist()))
        self.assertEqual({k: header["tunnels"][0][k] for k in ("edges", "shape", "source", "m")},
                         {"edges": [1], "shape": "square", "source": "fitted", "m": 40.0})

    def test_built_in_the_tile_of_its_middle(self):
        p = made(ground=hill(207.0))
        out, found = tt.build([p], hill(207.0), 500.0, 250.0, 250.0)
        self.assertEqual(list(out), [(0, 0)])
        self.assertEqual((found[0]["floor"], found[0]["shape"], found[0]["over"]), ("strip", "square", 7.0))


if __name__ == "__main__":
    unittest.main()
