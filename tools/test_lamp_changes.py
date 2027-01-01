# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which street lamps go and which come by the orthophoto's reading (tools/lamp_changes.py, #1542): python -P -E tools/test_lamp_changes.py. No data
needed: made-up streets."""
import os
import sys
import unittest
from unittest import mock

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lamp_changes as C  # noqa: E402
import lamp_types as T  # noqa: E402

LONG = shapely.LineString([(0, 0), (400, 0)])
ROW = [[x, 6.0] for x in range(0, 401, 20)]      # a lamp every 20 m
MAIN, SIDE = [("Hlavní", "primary", LONG)], [("Vedlejší", "residential", LONG)]


def go(drop, streets, new=(), rails=None, doubt=None):
    gone = [ROW[k] for k in drop]
    lamps = [p for k, p in enumerate(ROW) if k not in drop]
    return C.decide(gone, doubt or [None] * len(gone), lamps, list(new), streets, rails)


class Changes(unittest.TestCase):
    def test_what_speaks_against_the_open_sky(self):
        box = shapely.box
        got = C.doubts([(0, 0), (20, 0), (40, 0), (60, 0), (80, 0), (26, 0)], [("deck", box(23, -5, 25, 5))], [box(35, -5, 45, 5)], [box(55, -5, 65, 5)], [0, 0, 0, 0, 3, 9])
        self.assertEqual(got, [None, "level", "water", "tunnel", "surface", "level"])      # (3 m from a deck, and 1 m)

    def test_one_lamp_of_a_row_goes(self):
        stay, dark = go([5], MAIN)
        self.assertEqual((stay, dark), ({}, []))      # (40 m from lamp to lamp)

    def test_a_dark_stretch_of_a_main_street_keeps_its_lamps(self):
        stay, dark = go([5, 6], MAIN)
        self.assertEqual(stay, {0: "street", 1: "street"})
        self.assertEqual((dark[0]["from"], dark[0]["to"], dark[0]["was"], dark[0]["usual"], dark[0]["main"]), (80, 140, 20, 20, True))

    def test_a_side_street_s_lamps_go_all_the_same(self):
        stay, dark = go([5, 6], SIDE)
        self.assertEqual((stay, len(dark), dark[0]["main"]), ({}, 1, False))

    def test_a_tram_track_makes_a_main_street(self):
        beside = shapely.STRtree([shapely.LineString([(0, 3), (400, 3)])])
        self.assertEqual(go([5, 6], SIDE, rails=beside)[0], {0: "street", 1: "street"})
        across = shapely.STRtree([shapely.LineString([(110, -50), (110, 50)])])
        self.assertEqual(go([5, 6], SIDE, rails=across)[0], {})

    def test_a_new_lamp_takes_the_place_of_a_gone_one(self):
        self.assertEqual(go([5, 6], MAIN, [[103, -6]])[0], {})                      # (no stretch is dark with it)
        stay, dark = go([5, 6, 7, 8], MAIN, [[103, -6]])
        self.assertEqual((len(dark), stay), (1, {1: "street", 2: "street", 3: "street"}))   # (the first is replaced)

    def test_a_street_dark_before_is_not_blamed_on_a_removal(self):
        lamps = [[0, 6.0], [20, 6.0], [40, 6.0], [300, 6.0], [320, 6.0], [340, 6.0]]
        self.assertEqual(C.decide([[20, 8.0]], [None], lamps, [], MAIN)[0], {})

    def test_a_lamp_alone_at_a_fork_stays(self):
        # two lines end at (100, 0): each has a lamp 45 m before it, so neither stretch is long, but the fork itself would be dark
        fork = [("A", "primary", shapely.LineString([(0, 0), (100, 0)])), ("B", "primary", shapely.LineString([(100, 0), (200, 0)]))]
        lamps = [[x, 6.0] for x in (5, 30, 55, 145, 170, 195)]
        self.assertEqual(C.decide([[100, 6.0]], [None], lamps, [], fork)[0], {0: "alone"})
        self.assertEqual(C.decide([[100, 6.0]], [None], lamps, [], [(n, "residential", v) for n, _, v in fork])[0], {})

    def test_a_place_in_doubt_stays_and_lights_its_street(self):
        self.assertEqual(go([5, 6], MAIN, doubt=["level", None])[0], {0: "level"})

    def test_a_lamp_stays_where_the_one_beside_it_is_on_no_list(self):
        self.assertEqual(C.decide([ROW[5]], [None], ROW[:5] + ROW[6:], [], MAIN, None, [[103.0, 6.0]])[0], {0: "beside"})
        self.assertEqual(C.decide([ROW[5]], [None], ROW[:5] + ROW[6:], [[104.0, 7.0]], MAIN, None, [[103.0, 6.0]])[0], {})      # (it is a find)

    def test_a_lamp_by_a_track_off_the_street_stays(self):
        rail = shapely.STRtree([shapely.LineString([(0, 520), (400, 520)])])
        self.assertEqual(C.decide([[100, 500], [100, 560], [380, 6.0]], [None] * 3, ROW, [], MAIN, rail)[0], {0: "track"})      # (the second is 40 m from it)
        with mock.patch.object(C, "BESIDE", 0):
            self.assertEqual(C.decide([[100, 500]], [None], ROW, [], MAIN, rail)[0], {})

    def test_a_find_marked_low_is_no_lamp(self):
        self.assertEqual([f["sure"] for f in C.certain([{"sure": s} for s in ("high", "medium", "low")] + [{"sure": "low", "final": "lamp"}])], ["high", "medium", "low"])


class Types(unittest.TestCase):
    ROADS = {"classes": ["primary"], "edges": {"xy": [[9000000, 0, 500000, 0]], "cls": [0], "car": [1], "psv": [1], "level": [0]}}

    def layer(self, lamps, poles=()):
        g = lambda k, xy: {"kind": k, "source": "dtmpoints", "mount": "ground", "id": [k[0] + str(i) for i in range(len(xy))], "xy": [v for p in xy for v in p]}  # noqa: E731
        return {"groups": [g("light_on_pole", lamps) | {"on": [None] * len(lamps)}, g("catenary_pole", poles)]}

    def test_a_removed_lamp_is_none_and_a_new_one_is_named_by_what_it_was_read_as(self):
        f = self.layer([(9010, 6), (9050, 6)], [(9200, 30)])
        find = lambda x, y, hang="column", family="street": {"at": [x, y], "hang": hang, "family": family}  # noqa: E731
        new = C.add(f, [find(9011, 6), find(9100, 30), find(9120, 6, family="park"), find(9140, 6, family="historic"), find(9160, 30, family="?"),
                        find(9180, 9, "wall"), find(9202, 30, "mast"), find(9202, 31, family="park")])
        T.assign(f, self.ROADS, [], [], removed={"l0"}, found=new)
        old, _, got = f["groups"]
        self.assertEqual((old["lamp"], old["lampBy"]), (["none", "crook"], ["gone", "street"]))
        # (1 m from the gone lamp it is no second record; a street's lamp away from the road is no park's; one near a mast stands beside it unless read on it)
        self.assertEqual(got["lamp"], ["crook", "crook", "park", "lantern", "park", "light", "crook", "none"])
        self.assertEqual(got["lampBy"], ["found"] * 7 + ["same"])
        self.assertEqual(got["mast"], [None] * 6 + [[9200, 30], None])
        self.assertEqual(got["id"][0], "read:9011.0,6.0")

    def test_naming_twice_is_naming_once(self):
        a, b = self.layer([(9010, 6), (9050, 6)]), self.layer([(9010, 6), (9050, 6)])
        T.assign(a, self.ROADS, [], [], removed={"l1"})
        T.assign(b, self.ROADS, [], [])
        T.assign(b, self.ROADS, [], [], removed={"l1"})
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
