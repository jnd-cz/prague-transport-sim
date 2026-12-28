# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's later trips over the track its first ones took, on the city's page (#1285): python -P -E tools/test_run_passes.py
[--root CHECKOUT] (its own server on a free port; needs data/ with the city's tiles, data/city.routes.json,
data/city.placement.json, data/city.junctions.json and data/tram.gtfs.zip).

A run's trips are one route (src/cityRun.js runRoute), over the same track in the same direction every other trip.
Every place read on it took its first pass (src/placementAlong.js, src/cityTrams.js _along): on trip 3 a tram on our
track lay at trip 1's pass, behind us, and the signals, the stops' platforms and the switches' contacts were trip 1's
alone. The user's chained autopilot drive of line 1's run 1/5 (2026-12-13) went through a tram and past a red head on
trip 3 and into a tram on trip 4.

Line 1's run 1/5 of the pinned feed's day, continued at trip 3's first stop (a kept ride, src/cityDrive.js `resume`):
trip 3 runs trip 1's way, and its stretch has as many signals bound, its stops their platforms and its facing switches
their contacts as trip 1's; then the autopilot drives trip 3 among the timetable's trams: no collision, no head passed
at stop, and every tram body on its way within 30 m (read on the ground) seen by the room ahead."""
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
from test_run_end import Quiet  # noqa: E402

NEEDS = ["tiles.json", "city.routes.json", "city.placement.json", "city.junctions.json", "tram.gtfs.zip"]
TRIP, DAY = "1_14504_260831", "2026-10-21"   # (line 1's run 1/5, the user's drive)

# trip k's stretch of the run's route [a, b], its first stop's place along the record and its departure
TRIPS = """() => {
  const L = window.ride.ride.line;
  return L.rec.trips.map((t, k) => {
    const n = L.rec.stops.findIndex((x) => x[4] === k), first = L.rec.stops[n];
    return { k, n, line: t.line, a: L.s0 + t.s0, b: L.s0 + t.s1, rel: first ? first[1] : t.s0, dep: first?.[3] ?? t.dep, head: t.head };
  });
}"""

# what the route has bound on a trip's stretch: the signals, the stops (with their platform's ends), the facing switches
# (with their contacts)
BOUND = """([a, b]) => {
  const A = window.ride, G = A.game, in_ = (s) => s >= a && s <= b;
  const lists = G.lists, stops = G.stops.filter((x) => in_(x.target));
  const first = stops[0];
  const span = first?.p0 != null && first.p1 != null ? [first.p0 - first.target, first.p1 - first.target] : null;
  return { span, signals: G.signals.filter((x) => in_(x.s)).length, keys: G.signals.filter((x) => in_(x.s)).map((x) => x.key).sort(),
    stops: stops.length, platforms: stops.filter((x) => x.p0 != null && x.p1 != null).length,
    switches: lists.switches.filter((w) => in_(w.s)).length, contacts: lists.switches.filter((w) => in_(w.s) && w.contact != null).length };
}"""

# the autopilot over the stretch to `goal`, `n` steps a call: collisions, heads passed at stop, the room to a tram
# ahead seen (`acc` carried between the calls)
DRIVE = """async ([goal, dt, n, acc]) => {
  const STUCK = 300;
  const A = window.ride, G = A.game, R = A.ride;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  let { seen, least, steps, since, unseen, missed } = acc, stuck = null;
  const t0 = performance.now(), T = G.trams, name = (u) => (u && u.line ? `${u.line}/${u.run}` : String(u));
  for (let i = 0; i < n && R.s < goal && G.onRun && !G.finished; i++) {
    A.step(dt);
    steps++;
    const g = G.tramAheadGap();
    if (g !== null && g < 200) { seen++; least = Math.min(least ?? Infinity, g); }
    // (the truth by the ground, not by the code read: a body within 1.5 m of our way in the next 30 m, which the room
    // ahead must not lie beyond)
    if (steps % 4 === 0) {
      const way = Array.from({ length: 16 }, (_, k) => T._xy(R.route, R.s + 2 * k)), f0 = way[0];
      for (const [u, q] of T.near) {
        const f = T._xy(q.R, q.place.s);
        if (Math.hypot(f[0] - f0[0], f[1] - f0[1]) > 50) continue;
        const pts = T._pts(q.R, q.place.s, q.place.length);
        const k = way.findIndex((w) => pts.some((p) => Math.hypot(p[0] - w[0], p[1] - w[1]) < 1.5));
        if (k >= 0 && (g === null || g > 2 * k + 5)) { unseen++; if (missed.length < 5) missed.push({ s: Math.round(R.s), clock: Math.round(G.clock), tram: name(u), at: 2 * k, gap: g }); }
      }
    }
    // (standing with the doors shut STUCK s: what holds it, and the tram ahead's state)
    if (G.tram.v > 0.01 || G.doorState !== 'closed') { since = null; continue; }
    since ??= G.clock;
    if (G.clock - since > STUCK) {
      const m = T.aheadOf && T.near.get(T.aheadOf), sig = G.signals.find((x) => x.s > R.s);
      stuck = { s: Math.round(R.s), clock: Math.round(G.clock), gap: g, meYield: T.meYield && { at: Math.round(T.meYield.at - R.s), to: name(T.meYield.to) },
        sig: sig && { d: Math.round(sig.s - R.s), state: sig.state, key: sig.key }, ahead: name(T.aheadOf),
        it: m && { kind: m.move.kind, v: +m.v.toFixed(2), why: m.why, by: name(m.by), yieldTo: name(m.yieldTo), stood: m.stood && Math.round(m.stood), late: Math.round(m.late || 0) } };
      // (every tram within 200 m: what holds each)
      const me = T._xy(R.route, R.s);
      stuck.near = [...T.near].map(([u, q]) => [u, q, T._xy(q.R, q.place.s)]).filter(([, , f]) => Math.hypot(f[0] - me[0], f[1] - me[1]) < 200)
        .map(([u, q, f]) => ({ id: name(u), d: Math.round(Math.hypot(f[0] - me[0], f[1] - me[1])), kind: q.move.kind, v: +q.v.toFixed(2), why: q.why, by: name(q.by),
          yieldTo: name(q.yieldTo), yieldAt: q.yieldAt == null ? null : Math.round(q.yieldAt - q.place.s), stood: Math.round(q.stood || 0), late: Math.round(q.late || 0) }));
      break;
    }
  }
  return { at: R.s, goal, steps, ms: Math.round(performance.now() - t0), clock: Math.round(G.clock), v: +G.tram.v.toFixed(1), next: G.stops[G.nextStop]?.name ?? null,
    onRun: G.onRun, done: !!stuck || !(R.s < goal && G.onRun && !G.finished), stuck, since, unseen, missed, collisions: G.collisions || 0, passed: G.signalsPassed.length,
    passedAt: G.signalsPassed.slice(0, 5), seen, least: least === null ? null : +least.toFixed(1), penalties: G.penalties };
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
        page.set_default_timeout(900000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        url = f"/index.html?line=city&radio=0&obstacles=off&trip={TRIP}&day={DAY}"
        page.goto(base + url)
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.ride.line")
        trips = page.evaluate(TRIPS)
        print(json.dumps([(t["k"], t["line"], round(t["a"]), round(t["b"]), t["head"]) for t in trips], ensure_ascii=False))
        check(len(trips) >= 4, f"the run's chain: {len(trips)} trips")
        t1, t3 = trips[0], trips[2]
        # (continued at trip 3's first stop, 20 s before it leaves, its doors open: a kept ride whose stops before it
        # were passed, as the menu's start stop passes them, src/rideGame.js restore)
        page.evaluate("""([url, rel, clock, n3]) => {
          const stops = Array.from({ length: n3 }, (_, n) => [n, { arrived: false, served: false, departClock: null, done: true, skipped: true, dev: null }]);
          const game = { score: 0, penalties: {}, log: [], mark: {}, derailed: false, stops, doors: 'open' };
          // (the ride begun, not handed back: Playwright copied the whole ride's objects out of the page, 2 to 3 min while its
          // clock ran on, 113 to 185 s of the timetable past the one asked: the trams met on the drive then hung on that, #1188)
          return window.cityPage.begin(url, { resume: { kind: 'run', same: true, rel, clock, url, game } }).then(() => null);
        }""", [url, t3["rel"], t3["dep"] - 20, t3["n"]])
        page.wait_for_function(f"() => window.ride && window.ride.game && window.ride.ride.s > {t3['a'] - 50}")
        b1, b3 = page.evaluate(BOUND, [t1["a"], t1["b"]]), page.evaluate(BOUND, [t3["a"], t3["b"]])
        print("trip 1:", json.dumps({k: v for k, v in b1.items() if k != "keys"}), "\ntrip 3:", json.dumps({k: v for k, v in b3.items() if k != "keys"}))
        check(b1["signals"] > 0 and b3["signals"] == b1["signals"] and b3["keys"] == b1["keys"],
              f"trip 3's stretch has trip 1's signals bound: {b3['signals']} of {b1['signals']}")
        check(b3["stops"] == b1["stops"] and b3["platforms"] == b1["platforms"],
              f"trip 3's stops with their platforms: {b3['platforms']} of {b3['stops']} (trip 1: {b1['platforms']} of {b1['stops']})")
        # Trip 1 comes in on a different leg. Its first platform must still be local, not 22 km ahead.
        check(b1["span"] and b3["span"] and -200 <= b1["span"][0] < 0 <= b1["span"][1] <= 200
              and all(abs(x - y) < 1e-6 for x, y in zip(b1["span"], b3["span"])),
              f"first platform relative to its stop point on trips 1 and 3: {b1['span']}, {b3['span']}")
        check(b3["contacts"] == b1["contacts"], f"trip 3's facing switches with their contacts: {b3['contacts']} of {b3['switches']} (trip 1: {b1['contacts']} of {b1['switches']})")
        d = {"seen": 0, "least": None, "steps": 0, "since": None, "unseen": 0, "missed": []}
        while d["steps"] < 120000:
            d = page.evaluate(DRIVE, [t3["b"] - 30, 0.05, 4000, {k: d[k] for k in ("seen", "least", "steps", "since", "unseen", "missed")}])
            print(json.dumps({k: d[k] for k in ("at", "steps", "ms", "clock", "v", "next", "collisions", "passed", "seen", "unseen")}, ensure_ascii=False))
            if d["done"]:
                break
        print(json.dumps(d, ensure_ascii=False))
        # (a jam of the timetable's trams before a junction fails it: 2 of 7 drives stood so at Hradčanská and
        # Strossmayerovo náměstí with #1273's two orders, none since #1274's one, #1285 point 8)
        check(d["onRun"] and d["at"] >= d["goal"] - 1 and not d["stuck"],
              f"the autopilot drove trip 3 to its end ({round(d['at'] - t3['a'])} m, {d['steps']} steps; stood {json.dumps(d['stuck'], ensure_ascii=False)})")
        check(d["collisions"] == 0, f"trip 3 on the autopilot: {d['collisions']} collisions")
        check(d["passed"] == 0, f"trip 3 on the autopilot: {d['passed']} heads passed at stop {d['passedAt']}")
        check(d["unseen"] == 0, f"every tram body on its way within 30 m seen by the room ahead: missed on {d['unseen']} looks {d['missed']}")
        # (within SIGHT, as far as the room ahead looks: 60 m before #1285 point 8, after which one drive had no tram
        # that near ahead)
        check(d["seen"] > 0, f"a tram ahead seen within 200 m on {d['seen']} steps (least {d['least']} m)")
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
    sys.stdout.reconfigure(line_buffering=True)
    # (a test that drives a page has a time limit: the whole test took 199-292 s in the queue's history of 2026-12-14,
    # Continue 3-4 s of it on a quiet machine and the autopilot's drive of trip 3 most of the rest; ~3x the longest)
    faulthandler.dump_traceback_later(900, exit=True)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("a run's later trips:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
