# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/catenary.py: the overhead line's supports by the game's rule, in the build (#14).

    python -P -E tools/test_catenary.py

On a made-up straight line running east (the route's left is north): a pole at the kerb past the carriageway, a
rosette on a facade at the kerb or just behind the sidewalk, a pole at a retaining wall's foot, a pole on a bridge's
parapet, a bracket arm in place of a long span, the spans' spacing by the curve's radius, and the records.
"""
import math
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catenary as C  # noqa: E402


def line(roads=(), buildings=(), spans=(), curv=0, length=200):
    """A straight double track along y 0 and y -3 (our route on y 0, running east), length m."""
    n = length + 1
    return {"path": [[0, 0], [length, 0]], "pathExt": {"before": [], "after": []},
            "tracks": [{"p": [[0, 0], [length, 0]]}, {"p": [[0, -3], [length, -3]]}],
            "roads": list(roads), "buildings": [{"p": b} for b in buildings], "spans": list(spans),
            "curvature": {"unit": 1e-9, "path": [curv] * n}}


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


class Rule(unittest.TestCase):
    def test_a_pole_at_the_kerb_past_the_carriageway(self):
        # (a 12.6 m carriageway down the tracks, widened 3.2 m for them as the page widens it: its edge 7.6 m out, the pole
        # 0.45 m past the first free 0.4 m step beyond it, on both sides)
        r = C.Rule(line(roads=[{"p": [[0, 0], [200, 0]], "w": 12.6}]))
        wall, lat, x, y = r.anchor(50, 1)
        self.assertFalse(wall)
        self.assertAlmostEqual(lat, 7.6 + 0.45, places=6)
        self.assertAlmostEqual(y, lat, places=6)
        self.assertAlmostEqual(r.anchor(50, -1)[1], 7.6 + 0.45, places=6)

    def test_a_facade_at_the_kerb_or_just_behind_it_carries_a_rosette(self):
        r = C.Rule(line(buildings=[box(0, 3.5, 200, 20)]))
        wall, lat, x, y = r.anchor(50, 1)
        self.assertTrue(wall)
        self.assertAlmostEqual(lat, 3.6 - 0.1, places=6)  # (met at 3.6 m: the facade 3.5 m out)
        r = C.Rule(line(buildings=[box(0, 6.5, 200, 20)]))
        wall, lat, x, y = r.anchor(50, 1)  # (a free kerb at 2.4 m; the facade within 5.5 m behind it)
        self.assertTrue(wall)
        self.assertAlmostEqual(y, 6.4 + 0.4, places=6)

    def test_a_retaining_wall_and_a_bridge(self):
        r = C.Rule(line(roads=[{"p": [[0, 0], [200, 0]], "w": 8}]), walls=[{"p": [[0, 5], [200, 5]]}])  # (the street to 5.3 m)
        wall, lat, _, _ = r.anchor(50, 1)
        self.assertEqual(wall, False)
        self.assertAlmostEqual(lat, 4.8 - 0.5, places=6)  # (the wall's 0.8 m band met at 4.8 m: the pole at its foot)
        r = C.Rule(line(spans=[[40, 60]]))
        self.assertEqual(r.anchor(50, 1)[:2], (False, 8.4))
        self.assertEqual(r.anchor(70, 1)[1], 2.4 + 0.45)  # (past the bridge and its 4 m: the kerb again)

    def test_a_far_anchor_gives_way_to_a_bracket_arm(self):
        # north: a 30 m square (no anchor before a building at 16 m: none); south: the kerb close by
        r = C.Rule(line(roads=[{"p": [[0, 10], [200, 10]], "w": 18}]))
        sup = r.supports()
        sides = {(s, side) for s, side, _ in sup}
        self.assertTrue(sup)
        self.assertTrue(all(side == -1 for _, side in sides))  # (one pole south carries an arm over both tracks)

    def test_spans_closer_on_curves(self):
        self.assertEqual(C.Rule(line()).stations()[:3], [8, 33, 58])  # (straight: every 25 m, the surveyed spans' median, #277)
        tight = C.Rule(line(curv=int(1 / 40 / 1e-9)))  # (a 40 m radius: every 12 m)
        self.assertEqual(tight.stations()[:3], [8, 20, 32])

    def test_the_records(self):
        recs = C.records(line(roads=[{"p": [[0, 0], [200, 0]], "w": 12.6}]))
        self.assertEqual({o["kind"] for o in recs}, {"catenary_pole"})
        o = recs[0]
        self.assertEqual((o["source"], o["mount"], o["span"], o["side"], o["lat"]), ("rule:placement", "ground", 8, 1, 8.05))
        self.assertTrue(o["id"].startswith("catenary_pole:rule:"))
        self.assertEqual(len({o["id"] for o in recs}), len(recs))

    def test_a_support_carrying_two_spans_is_one_record(self):
        # (two spans anchored at one place: line 9's route over the city graph had three, and the feature layer refuses
        # two records with one id)
        class Two:
            def __init__(self, line, walls):
                pass

            def supports(self):
                return [(8.0, 1, (False, 8.05, 0.0, 8.05)), (20.0, 1, (False, 8.05, 0.0, 8.05)),
                        (20.0, -1, (False, 8.05, 12.0, -8.05))]
        saved, C.Rule = C.Rule, Two
        try:
            recs = C.records(line())
        finally:
            C.Rule = saved
        self.assertEqual(len(recs), 2)
        self.assertEqual((recs[0]["span"], recs[0]["also"]), (8.0, [[20.0, 1, 8.05]]))
        self.assertNotIn("also", recs[1])

    def test_the_page_widens_the_streets_the_tracks_run_down(self):
        roads = [{"p": [[0, -1.5], [200, -1.5]], "w": 8}, {"p": [[0, 40], [200, 40]], "w": 8}, {"p": [[0, 0], [200, 0]], "w": 4}]
        self.assertEqual(C.widen_tram_streets(roads, line()["tracks"]), [8 + 6.4, 8, 4])  # (double track down the first)

    def test_javascripts_rounding(self):
        self.assertEqual([C._round(v) for v in (0.5, 1.5, 2.5, -0.5)], [1, 2, 3, 0])


def graph(*edges):
    """A city graph of (node a, node b, [points])."""
    xy = []
    for _, _, ps in edges:
        flat = [int(ps[0][0] * 1000), int(ps[0][1] * 1000)]
        for p, q in zip(ps, ps[1:]):
            flat += [int((q[0] - p[0]) * 1000), int((q[1] - p[1]) * 1000)]
        xy.append(flat)
    length = [int(1000 * sum(((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5 for p, q in zip(ps, ps[1:]))) for _, _, ps in edges]
    return {"edges": {"a": [e[0] for e in edges], "b": [e[1] for e in edges], "xy": xy, "length": length}}


def flat(g):
    return {"K": 1e9, "step": 1, "curvature": [[0] * (n // 1000 + 1) for n in g["edges"]["length"]]}


class City(unittest.TestCase):
    """The rule along the city graph's edges (#973)."""

    Y = ((0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (200, 0)]), (1, 3, [(100, 0), (200, 20), (240, 28)]))

    def runs(self, edges):
        return C.runs([e[0] for e in edges], [e[1] for e in edges], [e[2] for e in edges])

    def test_a_turnouts_stem_goes_on_into_its_straighter_leg(self):
        # (the leg that turns off is the longest edge and is looked at first: it still does not take the stem)
        self.assertEqual(self.runs(self.Y), [[(2, False)], [(0, False), (1, False)]])
        drawn_back = (self.Y[0], (2, 1, [(200, 0), (100, 0)]), self.Y[2])
        self.assertEqual(self.runs(drawn_back), [[(2, False)], [(0, False), (1, True)]])
        # a sharp corner between two edges is the end of both runs; a loop edge is a run of its own
        corner = ((0, 1, [(0, 0), (100, 0)]), (1, 2, [(100, 0), (100, 90)]), (2, 2, [(100, 90), (130, 120), (70, 120), (100, 90)]))
        self.assertEqual(sorted(self.runs(corner)), [[(0, False)], [(1, False)], [(2, False)]])

    def test_a_pair_of_tracks_hangs_from_one_set_of_supports(self):
        g = graph((0, 1, [(0, 0), (200, 0)]), (2, 3, [(200, -3), (0, -3)]))
        recs = C.city_records(g, flat(g), [{"p": [[0, 0], [200, 0]], "w": 12.6}])
        self.assertEqual({o["edge"] for o in recs}, {0})  # (the other track's stations lie beside the first's)
        self.assertEqual(sorted({o["span"] for o in recs}), [8, 33, 58, 83, 108, 133, 158, 183])
        self.assertEqual(len(recs), 16)
        self.assertEqual({(o["side"], o["lat"], o["y"] > 0) for o in recs}, {(1, 8.05, True), (-1, 8.05, False)})
        # a third track 10 m further is not beside them: it carries its own
        g = graph((0, 1, [(0, 0), (200, 0)]), (2, 3, [(200, -3), (0, -3)]), (4, 5, [(0, -13), (200, -13)]))
        self.assertEqual({o["edge"] for o in C.city_records(g, flat(g), [])}, {0, 2})

    def test_a_record_names_its_edge_and_the_span_along_it(self):
        # (the second edge is drawn against the run: a facade north of the track, the run's left, is on that edge's right)
        g = graph((0, 1, [(0, 0), (100, 0)]), (2, 1, [(200, 0), (100, 0)]))
        recs = C.city_records(g, flat(g), [], [{"p": box(0, 3.5, 190, 20)}])
        at = {(o["edge"], o["span"]): o for o in recs if o["kind"] == "wall_rosette"}
        self.assertEqual(sorted(at), [(0, 8), (0, 33), (0, 58), (0, 83), (1, 17), (1, 42), (1, 67), (1, 92)])  # (the run's 108 m: 92
                                                                                                                # from that edge's start)
        self.assertEqual({o["side"] for (e, _), o in at.items() if e == 0}, {1})
        self.assertEqual({o["side"] for (e, _), o in at.items() if e == 1}, {-1})
        self.assertTrue(all(o["y"] > 0 for o in at.values()))
        self.assertEqual(len({o["id"] for o in recs}), len(recs))

    def test_a_bridge_of_an_edge_drawn_against_the_run(self):
        g = graph((0, 1, [(0, 0), (100, 0)]), (2, 1, [(200, 0), (100, 0)]))
        recs = C.city_records(g, flat(g), [], spans=[[], [[20, 70]]])  # (the run's 130 to 180 m)
        # (in a tunnel of its own the rule stands none: the wire hangs from the roof, #1152)
        free = C.city_records(g, flat(g), [])
        tube = C.city_records(g, flat(g), [], tubes=[[[40, 90]]] + [[] for _ in g["edges"]["a"][1:]])
        self.assertTrue(any(o["edge"] == 0 and 40 <= o["span"] <= 90 for o in free))
        self.assertFalse(any(o["edge"] == 0 and 40 <= o["span"] <= 90 for o in tube))
        self.assertEqual(len([o for o in free if o["edge"] != 0]), len([o for o in tube if o["edge"] != 0]))
        s = {"tunnels": [[[0, 10], [13, 40], [60, 80]], [[5, 9]]], "tunnel_kinds": [["tube", "tube", "hall"], ["hall"]]}
        self.assertEqual(C.tube_runs(s), [[[0, 40]], []])
        on = sorted(o["span"] for o in recs if o["lat"] == C.BRIDGE_LAT)
        self.assertEqual(on, [17, 17, 42, 42, 67, 67])  # (the run's 133, 158 and 183 m; within 4 m of the bridge's ends counts)

    def test_a_run_passing_a_place_twice_hangs_its_second_pass_from_the_first(self):
        # (#1174, Barrandov's line: up one track and back down the other round a loop, one run. Edge 0 out along y 0 to
        # x 200 and round a loop of 10 m to x 180, y -20; edge 1 on from there, 23 degrees off, to y -3 by x 140 and along
        # it to x 0: the way back hangs from the poles of the way out, their spans over its track too (cross), and no
        # two poles stand within 3 m of each other; they stood 1-2 m apart)
        out = [(x, 0) for x in range(0, 201, 10)]
        out += [(200 + 10 * math.sin(a / 8 * math.pi), -10 + 10 * math.cos(a / 8 * math.pi)) for a in range(1, 9)] + [(180, -20)]
        back = [(180, -20), (140, -3)] + [(x, -3) for x in range(130, -1, -10)]
        g = graph((0, 1, out), (1, 2, back))
        self.assertEqual(len(C.runs([0, 1], [1, 2], [out, back])), 1)
        recs = C.city_records(g, flat(g), [])
        poles = [o for o in recs if o["kind"] == "catenary_pole" and 10 < o["x"] < 125]
        close = [(a["id"], b["id"]) for i, a in enumerate(poles) for b in poles[i + 1:] if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 3]
        self.assertEqual(close, [])
        self.assertEqual({o["edge"] for o in poles}, {0})
        self.assertTrue(all(any(q[0] == 1 for q in o.get("also") or ()) for o in poles))
        # a surveyed pole by the way back, 6 m from the way out: both passes meet it, it holds both tracks by its arm
        # and the rule stands no pole of its own within 3 m of it (the way out saw none and stood one 1-2 m beside it;
        # the way back's station was dropped and the real pole was in no record: 258 of them in the city, #1174)
        recs = C.city_records(g, flat(g), [], survey=sv((60, -6, False, "ti:9")))
        (real,) = [o for o in recs if o["source"] == "dtm-ti-wms"]
        self.assertEqual((real["id"], real["edge"], [q[0] for q in real["also"]]), ("catenary_pole:ti:9", 0, [1]))
        near = [o["id"] for o in recs if o is not real and o["kind"] == "catenary_pole" and math.hypot(o["x"] - 60, o["y"] + 6) < 3]
        self.assertEqual(near, [])

    def test_on_a_bridge_the_rules_pole_stands_at_the_decks_edge(self):
        # (#1174: a deck from y -5 to y 7 over x 100-200, the track on y 0; without the deck, BRIDGE_LAT from the track)
        g = graph((0, 1, [(0, 0), (100, 0)]), (2, 1, [(200, 0), (100, 0)]))
        deck = C.Decks.of([{"l": 1, "c": "deck", "r": [[100, -5, 0], [200, -5, 0], [200, 7, 0], [100, 7, 0]]},
                           {"l": 0, "c": "road", "r": [[0, -20, 0], [300, -20, 0], [300, 20, 0], [0, 20, 0]]}])
        recs = C.city_records(g, flat(g), [], spans=[[], [[20, 70]]], decks=deck)
        lats = sorted({(o["side"], o["lat"]) for o in recs if o["edge"] == 1 and 20 <= o["span"] <= 70})
        # (edge 1 runs west: its left is y < 0; the last 0.2 m step on the deck from 2.3 m, 4.9 and 6.9 m, less EDGE_IN)
        self.assertEqual(lats, [(-1, 6.6), (1, 4.6)])
        self.assertTrue(all(-5 < o["y"] < 7 for o in recs if o["edge"] == 1 and 20 <= o["span"] <= 70))

    def test_bridge_mast_shared_by_two_tracks_and_two_lamp_records(self):
        pts = [[(0, -1.5), (100, -1.5)], [(100, 1.5), (0, 1.5)]]
        spans = [[[20, 80]], [[20, 80]]]
        lamps = [(49.95, 6, "post"), (50.05, 6, "globe")]
        self.assertEqual(len(C.bridge_lamps(lamps, pts, spans, [])), 1)
        placed = [(50, 6, False, {"sid": "placed", "source": "truth"})]
        self.assertEqual(C.bridge_lamps(lamps, pts, spans, placed), [])

    def test_a_bridges_lamp_posts_carry_the_wire_where_no_pole_of_a_source_stands_near(self):
        # (#1174: edge 0 along x on y 0, a bridge from 20 to 80 m; a DPP pole at (70, 6))
        pts = [[(0, 0), (100, 0)]]
        survey = [(70.0, 6.0, False, {"sid": "ti:1", "source": "dtm-ti-wms"})]
        lamps = [(40, 8, "on"), (40.5, 8.2, "twin"), (40, 15, "far"), (5, 5, "off the bridge"), (60, 8, "near a pole")]
        got = C.bridge_lamps(lamps, pts, [[[20, 80]]], survey)
        self.assertEqual([(q[0], q[1], q[3]["sid"], q[3]["source"]) for q in got], [(40, 8, "on", "dtmpoints:lamp")])
        self.assertEqual(C.bridge_lamps(lamps, pts, [[]], survey), [])   # (no bridge: no lamp)


