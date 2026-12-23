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
        cls.rgb = tt.layers()
        cls.lum = {name: rgb[..., 1] for name, rgb in cls.rgb.items()}

    def test_the_mean_is_one_so_far_off_the_bed_keeps_its_colour(self):
        for name, rgb in self.rgb.items():
            n = tt.SIZE // tt.LAYERS[name].get("coarse", 1)
            self.assertEqual(rgb.shape, (n, n, 3))
            for c in range(3):
                self.assertAlmostEqual(rgb[..., c].mean(), 1, delta=0.01, msg=name)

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
        for name in ("setts", "setts_grey"):
            p = tt.LAYERS[name]
            self.assertEqual(self.pitch(name, 0.4), round(p["along"] / p["pitch"]))
            self.assertAlmostEqual(p["along"] / p["pitch"], round(p["along"] / p["pitch"]), places=6)

    def test_the_streets_setts_are_of_many_colours_and_a_junctions_grey(self):
        def spread(name):
            rgb = self.rgb[name]
            stone = rgb[..., 1] > 0.95
            return float(np.log(rgb[..., 0] / rgb[..., 2])[stone].std())
        self.assertAlmostEqual(spread("setts"), tt.LAYERS["setts"]["hue"], delta=0.03)
        self.assertAlmostEqual(spread("setts_grey"), tt.LAYERS["setts_grey"]["hue"], delta=0.02)

    def test_a_panel_ends_at_its_length(self):
        p = tt.LAYERS["panels"]
        self.assertEqual(dark_rows(self.lum["panels"], 0.0, 0.75), round(p["along"] / p["length"]))

    def test_the_sleepers_lie_at_their_pitch(self):
        p = tt.LAYERS["ballast"]
        self.assertEqual(self.pitch("ballast", 0.5), round(p["along"] / p["sleepers"]))

    def test_both_sides_of_the_rails_are_alike(self):
        # (halfway between two tracks the one's bed meets the other's, and past the layer's edge the bed runs on)
        for name, rgb in self.rgb.items():
            n = rgb.shape[1]
            side = int((0.5 - (tt.RAIL + tt.STRIP) / tt.ACROSS) * n)
            self.assertLess(np.abs(rgb[:, :side] - rgb[:, ::-1][:, :side]).max(), 0.02, name)

    def test_every_layer_repeats_by_what_the_page_shifts_it_by(self):
        # (src/trackSurface.js: a track that keeps beside another has its s, or whole rows from it: 4 m, panels 6 m)
        for name, p in tt.LAYERS.items():
            self.assertAlmostEqual((6 if name == "panels" else 4) / p["along"] % 1, 0, places=9, msg=name)
            for step in ("pitch", "length", "sleepers"):
                if isinstance(p.get(step), float):
                    self.assertAlmostEqual((p["along"] / p[step] + 0.5) % 1, 0.5, places=6, msg=f"{name} {step}")

    def test_a_layer_is_drawn_to_its_measured_scale(self):
        self.assertAlmostEqual(tt.ACROSS, 3.6)
        for name, rows in (("setts", 0.18), ("setts_grey", 0.195)):
            self.assertAlmostEqual(tt.LAYERS[name]["along"] / self.pitch(name, 0.4), rows, delta=0.006)
        self.assertAlmostEqual(tt.LAYERS["ballast"]["along"] / self.pitch("ballast", 0.5), 0.66, delta=0.01)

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
        for name, rgb in self.rgb.items():
            self.assertTrue(np.array_equal(rgb, again[name]), name)


class Sheet(unittest.TestCase):
    def test_the_committed_sheet_is_the_parameters(self):
        self.assertEqual(tt.check(), [])

    def test_the_sheet_and_its_description_belong_together(self):
        about = json.loads((tt.OUT / "bed.json").read_text(encoding="utf-8"))
        with Image.open(tt.OUT / "bed.webp") as img:
            self.assertEqual(img.width, about["size"])
            taken = np.zeros((img.height, img.width), int)
            for q in about["layers"].values():
                x, y, n = q["at"]
                self.assertEqual(taken[y:y + n, x:x + n].size, n * n)
                taken[y:y + n, x:x + n] += 1
            self.assertEqual((taken.min(), taken.max()), (1, 1))

    def test_the_sheet_stays_small(self):
        self.assertLessEqual((tt.OUT / "bed.webp").stat().st_size, tt.MOST_BYTES)


if __name__ == "__main__":
    unittest.main()
