# SPDX-License-Identifier: AGPL-3.0-or-later
"""The menu's experimental drawing switches with a ride (#1583; the menu itself: tools/test_gfx_menu.py):
python -P -E tools/test_gfx_menu_rides.py [--part results|kept]
(tools/serve.py's handler on a free port; needs data/ with the city's files).

- A performance test's result, its card and a note's machine facts name the ticks, and its ride draws with them.
- Over a paused ride they wait, as every choice of the ride's own does; from the menu a tick keeps the ride for Continue.
- Reset clears them."""
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_ui  # noqa: E402
import test_gfx_menu as gfx_menu  # noqa: E402


def results(browser, base, check, args):
    # what a note and a performance test say they ran with
    p = gfx_menu.Page(browser, base, kept={"stops": "on", "supports": "on", "signs": "off", "tramtypes": "on"})
    p.page.add_init_script("window.perfTestMs = 3000;")
    p.open()
    menu_ui.click(p.page, "#btnPerfTest")
    p.page.wait_for_function("() => window.perfTestResult")
    p.page.wait_for_selector("#ptMenu")
    want = "nosigns,tramtypes,supports,stops"
    r = p.page.evaluate("""async () => ({ result: window.perfTestResult.gfx, card: document.getElementById('resultsCard').textContent,
      note: (await import('/src/perf.js')).machine(window.renderer).gfx })""")
    names = {k: sorted((r[k] or "").split(",")) for k in ("result", "note")}
    check(names["result"] == names["note"] == sorted(want.split(",")) and f"gfx {r['result']}" in r["card"], f"a performance test's result, its card and a note name them: {r['result']!r} {r['note']!r}")
    check({"stops", "supports", "tramtypes"} <= p.got and not p.plates, f"the ride draws with them: {p.got} {p.plates}")
    check(not p.errors, f"page errors {p.errors[:3]}")
    p.ctx.close()


def kept(browser, base, check, args):
    # a ride, the settings over it, and the menu
    p = gfx_menu.Page(browser, base)
    p.open()
    p.page.evaluate("async () => { await window.cityPage.begin('?line=city&from=U1040Z1P&trams=0'); }")
    p.page.wait_for_function("() => window.ride && document.getElementById('menu').classList.contains('hidden')")
    p.page.wait_for_function("() => document.getElementById('loading').classList.contains('hidden')")
    p.page.keyboard.press("p")
    p.page.click("#btnSettings")
    check(p.page.evaluate(gfx_menu.STATE)["locked"], "over a paused ride the ticks wait")
    p.page.click("#btnBack")
    p.page.click("#btnToMenu")
    p.page.wait_for_function(gfx_menu.MENU)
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


if __name__ == "__main__":
    with sync_playwright() as playwright:
        code = gfx_menu.main(playwright, {"results": results, "kept": kept}, __doc__)
    sys.exit(code)