def sv(*pts):
    """A Survey of (x, y, wall, sid[, label])."""
    return C.Survey([(x, y, w, {"sid": sid, "source": "dtm-ti-wms", **({"label": lab[0]} if lab else {})}) for x, y, w, sid, *lab in pts])


class Fold(unittest.TestCase):
    def test_a_rules_support_beside_another_is_that_one(self):
        # (a surveyed pole carrying edge 1's span, a rule's 0.3 m off for edge 2's run, a placed one with a rule's 0.8 m
        # off, two rule's 0.5 m apart, a rule's 1.5 m from the surveyed one, a rosette 0.2 m from a pole)
        def rec(x, y, source, edge, kind="catenary_pole"):
            return {"id": f"{kind}:{x},{y}", "kind": kind, "x": x, "y": y, "source": source, "edge": edge, "span": 10.0, "side": 1, "lat": 3.0}
        recs = [rec(0.3, 0, "rule:placement", 2), rec(0, 0, "dtm-ti-wms", 1), rec(50, 0, "truth", 3), rec(50.8, 0, "rule:placement", 4),
                rec(100, 0, "rule:placement", 5), rec(100.5, 0, "rule:placement", 6), rec(0, 1.5, "rule:placement", 7),
                rec(0.2, 0, "dtmpoints", 8, "wall_rosette")]
        out, n = C.fold(recs)
        self.assertEqual(n, 3)
        self.assertEqual([o["edge"] for o in out], [1, 3, 5, 7, 8])
        self.assertEqual(out[0]["also"], [[2, 10.0, 1, 3.0]])                  # (the rule's span hangs from the surveyed one)
        self.assertEqual(out[1]["also"], [[4, 10.0, 1, 3.0]])                  # (and from the placed one)
        self.assertEqual(out[2]["also"], [[6, 10.0, 1, 3.0]])                  # (two rule's: the run's first keeps it)
        self.assertNotIn("also", out[3])

    def test_two_runs_poles_between_their_tracks_are_one_centre_pole(self):
        # (two tracks along x, y = 0 and y = 6: each run's pole 2.9 m in from its own track, 1.5 m apart along; a rule's
        # 2.5 m from a surveyed pole; a rule's 1.4 m from one that stands 1 m off its track, where no pole carries one)
        pts = [[(-50.0, 0.0), (150.0, 0.0)], [(50.0, 6.0), (-50.0, 6.0)], [(-50.0, 20.0), (50.0, 20.0)], [(-50.0, 30.0), (50.0, 30.0)]]
        recs = [{"id": "a", "kind": "catenary_pole", "x": 0.0, "y": 2.9, "source": "rule:placement", "edge": 0, "span": 50.0, "side": 1, "lat": 2.9},
                {"id": "b", "kind": "catenary_pole", "x": 1.5, "y": 3.1, "source": "rule:placement", "edge": 1, "span": 48.5, "side": 1, "lat": 2.9},
                {"id": "c", "kind": "catenary_pole", "x": 0.0, "y": 23.0, "source": "dtm-ti-wms", "edge": 2, "span": 50.0, "side": 1, "lat": 3.0},
                {"id": "d", "kind": "catenary_pole", "x": 2.0, "y": 21.5, "source": "rule:placement", "edge": 3, "span": 52.0, "side": -1, "lat": 8.5},
                {"id": "e", "kind": "catenary_pole", "x": 100.0, "y": 1.0, "source": "dtm-ti-wms", "edge": 0, "span": 150.0, "side": 1, "lat": 1.0},
                {"id": "f", "kind": "catenary_pole", "x": 101.0, "y": 2.0, "source": "rule:placement", "edge": 0, "span": 151.0, "side": 1, "lat": 2.0}]
        out, n = C.fold([dict(r) for r in recs], pts=pts)
        self.assertEqual((n, [o["id"] for o in out]), (2, ["a", "c", "e", "f"]))
        # (the kept pole carries the other track's span measured from where it stands: 50 m along edge 1 from its
        # first point at x = 50, 3.1 m off, on its left as it runs towards -x)
        self.assertEqual(out[0]["also"], [[1, 50.0, 1, 3.1]])
        self.assertEqual(out[1]["also"], [[3, 50.0, -1, 7.0]])
        out, n = C.fold([dict(r) for r in recs])    # (without the edges' points: within FOLD only)
        self.assertEqual(n, 0)

    def test_the_later_pole_is_kept_where_only_it_can_carry_both(self):
        # (a run's pole 2.5 m from the track along y = 0; a later run's 2.5 m away, 4 m from that track and 8 m from the
        # one along y = 12: kept, the first would hold the second's 9.5 m off, past the arm. Two rule's poles 2.9 m apart,
        # each holding a track the other is past the arm from: both stay)
        pts = [[(-50.0, 0.0), (300.0, 0.0)], [(-50.0, 12.0), (150.0, 12.0)], [(150.0, 13.5), (250.0, 13.5)],
               [(150.0, -6.0), (250.0, -6.0)]]
        recs = [{"id": "a", "kind": "catenary_pole", "x": 0.0, "y": 2.5, "source": "rule:placement", "edge": 0, "span": 50.0, "side": 1, "lat": 2.5},
                {"id": "b", "kind": "catenary_pole", "x": 2.0, "y": 4.0, "source": "rule:placement", "edge": 1, "span": 52.0, "side": -1, "lat": 8.0},
                {"id": "c", "kind": "catenary_pole", "x": 200.0, "y": 2.5, "source": "rule:placement", "edge": 0, "span": 250.0, "side": 1, "lat": 2.5,
                 "also": [[3, 50.0, 1, 8.5]]},
                {"id": "d", "kind": "catenary_pole", "x": 201.5, "y": 5.0, "source": "rule:placement", "edge": 2, "span": 51.5, "side": -1, "lat": 8.5}]
        out, n = C.fold([dict(r) for r in recs], pts=pts)
        self.assertEqual((n, [o["id"] for o in out]), (1, ["b", "c", "d"]))
        self.assertEqual(out[0]["also"], [[0, 52.0, 1, 4.0]])                 # (the first's track, measured from the later)

    def test_a_cross_span_pole_carries_another_ones_tracks_past_the_arm(self):
        # (a run's pole 3 m from the track along y = 0 holds the one along y = 15 by a cross-span, 18 m off; another
        # run's pole 1.6 m from it holds the track along y = 12 15.5 m off: the first carries it, 15 m off)
        pts = [[(-50.0, 0.0), (150.0, 0.0)], [(-50.0, 15.0), (150.0, 15.0)], [(-50.0, 12.0), (150.0, 12.0)]]
        recs = [{"id": "a", "kind": "catenary_pole", "x": 0.0, "y": -3.0, "source": "rule:placement", "edge": 0, "span": 50.0, "side": -1, "lat": 3.0,
                 "also": [[1, 50.0, -1, 18.0]]},
                {"id": "b", "kind": "catenary_pole", "x": 1.5, "y": -3.5, "source": "rule:placement", "edge": 2, "span": 51.5, "side": -1, "lat": 15.5}]
        out, n = C.fold([dict(r) for r in recs], pts=pts)
        self.assertEqual((n, [o["id"] for o in out]), (1, ["a"]))
        self.assertEqual(out[0]["also"], [[1, 50.0, -1, 18.0], [2, 50.0, -1, 15.0]])


    def test_a_support_holds_the_tracks_on_one_side_by_one_arm(self):
        # (a pole at the origin: an arm over the track along y = 3, one over a track parting from it, nearest at 16.7
        # degrees off, and one the other way over the track along y = -3. A pole at (100, 0) with a wire to one at
        # (100, 20) over the track along y = 10, and an arm over a track crossing its way at 11 degrees off)
        pts = [[(-50.0, 3.0), (50.0, 3.0)], [(-40.0, -6.0), (40.0, 18.0)], [(50.0, 10.0), (150.0, 10.0)],
               [(60.0, -3.0), (140.0, 13.0)], [(-50.0, -3.0), (50.0, -3.0)]]
        recs = [{"id": "a", "kind": "catenary_pole", "x": 0.0, "y": 0.0, "source": "rule:placement", "edge": 0, "span": 50.0, "side": -1, "lat": 3.0,
                 "also": [[1, 40.04, -1, 5.747], [4, 50.0, 1, 3.0]]},
                {"id": "b", "kind": "catenary_pole", "x": 100.0, "y": 0.0, "source": "dtm-ti-wms", "edge": 2, "span": 50.0, "side": -1, "lat": 10.0,
                 "also": [[3, 40.04, -1, 4.903]]},
                {"id": "c", "kind": "catenary_pole", "x": 100.0, "y": 20.0, "source": "dtm-ti-wms", "edge": 2, "span": 50.0, "side": 1, "lat": 10.0}]
        self.assertEqual(C.one_arm(recs, pts), 2)
        self.assertEqual(recs[0]["also"], [[1, 41.76, -1, 5.747], [4, 50.0, 1, 3.0]])   # (on the first arm's line, x = 0)
        self.assertEqual(recs[1]["also"], [[3, 40.79, -1, 4.903]])                      # (on the wire's line, x = 100)
        self.assertEqual((recs[0]["edge"], recs[0]["span"]), (0, 50.0))
        self.assertEqual(C.one_arm(recs, pts), 0)

    def test_an_arm_goes_onto_the_edge_its_track_goes_on_as(self):
        # (a pole at (200, 0): an arm over the track along y = 3, and one over a track whose edge ends at a switch's node
        # at (195, 6), 39.8 degrees off; the first arm's line, x = 200, crosses that track where it goes on, edge 2)
        pts = [[(150.0, 3.0), (250.0, 3.0)], [(170.0, 6.0), (195.0, 6.0)], [(195.0, 6.0), (240.0, 9.0)]]
        recs = [{"id": "d", "kind": "catenary_pole", "x": 200.0, "y": 0.0, "source": "dtm-ti-wms", "edge": 0, "span": 50.0, "side": -1, "lat": 3.0,
                 "also": [[1, 25.0, -1, 7.81]]}]
        self.assertEqual(C.one_arm(recs, pts), 1)
        self.assertEqual(recs[0]["also"], [[2, 5.01, -1, 6.319]])
        # (where that line holds the edge going on already, the arm to the end of its own is that one: it goes)
        recs = [{"id": "d", "kind": "catenary_pole", "x": 200.0, "y": 0.0, "source": "dtm-ti-wms", "edge": 0, "span": 50.0, "side": -1, "lat": 3.0,
                 "also": [[2, 5.01, -1, 6.319], [1, 25.0, -1, 7.81]]}]
        self.assertEqual(C.one_arm(recs, pts), 1)
        self.assertEqual(recs[0]["also"], [[2, 5.01, -1, 6.319]])

    def test_each_support_has_its_style_from_its_spans(self):
        # (two tracks along y = 3 and y = -3; a centre pole at the origin with an arm over each; a side pole at (50, 6)
        # with arms over both from one side; a pair at (100, +-6) with a wire over both; at (150, 6) a pole with a wire to
        # (150, -6) and an arm to the track along y = 3 at x = 160; one at (200, 20) whose arm would reach 17 m; a rosette)
        pts = [[(-50.0, 3.0), (250.0, 3.0)], [(-50.0, -3.0), (250.0, -3.0)]]
        P = lambda i, x, y, sp, **k: {"id": i, "kind": "catenary_pole", "x": x, "y": y, "source": "rule:placement", **sp, **k}   # noqa: E731
        recs = [P("centre", 0.0, 0.0, {"edge": 0, "span": 50.0, "side": -1, "lat": 3.0, "also": [[1, 50.0, 1, 3.0]]}),
                P("side", 50.0, 6.0, {"edge": 0, "span": 100.0, "side": 1, "lat": 3.0, "also": [[1, 100.0, 1, 9.0]]}),
                P("L", 100.0, 6.0, {"edge": 0, "span": 150.0, "side": 1, "lat": 3.0, "also": [[1, 150.0, 1, 9.0]]}),
                P("R", 100.0, -6.0, {"edge": 0, "span": 150.0, "side": -1, "lat": 9.0, "also": [[1, 150.0, -1, 3.0]]}),
                P("both", 150.0, 6.0, {"edge": 1, "span": 200.0, "side": 1, "lat": 9.0, "also": [[0, 210.0, 1, 3.0]]}),
                P("far", 200.0, 20.0, {"edge": 0, "span": 250.0, "side": 1, "lat": 17.0}),
                {"id": "w", "kind": "wall_rosette", "x": 150.0, "y": -6.0, "source": "dtmpoints", "edge": 1, "span": 200.0, "side": -1, "lat": 3.0}]
        n = C.styles(recs, pts)
        self.assertEqual({o["id"]: o["style"] for o in recs},
                         {"centre": "centre", "side": "arm", "L": "span", "R": "span", "both": "span+arm", "far": "arm", "w": "wall"})
        self.assertEqual({k: v for k, v in n.items() if v}, {"span": 2, "arm": 2, "centre": 1, "span+arm": 1, "wall": 1})

    def test_one_answers_two_poles_near_each_other_are_one(self):
        poles = [{"id": "c1", "x": 0.0, "y": 0.0}, {"id": "c1", "x": 2.0, "y": 0.0}, {"id": "c2", "x": 2.5, "y": 0.0},
                 {"id": "c1", "x": 40.0, "y": 0.0}]
        self.assertEqual(C.placed_once(poles), [(1.0, 0.0), (2.5, 0.0), (40.0, 0.0)])


