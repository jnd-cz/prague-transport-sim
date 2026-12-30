# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's scripts and workers that never answer (#1590; src/later.js, src/boot.js, src/groundFile.js Pool):
python -P -E tools/test_lost_code.py

A script held back for good, for a while or refused; a ground worker whose script does not come, or that falls silent.
"""
import faulthandler
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_lost_files import ENDED, HERE, LINE, MENU, Base  # noqa: E402

QUICK = "window.patience = { quiet: 2, pauses: [0.2, 0.4], again: [1, 2], code: 3, work: 4, boot: 3 };"
# the first worker takes its first five messages and is silent from then on, as one the system ended
SILENT = QUICK + """{ const K = window.Worker; let n = 0;
  window.Worker = class extends K { constructor(...a) { super(...a); this.nth = n++; this.sent = 0; } postMessage(...a) { if (this.nth || ++this.sent <= 5) super.postMessage(...a); } }; }"""


class BridgeCode(Base):  # Base launches Chromium through sync_playwright (tools/test_all.py).
    def test_refused_or_silent_bridge_modules_leave_the_deck_and_the_other_samples(self):
        for how in ("refused", "held"):
            with self.subTest(how=how):
                def lose(route, how=how):
                    if how == "refused":
                        route.abort("connectionrefused")

                page = self.page({"**/bridgeModels.js": lose, "**/lampMaterials.js": lose}, init=QUICK)
                page.goto(self.url + "/tools/bench/tile_container.html?gfx=")
                page.evaluate("""async () => {
                  const { TileObjects } = await import('/src/tileObjects.js'), THREE = await import('three');
                  const key = '0,0', t = { e: 0, n: 0, objects: {}, decks: {} };
                  const o = window.testObjects = new TileObjects(new THREE.Group(), { layers: {}, tiles: [t] },
                    { drawn: new Map([[key, true]]) });
                  const buf = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]).buffer;
                  const header = { o: [0, 0, 0], runs: [[3, 80, 80, 80]], classes: ['deck'], edges: [{}] };
                  o._file = async () => ({ layer: k => k === 'decks' ? { header, at: 0, end: buf.byteLength, buf } : null });
                  window.normal = (await o.samples()).length;
                  o.hasEdges = true;
                  o.samples().then(ms => window.warmed = ms.length);
                  o.tick();
                }""")
                page.wait_for_function("() => window.warmed && testObjects.settled", timeout=15000)
                self.assertEqual(page.evaluate("""() => [warmed === normal, testObjects.held.get('0,0')?.[0].userData.part,
                    testObjects.failed.size, missingParts.has('bridgeModels.js'), missingParts.has('lampMaterials.js')]"""),
                                 [True, "decks", 0, True, True])
                # A later failure after registering heads must leave nothing behind for the next attempt.
                page.evaluate("""() => {
                  const o = testObjects;
                  o.tiles.drawn.clear(); o.tick();
                  o._load = async k => {
                    o.bridgeEdges.set(k, {}); o.bridgeLamps.set(k, []);
                    o.bridgeHeads = { set(key, records) { window.released = key === k && records === null; } };
                    throw new Error('test failure after head registration');
                  };
                  o.tiles.drawn.set('0,0', true); o.tick();
                }""")
                page.wait_for_function("() => testObjects.settled", timeout=5000)
                self.assertEqual(page.evaluate("""() => [window.released, testObjects.bridgeEdges.size,
                    testObjects.bridgeLamps.size, testObjects.failed.size]"""), [True, 0, 0, 1])
                self.assertEqual(self.errors, [])


@unittest.skipUnless(HERE, f"needs data/line{LINE}.json (python -I tools/snapshot.py data-fetch)")
class Code(Base):
    def start(self, page, until=ENDED):
        page.goto(f"{self.url}/?line={LINE}", wait_until="commit")
        page.wait_for_function(until, timeout=180000)

    def lost(self, page):
        return page.evaluate("async () => (await import('/src/patient.js')).lost.map((x) => [x.file, x.why])")

    def test_three_js_s_loader_that_never_comes_costs_the_models_only(self):
        page = self.page({"**/GLTFLoader.js": lambda r: None}, init=QUICK)
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        self.assertIn("the models of trams, cars and people", page.inner_text("#missNote-menu"))
        self.assertIn(["GLTFLoader.js", "no answer for 3 s"], self.lost(page))

    def test_a_worker_whose_script_is_refused_or_held_is_replaced(self):
        for how in ("refused", "held"):
            with self.subTest(how):
                met = []

                def once(route, how=how, met=met):
                    met.append(route)
                    if len(met) > 1:
                        route.fallback()
                    elif how == "refused":
                        route.abort("connectionrefused")
                page = self.page({"**/groundWorker.js": once}, init=QUICK)
                self.start(page)
                self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
                self.assertIn("src/groundWorker.js", [f for f, _ in self.lost(page)])
                self.assertEqual(page.evaluate("() => window.groundTiles.failed.size"), 0)

    def test_workers_that_never_come_stop_the_start_with_a_word(self):
        page = self.page({"**/groundWorker.js": lambda r: r.abort("connectionrefused")}, init=QUICK)
        self.start(page)
        self.assertFalse(page.evaluate(MENU))
        self.assertIn("the ground's worker: ", page.inner_text("#loadStep"))

    def test_a_worker_that_falls_silent_is_replaced(self):
        page = self.page(init=SILENT)
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        self.assertIn(["src/groundWorker.js", "no answer for 4 s"], self.lost(page))

    def test_the_game_s_own_script_held_back_is_said_and_still_starts_it(self):
        held = []
        page = self.page({"**/src/game.js": lambda r: held.append(r)}, init=QUICK)
        self.start(page, "() => document.getElementById('loadPct').textContent === 'Cannot start'")
        self.assertIn("The game's code did not load", page.inner_text("#loadStep"))
        held[0].fallback()
        page.wait_for_function(MENU, timeout=180000)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    faulthandler.dump_traceback_later(900, exit=True)
    unittest.main()
