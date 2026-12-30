# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's road and footway graphs (tools/street_graph.py, #16): python -P -E tools/test_street_graph.py.

Made-up OSM ways in metres: a street along x with a side street, a tram track across both, a footway with its crossing
over the street, and a dual carriageway's junction; the graphs, their shared crossings, the junctions and the stop
places checked against what the rules say."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_graph as sg  # noqa: E402

TRACK = 9000    # the OSM node where the street crosses the tram way


def graph_of(lines):
    """A track graph dict of straight lines [((x0, y0), (x1, y1))] in m (tools/track_graph.py's columns)."""
    xy, a, b = [], [], []
    for i, ((x0, y0), (x1, y1)) in enumerate(lines):
        xy.append([round(x0 * 1000), round(y0 * 1000), round((x1 - x0) * 1000), round((y1 - y0) * 1000)])
        a.append(2 * i)
        b.append(2 * i + 1)
    return {"build": "test", "edges": {"a": a, "b": b, "xy": xy}}


class Rules(unittest.TestCase):
    def test_a_way_under_the_street_by_its_floor_alone(self):
        # (#1244: the metro's vestibules, no tunnel or layer on them: their walkers stood on the street)
        for tags in ({"highway": "corridor", "indoor": "yes", "level": "-1"}, {"highway": "footway", "level": "-2"},
                     {"highway": "steps", "level": "-1;0"}, {"highway": "elevator", "level": "-2-7"},
                     {"highway": "footway", "level": "-1", "tunnel": "building_passage"},
                     {"highway": "service", "service": "parking_aisle", "level": "-1"}):
            self.assertEqual(sg.level(tags), -1, tags)
        for tags in ({"highway": "steps", "level": "-0.5;0"}, {"highway": "footway", "level": "0"}, {"highway": "footway", "level": "0;1"},
                     {"highway": "footway", "footway": "sidewalk", "level": "-1"}, {"highway": "service", "level": "-1", "name": "Angolská"},
                     {"highway": "footway", "level": "street"}, {"highway": "footway"}, {"highway": "footway", "tunnel": "building_passage"}):
            self.assertEqual(sg.level(tags), 0, tags)
        self.assertEqual(sg.level({"highway": "footway", "level": "-1", "layer": "1"}), 1)   # (OSM's layer first)

    def test_lanes_oneway_and_walking(self):
        self.assertEqual(sg.lanes({"highway": "primary", "lanes": "4"}, 1), [2, 2])
        self.assertEqual(sg.lanes({"highway": "primary", "lanes": "3", "lanes:forward": "2"}, -1), [1, 2])
        self.assertEqual(sg.lanes({"highway": "primary", "lanes": "2", "oneway": "yes"}, 1), [2, 0])
        self.assertEqual(sg.oneway({"highway": "residential", "oneway": "-1"}), -1)
        self.assertEqual(sg.walked({"highway": "footway"}), 0)
        self.assertEqual(sg.walked({"highway": "secondary", "sidewalk": "both"}), 1)
        self.assertEqual(sg.walked({"highway": "residential"}), 2)
        self.assertIsNone(sg.walked({"highway": "secondary", "sidewalk": "separate"}))
        self.assertIsNone(sg.walked({"highway": "trunk", "sidewalk": "both"}))
        self.assertIsNone(sg.walked({"highway": "footway", "access": "private"}))
        self.assertEqual(sg.walked({"highway": "footway", "access": "private", "foot": "permissive"}), 0)
        # (a bus street closed to cars is a road the buses drive)
        self.assertEqual(sg.psv({"highway": "service", "access": "no", "psv": "yes"}), 1)
        self.assertEqual(sg.psv({"highway": "service", "access": "no"}), 0)

    def test_side_tags_before_the_carriageway_fallback(self):
        for left in (None, "no", "none", "separate", "yes"):
            for right in (None, "no", "none", "separate", "yes"):
                with self.subTest(left=left, right=right):
                    tags = {"highway": "residential"}
                    if left:
                        tags["sidewalk:left"] = left
                    if right:
                        tags["sidewalk:right"] = right
                    expected = 1 if "yes" in (left, right) else None if left and right else 2
                    self.assertEqual(sg.walked(tags), expected)
                    self.assertEqual(sg.survey_street(tags), expected is not None)

        # A more specific side over the whole street, with the other side's answer kept.
        for tags, expected in [({"sidewalk": "both", "sidewalk:left": "separate"}, 1),
                               ({"sidewalk:both": "yes", "sidewalk:right": "no"}, 1),
                               ({"sidewalk": "separate", "sidewalk:right": "yes"}, 1),
                               ({"sidewalk": "both", "sidewalk:left": "no", "sidewalk:right": "separate"}, None)]:
            tags["highway"] = "residential"
            self.assertEqual(sg.walked(tags), expected)
            self.assertEqual(sg.survey_street(tags), expected is not None)

    def test_the_bicycles_flags_on_a_road(self):
        self.assertEqual(sg.road_bike({"highway": "secondary"}), (1, [0, 0], 0))
        self.assertEqual(sg.road_bike({"highway": "secondary", "cycleway:right": "lane"}), (1, [1, 0], 0))
        self.assertEqual(sg.road_bike({"highway": "primary", "cycleway:both": "share_busway"}), (1, [3, 3], 0))
        self.assertEqual(sg.road_bike({"highway": "tertiary", "cycleway:right": "soft_lane"}), (1, [6, 0], 0))
        # (a one-way street open to bikes both ways, its contraflow lane on the left; and against the way's own run)
        self.assertEqual(sg.road_bike({"highway": "residential", "oneway": "yes", "oneway:bicycle": "no",
                                       "cycleway:left": "lane"}), (1, [0, 1], 1))
        self.assertEqual(sg.road_bike({"highway": "residential", "oneway": "yes", "cycleway": "opposite_lane"}),
                         (1, [0, 5], 1))
        self.assertEqual(sg.road_bike({"highway": "residential", "oneway": "-1", "cycleway:right": "lane"}),
                         (1, [0, 1], 0))
        self.assertEqual(sg.road_bike({"highway": "trunk", "motorroad": "yes"})[0], 0)
        self.assertEqual(sg.road_bike({"highway": "motorway"})[0], 0)
        self.assertEqual(sg.road_bike({"highway": "service", "access": "no", "bicycle": "yes"})[0], 1)

    def test_the_bicycles_flags_on_a_footway(self):
        self.assertEqual(sg.foot_bike({"highway": "cycleway"}, 0), (0, 2, 0))
        self.assertEqual(sg.foot_bike({"highway": "cycleway", "foot": "designated", "segregated": "yes"}, 0), (1, 2, 1))
        self.assertEqual(sg.foot_bike({"highway": "footway"}, 0), (1, 0, 0))
        self.assertEqual(sg.foot_bike({"highway": "footway", "bicycle": "yes", "segregated": "no"}, 0), (1, 1, 2))
        self.assertEqual(sg.foot_bike({"highway": "path"}, 0), (1, 1, 0))
        self.assertEqual(sg.foot_bike({"highway": "steps"}, 0), (1, 0, 0))
        self.assertEqual(sg.foot_bike({"highway": "residential"}, 2, (1, [0, 0], 0)), (1, 1, 0))
        # (a cycleway closed to walkers is in the footway graph for the bikes, its `walk` 0)
        self.assertEqual(sg.walked({"highway": "cycleway"}), 0)
        self.assertEqual(sg.walked({"highway": "cycleway", "foot": "no"}), 0)
        self.assertIsNone(sg.walked({"highway": "footway", "foot": "no"}))

    def test_control_from_the_crossing_tags(self):
        self.assertEqual(sg.control({"crossing": "traffic_signals"}), "signals")
        self.assertEqual(sg.control({"crossing": "uncontrolled"}), "zebra")
        self.assertEqual(sg.control({"crossing:markings": "zebra"}), "zebra")
        self.assertEqual(sg.control({"crossing": "unmarked"}), "none")
        self.assertEqual(sg.control({}), "unknown")


