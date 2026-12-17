# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/edge_strings.py: the city's tracks as the streets' governing strings (#715 step 4, stage C), on small graphs.

    python -P -E tools/test_edge_strings.py
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_strings as ES  # noqa: E402
import geo  # noqa: E402


def graph(edges, passes=()):
    """A city graph of [[points]] with `passes` [(edge, end, edge, end)]; nodes are not read."""
    xy, length = [], []
    for ps in edges:
        flat = [int(round(ps[0][0] * 1000)), int(round(ps[0][1] * 1000))]
        for p, q in zip(ps, ps[1:]):
            flat += [int(round((q[0] - p[0]) * 1000)), int(round((q[1] - p[1]) * 1000))]
        xy.append(flat)
        length.append(int(1000 * sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:]))))
    return {"build": "test", "edges": {"a": list(range(0, 2 * len(edges), 2)), "b": list(range(1, 2 * len(edges), 2)),
                                       "xy": xy, "length": length},
            "passes": [v for p in passes for v in p]}


def heights(g, zs):
    """Per edge a level top of rail zs[e] m, as data/city.heights.json's mm every 2 m."""
    return [[int(z * 1000)] * (int(n / 1000 / 2) + 2) for n, z in zip(g["edges"]["length"], zs)]


class Order(unittest.TestCase):
    def test_edges_end_to_end_are_one_string_in_the_way_it_runs(self):
        # (the middle edge, the longest, drawn against the others: the string runs its way)
        g = graph([[(0, 0), (30, 0)], [(80, 0), (30, 0)], [(80, 0), (100, 0)]], [(0, 1, 1, 1), (1, 0, 2, 0)])
        S = ES.Strings(g, heights(g, [200, 200, 200]), 2.0)
        self.assertEqual(S.seqs, [[(2, -1), (1, 1), (0, -1)]])
        self.assertEqual(S.of, {0: 0, 1: 0, 2: 0})

    def test_a_string_goes_straight_on_at_a_switch_and_the_leg_is_its_own(self):
        g = graph([[(0, 0), (50, 0)], [(50, 0), (90, 0)], [(50, 0), (70, 3), (90, 6)]], [(0, 1, 1, 0), (0, 1, 2, 0)])
        S = ES.Strings(g, heights(g, [200, 200, 200]), 2.0)
        self.assertEqual(S.seqs, [[(0, 1), (1, 1)], [(2, 1)]])


