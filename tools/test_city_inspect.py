# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect mode on the city's driving page (#1266; src/inspect.js with src/cityDrive.js's track):
python -P -E tools/test_city_inspect.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

On a run of the pinned feed's first day (test_run_end's pick), in the page's own frames: I turns inspect on (its panel,
the autopilot, the desk hidden, the tram drawn); time runs at its 4x, + makes it 8x, Space pauses it; C flies; PgDn puts
the camera by the run's next stop; I leaves (the cab camera, the desk). `?inspect` on the run's address begins in it; on a
free ride I works without the autopilot."""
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
from test_run_end import NEEDS, PICK, Quiet  # noqa: E402

STATE = """() => {
  const I = window.inspect, A = window.ride, G = A.game, c = I.camera.position, n = I.track().nearest(c.x, -c.z);
  const st = G.stops[G.nextStop];
  return { active: I.active, paused: I.paused, speed: I.speed, mode: I.mode, panel: I.panel.style.display, text: I.panel.textContent,
    pilot: !!A.pilot, clock: G.clock, dash: getComputedStyle(document.getElementById('dash')).display, cam: n ? { s: n.s, d: n.d } : null,
    tram: A.ride.s, next: st ? { name: st.name, target: st.target } : null,
    targets: G.stops.map((x) => x.target) };
}"""


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    def clock_over(page, secs, speed):
        # Sample both clocks at the same frame boundaries. Keep the real-time speed check even
        # when cityDrive.js caps a long frame at 100 ms. Report that lost time separately.
        sample = page.evaluate("""async ms => {
          const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
          const game = window.ride.game, start = await frame(), clock = game.clock;
          let last = start, frames = 0, longest = 0, lost = 0;
          while (last - start < ms) {
            const now = await frame(), gap = now - last;
            longest = Math.max(longest, gap);
            lost += Math.max(0, gap - 100);
            last = now;
            frames++;
          }
          return { elapsed: last - start, sim: game.clock - clock, frames, longest, lost };
        }""", secs * 1000)
        expected = speed * (sample["elapsed"] - sample["lost"]) / 1000
        check(abs(sample["sim"] - expected) < 0.001, f"{speed}x clock over the frame steps: {sample}")
        return sample["sim"] * 1000 / sample["elapsed"]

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
        run = f"{base}/index.html?line=city&trams=0&radio=0&trip={pick['first']}&day={pick['date']}"
        page.goto(run)
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        page.evaluate("() => { window.ride.paused = false; }")
        page.wait_for_timeout(500)

        # I: on, the panel, the autopilot, the desk hidden
        page.keyboard.press("i")
        page.wait_for_timeout(300)
        a = page.evaluate(STATE)
        check(a["active"] and a["panel"] == "block" and a["pilot"] and a["dash"] == "none" and "INSPECT" in a["text"],
              f"I: inspecting, the autopilot on, the desk hidden: {a['text'].splitlines()[0] if a['text'] else None}")
        check(a["cam"] is not None and a["cam"]["d"] < 80 and abs(a["cam"]["s"] - a["tram"]) < 120,
              f"the orbit camera by the tram: s {a['cam'] and a['cam']['s']:.0f} (the tram {a['tram']:.0f}), {a['cam'] and a['cam']['d']:.0f} m off the track")

        # Measure entry separately. The first exterior view can stall for hundreds of ms
        # while the driver clock caps each step. Check its integration too, then measure
        # both running speeds over their own full two seconds, without retries.
        entry = clock_over(page, 2, 4)
        print(f"Inspect entry at 4x: {entry:.2f}x")
        r4 = clock_over(page, 2, 4)
        page.keyboard.press("+")
        r8 = clock_over(page, 2, 8)
        check(3 < r4 < 5 and 6 < r8 < 10, f"time at 4x: {r4:.1f}x; after +: {r8:.1f}x")
        page.keyboard.press(" ")
        r0 = clock_over(page, 1, 0)
        check(page.evaluate("() => window.inspect.paused") and r0 == 0, f"Space: paused ({r0:.2f}x)")

        # C: fly; PgDn: the camera by the next stop ahead of it
        page.keyboard.press("c")
        b = page.evaluate(STATE)
        page.keyboard.press("PageDown")
        page.wait_for_timeout(200)
        c = page.evaluate(STATE)
        here = b["cam"]["s"]
        want = next((x for x in c["targets"] if x > here + 20), None)
        print(json.dumps({"here": here, "want": want, "cam": c["cam"]}))
        check(b["mode"] == "fly" and want is not None and c["cam"] and abs(c["cam"]["s"] - (want - 45)) < 15 and 8 < c["cam"]["d"] < 22,
              f"C: fly; PgDn: the camera at s {c['cam'] and c['cam']['s']:.0f}, {c['cam'] and c['cam']['d']:.0f} m off (the stop at {want and round(want)})")

        # I: left, the cab camera and the desk back
        page.keyboard.press("i")
        page.wait_for_timeout(300)
        d = page.evaluate(STATE)
        check(not d["active"] and d["panel"] == "none" and d["dash"] != "none", f"I: left, the desk back ({d['dash']})")

        # ?inspect starts stepping immediately. A frame's timestamp can predate the ride's start.
        # Give its first inspect frame timestamp zero and record the actual span sent to Inspect.
        page.add_init_script("""(() => {
          if (!new URLSearchParams(location.search).has('inspect')) return;
          const raf = window.requestAnimationFrame.bind(window);
          window.requestAnimationFrame = (fn) => raf((now) => {
            const I = window.inspect;
            if (!I?.active || window.firstInspect) return fn(now);
            const steps = I.steps;
            I.steps = (dt) => {
              window.firstInspect = { dt, clock: window.ride.game.clock };
              return steps.call(I, dt);
            };
            try { fn(0); } finally { I.steps = steps; }
          });
        })();""")
        page.goto(run + "&inspect")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        page.wait_for_function("() => window.firstInspect && window.ride.game.clock > window.firstInspect.clock", timeout=30000)
        first = page.evaluate("() => window.firstInspect")
        check(first["dt"] == 0, f"?inspect: stale first frame steps zero seconds, then time advances: {first}")
        e = page.evaluate(STATE)
        check(e["active"] and e["pilot"] and e["panel"] == "block", f"?inspect: begun in it, the autopilot on: {e['active']}, {e['pilot']}")

        # a free ride: I without the autopilot, its time and camera
        page.goto(f"{base}/index.html?line=city&trams=0&radio=0&at={AT[0]},{AT[1]}")
        page.wait_for_function("() => window.ride && window.ride.game && !window.ride.game.onRun")
        page.evaluate("() => { window.ride.paused = false; }")
        page.keyboard.press("i")
        page.wait_for_timeout(300)
        f = page.evaluate(STATE)
        rf = clock_over(page, 1.5, 4)
        check(f["active"] and not f["pilot"] and f["cam"] is not None and 3 < rf < 5,
              f"a free ride: inspecting without the autopilot, time {rf:.1f}x, the camera {f['cam'] and round(f['cam']['d'])} m off the track")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("inspect on the city's page:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
