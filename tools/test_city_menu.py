# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's menu over the city's page (#1202; src/cityMenu.js, src/cityDrive.js, src/runMenu.js):
python -P -E tools/test_city_menu.py
(tools/serve.py's handler on a free port; needs data/ with the city's files, data/tram.gtfs.zip and the line games').

- Opened with no line in the address: the city's page with the menu over the city, at a quiet stop on a device that
  kept no place; no data/lineN.* file asked for. The defaults (the user, 2026-12-11): the switches by radio, the
  detailed animated model and the T2R 6004 sounds, in the menu and in the ride behind it.
- The free ride from the menu: a start stop and its platform picked, Start says what it begins; the ride begins with no
  page loaded (a mark left on the page stays), the tram at the platform, the desk shown; still no line's file.
- "Back to menu": the menu over the ride with no page loaded, the ride paused and its tram where it stood, the world
  drawn behind at the idle rate (#149: a few draws a second).
- The words (#1413): the tab's title is the menu's, no line's; one performance test, the line games' second button
  hidden; the language changed in the menu changes the title and the touch buttons at once.
- The run picker (#1202, the user, 2026-12-11): by time, on today where a timetable covers it, the run leaving next by
  the device's clock picked by itself and begun at its first stop.
- A run from the run picker: picked, Start says which; begun at its fourth stop, picked under the list, with no page
  loaded: the run's own, its tram at that stop 20 s before its departure with its doors open and its boarding done,
  the stops before it passed and nothing scored (as the line game begins a shift).
- The keyboard: the menu's tabs by their arrows; a run picked in the list by the arrows and begun by Enter. A setting
  read by the next ride: the Controls tab's advanced controls drive its tram.
- The page opened again: the menu over the place the last ride left.
- A phone (touch): the start stop by a tap on the name found, Start by a tap; the touch buttons in the ride, gone under
  the menu.
- A gamepad: its Start pauses the ride and resumes it; under the menu its buttons drive nothing.
- The line games: each in the line list's legacy group; picking one loads its page with its menu, and a shift starts
  from it.
"""
import faulthandler
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

FROM = ("andel", "Anděl", "U1040Z1P")                 # a start stop typed, found, and its platform A
PHONE_FROM = ("malostranska", "Malostranská", "U360Z2P")
QUIET = "U554Z1P"                                     # Dědina A: src/cityDrive.js QUIET
LINE_FILE = re.compile(r"/data/line\d+\.")
MENU = "() => window.cityPage && window.ride && !document.getElementById('menu').classList.contains('hidden')"
PLAN = "() => window.freeRide && window.freeRide.plan"
PICKER = "() => window.runCards && document.getElementById('pickList').options.length > 0"
READY = "() => document.getElementById('loading').classList.contains('hidden')"
# the page as it stands: the menu, the desk, the ride, whether the page was loaded since the mark was left
STATE = """() => { const $ = (id) => document.getElementById(id), R = window.ride;
  return { menu: !$('menu').classList.contains('hidden'), shift: document.body.classList.contains('shift'), dash: !$('dash').classList.contains('hidden'),
    marked: window.__mark === 1, search: location.search, what: $('startWhat').textContent, start: !$('btnStart').disabled,
    touch: getComputedStyle($('touch')).display !== 'none', pause: $('pausePanel').classList.contains('show'),
    ride: R ? { from: R.opened.from, run: R.opened.run, at: R.opened.at, s: R.ride.s, paused: R.game.paused, mode: R.tram.eq.mode, doors: R.game.doorState } : null }; }"""
# the menu's defaults and the ride's (#1202): the radio's box and the ride's; the model picked and our tram's; the
# sounds picked and those our tram plays; the model's credit in About
DEFAULTS = """() => { const $ = (id) => document.getElementById(id), R = window.ride, credit = R.model.userData.vehicle;
  return { radio: $('optAutoSwitch').checked, irc: !!R.game.opts.autoIrc, model: $('optModel').value, vehicle: R.model.userData.vehicle,
    kind: R.model.userData.kind ?? null, sounds: $('optSounds').value, pack: R.audio.pack?.id ?? null,
    credit: !!credit && $('attrib').textContent.includes('SimonStrikesBack') && $('soundCredit').textContent.includes('Jan Tichavský') }; }"""
# the run picker's defaults (#1202): its order and day (today where a timetable covers it); the row picked and the one
# leaving next by the device's clock among the city's (the shortest wait, past 24:00 round to the morning); the start
# stop field. The picker read the clock before this does: the run picked may have left since, so it is the next one where
# it was at some second of the last minute (a run leaving that very second read as 86,399 s away, #735). at: seconds of
# the day in place of the clock's
NEXT = """(at) => { const $ = (id) => document.getElementById(id), P = window.cityPicker, d = new Date();
  let now = at ?? d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds(), today = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Prague' });
  const waitOf = (dep) => (((dep - now) % 86400) + 86400) % 86400;
  const picked = $('pickList').value === '' ? null : +$('pickList').value, clock = now;
  const soonest = () => { let next = null, wait = Infinity;
    P.shown.forEach(({ r, w }, k) => { const m = waitOf(r.dep); if (w.city && m < wait) { wait = m; next = k; } });
    return next; };
  let next = soonest();
  while (next !== picked && clock - now < 60) { now--; next = soonest(); }
  if (next !== picked) { now = clock; next = soonest(); }
  const first = Math.min(...P.day.trips.map((x) => waitOf(x[3]))), k = $('pickList').value === '' ? -1 : +$('pickList').value;
  return { mode: $('pickMode').value, day: $('pickDay').value, today, covered: [...$('pickDay').options].some((o) => o.value === today),
    picked, next, dep: k < 0 ? null : P.shown[k].r.dep, what: $('startWhat').textContent, from: $('pickFrom').value,
    calls: $('pickFrom').options.length, shown: !$('pickFromBox').hidden, wait: k < 0 ? null : waitOf(P.shown[k].r.dep), first,
    note: $('pickNote').textContent }; }"""
# the page's words (#1413): the tab's title and the menu's head, the performance tests offered, the touch buttons' labels
WORDS = """() => { const $ = (id) => document.getElementById(id);
  return { title: document.title, head: document.querySelector('[data-i18n="menu.title"]').textContent,
    tests: ['btnPerfTest', 'btnPerfRef'].filter((id) => !$(id).hidden),
    touch: ['tb.switch', 'tb.cutout'].map((l) => document.querySelector(`#touch button[data-l="${l}"]`)?.textContent) }; }"""
# a pad the test sets through window.pad({ buttons: {i: value} }) (tools/test_gamepad.py's)
PAD = """(() => {
  const state = { buttons: {}, axes: [0, 0, 0, 0] };
  const pad = () => ({ id: 'Test pad (STANDARD GAMEPAD)', index: 0, connected: true, mapping: 'standard', timestamp: performance.now(),
    axes: state.axes.slice(), buttons: Array.from({ length: 17 }, (_, i) => ({ value: state.buttons[i] || 0, pressed: (state.buttons[i] || 0) > 0.5, touched: !!state.buttons[i] })) });
  let on = false;
  navigator.getGamepads = () => [on ? pad() : null, null, null, null];
  window.pad = (s) => { Object.assign(state, s); if (!on) { on = true; const e = new Event('gamepadconnected'); e.gamepad = pad(); window.dispatchEvent(e); } };
})();"""
FRAMES = "new Promise((ok) => { let n = 0; const f = () => (++n >= 4 ? ok() : requestAnimationFrame(f)); requestAnimationFrame(f); })"


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    faulthandler.dump_traceback_later(1800, exit=True)
    need = ["tiles.json", "city.placement.json", "tram.gtfs.zip", "lines.json"]
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in need):
        print(f"no data/ {need}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    with open(os.path.join(serve.ROOT, "data", "lines.json"), encoding="utf-8") as f:
        lines = [x["line"] for x in json.load(f)]
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    server.handle_error = lambda *a: None  # (a page left while its files came: the line games' pages)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]

        def context(phone=False):
            size = {"width": 390, "height": 844} if phone else {"width": 1280, "height": 800}
            ctx = browser.new_context(viewport=size, is_mobile=phone, has_touch=phone, locale="en-GB")
            ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
            ctx.add_init_script(PAD)
            page = ctx.new_page()
            page.set_default_timeout(240000)
            page.errors, page.lineFiles = [], []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            page.on("request", lambda r: page.lineFiles.append(r.url) if LINE_FILE.search(r.url) else None)
            return ctx, page

        def state(page):
            return page.evaluate(STATE)

        def find(page, field, text):
            page.fill(f"#{field}", "")
            page.click(f"#{field}")
            page.type(f"#{field}", text)
            page.press(f"#{field}", "Enter")

        def to_menu(page):
            page.evaluate("() => { window.ride.paused = false; window.ride.game.paused = true; }")
            page.wait_for_function("() => document.getElementById('pausePanel').classList.contains('show')")
            page.click("#btnToMenu")
            page.wait_for_function(MENU)
            page.evaluate(FRAMES)  # (the ride's next frame hides its desk)

        # ---------------------------------------------------------------- the menu over the city, the free ride
        ctx, page = context()
        page.goto(f"{base}/?obstacles=off")
        page.wait_for_function(MENU)
        page.evaluate("() => { window.__mark = 1; }")
        s = state(page)
        check(not page.lineFiles, f"opened with no line in the address: no line's file asked for ({page.lineFiles[:3]})")
        check(s["menu"] and not s["shift"] and not s["dash"] and s["ride"] and s["ride"]["paused"] and (s["ride"]["from"] or {}).get("id") == QUIET,
              f"the menu over the city at a quiet stop (a device that kept no place), the desk hidden, the tram behind it waiting: {s}")
        d = page.evaluate(DEFAULTS)
        check(d == {"radio": True, "irc": True, "model": "t3h", "vehicle": "t3h", "kind": "rigged", "sounds": "jnd.t2r6004", "pack": "jnd.t2r6004", "credit": True},
              f"the defaults (the user, 2026-12-11): the radio, the detailed animated model, the T2R 6004 sounds, each in the menu and in the ride: {d}")
        words = {"en": page.evaluate(WORDS)}
        for lang in ("cs", "en"):
            page.select_option("#optLang", lang)
            words["again" if lang == "en" else lang] = page.evaluate(WORDS)
        en, cs = words["en"], words["cs"]
        check(all(w["title"] == w["head"] and "22" not in w["title"] for w in words.values()) and cs["title"] != en["title"],
              f"the tab's title is the menu's in both languages, no line's: {en['title']!r}, {cs['title']!r}")
        check(en["tests"] == ["btnPerfTest"], f"one performance test in the menu: {en['tests']}")
        check(all(cs["touch"]) and all(a != b for a, b in zip(cs["touch"], en["touch"])) and words["again"] == en,
              f"the touch buttons change with the language, with no page loaded: {en['touch']}, {cs['touch']}")
        page.wait_for_function(PICKER)
        page.wait_for_function("() => document.getElementById('pickList').value !== ''")
        n = page.evaluate(NEXT)
        check(n["mode"] == "hour" and (n["day"] == n["today"] or not n["covered"]),
              f"the run picker by time, on today where a timetable covers it: {n['mode']}, {n['day']} (today {n['today']}, covered {n['covered']})")
        check(n["picked"] == n["next"] and n["picked"] is not None and n["wait"] is not None and n["wait"] - n["first"] < 600
              and n["what"].startswith("Starts: run ") and n["from"] == "0" and n["calls"] >= 2 and n["shown"],
              f"the run leaving next by the device's clock picked, Start says it, begun at its first stop: {n}")
        late = [page.evaluate(NEXT, n["dep"] + s) for s in (1, 120)]  # (read a second after it left, and two minutes after)
        check(late[0]["picked"] == late[0]["next"] and late[1]["picked"] != late[1]["next"],
              f"this check takes a run that has just left for the one picked, not one long gone: {late}")
        page.wait_for_function(PLAN, timeout=60000)
        find(page, "freeFrom", FROM[0])
        page.select_option("#freeDir", FROM[2])
        s = state(page)
        check(s["start"] and FROM[1] in s["what"], f"the free ride picked, Start says it: {s['what']!r}")
        page.click("#btnStart")
        page.wait_for_function(f"() => window.ride && window.ride.opened.from && window.ride.opened.from.id === '{FROM[2]}'")
        page.wait_for_function(READY)
        s = state(page)
        check(s["marked"] and not s["menu"] and s["shift"] and s["dash"] and "from=" not in s["search"] and "line=city" in s["search"],
              f"Start: the ride at {FROM[1]} begun with no page loaded, the desk shown, the address without it (a reload opens the menu, #1261): {s}")
        # (driven a little, then "Back to menu"; 4 s on the lever, to 17 km/h: 6 s took it to 28 km/h through Anděl's 15 km/h
        # restriction, a derailment since #1257, whose end screen stands over the pause panel, #1261)
        page.evaluate("() => { const A = window.ride; A.paused = true; A.tram.eq.setLever(4); A.step(0.05, 80); A.tram.eq.setLever(-5); A.step(0.05, 200); }")
        check(not page.evaluate("window.ride.game.derailed"), "driven a little without derailing")
        before = state(page)["ride"]["s"]
        to_menu(page)
        s = state(page)
        d0 = page.evaluate("window.cityPage.draws")
        page.wait_for_timeout(2000)
        drawn = page.evaluate("window.cityPage.draws") - d0
        check(s["marked"] and s["menu"] and not s["dash"] and s["ride"]["paused"] and abs(s["ride"]["s"] - before) < 0.01 and before > 5,
              f"Back to menu: no page loaded, the ride paused behind the menu, its tram where it stood ({before:.1f} m on): {s}")
        check(2 <= drawn <= 14, f"the world drawn behind the menu at the idle rate: {drawn} draws in 2 s")
        kept = page.evaluate("JSON.parse(localStorage.getItem('tram.cityPlace'))")

        # ---------------------------------------------------------------- a run from the run picker
        page.wait_for_function(PICKER)
        page.select_option("#pickMode", "line")  # (by line and run: the run's number first in each row)
        lines37 = page.evaluate("[...document.getElementById('pickLine').options].map((o) => o.value)")
        if "37" in lines37:
            page.select_option("#pickLine", "37")
        options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text, o.disabled])")
        city = [o for o in options if "on the city's page" in o[1] and not o[2]]
        run, shown = city[5][1].split()[:2]
        page.select_option("#pickList", city[5][0])
        s = state(page)
        check(f"run {run}," in s["what"] and shown in s["what"], f"a run picked, Start says it: {s['what']!r} ({run} at {shown})")
        # (begun at its fourth stop: the field under the list, Start saying it)
        stops = page.evaluate("[...document.getElementById('pickFrom').options].map((o) => [o.value, o.text])")
        page.select_option("#pickFrom", stops[3][0])
        at, name = stops[3][1].split(" ", 1)
        s = state(page)
        check(stops[0][0] == "0" and f"from {name} at {at}" in s["what"], f"its fourth stop picked, Start says it: {s['what']!r} ({stops[:4]})")
        page.click("#btnStart")
        page.wait_for_function("() => window.ride && window.ride.opened.run")
        page.wait_for_function(READY)
        s = state(page)
        o = s["ride"]["run"]
        check(s["marked"] and not s["menu"] and f"{o['group']}/{o['number']}" == run and f"{o['dep'] // 3600 % 24:02d}:{o['dep'] // 60 % 60:02d}" == shown,
              f"Start: run {run} at {shown} begun with no page loaded: {o and {k: o[k] for k in ('group', 'number', 'dep', 'trip')}}")
        page.evaluate(FRAMES)
        b = page.evaluate("""() => { const R = window.ride, G = R.game, st = G.stops[G.nextStop];
          return { stop: R.opened.run.stop, next: st?.id ?? null, name: st?.name ?? null, time: R.time, skipped: G.stops.filter((x) => x.skipped).length,
            nextStop: G.nextStop, score: G.score, doors: G.doorState, arrived: !!st?.arrived, served: !!st?.served }; }""")
        dep = b["stop"]["dep"]
        check(b["stop"]["call"] == 3 and b["next"] == b["stop"]["id"] and b["name"] == name and dep is not None
              and f"{dep // 3600 % 24:02d}:{dep // 60 % 60:02d}" == at and dep - 25 <= b["time"] <= dep,
              f"begun at its fourth stop, {name} at {at}, 20 s before its departure (src/cityDrive.js LEAD): {b}")
        check(b["skipped"] == b["nextStop"] == 3 and b["arrived"] and b["served"] and b["doors"] == "open" and b["score"] == 0,
              f"as the line game begins a shift: the stops before it passed, it arrived at and boarded, its doors open, nothing scored: {b}")

        # ---------------------------------------------------------------- the keyboard; a setting read by the next ride
        to_menu(page)
        page.focus("#tabDrive")
        page.keyboard.press("ArrowRight")
        tab1 = page.evaluate("[menu.tab, document.activeElement.id]")
        page.keyboard.press("End")
        tab2 = page.evaluate("menu.tab")
        page.keyboard.press("ArrowRight")
        check(tab1 == ["gameplay", "tabGameplay"] and tab2 == "about" and page.evaluate("menu.tab") == "drive", f"the menu's tabs by the arrows: {tab1}, {tab2}")
        page.evaluate("menu.reveal('#optControls')")
        page.select_option("#optControls", "advanced")
        page.evaluate("menu.show('drive')")
        page.focus("#pickList")
        page.keyboard.press("Home")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowDown")
        k = page.evaluate("+document.getElementById('pickList').value")
        text = page.evaluate("(k) => document.getElementById('pickList').options[k].text", k)
        page.keyboard.press("Enter")
        page.wait_for_function("(run) => window.ride && window.ride.opened.run && `${window.ride.opened.run.group}/${window.ride.opened.run.number}` === run",
                               arg=text.split()[0])
        page.wait_for_function(READY)
        s = state(page)
        check(s["marked"] and not s["menu"] and s["ride"]["mode"] == "advanced",
              f"the arrows and Enter in the run list: {text.split()[0]} begun with no page loaded, in the advanced controls: {s['ride']['mode']}")
        check(not page.errors and not page.lineFiles, f"the page's errors {page.errors[:3]}, line files {page.lineFiles[:3]}")
        ctx.close()

        # ---------------------------------------------------------------- opened again: the place kept, a gamepad
        ctx, page = context()
        page.goto(f"{base}/?obstacles=off")
        page.evaluate(f"() => localStorage.setItem('tram.cityPlace', {json.dumps(json.dumps(kept))})")
        page.reload()
        page.wait_for_function(MENU)
        o = page.evaluate("() => { const o = window.ride.opened; return { edge: o.edge, off: o.off, dir: o.dir }; }")
        check(kept and o["edge"] == kept["edge"] and abs(o["off"] - kept["off"]) < 0.1 and o["dir"] == kept["dir"],
              f"opened again: the menu over the place the last ride left {kept}: {o}")
        page.evaluate("() => { window.__mark = 1; }")
        page.wait_for_function(PLAN, timeout=60000)
        find(page, "freeFrom", FROM[0])
        page.select_option("#freeDir", FROM[2])
        page.click("#btnStart")
        page.wait_for_function(f"() => window.ride && window.ride.opened.from && window.ride.opened.from.id === '{FROM[2]}'")
        page.wait_for_function(READY)
        pad = lambda **b: (page.evaluate(f"window.pad({json.dumps(b)})"), page.evaluate(FRAMES))  # noqa: E731
        pad(buttons={})
        pad(buttons={9: 1})
        pad(buttons={})
        p1 = state(page)["ride"]["paused"]
        pad(buttons={9: 1})
        pad(buttons={})
        p2 = state(page)["ride"]["paused"]
        check(p1 and not p2, f"the pad's Start pauses the ride and resumes it: {p1}, {p2}")
        to_menu(page)
        doors = state(page)["ride"]["doors"]
        pad(buttons={0: 1})
        pad(buttons={})
        s = state(page)
        check(s["menu"] and s["ride"]["doors"] == doors and s["marked"], f"under the menu the pad's A works no doors: {doors} → {s['ride']['doors']}")
        check(not page.errors, f"the page's errors {page.errors[:3]}")
        ctx.close()

        # ---------------------------------------------------------------- a phone
        ctx, page = context(phone=True)
        page.goto(f"{base}/?obstacles=off")
        page.wait_for_function(MENU)
        page.evaluate("() => { window.__mark = 1; }")
        page.wait_for_function(PLAN, timeout=60000)
        page.tap("#freeFrom")
        page.type("#freeFrom", PHONE_FROM[0])
        page.wait_for_function("() => document.getElementById('freeFromList').children.length > 0")
        page.tap("#freeFromList button")
        page.select_option("#freeDir", PHONE_FROM[2])
        page.tap("#btnStart")
        page.wait_for_function(f"() => window.ride && window.ride.opened.from && window.ride.opened.from.id === '{PHONE_FROM[2]}'")
        page.wait_for_function(READY)
        page.wait_for_timeout(500)
        s = state(page)
        check(s["marked"] and not s["menu"] and s["touch"], f"a phone: the stop tapped, Start tapped, the ride begun with no page loaded, the touch buttons shown: {s}")
        page.tap("#touch [data-k='p']")
        page.wait_for_function("() => document.getElementById('pausePanel').classList.contains('show')")
        page.tap("#btnToMenu")
        page.wait_for_function(MENU)
        page.wait_for_timeout(300)
        s = state(page)
        check(s["marked"] and s["menu"] and not s["touch"], f"a phone: II, Back to menu: the menu, the touch buttons gone: {s}")
        check(not page.errors, f"the phone's page errors {page.errors[:3]}")
        ctx.close()

        # ---------------------------------------------------------------- the line games
        ctx, page = context()
        page.goto(f"{base}/?obstacles=off")
        page.wait_for_function(MENU)
        legacy = page.evaluate("[...document.querySelectorAll('#selLine optgroup option')].map((o) => o.value)")
        check(legacy == lines, f"the line games in the legacy group: {legacy} (data/lines.json: {lines})")
        for k, line in enumerate(lines):
            if k:
                page.goto(f"{base}/?obstacles=off")
                page.wait_for_function(MENU)
            page.select_option("#selLine", line)
            page.wait_for_url(f"**line={line}**")
            page.wait_for_function(f"() => !document.getElementById('menu').classList.contains('hidden') && document.getElementById('menuLine').textContent === '{line}' && document.getElementById('selLine').value === '{line}'")
            files = [u for u in page.lineFiles if f"/data/line{line}." in u]
            last = k == len(lines) - 1
            if last:
                page.click("#btnStart")
                page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=120000)
            check(files and (not last or page.evaluate("String(window.game.data.line)") == line),
                  f"line {line}: picked in the menu, its page loaded with its menu{' and a shift started from it' if last else ''} ({len(files)} of its files)")
        check(not page.errors, f"the line games' page errors {page.errors[:3]}")
        ctx.close()
        browser.close()
    server.shutdown()
    print(f"{'FAIL' if fails else 'ok'}: {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
