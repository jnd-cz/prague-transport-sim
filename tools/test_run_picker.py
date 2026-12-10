# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run picker in the game (#985 step 3): on line 37 the day's trips are listed with where each is driven; a trip of
the line sets the start stop and trip, a trip of another built line opens its world with that trip chosen.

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
    def test_the_day_listed_and_a_trip_driven_here_or_on_its_line(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        package = PACKAGE
        if not os.path.exists(package):
            package = os.path.join(tmp.name, "tram.gtfs.zip")
            tram_feed.cut(tram_feed.GTFS_ZIP, package)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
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
            page.evaluate("document.getElementById('pickBox').open = true")
            self.assertEqual(page.input_value("#pickLine"), "37")
            note = page.inner_text("#pickNote")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text, o.disabled])")
            here = [o for o in options if " — " not in o[1]]
            # (line 37's 110 timetable trips Spojovací → Lehovec, driven here; the rest of the line's trips are not)
            self.assertEqual(len(here), 110, note)
            # (the line's other trips, pull-outs and short turns: on the city's page where the graph covers their
            # route, else listed disabled with the reason)
            self.assertTrue(all("on the city's page" in o[1] or o[2] for o in options if o not in here), options[:5])
            k = here[5][0]
            page.select_option("#pickList", k)
            want = page.evaluate("(k) => window.runCards.cards.findIndex(Boolean) >= 0 && document.getElementById('selTrip').value", k)
            self.assertNotEqual(want, False)
            # its trip in the trip select: the one leaving Spojovací at the time the picker shows
            shown = here[5][1].split()[1]
            trip = page.evaluate("document.getElementById('selTrip').selectedOptions[0].text")
            self.assertIn(shown, trip)
            # a line 17 trip opens line 17's world with that trip chosen
            page.select_option("#pickLine", "17")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text])")
            elsewhere = [o for o in options if "on line 17" in o[1]]
            self.assertTrue(elsewhere, options[:5])
            page.select_option("#pickList", elsewhere[3][0])
            page.wait_for_url("**line=17**")
            page.wait_for_function(LOADED)
            dep = int(page.evaluate("new URLSearchParams(location.search).get('dep')"))
            got = page.evaluate("+document.getElementById('selTrip').value")
            first = page.evaluate("(k) => window.runCards && document.getElementById('selTrip').options.length", got)
            self.assertTrue(first)
            row0 = page.evaluate("""async (k) => (await (await fetch('/data/line17.json')).json()).timetable[k][0]""", got)
            self.assertEqual(row0, dep)
            # a trip of a line not built opens the city's page on its run, at its first stop (#985 step 3)
            page.evaluate("document.getElementById('pickBox').open = true")
            page.select_option("#pickLine", "7")
            options = page.evaluate("[...document.getElementById('pickList').options].map((o) => [o.value, o.text])")
            city = [o for o in options if "on the city's page" in o[1]]
            self.assertTrue(city, options[:5])
            run, shown = city[2][1].split()[:2]
            page.select_option("#pickList", city[2][0])
            page.wait_for_url("**line=city**")
            page.wait_for_function("() => window.ride && window.ride.opened")
            opened = page.evaluate("window.ride.opened.run")
            self.assertTrue(opened, page.evaluate("window.ride.opened"))
            self.assertEqual(f"{opened['group']}/{opened['number']}", run)
            dep = opened["dep"]
            self.assertEqual(f"{dep // 3600 % 24:02d}:{dep // 60 % 60:02d}", shown)
            browser.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
