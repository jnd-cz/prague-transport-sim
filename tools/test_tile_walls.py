# SPDX-License-Identifier: AGPL-3.0-or-later
"""The buildings' walls set back to the survey's outline (tools/tile_walls.py, #984): python -P -E tools/test_tile_walls.py.

Made-up houses with a flat roof on a street of sidewalk, their survey's outline nearer: what goes, what stays, and
that the model stays closed. No data needed."""
import math
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
from collections import Counter

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import tile_bridges  # noqa: E402
import tile_objects  # noqa: E402
import tile_passages  # noqa: E402
import tile_walls as tw  # noqa: E402
import walls as bench  # noqa: E402

EVERYWHERE = shapely.box(-100, -100, 200, 200)


def house(plan, z0=199.0, z1=215.0):
    """A closed prism over a plan (corners in turn, anticlockwise): its walls, its floor and its flat roof."""
    n, T = len(plan), []
    for i in range(n):
        (ax, ay), (bx, by) = plan[i], plan[(i + 1) % n]
        T += [[(ax, ay, z0), (bx, by, z0), (bx, by, z1)], [(ax, ay, z0), (bx, by, z1), (ax, ay, z1)]]
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(shapely.Polygon(plan))):
        c = shapely.get_coordinates(shapely.orient_polygons(t))[:3]
        T += [[(*q, z1) for q in c], [(*q, z0) for q in c[::-1]]]
    return np.array(T, float).reshape(-1, 3)


def volume(P):
    o = P[np.argmin(P[:, 2])]     # (a floor left under a cornice adds nothing from its own height)
    A, B, C = P[0::3] - o, P[1::3] - o, P[2::3] - o
    return float(np.einsum("ij,ij->i", A, np.cross(B, C)).sum() / 6)


def at_street(P):
    """The plan of its walls 2.5 m over its foot (tools/bench/walls.py, from the triangles alone)."""
    return bench.section(P, float(P[:, 2].min()) + 2.5, tw.plan_of(P))


BLOCK = [(0, 0), (20, 0), (20, 12), (0, 12)]


