# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stop sign's name plate (#674): every stop's and platform's name on the five lines laid out as src/models.js
stopNameLayout lays it out, in capitals, at NAME_MIN px or larger, narrowed to NARROW at most, each row in its room
(beside the platform's letter, the room the sign gives the first row with a letter). Prints how many take two rows and
how many are narrowed, per line. In a browser: the font's own measures (Arial, as the game draws it)."""

import faulthandler
import functools
import http.server
from pathlib import Path
import re
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_lines  # noqa: E402
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LINES = [int(n) for n in game_lines.LINES]

CHECK = """async (lines) => {
  const M = await import('/src/models.js');
  const c = document.createElement('canvas').getContext('2d');
  const W = 256, x0 = 14, first = W - 51 - x0, second = W - 14 - x0;
  const out = {};
  for (const line of lines) {
    const r = await fetch(`/data/line${line}.json`);
    if (!r.ok) { out[line] = null; continue; }
    const d = await r.json();
    const names = new Map();
    for (const s of d.stops) names.set(`${s.name}|${!!s.request}`, [s.name, !!s.request]);
    for (const p of d.platforms || []) if (p.name) names.set(`${p.name}|false`, [p.name, false]);
    out[line] = [...names.values()].map(([name, req]) => {
      const text = name.toLocaleUpperCase('cs'), L = M.stopNameLayout(c, text, req ? '✋' : '', first, second);
      c.font = `600 ${L.size}px Arial, sans-serif`;
      const over = L.rows.map((t, i) => c.measureText(t).width * L.scale - (i ? second : first));
      return { name, text, size: L.size, rows: L.rows, scale: L.scale, over: Math.max(...over) };
    });
  }
  // a sign with the longest name builds (its texture drawn), with a letter and without
  M.makeStopSign('Nábřeží Kapitána Jaroše', true, ['17', '2'], 'B');
  M.makeStopSign('Strossmayerovo náměstí', false, ['17'], null);
  return { out, min: M.NAME_MIN, narrow: M.NARROW };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


class StopSigns(unittest.TestCase):
    def test_names(self):
        faulthandler.dump_traceback_later(120, exit=True)
        handler = functools.partial(Quiet, directory=ROOT)
        with serve.Server(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/__signs.html"
            browser, _ = gpu.launch(p, quiet=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            importmap = re.search(r'<script type="importmap">.*?</script>',
                                  (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
            page.route(url, lambda route: route.fulfill(content_type="text/html", body=f"<!doctype html>{importmap}"))
            page.goto(url)
            res = page.evaluate(CHECK, LINES)
            browser.close()
            server.shutdown()
        faulthandler.cancel_dump_traceback_later()
        self.assertEqual(errors, [])
        lines = {int(k): v for k, v in res["out"].items()}
        if all(v is None for v in lines.values()):
            self.skipTest("no line data in data/ (snapshot.py data-fetch)")
        for line, names in sorted(lines.items()):
            if names is None:
                continue
            two = [n for n in names if len(n["rows"]) == 2]
            narrowed = [n for n in names if n["scale"] < 1]
            print(f"line {line}: {len(names)} names, {len(two)} in two rows, {len(narrowed)} narrowed "
                  f"(least {min(n['scale'] for n in names):.2f}), smallest {min(n['size'] for n in names)} px")
            for n in sorted(narrowed, key=lambda n: n["scale"]):
                print(f"  narrowed {n['scale']:.2f}: {' / '.join(n['rows'])}")
            for n in names:
                with self.subTest(line=line, name=n["name"]):
                    self.assertEqual(" ".join(n["rows"]).replace(" ✋", ""), n["text"])  # (every word, in order)
                    self.assertGreaterEqual(n["size"], res["min"])
                    self.assertGreaterEqual(n["scale"], res["narrow"])
                    self.assertLessEqual(n["over"], 0.5)


if __name__ == "__main__":
    unittest.main()
