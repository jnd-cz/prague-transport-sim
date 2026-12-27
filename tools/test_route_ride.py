# SPDX-License-Identifier: AGPL-3.0-or-later
"""The free ride on a timetable's route (?line=city&route=…, src/cityDrive.js, src/freeRide.js; #1017's first use):
python -P -E tools/test_route_ride.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and data/city.routes.json). The page opens
on line 22's route at its first stop; driven 3 km by the tram's own steps it takes the route's leg at every switch it
faces, asked for ahead (route requests), and meets the route's stops in their order; a switch thrown against it and the
ride goes on free, by the thrown leg. Then every route of data/city.routes.json is ridden in the page to its end, without
drawing: every faced switch passed in the route's leg, the route's stops found along it in order, and free past its end."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

LINE, DIRECTION = "22", 0
DRIVEN = 3000  # m driven on the tram's own steps


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


DRIVE = """async (driven) => {
  const A = window.ride, R = A.ride, T = A.tram, L = R.line;
  A.paused = true; // (the test steps the simulation itself)
  // (driven as a driver drives, #1257: on the drive lever up to the limit under the tram and the lower one ahead, braking
  // for it in time, so never over a curve's or a switch's derailment margin; `top` km/h at most)
  const keep = (top = 99) => {
    const G = A.game, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
    const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
  };
  const out = { opened: A.opened, following: R.following, s: R.s, length: T.length, s0: L && L.s0, first: L && L.stops[0], made: R.made };
  if (!L) return out;
  // the line's pieces on the ride's route are the timetable's
  const P = R.route.pieces, off = L.last - (L.rec.edges.length - 1);
  out.same = L.rec.edges.every((e, i) => P[off + i].edge === e[0] && P[off + i].dir === e[1]);
  // the switches the route faces that lie against it before the tram asks for them
  const against = P.map((p, i) => i >= R.place.i && i <= L.last && p.facing && p.facing.set !== p.leg);
  // the route's next stops as the tram meets them
  const seen = [], stopsAt = () => R.lineStops(A.lists, R.s), planned = stopsAt().map((st) => st.id);
  out.placed = R.lineStops(A.lists, -1e9).filter((st) => st.placed).length;
  out.stops = L.stops.length;
  // (on until it has passed `driven` m and three switches faced, 12 km at most)
  const s0 = R.s;
  for (let i = 0; i < 40000 && (R.s < s0 + driven || R.place.log.passed < 3) && R.s < s0 + 12000 && R.following; i++) {
    keep(40);
    A.step(0.05);
    const st = stopsAt()[0];
    if (st && seen[seen.length - 1] !== st.id) seen.push(st.id);
  }
  out.seen = seen;
  out.planned = planned.slice(0, seen.length);
  out.against = against.filter((x, i) => x && R.route.pieces[i].s1 < R.s).length;
  out.drove = { s: R.s - out.s, following: R.following, left: R.left, log: { ...R.place.log }, v: T.v };
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  out.panel = document.getElementById('rideBox').textContent;
  // a switch thrown against the route: the ride leaves it and takes the thrown leg
  const n = R.nextSwitch(2000);
  if (n && n.piece <= L.last) {
    // (a way out of the switch's corner, src/freeRide.js: its first switch to another leg than the route's)
    const k = n.paths.findIndex((q) => q.steps[0][1] !== R.route.pieces[n.piece].leg), want = n.paths[k].steps[0][1], wrong0 = R.place.log.wrong;
    out.thrown = { ok: R.throwNext(k, 2000), left: R.left && R.left.why, following: R.following };
    for (let i = 0; i < 40000 && !(R.place.i > n.piece && R.s > n.s + 25); i++) { keep(29); A.step(0.05); }
    out.thrown.took = R.route.pieces[n.piece + 1].entry === want && n.sw.set === want;
    out.thrown.wrong = R.place.log.wrong - wrong0;
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    out.thrown.panel = document.getElementById('rideBox').textContent;
  }
  return out;
}"""

# every route of the file ridden to its end in the page, 5 m a step, without drawing
EVERY = """async () => {
  const { FreeRide } = await import('/src/freeRide.js');
  const { PlacementAlong, PASS_NEAR } = await import('/src/placementAlong.js');
  const g = window.ride.ride.graph;
  const routes = (await (await fetch('/data/city.routes.json')).json()).routes;
  const placement = await (await fetch('/data/city.placement.json')).json();
  const out = { routes: 0, km: 0, passed: 0, faults: [], unplaced: 0, stops: 0 };
  window.ride.ride.place._release(true); // (the page's tram holds no switch for these rides)
  window.ride.ride.place.unlock();
  for (const rec of routes) {
    if (rec.status !== 'covered') continue;
    let R;
    try { R = new FreeRide(g, [], 1, null, window.ride.tram.length, null, rec); } catch (e) { out.faults.push([rec.shape, 'made: ' + e.message]); continue; }
    out.routes++;
    const L = R.line;
    // the route's stops along the ride, in order
    const placed = new PlacementAlong(R.route).stops(placement.stops).map((x) => ({ ...x, target: x.sign ?? x.s }));
    const st = R.lineStops({ stops: placed }, -1e9);
    out.stops += st.length;
    out.unplaced += st.filter((x) => !x.placed).length;
    // A platform extending to metre zero (null start) or onto another pass admits unrelated walkers.
    for (const x of st) {
      if (x.p0 === undefined && x.p1 === undefined) continue;
      if (![x.p0, x.p1].every((v) => Number.isFinite(v) && Math.abs(v - x.target) <= PASS_NEAR))
        out.faults.push([rec.shape, { stop: x.id, target: x.target, start: x.p0, end: x.p1 }]);
    }
    for (let i = 1; i < st.length; i++) if (st[i].target < st[i - 1].target - 1) { out.faults.push([rec.shape, `stop ${st[i].id} before ${st[i - 1].id}`]); break; }
    const from = R.s;
    // (the switches faced up to the route's end, where it leaves it; on free 30 m past it)
    let wrong = null;
    for (let i = 0; i < 20000 && R.s < L.s1 + 30; i++) {
      g.tick?.(g.now + 0.5); // (5 m a step at 10 m/s: a switch moving to its leg lies still again by the next, #1254)
      R.place.advance(5);
      if (R.following && R.place.blocked !== null) break;
      R.tend();
      if (!R.following && wrong === null) wrong = R.place.log.wrong;
      if (!R.following && R.s < L.s1) break;
    }
    R.place._release(true);
    R.place.unlock();
    const P = R.route.pieces, off = L.last - (rec.edges.length - 1);
    const same = rec.edges.every((e, i) => P[off + i].edge === e[0] && P[off + i].dir === e[1]);
    out.km += (R.s - from) / 1000;
    out.passed += R.place.log.passed;
    if (wrong !== 0 || !same || !R.left || R.left.why !== 'end' || R.left.s < L.s1 || R.s < L.s1 + 29)
      out.faults.push([rec.shape, { wrong, same, left: R.left, s: R.s, s1: L.s1 }]);
  }
  out.km = Math.round(out.km);
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(600, exit=True)
    for f in ("tiles.json", "city.routes.json", "city.placement.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&route={LINE}&dir={DIRECTION}&trams=0", timeout=120000)  # (the ride alone)
            page.wait_for_function("() => window.ride", timeout=120000)
            r = page.evaluate(DRIVE, DRIVEN)
            every = page.evaluate(EVERY)
            browser.close()

        def check(ok, what):
            if not ok:
                fails.append(what)
        check(r["opened"]["route"] and r["following"], f"the page did not open on line {LINE}'s route: {r['opened']}")
        if r.get("same") is not None:
            check(r["same"], "the ride's route is not the timetable's pieces")
            check(abs(r["s"] - max(r["first"]["s"], r["length"])) < 0.01, f"the tram starts at {r['s']}, the route's first stop at {r['first']}")
            d = r["drove"]
            check(d["following"] and d["s"] >= DRIVEN - 1 and d["log"]["passed"] >= 3, f"{DRIVEN} m and three switches on the route: {d}")
            check(d["log"]["wrong"] == 0 and d["log"]["passed"] >= 1 and d["log"]["onRoute"] == d["log"]["passed"], f"the switches faced: {d['log']}")
            check(r["against"] >= 1, f"no switch of the {d['log']['passed']} passed lay against the route before the tram asked for it: the requests not proven")
            check(r["seen"] == r["planned"] and len(r["seen"]) >= 3, f"the stops met {r['seen']}, the route's {r['planned']}")
            check(r["placed"] >= r["stops"] - 1, f"{r['placed']} of the route's {r['stops']} stops found along the ride")
            check(f"line {LINE} →" in r["panel"] and "next stop" in r["panel"], f"the panel: {r['panel']!r}")
            t = r.get("thrown")
            check(t, "no switch of the route to throw within 2 km")
            if t:
                check(t["ok"] and t["left"] == "thrown" and not t["following"], f"a switch thrown against the route: {t}")
                check(t["took"] and t["wrong"] == 0, f"the thrown leg taken: {t}")
                check("off line" in t["panel"], f"the panel off the route: {t['panel']!r}")
        check(every["routes"] >= 500 and not every["faults"], f"{every['routes']} routes ridden, faults: {every['faults'][:5]} ({len(every['faults'])})")
        check(every["unplaced"] <= every["stops"] // 100, f"{every['unplaced']} of {every['stops']} route stops not found along the ride")
        check(not errors, f"page errors: {errors[:3]}")
        print(json.dumps({**r, "every": every}))
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f.encode("ascii", "backslashreplace").decode())
    print("a ride on a timetable's route:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
