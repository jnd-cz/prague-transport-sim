# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's menu in tabs (#896): python -P -E tools/test_menu.py [--line 37] [--shots DIR]
The real game at phone and desktop size: it opens on Drive with Start visible, every tab shows its panel and every
control of the old single card is in its tab, the tabs work by keyboard, nothing runs off the side. The kept
settings survive a reload and Reset clears them; the performance summary's ask / always / never is the Data tab's.
The Controls tab lists the keys from src/keys.js, the table the game reads: a key changed there changes the list
and what the key does in a shift. The pause panel's Settings opens the tabs over the paused shift with the shift's
own choices disabled and the drawing's applied, and Back returns to it. Submit links to the contributor guide.
--shots saves each tab at each size (the PR's pictures)."""
import argparse
import faulthandler
import functools
import http.server
import os
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINE, SHOTS = "37", None
SIZES = {"phone": ((390, 844), True), "desktop": ((1280, 720), False)}
TABS = ["drive", "gameplay", "graphics", "audio", "vehicles", "controls", "data", "about"]
# where the old card's controls went (the issue's table), and the buttons
WHERE = {"drive": ["selLine", "selStop", "selTrip"],
         "gameplay": ["optAssist", "optAuto", "optDeadman", "optAutoSwitch", "optCallBar", "optPreferAll", "optObst", "optTraffic", "optWeather", "optRail", "optTemp"],
         "graphics": ["optScale", "optAA", "optPerf", "btnPerfTest", "btnPerfRef"],
         "audio": ["optVolume", "optMute", "optAnnouncementVoice", "optAnnouncementDistance", "optAnnouncementVolume"],
         "vehicles": ["optModel", "optFleet", "optLivery", "optSounds", "optCars", "optWiring", "pkgBody"],
         "controls": ["optControls", "keyList", "padView"],
         "data": ["optKeep", "optPerfSend", "btnReset"],
         "about": ["attrib", "btnNews"]}
MENU = "() => !document.getElementById('menu').classList.contains('hidden')"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "data", f"line{LINE}.json")), "needs data/: snapshot.py data-fetch")
class Menu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(900, exit=True)
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/index.html?line={LINE}"
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def open(self, size="desktop", lang="en"):
        (w, h), touch = SIZES[size]
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, is_mobile=touch, has_touch=touch,
                                       locale="cs-CZ" if lang == "cs" else "en-GB")
        page = ctx.new_page()
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())  # (Reset asks first)
        page.goto(self.url)
        page.wait_for_function(MENU, timeout=240000)
        self.addCleanup(ctx.close)
        return page

    def test_tabs_at_each_size(self):
        for size, ((w, h), _) in SIZES.items():
            with self.subTest(size=size):
                page = self.open(size)
                self.assertEqual(page.evaluate("menu.tab"), "drive", "the menu opens on Drive")
                for tab in TABS:
                    page.click(f"#menuTabs [data-tab={tab}]")
                    r = page.evaluate("""(tab) => {
                      const p = document.querySelector(`[data-panel=${tab}]`), card = document.getElementById('menuCard').getBoundingClientRect();
                      const start = document.getElementById('btnStart').getBoundingClientRect();
                      return { shown: !p.hidden, others: [...document.querySelectorAll('[role=tabpanel]')].filter((x) => !x.hidden).length,
                               selected: document.querySelector(`[data-tab=${tab}]`).getAttribute('aria-selected'),
                               wide: document.documentElement.scrollWidth - innerWidth, tall: document.documentElement.scrollHeight - innerHeight,
                               cardIn: card.bottom <= innerHeight + 0.5 && card.top >= -0.5, startIn: start.bottom <= innerHeight && start.top >= 0 && start.width > 0 };
                    }""", tab)
                    self.assertEqual((r["shown"], r["others"], r["selected"]), (True, 1, "true"), tab)
                    self.assertLessEqual(r["wide"], 0, f"{size} {tab}: sideways scroll")
                    self.assertLessEqual(r["tall"], 0, f"{size} {tab}: the page scrolls")
                    self.assertTrue(r["cardIn"] and r["startIn"], f"{size} {tab}: the card or Start out of the window ({r})")
                    for el in WHERE[tab]:
                        self.assertEqual(page.evaluate("(id) => document.getElementById(id)?.closest('[role=tabpanel]')?.dataset.panel", el), tab, el)
                    if SHOTS:
                        os.makedirs(SHOTS, exist_ok=True)
                        page.screenshot(path=os.path.join(SHOTS, f"menu-{size}-{tab}.png"))
                self.assertEqual(page.errors, [])

    def test_keyboard_and_address(self):
        page = self.open()
        page.focus("#tabDrive")
        page.keyboard.press("ArrowRight")
        self.assertEqual(page.evaluate("[menu.tab, document.activeElement.id]"), ["gameplay", "tabGameplay"])
        page.keyboard.press("End")
        self.assertEqual(page.evaluate("menu.tab"), "about")
        page.keyboard.press("ArrowRight")
        self.assertEqual(page.evaluate("menu.tab"), "drive", "round to the first")
        page.evaluate("location.hash = '#settings/controls'")
        page.wait_for_function("() => menu.tab === 'controls'", timeout=5000)

    def test_kept_settings_and_reset(self):
        page = self.open()
        page.click("#tabGameplay")
        page.select_option("#optWeather", "snow")
        page.check("#optAuto")
        page.click("#tabData")
        self.assertFalse(page.is_visible("#clearRow"), "no add-ons installed: nothing to remove, nor its text")
        self.assertEqual(page.input_value("#optPerfSend"), "ask")
        page.select_option("#optPerfSend", "never")
        self.assertEqual(page.evaluate("localStorage.getItem('tram.perfSend')"), "never")
        page.evaluate("localStorage.setItem('tram.fleet', JSON.stringify({ t3: '6102' }))")  # (an old key stays its own)
        page.reload()
        page.wait_for_function(MENU, timeout=240000)
        self.assertEqual((page.input_value("#optWeather"), page.is_checked("#optAuto")), ("snow", True), "kept over a reload")
        page.click("#tabData")
        self.assertEqual(page.input_value("#optPerfSend"), "never")
        page.select_option("#optPerfSend", "ask")
        self.assertIsNone(page.evaluate("localStorage.getItem('tram.perfSend')"), "ask: no key, as before #896")
        # not kept: the next change is not stored
        page.uncheck("#optKeep")
        page.click("#tabGameplay")
        page.select_option("#optWeather", "rain")
        self.assertNotIn("rain", page.evaluate("localStorage.getItem('tram.settings')"))
        page.click("#tabData")
        page.check("#optKeep")
        page.click("#btnReset")
        page.wait_for_function(MENU, timeout=240000)
        self.assertEqual((page.input_value("#optWeather"), page.is_checked("#optAuto")), ("dry", False), "the defaults after Reset")
        self.assertIsNone(page.evaluate("localStorage.getItem('tram.fleet')"), "Reset clears the old keys too")
        self.assertEqual(page.errors, [])

    def test_a_medium_kept_before_automatic_existed_is_automatic(self):
        # (#705: Medium was the default until 2026-12-20, kept by whoever tried another level and came back)
        page = self.open()

        def kept(values):
            page.evaluate("v => localStorage.setItem('tram.settings', JSON.stringify(v))", values)
            page.reload()
            page.wait_for_function(MENU, timeout=240000)
            return page.input_value("#optTraffic"), page.input_value("#optWeather")

        self.assertEqual(kept({"values": {"optTraffic": "medium", "optWeather": "snow"}}), ("auto", "snow"),
                         "an old kept Medium is automatic, the rest as kept")
        self.assertEqual(kept({"values": {"optTraffic": "low"}}), ("low", "dry"), "an old kept Low was a choice")
        self.assertEqual(kept({"values": {"optTraffic": "medium"}}), ("auto", "dry"))
        page.click("#tabGameplay")
        page.select_option("#optTraffic", "medium")
        store = page.evaluate("JSON.parse(localStorage.getItem('tram.settings'))")
        self.assertEqual((store["values"]["optTraffic"], store["trafficAuto"]), ("medium", 1), store)
        page.reload()
        page.wait_for_function(MENU, timeout=240000)
        self.assertEqual(page.input_value("#optTraffic"), "medium", "a Medium picked since holds")
        page.evaluate("localStorage.setItem('tram.settings', '{broken')")
        page.reload()
        page.wait_for_function(MENU, timeout=240000)
        page.click("#tabGameplay")
        page.select_option("#optTraffic", "medium")
        page.reload()
        page.wait_for_function(MENU, timeout=240000)
        self.assertEqual(page.input_value("#optTraffic"), "medium", "and after a store that could not be read")
        self.assertEqual(page.errors, [])

    def test_the_key_table_drives_the_list_and_the_game(self):
        page = self.open()
        page.click("#tabControls")
        rows = page.eval_on_selector_all("#keyList kbd", "ks => ks.map((k) => k.textContent)")
        self.assertIn("W / ↑", rows)
        self.assertIn("P / Esc", rows)
        self.assertEqual(page.locator("#padView svg text").count(), 15, "the pad drawn with its buttons")
        pad = page.eval_on_selector_all("#padView .keys > *", "xs => xs.map((x) => x.textContent)")
        self.assertEqual(pad[pad.index("A") + 1], "doors", "each button with what its key does")
        touch = page.eval_on_selector_all("#touchView .keys > *", "xs => xs.map((x) => x.textContent)")
        self.assertEqual(len(touch), 2 * 14, "the touch buttons of src/touch.js, each with what it does")
        self.assertNotIn("–", touch[1::2], "every touch button's key has an action")
        # the doors on J instead of D: the list and the game both follow
        page.evaluate("import('/src/keys.js').then((k) => { k.KEYS.doors = ['j']; })")
        page.click("#tabAbout")
        page.click("#tabControls")
        rows = page.eval_on_selector_all("#keyList kbd", "ks => ks.map((k) => k.textContent)")
        self.assertIn("J", rows)
        page.click("#tabDrive")
        page.select_option("#selTrip", index=0)
        page.click("#btnStart")
        page.wait_for_function("() => window.game && !document.body.classList.contains('loading') && document.body.classList.contains('shift')", timeout=120000)
        was = page.evaluate("game.doorState")
        page.keyboard.press("d")
        page.wait_for_timeout(300)
        self.assertEqual(page.evaluate("game.doorState"), was, "D is no door key any more")
        page.keyboard.press("j")
        page.wait_for_function("(was) => game.doorState !== was", arg=was, timeout=5000)
        self.assertEqual(page.errors, [])

    def test_route_maps(self):
        page = self.open()
        page.click("#tabControls")
        self.assertIn("F2", page.locator("#keyList kbd").all_text_contents())
        page.keyboard.press("F2")
        self.assertEqual(page.locator("#routeMap").count(), 0)
        page.click("#tabDrive")
        page.select_option("#selTrip", index=0)
        page.click("#btnStart")
        page.wait_for_function("() => window.hud?.game && !document.body.classList.contains('loading')", timeout=120000)
        # A later trip comes back inside the map. Every sample is on screen, even the ones beyond both cutoffs.
        r = page.evaluate("""() => {
          const s = 300.5, samples = [], marks = [], h = window.hud;
          const at = (m) => {
            samples.push(m - s);
            return { x: Math.min(m - s, 450), y: Math.min(500, Math.max(0, m - s - 450)) };
          };
          const route = { length: 3000, at, heading: () => ({ hx: 1, hy: 0 }) };
          const calls = [-201, -200, 1200, 1201, 2000].map((d) => ({ s: s + d, target: s + d, name: String(d) }));
          const place = h.place;
          h.place = function(r, o, m) { marks.push(m - s); return place.call(this, r, o, m); };
          try {
            h.drawMinimap({ route, tram: { s }, data: { tracks: [] }, stops: calls, nextStop: 2, signals: calls, switches: calls });
            const pixel = (d) => [...h.mini.getImageData(220 + Math.round(220 * d / 700), 220, 1, 1).data];
            return { from: Math.min(...samples), to: Math.max(...samples), marks, behind: pixel(-120), ahead: pixel(120),
                     labels: h.labels.map((x) => x.name) };
          } finally { h.place = place; }
        }""")
        self.assertEqual((r["from"], r["to"]), (-200, 1200))
        self.assertEqual(r["marks"], [-200, 1200] * 3)
        self.assertCountEqual(r["labels"], ["-200", "1200"])
        self.assertEqual(r["behind"], [188, 147, 239, 255], "violet trail, distinct from switch indications")
        self.assertEqual(r["ahead"], [163, 36, 29, 255])
        # Even off route the overview follows both planned legs, including the second in reverse edge order.
        edges = page.evaluate("""() => {
          const seen = new Map(), canvas = document.createElement('canvas');
          const line = { stops: [], rec: { edges: [[7, 1, 0, 4000], [9, -1, 501, 1]] } };
          const graph = { pointAlong(e, _, m) {
            if (!seen.has(e)) seen.set(e, [m]);
            seen.get(e)[1] = m;
            return e === 7 ? [m, 0] : [4000, 501 - m];
          }};
          canvas.style.cssText = 'width:600px;height:400px';
          document.body.append(canvas);
          hud.drawOverview({ ride: { graph, line }, tram: game.tram, route: game.route, data: { tracks: [] }, stops: [] }, canvas);
          const whole = [...seen];
          // Three trips, with the turn and both termini inside the same two directed edges.
          line.s0 = 30;
          line.at = [0, 4000];
          line.rec.trips = [{ s0: 0, s1: 900 }, { s0: 1000, s1: 4200 }, { s0: 4300, s1: 4500 }];
          line.stops = [900, 1000, 4200, 4300].map((s, n) =>
            ({ s: s + line.s0, n, trip: [0, 1, 1, 2][n], id: n, name: String(n) }));
          const calls = [];
          const ride = { graph, line, recPlace(s) { calls.push(s); return null; } };
          const draw = (nextStop, off = null) => {
            seen.clear();
            calls.length = 0;
            hud.drawOverview({ ride, onRun: !off, off, tram: { s: off ? 8000 : 930 }, route: game.route,
              data: { tracks: [] }, stops: line.stops, nextStop }, canvas);
            return [[...seen], [...calls]];
          };
          const result = [whole, draw(0), draw(1), draw(2), draw(3), draw(0, { rel: 3600 })];
          canvas.remove();
          return result;
        }""")
        self.assertEqual(edges[0], [[7, [0, 4000]], [9, [501, 1]]])
        self.assertEqual(edges[1], [[[7, [0, 900]]], [900]], "still serving the first trip's last stop")
        middle = [[[7, [1000, 4000]], [9, [501, 301]]], [1000, 4200]]
        self.assertEqual(edges[2], middle, "the next trip from its first stop, excluding the turn")
        self.assertEqual(edges[3], middle, "the whole trip remains visible approaching its last stop")
        self.assertEqual(edges[4], [[[9, [201, 1]]], [4300]])
        self.assertEqual(edges[5], middle, "a detour keeps the planned trip at the wrong switch")
        page.keyboard.press("F2")
        page.wait_for_function("() => document.querySelector('#routeMap canvas')?.width > 800", timeout=5000)
        self.assertTrue(page.evaluate("game.paused"))
        page.keyboard.press("p")
        self.assertTrue(page.evaluate("game.paused"), "driving keys stop at the map")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_function("() => document.querySelector('#routeMap canvas').width < 390", timeout=5000)
        page.keyboard.press("Escape")
        self.assertFalse(page.evaluate("game.paused"))
        page.keyboard.press("p")
        page.keyboard.press("F2")
        self.assertTrue(page.is_visible("#routeMap"))
        page.keyboard.press("F2")
        self.assertTrue(page.evaluate("game.paused"), "already paused before opening")
        page.keyboard.press("p")
        page.set_viewport_size({"width": 1280, "height": 720})
        page.click("#minimap", timeout=5000)
        page.click("#routeMap button", timeout=5000)
        self.assertFalse(page.evaluate("game.paused"))
        self.assertEqual(page.errors, [])

    def test_settings_over_a_paused_shift(self):
        page = self.open()
        page.select_option("#selTrip", index=0)
        page.click("#btnStart")
        page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=120000)
        page.keyboard.press("p")
        page.wait_for_selector("#btnSettings:visible", timeout=5000)
        page.click("#btnSettings")
        r = page.evaluate("""() => ({ midshift: document.getElementById('menu').classList.contains('midshift'), tab: menu.tab,
            weather: document.getElementById('optWeather').disabled && document.getElementById('optRail').disabled, line: document.getElementById('selLine').disabled,
            scale: document.getElementById('optScale').disabled, start: getComputedStyle(document.getElementById('btnStart')).display,
            back: getComputedStyle(document.getElementById('btnBack')).display === 'none' ? 'hidden' : 'shown' })""")
        self.assertEqual(r, {"midshift": True, "tab": "graphics", "weather": True, "line": True, "scale": False, "start": "none", "back": "shown"})
        page.select_option("#optScale", "0.75")
        self.assertIn("0.75", page.evaluate("localStorage.getItem('tram.gfx')"), "the drawing's change applies mid-shift")
        page.keyboard.press("Escape")
        page.wait_for_function("() => document.getElementById('menu').classList.contains('hidden')", timeout=5000)
        self.assertTrue(page.evaluate("game.paused"), "Back leaves the shift paused")
        page.wait_for_selector("#pausePanel.show", timeout=5000)
        self.assertFalse(page.evaluate("document.getElementById('optWeather').disabled"), "enabled again after Back")
        page.click("#btnSettings")
        page.click("#btnBack")
        page.wait_for_function("() => document.getElementById('menu').classList.contains('hidden')", timeout=5000)
        self.assertEqual(page.errors, [])

    def test_submit_links_to_the_guide(self):
        for lang, guide, templates, viewer in (
                ("en", "docs/vehicles.md", "Templates to start from, each ready to install: vehicle, livery, sound pack, fleet",
                 ("A model for the street, such as a lamp, a signal or a bin: see it beside the game's own in the asset viewer", "Asset viewer")),
                ("cs", "docs/vehicles.cs.md", "Šablony pro začátek, každou jde rovnou nainstalovat: vozidlo, nátěr, zvuky, vozový park",
                 ("Model do ulice, třeba lampa, návěstidlo nebo koš: vedle modelů ze hry si ho prohlédnete v prohlížeči modelů", "Prohlížeč modelů"))):
            with self.subTest(lang=lang):
                page = self.open(lang=lang)
                page.click("#btnVehicles")
                links = page.eval_on_selector_all("#subStart a", "as => as.map((a) => a.href)")
                self.assertTrue(any(x.endswith(guide) for x in links), links)
                self.assertTrue(any(x.endswith("/AGENTS.md") for x in links), links)
                self.assertTrue(page.is_visible("#subStart"))
                # (the templates, #726: named in the player's language, and each address gives its archive)
                self.assertEqual(page.inner_text("#subTemplates"), templates)
                got = page.evaluate("""async () => Promise.all([...document.querySelectorAll('#subTemplates a')].map(async (a) => {
                  const r = await fetch(a.href), b = new Uint8Array(await r.arrayBuffer());
                  return [new URL(a.href).pathname, a.download, r.status, String.fromCharCode(b[0], b[1])]; }))""")
                self.assertEqual(got, [[f"/assets/templates/{k}.zip", f"{k}-template.zip", 200, "PK"] for k in ("vehicle", "livery", "sounds", "fleet")])
                # (the asset viewer, #726: this site's own, opened in a tab of its own, in the player's language)
                self.assertEqual(page.inner_text("#subViewer"), viewer[0])
                with page.context.expect_page() as opened:
                    page.click("#subViewer a")
                tab = opened.value
                tab.wait_for_function("() => window.assetViewer")
                self.assertEqual((tab.evaluate("() => location.pathname"), tab.inner_text("h1"), tab.evaluate("() => window.opener")), ("/asset-viewer.html", viewer[1], None))
                page.context.close()  # (two of the game's pages at once are too much for a machine without a GPU)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", default=LINE)
    ap.add_argument("--shots")
    a, rest = ap.parse_known_args()
    LINE, SHOTS = a.line, a.shots
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(argv=[sys.argv[0], *rest], verbosity=2)
