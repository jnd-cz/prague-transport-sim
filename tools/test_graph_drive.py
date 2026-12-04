# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/graph_drive.py: the track graph as trams drive it (#988), on small graphs.

    python -P -E tools/test_graph_drive.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import graph_drive as D  # noqa: E402


def graph(edges, passes):
    """edges [(a, b, [points])], passes [(edge, end, edge, end)]."""
    xy = []
    for _, _, ps in edges:
        flat = [int(round(ps[0][0] * 1000)), int(round(ps[0][1] * 1000))]
        for p, q in zip(ps, ps[1:]):
            flat += [int(round((q[0] - p[0]) * 1000)), int(round((q[1] - p[1]) * 1000))]
        xy.append(flat)
    return {"build": "t", "edges": {"a": [e[0] for e in edges], "b": [e[1] for e in edges], "xy": xy},
            "passes": [v for p in passes for v in p]}


# a loop: 0 runs east (node 0 -> 1), 1 north round (1 -> 2), 2 back west (2 -> 3), 3 south (3 -> 0); and a stub 4 off
# node 1 heading east-north-east (a siding a tram can enter only forward from edge 0, and leave only by reversing)
LOOP = [(0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (110, 50), (100, 100)]), (2, 3, [(100, 100), (0, 100)]),
        (3, 0, [(0, 100), (-10, 50), (0, 0)]), (1, 4, [(100, 0), (140, 5)])]
LOOP_PASSES = [(0, 1, 1, 0), (1, 1, 2, 0), (2, 1, 3, 0), (3, 1, 0, 0), (0, 1, 4, 0)]


class Drive(unittest.TestCase):
    def test_a_siding_entered_forward_is_out_of_the_network_unless_trams_reverse_there(self):
        G = D.Graph(graph(LOOP, LOOP_PASSES), [1, 1, 1, 1, 0])
        part, big = D.drive(G, set(), set())
        self.assertEqual({e for (e, _), p in part.items() if p == big}, {0, 1, 2, 3})
        # (backing out of the siding leads onto edge 0 against the way trams run: still out of the network)
        part, big = D.drive(G, {(4, 1)}, set())
        self.assertNotIn(4, {e for (e, _), p in part.items() if p == big})

    def test_a_single_track_runs_both_ways_only_where_trams_reverse_at_its_ends(self):
        # (a single track between two ends: Libuš, a bidirectional tram reversing at each)
        G = D.Graph(graph([(0, 1, [(0, 0), (100, 0)])], []), [0])
        part, big = D.drive(G, set(), set())
        self.assertEqual(len(set(part.values())), 2)        # (each way on its own: nothing drives round)
        part, big = D.drive(G, {(0, 0), (0, 1)}, set())     # (a single track's end where a route turns, both ends)
        self.assertEqual(len(set(part.values())), 1)
        part, big = D.drive(G, set(), {0})                  # (a depot's track: reversing anywhere on it)
        self.assertEqual(len(set(part.values())), 1)

    def test_the_way_trams_run_cuts_a_loop_run_against_it(self):
        G = D.Graph(graph(LOOP, LOOP_PASSES), [1, -1, 1, 1, 0])   # (edge 1 one way against the loop)
        part, big = D.drive(G, set(), set())
        self.assertEqual(len({p for p in part.values()}), len(part))   # (no state comes back to itself)

    def test_reversals_from_the_routes_and_the_depots(self):
        G = D.Graph(graph(LOOP, LOOP_PASSES), [1, 1, 1, 1, 0])
        routes = [{"edges": [[0, 1, 0.0, 100.0], [4, 1, 0.0, 40.0]], "turn": ["loop", "single"]}]
        stubs, anywhere = D.reversals(G, routes, {4})
        self.assertIn((4, 1), stubs)
        self.assertEqual(anywhere, {4, 0})                  # (the depot's track and the street track passing onto it)


