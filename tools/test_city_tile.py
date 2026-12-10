# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_tile.py: a tile's slice of the city in a line's shape (#715 step 4, stage C), on a city of three edges.

    python -P -E tools/test_city_tile.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_tile as C  # noqa: E402
import geo  # noqa: E402


def graph(*edges):
    """A city graph of (node a, node b, [points])."""
    xy = []
    for _, _, ps in edges:
        flat = [int(round(ps[0][0] * 1000)), int(round(ps[0][1] * 1000))]
        for p, q in zip(ps, ps[1:]):
            flat += [int(round((q[0] - p[0]) * 1000)), int(round((q[1] - p[1]) * 1000))]
        xy.append(flat)
    length = [int(1000 * sum(((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5 for p, q in zip(ps, ps[1:]))) for _, _, ps in edges]
    return {"build": "test", "edges": {"a": [e[0] for e in edges], "b": [e[1] for e in edges], "xy": xy, "length": length}}


E, N = 3, 5
X0, Y0, X1, Y1 = geo.tile_box(E, N)


def city():
    """Edge 0 runs 20 m east inside the tile (E, N); edge 1 two tiles to the east; edge 2 in the tile next door."""
    c = C.City(root=os.path.join(os.path.dirname(__file__), "no such checkout"))
    ps = [[(X0 + 100, Y0 + 100), (X0 + 110, Y0 + 100), (X0 + 120, Y0 + 100)],
          [(X0 + 1100, Y0 + 100), (X0 + 1120, Y0 + 100)],
          [(X0 + 600, Y0 + 100), (X0 + 620, Y0 + 100)]]
    c._kept["city.graph.json"] = graph((0, 1, ps[0]), (2, 3, ps[1]), (4, 5, ps[2]))
    n = [11, 11, 11]   # (a height every 2 m of 20 m)
    c._kept["city.heights.json"] = {"graph": "test", "step": 2.0, "z": [[200000, 200010, None, None, None, 200050, 200060, 200070, 200080, 200090, 200100],
                                                                        [300000] * n[1], [400000] * n[2]]}
    c._kept["city.styles.json"] = {"graph": "test", "styles": [[[0.0, 20.0, "grass", "survey"]], [], [[0.0, 20.0, "asphalt", "mark"]]],
                                   "lift": {"step": 2.0, "unit": 0.001, "v": [[50] * n[0], [0] * n[1], [0] * n[2]]}}
    c._kept["city.dtm.json"] = {"graph": "test", "areas": [{"r": [[X0 + 90, Y0 + 90, 1.0], [X0 + 130, Y0 + 90, 1.0], [X0 + 130, Y0 + 110, 1.0]], "c": "road"},
                                                          {"r": [[X0 + 1500, Y0, 1.0], [X0 + 1510, Y0, 1.0], [X0 + 1510, Y0 + 10, 1.0]], "c": "road"}]}
    return c


class Slice(unittest.TestCase):
    def test_a_tiles_box_is_the_tile_and_its_ring(self):
        self.assertEqual(C.box_of(E, N, 0), (X0, Y0, X1, Y1))
        self.assertEqual(C.box_of(E, N, 1), (X0 - geo.TILE, Y0 - geo.TILE, X1 + geo.TILE, Y1 + geo.TILE))
        self.assertEqual(C.cell(geo.tile_name(E, N)), (E, N))
        self.assertEqual(C.cell("e-1487_n-2089"), (-1487, -2089))

    def test_the_edges_and_the_areas_that_reach_into_the_box(self):
        c = city()
        sl = C.slice_of(c, E, N, ring=1)
        self.assertEqual([t["edge"] for t in sl["tracks"]], [0, 2])          # (edge 1 lies beyond the ring)
        self.assertEqual([i for i, _ in sl["areas"]], [0])
        self.assertEqual([t["edge"] for t in C.slice_of(c, E, N, ring=0)["tracks"]], [0])
        self.assertEqual((sl["tile"], sl["graph"]), (geo.tile_name(E, N), "test"))

    def test_a_tiles_survey_holds_the_lowered_kerbs_round_its_box(self):
        # (a tile's ground read the areas alone, and every kerb at a crossing stood at its plain height: #1145)
        import ground_mesh as gm
        c = city()
        rule = {"kerb": 0.02, "width": 4.0, "ramp": 0.125}
        st = [{"x": X0 + 120, "y": Y0 + 95, "h": 0.02, "c": "sidewalk"},           # (in the tile)
              {"x": X0 - geo.TILE - 3, "y": Y0 + 95, "h": 0.0, "c": "sidewalk"},  # (3 m past the ring's box: within reach)
              {"x": X0 + 2 * geo.TILE + 50, "y": Y0 + 95, "h": 0.02, "c": "sidewalk"},  # (beyond)
              {"x": X0 + 121, "y": Y0 + 95, "h": None, "c": "sidewalk"}]          # (a kerb=raised node: none)
        c._kept["city.dtm.json"]["provenance"] = {"lists": {"areas": {"checks": {"kerbs": {"lowered": {"rule": rule, "stretches": st}}}}}}
        sl = C.slice_of(c, E, N, ring=1)
        D = C.survey_of(c, sl)
        self.assertEqual(D["areas"], [a for _, a in sl["areas"]])
        low, width, ramp = gm.lowered_kerbs(D)
        self.assertEqual(low.tolist(), [[X0 + 120, Y0 + 95, 0.02], [X0 - geo.TILE - 3, Y0 + 95, 0.0]])
        self.assertEqual((width, ramp), (4.0, 0.125))
        del c._kept["city.dtm.json"]["provenance"]   # (a survey with no kerb report: none, as before)
        self.assertEqual(len(gm.lowered_kerbs(C.survey_of(c, sl))[0]), 0)

    def test_a_slices_ground_is_the_citys_tiles_in_its_box(self):
        import city_tiles
        c = city()
        every = {tuple(t) for t in city_tiles.tiles(c.lines)}
        for margin in (0, 200):   # (the same tiles whichever tracks the box holds: the tile's own box has edge 0 alone)
            g = {tuple(t) for t in C.slice_of(c, E, N, margin=margin)["ground"]}
            self.assertIn((E, N), g)
            self.assertLessEqual(g, every)
        far = C.slice_of(c, E + 3, N + 3, margin=0)   # (1.4 km from every track: a tile's side past the city's)
        self.assertEqual((far["tracks"], far["ground"]), ([], []))
        self.assertEqual(C.as_line(C.slice_of(c, E, N, margin=0))["ground"], C.slice_of(c, E, N, margin=0)["ground"])

    def test_an_edge_as_a_drawn_track(self):
        t = C.track(city(), 0)
        self.assertEqual(t["p"], [[X0 + 100, Y0 + 100], [X0 + 110, Y0 + 100], [X0 + 120, Y0 + 100]])
        self.assertEqual(t["zs"][:3], [200.0, 200.01, None])                  # (metres; a gap stays one without a surface)
        self.assertEqual((t["lift"]["step"], t["lift"]["unit"], t["lift"]["v"][0]), (2.0, 0.001, 50))
        self.assertEqual(t["styles"], [[0.0, 20.0, "grass"]])                 # (a line's track has no source on a run)
        self.assertNotIn("spans", t)                                          # (no decks' file in this city)

    def test_a_gap_takes_the_ground_and_the_edges_own_lift_between_its_sides(self):
        # (the ground level at 199.9 m; the rails lie 5 cm over the bed; the heights at the gap's sides stand 5 and 10 cm
        # over ground and lift: the three filled in rise between them)
        t = C.track(city(), 0, surface=lambda xy: 199.9)
        self.assertEqual(t["filled"], 6.0)
        self.assertEqual(t["zs"][1:6], [200.01, 200.02, 200.03, 200.04, 200.05])
        self.assertAlmostEqual(C.z_at(t, 5.0), 200.025, places=6)

    def test_a_lines_track_against_the_citys(self):
        c = city()
        sl = C.slice_of(c, E, N, surface=lambda xy: 199.9)
        line = {"tracks": [{"p": [[X0 + 100, Y0 + 100.1], [X0 + 120, Y0 + 100.1]], "zs": [200.0 + .01 * k for k in range(11)], "bed": {"l": 120, "r": 120}},
                           {"p": [[X0 + 100, Y0 + 300], [X0 + 110, Y0 + 300]]}]}     # (the second has no edge of the city under it)
        r = C.against(sl, line, E, N)
        self.assertAlmostEqual(r["line_m"], 30.0)
        self.assertAlmostEqual(r["city_m"], 20.0)
        self.assertEqual((r["shared_m"], r["bed_m"]), (22.0, 20.0))
        self.assertLess(max(abs(v) for v in r["dz"]), 1e-6)

    def test_a_platform_along_its_own_track(self):
        # (a platform 40 m long right of two edges trams run east on, past their joint at 20 m: its path the two edges
        # continued, its ends and side along it, its rail the edges' heights. A car lane between it and the track on the
        # doors' side makes it a Vienna-type stop, its kerb 4.2 m out)
        c = C.City(root=os.path.join(os.path.dirname(__file__), "no such checkout"))
        g = graph((0, 1, [(X0 + 100, Y0 + 100), (X0 + 120, Y0 + 100)]), (1, 2, [(X0 + 120, Y0 + 100), (X0 + 160, Y0 + 100)]))
        g["passes"] = [0, 1, 1, 0]
        c._kept["city.graph.json"] = g
        c._kept["city.heights.json"] = {"graph": "test", "step": 2.0, "z": [[200000 + 10 * k for k in range(11)], [200100 + 10 * k for k in range(21)]]}
        c._kept["city.styles.json"] = {"graph": "test", "styles": [[], []], "lift": {"step": 2.0, "unit": 0.001, "v": [[], []]}}
        c._kept["city.speeds.json"] = {"graph": "test", "dir": [1, 1]}
        p = [[X0 + 110, Y0 + 97.5], [X0 + 150, Y0 + 97.5], [X0 + 150, Y0 + 95], [X0 + 110, Y0 + 95]]
        c._kept["city.platforms.json"] = {"graph": "test", "platforms": [{"p": p, "name": "Test", "edge": 0, "side": -1},
                                                                         {"p": [[X0 + 3000, Y0], [X0 + 3010, Y0]], "name": "Far", "edge": 1, "side": -1}]}
        box = C.box_of(E, N)
        (pf,) = C.platforms(c, box)                                           # (the far one has no point in the box)
        self.assertEqual((pf["name"], pf["side"], pf["vienna"]), ("Test", -1, None))   # (no survey: an ordinary stop)
        self.assertAlmostEqual(pf["s0"], 10.0, places=6)
        self.assertAlmostEqual(pf["s1"], 50.0, places=6)
        self.assertAlmostEqual(pf["far"], 5.0, places=6)
        self.assertEqual(pf["rail"]["p"], [[X0 + 100, Y0 + 100], [X0 + 120, Y0 + 100], [X0 + 160, Y0 + 100]])
        self.assertEqual(len(pf["rail"]["zs"]), 31)
        self.assertLess(max(abs(z - (200.0 + 0.01 * k)) for k, z in enumerate(pf["rail"]["zs"])), 1e-6)
        c._kept["city.dtm.json"] = {"graph": "test", "areas": [
            {"r": [[X0 + 100, Y0 + 96.0, 1], [X0 + 160, Y0 + 96.0, 1], [X0 + 160, Y0 + 99.0, 1], [X0 + 100, Y0 + 99.0, 1]], "c": "road", "l": 0},
            {"r": [[X0 + 100, Y0 + 90.0, 1], [X0 + 160, Y0 + 90.0, 1], [X0 + 160, Y0 + 96.0, 1], [X0 + 100, Y0 + 96.0, 1]], "c": "sidewalk", "l": 0}]}
        (pf,) = C.platforms(c, box)
        self.assertAlmostEqual(pf["vienna"], 4.2, places=6)
        c._kept["city.speeds.json"] = {"graph": "test", "dir": [-1, -1]}      # (trams run west: the platform is on the left)
        c._kept.pop("track paths")
        (pf,) = C.platforms(c, box)
        self.assertEqual((pf["side"], pf["vienna"]), (1, None))
        self.assertEqual(pf["rail"]["p"][0], [X0 + 160, Y0 + 100])

    def test_a_file_of_another_graph_is_refused(self):
        c = city()
        del c._kept["city.styles.json"]
        with self.assertRaises((SystemExit, OSError)):
            c.file("city.styles.json")


class OsmLayers(unittest.TestCase):
    def test_the_layers_read_once_are_kept_for_the_next_process(self):
        import tempfile
        from unittest import mock
        road = {"p": [[0.0, 0.0], [10.0, 5.0]], "way": 1}
        house = {"p": [[2.0, 2.0], [4.0, 2.0], [4.0, 6.0]], "way": 2}
        calls = []

        def roads(root):
            calls.append("roads")
            return "test", [road], []
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sub", "layers.pickle")
            with mock.patch.object(C, "osm_cache", lambda city: path), mock.patch("city_osm.city_roads", roads),                     mock.patch("city_osm.city_buildings", lambda root: [house]), mock.patch("city_osm.city_green", lambda root: []):
                first = C.osm_layers(C.City(d))
                again = C.osm_layers(C.City(d))            # (another process's: from the file)
                C.osm_layers(C.City(d), cache=False)       # (no file read or written)
            self.assertEqual(calls, ["roads", "roads"])
            self.assertEqual(os.listdir(os.path.dirname(path)), ["layers.pickle"])
        self.assertEqual(again["roads"][0], [road])
        self.assertEqual(again["buildings"][1].tolist(), [[2.0, 2.0, 4.0, 6.0]])
        self.assertEqual(first["green"][1].shape, (0, 4))
        self.assertEqual(C.osm_in(type("K", (), {"_kept": {"osm": again}})(), (3.0, 3.0, 5.0, 5.0)),
                         {"roads": [road], "buildings": [house], "green": []})


if __name__ == "__main__":
    unittest.main()
