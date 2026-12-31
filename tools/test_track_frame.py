# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tracks' frame (tools/track_frame.py, #1407): python -P -E tools/test_track_frame.py. The rules are those
tools/test_track_surface.py holds the page's prototype to; here also that the order of the edges changes nothing."""
from pathlib import Path
import math
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_frame as tf  # noqa: E402
import track_textures as tt  # noqa: E402


def net(*edges):
    """A graph's document of edges [(points, a, b, styles)] (points alone: no node shared, no style), and its styles."""
    xy, a, b, styles, loose = [], [], [], [], 1000
    for q in edges:
        p, i, j, st = (q + (None,) * 4)[:4] if isinstance(q, tuple) else (q, None, None, None)
        mm = np.round(np.asarray(p, float) * 1000).astype(int)
        xy.append(np.diff(mm, axis=0, prepend=[[0, 0]]).ravel().tolist())
        a.append(loose if i is None else i), b.append(loose + 1 if j is None else j)
        loose += 2
        styles.append(st or [])
    return {"build": "test", "edges": {"xy": xy, "a": a, "b": b}}, styles


def frame(*edges, areas=()):
    graph, styles = net(*edges)
    return tf.Frame(graph, tf.document(graph, styles, areas))


def place(f, x, y):
    """(edge, d, s) of one place, None with no track near."""
    k, own = f.near([x], [y])
    if own[0] < 0:
        return None
    d, s = f.place([x], [y], [own[0] >> 1])
    return int(f.edges[f.S.edge[k[0]]]), float(d[0]), float(s[0])


def line(x0, x1, y, step=5):
    n = max(1, round(abs(x1 - x0) / step))
    return [[x0 + (x1 - x0) * i / n, y] for i in range(n + 1)]


BRANCH = [[50 + 40 * math.sin(a / 40), 40 - 40 * math.cos(a / 40)] for a in range(0, 41)]
SWITCH = [(line(0, 50, 0), 0, 1), (line(50, 150, 0, 10), 1, 2), (BRANCH, 1, 3)]     # (a branch leaves a straight track at x = 50)


