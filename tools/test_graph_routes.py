# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of the timetable's routes over the city's track graph (tools/graph_routes.py, #715):
python -P -E tools/test_graph_routes.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_routes as R  # noqa: E402

# edges 0 (100 m), 1 (50 m), 2 (80 m); passes: 0's end 1 into 1's end 0 (straight on), 1's end 1 into 2's end 1
G = {"passes": [0, 1, 1, 0, 1, 1, 2, 1]}
LENGTHS = [100.0, 50.0, 80.0]


class Breaks(unittest.TestCase):
    def setUp(self):
        self.passes = R.passes_of(G)

    def test_passes_hold_both_ways(self):
        self.assertEqual(self.passes[(0, 1)], {(1, 0)})
        self.assertEqual(self.passes[(1, 0)], {(0, 1)})
        self.assertEqual(self.passes[(2, 1)], {(1, 1)})

    def test_a_route_through_the_passes_continues(self):
        # (along 0 to its end, along 1 from its start to its end, back along 2 from its end)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 20.0, 100.0], [1, 1, 0.0, 50.0], [2, -1, 80.0, 0.0]]), [])

    def test_on_the_same_edge_it_continues(self):
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 40.0], [0, 1, 40.3, 100.0]]), [])

    def test_leaving_an_edge_partway_or_by_no_pass_breaks(self):
        # (off edge 0 at 60 m onto edge 2 halfway: a hop across the street, not a switch)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 60.0], [2, 1, 40.0, 80.0]]), [(0, 0, 2)])
        # (from 0's end straight into 2's start: the nodes may meet, but no pass joins them)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 100.0], [2, 1, 0.0, 80.0]]), [(0, 0, 2)])

    def test_within_5_cm_of_an_end_is_at_the_node(self):
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 99.97], [1, 1, 0.03, 50.0]]), [])


