# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cab view's frame and the timetable trams' levels on the city's page (#705): python -P -E tools/test_cab_frame.py

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). A free ride at Palackého náměstí at 08:00
with the timetable's trams, the detailed model:
- the cab's frame (src/cabframe.js) is drawn again only when what it shows moves: standing, none in 60 frames; a turn of
  the head draws it while the head turns, then none again;
- driving off, the eye keeps its place in the car: no head bob or sway (src/cameras.js; the pitch and the cant stay);
- each near timetable tram on the level its size on screen gives (src/rigged.js FULL_PX): the full one at FULL_PX
  pixels a metre or more, the lighter one under FULL_PX / 1.1; some trams on each.
"""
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
READY = ("() => window.cityPage?.ride && window.ride?.trams && window.cabFrame && window.tileObjects?.settled"
         " && document.getElementById('loading').classList.contains('hidden')")

FRAMES = "async (n) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); }"

CAB = """async () => {
  const A = window.ride, F = window.cabFrame, frames = async (n) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); };
  A.paused = true;
  await frames(10);
  const out = {};
  let d0 = F.draws; await frames(60); out.standing = F.draws - d0;
  d0 = F.draws; A.view.lookTarget = 0.6; await frames(40); out.turning = F.draws - d0;
  // (the head eases back by time, src/cameras.js: settled once it is where it goes, then counted)
  A.view.lookTarget = 0;
  for (let i = 0; i < 600 && A.view.look !== 0; i++) await frames(1);
  out.settled = A.view.look === 0;
  await frames(2);
  d0 = F.draws; await frames(60); out.back = F.draws - d0;
  // driving off: the eye's place in the lead car over a few seconds of steps (the camera posed by the frames)
  const THREE = await import('three'), car = A.model.userData.cars[0], eye = [];
  A.tram.eq.setLever?.(5);
  for (let i = 0; i < 30; i++) {
    A.step(0.1); await frames(1);
    car.updateMatrixWorld(true);
    const p = car.worldToLocal(window.camera ? window.camera.position.clone() : new THREE.Vector3());
    eye.push([p.x, p.y, p.z, A.tram.v]);
  }
  A.tram.eq.setLever?.(0);
  const moving = eye.filter((e) => e[3] > 1);
  const spread = (k) => moving.length ? Math.max(...moving.map((e) => e[k])) - Math.min(...moving.map((e) => e[k])) : null;
  out.moving = moving.length; out.eyeSpread = [spread(0), spread(1), spread(2)];
  return out;
}"""

LEVELS = """async () => {
  const { FULL_PX } = await import('/src/rigged.js'), R = window.renderer, cam = window.camera, C = window.ride.trams;
  const k = R.domElement.height / (2 * Math.tan(cam.fov * Math.PI / 360)), c = cam.position;
  const out = { full: 0, light: 0, wrong: [], k: Math.round(k), FULL_PX };
  for (const [v, n] of C.near) {
    const u = n.model.userData;
    if (!u.rigged) continue;
    const cars = u.cars, a = cars[0].position, b = cars[cars.length - 1].position;
    const px = k / Math.max(1, Math.min(Math.hypot(a.x - c.x, a.z - c.z), Math.hypot(b.x - c.x, b.z - c.z)));
    out[u.level === 'light' ? 'light' : 'full']++;
    const want = px >= FULL_PX ? 'full' : px < FULL_PX / 1.1 ? 'light' : null;
    if (want && (u.level ?? 'full') !== want) out.wrong.push([`${v.line}/${v.run}`, u.level, +px.toFixed(2)]);
  }
  return out;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)  # page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}", flush=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script("localStorage.setItem('tram.settings', JSON.stringify({ values: { optModel: 't3h' } }))")
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&from={FROM}&time=08:00", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            page.evaluate(FRAMES, 10)
            lv = page.evaluate(LEVELS)
            print(f"levels: {lv}", flush=True)
            if lv["wrong"]:
                fails.append(f"trams on a level their size on screen does not give: {lv['wrong'][:5]}")
            if not lv["full"] or not lv["light"]:
                fails.append(f"want trams on both levels near Palackého náměstí: {lv['full']} full, {lv['light']} light")
            cab = page.evaluate(CAB)
            print(f"cab frame: {cab}", flush=True)
            if cab["standing"] > 1 or cab["back"] > 1:
                fails.append(f"the cab frame drawn while nothing moved: {cab['standing']} standing, {cab['back']} after the head came back")
            if not cab["settled"]:
                fails.append("the head did not settle back in 600 frames")
            if cab["turning"] < 5:
                fails.append(f"the cab frame not drawn while the head turned: {cab['turning']}")
            if cab["moving"] and max(s for s in cab["eyeSpread"] if s is not None) > 1e-3:
                fails.append(f"the eye moved in the car while driving (m): {cab['eyeSpread']}")
            if not cab["moving"]:
                fails.append("the tram did not move off: the eye not checked")
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print("cab frame and tram levels: the frame drawn only when it moves, the eye still in the car, the levels by size on "
          "screen: pass")


if __name__ == "__main__":
    main()