class Depots(unittest.TestCase):
    # Motol in small: a street track 0 east into the depot (1), the depot's way out east (4) onto the street (5); two hall
    # tracks 2 and 3 leave the node between 1 and 4 westwards, dead ends: their switch is passed from the way out only, so
    # a tram coming in passes it going east and gets in by backing in from the way out
    G = graph([(0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (140, 0)]), (2, 3, [(140, 0), (110, 12)]),
               (2, 4, [(140, 0), (110, 20)]), (2, 5, [(140, 0), (180, 0)]), (5, 6, [(180, 0), (260, 0)])],
              [(0, 1, 1, 0), (1, 1, 4, 0), (4, 0, 2, 0), (4, 0, 3, 0), (4, 1, 5, 0)])
    YARD = {1, 2, 3, 4}

    def test_the_halls_are_reached_by_backing_in_on_depot_track(self):
        G = D.Graph(self.G, [1, 0, 0, 0, 0, 0])
        groups = D.depots(G, self.YARD)
        self.assertEqual(groups, [({1, 2, 3, 4}, {2, 3})])
        into = (lambda s: s[0] in {2, 3} and len(G.ends[G.node(*s)]) == 1)
        self.assertIsNone(D.way(G, [(0, 1)], into, set(), set()))
        dist, rev, path = D.way(G, [(0, 1)], into, set(), self.YARD)
        self.assertEqual((rev, path[:4]), (1, [(0, 1), (1, 1), (4, 1), (4, 0)]))   # (in, on out, back, into a hall)
        self.assertAlmostEqual(dist, G.len[1] + 2 * G.len[4] + D.REVERSE_M + G.len[path[-1][0]], places=3)

    def test_a_tram_backs_over_the_depots_one_way_track_into_its_halls(self):
        # (Vokovice in small: the way out (4) one-way; a tram that has left the fan's switch behind backs over it)
        G = D.Graph(self.G, [1, 0, 0, 0, 1, 0])
        into = (lambda s: s[0] in {2, 3} and len(G.ends[G.node(*s)]) == 1)
        self.assertIsNone(D.way(G, [(0, 1)], into, set(), self.YARD))
        dist, rev, path = D.way(G, [(0, 1)], into, set(), self.YARD, back=(self.YARD, self.YARD))
        self.assertEqual((rev, path[:4]), (1, [(0, 1), (1, 1), (4, 1), (4, 0)]))
        part, big = D.drive(G, set(), self.YARD, (self.YARD, self.YARD))
        self.assertIn(part[(2, 1)], {part[(4, 1)]})          # (the halls drive round with the way out)
        part, big = D.drive(G, set(), self.YARD)
        self.assertNotEqual(part[(2, 1)], part[(4, 1)])

    def test_backing_passes_onto_depot_track_alone_and_out_of_it(self):
        # (the loop's stub 4 as a depot's track off the one-way street track 0: a tram backs out of it over edge 0 and
        # goes on forward; backing on edge 0 it does not pass onto the street behind it, edge 3)
        G = D.Graph(graph(LOOP, LOOP_PASSES), [1, 1, 1, 1, 0])
        back = ({4, 0}, {4})
        self.assertEqual(D.moves(G, (0, 0), set(), {4, 0}, back), [((0, 1), True)])            # (backing on 0: only forward again)
        self.assertIn(((0, 0), False), D.moves(G, (4, 0), set(), {4, 0}, back))               # (out of the stub, backing onto 0)
        self.assertNotIn(((0, 0), False), D.moves(G, (4, 0), set(), {4, 0}))
        part, big = D.drive(G, set(), {4, 0}, back)
        self.assertEqual({e for (e, _), p in part.items() if p == big}, {0, 1, 2, 3, 4})
        part, big = D.drive(G, set(), {4, 0})
        self.assertNotIn(4, {e for (e, _), p in part.items() if p == big})

    def test_a_routes_pull_in_finds_a_hall(self):
        G = D.Graph(self.G, [1, 0, 0, 0, 0, 0])
        groups = D.depots(G, self.YARD)
        routes = [{"route": "9", "shape": "s", "edges": [[0, 1, 0.0, 100.0]], "turn": ["loop", "depot"]}]
        (r,) = D.depot_runs(G, routes, groups, set(), self.YARD)
        self.assertEqual((r[0], r[2], r[3], r[5]), ("9", "pull-in", 0, 1))
        (r,) = D.depot_runs(G, routes, groups, set(), set())
        self.assertIsNone(r[4])


class Answers(unittest.TestCase):
    """The maintainer's answers on #988 (2026-12-04): a dead end is reversed at, a tram backs over the street track in
    front of a spur or a dead end, and a crossover is driven both ways, taken by reversing next to it."""

    def test_a_dead_end_behind_a_one_way_street_track_joins_the_network(self):
        G = D.Graph(graph(LOOP, LOOP_PASSES), [1, 1, 1, 1, 0])
        self.assertEqual(D.dead_ends(G), {(4, 1)})
        self.assertEqual(D.front_of(G, {4}), {0})
        part, big = D.drive(G, D.dead_ends(G), set())
        self.assertNotIn(4, {e for (e, _), p in part.items() if p == big})   # (in forward, reversed: no way back onto 0)
        part, big = D.drive(G, D.dead_ends(G), set(), (D.front_of(G, {4}), {4}))
        self.assertEqual({e for (e, _), p in part.items() if p == big}, {0, 1, 2, 3, 4})

    def test_a_crossover_is_taken_by_reversing_on_the_track_next_to_it(self):
        # (Left's two tracks running apart, the link 4 between them passing only onto track running away from it)
        g = graph([(0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (200, 0)]), (3, 4, [(200, 10), (100, 10)]), (4, 5, [(100, 10), (0, 10)]),
                   (1, 4, [(100, 0), (100, 10)])],
                  [(0, 1, 1, 0), (2, 1, 3, 0), (4, 0, 1, 0), (4, 1, 3, 0)])
        G = D.Graph(g, [1, 1, 1, 1, -1])   # (the link tagged one-way, as Holyně's halves are)
        part, _ = D.drive(G, set(), set())
        self.assertNotIn(part.get((4, 1)), {part[(1, 1)]})
        G.dirs[4] = 0   # (a crossover both ways)
        part, _ = D.drive(G, set(), set(), (D.front_of(G, {4}), {4}))
        self.assertEqual(part[(4, 1)], part[(1, 1)])   # (on 1, reverse, back onto the link, forward onto 3, and back)
        self.assertEqual(part[(4, 0)], part[(3, 1)])
        self.assertEqual(D.crossovers([[("tram", "")], [("tram", "crossover")], [("disused", "crossover")]]), {1, 2})


