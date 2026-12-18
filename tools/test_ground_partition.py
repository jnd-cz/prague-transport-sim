# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ground_partition.py: the survey's overlaps, the bed union, the plot height and the terrain cut (#507).

    python -P -E tools/test_ground_partition.py
"""
import math
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ground_partition as gp  # noqa: E402


class Frame:
    E0 = N0 = 0.0


class Ipr:
    """IPR's ground as a function of x, y."""

    def __init__(self, f):
        self.f = f

    def sample(self, E, N):
        return self.f(np.asarray(E, float), np.asarray(N, float))


def sq(x0, y0, x1, y1, z=0.0):
    return [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]


class Area(unittest.TestCase):
    def test_the_box_within_reach_of_the_route_and_the_tracks(self):
        L = {"terrain": {"x0": -5000, "y0": -5000, "dx": 10, "dy": 10, "nx": 1001, "ny": 1001},
             "path": [[0, 0], [1000, 0]], "tracks": [{"p": [[0, 3000], [0, 3100]]}]}
        a = gp.line_area(L, reach=1200)
        self.assertTrue(a.contains(shapely.Point(500, 1100)))
        self.assertFalse(a.contains(shapely.Point(500, 1300)))
        self.assertTrue(a.contains(shapely.Point(0, 4250)))  # (around the track)
        self.assertFalse(a.contains(shapely.Point(3000, 0)))
        self.assertTrue(gp.line_box(L).covers(a))

    def test_a_slice_of_the_citys_is_its_tiles_in_the_box_whole(self):
        from geo import tile_box
        x0, y0, x1, y1 = tile_box(3, 5)
        box = [x0 - 200, y0 - 200, x1 + 200, y1 + 200]
        # (one track in the margin's far corner: the 1.2 km round it would leave the tile's other corner out)
        L = {"box": box, "ground": [[3, 5], [4, 5]], "tracks": [{"p": [[x1 + 150, y1 + 150], [x1 + 190, y1 + 150]]}]}
        a = gp.line_area(L)
        self.assertTrue(a.equals(shapely.box(x0, y0, x1 + 200, y1)))   # (the tile whole, its neighbour to the box's side)
        self.assertTrue(gp.line_area({**L, "ground": []}).is_empty)   # (a box past the city's tiles has no ground)
        self.assertFalse(gp.line_area({**L, "ground": None}).equals(a))   # (a line's: round its tracks)


class Survey(unittest.TestCase):
    def test_higher_rank_holds_the_overlap(self):
        D = {"areas": [{"c": "green", "l": 0, "r": sq(0, 0, 10, 10)}, {"c": "road", "l": 0, "r": sq(5, 0, 15, 10)}]}
        p = gp.survey_pieces(D, shapely.box(-100, -100, 100, 100))
        by = {q["c"]: q["g"].area for q in p}
        self.assertAlmostEqual(by["road"], 100)
        self.assertAlmostEqual(by["green"], 50)

    def test_smaller_wins_between_equal_ranks_and_not_ground_left_out(self):
        D = {"areas": [{"c": "road", "l": 0, "r": sq(0, 0, 10, 10)}, {"c": "road", "l": 0, "r": sq(2, 2, 4, 4)},
                       {"c": "roof", "l": 0, "r": sq(0, 0, 1, 1)}, {"c": "road", "l": 1, "r": sq(0, 0, 3, 3)}]}
        p = gp.survey_pieces(D, shapely.box(-100, -100, 100, 100))
        self.assertEqual(sorted(round(q["g"].area) for q in p), [4, 96])
        self.assertEqual({q["area"] for q in p}, {0, 1})

    def test_a_wall_is_drawn_under_what_outranks_it(self):
        # (#653: a level-0 wall is a piece, drawn from its own outline as the page drew it before #509; a road over it
        # holds the overlap; another level's wall is not one)
        D = {"areas": [{"c": "road", "l": 0, "r": sq(0, 0, 10, 10)}, {"c": "wall", "l": 0, "r": sq(9, 0, 11, 10)},
                       {"c": "wall", "l": 1, "r": sq(20, 0, 21, 10)}]}
        p = gp.survey_pieces(D, shapely.box(-100, -100, 100, 100))
        by = {q["area"]: round(q["g"].area) for q in p}
        self.assertEqual(by, {0: 100, 1: 10})

    def test_clipped_to_the_box(self):
        D = {"areas": [{"c": "road", "l": 0, "r": sq(-5, 0, 5, 10)}]}
        self.assertAlmostEqual(gp.survey_pieces(D, shapely.box(0, 0, 100, 100))[0]["g"].area, 50)


def track(p, n, z=0.0, w=200):
    return {"p": p, "zs": [z] * n if np.isscalar(z) else list(z), "bed": {"l": [w] * n, "r": [w] * n, "meet": [0] * n}}


