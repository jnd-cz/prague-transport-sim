# SPDX-License-Identifier: AGPL-3.0-or-later
"""Skipping a wait before a run's departure on the city's page (#1261 step 6; src/skipWait.js, src/cityDrive.js):
python -P -E tools/test_skip_wait.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick), with the timetable's trams, begun two calls before its first
trip's end, is driven on the autopilot until the tram stands where a wait may be skipped (the next trip's first stop).
Then in the page's own frames, the player driving: the button offers the skip; T runs the clock faster under the
autopilot; a control (N) gives the tram back at ×1, the autopilot off again; T again runs it to a minute before the
departure, the player's again: the tram stands at its stop with the doors open, or (#1247) on the terminus's resting
track its vehicle's plan moves it on from now, told to pull up to the stop.

Then on a terminus's resting track (#1247): line 1's run 1/5 (test_run_turns' TRIP), with the timetable's trams, is
driven from two calls before its third trip ends into Výstaviště's loop until it stands on the track its vehicle's plan rests
it on (src/rideGame.js restHold). The skip is offered there, T runs it under the autopilot, and it ends a minute before
the next trip's departure, the plan's time to move it on (data/city.rests.json `approach`): the tram on the track, no
hold left, told to pull up, the player's. The player then pulls up: the stop's doors open before the departure."""
import faulthandler
import json
import os
import sys
import threading
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, Quiet, begin_paused  # noqa: E402
from test_touch import until  # noqa: E402

STEP = 0.05
REST_TRIP = "1_14506_260629"  # line 1's run 1/5, its third trip, into Výstaviště's loop (test_run_turns.py TRIP)

# on the autopilot until a wait may be skipped (src/skipWait.js waitFor), or `max` steps
FIND = """async (max) => {
  const A = window.ride, G = A.game, R = A.ride;
  const { waitFor } = await import('/src/skipWait.js');
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  let i = 0;
  for (; i < max && G.onRun && !waitFor(G, R); i++) A.step(%s);
  const st = waitFor(G, R);
  return st ? { i, stop: st.name, n: st.n, wait: st.sched - G.clock, gap: st.target - R.s, clock: G.clock } : { i, onRun: G.onRun };
}""" % STEP

# on the autopilot until the run's tram stands on its plan's resting track, or `max` steps
REST = """async (max) => {
  const A = window.ride, G = A.game, R = A.ride;
  const { waitFor, SKIP_NEAR } = await import('/src/skipWait.js');
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  // Only the first turn after this trip counts. A later turn can offer a skip at a different terminus.
  const turn = R.line.rec.turns[0], until = turn.rest.legs.at(-1).t0;
  const on = () => {
    const h = G.restHold();
    return h?.kind === 'rest' && h.until === until && G.stops[G.nextStop]?.trip === turn.after + 1 &&
      G.clock < until - 30 && Math.abs(G.tram.v) < 0.05 && h.s - G.tram.s < SKIP_NEAR ? h : null;
  };
  let i = 0;
  for (; i < max && G.onRun && G.clock < until - 30 && !on(); i++) A.step(%s);
  const h = on(), st = G.stops[G.nextStop];
  return h ? { i, offered: !!waitFor(G, R), stop: st.name, wait: st.sched - G.clock, gap: st.target - R.s, until: h.until - G.clock, legs: turn.rest.legs.length }
    : { i, onRun: G.onRun, clock: G.clock, until, stop: st?.name, gap: st?.target - R.s, hold: G.restHold(), why: A.pilot.stopWhy };
}""" % STEP

STATE = """() => {
  const A = window.ride, G = A.game, st = G.stops[G.nextStop], b = document.getElementById('skipWait');
  return { clock: G.clock, time: A.time, fast: A.fast ? { pace: A.fast.pace } : null, pilot: !!A.pilot, button: b.hidden ? null : b.textContent,
    on: b.classList.contains('on'), left: st && st.sched != null ? st.sched - G.clock : null, stop: st && st.name, v: G.tram.v,
    gap: st ? st.target - A.ride.s : null, doors: G.doorState, said: G.messages.map((m) => m.text), hold: G.restHold() };
}"""


# the tram on the resting track at the skip's end: no hold left, told to pull up
def pulled(d):
    return d["gap"] > 3 and d["doors"] == "closed" and not d["hold"] and any("pull up" in m for m in d["said"])


# the player's pull-up from the track, driven here by the autopilot: until the doors are open at the stop
PULL = """async () => {
  const A = window.ride, G = A.game, R = A.ride;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  for (let i = 0; i < 2400 && G.doorState !== 'open'; i++) A.step(%s);
  const st = G.stops[G.nextStop];
  return { doors: G.doorState, gap: st.target - R.s, left: st.sched - G.clock };
}""" % STEP


