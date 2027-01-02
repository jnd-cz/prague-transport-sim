# SPDX-License-Identifier: AGPL-3.0-or-later
"""The light of the day by the game's clock on the city's page (#1557): python -P -E tools/test_city_light.py [--shots DIR]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). Checks:
- src/sun.js by itself: sunrise, sunset and civil dusk of 24 December 2026 to the minute against Open-Meteo's (7:59,
  16:03) and the almanac's rule for the lamps (16:42), summer time, the noon height of midsummer; its light has no jump
  between two heights 0.05 degrees apart, from the full day's on;
- free rides at Palackého náměstí on 24 December (`&day=`, with no timetable read), the hours found from its sun: at
  noon every light, colour and the sun's way are those of `&light=day`, and no program has the night's code; with the
  sun low they lie between day and night, the lamps dark (16:10 among them); late in the evening (22:00) the lamps, their light on the street and
  the headlights burn and the sky's light is the lowest;
- the day a ride's look follows (src/season.js lookDay): the day asked for; today with none asked for and where the game's own
  first day stands in for today; a seeded ride's the timetable's;
- a page a program drives (`navigator.webdriver`) keeps the day's light in the evening too: the other pages here hide that flag,
  as a player's browser has none;
- a ride that crosses civil dusk: the lamps come up in it; a fresh page's first dusk: the lamps fetched and the night's
  programs made beside its frames;
- the stops' furniture as models (`gfx=stops`, src/stopModels.js) at night: the lights under the shelters' roofs are in the
  street's light, and by day none is;
- the Christmas lights on the lamps' masts (`gfx=lamps`, #1640) by day as after dark: on 6 January and in Advent they hang by
  Vozovna Žižkov, on 7 January and in July none does, with the lamps standing; nothing of them is fetched before a day of the season;
- the menu's Light: shown for the city, hidden for a line; night picked at noon, then day: the first picture's lights again,
  the lamps gone; the address goes before the menu; a seeded ride keeps the day's light at any hour.
--shots DIR: a picture of each hour there.
"""
import argparse
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import lamp_types  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
FROM = "U237Z7P"  # Palackého náměstí, platform I
SHELTERS = "U837Z1P"  # Vozovna Žižkov, IPR's shelters on both platforms
BEGIN = """async (u) => { const t0 = performance.now(), r = await Promise.race([cityPage.begin(u).then(() => 'ok'),
  new Promise((ok) => setTimeout(() => ok('timeout'), 120000))]); return r === 'ok' ? Math.round(performance.now() - t0) : r; }"""
READY = "() => window.cityPage?.ride && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"

SUN = """async () => {
  const { sunAt, lightAt, lampsAt, HORIZON, CIVIL, DAY } = await import('/src/sun.js'), out = {};
  const pass = (date, h, up) => { for (let t = up ? 0 : 43200; t < (up ? 43200 : 86400); t += 5) if ((sunAt(date, t).height < h) !== (sunAt(date, t + 5).height < h)) return t; };
  out.rise = pass('2026-12-24', HORIZON, true); out.set = pass('20261224', HORIZON, false); out.dusk = pass('2026-12-24', CIVIL, false);
  out.zones = ['2026-03-28', '2026-03-29', '2026-10-24', '2026-10-25'].map((d) => { let b = 0; for (let t = 36000; t < 54000; t += 60) if (sunAt(d, t).height > sunAt(d, b).height) b = t; return Math.round(b / 3600); });
  out.summer = sunAt('2026-06-21', 13 * 3600 + 240).height;
  out.wayAtSet = sunAt('2026-12-24', out.set).azimuth;
  out.full = [lightAt(DAY), lightAt(DAY + 20)];
  out.jump = 0;
  const flat = (h) => { const l = lightAt(h) ?? { ...lightAt(DAY - 1e-9) }; return [...l.sky, l.sun, l.hemi, ...l.hemiColour]; };
  for (let h = -15; h < DAY + 1; h += 0.05) { const a = flat(h), b = flat(h + 0.05); a.forEach((v, i) => { out.jump = Math.max(out.jump, Math.abs(v - b[i])); }); }
  out.lamps = [lampsAt(0), lampsAt(CIVIL + 0.01), lampsAt(CIVIL - 0.15), lampsAt(-7)];
  return out;
}"""
# the clock ('HH:MM') at which the sun of the ride's timetable day sinks past each height, its noon's height
HOURS = """async (heights) => { const { sunAt } = await import('/src/sun.js'), date = window.ride.daylight.facts().date, out = { date, noon: sunAt(date, 43200).height };
  for (const h of heights) for (let t = 43200; t < 90000; t += 60) if (sunAt(date, t).height < h) { out[h] = `${Math.floor(t / 3600)}:${String(Math.floor(t / 60) % 60).padStart(2, '0')}`; break; }
  return out; }"""