class Beds(unittest.TestCase):
    def line(self, tracks):
        return {"path": [[0, -50], [0, 50]], "tracks": tracks, "lift": {"step": 2, "unit": 0.001, "v": [0] * 60}}

    def test_overlapping_beds_merge_into_one(self):
        L = self.line([track([[0, 0], [20, 0]], 11), track([[10, -1], [30, 1]], 11)])
        B, outs = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame())
        self.assertEqual(len(outs), 2)
        self.assertEqual(len(shapely.get_parts(B)), 1)
        self.assertGreater(B.area, 4 * 30 - 1)

    def test_a_track_in_a_tunnel_of_its_own_has_no_bed_on_the_ground(self):
        # (#1152: the tube's outline cut out of the bed, a square tube's and a round one's)
        import tile_tunnels as tt
        L = self.line([track([[0, 0], [40, 0]], 21)])
        whole, _ = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame())
        p = tt.shaped(tt.plan([(1, 10.0, 30.0, [(10.0, 0.0), (30.0, 0.0)], [0.0, 0.0])]), lambda xs, ys: np.full(len(np.asarray(xs)), 7.0))
        B, _ = gp.bed_pieces({**L, "tubes": [p]}, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame())
        self.assertAlmostEqual(B.area, whole.area - whole.intersection(p.outline()).area, places=6)
        self.assertLess(B.intersection(p.outline()).area, 1e-9)
        self.assertEqual(len(shapely.get_parts(B)), 2)                   # (the bed before each mouth)
        tt.shaped(p, lambda xs, ys: np.full(len(np.asarray(xs)), 20.0))
        self.assertEqual(p.shape, "round")
        R, _ = gp.bed_pieces({**L, "tubes": [p]}, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame())
        self.assertAlmostEqual(R.area, whole.area - whole.intersection(p.outline()).area, places=6)

    def test_a_gap_of_mm_between_two_beds_is_closed_a_wide_one_stays(self):
        L = self.line([track([[0, 0], [20, 0]], 11), track([[0, 4.005], [20, 4.005]], 11),
                       track([[0, 8.5], [20, 8.5]], 11)])
        B, _ = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame())
        self.assertEqual(len(shapely.get_parts(B)), 2)  # (the 5 mm gap closed, the 0.5 m one kept)
        self.assertAlmostEqual(B.area, 3 * 80 + 0.1, places=2)

    def test_gaps_are_closed_square_by_square_whatever_else_the_box_holds(self):
        # (#715: the gap closed by squares of GAP_CELL; a gap across a square's border closed as well, and the beds in a
        # square the same with beds far away in the box or without)
        L = self.line([track([[190, 0], [210, 0]], 11), track([[190, 4.005], [210, 4.005]], 11)])
        far = self.line([track([[190, 0], [210, 0]], 11), track([[190, 4.005], [210, 4.005]], 11),
                         track([[-900, 50], [-500, 300]], 201), track([[900, 50], [500, -300]], 201)])
        B, _ = gp.bed_pieces(L, shapely.box(-100, -100, 400, 100), Ipr(lambda x, y: x * 0), Frame())
        C, _ = gp.bed_pieces(far, shapely.box(-1000, -1000, 1000, 1000), Ipr(lambda x, y: x * 0), Frame())
        self.assertEqual(len(shapely.get_parts(B)), 1)
        self.assertAlmostEqual(B.area, 2 * 80 + 0.1, places=2)
        sq = shapely.box(150, -50, 250, 50)
        self.assertTrue(shapely.equals_exact(shapely.normalize(B.intersection(sq)), shapely.normalize(C.intersection(sq)), 0.0))

    def test_samples_on_a_structure_left_out(self):
        # (a bridge: the rails 6 m over IPR's ground in the middle of the track)
        z = [0.0] * 4 + [6.0] * 3 + [0.0] * 4
        log = {}
        L = self.line([track([[0, 0], [20, 0]], 11, z)])
        B, _ = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: x * 0), Frame(), log)
        self.assertEqual(len(shapely.get_parts(B)), 2)
        self.assertAlmostEqual(B.area, 4 * 12, places=3)  # (three 2 m stretches on each side kept, four left out)
        self.assertEqual(log["samples on structures, left out"], 3)

    def test_the_bed_ends_at_the_decks_end(self):
        # (#594: a span s 60-100 with a ramp s 60-64, the deck from s 64 (x 14); the lidar falls 6 m from x 11, so its
        # test left out the ramp's sample at x 12 and the bed ended at x 10. The route's deck decides: the bed to x 14)
        L = {"path": [[-50, 0], [50, 0]], "tracks": [track([[0, 0], [20, 0]], 11)], "spans": [[60, 100]],
             "ramps": [[60, 64]], "heights": {"step": 2, "path": [0.0] * 51}, "lift": {"step": 2, "unit": 0.001, "v": [0] * 51}}
        log = {}
        B, _ = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: np.where(x > 11, -6.0, 0.0)), Frame(), log)
        self.assertAlmostEqual(B.bounds[2], 14, places=3)
        self.assertAlmostEqual(B.area, 14 * 4, places=2)
        self.assertEqual(log["samples near a span's end the route's decks decided against the lidar"], 1)
        # (a track crossing under the deck, 6 m below the route, keeps the lidar's test)
        L["tracks"].append(track([[30, -10], [30, 10]], 11, -6.0))
        B, outs = gp.bed_pieces(L, shapely.box(-100, -100, 100, 100), Ipr(lambda x, y: np.where(x > 11, -6.0, 0.0)), Frame())
        self.assertAlmostEqual(dict(outs)[1].area, 20 * 4, places=2)

    def test_route_decks_are_the_spans_less_their_ramps(self):
        self.assertEqual(gp.route_decks({"spans": [[0, 100], [200, 210]], "ramps": [[0, 10], [90, 100], [205, 210]]}),
                         [(10, 90), (200, 205)])

    def test_outline_keep_mask(self):
        import track_beds
        tr = track([[0, 0], [10, 0]], 6)
        full = track_beds.outline(tr, tr["bed"])
        part = track_beds.outline(tr, tr["bed"], keep=[True, True, True, False, False, False])
        self.assertAlmostEqual(full.area, 40, places=3)
        self.assertAlmostEqual(part.area, 16, places=3)


class Plots(unittest.TestCase):
    def test_ring_sample_positions_are_the_original_distances_in_order(self):
        footprint = shapely.Polygon([(0, 0), (3.4, 1), (12, 8), (1, 4)])
        ring = footprint.buffer(0.7, join_style="mitre", mitre_limit=2.0).exterior
        for n in (4, 97):
            expected = [ring.interpolate(k * ring.length / n).coords[0] for k in range(n)]
            actual = gp.ring_samples(footprint, out=0.7, step=ring.length / (n + 0.5))
            np.testing.assert_array_equal(actual, expected)

    def test_height_is_the_median_around_the_footprint(self):
        g = shapely.box(0, 0, 10, 10)
        z = gp.plot_height(g, Ipr(lambda x, y: x), Frame())
        self.assertAlmostEqual(z, 5.0, delta=0.3)

    def test_cut_by_the_classes_above_and_earlier_footprints(self):
        L = {"buildings": [{"p": [[0, 0], [10, 0], [10, 10], [0, 10]], "h": 9, "k": "yes"},
                           {"p": [[5, 0], [15, 0], [15, 10], [5, 10]], "h": 9, "k": "yes"}]}
        above = shapely.box(0, 0, 2, 10)
        p = gp.plot_pieces(L, shapely.box(-100, -100, 100, 100), [above], Ipr(lambda x, y: x * 0 + 200), Frame())
        self.assertEqual([round(q["g"].area) for q in p], [80, 50])
        self.assertEqual([q["z"] for q in p], [200.0, 200.0])


