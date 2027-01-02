# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track styles built offline (tools/track_styles.py, #479): python -P -E tools/test_track_styles.py."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo  # noqa: E402
import track_styles as T  # noqa: E402


def rect(x0, x1, y0, y1, c, l=0, z=200.0):
    return {"c": c, "l": l, "r": [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]}


STOPS = [{"name": "A", "s": 0.0}, {"name": "B", "s": 100.0}, {"name": "C", "s": 300.0}, {"name": "B", "s": 400.0}]
DATA = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": STOPS}


class Styles(unittest.TestCase):
    def test_the_users_mark_runs_between_the_closest_stops_of_its_names_on_every_line(self):
        # (#715 step 3: whichever line asked; each pass either way between the closest stops of the two names, so B - C
        # on the way out and C - B back, never A - B over C)
        truth = {"trackStyles": [{"line": "y", "from": "A", "to": "B", "style": "ballast"},
                                 {"line": "x", "from": "C", "to": "B", "style": "embedded"}]}
        self.assertEqual([(x["s0"], x["s1"], x["style"], x["mark"]) for x in T.sections(DATA, truth, None)],
                         [(0.0, 100.0, "ballast", 0), (100.0, 300.0, "embedded", 1), (300.0, 400.0, "embedded", 1)])

    def test_a_mark_asked_one_way_holds_on_a_line_the_other_way_with_its_via_stops_between(self):
        back = {"line": "y", "path": [[0.0, 0.0], [600.0, 0.0]],
                "stops": [{"name": "D", "s": 50.0}, {"name": "V", "s": 150.0}, {"name": "A", "s": 250.0}]}
        mark = {"line": "x", "from": "A", "to": "D", "via": ["V"], "style": "panels"}
        self.assertEqual([(x["s0"], x["s1"]) for x in T.sections(back, {"trackStyles": [mark]}, None)], [(50.0, 250.0)])
        # (the same names with none of its via stops between: another street, not its place)
        self.assertEqual(T.sections(back, {"trackStyles": [{**mark, "via": ["W"]}]}, None), [])

    def test_a_mark_for_one_track_keeps_to_the_line_that_asked(self):
        mark = {"line": "y", "from": "C", "to": "B", "track": "back", "style": "grass"}
        self.assertEqual(T.sections(DATA, {"trackStyles": [mark]}, None, track="back"), [])
        self.assertEqual(len(T.sections({**DATA, "line": "y"}, {"trackStyles": [mark]}, None, track="back")), 2)

    def test_a_platform_whose_ring_crosses_itself_is_a_hole_over_its_whole_length(self):
        # (OSM's ring passing one point twice: buffer(0) makes it a MultiPolygon, which has no exterior; the pack of
        # 2026-12-14 stopped on it once #1301 put such a platform beside a track)
        ring = [[90.0, 3.0], [100.0, 4.5], [110.0, 3.0], [110.0, 6.0], [100.0, 4.5], [90.0, 6.0]]
        bow = {**DATA, "stops": [], "platforms": [{"p": ring}]}
        got = [h for h in T.holes(bow) if h["kind"] == "platform"]
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0]["s0"], 90.0 - T.HOLE["platform"])
        self.assertAlmostEqual(got[0]["s1"], 110.0 + T.HOLE["platform"])

    def test_green_under_the_axis_for_20_m_is_grass_track(self):
        sv = T.Survey({"areas": [rect(100, 160, -5, 5, "green"), rect(200, 212, -5, 5, "green"), rect(0, 600, -20, 20, "road", 1)]})
        secs = T.sections(DATA, {"trackStyles": []}, sv)
        self.assertEqual(secs, [{"s0": 100, "s1": 160, "style": "grass", "source": "survey"}])   # (the 12 m piece is too short)

    def test_the_green_under_a_bridge_or_over_a_tunnel_is_not_the_tracks(self):
        # (the Hlubočepy viaduct: the valley's green under the deck made its sleepers grass, 2026-12-22)
        sv = T.Survey({"areas": [rect(100, 400, -5, 5, "green")]})
        secs = T.sections({**DATA, "bridges": [[150.0, 250.0]], "tunnels": [[300.0, 380.0]]}, {"trackStyles": []}, sv)
        # (a bridge's head, BRIDGE_HEAD m inside its end, meets the ground at grade: its green still counts)
        self.assertEqual([(x["s0"], x["s1"]) for x in secs], [(100, 156), (244, 296)])

    def test_short_gaps_are_one_section_and_the_users_marks_win(self):
        sv = T.Survey({"areas": [rect(100, 160, -5, 5, "green"), rect(180, 260, -5, 5, "green"), rect(360, 440, -5, 5, "green")]})
        truth = {"trackStyles": [{"line": "x", "from": "C", "to": "D", "style": "embedded"}]}
        secs = T.sections({**DATA, "stops": STOPS[:3] + [{"name": "D", "s": 400.0}]}, truth, sv)
        self.assertEqual([(x["s0"], x["s1"], x["style"], x["source"]) for x in secs],
                         [(100, 260, "grass", "survey"), (300.0, 400.0, "embedded", "user")])

    def test_the_list_takes_every_pass_and_leaves_the_users_marks_their_track(self):
        stops = [{"name": "A", "s": 0.0}, {"name": "B", "s": 100.0}, {"name": "C", "s": 300.0}, {"name": "B", "s": 400.0},
                 {"name": "A", "s": 550.0}]
        data = {**DATA, "stops": stops}
        truth = {"trackStyles": [{"line": "x", "from": "C", "to": "B", "style": "embedded"}],
                 "grassTrack": {"stretches": [{"from": "A", "to": "B"}, {"from": "C", "to": "B"}, {"at": "C"},
                                              {"from": "B", "to": "C", "removed": 2009}]}}
        secs = T.sections(data, truth, None)
        self.assertEqual([(x["s0"], x["s1"], x["source"], x.get("stretch")) for x in secs],
                         [(0.0, 100.0, "list", 0), (100.0, 300.0, "user", None), (300.0, 400.0, "user", None),
                          (400.0, 550.0, "list", 0)])   # (the maintainer's mark holds on both passes of C - B: the list yields)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_mark_between_two_points_runs_between_their_route_positions(self):
        ll = [list(map(float, T.Frame().ll(x, y))) for x, y in ((420.0, 3.0), (180.0, -2.0))]
        truth = {"trackStyles": [{"line": "x", "between": ll, "style": "grass"}],
                 "grassTrack": {"stretches": [{"from": "B", "to": "C"}]}}
        secs = T.sections(DATA, truth, None)
        self.assertEqual([(round(x["s0"], 3), round(x["s1"], 3), x["source"]) for x in secs],
                         [(100.0, 180.0, "list"), (180.0, 420.0, "user")])
        to_stop = {"trackStyles": [{"line": "x", "between": [ll[1], "B"], "style": "grass"}]}   # (B at 100 and 400: the nearer)
        self.assertEqual([(round(x["s0"], 2), round(x["s1"], 2)) for x in T.sections(DATA, to_stop, None)], [(100.0, 180.0)])
        far = [list(map(float, T.Frame().ll(x, y))) for x, y in ((420.0, 30.0), (180.0, 0.0))]
        self.assertEqual(T.sections(DATA, {"trackStyles": [{"line": "x", "between": far, "style": "grass"}]}, None), [])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_mark_between_two_points_is_the_part_of_the_track_between_them_a_route_shares(self):
        # (docs/decisions/2026-12-01-world-and-service.md: a line with a route over the city's graph)
        from test_track_paths import graph
        import track_marks
        import track_paths
        tracks = track_paths.Tracks(graph([[(0, 0), (600, 0)], [(0, 3), (600, 3)]], []), [1, -1])   # a double track
        T._CITY["g1"] = (tracks, track_marks.passes_of(tracks))
        self.addCleanup(T._CITY.pop, "g1")
        ll = lambda *pts: [list(map(float, T.Frame().ll(x, y))) for x, y in pts]  # noqa: E731
        line = {"line": "x", "path": [[0, 0], [600, 0]], "stops": [],
                "route": {"graph": "g1", "path": [[0, 1, 0.0, 600.0, 0.0, 600.0]], "pathBack": [[1, -1, 600.0, 0.0, 0.0, 600.0]]}}
        both = {"line": "y", "between": ll((180.0, -2.0), (420.0, 3.0)), "style": "grass"}
        self.assertEqual(T.mark_places(line, both), [(180.0, 420.0)])
        self.assertEqual(T.mark_places(line, both, "back"), [(180.0, 420.0)])       # (both tracks, at the same positions)
        # a line that joins the track at x 400 takes the 20 m of the mark it shares, whichever line asked
        joins = {**line, "path": [[400, 0], [600, 0]], "route": {"graph": "g1", "path": [[0, 1, 400.0, 600.0, 0.0, 200.0]]}}
        self.assertEqual(T.mark_places(joins, both), [(0.0, 20.0)])
        # a mark for one track is the track its points lie on: here the other direction's
        one = {"line": "y", "between": ll((180.0, 3.0), (420.0, 3.0)), "style": "grass", "track": "one"}
        self.assertEqual((T.mark_places(line, one), T.mark_places(line, one, "back")), ([], [(180.0, 420.0)]))
        own = {"line": "y", "between": ll((180.0, 0.0), (420.0, 0.0)), "style": "grass", "track": "one"}
        self.assertEqual((T.mark_places(line, own), T.mark_places(line, own, "back")), ([(180.0, 420.0)], []))
        secs = T.sections(line, {"trackStyles": [both, one]}, None, track="back")
        self.assertEqual([(round(x["s0"]), round(x["s1"]), x["style"], x.get("track")) for x in secs], [(180, 420, "grass", "one")])
        # without a route over that graph: the older rule
        self.assertIsNone(T.mark_places({**line, "route": {"graph": "other", "path": line["route"]["path"]}}, both))
        self.assertIsNone(T.mark_places(DATA, both))
        # the list's stretches by their points too
        listed = {"trackStyles": [], "grassTrack": {"stretches": [{"from": "Gone", "to": "Renamed", "between": both["between"]}]}}
        self.assertEqual([(x["s0"], x["s1"], x["source"]) for x in T.sections(line, listed, None)], [(180.0, 420.0, "list")])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_grass_answer_holds_on_every_line_passing_its_points(self):
        # (#715 step 3: the card asked on line y; its points lie on line x's route)
        ll = [list(map(float, T.Frame().ll(x, y))) for x, y in ((420.0, 3.0), (180.0, -2.0))]
        truth = {"trackStyles": [], "grassReview": {"answers": [{"id": "g", "lines": ["y"], "between": ll, "answer": "grass"}]}}
        self.assertEqual([(round(x["s0"]), round(x["s1"]), x["source"]) for x in T.sections(DATA, truth, None)],
                         [(180, 420, "review")])

    def test_an_area_of_higher_rank_over_the_green_decides(self):
        sv = T.Survey({"areas": [rect(100, 200, -5, 5, "green"), rect(140, 160, -5, 5, "road"), rect(0, 600, -9, 9, "wall")]})
        self.assertEqual(sv.class_at(150, 0), "road")
        self.assertEqual(sv.class_at(120, 0), "green")
        self.assertIsNone(sv.class_at(300, 0))   # (a wall is not ground)


