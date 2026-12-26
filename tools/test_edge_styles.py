# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track styles on every edge (tools/edge_styles.py, #715): python -P -E tools/test_edge_styles.py"""
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import edge_styles as E  # noqa: E402
from test_track_paths import graph  # noqa: E402
import track_paths  # noqa: E402

# a track west to east in three edges (0: 0-200, 1: 200-300, 2 drawn the other way: 600-300) with a branch leaving at
# x 200 to the north-east (3), and a second track crossing it at x 450 (4)
EDGES = [[(0, 0), (200, 0)], [(200, 0), (300, 0)], [(600, 0), (300, 0)], [(200, 0), (260, 60)], [(450, -50), (450, 50)]]
PASSES = [(0, 1, 1, 0), (1, 1, 2, 1), (0, 1, 3, 0)]


def city(roads=(), nodes=(), platforms=(), points=(), bridges=None, truth=None):
    T = track_paths.Tracks(graph(EDGES, PASSES), [1, 1, -1, 1, 1])
    plats = [shapely.Polygon(p["p"]) for p in platforms]
    return types.SimpleNamespace(
        T=T, build="g1", roads=list(roads), road_tree=shapely.STRtree([shapely.LineString(r["p"]) for r in roads]),
        nodes=list(nodes), node_tree=shapely.STRtree(shapely.points([n["at"] for n in nodes])) if nodes else None,
        platforms=list(platforms), points=list(points), plat_tree=shapely.STRtree(plats),
        bridges=bridges or [[] for _ in EDGES], tunnels=[[] for _ in EDGES], truth=truth or {"trackStyles": []}, survey=None, scheme=None)


