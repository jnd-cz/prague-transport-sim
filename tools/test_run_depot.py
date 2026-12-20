# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run out of its depot and back into it on the city's page (#1247 points 1-3; src/cityRun.js runRoute `depot`,
`pullOut`, `pullIn`, src/rideGame.js restHold and _pulledIn, src/cityMenu.js): python -P -E tools/test_run_depot.py
[--root CHECKOUT] [--radio | --contacts] (its own server on a free port; needs data/ with the city's tiles, data/city.routes.json,
data/city.rests.json and data/tram.gtfs.zip).

Line 31's run 31/1, its morning vehicle of the pinned feed's first day (4 trips, Hloubětín's depot), begun from the
depot (`&depot=1`, the menu's "the depot (pull-out)") and driven by the autopilot to its end, with the contacts and
then with the radio (one of them: --contacts, --radio):
- it stands in the yard until its pull-out's time (the first departure worked back over the way at the yard's speed,
  as the timetable's tram leaves) and leaves its first stop within LATE s of its departure;
- its turns are its vehicle's plan's, Vysočanská's onto its platform track among them;
- after its last stop it goes on into the depot's yard and the run ends there ('end' at the depot);
- every switch on the way lies for the run's route (the ride never leaves it, no switch passed against its leg) and
  none is thrown by hand (the switch iron); no collision."""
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
from bench.city_signals import TRIPS  # noqa: E402
from test_run_end import Quiet  # noqa: E402

NEEDS = ["tiles.json", "city.routes.json", "city.rests.json", "tram.gtfs.zip"]
TRIP = "31_6893_261012"   # 31/1's first trip of the morning, out of Hloubětín
LATE = 30                 # s past its departure at the first stop

# the run's start as the page made it
START = """() => {
  const A = window.ride, G = A.game, R = A.ride, L = R.line;
  return { pullOut: L.rec.pullOut, pullIn: L.rec.pullIn, why: null, at: R.s - L.s0, clock: G.clock, cars: A.tram.cars,
    turns: L.rec.turns.map((t) => ({ how: t.how, place: t.place, track: t.track })) };
}"""

# driven by the autopilot to the run's end: when it left the yard, the first stop's departure, the stands on the
# termini's tracks, the iron's uses, the switches passed against the route, collisions
DRIVE = """async ([dt, n, acc]) => {
  const A = window.ride, G = A.game, R = A.ride, L = R.line;
  A.paused = true;
  // Only the simulation advances between batches, with no rendering assertions in this drive.
  window.headless = true;
  window.headlessDraw = false;
  if (!A.pilot) {
    const { Autopilot } = await import('/src/autopilot.js');
    A.pilot = new Autopilot();
    const iron = G.crowbar.bind(G);
    G.crowbar = (...a) => { window.__irons = (window.__irons || 0) + 1; return iron(...a); };
  }
  acc.c0 ??= G.collisions || 0; acc.steps ??= 0; acc.rests ??= 0;
  for (let i = 0; i < n && !G.ended && !G.finished; i++) {
    A.step(dt);
    acc.steps++;
    // (the page takes the autopilot off at a run's end or a derailment)
    if (!A.pilot) { acc.lost = { clock: +G.clock.toFixed(1), at: +(R.s - L.s0).toFixed(1), derailed: !!G.derailed, ended: G.ended }; break; }
    if (acc.out == null && G.tram.v > 0.3) acc.out = +G.clock.toFixed(1);
    if (A.pilot.stopWhy === 'rest' && G.tram.v < 0.05) acc.rests += dt;
    if (!R.following && R.left?.why !== 'end') { acc.left = R.left; break; }
  }
  // (the first departure scored, the game's log: its first stop's, or the first one it served)
  const d = G.log.find((x) => x.dev !== undefined), log0 = G.log.slice(0, 3);
  if (d) acc.first = { name: d.name, late: +d.dev.toFixed(1) };
  Object.assign(acc, { log0, ended: G.ended, collisions: (G.collisions || 0) - acc.c0, irons: window.__irons || 0, wrong: R.place.log.wrong,
    passed: R.place.log.passed, clock: +G.clock.toFixed(1), at: +(R.s - L.s0).toFixed(1), length: +L.rec.length.toFixed(1),
    derailed: !!G.derailed, done: !!G.ended || !!G.finished || !!acc.left || !!acc.lost || acc.steps > 300000 });
  return acc;
}"""


def main_test(browser, base, date, radio):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    # Each mode gets an isolated context and a full four-trip drive, including every switch.
    with browser.new_page() as page:
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&radio={1 if radio else 0}&trip={TRIP}&day={date}&depot=1")
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.ride.line")
        check(page.evaluate("() => window.ride.trams.fleet.day.date") == date, f"fleet on the feed's first day {date}")
        s = page.evaluate(START)
        print(json.dumps(s, ensure_ascii=True))
        po = s["pullOut"] or {}
        check(bool(po) and s["at"] < po.get("s1", 0), f"begun in the depot's yard on its pull-out: {po}, its front {s['at']:.1f} m along")
        check(any(t["how"] == "plan" and t["place"] == "Vysočanská" for t in s["turns"]) and all(t["how"] == "plan" for t in s["turns"]),
              f"its turns its vehicle's plan's, Vysočanská's among them: {s['turns']}")
        check(bool(s["pullIn"]), f"its pull-in into the depot: {s['pullIn']}")
        acc = {}
        while True:
            acc = page.evaluate(DRIVE, [0.05, 4000, acc])
            if acc["done"]:
                break
        print(json.dumps({k: acc.get(k) for k in ("out", "first", "log0", "rests", "ended", "left", "lost", "derailed", "collisions", "irons", "wrong", "passed", "clock", "at", "length")}, ensure_ascii=True))
        check(acc.get("out") is not None and po and po["t0"] - 1 <= acc["out"] <= po["t0"] + 15, f"left the yard at its pull-out's time {po.get('t0')}: {acc.get('out')}")
        first = acc.get("first")
        check(first is not None and first["late"] <= LATE, f"its first stop left within {LATE} s of its departure: {first}")
        check(acc["rests"] > 60, f"stood on the termini's tracks until its plan moved it on: {acc['rests']:.0f} s")
        ended = acc.get("ended") or {}
        check(ended.get("why") == "end" and ended.get("stop") == po.get("depot") and acc["at"] > acc["length"] - 10,
              f"the run ended in the depot's yard: {ended}, {acc['at']} of {acc['length']} m")
        check(not acc.get("left") and acc["wrong"] == 0 and acc["passed"] > 10, f"on its route all the way, no switch against it: left {acc.get('left')}, {acc['passed']} passed, {acc['wrong']} wrong")
        check(acc["irons"] == 0, f"no switch thrown by hand: {acc['irons']}")
        check(acc["collisions"] == 0, f"collisions {acc['collisions']}")
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=serve.ROOT, help="the checkout to serve (default this one; another: the base's numbers)")
    ap.add_argument("--radio", action="store_true", help="only with the switches by radio")
    ap.add_argument("--contacts", action="store_true", help="only with the switches by the contacts")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(args.root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(2400, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = []
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            # Read the pinned day once without loading the entire city just to obtain its date.
            with browser.new_page() as feed:
                feed.goto(f"{base}/tools/bench/batch.html")
                date = feed.evaluate(TRIPS)["date"]
            for radio in ([True] if args.radio else [False] if args.contacts else [False, True]):
                print("the switches by", "radio" if radio else "the contacts")
                fails += main_test(browser, base, date, radio)
            browser.close()
    finally:
        server.shutdown()
    print("a run out of its depot and back:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
