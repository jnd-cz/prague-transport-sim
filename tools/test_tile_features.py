# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's placed objects per tile (tools/tile_features.py, #715 stage D, #31): python -P -E tools/test_tile_features.py.
No data needed."""
import os
import sys
import unittest
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_features as tf  # noqa: E402
import tile_file  # noqa: E402

T, E0, N0 = 500.0, 0.0, 0.0
FEATURES = {"version": 1, "groups": [
    {"kind": "bench", "source": "osm", "mount": "ground", "id": ["a", "b", "c"], "xy": [10.0, 20.0, 510.0, 20.0, 30.0, 40.0],
     "heading": [90, None, 180], "headingFrom": "street", "variant": [None, "backless", None]},
    {"kind": "manhole", "source": "dtmpoints", "mount": "ground", "id": ["m"], "xy": [520.0, 30.0]},
    {"kind": "clock", "source": "osm", "mount": "ground", "id": [], "xy": []}]}


def ground(xs, ys):
    """200 m, a metre higher east of 500, none past x = 515."""
    z = np.where(np.asarray(xs) < 500, 200.0, 201.0)
    return np.where(np.asarray(xs) > 515, np.nan, z)


def poles(*recs, kind="catenary_pole"):
    """A group of supports: (x, y, edge, span, side, lat[, also])."""
    return {"kind": kind, "source": "rule:placement", "mount": "ground", "id": [f"{kind}{i}" for i in range(len(recs))],
            "xy": [v for r in recs for v in r[:2]], "edge": [r[2] for r in recs], "span": [r[3] for r in recs],
            "side": [r[4] for r in recs], "lat": [r[5] for r in recs], "also": [r[6] if len(r) > 6 else None for r in recs]}


class Hangs(unittest.TestCase):
    # (track 7 along x at a rail of 200 m, track 8 beside it at 200.05; the ground at 200 m, a slope's 210 where asked)
    rail = staticmethod(lambda e, m: {7: 200.0, 8: 200.05}.get(e))

    def hz(self, groups, zs=None, under=None):
        zs = zs or [[200.0] * len(g["id"]) for g in groups]
        got, n = tf.hangs(groups, zs, self.rail, under)
        return got, n

    def test_a_span_hangs_over_its_rail_and_a_pole_on_a_slope_holds_it_over_its_foot(self):
        g = poles((6, 5, 7, 6, 1, 5), (6, -5, 7, 6, -1, 5))
        got, n = self.hz([g])
        self.assertEqual(got[0][0], [206.74, 206.74])
        got, _ = self.hz([g], [[210.0, 200.0]])
        self.assertEqual(got[0][0], [211.0, 206.74])          # (the slope's pole: 1 m over its foot; the other the span's)
        # (a wall's top just under the span: the rope at its own height, not lifted)
        got, _ = self.hz([g], [[206.3, 200.0]])
        self.assertEqual(got[0][0], [206.74, 206.74])
        got, _ = self.hz([g], [[206.5, 200.0]])
        self.assertEqual(got[0][0], [207.5, 206.74])
        # (a wall rosette and an air node hold the span at its height, whatever the ground under them)
        got, _ = self.hz([poles((6, 5, 7, 6, 1, 5), kind="wall_rosette"), poles((6, -5, 7, 6, -1, 5), kind="catenary_node")], [[210.0], [210.0]])
        self.assertEqual((got[0][0], got[1][0]), ([206.74], [206.74]))

    def test_a_gates_span_hangs_between_its_legs(self):
        # (#1234: at a span's 6.74 m it ran over a portal's beam)
        for style, want in (("gate:portal", 205.9), ("gate:arch", 206.05), ("gate:twin", 206.05), ("span", 206.74)):
            g = {**poles((6, 5, 7, 6, 1, 5), (6, -5, 7, 6, -1, 5)), "style": [style, style]}
            self.assertEqual(self.hz([g])[0][0][0], [want, want])

    def test_an_arch_names_the_next_one_its_feeder_lines_run_to(self):
        def gate(x, style="gate:arch"):
            return [((x, y, 7, x, 1 if y > 0 else -1, 5), [[x, -y]], style) for y in (5, -5)]
        every = gate(6) + gate(46) + gate(130) + gate(150, "gate:portal") + gate(170)
        g = {**poles(*(p for p, _, _ in every)), "ties": [t for _, t, _ in every], "style": [s for _, _, s in every]}
        got = tf.gate_lines([g], {0: [206.05] * 10})[0]
        self.assertEqual([len(t) for t in got], [2, 2, 1, 1, 2, 2, 1, 1, 1, 1])   # (84 m is too far; a portal carries none)
        self.assertEqual(got[0][1], [46.0, -5.0, 46.0, 5.0, 206.05])
        self.assertEqual(got[4][1][0], 170.0)

    def test_no_span_under_a_structure_off_the_track_or_from_a_lone_anchor_too_far_for_an_arm(self):
        g = poles((6, 5, 7, 6, 1, 5), (6, -5, 7, 6, -1, 5), (30, 5, 7, 30, 1, 5), (30, -5, 7, 30, -1, 5))
        got, n = self.hz([g], under=lambda e, m: 26 <= m <= 34)
        self.assertEqual(got[0][0], [206.74, 206.74, None, None])
        self.assertEqual(n["spans under a structure (the wire hangs from it)"], 1)
        got, _ = self.hz([poles((6, 5, 9, 6, 1, 5))])                  # (a track with no height)
        self.assertEqual(got[0][0], [None])
        got, n = self.hz([poles((6, 9.5, 7, 6, 1, 9.5), (30, 8, 7, 30, 1, 8))])   # (lone anchors: an arm reaches 9 m)
        self.assertEqual((got[0][0], n["lone anchors too far for an arm"]), ([None, 206.74], 1))

    def test_one_span_over_two_tracks_hangs_at_the_higher_and_carried_spans_get_their_own(self):
        g = poles((10, 5, 7, 10, 1, 5, [[8, 10, 1, 8]]), (10, -8, 7, 10, -1, 8, [[8, 10, -1, 5]]))
        got, n = self.hz([g])
        self.assertEqual(got[0][0], [206.79, 206.79])                  # (track 8's span is 5 cm higher: both at it)
        self.assertEqual(got[0][1], [[[8, 10, 1, 8, 206.79]], [[8, 10, -1, 5, 206.79]]])
        self.assertEqual(n["spans over several tracks at their highest"], 1)

    def test_a_span_hangs_over_the_rail_as_the_tiles_draw_it(self):
        # (an edge of two points 10 m apart along x; its heights every 2 m step 0.35 m down at 6 m. The tracks layer
        # has a point where the profile bends (tools/tile_tracks.py edge_points, #1407), so the drawn rail takes the
        # step from 4 m to 6 m as the samples do; with the edge's two points alone it ran straight, 199.79 at 6 m)
        graph = {"edges": {"xy": [[0, 0, 10000, 0]]}}
        heights = {"step": 2.0, "z": [[200000, 200000, 200000, 199650, 199650, 199650]]}
        drawn, samples = tf.drawn_rails(heights, graph), tf.rails(heights)
        self.assertAlmostEqual(drawn(0, 6.0), 199.65, places=2)
        self.assertAlmostEqual(drawn(0, 5.0), 199.825, places=3)
        self.assertAlmostEqual(samples(0, 6.0), 199.65, places=2)
        self.assertIsNone(drawn(5, 1.0))

    def test_the_tiles_get_the_heights_as_columns(self):
        features = {"version": 1, "groups": [poles((6, 5, 7, 6, 1, 5), (6, -5, 7, 6, -1, 5, [[8, 6, -1, 2]]))]}
        out = tf.cut(features, ground, T, E0, N0, rail=self.rail)
        north, south = out[(0, 0)][0], out[(0, -1)][0]
        # (the pole south also carries track 8's span alone, 2 m off it, 5 cm higher: its own height, the pair's for
        # the span over track 7, whichever tile each pole lies in)
        self.assertEqual((north["hz"], north["also"]), ([206.74], [None]))
        self.assertEqual((south["hz"], south["also"]), ([206.74], [[[8, 6, -1, 2, 206.79]]]))

    def test_a_junctions_web_goes_to_the_page_with_its_heights(self):
        import overhead_webs
        import features
        track = [[(0.0, 0.0), (40.0, 0.0)]]
        known = [(6.0, 5.0, False, {"sid": "ti:1", "source": "dtm-ti-wms"}), (6.0, -5.0, False, {"sid": "ti:2", "source": "dtm-ti-wms"})]
        web = {"id": "web@6,0", "name": "t", "source": "", "knots": [], "ropes": [["ti:1", "ti:2"]], "posts": {}, "none": []}
        recs = features.records(features.pack(overhead_webs.apply([], [web], track, known)))   # (as through the city's file)
        over = tf.wire_over({"edges": {"xy": [[0, 0, 40000, 0]]}}, {"h": {}, "step": 2.0, "unit": 0.001, "normal": 5.34})
        out = tf.cut({"version": 1, "groups": features.pack(recs)}, ground, T, E0, N0, rail=lambda e, m: 200.0, over=over)
        got = {g["kind"]: g for groups in out.values() for g in groups}
        rope = got["catenary_rope"]
        self.assertEqual(rope["p"], [[6.0, 5.0, 206.74, 6.0, 0.0, 205.64, 6.0, -5.0, 206.74]])
        self.assertEqual(rope["hung"], [[[1, 0, 6.0, 205.34, 1.0, 0.0]]])
        self.assertEqual((rope["tied"], got["catenary_pole"]["rope"]), ([["pole", "pole"]], [206.74]))
        self.assertFalse({"line", "ends", "holds", "web"} & (set(rope) | set(got["catenary_pole"])))   # (the build's own)

    def test_a_pole_that_only_a_web_hangs_from_stands_on_the_structure_of_the_wire_nearest_it(self):
        # (two tracks, edge 0 on a bridge 12 m over the ground, edge 1 on the ground: a pole by each, neither with a track of
        # its own; the poles of nábřeží Kapitána Jaroše stood 10 m under the deck, #1234)
        rope = {"kind": "catenary_rope", "source": "truth", "mount": "air", "id": ["r"], "xy": [30.0, 20.0], "web": ["w"],
                "line": [[10.0, 20.0, 50.0, 20.0]], "ends": [["a", "b"]], "tied": [["pole", "pole"]], "holds": [[[0, 5.0, 6.0, 1], [1, 5.0, 34.0, 1]]]}
        poles = {"kind": "catenary_pole", "source": "truth", "mount": "ground", "id": ["a", "b", "c"], "xy": [10.0, 20.0, 50.0, 20.0, 12.0, 20.0],
                 "edge": [None, None, None], "span": [None, None, None], "also": [None, None, None], "web": ["w", "w", None]}
        over = tf.wire_over({"edges": {"xy": [[16000, 0, 0, 40000], [44000, 0, 0, 40000]]}}, {"h": {}, "step": 2.0, "unit": 0.001, "normal": 5.34})
        out = tf.cut({"version": 1, "groups": [rope, poles]}, ground, T, E0, N0, rail=lambda e, m: {0: 212.0, 1: 200.1}.get(e), over=over)
        got = next(g for groups in out.values() for g in groups if g["kind"] == "catenary_pole")
        self.assertEqual((got["gz"], got["on"]), ([212.0 - tf.FOOT, 200.0, 200.0], ["track", "ground", "ground"]))   # (`c` is in no web)
        self.assertEqual(got["rope"], [218.74, 206.84, None])


class Cut(unittest.TestCase):
    def test_a_groups_records_go_to_their_tiles_with_their_columns_and_the_ground_under_each(self):
        out = tf.cut(FEATURES, ground, T, E0, N0)
        self.assertEqual(sorted(out), [(0, 0), (1, 0)])
        west, = out[(0, 0)]
        self.assertEqual((west["kind"], west["id"], west["xy"]), ("bench", ["a", "c"], [10.0, 20.0, 30.0, 40.0]))
        self.assertEqual((west["heading"], west["variant"], west["gz"]), ([90, 180], [None, None], [200.0, 200.0]))
        self.assertEqual(west["headingFrom"], "street")              # (a group's own word, not a column)
        east = {g["kind"]: g for g in out[(1, 0)]}
        self.assertEqual((east["bench"]["id"], east["bench"]["variant"], east["bench"]["gz"]), (["b"], ["backless"], [201.0]))
        self.assertEqual(east["manhole"]["gz"], [None])               # (off the tiles' ground)
        self.assertNotIn("clock", {g["kind"] for gs in out.values() for g in gs})   # (a group with no record)

    def test_a_bicycle_parkings_stands_side_by_side_each_on_its_ground(self):
        # (#720: six places, three stands 1 m apart along its front, facing north, at 499 m; no capacity: one stand. Past
        # x 500 the ground 0.2 m higher: the east stand on it; 1 m higher, another level: at the record's height. A record
        # 2 m over the ground keeps its stands 2 m over it)
        f = {"version": 1, "groups": [{"kind": "bicycle_parking", "source": "osm", "mount": "ground", "id": ["p", "q"],
                                       "xy": [499.0, 20.0, 30.0, 40.0], "heading": [0, 90], "capacity": [6, None]}]}
        kerb = lambda xs, ys: np.where(np.asarray(xs) < 500, 200.0, 200.2)   # noqa: E731
        g, = tf.cut(f, kerb, T, E0, N0)[(0, 0)]
        self.assertEqual(g["stands"], [[500.0, 20.0, 200.2, 499.0, 20.0, 200.0, 498.0, 20.0, 200.0], [30.0, 40.0, 200.0]])
        g, = tf.cut(f, ground, T, E0, N0)[(0, 0)]
        self.assertEqual(g["stands"][0][2::3], [200.0, 200.0, 200.0])
        lifted = tf.stands(f["groups"][0], np.array([202.0, 200.0]), np.array([200.0, 200.0]), kerb)
        self.assertEqual(lifted[0][2::3], [202.2, 202.0, 202.0])

    def test_a_shelters_stop_is_named_beside_it(self):
        f = {"version": 1, "groups": [{"kind": "shelter", "source": "zps", "mount": "ground", "id": ["s", "t", "u"],
                                       "xy": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0], "stop": ["U1Z1P", None, "U9Z9P"]}]}
        g, = tf.cut(f, ground, T, E0, N0, {"U1Z1P": "Na Knížecí"})[(0, 0)]
        self.assertEqual((g["stop"], g["name"]), (["U1Z1P", None, "U9Z9P"], ["Na Knížecí", None, None]))
        self.assertNotIn("name", tf.cut(FEATURES, ground, T, E0, N0, {})[(0, 0)][0])    # (a group with no stop)

    def test_a_support_stands_on_its_tracks_structure_where_the_rail_is_over_the_ground(self):
        # (edge 0 a deck 12 m over the ground from 20 m along it, edge 1 in a cutting 3 m under it, edge 2 without heights)
        heights = {"step": 10.0, "z": [[200000, 200000, 212000, 212000], [197000, 197000], None]}
        f = {"version": 1, "groups": [
            {"kind": "catenary_pole", "source": "rule:placement", "mount": "ground", "id": ["on", "deck", "half", "cut", "none", "x"],
             "xy": [10.0, 20.0, 30.0, 20.0, 50.0, 20.0, 70.0, 20.0, 90.0, 20.0, 110.0, 20.0],
             "edge": [0, 0, 0, 1, 2, None], "span": [5.0, 25.0, 15.0, 5.0, 5.0, None]},
            {"kind": "manhole", "source": "dtmpoints", "mount": "ground", "id": ["m"], "xy": [30.0, 20.0]}]}
        log = Counter()
        poles, manhole = tf.cut(f, ground, T, E0, N0, rail=tf.rails(heights), log=log)[(0, 0)]
        # (on the ground at 200 m; on the deck its foot FOOT under the 212 m rail; half way up the ramp the rail is 206 m,
        # more than STAND over the ground: on the ramp; in the cutting on the ground, counted; no heights, no edge: the ground)
        self.assertEqual(poles["gz"], [200.0, 212.0 - tf.FOOT, 206.0 - tf.FOOT, 200.0, 200.0, 200.0])
        self.assertEqual(poles["on"], ["ground", "track", "track", "ground", "ground", "ground"])
        self.assertEqual(log, Counter({("track", "rule:placement"): 2, ("over", "rule:placement"): 1}))
        self.assertEqual((manhole["gz"], "on" in manhole), ([200.0], False))   # (not a support: the ground's, no `on`)
        self.assertEqual(tf.cut(f, ground, T, E0, N0)[(0, 0)][0]["gz"], [200.0] * 6)   # (no heights given: the ground's)

    def test_bridge_lamp_keeps_its_shared_mast_coordinates_when_cut(self):
        pole = poles((500, 10, 0, 20, 1, 7))
        light = {"kind": "light_on_pole", "source": "dtmpoints", "mount": "ground", "xy": [500.05, 10],
                 "id": ["light"], "lamp": ["lantern"], "lampBy": ["fact"], "mast": [[500, 10]]}
        features = {"version": 1, "groups": [pole, light]}
        support, lamp = tf.cut(features, ground, T, E0, N0, rail=lambda e, m: 215.0)[1, 0]
        self.assertEqual(lamp["mast"], [support["xy"]])
        self.assertEqual(support["gz"], [215.0 - tf.FOOT])
        self.assertEqual(lamp["lamp"], ["lantern"])

    def test_a_point_lies_on_a_deck_over_the_water_or_by_the_answers(self):
        # (a deck 210 m high over x 20-60 of the 200 m ground: water under it from x 20 to 40, a surveyed road from 40 to 60;
        # the area at level 1 a road deck, at level 0 a water area and a road; a shelter's point and a support stay out)
        sq = lambda x0, x1, z, l, c: {"l": l, "c": c, "r": [[x0, 0, z], [x1, 0, z], [x1, 40, z], [x0, 40, z]]}   # noqa: E731
        decks = tf.Decks([sq(20, 60, 210.0, 1, "road"), sq(20, 40, 199.0, 0, "water"), sq(40, 60, 200.0, 0, "road")])
        f = {"version": 1, "groups": [
            {"kind": "manhole", "source": "dtmpoints", "mount": "ground", "id": ["off", "water", "street", "said", "low"],
             "xy": [10.0, 20.0, 30.0, 20.0, 50.0, 20.0, 55.0, 20.0, 30.0, 20.0]},
            {"kind": "catenary_pole", "source": "dtm-ti-wms", "mount": "ground", "id": ["p"], "xy": [30.0, 20.0]}]}
        low = lambda xs, ys: np.where(np.asarray(xs) == 30, 209.0, 200.0)   # noqa: E731  (the 5th point: ground 1 m under the deck)
        log = Counter()
        cover, pole = tf.cut(f, ground, T, E0, N0, log=log, decks=decks, facts={"said": "deck"})[(0, 0)]
        self.assertEqual(cover["gz"], [200.0, 210.02, 200.0, 210.02, 210.02])
        self.assertEqual(cover["on"], ["ground", "deck", "ground", "deck", "deck"])
        self.assertEqual(log, Counter({("deck", "open", "cover"): 2, ("ground", "street", "cover"): 1, ("deck", "fact", "cover"): 1}))
        self.assertEqual((pole["gz"], "on" in pole), ([200.0], False))   # (a support has its own rule: none without heights)
        # (a lamp the orthophoto's reading found is on the deck, over a street too: the photo shows the upper level)
        lamp = {"kind": "light_on_pole", "source": "lamps-found", "mount": "ground", "id": ["read"], "xy": [50.0, 20.0]}
        lamp = tf.cut({"version": 1, "groups": [lamp]}, ground, T, E0, N0, decks=decks)[(0, 0)][0]
        self.assertEqual((lamp["gz"], lamp["on"]), ([210.02], ["deck"]))
        near = tf.cut(f, low, T, E0, N0, decks=decks)[(0, 0)][0]
        self.assertEqual(near["gz"][1], 209.0)   # (a deck within DECK_OVER of the ground there: the ground's)
        near = tf.cut(f, low, T, E0, N0, decks=decks, facts={"water": "deck"})[(0, 0)][0]
        self.assertEqual((near["gz"][1], near["on"][1]), (210.02, "deck"))   # (but an answer is an answer: #1638)

    def test_a_rails_height_between_its_samples(self):
        rail = tf.rails({"step": 2.0, "z": [[100000, 101000, 103000], [150000], [], None]})
        self.assertEqual((rail(0, 0), rail(0, 1), rail(0, 3), rail(0, 9)), (100.0, 100.5, 102.0, 103.0))
        self.assertEqual((rail(1, 7), rail(2, 1), rail(3, 1), rail(9, 1), rail(None, 1), rail(0, None)), (150.0, None, None, None, None, None))

    def test_a_column_is_a_list_as_long_as_the_ids(self):
        g = {"kind": "x", "id": ["a", "b"], "xy": [0, 0, 1, 1], "heading": [1, 2], "headingFrom": ["s", "t"], "note": [1, 2, 3]}
        self.assertEqual(tf.columns(g), ["id", "heading", "headingFrom"])

    def test_a_tiles_file_is_a_feature_file_of_its_records(self):
        out = tf.cut(FEATURES, ground, T, E0, N0)
        blob = tile_file.pack({"tile": "e0_n0", "layer": "features", "graph": "cafe", "version": 1, "groups": out[(0, 0)]}, b"")
        header, payload = tile_file.unpack(blob)
        self.assertEqual((header["version"], header["groups"][0]["id"], payload), (1, ["a", "c"], b""))


if __name__ == "__main__":
    unittest.main()
