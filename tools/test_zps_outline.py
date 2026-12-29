# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street outlines where survey and lidar disagree (#470): python -P -E tools/test_zps_outline.py"""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zps_outline as zo  # noqa: E402

GRADE = 0.04  # a street rising 4 % along x


def plane(x, y):
    return 200.0 + GRADE * np.asarray(x, float)


def road(zs=None, cls="road", y0=0.0):
    """A road 6 m wide along x, its kerb edge y = y0 with a vertex every 5 m from 0 to 60 m (heights: the plane, or zs)."""
    xs = np.arange(0, 61, 5.0)
    zs = plane(xs, 0) if zs is None else np.asarray(zs, float)
    edge = [[float(x), y0, round(float(z), 2)] for x, z in zip(xs, zs)]
    far = [[60.0, y0 - 6, round(float(plane(60, 0)), 2)], [0.0, y0 - 6, round(float(plane(0, 0)), 2)]]
    return {"c": cls, "l": 0, "r": edge + far}


def heights(a):
    return [q[2] for q in a["r"][:13]]


class Outline(unittest.TestCase):
    def test_offsets_match_full_ring_search_at_seams_ties_and_missing_samples(self):
        rng = np.random.default_rng(1381)
        for n in (3, 10, 85, 257):
            for gaps in (rng.uniform(0, 6, n), rng.integers(0, 5, n)):
                length = float(gaps.sum())
                d = np.r_[0., np.cumsum(gaps)[:-1]]
                e = rng.choice([.2, -.2, .5, -.5, .15, np.nan], n)
                expected = np.full(n, np.nan)
                for k in np.flatnonzero(np.isfinite(e)):
                    rel = (d - d[k] + length / 2) % length - length / 2
                    cand = np.flatnonzero((np.abs(rel) <= zo.WIDE) & (np.arange(n) != k) & np.isfinite(e))
                    lo, hi = rel[cand][rel[cand] < 0], rel[cand][rel[cand] > 0]
                    ag = cand[np.abs(e[cand]) <= zo.AGREE]
                    if not len(lo) or not len(hi) or len(ag) < zo.MIN_AGREE:
                        continue
                    order = ag[np.argsort(np.abs(rel[ag]))]
                    width = max(zo.WIN, -lo.max(), hi.min())
                    voters = order[(np.abs(rel[order]) <= width) | (np.arange(len(order)) < zo.MIN_AGREE)]
                    expected[k] = np.median(e[voters])
                np.testing.assert_equal(zo._offsets(d, length, e), expected)

    def test_a_vertex_right_across_a_regular_ring_is_on_one_side(self):
        # (area 4645's tree pit: opposite sides as long; a length's last bit is the machine's, #1618)
        ring = np.array([[-91.77, -1518.66], [-92.67, -1518.63], [-93.1, -1517.84], [-92.64, -1517.06], [-91.74, -1517.09], [-91.31, -1517.88]])
        seg = np.sqrt((np.diff(np.vstack([ring, ring[:1]]), axis=0) ** 2).sum(1))
        rng = np.random.default_rng(0)
        for _ in range(400):
            e = rng.uniform(-0.3, 0.3, 6)
            e[rng.choice(6, 2, replace=False)] = np.nan
            got = [zo._offsets(np.r_[0, np.cumsum(s)[:-1]], s.sum(), e) for s in (seg, seg * (1 + rng.integers(-1, 2, 6) * 2.2e-16))]
            np.testing.assert_allclose(got[0], got[1], atol=1e-9)

    def test_a_run_on_another_line_takes_the_lidar(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[5:8] += 1.2  # (three vertices on a wall's top line)
        a = road(zs)
        rep = zo.correct([a], plane)
        self.assertEqual(rep["places"], 3)
        np.testing.assert_allclose(heights(a), plane(np.arange(0, 61, 5.0), 0), atol=0.011)

    def test_a_lone_vertex_off_its_kerb_takes_the_lidar_and_the_rest_stay(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[6] -= 0.15
        a = road(zs)
        before = heights(a)
        zo.correct([a], plane)
        after = heights(a)
        self.assertAlmostEqual(after[6], float(plane(30, 0)), delta=0.011)
        self.assertEqual(before[:6] + before[7:], after[:6] + after[7:])

    def test_scatter_under_its_threshold_stays(self):
        zs = plane(np.arange(0, 61, 5.0), 0) + np.array([0.03, -0.02, 0.03, 0, -0.03, 0.02, 0.04, -0.02, 0, 0.03, -0.03, 0, 0.02])  # (within 7 cm of each other)
        a = road(zs)
        self.assertEqual(zo.correct([a], plane)["places"], 0)

    def test_a_shape_the_lidar_sees_too_stays(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[6] -= 0.15  # (a lowered kerb, a driveway: in both)

        def ground(x, y):
            x = np.asarray(x, float)
            return plane(x, y) - 0.15 * np.clip(1 - np.abs(x - 30) / 1.5, 0, 1)
        a = road(zs)
        self.assertEqual(zo.correct([a], ground)["places"], 0)

    def test_the_offset_comes_from_the_vertices_that_agree_with_the_lidar(self):
        # a sidewalk's foot line 8 cm under IPR inside it, with a long run 1.5 m up: the run comes down to the foot line,
        # not the others up to the run
        zs = plane(np.arange(0, 61, 5.0), 0) - 0.08
        zs[3:9] += 1.5
        a = road(zs, cls="sidewalk")
        zo.correct([a], plane)
        np.testing.assert_allclose(heights(a), plane(np.arange(0, 61, 5.0), 0) - 0.08, atol=0.011)

    def test_kept_under_a_cover_in_a_held_area_and_on_paved(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[6] += 0.5
        cover = shapely.box(28, -1, 32, 1)
        self.assertEqual(zo.correct([road(zs)], plane, covers=cover)["places"], 0)
        self.assertEqual(zo.correct([road(zs)], plane, held=[0])["places"], 0)
        self.assertEqual(zo.correct([road(zs, cls="paved")], plane)["places"], 0)
        self.assertEqual(zo.correct([road(zs, cls="platform")], plane)["places"], 0)
        self.assertEqual(zo.correct([road(zs)], plane)["places"], 1)

    def test_a_face_the_survey_drew_stays(self):
        a = road()
        x = 30.0
        k = 6
        a["r"].insert(k + 1, [x + 0.3, 0.0, round(float(plane(x, 0)) - 0.24, 2)])  # (a kerb corner: two heights at one place)
        before = [q[2] for q in a["r"]]
        zo.correct([a], plane)
        self.assertEqual(before, [q[2] for q in a["r"]])

    def test_a_shared_vertex_gets_one_height(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[6] += 0.4
        a = road(zs)
        walk = {"c": "paved", "l": 0, "r": [list(q) for q in a["r"][:13]][::-1] + [[0.0, 3.0, 200.1], [60.0, 3.0, 202.5]]}
        zo.correct([a, walk], plane)
        shared = [q[2] for q in walk["r"] if q[0] == 30.0 and q[1] == 0.0]
        self.assertEqual(shared, [a["r"][6][2]])
        self.assertAlmostEqual(shared[0], float(plane(30, 0)), delta=0.011)

    def test_a_run_longer_than_the_offsets_reach_takes_the_offset_of_its_ends(self):
        # Náhorní (line 17): most of a sidewalk's outline 1.4 m under IPR, its ends on IPR (and its foot line 5 cm under it)
        xs = np.arange(0, 201, 5.0)
        zs = plane(xs, 0) - 0.05
        zs[2:39] -= 1.4
        a = {"c": "sidewalk", "l": 0, "r": [[float(x), 0.0, round(float(z), 2)] for x, z in zip(xs, zs)]
             + [[200.0, 3.0, round(float(plane(200, 0)), 2)], [0.0, 3.0, round(float(plane(0, 0)), 2)]]}
        zo.correct([a], plane)
        np.testing.assert_allclose([q[2] for q in a["r"][:41]], plane(xs, 0) - 0.05, atol=0.011)

    def test_scatter_beside_a_run_does_not_hold_it(self):
        xs = np.arange(0, 61, 5.0)
        zs = plane(xs, 0)
        zs[5:8] -= 1.4
        zs[9] += 0.15  # (a vertex off a little where IPR has a bump of its own)

        def ground(x, y):
            x = np.asarray(x, float)
            return plane(x, y) + 0.2 * np.clip(1 - np.abs(x - 45) / 1.0, 0, 1)
        a = road(zs)
        zo.correct([a], ground)
        np.testing.assert_allclose(heights(a)[5:8], plane(xs[5:8], 0), atol=0.03)  # (the bump nudges the median)
        self.assertAlmostEqual(heights(a)[9], float(plane(45, 0)) + 0.15, delta=0.011)

    def test_a_step_between_two_outlines_stays(self):
        # line 9: a track bed 0.30 m under the kerb it shares with a sidewalk on IPR
        xs = np.arange(0, 61, 5.0)
        kerb = plane(xs, 0)

        def ground(x, y):
            return plane(x, y) - 0.30 * (np.asarray(y, float) < 0)  # (the bed south of the kerb)
        bed = road(kerb, cls="tram")
        bed["r"][13:] = [[60.0, -6.0, round(float(plane(60, 0)) - 0.30, 2)], [0.0, -6.0, round(float(plane(0, 0)) - 0.30, 2)]]
        walk = {"c": "sidewalk", "l": 0, "r": [list(q) for q in bed["r"][:13]][::-1]
                + [[0.0, 3.0, round(float(plane(0, 0)), 2)], [60.0, 3.0, round(float(plane(60, 0)), 2)]]}
        before = heights(bed)
        zo.correct([bed, walk], ground)
        self.assertEqual(before, heights(bed))

    def test_a_larger_move_is_another_level(self):
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[6] += 2.5
        self.assertEqual(zo.correct([road(zs)], plane)["places"], 0)

    def test_a_run_moves_whole_or_not_at_all(self):
        # a stretch off IPR whose middle lies beyond MAX: moved in part it would become a sawtooth
        zs = plane(np.arange(0, 61, 5.0), 0)
        zs[4:9] -= np.array([1.0, 1.5, 2.5, 1.5, 1.0])
        a = road(zs)
        before = heights(a)
        self.assertEqual(zo.correct([a], plane)["places"], 0)
        self.assertEqual(before, heights(a))


if __name__ == "__main__":
    unittest.main()
