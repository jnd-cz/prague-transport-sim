# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cross level of every edge (tools/edge_cross_level.py, #715): python -P -E tools/test_edge_cross_level.py"""
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import edge_cross_level as X  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_paths  # noqa: E402

# ours west to east along y 0 (edge 0); the opposite track 4 m to its left in two edges that meet at x 200 (1, 2),
# climbing 1 % all the way; a turnout's leg leaving the opposite track at x 300 towards ours (3)
EDGES = [[(0, 0), (400, 0)], [(0, 4), (200, 4)], [(200, 4), (400, 4)], [(300, 4), (340, 2.5), (400, 2.5)]]
PASSES = [(1, 1, 2, 0)]


def city():
    T = track_paths.Tracks(graph(EDGES, PASSES), [1, -1, -1, -1])
    x0 = [0.0, 0.0, 200.0, 300.0]
    n = [201, 101, 101, 52]
    c = types.SimpleNamespace(T=T, step=2.0, z=[[round(100000 + 10 * (x0[e] + 2 * k)) for k in range(n[e])] for e in range(4)])
    c.height = lambda e, t: X.City.height(c, e, t)
    return c


class LocalPaths(unittest.TestCase):
    def test_only_the_path_reaching_a_survey_edit_changes_key(self):
        c = city()
        c.nodes, c.roads, c.node_tree, c.road_tree = [], [], None, None
        c.areas = [{"l": 0, "r": [[0, -29, 1], [1, -29, 1], [0, -28, 1]]}]
        c.area_tree = X.shapely.STRtree([X.shapely.Polygon(c.areas[0]["r"])])
        with tempfile.TemporaryDirectory() as d:
            store = X.city_cache.Store(d, (), [])
            before = list(X.path_keys(c, [[0], [3]], store))
            c.areas[0]["r"][0][2] = 2
            after = list(X.path_keys(c, [[0], [3]], store))
            self.assertNotEqual(before[0], after[0])
            self.assertEqual(before[1], after[1])


class Beside(unittest.TestCase):
    def test_batch_keeps_gaps_and_orders_ties_by_edge_at_each_station(self):
        c = city()
        stations = [(x, 0., 1., 0.) for x in (350., 1000., 200., 100., 350.)]
        got = X.beside_many(c, {0}, stations)
        self.assertEqual([[o for o, _, _ in row] for row in got], [[4., 2.5], [], [4., 4.], [4.], [4., 2.5]])
        self.assertEqual(got, [X.beside(c, {0}, *s) for s in stations])
        self.assertEqual(X.beside_many(c, set(), []), [])

    def test_the_opposite_track_with_its_offset_and_height(self):
        self.assertEqual(X.beside(city(), {0}, 100.0, 0.0, 1.0, 0.0), [(4.0, 101.0, 1.0)])
        # heading the other way it lies to the right
        self.assertEqual(X.beside(city(), {0}, 100.0, 0.0, -1.0, 0.0), [(-4.0, 101.0, 1.0)])
        # our own path's edges are not beside it
        self.assertEqual(X.beside(city(), {0, 1}, 100.0, 0.0, 1.0, 0.0), [])

    def test_an_edge_that_ended_is_not_beside_the_points_past_its_end(self):
        # 3 m past the node at x 200 edge 1's end is still 5 m away, 4 m to the side: its end's height (102.0) stood
        # in for edge 2's there (102.03), and by more the farther on
        self.assertEqual(X.beside(city(), {0}, 203.0, 0.0, 1.0, 0.0), [(4.0, 102.03, 1.0)])
        self.assertEqual(X.beside(city(), {0}, 197.0, 0.0, 1.0, 0.0), [(4.0, 101.97, 1.0)])
        # at the node both edges are beside it, with one height
        self.assertEqual({(o, z) for o, z, _ in X.beside(city(), {0}, 200.0, 0.0, 1.0, 0.0)}, {(4.0, 102.0)})

    def test_the_track_that_goes_on_is_the_opposite_one(self):
        c = city()
        cands = [X.beside(c, {0}, x, 0.0, 1.0, 0.0) for x in (290.0, 350.0, 360.0, 380.0)]
        # from x 340 the leg runs 2.5 m beside us, nearer than the opposite track's 4 m
        self.assertEqual([sorted(o for o, _, _ in k) for k in cands], [[4.0], [2.5, 4.0], [2.5, 4.0], [2.5, 4.0]])
        off, zs = X.opposite(cands)
        self.assertEqual((off, zs), ([4.0, 4.0, 4.0, 4.0], [102.9, 103.5, 103.6, 103.8]))
        # after a gap nothing goes on: the most parallel, then the nearest
        self.assertEqual(X.opposite([[], [(4.0, 1.0, 1.0), (2.5, 2.0, 0.97)], [(2.5, 2.0, 1.0), (4.0, 1.0, 1.0)], []]),
                         ([None, 4.0, 4.0, None], [None, 1.0, 1.0, None]))


