# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's turns by its vehicle's plan on the city's page (#1247 point 4, #1285 point 4; src/cityRun.js runRoute `plan`,
src/rideGame.js restHold, src/autopilot.js): python -P -E tools/test_run_turns.py [--root CHECKOUT] (its own server on
a free port; needs data/ with the city's tiles, data/city.routes.json, data/city.rests.json and data/tram.gtfs.zip).

Every vehicle of the pinned feed's first day is chained from its first trip with its plan (src/cityRuns.js Fleet, the
timetable's trams planned with it): each turn the plan makes onto a terminus's resting track is the run's, the same track,
but where the plan takes a spare track's platform (its trip's passengers off or on there: the run keeps its trips'
stops) or reverses; the day planned for the player's own vehicle gives that one no spare track. No vehicle drives round to a trip that begins where its last one ended, the two routes' places a few
cm apart (#1017: line 5's trams going on as line 6 at Nádraží Holešovice, 4.3 km round each time), and none goes into its
depot over a track another rests on where the terminus has one free. Then line 1's run 1/5 is driven by the autopilot from its third trip through Výstaviště's loop into
its fourth: it stands on the plan's track until the plan moves it on, leaves the fourth trip's first stop within LATE s
of its departure, and touches no tram. Before, it took the shortest way forward round the loop and stood behind 25/3
resting on line 25's track (20 of 20 drives), and the autopilot drove on to the first stop at once."""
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
from test_free_ride import AT  # noqa: E402
from test_run_end import Quiet  # noqa: E402

NEEDS = ["tiles.json", "city.routes.json", "city.rests.json", "tram.gtfs.zip"]
TRIP = "1_14506_260629"   # line 1's run 1/5, its third trip, into Výstaviště
HELD = 20                 # min a pull-in stands behind a resting tram at most
LATE = 30                 # s past its departure at the next trip's first stop

# every vehicle chained with its plan: its rests the run takes, and the ones it does not with the plan's reason
TURNS = """async () => {
  const { runRoute, forward } = await import('/src/cityRun.js');
  const { Ways, Fleet } = await import('/src/cityRuns.js');
  const F = window.ride.trams.fleet, g = window.ride.ride.graph;
  const endOf = (r) => { const e = r.edges[r.edges.length - 1]; return { edge: e[0], dir: e[1], off: e[3] }; };
  const speeds = await (await fetch('/data/city.speeds.json')).json(), ways = forward(Ways, g, speeds.dir);
  const out = { vehicles: 0, rests: 0, taken: 0, spare: 0, other: [], here: 0, round: [], ins: 0, was: 0, blocked: [], around: 0 };
  // (the resting trams' places by the time: where each stands between its legs, till it moves on to the first stop)
  const stands = [];
  for (const v of F.vehicles) for (const m of F.plan(v) || []) if (m.kind === 'rest') for (let k = 0; k + 1 < m.legs.length; k++) {
    const q = m.segs[0].placeAt(m.legs[k].s1);
    if (q) stands.push({ v, from: m.legs[k].t1, to: m.legs[k + 1].t0, e: q.edge, d: q.dir, off: q.off });
  }
  for (const v of F.vehicles) {
    const p = F.plan(v);
    if (!p) continue;
    const who = `${v.line}/${v.run}`, recs = v.trips.map((t) => F.shapes.get(t.shape));
    for (let k = 1; k < recs.length; k++) {
      const a = recs[k - 1].edges[recs[k - 1].edges.length - 1], b = recs[k].edges[0];
      if (a[0] !== b[0] || a[1] !== b[1] || Math.abs(a[3] - b[2]) > 1) continue;
      out.here++;
      const i = p.findIndex((m) => m.kind === 'trip' && m.trip === v.trips[k - 1]), j = p.findIndex((m) => m.kind === 'trip' && m.trip === v.trips[k]);
      const far = p.slice(i + 1, j).reduce((x, m) => x + m.segs[0].length, 0);
      if (far > 1 && out.round.push([who, Math.round(far)]) > 20) out.round.length = 20;
    }
    const inn = p.find((m) => m.kind === 'in');
    if (!inn) continue;
    out.ins++;
    const last = recs[recs.length - 1], own = endOf(last), short = F.ways.find(own, { yard: v.depotIn })[0];
    const held = stands.filter((s) => s.v !== v && s.from <= inn.t0 && s.to > inn.t0 + 120 && s.e !== own.edge);
    const R = inn.segs[0], pieces = (ps) => { let x = 0; return ps.filter((q) => { x += Math.abs(q[1] - q[0]); return x - Math.abs(q[1] - q[0]) < 500; }); };
    const by = (ps) => held.filter((s) => ps.some((q) => q[2] === s.e && q[3] === s.d && Math.min(q[0], q[1]) - 1 < s.off && s.off < Math.max(q[0], q[1]) + 1));
    const way = pieces(R.pieces.map((q) => [q.from, q.to, q.edge, q.dir])), plain = pieces(short.map((q) => [q[2], q[3], q[0], q[1]]));
    if (by(plain).length) out.was++;
    if (Math.abs(short.reduce((x, q) => x + Math.abs(q[3] - q[2]), 0) - R.length) > 1) out.around++;
    const b = by(way)[0];
    if (b) out.blocked.push([who, `${b.v.line}/${b.v.run}`, Math.round((b.to - inn.t0) / 60)]);
  }
  const spares = new Set();
  for (const v of F.vehicles) {
    const p = F.plan(v);
    if (!p) continue;
    out.vehicles++;
    const x = runRoute(F.day, F.shapes, ways, v.trips[0].id, Infinity, p);
    if (x.error) continue;
    for (const t of x.rec.turns) {
      const i = p.findIndex((m) => m.kind === 'trip' && m.trip.id === x.trips[t.after].id);
      const j = p.findIndex((m, k) => k > i && m.kind === 'trip'), rest = p.slice(i + 1, j).find((m) => m.kind === 'rest');
      if (!rest) continue;
      out.rests++;
      if (t.how === 'plan' && t.track === rest.track && t.place === rest.place) out.taken++;
      else if (rest.spare) { out.spare++; spares.add(v); }
      else if (out.other.length < 5) out.other.push({ v: `${v.line}/${v.run}`, place: rest.place, track: rest.track, moves: p.slice(i + 1, j).map((m) => m.kind + m.segs.length) });
      else out.other.push(null);
    }
  }
  // (the player's vehicle takes no spare track: a day planned for each of three that had one, all its rests its run's)
  const truth = await (await fetch('/data/truth.json')).json();
  out.ours = [...spares].slice(0, 6).map((v) => {
    const G = new Fleet(F.ways, [...F.shapes.values()], F.day, { rests: F.rests, single: truth.singleCars, limits: F.limits, ours: v.trips[0].id });
    const o = G.vehicles.find((x) => x.trips[0].id === v.trips[0].id), p = G.plan(o), x = runRoute(G.day, G.shapes, ways, v.trips[0].id, Infinity, p);
    return { v: `${v.line}/${v.run}`, held: Math.round(o.held), spare: p.filter((m) => m.spare).length, rests: p.filter((m) => m.kind === 'rest').length, plan: x.rec.turns.filter((t) => t.how === 'plan' && t.rest).length,
      others: G.vehicles.filter((u) => u !== o && G.plan(u)?.some((m) => m.spare)).length };
  });
  return out;
}"""

# the run driven by the autopilot until 400 m into its second trip: its stands of 5 s and more, the second trip's
# first stop left, collisions
DRIVE = """async ([dt, n, acc]) => {
  const A = window.ride, G = A.game, R = A.ride, T = G.trams, L = R.line;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  const goal = L.s0 + L.rec.trips[1].s0 + 400, k1 = L.rec.stops.findIndex((y) => y[4] === 1);
  acc.c0 ??= G.collisions || 0; acc.stands ??= []; acc.steps ??= 0;
  let cur = acc.cur ?? null;
  for (let i = 0; i < n && R.s < goal && !G.finished; i++) {
    A.step(dt);
    acc.steps++;
    if (G.tram.v < 0.05 && G.doorState === 'closed') {
      if (!cur) { const h = G.restHold(); cur = { from: +G.clock.toFixed(1), at: +R.s.toFixed(1), why: A.pilot.stopWhy, hold: h && { s: +h.s.toFixed(1), until: h.until } }; }
      cur.to = +G.clock.toFixed(1);
    } else if (cur) { if (cur.to - cur.from >= 5) acc.stands.push(cur); cur = null; }
    const st = G.stops.find((x) => x.n === k1);
    if (st && st.departClock != null && acc.left == null) acc.left = { name: st.name, late: +(st.departClock - st.sched).toFixed(1) };
  }
  acc.cur = cur;
  acc.collisions = (G.collisions || 0) - acc.c0;
  acc.done = !(R.s < goal && !G.finished) || acc.steps > 200000;
  const t = L.rec.turns[0];
  acc.turn = t && { how: t.how, place: t.place, track: t.track, until: t.rest ? t.rest.legs[t.rest.legs.length - 1].t0 : null };
  return acc;
}"""


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        # (the timetable's own day: an ordinary ride goes by today's date, and in the Christmas season the greasing
        # car would be among the timetable's trams, #1554)
        page.clock.set_fixed_time("2026-10-21T10:00:00Z")
        page.goto(f"{base}/index.html?line=city&radio=0&at={AT[0]},{AT[1]}")
        page.wait_for_function("() => window.ride && window.ride.trams")
        r = page.evaluate(TURNS)
        print(json.dumps(r, ensure_ascii=True))
        check(r["vehicles"] > 500 and r["rests"] > 5000, f"the day's vehicles planned {r['vehicles']}, their rests on a terminus's track {r['rests']}")
        check(not r["other"], f"each rest the run's, on the plan's track: {r['taken']} taken, {r['spare']} at a spare's platform (the forward way), others {len(r['other'])} {r['other'][:5]}")
        check(len(r["ours"]) > 0 and all(o["spare"] == 0 and o["held"] <= 60 and o["plan"] == o["rests"] and o["others"] > 0 for o in r["ours"]),
              f"a vehicle that had a spare track, driven by the player, has none and is not held behind another for want of it, each rest its run's: {r['ours']} (#1017)")
        check(r["here"] > 0 and not r["round"], f"turns whose next trip begins where the last one ended: {r['here']}, none drives round to it: {r['round'][:6]} (#1017)")
        check(r["around"] > 0 and len(r["blocked"]) < 0.5 * r["was"] and all(m <= HELD for _, _, m in r["blocked"]),
              f"{r['ins']} pull-ins, by the shortest way {r['was']} up behind a tram resting on; {r['around']} go round it, {len(r['blocked'])} where every track of the"
              f" terminus is taken, behind the one that leaves first: {r['blocked']} (tram, behind, min; {HELD} at most)")
        date = page.evaluate("() => window.ride.trams.fleet.day.date")
        page.goto(f"{base}/index.html?line=city&radio=0&trip={TRIP}&day={date}")
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.ride.line")
        acc = {}
        while True:
            acc = page.evaluate(DRIVE, [0.05, 4000, acc])
            if acc["done"]:
                break
        print(json.dumps({k: acc.get(k) for k in ("turn", "stands", "left", "collisions")}, ensure_ascii=True))
        turn = acc["turn"] or {}
        check(turn.get("how") == "plan" and turn.get("until") is not None, f"trip 3's turn by its vehicle's plan onto its track: {turn}")
        held = [s for s in acc["stands"] if s["why"] == "rest"]
        check(bool(held) and all(s["hold"] and abs(s["to"] - s["hold"]["until"]) < 2 for s in held),
              f"it stood on the track until the plan moved it on: {[(s['at'], s['from'], s['to']) for s in held]}")
        left = acc.get("left")
        check(left is not None and left["late"] <= LATE, f"the next trip's first stop left within {LATE} s of its departure: {left}")
        check(acc["collisions"] == 0, f"collisions {acc['collisions']}")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=serve.ROOT, help="the checkout to serve (default this one; another: the base's numbers)")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(args.root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1500, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("a run's turns by its vehicle's plan:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
