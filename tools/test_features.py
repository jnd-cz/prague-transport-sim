# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/features.py: the feature layer's records from the survey's points and shelter footprints (#14).

    python -P -E tools/test_features.py
"""
import json
import pathlib
import sys
import unittest
from types import SimpleNamespace
from unittest import mock
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import features as F  # noqa: E402
import rebuild  # noqa: E402
import sources  # noqa: E402
from geo import ORIGIN, ROOT  # noqa: E402


def point(oid, code, x, y):
    """A raw survey point whose `lat`, `lon` are the frame's y, x (the tests' to_xy turns them back)."""
    return {"attributes": {"objectid": oid, "ctmtp_kod": code}, "geometry": {"x": x, "y": y}}


XY = lambda lat, lon: (lon, lat)  # noqa: E731
EAST = [{"p": [[0, 0], [100, 0]], "c": 1, "f": 0}]  # a carriageway running east
LINE = {"roads": EAST, "path": [[0, 5], [100, 5]], "pathBack": [[100, 9], [0, 9]]}


class Points(unittest.TestCase):
    def test_a_record_has_the_sources_id_its_kind_place_and_mount(self):
        recs = F.survey_points({"features": [point(7, 106200, 10.004, 2.0), point(8, 606561, 3, 4), point(9, 999999, 0, 0),
                                             {"attributes": {"objectid": 10, "ctmtp_kod": 606010}}]}, XY)
        self.assertEqual(recs, [
            {"id": "dtmp:7", "kind": "manhole", "x": 10.0, "y": 2.0, "mount": "ground", "source": "dtmpoints"},
            {"id": "dtmp:8", "kind": "light_on_building", "x": 3, "y": 4, "mount": "wall", "source": "dtmpoints"}])  # (a code not kept, a point with no place)

    def test_one_cover_per_shaft_and_every_lamp(self):
        raw = {"features": [point(1, 106200, 0, 0), point(2, 406081, 0.2, 0.29), point(3, 106200, 0.31, 0),  # two networks' codes of one shaft; the next
                            point(4, 406140, 0.1, 0.1),  # another kind at the same place stays
                            point(5, 606560, 50, 0), point(6, 606560, 50.1, 0)]}  # two lamps 0.1 m apart: both
        kept, dropped = F.merge(F.survey_points(raw, XY))
        self.assertEqual((sorted(o["id"] for o in kept), dropped), (["dtmp:1", "dtmp:3", "dtmp:4", "dtmp:5", "dtmp:6"], 1))

    def test_a_grate_lies_along_the_nearest_street(self):
        roads = EAST + [{"p": [[50, 30], [50, 80]], "c": 1, "f": 0}, {"p": [[0, 2], [100, 2.5]], "c": 0, "f": 1}]  # (a footway is no street)
        recs = [{"id": "a", "kind": "gutter_inlet", "x": 20, "y": 3}, {"id": "b", "kind": "gutter_inlet", "x": 52, "y": 60},
                {"id": "c", "kind": "gutter_inlet", "x": 20, "y": 500}, {"id": "d", "kind": "manhole", "x": 20, "y": 3}]
        F.along_streets(recs, roads)
        self.assertEqual([(o.get("heading"), o.get("headingFrom")) for o in recs], [(90.0, "street"), (0.0, "street"), (None, None), (None, None)])


class Shelters(unittest.TestCase):
    FOOT = {"x": 40.0, "y": 2.0, "length": 4.07, "width": 1.43, "bearing": 0.0, "z": 193.2, "stop": {"name": "Dvorce", "code": "B", "id": "U110Z2P"}}

    def test_it_faces_the_nearer_track(self):
        south = F.shelters([self.FOOT], [[[0, -3], [100, -3]]])[0]
        north = F.shelters([self.FOOT], [[[0, -30], [100, -30]], [[0, 7], [100, 7]]])[0]
        self.assertEqual((south["heading"], north["heading"], north["headingFrom"]), (180.0, 0.0, "footprint"))
        # (#1399, Kubánské náměstí A: its own track 5 m south with vertices far apart, another 7 m north with one just
        # behind it: the nearest point is its own track's, not the nearest vertex)
        own = F.shelters([self.FOOT], [[[-200, -3], [300, -3]], [[0, 9], [40, 9], [100, 9]]])[0]
        self.assertEqual(own["heading"], 180.0)

    def test_the_nearest_point_on_lines(self):
        near = F.nearest_on([[[0, 0], [10, 0]], [[20, 5]]])
        self.assertEqual((near(4, 3), near(-2, 1), near(19, 5)), ((4.0, 0.0), (0, 0), (20, 5)))
        self.assertIsNone(F.nearest_on([]))
        # (the city's many: the same points, by numpy)
        many = F.nearest_on([[[i, 0], [i + 1, 0]] for i in range(20001)] + [[[0, 9], [100, 9]]])
        self.assertEqual((many(4.5, 3), many(50.5, 8)), ((4.5, 0.0), (50.5, 9.0)))

    def test_its_id_is_its_place_whichever_line_sees_it(self):
        a = F.shelters([self.FOOT], [])[0]
        b = F.shelters([self.FOOT | {"x": 40.6, "y": 1.7, "stop": None}], [[[0, 9], [9, 9]]])[0]  # (another line's survey of it, 0.7 m off)
        self.assertEqual(a["id"], f"shelter:zps:{round((40 + ORIGIN[0]) / 2) * 2},{round((2 + ORIGIN[1]) / 2) * 2}")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual((a["kind"], a["source"], a["stop"], b["stop"], a["length"], a["width"], a["z"]), ("shelter", "zps", "U110Z2P", None, 4.07, 1.43, 193.2))


class ShelterModels(unittest.TestCase):
    def test_a_footprints_model(self):
        """IPR's catalogue by the footprint: the single P.3, the narrow P.12, the double P.7; too small: none."""
        self.assertEqual([F.shelter_model(*lw) for lw in ((4.0, 1.9), (4.0, 1.5), (7.5, 1.9), (7.5, 1.5), (0.9, 1.9), (4.0, 1.0))],
                         ['P.3', 'P.12', 'P.7', 'P.7', 'none', 'none'])

    def test_a_facts_model_stays(self):
        recs = [{'kind': 'shelter', 'length': 4.0, 'width': 1.9, 'variant': 'P.12'}, {'kind': 'shelter', 'length': 7.5, 'width': 1.5},
                {'kind': 'shelter', 'length': 0.5, 'width': 0.5}, {'kind': 'bench'}]
        n = F.shelter_models(recs)
        self.assertEqual([r.get('variant') for r in recs], ['P.12', 'P.7', 'none', None])
        self.assertEqual(n, {'P.12': 1, 'P.7': 1, 'narrow doubles': 1, 'none': 1})


