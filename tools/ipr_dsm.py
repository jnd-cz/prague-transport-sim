# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR Praha's 1 m surface model: the terrain with what stands on it (buildings, bridge decks, green cover), made by
photogrammetry from aerial images, not lidar (#1052).

Source: "Digitální model povrchu - 1m" (ArcGIS item a6120ef1652e4df2b1202c1a8ad4e0c7 of the account `opendatapraha`,
access code CZ-70883858-D3M_CUR.DSM_1M, licence "CC BY", datový podklad © IPR Praha), one ZIP in the snapshot
(raw/ipr-dsm/DSM.zip, unzipped by fetch into raw/ipr-dsm/DSM/). The catalogue states no cell size, coordinate system,
vertical datum, image date or accuracy; the files do (DATA.md, IPR 1 m surface):

The file: DSM_1m_voda.tif, BigTIFF, 35000 x 26000 float32, uncompressed, tiled 256 x 256, no-data NaN (GDAL_NODATA
tag 42113), GeoKeys "S-JTSK / Krovak East North + Baltic 1977 height", PixelIsArea with the top-left corner at
(-757500, -1034000): the cells' edges lie on whole metres, their centres on half metres (IPR's terrain raster's do not,
tools/ipr_dtm.py, so the two are compared by sampling, never cell by cell). Its 137 x 102 tiles pad the image to 35,072
x 26,112 cells (cells() checks the bounds). Its lineage names the 2026 spring flight (DSM2026, Jaro_DSM); the
statistics in its .aux.xml: 132.0 to 547.7 m over 660,000,000 cells, a height under sources.TERRAIN_FLOOR is no
surface here either.

    python -P -E tools/ipr_dsm.py --fetch      # download the ZIP (1.80 GB), its catalogue record, provenance.json
    python -P -E tools/ipr_dsm.py              # check the file and print a few heights beside the terrain's
