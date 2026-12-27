# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's page draws its trams between the steps (#1267; src/cityDrive.js drawnS, src/cityTrams.js pose):
python -P -E tools/test_city_frame_rate.py [--root CHECKOUT] (its own server on a free port; needs data/ with the city's
tiles, data/city.routes.json and data/tram.gtfs.zip; --root serves another checkout, the base's numbers for a PR).

The real page and its own frame loop, driven by a made-up clock (tools/test_frame_rate.py's) at 50 frames a second,
which the page's steps of 1/60 s do not divide: a frame takes one step or two. On a run of the pinned feed's first day
(test_run_end's pick: its last trip, later in the day) with the timetable's trams, on the autopilot at speed with a
timetable tram moving near it, in the outside view, for 150 frames:
- how unevenly our tram, the camera and each moving timetable tram advance from frame to frame: the sum over three
  frames in a row of how much the second move differs from the first, over the sum of the moves (test_frame_rate's
  measure). Where the steps leave them: about 0.33 (every fifth frame two steps); drawn between them: near 0;
- how much our tram shakes against the outside view's camera: the mean change, frame to frame, of its move against
  the camera's (mm). The camera eases after the tram, so drawn where the steps leave it, the tram jumps a step against
  it every fifth frame."""
import argparse
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_frame_rate import CLOCK  # noqa: E402
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

FPS, FRAMES = 50, 150

# on the autopilot (steps without frames) until the tram goes `v` m/s and a timetable tram near it 4 m/s
SPEED = """async (v) => {
  const A = window.ride, G = A.game;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  let i = 0;
  const moving = () => [...A.trams.near.values()].some((n) => n.v >= 4);
  for (; i < 60000 && !(A.tram.v >= v && G.onRun && moving()); i++) A.step(1 / 60);
  return { i, v: A.tram.v, onRun: G.onRun, trams: A.trams.near.size, moving: moving(), clock: G.clock };
}"""

# the outside view, then `frames` frames of the made-up clock at `fps`: after each, where our tram's lead car, the
# camera and each near tram's lead car are drawn, and where the steps left ours (its s) and theirs
FRAMES_JS = """async ({ fps, frames }) => {
  const A = window.ride, M = A.model;
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'v' }));
  window.dispatchEvent(new KeyboardEvent('keyup', { key: 'v' }));
  A.paused = false;
  window.__manual();
  await new Promise((res) => setTimeout(res, 100));
  window.__frame(0);
  const ms = 1000 / fps, out = [];
  for (let k = 0; k < 30; k++) window.__frame(ms); // (the camera settles behind the tram)
  const camera = window.inspect.camera;
  for (let k = 0; k < frames; k++) {
    window.__frame(ms);
    const c = M.userData.cars[0].position, trams = {};
    for (const [v, n] of A.trams ? A.trams.near : []) { const p = n.model.userData.cars[0].position; trams[`${v.line}/${v.run}`] = { x: p.x, z: p.z, s: n.place.s, v: n.v }; }
    out.push({ x: c.x, z: c.z, s: A.ride.s, v: A.tram.v, cx: camera.position.x, cz: camera.position.z, trams });
  }
  return { chase: A.view.chase, out };
}"""


def uneven(seq):
    """test_frame_rate's measure over a sequence of positions (each a tuple, or None where absent), moving 3 m/s or more"""
    dif = tot = 0.0
    for k in range(len(seq) - 2):
        p0, p1, p2 = seq[k], seq[k + 1], seq[k + 2]
        if p0 is None or p1 is None or p2 is None:
            continue
        d1 = sum((a - b) ** 2 for a, b in zip(p1, p0)) ** 0.5
        d2 = sum((a - b) ** 2 for a, b in zip(p2, p1)) ** 0.5
        if d1 + d2 < 2 * 3 / FPS:
            continue
        dif += abs(d2 - d1)
        tot += (d1 + d2) / 2
    return round(dif / tot, 3) if tot else None


def shake(out):
    """the mean change, frame to frame, of our tram's move against the camera's (mm)"""
    rel = [(f["x"] - f["cx"], f["z"] - f["cz"]) for f in out]
    mv = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(rel, rel[1:])]
    d = [((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(mv, mv[1:])]
    return round(1000 * sum(d) / len(d), 1)


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        ctx = browser.new_context(viewport={"width": 1100, "height": 700}, locale="en-US")
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        assert pick, "no vehicle of two trips chained to its last"
        page.add_init_script(CLOCK)
        page.goto(f"{base}/index.html?line=city&radio=0&trip={pick['last']}&day={pick['date']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        sp = page.evaluate(SPEED, 9)
        print(json.dumps(sp))
        r = page.evaluate(FRAMES_JS, {"fps": FPS, "frames": FRAMES})
        browser.close()
    out = r["out"]
    v = sum(f["v"] for f in out) / len(out)
    ours = {"drawn": uneven([(f["x"], f["z"]) for f in out]), "left": uneven([(f["s"],) for f in out]),
            "camera": uneven([(f["cx"], f["cz"]) for f in out]), "shake": shake(out)}
    names = {n for f in out for n in f["trams"]}
    moving = [n for n in names if sum(1 for f in out if n in f["trams"] and f["trams"][n]["v"] >= 3) > FRAMES // 2]
    theirs = {"drawn": [uneven([(f["trams"][n]["x"], f["trams"][n]["z"]) if n in f["trams"] else None for f in out]) for n in moving],
              "left": [uneven([(f["trams"][n]["s"],) if n in f["trams"] else None for f in out]) for n in moving]}
    print(json.dumps({"chase": r["chase"], "v": round(v, 1), "ours": ours, "trams": {"moving": len(moving), **theirs}}))
    check(r["chase"] and v > 5, f"the outside view, our tram at {v * 3.6:.0f} km/h")
    check(ours["left"] is not None and ours["left"] > 0.2, f"where the steps leave it, our tram advances unevenly: {ours['left']}")
    check(ours["drawn"] is not None and ours["drawn"] < 0.05, f"drawn between the steps, evenly: {ours['drawn']}")
    check(ours["camera"] is not None and ours["camera"] < 0.05, f"the camera evenly: {ours['camera']}")
    check(ours["shake"] < 5, f"our tram against the camera: {ours['shake']} mm a frame")
    check(len(moving) > 0 and all(x is not None and x < 0.05 for x in theirs["drawn"]),
          f"{len(moving)} moving timetable trams drawn evenly: {theirs['drawn']} (where the steps leave them {theirs['left']})")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=serve.ROOT, help="the checkout to serve (default this one)")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(args.root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("drawn between the steps on the city's page:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
