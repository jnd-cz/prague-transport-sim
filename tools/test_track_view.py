# SPDX-License-Identifier: AGPL-3.0-or-later
"""What lies by a route, found on the track graph's edges (src/trackView.js, #1193): nearest, passes and
nearestOnHeading in the route's s through its pieces, a piece against its edge, a route taking one edge twice, a piece
covering part of its edge, the route made again, at() from the graph, a replaced ride's view let go; on a made-up graph
(no data needed).

    python -P -E tools/test_track_view.py
A browser test (a few seconds): the module is the page's, imported as the page imports it.
"""
import faulthandler
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# Edge 0 from (0, 0) east to (100, 0), edge 1 from (100, 0) north to (100, 100), a point every 10 m. Routes: A along both
# (s 0-200); C back along both against their edges (edge 1 from 100 to 0, then edge 0); B out and back on edge 0's
# stretch 20-80 m; D on edge 0's first 40 m only.
CASES = """async () => {
  const { trackView, lineGraph } = await import('/src/trackView.js');
  const line = (a, b, n) => Array.from({ length: n }, (_, i) => [a[0] + ((b[0] - a[0]) * i) / (n - 1), a[1] + ((b[1] - a[1]) * i) / (n - 1)]);
  const { graph } = lineGraph([line([0, 0], [100, 0], 11), line([100, 0], [100, 100], 11)]);
  const route = (ps) => {
    let s = 0;
    const pieces = ps.map(([edge, dir, from, to]) => { const s0 = s; s += Math.abs(to - from); return { edge, dir, from, to, s0, s1: s, k: (to - from) / (s - s0) }; });
    return { length: s, pieces, placeAt(q, out = {}) {
      const p = pieces.find((o) => q >= o.s0 - 1e-9 && q <= o.s1 + 1e-9);
      if (!p) return null;
      out.edge = p.edge; out.off = p.from + (q - p.s0) * p.k; out.dir = p.dir; return out;
    } };
  };
  const A = route([[0, 1, 0, 100], [1, 1, 0, 100]]), C = route([[1, -1, 100, 0], [0, -1, 100, 0]]);
  const B = route([[0, 1, 20, 80], [0, -1, 80, 20]]), D = route([[0, 1, 0, 40]]);
  const r2 = (o) => (o ? [Math.round(o.d * 100) / 100, Math.round(o.s * 100) / 100] : null);
  let cur = A;
  const V = trackView(graph, () => cur);
  const r = {};
  r.nearest = [V.nearest(50, 2), V.nearest(102, 50), V.nearest(80, 30), V.nearest(50, 60)].map(r2);
  const out = { d: 0, s: 0 };
  r.into = V.nearest(50, 2, out) === out;
  r.short = r2(V.nearest(97, 20, null, 2.9));
  r.reach = [[3, 2.9], [2.9, 2.9], [9, 8], [9, 9]].map(([d, r]) => r2(V.nearestOnHeading(50, d, 1, 0, 0.5, r)));
  r.heading = [V.nearestOnHeading(50, 2, 1, 0), V.nearestOnHeading(50, 2, -1, 0)].map(r2);
  const along = V.nearestOnHeading(50, 2, 1, 0, 0.5, 40, out);
  r.headingInto = [along === out, r2(out), V.nearestOnHeading(50, 2, -1, 0, 0.5, 40, out)];
  r.at = [V.at(150), V.at(50)].map((p) => [p.x, p.y, p.hx, p.hy].map((v) => Math.round(v * 100) / 100));
  r.length = V.length;
  const made = V.made;
  cur = C;
  r.remade = [r2(V.nearest(50, 2)), r2(V.nearestOnHeading(50, 2, -1, 0)), r2(V.nearestOnHeading(50, 2, 1, 0))];
  r.remade.unshift(V.made - made); // (indexed again at the first lookup after the change, once)
  r.atC = [V.at(150)].map((p) => [p.x, p.y, p.hx, p.hy].map((v) => Math.round(v * 100) / 100))[0];
  const VB = trackView(graph, () => B);
  r.passes = VB.passes(50, 1, 3.6).map(r2).sort((a, b) => a[1] - b[1]);
  r.passesEnd = VB.passes(10, 0, 12).map(r2).sort((a, b) => a[1] - b[1]);
  const VD = trackView(graph, () => D);
  r.clamped = r2(VD.nearest(60, 1));
  // with a drawn route: its own at() and length, the edges' lookups
  const drawn = { at: () => ({ x: 7, y: 7, hx: 0, hy: 1 }), length: 999, distance: () => 3 };
  const VA = trackView(graph, () => A, drawn);
  r.drawn = [VA.at(10).x, VA.length, VA.distance(0, 0), r2(VA.nearest(50, 2))];
  return r;
}"""


