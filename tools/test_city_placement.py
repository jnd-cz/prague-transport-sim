# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands on the track per edge and direction (tools/city_placement.py, #1025): python -P -E tools/test_city_placement.py.

A made-up graph: a trunk parting at a junction into a straight track and a turn, each with its own street ahead (the
routes part before the conflict); a single track run both ways with a signal, a stop and a crossing; a track no route
takes."""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_placement as cp  # noqa: E402
import city_placement_check as cc  # noqa: E402
import placement as pl  # noqa: E402
import track_graph  # noqa: E402

MM = track_graph.MM
BUILD = "test0001"


def enc(pts):
    out = [round(pts[0][0] * MM), round(pts[0][1] * MM)]
    x, y = out
    for p in pts[1:]:
        q = round(p[0] * MM), round(p[1] * MM)
        out += [q[0] - x, q[1] - y]
        x, y = q
    return out


EDGES = [[(0, 0), (500, 0)],              # 0: the trunk
         [(500, 0), (1000, 0)],           # 1: straight on
         [(500, 0), (600, 100)],          # 2: the turn
         [(0, 1000), (600, 1000)],        # 3: single track, run both ways
         [(0, 2000), (300, 2000)]]        # 4: no route takes it


def graph():
    return {"build": BUILD, "edges": {"a": [0, 1, 1, 3, 5], "b": [1, 2, 4, 4, 6], "xy": [enc(e) for e in EDGES]},
            "passes": [0, 1, 1, 0, 0, 1, 2, 0], "nodes": {"xy": [], "kind": []}}


def route(edges, trips, shape, stops=()):
    return {"edges": [[e, d, f, t] for e, d, f, t in edges], "trips": trips, "shape": shape, "stops": [list(s) for s in stops]}


def data():
    L2 = 100 * 2 ** 0.5
    return {"graph": graph(),
            "routes": {"graph": BUILD, "routes": [
                route([(0, 1, 0, 500), (1, 1, 0, 500)], 100, "A"),
                route([(0, 1, 0, 500), (2, 1, 0, L2)], 50, "B"),
                route([(3, 1, 0, 600)], 10, "C"),
                route([(3, -1, 600, 0)], 10, "D", [("S1", 395, 3)])]},
            "stops": {"graph": BUILD, "stops": [{"id": "S1", "name": "Stop", "q": [210, 1003], "platform": 0, "point": 0}]},
            "platforms": {"graph": BUILD, "platforms": [{"p": [[200, 1003], [260, 1003], [260, 1006], [200, 1006]]}],
                          "points": [{"on": [205, 1000], "edge": 3, "src": "dtm", "at": [205, 1002.5], "off": -2.5}]},
            "speeds": {"graph": BUILD, "dir": [1, 1, 1, 0, 0]}}


def street(x, y0, y1, w=8):
    return {"p": [[x, y0], [x, y1]], "w": w, "c": 1, "f": 0, "way_id": int(x)}


def ins():
    return {"points": [{"id": 11, "x": 495, "y": 3, "kind": "signal", "reach": pl.SIGNAL_REACH},        # the junction's
                       {"id": 15, "x": 530, "y": 3, "kind": "signal", "reach": pl.SIGNAL_REACH},
                       {"id": 12, "x": 418, "y": 1010, "kind": "signal", "reach": pl.SIGNAL_REACH},    # the single track's
                       {"id": 13, "x": 150, "y": 2005, "kind": "signal", "reach": pl.SIGNAL_REACH},    # no route's track
                       {"id": 14, "x": 300, "y": 1000.5, "kind": "crossing", "reach": pl.CROSSING_REACH}],
            "tram": [],
            "roads": [street(520, -10, 10),     # crosses the straight track 20 m past the junction
                      street(545, 10, 60),      # crosses the turn 64 m on
                      street(420, 990, 1010)]}  # crosses the single track


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = cp.build(data(), ins(), [], {"S1"}, log=lambda *a: None)
        cls.sig = cls.res["signals"]

    def on(self, e, d=None):
        return [s for s in self.sig if s["s0"][0] == e and (d is None or s["dir"] == d)]

    def test_routes_parting_before_the_conflict_keep_a_way_each(self):
        (s,) = self.on(0) + self.on(1)
        self.assertEqual(s["id"], "osm:node/11")
        # (the most trips' (straight on) stop line at its street 20 m on, 12 m past the fork, the turn's before it: one
        # head, before the fork, #1399's Olšanské náměstí; one_head)
        self.assertEqual(s["rule"], "beforeSwitch")
        self.assertEqual(s["at"], [0, 500 - cp.SWITCH_BEFORE])
        (w,) = s["ways"]
        self.assertEqual(w["leg"], 2 * 2 + 0)                 # the turn's edge, entered at its first end
        self.assertEqual(w["rule"], "onDemand")               # its street 64 m on: no conflict near, on demand
        self.assertEqual(s["walks"], 2)
        # (as a route reads it: the turn's route its way, the straight one the record)
        walks = {w.name: w for w in self.res["walks"]}
        self.assertEqual(cc.resolve(s, walks["B"])["rule"], "onDemand")
        self.assertEqual(cc.resolve(s, walks["A"])["rule"], "beforeSwitch")

    def test_a_signal_on_a_track_run_both_ways_is_placed_for_each(self):
        fwd, back = self.on(3, 1), self.on(3, -1)
        self.assertEqual(len(fwd), 1)
        self.assertEqual(len(back), 1)
        self.assertEqual(fwd[0]["rule"], "junctionEdge")
        self.assertAlmostEqual(fwd[0]["at"][1], 420 - 4 - 4, places=1)
        self.assertEqual(back[0]["rule"], "junctionEdge")
        self.assertAlmostEqual(back[0]["at"][1], 420 + 4 + 4, places=1)   # (its street's near edge the other way)
        self.assertNotIn("ways", fwd[0])

    def test_a_road_signal_for_one_way_of_a_road_along_the_track_is_that_ways_alone(self):
        # (traffic_signals:direction on a road the track runs along: Trojská's two, one each way, #1234; one on a road
        # across the track stands for both)
        W = pl.Ways([({"highway": "residential"}, [(0.0, 1003.0), (600.0, 1003.0)])])
        self.assertEqual(cp.road_way(0.0, 1003.0, {"traffic_signals:direction": "backward"}, W), (-1.0, 0.0))
        self.assertIsNone(cp.road_way(0.0, 1003.0, {}, W))
        self.assertIsNone(cp.road_way(5.0, 1003.0, {"traffic_signals:direction": "forward"}, W))
        net = cp.Net(graph())
        east, west = cp.Walk(net, [(3, 1, 0, 600)]), cp.Walk(net, [(3, -1, 600, 0)])
        pts = [{"id": 21, "x": 300, "y": 1003, "kind": "signal", "reach": pl.SIGNAL_REACH, "way": (1.0, 0.0)},
               {"id": 22, "x": 400, "y": 1003, "kind": "signal", "reach": pl.SIGNAL_REACH, "way": (0.0, 1.0)}]
        tree = shapely.STRtree(shapely.points([(p["x"], p["y"]) for p in pts]))
        self.assertEqual(sorted(q[1] for q in cp.walk_points(east, pts, tree)[0]), [21, 22])
        # (one whose road meets this walk's track only on a bridge or in a tunnel is not its: Nádraží Braník's, the
        # corridor passing over the street; one passing another track so keeps this walk's)
        over = [{"id": 31, "x": 200, "y": 1003, "kind": "signal", "reach": pl.SIGNAL_REACH, "meets": {}, "over": {3: {230.0}}},
                {"id": 32, "x": 250, "y": 1003, "kind": "signal", "reach": pl.SIGNAL_REACH, "meets": {}, "over": {0: {100.0}}}]
        t2 = shapely.STRtree(shapely.points([(p["x"], p["y"]) for p in over]))
        self.assertEqual([q[1] for q in cp.walk_points(east, over, t2)[0]], [32])
        self.assertEqual(cp.grade_separated({"bridges": [[[1.0, 2.0]], []], "tunnels": [[], [[3.0, 4.0]]]}),
                         [[(1.0, 2.0)], [(3.0, 4.0)]])
        # (one whose road meets other tracks alone stands where the walk's track is in the junction: a conflict from
        # GUARD_PASSED m before it to GUARD_ROAD m past; Nádraží Braník's by line 17's corridor do not)
        lenient = []
        cp.walk_points(east, over, t2, lenient=lenient)
        self.assertEqual([i for _, i in lenient], [32])
        sig = [(250.0, 32, None), (400.0, 22, None)]
        self.assertEqual(cp.in_junction(sig, [(250.0, 32)], [{"s": 400.0}]), [(400.0, 22, None)])
        self.assertEqual(cp.in_junction(sig, [(250.0, 32)], [{"s": 280.0}]), sig)
        self.assertEqual(cp.in_junction(sig, [(250.0, 32)], [], keep={32}), sig)
        # (the maintainer's head kept stands for the tracks by its pole: not a corridor 15 m off running the same way)
        self.assertTrue(cp.fact_here(east, 300.0, [((1.0, 0.0), (300.0, 1003.0), 7.0)]))
        self.assertFalse(cp.fact_here(east, 300.0, [((1.0, 0.0), (300.0, 1015.0), 7.0)]))
        self.assertTrue(cp.fact_here(east, 300.0, [((-1.0, 0.0), (300.0, 1015.0), 7.0)]))
        aside = []
        self.assertEqual(sorted(q[1] for q in cp.walk_points(west, pts, tree, aside)[0]), [22])
        self.assertEqual([q[1] for q in aside], [21])
        # (the other way's still mark the junction: its middle, between the first and the last of them all)
        raw = [{"s": 290.0, "cross": 300.0, "ids": [22]}, {"s": 90.0, "cross": 100.0, "ids": [23], "own": True}]
        every = [{"s": 290.0, "cross": 310.0, "ids": [22, 21]}, {"s": 90.0, "cross": 105.0, "ids": [23, 24]}]
        self.assertEqual(cp.junction_middles(raw, every), 2)
        self.assertEqual([r["cross"] for r in raw], [310.0, 105.0])

    def test_the_stop_on_single_track_is_placed_the_way_it_is_served(self):
        (st,) = self.res["stops"]
        self.assertEqual((st["id"], st["dir"]), ("S1", -1))
        self.assertEqual(st["sign"], [3, 205.0])
        self.assertEqual(st["point"], [3, 205.0])             # beside its sign
        self.assertEqual((st["signSrc"], st["signOff"], st["side"], st["request"]), ("dtmpoints", -2.5, "right", True))
        self.assertEqual(st["p1"][1], 200.0)                  # the platform's ends along the way it is passed
        self.assertEqual(st["p0"][1], 260.0)

    def test_an_edge_no_route_takes_is_walked_both_ways(self):
        self.assertEqual({s["dir"] for s in self.on(4)}, {1, -1})
        self.assertEqual({s["rule"] for s in self.on(4)}, {"onDemand"})

    def test_an_edge_a_route_ends_partway_along_is_walked_on_to_its_far_end(self):
        # (#1241: a facing switch at its far end was placed by no walk)
        net, g = cp.Net(graph()), graph()
        run = [1, 1, 1, 0, 0]
        cores = lambda walks: {c for w in cp.chain_walks(net, g, run, walks) for c in w.core}  # noqa: E731
        part = cp.Walk(net, [(0, 1, 0.0, 500.0), (1, 1, 0.0, 300.0)])
        whole = cp.Walk(net, [(0, 1, 0.0, 500.0), (1, 1, 0.0, 500.0)])
        self.assertIn((1, 1), cores([part]))
        self.assertNotIn((1, 1), cores([whole]))
        self.assertNotIn((0, 1), cores([part]))

    def test_crossings_and_roads_have_no_direction(self):
        (c,) = self.res["crossings"]
        self.assertEqual(c, {"id": "osm:node/14", "kind": "crossing", "on": [[3, 300.0]]})
        self.assertIn({"way": 420, "kind": "car", "on": [3, 420.0], "half": 4.0}, self.res["roads"])

    def test_a_road_across_a_bend_of_the_track_takes_one_sides_angle_whichever_way_the_last_bit_falls(self):
        # (#1618: OSM's road and track share the node, and the metre along the track came out a bit before or behind it)
        g = graph()
        g["edges"]["xy"][3] = enc([(0, 1000), (300, 1000), (600, 1300)])
        net, got = cp.Net(g), []
        project = net.project
        for bit in (-1e-12, 0.0, 1e-12):
            net.project = lambda e, x, y, bit=bit: project(e, x, y) + bit
            got.append(cp.road_records(cp.edge_hits(net, [street(300, 1000, 1010)]), [street(300, 1000, 1010)]))
        self.assertEqual(got[0], [{"way": 300, "kind": "car", "on": [3, 300.0], "half": 5.66}])   # (4 m over the 45 degrees behind it)
        self.assertEqual(got[1:], got[:1] * 2)

    def test_a_speed_per_direction_where_osm_posts_one(self):
        net = cp.Net(graph())
        way = {"tags": {"railway": "tram", "maxspeed:forward": "30", "maxspeed:backward": "20"},
               "geometry": [{"lat": 0, "lon": 1000}, {"lat": 0, "lon": 0}]}   # drawn against the edge
        out = cp.direction_speeds(net, [1, 1, 1, 0, 0], [way], lambda g: [(q["lon"] * 0.6, 1000.0) for q in g])
        self.assertEqual(out, {"3": {"fwd": [[0.0, 600.0, 20]], "back": [[0.0, 600.0, 30]]}})
        self.assertEqual(cp.direction_speeds(net, [1, 1, 1, 0, 0], [{"tags": {"maxspeed": "30"}, "geometry": []}], None), {})


class StopFacts(unittest.TestCase):
    def test_a_platform_said_is_no_lane_whatever_the_survey_has(self):
        self.assertTrue(cp.no_lane("platform", None))      # (Lihovar C, cityPlatforms)
        self.assertTrue(cp.no_lane(None, "platform"))      # (Trojská A, stopPlatforms)
        self.assertFalse(cp.no_lane("street", None))       # (Líbeznická: no strip, its kind the survey's)
        self.assertFalse(cp.no_lane(None, "ground"))
        self.assertFalse(cp.no_lane(None, None))


class Switches(unittest.TestCase):
    """The facing switches' contacts and signs (#1057; src/game.js _initSwitches, _contactPos)."""

    def test_a_contact_before_a_switch_by_the_way_out_its_signal_stands_by(self):
        res = cp.build(data(), ins(), [], {"S1"}, log=lambda *a: None)
        (sw,) = res["switches"]
        self.assertEqual((sw["id"], sw["trunk"], sw["dir"], sw["at"]), ("switch:1", 1, 1, [0, 500.0]))
        # (straight on, the most trips: its signal SWITCH_BEFORE m before the switch (one_head, #1399), the pantograph's
        # zone 472.8-494.8: the contact 2 m before it)
        self.assertEqual((sw["contact"], sw["indicator"]), ([0, 470.8], [0, 492.0]))
        # (the turn: its signal at 489, the pantograph's zone 463.5-485.5: the contact past it, 10.5 m before the switch)
        self.assertEqual(sw["ways"], [{"leg": 4, "contact": [0, 489.5]}])
        walks = {w.name: w for w in res["walks"]}
        self.assertEqual(cc.resolve(sw, walks["B"])["contact"], [0, 489.5])
        self.assertEqual(cc.resolve(sw, walks["A"])["contact"], [0, 470.8])

    def test_the_contact_rule_as_the_page_has_it(self):
        self.assertEqual(cp.contact_at(100, [], []), 78)
        # (a stop's zone 47.5-84.5 round its stop point at 75: 11.5 m left after it, the contact there)
        self.assertEqual(cp.contact_at(100, [75], []), 84.5 + 4)
        # (a stop point at 95: its zone 67.5-104.5 leaves no 10 m, the contact before it)
        self.assertEqual(cp.contact_at(100, [95], []), 67.5 - 2)
        # (a signal's stop line at 90: the zone 64.5-86.5, 9.5 m after it: before it)
        self.assertEqual(cp.contact_at(100, [], [90]), 64.5 - 2)

    def test_a_place_at_its_edges_very_end_is_on_the_walk_whose_piece_is_written_to_the_centimetre(self):
        # (Libuš: the stop's place 1645.6127 m along its edge, the route's piece from 1645.61)
        net = cp.Net(graph())
        w = cp.Walk(net, [(0, -1, 499.99, 0)], 10, "L")
        self.assertAlmostEqual(w.s_of(0, 499.9927, -1), 0.0)
        self.assertIsNone(w.s_of(0, 499.9927 + 0.02, -1))
        self.assertAlmostEqual(w.s_of(0, 400.0, -1), 99.99)

    def test_following_switches_keep_their_contacts_apart(self):
        def two(far):
            # (straight on along edge 1 to a second switch `far` m past the first: on to edge 5 or edge 6)
            g = graph()
            g["edges"]["xy"][1] = enc([(500, 0), (500 + far, 0)])
            g["edges"]["a"] += [2, 2]
            g["edges"]["b"] += [7, 8]
            g["edges"]["xy"] += [enc([(500 + far, 0), (600 + far, 0)]), enc([(500 + far, 0), (600 + far, 50)])]
            g["passes"] += [1, 1, 5, 0, 1, 1, 6, 0]
            net = cp.Net(g)
            w = cp.Walk(net, [(0, 1, 0, 500), (1, 1, 0, far), (5, 1, 0, 100)], 10, "W")
            return dict(cp.walk_switches(w, net, cp.passes_of(g), [], []))
        recs = two(500)
        self.assertEqual(sorted(recs), [(1, 1), (3, 1)])
        self.assertEqual((recs[(1, 1)]["contact"], recs[(3, 1)]["contact"]), ([0, 478.0], [1, 478.0]))
        # (30 m on: its own 22 m before it, after the first's)
        recs = two(30)
        self.assertEqual((recs[(1, 1)]["contact"], recs[(3, 1)]["contact"]), ([0, 478.0], [1, 8.0]))
        # (3.5 m on, past SWITCH_GAP: its own would lie 0.5 m before the first's 4 m, so 4 m after it)
        recs = two(3.5)
        self.assertEqual((recs[(1, 1)]["contact"], recs[(3, 1)]["contact"]), ([0, 478.0], [0, 482.0]))

    def test_a_speed_switch_gets_its_plate_call_and_entry_signals(self):
        net = cp.Net(graph())
        w = cp.Walk(net, [(0, 1, 0, 500), (2, 1, 0, net.length[2])], 10, "B")
        sp = [{"number": "R07", "straight": 50, "diverging": 35, "x": 509.0, "y": 0.0}]
        ((key, rec),) = cp.walk_switches(w, net, cp.passes_of(graph()), [], [], sp)
        self.assertEqual(rec["speed"]["number"], "R07")
        self.assertEqual([rec["speed"][k] for k in ("plate", "call", "entry")], [[0, 310.0], [0, 340.0], [0, 473.0]])
        self.assertIsNone(rec["speed"]["frog"])    # (a 45° turn: a gauge off within 2 m, the page takes its median)
        far = [{"number": "R09", "x": 520.0, "y": 0.0}]   # (20 m off the fork: another switch's)
        self.assertNotIn("speed", cp.walk_switches(w, net, cp.passes_of(graph()), [], [], far)[0][1])

    def test_a_speed_switch_lies_where_its_number_stands(self):
        # (R03 at Letenský tunel had its plate and no switch signal: only R07 and R09 had an OSM node in the list, #733)
        # (a flat frame in place of geo.Frame, whose grid a checkout without raw/ lacks)
        at = lambda lat, lon: ((lon - 14.4) * 71000.0, (lat - 50.0) * 111000.0)  # noqa: E731
        own, fact, node = (50.05, 14.41), (50.06, 14.42), (50.07, 14.43)
        truth = {"operation": {"lists": [{"id": "speed-switches", "entries": [
            {"number": "R07", "straight": 50, "diverging": 35, "osm": {"lat": own[0], "lon": own[1]}},
            {"number": "R02", "straight": 30, "diverging": 15}, {"number": "R03", "straight": 50, "diverging": 40},
            {"number": "R04", "straight": 30, "diverging": 15}, {"number": "R01", "straight": 50, "diverging": 40}]}]},
            "switchNumbers": {"places": [{"number": "R02", "at": list(fact), "heading": 0.0}]}}
        nodes = [(*at(*node), "R 03"), (0.0, 0.0, "R04"), (90.0, 0.0, "R04"), (5.0, 5.0, None)]
        with patch("geo.Frame", lambda *a, **k: SimpleNamespace(xy=at)):
            got = {q["number"]: q for q in cp.speed_switches(truth, nodes)}
        self.assertEqual(sorted(got), ["R02", "R03", "R07"])  # (R04's number on two nodes, R01's on none: left out)
        for number, place in (("R07", own), ("R02", fact), ("R03", node)):
            self.assertAlmostEqual(math.dist((got[number]["x"], got[number]["y"]), at(*place)), 0.0, places=3)
        x, y = got["R02"]["x"], got["R02"]["y"]
        find = lambda dx, h: (cp.speed_switch_at(list(got.values()), (x + dx, y), h) or {}).get("number")  # noqa: E731
        # (its fork, by the way in its number was recorded for: not the fork faced the other way, nor one 5 m on)
        self.assertEqual([find(1, (1, 0)), find(1, (-1, 0)), find(5, (1, 0))], ["R02", None, None])

    def test_a_node_of_its_own_does_not_widen_a_reviewed_switch(self):
        # (#1568 gave the seven a node for the page's readers: with the node first R02, R05, R06 and R08 lost their way
        # in and matched from the reversed approach, and R01, R03 and R04 went from 4 m to 15 m: its review)
        at = lambda lat, lon: ((lon - 14.4) * 71000.0, (lat - 50.0) * 111000.0)  # noqa: E731
        fact, node, own = (50.06, 14.42), (50.07, 14.43), (50.05, 14.41)
        beside = (fact[0], fact[1] + 7.0 / 71000.0)   # (R06's node lies 7.6 m from its fork)
        truth = {"operation": {"lists": [{"id": "speed-switches", "entries": [
            {"number": "R06", "straight": 30, "diverging": 15, "osm": {"lat": beside[0], "lon": beside[1]}},
            {"number": "R03", "straight": 50, "diverging": 40, "osm": {"lat": node[0], "lon": node[1]}},
            {"number": "R04", "straight": 30, "diverging": 15, "osm": {"lat": own[0], "lon": own[1]}},
            {"number": "R07", "straight": 50, "diverging": 35, "osm": {"lat": own[0] + 0.01, "lon": own[1]}}]}]},
            "switchNumbers": {"places": [{"number": "R06", "at": list(fact), "heading": 0.0}]}}
        nodes = [(*at(*node), "R 03"), (0.0, 0.0, "R04"), (90.0, 0.0, "R04")]
        with patch("geo.Frame", lambda *a, **k: SimpleNamespace(xy=at)):
            got = {q["number"]: q for q in cp.speed_switches(truth, nodes)}
        self.assertEqual(sorted(got), ["R03", "R04", "R06", "R07"])
        self.assertEqual([(got[k].get("near"), got[k].get("heading")) for k in ("R03", "R04", "R06", "R07")],
                         [(cp.NUMBER_NEAR, None), (None, None), (cp.NUMBER_NEAR, 0.0), (None, None)])
        # (R06 at its reviewed fork, not at its node; R04's number on two nodes: its own node decides, as R07's does)
        for number, place in (("R06", fact), ("R03", node), ("R04", own)):
            self.assertAlmostEqual(math.dist((got[number]["x"], got[number]["y"]), at(*place)), 0.0, places=3)

        def find(number, dx, h):
            x, y = got[number]["x"], got[number]["y"]
            return (cp.speed_switch_at(list(got.values()), (x + dx, y), h) or {}).get("number")
        # (the reviewed fork from its way in, not from the reversed approach, nor the fork at its node 7 m on)
        self.assertEqual([find("R06", 1, (1, 0)), find("R06", 1, (-1, 0)), find("R06", 7, (1, 0))], ["R06", None, None])
        # (the number's node within 4 m from any way; a node of its own alone within 15 m, as R07 9 m off line 9's fork)
        self.assertEqual([find("R03", 3, (-1, 0)), find("R03", 5, (1, 0)), find("R07", 9, (-1, 0))], ["R03", None, "R07"])

    def test_the_lists_nodes_lie_at_their_reviewed_forks(self):
        # (two nodes swapped between entries passed every check of the list: the node and the number's reviewed fork
        # are two records of one switch, R06's 7.6 m apart)
        import json
        truth = json.loads((Path(__file__).resolve().parent.parent / "data" / "truth.json").read_text(encoding="utf-8"))
        apart = lambda a, b: math.hypot((a[1] - b[1]) * 111320.0 * math.cos(math.radians(a[0])), (a[0] - b[0]) * 111132.0)  # noqa: E731
        entries = next(x["entries"] for x in truth["operation"]["lists"] if x.get("id") == "speed-switches")
        facts = {f["number"]: f for f in truth["switchNumbers"]["places"]}
        both = [(q["number"], apart((q["osm"]["lat"], q["osm"]["lon"]), facts[q["number"]]["at"]))
                for q in entries if q["number"] in facts and (q.get("osm") or {}).get("lat") is not None]
        self.assertEqual(sorted(n for n, _ in both), ["R02", "R05", "R06", "R08"])
        self.assertEqual([(n, round(d, 1)) for n, d in both if d >= cp.SPEED_SWITCH_NEAR], [])


