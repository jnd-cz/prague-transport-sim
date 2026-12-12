# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_file.py: a tile's file (the header, the payload 8-byte aligned) and data/'s folder of them in the manifest."""
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import snapshot  # noqa: E402
import tile_file  # noqa: E402


class File(unittest.TestCase):
    def test_a_header_and_its_payload_come_back_the_payload_aligned(self):
        for n in range(0, 20):   # (every header length: the padding takes the payload to a multiple of 8)
            head = {"tile": "e-1474_n-2096", "layer": "ground", "x": "ž" * n}
            blob = tile_file.pack(head, b"\x01\x02\x03")
            self.assertEqual((len(blob) - 3) % 8, 0)
            self.assertEqual(tile_file.unpack(blob), (head, b"\x01\x02\x03"))

    def test_another_file_or_version_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not a tile's file"):
            tile_file.unpack(b"PK\x03\x04" + bytes(20))
        blob = bytearray(tile_file.pack({}, b""))
        blob[4] = 9
        with self.assertRaisesRegex(ValueError, "version 9"):
            tile_file.unpack(bytes(blob))

    def test_a_files_name_and_digest(self):
        self.assertEqual(tile_file.name_of("e-3_n-5", "ground"), "e-3_n-5.ground.bin")
        self.assertEqual(tile_file.digest(b"a"), "ca978112ca1bbdca")


MARK = 10 ** 9   # ns: a file time no build writes


def layer(name, n):
    """A layer's file of n payload bytes."""
    return tile_file.pack({"tile": "t", "layer": name, "graph": "g1"}, bytes([len(name)]) * n)