class Graphs(unittest.TestCase):
    def setUp(self):
        # the street y=0 from x 0 to 200 (OSM nodes 1..5; 3 at x 100 the side street's, 4 at x 140 a crossing, 5 the
        # signal at x 180 facing forward), the side street up from node 3 (nodes 3, 6), the tram way across the street
        # at x 60 (node TRACK on both), a footway crossing the street at node 4 (nodes 7, 4, 8)
        P = {1: (0, 0), TRACK: (60, 0), 3: (100, 0), 4: (140, 0), 5: (180, 0), 10: (200, 0), 6: (100, 80),
             7: (140, -10), 8: (140, 10), 11: (200, -60), 12: (200, 60)}
        way = lambda wid, ids, tags: (wid, [P[i] for i in ids], ids, tags)  # noqa: E731
        self.ways = [way(100, [1, TRACK, 3, 4, 5, 10], {"highway": "secondary", "lanes": "2", "sidewalk": "both"}),
                     way(101, [3, 6], {"highway": "residential"}),
                     way(102, [7, 4, 8], {"highway": "footway", "footway": "crossing", "crossing": "uncontrolled"}),
                     way(103, [11, 10, 12], {"highway": "tertiary"})]
        self.tagged = {4: {"highway": "crossing", "crossing": "uncontrolled"},
                       5: {"highway": "traffic_signals", "traffic_signals:direction": "forward"},
                       TRACK: {"railway": "tram_crossing"}}
        self.g = graph_of([((60, -50), (60, 50)), ((120, 3), (125, 200))])
        self.res = sg.build(self.ways, {TRACK}, self.tagged, self.g, log=lambda *a: None)

    def test_one_crossing_record_for_trams_cars_and_walkers(self):
        R, F = self.res["roads"], self.res["foot"]
        level = [c for c in self.res["crossings"] if c["kind"] == "level"]
        self.assertEqual(len(level), 1)
        (c,) = level
        # (OSM's node on the tram way is its identity; the street is walked along its sidewalks, so the footway graph
        # has the same node: one record, on all three graphs)
        self.assertEqual(c["id"], TRACK)
        self.assertEqual(c["track"], [0, 50000])
        self.assertEqual(R.nodes[c["road"]]["id"], TRACK)
        self.assertEqual(F.nodes[c["foot"]]["id"], TRACK)
        self.assertEqual(R.nodes[c["road"]]["n"], 2)    # (the street split there)

    def test_a_footway_over_the_road_is_a_place_on_the_road_and_a_node_on_the_footways(self):
        (c,) = [c for c in self.res["crossings"] if c["kind"] == "road"]
        R, F = self.res["roads"], self.res["foot"]
        self.assertEqual((c["id"], c["control"]), (4, "zebra"))
        e = R.edges[c["road"][0]]
        self.assertEqual(e["way"], 100)
        self.assertEqual(F.nodes[c["foot"]]["id"], 4)
        self.assertGreaterEqual(F.nodes[c["foot"]]["n"], 3)   # (the crossing way split at the street's node)

    def test_a_side_street_ending_on_the_track_touches_it(self):
        # (the second track runs along the street 0.5 m from node 3, where the side street ends: no crossing, a touch;
        # the street running along it touches nothing)
        g = graph_of([((60, -50), (60, 50)), ((50, -0.5), (150, -0.5))])
        res = sg.build(self.ways[1:2], set(), {}, g, log=lambda *a: None)
        touch = [c for c in res["crossings"] if c.get("touch")]
        self.assertEqual([(c["id"], c["track"][0]) for c in touch], [(3, 1)])
        res = sg.build([(100, [(100, 0), (200, 0)], [3, 10], {"highway": "secondary"})], set(), {}, g, log=lambda *a: None)
        self.assertEqual([c for c in res["crossings"] if c.get("touch")], [])

    def test_the_approaches_stop_at_the_mapped_signal_or_before_the_zebra(self):
        R = self.res["roads"]
        app = {(R.edges[a["edge"]]["way"], a["dir"], R.nodes[R.edges[a["edge"]]["b" if a["dir"] > 0 else "a"]]["id"]): a
               for a in self.res["approaches"]}
        # (into node 10 from the west: the signal at x 180 faces forward, the way's own direction; the edge runs from
        # node 3 at x 100, so its stop line is 80 m along it)
        a = app[(100, 1, 10)]
        self.assertEqual((a["src"], a["kind"], a["sig"], round(a["stop"], 1)), ("osm", "signals", 5, 80.0))
        # (into node 3 from the east: no stop line mapped; the zebra at x 140, 40 m before the node, within STOP_REACH:
        # the stop line ZEBRA_CLEAR m before its node, the way the car comes)
        a = app[(100, -1, 3)]
        self.assertEqual((a["src"], round(a["stop"], 1)), ("zebra", round(40 + sg.ZEBRA_CLEAR, 1)))
        # (into node 3 up the side street from the north: nothing on it; the junction's edge, a minor street's 13 m
        # before the node)
        b = app[(101, -1, 3)]
        self.assertEqual((b["src"], round(b["stop"], 1), "stopEdge" in b), ("edge", sg.EDGE_AT["minor"], False))
        self.assertEqual(a["lanes"], 1)

    def test_the_stop_line_back_along_the_street_and_at_the_junctions_edge(self):
        # (a street into the crossroads at node 20 (x 0), split by OSM into ways at x -6 (node 21) and x -30 (node 22):
        # a zebra at x -10 on the second way, a signal at x -45 on the third (past STOP_REACH); a crossing way over the
        # cross street at y 9 tagged a zebra, with no node on it; its south arm 16 m long from another junction)
        P = {20: (0, 0), 21: (-6, 0), 22: (-30, 0), 23: (-60, 0), 24: (-10, 0), 25: (-45, 0), 26: (0, 60),
             27: (0, -16), 28: (8, -16), 29: (-8, -16), 30: (0, -40), 31: (-4, 9), 32: (4, 9), 33: (-4, 6), 34: (4, 6)}
        way = lambda wid, ids, tags: (wid, [P[i] for i in ids], ids, tags)  # noqa: E731
        ways = [way(200, [20, 21], {"highway": "secondary"}), way(201, [21, 24, 22], {"highway": "secondary"}),
                way(202, [22, 25, 23], {"highway": "secondary"}), way(203, [20, 26], {"highway": "residential"}),
                way(204, [20, 27], {"highway": "secondary"}), way(205, [29, 27, 28], {"highway": "residential"}),
                way(206, [27, 30], {"highway": "residential"}),
                way(207, [31, 32], {"highway": "footway", "footway": "crossing", "crossing": "marked"}),
                way(208, [33, 34], {"highway": "footway", "footway": "crossing", "crossing": "marked", "bridge": "yes",
                                    "layer": "1"})]    # (a footbridge's, 6 m before the node: not the street's)
        tagged = {24: {"highway": "crossing", "crossing": "zebra"}, 25: {"highway": "traffic_signals"},
                  20: {"highway": "traffic_signals"}}    # (OSM's way of saying the crossroads has lights)
        res = sg.build(ways, set(), tagged, graph_of([((500, 0), (600, 0))]), log=lambda *a: None)
        R = res["roads"]
        app = {(R.edges[a["edge"]]["way"], a["dir"]): a for a in res["approaches"]
               if R.nodes[R.edges[a["edge"]]["b" if a["dir"] > 0 else "a"]]["id"] == 20}

        def before(a):    # (m before node 20, the stop line's edge)
            ei, d = a.get("stopEdge") or (a["edge"], a["dir"])
            x, y = sg.point_at(R.edges[ei], a["stop"])
            return round(math.hypot(x, y), 1), R.edges[ei]["way"]
        # (from the west: nothing on the last way; the zebra 10 m back on the way before it, the line CLEAR before it)
        a = app[(200, -1)]
        self.assertEqual((a["src"], before(a)), ("zebra", (round(10 + sg.ZEBRA_CLEAR, 1), 201)))
        # (from the north: the crossing way 9 m before the node, tagged on the way only)
        a = app[(203, -1)]
        self.assertEqual((a["src"], before(a)), ("zebra", (round(9 + sg.ZEBRA_CLEAR, 1), 203)))
        # (from the south: 16 m of street from another junction, as long as a main road's 16 m: CLEAR from its start)
        a = app[(204, -1)]
        self.assertEqual((a["src"], before(a)), ("edge", (14.5, 204)))
        # (the signal on the crossroads' node is no stop line: each approach's line is its rule's, the junction signalled)
        self.assertEqual({(a["kind"], a["sig"]) for a in app.values()}, {("signals", 20)})
        self.assertEqual([j for j in res["junctions"] if len(j) > 1], [])    # (the crossing way splits nothing)

    def test_a_dual_carriageways_nodes_are_one_junction(self):
        P = {1: (0, 0), 2: (100, 0), 3: (100, 12), 4: (0, 12), 5: (200, 0), 6: (200, 12), 7: (100, -80), 8: (100, 90)}
        way = lambda wid, ids, tags: (wid, [P[i] for i in ids], ids, tags)  # noqa: E731
        one = {"highway": "primary", "oneway": "yes"}
        ways = [way(1, [1, 2, 5], one), way(2, [6, 3, 4], one), way(3, [7, 2, 3, 8], {"highway": "secondary"})]
        res = sg.build(ways, set(), {}, graph_of([((500, 500), (600, 500))]), log=lambda *a: None)
        R = res["roads"]
        (j,) = [v for v in res["junctions"] if len(v) > 1]
        self.assertEqual(sorted(R.nodes[i]["id"] for i in j), [2, 3])
        # (the 12 m piece of the side street between the carriageways is inside it: no approach by it)
        self.assertFalse(any(R.edges[a["edge"]]["length"] < 13 for a in res["approaches"]))
        # (a crossing mapped on that piece: a car may stop there, so two junctions; the maintainer's word joins them)
        mid = {9: (100, 6)}
        ways2 = [way(1, [1, 2, 5], one), way(2, [6, 3, 4], one),
                 (3, [P[7], P[2], mid[9], P[3], P[8]], [7, 2, 9, 3, 8], {"highway": "secondary"})]
        tagged = {9: {"highway": "crossing", "crossing": "uncontrolled"}}
        res = sg.build(ways2, set(), tagged, graph_of([((500, 500), (600, 500))]), log=lambda *a: None)
        self.assertEqual([v for v in res["junctions"] if len(v) > 1], [])
        res = sg.build(ways2, set(), tagged, graph_of([((500, 500), (600, 500))]), log=lambda *a: None,
                       junction_facts={(2, 3): True})
        (j,) = [v for v in res["junctions"] if len(v) > 1]
        self.assertEqual(sorted(res["roads"].nodes[i]["id"] for i in j), [2, 3])
        self.assertFalse(any(a.get("inner") for a in res["approaches"]))
        # (one junction, but cars wait on the piece before node 3 (#16's answers): an approach of its own junction)
        res = sg.build(ways2, set(), tagged, graph_of([((500, 500), (600, 500))]), log=lambda *a: None,
                       junction_facts={(2, 3): True}, junction_stops={(2, 3): 3})
        R = res["roads"]
        (a,) = [a for a in res["approaches"] if a.get("inner")]
        e = R.edges[a["edge"]]
        self.assertEqual((round(e["length"]), R.nodes[e["b"] if a["dir"] > 0 else e["a"]]["id"]), (12, 3))
        self.assertEqual(a["junction"], next(k for k, v in enumerate(res["junctions"]) if len(v) > 1))