class OnNetwork(unittest.TestCase):
    """A route over the graph read back as pieces over DI's network (#715 step 2: a line's build takes its route so)."""

    def test_shape_matching_preserves_timetable_order_and_direction(self):
        from unittest import mock
        with mock.patch.object(R, "network_on_graph", return_value=("net", {"x": (0, True)})), \
                mock.patch.object(R, "one_way_match", return_value="match") as direction, \
                mock.patch.object(R, "route_of", side_effect=lambda net, ids, xy, matcher: xy):
            got = list(R.match_shapes({}, [1], ["later", "earlier"], 1))
            self.assertEqual([result for result, _ in got], ["later", "earlier"])
            direction.assert_called_once_with({"x": -1})

    def graph(self):
        from shapely.geometry import LineString
        from types import SimpleNamespace
        # two network edges: 7 runs west from (100, 0) to (0, 0) (the graph turns it round: its nodes by place), 8 from
        # (100, 0) north; DI's lines 2 % longer than the graph's drawn ones
        nodes = {"p": {"xy": (100.0, 0.0)}, "q": {"xy": (0.0, 0.0)}, "r": {"xy": (100.0, 50.0)}}
        net = SimpleNamespace(nodes=nodes, edges={
            7: {"a": "p", "b": "q", "line": LineString([(100, 0), (50, 0.5), (0, 0)])},
            8: {"a": "p", "b": "r", "line": LineString([(100, 0), (100, 51)])}})
        # the graph: nodes q 0, p 1, r 2; edge 0 = q-p (network 7 turned round), edge 1 = p-r (network 8)
        g = {"nodes": {"xy": [0, 0, 100000, 0, 100000, 50000]},
             "edges": {"a": [0, 1], "b": [1, 2], "xy": [[0, 0, 100000, 0], [100000, 0, 0, 50000]]}, "passes": [0, 1, 1, 0]}
        return net, g

    def test_the_graph_numbers_the_network_edges_by_their_nodes(self):
        net, g = self.graph()
        self.assertEqual(R.edge_map(net, g), {7: (0, True), 8: (1, False)})

    def test_a_node_drawn_off_the_networks_place_is_found_by_that_place(self):
        # (#1220: `xy` is the node as drawn, a switch slid along its through track; `di` the network's place)
        net, g = self.graph()
        g["nodes"]["di"] = list(g["nodes"]["xy"])
        g["nodes"]["xy"][2] = 97500
        self.assertEqual(R.edge_map(net, g), {7: (0, True), 8: (1, False)})

    def test_a_node_a_millimetre_off_is_the_graphs_and_two_are_not(self):
        # (#1618: the network's crossing point came out 1 mm off the published graph's)
        net, g = self.graph()
        g["nodes"]["xy"][2:4] = [99999, 1]
        self.assertEqual(R.edge_map(net, g), {7: (0, True), 8: (1, False)})
        # (a node at the graph's own place keeps it, another 1 mm beside it is none of the graph's)
        net.nodes.update({"s": {"xy": (0.001, 0.0)}, "t": {"xy": (-500.0, 300.0)}})
        net.edges[9] = {"a": "s", "b": "t", "line": None}
        self.assertEqual(R.edge_map(net, g), {7: (0, True), 8: (1, False)})
        g["nodes"]["xy"][2:4] = [99998, 0]
        with self.assertRaises(KeyError):
            R.edge_map(net, g)

    def test_an_edge_the_graph_left_out_has_no_graph_edge(self):
        # (a funicular's edge 9 on nodes of its own west of the rest, #988: the graph numbers its nodes without them)
        from shapely.geometry import LineString
        net, g = self.graph()
        net.nodes.update({"s": {"xy": (-500.0, 0.0)}, "t": {"xy": (-500.0, 300.0)}})
        net.edges[9] = {"a": "s", "b": "t", "line": LineString([(-500, 0), (-500, 300)])}
        self.assertEqual(R.edge_map(net, g), {7: (0, True), 8: (1, False)})
        del net.edges[8]   # (a graph of another network: one of its edges is none of the network's)
        with self.assertRaises(KeyError):
            R.edge_map(net, g)

    def test_pieces_turned_and_scaled_to_the_network_lines(self):
        net, g = self.graph()
        # east along graph edge 0 from 20 to 100 m, then north along edge 1 to 25 m
        got = R.on_network([[0, 1, 20.0, 100.0], [1, 1, 0.0, 25.0]], net, g, R.edge_map(net, g))
        L7 = net.edges[7]["line"].length
        f7 = L7 / 100.0
        self.assertEqual([p[:2] for p in got], [(7, -1), (8, 1)])
        self.assertAlmostEqual(got[0][2], L7 - 20.0 * f7, places=6)
        self.assertAlmostEqual(got[0][3], 0.0, places=6)
        self.assertAlmostEqual(got[1][3], 25.0 * 51 / 50, places=6)
        # (a route's end rounded past its edge's end stays on the line: at -0.003 m shapely reads from the far end)
        got = R.on_network([[0, 1, 0.0, 100.004]], net, g, R.edge_map(net, g))
        self.assertEqual(got[0][3], 0.0)

    def test_a_run_joins_its_routes_by_the_way_between(self):
        net, g = self.graph()
        # the first route ends 90 m along edge 0, the next starts 10 m along edge 1: the way between is edge 0's last 10 m
        got = R.joined([[[0, 1, 0.0, 90.0]], [[1, 1, 10.0, 50.0]]], g, [0, 0])
        self.assertEqual(got, [[0, 1, 0.0, 100.0], [1, 1, 0.0, 50.0]])
        # on the same edge onward: one piece
        self.assertEqual(R.joined([[[0, 1, 0.0, 40.0]], [[0, 1, 40.5, 90.0]]], g, [0, 0]), [[0, 1, 0.0, 90.0]])
        # against the way trams run on edge 1: no way
        self.assertIsNone(R.joined([[[0, 1, 0.0, 90.0]], [[1, 1, 10.0, 50.0]]], g, [0, -1]))

    def test_a_lines_pieces_back_on_the_graph_with_their_s(self):
        # (#715 step 2: the line's drawn path, its route positions where each piece ends; on_network's inverse) network
        # edge 7 west from its 20 m to its end, a piece off the network, then edge 8 north to its 25.5 m
        net, g = self.graph()
        L7 = net.edges[7]["line"].length
        got = R.to_graph_pieces([(7, 1, 20.0, L7), ("off", [(0, 0), (0, -3)]), (8, 1, 0.0, 25.5)], [80.0, 83.0, 108.5],
                                net, g, R.edge_map(net, g))
        self.assertEqual([p[:2] for p in got], [[0, -1], [1, 1]])   # (graph edge 0 is network 7 turned round)
        self.assertAlmostEqual(got[0][2], (L7 - 20.0) * 100.0 / L7, places=3)
        self.assertAlmostEqual(got[0][3], 0.0, places=3)
        self.assertEqual(got[0][4:], [0.0, 80.0])
        self.assertAlmostEqual(got[1][3], 25.5 * 50 / 51, places=3)   # (scaled to the graph's 50 m drawing)
        self.assertEqual(got[1][4:], [83.0, 108.5])   # (the piece off the network left out, its metres kept)


