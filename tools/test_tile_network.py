# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_network.py: the footways cut to the tiles with their stations, the crossings' groups, the platforms'
accesses, the doors and the layer's file (#1189).

    python -P -E tools/test_tile_network.py
"""
import os
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_network as tn  # noqa: E402

T, E0, N0 = 500.0, 0.0, 0.0     # (tiles of 500 m from the frame's origin)


def flat(pts):
    """An edge's points as the graph file keeps them: mm, each after the first the difference."""
    q = np.round(np.asarray(pts, float) * 1000).astype(np.int64)
    return np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist()


def footways(edges, nodes=None, walk=None, side=None, level=None, on=None, way=None):
    """A footway graph of edges [(a, b, points)]."""
    n = nodes or 1 + max(max(a, b) for a, b, _ in edges)
    L = [round(float(tn.arc(np.asarray(p, float))[-1]) * 1000) for _, _, p in edges]
    return {"build": "f", "graph": "g", "nodes": {"id": list(range(n)), "xy": [0] * 2 * n, "n": [1] * n},
            "edges": {"a": [a for a, _, _ in edges], "b": [b for _, b, _ in edges], "xy": [flat(p) for _, _, p in edges],
                      "length": L, "walk": walk or [1] * len(edges), "level": level or [0] * len(edges),
                      "side": side or [None] * len(edges), "cls": [0] * len(edges), "on": on or [0] * len(edges),
                      "way": way or list(range(100, 100 + len(edges)))}}


def plain(x, y):
    return 200.0 + 0.01 * np.asarray(x, float)    # (a 1 % climb to the east)


class Reuse(unittest.TestCase):
    def test_compressed_sizes_follow_bytes_and_encoder_version(self):
        import brotli
        blobs = {"a": b"original", "b": b"other"}
        expected = [len(brotli.compress(v, quality=11)) for v in blobs.values()]
        with (tempfile.TemporaryDirectory() as d,
              patch.dict(os.environ, TRAMDATA_CACHE=d, TRAM_CITY_CACHE="1"),
              patch.object(tile_file, "blob", side_effect=lambda n, *_: blobs.get(n)),
              patch.object(brotli, "compress", wraps=brotli.compress) as compress):
            self.assertEqual(tn.brotli_sizes(["a", "missing", "b"]), expected)
            self.assertEqual(tn.brotli_sizes(["b", "a"]), expected[::-1])
            self.assertEqual(compress.call_count, 2)
            blobs["a"] = b"changed"
            tn.brotli_sizes(["a", "b"])
            self.assertEqual(compress.call_count, 3)
            with patch.object(brotli, "__version__", "future"):
                tn.brotli_sizes(["a", "b"])
            self.assertEqual(compress.call_count, 5)

    def test_doors_depend_on_extract_and_walked_graph(self):
        import geo
        import osm_local

        with tempfile.TemporaryDirectory() as d:
            extract = Path(d) / "praha"
            extract.write_bytes(b"first")
            (Path(d) / geo.GRID).write_bytes(b"grid")
            with (patch.dict(os.environ, TRAMDATA_CACHE=d, TRAM_CITY_CACHE="1"),
                  patch.object(osm_local, "PRAHA", str(extract)), patch.object(geo, "GRID_DIR", d),
                  patch.object(tn, "osm_doors", return_value=([[]], [])) as read,
                  patch.object(tn, "doors", return_value=({(1, 2): [[3]]}, Counter(doors=1)))):
                def build(graph):
                    return tn.city_doors(graph, [], [], T, E0, N0, lambda msg: None)

                self.assertEqual(build(["walk"]), build(["walk"]))
                self.assertEqual(read.call_count, 1)
                build(["new"])
                extract.write_bytes(b"second")
                build(["walk"])
                self.assertEqual(read.call_count, 3)

    def test_station_order_and_actual_ground_bytes_are_inputs(self):
        x, y = np.array([4., 8.]), np.array([1., 0.])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ground"
            path.write_bytes(b"first")
            samples = tn.GroundSamples(d, T, E0, N0)
            samples((0, 0), path, x, y, lambda: x)
            np.testing.assert_equal(samples((0, 0), path, x, y, self.fail), x)
            np.testing.assert_equal(samples((0, 0), path, y, x, lambda: y), y)
            self.assertEqual(samples.used, 2)
            path.write_bytes(b"second")
            other = tn.GroundSamples(d, T, E0, N0)
            np.testing.assert_equal(other((0, 0), path, x, y, lambda: y), y)

    def test_lane_numbers_can_shift_but_not_the_lane_geometry(self):
        def table(edges, w):
            L = {k: [0] * len(edges) for k in ("dir", "i", "kind", "from", "to", "off")}
            L.update(edge=edges, w=w, smooth=[], on={}, taxi=[])
            return tn.LaneRefs({"lanes": L, "roads": "r", "station": 10, "kinds": ["drive"]})

        def mapped(refs, i):
            return refs.local([{"lanes": [i, i + 1]}], [[10, i + 1, 1, 8, 3]])

        old = mapped(table([8, 8], [2, 3]), 0)
        new = mapped(table([7, 8, 8], [1, 2, 3]), 1)
        self.assertEqual(old[:2], new[:2])
        self.assertEqual(new[2]["laneIds"], [1, 2])
        self.assertEqual(old[2]["laneKey"], new[2]["laneKey"])
        self.assertNotEqual(old[2]["laneKey"], mapped(table([8, 8], [2, 4]), 0)[2]["laneKey"])


