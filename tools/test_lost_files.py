# SPDX-License-Identifier: AGPL-3.0-or-later
"""Files that get lost on the way (#1590; src/patient.js, src/loading.js early, src/missing.js): python -P -E tools/test_lost_files.py

First the fetch alone, on a server that refuses, answers late, trickles or says nothing. Then the game: a ground tile lost
once and for good, the far ground and the landmarks late (they come in after the start) and never (the player is told, and
the losses go with a note), on the line's page and the city's.
"""
import faulthandler
import json
import os
import re
import sys
import threading
import time
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

LINE = "17"
PACKED = os.environ.get("TRAM_PACKED") == "1"  # (the code in packs, tools/serve.py: no module is lost alone)
ALONE = "a module alone is lost; in packs: tools/test_packed_page.py"
HERE = os.path.exists(os.path.join(serve.ROOT, "data", f"line{LINE}.json"))
QUICK = "window.patience = { quiet: 2, pauses: [0.2, 0.4], again: [1, 2] };"
MENU = "() => !document.getElementById('menu').classList.contains('hidden')"
ENDED = f"() => ({MENU})() || ['Cannot start', 'Nelze spustit'].includes(document.getElementById('loadPct').textContent)"


class Files(serve.NoCache):
    """The checkout, and /odd/NAME: files with a server's troubles, one try after the other (`plan`)."""
    plan, asked = {}, {}

    def do_GET(self):
        name = self.path.split("?")[0].removeprefix("/odd/")
        if name == self.path.split("?")[0]:
            return super().do_GET()
        n = self.asked[name] = self.asked.get(name, 0) + 1
        steps = self.plan[name]
        step = steps[min(n, len(steps)) - 1]
        if step == "silent":
            time.sleep(12)
            return None
        if step == "broken":
            self.close_connection = True
            self.connection.close()
            return None
        if isinstance(step, int):
            self.send_error(step)
            return None
        chunks, pause = step  # (so many kB, one each `pause` s)
        self.send_response(200)
        self.send_header("Content-Length", str(1000 * chunks))
        self.end_headers()
        for _ in range(chunks):
            self.wfile.write(b"x" * 1000)
            self.wfile.flush()
            time.sleep(pause)
        return None

    def log_message(self, *args):
        pass


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = gpu.launch(cls.pw)[0]
        cls.addClassCleanup(cls.browser.close)
        cls.server = serve.Server(("127.0.0.1", 0), lambda *a: Files(*a, directory=serve.ROOT))
        cls.server.identity, cls.server.rate, cls.server.lan = None, 0, False
        cls.server.handle_error = lambda *a: None  # (a page that went away)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    def page(self, routes=None, locale="en-US", init=QUICK):
        ctx = self.browser.new_context(viewport={"width": 1100, "height": 700}, locale=locale)
        self.addCleanup(ctx.close)
        page = ctx.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.add_init_script(init)
        for pattern, handler in (routes or {}).items():
            page.route(pattern, handler)
        return page