class Lamps(unittest.TestCase):
    """The switch's lamp past it beside the track on the closest free support right of its ways the cab sees, else from
    the wire beside the track, never over it; never two in one place nor in a building (hang_lamps, #1252)."""

    def lamp(self, supports, recs=None, buildings=()):
        import shapely
        g = graph()
        recs = recs or [{"id": "switch:1", "trunk": 1}]
        bl = [shapely.STRtree([shapely.box(*b) for b in buildings])] if buildings else []
        n = cp.hang_lamps(recs, cp.Net(g), g, [[x, y, k, []] for x, y, k in supports], buildings=bl)
        return recs[0]["lamp"], n

    def test_the_closest_pole_right_of_the_ways_the_cab_sees(self):
        # (the switch at (500, 0) from the west, the turn to the left: 1 m past, 3 m right is 54 degrees off the eye's
        # way at the switch; one left of the ways; one 12 m off; the next pole 5 m past, 3 m right: the lamp a quarter
        # metre off it towards the tram coming)
        lamp, n = self.lamp([(501, -3, 0), (504, 3, 0), (520, -12, 0), (510, -3.5, 1), (505, -3, 0)])
        self.assertEqual(lamp, [504.75, -2.96, 0])
        self.assertEqual(n["pole"], 1)
        self.assertEqual(self.lamp([(512, -4, 1)])[0], [511.75, -3.96, 1])   # (a wall's rosette)

    def test_a_place_behind_a_building_gives_way_to_one_the_cab_sees(self):
        # (Smíchov's 507, #1607: its pole stood behind a wall all the way in, on the ride no lamp at all)
        wall, near, far = (501, -2.9, 503, -1.4), (505, -3, 0), (511, -3, 0)
        self.assertEqual(self.lamp([near, far])[0][:1], [504.75])
        lamp, n = self.lamp([near, far], buildings=[wall])
        self.assertEqual((lamp[0] > 510, lamp[2], n["behind a building"]), (True, 0, 0))
        self.assertEqual(self.lamp([near], buildings=[wall])[0], [500 + cp.WIRE_PAST[0], -cp.WIRE_SIDE[0], 2])
        lamp, n = self.lamp([near], buildings=[(501, -8, 503, -0.2), (501, 0.2, 503, 8)])   # (none is seen: the first)
        self.assertEqual((lamp, n["behind a building"]), ([504.75, -2.96, 0], 1))

    def test_none_hangs_it_from_the_wire_right_of_the_track(self):
        lamp, n = self.lamp([(490, -3, 0)])   # (before the switch)
        self.assertEqual((lamp, n["wire"]), ([500 + cp.WIRE_PAST[0], -cp.WIRE_SIDE[0], 2], 1))

    def test_a_paired_fork_hangs_its_second_lamp_clear_on_the_left(self):
        import shapely
        g = graph()
        g["edges"]["xy"][2] = enc([(500, 0), (600, 20)])
        g["edges"]["a"].append(1)
        g["edges"]["b"].append(7)
        g["edges"]["xy"].append(enc([(500, 0), (600, -20)]))
        net = cp.Net(g)
        s = {"id": "switch:1", "trunk": 1, "number": "544P", "secondNumber": "544L"}
        n = cp.hang_lamps([s], net, g, [])
        self.assertEqual((n["wire"], n["paired"]), (2, 1))
        self.assertLess(s["lamp"][1], 0)
        self.assertGreater(s["secondLamp"][1], 0)
        for k in ("lamp", "secondLamp"):
            self.assertFalse(len(net.tree.query(shapely.Point(*s[k][:2]), predicate="dwithin", distance=cp.LAMP_CLEAR)))
        bl = [shapely.STRtree([shapely.box(500, 0, 530, 20)])]
        cp.hang_lamps([s], net, g, [], buildings=bl)
        self.assertLess(s["lamp"][1], s["secondLamp"][1])
        self.assertLess(s["secondLamp"][1], 0)
        self.assertGreaterEqual(s["secondLamp"][1] - s["lamp"][1], cp.LAMP_GAP)

    def test_one_set_of_points_two_tracks_join_at_has_one_lamp(self):
        # (Vinice's 639, #1607: the graph has a switch for each way in, the street one set of points with one lamp)
        def hung(more=None, turn=20):
            g = graph()
            g["edges"]["a"].append(7)
            g["edges"]["b"].append(1)
            g["edges"]["xy"].append(enc([(400, -turn), (500, 0)]))
            g["passes"] = [0, 1, 1, 0, 0, 1, 2, 0, 5, 1, 1, 0, 5, 1, 2, 0]
            recs = [{"id": "switch:1", "trunk": 1, "number": "639", "walks": 1},
                    {"id": "switch:11", "trunk": 11, "number": "639", "walks": 25, **(more or {})}]
            return recs, cp.hang_lamps(recs, cp.Net(g), g, [])
        (a, b), n = hung()
        self.assertEqual((a["lampOf"], "lampOf" in b), (11, False))    # (the way in of the most walks has it)
        self.assertEqual((a["lamp"], a["lampFaces"]), (b["lamp"], b["lampFaces"]))
        self.assertEqual((n["wire"] + n["pole"] + n["wall"], n["a joined track's: the first's lamp"]), (1, 1))
        for more, turn in (({"number": "640"}, 20), ({}, 60)):    # (another number; a way in 31 degrees off: its own)
            (a, b), n = hung(more, turn)
            self.assertFalse("lampOf" in a or "lampOf" in b, (more, turn))
            self.assertNotEqual(a["lamp"], b["lamp"])

    def close_pair(self, second_turn, lamps=None, other_track=None, routed=None):
        """Two facing switches 5 m apart from the west: the first at (500, 0) turns right, the second at (505, 0) turns
        `second_turn` (1 left, -1 right). Their records with their lamps as hung (`lamps` given: as these stand, then
        only lamps_beside, `routed` its edges the timetable takes), the net, the graph, the counts."""
        g = graph()
        g["edges"]["a"], g["edges"]["b"] = [0, 1, 1, 2, 2], [1, 2, 3, 4, 5]
        g["edges"]["xy"] = [enc(e) for e in ([(0, 0), (500, 0)], [(500, 0), (505, 0)], [(500, 0), (600, -10)],
                                             [(505, 0), (1000, 0)], [(505, 0), (600, 20 * second_turn)])]
        g["passes"] = [0, 1, 1, 0, 0, 1, 2, 0, 1, 1, 3, 0, 1, 1, 4, 0]
        if other_track:   # (the other way's track, `other_track` m left)
            g["edges"]["a"].append(6)
            g["edges"]["b"].append(7)
            g["edges"]["xy"].append(enc([(1000, other_track), (0, other_track)]))
        recs = [{"id": "switch:1", "trunk": 1}, {"id": "switch:3", "trunk": 3}]
        net = cp.Net(g)
        if lamps:
            for r, lamp in zip(recs, lamps):
                r["lamp"] = lamp
            return recs[0], recs[1], net, g, cp.lamps_beside(recs, net, g, routed=routed)
        n = cp.hang_lamps(recs, net, g, [])
        return recs[0], recs[1], net, g, n

    def test_close_switches_a_right_then_a_left_hang_their_lamps_on_either_side(self):
        # (685P then 685L, 4.16 m apart: both lamps hung right of the ways, one behind the other as the tram comes;
        # the maintainer, 2026-12-18: side by side, as one fork's P and L)
        # (as 685P's and 685L's stand: 7.65 m and 10.2 m past the first fork, 2.57 m and 3.0 m right)
        first, second, net, g, n = self.close_pair(1, [[507.65, -2.57, 2], [510.2, -3.0, 2]])
        self.assertEqual(n["beside: right and left"], 1)
        self.assertLess(first["lamp"][1], 0)                       # (the right turn's lamp right of the ways)
        self.assertGreater(second["lamp"][1], 0)                   # (the left turn's left of them)
        self.assertLessEqual(abs(first["lamp"][0] - second["lamp"][0]), 2.0)   # (one span across the way in)
        self.assertEqual(first["lampFaces"], [485.0, 0.0])         # (both face the first switch's way in)
        self.assertEqual(second["lampFaces"], first["lampFaces"])
        for r in (first, second):
            self.assertFalse(len(net.tree.query(shapely.Point(*r["lamp"][:2]), predicate="dwithin", distance=cp.LAMP_CLEAR)))

    def test_close_switches_off_the_timetables_track_stay_as_they_hang(self):
        # (a depot's fan: its switches mostly thrown by hand, the maintainer, 2026-12-18; the second's way in, edge 1,
        # no route's)
        first, second, net, g, n = self.close_pair(1, [[507.65, -2.57, 2], [510.2, -3.0, 2]], routed={0, 2})
        self.assertEqual(n["beside"], 0)
        self.assertEqual(n["beside: off the routes"], 1)
        self.assertEqual((first["lamp"], second["lamp"]), ([507.65, -2.57, 2], [510.2, -3.0, 2]))
        # (both ways in on the timetable's track: side by side)
        first, second, net, g, n = self.close_pair(1, [[507.65, -2.57, 2], [510.2, -3.0, 2]], routed={0, 1, 3})
        self.assertEqual(n["beside"], 1)

    def test_with_no_room_left_of_the_ways_l_takes_ps_place_and_p_hangs_farther_right(self):
        # (685P and 685L: the other way's track 3 m left leaves no clear place there)
        first, second, net, g, n = self.close_pair(1, [[507.65, -2.57, 2], [510.2, -3.0, 2]], other_track=3.0)
        self.assertEqual(n["beside: right and left, on the right"], 1)
        self.assertEqual(second["lamp"], [507.65, -2.57, 2])                  # (L where P was)
        self.assertAlmostEqual(first["lamp"][1], -2.57 - cp.LAMP_PAIR, places=2)   # (P a metre farther right)
        self.assertAlmostEqual(first["lamp"][0], 507.65, places=2)
        self.assertEqual(second["lampFaces"], first["lampFaces"])

    def test_close_switches_turning_one_way_hang_side_by_side_the_first_nearer_the_track(self):
        first, second, net, g, n = self.close_pair(-1)
        self.assertEqual(n["beside: one side"], 1)
        self.assertLess(first["lamp"][1], 0)
        self.assertAlmostEqual(second["lamp"][1], first["lamp"][1] - cp.LAMP_PAIR, places=1)
        self.assertAlmostEqual(second["lamp"][0], first["lamp"][0], places=1)
        self.assertEqual(second["lamp"][2], first["lamp"][2])

    def test_a_lamp_moved_off_a_poles_place_holds_on_by_an_arm(self):
        # (both turning right, both on poles: the second a metre farther out, on an arm to the first's)
        first, second, net, g, n = self.close_pair(-1, [[507.65, -2.57, 0], [510.2, -3.0, 0]])
        self.assertEqual(n["beside: one side"], 1)
        self.assertEqual(second["lamp"], [507.65, -3.57, 0])
        self.assertEqual(second["lampArm"], [507.65, -2.57])
        self.assertNotIn("lampArm", first)

    def test_a_lamp_on_a_short_trunk_faces_back_over_the_edge_before(self):
        _, second, net, g, _ = self.close_pair(1)
        # (the second switch's trunk is 5 m long: the point 15 m back lies 10 m up the first's)
        self.assertEqual(cp.face_point(net, cp.passes_of(g), 3), (490.0, 0.0))
        self.assertEqual(cp.face_point(net, cp.passes_of(g), 1), (485.0, 0.0))

    def test_two_switches_never_share_a_place(self):
        recs = [{"id": "switch:1", "trunk": 1}, {"id": "switch:1b", "trunk": 1}]
        self.lamp([(505, -3, 0)], recs)
        self.assertEqual(recs[0]["lamp"][2], 0)
        self.assertEqual(recs[1]["lamp"][2], 2)
        self.assertGreaterEqual(((recs[0]["lamp"][0] - recs[1]["lamp"][0]) ** 2 + (recs[0]["lamp"][1] - recs[1]["lamp"][1]) ** 2) ** 0.5,
                                cp.LAMP_GAP)

    def test_none_in_a_building(self):
        lamp, _ = self.lamp([(505, -3, 0)], buildings=[(503, -6, 507, -2.5)])   # (the pole in a wall)
        self.assertEqual(lamp, [500 + cp.WIRE_PAST[0], -cp.WIRE_SIDE[0], 2])
        # (the track in a hall: no lamp)
        lamp, n = self.lamp([(505, -3, 0)], buildings=[(470, -30, 560, 30)])
        self.assertEqual((lamp, n["hall"]), (None, 1))


