# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tunnels through rock per tile (tools/tile_tunnels.py, #1059): python -P -E tools/test_tile_tunnels.py.
No data needed: a straight track under a made-up hill."""
import math
import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_tunnels as tt  # noqa: E402

PTS = [(0.0, 0.0), (40.0, 0.0)]
Z = [200.0, 200.0]


def hill(h=215.0, north_only=False):
    """The ground: h over the track; with north_only none of it south of y = -3 (the river's side)."""
    def ground(xs, ys):
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        z = np.full(len(xs), h)
        return np.where(ys < -3.0, 199.0, z) if north_only else z
    return ground


def pts_of(runs, colour):
    return np.asarray([p for c, _, P in runs if c == colour for p in P], float).reshape(-1, 3)


class Which(unittest.TestCase):
    def test_a_stretch_of_an_edge_between_its_metres(self):
        p, z = tt.stretch([(0.0, 0.0), (10.0, 0.0), (30.0, 0.0)], [200.0, 201.0, 203.0], 5.0, 20.0)
        self.assertEqual(p, [(5.0, 0.0), (10.0, 0.0), (20.0, 0.0)])
        self.assertEqual(z, [200.5, 201.0, 202.0])

    def test_rock_is_ground_eight_metres_or_more_over_the_rails(self):
        self.assertTrue(tt.rock(PTS, Z, hill(215.0)))
        self.assertFalse(tt.rock(PTS, Z, hill(205.0)))      # (a deck or a building over the track)
        self.assertFalse(tt.rock(PTS, Z, lambda xs, ys: np.full(len(np.asarray(xs)), np.nan)))

    def test_two_tracks_side_by_side_are_one_tunnel_about_the_longer(self):
        a = (1, 0.0, 40.0, PTS, Z)
        b = (2, 5.0, 35.0, [(5.0, 3.0), (35.0, 3.0)], Z)
        far = (3, 0.0, 30.0, [(0.0, 80.0), (30.0, 80.0)], Z)
        g = tt.groups([b, far, a])
        self.assertEqual([[s[0] for s in grp] for grp in g], [[1, 2], [3]])


class Shape(unittest.TestCase):
    def setUp(self):
        self.group = [(1, 0.0, 40.0, PTS, Z), (2, 0.0, 40.0, [(0.0, 3.0), (40.0, 3.0)], Z)]

    def test_with_no_survey_the_width_is_the_tracks_and_the_floor_a_strip_at_the_rails(self):
        runs, (lo, hi), A = tt.tunnel(self.group, [], hill())
        self.assertEqual((lo, hi), (-tt.SIDE, 3.0 + tt.SIDE))
        floor = pts_of(runs, tt.FLOOR["road"])
        self.assertTrue(np.allclose(floor[:, 2], 200.0 - tt.ROAD_UNDER))
        self.assertAlmostEqual(float(floor[:, 1].min()), lo)
        self.assertAlmostEqual(float(floor[:, 1].max()), hi)
        vault = pts_of(runs, tt.VAULT)
        half = (hi - lo) / 2
        self.assertAlmostEqual(float(vault[:, 2].max()), 200.0 + tt.SPRING + min(half, tt.RISE), places=6)
        self.assertAlmostEqual(float(vault[:, 2].min()), 199.7)
        self.assertEqual(len(A.p), 21)                         # (a ring every 2 m of the 40)

    def test_the_survey_s_underground_areas_are_the_width_and_the_floor(self):
        road = {"c": "road", "l": -1, "r": [[0, -2, 0], [40, -2, 0], [40, 5, 0], [0, 5, 0]]}
        walk = {"c": "sidewalk", "l": -1, "r": [[0, 5, 0], [40, 5, 0], [40, 7, 0], [0, 7, 0]]}
        runs, (lo, hi), _ = tt.tunnel(self.group, [road, walk], hill())
        self.assertEqual((round(lo, 2), round(hi, 2)), (-2.3, 7.3))
        self.assertTrue(np.allclose(pts_of(runs, tt.FLOOR["road"])[:, 2], 200.0 - tt.ROAD_UNDER))   # (the rails' heads out of it)
        self.assertTrue(np.allclose(pts_of(runs, tt.FLOOR["other"])[:, 2], 200.0 + tt.KERB_OVER))
        far = {"c": "road", "l": -1, "r": [[0, 60, 0], [40, 60, 0], [40, 70, 0]]}
        _, (lo2, hi2), _ = tt.tunnel(self.group, [far], hill())
        self.assertEqual((lo2, hi2), (-tt.SIDE, 3.0 + tt.SIDE))     # (another place's floor is not this tunnel's)

    def test_the_portal_reaches_the_ground_and_its_side_ends_where_the_hill_does(self):
        runs, (lo, hi), _ = tt.tunnel(self.group, [], hill(215.0, north_only=True))
        stone = pts_of(runs, tt.STONE)
        self.assertAlmostEqual(float(stone[:, 2].max()), 215.05)                     # (up to the ground over the vault)
        self.assertGreater(float(stone[:, 1].max()), hi + tt.REACH - 2.1)            # (the hill's side: REACH m of face)
        self.assertGreaterEqual(float(stone[:, 1].min()), lo - 1e-9)                 # (the river's side: none past the vault)
        self.assertEqual(sorted(set(np.round(stone[:, 0], 3).tolist())), [0.0, 40.0])   # (at the two ends only)


class File(unittest.TestCase):
    def test_a_tiles_file_holds_its_runs(self):
        runs, _, _ = tt.tunnel([(1, 0.0, 40.0, PTS, Z)], [], hill())
        header, payload = tile_file.unpack(tt.tunnels_file("e0_n0", "g1", [runs], (-250.0, -250.0, 250.0, 250.0)))
        v = np.array(struct.unpack(f"<{len(payload) // 4}f", payload)).reshape(-1, 3) + np.asarray(header["o"])
        self.assertEqual(sum(r[0] for r in header["runs"]), len(v))
        self.assertEqual([tuple(r[1:4]) for r in header["runs"]], [c for c, _, _ in runs])
        self.assertEqual([r[4] for r in header["runs"]], [1, 1, 0])               # (the vault and the floor inside, the stone out)
        want = np.asarray([p for _, _, P in runs for p in P], float)
        self.assertLess(float(np.abs(v - want).max()), 1e-3)
        self.assertEqual(len(v) % 3, 0)
        self.assertTrue(all(math.isfinite(x) for x in v.ravel().tolist()))


if __name__ == "__main__":
    unittest.main()
