# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where those waiting are drawn as the tram rolls in on a curve (#1203; src/passengerView.js _standLevel):
python -P -E tools/test_crowd_place.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and data/tram.gtfs.zip).

Staroměstská A and Karlovy lázně B on line 17: the track bends in the last 60 m, and people who had set off for the doors
were drawn on the road and slid to the platform with the tram (the maintainer, 2026-12-19). Until the tram stands they stay
on the platform's side of its edge, and nobody moves faster than a run, when it stands and before.

    python -P -E tools/test_crowd_place.py --root ../transport-game   # another checkout's page, only measured
"""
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
from test_run_end import NEEDS, Quiet  # noqa: E402
from test_street_stop import TRIP  # noqa: E402

STOPS, LINE, STEP = ("U703Z1P", "U221Z2P"), "17", 0.05
EDGE, RUN = 1.3, 6.0   # m right of the track: nearer is off the platform (its edge 1.5 m out); m/s (passengerView SPRINT 5)

# to the stand at the next stop and 3 s on, every step drawn: those of its crowd outside the cars, how near the track they
# come and how fast they go
DRIVE = """async ([dt, id]) => {
  const A = window.ride, G = A.game, T = G.tram, C = A.crowd;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops.find((s, i) => i >= G.nextStop && s.id === id);
  if (!st) return null;
  const lat = (r) => { const q = G.route.nearest(r.x, -r.z), o = G.route.at(q.s), h = G.route.heading(q.s); return -(-h.hy * (r.x - o.x) + h.hx * (-r.z - o.y)); };
  const last = new Map(), out = { name: st.name, id, waiting: st.waiting, band: st.band, near: 99, at: null, fast: 0, fastAt: null, people: 0, set: null, off: 0 };
  const seen = new Set(), from = new Map();
  for (let i = 0, after = 0; i < 24000 && after < 3 / dt; i++) {
    A.step(dt);
    if (st.crowdBound && !out.set) out.set = { v: +T.v.toFixed(2), left: +(st.target - T.s).toFixed(1) };
    if (!st.crowdBound) continue;
    if (st.arrived) after++;
    const was = +(st.target - T.s).toFixed(1);
    for (const r of C.sync(A.model, true).recs) {
      if (r.parent || !r.pax || r.pax.car < 0 || typeof r.key !== 'string' || !r.key.startsWith('s')) { last.delete(r.key); continue; }
      seen.add(r.key);
      const p = last.get(r.key), d = lat(r);
      if (!from.has(r.key)) from.set(r.key, d);
      if (!st.arrived && d < out.near) { out.near = +d.toFixed(2); out.at = was; }
      if (p) { const v = Math.hypot(r.x - p[0], r.z - p[1]) / dt; if (v > out.fast) { out.fast = +v.toFixed(1); out.fastAt = { left: was, arrived: !!st.arrived }; } }
      last.set(r.key, [r.x, r.z]);
    }
  }
  out.people = seen.size;
  out.first = +Math.min(...from.values()).toFixed(2);
  out.arrived = !!st.arrived;
  return out;
}"""


def run(base):
    errors, out = [], []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_context(viewport={"width": 1280, "height": 720}, locale="en-US").new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        for stop in STOPS:
            page.goto(f"{base}/index.html?line=city&trams=0")
            page.wait_for_function("() => window.ride")
            t = page.evaluate(TRIP, [stop, LINE])
            assert t, f"no morning trip of line {LINE} at {stop}"
            page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={t['trip']}&day={t['date']}&stop={t['call'] - 1}&seed=1")
            page.wait_for_function("() => window.ride && window.ride.game.onRun && window.ride.crowd")
            out.append(page.evaluate(DRIVE, [STEP, stop]))
            print(json.dumps(out[-1], ensure_ascii=True), flush=True)
        browser.close()
    return out, errors


def main_test(base):
    fails = []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    stops, errors = run(base)
    for s in stops:
        assert s and s["arrived"], f"the run did not stand at its stop: {s}"
        check(s["people"] > 0 and s["set"]["left"] > 10, f"{s['id']}: {s['people']} set off as the tram rolls in: {s['set']}")
        check(s["near"] >= EDGE, f"{s['id']}: until it stands nobody off the platform: {s['near']} m from the track at the nearest, {s['at']} m before")
        check(s["fast"] <= RUN, f"{s['id']}: nobody faster than a run: {s['fast']} m/s, {s['fastAt']}")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", help="another checkout, whose page is measured and not checked")
    a = ap.parse_args()
    root = os.path.abspath(a.root or serve.ROOT)
    if not all(os.path.exists(os.path.join(root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1200, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *x: Quiet(*x, directory=root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}") if not a.root else run(f"http://127.0.0.1:{server.server_port}")[1]
    finally:
        server.shutdown()
    print("where those waiting are drawn:", "measured" if a.root else "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
