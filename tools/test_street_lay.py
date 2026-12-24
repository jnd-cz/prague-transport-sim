# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/street_lay.py: the street's line laid on its carriageway. python -P -E tools/test_street_lay.py"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_lay as S  # noqa: E402


def flat(pts):
    """Points (m) as an edge's xy (mm: first absolute, then differences)."""
    a = np.round(np.asarray(pts, dtype=float) * 1000).astype(int)
    return np.concatenate([a[:1], np.diff(a, axis=0)]).ravel().tolist()


def roads(lines, ways=None):
    E = {"a": [], "b": [], "xy": [], "length": [], "way": ways or list(range(len(lines)))}
    for a, b, pts in lines:
        p = np.asarray(pts, dtype=float)
        E["a"].append(a), E["b"].append(b), E["xy"].append(flat(p))
        E["length"].append(int(round(float(np.hypot(*np.diff(p, axis=0).T).sum()) * 1000)))
    P = {e: S.points(E["xy"][e]) for e in range(len(lines))}
    return E, P


def record(e, P, mid_y, half=3.0, src="s", lane=None):
    """A division record of edge e whose carriageway's middle is at y = mid_y (a street running east), `half` m either
    side; a lane across [lane[0], lane[1]] in y where given."""
    n = max(1, int(round(float(np.hypot(*np.diff(P[e], axis=0).T).sum()) / 10)))
    x, y, nx, ny, s = S.frame(P[e], n)
    # (an offset o puts a point at y + ny * o: o = (target - y) / ny)
    off = lambda yy: [int(round((yy - y[k]) / ny[k] * 100)) for k in range(n)]   # noqa: E731
    lo, hi = off(mid_y + half), off(mid_y - half)
    kl, kr = [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]
    r = {"e": e, "n": n, "src": src * n, "kerb": [kl, kr], "strips": []}
    if lane:
        a, b = off(lane[0]), off(lane[1])
        r["strips"].append([0, 1, 0, [min(u, v) for u, v in zip(a, b)], [max(u, v) for u, v in zip(a, b)], "-" * n])
    return r


