# SPDX-License-Identifier: AGPL-3.0-or-later
"""The weather and the menu's options on the city's page (#1312): python -P -E tools/test_city_weather.py [--shots DIR]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). Checks:
- a free ride at Palackého náměstí in each weather the menu offers (dry, rain, leaves, snow; the address's `weather`):
  the sky's colour and the fog as src/weather.js SKY has them, the far plane at the fog's end (FAR_MARGIN), the rain or
  the snow shown alone in its weather, the materials' shared uniforms (wet, snow, autumn) as WEATHER_LOOK has them, the
  tiles' objects told; the frame's parts name the weather;
- grip (#1310): brake from 45 km/h in the dry and in rain; a leaf patch stays when the route is made again;
  ice at the placement's pedestrian crossings; the winter heating, the forecast, penalties with passengers aboard;
- the rail apart from the look (#1557, src/rail.js): a dry rail under snow, leaves on it in dry weather, by the address and by the menu; a
  run whose rail turns wet and then icy on its way writes both changes down with the clock, the same run asked for that
  record goes the same way to the last figure, one kept and continued has the record still, and another rail picked in
  the menu meanwhile is one more change;
- the menu: Obstacles hidden, Temperature, Weather, the rail, Set and Autopilot shown;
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
BEGIN = """async ([u, still]) => { const t0 = performance.now(), r = await Promise.race([cityPage.begin(u).then((R) => { if (still) R.game.paused = true; return 'ok'; }),
  new Promise((ok) => setTimeout(() => ok('timeout'), 120000))]); return r === 'ok' ? Math.round(performance.now() - t0) : r; }"""
READY = "() => window.cityPage?.ride && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"

STATE = """async () => { const { WEATHER_UNIFORMS: U } = await import('/src/weather.js'); const W = window.weather, s = W.scene;
  return { sky: '#' + s.background.getHexString(), fog: [s.fog.near, s.fog.far], far: W.camera.far, rain: W.rain.visible, snow: W.snow.visible,
    look: [U.uWet.value, U.uSnow.value, U.uAutumn.value], objects: window.tileObjects?.weather ?? null,
    logged: window.perfLog?.meta?.weather ?? null }; }"""


# The free ride from the same platform, stopped at brake step 5 (no magnets or sand).
BRAKE = """() => {
  const G = window.ride.game, T = G.tram;
  G.paused = false;
  const s = 135;
  T.s = s; T.v = 45 / 3.6;
  T.eq.setLever(-5);
  for (let i = 0; i < 600 && T.v > 0.05; i++) G.update(0.05);
  G.paused = true;
  return { distance: T.s - s, stopped: !G.derailed && Math.abs(T.v) <= 0.05, rail: G.rail.now, mu: G.muBase };
}"""

# src/rail.js by itself: what a run is asked for, the record's text read again, a run continued
RAIL = """async () => {
  const { RAILS, RAIL_OF, RailRecord, railFor } = await import('/src/rail.js'), { ADHESION } = await import('/src/tram.js');
  const { WEATHER_LOOK } = await import('/src/weather.js');
  const r = new RailRecord('dry'), out = {};
  out.same = r.change('dry', 5); out.unknown = r.change('mud', 5);
  r.change('wet', 100.0199); r.change('snow', 200);
  out.text = String(r);
  const q = new RailRecord(out.text);
  out.first = q.now; out.before = q.tick(100); out.at = q.tick(100.02); out.then = q.now; q.tick(1e6); out.again = String(q);
  const kept = new RailRecord('dry'); kept.resume('dry,100:wet', 'dry', 150); out.kept = String(kept);
  const picked = new RailRecord('snow'); picked.resume('dry,100:wet', 'dry', 150); out.picked = String(picked);
  const ahead = new RailRecord('dry,100:wet,300:dry'); ahead.resume('dry,100:wet', 'dry,100:wet,300:dry', 150); ahead.tick(300); out.ahead = String(ahead);
  out.asked = [railFor('auto', 'rain'), railFor(null, 'snow'), railFor('dry', 'snow'), railFor('dry,9:wet', 'snow'), railFor('mud', 'leaves'), String(new RailRecord('dry,x:wet,:wet,7:mud'))];
  out.keys = [RAILS.join(), Object.keys(ADHESION).join(), Object.values(RAIL_OF).join(), Object.keys(RAIL_OF).join(), Object.keys(WEATHER_LOOK).join()];
  return out;
}"""
RAIL_WANT = {"same": False, "unknown": False, "text": "dry,100.01:wet,200:snow", "first": "dry", "before": False, "at": True,
             "then": "wet", "again": "dry,100.01:wet,200:snow", "kept": "dry,100:wet", "picked": "dry,100:wet,150:snow",
             "ahead": "dry,100:wet,300:dry", "asked": ["wet", "snow", "dry", "dry,9:wet", "leaves", "dry"],
             "keys": ["dry,wet,leaves,snow"] * 3 + ["dry,rain,leaves,snow"] * 2}

# a run driven by the autopilot for `n` steps, its rail changed on the way at the steps given: where it is, exactly
DRIVE = """async ([n, changes]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  G.paused = false;
  const start = G.clock, mu = [];
  for (let i = 0; i < n; i++) {
    for (const [at, rail] of changes) if (at === i) G.setRail(rail);
    A.step(1 / 30);
    if (i % 600 === 0) mu.push(G.muBase);
  }
  G.paused = true;
  return { start, clock: G.clock, s: A.ride.s, v: A.tram.v, sand: A.tram.sand, score: G.score, mu, rail: String(G.rail) };
}"""

LEAVES = """() => {
  const G = window.ride.game, [a, b] = G.patches[0];
  G.ride.remake(); G.lists.refresh(); G.sync();
  return a === G.patches[0][0] && b === G.patches[0][1] && G.muAt(a - 1) === 0.15 && G.muAt((a + b) / 2) === 0.06;
}"""

WINTER = """async () => {
  const { PlacementAlong } = await import('/src/placementAlong.js');
  const G = window.ride.game, c = G.climate;
  const xs = new PlacementAlong(G.ride.route, { passes: true }).crossings(G.lists.placement.crossings);
  const ice = xs.length && xs.length === G.icy.length && xs.every((s) => G.muAt(s) === 0.08 && G.muAt(s + 5) === 0.12);
  const was = { ...c };
  G.paused = false;
  for (let i = 0; i < 2400; i++) G.update(0.05);
  G.paused = true;
  return { ice, crossings: xs.length, was, now: c };
}"""

PENALTY = """() => {
  const G = window.ride.game;
  G.paused = false;
  G.doorState = 'closed';
  function penalty(t) {
    G.climate.tin = t;
    const before = G.penalties.climate || 0;
    G.update(0.05);
    return (G.penalties.climate || 0) - before;
  }
  const empty = penalty(5);
  G.tram.passengers = G.pax.load(20);
  return { empty, cold: penalty(5), normal: penalty(20), hot: penalty(35) };
}"""


def began(page, url, still=False):
    """a ride begun and ready; `still`: paused before its first frame, for a run whose every step the test takes"""
    ms = page.evaluate(BEGIN, [url, still])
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
    base = f"http://127.0.0.1:{server.server_port}/?line=city&obstacles=off"
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}", flush=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.route("https://api.open-meteo.com/**", lambda route: route.fulfill(json={"hourly": {"temperature_2m": [19] * 48}}))
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}&from={FROM}&time=12:00&trams=0", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            got = page.evaluate(RAIL)
            if got != RAIL_WANT:
                fails.append(f"src/rail.js: {({k: v for k, v in got.items() if v != RAIL_WANT.get(k)})}")
            brake = {}
            page.evaluate("() => { document.getElementById('optTemp').value = 'winter'; }")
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
                if w in ("dry", "rain"):
                    brake[w] = page.evaluate(BRAKE)
                elif w == "leaves" and not page.evaluate(LEAVES):
                    fails.append("the leaf patch's grip or its place on the remade route")
                elif w == "snow":
                    cold = page.evaluate(WINTER)
                    print(f"winter: {cold}", flush=True)
                    was, now = cold["was"], cold["now"]
                    if not cold["ice"] or not (-7 < was["tout"] < -4 and now["tout"] > was["tout"]
                                               and now["tcab"] > was["tcab"] + 1 and now["tin"] > was["tin"]):
                        fails.append(f"ice or winter heating: {cold}")
            print(f"braking: {brake}", flush=True)
            if (not all(m["rail"] == {"dry": "dry", "rain": "wet"}[w] and m["stopped"] for w, m in brake.items())
                    or brake["rain"]["distance"] <= brake["dry"]["distance"] + 1):
                fails.append(f"rain should lengthen the stop: {brake}")
            # the rail picked apart from the weather drawn: by the address, by the menu, and the address's weather over the menu's rail
            for address, menu, drawn, rail in (("&weather=snow&rail=dry", "auto", "snow", "dry"), ("&weather=dry&rail=leaves", "snow", "dry", "leaves"),
                                               ("", "wet", "dry", "wet"), ("&weather=snow", "wet", "snow", "snow")):
                page.evaluate("(v) => { document.getElementById('optRail').value = v; }", menu)
                began(page, f"?line=city&from={FROM}&time=12:00&trams=0{address}")
                st = page.evaluate("() => ({ drawn: window.weather.now, rail: String(window.ride.game.rail), mu: window.ride.game.muBase })")
                if st["drawn"] != drawn or st["rail"] != rail or st["mu"] != {"dry": 0.30, "wet": 0.17, "leaves": 0.15, "snow": 0.12}[rail]:
                    fails.append(f"{address or 'the menu'} with the rail {menu}: {st} (want {drawn} drawn, {rail} on the rail)")
            page.evaluate("() => { document.getElementById('optRail').value = 'auto'; }")
            print("the menu", flush=True)
            # the menu: what is hidden, what is shown
            rows = page.evaluate("() => Object.fromEntries(['optObst', 'optTemp', 'optWeather', 'optRail', 'optCars', 'optAuto'].map((id) => [id, !document.getElementById(id).closest('label').hidden]))")
            if rows != {"optObst": True, "optTemp": True, "optWeather": True, "optRail": True, "optCars": True, "optAuto": True}:
                fails.append(f"the menu's rows shown: {rows}")
            # Set: two cars from the menu, then auto
            page.evaluate("() => { window.runSeed = 1; }")
            for want, val in ((2, "2"), (1, "auto")):
                page.evaluate("(v) => { document.getElementById('optCars').value = v; }", val)
                fixed = "" if want == 2 else "&temp=summer"
                began(page, f"?line=city&from={FROM}&time=12:00&trams=0{fixed}")
                temp = page.evaluate("() => window.ride.game.climate.tout")
                if abs(temp - (9.41 if want == 2 else 30.41)) > 0.1:
                    fails.append(f"seeded noon ride {fixed or 'autumn'}: {temp} °C")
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
                page.evaluate("""() => {
                  document.getElementById('optAuto').checked = true;
                  document.getElementById('optWeather').value = 'rain';
                }""")
                began(page, f"?line=city&trip={trip['trip']}&day={trip['date']}")
                page.wait_for_function(READY, timeout=300000)
                pilot = page.evaluate("() => !!window.ride.pilot && window.ride.game.autopilot")
                print(f"run {trip['trip']} begun with Autopilot from the start: driven by the autopilot {pilot}", flush=True)
                if not pilot:
                    fails.append("a run begun with Autopilot from the start is not driven by the autopilot")
                if not page.evaluate("() => window.ride.game.muBase === 0.17 && window.ride.game.climate.tout === 19"):
                    fails.append("a run with the menu's rain and the forecast")
                # the run's record of its rail: changed on the way, asked for again, kept and continued
                page.evaluate("() => { document.getElementById('optWeather').value = 'dry'; window.runSeed = 1; }")
                run = f"?line=city&trip={trip['trip']}&day={trip['date']}&trams=0&traffic=off&weather=dry"
                began(page, run, still=True)
                way = page.evaluate(DRIVE, [5400, [[1500, "wet"], [3600, "snow"]]])
                began(page, f"{run}&rail={way['rail']}", still=True)
                again = page.evaluate(DRIVE, [5400, []])
                began(page, run, still=True)
                dry = page.evaluate(DRIVE, [5400, []])
                print(f"a run with its rail changed: {way}; asked for that record: {again}; dry: {dry}", flush=True)
                if again != way or way["rail"].count(":") != 2 or way["mu"][0] != 0.30 or way["mu"][-1] != 0.12 or dry["s"] == way["s"]:
                    fails.append(f"the run's rail by its record: {way} against {again} (dry {dry})")
                began(page, f"{run}&rail={way['rail']}", still=True)
                page.evaluate(DRIVE, [5400, []])
                kept = page.evaluate("""async (pick) => {
                  const rec = JSON.parse(JSON.stringify(window.cityPage.ride.record())), out = [rec.game.rail];
                  rec.game.railAsked = 'dry'; // (as a run asked for a dry rail, whose changes came on its way)
                  for (const v of pick) {
                    document.getElementById('optRail').value = v;
                    const R = await window.cityPage.begin(rec.url, { resume: { ...rec, same: true } });
                    out.push(String(R.game.rail));
                  }
                  document.getElementById('optRail').value = 'auto';
                  return [...out, Math.floor(rec.clock * 100) / 100];
                }""", ["auto", "leaves"])
                clock = kept.pop()
                if kept != [way["rail"], way["rail"], f"{way['rail']},{clock:.10g}:leaves"]:
                    fails.append(f"a run continued: its rail {kept} (kept {way['rail']} at {clock})")
                page.evaluate("() => { delete window.runSeed; }")
                began(page, run)
                pen = page.evaluate(PENALTY)
                print(f"climate penalties: {pen}", flush=True)
                if pen["empty"] or pen["normal"] or not (pen["cold"] > 0 and pen["hot"] > 0):
                    fails.append(f"passenger climate penalties: {pen}")
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print("city weather: each weather drawn as the line game's (sky, fog, far plane, rain, snow, materials, the tiles' "
          "objects); grip, the rail apart from the look and its record, heating, climate penalties and menu options: pass")


if __name__ == "__main__":
    main()