class File(unittest.TestCase):
    RAW = {"features": [point(1, 106200, 10, 1), point(2, 106300, 30, 1), point(3, 106300, 20, 900), point(4, 606561, 5, 5), point(5, 606560, 6, 6)]}

    def test_the_groups_give_the_records_back(self):
        out, counts, states = F.compile_line(self.RAW, LINE, {"shelters": [Shelters.FOOT]}, XY)
        self.assertEqual((out["version"], counts, states, out["merged"]), (F.VERSION, [0, 0, 5, 1, 0, 0, 0], [], 0))  # (the chain's levels)
        self.assertEqual([(g["kind"], g["source"], g["mount"], len(g["id"])) for g in out["groups"]],
                         [("gutter_inlet", "dtmpoints", "ground", 2), ("light_on_building", "dtmpoints", "wall", 1),
                          ("light_on_pole", "dtmpoints", "ground", 1), ("manhole", "dtmpoints", "ground", 1), ("shelter", "zps", "ground", 1)])
        inlets = out["groups"][0]
        self.assertEqual((inlets["heading"], inlets["headingFrom"], inlets["xy"]), ([None, 90.0], "street", [20, 900, 30, 1]))  # (one far from any street)
        self.assertNotIn("heading", out["groups"][3])
        recs = F.records(json.loads(json.dumps(out["groups"])))
        self.assertEqual(len(recs), 6)
        self.assertIn({"id": "dtmp:2", "kind": "gutter_inlet", "x": 30, "y": 1, "mount": "ground", "source": "dtmpoints", "heading": 90.0, "headingFrom": "street"}, recs)
        self.assertIn({"id": "dtmp:3", "kind": "gutter_inlet", "x": 20, "y": 900, "mount": "ground", "source": "dtmpoints"}, recs)
        shelter = next(o for o in recs if o["kind"] == "shelter")
        self.assertEqual((shelter["heading"], shelter["stop"], shelter["length"]), (0.0, "U110Z2P", 4.07))

    def test_two_features_with_one_id_stop_the_build(self):
        with self.assertRaises(ValueError):
            F.compile_line({"features": [point(1, 106200, 10, 1), point(1, 606560, 60, 1)]}, LINE, None, XY)

    def test_the_review_export_is_in_the_citys_grid(self):
        gj = F.geojson([{"id": "dtmp:2", "kind": "gutter_inlet", "x": 30, "y": 1.5, "mount": "ground", "source": "dtmpoints", "heading": 90.0}], "17")
        f = gj["features"][0]
        self.assertEqual(f["geometry"]["coordinates"], [30 + ORIGIN[0], 1.5 + ORIGIN[1]])
        self.assertEqual(f["properties"], {"id": "dtmp:2", "kind": "gutter_inlet", "mount": "ground", "source": "dtmpoints", "heading": 90.0, "type": "gutter_inlet"})
        self.assertIn("5514", gj["crs"]["properties"]["name"])


