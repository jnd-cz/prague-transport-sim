# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams at a terminus on the city's page (#1272; src/cityTrams.js `_way`, `_onward`, `_sign`):
python -P -E tools/test_city_termini.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json, data/city.rests.json and data/tram.gtfs.zip).

At both of line 17's Kobylisy termini (Kobylisy, its loop by Březiněveská; Vozovna Kobylisy), a tram's turn between
8 and 18 h of the pinned feed's first day: a free ride at its last stop, out of their way (its body not among theirs),
the clock 40 s before its arrival, stepped 0.1 s to 60 s into its next trip. The tram is near and drawn at every step
(before #1272 it was away from its arrival until its front was its length into the loop, and again from its departure),
moves no more than a step's way between steps, and shows its trip's destination until its last stop, the next trip's
from there on. And a tram whose resting track's move begins with a wait at its last stop is near as soon as the clock
is set into that wait."""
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

# line 17's turns at the Kobylisy termini, 8-18 h: { run, place, t0 (its arrival), t1 (on its resting track until),
# wait (s its first leg begins after t0), x, y (its last stop), heads: [this trip's, the next one's] }
FIND = """() => {
  const T = window.ride.trams, F = T.fleet;
  F.planAll();
  const out = [];
  for (const v of F.vehicles) {
    if (String(v.line) !== '17' || !v.plan) continue;
    v.plan.forEach((m, i) => {
      if (m.kind !== 'rest' || !/Březiněv|Vozovna Kobylisy/.test(m.place) || m.t0 < 8 * 3600 || m.t0 > 18 * 3600) return;
      const prev = v.plan[i - 1], next = v.plan.slice(i).find((x) => x.kind === 'trip');
      if (prev.kind !== 'trip' || !next) return;
      const w = F.where(v, m.t0 - 1), p = T._at(w.R, w.s);
      out.push({ run: v.run, place: m.place, t0: m.t0, t1: next.t0, wait: m.legs[0].t0 - m.t0, x: p[0], y: p[1],
        heads: [prev.trip.head, next.trip.head], lines: [String(prev.trip.line), String(next.trip.line)] });
    });
  }
  return out;
}"""

# from `from` to `to` (s of the day) in steps of 0.1 s: the steps it was away, its largest move between two steps (m),
# its sign on the trip in and after its last stop
FOLLOW = """([run, from, to, t0]) => {
  const A = window.ride, T = A.trams, F = T.fleet, v = F.vehicles.find((u) => String(u.line) === '17' && u.run === run);
  T.player = () => null; // (our tram out of their way)
  A.paused = true;
  A.time = from;
  let away = 0, steps = 0, most = 0, was = null, firstAway = null;
  const signs = {};
  while (A.time < to) {
    A.step(0.1);
    steps++;
    const n = T.near.get(v);
    if (!n) { away++; firstAway ??= Math.round(A.time - t0); was = null; continue; }
    const p = T._xy(n.R, n.place.s);
    if (was) most = Math.max(most, Math.hypot(p[0] - was[0], p[1] - was[1]));
    was = p;
    const u = n.model.userData, at = A.time < t0 - 5 ? 'in' : A.time > t0 + 5 ? 'after' : null;
    if (at && !signs[at]) signs[at] = { dest: u.dest, line: String(u.line) };
  }
  return { steps, away, firstAway, most: +most.toFixed(2), signs };
}"""

# the clock set into a turn's wait at its last stop: near within a second?
INTO = """([run, t]) => {
  const A = window.ride, T = A.trams, F = T.fleet, v = F.vehicles.find((u) => String(u.line) === '17' && u.run === run);
  T.player = () => null;
  A.paused = true;
  A.time = t;
  for (let i = 0; i < 10; i++) A.step(0.1);
  const n = T.near.get(v), w = F.where(v, A.time);
  return { near: !!n, kind: w && w.move.kind, s: w && +w.s.toFixed(1) };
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
        found = page.evaluate(FIND)
        places = {}
        for f in found:
            places.setdefault(f["place"], f)
        check(len(places) == 2, f"line 17's turns at both Kobylisy termini: {sorted(places)} of {len(found)}")
        for name, f in sorted(places.items()):
            page.goto(f"{base}/index.html?line=city&radio=0&at={f['x']:.1f},{f['y']:.1f}")
            page.wait_for_function("() => window.ride && window.ride.trams")
            r = page.evaluate(FOLLOW, [f["run"], f["t0"] - 40, f["t1"] + 60, f["t0"]])
            print(json.dumps({"place": name, "run": f["run"], "rest": round(f["t1"] - f["t0"]), **r}, ensure_ascii=True))
            check(r["away"] == 0, f"{name}, run 17/{f['run']}: near at every one of {r['steps']} steps (away {r['away']}, first at {r['firstAway']} s)")
            check(r["most"] < 2.0, f"{name}: no jump, at most {r['most']} m between two steps")
            s_in, s_after = r["signs"].get("in"), r["signs"].get("after")
            check(s_in and s_after and s_in["dest"] == f["heads"][0] and s_after["dest"] == f["heads"][1] and s_after["line"] == f["lines"][1],
                  f"{name}: the sign {s_in and s_in['dest']} on the trip in, {s_after and s_after['dest']} after its last stop (the next trip's {f['heads'][1]})")
        waits = [f for f in found if f["wait"] > 30]
        if waits:
            f = waits[0]
            page.goto(f"{base}/index.html?line=city&radio=0&at={f['x']:.1f},{f['y']:.1f}")
            page.wait_for_function("() => window.ride && window.ride.trams")
            r = page.evaluate(INTO, [f["run"], f["t0"] + f["wait"] / 2])
            check(r["near"] and r["kind"] == "rest", f"{f['place']}, run 17/{f['run']}: the clock set into its {f['wait']:.0f} s wait at its last stop, near: {r}")
        else:
            print("note: no turn waits at its last stop in these hours")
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
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("the timetable's trams at a terminus:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