class Lay(unittest.TestCase):
    def zigzag(self):
        # OSM's line east along y = 0 for 60 m, a 3 m jog north at x 60, on along y = 3; the carriageway straight at
        # y = 1.5 (6 m wide) all along
        return roads([(0, 1, [[0, 0], [60, 0]]), (1, 2, [[60, 0], [62, 3]]), (2, 3, [[62, 3], [122, 3]])], ways=[7, 7, 7])

    def test_a_street_runs_on_through_its_way_s_nodes(self):
        E, P = self.zigzag()
        self.assertEqual(S.streets(E, P, [0, 1, 2]), [[(0, 1), (1, 1), (2, 1)]])

    def test_a_side_street_is_a_street_of_its_own(self):
        E, P = roads([(0, 1, [[0, 0], [50, 0]]), (1, 2, [[50, 0], [100, 0]]), (1, 3, [[50, 0], [50, 50]])])
        got = sorted(S.streets(E, P, [0, 1, 2]))
        self.assertEqual(got, [[(0, 1), (1, 1)], [(2, 1)]])

    def test_a_street_goes_round_a_corner_of_two_edges_but_not_a_junction_s(self):
        corner = [(0, 1, [[0, 0], [50, 0]]), (1, 2, [[50, 0], [50, 50]])]
        E, P = roads(corner)
        self.assertEqual(S.streets(E, P, [0, 1]), [[(0, 1), (1, 1)]])
        E, P = roads(corner + [(1, 3, [[50, 0], [50, -50]])])
        # (a junction: the street from the west ends at it, the north-south one runs through)
        self.assertEqual(sorted(S.streets(E, P, [0, 1, 2])), [[(0, 1)], [(2, -1), (1, 1)]])

    def test_the_laid_line_is_the_carriageway_s_not_osm_s(self):
        E, P = self.zigzag()
        edges = [record(0, P, 1.5), record(1, P, 1.5, src="j"), record(2, P, 1.5)]
        st = S.apply(edges, E, P, log=lambda *_: None)
        self.assertEqual((st["streets laid"], st["edges laid"]), (1, 3))
        ys = []
        for r in edges:
            m, q = S.laid_points(r["laid"])
            ys += [y for x, y in q if 10 < x < 112]
        self.assertLess(max(abs(y - 1.5) for y in ys), 0.15)          # (straight across OSM's jog)
        # (an edge's laid line ends where the next one's begins)
        for r0, r1 in zip(edges, edges[1:]):
            self.assertLess(np.hypot(*(S.laid_points(r0["laid"])[1][-1] - S.laid_points(r1["laid"])[1][0])), 0.01)
        self.assertEqual(edges[0]["street"], [0, 1])

    def test_a_lane_keeps_its_place_moved_onto_the_laid_line(self):
        E, P = self.zigzag()
        edges = [record(0, P, 1.5, lane=(0.0, 3.0)), record(1, P, 1.5, src="j", lane=(0.0, 3.0)), record(2, P, 1.5, lane=(0.0, 3.0))]
        S.apply(edges, E, P, log=lambda *_: None)
        mids = [(a + b) / 2 for r in (edges[0], edges[2]) for a, b in zip(r["strips"][0][3], r["strips"][0][4])]
        self.assertLess(max(abs(v) for v in mids), 15)     # (its middle on the laid line, cm, either side of the jog)
        # (and where the laid line puts it: y = 1.5 on both edges)
        r = edges[2]
        m = (np.arange(r["n"]) + 0.5) * E["length"][2] / 1000 / r["n"]
        p, nrm = S.at(r["laid"], m)
        y = p[:, 1] + nrm[:, 1] * np.asarray([(a + b) / 200 for a, b in zip(r["strips"][0][3], r["strips"][0][4])])
        self.assertLess(np.abs(y - 1.5).max(), 0.05)

    def test_a_lane_s_step_becomes_a_taper_and_the_street_s_ends_hold(self):
        # one straight street of two edges, 200 m; a lane 0 to 3 m left of the middle on the first, 0.6 to 3.6 m on the
        # second: smoothed, it holds its place far from the step and moves across it over metres, not at once
        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [200, 0]])], ways=[5, 5])
        edges = [record(0, P, 0.0, lane=(0.0, 3.0)), record(1, P, 0.0, lane=(0.6, 3.6))]
        st = S.apply(edges, E, P, lanes=(0,), log=lambda *_: None)
        self.assertEqual(st["lanes smoothed along their street"], 1)
        lo = [-v for v in edges[0]["strips"][0][4]] + [-v for v in edges[1]["strips"][0][4]]   # (cm, y of its edge)
        self.assertLess(abs(lo[0] - 0), 8)
        self.assertLess(abs(lo[-1] - 60), 8)
        mid = len(lo) // 2
        self.assertTrue(10 < lo[mid - 1] < 50 and 10 < lo[mid] < 50, lo)   # (between: a taper)
        self.assertTrue(all(b >= a - 1 for a, b in zip(lo, lo[1:])), lo)   # (and it only moves one way)
        # (every station keeps its figure: the division's lists are a station each)
        self.assertTrue(all(len(v) == r["n"] for r in edges for s in r["strips"] for v in s[3:5]))

    def test_a_lane_as_read_keeps_its_place_where_a_ruled_one_is_drawn_out(self):
        # the same step of 0.6 m, both sides of it read from the picture (#556): at the stations beside the step the lane is
        # nearer its own place than a ruled one, one read at half trust between the two
        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [200, 0]])], ways=[5, 5])
        off = {}
        for trust in (0, 0.5, 1.0):
            edges = [record(0, P, 0.0, lane=(0.0, 3.0)), record(1, P, 0.0, lane=(0.6, 3.6))]
            S.apply(edges, E, P, lanes=(0,), log=lambda *_: None, read={0: [trust] * 10, 1: [trust] * 10})
            lo = [-v for v in edges[0]["strips"][0][4]] + [-v for v in edges[1]["strips"][0][4]]
            mid = len(lo) // 2
            off[trust] = max(abs(lo[mid - 1]), abs(lo[mid] - 60))     # (cm: 19, 16 and 12 at W_READ 10)
        self.assertLess(off[1.0], 15)                  # (within 0.15 m of where it was read, half a station from a step of 0.6 m)
        self.assertLess(off[1.0] + 2, off[0.5])
        self.assertLess(off[0.5] + 1, off[0])

    def test_a_lane_that_begins_on_the_left_renumbers_the_ones_beside_it_from_there_on(self):
        # a street of three edges, the last drawn against it; a lane begins on the left along the second (own number 0, the one that
        # runs on is 1) and both go on over the third
        chain, part = [(7, 1), (8, 1), (9, -1)], {(e, d): 0 for e in (7, 8, 9) for d in (1, -1)}
        self.assertEqual(S.numbering(chain, {8: {1: 1}}, part), {(7, 1): 0, (8, 1): 1, (9, 1): 1, (7, -1): 0, (8, -1): 0, (9, -1): 0})
        self.assertEqual(S.numbering(chain, {9: {1: 1}}, part), {(7, 1): 0, (8, 1): 0, (9, 1): 0, (9, -1): 1, (8, -1): 1, (7, -1): 1})
        self.assertEqual(S.numbering(chain, {8: {1: 1}}, {**part, (9, 1): 1})[(9, 1)], 0)      # (another count from there: a new stretch)

        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [200, 0]])], ways=[5, 5])
        one, two = record(0, P, 0.0, lane=(0.0, 3.0)), record(1, P, 0.0, lane=(0.0, 3.0))
        n = one["n"]      # (the lane that runs on: right of the line, 0 to 3 m; the one that begins: 0 to 3 m left of it)
        one["strips"] = [[0, 1, 0, [None] * (n - 4) + [-300] * 4, [None] * (n - 4) + [0] * 4], [0, 1, 1, [0] * n, [300] * n]]
        two["strips"] = [[0, 1, 0, [-300] * n, [0] * n], [0, 1, 1, [0] * n, [300] * n]]
        S.apply([one, two], E, P, lanes=(0,), log=lambda *_: None, first={0: {1: 1}})
        for r in (one, two):
            self.assertLess(max(abs(v) for v in r["strips"][1][3]), 3)
            self.assertLess(max(abs(v + 300) for v in r["strips"][0][3] if v is not None), 3)

    def test_a_lane_is_not_smoothed_where_the_lanes_change(self):
        # the same street through a junction (a side street at x 100) where a second lane begins: lane 0 0.6 m further
        # left past it is another lane and stays there
        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [200, 0]]), (1, 3, [[100, 0], [100, 60]])], ways=[5, 5, 6])
        side = {"e": 2, "n": 6, "src": "s" * 6, "kerb": [[-300] * 6, [300] * 6], "strips": []}
        edges = [record(0, P, 0.0, lane=(0.0, 3.0)), record(1, P, 0.0, lane=(0.6, 3.6)), side]
        edges[1]["strips"].append([0, 1, 1, [-60] * 10, [240] * 10, "-" * 10])
        st = S.apply(edges, E, P, lanes=(0,), log=lambda *_: None)
        self.assertEqual(st["stretches parted where a direction's lanes change"], 1)
        lo = [-v for v in edges[0]["strips"][0][4]] + [-v for v in edges[1]["strips"][0][4]]
        n = edges[0]["n"]
        self.assertTrue(all(abs(v) <= 2 for v in lo[:n]), lo)
        self.assertTrue(all(abs(v - 60) <= 2 for v in lo[n:]), lo)

    def test_a_station_with_no_measure_keeps_the_lane_s_place_at_the_last_measured_one(self):
        # a street east: 100 m surveyed, its lane drifting 0.2 m a station; then 40 m of a junction's mouth with no
        # measure (src j, no kerbs), the lane at the rules' place. The mouth's stations take the lane's place at the last
        # measured station: they do not run on along its drift
        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [140, 0]])], ways=[5, 5])
        edges = [record(0, P, 0.0, lane=(0.0, 3.0)), record(1, P, 0.0, src="j", lane=(0.0, 3.0))]
        for i in (3, 4):
            edges[0]["strips"][0][i] = [v + 20 * k for k, v in enumerate(edges[0]["strips"][0][i])]
        edges[1]["kerb"] = [[None] * 4, [None] * 4]
        S.apply(edges, E, P, lanes=(0,), log=lambda *_: None)
        last = edges[0]["strips"][0][3][-1]
        self.assertGreater(last - edges[0]["strips"][0][3][0], 150)     # (the drift is the lane's: kept)
        self.assertTrue(all(abs(v - last) <= 3 for v in edges[1]["strips"][0][3]), (last, edges[1]["strips"][0][3]))

    def test_a_one_way_street_s_lane_is_not_smoothed_with_a_two_way_one_s(self):
        # a two-way street east (a lane each way either side of its line), going on one-way: its lane about the line.
        # The two are other lanes: the one-way's stays about its line
        E, P = roads([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [200, 0]])], ways=[5, 5])
        two, one = record(0, P, 0.0, lane=(0.0, -3.0)), record(1, P, 0.0, lane=(1.5, -1.5))
        a0, b0 = two["strips"][0][3], two["strips"][0][4]
        two["strips"].append([0, -1, 0, [-v for v in b0], [-v for v in a0], "-" * 10])
        edges = [two, one]
        st = S.apply(edges, E, P, lanes=(0,), log=lambda *_: None)
        self.assertEqual(st["stretches parted where a direction's lanes change"], 2)
        mid = [(u + v) / 2 for u, v in zip(one["strips"][0][3], one["strips"][0][4])]
        self.assertTrue(all(abs(v) <= 3 for v in mid), mid)

    def test_a_side_street_s_end_meets_the_through_street_s_line_at_the_node(self):
        # a street east along y = 0 through a node at x 60 (its carriageway's middle at y 1.5), a side street south from
        # the node (its middle 2 m east of OSM's line): the side street's laid line ends where the through one passes
        E, P = roads([(0, 1, [[0, 0], [60, 0]]), (1, 2, [[60, 0], [120, 0]]), (1, 3, [[60, 0], [60, -80]])], ways=[5, 5, 6])
        n = 8
        side = {"e": 2, "n": n, "src": "s" * n, "kerb": [[-500] * n, [100] * n], "strips": []}   # (right of a to b: west)
        edges = [record(0, P, 1.5), record(1, P, 1.5), side]
        st = S.apply(edges, E, P, log=lambda *_: None)
        self.assertEqual(st["streets whose ends were pinned to their junction's node"], 1)
        main_at = S.laid_points(edges[0]["laid"])[1][-1]
        side_at = S.laid_points(edges[2]["laid"])[1][0]
        self.assertLess(float(np.hypot(*(main_at - side_at))), 0.1)
        self.assertLess(abs(main_at[1] - 1.5), 0.1)

    def test_the_laid_line_keeps_to_a_tight_bend(self):
        # a street on a half circle of 30 m radius in three edges whose stations are 9.4 m apart (weighing a little
        # under 1, which the refit must still pull): its carriageway's middle is OSM's line, and the laid line keeps to
        # it within 1.3 m between its first and last station (a plain fit cuts it by 2.85 m)
        ang = np.linspace(0, np.pi, 91)
        arc = np.stack([30 * np.cos(ang), 30 * np.sin(ang)], axis=1)
        E, P = roads([(0, 1, arc[:31]), (1, 2, arc[30:61]), (2, 3, arc[60:])], ways=[4, 4, 4])
        edges = []
        for e in range(3):
            n = int(round(E["length"][e] / 1000 / 10))
            edges.append({"e": e, "n": n, "src": "s" * n, "kerb": [[-300] * n, [300] * n], "strips": []})
        rec = {r["e"]: r for r in edges}
        length = {e: E["length"][e] / 1000 for e in rec}
        chain = S.streets(E, P, [0, 1, 2])[0]
        T = S.anchors(chain, rec, P, length)[0]
        fx, fy, *_ = S.lay(chain, rec, P, length)
        t = np.linspace(T[0], T[-1], 100)
        self.assertLess(float(np.abs(np.hypot(fx(t), fy(t)) - 30).max()), 1.3)

    def test_a_short_street_keeps_osm_s_line(self):
        E, P = roads([(0, 1, [[0, 0], [20, 0]])])
        edges = [record(0, P, 1.0)]
        st = S.apply(edges, E, P, log=lambda *_: None)
        self.assertNotIn("laid", edges[0])
        self.assertEqual(st["streets too short to lay (OSM's line kept)"], 1)

    def test_simplify_keeps_the_ends_and_the_corner(self):
        q = np.array([[0, 0], [1, 0], [2, 0], [3, 1], [4, 2]], dtype=float)
        self.assertEqual(S.simplify(np.arange(5.0), q).tolist(), [0, 2, 4])


if __name__ == "__main__":
    unittest.main()