class LampNames(unittest.TestCase):
    """A switch's legs named as its lamp shows them, the maintainer's answer too; the signals before it follow (#1252)."""

    def test_names_and_answers(self):
        g = graph()
        net = cp.Net(g)
        # (the switch at (500, 0) from the west: edge 1 on east, edge 2 45 degrees left)
        self.assertEqual(cp.lamp_names(net, 1, [2, 4])[0], {2: "straight", 4: "left"})
        self.assertEqual(cp.lamp_names(net, 1, [2, 4], "sides")[0], {2: "right", 4: "left"})
        self.assertEqual(cp.lamp_names(net, 1, [2, 4], "other")[0], {2: "right", 4: "straight"})
        lamps = {"facts": [(500.5, 0.5, 1.0, 0.0, "sides")], "passes": {1: [2, 4]}}
        self.assertEqual(cp.answered_lamp(lamps, net, 1), "sides")
        lamps["facts"] = [(500.5, 0.5, -1.0, 0.0, "sides")]   # (the way in the other way)
        self.assertIsNone(cp.answered_lamp(lamps, net, 1))


class Numbers(unittest.TestCase):
    """A switch's number: OSM's ref of the switch node at its fork, where the nodes as near agree (#1252)."""

    def test_the_fork_s_ref(self):
        g = graph()
        net = cp.Net(g)

        def num(nodes):
            recs = [{"id": "switch:1", "trunk": 1, "at": [0, 500.0]}]
            n = cp.number_switches(recs, net, nodes)
            return recs[0].get("number"), n
        self.assertEqual(num([(500.5, 0.3, "663"), (520, 0, "664")])[0], "663")
        self.assertEqual(num([(500.5, 0.3, "647.L")])[0], "647L")   # (as the plate and the register write it)
        self.assertEqual(num([(500.5, 0.3, "663"), (501.0, -1.0, "663")])[0], "663")   # (one switch, two ways' nodes)
        got, n = num([(500.5, 0.3, "663"), (501.0, -1.0, "664")])   # (a crossover's two: which is unclear)
        self.assertEqual((got, n["OSM switch nodes alike near with other refs: none taken"]), (None, 1))
        self.assertEqual(num([(507, 0, "663")])[1]["no OSM switch node at the fork"], 1)

    def test_separate_plates_on_one_fork_only_where_confirmed(self):
        from unittest.mock import patch
        a, b = {"at": [0, 500.0]}, {"at": [0, 100.0]}
        facts = [{"at": [500, 0], "heading": 0, "number": "723P", "secondNumber": "723L"}]
        with patch("geo.Frame") as frame:
            frame.return_value.xy.side_effect = lambda x, y: (x, y)
            cp.number_switches([a, b], cp.Net(graph()), [(500, 0, "723.P"), (100, 0, "531.P")], facts=facts)
        self.assertEqual((a["number"], a["secondNumber"]), ("723P", "723L"))
        self.assertEqual(b["number"], "531P")
        self.assertNotIn("secondNumber", b)

    def test_the_register_where_osm_has_none(self):
        import geo

        class Frame:     # (lat, lon a thousandth of the metres)
            def xy(self, la, lo):
                return la * 1000.0, lo * 1000.0
        g = graph()
        recs = [{"id": "switch:1", "trunk": 1, "dir": 1, "at": [0, 500.0]}]
        real = geo.Frame
        geo.Frame = Frame
        try:
            n = cp.number_switches(recs, cp.Net(g), [(500.5, 0.3, None)], facts=[{"at": [0.5, 0.0], "heading": 0.0, "number": "806"}])
        finally:
            geo.Frame = real
        self.assertEqual((recs[0]["number"], n["from the register (data/truth.json switchNumbers)"]), ("806", 1))


