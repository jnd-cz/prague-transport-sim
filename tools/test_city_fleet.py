# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams' fleet numbers and our tram's cars on the city's page (#1285 points 6 and 5; src/cityTrams.js `_model`,
src/vehicles.js FleetDealer, src/cityDrive.js, src/cityRuns.js carsOf): python -P -E tools/test_city_fleet.py
[--root CHECKOUT] (its own server on a free port; needs data/ with the city's tiles, data/city.routes.json and
data/tram.gtfs.zip; --root serves another checkout: the base's numbers).

Point 6 (fb-20261213-184807-bf5882bd, two trams with one fleet number): the timetable's trams of the pinned feed's
first day stepped 0.25 s over the hour from 7:00 around the free ride's start, ours standing there. At every second no
two of the near trams and ours carry one fleet number, each near tram's dealt; how often a tram come back near was
dealt other numbers is printed. Point 5 (the user: "one or two T3 cars according to line by default, npc trams
already do"): a run of a line truth.singleCars names gives ours one car, a day run of another line two, as the
timetable's trams of those runs have; two cars make it the longer, and its model two cars."""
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

NEEDS = ["tiles.json", "city.routes.json", "tram.gtfs.zip"]
FROM, SPAN, STEP = 7 * 3600, 3600, 0.25

# the near trams' numbers and ours every second from `from` over `span` s: the seconds where two carry one, the near
# trams without dealt numbers, the comings back near and those dealt other numbers then
NUMBERS = """([from, span, step]) => {
  const A = window.ride, T = A.trams, ours = A.model.userData.fleet || [];
  A.paused = true;
  A.time = from;
  const name = (v) => `${v.line}/${v.run}`;
  const last = new Map(), was = new Set();
  const out = { samples: 0, clashes: [], undealt: 0, near: 0, most: 0, back: 0, changed: 0, ours: [...ours], fleet: !!T.dealer?.f };
  let next = from;
  while (A.time < from + span) {
    A.step(step);
    if (A.time < next) continue;
    next += 1;
    out.samples++;
    const seen = new Map();
    for (const n of ours) if (n != null) seen.set(n, 'us');
    const now = new Set();
    for (const [v, m] of T.near) {
      now.add(v);
      const nums = m.model.userData.fleet || [];
      if (!m.model.userData.dealt) out.undealt++;
      for (const n of nums) {
        if (n == null) continue;
        if (seen.has(n) && out.clashes.length < 5) out.clashes.push({ t: A.time, n, a: seen.get(n), b: name(v) });
        seen.set(n, name(v));
      }
      const key = nums.join('+');
      if (!was.has(v) && last.has(v)) { out.back++; if (last.get(v) !== key) out.changed++; }
      last.set(v, key);
    }
    was.clear();
    for (const v of now) was.add(v);
    out.near += now.size;
    out.most = Math.max(out.most, now.size);
  }
  return out;
}"""

# a vehicle's first trip of each kind: of a line the fact makes single cars, and of a day run of pairs
PICK = """() => {
  const F = window.ride.trams.fleet, one = F.vehicles.find((v) => v.cars === 1 && !v.night), two = F.vehicles.find((v) => v.cars === 2);
  return { date: F.day.date, one: one && { trip: one.trips[0].id, line: one.line }, two: two && { trip: two.trips[0].id, line: two.line } };
}"""

OURS = """() => {
  const A = window.ride;
  return { cars: A.tram.cars, length: A.tram.length, models: A.model.userData.cars.length, fleet: A.model.userData.fleet };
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
        pick = page.evaluate(PICK)
        r = page.evaluate(NUMBERS, [FROM, SPAN, STEP])
        print(json.dumps(r, ensure_ascii=True))
        check(r["fleet"], "the dealer has the vehicle's fleet")
        check(r["most"] >= 5, f"near trams at once: {r['most']} at most, {r['near'] / max(1, r['samples']):.1f} on average")
        check(not r["clashes"], f"no fleet number on two near trams or ours over {r['samples']} s {r['clashes']}")
        check(r["undealt"] == 0, f"every near tram's numbers dealt ({r['undealt']} not)")
        print(f"     come back near {r['back']} times, dealt other numbers {r['changed']} of them")
        lengths = {}
        for kind, cars in (("one", 1), ("two", 2)):
            v = pick[kind]
            check(v is not None, f"a vehicle of {cars} car(s) in the day")
            if not v:
                continue
            page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={v['trip']}&day={pick['date']}")
            page.wait_for_function("() => window.ride && window.ride.ride.line")
            o = page.evaluate(OURS)
            lengths[cars] = o["length"]
            check(o["cars"] == cars and o["models"] == cars, f"ours on line {v['line']}'s trip {v['trip']}: {o['cars']} car(s), its model {o['models']}, as the timetable's tram ({cars}); numbers {o['fleet']}")
        if len(lengths) == 2:
            check(lengths[2] > lengths[1] + 10, f"two cars the longer: {lengths[2]:.1f} m against {lengths[1]:.1f}")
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
    print("fleet numbers and our cars:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
