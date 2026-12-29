# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's stop crowds and passengers drawn on the city's page (#1203 step 2; src/runCrowd.js, src/passengerView.js,
src/people.js): python -P -E tools/test_run_crowd.py (tools/serve.py's handler on a free port; needs data/ with the
city's tiles, data/city.routes.json and data/tram.gtfs.zip).

The run of test_run_passengers (the pinned feed's first day), driven by the autopilot to the approach of the first stop of
its first trip where five or more wait, then on with the page's frames drawing: the stop's crowd stands on its platform
(as many figures as wait, on the right of the track within the platform's band, src/platformRules.js crowdPlaces) before
the tram comes; those boarding walk from their places to the doors (their places left empty) and are drawn on the cars;
those getting off walk off along the platform; after the stop the crowd is gone from it and those aboard ride on the cars.
The line game's figures are tools/test_people.py's."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, Quiet, begin_paused  # noqa: E402

STEP = 0.05
# The ride's seed. The test is of the crowd, not of the traffic's luck, and the traffic can jam for good: at s 342.5 of this run,
# 80 m before Líbeznická, a car waits on the track for one that lets walkers past without an end (#733). Seed 3 hung there in
# 6 of 12 rides on 29 December 2026, and got past in the others: the ride began with its frames stepping it by the machine's
# clock, so one seed was several rides. It begins paused now (begin_paused), a seed is one ride, and of the seeds 1, 3, 5,
# 12, 14, 18 and 23 all come to their stop (3 only after minutes in that jam). 5 has a short way, 7 waiting and 5 aboard. A
# seed that hangs after a change of the data or the traffic ends the test within minutes, with what holds the tram.
SEED = 5

# what both drives below take: the network's tiles handed to the traffic every 20 s of the drive and not as they arrive, as
# the seeded drives do (tools/bench/city_run.js), and what holds a tram that stands (tools/bench/stuck.js)
DRIVE = """
  const X = A.traffic, feed = X?.feed, { stuckWatch, stuckScene } = await import('/tools/bench/stuck.js');
  if (feed) feed.auto = false;
  const settle = async () => { if (feed) await feed.sync(...X.traffic.focus()); };
  const held = (s) => ({ stuck: s, scene: X ? stuckScene(G, X.traffic, A.pilot) : null });
"""

# to the approach of the first stop of the first trip where `min` or more wait, `before` m short of it, by the autopilot
TO = """async ([dt, min, before]) => {
  const A = window.ride, G = A.game, T = G.tram;%s
  const { Autopilot } = await import('/src/autopilot.js'), stuck = stuckWatch(G), chunk = Math.round(20 / dt);
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  const trip0 = G.stops[G.nextStop].trip, st = G.stops.find((s, k) => k > G.nextStop && s.trip === trip0 && s.waiting >= min && !s.request);
  if (!st) return null;
  for (let i = 0; i < 200000 && st.target - T.s > before; i++) {
    if (i %% chunk === 0) { await settle(); const s = stuck(); if (s !== null) return held(s); }
    A.step(dt);
  }
  return { name: st.name, i: st.i, waiting: st.waiting, alightFrac: st.alightFrac, band: st.band, vienna: st.vienna, d: +(st.target - T.s).toFixed(1), aboard: G.pax.aboard };
}""" % DRIVE

# on through the stop with the frames drawing: `per` s of the game a frame, a record of what is drawn each frame
ON = """async ([dt, per, i, max]) => {
  const A = window.ride, G = A.game, T = G.tram, C = A.crowd, P = A.people, st = G.stops[i];%s
  let still = 0; // (s the tram has stood before the stop)
  const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  // A passenger keeps the platform key when boarding. The same frame can show two stops (#1385).
  const spots = C.crowdSpots(st), here = new Set(spots.map(p => p.key)), out = [], places = spots.length;
  // (where a figure is across the track: m left of it, negative right, src/route.js offset)
  const lat = (x, z) => { const s = st.target - 10, p = G.route.at(s), h = G.route.heading(s); return -(x - p.x) * h.hy + (-z - p.y) * h.hx; };
  for (let k = 0; k < max && !(st.done && st.departClock !== null && T.s - st.target > 60); k++) {
    if (k %% Math.round(20 / per) === 0) await settle();
    still = !st.arrived && Math.abs(T.v) < 0.05 ? still + per : 0;
    if (still > 180) return { places, frames: out, ...held(Math.round(T.s)) };
    for (let n = 0; n < per / dt; n++) A.step(dt);
    if (still > 20) continue; // (nothing to see until it moves: not drawn, so that a jam is over soon)
    await frame();
    const pax = P.recs.filter((r) => r.pax);
    const waiting = P.recs.filter(r => !r.pax && typeof r.key === 'string' && r.key.startsWith('s'));
    const crowd = waiting.filter(r => here.has(r.key));
    const riding = pax.filter(r => typeof r.key === 'string' && r.key.startsWith('s'));
    const both = crowd.filter(r => pax.some(p => p.key === r.key));
    out.push({ t: +G.clock.toFixed(1), s: +T.s.toFixed(1), v: +T.v.toFixed(2), doors: G.doorState, arrived: st.arrived, done: st.done,
      otherStops: waiting.length - crowd.length, passengerKeys: riding.length, both: both.map(r => r.key),
      crowd: crowd.length, crowdLat: crowd.map((r) => +lat(r.x, r.z).toFixed(2)),
      onCar: pax.filter((r) => r.parent).length, onPlatform: pax.filter((r) => !r.parent).length,
      walking: pax.filter((r) => !r.parent && (r.pax.motion === 'Walk' || r.pax.motion === 'Run')).length,
      used: C.pax.usedAt(st)?.size ?? 0, ghosts: C.pax.ghosts.size, aboard: G.pax.aboard, alight: st.alight ?? null });
  }
  return { places, frames: out };
}""" % DRIVE


def holder(got):
    """What holds the tram that stands, in a line, from stuckScene: the car on its track and whom each waits for."""
    scene = got["scene"] or {}
    chain = next((c["waits"] for c in scene.get("carsOnTrack", ()) if c["waits"]), [])
    who = " > ".join(f"{w['id']} ({w['why'] or w.get('state')})" for w in chain) or json.dumps({k: scene.get(k) for k in ("plan", "signal", "tramAhead", "obstacles")})
    return f"s {got['stuck']}, held by {who}"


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
        page.goto(f"{base}/index.html?line=city&trams=0&traffic=off")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        assert pick, "no vehicle of two trips chained to its last"
        begin_paused(page, pick["first"], pick["date"], seed=SEED, traffic="medium")
        check(page.evaluate("() => !!window.ride.traffic?.feed"), "with the street's cars and walkers")
        check(page.evaluate("() => !!(window.ride.crowd && window.ride.people)"), "a run draws its stop crowds: the page's People and the run's crowd")
        at = page.evaluate(TO, [STEP, 5, 120])
        print(json.dumps(at, ensure_ascii=True))
        assert at, "no stop of the first trip with five or more waiting"
        r = at if "stuck" in at else page.evaluate(ON, [STEP, 0.5, at["i"], 1200])
        if "stuck" in r:
            check(False, f"the tram comes to the stop: it stands at {holder(r)} (a jam in the traffic, #733: the seed is no good, see SEED)")
            browser.close()
            return fails
        F = r["frames"]
        for f in F[::4]:
            print(json.dumps({k: v for k, v in f.items() if k != "crowdLat"}, ensure_ascii=True))
        before = [f for f in F if not f["arrived"]]
        check(before and before[0]["crowd"] >= at["waiting"], f"before the tram comes: its crowd stands on the platform ({before[0]['crowd'] if before else None} figures, {at['waiting']} waiting)")
        b0, b1 = at["band"]
        lats = before[0]["crowdLat"] if before else []
        inside = [x for x in lats if -b1 - 0.5 <= x <= -b0 + 0.5]
        check(len(inside) >= at["waiting"], f"right of the track within its platform's band {at['band']}: {len(inside)} of {len(lats)} figures ({sorted(lats)[:6]})")
        check(any(f["walking"] > 0 for f in F), f"those boarding walk to the doors: {max(f['walking'] for f in F)} at most walking at once")
        check(max(f["used"] for f in F) >= min(at["waiting"], r["places"]), f"their places left empty: {max(f['used'] for f in F)} of {r['places']}")
        check(any(f["onCar"] > 0 for f in F), f"drawn on the cars: {max(f['onCar'] for f in F)} at most")
        off = max((f["alight"] or 0) for f in F if f["arrived"])
        check(off > 0 and any(f["ghosts"] > 0 for f in F), f"those getting off ({off}) walk off: {max(f['ghosts'] for f in F)} at most at once")
        last = F[-1]
        duplicate = next((f for f in F if f["both"]), None)
        check(duplicate is None, f"nobody drawn in a waiting spot and as a passenger: {duplicate}")
        check(last["done"] and last["crowd"] < before[0]["crowd"] and last["crowd"] <= r["places"] - last["used"],
              f"past the stop: at most the unclaimed spots still occupied ({last['crowd']} here, "
              f"{last['otherStops']} at other stops, {last['passengerKeys']} passenger keys)")
        check(last["onCar"] > 0 and last["onPlatform"] == 0, f"those aboard ride on the cars ({last['onCar']}), none left on the platform ({last['onPlatform']})")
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
    print("a run's stop crowds drawn:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
