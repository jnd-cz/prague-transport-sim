# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams waiting on a terminus's resting tracks stand clear of the next track (#1272; tools/loop_rests.py PART,
data/city.rests.json): python -P -E tools/test_city_rest_clear.py [--root CHECKOUT] (its own server on a free port;
needs data/ with the city's tiles, data/city.routes.json, data/city.rests.json and data/tram.gtfs.zip; --root serves
another checkout: the base's numbers).

At four loops (Sídliště Ďáblice, Kotlářka, Výstaviště, Spojovací: the user saw line 37 wait there with its stop free),
the timetable's trams of the pinned feed's first day stepped
0.2 s over 30 min of the morning with a free ride at the loop out of their way (its body not among theirs): the seconds a
tram stood held ('cross') by the body of one waiting on its resting track, within FOUL of its way, or held by one that
it held in turn (the jam, however it comes: #1273's right of way set 12/5 and 5/17 taking turns at Výstaviště, #1274).
One it gave way to as that moved off its track, due first, and that stood behind another for a look's step is told
apart: not the clearance. Before #1272 the waiting fronts stood 15 m
before their switch, 1.1-2.2 m from the next track at these loops (the page holds a way within 2.3 m of a body).
Before, at Spojovací line 30's trams waiting on the middle track held 37's on the outer one from their stop: 37/1 for
27 min, and 37/2 and 37/4 behind it."""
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
PLACES = ["Sídliště Ďáblice", "Kotlářka", "Výstaviště", "Spojovací"]
FROM, SPAN, STEP = 7 * 3600, 1800, 0.2

# a loop's first resting track's front, as a place on the ground
WHERE = """async (name) => {
  const r = await (await fetch('/data/city.rests.json')).json(), p = r.places.find((x) => x.name === name);
  const t = p.tracks.find((x) => x.name !== 'platform'), q = window.ride.ride.graph.pointAlong(t.edge, 0, t.front);
  return { x: q[0], y: q[1], tracks: p.tracks.length };
}"""

# the trams stepped from `from` over `span` s: s each was held ('cross') by the body of one waiting on its resting track,
# s one of them and it held each other (`turns`), s it gave way to one with its body out of its way (`given`, told),
# and by any
HELD = """([from, span, step]) => {
  const A = window.ride, T = A.trams;
  T.player = () => null; // (our tram out of their way)
  A.paused = true;
  A.time = from;
  let held = 0, turns = 0, given = 0, cross = 0, seen = new Set(), waiting = new Set();
  const who = new Map();
  while (A.time < from + span) {
    A.step(step);
    for (const [v, n] of T.near) {
      seen.add(v);
      if (n.move.kind === 'rest' && n.v < 0.1) waiting.add(v);
      if (n.why !== 'cross' || n.v > 0.05) continue;
      cross += step;
      const m = T.near.get(n.by);
      if (!m || m.move.kind !== 'rest' || m.v >= 0.1) continue;
      // (by its body in this one's way, within the page's FOUL of it: the clearance; or each held by the other, the
      // jam the clearance ends, however it comes: 12/5 and 5/17 side by side at Výstaviště taking turns, #1274. Not
      // one given way to while it moved off its resting track, due first, then stood behind another till the next
      // look, YIELD_EVERY: 5/15 so 42 m from 1/3 at Výstaviště, its body out of 1/3's way, #1274)
      const body = T._fouled(n.R, n.place.s, 60, m.pts || T._pts(m.R, m.place.s, m.place.length)) !== null;
      const each = m.why === 'cross' && m.by === v;
      if (!body && !each) { given += step; continue; }
      if (body) held += step; else turns += step;
      const k = `${v.line}/${v.run} by ${n.by.line}/${n.by.run}${body ? '' : ', each by the other'}`;
      who.set(k, (who.get(k) || 0) + step);
    }
  }
  return { held: +held.toFixed(1), turns: +turns.toFixed(1), given: +given.toFixed(1), cross: +cross.toFixed(1), trams: seen.size, waited: waiting.size,
    who: [...who.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, s]) => `${k}: ${s.toFixed(0)} s`) };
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
        page.goto(f"{base}/index.html?line=city&radio=0&at={AT[0]},{AT[1]}")
        page.wait_for_function("() => window.ride && window.ride.trams")
        spots = {name: page.evaluate(WHERE, name) for name in PLACES}
        for name, w in spots.items():
            page.goto(f"{base}/index.html?line=city&radio=0&at={w['x']:.1f},{w['y']:.1f}")
            page.wait_for_function("() => window.ride && window.ride.trams")
            r = page.evaluate(HELD, [FROM, SPAN, STEP])
            print(json.dumps({"place": name, **r}, ensure_ascii=True))
            check(r["waited"] > 0, f"{name}: {r['trams']} trams near, {r['waited']} waited on its resting tracks")
            check(r["held"] == 0 and r["turns"] == 0, f"{name}: held by a tram waiting on a resting track {r['held']} s, each by the other"
                  f" {r['turns']} s ({r['who']}; given way to one moving off it {r['given']} s)")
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
    print("waiting clear of the next track:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
