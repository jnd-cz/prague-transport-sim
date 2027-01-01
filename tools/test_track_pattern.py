# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track pattern in the ground's triangles and in a tile's file (tools/track_pattern.py, #1407): python -P -E tools/test_track_pattern.py."""
from pathlib import Path
import math
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ground_mesh as gm  # noqa: E402
import track_frame as tf  # noqa: E402
import track_pattern as tp  # noqa: E402
from test_track_frame import SWITCH, line, net  # noqa: E402

BOX = (-194.0, -476.0, 306.0, 24.0)      # (a tile of the grid: tools/geo.py tile_box)
SAY = lambda *a: None  # noqa: E731


def pattern(*edges, areas=()):
    graph, styles = net(*edges)
    return tp.Pattern(tf.Frame(graph, tf.document(graph, styles)), list(areas), BOX)


def sheet(x0, x1, y0, y1, nx, ny, z=lambda x, y: 200 + 0.03 * x + 0.2 * np.sin(y)):
    """A sheet of nx x ny rectangles, two triangles each: V mm, F."""
    X, Y = np.meshgrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1), indexing="ij")
    V = np.round(np.column_stack([X.ravel(), Y.ravel(), z(X, Y).ravel()]) * gm.Q).astype(np.int64)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij"))
    a, b, c, d = i * (ny + 1) + j, (i + 1) * (ny + 1) + j, (i + 1) * (ny + 1) + j + 1, i * (ny + 1) + j + 1
    return V, np.concatenate([np.column_stack([a, b, c]), np.column_stack([a, c, d])])


def cut(pat, V, F, cls="bed", draw="setts"):
    n = len(F)
    of = np.full(n, gm.CLASS_IDS[cls]) if isinstance(cls, str) else cls
    dr = np.full(n, draw, object) if isinstance(draw, str) else np.array(draw, object)
    return tp.cut(V, F, of, dr, np.full(n, "", object), pat, SAY)


def area(V, F):
    P = V[F][:, :, :2] / gm.Q
    a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    return (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2


def open_sides(V, F, V0, F0):
    """The sides of only one triangle that do not lie on such a side of the mesh V0, F0: where a corner of one triangle is on a side of another that lacks it."""
    def once(V, F):
        E, n = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0, return_counts=True)
        return V[E[n == 1]][:, :, :2].astype(float)
    out, own = once(V, F), shapely.union_all(shapely.linestrings(once(V0, F0)))
    return out[shapely.distance(shapely.points(out.mean(1)), own) > 1.0].tolist()