class Junctions(unittest.TestCase):
    """#546: paved track embedded at junctions and over road crossings' full width."""

    def paved(self, survey=None, **extra):
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}],
                **extra}
        return T.sections(data, {}, survey)

    def test_a_car_road_across_is_embedded_over_its_width(self):
        secs = self.paved(roads=[{"p": [[200, -20], [200, 20]], "w": 8, "c": 1}])
        self.assertEqual(spans_of(secs), [(196, 204, "embedded")])

    def test_the_surveys_carriageway_widens_it_and_admits_a_service_road(self):
        sv = T.Survey({"areas": [rect(192, 209, -10, 10, "road"), rect(382, 393.5, -10, 10, "road"),
                                 rect(0, 600, -0.5, 0.5, "cycle")]})
        secs = self.paved(sv, roads=[{"p": [[200, -20], [200, 20]], "w": 8, "c": 1},
                                     {"p": [[388, -20], [388, 20]], "w": 4},            # (service: no car flag)
                                     {"p": [[500, -20], [500, 20]], "w": 5}])           # (a cycleway: no carriageway)
        self.assertEqual(spans_of(secs), [(192, 209, "embedded"), (382, 393, "embedded")])

    def test_a_switch_to_its_frog_and_a_diamond_over_the_beds(self):
        secs = self.paved(switches=[{"s": 100.0, "frog": 12.0}],
                          tracks=[{"p": [[300, -20], [300, 20]]}, {"p": [[400, 0.2], [500, 0.2]]}])   # (across; along)
        self.assertEqual(spans_of(secs), [(97, 115, "embedded"), (299, 301, "embedded")])

    def test_close_pieces_join_grass_yields_and_ballast_keeps_its_switch(self):
        secs = self.paved(switches=[{"s": 100.0, "frog": 12.0}], roads=[{"p": [[125, -20], [125, 20]], "w": 6, "c": 1}])
        self.assertEqual(spans_of(secs), [(97, 128, "embedded")])
        tw = {"switches": [{"s": 100, "frog": 12}], "tracks": [{"p": [[300, -20], [300, 20]]}]}
        self.assertEqual(spans_of(styled("grass", **tw)), [(0, 97, "grass"), (97, 115, "embedded"), (115, 299, "grass"),
                                                          (299, 301, "embedded"), (301, 600, "grass")])
        self.assertEqual(spans_of(styled("ballast", **tw)), [(0, 600, "ballast")])   # (open ballast through them)