class Cross(unittest.TestCase):
    def test_a_span_is_every_track_it_passes(self):
        # (two tracks along x, edge 0 on y 0 and edge 1 on y -3, edge 1 drawn the other way; a span of edge 0 at 10 m
        # between poles on y 5 and y -8; a lone pole's arm at 40 m from y 5 to 0.8 m past edge 0; a span of edge 0 at 70 m
        # where edge 1 has its own 0.5 m off, at 29.5 m along it)
        pts = [[(0, 0), (100, 0)], [(100, -3), (0, -3)]]
        def rec(x, y, edge, span, side, lat):
            return {"id": f"p:{x},{y}", "kind": "catenary_pole", "x": x, "y": y, "source": "rule:placement", "edge": edge, "span": span, "side": side, "lat": lat}
        recs = [rec(10, 5, 0, 10.0, 1, 5.0), rec(10, -8, 0, 10.0, -1, 8.0), rec(40, 5, 0, 40.0, 1, 5.0),
                rec(70, 5, 0, 70.0, 1, 5.0), rec(70, -8, 0, 70.0, -1, 8.0), rec(70.5, -6, 1, 29.5, 1, 3.0)]
        self.assertEqual(C.cross(recs, pts), 1)
        self.assertEqual(recs[0]["also"], [[1, 90.0, -1, 8.0]])     # (edge 1 runs the other way: the y 5 pole on its right)
        self.assertEqual(recs[1]["also"], [[1, 90.0, 1, 5.0]])
        self.assertNotIn("also", recs[2])                          # (the arm ends 0.8 m past edge 0: edge 1 is 3 m off)
        self.assertNotIn("also", recs[3])                          # (edge 1's own span 0.5 m off)

    def test_a_centre_pole_carries_an_arm_over_the_track_on_its_outer_side_too(self):
        # (#1174, as src/catenary.js since #1138: edge 0 along x on y 0, edge 1 on y 4.2, edge 2 on y 10.5; centre poles
        # on y 2.1 with an arm over edge 0 at 10 m and at 50 m, where edges 1 and 2 have their own spans; a kerb pole on y -5)
        # (edge 3 runs over edge 1's first 20 m, as a switch's two ways do past its node: one arm over both)
        pts = [[(0, 0), (100, 0)], [(0, 4.2), (100, 4.2)], [(0, 10.5), (100, 10.5)], [(0, 4.2), (20, 4.2)]]
        def rec(x, y, edge, span, side, lat):
            return {"id": f"p:{x},{y}", "kind": "catenary_pole", "x": x, "y": y, "source": "dtm-ti-wms", "edge": edge, "span": span, "side": side, "lat": lat}
        recs = [rec(10, 2.1, 0, 10.0, 1, 2.1), rec(50, 2.1, 0, 50.0, 1, 2.1), rec(50.5, 8, 1, 50.5, 1, 3.8), rec(30, -5, 0, 30.0, -1, 5.0),
                rec(50, 14, 2, 50.0, 1, 3.5)]
        self.assertEqual(C.outer(recs, pts), 1)
        (arm,) = recs[0]["also"]                                   # (edge 1 or edge 3, one track; edge 2 is 8.4 m off)
        self.assertEqual((arm[0] in (1, 3), arm[1:]), (True, [10.0, -1, 2.1]))   # (the pole on the track's right)
        self.assertNotIn("also", recs[1])                          # (edge 1's own span 0.5 m off)
        self.assertNotIn("also", recs[3])                          # (a kerb pole: no track on its outer side)