class Runs(unittest.TestCase):
    def test_a_straight_track_and_past_its_end(self):
        f = frame(line(0, 100, 0))
        for x, y in ((40, 1.5), (40, -1.5), (101, 1)):
            e, d, s = place(f, x, y)
            self.assertAlmostEqual(d, y)      # (left as the edge is drawn)
            self.assertAlmostEqual(s, x)
        self.assertIsNone(place(f, 50, 30))

    def test_a_curve_keeps_the_distance_across(self):
        r, f = 25, frame([[25 * math.sin(a / 25), 25 - 25 * math.cos(a / 25)] for a in range(0, 40, 2)])
        for at in (5, 13.3, 30):
            for off in (-1.4, -0.72, 0.72, 1.4):
                _, d, s = place(f, (r - off) * math.sin(at / r), r - (r - off) * math.cos(at / r))
                self.assertAlmostEqual(d, off, delta=0.03)
                self.assertAlmostEqual(s, at, delta=0.12)

    def test_the_rows_run_on_through_a_node(self):
        f = frame((line(0, 50.03, 0), 0, 1), (line(120, 50.03, 0), 2, 1))     # (the second drawn against the first)
        self.assertEqual(set(f.run.tolist()), {0})
        s = [place(f, x, 0.5)[2] for x in (49, 50, 51, 52)]
        self.assertEqual(len({round(b - a, 3) for a, b in zip(s, s[1:])}), 1)
        self.assertAlmostEqual(abs(s[1] - s[0]), 1, places=3)
        self.assertAlmostEqual(place(f, 49, 0.5)[1], place(f, 52, 0.5)[1], places=3)      # (one left side)

    def test_a_node_joins_the_two_that_go_on_straightest(self):
        f = frame(*SWITCH)
        run = {int(f.edges[e]): int(r) for e, r in zip(f.S.edge, f.run)}
        self.assertEqual(run, {0: 0, 1: 0, 2: 1})

    def test_at_a_switch_the_main_tracks_rows_go_on(self):
        f = frame(*SWITCH)
        self.assertEqual(place(f, 60, 1.0)[0], 1)              # (nearer the branch, 1.27 m off its line, but in the main's course)
        for x, y in ((62, 1.9), (68, 4.2)):
            e, _, s = place(f, x, y)
            self.assertEqual(e, 2)
            main = f.place([x], [0], [0])[1][0]
            self.assertLess(abs((s - main + 2) % 4 - 2), 0.8)      # (its rows start as the main track's lie)

    def test_two_tracks_of_a_street_share_a_course(self):
        f = frame(line(0, 100, 0), line(100, 0, 3.2))
        self.assertEqual(place(f, 50, 1.5)[0], 0)
        e, d, s = place(f, 50, 1.7)
        self.assertEqual(e, 1)
        self.assertAlmostEqual(d, -1.5)                        # (d + to one side, though it is drawn the other way)
        self.assertAlmostEqual(s, 50)

    def test_two_tracks_of_a_curve_keep_abreast(self):
        arc = lambda r, back: [[r * math.sin(a / 60), 40 - r * math.cos(a / 60)] for a in range(0, 95)][::-1 if back else 1]  # noqa: E731
        f = frame(arc(40, False), arc(36.9, True))
        for a in (0.2, 0.6, 1.0, 1.4):
            (e, _, s), (g, _, t) = (place(f, r * math.sin(a), 40 - r * math.cos(a)) for r in (39.5, 37.4))
            self.assertEqual((e, g), (0, 1))
            self.assertAlmostEqual(s, t, delta=0.04)

    def test_a_track_against_the_one_beside_it_meets_its_rows(self):
        # out along y = 0 with the track beside it, round a half circle, home along y = 100 against the track beside it there: one of
        # the two is turned
        path = line(0, 100, 3.2, 2) + [[100 + 46.8 * math.sin(a / 20), 50 - 46.8 * math.cos(a / 20)] for a in range(1, 63)] + line(100, 0, 96.8, 2)
        f = frame(line(-300, 300, 0), line(-300, 300, 100), path)
        meet = lambda s, t: min(abs((o + 2) % 4 - 2) for o in (s - t, s + t))  # noqa: E731
        for x in (20.4, 80.4):
            for (y, z, want) in ((1.7, 1.5, 0), (98.3, 98.5, 1)):
                (e, _, s), (g, _, t) = place(f, x, y), place(f, x, z)
                self.assertEqual((e, g), (2, want))
                self.assertLess(meet(s, t), 0.02)

    def test_the_frame_is_turned_never_mirrored(self):
        f = frame(*SWITCH, line(150, 0, -3.2), line(0, 90, 3.3))
        for x, y in ((20, 0.4), (70, -0.3), (66, 3.4), (40, -3.0), (20, 3.5)):
            _, d, s = place(f, x, y)
            run = f.near([x], [y])[1][0] >> 1
            dx, sx = (float(v[0]) for v in f.place([x + 0.01], [y], [run]))
            dy, sy = (float(v[0]) for v in f.place([x], [y + 0.01], [run]))
            # (seen from above with x to the right: s along, d to its left)
            self.assertGreater((sx - s) * (dy - d) - (sy - s) * (dx - d), 0.9e-4)

    def test_a_run_that_comes_back_beside_itself_is_two(self):
        # out along y = 0, round a loop, home along y = 3.2
        loop = [[100 + 12 * math.sin(a / 12), 12 - 12 * math.cos(a / 12)] for a in range(0, 66, 2)]
        f = frame((line(0, 100, 0), 0, 1), (loop, 1, 2), ([loop[-1], [90, 3.2]] + line(85, 0, 3.2), 2, 3))
        for x in (20.4, 50.4):
            (e, _, s), (g, _, t) = place(f, x, 1.5), place(f, x, 1.7)
            self.assertEqual((e, g), (0, 2))
            self.assertNotEqual(*(f.near([x], [y])[1][0] >> 1 for y in (1.5, 1.7)))
            self.assertLess(abs((s - t + 2) % 4 - 2), 0.02)

    def test_the_nearest_track_is_followed_not_the_longest(self):
        f = frame(line(0, 300, 0), [[x + 1.3, y] for x, y in line(0, 200, 7.6)], line(0, 100, 4.5))
        (e, _, s), (g, _, t) = place(f, 50, 6.0), place(f, 50, 6.2)
        self.assertEqual((e, g), (2, 1))
        self.assertAlmostEqual((s - t + 2) % 4, 2, delta=0.02)

    def test_a_correction_is_spread(self):
        # a track beside a longer one that ends, then beside another whose rows lie 1.7 m on: in between s gains evenly
        f = frame(line(-300, 40, 0), [[x + 1.7, y] for x, y in line(80, 400, 0)], line(0, 130, 3.2, 2))
        s = [place(f, x, 3.4)[2] for x in np.arange(2, 128, 2.0)]
        self.assertLessEqual(max(abs(b - a - 2) for a, b in zip(s, s[1:])), 2 * tf.SLEW + 1e-6)

    def test_the_periods_are_the_layers(self):
        st = [[0, 5, "setts", "scheme"], [5, 15, "setts", "junction"], [15, 25, "panels", "scheme"], [25, 35, "ballast", "lidar"], [35, 40, "setts", "surface"]]
        L = tt.LAYERS
        want = [L["setts"]["pitch"], L["setts_grey"]["pitch"], L["panels"]["length"], L["ballast"]["sleepers"], L["setts_grey"]["pitch"]]
        for s, p in zip((0, 10, 20, 30, 40), want):
            self.assertAlmostEqual(tf.period(st, s), p)
            self.assertAlmostEqual(tf.WHOLE / p, round(tf.WHOLE / p))     # (s moved by WHOLE changes nothing drawn)
        self.assertAlmostEqual(tf.WHOLE / tf.PERIOD_ELSE, round(tf.WHOLE / tf.PERIOD_ELSE))