OFFERED = """() => {
  const b = document.getElementById('skipWait');
  return !window.ride.fast && !b.hidden && !b.classList.contains('on');
}"""


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser, drawn_by = gpu.launch(p)
        ctx = browser.new_context(viewport={"width": 1100, "height": 700}, locale="en-US")
        ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        if gpu.software(drawn_by):
            # (Without a GPU this scene draws about a frame a second, at any size of the window, and each frame moves the
            # clock by one step: skipping the 19 minutes would take over an hour. Nothing checked here is drawn.)
            page.evaluate("() => { window.renderer.render = () => {}; }")
        pick = page.evaluate(PICK, REST_TRIP)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"

        begin_paused(page, pick["first"], pick["date"], stop=pick["firstCall"], radio=True)
        f = page.evaluate(FIND, 60000)
        print(json.dumps(f, ensure_ascii=True))
        check("stop" in f, f"a wait to skip found on the run after {f['i'] * STEP:.0f} s: {f.get('stop')}, {f.get('wait', 0):.0f} s to its departure")
        if "stop" not in f:
            browser.close()
            return fails

        # in the page's own frames, the player driving: offered
        page.evaluate("() => { window.ride.pilot = null; window.ride.paused = false; }")
        until(page, OFFERED)
        a = page.evaluate(STATE)
        check(a["button"] and a["button"].startswith("Skip the wait") and not a["fast"], f"offered: {a['button']}")

        # T: faster under the autopilot
        page.keyboard.press("t")
        t0, s0 = time.monotonic(), page.evaluate(STATE)
        page.wait_for_timeout(4000)
        b = page.evaluate(STATE)
        pace = (b["clock"] - s0["clock"]) / (time.monotonic() - t0)
        check(b["fast"] and b["pilot"] and b["on"] and "×" in (b["button"] or ""), f"T: skipping, the autopilot on: {b['button']}")
        least = 1 if gpu.software(drawn_by) else 8  # (how far above its own pace is the machine's: skipRules.js BUDGET, 1.8 without a GPU)
        check(pace > least and abs(b["time"] - b["clock"]) < 1, f"the clock {pace:.1f}x its pace over 4 s, the trams' clock with it ({b['time'] - b['clock']:+.2f} s)")

        # At four seconds the autopilot may still be pulling up. A moving tram cannot start
        # another skip (skipWait.js waitFor). Take over at a stand, then wait for the fresh offer.
        page.wait_for_function("() => window.ride.fast && Math.abs(window.ride.tram.v) < 0.05", timeout=120000)
        page.keyboard.press("n")
        until(page, OFFERED)
        c = page.evaluate(STATE)
        check(not c["fast"] and not c["pilot"] and any("Back at" in m for m in c["said"]), f"N: back at x1, the autopilot off: {c['fast']}, {c['pilot']}")

        # T again: to a minute before the departure, standing at the stop with the doors open, the player's
        page.keyboard.press("t")
        t1 = time.monotonic()
        page.wait_for_function("() => window.ride.fast && window.ride.pilot", timeout=10000)
        page.wait_for_function("() => !window.ride.fast", timeout=240000)
        d = page.evaluate(STATE)
        print(json.dumps({k: v for k, v in d.items() if k != "said"}, ensure_ascii=True))
        check(d["left"] is not None and 50 < d["left"] <= 60.5 and abs(d["v"]) < 0.05 and not d["pilot"] and any("A minute to" in m for m in d["said"])
              and (abs(d["gap"]) < 3 and d["doors"] == "open" or pulled(d)),
              f"T again: ended {d['left']:.1f} s before the departure after {time.monotonic() - t1:.0f} s, at {d['stop']} ({d['gap']:+.1f} m), doors {d['doors']}, the player's")

        # on a terminus's resting track (#1247)
        # test_run_turns covers the approach from the beginning of this trip. Still drive
        # through the loop here, including its first turn and the actual restHold transition.
        assert pick["restCall"] is not None and pick["restCall"] > 0, pick
        begin_paused(page, REST_TRIP, pick["date"], stop=pick["restCall"])
        assert page.evaluate("() => window.ride.opened.run.stop.call") == pick["restCall"], pick
        r = page.evaluate(REST, 200000)
        print(json.dumps(r, ensure_ascii=True))
        check(r.get("offered"), f"standing on the plan's resting track before {r.get('stop')}, {r.get('gap', 0):.0f} m from it, {r.get('wait', 0):.0f} s to its departure: offered")
        if r.get("offered"):
            page.evaluate("() => { window.ride.pilot = null; window.ride.paused = false; }")
            until(page, OFFERED)
            e = page.evaluate(STATE)
            check(e["button"] and e["button"].startswith("Skip the wait") and not e["fast"], f"the button there: {e['button']}")
            page.keyboard.press("t")
            t2 = time.monotonic()
            page.wait_for_function("() => window.ride.fast && window.ride.pilot", timeout=10000)
            page.wait_for_function("() => !window.ride.fast", timeout=300000)
            f2 = page.evaluate(STATE)
            print(json.dumps({k: v for k, v in f2.items() if k != "said"}, ensure_ascii=True))
            check(f2["left"] is not None and 50 < f2["left"] <= 60.5 and abs(f2["v"]) < 0.05 and not f2["pilot"] and pulled(f2),
                  f"T: ended {f2['left']:.1f} s before the departure after {time.monotonic() - t2:.0f} s, on the track {f2['gap']:.1f} m before {f2['stop']}, its hold {f2['hold']}, the player's: {f2['said'][-1:]}")
            # the player pulls up (the autopilot as the player's hands) and opens the doors before the departure
            g = page.evaluate(PULL)
            print(json.dumps(g, ensure_ascii=True))
            check(g["doors"] == "open" and abs(g["gap"]) < 3 and g["left"] > 0, f"pulled up to {f2['stop']} ({g['gap']:+.1f} m), doors {g['doors']}, {g['left']:.0f} s before the departure")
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
    print("a wait skipped:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
