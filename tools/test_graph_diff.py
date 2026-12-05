# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/graph_diff.py: two track graphs compared by place, their edges' numbers aside (#934).

    python -P -E tools/test_graph_diff.py
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import graph_diff as G  # noqa: E402


def graph(edges):
    """A graph of `edges` [[(x, y), ...]] (metres) in track_graph's file shape."""
    xy = []
    for p in edges:
        flat = [round(p[0][0] * 1000), round(p[0][1] * 1000)]
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            flat += [round(x1 * 1000) - round(x0 * 1000), round(y1 * 1000) - round(y0 * 1000)]
        xy.append(flat)
    return {"edges": {"a": list(range(len(edges))), "b": list(range(len(edges))), "xy": xy}}


def arc(r, a0, a1, n=400, off=0.0):
    return [((r - off) * math.sin(a), r - (r - off) * math.cos(a)) for a in (a0 + (a1 - a0) * k / n for k in range(n + 1))]


class Compare(unittest.TestCase):
    def setUp(self):
        self.edges = [[(0, -500), (0, -100)], arc(40, 0.0, 1.0), [(1000, 0), (1500, 0)]]

    def test_the_same_graph_numbered_anew_has_no_place(self):
        r = G.compare(graph(self.edges), graph(self.edges[::-1]))
        self.assertEqual((r["edges"], r["same"], r["places"]), ([3, 3], 3, []))

    def test_an_edge_bent_is_one_place_with_its_shift_and_radii(self):
        bent = list(self.edges[1])
        a = 1.0 * (len(bent) - 31) / (len(bent) - 1)   # (a kink 0.3 m off the curve toward its centre, 3 m from its end)
        bent[-31] = (bent[-31][0] - 0.3 * math.sin(a), bent[-31][1] + 0.3 * math.cos(a))
        r = G.compare(graph(self.edges), graph([self.edges[0], bent, self.edges[2]]))
        self.assertEqual(len(r["places"]), 1)
        p = r["places"][0]
        self.assertEqual((p["before"], p["after"]), ([1], [1]))
        self.assertAlmostEqual(p["shift"], 0.3, delta=0.02)
        self.assertAlmostEqual(p["radius"][0], 40.0, delta=1.0)
        self.assertLess(p["radius"][1], 25.0)

    def test_an_edge_gone_and_one_new(self):
        r = G.compare(graph(self.edges), graph(self.edges[:2] + [[(1000, 50), (1500, 50)]]))
        self.assertEqual(len(r["places"]), 1)
        self.assertEqual((r["places"][0]["before"], r["places"][0]["after"]), ([2], [2]))
        self.assertAlmostEqual(r["places"][0]["shift"], 50.0, delta=0.01)

    def test_a_straight_track_has_no_radius(self):
        self.assertTrue(math.isinf(G.tightest(G.lines(graph(self.edges))[0])))
        self.assertAlmostEqual(G.tightest(G.lines(graph(self.edges))[1]), 40.0, delta=1.0)   # (the file's mm)


if __name__ == "__main__":
    unittest.main()
