# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's font files (#1600; tools/font_files.py, assets/fonts/, src/fonts.js): python -P -E tools/test_font_files.py

This checkout's files are the pinned ones and hold every letter the game writes with them. In a copy: a changed file, a
face without its second subset (no ř, ě, ů), a file nobody lists and one without its licence are each said.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_files as F  # noqa: E402


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        shutil.copytree(F.FONTS, os.path.join(self.root, "assets", "fonts"))
        os.makedirs(os.path.join(self.root, "src"))
        shutil.copy(os.path.join(F.ROOT, "src", "fonts.js"), os.path.join(self.root, "src"))

    def change(self, rel, edit):
        path = os.path.join(self.root, rel)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(edit(text))

    def test_ours(self):
        self.assertEqual(F.check()[0], [])
        with open(os.path.join(F.ROOT, "src", "fonts.js"), encoding="utf-8") as f:
            faces = F.faces(f.read())
        self.assertEqual([(x["family"], x["weight"], len(x["files"])) for x in faces],
                         [("Barlow Condensed", "600", 2), ("Barlow Condensed", "700", 2), ("D-DIN Condensed", "700", 1)])

    def test_czech_takes_both_subsets(self):
        self.change("src/fonts.js", lambda s: s.replace(", ['assets/fonts/barlow-condensed-latin-ext-600-normal.woff2', LATIN_EXT]", ""))
        bad = F.check(self.root)[0]
        self.assertEqual({c for c in "ČĎĚŇŘŠŤŮŽčďěňřšťůž" if any(f"600: no file is asked for {c!r}" in b for b in bad)}, set("ČĎĚŇŘŠŤŮŽčďěňřšťůž"))
        self.assertFalse(any("'á'" in b for b in bad))
        self.assertTrue(any("barlow-condensed-latin-ext-600-normal.woff2 is no face" in b for b in bad))

    def test_another_file(self):
        fonts = os.path.join(self.root, "assets", "fonts")
        shutil.copy(os.path.join(fonts, "barlow-condensed-latin-700-normal.woff2"), os.path.join(fonts, "barlow-condensed-latin-600-normal.woff2"))
        shutil.copy(os.path.join(fonts, "D-DINCondensed-Bold.woff2"), os.path.join(fonts, "Another.woff2"))
        os.remove(os.path.join(fonts, "D-DIN-OFL.txt"))
        bad = "\n".join(F.check(self.root)[0])
        for said in ("latin-600-normal.woff2: not the pinned file", "Another.woff2: not in fonts.json", "D-DINCondensed-Bold.woff2 names no licence file"):
            self.assertIn(said, bad)

    def test_a_label_face_as_high_on_every_system(self):
        b = {"hhea": (1.0, 0.2), "typo": (1.0, 0.2), "win": (1.075, 0.274), "useTypo": True}
        self.assertTrue(F.one_height(b))
        self.assertFalse(F.one_height({**b, "useTypo": False}))
        self.assertTrue(F.in_range(ord("ř"), "U+0100-02BA,U+20AC") and F.in_range(0x20AC, "U+0100-02BA, U+20AC") and not F.in_range(ord("a"), "U+0100-02BA"))

    def test_the_register_is_of_the_files(self):
        with open(os.path.join(F.FONTS, "fonts.json"), encoding="utf-8") as f:
            for name, e in json.load(f)["files"].items():
                self.assertTrue(e["source"].startswith("https://") and "@latest" not in e["source"], name)
                self.assertEqual(e["bytes"], os.path.getsize(os.path.join(F.FONTS, name)), name)


if __name__ == "__main__":
    unittest.main()
