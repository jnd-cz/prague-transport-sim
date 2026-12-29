# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/geo.py's tile grid (#30): 500 m squares on the absolute S-JTSK grid, named by their index there.

    python -P -E tools/test_geo.py
"""
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402


class Tiles(unittest.TestCase):
    def test_the_origins_tile(self):
        # (the Marian column, E -742,806, N -1,043,024: 24 m south of N -1,043,000)
        e, n = geo.tile_index(0.0, 0.0)
        self.assertEqual((int(e), int(n)), (-1486, -2087))
        self.assertEqual(geo.tile_name(e, n), "e-1486_n-2087")
        self.assertEqual(geo.tile_box(e, n), (-194.0, -476.0, 306.0, 24.0))

    def test_a_tile_holds_its_own_box_and_its_neighbour_starts_at_its_edge(self):
        x0, y0, x1, y1 = geo.tile_box(-1480, -2080)
        e, n = geo.tile_index([x0, x1 - 1e-6, x1], [y0, y1 - 1e-6, y0])
        self.assertEqual(e.tolist(), [-1480, -1480, -1479])
        self.assertEqual(n.tolist(), [-2080, -2080, -2080])

    def test_the_lattices_lie_on_the_tiles_grid(self):
        x0, y0, _, _ = geo.tile_box(-1486, -2087)
        for step in (5.0, 25.0, geo.TILE):
            self.assertEqual(geo.on_grid(x0 - 0.5, step, 0), x0)
            self.assertEqual(geo.on_grid(y0 - 0.5, step, 1), y0)
            self.assertEqual(geo.on_grid(x0, step, 0), x0)
        self.assertEqual(geo.on_grid(0.3, 5.0, 0), 1.0)  # (E -742,805)


class Millimetres(unittest.TestCase):
    """Frame.xy on the 1 mm grid (#1618): the last bit of PROJ's results, the machine's, does not reach the build."""

    def frame(self, off):
        class T:
            def transform(self, lat, lon, errcheck=True):
                return geo.ORIGIN[0] + np.asarray(lat) * 1000 + off, geo.ORIGIN[1] - np.asarray(lon) * 1000 - off
        return mock.patch.object(geo, "_transformer", lambda: T())

    def test_a_point_lies_at_one_place_whatever_the_last_bit(self):
        lat, lon = np.random.default_rng(3).integers(-10**7, 10**7, (2, 500)) / 1e6 + 0.0000002
        got = []
        for off in (0.0, 9.3e-10, -9.3e-10):
            with self.frame(off):
                got.append([v.tolist() for v in geo.Frame().xy(lat, lon)] + list(geo.Frame().xy(float(lat[0]), float(lon[0]))))
        self.assertEqual(got[0], got[1])
        self.assertEqual(got[0], got[2])
        self.assertEqual(got[0][2:], [got[0][0][0], got[0][1][0]])
        self.assertIsInstance(got[0][2], float)

    def test_no_negative_zero(self):
        with self.frame(0.0):
            x, y = geo.Frame().xy([0.0, -1e-9], [0.0, 1e-9])
        self.assertEqual([str(v) for v in (*x, *y)], ["0.0"] * 4)


if __name__ == "__main__":
    unittest.main()