class Fetch(Base):
    def fetch(self, **plan):
        """What patient() made of each file, asked for in this order at once: its size or its error; and the losses."""
        Files.plan, Files.asked = plan, {}
        page = self.page()
        page.goto(self.url + "/README.md")
        return page.evaluate("""async (names) => { const { patient, lost } = await import('/src/patient.js'), t = performance.now();
          const got = await Promise.all(names.map((n) => patient(`/odd/${n}`).then((r) => [r.ok ? r.bytes.length : r.status, performance.now() - t], (e) => [e.message, performance.now() - t])));
          return { got: Object.fromEntries(names.map((n, i) => [n, got[i][0]])), ms: Object.fromEntries(names.map((n, i) => [n, got[i][1]])), lost: lost.map((l) => [l.file, l.why, l.n]) }; }""", list(plan))

    def test_a_file_lost_twice_comes_at_the_third_try(self):
        r = self.fetch(twice=["broken", 503, (3, 0)])
        self.assertEqual(r["got"], {"twice": 3000})
        self.assertEqual([(f, n) for f, _, n in r["lost"]], [("odd/twice", 1), ("odd/twice", 2), ("odd/twice", 3)])
        self.assertEqual([w for _, w, _ in r["lost"]][1:], ["HTTP 503", "came"])

    def test_one_the_server_does_not_have_is_asked_for_once(self):
        r = self.fetch(gone=[404])
        self.assertEqual((r["got"], r["lost"], Files.asked), ({"gone": 404}, [], {"gone": 1}))

    def test_silence_is_a_loss_and_three_are_enough(self):
        r = self.fetch(dumb=["silent"])
        self.assertEqual(r["got"], {"dumb": "no answer for 2 s"})
        self.assertEqual(Files.asked["dumb"], 3)
        self.assertLess(r["ms"]["dumb"], 11000)

    def test_a_slow_file_that_keeps_coming_is_not_cut(self):
        r = self.fetch(slow=[(6, 1.0)])
        self.assertEqual((r["got"], r["lost"]), ({"slow": 6000}, []))

    def test_a_file_waits_its_turn_behind_one_that_comes(self):
        """`next` says nothing for longer than the quiet time, but a file asked for before it is still coming; `first` says
        nothing while those after it come: that one is lost."""
        r = self.fetch(slow=[(6, 0.8)], next=["silent", (1, 0)])
        self.assertEqual(r["got"], {"slow": 6000, "next": 1000})
        self.assertGreater(r["ms"]["next"], 4000 + 1500)  # (the sixth kB of `slow` comes after 4 s)
        r = self.fetch(first=["silent", (1, 0)], slow=[(8, 0.8)])
        self.assertEqual(r["got"], {"first": 1000, "slow": 8000})
        self.assertLess(r["ms"]["first"], 4800)


