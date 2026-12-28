# SPDX-License-Identifier: AGPL-3.0-or-later
"""The lint's overhead line beside a junction's web (tools/lint.js catenarySpans, #1234): a rope vouches for the wires
between its ends, a track past them for itself by a hold of its own near enough along it, and the older checks stay.
Run with python -P -E tools/test_lint_catenary.py. No map data needed.
"""
import faulthandler
import os
from pathlib import Path
import re
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
from headless import serve, stop_server  # noqa: E402

# Two tracks east, 4 m apart: ours (edge 0) along y 0, the other of two edges (1, 2) end to end at x 50 along y 4, and
# a third (3) that starts at the same place but no tram goes on to from 1. A rope's span on ours at s 40, its ends 3 m
# either side, with the holds given on the others.
CHECK = """async ([supports, span]) => {
  const { catenarySpans } = await import('/tools/lint.js'), { TrackGraph } = await import('/src/trackGraph.js');
  const mm = (pts) => pts.flat().map((v) => v * 1000);
  const graph = new TrackGraph({ format: 1, build: 'x', nodes: { xy: mm([[0, 0], [100, 0], [0, 4], [50, 4], [100, 4], [50, 40]]), kind: [] },
    edges: { a: [0, 2, 3, 3], b: [1, 3, 4, 5], length: [100000, 50000, 50000, 36000], xy: [mm([[0, 0], [100, 0]]), mm([[0, 4], [50, 0]]), mm([[50, 4], [50, 0]]), mm([[50, 4], [0, 36]])] },
    passes: [1, 1, 2, 0] });
  const route = { offset: (s, lat) => ({ x: s, y: lat }), catenary: [{ s: 40, z: 0, tracksLat: [0, 4], attach: [6.3, 6.3], loose: 1, ...span }] };
  const real = window.fetch;
  window.fetch = async (url, o) => String(url).endsWith('city.placement.json') ? { json: async () => ({ supports }) } : real(url, o);
  try { const r = await catenarySpans({ route, data: { trackGraph: graph } }); return [r.count, r.places?.[0]?.info ?? null]; } finally { window.fetch = real; }
}"""
ROPE = [[40, 3, 2, [[0, 40, 1, 3]]], [40, -3, 2, [[0, 40, -1, 3]]]]             # (both ends in the air)
WEB = {"L": {"wall": True, "lat": 3, "sl": 3, "x": 40, "y": 3}, "R": {"wall": True, "lat": 3, "sl": -3, "x": 40, "y": -3}}


def other(edge, m):
    return [45, 9, 0, [[edge, m, 1, 5]]]


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.goto(f"{url}/README.md")
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        cls.page.set_content(re.search(r'<script type="importmap">.*?</script>', html, re.S)[0])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)

    def check(self, supports, **span):
        return self.page.evaluate(CHECK, [supports, {**WEB, **span}])

    def test_the_track_beside_a_rope_hangs_from_its_own_hold(self):
        self.assertEqual(self.check([*ROPE, other(1, 30)]), [0, None])
        self.assertEqual(self.check([*ROPE, other(1, 28)]), [0, None])          # (12 m back along it)
        self.assertEqual(self.check([*ROPE, other(2, 2)]), [0, None])           # (12 m on, over the joint)

    def test_with_no_hold_of_its_own_near_it_is_a_hole(self):
        n, info = self.check(ROPE)
        self.assertEqual(n, 1)
        self.assertIn("beside a web's rope with no hold within 12.5 m", info)
        self.assertEqual(self.check([*ROPE, other(1, 27)])[0], 1)               # (13 m back)
        self.assertEqual(self.check([*ROPE, other(2, 3)])[0], 1)                # (13 m on)
        self.assertEqual(self.check([*ROPE, other(3, 1)])[0], 1)                # (11 m, on a track no tram goes on to)

    def test_a_rope_over_both_tracks_holds_both(self):
        self.assertEqual(self.check(ROPE, L={**WEB["L"], "lat": 5, "sl": 5}), [0, None])

    def test_a_span_that_is_no_rope_still_needs_an_arm_over_each_track(self):
        poles = [[40, 3, 0, [[0, 40, 1, 3]]], [40, -3, 0, [[0, 40, -1, 3]]], other(1, 40)]
        n, info = self.check(poles)
        self.assertEqual(n, 1)
        self.assertIn("1 track with no span or arm over the wire", info)

    def test_a_rope_under_the_wire_is_found_too(self):
        n, info = self.check([*ROPE, other(1, 40)], attach=[5.0, 5.0])
        self.assertEqual(n, 1)
        self.assertIn("over the contact wire", info)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(120, exit=True)
    unittest.main()