class Holes(unittest.TestCase):
    @staticmethod
    def area(c, holes):
        return {"c": c, "l": 0, "r": [[0, -10, 200], [100, -10, 200], [100, 10, 200], [0, 10, 200]], "h": holes}

    @staticmethod
    def hole(x0, y0, ln, wd, z=200.1):
        return [[x0, y0, z], [x0 + ln, y0, z], [x0 + ln, y0 + wd, z], [x0, y0 + wd, z]]

    def test_a_shelters_hole_by_a_stop_is_a_shelter(self):
        areas = [self.area("sidewalk", [self.hole(10, 2, 4.0, 1.85), self.hole(40, 2, 7.8, 1.8), self.hole(85, 2, 4.0, 1.85),
                                        self.hole(20, -6, 1.2, 1.2), self.hole(55, -6, 4.0, 3.5)]),
                 self.area("road", [self.hole(80, -6, 4.0, 1.85)])]
        stops = [(12, 0), (44, 0)]  # (OSM's stop positions: none by the third hole)
        plat = [{"id": "U1Z1P", "p": [[8, 1], [16, 1]], "stop": [12, 0]}]
        recs, passed = F.hole_shelters(areas, stops, [], [[[0, 0], [100, 0]]], plat)
        self.assertEqual(passed, 1)  # (the single at 85 m: no stop and no OSM shelter by it)
        self.assertEqual([(o["length"], o["width"]) for o in recs], [(4.0, 1.85), (7.8, 1.8)])  # (not a tree pit, a square, a road's)
        one = recs[0]
        self.assertEqual((one["source"], one["stop"], one["z"], one["heading"], one["headingFrom"]), ("zps", "U1Z1P", 200.1, 180.0, "footprint"))
        self.assertIsNone(recs[1]["stop"])  # (no platform near the double)
        recs, passed = F.hole_shelters(areas, [], [(87, 3)], [[[0, 0], [100, 0]]])
        self.assertEqual(([o["x"] for o in recs], passed), ([87.0], 2))  # (an OSM shelter by it is enough)
        # (#1399, Kubánské náměstí A: a carriageway's centre line nearer behind it, 1 m north of the shelter at y 2-3.85;
        # the platform's shelter faces its track, the unnamed double the road)
        road = [[[0, 4.9], [100, 4.9]]]
        recs, _ = F.hole_shelters(areas, stops, [], [[[0, 0], [100, 0]]], plat, road)
        self.assertEqual([(o["stop"], o["heading"]) for o in recs], [("U1Z1P", 180.0), (None, 0.0)])

    def test_a_bus_stops_shelter_faces_its_road_though_a_track_is_nearer(self):
        # (#889: two shelters at y 2-3.85 between a track 3 m south of their middle and a road 9 m north)
        areas = [self.area("sidewalk", [self.hole(10, 2, 4.0, 1.85), self.hole(60, 2, 4.0, 1.85)])]
        track, road = [[[0, 0], [100, 0]]], [[[0, 12], [100, 12]]]
        turned = lambda plat, roads: [(o["stop"], o["heading"]) for o in F.hole_shelters(areas, [(12, 0), (62, 0)], [], track, plat, roads)[0]]  # noqa: E731
        # (the first beside a tram platform; the second named by it from 6 m, but no platform's: Bílá Hora E, Černý kůň C)
        plat = [{"id": "U1Z1P", "p": [[8, 1], [56, 1]], "stop": [12, 0]}]
        self.assertEqual(turned(plat, road), [("U1Z1P", 180.0), ("U1Z1P", 0.0)])
        # (a tram platform the timetable does not name is one too)
        self.assertEqual(turned([{"p": [[8, 1], [70, 1]]}], road), [(None, 180.0), (None, 180.0)])
        # (a tram stop's shelter 5 m from its platform's outline goes by the road too, and is right only where that lies on
        # the track's side: U997Z2P, or none is within reach: U529Z1P)
        far = [{"id": "U1Z1P", "p": [[8, -2], [70, -2]], "stop": [12, 0]}]
        for roads in ([[[0, -6], [100, -6]]], [[[0, 40], [100, 40]]]):
            self.assertEqual(turned(far, roads), [("U1Z1P", 180.0), ("U1Z1P", 180.0)])
        # (no road within reach: the track is all there is)
        self.assertEqual(turned([], [[[0, 40], [100, 40]]]), [(None, 180.0), (None, 180.0)])

    def test_the_roads_a_bus_stops_shelter_faces(self):
        # (every carriageway, the busways and a street only buses may enter; no street closed to them too, no service road,
        # though buses may use it, no footway, tunnel or slip road)
        import osm_local
        tags = [{"highway": "tertiary"}, {"highway": "busway"}, {"highway": "service", "bus": "yes"}, {"highway": "footway"},
                {"highway": "primary", "tunnel": "yes"}, {"highway": "trunk_link"}, {"amenity": "shelter"},
                {"highway": "residential", "motor_vehicle": "no", "psv": "yes"}, {"highway": "residential", "motor_vehicle": "no"}]
        ways = [{"id": i, "tags": t, "nodes": [2 * i, 2 * i + 1]} for i, t in enumerate(tags)]
        with mock.patch.multiple(osm_local, nodes=lambda match: [], ways=lambda match: [w for w in ways if match(w["tags"])],
                                 node_coords=lambda ids: {i: (i, 0) for i in ids}):
            stops, sh, roads = F.transit(SimpleNamespace(xy=lambda lat, lon: (lat, lon)))
        self.assertEqual((stops, len(sh), roads), ([], 1, [[(0, 0), (1, 0)], [(2, 0), (3, 0)], [(14, 0), (15, 0)]]))


