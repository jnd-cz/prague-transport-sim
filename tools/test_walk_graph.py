# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/walk_graph.py: the footway graph's numbers on made-up network files.

    python -I tools/test_walk_graph.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk_graph as wg  # noqa: E402


def walk(pts, links, **kw):
    """A walk record: its points (m) as the file's flat mm, its links at each end ([walk, s cm])."""
    return {"p": [round(v * 1000) for q in pts for v in q], "links": links, **kw}


class Stats(unittest.TestCase):
    def test_a_ring_and_an_island(self):
        # a 400 m block's ring (four walks, four nodes), and apart from it a 100 m walk with its ends dead
        net = {"walks": [walk([[0, 0], [100, 0]], [[[3, 10000]], [[1, 0]]]),
                         walk([[100, 0], [100, 100]], [[[0, 10000]], [[2, 0]]]),
                         walk([[100, 100], [0, 100]], [[[1, 10000]], [[3, 0]]]),
                         walk([[0, 100], [0, 0]], [[[2, 10000]], [[0, 0]]]),
                         walk([[0, 300], [100, 300]], [[], []])]}
        st = wg.stats(net)
        self.assertEqual((st["pieces"], round(st["km"], 3), round(st["largest"], 3), st["small"]), (2, 0.5, 0.8, 1))
        self.assertEqual([(i, e) for i, e, _, _ in st["dead"]], [(4, 0), (4, 1)])
        self.assertEqual((st["middle"], st["rings"]), (0, []))  # (the ring is the largest piece)
        self.assertEqual(wg.faults(st), ["the largest piece holds 80% of the footway length (at least 90%)"])

    def test_a_join_into_a_middle_and_a_ring_apart(self):
        # a walk joining another's middle (version 4), and a small ring apart from the largest piece
        net = {"walks": [walk([[0, 0], [1000, 0]], [[], []]),
                         walk([[500, 0], [500, 50]], [[[0, 50000]], []]),
                         walk([[0, 500], [20, 500]], [[[2, 2000]], [[2, 0]]], x={"k": "zebra", "src": "osm"})]}
        st = wg.stats(net)
        self.assertEqual(st["middle"], 1)
        self.assertEqual(len(st["rings"]), 1)
        self.assertEqual(st["crossings"], {"zebra/osm": 1})
        self.assertIn("1 joins into a walk's middle", wg.faults(st))


if __name__ == "__main__":
    unittest.main()
