# SPDX-License-Identifier: AGPL-3.0-or-later
"""The menu's experimental drawing switches (#1583; src/gfx.js TICKS, src/menu.js):
python -P -E tools/test_gfx_menu.py [--line 17] [--shots DIR] [--part city|rides|looks|line]
(tools/serve.py's handler on a free port; needs data/ with the city's files and the line game's).

- The city's page offers five, off, in English and in Czech, the Christmas lights only once the lamps are ticked; no
  experiment's module is fetched.
- A tick loads the page again with the menu on the same tab, ticked, and the page draws with it: its module fetched, its
  name in GFX.key, in a note's machine facts and in a performance test's result. The antialiasing keeps the tab too, and
  a reload of the player's own opens on Drive.
- The lamps off take the Christmas lights with them, kept for the lamps' return.
- An address with gfx= draws what it names and nothing else (gfx=signs, gfx=pr1, a bare gfx=): the ticks show it and
  cannot be changed, and those kept apply again without it. Review mode ignores the kept ones.
- Over a paused ride they wait, as every choice of the ride's own does; from the menu a tick keeps the ride for Continue.
- Reset clears them.
- A line game's page offers the stops and the supports alone and draws with those kept, not with the city's own.
--shots saves the tab in both languages, at desktop and phone size (the PR's pictures)."""
import argparse
import faulthandler
import os
import sys
import threading
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import menu_ui  # noqa: E402
import serve  # noqa: E402

MENU = "() => window.menu?.open && !document.getElementById('menu').classList.contains('hidden') && document.getElementById('loading').classList.contains('hidden')"
FIVE = ["stops", "supports", "signs", "tramtypes", "lamps"]
MODULES = {"stops": "stopModels.js", "supports": "supportModels.js", "signs": "signPlates.js", "tramtypes": "cityTramTypes.js",
           "lamps": "lampModels.js", "xmas": "xmasModels.js"}
STATE = """async () => { const $ = (s) => [...document.querySelectorAll(s)], g = await import('/src/gfx.js');
  const boxes = $('#gfxTicks input'), name = (b) => b.id.replace('optGfx-', '');
  return { tab: window.menu.tab, key: g.GFX.key, query: g.gfxQuery, ticks: boxes.map(name), on: boxes.filter((b) => b.checked).map(name),
    locked: boxes.length > 0 && boxes.every((b) => b.disabled), text: $('[data-panel=graphics]')[0].innerText,
    kept: JSON.parse(localStorage.getItem('tram.gfx') || '{}') }; }"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class Page:
    """A page of a fresh context: its errors, and the experiments' modules it has fetched since it was last opened."""

    def __init__(self, browser, base, lang="en", kept=None):
        self.base, self.ctx = base, browser.new_context(viewport={"width": 1280, "height": 800}, locale="cs-CZ" if lang == "cs" else "en-GB")
        self.page, self.errors, self.got = self.ctx.new_page(), [], set()
        self.page.set_default_timeout(240000)
        # (daylight whatever the hour the test runs at: after dark the lamps' module is fetched without its tick, #1557)
        self.page.add_init_script("try { localStorage.setItem('tram.settings', JSON.stringify({ trafficAuto: 1, values: { optLight: 'day' } })); } catch {}")
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("dialog", lambda d: d.accept())  # (Reset asks first)
        self.page.on("request", lambda r: self.got.update(k for k, f in MODULES.items() if f"/src/{f}" in r.url))
        if kept is not None:  # (before the page's own scripts, once: a page of the same origin that runs none)
            self.page.goto(f"{base}/src/gfx.js")
            self.keep(kept)

    def keep(self, kept):
        self.page.evaluate("(o) => localStorage.setItem('tram.gfx', JSON.stringify(o))", kept)

    def ready(self):
        self.page.wait_for_function(MENU)
        return self.page.evaluate(STATE)

    def open(self, address=""):
        self.got.clear()
        self.page.goto(f"{self.base}/{address}")
        return self.ready()

    def tick(self, selector, on=True):
        self.got.clear()
        with self.page.expect_navigation():
            (menu_ui.check if on else menu_ui.uncheck)(self.page, selector, no_wait_after=True)
        return self.ready()

    def shot(self, folder, name):
        if folder:
            os.makedirs(folder, exist_ok=True)
            self.page.evaluate("() => { window.menu.show('graphics'); document.getElementById('gfxTicks').scrollIntoView({ block: 'end' }); }")
            self.page.screenshot(path=os.path.join(folder, f"gfx-menu-{name}.png"))


