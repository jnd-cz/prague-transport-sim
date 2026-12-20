# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dtm.py's build on a small survey package (#703): python -P -E tools/test_dtm.py

A district's two packages (the areas, OPL; the 3D lines, KR) written as GeoPackages in a temporary root with a line along
them; the build run in this process with the sources it reads from raw/ stood in for (IPR's terrain flat at 200 m, no
OSM extract, no surveyed tracks, no bridge models), as a checkout without them builds."""
import array
import base64
from contextlib import closing, redirect_stdout
import io
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtm  # noqa: E402
from geo import ORIGIN  # noqa: E402
import mosty3d  # noqa: E402
# (the modules build() imports, imported before a test takes the output: one of them reconfigures sys.stdout)
import dmr5g, kerbs, zps_decks, zps_ground, zps_inside, zps_medians, zps_outline, zps_shelters  # noqa: E402,F401,E401

DISTRICT, DATE = "500089", "20260930"
ROAD = "Dopravni#010000000503_Test"
ROAD_LINES = "Hranice_dopravní_stavby_nebo_plochy#010000000503_Test"


class FlatIpr:
    """IPR's 1 m terrain as a level ground at 200 m (the real one is a 2 GB raster)."""
    def __init__(self, fills=None):  # (dtm.py reads it without the pits' fills, #867)
        pass

    def sample(self, E, N):
        return np.full(np.shape(E), 200.0)


def square(x0, size=5.0):
    e, n = ORIGIN
    return [(e + x0 + x, n + y) for x, y in [(0, 0), (size, 0), (size, size), (0, size), (0, 0)]]


def gpkg(path, layers):
    """A GeoPackage with `layers`: {name: (geometry type, [(points, z or None), ...])}, polygons (one ring) or lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""create table gpkg_contents(table_name text,data_type text);
            create table gpkg_geometry_columns(table_name text,column_name text,geometry_type_name text,z integer);""")
        for name, (kind, feats) in layers.items():
            db.execute("insert into gpkg_contents values(?,?)", (name, "features"))
            db.execute("insert into gpkg_geometry_columns values(?,?,?,?)", (name, "shape", kind, int(kind == "LINESTRING")))
            db.execute(f'create table "{name}" (id integer, shape blob, UrovenUmisteniObjektuZPS integer)')
            for i, (pts, z) in enumerate(feats):
                if kind == "POLYGON":
                    wkb = struct.pack("<BIII", 1, 3, 1, len(pts)) + b"".join(struct.pack("<dd", *p) for p in pts)
                else:
                    wkb = struct.pack("<BII", 1, 1002, len(pts)) + b"".join(struct.pack("<ddd", *p, z) for p in pts)
                db.execute(f'insert into "{name}" values(?,?,0)', (i, b"GP\x00\x01" + struct.pack("<i", 5514) + wkb))
        db.commit()