STATE = """() => { const W = window.weather, L = window.tileObjects.lamps, s = W.scene, a = (v) => v.toArray().map((x) => +x.toFixed(4));
  return { sky: s.background.getHexString(), fog: s.fog.color.getHexString(), sun: +W.sun.intensity.toFixed(4), hemi: +W.hemi.intensity.toFixed(4), sunColour: W.sun.color.getHexString(),
    hemiColour: W.hemi.color.getHexString(), from: a(W.sun.position.clone().normalize()), lamps: s.userData.lamps ?? 0, code: !!s.userData.nightCode,
    drawn: L ? { glow: L.level ? L.drawn.glow : 0, stand: [...L.meshes.values()].some((m) => m.visible) } : null, beam: window.ride.daylight?.facts().beam ?? 0, facts: window.ride.daylight?.facts() ?? null }; }"""
# the Christmas figures and the lamps of the tiles held
HUNG = """async () => { const FIGURES = %s, L = window.tileObjects.lamps, n = (t, k) => (t.by.get(k)?.m.length ?? 0) / 16, T = [...(L?.tiles.values() ?? [])];
  return { figures: T.reduce((s, t) => s + FIGURES.reduce((a, k) => a + n(t, k), 0), 0), lamps: T.reduce((s, t) => s + [...t.by.keys()].filter((k) => !FIGURES.includes(k)).reduce((a, k) => a + n(t, k), 0), 0) }; }""" % json.dumps(lamp_types.FIGURES)
LOOK_DAY = """async () => { const { lookDay } = await import('/src/season.js'), today = '2026-12-25', first = '2026-10-21', of = (o) => lookDay({ today, ...o });
  return [of({ day: first }), of({}), of({ asked: first, day: first, standIn: first }), of({ asked: first, day: first }), of({ asked: '2026-10-23', day: '2026-10-23', standIn: first }),
    of({ asked: '2026-12-28', day: first, standIn: first }), of({ asked: 'x', day: first, standIn: first }), of({ asked: first, day: first, standIn: first, fixed: true }), of({ day: first, fixed: true })]; }"""
TAKES = """async () => { const { MeshLambertMaterial } = await import('three'), { addCode, addsCode } = await import('/src/litMaterials.js');
  const a = new MeshLambertMaterial(), b = new MeshLambertMaterial(), was = addsCode(), keys = () => [a, b].map((m) => m.customProgramCacheKey().includes('|x'));
  const code = { key: () => 'x', patch: () => {} }, out = [];
  addCode(null); out.push(keys()); addCode(code, new Set([a])); out.push(keys()); addCode(code); out.push(keys()); addCode(was); return out.flat(); }"""
