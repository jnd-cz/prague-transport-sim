# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track's pictures side by side (tools/track_look.py, #1407), without a page: python -P -E tools/test_track_look.py"""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_look as tl  # noqa: E402


class Beside(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.files = []
        for i, c in enumerate(((200, 0, 0), (0, 200, 0))):
            noise = np.random.default_rng(i).integers(0, 50, (*tl.SIZE[::-1], 3), dtype=np.uint8)
            self.files.append(self.dir / f"{i}.png")
            Image.fromarray(noise + np.array(c, np.uint8)).save(self.files[-1])

    def test_in_the_variants_order_under_their_labels(self):
        dst = self.dir / "pair.png"
        tl.beside(self.files, ["A", "B"], dst, "place")
        im = Image.open(dst)
        w, h = tl.SIZE
        self.assertEqual(im.size, (2 * w + 4, h + tl.BAR))
        self.assertGreater(im.getpixel((w // 2, tl.BAR + 9))[0], 190)
        self.assertGreater(im.getpixel((w + 4 + w // 2, tl.BAR + 9))[1], 190)

    def test_a_jpeg_keeps_the_limit_even_of_noise(self):
        dst = self.dir / "pair.jpg"
        tl.beside(self.files, ["A", "B"], dst, "place", jpg=True)
        self.assertLessEqual(dst.stat().st_size, tl.JPG_MAX)


class Places(unittest.TestCase):
    def test_each_bed_kind_of_the_road_has_one(self):
        self.assertEqual({p[4] for p in tl.PLACES.values()}, {"embedded", "setts", "panels", "grass"})


if __name__ == "__main__":
    unittest.main()