class Push(unittest.TestCase):
    def walls(self, *solid, over=(), streets=None):
        return tw.Walls([(g, False) for g in solid] + [(g, True) for g in over],
                        [("sidewalk", EVERYWHERE)] if streets is None else streets)

    def test_a_cornice_is_set_back_and_the_roof_stays(self):
        P, w = house(BLOCK), self.walls(shapely.box(0, 0.6, 20, 12))
        Q, eaves = w.push(P)
        self.assertAlmostEqual(eaves, 215.0 - tw.BELOW)
        self.assertTrue(at_street(Q).equals_exact(shapely.box(0, 0.6, 20, 12), 0.01, normalize=True) or
                        at_street(Q).symmetric_difference(shapely.box(0, 0.6, 20, 12)).area < 0.01)
        # (over the eaves it is as it was)
        self.assertLess(bench.section(Q, 214.8, tw.plan_of(P)).symmetric_difference(shapely.box(0, 0, 20, 12)).area, 0.01)
        self.assertAlmostEqual(volume(P) - volume(Q), 20 * 0.6 * (eaves - 199.0), places=3)
        # (the wall under it is one face of two triangles, as is the cornice's underside; the side walls lose a corner)
        self.assertLessEqual(len(Q) // 3 - len(P) // 3, 8)
        self.assertEqual(w.counts, Counter({"set back": 1}))

    def test_all_round_and_round_a_corner_into_the_house(self):
        ell = [(0, 0), (20, 0), (20, 20), (10, 20), (10, 10), (0, 10)]
        inner = shapely.Polygon(ell).buffer(-0.5, join_style="mitre")
        Q, eaves = self.walls(inner).push(house(ell))
        self.assertLess(at_street(Q).symmetric_difference(inner).area, 0.05)
        self.assertAlmostEqual(volume(house(ell)) - volume(Q), (300 - inner.area) * (eaves - 199.0), delta=1.0)

    def test_a_skew_house_keeps_to_the_grid(self):
        a = math.radians(17)
        turn = lambda pts: [(round((x * math.cos(a) - y * math.sin(a)) / tw.GRID) * tw.GRID,  # noqa: E731
                             round((x * math.sin(a) + y * math.cos(a)) / tw.GRID) * tw.GRID) for x, y in pts]
        Q, _ = self.walls(shapely.Polygon(turn([(0, 0.6), (20, 0.6), (20, 12), (0, 12)]))).push(house(turn(BLOCK)))
        self.assertLess(np.abs(Q / tw.GRID - np.round(Q / tw.GRID)).max(), 1e-6)
        want = shapely.Polygon(turn([(0, 0.6), (20, 0.6), (20, 12), (0, 12)]))
        self.assertLess(at_street(Q).symmetric_difference(want).area, 1.5)    # (a corner 5 cm off, as the grid has it)

    def test_a_niche_and_a_pilaster_leave_one_plane(self):
        solid = shapely.box(0, 0.6, 20, 12).difference(shapely.box(5, 0, 6.2, 1.4)).union(shapely.box(12, 0.2, 13, 0.6))
        Q, _ = self.walls(solid).push(house(BLOCK))
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0.6, 20, 12)).area, 0.01)

    def test_a_jog_of_the_house_is_a_corner_of_the_wall(self):
        solid = shapely.union(shapely.box(0, 0.4, 12, 12), shapely.box(12, 1.4, 20, 12))
        Q, _ = self.walls(solid).push(house(BLOCK))
        self.assertLess(at_street(Q).symmetric_difference(solid).area, 0.5)

    def test_what_stands_over_the_street_on_level_1_is_not_touched(self):
        # (an arcade 3 m deep under the upper floor, whose wall stands 0.5 m behind the model's)
        w = self.walls(shapely.box(0, 3.5, 20, 12), over=[shapely.box(0, 0.5, 20, 3.5)])
        Q, _ = w.push(house(BLOCK))
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0.5, 20, 12)).area, 0.01)
        self.assertEqual(w.counts["over a street"], 1)

    def test_a_turret_stands_out_from_the_first_floor_up(self):
        # (a bay 3 m wide and 1.5 m out over a cornice of 0.4 m, the survey's wall straight behind both)
        plan = [(0, 0), (8, 0), (8, -1.5), (11, -1.5), (11, 0), (20, 0), (20, 12), (0, 12)]
        P, w = house(plan), self.walls(shapely.box(0, 0.4, 20, 12))
        Q, eaves = w.push(P)
        self.assertAlmostEqual(eaves, 199.0 + tw.BAY_FOOT)
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0.4, 20, 12)).area, 0.05)
        up = shapely.union(shapely.box(0, 0.4, 20, 12), shapely.box(8, -1.5, 11, 0.4))
        self.assertLess(bench.section(Q, 210.0, tw.plan_of(P)).symmetric_difference(up).area, 0.05)
        self.assertGreater(w.counts["bay sides"], 0)

    def test_a_turret_on_a_house_without_a_cornice(self):
        # (the long sides are on the outline, the turret alone stands out)
        plan = [(0, 0), (8, 0), (8, -1.5), (11, -1.5), (11, 0), (20, 0), (20, 12), (0, 12)]
        P, w = house(plan), self.walls(shapely.box(0, 0, 20, 12))
        Q, eaves = w.push(P)
        self.assertAlmostEqual(eaves, 199.0 + tw.BAY_FOOT)
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0, 20, 12)).area, 0.05)
        self.assertGreater(w.counts["bay sides"], 0)

    def test_a_narrow_front_is_no_turret(self):
        # (a house 5 m wide, its long sides at its neighbours: no street there)
        w = tw.Walls([(shapely.box(0, 1, 5, 12), 0)], [("sidewalk", shapely.box(0, -5, 5, 1))])
        Q, eaves = w.push(house([(0, 0), (5, 0), (5, 12), (0, 12)]))
        self.assertGreater(eaves, 199.0 + tw.BAY_FOOT + 1)
        self.assertEqual(w.counts["bay sides"], 0)

    def test_an_upper_floor_the_model_has_over_the_street_stays(self):
        # (the ground floor's wall 1 m behind the upper floors' and a soffit between: the model's own shape)
        low, up = house([(0, 1), (20, 1), (20, 12), (0, 12)], z1=204.0), house(BLOCK, z0=204.0)
        w = self.walls(shapely.box(0, 1, 20, 12))
        P = np.concatenate([low, up])
        Q, eaves = w.push(P)
        self.assertIsNone(eaves)
        np.testing.assert_array_equal(P, Q)
        self.assertEqual(w.counts["overhang pieces"], 1)

    def test_a_wall_goes_back_along_its_whole_length_past_the_buildings_corner(self):
        # (the end wall stands over a garden 2 m out and stays: the street's facade has no step where it meets it)
        w = self.walls(shapely.box(2, 0.6, 20, 12), streets=[("sidewalk", shapely.box(2, -50, 50, 0.6)),
                                                             ("green", shapely.box(-50, -50, 2, 50))])
        Q, _ = w.push(house(BLOCK))
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0.6, 20, 12)).area, 0.05)

    def test_what_stays_as_the_model_has_it(self):
        P = house(BLOCK)
        back, away = shapely.box(0, 0.6, 20, 12), shapely.box(60, 0, 80, 12)
        for want, w in (("no outline", self.walls(away)),
                        ("mostly outside", self.walls(shapely.box(2.4, 2.4, 17.6, 9.6))),
                        ("no street", self.walls(back, streets=[("green", EVERYWHERE)])),
                        ("on its outline", self.walls(shapely.box(0, 0.05, 20, 12))),
                        ("deep pieces", self.walls(shapely.box(0, 4, 20, 12)))):
            Q, eaves = w.push(P)
            self.assertIsNone(eaves, want)
            np.testing.assert_array_equal(P, Q)
            self.assertGreater(w.counts[want], 0, w.counts)
            # (one that is off its outline and stays is not counted as on it, #1636's review)
            self.assertEqual(w.counts["on its outline"], int(want == "on its outline"), w.counts)
            self.assertEqual(w.counts["off its outline, left"], int(want in ("mostly outside", "deep pieces")), w.counts)

    def test_each_part_of_a_house_up_to_its_own_eaves(self):
        # (a low wing beside a tall house, one model: a wall 0.6 m out along both)
        low, tall = house([(20, 0), (30, 0), (30, 12), (20, 12)], z1=204.0), house(BLOCK)
        P = np.concatenate([tall, low])
        Q, eaves = self.walls(shapely.box(0, 0.6, 30, 12)).push(P)
        self.assertAlmostEqual(eaves, 204.0 - tw.BELOW)
        self.assertLess(at_street(Q).symmetric_difference(shapely.box(0, 0.6, 30, 12)).area, 0.05)
        up = bench.section(Q, 210.0, tw.plan_of(P))
        self.assertLess(up.symmetric_difference(shapely.box(0, 0.6, 20, 12)).area, 0.05)


