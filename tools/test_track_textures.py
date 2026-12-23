# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track beds' sheet as its parameters draw it (tools/track_textures.py, #1407): python -P -E tools/test_track_textures.py.
No data needed."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_textures as tt  # noqa: E402


def dark_rows(lum, at_d, below):
    """How many times a line along the track at `at_d` m crosses into what is darker than `below`, the layer's end
    joined to its start."""
    n = lum.shape[0]
    j = int((at_d / tt.ACROSS + 0.5) * n)
    low = lum[:, max(0, j - 2):j + 3].mean(1) < below
    return int((low & ~np.roll(low, 1)).sum())


class Layers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lum = tt.layers()

    def test_the_mean_is_one_so_far_off_the_bed_keeps_its_colour(self):
        for name, lum in self.lum.items():
            self.assertAlmostEqual(lum.mean(), 1, delta=0.01, msg=name)
            self.assertEqual(lum.shape, (tt.SIZE, tt.SIZE))

    def test_every_layer_meets_itself_along_the_track(self):
        # (the step over the seam no larger than the largest step inside)
        for name, lum in self.lum.items():
            inside = np.abs(np.diff(lum, axis=0)).mean(1)
            self.assertLessEqual(np.abs(lum[0] - lum[-1]).mean(), inside.max() * 1.05, name)

    def pitch(self, name, half):
        """How many times what lies within `half` m of the track's middle repeats along the layer."""
        lum = self.lum[name]
        n = lum.shape[0]
        rows = lum[:, int((0.5 - half / tt.ACROSS) * n):int((0.5 + half / tt.ACROSS) * n)].mean(1)
        return int(np.abs(np.fft.rfft(rows - rows.mean()))[1:].argmax()) + 1

    def test_the_rows_of_setts_lie_at_their_pitch(self):
        p = tt.LAYERS["setts"]
        self.assertEqual(self.pitch("setts", 0.4), round(p["along"] / p["pitch"]))

    def test_a_panel_ends_at_its_length(self):
        p = tt.LAYERS["panels"]
        self.assertEqual(dark_rows(self.lum["panels"], 0.0, 0.75), round(p["along"] / p["length"]))

    def test_the_sleepers_lie_at_their_pitch(self):
        p = tt.LAYERS["ballast"]
        self.assertEqual(self.pitch("ballast", 0.5), round(p["along"] / p["sleepers"]))

    def test_the_asphalts_seams_run_along_the_track(self):
        col = self.lum["embedded"].mean(0)
        d = ((np.arange(len(col)) + 0.5) / len(col) - 0.5) * tt.ACROSS
        for at in tt.LAYERS["embedded"]["seams"]:
            self.assertLess(col[np.abs(d - at).argmin()], 0.8, f"at {at} m")
        self.assertGreater(col[np.abs(d + 0.3).argmin()], 0.95)

    def test_the_panels_seal_runs_beside_both_rails(self):
        col = self.lum["panels"].mean(0)
        d = ((np.arange(len(col)) + 0.5) / len(col) - 0.5) * tt.ACROSS
        for side in (-1, 1):
            for edge in (-1, 1):
                at = side * tt.RAIL + edge * (tt.STRIP + 0.012)
                self.assertLess(col[np.abs(d - at).argmin()], 0.85, f"{at:.2f} m")
        self.assertGreater(col[np.abs(d).argmin()], 0.95)

    def test_the_same_parameters_draw_the_same(self):
        again = tt.layers()
        for name, lum in self.lum.items():
            self.assertTrue(np.array_equal(lum, again[name]), name)


class Sheet(unittest.TestCase):
    def test_the_committed_sheet_is_the_parameters(self):
        self.assertEqual(tt.check(), [])

    def test_the_sheet_and_its_description_belong_together(self):
        about = json.loads((tt.OUT / "bed.json").read_text(encoding="utf-8"))
        with Image.open(tt.OUT / "bed.webp") as img:
            self.assertEqual(img.size, (about["size"], about["size"] * len(about["layers"])))

    def test_the_sheet_stays_small(self):
        self.assertLessEqual((tt.OUT / "bed.webp").stat().st_size, tt.MOST_BYTES)


if __name__ == "__main__":
    unittest.main()
