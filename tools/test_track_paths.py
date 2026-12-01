# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track round an edge as a path the way trams run (tools/track_paths.py, #715): python -P -E tools/test_track_paths.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import track_graph  # noqa: E402
import track_paths as P  # noqa: E402


def graph(edges, passes):
    """A graph file's part the paths read: edges as point lists (metres), passes as (edge, end, edge, end)."""
    xy = []
    for pts in edges:
        flat, px, py = [], 0, 0
        for x, y in pts:
            mx, my = round(x * track_graph.MM), round(y * track_graph.MM)
            flat += [mx - px, my - py]
            px, py = mx, my
        xy.append(flat)
    return {"edges": {"a": [0] * len(edges), "xy": xy}, "passes": [v for p in passes for v in p]}


# a straight track west to east in three edges, 0: 0-100, 1: 100-150, 2: 150-300 (drawn east to west), and a branch
# leaving at 150 to the north-east (3)
EDGES = [[(0, 0), (100, 0)], [(100, 0), (150, 0)], [(300, 0), (150, 0)], [(150, 0), (200, 50)]]
PASSES = [(0, 1, 1, 0), (1, 1, 2, 1), (1, 1, 3, 0)]


class Paths(unittest.TestCase):
    def test_an_edge_continued_both_ways_by_the_straightest_pass(self):
        T = P.Tracks(graph(EDGES, PASSES), [1, 1, -1, 1])
        seq, known = T.chain(1)
        self.assertEqual((seq, known), ([(0, 1), (1, 1), (2, -1)], True))   # (straight on at the switch, not the branch)
        rt, _ = T.path(1)
        self.assertEqual((rt.length, rt.at(0.0)[:2], rt.at(300.0)[:2]), (300.0, (0.0, 0.0), (300.0, 0.0)))
        # the branch goes back onto the straight track
        self.assertEqual(T.chain(3)[0], [(0, 1), (1, 1), (3, 1)])

    def test_the_path_runs_the_way_trams_run(self):
        # edge 1 run against its drawing: the path is turned, the edge's own way first
        T = P.Tracks(graph(EDGES, PASSES), [0, -1, 0, 0])
        seq, known = T.chain(1)
        self.assertEqual((seq, known), ([(2, 1), (1, -1), (0, -1)], True))
        self.assertEqual(T.path(1)[0].at(0.0)[:2], (300.0, 0.0))
        # an edge with no way of its own takes its nearest neighbour's on the path: edge 0 from edge 1
        self.assertEqual(T.chain(0), ([(2, 1), (1, -1), (0, -1)], True))
        # no edge of the path has one: as drawn, and it says so
        self.assertEqual(P.Tracks(graph(EDGES, PASSES), [0, 0, 0, 0]).chain(1), ([(0, 1), (1, 1), (2, -1)], False))

    def test_the_path_ends_with_the_track_or_the_reach(self):
        long = [[(k * 100, 0), (k * 100 + 100, 0)] for k in range(8)]
        T = P.Tracks(graph(long, [(k, 1, k + 1, 0) for k in range(7)]), [1] * 8)
        # 150 m either way of edge 4 (400-500): edges are taken whole while any of the reach is left
        self.assertEqual([e for e, _ in T.chain(4)[0]], [2, 3, 4, 5, 6])
        self.assertEqual([e for e, _ in T.chain(0)[0]], [0, 1, 2])   # (the track's end)

    def test_the_edges_near_points(self):
        T = P.Tracks(graph(EDGES, PASSES), [1, 1, -1, 1])
        self.assertEqual(T.near([(50, 5)], 12), [0])
        self.assertEqual(T.near([(149, 3), (160, 4)], 12), [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