class Railings(unittest.TestCase):
    PLATFORM = {"c": "platform", "l": 0, "r": [[0, 1.5, 200], [30, 1.5, 200], [30, 4.5, 200], [0, 4.5, 200]]}

    def test_modules_along_a_platforms_railing(self):
        # (along the platform's back edge 5.3 m long, then a corner and 2.4 m on; a railing far from any platform)
        lines = [(7, [(2, 4.6, 200), (5, 4.6, 200), (7.3, 4.6, 200), (7.3, 7.0, 200)]), (8, [(2, 40, 200), (12, 40, 200)])]
        self.assertEqual(F.railing_modules(lines, [dict(self.PLATFORM, c="island")], [[[0, 0], [30, 0]]]), [])  # (a stop's platform only)
        recs = F.railing_modules(lines, [self.PLATFORM], [[[0, 0], [10, 0], [20, 0], [30, 0]]])  # (the track's points: its nearest faces)
        self.assertEqual([(o["id"], o["variant"]) for o in recs],
                         [("railing:zps:7:0", "railing-glass"), ("railing:zps:7:1", "railing-glass"), ("railing:zps:7:2", "railing-glass-short"),
                          ("railing:zps:7:3", "railing-glass")])  # (2 + 2 + 1 m along the edge, 2 m after the corner, 0.4 m left)
        first = recs[0]  # (the edge's modules from the corner back: its 0.3 m left at the free end)
        self.assertEqual((first["x"], first["y"], first["heading"], first["headingFrom"], first["source"]), (6.3, 4.6, 180.0, "track", "zps"))
        self.assertEqual([(o["x"], o["y"]) for o in recs[1:]], [(4.3, 4.6), (2.8, 4.6), (7.3, 5.6)])
        self.assertEqual(recs[3]["heading"], 90.0)  # (the piece after the corner: its front to the east, where the track lies nearer)

    def test_modules_flush_what_is_left_open_at_the_end(self):
        track = [[[0, 0], [10, 0], [20, 0], [30, 0]]]
        recs = F.railing_modules([(7, [(1, 4.6, 200), (4.7, 4.6, 200)])], [self.PLATFORM], track)  # (3.7 m: 2 + 1, 0.7 m open)
        self.assertEqual([(o["x"], o["variant"]) for o in recs], [(2.0, "railing-glass"), (3.5, "railing-glass-short")])
        recs = F.railing_modules([(7, [(1, 4.6, 200), (2.97, 4.6, 200)])], [self.PLATFORM], track)  # (1.97 m: one 2 m, within the slack)
        self.assertEqual([(o["x"], o["variant"]) for o in recs], [(2.0, "railing-glass")])

    def test_railings_whose_ends_meet_are_one(self):
        # (7 and 9 meet 0.2 m apart, 9 drawn the other way: one straight railing of 6.5 m, 3 modules; 8 ends 1 m from 9)
        lines = [(7, [(0, 4.6, 200), (3, 4.6, 200)]), (9, [(6.5, 4.6, 200), (3.2, 4.6, 200)]), (8, [(7.5, 4.6, 200), (12.5, 4.6, 200)])]
        recs = F.railing_modules(lines, [self.PLATFORM], [[[0, 0], [10, 0], [20, 0], [30, 0]]])
        self.assertEqual([(o["id"], o["x"]) for o in recs],
                         [("railing:zps:7+9:0", 1.0), ("railing:zps:7+9:1", 3.0), ("railing:zps:7+9:2", 5.0),
                          ("railing:zps:8:0", 8.5), ("railing:zps:8:1", 10.5), ("railing:zps:8:2", 12.0)])

    def test_a_railing_over_the_platform_is_not_its(self):
        # (a bridge's railing crossing over the platform 7.5 m up, as at Slánská, and its piece beyond: no module;
        # a railing on the platform's edge sloping 0.4 m with it, the survey's heights as gpkg gives them: its modules)
        track = [[[0, 0], [10, 0], [20, 0], [30, 0]]]
        road = {"c": "road", "l": 0, "r": [[0, -6, 200], [30, -6, 200], [30, 1.5, 200], [0, 1.5, 200]]}
        deck = {"c": "road", "l": 1, "r": [[8, -10, 207.5], [14, -10, 207.5], [14, 20, 207.5], [8, 20, 207.5]]}
        bridge = [(5, [(10, -5, [207.6]), (11, 3, [207.5]), (12, 10, [207.4])]), (6, [(12, 10, [207.4]), (13, 18, [207.3])])]
        self.assertEqual(F.railing_modules(bridge, [self.PLATFORM, road, deck], track), [])
        ramp = dict(self.PLATFORM, r=[[0, 1.5, 200], [30, 1.5, 200.4], [30, 4.5, 200.4], [0, 4.5, 200]])
        recs = F.railing_modules([(7, [(1, 4.6, [200.0]), (5, 4.6, [200.1])])], [ramp], track)
        self.assertEqual([o["variant"] for o in recs], ["railing-glass", "railing-glass"])
        # (a platform in a cutting, its railing on the sidewalk 3 m over it: on the ground, drawn as before)
        walk = {"c": "sidewalk", "l": 0, "r": [[0, 4.5, 203], [30, 4.5, 203], [30, 9, 203], [0, 9, 203]]}
        recs = F.railing_modules([(7, [(1, 4.7, [203.0]), (5, 4.7, [203.0])])], [self.PLATFORM, walk], track)
        self.assertEqual(len(recs), 2)
        # (on a bank the survey has no area of, 4 m over the platform: the lidar's ground there; under the bridge it
        # reads the ground below the deck)
        bank = [(7, [(1, 4.7, [204.0]), (5, 4.7, [204.0])])]
        self.assertEqual(F.railing_modules(bank, [self.PLATFORM], track), [])
        lidar = lambda xs, ys: [204.1 if y > 4.5 else 200.0 for y in ys]  # noqa: E731
        self.assertEqual(len(F.railing_modules(bank, [self.PLATFORM], track, lidar)), 2)
        self.assertEqual(F.railing_modules(bridge, [self.PLATFORM, road, deck], track, lidar), [])
        self.assertTrue(F._at_level([(0, 0), (5, 0)], [], []))  # (no heights: taken at the level)

    def test_runs_break_at_corners_only(self):
        self.assertEqual(len(F._runs([(0, 0), (1, 0.05), (2, 0.1), (3, 0.1)])), 1)
        self.assertEqual(len(F._runs([(0, 0), (2, 0), (2, 2)])), 2)