class OnGrid(unittest.TestCase):
    def test_a_vertex_half_a_mm_off_the_grid_goes_one_way_whatever_its_float_noise(self):
        # (hlavni-nadrazi-under-the-magistrala's plot: x 1051.2025 plus or minus the overlays' noise went to 1051.203 in
        # one box and to 1051.202 in the other, #812)
        got = [shapely.get_coordinates(gp.on_grid(shapely.Polygon([(1040.0, -410.0), (x, -400.79), (1040.0, -390.0)])))
               for x in (1051.2025000000003, 1051.2024999999998)]
        np.testing.assert_array_equal(got[0], got[1])
        self.assertIn(1051.203, got[0][:, 0].tolist())


# (a piece of the terrain of tile e-1497_n-2083: GEOS 3.14.1's mitred dilation of its erosion crosses itself)
OPENING = (
    ((-5508.113, 1813.846), (-5508.113, 1824.435), (-5507.4, 1824.6), (-5506.0, 1818.3), (-5495.9, 1820.6),
     (-5496.2, 1821.9), (-5491.0, 1823.3), (-5493.6, 1833.8), (-5494.8, 1833.5), (-5495.5, 1836.2),
     (-5496.5, 1835.9), (-5497.8, 1841.5), (-5496.7, 1842.2), (-5497.9, 1841.9), (-5498.077, 1842.658),
     (-5491.19, 1842.658), (-5489.11, 1834.73), (-5486.62, 1824.49), (-5481.91, 1825.68), (-5482.92, 1829.34),
     (-5483.48, 1831.44), (-5483.57, 1831.78), (-5486.3, 1841.78), (-5486.39, 1842.12), (-5486.54, 1842.658),
     (-5481.978, 1842.658), (-5480.6, 1837.8), (-5479.2, 1838.1), (-5477.6, 1833.0), (-5467.1, 1835.8),
     (-5469.015, 1842.658), (-5388.113, 1842.658), (-5388.113, 1786.017), (-5389.15, 1783.03), (-5390.33, 1780.13),
     (-5393.27, 1775.09), (-5394.59, 1773.26), (-5396.12, 1771.59), (-5397.84, 1770.12), (-5399.72, 1768.86),
     (-5401.68, 1767.99), (-5403.74, 1767.36), (-5405.85, 1766.99), (-5409.59, 1766.92), (-5413.32, 1767.18),
     (-5417.3, 1767.39), (-5424.19, 1767.75), (-5425.18, 1767.84), (-5426.16, 1768.05), (-5429.85, 1769.22),
     (-5432.18, 1770.48), (-5441.01, 1774.98), (-5441.68, 1775.4), (-5445.05, 1778.34), (-5446.18, 1779.84),
     (-5448.54, 1783.28), (-5452.97, 1780.46), (-5454.03, 1780.8), (-5478.2, 1792.19), (-5482.03, 1794.12),
     (-5497.13, 1801.29), (-5498.36, 1802.11), (-5501.11, 1804.29), (-5502.24, 1805.24), (-5503.65, 1806.64),
     (-5504.64, 1807.78), (-5505.51, 1808.98), (-5506.28, 1810.28), (-5507.49, 1812.5), (-5508.113, 1813.846)),
    ((-5460.5, 1824.9), (-5454.5, 1817.3), (-5445.1, 1824.5), (-5438.5, 1814.8), (-5435.5, 1809.5),
     (-5436.7, 1808.2), (-5436.1, 1807.0), (-5435.1, 1805.4), (-5434.0, 1803.5), (-5433.3, 1802.2),
     (-5442.8, 1796.1), (-5442.4, 1795.5), (-5449.2, 1786.3), (-5446.7, 1782.2), (-5424.4, 1796.7),
     (-5418.9, 1788.6), (-5414.8, 1791.2), (-5421.4, 1800.4), (-5422.2, 1799.8), (-5421.1, 1800.9),
     (-5417.5, 1804.1), (-5421.0, 1808.6), (-5426.8, 1806.1), (-5427.5, 1806.1), (-5429.9, 1811.6),
     (-5428.8, 1812.0), (-5430.5, 1815.8), (-5431.4, 1815.4), (-5432.8, 1818.3), (-5432.0, 1818.9),
     (-5434.3, 1822.5), (-5435.1, 1821.9), (-5440.2, 1829.5), (-5442.8, 1827.4), (-5448.4, 1834.2),
     (-5460.5, 1824.9)),
    ((-5414.4, 1831.9), (-5412.9, 1827.4), (-5411.2, 1828.0), (-5409.1, 1823.3), (-5408.1, 1822.8),
     (-5406.0, 1822.3), (-5403.9, 1822.3), (-5395.5, 1813.1), (-5391.9, 1816.5), (-5399.3, 1824.6),
     (-5398.1, 1825.7), (-5396.9, 1827.7), (-5396.3, 1829.6), (-5396.1, 1831.6), (-5396.9, 1832.7),
     (-5396.7, 1838.7), (-5403.3, 1838.9), (-5403.3, 1838.3), (-5406.0, 1838.2), (-5406.9, 1840.5),
     (-5409.0, 1839.7), (-5408.7, 1837.1), (-5410.0, 1836.0), (-5410.6, 1835.0), (-5411.0, 1834.0),
     (-5411.1, 1832.8), (-5414.4, 1831.9)),
    ((-5405.0, 1782.0), (-5400.3, 1779.3), (-5399.0, 1781.6), (-5399.8, 1782.1), (-5398.2, 1785.0),
     (-5397.4, 1784.5), (-5391.2, 1795.2), (-5396.3, 1798.1), (-5397.5, 1796.0), (-5398.0, 1796.3),
     (-5398.4, 1795.6), (-5399.3, 1796.2), (-5401.5, 1792.5), (-5400.0, 1791.6), (-5402.4, 1787.3),
     (-5405.0, 1782.0)),
    ((-5440.9, 1775.9), (-5430.7, 1770.6), (-5426.3, 1778.7), (-5429.0, 1780.2), (-5428.0, 1782.0),
     (-5435.6, 1785.9), (-5438.8, 1779.9), (-5440.2, 1780.6), (-5440.7, 1779.6), (-5439.3, 1778.8),
     (-5440.9, 1775.9)),
    ((-5481.5, 1819.8), (-5476.5, 1808.9), (-5474.1, 1810.0), (-5465.2, 1790.4), (-5456.0, 1794.6),
     (-5468.2, 1821.3), (-5468.9, 1820.9), (-5470.3, 1824.0), (-5471.5, 1823.4), (-5471.9, 1824.2),
     (-5481.5, 1819.8)),
    ((-5449.9, 1810.0), (-5444.7, 1802.7), (-5438.6, 1806.9), (-5443.8, 1814.3), (-5449.9, 1810.0)),
)