class OtherTracks(unittest.TestCase):
    """#546: every drawn track's own sections beyond our route."""

    def test_a_side_track_gets_its_crossings_diamond_and_switch(self):
        side = {"p": [[300.0, 20.0], [300.0, 220.0]]}                        # (40 m off our route at its nearest)
        branch = {"p": [[300.0, 120.0], [400.0, 160.0]]}                     # (leaves the side track at its y 120)
        across = {"p": [[250.0, 180.0], [350.0, 180.0]]}                     # (crosses it square at y 180)
        near = {"p": [[0.0, 3.0], [600.0, 3.0]]}                             # (the opposite track: the route's style)
        data = {"path": [[0.0, 0.0], [600.0, 0.0]], "tracks": [side, branch, across, near],
                "roads": [{"p": [[280, 60], [320, 60]], "w": 8, "c": 1}]}
        own = T.track_sections(data, None)
        self.assertNotIn(3, own)
        s = [(round(a), round(b), st) for a, b, st in own[0]]
        self.assertEqual(s, [(36, 44, "embedded"), (92, 108, "embedded"), (159, 161, "embedded")])   # (the road, the switch, the diamond)
        self.assertEqual([(round(a), round(b)) for a, b, _ in own[1]], [(0, 15)])   # (it leaves the side track)

    def test_green_under_a_side_track_is_grass(self):
        sv = T.Survey({"areas": [rect(290, 310, 40, 120, "green")]})
        own = T.track_sections({"path": [[0.0, 0.0], [600.0, 0.0]], "tracks": [{"p": [[300.0, 20.0], [300.0, 220.0]]}]}, sv)
        self.assertEqual([(a, b, st) for a, b, st in own[0]], [(20.0, 100.0, "grass")])

    def test_a_side_tracks_rails_over_ipr_by_the_ballast_band_for_40_m_are_open_ballast(self):
        # (#548: a side track 200 m long, its rails 0.18 m over IPR from 40 to 140 m along it, at IPR elsewhere; its own
        # embedded crossing at 80-90 m stays; a second stretch over IPR only 30 m long, 160-190 m, is no ballast)
        def ipr(xs, ys):
            return [100.0 - (0.18 if 40 <= y - 20 <= 140 or 160 <= y - 20 <= 190 else 0.0) for y in ys]
        tr = {"p": [[300.0, 20.0], [300.0, 220.0]], "zs": [100.0] * 101, "styles": [[80.0, 90.0, "embedded"]]}
        data = {"path": [[0.0, 0.0], [600.0, 0.0]], "tracks": [tr]}
        laid = T.ballast_runs(data, ipr)
        got = [(round(a), round(b), st) for a, b, st in tr["styles"]]
        self.assertEqual([g[2] for g in got], ["ballast", "embedded", "ballast"])
        self.assertTrue(all(abs(g[0] - w[0]) <= 12 and abs(g[1] - w[1]) <= 12 for g, w in zip(got, [(40, 80), (80, 90), (90, 140)])), got)
        self.assertAlmostEqual(laid, sum(b - a for a, b, st in tr["styles"] if st == "ballast"), places=0)
        self.assertEqual(got[1], (80, 90, "embedded"))
        # (laid anew on a rerun, and its bed's lift is the ballast's 0.17 m inside the run, 0 at the crossing)
        T.ballast_runs(data, ipr)
        self.assertEqual([(round(a), round(b), st) for a, b, st in tr["styles"]], got)
        T.own_lifts(data, {"embedded": 0, "setts": 0, "panels": 0, "grass": 0.04, "ballast": 0.17})
        at = lambda s: tr["lift"]["v"][int(s / tr["lift"]["step"])] * tr["lift"]["unit"]  # noqa: E731
        self.assertAlmostEqual(at(64), 0.17, places=2)
        self.assertAlmostEqual(at(84), 0.0, places=2)
        self.assertAlmostEqual(at(5), 0.0, places=2)
        # (a track at IPR's height throughout: panels, no lift)
        flat = {"p": [[300.0, 20.0], [300.0, 220.0]], "zs": [100.0] * 101}
        T.ballast_runs({"path": data["path"], "tracks": [flat]}, lambda xs, ys: [100.0] * len(xs))
        self.assertNotIn("styles", flat)