class AsLine(unittest.TestCase):
    def test_styles_recheck_negative_and_boundary_probes_and_the_path_description(self):
        import city_cache
        c = city()
        c.survey = E.TS.Survey({"areas": []})

        def sections(data, truth, survey, *args, **kwargs):
            style = "grass" if survey.class_at(5, 0) == "green" else "ballast"
            if survey.carriageway(15, 0):
                style = "panels"
            return [{"s0": 0, "s1": 100, "style": style, "source": "test"}]

        with tempfile.TemporaryDirectory() as folder, patch("open_track.found", return_value=()) as find, \
                patch.object(E.TS, "sections", side_effect=sections):
            lay = E.CachedStyles(city_cache.Store(folder, (), []))
            first, hit = lay(c, [0])
            self.assertFalse(hit)
            self.assertEqual(lay(c, [0]), (first, True))
            green = {"c": "green", "l": 0, "r": [[5, 0], [8, 0], [8, 2]]}
            c.survey = E.TS.Survey({"areas": [green]})
            changed, hit = lay(c, [0])
            self.assertFalse(hit)
            self.assertNotEqual(first, changed)
            road = dict(green, c="road", r=[[10, -5], [20, -5], [15, 5]])
            c.survey = E.TS.Survey({"areas": [green, road]})
            self.assertFalse(lay(c, [0])[1])
            c.bridges[0] = [[0, 20]]
            self.assertFalse(lay(c, [0])[1])
            self.assertEqual(find.call_count, 4)

    def test_shared_directed_path_is_laid_once_even_for_reversed_edges(self):
        import time
        from unittest import mock
        c = city()
        todo = [2, 0, 1, 4]
        want = [E.edge_sections(c, e, opens=False) if e in todo else None for e in range(5)]
        got = [None] * 5
        with mock.patch.object(E.TS, "sections", wraps=E.TS.sections) as lay:
            E.fill_paths(c, todo, got, lambda town, group: E.path_sections(town, group, False), 1, time.time())
            self.assertEqual(lay.call_count, 2)
        self.assertEqual(got, want)

    def test_an_edges_path_as_a_lines_route(self):
        pts, pieces, own, dr = E.chain(city().T, 1)
        self.assertEqual((pts[0], pts[-1], own, dr), ([0.0, 0.0], [600.0, 0.0], (200.0, 300.0), 1))
        self.assertEqual(pieces, [[0, 1, 0.0, 200.0, 0.0, 200.0], [1, 1, 0.0, 100.0, 200.0, 300.0], [2, -1, 300.0, 0.0, 300.0, 600.0]])
        # an edge drawn against the way trams run: its own stretch, and its direction in the path
        self.assertEqual(E.chain(city().T, 2)[2:], ((300.0, 600.0), -1))

    def test_what_lies_round_the_path(self):
        c = city(roads=[{"p": [[250, -30], [250, 30]], "w": 8, "f": 0, "c": 1}, {"p": [[250, 300], [260, 330]], "w": 8, "f": 0, "c": 1}],
                 nodes=[{"at": [100.0, 3.0], "id": 1}, {"at": [110.0, 2.0], "id": 2}, {"at": [400.0, 6.0], "id": 3, "level": 1}],
                 platforms=[{"p": [[320, -3], [380, -3], [380, -5], [320, -5]], "edge": 2}], points=[{"on": [385.0, 0.0], "src": "dtm"}],
                 bridges=[[], [[20.0, 60.0]], [], [], []])
        c.platforms[0]["points"] = [0]
        data, own, dr = E.as_line(c, 1)
        self.assertEqual(len(data["roads"]), 1)                     # (the road 300 m off is not this path's)
        self.assertEqual(data["crossings"], [100.0])                # (the second 10 m on is the same place; the level
        #                                                             crossing 6 m off the track is not on it)
        self.assertEqual([round(v) for v in (data["stops"][0]["p0"], data["stops"][0]["p1"])], [320, 385])   # (to its stop point)
        self.assertEqual([w["s"] for w in data["switches"]], [200.0])   # the facing switch where the branch leaves
        self.assertEqual(sorted(len(t["p"]) for t in data["tracks"]), [2, 2])   # the branch and the crossing track
        self.assertEqual(data["bridges"], [[220.0, 260.0]])         # (the edge's bridge at its route positions)
        self.assertEqual((data["route"]["graph"], own, dr), ("g1", (200.0, 300.0), 1))

    def test_an_edges_sections_are_the_rules_on_its_own_stretch(self):
        c = city(roads=[{"p": [[250, -30], [250, 30]], "w": 8, "f": 0, "c": 1}])
        secs = E.edge_sections(c, 1, opens=False)
        # a car road across the track at x 250, 8 m wide: embedded over it, in the edge's own metres (50 from its start);
        # of the facing switch at its first node the 3 m of its pad that reach onto this edge; the diamond at x 450
        # lies on the next edge
        self.assertEqual([(round(a), round(b), style, src) for a, b, style, src in secs],
                         [(0, 3, "embedded", "junction"), (46, 54, "embedded", "junction")])
        back = E.edge_sections(c, 2, opens=False)     # (drawn the other way: its 150 m from its first node is x 450)
        self.assertTrue(any(a < 150 < b and style == "embedded" for a, b, style, _ in back))

    def test_the_photos_readings_are_laid_beside_what_lies_there(self):
        import style_reading as R
        styles = [[[40.0, 60.0, "grass", "survey"]], [], [], [], []]
        with patch.object(R, "settled", return_value=["a piece"]), patch.object(R, "on_edges", return_value={0: [[0.0, 40.0, "setts", "photo"]]}):
            self.assertEqual(E.lay_photo(city(), styles), ["a piece"])
        self.assertEqual(styles[0], [[0.0, 40.0, "setts", "photo"], [40.0, 60.0, "grass", "survey"]])

    def test_a_lines_sections_against_the_edges(self):
        styles = [[[40.0, 60.0, "grass", "survey"]], [], [], [], []]
        line = {"route": {"path": [[0, 1, 0.0, 200.0, 0.0, 200.0]]}}
        same, differ, runs = E.check(styles, line, [{"s0": 40.0, "s1": 60.0, "style": "grass"}])
        self.assertEqual((same, differ, runs), (201, {}, []))
        same, differ, runs = E.check(styles, line, [{"s0": 40.0, "s1": 70.0, "style": "grass"}])
        self.assertEqual((same, differ, runs), (191, {("grass", None): 10}, [[61.0, 70.0, "grass", None]]))


if __name__ == "__main__":
    unittest.main()