"""
import hashlib
import json
import os
import struct
import sys
import time
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from sources import TERRAIN_FLOOR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "raw", "ipr-dsm")
TIF = os.path.join(DIR, "DSM", "DSM_1m_voda.tif")
ITEM = "a6120ef1652e4df2b1202c1a8ad4e0c7"
URLS = {"DSM.zip": f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}/data",
        "item.json": f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}?f=json"}
CRS = "S-JTSK / Krovak East North"  # (the start of the file's GeoAsciiParams: any other system must fail loudly)


class IprDsm:
    """Surface heights at S-JTSK points: bilinear between the four nearest cells, NaN where one is no-data or under
    sources.TERRAIN_FLOOR. Decoded tiles are kept (256 KB each)."""

    def __init__(self, path=TIF):
        if not os.path.exists(path):
            raise SystemExit(f"no {path}: python -I tools/snapshot.py fetch (it unzips raw/ipr-dsm/DSM.zip)")
        self.f = open(path, "rb")
        h = self.f.read(16)
        if h[:4] != b"II+\0":
            raise ValueError(f"{path}: not a little-endian BigTIFF")
        self.f.seek(struct.unpack("<Q", h[8:16])[0])
        tags = {}
        for _ in range(struct.unpack("<Q", self.f.read(8))[0]):
            e = self.f.read(20)
            tag, typ = struct.unpack("<HH", e[:4])
            tags[tag] = (typ, struct.unpack("<Q", e[4:12])[0], e[12:20])

        def val(tag, k=0):
            typ, n, raw = tags[tag]
            fmt = {2: "s", 3: "H", 4: "I", 12: "d", 16: "Q"}[typ]
            size = struct.calcsize(fmt) * n
            if size > 8:
                self.f.seek(struct.unpack("<Q", raw)[0])
                raw = self.f.read(size)
            if typ == 2:
                return raw[:size].decode("latin-1")
            if k is None:
                return np.frombuffer(raw[:size], dtype="<" + {"H": "u2", "I": "u4", "d": "f8", "Q": "u8"}[fmt])
            return struct.unpack("<" + fmt, raw[struct.calcsize(fmt) * k:struct.calcsize(fmt) * (k + 1)])[0]

        # what the reader handles: float32 cells, no compression, one band, tiles (anything else must fail loudly)
        want = {258: 32, 259: 1, 277: 1, 339: 3, 284: 1}
        got = {t: val(t) for t in want if t in tags}
        if got != want or 322 not in tags:
            raise ValueError(f"{path}: layout {got}, the reader handles {want}, tiled")
        if 34737 not in tags or not val(34737).startswith(CRS):
            raise ValueError(f"{path}: coordinate system {val(34737) if 34737 in tags else 'not stated'!r}, not {CRS}")
        self.crs = val(34737).rstrip("|\0 ")
        self.w, self.h, self.tw, self.th = val(256), val(257), val(322), val(323)
        scale, tie = val(33550, None), val(33922, None)
        if scale[0] != 1 or scale[1] != 1:
            raise ValueError(f"{path}: cell size {scale[:2]}, not 1 m")
        self.e0, self.n0 = tie[3] + 0.5, tie[4] - 0.5  # the top-left cell's centre (PixelIsArea)
        self.offs, self.cnts = val(324, None), val(325, None)
        self.ntx = -(-self.w // self.tw)
        self.tiles = {}

    def decode(self, tx, ty):
        """One tile's cells (th x tw, float32), NaN where no surface: the file's NaN and heights under the floor."""
        i = ty * self.ntx + tx
        self.f.seek(int(self.offs[i]))
        a = np.frombuffer(self.f.read(int(self.cnts[i])), dtype="<f4").reshape(self.th, self.tw).copy()
        a[~(a >= TERRAIN_FLOOR)] = np.nan
        return a

    def tile(self, tx, ty):
        k = (tx, ty)
        if k not in self.tiles:
            self.tiles[k] = self.decode(tx, ty)
        return self.tiles[k]

    def cells(self, i, j):
        """Cell values at integer column i, row j (arrays); NaN outside the raster or no surface."""
        i, j = np.asarray(i, np.int64), np.asarray(j, np.int64)
        out = np.full(i.shape, np.nan, np.float32)
        ok = (i >= 0) & (i < self.w) & (j >= 0) & (j < self.h)
        tx, ty = i // self.tw, j // self.th
        for key in set(zip(tx[ok].tolist(), ty[ok].tolist())):
            m = ok & (tx == key[0]) & (ty == key[1])
            out[m] = self.tile(*key)[j[m] - key[1] * self.th, i[m] - key[0] * self.tw]
        return out

    def sample(self, E, N):
        E, N = np.asarray(E, np.float64), np.asarray(N, np.float64)
        fi, fj = E - self.e0, self.n0 - N
        i0, j0 = np.floor(fi).astype(np.int64), np.floor(fj).astype(np.int64)
        tx, ty = (fi - i0).astype(np.float32), (fj - j0).astype(np.float32)
        a, b, c, d = self.cells(np.stack([i0, i0 + 1, i0, i0 + 1]), np.stack([j0, j0, j0 + 1, j0 + 1]))
        return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fetch():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from atomic import replacing
    os.makedirs(DIR, exist_ok=True)
    for name, url in URLS.items():
        print("fetch", url, flush=True)
        got, t0 = 0, time.time()
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tram-game-prototype/0.1"}), timeout=600) as r, \
                replacing(os.path.join(DIR, name), "wb") as fh:
            size = int(r.headers.get("Content-Length") or 0)
            while b := r.read(1 << 22):
                fh.write(b)
                got += len(b)
                if size > 1 << 28 and got // (1 << 28) != (got - len(b)) // (1 << 28):
                    print(f"  {got / 1e9:.2f} of {size / 1e9:.2f} GB, {time.time() - t0:.0f} s", flush=True)
        if size and got != size:
            raise SystemExit(f"{name}: {got} bytes of {size}")
    provenance(time.strftime("%Y-%m-%d"))
    print("then: python -I tools/snapshot.py publish <id>")


def provenance(acquired):
    """raw/ipr-dsm/provenance.json: where each file came from, when, and its hash."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from atomic import replacing
    files = []
    for name, url in URLS.items():
        h = hashlib.sha256()
        with open(os.path.join(DIR, name), "rb") as fh:
            while b := fh.read(1 << 24):
                h.update(b)
        files.append({"file": name, "url": url, "size": os.path.getsize(os.path.join(DIR, name)), "sha256": h.hexdigest()})
    item = json.load(open(os.path.join(DIR, "item.json"), encoding="utf-8"))
    out = {"title": item["title"], "owner": item["owner"], "item": ITEM, "licence": item["licenseInfo"],
           "attribution": "datový podklad © IPR Praha", "acquired": acquired,
           "itemCreated": time.strftime("%Y-%m-%d", time.gmtime(item["created"] / 1000)),
           "itemModified": time.strftime("%Y-%m-%d", time.gmtime(item["modified"] / 1000)),
           "method": "photogrammetry from aerial images (the catalogue)", "files": files}
    with replacing(os.path.join(DIR, "provenance.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--fetch" in sys.argv:
        fetch()
        sys.exit()
    if "--provenance" in sys.argv:  # (for files fetched by hand: the date they were downloaded)
        provenance(sys.argv[sys.argv.index("--provenance") + 1])
        sys.exit()
    r = IprDsm()
    print(f"{r.w} x {r.h} cells, tiles {r.tw} x {r.th}, top-left centre ({r.e0:.4f}, {r.n0:.4f}), {r.crs}")
    from ipr_dtm import IprDtm
    t = IprDtm(fills=None)
    for name, (e, n) in {"Marian column": (-742806, -1043024), "Výtoň": (-743280, -1045180),
                         "Kobylisy": (-740900, -1038200)}.items():
        s, g = float(r.sample(e, n)), float(t.sample(e, n))
        print(f"{name:14} surface {s:.3f} m, terrain {g:.3f} m, {s - g:+.3f} m")