def scheme(*edges):
    """A toy scheme: each edge ((x0, y0, x1, y1), [[from, to, class], ...]) of a straight track."""
    graph = {"build": "g", "edges": {"xy": [[round(x0 * 1000), round(y0 * 1000), round((x1 - x0) * 1000), round((y1 - y0) * 1000)]
                                            for (x0, y0, x1, y1), _ in edges]}}
    classes = {"panels_bkv": "panels", "pavers": "pavers", "setts": "setts", "asphalt": "embedded", "grass": "grass", "open": "ballast"}
    return T.Scheme({"graph": "g", "classes": classes, "runs": {str(i): rs for i, (_, rs) in enumerate(edges)}}, graph)


class Baseline(unittest.TestCase):
    """#1112: IPR's network scheme where no fact or source has a section."""

    data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 100.0}]}

    def test_the_scheme_fills_what_nothing_else_says_and_unnamed_track_keeps_the_default(self):
        sc = scheme(((0, 0, 600, 0), [[0, 100, "asphalt"], [100, 200, "setts"], [200, 300, "panels_bkv"], [300, 400, "pavers"],
                                      [400, 500, "none"], [500, 600, "open_49e1"]]))
        truth = {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": "grass"}]}
        secs = T.sections(self.data, truth, None, scheme=sc)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs],
                         [(0, 100, "grass", "user"), (100, 200, "setts", "scheme"), (200, 400, "panels", "scheme"),
                          (500, 600, "ballast", "scheme")])   # (pavers have no style yet: panels; 400-500 has no section)
        self.assertEqual(T.sections(self.data, truth, None), [x for x in secs if x["source"] == "user"])   # (no scheme: as before)

    def test_its_short_open_piece_beside_the_lidars_ballast_is_its_border_lying_off(self):
        lidar = [{"s0": 100.0, "s1": 300.0, "median": 0.15, "sure": True}]
        sc = scheme(((0, 0, 600, 0), [[0, 100, "asphalt"], [100, 340, "open"], [340, 600, "setts"]]))
        secs = T.sections(self.data, {}, None, lidar, scheme=sc)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs],
                         [(0, 100, "embedded", "scheme"), (100, 300, "ballast", "lidar"), (300, 340, "setts", "scheme"),
                          (340, 600, "setts", "scheme")])   # (the 40 m take the setts beyond them)
        self.assertEqual(next(x for x in secs if x["s0"] == 300)["border"], "ballast")
        # (100 m of it past the lidar's run is open track the lidar could not see)
        sc = scheme(((0, 0, 600, 0), [[0, 100, "asphalt"], [100, 400, "open"], [400, 600, "setts"]]))
        secs = T.sections(self.data, {}, None, lidar, scheme=sc)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs][1:3],
                         [(100, 300, "ballast", "lidar"), (300, 400, "ballast", "scheme")])

    def test_a_short_piece_of_its_grass_is_not_laid_and_a_paved_answer_bars_its_open_track(self):
        runs = [(0.0, 300.0, "ballast"), (300.0, 312.0, "grass"), (312.0, 600.0, "embedded")]
        got = T.baseline(runs, [], barred=[{"s0": 100.0, "s1": 250.0}])
        self.assertEqual([(x["s0"], x["s1"], x["style"]) for x in got], [(0.0, 100.0, "ballast"), (250.0, 300.0, "ballast"),
                                                                        (312.0, 600.0, "embedded")])

    def test_a_platforms_hole_in_grass_takes_the_schemes_paved_class(self):
        data = {**self.data, "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}, {"name": "P", "s": 300.0, "p0": 270.0, "p1": 300.0}],
                "platforms": [{"p": [[270, 2], [300, 2], [300, 4], [270, 4]]}]}
        truth = {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": "grass"}]}
        bare = [(*spans_of([x])[0], x["source"]) for x in T.sections(data, truth, None)]
        self.assertEqual(bare, [(0, 267, "grass", "user"), (303, 600, "grass", "user")])
        sc = scheme(((0, 0, 600, 0), [[0, 280, "grass"], [280, 600, "asphalt"]]))
        got = [(*spans_of([x])[0], x["source"]) for x in T.sections(data, truth, None, scheme=sc)]
        self.assertEqual(got, [(0, 267, "grass", "user"), (280, 303, "embedded", "scheme"), (303, 600, "grass", "user")])

    def test_its_open_track_is_not_laid_on_a_bridge(self):
        sc = scheme(((0, 0, 600, 0), [[0, 600, "open"]]))
        secs = T.sections({**self.data, "bridges": [[200.0, 300.0]]}, {}, None, scheme=sc)
        self.assertEqual(spans_of(secs), [(0, 190, "ballast"), (310, 600, "ballast")])

    def test_short_runs_join_their_longer_neighbour(self):
        self.assertEqual(T.smooth([[0, 50, "a"], [50, 58, "b"], [58, 120, "a"], [120, 130, None], [130, 200, "c"]], 15),
                         [[0, 130, "a"], [130, 200, "c"]])

    def test_a_junction_is_one_surface_setts_where_the_scheme_says_setts_on_most_of_it(self):
        data = {**self.data, "switches": [{"s": 100.0, "frog": 12.0}], "roads": [{"p": [[400, -20], [400, 20]], "w": 8, "c": 1}]}
        sc = scheme(((0, 0, 600, 0), [[0, 90, "asphalt"], [90, 300, "setts"], [300, 600, "panels_bkv"]]))
        secs = T.sections(data, {}, None, scheme=sc)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs],
                         [(0, 90, "embedded", "scheme"), (90, 97, "setts", "scheme"), (97, 115, "setts", "junction"),
                          (115, 300, "setts", "scheme"), (300, 396, "panels", "scheme"), (396, 404, "embedded", "junction"),
                          (404, 600, "panels", "scheme")])
        # (a junction the scheme lays in asphalt beside its setts stays embedded: the setts do not spread)
        sc = scheme(((0, 0, 600, 0), [[0, 120, "asphalt"], [120, 600, "setts"]]))
        secs = T.sections(data, {}, None, scheme=sc)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs][:3],
                         [(0, 97, "embedded", "scheme"), (97, 115, "embedded", "junction"), (115, 120, "embedded", "scheme")])

    def test_each_of_two_tracks_side_by_side_reads_its_own_edge(self):
        import route
        sc = scheme(((0, 0, 600, 0), [[0, 600, "asphalt"]]), ((600, 3, 0, 3), [[0, 600, "grass"]]))
        self.assertEqual(sc.along(route.Route([[0.0, 0.2], [600.0, 0.2]])), [(0.0, 600.0, "embedded")])
        self.assertEqual(sc.along(route.Route([[0.0, 3.1], [600.0, 3.1]])), [(0.0, 600.0, "grass")])
        self.assertEqual(sc.along(route.Route([[0.0, 9.0], [600.0, 9.0]])), [(0.0, 600.0, None)])   # (no edge within reach)

    def test_another_drawn_track_takes_its_setts_and_the_lidars_ballast_still_wins_there(self):
        side = {"p": [[300.0, 20.0], [300.0, 220.0]], "zs": [100.0] * 101}
        data = {"path": [[0.0, 0.0], [600.0, 0.0]], "tracks": [side], "roads": [{"p": [[280, 60], [320, 60]], "w": 8, "c": 1}]}
        sc = scheme(((300, 20, 300, 220), [[0, 200, "setts"]]))
        soft = {}
        own = T.track_sections(data, None, sc, soft)
        self.assertEqual([(round(a), round(b), st) for a, b, st in own[0]], [(0, 36, "setts"), (36, 44, "setts"), (44, 200, "setts")])
        self.assertEqual(soft, {0: [[0.0, 36.0], [44.0, 200.0]]})   # (the crossing's piece is the rule's, in setts by the scheme)
        side.update(styles=own[0], schemed=soft[0])
        T.ballast_runs(data, lambda xs, ys: [100.0 - (0.18 if 100 <= y - 20 <= 180 else 0.0) for y in ys])
        got = [(round(a), round(b), st) for a, b, st in side["styles"]]
        self.assertEqual([g[2] for g in got], ["setts", "setts", "setts", "ballast", "setts"])
        self.assertTrue(abs(got[3][0] - 100) <= 12 and abs(got[3][1] - 180) <= 12, got)
        # (the crossing's own piece stands against the lidar)
        T.ballast_runs(data, lambda xs, ys: [100.0 - 0.18] * len(xs))
        self.assertEqual([(round(a), round(b), st) for a, b, st in side["styles"] if st != "ballast"], [(36, 44, "setts")])


