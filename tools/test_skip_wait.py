# SPDX-License-Identifier: AGPL-3.0-or-later
"""Skipping a wait before a run's departure on the city's page (#1261 step 6; src/skipWait.js, src/cityDrive.js):
python -P -E tools/test_skip_wait.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick), with the timetable's trams, begun two calls before its first
trip's end, is driven on the autopilot until the tram stands where a wait may be skipped (the next trip's first stop).
Then in the page's own frames, the player driving: the button offers the skip; T runs the clock faster under the
autopilot; a control (N) gives the tram back at ×1, the autopilot off again; T again runs it to a minute before the
departure, where the tram stands at its stop with the doors open, the player's again."""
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
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

STEP = 0.05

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

STATE = """() => {
  const A = window.ride, G = A.game, st = G.stops[G.nextStop], b = document.getElementById('skipWait');
  return { clock: G.clock, time: A.time, fast: A.fast ? { pace: A.fast.pace } : null, pilot: !!A.pilot, button: b.hidden ? null : b.textContent,
    on: b.classList.contains('on'), left: st && st.sched != null ? st.sched - G.clock : null, stop: st && st.name, v: G.tram.v,
    gap: st ? st.target - A.ride.s : null, doors: G.doorState, said: G.messages.map((m) => m.text) };
}"""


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
        page.goto(f"{base}/index.html?line=city&trip={pick['first']}&day={pick['date']}&stop={pick['firstCall']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        f = page.evaluate(FIND, 60000)
        print(json.dumps(f, ensure_ascii=True))
        check("stop" in f, f"a wait to skip found on the run after {f['i'] * STEP:.0f} s: {f.get('stop')}, {f.get('wait', 0):.0f} s to its departure")
        if "stop" not in f:
            browser.close()
            return fails

        # in the page's own frames, the player driving: offered
        page.evaluate("() => { window.ride.pilot = null; window.ride.paused = false; }")
        page.wait_for_timeout(300)
        a = page.evaluate(STATE)
        check(a["button"] and a["button"].startswith("Skip the wait") and not a["fast"], f"offered: {a['button']}")

        # T: faster under the autopilot
        page.keyboard.press("t")
        t0, s0 = time.monotonic(), page.evaluate(STATE)
        page.wait_for_timeout(4000)
        b = page.evaluate(STATE)
        pace = (b["clock"] - s0["clock"]) / (time.monotonic() - t0)
        check(b["fast"] and b["pilot"] and b["on"] and "×" in (b["button"] or ""), f"T: skipping, the autopilot on: {b['button']}")
        check(pace > 8 and abs(b["time"] - b["clock"]) < 1, f"the clock {pace:.1f}x its pace over 4 s, the trams' clock with it ({b['time'] - b['clock']:+.2f} s)")

        # a control: ×1, the autopilot off (it was not on before)
        page.keyboard.press("n")
        page.wait_for_timeout(1500)
        c = page.evaluate(STATE)
        check(not c["fast"] and not c["pilot"] and any("Back at" in m for m in c["said"]), f"N: back at x1, the autopilot off: {c['fast']}, {c['pilot']}")

        # T again: to a minute before the departure, standing at the stop with the doors open, the player's
        page.keyboard.press("t")
        t1 = time.monotonic()
        page.wait_for_function("() => !window.ride.fast", timeout=240000)
        d = page.evaluate(STATE)
        print(json.dumps({k: v for k, v in d.items() if k != "said"}, ensure_ascii=True))
        check(d["left"] is not None and 50 < d["left"] <= 60.5 and abs(d["v"]) < 0.05 and abs(d["gap"]) < 3 and d["doors"] == "open"
              and not d["pilot"] and any("A minute to" in m for m in d["said"]),
              f"T again: ended {d['left']:.1f} s before the departure after {time.monotonic() - t1:.0f} s, at {d['stop']} ({d['gap']:+.1f} m), doors {d['doors']}, the player's")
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
