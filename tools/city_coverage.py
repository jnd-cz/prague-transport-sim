# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which functions of src/ the city's page runs on a short tour, held against tools/one_game.py's list of what only the
line game reaches (#1413): none of the listed may run.

Usage: python -I tools/heavy.py --expect 9m "city coverage" -- python -P -E tools/city_coverage.py [--minutes 8] [--json FILE]

Its own server on a free port, headless; Chromium counts the calls. The tour: the menu; a run of line 17 in rain with
high traffic for --minutes of game time and one of line 22 in snow for half of them, each followed by some seconds of
drawn frames with the keys for the views, F8, a pause and the inspection; a free ride with a guide and its switches;
review mode; the start of the performance test. The runs are driven by the autopilot and nobody plays: a wrong switch, a
collision, a derailment, the touch controls, a gamepad, the menus' settings and added packages are not on the tour. So a
function that did not run is no proof that the city does without it: only one that ran and is listed says something.
It says which, and exits 1. --json writes every function that ran and the shared ones that did not.
It takes no turn among the heavy jobs by itself: run it through tools/heavy.py with --expect.
"""
import argparse
import json
import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
import one_game  # noqa: E402

NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
READY = """() => window.cityPage?.ride && window.tileObjects?.settled
  && document.getElementById('loading').classList.contains('hidden')"""
OPEN = """async ([route, weather, traffic]) => {
  const { open } = await import('/tools/bench/city_run.js'), { Autopilot } = await import('/src/autopilot.js');
  await open(route, 1, { weather, traffic });
  window.ride.pilot = new Autopilot(); }"""
MINUTE = """async () => { for (let k = 0; k < 6; k++) {
  window.ride.step(1 / 30, 300); await new Promise((r) => setTimeout(r, 0)); } }"""
FRAMES = """() => { window.headless = false; window.ride.paused = window.ride.game.paused = false;
  document.getElementById('menu').classList.add('hidden'); }"""
RUNS = (("17", "rain", "high", 1), ("22", "snow", "medium", 0.5))  # (a route, its weather and traffic, its share of --minutes)
FREE = "?from=U237Z7P&to=Malostranská"  # (Palackého náměstí, platform I)
PLACE = "-594.7,-1000,90,45,60"  # (review mode's camera)


def ran(result, text):
    """{script: {(first line, last line, name)}} of the functions called in one Profiler.takePreciseCoverage `result`;
    `text`: {script: its source}. A script's own top level is no function."""
    out = {}
    for script in result:
        path = "src/" + script["url"].split("/src/", 1)[1].split("?")[0] if "/src/" in script["url"] else None
        if path not in text:
            continue
        # (V8 counts UTF-16 units: a character outside the basic plane takes two)
        src = text[path].encode("utf-16-le")
        for f in script["functions"]:
            r = f["ranges"][0]
            if r["count"] and not (r["startOffset"] == 0 and r["endOffset"] >= len(src) // 2 - 2):
                first, last = (src[:2 * r[k]].decode("utf-16-le", "ignore").count("\n") + 1 for k in ("startOffset", "endOffset"))
                out.setdefault(path, set()).add((first, last, f["functionName"]))
    return out


def listed(code, run):
    """[(script, unit's name)] of what goes with the line game, but ran."""
    out = []
    for r in one_game.removable(code):
        path = r["module"]
        for u in code.modules[path].units if r["whole"] else code.dead(path):
            kept = {(m.first, m.last) for m in u.methods if m.live}
            if any(u.first <= a and b <= u.last and not any(x <= a and b <= y for x, y in kept) for a, b, _ in run.get(path, ())):
                out.append((path, u.name))
    return out


def idle(code, run):
    """{script: [the shared functions that did not run]}: read by hand, some have only the line game to call them."""
    out = {}
    for path, m in code.modules.items():
        if m.live and path in run:
            names = [u.name for u in m.units if u.live and u.kind in ("function", "method")
                     and not any(u.first <= a and b <= u.last for a, b, _ in run[path])]
            if names:
                out[path] = names
    return out


def tour(text, minutes):
    """(what ran, the page's errors) of the tour."""
    from playwright.sync_api import sync_playwright
    import gpu
    import serve

    class Quiet(serve.NoCache):
        def log_message(self, *a):
            pass

    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root, run, errors, began = f"http://127.0.0.1:{server.server_port}/", {}, [], time.time()
    try:
        with sync_playwright() as pw:
            browser, name = gpu.launch(pw)
            print(name, flush=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.set_default_timeout(180000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            cdp = page.context.new_cdp_session(page)
            cdp.send("Profiler.enable")
            cdp.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": False})

            def take(label):
                for path, got in ran(cdp.send("Profiler.takePreciseCoverage")["result"], text).items():
                    run.setdefault(path, set()).update(got)
                print(f"{label}: {sum(map(len, run.values()))} functions so far, {time.time() - began:.0f} s", flush=True)

            def press(keys, ms):
                for key in keys.split():
                    page.keyboard.press(key)
                    page.wait_for_timeout(ms)

            page.goto(f"{root}?line=city&seed=1")
            page.wait_for_function(READY)
            take("the menu")
            for route, weather, traffic, share in RUNS:
                page.evaluate(OPEN, [route, weather, traffic])
                for _ in range(max(1, round(minutes * share))):
                    page.evaluate(MINUTE)
                page.evaluate(FRAMES)
                press("v F8 m g b l h p p i i q e F8 v", 700)
                take(f"line {route}, {weather}, {traffic} traffic")
            page.evaluate("(at) => window.cityPage.begin(at)", FREE)
            page.wait_for_function(READY)
            press("Tab w w ArrowUp x v F9 Escape", 1200)
            take("a free ride")
            page.goto(f"{root}?line=city&review&at={PLACE}")
            page.wait_for_function("() => window.review?.opened")
            page.wait_for_timeout(4000)
            take("review mode")
            page.goto(f"{root}?line=city&perftest")
            page.wait_for_function(READY)
            page.evaluate("() => window.perfTest.start()")
            page.wait_for_timeout(20000)
            take("the performance test")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    return run, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--minutes", type=float, default=8, help="game time of line 17's run; line 22's is half of it (8)")
    ap.add_argument("--json", metavar="FILE", help="every function that ran, and the shared ones that did not")
    a = ap.parse_args(argv)
    missing = [n for n in NEEDS if not os.path.exists(os.path.join(ROOT, "data", n))]
    if missing:
        raise SystemExit(f"data/ lacks {', '.join(missing)}: python -I tools/snapshot.py data-fetch")
    code = one_game.Code()
    run, errors = tour(code.text, a.minutes)
    hits, rest = listed(code, run), idle(code, run)
    print(f"{sum(map(len, run.values()))} functions ran; shared ones that did not: {sum(map(len, rest.values()))}; page errors: {errors[:5] or 'none'}")
    for path, name in hits:
        print(f"  listed as the line game's, but ran: {path} {name}")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"ran": {p: sorted(v) for p, v in sorted(run.items())}, "idle": rest, "listed": hits, "errors": errors}, fh, indent=1)
        print(f"wrote {a.json}")
    print(f"city coverage: {'FAIL' if hits or errors else 'pass'}: {len(hits)} functions of the removal list ran")
    return 1 if hits or errors else 0


if __name__ == "__main__":
    sys.exit(main())