class PlainFrame:
    """A stand-in for geo.Frame without raw/'s grid (CI): lat, lon to x, y as lon, lat."""
    def xy(self, la, lo):
        return lo, la

    def ll(self, x, y):
        return y, x


class Ends(unittest.TestCase):
    """Whether a single-direction tram turns at a route's end (the maintainer, #937: a single track with no way to turn,
    as at Libuš, is for a bidirectional tram only)."""

    def test_a_loop_turns_and_a_single_track_does_not(self):
        # edge 0 runs out to the terminus T, on into a loop (edge 1) whose end leads into edge 2, the track home; from
        # 2's far end a single track (edge 3) runs to the terminus U and ends there
        lengths = [100.0, 150.0, 100.0, 50.0]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 1, 1, 2, 0, 2, 1, 3, 0]})
        names = {"h1": "H1", "h2": "H2", "h3": "H3", "h4": "H4", "t1": "T", "t2": "T", "u1": "U", "u2": "U"}
        r = lambda st, edges: {"status": "covered", "edges": edges, "stops": [[st[0], 0, 0], [st[1], 0, 0]]}  # noqa: E731
        into = r(("h1", "t1"), [[0, 1, 0.0, 100.0]])                      # (out to T, at 0's end)
        home = r(("t2", "h2"), [[1, 1, 140.0, 150.0], [2, 1, 0.0, 100.0]])  # (from T round the loop's end, home)
        stub_in = r(("h3", "u1"), [[2, 1, 50.0, 100.0], [3, 1, 0.0, 45.0]])  # (into the stub, to U near its end)
        stub_out = r(("u2", "h4"), [[3, -1, 45.0, 0.0], [2, -1, 100.0, 50.0]])  # (back out of it: reversing)
        R.ends([into, home, stub_in, stub_out], names, lengths, passes, [0, 0, 0, 0])
        self.assertEqual((into["turn"], into["turnM"]), ([None, "loop"], [None, 140.0]))
        self.assertEqual(home["turn"], ["loop", None])
        self.assertEqual(stub_in["turn"], [None, "single"])
        self.assertEqual(stub_out["turn"], ["single", None])

    def test_a_pull_in_and_a_pull_out_turn_in_the_depot(self):
        # (the maintainer, #940: a pull-in goes on into the depot, which turns the tram; no terminus outside needed. The
        # timetable marks them: PID's trip_operation_type 8 and 7.) Edge 3 is a depot's track: the marked runs into it and
        # out of it turn there, not by backing out of a single track; unmarked, they would
        lengths = [100.0, 150.0, 100.0, 50.0]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 1, 1, 2, 0, 2, 1, 3, 0]})
        names = {"h3": "H3", "h4": "H4", "u1": "U", "u2": "U"}
        r = lambda st, edges: {"status": "covered", "edges": edges, "stops": [[st[0], 0, 0], [st[1], 0, 0]]}  # noqa: E731
        pull_in = {**r(("h3", "u1"), [[1, 1, 100.0, 150.0], [2, 1, 0.0, 90.0]]), "pullIn": 1.0}   # (10 m before the depot)
        pull_out = {**r(("u2", "h4"), [[2, -1, 95.0, 0.0]]), "pullOut": 0.8}                    # (5 m before it, away)
        R.ends([pull_in, pull_out], names, lengths, passes, [0, 0, 0, 0], depots={3})
        self.assertEqual((pull_in["turn"][1], pull_in["turnM"][1]), ("depot", 10.0))
        self.assertEqual((pull_out["turn"][0], pull_out["turnM"][0]), ("depot", 5.0))
        plain = [{k: v for k, v in x.items() if k not in ("pullIn", "pullOut")} for x in (pull_in, pull_out)]
        R.ends(plain, names, lengths, passes, [0, 0, 0, 0], depots={3})
        self.assertEqual((plain[0]["turn"][1], plain[1]["turn"][0]), ("single", "single"))

    def test_an_unmarked_start_on_the_regular_route_beside_a_depot_is_a_pull_out(self):
        # (the maintainer, #940: the timetable leaves a pull-out unmarked where its first stop lies on the line's regular
        # route, line 37 from Starý Hloubětín B out of Vozovna Hloubětín.) Edge 3 is a depot's track beyond edge 2's east
        # end; line 37's trips run west past u2, 5 m from it; some start there
        lengths = [100.0, 150.0, 100.0, 50.0]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 1, 1, 2, 0, 2, 1, 3, 0]})
        names = {"e": "E", "u2": "U", "w": "W", "u1": "U"}
        mk = lambda st, edges, d: {"status": "covered", "route": "37", "direction": d, "edges": edges,  # noqa: E731
                                   "stops": [[s, 0, 0] for s in st]}
        through = mk(("e", "u2", "w"), [[2, -1, 99.0, 0.0], [1, -1, 150.0, 0.0]], 1)
        start = mk(("u2", "w"), [[2, -1, 95.0, 0.0], [1, -1, 150.0, 0.0]], 1)
        R.ends([through, start], names, lengths, passes, [0, 0, 0, 0], depots={3})
        self.assertEqual((start["turn"][0], start["turnM"][0]), ("depot", 5.0))
        # (where the line turns, arriving the other way at a stop of that name, the start is the turn's, not a pull-out)
        arrive = mk(("w", "u1"), [[1, 1, 0.0, 150.0], [2, 1, 0.0, 90.0]], 0)
        start = mk(("u2", "w"), [[2, -1, 95.0, 0.0], [1, -1, 150.0, 0.0]], 1)
        R.ends([through, start, arrive], names, lengths, passes, [0, 0, 0, 0], depots={3})
        self.assertNotEqual(start["turn"][0], "depot")
        # (nor where it arrives the other way about as often at a stop of another name nearby: Kobylisy, then Březiněveská)
        names["v1"] = "V"
        arrive = mk(("w", "v1"), [[1, 1, 0.0, 150.0], [2, 1, 0.0, 90.0]], 0)
        start = mk(("u2", "w"), [[2, -1, 95.0, 0.0], [1, -1, 150.0, 0.0]], 1)
        places = {"e": (350.0, 0.0), "u2": (345.0, 0.0), "w": (100.0, 0.0), "v1": (340.0, 0.0)}
        R.ends([through, start, arrive], names, lengths, passes, [0, 0, 0, 0], depots={3}, places=places)
        self.assertNotEqual(start["turn"][0], "depot")
        arrive["trips"], start["trips"] = 1, 16   # (2 trips in against 32 out of the depot: Starý Hloubětín)
        R.ends([through, start, arrive], names, lengths, passes, [0, 0, 0, 0], depots={3}, places=places)
        self.assertEqual(start["turn"][0], "depot")

    def test_a_line_rests_where_the_fact_says_not_on_the_shortest_way(self):
        # (data/truth.json loopTracks, the maintainer, #940: line 19 rests on Depo Hostivař's east tracks) from the arrival
        # (edge 0) two tracks run to the departure (edge 3): the straight one (1, 100 m) and the bowed one (2), where the
        # line rests
        from shapely.geometry import LineString
        lines = [LineString([(0, 0), (100, 0)]), LineString([(100, 0), (200, 0)]),
                 LineString([(100, 0), (150, 20), (200, 0)]), LineString([(200, 0), (300, 0)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 2, 0, 1, 1, 3, 0, 2, 1, 3, 0]})
        names = {"h1": "H1", "h2": "H2", "t1": "T", "t2": "T"}
        mk = lambda st, edges: {"status": "covered", "route": "19", "edges": edges, "stops": [[st[0], 0, 0], [st[1], 0, 0]]}  # noqa: E731
        a, b = mk(("h1", "t1"), [[0, 1, 0.0, 90.0]]), mk(("t2", "h2"), [[3, 1, 10.0, 100.0]])
        R.ends([a, b], names, lengths, passes, [0] * 4)
        self.assertAlmostEqual(a["turnM"][1], 10 + 100 + 10, places=3)   # (the straight track, the shortest)
        a, b = mk(("h1", "t1"), [[0, 1, 0.0, 90.0]]), mk(("t2", "h2"), [[3, 1, 10.0, 100.0]])
        R.ends([a, b], names, lengths, passes, [0] * 4, rests=[{"terminus": "T", "lines": {"19"}, "points": [(150.0, 19.0)]}],
               lines=lines)
        self.assertEqual((a["turn"][1], b["turn"][0]), ("loop", "loop"))
        self.assertAlmostEqual(a["turnM"][1], 10 + lengths[2] + 10, places=1)   # (round the bowed one, where it rests)

    def test_a_loops_tracks_with_their_regular_and_diverted_lines(self):
        # (data/truth.json loopTracks, the maintainer, #940: Spojovací's outer track line 9's, diverted 37's; a line regular
        # on one track and diverted on another rests on its regular one)
        import json
        import tempfile
        fact = {"loopTracks": {"approach": 60, "places": [{"terminus": "Spojovací", "tracks": [
            {"name": "outer", "at": [[50.0917978, 14.500113]], "lines": ["9"], "diverted": [{"line": "37", "since": "2026-11"}]},
            {"name": "inner", "at": [[50.0915257, 14.5000698]], "lines": ["1"], "diverted": [{"line": "31"}, {"line": "9"}]},
            # (one its line reaches from another platform than the timetable's: no way round from its routes' ends, #1608)
            {"name": "far", "at": [[50.0915257, 14.5000698]], "lines": ["18"], "arrives": {"a": "b"}},
            {"name": "spare", "at": [[50.0915257, 14.5000698]], "lines": [], "overflow": ["18"]}]}]}}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "truth.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(fact, fh)
            # (a stand-in for the city frame: the real one needs raw/'s grid, which CI has not)
            from unittest import mock
            with mock.patch("geo.Frame", PlainFrame):
                got = R.loop_tracks(path)
        self.assertEqual([(x["terminus"], sorted(x["lines"])) for x in got], [("Spojovací", ["37", "9"]), ("Spojovací", ["1", "31"])])
        self.assertEqual(got[0]["arrive"], "Spojovací")   # (the stop they arrive at, the same unless the fact names another)
        self.assertEqual(len(got[0]["points"]), 1)

    def test_a_triangle_turns_by_backing_into_the_starting_stop(self):
        # (Zvonařka) the stem (edge 0) to switch A; the legs A-B (1), B-C (2), C-A (3); a tail beyond B (4) and the starting
        # stop's track beyond C (5), both ending dead. In along 0 and 1 to the stop near B, on into the tail, back over B-C
        # into the stop's track, off forward over C-A and out along the stem
        lengths = [100.0, 60.0, 50.0, 50.0, 30.0, 40.0]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 3, 1, 1, 1, 4, 0, 2, 0, 4, 0, 2, 1, 5, 0, 3, 0, 5, 0]})
        names = {"h1": "H1", "h2": "H2", "z1": "Z", "z2": "Z"}
        a = {"status": "covered", "edges": [[0, 1, 0.0, 100.0], [1, 1, 0.0, 55.0]], "stops": [["h1", 0, 0], ["z1", 0, 0]]}
        b = {"status": "covered", "edges": [[5, -1, 20.0, 0.0], [3, 1, 0.0, 50.0], [0, -1, 100.0, 0.0]],
             "stops": [["z2", 0, 0], ["h2", 0, 0]]}
        R.ends([a, b], names, lengths, passes, [0] * 6)
        self.assertEqual((a["turn"], b["turn"]), ([None, "triangle"], ["triangle", None]))


    def test_an_end_past_the_switch_into_its_loop_moves_onto_the_loops_leg(self):
        # (#1241, Vysočanská's 31: matched 8.6 m onto the straight leg, the line on east, past the switch into the loop)
        # edge 0 into the switch; on along edge 1 (2 km, no way back) or into the loop's leg, edge 2 (20 m), then edge 3,
        # where the departing route starts 10 m on
        lengths = [100.0, 2000.0, 20.0, 60.0]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 2, 0, 2, 1, 3, 0]})
        names = {"h1": "H1", "h2": "H2", "t1": "T", "t2": "T"}
        a = {"status": "covered", "edges": [[0, 1, 0.0, 100.0], [1, 1, 0.0, 8.0]], "stops": [["h1", 0, 0], ["t1", 0, 0]]}
        b = {"status": "covered", "edges": [[3, 1, 10.0, 60.0]], "stops": [["t2", 0, 0], ["h2", 0, 0]]}
        R.ends([a, b], names, lengths, passes, [0] * 4)
        self.assertEqual(a["edges"], [[0, 1, 0.0, 100.0], [2, 1, 0.0, 8.0]])
        self.assertEqual((a["turn"][1], a["turnM"][1], a.get("left")), ("loop", 22.0, 8.0))
        # (on the loop's leg already: it stays)
        a = {"status": "covered", "edges": [[0, 1, 0.0, 100.0], [2, 1, 0.0, 8.0]], "stops": [["h1", 0, 0], ["t1", 0, 0]]}
        R.ends([a, b], names, lengths, passes, [0] * 4)
        self.assertEqual((a["edges"][-1], a["turnM"][1], a.get("left")), ([2, 1, 0.0, 8.0], 22.0, None))


