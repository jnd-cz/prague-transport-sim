# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tiles' files' benches (#1149): tools/bench/tile_files.py (the files a tile brings, their bytes) and
tools/bench/tile_objects_load.py (a run's reading summed up). python -I tools/test_tile_files.py. No data needed."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import tile_files as tf  # noqa: E402
import tile_objects_load as tl  # noqa: E402


class Files(unittest.TestCase):
    def test_a_tiles_files_by_kind_and_the_citys_own_apart(self):
        self.assertEqual(tf.kinds(["e-1_n2.ground.bin", "e-1_n2.objects.bin", "far.bin", "notes.txt", "a.b.c.bin"]),
                         {"e-1_n2.ground.bin": ("e-1_n2", "ground"), "e-1_n2.objects.bin": ("e-1_n2", "objects"), "far.bin": (None, "far")})

    def test_the_files_a_tile_brings_and_each_kinds_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            for f, n in (("a.ground.bin", 10), ("a.objects.bin", 4), ("b.ground.bin", 6), ("far.bin", 3)):
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(bytes(n))
            m = tf.measure(d, lambda b: b[:len(b) // 2], threads=2)
        self.assertEqual((m["files"], m["tiles"]), (3, 2))
        self.assertEqual(m["per tile"], {"min": 1, "median": 2, "max": 2, "by count": {1: 1, 2: 1}})
        self.assertEqual(m["kinds"], {"ground": {"files": 2, "bytes": 16, "brotli": 8}, "objects": {"files": 1, "bytes": 4, "brotli": 2}})
        self.assertEqual(m["city"], {"far": {"files": 1, "bytes": 3, "brotli": 1}})
        self.assertEqual(sorted(m["digests"]), ["a.ground.bin", "a.objects.bin", "b.ground.bin", "far.bin"])


class Load(unittest.TestCase):
    RUN = {"names": {"1,1": "a", "1,2": "b", "1,3": "c"}, "asked": {"1,1": 100.0, "1,2": 110.0}, "held": {"1,1": 160.0, "1,2": 310.0},
           "files": [["a.ground.bin", 0, 1, 900], ["a.buildings.bin", 100, 120, 50], ["a.trees.bin", 100, 130, 7], ["b.objects.bin", 110, 300, 20]],
           "again": [{"ms": 12.0, "requests": 2, "fetch": 5.0, "meshes": 3}, {"ms": 20.0, "requests": 2, "fetch": 9.0, "meshes": 3}]}

    def test_a_tiles_requests_are_its_files_but_the_ground(self):
        t = tl.per_tile(self.RUN)
        self.assertEqual(sorted(t), ["a", "b"])                   # (c was not asked for)
        self.assertEqual((t["a"]["requests"], t["a"]["bytes"], t["a"]["ms"]), (2, 57, 60.0))
        self.assertEqual((t["b"]["requests"], t["b"]["bytes"], t["b"]["ms"]), (1, 20, 200.0))

    def test_the_medians_over_the_runs(self):
        s = tl.summary([self.RUN, self.RUN], "a")
        self.assertEqual((s["runs"], s["tile loads"], s["tile requests"], s["tile ms"], s["tile fetch ms"], s["tile bytes"]), (2, 4, 2, 16.0, 7.0, 57))
        self.assertEqual((s["tiles"], s["requests"], s["bytes"]), (2, 3, 77))
        self.assertEqual((s["ms a tile, median"], s["ms a tile, longest"], s["ms first asked to all drawn"]), (130.0, 200.0, 210.0))


if __name__ == "__main__":
    unittest.main()