def city(browser, base, check, shots):
    p = Page(browser, base)
    s = p.open()
    check(s["ticks"] == FIVE and not s["on"] and s["key"] == "" and not s["locked"] and not p.got, f"the city's menu: five, off, nothing fetched: {s['ticks']} {s['on']} {p.got}")
    check("Experimental" in s["text"] or "Experimental" in p.page.text_content("[data-panel=graphics]"), "the group's name in English")
    s = p.tick("#optGfx-stops")
    check(s["tab"] == "graphics" and s["on"] == ["stops"] and s["key"] == "stops" and s["kept"].get("stops") == "on" and p.got == {"stops"},
          f"the stops ticked: the page again, on Graphics, drawn with them: {s['tab']} {s['on']} {s['key']!r} {p.got}")
    s = p.tick("#optGfx-lamps")
    check(s["ticks"] == [*FIVE, "xmas"] and s["key"] == "stops,lamps", f"the lamps ticked: the Christmas lights offered: {s['ticks']} {s['key']!r}")
    s = p.tick("#optGfx-xmas")
    check(s["key"] == "stops,lamps,xmas" and p.got == {"stops", "lamps", "xmas"}, f"the Christmas lights with them: {s['key']!r} {p.got}")
    drawn = p.page.evaluate("() => { const l = window.tileObjects?.lamps; return l && { types: l.counts(), drawn: l.drawn }; }")
    print(f"      the lamps by day on this build: {drawn}")
    s = p.tick("#optGfx-lamps", on=False)
    check(s["key"] == "stops" and s["ticks"] == FIVE and s["kept"].get("xmas") == "on", f"the lamps off take them along: {s['key']!r} {s['ticks']} {s['kept']}")
    s = p.tick("#optAA", on=False)
    check(s["tab"] == "graphics" and s["key"] == "stops", f"the antialiasing keeps the tab: {s['tab']} {s['key']!r}")
    p.page.reload()
    s = p.ready()
    check(s["tab"] == "drive" and s["key"] == "stops", f"a reload of the player's own opens on Drive: {s['tab']} {s['key']!r}")
    check(not p.errors, f"page errors {p.errors[:3]}")

    # the address over those kept
    for address, key, on in (("?gfx=signs", "signs", ["signs"]), ("?gfx=pr1", "pr1", []), ("?gfx=", "", [])):
        s = p.open(address)
        check(s["key"] == key and s["on"] == on and s["locked"] and s["kept"].get("stops") == "on" and s["query"] == f"&gfx={key}" and "stops" not in p.got,
              f"{address}: exactly what it names, the ticks locked: {s['key']!r} {s['on']} {s['locked']} {s['query']!r} {p.got}")
        check("gfx=" in p.page.text_content("[data-panel=graphics]"), f"{address}: the menu says the address decides")
    p.page.evaluate("window.menu.open({ midShift: true }); window.menu.back()")
    check(p.page.evaluate(STATE)["locked"], "locked still after the settings over a paused ride")
    s = p.open()
    check(s["key"] == "stops" and not s["locked"] and s["query"] == "", f"without gfx= those kept again, none put in an address: {s['key']!r} {s['query']!r}")
    p.page.goto(f"{base}/?line=city&review=reports/none.json", wait_until="commit")  # (no such set: only what it draws with)
    p.page.wait_for_function("() => document.querySelector('script[type=importmap]')")
    review = p.page.evaluate("async () => (await import('/src/gfx.js')).GFX.key")
    check(review == "", f"review mode ignores those kept: {review!r}")
    p.ctx.close()


def rides(browser, base, check, shots):
    # what a note and a performance test say they ran with
    p = Page(browser, base, kept={"stops": "on", "supports": "on", "signs": "on", "tramtypes": "on"})
    p.page.add_init_script("window.perfTestMs = 3000;")
    p.open()
    menu_ui.click(p.page, "#btnPerfTest")
    p.page.wait_for_function("() => window.perfTestResult")
    p.page.wait_for_selector("#ptMenu")
    want = "signs,tramtypes,supports,stops"
    r = p.page.evaluate("""async () => ({ result: window.perfTestResult.gfx, card: document.getElementById('resultsCard').textContent,
      note: (await import('/src/perf.js')).machine(window.renderer).gfx })""")
    names = {k: sorted((r[k] or "").split(",")) for k in ("result", "note")}
    check(names["result"] == names["note"] == sorted(want.split(",")) and f"gfx {r['result']}" in r["card"], f"a performance test's result, its card and a note name them: {r['result']!r} {r['note']!r}")
    check({"stops", "supports", "signs", "tramtypes"} <= p.got, f"the ride draws with them: {p.got}")
    check(not p.errors, f"page errors {p.errors[:3]}")
    p.ctx.close()

    # a ride, the settings over it, and the menu
    p = Page(browser, base)
    p.open()
    p.page.evaluate("async () => { await window.cityPage.begin('?line=city&from=U1040Z1P&trams=0'); }")
    p.page.wait_for_function("() => window.ride && document.getElementById('menu').classList.contains('hidden')")
    p.page.wait_for_function("() => document.getElementById('loading').classList.contains('hidden')")
    p.page.keyboard.press("p")
    p.page.click("#btnSettings")
    check(p.page.evaluate(STATE)["locked"], "over a paused ride the ticks wait")
    p.page.click("#btnBack")
    p.page.click("#btnToMenu")
    p.page.wait_for_function(MENU)
    before = p.page.evaluate("() => window.cityPage.kept()?.url ?? null")
    s = p.tick("#optGfx-supports")
    r = p.page.evaluate("() => { window.menu.show('drive'); return { kept: window.cityPage.kept()?.url ?? null, shown: !document.getElementById('contBox').hidden }; }")
    check(s["key"] == "supports" and r["shown"] and before and r["kept"] == before, f"a tick from the menu over a ride: the page again, the ride kept for Continue as it was: {s['key']!r} {r}, before {before!r}")
    p.got.clear()
    menu_ui.reveal(p.page, "#btnReset")
    with p.page.expect_navigation():
        p.page.click("#btnReset", no_wait_after=True)
    s = p.ready()
    check(s["key"] == "" and not s["on"], f"Reset clears them: {s['key']!r} {s['on']}")
    check(not p.errors, f"page errors {p.errors[:3]}")
    p.ctx.close()


