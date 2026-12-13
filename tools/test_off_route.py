# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run off its route on the city's page (#1261 step 4; src/freeRide.js rejoin, src/rideGame.js _offRoute,
src/cityDrive.js offerWays) and the line game's other driving rules there (step 5, src/rideGame.js _driveRules):
python -P -E tools/test_off_route.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick) is driven on the autopilot until a facing switch 60-150 m
ahead has another way out from which a one-ended tram gets to the run's next stop within 4 km. Thrown against the route,
the switch is said and the ride leaves the route; thrown back before the tram reaches it, the ride is on the route
again, no points off. Thrown against again and passed: sjetí z trasy, 150 points, and the card with the ways back.
"To <the next stop>" guides the tram (the radio sets the way's switches) until it is on the route again: said, the card
and the guide gone, no stop missed; on the autopilot it serves its next stop. The same switch passed again on the run
begun anew, "Back to <the stop>" begins the run at the stop served before it, its points then less the 150. The driving
rules: the doors opened at 3 m/s cost 100 on a run, rolling back 30."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

STEP = 0.05

# driven as a driver drives (test_run_ride's: to the limit under the tram and the lower one ahead, braking in time)
KEEP = """const keep = (A, top = 40) => {
  const G = A.game, T = A.tram, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
  const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
  T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
};"""

# on the autopilot to a facing switch 60-150 m ahead with another way out from which the next stop is within 4 km
FIND = """async (skip) => {
  const A = window.ride, R = A.ride, G = A.game;
  const { PlayerWays } = await import('/src/ridePlan.js');
  const { Autopilot } = await import('/src/autopilot.js');
  const sp = await (await fetch('/data/city.speeds.json')).json(), ways = new PlayerWays(R.graph, sp.dir);
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  const tried = new Set();
  let found = 0;
  for (let i = 0; i < 80000 && G.onRun; i++) {
    const n = R.nextSwitch(150);
    if (n && n.dist > 60 && n.paths.length >= 2 && !tried.has(n.sw)) {
      tried.add(n.sw);
      const k = n.paths.findIndex((q, j) => j !== n.at);
      const q = n.paths[k], leg = q.steps[q.steps.length - 1][1], e = leg >> 1, d = (leg & 1) ? -1 : 1;
      const here = { edge: e, dir: d, off: d > 0 ? 0 : R.graph.length[e] }, L = R.line;
      const st = L.stops.find((x) => x.s > R.s + n.dist + 5 && !G.runStops.get(x.n)?.done);
      const g = st && R.recPlace(L.rec.stops[st.n][1]), w = g && ways.to(here, [g]);
      if (w && !w.why && w.length < 4000 && found++ >= skip) return { steps: i, dist: n.dist, way: w.length, stop: st.name, k, at: n.at, s: R.s };
    }
    A.step(%s);
  }
  return null;
}""" % STEP

# the switch ahead thrown to way `k`; then `n` steps
THROW = """([k, n]) => {
  const A = window.ride, R = A.ride, G = A.game, said = G.messages.length;
  const ok = R.throwNext(k, 400);
  A.step(%s, n);
  return { ok, left: R.left, following: R.following, off: G.off, penalties: { ...G.penalties }, said: G.messages.map((m) => m.text), pilot: !!A.pilot };
}""" % STEP

# driven by hand (keep) until `until` holds: 'off' (off the route past the switch) or 'on' (on the route again)
DRIVE = """async ([until, max]) => {
  """ + KEEP + """
  const A = window.ride, R = A.ride, G = A.game;
  A.paused = true;
  A.pilot = null;
  const done = { off: () => !!G.off, on: () => R.following }[until];
  let i = 0;
  for (; i < max && !done(); i++) { keep(A); A.step(%s); }
  const card = document.getElementById('tripCard');
  return { i, off: G.off, following: R.following, penalties: { ...G.penalties }, score: G.score, card: !card.hidden ? card.innerText : null,
    buttons: card.hidden ? [] : [...card.querySelectorAll('button')].map((b) => b.textContent), guide: G.guide ? G.guide.name : null,
    missed: G.log.filter((x) => x.missed).length, said: G.messages.map((m) => m.text) };
}""" % STEP

# on the autopilot until a stop more is in the log
SERVE = """async (max) => {
  const A = window.ride, G = A.game, n = G.log.length;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  let i = 0;
  for (; i < max && G.log.length === n && G.onRun; i++) A.step(%s);
  return { i, last: G.log.slice(-1)[0], onRun: G.onRun, penalties: { ...G.penalties } };
}""" % STEP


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
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"
        run_url = f"{base}/index.html?line=city&trams=0&trip={pick['first']}&day={pick['date']}"

        page.goto(run_url)
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        f = page.evaluate(FIND, 0)
        print(json.dumps(f, ensure_ascii=True))
        assert f, "no facing switch with a way back on the run"

        # thrown against: said, the route left, nothing off yet; thrown back: on the route again
        a = page.evaluate(THROW, [f["k"], 4])
        check(a["ok"] and a["left"] and a["left"]["why"] == "thrown" and not a["off"] and "offRoute" not in a["penalties"]
              and any("lies against" in m for m in a["said"]), f"thrown against: said, the route left, no points off: {a['left']}, {a['said'][-2:]}")
        b = page.evaluate(THROW, [f["at"], 4])
        check(b["ok"] and b["following"] and not b["off"] and "offRoute" not in b["penalties"], f"thrown back before it: on the route again: {b['following']}")

        # thrown against and passed: off the route, 150 points, the card with the ways back
        page.evaluate(THROW, [f["k"], 1])
        c = page.evaluate(DRIVE, ["off", 20000])
        print(json.dumps({k: v for k, v in c.items() if k != "said"}, ensure_ascii=True))
        check(c["off"] and round(c["penalties"].get("offRoute", 0)) == 150, f"passed: off the route, {c['penalties'].get('offRoute')} points")
        check(c["card"] and "Off the route" in c["card"] and "null" not in c["card"] and any(x.startswith(f"To {f['stop']}") for x in c["buttons"])
              and any(x.startswith("Back to ") for x in c["buttons"]) and "Start the run again" in c["buttons"] and "End the run here" in c["buttons"],
              f"the ways back offered: {c['buttons']}")

        # To the next stop: guided, on the route again, nothing missed; then its next stop served
        page.click(f"#tripCard button:has-text('To {f['stop']}')")
        d = page.evaluate(DRIVE, ["on", 40000])
        print(json.dumps({k: v for k, v in d.items() if k != "said"}, ensure_ascii=True))
        check(d["following"] and not d["off"] and not d["card"] and not d["guide"] and d["missed"] == 0 and any("Back on the run" in m for m in d["said"]),
              f"guided to {f['stop']}: on the route again after {d['i'] * STEP:.0f} s, the card and guide gone, {d['missed']} missed")
        e = page.evaluate(SERVE, 40000)
        check(e["onRun"] and e["last"] and e["last"]["name"] == f["stop"] and not e["last"].get("missed"), f"on the autopilot: {f['stop']} served: {e['last']}")

        # back a stop: the run begun anew, the same switch passed, Back to the stop served before it
        page.goto(run_url)
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        g = page.evaluate(FIND, 0)
        check(g and abs(g["s"] - f["s"]) < 5, f"the same switch again: {g and g['s']:.1f} ({f['s']:.1f})")
        page.evaluate(THROW, [g["k"], 1])
        h = page.evaluate(DRIVE, ["off", 20000])
        snap = page.evaluate("() => window.ride.game.score + 150")  # (the score before the penalty, at least what back gives back)
        id0 = page.evaluate("() => window.cityPage.ride.id")
        page.click("#tripCard button:has-text('Back to ')")
        page.wait_for_function(f"() => window.cityPage.ride && window.cityPage.ride.id !== {json.dumps(id0)} && window.ride && window.ride.game.onRun")
        i = page.evaluate("""() => { const G = window.ride.game, st = G.stops[G.nextStop];
          return { score: G.score, pen: { ...G.penalties }, at: st && st.served, doors: G.doorState, onRun: G.onRun }; }""")
        check(i["onRun"] and round(i["pen"].get("offRoute", 0)) == 150 and i["at"] and i["doors"] == "open" and i["score"] <= snap - 150 + 1e-6,
              f"back a stop: at its stop served, doors {i['doors']}, the penalty kept, {i['score']:.0f} points (before the switch {h['score'] + 150:.0f})")

        # the driving rules on a run: the doors opened at 3 m/s, rolling back
        j = page.evaluate("""() => { const A = window.ride, G = A.game, T = A.tram, out = {};
          A.paused = true; A.pilot = null;
          if (G.doorState !== 'closed') G.toggleDoors();
          for (let i = 0; i < 200 && G.doorState !== 'closed'; i++) A.step(0.05);
          T.eq.setLever(5); for (let i = 0; i < 400 && T.v < 3; i++) A.step(0.05);
          G.doorState = 'open'; A.step(0.05, 2); out.doors = G.penalties.doors || 0;
          G.doorState = 'closed'; T.eq.setLever(-5); A.step(0.05, 200);
          T.v = -0.6; A.step(0.05); out.rollback = G.penalties.rollback || 0;
          return out; }""")
        check(round(j["doors"]) == 100 and round(j["rollback"]) == 30, f"the driving rules on a run: doors {j['doors']}, rolling back {j['rollback']}")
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
    print("a run off its route:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
