# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's termini on the city's page (#1285 points 2 and 3): python -P -E tools/test_run_termini.py [--root CHECKOUT]
(its own server on a free port; needs data/ with the city's tiles, data/city.routes.json and data/tram.gtfs.zip).

The user's chained autopilot drives (2026-12-13): "Autopilot final stop can go to loop right away, no need to wait,
it's arrival time only. Final stop announcement missing, announces the first stop as next. First stop announcement
only after open doors in the first stop, not before."
- The autopilot (src/autopilot.js) closes the doors at a run's trip's last stop once the doorway is clear, before the
  stop's time; at any other stop not before its departure.
- A run's calls (src/rideGame.js _planAnnouncements): each trip's last stop `last`, each later trip's first stop `first`;
  `callsForRun` (src/audio.js) calls a `last` stop the terminus, with no next stop.
- `_announce` calls a trip's first stop after another trip once the tram stands there with its doors open, not on the
  way to it from the loop.
On line 1's run 1/5 of the pinned feed's day (11 trips)."""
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

NEEDS = ["tiles.json", "city.routes.json", "tram.gtfs.zip"]
TRIP, DAY = "1_14504_260831", "2026-10-21"   # (line 1's run 1/5, the user's drive)

RULES = """async () => {
  const { Autopilot } = await import('/src/autopilot.js');
  const { callsForRun } = await import('/src/audio.js');
  const { RideGame } = await import('/src/rideGame.js');
  const G = window.ride.game, out = {};
  // the run's calls: each trip's last stop and each later trip's first
  const A = G.announcementStops || [];
  out.trips = new Set(A.map((x) => x.trip)).size;
  out.last = A.filter((x) => x.last).length;
  out.first = A.filter((x) => x.first).length;
  out.lastEnds = A.every((x, k) => !x.last || A[k + 1]?.trip !== x.trip);
  // the calls a pack gives them (a made-up pack: every stop's name its own clip)
  const pack = { lines: {}, names: Object.fromEntries(A.map((x) => [x.name, `clip:${x.name}`])) };
  const calls = callsForRun(pack, 'city', A, null);
  const k = A.findIndex((x) => x.last);
  out.lastCall = calls[k];
  out.beforeLast = calls[k - 1];
  out.firstCall = calls[k + 1];
  // the autopilot's doors at a stop it reached 2 min early (a stand-in game: the doors' rule is its step's first)
  const doors = (last) => {
    const toggled = [];
    const st = { last, sched: 1000, served: true, waiting: 0, alight: 0, target: 100 };
    const g = { tram: { v: 0, s: 100 }, stops: [st], nextStop: 0, clock: 880, doorState: 'open', _atStop: () => true,
      doorwayClear: () => true, runnersFor: () => false, toggleDoors: () => toggled.push(g.clock) };
    try { new Autopilot().step(g, 0.05); } catch (e) { /* (past the doors the stand-in has nothing) */ }
    return toggled.length > 0;
  };
  out.closesAtLast = doors(true);
  out.closesElsewhere = doors(false);
  // _announce at a trip's first stop: on the way to it with the doors closed, standing at it with them open
  const said = [];
  const me = (s, v, doorState) => ({ announcementStops: A, announcementIndex: k + 1, tram: { s, v }, doorState,
    audio: { announcements: { approach: (i, d, at) => said.push([i, Math.round(d), at]), preload() {} } } });
  const t = A[k + 1].target;
  RideGame.prototype._announce.call(me(t - 150, 8, 'closed'));
  out.onTheWay = said.length;
  RideGame.prototype._announce.call(me(t - 1, 0, 'closed'));
  out.atClosed = said.length;
  RideGame.prototype._announce.call(me(t - 1, 0, 'open'));
  out.atOpen = said.length;
  // an ordinary stop is still called on the way
  const j = A.findIndex((x, q) => q > k + 1 && !x.first && !x.last);
  RideGame.prototype._announce.call({ ...me(A[j].target - 150, 8, 'closed'), announcementIndex: j });
  out.ordinary = said.length - out.atOpen;
  return out;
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
        page.set_default_timeout(300000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={TRIP}&day={DAY}")
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.game.announcementStops")
        r = page.evaluate(RULES)
        print(json.dumps(r, ensure_ascii=False))
        check(r["trips"] >= 4 and r["last"] == r["trips"] and r["first"] == r["trips"] - 1 and r["lastEnds"],
              f"each of the run's {r['trips']} trips' last stop `last` ({r['last']}), each later one's first `first` ({r['first']})")
        check(r["lastCall"] and r["lastCall"][-1] == "terminus" and "next" not in r["lastCall"],
              f"a trip's last stop called the terminus, no next: {r['lastCall']}")
        check(r["beforeLast"] and r["beforeLast"][1:2] == ["next"], f"the stop before it calls it as the next: {r['beforeLast']}")
        check(r["closesAtLast"] and not r["closesElsewhere"],
              f"the autopilot closes the doors 2 min early at a trip's last stop ({r['closesAtLast']}), not at another ({r['closesElsewhere']})")
        check(r["onTheWay"] == 0 and r["atClosed"] == 0 and r["atOpen"] == 1,
              f"a later trip's first stop called once its doors are open there: on the way {r['onTheWay']}, standing shut {r['atClosed']}, open {r['atOpen']}")
        check(r["ordinary"] == 1, f"an ordinary stop still called on the way: {r['ordinary']}")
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
    faulthandler.dump_traceback_later(600, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("a run's termini:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
