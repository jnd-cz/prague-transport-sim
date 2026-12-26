# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first screen of the city's page and its two rides (#1450; src/welcome.js, src/platformRide.js, src/rideStrip.js,
src/cityDrive.js): python -P -E tools/test_welcome.py [--shots DIR] [--whole] (tools/serve.py's handler on a free port;
needs data/ with the city's tiles, data/city.placement.json and data/city.stops.json).

- An automated browser (navigator.webdriver, as every page test's) opens on the menu with no first screen, the two
  rides' buttons on its Drive tab.
- A person's empty browser, Czech: the first screen over the menu with its three choices, the rides' stops named from
  the build's data; English and back by its language buttons; loaded again before a choice, it is there again.
  "Drive a shift" closes it onto the menu and keeps the choice (`tram.welcome`); loaded again, the menu opens with no
  first screen. The menu's First drive begins line 17's stretch: the player's, no points, no timetable, no strip.
- The lesson (src/lesson.js) played by a script of inputs to its end: one prompt at a time with its keys from
  src/keys.js; the door key alone passes nothing, the doors shut do; moving, coasting (40 m rolled), braking, then "drive on"; on to
  Výtoň on the autopilot with its hand off the doors, the first signal, the first facing switch and the first lower
  limit explained as they come (a road car in the way too: the script's cases), the first two's chips left out; "stop at the platform" only within a gentle braking's
  reach; standing at the platform, the doors open, the passengers boarded, the doors closed and away: finished, kept
  in `tram.welcome`, its end said where the prompt stood. Begun again and skipped it stays finished. In an automated browser Skip at
  the first prompt leaves the player driving and keeps `skipped`. The Controls tab folds the keys beyond the basic ones.
  The lesson begins with the boarding done. A prompt names the
  control of the device (src/controlName.js): on a phone with the touch buttons, theirs, and it stands clear of them.
- A person's browser with kept settings, English: the first screen all the same. "Take a ride" begins line 22 from
  Národní divadlo to Pohořelec by its platforms: on the autopilot in the outside view, no points shown, no stop with a
  departure, the strip naming the two things to try with the keys of src/keys.js (a key changed in the table changes the
  strip and the autopilot's message). On the autopilot to its first stop and away: served, nothing waited for. The
  strip's buttons change the view and take over: the player's then, points from there, the strip gone; kept so, Continue
  does not hand it back to the autopilot. Until the takeover the desk is away and the view is the V
  key's own. The timetable's trams round both rides are a Sunday's. Loaded again: no first screen; Reset in the Data tab brings it back.
- `--whole`: both rides on the autopilot from end to end, with the timetable's trams and the traffic (seed 1): the run
  ends at its last stop, every stop served, no signal passed at stop, no derailment, the route not left, no fault said
  (a notice, as of a switch another tram holds, is printed); each ride's time and its stands away from a stop printed.

- The review's cases of 2026-12-24: the lesson as a pure script (a missed stop taught at the next one and ended with
  the run, a tram standing under "let it roll" asked to set off, braked to a stand counted as braked, the ending
  aspect explained as go); "Take a ride" leaves its first stop with those who waited aboard; a first-screen choice
  over a kept run with points begins at once and leaves that run kept, Continue still offering it; "Autopilot from the start" leaves First drive the
  player's; a stop kept before the takeover is the player's after it; the menu's language follows the first
  screen's; Tab stays within the first screen; on a phone the pause button stays while the ride is watched.

`--shots DIR`: pictures of the first screen and of two lesson steps in both languages, and of the ride's start."""
import datetime
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

NEEDS = ["tiles.json", "city.placement.json", "city.stops.json", "city.speeds.json", "tram.gtfs.zip"]
STEP = 0.05
RIDE_STOPS = ["Národní divadlo", "Újezd", "Tyršův dům", "Malostranské náměstí", "Malostranská", "Královský letohrádek", "Pražský hrad", "Brusnice", "Pohořelec"]
DRIVE_STOPS = ["Podolská vodárna", "Výtoň", "Palackého náměstí"]
PERSON = "Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false });"  # (not an automated browser's)
# (settings kept from before the first screen was made: set once, a choice made later stays)
KEPT = """try { if (!localStorage.getItem('test.seeded')) { localStorage.setItem('test.seeded', '1'); localStorage.setItem('tram.lang', 'en');
  localStorage.setItem('tram.settings', JSON.stringify({ values: { optControls: 'arcade', optAssist: true }, trafficAuto: 1 })); } } catch {}"""
MENU = "() => window.cityPage && window.ride && !document.getElementById('menu').classList.contains('hidden')"
READY = "() => document.getElementById('loading').classList.contains('hidden')"
FRAMES = "new Promise((ok) => { let n = 0; const f = () => (++n >= 4 ? ok() : requestAnimationFrame(f)); requestAnimationFrame(f); })"
SCREEN = """() => { const w = document.getElementById('welcome'), q = (s) => [...(w ? w.querySelectorAll(s) : [])];
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem('tram.welcome') || 'null'); } catch {}
  return { shown: !!w, page: window.cityPage.welcome.shown, menu: !document.getElementById('menu').classList.contains('hidden'),
    title: w ? w.querySelector('h1').textContent : null, lang: document.documentElement.lang, keptLang: localStorage.getItem('tram.lang'),
    choices: q('.choices button').map((b) => [b.id, b.querySelector('b').textContent, b.querySelector('span').textContent]),
    pressed: q('.langs button[aria-pressed=true]').map((b) => b.lang), markup: q('.choices button span').some((e) => e.children.length > 0),
    kept, entries: ['btnFirstDrive', 'btnTakeRide'].map((id) => { const b = document.getElementById(id); return b ? [b.textContent, b.title, b.disabled] : null; }),
    search: location.search, optLang: document.getElementById('optLang').value,
    focusIn: !!w && w.contains(document.activeElement), start: document.getElementById('startWhat').textContent,
    startBad: document.getElementById('startWhat').classList.contains('bad') }; }"""
# a kept run with points from before the first screen was made (src/cityDrive.js KEPT), set once
KEPT_RUN = """try { if (!localStorage.getItem('test.run')) { localStorage.setItem('test.run', '1'); localStorage.setItem('tram.cityPlace', JSON.stringify({
  id: 'kept', kind: 'run', url: '?line=city&trip=none', saved: Date.now(), label: { run: '9/3', line: '9', head: 'Sídliště Řepy', k: 1, n: 4, stop: 'Anděl', dep: 36000, score: 120 } })); } } catch {}"""
# the lesson's script alone (src/lesson.js), fed readings: [what is shown after each case]
PURE = """async () => { const { Lesson } = await import('/src/lesson.js');
  const R = (o) => ({ onRun: true, ended: false, doors: 'closed', v: 8, s: 0, command: 1, stop: null, signal: null, sw: null, limit: null, car: null, ...o });
  const st = (n, dist, o = {}) => ({ n, name: 'S' + n, dist, at: false, served: false, boarded: false, ...o });
  const seen = (L) => { const p = L.prompt; return p ? [p.id, p.vars.stop, p.text] : [L.state]; };
  // to the step `to` ('coast', 'brake', 'on') on the way to stop 1, 300 m on
  const upTo = (to) => { const L = new Lesson();
    L.step(R({ doors: 'open', v: 0, command: 0, stop: st(0, 0, { at: true, served: true }) }));
    L.step(R({ s: 10, v: 3, stop: st(1, 290) }));
    if (to === 'coast') return L;
    for (let x = 10; x <= 60; x += 5) L.step(R({ s: x, v: 5, command: 0, stop: st(1, 300 - x) }));
    if (to === 'brake') return L;
    for (let x = 60; x <= 75; x += 5) L.step(R({ s: x, v: 4, command: -1, stop: st(1, 300 - x) }));
    return L; };
  const out = {};
  let L = upTo('on');
  out.before = seen(L);
  L.step(R({ s: 320, v: 4, command: -1, stop: st(2, 400) })); // (stop 1 missed: the game's next is stop 2)
  out.missed = seen(L);
  L.step(R({ s: 720, v: 0, command: -1, stop: st(2, 0, { at: true }) }));
  out.at = seen(L);
  L.step(R({ s: 720, v: 0, command: 0, doors: 'open', stop: st(2, 0, { at: true, served: true }) }));
  out.open = seen(L);
  L.step(R({ onRun: false, ended: true, v: 0, command: 0, doors: 'open' }));
  out.end = seen(L);
  L = upTo('on'); L.step(R({ onRun: false, v: 0 })); out.left = seen(L);
  L = upTo('coast'); out.coast = seen(L); L.step(R({ s: 14, v: 0, command: 0, stop: st(1, 286) })); out.stood = seen(L);
  L = upTo('brake'); out.brake = seen(L); L.step(R({ s: 63, v: 0.1, command: -1, stop: st(1, 237) })); out.braked = seen(L);
  L = upTo('coast'); L.step(R({ s: 15, v: 5, command: 0, stop: st(1, 285), signal: { id: 'a', dist: 100, state: 'warn' } })); out.warn = seen(L);
  // (the stop asked for only within a gentle braking's reach at the speed driven; standing short of it: on again)
  const { stopNear } = await import('/src/lesson.js');
  out.reach = [stopNear(8, 63), stopNear(8, 64), stopNear(4, 31), stopNear(4, 32), stopNear(0, 15), stopNear(0, 16)];
  L = upTo('on'); L.step(R({ s: 200, v: 8, command: 1, stop: st(1, 100) })); out.far = seen(L);
  L.step(R({ s: 240, v: 8, command: 1, stop: st(1, 60) })); out.near = seen(L);
  L.step(R({ s: 280, v: 0, command: 0, stop: st(1, 20) })); out.short = seen(L);
  L.step(R({ s: 280, v: 0, command: 0, stop: st(1, 20) })); out.shortStill = seen(L);
  L.step(R({ s: 290, v: 2, command: 1, stop: st(1, 10) })); out.again = seen(L);
  L.step(R({ s: 295, v: 0, command: -1, stop: st(1, 5) })); out.held = seen(L);
  // (the first lower limit: explained once in the step's place, with its speed, until it is passed)
  L = upTo('coast'); L.step(R({ s: 15, v: 5, command: 0, stop: st(1, 285), limit: { id: 30, dist: 100, v: 30 } })); out.limit = [...seen(L), L.prompt.vars.v, L.prompt.keys];
  L.step(R({ s: 20, v: 5, command: 0, stop: st(1, 280) })); out.limitPast = seen(L);
  L.step(R({ s: 25, v: 5, command: 0, stop: st(1, 275), limit: { id: 20, dist: 90, v: 20 } })); out.limitNext = seen(L);
  // (a road car in the tram's way: warned of once, while one is ahead, for 80 m of driving at most, not at the stop)
  const car = (dist, how = 'on') => ({ id: 'car', dist, how });
  L = upTo('coast'); L.step(R({ s: 15, v: 5, command: 0, stop: st(1, 285), car: car(110) })); out.car = [...seen(L), L.prompt.keys];
  L.step(R({ s: 90, v: 5, command: 0, stop: st(1, 210), car: car(60) })); out.carOn = seen(L);
  L.step(R({ s: 96, v: 5, command: 0, stop: st(1, 204), car: car(60) })); out.carLong = seen(L);
  L.step(R({ s: 100, v: 5, command: 0, stop: st(1, 200), car: car(40, 'cross') })); out.carOnce = seen(L);
  L = upTo('coast'); L.step(R({ s: 15, v: 5, command: 0, stop: st(1, 285), car: car(110, 'cross') })); L.step(R({ s: 20, v: 5, command: 0, stop: st(1, 280) })); out.carGone = seen(L);
  L = upTo('coast'); L.step(R({ s: 15, v: 5, command: 0, stop: st(1, 30), car: car(60) })); out.carPast = seen(L);
  return out; }"""
RIDE = """async () => { const A = window.ride, G = A.game, $ = (id) => document.getElementById(id), strip = $('rideStrip');
  const { keyOf } = await import('/src/keys.js');
  return { run: A.opened.run, from: A.opened.from, pilot: !!A.pilot, chase: A.view.chase, taken: A.taken, scoring: G.scoring, obstacles: !!A.obstacles, score: G.score,
    scoreShown: getComputedStyle($('score')).display !== 'none', onRun: G.onRun, clock: G.clock, doors: G.doorState, v: A.tram.v,
    stops: G.stops.map((st) => [st.name, st.sched, !!st.served, !!st.done]), next: G.nextStop, penalties: G.penalties, log: G.log,
    strip: strip.hidden ? null : { text: strip.firstChild.textContent, buttons: [...strip.querySelectorAll('button')].map((b) => [b.dataset.action, b.querySelector('kbd').textContent, b.lastChild.textContent, b.classList.contains('done')]) },
    keys: { view: keyOf('view'), autopilot: keyOf('autopilot') }, dev: $('clock').querySelector('.dev').textContent.trim(), said: G.messages.map((m) => m.text), line: $('line').textContent,
    menu: !$('menu').classList.contains('hidden'), search: location.search, trams: !!A.trams, mode: A.tram.eq.mode }; }"""
# the lesson's prompt and what the desk says beside it
LESSON = """async () => { const A = window.ride, G = A.game, $ = (id) => document.getElementById(id), p = $('lessonPrompt');
  const { keyOf } = await import('/src/keys.js');
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem('tram.welcome') || 'null'); } catch {}
  return { shown: !p.hidden, step: p.hidden ? null : p.dataset.step ?? null, n: p.querySelector('.n')?.textContent ?? null, text: p.querySelector('.what')?.firstChild?.textContent ?? null, whole: p.querySelector('.what')?.textContent ?? null,
    keys: [...p.querySelectorAll('kbd')].map((k) => k.textContent), skip: p.querySelector('button')?.textContent ?? null, on: !!A.lesson,
    chips: [...$('assist').children].map((c) => c.textContent), said: G.messages.map((m) => m.text), doors: G.doorState, v: A.tram.v, s: A.ride.s,
    mode: A.tram.eq.mode, pilot: !!A.pilot, scoring: G.scoring, waiting: G.stops[G.nextStop]?.waiting ?? null, aboard: A.tram.passengers,
    touch: document.body.classList.contains('touch'), penalties: G.penalties, onRun: G.onRun, kept, next: G.stops[G.nextStop]?.name ?? null,
    key: { doors: keyOf('doors'), drive: keyOf('drive'), brake: keyOf('brake'), neutral: keyOf('neutral') } }; }"""
# the game stepped until the lesson shows step `want` (or has ended: 'end'), `max` steps at most
UNTIL = """([want, max]) => { const A = window.ride, p = document.getElementById('lessonPrompt');
  A.paused = true;
  let i = 0;
  const seen = (window.lessonSeen ??= []);
  for (; i < max && (want === 'end' ? !!A.lesson : !!A.lesson && p.dataset.step !== want); i++) {
    A.step(%s);
    const st = A.game.stops[A.game.nextStop];
    if (p.dataset.step && seen.at(-1)?.[0] !== p.dataset.step) seen.push([p.dataset.step, st ? st.target - A.ride.s : null, A.tram.v, p.querySelector('.what').textContent]);
  }
  return i; }""" % STEP
# on the autopilot until `until` holds, or `max` steps (the page's policy allows no eval: the conditions by name)
DRIVE = """([until, max]) => { const A = window.ride, G = A.game;
  A.paused = true;
  const done = { away: () => A.tram.v > 1, served: () => G.stops[1].served, left: () => G.stops[1].done, ended: () => G.ended || G.derailed || !G.onRun }[until];
  let i = 0;
  for (; i < max && !done(); i++) A.step(%s);
  return i; }""" % STEP
# a ride on the autopilot from end to end: what it met, and where it stood longest away from a stop
WHOLE = """async ([url, max]) => {
  window.runSeed = 1;
  if (!await window.cityPage.begin(url)) throw Error('the ride did not start');
  const A = window.ride, G = A.game, R = A.ride;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  const t0 = G.clock, said = new Set(), warned = new Set(), stands = [];
  let stand = null, i = 0, vmax = 0;
  for (; i < max && !G.ended && !G.derailed && G.onRun; i++) {
    A.step(%s);
    for (const m of G.messages) if (m.kind === 'bad') said.add(m.text); else if (m.kind === 'warn') warned.add(m.text);
    vmax = Math.max(vmax, A.tram.v);
    const st = G.stops[G.nextStop], atStop = st && Math.abs(st.target - R.s) < 30;
    if (Math.abs(A.tram.v) < 0.05 && !atStop) {
      stand ??= { s: Math.round(R.s), t: 0, why: A.pilot?.stopWhy ?? null, before: st?.name ?? null };
      stand.t += %s;
    } else if (stand) { if (stand.t > 5) stands.push(stand); stand = null; }
  }
  stands.sort((a, b) => b.t - a.t);
  return { steps: i, time: G.clock - t0, km: R.line.rec.length / 1000, ended: G.ended, derailed: G.derailed, onRun: G.onRun, left: R.left,
    stops: G.log.map((x) => [x.name, x.missed ? 'missed' : x.skipped ? 'skipped' : 'served']), n: R.line.rec.stops.length,
    passed: G.signalsPassed.length, said: [...said], warned: [...warned], stands: stands.slice(0, 6), vmax: vmax * 3.6, pilot: !!A.pilot, switches: R.line.rec.edges.length };
}""" % (STEP, STEP)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def sunday(day):
    """Whether `day` (YYYY-MM-DD, or None) is a Sunday."""
    return bool(day) and datetime.date.fromisoformat(day).weekday() == 6


def main():
    faulthandler.dump_traceback_later(2400, exit=True)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # (the stops' names, on a console of another code page)
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print(f"no data/ {NEEDS}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    if shots:
        os.makedirs(shots, exist_ok=True)
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    server.handle_error = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        errors = []

        def context(locale, *scripts):
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale=locale)
            for s in scripts:
                ctx.add_init_script(s)
            page = ctx.new_page()
            page.set_default_timeout(240000)
            page.on("pageerror", lambda e: (errors.append(str(e)), print(f"note: page error: {e}", flush=True)))
            return ctx, page

        def shot(page, name):
            if shots:
                page.screenshot(path=os.path.join(shots, name), type="jpeg", quality=80)

        def opened(page):
            page.goto(f"{base}/")
            page.wait_for_function(MENU)
            page.wait_for_function(READY)
            return page.evaluate(SCREEN)

        # ---------------------------------------------------------------- an automated browser: the menu, as before
        ctx, page = context("cs-CZ")
        s = opened(page)
        check(not s["shown"] and not s["page"] and s["menu"] and s["kept"] is None, f"an automated browser opens on the menu, no first screen, nothing kept: {s['shown']}, {s['kept']}")
        check(s["entries"] == [["První jízda", s["entries"][0][1], False], ["Projížďka", s["entries"][1][1], False]],
              f"the menu's Drive tab has First drive and Take a ride: {s['entries']}")
        page.wait_for_function("() => document.getElementById('btnTakeRide').title.includes('→')")
        s = page.evaluate(SCREEN)
        check("Podolská vodárna → Palackého náměstí" in s["entries"][0][1] and "Národní divadlo → Pohořelec" in s["entries"][1][1], f"their tips name the stops from the build's data: {s['entries']}")
        # (the Controls tab: the basic keys first, the others folded under them, F1 of #1469 among those)
        k = page.evaluate("""() => { window.menu.show('controls'); const L = document.getElementById('keyList'), m = document.getElementById('keyMore');
          const out = { basic: [...L.children].filter((e) => e.tagName === 'KBD').length, more: m.querySelectorAll('kbd').length, open: m.open, summary: m.querySelector('summary').textContent };
          window.menu.show('drive'); return out; }""")
        check(k["basic"] == 11 and k["more"] == 21 and not k["open"] and "topení" in k["summary"], f"the controls list shows the basic keys first and folds the others away: {k}")
        # (the lesson's script alone: the cases no drive of the page reaches)
        u = page.evaluate(PURE)
        check(u["before"][:2] == ["on", "S1"] and u["missed"][:2] == ["on", "S2"] and u["at"][0] == "open" and u["open"][0] == "board" and u["end"] == ["finished"],
              f"the lesson's stop missed: taught at the next one, ended with the run at its last stop: {u['before'][:2]}, {u['missed'][:2]}, {u['at'][0]}, {u['open'][0]}, {u['end']}")
        check(u["left"] == ["off"], f"the run left before the stop's doors: nothing kept: {u['left']}")
        check(u["coast"][0] == "coast" and u["stood"][0] == "move" and u["brake"][0] == "brake" and u["braked"][0] == "on",
              f"standing under \"let it roll\": asked to set off again; braked to a stand: on to the stop: {u['stood'][0]}, {u['braked'][0]}")
        check(u["warn"][0] == "signal" and u["warn"][2] == "lesson.signal.go", f"the ending aspect is not called a lying bar: {u['warn']}")
        check(u["reach"] == [True, False, True, False, True, False] and u["far"][0] == "on" and u["near"][0] == "stop",
              f"the stop asked for within a gentle braking's reach at the speed driven (63 m at 8 m/s, 31 m at 4 m/s, 15 m creeping), driven on to before: {u['reach']}, {u['far'][0]}, {u['near'][0]}")
        check(u["short"][0] == "on" and u["shortStill"][0] == "on" and u["again"][0] == "stop" and u["held"][0] == "stop",
              f"standing short of the platform under \"stop\": asked to drive on, the stop again once it moves; standing under the brake it is not: {u['short'][0]}, {u['shortStill'][0]}, {u['again'][0]}, {u['held'][0]}")
        check(u["car"] == ["car", "S1", "lesson.car", ["brake"]] and u["carOn"][0] == "car" and u["carLong"][0] == "coast" and u["carOnce"][0] == "coast" and u["carGone"][0] == "coast" and u["carPast"][0] == "coast",
              f"a road car in the tram's way warned of once with the brake's control: while it is ahead, 80 m of driving at most, not one beyond the stop: {u['car']}, {u['carOn'][0]}, {u['carLong'][0]}, {u['carOnce'][0]}, {u['carGone'][0]}, {u['carPast'][0]}")
        check(u["limit"] == ["limit", "S1", "lesson.limit", 30, ["brake"]] and u["limitPast"][0] == "coast" and u["limitNext"][0] == "coast",
              f"the first lower limit explained with its speed and the brake's control, once: {u['limit']}, {u['limitPast'][0]}, {u['limitNext'][0]}")
        # (First drive, and its lesson skipped: the player drives on, the device keeps it; "Autopilot from the start"
        # ticked in the menu does not drive it)
        page.evaluate("() => { window.runSeed = 1; document.getElementById('optAuto').checked = true; }")
        page.click("#btnFirstDrive")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '17'")
        page.wait_for_function(READY)
        page.evaluate("() => { window.ride.paused = true; }")
        day = page.evaluate("() => window.ride.opened.run.date")
        check(sunday(day), f"the timetable's trams round First drive are a Sunday's: {day}")
        a = page.evaluate(LESSON)
        check(not a["pilot"] and page.evaluate("() => !window.ride.game.autopilot"), f"\"Autopilot from the start\" leaves First drive the player's: pilot {a['pilot']}")
        check(a["shown"] and a["step"] == "close" and a["skip"] == "Přeskočit lekci" and a["kept"] is None, f"First drive shows the lesson's first prompt with Skip: {a['step']}, {a['text']!r}, {a['skip']!r}")
        page.click("#lessonSkip")
        a = page.evaluate(LESSON)
        check(not a["shown"] and not a["on"] and (a["kept"] or {}).get("lesson") == "skipped" and not a["pilot"] and a["onRun"] and any("Lekce přeskočena" in m for m in a["said"]),
              f"Skip ends the guidance and leaves the player driving, kept as skipped: {a['kept']}, {a['said']}")
        ctx.close()

        # ---------------------------------------------------------------- a person's empty browser, Czech
        ctx, page = context("cs-CZ", PERSON)
        s = opened(page)
        page.wait_for_function("() => document.querySelector('#welcomeRide span').textContent.includes('Pohořelec')")
        s = page.evaluate(SCREEN)
        ids = [c[0] for c in s["choices"]]
        check(s["shown"] and s["page"] and s["menu"] and s["kept"] is None, f"an empty browser: the first screen over the menu, nothing kept yet: {s['shown']}, {s['kept']}")
        check(ids == ["welcomeDrive", "welcomeRide", "welcomeShift"] and [c[1] for c in s["choices"]] == ["První jízda", "Projížďka", "Jet směnu"] and s["lang"] == "cs"
              and s["pressed"] == ["cs"] and s["title"] == "Vítejte v pražské tramvaji", f"three choices in Czech: {s['title']!r}, {[c[1] for c in s['choices']]}, {s['pressed']}")
        check("Linka 17: Podolská vodárna → Palackého náměstí" in s["choices"][0][2] and "Linka 22: Národní divadlo → Pohořelec" in s["choices"][1][2] and not s["markup"],
              f"the rides' stops named from the build's data, as text: {[c[2] for c in s['choices']]}")
        covered = page.evaluate("() => { const b = document.getElementById('btnStart').getBoundingClientRect(), e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!e && !!e.closest('#welcome'); }")
        check(covered, "the menu under it cannot be clicked through it")
        tabs = []
        for _ in range(6):
            page.keyboard.press("Tab")
            tabs.append(page.evaluate("() => { const e = document.activeElement; return [!!e.closest('#welcome'), e.id || e.lang || e.tagName]; }"))
        check(all(x[0] for x in tabs) and len({x[1] for x in tabs}) == 5, f"Tab stays within the first screen, round its five buttons: {[x[1] for x in tabs]}")
        shot(page, "welcome-cs.jpg")
        page.click("#welcome .langs button[lang=en]")
        e = page.evaluate(SCREEN)
        check(e["lang"] == "en" and e["keptLang"] == "en" and [c[1] for c in e["choices"]] == ["First drive", "Take a ride", "Drive a shift"] and e["pressed"] == ["en"]
              and "Line 22: Národní divadlo → Pohořelec" in e["choices"][1][2] and e["optLang"] == "en", f"English by its language button, kept, the menu's language with it ({e['optLang']}): {e['title']!r}, {[c[1] for c in e['choices']]}")
        shot(page, "welcome-en.jpg")
        page.click("#welcome .langs button[lang=cs]")
        s = opened(page)
        check(s["shown"] and s["kept"] is None and s["lang"] == "cs", f"loaded again before a choice: the first screen again, in Czech: {s['shown']}, {s['lang']}")
        page.click("#welcomeShift")
        s = page.evaluate(SCREEN)
        k = s["kept"] or {}
        check(not s["shown"] and not s["page"] and s["menu"] and k.get("chosen") == "shift" and k.get("lesson") is None and k.get("shown", 0) > 0,
              f"Drive a shift: the menu, the choice kept in tram.welcome with the lesson's place: {s['kept']}")
        s = opened(page)
        check(not s["shown"] and s["menu"] and (s["kept"] or {}).get("chosen") == "shift", f"loaded again: the menu, no first screen: {s['shown']}, {s['kept']}")
        # (the menu's First drive: the player's own drive of line 17's stretch, no points)
        page.evaluate("() => { window.runSeed = 1; }")
        page.click("#btnFirstDrive")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '17'")
        page.wait_for_function(READY)
        page.evaluate("() => { window.ride.paused = true; }")
        r = page.evaluate(RIDE)
        check([x[0] for x in r["stops"]] == DRIVE_STOPS and all(x[1] is None for x in r["stops"]) and r["from"]["id"] == "U583Z1P" and r["line"] == "17" and r["onRun"],
              f"First drive from the menu: line 17 by its platforms, no stop with a departure: {r['stops']}, {r['run']}")
        check(not r["obstacles"], "no obstacles on First drive, the menu's at normal (#1311)")
        check(not r["pilot"] and not r["scoring"] and not r["scoreShown"] and r["strip"] is None and r["doors"] == "open" and not r["menu"] and "served=" not in r["search"],
              f"the player's from the start, no points, no strip, the doors open at the stop: pilot {r['pilot']}, scoring {r['scoring']}, strip {r['strip']}")
        # ---- the lesson, played by a script of inputs to its end: each step passed by what the tram does
        def until(want, most):
            n = page.evaluate(UNTIL, [want, most])
            page.evaluate(FRAMES)  # (the desk's chips are the frames')
            return n, page.evaluate(LESSON)

        def both(name):  # (a picture of the step in both languages)
            if not shots:
                return
            for lang in ("cs", "en"):
                page.evaluate("async (l) => (await import('/src/i18n.js')).setLang(l)", lang)
                page.wait_for_timeout(400)
                shot(page, f"lesson-{name}-{lang}.jpg")
            page.evaluate("async () => (await import('/src/i18n.js')).setLang('cs')")

        page.evaluate(FRAMES)
        a = page.evaluate(LESSON)
        check(a["shown"] and a["step"] == "close" and a["text"] == "Zavřete dveře" and a["keys"] == [a["key"]["doors"]] and a["n"] == "1 / 9" and a["mode"] == "arcade",
              f"the lesson's first prompt, one at a time, its key the table's, on the simple controls: {a['n']} {a['text']!r} {a['keys']}, {a['mode']}")
        check(not any("dveře" in c for c in a["chips"]), f"no chip says the same as the prompt: {a['chips']}")
        check(a["waiting"] == 0 and a["aboard"] > 0, f"the lesson begins with the boarding done: nobody waits at the doors, {a['aboard']} aboard")
        both("close")
        # (a prompt names the control of what the player drives with: src/controlName.js)
        c = page.evaluate("""async () => { const { controlNames } = await import('/src/controlName.js'), { t } = await import('/src/i18n.js');
          const of = (d) => Object.fromEntries(['doors', 'drive', 'brake', 'neutral', 'view'].map((a) => [a, controlNames(a, d)]));
          return { keys: of({}), pad: of({ pad: true }), touch: of({ touch: true }), tb: (await import('/src/panel.js')).deskLabel('d'), view: t('tb.view') }; }""")
        check(c["keys"]["doors"] == ["D"] and c["pad"]["doors"] == ["A", "D"] and c["pad"]["drive"] == ["RT", "W"] and c["pad"]["brake"] == ["LT", "S"] and c["pad"]["neutral"] == ["N"]
              and c["touch"]["doors"] == [c["tb"]] == ["DVEŘE II"] and c["touch"]["view"] == [c["view"]] and c["touch"]["drive"] == ["J1–5"] and c["touch"]["brake"] == ["B1–5"] and c["touch"]["neutral"] == [],
              f"a control named by the device: the key; a pad's button before it; on a touch screen the desk's label or the touch button's alone: {c}")
        d = page.evaluate("""async () => { const { KEYS } = await import('/src/keys.js'), { setLang, getLang } = await import('/src/i18n.js');
          KEYS.doors.unshift('f7'); setLang(getLang());
          const k = [...document.querySelectorAll('#lessonPrompt kbd')].map((x) => x.textContent);
          KEYS.doors.shift(); setLang(getLang());
          return k; }""")
        check(d == ["F7"], f"a key changed in src/keys.js changes the prompt: {d}")
        page.keyboard.press("d")
        b = page.evaluate(LESSON)
        n, a = until("move", 400)
        check(not a["said"], f"closing the doors shut them on nobody: {a['said']}")
        check(b["step"] == "close" and b["doors"] == "closing" and a["step"] == "move" and a["doors"] == "closed" and a["keys"] == [a["key"]["drive"]] and a["text"] == "Rozjeďte se: držte jízdu",
              f"the key alone passes nothing: the step waits for the doors to be shut ({b['doors']} then {a['doors']}, {n * STEP:.1f} s), then: {a['text']!r}")
        page.evaluate("() => window.ride.tram.eq.setLever(3)")
        n, a = until("coast", 600)
        check(a["step"] == "coast" and a["v"] > 2 and a["keys"] == [] and "pusťte" in a["text"], f"moving: passed at {a['v'] * 3.6:.0f} km/h, then: {a['text']!r}")
        page.evaluate("() => { const A = window.ride; for (let i = 0; i < 600 && A.tram.v < 8; i++) A.step(%s); A.tram.eq.setLever(0); }" % STEP)
        s0 = page.evaluate(LESSON)
        n, a = until("brake", 600)
        check(s0["step"] == "coast" and a["step"] == "brake" and 39 < a["s"] - s0["s"] < 45, f"coasting: still asked under power, passed after {a['s'] - s0['s']:.0f} m rolled, then: {a['text']!r}")
        page.evaluate("() => window.ride.tram.eq.setLever(-2)")
        n, a = until("on", 600)
        check(a["step"] == "on" and "Výtoň" in a["text"] and a["v"] > 0.5 and a["keys"] == [a["key"]["drive"]], f"braking: passed, then on towards the stop by its name from the data: {a['text']!r} {a['keys']}")
        # (on to the stop on the autopilot, its hand off the doors: the signal and the switch explained as they come)
        page.evaluate("""async () => { const A = window.ride, { Autopilot } = await import('/src/autopilot.js');
          A.game.toggleDoors = () => {}; A.pilot = new Autopilot(); }""")
        n, a = until("signal", 8000)
        check(a["step"] == "signal" and "návěstidlo" in a["text"].lower() and a["keys"] == [] and not any("Návěst" in c for c in a["chips"]),
              f"the first signal explained as it comes, {a['s'] - s0['s']:.0f} m on, its chip left out: {a['text']!r}, {a['chips']}")
        both("signal")
        n, a = until("switch", 8000)
        check(a["step"] == "switch" and a["text"].startswith("Před vámi je výhybka") and not any("Výhybka" in c or "Kontakt" in c for c in a["chips"]),
              f"the first facing switch explained as it comes, its chip left out: {a['text']!r}, {a['chips']}")
        n, a = until("open", 8000)
        seen = page.evaluate("() => window.lessonSeen")
        names = [x[0] for x in seen]
        stop = next((x for x in seen if x[0] == "stop"), None)
        reach = stop and stop[2] ** 2 / 2 + 2 * stop[2] + 15
        check(stop is not None and names.index("on") < names.index("stop") and 0 < stop[1] <= reach + 1 and stop[1] < 150 and "Výtoň" in stop[3],
              f"\"stop at the platform\" only {stop and round(stop[1])} m before it at {stop and round(stop[2] * 3.6)} km/h (within {reach and round(reach)} m), driven on to before: {names}")
        lim = next((x for x in seen if x[0] == "limit"), None)
        check(lim is not None and "km/h" in lim[3] and lim[3].endswith(a["key"]["brake"]), f"the first lower limit explained as it comes, with the brake's key: {lim and lim[3]!r}")
        check(a["step"] == "open" and a["v"] < 0.05 and a["next"] == "Výtoň" and a["doors"] == "closed" and not any("dveře" in c for c in a["chips"]),
              f"standing at the platform of {a['next']}: passed, then: {a['text']!r}, {a['chips']}")
        page.evaluate("() => { const A = window.ride; delete A.game.toggleDoors; A.pilot = null; A.controls.cab.takeOver(); }")
        page.keyboard.press("d")
        n, a = until("board", 400)
        m, b = until("leave", 6000)
        check(a["step"] == "board" and a["doors"] == "open" and b["step"] == "leave", f"the doors open: passed; the passengers boarded after {m * STEP:.0f} s: passed, then: {b['text']!r}")
        # (a prompt of two actions: each key after its own instruction, in both languages; the text names no letter)
        en = page.evaluate("""async () => { const { setLang, getLang } = await import('/src/i18n.js'), was = getLang();
          setLang('en'); const out = document.querySelector('#lessonPrompt .what').textContent; setLang(was); return out; }""")
        D, W = b["key"]["doors"], b["key"]["drive"]
        check(b["whole"] == f"Zavřete dveře {D} a jeďte dál {W}" and en == f"Close the doors {D} and drive on {W}" and b["keys"] == [D, W],
              f"the last prompt's two keys stand each after its own instruction: {b['whole']!r}, {en!r}")
        page.keyboard.press("d")
        page.evaluate("() => { const A = window.ride; for (let i = 0; i < 400 && A.game.doorState !== 'closed'; i++) A.step(%s); A.tram.eq.setLever(3); }" % STEP)
        n, a = until("end", 600)
        en = page.evaluate("""async () => { const { setLang, getLang } = await import('/src/i18n.js'), was = getLang();
          setLang('en'); const out = document.querySelector('#lessonPrompt .what').textContent; setLang(was); return out; }""")
        check(not a["on"] and (a["kept"] or {}).get("lesson") == "finished" and (a["kept"] or {}).get("chosen") == "shift" and a["onRun"] and not a["scoring"] and not a["penalties"],
              f"the lesson finished: kept in tram.welcome, the player driving on with no points: {a['kept']}")
        check(a["shown"] and a["step"] is None and a["n"] is None and a["skip"] is None and a["keys"] == [] and "To byla lekce" in a["whole"] and "Palackého náměstí" in a["whole"]
              and "That was the lesson" in en and "Palackého náměstí" in en and not any("To byla lekce" in x for x in a["said"]),
              f"its end said where the prompt stood, no step's number, no Skip, in both languages, not in the small messages: {a['whole']!r}, {en!r}")
        shot(page, "lesson-done-cs.jpg")
        # (begun again and skipped: a lesson finished stays finished)
        page.evaluate("async () => { await window.cityPage.menu.first('drive'); window.ride.paused = true; }")
        page.wait_for_function(READY)
        page.click("#lessonSkip")
        a = page.evaluate(LESSON)
        check(not a["shown"] and (a["kept"] or {}).get("lesson") == "finished", f"skipped after it was finished once: it stays finished: {a['kept']}")
        check((page.evaluate(SCREEN)["kept"] or {}).get("chosen") == "shift", "a ride from the menu leaves the first screen's choice as it was")
        ctx.close()

        # ---------------------------------------------------------------- a person's browser with kept settings, English
        ctx, page = context("cs-CZ", PERSON, KEPT, "window.runSeed = 1;")
        s = opened(page)
        page.wait_for_function("() => document.querySelector('#welcomeRide span').textContent.includes('Pohořelec')")
        s = page.evaluate(SCREEN)
        check(s["shown"] and s["lang"] == "en" and [c[1] for c in s["choices"]] == ["First drive", "Take a ride", "Drive a shift"] and s["kept"] is None,
              f"a browser with kept settings sees the first screen too, in its language: {s['shown']}, {s['lang']}, {[c[1] for c in s['choices']]}")
        page.click("#welcomeRide")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '22'")
        page.wait_for_function(READY)
        if shots:
            page.wait_for_timeout(2500)  # (a few of the page's own frames: the tram drawn from outside, the strip over it)
            shot(page, "ride-start.jpg")
        page.evaluate("() => { window.ride.paused = true; }")
        r = page.evaluate(RIDE)
        s = page.evaluate(SCREEN)
        check(not s["shown"] and (s["kept"] or {}).get("chosen") == "ride" and not r["menu"] and "served=" not in r["search"] and "via=" not in r["search"] and "intro=" not in r["search"],
              f"Take a ride: the first screen gone, the choice kept, the address without the ride: {s['kept']}, {r['search']}")
        check([x[0] for x in r["stops"]] == RIDE_STOPS and all(x[1] is None for x in r["stops"]) and r["from"]["id"] == "U483Z2P" and r["line"] == "22" and r["onRun"]
              and r["run"]["trip"] is None and r["run"]["intro"] == "ride",
              f"line 22 from Národní divadlo to Pohořelec by its platforms, no trip of a day, no stop with a departure: {[x[0] for x in r['stops']]}")
        check(sunday(r["run"]["date"]), f"the timetable's trams round it are a Sunday's: {r['run']['date']}")
        w = page.evaluate("""() => { const vis = (id) => getComputedStyle(document.getElementById(id)).display !== 'none', A = window.ride;
          return { watching: document.body.classList.contains('watching'), dash: vis('dash'), top: vis('top'), pitch: A.view.orbit.pitch, k: A.view.orbit.k,
            chips: [...document.getElementById('assist').children].map((c) => c.textContent) }; }""")
        check(w["watching"] and not w["dash"] and w["top"] and w["pitch"] == 0 and w["k"] == 1 and not any("AUTOPILOT" in c for c in w["chips"]),
              f"until the takeover the desk is away, the view the V key's own behind the tram, the strip alone names the autopilot: {w}")
        check(not r["obstacles"], "no obstacles on \"Take a ride\", the menu's at normal (#1311)")
        check(r["pilot"] and r["chase"] and not r["scoring"] and not r["scoreShown"] and not r["taken"] and r["dev"] == "",
              f"on the autopilot in the outside view, no points and no lateness shown: pilot {r['pilot']}, chase {r['chase']}, scoring {r['scoring']}, {r['dev']!r}")
        st = r["strip"] or {"text": "", "buttons": []}
        check("22" in st["text"] and "Pohořelec" in st["text"] and [b[:3] for b in st["buttons"]] == [["view", r["keys"]["view"], "change the view"], ["autopilot", r["keys"]["autopilot"], "take over"]],
              f"one strip naming the two things to try, their keys the table's: {st}")
        # (a key changed in the table changes the strip and the autopilot's message: no letter in a text)
        d = page.evaluate("""async () => { const { KEYS } = await import('/src/keys.js'), { t, setLang, getLang } = await import('/src/i18n.js'), { keyOf } = await import('/src/keys.js');
          KEYS.view.unshift('f7'); KEYS.autopilot.unshift('f6'); setLang(getLang());
          const out = { strip: [...document.querySelectorAll('#rideStrip kbd')].map((k) => k.textContent), on: t('msg.autoOn', { take: keyOf('autopilot') }) };
          KEYS.view.shift(); KEYS.autopilot.shift(); setLang(getLang());
          return { ...out, back: [...document.querySelectorAll('#rideStrip kbd')].map((k) => k.textContent) }; }""")
        check(d["strip"] == ["F7", "F6"] and "(F6 to take over)" in d["on"] and d["back"] == [r["keys"]["view"], r["keys"]["autopilot"]], f"a key changed in src/keys.js changes the strip and the message: {d}")
        # (away from its first stop with those who waited there aboard)
        n = page.evaluate(DRIVE, ["away", 3000])
        f = page.evaluate("() => { const A = window.ride, st = A.game.stops[0]; return { aboard: A.tram.passengers, waiting: st.waiting, doors: A.game.doorState, v: A.tram.v }; }")
        check(f["v"] > 1 and f["aboard"] > 0 and f["waiting"] == 0 and f["doors"] == "closed",
              f"the ride leaves Národní divadlo after {n * STEP:.0f} s with those who waited aboard: {f}")
        # (on the autopilot to its first stop and away)
        n = page.evaluate(DRIVE, ["served", 6000])
        a = page.evaluate(RIDE)
        check(a["stops"][1][2] and a["doors"] in ("open", "opening") and a["pilot"] and not a["taken"] and a["score"] == 0 and not a["penalties"],
              f"on the autopilot to its first stop, {a['stops'][1][0]}: served after {n * STEP:.0f} s, no points counted: doors {a['doors']}, score {a['score']}, {a['penalties']}")
        m = page.evaluate(DRIVE, ["left", 3000])
        b = page.evaluate(RIDE)
        check(b["stops"][1][3] and b["pilot"] and m * STEP < 90, f"and away with no timetable wait: {m * STEP:.0f} s at the stop, next {b['stops'][b['next']][0]}")
        check(b["score"] == 0 and not b["penalties"], f"still no points counted on the way out, with passengers aboard: score {b['score']}, {b['penalties']}")
        # (the strip's buttons: the view, then the takeover)
        page.evaluate("() => { window.ride.paused = false; }")
        page.click("#rideStrip button[data-action=view]")
        page.evaluate(FRAMES)
        page.wait_for_function("() => document.querySelector('#rideStrip button[data-action=view]').classList.contains('done')")
        c = page.evaluate(RIDE)
        check(not c["chase"] and c["pilot"] and c["strip"] and not c["taken"], f"change the view: the cab's, still on the autopilot, the button marked: chase {c['chase']}, {c['strip']}")
        page.click("#rideStrip button[data-action=autopilot]")
        page.wait_for_function("() => window.ride.taken")
        page.evaluate("() => { window.ride.paused = true; }")
        c = page.evaluate(RIDE)
        check(not c["pilot"] and c["taken"] and c["scoring"] and c["scoreShown"] and c["strip"] is None and c["onRun"] and any("Points count from here" in x for x in c["said"]),
              f"take over: the player's, points from here, the strip gone: pilot {c['pilot']}, scoring {c['scoring']}, said {c['said']}")
        page.evaluate(FRAMES)
        w = page.evaluate("() => ({ watching: document.body.classList.contains('watching'), dash: getComputedStyle(document.getElementById('dash')).display !== 'none' })")
        check(not w["watching"] and w["dash"], f"and the desk is back: {w}")
        # (off the route past a wrong switch, the record is the stop kept before it: one from before the takeover)
        o = page.evaluate("""() => { const R = window.cityPage.ride, G = R.game, was = G.off;
          G.off = { at: 0, rel: 1e9, stop: null, clock: G.clock };
          const r = R.record();
          G.off = was;
          return { url: r.url, fallback: r.fallback, score: r.game.score }; }""")
        check("served=22" in o["url"] and "intro" not in o["url"] and "intro" not in (o["fallback"] or ""),
              f"a stop kept before the takeover is the player's after it: back to it does not hand the ride to the autopilot: {o['url']}")
        k = page.evaluate("() => { window.cityPage.keep(); return window.cityPage.kept(); }")
        check(k and k["kind"] == "run" and "served=22" in k["url"] and "intro" not in k["url"] and k["fallback"] == k["url"],
              f"kept as the player's own: Continue does not hand it back to the autopilot: {k and k['url']}")
        s = opened(page)
        check(not s["shown"] and s["menu"] and (s["kept"] or {}).get("chosen") == "ride", f"loaded again: the menu, no first screen: {s['shown']}, {s['kept']}")
        # (Reset in the Data tab brings the first screen back)
        page.on("dialog", lambda dlg: dlg.accept())
        page.evaluate("() => { window.__mark = 1; window.menu.show('data'); }")
        page.click("#btnReset")
        page.wait_for_function("() => window.__mark !== 1 && window.cityPage && window.ride && !document.getElementById('menu').classList.contains('hidden')")
        s = page.evaluate(SCREEN)
        check(s["shown"] and s["kept"] is None, f"Reset in the Data tab: the first screen greets again: {s['shown']}, {s['kept']}")
        ctx.close()

        # ---------------------------------------------------------------- a person's browser with a kept run with points
        ctx, page = context("en-GB", PERSON, KEPT_RUN, "window.runSeed = 1;")
        s = opened(page)
        check(s["shown"], f"a browser with a kept run sees the first screen: {s['shown']}")
        page.click("#welcomeRide")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '22'")
        page.wait_for_function(READY)
        r = page.evaluate(RIDE)
        s = page.evaluate(SCREEN)
        check(r["run"]["intro"] == "ride" and r["pilot"] and r["strip"] and not r["menu"] and not s["startBad"] and (s["kept"] or {}).get("chosen") == "ride",
              f"Take a ride chosen over a kept run with points begins at once, nothing asked: {r['run']['intro']}, line {r['run']['served']}, {s['start']!r}")
        k = page.evaluate("() => { window.cityPage.keep(); return window.cityPage.kept(); }")
        check(k and k["id"] == "kept" and k["label"]["score"] == 120, f"the ride watched leaves the kept run as it was: {k and (k['id'], k['label'])}")
        # (taken over, the ride counts points: still a guest beside the kept run)
        page.evaluate("() => { const A = window.ride; A.controls.cab.takeOver(); A.step(%s); }" % STEP)
        page.evaluate("() => document.getElementById('btnToMenu').click()")
        page.wait_for_function("() => !document.getElementById('contBox').hidden")
        k = page.evaluate("() => ({ taken: window.ride ? window.ride.taken : null, kept: window.cityPage.kept(), cont: document.getElementById('contWhat').textContent })")
        check(k["kept"]["id"] == "kept" and k["kept"]["label"]["score"] == 120 and "9/3" in k["cont"] and "120" in k["cont"],
              f"taken over and left for the menu: Continue still offers the kept run with its points: {k['cont']!r}")
        # (the menu's own button for a first ride: at once too)
        page.click("#btnFirstDrive")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.intro === 'drive'")
        page.wait_for_function(READY)
        s = page.evaluate(SCREEN)
        k = page.evaluate("() => { window.cityPage.keep(); return window.cityPage.kept(); }")
        check(not s["startBad"] and not page.evaluate(RIDE)["menu"] and k["id"] == "kept", f"the menu's First drive over the kept run: begun at once, the run still kept: {s['start']!r}, {k['id']}")
        ctx.close()

        # ---------------------------------------------------------------- a phone: the prompt names the touch buttons
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="cs-CZ")
        page = ctx.new_page()
        page.set_default_timeout(240000)
        page.on("pageerror", lambda e: (errors.append(str(e)), print(f"note: page error: {e}", flush=True)))
        opened(page)
        page.evaluate("() => { window.runSeed = 1; }")
        page.click("#btnFirstDrive")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '17'")
        page.wait_for_function(READY)
        page.evaluate(FRAMES)
        page.wait_for_timeout(600)
        a = page.evaluate(LESSON)
        g = page.evaluate("""async () => { const { t } = await import('/src/i18n.js'), box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
          const p = box(document.getElementById('lessonPrompt')), hit = (q) => p[0] < q[2] && q[0] < p[2] && p[1] < q[3] && q[1] < p[3];
          const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
          const over = [...document.querySelectorAll('#touch button, #top > div, #dash, #mirror')].filter((e) => shown(e) && hit(box(e))).map((e) => e.id || e.className || e.textContent.slice(0, 12));
          return { doors: (await import('/src/panel.js')).deskLabel('d'), prompt: p, width: innerWidth, over }; }""")
        check(a["touch"] and a["step"] == "close" and a["keys"] == [g["doors"]] and a["key"]["doors"] not in a["keys"],
              f"on a phone the prompt names the desk's door switch, not the keyboard's key: {a['text']!r} {a['keys']}")
        check(g["prompt"][0] >= 0 and g["prompt"][2] <= g["width"] and not g["over"], f"and stands within the screen, over no touch button, the top bar nor the mirror: {g}")
        shot(page, "lesson-close-phone-cs.jpg")
        # (Take a ride watched on a phone: the touch buttons away but the pause, the only way to the menu)
        page.evaluate("async () => { await window.cityPage.menu.first('ride'); }")
        page.wait_for_function("() => window.ride && window.ride.opened.run && window.ride.opened.run.served === '22'")
        page.wait_for_function(READY)
        page.evaluate(FRAMES)
        t = page.evaluate("""() => { const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
          const all = [...document.querySelectorAll('#touch button')].filter(shown);
          return { watching: document.body.classList.contains('watching'), shown: all.map((b) => b.className || b.dataset.k), strip: !document.getElementById('rideStrip').hidden }; }""")
        check(t["watching"] and t["strip"] and t["shown"] == ["pause"], f"on a phone the ride watched keeps the pause button and no other: {t}")
        ctx.close()

        # ---------------------------------------------------------------- both rides on the autopilot, end to end
        if "--whole" in sys.argv:
            ctx, page = context("en-GB")
            opened(page)
            for kind, names in (("ride", RIDE_STOPS), ("drive", DRIVE_STOPS)):
                url = page.evaluate("async (k) => (await import('/src/welcome.js')).firstRideUrl(k)", kind)
                w = page.evaluate(WHOLE, [url, 60000])
                print(f"note: {kind} end to end: {json.dumps(w, ensure_ascii=False)}", flush=True)
                served = [x[0] for x in w["stops"] if x[1] == "served"]
                check((w["ended"] or {}).get("why") == "end" and not w["derailed"] and (w["left"] or {}).get("why") in (None, "end") and w["passed"] == 0,
                      f"{kind} on the autopilot ends at its last stop, no signal passed at stop, no derailment: {w['time'] / 60:.1f} min for {w['km']:.1f} km, top {w['vmax']:.0f} km/h")
                check(served == names, f"{kind}: every stop served: {w['stops']}")
                check(not w["said"], f"{kind}: no fault said on the way: {w['said']} (notices: {w['warned']})")
                longest = w["stands"][0] if w["stands"] else None
                check(not longest or longest["t"] < 150, f"{kind}: no stand away from a stop over 150 s (the longest: {longest})")
            ctx.close()
        check(not errors, f"no page error: {errors[:3]}")
        browser.close()
    server.shutdown()
    print(f"{'FAILED' if fails else 'passed'}: {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