class SignalWays(unittest.TestCase):
    """A signal's way out, the opposite track's crossing and the distant signals (#1057; src/game.js _initSignals,
    _initDistantSignals)."""

    @staticmethod
    def bend(r, turn, before=300.0, after=300.0, left=True):
        """A track: `before` m straight east, an arc of radius r turning `turn` rad (left or right), `after` m straight."""
        import math
        pts = [(-before, 0.0), (0.0, 0.0)]
        sg = 1 if left else -1
        n = max(2, int(r * turn / 2))
        for k in range(1, n + 1):
            a = turn * k / n
            pts.append((r * math.sin(a), sg * r * (1 - math.cos(a))))
        x, y = pts[-1]
        pts.append((x + after * math.cos(turn), y + sg * after * math.sin(turn)))
        g = {"build": BUILD, "edges": {"a": [0], "b": [1], "xy": [enc(pts)]}, "passes": [], "nodes": {"xy": [], "kind": []}}
        net = cp.Net(g)
        return net, cp.Walk(net, [(0, 1, 0, net.length[0])], 10, "bend")

    def test_a_distant_signal_before_a_signal_past_a_tight_curve(self):
        import math
        net, w = self.bend(80, math.pi / 2)
        end = 300 + 80 * math.pi / 2           # (the curve ends here)
        placed = [{"s": end + 50, "cross": end + 54}]
        (m,) = cp.signal_ways(w, net, placed, [1]).values()
        self.assertAlmostEqual(m["distant"], end + 50 - 120, places=6)
        # (a gentle curve, 200 m: none)
        net, w = self.bend(200, 0.5)
        (m,) = cp.signal_ways(w, net, [{"s": 300 + 100 + 50, "cross": 300 + 100 + 54}], [1]).values()
        self.assertIsNone(m["distant"])

    def test_the_go_aspect_shows_the_way_the_route_turns(self):
        import math
        for left, want in ((True, "left"), (False, "right")):
            net, w = self.bend(25, math.pi / 2, left=left)
            (m,) = cp.signal_ways(w, net, [{"s": 290, "cross": 296}], [1]).values()
            self.assertEqual(m["goDir"], want)
        (m,) = cp.signal_ways(w, net, [{"s": 100, "cross": 104}], [1]).values()
        self.assertEqual(m["goDir"], "straight")

    def test_the_indicators_blink_for_a_turn_past_a_switch(self):
        import math
        net, w = self.bend(25, math.pi / 2, left=False)
        side, to = cp.turn_at(w, 295)
        self.assertEqual(side, "right")
        self.assertTrue(295 + 25 < to < 295 + 50)    # (80 % of the turn: past the arc's middle, before its end and on)
        self.assertIsNone(cp.turn_at(w, 100))        # (straight on)

    def test_the_opposite_track_is_the_one_trams_run_the_other_way(self):
        g = {"build": BUILD, "edges": {"a": [0, 2], "b": [1, 3], "xy": [enc([(0, 0), (200, 0)]), enc([(200, 3), (0, 3)])]},
             "passes": [], "nodes": {"xy": [], "kind": []}}
        net = cp.Net(g)
        # (double track, each run one way: east on edge 0, west on edge 1 drawn westward; not our own)
        self.assertEqual(cp.back_cross(net, [1, 1], 100, 0, 1, 0), [[1, 100.0]])
        # (edge 1 run against its drawing, east: no opposite track)
        self.assertIsNone(cp.back_cross(net, [1, -1], 100, 0, 1, 0))
        # (edge 0 run both ways: itself as well, nearest first; a route takes the first its back route passes)
        self.assertEqual(cp.back_cross(net, [0, 1], 100, 0, 1, 0), [[0, 100.0], [1, 100.0]])
        self.assertEqual(cp.back_cross(net, [0, 1], 100, 2.5, 1, 0), [[1, 100.0], [0, 100.0]])


