# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run picker in the game (#985 step 3): the day's trips listed with where each is driven, the city's page first
wherever the graph covers the trip's route (the user, 2026-12-10): a trip of line 37 or of a line not built opens the
city's page on its run at its time. The picker is on top and open; the line list has the free ride first and the built
lines under the legacy group; a fresh visit without a line asked for opens the city's page, its menu on the free ride
(#1202). The runs that end for a one-ended car at a track's end (Libuš) say so.

    python -P -E tools/test_run_picker.py    (serves the checkout on a free port; needs data/ and raw/PID_GTFS.zip)

The game's timetable (data/tram.gtfs.zip) is made from raw/PID_GTFS.zip for the test when the checkout has none.
"""
import functools
import http.server
import os
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import tram_feed  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "data", "tram.gtfs.zip")
LOADED = "() => window.runCards && document.getElementById('pickList').options.length > 0"  # (a function: #1014)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "data", "line37.json")) and
                     (os.path.exists(PACKAGE) or os.path.exists(tram_feed.GTFS_ZIP)), "needs data/ and raw/PID_GTFS.zip")
class Picker(unittest.TestCase):
    def test_the_day_listed_and_a_trip_driven_on_the_citys_page(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        package = PACKAGE
        if not os.path.exists(package):
            package = os.path.join(tmp.name, "tram.gtfs.zip")
            tram_feed.cut(tram_feed.GTFS_ZIP, package)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        errors = []
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 1280, "height": 900}, locale="en-US")
            page.set_default_timeout(600000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/data/tram.gtfs.zip", lambda route: route.fulfill(path=package))
            page.goto(f"{base}/index.html?line=37")
            page.wait_for_function(LOADED)
            if os.path.exists(os.path.join(ROOT, "data", "city.depots.json")):
                # (the depots nearest by track reach the page: line 4's Radlická runs get Motol, #985 step 5)
                track = page.evaluate("window.runCards.runs.filter((r) => r.how.includes('track')).map((r) => [r.group, r.depot])")
                self.assertIn(["4", "Motol"], track)
            # the city mode on top: the picker open above the line list; the free ride first, the lines legacy
            menu = page.evaluate("""() => { const b = document.getElementById('pickBox'), l = document.getElementById('selLine');
              return { open: b.open, above: !!(b.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING), first: l.options[0].value,
                group: l.querySelector('optgroup')?.label, lines: [...l.querySelectorAll('optgroup option')].map((o) => o.value), value: l.value }; }""")
            self.assertTrue(menu["open"] and menu["above"], menu)
            self.assertEqual(menu["first"], "city")
            self.assertIn("Legacy", menu["group"] or "")
            self.assertIn("37", menu["lines"])
            self.assertEqual(menu["value"], "37")  # (a line asked for in the address: its legacy game picked)
            self.assertEqual(page.input_value("#pickLine"), "37")
            # (by time by default, #1202; by line and run below: each row's run number first)
            self.assertEqual(page.input_value("#pickMode"), "hour")
            page.select_option("#pickMode", "line")
            note = page.inner_text("#pickNote")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text, o.disabled, o.title])")
            city = [o for o in options if "on the city's page" in o[1]]
            # (line 37's trips, its timetable's and the pull-outs: on the city's page wherever the graph covers them)
            self.assertGreaterEqual(len(city), 110, note)
            self.assertTrue(all(o in city or o[2] for o in options), [o for o in options if o not in city][:3])
            # Only the trip into Libuš carries the warning, even when the same tram leaves Libuš and returns (#1382).
            page.select_option("#pickLine", "17")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text, o.disabled, o.title])")
            ends = [o for o in options if "⚠" in o[1]]
            departures = [o for o in options if "Libuš →" in o[1]]
            self.assertTrue(departures and not any("⚠" in o[1] or "two-way" in o[3] for o in departures), departures[:3])
            self.assertTrue(ends and all("→ Libuš" in o[1] and "two-way" in o[3] for o in ends), ends[:3])
            # a trip of line 37 opens the city's page on its run, at its first stop and time
            page.select_option("#pickLine", "37")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text])")
            city = [o for o in options if "on the city's page" in o[1]]
            run, shown = city[5][1].split()[:2]
            page.select_option("#pickList", city[5][0])
            page.wait_for_url("**line=city**")
            page.wait_for_function("() => window.ride && window.ride.opened")
            opened = page.evaluate("window.ride.opened.run")
            self.assertTrue(opened, page.evaluate("window.ride.opened"))
            self.assertEqual(f"{opened['group']}/{opened['number']}", run)
            dep = opened["dep"]
            self.assertEqual(f"{dep // 3600 % 24:02d}:{dep // 60 % 60:02d}", shown)
            # a fresh visit without a line asked for opens on the free ride (the city mode by default)
            page.evaluate("localStorage.clear()")
            page.goto(f"{base}/index.html")
            page.wait_for_function(LOADED)
            self.assertEqual(page.input_value("#selLine"), "city")
            browser.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
