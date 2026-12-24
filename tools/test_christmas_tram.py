# SPDX-License-Identifier: AGPL-3.0-or-later
"""The season's decorated trams (#1547): python -P -E tools/test_christmas_tram.py
The season's days against the operator's two last seasons, the day's pick, the strings' places and what a model is
given, in a page of its own on a free port; and from the sources, that the drawing loads on a day of the season alone."""
import functools
import http.server
import os
import re
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


class Page(http.server.SimpleHTTPRequestHandler):
    """The checkout, and an empty page with the game's own importmap."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/__christmas.html":
            return super().do_GET()
        maps = re.search(r'<script type="importmap">.*?</script>', read("index.html"), re.S).group(0)
        body = f"<!doctype html><meta charset=utf-8>{maps}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


RUN = '''async () => {
  const S = await import('/src/season.js'), C = await import('/src/christmasTram.js'), THREE = await import('three');
  const day = (ms) => new Date(ms).toISOString().slice(0, 10);
  const vehicles = Array.from({ length: 700 }, (_, i) => ({ line: 1 + (i % 26), run: i % 40, digit: '' }));
  const names = (d, v = vehicles) => [...C.pick(v, d)].map((x) => v.indexOf(x)).sort((a, b) => a - b);
  const model = new THREE.Group();
  model.userData.cars = [new THREE.Group(), new THREE.Group()];
  model.userData.cars.forEach((c) => model.add(c));
  C.dress(model);
  const first = model.userData.cars.map((c) => c.children.map((m) => [m.name, m.isInstancedMesh, m.count]));
  C.dress(model);
  const f = C.festive(vehicles, '2026-12-24');
  return {
    advent: [2025, 2026, 2027].map((y) => day(S.firstAdvent(y))),
    on: ['2026-11-29', '2026-12-24', '20261224', '2026-12-31', '2027-01-01', '2027-01-06', '2025-11-30'].map(S.christmasSeason),
    off: ['2026-11-28', '2027-01-07', '2026-07-01', '2025-11-29', '', null, 'tomorrow'].map(S.christmasSeason),
    fleet: C.FLEET, eve: names('2026-12-24'), again: names('2026-12-24'), next: names('2026-12-25'),
    two: names('2026-12-24', vehicles.slice(0, 2)), none: names('2026-12-24', []),
    bulbs: C.bulbs(), first, after: model.userData.cars.map((c) => c.children.length),
    runs: f.runs, has: vehicles.filter((v) => f.has(v)).length,
  };
}'''


class ChristmasTram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Page, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/__christmas.html")
                cls.got = page.evaluate(RUN)
                browser.close()
        finally:
            server.shutdown()

    def test_the_season_is_the_operators(self):
        """30 November 2025 to 6 January 2026 and 29 November 2026 to 6 January 2027, as announced."""
        self.assertEqual(self.got["advent"], ["2025-11-30", "2026-11-29", "2027-11-28"])
        self.assertEqual(self.got["on"], [True] * 7)
        self.assertEqual(self.got["off"], [False] * 7)

    def test_the_day_picks_the_same_trams_for_everybody(self):
        g = self.got
        self.assertEqual(len(g["eve"]), g["fleet"])
        self.assertEqual(g["eve"], g["again"])
        self.assertNotEqual(g["eve"], g["next"])
        self.assertEqual(g["two"], [0, 1])
        self.assertEqual(g["none"], [])
        self.assertEqual((len(g["runs"]), g["has"]), (g["fleet"], g["fleet"]))

    def test_the_strings_lie_on_the_body_and_not_across_a_door(self):
        b = self.got["bulbs"]
        pts = [b[i:i + 3] for i in range(0, len(b), 3)]
        self.assertGreater(len(pts), 300)
        self.assertLess(len(pts), 700)
        for x, y, z in pts:
            self.assertLessEqual(abs(x), 1.29)
            self.assertIn(round(y, 2), (2.6, 1.64))
            self.assertLessEqual(abs(z), 7.1)
        doors = [(-6.04, -4.71), (-1.41, -0.10), (4.71, 6.03)]  # (src/t3simple.js DOORS, the right side: x < 0)
        across = [p for p in pts if p[0] < -1.2 and round(p[1], 2) == 1.64 and any(a < p[2] < c for a, c in doors)]
        self.assertEqual(across, [])
        self.assertTrue(any(x > 1.2 and round(y, 2) == 1.64 and -1.0 < z < -0.5 for x, y, z in pts), "the left side has no doors")

    def test_a_model_gets_one_draw_a_car_once(self):
        n = len(self.got["bulbs"]) // 3
        self.assertEqual(self.got["first"], [[["christmas-lights", True, n]]] * 2)
        self.assertEqual(self.got["after"], [1, 1])

    def test_the_drawing_loads_on_a_day_of_the_season_alone(self):
        """No script of the game imports the drawing at its start: only the city's page asks for it, behind the season."""
        for name in os.listdir(os.path.join(ROOT, "src")):
            if name.endswith(".js"):
                self.assertNotRegex(read(f"src/{name}"), r"(?m)^import .*christmasTram\.js", name)
        drive = read("src/cityDrive.js")
        self.assertRegex(drive, r"if \(christmasSeason\(ctx\.day\.date\)\) \{\s*import\('\./christmasTram\.js'\)")
        self.assertNotIn("three", re.findall(r"(?m)^import .*$", read("src/season.js")).__repr__())


if __name__ == "__main__":
    unittest.main()
