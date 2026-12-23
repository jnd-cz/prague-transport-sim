# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_picture.py on a made junction, with no data and no network:
    python -P -E tools/test_junction_picture.py"""
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import junction_picture as jq  # noqa: E402
import junction_plan as jp  # noqa: E402


def way(i, kind, ctl, *pts, **more):
    q = jp.sampled(pts)
    return {"id": i, "kind": kind, "ctl": ctl, "paths": [q], "lane": [0], "lanes": 1, "limits": [np.full(len(q), 99.0)], "ways": [((i, 1),)], **more}


class Picture(unittest.TestCase):
    def setUp(self):
        # (a car turning left over the tram beside it, of one record; walkers over the tram's way, of another; a crossing far off)
        gs = [way("t", "tram", "j1", (0, -20), (0, 40)), way("c", "car", "j1", (4, -20), (4, -4), (1, 1), (-4, 2), (-30, 2), left="full", why="assumed"),
              way("w", "walk", "j2", (-4, 20), (4, 20)), way("far", "walk", "j3", (500, 0), (500, 8))]
        self.groups = {g["id"]: g for g in gs}
        self.pairs = jp.pairs(self.groups, log=lambda *a: None)
        self.plans = []
        for name, v in jp.areas(self.groups, self.pairs).items():
            mine = {k: p for k, p in self.pairs.items() if set(k) <= set(v["groups"])}
            self.plans.append(jp.plan(name, [{k: self.groups[i].get(k) for k in ("id", "kind", "lanes", "left", "why")} for i in v["groups"]], mine, of=v["of"]))

    def test_two_records_of_one_junction_and_what_joins_them(self):
        blank = Image.new("RGB", (jq.W, jq.W), (90, 90, 90))
        im, names = jq.draw(blank, self.plans, self.groups, self.pairs, 0, 5, 40, "made")
        self.assertEqual(names, ["j1"])                      # (the far one is not in the window)
        self.assertGreater(im.height, jq.W)                  # (its legend under it)
        at = jq.to_px(0, 5, 40)
        ring = lambda xy, col: any(im.getpixel((round(x) + dx, round(y) + dy)) == col  # noqa: E731
                                   for x, y in [at(*xy)] for dx in range(-9, 10) for dy in range(-9, 10))
        self.assertTrue(ring(jq.meeting(self.groups["t"], self.groups["w"]), jq.RED))
        self.assertTrue(ring(jq.meeting(self.groups["c"], self.groups["t"]), jq.WHITE))
        x, y = at(-20, 2)                                    # (the turn over the tracks, white)
        self.assertIn(jq.WHITE, [im.getpixel((round(x), round(y) + k)) for k in range(-4, 5)])
        self.assertEqual(blank.getpixel((0, 0)), (90, 90, 90))   # (the photo itself is left as it is)

    def test_groups_that_never_meet(self):
        self.assertIsNone(jq.meeting(self.groups["t"], self.groups["far"]))


if __name__ == "__main__":
    unittest.main()
