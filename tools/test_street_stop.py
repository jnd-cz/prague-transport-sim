# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop on the roadway on the city's page (#1203; src/platformRules.js crowdComes): python -P -E tools/test_street_stop.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and data/tram.gtfs.zip).

A morning run of line 17 into Březiněveská A, where the car lane lies between the track and the kerb, 3.6 m out: those
waiting stay behind the kerb until the tram comes to a stand, nobody among them in the car lane before; then they board.
Those getting off cross to the sidewalk and go on as walkers of the traffic. At the platform of the stop before they set
off as the tram rolls in, as they did (#945).

    python -P -E tools/test_street_stop.py --root ../transport-game --shot reports/street.png   # another checkout's page, only measured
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

STOP, LINE, STEP = "U718Z1P", "17", 0.05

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

# over the next `n` stops: each one's kerb, when its crowd set off (the tram's speed, the way to the stop point, s before it
# stood) and the longest a boarder was over the kerb's line before the tram stood; those off and where they went
DRIVE = """async ([dt, n, max]) => {
  const A = window.ride, G = A.game, T = G.tram;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const board = G._boardCrowd.bind(G), out = G.walkerOut.bind(G), by = new Map();
  const of = (st) => { if (!by.has(st)) by.set(st, { id: st.id, name: st.name, kerb: st.kerb, band: st.band, waiting: st.waiting, off: 0, walkers: 0, inLane: null, set: null }); return by.get(st); };
  G._boardCrowd = (st, ahead) => { const o = of(st); o.waiting = st.waiting; o.set = { v: +T.v.toFixed(2), left: +(st.target - T.s).toFixed(1), clock: G.clock, ahead: ahead || 0 }; return board(st, ahead); };
  G.walkerOut = (a, p) => { const st = G.stops[G.nextStop]?.arrived ? G.stops[G.nextStop] : G.stops[G.nextStop - 1]; const w = out(a, p); if (st) { of(st).off++; if (w != null) of(st).walkers++; } return w; };
  const first = G.nextStop;
  for (let i = 0; i < max && G.onRun && G.nextStop < first + n; i++) {
    A.step(dt);
    const st = G.stops[G.nextStop];
    if (!st || st.kerb == null || st.arrived) continue;
    for (const car of G.pax.cars) for (const a of car.c.actors.values())
      if (!a.aboard && !a.exiting && a.z < st.kerb - 0.1 && of(st).inLane === null) of(st).inLane = { clock: G.clock, v: +T.v.toFixed(2), left: +(st.target - T.s).toFixed(1) };
  }
  for (const [st, o] of by) Object.assign(o, { arrive: st.arriveClock ?? null, depart: st.departClock ?? null, left: st.waiting });
  return [...by.values()];
}"""

# on to `m` metres before the stop point of the next stop
TO = """async ([dt, m]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops[G.nextStop];
  for (let i = 0; i < 12000 && !st.arrived && st.target - G.tram.s > m; i++) A.step(dt);
  return { left: st.target - G.tram.s, v: G.tram.v, name: st.name };
}"""


def run(base, shot=None):
    errors = []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_context(viewport={"width": 1280, "height": 720}, locale="en-US").new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        t = page.evaluate(TRIP, [STOP, LINE])
        assert t, f"no morning trip of line {LINE} at {STOP}"
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={t['trip']}&day={t['date']}&stop={t['call'] - 1}&seed=1&traffic=medium")
        page.wait_for_function("() => window.ride && window.ride.game.onRun && window.ride.traffic && window.ride.game.stopAccess")
        page.evaluate("() => { window.ride.paused = true; }")
        before = page.evaluate(DRIVE, [STEP, 1, 24000])
        if shot:   # (the picture drives there itself: the measured stop below starts from it)
            print(json.dumps(page.evaluate(TO, [STEP, 12]), ensure_ascii=True))
            page.wait_for_timeout(1500)
            page.screenshot(path=shot)
        stops = before + page.evaluate(DRIVE, [STEP, 1, 24000])
        browser.close()
    return stops, errors


def main_test(base):
    fails = []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    stops, errors = run(base)
    print(json.dumps(stops, ensure_ascii=True))
    by = {s["id"]: s for s in stops}
    st = by.get(STOP)
    assert st and st["set"], f"the run did not come to {STOP}: {list(by)}"
    check(st["kerb"] is not None and st["waiting"] > 0, f"a stop on the roadway, its kerb {st['kerb']} m out, {st['waiting']} waiting")
    check(abs(st["set"]["v"]) <= 1.0 and st["set"]["left"] <= 3.0, f"its crowd sets off as the tram comes to a stand: {st['set']}")
    check(st["inLane"] is None or (st["inLane"]["v"] <= 1.0 and st["arrive"] - st["inLane"]["clock"] < 3),
          f"nobody in the car lane before: {st['inLane']}, the tram stood at {st['arrive']}")
    check(st["left"] == 0, f"they board: {st['left']} left of {st['waiting']}")
    check(st["off"] > 0 and st["walkers"] == st["off"], f"those off go on as walkers: {st['walkers']} of {st['off']}")
    plat = [s for s in stops if s["kerb"] is None and s["set"]]
    check(all(s["set"]["v"] > 1.0 for s in plat), f"at a platform they set off as it rolls in: {[(s['id'], s['set']['v']) for s in plat]}")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", help="another checkout, whose page is measured and not checked")
    ap.add_argument("--shot", help="a picture 12 m before the stop, with --root")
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
