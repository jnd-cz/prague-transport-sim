# SPDX-License-Identifier: AGPL-3.0-or-later
"""The openings through buildings (tools/tile_passages.py, #199): python -P -E tools/test_tile_passages.py.

Made-up blocks on level ground at 200 m, a straight track along y = 0 with its rails at 200 m and the wire 5.5 m over
them: a block over the track, one beside it, one whose wall the trams would reach, a hall over four tracks, a block a
street passes through, one far over and one under the track's level."""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_bridges as tb  # noqa: E402
import tile_canopies as tc  # noqa: E402
import tile_passages as tp  # noqa: E402
import zps_pieces as zp  # noqa: E402
from test_tile_objects import box  # noqa: E402

HW = tb.half_width(float("inf"))
TOP = 200.0 + 5.5 + tp.OVER_WIRE


def track(e, y):
    return e, [(-100.0, y), (0.0, y), (100.0, y)], [200.0] * 3, [5.5] * 3


class Openings(tp.Openings):
    """`one(P)`: cut()'s model (a roof on posts: its roof), the concrete parts' corners together, what was done."""

    def one(self, P):
        out, parts, what = self.cut(P)
        if what and "roof" in what["kinds"]:
            out, parts = parts[0][0], parts[1:]
        plain = [q for q, k, _ in parts if k == tc.PLAIN]
        return out, np.concatenate(plain) if plain else np.zeros((0, 3)), what


def openings(ys=(0.0,), ways=(), roofs=(), known=None, **more):
    return Openings(tb.Tracks([track(e, y) for e, y in enumerate(ys)]), ways, lambda xs, ys: np.full(len(xs), 200.0), roofs, known, **more)


def op_front(ys, P):
    """The front wall at x = -40 of a hall over level tracks."""
    out, _, _ = openings(ys).one(P)
    return out[np.repeat(np.abs(out.reshape(-1, 3, 3)[:, :, 0].mean(axis=1) + 40) < 0.1, 3)]


def area(P):
    T = P.reshape(-1, 3, 3)
    return float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2)


def upright(x, z0, z1, y0=-11.0, y1=9.0):
    """A wall across the hall at x."""
    wall = [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]
    return np.array([wall[i] for i in (0, 1, 2, 0, 2, 3)])


def spanned(P, x, y, z0, z1):
    """How much of the upright line at (x, y) from z0 to z1 the wall in the plane x covers, 0 to 1."""
    T = P.reshape(-1, 3, 3)
    T = T[(np.abs(T[:, :, 0] - x) < 0.06).all(axis=1)]
    wall = shapely.union_all([p for p in (shapely.Polygon(t[:, 1:]) for t in T) if p.area > 1e-6])
    return float(shapely.LineString([(y, z0), (y, z1)]).intersection(wall).length / (z1 - z0))


def inside(P, x0, x1, y0, y1, z0, z1):
    """How many triangles have their middle in a box."""
    m = P.reshape(-1, 3, 3).mean(axis=1)
    return int(((m[:, 0] > x0) & (m[:, 0] < x1) & (m[:, 1] > y0) & (m[:, 1] < y1) & (m[:, 2] > z0) & (m[:, 2] < z1)).sum())


class Canopies(unittest.TestCase):
    def test_osm_s_roofs_and_shelters(self):
        g = [{"lat": a, "lon": b} for a, b in ((0, 0), (0, 4), (3, 4), (3, 0), (0, 0))]
        ways = [{"tags": t, "geometry": g} for t in ({"building": "roof"}, {"building": "yes", "amenity": "shelter"}, {"building": "yes"}, {"amenity": "shelter"})]
        got = tp.canopies(ways + [{"tags": {"building": "roof"}, "geometry": g[:2]}], lambda la, lo: (np.array(lo, float), np.array(la, float)))
        self.assertEqual([p.area for p in got], [12.0, 12.0])


