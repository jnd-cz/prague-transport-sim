# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ground's tiles streamed round the camera (src/groundFile.js GroundTiles, #30): line 37 loaded as a player loads it
(no ?keepgeo) and the window moved along its route every STEP m (tools/bench/ground_tiles.py's drive): at every step
each tile within the detail's reach of the camera is drawn in detail and each within the fog's end at least far, fewer
tiles are drawn than the file has, fewer keep their lookup, and the height lookup answers on the route. A shift
started with the window at the line's far end judges as many platforms surveyed as the first (Start reads no survey: the
build's network says, #658; with the lookups gone past the window Start judged 30 of 40 unsurveyed, #654). Every
terrain mesh and every far one carries its vertices' land class (src/weather.js landCls: none did from #510 to #707).

    python -P -E tools/test_ground_tiles.py
A browser test (it loads the game, about a minute). Skipped without line 37's data (python -I tools/snapshot.py
data-fetch).
"""
import faulthandler
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
from headless import load_page, serve, stop_server  # noqa: E402
import gpu  # noqa: E402
from ground_tiles import DRIVE  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINE, STEP = "37", 1000.0


# a shift, then the window moved to the line's far end (the frame loop's off) and a shift started again: the platforms
# the survey draws, each time
SHIFTS = """async () => {
  const { startShift } = await import('/tools/bench/shift.js'), surveyed = () => window.game.platforms.filter((p) => p.surveyed).length;
  await startShift({ timeout: 120 });
  const first = surveyed(), g = window.groundTiles, r = window.game.route, p = r.at(r.length);
  g.last = Infinity;
  await g.update([[p.x, p.y]], g.reach(window.scene.fog.far));
  g.drain();
  await startShift({ timeout: 120 });
  return [first, surveyed()];
}"""


class Window(unittest.TestCase):
    def test_every_tile_in_view_drawn_and_the_far_ones_dropped(self):
        if not os.path.exists(os.path.join(ROOT, "data", f"line{LINE}.ground.json")):
            self.skipTest("no line data: python -I tools/snapshot.py data-fetch")
        faulthandler.dump_traceback_later(900, exit=True)
        from playwright.sync_api import sync_playwright
        server, url = serve(0)
        try:
            with sync_playwright() as pw:
                browser = gpu.launch(pw)[0]
                page, errors, load = load_page(browser, url, LINE, 600, {"keepgeo": False})
                self.assertNotIsInstance(load, dict, f"line {LINE}: {load} {errors[:3]}")
                first, again = page.evaluate(SHIFTS)
                # The traffic lookup must pick the same triangle, including at a subcell boundary
                # and the edge of a kerb, where several triangles can cover a point.
                samples = page.evaluate("""() => {
                  let n = 0, hits = 0, dense = 0, masked = 0;
                  for (const g of groundTiles.lookups.values()) {
                    if (dense >= 100) break;
                    const check = (x, y) => {
                      const want = g._find(x, y), z = g.hitZ, got = g._find(x, y, true);
                      if (got !== want || g.hitZ !== z) throw Error([x, y, want, z, got, g.hitZ].join(','));
                      n++;
                      if (got >= 0) hits++;
                    };
                    for (let k = 0; k < g.nx * g.ny && dense < 100; k++) {
                      if (g.start[k + 1] - g.start[k] < 24) continue;
                      dense++;
                      const x = g.x0 + (k % g.nx) * g.cell, y = g.y0 + Math.floor(k / g.nx) * g.cell;
                      for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) {
                        check(x + i * g.cell / 8, y + j * g.cell / 8);
                        check(x + i * g.cell / 8 - 1e-8, y + j * g.cell / 8 - 1e-8);
                      }
                      if (g.masks?.[k]) masked++;
                      for (let s = g.start[k]; s < g.start[k + 1]; s++) {
                        const a = g.tv[3 * g.tris[s]];
                        check(g.x0 + g.vx[a], g.y0 + g.vy[a]);
                      }
                    }
                  }
                  return { n, hits, dense, masked };
                }""")
                self.assertGreater(samples["masked"], 0, samples)
                self.assertGreater(samples["hits"], 1000, samples)
                r = page.evaluate(DRIVE, {"step": STEP})
                # (the lookup on the route where its tile is held: the route at the camera's step)
                on = page.evaluate("""() => { const g = window.groundTiles, p = window.game.route.at(0);
                  return [g.lookup.height(p.x, p.y), g.lookups.has(g.keyAt(p.x, p.y))]; }""")
                # (the meshes the terrain's material draws: [how many, how many with the land class])
                land = page.evaluate("""() => { let n = 0, with_ = 0;
                  window.scene.traverse((m) => { if (m.userData.surfaceKind !== 'terrain' && !m.userData.coarseGround) return;
                    n++; if (m.geometry.getAttribute('landCls')) with_++; });
                  return [n, with_]; }""")
                page.close()
                browser.close()
        finally:
            stop_server(server)
            faulthandler.cancel_dump_traceback_later()
        self.assertEqual(errors, [])
        steps = r["steps"]
        self.assertEqual([x["s"] for x in steps if x["missing"]], [])
        self.assertEqual([x["s"] for x in steps if x["bare"]], [])
        self.assertTrue(all(x["coarse"] > 0 for x in steps))
        self.assertTrue(all(x["drawn"] < x["tiles"] for x in steps), [(x["s"], x["drawn"], x["tiles"]) for x in steps])
        self.assertTrue(all(x["lookups"] < x["tiles"] for x in steps), [(x["s"], x["lookups"], x["tiles"]) for x in steps])
        self.assertGreater(first, 0)
        self.assertEqual(again, first)
        self.assertEqual(r["all"]["drawn"], r["all"]["tiles"])  # (every tile at the end: the drive's last step)
        self.assertGreater(land[0], 0)
        self.assertEqual(land[1], land[0])
        z, held = on
        self.assertTrue(held)
        self.assertIsNotNone(z)


if __name__ == "__main__":
    unittest.main()