class OverTunnels(unittest.TestCase):
    """A way over a track's tunnel (#449): two tracks along y in a cutting at x 100 and 110, in a tunnel from y 5 to 45;
    a one-way street of three lanes along y 25 over them, untagged as Prague's are, and a sidewalk beside it."""
    ROAD = (1, [(0, 25), (300, 25)], [1, 2], {"highway": "primary_link", "lanes": "3", "oneway": "yes"})
    WALK = (2, [(0, 32), (300, 32)], [3, 4], {"highway": "footway", "footway": "sidewalk"})
    OVER = {1: [("over", (105, 25))]}

    def built(self, ways=None, kinds="tube", decks=(), facts=None, tram_nodes=(), tagged=None, structures=True):
        g = graph_of([((100, 0), (100, 100)), ((110, 0), (110, 100))])
        st = {"tunnels": [[[5, 45]], [[5, 45]]], "tunnel_kinds": [[kinds], [kinds]]}
        return sg.build(ways or [self.ROAD, self.WALK], dict(tram_nodes), tagged or {}, g, log=lambda *a: None,
                        structures=st if structures else None, decks=decks, tunnel_facts=facts)

    def met(self, ways, **kw):
        """[(OSM node, track)] of the level crossings and touches."""
        return [(c["id"], c["track"][0]) for c in self.built(ways, **kw)["crossings"]]

    @staticmethod
    def level1(G):
        return [(e["way"], round(e["s0"]), round(e["s0"] + e["length"])) for e in G.edges if e["level"] == 1]

    def test_no_crossing_over_a_tunnel_and_the_way_stays_on_the_ground_there(self):
        self.assertEqual(sorted(c["kind"] for c in self.built(structures=False)["crossings"]), ["level"] * 2 + ["tram"] * 2)
        res = self.built()
        self.assertEqual(res["crossings"], [])
        self.assertEqual((len(res["roads"].edges), len(res["foot"].edges)), (1, 1))    # (no node there either)
        self.assertEqual(self.level1(res["roads"]) + self.level1(res["foot"]), [])
        self.assertEqual([(o["way"], o["on"], o["track"], o["by"]) for o in res["over"]],
                         [(1, "road", [0, 25000], "ground"), (1, "road", [1, 25000], "ground"),
                          (2, "foot", [0, 32000], "ground"), (2, "foot", [1, 32000], "ground")])

    def test_on_the_surveys_deck_the_edges_are_a_bridges(self):
        import shapely
        # (the deck from x 90 to 130, its pavement a second area of it on to x 140; another deck far along the street)
        decks = [shapely.box(90, 20, 130, 40), shapely.box(130, 20, 140, 40), shapely.box(200, 20, 220, 40)]
        res = self.built(decks=decks)
        self.assertEqual(res["crossings"], [])
        self.assertEqual(self.level1(res["roads"]), [(1, 85, 145)])    # (ABUT m past each end)
        self.assertEqual((self.level1(res["foot"]), len(res["foot"].edges)), ([], 1))    # (tile_network over_decks)
        self.assertEqual({o["by"] for o in res["over"]}, {"deck"})
        self.assertEqual([round(e["length"]) for e in res["roads"].edges], [85, 60, 155])

    def test_a_short_rest_of_the_way_is_the_decks_too_but_one_only_at_a_merge(self):
        import shapely
        decks = [shapely.box(90, 20, 120, 60)]
        two = (1, [(0, 25), (145, 25)], [1, 2], {"highway": "primary", "lanes": "2", "oneway": "yes"})
        ramp = (3, [(0, 45), (120, 40), (145, 25)], [3, 4, 2], {"highway": "primary_link", "lanes": "1", "oneway": "yes"})
        on = (4, [(145, 25), (300, 25)], [2, 5], {"highway": "primary", "lanes": "3", "oneway": "yes"})
        res = self.built([ramp, two, on], decks=decks)
        # (20 m from the deck's span to the merge: the street of two lanes runs on to it, the ramp comes down before it)
        self.assertEqual([q[:2] + (q[2] >= 145,) for q in self.level1(res["roads"])], [(3, 85, False), (1, 85, True)])

    def test_a_fact_puts_it_on_a_deck_the_survey_lacks_or_in_the_tunnel(self):
        res = self.built(facts=self.OVER)
        self.assertEqual(self.level1(res["roads"]), [(1, 91, 119)])    # (CUT m either side of the tracks, and ABUT)
        self.assertEqual(self.level1(res["foot"]), [])
        self.assertEqual([o["by"] for o in res["over"]], ["fact"] * 2 + ["ground"] * 2)
        res = self.built(facts={1: [("through", (105, 25))]})
        self.assertEqual([(c["kind"], c["track"]) for c in res["crossings"]], [("level", [0, 25000]), ("level", [1, 25000])])

    def test_not_in_a_hall_nor_outside_the_tunnel_nor_where_osm_joins_the_two(self):
        self.assertEqual(len(self.built(kinds="hall")["crossings"]), 4)
        out = (3, [(0, 60), (300, 60)], [5, 6], {"highway": "residential"})
        self.assertEqual([c["kind"] for c in self.built([out])["crossings"]], ["level"] * 2)
        met = (4, [(0, 25), (100, 25), (300, 25)], [7, TRACK, 8], {"highway": "residential"})
        self.assertEqual(self.met([met], tram_nodes={TRACK: True}), [(TRACK, 0)])
        # (the node of a tram way in no tunnel, a street's tracks over it: it says nothing of the tunnel's)
        self.assertEqual(self.met([met], tram_nodes={TRACK: False}), [])

    def test_a_fact_is_said_before_the_shared_node_and_only_at_its_place(self):
        # (a street with a node of the tunnel's tram way at the first track; it comes back over both at y 40)
        way = (5, [(0, 15), (100, 15), (200, 15), (200, 40), (0, 40)], [7, TRACK, 8, 9, 10], {"highway": "residential"})
        nodes = {TRACK: True}
        self.assertEqual(self.met([way], tram_nodes=nodes), [(TRACK, 0)])
        self.assertEqual(self.met([way], tram_nodes=nodes, facts={5: [("over", (105, 15))]}), [])
        res = self.built([way], facts={5: [("through", (105, 40))]})
        self.assertEqual(sorted(c["track"] for c in res["crossings"]), [[0, 40000], [1, 40000]])
        self.assertEqual(sorted(o["track"] for o in res["over"] if o["on"] == "road"), [[0, 15000], [1, 15000]])
        both = {5: [("through", (105, 40)), ("over", (105, 15))]}
        self.assertEqual(len(self.built([way], tram_nodes=nodes, facts=both)["crossings"]), 2)
        log = []
        g = graph_of([((100, 0), (100, 100))])
        sg.build([way], {}, {}, g, log=log.append, tunnel_facts={5: [("over", (105, 80))]})
        self.assertEqual(sum("WARNING" in q and "way 5" in q for q in log), 1)

    def test_a_fact_holds_where_no_tunnel_is_known(self):
        # (a run the samples missed, or a hall read wrong: the fact takes the crossing away and gives the deck)
        for kw in ({"structures": False}, {"kinds": "hall"}):
            res = self.built([self.ROAD], facts=self.OVER, **kw)
            self.assertEqual(res["crossings"], [], kw)
            self.assertEqual(self.level1(res["roads"]), [(1, 91, 119)], kw)

    def test_a_way_tagged_a_tunnel_meets_the_track_only_on_evidence(self):
        tags = {"highway": "service", "tunnel": "yes", "layer": "-1"}
        way = (5, [(0, 25), (100, 25), (300, 25)], [7, TRACK, 8], tags)
        self.assertEqual(self.met([way]), [])    # (a tunnel under the tram's or over it: no word of its meeting it)
        self.assertEqual(self.met([way], tram_nodes={TRACK: False}), [])
        self.assertEqual(self.met([way], tram_nodes={TRACK: True}), [(TRACK, 0)])
        res = self.built([way], facts={5: [("through", (105, 25))]})
        self.assertEqual([c["track"] for c in res["crossings"]], [[0, 25000], [1, 25000]])
        self.assertEqual({e["level"] for e in res["roads"].edges}, {-1})
        self.assertEqual(res["over"], [])

    def test_a_street_ending_over_the_tunnel_touches_no_track(self):
        # (0.5 m short of the track: the same decision as across it)
        end = (5, [(0, 25), (99.5, 25)], [9, 10], {"highway": "service"})
        self.assertEqual(self.met([end], structures=False), [(10, 0)])
        res = self.built([end])
        self.assertEqual(res["crossings"], [])
        self.assertEqual([(o["way"], o["track"], o["by"], o["touch"]) for o in res["over"]], [(5, [0, 25000], "ground", 1)])
        self.assertEqual(self.met([end], facts={5: [("through", (100, 25))]}), [(10, 0)])
        self.assertEqual(self.met([end], facts={5: [("through", (100, 45))]}), [])
        self.assertEqual(self.met([end], tram_nodes={10: True}), [(10, 0)])
        self.assertEqual(self.met([end], tram_nodes={10: True}, facts={5: [("over", (100, 25))]}), [])
        self.assertEqual(self.met([end], structures=False, facts={5: [("over", (100, 25))]}), [])
        low = (*end[:3], {**end[3], "tunnel": "yes"})
        self.assertEqual(self.met([low]), [])
        self.assertEqual(self.met([low], facts={5: [("through", (100, 25))]}), [(10, 0)])
        self.assertEqual(self.met([low], tram_nodes={10: True}), [(10, 0)])

    def test_a_zebra_over_the_lifted_street_stays_a_crossing_of_it(self):
        zebra = (6, [(105, 18), (105, 32)], [11, 12], {"highway": "footway", "footway": "crossing", "crossing": "marked"})
        way = (1, [(0, 25), (130, 25), (300, 25)], [1, 13, 2], self.ROAD[3])
        side = (7, [(130, 25), (130, 90)], [13, 14], {"highway": "residential"})
        for facts in (None, self.OVER):
            res = self.built([way, side, zebra], facts=facts)
            (a,) = [a for a in res["approaches"] if a["dir"] > 0 and res["roads"].edges[a["edge"]]["way"] == 1]
            self.assertEqual(a["src"], "zebra", facts)

    def test_the_recorded_facts_are_read(self):
        self.assertEqual(sg.tunnel_facts()[121249695], [("over", (1088.0, -335.0))])


