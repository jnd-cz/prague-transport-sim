# SPDX-License-Identifier: AGPL-3.0-or-later
"""The painted lines read from the orthophoto (tools/lane_marks.py, #556): a line in a straightened stretch, what is no
line (a wide bar, a coloured car, hatching, shade), a line along an edge, a tile read by place, the file.
python -P -E tools/test_lane_marks.py. No data and no network needed."""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_marks as L  # noqa: E402


def stretch(lines=(), asphalt=90.0, colour=None):
    """A straightened stretch of asphalt 10 m along and ±8 m across with painted lines: [(offset, width, from section
    share, to share, colour)]."""
    o = np.arange(-8.0, 8.0 + 1e-9, L.DO)
    n = int(round(2 * L.ALONG / L.DA)) + 1
    S = np.full((n, len(o), 3), asphalt, dtype=np.float32)
    for off, w, a, b, col in lines:
        m = (o >= off - w / 2) & (o <= off + w / 2)
        S[int(a * n):int(b * n), m] = col
    return S, o


WHITE = (235, 235, 235)


class Ridges(unittest.TestCase):
    def test_a_solid_and_a_dashed_line(self):
        S, o = stretch([(-2.0, 0.25, 0, 1, WHITE), (1.5, 0.15, 0.1, 0.4, WHITE)])
        marks, dark, _ = L.ridges(S, o, np.ones(len(o), bool))
        self.assertEqual([round(m[0], 1) for m in marks], [-2.0, 1.5])
        self.assertAlmostEqual(marks[0][1], 1.0, places=2)
        self.assertAlmostEqual(marks[1][1], 0.3, places=1)
        self.assertEqual(dark, 0.0)

    def test_what_is_no_line(self):
        road = None
        for name, lines in (("a bar across wider than a line", [(0.0, 3.0, 0.2, 0.3, WHITE)]),
                            ("a red car", [(0.0, 0.2, 0, 1, (220, 40, 40))]),
                            ("yellow paint", [(0.0, 0.2, 0, 1, (230, 200, 40))]),
                            ("a line too short", [(0.0, 0.2, 0.0, 0.05, WHITE)])):
            S, o = stretch(lines)
            road = np.ones(len(o), bool)
            self.assertEqual(L.ridges(S, o, road)[0], [], name)
        # an arrow: a shaft as narrow as a line for 3 m, a head 0.9 m wide for 2 m, in the middle of its lane
        S, o = stretch([(0.0, 0.2, 0.2, 0.5, WHITE), (0.0, 0.9, 0.5, 0.7, WHITE), (3.0, 0.15, 0, 1, WHITE)])
        marks, _, symbols = L.ridges(S, o, np.ones(len(o), bool))
        self.assertEqual(([round(m[0], 1) for m in marks], [round(v, 1) for v in symbols]), ([3.0], [0.0]))
        # off the carriageway (a sidewalk's kerb stones, a roof's edge)
        S, o = stretch([(5.0, 0.2, 0, 1, WHITE)])
        self.assertEqual(L.ridges(S, o, o < 4.0)[0], [])
        self.assertEqual(L.ridges(S, o, o < -9.0), ([], 0.0, []))   # (no carriageway across: nothing, of each kind)

    def test_paint_in_shade_is_read_lifted_and_says_so(self):
        rng = np.random.default_rng(1)
        S, o = stretch([(0.0, 0.2, 0, 1, (44, 44, 47))], asphalt=30.0)
        S += rng.normal(0, 1.0, S.shape).astype(np.float32)   # (the shade's noise)
        marks, dark, _ = L.ridges(S, o, np.ones(len(o), bool))
        self.assertEqual([(round(m[0], 1), m[3]) for m in marks], [(0.0, True)])
        self.assertGreater(dark, 0.95)
        # noise alone is no line
        S, o = stretch([], asphalt=30.0)
        S += rng.normal(0, 1.5, S.shape).astype(np.float32)
        self.assertEqual(L.ridges(S, o, np.ones(len(o), bool))[0], [])

    def test_a_line_half_in_shade_is_read_in_its_lit_sections(self):
        # a dashed line painted over the first half of the stretch; the second half lies in shade
        S, o = stretch([(1.0, 0.2, 0.0, 0.5, WHITE)])
        S[S.shape[0] // 2:] = 30.0
        marks, dark, _ = L.ridges(S, o, np.ones(len(o), bool))
        self.assertEqual([(round(m[0], 1), m[3]) for m in marks], [(1.0, False)])
        self.assertGreater(marks[0][1], 0.9)   # (present in all of the lit sections)
        self.assertAlmostEqual(dark, 0.5, places=1)

    def test_hatching_is_no_line(self):
        marks = [(-3.0, 0.5, 0.2), (0.0, 0.3, 0.2), (0.7, 0.3, 0.2), (1.4, 0.3, 0.2), (4.0, 0.5, 0.2), (4.5, 0.5, 0.2)]
        kept, gone, spans = L.no_hatching(marks)
        self.assertEqual([m[0] for m in kept], [-3.0, 4.0, 4.5])   # (two lines 0.5 m apart are a double line)
        self.assertEqual((gone, spans), (3, [(0.0, 1.4)]))

    def test_an_arrow_s_marks_are_one_symbol(self):
        # a shaft and the two sides of its head; another arrow a lane aside
        self.assertEqual(L.symbols_at([1.9, 1.5, 2.3, 5.4]), [1.9, 5.4])
        self.assertEqual(L.symbols_at([]), [])


class Along(unittest.TestCase):
    def test_a_line_s_run_is_the_stations_in_a_row_it_was_seen_at(self):
        rows = [[(1.0, 0.5, 0.2)], [(1.2, 0.5, 0.2), (-3.0, 0.4, 0.2)], [(1.3, 0.5, 0.2)], None, [(1.3, 0.5, 0.2)]]
        got = L.chain(rows)
        self.assertEqual([[m[-1] for m in r] if r is not None else None for r in got], [[3], [3, 1], [3], None, [1]])

    def test_the_carriageway_s_offsets_and_a_deck_over_it(self):
        offs = np.arange(-2.0, 2.0 + 1e-9, 0.25)
        cells = (np.abs(offs) <= 1.0).astype(np.uint8)
        o = np.arange(-2.0, 2.0 + 1e-9, L.DO)
        road = L.road_mask(o, cells, offs, 0.25)
        self.assertTrue(road[np.abs(o) < 0.9].all() and not road[np.abs(o) > 1.2].any())
        under = L.road_mask(o, cells, offs, 0.25, [(0.0, 5.0)])
        self.assertFalse(under[o > -0.4].any())
        self.assertTrue(under[(o > -0.9) & (o < -0.6)].all())


class Tiles(unittest.TestCase):
    def test_a_tile_is_read_by_place_and_a_missing_one_is_none(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            P = L.Photo("leafoff", d, fetch=False)
            n = int(round(L.TILE / L.PX))
            img = np.zeros((n, n, 3), dtype=np.uint8)
            img[:, : n // 2] = 200          # the west half bright
            img[: n // 2, :, 2] = 100       # the north half blue
            os.makedirs(P.dir)
            Image.fromarray(img).save(P.path(3, -2), quality=95)
            X = np.asarray([[310.0, 390.0], [310.0, 390.0]])
            Y = np.asarray([[-110.0, -110.0], [-190.0, -190.0]])
            got = P.at(X, Y)
            self.assertTrue(got[0, 0, 0] > 180 and got[0, 1, 0] < 20)       # west bright, east dark
            self.assertTrue(got[0, 1, 2] > 80 and got[1, 1, 2] < 20)        # north blue
            self.assertIsNone(P.at(np.asarray([[450.0]]), np.asarray([[-110.0]])))

    def test_a_refusal_ends_the_asking_and_a_lost_connection_does_not(self):
        import io
        import urllib.error
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, mock.patch.object(L.time, "sleep"):
            P = L.Photo("leafoff", d, log=lambda *_: None)
            refused = urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO())
            with mock.patch.object(L.urllib.request, "urlopen", side_effect=refused) as asked:
                self.assertRaises(L.Refused, P.download, 1, 2)
                self.assertEqual(asked.call_count, 1)
            with mock.patch.object(L.urllib.request, "urlopen", side_effect=OSError("reset")) as asked:
                self.assertFalse(P.download(1, 2))
                self.assertEqual(asked.call_count, 4)

    def test_the_cached_tiles_go_to_the_snapshot_s_folder_with_when_they_were_taken(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            P = L.Photo("leafoff", os.path.join(d, "cache"), fetch=False)
            os.makedirs(P.dir)
            for name in ("1_2.jpg", "3_4.jpg"):
                with open(os.path.join(P.dir, name), "wb") as f:
                    f.write(b"\xff\xd8tile")
            n, size = L.to_raw(P, {(1, 2), (9, 9)}, os.path.join(d, "raw"))
            self.assertEqual((n, size), (1, 6))   # (the tile asked for that the cache holds; (9, 9) was never fetched)
            self.assertTrue(os.path.exists(os.path.join(d, "raw", "leafoff", "1_2.jpg")))
            with open(os.path.join(d, "raw", "provenance.json"), encoding="utf-8") as f:
                rec = json.load(f)
        fl = rec["flights"]["leafoff"]
        self.assertIn("7.–8. 4. 2026", fl["taken, in IPR's words"])
        self.assertEqual((fl["tiles"], fl["bytes"], len(fl["fetched"])), (1, 6, 2))
        self.assertIn("CC BY 4.0", rec["licence"])

    def test_the_file_holds_a_station_by_its_way_and_place(self):
        st = {"x": np.asarray([10.0]), "y": np.asarray([20.0]), "nx": np.asarray([1.0]), "ny": np.asarray([0.0])}
        pl = {"st": st, "where": {5: (0, 1)}, "E": {"way": {5: 77}}, "roads": "abc"}
        marks = {5: [{"lo": -4.0, "hi": 4.0, "dark": 0.1, "marks": [(1.5, 0.6, 0.2, True, 3)], "arrows": [-1.75],
                      "hatch": [(2.5, 3.9)]}]}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.json.gz")
            L.write(pl, marks, {"read": 1}, "leafoff", path)
            doc = L.load(path)
            self.assertFalse(os.path.exists(os.path.join(d, "provenance.json")))   # (only beside the city's file)
        self.assertEqual(doc["ways"], {"77": [[1000, 2000, 900, -400, 400, 10, [150, 60, 20, 3, 1], [-175], [250, 390]]]})
        self.assertEqual((doc["roads"], doc["flight"]), ("abc", "leafoff"))
        self.assertIsNone(L.load(os.path.join(d, "none.json.gz")))


if __name__ == "__main__":
    unittest.main()
