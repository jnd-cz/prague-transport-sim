# SPDX-License-Identifier: AGPL-3.0-or-later
"""The facing switches' lamps on the city's page (#1252; src/cityLamps.js, src/cityDrive.js):
python -P -E tools/test_city_lamps.py [--shots DIR]
(tools/serve.py's handler on a free port; skipped without data/tiles.json or data/city.placement.json).

The ride stands 70 m before a facing switch by Palackého náměstí (a corner of two switches, three ways out): every
lamp within reach of the tram is drawn and none far off; the switch's lamp shows the leg it lies in, and another once
the switch is thrown (Tab), after the middle dot for half a second; it blinks from the front 8 m before the switch,
where the radio's receiver locks it. `--shots DIR`: the cab's view before and after the throw, 25 m before the switch."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (50.0716 N 14.4140 E: 70 m before the corner at Palackého náměstí, Na Moráni towards Zborovská)
AT = (-740.7, -1607.9)
NEAR, AWAY = 200, 240  # src/cityLamps.js

LAMPS = """async ([NEAR, AWAY]) => {
  for (let i = 0; i < 300 && !window.ride; i++) await new Promise((ok) => setTimeout(ok, 200));
  const A = window.ride, R = A.ride, L = A.switchLamps;
  A.paused = true;
  const frames = async (n = 3) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 80)); };
  A.step(0.05, 12); // (twice half a second of the game's clock: the lamps looked for)
  const here = () => { const p = R.at(R.s); return [p[0], p[1]]; };
  const near = () => { const [x, y] = here(); return L.recs.filter((r) => Math.hypot(r.x - x, r.y - y) <= NEAR).length; };
  const far = () => { const [x, y] = here(); return L.list().filter((l) => Math.hypot(l.x - x, l.y - y) > AWAY + 3).length; };
  const n = R.nextSwitch(400);
  const out = { recs: L.recs.length, drawn: L.list().length, near: near(), far: far(), next: n && { dist: n.dist, corner: n.corner, names: n.paths.map((p) => p.name) } };
  if (!n) return out;
  const lamp = () => L.list().find((l) => l.trunk === n.sw.trunk);
  // (the leg the switch lies in, named as the ride names its legs: the path through it, or its own leg's)
  const name = () => { const m = R.nextSwitch(400), single = m.paths.find((p) => p.steps[0][1] === m.sw.set && p.steps.length === 1);
    return single ? single.name : null; };
  out.before = { lamp: lamp(), single: name(), set: n.sw.set };
  // to 25 m before it, coasting
  while (R.nextSwitch(400).dist > 25) { A.tram.v = 8; A.step(0.05, 1); }
  A.tram.v = 0; A.step(0.05, 2);
  await frames();
  out.shotBefore = true;
  return out;
}"""

THROW = """async () => {
  const A = window.ride, R = A.ride, L = A.switchLamps, n = R.nextSwitch(400);
  const lamp = () => L.list().find((l) => l.trunk === n.sw.trunk);
  const was = { dir: lamp().dir, set: n.sw.set };
  const thrown = A.game.throwSwitch();
  A.step(0.05, 1);
  const moving = lamp().dir;
  A.step(0.05, 12);
  await new Promise((ok) => requestAnimationFrame(ok));
  const now = { dir: lamp().dir, set: n.sw.set };
  await new Promise((ok) => setTimeout(ok, 80));
  window.lampTest = { n, lamp };
  return { was, thrown, moving, now };
}"""

PASS = """async () => {
  const A = window.ride, R = A.ride, { n, lamp } = window.lampTest;
  // from the receiver on: locked (blinking), until the rear has left the switch
  const runs = [];
  for (let k = 0; k < 2000 && runs.length < 400; k++) {
    A.tram.v = 5; A.step(0.05, 1);
    const l = lamp(), d = n.sw.over > 0 ? 0 : R.nextSwitch(400)?.sw === n.sw ? R.nextSwitch(400).dist : -1;
    runs.push([+d.toFixed(1), l ? l.locked : null]);
    if (d < 0 && n.sw.over === 0) break;
  }
  const firstLocked = runs.find((r) => r[1]);
  return { firstLocked: firstLocked ? firstLocked[0] : null, lockedAtEnd: runs[runs.length - 1][1], steps: runs.length };
}"""


class Quiet(serve.NoCache):
    def log_message(self, *a):
        pass


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    for f in ("tiles.json", "city.placement.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []

    def check(ok, what):
        if not ok:
            fails.append(what)
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={AT[0]},{AT[1]}&dir=1&trams=0", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=120000)
            r = page.evaluate(LAMPS, [NEAR, AWAY])
            if shots:
                os.makedirs(shots, exist_ok=True)
                page.screenshot(path=os.path.join(shots, "lamp-before.png"))
            if r.get("next"):
                r["throw"] = page.evaluate(THROW)
                if shots:
                    page.screenshot(path=os.path.join(shots, "lamp-after.png"))
                r["throw"].update(page.evaluate(PASS))
            browser.close()
        print(json.dumps(r))
        check(r["recs"] > 600, f"the placement's facing switches with a lamp: {r['recs']}")
        check(r["drawn"] >= r["near"] > 0 and r["far"] == 0, f"the lamps drawn near the tram: {r['drawn']} drawn, {r['near']} within {NEAR} m, {r['far']} past {AWAY} m")
        check(r.get("next") is not None, "a facing switch ahead of the start")
        if r.get("next"):
            b = r["before"]
            check(b["lamp"] is not None and b["lamp"]["dir"] in ("left", "straight", "right"), f"the switch's lamp drawn and lit: {b}")
            check(b["single"] is None or b["single"] == b["lamp"]["dir"], f"the lamp shows the leg it lies in: {b}")
            t = r["throw"]
            check(t["thrown"] and t["moving"] == "undetermined", f"thrown, the lamp shows the middle dot: {t}")
            check(t["now"]["set"] != t["was"]["set"] and t["now"]["dir"] not in (t["was"]["dir"], "undetermined"), f"then the other leg: {t}")
            check(t["firstLocked"] is not None and 6 < t["firstLocked"] <= 8.5, f"locked (blinking) from the receiver on, 8 m before: {t}")
            check(t["lockedAtEnd"] is False or t["lockedAtEnd"] is None, f"let go once the tram has left the switch: {t}")
        check(not errors, f"page errors: {errors[:3]}")
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("the switches' lamps in the city:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