class Sidewalks(unittest.TestCase):
    """The survey's sidewalks along the streets: an untagged street walked on them, one whose sidewalk OSM maps as its
    own way, one whose sidewalks are `separate`, one OSM tags a sidewalk on one side of."""

    def test_separate_sidewalk_beside_the_tracks(self):
        # Dukelských hrdinů, #1376. A residential street with a separate sidewalk and none on the left.
        # The road stays open to bikes. The independent sidewalk stays walkable. Even a survey strip cannot
        # put walkers back on this road. On the next street a side OSM leaves open takes the survey's sidewalk.
        import shapely
        road = {"highway": "residential", "oneway": "yes", "sidewalk:left": "no", "sidewalk:right": "separate"}
        ways = [(440154126, [(0, 0), (80, 0)], [1, 2], road),
                (560581914, [(0, -8), (80, -8)], [3, 4], {"highway": "footway", "footway": "sidewalk"}),
                (3, [(0, 50), (80, 50)], [5, 6], {"highway": "residential", "sidewalk:left": "no"})]
        survey = [shapely.box(0, y - 6, 80, y - 3) for y in (0, 50)]
        res = sg.build(ways, set(), {}, graph_of([((500, 500), (600, 500))]), log=lambda *a: None, survey=survey)
        roads = {e["way"]: e for e in res["roads"].edges}
        foot = {e["way"]: e for e in res["foot"].edges}
        self.assertEqual(roads[440154126]["bike"], 1)
        self.assertNotIn(440154126, foot)
        self.assertEqual((foot[560581914]["on"], foot[560581914]["walk"], foot[560581914]["bike"]), (0, 1, 0))
        self.assertEqual(foot[3]["on"], 3)
        self.assertEqual([set(side) for side in foot[3]["side"]], [{0}, {400}])

    def test_the_survey_gives_the_streets_their_sidewalks(self):
        import shapely
        box = shapely.box
        P = {1: (0, 0), 2: (100, 0), 3: (0, 100), 4: (100, 100), 5: (0, 200), 6: (100, 200), 7: (0, 300),
             8: (100, 300), 9: (0, 104), 10: (100, 104)}
        way = lambda wid, ids, tags: (wid, [P[i] for i in ids], ids, tags)  # noqa: E731
        ways = [way(1, [1, 2], {"highway": "residential"}),
                way(2, [3, 4], {"highway": "residential"}),
                way(3, [9, 10], {"highway": "footway"}),    # (street 2's left sidewalk, mapped as its own way)
                way(4, [5, 6], {"highway": "secondary", "sidewalk": "separate"}),
                way(5, [7, 8], {"highway": "secondary", "sidewalk": "right"})]
        # (a sidewalk 3-6 m out on the left of each street; on the right of the last one too, 2-5 m out)
        survey = [box(0, y + 3, 100, y + 6) for y in (0, 100, 200, 300)] + [box(0, 295, 100, 298)]
        res = sg.build(ways, set(), {}, graph_of([((500, 500), (600, 500))]), log=lambda *a: None, survey=survey)
        on = {e["way"]: (e["on"], e["side"]) for e in res["foot"].edges}
        # (street 1: none tagged, walked on the survey's sidewalk, its left 3 m out and 1 m into it; none on the right)
        self.assertEqual(on[1][0], 3)
        self.assertEqual(set(on[1][1][0]), {400})
        self.assertEqual(set(on[1][1][1]), {0})
        self.assertEqual(len(on[1][1][0]), 35)    # (every 3 m from a to 99 m, and at b)
        # (street 2: OSM's footway runs on its sidewalk: that is the sidewalk; the street stays walked on the carriageway)
        self.assertEqual(on[2], (2, None))
        self.assertNotIn(4, on)    # (sidewalks separate: OSM's own ways, the street not walked)
        # (street 5: OSM tags its right sidewalk; the survey places it there, and leaves the left alone)
        self.assertEqual(on[5][0], 1)
        self.assertEqual((set(on[5][1][0]), set(on[5][1][1])), ({0}, {300}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