class Strips(unittest.TestCase):
    def test_an_opening_geos_returns_invalid_is_made_valid(self):
        # (the difference against it threw and failed three of the lines' 561 tiles, #715)
        P = shapely.Polygon(OPENING[0], OPENING[1:])
        o = gp.opened(P, 1.0)
        self.assertTrue(o.is_valid)
        thin = P.difference(o)
        self.assertLess(thin.area, 0.02 * P.area)       # (the narrow parts alone: corners' slivers, a neck)
        sq = gp.opened(shapely.box(0, 0, 10, 10), 1.0)  # (a valid one comes back as it is)
        self.assertTrue(sq.equals(shapely.box(0, 0, 10, 10)))

    def test_a_thin_strip_by_a_plot_joins_it_a_wide_one_stays(self):
        box = shapely.box(0, 0, 30, 10)
        plots = [{"building": 0, "z": 0, "g": shapely.box(10, 0, 20, 10)}]
        survey = shapely.box(0, 0, 9.6, 10)  # (0.4 m short of the footprint: a strip)
        terrain = box.difference(survey.union(plots[0]["g"]))  # (and 10 m of open ground east of it)
        r = gp.thin_strips(terrain, plots)
        self.assertEqual(r["pieces"], 1)
        self.assertAlmostEqual(r["area"], 4.0, places=3)
        self.assertAlmostEqual(plots[0]["g"].area, 104.0, places=3)

    def test_a_plot_that_took_a_strip_has_no_grid_of_its_own(self):
        # (the strip is on the grid, but GEOS's grid stays with a geometry: a union over the plot snap-rounded every
        # piece in it, a survey vertex 0.3 mm off the grid moved to it, #812)
        plots = [{"building": 0, "z": 0, "g": shapely.box(10, 0, 20, 10)}]
        gp.thin_strips(shapely.box(0, 0, 30, 10).difference(shapely.box(0, 0, 9.6, 10).union(plots[0]["g"])), plots)
        self.assertEqual(float(shapely.get_precision(plots[0]["g"])), 0.0)
        survey = shapely.Polygon([(20.0003, 5), (20.0003, 15), (25, 15), (25, 5)])
        U = shapely.union_all([plots[0]["g"], survey])
        self.assertIn(20.0003, shapely.get_coordinates(U)[:, 0].tolist())

    def test_strips_do_not_go_by_where_the_terrains_rings_start(self):
        # (stairs-beside-a-building's terrain by a plot, on the grid: opened with the grid, a needle 6 m long and 0.5 mm
        # wide along the plot's edge (-2726.399, -1336.031) to (-2725.6, -1344.2) for three of its ring's starts and none
        # for the fourth, and float noise 300 m off chose which, #812)
        ring = [(-2725.024, -1351.031), (-2725.64, -1351.031), (-2725.0, -1350.9), (-2725.6, -1344.2), (-2726.399, -1336.031),
                (-2720.85, -1334.77), (-2719.02, -1342.41), (-2718.42, -1342.33), (-2717.75, -1342.83), (-2716.48, -1348.89)]
        edge = shapely.box(-2727.4, -1345.0, -2724.9, -1335.5)
        got = []
        for k in range(4):
            r = ring[k:] + ring[:k]
            th = gp.thin_parts(shapely.Polygon(r + r[:1]))
            self.assertLess(th.intersection(edge).area, 1e-6)
            got.append(shapely.normalize(th))
        self.assertTrue(all(g.equals_exact(got[0], 0.0) for g in got))

    def test_strips_read_their_tile_and_its_margin_alone(self):
        # (a footprint and a survey area 0.4 m apart across a tile's edge: the strip between them as the opening of the
        # whole terrain gives it, one piece across the edge; and the same strip whatever terrain lies beyond the margin,
        # #812: GEOS's buffer of the whole box's terrain moved its vertices with the box)
        from geo import tile_box, tile_index
        (e, _), (n, _) = tile_index([0.0, 0.0], [0.0, 0.0])
        X = tile_box(int(e), int(n))[2]  # (the tile's east edge)
        plot = shapely.box(X - 20, 0, X + 20, 10)
        survey = shapely.box(X - 20, 10.4, X + 20, 30)
        box = shapely.box(X - 40, -20, X + 40, 50)
        terrain = box.difference(plot.union(survey))
        thin = gp.thin_parts(terrain)
        whole = terrain.difference(terrain.buffer(-0.5).buffer(0.5, join_style="mitre"))
        self.assertEqual(len(shapely.get_parts(thin)), 1)
        self.assertAlmostEqual(thin.area, whole.area, places=2)
        self.assertAlmostEqual(thin.area, 16.0, delta=0.1)  # (40 m by 0.4 m, its ends rounded where they open)
        far = shapely.box(X + 900, 2000, X + 1400, 2600).difference(shapely.box(X + 1000, 2100, X + 1000.3, 2400))
        thin2 = gp.thin_parts(terrain.union(far))
        near = shapely.box(X - 40, -20, X + 40, 50)
        self.assertTrue(thin2.intersection(near).equals_exact(thin.intersection(near), 0.0))