class Pieces(unittest.TestCase):
    def test_stations_are_the_sidewalks_samples(self):
        self.assertEqual(tn.stations(7.0).tolist(), [0.0, 3.0, 6.0, 7.0])
        self.assertEqual(tn.stations(6.2).tolist(), [0.0, 3.0, 6.0])        # (b within 0.5 m of the last: none more)
        self.assertEqual(tn.stations(1.0).tolist(), [0.0, 1.0])

    def test_a_run_has_the_point_before_and_after(self):
        p = np.array([[490.0, 10], [495, 10], [505, 10], [510, 10], [990, 10], [1010, 10]])
        keys = tn.tile_keys(p, T, E0, N0)
        self.assertEqual(tn.cut(p, keys), [((0, 0), 0, 3), ((1, 0), 1, 6), ((2, 0), 4, 6)])

    def test_a_runs_stations_cover_its_points(self):
        st = tn.stations(30.0)
        s = np.array([0.0, 4.0, 10.0, 20.0, 30.0])
        self.assertEqual(tn.run_stations(s, 1, 4, st), (1, 7))     # 4 to 20 m: the stations from 3 to 21 m
        self.assertEqual(tn.run_stations(s, 0, 5, st), (0, len(st)))
        self.assertEqual(tn.run_stations(s, 0, 2, st), (0, 3))     # 0 to 4 m: 0, 3 and 6

    def test_only_the_largest_component_is_walked(self):
        F = footways([(0, 1, [[0, 0], [100, 0]]), (1, 2, [[100, 0], [100, 100]]), (3, 4, [[0, 50], [10, 50]]),
                      (0, 2, [[0, 0], [100, 100]])], walk=[1, 1, 1, 0])
        walked, share = tn.largest(F)
        self.assertEqual(walked.tolist(), [True, True, False, False])
        self.assertAlmostEqual(share, 200 / 210, 3)