class Buildings(unittest.TestCase):
    def test_a_building_over_the_track_keeps_its_ground_floor_but_for_the_opening(self):
        P = box(-10, -8, 10, 8, 197.5, 215.0)
        out, lining, what = openings().one(P)
        w = HW + tp.SIDE
        self.assertEqual(what["kinds"], ["track"])
        # (two walls lose the opening's width by its height and the foundation's under it; the rest stands from the foot)
        self.assertAlmostEqual(area(P) - area(out), 2 * 2 * w * (TOP - 197.5), delta=0.05)
        self.assertEqual(round(float(out[:, 2].min()), 2), 197.5)
        self.assertEqual(inside(out, -11, 11, -w + 0.01, w - 0.01, 199.6, TOP - 0.01), 0)
        # (the lining: two sides and a ceiling 20 m long)
        self.assertAlmostEqual(area(lining), 20 * (2 * w + 2 * (TOP - 200.0 + tp.FLOOR)), delta=1.0)
        self.assertAlmostEqual(float(lining[:, 2].max()), TOP)
        # (they look into the opening: the ceiling down, a side towards the track)
        for t in lining.reshape(-1, 3, 3):
            n, m = np.cross(t[1] - t[0], t[2] - t[0]), t.mean(axis=0)
            self.assertTrue(n[2] < 0 if abs(n[2]) > abs(n[1]) else n[1] * m[1] < 0)

    def test_the_faces_left_look_the_way_they_did(self):
        P = box(-10, -8, 10, 8, 197.5, 215.0)
        out, _, _ = openings().one(P)
        want = {tuple(np.round(n / np.linalg.norm(n), 3) + 0.0) for n in (np.cross(t[1] - t[0], t[2] - t[0]) for t in P.reshape(-1, 3, 3))}
        got = {tuple(np.round(n / np.linalg.norm(n), 3) + 0.0) for n in (np.cross(t[1] - t[0], t[2] - t[0]) for t in out.reshape(-1, 3, 3))}
        self.assertEqual(got, want)

    def test_a_cut_wall_keeps_its_windows_in_line(self):
        """The page lays a wall's windows along each face's own direction, from the tile's middle (src/tileObjects.js
        buildingArrays): on the files' grid the wall over an opening keeps the model's direction, and what stands beside
        one keeps nearly that."""
        for turn in (0.0, 0.13, 0.31, 0.58):
            c, s = np.cos(turn), np.sin(turn)
            P = box(-10, -8, 10, 8, 197.5, 215.0)
            P[:, :2] = P[:, :2] @ np.array([[c, s], [-s, c]])
            P = np.round(P / tp.GRID) * tp.GRID
            out, _, what = openings().one(P)
            self.assertEqual(what["kinds"], ["track"])
            Q = (np.round(out / tp.GRID) * tp.GRID).reshape(-1, 3, 3)

            def directions(T):
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                n = n[np.abs(n[:, 2]) < 0.3 * np.linalg.norm(n, axis=1)]
                return n[:, :2] / np.linalg.norm(n[:, :2], axis=1)[:, None]
            whole = directions(P.reshape(-1, 3, 3))
            high = directions(Q[Q[:, :, 2].min(axis=1) > TOP - 0.1])
            self.assertGreaterEqual(len(high), 4)
            self.assertLess(np.abs(high[:, None] - whole[None]).max(axis=2).min(axis=1).max(), 1e-9)
            self.assertLess(np.abs(directions(Q)[:, None] - whole[None]).max(axis=2).min(axis=1).max(), 0.004)

    def test_a_canopy_stands_open_at_its_own_height(self):
        P, plan = box(-20, HW + 0.4, 20, 6, 197.5, 203.5), shapely.box(-20, HW, 20, 6)
        out, lining, what = openings(roofs=[plan]).one(P)
        self.assertEqual((what["kinds"], len(lining)), (["roof"], 0))
        self.assertAlmostEqual(float(out[:, 2].min()), 203.5 - tp.EDGE)
        self.assertAlmostEqual(float(out[:, 2].max()), 203.5)
        # (one that reaches into the trams' space loses that much of its roof, and no wall comes down under it)
        out, lining, what = openings(roofs=[plan]).one(box(-20, HW - 0.2, 20, 6, 197.5, 203.5))
        self.assertEqual((what["kinds"], len(lining)), (["beside", "roof"], 0))
        self.assertGreaterEqual(float(out[:, 2].min()), 203.5 - tp.EDGE - 1e-9)
        # (no roof of OSM's over most of it, a track too far, a roof on the ground: a building as every other)
        far = box(-20, HW + 9, 20, 16, 197.5, 203.5)
        for Q, r in ((P, [shapely.box(-20, HW, -5, 6)]), (far, [shapely.box(-20, HW + 9, 20, 16)]), (box(-20, HW + 0.4, 20, 6, 199.0, 200.5), [plan])):
            out, _, what = openings(roofs=r).one(Q)
            self.assertIsNone(what)
            self.assertTrue(np.array_equal(out, Q))

    def test_a_building_beside_the_track_stays_whole(self):
        # (its corners within the 2.5 m that lifted it before #199, clear of the trams)
        P = box(-10, HW + 0.05, 10, 12, 197.5, 215.0)
        out, lining, what = openings().one(P)
        self.assertIsNone(what)
        self.assertIs(out, P)
        self.assertEqual(len(lining), 0)

    def test_a_wall_the_trams_reach_gets_a_recess_of_its_own(self):
        P = box(-10, 1.0, 10, 12, 197.5, 215.0)
        out, lining, what = openings().one(P)
        self.assertEqual((what["kinds"], len(lining)), (["beside"], 0))
        self.assertEqual(inside(out, -9.9, 9.9, 0.9, HW - 0.01, 199.6, TOP - 0.01), 0)
        self.assertGreater(inside(out, -10, 10, HW - 0.02, HW + 0.02, 199.6, TOP), 0)    # (its back wall)
        self.assertEqual(round(float(out[:, 1].min()), 2), 1.0)                            # (over it the wall stands on)

    def test_a_hall_has_one_lintel_a_pier_where_its_tracks_part_and_one_room(self):
        ys = (-6.4, -3.2, 1.8, 5.0)
        P = box(-40, -11, 40, 9, 197.5, 212.0)
        out, lining, what = openings(ys).one(P)
        self.assertGreaterEqual(what["inside"], tp.HALL)
        front = out[np.repeat(np.abs(out.reshape(-1, 3, 3)[:, :, 0].mean(axis=1) + 40) < 0.1, 3)]
        self.assertGreater(inside(front, -41, -39, -1.1, -0.3, 199.6, 204.9), 0)               # (the pier)
        for a, b in ((-7.9, -1.1), (-0.3, 6.5)):                                                # (a door for two tracks each side of it)
            self.assertEqual(inside(front, -41, -39, a, b, 199.6, 204.9), 0)
        self.assertAlmostEqual(float(lining[:, 2].max()), 200.0 + tp.DOOR)                      # (by the rails, not by the wire)
        self.assertEqual(inside(lining, -39.4, 39.4, -7.0, 6.0, 199.5, 204.9), 0)               # (no wall between the tracks)
        # (tracks all 3.2 m apart: a slim pier every second one, counted from each front's own end)
        piers, _ = openings((-6.4, -3.2, 0.0, 3.2, 6.4)).front(shapely.box(-40, -11, 40, 9), np.arange(5), 0.0)
        self.assertEqual(sorted({round(p.centroid.y, 1) for p in piers}), [-4.8, -1.6, 1.6, 4.8])
        self.assertEqual(len(piers), 4)
        self.assertLess(max(p.bounds[3] - p.bounds[1] for p in piers), 0.5)

    def test_a_hall_whose_rails_climb_inside_has_its_ceiling_over_the_highest(self):
        """Žižkov's rails climb 3.3 m from the doors to the far end: the lintel is by the rails at the front, the ceiling by
        the highest inside (samples of the city's hall tracks with a face under 3.2 m over the rail: 1,004, now 48)."""
        ys = (-6.4, -3.2, 1.8, 5.0)
        climb = [(e, [(-100.0, y), (-40.0, y), (30.0, y), (39.0, y)], [200.0, 200.0, 203.3, 203.3], [5.5] * 4) for e, y in enumerate(ys)]
        P = box(-40, -11, 40, 9, 197.5, 212.0)
        op = Openings(tb.Tracks(climb), (), lambda xs, ys: np.full(len(xs), 200.0))
        out, lining, what = op.one(P)
        self.assertEqual(what["kinds"], ["track"])
        self.assertAlmostEqual(float(lining[:, 2].max()), 203.3 + tp.DOOR)
        T = lining.reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        flat = np.abs(n[:, 2]) > 0.9 * np.linalg.norm(n, axis=1)
        self.assertTrue(flat.any())
        self.assertAlmostEqual(float(T[flat][:, :, 2].min()), 203.3 + tp.DOOR)      # (no part of it at the lintel's height)
        # (the doors stay as high as they were, and over them is the building's own wall alone: a second one in its plane
        # showed through it in patches)
        front = out[np.repeat(np.abs(out.reshape(-1, 3, 3)[:, :, 0].mean(axis=1) + 40) < 0.1, 3)]
        self.assertAlmostEqual(area(front), area(op_front(ys, P)), places=3)
        self.assertGreater(spanned(out, -40.0, 0.0, 200.0 + tp.DOOR, 203.3 + tp.DOOR), 0.99)
        for x in (-40.0, 40.0):
            self.assertFalse((np.abs(T[~flat][:, :, 0] - x) < 0.1).all(axis=1).any())
        self.assertEqual(inside(lining, -39.4, 38.5, -7.0, 6.0, 199.5, 203.3 + tp.DOOR - 0.1), 0)

    def test_a_halls_partition_is_open_to_the_ceiling_and_its_sides_end_under_a_sloping_roof(self):
        """Žižkov's inner wall hung 2.6 m over the last tracks, cut at the doors' lintel; the room's sides, level for 2 m
        each, stood up to 0.5 m through the roof."""
        climb = [(e, [(-100.0, y), (-40.0, y), (30.0, y), (39.0, y)], [200.0, 200.0, 203.3, 203.3], [5.5] * 4) for e, y in enumerate((-3.2, 1.8))]
        P = box(-40, -11, 40, 9, 197.5, 212.0)
        P[:, 2] = np.where(P[:, 2] > 200, 209.0 - 0.3 * P[:, 1], P[:, 2])     # (a roof from 212.3 down to 206.3 m)
        wall = [(30.0, -11.0, 197.5), (30.0, 9.0, 197.5), (30.0, 9.0, 206.3), (30.0, -11.0, 212.3)]
        P = np.concatenate([P, np.array([wall[i] for i in (0, 1, 2, 0, 2, 3)])])
        out, lining, what = Openings(tb.Tracks(climb), (), lambda xs, ys: np.full(len(xs), 200.0)).one(P)
        self.assertEqual(what["kinds"], ["track"])
        self.assertEqual(inside(out, 29.9, 30.1, -4.4, 3.0, 199.5, 207.0), 0)
        self.assertGreater(inside(out, 29.9, 30.1, -10.9, -6.0, 199.5, 207.0), 0)    # (beside the tracks it stays)
        self.assertGreater(inside(out, -40.1, -39.9, -4.4, 3.0, 205.1, 207.0), 0)     # (and the front over its doors)
        self.assertLess(float((lining[:, 2] - (209.0 - 0.3 * lining[:, 1])).max()), 0.02)

    def test_a_halls_posts_stand_clear_of_the_trams_at_its_doors_and_its_partition(self):
        """Off the grid, a post ended up to INTO inside the trams' space: 1.17 m from a track's axis."""
        a = np.radians(17.0)
        turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        ys, worst = (-6.4, -3.2, 1.8, 5.0), np.inf
        P = np.concatenate([box(-40, -11, 40, 9, 197.5, 212.0), upright(10.0, 197.5, 212.0)])
        for shift in np.arange(0.0, 0.05, 0.01):
            def at(x, y, shift=shift):
                return tuple((turn @ [x, y + shift]).tolist())
            climb = [(e, [at(x, y) for x in (-100.0, -40.0, 30.0, 39.0)], [200.0, 200.0, 203.3, 203.3], [5.5] * 4) for e, y in enumerate(ys)]
            Q = P.copy()
            Q[:, :2] = np.round((turn @ P[:, :2].T).T / tp.GRID) * tp.GRID
            out, _, what = Openings(tb.Tracks(climb), (), lambda xs, ys: np.full(len(xs), 200.0)).one(Q)
            self.assertEqual(what["kinds"], ["track"])
            back = (turn.T @ out[:, :2].T).T - [0.0, shift]
            for x in (-40.0, 10.0):
                q = back[(np.abs(back[:, 0] - x) < 0.3) & (out[:, 2] > 200.5) & (out[:, 2] < 208.2)]
                self.assertGreater(len(q), 0)
                worst = min(worst, float(np.abs(q[:, 1][:, None] - ys).min()))
        self.assertGreater(worst, HW + tp.SIDE - tp.INTO_RECESS - 0.03)

    def test_a_halls_wall_up_to_a_higher_roof_and_one_by_its_front_stay(self):
        climb = [(e, [(-100.0, y), (-40.0, y), (30.0, y), (39.0, y)], [200.0, 200.0, 203.3, 203.3], [5.5] * 4) for e, y in enumerate((-3.2, 1.8))]
        # (the back part's roof, 206 m, is under the ceiling, 208.3 m: the step up to it at x = 20 is the roof's)
        P = np.concatenate([box(-40, -11, 20, 9, 197.5, 212.0), box(20, -11, 40, 9, 197.5, 206.0), upright(-39.4, 197.5, 212.0)])
        out, _, what = Openings(tb.Tracks(climb), (), lambda xs, ys: np.full(len(xs), 200.0)).one(P)
        self.assertEqual(what["kinds"], ["track"])
        self.assertGreater(spanned(out, 20.0, 0.0, 206.1, 208.2), 0.9)
        self.assertLess(spanned(out, 20.0, 0.0, 203.0, 205.2), 0.01)
        self.assertGreater(spanned(out, -39.4, 0.0, 205.2, 208.2), 0.9)

    def test_a_halls_room_goes_through_a_slit_between_its_parts(self):
        ys = (-3.2, 1.8)
        climb = [(e, [(-100.0, y), (-40.0, y), (30.0, y), (39.0, y)], [200.0, 200.0, 203.3, 203.3], [5.5] * 4) for e, y in enumerate(ys)]
        P = np.concatenate([box(-40, -11, -0.2, 9, 197.5, 212.0), box(0.2, -11, 40, 9, 197.5, 212.0)])
        out, lining, _ = Openings(tb.Tracks(climb), (), lambda xs, ys: np.full(len(xs), 200.0)).one(P)
        for wall in (out, lining):
            self.assertEqual(sum(spanned(wall, x, y, 200.0, 208.0) for x in (-0.2, 0.2) for y in ys), 0)

    def test_a_halls_side_wall_follows_a_ridge_and_a_step(self):
        P = box(-40, -11, 40, 9, 197.5, 203.0)
        top = [(-40.0, 203.0), (0.0, 207.0), (40.0, 203.0)]
        roof = [np.array([[x0, -11, z0], [x1, -11, z1], [x1, 9, z1], [x0, -11, z0], [x1, 9, z1], [x0, 9, z0]]) for (x0, z0), (x1, z1) in zip(top[:-1], top[1:])]
        T = P.reshape(-1, 3, 3)
        P = np.concatenate([T[~(T[:, :, 2] > 202).all(axis=1)].reshape(-1, 3), *roof])
        _, lining, _ = openings((-3.2, 1.8)).one(P)
        y = float(lining[:, 1].max())
        for x, top in ((-39.0, 203.1), (-20.0, 205.0), (0.5, 205.0), (30.0, 204.0)):     # (up to the ceiling or the roof)
            self.assertGreater(spanned(lining[:, [1, 0, 2]], y, x, 200.0, top), 0.99)
        # (and a step of it, within FINE)
        for step in (0.7, 1.3):
            P = np.concatenate([box(-40, -11, step, 9, 197.5, 203.0), box(step, -11, 40, 9, 197.5, 207.0)])
            _, lining, _ = openings((-3.2, 1.8)).one(P)
            y = float(lining[:, 1].max())
            self.assertLess(spanned(lining[:, [1, 0, 2]], y, step - 0.3, 203.0, 205.0), 0.01)
            self.assertGreater(spanned(lining[:, [1, 0, 2]], y, step + 0.3, 200.0, 205.0), 0.99)
            for x in np.arange(step - 0.29, step - 0.01, 0.04):      # (none of it stands through the lower roof)
                self.assertLess(spanned(lining[:, [1, 0, 2]], y, x, 203.0, 205.0), 0.02)

    def test_what_lies_over_or_under_the_tracks_level_is_not_touched(self):
        for z0, z1 in ((206.0, 215.0), (190.0, 199.0)):
            self.assertIsNone(openings().one(box(-10, -8, 10, 8, z0, z1))[2])

    def test_a_model_osm_does_not_know_with_its_roof_under_the_wire_is_no_more(self):
        low, high, here = box(-10, -8, 10, 8, 197.5, 204.0), box(-10, -8, 10, 8, 197.5, 215.0), shapely.box(-10, -8, 10, 8)
        self.assertEqual(openings(known=[]).one(low)[2]["kinds"], ["gone"])
        self.assertEqual(len(openings(known=[]).one(low)[0]), 0)
        for P, known in ((low, [here]), (low, None), (high, [])):
            out, _, what = openings(known=known).one(P)
            self.assertEqual(what["kinds"], ["track"])
            self.assertTrue(len(out))

    def test_a_low_roof_over_a_track_stays_whole(self):
        P = box(-10, -8, 10, 8, 197.5, 204.0)
        out, lining, what = openings().one(P)
        self.assertEqual(what["kinds"], ["track"])
        self.assertLessEqual(float(lining[:, 2].max()), 204.0 + 1e-6)
        top = lambda X: area(X[np.repeat(X.reshape(-1, 3, 3)[:, :, 2].min(axis=1) > 203.9, 3)])  # noqa: E731
        self.assertAlmostEqual(top(out), top(P))
        self.assertEqual(inside(out, -11, 11, -1.0, 1.0, 199.6, 203.9), 0)

    def test_a_street_that_ends_at_the_wall_goes_through_it(self):
        P = box(-10, 20, 10, 32, 197.5, 215.0)
        way = (shapely.LineString([(0, 20.1), (0, 29.5)]), "road", tp.ROAD_WIDE, tp.ROAD_HIGH, 1)
        out, _, what = openings(ways=[way]).one(P)
        self.assertEqual(what["kinds"], ["road"])
        self.assertAlmostEqual(area(P) - area(out), 2 * tp.ROAD_WIDE * (tp.ROAD_HIGH + 2.5), delta=0.3)

    def test_a_street_wholly_inside_opens_nothing(self):
        way = (shapely.LineString([(0, 25), (0, 28)]), "road", tp.ROAD_WIDE, tp.ROAD_HIGH, 1)
        self.assertIsNone(openings(ways=[way]).one(box(-10, 20, 10, 32, 197.5, 215.0))[2])

    def test_streets_and_their_walks(self):
        road = (shapely.LineString([(0, -20), (0, 20)]), "road", tp.ROAD_WIDE, 3.3, 1)
        walk = (shapely.LineString([(5, -20), (5, 20)]), "walk", tp.WALK_WIDE, tp.WALK_HIGH, 2)
        P = box(-10, -8, 10, 8, 197.5, 215.0)
        far = (500.0,)
        out, lining, what = openings(far, [road, walk]).one(P)
        self.assertEqual(what["kinds"], ["road", "walk"])
        self.assertAlmostEqual(area(P) - area(out), 2 * (tp.ROAD_WIDE * (3.3 + 2.5) + tp.WALK_WIDE * (tp.WALK_HIGH + 2.5)), delta=0.05)
        self.assertIsNone(openings(far, [walk]).one(P)[2])     # (a walkers' passage alone: closed)

    def test_a_street_and_a_track_meet_without_a_wall_between(self):
        road = (shapely.LineString([(-20, 3), (20, 3)]), "road", tp.ROAD_WIDE, 3.3, 1)
        out, lining, what = openings(ways=[road]).one(box(-10, -8, 10, 8, 197.5, 215.0))
        self.assertEqual(what["kinds"], ["road", "track"])
        w = HW + tp.SIDE
        self.assertEqual(inside(lining, -9, 9, 3 - tp.ROAD_WIDE / 2 + 0.05, w - 0.05, 199.6, 203.2), 0)
        self.assertGreater(inside(lining, -9, 9, w - 0.01, w + 0.01, 203.3, TOP), 0)       # (over the street's ceiling)

    def test_osms_passages(self):
        geometry = [{"lat": 0.0, "lon": 0.0}, {"lat": 0.0, "lon": 9.0}]
        ways = [{"id": 1, "geometry": geometry, "tags": {"highway": "residential", "tunnel": "building_passage", "maxheight": "3.1"}},
                {"id": 2, "geometry": geometry, "tags": {"highway": "tertiary", "tunnel": "building_passage", "maxheight": "default"}},
                {"id": 3, "geometry": geometry, "tags": {"highway": "footway", "tunnel": "building_passage"}},
                {"id": 4, "geometry": geometry, "tags": {"highway": "service", "tunnel": "building_passage"}},
                {"id": 5, "geometry": geometry, "tags": {"highway": "residential", "tunnel": "yes"}}]
        got = tp.passage_ways(ways, lambda la, lo: (np.asarray(lo, float), np.asarray(la, float)))
        self.assertEqual([(k, round(h, 2), i) for _, k, _, h, i in got],
                         [("road", 3.3, 1), ("road", tp.ROAD_HIGH, 2), ("walk", tp.WALK_HIGH, 3)])

    def test_a_passage_that_is_indoors_is_not_opened(self):
        road = (shapely.LineString([(0, -20), (0, 20)]), "road", tp.ROAD_WIDE, 3.3, 7)
        P = box(-10, -8, 10, 8, 197.5, 215.0)
        self.assertEqual(openings((500.0,), [road]).one(P)[2]["kinds"], ["road"])
        self.assertIsNone(openings((500.0,), [road], closed={7: "arcade"}).one(P)[2])
        # (OSM's way split since: the build stops, it does not open the piece with the new number)
        with self.assertRaisesRegex(ValueError, "arcade .way 8"):
            openings((500.0,), [road], closed={7: "arcade", 8: "arcade"})

    def test_a_model_the_survey_does_not_have_is_no_more(self):
        P, walk = box(-10, 1.0, 10, 12, 197.5, 215.0), shapely.box(-30, 12.5, 30, 14)
        there = zp.Pieces(walks=[walk], buildings=[shapely.box(-10, 2.0, 10, 12)])
        self.assertEqual(openings(known=[], survey=zp.Pieces(walks=[walk])).one(P)[2]["kinds"], ["gone"])
        for known, survey in (([], there), ([shapely.box(-10, 2, 10, 12)], zp.Pieces(walks=[walk])), ([], zp.Pieces()), ([], None)):
            self.assertEqual(openings(known=known, survey=survey).one(P)[2]["kinds"], ["beside"])


if __name__ == "__main__":
    unittest.main()
