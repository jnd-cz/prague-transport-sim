# SPDX-License-Identifier: AGPL-3.0-or-later
"""A timetable tram behind another at a terminus's queue (#1285 point 7; src/cityTrams.js `_ahead`, FOLLOW, START_ROOM):
python -P -E tools/test_city_queue.py [--root CHECKOUT] (its own server on a free port; needs data/ with the city's
tiles, data/city.routes.json, data/city.rests.json and data/tram.gtfs.zip; --root serves another checkout: the base's
numbers).

The user: "departing behind another too soon without gap, then suddenly stopping". At Kotlářka and Sídliště Ďáblice,
the timetable's trams of the pinned feed's first day stepped 0.1 s over the hour from 7:00 with ours away: each start
of one that stood 3 s or more behind another that started within the minute before. Each comes at least MIN_AFTER s
after the one ahead's, and its hardest braking over a second in the minute after it stays within MOST m/s². Before,
at Kotlářka each such start came with the one ahead's, 2 m behind its tail, and 10 s on, late and come up on its stop
where its timetable was just leaving it, it went from 5.8 m/s to a crawl: 5.2 m/s² over that second."""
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
PLACES = ["Kotlářka", "Sídliště Ďáblice"]
FROM, SPAN, STEP = 7 * 3600, 3600, 0.1
MIN_AFTER = 1.5   # s after the one ahead started (START_ROOM's 5 m at its start: 2.7-3.1 s)
MOST = 1.5        # m/s² over a second (FOLLOW 0.65 behind one ahead; BRAKE 1.0 to a signal or the timetable's pace)

# a terminus's first resting track's front, as a place on the ground
WHERE = """async (name) => {
  const r = await (await fetch('/data/city.rests.json')).json(), p = r.places.find((x) => x.name === name);
  const t = p.tracks.find((x) => x.name !== 'platform'), q = window.ride.ride.graph.pointAlong(t.edge, 0, t.front);
  return { x: q[0], y: q[1] };
}"""

# the trams stepped from `from` over `span` s: each start of one that stood 3 s behind another started within the
# minute before, the s between the two starts, the room it had and its hardest braking over a second in its first minute
STARTS = """([from, span, step]) => {
  const A = window.ride, T = A.trams;
  T.player = () => null; // (our tram out of their way)
  A.paused = true;
  A.time = from;
  const name = (u) => (u && u.line ? `${u.line}/${u.run}` : String(u));
  const st = new Map(), out = [];
  while (A.time < from + span) {
    A.step(step);
    for (const [v, n] of T.near) {
      let s = st.get(v);
      // (one put on the graph again: its speed starts over, not braked to)
      if (!s || s.obj !== n) { st.set(v, (s = { obj: n, v: n.v, stood: 0, behind: null, started: null, ring: [], watch: null })); continue; }
      s.ring.push(n.v);
      if (s.ring.length > 11) s.ring.shift();
      if (s.watch) {
        if (s.ring.length === 11) { const d = s.ring[0] - n.v; if (d > s.watch.brake) Object.assign(s.watch, { brake: +d.toFixed(2), why: n.why, at: +(A.time - s.watch.t0).toFixed(1) }); }
        if (A.time - s.watch.t0 > 60) { out.push(s.watch); s.watch = null; }
      }
      if (n.v < 0.05) { s.stood += step; if (n.why === 'tram') s.behind = n.by; }
      else if (s.v < 0.05) {
        const L = s.behind && st.get(s.behind), m = s.behind && T.near.get(s.behind);
        if (s.stood >= 3 && L && L.started !== null && A.time - L.started < 60) {
          const tail = m ? T._sOn(T._along(n.R), m.R, m.place.s - m.place.length) : null;
          s.watch = { id: name(v), ahead: name(s.behind), after: +(A.time - L.started).toFixed(1), room: tail === null ? null : +(tail - n.place.s).toFixed(1), t0: A.time, brake: 0, why: null, at: null };
        }
        s.started = A.time; s.stood = 0; s.behind = null;
      }
      s.v = n.v;
    }
  }
  for (const s of st.values()) if (s.watch) out.push(s.watch);
  return out;
}"""


def main_test(base, core=False):
    errors, fails = [], []
    more = "&core=1" if core else ""

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&radio=0{more}&at={AT[0]},{AT[1]}")
        page.wait_for_function("() => window.ride && window.ride.trams")
        spots = {name: page.evaluate(WHERE, name) for name in PLACES}
        total = 0
        for name, w in spots.items():
            page.goto(f"{base}/index.html?line=city&radio=0{more}&at={w['x']:.1f},{w['y']:.1f}")
            page.wait_for_function("() => window.ride && window.ride.trams")
            r = page.evaluate(STARTS, [FROM, SPAN, STEP])
            total += len(r)
            print(json.dumps({"place": name, "starts": [{k: x[k] for k in ("id", "ahead", "after", "room", "brake", "why", "at")} for x in r]}, ensure_ascii=True))
            soon = [x for x in r if x["after"] < MIN_AFTER]
            hard = [x for x in r if x["brake"] > MOST]
            check(not soon, f"{name}: {len(r)} starts behind another, none within {MIN_AFTER} s of the one ahead's {[(x['id'], x['after']) for x in soon][:4]}")
            check(not hard, f"{name}: the second's hardest braking over a second in its first minute within {MOST} m/s2 {[(x['id'], x['brake'], x['why']) for x in hard][:4]}")
        check(total >= 5, f"starts behind another at the two termini: {total}")
        if core:
            check(page.evaluate("() => window.ride.junctions.program.runs") == "core", "the controller core ran the junctions (--core)")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=serve.ROOT, help="the checkout to serve (default this one; another: the base's numbers)")
    ap.add_argument("--core", action="store_true", help="the same with the controller core running the junctions (?core=1, #33)")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(args.root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}", args.core)
    finally:
        server.shutdown()
    print("a terminus's queue:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
