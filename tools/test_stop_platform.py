# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop's platform as the game reads it (tools/stop_platform.py, #1058): python -P -E tools/test_stop_platform.py.

The rules on a made-up straight track with a survey of bands beside it; the page's rules on a made-up line file give the
same; and, where the built placement holds the fields (data/city.placement.json, published with the batch's rebuild),
the five lines' own stops: every difference between the page's rules on the line files and the build's records has a
reason (stop_platform.WHY)."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placement as pl  # noqa: E402
import stop_platform as sp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLACEMENT = ROOT / "data" / "city.placement.json"


class Bands:
    """A survey along a track on the x axis: the class by the metres right of it ([(from, to, class)], else `rest`)."""

    def __init__(self, bands, rest="road"):
        self.bands, self.rest = bands, rest

    def class_at(self, x, y):
        return next((c for a, b, c in self.bands if a <= -y < b), self.rest)


R = pl.Route([(0, 0), (200, 0)])
ISLAND = Bands([(1.4, 4.2, "platform")])
P = {"s0": 60.0, "s1": 100.0, "side": -1, "far": 3.0}
LINE = {"area": 0, "w": 0, "shelter": 1}


def things(survey=ISLAND, target=100.0, vienna=None, plat=P, **kw):
    return sp.stop_things(R, survey, target, vienna, plat, LINE if plat else {}, **kw)


class Rules(unittest.TestCase):
    def test_a_platforms_strip_across_its_track(self):
        self.assertEqual(sp.across(1, 0, 4.0), (1.5, 4.0))       # an area: out to its farthest point
        self.assertEqual(sp.across(1, 0, 2.0), (1.5, 3.5))       # ... 2 m wide at least
        self.assertEqual(sp.across(1, 0, 9.0), (1.5, 7.5))       # ... 6 m at most
        self.assertEqual(sp.across(0, 0, 3.0), (1.5, 4.5))       # a line along its middle: twice its offset
        self.assertEqual(sp.across(0, 0, 2.0), (1.5, 3.9))       # ... 2.4 m at least
        self.assertEqual(sp.across(0, 3.0, 2.0), (1.5, 4.5))     # its tagged width
        self.assertEqual(sp.across(0, 0, 3.2, True), (1.5, 4.2))  # the timetable's point: a metre past it

    def test_a_platform_along_a_walk(self):
        pr = [(60.0, 3.0, -3.0), (100.0, 3.0, -3.0)]
        self.assertEqual(sp.platform_along(pr), P)
        self.assertIsNone(sp.platform_along([(60.0, 14.0, -14.0), (100.0, 14.0, -14.0)]))   # farther than 12 m
        self.assertIsNone(sp.platform_along([(60.0, 3.0, -3.0), (65.0, 3.0, -3.0)]))         # shorter than 8 m
        self.assertEqual(sp.platform_along([(60.0, 3.0, 3.0), (100.0, 3.0, 3.0)])["side"], 1)
        self.assertTrue(sp.own(P, 100.0))
        self.assertFalse(sp.own(P, 125.0))                        # it ends more than 20 m before the stop point
        self.assertFalse(sp.own({**P, "side": 1}, 100.0))         # not on the doors' side
        self.assertEqual(sp.gtfs_platform(94.0, 3.2, "right"), {"s0": 63.0, "s1": 95.0, "side": -1, "far": 3.2, "gtfs": True})

    def test_a_stop_at_its_island(self):
        t = things()
        self.assertEqual((t["inner"], t["outer"], t["surveyed"], t["standIn"]), (1.5, 4.5, True, False))
        self.assertEqual(t["shelterOuter"], 4.25)                 # the survey's platform ends before OSM's width
        self.assertEqual(t["band"], [1.5, 4.25])
        self.assertAlmostEqual(t["lane"], 3.7)
        self.assertAlmostEqual(t["wait"], 3.25)
        self.assertIsNone(t["strip"])                             # the survey draws it
        self.assertEqual(t["post"], (100.5, -2.3))                # no sign known: by the rule
        self.assertEqual(t["shelter"][0], 88.0)
        self.assertAlmostEqual(t["shelter"][1], -(4.25 - 0.1 - sp.RULE_DEPTH / 2))
        self.assertEqual(things(sign=99.0, sign_off=-2.6)["post"], (99.0, -2.6))   # at its sign's pole
        self.assertEqual(things(sign=99.0)["post"], (100.5, -2.3))                  # a sign without its pole's offset

    def test_the_page_draws_a_platform_the_survey_does_not(self):
        t = things(Bands([]))
        self.assertEqual((t["surveyed"], t["standIn"], t["strip"]), (False, False, (60.0, 100.0, 1.5, 4.1)))
        # (OSM's rectangle, 4.5 m out here, gives only the ends along the track: the edge is the standard strip's,
        # maintainer, #1058, 2026-12-11)
        self.assertEqual((t["inner"], t["outer"], t["band"]), (1.5, 4.1, [1.5, 4.1]))

    def test_the_survey_draws_a_platform_read_along_it(self):
        class Holed(Bands):   # (a shelter's roof cuts the survey's area at the platform's middle, 76-84 m)
            def class_at(self, x, y):
                return None if 76 <= x <= 84 and 2.0 <= -y < 3.6 else super().class_at(x, y)
        t = things(Holed([(1.4, 4.2, "sidewalk")]))
        self.assertEqual((t["surveyed"], t["strip"]), (True, None))
        # (OSM's rectangle wider than the survey's platform: its middle, 4.5 m out, lies past it)
        t = things(Bands([(1.4, 3.6, "platform")], rest="green"), plat={**P, "far": 4.5})
        self.assertEqual((t["surveyed"], t["strip"]), (True, None))
        t = things(Bands([(1.3, 3.0, "paved")]))                  # paving along the track is the platform (Perunova B)
        self.assertEqual((t["surveyed"], t["outer"], t["strip"]), (True, 3.0, None))
        self.assertEqual(things(Bands([(1.3, 5.0, "cycle")]))["surveyed"], False)

    def test_the_maintainers_word_on_a_platform_the_survey_does_not_draw(self):
        self.assertIsNone(things(Bands([]), said="ground")["strip"])               # the ground is the platform
        self.assertTrue(things(Bands([]), said="ground")["surveyed"])
        self.assertIsNotNone(things(Bands([]), said="platform")["strip"])
        self.assertAlmostEqual(sp.kerb(R, Bands([(4.2, 8.0, "sidewalk")]), 60.0, 100.0), 4.2)   # a street-level stop's kerb
        self.assertEqual(sp.kerb(R, Bands([]), 60.0, 100.0), 6.0)

    def test_a_vienna_type_stop_boards_from_the_sidewalk(self):
        t = things(Bands([(4.0, 8.0, "sidewalk")]), vienna=4.0, plat=None)
        self.assertEqual((t["inner"], t["outer"], t["surveyed"], t["standIn"], t["strip"]), (4.0, 6.0, True, False, None))
        self.assertEqual(t["band"], [4.0, 6.0])
        self.assertAlmostEqual(t["lane"], 4.9)
        self.assertAlmostEqual(t["wait"], 3.5)
        self.assertEqual(t["post"], (100.5, -4.6))
        self.assertIsNone(t["shelter"])                           # no platform OSM tags with one
        self.assertAlmostEqual(things(Bands([(4.0, 8.0, "sidewalk")]), vienna=4.0, plat=None, tagged=True)["shelter"][1], -6.4)

    def test_a_stop_without_a_platform(self):
        t = things(Bands([]), plat=None)                          # nothing surveyed: a stand-in
        self.assertEqual((t["inner"], t["standIn"], t["band"], t["strip"]), (None, True, [1.5, 4.1], (69.0, 99.0, 1.5, 4.1)))
        t = things(Bands([(1.4, 6.0, "sidewalk")]), plat=None)    # the survey's sidewalk: no strip
        self.assertEqual((t["standIn"], t["band"], t["strip"]), (False, [1.5, 3.9], None))
        self.assertIsNone(t["shelter"])

    def test_a_rules_shelter_only_where_osm_tags_one(self):
        self.assertIsNone(sp.stop_things(R, ISLAND, 100.0, None, P, {"area": 0, "w": 0, "shelter": 0})["shelter"])
        self.assertIsNotNone(things()["shelter"])

    def test_a_rules_shelter_gives_way_to_a_surveyed_one(self):
        self.assertIsNone(things(shelters=[[95.0, -3.0]])["shelter"])              # on its side, 7 m along
        self.assertIsNotNone(things(shelters=[[95.0, 3.0]])["shelter"])            # across the track
        self.assertIsNotNone(things(shelters=[[120.0, -3.0]])["shelter"])          # 32 m along
        self.assertIsNotNone(things(shelters=[[95.0, -9.0]])["shelter"])           # 5.8 m across

    def test_the_record(self):
        rec = sp.record(things(sign=99.0, sign_off=-2.6), lambda s: [7, round(s, 2)])
        self.assertEqual(rec, {"inner": 1.5, "outer": 4.5, "shelterOuter": 4.25, "band": [1.5, 4.25],
                               "surveyed": True, "post": [[7, 99.0], -2.6], "shelter": [[7, 88.0], -3.22, "P.3"]})
        rec = sp.record(things(Bands([]), plat=None), lambda s: [7, round(s, 2)])
        self.assertEqual(rec, {"band": [1.5, 4.1], "standIn": True, "strip": [[7, 69.0], [7, 99.0], 1.5, 4.1],
                               "post": [[7, 100.5], -2.3]})
        self.assertEqual(sp.counts([rec, {"vienna": 4.0, "inner": 4.0, "band": [4, 6], "post": [], "signOff": -4.6, "sign": [7, 1]}]),
                         {"stops": 2, "Vienna-type": 1, "stand-in": 1, "own platform": 0, "no platform, the survey's": 0,
                          "drawn by the survey": 0, "band": 2, "post at the sign's pole": 1, "post by rule": 1,
                          "strip drawn by the page": 1, "rule's shelter": 0, "sign": 1, "platform ends": 0})


class PageRules(unittest.TestCase):
    """The page's rules on a line's files (page_stops) give what the build's give along the same track."""

    def page(self, stop, platforms, net_stop, net_plat=()):
        data = {"path": [[0, 0], [200, 0]], "stops": [stop], "platforms": platforms}
        return sp.page_stops(data, {"stops": [net_stop], "platforms": list(net_plat)})[0]

    def same(self, p, t):
        for k in ("inner", "outer", "surveyed", "standIn", "shelterOuter", "band"):
            self.assertEqual(p[k], t[k], k)
        for k in ("lane", "wait"):
            self.assertAlmostEqual(p[k], t[k])
        self.assertEqual(p["post"], t["post"])
        if t["shelter"]:
            self.assertEqual(tuple(p["shelter"]), t["shelter"][:2])

    def test_an_island(self):
        p = self.page({"name": "A", "s": 94.0, "sign": 100.0, "signOff": -2.6, "vienna": None},
                      [{"path": "route", "s0": 60.0, "s1": 100.0, "side": -1, "far": 3.0, "area": 0, "w": 0, "vienna": None}],
                      {"stand": False, "outer": 425}, [{"i": 0, "surveyed": True}])
        self.same(p, things(sign=100.0, sign_off=-2.6))
        self.assertFalse(p["borrowed"])

    def test_a_vienna_type_stop_and_a_stand_in(self):
        p = self.page({"name": "A", "s": 94.0, "vienna": 4.0}, [], {"stand": False, "outer": None})
        self.same(p, things(Bands([(4.0, 8.0, "sidewalk")]), vienna=4.0, plat=None))
        p = self.page({"name": "A", "s": 94.0, "vienna": None}, [], {"stand": True, "outer": None})
        self.same(p, things(Bands([]), plat=None))

    def test_a_platform_the_back_path_took(self):
        p = self.page({"name": "A", "s": 94.0, "vienna": None},
                      [{"path": "back", "s0": 300.0, "s1": 340.0, "side": -1, "far": 3.0, "area": 0, "w": 0, "vienna": None,
                        "ours": [60.0, 100.0]}], {"stand": False, "outer": 425}, [{"i": 0, "surveyed": True}])
        self.assertTrue(p["borrowed"])
        self.assertEqual(p["band"], [1.5, 4.25])


def built():
    if not PLACEMENT.exists():
        return None
    plc = json.load(open(PLACEMENT, encoding="utf-8"))
    return plc if any("band" in st for st in plc["stops"]) else None


@unittest.skipUnless(built() and all((ROOT / "data" / f"line{n}.network.json").exists() for n in ("9", "17", "22", "23", "37")),
                     "needs data/city.placement.json with the stops' platforms (tools/city_placement.py, #1058; published "
                     "with the batch's rebuild) and the five lines' files")
class Lines(unittest.TestCase):
    def test_the_five_lines_own_stops_are_the_pages_or_have_a_reason(self):
        import city_placement as cp
        plc = built()
        net = cp.Net(json.load(open(ROOT / "data" / "city.graph.json", encoding="utf-8")))
        bad, n = [], 0
        for line in cp.LINES:
            r = sp.check_line(line, net, plc["stops"], plc.get("shelters") or [], str(ROOT))
            n += r["same"]
            bad += [f"line {line} {d['stop']} s {d['s']}: {d.get('field', 'no city stop')} {d.get('page')} -> {d.get('city')}"
                    for d in r["differences"] + r["unmatched"] if d["why"] is None]
            # (160 of 173 on the batch of 2026-12-11, as #1221 gives them; line 23 has 15 of its 18, each other with its reason)
            self.assertGreaterEqual(r["same"] / r["stops"], 0.8, f"line {line}: {r['same']} of {r['stops']} stops the same")
        self.assertEqual(bad, [], "\n".join(bad[:20]))
        self.assertEqual({st["id"] for st in plc["stops"] if "band" not in st or "post" not in st}, set())


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    unittest.main()
