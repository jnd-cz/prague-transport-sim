# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stairs at one level in the survey measured and picked for review (tools/stairs_levels_review.py, #653):
python -P -E tools/test_stairs_levels_review.py."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo  # noqa: E402
import stairs_levels_review as R  # noqa: E402


def box(x0, y0, x1, y1, z, c="stairs", level=0):
    """A rectangle's area, its outline at z (a number, or a function of x)."""
    f = z if callable(z) else (lambda x: z)
    return {"c": c, "l": level, "r": [[x0, y0, f(x0)], [x1, y0, f(x1)], [x1, y1, f(x1)], [x0, y1, f(x0)]]}


# a flight 10 m long, the lidar falling 4 m along it (x 0 -> 10: 104 -> 100 m); one outline at the top's 104 m (the
# sidewalk's level it meets), one at the stairs' own heights, and the drawn ground on each outline's heights
FLAT = box(0, 0, 10, 3, 104.0)
OWN = box(0, 0, 10, 3, lambda x: 104.0 - 0.4 * x)


def lidar(x, y):
    return 104.0 - 0.4 * np.asarray(x, float)


def drawn(area):
    own = area["r"][0][2] != area["r"][1][2]
    return lambda x, y: lidar(x, y) if own else np.full(len(np.asarray(x)), 104.0)


def one(area, *more, ground=None, roofs=None):
    D = {"areas": [area, *more]}
    return R.measure(D, lidar, ground or drawn(area), roofs)


class Measure(unittest.TestCase):
    def test_an_outline_at_the_tops_level_over_a_lidar_flight_is_one_level_and_off(self):
        (r,) = one(FLAT)
        self.assertTrue(r["flat"])
        self.assertEqual((r["survey"], r["one"], r["group"], r["wide"]), (104.0, 1.0, "wide", 3.0))
        self.assertGreater(r["fall"], 3.0)
        self.assertLess(r["rms"], 0.01)
        self.assertGreater(r["off"], R.SHARE)
        self.assertGreater(r["top"][2], r["foot"][2])
        self.assertLess(r["top"][0], r["foot"][0])   # (the top at x 0)
        n = R.count([r])
        self.assertEqual((n["read"], n["off"], n["wide"], n["narrow"]), (1, 1, 1, 0))
        self.assertIn("| 9 | 1 (30) | 1 (30) | 0 (0) | 1 (30) |", R.table({"9": n}))

    def test_stairs_on_their_own_heights_are_neither(self):
        (r,) = one(OWN)
        self.assertFalse(r["flat"])
        self.assertEqual(r["off"], 0.0)
        self.assertEqual(R.flats([r]), [])

    def test_a_landing_on_the_lidar_is_no_flight(self):
        (r,) = one(FLAT, ground=lambda x, y: np.full(len(np.asarray(x)), 104.0))
        flat = {**r}
        (r,) = R.measure({"areas": [FLAT]}, lambda x, y: np.full(len(np.asarray(x)), 104.0),
                         lambda x, y: np.full(len(np.asarray(x)), 104.0))
        self.assertTrue(flat["flat"])
        self.assertFalse(r["flat"])   # (the lidar level: no fall)
        self.assertEqual(r["off"], 0.0)

    def test_stairs_under_a_deck_are_left_out(self):
        self.assertEqual(one(FLAT, box(-1, -1, 11, 4, 108.0, c="road", level=1)), [])

    def test_a_narrow_flight_is_its_own_group(self):
        (r,) = one(box(0, 0, 10, 1.5, 104.0))
        self.assertEqual((r["group"], r["wide"]), ("narrow", 1.5))

    def test_an_area_on_two_lines_is_one_place_and_the_asked_go_first(self):
        far = box(100, 0, 110, 1.5, 104.0)
        S = R.places({"17": one(FLAT, far), "9": one(FLAT)})
        self.assertEqual(sorted((r["lines"], r["group"]) for r in S), [(["17"], "narrow"), (["9", "17"], "wide")])
        old = R.PER_GROUP
        try:
            R.PER_GROUP = 1
            got = R.choose(S, np.zeros((0, 2)), asked=[(105.0, 0.75)])
            self.assertEqual([r["group"] for r in got], ["narrow", "wide"])   # (the asked one first, then a wide one)
            got = R.choose(S, np.array([[5.0, 1.5]]), asked=[])   # (an answered place inside the wide one)
            self.assertEqual([r["group"] for r in got], ["narrow"])
        finally:
            R.PER_GROUP = old

    def test_the_answers_are_keys(self):
        keys = [k for _, k in R.ANSWERS]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(R.ANSWER[R.UNSURE], R.UNSURE)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_an_answer_goes_into_truth_and_the_place_off_the_review(self):
        S = R.places({"9": one(FLAT)})
        c = R.card(S[0])
        self.assertEqual((c["kind"], c["lines"], len(c["marks"]), c["options"][-1], c["survey"], c["group"]),
                         (R.KIND, ["9"], 3, R.UNSURE, 104.0, "wide"))
        self.assertTrue(c["id"].startswith("stairs-level-"))
        self.assertEqual(c["end"], "top")   # (the outline at the flight's top, 104 m)
        self.assertEqual(R.end_of({**S[0], "survey": 100.2}), "foot")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "review").mkdir()
            (d / "reviews").mkdir()
            (d / "review" / "stairs-levels-9.json").write_text(json.dumps({"findings": [c]}), encoding="utf-8")
            key = f"file|{R.KIND}|{c['x']:.1f},{c['y']:.1f}"   # (review mode's key: src/reviewFindings.js fid)
            (d / "reviews" / "line9.json").write_text(json.dumps({"items": {key: {
                "v": R.ANSWERS[0][0], "kind": R.KIND, "id": c["id"], "t": 1764288000000, "note": "down to the ramp"}}}),
                encoding="utf-8")
            p = d / "truth.json"
            p.write_text('{\n "note": "x",\n "readers": {"other": "a tool"},\n "other": [1]\n}\n', encoding="utf-8")
            R.do_import(["9"], d / "reviews", p, d / "review")
            truth = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(truth["other"], [1])
            self.assertEqual(set(truth["readers"]), {"other", "stairsLevelsReview"})
            (a,) = truth["stairsLevelsReview"]["answers"]
            self.assertEqual((a["id"], a["level"], a["note"], a["survey"], a["wide"]),
                             (c["id"], "lidar", "down to the ramp", 104.0, 3.0))
            (ax, ay), = R.answered(truth)
            self.assertLess(abs(ax - c["x"]) + abs(ay - c["y"]), 0.1)
            self.assertEqual(R.choose(S, R.answered(truth), asked=[]), [])   # (answered: no card again)


if __name__ == "__main__":
    unittest.main()
