# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams' right of way on the city's page, less tolerant (#1272; src/cityTrams.js `_giveWay`,
GIVE_NEAR, GIVE_UP): python -P -E tools/test_city_give_way.py (its own server on a free port; needs data/ with the
city's tiles, data/city.routes.json, data/city.rests.json and data/tram.gtfs.zip).

The rule on two made-up trams whose ways cross 50 m ahead of the one asking (line 37), the other line 30's (before it
in the order): a moving one is waited for only within GIVE_NEAR m of the crossing, and on a single track met head on
as before, up to FAR m; a standing one held up itself only for GIVE_UP s of its standing; either only where it is due
first (later on its timetable; the line order between equals, #1274); one merely standing never; one in the
way always. Ours (#1285 point 8), first in the order: moving, within GIVE_NEAR, or where it could not stop for the other
at its planned braking; not where it stops first (its run's next stop, a head at stop: its sigRoom), nor standing.
Then on the page with the checkout's data, the trams at Spojovací from 7:00 for 40 min (the traffic's seed 5): none gives way to a
standing one longer than GIVE_UP s (and the step between two looks, YIELD_EVERY). Two that met on one track the one had left long ago are not one behind the other (`_sameTrack`), and one
that waits does not stand across a third one's way meanwhile (`_crossings`' box, #1017). With the resting tracks' fronts 15 m
from their switch (main's data before #1274) line 30's 30/2 and line 31's 31/11 stand there each with its body in the
other's way, which no right of way undoes; line 37's 37/1 gave way to 30/2 at the merge for 19 min, nothing near it."""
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

# _giveWay on made-up bodies: a (37/1) standing at (0, 0), its way along x; b (30/2) its way along x = 50 from y = -D
CASES = """async () => {
  const { CityTrams } = await import('/src/cityTrams.js');
  // (on a bare instance: _giveWay makes the pair's points' grid and the trams' keys on it, #1284)
  const T = Object.assign(Object.create(CityTrams.prototype), { keys: new WeakMap(), _grid: null }), give = (p, q) => T._giveWay(p, q);
  const line = (f, n) => Array.from({ length: n }, (_, k) => f(k));
  const a = { id: { line: '37', run: 1 }, way: line((k) => [2 * k, 0], 51), pts: line((k) => [-2.5 * k, 0], 7), v: 0, late: 0, stood: 0, held: false, sigRoom: Infinity };
  const b = (o) => {
    const D = o.D;
    return { id: { line: '30', run: 2 }, way: line((k) => [50, -D + 2 * k], Math.round(D / 2) + 20), pts: line((k) => [50, -D - 2.5 * k], 7),
      v: o.v ?? 0, late: o.late ?? 0, stood: o.stood ?? 0, held: o.held ?? false, sigRoom: Infinity };
  };
  const w = (o, aa = a) => give(aa, b(o));
  const us = (o) => ({ ...b(o), id: 'us', me: true, key: '', held: (o.v ?? 0) < 0.1, sigRoom: o.room ?? Infinity });
  // (a single track from x 20 to 80, the double track 3 m apart either side of it: a eastbound, b westbound D m
  // beyond its east end)
  const y = (x, s) => (x < 20 || x > 80 ? s * 1.5 : 0);
  const single = (D) => give({ ...a, way: line((k) => [2 * k, y(2 * k, -1)], 51), pts: line((k) => [-2.5 * k, -1.5], 7) },
    { id: { line: '30', run: 2 }, v: 5, late: 0, stood: 0, held: false, sigRoom: Infinity,
      way: line((k) => [80 + D - 2 * k, y(80 + D - 2 * k, 1)], Math.round(D / 2) + 60), pts: line((k) => [80 + D + 2.5 * k, 1.5], 7) });
  return {
    movingNear: w({ D: 30, v: 5 }), movingFar: w({ D: 80, v: 5 }),
    standingDue: w({ D: 30, late: 100, stood: 5 }), standingDueLong: w({ D: 30, late: 100, stood: 25 }),
    standingNotDue: w({ D: 30, late: 0, stood: 5 }, { ...a, late: 50 }), merelyStanding: w({ D: 30, held: true, late: 100 }),
    inTheWay: w({ D: -1, late: 0, stood: 100 }), headOn80: single(80), headOn200: single(200),
    movingNotDue: w({ D: 30, v: 5, late: 0 }, { ...a, late: 50 }), movingDue: w({ D: 30, v: 5, late: 100 }, { ...a, id: { line: '12', run: 5 } }),
    // (b ours, #1285 point 8: `room` its sigRoom, where it stands first)
    oursNear: give(a, us({ D: 30, v: 3 })), oursCreepingFar: give(a, us({ D: 80, v: 3 })), oursFastFar: give(a, us({ D: 80, v: 10 })),
    oursStopsFirst: give(a, us({ D: 30, v: 3, room: 20 })), oursStanding: give(a, us({ D: 30, v: 0 })),
    // (one look after another, as the step's: b, due after a, waits; its lateness grows past a's while it does, and a
    // still does not wait for it moving off; once their ways part and meet again, the order is the one then, #1285)
    ...(() => {
      T._order = new Map();
      const look = (aa, bb) => { T._orderSeen = new Set(); const r = give(aa, bb); for (const k of T._order.keys()) if (!T._orderSeen.has(k)) T._order.delete(k); T._orderSeen = null; return r; };
      const a50 = { ...a, late: 50 }, before = look(a50, b({ D: 30, v: 5, late: 0 })), kept = look(a50, b({ D: 30, v: 5, late: 60 }));
      look({ ...a50, way: [] }, b({ D: 30, v: 5, late: 60 })); // (their ways part)
      const anew = look(a50, b({ D: 30, v: 5, late: 60 }));
      return { orderBefore: before, orderKept: kept, orderAnew: anew };
    })(),
    // (#1017, Karlovo náměstí: a, 15 m long, waits for b, which crosses its way at 40 m; a third, c, held at a head at
    // stop, crosses it at `x`. Where a stands, the front at 35 m, its body lies across a c at 30 m, not across one at
    // 10 m. `v`: a's speed)
    ...(() => {
      T._order = new Map(); T._sameTrack = () => false;
      const look = (x, v) => {
        const cross = (q, o) => ({ length: 15, n: {}, late: 100, stood: 5, held: false, sigRoom: Infinity, v: 5, way: line((k) => [q, -20 + 2 * k], 25), pts: line((k) => [q, -20 - 2.5 * k], 7), ...o });
        const A = { ...a, length: 15, s: 0, v, n: {}, late: 0 }, all = [A, cross(40, { id: { line: '21', run: 4 } }), cross(x, { id: { line: '24', run: 12 }, sigRoom: 5 })];
        T._orderSeen = new Set(); T._crossings(all, T._hits(all)); T._orderSeen = null;
        return A.n.yieldAt;
      };
      const r = { boxAcross: look(30, 0), boxClear: look(10, 0), boxTooFast: look(30, 8) };
      delete T._sameTrack;
      return r;
    })(),
    // (one track or not: x's route passes y's tail where `at` says, x's own tail being at 85)
    ...(() => {
      T._along = (R) => R; T._sOn = (A, R) => A[R.name] ?? null;
      const tram = (R) => ({ R, s: 100, length: 15 }), same = (p, q) => T._sameTrack(tram({ name: 'a', b: p }), tram({ name: 'b', a: q }));
      const r = { trackAhead: same(150, null), trackBehind: same(40, 90), trackLeft: same(12, null), trackNone: same(null, null) };
      delete T._along; delete T._sOn;
      return r;
    })(),
  };
}"""

# each tram's longest spell of giving way (its hold the right of way's, `yieldTo`) to one standing, and to whom
YIELDS = """([from, span, step]) => {
  const A = window.ride, T = A.trams;
  T.player = () => null;
  A.paused = true;
  A.time = from;
  const spell = new Map(), most = new Map();
  const name = (u) => (u && u.line ? `${u.line}/${u.run}` : String(u));
  while (A.time < from + span) {
    A.step(step);
    for (const [v, n] of T.near) {
      const o = n.yieldTo && n.by === n.yieldTo && n.why === 'cross' && n.v < 0.05 ? T.near.get(n.yieldTo) : null;
      if (!o || o.v > 0.05) { spell.delete(v); continue; }
      const s = (spell.get(v) || 0) + step;
      spell.set(v, s);
      if (s > (most.get(v)?.s || 0)) most.set(v, { tram: name(v), to: name(n.yieldTo), s: +s.toFixed(1) });
    }
  }
  return [...most.values()].sort((a, b) => b.s - a.s);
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
        c = page.evaluate(CASES)
        print(json.dumps(c))
        yes = lambda k: c[k] is not None  # noqa: E731
        check(yes("movingNear") and not yes("movingFar"), "a moving one: waited for 30 m from the crossing, not 80 m")
        check(yes("standingDue") and not yes("standingDueLong"), "a standing one held up, due first: waited for after 5 s of its standing, not after 25 s (GIVE_UP)")
        check(not yes("standingNotDue") and not yes("merelyStanding"), "a standing one due after it, or merely standing: not waited for")
        check(yes("inTheWay"), "one in its way: waited for, however long it stands")
        check(yes("headOn80") and not yes("headOn200"), "on a single track head on: one moving waited for 80 m off, as before (FAR), not 200 m")
        check(yes("oursNear") and not yes("oursCreepingFar") and yes("oursFastFar"), "ours moving: waited for 30 m from the crossing; at 3 m/s not 80 m"
              " off (main: up to FAR, 120 m), at 10 m/s there (it could not stop for the other at 0.65 m/s²) (#1285 point 8)")
        check(not yes("orderBefore") and not yes("orderKept") and yes("orderAnew"),
              "two of the timetable's: the order kept while their ways meet, the one waiting growing later than the other; taken anew once they part")
        check(not yes("oursStopsFirst") and not yes("oursStanding"), "ours stopping at its next stop 20 m short of the crossing, or standing: not waited for")
        check(yes("movingDue") and not yes("movingNotDue"), "a moving one in the same order as a standing one: due first waited for, after the line order's"
              " 12/5; due after it not, before it in the line order (#1274)")
        check(c["boxAcross"] == 30 and c["boxClear"] == 40 and c["boxTooFast"] == 40, "one waiting for another: not across a third one's way but before it, where its body"
              f" would lie in it and it can still stop there: {c['boxAcross']}, {c['boxClear']}, {c['boxTooFast']} m (30, 40, 40) (#1017)")
        check(c["trackAhead"] and c["trackBehind"] and not c["trackLeft"] and not c["trackNone"],
              "one track: the other's tail ahead on it, or its own ahead on the other's; not a tail on the track it left long ago (#1017)")
        w = page.evaluate("""async () => {
          const r = await (await fetch('/data/city.rests.json')).json(), p = r.places.find((x) => x.name === 'Spojovací');
          const q = window.ride.ride.graph.pointAlong(p.tracks[0].edge, 0, p.tracks[0].front);
          return { x: q[0], y: q[1] }; }""")
        # (the page's traffic seeded, #1193: unseeded, its cars differed each load; at seed 5 a car crossing in front of 31/9
        # and 37/5, each held by it, stood for a body 0.6 m into its way, the trams behind both for good, 31/1 giving way
        # to 37/4 for 638 s, until the circles through a tram took in the timetable's trams)
        page.goto(f"{base}/index.html?line=city&radio=0{more}&seed=5&at={w['x']:.1f},{w['y']:.1f}")
        page.wait_for_function("() => window.ride && window.ride.trams")
        ys = page.evaluate(YIELDS, [7 * 3600, 2400, 0.2])
        print(json.dumps(ys))
        check(all(y["s"] <= 21 for y in ys), f"Spojovací, 7:00 for 40 min: the longest a tram gave way to a standing one {ys[:3]} (GIVE_UP 20 s)")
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
    print("the right of way:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
