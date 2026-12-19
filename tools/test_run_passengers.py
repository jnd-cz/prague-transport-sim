# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's passengers on the city's page (#1203 step 1; src/rideGame.js, src/stopCrowd.js, src/passengers/consist.js):
python -P -E tools/test_run_passengers.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick), with the timetable's trams, driven by the autopilot over its
first trip: at each stop the crowd drawn for it boards through the open doors and those to alight get off, the count
going through the doors (no one boards or alights away from a stop), the autopilot leaving only once the doorway is
clear, the desk showing the count; a request stop nobody waits at and nobody leaves at is passed and not penalised; the
trip's last stop: everybody off. The same run begun again: the same crowds (the stops' own streams)."""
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
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

STEP = 0.05

# Begin and pause before the first frame, as tools/bench/city_run.js does. Otherwise by the time the test can
# pause the ride a variable number of steps has run, changing the traffic, stops and even the switches taken.
BEGIN = """async ({first, date}) => {
  window.runSeed = 3;
  await window.cityPage.begin(`?radio=0&trams=1&trip=${first}&day=${date}&temp=autumn&weather=dry&traffic=medium`);
  const A = window.ride;
  A.paused = true;
  if (!A.ride.line || !A.game.onRun || !A.trams) throw new Error('no run with the timetable trams');
  if (A.traffic?.feed) A.traffic.feed.auto = false;
}"""

# on the autopilot over the run's first trip: each stop's crowd, those on and off through the doors and where, the dwell
DRIVE = """async ([dt, max]) => {
  const A = window.ride, G = A.game, R = A.ride, T = G.tram;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  const { stopsWatch } = await import('/tools/bench/stops.js');
  const watch = stopsWatch(G);
  if (!A.pilot) A.pilot = new Autopilot();
  const stops = new Map(), away = { in: 0, out: 0 }, closedEarly = [];
  const upd = G.pax.update.bind(G.pax);
  G.pax.update = (h, open, opening) => {
    const xs = upd(h, open, opening), st = G.stops[G.nextStop];
    for (const x of xs) {
      const at = st && G._atStop(st) && Math.abs(T.v) < 0.05;
      if (!at) away[x.dir]++;
      const o = stops.get(st?.n);
      if (o) o[x.dir]++;
    }
    return xs;
  };
  const trip0 = G.stops[G.nextStop].trip;
  let doorsWere = G.doorState, i = 0, desk = null;
  for (; i < max && G.onRun; i++) {
    const st = G.stops[G.nextStop];
    if (!st || st.trip !== trip0) break;
    if (!stops.has(st.n)) stops.set(st.n, { name: st.name, request: !!st.request, drawn: st.waiting, alightFrac: +st.alightFrac.toFixed(2), in: 0, out: 0, arrive: null, leave: null, aboard0: G.pax.aboard });
    const o = stops.get(st.n);
    // Load the network at fixed 20 s intervals, as in the seeded drives.
    if (A.traffic?.feed && i % Math.round(20 / dt) === 0) await A.traffic.feed.sync(...A.traffic.traffic.focus());
    const before = watch.before();
    A.step(dt);
    watch.after(before);
    if (st.arrived && o.arrive === null) { o.arrive = G.clock; o.toAlight = st.alight; o.boarders = st.boarders; }
    if (doorsWere !== 'closing' && G.doorState === 'closing' && G._atStop(st) && !G.doorwayClear(st)) closedEarly.push(st.name);
    doorsWere = G.doorState;
    if (st.done) { o.leave = G.clock; o.served = st.served; o.missed = G.log[G.log.length - 1]?.missed ?? false; o.aboard1 = G.pax.aboard; }
    if (G.pax.aboard > 0 && desk === null) { A.hud.update(G, G.opts); desk = [G.pax.aboard, document.querySelector('#pax .n').textContent]; } // (the desk as a frame draws it)
  }
  const last = G.stops.filter((x) => x.trip === trip0).pop();
  // The city has no opts.startStop: 60 s late is outside the first departure's minute but within the next one's three.
  const timed = { ...G, nextStop: 1, stops: [{}, { sched: 100, departClock: 160 }, { sched: 200, departClock: 260 }, {}] };
  const first = stopsWatch(timed);
  timed.nextStop = 3;
  const measured = watch.result(3, null);
  return { calls: measured.paxStops, problems: G.paxProblems, onTime: first.result(3, null).depOnTime,
    steps: i, left: R.left, s: T.s, stops: [...stops.values()], away, closedEarly, desk, shown: getComputedStyle(document.getElementById('pax')).display,
    aboardEnd: G.pax.aboard, lastDone: !!last?.done, penalties: G.penalties, score: G.score };
}"""

# Same platform, two trips (#1203, 9 to 10 at Nákladové nádraží Žižkov). Close as soon as the leaves clear,
# while the last people to alight are still on the steps. The driver opens again there for the next trip.
TRANSFER = """async (dt) => {
  const { createConsist } = await import('/src/passengers/consist.js');
  const { RideGame } = await import('/src/rideGame.js'), { CrowdWalk } = await import('/src/crowdWalk.js');
  const { rng } = await import('/src/random.js');
  const { platformOf } = await import('/src/platformRules.js');
  const { T3, COUPLING_GAP } = await import('/src/tram.js');
  const last = { i: 0, n: 0, trip: 0, target: 100, zone: [95, 105], departClock: null, waiting: 0, last: true, alightFrac: 1 };
  platformOf(last, null);
  const first = { ...last, i: 1, n: 1, trip: 1, waiting: 7, last: false, alightFrac: 0 };
  const G = Object.assign(Object.create(RideGame.prototype), {
    tram: { s: 100, v: 0, cars: 2, length: 2 * T3.length + COUPLING_GAP }, ride: { following: true },
    route: { at: (x) => ({ x, y: 0 }), offset: (x, y) => ({ x, y }) },
    clock: 0, run: true, stops: [last, first], runStops: new Map([[0, last], [1, first]]), nextStop: 0,
    doorState: 'open', onFoot: [], runners: [], serves: 0, score: 0, log: [], messages: [], penalties: {},
    _mark: { score: 0, log: 0, penalties: {} }, paxProblems: [],
  });
  let out = 0;
  G.pax = createConsist(window.ride.game.pax.cars[0].c.layout, { cars: 2, crush: T3.crushCapacity, rand: rng(547),
    onDepart: () => out++ });
  G.pax.load(31);
  G.crowdWalk = new CrowdWalk(G);
  const step = () => { G.clock += dt; G._runStep(dt); G._next(); };
  while (G.clock < 30 && !G.doorwayClear(last)) step();
  const onSteps = last.alight;
  G.doorState = 'closing';
  for (let i = 0; i < 3 / dt; i++) step();
  const held = G.nextStop === 0 && last.done && out === 31;
  G.doorState = 'closed';
  step();
  if (G.nextStop === 1) G.doorState = 'open';
  while (G.clock < 60 && first.waiting) step();
  return { onSteps, held, boarded: G.pax.boarded, served: G.serves, log: G.log.length };
}"""

CROWDS = """() => window.ride.game.stops.slice(0, 12).map((s) => [s.n, s.waiting, +s.alightFrac.toFixed(3)])"""


def main_test(base, transfer_only=False):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        ctx = browser.new_context(viewport={"width": 1100, "height": 700}, locale="en-US")
        ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
        page = ctx.new_page()
        page.set_default_timeout(1200000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"
        page.evaluate(BEGIN, pick)
        transfer = page.evaluate(TRANSFER, STEP)
        check(transfer["onSteps"] > 0 and transfer["held"] and transfer["log"] == 1,
              f"the trip finishes once as the doors close, everyone off, held at its last stop: {transfer}")
        check(transfer["served"] == 2 and transfer["boarded"] == 7,
              f"the next trip boards at the same platform before moving off: {transfer}")
        if transfer_only:
            browser.close()
            check(errors == [], f"page errors {errors[:3]}")
            return fails
        c1 = page.evaluate(CROWDS)
        r = page.evaluate(DRIVE, [STEP, 120000])
        for s in r["stops"]:
            print(json.dumps(s, ensure_ascii=True))
        print(json.dumps({k: r[k] for k in ("steps", "away", "closedEarly", "desk", "shown", "aboardEnd", "lastDone", "penalties")}, ensure_ascii=True))
        S = [s for s in r["stops"] if s["leave"] is not None]
        boarded, alighted = sum(s["in"] for s in S), sum(s["out"] for s in S)
        check(len(S) >= 5 and r["lastDone"], f"the run's first trip driven to its last stop: {len(S)} stops at {r['s']:.1f} m, left: {r['left']}")
        check(boarded > 0 and alighted > 0, f"through the doors: {boarded} on, {alighted} off over {len(S)} stops")
        check(not r["problems"], f"passenger counts and places hold at every stop: {r['problems'][:1]}")
        check([(s["name"], s["in"], s["out"]) for s in r["calls"]] == [(s["name"], s["in"], s["out"]) for s in S],
              "the stops watcher agrees with the door crossings at every stop")
        dwell = [s for s in r["calls"] if s["served"] and (s["dwell"] is None or abs(sum(s["phases"].values()) - s["dwell"]) >= 0.1)]
        check(not dwell, f"every served stop's dwell is accounted for: {dwell[:1]}")
        check(r["onTime"] == 0.5, f"60 s late is on time only after the first departure: {r['onTime']}")
        check(r["away"] == {"in": 0, "out": 0}, f"no one on or off away from a stop: {r['away']}")
        check(all(s["in"] >= s["boarders"] for s in S if s["served"] and s.get("boarders") is not None),
              f"every stop served: its crowd all aboard (and comers): {[(s['name'], s.get('boarders'), s['in']) for s in S][:8]}")
        mids = [s for s in S[:-1] if s["served"]]
        check(all(s["out"] == s["toAlight"] for s in mids if s.get("toAlight") is not None),
              f"those to alight got off: {[(s['name'], s.get('toAlight'), s['out']) for s in mids][:8]}")
        check(not r["closedEarly"], f"the autopilot closed the doors only with the doorway clear: {r['closedEarly']}")
        check(r["shown"] != "none" and r["desk"] is not None and r["desk"][1].split(" / ")[0] == str(r["desk"][0]), f"the desk's count shown on a run: {r['desk']}")
        quiet = [s for s in S if s["request"] and s["drawn"] == 0 and s["alightFrac"] == 0]
        check(all(not s["missed"] for s in quiet), f"request stops with nobody passed unpenalised: {[(s['name'], s['served'], s['missed']) for s in quiet]}")
        check(r["aboardEnd"] == 0 and S[-1]["out"] == S[-1]["aboard0"], f"the trip's last stop: everybody off ({S[-1]['out']} of {S[-1]['aboard0']}), {r['aboardEnd']} left aboard")
        check("leftBehind" not in r["penalties"], f"no one left unable to get off or shut out: {r['penalties']}")

        page.evaluate(BEGIN, pick)
        c2 = page.evaluate(CROWDS)
        check(c1 == c2 and any(w > 0 for _, w, _ in c1), f"the same run begun again: the same crowds {c1[:6]}")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--transfer", action="store_true", help="only check alighting and boarding across consecutive trips")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1500, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}", args.transfer)
    finally:
        server.shutdown()
    print("a run's passengers:", "OK" if not fails else json.dumps(fails))
    sys.exit(1 if fails else 0)