class Objects(unittest.TestCase):
    """A tile's objects file (#1149): every layer but the ground in one file, each read alone."""

    def index(self, root, tiles):
        """An index of `tiles` {tile: {layer: bytes}}, the layers' files in the build's folder."""
        rows = []
        for name, layers in tiles.items():
            row = {"name": name, "ground": {"bytes": 9, "digest": "x"}}
            for k, b in layers.items():
                row[k] = tile_file.put(name, k, b, root) | {"count": 1}
            rows.append(row)
        return {"graph": "g1", "tiles": rows}

    def test_each_layer_starts_at_a_multiple_of_8_and_comes_back_as_it_was(self):
        blobs = [(k, layer(k, n)) for k, n in (("buildings", 3), ("tracks", 0), ("zebras", 13))]
        blob = tile_file.objects_file("e1_n2", "g1", blobs)
        head, payload = tile_file.unpack(blob)
        self.assertEqual((head["tile"], head["layer"], head["graph"]), ("e1_n2", "objects", "g1"))
        self.assertEqual([s[0] for s in head["sections"]], ["buildings", "tracks", "zebras"])
        at = len(blob) - len(payload)
        for (k, b), (_, off, n) in zip(blobs, head["sections"]):
            self.assertEqual(((at + off) % 8, n), (0, len(b)))
            self.assertEqual(blob[at + off:at + off + n], b)
        self.assertEqual(tile_file.sections(blob), dict(blobs))

    def test_the_layers_are_packed_in_the_files_order_a_new_one_after_them(self):
        e = {"name": "t", "box": [0, 0, 1, 1], "ground": {"bytes": 1, "digest": "g"}, "objects": {"bytes": 1, "digest": "o"},
             "zebras": {"digest": "z"}, "network": {"digest": "n"}, "buildings": {"digest": "b"}, "tracks": {"digest": "t"}}
        self.assertEqual(tile_file.object_layers(e), ["buildings", "tracks", "zebras", "network"])

    def test_two_files_a_tile_and_the_index_says_which(self):
        with tempfile.TemporaryDirectory() as root:
            index = self.index(root, {"a": {"buildings": layer("buildings", 5), "zebras": layer("zebras", 8)}, "b": {}})
            res = tile_file.pack_objects(index, root)
            self.assertEqual((res["tiles"], res["written"]), (1, 1))
            self.assertEqual(os.listdir(os.path.join(root, "data", "tiles")), ["a.objects.bin"])
            a, b = index["tiles"]
            self.assertNotIn("objects", b)                      # (a tile of the ground alone: one file)
            with open(tile_file.path("a", "objects", root), "rb") as f:
                blob = f.read()
            self.assertEqual(a["objects"], {"bytes": len(blob), "digest": tile_file.digest(blob)})
            # (a layer read alone, from what is published)
            self.assertEqual(tile_file.blob("a", "zebras", root), layer("zebras", 8))
            self.assertEqual(tile_file.read("a", "zebras", root), tile_file.unpack(layer("zebras", 8)))
            self.assertIsNone(tile_file.read("a", "tracks", root))
            self.assertIsNone(tile_file.read("b", "zebras", root))

    def test_a_changed_layer_rewrites_only_its_tiles(self):
        with tempfile.TemporaryDirectory() as root:
            index = self.index(root, {t: {"buildings": layer("buildings", 5), "zebras": layer("zebras", 8)} for t in "abc"})
            tile_file.pack_objects(index, root)
            was = [t["objects"]["digest"] for t in index["tiles"]]
            os.utime(tile_file.path("a", "objects", root), ns=(MARK, MARK))   # (a mark: a file written again loses it)
            os.utime(tile_file.path("c", "objects", root), ns=(MARK, MARK))
            index["tiles"][1]["zebras"] = tile_file.put("b", "zebras", layer("zebras", 16), root) | {"count": 2}
            res = tile_file.pack_objects(index, root)
            self.assertEqual(res["written"], 1)
            self.assertEqual([os.stat(tile_file.path(t, "objects", root)).st_mtime_ns for t in "ac"], [MARK, MARK])
            self.assertEqual([t["objects"]["digest"] == d for t, d in zip(index["tiles"], was)], [True, False, True])
            # (a tile that lost its last layer loses its file)
            del index["tiles"][2]["buildings"], index["tiles"][2]["zebras"]
            res = tile_file.pack_objects(index, root)
            self.assertEqual((res["written"], res["removed"]), (0, 1))
            self.assertNotIn("objects", index["tiles"][2])
            self.assertEqual(sorted(os.listdir(os.path.join(root, "data", "tiles"))), ["a.objects.bin", "b.objects.bin"])

    def test_a_layer_not_built_here_is_taken_from_the_objects_file(self):
        with tempfile.TemporaryDirectory() as root:
            index = self.index(root, {"a": {"buildings": layer("buildings", 5), "zebras": layer("zebras", 8)}})
            tile_file.pack_objects(index, root)
            # (a checkout that fetched the data: no build's folder; then one layer built)
            for f in os.listdir(tile_file.layers_dir(root)):
                os.remove(os.path.join(tile_file.layers_dir(root), f))
            index["tiles"][0]["zebras"] = tile_file.put("a", "zebras", layer("zebras", 24), root) | {"count": 3}
            self.assertEqual(tile_file.pack_objects(index, root)["written"], 1)
            self.assertEqual(tile_file.blob("a", "buildings", root), layer("buildings", 5))
            self.assertEqual(tile_file.blob("a", "zebras", root), layer("zebras", 24))
            # (a build's file that is not the index's: an earlier build's, not packed)
            tile_file.put("a", "buildings", layer("buildings", 99), root)
            self.assertEqual(tile_file.pack_objects(index, root)["written"], 0)
            # (an entry whose layer is nowhere: said, nothing packed in its place)
            index["tiles"][0]["tracks"] = {"bytes": 1, "digest": "0" * 16}
            with self.assertRaisesRegex(ValueError, "tile a: its tracks layer"):
                tile_file.pack_objects(index, root)

    def test_data_of_a_file_per_layer_is_packed_and_the_layers_files_removed(self):
        with tempfile.TemporaryDirectory() as root:
            d = os.path.join(root, "data", "tiles")
            os.makedirs(d)
            rows = []
            for t in "ab":
                row = {"name": t, "ground": {"bytes": 3, "digest": "x"}}
                for k in ("ground", "buildings", "features"):
                    with open(os.path.join(d, f"{t}.{k}.bin"), "wb") as f:
                        f.write(layer(k, 4))
                    if k != "ground":
                        row[k] = {"bytes": len(layer(k, 4)), "digest": tile_file.digest(layer(k, 4)), "count": 1}
                rows.append(row)
            for f in ("far.bin", "landmarks.bin"):   # (the city's own files stay)
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(b"x")
            index = {"graph": "g1", "tiles": rows}
            res = tile_file.pack_objects(index, root)
            self.assertEqual((res["written"], res["layer files removed"]), (2, 4))
            self.assertEqual(sorted(os.listdir(d)), ["a.ground.bin", "a.objects.bin", "b.ground.bin", "b.objects.bin", "far.bin", "landmarks.bin"])
            self.assertEqual(tile_file.blob("b", "features", root), layer("features", 4))


    def test_the_objects_file_as_it_stands_is_not_read_where_the_build_has_every_layer(self):
        # (a layer's step in a rebuild is keyed by what it reads: the objects files the last run's later steps left are
        # none of its inputs, #1243)
        with tempfile.TemporaryDirectory() as root:
            index = self.index(root, {"a": {"buildings": layer("buildings", 5), "zebras": layer("zebras", 8)}})
            tile_file.pack_objects(index, root)
            read, real = [], tile_file._bytes
            seen = lambda p: read.append(os.path.basename(p)) or real(p)  # noqa: E731
            with unittest.mock.patch.object(tile_file, "_bytes", seen):
                self.assertEqual(tile_file.pack_objects(index, root)["written"], 0)
                del index["tiles"][0]["objects"]   # (an index of the ground and the layers alone: written, not compared)
                self.assertEqual(tile_file.pack_objects(index, root)["written"], 1)
            self.assertNotIn("a.objects.bin", read)


    def test_prune_removes_a_layers_old_files_by_name_and_lists_no_folder(self):
        # (the folder's listing holds the other layers' files: no input of a layer's step, #1243)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            with open(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as f:
                f.write('{"tiles": [{"name": "a"}, {"name": "b"}]}')
            for name, k in (("a", "zebras"), ("b", "zebras"), ("b", "tracks")):
                tile_file.put(name, k, layer(k, 3), root)
            with unittest.mock.patch.object(tile_file.os, "listdir", side_effect=AssertionError("listed")):
                tile_file.prune(("zebras",), {"a.zebras.bin"}, root)
            self.assertEqual(sorted(os.listdir(tile_file.layers_dir(root))), ["a.zebras.bin", "b.tracks.bin"])


