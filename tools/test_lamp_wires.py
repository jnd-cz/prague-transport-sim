# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which lamps hang on a wire over the street and which are left out of the roadway (tools/lamp_wires.py, #1089):
python -P -E tools/test_lamp_wires.py. No data needed: a street of made-up houses, 20 m from front to front."""
import contextlib
import gzip
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lamp_types as lt  # noqa: E402
import lamp_wires as lw  # noqa: E402

# the street along x, its middle y 0: pavements 3 m wide at the houses, a tram bed in the middle, an island at x 300 to 310
box = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]  # noqa: E731
AREAS = [{"c": c, "l": n, "r": r} for c, n, r in [
    ("road", 0, box(0, -7, 1000, -2)), ("road", 0, box(0, 2, 1000, 7)), ("tram", 0, box(0, -2, 1000, 2)),
    ("sidewalk", 0, box(0, 7, 1000, 10)), ("sidewalk", 0, box(0, -10, 1000, -7)), ("island", 0, box(300, -1, 310, 1)), ("road", 1, box(0, 30, 1000, 40))]]
HOUSES = [shapely.Polygon(box(0, 10, 600, 25)), shapely.Polygon(box(0, -25, 600, -10))]   # (from x 600 on the street has none)
SURFACES = lw.Surfaces(AREAS)
DRAWN = [(h, 15.0) for h in HOUSES]   # (the houses as the page draws them, m high)


def drawn(houses):
    """What lamp_wires.Walls gives of the tiles, of prisms on a ground 200 m high."""
    V = np.array([t for h, high in houses for (ax, ay), (bx, by) in zip(h.exterior.coords, h.exterior.coords[1:])
                  for t in (((ax, ay, 200), (bx, by, 200), (bx, by, 200 + high)), ((ax, ay, 200), (bx, by, 200 + high), (ax, ay, 200 + high)))])
    return lambda p, z, reach: lw.cut_level(V, z)


def town(hooks=(), tracks=(), houses=DRAWN):
    return lw.Town([h for h, _ in houses], hooks, tracks, drawn(houses), lambda xs, ys: np.full(len(xs), 200.0))


def decide(lamps, hooks=(), reading=None, photo=(), tracks=(), houses=DRAWN):
    """`lamps`: (x, y) or (x, y, what else its point says)."""
    points = [{"id": f"l{i}", "xy": p[:2], "wall": False, "on": False} | (p[2] if len(p) > 2 else {}) for i, p in enumerate(lamps)]
    return lw.decide(points, SURFACES.inside([p["xy"] for p in points]), town(hooks, tracks, houses), reading or {}, set(photo))


class Wires(unittest.TestCase):
    def test_how_far_inside_the_roadway(self):
        got = SURFACES.inside([(50, 0), (50, 6.5), (50, 5), (50, 8), (305, 0), (301.5, 1.4), (50, 35), (50, 20)])
        self.assertEqual([None if v is None else round(v, 2) for v in got], [3.0, 0.5, 2.0, None, None, 0.4, None, None])
        # (the bed and the lanes are one roadway; a pavement, an island, a road on a bridge and a yard are none)

    def test_a_hook_near_hangs_it_and_nothing_else_leaves_it_out(self):
        got = decide([(50, 0), (200, 0), (50, 8.5), (150, 6.4)], hooks=[(50, 10)])
        self.assertEqual(got[0], ("span", "hook", [50.0, -10.0, 50.0, 10.0, 0.5]))
        self.assertEqual(got[1], ("light", "roadway", None))       # (nobody has seen it: no column, its light kept)
        self.assertNotIn(2, got)                                   # (on the pavement under the hook: the rules by place)
        self.assertNotIn(3, got)                                   # (0.6 m inside: a survey's slip, not a lamp in the road)
        self.assertEqual(decide([(50, 6.4)], hooks=[(50, 10)])[0][:2], ("span", "hook"))   # (with a hook it is one)

    def test_what_stands_by_a_support_or_a_house_stays(self):
        self.assertEqual(decide([(50, 0, {"on": True}), (200, 0, {"on": True})], hooks=[(50, 10)]), {})

    def test_the_reading_goes_first(self):
        words = {"l0": "gone", "l1": "stands", "l2": "span", "l3": "gone", "l4": "stands", "l5": "off", "l6": "off", "l7": "off"}
        got = decide([(50, 0), (200, 0), (400, 8.5), (450, 8.5), (100, 0), (150, 0), (250, 1, {"wall": True}), (300, 8.5)], hooks=[(50, 10), (100, 10), (150, 10)], reading=words)
        self.assertEqual(got[0], ("none", "gone", None))
        self.assertEqual(got[5], ("light", "off", None))           # (the lamp stands a few metres off: no wire for all the hook, its light kept)
        self.assertEqual(got[6], ("light", "off", None))           # (so of one the archive has on a building)
        self.assertNotIn(7, got)                                   # (off the road: the rules by place)
        self.assertNotIn(1, got)                                   # (a column the photo shows, on a strip the survey has not)
        self.assertEqual(got[2][:2], ("span", "read"))             # (over a pavement's edge)
        self.assertNotIn(3, got)                                   # (off the road: another rule's, #1546)
        self.assertEqual(got[4][:2], ("span", "hook"))             # (a hook over a reader's `arm`: 85 of 89 hang)

    def test_the_code_on_a_building_over_the_road(self):
        got = decide([(50, 1, {"wall": True}), (90, 9.8, {"wall": True}), (130, 6.4, {"wall": True})])
        self.assertEqual({i: v[:2] for i, v in got.items()}, {0: ("span", "wall")})

    def test_a_photographed_street(self):
        self.assertEqual(decide([(50, 0), (90, 0)], photo=[0])[0][:2], ("span", "photo"))

    def test_two_lamps_where_the_point_lies_at_a_third(self):
        self.assertEqual(decide([(50, 3)], hooks=[(50, 10)])[0][2], [50.0, -10.0, 50.0, 10.0, 0.35, 0.65])
        self.assertEqual(decide([(50, 1.5)], hooks=[(50, 10)])[0][2][4:], [0.575])
        # (both lamps in the archive, one of them twice: one record has the wire, the others are not drawn)
        got = decide([(50, 3), (50.8, -3.4), (49.6, 2)], hooks=[(50, 10)])
        self.assertEqual([got[i][1] for i in range(3)], ["hook", "same", "same"])
        self.assertEqual(got[0][2][4:], [0.33, 0.65])

    def test_no_column_in_a_tram_s_way_where_the_survey_has_no_street(self):
        track, lamps = [[(0, 16), (1000, 16)]], [(700, 17), (800, 17.8), (900, 16)]
        got = decide(lamps, reading={"l2": "stands"}, tracks=track)
        self.assertEqual(got, {0: ("light", "roadway", None)})     # (1.8 m off it may stand; so may one the photo shows)
        self.assertEqual(decide(lamps), {})

    def test_a_wire_runs_square_across_and_to_the_front_drawn(self):
        # (the hook 1 m inside the house as drawn, and one across)
        a = decide([(50, 3)], hooks=[(50.5, 11), (49.5, -10)])[0][2]
        self.assertEqual((a[1], a[3]), (-10.0, 10.0))
        self.assertLess(abs(a[0] - a[2]), 2.5)
        b = decide([(50, 0, {"wall": True})])[0][2]                # (no hook: the shortest way from house to house)
        self.assertEqual((abs(b[1]), abs(b[3]), b[0], b[2]), (10.0, 10.0, 50.0, 50.0))

    def test_no_house_to_tie_it_to(self):
        self.assertEqual(decide([(900, 0, {"wall": True})])[0], ("light", "nowire", None))
        # (hooks on houses the page does not draw hold none: the wire would end in the air)
        self.assertEqual(decide([(900, 0)], hooks=[(900, 10), (900, -10)])[0], ("light", "nowire", None))

    def test_a_house_drawn_too_low_holds_none(self):
        low, tall = shapely.Polygon(box(0, 10, 600, 16)), shapely.Polygon(box(0, 16, 600, 25))
        for hooks in ([(50, 10)], []):
            got = decide([(50, 0, {"wall": True})], hooks=hooks, houses=[(low, 6.0), (tall, 15.0), DRAWN[1]])[0]
            self.assertEqual(got, ("light", "nowire", None))       # (nor does the tall one behind it, over its roof)

    def test_a_wire_does_not_run_along_the_street(self):
        # (one side has a house from x 90 on only: from there it would slant 43 m to the lamp's hook)
        got = decide([(50, 0)], hooks=[(50, -10)], houses=[(shapely.Polygon(box(90, 10, 600, 25)), 15.0), (shapely.Polygon(box(40, 10, 60, 25)), 5.0), DRAWN[1]])[0]
        self.assertEqual(got, ("light", "nowire", None))

    def test_a_hook_by_a_corner_holds_it_at_the_corner(self):
        houses = [(shapely.Polygon(box(0, 10, 49, 25)), 15.0), DRAWN[1]]   # (the hook 1 m past the house's corner)
        w = decide([(50, 0)], hooks=[(50, 10)], houses=houses)[0][2]
        self.assertEqual((w[0], w[1], w[3]), (49.0, 10.0, -10.0))
        self.assertEqual(lw.faults([("a", w, 200.0)], drawn(houses)), [])

    def test_the_check_finds_an_end_in_the_air(self):
        walls = drawn(DRAWN)
        self.assertEqual(lw.faults([("a", [50, -10, 50, 10, 0.5], 200.0)], walls), [])
        for w, says in (([50, -10, 50, 9.7, 0.5], "0.3 m from a drawn wall"), ([700, -10, 700, 10, 0.5], "over 2.5 and over 2.5"),
                        ([50, -25, 50, 10, 0.5], "runs through")):
            self.assertIn(says, lw.faults([("a", w, 200.0)], walls)[0])
        self.assertIn("over 2.5 and over 2.5", lw.faults([("a", [50, -10, 50, 10, 0.5], 207.0)], walls)[0])   # (the house ends under the wire)
        self.assertIn("no ground", lw.faults([("a", [50, -10, 50, 10, 0.5], None)], walls)[0])

    def test_the_check_fails_on_tiles_without_a_wire(self):
        groups = [{"kind": "light_on_pole", "id": ["a"], "xy": [50, 0], "gz": [200.0], "lamp": ["crook"]}]
        with mock.patch("tile_file.load_index", return_value={"tiles": [{"name": "t", "features": {}}]}), \
                mock.patch("tile_file.read", return_value=({"groups": groups},)), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(lw.check(), 1)
        self.assertIn("no wire over the street", out.getvalue())

    def test_a_missing_input_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            for call, name in ((lw.reading_of, "raw/lamp-reading/lamps.json.gz"), (lw.hooks_of, "raw/dtm-ti-wms/scan.json")):
                with self.assertRaises(SystemExit) as e:
                    call(d)
                self.assertIn(name, str(e.exception))
            with self.assertRaises(SystemExit):
                lw.Walls({"tile": 500.0, "origin": [0, 0], "tiles": [{"e": 0, "n": 0, "name": "a", "ground": {}}]}, d)

    def test_a_lamp_the_third_reader_has_gone_is_left_to_the_changes(self):
        row = lambda i, stands, *said, **k: {"id": i, "stands": stands, "readers": list(said), **k}  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "raw/lamp-reading"))
            with gzip.open(os.path.join(d, "raw/lamp-reading/lamps.json.gz"), "wt", encoding="utf-8") as f:
                json.dump({"lamps": [row("a", "none", "none", "none"), row("b", "none", "none", "there"), row("c", "none", "none", "there", third="gone"), row("d", "there", "there")]}, f)
            self.assertEqual(lw.reading_of(d), {"a": "gone", "d": "stands"})

    def test_the_same_whatever_the_order(self):
        lamps, hooks = [(40 + 25 * i, (-1) ** i * 3) for i in range(12)], [(40 + 25 * i, (-1) ** i * 10) for i in range(12)]
        one, two = decide(lamps, hooks), decide(lamps, hooks[::-1])
        self.assertEqual(one, two)
        self.assertEqual({len(v[2]) for v in one.values()}, {6})

    def test_what_is_left_out_lights_the_street_but_where_the_reading_sees_no_lamp(self):
        # (along the street: a lamp on its wire, one nobody has seen, one with no house to hang from, and three the reading found gone:
        # 40 m from any light, 20 m from the unseen one's, and beside a second record of itself)
        f = {"groups": [
            {"kind": "light_on_pole", "id": ["a", "b", "c", "d", "e", "e2"], "xy": [50, 0, 200, 0, 240, 0, 220, 0, 400, 0, 400.5, 0]},
            {"kind": "light_on_building", "id": ["w"], "xy": [900, 0]}]}
        roads = {"classes": ["primary"], "edges": {"xy": [[0, 0, 1000000, 0]], "cls": [0], "car": [1], "psv": [1], "level": [0]}}
        f["groups"][0]["id"].append("o")                           # (and one the reading saw stand off its point)
        f["groups"][0]["xy"] += [600, 0]
        lt.assign(f, roads, [], [], (), (SURFACES, town([(50, 10)]), {"c": "gone", "d": "gone", "e": "gone", "o": "off"}))
        g, w = f["groups"]
        self.assertEqual((g["lamp"], g["lampBy"]), (["span", "light", "none", "none", "none", "none", "light"], ["hook", "roadway", "gone", "gone", "gone", "same", "off"]))
        self.assertEqual((w["lamp"], w["lampBy"]), (["light"], ["nowire"]))
        lit, dark = lw.lights(f)
        self.assertEqual(lit, [[50.0, 0.0], [200.0, 0.0], [600.0, 0.0], [900.0, 0.0]])
        self.assertEqual([i for i, _, _ in dark], ["c", "d", "e"])          # (the second record of a lamp is no place of its own)
        names = {"streets": [{"n": "Dlouhá", "p": [[0, 5], [300, 5]]}], "places": [{"n": "Josefov", "kind": "quarter", "x": 0, "y": 0}, {"n": "Daleko", "kind": "suburb", "x": 5000, "y": 0}]}
        got = lw.dark_places(f, [[(0, 16), (1000, 16)]], names, [{"name": "Dlouhá třída", "q": [250, 16]}, {"name": "Jinde", "q": [900, 16]}])
        here = {"by": "gone", "track": 16.0, "quarter": "Josefov", "stop": "Dlouhá třída"}
        self.assertEqual(got, [{"id": "c", "x": 240.0, "y": 0.0, "light": 40.0, "street": "Dlouhá", "stopAway": 19} | here,
                               {"id": "e", "x": 400.0, "y": 0.0, "light": 200.0, "street": None, "stopAway": 151} | here])
        bare = lw.dark_places(f)                                   # (no tracks, names or stops: the places all the same)
        self.assertEqual([(r["id"], r["track"], r["street"], r["quarter"], r["stop"]) for r in bare], [("c", None, None, None, None), ("e", None, None, None, None)])
        self.assertEqual(lw.dark_places({"groups": []}), [])

    def test_the_types_ask_first(self):
        f = {"groups": [
            {"kind": "light_on_pole", "id": ["a", "b", "c", "d"], "xy": [50, 0, 200, 0, 90, 8.5, 140, 0], "on": [None, None, None, "p"]},
            {"kind": "light_on_building", "id": ["w", "v"], "xy": [50.4, -0.4, 90, 0]}, {"kind": "catenary_pole", "id": ["p"], "xy": [140, 0.2]}]}
        roads = {"classes": ["primary"], "edges": {"xy": [[0, 0, 1000000, 0]], "cls": [0], "car": [1], "psv": [1], "level": [0]}}
        log = lt.assign(f, roads, [], [], (), (SURFACES, town([(50, 10)]), {}))
        g, w, _ = f["groups"]
        self.assertEqual((g["lamp"], g["lampBy"]), (["span", "light", "crook:green", "crook:green"], ["hook", "roadway", "inner", "inner"]))
        self.assertEqual(g["wire"], [[50.0, -10.0, 50.0, 10.0, 0.5], None, None, None])
        self.assertEqual((g["mast"][3], g["heading"][0]), ([140, 0.2], None))
        self.assertEqual((w["lamp"], w["lampBy"]), (["none", "span"], ["same", "wall"]))   # (the first is the wire's own lamp again)
        self.assertEqual((log["span", "hook"], log["span", "wall"], log["wired"]), (1, 1, 2))
        self.assertIn("  on wires over the street: 2 lamps on 2 wires", lt.say(log))
        self.assertIn("  not drawn, their light kept: 1", lt.say(log))
        self.assertIn("lamps: 6 records, 4 drawn, 1 of them on an overhead mast", lt.say(log))


if __name__ == "__main__":
    unittest.main(verbosity=1)
