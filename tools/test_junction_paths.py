# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_paths.py: a path over a kerb, an island or a platform is found, one beside it is not, and a shape no car
drives is told from a turn (#1505).

    python -P -E tools/test_junction_paths.py
"""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_paths as jp  # noqa: E402


class Ground:
    """A road 40 m square with a sidewalk south of y = -10 and an island by its middle; nothing surveyed east of x = 20."""

    def at(self, x, y):
        out = np.where(y < -10, 2, 1)
        return np.where((np.abs(x) < 2) & (np.abs(y) < 1), 0, out).astype(np.uint8)

    def covers(self, x, y):
        return x < 20


def line(*p):
    return np.asarray(p, float)


def arc(r, a, b, n=40):
    t = np.radians(np.linspace(a, b, n))
    return np.stack([r * np.cos(t), r * np.sin(t)], axis=1)


class Paths(unittest.TestCase):
    def faults(self, q, **kw):
        got, seen = jp.check([q], Ground(), **kw)
        self.assertEqual(seen, [0])
        return set(got.get(0, ()))

    def test_beside_everything(self):
        self.assertEqual(self.faults(line((-15, 5), (15, 5))), set())

    def test_the_middle_over_an_island(self):
        self.assertEqual(self.faults(line((-15, 0), (15, 0))), {"middle over an island or green"})

    def test_a_track_body_is_no_island(self):
        track = shapely.STRtree([shapely.LineString([(0, -20), (0, 20)])])
        self.assertEqual(self.faults(line((-15, 0), (15, 0)), tracks=track), set())

    def test_a_cars_side_over_a_kerb(self):
        self.assertEqual(self.faults(line((-15, -9.5), (15, -9.5))), {"side over a sidewalk"})
        self.assertEqual(self.faults(line((-15, -9.3), (15, -9.3))), set())     # (0.7 m from it: close, and no wheel on it)

    def test_a_bridges_end_and_the_corner_before_it(self):
        class Bridge(Ground):
            def at(self, x, y):
                return np.where(y > 20, 0, super().at(x, y)).astype(np.uint8)     # (the deck: nobody surveyed it)
        got, seen = jp.check([line((-15, -16), (-15, 26))], Bridge())
        self.assertEqual((set(got[0]), seen), ({"middle over a sidewalk"}, [0]))

    def test_a_stop_raised_in_the_roadway(self):
        self.assertEqual(self.faults(line((-15, 5), (15, 5)), platforms=[shapely.box(-3, 4, 3, 6)]), set())

    def test_a_platform(self):
        self.assertEqual(self.faults(line((-15, 0), (15, 0)), platforms=[shapely.box(-2, -1, 2, 1)]),
                         {"over a stop's platform", "middle over an island or green"})

    def test_a_lane_that_ends_off_the_road_is_its_lanes_fault(self):
        self.assertEqual(self.faults(line((-15, -10.4), (-15, 5))), {"lane's end off the road"})

    def test_off_the_survey_is_not_looked_at(self):
        got, seen = jp.check([line((0, 5), (30, 5)), None], Ground())
        self.assertEqual((got, seen), ({}, []))

    def test_where_nobody_surveyed_nothing_is_said(self):
        class Bare(Ground):
            def at(self, x, y):
                return np.where(np.abs(x) < 4, 1, 0).astype(np.uint8)     # (a corridor of road, and nothing known beside it)
        got, seen = jp.check([line((0, -15), (0, 15)), line((0, 5), (15, 5)), line((-15, 5), (15, 5))], Bare())
        self.assertEqual((got, seen), ({}, [0]))

    def test_a_path_that_begins_on_a_sidewalk_is_looked_at(self):
        self.assertEqual(self.faults(line((-15, -16), (-15, 5))), {"middle over a sidewalk", "lane's end off the road"})

    def test_shapes(self):
        self.assertEqual(self.faults(line((-10, 3), (0, 3), (0, 14))), {"kink"})
        self.assertEqual(self.faults(arc(8, 0, 90) + 5), set())          # (a turn)
        x = np.linspace(-12, 12, 60)
        self.assertIn("s-bend", self.faults(np.stack([x, 5 + 3 * np.tanh(x / 3)], axis=1)))

    def test_a_shift_over_one_lane_is_no_s_bend(self):
        x = np.linspace(-15, 15, 60)
        self.assertEqual(self.faults(np.stack([x, 6 + 1.6 * np.tanh(x / 8)], axis=1)), set())


def read_junction(arrows, o=(0.0, 0.0), way=(0.0, 1.0), half=8.0):
    """A junction's reading with one arm, cars in northwards on lanes 3 m wide from the ruler's 0 on."""
    strips = [["drive", "out", -3.0, 0.0, "paint", ""]] + [["drive", "in", 3.0 * i, 3.0 * i + 3, "paint", a] for i, a in enumerate(arrows)]
    return {"id": "0,0", "frames": {"A": {"o": list(o), "in": list(way), "half": half}}, "arms": {"A": {"q": "clear", "strips": strips}}}


class Arrows(unittest.TestCase):
    P = {7: line((1, -60), (1, -1)), 8: line((1, 20), (1, 60)), 9: line((-40, 3), (40, 3))}     # (the arm's street, the one beyond, one across)

    def marks(self, doc, into):
        return jp.read_marks({"junctions": [doc]}, self.P, into)

    def test_an_arm_is_found_by_its_place(self):
        got, n = self.marks(read_junction(["left", "through+right"]), {(7, 1): [0, 1], (7, -1): [2], (8, 1): [3, 4], (9, 1): [5, 6]})
        self.assertEqual(got, {(7, 1): ([{"left"}, {"through", "right"}], "0,0")})
        self.assertEqual(n["of them taken"], 1)

    def test_another_count_of_lanes_is_not_taken(self):
        got, n = self.marks(read_junction(["left", "through"]), {(7, 1): [0]})
        self.assertEqual((got, n["of them another count of lanes than the division's"]), ({}, 1))

    def test_no_arrow_says_nothing(self):
        self.assertEqual(self.marks(read_junction(["none", "?"]), {(7, 1): [0, 1]}), ({}, {}))

    def test_two_edges_side_by_side_share_the_arm(self):
        P = {1: line((1, -60), (1, -1)), 2: line((5, -60), (5, -1))}
        got, _ = jp.read_marks({"junctions": [read_junction(["left", "through", "right"])]}, P, {(1, 1): [0, 1], (2, 1): [2]})
        self.assertEqual({k: v[0] for k, v in got.items()}, {(1, 1): [{"left"}, {"through"}], (2, 1): [{"right"}]})


class Sets(unittest.TestCase):
    """Two files of junctions read, those at the tram's tracks and those beyond (#1505): every count is told apart by the set."""

    def test_the_counts_of_each_set_and_of_both(self):
        docs = [{**read_junction(["left", "right"], o=(x, 0.0)), "id": f"{x},0", "set": s, "never": [["A", "A", "island"]]}
                for x, s in ((0.0, "tram"), (100.0, "corridors"), (200.0, "corridors"))]
        P = {k: line((x + 1, -60), (x + 1, -1)) for k, x in enumerate((0, 100, 200))}
        got, n = jp.read_marks({"junctions": docs}, P, {(k, 1): [2 * k, 2 * k + 1] for k in P})
        self.assertEqual((len(got), n["of them taken"], {s: v["of them taken"] for s, v in n["by set"].items()}), (3, 3, {"tram": 1, "corridors": 2}))
        got, c = jp.read_closed({"junctions": docs}, P, {(k, 1): [k] for k in P}, {(k, -1): [k] for k in P})
        self.assertEqual({s: v["ways read as closed"] for s, v in c["by set"].items()}, {"tram": 1, "corridors": 2})
        both = jp.with_counts(n, c)
        self.assertEqual((both["ways read as closed"], both["by set"]["corridors"]["of them taken"], both["by set"]["corridors"]["ways read as closed"]), (3, 2, 2))
        self.assertEqual({k: v["set"] for k, v in jp.read_mouths({"junctions": docs}, P).items()}, {(0, 1): "tram", (1, 1): "corridors", (2, 1): "corridors"})

    def test_the_junctions_beyond_are_found_by_their_node(self):
        reading = {"junctions": [{"node": 11, "set": "tram"}, {"node": 13, "set": "corridors"}]}
        recs = [{"id": 5, "nodes": [0, 1]}, {"id": 6, "nodes": [2, 3]}]
        self.assertEqual(jp.read_beyond(reading, recs, [10, 11, 12, 13]), {6})
        self.assertIsNone(jp.read_beyond({"junctions": reading["junctions"][:1]}, recs, [10, 11, 12, 13]))
        n = jp.tally({0: {"kink": (1, 2)}, 1: {"s-bend": (3, 4)}}, [0, 1], {0: 5, 1: 6}, {5: ["9"], 6: []}, beyond={6})
        self.assertEqual((n["junctions on the tram network"]["kink"], n["junctions read beyond it"]["kink"], n["junctions read beyond it"]["s-bend"]), (1, 0, 1))
        self.assertNotIn("junctions read beyond it", jp.tally({}, [0], {0: 5}, {}))


class SeveralStreets(unittest.TestCase):
    def test_edges_in_a_row_are_one_street_the_last_counts(self):
        P = {1: line((1, -60), (1, -9)), 2: line((1, -9), (1, -1))}
        got, _ = jp.read_marks({"junctions": [read_junction(["left", "right"])]}, P, {(1, 1): [0, 1], (2, 1): [2, 3]})
        self.assertEqual(list(got), [(2, 1)])

    def test_a_lane_belongs_to_the_street_it_lies_on(self):
        doc = read_junction(["right"])
        s = doc["arms"]["A"]["strips"][0]
        P = {1: line((1, -60), (1, -1)), 2: line((7, -60), (7, -1))}
        got, _ = jp.read_marks({"junctions": [doc]}, P, {(1, 1): [0], (2, 1): [2]})
        near = 1 if abs((s[2] + s[3]) / 2 - 1) < abs((s[2] + s[3]) / 2 - 7) else 2
        self.assertEqual(got, {(near, 1): ([{"right"}], "0,0")})


class Mouths(unittest.TestCase):
    P = {1: line((1, -60), (1, -1))}

    def test_the_lanes_of_a_street_in_the_city_s_metres(self):
        got = jp.read_mouths({"junctions": [read_junction(["left", "right"])]}, self.P)
        self.assertEqual(list(got), [(1, 1)])
        m = got[(1, 1)]
        self.assertEqual((m["at"], [(k, w, x, wide, a) for k, w, (x, _), wide, _, a in m["lanes"]]),
                         ((0.0, -4.0), [("drive", "out", -1.5, 3.0, ""), ("drive", "in", 1.5, 3.0, "left"), ("drive", "in", 4.5, 3.0, "right")]))

    def test_two_carriageways_have_each_its_own_way_s_lanes(self):
        P = {1: line((3, -60), (3, -1)), 2: line((-2, -1), (-2, -60))}
        got = jp.read_mouths({"junctions": [read_junction(["left", "right"])]}, P, {(1, 1), (2, 1)})
        self.assertEqual({k: [x[1] for x in v["lanes"]] for k, v in got.items()}, {(1, 1): ["in", "in"], (2, -1): ["out"]})

    def test_a_guessed_lane_is_not_handed_over(self):
        doc = read_junction(["left", "right"])
        strips = doc["arms"]["A"]["strips"]
        strips[1][4] = "guess"
        m = jp.read_mouths({"junctions": [doc]}, self.P)[(1, 1)]
        self.assertEqual(([x[1:2] + x[5:] for x in m["lanes"]], m["guessed"]), ([["out", ""], ["in", "right"]], 1))
        for s in strips:
            s[4] = "guess"
        self.assertEqual(jp.read_mouths({"junctions": [doc]}, self.P), {})

    def test_the_way_of_a_street_s_only_lane_is_the_map_s(self):
        doc = read_junction([])
        for ways, want in (({(1, 1), (1, -1)}, "both"), ({(1, -1)}, "out"), (None, "out")):
            got = jp.read_mouths({"junctions": [doc]}, self.P, ways)
            self.assertEqual([x[1] for m in got.values() for x in m["lanes"]], [want])
        doc = read_junction(["left"])
        got = jp.read_mouths({"junctions": [doc]}, self.P, {(1, 1), (1, -1)})[(1, 1)]
        self.assertEqual([x[1] for x in got["lanes"]], ["out", "in"])

    def test_a_street_s_only_lane_read_both_ways_has_the_map_s_one_way(self):
        doc = read_junction([])
        for way in ("both", "?"):
            doc["arms"]["A"]["strips"][0][1] = way
            self.assertEqual([x[1] for x in jp.read_mouths({"junctions": [doc]}, self.P, {(1, 1)})[(1, 1)]["lanes"]], ["in"])

    def test_a_lane_against_the_one_way_is_the_street_s_beside(self):
        # (the arm's lanes in at 0 to 6 are the street's, drawn at 3; the lane out at -3 to 0 is of the carriageway beside)
        P = {1: line((3, -60), (3, -1))}
        doc = read_junction(["left", "right"])
        got = jp.read_mouths({"junctions": [doc]}, P, {(1, 1)})[(1, 1)]
        self.assertEqual(([x[1] for x in got["lanes"]], got["guessed"], got["against"]), (["in", "in"], 0, 1))
        # (a guessed lane against it is not one the street lacks)
        doc["arms"]["A"]["strips"][0][4] = "guess"
        got = jp.read_mouths({"junctions": [doc]}, P, {(1, 1)})[(1, 1)]
        self.assertEqual((len(got["lanes"]), got["guessed"], got["against"]), (2, 0, 1))
        # (only lanes against it: the street's own was not read)
        self.assertEqual(jp.read_mouths({"junctions": [read_junction([])]}, P, {(1, 1)}), {})
        # (two-way by the map: both ways' lanes are its own; and a cycle strip may run against a one-way)
        self.assertEqual(len(jp.read_mouths({"junctions": [doc]}, P, {(1, 1), (1, -1)})[(1, 1)]["lanes"]), 2)
        doc["arms"]["A"]["strips"][0] = ["cycle", "out", -1.5, 0.0, "paint", ""]
        self.assertEqual([x[0] for x in jp.read_mouths({"junctions": [doc]}, P, {(1, 1)})[(1, 1)]["lanes"]], ["cycle", "drive", "drive"])

    def test_a_road_read_two_way_that_the_map_has_one_way_is_left_out(self):
        P = {1: line((0, -60), (0, -1))}       # (drawn between the lane out and the lane in)
        doc = {"junctions": [read_junction(["through"])]}
        self.assertEqual(jp.read_mouths(doc, P, {(1, 1)}), {})
        # (over the tram's other track the lane is not the road's half: cars drive on the track of their own way alone)
        jp.tracks_at(doc, {5: line((-1.5, -60), (-1.5, 10)), 6: line((1.5, -60), (1.5, 10))})
        self.assertEqual([x[:2] for x in jp.read_mouths(doc, P, {(1, 1)})[(1, 1)]["lanes"]], [["rails", "in"]])

    def test_an_arm_under_road_works_hands_nothing_over(self):
        doc = read_junction(["left", "right"])
        doc["never"] = [["A", "A", "island"]]
        doc["arms"]["A"]["works"] = 1
        self.assertEqual(jp.read_mouths({"junctions": [doc]}, self.P), {})
        got, n = jp.read_marks({"junctions": [doc]}, self.P, {(1, 1): [0, 1]})
        self.assertEqual((got, n["of them under road works or temporary marking, not taken"]), ({}, 1))
        got, n = jp.read_closed({"junctions": [doc]}, self.P, {(1, 1): [0]}, {(1, -1): [0]})
        self.assertEqual((got, n["ways closed to the reader under road works or temporary marking, not taken"]), ({}, 1))

    def test_a_lane_of_a_road_no_car_may_drive_is_that_road_s(self):
        # (the street's line runs in its lane out, the lane in lies on a car park's aisle beside it)
        P, ways = {1: line((-1.5, -60), (-1.5, -1)), 2: line((1.7, -60), (1.7, -1))}, {(1, 1), (1, -1)}
        doc = read_junction(["left"])
        got = jp.read_mouths({"junctions": [doc]}, P, ways)[(1, 1)]
        self.assertEqual(([x[1] for x in got["lanes"]], got["beside"]), (["both"], 1))
        # (all that was seen is the aisle's: nothing of the street's is known)
        doc["arms"]["A"]["strips"][0][4] = "guess"
        self.assertEqual(jp.read_mouths({"junctions": [doc]}, P, ways), {})
        # (one roadway the map draws twice)
        got = jp.read_mouths({"junctions": [read_junction(["left"])]}, {1: line((0, -60), (0, -1)), 2: P[2]}, ways)[(1, 1)]
        self.assertEqual((len(got["lanes"]), got["beside"]), (2, 0))

    def test_the_division_s_way_in_has_the_map_s_ways(self):
        mm = lambda *p: np.round(np.diff(np.array(p, float) * 1000, axis=0, prepend=[[0, 0]])).astype(int).ravel().tolist()  # noqa: E731
        doc = {"junctions": [read_junction([])]}
        for oneway, car, want in ((0, 1, {(1, 1): ["both"]}), (-1, 1, {(1, 1): ["out"]}), (1, 1, {}), (0, 0, {})):
            E = {"xy": [mm((90, 90), (99, 99)), mm((1, -60), (1, -1))], "car": [0, car], "psv": [0, 1], "oneway": [0, oneway]}
            self.assertEqual({k: [x[1] for x in v["lanes"]] for k, v in jp.street_ends(doc, E).items()}, want)

    def test_the_network_s_tracks_not_the_reader_s(self):
        doc = {"junctions": [read_junction(["left", "right"])]}
        n = jp.tracks_at(doc, {5: line((1.5, -60), (1.5, 10)), 6: line((3.1, -60), (3.1, 10)), 8: line((30, -60), (30, 10))})
        self.assertEqual(doc["junctions"][0]["arms"]["A"]["tracks"], [1.5, 3.1])
        self.assertEqual(n["of them with a car lane on the rails the reader does not say so of"], 1)
        # (the track on the line between two lanes makes neither a lane on the rails)
        self.assertEqual([x[0] for x in jp.read_mouths(doc, self.P)[(1, 1)]["lanes"]], ["drive", "rails", "drive"])

    def test_a_short_street_s_end_is_the_nearer_junction_s(self):
        P = {1: line((1, -30), (1, -5))}
        near, far = ({**read_junction([a], o=(0.0, y)), "id": a} for a, y in (("left", 0.0), ("right", -14.0)))
        for docs in ([near, far], [far, near]):
            self.assertEqual({k: v["id"] for k, v in jp.read_mouths({"junctions": docs}, P).items()}, {(1, 1): "left"})

    def test_two_streets_or_two_arms_are_left_out(self):
        doc = read_junction(["left"])
        self.assertEqual(jp.read_mouths({"junctions": [doc]}, {**self.P, 2: line((6, -60), (6, -1))}), {})
        two = read_junction(["left"])
        two["frames"]["B"], two["arms"]["B"] = two["frames"]["A"], two["arms"]["A"]
        self.assertEqual(jp.read_mouths({"junctions": [two]}, self.P), {})


class ReadClosed(unittest.TestCase):
    P = {7: line((1, -60), (1, -1)), 9: line((3, 0), (60, 0))}      # (a street from the south, one to the east)

    def closed(self, why, frames=None, arrows=("through",)):
        """The way from A (south) to B (east) read as closed."""
        doc = read_junction(list(arrows))
        a = doc["frames"]["A"]
        east = {**a, "in": [-1.0, 0.0], "o": [8.0, 0.0], "half": 6.0}
        doc["frames"] = {"A": a, "B": east, **(frames or {})}
        doc["never"] = [["A", "B", why]]
        return jp.read_closed({"junctions": [doc]}, self.P, {(7, 1): [0], (9, -1): [2]}, {(7, -1): [1], (9, 1): [3]})

    def test_a_way_paint_closes_is_found_by_its_streets(self):
        got, n = self.closed("arrow")
        self.assertEqual(got, {((7, 1), (9, 1)): "0,0"})
        self.assertEqual(n, {"ways read as closed": 1})

    def test_one_way_is_osm_s_to_say(self):
        self.assertEqual(self.closed("one-way"), ({}, {"ways one-way to the reader, left to OSM": 1}))

    def test_an_arrow_closes_only_what_the_arrows_read_bear_out(self):
        for arrows in (["none"], ["through", "?"], ["through", "through+right"], []):
            got, n = self.closed("arrow", arrows=arrows)
            self.assertEqual((got, n), ({}, {"ways an arrow closes to the reader, not borne out by the arrows read": 1}), arrows)
        self.assertTrue(self.closed("arrow", arrows=["left", "through"])[0])
        self.assertTrue(self.closed("island", arrows=["none"])[0])
        doc = read_junction(["right"])
        doc["frames"]["B"] = {**doc["frames"]["A"], "in": [-1.0, 0.0]}
        self.assertFalse(jp.arrows_close(doc, "A", "B"))
        self.assertTrue(jp.arrows_close({**doc, "borne": ["A-B"]}, "A", "B"))

    def test_no_left_from_beside_a_lane_straight_on(self):
        for arrows, closed in ((["through", "?"], True), (["through", "none", "none"], True), (["?", "through"], False),
                               (["left+through", "?"], False), (["none", "through"], False)):
            doc = read_junction(arrows)
            doc["frames"]["B"] = {**doc["frames"]["A"], "in": [1.0, 0.0]}
            self.assertEqual(jp.arrows_close(doc, "A", "B"), closed, arrows)
            doc["frames"]["B"]["in"] = [-1.0, 0.0]    # (to the right a slip road may lead)
            self.assertEqual(jp.arrows_close(doc, "A", "B"), False, arrows)

    def test_a_solid_line_closes_nothing(self):
        got, n = self.closed("line")
        self.assertEqual((got, n["ways a solid line closes to the reader, not acted on"]), ({}, 1))

    def test_a_street_under_two_arms_is_neither_s(self):
        doc = read_junction(["through"])
        got, n = self.closed("island", {"C": doc["frames"]["A"]})
        self.assertEqual((got, n["of them between streets not found, or under two arms"]), ({}, 1))


class WayRound(unittest.TestCase):
    def way(self, p0, p1, h0=(1, 0), h1=(1, 0)):
        import city_lanes as cl
        kn = jp.way_round(*(np.asarray(v, float) for v in (p0, h0, p1, h1)), Ground())
        return kn, cl.knotted(kn, 12)

    def test_round_an_island(self):
        kn, q = self.way((-15, 0), (15, 0))
        self.assertEqual(jp.check([q], Ground())[0], {})
        np.testing.assert_allclose((q[0], q[-1]), ((-15, 0), (15, 0)), atol=1e-6)
        self.assertLess(np.abs(q[:, 1]).max(), 3.5)              # (by its side, no further off than it must)
        self.assertLess(jp.swings(q), np.radians(120))
        self.assertIsNone(kn[0][1])
        self.assertIsNone(kn[-1][2])

    def test_its_ends_keep_the_lanes_headings(self):
        _, q = self.way((-15, 0), (5, 12), h1=(0, 1))
        a, b = q[1] - q[0], q[-1] - q[-2]
        self.assertGreater(a[0] / np.hypot(*a), 0.98)
        self.assertGreater(b[1] / np.hypot(*b), 0.98)

    def test_a_free_way_is_straight(self):
        _, q = self.way((-15, 6), (15, 6))
        self.assertLess(np.abs(q[:, 1] - 6).max(), 0.3)


class Tally(unittest.TestCase):
    def test_per_line(self):
        n = jp.tally({0: {"kink": (1, 2)}, 1: {"side over a sidewalk": (3, 4)}}, [0, 1, 2], {0: 7, 1: 8, 2: 9}, {7: ["9"], 8: ["9", "22"], 9: []})
        self.assertEqual(n["all junctions"]["paths"], 3)
        self.assertEqual(n["junctions on the tram network"]["paths"], 2)
        self.assertEqual((n["per line"]["9"]["with an obstacle's fault"], n["per line"]["9"]["kink"], n["per line"]["22"]["kink"]), (1, 1, 0))
        self.assertEqual(n["places on the tram network, the first of each"]["kink"], [[0, 1, 2]])


class Near(unittest.TestCase):
    def test_a_junction_by_a_route(self):
        rec = {"nodes": [0], "arms": [{"throat": (np.array([-5., 5.]), np.array([5., 5.]))}, {"throat": (np.array([-5., -5.]), np.array([5., -5.]))}]}
        routes = {"routes": [{"route": "9", "edges": [[0, 1]]}, {"route": "17", "edges": [[1, 1]]}]}
        tracks = {0: line((15, -50), (15, 50)), 1: line((40, -50), (40, 50))}
        (h, d, lines), = jp.near_lines([rec], [0, 0], routes, tracks)
        self.assertEqual((d, lines), (10.0, ["9"]))
        (h, d, lines), = jp.near_lines([rec], [0, 0], routes, tracks, {"tunnels": [[[0, 100]], []]})
        self.assertEqual((d, lines), (35.0, []))


if __name__ == "__main__":
    unittest.main()
