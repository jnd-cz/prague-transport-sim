# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop's crowd on its way to the doors (#945, #1203; src/crowdWalk.js): python -P -E tools/test_street_stop.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and data/tram.gtfs.zip).

By the autopilot, at stops where main had people on the road or the rails before this (#1203, the maintainer, 2026-12-19): the
track bends within the 60 m in which they set off, and their places were the tram's. Brezineveska on the roadway, where people
keep behind the kerb until the tram stands; Staromestska from Manesuv most (line 18) and from Karlovy lazne; Karlovy lazne; and
Strossmayerovo namesti with the tram 35 m short of the sign, as second behind another. `slow`: the tram rolls in at 13 km/h from
75 m out, as a careful driver: people set off below 4 m/s, which the autopilot alone is there only for the last metres. They set
off before the tram stands, every step they are on the platform (its band and its ends), none is faster than a run or jumps, all
get on, and nobody is in the way of a moving car at the stop on the roadway. The tram stands within 4 m of its sign, or of where the
autopilot holds it behind a car standing on its track past the sign (5.3 m behind the car's rear, src/autopilot.js): at Brezineveska
a queue from the junction beyond reached back over the stop and the tram stood 4.8 m short, 5.3 m behind the last car (#1466).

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

STEP = 0.05
# (stop, line, m short of the sign, slow)
CASES = (("U718Z1P", "17", 0, False), ("U703Z1P", "18", 0, False), ("U703Z2P", "17", 0, True), ("U221Z2P", "17", 0, True), ("U717Z2P", "12", 35, False))
SLOW_FROM = 25   # m before the stop at least where the first set off as the tram rolls in slowly
RUN = 6.0   # m/s (src/passengerView.js SPRINT 5)
OUT = 0.25  # m past the platform's band or ends at most (the car's chord against the track's curve)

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

# the limit at 13 km/h from 75 m before the stop on (`slow`): the list the autopilot reads, made again with the route, and the one it
# has the limit here and the next one from (src/rideGame.js limits, currentLimit, nextLimitChange)
CREEP = """const cap = (s, v) => (s > st.target - 75 && s <= st.target ? Math.min(v, 13) : v), LA = G.lists.limitAt.bind(G.lists);
    let of = null, low = null;
    const capped = (L) => { of = L; low = Object.create(L); low.at = (s) => cap(s, L.at(s)); };
    G.lists.limitAt = (s) => cap(s, LA(s));
    Object.defineProperty(G, 'limits', { configurable: true, get() { if (G.lists.lim !== of) capped(G.lists.lim); return low; } });"""

# to the next stop `id` and through it (the tram `short` m before its sign, behind the tail of one standing there), every step drawn:
# of those waiting the most any is off the platform (`off`: across it past its band, at the roadway stop its kerb; along it past its
# ends) while the tram comes and (at a platform) while it stands, how far they came to meet it (`came`; `from`: m before the stop as the first had come 0.5 m), the fastest of them (m/s), in a
# moving car's way (`hit`), and s from its standing until the first and the last is on; `stand`: as it came to stand there, what the
# autopilot stopped for, its stop point in m before the sign and the rear of the first car on our track ahead in m past the sign
DRIVE = """async ([dt, id, short, slow]) => {
  const A = window.ride, G = A.game, T = G.tram, C = A.crowd;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops.find((s, i) => i >= G.nextStop && s.id === id);
  if (!st) return null;
  if (slow) { CREEP }
  if (short) { const gap = G.tramAheadGap.bind(G); G.tramAheadGap = () => { const g = gap(), d = st.target - short + 2 - T.s; return st.done || d < -1 ? g : g === null ? d : Math.min(g, d); }; }
  const [lo, hi] = G.platformEnds(st), [b0, b1] = st.band, kerb = st.kerb;
  const place = (r) => { const q = G.route.nearest(r.x, -r.z), o = G.route.at(q.s), h = G.route.heading(q.s); return [q.s, -(-h.hy * (r.x - o.x) + h.hx * (-r.z - o.y))]; };
  const out = { name: st.name, id, waiting: st.waiting, kerb, band: [b0, b1], ends: +(hi - lo).toFixed(1), came: 0, from: null, off: 0, at: null, offStanding: 0, fast: 0, hit: 0, gotOff: 0, walkers: 0, first: null, last: null, stand: null };
  const go = G.walkerOut.bind(G), was = new Map(), tr = G.stopAccess?.traffic;
  G.walkerOut = (a, p) => { const w = go(a, p); if (st.arrived && !st.done) { out.gotOff++; if (w != null) out.walkers++; } return w; };
  let spots = null;
  for (let i = 0; i < 30000 && !(st.arrived && (st.done || st.departClock !== null)); i++) {
    if (!st.arrived) spots = new Map(C.crowdSpots(st).slice(0, st.waiting).map((p) => [p.key, p]));
    A.step(dt);
    if (st.target - T.s > 100) continue;
    if (st.arrived && out.stand === null) {
      const P = A.pilot, c = (G.carsOnTrack || []).filter((o) => o.s > T.s).sort((a, b) => a.s - b.s)[0];
      out.stand = { why: P.stopWhy, before: P.stopAtS == null ? null : +(st.target - P.stopAtS).toFixed(1), car: c ? +(c.s - c.car.half - st.target).toFixed(1) : null };
    }
    if (st.arrived && out.first === null && st.waiting < out.waiting) out.first = +(G.clock - st.arriveClock).toFixed(1);
    if (st.arrived && out.last === null && st.waiting === 0) out.last = +(G.clock - st.arriveClock).toFixed(1);
    for (const r of C.sync(A.model, true).recs) {
      const q = spots.get(r.key);
      if (r.parent || !q) { was.delete(r.key); continue; }
      const [s, lat] = place(r), along = Math.max(0, lo - s, s - hi), inner = kerb !== null && !st.arrived ? kerb : b0;
      const off = Math.max(along, inner - lat, lat - b1);
      if (!st.arrived) {
        out.came = Math.max(out.came, +Math.hypot(r.x - q.x, r.z - q.z).toFixed(1));
        if (out.from === null && out.came > 0.5) out.from = +(st.target - T.s).toFixed(1);
        if (off > out.off) { out.off = +off.toFixed(2); out.at = [+(st.target - T.s).toFixed(1), +s.toFixed(1), +lat.toFixed(2)]; }
      } else if (kerb === null && lat > 1.5) out.offStanding = Math.max(out.offStanding, +off.toFixed(2)); // (nearer they go to the steps)
      const p = was.get(r.key);
      if (p) out.fast = Math.max(out.fast, +(Math.hypot(r.x - p[0], r.z - p[1]) / dt).toFixed(1));
      was.set(r.key, [r.x, r.z]);
      if (kerb !== null && lat < kerb - 0.3 && lat > 1.5) { const c = tr?._carAt(r.x, -r.z); if (c && (c.vNow ?? 0) > 0.3) out.hit++; }
    }
  }
  return { ...out, left: st.waiting, arrived: !!st.arrived, short: +(st.target - T.s).toFixed(1), problems: G.paxProblems };
}""".replace("CREEP", CREEP)

# on to `m` metres before the stop point of the stop `id`
TO = """async ([dt, id, m, slow]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  if (!A.pilot) A.pilot = new Autopilot();
  const st = G.stops.find((s, i) => i >= G.nextStop && s.id === id);
  if (slow) { CREEP }
  for (let i = 0; i < 24000 && !st.arrived && st.target - G.tram.s > m; i++) A.step(dt);
  return { left: st.target - G.tram.s, v: G.tram.v, name: st.name };
}""".replace("CREEP", CREEP)


def run(base, shot=None):
    errors, out = [], []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_context(viewport={"width": 1280, "height": 720}, locale="en-US").new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        for stop, line, short, slow in CASES:
            page.goto(f"{base}/index.html?line=city&trams=0")
            page.wait_for_function("() => window.ride")
            t = page.evaluate(TRIP, [stop, line])
            assert t, f"no morning trip of line {line} at {stop}"
            page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={t['trip']}&day={t['date']}&stop={t['call'] - 1}&seed=1&traffic=medium")
            page.wait_for_function("() => window.ride && window.ride.game.onRun && window.ride.crowd && window.ride.traffic && window.ride.game.stopAccess")
            page.evaluate("() => { window.ride.paused = true; }")
            if shot:   # (on from the stop before: to 35 m before this one, as the crowd stands there)
                print(json.dumps(page.evaluate(TO, [STEP, stop, 35, slow]), ensure_ascii=True))
                page.wait_for_timeout(1500)
                page.screenshot(path=f"{os.path.splitext(shot)[0]}-{stop}-{line}.png")
            out.append(page.evaluate(DRIVE, [STEP, stop, short, slow]))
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
    for (_, _, short, slow), st in zip(CASES, stops):
        assert st and st["arrived"], f"the run did not stand at its stop: {st}"
        who = f"{st['id']}{f', {short} m short' if short else ''}{', rolling in slowly' if slow else ''}"
        check(st["waiting"] > 0 and st["came"] > 0.5, f"{who}: the {st['waiting']} waiting come to meet the tram: {st['came']} m at most before it stands")
        check(not slow or (st["from"] or 0) >= SLOW_FROM, f"{who}: the first sets off with the tram {st['from']} m before the stop")
        check(st["off"] <= OUT, f"{who}: until it stands all of them on the platform: {st['off']} m off at most (m to the stop, along, across: {st['at']})")
        check(st["offStanding"] <= OUT, f"{who}: and while it stands: {st['offStanding']} m off at most")
        # (against the sign, or the car's hold where the autopilot stood behind a car on its track past it)
        want, against = short, "the sign" if not short else f"{short} m before it, behind the tram ahead"
        h = st.get("stand") or {}
        if h.get("why") == "car" and h.get("before") is not None and h["before"] > short:
            want, against = h["before"], f"a car's hold {h['before']} m before it, the car's rear {h['car']} m past it"
        check(abs(st["short"] - want) < 4, f"{who}: the tram stood {st['short']} m before the sign, measured against {against}")
        check(st["left"] == 0, f"{who}: they board, the first {st['first']} s and the last {st['last']} s after it stood: {st['left']} left")
        check(0 < st["fast"] <= RUN, f"{who}: none faster than a run: {st['fast']} m/s")
        check(st["problems"] == [], f"{who}: the passengers' counts and places right: {st['problems'][:2]}")
        if st["kerb"] is not None:
            check(st["hit"] == 0, f"{who}: none crosses in a moving car's way: {st['hit']} steps")
            check(st["gotOff"] > 0 and st["walkers"] == st["gotOff"], f"{who}: on the roadway those off go on as walkers: {st['walkers']} of {st['gotOff']}")
    check([s["kerb"] is not None for s in stops] == [True] + [False] * (len(CASES) - 1), f"the first on the roadway, the others at a platform: {[s['kerb'] for s in stops]}")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", help="another checkout, whose page is measured and not checked")
    ap.add_argument("--shot", help="a picture 35 m before each stop, with --root (and measured only from there)")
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