class Signs(unittest.TestCase):
    """A route's stops at their signs, its ends reaching its first and last ones (#1241)."""

    def test_an_end_reaches_the_sign_behind_or_beyond_it(self):
        passes, run = R.passes_of(G), [0, 0, 0]
        edges = [[0, 1, 20.0, 100.0], [1, 1, 0.0, 30.0]]
        # (the first sign 11 m behind the start on its edge, the last 5 m beyond the end on its)
        self.assertEqual(R.to_signs(edges, (0, 9.0, None), (1, 35.0, None), LENGTHS, passes, run),
                         [[0, 1, 9.0, 100.0], [1, 1, 0.0, 35.0]])
        # (the first on the edge before: back over the pass, the first edge from its node; the last on the next edge: on
        # over it from the last edge's node)
        edges2 = [[1, 1, 5.0, 50.0], [2, -1, 80.0, 70.0]]
        self.assertEqual(R.to_signs(edges2, (0, 97.0, None), (2, 65.0, None), LENGTHS, passes, run),
                         [[0, 1, 97.0, 100.0], [1, 1, 0.0, 50.0], [2, -1, 80.0, 65.0]])
        self.assertEqual(R.to_signs([[0, 1, 20.0, 90.0]], None, (1, 15.0, None), LENGTHS, passes, run),
                         [[0, 1, 20.0, 100.0], [1, 1, 0.0, 15.0]])
        # (signs within the route, on an edge it does not meet, or past SIGN_REACH: the route as it is)
        for first, last in (((0, 30.0, None), (1, 10.0, None)), ((2, 5.0, None), None)):
            self.assertEqual(R.to_signs(edges, first, last, LENGTHS, passes, run), edges)
        self.assertEqual(R.to_signs([[0, 1, 90.0, 100.0]], (0, 10.0, None), None, LENGTHS, passes, run),
                         [[0, 1, 90.0, 100.0]])

    def test_a_route_cut_to_its_first_and_last_stops(self):
        # (a sign before the timetable's point the route ended at: it ends at the sign; both ways along an edge)
        edges = [[0, 1, 20.0, 100.0], [1, 1, 0.0, 30.0]]
        self.assertEqual(R.cut_edges(edges, 5.0, 100.0), [[0, 1, 25.0, 100.0], [1, 1, 0.0, 20.0]])
        self.assertEqual(R.cut_edges(edges, 0.0, 110.0), edges)
        self.assertEqual(R.cut_edges(edges, 0.0, 80.0), [[0, 1, 20.0, 100.0]])
        self.assertEqual(R.cut_edges([[2, -1, 80.0, 0.0]], 10.0, 70.0), [[2, -1, 70.0, 10.0]])

    def test_a_stop_stands_at_its_sign_else_ahead_of_its_timetable_point(self):
        from shapely.geometry import LineString, Point
        rl = LineString([(0, 0), (500, 0)])
        q = Point(200, 4)   # (the timetable's point, 4 m off the track)
        self.assertEqual(R.stop_s(rl, q, (0, 0, (189.0, 0.2))), [189.0, 4.0])
        self.assertEqual(R.stop_s(rl, q, None), [206.0, 4.0])
        # (a sign off the route, or further along than SIGN_LOOK: the rule's point)
        self.assertEqual(R.stop_s(rl, q, (0, 0, (190.0, 9.0))), [206.0, 4.0])
        self.assertEqual(R.stop_s(rl, q, (0, 0, (400.0, 0.0))), [206.0, 4.0])
        self.assertEqual(R.stop_s(rl, Point(497, 1), None), [500.0, 1.0])


