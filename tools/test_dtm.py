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


if __name__ == "__main__":
    unittest.main(verbosity=2)