class Levels(unittest.TestCase):
    def test_an_edges_level_between_its_samples(self):
        self.assertAlmostEqual(X.level_at([0, 200, 400], 1.0), 0.001)
        self.assertAlmostEqual(X.level_at([0, 200, 400], 9.0), 0.004)   # (past the last sample: the last)
        self.assertEqual(X.level_at(None, 3.0), 0.0)

    def test_a_lines_cross_level_against_the_edges(self):
        # the line runs edge 0 from its 10 m to 0 against the way it is drawn: the sign turns with it
        levels = [[0, 100, 300, 300, 300, 300], None]
        line = {"route": {"path": [[0, -1, 10.0, 0.0, 0.0, 10.0], [1, 1, 0.0, 6.0, 10.0, 16.0]]},
                "crossLevel": {"path": [-300, -300, -300, -300, 2000, 0, 0, 500, 0]},
                "heights": {"backOff": [3.9, 3.9, 3.9, 3.9, 3.9, 3.9, None, None, None]}}
        r = X.check(levels, line)
        # s 0-6 the same; s 8 the line 20 mm where the edge has 1; s 10 the edge's 0; s 14 on edge 1 the line 5 mm alone
        self.assertEqual((r["samples"], r["same"], r["tilted"], r["tilted_same"]), (9, 7, 6, 4))
        self.assertEqual((round(r["worst"][0], 4), r["worst"][1]), (0.021, 8.0))
        self.assertEqual((r["alone"], r["alone_tilt"], round(r["pair_worst"][0], 4)), (3, 0, 0.021))
        # the differing stretches, the largest first, with whether the line has no track of its own beside it there
        self.assertEqual([(s0, s1, round(d, 4), round(a, 4), round(b, 4), alone) for s0, s1, d, a, b, alone in X.runs(levels, line)],
                         [(8.0, 8.0, 0.021, 0.02, -0.001, False), (14.0, 14.0, 0.005, 0.005, 0.0, True)])


class Paths(unittest.TestCase):
    """An edge is read on its path; the edges of one path share its reading."""

    def test_a_path_is_worked_out_once_for_its_edges(self):
        # (a 20 m path of two 10 m edges, the second drawn against it; the path's cross level rises 0.001 mm a sample)
        chains = {0: (None, [[0, 1, 0, 10, 0, 10], [1, -1, 10, 0, 10, 20]], (0.0, 10.0), 1),
                  1: (None, [[0, 1, 0, 10, 0, 10], [1, -1, 10, 0, 10, 20]], (10.0, 20.0), -1)}
        calls = []

        def build(data, sample, truth, survey):
            calls.append(data)
            return {"path": [100.0 * k for k in range(int(20 / X.CL.STEP) + 1)]}

        saved = X.edge_styles.chain, X.as_line, X.CL.survey_tris, X.CL.build
        X.edge_styles.chain = lambda T, e: chains[e]
        X.as_line = lambda city, e: ({"edge": e}, [], None, None)
        X.CL.survey_tris = lambda areas: []
        X.CL.build = build

        class Town:
            T, sample, truth = None, None, None
        try:
            built = {}
            first, second = X.path_levels(Town, [0, 1])
            self.assertEqual(len(calls), 1)
            X.edge_cross_level(Town, 0, built)
            X.edge_cross_level(Town, 1, built)
            alone = X.edge_cross_level(Town, 1)
        finally:
            X.edge_styles.chain, X.as_line, X.CL.survey_tris, X.CL.build = saved
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(built), 1)
        self.assertEqual(first[:3], [0, 100, 200])
        self.assertEqual(second[:2], [-1000, -900])   # (from its own first node, the path's end: the other sign)
        self.assertEqual(second, alone)


