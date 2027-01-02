# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run off its route on the city's page (#1261 step 4; src/freeRide.js rejoin, src/rideGame.js _offRoute,
src/cityDrive.js offerWays) and the line game's other driving rules there (step 5, src/rideGame.js _driveRules):
python -P -E tools/test_off_route.py [--audit FILE] (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

Across covered routes list the wrong turns with no legal way to a following stop within 10 km (--audit writes
the places as JSON). Count separately the exits that already face against the permitted direction. As in offerWays
use up to 12 following stops. A longer way can still be offered to the player.

A run of the pinned feed's first day (test_run_end's pick) is driven on the autopilot until a facing switch 60-150 m
ahead has another way out from which a one-ended tram gets to the run's next stop within 4 km. Thrown against the route,
the switch is said and the ride leaves the route; thrown back before the tram reaches it, the ride is on the route
again, no points off. Thrown against again and passed: sjetí z trasy, 150 points, and the card with the ways back.
"To <the next stop>" guides the tram (the radio sets the way's switches) until it is on the route again: said, the card
and the guide gone, no stop missed; on the autopilot it serves its next stop. The same switch passed again on the run
begun anew, "Back to <the stop>" begins the run at the stop served before it, its points then less the 150. On a run of three trips
or more a switch thrown 125-390 m ahead never puts the ride on a later trip that passes the same track. The driving
rules: the doors opened at 3 m/s cost 100 on a run, rolling back 30."""
import csv
import faulthandler
import hashlib
import io
import json
import os
import sys
import threading
import zipfile
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

STEP = 0.05

# driven as a driver drives (test_run_ride's: to the limit under the tram and the lower one ahead, braking in time)
KEEP = """const keep = (A, top = 40) => {
  const G = A.game, T = A.tram, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
  const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
  T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
};"""

# A window that loses its focus pauses a ride no autopilot drives (src/cabCommands.js blur), and the steps asked for then
# stand: not heard here, where another window may take it (#37; the test failed so on 2026-12-24)
FOCUS = "window.addEventListener('blur', (e) => { if (e.target === window) e.stopImmediatePropagation(); }, true);"

# on the autopilot to a facing switch 60-150 m ahead with another way out from which the next stop is within 4 km
FIND = """async (skip) => {
  const A = window.ride, R = A.ride, G = A.game;
  const { PlayerWays } = await import('/src/ridePlan.js');
  const { Autopilot } = await import('/src/autopilot.js');
  const sp = await (await fetch('/data/city.speeds.json')).json(), ways = new PlayerWays(R.graph, sp.dir);
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  const tried = new Set();
  let found = 0, i = 0;
  for (; i < 80000 && G.onRun; i++) {
    const n = R.nextSwitch(150);
    if (n && n.dist > 60 && n.paths.length >= 2 && !tried.has(n.sw)) {
      tried.add(n.sw);
      const k = n.paths.findIndex((q, j) => j !== n.at);
      const q = n.paths[k], leg = q.steps[q.steps.length - 1][1], e = leg >> 1, d = (leg & 1) ? -1 : 1;
      const here = { edge: e, dir: d, off: d > 0 ? 0 : R.graph.length[e] }, L = R.line;
      const st = L.stops.find((x) => x.s > R.s + n.dist + 5 && !G.runStops.get(x.n)?.done);
      const g = st && R.recPlace(L.rec.stops[st.n][1]), w = g && ways.to(here, [g]);
      if (w && !w.why && w.length < 4000 && found++ >= skip) return { steps: i, dist: n.dist, way: w.length, stop: st.name, k, at: n.at, s: R.s };
    }
    A.step(%s);
  }
  // (none: what the ride stands in, for the failure's text)
  const n = R.nextSwitch(400);
  return { none: { steps: i, paused: G.paused, pilot: !!A.pilot, onRun: G.onRun, ended: G.ended, derailed: G.derailed, left: R.left, off: G.off, s: R.s, v: A.tram.v,
    doors: G.doorState, clock: G.clock, nextStop: G.stops[G.nextStop]?.name ?? null, switchIn: n && n.dist, ways: n && n.paths.length, busy: A.core?.busy ?? null,
    signals: G.signals.filter((x) => x.s > R.s && x.s < R.s + 100).map((x) => [x.s - R.s, x.state]),
    cars: (A.traffic?.traffic.cars ?? []).filter((c) => !c.v).length, traffic: A.trafficAuto, focus: document.hasFocus(), seen: document.visibilityState,
    said: G.messages.map((m) => m.text) } };
}""" % STEP

# the switch ahead thrown to way `k`; then `n` steps
THROW = """([k, n]) => {
  const A = window.ride, R = A.ride, G = A.game, said = G.messages.length;
  const ok = R.throwNext(k, 400);
  A.step(%s, n);
  return { ok, left: R.left, following: R.following, off: G.off, penalties: { ...G.penalties }, said: G.messages.map((m) => m.text), pilot: !!A.pilot };
}""" % STEP

# driven by hand (keep) until `until` holds: 'off' (off the route past the switch) or 'on' (on the route again)
DRIVE = """async ([until, max]) => {
  """ + KEEP + """
  const A = window.ride, R = A.ride, G = A.game;
  A.paused = true;
  A.pilot = null;
  const done = { off: () => !!G.off, on: () => R.following }[until];
  let i = 0;
  for (; i < max && !done(); i++) { keep(A); A.step(%s); }
  const card = document.getElementById('tripCard');
  return { i, off: G.off, following: R.following, penalties: { ...G.penalties }, score: G.score, card: !card.hidden ? card.innerText : null,
    buttons: card.hidden ? [] : [...card.querySelectorAll('button')].map((b) => b.textContent), guide: G.guide ? G.guide.name : null,
    missed: G.log.filter((x) => x.missed).length, said: G.messages.map((m) => m.text) };
}""" % STEP

# A run of three trips or more passes its first trip's track again later: each switch faced on the first trip thrown against
# the route from 125-390 m before it leaves the ride off the route where it is, and thrown back puts it on it there, never
# on a later trip (#1623). [the switch's metres along the record, how far before it, how far on the ride was put]
LATER = """async () => {
  const { runRoute, forward } = await import('/src/cityRun.js');
  const { readRuns } = await import('/src/runCards.js');
  const { Ways } = await import('/src/cityRuns.js');
  const { FreeRide } = await import('/src/freeRide.js');
  const j = async (n) => (await fetch('/data/' + n + '.json')).json();
  const [routes, speeds, depots, truth] = await Promise.all(['city.routes', 'city.speeds', 'city.depots', 'truth'].map(j));
  const g = window.ride.ride.graph, ways = forward(Ways, g, speeds.dir), length = window.ride.tram.length;
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const byShape = new Map(routes.routes.map((r) => [r.shape, r]));
  let run = null;
  for (const r of day.runs) { for (const v of r.vehicles) { if (v.trips.length < 3) continue; const a = runRoute(day, byShape, ways, v.trips[0]); if (!a.error && a.trips.length >= 3) { run = a; break; } } if (run) break; }
  if (!run) return null;
  window.ride.paused = true;
  const out = { trips: run.trips.length, tried: 0, later: [], back: [] };
  let at = 0;
  for (const [i, [e, d, a, b]] of run.rec.edges.entries()) {
    at += Math.abs(b - a);
    const sw = i + 1 < run.rec.edges.length ? g.switchAt(2 * e + (d > 0 ? 1 : 0)) : null;
    if (!sw || at < 450 || at > run.trips[0].s1) continue;
    for (const dist of [125, 200, 300, 390]) {
      const was = sw.set, R = new FreeRide(g, [], 1, { at: at - dist }, length, null, run.rec), n = R.nextSwitch(400);
      const k = n && n.sw === sw && n.legs.length === 2 ? 1 - n.set : -1, s0 = R.line.s0;
      if (k >= 0 && R.throwNext(k, 400, true) && R.left?.why === 'thrown') {
        out.tried++;
        R.rejoin();
        if (R.following || R.line.s0 !== s0) out.later.push([Math.round(at), dist, Math.round(s0 - R.line.s0)]);
        else { R.throwNext(1 - k, 400, true); R.rejoin(); if (!R.following || Math.abs(R.line.s0 - s0) > 0.01) out.back.push([Math.round(at), dist]); }
      }
      R.place.unlock();
      if (sw.set !== was) sw.request(was, null);
    }
  }
  return out;
}"""

# on the autopilot until a stop more is in the log
SERVE = """async (max) => {
  const A = window.ride, G = A.game, n = G.log.length;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  let i = 0;
  for (; i < max && G.log.length === n && G.onRun; i++) A.step(%s);
  return { i, last: G.log.slice(-1)[0], onRun: G.onRun, penalties: { ...G.penalties } };
}""" % STEP


# The issue's 10 km is a reporting threshold. Use the player's actual routing rules and search limit.
# Count each covered shape, facing switch traversal and alternative leg once, independent of trip frequency.
RETURNS = """async () => {
  const { PlayerWays } = await import('/src/ridePlan.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const graph = window.ride.ride.graph;
  const [service, speeds, placement] = await Promise.all(['routes', 'speeds', 'placement']
    .map(async name => (await fetch('/data/city.' + name + '.json')).json()));
  if ([service, speeds, placement].some(d => d.graph !== graph.build)) throw new Error('Mixed graph builds');
  const ways = new PlayerWays(graph, speeds.dir), cache = new Map();
  const numbers = new Map(placement.switches.map(sw => [sw.trunk, sw.number]));
  const lines = {}, exceptions = [], excluded = [];
  for (const r of service.routes) {
    if (r.status !== 'covered') continue;
    const route = new GraphRoute(graph, r.edges);
    const count = lines[r.route] ??= { routes: 0, excluded: 0, legs: 0, within: 0, longer: 0, blocked: 0, noStop: 0 };
    count.routes++;
    // Each edge endpoint rounds to cm, stops to dm. Clamp only the terminus within that rounding budget.
    const stops = r.stops.map(([id, s]) => {
      if (s > route.length && (id !== r.stops.at(-1)[0] || s - route.length > 0.01 * r.edges.length + 0.05))
        throw new Error('Stop past end of ' + r.shape);
      return { id, s, goal: route.placeAt(Math.min(s, route.length)) };
    });
    for (const p of route.pieces) {
      const sw = p.facing;
      if (!sw) continue;
      const later = stops.filter(st => st.s > p.s1 + 1).slice(0, 12); // offerWays, src/cityDrive.js
      for (const leg of sw.legs) {
        if (leg === p.leg) continue;
        const edge = leg >> 1, dir = leg & 1 ? -1 : 1;
        const turn = { line: r.route, shape: r.shape, trunk: sw.trunk, number: numbers.get(sw.trunk) ?? null,
          leg, planned: p.leg, node: sw.node, x: graph.nodeX[sw.node], y: graph.nodeY[sw.node] };
        // PlayerWays assumes the tram is already on its starting edge. Check that entry separately.
        if (speeds.dir[edge] && speeds.dir[edge] !== dir) {
          count.excluded++;
          excluded.push(turn);
          continue;
        }
        count.legs++;
        if (!later.length) { count.noStop++; continue; }
        const here = { edge, dir, off: dir > 0 ? 0 : graph.length[edge] };
        let best = Infinity, stop = null;
        const reasons = new Set();
        for (const { id, goal } of later) {
          const key = [leg, goal.edge, goal.dir, goal.off].join('/');
          if (!cache.has(key)) {
            const w = ways.to(here, [goal]);
            cache.set(key, w.why ?? w.length);
          }
          const result = cache.get(key);
          if (typeof result === 'string') reasons.add(result);
          else if (result < best) { best = result; stop = id; }
          if (best <= 10000) break;
        }
        if (best <= 10000) { count.within++; continue; }
        const longer = Number.isFinite(best);
        if (longer) count.longer++; else count.blocked++;
        exceptions.push({ ...turn, yard: window.ride.ride.yard?.has(edge), next: later[0].id,
          metres: longer ? best : null, stop, reasons: [...reasons].sort() });
      }
    }
  }
  return { graph: graph.build, lines, exceptions, excluded };
}"""


def check_returns(audit, check):
    # Independent denominator from the raw city passes. Each directed approach has one planned exit.
    data = Path(serve.ROOT) / "data"
    passes = json.loads((data / "city.graph.json").read_bytes())["passes"]
    exits = Counter(zip(passes[::2], passes[1::2]))
    service = (data / "city.routes.json").read_bytes()
    speeds = (data / "city.speeds.json").read_bytes()
    routes = json.loads(service)["routes"]
    expected = Counter()
    for r in routes:
        if r["status"] == "covered":
            expected[r["route"]] += sum(max(0, exits[e, d > 0] - 1) for e, d, _, _ in r["edges"][:-1])
    fields = ("routes", "excluded", "legs", "within", "longer", "blocked", "noStop")
    totals = {key: sum(line[key] for line in audit["lines"].values()) for key in fields}
    print("wrong turns", totals)
    rows = audit["exceptions"]
    check(dict(expected) == {k: v["legs"] + v["excluded"] for k, v in audit["lines"].items()}, "all alternatives counted on each line")
    directions = json.loads(speeds)["dir"]

    def against(r):
        return directions[r["leg"] // 2] * (1 if r["leg"] % 2 == 0 else -1) < 0

    check(len(audit["excluded"]) == totals["excluded"] and all(map(against, audit["excluded"])) and not any(map(against, rows)),
          "exits against the running direction separated from failed returns")
    check(totals["legs"] == sum(totals[k] for k in ("within", "longer", "blocked", "noStop")) and totals["within"] > 0,
          "every wrong leg accounted for")
    check(len(rows) == totals["longer"] + totals["blocked"] and all(
        r["leg"] != r["planned"] and (r["reasons"] if r["metres"] is None else r["stop"] and r["metres"] > 10000) for r in rows),
        "each exceptional turn has a longer route or an explanation")
    # The original measurement (#1261) used one passage per shape, not one per scheduled trip.
    if (audit["graph"] == "dc3f5662" and hashlib.sha256(service).hexdigest().startswith("8c982b9ec499")
            and hashlib.sha256(speeds).hexdigest().startswith("fc52ca04682e")):
        check((totals["legs"], totals["within"]) == (9050, 8772), f"return coverage on the issue's graph: {totals}")
    if "--audit" in sys.argv:
        # Some timetable platforms (Hlubočepy U147Z2P) have no corresponding city stop record.
        with zipfile.ZipFile(data / "tram.gtfs.zip") as feed, feed.open("stops.txt") as f:
            names = {r["stop_id"]: r["stop_name"] for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))}
        for row in rows:
            row["name"] = names.get(row["next"], row["next"])
        with replacing(sys.argv[sys.argv.index("--audit") + 1], "w", encoding="utf-8") as f:
            json.dump(dict(audit, totals=totals), f, ensure_ascii=False, indent=2)


# Use actual run records and the page's recovery buttons. Move the test tram to the switches by
# route position so this tests the decisions independently of the day's traffic and driving time.
RECOVERY = """async () => {
  const { readRuns } = await import('/src/runCards.js');
  const { runRoute, forward } = await import('/src/cityRun.js');
  const { Ways } = await import('/src/cityRuns.js');
  const j = async (n) => (await fetch('/data/' + n + '.json')).json();
  const [routes, speeds, depots, truth] = await Promise.all(['city.routes','city.speeds','city.depots','truth'].map(j));
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops },
    null, { calls: true, ids: true });
  const byShape = new Map(routes.routes.map(r => [r.shape, r])), ways = forward(Ways, window.ride.ride.graph, speeds.dir);
  const cases = [];
  for (const [trunk, leg] of [[4271,4758], [479,484], [2077,2138]]) {
    const t = day.trips.find(t => {
      const r = byShape.get(t[7]);
      if (r?.status !== 'covered' || !r.edges.some(([e,d],i) => 2*e+(d>0) === trunk &&
          r.edges[i+1] && 2*r.edges[i+1][0]+(r.edges[i+1][1]<0) !== leg)) return false;
      if (leg !== 4758) return true;
      const run = runRoute(day, byShape, ways, t[0], 2);
      return r.stops.at(-1)[0] === 'U453Z4P' && run.trips?.length === 2 &&
        run.rec.stops[r.stops.length][0] === 'U453Z3P';
    });
    if (!t) throw new Error('No trip through ' + trunk);
    cases.push({ trunk, leg, trip: t[0], date: day.date });
  }
  return cases;
}"""

RECOVER = """async ({ trunk, leg }) => {
  const A = window.ride, R = A.ride, G = A.game, T = A.tram, L = R.line;
  A.paused = true; A.pilot = null;
  const p = R.route.pieces.find(p => p.facing?.trunk === trunk && p.leg !== leg);
  if (!p) throw new Error('Missing fork ' + trunk);
  const n = L.stops.find(s => s.s > p.s1 + 1).n;
  for (const [i, st] of G.runStops) if (i < n) st.done = true;
  G.doorState = 'closed'; T.s = p.s1 - 4; T.v = 0;
  const sw = R.nextSwitch(10);
  if (!sw || !R.throwNext(sw.legs.indexOf(leg), 10, true)) throw new Error('Could not set ' + trunk);
  const step = () => { T.v = T.vw = 0; T.eq.setLever(-5); A.step(0.05); };
  for (let i=0; i<15; i++) step();
  R.place.advance(5);
  step();
  const buttons = [...document.querySelectorAll('#tripCard button')], labels = buttons.map(b => b.textContent);
  const click = (part) => {
    const b = buttons.find(b => b.textContent.includes(part));
    if (!b) throw new Error('Missing ' + part + ' in ' + JSON.stringify(labels) + ' at ' + R.place.edge);
    b.click();
  };
  if (leg === 4758) {
    click('−30');
    const before = G.penalties.offRoute, arrival = G.runStops.get(n), departure = G.runStops.get(n+1);
    const consistent = Math.abs(T.s - p.s1 - 1) < 0.1 && G.onRun && R.place.edge === leg >> 1;
    T.s = arrival.target;
    step();
    G.doorState = 'open'; step(); step();
    const saved = JSON.parse(JSON.stringify(window.cityPage.ride.record()));
    const restored = await window.cityPage.begin(saved.url, { resume: { ...saved, same: true } });
    const B = restored.api, H = B.game, next = H.runStops.get(n+1);
    B.paused = true; H.doorState = 'closed'; B.step(0.05, 2);
    B.tram.s = next.target; B.step(0.05);
    H.doorState = 'open'; B.step(0.05, 2);
    return { labels, consistent, before, arrival: arrival.id, departure: departure.id, served: arrival.served,
      charge: G.penalties.platform, full: G.penalties.offRoute || 0, record: saved.changes,
      resumed: next.served && next.id === departure.id && H.penalties.platform === 30 && H.onRun };
  }
  if (leg === 484) {
    click('Back clear');
    T.eq.direction = -1;
    for (let i=0; i<10; i++) { R.place.advance(-0.3); step(); }
    step();
    T.eq.direction = 1;
    for (let i=0; i<15; i++) step();
    R.place.advance(4); step();
    return { labels, on: G.onRun, charge: G.penalties.offRoute, booked: R.place.edge === p.leg >> 1 };
  }
  click('Turn on');
  const end = R.end;
  if (!Number.isFinite(end)) throw new Error('No first stub');
  R.place.advance(end - R.s - 2);
  const here = R.at(R.s);
  const [points] = R.shunt.triangle.legs[0];
  const held = {};
  points.lock = held; step();
  if (R.shunt.backing || points.lock !== held) throw new Error('Ignored another tram holding the points');
  points.lock = null;
  for (let i=0; i<40; i++) step();
  const same = Math.hypot(...R.at(R.s).slice(0,2).map((x,i) => x-here[i])) < 0.01;
  if (!R.shunt?.backing) throw new Error('Not backing ' + JSON.stringify(R.shunt?.phase));
  T.eq.direction = -1;
  for (let i=0; i<1200 && R.shunt?.phase === 'back'; i++) { R.place.advance(-0.14); step(); }
  for (let i=0; i<40; i++) step();
  T.eq.direction = 1;
  const out = R.route.pieces[1]?.entry;
  R.place.advance(R.route.pieces[0].s1 - R.s + 2); step();
  return { labels, same, out, exited: !R.shunt && R.place.edge === out >> 1, charge: G.penalties.offRoute };
}"""


def recoveries(page, base, check):
    for case in page.evaluate(RECOVERY):
        page.goto(f"{base}/index.html?line=city&trams=0&traffic=off&trip={case['trip']}&day={case['date']}")
        page.wait_for_function("() => window.ride?.game.onRun")
        r = page.evaluate(RECOVER, case)
        detail = f"{case['leg']} {r}"
        if case["leg"] == 4758:
            check(r["consistent"] and r["before"] == 150 and r["served"] and r["charge"] == 30 and r["full"] == 0, detail)
            check(r["arrival"] == "U453Z2P" and r["departure"] == "U453Z1P" and len(r["record"]) == 1, "arrival and next departure")
            check("−30" in r["labels"][0] and any(x.startswith("Long detour") for x in r["labels"][1:]), "long detour secondary")
            check(r["resumed"], "served the next departure after Continue, one charge")
        elif case["leg"] == 484:
            check(r["on"] and r["booked"] and r["charge"] == 150, detail)
        else:
            check(r["same"] and r["out"] == 2184 and r["exited"] and r["charge"] == 150, detail)


def find(page):
    f = page.evaluate(FIND, 0)
    print(json.dumps(f, ensure_ascii=True))
    assert "none" not in f, "no facing switch with a way back on the run: see the ride's state above"
    return f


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
        ctx.add_init_script(FOCUS)
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        check_returns(page.evaluate(RETURNS), check)
        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"
        later = page.evaluate(LATER)
        check(later and later["tried"] > 20 and not later["later"] and not later["back"],
              f"a switch thrown far ahead on a run of several trips: not put on a later trip: {later}")
        # (seeded and at one traffic level: the run is loaded twice, and the second drive is to be the first's)
        run_url = f"{base}/index.html?line=city&trams=0&traffic=medium&seed=1&trip={pick['first']}&day={pick['date']}"

        page.goto(run_url)
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        f = find(page)

        # thrown against: said, the route left, nothing off yet; thrown back: on the route again
        a = page.evaluate(THROW, [f["k"], 4])
        check(a["ok"] and a["left"] and a["left"]["why"] == "thrown" and not a["off"] and "offRoute" not in a["penalties"]
              and any("lies against" in m for m in a["said"]), f"thrown against: said, the route left, no points off: {a['left']}, {a['said'][-2:]}")
        b = page.evaluate(THROW, [f["at"], 4])
        check(b["ok"] and b["following"] and not b["off"] and "offRoute" not in b["penalties"], f"thrown back before it: on the route again: {b['following']}")

        # thrown against and passed: off the route, 150 points, the card with the ways back
        page.evaluate(THROW, [f["k"], 1])
        c = page.evaluate(DRIVE, ["off", 20000])
        print(json.dumps({k: v for k, v in c.items() if k != "said"}, ensure_ascii=True))
        check(c["off"] and round(c["penalties"].get("offRoute", 0)) == 150, f"passed: off the route, {c['penalties'].get('offRoute')} points")
        check(c["card"] and "Off the route" in c["card"] and "null" not in c["card"] and any(x.startswith(f"To {f['stop']}") for x in c["buttons"])
              and any(x.startswith("Back to ") for x in c["buttons"]) and "Start the run again" in c["buttons"] and "End the run here" in c["buttons"],
              f"the ways back offered: {c['buttons']}")

        # To the next stop: guided, on the route again, nothing missed; then its next stop served
        page.click(f"#tripCard button:has-text('To {f['stop']}')")
        d = page.evaluate(DRIVE, ["on", 40000])
        print(json.dumps({k: v for k, v in d.items() if k != "said"}, ensure_ascii=True))
        check(d["following"] and not d["off"] and not d["card"] and not d["guide"] and d["missed"] == 0 and any("Back on the run" in m for m in d["said"]),
              f"guided to {f['stop']}: on the route again after {d['i'] * STEP:.0f} s, the card and guide gone, {d['missed']} missed")
        e = page.evaluate(SERVE, 40000)
        check(e["onRun"] and e["last"] and e["last"]["name"] == f["stop"] and not e["last"].get("missed"), f"on the autopilot: {f['stop']} served: {e['last']}")

        # back a stop: the run begun anew, the same switch passed, Back to the stop served before it
        page.goto(run_url)
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        g = find(page)
        check(abs(g["s"] - f["s"]) < 5, f"the same switch again: {g['s']:.1f} ({f['s']:.1f})")
        page.evaluate(THROW, [g["k"], 1])
        h = page.evaluate(DRIVE, ["off", 20000])
        snap = page.evaluate("() => window.ride.game.score + 150")  # (the score before the penalty, at least what back gives back)
        id0 = page.evaluate("() => window.cityPage.ride.id")
        page.click("#tripCard button:has-text('Back to ')")
        page.wait_for_function(f"() => window.cityPage.ride && window.cityPage.ride.id !== {json.dumps(id0)} && window.ride && window.ride.game.onRun")
        i = page.evaluate("""() => { const G = window.ride.game, st = G.stops[G.nextStop];
          return { score: G.score, pen: { ...G.penalties }, at: st && st.served, doors: G.doorState, onRun: G.onRun }; }""")
        check(i["onRun"] and round(i["pen"].get("offRoute", 0)) == 150 and i["at"] and i["doors"] == "open" and i["score"] <= snap - 150 + 1e-6,
              f"back a stop: at its stop served, doors {i['doors']}, the penalty kept, {i['score']:.0f} points (before the switch {h['score'] + 150:.0f})")

        # the driving rules on a run: the doors opened at 3 m/s, rolling back
        j = page.evaluate("""() => { const A = window.ride, G = A.game, T = A.tram, out = {};
          A.paused = true; A.pilot = null;
          if (G.doorState !== 'closed') G.toggleDoors();
          for (let i = 0; i < 200 && G.doorState !== 'closed'; i++) A.step(0.05);
          T.eq.setLever(5); for (let i = 0; i < 400 && T.v < 3; i++) A.step(0.05);
          G.doorState = 'open'; A.step(0.05, 2); out.doors = G.penalties.doors || 0;
          G.doorState = 'closed'; T.eq.setLever(-5); A.step(0.05, 200);
          T.v = -0.6; A.step(0.05); out.rollback = G.penalties.rollback || 0;
          return out; }""")
        check(round(j["doors"]) == 100 and round(j["rollback"]) == 30, f"the driving rules on a run: doors {j['doors']}, rolling back {j['rollback']}")
        recoveries(page, base, check)
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1500, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("a run off its route:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