class Build(unittest.TestCase):
    def setUp(self):
        # an edge across the border of two tiles (x 500), one along the first tile with sidewalks, one on a bridge
        self.F = footways([(0, 1, [[480, 100], [495, 100], [520, 100], [530, 100]]),
                           (1, 2, [[530, 100], [530, 106.5]]),
                           (2, 3, [[530, 106.5], [600, 106.5]])],
                          side=[None, [[150, 160, 170], [0, 0, 0]], None], level=[0, 0, 1])
        self.R = {"build": "r", "edges": {"a": [0], "b": [1], "xy": [flat([[400, 90], [600, 90]])], "length": [200000],
                                          "car": [1], "psv": [0], "level": [0]},
                  "crossings": [{"id": 7, "xy": [450000, 90000], "kind": "road", "control": "signals", "road": [0, 50000], "foot": 1},
                                {"id": 8, "xy": [520000, 90000], "kind": "level", "control": "unknown", "track": [3, 1500], "road": 4},
                                {"id": 9, "xy": [560000, 90000], "kind": "road", "control": "zebra", "road": [0, 160000], "foot": 2}]}
        self.H = {"heads": [{"kind": "walk", "group": "walk@r7", "moves": {"crossings": ["r7"]}, "button": 1},
                            {"kind": "walk", "group": "walk@r7", "moves": {"crossings": ["r7"]}},
                            {"kind": "car", "group": "car@1"}]}
        self.P = {"platforms": [{"p": [[485, 101], [492, 101], [492, 104], [485, 104]], "way": 11},
                                {"p": [[700, 300], [705, 300], [705, 303]], "way": 12}]}

    def build(self, **kw):
        return tn.build(self.F, self.R, self.H, self.P, plain, T, E0, N0, log=lambda *a: None, **kw)

    def test_runs_of_neighbours_share_their_end_points(self):
        out, c = self.build()
        r0 = out[(0, 0)][0][0]
        r1 = [r for r in out[(1, 0)][0] if r["edge"] == 0][0]
        self.assertEqual((r0["p0"], len(r0["p"])), (0, 3))
        self.assertEqual((r1["p0"], len(r1["p"])), (1, 3))
        self.assertEqual(r0["p"][-2:].tolist(), r1["p"][:2].tolist())     # (the segment over the border, in both)
        self.assertEqual(c["footways"]["runs"], 4)

    def test_heights_and_sides_at_the_stations(self):
        out, c = self.build()
        r = [r for r in out[(1, 0)][0] if r["edge"] == 1][0]
        self.assertEqual(r["k0"], 0)
        self.assertEqual(r["side"], [[150, 0], [160, 0], [170, 0]])
        np.testing.assert_allclose(r["z"], 200 + 5.30, atol=1e-6)        # (x 530 the whole way)
        bridge = [r for r in out[(1, 0)][0] if r["edge"] == 2][0]
        self.assertTrue(np.isnan(bridge["z"]).all())                      # (on a bridge: the ground is not its)
        self.assertEqual(c["footways"]["stations on a bridge or in a tunnel"], len(tn.stations(70.0)))

    def test_a_roads_cross_slope(self):
        def tilted(x, y):
            return 200.0 + 0.05 * (np.asarray(y, float) - 90)           # (rising 5 % to the north: left of an east road)
        out, _ = tn.build(self.F, self.R, self.H, self.P, tilted, T, E0, N0, log=lambda *a: None)
        w = out[(0, 0)][1][0]
        np.testing.assert_allclose(w["left"], 0.05, atol=1e-9)
        np.testing.assert_allclose(w["right"], -0.05, atol=1e-9)
        a, b = out[(0, 0)][1][0], out[(1, 0)][1][0]
        self.assertEqual(a["k0"] + len(a["z"]) - 2, b["k0"])            # (the station before and after: two shared)

    def test_crossings_with_their_groups_and_buttons(self):
        out, c = self.build()
        x7 = out[(0, 0)][2][0]
        self.assertEqual((x7["id"], x7["groups"], x7["button"], x7["road"], x7["track"]), (7, ["walk@r7"], 1, [0, 50000], [-1, -1]))
        x8, x9 = out[(1, 0)][2]
        self.assertEqual((x8["road"], x8["track"], x8["foot"]), ([-1, 4], [3, 1500], -1))   # (a road node on a level crossing)
        self.assertEqual((x9["groups"], x9["button"]), ([], 0))
        self.assertEqual(c["crossings"]["signalled of a footway with a walkers' group"], 1)
        self.assertEqual(x7["lanes"], [])   # (no lanes file read)

    def test_a_crossing_names_the_lanes_it_crosses(self):
        out, c = self.build(lanes={"crossings": [[0, 6, 5000], [0, 5, 5000], [2, 9, 16000]]})
        x7, (x8, x9) = out[(0, 0)][2][0], out[(1, 0)][2]
        self.assertEqual((x7["lanes"], x8["lanes"], x9["lanes"]), ([5, 6], [], [9]))
        self.assertEqual(c["crossings"]["naming the lanes they cross"], 2)

    def test_a_road_in_a_tunnel_has_its_height_under_the_hill(self):
        R = {"edges": {"a": [0, 1], "b": [1, 2], "xy": [flat([[0, 0], [10, 0]]), flat([[10, 0], [19, 0]])], "car": [1, 1], "psv": [0, 0],
                       "level": [0, -1]}}
        ground = lambda x, y: np.where(np.asarray(x) > 10, 30.0, 5.0)  # noqa: E731
        out, c = tn.roads(R, ground, T, E0, N0, log=lambda *a: None)
        self.assertTrue(all(np.isnan(w["z"]).all() for k in out for w in out[k] if w["edge"] == 1))

        class Level5:
            def height(self, e, st):
                return np.full(len(st), 5.0)
        out, c = tn.roads(R, ground, T, E0, N0, log=lambda *a: None, tunnels=Level5())
        (w,) = [w for k in out for w in out[k] if w["edge"] == 1]
        self.assertEqual((w["z"].tolist(), w["left"].tolist(), w["right"].tolist()), ([5.0] * 4, [0.0] * 4, [0.0] * 4))
        self.assertEqual((c["stations in a tunnel"], c["stations in a tunnel with no height"]), (4, 0))

    def test_a_street_under_the_deck_it_runs_onto_stands_on_it(self):
        # (#733: OSM's bridge begins at x 30, the survey's deck at x 18; the ground under the deck falls to 195. A deck
        # 6 m over the road at x 6-9 is a bridge over it, not the road's)
        class Decks:
            def tops(self, xs, ys, skip):
                return [[200.3] if x >= 18 else [206.0] if 6 <= x <= 9 else [] for x in np.asarray(xs, float)]
        R = {"edges": {"a": [0, 1], "b": [1, 2], "xy": [flat([[0, 0], [30, 0]]), flat([[30, 0], [60, 0]])], "car": [1, 1], "psv": [0, 0],
                       "level": [0, 1]}}
        ground = lambda x, y: np.where(np.asarray(x, float) >= 18, 195.0, 200.0)  # noqa: E731
        out, c = tn.roads(R, ground, T, E0, N0, log=lambda *a: None, decks=Decks())
        (w,) = [w for k in out for w in out[k] if w["edge"] == 0]
        np.testing.assert_allclose(w["z"], [200.0] * 6 + [200.3] * 5)   # (stations 0, 3 ... 30: from x 18 on the deck)
        np.testing.assert_allclose(w["left"][6:], 0.0)                   # (its sides on the deck too)
        self.assertEqual(c["stations under a deck their street runs onto, on it"], 5)
        (b,) = [w for k in out for w in out[k] if w["edge"] == 1]
        np.testing.assert_allclose(b["z"], 200.3)                        # (the bridge from the street's height on)
        out, _ = tn.roads(R, ground, T, E0, N0, log=lambda *a: None)
        (w,) = [w for k in out for w in out[k] if w["edge"] == 0]
        self.assertEqual(w["z"][-1], 195.0)                               # (without the decks: the ground under it)

    def test_walks_that_meet_on_a_deck_stay_on_it(self):
        # (#1638, Národní over Divadelní: the sidewalk onto the deck (x 30-60, 200.3 m, the passage's floor 195), a walk of
        # 3 m all on the deck from it to the steps, the steps down to the passage's side; a walk through the passage)
        class Decks:
            def tops(self, xs, ys, skip):
                return [[200.3] if 30 <= x <= 60 and y > -9 else [] for x, y in zip(np.asarray(xs, float), np.asarray(ys, float))]
        ground = lambda x, y: np.where((np.asarray(x, float) >= 30) & (np.asarray(x, float) <= 60), 195.0, 200.0)  # noqa: E731
        F = footways([(0, 1, [[0, 0], [45, 0]]), (1, 2, [[45, 0], [45, -3]]), (2, 3, [[45, -3], [45, -15]]), (4, 5, [[45, 3], [45, -20]])])
        F["edges"]["cls"] = [0, 0, tn.STEPS, 0]
        out, c = tn.footways(F, np.ones(4, bool), ground, T, E0, N0, log=lambda *a: None, decks=Decks())
        z = {r["edge"]: r["z"] for v in out.values() for r in v}
        np.testing.assert_allclose(z[1], 200.3)
        np.testing.assert_allclose(z[2], [200.3, 195, 195, 195, 195])   # (the steps' top alone)
        np.testing.assert_allclose(z[3], 195.0)                          # (the passage's walk meets none on the deck)
        self.assertEqual(c["stations on a deck a walk they meet came onto"], 3)

    def test_a_walk_beside_a_passage_crosses_it_on_the_deck(self):
        # (#1638, Legerova: the deck over x 12-15, the passage's ground beside it at x 9 and 18 too; a walk through a long
        # passage that comes up out of it stays below)
        z, moved = tn.onto_decks([200, 200, 200, 197, 197, 197, 197, 200, 200], [[], [], [], [], [200.4], [200.4], [], [], []])
        np.testing.assert_allclose(z, [200, 200, 200, 200.2, 200.4, 200.4, 200.2, 200, 200])
        self.assertEqual(moved.tolist(), [False] * 3 + [True] * 4 + [False] * 2)
        low = [200.0, 199.0, 197.5, 196.0, 195.0, 195.0, 195.0, 196.5, 198.5, 200.0]
        z, moved = tn.onto_decks(low, [[200.4] if 3 <= k <= 6 else [] for k in range(10)])
        self.assertEqual((z.tolist(), moved.any()), (low, False))

    def test_a_footway_over_a_tracks_tunnel_follows_the_deck_there(self):
        # (#449: a cutting with its floor at 194 under a deck at x 18-42 that falls from 200.2 to 199.4; its wall in the
        # tiles' ground a slope 6 m wide at both ends, so the ground next to the deck says nothing of the way's height.
        # A second deck 7 m higher, and one the way runs under at x 72-78, are not its own)
        class Decks:
            def tops(self, xs, ys, skip):
                return [[200.2 - (x - 18) / 30, 207.0] if 18 <= x <= 42 else [206.0] if 72 <= x <= 78 else [] for x in np.asarray(xs, float)]
        def ground(x, y):
            x = np.asarray(x, float)
            return np.interp(x, [0, 12, 18, 42, 48, 90], [200.0, 200.0, 194.0, 194.0, 200.0, 200.0])
        F = footways([(0, 1, [[0, 0], [90, 0]])], way=[7])
        run = lambda over: tn.footways(F, np.array([True]), ground, T, E0, N0, log=lambda *a: None, decks=Decks(), over=over)  # noqa: E731
        (out, c), (old, _) = run({7: [(30.0, 0.0)]}), run({8: [(30.0, 0.0)]})
        z, was = ({r["k0"] + k: h for v in o.values() for r in v for k, h in enumerate(r["z"].tolist())} for o in (out, old))
        self.assertLess(min(was.values()), 195)                                # (by the ground beside the deck: the floor)
        np.testing.assert_allclose([z[k] for k in range(6, 15)], [200.2 - k * 0.1 for k in range(9)])
        np.testing.assert_allclose([z[5], z[15]], [200.1, 199.7])              # (x 15 and 45: the line over the slope)
        np.testing.assert_allclose([z[k] for k in (*range(5), *range(16, 31))], 200.0)
        self.assertEqual(c["stations on a deck over a track's tunnel"], 11)

    def test_a_bridge_keeps_to_its_own_deck(self):
        # a chain of two bridge edges (x 0-30, 30-60) between streets at 200 and 201; a deck under it 1.5 m lower all
        # along, and its own deck rising 1 m to the middle; past x 51 no deck: on the line from the last to the street
        def own(x):
            return 200.0 + 1.0 * (1 - abs(x - 30) / 30) + x / 60
        class Decks:
            def tops(self, xs, ys, skip):
                return [[own(x) - 1.5, own(x) + 0.1 * (y > 1)] if x <= 51 else [] for x, y in zip(np.asarray(xs, float), np.asarray(ys, float))]
        R = {"edges": {"a": [0, 1, 2, 3], "b": [1, 2, 3, 4], "car": [1, 1, 1, 1], "psv": [0, 0, 0, 0], "level": [0, 1, 1, 0],
                       "xy": [flat([[-10, 0], [0, 0]]), flat([[0, 0], [30, 0]]), flat([[30, 0], [60, 0]]), flat([[60, 0], [70, 0]])]}}
        ground = lambda x, y: np.where(np.asarray(x, float) <= 0, 200.0, np.where(np.asarray(x, float) >= 60, 201.0, 190.0))  # noqa: E731
        out, c = tn.roads(R, ground, T, E0, N0, log=lambda *a: None, decks=Decks())
        z = {w["edge"]: w for k in out for w in out[k]}
        np.testing.assert_allclose(z[1]["z"], [own(x) for x in tn.stations(30.0)])
        np.testing.assert_allclose(z[1]["left"], 0.1 / tn.ACROSS)       # (its deck rises to its left)
        np.testing.assert_allclose(z[1]["right"], 0.0)
        x = tn.stations(30.0) + 30
        ok = x <= 51
        np.testing.assert_allclose(z[2]["z"][ok], [own(v) for v in x[ok]])
        np.testing.assert_allclose(z[2]["z"][~ok], np.interp(x[~ok], [x[ok][-1], 60], [own(x[ok][-1]), 201.0]))
        np.testing.assert_allclose(z[2]["left"][~ok], 0.0)
        self.assertEqual(c["stations on a bridge between its decks"], int((~ok).sum()) - 1)
        self.assertEqual(c["stations on a bridge on the ground past the survey's deck"], 1)   # (x 60: the street's own)
        # (with no deck at all: the line between the streets' heights, not the ground under it)
        class NoDecks:
            def tops(self, xs, ys, skip):
                return [[] for _ in xs]
        out, _ = tn.roads(R, ground, T, E0, N0, log=lambda *a: None, decks=NoDecks())
        z = {w["edge"]: w for k in out for w in out[k]}
        np.testing.assert_allclose(z[1]["z"], 200 + tn.stations(30.0) / 60)

    def test_a_bridge_is_walked_from_its_street_ends(self):
        # (Vltavská, #733: a chain begins mid-bridge where three bridge edges meet (node 0, the ground under it at 188);
        # from its street end at 193 it runs 20 m on the ground, OSM's bridge past the survey's deck, then on the deck)
        class Decks:
            def tops(self, xs, ys, skip):
                return [[194.0 + 0.02 * (20 - x)] if x <= 20 else [] for x in np.asarray(xs, float)]
        R = {"edges": {"a": [0, 1, 2, 9], "b": [1, 2, 3, 0], "car": [1, 1, 1, 1], "psv": [0, 0, 0, 0], "level": [1, 1, 0, 1],
                       "xy": [flat([[0, 0], [20, 0]]), flat([[20, 0], [40, 0]]), flat([[40, 0], [50, 0]]), flat([[0, -9], [0, 0]])]}}
        R["edges"]["a"].append(0)
        R["edges"]["b"].append(8)
        for k, v in (("xy", flat([[0, 0], [0, 9]])), ("car", 1), ("psv", 0), ("level", 1)):
            R["edges"][k].append(v)
        ground = lambda x, y: np.where(np.asarray(x, float) > 20, 193.0, 188.0)  # noqa: E731
        out, c = tn.roads(R, ground, T, E0, N0, log=lambda *a: None, decks=Decks())
        z = {w["edge"]: w for k in out for w in out[k]}
        np.testing.assert_allclose(z[0]["z"], [194.0 + 0.02 * (20 - x) for x in tn.stations(20.0)])
        np.testing.assert_allclose(z[1]["z"], [194.0] + [193.0] * 7)     # (x 20 under the deck, x 23 ... 40 on the ground)
        np.testing.assert_allclose(z[3]["z"], 188.0)   # (a chain no street meets: the ground at its ends, the page's span)

    def test_the_bridges_chains_join_as_the_page_joins_them(self):
        # (on through a node where one other edge of a bridge meets it, a street there or not; not where two others do)
        E = {"a": [0, 2, 1, 3, 3, 3, 7], "b": [1, 1, 3, 4, 5, 6, 3], "level": [1, 1, 0, 1, 1, 1, 0]}
        self.assertEqual(sorted(map(sorted, tn.chains(E))), [[(0, True), (1, False)], [(3, True)], [(4, True)], [(5, True)]])
        E = {"a": [0, 2, 1], "b": [1, 1, 3], "level": [1, 1, 1]}
        self.assertEqual(sorted(map(sorted, tn.chains(E))), [[(0, True)], [(1, True)], [(2, True)]])

    def test_a_vienna_stop_names_the_lanes_between_its_track_and_the_kerb(self):
        # the track along y = 0 west to east (track edge 0); the road over it the same way (road edge 0) with a lane
        # each way 2.5 m off its line: east right of it (y = -2.5, between the track and the kerb 4 m out), west left
        G = {"edges": {"xy": [flat([[0, 0], [100, 0]])]}}
        R = {"build": "r", "edges": {"a": [0], "b": [1], "xy": [flat([[0, 0], [100, 0]])], "length": [100000],
                                     "car": [1], "psv": [0], "level": [0]}, "crossings": []}
        lanes = {"kinds": ["drive", "bus", "cycle", "parking"],
                 "lanes": {"edge": [0, 0, 0], "dir": [1, -1, 0], "i": [0, 0, 1], "kind": [0, 0, 3], "off": [250, -250, 500],
                           "w": [300, 300, 200], "from": [0, 0, 0], "to": [10000, 10000, 10000]}}
        S = {"stops": [{"id": "U1Z1P", "name": "a stop", "dir": 1, "point": [0, 60], "p0": [0, 40], "p1": [0, 60], "vienna": 4.0},
                       {"id": "U2Z1P", "name": "another", "dir": 1, "point": [0, 90], "p0": [0, 80], "p1": [0, 90], "vienna": None}]}
        out, c, none = tn.stop_lanes(S, G, R, lanes, T, E0, N0)
        # (the east lane, along the platform, its middle 2.5 m right of the track: a car on it would pass the tram)
        self.assertEqual(dict(out), {(0, 0): [["U1Z1P", 0, 4000, 6000, 250]]})
        self.assertEqual((c["Vienna-type stops"], c["with a lane between the track and the kerb"], none), (1, 1, []))
        self.assertEqual((c["with a lane beside the tram (a car held behind the tram entering the stop)"], c["lanes beside the tram"]), (1, 1))
        self.assertEqual([(r["stop"], r["lanes"]) for r in c["stops with a lane beside the tram"]], [("U1Z1P", [0])])
        # (the lane on the rails: cars are behind the tram, none passes it)
        on = {**lanes, "lanes": {**lanes["lanes"], "off": [0, -250, 500]}}
        out, c, none = tn.stop_lanes(S, G, R, on, T, E0, N0)
        self.assertEqual((dict(out), c["lanes beside the tram"]), ({(0, 0): [["U1Z1P", 0, 4000, 6000, 0]]}, 0))
        out, c, none = tn.stop_lanes(S, G, R, lanes, T, E0, N0)
        # (the stop the other way: its right is the north side, where the lane goes west, the tram's way)
        S["stops"][0].update({"dir": -1, "p0": [0, 60], "p1": [0, 40], "point": [0, 40]})
        out, c, none = tn.stop_lanes(S, G, R, lanes, T, E0, N0)
        self.assertEqual(dict(out), {(0, 0): [["U1Z1P", 1, 4000, 6000, 250]]})
        # (a stop with no platform's ends: the tram's length before its point, 31 m to 1 m)
        S["stops"][0].update({"dir": 1, "p0": None, "p1": None, "point": [0, 70]})
        out, c, none = tn.stop_lanes(S, G, R, lanes, T, E0, N0)
        self.assertEqual(dict(out), {(0, 0): [["U1Z1P", 0, 3900, 6900, 250]]})
        # (a lane that ends 0.6 m inside the area, and one that begins 2.3 m before its end, between the cuts every
        # 2 m at 56 and 58 m: the first touches its corner, none; the second's span is its part inside)
        S["stops"][0].update({"p0": [0, 40], "p1": [0, 60], "point": [0, 60]})
        two = {"kinds": lanes["kinds"], "lanes": {"edge": [0, 0], "dir": [1, 1], "i": [0, 1], "kind": [0, 0],
                                                  "off": [250, 250], "w": [300, 300], "from": [0, 5770], "to": [4060, 10000]}}
        out, c, none = tn.stop_lanes(S, G, R, two, T, E0, N0)
        self.assertEqual(dict(out), {(0, 0): [["U1Z1P", 1, 5770, 6000, 250]]})
        self.assertEqual(c["lanes touching a stop's area under STOP_IN m: none"], 1)

    def test_every_platform_has_an_access(self):
        out, c = self.build()
        acs = [a for v in out.values() for a in v[4]]
        self.assertEqual(sorted(a[0] for a in acs), [0, 1])
        self.assertEqual([a[0] for a in out[(1, 0)][4]], [1])             # (in the tile of its outline's middle)
        on = [a for a in acs if a[0] == 0][0]
        self.assertEqual((on[1], on[2], on[4]), (11, 0, 100))            # 1 m from edge 0
        self.assertTrue(485000 <= on[3] + 480000 <= 492000)
        far = [a for a in acs if a[0] == 1][0]
        self.assertEqual(far[2], 2)                                       # (its nearest edge, beyond the reach)
        self.assertEqual(c["accesses"]["platforms with none within reach"], 1)

    def test_doors(self):
        rings = [[[502, 103], [512, 103], [512, 113], [502, 113]]]       # (3 m north of edge 0)
        out, c = self.build(rings=rings, entrances=[(560, 120), (900, 900)])
        ds = out[(1, 0)][3]
        self.assertEqual(c["doors"]["doors"], 1)
        self.assertEqual(c["doors"]["metro doors"], 1)
        door = [d for d in ds if d[6] == 0][0]
        self.assertEqual(door[0], 0)
        self.assertAlmostEqual(door[3] / 100, 100.0)                      # on the edge
        self.assertGreater(door[5] / 100, 103.0)                          # 1.5 m inside the building
        metro = [d for d in ds if d[6] == 1][0]
        self.assertEqual((metro[0], metro[4], metro[5]), (2, 56000, 12000))

    def test_a_trial_keeps_only_its_tiles(self):
        out, _ = self.build(only={(1, 0)})
        self.assertEqual(set(out), {(1, 0)})