class Exact(unittest.TestCase):
    """#1114: the maintainer's exact pieces (truth.json trackPieces), laid as marked."""

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_an_exact_piece_is_laid_as_marked_over_a_hole_and_every_other_section(self):
        F = geo.Frame()
        ll = lambda x, y: [float(v) for v in F.ll(x, y)]  # noqa: E731
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}],
                "roads": [{"p": [[200, -20], [200, 20]], "w": 8, "c": 1}]}
        truth = {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": "grass"}]}
        self.assertEqual(spans_of(T.sections(data, truth, None)), [(0, 188, "grass"), (188, 212, "embedded"), (212, 600, "grass")])
        truth["trackPieces"] = {"answers": [{"id": "piece-a", "style": "setts", "between": [ll(150, 0), ll(260, 0)]},
                                            {"id": "piece-b", "style": "ballast", "between": [ll(240, 0), ll(300, 0)]},
                                            {"id": "piece-c", "style": "unknown", "between": [ll(400, 0), ll(500, 0)]}]}
        secs = T.sections(data, truth, None)
        self.assertEqual([(*spans_of([x])[0], x["source"]) for x in secs],
                         [(0, 150, "grass", "user"), (150, 240, "setts", "piece"), (240, 300, "ballast", "piece"),
                          (300, 600, "grass", "user")])   # (the crossing's hole is the piece's; the later piece wins its overlap)
        self.assertEqual([x.get("card") for x in secs if x["source"] == "piece"], ["piece-a", "piece-b"])
        # (an answer that names its tracks is laid between each one's two points, not between the card's)
        truth["trackPieces"]["answers"] = [{"id": "piece-d", "style": "setts", "between": [ll(150, 0), ll(260, 0)],
                                            "ends": [[ll(400, 0), ll(420, 0)], [ll(400, 40), ll(420, 40)]]}]
        self.assertEqual([spans_of([x])[0] for x in T.sections(data, truth, None) if x["source"] == "piece"], [(400, 420, "setts")])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_section_of_the_pieces_style_is_drawn_up_to_it(self):
        # (#1545: 1 m of the default panels between a ballast piece and the lidar's ballast, line 9 at Olšanské náměstí)
        ll = lambda x: [float(v) for v in geo.Frame().ll(x, 0.0)]  # noqa: E731
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}]}
        lidar = [{"s0": 0.0, "s1": 100.0, "style": "ballast", "source": "lidar"}, {"s0": 121.0, "s1": 200.0, "style": "ballast", "source": "lidar"},
                 {"s0": 223.0, "s1": 300.0, "style": "ballast", "source": "lidar"}, {"s0": 321.0, "s1": 400.0, "style": "grass", "source": "list"}]
        piece = lambda i, a, b: {"id": i, "style": "ballast", "between": [ll(a), ll(b)]}  # noqa: E731
        got = T.exact(lidar, data, {"trackPieces": {"answers": [piece("a", 101.5, 120), piece("b", 210, 220), piece("c", 310, 320)]}})
        self.assertEqual([(round(x["s0"], 1), round(x["s1"], 1), x["source"]) for x in got],
                         [(0, 101.5, "lidar"), (101.5, 120, "piece"), (120, 200, "lidar"),    # (1.5 and 1 m: closed, the piece as marked)
                          (210, 220, "piece"), (223, 300, "lidar"),                          # (3 m: left open)
                          (310, 320, "piece"), (321, 400, "list")])                          # (1 m to another style: left open)
        # (and so is what a piece left of a third section: 1.5 m of setts before the ballast; 3 m of it stays)
        secs = [{"s0": 0.0, "s1": 101.5, "style": "setts", "source": "scheme"}, {"s0": 101.5, "s1": 200.0, "style": "ballast", "source": "lidar"},
                {"s0": 200.0, "s1": 303.0, "style": "setts", "source": "scheme"}, {"s0": 303.0, "s1": 400.0, "style": "ballast", "source": "lidar"}]
        end = T.exact(secs, data, {"trackPieces": {"answers": [piece("a", 80, 100), piece("b", 280, 300)]}})
        self.assertEqual([(round(x["s0"], 1), round(x["s1"], 1), x["style"], x["source"]) for x in end],
                         [(0, 80, "setts", "scheme"), (80, 100, "ballast", "piece"), (100, 200, "ballast", "lidar"), (200, 280, "setts", "scheme"),
                          (280, 300, "ballast", "piece"), (300, 303, "setts", "scheme"), (303, 400, "ballast", "lidar")])
        # (two remainders side by side between two pieces: one goes, no gap is left)
        secs = [{"s0": 0.0, "s1": 101.0, "style": "setts", "source": "scheme"}, {"s0": 101.0, "s1": 200.0, "style": "ballast", "source": "lidar"}]
        two = T.exact(secs, data, {"trackPieces": {"answers": [piece("a", 80, 100), {**piece("b", 102, 120), "style": "setts"}]}})
        self.assertEqual([(round(x["s0"], 1), round(x["s1"], 1), x["style"]) for x in two],
                         [(0, 80, "setts"), (80, 100, "ballast"), (100, 102, "ballast"), (102, 120, "setts"), (120, 200, "ballast")])
        self.assertEqual([[round(v, 2) for v in x] for x in T.lifted(got, {"ballast": 0.17})][:2], [[0, 200, 0.17], [210, 220, 0.17]])


