# SPDX-License-Identifier: AGPL-3.0-or-later
"""A seed's run repeats (#1304): the same seed driven twice, each on a page loaded afresh, gives the same state every 5 s
of game time: our tram's place and speed, the cars (how many, their ids, their places), the walkers (how many, their
places) and the tiles' network layers the simulation holds. A seeded compare means nothing while a seed does not
repeat: on the second pack line 22 seed 1 was late 779 s and then 286 s, its walkers parting at 171 s, because their
footways came with the scenery's tiles as the files arrived (src/networkFeed.js now settles them at fixed steps).
And a replay reaches the check's state (#1338): the page's ?replay=drive&seed=N&at=S (src/main.js replayTo), on a third
load, ends in the state the check's drive (u3 with the redruns, stops and traffic watchers, tools/headless.py) ends in.

    python -P -E tools/test_repeat.py              # line 22, seed 1, the first 1500 m
    python -P -E tools/test_repeat.py 9 3 2500     # line, seed, metres
A browser test on the line's page, three loads (a few minutes): needs the line's data and the tiles.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import headless  # noqa: E402

LINE, SEED, METRES = "22", 1, 1500
# the state at a moment: our tram, the cars (how many, ids, places), the walkers, the tiles' network layers held
DIGEST = """(game, T, t) => {
  const r = (v) => Math.round(v * 1000) / 1000, cars = T.cars.filter((c) => c.active), W = (T.slots || []).filter(Boolean);
  return { t: r(t), s: r(game.tram.s), v: r(game.tram.v), cars: cars.length, ids: cars.reduce((a, c) => a + (c.id ?? 0), 0),
    carS: r(cars.reduce((a, c) => a + c.s, 0)), walkers: W.length, walkS: r(W.reduce((a, w) => a + (w.s || 0), 0)),
    tiles: window.networkFeed ? [...window.networkFeed.held.keys()].join(' ') : null };
}"""
# the check's drive (tools/headless.py CHECKS "drive"), a mark every 5 s of game time and the state where it stops
DRIVE = """async ([seed, metres]) => {
  const digest = """ + DIGEST + """;
  const { run: drive } = await import('/tools/bench/u3.js');
  const { redrunsWatch } = await import('/tools/bench/redruns.js'), { stopsWatch } = await import('/tools/bench/stops.js');
  const { trafficWatch } = await import('/tools/traffic_lint.js');
  let t0 = null;
  const watch = (game, T) => { const out = []; let next = 0;
    return { before() { return null; },
      after() {
        if (t0 === null) t0 = game.clock;
        if (game.clock < next) return;
        next = game.clock + 5;
        out.push(digest(game, T, game.clock - t0));
      },
      result() { return out; } }; };
  const res = await drive(seed, { also: [redrunsWatch, stopsWatch, trafficWatch, watch], stopAt: metres });
  return { marks: res.also[3], end: digest(window.game, window.traffic, window.game.clock - window._u3.t0) };
}"""
# the page's replay of that drive to the same s (src/main.js replayTo), and the state it hands over
REPLAY = """async ([seed, metres]) => {
  await window.replayTo('drive', seed, { at: metres });
  return { end: (""" + DIGEST + """)(window.game, window.traffic, window.game.clock - window._u3.t0), paused: window.game.paused };
}"""


def drive(line, seed, metres, script=DRIVE):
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
                return page.evaluate(script, [seed, metres]), errors
            finally:
                browser.close()
    finally:
        headless.stop_server(p)


class Repeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (a, cls.ea), (b, cls.eb) = drive(LINE, SEED, METRES), drive(LINE, SEED, METRES)
        cls.a, cls.b, cls.end = a["marks"], b["marks"], a["end"]
        cls.replay, cls.er = drive(LINE, SEED, METRES, REPLAY)

    def test_the_drive_went(self):
        self.assertGreater(len(self.a), 10)
        self.assertGreater(self.a[-1]["s"] - self.a[0]["s"], METRES / 3)

    def test_same_every_5_s(self):
        """Both loads alike at every 5 s mark; the first that differs is named."""
        for x, y in zip(self.a, self.b):
            if x != y:
                self.fail(f"the runs part at t {x['t']} s: {json.dumps(x)} against {json.dumps(y)}")
        self.assertEqual(len(self.a), len(self.b))

    def test_the_replay_reaches_the_checks_state(self):
        """The replay to s hands over, paused, the state the check's drive had when it reached s (#1338)."""
        self.assertTrue(self.replay["paused"])
        self.assertEqual(self.replay["end"], self.end)

    def test_no_page_errors(self):
        self.assertEqual(self.ea + self.eb + self.er, [])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0].isdigit():
        LINE = args.pop(0)
    if args and args[0].isdigit():
        SEED = int(args.pop(0))
    if args and args[0].isdigit():
        METRES = int(args.pop(0))
    unittest.main(argv=[sys.argv[0], *args])
