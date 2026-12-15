# SPDX-License-Identifier: AGPL-3.0-or-later
"""The weather and the menu's options on the city's page (#1312): python -P -E tools/test_city_weather.py [--shots DIR]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). Checks:
- a free ride at Palackého náměstí in each weather the menu offers (dry, rain, leaves, snow; the address's `weather`):
  the sky's colour and the fog as src/weather.js SKY has them, the far plane at the fog's end (FAR_MARGIN), the rain or
  the snow shown alone in its weather, the materials' shared uniforms (wet, snow, autumn) as WEATHER_LOOK has them, the
  tiles' objects told; the frame's parts name the weather;
- the menu: Obstacles and Temperature hidden (not read on the city's page), Weather, Set and Autopilot shown;
- Set: a free ride begun with the menu's two cars has two; with "auto", one;
- Autopilot from the start: a run begun with it checked is driven by the autopilot.
--shots DIR: a picture of each weather there.
"""
import argparse
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
FROM = "U237Z7P"  # Palackého náměstí, platform I
SKY = {"dry": ("#b9cfe0", 180, 950), "rain": ("#8e99a3", 90, 520), "leaves": ("#a9b2b5", 120, 700), "snow": ("#c3c9cf", 70, 480)}
LOOK = {"dry": (0, 0, 0), "rain": (1, 0, 0), "leaves": (1, 0, 1), "snow": (0.5, 1, 0)}
# (a ride begun as the menu begins one, at most 2 min: its time, or "timeout"; the test says where it waited)
BEGIN = """async (u) => { const t0 = performance.now(), r = await Promise.race([cityPage.begin(u).then(() => 'ok'),
  new Promise((ok) => setTimeout(() => ok('timeout'), 120000))]); return r === 'ok' ? Math.round(performance.now() - t0) : r; }"""
READY = "() => window.cityPage?.ride && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"

STATE = """async () => { const { WEATHER_UNIFORMS: U } = await import('/src/weather.js'); const W = window.weather, s = W.scene;
  return { sky: '#' + s.background.getHexString(), fog: [s.fog.near, s.fog.far], far: W.camera.far, rain: W.rain.visible, snow: W.snow.visible,
    look: [U.uWet.value, U.uSnow.value, U.uAutumn.value], objects: window.tileObjects?.weather ?? null,
    logged: window.perfLog?.meta?.weather ?? null }; }"""


def began(page, url):
    ms = page.evaluate(BEGIN, url)
    print(f"  begun {url}: {ms} ms", flush=True)
    if ms == "timeout":
        raise SystemExit(f"the ride {url} did not begin in 2 min")
    page.wait_for_function(READY, timeout=120000)
    print("  ready", flush=True)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shots", default="", help="a picture of each weather here")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/?line=city"
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}", flush=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}&from={FROM}&time=12:00&trams=0", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            for w, (sky, near, far) in SKY.items():
                began(page, f"?line=city&from={FROM}&time=12:00&trams=0&weather={w}")
                page.wait_for_function(READY, timeout=300000)
                page.evaluate("() => { window.ride.game.paused = false; }")
                page.wait_for_timeout(1500)
                st = page.evaluate(STATE)
                print(f"{w}: {st}", flush=True)
                want_far = far * 1.02
                if st["sky"] != sky or st["fog"] != [near, far] or abs(st["far"] - want_far) > 0.5:
                    fails.append(f"{w}: sky {st['sky']}, fog {st['fog']}, far {st['far']} (want {sky}, {[near, far]}, {want_far})")
                if st["rain"] != (w == "rain") or st["snow"] != (w == "snow"):
                    fails.append(f"{w}: rain {st['rain']}, snow {st['snow']}")
                if st["look"] != list(LOOK[w]):
                    fails.append(f"{w}: the materials' uniforms {st['look']} (want {list(LOOK[w])})")
                if st["objects"] is not None and st["objects"] != w:
                    fails.append(f"{w}: the tiles' objects told {st['objects']}")
                if st["logged"] != w:
                    fails.append(f"{w}: the frame log's weather {st['logged']}")
                if args.shots:
                    page.screenshot(path=os.path.join(args.shots, f"city-weather-{w}.png"))
                    print("  picture", flush=True)
            print("the menu", flush=True)
            # the menu: what is hidden, what is shown
            rows = page.evaluate("() => Object.fromEntries(['optObst', 'optTemp', 'optWeather', 'optCars', 'optAuto'].map((id) => [id, !document.getElementById(id).closest('label').hidden]))")
            if rows != {"optObst": False, "optTemp": False, "optWeather": True, "optCars": True, "optAuto": True}:
                fails.append(f"the menu's rows shown: {rows}")
            # Set: two cars from the menu, then auto
            for want, val in ((2, "2"), (1, "auto")):
                page.evaluate("(v) => { document.getElementById('optCars').value = v; }", val)
                began(page, f"?line=city&from={FROM}&time=12:00&trams=0")
                page.wait_for_function(READY, timeout=300000)
                cars = page.evaluate("() => window.ride.tram.cars")
                if cars != want:
                    fails.append(f"Set {val}: the free ride's tram has {cars} cars (want {want})")
            # Autopilot from the start, on a run (its trip picked from the timetable's trams: a page whose address does
            # not turn them off, the page keeps its address's `trams`)
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            page.goto(f"{base}&from={FROM}&time=12:00", timeout=300000)  # (the same page: closing one hung the test)
            page.wait_for_function(READY + " && !!window.ride?.trams", timeout=300000)
            trip = page.evaluate("async () => (await import('/tools/bench/cityframe.js')).pickTrip('17', 12 * 3600)")
            if not trip:
                fails.append("no trip of line 17 near 12:00 to begin a run with")
            else:
                page.evaluate("() => { document.getElementById('optAuto').checked = true; }")
                began(page, f"?line=city&trip={trip['trip']}&day={trip['date']}")
                page.wait_for_function(READY, timeout=300000)
                pilot = page.evaluate("() => !!window.ride.pilot && window.ride.game.autopilot")
                print(f"run {trip['trip']} begun with Autopilot from the start: driven by the autopilot {pilot}", flush=True)
                if not pilot:
                    fails.append("a run begun with Autopilot from the start is not driven by the autopilot")
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print("city weather: each weather drawn as the line game's (sky, fog, far plane, rain, snow, materials, the tiles' "
          "objects); Obstacles and Temperature hidden; Set and Autopilot from the start read: pass")


if __name__ == "__main__":
    main()
