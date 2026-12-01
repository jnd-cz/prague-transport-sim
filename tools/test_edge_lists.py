# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line's lists at s read from the city graph's edges (tools/edge_lists.py, #715 step 2): python -I tools/test_edge_lists.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves tools/ out)
import edge_lists as E  # noqa: E402

# a route over two edges: edge 0 along its way for its 100 m (s 0-100), then edge 1 against its way from its 80 m to 0
# (s 100-180, the drawn path a hair longer there: 82 m)
PIECES = [[0, 1, 0.0, 100.0, 0.0, 100.0], [1, -1, 80.0, 0.0, 100.0, 182.0]]


class Lists(unittest.TestCase):
    def test_where_an_s_lies_on_the_graph(self):
        a = E.Along(PIECES)
        self.assertEqual(a.at(50.0), (0, 50.0, 1))
        e, t, d = a.at(141.0)
        self.assertEqual((e, d), (1, -1))
        self.assertAlmostEqual(t, 40.0)   # (halfway along the piece: the edge's 40 m)
        self.assertIsNone(a.at(200.0))

    def test_speeds_from_the_edges_runs(self):
        runs = {0: [[0.0, 60.0, 50], [60.0, 100.0, 40]], 1: [[0.0, 80.0, 30]]}
        self.assertEqual(E.speeds(PIECES, runs, 38, 5.0)[:13], [50] * 12 + [40])   # (the change at 60 m)
        self.assertEqual(E.speeds(PIECES, runs, 38, 5.0)[-1], 30)   # (s 185, past the last piece: its end)

    def test_curvature_every_metre(self):
        curv = {0: list(range(101)), 1: [7] * 81}
        got = E.curvature(PIECES, curv, 183)
        self.assertEqual(got[:3], [0, 1, 2])
        self.assertEqual(got[150], 7)

    def test_an_edges_stretch_as_the_route_runs_it(self):
        # (a bridge on edge 0 from 90 m to its end and on edge 1 from 70 m to 80 m: one stretch where they meet)
        by_edge = {0: [[90.0, 100.0]], 1: [[70.0, 80.0]]}
        self.assertEqual(E.intervals(PIECES, by_edge), [[90.0, 110.2]])
        self.assertEqual(E.intervals(PIECES, {0: [[10.0, 12.0]], 1: []}, min_len=3.0), [])
        # (a piece against its edge: the edge's stretches come in falling s, each its own; line 17's Modřany bridges)
        back = [[5, -1, 100.0, 0.0, 0.0, 100.0]]
        self.assertEqual(E.intervals(back, {5: [[10.0, 20.0], [40.0, 50.0], [70.0, 80.0]]}),
                         [[20.0, 30.0], [50.0, 60.0], [80.0, 90.0]])


if __name__ == "__main__":
    unittest.main()
