# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cars that change lane to reach their turn (#1508, src/laneChange.js), on streets built in code
(tools/bench/lane_scenes.js): python -P -E tools/test_lane_change.py (own free-port server).

Each rule is played twice: as it is, and in a page whose src/laneChange.js is served with that rule taken out
(WITHOUT), where the scene must come out the other way: a scene that passes without its rule proves nothing."""
import faulthandler
import json
import os
import re
import sys
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
from headless import serve, stop_server  # noqa: E402

os.environ["TRAM_PACKED"] = "0"  # (a module with a rule taken out is put in place of the game's: as modules alone, #1682)

ROOT = Path(__file__).resolve().parent.parent
# a rule -> the text of src/laneChange.js that is it, and the text without it
WITHOUT = {
    "the car behind": ("roomBehind(v, vo, k)", "-1e9"),
    "a full lane": ("if (!this._carsLeaveRoom(c, B, sB, v, k, live, w.side, long)) return", "if (false) return"),
    "what stands in its way": ("ob.gap < roomOver(first, ob.v)", "false"),
    "a queue on the other lane": ("roomOver(long, vo, HALT)", "0"),
    "the old half change": ("roomOver(long, vo, HALT)", "taperOf(v, 3.2) / 2 + 8 - vo * vo / 4"),
    "holding speed": ("return c.change.limit;", "return Infinity;"),
    "giving up": ("w.dist < w.n * WIDE * SLOW + CLEAR && !c.change", "false"),
    "the island": ("if (!(g0 <= ADJOIN &&", "if (false && !(g0 <= ADJOIN &&"),
    "the tram": ("const rails = this._trams(c, x, y);", "const rails = 0;"),
    "the bold driver": ("(bold ? TRAM_BOLD : TRAM_SECS)", "TRAM_SECS"),
    "the held stop": ("if (this._stopHeld(c, B, sB)) return", "if (false) return"),
    "the lower number first": ("o.id < c.id", "false"),
    "falling in behind": ("Math.min(w.slow, (w.dist - CLEAR) / (w.n * WIDE))", "(w.dist - CLEAR) / (w.n * WIDE)"),
    "signalling first": ("clock - w.since < SIGNAL || ", ""),
}
LEFT, AHEAD, RIGHT = 2, 1, 3


class LaneChange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(240, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.code = (ROOT / "src" / "laneChange.js").read_text(encoding="utf-8")
        cls.importmap = re.search(r'<script type="importmap">.*?</script>', (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
        cls.pages = {}

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def page(self, without=None):
        """The scenes' page, with one rule out of src/laneChange.js where asked."""
        if without not in self.pages:
            page = self.browser.new_page()
            page.route("**/lane-change-test", lambda r: r.fulfill(body=self.importmap, content_type="text/html"))
            if without:
                rule, none = WITHOUT[without]
                self.assertEqual(self.code.count(rule), 1, f"the rule's text in src/laneChange.js: {without}")
                body = self.code.replace(rule, none)
                page.route("**/src/laneChange.js", lambda r: r.fulfill(body=body, content_type="text/javascript"))
            page.goto(self.url + "/lane-change-test")
            page.evaluate("async () => { window.L = await import('/tools/bench/lane_scenes.js'); }")
            self.pages[without] = page
        return self.pages[without]

    def play(self, name, without=None, **args):
        return self.page(without).evaluate("([n, a]) => window.L.play(n, a)", [name, args])

    def clean(self, r):
        self.assertEqual((r["hits"], r["overlaps"]), ([], []))

    def test_december_28_limits(self):
        actual = self.page().evaluate("""async () => {
          const { EARLY, tramLeavesRoom } = await import('/src/laneChange.js');
          return [EARLY, ...[false, true].flatMap(bold => [1, 10].flatMap(speed => {
            const m = speed === 1 ? 12 : bold ? 30 : 60;
            return [m - 0.01, m].map(d => tramLeavesRoom(d, speed, bold));
          }))];
        }""")
        self.assertEqual(actual, [150] + [False, True] * 4)

    def test_a_car_goes_over_and_makes_its_turn_after_signalling(self):
        r = self.play("free")
        self.clean(r)
        self.assertEqual((r["took"], r["counts"]["made"], r["counts"]["missed"]), (LEFT, 1, 0))
        self.assertGreaterEqual(r["began"] - r["blink"], 1.45)
        self.assertGreater(r["slowest"], 4)
        r = self.play("free", without="signalling first")
        self.assertLess(r["began"] - r["blink"], 1)

    def test_it_lets_the_car_behind_on_the_other_lane_by(self):
        r = self.play("behind")
        self.clean(r)
        self.assertEqual((r["took"], r["counts"]["refused"]["car"]), (LEFT, 1))
        self.assertGreater(r["room"], 4)
        bad = self.play("behind", without="the car behind")
        # (it goes in after that one; without the rule it cuts in close before it)
        self.assertIsNone(r["cut"])
        self.assertLess(bad["cut"], 13 * 1.2)

    def test_with_no_room_it_takes_its_own_lanes_way_and_never_stands(self):
        r = self.play("full")
        self.clean(r)
        self.assertEqual((r["took"], r["counts"]["made"], r["counts"]["missed"]), (AHEAD, 0, 1))
        self.assertGreater(r["slowest"], 3)
        # Without the rule it starts into the queue and can stall before handover.
        self.assertEqual(r["counts"]["started"], 0)
        self.assertGreater(self.play("full", without="a full lane")["counts"]["started"], 0)
        self.assertEqual(self.play("full", without="giving up")["counts"]["missed"], 0)

    def test_it_goes_over_neither_into_the_car_ahead_nor_half_across_behind_a_queue(self):
        for other in (False, True):
            r = self.play("queue", other=other)
            self.clean(r)
            self.assertEqual((r["took"], r["counts"]["made"], r["across"]), (LEFT, 1, 0), f"other lane: {other}")
        # (without: round the corner of the one on its own lane, into it; 15 s across both behind the one on the other)
        self.assertNotEqual(self.play("queue", without="what stands in its way")["overlaps"], [])
        self.assertGreater(self.play("queue", without="a queue on the other lane", other=True)["across"], 100)

    def test_slow_approach_to_a_standing_queue(self):
        for gap, speed in ((12, 2.5), (12.01, 2.5), (14, 3.5), (15, 2.5)):
            with self.subTest(gap=gap, speed=speed):
                args = dict(other=True, gap=gap, speed=speed)
                r = self.play("queue", **args)
                self.clean(r)
                self.assertEqual(r["across"], 0)
                # It may pass the standing car before moving over.
                self.assertGreater(r["beganAt"], -60)
                self.assertEqual(r["counts"]["refused"]["car"], 1)
                # Exactly 12 m can round either way in the projection onto the other lane.
                if gap > 12:
                    old = self.play("queue", without="the old half change", **args)
                    self.assertGreater(old["across"], 100, old)
        # With enough room it may go over before the queue moves.
        room = self.play("queue", other=True, gap=26, speed=2.5)
        self.assertLess(room["began"], 1)
        self.assertEqual(room["across"], 0)

    def test_speed_until_handover_and_count_only_actual_transfers(self):
        for rule, expected in ((None, True), ("holding speed", False)):
            r = self.play("shortEdge", without=rule)
            self.assertTrue(r["began"])
            self.assertEqual(r["counts"]["started"], 1)
            self.assertEqual(r["countedAtStart"], 0)
            self.assertEqual(r["transferred"], expected)
            self.assertEqual(r["counts"]["made"], int(expected))

    def test_passing_respects_both_physical_ends_of_the_strip(self):
        for direction in (1, -1):
            got = self.page().evaluate("dir => L.passingRoom(dir)", direction)
            self.assertEqual(got, [False, True, False])

    def test_tram_behind_on_the_second_pass_of_the_same_track(self):
        got = self.page().evaluate("""async () => {
          const { lineGraph, trackView } = await import('/src/trackView.js');
          const { graph, routes } = lineGraph([[[0,0],[100,0]]]);
          const piece = routes[0].pieces[0];
          const r = {pieces: [piece, {...piece, s0: 2000, s1: 2100}]};
          const rt = trackView(graph, () => r), { T } = L.SCENES.free();
          const c = T.cars[0];
          c.bold = false;
          const check = s => T.turns._tram(c, 80, 0, rt, {s, v: 8, length: 15}, []);
          return [rt.nearest(80, 0).s, check(2060), check(2010), check(60)];
        }""")
        self.assertEqual(got, [80, -1, 1, -1])

    def test_it_does_not_go_over_round_a_car_half_in_its_strip(self):
        r = self.play("half")
        self.clean(r)
        self.assertEqual((r["took"], r["counts"]["made"]), (RIGHT, 1))
        self.assertGreater(r["began"], 15)
        self.assertNotEqual(self.play("half", without="what stands in its way")["overlaps"], [])

    def test_no_car_goes_over_an_island(self):
        r = self.play("island")
        self.clean(r)
        self.assertEqual(r["took"], LEFT)
        self.assertLessEqual(r["worst"], 0.6)
        self.assertGreater(self.play("island", without="the island")["worst"], 1)

    def test_the_tram_on_the_rails_goes_first_and_a_bold_driver_cuts_in_before_it(self):
        calm = self.play("tram", behind=30)
        self.clean(calm)
        self.assertEqual(calm["counts"]["refused"]["tram"], 1)
        self.assertTrue(calm["tram"] is None or calm["tram"] < 0 or calm["tram"] >= 48, calm)
        bold = self.play("tram", behind=30, bold=True)
        self.clean(bold)
        self.assertEqual((bold["took"], bold["counts"]["rails"]), (LEFT, 1))
        self.assertTrue(20 < bold["tram"] < 48, bold)
        self.assertEqual(self.play("tram", without="the bold driver", behind=30, bold=True)["counts"]["refused"]["tram"], 1)
        # (nor beside it, however bold)
        beside = self.play("tram", behind=-4, bold=True)
        self.clean(beside)
        self.assertEqual(beside["counts"]["refused"]["tram"], 1)
        self.assertEqual(self.play("tram", without="the tram", behind=30)["counts"]["refused"]["tram"], 0)

    def test_a_stop_a_tram_holds_keeps_it_out_of_the_lane(self):
        r = self.play("stop")
        self.assertEqual(r["counts"]["refused"]["stop"], 1)
        self.assertTrue(r["beganAt"] is None or r["beganAt"] > -60, r)
        self.assertLess(self.play("stop", without="the held stop")["beganAt"], -60)

    def test_two_cars_do_not_take_one_place_from_both_sides(self):
        r = self.play("middle")
        self.clean(r)
        self.assertEqual((r["a"]["took"], r["b"]["took"], r["counts"]["made"]), (AHEAD, AHEAD, 2))
        self.assertGreater(abs(r["a"]["began"] - r["b"]["began"]), 0.5)
        # (side by side at one speed: the second slows to fall in behind; without that it never gets over)
        self.assertEqual(self.play("middle", without="falling in behind")["counts"]["missed"], 1)
        self.assertNotEqual(self.play("middle", without="the lower number first")["overlaps"], [])

    def test_a_turn_lane_nothing_leads_into_gets_its_cars_only_with_the_switch_on(self):
        off, on = self.play("pocket", on=False), self.play("pocket", on=True)
        self.assertEqual((off["went"][str(LEFT)], off["counts"], off["game"]), (0, None, None))
        self.clean(on)
        self.assertGreater(on["went"][str(LEFT)], on["fed"] * 0.15)
        self.assertGreater(on["went"][str(AHEAD)], on["fed"] * 0.3)
        self.assertEqual(on["stood"], 0)
        self.assertEqual(on["game"], on["counts"])

    def test_at_a_read_turn_lane_the_turn_gets_cars_and_none_leaves_the_lanes(self):
        # (Prague's own: the lane begins on the way to the stop line and nothing leads into it; edge 35574 is its turn)
        doc = json.loads((ROOT / "tools" / "bench" / "lane_place.json").read_text(encoding="utf-8"))
        off, on = (self.play("place", doc=doc, on=k) for k in (False, True))
        self.assertEqual(off["went"].get("35574", 0), 0)
        self.clean(on)
        self.assertGreater(on["went"].get("35574", 0), on["fed"] * 0.1)
        self.assertTrue(on["there"], "a change onto the lane before it begins")
        self.assertLessEqual(on["gap"], 0.6)

    def test_a_seed_gives_the_same_run_in_any_order_of_the_cars(self):
        differ = """([a, b]) => { const A = window.L.states('pocket', a), B = window.L.states('pocket', b);
          let n = Math.abs(A.length - B.length); for (let k = 0; k < A.length; k++) n += A[k] !== B[k]; return n; }"""
        page = self.page()
        self.assertEqual(page.evaluate(differ, [{"t": 90}, {"t": 90}]), 0)
        self.assertEqual(page.evaluate(differ, [{"t": 90}, {"t": 90, "reverse": True}]), 0)
        self.assertGreater(page.evaluate(differ, [{"t": 90}, {"t": 90, "seed": 2}]), 0)


if __name__ == "__main__":
    unittest.main()
