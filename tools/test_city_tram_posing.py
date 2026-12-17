# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams posed on the city's page, and its lost WebGL context (#1313):
python -P -E tools/test_city_tram_posing.py [--shots DIR]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). A free ride at Palackého náměstí at
08:00 with the timetable's trams; its steps (no frames) over SECONDS s, each near tram read after each:
- its doors (the detailed model's rig): open (1) once while it stands at a stop of its trip, shut (0) whenever it moves
  faster than 1 m/s; some tram opened them;
- both rear corner lamps on each car at stop brightness when standing, at tail brightness when moving without braking;
- its collector at the wire's height over its pantograph (the tiles' wires, src/tileObjects.js wireAt, less the rail top);
- some tram blinked its indicators.
Then the page's WebGL context lost (WEBGL_lose_context): the lost card shown, the ride paused. The automatic render scale
is the menu's (GFX.auto is its log).
--shots DIR: a picture of a tram dwelling with its doors open, from beside it.
"""
import argparse
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
FROM = "U237Z7P"  # Palackého náměstí, platform I
SECONDS = 120
READY = "() => window.cityPage?.ride && window.ride?.trams && document.getElementById('loading').classList.contains('hidden')"

WATCH = """async (seconds) => {
  const A = window.ride, C = A.trams, H = 0.1;
  A.paused = true;
  const out = { steps: 0, trams: 0, opened: 0, openMoving: [], standing: 0, rolling: 0, wrongLamps: [], collector: [], blinked: 0, full: 0, dwellShot: null };
  // The hybrid's dual-filament lamps use the drawn colours (#640). Only the old rigs
  // with separate brake meshes still update rig.braking. Read both lenses as in test_t3h.
  const corners = car => {
    const lp = car.userData.lamps, mesh = car.children.find(m => m.name === 'R_lamps');
    if (!lp || !mesh?.visible) return [];
    const c = mesh.geometry.attributes.color.array;
    return lp.byFn.corner.map(({ start }) => +(c[start * 3] / lp.lit[start * 3]).toFixed(2));
  };
  const seen = new Set();
  for (let i = 0; i < seconds / H; i++) {
    A.step(H);
    out.steps++;
    for (const [v, n] of C.near) {
      const d = n.model.userData;
      if (!d.rigged || d.level === 'light') continue;
      out.full++;
      seen.add(v);
      const r = d.cars[0].userData.rig, id = `${v.line}/${v.run}`;
      if (r.doors > 0.99 && n.v < 0.05 && n.stopUntil != null) { out.opened++; if (!out.dwellShot) out.dwellShot = id; }
      if (n.v > 1 && r.doors > 0) out.openMoving.push([id, r.doors, n.v]);
      if (n.v < 0.01 || (n.v > 1 && !n.braking)) {
        const standing = n.v < 0.01, want = standing ? 2 : 0.75;
        out[standing ? 'standing' : 'rolling']++;
        for (const [k, car] of d.cars.entries()) {
          const got = corners(car);
          if ((got.length !== 2 || got.some(x => x !== want)) && out.wrongLamps.length < 5) out.wrongLamps.push({ id, k, want, got });
        }
      }
      if (r.lit.left || r.lit.right) out.blinked++;
      const p = n.R.placeAt(Math.max(0, n.place.s - 4.5)), want = p ? C.wire(p.edge, p.off) : null;
      if (want != null && Math.abs(r.collector - want) > 0.01) out.collector.push([id, r.collector, want]);
    }
  }
  out.trams = seen.size;
  out.openMoving = out.openMoving.slice(0, 5); out.collector = out.collector.slice(0, 5);
  return out;
}"""

# a tram dwelling with its doors open, seen from beside its first car (the frames' camera set before each draw)
LOOK = """async () => {
  const THREE = await import('three'), C = window.ride.trams;
  for (const [v, n] of C.near) {
    const r = n.model.userData.cars?.[0]?.userData.rig;
    if (!r || r.doors < 0.99) continue;
    const car = n.model.userData.cars[0];
    car.updateMatrixWorld(true);
    const eye = car.localToWorld(new THREE.Vector3(-9, 2.2, 3)), at = car.localToWorld(new THREE.Vector3(0, 1.6, 4));
    const R = window.renderer, draw = R.render.bind(R);
    window._render = R.render;
    R.render = (s, c) => { c.position.copy(eye); c.lookAt(at); c.updateMatrixWorld(); draw(s, c); };
    window.ride.paused = true;
    window.ride.hud.show(false);
    return `${v.line}/${v.run}`;
  }
  return null;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shots", default="", help="a picture of a dwelling tram here")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&from={FROM}&time=08:00", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            r = page.evaluate(WATCH, SECONDS)
            print(f"posing over {SECONDS} s: {r}")
            if not r["trams"] or not r["opened"]:
                fails.append(f"no tram opened its doors at a stop ({r['trams']} trams near)")
            if r["openMoving"]:
                fails.append(f"doors open while moving: {r['openMoving']}")
            if not r["standing"] or not r["rolling"] or r["wrongLamps"]:
                fails.append(f"rear corners at stop and tail levels: standing {r['standing']}, rolling {r['rolling']}, wrong {r['wrongLamps']}")
            if r["collector"]:
                fails.append(f"collectors off the wire's height: {r['collector']}")
            if not r["blinked"]:
                fails.append("no tram blinked its indicators")
            if args.shots:
                # (stepped on to a tram dwelling with its doors open where none is now)
                who = page.evaluate(LOOK)
                for _ in range(20):
                    if who:
                        break
                    page.evaluate("() => { window.ride.paused = true; window.ride.step(0.1, 50); }")
                    who = page.evaluate(LOOK)
                if who:
                    page.wait_for_timeout(500)
                    page.screenshot(path=os.path.join(args.shots, "city-tram-dwelling.png"))
                    print(f"picture: {who} dwelling")
                page.evaluate("() => { window.renderer.render = window._render; }")
            auto = page.evaluate("async () => Array.isArray((await import('/src/gfx.js')).GFX.auto)")
            if not auto:
                fails.append("the automatic render scale's log is not the page's (GFX.auto)")
            # the lost context: its card, the ride paused
            page.evaluate("() => { window.ride.paused = false; window.ride.game.paused = false; window.renderer.getContext().getExtension('WEBGL_lose_context').loseContext(); }")
            page.wait_for_timeout(500)
            lost = page.evaluate("() => ({ card: !document.getElementById('results').classList.contains('hidden') && !!document.getElementById('glReload'), paused: window.ride.game.paused })")
            print(f"context lost: {lost}")
            if not (lost["card"] and lost["paused"]):
                fails.append(f"the lost context's card: {lost}")
            errors = [e for e in errors if "context" not in e.lower()]
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print("city tram posing: doors at stops, stop and tail lamps on every car, indicators, collectors at the wire; the lost "
          "context's card: pass")


if __name__ == "__main__":
    main()