class Cut(unittest.TestCase):
    def check(self, V, F, got):
        """What holds of every cut: nothing lost, turned over or raised, and each corner on a side is both triangles'."""
        V2, F2 = got[:2]
        A, B = area(V, F), area(V2, F2)
        self.assertAlmostEqual(B.sum(), A.sum(), places=2)
        self.assertGreater(B.min(), 0)
        c = V2[F2].mean(1)
        P = V[F].astype(float)
        i, k = shapely.STRtree(shapely.polygons(P[:, :, :2])).query(shapely.points(c[:, :2]), predicate="within")
        a, b, d = P[k, 0], P[k, 1], P[k, 2]
        det = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (d[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        x, y = c[i, 0] - a[:, 0], c[i, 1] - a[:, 1]
        u, v = (x * (d[:, 1] - a[:, 1]) - (d[:, 0] - a[:, 0]) * y) / det, ((b[:, 0] - a[:, 0]) * y - x * (b[:, 1] - a[:, 1])) / det
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (d[:, 2] - a[:, 2])
        self.assertLess(np.abs(z - c[i, 2]).max(), 2.0)      # mm
        self.assertEqual(open_sides(V2, F2, V, F), [])

    def test_the_border_between_two_tracks(self):
        V, F = sheet(10, 60, -1.6, 4.8, 9, 3)
        got = cut(pattern(line(0, 100, 0), line(0, 100, 3.2)), V, F)
        self.check(V, F, got)
        V2, F2, *_, kind = got
        self.assertEqual(set(kind[:, 0].tolist()), {tp.PLAIN})
        y = V2[F2][:, :, 1] / gm.Q
        for run, low, high in ((kind[y.mean(1) < 1.6, 1], -1.61, 1.6), (kind[y.mean(1) > 1.6, 1], 1.6, 4.81)):
            self.assertEqual(len(set(run.tolist())), 1)
        self.assertLess(y[y.mean(1) < 1.6].max(), 1.61)       # (no triangle lies on both sides)
        self.assertGreater(y[y.mean(1) > 1.6].min(), 1.59)

    def test_a_border_by_an_edge_joins_it(self):
        V, F = sheet(10, 60, 0, 3.24, 9, 2)                   # (a row of corners at y = 1.62, the border at 1.6)
        got = cut(pattern(line(0, 100, 0), line(0, 100, 3.2)), V, F)
        self.assertEqual(len(got[1]), len(F))
        self.assertEqual(len(set(got[5][:, 1].tolist())), 2)

    def test_junction_setts_begin_where_the_track_says(self):
        pat = pattern((line(0, 100, 0), 0, 1, [[0, 18, "setts", "scheme"], [18, 100, "setts", "junction"]]))
        V, F = sheet(10, 30, -1.2, 1.2, 2, 2)
        for draw, modes in (("setts", {tp.PLAIN, tp.JUNCTION}), ("panels", {tp.PLAIN}), ("embedded", {0}), ("", {0})):
            got = cut(pat, V, F, draw=draw)
            self.check(V, F, got)
            self.assertEqual(set(got[5][:, 0].tolist()), modes)
            if draw == "setts":
                x = got[0][got[1]][:, :, 0] / gm.Q
                self.assertLess(x[got[5][:, 0] == tp.PLAIN].max(), 18.01)
                self.assertGreater(x[got[5][:, 0] == tp.JUNCTION].min(), 17.99)
            else:
                self.assertEqual(len(got[1]), len(F))

    def test_an_area_takes_the_street_and_every_bed(self):
        hole = [(66, 4), (68, 4), (68, 6), (66, 6)]
        ground = shapely.Polygon([(55, -3), (75, -3), (75, 7), (55, 7)], [hole])
        pat = pattern(*SWITCH, areas=[ground])
        for cls, draw in (("survey", "road"), ("bed", "embedded"), ("bed", "panels"), ("wall", "survey:road")):
            V, F = sheet(50, 80, -5, 12.5, 6, 4)
            got = cut(pat, V, F, cls, draw)
            self.check(V, F, got)
            kind, A = got[5], area(*got[:2])
            c = got[0][got[1]].mean(1)[:, :2] / gm.Q
            self.assertAlmostEqual(A[kind[:, 0] == tp.AREA].sum(), ground.area, delta=0.35)     # (within the 3 cm a piece may be moved)
            self.assertTrue((pat.frame.field(*c.T)[kind[:, 0] == tp.AREA] >= 0).all())
            out = kind[~shapely.contains_xy(ground.buffer(0.05), c[:, 0], c[:, 1]), 0]
            self.assertEqual(set(out.tolist()) - ({tp.PLAIN} if draw == "panels" else set()), {0})
        for cls, draw in (("survey", "sidewalk"), ("terrain", ""), ("bed", "")):       # (what an area leaves alone)
            got = cut(pat, V, F, cls, draw)
            self.assertEqual((len(got[1]), int(got[5][:, 0].max())), (len(F), 0))

    def test_an_areas_rows_change_along_the_frames_borders(self):
        pat = pattern(*SWITCH, areas=[shapely.box(50, -4, 80, 12)])
        V, F = sheet(52, 78, -3.5, 11, 5, 4)
        V2, F2, *_, kind = got = cut(pat, V, F, "survey", "road")
        self.check(V, F, got)
        rng, wrong = np.random.default_rng(1), 0.0
        w = rng.dirichlet((1, 1, 1), 12)
        P = V2[F2][:, :, :2] / gm.Q
        for q in w:
            c = (P * q[None, :, None]).sum(1)
            wrong += area(V2, F2)[pat.frame.field(*c.T) != np.where(kind[:, 0] > 0, kind[:, 1], -1)].sum() / len(w)
        self.assertLess(wrong / area(V2, F2).sum(), 0.01)

    def test_each_rail_in_reach_is_one_of_the_triangles_two(self):
        pat = pattern(*SWITCH, areas=[shapely.box(50, -4, 80, 12)])
        V, F = sheet(52, 78, -3.5, 11, 5, 4)
        V2, F2, *_, kind = cut(pat, V, F, "survey", "road")
        P = V2[F2][:, :, :2] / gm.Q
        rng, all_, missed = np.random.default_rng(2), 0, 0
        for w in rng.dirichlet((1, 1, 1), 8):
            c = (P * w[None, :, None]).sum(1)
            near = pat.frame.rails(*c.T)[:, 0]
            d = pat.frame.place(c[:, 0], c[:, 1], np.maximum(near, 0) >> 1)[0]
            on = (near >= 0) & (np.abs(d - np.where(near & 1, 1, -1) * tf.RAIL) < 0.25)
            all_ += area(V2, F2)[on].sum()
            missed += area(V2, F2)[on & (kind[:, 2] != near) & (kind[:, 3] != near)].sum()
        self.assertGreater(all_, 0)
        self.assertLess(missed / all_, 0.05)                  # (where two tracks' rails cross or are nearly one)

    def test_a_side_keeps_to_its_tracks_curve(self):
        r = 20
        pat = pattern([[r * math.sin(a / r), r - r * math.cos(a / r)] for a in range(0, 32)])
        at = lambda s, d: ((r - d) * math.sin(s / r), r - (r - d) * math.cos(s / r))  # noqa: E731
        pts = np.array([[*at(s, d), 200] for s in (2, 9, 16, 23) for d in (-1.2, 1.2)])
        V = np.round(pts * gm.Q).astype(np.int64)
        F = np.array([t for k in range(3) for t in ((2 * k, 2 * k + 2, 2 * k + 1), (2 * k + 1, 2 * k + 2, 2 * k + 3))])
        got = cut(pat, V, F)
        self.check(V, F, got)
        P = got[0][got[1]][:, :, :2] / gm.Q
        d, s = (v.reshape(-1, 3) for v in pat.frame.place(*P.reshape(-1, 2).T, np.zeros(3 * len(P), int)))
        for i, j in ((0, 1), (1, 2), (2, 0)):
            long = np.sqrt(((P[:, i] - P[:, j]) ** 2).sum(1)) > 0.5       # (at the line's own corners s jumps by a few cm)
            m = (P[:, i] + P[:, j]) / 2
            dm, sm = pat.frame.place(*m.T, np.zeros(len(m), int))
            self.assertLess(np.abs(dm - (d[:, i] + d[:, j]) / 2)[long].max(), tp.BEND + 0.002)
            self.assertLess(np.abs(sm - (s[:, i] + s[:, j]) / 2)[long].max(), 0.04)

    def test_neighbours_without_a_pattern_get_the_corners(self):
        # a bed beside a lawn: the border between the two tracks' rows ends on the side they share
        V, F = sheet(10, 40, -1.6, 4.8, 3, 1)
        lawn = V[F].mean(1)[:, 0] / gm.Q > 25
        cls = np.where(lawn, gm.CLASS_IDS["terrain"], gm.CLASS_IDS["bed"])
        got = cut(pattern(line(0, 100, 0), line(0, 100, 3.2)), V, F, cls, np.where(lawn, "grass", "setts"))
        self.check(V, F, got)
        self.assertEqual(set(got[5][got[2] == gm.CLASS_IDS["terrain"], 0].tolist()), {0})
        self.assertAlmostEqual(area(*got[:2])[got[2] == gm.CLASS_IDS["terrain"]].sum(), area(V, F)[lawn].sum(), places=2)

    def test_the_triangles_order_changes_nothing(self):
        pat = pattern(*SWITCH, areas=[shapely.box(50, -4, 80, 12)])
        V, F = sheet(52, 78, -3.5, 11, 5, 4)
        rows = lambda g: sorted((tuple(sorted(map(tuple, g[0][t].tolist()))), *k) for t, k in zip(g[1], g[5].tolist()))  # noqa: E731
        first = rows(cut(pat, V, F, "survey", "road"))
        rng = np.random.default_rng(3)
        for _ in range(3):
            o, v = rng.permutation(len(F)), rng.permutation(len(V))
            back = np.argsort(v)
            self.assertEqual(rows(cut(pat, V[v], back[F[o]], "survey", "road")), first)

    def test_a_tile_and_its_neighbour_share_the_border(self):
        # the lines are found tile by tile: both end at one point of the tiles' border, x = 306
        pat = pattern(line(250, 340, 5.03), line(250, 340, 8.2))
        pat.box = (290.0, -10.0, 320.0, 24.0)
        V, F = sheet(290, 318, 3, 10, 2, 1)
        segs = tp.borders(pat, V, F, np.full(len(F), tp.SETTS))
        on = segs[(segs[:, :, 0] == 306.0) & (segs[:, :, 1] > 0)]
        self.assertEqual(len(on), 2)
        self.assertEqual(on[0].tolist(), on[1].tolist())


    def test_two_blocks_cut_their_border_alike(self):
        # (each block cuts the triangles that reach 10 m over its border, and sees none farther off: what begins there must not reach the border.
        # A junction 11 m from it, then triangles that hand a halving on to the border's long side)
        V = np.array([(306, -7, 200), (306, 18, 200), (291, 5, 200), (281, -7, 200), (281, 18, 200), (330, 5, 200)]) * gm.Q
        F = np.array([(0, 1, 2), (3, 0, 2), (1, 4, 2), (4, 3, 2), (0, 5, 1)])
        cls, draw = np.full(5, gm.CLASS_IDS["survey"]), np.array(["sidewalk", "road", "road", "road", "road"], object)
        more = 0
        for seed in range(4):
            r = np.random.default_rng(seed)
            graph, styles = net(*[[[270 + 2 * i, 6 + (i - 9) * 2 * math.tan(a)] for i in range(19)] for a in r.uniform(-.5, .5, 3)])
            f = tf.Frame(graph, tf.document(graph, styles))
            for end in (294.5, 304, 312):         # (short of the border, by it, over it)
                got = []
                for box in ((-204, -486, 316, 34), (296, -486, 816, 34)):
                    V2, F2 = tp.cut(V, F, cls, draw, np.full(5, "", object), tp.Pattern(f, [shapely.box(272, -2, end, 16)], box), SAY)[:2]
                    got.append({tuple(p) for p in V2[np.unique(F2)].tolist() if p[0] == 306 * gm.Q})
                self.assertEqual(*got)
                more += len(got[0]) > 2
        self.assertGreater(more, 2)                 # (and it is cut where an area lies over it)

    def test_corners_that_fall_together_are_one(self):
        # a sliver a mm wide in a junction: halved, its corners meet
        pat = pattern(line(-20, 60, 0), line(-20, 60, 0.9), line(-20, 60, 1.8), areas=[shapely.box(-10, -5, 50, 6)])
        V = np.array([(0, 0, 200000), (9000, 1, 200000), (9000, 2, 200000), (0, 4000, 200000), (9000, -4000, 200000)])
        F = np.array([(0, 1, 2), (0, 2, 3), (0, 4, 1)])
        V2, F2 = cut(pat, V, F)[:2]
        self.assertEqual(len(np.unique(V2, axis=0)), len(V2))
        self.assertTrue((np.diff(np.sort(F2, 1), axis=1) > 0).all())
        self.assertAlmostEqual(area(V2, F2).sum(), area(V, F).sum(), delta=0.01)


    def test_a_corner_on_a_steep_slivers_side_keeps_its_height(self):
        # (e-1470_n-2084: a bank of 36 cm over 5 mm. A corner rounded where the border crosses lay beside the side, and the bank there 23 mm off)
        pat = pattern(line(-20, 60, 0), line(-20, 60, 3))
        off = []
        for k in range(12):
            a, b = np.array([1000 + 7 * k, 900, 200000]), np.array([1171 + 7 * k, 2140 + 13 * k, 200000])
            c = np.round((a + b) / 2 + np.array([5, -1, -360])).astype(int)
            V = np.array([a, b, c, a - [3000, 0, 0], b + [3000, 0, 0]])
            V2 = cut(pat, V, np.array([(0, 2, 1), (0, 1, 3), (0, 4, 2), (2, 4, 1)]))[0]
            for v in V2.astype(float):
                if (v != V).any(1).all():
                    # (on the bank's edges alone: those of the wide triangles round it are as flat as the street)
                    d = [abs((q - p)[0] * (v - p)[1] - (q - p)[1] * (v - p)[0]) / np.linalg.norm((q - p)[:2]) for p, q in ((a, b), (b, c), (c, a))]
                    off += [min(d)] if min(d) < 1 else []
        self.assertGreater(len(off), 12)
        self.assertLess(max(off), 0.25)       # mm beside the edge


class Section(unittest.TestCase):
    def tile(self):
        pat = pattern(*SWITCH, [[x, -3.2] for x in range(150, -1, -5)], areas=[shapely.box(55, -4, 80, 12)])
        V, F = sheet(20, 100, -5, 13, 16, 9)
        y = V[F].mean(1)[:, 1] / gm.Q
        cls = np.where(y < 4, gm.CLASS_IDS["bed"], gm.CLASS_IDS["survey"])
        draw = np.where(y < 0, "setts", np.where(y < 4, "panels", np.where(y < 9, "road", "sidewalk"))).astype(object)
        V, F, cls, draw, ar, kind = cut(pat, V, F, cls, draw)
        used, fl = np.unique(F, return_inverse=True)
        blob, lay = gm.encode(V[used], fl.reshape(-1, 3), cls, shapely.box(*BOX), draw, ar)
        return pat, (V[used], fl.reshape(-1, 3), cls, draw, kind), blob, lay

    def test_it_reads_back(self):
        pat, (V, F, cls, draw, kind), blob, lay = self.tile()
        whole, layout = tp.add(blob, lay, V, F, cls, kind, pat.frame)
        self.assertEqual(whole[:len(blob)], blob)             # (after what was there)
        self.assertEqual(sum(layout["sections"]), len(whole))
        per, kinds, places = tp.read(whole, layout)
        Vd, by = gm.decode_one(whole, layout)
        want = {}
        for c in tp.CLASSES:
            for t in np.flatnonzero(cls == gm.CLASS_IDS[c]):
                want[(c, tuple(sorted(map(tuple, V[F[t]].tolist()))))] = kind[t].tolist()
        R = np.round(Vd * gm.Q).astype(int)
        modes, runs, n = set(), {}, 0
        for c, ks in per.items():
            for t, k in zip(by[c].tolist(), ks):
                w = want[(c, tuple(sorted(map(tuple, R[t].tolist()))))]
                n += 1
                if not k:
                    self.assertEqual(w[0], 0)
                    continue
                mode, r, a, b = kinds[k]
                modes.add(mode)
                self.assertEqual(mode, w[0])
                self.assertEqual(runs.setdefault(r, w[1]), w[1])     # (the tile's numbers stand for the same runs throughout)
                for q, g in ((a, w[2]), (b, w[3])):
                    self.assertEqual(q >= 0, g >= 0)
                    if q >= 0:
                        self.assertEqual((runs.setdefault(q >> 1, g >> 1), q & 1), (g >> 1, g & 1))
                for v in t:
                    for q in tp.kinds_runs(kinds[k]):
                        d, s = pat.frame.place([Vd[v, 0]], [Vd[v, 1]], [runs[q]])
                        self.assertLess(abs(places[(v, q)][0] / gm.Q - d[0]), 0.00051)
                        self.assertLess(abs((places[(v, q)][1] / gm.Q - s[0] + 6) % 12 - 6), 0.00051)
        self.assertEqual(n, sum(lay["classes"].get(c, 0) for c in tp.CLASSES))
        self.assertEqual(modes, {tp.PLAIN, tp.AREA})
        self.assertEqual(len(places), layout["track"]["places"])

    def test_a_reader_from_before_reads_the_ground(self):
        pat, (V, F, cls, draw, kind), blob, lay = self.tile()
        whole, layout = tp.add(blob, lay, V, F, cls, kind, pat.frame)
        a, b = gm.decode_one(blob, lay, True, True), gm.decode_one(whole, layout, True, True)
        np.testing.assert_array_equal(a[0], b[0])
        for c in a[1]:
            np.testing.assert_array_equal(a[1][c], b[1][c])
        self.assertIsNone(tp.read(blob, lay))

    def test_a_tile_without_tracks_says_so(self):
        pat, (V, F, cls, draw, kind), blob, lay = self.tile()
        whole, layout = tp.add(blob, lay, V, F, cls, np.zeros_like(kind), pat.frame)
        self.assertEqual({k: layout["track"][k] for k in ("format", "kinds", "runs", "places")}, {"format": tp.FORMAT, "kinds": 0, "runs": 0, "places": 0})
        self.assertLess(len(whole) - len(blob), 12)
        self.assertEqual(tp.read(whole, layout)[2], {})

    def test_another_format_is_refused(self):
        _, _, blob, lay = self.tile()
        with self.assertRaises(ValueError):
            tp.read(blob, {**lay, "track": {"format": 99}})


class Bench(unittest.TestCase):
    def test_the_tiles_left_out_of_an_overlay(self):
        """tools/bench/track_tiles.py names the tiles whose bed the page would draw plain: not one in asphalt, not one that has the pattern."""
        sys.path.insert(0, str(Path(__file__).resolve().parent / "bench"))
        import tempfile
        import tile_file
        import track_tiles
        with tempfile.TemporaryDirectory() as d:
            to = Path(d) / "data" / "tiles"
            to.mkdir(parents=True)
            for name, bed, track in (("setts", ["embedded", "setts"], None), ("given", ["grass"], None), ("asphalt", ["embedded"], None),
                                     ("none", [], None), ("done", ["panels"], {"format": tp.FORMAT})):
                layout = {"classes": {"bed": len(bed)}} | ({"draw": {"bed": bed}} if bed else {}) | ({"track": track} if track else {})
                (to / f"{name}.ground.bin").write_bytes(tile_file.pack({"layout": layout}, b""))
            self.assertEqual(track_tiles.plain_beds({"given"}, Path(d)), ["setts"])


class Same(unittest.TestCase):
    def test_the_names_are_the_pages(self):
        text = (Path(__file__).resolve().parent.parent / "src" / "groundDraw.js").read_text(encoding="utf-8")
        kinds = dict(q.split(": ") for q in text.split("export const DTM_KIND = { ")[1].split(" }")[0].split(", "))
        self.assertEqual({k for k, v in kinds.items() if v == "'street'"}, set(tp.STREET))
        beds = [q.split(": ")[0] for q in text.split("export const STYLE_BED_HEX = { ")[1].split(" }")[0].split(", ")]
        self.assertEqual(set(beds), {*tp.PATTERNED, "setts", "embedded"})


if __name__ == "__main__":
    unittest.main()
