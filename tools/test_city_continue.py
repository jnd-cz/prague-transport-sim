# SPDX-License-Identifier: AGPL-3.0-or-later
"""Continue on the city's page (#1261 step 7; src/cityDrive.js keep, resume; src/cityMenu.js; src/rideGame.js saved,
restore): python -P -E tools/test_city_continue.py (tools/serve.py's handler on a free port; needs data/ with the city's
tiles, data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick) begun two calls before its first trip's end, by its address,
drops its part of the address once begun, and is driven on the autopilot past its next stop. The page reloaded opens the
menu with Continue saying the run, its trip, its next stop and its points; Continue begins it again paused where it was:
its place along its route, its clock, its points, its stops' states, those aboard (as many after a second Continue: the run
begun at a later stop draws a load of its own each time, #1652), and driven on it serves its next stop. Back to menu
and Continue on the same page give the same ride back, not rebuilt. Start over the kept run with points says that it
replaces it, and only the second Start begins. A free ride guided to an end stop, kept and reloaded, continues at its
place with its guide and clock."""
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

JUNCTION = ("U360Z2P", "Čechův most")  # (test_free_menu's: a free ride guided over two facing switches)
MENU = "() => !document.getElementById('menu').classList.contains('hidden')"

# on the autopilot until the log has `n` stops (the run's next stops left), or `max` steps
PAST = """async ([n, max]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  let i = 0;
  for (; i < max && G.log.length < n; i++) A.step(0.05);
  for (let k = 0; k < 200 && A.tram.v < 3; k++) A.step(0.05); // (on the way to the next one)
  return i;
}"""