class Build(unittest.TestCase):
    def test_the_layer_is_built_after_the_survey_and_its_sources_are_the_chains(self):
        # (the city's step, after its survey; a line has none of its own since #1145: the page reads the city's tiles)
        city = [st[0] for st in rebuild.CITY]
        self.assertIn(["features.py", "--city"], city)
        self.assertLess(city.index(["dtm.py", "--city"]), city.index(["features.py", "--city"]))
        for line in ("9", "17", "22", "23", "37"):
            self.assertNotIn("features.py", [st[0] for st in rebuild.after(line)])
            self.assertNotIn("dtm_points.py", [w[0] for w in rebuild.writers(line)])  # (it fetches; the layer is features.py's)
        self.assertEqual(sources.LAYERS["furniture"][:5], ("truth", "dtm-ti-wms", "dtmpoints", "zps", "osm"))
        self.assertEqual(sources.OVERRIDES["features"][0], ("features", "facts"))

    def test_the_page_and_the_build_know_the_same_kinds(self):
        """Every kind the build writes is one the page draws (src/streets.js, a module MODELLED names) or has a placeholder
        for (src/features.js)."""
        js = pathlib.Path(ROOT, "src", "features.js").read_text(encoding="utf-8")
        streets = pathlib.Path(ROOT, "src", "streets.js").read_text(encoding="utf-8")
        placeholder = js[js.index("export const PLACEHOLDER"):js.index("};", js.index("export const PLACEHOLDER"))]
        drawn = streets[streets.index("const kinds = {"):streets.index("};", streets.index("const kinds = {"))]
        modelled = js[js.index("export const MODELLED"):js.index("};", js.index("export const MODELLED"))]
        for kind in sorted(set(F.DTMP.values()) | {"shelter"} | set(F.OSM_KINDS) | {"catenary_pole", "wall_rosette"}):
            self.assertTrue(f"{kind}: {{" in placeholder or f"{kind}: {{" in drawn or f"{kind}: 'src/" in modelled, kind)
        self.assertIn(f"export const VERSION = {F.VERSION};", js)