class Photo(unittest.TestCase):
    """#1114: what the orthophoto's readings laid on the city's edges, along a line's route."""

    def test_a_line_takes_it_where_it_has_no_section(self):
        import json
        import tempfile
        from pathlib import Path
        doc = {"graph": "g1", "styles": [[[0.0, 50.0, "ballast", "photo"], [60.0, 100.0, "grass", "survey"]], [[20.0, 80.0, "ballast", "photo"]]]}
        data = {"route": {"graph": "g1", "path": [[0, 1, 0.0, 100.0, 0.0, 100.0], [1, -1, 100.0, 0.0, 100.0, 200.0]]}}
        secs = [{"s0": 30.0, "s1": 40.0, "style": "embedded", "source": "junction"}]
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(T.with_photo(secs, data, tmp), secs)     # (no city styles yet)
            (Path(tmp) / "data").mkdir()
            (Path(tmp) / "data" / "city.styles.json").write_text(json.dumps(doc), encoding="utf-8")
            got = T.with_photo(secs, data, tmp)
            self.assertEqual([(*spans_of([x])[0], x["source"]) for x in got],
                             [(0, 30, "ballast", "photo"), (30, 40, "embedded", "junction"), (40, 50, "ballast", "photo"), (120, 180, "ballast", "photo")])
            self.assertEqual(T.with_photo(secs, {"route": {**data["route"], "graph": "g0"}}, tmp), secs)
            self.assertEqual(T.with_photo(secs, {}, tmp), secs)