class OneHead(unittest.TestCase):
    """#1234: one head an approach. The trunk (edge 0) forks at (500, 0) into the straight track (1) and the turn (2)."""
    G = {"build": BUILD, "edges": {"a": [0, 1, 1], "b": [1, 2, 3], "xy": [enc(e) for e in EDGES[:3]]},
         "passes": [0, 1, 1, 0, 0, 1, 2, 0], "nodes": {"xy": [], "kind": []}}

    def rec(self, node, at, cross, go="straight", walks=1):
        return {"id": f"osm:node/{node}", "dir": 1, "s0": list(at), "at": list(at), "rule": "junctionEdge",
                "cross": list(cross), "goDir": go, "walks": walks}

    def one(self, recs):
        return cp.one_head(recs, self.G, cp.Net(self.G))[0]

    def test_reviewed_leg_overrides_a_bend_and_the_joined_head(self):
        net = cp.Net(self.G)
        lamps = {"facts": [(500, 0, 1, 0, "other")], "passes": cp.passes_of(self.G)}
        w = cp.Walk(net, [(0, 1, 0, 500), (2, 1, 0, 120)])
        head = {"s0": 490, "s": 501, "cross": 502}
        self.assertEqual(cp.signal_ways(w, net, [head], [1] * 3)[0]["goDir"], "left")
        self.assertEqual(cp.signal_ways(w, net, [head], [1] * 3, lamps)[0]["goDir"], "straight")
        heads = [self.rec(21, (1, 9.0), (1, 16.0), walks=3), self.rec(22, (2, 10.0), (2, 20.0), "left")]
        (s,), _ = cp.one_head(heads, self.G, net, lamps)
        self.assertEqual(s["goDir"], "right")
        self.assertEqual(s["ways"][0]["goDir"], "straight")

    def test_heads_on_two_legs_past_a_switch_are_one_before_it(self):
        # (Kobylisy, Patočkova x Milady Horákové: one approach's heads 9 and 10 m past the fork on its two legs)
        (s,) = self.one([self.rec(21, (1, 9.0), (1, 16.0), walks=3), self.rec(22, (2, 10.0), (2, 20.0), "left", 2)])
        self.assertEqual((s["id"], s["at"], s["dir"], s["rule"]), ("osm:node/21", [0, 500 - cp.SWITCH_BEFORE], 1, "beforeSwitch"))
        self.assertEqual(s["ways"], [{"leg": 2 * 2 + 0, "cross": [2, 20.0], "goDir": "left"}])    # (the turn's way)
        self.assertEqual(s["merged"], ["22@2+"])

    def test_a_stop_line_along_a_platform_moves_past_its_stop_sign(self):
        # (#733, Palackého náměstí: the platform ends 0.1 m before the fork, so the joined head came 1.6 m before the sign)
        net = cp.Net(self.G)
        stop = lambda sign, d=1, p0=None: {"id": "U1Z1P", "dir": d, "sign": sign, "p0": p0 or [sign[0], sign[1] - 50 * d]}  # noqa: E731
        (s,) = self.one([self.rec(21, (1, 9.0), (1, 16.0), walks=3), self.rec(22, (2, 10.0), (2, 20.0), "left", 2)])
        self.assertEqual(cp.past_signs([s], [stop([0, 499.9])], net), [("21@0+", "U1Z1P", 1.7)])
        self.assertEqual(s["at"], [0, 500.0])    # (the fork: still before it)
        def moved(at, cross, st, **more):
            r = dict(self.rec(21, at, cross), **more)
            cp.past_signs([r], [st], net)
            return r["at"]
        self.assertEqual(moved((0, 299.6), (0, 299.6), stop([0, 300.0])), [0, 302.0])    # (a clicked head: no crossing of its own)
        self.assertEqual(moved((0, 299.6), (0, 300.5), stop([0, 300.0])), [0, 300.5])    # (no further than the crossing)
        self.assertEqual(moved((0, 5.0), (1, 9.0), stop([0, 10.0], p0=[2, 90.0])), [0, 12.0])    # (a platform from the edge before)
        self.assertEqual(moved((0, 101.5), (0, 80.0), stop([0, 100.0], -1), dir=-1), [0, 98.0])    # (the other way along the edge)
        # (past the sign already, before the platform, the other way, dropped: as they stand)
        for at, more in (((0, 300.0), {}), ((0, 249.0), {}), ((0, 299.0), {"dir": -1}), ((0, 299.0), {"drop": True})):
            self.assertEqual(moved(at, (0, 320.0), stop([0, 300.0]), **more), list(at))
        r = dict(self.rec(21, (0, 340.0), (1, 9.0)), ways=[{"leg": 2, "at": [0, 299.0], "cross": [1, 3.0]}])
        self.assertEqual(cp.past_signs([r], [stop([0, 300.0])], net), [("21@0+", "U1Z1P", 3.0)])
        self.assertEqual((r["at"], r["ways"][0]["at"]), ([0, 340.0], [0, 302.0]))    # (a way's own line)

    def test_a_head_before_a_fork_two_tracks_join_at_stands_for_both(self):
        # (Vinice, #1607: a second track, edge 3, joins at the fork's very node; the head moved before it went onto the
        # first trunk found, and the trams of the other, most of them, passed it at stop with no call)
        g = {"build": BUILD, "edges": {"a": [0, 1, 1, 4], "b": [1, 2, 3, 1], "xy": [enc(e) for e in [*EDGES[:3], [(400, -20), (500, 0)]]]},
             "passes": [0, 1, 1, 0, 0, 1, 2, 0, 3, 1, 1, 0, 3, 1, 2, 0], "nodes": {"xy": [], "kind": []}}
        net = cp.Net(g)
        recs = lambda: [self.rec(21, (1, 9.0), (1, 16.0), walks=3), self.rec(22, (2, 10.0), (2, 20.0), "left", 2)]  # noqa: E731
        L3, b = net.length[3], cp.SWITCH_BEFORE
        walks = [cp.Walk(net, [(3, 1, 0, L3), (1, 1, 0, 100)], trips=40), cp.Walk(net, [(0, 1, 0, 500), (2, 1, 0, 100)], trips=2)]
        uses = cp.trunk_uses(walks)
        self.assertEqual((uses[7], uses[1]), (40, 2))
        (s,), n = cp.one_head(recs(), g, net, None, uses)
        self.assertEqual((s["at"], s["lines"]), ([3, cp.r2(L3 - b)], [[0, 500 - b, 1]]))
        self.assertEqual(n["stop lines on a track that joins at the fork"], 1)
        (s,), _ = cp.one_head(recs(), g, net)    # (no trips known: the first found, the other's line all the same)
        self.assertEqual((s["at"], s["lines"]), ([0, 500 - b], [[3, cp.r2(L3 - b), 1]]))
        # (a joining track with a head of its own keeps to that)
        out, _ = cp.one_head([*recs(), self.rec(23, (0, 495.0), (1, 6.0))], g, net, None, uses)
        self.assertEqual([("lines" in r, r["at"]) for r in out if r["id"].endswith("/21")], [(False, [3, cp.r2(L3 - b)])])
        # (each track's route reads the head, whichever leg it takes: tools/city_placement_check.py, src/placementAlong.js)
        import city_placement_check as cpc
        (s,), _ = cp.one_head(recs(), g, net, None, uses)
        for e, L in ((0, 500), (3, L3)):
            for leg, go in ((1, "straight"), (2, "left")):
                ((_, at, r),) = cpc.walk_signals(cp.Walk(net, [(e, 1, 0, L), (leg, 1, 0, 100)]), [s])
                self.assertEqual((round(L - at, 1), r["goDir"]), (b, go), (e, leg))
        # (and the build knows a tram stands there, by the track that has neither the head's own line nor its s0: the
        # switch's contact keeps clear of it)
        (s,), _ = cp.one_head(recs(), g, net)
        self.assertEqual((s["at"][0], s["s0"][0], s["lines"][0][0]), (0, 1, 3))
        self.assertEqual([round(L3 - x["s"], 1) for x in cp.heads_on(cp.Walk(net, [(3, 1, 0, L3), (2, 1, 0, 100)]), [s])], [b])

    def test_a_route_by_the_other_leg_has_the_head_it_passes(self):
        # (Smíchovské nádraží, #1607: the s0 lies past the fork on one leg)
        import city_placement_check as cpc
        net = cp.Net(self.G)
        s = dict(self.rec(21, (0, 498.3), (1, 5.0)), s0=[1, 5.0], ways=[{"leg": 4, "goDir": "left"}])
        walk = lambda leg, to=100: cp.Walk(net, [(0, 1, 0, 500), (leg, 1, 0, to)])  # noqa: E731
        self.assertEqual([(a, at, r["goDir"]) for a, at, r in cpc.walk_signals(walk(1), [s])], [(505.0, 498.3, "straight")])
        self.assertEqual([(a, at, r["goDir"]) for a, at, r in cpc.walk_signals(walk(2), [s])], [(498.3, 498.3, "left")])
        self.assertEqual(len(cpc.walk_signals(walk(2), [dict(s, ways=[])])), 1)    # (a leg the build lists no way for)
        self.assertEqual(cpc.walk_signals(walk(2), [dict(s, ways=[{"leg": 4, "none": True}])]), [])
        self.assertEqual(cpc.walk_signals(walk(2), [dict(s, drop=True)]), [])
        back = cp.Walk(net, [(2, -1, 100, 0), (0, -1, 500, 0)])
        self.assertEqual(cpc.walk_signals(back, [s]), [])    # (the other way past it)
        # (a leg taken on the next lap is not this pass's)
        lap = cp.Walk(net, [(0, 1, 400, 500), (1, 1, 0, 100), (0, 1, 0, 500), (2, 1, 0, 100)])
        self.assertEqual((cp.ahead(lap, 0, 1, 450), cp.behind(lap, 0, 1, 50)), ([2], [3]))
        # (nor, from an s0 past the fork, one taken after the stop line's next pass)
        out = cp.Walk(net, [(0, 1, 400, 500), (1, 1, 0, 100), (0, 1, 400, 500), (2, 1, 0, 100)])
        self.assertEqual([(cp.r2(a), r["goDir"]) for _, a, r in cpc.walk_signals(out, [s])], [(98.3, "straight")])
        # (the s0 first, by another track, the line 400 m on: that s0 speaks for no pass of it)
        far = cp.Walk(net, [(1, 1, 0, 100), (0, 1, 100, 500), (2, 1, 0, 100)])
        self.assertEqual([(a, r["goDir"]) for _, a, r in cpc.walk_signals(far, [s])], [(498.3, "left")])

    def test_heads_further_past_their_switch_stay(self):
        # (Ohrada from Krejcárek: 21.6 and 23.3 m past, the turn's crossing the opposite track early: two heads)
        recs = [self.rec(21, (1, 23.3), (1, 26.0)), self.rec(22, (2, 21.6), (2, 23.0), "left")]
        self.assertEqual(self.one([dict(r) for r in recs]), recs)
        self.assertEqual(self.one([dict(recs[1])]), [recs[1]])    # (one head past a switch: no other to be)

    def test_a_head_alone_past_a_switch_whose_routes_take_its_other_leg_moves_before_it(self):
        # (Olšanské náměstí toward Flora, #1399: 0.3 m past the fork on the straight leg, the right turn's way by the
        # other leg; the maintainer: its head shows straight and right)
        way = {"leg": 2 * 2 + 0, "cross": [2, 30.0], "goDir": "right"}
        later = {"leg": 99, "at": [1, 0.3], "cross": [1, 9.0]}    # (a route parting further on, its stop line past the fork)
        (s,) = self.one([dict(self.rec(21, (1, 0.3), (1, 12.0)), ways=[dict(way, at=[0, 499.5]), dict(later)])])
        self.assertEqual((s["at"], s["dir"], s["rule"]), ([0, 500 - cp.SWITCH_BEFORE], 1, "beforeSwitch"))
        self.assertEqual((s["ways"], s["goDir"], "merged" in s), ([dict(way, at=[0, 499.5]), {"leg": 99, "cross": [1, 9.0]}],
                                                                 "straight", False))
        # (with the switch's lamp answered, each way as the lamp names it: here the bend is the straight way, #1415)
        lamps = {"facts": [(500, 0, 1, 0, "other")], "passes": cp.passes_of(self.G)}
        (s,), _ = cp.one_head([dict(self.rec(21, (1, 0.3), (1, 12.0)), ways=[dict(way), dict(later)])], self.G,
                              cp.Net(self.G), lamps)
        self.assertEqual((s["goDir"], s["ways"][0]["goDir"], "goDir" in s["ways"][1]), ("right", "straight", False))
        # (its routes parting further on only, or none, or past SWITCH_PAST: it stays)
        for r in (dict(self.rec(21, (1, 0.3), (1, 12.0)), ways=[{"leg": 99, "goDir": "left"}]),
                  self.rec(21, (1, 0.3), (1, 12.0)),
                  dict(self.rec(21, (1, cp.SWITCH_PAST + 1), (1, 30.0)), ways=[dict(way)])):
            self.assertEqual(self.one([dict(r)])[0]["at"], r["at"])

    def test_a_head_past_a_switch_joins_the_one_on_its_trunk(self):
        (s,) = self.one([self.rec(21, (0, 490.0), (1, 6.0)), self.rec(22, (2, 15.8), (2, 20.0), "left")])
        self.assertEqual((s["at"], s["rule"]), ([0, 490.0], "junctionEdge"))
        self.assertEqual(s["ways"], [{"leg": 4, "cross": [2, 20.0], "goDir": "left"}])

    def test_the_heads_the_maintainer_clicked_stand_for_osms(self):
        # (tramHeadPlaces, #1234: a head 10 m before the switch, 3 m right of the trunk, and one 20 m along the straight
        # leg: the one before signals for both branches, the leg's for its own (the maintainer, 2026-12-12); OSM's
        # signal 99 is gone from both; a walk passing none of the heads, shown or clicked, keeps it)
        fact = {"id": "approach-x", "near": [500.0, 0.0], "toward": [1.0, 0.0], "nodes": [99],
                "poles": [[490.0, -3.0], [520.0, -3.0]], "stops": [[510.0, 0.0, 1.0, 0.0]]}
        net = cp.Net(self.G)
        (a,) = cp.approach_heads([fact], net, lambda xs, ys: (xs, ys))
        self.assertEqual(a["heads"], [(0, 490 - cp.PLACED_AHEAD, 1, [490.0, -3.0]), (1, 20 - cp.PLACED_AHEAD, 1, [520.0, -3.0])])
        straight = cp.Walk(net, [(0, 1, 0, 500), (1, 1, 0, 500)])
        turn = cp.Walk(net, [(0, 1, 0, 500), (2, 1, 0, 100 * 2 ** 0.5)])
        passes = cp.passes_of(self.G)
        sig, keep, _ = cp.placed_approaches(straight, [(495.0, 99, None), (60.0, 7, None)], set(), [a], passes)
        self.assertEqual((sorted(sig), keep), ([(60.0, 7, None), (490 - cp.PLACED_AHEAD, 99, "placed"),
                                                (500 + 20 - cp.PLACED_AHEAD, 99, "placed")], {99}))
        sig, _, _ = cp.placed_approaches(turn, [(495.0, 99, None)], set(), [a], passes)
        self.assertEqual(sig, [(490 - cp.PLACED_AHEAD, 99, "placed")])
        other = cp.Walk(net, [(1, 1, 0, 500)])    # (a walk starting at the switch passes the straight leg's head)
        self.assertEqual(cp.placed_approaches(other, [(200.0, 99, None)], set(), [a], passes)[0], [(14.5, 99, "placed")])
        away = cp.Walk(net, [(2, 1, 30, 100 * 2 ** 0.5)])    # (on the turn past where its trams were shown a head)
        self.assertEqual(cp.placed_approaches(away, [(50.0, 99, None)], set(), [a], passes)[0], [(50.0, 99, None)])
        # (a signal the walk's rules stand inside the answered place is none: the walk's span, 10 m before the first
        # head, shown or clicked, to 20 m past the last)
        _, _, spans = cp.placed_approaches(straight, [], set(), [a], passes)
        self.assertEqual(spans, [(490 - cp.PLACED_AHEAD - 10, 520 - cp.PLACED_AHEAD + 20, "approach-x")])
        placed = [{"s": 500.0}, {"s": 540.0}, {"s": 514.5, "placed": True}]
        self.assertEqual(cp.answered_places(placed, spans), 1)
        self.assertEqual([d.get("rule") for d in placed], ["answeredPlace", None, None])
        self.assertEqual([d.get("approach") for d in placed], ["approach-x", None, None])    # (a line's signal there
        #                                                          takes the answer's head: src/cityLists.js)
        # (the OSM signals it drops are kept, dropped at their place: answered_signals; one a node, edge and way, none
        # whose key the merged records have)
        gone = []
        cp.placed_approaches(straight, [(495.0, 99, None), (60.0, 7, None)], set(), [a], passes, gone=gone)
        self.assertEqual(gone, [(495.0, 99, "approach-x")])
        (key, rec), = cp.answered_signals(straight, gone, [])
        self.assertEqual((rec["id"], rec["at"], rec["rule"], rec["drop"], rec["approach"]),
                         ("osm:node/99", [0, 495.0], "answeredPlace", True, "approach-x"))
        signals = [{"id": "osm:node/99", "at": [0, 484.5], "dir": 1}]
        far = dict(rec, at=[1, 5.0])
        self.assertEqual(cp.add_answered(signals, [(key, rec), (key, far), (key, far)]), 1)
        self.assertEqual([r["at"] for r in signals], [[0, 484.5], [1, 5.0]])

    def test_a_head_by_the_fork_stops_trams_before_it_on_every_branch(self):
        # (Ohrada from Krejcárek: the head 2 m past the fork, beside the straight leg; its stop line 3.5 m before the
        # fork on the trunk, which the turn's trams pass too)
        net, passes = cp.Net(self.G), cp.passes_of(self.G)
        fact = {"id": "approach-y", "near": [500.0, 0.0], "toward": [1.0, 0.0], "nodes": [99], "poles": [[502.0, -3.0]],
                "stops": []}
        (a,) = cp.approach_heads([fact], net, lambda xs, ys: (xs, ys), None, passes)
        self.assertEqual(a["heads"], [(0, 500 + 2 - cp.PLACED_AHEAD, 1, [502.0, -3.0])])
        turn = cp.Walk(net, [(0, 1, 0, 500), (2, 1, 0, 100 * 2 ** 0.5)])
        self.assertEqual(cp.placed_approaches(turn, [], set(), [a], passes)[0], [(502 - cp.PLACED_AHEAD, 99, "placed")])
        self.assertEqual(cp.stop_before(net, passes, 1, 2.0, 1, 5.5), [(0, 496.5, 1)])
        self.assertEqual(cp.stop_before(net, passes, 1, 20.0, 1, 5.5), [(1, 14.5, 1)])

    def test_a_stop_line_just_past_the_fork_stands_before_it(self):
        # (Výtoň under the railway bridge, #1487: the head 6.1 m past the fork put its line 0.6 m past, on one branch, and
        # the other branch's trams passed a head at stop for good: it is before the fork, for both. A line 2 m past is its
        # branch's own, as before)
        net, passes = cp.Net(self.G), cp.passes_of(self.G)
        ways = {"straight": [(0, 1, 0, 500), (1, 1, 0, 500)], "turn": [(0, 1, 0, 500), (2, 1, 0, 100 * 2 ** 0.5)]}
        def lines(past):
            fact = {"id": "approach-z", "near": [500.0, 0.0], "toward": [1.0, 0.0], "nodes": [99],
                    "poles": [[500.0 + past + cp.PLACED_AHEAD, -3.0]], "stops": []}
            (a,) = cp.approach_heads([fact], net, lambda xs, ys: (xs, ys), None, passes)
            return {k: [round(s, 2) for s, *_ in cp.placed_approaches(cp.Walk(net, w), [], set(), [a], passes)[0]] for k, w in ways.items()}
        before = [500 - cp.SWITCH_BEFORE]
        self.assertEqual(lines(0.6), {"straight": before, "turn": before})
        self.assertEqual(lines(2.0), {"straight": [502.0], "turn": []})

    def test_one_signal_drawn_in_one_place_is_drawn_once(self):
        # (Flora from Olšanské náměstí, #1399: one OSM node's records on two tracks that meet where its stop lines stand;
        # another signal's there too)
        E = [[(0, 0), (500, 0)], [(0, 0.1), (500, 0.1)], [(0, 6), (500, 6)]]
        G = {"build": BUILD, "edges": {"a": [0, 2, 4], "b": [1, 3, 5], "xy": [enc(e) for e in E]}, "passes": [],
             "nodes": {"xy": [], "kind": []}}
        recs = [self.rec(21, (0, 100.0), (0, 110.0)), self.rec(21, (1, 100.2), (1, 110.0), walks=5),
                self.rec(21, (2, 100.0), (2, 110.0)), self.rec(22, (0, 100.0), (0, 110.0)),
                dict(self.rec(21, (0, 100.0), (0, 90.0)), dir=-1)]
        self.assertEqual(cp.one_place(recs, cp.Net(G)), 2)
        self.assertEqual([r.get("shownBy") for r in recs], ["21@1+", None, None, "21@1+", None])
        # (the maintainer's clicked pole is where it is drawn: two records on one pole, one drawn)
        recs = [dict(self.rec(23, (0, 100.0), (0, 110.0)), approach="a", pole=[300.0, -3.0]),
                dict(self.rec(23, (2, 300.0), (2, 310.0)), approach="a", pole=[300.0, -3.0])]
        self.assertEqual((cp.one_place(recs, cp.Net(G)), recs[1].get("shownBy")), (1, "23@0+"))

    def test_two_heads_at_one_stop_line_are_one(self):
        # (Bílá labuť: one OSM node's two records 0 m apart, each with its own junction on a leg)
        (s,) = self.one([self.rec(21, (0, 450.0), (1, 10.0), walks=13), self.rec(21, (0, 450.5), (2, 10.0), "left", 10)])
        self.assertEqual((s["at"], s["walks"]), ([0, 450.0], 13))
        self.assertEqual(s["ways"], [{"leg": 4, "cross": [2, 10.0], "goDir": "left"}])


