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
- A person's browser with kept settings, English: the first screen all the same. "Take a ride" begins line 22 from
  Národní divadlo to Pohořelec by its platforms: on the autopilot in the outside view, no points shown, no stop with a
  departure, the strip naming the two things to try with the keys of src/keys.js (a key changed in the table changes the
  strip and the autopilot's message). On the autopilot to its first stop and away: served, nothing waited for. The
  strip's buttons change the view and take over: the player's then, points from there, the strip gone; kept so, Continue
  does not hand it back to the autopilot. Loaded again: no first screen.
- `--whole`: both rides on the autopilot from end to end, with the timetable's trams and the traffic (seed 1): the run
  ends at its last stop, every stop served, no signal passed at stop, no derailment, the route not left, no fault said
  (a notice, as of a switch another tram holds, is printed); each ride's time and its stands away from a stop printed.

`--shots DIR`: pictures of the first screen in both languages and of the ride's start."""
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
DRIVE_STOPS = ["Podolská vodárna", "Výtoň"]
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
    search: location.search }; }"""
RIDE = """async () => { const A = window.ride, G = A.game, $ = (id) => document.getElementById(id), strip = $('rideStrip');
  const { keyOf } = await import('/src/keys.js');
  return { run: A.opened.run, from: A.opened.from, pilot: !!A.pilot, chase: A.view.chase, taken: A.taken, scoring: G.scoring, score: G.score,
    scoreShown: getComputedStyle($('score')).display !== 'none', onRun: G.onRun, clock: G.clock, doors: G.doorState, v: A.tram.v,
    stops: G.stops.map((st) => [st.name, st.sched, !!st.served, !!st.done]), next: G.nextStop, penalties: G.penalties, log: G.log,
    strip: strip.hidden ? null : { text: strip.firstChild.textContent, buttons: [...strip.querySelectorAll('button')].map((b) => [b.dataset.action, b.querySelector('kbd').textContent, b.lastChild.textContent, b.classList.contains('done')]) },
    keys: { view: keyOf('view'), autopilot: keyOf('autopilot') }, dev: $('clock').querySelector('.dev').textContent.trim(), said: G.messages.map((m) => m.text), line: $('line').textContent,
    menu: !$('menu').classList.contains('hidden'), search: location.search, trams: !!A.trams, mode: A.tram.eq.mode }; }"""
# on the autopilot until `until` holds, or `max` steps (the page's policy allows no eval: the conditions by name)
DRIVE = """([until, max]) => { const A = window.ride, G = A.game;
  A.paused = true;
  const done = { served: () => G.stops[1].served, left: () => G.stops[1].done, ended: () => G.ended || G.derailed || !G.onRun }[until];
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
        check("Podolská vodárna → Výtoň" in s["entries"][0][1] and "Národní divadlo → Pohořelec" in s["entries"][1][1], f"their tips name the stops from the build's data: {s['entries']}")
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
        check("Linka 17: Podolská vodárna → Výtoň" in s["choices"][0][2] and "Linka 22: Národní divadlo → Pohořelec" in s["choices"][1][2] and not s["markup"],
              f"the rides' stops named from the build's data, as text: {[c[2] for c in s['choices']]}")
        covered = page.evaluate("() => { const b = document.getElementById('btnStart').getBoundingClientRect(), e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!e && !!e.closest('#welcome'); }")
        check(covered, "the menu under it cannot be clicked through it")
        shot(page, "welcome-cs.jpg")
        page.click("#welcome .langs button[lang=en]")
        e = page.evaluate(SCREEN)
        check(e["lang"] == "en" and e["keptLang"] == "en" and [c[1] for c in e["choices"]] == ["First drive", "Take a ride", "Drive a shift"] and e["pressed"] == ["en"]
              and "Line 22: Národní divadlo → Pohořelec" in e["choices"][1][2], f"English by its language button, kept: {e['title']!r}, {[c[1] for c in e['choices']]}")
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
        check(not r["pilot"] and not r["scoring"] and not r["scoreShown"] and r["strip"] is None and r["doors"] == "open" and not r["menu"] and "served=" not in r["search"],
              f"the player's from the start, no points, no strip, the doors open at the stop: pilot {r['pilot']}, scoring {r['scoring']}, strip {r['strip']}")
        check(any("Podolská vodárna → Výtoň" in m and "bodů" in m for m in r["said"]), f"said what it is: {r['said']}")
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
        # (on the autopilot to its first stop and away)
        n = page.evaluate(DRIVE, ["served", 6000])
        a = page.evaluate(RIDE)
        check(a["stops"][1][2] and a["doors"] in ("open", "opening") and a["pilot"] and not a["taken"] and a["score"] == 0 and not a["penalties"],
              f"on the autopilot to its first stop, {a['stops'][1][0]}: served after {n * STEP:.0f} s, no points counted: doors {a['doors']}, score {a['score']}, {a['penalties']}")
        m = page.evaluate(DRIVE, ["left", 3000])
        b = page.evaluate(RIDE)
        check(b["stops"][1][3] and b["pilot"] and m * STEP < 90 and b["score"] == 0, f"and away with no timetable wait: {m * STEP:.0f} s at the stop, next {b['stops'][b['next']][0]}")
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
        k = page.evaluate("() => { window.cityPage.keep(); return window.cityPage.kept(); }")
        check(k and k["kind"] == "run" and "served=22" in k["url"] and "intro" not in k["url"] and k["fallback"] == k["url"],
              f"kept as the player's own: Continue does not hand it back to the autopilot: {k and k['url']}")
        s = opened(page)
        check(not s["shown"] and s["menu"] and (s["kept"] or {}).get("chosen") == "ride", f"loaded again: the menu, no first screen: {s['shown']}, {s['kept']}")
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