def looks(browser, base, check, shots):
    # (one page of each language, narrowed to a phone's width: a load less than a phone of its own)
    for lang, words in (("en", ("Experimental", "Stop furniture", "Shows nothing by day yet", "Christmas lights by day")),
                        ("cs", ("Na zkoušku", "Vybavení zastávek", "Ve dne zatím nic neukáže", "Vánoční ozdoby ve dne"))):
        p = Page(browser, base, lang, kept={"stops": "on", "lamps": "on"})
        p.open()
        p.page.click("#tabGraphics")
        for size, (w, h) in (("desktop", (1280, 800)), ("phone", (390, 844))):
            p.page.set_viewport_size({"width": w, "height": h})
            s = p.page.evaluate(STATE)
            bad = p.page.evaluate("""() => ({ keys: [...document.querySelectorAll('[data-panel=graphics] [data-i18n^="gfx."]')].filter((e) => e.textContent.startsWith('gfx.')).length,
              wide: document.documentElement.scrollWidth - innerWidth, panel: document.getElementById('menuPanels').scrollWidth - document.getElementById('menuPanels').clientWidth })""")
            check(all(x in s["text"] for x in words) and not bad["keys"] and bad["wide"] <= 0 and bad["panel"] <= 0,
                  f"the words in {lang}, {size}, nothing off the side: {bad} {[x for x in words if x not in s['text']]}")
            p.shot(shots, f"{lang}-{size}")
        if lang == "en":
            p.page.select_option("#optLang", "cs")
            check("Vybavení zastávek" in p.page.evaluate(STATE)["text"], "the language changed in the menu changes them at once")
        check(not p.errors, f"page errors {p.errors[:3]}")
        p.ctx.close()


def line_game(browser, base, check, line):
    p = Page(browser, base)
    s = p.open(f"?line={line}")
    plain = p.page.evaluate("window.tileObjects.fetched.tiles")
    check(s["ticks"] == ["stops", "supports"] and s["key"] == "" and plain > 0 and not p.got, f"line {line}: the two that change it, off: {s['ticks']} {s['key']!r} {p.got}")
    p.keep({k: "on" for k in MODULES})
    s = p.open(f"?line={line}")
    p.page.wait_for_function("() => window.tileObjects.settled", timeout=60000)
    kinds = p.page.evaluate("() => { const at = window.tileObjects; let n = 0; at.group.traverse(() => n++); return { tiles: at.fetched.tiles, things: n }; }")
    check(s["on"] == ["stops", "supports"] and sorted(s["key"].split(",")) == ["stops", "supports"] and p.got == {"stops", "supports"},
          f"line {line}: every one kept, its own two drawn and named: {s['key']!r} {p.got} {kinds}")
    s = p.tick("#optGfx-stops", on=False)
    check(s["tab"] == "graphics" and s["key"] == "supports" and s["kept"].get("signs") == "on", f"line {line}: one off, the city's own still kept: {s['tab']} {s['key']!r}")
    check(not p.errors, f"line {line}: page errors {p.errors[:3]}")
    p.ctx.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--shots", default="")
    ap.add_argument("--part", choices=("all", "city", "rides", "looks", "line"), default="all")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(1200, exit=True)
    need = ["tiles.json", "city.placement.json", "tram.gtfs.zip", "lines.json", f"line{args.line}.json"]
    if missing := [f for f in need if not os.path.exists(os.path.join(serve.ROOT, "data", f))]:
        print(f"no data/ {missing}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    server.handle_error = lambda *a: None  # (a page left while its files came)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    done, fails = [], []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        (done if ok else fails).append(what)

    parts = {"city": lambda b: city(b, base, check, args.shots), "rides": lambda b: rides(b, base, check, args.shots),
             "looks": lambda b: looks(b, base, check, args.shots), "line": lambda b: line_game(b, base, check, args.line)}
    with sync_playwright() as pw:
        browser = gpu.launch(pw)[0]
        for name, part in parts.items():
            if args.part in ("all", name):
                t0 = time.perf_counter()
                part(browser)
                print(f"      {name}: {time.perf_counter() - t0:.0f} s", flush=True)
        browser.close()
    server.shutdown()
    print(f"{'FAIL' if fails else 'ok'}: {len(done)} passed, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
