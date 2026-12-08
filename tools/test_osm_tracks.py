# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's tram tracks where DI has none (tools/osm_tracks.py, #1037): python -P -E tools/test_osm_tracks.py.
No data needed: a small network of DI's and a few of OSM's ways."""
import os
import sys
import unittest
from collections import defaultdict

from shapely.geometry import LineString

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import di_network  # noqa: E402
import osm_tracks as ot  # noqa: E402


def network(edges):
    """A di_network.Network of straight edges [(points, src)], its nodes at their ends (shared where they coincide)."""
    net = di_network.Network.__new__(di_network.Network)
    net.nodes, net.edges, net.at, net.report = {}, {}, defaultdict(list), defaultdict(int)
    net._reach, net._zones = {}, {}
    at = {}
    for pts, src in edges:
        ends = []
        for p in (pts[0], pts[-1]):
            if p not in at:
                at[p] = net._node(p, "end")
            ends.append(at[p])
        net.add_edge(ends[0], ends[1], pts, src, [])
    net.index()
    return net


def way(i, nodes, xy, kind="yard"):
    return {"id": i, "kind": kind, "tags": {}, "nodes": nodes, "xy": xy, "line": LineString(xy)}


# DI: a street track along y = 0 from x = 0 to 200. OSM draws it 0.2 m to the side, with a switch at x = 100 (node 3)
# from which a yard track leaves to the north-east, forks at node 20 into two hall tracks.
STREET = way(1, [1, 2, 3, 4, 5], [(0, 0.2), (50, 0.2), (100, 0.2), (150, 0.2), (200, 0.2)], "street")
LEAD = way(2, [3, 10, 20], [(100, 0.2), (130, 6.0), (160, 20.0)])
HALL_A = way(3, [20, 21], [(160, 20.0), (240, 24.0)])
HALL_B = way(4, [20, 22], [(160, 20.0), (240, 30.0)])


class Calibrate(unittest.TestCase):
    def test_a_sample_near_the_network_is_of_a_track_both_have_and_its_distance_is_osms_error(self):
        near = ot.Near([LineString([(0, 0), (200, 0)])])
        by, metres = ot.calibrate([STREET, HALL_A], near)
        self.assertEqual(len(by["yard"]), 0)                       # (the hall track: nowhere near the network)
        self.assertTrue(all(abs(d - 0.2) < 1e-6 for d in by["street"]))
        self.assertAlmostEqual(metres["street"], 200.0)

    def test_a_ways_runs_farther_than_the_gap_from_every_edge_are_osms_alone(self):
        near = ot.Near([LineString([(0, 0), (200, 0)])])
        runs = ot.only([STREET, LEAD, HALL_A], near)
        self.assertEqual([r["way"] for r in runs], [1, 2])         # (the street track is the network's)
        lead = runs[0]
        self.assertGreater(lead["s0"], 10)                         # (its first metres still lie beside the street track)
        self.assertAlmostEqual(lead["s1"], LEAD["line"].length)


class Extend(unittest.TestCase):
    def setUp(self):
        self.net = network([([(0.0, 0.0), (200.0, 0.0)], "di")])
        self.report = ot.extend(self.net, [STREET, LEAD, HALL_A, HALL_B], log=None)
        self.osm = {e: ed for e, ed in self.net.edges.items() if ed["src"] == "osm"}

    def test_the_yard_tracks_are_added_and_the_street_track_is_not(self):
        self.assertEqual(self.report["edges"], 3)
        self.assertEqual(len(self.osm), 3)
        self.assertAlmostEqual(self.report["m"], LEAD["line"].length + HALL_A["line"].length + HALL_B["line"].length, delta=0.5)
        self.assertEqual(sorted(len(ed["records"]) for ed in self.osm.values()), [1, 1, 1])
        self.assertEqual(self.report.get("groups apart from the network, left out", 0), 0)

    def test_the_branch_starts_exactly_on_dis_track_where_osms_switch_is(self):
        # the street edge is split at x = 100, and the lead's first point is the new node, on y = 0, not OSM's y = 0.2
        di = [ed for ed in self.net.edges.values() if ed["src"] == "di"]
        self.assertEqual(sorted(round(ed["line"].length) for ed in di), [100, 100])
        lead = next(ed for ed in self.osm.values() if abs(ed["line"].coords[0][0] - 100) < 1e-6 or abs(ed["line"].coords[-1][0] - 100) < 1e-6)
        start = lead["line"].coords[0] if abs(lead["line"].coords[0][0] - 100) < 1e-6 else lead["line"].coords[-1]
        self.assertAlmostEqual(start[1], 0.0, places=6)
        # past BLEND m the track is OSM's own again
        far = lead["line"].interpolate(lead["line"].length - 1.0 if start == lead["line"].coords[0] else 1.0)
        self.assertLess(LEAD["line"].distance(far), 0.02)
        self.assertEqual(self.report["branches off the network's track (an edge split)"], 1)
        self.assertAlmostEqual(self.report["the largest move onto the network (m)"], 0.2, places=3)

    def test_a_tram_passes_from_the_street_into_the_yard_and_on_into_each_hall(self):
        net = self.net
        branch = next(n for n, v in net.nodes.items() if v["kind"] == "branch")
        lead = next(e for e, ed in self.osm.items() if branch in (ed["a"], ed["b"]))
        lead_end = (lead, 0 if net.edges[lead]["a"] == branch else 1)
        west = next(x for x in net.at[branch] if net.edges[x[0]]["src"] == "di" and min(c[0] for c in net.edges[x[0]]["line"].coords) < 50)
        east = next(x for x in net.at[branch] if net.edges[x[0]]["src"] == "di" and x != west)
        self.assertIn(lead_end, net.passes[west])                  # (arriving from the west: on into the yard)
        self.assertIn(east, net.passes[west])                      # (and straight on)
        self.assertNotIn(lead_end, net.passes[east])               # (not back into it from the east: a turn of 170 degrees)
        fork = next(n for n, v in net.nodes.items() if v["kind"] == "fork")
        self.assertEqual(len(net.at[fork]), 3)
        arriving = next(x for x in net.at[fork] if x[0] == lead)
        self.assertEqual(len(net.passes[arriving]), 2)             # (both hall tracks)

    def test_a_track_di_has_the_first_part_of_goes_on_from_dis_dead_end(self):
        # DI has the first 40 m of a siding; OSM draws all 120 m of it, 0.3 m to the side
        net = network([([(0.0, 0.0), (200.0, 0.0)], "di"), ([(100.0, 0.0), (120.0, 10.0), (140.0, 10.0)], "di")])
        siding = way(9, [3, 30, 31], [(100, 0.2), (120, 10.3), (220, 10.3)], "siding")
        report = ot.extend(net, [STREET, siding], log=None)
        self.assertEqual(report["edges"], 1)
        self.assertEqual(report["ends going on from a dead end of the network"], 1)
        e = next(ed for ed in net.edges.values() if ed["src"] == "osm")
        xs = sorted(c[0] for c in e["line"].coords)
        self.assertAlmostEqual(xs[0], 140.0, places=3)             # (from DI's end on, not doubled beside DI's 40 m)
        self.assertAlmostEqual(e["line"].length, 80.0, delta=0.5)
        ys = [c[1] for c in e["line"].coords if c[0] < 141]
        self.assertAlmostEqual(ys[0] if e["line"].coords[0][0] < 141 else ys[-1], 10.0, places=6)

    def test_a_hall_track_that_starts_at_the_door_goes_on_from_dis_stub_into_the_hall(self):
        # DI's track into the hall ends 4 m inside the door; OSM's hall track starts at the door, 1 m to the side
        net = network([([(0.0, 0.0), (200.0, 0.0)], "di"), ([(100.0, 0.0), (130.0, 20.0), (130.0, 40.0)], "di")])
        hall = way(9, [40, 41], [(131.0, 36.0), (131.0, 160.0)])
        report = ot.extend(net, [STREET, hall], log=None)
        self.assertEqual((report["edges"], report["ends going on from a dead end of the network"]), (1, 1))
        self.assertEqual(report.get("branches off the network's track (an edge split)", 0), 0)   # (no 4 m stub left beside it)
        e = next(ed for ed in net.edges.values() if ed["src"] == "osm")
        self.assertEqual(sorted(round(c[1], 3) for c in (e["line"].coords[0], e["line"].coords[-1])), [40.0, 160.0])
        self.assertAlmostEqual(min(e["line"].coords[0], e["line"].coords[-1], key=lambda c: c[1])[0], 130.0, places=6)

    def test_a_group_osm_joins_to_nothing_is_left_out(self):
        net = network([([(0.0, 0.0), (200.0, 0.0)], "di")])
        report = ot.extend(net, [way(7, [70, 71], [(0, 500), (100, 500)])], log=None)
        self.assertEqual((report.get("edges", 0), report["groups apart from the network, left out"]), (0, 1))
        self.assertAlmostEqual(report["m apart from the network, left out"], 100.0, delta=0.1)
        self.assertEqual(len(net.nodes), 2)                         # (no node of it either)

    def test_street_track_osm_alone_has_is_listed_not_added(self):
        # OSM draws a second street track 4 m beside DI's: the two disagree, DI wins
        net = network([([(0.0, 0.0), (200.0, 0.0)], "di")])
        second = way(8, [1, 80, 81, 5], [(0, 0.2), (20, 4.0), (180, 4.0), (200, 0.2)], "street")
        report = ot.extend(net, [STREET, second], log=None)
        self.assertEqual(report.get("edges", 0), 0)
        self.assertEqual([q["way"] for q in net.osm_street], [8])
        self.assertAlmostEqual(net.osm_street[0]["far"], 4.0, places=1)

    def test_a_segment_left_out_that_leads_to_osms_own_node_off_the_network_is_taken_in(self):
        # the lead leaves DI's track at a flat angle: never GAP m from it for MIN_RUN m, and under COVERED of it on it
        net = network([([(0.0, 0.0), (200.0, 0.0)], "di")])
        flat = way(5, [3, 50], [(100, 0.2), (113, 3.4)])
        hall = way(6, [50, 51], [(113, 3.4), (200, 30.0)])
        report = ot.extend(net, [STREET, flat, hall], log=None)
        self.assertEqual(report["edges"], 2)
        self.assertGreater(report["connectors taken in: to a node of OSM's track off the network (m)"], 12)
        self.assertEqual(report["branches off the network's track (an edge split)"], 1)


class Blend(unittest.TestCase):
    def test_an_ends_move_is_taken_out_over_the_blend(self):
        xy = [(float(x), 0.0) for x in range(0, 41, 5)]
        out = ot.blended(xy, (0.0, 1.0), (0.0, 0.0), blend=20.0)
        self.assertEqual([round(p[1], 3) for p in out], [1.0, 0.75, 0.5, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0])
        both = ot.blended([(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)], (0.0, 1.0), (0.0, -1.0), blend=20.0)
        self.assertEqual([round(p[1], 3) for p in both], [1.0, 0.0, -1.0])     # (shorter than the blend: shared between its ends)


if __name__ == "__main__":
    unittest.main()
