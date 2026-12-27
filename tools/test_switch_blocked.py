# SPDX-License-Identifier: AGPL-3.0-or-later
"""A facing switch set against the route, its record's s a few cm before the graph's node (src/game.js _updateSwitches,
#733): at a creep the tram's s passes the record a step before its place reaches the node and stands blocked at the
switch's tip. The game takes the wrong switch's reset then too: the tram set back 0.3 m before the switch, standing, the
switch set to the route's leg, the penalty once; before, the switch was marked passed and the tram stood there for good
(line 22 s 16337, node 1375, seed 6 in autumn on the second pack).

    python -P -E tools/test_switch_blocked.py
A browser test on line 22's page (about a minute): needs data/line22.json and the city's graph.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import headless  # noqa: E402

CASE = """async () => {
  await window.startRun({ seed: 1, startStop: 0, autopilot: false, autoSwitch: false });
  const g = window.run.game, tram = g.tram, place = tram.place;
  // a facing switch on the graph worked by its contact, well ahead of the start
  const sw = g.switches.find((x) => x.pieces && x.graph && !x.auto && x.s > tram.s + 300);
  if (!sw) return { none: true };
  const gr = place.route, piece = gr.pieces[sw.pieces[0]], node = piece.s1, other = sw.graph.legs.find((z) => z !== piece.leg);
  // (the record's s 0.1 m before the node: at line 22's node 1375 it lay 0.1 m before it)
  sw.s = node - 0.1;
  const penalties = () => (g.penalties || []).filter((p) => p.kind === 'switch' || p.why === 'switch').length;
  const before = { pen: g.score, clock: g.clock };
  tram.s = node - 0.5; tram.v = 1.2;
  sw.passedContact = true; sw.passed = false;
  sw.graph.request(other);                  // (set against the route, as a contact passed coasting sets it)
  const against = sw.graph.set === other;
  // a step at a creep: the front past the record's s, the place short of the node
  let prev = tram.s;
  place.advance(0.45);
  g._updateSwitches(prev);
  const first = { passed: sw.passed, blocked: place.blocked, s: +tram.s.toFixed(3), score: g.score };
  // the next step: the place reaches the node and stands blocked at the switch's tip
  prev = tram.s;
  place.advance(0.3);
  const atTip = { blocked: place.blocked !== null, s: +tram.s.toFixed(3) };
  g._updateSwitches(prev);
  const after = { blocked: place.blocked, s: +tram.s.toFixed(3), v: tram.v, set: sw.graph.set === piece.leg, score: g.score, clock: g.clock };
  // and again: nothing more (the place no longer blocked, the switch passed)
  prev = tram.s;
  g._updateSwitches(prev);
  const again = { score: g.score, clock: g.clock };
  return { node, swS: sw.s, against, before, first, atTip, after, again };
}"""


class SwitchBlocked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.errors = []
        p, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                browser, _ = gpu.launch(pw)
                try:
                    page = browser.new_page()
                    page.on("pageerror", lambda e: cls.errors.append(str(e)))
                    page.goto(f"{url}/index.html?line=22", timeout=180000)
                    page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && !!window.startRun",
                                           timeout=400000, polling=1000)
                    cls.r = page.evaluate(CASE)
                finally:
                    browser.close()
        finally:
            headless.stop_server(p)
        print(json.dumps(cls.r))

    def test_case_set_up(self):
        self.assertNotIn("none", self.r)
        self.assertTrue(self.r["against"])
        self.assertTrue(self.r["atTip"]["blocked"])

    def test_first_step_passes_with_nothing_wrong(self):
        """The front past the record, the place short of the node: marked passed, no penalty yet (as before)."""
        f = self.r["first"]
        self.assertTrue(f["passed"])
        self.assertIsNone(f["blocked"])
        self.assertEqual(f["score"], self.r["before"]["pen"])

    def test_blocked_at_the_tip_is_reset(self):
        """Blocked at the tip of a switch already passed: set back 0.3 m before the record, standing, the switch in the
        route's leg, the penalty and the 30 s taken once."""
        a = self.r["after"]
        self.assertIsNone(a["blocked"])
        self.assertAlmostEqual(a["s"], self.r["swS"] - 0.3, places=3)
        self.assertEqual(a["v"], 0)
        self.assertTrue(a["set"])
        self.assertLess(a["score"], self.r["before"]["pen"])
        self.assertAlmostEqual(a["clock"] - self.r["before"]["clock"], 30, places=3)
        self.assertEqual(self.r["again"], {"score": a["score"], "clock": a["clock"]})

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
