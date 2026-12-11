# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of the city's track graph file (tools/track_graph.py, #715): python -P -E tools/test_track_graph.py"""
import json
import os
import sys
import math
import tempfile
import unittest
from collections import defaultdict
from types import SimpleNamespace

from shapely.geometry import LineString

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import track_graph  # noqa: E402


def network(edges, passes, kinds=None):
    """A stand-in for di_network.Network: nodes by their points, edges {id: (a, b, coords)}, passes as given."""
    pts = {}
    for a, b, coords in edges.values():
        pts.setdefault(a, coords[0])
        pts.setdefault(b, coords[-1])
    nodes = {n: {"xy": xy, "kind": (kinds or {}).get(n, "fork")} for n, xy in pts.items()}
    nodes[99] = {"xy": (5.0, 5.0), "kind": "gone"}  # (a node no edge uses)
    eds = {e: {"a": a, "b": b, "line": LineString(c), "src": "di", "records": [{"id": 1000 + 10 * a + b}, {"id": 7}], "chain": 0}
           for e, (a, b, c) in edges.items()}
    pas = defaultdict(list)
    for p, q in passes:
        pas[p].append(q)
        pas[q].append(p)
    return SimpleNamespace(nodes=nodes, edges=eds, passes=dict(pas), facts={})


# A fork at node 1 (0, 0): edge 10 from the east end (node 3 at 100, 0) runs in, the through leg 11 goes on west to
# node 2 (-100, 0), the diverging leg 12 to node 4 (-80, -30). Edge 10 is drawn from 1 to 3 the other way round.
STRAIGHT = [(0.0, 0.0), (50.0, 0.0004), (100.0, 0.0)]  # (a point 0.4 mm off the line: simplified away)
NET = {
    10: (1, 3, STRAIGHT),
    11: (2, 1, [(-100.0, 0.0), (-50.0, 0.0), (0.0, 0.0)]),
    12: (1, 4, [(0.0, 0.0), (-40.0, -10.0), (-80.0, -30.0)]),
}
PASSES = [((10, 0), (11, 1)), ((10, 0), (12, 0))]


