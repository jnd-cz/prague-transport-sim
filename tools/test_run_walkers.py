# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's stops and the city's walkers on the city's page (#1203 step 3; src/stopAccess.js, src/rideGame.js _comeOnFoot,
walkerOut, src/traffic.js walkerAt): python -P -E tools/test_run_walkers.py (tools/serve.py's handler on a free port;
needs data/ with the city's tiles and lanes, data/city.routes.json and data/tram.gtfs.zip).

The run of test_run_passengers with the city's traffic, driven by the autopilot to the first stop of its first trip
where five or more wait and someone gets off. There:
- the stop's platform has its accesses (the tiles' network layer), on the platform's side of the track along it;
- one coming to the stop, set due a few seconds after the tram stands (st.nextCome), is a walker of the traffic on an
  access's walk going to it, comes off the footways there and walks in to a door as the line game's comer (its figure
  drawn), and boards (the autopilot taken off while it does, the doors left open);
- one more coming due as the tram is ready to leave (st.sched moved to then) runs, on the footways and along the platform,
  and the autopilot waits for them with the doors open: they board, waited for (WAITED_FOR points once the stop is done);
- those getting off walk to the access nearest their door and on as walkers of the traffic, from where the access is.
At Lipanská (a street stop), with the doors open, people getting off and boarding, a car on the lane between the track
and the kerb stands behind the stop until the tram pulls away (#1203 step 4)."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, PRELUDE, Quiet, begin_paused, holder  # noqa: E402

STEP = 0.05
# The ride's seed, as tools/test_run_crowd.py has one and for its reason: the same run, whose traffic can jam for good before
# Líbeznická (#733). Which stop is the first with five waiting is the seed's too, and RUN needs an access there with 10 m of
# approach that ends near a door: Nádraží Holešovice has none (seeds 1, 5, 8 to 10, 12, 14 and most to 34), Dělnická has two
# (13, 15, 17). 15 and 17 pass.
SEED = 17

# to the first stop of the first trip where `min` or more wait and some get off, by the autopilot, until the tram stands
# there with its doors open
TO = """async ([dt, min]) => {
  const A = window.ride, G = A.game, T = G.tram;%s
  const { Autopilot } = await import('/src/autopilot.js'), stuck = stuckWatch(G), chunk = Math.round(20 / dt);
  // (on until `there` holds; where the tram stands without getting on: what holds it)
  const drive = async (there) => {
    for (let i = 0; i < 200000 && !there(); i++) {
      if (i %% chunk === 0) { await settle(); const s = stuck(); if (s !== null) return held(s); }
      A.step(dt);
    }
    return null;
  };
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  const trip0 = G.stops[G.nextStop].trip, st = G.stops.find((s, k) => k > G.nextStop && s.trip === trip0 && s.waiting >= min && !s.request && s.alightFrac > 0.1);
  if (!st) return null;
  let jam = await drive(() => st.target - T.s <= 300);
  if (jam) return jam;
  await settle(); // (the traffic's footways round the stop, before it is asked for its accesses)
  jam = await drive(() => st.arrived && G.doorState === 'open');
  if (jam) return jam;
  const acc = G.stopAccess ? G.stopAccess.of(st) : null;
  return { name: st.name, i: G.stops.indexOf(st), waiting: st.waiting, alight: st.alight, band: st.band, target: +st.target.toFixed(1),
    zone: st.zone.map((v) => +v.toFixed(1)), ends: G.platformEnds(st).map((v) => +v.toFixed(1)), standing: +T.s.toFixed(1),
    access: acc && acc.map((a) => ({ d: a.d, along: +a.along.toFixed(1), lat: +a.lat.toFixed(2), walk: +a.walk.path.length.toFixed(1), s: +a.s.toFixed(1) })) };
}""" % PRELUDE

# Count alighters on the real ride only after PARITY (its clones need their own walkerOut and random streams).
# One comer due in `due` s: the autopilot off so the doors stay open, with frames drawn until they are aboard.
COME = """async ([dt, i, due, max]) => {
  const A = window.ride, G = A.game, T = G.tram, P = A.people, st = G.stops[i], TR = G.stopAccess.traffic;
  const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  window._outs = [];
  const walkOut = G.walkerOut.bind(G);
  G.walkerOut = (a, person) => {
    const w = walkOut(a, person);
    window._outs.push({ access: [+a.x.toFixed(1), +a.y.toFixed(1)], walker: !!w && TR.slots.includes(w) &&
      w.alpha === 1 && w.walked === 0 && w.walk === a.walk && !!person && w.person === person });
    return w;
  };
  A.pilot = null;
  const runners0 = new Set(G.runners);
  st.nextCome = G.clock + due;
  const out = { frames: [], free: TR.slots ? TR.slots.filter((x) => !x).length : null, cap: TR.walkerCap, access: G.stopAccess.of(st).length };
  let walker = null, runner = null;
  for (let k = 0; k < max; k++) {
    A.step(dt, 10);
    await frame();
    if (!walker) { const e = G.onFoot.find((x) => x.st === st); if (e) walker = { e, w: e.w, from: +e.w.s.toFixed(1), at: +e.a.s.toFixed(1), dir: e.w.dir, along: e.a.along, lat: e.a.lat, slot: TR.slots.indexOf(e.w) }; }
    // (the walker's own: several may come at once, the stream's due within COME_LEAD s)
    if (!runner && walker?.e.taken) runner = window._spawned.find((r) => !runners0.has(r) && r.person === walker.w.person) || null;
    const person = walker?.w.person, records = person ? P.recs.filter((x) => x.key === person.key) : [];
    out.frames.push({ t: +G.clock.toFixed(1), onFoot: G.onFoot.length, walkerIn: walker ? TR.slots.includes(walker.w) : null,
      walkerS: walker ? +walker.w.s.toFixed(1) : null, runner: runner ? runner.state : null, runnerS: runner ? +runner.s.toFixed(1) : null,
      drawn: records.length === 1 && records[0].n === person.n && !records[0].chair && !records[0].stroller,
      rider: !!records[0]?.pax, waiting: st.waiting, aboard: G.pax.aboard, doors: G.doorState,
      toAccess: [...A.crowd.pax.ghosts.values()].filter((g) => g.along?.access).length });
    if (runner?.state === 'aboard') break;
  }
  if (walker) out.walker = { from: walker.from, at: walker.at, dir: walker.dir, slot: walker.slot, look: walker.w.person?.n, taken: !!walker.e.taken };
  if (runner) out.runner = { s0: runner.s0 ?? null, lat: +runner.lat.toFixed(2), look: runner.look, state: runner.state, along: +walker?.along.toFixed(1),
    accLat: walker ? +walker.lat.toFixed(2) : null };
  return out;
}"""

# The same ten people leave the same tram at the stop just reached, first with no frames, then
# with the passenger view synced at 10 Hz. The step, access and traffic random stream must match.
PARITY = """async ([dt, i]) => {
  const A = window.ride, base = A.game;
  const { createConsist } = await import('/src/passengers/consist.js');
  const { PassengerView } = await import('/src/passengerView.js');
  const { rng } = await import('/src/random.js');
  const once = (draw) => {
    const G = Object.create(base), T = Object.create(base.stopAccess.traffic), view = new PassengerView();
    const out = [];
    T.slots = new Array(16).fill(null); T.rand = rng(19);
    G.stopAccess = { traffic: T, near: (s, at) => base.stopAccess.near(base.stops[i], at) };
    G.walkingOff = new Set();
    G.pax = createConsist(base.pax.cars[0].c.layout, { cars: G.tram.cars, crush: 150, rand: rng(17),
      onDepart: (k, a) => G._alighter(k, a) });
    G.pax.load(10); G.pax.alight(10);
    let visible = 0;
    const aboard = new Map(), platform = new Map();
    G.walkerOut = (a, person) => { out.push([G.clock, a.walk.edge, a.s, person.key, person.n]); return base.walkerOut.call(G, a, person); };
    for (let n = 0; n < 60 / dt; n++) {
      G.clock += dt;
      G._walkOffStep(dt);
      G.pax.update(dt, true);
      if (draw && n % 2 === 0) {
        for (const r of view.sync(G, A.model, A.crowd).recs) (r.parent ? aboard : platform).set(r.key, r.n);
        visible = Math.max(visible, [...view.ghosts.values()].filter((g) => g.along?.access).length);
      }
    }
    const walkers = T.slots.filter(Boolean);
    const same = new Set(walkers.filter(({ person: p }) => p && aboard.get(p.key) === p.n && platform.get(p.key) === p.n).map((w) => w.person.key));
    return { state: { out, next: T.rand(), walkers: walkers.length }, same: same.size, visible, left: view.ghosts.size };
  };
  return [once(false), once(true)];
}"""


# where each comer began: recorded as G._spawnWalker makes them
SPY = """() => {
  const G = window.ride.game, f = G._spawnWalker;
  window._spawned = [];
  G._spawnWalker = function (st, from, at) { f.call(this, st, from, at); const r = this.runners[this.runners.length - 1]; r.s0 = +r.s.toFixed(1); r.at = at; window._spawned.push(r); };
}"""

# one due `due` s on, the tram ready to leave `ready` s on (st.sched): the autopilot on; until they are aboard or it leaves
RUN = """async ([dt, i, due, ready, max]) => {
  const A = window.ride, G = A.game, T = G.tram, st = G.stops[i];
  const { Autopilot } = await import('/src/autopilot.js');
  const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  // Let the earlier crowd board before making one runner the sole reason to hold the doors.
  let toAccess = 0;
  const count = () => { toAccess = Math.max(toAccess, [...A.crowd.pax.ghosts.values()].filter((g) => g.along?.access).length); };
  st.nextCome = Infinity;
  const busy = () => st.waiting || st.alight || G.onFoot.length || G.runners.some((r) => r.st === st && r.state !== 'left');
  for (let k = 0; k < max && busy(); k++) {
    A.step(dt, 5);
    await frame();
    count();
  }
  A.pilot = new Autopilot();
  const runners0 = new Set(G.runners), feet0 = new Set(G.onFoot);
  st.nextCome = G.clock + due; st.sched = G.clock + ready; st.readyAt = null; // (ready to leave again at the new time)
  // Choose a real access with enough approach to still be running a second later, even on a short platform.
  const a = G.stopAccess.of(st).find((a) => Math.max(a.s, a.walk.path.length - a.s) >= 10 &&
    Math.abs(G.doorS(...G._nearestDoor(a.along)) - a.along) < 10);
  if (!a) throw new Error('no access with 10 m of approach close to a door');
  G._comeOnFoot(st, [a]);
  st.nextCome = Infinity;
  let e = null, r = null, waitedFor = false, held = false, ran = false, ranOnFoot = false;
  const t0 = G.clock;
  for (let k = 0; k < max && st.departClock === null; k++) {
    A.step(dt, 10);
    await frame();
    if (!e) e = G.onFoot.find((x) => !feet0.has(x)) || null;
    if (e?.ran && !e.taken) ranOnFoot = true;
    if (!r && e?.taken) r = window._spawned.find((x) => !runners0.has(x) && x.person === e.w.person) || null;
    if (r?.ran) ran = true;
    if (e?.waitedFor || r?.waitedFor) waitedFor = true;
    if (st.readyAt != null && G.runnersFor(st) && G.doorState === 'open') held = true;
    count();
    if (r?.state === 'aboard') break;
  }
  return { onFoot: !!e, taken: !!e?.taken, ranOnFoot, ran, waitedFor, held, rWaitedFor: !!r?.waitedFor, came: st.came ?? null, readyAt: st.readyAt == null ? null : +(st.readyAt - t0).toFixed(1), state: r ? r.state : null,
    waited: st.waited ?? 0, cameRan: G.came.ran, t: +(G.clock - t0).toFixed(1), doors: G.doorState, toAccess };
}"""

# on with the autopilot past the stop, those getting off walking to the accesses
ON = """async ([dt, i, max]) => {
  const A = window.ride, G = A.game, T = G.tram, C = A.crowd, st = G.stops[i];%s
  const { Autopilot } = await import('/src/autopilot.js');
  A.pilot = new Autopilot();
  const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  let ghosts = 0, toAccess = 0, still = 0; // (still: s the tram has stood)
  for (let k = 0; k < max && !(st.done && T.s - st.target > 80 && C.pax.ghosts.size === 0); k++) {
    if (k %% Math.round(2 / dt) === 0) await settle(); // (each 20 s: ten steps a turn)
    still = Math.abs(T.v) < 0.05 && C.pax.ghosts.size === 0 ? still + 10 * dt : 0;
    if (still > 180) return { ghosts, toAccess, outs: window._outs, done: st.done, left: 0, waited: st.waited ?? 0, ...held(Math.round(T.s)) };
    A.step(dt, 10);
    await frame();
    ghosts = Math.max(ghosts, C.pax.ghosts.size);
    toAccess = Math.max(toAccess, [...C.pax.ghosts.values()].filter((g) => g.along?.access).length);
  }
  return { ghosts, toAccess, outs: window._outs, done: st.done, left: C.pax.ghosts.size, waited: st.waited ?? 0 };
}""" % PRELUDE


# Lipanská in the direction with a car lane between the track and the kerb: the morning trip of 9 nearest 08:00
STREET_TRIP = """async () => {
  const { readRuns } = await import('/src/runCards.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, depots, truth] = await Promise.all([j('/data/city.routes.json'), j('/data/city.depots.json'), j('/data/truth.json')]);
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const covered = new Set(routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const sid = day.stopIds.indexOf('U339Z1P');
  const trips = day.trips.map((t, i) => ({ t, call: day.callStops[i].indexOf(sid) }))
    .filter(({ t, call }) => String(t[1]) === '9' && covered.has(t[7]) && call > 0);
  const x = trips.sort((a, b) => Math.abs(a.t[3] - 28800) - Math.abs(b.t[3] - 28800))[0];
  return x && { trip: x.t[0], call: x.call, date: day.date };
}"""

# A car alone coming at 5 m/s, 12 m short of the stop's area. The tram begins with doors open; the pilot closes them
# and drives on. Read the car's front against the tile's lane span, independently of the traffic's stop area.
STREET = """async (dt) => {
  const A = window.ride, G = A.game, X = A.traffic, T = X.traffic, st = G.stops[G.nextStop];
  A.paused = true;
  await X.feed.sync(...T.focus());
  const { Autopilot } = await import('/src/autopilot.js');
  const { stopsWatch } = await import('/tools/bench/stops.js');
  const watch = stopsWatch(G);
  const r = [...T.ground.roadHeights.stopLane.values()].flat().find((a) => a[0] === st.id && a[4] > 215);
  if (!r) return { error: 'no street lane', id: st.id };
  const lane = T.laneList.find((l) => l.ln === r[1]), lo = Math.min(lane.sOf(r[2] / 100), lane.sOf(r[3] / 100));
  if (lo < 13) return { error: 'short approach', lo, id: st.id };
  T.cars.length = 0;
  T.level = { ...T.level, cars: 0 };
  const c = { model: 0, active: true, alpha: 1, kind: 'road', lane, road: lane.road, dir: lane.dir, conn: null,
    path: lane.path, v: 10, vNow: 5, hitTram: false, stood: 0 };
  T._identify(c);
  c.s = lo - 12 - c.half;
  T.cars.push(c);
  A.pilot = new Autopilot();
  let stood = 0, farthest = -Infinity, entered = null;
  for (let i = 0; i < 90 / dt && c.active; i++) {
    const before = watch.before();
    A.step(dt);
    watch.after(before);
    const front = c.s + c.half - lo;
    if (st.departClock == null) farthest = Math.max(farthest, front);
    if (G.doorState === 'open' && c.vNow < 0.1 && c.waitFor === G.tram && c.stopHold === r) stood += dt;
    if (front > 0) { entered = G.clock; break; }
  }
  return { id: st.id, lane: lane.ln, stood, farthest, depart: st.departClock, entered, call: watch.result(1, null).paxStops[0] };
}"""


def main_test(base):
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
        street = page.evaluate(STREET_TRIP)
        assert street, "no morning trip of line 9 at Lipanská"
        pick = page.evaluate(PICK)
        assert pick, "no vehicle of two trips chained to its last"
        begin_paused(page, pick["first"], pick["date"], seed=SEED, traffic="medium")
        check(page.evaluate("() => !!(window.ride.traffic && window.ride.game.stopAccess && window.ride.people)"),
              "a run with the city's traffic joins its stops and the walkers (game.stopAccess)")
        page.evaluate(SPY)
        at = page.evaluate(TO, [STEP, 5])
        print(json.dumps(at, ensure_ascii=True))
        assert at, "no stop of the first trip with five or more waiting and some getting off"
        if "stuck" in at:
            check(False, f"the tram comes to the stop: it stands at {holder(at)} (a jam in the traffic, #733: the seed is no good, see SEED)")
            browser.close()
            return fails
        acc = at["access"] or []
        lo, hi = at["ends"]
        b0, b1 = at["band"]
        check(len(acc) > 0, f"its platform has accesses: {len(acc)}")
        check(all(lo - 8 <= a["along"] <= hi + 8 and b0 - 1 <= -a["lat"] <= b1 + 5 for a in acc),
              f"along the platform ({lo}-{hi}) on its side within its band {at['band']} and 5 m: {[(a['along'], a['lat'], a['d']) for a in acc]}")
        hidden, drawn = page.evaluate(PARITY, [STEP, at["i"]])
        check(hidden["state"] == drawn["state"], f"identical handoffs and stream with or without drawing: {hidden}, {drawn}")
        check(len(drawn["state"]["out"]) == drawn["state"]["walkers"] == 10 and drawn["visible"] > 0 and not drawn["left"],
              "each alighter becomes a walker once, walks drawn to an access and gone afterwards")
        check(drawn["same"] == 10, "ten distinct figures keep their identities from the saloon to the platform and back onto footways")
        r = page.evaluate(COME, [STEP, at["i"], 4, 1200])
        F = r["frames"]
        for f in F[::10]:
            print(json.dumps(f, ensure_ascii=True))
        print(json.dumps({k: v for k, v in r.items() if k != "frames"}, ensure_ascii=True))
        w, run = r.get("walker"), r.get("runner")
        check(w is not None and w["slot"] >= 0, f"the one coming is a walker of the traffic first: {w}")
        check(w is not None and w["taken"] and (w["from"] - w["at"]) * w["dir"] < 0,
              "it walks along the access's walk to the access and comes off the footways there")
        check(run is not None and run["s0"] is not None and abs(run["s0"] - run["along"]) < 0.2 and b0 - 0.01 <= -run["lat"] <= b1 + 0.01,
              f"and walks in from the access (along {run and run['along']}, across {run and run['lat']} in the band) as the line game's comer: {run}")
        check(run is not None and run["look"] == w["look"], "the same figure (the walker's look)")
        check(any(f["walkerIn"] and f["drawn"] for f in F) and any(f["runner"] and f["drawn"] for f in F)
              and any(f["rider"] and f["drawn"] for f in F), "one figure drawn on foot, walking in and boarding (the page's People)")
        check(run is not None and run["state"] == "aboard", f"and boards: {run and run['state']}, aboard {F[-1]['aboard']}")
        q = page.evaluate(RUN, [STEP, at["i"], 6, 1, 1200])
        print(json.dumps(q, ensure_ascii=True))
        check(q["onFoot"] and q["ranOnFoot"], "one due as the tram is ready to leave runs on the footways")
        check(q["ran"] and q["state"] == "aboard", f"and along the platform, and boards: {q['state']}")
        check(q["readyAt"] is not None and q["held"] and q["waitedFor"],
              f"the autopilot ready to leave ({q['readyAt']} s) waits for them with the doors open")
        o = page.evaluate(ON, [STEP, at["i"], 2400])
        check("stuck" not in o, "the tram drives on from the stop" + (f": it stands at {holder(o)}" if "stuck" in o else ""))
        print(json.dumps(o, ensure_ascii=True))
        check(o["waited"] >= 1, f"waited for at the stop: {o['waited']} (WAITED_FOR points each)")
        outs = o["outs"] or []
        most = max([o["toAccess"], q["toAccess"]] + [f["toAccess"] for f in F])
        check(most > 0, f"those getting off walk to an access: {most} at most at once")
        check(len(outs) > 0 and all(x["walker"] for x in outs),
              f"and walk on from it as walkers of the traffic: {len(outs)} ({outs[:4]})")
        check(o["done"] and o["left"] == 0, "past the stop nobody is left walking off the platform")
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={street['trip']}&day={street['date']}&stop={street['call']}&seed=1&traffic=medium")
        page.wait_for_function("() => window.ride && window.ride.game.onRun && window.ride.traffic")
        s = page.evaluate(STREET, STEP)
        print(json.dumps(s, ensure_ascii=True))
        assert "error" not in s, s
        check(s["id"] == "U339Z1P" and s["call"]["in"] > 0 and s["call"]["out"] > 0, "passengers on and off at the street stop")
        check(s["stood"] > 1 and -2 < s["farthest"] <= 0, "the car waits behind the stop while the doors are open")
        check(s["depart"] is not None and s["entered"] is not None and s["entered"] > s["depart"], "it enters once the tram pulls away")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS + ["city.roads.json", "city.lanes.json"]):
        print("skipped: needs " + ", ".join(NEEDS + ["city.roads.json", "city.lanes.json"]))
        sys.exit(0)
    faulthandler.dump_traceback_later(1500, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("a run's stops and the city's walkers:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
