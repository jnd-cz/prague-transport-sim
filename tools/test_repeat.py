# SPDX-License-Identifier: AGPL-3.0-or-later
"""A seed's run repeats (#1304): the same seed driven twice, each on a page loaded afresh, gives the same state every 5 s
of game time: our tram's place and speed, the cars (how many, their ids, their places), the walkers (how many, their
places) and the tiles' network layers the simulation holds. A seeded compare means nothing while a seed does not
repeat: on the second pack line 22 seed 1 was late 779 s and then 286 s, its walkers parting at 171 s, because their
footways came with the scenery's tiles as the files arrived (src/networkFeed.js now settles them at fixed steps).

    python -P -E tools/test_repeat.py              # line 22, seed 1, the first 1500 m
    python -P -E tools/test_repeat.py 9 3 2500     # line, seed, metres
A browser test on the line's page, two loads (a few minutes): needs the line's data and the tiles.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import headless  # noqa: E402

LINE, SEED, METRES = "22", 1, 1500
DRIVE = """async ([seed, metres]) => {
  const { run: drive } = await import('/tools/bench/u3.js');
  const watch = (game, T) => { const out = []; let t0 = null, next = 0;
    const r = (v) => Math.round(v * 1000) / 1000;
    return { before() { return null; },
      after() {
        if (t0 === null) t0 = game.clock;
        if (game.clock < next) return;
        next = game.clock + 5;
        const cars = T.cars.filter((c) => c.active), W = (T.slots || []).filter(Boolean);
        out.push({ t: r(game.clock - t0), s: r(game.tram.s), v: r(game.tram.v), cars: cars.length, ids: cars.reduce((a, c) => a + (c.id ?? 0), 0),
          carS: r(cars.reduce((a, c) => a + c.s, 0)), walkers: W.length, walkS: r(W.reduce((a, w) => a + (w.s || 0), 0)),
          tiles: window.networkFeed ? [...window.networkFeed.held.keys()].join(' ') : null });
      },
      result() { return out; } }; };
  const res = await drive(seed, { also: [watch], stopAt: metres });
  return res.also[0];
}"""


def drive(line, seed, metres):
    from playwright.sync_api import sync_playwright
    p, url = headless.serve(0)
    errors = []
    try:
        with sync_playwright() as pw:
            browser, _ = gpu.launch(pw)
            try:
                page = browser.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"{url}/index.html?line={line}", timeout=180000)
                page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && !!window.startRun",
                                       timeout=400000, polling=1000)
                page.set_default_timeout(900000)
                return page.evaluate(DRIVE, [seed, metres]), errors
            finally:
                browser.close()
    finally:
        headless.stop_server(p)


class Repeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.ea = drive(LINE, SEED, METRES)
        cls.b, cls.eb = drive(LINE, SEED, METRES)

    def test_the_drive_went(self):
        self.assertGreater(len(self.a), 10)
        self.assertGreater(self.a[-1]["s"] - self.a[0]["s"], METRES / 3)

    def test_same_every_5_s(self):
        """Both loads alike at every 5 s mark; the first that differs is named."""
        for x, y in zip(self.a, self.b):
            if x != y:
                self.fail(f"the runs part at t {x['t']} s: {json.dumps(x)} against {json.dumps(y)}")
        self.assertEqual(len(self.a), len(self.b))

    def test_no_page_errors(self):
        self.assertEqual(self.ea + self.eb, [])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0].isdigit():
        LINE = args.pop(0)
    if args and args[0].isdigit():
        SEED = int(args.pop(0))
    if args and args[0].isdigit():
        METRES = int(args.pop(0))
    unittest.main(argv=[sys.argv[0], *args])
