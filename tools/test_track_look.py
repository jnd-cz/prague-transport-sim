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


class Rails(unittest.TestCase):
    def test_a_light_head_on_one_side_is_told_there(self):
        # a dark bed, the left rail's line drawn light as the cab's camera sees it (2.3 m up, looking 14 m ahead)
        w, h = tl.SIZE
        a = np.full((h, w), 60, np.uint8)
        f, pitch = h / 2 / np.tan(np.radians(31)), np.arctan2(2.3, 14)
        for ahead in np.arange(3.5, 60, 0.02):
            z = ahead * np.cos(pitch) + 2.3 * np.sin(pitch)
            x, y = w / 2 - 0.72 * f / z, h / 2 - (ahead * np.sin(pitch) - 2.3 * np.cos(pitch)) * f / z
            if 0 <= y < h:
                a[int(y), int(x) - 1:int(x) + 2] = 180
        with tempfile.TemporaryDirectory() as d:
            Image.fromarray(a).save(Path(d) / "a.png")
            got = tl.rails(Path(d) / "a.png")
        self.assertEqual(len(got), len(tl.RAILS_AT))
        for left, right in got:
            self.assertGreater(left, 5)
            self.assertEqual(right, 1)


class Places(unittest.TestCase):
    def test_each_bed_kind_of_the_road_has_one(self):
        self.assertEqual({p[4] for p in tl.PLACES.values()}, {"embedded", "setts", "panels", "grass"})


if __name__ == "__main__":
    unittest.main()