class Surveyed(unittest.TestCase):
    # (#277: the spans hang from the supports a source has; the rule fills where none stands)
    def test_the_supports_along_the_route(self):
        got = sorted((round(s, 2), round(lat, 2), q[3]["sid"]) for s, lat, q in sv((50, 8, False, "a"), (60, -7, False, "b"),
                                                                                  (70, 40, False, "far")).along(C.Route([[0, 0], [200, 0]]), 22))
        self.assertEqual(got, [(50.0, 8.0, "a"), (60.0, -7.0, "b")])

    def test_two_sides_within_the_pair_window_hang_one_span(self):
        r = C.Rule(line())
        sup = r.supports(survey=sv((100, 8, False, "L", "221 07"), (108, -8, False, "R"), (190, 30, False, "far")))
        spans = sorted({round(s, 1) for s, _, _ in sup})
        self.assertIn(104.0, spans)                          # (the two surveyed: one span between them, staggered 8 m)
        here = [(side, a[4]["sid"]) for s, side, a in sup if round(s, 1) == 104.0]
        self.assertEqual(sorted(here), [(-1, "R"), (1, "L")])
        # (the rule goes on from them at its 25 m, to the route's ends)
        self.assertEqual(spans, [29.0, 54.0, 79.0, 104.0, 129.0, 154.0, 179.0])

    def test_a_centre_pole_between_the_tracks_carries(self):
        # (our track on y 0, the other on y -3: a pole between them 1.5 m off ours; one 0.6 m off is no support of it)
        sup = C.Rule(line()).supports(survey=sv((100, -1.5, False, "centre"), (150, -0.6, False, "on the axis")))
        self.assertEqual([(round(s), side, a[4]["sid"]) for s, side, a in sup if len(a) == 5], [(100, -1, "centre")])

    def test_on_a_bridge_air_nodes_hang_the_spans_between_poles_far_apart(self):
        # (#1174, the maintainer's drawing: a bridge from 20 to 200 m over the tracks on y 0 and y -3, poles on both sides
        # at 50, 90 and 160 m: 40 m, one node; 70 m, two; a third of the way out from the outer track to the poles)
        r = C.Rule(line(spans=[[20, 200]]))
        poles = sv(*[(s, y, False, f"{s},{y}") for s in (50, 90, 160) for y in (8, -9)])
        sup = r.supports(survey=poles, nodes=True)
        nodes = [(round(s, 1), side, round(a[1], 2), a[4]["ties"]) for s, side, a in sup if len(a) == 5 and a[4].get("ties")]
        self.assertEqual(nodes, [
            (70.0, 1, 2.67, [[50, 8], [90, 8]]), (70.0, -1, 5.0, [[50, -9], [90, -9]]),
            (113.3, 1, 2.67, [[90, 8], [136.67, 2.67]]), (113.3, -1, 5.0, [[90, -9], [136.67, -5.0]]),
            (136.7, 1, 2.67, [[113.33, 2.67], [160, 8]]), (136.7, -1, 5.0, [[113.33, -5.0], [160, -9]])])
        self.assertFalse([s for s, _, a in sup if 50 < s < 160 and len(a) == 4])   # (no pole of the rule between them)
        # (without nodes, and off a bridge, the rule's poles fill the gaps over 1.9 intervals: 40 m none, #1487, 70 m two)
        for rr, kw in ((r, {}), (C.Rule(line()), {"nodes": True})):
            got = sorted({round(s, 1) for s, _, a in rr.supports(survey=poles, **kw) if 50 < s < 160 and len(a) == 4})
            self.assertEqual(got, [113.3, 136.7])
        # (centre poles between the tracks on one side, or a side with none: no node, the rule's poles as before)
        centre = sv(*[(s, y, False, f"{s},{y}") for s in (50, 90) for y in (8, -1.5)])
        lone = sv(*[(s, 8, False, f"{s}") for s in (50, 90)])
        for p in (centre, lone):
            self.assertFalse([s for s, _, a in r.supports(survey=p, nodes=True) if len(a) == 5 and a[4].get("ties")])
        # (the city's records: an air node is a catenary_node in the air, its wire's ties with it)
        g = graph((0, 1, [(0, 0), (200, 0)]))
        recs = C.city_records(g, flat(g), [], spans=[[[20, 200]]], survey=poles)
        air = sorted((o["span"], o["side"], o["lat"], o["mount"], o["source"]) for o in recs if o["kind"] == "catenary_node")
        self.assertEqual(air[:2], [(70.0, -1, 3.0, "air", "rule:node"), (70.0, 1, 2.667, "air", "rule:node")])
        self.assertEqual(len(air), 6)
        self.assertTrue(all(len(o["ties"]) == 2 for o in recs if o["kind"] == "catenary_node"))

    def test_across_a_street_from_one_pole_the_span_hangs_from_an_air_node(self):
        # (#1234, the maintainer, 2026-12-24: poles on the left at 60, 80 and 100 m, on the right at 60 and 100 only: the
        # right end of the span at 80 m is a node tied to the two, a third of the way from the outer track, y -3, to them)
        def run(*pts, rule=None, posts=None, nodes=True):
            sup = (rule or C.Rule(line())).supports(survey=sv(*pts), nodes=nodes, posts=posts)
            return [(round(a[1], 2), a[4]["ties"]) if len(a) == 5 else "rule" for s, side, a in sup if round(s) == 80 and side < 0]
        left, right = [(s, 11, False, f"l{s}") for s in (60, 80, 100)], [(s, -12, False, f"r{s}") for s in (60, 100)]
        self.assertEqual(run(*left, *right), [(6.0, [[60, -12], [100, -12]])])
        self.assertEqual(run(*left, *right, nodes=False), ["rule"])
        # (the opposite support a rosette: the same; a row end that is one, or poles too far apart: the rule's as before)
        self.assertEqual(run(*left[::2], (80, 11, True, "w"), *right), [(6.0, [[60, -12], [100, -12]])])
        self.assertEqual(run(*left, right[0], (100, -12, True, "w")), ["rule"])
        self.assertEqual(run(*left, (56, -12, False, "a"), (104, -12, False, "b")), ["rule"])
        # (a lamp post at the mark may carry the span; one in the row beside it does not count)
        self.assertEqual(run(*left, *right, posts=sv((82, -7, False, "lamp"))), ["rule"])
        self.assertEqual(len(run(*left, *right, posts=sv((70, -7, False, "lamp")))[0]), 2)
        # (a track between the two poles: a fork)
        fork = line()
        fork["tracks"] = [*fork["tracks"], {"p": [[70, -3], [75, -20]]}]
        self.assertEqual(run(*left, *right, rule=C.Rule(fork)), ["rule"])

    def test_a_second_pole_on_a_side_half_an_interval_on_is_a_station_of_its_own(self):
        # (#1332: two poles on the left 8 m apart; on the straight, 25 m spans, the farther from the tracks stands by; on a
        # curve under 50 m, 12 m spans, each is a station, as the loop at Sidliste Dablice has them)
        pts = sv((100, 8, False, "near"), (108, 9, False, "next"))
        straight = C.Rule(line()).surveyed(pts)
        self.assertEqual([sorted(a[4]["sid"] for a in sides.values()) for _, sides in straight], [["near"]])
        curve = C.Rule(line(curv=int(1 / 40 / 1e-9))).surveyed(pts)
        self.assertEqual([[a[4]["sid"] for a in sides.values()] for _, sides in curve], [["near"], ["next"]])

    def test_a_section_insulators_pole_no_track_hangs_from_is_a_station_of_its_own(self):
        # (#1545: U Zvonu, a pole read 12 m before the insulator's and nearer the track, a rosette across from the
        # insulator's; Michelska, a pair of lamp posts 7 m before the insulator's pair, nearer on both sides)
        def run(*pts, own=("ud",)):
            v = sv(*pts)
            v.own = {sid: 15.0 for sid in own}
            return [(round(s, 1), sorted(a[4]["sid"] for a in sides.values())) for s, sides in C.Rule(line()).surveyed(v)]
        zvon = [(100, -8, False, "read"), (111.9, -8.5, False, "ud", "ÚD 108"), (112.5, 11, True, "wall")]
        self.assertEqual(run(*zvon), [(100.0, ["read"]), (112.2, ["ud", "wall"])])
        lamps = [(100, 8, False, "l1"), (100, -10.4, False, "l2")]
        pair = [(107, 9, False, "p", "125 26"), (107, -10.5, False, "ud", "ÚD 198")]
        self.assertEqual(run(*lamps, *pair), [(100.0, ["l1", "l2"]), (107.0, ["p", "ud"])])
        # (not asked for, the nearer one carries as before; nor from a track farther off than asked)
        self.assertEqual(run(*lamps, *pair, own=()), [(100.0, ["l1", "l2"])])
        self.assertEqual(run((100, -10, False, "near"), (107, -15.5, False, "ud", "ÚD 1")), [(100.0, ["near"])])
        # (a route out and back passes the pole twice: held on the way back, it is not left out on the way there, ÚD 29)
        read, ud = (0, 0, False, {"sid": "read"}), (0, 0, False, {"sid": "ud", "label": "ÚD 29"})
        twice = SimpleNamespace(own={"ud": 15.0}, along=lambda route, reach: [(100, -8, read), (110, -8.5, ud), (170, 9.4, ud)])
        self.assertEqual([(s, [a[4]["sid"] for a in sides.values()]) for s, sides in C.Rule(line()).surveyed(twice)],
                         [(100, ["read"]), (110, ["ud"]), (170, ["ud"])])

    def test_the_city_asks_for_an_insulators_pole_only_where_none_of_its_tracks_has_the_number(self):
        # (#1545, the review of 2026-12-30: asked of each run of track alone, ÚD 45 at 3.5 m from its track was hung from
        # tracks 16-21 m off too, and ÚD 64 with two poles 3 m apart hung two insulators)
        g = graph((0, 1, [(0, 0), (200, 0)]), (2, 3, [(0, 24), (200, 24)]))
        def got(*pts):  # noqa: E301
            recs = C.city_records(g, flat(g), [], survey=sv(*pts))
            return {o["id"].split(":")[1]: sorted({o["edge"], *(q[0] for q in o.get("also") or ())}) for o in recs if o["source"] == "dtm-ti-wms"}
        # (its own track has it: the other track, 17 m off with a nearer pole, is left as it was)
        self.assertEqual(got((100, 7, False, "ud", "ÚD 45"), (105, 18, False, "p")), {"ud": [0], "p": [1]})
        # (no track has it: a station of its own, on the track it stands by alone)
        self.assertEqual(got((100, -7, False, "ud", "ÚD 45"), (107, -6, False, "p")), {"ud": [0], "p": [0]})
        # (its number's other pole stands: the second one stands by, as any other's)
        self.assertEqual(got((100, -7, False, "ud", "ÚD 64"), (103, -6, False, "ud2", "ÚD 64")), {"ud2": [0]})
        self.assertEqual(got((100, -7, False, "x", "074 38"), (107, -6, False, "p")), {"p": [0]})

    def test_a_pole_past_the_corridors_outer_track_carries(self):
        # (#1332: a pole 25 m left of our track, 3 m past SURVEY_LAT: with a track 4 m left beside ours, its corridor,
        # the pole is 21 m past that track and carries; alone on its track the run does not see it)
        def two(y2):
            d = line()
            d["tracks"] = [{"p": [[0, 0], [200, 0]]}, {"p": [[0, y2], [200, y2]]}]
            return d
        pole = sv((100, 25, False, "far"))
        self.assertEqual([[a[4]["sid"] for a in sides.values()] for _, sides in C.Rule(two(4)).surveyed(pole)], [["far"]])
        self.assertEqual(C.Rule(two(-3)).surveyed(pole), [])
        self.assertEqual(C.Rule(two(4)).corridor(100, 1), 4.0)
        self.assertEqual(C.Rule(two(4)).corridor(100, -1), 0.0)

    def test_a_loops_centre_pole_holds_a_radial_span_at_every_station_of_its_curve(self):
        # (#1332: a track round a half circle of 30 m about (0, 0), anticlockwise, the centre pole on its left; it was
        # seen at its one nearest point; now each station of the curve hangs its left side from it)
        R, n = 30.0, 60
        path = [[R * math.cos(-math.pi / 2 + math.pi * k / n), R * math.sin(-math.pi / 2 + math.pi * k / n)] for k in range(n + 1)]
        d = {"path": path, "pathExt": {"before": [], "after": []}, "tracks": [{"p": path}], "roads": [], "buildings": [],
             "spans": [], "curvature": {"unit": 1e-9, "path": [int(1 / R / 1e-9)] * 100}}
        r = C.Rule(d)
        self.assertTrue(r.centre(40, R) and not r.centre(40, -R) and not r.centre(40, 5) and r.centre(40, R + 5))
        sup = r.supports(survey=sv((0, 0, False, "centre", "137 46")))
        left = sorted({round(s) for s, side, a in sup if side == 1 and len(a) == 5 and a[4]["sid"] == "centre"})
        stations = sorted({round(s) for s, _, _ in sup if s < r.route.length - 8})   # (the curve's read over 16 m: not at its end)
        self.assertGreater(len(left), 4)
        self.assertEqual(left, stations)        # (every station's left from the centre pole, none from the rule)

    def test_where_the_rule_finds_no_place_the_archives_poles_hold_the_span(self):
        # (#1332: a junction, no kerb in reach (a carriageway 40 m wide over the tracks): the rule stands nothing; the
        # archive's two poles 3.5 m off the tracks, 3 m apart along, hang a span between them; one 12 m out stays unused)
        wide = line(roads=[{"p": [[0, 0], [200, 0]], "w": 60}], length=60)
        self.assertEqual(C.Rule(wide).supports(), [])
        spare = sv((29, 3.5, False, "n"), (32, -6.5, False, "s"), (35, 12, False, "far"))
        got = C.Rule(wide).supports(spare=spare)
        self.assertEqual(sorted((round(s, 1), side, a[4]["sid"]) for s, side, a in got), [(30.5, -1, "s"), (30.5, 1, "n")])

    def test_the_rule_fills_a_gap_between_surveyed_spans_evenly(self):
        r = C.Rule(line())
        self.assertEqual(r.fill([50.0, 80.0, 170.0]), [25.0, 102.5, 125.0, 147.5, 195.0])  # (30 m: none; 90 m: three)
        self.assertEqual(r.fill([50.0, 96.0, 146.0]), [25.0, 121.0, 171.0, 196.0])  # (#1487: 46 m stands bare in Prague; 50 m: one)
        self.assertEqual(r.fill([50.0, 96.0, 146.0], C.SURVEY_GAP_CURVE), [25.0, 73.0, 121.0, 171.0, 196.0])
        curve = C.Rule(line(curv=int(1 / 40 / 1e-9)))   # (12 m apart: 20 m gets one, as before)
        self.assertIn(60.0, curve.fill([50.0, 70.0]))

    def test_a_gap_of_46_m_takes_the_rules_span_between_two_walls_alone(self):
        # (#1487: the photo showed no pole in such gaps; of a rosette on a wall it shows nothing either way)
        def between(*sides):
            sup = C.Rule(line(buildings=[box(0, min(y, y + d), 200, max(y, y + d)) for y, d in sides])).supports(
                survey=sv((50, 6, False, "a"), (96, 6, False, "b")))
            return [(round(s), side, a[0]) for s, side, a in sup if 50 < s < 96]
        self.assertEqual(between((7.5, 12), (-10.5, -12)), [(73, 1, True), (73, -1, True)])
        self.assertEqual(between((7.5, 12)), [])     # (a wall and a pole)
        self.assertEqual(between(), [])

    def test_a_pole_alone_carries_an_arm_a_rosette_a_span(self):
        r = C.Rule(line())
        sup = r.supports(survey=sv((100, 6, False, "pole")))
        self.assertEqual([(side, len(a)) for s, side, a in sup if round(s) == 100], [(1, 5)])   # (no rule anchor across)
        sup = r.supports(survey=sv((100, 6, True, "hook")))
        self.assertEqual(sorted((side, len(a)) for s, side, a in sup if round(s) == 100), [(-1, 4), (1, 5)])  # (the rule's across)

    def test_a_pole_known_to_carry_its_arm_hangs_no_span_to_what_stands_across(self):
        # (#1234: Klapkova's arms had spans to the archive's old wall brackets across the street)
        pole = (100.0, 5.0, False, {"sid": "pole", "source": "dtm-ti-wms", "alone": True})
        sup = C.Rule(line()).supports(survey=C.Survey([pole, (100.0, -8.0, True, {"sid": "bracket", "source": "dtmpoints"})]))
        self.assertEqual([(side, a[4]["sid"]) for s, side, a in sup if round(s) == 100], [(1, "pole")])

    def test_a_far_pole_alone_takes_the_rules_anchor_across_or_carries_nothing(self):
        # (#277: a lone anchor over 9 m off the route has no arm on the page; 19 on line 17 were drawn by nothing)
        r = C.Rule(line())
        sup = r.supports(survey=sv((100, 12, False, "far")))
        self.assertEqual(sorted((side, len(a)) for s, side, a in sup if round(s) == 100), [(-1, 4), (1, 5)])
        r = C.Rule(line(roads=[{"p": [[0, 0], [200, 0]], "w": 60}]))   # (a carriageway 30 m each way: no anchor across)
        sup = r.supports(survey=sv((100, 12, False, "far")))
        self.assertFalse([s for s, _, _ in sup if round(s) == 100])

    def test_a_far_pole_that_carries_nothing_is_no_mark_for_the_rules_stations(self):
        # (#1174: as a mark it kept the rule's stations away and left 55 m of track bare here, 47-53 m in the city)
        r = C.Rule(line())
        anchor = r.anchor
        r.anchor = lambda s, side: None if abs(s - 100) < 1 else anchor(s, side)   # (no place across from the far pole)
        sup = r.supports(survey=sv((50, 6, False, "a"), (100, 12, False, "far"), (130, 6, False, "b")))
        self.assertEqual([s for s in sorted({round(s, 1) for s, _, _ in sup}) if 50 <= s <= 130], [50.0, 76.7, 103.3, 130.0])

    def test_beside_a_span_a_surveyed_pole_alone_still_holds_the_track_by_its_arm(self):
        # (#1174: a station another run's span carries, `keep`: the rule adds nothing, a pole within an arm holds the
        # track, a hook or a far pole does not; all three stay marks, the rule's stations half way between them: at gaps
        # of 40 m none since #1487, at 50 m one)
        r = C.Rule(line())
        for at, want in (((60, 100, 140), []), ((50, 100, 150), [75, 125])):
            a0, a1, a2 = at
            sup = r.supports(keep=lambda s, at=at: round(s) not in at,
                             survey=sv((a0, 6, False, "pole"), (a1, 6, True, "hook"), (a2, 12, False, "far")))
            self.assertEqual([(round(s), side, a[4]["sid"]) for s, side, a in sup if len(a) == 5], [(a0, 1, "pole")])
            self.assertEqual(sorted({round(s) for s, _, a in sup if len(a) == 4 and a0 < s < a2}), want)

    def test_nothing_of_the_rules_stands_between_a_gate_and_the_next_support_near_it(self):
        # (#1234: Barrandov's arches 45 m apart had the rule's pair or air nodes half way between them)
        def gate(x, sid):
            return [(float(x), y, False, {"sid": f"{sid}{y}", "source": "dtm-ti-wms", "gate": "arch", "across": [float(x), -y]}) for y in (5.0, -5.0)]
        for nodes in (False, True):
            r = C.Rule(line(spans=[[0, 200]]))
            sup = r.supports(survey=C.Survey(gate(50, "a") + gate(95, "b") + gate(180, "c")), nodes=nodes)
            at = sorted({round(s) for s, _, _ in sup})
            self.assertFalse([s for s in at if 50 < s < 95])
            self.assertTrue([s for s in at if 95 < s < 180])   # (85 m: the rule's stand there)

    def test_nothing_stands_where_none_is_known_to(self):
        # (#1234: two marks north of Hlávkův most stood in the roadway; taken out of the truth, the rule put them back)
        pts = [(float(x), y, False, {"sid": f"{x},{y}", "source": "dtm-ti-wms"}) for x in (20, 60, 140, 180) for y in (5.0, -5.0)]
        at = lambda none: sorted({round(s) for s, _, a in C.Rule(line()).supports(survey=C.Survey(pts, none=none)) if len(a) == 4 and 60 < s < 140})
        free = at(())
        self.assertGreater(len(free), 1)
        x, y = next(a[2:4] for s, side, a in C.Rule(line()).supports(survey=C.Survey(pts)) if len(a) == 4 and round(s) == free[0])
        self.assertEqual(at([(x + 3, y)]), free[1:])
        self.assertEqual(at([(x + 3, y + 40)]), free)

    def test_a_pair_askew_holds_the_span_where_the_rules_pole_would_stand_at_none(self):
        # (#1234: DPP's 039 28 and 039 27 stand 15 m askew; the rule's pole square across from each stood in the roadway)
        sv = lambda none: C.Survey([(100.0, 16.0, False, {"sid": "a", "source": "dtm-ti-wms"}), (115.0, -14.0, False, {"sid": "b", "source": "dtm-ti-wms"})], none=none)
        got = lambda none: [(round(s), side, a[4]["sid"] if len(a) > 4 else None) for s, side, a in C.Rule(line()).supports(survey=sv(none)) if 90 < s < 125]
        self.assertEqual([q[2] for q in got(())].count(None), 2)
        x, y = next(a[2:4] for s, side, a in C.Rule(line()).supports(survey=sv(())) if round(s) == 115 and side == 1)
        self.assertEqual(got([(x, y)]), [(108, 1, "a"), (108, -1, "b")])

    def test_a_gates_feet_pair_with_each_other_only(self):
        # (#1234: Barrandov, straight masts 3 and 9 m from an arch: a station took one foot of each)
        def two(x, sid, **m):
            return [(float(x), y, False, {"sid": f"{sid}{y}", "source": "dtm-ti-wms", **({"gate": "arch", "across": [float(x), -y]} if m else {})}) for y in (5.0, -5.0)]
        sup = C.Rule(line()).supports(survey=C.Survey(two(60, "g", gate=1) + two(63, "p") + two(110, "h", gate=1) + two(119, "q")))
        at = sorted((round(s), side, a[4]["sid"]) for s, side, a in sup if 55 < s < 125 and len(a) == 5)
        self.assertEqual(at, [(s, side, f"{n}{5.0 * side}") for s, n in ((60, "g"), (63, "p"), (110, "h"), (119, "q")) for side in (-1, 1)])

    def test_between_one_sided_arms_the_rule_goes_on_with_an_arm(self):
        # (#1234: a pair of poles with a span stood between them)
        r = C.Rule(line())
        sup = r.supports(survey=sv((60, 5, False, "a"), (140, 6, False, "b")))
        self.assertEqual([(round(s), side, round(a[1], 2)) for s, side, a in sup if 60 < s < 140], [(87, 1, 5.33), (113, 1, 5.67)])
        for others in (((60, 5, False, "a"), (140, -6, False, "b")), ((20, 5, False, "a"), (190, 6, False, "b"))):   # (the other side; too far)
            sup = r.supports(survey=sv(*others))
            mid = {s for s, _, _ in sup if 100 <= s <= 120}
            self.assertTrue(mid and all({side for s, side, _ in sup if s == m} == {1, -1} for m in mid))

    def test_a_run_that_comes_by_twice_meets_the_support_on_both_passes(self):
        # (#1174: out along y 0 and back along y -3, 203 m further along the run; a there and back within PASS m is
        # one pass, the support at its nearest point)
        got = sorted((round(s, 1), round(lat, 1)) for s, lat, _ in sv((100, 5, False, "a")).along(
            C.Route([[0, 0], [200, 0], [200, -3], [0, -3]]), 22))
        self.assertEqual(got, [(100.0, 5.0), (303.0, -8.0)])
        got = [(round(s, 1), round(lat, 1)) for s, lat, _ in sv((10, 5, False, "a")).along(C.Route([[0, 0], [20, 0], [20, -3], [0, -3]]), 22)]
        self.assertEqual(got, [(10.0, 5.0)])

    def test_records_name_the_source(self):
        recs = C.records(line(), (), sv((100, 8, False, "ti:1", "ÚD 5"), (100.5, -8, False, "ti:2")))
        mine = {q["id"]: q for q in recs if q["source"] != "rule:placement"}
        self.assertEqual(sorted(mine), ["catenary_pole:ti:1", "catenary_pole:ti:2"])
        self.assertEqual((mine["catenary_pole:ti:1"]["source"], mine["catenary_pole:ti:1"]["label"]), ("dtm-ti-wms", "ÚD 5"))
        self.assertTrue(all("label" not in q for q in recs if q["source"] == "rule:placement"))