PLAYER = "Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false })"
LOOKS = ("sky", "fog", "sun", "hemi", "sunColour", "hemiColour", "from")


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shots", default="", help="a picture of each hour here")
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
    fails, ride = [], f"?line=city&from={FROM}&day=2026-12-24&trams=0&cars=0"

    def check(ok, what):
        if not ok:
            fails.append(what)

    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}", flush=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script(PLAYER)
            page.route("https://api.open-meteo.com/**", lambda route: route.fulfill(json={"hourly": {"temperature_2m": [19] * 48}}))
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def begin(url, shot=None, frames=1500):
                ms = page.evaluate(BEGIN, url)
                if ms == "timeout":
                    raise SystemExit(f"the ride {url} did not begin in 2 min")
                page.wait_for_function(READY, timeout=120000)
                page.evaluate("() => { window.ride.game.paused = false; }")
                page.wait_for_timeout(frames)
                st = page.evaluate(STATE)
                print(f"{url[len(ride):] or 'the menu'}: {st}", flush=True)
                if args.shots and shot:
                    page.screenshot(path=os.path.join(args.shots, f"city-light-{shot}.png"))
                return st

            # (no `light` here: a switch of the page's own address holds for every ride after it)
            page.goto(f"{base}&from={FROM}&trams=0&cars=0&time=12:00", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            sun = page.evaluate(SUN)
            print(f"the sun: {sun}", flush=True)
            for k, want in (("rise", 7 * 60 + 59), ("set", 16 * 60 + 3), ("dusk", 16 * 60 + 42)):
                check(abs(sun[k] / 60 - want) <= 1.5, f"{k} on 24 December at {sun[k] / 3600:.3f} h, not {want // 60}:{want % 60:02d}")
            check(sun["zones"] == [12, 13, 13, 12], f"noon by the clock round the changes of the hour: {sun['zones']}")
            check(abs(sun["summer"] - 63.36) < 0.1, f"midsummer's noon {sun['summer']} degrees")
            check(225 < sun["wayAtSet"] < 235, f"the December sun sets at {sun['wayAtSet']} degrees")
            check(sun["full"] == [None, None] and sun["jump"] < 0.02, f"the light by the sun's height: full day {sun['full']}, a jump of {sun['jump']}")
            check(sun["lamps"][:2] == [0, 0] and 0.4 < sun["lamps"][2] < 0.6 and sun["lamps"][3] == 1, f"the lamps by the sun's height: {sun['lamps']}")

            shown = page.evaluate(LOOK_DAY)
            print(f"the look's day: {shown}", flush=True)
            check(shown == ["2026-12-25"] * 3 + ["2026-10-21", "2026-10-23", "2026-12-28", "2026-12-25", "2026-10-21", "2026-10-21"], f"the day a ride's look follows: {shown}")
            takes = page.evaluate(TAKES)
            check(takes == [False, False, True, False, True, True], f"the materials that take the night's code: {takes}")
            day = begin(f"{ride}&time=12:00&light=day", "day-fixed")
            noon = begin(f"{ride}&time=12:00", "noon")
            facts = noon["facts"] or {}
            check(day["facts"] is None and facts.get("mode") == "auto" and facts.get("date") == "2026-12-24", f"the rides' light: {day['facts']}, {facts}")
            check(all(day[k] == noon[k] for k in LOOKS), f"noon by the clock is not the day's light: {noon} against {day}")
            check(not noon["code"] and not noon["lamps"] and not noon["drawn"], f"at noon the night's code or lamps are there: {noon}")
            at = page.evaluate(HOURS, [3, -4, -5.9, -20])
            print(f"the hours: {at}", flush=True)

            dusk = begin(f"{ride}&time={at['3']}", "low-sun")
            late = begin(f"{ride}&time={at['-4']}", "dusk")
            blue = begin(f"{ride}&time=16:10", "1610")
            night = begin(f"{ride}&time=22:00", "night", 3000)
            fall = [x["hemi"] for x in (day, dusk, blue, late, night)]
            check(fall == sorted(set(fall), reverse=True) and day["sun"] > dusk["sun"] > blue["sun"], f"the light falls: hemi {fall}, sun {[x['sun'] for x in (day, dusk, blue)]}")
            check(dusk["from"] != day["from"] and dusk["sky"] != day["sky"] and dusk["sky"] == dusk["fog"], f"a low sun: {dusk}")
            check(not any(x["lamps"] for x in (dusk, blue, late)), "the lamps burn before civil dusk")
            check(late["code"] and late["drawn"]["stand"] and not late["drawn"]["glow"] and 0 < late["beam"] < night["beam"], f"16:28: the lamps stand unlit, our headlights begin to show: {late}")
            check(not any(x["beam"] for x in (day, noon, dusk, blue)), "our headlights show by day")
            check(night["lamps"] == 1 and night["code"] and night["hemi"] <= 0.4 and night["drawn"] and night["drawn"]["glow"] > 20 and night["drawn"]["stand"],
                  f"the night: {night}")

            # with the game's timetable read (the page's own `trams=0` would hold): no day asked for, then its first day as the menu's picker writes it
            now = "async () => (await import('/src/runCards.js')).pragueToday()"
            for more in ("", "&day=2026-10-21"):
                was = page.evaluate(now)
                begin(f"?line=city&from={FROM}&trams=1&cars=0&time=12:00{more}", None, 200)
                got = page.evaluate("() => ({ look: window.ride.lookDay, light: window.ride.daylight?.facts().date, trams: !!window.ride.trams })")
                print(f"the look's day{more}: {got}", flush=True)
                check(got["trams"] and got["look"] == got["light"] and got["light"] in (was, page.evaluate(now)), f"the timetable's trams{more}: {got}")

            # over civil dusk: from just before it, the clock moved on by the ride's own steps
            begin(f"{ride}&time={at['-5.9']}", None, 500)
            page.wait_for_function("() => window.ride.daylight.facts().ahead", timeout=60000)
            before = page.evaluate(STATE)
            page.evaluate("() => { const A = window.ride; A.paused = true; A.step(1 / 30, 30 * 240); A.paused = false; }")
            page.wait_for_timeout(1000)
            after = page.evaluate(STATE)
            print(f"over dusk: {before['lamps']} then {after['lamps']}, {after['facts']}", flush=True)
            check(before["lamps"] < 1 and after["lamps"] == 1 and after["drawn"]["glow"] > 20, f"over civil dusk: {before} then {after}")

            # the menu
            pick = "(v) => { document.getElementById('optLight').value = v; }"
            page.evaluate(pick, "night")
            st = begin(f"{ride}&time=12:00", "menu-night")
            check(st["lamps"] == 1 and st["facts"]["mode"] == "night" and all(st[k] == night[k] for k in LOOKS), f"night from the menu at noon: {st}")
            st = begin(f"{ride}&time=12:00&light=day")
            check(all(st[k] == day[k] for k in LOOKS) and not st["lamps"] and not (st["drawn"] or {}).get("stand") and not st["beam"], f"the address's day over the menu's night: {st}")
            page.evaluate(pick, "auto")
            page.evaluate("() => { window.runSeed = 1; }")
            st = begin(f"{ride}&time={at['-20']}")
            check(st["facts"] is None and all(st[k] == day[k] for k in LOOKS), f"a seeded ride late in the evening: {st}")
            check(not errors, f"page errors: {errors[:3]}")
            # a page's first dusk: the lamps fetched and the night's programs made beside the frames, the picture's lights as before
            page.goto(f"{base}&from={FROM}&trams=0&cars=0&time=12:00", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            begin(f"{ride}&time=16:12", None, 500)
            page.evaluate("() => { const A = window.ride; A.paused = true; A.step(1 / 30, 30 * 60); A.paused = false; }")
            page.wait_for_function("() => window.ride.daylight.facts().ahead", timeout=60000)
            first = page.evaluate(STATE)
            print(f"the first dusk: {first}", flush=True)
            check(first["code"] and first["facts"]["ahead"]["beside"] and first["facts"]["ahead"]["programs"] > 20 and not first["lamps"], f"a page's first dusk: {first}")
            # the shelters' lights
            page.goto(f"{base}&from={SHELTERS}&trams=0&cars=0&time=12:00&gfx=stops", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            roofs = "() => ({ held: [...window.tileObjects.roofs.values()].flat().length, cast: window.tileObjects.lamps?.drawn?.roofs ?? 0 })"
            under = [page.evaluate(roofs)]
            for light in ("night", "day"):
                begin(f"{ride.replace(FROM, SHELTERS)}&time=12:00&light={light}", f"shelters-{light}", 2000)
                under.append(page.evaluate(roofs))
            print(f"the lights under the shelters' roofs, noon, night, day: {under}", flush=True)
            check(all(u["held"] >= 2 for u in under) and [bool(u["cast"]) for u in under] == [False, True, False], f"the lights under the shelters' roofs: {under}")
            check(not errors, f"page errors: {errors[:3]}")
            # the Christmas lights by the ride's day (src/season.js), the lamps standing by day: one page through the season's end
            asked = []
            page.on("request", lambda r: asked.append(r.url))
            page.goto(f"{base}&from={SHELTERS}&day=2027-01-07&trams=0&cars=0&time=12:00&gfx=lamps", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            hung, season = [[page.evaluate(HUNG), any(u.endswith("/xmasModels.js") for u in asked)]], ride.replace(FROM, SHELTERS)
            for day_, time in (("2027-01-06", "12:00"), ("2027-01-07", "12:00"), ("2026-11-29", "12:00"), ("2026-07-01", "12:00"), ("2027-01-06", "22:00"), ("2027-01-07", "22:00")):
                begin(f"{season.replace('2026-12-24', day_)}&time={time}", f"figures-{day_}-{time[:2]}", 500)
                hung.append([page.evaluate(HUNG), page.evaluate("() => window.ride.lookDay")])
            print(f"the Christmas lights, 7 January, then 6 and 7 January, Advent, July at noon, 6 and 7 January at 22:00: {hung}", flush=True)
            check(not hung[0][1] and [h[1] for h in hung[1:]] == ["2027-01-06", "2027-01-07", "2026-11-29", "2026-07-01", "2027-01-06", "2027-01-07"], f"the days, and nothing fetched before the season: {hung}")
            check(all(h[0]["lamps"] > 20 for h in hung) and [h[0]["figures"] >= 2 for h in hung] == [False, True, False, True, False, True, False] and not any(hung[i][0]["figures"] for i in (0, 2, 4, 6)),
                  f"the Christmas lights by the day: {hung}")
            check(not errors, f"page errors: {errors[:3]}")
            # a page driven by a program, the flag left as it is
            test = browser.new_page(viewport={"width": 1280, "height": 720})
            test.goto(f"{base}&from={FROM}&day=2026-12-24&trams=0&cars=0&time=22:00", timeout=300000)
            test.wait_for_function(READY, timeout=300000)
            st = test.evaluate(STATE)
            print(f"a page test's evening: {st}", flush=True)
            check(st["facts"] is None and not st["code"] and all(st[k] == day[k] for k in LOOKS), f"a page test's evening is not the day's light: {st}")
            test.close()
            # (last: a line picked in the menu opens its own page)
            rows = page.evaluate("""() => { const L = document.getElementById('selLine'), row = document.getElementById('optLight').closest('label'), out = [[L.value, !row.hidden]];
              L.value = '17'; L.dispatchEvent(new Event('change')); out.push([L.value, !row.hidden]); return out; }""")
            print(f"the menu's Light shown: {rows}", flush=True)
            check(rows == [["city", True], ["17", False]], f"the menu's Light shown: {rows}")
            browser.close()
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
