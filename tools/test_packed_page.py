# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page as the host has it, its code in packs (#1682; tools/pack_code.py, src/later.js packIn, src/boot.js):
python -P -E tools/test_packed_page.py [-k NAME]   (needs data/)
The Base fixture runs sync_playwright on a free port in an exclusive browser turn.

- The menu and a ride begin with no error, the code in a tenth of the requests and no module asked for beside the packs.
- A module a test imports by its name is the one the game runs; another page (the asset viewer) has the plain modules.
- A seed's drive among cars and walkers is that of the plain modules, every 5 s of it (tools/test_repeat.py's digest).
- A later pack refused, or never answered: the game starts and a ride begins all the same, and the player is told that a part
  of the code is missing. The start's own pack refused: the page says that the code did not load. Held back: it says so, and
  starts once it comes. A worker's pack lost once: another is asked for.
- An error thrown in a pack is reported with the pack's line, which pack_code.py --where turns into the module's."""
import faulthandler
import os
import re
import subprocess
import sys
import unittest

os.environ["TRAM_PACKED"] = "1"  # (tools/serve.py: every server here has the packs)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_code  # noqa: E402
import test_repeat  # noqa: E402
from test_lost_files import ENDED, HERE, LINE, MENU, Base  # noqa: E402

CITY = os.path.exists(os.path.join(pack_code.ROOT, "data", "city.graph.json"))
QUICK = "window.patience = { quiet: 2, pauses: [0.2, 0.4], again: [1, 2], code: 3, work: 4, boot: 3 };"
STOP = "U515Z1P"  # (tools/request_count.py's ride)
TOLD = "() => document.querySelector('#missNote-menu')?.innerText || ''"


def refuse(route):
    route.abort("connectionrefused")


@unittest.skipUnless(HERE and CITY, "needs data/ (python -I tools/snapshot.py data-fetch)")
class Packed(Base):
    def open(self, page, address="", until=ENDED):
        self.asked = []
        page.on("request", lambda r: self.asked.append(r.url.removeprefix(self.url + "/").split("?")[0]))
        page.goto(f"{self.url}/{address}", wait_until="commit")
        page.wait_for_function(until, timeout=240000)

    def code(self):
        return [f for f in self.asked if f.startswith("src/") and f.endswith(".js")]

    def test_the_menu_and_a_ride_begin_on_the_packs(self):
        for address, until in (("?line=city", MENU), (f"?line=city&from={STOP}", "() => !!window.ride"), (f"?line={LINE}", MENU)):
            with self.subTest(address):
                page = self.page(init="")
                self.open(page, address, until)
                page.wait_for_timeout(3000)
                self.assertEqual(self.errors, [])
                self.assertEqual([f for f in self.code() if not pack_code.NAME.match(f)], ["src/boot.js"])
                self.assertLessEqual(len(self.code()), 20)
                self.assertEqual(page.evaluate("() => [...window.missingParts]"), [])
                page.context.close()

    def test_a_module_by_its_name_is_the_games(self):
        page = self.page(init="")
        self.open(page, f"?line=city&from={STOP}", "() => !!window.ride")
        same = page.evaluate("""async () => { const { missing } = await import('/src/missing.js'), { RideGame } = await import('/src/rideGame.js');
          missing('data/x.json'); return [window.missingParts.has('data/x.json'), window.ride.game instanceof RideGame]; }""")
        self.assertEqual(same, [True, True])
        self.assertEqual([f for f in self.code() if f.endswith(("missing.js", "rideGame.js"))], ["src/missing.js", "src/rideGame.js"])

    def test_another_page_has_the_plain_modules(self):
        page = self.page(init="")
        asked = []
        page.on("request", lambda r: asked.append(r.url.removeprefix(self.url + "/").split("?")[0]))
        page.goto(self.url + "/asset-viewer.html")
        page.wait_for_load_state("networkidle")
        self.assertEqual([f for f in asked if "pack-" in f], [])
        self.assertIn("src/solids.js", asked)
        self.assertEqual(self.errors, [])

    def test_a_lost_later_pack_is_said_and_the_ride_begins(self):
        for how, lose in (("refused", refuse), ("never answered", lambda r: None)):
            with self.subTest(how):
                page = self.page({"**/pack-later.*.js": lose}, init=QUICK)
                self.open(page, "?line=city")
                self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
                self.assertIn("a part of the game's code", page.evaluate(TOLD))
                page.context.close()
                page = self.page({"**/pack-later.*.js": lose}, init=QUICK)
                self.open(page, f"?line=city&from={STOP}", f"() => !!window.ride || ({ENDED})()")
                self.assertTrue(page.evaluate("() => !!window.ride"), page.inner_text("#loadStep"))
                self.assertTrue(page.evaluate("() => window.missingParts.has('pack-later.js')"))
                page.context.close()

    def test_a_later_pack_that_comes_late_is_missing_no_more(self):
        held = []
        page = self.page({"**/pack-later.*.js": lambda r: held.append(r)}, init=QUICK)
        self.open(page, "?line=city")
        self.assertIn("a part of the game's code", page.evaluate(TOLD))
        for r in held:
            r.fallback()
        page.wait_for_function("() => !window.missingParts.has('pack-later.js')", timeout=20000)

    def test_the_games_own_pack_lost(self):
        page = self.page({"**/pack-game.*.js": refuse}, init=QUICK)
        self.open(page, until="() => document.getElementById('loadPct').textContent === 'Cannot start'")
        self.assertIn("The game's code did not load", page.inner_text("#loadStep"))
        page.context.close()
        held = []
        page = self.page({"**/pack-game.*.js": lambda r: held.append(r)}, init=QUICK)
        self.open(page, f"?line={LINE}", "() => document.getElementById('loadPct').textContent === 'Cannot start'")
        for r in held:
            r.fallback()
        page.wait_for_function(MENU, timeout=180000)
        self.assertEqual(self.errors, [])

    def test_a_workers_pack_lost_once_is_asked_for_again(self):
        met = []

        def once(route):
            met.append(route)
            return refuse(route) if len(met) == 1 else route.fallback()
        page = self.page({"**/pack-groundWorker.*.js": once}, init=QUICK)
        self.open(page, f"?line={LINE}")
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        self.assertGreater(len(met), 1)
        self.assertEqual(page.evaluate("() => window.groundTiles.failed.size"), 0)

    def test_an_errors_line_leads_to_the_module(self):
        page = self.page(init="")
        self.open(page, f"?line={LINE}")
        build = pack_code.hash_of(pack_code.served(pack_code.ROOT))
        # (src/patient.js fetches with an address it cannot read: the stack names the pack's line)
        stack = page.evaluate("""async () => { const { patient } = await import('/src/patient.js'), f = window.fetch;
          window.fetch = () => { const e = new Error('thrown here'); window.stack = e.stack; window.fetch = f; throw e; };
          await patient('/README.md').catch(() => {}); return window.stack; }""")
        at = re.search(rf"(pack-game\.{build}\.js:\d+)", stack)
        self.assertTrue(at, stack)
        got = subprocess.run([sys.executable, "-I", os.path.join(pack_code.ROOT, "tools", "pack_code.py"), "--where", at[1]], capture_output=True, text=True).stdout
        m = re.fullmatch(r"src/patient\.js:(\d+)\s*", got)
        self.assertTrue(m, got)
        with open(os.path.join(pack_code.ROOT, "src", "patient.js"), encoding="utf-8") as fh:
            self.assertIn("fetch(", fh.read().split("\n")[int(m[1]) - 1])


@unittest.skipUnless(HERE and CITY, "needs data/ (python -I tools/snapshot.py data-fetch)")
class Drive(unittest.TestCase):  # (test_repeat starts a browser of its own)
    def test_a_drive_is_the_plain_modules(self):
        packed, errors = test_repeat.drive("22", 1, 1000)
        os.environ["TRAM_PACKED"] = "0"
        try:
            plain, _ = test_repeat.drive("22", 1, 1000)
        finally:
            os.environ["TRAM_PACKED"] = "1"
        self.assertEqual(errors, [])
        self.assertGreater(len(packed["marks"]), 10)
        self.assertEqual(packed, plain)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(1500, exit=True)
    unittest.main()
