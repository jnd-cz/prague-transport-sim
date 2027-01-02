# SPDX-License-Identifier: AGPL-3.0-or-later
"""The menu's experimental drawing switches (#1583; src/gfx.js TICKS, src/menu.js):
python -P -E tools/test_gfx_menu.py [--line 17] [--shots DIR] [--part city|looks|line]
(tools/serve.py's handler on a free port; needs data/ with the city's files and the line game's).

- The city's page offers four, off, in English and in Czech; no experiment's module is fetched. The
  drivers' signs are a tick of their own above them, on (#1521): off, the page says `nosigns` and does not fetch their plates.
- A tick loads the page again with the menu on the same tab, ticked, and the page draws with it: its module fetched, its
  name in GFX.key. The antialiasing keeps the tab too, and a reload of the player's own opens on Drive.
- An address with gfx= draws what it names and nothing else (gfx=nosigns, gfx=pr1, a bare gfx=): the ticks show it and
  cannot be changed, and those kept apply again without it. Review mode ignores the kept ones.
- With the browser's storage full a tick goes back and a line under it says why, in both languages.
- A line game's page offers the stops and the supports alone and draws with those kept, not with the city's own.
--shots saves the tab in both languages, at desktop and phone size (the PR's pictures).
What needs a ride (a performance test, a paused ride, Continue) and Reset: tools/test_gfx_menu_rides.py."""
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

os.environ["TRAM_PACKED"] = "0"  # (which module a tick fetches: in packs they come together, #1682)

MENU = "() => window.menu?.open && !document.getElementById('menu').classList.contains('hidden') && document.getElementById('loading').classList.contains('hidden')"
FOUR = ["stops", "supports", "tramtypes", "lamps"]
PLATES = "signPlates.js"  # (the drivers' signs, the default: src/gfx.js nosigns)
MODULES = {"stops": "stopModels.js", "supports": "supportModels.js", "tramtypes": "cityTramTypes.js",
           "lamps": "lampModels.js"}
STATE = """async () => { const $ = (s) => [...document.querySelectorAll(s)], g = await import('/src/gfx.js');
  const boxes = $('#gfxTicks input'), name = (b) => b.id.replace('optGfx-', '');
  return { tab: window.menu.tab, key: g.GFX.key, query: g.gfxQuery, ticks: boxes.map(name), on: boxes.filter((b) => b.checked).map(name),
    signs: document.getElementById('optGfx-signs')?.checked ?? null, plates: g.GFX.signs,
    locked: boxes.length > 0 && boxes.every((b) => b.disabled), text: $('[data-panel=graphics]')[0].innerText,
    kept: JSON.parse(localStorage.getItem('tram.gfx') || '{}') }; }"""


def furnished(p):
    """How many of the page's held tiles were built with the stops' furniture (src/tileObjects.js keeps a tile's shelter
    lights only then). The fetch of src/stopModels.js no longer says it: the PID boards take their board from that module
    without the experiment (#1572), so `got` may hold "stops" on any page that draws a board."""
    p.page.wait_for_function("() => window.tileObjects?.settled", timeout=60000)
    return p.page.evaluate("() => window.tileObjects.roofs.size")


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class Page:
    """A page of a fresh context: its errors, and the experiments' modules it has fetched since it was last opened."""

    def __init__(self, browser, base, lang="en", kept=None):
        self.base, self.ctx = base, browser.new_context(viewport={"width": 1280, "height": 800}, locale="cs-CZ" if lang == "cs" else "en-GB")
        self.page, self.errors, self.got, self.plates = self.ctx.new_page(), [], set(), 0
        self.page.set_default_timeout(240000)
        # (daylight whatever the hour the test runs at: after dark the lamps' module is fetched without its tick, #1557)
        self.page.add_init_script("try { localStorage.setItem('tram.settings', JSON.stringify({ trafficAuto: 1, values: { optLight: 'day' } })); } catch {}")
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("dialog", lambda d: d.accept())  # (Reset asks first)
        self.page.on("request", lambda r: self.got.update(k for k, f in MODULES.items() if f"/src/{f}" in r.url))
        self.page.on("request", lambda r: setattr(self, "plates", self.plates + (f"/src/{PLATES}" in r.url)))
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


