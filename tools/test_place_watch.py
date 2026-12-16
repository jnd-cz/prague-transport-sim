# SPDX-License-Identifier: AGPL-3.0-or-later
"""The place watch (#1338, tools/bench/placeWatch.js, tools/place_watch.py): its record and picture, and that it only reads.

    python -P -E tools/test_place_watch.py
The record's queues and summary on a made-up record (no browser); then line 22's page (two loads, about a minute):
the drive to 900 m watched at the place our tram passes at 500 m gives samples with our tram, cars and walkers in the
record's form and a picture of them; and the drive with the watch ends in the state the drive without it ends in
(tools/test_repeat.py's digest).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_watch  # noqa: E402
from test_repeat import DIGEST  # noqa: E402

LINE, SEED, TO, AT = "22", 1, 900, 500
DRIVE = """async ([seed, to, at, watch]) => {
  const digest = """ + DIGEST + """;
  const { run } = await import('/tools/bench/u3.js');
  const { placeWatch, lanesOf, drawSvg } = await import('/tools/bench/placeWatch.js');
  const also = [];
  if (watch) {
    also.push((game, T) => { const p = game.route.at(at); return placeWatch({ x: p.x, y: p.y, r: 80 })(game, T); });
  }
  const res = await run(seed, { also, stopAt: to });
  const end = digest(window.game, window.traffic, window.game.clock - window._u3.t0);
  if (!watch) return { end };
  const rec = res.also[0], ids = new Set();
  for (const S of rec.samples) for (const c of S.cars) if (c[1] >= 0) ids.add(c[1]);
  const out = { ...rec, lanes: lanesOf(window.traffic, ids) };
  return { end, rec: out, svg: drawSvg(out, 'test') };
}"""


def drive(watch):
    import gpu
    import headless
    from playwright.sync_api import sync_playwright
    p, url = headless.serve(0)
    errors = []
    try:
        with sync_playwright() as pw:
            browser, _ = gpu.launch(pw)
            try:
                page = browser.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"{url}/index.html?line={LINE}", timeout=180000)
                page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && !!window.startRun",
                                       timeout=400000, polling=1000)
                page.set_default_timeout(600000)
                return page.evaluate(DRIVE, [SEED, TO, AT, watch]), errors
            finally:
                browser.close()
    finally:
        headless.stop_server(p)


REC = {"r": 60, "every": 0.5, "samples": [
    {"t": 0, "s": 10, "cars": [[1, 7, 30, 5, None, None, None, None, 0]], "walkers": [], "trams": [], "lights": {"7": "red"}},
    {"t": 0.5, "s": 12, "cars": [[1, 7, 2, 0, "light", None, None, None, 0], [2, 7, 9, 0, "lead", "car1", "car", "light", 1]],
     "walkers": [[0, 1, 1, 1.4, None]], "trams": [["ours", 0, 0, 3, None]], "lights": {"7": "red"}},
    {"t": 1, "s": 14, "cars": [[2, 7, 8, 0, "walker", "walker0", "walker", None, 1], [3, -1, 0, 0, "junction", None, None, None, 0]],
     "walkers": [], "trams": [], "lights": {"7": "green"}}]}


class Record(unittest.TestCase):
    def test_queues_name_what_heads_the_first_standing(self):
        q = place_watch.queues(REC)
        self.assertEqual(q[7], [(0, 0, None), (0.5, 2, "light"), (1, 1, "walker")])  # (the junction's car is no lane's)

    def test_summary(self):
        self.assertEqual(place_watch.summary(REC), ["lane 7: longest queue 2, headed most by light (0 s)"])


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.w, cls.ew), (cls.n, cls.en) = drive(True), drive(False)

    def test_it_only_reads(self):
        self.assertEqual(self.w["end"], self.n["end"])

    def test_the_record(self):
        S = self.w["rec"]["samples"]
        self.assertGreater(len(S), 20)
        self.assertTrue(any(t[0] == "ours" for x in S for t in x["trams"]), "our tram never in the place it passes")
        cars = [c for x in S for c in x["cars"]]
        self.assertTrue(cars and all(len(c) == 9 for c in cars), cars[:3])
        self.assertTrue(all(x["t"] >= 0 and set(x) == {"t", "s", "cars", "walkers", "trams", "lights"} for x in S))

    def test_the_picture(self):
        svg = self.w["svg"]
        self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertIn("lane ", svg)
        self.assertIn("trams (ours", svg)

    def test_no_page_errors(self):
        self.assertEqual(self.ew + self.en, [])


if __name__ == "__main__":
    unittest.main()
