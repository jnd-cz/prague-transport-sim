# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's pieces by the tracks (tools/zps_pieces.py, #199): python -P -E tools/test_zps_pieces.py. Two made-up
packages of one district's border: no pinned source is read."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtm_packages  # noqa: E402
import geo  # noqa: E402
import gpkg  # noqa: E402
import zps_pieces as zp  # noqa: E402


class Read(unittest.TestCase):
    def test_the_kinds_the_levels_and_a_piece_in_two_packages(self):
        F = geo.Frame()

        def ring(x, y, w):
            return [(F.E0 + x + a * w, F.N0 + y + b * w, 200.0) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))]
        area, line = "x#010000000103_Budova_plocha", "x#010000030102_Hranice"
        tables = {"opl": {area: [("a", 0, ("Polygon", [ring(5, 5, 10)])), ("b", 1, ("Polygon", [ring(20, 5, 10)]))],
                          "x#010000018303_Patka": [("p", None, ("MultiPolygon", [("Polygon", [ring(2, 2, 0.5)])]))],
                          "x#010000000503_Vozovka": [("r", 0, ("Polygon", [ring(0, 0, 90)]))]},
                  "opl2": {area: [("a", 0, ("Polygon", [ring(5, 5, 10)]))]},
                  "kr": {line: [("e", 0, ("LineString", ring(5, 5, 10)[:2]))]}, "kr2": {}}
        said = []
        with mock.patch.object(dtm_packages, "select_packages", return_value=[SimpleNamespace(opl="opl", kr="kr"), SimpleNamespace(opl="opl2", kr="kr2")]), \
                mock.patch.object(gpkg, "layers", side_effect=lambda p: tables[p]), \
                mock.patch.object(gpkg, "features", side_effect=lambda p, t, keep: [{"ID": i, "UrovenUmisteniObjektuZPS": v, "geom": g} for i, v, g in tables[p][t]]):
            got = zp.read([shapely.LineString([(0, 0), (50, 0)])], log=said.append)
        self.assertEqual({k: len(v) for k, v in got.of.items() if v}, {"buildings": 1, "pillars": 1, "edges": 1})
        self.assertAlmostEqual(got.of["buildings"][0].bounds[0], 5.0, places=3)
        self.assertAlmostEqual(got.share("buildings", shapely.box(5, 5, 25, 15)), 0.5, places=3)
        self.assertEqual(got.near("pillars", shapely.box(10, 10, 20, 20)), [])

    def test_without_the_packages_nothing_is_known(self):
        with mock.patch.object(dtm_packages, "select_packages", return_value=[]):
            self.assertIsNone(zp.read([shapely.LineString([(0, 0), (50, 0)])], log=lambda *a: None))

    def test_the_columns_are_the_small_pillars_and_the_small_closed_lines(self):
        ring = shapely.box(4, 4, 4.5, 4.5).exterior
        p = zp.Pieces(pillars=[shapely.box(1, 1, 1.4, 1.4), shapely.box(6, 1, 9, 4)], inner=[shapely.LineString(ring), shapely.LineString([(0, 9), (9, 9)])])
        self.assertEqual(sorted(round(g.area, 2) for g in p.columns(shapely.box(0, 0, 10, 10))), [0.16, 0.25])
        self.assertEqual(p.columns(shapely.box(0, 0, 0.5, 0.5)), [])


if __name__ == "__main__":
    unittest.main()
