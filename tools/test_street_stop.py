# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop's crowd stays on its places until the tram stands (#1203; src/game.js _boardCrowd): python -P -E tools/test_street_stop.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and data/tram.gtfs.zip).

Line 17 by the autopilot at three stops: Brezineveska on the roadway, where people wait behind the kerb, and Staromestska and
Karlovy lazne, where the track bends in the last 60 m: people who had set off as the tram rolled in were drawn on the road and slid to
the platform with it (the maintainer, 2026-12-19). Until it stands nobody leaves their place; then all get on, none faster than a
run, and at the stop on the roadway those off go on as walkers.

    python -P -E tools/test_street_stop.py --root ../transport-game --shot reports/stop.png   # another checkout, only measured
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

STOPS, LINE, STEP = ("U718Z1P", "U703Z1P", "U221Z2P"), "17", 0.05
RUN = 6.0   # m/s (src/passengerView.js SPRINT 5)

TRIP = """async ([stop, line]) => {
  const { readRuns } = await import('/src/runCards.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, depots, truth] = await Promise.all([j('/data/city.routes.json'), j('/data/city.depots.json'), j('/data/truth.json')]);
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const covered = new Set(routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const sid = day.stopIds.indexOf(stop);
  const x = day.trips.map((t, i) => ({ t, call: day.callStops[i].indexOf(sid) }))
    .filter(({ t, call }) => String(t[1]) === line && covered.has(t[7]) && call > 1)
    .sort((a, b) => Math.abs(a.t[3] - 28800) - Math.abs(b.t[3] - 28800))[0];
  return x && { trip: x.t[0], call: x.call, date: day.date };
}"""

# to the next stop `id` and through it, every step drawn: how far those waiting are drawn from their places before the tram stands
# (`moved`) and how near its track (`near`), the fastest of them after (m/s), and s from its standing until the last is on
DRIVE = """async ([dt, id]) => {
  const A = window.ride, G = A.game, T = G.tram, C = A.crowd;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops.find((s, i) => i >= G.nextStop && s.id === id);
  if (!st) return null;
  const lat = (r) => { const q = G.route.nearest(r.x, -r.z), o = G.route.at(q.s), h = G.route.heading(q.s); return -(-h.hy * (r.x - o.x) + h.hx * (-r.z - o.y)); };
  const out = { name: st.name, id, waiting: st.waiting, kerb: st.kerb, band: st.band, moved: 0, near: null, at: null, fast: 0, off: 0, walkers: 0, on: null };
  const go = G.walkerOut.bind(G), last = new Map();
  G.walkerOut = (a, p) => { const w = go(a, p); if (st.arrived && !st.done) { out.off++; if (w != null) out.walkers++; } return w; };
  let spots = null;
  for (let i = 0; i < 24000 && !(st.arrived && (st.done || st.departClock !== null)); i++) {
    if (!st.arrived) spots = new Map(C.crowdSpots(st).map((p) => [p.key, p]));
    A.step(dt);
    if (st.target - T.s > 80) continue;
    if (st.arrived && out.on === null && st.waiting === 0) out.on = +(G.clock - st.arriveClock).toFixed(1);
    for (const r of C.sync(A.model, true).recs) {
      if (r.parent || !r.pax || r.pax.car < 0 || !spots.has(r.key)) { last.delete(r.key); continue; }
      const p = last.get(r.key), q = spots.get(r.key), d = lat(r);
      if (!st.arrived) {
        const m = Math.hypot(r.x - q.x, r.z - q.z);
        if (m > out.moved) { out.moved = +m.toFixed(1); out.at = +(st.target - T.s).toFixed(1); }
        if (out.near === null || d < out.near) out.near = +d.toFixed(1);
      }
      if (p) out.fast = Math.max(out.fast, +(Math.hypot(r.x - p[0], r.z - p[1]) / dt).toFixed(1));
      last.set(r.key, [r.x, r.z]);
    }
  }
  return { ...out, left: st.waiting, arrived: !!st.arrived, short: +(st.target - T.s).toFixed(1) };
}"""

# on to `m` metres before the stop point of the stop `id`
TO = """async ([dt, id, m]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops.find((s, i) => i >= G.nextStop && s.id === id);
  for (let i = 0; i < 24000 && !st.arrived && st.target - G.tram.s > m; i++) A.step(dt);
  return { left: st.target - G.tram.s, v: G.tram.v, name: st.name };
}"""


def run(base, shot=None):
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
            page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={t['trip']}&day={t['date']}&stop={t['call'] - 1}&seed=1&traffic=medium")
            page.wait_for_function("() => window.ride && window.ride.game.onRun && window.ride.crowd && window.ride.traffic && window.ride.game.stopAccess")
            page.evaluate("() => { window.ride.paused = true; }")
            if shot:   # (on from the stop before: to 12 m before this one, as the crowd stands there)
                print(json.dumps(page.evaluate(TO, [STEP, stop, 12]), ensure_ascii=True))
                page.wait_for_timeout(1500)
                page.screenshot(path=f"{os.path.splitext(shot)[0]}-{stop}.png")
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
    for st in stops:
        assert st and st["arrived"], f"the run did not stand at its stop: {st}"
        check(st["waiting"] > 0 and st["moved"] <= 0.1, f"{st['id']}: until the tram stands the {st['waiting']} waiting keep their places: {st['moved']} m off at most")
        check(st["left"] == 0, f"{st['id']}: they board, the last {st['on']} s after it stood: {st['left']} left")
        check(0 < st["fast"] <= RUN, f"{st['id']}: none faster than a run: {st['fast']} m/s")
        if st["kerb"] is not None:
            check(st["off"] > 0 and st["walkers"] == st["off"], f"{st['id']}: on the roadway those off go on as walkers: {st['walkers']} of {st['off']}")
    check(stops[0]["kerb"] is not None and all(s["kerb"] is None for s in stops[1:]), f"the first on the roadway, the others at a platform: {[s['kerb'] for s in stops]}")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", help="another checkout, whose page is measured and not checked")
    ap.add_argument("--shot", help="a picture 12 m before each stop, with --root")
    a = ap.parse_args()
    root = os.path.abspath(a.root or serve.ROOT)
    if not all(os.path.exists(os.path.join(root, "data", f)) for f in NEEDS + ["city.roads.json", "city.lanes.json"]):
        print("skipped: needs " + ", ".join(NEEDS + ["city.roads.json", "city.lanes.json"]))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *x: Quiet(*x, directory=root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        if a.root:
            print(json.dumps(run(base, a.shot), ensure_ascii=True))
            sys.exit(0)
        fails = main_test(base)
    finally:
        server.shutdown()
    print(f"{len(fails)} FAILED" if fails else "all passed")
    sys.exit(1 if fails else 0)