# Three rides one after another on a page nothing was collected on: each a view of its route, then an object that begins
# as a view does (src/cityDrive.js inspectTrack), only the last kept. The view's own getter held the page's first ride
# through the shape the two shared (#1481).
RIDES = """async () => {
  const { trackView, lineGraph } = await import('/src/trackView.js');
  const { graph, routes } = lineGraph([[[0, 0], [100, 0]]]);
  window.rides = [];
  const ride = () => {
    const it = { route: routes[0] };
    rides.push(new WeakRef(it));
    const view = trackView(graph, () => it.route);
    if (view.graphRoute !== it.route || view.length !== 100) throw new Error("not the ride's route");
    return [view, { nearest: () => it, offset: () => it, at: () => it, height: () => it }];
  };
  for (let i = 0; i < 3; i++) { window.last = ride(); await new Promise((r) => setTimeout(r, 30)); }
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class TrackView(unittest.TestCase):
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
                    page.goto(f"http://127.0.0.1:{server.server_port}/src/trackView.js", timeout=60000)
                    cls.r = page.evaluate(CASES)
                    page = browser.new_context().new_page()
                    page.goto(f"http://127.0.0.1:{server.server_port}/src/trackView.js", timeout=60000)
                    page.evaluate(RIDES)
                    cdp = page.context.new_cdp_session(page)
                    for _ in range(2):
                        cdp.send("HeapProfiler.collectGarbage")
                    cls.alive = page.evaluate("() => rides.map((r) => !!r.deref())")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()

    def test_nearest(self):
        """[d, s]: by edge 0, by edge 1 (s 100 on), the nearer of the two, none within 40 m; into `out` when given."""
        self.assertEqual(self.r["nearest"], [[2, 50], [2, 150], [20, 130], None])
        self.assertTrue(self.r["into"])

    def test_reach(self):
        """Within the reach given: a point 3 m off finds nothing within 2.9 m."""
        self.assertIsNone(self.r["short"])
        self.assertEqual(self.r["reach"], [None, [2.9, 50], None, [9, 50]])

    def test_heading(self):
        """Along the route's way only: A runs east on edge 0; into `out` when given."""
        self.assertEqual(self.r["heading"], [[2, 50], None])
        self.assertEqual(self.r["headingInto"], [True, [2, 50], None])

    def test_at_from_the_graph(self):
        """Without a drawn route: the point and heading at s from the graph, the length the route's."""
        self.assertEqual(self.r["at"], [[100, 50, 0, 1], [50, 0, 1, 0]])
        self.assertEqual(self.r["length"], 200)

    def test_route_made_again(self):
        """The route changes (the free ride's at a switch): indexed again, C's s against its edges, its way west."""
        self.assertEqual(self.r["remade"], [1, [2, 150], [2, 150], None])
        self.assertEqual(self.r["atC"], [50, 0, -1, 0])

    def test_one_edge_twice(self):
        """B out and back on edge 0: two parts, each its own s; past the stretch's end the end is nearest."""
        self.assertEqual(self.r["passes"], [[1, 30], [1, 90]])
        self.assertEqual(self.r["passesEnd"], [[10, 0], [10, 120]])

    def test_part_of_an_edge(self):
        """D covers edge 0's first 40 m: a point by 60 m finds the piece's end."""
        self.assertEqual(self.r["clamped"], [20.02, 40])

    def test_drawn_route_kept(self):
        """With a drawn route: its at(), length and the rest are its own, the lookups the edges'."""
        self.assertEqual(self.r["drawn"], [7, 999, 3, [2, 50]])

    def test_a_replaced_ride_is_let_go(self):
        """Of three rides one after another only the last stays in memory."""
        self.assertEqual(self.alive, [False, False, True])

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