class Terrain(unittest.TestCase):
    def setUp(self):
        self.x = np.array([0, 10, 10, 0], float)
        self.y = np.array([0, 0, 10, 10], float)
        self.T = np.array([[0, 1, 2], [0, 2, 3]])
        self.box = shapely.box(0, 0, 10, 10)

    def test_cut_kept_and_areas(self):
        r = gp.cut_terrain(self.x, self.y, self.T, shapely.box(6, 1, 8, 3), self.box, threads=1)
        self.assertEqual((r["cut"], r["kept"], r["dropped"]), (1, 1, 0))
        self.assertAlmostEqual(r["kept_area"] + r["new_area"], 96, places=6)

    def test_dropped_under_the_cover(self):
        r = gp.cut_terrain(self.x, self.y, self.T, shapely.box(-1, -1, 11, 5).union(shapely.box(5, -1, 11, 11)),
                           self.box, threads=1)
        self.assertEqual(r["dropped"], 1)
        self.assertAlmostEqual(r["kept_area"] + r["new_area"], 100 - 50 - 25, places=6)

    def test_cut_by_the_box(self):
        r = gp.cut_terrain(self.x, self.y, self.T, shapely.Polygon(), shapely.box(0, 0, 5, 10), threads=1)
        self.assertEqual(r["cut"], 2)
        self.assertAlmostEqual(r["kept_area"] + r["new_area"], 50, places=6)

    def test_a_needle_thinner_than_the_grid_is_no_remain(self):
        # (#812, modranska-skola-ramp: needles 0.2-0.3 mm wide along a building's edge, kept in one box and not in
        # another. A cover leaving a strip 0.3 mm wide and 10 m long (3e-3 m2, over SLIVER) leaves no remain; 2 mm wide
        # it does)
        for w, n in ((0.0003, 0), (0.002, 1)):
            r = gp.cut_terrain(self.x, self.y, self.T, shapely.box(-1, -1, 10 - w, 11), self.box, threads=1, geometry=True)
            self.assertEqual(len(r["remains"]), n, w)

    def test_the_cover_from_its_pieces_per_tile(self):
        # (#812, yard-at-a-sidewalk: the cover united for the whole box kept a crossing's node as a vertex by what else
        # the box held; from the pieces each tile unites its own, in an order by place, and cuts as the united cover)
        pieces = [shapely.box(6, 1, 8, 3), shapely.box(7, 2, 9, 4), shapely.box(-50, -50, -40, -40)]
        a = gp.cut_terrain(self.x, self.y, self.T, shapely.union_all(pieces), self.box, threads=1, geometry=True)
        for order in (pieces, pieces[::-1]):
            b = gp.cut_terrain(self.x, self.y, self.T, order, self.box, threads=1, geometry=True)
            self.assertEqual((b["cut"], b["kept"], b["dropped"]), (a["cut"], a["kept"], a["dropped"]))
            self.assertAlmostEqual(b["new_area"], a["new_area"], places=6)
            self.assertEqual([round(g.area, 9) for _, g in b["remains"]], [round(g.area, 9) for _, g in a["remains"]])

    def test_a_long_edge_cut_by_the_box_leans_only_near_the_box(self):
        # (#715, Vltava's bank by e-1487_n-2081: an edge of 270 m cut by the box at x 6 or not, on the mm grid, lay
        # 0.05 mm apart 200 m inside; split every CUT_SEG first, it is the same away from the box's edge)
        bank = shapely.Polygon([(-266.893, 2666.373), (-230.0911, 2701.2507), (300.4567, 2619.6543), (300.4567, 2500.0), (-266.893, 2500.0)])
        near = shapely.box(-240, 2600, -190, 2720)
        got = []
        for x1 in (6.0, 306.0):
            g = gp.polygonal(gp.on_grid(gp.cut_by(bank, shapely.box(-900, 2300, x1, 3300))))
            got.append(shapely.normalize(shapely.clip_by_rect(g, *near.bounds)))
            plain = gp.polygonal(gp.on_grid(bank.intersection(shapely.box(-900, 2300, x1, 3300))))
            got.append(shapely.normalize(shapely.clip_by_rect(plain, *near.bounds)))
        self.assertTrue(shapely.equals_exact(got[0], got[2], 0.0))
        self.assertFalse(shapely.equals_exact(got[1], got[3], 0.0))   # (cut whole: apart)

    def test_the_cover_by_fixed_squares_whatever_the_box_cut_off(self):
        # (#715: a tile's triangles reach farther in one box than in another, and a piece the box cuts ends elsewhere;
        # the cover is united square by square of COVER_CELL, so a triangle crossing the squares' lines is cut as by the
        # whole cover, and the same whatever the box held of the pieces far from it)
        x, y = np.array([30.0, 80.0, 80.0, 30.0, 30.0, 80.0]), np.array([30.0, 30.0, 80.0, 80.0, -400.0, -400.0])
        T = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 1]])
        near = [shapely.box(45, 45, 60, 70), shapely.Polygon([(40, 52), (75, 49.37), (70, 55)])]
        got = []
        for cut_at in (-300.0, -380.0):
            far = shapely.box(20, cut_at, 90, 40.5)   # (reaching the near triangles' tile, cut by the box at cut_at)
            r = gp.cut_terrain(x, y, T, near + [far], shapely.box(0, cut_at, 100, 100), threads=1, geometry=True)
            got.append(sorted(shapely.to_wkb(shapely.normalize(g)) for i, g in r["remains"] if i < 2))
            whole = shapely.union_all(near + [far])
            self.assertAlmostEqual(sum(g.area for i, g in r["remains"] if i < 2),
                                   shapely.box(30, 30, 80, 80).difference(whole).area, delta=0.01)   # (on the mm grid)
        self.assertEqual(got[0], got[1])

    def test_a_piece_along_the_tiles_cut_unites(self):
        # (vinohradska-raised-corridor, line 9: a plot reaching past the edge of the box its tile's cover is cut to
        # (y = -1464) and back twice; clip_by_rect's ring of it crossed itself there and the union failed, #812)
        ring = [(2612.12, -1463.38), (2611.781, -1463.331), (2611.78, -1463.331), (2611.49, -1463.29), (2610.7, -1464.38),
                (2610.79, -1464.71), (2608.584, -1464.545), (2608.52, -1464.54), (2608.555, -1464.444), (2608.66, -1464.16),
                (2608.22, -1463.419), (2608.219, -1463.417), (2608.03, -1463.1), (2607.04, -1463.09), (2606.95, -1465.57),
                (2606.4, -1465.539), (2606.4, -1458), (2630.4, -1458), (2630.4, -1466.977), (2626.91, -1466.74),
                (2626.95, -1464.24), (2626.17, -1464.21), (2626.162, -1464.22), (2625.4, -1465.25), (2625.42, -1465.51),
                (2623.25, -1465.36), (2623.262, -1465.276), (2623.3, -1465.02), (2622.7, -1464), (2622.402, -1464.007),
                (2621.79, -1464.02), (2621.68, -1466.49), (2621.4, -1466.475), (2612.4, -1465.995), (2612.31, -1465.99),
                (2612.468, -1463.467), (2612.47, -1463.43)]
        piece = shapely.Polygon(ring)
        self.assertFalse(shapely.clip_by_rect(piece, 2295, -1982, 2814, -1464).is_valid)
        x, y = np.array([2296.0, 2813.0, 2813.0, 2296.0]), np.array([-1981.0, -1981.0, -1465.0, -1465.0])
        r = gp.cut_terrain(x, y, np.array([[0, 1, 2], [0, 2, 3]]), [piece], shapely.box(2290, -1990, 2820, -1460), threads=1)
        self.assertAlmostEqual(r["kept_area"] + r["new_area"], 517 * 516 - piece.intersection(shapely.box(2296, -1981, 2813, -1465)).area, places=2)