if __name__ == "__main__":
    unittest.main()


def answer(kind, owner, desc="n/a"):
    """A TI map service answer of one support."""
    return {"features": [{"layer": "sdil_st_ti_podp_zar", "id": "1", "podpernezarizeni_t": kind, "nazevvlastnika": owner,
                          "popisobjektu": desc}]}


class ServiceSupports(unittest.TestCase):
    """What the map service's answers give the tram (the maintainer's sample review, #277)."""

    def test_kinds(self):
        dpp = "Dopravní podnik hl. m. Prahy, akciová společnost"
        self.assertEqual(C.ti_support(answer("sloup trakčního vedení", dpp, "sloup - 123")), ("dpp", "123"))
        self.assertEqual(C.ti_support(answer("sloup trakčního vedení", dpp, "sloup - NB 41")), ("dpp", "NB 41"))
        self.assertEqual(C.ti_support(answer("sloup trakčního vedení", dpp, "sloup - 712")), ("trolleybus", "712"))
        self.assertEqual(C.ti_support(answer("sloup trakčního vedení", "HLAVNÍ MĚSTO PRAHA")), ("other", None))
        self.assertIsNone(C.ti_support(answer("sloup trakčního vedení", "Správa železnic, státní organizace")))
        self.assertIsNone(C.ti_support(answer("hák", "HLAVNÍ MĚSTO PRAHA")))       # (a lamp's span wire)
        self.assertIsNone(C.ti_support(answer("sloup jiný", "CETIN a.s.")))

    def test_others_only_away_from_dpps(self):
        dpp = [(0.0, 0.0), (100.0, 0.0)]
        others = [(3.0, 0.0, "same pole"), (14.7, 0.0, "a lamp"), (127.6, 0.0, "alone")]
        self.assertEqual([q[2] for q in C.alone(others, dpp)], ["alone"])
        self.assertEqual(len(C.alone(others, [])), 3)
