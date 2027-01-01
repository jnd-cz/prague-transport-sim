# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/layer_keys.py: a tile's layers keyed by tile (#1243). python -P -E tools/test_layer_keys.py

The layers' own sources by place (the tiles' ground, the shelters, the survey's buildings, the wire) on made-up files,
the keys kept with the layers' files, and what a run's reads leave out."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer_keys  # noqa: E402
import tile_file  # noqa: E402


def graph():
    """Two edges: one along y = 100 from x 0 to 400 (tile e0_n0 and its neighbours), one far east, x 5,000."""
    return {"build": "g1", "nodes": {"xy": [0, 100, 400, 100, 5000, 100, 5400, 100], "kind": [0, 0, 0, 0]},
            "edges": {"a": [0, 2], "b": [1, 3], "xy": [[0, 100_000, 400_000, 0], [5_000_000, 100_000, 400_000, 0]]}}   # (mm, steps)


class Extra(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="test_layer_keys_")
        self.addCleanup(shutil.rmtree, self.root, True)
        os.makedirs(os.path.join(self.root, "data"))
        self.write("city.graph.json", graph())
        self.index = {"tiles": [{"name": "a", "e": 0, "n": 0, "ground": {"digest": "g0"}},
                                {"name": "b", "e": 10, "n": 0, "ground": {"digest": "g1"}}]}
        self.cells = [(0, 0), (1, 0), (10, 0)]

    def write(self, name, obj):
        with open(os.path.join(self.root, "data", name), "w", encoding="utf-8") as f:
            json.dump(obj, f)

    def digests(self):
        import geo
        out = layer_keys.extras(self.cells, self.index, self.root, reach=50.0)
        return {c: out[geo.tile_name(*c)] for c in self.cells}

    def test_a_tiles_ground_is_in_its_own_key_alone(self):
        before = self.digests()
        self.index["tiles"][0]["ground"]["digest"] = "g0b"
        after = self.digests()
        self.assertNotEqual(before[(0, 0)]["ground tiles"], after[(0, 0)]["ground tiles"])
        self.assertEqual([before[c] == after[c] for c in self.cells[1:]], [True, True])

    def test_a_shelter_and_the_wire_by_their_place(self):
        import geo
        x0 = geo.tile_box(0, 0)[0]
        y0 = geo.tile_box(0, 0)[1]
        feats = lambda x: {"groups": [{"kind": "shelter", "id": ["s1"], "xy": [x, y0 + 100], "mount": "ground",  # noqa: E731
                                        "source": "dtm", "length": [4.0], "width": [2.0], "heading": [0.0], "headingFrom": "dtm"}]}
        wire = lambda x: {"graph": "g1", "unit": 0.001, "h": {"0": [5000, 5000]}, "lifted": [[x, y0 + 100, 1, 2, 3, 0]]}  # noqa: E731
        self.write("city.features.json", feats(x0 + 100))
        self.write("city.wire.json", wire(x0 + 100))
        before = self.digests()
        self.write("city.features.json", feats(x0 + 101))   # (moved by a metre: the tile it stands in, no far one)
        self.write("city.wire.json", wire(x0 + 101))
        after = self.digests()
        for k in ("shelters", "wire"):
            self.assertNotEqual(before[(0, 0)][k], after[(0, 0)][k], k)
            self.assertEqual(before[(10, 0)][k], after[(10, 0)][k], k)


    def test_a_surveyed_building_by_its_place(self):
        import geo
        x0, y0 = geo.tile_box(0, 0)[:2]
        at = lambda x: [("building", 0, [[(x, y0 + 50), (x + 9, y0 + 50), (x + 9, y0 + 59), (x, y0 + 50)]])]  # noqa: E731
        with mock.patch("tile_walls.outlines", return_value=at(x0 + 100)):
            before = self.digests()
        with mock.patch("tile_walls.outlines", return_value=at(x0 + 100.1)):
            after = self.digests()
        self.assertNotEqual(before[(0, 0)]["survey buildings"], after[(0, 0)]["survey buildings"])
        self.assertEqual(before[(10, 0)]["survey buildings"], after[(10, 0)]["survey buildings"])