class Join(unittest.TestCase):
    """One value where a tram passes from one edge onto another. Edges of 20 m: 12 samples, the ramp 6.67 mm a sample."""

    def test_a_leg_leaves_a_tilted_junction_with_its_tilt(self):
        # the stem (0) and the through track (1) tilt 27 mm, the leg (2) has no track beside it and reads level
        read = [[2700] * 12, [2700] * 12, None]
        passes = [0, 1, 1, 0, 0, 1, 2, 0]
        self.assertEqual([(round(d, 3), a, b) for d, a, _, b, _ in X.steps(read, passes)], [(0.027, 0, 2)])
        got = X.join(read, [20.0] * 3, passes)
        self.assertEqual(got[:2], read[:2])
        self.assertEqual(got[2], [2700, 2033, 1367, 700, 33, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(X.steps(got, passes), [])

    def test_an_edge_drawn_towards_the_node_reads_the_other_sign(self):
        # the through track drawn against the stem: the same tilt is -27 mm as it is drawn, and nothing changes
        read = [[2700] * 12, [-2700] * 12]
        self.assertEqual(X.steps(read, [0, 1, 1, 1]), [])
        self.assertEqual(X.join(read, [20.0] * 2, [0, 1, 1, 1]), read)
        # and a leg drawn towards the node takes the junction's tilt with its own sign, at its end
        got = X.join(read + [None], [20.0] * 3, [0, 1, 1, 1, 0, 1, 2, 1])
        self.assertEqual(got[2][-5:], [-700, -1367, -2033, -2700, -2700])

    def test_two_edges_that_disagree_meet_half_way(self):
        read = [[6000] * 12, None]
        got = X.join(read, [20.0] * 2, [0, 1, 1, 0])
        self.assertEqual(got[0], [6000] * 6 + [5667, 5000, 4333, 3667, 3000, 3000])
        self.assertEqual(got[1], [3000, 2333, 1667, 1000, 333, 0, 0, 0, 0, 0, 0, 0])

    def test_tracks_that_only_cross_share_nothing(self):
        # a tilted track (0, 1) and a level one (2, 3) through one node: one's cross level is the other's grade
        passes = [0, 1, 1, 0, 2, 1, 3, 0]
        read = [[2700] * 12, [2700] * 12, None, None]
        self.assertEqual(len(X.groups(passes)), 2)
        self.assertEqual(X.join(read, [20.0] * 4, passes), read)

    def test_a_short_edge_between_two_switches(self):
        # 4 m of track between a level node and one that would take 15 mm: it can ramp 13.3 mm, the two nodes give way
        passes = [0, 1, 1, 0, 1, 1, 2, 0]
        got = X.join([None, None, [3000] * 12], [20.0, 4.0, 20.0], passes)
        self.assertEqual(got[1], [83, 750, 1417, 1417])
        self.assertEqual((got[0][-3:], got[2][:3], X.steps(got, passes)), ([0, 83, 83], [1417, 2083, 2750], []))


class Surface(unittest.TestCase):
    """Four tracks 3.5 m apart west to east on a yard that falls 2 % to the south (30 mm across a track), a fifth alone
    60 m north of them."""

    def yard(self, tops=None):
        ys = [0.0, 3.5, 7.0, 10.5, 70.0]
        T = track_paths.Tracks(graph([[(0, y), (60, y)] for y in ys], []), [1] * 5)
        tops = tops or [100.0 + .02 * y for y in ys]
        c = types.SimpleNamespace(T=T, step=2.0, z=[[round(z * 1000)] * 32 for z in tops], styles=[[] for _ in ys],
                                  spans=[[] for _ in ys])
        c.height = lambda e, t: X.City.height(c, e, t)
        return c

    def test_every_track_of_a_yard_takes_its_fall(self):
        # as read: one track tilted 45 mm the wrong way, its neighbours level
        read = [None, [-4500] * 32, None, None, [2000] * 32]
        got, metres = X.surface(self.yard(), read)
        for e in range(4):   # (the left rail the higher one, heading east: -30 mm)
            self.assertTrue(all(abs(v + 3000) <= 2 for v in got[e]), got[e][:4])
        self.assertEqual(got[4], read[4])   # (a track alone keeps what the rule read)
        self.assertEqual(metres, 4 * 62.0)
        # where the four read alike, within BUMP, the rule's own reading stays
        alike = [[-2000] * 32, [-2500] * 32, [-2000] * 32, [-2800] * 32, None]
        self.assertEqual(X.surface(self.yard(), alike), (alike, 0.0))

    def test_a_track_on_another_terrace_is_not_of_the_surface(self):
        # the fourth track a metre up: three are left side by side, and the plane is theirs
        c = self.yard([100.0, 100.07, 100.14, 101.21, 101.4])
        got, _ = X.surface(c, [None, [4000] * 32, None, None, None])
        self.assertTrue(all(abs(v + 3000) <= 2 for v in got[1]))
        self.assertIsNone(got[3])   # (two tracks are no common area: its own reading stays)

    def test_open_track_and_a_level_yard_stay(self):
        c = self.yard()
        c.styles[1] = [[0.0, 60.0, "ballast", "lidar"]]
        read = [[4000] * 32, None, None, None, None]
        self.assertIsNone(X.surface(c, read)[0][1])
        flat = self.yard([100.0, 100.007, 100.014, 100.021, 100.0])   # (0.2 % across: under FLANK)
        self.assertEqual(X.surface(flat, read)[0][:4], [None] * 4)


if __name__ == "__main__":
    unittest.main()
