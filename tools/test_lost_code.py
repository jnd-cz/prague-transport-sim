# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's scripts and workers that never answer (#1590; src/later.js, src/boot.js, src/groundFile.js Pool):
python -P -E tools/test_lost_code.py

The Base fixture runs sync_playwright on a free port in an exclusive browser turn.
A script held back for good, for a while or refused; a ground worker whose script does not come, or that falls silent.
"""
import faulthandler
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_lost_files import ALONE, ENDED, HERE, LINE, MENU, PACKED, Base  # noqa: E402

QUICK = "window.patience = { quiet: 2, pauses: [0.2, 0.4], again: [1, 2], code: 3, work: 4, boot: 3 };"
# the first worker takes its first five messages and is silent from then on, as one the system ended
SILENT = QUICK + """{ const K = window.Worker; let n = 0;
  window.Worker = class extends K { constructor(...a) { super(...a); this.nth = n++; this.sent = 0; } postMessage(...a) { if (this.nth || ++this.sent <= 5) super.postMessage(...a); } }; }"""


class BridgeCode(Base):
    @unittest.skipIf(PACKED, ALONE)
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
                self.assertEqual(self.errors, [])

    def test_a_late_failure_releases_the_bridge_and_pid_board_before_retry(self):
        page = self.page(init=QUICK)
        page.goto(self.url + "/tools/bench/tile_container.html?gfx=")
        page.evaluate("""async () => {
          const { TileObjects } = await import('/src/tileObjects.js'), T = await import('three');
          const t = { e: 0, n: 0, objects: {}, decks: {}, box: [0, -10, 12, 10] };
          const o = window.testObjects = new TileObjects(new T.Group(), { layers: {}, tiles: [t] },
            { drawn: new Map([['0,0', true]]) });
          const edge = { id: 'test', profile: 'iron', pitch: 2, axis: [0, 0, 12, 0], level: [[0, 201], [12, 201]],
                         left: [[[0, 7], [12, 7]]], right: [[[0, -7], [12, -7]]] };
          const buf = new Float32Array([0, 7, 201, 12, 7, 201, 12, 5, 201]).buffer;
          const header = { o: [0, 0, 0], runs: [[3, 80, 80, 80]], classes: ['sidewalk'], edges: [edge] };
          const board = { id: 'test', x: 0, y: 0, z: 201, h: 0, across: 4, back: 8 };
          o._file = async () => ({ layer: k => k === 'decks' ? { header, at: 0, end: buf.byteLength, buf } :
            k === 'platforms' ? { header: { boards: [board] } } : k === 'buildings' ? {} : null });
          o._platforms = () => [new T.Group()];
          window.counts = () => [o.bridgeEdges.size, o.bridgeLamps.size, o.bridgeHeads.tiles.size, o.pid.placements.size];
          o._buildings = () => { window.beforeFailure = counts(); throw new Error('test failure after boards'); };
          o.tick();
        }""")
        page.wait_for_function("() => testObjects.settled", timeout=15000)
        self.assertEqual(page.evaluate("() => [window.beforeFailure, counts(), testObjects.levels.sets.length]"),
                         [[1, 1, 1, 1], [0, 0, 0, 0], 0])
        page.evaluate("() => { testObjects._buildings = () => []; testObjects.tick(performance.now() + 31000); }")
        page.wait_for_function("() => testObjects.settled", timeout=5000)
        self.assertEqual(page.evaluate("() => [counts(), testObjects.held.size]"), [[1, 1, 1, 1], 1])
        page.evaluate("() => { testObjects.tiles.drawn.clear(); testObjects.tick(); }")
        self.assertEqual(page.evaluate("counts()"), [0, 0, 0, 0])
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
                page = self.page({"**/*groundWorker*.js": once}, init=QUICK)
                self.start(page)
                self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
                self.assertIn("src/groundWorker.js", [f for f, _ in self.lost(page)])
                self.assertEqual(page.evaluate("() => window.groundTiles.failed.size"), 0)

    def test_workers_that_never_come_stop_the_start_with_a_word(self):
        page = self.page({"**/*groundWorker*.js": lambda r: r.abort("connectionrefused")}, init=QUICK)
        self.start(page)
        self.assertFalse(page.evaluate(MENU))
        self.assertIn("the ground's worker: ", page.inner_text("#loadStep"))

    def test_a_worker_that_falls_silent_is_replaced(self):
        page = self.page(init=SILENT)
        self.start(page)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        self.assertIn(["src/groundWorker.js", "no answer for 4 s"], self.lost(page))

    @unittest.skipIf(PACKED, ALONE)
    def test_the_game_s_own_script_held_back_is_said_and_still_starts_it(self):
        held = []
        page = self.page({"**/src/game.js": lambda r: held.append(r)}, init=QUICK)
        self.start(page, "() => document.getElementById('loadPct').textContent === 'Cannot start'")
        self.assertIn("The game's code did not load", page.inner_text("#loadStep"))
        held[0].fallback()
        page.wait_for_function(MENU, timeout=180000)
        self.assertEqual(self.errors, [])


# A small tile with one platform and a building made after its boards. Exercise
# the real _load, with either a legacy sign or a rebuilt board (#1572).
TILE = """async (legacy) => {
  const { TileObjects } = await import('/src/tileObjects.js'), T = await import('three');
  const o = new TileObjects(new T.Group(), { tiles: [], layers: {} }, {});
  const id = 'U1040Z4P', rec = { id, x: 0, y: 0, z: 200, h: 0, name: 'Anděl' };
  const header = legacy ? { signs: [rec] } : { boards: [{ ...rec, across: 4, back: 8 }] };
  Object.assign(o.pid, { graph: tileObjects.pid.graph, sites: { [id]: {} }, placement: tileObjects.pid.placement });
  o._file = () => ({ layer: k => k === 'platforms' ? { header } : k === 'buildings' ? {} : null });
  const platform = new T.Group(), building = new T.Group();
  o._platforms = () => [platform];
  o._buildings = () => [building];
  const made = await o._load('1,1');
  return [made.includes(platform), made.includes(building), made.some(m => m.isLOD), o.pid.placements.size];
}"""


@unittest.skipUnless(HERE, f"needs data/line{LINE}.json (python -I tools/snapshot.py data-fetch)")
class Boards(Base):
    @unittest.skipIf(PACKED, ALONE)
    def test_refused_models_cost_the_city_neither_menu_nor_tile(self):
        page = self.page({"**/stopModels.js": lambda r: r.abort("connectionrefused")}, init=QUICK)
        page.goto(f"{self.url}/?line=city", wait_until="commit")
        page.wait_for_function(ENDED, timeout=180000)
        self.assertTrue(page.evaluate(MENU), page.inner_text("#loadStep"))
        self.assertIn("stopModels.js", page.inner_text("#missNote-menu"))
        self.assertEqual(page.evaluate(TILE, False), [True, True, False, 0])
        self.assertEqual(self.errors, [])

    @unittest.skipIf(PACKED, ALONE)
    def test_silent_matrix_does_not_hold_the_line_shift(self):
        page = self.page({"**/matrixSurface.js": lambda r: None}, init=QUICK)
        page.goto(f"{self.url}/?line={LINE}", wait_until="commit")
        page.wait_for_function(MENU, timeout=180000)
        page.evaluate("() => { window.headless = true; window.startRun().then(() => window.started = true); }")
        page.wait_for_function("() => window.started && window.game", timeout=120000)
        self.assertTrue(page.evaluate("() => missingParts.has('matrixSurface.js')"))
        self.assertEqual(page.evaluate(TILE, False), [True, True, False, 0])
        self.assertEqual(self.errors, [])

    @unittest.skipIf(PACKED, ALONE)
    def test_missing_board_code_and_font_leave_the_line_and_other_objects(self):
        def refuse(route):
            route.abort("connectionrefused")

        page = self.page({"**/pidBoards.js": refuse, "**/tramMatrix.js": refuse}, init=QUICK)
        warnings = []
        page.on("console", lambda m: warnings.append(m.text) if "Could not load tram display lettering" in m.text else None)
        page.goto(f"{self.url}/?line={LINE}", wait_until="commit")
        page.wait_for_function(MENU, timeout=180000)
        targets = page.evaluate("""async () => {
          window.headless = true;
          const R = window.renderer, compile = R.compile, targets = new Set();
          R.compile = function (group, camera, scene) {
            if (scene?.isScene) targets.add(this.getRenderTarget());
            return compile.call(this, group, camera, scene);
          };
          try { await window.startRun(); } finally { R.compile = compile; }
          return [targets.has(null), targets.has(window.mirror.target)];
        }""")
        self.assertEqual(targets, [True, True])
        self.assertEqual(page.evaluate(TILE, False), [True, True, False, 0])
        self.assertTrue(page.evaluate("() => missingParts.has('pidBoards.js')"))
        page.evaluate("""async () => {
          const { loadSignFont } = await import('/src/passengerSigns.js');
          for (let frame = 0; frame < 20; frame++) await loadSignFont();
        }""")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(self.errors, [])

    def test_lost_placement_leaves_the_tile_and_recovers_on_a_later_read(self):
        available = False
        requests = []

        def placement(route):
            requests.append(available)
            if available:
                route.fallback()
            else:
                route.abort("connectionrefused")

        page = self.page({"**/city.placement.json": placement}, init=QUICK + "window.patience.anew = 0.1;")
        page.goto(f"{self.url}/?line=city", wait_until="commit")
        page.wait_for_function(MENU, timeout=180000)
        self.assertEqual(page.evaluate(TILE, True), [True, True, False, 0])
        self.assertIn(False, requests)
        self.assertEqual(page.evaluate(TILE, False), [True, True, True, 1])
        available = True
        page.wait_for_timeout(200)
        self.assertEqual(page.evaluate(TILE, True), [True, True, True, 1])
        self.assertTrue(page.evaluate("() => tileObjects.pid.placement() === tileObjects.pid.placement()"))
        self.assertEqual(requests.count(True), 1)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    faulthandler.dump_traceback_later(900, exit=True)
    unittest.main()
