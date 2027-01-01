# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bench/buildings_over_rails.py: a building's face low over a track is found (#199).

    python -P -E tools/test_buildings_over_rails.py"""
import os
import sys
import types
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "bench")]
import buildings_over_rails as bor  # noqa: E402


def plate(x0, y0, x1, y1, z):
    """A level rectangle as two triangles."""
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return np.array([[a, b, c], [a, c, d]], float)


def block(x0, x1, z0=199.0, z1=208.0):
    """A closed building over a track along y = 0."""
    def wall(x):
        a, b, c, d = (x, -5, z0), (x, 5, z0), (x, 5, z1), (x, -5, z1)
        return np.array([[a, b, c], [a, c, d]], float)
    return np.concatenate([wall(x0), wall(x1), plate(x0, -5, x1, 5, z1)])


def measured(models, x0, x1):
    """measure() on made-up tiles, each a list of buildings, and a level track from x0 to x1."""
    import tile_decks
    import tile_file
    tracks = types.SimpleNamespace(E={0: {"p": [(x0, 0.0), (x1, 0.0)], "z": [200.0, 200.0]}})
    tiles = [{"name": f"t{i}", "buildings": 1} for i in range(len(models))] + [{"name": "bare"}]
    with mock.patch.object(tile_decks, "city_tracks", lambda root: tracks), mock.patch.object(tile_file, "load_index", lambda root: {"tiles": tiles}), \
            mock.patch.object(bor, "models", lambda name, root: models[int(name[1:])]):
        yield bor.measure("")
        yield bor.check("", {}, 1)
        yield bor.check("", {}, 1000)


class Measure(unittest.TestCase):
    def low(self, models, x0, x1):
        return float(next(measured(models, x0, x1))[1].min())

    def test_a_wall_is_found_whichever_way_the_track_runs(self):
        for x0, x1 in ((-20.0, 30.0), (30.0, -20.0)):         # (the way in begins before the building)
            self.assertEqual(self.low([[block(1.0, 41.0)]], x0, x1), 0.0)

    def test_a_building_between_two_samples_and_a_wall_by_the_tracks_end(self):
        self.assertEqual(self.low([[block(0.3, 1.8)]], -20.0, 30.0), 0.0)
        self.assertEqual(self.low([[block(31.5, 60.0)]], -10.0, 31.9), 0.0)

    def test_a_ceiling_and_every_tile_is_read(self):
        self.assertAlmostEqual(self.low([[plate(-5, -5, 5, 5, 202.5)]], -20.0, 30.0), 2.5)
        self.assertAlmostEqual(self.low([[plate(-5, -5, 5, 5, 206.0)], [plate(9, -5, 15, 5, 202.5)]], -20.0, 30.0), 2.5)
        self.assertEqual(self.low([[plate(-5, 20, 5, 25, 202.5)]], -20.0, 30.0), np.inf)

    def test_a_check_that_read_too_little_fails(self):
        _, good, few = measured([[plate(-5, -5, 5, 5, 206.0)]], -20.0, 30.0)
        self.assertEqual(good[3], [])
        self.assertIn("not all was read", few[3][0])
        _, none, _ = measured([[plate(-5, 20, 5, 25, 206.0)]], -20.0, 30.0)
        self.assertEqual(len(none[3]), 1)


class Lowest(unittest.TestCase):
    def test_the_lowest_face_over_the_rail_not_the_floor(self):
        faces = np.concatenate([plate(-10, -5, 10, 5, 200.0), plate(-10, -5, 10, 5, 205.0), plate(-10, -5, 0, 5, 203.0)])
        got = bor.lowest(faces, np.array([[-5.0, 0.5], [5.0, 0.5], [50.0, 0.0]]), np.full(3, 200.0))
        np.testing.assert_allclose(got, [3.0, 5.0, np.inf])

    def test_a_wall_across_the_track(self):
        def wall(z0, z1, x=1.0):
            a, b, c, d = (x, -5, z0), (x, 5, z0), (x, 5, z1), (x, -5, z1)
            return np.array([[a, b, c], [a, c, d]], float)
        at, to, rail = np.array([[0.0, 0.5], [2.0, 0.5]]), np.array([[2.0, 0.5], [4.0, 0.5]]), np.full(2, 200.0)
        self.assertEqual(bor.lowest(wall(202.6, 210), at, rail).tolist(), [np.inf, np.inf])
        # (a partition cut at the lintel's height hangs over it, one from the floor stands in it, a threshold is neither)
        for z0, z1, got in ((202.6, 210.0, 2.6), (199.0, 210.0, 0.0), (199.0, 200.1, np.inf)):
            np.testing.assert_allclose(bor.crossed(wall(z0, z1), at, to, rail), [got, np.inf])
        self.assertEqual(bor.crossed(wall(199, 210)[:, :, [1, 0, 2]], at, to, rail).tolist(), [np.inf, np.inf])  # (along it)


class Samples(unittest.TestCase):
    def test_the_axis_and_both_sides_on_the_rails_own_height(self):
        tracks = types.SimpleNamespace(E={0: {"p": [(0.0, 0.0), (10.0, 0.0)], "z": [200.0, 201.0]}})
        P, Z, Q = bor.samples(tracks)
        np.testing.assert_allclose(Q[:5] - P[:5], [[2.0, 0.0]] * 5)
        self.assertEqual(len(P), 18)
        self.assertEqual(sorted(set(np.round(P[:, 1], 3).tolist())), [-bor.SIDE, 0.0, bor.SIDE])
        np.testing.assert_allclose(Z, 200.0 + P[:, 0] / 10)
        tracks.E[0]["p"][1] = (11.0, 0.0)          # (its last metre too)
        self.assertEqual(bor.samples(tracks)[0][:7, 0].tolist(), [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 11.0])


class Faults(unittest.TestCase):
    # (a hall as #1633 built Žižkov's: the rails climb 3.3 m inside, the ceiling is level, 5 m over them at the doors)
    x = np.arange(0.0, 80.0, 2.0)
    P = np.column_stack([x, 0 * x])
    rail = 200.0 + 3.3 * x / 78.0

    def rows(self, z):
        return bor.places(self.P, bor.lowest(plate(-1, -5, 81, 5, z), self.P, self.rail))

    def test_a_ceiling_the_rails_climb_towards(self):
        rows = self.rows(205.0)
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0][2], 1.7, places=2)
        self.assertEqual(len(bor.faults(rows, {})), 1)
        self.assertEqual(self.rows(208.3), [])

    def test_a_known_place_may_not_grow(self):
        rows = self.rows(205.0)
        at, n, _ = rows[0]
        self.assertEqual(bor.faults(rows, {"a": (tuple(at), n, 1.7, "why")}), [])
        self.assertEqual(len(bor.faults(rows, {"a": (tuple(at), n, 2.0, "why")})), 1)            # (come lower)
        self.assertEqual(len(bor.faults(rows * 2, {"a": (tuple(at), n, 1.7, "why")})), 1)        # (a second place by it)
        self.assertIn("are known (why)", bor.faults(rows, {"a": (tuple(at), n - 1, 1.7, "why")})[0])
        self.assertEqual(len(bor.faults(rows, {"a": (tuple(at + 500), n, 1.7, "why")})), 2)      # (new, and one not found)
        self.assertIn("mended, or not read", bor.faults([], {"a": (tuple(at), n, 1.7, "why")})[0])


class Built(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(os.path.join(bor.ROOT, "data", "tiles.json")), "no data/tiles.json")
    def test_no_building_of_the_built_tiles_stands_in_a_trams_way(self):
        self.assertEqual(bor.check()[3], [])


if __name__ == "__main__":
    unittest.main()