class StandIn(unittest.TestCase):
    """A street's sidewalk the survey gives no sides (#1192): STAND_OUT m past its lanes' outer strip, each side."""

    def setUp(self):
        # road edge 0 (way 50) east along y 0 from x 0 to 100: a lane each way 1.6 m off its line, 3.2 m wide, and a
        # parking strip right of the eastbound one (4.2 m out, 2 m wide: to 5.2 m); road edge 1 of another way
        self.R = {"build": "r", "edges": {"a": [0, 1], "b": [1, 2], "xy": [flat([[0, 0], [100, 0]]), flat([[0, 50], [100, 50]])],
                                          "length": [100000, 100000], "car": [1, 1], "psv": [0, 0], "level": [0, 0], "way": [50, 60]},
                  "crossings": []}
        self.lanes = {"lanes": {"edge": [0, 0, 0, 1], "dir": [1, -1, 1, 1], "kind": [0, 0, 3, 0],
                                "off": [160, [-160, None, -160], 420, 0], "w": [320, 320, 200, 300]}}
        # footway edges on the street: 0 tagged on it (on 1) with no sides, drawn west (against the road); 1 with the
        # survey's sides; 2 its own way (on 0); 3 tagged on a street with no lanes file edge of its way
        self.F = footways([(0, 1, [[90, 0], [60, 0]]), (1, 2, [[60, 0], [30, 0]]), (2, 3, [[30, 0], [30, 20]]),
                           (3, 4, [[30, 20], [30, 40]])],
                          side=[None, [[300] * 11, [400] * 11], None, None], on=[1, 1, 0, 1], way=[50, 50, 70, 80])

    def test_the_stand_in(self):
        walked = np.ones(4, bool)
        out, c = tn.stand_in_sides(self.F, self.R, self.lanes, walked, log=lambda *a: None)
        self.assertEqual(sorted(out), [0])
        left, right = out[0]
        # (drawn west: its left is the road's right, out to the parking strip's edge 5.2 m, and 1 m; its right 3.2 + 1)
        self.assertEqual(set(left), {620})
        self.assertEqual(set(right), {420})
        self.assertEqual(len(left), len(tn.stations(30.0)))
        self.assertEqual(c["km given a stand-in"], 0.0)              # (30 m: 0.03 km, to one decimal)
        self.assertIn("km with no road edge of their way with lanes", c)

    def test_runs_carry_on_and_the_stand_in(self):
        out, c = tn.build(self.F, self.R, {"heads": []}, {"platforms": []}, plain, T, E0, N0, log=lambda *a: None, lanes=self.lanes)
        runs = {r["edge"]: r for r in out[(0, 0)][0]}
        self.assertEqual({e: (r["on"], r["stand"], bool(r["side"])) for e, r in runs.items()},
                         {0: (1, True, True), 1: (1, False, True), 2: (0, False, False), 3: (1, False, False)})
        h, a = tn.read(tn.network_file("e0_n0", "g", {}, (0, 0, 500, 500), *out[(0, 0)][:5]))
        self.assertEqual([(r[0], r[5], r[6]) for r in h["runs"]], [(0, 2, 1), (1, 1, 1), (2, 0, 0), (3, 0, 1)])
        self.assertEqual(a["sides"][:2].tolist(), [[620, 420], [620, 420]])


