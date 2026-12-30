# SPDX-License-Identifier: AGPL-3.0-or-later
"""The passages that are facts, cut in their own shape (tools/tile_vaults.py, #199): python -P -E tools/test_tile_vaults.py

On test_tile_passages.py's level ground at 200 m, with its track along y = 0 and the wire 5.5 m over the rails."""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_passages as tp  # noqa: E402
import tile_vaults as tv  # noqa: E402
import zps_pieces as zp  # noqa: E402
from test_tile_objects import box  # noqa: E402
from test_tile_passages import HW, area, inside, openings  # noqa: E402

ARCH = {"id": "a", "from": [-12.0, 0.0], "to": [12.0, 0.0], "wide": 6.0, "shape": "arch", "spring": 2.4, "crown": 5.0, "source": "x"}


class Facts(unittest.TestCase):
    def test_the_shapes(self):
        p = tv.profile(ARCH)
        self.assertEqual((p[0], p[-1]), ((-3.0, 2.4), (3.0, 2.4)))
        self.assertAlmostEqual(max(z for _, z in p), 5.0)
        self.assertEqual(tv.profile({**ARCH, "shape": "flat"}), [(-3.0, 5.0), (3.0, 5.0)])
        z = dict((round(o, 6), z) for o, z in tv.profile({**ARCH, "shape": "pointed"}))
        self.assertAlmostEqual(z[0.0], 5.0)
        self.assertLess(z[1.5], dict((round(o, 6), z) for o, z in p)[1.5])
        # (a wire 1 m off the middle lifts the arch until it clears it)
        q = np.array(tv.profile(ARCH, [(1.0, 5.6)]))
        self.assertGreaterEqual(np.interp(1.0 + tv.HEAD, q[:, 0], q[:, 1]), 5.6 - 1e-6)

    def test_the_tracks_of_the_record_are_the_facts(self):
        fs, closed = tv.facts()
        self.assertEqual(len({f["id"] for f in fs}), len(fs))
        self.assertTrue(fs and closed and all(isinstance(w, int) for w in closed))
        self.assertTrue(all(tv.corridor(f).area > 5 for f in fs))
        self.assertTrue(all(k["at"] and k["reach"] and k["source"] for k in tp.looks(tv.ROOT)))

    def test_an_arch_in_place_of_the_box(self):
        P = box(-10, -8, 10, 8, 197.5, 215.0)
        out, parts, what = openings(facts=[ARCH]).one(P)
        self.assertEqual((what["kinds"], what["facts"]), (["fact"], ["a"]))
        prof = np.array(tv.profile(ARCH, [(0.0, 5.5 + tp.OVER_WIRE / 2)]))
        opening = float(np.trapezoid(prof[:, 1], prof[:, 0])) + 6.0 * 1.0
        self.assertAlmostEqual(area(P) - area(out), 2 * opening, delta=0.05)
        self.assertEqual(inside(out, -11, 11, -2.9, 2.9, 199.1, 202.3), 0)
        # (the trams' space is free under the vault, and the surround stands proud of both walls)
        self.assertEqual(inside(parts, -9.9, 9.9, -HW, HW, 199.5, 200.0 + 3.6), 0)
        self.assertAlmostEqual(float(np.abs(parts[:, 0]).max()), 10 + tv.FRAME_DEEP)
        for t in parts.reshape(-1, 3, 3):
            n, m = np.cross(t[1] - t[0], t[2] - t[0]), t.mean(axis=0)
            if abs(m[0]) < 9.9:
                self.assertLess(n[1] * m[1] + n[2] * (m[2] - 201.0), 1e-9)

    def test_a_fact_keeps_the_survey_s_columns_and_a_road_beside_it_its_own_opening(self):
        f = {**ARCH, "shape": "flat", "crown": 4.0, "columns": True}
        survey = zp.Pieces(pillars=[shapely.box(0, 2.0, 0.4, 2.4), shapely.box(0, 6, 0.4, 6.4), shapely.box(-2, -2, 2, 2)])
        road = (shapely.LineString([(-20, 6), (20, 6)]), "road", tp.ROAD_WIDE, 3.3, 1)
        within = (shapely.LineString([(-20, 0.5), (20, 0.5)]), "road", tp.ROAD_WIDE, 3.3, 2)
        _, parts, what = openings((500.0,), [road, within], facts=[f], survey=survey).one(box(-10, -8, 10, 8, 197.5, 215.0))
        self.assertEqual(what["kinds"], ["fact", "road"])
        self.assertGreater(inside(parts, -0.1, 0.5, 1.9, 2.5, 200.0, 203.9), 0)
        self.assertEqual(inside(parts, -1, 1, -1.9, 1.9, 200.0, 203.9), 0)


if __name__ == "__main__":
    unittest.main()
