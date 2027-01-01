# SPDX-License-Identifier: AGPL-3.0-or-later
"""A ride in the city compiles its programs behind the loading screen, not as it drives (#908; src/compileAhead.js).

Usage: python -P -E tools/test_city_programs.py [--list] [--params bed=1]

A material's program was compiled in the frame it first showed in: 11 to 41 ms of that frame at half this processor's
rate. A run each from Palackého náměstí and Karlovo náměstí, driven by the autopilot for SECONDS s of its own clock at
30 frames a second: the draws, the mirror's too, may compile at most LEFT programs once the screen has closed.
--list: what each compiled in the drive is drawn on. --params: the page with a dev switch on, whose materials are to be
compiled ahead as well (docs/review.md, Dev switches).
"""
import argparse
import faulthandler
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
PLACES = [("17", "Palackého náměstí"), ("22", "Karlovo náměstí")]
SECONDS, LEFT = 75, 0  # (the 17 leaves Palackého náměstí after half a minute)

DRIVE = r"""async ([line, stop, seconds]) => {
  const page = window.perfTest.page, ctx = await page.day(), { cityReference } = await import('/src/perfTest.js');
  const covered = new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const ref = cityReference(ctx.day, covered, line, stop, 8 * 3600);
  // the frames taken over and every draw watched from before the ride's own first one
  const R = window.renderer, orig = R.renderBufferDirect, made = [];
  R.renderBufferDirect = function (cam, sc, g, m, o, gr) {
    const n = R.info.programs.length;
    orig.call(this, cam, sc, g, m, o, gr);
    if (R.info.programs.length === n) return;
    const path = [];
    for (let q = o; q && path.length < 6; q = q.parent) path.push(q.name || q.type);
    made.push(`${m.type}${R.getRenderTarget() ? ' in the mirror' : ''}: ${path.join(' < ')}`);
  };
  window.runSeed = 1;
  let scene, camera;
  const compile = R.compile, targets = new Set();
  R.compile = function (group, cam, target) {
    if (target?.isScene) { scene = target; camera = cam; targets.add(R.getRenderTarget()); }
    return compile.call(this, group, cam, target);
  };
  await window.cityPage.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}&traffic=low`);
  R.compile = compile;
  // The actual face and both instanced levels of its housing must already have
  // programs for the canvas and the mirror, even with no board at the start.
  const { matrixSurface } = await import('/src/matrixSurface.js');
  const { StopKit } = await import('/src/stopModels.js'), { Vector3 } = await import('three');
  const panel = matrixSurface({ width: 256, height: 128, family: 'pid', w: 1.4, h: 0.7 });
  const kit = new StopKit();
  kit.put('board', new Vector3(), 0);
  const housing = [...kit.meshes(), ...kit.meshes({ level: 'far' })], saved = R.getRenderTarget();
  if (!targets.has(null) || targets.size < 2) throw new Error('missing canvas or mirror samples');
  try {
    for (const target of targets) {
      R.setRenderTarget(target);
      for (const mesh of [panel, ...housing]) {
        const before = R.info.programs.length;
        R.compile(mesh, camera, scene);
        if (R.info.programs.length !== before) throw new Error(`first ${mesh.name} compiled while driving${target ? ' in the mirror' : ''}`);
      }
    }
  } finally {
    R.setRenderTarget(saved);
    for (const mesh of housing) mesh.dispose();
    panel.userData.releaseMatrix();
  }
  window.menu.back?.();
  const { Autopilot } = await import('/src/autopilot.js');
  window.ride.pilot = new Autopilot();
  if (window.gfx) window.gfx.fixed = true;
  const raf = window.requestAnimationFrame.bind(window), from = made.length, s0 = window.ride.ride.s;
  let asked = [], now = performance.now();
  window.requestAnimationFrame = (cb) => { asked.push(cb); return asked.length; };
  try {
    for (let i = 0; i < seconds * 30; i++) {
      now += 1000 / 30;
      const cbs = asked; asked = [];
      for (const cb of cbs) cb(now);
      await new Promise((ok) => raf(ok));
    }
  } finally { window.requestAnimationFrame = raf; for (const cb of asked) raf(cb); R.renderBufferDirect = orig; }
  return { ahead: window.cityPage.compiled ?? null, before: from, made: made.slice(from), programs: R.info.programs.length, metres: Math.round(window.ride.ride.s - s0),
    trams: window.ride.trams?.near.size ?? 0 };
}"""
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true", help="what each program compiled in the drive is drawn on")
    ap.add_argument("--params", default="", help="more of the page's address, as bed=1")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    want = {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            for line, stop in PLACES:
                page, errors = browser.new_page(viewport={"width": 1280, "height": 720}), []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=city{args.params and '&' + args.params}", timeout=300000)
                page.wait_for_function(READY, timeout=300000)
                r = page.evaluate(DRIVE, [line, stop, SECONDS])
                page.close()
                print(f"  {stop}: {r['programs']} programs, compiled ahead in {r['ahead']}, {len(r['made'])} more in {r['metres']} m of the drive; {r['trams']} trams near", flush=True)
                for m in r["made"] if args.list else r["made"][:3]:
                    print(f"    {m}")
                want[f"{stop}: no page error {errors[:2]}"] = not errors
                want[f"{stop}: the run drove, among trams ({r['metres']} m, {r['trams']})"] = r["metres"] > 50 and r["trams"] >= 5
                want[f"{stop}: at most {LEFT} programs compiled as it drives ({len(r['made'])})"] = len(r["made"]) <= LEFT
            browser.close()
    finally:
        server.shutdown()
    faulthandler.cancel_dump_traceback_later()
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"city programs{args.params and f' with {args.params}'}: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