def city(browser, base, check, args):
    p = Page(browser, base)
    s = p.open()
    check(s["ticks"] == FOUR and not s["on"] and s["key"] == "" and not s["locked"] and p.got <= {"stops"} and not furnished(p),
          f"the city's menu: four, off, nothing fetched but the boards' stop models, no furniture: {s['ticks']} {s['on']} {p.got}")
    check(s["signs"] is True and s["plates"], f"the drivers' signs ticked: {s['signs']} {s['plates']}")
    check("Experimental" in s["text"] or "Experimental" in p.page.text_content("[data-panel=graphics]"), "the group's name in English")
    s = p.tick("#optGfx-stops")
    check(s["tab"] == "graphics" and s["on"] == ["stops"] and s["key"] == "stops" and s["kept"].get("stops") == "on" and p.got == {"stops"} and furnished(p) > 0,
          f"the stops ticked: the page again, on Graphics, drawn with them: {s['tab']} {s['on']} {s['key']!r} {p.got}")
    s = p.tick("#optGfx-lamps")
    check(s["ticks"] == FOUR and s["key"] == "stops,lamps" and p.got == {"stops", "lamps"}, f"the lamps ticked: {s['ticks']} {s['key']!r} {p.got}")
    drawn = p.page.evaluate("() => { const l = window.tileObjects?.lamps; return l && { types: l.counts(), drawn: l.drawn }; }")
    print(f"      the lamps by day on this build: {drawn}")
    s = p.tick("#optGfx-lamps", on=False)
    check(s["key"] == "stops" and s["ticks"] == FOUR, f"the lamps off again: {s['key']!r} {s['ticks']}")
    s = p.tick("#optAA", on=False)
    check(s["tab"] == "graphics" and s["key"] == "stops", f"the antialiasing keeps the tab: {s['tab']} {s['key']!r}")
    p.plates = 0
    s = p.tick("#optGfx-signs", on=False)
    check(sorted(s["key"].split(",")) == ["nosigns", "stops"] and s["signs"] is False and not s["plates"] and not p.plates and s["kept"].get("signs") == "off",
          f"the drivers' signs off: named, their plates not fetched: {s['key']!r} {s['signs']} {p.plates}")
    s = p.tick("#optGfx-signs")
    check(s["key"] == "stops" and s["signs"] is True, f"the signs on again: {s['key']!r} {s['signs']}")
    p.page.reload()
    s = p.ready()
    check(s["tab"] == "drive" and s["key"] == "stops", f"a reload of the player's own opens on Drive: {s['tab']} {s['key']!r}")
    check(not p.errors, f"page errors {p.errors[:3]}")

    # the address over those kept
    for address, key, on in (("?gfx=nosigns", "nosigns", []), ("?gfx=supports", "supports", ["supports"]), ("?gfx=pr1", "pr1", []), ("?gfx=", "", [])):
        s = p.open(address)
        check(s["key"] == key and s["on"] == on and s["locked"] and s["kept"].get("stops") == "on" and s["query"] == f"&gfx={key}" and p.got <= {"stops", *on} and not furnished(p),
              f"{address}: exactly what it names, the ticks locked: {s['key']!r} {s['on']} {s['locked']} {s['query']!r} {p.got}")
        check(s["signs"] is (key != "nosigns") and p.page.is_disabled("#optGfx-signs"), f"{address}: the signs' tick as drawn, locked: {s['signs']}")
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


def looks(browser, base, check, args):
    # (one page of each language, narrowed to a phone's width: a load less than a phone of its own)
    for lang, full, words in (("en", "storage is blocked or full", ("Experimental", "Stop furniture", "lamps by their types, by day too", "Christmas lights on some masts in the season")),
                              ("cs", "Úložiště má zakázané nebo plné", ("Na zkoušku", "Vybavení zastávek", "Lampy ve městě podle svých typů, i ve dne", "o Vánocích na některých stožárech"))):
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
            p.shot(args.shots, f"{lang}-{size}")
        # (its storage full, for the ticks' key alone; the tick would load the page again within the wait)
        p.page.evaluate("""() => { const set = Storage.prototype.setItem; window.samePage = true;
          Storage.prototype.setItem = function (k, v) { if (k === 'tram.gfx') throw new DOMException('full', 'QuotaExceededError'); set.call(this, k, v); }; }""")
        p.page.click("#optGfx-signs")
        p.page.wait_for_timeout(1000)
        r = p.page.evaluate("() => ({ same: window.samePage === true, on: document.getElementById('optGfx-signs').checked, says: document.querySelector('label:has(#optGfx-signs) + #gfxNotKept')?.innerText ?? null })")
        check(r["same"] and r["on"] and full in (r["says"] or ""), f"storage full, in {lang}: the tick back on, a line under it says why: {r}")
        if lang == "en":
            p.page.select_option("#optLang", "cs")
            check("Vybavení zastávek" in p.page.evaluate(STATE)["text"], "the language changed in the menu changes them at once")
        check(not p.errors, f"page errors {p.errors[:3]}")
        p.ctx.close()


def line_game(browser, base, check, args):
    line = args.line
    p = Page(browser, base)
    s = p.open(f"?line={line}")
    plain = p.page.evaluate("window.tileObjects.fetched.tiles")
    check(s["ticks"] == ["stops", "supports"] and s["key"] == "" and plain > 0 and p.got <= {"stops"} and not furnished(p),
          f"line {line}: the two that change it, off: {s['ticks']} {s['key']!r} {p.got}")
    p.keep({**{k: "on" for k in MODULES}, "signs": "off"})
    s = p.open(f"?line={line}")
    p.page.wait_for_function("() => window.tileObjects.settled", timeout=60000)
    kinds = p.page.evaluate("() => { const at = window.tileObjects; let n = 0; at.group.traverse(() => n++); return { tiles: at.fetched.tiles, things: n }; }")
    check(s["on"] == ["stops", "supports"] and sorted(s["key"].split(",")) == ["stops", "supports"] and p.got == {"stops", "supports"},
          f"line {line}: every one kept, its own two drawn and named: {s['key']!r} {p.got} {kinds}")
    s = p.tick("#optGfx-stops", on=False)
    check(s["tab"] == "graphics" and s["key"] == "supports" and s["kept"].get("signs") == "off" and s["signs"] is None, f"line {line}: one off, the city's own still kept: {s['tab']} {s['key']!r}")
    check(not p.errors, f"line {line}: page errors {p.errors[:3]}")
    p.ctx.close()


def main(pw, parts, about):
    """Run the parts ({name: f(browser, base, check, args)}) in one browser on a server of their own; the exit code."""
    ap = argparse.ArgumentParser(description=about.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--shots", default="")
    ap.add_argument("--part", choices=("all", *parts), default="all")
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

    browser = gpu.launch(pw)[0]
    for name, part in parts.items():
        if args.part in ("all", name):
            t0 = time.perf_counter()
            part(browser, base, check, args)
            print(f"      {name}: {time.perf_counter() - t0:.0f} s", flush=True)
    browser.close()
    server.shutdown()
    print(f"{'FAIL' if fails else 'ok'}: {len(done)} passed, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    with sync_playwright() as playwright:
        code = main(playwright, {"city": city, "looks": looks, "line": line_game}, __doc__)
    sys.exit(code)