class Junctions(unittest.TestCase):
    def test_a_junctions_setts_are_their_own_kind(self):
        f = frame((line(0, 100, 0), 0, 1, [[0, 18, "setts", "scheme"], [18, 100, "setts", "junction"]]))
        self.assertEqual(f.near([10, 17.9, 18.1, 60], [1, 1, 1, -1])[1].tolist(), [0, 0, 1, 1])

    def test_whose_rows_lie_in_a_junction(self):
        f = frame(*SWITCH)
        at = np.array([[60, 0.3], [68, 4.2], [68, 2.6], [75, 5], [68, 7], [70, -3], [100, 30]])
        # (between its rails each its own; between the two, the main track's; past the branch, the branch's; far from both none)
        self.assertEqual(f.field(at[:, 0], at[:, 1]).tolist(), [0, 1, 0, 0, 1, 0, -1])

    def test_the_two_nearest_rails(self):
        f = frame(*SWITCH)
        way = {r: int(f.dir[f.run == r][0]) for r in (0, 1)}
        code = lambda r, left: 2 * r + (left == (way[r] > 0))  # noqa: E731 (left as the edges are drawn)
        # (the main track's left rail, then the branch's right one, that has crossed the track by half)
        self.assertEqual(f.rails([62], [0.8]).tolist(), [[code(0, True), code(1, False)]])
        # at the switch's tip the two tracks' rails are one yet
        self.assertEqual(f.rails([50.5], [0.6]).tolist(), [[code(0, True), code(0, False)]])
        self.assertEqual(f.rails([20, 20], [30, 2.9]).tolist(), [[-1, -1], [code(0, True), code(0, False)]])


