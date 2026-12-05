# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ipr_dsm.py on a made-up file laid out as IPR's: a BigTIFF of float32 cells, uncompressed, in tiles that pad the
image, its corner at whole metres, NaN as no-data."""
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ipr_dsm  # noqa: E402

E0, N0 = -742810.0, -1043020.0   # (the top-left corner, as the file's tie point: PixelIsArea)


def bigtiff(path, a, tile=16, crs="S-JTSK / Krovak East North + Baltic 1977 height|", compression=1):
    """A little-endian BigTIFF of `a` (rows x columns float32) in tile x tile tiles, NaN padding past the image."""
    h, w = a.shape
    nty, ntx = -(-h // tile), -(-w // tile)
    pad = np.full((nty * tile, ntx * tile), np.nan, "<f4")
    pad[:h, :w] = a
    tiles = [pad[ty * tile:(ty + 1) * tile, tx * tile:(tx + 1) * tile].tobytes() for ty in range(nty) for tx in range(ntx)]
    asc = crs.encode("latin-1") + b"\0"
    geokeys = struct.pack("<16H", 1, 1, 0, 3, 1025, 0, 1, 1, 1026, 34737, len(asc), 0, 3076, 0, 1, 9001)
    extra = {33550: (12, 3, struct.pack("<3d", 1.0, 1.0, 0.0)), 33922: (12, 6, struct.pack("<6d", 0, 0, 0, E0, N0, 0)),
             34735: (3, 16, geokeys), 34737: (2, len(asc), asc)}
    data = b"".join(tiles)
    head = 16
    offs = [head + sum(len(t) for t in tiles[:k]) for k in range(len(tiles))]
    blobs = {324: (16, len(tiles), struct.pack(f"<{len(tiles)}Q", *offs)),
             325: (4, len(tiles), struct.pack(f"<{len(tiles)}I", *[len(t) for t in tiles]))} | extra
    entries = {256: (3, 1, w), 257: (3, 1, h), 258: (3, 1, 32), 259: (3, 1, compression), 262: (3, 1, 1), 277: (3, 1, 1),
               284: (3, 1, 1), 322: (3, 1, tile), 323: (3, 1, tile), 339: (3, 1, 3)}
    pos = head + len(data)
    out_blobs = b""
    ifd = []
    for tag in sorted(set(entries) | set(blobs)):
        if tag in entries:
            typ, n, v = entries[tag]
            ifd.append(struct.pack("<HHQ", tag, typ, n) + struct.pack("<H", v).ljust(8, b"\0"))
            continue
        typ, n, raw = blobs[tag]
        if len(raw) <= 8:
            ifd.append(struct.pack("<HHQ", tag, typ, n) + raw.ljust(8, b"\0"))
        else:
            ifd.append(struct.pack("<HHQ", tag, typ, n) + struct.pack("<Q", pos + len(out_blobs)))
            out_blobs += raw
    ifd_at = pos + len(out_blobs)
    with open(path, "wb") as f:
        f.write(b"II+\0" + struct.pack("<HHQ", 8, 0, ifd_at) + data + out_blobs)
        f.write(struct.pack("<Q", len(ifd)) + b"".join(ifd) + struct.pack("<Q", 0))


class Reader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "dsm.tif")
        # (a plane rising 0.1 m a cell eastwards from 200 m, 20 rows x 37 columns: three tiles across, two down)
        self.a = (200.0 + 0.1 * np.arange(37)[None, :] + np.zeros((20, 1))).astype("<f4")
        self.a[5, 7] = np.nan      # (no-data)
        self.a[6, 8] = 150.0       # (under the floor: no surface)

    def tearDown(self):
        self.dir.cleanup()

    def test_heights_between_the_cells_centres_on_half_metres(self):
        bigtiff(self.path, self.a)
        r = ipr_dsm.IprDsm(self.path)
        self.assertEqual((r.w, r.h, r.tw, r.th), (37, 20, 16, 16))
        self.assertEqual((r.e0, r.n0), (E0 + 0.5, N0 - 0.5))
        self.assertEqual(r.crs, "S-JTSK / Krovak East North + Baltic 1977 height")
        # (cell (column 20, row 10)'s centre, and a point between two cells' centres along a row: across a tile's edge)
        self.assertAlmostEqual(float(r.sample(E0 + 20.5, N0 - 10.5)), 202.0, places=4)
        self.assertAlmostEqual(float(r.sample(E0 + 16.0, N0 - 10.5)), 201.55, places=4)

    def test_no_data_under_the_floor_and_outside_are_nan(self):
        bigtiff(self.path, self.a)
        r = ipr_dsm.IprDsm(self.path)
        self.assertTrue(np.isnan(r.sample(E0 + 7.5, N0 - 5.5)))        # (the file's NaN)
        self.assertTrue(np.isnan(r.sample(E0 + 8.5, N0 - 6.5)))        # (150 m, under sources.TERRAIN_FLOOR)
        self.assertTrue(np.isnan(r.sample(E0 + 36.9, N0 - 3.5)))       # (between the last column and the padding)
        self.assertTrue(np.isnan(r.sample(E0 - 3.0, N0 - 3.5)))        # (west of the file)

    def test_another_layout_or_system_fails_loudly(self):
        bigtiff(self.path, self.a, compression=5)
        with self.assertRaisesRegex(ValueError, "layout"):
            ipr_dsm.IprDsm(self.path)
        bigtiff(self.path, self.a, crs="WGS 84 / UTM zone 33N|")
        with self.assertRaisesRegex(ValueError, "coordinate system"):
            ipr_dsm.IprDsm(self.path)


if __name__ == "__main__":
    unittest.main()