class Build(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "data").mkdir()
        line = {"path": [[0, 0], [20, 0]], "terrain": {"data": base64.b64encode(array.array("h", [0] * 4)).decode(),
                "base": 200, "scale": 1, "x0": -10, "y0": -10, "dx": 40, "dy": 40, "nx": 2, "ny": 2}}
        (self.root / "data/line17.json").write_text(json.dumps(line), encoding="utf-8")
        snaps = self.root / "snapshots"
        snaps.mkdir()
        (snaps / "CURRENT").write_text("test\n", encoding="utf-8")
        files = [{"path": f"raw/dtm/VS_CZ010_MOMC_{DISTRICT}_{DATE}_ZPS_{k}.gpkg.zip"} for k in ("OPL", "KR")]
        (snaps / "test.json").write_text(json.dumps({"groups": [{"name": "dtm", "files": files}]}), encoding="utf-8")
        # (the sources a checkout may lack: the build says so and goes on, as it does there)
        bridges = mosty3d.Bridges
        for p in (patch("ipr_dtm.IprDtm", FlatIpr), patch.dict(sys.modules, {"osm_local": None, "dtmp_tracks": None}),
                  patch.object(mosty3d, "Bridges", lambda: bridges(raw=str(self.root / "raw/geoportal/mosty3d")))):
            p.start()
            self.addCleanup(p.stop)

    def package(self, areas, lines):
        folder = self.root / "raw/dtm"
        for kind, layers in (("OPL", areas), ("KR", lines)):
            gpkg(folder / f"VS_CZ010_MOMC_{DISTRICT}_{DATE}_ZPS_{kind}.gpkg" / f"ZPS_{kind}.gpkg", layers)
        return [str(p) for p in folder.iterdir()]

    def build(self, sources):
        log = io.StringIO()
        with redirect_stdout(log):
            out = dtm.build("17", sources, root=str(self.root))
        return out, log.getvalue()

    def test_a_road_takes_its_lines_heights_and_is_counted(self):
        src = self.package({ROAD: ("POLYGON", [(square(0), None)])}, {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)])})
        out, log = self.build(src)
        self.assertEqual([(a["c"], a["l"]) for a in out["areas"]], [("road", 0)])
        self.assertEqual({q[2] for q in out["areas"][0]["r"]}, {200.4})
        self.assertEqual(out["provenance"]["lists"]["areas"]["checks"]["classes"], {"road": {"areas": 1, "m2": 25.0}})
        written = json.loads((self.root / "data/line17.dtm.json").read_text(encoding="utf-8"))
        self.assertEqual(written["areas"], out["areas"])
        self.assertIn(f"district: {DISTRICT}, month {DATE}", log)

    def test_a_layer_it_does_not_know_stops_the_build_and_names_it(self):
        src = self.package({ROAD: ("POLYGON", [(square(0), None)]), "Neznama#019999999903_Test": ("POLYGON", [(square(10), None)])},
                           {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)])})
        with self.assertRaises(SystemExit) as e, redirect_stdout(io.StringIO()):
            dtm.build("17", src, root=str(self.root))
        self.assertIn(DISTRICT, str(e.exception.code))
        self.assertIn("019999999903", str(e.exception.code))
        self.assertFalse((self.root / "data/line17.dtm.json").exists())

    def test_a_layer_left_out_on_purpose_is_skipped(self):
        # (Budova: buildings come from IPR's LOD2, tools/zps_layers.py LEFT_OUT)
        src = self.package({ROAD: ("POLYGON", [(square(0), None)]), "Budova#010000000103_Test": ("POLYGON", [(square(10), None)])},
                           {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)])})
        out, _ = self.build(src)
        self.assertEqual([a["c"] for a in out["areas"]], ["road"])

    def test_an_area_without_surveyed_heights_is_dropped(self):
        # (its lines 3 m off: no outline point within 2.5 m of one; a flat sheet at a guessed level would be worse)
        src = self.package({ROAD: ("POLYGON", [(square(0), None)])}, {ROAD_LINES: ("LINESTRING", [(square(8), 200.4)])})
        out, log = self.build(src)
        self.assertEqual(out["areas"], [])
        self.assertIn("dropped 1 areas", log)

    def test_the_city_in_a_lines_place_gives_the_same_areas_in_its_own_file(self):
        # (#715 step 4: a place with the line's points and the same package, no terrain grid of its own)
        src = self.package({ROAD: ("POLYGON", [(square(0), None)])}, {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)])})
        line, _ = self.build(src)
        place = {"line": dtm.CITY, "graph": "abc", "path": [[0, 0], [20, 0]], "green": [], "platforms": [],
                 "districts": [DISTRICT], "missing": ["999999"]}
        log = io.StringIO()
        with redirect_stdout(log):
            city = dtm.build(dtm.CITY, root=str(self.root), place=place)
        self.assertEqual(city["areas"], line["areas"])
        written = json.loads((self.root / "data/city.dtm.json").read_text(encoding="utf-8"))
        self.assertEqual((written["areas"], written["graph"]), (line["areas"], "abc"))
        self.assertIn("999999: no survey there", log.getvalue())      # (a district the network needs, not held)
        self.assertIn("no set written for the city", log.getvalue())
        self.assertFalse((self.root / "reports/review").exists())      # (the lines' review sets stay the lines')

    def test_extra_city_coverage_reads_a_street_away_from_the_rails(self):
        self.package({ROAD: ("POLYGON", [(square(1000), None)])}, {ROAD_LINES: ("LINESTRING", [(square(1000), 200.4)])})
        place = {"line": dtm.CITY, "graph": "abc", "path": [[0, 0], [20, 0]], "green": [], "platforms": [],
                 "districts": [DISTRICT], "extra": [(990, 0, 1490, 500)]}
        with redirect_stdout(io.StringIO()):
            city = dtm.build(dtm.CITY, root=str(self.root), place=place)
        self.assertEqual([(a["c"], a["l"]) for a in city["areas"]], [("road", 0)])

    def test_city_reuses_the_outlines_and_counts_until_the_raster_changes(self):
        from types import SimpleNamespace

        self.package({ROAD: ("POLYGON", [(square(0), None)])}, {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)])})
        terrain = self.root / "terrain"
        terrain.write_bytes(b"first")
        place = {"line": dtm.CITY, "graph": "abc", "path": [[0, 0]], "green": [], "platforms": [], "districts": [DISTRICT]}

        def run(hits):
            with redirect_stdout(io.StringIO()) as log:
                dtm.build(dtm.CITY, root=str(self.root), place=place)
            self.assertIn(f"reused {hits} of 1 districts", log.getvalue())
            return (self.root / "data/city.dtm.json").read_bytes()

        with (patch.dict(os.environ, TRAMDATA_CACHE=str(self.root / "cache"), TRAM_CITY_CACHE="1"),
              patch.object(FlatIpr, "f", SimpleNamespace(name=str(terrain)), create=True)):
            expected = run(0)
            self.assertEqual(run(1), expected)
            terrain.write_bytes(b"second")
            self.assertEqual(run(0), expected)

    def test_outline_key_sees_boundary_points_in_other_districts_and_holes(self):
        from types import SimpleNamespace

        terrain = self.root / "terrain"
        terrain.write_bytes(b"terrain")
        frame = SimpleNamespace(E0=0, N0=0)
        outer = [(1., 1.), (1., 2000.), (2000., 1.)]
        hole = [(599.99, 2.), (601., 3.), (601., 2.)]
        batch = [("road", 0, [outer, hole], False)]

        def key(x, z, level=0):
            grid = {(int(x // 5), 0): [(x, 2., z, level)]}
            return dtm.OutlineCache(self.root, frame, terrain, grid).key(batch)

        self.assertNotEqual(key(600.01, 200), key(600.01, 201))
        self.assertNotEqual(key(600.01, 200), key(600.01, 200, 1))
        self.assertEqual(key(5100., 200), key(5100., 201))

        def under(x):
            deck = [(x, 1.), (x + 9, 1.), (x + 9, 9.), (x, 1.)]
            return dtm.OutlineCache(self.root, frame, terrain, {}, [deck]).key(batch)

        # (a deck of the next district over a corner of this one changes what deck_ends makes of it; a far one nothing)
        self.assertNotEqual(under(600.), under(601.))
        self.assertEqual(under(5100.), under(5101.))

    def test_a_footing_is_no_area_and_kept_only_at_a_deck(self):
        # (#996: the footings' layer, zps_layers.FOOTING, makes no area; with no deck near, no footing is kept)
        src = self.package({ROAD: ("POLYGON", [(square(0), None)]), "Stavba#010000018303_Test": ("POLYGON", [(square(10), None)])},
                           {ROAD_LINES: ("LINESTRING", [(square(0), 200.4)]),
                            "Hranice_stavby#010000030002_Test": ("LINESTRING", [(square(10), 201.0)])})
        out, log = self.build(src)
        self.assertEqual([a["c"] for a in out["areas"]], ["road"])
        self.assertEqual(out["footings"], [])
        self.assertIn("footings at a deck (an abutment's foot, #996): 0", log)

    def test_footings_at_a_deck_are_kept(self):
        # (Slánská's abutment, #996: a footing under a deck's end is kept; one far from it, one on another level and
        # one by a roof are not)
        deck = {"c": "deck", "l": 1, "r": [[0, 0, 346.8], [30, 0, 346.8], [30, 20, 346.8], [0, 20, 346.8]]}
        roof = {"c": "roof", "l": 1, "r": [[100, 0, 350], [110, 0, 350], [110, 10, 350]]}
        near = {"l": 0, "r": [[2, 17, 340.8], [28, 17, 339.4], [28, 20, 346.8], [2, 20, 346.8]]}
        off = {"l": 0, "r": [[2, 40, 340.0], [6, 40, 340.0], [6, 44, 340.0]]}
        up = {"l": 1, "r": [[2, 5, 346.8], [6, 5, 346.8], [6, 9, 346.8]]}
        by_roof = {"l": 0, "r": [[100, 2, 340], [104, 2, 340], [104, 6, 340]]}
        self.assertEqual(dtm.at_decks([near, off, up, by_roof], [deck, roof]), [near])
        self.assertEqual(dtm.at_decks([near], [roof]), [])

    def test_importing_it_builds_nothing(self):
        # (#703: its work in build() and main(); the rebuild runs it as a script)
        self.assertTrue(callable(dtm.build) and callable(dtm.main))
        self.assertFalse(os.path.exists(self.root / "data/line17.dtm.json"))


class DeckEnds(unittest.TestCase):
    """dtm.deck_ends: a ground-level outline's corners where it meets a deck's end (#733)."""
    XY = [(0, 0), (6, 0), (6, 3), (3, 4), (0, 3)]

    def test_a_sidewalk_beside_a_bridge_takes_the_decks_height_at_its_corners(self):
        # (Pod Jezerkou: the stream's edge at 202.6 m under the deck's at 206.0, the sidewalk's own corners at 205.97)
        got = dtm.deck_ends(self.XY, [[202.57], [202.55], [205.97], [205.98], [205.96]], [{206.05}, {206.05, 205.77}, set(), set(), set()])
        self.assertEqual(got, [[206.05], [206.05], [205.97], [205.98], [205.96]])

    def test_the_corner_up_at_the_deck_may_be_the_decks_too(self):
        # (the corner 0.35 m on lies up already, on a line of the deck; the far side runs on down there)
        xy = [(0, 0), (6, 0), (6, 3), (6, 18), (0, 18)]
        got = dtm.deck_ends(xy, [[182.1], [185.6], [185.55], [181.9], [181.8]], [{185.6}, {185.62}, {185.6}, set(), set()])
        self.assertEqual(got, [[185.6], [185.6], [185.55], [181.9], [181.8]])

    def test_a_corner_of_the_ground_under_the_deck_stays_down(self):
        # (the same heights as Pod Jezerkou's, the outline's own side under the deck)
        low = [[202.57], [202.55], [205.97], [205.98], [205.96]]
        got = dtm.deck_ends(self.XY, low, [{206.05}, {206.05, 205.77}, set(), set(), set()], under=[True, True, False, False, False])
        self.assertEqual(got, low)

    def test_it_goes_on_along_the_deck_from_corner_to_corner(self):
        # (Krejcarek: the trams' ground beside 34 m of wall up to the bridge, its one corner up at the far end)
        xy = [(0, 0), (0, 15), (0, 30), (0, 45), (6, 45), (6, 0)]
        got = dtm.deck_ends(xy, [[208.1], [202.4], [201.8], [200.7], [], [207.9]], [set(), {208.8}, {209.5}, {210.3}, set(), set()])
        self.assertEqual(got, [[208.1], [208.8], [209.5], [210.3], [], [207.9]])

    def test_a_corner_between_two_up_at_the_deck_goes_up_with_them(self):
        # (the wall's foot 1 m beside the deck's corner: no line of the deck there)
        xy = [(0, 0), (1, 0), (6, 0), (6, 9), (0, 9)]
        got = dtm.deck_ends(xy, [[202.6], [202.6], [205.9], [205.9], [205.9]], [{205.9}, set(), set(), set(), set()])
        self.assertEqual(got, [[205.9], [205.9], [205.9], [205.9], [205.9]])

    def test_a_long_stretch_down_between_them_stays(self):
        xy = [(0, 0), (9, 0), (18, 0), (18, 9), (0, 9)]
        low = [[202.6], [202.6], [205.9], [205.9], [205.9]]
        got = dtm.deck_ends(xy, low, [{205.9}, set(), set(), set(), set()])
        self.assertEqual(got[1], [202.6])

    def test_a_road_under_the_deck_stays_down(self):
        # (Divadelni, #446: its own corners lie down on the floor)
        cands = [[187.7], [187.7], [187.6], [187.8], [187.7]]
        self.assertEqual(dtm.deck_ends(self.XY, cands, [{193.2}, {193.2}, set(), set(), set()]), cands)

    def test_neither_a_kerb_nor_a_deck_at_another_height_nor_a_far_corner_moves_one(self):
        own = [[205.0], [205.9], [205.9], [205.9], [205.9]]    # (0.9 m: a step)
        self.assertEqual(dtm.deck_ends(self.XY, own, [{206.0}, set(), set(), set(), set()]), own)
        own = [[202.5], [205.9], [205.9], [205.9], [205.9]]    # (the deck 4 m over the outline: another storey)
        self.assertEqual(dtm.deck_ends(self.XY, own, [{210.0}, set(), set(), set(), set()]), own)
        far = [(x * 10, y * 10) for x, y in self.XY]           # (its next corner 60 m and 30 m off)
        self.assertEqual(dtm.deck_ends(far, own, [{206.0}, set(), set(), set(), set()]), own)

    def test_a_corner_the_surface_model_sees_down_stays_down(self):
        # (nothing stands at the road's two corners under Liben's bridge; those past them are not reached over them)
        low = [[186.6], [186.7], [191.7], [191.8], [186.8], [186.7]]
        xy = [(0, 0), (6, 0), (6, 9), (3, 9), (0, 9), (0, 4)]
        deck = [{191.9}, {191.8}, set(), set(), {191.8}, {191.9}]
        self.assertEqual(dtm.deck_ends(xy, low, deck), [[191.9], [191.8], [191.7], [191.8], [191.8], [191.9]])
        foot = dtm.seen_low(low, [191.9, 186.4, 191.7, 191.8, 187.1, 199.0])
        self.assertEqual(foot, [False, True, True, True, True, False])
        self.assertEqual(dtm.deck_ends(xy, low, deck, foot=foot), low)
        # (no height of the surface model: the outline alone decides; a corner with no height has none to keep)
        self.assertEqual(dtm.seen_low([[186.6], []], [float("nan"), 186.0]), [False, False])
        # (a corner up on the deck's line, seen there, is at no foot: the way on past it stays open)
        up = [[202.6], [205.2], [206.1], [205.9], [205.9]]
        got = dtm.deck_ends([(0, 0), (0, 5), (0, 10), (4, 10), (4, 0)], up, [{206.6}, {205.2}, set(), set(), set()],
                            foot=[False, True, True, True, True])
        self.assertEqual(got[0], [206.6])
        # (and one seen down between two up there is no step off the deck's line)
        xy, cands = [(0, 0), (1, 0), (6, 0), (6, 9), (0, 9)], [[202.6], [202.6], [205.9], [205.9], [205.9]]
        got = dtm.deck_ends(xy, cands, [{205.9}, set(), set(), set(), set()], foot=[False, True, False, False, False])
        self.assertEqual(got, [[205.9], [202.6], [205.9], [205.9], [205.9]])

    def test_a_corner_with_no_height_stays_without_one(self):
        own = [[], [205.9], [205.9], [], [205.9]]
        self.assertEqual(dtm.deck_ends(self.XY, own, [{206.0}, set(), set(), {206.0}, set()]), own)

    def test_a_corner_whose_own_ground_comes_up_to_the_deck_goes_up(self):
        # (the road over Rokytka by Divadlo pod Palmovkou: all its corners at the abutment's foot, none up beside them)
        low = [[184.2], [184.1], [187.0], [187.1], [187.0]]
        got = dtm.deck_ends([(0, 0), (8, 0), (8, 90), (4, 95), (0, 90)], low, [{187.2}, {187.3}, set(), set(), set()],
                            land=[187.2, None, None, None, None])
        self.assertEqual(got[0], [187.2])
        self.assertEqual(got[1], [187.3])   # (and the next along the deck from it, at the deck's own height there)


    def test_a_corner_that_would_stand_alone_stays(self):
        # (a sidewalk along the quay, one corner of it on the deck's line 6 m up, (-651, 368))
        low = [[187.0], [185.8], [185.9], [187.0], [187.0]]
        got = dtm.deck_ends([(0, 0), (21, 0), (21, 4), (0, 4), (0, 0.7)], low, [{193.0}, set(), set(), set(), set()],
                            land=[193.0, None, None, None, None])
        self.assertEqual(got, low)

    def test_the_long_side_of_a_strip_down_under_the_decks_edge_stays(self):
        # (Kotorska: a walk 1.5 m wide beside the trams' cutting, its side under the road over it 5.4 m up, (767, -3770))
        xy = [(0, 0), (12, 0), (24, 0), (36, 0), (36.5, 1.5), (18, 1.5), (-3, 1.5)]
        low = [[251.9], [251.8], [251.9], [251.9], [251.7], [251.8], [251.8]]
        deck = [{257.2}, {257.1}, {257.3}, {257.4}, set(), set(), set()]
        self.assertEqual(dtm.deck_ends(xy, low, deck, land=[257.2, None, None, None, None, None, None]), low)
        self.assertEqual(dtm.steep_runs(xy, low, [[257.2], [257.1], [257.3], [257.4], [251.7], [251.8], [251.8]]), [[0, 1, 2, 3]])
        # (a street that comes up to the deck at its end keeps its corners there: its own ground is up beside them)
        up = [[257.2], [257.1], [257.3], [257.4], [257.0], [256.9], [257.0]]
        self.assertEqual(dtm.steep_runs(xy, low, up), [])
        # (and a ramp 1:10 down from the deck along the outline is no fall)
        ramp = [(0, 0), (12, 0), (24, 0), (36, 0), (36, 30), (0, 30)]
        self.assertEqual(dtm.steep_runs(ramp, [[254.0], [254.0], [254.0], [254.0], [254.0], [254.0]],
                                        [[257.0], [257.0], [257.0], [257.0], [254.0], [254.0]]), [])


class Landing(unittest.TestCase):
    """dtm.landing: the deck's height that a street's own ground comes up to (#733)."""

    def setUp(self):
        import shapely
        self.street, self.near = shapely.box(0, 0, 8, 60), shapely.box(-5, -20, 13, 2)   # (the deck south of y = 0)

    def test_the_ground_comes_up_to_the_deck_past_the_rasters_slope(self):
        ground = lambda x, y: np.where(np.asarray(y) < 5, 184.0, 187.1)  # noqa: E731
        self.assertEqual(dtm.landing((0, 0), [187.2, 190.4], self.street, self.near, ground), 187.2)

    def test_a_street_passing_under_stays(self):
        self.assertIsNone(dtm.landing((0, 0), [187.2], self.street, self.near, lambda x, y: np.full(len(x), 182.0)))
        # (nor one the raster has no ground of, nor a corner with no height of the deck)
        self.assertIsNone(dtm.landing((0, 0), [187.2], self.street, self.near, lambda x, y: np.full(len(x), np.nan)))
        self.assertIsNone(dtm.landing((0, 0), [], self.street, self.near, lambda x, y: np.full(len(x), 187.2)))


class MeetDecks(unittest.TestCase):
    """dtm.meet_decks: a street's corners on a deck as built (#733): the ramp onto the Wilsonova viaduct by Florenc, whose
    joint has the heights of the street under it in the survey."""

    def test_the_ramps_corners_go_up_to_the_deck(self):
        ramp = {"c": "road", "l": 0, "r": [[0, 0, 187.4], [4, 0, 186.1], [8, 0, 186.2], [8, 60, 192.6], [0, 60, 192.6]]}
        under = {"c": "road", "l": 0, "r": [[-9, -20, 186.0], [0, -20, 186.0], [0, 0, 186.1], [-9, 0, 186.1]]}
        deck = {"c": "road", "l": 1, "r": [[-9, -20, 191.0], [8, -20, 191.0], [8, 0, 192.1], [0, 0, 192.0], [-9, 0, 192.0]]}
        ground = lambda x, y: np.where(np.asarray(y) < 0, 186.0, np.minimum(192.5, 187.0 + np.asarray(y)))  # noqa: E731
        areas = [ramp, under, deck]
        self.assertEqual(dtm.meet_decks(areas, ground), {"corners": 3, "areas": 1})
        # (its middle corner lies on the deck's side between two of the deck's)
        self.assertEqual([q[2] for q in ramp["r"]], [192.0, 192.05, 192.1, 192.6, 192.6])
        self.assertEqual([q[2] for q in under["r"]], [186.0, 186.0, 186.1, 186.1])
        # (and where the surface model sees the ground down there, it stays)
        ramp["r"][0][2], ramp["r"][1][2], ramp["r"][2][2] = 187.4, 186.1, 186.2
        self.assertEqual(dtm.meet_decks(areas, ground, lambda x, y: np.full(len(x), 187.0))["corners"], 0)

    def test_a_smaller_step_takes_the_surface_models_word(self):
        # (the square by Divadlo pod Palmovkou: one corner 1.44 m under the deck beside it, (3852, 1662))
        deck = {"c": "paved", "l": 1, "r": [[0, 0, 186.71], [34, 0, 186.82], [34, -3, 186.8], [0, -3, 186.7]]}
        ground = lambda x, y: np.full(len(x), 186.7)  # noqa: E731
        for seen, corners, z in ((186.9, 1, 186.71), (185.9, 0, 185.27)):
            square = {"c": "paved", "l": 0, "r": [[0, 0, 185.27], [34, 0, 186.82], [34, 20, 186.8], [0, 20, 186.6]]}
            got = dtm.meet_decks([square, deck], ground, lambda x, y, seen=seen: np.full(len(x), seen))
            self.assertEqual((got["corners"], square["r"][0][2]), (corners, z))

    def test_a_road_that_ends_at_the_joint_before_its_deck(self):
        # (Krejcárek's road, 1 m before the deck's end: no corner of it on the deck's line, (3926, 670))
        deck = {"c": "road", "l": 1, "r": [[0, -1, 219.2], [10, -1, 219.1], [10, -40, 221.0], [0, -40, 221.1]]}
        ground = lambda x, y: np.where(np.asarray(y) < 8, 205.0 + np.asarray(y) * 1.6, 218.6)  # noqa: E731
        for seen, corners, z in ((219.0, 2, 219.2), (207.0, 0, 206.5)):
            road = {"c": "road", "l": 0, "r": [[0, 0, 206.5], [10, 0, 204.3], [10, 40, 217.0], [0, 40, 217.2]]}
            got = dtm.meet_decks([road, deck], ground, lambda x, y, seen=seen: np.full(len(x), seen))
            self.assertEqual((got["corners"], road["r"][0][2]), (corners, z))
        # (the strip beside it shares its kerb, and goes up with it; one 14 m under the road at that point does not)
        road = {"c": "road", "l": 0, "r": [[0, 0, 206.5], [10, 0, 204.3], [10, 40, 217.0], [0, 40, 217.2]]}
        strip = {"c": "sidewalk", "l": 0, "r": [[-1.2, 0, 206.6], [0, 0, 206.6], [0, 40, 218.3], [-1.2, 40, 218.3]]}
        low = {"c": "sidewalk", "l": 0, "r": [[0, 0, 192.0], [-1, -30, 192.0], [-9, 0, 192.0]]}
        dtm.meet_decks([road, strip, low, deck], ground, lambda x, y: np.full(len(x), 219.0))
        self.assertEqual([q[2] for q in strip["r"]], [206.6, 219.3, 218.3, 218.3])
        self.assertEqual([q[2] for q in low["r"]], [192.0, 192.0, 192.0])
        # (a street beside a viaduct, its ground never at the deck's height, stays whatever stands over it)
        road = {"c": "road", "l": 0, "r": [[0, 0, 206.5], [10, 0, 204.3], [10, 40, 205.0], [0, 40, 205.2]]}
        self.assertEqual(dtm.meet_decks([road, deck], lambda x, y: np.full(len(x), 205.0),
                                        lambda x, y: np.full(len(x), 219.0))["corners"], 0)

    def test_the_side_of_a_strip_under_a_decks_edge_comes_back_down_after_every_pass(self):
        # (Vltavska's island under the bridge's edge went up a few corners a pass, each pass's run joined to the last's,
        # (1330, 1168)): whatever the passes did, a run that falls off steeply at both ends against the heights the
        # outline had is put back. Here the passes take up every corner they are asked to.
        from unittest import mock
        deck = {"c": "road", "l": 1, "r": [[0, 0, 193.0], [12, 0, 193.1], [12, -20, 193.2], [0, -20, 193.3]]}
        strip = {"c": "island", "l": 0, "r": [[-2, 0, 188.2], [0, 0, 188.2], [6, 0, 188.3], [12, 0, 188.2],
                                              [14, 0, 188.3], [14, 1.5, 188.3], [-2, 1.5, 188.2]]}
        up = lambda xy, cands, deck, **k: [[k["land"][i]] if k["land"][i] is not None else c  # noqa: E731
                                           for i, c in enumerate(cands)]
        with mock.patch.object(dtm, "deck_ends", up), mock.patch.object(dtm, "landing", lambda p, zs, *a: zs[0]):
            got = dtm.meet_decks([strip, deck], lambda x, y: np.full(len(x), 188.2))
        self.assertEqual(got["corners"], 0)
        self.assertEqual([q[2] for q in strip["r"]], [188.2, 188.2, 188.3, 188.2, 188.3, 188.3, 188.2])
        # (and with the deck's edge across the strip's end instead, the end up at the deck stays up)
        strip = {"c": "island", "l": 0, "r": [[0, 0, 188.2], [12, 0, 188.3], [12, 30, 192.9], [0, 30, 193.0]]}
        with mock.patch.object(dtm, "deck_ends", up), mock.patch.object(dtm, "landing", lambda p, zs, *a: zs[0]):
            got = dtm.meet_decks([strip, deck], lambda x, y: np.full(len(x), 188.2))
        self.assertEqual([q[2] for q in strip["r"]], [193.0, 193.1, 192.9, 193.0])


class Streams(unittest.TestCase):
    """dtm.streams_under: a stream's pieces under a deck (#733)."""

    @staticmethod
    def box(c, level, x0, x1, z, y0=0.0, y1=6.0):
        return {"c": c, "l": level, "r": [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]}

    def test_a_piece_under_a_deck_takes_the_open_streams_level(self):
        areas = [self.box("water", 0, 0, 20, 203.0), self.box("water", 0, 20, 24, 206.0), self.box("water", 0, 24, 30, 206.1),
                 self.box("water", 0, 30, 50, 202.0), self.box("road", 1, 19.9, 30.1, 206.0, -3, 9)]
        got = dtm.streams_under(areas)
        self.assertEqual((got["pieces"], got["lowered"], got["joins_none"]), (2, 2, 0))
        z = [a["r"][0][2] for a in areas]
        self.assertTrue(202.0 < z[2] < z[1] < 203.0, z)
        self.assertEqual((z[0], z[3], z[4]), (203.0, 202.0, 206.0))

    def test_a_pool_on_the_deck_and_a_piece_at_its_own_level_stay(self):
        areas = [self.box("water", 0, 0, 5, 187.0), self.box("deck", 1, -2, 8, 187.2, -3, 9),
                 self.box("water", 0, 40, 60, 182.0), self.box("water", 0, 60, 66, 182.1), self.box("road", 1, 59, 67, 188.0, -3, 9)]
        before = json.dumps(areas)
        got = dtm.streams_under(areas)
        self.assertEqual((got["pieces"], got["lowered"], got["joins_none"]), (2, 0, 1))
        self.assertEqual(json.dumps(areas), before)

    def test_a_piece_half_open_stays(self):
        areas = [self.box("water", 0, 0, 20, 203.0), self.box("water", 0, 20, 30, 206.0), self.box("road", 1, 20, 25, 206.0, -3, 9)]
        self.assertEqual(dtm.streams_under(areas)["pieces"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
