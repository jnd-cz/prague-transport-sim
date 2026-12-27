# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of OSM's structures along the city's track graph (tools/graph_structures.py, #715):
python -P -E tools/test_graph_structures.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_structures as G  # noqa: E402


def xy(lats, lons):  # (a test frame: a way's points are (lat, lon) = (y, x) in metres)
    return list(lons), list(lats)


def way(i, pts, **tags):
    return {"type": "way", "id": i, "tags": tags, "geometry": [{"lat": y, "lon": x} for x, y in pts]}


# two edges: 0 along y = 0 from x = 0 to 200 (a node at x = 100 splits it from edge 1, 100 to 200 drawn back)
GRAPH = {"build": "0badc0de", "edges": {"a": [0, 2], "b": [1, 1], "xy": [[0, 0, 100000, 0], [200000, 0, -100000, 0]]}}
TRAMS = [way(1, [(0, 0), (40, 0)]),
         way(2, [(40, 0), (97, 0)], bridge="yes", layer="1"),   # (a bridge ending 3 m before the node: the next edge's)
         way(3, [(97, 0), (130, 0)], bridge="yes", layer="1"),
         way(4, [(130, 0), (170, 0)], tunnel="yes", layer="-1"),
         way(5, [(170, 0), (200, 0)])]
ROADS = [way(10, [(20, -10), (20, 10)], highway="residential"),                    # (level crossing: not listed)
         way(11, [(60, -10), (60, 10)], highway="secondary"),                      # (under the bridge, no sign: 4.2 m)
         way(12, [(80, -10), (80, 10)], highway="footway", maxheight="3.1"),       # (posted)
         way(13, [(99, -10), (99, 10)], highway="service"),                        # (under the next edge's bridge)
         way(14, [(10, -10), (10, 10)], highway="tertiary", bridge="yes"),          # (passes over)
         way(15, [(185, -10), (185, 10)], highway="primary", maxheight="below_default"),
         way(16, [(0, 6), (60, 6)], highway="secondary", maxheight="4.3")]                # (beside the track, posted)


class Structures(unittest.TestCase):
    def setUp(self):
        self.out = G.build(GRAPH, TRAMS, ROADS, xy)

    def test_bridge_and_tunnel_runs_along_each_edge_from_its_first_node(self):
        self.assertEqual(self.out["bridges"][0], [[40.0, 100.0]])
        # (edge 1 runs from x = 200: the bridge from 130 to 100; at x = 130, where it meets the tunnel, the sample is one's,
        # and both runs end at the node there, 70 m along the edge: #715, the line's spans end at the nodes)
        self.assertEqual(self.out["bridges"][1], [[70.0, 100.0]])
        self.assertEqual(self.out["tunnels"][0], [])
        self.assertEqual(self.out["tunnels"][1], [[30.0, 70.0]])
        self.assertEqual(self.out["tunnel_kinds"], [[], ["tube"]])

    def test_a_cutting_is_no_tunnel_and_a_hall_is_said(self):
        # (#1152: Barrandov's cuttings, `layer=-1` with `cutting`, were tunnels; a depot's hall is a tunnel run of its own kind)
        self.assertFalse(G.in_tunnel({"layer": "-1", "cutting": "right"}))
        self.assertTrue(G.in_tunnel({"layer": "-1"}))
        self.assertEqual([G.tunnel_kind(t) for t in ({"tunnel": "yes"}, {"tunnel": "covered"}, {"tunnel": "building_passage"}, {"covered": "yes"}, {"layer": "-1"})],
                         ["tube", "hall", "hall", "hall", "tube"])
        trams = [way(1, [(0, 0), (40, 0)], layer="-1", cutting="right"), way(2, [(40, 0), (100, 0)], covered="yes"),
                 way(3, [(100, 0), (200, 0)])]
        out = G.build(GRAPH, trams, [], xy)
        self.assertEqual(out["tunnels"][0], [[40.0, 100.0]])
        self.assertEqual(out["tunnel_kinds"][0], ["hall"])

    def test_roads_under_each_edge(self):
        under0 = [(c[0], c[1], c[2], c[4], c[5]) for c in self.out["under"][0]]
        self.assertEqual(under0, [(60.0, 4.2, "car", 11, "assumed"), (80.0, 3.1, "walk", 12, "3.1"), (99.0, 4.2, "car", 13, "assumed")])
        self.assertEqual([(c[0], c[1], c[4], c[5]) for c in self.out["under"][1]], [(15.0, None, 15, "below_default")])

    def test_headroom_from_the_posted_ways_near_the_tracks(self):
        # (car roads and tram tracks posting a number: not the footway, not below_default)
        self.assertEqual(sorted(w["id"] for w in self.out["headroom"]), [16])

    def test_short_runs_left_out(self):
        short = G.build(GRAPH, [way(6, [(10, 0), (15, 0)], bridge="yes")], [], xy)
        self.assertEqual(short["bridges"][0], [])
        # (but not one reaching its edge's end, where the bridge may go on along the next edge: a line joins them and
        # drops a short one whole, #715)
        end = G.build(GRAPH, [way(6, [(96, 0), (100, 0)], bridge="yes")], [], xy)
        self.assertEqual(end["bridges"][0], [[96.0, 100.0]])

    def test_a_tubes_false_breaks_are_closed(self):
        # (#449: Barrandov's west tunnel, OSM's ways up to 5 m off the tracks underground: breaks of 2 and 103 m)
        from shapely.geometry import LineString
        lines, runs, kinds = [LineString([(0, 0), (300, 0)])], [[[20.0, 60.0], [62.0, 120.0], [200.0, 230.0]]], [["tube"] * 3]
        whole = lambda ways, ks=kinds: G.whole(lines, runs, ks, ways, xy)[0][0]  # noqa: E731
        tube = lambda wid, *pts, **t: way(wid, list(pts), **{"tunnel": "yes", "layer": "-1", **t})  # noqa: E731
        off = tube(1, (20, 4.9), (120, 4.9))
        open_ = way(2, [(120, 0), (200, 0)])
        self.assertEqual(whole([off, open_]), [[20.0, 120.0], [200.0, 230.0]])
        self.assertEqual(runs[0][0], [20.0, 60.0])    # (new lists)
        self.assertEqual(whole([tube(1, (20, 4.9), (230, 4.9))]), [[20.0, 230.0]])    # (an 80 m break the way passes too)
        # (a short open stretch stays, beside the other track's tunnel too: the track's own way there is open)
        own = [tube(3, (20, 0), (60, 0)), way(4, [(60, 0), (62, 0)]), tube(5, (62, 0), (120, 0))]
        self.assertEqual(whole([*own, off, open_]), runs[0])
        # (one that ends in the 80 m break closes only the first; no way there, one too far off and a tunnel across the
        # track say nothing)
        self.assertEqual(whole([tube(1, (20, 4.9), (160, 4.9))]), [[20.0, 120.0], [200.0, 230.0]])
        for ways in ([], [tube(1, (20, 9), (120, 9))], [tube(1, (61, -40), (61, 40))]):
            self.assertEqual(whole(ways), runs[0])
        # (a hall's is its building's, on either side of the rule)
        self.assertEqual(whole([off, open_], [["hall"] * 3]), runs[0])
        self.assertEqual(whole([tube(1, (20, 4.9), (120, 4.9), tunnel="covered")]), runs[0])


if __name__ == "__main__":
    unittest.main()
