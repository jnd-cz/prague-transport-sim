# SPDX-License-Identifier: AGPL-3.0-or-later
"""How many files a first visit asks for (#1682): python -P -E tools/test_request_count.py (its own server on a free port;
the visits need data/).

Pure: a request's kind, the bytes the host sends for a file (the same files packed as tools/deploy.py packs), the table's
before -> after. On the page: a first visit to the menu and one straight to a ride ask for no more files than
request_count.LIMITS beside the tiles, every one comes, and no script or font from another host."""
import faulthandler
import gzip
import os
import sys
import unittest

import brotli
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deploy  # noqa: E402
import request_count as rc  # noqa: E402

BASE = "http://127.0.0.1:1"


class Pure(unittest.TestCase):
    def test_kinds(self):
        for path, want in {"/": "page", "/index.html?line=city": "page", "/src/main.js": "src", "/src/panel.css": "src: other", "/data/tiles/1.ground.bin": "data: tiles",
                           "/data/city.graph.json": "data: city", "/data/lines.json": "data: other", "/assets/t3/t3.bin": "assets: t3", "/assets/vehicles.json": "assets: other",
                           "/lib/three-0.188.0/build/three.core.js": "three.js"}.items():
            self.assertEqual(rc.kind(BASE + path, BASE), want, path)
        self.assertEqual(rc.kind("https://cdn.jsdelivr.net/npm/three@0.188.0/build/three.core.js", BASE), "three.js")
        self.assertEqual(rc.kind("https://api.example.org/v1?x=1", BASE), "other hosts: api.example.org")

    def test_bytes_as_the_host_sends_them(self):
        data = b"const a = 1;\n" * 400
        self.assertEqual(rc.host_bytes("src/main.js", data), len(gzip.compress(data, 6)))
        self.assertEqual(rc.host_bytes("data/a.json", data), len(brotli.compress(data, quality=11)))
        self.assertEqual(rc.host_bytes("assets/x/a.ogg", data), len(data))
        for path in ("data/a.json", "data/LICENCES.md", "assets/t/a.glb", "assets/t/a.ogg", "assets/vehicles.json", "src/a.js", "src/a.json", "lib/three-1/a.js", "lib/three-1/LICENSE", "index.html", "src/pack-game.0123456789.js"):
            plain = len(gzip.compress(data, 6)) if path.endswith(rc.TEXT) else len(data)
            self.assertEqual(rc.host_bytes(path, data) != plain, deploy.packed(path), path)

    def test_the_table(self):
        rows = [{"url": BASE + "/src/a.js", "kind": "src", "came": True, "wire": 3000}, {"url": BASE + "/src/b.js", "kind": "src", "came": False, "wire": 0},
                {"url": BASE + "/src/a.js", "kind": "src", "came": True, "wire": 0},  # (asked for again: the browser has it)
                {"url": BASE + "/src/w.js", "kind": "src", "came": True, "wire": 0},  # (a worker's script, twice)
                {"url": BASE + "/src/w.js", "kind": "src", "came": True, "wire": 0},
                {"url": "https://x.org/f", "kind": "other hosts: x.org", "came": True, "wire": 2000}]
        now = {"menu": rc.summed(rows, 2, BASE, {"src/a.js": 1000, "src/w.js": 400})}
        self.assertEqual((now["menu"]["requests"], now["menu"]["bytes"], now["menu"]["failed"]), (6, 3400, ["src/b.js"]))
        self.assertEqual(rc.beside_tiles(now["menu"]), 6)
        self.assertEqual(rc.beside_tiles({"requests": 9, "kinds": {rc.TILES: [4, 1], "src": [5, 1]}}), 5)
        before = {"menu": {**now["menu"], "requests": 9, "kinds": {"src": [8, 7000], "gone": [1, 500]}}}
        lines = rc.table(now, before)
        self.assertIn("| **all** | 9 → 6 | 3 |", lines)
        self.assertIn("| src | 8 → 5 | 7 → 1 |", lines)
        self.assertIn("| gone | 1 → 0 | 0 |", lines)


class OnThePage(unittest.TestCase):
    def test_a_first_visit(self):
        if not os.path.exists(os.path.join(rc.ROOT, "data", "city.graph.json")):
            self.skipTest("no city in data/ (snapshot.py data-fetch)")
        faulthandler.dump_traceback_later(600, exit=True)
        with sync_playwright() as p:
            got = rc.measure(p)
        faulthandler.cancel_dump_traceback_later()
        print("\n".join(rc.table(got)))
        for name, v in got.items():
            with self.subTest(visit=name):
                self.assertLessEqual(rc.beside_tiles(v), rc.LIMITS[name])
                self.assertEqual([f for f in v["failed"] if not f.startswith("http")], [])  # (ours: the weather's host may be out of reach)
                away = [f for f, k, _ in v["files"] if f.startswith("http") and f.split("?")[0].endswith((".js", ".css", ".woff2"))]
                self.assertEqual(away, [])


if __name__ == "__main__":
    unittest.main()
