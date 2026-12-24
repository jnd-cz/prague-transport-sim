# SPDX-License-Identifier: AGPL-3.0-or-later
"""The beds' place in their track's frame and the sheet's texels (src/trackSurface.js, #1407), in a page with no city:
python -P -E tools/test_track_surface.py. A page test: an exclusive turn (tools/heavy.py --expect 1m)."""
from pathlib import Path
import math
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import site  # noqa: E402
import gpu  # noqa: E402
import track_textures as tt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TrackSurface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = site(ROOT)
        url = cls.host.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        importmap = (ROOT / "index.html").read_text(encoding="utf-8").split('<script type="importmap">')[1].split("</script>")[0]
        cls.page.route("**/surface-test*", lambda route: route.fulfill(body=f'<script type="importmap">{importmap}</script>'))
        cls.page.goto(url + "/surface-test?bed=1")
        cls.page.evaluate("async () => { window.M = await import('/src/trackSurface.js'); }")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.host.__exit__(None, None, None)

    def place(self, tracks, x, y):
        return self.page.evaluate("""([tracks, x, y]) => { const f = new M.TrackFrame(tracks.map((t) => (Array.isArray(t) ? { p: t } : t))), a = f.near(x, y);
          return a && [a.edge, ...f.place(a.edge, a.seg, x, y)]; }""", [tracks, x, y])

    def test_a_straight_track(self):
        e, d, s = self.place([[[0, 0], [100, 0]]], 40, 1.5)
        self.assertEqual(e, 0)
        self.assertAlmostEqual(d, 1.5)   # (left as the edge is drawn)
        self.assertAlmostEqual(s, 40)
        self.assertAlmostEqual(self.place([[[0, 0], [100, 0]]], 40, -1.5)[1], -1.5)

    def test_past_an_ends_the_frame_runs_on(self):
        e, d, s = self.place([[[0, 0], [100, 0]]], 101, 1)
        self.assertAlmostEqual(d, 1)
        self.assertAlmostEqual(s, 101)

    def test_a_curve_keeps_the_distance_across(self):
        r, arc = 25, [[25 * math.sin(a / 25), 25 - 25 * math.cos(a / 25)] for a in range(0, 40, 2)]
        for at in (5, 13.3, 30):
            for off in (-1.4, -0.72, 0.72, 1.4):
                x, y = (r - off) * math.sin(at / r), r - (r - off) * math.cos(at / r)
                _, d, s = self.place([arc], x, y)
                self.assertAlmostEqual(d, off, delta=0.03)
                self.assertAlmostEqual(s, at, delta=0.12)

    def test_the_nearer_of_two_tracks_and_none_far_off(self):
        two = [[[0, 0], [100, 0]], [[100, 3.2], [0, 3.2]]]
        self.assertEqual(self.place(two, 50, 1.5)[0], 0)
        e, d, s = self.place(two, 50, 1.7)
        self.assertEqual(e, 1)
        # (the two of a street have one frame, though the second is drawn the other way: s the same abreast, d + to one side)
        self.assertAlmostEqual(d, -1.5)
        self.assertAlmostEqual(s, 50)
        self.assertIsNone(self.place(two, 50, 30))

    def test_the_rows_run_on_through_a_node(self):
        # two edges end to end, the second drawn against the first
        two = [{"p": [[0, 0], [50.03, 0]], "a": 0, "b": 1}, {"p": [[120, 0], [50.03, 0]], "a": 2, "b": 1}]
        s = [self.place(two, x, 0.5)[2] for x in (49, 50, 51, 52)]
        for a, b in zip(s, s[1:]):
            self.assertAlmostEqual(abs(b - a), 1, places=3)
        self.assertAlmostEqual(self.place(two, 49, 0.5)[1], self.place(two, 52, 0.5)[1], places=3)   # (one left side)

    def test_the_two_tracks_of_a_curve_keep_abreast(self):
        def arc(r, back):
            p = [[r * math.sin(a / 60), 40 - r * math.cos(a / 60)] for a in range(0, 95)]
            return p[::-1] if back else p
        two = [arc(40, False), arc(36.9, True)]
        for a in (0.2, 0.6, 1.0, 1.4):
            u = [r * math.sin(a) for r in (39.5, 37.4)], [40 - r * math.cos(a) for r in (39.5, 37.4)]
            (e, _, s), (f, _, t) = (self.place(two, u[0][k], u[1][k]) for k in (0, 1))
            self.assertEqual((e, f), (0, 1))
            self.assertAlmostEqual(s, t, delta=0.04)

    def test_a_track_that_comes_back_beside_itself_is_two(self):
        # out along y = 0, round a loop, home along y = 3.2: the rows abreast of each other are one course
        loop = [[100 + 12 * math.sin(a / 12) * 1.0, 1.6 + 12 - 12 * math.cos(a / 12) - 1.6] for a in range(0, 66, 2)]
        net = [{"p": [[x, 0] for x in range(0, 101, 5)], "a": 0, "b": 1}, {"p": loop, "a": 1, "b": 2},
               {"p": [loop[-1], [90, 3.2]] + [[x, 3.2] for x in range(85, -1, -5)], "a": 2, "b": 3}]
        for x in (20.4, 50.4):
            (e, _, s), (f, _, t) = self.place(net, x, 1.5), self.place(net, x, 1.7)
            self.assertEqual((e, f), (0, 2))
            off = abs(s - t) % 4
            self.assertLess(min(off, 4 - off), 0.02)

    def test_a_run_beside_two_that_run_different_ways(self):
        # out along y = 0 with the track beside it, round a half circle and home along y = 100 against the track beside it there
        path = [[x, 3.2] for x in range(0, 101, 2)] + [[100 + 46.8 * math.sin(a / 20), 50 - 46.8 * math.cos(a / 20)] for a in range(1, 63)] + [[x, 96.8] for x in range(100, -1, -2)]
        net = [[[x, 0] for x in range(-300, 301, 5)], [[x, 100] for x in range(-300, 301, 5)], path]
        for x in (20.4, 80.4):
            (e, _, s), (f, _, t) = self.place(net, x, 1.7), self.place(net, x, 1.5)
            self.assertEqual((e, f), (2, 0))
            meet = lambda s, t: min(abs((o + 2) % 4 - 2) for o in (s - t, s + t))  # noqa: E731 (one of the two is mirrored)
            self.assertLess(meet(s, t), 0.02)
            (e, _, s), (f, _, t) = self.place(net, x, 98.3), self.place(net, x, 98.5)
            self.assertEqual((e, f), (2, 1))
            self.assertLess(meet(s, t), 0.02)

    def test_the_nearest_track_is_followed_not_the_longest(self):
        # the longest 4.5 m to its right, a shorter one 3.1 m to its left whose rows lie 1.3 m on
        net = [[[x, 0] for x in range(0, 301, 5)], [[x + 1.3, 7.6] for x in range(0, 201, 5)], [[x, 4.5] for x in range(0, 101, 5)]]
        (e, _, s), (f, _, t) = self.place(net, 50, 6.0), self.place(net, 50, 6.2)
        self.assertEqual((e, f), (2, 1))
        self.assertAlmostEqual((s - t + 2) % 4, 2, delta=0.02)

    def test_a_beds_rows_are_as_far_apart_as_its_layers(self):
        got = self.page.evaluate("""() => { const f = new M.TrackFrame([{ p: [[0, 0], [10, 0], [20, 0], [30, 0], [40, 0]], styles: [[0, 5, 'setts', 'scheme'], [5, 15, 'setts', 'junction'], [15, 25, 'panels', 'scheme'], [25, 35, 'ballast', 'lidar'], [35, 40, 'setts', 'surface']] }]);
          return [0, 1, 2, 3, 4].map((i) => f._period(0, i)); }""")
        L = tt.LAYERS
        for a, b in zip(got, (L["setts"]["pitch"], L["setts_grey"]["pitch"], L["panels"]["length"], L["ballast"]["sleepers"], L["setts_grey"]["pitch"])):
            self.assertAlmostEqual(a, b)

    def test_at_a_switch_the_main_tracks_rows_go_on(self):
        # a branch leaves a straight track at x = 50 by a curve of 40 m
        branch = [[50 + 40 * math.sin(a / 40), 40 - 40 * math.cos(a / 40)] for a in range(0, 41, 1)]
        net = [{"p": [[0, 0], [50, 0]], "a": 0, "b": 1}, {"p": [[50, 0], [150, 0]], "a": 1, "b": 2}, {"p": branch, "a": 1, "b": 3}]
        self.assertEqual(self.place(net, 60, 1.0)[0], 1)       # (nearer the branch, 1.27 m off its line, but in the main's course)
        for x, y in ((62, 1.9), (68, 4.2)):
            e, _, s = self.place(net, x, y)
            self.assertEqual(e, 2)
            self.assertAlmostEqual(s, x, delta=0.8)            # (its rows start as the main track's lie)

    def test_a_vertex_between_two_tracks_is_there_for_each(self):
        # a quad across two tracks and the line between them, y = 0.2 to 3: cut there, along the whole of it
        got = self.page.evaluate("""() => {
          const f = new M.TrackFrame([{ p: [[0, 0], [100, 0]] }, { p: [[0, 3.2], [100, 3.2]] }]);
          const P = [[10, 0.2], [20, 0.2], [20, 3], [10, 3]], pos = new Float32Array(P.flatMap(([x, y]) => [x, 0, -y]));
          const m = { pos, nor: new Float32Array(12).fill(1), col: new Float32Array(12).fill(0.5), idx: new Uint32Array([0, 1, 2, 0, 2, 3]) };
          const o = M.dressBed(m, [0, 0], f, () => 1);
          return { n: o.pos.length / 3, idx: [...o.idx], track: [...o.track], y: [...o.pos].filter((_, i) => i % 3 === 2).map((z) => -z), layer: [...o.layer] };
        }""")
        self.assertEqual(set(got["layer"]), {1})
        whole = 0
        for t in range(0, len(got["idx"]), 3):
            v = got["idx"][t:t + 3]
            low = max(got["y"][i] for i in v) < 1.61
            self.assertTrue(low or min(got["y"][i] for i in v) > 1.59)   # (no triangle lies on both sides)
            for i in v:
                self.assertAlmostEqual(got["track"][2 * i], got["y"][i] - (0 if low else 3.2), places=4)
            whole += 1
        self.assertEqual(whole, 6)

    def test_a_junctions_setts_are_their_own_kind(self):
        # one straight bed of four quads, 0-40 m; the setts are a junction's from 18 m on
        got = self.page.evaluate("""() => {
          const f = new M.TrackFrame([{ p: [[0, 0], [100, 0]], styles: [[0, 18, 'setts', 'scheme'], [18, 100, 'setts', 'junction']] }]), pos = [], idx = [];
          for (let i = 0; i <= 4; i++) pos.push(10 * i, 0, 1, 10 * i, 0, -1);
          for (let i = 0; i < 4; i++) idx.push(2 * i, 2 * i + 2, 2 * i + 1, 2 * i + 1, 2 * i + 2, 2 * i + 3);
          const n = pos.length, m = { pos: new Float32Array(pos), nor: new Float32Array(n), col: new Float32Array(n), idx: new Uint32Array(idx) };
          const o = M.dressBed(m, [0, 0], f, (r, g, b, junction) => (junction ? 2 : 1)), out = [];
          for (let t = 0; t < o.idx.length; t += 3) { const v = [...o.idx.slice(t, t + 3)]; out.push([Math.max(...v.map((i) => o.pos[3 * i])), new Set(v.map((i) => o.layer[i])).size, o.layer[v[0]]]); }
          return out;
        }""")
        for end, kinds, layer in got:
            self.assertEqual(kinds, 1)   # (a triangle is of one kind: the layer is no number to blend)
            self.assertEqual(layer, 1 if end <= 18.05 else 2)   # (the border is where the track says, not where a triangle ends)

    # a branch leaves a straight track at x = 50 by a curve of 40 m
    SWITCH = [{"p": [[0, 0], [50, 0]], "a": 0, "b": 1}, {"p": [[x, 0] for x in range(50, 151, 10)], "a": 1, "b": 2},
              {"p": [[50 + 40 * math.sin(a / 40), 40 - 40 * math.cos(a / 40)] for a in range(0, 41, 1)], "a": 1, "b": 3}]

    def test_whose_rows_lie_in_a_junction(self):
        got = self.page.evaluate("""([net, at]) => { const f = new M.TrackFrame(net); return at.map(([x, y]) => f.field(x, y)?.edge ?? null); }""",
                                 [self.SWITCH, [[60, 0.3], [68, 4.2], [68, 2.6], [75, 5], [68, 7], [70, -3], [100, 30]]])
        # (between its rails each its own; between the two, the main track's; past the branch, the branch's; far from both none)
        self.assertEqual(got, [1, 2, 1, 1, 2, 1, None])

    def test_the_two_nearest_rails(self):
        def rails(x, y):
            return self.page.evaluate("""([net, x, y]) => { const f = new M.TrackFrame(net); return f.rails(x, y).map((r) => [f.edges.findIndex((q) => q.run === r.run), r.side, r.far]); }""", [self.SWITCH, x, y])
        (e, side, far), (g, other, off) = rails(62, 0.8)
        self.assertEqual((e, side), (0, 1))                    # (the main track's left rail)
        self.assertAlmostEqual(far, 0.08, delta=0.01)
        self.assertEqual((g, other), (2, -1))                  # (then the branch's right one, that has crossed the track by half)
        self.assertAlmostEqual(off, abs(math.hypot(12, 39.2) - 40.72), delta=0.02)
        # at the switch's tip the two tracks' rails are one yet
        self.assertEqual([r[:2] for r in rails(50.5, 0.6)], [[0, 1], [0, -1]])

    def test_a_junctions_rows_change_along_one_line(self):
        # a sheet of large triangles over the switch, all of it a junction's: no triangle has corners in two tracks' rows
        got = self.page.evaluate("""([net]) => {
          const f = new M.TrackFrame(net), pos = [], idx = [], n = 12;
          for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) pos.push(52 + 2 * i, 0, -(-4 + j));
          for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const a = j * (n + 1) + i; idx.push(a, a + 1, a + n + 1, a + 1, a + n + 2, a + n + 1); }
          const k = pos.length, m = { pos: new Float32Array(pos), nor: new Float32Array(k), col: new Float32Array(k), idx: new Uint32Array(idx), inside: new Uint8Array(idx.length / 3).fill(1) };
          const o = M.dressBed(m, [0, 0], f, () => 1);
          let two = 0, all = 0, bare = 0;
          for (let t = 0; t < o.idx.length; t += 3) {
            const v = [...o.idx.slice(t, t + 3)], X = v.map((i) => o.pos[3 * i]), Y = v.map((i) => -o.pos[3 * i + 2]), cx = (X[0] + X[1] + X[2]) / 3, cy = (Y[0] + Y[1] + Y[2]) / 3;
            const runs = new Set(v.map((_, i) => f.field(X[i] + (cx - X[i]) * 0.1, Y[i] + (cy - Y[i]) * 0.1)?.run));
            const area = Math.abs((X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0])) / 2;
            all += area; if (runs.size > 1) two += area;
            if (v.some((i) => o.rails[4 * i] === 0 && o.rails[4 * i + 1] === 0)) bare++;
          }
          return { two: two / all, all, bare };
        }""", [self.SWITCH])
        self.assertAlmostEqual(got["all"], 24 * 12, delta=0.05)
        self.assertLess(got["two"], 0.08)
        self.assertEqual(got["bare"], 0)                       # (each says it is a junction's, with a rail near it or none)

    def test_a_mesh_is_cut_at_an_areas_border(self):
        # a square of 10 m, an area over its left 4 m with a hole of 2 m; two of its corners lie on the area's border
        got = self.page.evaluate("""() => {
          const A = new M.JunctionAreas([[[0, -1, 4, -1, 4, 11, 0, 11], [1, 1, 3, 1, 3, 3, 1, 3]]]);
          const P = [[0, 0], [10, 0], [10, 10], [0, 10]], m = { pos: new Float32Array(P.flatMap(([x, y]) => [x, 0, -y])), nor: new Float32Array(12), col: new Float32Array(12), idx: new Uint32Array([0, 1, 2, 0, 2, 3]) };
          const c = M.cutAtAreas(m, [0, 0], A, 0.5), area = [0, 0];
          c.inside.forEach((i, t) => { const [a, b, d] = [0, 1, 2].map((k) => [c.pos[3 * c.idx[3 * t + k]], -c.pos[3 * c.idx[3 * t + k] + 2]]); area[i] += Math.abs((b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])) / 2; });
          return { has: [A.has(3, 5), A.has(2, 2), A.has(5, 5)], area };
        }""")
        self.assertEqual(got["has"], [True, False, False])
        self.assertAlmostEqual(sum(got["area"]), 100, places=3)     # (nothing lost, nothing twice)
        self.assertAlmostEqual(got["area"][1], 36, delta=0.4)       # (a corner of the hole is cut straight)

    def test_the_areas_of_another_graph_are_not_used(self):
        got = self.page.evaluate("""() => { const areas = [[[0, 0, 4, 0, 4, 4, 0, 4]]], n = (file) => M.areasOf(file, 'abc').areas.length;
          return [n({ format: 1, graph: 'abc', areas }), n({ format: 1, graph: 'abd', areas }), n({ format: 1, areas }), n({ format: 2, graph: 'abc', areas })]; }""")
        self.assertEqual(got, [1, 0, 0, 0])

    def test_the_texels_slopes(self):
        # a layer that rises along v by 1 of 255 a texel in its middle, over 4 m of 8 texels; relief 1 m
        got = self.page.evaluate("""() => { const n = 8, g = new Uint8Array(256); for (let i = 0; i < 64; i++) { const v = 100 + 10 * Math.floor(i / n); g.set([v * 1.1, v, v / 1.1, 255], 4 * i); }
          return [...M.bedTexels(g, n, 4, [{ along: 4, relief: 1 }])].slice(4 * (3 * n + 3), 4 * (3 * n + 3) + 4); }""")
        slope = 20 / 255 * 2 / 1.0   # (the factor's rise over two texels of 0.5 m)
        self.assertEqual(got[0], 128)
        self.assertAlmostEqual((got[1] - 127.5) / 127.5, slope, delta=0.01)
        self.assertEqual(got[2], 130)
        self.assertAlmostEqual(got[3], 127.5 + 255 / 1.2 * math.log(143 / 118), delta=1)   # (ln red / blue)


if __name__ == "__main__":
    unittest.main()