class File(unittest.TestCase):
    def test_the_file_reads_back(self):
        b = Build()
        b.setUp()
        out, _ = b.build(rings=[[[502, 103], [512, 103], [512, 113], [502, 113]]])
        runs, ways, xs, ds, acs, sls = out[(1, 0)]
        blob = tn.network_file("e1_n0", "g", {"footways": "f", "roads": "r"}, (500, 0, 1000, 500), runs, ways, xs, ds, acs)
        h, a = tn.read(blob)
        self.assertEqual((h["layer"], h["footways"], h["roads"]), ("network", "f", "r"))
        self.assertEqual(len(h["runs"]), len(runs))
        np.testing.assert_allclose(a["points"], np.concatenate([r["p"] for r in runs]), atol=1e-9)
        z = np.concatenate([r["z"] for r in runs])
        np.testing.assert_allclose(a["z"], z, atol=0.006)                 # (NaN where none, both)
        self.assertEqual(a["sides"].tolist(), [[150, 0], [160, 0], [170, 0]])
        np.testing.assert_allclose(a["ways"][:, 0], np.concatenate([w["z"] for w in ways]), atol=0.006)
        self.assertEqual([x[0] for x in h["crossings"]], [8, 9])
        self.assertEqual(h["doors"], ds)
        self.assertEqual(tile_file.unpack(blob)[0]["tile"], "e1_n0")

    def test_far_points_keep_their_mm(self):
        run = {"edge": 0, "p0": 0, "p": np.array([[250.0, 250], [250 + 1400.123, 250]]), "k0": 0, "z": np.array([1.0]), "side": None}
        h, a = tn.read(tn.network_file("t", "g", {}, (0, 0, 500, 500), [run], [], [], [], []))
        np.testing.assert_allclose(a["points"], run["p"], atol=1e-9)