class Centre(unittest.TestCase):
    def pair(self):
        # two tracks 3 m apart running east, the northern one 6 cm higher; the southern one longer: the first string
        g = graph([[(0, 0), (60, 0)], [(0, 3), (50, 3)]])
        return ES.Strings(g, heights(g, [200.0, 200.06]), 2.0, {"step": 2.0, "unit": 0.001, "v": [[170] * 32, None]})

    def test_a_pair_is_one_centre_between_the_tracks_tilted_as_their_rails_lie(self):
        S = self.pair()
        (s, c, t, zc, g, half), = S.centre(0)
        self.assertEqual(len(s), 61)
        # (beside the other track: the centre 1.5 m to its left, rising to the left; its level the mean of the two
        # tracks' surfaces, this one's 17 cm under its rails and the other's at them)
        k = 20
        self.assertTrue(np.allclose((*c[k], half[k], zc[k], g[k]), (20.0, 1.5, 1.5, (200.0 - 0.17 + 200.06) / 2, 0.02)))
        k = 58   # (past the other track's end: the track alone, at its own height)
        self.assertTrue(np.allclose((*c[k], half[k], zc[k]), (58.0, 0.0, 0.0, 200.0 - 0.17)))
        self.assertTrue(np.isnan(g[k]))

    def test_workers_share_complete_raw_samples_for_this_build(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            first, second = self.pair(), self.pair()
            first.sample_dir = second.sample_dir = folder
            expected = first.raw(0)
            with mock.patch.object(second, "height", side_effect=AssertionError("resampled")):
                actual = second.raw(0)
            self.assertEqual(len(expected), len(actual))
            for a, b in zip(expected, actual):
                np.testing.assert_array_equal(a, b)

    def test_the_other_tracks_reading_of_the_pair_is_left_out(self):
        S = self.pair()
        self.assertEqual(S.centre(1), [])   # (every sample of it lies beside the first)
        r = ES.summary(S)
        self.assertEqual((r["strings"], r["pairs km"], r["left out km"]), (2, 0.05, 0.05))

    def test_a_string_coming_back_beside_itself_keeps_the_pair_once(self):
        # out along y = 0, round a loop, back along y = 3: one string
        g = graph([[(0, 0), (60, 0)], [(60, 0), (61.5, 0.4), (62, 1.5), (61.5, 2.6), (60, 3)], [(60, 3), (0, 3)]],
                  [(0, 1, 1, 0), (1, 1, 2, 0)])
        S = ES.Strings(g, heights(g, [200, 200, 200]), 2.0)
        self.assertEqual(len(S.seqs), 1)
        runs = S.centre(0)
        two = sum(int((np.abs(r[5]) > 0).sum()) for r in runs)
        self.assertTrue(55 <= two <= 62, two)                     # (60 m of pair, read from both tracks: kept once)
        self.assertTrue(all(abs(y - 1.5) < 0.05 for r in runs for (x, y), h in zip(r[1], r[5]) if abs(h) > 0 and x < 55))

    def test_near_a_box_gives_the_strings_there_with_a_gap_between_runs(self):
        g = graph([[(0, 0), (60, 0)], [(0, 3), (50, 3)], [(0, 500), (60, 500)]])
        S = ES.Strings(g, heights(g, [200.0, 200.06, 210.0]), 2.0)
        s, c, t, zc, gr, half = S.near([(0, -10), (100, 10)])
        self.assertEqual(int(np.isfinite(zc).sum()), 61)            # (the pair's string; the far track is not read)
        self.assertEqual(sorted(S._raw), [0, 2])                     # (strings 0 and 2: the edges 0 and 1)
        s, c, t, zc, gr, half = S.near([(0, -10), (100, 600)])
        self.assertEqual(int(np.isfinite(zc).sum()), 122)
        self.assertEqual(int(np.isnan(zc).sum()), 2)                # (a sample of no height before each run)
        self.assertTrue(np.all(np.diff(s) > 0))


class Streets(unittest.TestCase):
    def test_the_street_surface_takes_the_citys_tracks_where_a_line_has_its_route(self):
        import shapely
        import street_profile as SP
        g = graph([[(0, 0), (60, 0)], [(0, 3), (50, 3)]])
        S = ES.Strings(g, heights(g, [200.0, 200.06]), 2.0)
        road = shapely.box(-5, -10, 40, 10)
        out = SP.track_streets({"line": SP.CITY, "strings": S}, road, [(-100, -100), (100, 100)])
        self.assertEqual(len(out), 1)
        c = out[0]
        self.assertEqual((c["highway"], len(c["s"])), ("tracks", 40))   # (inside the road: x 0-39)
        self.assertTrue(np.allclose((*c["p"][5], c["track_z"][5], c["tilt"][5], c["half"][5]), (5.0, 1.5, 200.03, 0.02, 1.5)))
        # (a track in a tunnel of its own, under the road and not in it, governs no street there, #1152)
        tube = shapely.box(-1, -3, 25, 6)
        out = SP.track_streets({"line": SP.CITY, "strings": S, "tubes": tube}, road, [(-100, -100), (100, 100)])
        self.assertEqual([len(c["s"]) for c in out], [15])                    # (x 25-39)
        self.assertEqual(SP.track_streets({"line": SP.CITY, "strings": S, "tubes": road.buffer(5)}, road, [(-100, -100), (100, 100)]), [])

    def test_a_square_reads_the_citys_survey_round_it_only(self):
        import json
        import tempfile
        import street_profile as SP
        g = graph([[(0, 0), (60, 0)], [(0, 3), (50, 3)]])

        def area(x, y):
            return {"c": "road", "l": 0, "r": [[x, y, 200.0], [x + 10, y, 200.0], [x + 10, y + 10, 200.0], [x, y + 10, 200.0]]}
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            for name, d in (("city.graph.json", g), ("city.heights.json", {"graph": "test", "step": 2.0, "z": heights(g, [200.0, 200.06])}),
                            ("city.styles.json", {"graph": "test", "styles": [[], []]}),
                            ("city.dtm.json", {"graph": "test", "areas": [area(0, 0), area(390, 0), area(420, 0), area(0, -2000)]})):
                with open(os.path.join(root, "data", name), "w", encoding="utf-8") as f:
                    json.dump(d, f)
            try:
                dtm, strings = SP.city_inputs([(0, 0), (300, 300)], root)
                # (within CITY_ROUND of the square: the areas at x 0 and x 390-400, not those at 420 and 2 km south)
                self.assertEqual([a["r"][0][:2] for a in dtm["areas"]], [[0, 0], [390, 0]])
                self.assertEqual((dtm["graph"], len(strings.seqs)), ("test", 2))
                self.assertEqual(len(SP.city_inputs(None, root)[0]["areas"]), 4)
                self.assertIs(SP.city_inputs([(0, 0), (300, 300)], root)[1], strings)   # (the files read once)
            finally:
                SP._CITY.clear()

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_confirmed_corridor_is_the_citys_whichever_line_named_it(self):
        import street_profile as SP
        from geo import Frame
        F = Frame()
        (x0,), (y0,) = (np.ravel(v) for v in F.xy([50.08], [14.45]))
        (x1,), (y1,) = (np.ravel(v) for v in F.xy([50.08], [14.452]))
        places = [{"line": 9, "from": [50.08, 14.45], "to": [50.08, 14.452]}]
        p = np.array([[(x0 + x1) / 2, (y0 + y1) / 2]])
        self.assertTrue(SP.confirmed_corridor(SP.CITY, p, places)[0])
        self.assertTrue(SP.confirmed_corridor(9, p, places)[0])
        self.assertFalse(SP.confirmed_corridor(37, p, places)[0])


if __name__ == "__main__":
    unittest.main()