class ClearStop(unittest.TestCase):
    """#1234, the maintainer's notes on the answers: a stop line stays before its head and before another track's
    clearance. The trunk (0) forks at (500, 0) into the straight track (1) and the turn (2); a track (3) crosses the
    straight one at x 560; another (4) runs beside the trunk and the straight one, 3 m left."""
    E = [[(0, 0), (500, 0)], [(500, 0), (1000, 0)], [(500, 0), (600, 100)], [(560, -50), (560, 50)], [(0, 3), (1000, 3)]]
    G = {"build": BUILD, "edges": {"a": [0, 1, 1, 4, 6], "b": [1, 2, 3, 5, 7], "xy": [enc(e) for e in E]},
         "passes": [0, 1, 1, 0, 0, 1, 2, 0], "nodes": {"xy": [], "kind": []}}

    def setUp(self):
        self.net, self.passes = cp.Net(self.G), cp.passes_of(self.G)
        self.straight = cp.Walk(self.net, [(0, 1, 0, 500), (1, 1, 0, 500)])
        self.beside = cp.Walk(self.net, [(4, 1, 0, 1000)])

    def test_a_stop_line_stands_clear_of_a_track_it_crosses(self):
        mine = cp.own_tracks(self.straight, self.passes)
        self.assertEqual(mine, {0, 1, 2})    # (its own, and its switch's other leg)
        # (2 m past the crossing: back to where the crossing track is FOUL m off; the track beside, 3 m off, is clear)
        self.assertEqual(cp.clear_stop(self.straight, 562.0, self.net, mine), (560 - cp.FOUL, True))
        self.assertEqual(cp.clear_stop(self.straight, 540.0, self.net, mine), (540.0, True))
        self.assertEqual(cp.clear_stop(self.straight, 502.0, self.net, mine), (502.0, True))    # (the turn's leg)
        self.assertEqual(cp.clear_stop(self.straight, 562.0, self.net, mine, foul=100.0), (562.0, False))    # (none clear)

    def test_the_whole_waiting_tram_stands_clear(self):
        # (Palmovka, Hradčanská: a stop line clear at the front with the tram's body over a track crossed behind it)
        mine = cp.own_tracks(self.straight, self.passes)
        self.assertEqual(cp.clear_stop(self.straight, 585.0, self.net, mine, body=0.0), (585.0, True))
        self.assertEqual(cp.clear_stop(self.straight, 585.0, self.net, mine), (560 - cp.FOUL, True))

    def test_a_stop_line_moved_back_onto_the_one_before_is_that_ones(self):
        # (Lihovar: the far side's signalled zebra 30 m back to 8 m past the maintainer's head before the junction)
        near = [{"s": 540.0, "placed": True}, {"s": 585.0, "rule": "junctionEdge"}]
        cp.clear_signals(self.straight, near, self.net, self.passes)
        self.assertEqual([(d["s"], d.get("drop"), d["rule"]) for d in near[1:]], [(585.0, True, "heldBefore")])
        far = [{"s": 500.0, "placed": True}, {"s": 585.0, "rule": "junctionEdge"}]
        cp.clear_signals(self.straight, far, self.net, self.passes)
        self.assertEqual([(d["s"], d.get("drop")) for d in far[1:]], [(560 - cp.FOUL, None)])

    def test_only_a_track_crossing_the_walks_is_in_the_way(self):
        # (A: the walk; B: the other track of a double track 3 m beside it that turns across it at x 603; C: a track
        # merging into the walk at x 500 (Albertov, Bílá labuť, Náměstí Míru: "merging tracks need no stop line", the
        # maintainer, 2026-12-12); D: an interlaced track 0.3 m beside it (Flora in Jičínská))
        E = [[(0, 0), (500, 0)], [(500, 0), (1000, 0)], [(0, 3), (600, 3), (640, -37)], [(400, -100), (500, 0)],
             [(450, 0.3), (700, 0.3)]]
        G = {"build": BUILD, "edges": {"a": [0, 1, 3, 5, 6], "b": [1, 2, 4, 1, 7], "xy": [enc(e) for e in E]},
             "passes": [0, 1, 1, 0, 3, 1, 1, 0], "nodes": {"xy": [], "kind": []}}
        net, passes = cp.Net(G), cp.passes_of(G)
        w = cp.Walk(net, [(0, 1, 0, 500), (1, 1, 0, 500)])
        self.assertEqual(cp.switched(w, passes), {0, 1, 3})
        mine = cp.own_tracks(w, passes) | cp.switched(w, passes)
        self.assertEqual(cp.clear_stop(w, 590.0, net, mine), (590.0, True))    # (B and D alongside: clear)
        s, ok = cp.clear_stop(w, 610.0, net, mine)    # (past B's crossing: back before it)
        self.assertTrue(ok and s < 600.0, s)
        self.assertEqual(cp.clear_stop(w, 520.0, net, mine), (520.0, True))    # (C merges: not in the way)
        s, ok = cp.clear_stop(w, 520.0, net, cp.own_tracks(w, passes))    # (C counted: its pair waits before it)
        self.assertTrue(ok and s < 496.5, s)

    def test_two_heads_placed_one_after_the_other_both_stand(self):
        # (Ohrada's straight head 21 m past the one for both branches: the line's rules join them into one junction's)
        sig = [(100.0, 1, "placed"), (121.0, 2, "placed"), (10.0, 3, "placed")]
        raw = cp.pl.raw_signals(sig, 500.0, {1, 2})
        self.assertEqual([r["s"] for r in raw], [100.0])
        self.assertEqual([(r["s"], r["ids"], r["placed"]) for r in cp.own_heads(raw, sig, 500.0)],
                         [(100.0, [1, 2], True), (121.0, [2], True)])    # (not one within SIGNAL_END of the walk's start)

    def test_an_answer_with_no_head_and_one_head_for_two_tracks(self):
        xy = lambda xs, ys: (xs, ys)    # noqa: E731
        old = [[534.5, 0.0, 1.0, 0.0], [534.5, 3.0, 1.0, 0.0]]
        none = {"id": "approach-n", "near": [0, 0], "toward": [1.0, 0.0], "nodes": [99], "heads": [], "stops": old,
                "none": True}
        (a,) = cp.approach_heads([none], self.net, xy)
        sig, keep, _ = cp.placed_approaches(self.straight, [(534.0, 99, None)], set(), [a], self.passes, self.net)
        self.assertEqual((sig, keep), ([], set()))
        common = {"id": "approach-c", "near": [0, 0], "toward": [1.0, 0.0], "nodes": [99], "heads": [], "stops": old,
                  "poles": [[540.0, -3.0]]}
        (a,) = cp.approach_heads([common], self.net, xy)
        self.assertEqual(cp.placed_approaches(self.beside, [(534.0, 99, None)], set(), [a], self.passes, self.net)[0], [])
        (a,) = cp.approach_heads([{**common, "common": True}], self.net, xy)
        # (the turn crosses the track beside at x 503: a pair waiting at 534.5 would stand over it, so it waits before)
        self.assertEqual(cp.placed_approaches(self.beside, [(534.0, 99, None)], set(), [a], self.passes, self.net)[0],
                         [(498.0, 99, "placed")])
        # (drawn once: by the record on the right, the way trams go)
        recs = [{"id": "osm:node/99", "dir": 1, "at": [4, 534.5], "rule": "placedHead"},
                {"id": "osm:node/99", "dir": 1, "at": [1, 34.5], "rule": "placedHead"}]
        self.assertEqual(cp.mark_approaches(recs, [a], self.net), 2)
        self.assertEqual([r.get("shownBy") for r in recs], ["99@1+", None])
        self.assertEqual(recs[0]["pole"], [540.0, -3.0])

    def test_a_placed_head_stands_on_its_own_heads_pole_not_the_nearest(self):
        # (Milady Horákové past Hradčanská, #1234: two heads clicked where the tracks part, the turn's on the island
        # 1.8 m from the straight track's stop line, the straight one's 8.4 m on; each record gets the pole of the head
        # whose stop line it is, one moved back from it too; one with none of its own the nearest)
        a = {"id": "approach-f", "nodes": {77}, "heads": [(1, 30.0, 1, [538.0, -2.5]), (2, 5.0, 1, [531.0, 1.5])],
             "old": [], "toward": (1.0, 0.0), "common": False, "none": False, "once": None, "moved": [], "stuck": 0}
        recs = [{"id": "osm:node/77", "dir": 1, "at": [1, 30.0], "rule": "placedHead"},
                {"id": "osm:node/77", "dir": 1, "at": [1, 22.0], "rule": "placedHead"},
                {"id": "osm:node/77", "dir": 1, "at": [2, 5.0], "rule": "placedHead"},
                {"id": "osm:node/77", "dir": 1, "at": [1, 40.0], "rule": "placedHead"}]
        self.assertEqual(cp.mark_approaches(recs, [a], self.net), 4)
        self.assertEqual([r["pole"] for r in recs], [[538.0, -2.5], [538.0, -2.5], [531.0, 1.5], [538.0, -2.5]])


