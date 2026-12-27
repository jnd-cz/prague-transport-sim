# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_areas.py: a junction as an area with arms (#1188).

    python -P -E tools/test_junction_areas.py
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_lanes as cl  # noqa: E402
import junction_areas as ja  # noqa: E402


def graph(nodes, edges, oneway):
    """A roads file of edges (a, b) between nodes {n: (x, y)}, straight."""
    xy = [[int(nodes[a][0] * 1000), int(nodes[a][1] * 1000), int((nodes[b][0] - nodes[a][0]) * 1000), int((nodes[b][1] - nodes[a][1]) * 1000)]
          for a, b in edges]
    length = [int(math.hypot(nodes[b][0] - nodes[a][0], nodes[b][1] - nodes[a][1]) * 1000) for a, b in edges]
    return {"edges": {"a": [a for a, _ in edges], "b": [b for _, b in edges], "xy": xy, "length": length, "oneway": oneway},
            "approaches": [], "crossings": []}


def division(R, half=350):
    n = lambda e: max(1, round(R["edges"]["length"][e] / 10000))   # noqa: E731
    return {"edges": [{"e": e, "kerb": [[-half] * n(e), [half] * n(e)]} for e in range(len(R["edges"]["a"]))]}


class Areas(unittest.TestCase):
    def test_rounds_reuse_only_unchanged_arms_and_fit_links_afresh(self):
        from unittest import mock
        cache = {}

        def build(ns, minor):
            return [{"t": 3, "links": [{"t": 5 if 7 in minor else 4}]}], set()

        with mock.patch.object(ja, "arms_of", side_effect=build) as called:
            a, _ = ja.round_arms(cache, [1], {7, 8})
            a[0]["t"] = a[0]["links"][0]["t"] = 0
            self.assertEqual(ja.round_arms(cache, [1], {7}), build([1], {7}))
            self.assertEqual(called.call_count, 1)
            self.assertEqual(ja.round_arms(cache, [1], set()), build([1], set()))
            ja.round_arms(cache, [1, 2], set())
            self.assertEqual(called.call_count, 3)

    def dual(self):
        # a dual carriageway west to east (eastbound on y = 0, westbound on y = 20) crossed by a two-way street on
        # x = 0: edge 5 is the link across the median
        nodes = {0: (-60, 0), 1: (0, 0), 2: (60, 0), 3: (60, 20), 4: (0, 20), 5: (-60, 20), 6: (0, -60), 7: (0, 80)}
        edges = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 1), (1, 4), (4, 7)]
        R = graph(nodes, edges, [1, 1, 1, 1, 0, 0, 0])
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(7)}
        return R, P

    def test_two_carriageways_and_the_link_across_their_median_are_one_junction(self):
        R, P = self.dual()
        C = division(R)
        S, at = ja.seeds(R, set(P))
        self.assertEqual(sorted(S), [1, 4])
        self.assertTrue(ja.median_link(5, R, at, P))
        self.assertFalse(ja.median_link(4, R, at, P))
        inside, node_g, cut, out, n = ja.areas(C, R, P)
        self.assertEqual((inside, node_g[1] == node_g[4], n["junctions"], n["arms"], n["arms of several edges"]), ({5}, True, 1, 4, 2))
        # (no stop line, no crossing: where the kerbs clear the crossing street's, 3.5 m, and a kerb's corner on)
        self.assertEqual({k: v for k, v in cut.items()}, {(0, 1): 9.5, (3, 0): 9.5, (1, 0): 9.5, (2, 1): 9.5, (4, 1): 9.5, (6, 0): 9.5})

    def test_a_median_s_link_of_several_edges_and_a_stop_set_before_the_other_junction_s_crossing(self):
        # the dual carriageway's two crossings 30 m apart (beyond the two nodes' reach), the link of two edges
        nodes = {0: (-60, 0), 1: (0, 0), 2: (60, 0), 3: (60, 30), 4: (0, 30), 5: (-60, 30), 6: (0, -60), 7: (0, 90), 8: (0, 14)}
        edges = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 1), (1, 8), (4, 7), (8, 4)]
        R = graph(nodes, edges, [1, 1, 1, 1, 0, 0, 0, 0])
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(8)}
        S, at = ja.seeds(R, set(P))
        self.assertTrue(ja.median_link((5, 0), R, at, P, (), (7, 1), 30.0))
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((inside, n["junctions"]), ({5, 7}, 1))
        # two junctions 40 m apart on one street; a stop set 1 m after the first, before its exit's crossing, is the
        # first one's crossing's: the second junction's throat stays at its kerbs
        nodes = {0: (-60, 0), 1: (0, 0), 2: (40, 0), 3: (100, 0), 4: (0, -50), 5: (0, 50), 6: (40, -50), 7: (40, 50)}
        R = graph(nodes, [(0, 1), (1, 2), (2, 3), (4, 1), (1, 5), (6, 2), (2, 7)], [0] * 7)
        R["approaches"] = [{"edge": 1, "dir": 1, "src": "zebra", "stop": 1000}]
        R["crossings"] = [{"road": [1, 6000], "foot": 1, "xy": [6000, 0]}]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(7)}
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((n["junctions"], inside, cut[(1, 0)], cut[(1, 1)]), (2, set(), 8.5, 9.5))
        R["approaches"][0]["src"] = "osm"      # (OSM's own line there is the second one's: the two are one junction)
        self.assertEqual(ja.areas(division(R), R, P)[4]["junctions"], 1)

    def test_an_arm_s_throat_is_its_stop_line_for_both_carriageways_and_a_crossing_s_far_edge(self):
        R, P = self.dual()
        R["approaches"] = [{"edge": 0, "dir": 1, "src": "osm", "stop": 48000},      # the eastbound stop line, 12 m before
                           {"edge": 4, "dir": 1, "src": "edge", "stop": 47000}]     # a rule's 13 m: no evidence
        R["crossings"] = [{"road": [6, 6000], "foot": 1, "xy": [0, 26000]},         # a crossing 6 m north of the junction
                          {"road": [6, 50000], "foot": 2, "xy": [0, 70000]}]        # and one mid-block
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((cut[(0, 1)], cut[(3, 0)]), (12.0, 12.0))    # (the westbound lanes start at the same line)
        self.assertEqual((cut[(6, 0)], cut[(4, 1)]), (8.5, 9.5))   # (a crossing says; where nothing does, the corner)
        arm = next(a for r in out for a in r["arms"] if any(e == 0 for e, _, _ in a["links"]))
        np.testing.assert_allclose(sorted(p[0] for p in arm["throat"]), [-12, -12])
        self.assertLess(min(p[1] for p in arm["throat"]), -3.5)       # (from beyond the one kerb to beyond the other)
        self.assertGreater(max(p[1] for p in arm["throat"]), 23.5)

    def test_one_way_edges_parting_are_a_fork_not_a_junction(self):
        nodes = {0: (-50, 0), 1: (0, 0), 2: (50, 0), 3: (45, 25)}
        R = graph(nodes, [(0, 1), (1, 2), (1, 3)], [1, 1, 1])
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(3)}
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        # (the branch that leaves at 29 degrees begins where its line is 6.5 m from the other's: two half streets of
        # 3.5 m, less half a metre)
        self.assertEqual((n["forks"], inside, cut), (1, set(), {(0, 1): 0.0, (1, 0): 0.0, (2, 0): 14.0}))

    def slip(self):
        # a cross at node 0; its west arm is driven in only, its south arm out only, and a link road leads from a
        # fork 40 m before the junction (node 1) to one 40 m after it (node 2), round the corner
        nodes = {0: (0, 0), 1: (-40, 0), 2: (0, -40), 3: (-90, 0), 4: (0, -90), 5: (60, 0), 6: (0, 60)}
        R = graph(nodes, [(3, 1), (1, 0), (0, 2), (2, 4), (1, 2), (0, 5), (0, 6)], [1, 1, 1, 1, 1, 0, 0])
        R["edges"]["cls"], R["classes"] = [0, 0, 0, 0, 1, 0, 0], ["secondary", "secondary_link"]
        return R, {e: cl.points(R["edges"]["xy"][e]) for e in range(7)}

    def test_a_slip_road_is_its_junction_s_and_begins_clear_of_the_street_it_leaves(self):
        R, P = self.slip()
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        rec = next(r for r in out if not r["fork"])
        self.assertEqual((n["junctions"], n["forks"], n["slip roads"], n["forks that are a junction's"]), (3, 2, 1, 2))
        self.assertEqual(rec["slips"], [{"edges": [4], "from": 1, "to": 2, "closes": (1, 2)}])
        self.assertEqual({r["of"] for r in out if r["fork"]}, {rec["id"]})
        # (the street's own edges keep their lanes through the forks; the link's begin and end 10 m from them, where
        # its line at 45 degrees is 6.5 m from the street's)
        self.assertEqual([cut[k] for k in ((0, 1), (1, 0), (2, 1), (3, 0), (4, 0), (4, 1))], [0.0, 0.0, 0.0, 0.0, 10.0, 10.0])
        # its stop line 12 m from the fork: the lane begins a car's length before it
        R["approaches"] = [{"edge": 4, "dir": 1, "src": "osm", "stop": 12000}]
        self.assertEqual(ja.areas(division(R), R, P)[2][(4, 0)], 6.0)

    def test_a_road_that_passes_a_junction_by_or_is_no_link_road_closes_no_turn(self):
        R, P = self.slip()
        R["classes"] = ["secondary", "residential"]       # (a street round the corner: the junction's, no turn closed)
        rec = next(r for r in ja.areas(division(R), R, P)[3] if not r["fork"])
        self.assertEqual([(s["edges"], s["closes"]) for s in rec["slips"]], [([4], None)])
        # the same from a fork on the west arm to one on the east arm, a carriageway passing the junction by
        nodes = {0: (0, 0), 1: (-40, 0), 2: (40, 0), 3: (-90, 0), 4: (90, 0), 5: (0, -60), 6: (0, 60), 7: (0, 25)}
        R = graph(nodes, [(3, 1), (1, 0), (0, 2), (2, 4), (1, 7), (7, 2), (0, 5), (0, 6)], [1, 1, 1, 1, 1, 1, 0, 1])
        R["edges"]["cls"], R["classes"] = [0, 0, 0, 0, 1, 1, 0, 0], ["secondary", "secondary_link"]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(8)}
        self.assertEqual(ja.areas(division(R), R, P)[4]["slip roads"], 0)

    def test_a_stop_line_beyond_the_next_node_puts_the_edge_between_inside(self):
        # the cross street's south arm is two edges: 4 m to a node where two edges meet, then on; its stop line lies
        # 10 m from the junction, on the second
        nodes = {0: (-50, 0), 1: (0, 0), 2: (50, 0), 3: (0, -4), 4: (0, -60), 5: (0, 50)}
        R = graph(nodes, [(0, 1), (1, 2), (3, 1), (4, 3), (1, 5)], [0] * 5)
        R["approaches"] = [{"edge": 2, "dir": 1, "src": "zebra", "stop": 50000, "stopEdge": [3, 1]}]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(5)}
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((inside, cut[(3, 1)], node_g[3] == node_g[1]), ({2}, 6.0, True))

    def test_a_driveway_s_node_further_out_than_hold_stays_apart(self):
        # a street west to east crossed at node 1; 30 m west of it a driveway leaves north (node 3)
        nodes = {0: (-60, 0), 3: (-30, 0), 1: (0, 0), 2: (60, 0), 4: (0, -50), 5: (0, 50), 6: (-30, 30)}
        R = graph(nodes, [(0, 3), (3, 1), (1, 2), (4, 1), (1, 5), (3, 6)], [0] * 6)
        R["edges"]["cls"], R["classes"] = [0, 0, 0, 0, 0, 1], ["residential", "service"]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(6)}
        S, at = ja.seeds(R, set(P))
        self.assertEqual(ja.minor_seeds(R, S, P), {3})
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((n["junctions"], inside, cut[(1, 1)]), (2, set(), 9.5))        # (apart: 11 m of lane between)
        # the street's stop line 38 m before the junction, beyond the driveway: the driveway stays apart all the same
        # (the user, 2026-12-13, Ohrada's western arm), the street's lanes end HOLD m before it
        R["approaches"] = [{"edge": 1, "dir": 1, "src": "osm", "stop": 22000, "stopEdge": [0, 1]}]
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((n["junctions"], inside, cut[(1, 1)], node_g[3] == node_g[1]), (2, set(), 30.0 - ja.HOLD, False))
        self.assertEqual(n["driveways left out of a junction, its lanes held before them"], 1)

    def test_a_service_road_across_a_median_joins_its_two_driveway_nodes_into_one_junction(self):
        # a dual carriageway (eastbound on y = 0, westbound on y = 20) whose two halves a service road crosses on x = 0,
        # through a node over the tram reservation (y = 10), and leaves south: each half's node is a driveway's
        nodes = {0: (-60, 0), 1: (0, 0), 2: (60, 0), 3: (60, 20), 4: (0, 20), 5: (-60, 20), 6: (0, -60), 8: (0, 10)}
        edges = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 1), (1, 8), (8, 4)]
        R = graph(nodes, edges, [1, 1, 1, 1, 0, 0, 0])
        R["edges"]["cls"], R["classes"] = [0, 0, 0, 0, 1, 1, 1], ["tertiary", "service"]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(7)}
        S, at = ja.seeds(R, set(P))
        self.assertEqual(ja.minor_seeds(R, S, P), {1, 4})
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((node_g[1] == node_g[4], inside, n["junctions"]), (True, {5, 6}, 1))

    def test_a_driveway_another_carriageway_s_throat_passes_stays_apart(self):
        # the dual carriageway and its crossing street (`dual`), a driveway leaving the westbound carriageway north
        # 20 m west of the crossing (node 8); the eastbound stop line 30 m before it puts the arm's throat past the
        # driveway: the westbound lanes start 7 m before the driveway (HOLD) and the driveway is its own junction
        nodes = {0: (-60, 0), 1: (0, 0), 2: (60, 0), 3: (60, 20), 4: (0, 20), 5: (-60, 20), 6: (0, -60), 7: (0, 80),
                 8: (-20, 20), 9: (-20, 50)}
        edges = [(0, 1), (1, 2), (3, 4), (4, 8), (6, 1), (1, 4), (4, 7), (8, 5), (8, 9)]
        R = graph(nodes, edges, [1, 1, 1, 1, 0, 0, 0, 1, 0])
        R["edges"]["cls"], R["classes"] = [0] * 8 + [1], ["tertiary", "service"]
        R["approaches"] = [{"edge": 0, "dir": 1, "src": "osm", "stop": 30000}]
        P = {e: cl.points(R["edges"]["xy"][e]) for e in range(9)}
        inside, node_g, cut, out, n = ja.areas(division(R), R, P)
        self.assertEqual((cut[(0, 1)], cut[(3, 0)], node_g[8] == node_g[1], node_g[1] == node_g[4]), (30.0, 13.0, False, True))
        self.assertEqual(n["driveways left out of a junction, its lanes held before them"], 1)
        self.assertTrue(next(r for r in out if r["id"] == node_g[8])["driveway"])

    def test_the_area_is_the_road_between_the_throats(self):
        class Surface:   # a cross of two streets 8 m wide, as road cells
            def at(self, x, y):
                return ((np.abs(np.asarray(x)) <= 4) | (np.abs(np.asarray(y)) <= 4)).astype(np.uint8)
        t = lambda p, q: (np.array(p, float), np.array(q, float))   # noqa: E731
        rec = {"arms": [{"throat": t((-10, -7), (-10, 7))}, {"throat": t((10, -7), (10, 7))},
                        {"throat": t((-7, -10), (7, -10))}, {"throat": t((-7, 10), (7, 10))}], "at": [np.array([0.0, 0.0])]}
        mask, x0, y0, cell = ja.area(rec, Surface())
        m2 = mask.sum() * cell * cell
        self.assertTrue(8 * 20 + 8 * 12 - 20 < m2 < 8 * 20 + 8 * 12 + 20)   # (the cross inside the four throats: 256 m2)


if __name__ == "__main__":
    unittest.main()