class Graph(unittest.TestCase):
    def setUp(self):
        self.net = network(NET, PASSES)
        self.g, self.olds = track_graph.graph(self.net)

    def test_nodes_in_order_of_their_points_and_unused_ones_left_out(self):
        self.assertEqual(self.g["nodes"]["xy"], [-100000, 0, -80000, -30000, 0, 0, 100000, 0])
        self.assertEqual(len(self.g["nodes"]["kind"]), 4)
        self.assertEqual(self.g["nodes"]["di"], self.g["nodes"]["xy"])   # (nothing drawn: the network's places)

    def test_a_node_is_written_where_it_is_drawn_and_ordered_by_the_networks_place(self):
        # (#1220: a switch slid 2.5 m back along its through track; its number and the others' stay, `di` keeps DI's place)
        at = {n: d["xy"] for n, d in self.net.nodes.items()}
        moved = next(n for n in at if at[n] == (0, 0) or at[n] == (0.0, 0.0))
        g, _ = track_graph.graph(self.net, pos={**at, moved: (-2.5, 0.0)})
        self.assertEqual(g["nodes"]["xy"], [-100000, 0, -80000, -30000, -2500, 0, 100000, 0])
        self.assertEqual(g["nodes"]["di"], self.g["nodes"]["xy"])
        self.assertEqual(g["edges"]["a"], self.g["edges"]["a"])
        self.assertEqual(g["passes"], self.g["passes"])

    def test_edges_run_from_the_lower_node_and_are_ordered(self):
        e = self.g["edges"]
        # nodes: 0 (-100, 0), 1 (-80, -30), 2 (0, 0), 3 (100, 0)
        self.assertEqual(list(zip(e["a"], e["b"])), [(0, 2), (1, 2), (2, 3)])
        self.assertEqual(self.olds, [11, 12, 10])
        # (edge 12 ran from the fork to (-80, -30): it is turned round, its points with it)
        self.assertEqual(track_graph.edge_points(self.g, 1)[0], (-80.0, -30.0))
        self.assertEqual(track_graph.edge_points(self.g, 1)[-1], (0.0, 0.0))
        self.assertEqual(e["records"][0], ["1021", "7"])  # (old edge 11, from node 2 to 1)
        self.assertEqual(e["length"][2], 100000)

    def test_simplified_to_the_millimetre(self):
        self.assertEqual(track_graph.edge_points(self.g, 2), [(0.0, 0.0), (100.0, 0.0)])  # (0.4 mm off: dropped)
        self.assertEqual(len(track_graph.edge_points(self.g, 1)), 3)
        self.assertLessEqual(track_graph.off(self.g, self.olds, self.net), track_graph.SIMPLIFY)

    def test_an_edge_left_out_takes_its_passes_and_its_lone_node(self):
        g, olds = track_graph.graph(self.net, leave={12})
        self.assertEqual(sorted(olds), [10, 11])
        self.assertEqual(len(g["nodes"]["kind"]), 3)                   # (node 4, the leg's end, is no one's now)
        p = g["passes"]
        self.assertEqual(len(p), 4)

    def test_the_funicular_is_the_edge_along_osms_funicular_and_no_tram_way(self):
        fun = [LineString([(0.5, -1.0), (-40.0, -11.0), (-80.0, -31.0)])]   # (along edge 12, a metre off)
        tram = [LineString([(100.0, 1.0), (-100.0, 1.0)])]           # (along 10 and 11)
        self.assertEqual(track_graph.funicular(self.net, {"funicular": fun, "tram": tram}), {12})
        self.assertEqual(track_graph.funicular(self.net, {"funicular": fun + tram, "tram": tram}), {12})
        self.assertEqual(track_graph.funicular(self.net, {"tram": tram}), set())

    def test_passes_follow_the_new_numbers_and_ends(self):
        # (old edge 10's start (the fork) is new edge 2's end 0; old 11's end 1 is new 0's end 1; old 12 was turned
        # round, so its start (the fork) is new 1's end 1)
        p = self.g["passes"]
        self.assertEqual([tuple(p[i:i + 4]) for i in range(0, len(p), 4)], [(0, 1, 2, 0), (1, 1, 2, 0)])

    def test_the_same_network_gives_the_same_file_whatever_its_own_numbers(self):
        renumbered = network({7: NET[12], 8: NET[10], 9: NET[11]}, [((8, 0), (9, 1)), ((8, 0), (7, 0))])
        g2, _ = track_graph.graph(renumbered)
        self.assertEqual(json.dumps(g2, sort_keys=True), json.dumps(self.g, sort_keys=True))
        self.assertEqual(track_graph.build_id(g2), track_graph.build_id(self.g))

    def test_written_and_read_back(self):
        from unittest import mock
        # (the sources' dates come from raw/, which CI has not: DI's from raw/dtm-di/provenance.json)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(track_graph.sources, "dated", lambda sid, root=None: "state"):
            path = os.path.join(d, "city.graph.json")
            g, _ = track_graph.write(self.net, path)
            with open(path, encoding="utf-8") as fh:
                back = json.load(fh)
        self.assertEqual(back["build"], track_graph.build_id(back))
        self.assertEqual(back["format"], track_graph.FORMAT)
        self.assertEqual(back["provenance"]["lists"]["edges"]["count"], [0, 3, 0, 0])
        self.assertEqual(track_graph.edge_points(back, 0), track_graph.edge_points(g, 0))


class PassKinks(unittest.TestCase):
    @staticmethod
    def _graph(branch):
        through = [(float(x), 0.0) for x in range(0, 11)]

        def flat(line):
            out, last = [], (0, 0)
            for i, (x, y) in enumerate(line):
                p = (round(x * track_graph.MM), round(y * track_graph.MM))
                out += [p[0], p[1]] if i == 0 else [p[0] - last[0], p[1] - last[1]]
                last = p
            return out
        return {"edges": {"a": [0, 1, 1], "b": [1, 2, 3], "xy": [flat(through), flat([(10.0 + x, 0.0) for x in range(0, 11)]), flat(branch)]},
                "passes": [0, 1, 1, 0, 0, 1, 2, 0]}

    def test_a_curve_starting_at_the_node_reads_no_kink_and_a_chord_reads_its_angle(self):
        arc = [(10 + 20 * math.sin(a), 20 * (1 - math.cos(a))) for a in [i * 0.025 for i in range(0, 30)]]
        kinks = sorted(k for k, *_ in track_graph.pass_kinks(self._graph(arc)))
        self.assertLess(kinks[-1], 0.2)
        chord = [(10 + d * math.cos(math.radians(8)), d * math.sin(math.radians(8))) for d in range(0, 11)]
        got = {i: k for k, _, _, i in track_graph.pass_kinks(self._graph(chord))}
        self.assertLess(got[0], 0.01)                 # (the through way)
        self.assertAlmostEqual(got[1], 8.0, delta=0.1)
        self.assertEqual({n for _, n, _, _ in track_graph.pass_kinks(self._graph(chord))}, {1})


if __name__ == "__main__":
    unittest.main()
