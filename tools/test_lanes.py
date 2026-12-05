# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cars' lanes check (tools/bench/lanes.js, #1018) on made-up lanes and street surfaces:
python -P -E tools/test_lanes.py."""
import faulthandler
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server, judge  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

# straight lanes along x on a made-up street surface each; a traffic with what lanes.js reads of src/traffic.js
SCENE = r"""async () => {
  const { run, drive } = await import('/tools/bench/lanes.js');
  const path = (x0, y0, x1, y1) => {
    const L = Math.hypot(x1 - x0, y1 - y0), hx = (x1 - x0) / L, hy = (y1 - y0) / L;
    return { length: L, at: (s) => ({ x: x0 + hx * s, y: y0 + hy * s, hx, hy }) };
  };
  const traffic = (surface, lanes, next = new Map(), conn = new Map()) => ({
    laneList: lanes, ground: { surface }, lanesTo: new Map(),
    nextLanes: (l) => next.get(l) || [], connector: (a, b) => conn.get(a.id + '>' + b.id) || null,
  });
  const lane = (id, p, hf = null) => ({ id, path: p, road: { hf, b: 0, way: null }, from: 'a' + id, to: 'b' + id });
  window.game = { route: { nearest: () => null } };
  const out = {};
  const one = async (surface) => { window.traffic = traffic(surface, [lane(0, path(0, 0, 100, 0))]); return (await run()).checks; };
  out.flat = await one(() => 200);
  out.step = await one((x) => (x < 50 ? 200 : 200.5));
  out.steep = await one((x) => 200 + 0.15 * x);
  out.tilted = await one((x, y) => 200 + 0.1 * y);
  // two lanes and a connector between them, driven from the first
  const a = lane(1, path(0, 0, 50, 0)), b = lane(2, path(52, 0, 100, 0));
  window.traffic = traffic(() => 200, [a, b], new Map([[a, [b]]]),
    new Map([['1>2', { id: '1>2', path: path(50, 0, 52, 0), hf: null }]]));
  const d = await drive({ from: [10, 0], heading: [1, 0], length: 200 });
  out.drive = { start: d.start, n: d.points.length, kinds: [...new Set(d.points.map((p) => p.kind))], last: d.points[d.points.length - 1].s };
  return out;
}"""


class Lanes(unittest.TestCase):
    def test_steps_grades_tilts(self):
        faulthandler.dump_traceback_later(300, exit=True)
        server, url = serve(0)
        try:
            with sync_playwright() as pw:
                browser = gpu.launch(pw)[0]
                page = browser.new_page()
                page.route('**/lanes-test', lambda route: route.fulfill(body='<!doctype html><title>t</title>', content_type='text/html'))
                page.goto(url + '/lanes-test')
                r = page.evaluate(SCENE)
                browser.close()
        finally:
            stop_server(server)
            faulthandler.cancel_dump_traceback_later()
        count = {k: {c: v[c]['count'] for c in ('steps', 'steep', 'tilted', 'kinks')} for k, v in r.items() if k != 'drive'}
        self.assertEqual(count['flat'], {'steps': 0, 'steep': 0, 'tilted': 0, 'kinks': 0})
        # (0.5 m at x 50: one step; the car straddles it over its wheelbase, steep and kinked there too)
        self.assertEqual(count['step']['steps'], 1)
        self.assertGreater(count['step']['steep'], 0)
        # (15 % all the way: steep in every 5 m cell of 0-100 m, 21, no step, no kink)
        self.assertEqual((count['steep']['steps'], count['steep']['kinks']), (0, 0))
        self.assertEqual(count['steep']['steep'], 21)
        self.assertEqual(count['tilted'], {'steps': 0, 'steep': 0, 'tilted': 21, 'kinks': 0})
        # (on along the second lane through the connector: 50 + 2 + 48 m)
        self.assertEqual(r['drive']['kinds'], ['lane', 'connector'])
        self.assertEqual(r['drive']['start']['id'], 1)
        self.assertAlmostEqual(r['drive']['last'], 100, delta=1)

    def test_measured_not_judged(self):
        ok, line = judge('lanes', {'checks': {'steps': {'count': 3, 'bridge': 1, 'at': []}, 'steep': {'count': 0, 'bridge': 0, 'at': []},
                                              'tilted': {'count': 0, 'bridge': 0, 'at': []}, 'kinks': {'count': 0, 'bridge': 0, 'at': []}},
                                   'ways': 2, 'samples': 9, 'grade': {}, 'roll': {}})
        self.assertTrue(ok)
        self.assertIn('steps 3 (1 on bridges)', line)


if __name__ == '__main__':
    unittest.main()