@unittest.skipUnless(os.path.exists(os.path.join(tn.ROOT, "data", "tiles.json")), "no tiles")
class Data(unittest.TestCase):
    """The built layer, where this checkout has one: a tile's runs meet its neighbours' at the shared points."""

    def test_neighbours_runs_join(self):
        index = tile_file.load_index()
        tiles = [t for t in index["tiles"] if tn.LAYER in t]
        if not tiles:
            self.skipTest("no network layer built")
        by = {(t["e"], t["n"]): t["name"] for t in tiles}
        seen, joined = Counter(), 0
        for (e, n), name in sorted(by.items())[:60]:
            h, a = tn.read(tile_file.blob(name, tn.LAYER))
            ends = {}
            k = 0
            for edge, p0, np_, *_ in h["runs"]:
                ends[(edge, p0)] = a["points"][k:k + np_]
                k += np_
            for de, dn in ((1, 0), (0, 1)):
                other = by.get((e + de, n + dn))
                if other is None:
                    continue
                h2, a2 = tn.read(tile_file.blob(other, tn.LAYER))
                k = 0
                for edge, p0, np_, *_ in h2["runs"]:
                    pts = a2["points"][k:k + np_]
                    k += np_
                    for (e1, q0), mine in ends.items():
                        if e1 != edge:
                            continue
                        lo, hi = max(q0, p0), min(q0 + len(mine), p0 + np_)
                        if hi - lo >= 2:           # (a segment over the border: in both, the same points)
                            np.testing.assert_allclose(mine[lo - q0:hi - q0], pts[lo - p0:hi - p0], atol=1e-9)
                            joined += 1
                    seen["runs"] += 1
        self.assertGreater(joined, 0)


if __name__ == "__main__":
    unittest.main()
