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
        return self.page.evaluate("""([tracks, x, y]) => { const f = new M.TrackFrame(tracks.map((p) => ({ p }))), a = f.at(x, y);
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
        self.assertAlmostEqual(d, 1.5)
        self.assertAlmostEqual(s, 50)
        self.assertIsNone(self.place(two, 50, 30))

    def test_a_vertex_between_two_tracks_is_there_for_each(self):
        # a quad each side of the line between two tracks, sharing its two vertices there: y = 0, 1.6, 3.2
        got = self.page.evaluate("""() => {
          const f = new M.TrackFrame([{ p: [[0, 0], [100, 0]] }, { p: [[0, 3.2], [100, 3.2]] }]);
          const P = [[10, 0.2], [20, 0.2], [20, 1.6], [10, 1.6], [20, 3], [10, 3]], pos = new Float32Array(P.flatMap(([x, y]) => [x, 0, -y]));
          const m = { pos, nor: new Float32Array(18).fill(1), col: new Float32Array(18).fill(0.5), idx: new Uint32Array([0, 1, 2, 0, 2, 3, 3, 2, 4, 3, 4, 5]) };
          const o = M.dressBed(m, [0, 0], f, () => 1);
          return { n: o.pos.length / 3, idx: [...o.idx], track: [...o.track], y: [...o.pos].filter((_, i) => i % 3 === 2).map((z) => -z), layer: [...o.layer] };
        }""")
        self.assertEqual(got["n"], 8)
        self.assertEqual(set(got["layer"]), {1})
        for t in range(0, 12, 3):
            y0 = 0 if t < 6 else 3.2
            for v in got["idx"][t:t + 3]:
                self.assertAlmostEqual(got["track"][2 * v], got["y"][v] - y0, places=4)

    def test_the_texels_slopes(self):
        # a layer that rises along v by 1 of 255 a texel in its middle, over 4 m of 8 texels; relief 1 m
        got = self.page.evaluate("""() => { const n = 8, g = new Uint8Array(64); for (let j = 0; j < n; j++) g.fill(100 + 10 * j, j * n, j * n + n);
          return [...M.bedTexels(g, n, 4, [{ along: 4, relief: 1 }])].slice(4 * (3 * n + 3), 4 * (3 * n + 3) + 4); }""")
        slope = 20 / 255 * 2 / 1.0   # (the factor's rise over two texels of 0.5 m)
        self.assertEqual(got[0], 128)
        self.assertAlmostEqual((got[1] - 127.5) / 127.5, slope, delta=0.01)
        self.assertEqual(got[2], 130)


if __name__ == "__main__":
    unittest.main()
