# SPDX-License-Identifier: AGPL-3.0-or-later
"""The driver's signs' atlas (tools/sign_atlas.py, #1521): python -P -E tools/test_sign_atlas.py

- the files in assets/signs/ are what the tool draws, and small (LIMIT);
- the cells lie in the picture, PAD px apart, each with a face in it; no two faces are the same picture;
- a glyph's lines lie in its width, and the figures a speed can have are all drawn apart;
- every board, number plate and placed sign of the built data has its face (skipped without the data).
"""
import json
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
import sign_atlas as SA  # noqa: E402
import track_plates  # noqa: E402

LIMIT = 60_000   # bytes of both files (44 kB on 2026-12-24)


def data(name):
    path = os.path.join(ROOT, "data", name)
    if not os.path.exists(path):
        raise unittest.SkipTest(f"no data/{name}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Atlas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img, cls.meta = SA.draw()

    def test_the_files_are_what_the_tool_draws(self):
        from PIL import Image
        with open(os.path.join(SA.DIR, "atlas.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), self.meta, "python -P -E tools/sign_atlas.py")
        path = os.path.join(SA.DIR, "atlas.png")
        had = np.asarray(Image.open(path).convert("RGBA")).astype(int)
        self.assertEqual(had.shape, self.img.shape)
        self.assertLessEqual(int((np.abs(had - self.img).max(axis=2) > 1).sum()), 50)
        self.assertLess(os.path.getsize(path) + os.path.getsize(os.path.join(SA.DIR, "atlas.json")), LIMIT)

    def test_the_cells_lie_apart_in_the_picture(self):
        used = np.zeros((SA.H, SA.W), int)
        for key, (x, y, w, h, *_) in self.meta["cells"].items():
            self.assertTrue(x >= SA.PAD and y >= SA.PAD and x + w + SA.PAD <= SA.W and y + h + SA.PAD <= SA.H, key)
            used[y - SA.PAD:y + h + SA.PAD, x - SA.PAD:x + w + SA.PAD] += 1
        self.assertEqual(used.max(), 1)

    def test_no_two_faces_are_the_same_picture(self):
        seen = {}
        for key, (x, y, w, h, *_) in self.meta["cells"].items():
            cell = self.img[y:y + h, x:x + w].tobytes()
            self.assertNotIn(cell, seen, f"{key} is {seen.get(cell)}'s picture")
            seen[cell] = key

    def test_a_triangle_and_a_diamond_are_clear_at_their_corners_and_a_plate_is_not(self):
        def corner(key):
            x, y, w, h = self.meta["cells"][key][:4]
            return int(self.img[y + h - 1, x, 3]), int(self.img[y + h // 2, x + w // 2, 3])
        for key in ("warning:3", "section", "diode"):
            self.assertEqual(corner(key), (0, 255), key)
        for key in ("restriction:30", "receiver", "risk:500"):
            self.assertEqual(corner(key), (255, 255), key)

    def test_a_glyphs_lines_lie_in_its_width(self):
        for ch, (w, lines) in SA.GLYPHS.items():
            for ln in lines:
                for x, y in ln:
                    self.assertTrue(-0.01 <= x <= w + 0.01 and -0.01 <= y <= 1.25, f"{ch}: {x}, {y}")

    def test_an_arrow_points_the_way_its_key_says(self):
        def left_of_middle(key):
            x, y, w, h = self.meta["cells"][key][:4]
            strip = self.img[y + h - round(SA.STRIP * h / 0.35):y + h - 4, x + 4:x + w - 4, :3].sum(axis=2) < 200
            tall = strip.sum(axis=0)     # (the head is the tallest)
            return int(np.argmax(tall)) < len(tall) / 2
        self.assertTrue(left_of_middle("restriction:30:left"))
        self.assertFalse(left_of_middle("restriction:30:right"))


class Built(unittest.TestCase):
    def test_every_board_and_sign_of_the_built_data_has_its_face(self):
        cells = SA.draw()[1]["cells"]
        # (src/signPlates.js boardKey's names; the page's test reads the same from the page)
        missing = set()
        for r in data("city.limits.json")["signs"]:
            if r["kind"] == "smallRadius":
                key = f"smallRadius:{r['curve']}"
            elif r["kind"] == "warning":
                key = f"warning:{r['digit']}"
            elif "permille" in r:
                key = f"{r['kind']}:{r['permille']}"
            elif r["kind"] in ("switchV", "end", "higherEnd", "slow"):
                key = r["kind"]
            else:
                key = ":".join(str(r[k]) for k in ("kind", "v", "arrow") if r.get(k) is not None)
            missing |= {key} - set(cells)
        for r in data("city.placement.json")["switches"]:
            if r.get("speed"):
                missing |= {f"speedSwitch:{r['speed']['number']}"} - set(cells)
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            facts = json.load(f)["trackSigns"]["facts"]
        missing |= {track_plates.face(f) for f in facts if f["kind"] not in track_plates.sign_facts.SPEED} - set(cells)
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