class Water(unittest.TestCase):
    """WaterLevels (#632): a point's level from the banks of its own water it sees over the water, past no cut."""

    def test_the_level_steps_at_a_weir(self):
        W = shapely.box(0, 0, 600, 40)
        weir = shapely.LineString([(300, -5), (300, 45)])
        lv = gp.WaterLevels(W, [weir], Ipr(lambda x, y: np.where(x < 300, 12.0, 10.0)), Frame())
        z = lv.at(np.array([150.0, 290.0, 310.0, 450.0]), np.array([20.0, 20.0, 20.0, 20.0]))
        self.assertEqual(z.tolist(), [12.0, 12.0, 10.0, 10.0])
        # (a corner on the weir: its own side's level, seen from inside its triangle)
        z = lv.at(np.array([300.0, 300.0]), np.array([20.0, 20.0]), np.array([298.0, 302.0]), np.array([20.0, 20.0]))
        self.assertEqual(z.tolist(), [12.0, 10.0])

    def test_no_bank_across_an_island(self):
        W = shapely.box(0, 0, 600, 100).difference(shapely.box(100, 30, 500, 70))
        lv = gp.WaterLevels(W, [], Ipr(lambda x, y: np.where(y > 50, 20.0, 10.0)), Frame())
        z = lv.at(np.array([300.0, 300.0]), np.array([85.0, 15.0]))
        self.assertEqual(z.tolist(), [20.0, 10.0])

    def test_a_pond_by_the_river_its_own_level(self):
        W = shapely.union_all([shapely.box(0, 0, 600, 40), shapely.box(200, 60, 230, 80)])
        lv = gp.WaterLevels(W, [], Ipr(lambda x, y: np.where(y > 50, 30.0, 10.0)), Frame())
        z = lv.at(np.array([215.0, 215.0]), np.array([70.0, 20.0]))
        self.assertEqual(z.tolist(), [30.0, 10.0])


def keyed(P):
    return sorted(map(tuple, np.round(P, 6).tolist()))


class UntaggedWays(unittest.TestCase):
    def test_a_way_is_read_from_the_extract_once(self):
        import tempfile
        asked = []

        def read(ids):
            asked.append(sorted(ids))
            return {7: [(50.1, 14.4), (50.2, 14.5)], 9: [(50.3, 14.6), (50.4, 14.7)]}   # (8: not in the extract)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "index", "untagged-ways.json")
            first = gp.untagged_ways({7, 8}, path, read)
            self.assertEqual(first, {7: [[50.1, 14.4], [50.2, 14.5]]})
            self.assertEqual(gp.untagged_ways({7, 8}, path, read), first)      # (from the file, the missing one too)
            self.assertEqual(gp.untagged_ways({8, 9}, path, read), {9: [[50.3, 14.6], [50.4, 14.7]]})
            self.assertEqual(asked, [[7, 8], [9]])
            self.assertEqual(gp.untagged_ways(set(), path, read), {})


class Grid(unittest.TestCase):
    def test_a_needle_of_float_noise_is_gone_on_the_grid(self):
        # (building 1174's plot in lattice-cell's tile, #812: a needle 9.4 m long, its base a few 1e-13 m wide)
        base = (-1009.7171, 518.4534)
        ring = [(-1030.0, 491.1), (-975.4, 500.0), (-997.44, 529.25), (-1004.8, 526.53), base, (-1004.9, 526.6),
                (base[0] + 3e-13, base[1] - 2e-13), (-1014.27, 509.35)]
        plain = [(-1030.0, 491.1), (-975.4, 500.0), (-997.44, 529.25), (-1004.8, 526.53), base, (-1014.27, 509.35)]
        a, b = [{"g": shapely.Polygon(ring)}], [{"g": shapely.Polygon(plain)}]
        gp.on_the_grid(a)
        gp.on_the_grid(b)
        self.assertTrue(shapely.equals_exact(shapely.normalize(a[0]["g"]), shapely.normalize(b[0]["g"]), 0))
        self.assertFalse(np.isclose(shapely.get_coordinates(a[0]["g"]), (-1004.9, 526.6)).all(1).any())
        # (and a piece left under SLIVER goes)
        c = [{"g": shapely.box(0, 0, 0.005, 0.01)}, {"g": shapely.box(0, 0, 1, 1)}]
        self.assertEqual(len(gp.on_the_grid(c)), 1)