# what the page's ride is now: its place along a run's route, clock, points, stops
NOW = """() => {
  const A = window.ride, G = A.game, R = A.ride, L = R.line, q = (id) => document.getElementById(id);
  return { id: window.cityPage.ride?.id, rel: L ? R.s - L.s0 : null, s: R.s, edge: R.place.edge, off: R.place.off, clock: G.clock, score: G.score,
    log: G.log.length, aboard: G.pax?.aboard ?? null, desk: G.tram.passengers, next: G.nextStop, done: G.stops.filter((x) => x.done).length, onRun: G.onRun, paused: G.paused,
    pause: q('pausePanel').classList.contains('show'), menu: !q('menu').classList.contains('hidden'), search: location.search,
    guide: A.guide ? A.guide.name : null, cont: q('contBox').hidden ? null : q('contWhat').textContent, startWhat: q('startWhat').textContent };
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

        def to_menu():  # (the ride paused, its pause panel's Back to menu)
            page.evaluate("() => { window.ride.game.paused = true; }")
            page.wait_for_function("() => document.getElementById('pausePanel').classList.contains('show')", timeout=20000)
            page.click("#btnToMenu")
            page.wait_for_function(MENU)

        page.goto(f"{base}/index.html?line=city&radio=0&trams=0")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"

        # a run by its address: begun at once, the address then without it; driven past its next stop, kept
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={pick['first']}&day={pick['date']}&stop={pick['firstCall']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        page.evaluate(PAST, [1, 40000])
        a = page.evaluate(NOW)
        check("trip=" not in a["search"] and "line=city" in a["search"] and "radio=0" in a["search"],
              f"the run begun, the address keeps its switches alone: {a['search']}")
        check(a["onRun"] and a["log"] >= 1 and a["score"] != 0, f"driven past a stop: {a['log']} stops, {a['score']:.0f} points")
        page.evaluate("() => window.cityPage.keep()")  # (as the page left keeps it)
        k = page.evaluate("() => window.cityPage.kept()")
        check(k and k["kind"] == "run" and abs(k["rel"] - a["rel"]) < 0.5 and k["label"]["run"] == pick["run"], f"kept: {json.dumps(k and k['label'])}")

        # reloaded: the menu with Continue; Continue: the run where it was, paused
        page.reload()
        page.wait_for_function(MENU)
        m = page.evaluate(NOW)
        check(m["cont"] and f"Run {pick['run']}" in m["cont"] and "points" in m["cont"] and "trip 1 of" in m["cont"],
              f"reloaded: the menu, Continue says the run: {m['cont']!r}")
        page.click("#btnContinue")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.paused")
        page.wait_for_function("() => document.getElementById('pausePanel').classList.contains('show')", timeout=20000)
        b = page.evaluate(NOW)
        check(not b["menu"] and b["paused"] and b["pause"], f"Continue: the menu gone, the ride paused: {b['menu']}, {b['paused']}, {b['pause']}")
        check(abs(b["rel"] - a["rel"]) < 0.5 and abs(b["clock"] - k["clock"]) < 0.01 and abs(b["score"] - a["score"]) < 0.01
              and b["log"] == a["log"] and b["done"] == a["done"] and b["next"] == a["next"] and b["onRun"],
              f"Continue: the run where it was: {b['rel']:.1f} m (kept {a['rel']:.1f}), clock {b['clock']:.1f} (kept {k['clock']:.1f}), "
              f"{b['score']:.0f} points ({a['score']:.0f}), stops {b['log']}/{b['done']}/{b['next']} ({a['log']}/{a['done']}/{a['next']})")
        page.reload()
        page.wait_for_function(MENU)
        page.click("#btnContinue")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.paused && document.getElementById('pausePanel').classList.contains('show')")
        b2 = page.evaluate(NOW)
        aboard = [[x["aboard"], x["desk"]] for x in (a, b, b2)]
        check(a["aboard"] > 0 and aboard == [aboard[0]] * 3 and a["aboard"] == a["desk"], f"Continue twice: as many aboard as when it was kept: {aboard}")
        page.click("#btnResume")
        page.evaluate(PAST, [a["log"] + 1, 40000])
        c = page.evaluate("() => { const G = window.ride.game; return { log: G.log.slice(-1)[0], onRun: G.onRun, penalties: G.penalties }; }")
        check(c["onRun"] and c["log"] and not c["log"].get("missed") and not c["penalties"].get("missed"), f"driven on: its next stop served: {c}")

        # Back to menu and Continue on the same page: the same ride, not rebuilt
        to_menu()
        id0 = page.evaluate("() => window.cityPage.ride.id")
        page.click("#btnContinue")
        page.wait_for_function("() => document.getElementById('menu').classList.contains('hidden')", timeout=20000)
        d = page.evaluate(NOW)
        check(d["id"] == id0 and d["paused"], f"Back to menu, Continue: the same ride, paused ({d['id']} = {id0})")
        page.evaluate("""() => {
          const a = window.ride;
          window.oldRide = [a.game, a.model, a.traffic?.traffic].filter(Boolean).map(x => new WeakRef(x));
        }""")

        # Start over the kept run with points: said once, the second Start begins
        to_menu()
        page.wait_for_function("() => !document.getElementById('btnStart').disabled", timeout=120000)
        page.click("#btnStart")
        e = page.evaluate(NOW)
        check(e["menu"] and e["id"] == id0 and "replaces your kept run" in e["startWhat"], f"Start over the kept run: said first: {e['startWhat']!r}")
        page.click("#btnStart")
        page.wait_for_function(f"() => window.cityPage.ride && window.cityPage.ride.id !== {json.dumps(id0)}")
        check(not page.evaluate(MENU), "the second Start begins the run picked")
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))")
        cdp = ctx.new_cdp_session(page)
        for _ in range(2):
            cdp.send("HeapProfiler.collectGarbage")
        check(page.evaluate("oldRide.every(ref => !ref.deref())"), "the replaced run is collectible")
        cdp.detach()

        # a free ride guided to an end stop: kept, reloaded, continued with its guide and clock
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0&from={JUNCTION[0]}&to={JUNCTION[1]}")
        page.wait_for_function("() => window.ride && window.ride.guide")
        page.evaluate("() => { const A = window.ride; A.paused = true; A.tram.eq.setLever(3); A.step(0.05, 60); A.tram.eq.setLever(-5); A.step(0.05, 200); }")
        f = page.evaluate(NOW)
        page.evaluate("() => window.cityPage.keep()")
        page.reload()
        page.wait_for_function(MENU)
        m = page.evaluate(NOW)
        check(m["cont"] and f"to {JUNCTION[1]}" in m["cont"], f"reloaded: Continue says the free ride: {m['cont']!r}")
        page.click("#btnContinue")
        page.wait_for_function(f"() => window.ride && window.ride.guide && window.cityPage.ride.id !== {json.dumps(m['id'])} && window.ride.game.paused")
        g = page.evaluate(NOW)
        check(g["edge"] == f["edge"] and abs(g["off"] - f["off"]) < 0.5 and g["guide"] == JUNCTION[1] and abs(g["clock"] - f["clock"]) < 0.01,
              f"Continue: the free ride where it was, its guide, its clock: edge {g['edge']} {g['off']:.1f} (kept {f['edge']} {f['off']:.1f}), "
              f"{g['guide']}, {g['clock']:.1f} ({f['clock']:.1f})")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1200, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("Continue on the city's page:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
