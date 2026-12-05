# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_file.py: a tile's file (the header, the payload 8-byte aligned) and data/'s folder of them in the manifest."""
import os
import sys
import tempfile
import unittest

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