class WaterLocality(unittest.TestCase):
    """#812: a level reads the water within WATER_FAR of its point, and nothing of where the box ends."""
    # (a pond with corners off the grid, and a river that runs out of either box)
    POND = shapely.Polygon([(13.3, 7.1), (61.7, 4.4), (78.2, 39.9), (40.6, 71.3), (9.8, 48.2)])
    RIVER = shapely.Polygon([(-2000.3, -40.2), (2000.7, -60.4), (2000.2, 30.6), (300.1, 45.3), (-2000.9, 20.1)])

    def test_a_banks_samples_do_not_follow_where_its_ring_starts(self):
        c = list(self.POND.exterior.coords)[:-1]
        turned = shapely.Polygon(c[2:] + c[:2])
        self.assertEqual(keyed(gp.bank_samples(self.POND.boundary)), keyed(gp.bank_samples(turned.boundary)))
        # (nor how far the water runs: another pond merged in at its far end leaves the near samples as they were)
        more = shapely.union_all([self.POND, shapely.box(75, 30, 140, 36)])
        near = lambda P: keyed(P[P[:, 0] < 60])  # noqa: E731
        self.assertEqual(near(gp.bank_samples(self.POND.boundary)), near(gp.bank_samples(more.boundary)))
        # (about one sample every WATER_STEP m)
        n = len(gp.bank_samples(self.POND.boundary))
        self.assertTrue(self.POND.length / gp.WATER_STEP <= n <= 1.5 * self.POND.length / gp.WATER_STEP, n)
        # (the old samples, spaced evenly from the ring's first point, moved with it)
        old = lambda g: shapely.get_coordinates(shapely.line_interpolate_point(g, np.linspace(0, g.length, int(g.length / 10))))  # noqa: E731
        self.assertNotEqual(keyed(old(self.POND.boundary)), keyed(old(turned.boundary)))

    def test_a_level_is_the_same_in_a_small_box_and_a_larger(self):
        from geo import ORIGIN
        ipr = Ipr(lambda x, y: 180.0 + 0.002 * x + 0.5 * np.sin(x / 37.0) + 0.3 * np.cos(y / 11.0))
        px, py = np.linspace(-300.5, 300.5, 41), np.linspace(-35.2, 20.3, 41)
        out = []
        for box in (shapely.box(-700.37, -400.81, 700.12, 400.55), shapely.box(-1203.9, -900.4, 1207.6, 903.2)):
            lv = gp.WaterLevels(self.RIVER, [], ipr, Frame(), extent=box.buffer(gp.WATER_FAR))
            self.assertEqual(((lv.x0 + ORIGIN[0]) % gp.WATER_RES, (lv.y1 + ORIGIN[1]) % gp.WATER_RES), (0.0, 0.0))
            out.append(lv.at(px, py))
        self.assertTrue(np.isfinite(out[0]).all())
        self.assertEqual(out[0].tolist(), out[1].tolist())

    def test_a_sight_line_along_a_cells_edge_reads_one_cell_in_any_box(self):
        # (#812, rasinovo-quay: a line of sight along x = -744, its sample's x -744 within 1e-13 m, read the wet cell
        # west of the edge with one ring of tiles and the dry one east of it with two. Here the line runs along the
        # lake's east edge in the raster, and a pond far west moves the raster's origin from -50 to -2000)
        lake, pond = shapely.box(-50, -50, 0, 50), shapely.box(-2000, -1000, -1990, -990)
        W = shapely.union_all([lake, pond])
        ipr = Ipr(lambda x, y: np.full(np.shape(x), 10.0))
        lvs = [gp.WaterLevels(W, [], ipr, Frame(), extent=e) for e in (shapely.box(-100, -100, 100, 100), shapely.box(-2100, -1100, 100, 100))]
        # (the first dry cell's west edge on the row of y = 0; past the raster's end a cell is dry)
        edges = [lv.x0 + np.flatnonzero(lv.grid[int(lv.y1), :])[-1] + 1 for lv in lvs]
        self.assertEqual(edges[0], edges[1])
        seen = []
        for lv in lvs:
            lv.P = np.array([[edges[0] - 1e-13, 20.0]])
            seen.append(lv._seen(np.array([edges[0] - 1e-13, -20.0]), np.array([0])).tolist())
        self.assertEqual(seen[0], seen[1])

    def test_a_cell_is_wet_by_its_centre_in_the_water(self):
        from geo import ORIGIN
        W = shapely.Polygon([(-40.3, -20.7), (60.2, -25.1), (75.9, 30.4), (-10.6, 44.8)],
                            [[(-5.25, -4.6), (20.45, -6.35), (12.7, 15.15)], [(40.3, 0.7), (50.6, 0.9), (50.4, 10.2), (40.7, 10.4)]])
        kx0, ky1, nx, ny = math.floor(-60 + ORIGIN[0]), math.ceil(60 + ORIGIN[1]), 160, 130
        g = gp.wet_cells(W, kx0, ky1, nx, ny)
        cx = (kx0 + np.arange(nx) + 0.5) - ORIGIN[0]
        cy = (ky1 - np.arange(ny) - 0.5) - ORIGIN[1]
        X, Y = np.meshgrid(cx, cy)
        np.testing.assert_array_equal(g, shapely.contains_xy(W, X, Y))
        self.assertGreater(g.sum(), 5000)

    def test_an_island_cut_open_by_the_extent_is_the_same_cells_as_whole(self):
        # (#812, Císařská louka by vysehrad-wall-over-the-ramp: an island 1.5 km long, a hole in the river with two rings
        # of tiles and a bay opened by the raster's extent with one. Drawn as polygons, an outer ring's fill took its
        # boundary's cells and a hole's took them back, and the sight lines grazing the island saw 91 banks or 67)
        from PIL import Image, ImageDraw
        island = shapely.Polygon([(-50.2, -30.4), (300.7, -25.3), (1500.5, -10.2), (1480.1, 30.1), (200.3, 28.7), (-40.6, 12.2)])
        W = shapely.box(-3000.3, -100.7, 3000.6, 100.2).difference(island)
        ipr = Ipr(lambda x, y: 180.0 + 0.002 * x + 0.3 * np.cos(y / 11.0) + 0.2 * np.sin(x / 23.0))
        boxes = shapely.box(-400.4, -200.2, 400.3, 200.6), shapely.box(-1400.8, -200.2, 1450.1, 200.6)
        small, large = (b.buffer(gp.WATER_FAR) for b in boxes)
        self.assertEqual(len(W.intersection(small).interiors), 0)  # (cut open: a bay)
        self.assertEqual(len(W.intersection(large).interiors), 1)
        lvs = [gp.WaterLevels(W, [], ipr, Frame(), extent=e) for e in (small, large)]

        def cells(lv, grid):
            # (the cells of x -800 .. 800, y -95 .. 95, each by its S-JTSK column and row)
            from geo import ORIGIN
            c = np.arange(math.floor(-800 + ORIGIN[0]), math.floor(800 + ORIGIN[0])) - lv.kx0
            r = lv.ky1 - np.arange(math.ceil(95 + ORIGIN[1]), math.ceil(-95 + ORIGIN[1]), -1)
            return grid[np.ix_(r, c)]
        np.testing.assert_array_equal(cells(lvs[0], lvs[0].grid), cells(lvs[1], lvs[1].grid))
        px, py = np.linspace(-300.3, 250.7, 23), np.full(23, 40.2)
        self.assertEqual(lvs[0].at(px, py).tolist(), lvs[1].at(px, py).tolist())
        # (drawn as polygons, the old raster: the island's bank wet in the bay, dry round the hole)
        old = []
        for lv, e in zip(lvs, (small, large)):
            from geo import ORIGIN
            im = Image.new("1", lv.grid.shape[::-1], 0)
            d = ImageDraw.Draw(im)

            def px_(c, lv=lv):
                c = np.asarray(c)
                return list(zip(((c[:, 0] + ORIGIN[0]) - lv.kx0).tolist(), (lv.ky1 - (c[:, 1] + ORIGIN[1])).tolist()))
            for g in shapely.get_parts(W.intersection(e)):
                d.polygon(px_(g.exterior.coords), fill=1)
                for h in g.interiors:
                    d.polygon(px_(h.coords), fill=0)
            old.append(cells(lv, np.asarray(im, bool)))
        self.assertGreater((old[0] != old[1]).sum(), 100)

    def test_no_bank_farther_than_water_far(self):
        # (a lake's middle, 600 m from every bank: no level, where the old fallback read banks at any distance; the
        # build gives such a corner the lidar's height. Prague's widest water, the Vltava, is under 400 m across)
        W = shapely.Point(0, 0).buffer(600, 64)
        lv = gp.WaterLevels(W, [], Ipr(lambda x, y: np.full(np.shape(x), 10.0)), Frame())
        z = lv.at(np.array([0.0, 450.0]), np.array([0.0, 0.0]))
        self.assertTrue(np.isnan(z[0]))
        self.assertEqual(z[1], 10.0)

    def test_osms_water_and_its_cuts_are_looked_up_round_every_corner_of_the_box(self):
        # (vysehrad-wall-over-the-ramp: OSM was looked up in lat/lon from the box's two corners, which with the frame
        # turned ~8° against lat/lon leave the other two out; a pond 174 m from one was in the next ring's build only,
        # #812. A fake extract here: a way is found when one of its nodes lies in the lookup's box, as osm_local's; and a
        # frame turned 8° by a plain rotation, geo.Frame's lookup box over it, so the test needs no raw/proj grid)
        from unittest import mock
        import geo
        import osm_local

        class Turned:
            bbox = geo.Frame.bbox
            c, s = math.cos(math.radians(8.0)), math.sin(math.radians(8.0))

            def ll(self, x, y):
                x, y = np.asarray(x, float), np.asarray(y, float)
                return 50.07 + (self.s * x + self.c * y) / 111_000, 14.42 + (self.c * x - self.s * y) / 71_000

            def xy(self, lat, lon):
                u, v = (np.asarray(lon, float) - 14.42) * 71_000, (np.asarray(lat, float) - 50.07) * 111_000
                return self.c * u + self.s * v, -self.s * u + self.c * v
        F, box = Turned(), shapely.box(-1500.0, -3500.0, 0.0, -2000.0)
        la, lo = F.ll([-1500.0, 0.0], [-3500.0, -2000.0])
        two = (min(la), min(lo), max(la), max(lo))

        def inside(q, lat, lon):
            return q[0] <= lat <= q[2] and q[1] <= lon <= q[3]
        corner = next(c for c in ((-1500.0, -2000.0), (0.0, -3500.0)) if not inside(two, *F.ll(*c)))
        sx, sy = (5.0 if corner[0] < 0 else -15.0), (-15.0 if corner[1] > -3000 else 5.0)
        xs = [corner[0] + sx, corner[0] + sx + 10, corner[0] + sx + 10, corner[0] + sx, corner[0] + sx]
        ys = [corner[1] + sy, corner[1] + sy, corner[1] + sy + 10, corner[1] + sy + 10, corner[1] + sy]
        lat, lon = F.ll(xs, ys)
        pond = {"nodes": [1, 2, 3, 4, 1], "geometry": [{"lat": a, "lon": b} for a, b in zip(lat, lon)]}

        def ways(keep, bbox):
            return [pond] if any(inside(bbox, g["lat"], g["lon"]) for g in pond["geometry"]) else []
        self.assertEqual(ways(None, two), [])  # (the two corners' box leaves the pond out)
        with mock.patch.object(osm_local, "ways", ways), mock.patch.object(osm_local, "relations", lambda keep: []):
            W = gp.osm_water(box, F)
            cuts = gp.water_cuts(box, F)
        self.assertAlmostEqual(W.area, 100.0, delta=0.5)
        self.assertEqual(len(cuts), 1)


if __name__ == "__main__":
    unittest.main()
