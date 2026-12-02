# SPDX-License-Identifier: AGPL-3.0-or-later
"""The structures under every edge (tools/edge_structures.py, #715): python -P -E tools/test_edge_structures.py"""
import os
import sys
import types
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import edge_structures as E  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_paths  # noqa: E402

# a track west to east in three edges: 0: 0-200, 1: 200-400, 2 drawn the other way: 600-400
EDGES = [[(0, 0), (200, 0)], [(200, 0), (400, 0)], [(600, 0), (400, 0)]]
PASSES = [(0, 1, 1, 0), (1, 1, 2, 1)]


def city(bridges=None, under=None, beds=(), ground=100.0, rail=106.0):
    T = track_paths.Tracks(graph(EDGES, PASSES), [1, 1, -1])
    c = types.SimpleNamespace(
        T=T, build="g1", step=2.0, bridges=bridges or [[], [], []], tunnels=[[], [], []], under=under or [[], [], []],
        z=[[round(rail * 1000)] * 101 for _ in EDGES], beds=list(beds),
        bed_tree=shapely.STRtree([shapely.Polygon([q[:2] for q in a["r"]]) for a in beds]) if beds else None,
        tris=[], tri_tree=None, surface=types.SimpleNamespace(at=lambda x, y: None),
        lidar_at=lambda x, y: ground, bare_at=lambda x, y: ground)
    c.height = lambda e, t: E.City.height(c, e, t)
    return c


class Structures(unittest.TestCase):
    def test_nothing_to_find_on_plain_track(self):
        c = city()
        self.assertIsNone(E.as_line(c, 1))
        self.assertEqual(E.edge_structures(c, 1), {"spans": [], "realDecks": [], "ramps": [], "underpasses": []})

    def test_a_bridge_over_two_edges_is_each_edges_part(self):
        # OSM's bridge from x 150 to x 260: the last 50 m of edge 0 and the first 60 m of edge 1
        c = city(bridges=[[[150.0, 200.0]], [[0.0, 60.0]], []])
        self.assertEqual(E.edge_structures(c, 0)["spans"], [[150.0, 200.0]])
        self.assertEqual(E.edge_structures(c, 1)["spans"], [[0.0, 60.0]])
        self.assertEqual(E.edge_structures(c, 2)["spans"], [])
        data, _, _, own, dr = E.as_line(c, 1)
        self.assertEqual((data["bridges"], own, dr, len(data["heights"]["path"])), ([[150.0, 260.0]], (200.0, 400.0), 1, 301))

    def test_an_edge_drawn_against_the_way_trams_run(self):
        # edge 2 runs from x 400 to 600 in the path and is drawn from 600: a bridge at x 450-500 is its 100-150 m
        c = city(bridges=[[], [], [[100.0, 150.0]]])
        self.assertEqual(E.edge_structures(c, 2)["spans"], [[100.0, 150.0]])

    def test_a_road_under_the_track_with_the_height_it_needs(self):
        # a car road 6 m under the rails at x 250, 4.2 m clear: the track needs 100 + 4.2 + the deck's 0.8 m
        c = city(under=[[], [[50.0, 4.2, "car", "Street", 77, "default", None]], []])
        u, = E.edge_structures(c, 1)["underpasses"]
        self.assertEqual((u["at"], u["mh"], u["zr"], u["need"], u["way"], (u["x"], u["y"])), (50.0, 4.2, 100.0, 105.0, 77, (250.0, 0.0)))
        self.assertEqual(E.edge_structures(c, 0)["underpasses"], [])   # (on the next edge: not this one's)
        low = city(under=[[], [[50.0, 4.2, "car", "Street", 77, "default", None]], []], ground=105.0)
        self.assertEqual(E.edge_structures(low, 1)["underpasses"], [])   # (a metre under the rails: it meets the track at grade)

    def test_a_lines_lists_against_the_edges(self):
        decks = [{"spans": [[150.0, 200.0]], "realDecks": [], "ramps": [], "underpasses": []},
                 {"spans": [[0.0, 60.0]], "realDecks": [], "ramps": [],
                  "underpasses": [{"at": 50.0, "mh": 4.2, "need": 105.0}]},
                 {"spans": [], "realDecks": [], "ramps": [], "underpasses": []}]
        line = {"route": {"path": [[0, 1, 100.0, 200.0, 0.0, 100.0], [1, 1, 0.0, 200.0, 100.0, 300.0]]},
                "spans": [[50.4, 160.0], [250.0, 260.0]], "realDecks": [],
                "underpasses": [{"s": 150.5, "mh": 4.2, "need": 105.02}, {"s": 280.0, "mh": 2.5, "need": 99.0}]}
        r = E.check(decks, line)
        # the two edges' parts are one span along the route, 0.4 m from the line's; the line's second has none
        self.assertEqual((r["spans"][0], round(r["spans"][1], 1), r["spans"][2], r["spans"][3]), (1, 0.4, [[250.0, 260.0]], []))
        self.assertEqual((r["underpasses"][:3], round(r["underpasses"][3], 2)), ((1, 1, 0), 0.02))


if __name__ == "__main__":
    unittest.main()
