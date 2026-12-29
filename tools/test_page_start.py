# SPDX-License-Identifier: AGPL-3.0-or-later
"""A page that cannot start ends the wait for it, with its reason (#1590, tools/page_start.py): python -P -E tools/test_page_start.py

On small pages with the game's loading screen, then on the game itself: line 17 with one ground tile refused for good. (One
refused once is asked for again and the game starts: tools/test_lost_files.py, src/patient.js.)
"""
import faulthandler
import http.server
import os
import sys
import threading
import time
import unittest

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import page_start  # noqa: E402
import serve  # noqa: E402

LINE = "17"
MENU = "() => !document.getElementById('menu').classList.contains('hidden')"
PAGE = """<!doctype html><div id="loading"><b id="loadPct">0 %</b> <span id="loadStep">Loading</span></div><div id="menu" class="hidden">Menu</div>
<script>const say = (pct, step) => { document.getElementById('loadPct').textContent = pct; document.getElementById('loadStep').textContent = step; };
const at = (ms, f) => setTimeout(f, ms);
({ stops: () => fetch('/lost.bin').catch((e) => { say('Cannot start', 'lost.bin: ' + e.message); at(0, () => { throw Error('no lost.bin'); }); }),
  zastavi: () => at(300, () => say('Nelze spustit', 'Soubor chybí.')),
  late: () => at(6500, () => document.getElementById('menu').classList.remove('hidden')),
  waits: () => { say('42 %', 'Downloading map data…'); fetch('/slow.bin'); } })[location.pathname.slice(1)]?.();</script>"""


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Game(serve.NoCache):
    def log_message(self, *args):
        pass


class Waits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = gpu.launch(cls.pw)[0]
        cls.addClassCleanup(cls.browser.close)

    def open(self, path, handler=Page, limit=None):
        server = serve.Server(("127.0.0.1", 0), handler)
        server.identity, server.rate, server.lan = None, 0, False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.route("**/lost.bin", lambda r: r.abort("connectionrefused"))
        page.route("**/slow.bin", lambda r: None)
        if limit:
            page.set_default_timeout(limit)
        page.goto(f"http://127.0.0.1:{server.server_port}/{path}")
        return page

    def ended(self, page, **how):
        """(what the wait for the menu said as it gave up, after how many s)"""
        t = time.monotonic()
        with self.assertRaises(PlaywrightTimeout) as e:
            page.wait_for_function(MENU, **how)
        return str(e.exception), time.monotonic() - t

    def test_a_page_that_cannot_start_ends_the_wait_with_its_reason(self):
        said, s = self.ended(self.open("stops"), timeout=60000)
        self.assertLess(s, page_start.LOOK + 5)
        self.assertIn('the page cannot start: the loading screen: "Cannot start · lost.bin: Failed to fetch"', said)
        self.assertRegex(said, r"failed: http://127\.0\.0\.1:\d+/lost\.bin \(net::ERR_CONNECTION_REFUSED\)")
        self.assertIn("page errors: no lost.bin", said)

    def test_in_czech_and_with_the_page_s_own_limit(self):
        said, s = self.ended(self.open("zastavi", limit=60000))
        self.assertLess(s, page_start.LOOK + 5)
        self.assertIn("Nelze spustit · Soubor chybí.", said)

    def test_a_wait_that_reaches_its_limit_says_what_was_open(self):
        said, s = self.ended(self.open("waits"), timeout=7000)
        self.assertAlmostEqual(s, 7, delta=2)
        self.assertIn("Page.wait_for_function: Timeout 7000ms exceeded.", said)
        self.assertIn('the loading screen: "42 % · Downloading map data…"', said)
        self.assertRegex(said, r"without an answer: http://127\.0\.0\.1:\d+/slow\.bin$")

    def test_a_wait_that_is_met_is_as_before(self):
        page = self.open("late")
        self.assertEqual(page.wait_for_function("(n) => !document.getElementById('menu').classList.contains('hidden') && n + 1", arg=41, timeout=60000, polling=100).json_value(), 42)
        with self.assertRaisesRegex(PlaywrightTimeout, "Timeout 300ms exceeded"):  # (under one look: Playwright's own words)
            page.wait_for_function("() => false", timeout=300)

    def test_a_wait_for_the_message_itself_is_left_alone(self):
        self.assertTrue(self.open("zastavi").wait_for_function("() => document.getElementById('loadPct').textContent === 'Nelze spustit'", timeout=60000))
        self.assertFalse(page_start.left_alone(MENU))

    @unittest.skipUnless(os.path.exists(os.path.join(serve.ROOT, "data", f"line{LINE}.json")), f"needs data/line{LINE}.json")
    def test_the_game_with_one_tile_refused_for_good(self):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        server = serve.Server(("127.0.0.1", 0), lambda *a: Game(*a, directory=serve.ROOT))
        server.identity, server.rate, server.lan = None, 0, False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        lost = []

        def refuse(route):
            url = route.request.url.split("?")[0]
            if not lost or url == lost[0]:  # (each time it is asked for)
                lost.append(url)
                route.abort("connectionrefused")
            else:
                route.fallback()
        page.route("**/*.ground.bin*", refuse)
        page.goto(f"http://127.0.0.1:{server.server_port}/?line={LINE}")
        said, s = self.ended(page, timeout=300000)
        self.assertLess(s, 60)
        self.assertIn("the page cannot start", said)
        self.assertIn(f"failed: {lost[0]} (net::ERR_CONNECTION_REFUSED)", said)
        self.assertGreater(len(lost), 1)  # (the game did ask again before it gave up)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(300, exit=True)
    unittest.main()