class Placed(unittest.TestCase):
    def test_the_class_is_the_whole_models_and_a_cornice_by_a_track_is_no_recess(self):
        w = tw.Walls([(shapely.box(0, 0.6, 20, 12), False)], [("sidewalk", EVERYWHERE)])
        P = house(BLOCK)
        kind = lambda x, y: "apartments"              # noqa: E731
        rail = [(-30.0, -1.2, 200.0), (50.0, -1.2, 200.0)]      # (the trams reach the cornice, not the wall)
        tracks = tile_bridges.Tracks([(1, [q[:2] for q in rail], [200.0, 200.0], [5.5, 5.5])])
        openings = tile_passages.Openings(tracks)
        _, cls0, _ = tile_objects.place_building(P, 0, kind, openings=openings)
        self.assertEqual([o["kinds"] for o in openings.log], [["beside"]])
        Q, cls, parts = tile_objects.place_building(P, 0, kind, openings=openings, walls=w)
        self.assertEqual((cls, parts, len(openings.log)), (cls0, [], 1))
        self.assertAlmostEqual(float(Q[:, 2].min()), 199.0 - tile_objects.SINK)
        self.assertEqual(float(Q[:, 1].min()), 0.0)


class Survey(unittest.TestCase):
    def test_the_outlines_of_a_district(self):
        from geo import ORIGIN
        with tempfile.TemporaryDirectory() as root:
            for kind in ("OPL", "KR"):
                d = os.path.join(root, "raw", "dtm", f"VS_CZ010_MOMC_500089_20260930_ZPS_{kind}.gpkg")
                os.makedirs(d)
                db = sqlite3.connect(os.path.join(d, f"ZPS_{kind}.gpkg"))
                db.executescript("""create table gpkg_contents(table_name text,data_type text);
                    create table gpkg_geometry_columns(table_name text,column_name text,geometry_type_name text,z integer);""")
                for name, level in (("Budova#010000000103_Test", 1), ("Silnice#010000000503_Test", 0)):
                    db.execute("insert into gpkg_contents values(?,?)", (name, "features"))
                    db.execute("insert into gpkg_geometry_columns values(?,?,?,?)", (name, "shape", "POLYGON", 0))
                    db.execute(f'create table "{name}" (id integer, shape blob, UrovenUmisteniObjektuZPS integer)')
                    ring = [(ORIGIN[0] + x, ORIGIN[1] + y) for x, y in ((0, 0), (5, 0), (5, 5), (0, 5), (0, 0))]
                    wkb = struct.pack("<BIII", 1, 3, 1, 5) + b"".join(struct.pack("<dd", *p) for p in ring)
                    db.execute(f'insert into "{name}" values(?,?,?)', (1, b"GP\x00\x01" + struct.pack("<i", 5514) + wkb, level))
                db.commit()
                db.close()
            self.assertEqual(tw.outlines(root), [("building", 1, [[(0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0), (0.0, 0.0)]])])
            self.assertEqual(tw.outlines(os.path.join(root, "raw")), [])


if __name__ == "__main__":
    unittest.main()
