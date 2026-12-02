# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stop points of the tracks and each stop's (tools/stop_points.py, #715): python -P -E tools/test_stop_points.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_platforms as C  # noqa: E402
import stop_points as S  # noqa: E402
from test_city_platforms import plain, way  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_paths  # noqa: E402


def tracks(run=(1, -1)):
    """Two tracks 3 m apart: edge 0 at y 0 run eastwards, edge 1 at y 3 run westwards."""
    return track_paths.Tracks(graph([[(0, 0), (400, 0)], [(0, 3), (400, 3)]], []), list(run))


def platforms(T, *ways):
    beside = C.Beside(T)
    return C.world(C.osm_platforms(list(ways), plain, T.lines), beside), beside


class World(unittest.TestCase):
    def test_a_sign_belongs_to_the_track_whose_doors_side_it_stands_on(self):
        T = tracks()
        self.assertEqual(S.on_track(T, 100.0, -3.0, 6.0), (0, 100.0, 3.0, True))    # right of the eastward track
        self.assertEqual(S.on_track(T, 100.0, 6.0, 6.0)[:1], (1,))                  # right of the westward one
        self.assertIsNone(S.on_track(T, 100.0, -9.0, 6.0))                          # 9 m off
        # a point on a track's centre line is that track's own, and no pole
        self.assertEqual(S.on_track(T, 100.0, 3.2, 6.0)[0::3], (1, False))
        # between two tracks run the same way: right of the upper one only
        self.assertEqual(S.on_track(tracks(run=(1, 1)), 100.0, 1.6, 6.0)[0], 1)

    def test_on_one_track_run_both_ways_a_placed_sign_on_either_side(self):
        # (Libuš: one track with no way of its own, a platform on either side; the maintainer's sign for the departures
        # stands left of the track as drawn, #967)
        T = track_paths.Tracks(graph([[(0, 0), (400, 0)]], []), [0])
        self.assertIsNone(S.on_track(T, 100.0, 2.5, S.TRUTH_SIDE))
        self.assertEqual(S.on_track(T, 100.0, 2.5, S.TRUTH_SIDE, either=True), (0, 100.0, 2.5, True))
        # (on a track with a way of its own, the left is the other direction's still)
        self.assertIsNone(S.on_track(track_paths.Tracks(graph([[(0, 0), (400, 0)]], []), [1]), 100.0, 2.5, S.TRUTH_SIDE, either=True))
        # a platform's path takes the poles on its doors' side only: the other direction's sign is across the track
        rt = T.path(0)[0]
        pts = [{"on": [100.0, 0.0], "at": [100.0, 2.5]}, {"on": [150.0, 0.0], "at": [150.0, -2.5]}, {"on": [200.0, 0.0]}]
        self.assertEqual(S.along(rt, pts), [(150.0, 1), (200.0, 2)])
        # the placed one is kept up to a platform's reach of its track (Výtoň C's at 8.15 m), the survey's to SIDE
        pts = S.signs(tracks(), truth=[(100.0, -10.0)], dtm=[(200.0, -10.0)])
        self.assertEqual([(p["src"], p["on"]) for p in pts], [("truth", [100.0, 0.0])])

    def test_the_signs_as_points_the_same_sign_once(self):
        T = tracks()
        pts = S.signs(T, truth=[(150.0, 0.2)],                       # placed at a pin on the track
                      dtm=[(151.0, -3.0), (151.8, -3.1),              # the survey's pole beside it, in both layers
                           (250.0, -3.0), (300.0, 5.5), (300.0, -9.0)])
        self.assertEqual([(p["src"], p["on"], p["edge"]) for p in pts],
                         [("truth", [150.0, 0.0], 0), ("dtm", [250.0, 0.0], 0), ("dtm", [300.0, 3.0], 1)])
        self.assertEqual((pts[0]["at"], pts[0]["off"]), ([151.0, -3.0], -3.0))   # (the placed sign takes the survey's pole)
        self.assertEqual((pts[1]["at"], pts[1]["off"]), ([250.0, -3.0], -3.0))

    def test_a_platforms_points_and_what_stands_in_for_a_sign(self):
        T = tracks()
        pl, beside = platforms(T, way([(100, -3), (160, -3)], 1),     # a sign along it
                               way([(200, -3), (260, -3)], 2),         # none: OSM's stop position on its track
                               way([(300, -3), (360, -3)], 3))         # nothing: the rule
        pts = S.world(T, pl, beside, [], [(158.0, -3.0), (190.0, -3.0), (99.0, -3.0)], [(255.0, 0.3), (255.0, 3.2)])
        # (a platform holds the signs along it, from BACK before its rear end to AHEAD past its front: all three here;
        # OSM's position on the other track is not this platform's)
        self.assertEqual([[(pts[k]["src"], pts[k]["on"][0]) for k in p["points"]] for p in pl],
                         [[("dtm", 158.0), ("dtm", 190.0), ("dtm", 99.0)], [("osm", 255.0)], [("rule", 359.5)]])
        self.assertNotIn("at", pts[pl[1]["points"][0]])

    def test_track_run_both_ways_has_the_other_directions_point(self):
        T = tracks(run=(0, 0))
        pl, beside = platforms(T, way([(100, -3), (160, -3)], 1))
        pts = S.world(T, pl, beside, [], [], [], both=[0])
        self.assertEqual([(pts[k]["src"], pts[k]["on"][0], pts[k].get("back", 0)) for k in pl[0]["points"]],
                         [("rule", 159.5, 0), ("rule", 100.5, 1)])