class Store(unittest.TestCase):
    def test_kept_entry_serializes_in_the_packers_order(self):
        entry = {"bytes": 1, "digest": "one", "count": 2}
        with tempfile.TemporaryDirectory() as d:
            data = {"format": layer_keys.FORMAT, "tiles": {"t": {"entries": {"trees": entry}}}, "reads": {}}
            with open(os.path.join(d, layer_keys.KEYS), "w", encoding="utf-8") as f:
                json.dump(data, f, sort_keys=True)
            kept = layer_keys.Keys("tile_objects", d=d).k["tiles"]["t"]["entries"]["trees"]
            self.assertEqual(json.dumps(kept), json.dumps(entry))

    def test_a_key_changed_and_a_file_not_kept_make_a_tile_stale(self):
        with tempfile.TemporaryDirectory() as d:
            K = layer_keys.Keys("t", d, d)
            blob = tile_file.pack({"tile": "a"}, b"x")
            e = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": 1}
            reads = {"python": sys.version.split()[0], "packages": {}, "modules": {}, "inputs": {}, "listings": {}}
            K.note(["a", "b"], {"a": "k1", "b": "k2"}, {"a": {"a": "1"}, "b": {"b": "2"}}, reads,
                   {"a": {"trees": e}}, {e["digest"]: blob}, {"a": {"bridges": 2}})
            K.save()
            K = layer_keys.Keys("t", d, d)
            self.assertEqual(K.k["tiles"]["a"]["bridges"], 2)
            self.assertEqual(K.blob(e["digest"]), blob)
            self.assertEqual(K.stale({"a": "k1", "b": "k2", "c": "k3"}, {}), {"c": ["not built"]})
            why = K.stale({"a": "k1", "b": "k2b"}, {"a": {"a": "1"}, "b": {"b": "2b", "e1_n0": "3"}})
            self.assertEqual(why, {"b": ["places of b, e1_n0"]})
            os.remove(K.blob_path(e["digest"]))
            self.assertEqual(K.stale({"a": "k1", "b": "k2"}, {}), {"a": ["its files not kept"]})
            # (a blob no tile names is dropped as the keys are written)
            K.note(["a"], {"a": "k1"}, {"a": {}}, reads, {}, {})
            K.put_blob(blob)
            K.save()
            self.assertIsNone(K.blob(e["digest"]))

    def test_the_cache_is_the_machines_where_it_has_one(self):
        old = os.environ.get("TRAMDATA_CACHE")
        try:
            os.environ["TRAMDATA_CACHE"] = os.path.join("C:" if os.name == "nt" else "/", "cache")
            self.assertEqual(layer_keys.cache_dir("tile_objects", "/r"), os.path.join(os.environ["TRAMDATA_CACHE"], "tile-layers", "tile_objects"))
            del os.environ["TRAMDATA_CACHE"]
            self.assertEqual(layer_keys.cache_dir("tile_objects", "/r"), os.path.join("/r", "reports", "layer-keys", "tile_objects"))
        finally:
            if old is not None:
                os.environ["TRAMDATA_CACHE"] = old


class Reads(unittest.TestCase):
    def test_existing_keys_ignore_only_the_output_folder_listing(self):
        record = {"listings": {"data/tiles": "old", "raw/tiles": "survey"}}
        self.assertEqual(layer_keys.layer_inputs(record), {"listings": {"raw/tiles": "survey"}})
        self.assertIn("data/tiles", record["listings"])

    def test_what_is_keyed_by_place_is_no_read(self):
        class Tracer:   # (a stand-in with what tile_keys.reads_of asks of a tracer)
            import threading
            lock = threading.RLock()
            found_sections = {}
            inputs = {"data/tiles.json": "a", "data/tiles/e1_n2.ground.bin": "b", "data/city.features.json": "c",
                      "data/city.wire.json": "d", "raw/ipr-dsm/DSM/x.tif": "e", "snapshots/x.json": "g",
                      "reports/tile-layers/x.trees.bin": "f"}
            lists = {"data/tiles": [], "raw/tiles": []}

            class hashes:
                @staticmethod
                def state(r):
                    return "h"
        r = layer_keys.reads(Tracer(), {"tools/tile_objects.py", "tools/tile_keys.py", "tools/layer_keys.py"}, set())
        self.assertEqual(list(r["inputs"]), ["raw/ipr-dsm/DSM/x.tif"])
        self.assertEqual(list(r["modules"]), ["tools/tile_objects.py"])
        self.assertEqual(list(r["listings"]), ["raw/tiles"])


if __name__ == "__main__":
    unittest.main()