@unittest.skipUnless(HERE, f"needs data/line{LINE}.json (python -I tools/snapshot.py data-fetch)")
class Game(Base):
    def lose(self, times, seen=None):
        """A route that refuses the first `times` requests of the first address it meets, and lets the rest through."""
        state = {"url": None, "n": 0}

        def handler(route):
            url = route.request.url
            state["url"] = state["url"] or url
            if url == state["url"] and state["n"] < times:
                state["n"] += 1
                route.abort("connectionrefused")
            else:
                route.fallback()
        return handler

    def start(self, page, query=f"line={LINE}", until=ENDED, limit=180000):
        page.goto(f"{self.url}/?{query}")
        page.wait_for_function(until, timeout=limit)

    def test_a_ground_tile_lost_once_does_not_stop_the_start(self):
        page = self.page({"**/*.ground.bin*": self.lose(1)})
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        lost = page.evaluate("async () => (await import('/src/patient.js')).lost")
        self.assertEqual([(x["why"], x["n"]) for x in lost][1:], [("came", 2)])
        self.assertRegex(lost[0]["file"], r"^data/tiles/e-?\d+_n-?\d+\.ground\.bin$")

    def test_a_ground_tile_lost_for_good_does_and_is_named(self):
        page = self.page({"**/*.ground.bin*": self.lose(99)})
        self.start(page)
        self.assertFalse(page.evaluate(MENU))
        self.assertRegex(page.inner_text("#loadStep"), r"ground tile -?\d+,-?\d+ \(1 failed\)")

    def test_the_far_ground_and_the_landmarks_come_in_late(self):
        page = self.page({"**/tiles/far.bin*": self.lose(2), "**/tiles/landmarks.bin*": self.lose(4)})
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        page.wait_for_function("() => window.landmarks && window.groundTiles.far && !window.missingParts.size", timeout=60000)
        n = "() => window.groundTiles.coarse.size"
        self.assertGreater(page.evaluate("() => window.groundTiles.far.at.size"), page.evaluate("() => window.groundTiles.tiles.size"))
        self.assertGreater(page.evaluate(n), 0)
        self.assertTrue(page.locator("#missNote-menu").count() == 0 or page.locator("#missNote-menu").is_hidden())
        self.assertEqual(self.errors, [])

    def test_what_never_comes_is_said_and_goes_with_a_note(self):
        for locale, words, button in (("en-US", "Something did not load: the distant landscape, the landmarks on the skyline. Reload the page to have it all.", "Reload"),
                                      ("cs-CZ", "Něco se nenačetlo: vzdálená krajina, dominanty na obzoru.", "Načíst znovu")):
            page = self.page({"**/tiles/far.bin*": lambda r: r.abort("connectionrefused"), "**/tiles/landmarks.bin*": lambda r: r.abort("connectionrefused")}, locale)
            self.start(page)
            page.wait_for_function("() => window.missingParts.size === 2", timeout=30000)
            self.assertTrue(page.locator("#missNote-menu").is_visible())
            self.assertIn(words, page.inner_text("#missNote-menu"))
            self.assertEqual(page.inner_text("#missNote-menu button"), button)
        note = page.evaluate("""async () => { const { sendNote } = await import('/src/report.js'); let sent = null; const f = window.fetch;
          window.fetch = async (u, o) => { sent = o.body; return new Response('{"id": "x"}', { headers: { 'Content-Type': 'application/json' } }); };
          await sendNote({ kind: 'other' }); window.fetch = f; return sent; }""")
        lost = json.loads(note)["lost"]
        self.assertEqual({x["file"] for x in lost}, {"data/tiles/far.bin", "data/tiles/landmarks.bin"})
        self.assertTrue(all(re.search("Failed to fetch", x["why"]) for x in lost), lost)

    def test_other_things_that_never_come_are_said_too(self):
        """The figures and the cars' models: the start goes on with boxes, as before, and says so now. The furniture's tiles
        have their buildings, and the furniture when it comes."""
        pack = self.lose(6)
        page = self.page({"**/assets/people/*.bin*": lambda r: r.abort("connectionrefused"), "**/assets/cars/**": lambda r: r.abort("connectionrefused"), "**/ipr-street.glb*": pack})
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        words = page.inner_text("#missNote-menu")
        self.assertIn("the figures of people", words)
        self.assertIn("the models of cars", words)
        self.assertEqual(words.count("the models of cars"), 1)
        page.wait_for_function("() => window.tileObjects.settled && window.tileObjects.held.size > 3 && window.tileObjects.group.children.some((m) => m.userData.building)", timeout=60000)
        page.wait_for_function("() => window.tileObjects.group.children.some((m) => /^furniture:/.test(m.name)) && ![...window.missingParts].some((u) => u.includes('furniture'))", timeout=90000)
        self.assertEqual(self.errors, [])

    def test_the_city_s_landmarks_late_stand_where_its_tiles_do_not_draw_them(self):
        drawn = "() => window.tileObjects?.settled && window.tileObjects.held.size > 3 && window.landmarkCopies ? window.tileObjects.landmarksDrawn().join() : null"
        place = "line=city&trams=0"
        ready = "() => window.ride && window.tileObjects?.settled && window.tileObjects.held.size > 3"
        page = self.page()
        self.start(page, place, ready)
        page.wait_for_function(drawn, timeout=60000)
        usual = page.evaluate(drawn)
        self.assertTrue(usual)
        page = self.page({"**/tiles/landmarks.bin*": self.lose(6)}, init=QUICK.replace("[1, 2]", "[4, 4]"))
        self.start(page, place, ready)
        self.assertFalse(page.evaluate("() => !!window.landmarkCopies"))
        page.wait_for_function(drawn, timeout=60000)
        self.assertEqual(page.evaluate(drawn), usual)
        self.assertEqual(self.errors, [])


class Source(unittest.TestCase):
    def test_no_file_on_the_way_to_the_menu_is_fetched_without_it(self):
        for f, allowed in (("loading", 1), ("groundFile", 0), ("tileObjects", 0), ("networkFeed", 0), ("farGround", 0), ("cityLandmarks", 0),
                           ("furniture", 0), ("audio", 1), ("cityDrive", 0), ("timetables", 0), ("cityTramTypes", 0), ("greasingCar", 0)):
            with open(os.path.join(serve.ROOT, "src", f"{f}.js"), encoding="utf-8") as fh:
                # (loading.js: the manifest's sizes for the bar; audio.js: the announcements' list; nothing waits for them)
                self.assertEqual(len(re.findall(r"(?<![\w.])fetch\(", re.sub(r"//.*", "", fh.read()))), allowed, f)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(900, exit=True)
    unittest.main()