class GroundOnly(unittest.TestCase):
    """The index as the tiles' ground left it, where a rebuild starts the layers' steps (#1243)."""

    def test_the_layers_their_fields_and_their_provenance_are_dropped(self):
        index = {"version": 1, "graph": "g1", "far": {"bytes": 1},
                 "layers": {"ground": {"classes": ["grass"]}, "buildings": {"q": 0.01}, "zebras": {"over": 0.01}},
                 "tiles": [{"name": "a", "box": [0, 0, 1, 1], "ground": {"bytes": 9, "digest": "g"},
                            "buildings": {"bytes": 2, "digest": "b", "count": 1}, "objects": {"bytes": 3, "digest": "o"}},
                           {"name": "b", "buildings": {"bytes": 2, "digest": "c", "count": 1}}],   # (no ground: out)
                 "provenance": {"lists": {"ground": {"tool": "city_ground.py", "levels": ["ipr-dtm"], "count": [9]},
                                          "buildings": {"tool": "tile_objects.py", "levels": ["lod2"], "count": [1]}},
                                "sources": {"ipr-dtm": {}, "lod2": {}},
                                "facts": {"deckPoints": {"tool": "tile_features.py", "facts": []}}},
                 "attribution": "x"}
        out = tile_file.ground_only(index)
        self.assertEqual(out["tiles"], [{"name": "a", "box": [0, 0, 1, 1], "ground": {"bytes": 9, "digest": "g"}}])
        self.assertEqual(out["layers"], {"ground": {"classes": ["grass"]}})
        self.assertEqual(list(out["provenance"]["lists"]), ["ground"])
        self.assertEqual(list(out["provenance"]["sources"]), ["ipr-dtm"])
        self.assertNotIn("facts", out["provenance"])
        self.assertEqual((out["version"], out["graph"], out["far"]), (1, "g1", {"bytes": 1}))
        self.assertEqual(list(out), list(index))   # (the keys in their order: the file comes out the same)
        self.assertIn("buildings", index["tiles"][0])   # (the index given is not changed)


class Manifest(unittest.TestCase):
    def test_the_tiles_folder_is_listed_by_its_files(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "tiles"))
            for f in ("line9.json", "MANIFEST.json", "truth.json", "tiles/e-3_n-5.ground.bin"):
                with open(os.path.join(d, f), "w", encoding="utf-8") as fh:
                    fh.write("x")
            os.makedirs(os.path.join(d, "other"))   # (a folder that is not one of DATA_DIRS: not built data)
            self.assertEqual(snapshot.data_names(d), ["line9.json", "tiles/e-3_n-5.ground.bin"])


if __name__ == "__main__":
    unittest.main()