def node(nid, lat, lon, **tags):
    """An OSM node whose `lat`, `lon` are the frame's y, x."""
    return {"type": "node", "id": nid, "lat": lat, "lon": lon, "tags": tags}


class City(unittest.TestCase):
    """The city's file against a line's (#973)."""

    def rec(self, fid, x=0.0, y=0.0, kind="pole", **more):
        return {"id": fid, "kind": kind, "x": x, "y": y, "mount": "ground", "source": "dtmpoints", **more}

    def test_a_lines_records_against_the_citys(self):
        city = [self.rec("a"), self.rec("b", 5.0), self.rec("c", kind="signal"), self.rec("d", heading=90.0), self.rec("z")]
        line = [self.rec("a", 0.03), self.rec("b", 5.2), self.rec("c"), self.rec("d", heading=95.0),
                self.rec("e", kind="bench", source="osm"), self.rec("z", 0.07, kind="catenary_pole", source="rule:placement")]
        r = F.check(city, line)
        self.assertEqual((r["same"], r["moved"], r["kind"], r["turned"], r["rule"]), (2, [("b", 0.2)], ["c"], 1, 1))
        self.assertEqual(r["missing"], {("bench", "dtmpoints"): 1} if False else {("bench", "osm"): 1})

    def test_an_object_in_both_of_the_archives_layers_is_kept_once(self):
        recs = [self.rec("dtmp:1", 0.0, 0.0, "light_on_pole"), self.rec("dtmp:ads:1", 0.8, 0.0, "light_on_pole"),   # (its lamp and its pole)
                self.rec("dtmp:ads:2", 3.0, 0.0, "light_on_pole"), self.rec("dtmp:ads:3", 0.3, 0.0, "pole"),        # (another light; another kind)
                self.rec("dtmp:4", 10.0, 0.0, "manhole"), self.rec("dtmp:ads:4", 10.4, 0.0, "manhole"), self.rec("dtmp:ads:5", 10.8, 0.0, "manhole"),
                self.rec("dtmp:6", 20.0, 0.0), self.rec("dtmp:7", 20.2, 0.0)]                                        # (two of the first layer stay)
        kept, dropped = F.twins(recs)
        self.assertEqual(dropped, 2)
        self.assertEqual([o["id"] for o in kept], ["dtmp:1", "dtmp:ads:2", "dtmp:ads:3", "dtmp:4", "dtmp:ads:5", "dtmp:6", "dtmp:7"])

    def test_the_missing_inside_the_citys_corridor_are_counted(self):
        line = [self.rec("e", 10.0), self.rec("f", 300.0)]   # (the second from a line's box far from any track)
        r = F.check([], line, lambda x, y: x < 60)
        self.assertEqual((sum(r["missing"].values()), r["inside"]), (2, 1))
        self.assertEqual(F.check([], line)["inside"], 0)

    def test_a_support_of_the_city_keeps_its_edge(self):
        rec = {"id": "catenary_pole:rule:1,2", "kind": "catenary_pole", "x": 1.0, "y": 2.0, "mount": "ground", "source": "rule:placement",
               "edge": 7, "span": 40.0, "side": -1, "lat": 8.05, "also": [[9, 3.5, 1, 4.2]]}
        self.assertEqual(F.records(F.pack([rec])), [rec])

    def test_the_lines_answers_together_hold_each_object_once(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "raw", "dtmpoints"))
            for ln, ids, day in (("9", (1, 2), "2026-11-01"), ("17", (2, 3), "2026-11-06")):
                with open(os.path.join(d, "raw", "dtmpoints", f"line{ln}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"fetched": day, "features": [{"attributes": {"ctmtp_kod": 606010, "objectid": i}} for i in ids]}, fh)
            with open(os.path.join(d, "raw", "dtmpoints", "line9.signs.json"), "w", encoding="utf-8") as fh:
                json.dump({"signs": []}, fh)   # (the stop signs' answers are not the points')
            raw, what = F.city_points(d)
            self.assertEqual((sorted(f["attributes"]["objectid"] for f in raw["features"]), raw["fetched"], what),
                             ([1, 2, 3], "2026-11-06", "lines 9, 17"))
            # the network's own answer, once fetched, is the one read
            with open(os.path.join(d, "raw", "dtmpoints", "city.json"), "w", encoding="utf-8") as fh:
                json.dump({"fetched": "2026-12-02", "features": []}, fh)
            self.assertEqual(F.city_points(d)[1], "the network")


class Osm(unittest.TestCase):
    NODES = [node(1, 3, 20, amenity="bench"), node(2, 3, 30, amenity="bench", direction="NW", backrest="no"),
             node(3, 3, 40, amenity="waste_basket", support="street_lamp"),
             node(4, 3, 50, amenity="bicycle_parking", bicycle_parking="stands", capacity="10"),
             node(5, 3, 60, barrier="bollard"), node(6, 3, 70, advertising="column"), node(7, 3, 80, amenity="post_box", direction="forward"),
             node(8, 3, 90, amenity="bench", direction="120"), node(9, 3, 95, amenity="restaurant"), node(10, 400, 20, amenity="bench")]

    def test_the_kinds_the_survey_lacks_with_what_osm_says(self):
        recs = {o["id"]: o for o in F.osm_points(self.NODES, XY, lambda lat, lon: lat < 100)}
        self.assertEqual(sorted(recs), [f"osm:node/{i}" for i in (1, 2, 3, 4, 5, 6, 7, 8)])  # (not a restaurant, not outside)
        two = recs["osm:node/2"]
        self.assertEqual((two["heading"], two["headingFrom"], two["variant"]), (315.0, "osm", "backless"))
        self.assertEqual((recs["osm:node/8"]["heading"], recs["osm:node/3"]["mount"], recs["osm:node/1"]["mount"]), (120.0, "pole", "ground"))
        self.assertEqual((recs["osm:node/4"]["variant"], recs["osm:node/4"]["capacity"]), ("stands", 10))
        self.assertNotIn("heading", recs["osm:node/7"])  # (forward: not a compass direction)
        self.assertEqual([recs[f"osm:node/{i}"]["kind"] for i in (5, 6)], ["bollard", "advertising_column"])
        self.assertEqual(sorted({o["kind"] for o in recs.values()}), sorted(F.OSM_KINDS))

    def test_a_bench_faces_its_nearest_way_unless_osm_turned_it(self):
        recs = F.osm_points(self.NODES, XY, lambda lat, lon: lat < 100)
        F.facing_ways(recs, EAST + [{"p": [[0, 30], [100, 30]], "c": 0, "f": 1}])  # (the street at y 0, a footway at y 30)
        by = {o["id"]: o for o in recs}
        self.assertEqual((by["osm:node/1"]["heading"], by["osm:node/1"]["headingFrom"]), (180.0, "way"))  # (3 m north of the street)
        self.assertEqual((by["osm:node/2"]["heading"], by["osm:node/3"]["heading"]), (315.0, 180.0))
        self.assertNotIn("heading", by["osm:node/5"])  # (a bollard faces nothing)
        far = F.osm_points([node(11, 23, 20, amenity="bench")], XY, lambda lat, lon: True)
        self.assertNotIn("heading", F.facing_ways(far, EAST, reach=15)[0])

    def test_the_direction_tag(self):
        self.assertEqual([F.direction(v) for v in ("0", "359.5", "370", "N", "ene", "SSW", "forward", "0-90", None)],
                         [0.0, 359.5, 10.0, 0.0, 67.5, 202.5, None, None, None])


class Facts(unittest.TestCase):
    RECS = [{"id": "dtmp:1", "kind": "manhole", "x": 10.0, "y": 0.0, "mount": "ground", "source": "dtmpoints"},
            {"id": "shelter:zps:a", "kind": "shelter", "x": 20.0, "y": 0.0, "mount": "ground", "source": "zps", "heading": 0.0,
             "headingFrom": "footprint"},
            {"id": "osm:node/5", "kind": "bench", "x": 30.0, "y": 0.0, "mount": "ground", "source": "osm"}]

    def run_facts(self, facts, recs=None):
        recs = [dict(o) for o in (recs or self.RECS)]
        out, states = F.apply_facts(recs, facts, lambda x, y: abs(y) < 60)
        return {o["id"]: o for o in out}, {s["id"]: s["state"] for s in states}

    def test_a_record_moved_turned_dropped_or_given_its_model(self):
        by, st = self.run_facts([
            {"id": "dtmp:1", "x": 11.0, "y": 0.5, "was": {"x": 10.0, "y": 0.0}},
            {"id": "shelter:zps:a", "heading": 180.0, "variant": "P.12", "bench": "compact", "was": {"x": 20.0, "y": 0.0, "heading": 0.0}},
            {"id": "osm:node/5", "drop": True, "was": {"x": 30.0, "y": 0.0}}])
        self.assertEqual((by["dtmp:1"]["x"], by["dtmp:1"]["y"], by["dtmp:1"]["fixed"]), (11.0, 0.5, "place"))
        sh = by["shelter:zps:a"]
        self.assertEqual((sh["heading"], sh["headingFrom"], sh["variant"], sh["bench"], sh["fixed"]),
                         (180.0, "truth", "P.12", "compact", "heading,variant,bench"))
        self.assertNotIn("osm:node/5", by)
        self.assertEqual(st, {"dtmp:1": "holds", "shelter:zps:a": "holds", "osm:node/5": "holds"})

    def test_an_object_the_sources_lack(self):
        by, st = self.run_facts([{"id": "truth:kiosk", "kind": "bench", "x": 50.0, "y": 1.0, "heading": 90.0},
                                 {"id": "truth:there", "kind": "bench", "x": 31.0, "y": 0.0}])
        self.assertEqual({k: by["truth:kiosk"][k] for k in ("kind", "source", "heading", "headingFrom", "fixed")},
                         {"kind": "bench", "source": "truth", "heading": 90.0, "headingFrom": "truth", "fixed": "added"})
        self.assertEqual(st, {"truth:kiosk": "holds", "truth:there": "matches"})  # (OSM's bench 1 m away: it can retire)

    def test_the_states_when_the_source_changes(self):
        recs = [dict(self.RECS[0], x=10.03), dict(self.RECS[1], x=21.0)]  # (the manhole 3 cm off what was recorded; the shelter 1 m)
        _, st = self.run_facts([{"id": "dtmp:1", "x": 10.03, "y": 0.0, "was": {"x": 10.0, "y": 0.0}},
                                {"id": "shelter:zps:a", "variant": "P.12", "was": {"x": 20.0, "y": 0.0}},
                                {"id": "dtmp:9", "variant": "x", "was": {"x": 5.0, "y": 0.0}},
                                {"id": "osm:node/5", "drop": True, "was": {"x": 30.0, "y": 0.0}},
                                {"id": "dtmp:7", "variant": "x", "was": {"x": 5.0, "y": 500.0}}], recs)
        # (the source unchanged within 5 cm holds; a record moved since it was recorded, or gone, is looked at again; a
        # dropped record the source dropped too matches; a fact far from the line is not this line's)
        self.assertEqual(st, {"dtmp:1": "holds", "shelter:zps:a": "changed", "dtmp:9": "changed", "osm:node/5": "matches"})

    def test_a_group_with_headings_from_several_ways(self):
        recs = [{"id": "a", "kind": "bench", "x": 1, "y": 2, "mount": "ground", "source": "osm", "heading": 10.0, "headingFrom": "osm"},
                {"id": "b", "kind": "bench", "x": 3, "y": 4, "mount": "ground", "source": "osm", "heading": 20.0, "headingFrom": "way"},
                {"id": "c", "kind": "bench", "x": 5, "y": 6, "mount": "ground", "source": "osm"}]
        g = F.pack(recs)
        self.assertEqual(g[0]["headingFrom"], ["osm", "way", None])
        self.assertEqual(F.records(json.loads(json.dumps(g))), recs)

    def test_the_truth_files_facts_are_well_formed(self):
        truth = json.loads(pathlib.Path(ROOT, "data", "truth.json").read_text(encoding="utf-8"))
        facts = sources.overriding(truth, "features")
        self.assertTrue(facts)
        for f in facts:
            self.assertTrue(f.get("source"), f["id"])
            if f["id"].startswith("truth:"):
                self.assertTrue({"kind", "x", "y"} <= set(f), f["id"])
            else:
                self.assertTrue({"x", "y"} <= set(f.get("was") or {}), f"{f['id']}: the source's place when it was recorded")
                self.assertTrue(set(f) & {"x", "heading", "drop", "variant", "bench"}, f["id"])


class OnSupports(unittest.TestCase):
    def test_an_archive_pole_is_the_surveyed_one_a_light_stands_on_it(self):
        sup = [{'id': 'catenary_pole:ti:1', 'kind': 'catenary_pole', 'source': 'dtm-ti-wms', 'x': 10.0, 'y': 5.0},
               {'id': 'catenary_pole:rule:x', 'kind': 'catenary_pole', 'source': 'rule:placement', 'x': 50.0, 'y': 5.0}]
        recs = [{'id': 'dtmp:1', 'kind': 'pole', 'x': 10.3, 'y': 5.0}, {'id': 'dtmp:2', 'kind': 'light_on_pole', 'x': 9.6, 'y': 5.2},
                {'id': 'dtmp:3', 'kind': 'pole', 'x': 50.2, 'y': 5.0}, {'id': 'dtmp:4', 'kind': 'manhole', 'x': 10.0, 'y': 5.0},
                {'id': 'dtmp:5', 'kind': 'pole', 'x': 12.0, 'y': 5.0}]
        kept, dropped = F.on_supports(recs, sup)
        self.assertEqual(dropped, 1)
        self.assertEqual([(o['id'], o.get('on')) for o in kept],
                         [('dtmp:2', 'catenary_pole:ti:1'), ('dtmp:3', None), ('dtmp:4', None), ('dtmp:5', None)])
        self.assertEqual(sup[0]['ids'], ['dtmp:1'])       # (the rule's support takes none: it stands by no source)


if __name__ == "__main__":
    unittest.main()