class ToSignals(unittest.TestCase):
    """#1035: a line set at its junction's edge past the survey's own signal goes back to it (to_signals)."""
    G = {"build": BUILD, "edges": {"a": [0], "b": [1], "xy": [enc([(0, 0), (500, 0)])]}, "passes": [0, 1],
         "nodes": {"xy": [], "kind": []}}

    def run_on(self, signals, placed, feet=()):
        net = cp.Net(self.G)
        feats = {"groups": [{"kind": "signal", "id": [f"dtmp:{i}" for i in range(len(signals))],
                             "xy": [v for q in signals for v in q]}]}
        w = cp.Walk(net, [(0, 1, 0, 500)])
        cp.to_signals(w, placed, cp.signal_points(feats, net), feet)
        return [(round(d["s"], 1), d["rule"]) for d in placed]

    def test_a_line_past_its_signal_goes_before_it(self):
        edge = lambda s, rule="junctionEdge": [{"s": s, "rule": rule}]  # noqa: E731
        self.assertEqual(self.run_on([(200, -3)], edge(208.0)), [(196.0, "surveySignal")])
        self.assertEqual(self.run_on([(200, -3)], edge(208.0, "afterJunction")), [(196.0, "surveySignal")])
        # (either side of a zebra: the first of the two)
        self.assertEqual(self.run_on([(200, -3), (204, -2)], edge(214.0)), [(196.0, "surveySignal")])

    def test_a_signal_level_with_the_line_decides_alike_on_every_walk(self):
        # (osm:node/26395974: the signal lay 0 to 2 cm either side of the line, by the route: one head had two lines 4 m apart)
        for s in (199.98, 200.0, 200.02):
            self.assertEqual(self.run_on([(200, -3)], [{"s": s, "rule": "junctionEdge"}]), [(196.0, "surveySignal")])
        self.assertEqual(self.run_on([(200, -3)], [{"s": 199.0, "rule": "junctionEdge"}]), [(199.0, "junctionEdge")])

    def test_a_line_stays_where_the_rule_does_not_hold(self):
        stays = lambda *a, **k: self.assertEqual(self.run_on(*a, **k), [(208.0, "junctionEdge")])  # noqa: E731
        line = lambda: [{"s": 208.0, "rule": "junctionEdge"}]  # noqa: E731
        stays([(200, -3), (213, -3)], line())    # (a signal of its own past it)
        stays([(200, 3)], line())     # (left of the track: the other way's)
        stays([(200, -1)], line())    # (on the track)
        stays([(180, -3)], line())    # (too far before it)
        stays([(200, -3)], line(), feet=[214.0])    # (a footway's crossing: the head stands there)
        self.assertEqual(self.run_on([(200, -3)], [{"s": 208.0, "rule": "tramHead"}]), [(208.0, "tramHead")])

    def test_not_onto_the_signal_of_the_head_before_it(self):
        got = self.run_on([(200, -3)], [{"s": 195.0, "rule": "placedHead"}, {"s": 210.0, "rule": "junctionEdge"}])
        self.assertEqual(got, [(195.0, "placedHead"), (210.0, "junctionEdge")])

    def test_not_back_past_a_facing_switch(self):
        # (1040160447 by Královka: before the fork it would hold the trams straight on too, which have their own head)
        G = {"build": BUILD, "edges": {"a": [0, 1, 1], "b": [1, 2, 3],
                                       "xy": [enc([(0, 0), (200, 0)]), enc([(200, 0), (400, 0)]), enc([(200, 0), (390, 60)])]},
             "passes": [0, 1, 1, 0, 0, 1, 2, 0], "nodes": {"xy": [], "kind": []}}
        net = cp.Net(G)
        feats = {"groups": [{"kind": "signal", "id": ["dtmp:1"], "xy": [203, -3]}]}
        for passes, want in ((cp.passes_of(G), (208.0, "junctionEdge")), ({}, (199.0, "surveySignal"))):
            placed = [{"s": 208.0, "rule": "junctionEdge"}]
            cp.to_signals(cp.Walk(net, [(0, 1, 0, 200), (1, 1, 0, 200)]), placed, cp.signal_points(feats, net), (), passes)
            self.assertEqual((round(placed[0]["s"], 1), placed[0]["rule"]), want)

    def test_a_footways_crossing_is_one_whatever_its_tag(self):
        net = cp.Net(self.G)
        node = lambda i, x, tag: {"type": "node", "id": i, "lat": 0.0, "lon": float(x), "tags": {"railway": tag}}  # noqa: E731
        way = lambda i, x, n, hw: {"type": "way", "id": i, "tags": {"highway": hw}, "nodes": [n],  # noqa: E731
                                   "geometry": [{"lat": -20.0, "lon": float(x)}, {"lat": 20.0, "lon": float(x)}]}
        ins = cp.inputs(net, [node(1, 100, "tram_level_crossing"), node(2, 200, "tram_level_crossing"),
                              node(3, 300, "tram_crossing")], [], set(), [way(11, 200, 2, "residential"), way(10, 100, 1, "footway")],
                        lambda g: [(q["lon"], q["lat"]) for q in g])
        self.assertEqual({p["id"]: p["foot"] for p in ins["points"]}, {1: True, 2: False, 3: True})


