# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run on a page that has driven another is the run of a page just opened (#735): what tools/headless.py counts on where
it puts several runs on one page, and a player who starts a second ride.

    python -P -E tools/test_second_run.py                # the city's page and the line game's
    python -P -E tools/test_second_run.py City           # one of them

The seed is driven on a fresh page; on another page a run of another seed is driven first and then every switch of the
track graph thrown to its last leg, as a long day's drives leave them. Both are read before the first step (the
switches, our route's length) and after every step (the tram, the cars, the walkers, the trams, the signals). Before the
fix the city's second run began with 29 switches as the first had left them, its route 108 m shorter past the
timetable's end, and its trams parted after 20 s, its cars after 31 s (route 37, seed 3 after 2).

A browser test: needs the built data (Playwright; about a minute)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import headless  # noqa: E402

SECS = 60  # s of the game each run is followed
READ = """
  const all = [], text = (v) => JSON.stringify(v, (k, x) => (x === undefined ? null : x));
  const graphOf = { city: () => window.ride.ride.graph, line: () => window.game.data.trackGraph };
  const switches = (kind) => [...graphOf[kind]().switches.values()].map((s) => [s.trunk, s.set, s.over, !!s.lock]);
  const throwAll = (kind) => { for (const s of graphOf[kind]().switches.values()) s.set = s.legs[s.legs.length - 1]; };
  const state = (g, T, near) => ({
    tram: [g.tram.s, g.tram.v, g.tram.notch, g.tram.passengers, g.clock],
    cars: T.cars.filter((c) => c.active).map((c) => [c.id, c.s, c.d, c.vNow, c.z, c.why]),
    walkers: (T.slots || []).map((w) => (w ? [w.x, w.y, w.z, w.v, w.why] : null)),
    trams: near(), signals: g.signals.map((s) => s.state) });
"""
CITY = "async ([seed, secs, last]) => {" + READ + """
  const B = await import('/tools/bench/city_run.js');
  await B.open('37', seed);
  const A = window.ride, step = A.step, begin = { switches: switches('city'), route: A.ride.route.length };
  const near = () => [...A.trams.near].map(([v, n]) => [v.line, v.run, n.place.s, n.v, n.why]);
  A.step = (h) => { step.call(A, h); all.push(text(state(A.game, A.traffic.traffic, near))); };
  await B.run({ seed, checks: ['u3', 'stops'], secs });
  A.step = step;
  if (last) throwAll('city');
  return { begin, all };
}"""
LINE = "async ([seed, secs, last]) => {" + READ + """
  const { run } = await import('/tools/bench/u3.js');
  let begin = null;
  await run(seed, { stopT: secs, also: [(g, T) => {
    begin = { switches: switches('line'), route: g.route.length };
    const near = () => [...T.ahead, ...T.oncoming].filter(Boolean).map((a) => [a.id, a.s, a.v]);
    return { before() {}, after() { all.push(text(state(g, T, near))); }, result() {} };
  }] });
  if (last) throwAll('line');
  return { begin, all };
}"""


def pages(line, script):
    """(the run of a fresh page, the same run as a page's second one, the pages' errors)"""
    from playwright.sync_api import sync_playwright
    server, url = headless.serve(0)
    out, errors = [], []
    try:
        with sync_playwright() as pw:
            browser = gpu.in_english(pw.chromium.launch(args=headless.ARGS))
            try:
                for seeds in ((3,), (2, 3)):
                    page, errs, load = headless.load_page(browser, url, line, 300)
                    if isinstance(load, dict):
                        raise AssertionError(load["error"])
                    page.set_default_timeout(300_000)
                    for s in seeds:
                        got = page.evaluate(script, [s, SECS, s != seeds[-1]])
                    out.append(got)
                    errors += errs
                    page.close()
            finally:
                browser.close()
    finally:
        headless.stop_server(server)
    return *out, errors


class SecondRun:
    line = script = None

    @classmethod
    def setUpClass(cls):
        cls.fresh, cls.again, cls.errors = pages(cls.line, cls.script)

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])

    def test_it_begins_alike(self):
        a, b = self.fresh["begin"], self.again["begin"]
        moved = [(x, y) for x, y in zip(a["switches"], b["switches"]) if x != y]
        self.assertGreater(len(a["switches"]), 5)
        self.assertEqual(moved, [], f"{len(moved)} switches lie as the run before left them")
        self.assertEqual(a["route"], b["route"])

    def test_every_step_is_the_same(self):
        a, b = self.fresh["all"], self.again["all"]
        self.assertGreater(len(a), SECS * 25)
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                x, y = json.loads(x), json.loads(y)
                self.fail(f"the runs part at step {i}: " + "; ".join(
                    f"{k} {next((p, q) for p, q in zip([*x[k], None], [*y[k], None]) if p != q)}" for k in x if x[k] != y[k]))
        self.assertEqual(len(a), len(b))


class City(SecondRun, unittest.TestCase):
    line, script = "city", CITY


class Line(SecondRun, unittest.TestCase):
    line, script = "17", LINE


if __name__ == "__main__":
    unittest.main()