def styled(style, **extra):
    """A 600 m straight route, one mark of `style` over all of it, and what crosses it."""
    data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}], **extra}
    return T.sections(data, {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": style}]}, None)


def spans_of(secs):
    return [(round(x["s0"]), round(x["s1"]), x["style"]) for x in secs]


class Holes(unittest.TestCase):
    PLATFORM = {"platforms": [{"p": [[200, 1.5], [240, 1.5], [240, 4], [200, 4]]}]}
    STREETS = {"roads": [{"p": [[300, -20], [300, 20]], "w": 2, "f": 1}, {"p": [[400, -20], [400, 20]], "w": 8, "c": 1},
                         {"p": [[0, 30], [600, 30]], "w": 8, "c": 1},                                  # (along, away)
                         {"p": [[500, -20], [500, 20]], "w": 8, "c": 1, "b": 1}]}                      # (a bridge over)

    def test_grass_stops_at_a_platform_and_ballast_runs_past_it(self):
        self.assertEqual(spans_of(styled("grass", **self.PLATFORM)), [(0, 197, "grass"), (243, 600, "grass")])
        self.assertEqual(spans_of(styled("ballast", **self.PLATFORM)), [(0, 600, "ballast")])

    def test_both_stop_at_crossings_and_a_street_across_is_embedded(self):
        want = [(0, 296, "{0}"), (304, 388, "{0}"), (388, 412, "embedded"), (412, 600, "{0}")]   # (half the width + HOLE)
        for style in ("grass", "ballast"):
            self.assertEqual(spans_of(styled(style, **self.STREETS)), [(a, b, s.format(style)) for a, b, s in want])

    def test_a_street_under_our_bridge_neither_cuts_nor_embeds(self):
        under = {"roads": [{"p": [[400, -20], [400, 20]], "w": 8, "c": 1}], "bridges": [[350.0, 450.0]]}
        self.assertEqual(spans_of(styled("ballast", **under)), [(0, 600, "ballast")])
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}], **under}
        self.assertEqual(spans_of(T.sections(data, {}, None)), [])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_the_users_surface_answers_lay_setts_and_a_setts_junction_from_fork_to_fork(self):
        # (#574, maintainer: a setts junction is setts from one switch's fork to the other switches' forks)
        ll = lambda x: list(map(float, T.Frame().ll(x, 0.0)))   # noqa: E731
        ans = lambda i, what, a, b, v: {"id": i, "what": what, "line": "x", "between": [ll(a), ll(b)], "answer": v}  # noqa: E731
        truth = {"trackSurfaceReview": {"answers": [ans("st", "stretch", 100, 200, "setts"),
                                                    ans("jn", "junction", 395, 405, "setts")]}}
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}],
                "switches": [{"s": 150, "frog": 12}, {"s": 380, "frog": 12}, {"s": 410, "frog": 12}]}
        got = spans_of(T.sections(data, truth, None))
        # (the stretch keeps its switch; the answered junction's two switches joined, setts from fork to fork)
        self.assertEqual(got, [(100, 200, "setts"), (377, 425, "setts")])
        self.assertEqual(spans_of(T.sections(data, {}, None)), [(147, 165, "embedded"), (377, 425, "embedded")])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_an_answer_matches_once_the_styles_without_it_give_its_style(self):
        # (#670: an answer matches where a source lays its style without it: DP Praha's grassed-track list does;
        # the junction rule and the maintainer's own marks lay it too, but they hold)
        ll = lambda x: list(map(float, T.Frame().ll(x, 0.0)))   # noqa: E731
        ans = lambda i, what, a, b, v: {"id": i, "what": what, "line": "x", "between": [ll(a), ll(b)], "answer": v}  # noqa: E731
        truth = {"trackSurfaceReview": {"answers": [ans("st", "stretch", 100, 200, "setts"), ans("jn", "junction", 395, 405, "setts"),
                                                    ans("em", "junction", 395, 405, "embedded"), ans("ch", "change", 50, 50, "changes")]},
                 "grassReview": {"answers": [{"id": "g1", "lines": ["x"], "between": [ll(450), ll(550)], "answer": "grass"},
                                             {"id": "g2", "lines": ["x"], "between": [ll(20), ll(90)], "answer": "grass"},
                                             {"id": "n", "lines": ["x"], "between": [ll(20), ll(90)], "answer": "not grass"}]}}
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}],
                "switches": [{"s": 380, "frog": 12}, {"s": 410, "frog": 12}]}
        got = T.answer_states(data, truth, None)
        # (the junction rule lays the embedded junction: no source, so it holds, by the rule)
        self.assertEqual({e["id"]: (e["state"], e["by"]) for e in got["trackSurfaceReview"]},
                         {"st": ("holds", None), "jn": ("holds", None), "em": ("holds", "junction")})
        self.assertEqual({e["id"]: (e["state"], e["share"]) for e in got["grassReview"]}, {"g1": ("holds", 0.0), "g2": ("holds", 0.0)})
        truth["trackStyles"] = [{"line": "x", "from": "A", "to": "B", "style": "grass"}]
        self.assertEqual({e["id"]: (e["state"], e["by"]) for e in T.answer_states(data, truth, None)["grassReview"]},
                         {"g1": ("holds", "user"), "g2": ("holds", "user")})  # (the maintainer's own mark)
        del truth["trackStyles"]
        truth["grassTrack"] = {"stretches": [{"from": "A", "to": "B", "year": 2000}]}  # (DP Praha's list: a source)
        self.assertEqual({e["id"]: (e["state"], e["by"]) for e in T.answer_states(data, truth, None)["grassReview"]},
                         {"g1": ("matches", "list"), "g2": ("matches", "list")})

    def test_switches_do_not_cut_and_short_pieces_go(self):
        tw = {"switches": [{"s": 100, "frog": 12}], "trackwork": {"trailing": [{"s": 200, "frog": 12}], "crossings": [250.0]}}
        self.assertEqual(spans_of(styled("ballast", **tw)), [(0, 600, "ballast")])   # (open ballast through the switches)
        secs = styled("grass", crossings=[130.0, 145.0])
        self.assertEqual(spans_of(secs), [(0, 125, "grass"), (150, 600, "grass")])   # (the 10 m between them: too short)
        self.assertEqual(spans_of(styled("panels", **self.STREETS)), [(0, 600, "panels")])

    def test_a_platform_passed_twice_has_a_hole_on_each_pass(self):
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0], [600.0, -3.0], [0.0, -3.0]],
                "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 1203.0}], **self.PLATFORM}
        hs = [(round(h["s0"]), round(h["s1"])) for h in T.holes(data) if h["kind"] == "platform"]
        self.assertEqual(hs, [(197, 243), (960, 1006)])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_mark_for_one_track_keeps_its_grass_beside_a_platform(self):
        # (#584, Drinopol: our track paved along our platform, the other direction's track in grass)
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}],
                **self.PLATFORM}
        truth = {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": "grass"},
                                 {"line": "x", "between": [[0.0, 0.0], [0.0, 0.0]], "style": "grass", "track": "back"}]}
        frame = T.Frame()
        truth["trackStyles"][1]["between"] = [list(frame.ll(190.0, 0.0)), list(frame.ll(250.0, 0.0))]
        ours, back = (spans_of(T.sections(data, truth, None, track=t)) for t in ("ours", "back"))
        self.assertEqual(ours, [(0, 197, "grass"), (243, 600, "grass")])
        self.assertEqual(back, [(0, 190, "grass"), (190, 250, "grass"), (250, 600, "grass")])

    def test_a_mark_for_one_track_and_where_they_differ(self):
        data = {"line": "x", "path": [[0.0, 0.0], [600.0, 0.0]], "pathBack": [[600.0, 3.0], [0.0, 3.0]],
                "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}]}
        truth = {"trackStyles": [{"line": "x", "from": "A", "to": "B", "style": "grass", "track": "back"}]}
        data["styles"] = T.sections(data, truth, None)
        data["stylesBack"] = T.sections(data, truth, None, track="back")
        self.assertEqual((data["styles"], spans_of(data["stylesBack"])), ([], [(0, 600, "grass")]))
        self.assertEqual(T.differ(data), 601.0)
        self.assertEqual(T.differ(data, True), [(0, 600, "panels", "grass")])


class Lift(unittest.TestCase):
    TRUTH = {"trackHeights": {"railAboveDeck": [
        {"id": "a", "metres": 0.0, "styles": ["embedded", "setts", "panels"], "scope": "all"},
        {"id": "g", "metres": 0.04, "styles": ["grass"], "scope": "all"},
        {"id": "b", "metres": 0.17, "styles": ["ballast"], "scope": "all"}]}}

    def test_the_offset_blends_in_inside_the_section(self):
        off = T.offsets(self.TRUTH)
        secs = [{"s0": 100, "s1": 200, "style": "ballast"}, {"s0": 300, "s1": 310, "style": "grass"}]
        at = lambda s: round(T.lift(secs, off, s), 4)  # noqa: E731
        self.assertEqual([at(s) for s in (99, 100, 107.5, 115, 150, 185, 200, 201)], [0, 0, 0.085, 0.17, 0.17, 0.17, 0, 0])
        self.assertEqual([at(s) for s in (300, 305, 310)], [0, 0.04, 0])   # (a short one: over half its length)

    def test_two_touching_sections_of_one_offset_are_one_bed(self):
        # (#1112: the lidar's ballast with the scheme's beside it; grass beside them is another offset and blends)
        off = {"ballast": 0.17, "grass": 0.04}
        secs = [{"s0": 100.0, "s1": 200.0, "style": "ballast", "source": "lidar"},
                {"s0": 200.0, "s1": 300.0, "style": "ballast", "source": "scheme"},
                {"s0": 300.0, "s1": 400.0, "style": "grass", "source": "list"}]
        self.assertEqual(T.lifted(secs, off), [[100.0, 300.0, 0.17], [300.0, 400.0, 0.04]])
        self.assertAlmostEqual(T.lift(secs, off, 200.0), 0.17)
        self.assertAlmostEqual(T.lift(secs, off, 100.0), 0.0)
        self.assertAlmostEqual(T.lift(secs, off, 300.0), 0.0)

    def test_a_changed_fact_moves_the_lift_and_a_conflict_stops_the_build(self):
        truth = json.loads(json.dumps(self.TRUTH))
        truth["trackHeights"]["railAboveDeck"][1]["metres"] = 0.09
        data = {"path": [[0.0, 0.0], [100.0, 0.0]]}
        series = T.lift_series(data, [{"s0": 0, "s1": 100, "style": "grass"}], T.offsets(truth))
        self.assertEqual((series["step"], series["unit"], series["v"][25]), (2, 0.001, 90))
        truth["trackHeights"]["railAboveDeck"].append({"id": "x", "metres": 0.05, "styles": ["grass"], "scope": "all"})
        with self.assertRaises(SystemExit):
            T.offsets(truth)


if __name__ == "__main__":
    unittest.main()