class Bind(unittest.TestCase):
    def setUp(self):
        self.T = tracks()
        self.pl, self.beside = platforms(self.T, way([(100, -3), (190, -3)], 1))

    def stop(self, sid, x, platform=0, name="Stop"):
        return {"id": sid, "name": name, "code": sid, "q": [x, -1.5], "lines": ["9"], "platform": platform}

    def bind(self, stops, truth=(), dtm=(), named=None):
        pts = S.world(self.T, self.pl, self.beside, list(truth), list(dtm), [])
        return pts, S.bind(self.T, self.pl, stops, pts, self.beside, named or {})

    def test_the_point_nearest_the_reference(self):
        pts, (g, h) = self.bind([self.stop("G", 187.0), self.stop("H", 131.0)], dtm=[(188.0, -3.0), (130.0, -3.0)])
        self.assertEqual([pts[s["point"]]["on"][0] for s in (g, h)], [188.0, 130.0])   # (a terminus's two signs)
        self.assertEqual((g["ref"], "far" in g), ("gtfs", False))

    def test_osms_position_first_unless_only_the_timetables_has_a_sign_near(self):
        signs = [(188.0, -3.0), (160.0, -3.0)]
        # OSM's position at 162: the sign at 160
        pts, (a,) = self.bind([self.stop("A", 187.0)], dtm=signs, named={"Stop": [(162.0, 0.0)]})
        self.assertEqual((pts[a["point"]]["on"][0], a["ref"]), (160.0, "osm"))
        # OSM's position mid-platform, 19 m behind the sign the timetable's point stands at: the timetable's
        pts, (a,) = self.bind([self.stop("A", 187.0)], dtm=signs[:1], named={"Stop": [(169.0, 0.0)]})
        self.assertEqual((pts[a["point"]]["on"][0], a["ref"], "far" in a), (188.0, "gtfs", False))

    def test_a_sign_far_from_its_reference_is_flagged_and_a_placed_one_is_not(self):
        pts, (a,) = self.bind([self.stop("A", 187.0)], dtm=[(150.0, -3.0)])
        self.assertEqual((pts[a["point"]]["on"][0], a["far"]), (150.0, 37.0))
        # the maintainer's placed sign comes before the survey's nearer one, and is not asked again
        pts, (a,) = self.bind([self.stop("A", 187.0)], truth=[(150.0, -3.0)], dtm=[(188.0, -3.0)])
        self.assertEqual((pts[a["point"]]["src"], pts[a["point"]]["on"][0], "far" in a), ("truth", 150.0, False))

    def test_a_sign_placed_for_a_stop_is_its_point(self):
        # (#967: Lazarská A's 9.8 m behind the piece of platform OSM drew, Olšanské hřbitovy D's on its own track)
        stops = [self.stop("A", 187.0), self.stop("B", 150.0)]
        pts = S.world(self.T, self.pl, self.beside, [(80.0, -3.0)], [(188.0, -3.0), (151.0, -3.0)], [])
        S.bind(self.T, self.pl, stops, pts, self.beside, {})
        self.assertEqual([pts[s["point"]]["on"][0] for s in stops], [188.0, 151.0])   # (20 m behind the rear end: not the platform's)
        S.bind(self.T, self.pl, stops, pts, self.beside, {}, {"A": (80.0, -3.0)})
        a, b = stops
        self.assertEqual((pts[a["point"]]["src"], pts[a["point"]]["on"][0], a["ref"], "far" in a), ("truth", 80.0, "placed", False))
        self.assertEqual(pts[b["point"]]["on"][0], 151.0)   # (another stop does not take it)

    def test_a_stop_without_a_platform_takes_a_sign_of_its_own_track(self):
        pts, (a, b) = self.bind([self.stop("A", 300.0, None), self.stop("B", 360.0, None)], dtm=[(304.0, -3.0), (305.0, 6.0)])
        self.assertEqual((pts[a["point"]]["on"], b["point"]), ([304.0, 0.0], None))   # (B: none within ALONG; the other track's is not its)

    def test_the_counts(self):
        pts, stops = self.bind([self.stop("A", 187.0), self.stop("B", 360.0, None)], dtm=[(150.0, -3.0)])
        c = S.summary(pts, stops)
        self.assertEqual((c["points"], c["stops"]["dtm"], c["none"], c["far"], c["ask"]), ({"dtm": 1}, 1, 1, 1, 2))

    def test_a_lines_signs_against_the_citys(self):
        pts, stops = self.bind([self.stop("A", 187.0, name="One")], dtm=[(188.0, -3.0)])
        line = {"path": [[0, 0], [400, 0]], "stops": [{"name": "One", "s": 187.0, "sign": 188.2, "signSrc": "dtmpoints"},
                                                    {"name": "Two", "s": 300.0, "sign": 300.0, "signSrc": "osm"}]}
        rows = S.line_check(line, stops, pts)
        self.assertEqual([(r[0], r[1], r[2]) for r in rows], [("One", "dtmpoints", "dtm"), ("Two", "osm", None)])
        self.assertAlmostEqual(rows[0][3], 0.2)


if __name__ == "__main__":
    unittest.main()
