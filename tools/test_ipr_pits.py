# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's pits under the survey's streets (tools/ipr_pits.py, #867): python -P -E tools/test_ipr_pits.py (no raw/)."""
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ipr_pits as ip  # noqa: E402

ROAD, SIDEWALK, PAVED = (1 + ip.STREET.index(c) for c in ("road", "sidewalk", "paved"))


def street(n=60, z=240.0):
    """A level street (n x n cells at z, tilted 1 % east) and its class codes: road west of column 30, sidewalk east."""
    jj, ii = np.mgrid[0:n, 0:n]
    a = z + 0.01 * ii.astype(np.float64)
    cls = np.where(ii < 30, ROAD, SIDEWALK).astype(np.uint8)
    return a, cls


def level(j, i):
    """DMR 5G with a level street: no pit in the 2009-2013 lidar."""
    return 240.1


def dig(a, j, i, h, w, depth):
    a[j:j + h, i:i + w] -= depth
    return a


def verdicts(a, cls, **kw):
    return {(p["j"] // 10, p["i"] // 10): p for p in ip.pits(a, cls, **kw)}


class Pits(unittest.TestCase):
    def test_a_pit_in_the_road_is_filled_from_its_rim(self):
        a, cls = street()
        dig(a, 10, 10, 4, 5, 4.0)  # (Táboritská: 5 x 4 cells, 4 m deep, a flat floor)
        (p,) = ip.pits(a, cls, survey_z=lambda j, i: 240.1, dmr=level)
        self.assertIsNone(p["kept"])
        self.assertEqual(p["class"], "road")
        self.assertAlmostEqual(p["depth"], 4.0, places=1)
        rr, cc, z = p["cells"]
        self.assertEqual(len(rr), 20)
        self.assertLess(np.abs(z - (240 + 0.01 * cc)).max(), 0.01)  # (the rim's plane: the street's own tilt)

    def test_beside_the_street_stair_well_and_trench_are_kept(self):
        a, cls = street()
        cls[:, 50:] = ip.NO  # (a yard east of the sidewalk, off the survey)
        cls[35:45, 10:20] = ip.KEPT  # (stairs down in the road's area)
        dig(a, 10, 52, 4, 4, 2.0)  # (off the street)
        dig(a, 37, 12, 4, 4, 2.0)  # (the stair's well)
        dig(a, 52, 5, 3, 20, 1.5)  # (a trench along the road: 20 m long)
        got = {p["j"] // 10 * 10 + p["i"] // 10: p["kept"] for p in ip.pits(a, cls, survey_z=lambda j, i: 240.2)}
        self.assertEqual(got.get(15), "off the street")
        self.assertEqual(got.get(31), "stairs or a wall")
        self.assertEqual(len(got), 2)  # (the trench is no pit)

    def test_another_level_and_a_rough_rim_are_kept(self):
        a, cls = street()
        cls[5:20, 5:20] = ip.OTHER  # (a deck over the road)
        dig(a, 10, 10, 3, 3, 2.0)
        dig(a, 40, 10, 3, 3, 2.0)
        a[36:47, 6:9] += 1.5  # (a wall's top beside the second one, on the road's class: no plane)
        got = {p["j"] // 10: p["kept"] for p in ip.pits(a, cls)}
        self.assertEqual(got[1], "under the ground's level")
        self.assertEqual(got[4], "rim not level")

    def test_a_pit_at_a_kerb_reads_its_own_side_of_the_rim(self):
        # (Bělohorská: a sidewalk pit beside the kerb, the road 0.15 m under the sidewalk)
        a, cls = street()
        a[:, :30] -= 0.15
        dig(a, 20, 30, 3, 3, 3.0)
        (p,) = ip.pits(a, cls, survey_z=lambda j, i: 240.3, dmr=level)
        self.assertIsNone(p["kept"])
        self.assertEqual(p["class"], "sidewalk")
        self.assertLess(p["rough"], 0.05)

    def test_off_the_survey_level_is_kept(self):
        a, cls = street()
        dig(a, 10, 10, 4, 4, 3.0)
        (p,) = ip.pits(a, cls, survey_z=lambda j, i: 238.9)
        self.assertEqual(p["kept"], "not at the survey's level")

    def test_a_pit_fills_only_where_dmr5g_is_level(self):
        a, cls = street()
        cls[:] = PAVED
        dig(a, 10, 10, 4, 4, 1.5)
        dig(a, 40, 40, 4, 4, 1.5)
        dmr = lambda j, i: 240.1 if j < 30 else 238.7  # noqa: E731  (the second in the 2009-2013 lidar too)
        got = {p["j"] // 30: p["kept"] for p in ip.pits(a, cls, dmr=dmr)}
        self.assertEqual(got, {0: None, 1: "in DMR 5G too"})
        (p,) = ip.pits(dig(street()[0], 10, 10, 4, 4, 1.5), np.full((60, 60), PAVED, np.uint8))
        self.assertEqual(p["kept"], "in DMR 5G too")  # (no DMR: kept)
        # (Na Vápence's garage ramp: a road's pit 3 m deep, in the 2009-2013 lidar 1.6 m under the rim: it stays)
        a, cls = street()
        dig(a, 10, 10, 5, 11, 3.0)
        (p,) = ip.pits(a, cls, survey_z=lambda j, i: 239.7, dmr=lambda j, i: 238.5)
        self.assertEqual((p["class"], p["kept"]), ("road", "in DMR 5G too"))
        (p,) = ip.pits(a, cls, survey_z=lambda j, i: 239.7, dmr=level)
        self.assertIsNone(p["kept"])

    def test_a_long_pit_fills_where_dmr5g_is_level(self):
        # (Škrétova: 5 x 13 cells in the road, level in DMR 5G)
        a, cls = street()
        dig(a, 10, 5, 13, 5, 4.0)
        dig(a, 30, 40, 18, 4, 4.0)  # (18 m: a trench, no pit)
        (p,) = ip.pits(a, cls, dmr=lambda j, i: 240.05)
        self.assertIsNone(p["kept"])
        (p,) = ip.pits(a, cls, dmr=lambda j, i: 236.1)
        self.assertEqual(p["kept"], "in DMR 5G too")

    def test_a_pit_half_off_the_survey_fills_its_street_cells(self):
        a, cls = street()
        cls[:, :12] = ip.NO  # (a yard west of the road)
        dig(a, 10, 10, 4, 5, 2.0)  # (2 of its 5 columns in the yard)
        (p,) = ip.pits(a, cls, dmr=level)
        self.assertIsNone(p["kept"])
        self.assertEqual(sorted(set(p["cells"][1].tolist())), [12, 13, 14])
        cls[:, :13] = ip.NO  # (and mostly off it: kept)
        (p,) = ip.pits(a, cls)
        self.assertEqual(p["kept"], "off the street")

    def test_shallow_pits_are_none(self):
        a, cls = street()
        dig(a, 10, 10, 4, 4, 0.8)
        self.assertEqual(ip.pits(a, cls), [])

    def test_a_street_pit_carries_the_cells_round_it(self):
        a, cls = street()
        dig(a, 10, 10, 4, 5, 4.0)
        dig(a, 40, 52, 4, 4, 2.0)
        cls[:, 50:] = ip.NO  # (the second off the survey: no street pit)
        got = {p["class"]: p["round"] for p in ip.pits(a, cls, survey_z=lambda j, i: 240.1, dmr=level)}
        self.assertIsNone(got[None])
        rr, cc = got["road"]
        self.assertGreater(len(rr), 30)
        self.assertFalse(((rr >= 9) & (rr <= 14) & (cc >= 10) & (cc <= 14)).any())  # (none in the pit, none beside it)
        self.assertTrue(((rr >= 7) & (rr <= 16) & (cc >= 7) & (cc <= 17)).all())  # (within 3 m of it)


def deck_end(n=60):
    """A road under a deck (rows 10-40, columns 5-45) that ends on a footing (rows 41-42, off the streets) and an
    approach road on its embankment beyond it at 247 m (rows 43 on, the same class): the street at 240 m tilted 1 %
    east, the raster under the deck climbing from row 31 to the approach's level (Slánská, #996). Returns the raster,
    the class codes, the deck codes and the street areas' own levels."""
    jj, ii = np.mgrid[0:n, 0:n]
    street = 240 + 0.01 * ii.astype(np.float64)
    deck = np.zeros((n, n), np.int32)
    deck[10:41, 5:46] = 1
    a = street.copy()
    ramp = (jj >= 31) & (jj <= 42) & (ii >= 5) & (ii <= 45)
    a[ramp] = street[ramp] + (jj[ramp] - 30) / 12.0 * (247 - street[ramp])
    a[43:] = 247.0
    cls = np.full((n, n), ROAD, np.uint8)
    cls[41:43] = ip.NO
    return a, cls, deck, lambda j, i: 247.0 if j >= 43 else 240 + 0.01 * i


class Ramps(unittest.TestCase):
    def test_a_ramp_under_a_decks_end_is_cut_to_the_street(self):
        a, cls, deck, level = deck_end()
        got = ip.ramps(a, cls, deck, level, lambda j, i: 247.5 if deck[j, i] else float("nan"), dmr=lambda j, i: 240.3)
        (p,) = [p for p in got if p["kept"] is None]
        self.assertEqual(p["class"], "road")
        self.assertGreater(p["high"], 5.0)
        self.assertGreaterEqual(p["clear"], ip.CLEAR_SHARE)
        rr, cc, z = p["cells"]
        self.assertTrue(((rr >= 31) & (rr <= 40)).all())  # (the ramp's cells: the footing and the approach stay)
        self.assertGreater(len(rr), 300)
        self.assertLess(np.abs(z - (240 + 0.01 * cc)).max(), 0.05)  # (the street's own tilt, from its rim)

    def test_a_cover_is_the_decks_top_and_stays(self):
        # (Národní divadlo: the raster over the passage is the street on the cover, at the deck's level all over it)
        a, cls, deck, level = deck_end()
        a[10:41, 5:46] = 247.3
        got = ip.ramps(a, cls, deck, level, lambda j, i: 247.5 if deck[j, i] else float("nan"))
        self.assertTrue(got)
        self.assertEqual({p["kept"] for p in got}, {"the deck's top"})

    def test_a_street_the_survey_puts_elsewhere_stays(self):
        # (the survey has the street under the deck 1.5 m under the raster round it: a dip the rim cannot give)
        a, cls, deck, _ = deck_end()
        got = ip.ramps(a, cls, deck, lambda j, i: 247.0 if j >= 43 else 238.5,
                       lambda j, i: 247.5 if deck[j, i] else float("nan"))
        self.assertTrue(got)
        self.assertEqual({p["kept"] for p in got}, {"not at the survey's level"})

    def test_no_deck_no_ramp(self):
        a, cls, deck, level = deck_end()
        self.assertEqual(ip.ramps(a, cls, np.zeros_like(deck), level, lambda j, i: float("nan")), [])

    def test_from_the_rim_follows_a_strip_that_falls(self):
        # (Slánská's sidewalk 8671 along the footing: 341.5 m at its west end, 338.4 in the east, no plane)
        a = np.full((5, 20), np.nan)
        a[2, :3], a[2, 17:] = 341.5, 338.4
        part = np.zeros(a.shape, bool)
        part[2, 3:17] = True
        rim = np.isfinite(a)
        z = ip.from_rim(a, part, rim)
        self.assertTrue((np.diff(z) < 0).all())
        self.assertLess(abs(z[0] - 341.3), 0.1)
        self.assertLess(abs(z[-1] - 338.6), 0.1)
        self.assertTrue(np.isnan(ip.from_rim(a, part, np.zeros(a.shape, bool))).all())  # (no rim: no heights)


def over_a_brook(n=50, street=206.0, deck_z=206.0):
    """A road (columns 10-20) that runs south onto a deck (rows 25-35) over a brook: the raster has no deck, it falls
    from the street to the brook's 202 m over the last 4 m before it (Pod Jezerkou, #733). Returns the raster, the
    class codes, the deck codes, the outline's level at cells and the deck's."""
    jj, ii = np.mgrid[0:n, 0:n]
    a = np.full((n, n), street, np.float64)
    a[21:25] = street - 4.0 * (jj[21:25] - 20) / 5.0
    a[25:36] = street - 4.0
    deck = np.zeros((n, n), np.int32)
    deck[25:36, 10:21] = 1
    cls = np.full((n, n), ip.NO, np.uint8)
    cls[:, 10:21] = ROAD
    return a, cls, deck, lambda j, i: np.full(len(j), street), lambda j, i: np.where(deck[j, i] > 0, deck_z, np.nan)


class Falls(unittest.TestCase):
    def test_the_street_runs_level_up_to_the_deck(self):
        a, cls, deck, level, top = over_a_brook()
        (p,) = ip.falls(a, cls, deck, level, top)
        self.assertIsNone(p["kept"])
        self.assertEqual((p["class"], p["deep"], p["join"]), ("road", 3.2, 0.0))
        rr, cc, z = p["cells"]
        self.assertEqual(set(rr.tolist()), {21, 22, 23, 24})  # (the street's cells: none of the brook's under the deck)
        self.assertTrue(((cc >= 10) & (cc <= 20)).all())
        self.assertLess(np.abs(z - 206.0).max(), 0.01)

    def test_a_deck_a_little_higher_is_met_by_a_slope(self):
        a, cls, deck, level, top = over_a_brook(deck_z=206.5)
        (p,) = ip.falls(a, cls, deck, level, top)
        rr, cc, z = p["cells"]
        mid = [float(z[(rr == r) & (cc == 15)][0]) for r in (21, 22, 23, 24)]
        self.assertEqual(mid, sorted(mid))
        self.assertGreater(mid[-1], 206.3)

    def test_a_street_passing_under_the_deck_stays(self):
        # (its own outline is down there with the raster: no fall; and one the survey draws level with a deck a storey up)
        a, cls, deck, _, top = over_a_brook()
        self.assertEqual(ip.falls(a, cls, deck, lambda j, i: a[j, i], top), [])
        self.assertEqual(ip.falls(a, cls, deck, lambda j, i: np.full(len(j), 206.0), lambda j, i: np.full(len(j), 211.0)), [])

    def test_a_low_street_beside_the_ramp_is_not_its_fall(self):
        # (by Florenc a street 4 m down runs along the ramp onto the deck, a wall between them)
        a, cls, deck, level, top = over_a_brook()
        cls[:25, 5:10] = PAVED
        a[:25, 5:10] = 202.0
        (p,) = ip.falls(a, cls, deck, lambda j, i: np.where(i < 10, 202.5, 206.0), top)
        self.assertIsNone(p["kept"])
        self.assertTrue((p["cells"][1] >= 10).all())
        self.assertLess(np.abs(p["cells"][2] - 206.0).max(), 0.01)

    def test_the_surface_model_tells_a_street_from_a_sunken_ramp(self):
        a, cls, deck, level, top = over_a_brook()
        (p,) = ip.falls(a, cls, deck, level, top, seen=lambda j, i: np.where(i % 5, 206.1, 208.0))  # (a few cars)
        self.assertIsNone(p["kept"])
        self.assertAlmostEqual(p["seen"], 0.1, places=1)
        (p,) = ip.falls(a, cls, deck, level, top, seen=lambda j, i: a[j, i] + 0.1)
        self.assertEqual((p["kept"], p["cells"]), ("seen down there", None))
        (p,) = ip.falls(a, cls, deck, level, top, seen=lambda j, i: np.full(len(j), np.nan))  # (none there: not asked)
        self.assertIsNone(p["kept"])

    def test_a_street_lower_than_its_outline_all_along_stays(self):
        a, cls, deck, level, top = over_a_brook()
        a[:25] = 205.0
        (p,) = ip.falls(a, cls, deck, level, top)
        self.assertEqual(p["kept"], "runs on")

    def test_a_street_a_little_lower_all_along_does_not_hide_a_fall(self):
        a, cls, deck, level, top = over_a_brook()
        a[:21] -= 0.3
        (p,) = ip.falls(a, cls, deck, level, top)
        self.assertIsNone(p["kept"])
        self.assertLess(p["reach"], 5.0)

    def test_a_cell_an_edge_only_crosses_is_read_by_its_centre(self):
        low = [[0, 0, 0], [4.6, 0, 0], [4.6, 9, 0], [0, 9, 0]]
        ramp = [[4.6, 0, 0], [9, 0, 0], [9, 9, 0], [4.6, 9, 0]]
        polys = [(3, ramp, []), (7, low, [])]
        ids = np.array(ip.paint((10, 10), (0.0, 9.0), polys, ids=True))
        ids[:, 5] = 7  # (the low street painted a cell into the ramp)
        got = ip.by_centre(ids, (0.0, 9.0), polys, np.ones((10, 10), bool))
        self.assertEqual(got[4].tolist(), [7, 7, 7, 7, 7, 3, 3, 3, 3, 3])
        none = ip.by_centre(ids, (0.0, 9.0), [(7, low, [])], np.ones((10, 10), bool))
        self.assertEqual(none[4].tolist(), [7, 7, 7, 7, 7, 0, 0, 0, 0, 0])
        self.assertEqual(ip.by_centre(ids, (0.0, 9.0), polys, np.zeros((10, 10), bool)).tolist(), ids.tolist())

    def test_the_outlines_level_runs_between_its_edges(self):
        V = ip.outline_points([[0, 0, 206.0], [40, 0, 206.0], [40, 10, 207.0], [0, 10, 207.0]])
        self.assertGreater(len(V), 40)
        z = ip.outline_level(V, [20, 20, 20, 100], [0.5, 5, 9.5, 5])
        self.assertLess(z[0], 206.1)
        self.assertAlmostEqual(z[1], 206.5, places=2)
        self.assertGreater(z[2], 206.9)
        self.assertTrue(np.isnan(z[3]))


class Shown(unittest.TestCase):
    def test_a_hole_is_judged_against_the_ground_round_it(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
        import street_pits as sp
        # (Táboritská before the fill: the road round it at 241.1 m, the pit's floor at 237.4)
        self.assertAlmostEqual(sp.hole(237.4, [241.1] * 30, 241.1), 3.7)
        # (line 9 (-3326.3, -1457.4), a wall's foot: the sidewalk at 222.08 m under a rim's plane of 222.92, the wall's
        # top on one side, the same sidewalk at 221.9 on the other: no hole)
        self.assertLess(sp.hole(222.08, [223.3] * 12 + [221.9] * 8 + [222.4] * 6, 222.92), 0.2)
        # (line 9 (-7378.3, -1291.4), a ramp's foot: the ramp beside it 0.5 m over it, its rim's plane at its own height)
        self.assertLess(sp.hole(321.12, [321.64] * 20 + [323.9] * 20, 320.93), 0.0)
        # (no ground round it in the line's file: under its rim)
        self.assertAlmostEqual(sp.hole(222.08, [], 222.92), 0.84)
        self.assertAlmostEqual(sp.hole(222.08, [float("nan")] * 3, 222.92), 0.84)


class Fills(unittest.TestCase):
    def test_the_file_fills_the_tiles_a_reader_decodes(self):
        from ipr_dtm import IprDtm
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "fills.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"filled": [{"cells": [[3, 4, 241.5], [130, 5, 242.0]]}],
                           "ramps": [{"cells": [[131, 6, 240.25]]}], "falls": [{"cells": [[132, 7, 1.5]]}]}, fh)
            by = ip.load(f)(128, 128)
            self.assertEqual(sorted(by), [(0, 0), (1, 0)])
            r = IprDtm.__new__(IprDtm)
            r._fills = by
            a = r.fill(1, 0, np.zeros((128, 128), np.float32))
            self.assertEqual(float(a[5, 2]), 242.0)
            self.assertEqual(float(a[6, 3]), 240.25)  # (a ramp's cell, #996)
            self.assertEqual(float(a[7, 4]), 1.5)  # (a fall's, #733)
            self.assertEqual(float(a.sum()), 483.75)
            self.assertEqual(ip.load(os.path.join(d, "none.json"))(128, 128), {})

    def test_paint_holes_show_what_lay_under(self):
        cls = ip.paint((10, 10), (0.0, 9.0), [(ROAD, [[0, 0], [9, 0], [9, 9], [0, 9]], []),
                                              (SIDEWALK, [[2, 2], [7, 2], [7, 7], [2, 7]], [[[4, 4], [5, 4], [5, 5], [4, 5]]])])
        self.assertEqual(int(cls[9 - 3, 3]), SIDEWALK)
        self.assertEqual(int(cls[9 - 0, 0]), ROAD)
        self.assertEqual(int(cls[9 - 4, 4]), ROAD)  # (in the hole)


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    unittest.main()