class Anchor(unittest.TestCase):
    """A route's start on its first platform's track (the maintainer, #940: Depo Hostivař's B on the middle ring, where
    the shape was matched onto the outer one)."""

    def test_a_start_moves_to_the_platforms_track_and_rejoins_the_route(self):
        from shapely.geometry import LineString
        # edges 0 (the far track) and 1 (the platform's, 5 m beside it) run into one switch at (100, 0), on along edge 2
        lines = [LineString([(0, 0), (100, 0)]), LineString([(0, 5), (90, 5), (100, 0)]), LineString([(100, 0), (150, 0)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 2, 0, 1, 1, 2, 0]})
        edges = [[0, 1, 10.0, 100.0], [2, 1, 0.0, 50.0]]
        got = R.anchor_ends(edges, (10.0, 5.3), None, lines, lengths, passes, [0, 0, 0])
        self.assertEqual([p[:3] for p in got], [[1, 1, 10.0], [2, 1, 0.0]])
        self.assertAlmostEqual(got[0][3], lengths[1], places=1)
        self.assertEqual(got[1][3], 50.0)
        # (a platform on the route's own track's right leaves it as it is)
        self.assertEqual(R.anchor_ends(edges, (10.0, -1.0), None, lines, lengths, passes, [0, 0, 0]), edges)
        # (Sídliště Řepy's C: 1.6 m left of the route's track, 3.4 m right of the other: the other, the doors on the right)
        got = R.anchor_ends(edges, (10.0, 1.6), None, lines, lengths, passes, [0, 0, 0])
        self.assertEqual([p[:2] for p in got], [[1, 1], [2, 1]])