class Switches(unittest.TestCase):
    def test_an_end_with_no_pass_and_a_straight_pair_with_none(self):
        # node 1: edge 0 ends there from the west, edge 1 goes on east (straight), edge 2 leaves north-east; passes only
        # 0 -> 2: the straight track through has none, and edge 1's end has no pass at all
        g = graph([(0, 1, [(0, 0), (50, 0)]), (1, 2, [(50, 0), (100, 0)]), (1, 3, [(50, 0), (90, 10)])], [(0, 1, 2, 0)])
        G = D.Graph(g, [0, 0, 0])
        found, turns = D.switches(G)
        kinds = sorted(k for k, *_ in found)
        self.assertEqual(kinds, ["no pass", "straight, no pass"])
        self.assertAlmostEqual(turns[0], 14.04, places=1)  # (atan(10 / 40))

    def test_a_sharp_pass(self):
        g = graph([(0, 1, [(0, 0), (50, 0)]), (1, 2, [(50, 0), (60, 40)])], [(0, 1, 1, 0)])
        found, turns = D.switches(D.Graph(g, [0, 0]))
        self.assertEqual([k for k, *_ in found], ["sharp"])
        self.assertGreater(turns[0], D.MAX_TURN)

    def test_an_osm_switch_needs_a_node_of_three_ends_near(self):
        g = graph([(0, 1, [(0, 0), (50, 0)]), (1, 2, [(50, 0), (100, 0)]), (1, 3, [(50, 0), (90, 10)])],
                  [(0, 1, 1, 0), (0, 1, 2, 0)])
        found, _ = D.switches(D.Graph(g, [0, 0, 0]), [(52.0, 0.0), (300.0, 0.0)])
        self.assertEqual([(k, xy) for k, _, xy, _ in found], [("OSM switch, no node", (300.0, 0.0))])


class Left(unittest.TestCase):
    def test_what_the_graph_shows_at_an_edge_left_outside(self):
        # two tracks side by side, 0-1 running east (edges 0, 1) and 2-3 running west (edges 2, 3), a link 4 between
        # their middle nodes whose both ends pass onto the track running away from it (a tram reverses to take it);
        # a piece 5 joined to nothing; a dead end 6 off the east track, left by a pass onto track running towards it
        g = graph([(0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (200, 0)]), (3, 4, [(200, 10), (100, 10)]), (4, 5, [(100, 10), (0, 10)]),
                   (1, 4, [(100, 0), (100, 10)]), (8, 9, [(500, 500), (520, 500)]), (6, 0, [(-40, -5), (0, 0)])],
                  [(0, 1, 1, 0), (2, 1, 3, 0), (4, 0, 1, 0), (4, 1, 3, 0), (6, 1, 0, 0)])
        G = D.Graph(g, [1, 1, 1, 1, 0, 0, 0])
        part, big = D.drive(G, set(), set())
        main = {e for (e, _), p in part.items() if p == big}
        self.assertEqual(D.left_kind(G, 4, {0, 1, 2, 3}, set()), "crossover")
        self.assertEqual(D.left_kind(G, 5, {0, 1, 2, 3}, set()), "isolated")
        # (two edges that pass onto each other alone are a piece joined to nothing)
        two = D.Graph(graph([(0, 1, [(0, 0), (10, 0)]), (1, 2, [(10, 0), (20, 0)]), (5, 6, [(0, 50), (90, 50)])], [(0, 1, 1, 0)]), [0, 0, 0])
        self.assertEqual([D.left_kind(two, e, {2}, {0, 1}, [0, 1]) for e in (0, 1)], ["isolated", "isolated"])
        self.assertEqual(D.left_kind(G, 6, {0, 1, 2, 3}, set()), "behind a one-way track")
        self.assertNotIn(4, main)


class Places(unittest.TestCase):
    def test_findings_near_each_other_are_one_place(self):
        gr = D.places([(0, 0, "a"), (20, 0, "b"), (45, 0, "c"), (500, 0, "d")])
        self.assertEqual([[x[2] for x in g] for g in gr], [["a", "b", "c"], ["d"]])


if __name__ == "__main__":
    unittest.main()
