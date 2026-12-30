# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the local vehicle study's metres, geometry, paint and self-contained textures (#864)."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_dist  # noqa: E402
import rtr_models as rtr  # noqa: E402


class ReviewModels(unittest.TestCase):
    def test_local(self):
        self.assertFalse(any(f.startswith("tools/rtr") for f in make_dist.files()))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "col-cars_pack02.zip").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "differs"):
                rtr.read_pack(Path(d), "col-cars_pack02")

    @unittest.skipUnless(any(rtr.OUT.glob("*.glb")), "optional local conversion absent (tools/rtr/README.md)")
    def test_fleet(self):
        expected = rtr.ROAD + rtr.BUS + rtr.RED + rtr.BLUE
        self.assertEqual({p.stem for p in rtr.OUT.glob("*.glb")}, {m[0] for m in expected})
        for key, _, length, _, paint in expected:
            with self.subTest(model=key):
                data = (rtr.OUT / (key + ".glb")).read_bytes()
                magic, version, size, n, kind = struct.unpack_from("<4sIII4s", data)
                self.assertEqual((magic, version, size, kind), (b"glTF", 2, len(data), b"JSON"))
                doc, binary = json.loads(data[20:20+n]), data[28+n:]
                self.assertIn("Karel", doc["asset"]["copyright"])
                self.assertEqual(doc["buffers"], [{"byteLength": len(binary)}])

                def read(view, doc=doc, binary=binary):
                    v = doc["bufferViews"][view]
                    start = v["byteOffset"]
                    return binary[start:start + v["byteLength"]]

                self.assertTrue(doc["images"])
                for image in doc["images"]:
                    self.assertTrue(read(image["bufferView"]).startswith(b"\x89PNG\r\n\x1a\n"))
                primitives = doc["meshes"][0]["primitives"]
                self.assertEqual(sum(m["name"] == "paint" for m in doc["materials"]), int(bool(paint)))
                acc = doc["accessors"]
                positions = acc[primitives[0]["attributes"]["POSITION"]]
                xyz = list(struct.iter_unpack("<fff", read(positions["bufferView"])))
                x, y, z = zip(*xyz)
                self.assertAlmostEqual(min(x), -length / 2, places=5)
                self.assertAlmostEqual(max(x), length / 2, places=5)
                self.assertAlmostEqual(min(y), 0)
                self.assertAlmostEqual(min(z), -max(z), places=5)
                self.assertTrue(1.3 < max(y) < 4.5)
                for prim in primitives:
                    index = acc[prim["indices"]]
                    self.assertEqual(index["count"] % 3, 0)
                    self.assertLess(max(struct.iter_unpack("<H", read(index["bufferView"])))[0], len(xyz))


if __name__ == "__main__":
    unittest.main()