class Repair(unittest.TestCase):
    """A break mended by the graph's shortest way between points outside the junction (the maintainer's rule, #715)."""

    def test_the_turning_track_beside_the_straight_one(self):
        from shapely.geometry import LineString
        # edge 0 runs east to a fork at x = 0; there edge 1 goes straight on and edge 2 turns off beside it, 5 m south,
        # for 200 m, and on south into edge 3. The shape is drawn along the straight track and then south: the matcher
        # stayed on edge 1 and hopped onto edge 2 near its end.
        lines = [LineString([(-300, 0), (0, 0)]), LineString([(0, 0), (300, 0)]),
                 LineString([(0, 0), (10, -5), (200, -5)]), LineString([(200, -5), (200, -305)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 2, 0, 2, 1, 3, 0]})
        L2 = lengths[2]
        edges = [[0, 1, 0.0, 300.0], [1, 1, 0.0, 195.0], [2, 1, L2 - 8.0, L2], [3, 1, 0.0, 300.0]]
        shape = LineString([(-300, 0), (198, 0), (200, -5), (200, -305)])
        self.assertTrue(R.breaks(lengths, passes, edges))
        mended, n = R.repair(edges, shape, lines, lengths, passes, [0, 0, 0, 0])
        self.assertEqual(n, 1)
        self.assertEqual(R.breaks(lengths, passes, mended), [])
        self.assertEqual([p[0] for p in mended], [0, 2, 3])

    def test_no_way_as_long_as_the_shape_no_mending(self):
        from shapely.geometry import LineString
        lines = [LineString([(-300, 0), (0, 0)]), LineString([(0, 0), (300, 0)]), LineString([(300, 20), (600, 20)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 1, 0]})  # (edge 2 joined to nothing)
        edges = [[0, 1, 0.0, 300.0], [1, 1, 0.0, 300.0], [2, 1, 0.0, 300.0]]
        shape = LineString([(-300, 0), (300, 0), (300, 20), (600, 20)])
        mended, n = R.repair(edges, shape, lines, lengths, passes, [0, 0, 0])
        self.assertEqual((n, mended), (0, edges))


