# SPDX-License-Identifier: AGPL-3.0-or-later
"""The road edges' stored heights the city's lanes stand on (src/roadHeights.js, #1190): tiles' `network` layers handed
in and dropped, an edge's height and cross slope at a point, on made-up layers (no data needed).

    python -P -E tools/test_road_heights.py
A browser test (a few seconds): the module is the page's, imported as the traffic imports it.
"""
import faulthandler
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# An edge's line along x from (0, 0) (a to b), its stations every 3 m from a and at b where b lies more than half a metre
# past the last: tools/tile_network.py stations. z = 100 + 0.1 u, the rise a metre away 0.02 to the left, -0.05 to the
# right. `ways(lo, n)`: the run of stations lo..lo+n-1 as readNetwork gives it.
CASES = """async () => {
  const { RoadHeights } = await import('/src/roadHeights.js');
  const line = (L) => ({ p: [[0, 0], [L, 0]], s: [0, L], length: L });
  const stations = (L) => { const n = Math.floor(L / 3) + 1, out = []; for (let k = 0; k < n + (L > (n - 1) * 3 + 0.5 ? 1 : 0); k++) out.push(Math.min(k * 3, L)); return out; };
  const run = (edge, L, lo, n) => { const u = stations(L).slice(lo, lo + n);
    return { edge, k0: lo, z: Float64Array.from(u, (v) => 100 + 0.1 * v), left: Float64Array.from(u, () => 0.02), right: Float64Array.from(u, () => -0.05) }; };
  const layer = (ways, roads = 'r1') => ({ header: { roads }, ways });
  const r3 = (v) => (Number.isNaN(v) ? null : Math.round(v * 1000) / 1000);
  const out = {};
  // two tiles sharing station 4 and 5 (a run holds the station before and after its points)
  let H = new RoadHeights({ step: 3, roads: 'r1' });
  const A = line(30);
  H.set('0,0', layer([run(7, 30, 0, 6)]));
  H.set('1,0', layer([run(7, 30, 4, 7)]));
  out.along = [0, 4.5, 10, 16.5, 30].map((u) => r3(H.height(7, A, u, 0)));
  out.across = [[10, 2], [10, -2], [10, 14], [10, 16], [-0.5, 0], [30.5, 0]].map(([x, y]) => r3(H.height(7, A, x, y)));
  out.other = r3(H.height(8, A, 10, 0));
  H.set('1,0', null);
  out.dropped = [10, 13.5, 16.5].map((u) => r3(H.height(7, A, u, 0)));
  // an edge that leaves a tile and comes back: two runs in one tile; the drop takes both
  H = new RoadHeights({ step: 3, roads: 'r1' });
  H.set('0,0', layer([run(7, 30, 0, 3), run(7, 30, 7, 4)]));
  H.set('1,0', layer([run(7, 30, 2, 6)]));
  out.twoRuns = [3, 12, 24].map((u) => r3(H.height(7, A, u, 0)));
  H.set('1,0', null);
  out.twoRunsDropped = [3, 12, 24].map((u) => r3(H.height(7, A, u, 0)));
  H.set('0,0', null);
  out.empty = [H.edges.size, H.byTile.size];
  // b as a station of its own (31 m: 30 and 31) or not (30.3 m: the last is 30)
  H = new RoadHeights({ step: 3, roads: 'r1' });
  H.set('0,0', layer([run(1, 31, 0, 12), run(2, 30.3, 0, 11)]));
  out.ends = [r3(H.height(1, line(31), 30.8, 0)), r3(H.height(2, line(30.3), 30.2, 0))];
  // a layer of another roads build is not read
  const warn = console.warn; console.warn = () => {};
  H = new RoadHeights({ step: 3, roads: 'r1' });
  H.set('0,0', layer([run(7, 30, 0, 11)], 'r2'));
  console.warn = warn;
  out.otherBuild = [H.edges.size, r3(H.height(7, A, 10, 0))];
  return out;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class RoadHeights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        faulthandler.dump_traceback_later(120, exit=True)
        server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
        server.identity, server.rate, server.lan = None, 0, False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.errors = []
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                try:
                    page = browser.new_context().new_page()
                    page.on("pageerror", lambda e: cls.errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/src/roadHeights.js", timeout=60000)
                    cls.r = page.evaluate(CASES)
                finally:
                    browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()

    def test_along_the_line(self):
        """Between two stations the line's height is the straight line between theirs, from either tile's run."""
        self.assertEqual(self.r["along"], [100.0, 100.45, 101.0, 101.65, 103.0])

    def test_across_the_line(self):
        """Beside the line: its height and the slope on that side times the distance; past either end, or farther than
        15 m across, none (the traffic reads the ground there)."""
        self.assertEqual(self.r["across"], [101.04, 100.9, 101.28, None, None, None])
        self.assertIsNone(self.r["other"])

    def test_a_dropped_tile_takes_its_stations(self):
        """With the second tile dropped, the stations only it held answer nothing; the first's still do."""
        self.assertEqual(self.r["dropped"], [101.0, 101.35, None])

    def test_two_runs_of_an_edge_in_one_tile(self):
        """An edge that leaves a tile and comes back has two runs in it: both are read, and a drop takes both."""
        self.assertEqual(self.r["twoRuns"], [100.3, 101.2, 102.4])
        self.assertEqual(self.r["twoRunsDropped"], [100.3, None, 102.4])
        self.assertEqual(self.r["empty"], [0, 0])

    def test_the_last_station(self):
        """b is a station of its own where it lies more than half a metre past the last of the 3 m ones."""
        self.assertEqual(self.r["ends"], [103.08, 103.0])

    def test_another_roads_build_is_not_read(self):
        self.assertEqual(self.r["otherBuild"], [0, None])

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
