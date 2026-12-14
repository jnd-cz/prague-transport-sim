# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's platforms and the stops bound to them (tools/city_platforms.py, #715 step 4):
python -P -E tools/test_city_platforms.py"""
from contextlib import redirect_stdout
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_platforms as C  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_paths  # noqa: E402


def plain(lat, lon):
    """A frame for the tests: a position's two numbers are its metres."""
    return lat, lon


def way(pts, wid=1, **tags):
    return {"id": wid, "tags": {"railway": "platform", **tags}, "geometry": [{"lat": x, "lon": y} for x, y in pts]}


def tracks(run=(1, -1)):
    """Two tracks 3 m apart: edge 0 at y 0 run eastwards, edge 1 at y 3 drawn eastwards and run westwards."""
    return track_paths.Tracks(graph([[(0, 0), (400, 0)], [(0, 3), (400, 3)]], []), list(run))


class Platforms(unittest.TestCase):
    def test_osm_platforms_beside_a_track(self):
        T = tracks()
        ways = [way([(100, -3), (160, -3)], 11, shelter="yes", width="2,5 m", name="Stop"),   # beside the east track
                way([(100, 40), (160, 40)], 12),                                               # 37 m off any track
                way([(200, -3), (260, -3)], 13, subway="yes"),                                 # a metro platform
                way([(300, -2), (360, -2), (360, -5), (300, -5), (300, -2)], 14)]              # an area
        out = C.osm_platforms(ways, plain, T.lines)
        self.assertEqual([(p["p"][0], p["area"], p["w"], p["shelter"], p["name"], p["way"]) for p in out],
                         [([100.0, -3.0], 0, 2.5, 1, "Stop", 11), ([300.0, -2.0], 1, 0, 0, "", 14)])
        self.assertEqual(len(out[1]["p"]), 4)   # (an area's ring, its closing point dropped)

    def test_a_platform_is_its_tracks_by_the_doors_side(self):
        T = tracks()
        osm = C.osm_platforms([way([(100, -3), (160, -3)], 1),      # right of the eastward track
                               way([(100, 6), (160, 6)], 2),         # right of the westward one
                               way([(100, 1.2), (160, 1.2)], 3)],    # between them, nearer the eastward track, on its left
                              plain, T.lines)
        out = C.world(osm, C.Beside(T))
        # (the island lies left of both tracks' ways: the nearest)
        self.assertEqual([(p["edge"], p["side"], p["known"]) for p in out], [(0, -1, 1), (1, -1, 1), (0, 1, 1)])
        # between two tracks run the same way it is the platform of the one it is right of, though the other is nearer
        island = C.world(C.osm_platforms([way([(100, 1.2), (160, 1.2)], 3)], plain, T.lines), C.Beside(tracks(run=(1, 1))))
        self.assertEqual((island[0]["edge"], island[0]["side"]), (1, -1))
        # where the way trams run is not known, the nearest track, as drawn
        unknown = C.world(C.osm_platforms([way([(100, 1.2), (160, 1.2)], 3)], plain, T.lines), C.Beside(tracks(run=(0, 0))))
        self.assertEqual((unknown[0]["edge"], unknown[0]["side"], unknown[0]["known"]), (0, 1, 0))

    def test_a_platform_past_a_node_is_the_edges_it_lies_beside(self):
        # (two edges in a line that meet at x 100: each one's path runs on past the node, so both are as near; #1058)
        T = track_paths.Tracks(graph([[(0, 0), (100, 0)], [(100, 0), (200, 0)]], []), [1, 1])
        out = C.world(C.osm_platforms([way([(104, -3), (135, -3)], 1), way([(60, -3), (96, -3)], 2)], plain, T.lines), C.Beside(T))
        self.assertEqual([(p["edge"], p["side"]) for p in out], [(1, -1), (0, -1)])

    def test_the_timetables_stops_bound_to_the_platforms(self):
        T = tracks()
        beside = C.Beside(T)
        platforms = C.world(C.osm_platforms([way([(100, -3), (160, -3)], 1),          # right of the eastward track
                                             way([(100, 6), (160, 6)], 2),             # right of the westward one
                                             way([(162, -3), (170, -3)], 3),           # another OSM way of the first
                                             way([(300, -3), (340, -3)], 4)],          # no stop there
                                            plain, T.lines), beside)
        stops = [{"id": "A", "name": "Stop", "code": "A", "q": [158.0, -1.5], "lines": ["9"]},
                 {"id": "B", "name": "Stop", "code": "B", "q": [102.0, 4.5], "lines": ["9"]},
                 {"id": "C", "name": "Far", "code": "A", "q": [390.0, -1.5], "lines": ["9"]}]   # no platform within reach
        bound, twin, unused = C.bind(platforms, stops, beside)
        self.assertEqual(([s["platform"] for s in bound], twin, unused), ([0, 1, None], [2], [3]))
        self.assertNotIn("stop", platforms[0])   # (the world's platforms carry nothing of the timetable)
        out = C.joined(platforms, bound, twin, unused)
        self.assertEqual([(p.get("id"), p.get("twin", 0), p.get("unused", 0), p["fb"]) for p in out],
                         [("A", 0, 0, 0), ("B", 0, 0, 0), (None, 1, 0, 0), (None, 0, 1, 0), ("C", 0, 0, 1)])
        self.assertEqual(out[4]["p"], [[390.0, -1.5]])   # (the stop's point stands for the platform OSM has not)
        none, names = C.flags(platforms, bound)
        self.assertEqual(([s["id"] for s in none], names), (["C"], []))

    def test_a_stop_left_over_takes_its_own_tracks_platform(self):
        # (the maintainer, #962: a terminus's arrival and departure stops along one platform; a loop's second track,
        # whose passengers step onto the track's surface beside the common platform)
        T = track_paths.Tracks(graph([[(0, 0), (400, 0)], [(0, 3), (400, 3)]], []), [1, 1])   # two tracks run eastwards
        beside = C.Beside(T)
        platforms = C.world(C.osm_platforms([way([(100, -3), (190, -3)], 1)], plain, T.lines), beside)   # right of track 0
        stops = [{"id": "G", "name": "End", "code": "G", "q": [188.0, -1.5], "lines": ["23"]},   # at the platform's front
                 {"id": "H", "name": "End", "code": "H", "q": [130.0, -1.5], "lines": ["23"]},   # along it, behind
                 {"id": "X", "name": "End", "code": "X", "q": [150.0, 4.5], "lines": ["13"]},    # by the second track
                 {"id": "R", "name": "End", "code": "R", "q": [85.0, -1.5], "lines": ["6"]}]     # 15 m behind its rear end
        bound, twin, unused = C.bind(platforms, stops, beside)
        self.assertEqual([(s["platform"], s.get("shares", 0), s.get("across", 0)) for s in bound],
                         [(0, 0, 0), (0, 1, 0), (None, 0, 0), (None, 0, 0)])
        # (X stands by the second track: the first track's platform is not its own track's; R on the road before the
        # platform, not along it: Ústřední dílny DP G)
        out = C.joined(platforms, bound, twin, unused)
        self.assertEqual([(p.get("id"), p["fb"]) for p in out], [("G", 0), ("H", 1), ("X", 1), ("R", 1)])
        # a stop on the far side of its own track from the only platform there
        island = C.world(C.osm_platforms([way([(100, 1.5), (190, 1.5)], 2)], plain, T.lines), beside)   # right of track 1
        far = [{"id": "D", "name": "Loop", "code": "D", "q": [150.0, 6.0], "lines": ["13"]}]             # left of track 1
        bound, _, unused = C.bind(island, far, beside)
        self.assertEqual((island[0]["edge"], bound[0]["platform"], bound[0].get("across"), bound[0].get("shares"), unused), (1, 0, 1, None, []))
        self.assertEqual(C.joined(island, bound)[0]["id"], "D")   # (the platform's only stop: its own)

    def test_the_platforms_served_both_ways_are_a_facts_places(self):
        T = tracks()
        pl = C.world(C.osm_platforms([way([(100, -3), (160, -3)], 1), way([(300, -2), (360, -2), (360, -5), (300, -5), (300, -2)], 2)],
                                     plain, T.lines), C.Beside(T))
        self.assertEqual(C.both_ways(pl, [[330.0, -3.5], [130.0, -4.0]]), [0, 1])   # (inside the area; a metre off the line)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(C.both_ways(pl, [[200.0, -3.0]]), [])                   # 40 m from either: said, not guessed
        self.assertIn("lies on no platform", out.getvalue())

    def test_a_platform_the_maintainer_gave_is_the_worlds(self):
        # (#967: data/truth.json cityPlatforms, by its two ends or by its front and T3 cars back along the track)
        T = tracks()
        beside = C.Beside(T)
        facts = [{"front": [150.0, 0.2], "cars": 2, "type": "street", "id": "S", "stop": "Street", "code": "A"},
                 {"ends": [[200.0, 6.0], [240.0, 6.0]], "type": "platform", "id": "P", "stop": "Plat", "code": "B"},
                 {"front": [150.0, 40.0], "cars": 1, "type": "street", "id": "F", "stop": "Far"}]
        out = io.StringIO()
        with redirect_stdout(out):
            given = C.given_platforms(facts, T)
        self.assertIn("lies by no track", out.getvalue())   # (the third: said, not guessed)
        st = given[0]
        self.assertEqual((st["given"], st["type"], st["name"], st["way"]), ("S", "street", "Street", None))
        # 2 cars back from the front, the way the eastward track runs, POLE_OFF right of it
        self.assertAlmostEqual(st["p"][0][0], 150 - 2 * C.CAR, places=1)
        self.assertEqual((st["p"][-1], {q[1] for q in st["p"]}), ([150.0, -C.POLE_OFF], {-C.POLE_OFF}))
        self.assertEqual(given[1]["p"], [[200.0, 6.0], [240.0, 6.0]])
        platforms = C.world(C.osm_platforms([way([(300, -3), (340, -3)], 9)], plain, T.lines) + given, beside)
        self.assertEqual([(p.get("edge"), p.get("side")) for p in platforms], [(0, -1), (0, -1), (1, -1)])
        stops = [{"id": "S", "name": "Street", "code": "A", "q": [151.0, -1.5], "lines": ["9"]},
                 {"id": "P", "name": "Plat", "code": "B", "q": [199.0, 4.5], "lines": ["9"]}]
        bound, _, _ = C.bind(platforms, stops, beside)
        self.assertEqual([s["platform"] for s in bound], [1, 2])   # (bound as to OSM's)
        # OSM draws it since: the fact may go
        self.assertEqual([(g["given"], w) for g, w in C.given_drawn(given, C.osm_platforms([way([(201, 5), (239, 5)], 7)], plain, T.lines))],
                         [("P", 7)])

    def test_a_stop_the_maintainer_placed_binds_there(self):
        # (#967: data/truth.json stopPlaces: the timetable's point wrong, the stop at its sign; Hercovka B)
        stops = [{"id": "M", "name": "Moved", "code": "B", "q": [10.0, 0.0]}, {"id": "K", "name": "Kept", "code": "A", "q": [5.0, 5.0]}]
        facts = [{"id": "M", "kind": "misplaced", "at": [150.0, -2.0], "feed": [10.0, 0.0]},
                 {"id": "K", "kind": "street", "feed": [0.0, 5.0]},     # (the timetable has moved it 5 m since)
                 {"id": "X", "kind": "not built", "stop": "Gone"}]       # (no such stop in the timetable)
        out = io.StringIO()
        with redirect_stdout(out):
            C.placed_stops(stops, facts)
        self.assertEqual((stops[0]["q"], stops[0]["feed"], stops[1]["q"], "feed" in stops[1]), ([150.0, -2.0], [10.0, 0.0], [5.0, 5.0], False))
        self.assertIn("moved 5.0 m since the fact", out.getvalue())
        self.assertIn("Gone  (X) is not a tram stop", out.getvalue())

    def test_how_osms_name_stands_to_the_timetables(self):
        self.assertIsNone(C.name_kind("", "Muzeum"))
        self.assertIsNone(C.name_kind("Muzeum", "Muzeum"))
        for osm, feed in (("Ke stírce", "Ke Stírce"), ("Okroulická", "Okrouhlická"), ("Museum", "Muzeum"),
                          ("Vitězné náměstí", "Vítězné náměstí"), ("Divadlo Pod Palmovkou", "Divadlo pod Palmovkou")):
            self.assertEqual(C.name_kind(osm, feed), "spelling", osm)
        self.assertEqual(C.name_kind("Palackého náměstí (nábřeží)", "Palackého náměstí"), "suffix")
        self.assertEqual(C.name_kind("Anděl", "Na Knížecí"), "other")
        self.assertEqual(C.name_kind("Flora", "Florenc"), "other")   # (two letters apart: another name)

    def test_a_lines_platforms_against_the_citys(self):
        city = [{"p": [[0, 0], [9, 0]], "area": 0, "w": 0, "shelter": 0, "name": "A", "id": "1", "code": "A", "fb": 0},
                {"p": [[0, 5], [9, 5]], "area": 0, "w": 0, "shelter": 0, "name": "B", "id": "2", "code": "B", "fb": 0}]
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            mine = [{**city[0], "side": -1, "s0": 4.0},               # (where the line draws it: not compared)
                    {**city[1], "id": None, "unused": 1},             # the line saw no stop there
                    {"p": [[50, 0], [59, 0]], "name": "C"}]           # not the city's
            with open(os.path.join(root, "data", "line9.json"), "w", encoding="utf-8") as f:
                json.dump({"platforms": mine}, f)
            with open(os.path.join(root, "data", "line9.dtm.json"), "w", encoding="utf-8") as f:
                json.dump({}, f)                                      # (another file of the line: not read)
            (ln, total, same, differ, missing), = C.lines_check(city, root)
        self.assertEqual((ln, total, same, missing), ("9", 3, 1, ["C"]))
        self.assertEqual(differ, [("B", "B", {"id": (None, "2"), "unused": (1, None)})])

    def test_the_two_files_read_back_as_a_lines_records(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            world = [{"p": [[0, 0], [9, 0]], "area": 0, "w": 0, "shelter": 1, "name": "Osm", "way": 5, "edge": 0, "side": -1, "known": 1}]
            stops = [{"id": "1", "name": "Feed", "code": "A", "q": [8, 1], "lines": ["9"], "platform": 0}]
            for name, doc in (("city.platforms.json", {"format": C.FORMAT, "graph": "g1", "platforms": world}),
                              ("city.stops.json", {"format": 1, "graph": "g1", "stops": stops, "twin": [], "unused": []})):
                with open(os.path.join(root, "data", name), "w", encoding="utf-8") as f:
                    json.dump(doc, f)
            built, out = C.load_joined(root)
            self.assertEqual((built, out), ("g1", [{"p": [[0, 0], [9, 0]], "area": 0, "w": 0, "shelter": 1, "name": "Feed",
                                                     "code": "A", "stop": [8, 1], "lines": ["9"], "id": "1", "fb": 0}]))
            with open(os.path.join(root, "data", "city.stops.json"), "w", encoding="utf-8") as f:
                json.dump({"format": 1, "graph": "g2", "stops": stops, "twin": [], "unused": []}, f)
            with self.assertRaises(SystemExit):
                C.load_joined(root)   # (the stops of another graph's build)


if __name__ == "__main__":
    unittest.main()