class Ties(unittest.TestCase):
    # a junction with much that ties: two tracks and their branches, both at one node, and a track beside them
    NET = [(line(0, 50, 0), 0, 1, [[0, 50, "setts", "junction"]]), (line(50, 150, 0, 10), 1, 2), (BRANCH, 1, 3), (line(150, 50, 3.2), 4, 5), (line(50, 0, 3.2), 5, 6),
           ([[x, 3.2 + y] for x, y in BRANCH], 5, 7), ([[x, -y] for x, y in BRANCH], 1, 8), line(0, 150, 6.4)]

    def test_the_edges_order_and_the_nodes_names_change_nothing(self):
        rng = np.random.default_rng(1407)
        first = None
        at = np.array([[x, y] for x in np.arange(2, 148, 1.3) for y in np.arange(-6, 9, 0.7)])
        for turn in range(6):
            o = list(range(len(self.NET))) if not turn else rng.permutation(len(self.NET)).tolist()
            names = rng.permutation(100) if turn else np.arange(100)
            f = frame(*[(q[0], int(names[q[1]]), int(names[q[2]]), *q[3:]) if isinstance(q, tuple) else q for q in (self.NET[i] for i in o)])
            seg, own = f.near(*at.T)
            got = [own, np.column_stack(f.place(*at.T, own >> 1)), f.field(*at.T), f.rails(*at.T), np.array(o)[f.edges[f.S.edge[seg]]]]
            if first is None:
                first = got
            for a, b in zip(first, got):
                np.testing.assert_array_equal(a, b)      # (to the last bit)

    def test_a_box_changes_nothing(self):
        graph, styles = net(*self.NET)
        doc = tf.document(graph, styles)
        x, y = (v.ravel() for v in np.meshgrid(np.arange(60, 70, 0.7), np.arange(-5, 8, 0.7)))
        whole, part = tf.Frame(graph, doc), tf.Frame(graph, doc, (60 - 15, -5 - 15, 70 + 15, 8 + 15))
        self.assertLessEqual(len(part.edges), len(whole.edges))
        for a, b in ((whole.near(x, y)[1], part.near(x, y)[1]), (whole.field(x, y), part.field(x, y)), (whole.rails(x, y), part.rails(x, y))):
            np.testing.assert_array_equal(a, b)


class File(unittest.TestCase):
    def test_the_document(self):
        area = shapely.Polygon([(0, -2), (20, -2), (20, 2), (0, 2)], [[(5, -1), (6, -1), (6, 1)]])
        graph, styles = net((line(0, 100, 0), 0, 1, [[0, 18, "setts", "surface"], [18, 100, "panels", "scheme"]]))
        doc = tf.document(graph, styles, [area])
        self.assertEqual((doc["format"], doc["graph"], doc["junction"]), (tf.FORMAT, "test", [[[0.0, 18.0]]]))
        self.assertEqual(shapely.Polygon(doc["areas"][0]["p"], doc["areas"][0]["h"]).area, area.area)
        self.assertEqual(len(doc["ph"][0]), 21)

    def test_one_of_another_graph_is_refused(self):
        graph, styles = net(line(0, 100, 0))
        doc = tf.document(graph, styles)
        with self.assertRaises(SystemExit):
            tf.Frame({**graph, "build": "other"}, doc)
        with self.assertRaises(SystemExit):
            tf.Frame(graph, {**doc, "format": 99})

    def test_no_tracks(self):
        self.assertEqual(tf.build([], [], []), [])
        f = frame(line(0, 100, 0))
        self.assertEqual(f.near([], [])[1].tolist(), [])
        self.assertEqual(f.rails([0], [500]).tolist(), [[-1, -1]])
        self.assertEqual(f.field([0], [500]).tolist(), [-1])

    def test_a_track_laid_elsewhere_names_no_run_anew(self):
        far = [[x, 900] for x in range(0, 401, 5)]      # (the longest of all)
        a, b = (tf.document(*net(*n)) for n in (SWITCH, [*SWITCH, far]))
        self.assertEqual(a["run"], b["run"][:len(SWITCH)])
        self.assertEqual(a["ph"], b["ph"][:len(SWITCH)])
        self.assertLess(b["run"][-1], min(a["run"]))    # (and the longer comes first)
        self.assertLess(max(b["run"]), 1 << 53)         # (a number JSON's readers hold)

    def test_the_areas_are_whole(self):
        # an outline that touches itself once rounded, and a hole of 1 cm2
        a = shapely.Polygon([(0, 0), (9, 0), (9, 5), (5, 5), (5, 0.0002), (4.9999, 0.0002), (4.9999, 5), (0, 5)], [[(1, 1), (1.01, 1), (1.01, 1.01), (1, 1.01)]])
        graph, styles = net([[0, 0], [9, 0]])
        got = [shapely.Polygon(q["p"], q["h"]) for q in tf.document(graph, styles, [a])["areas"]]
        self.assertTrue(got and all(q.is_valid for q in got))
        self.assertEqual(sum(len(q.interiors) for q in got), 0)
        self.assertAlmostEqual(sum(q.area for q in got), a.area, delta=0.01)


if __name__ == "__main__":
    unittest.main()