class Check(unittest.TestCase):
    def test_match_pairs_nearest_first(self):
        self.assertEqual(cc.match([10, 20], [19.5, 11, 40], 2), ([(1, 0), (0, 1)], [], [2]))


class Overhead(unittest.TestCase):
    def test_the_supports_spans_and_the_surveyed_shelters_from_the_feature_layer(self):
        # (a pole carrying two spans, a rosette, a pole with no edge, a shelter and one too narrow to be one)
        import features
        recs = [{"id": "catenary_pole:ti:1", "kind": "catenary_pole", "x": 1.234, "y": 2.0, "mount": "ground", "source": "dtm-ti-wms",
                 "edge": 3, "span": 10.004, "side": 1, "lat": 3.333, "also": [[4, 20.0, -1, 5.0]]},
                {"id": "wall_rosette:rule:1", "kind": "wall_rosette", "x": 5.0, "y": 6.0, "mount": "wall", "source": "rule:placement",
                 "edge": 3, "span": 10.0, "side": -1, "lat": 7.0},
                {"id": "catenary_pole:x", "kind": "catenary_pole", "x": 9.0, "y": 9.0, "mount": "ground", "source": "truth"},
                {"id": "shelter:1", "kind": "shelter", "x": 7.0, "y": 8.0, "mount": "ground", "source": "zps", "length": 4.0, "width": 1.6},
                {"id": "shelter:2", "kind": "shelter", "x": 9.0, "y": 8.0, "mount": "ground", "source": "zps", "length": 4.0, "width": 1.0}]
        supports, shelters, by = cp.overhead({"groups": features.pack(recs)})
        self.assertEqual(sorted(supports), sorted([[1.23, 2.0, 0, [[3, 10.0, 1, 3.33], [4, 20.0, -1, 5.0]]], [5.0, 6.0, 1, [[3, 10.0, -1, 7.0]]]]))
        self.assertEqual(shelters, [[7.0, 8.0]])
        self.assertEqual(dict(by), {"dtm-ti-wms": 1, "rule:placement": 1})
        self.assertEqual(cp.overhead(None), ([], [], {}))

    def test_a_junctions_rope_is_a_span_over_each_wire_it_holds(self):
        import features
        rope = {"id": "catenary_rope:w:0", "kind": "catenary_rope", "x": 0.0, "y": 0.0, "mount": "air", "source": "truth", "web": "w",
                "line": [0.0, 5.0, 0.0, -7.0], "ends": ["catenary_pole:ti:1", 0], "tied": ["pole", "knot"], "holds": [[3, 10.0, 5.0, 1], [4, 20.0, 8.0, -1]]}
        supports, _, by = cp.overhead({"groups": features.pack([rope, {**rope, "id": "catenary_rope:w:1", "holds": []}])})
        self.assertEqual(supports, [[0.0, 5.0, 0, [[3, 10.0, 1, 5.0], [4, 20.0, -1, 8.0]]], [0.0, -7.0, cp.IN_AIR, [[3, 10.0, -1, 7.0], [4, 20.0, 1, 4.0]]]])
        self.assertEqual(dict(by), {"truth": 1})


if __name__ == "__main__":
    unittest.main()