class Frame(unittest.TestCase):
    """The page's lat/lon to the city frame (#1017, frame_fit): a cubic and its residuals' grid within its `error` of the
    frame it was fitted to, read as src/routeMatch.js frameXY reads it."""

    class Bent:
        """A frame bent as a projection is, and rippled as a grid shift: metres from lat, lon."""
        K = (111320.0 * 0.643, 111190.0)

        def xy(self, la, lo):
            import numpy as np
            la, lo = np.asarray(la, float), np.asarray(lo, float)
            u, v = (lo - 14.43) * self.K[0], (la - 50.07) * self.K[1]
            return u + 2e-6 * v * v + 0.05 * np.sin(la * 60), v - 1e-6 * u * u + 0.03 * np.cos(lo * 40)

        def ll(self, x, y):
            import numpy as np
            x, y = np.asarray(x, float), np.asarray(y, float)
            la, lo = 50.07 + y / self.K[1], 14.43 + x / self.K[0]
            for _ in range(30):   # (the inverse by fixed point)
                ex, ey = self.xy(la, lo)
                la, lo = la - (ey - y) / self.K[1], lo - (ex - x) / self.K[0]
            return la, lo

        def bbox(self, pts, margin=0.0):
            la, lo = self.ll([p[0] for p in pts], [p[1] for p in pts])
            return min(la), min(lo), max(la), max(lo)

    @staticmethod
    def frame_xy(f, la, lo):
        """src/routeMatch.js frameXY"""
        u, v = (lo - f["lon0"]) * 100, (la - f["lat0"]) * 100
        terms = [(i, j) for i in range(f["deg"] + 1) for j in range(f["deg"] + 1 - i)]
        x = sum(c * u ** i * v ** j for c, (i, j) in zip(f["cx"], terms))
        y = sum(c * u ** i * v ** j for c, (i, j) in zip(f["cy"], terms))
        fi, fj = (la - f["lat"]) / f["step"], (lo - f["lon"]) / f["lstep"]
        i, j = min(f["rows"] - 2, max(0, int(fi // 1))), min(f["cols"] - 2, max(0, int(fj // 1)))
        a, b = fi - i, fj - j
        at = lambda R: (R[i * f["cols"] + j] * (1 - a) * (1 - b) + R[(i + 1) * f["cols"] + j] * a * (1 - b)  # noqa: E731
                        + R[i * f["cols"] + j + 1] * (1 - a) * b + R[(i + 1) * f["cols"] + j + 1] * a * b) / 1000
        return x + at(f["rx"]), y + at(f["ry"])

    def test_the_fit_lies_within_its_error_of_the_frame(self):
        import random
        F = self.Bent()
        g = {"nodes": {"xy": [-9000000, -7000000, 11000000, 9000000]}}   # (two nodes, mm: the box)
        f = R.frame_fit(g, F)
        self.assertLess(f["error"], 0.005)   # (the real one: 13 mm off tools/geo.py, whose grid shift is not smooth)
        self.assertEqual(len(f["rx"]), f["rows"] * f["cols"])
        rnd = random.Random(1017)
        worst = 0.0
        for _ in range(300):
            x, y = rnd.uniform(-9000, 11000), rnd.uniform(-7000, 9000)
            la, lo = (float(v) for v in F.ll(x, y))
            px, py = self.frame_xy(f, la, lo)
            worst = max(worst, ((px - x) ** 2 + (py - y) ** 2) ** 0.5)
        self.assertLessEqual(worst, f["error"] + 0.002)


if __name__ == "__main__":
    unittest.main()
