# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one coordinate conversion of the world (docs/decisions/2026-10-29-city-frame-and-tiles.md, #7).
Every tool imports it.

Game metres: S-JTSK / Krovak East North (EPSG:5514) minus one city origin, the Marian column on
Staroměstské náměstí: x east, y north; heights Bpv. Lat/lon (OSM, GTFS; taken as ETRS89) converts
through ČÚZK's correction grid (35 mm) as a pinned PROJ pipeline, never PROJ's own choice of operation
(those differ by up to 10 m and depend on what is installed). The grid file is a snapshot input:
raw/proj/cz_cuzk_table_-y-x_3_v1710.tif.

    from geo import Frame
    f = Frame()                       # (every line and tile shares it)
    x, y = f.xy(lat, lon)             # scalars or numpy arrays
    lat, lon = f.ll(x, y)
    x, y = f.from_jtsk(E, N)          # survey data (DTM, DMR 5G, IPR) is native S-JTSK
"""
import json
import math
import os

import numpy as np
import pyproj
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = (-742806.0, -1043024.0)  # S-JTSK E, N of the Marian column (OSM way 815041625, whole metres)
GRID = "cz_cuzk_table_-y-x_3_v1710.tif"
GRID_DIR = os.path.join(ROOT, "raw", "proj")
# ETRS89 lat/lon -> S-JTSK (EPSG:5514) with the ČÚZK grid, as PROJ 9 builds it ("Inverse of ETRS89 to
# S-JTSK / Krovak East North", accuracy 0.035 m)
PIPELINE = (
    "+proj=pipeline +step +proj=axisswap +order=2,1 +step +proj=unitconvert +xy_in=deg +xy_out=rad"
    " +step +proj=push +v_3 +step +proj=cart +ellps=GRS80"
    " +step +inv +proj=helmert +x=572.213 +y=85.334 +z=461.94 +rx=-4.9732 +ry=-1.529 +rz=-5.2484"
    " +s=3.5378 +convention=coordinate_frame +step +inv +proj=cart +ellps=bessel +step +proj=pop +v_3"
    " +step +proj=mod_krovak +lat_0=49.5 +lon_0=24.8333333333333 +alpha=30.2881397222222 +k=0.9999"
    " +x_0=5000000 +y_0=5000000 +ellps=bessel +step +inv +proj=gridshift +grids=" + GRID
)
R_EARTH = 6378137.0  # Web Mercator (EPSG:3857) sphere

_T = None


def have_grid():
    """Whether the snapshot's shift grid is here (tests that convert lat, lon skip without it: CI fetches no raw/)."""
    return os.path.exists(os.path.join(GRID_DIR, GRID))


NO_GRID = f"needs raw/proj/{GRID} (python -I tools/snapshot.py fetch)"


def _transformer():
    global _T
    if _T is None:
        if not os.path.exists(os.path.join(GRID_DIR, GRID)):
            raise SystemExit(f"missing {GRID} in raw/proj/: fetch the snapshot (python -I tools/snapshot.py fetch)")
        pyproj.datadir.append_data_dir(GRID_DIR)
        _T = Transformer.from_pipeline(PIPELINE)  # input (lat, lon), output (E, N)
    return _T


class Frame:
    """The city frame: S-JTSK minus ORIGIN."""

    E0, N0 = ORIGIN

    @classmethod
    def of_line(cls, line=None):
        return cls()  # one frame for every line

    def xy(self, lat, lon):
        """Lat, lon to the city frame, on the 1 mm grid. PROJ works at 6.4e6 m from the earth's middle, where a double's
        last bit is 1e-9 m, and that bit is the machine's (its sin and cos): unrounded, the same OSM node lay elsewhere on
        Windows than on Linux, and rules that cut or compare at a threshold took other ways (#1618). OSM's own step is
        7-11 mm."""
        e, n = _transformer().transform(_arr(lat), _arr(lon), errcheck=True)
        return _mm(e - self.E0), _mm(n - self.N0)

    def ll(self, x, y):
        lat, lon = _transformer().transform(_arr(x) + self.E0, _arr(y) + self.N0, direction="INVERSE", errcheck=True)
        return lat, lon

    def from_jtsk(self, e, n):
        return _arr(e) - self.E0, _arr(n) - self.N0

    def to_jtsk(self, x, y):
        return _arr(x) + self.E0, _arr(y) + self.N0

    def from_merc(self, mx, my):
        """Web Mercator (Geoportál's I3S) to game metres."""
        lat = [math.degrees(2 * math.atan(math.exp(v / R_EARTH)) - math.pi / 2) for v in _seq(my)]
        lon = [math.degrees(v / R_EARTH) for v in _seq(mx)]
        if not hasattr(mx, "__len__"):
            return self.xy(lat[0], lon[0])
        return self.xy(lat, lon)

    def bbox(self, pts, margin=0.0):
        """(s, w, n, e) lat/lon around local points, `margin` m out (the frame is rotated against
        lat/lon by ~8°: the box is taken over the corners and edge midpoints)."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        cx = [x0, xm, x1, x1, x1, xm, x0, x0]
        cy = [y0, y0, y0, ym, y1, y1, y1, ym]
        lat, lon = self.ll(cx, cy)
        return min(lat), min(lon), max(lat), max(lon)

    def origin_ll(self):
        return self.ll(0.0, 0.0)


# The world's tiles: TILE m squares on the absolute S-JTSK grid, named by their south-west corner's index on it
# (e-1486_n-2087: E -743,000, N -1,043,500, the tile holding the origin), so a name does not depend on the origin
# (docs/decisions/2026-10-29-city-frame-and-tiles.md; the maintainer's choice for #30). The build's lattices
# (5 and 25 m) divide it and lie on the same grid, so their lines meet a tile's border.
TILE = 500.0


def on_grid(v, step, axis):
    """The local coordinate of the first S-JTSK multiple of `step` at or past v (axis 0: x, eastings; 1: y, northings)."""
    o = ORIGIN[axis]
    return math.ceil((v + o) / step) * step - o


def tile_index(x, y):
    """The tile holding local (x, y) (scalars or arrays): its (e, n) on the S-JTSK grid."""
    return (np.floor((np.asarray(x, dtype=float) + ORIGIN[0]) / TILE).astype(np.int64),
            np.floor((np.asarray(y, dtype=float) + ORIGIN[1]) / TILE).astype(np.int64))


def tile_box(e, n):
    """A tile's local box (x0, y0, x1, y1)."""
    return (e * TILE - ORIGIN[0], n * TILE - ORIGIN[1], (e + 1) * TILE - ORIGIN[0], (n + 1) * TILE - ORIGIN[1])


def tile_name(e, n):
    return f"e{int(e)}_n{int(n)}"


def _arr(v):
    return np.asarray(v, dtype=float) if isinstance(v, (list, tuple)) else v


def _mm(v):
    """v to 1 mm, never -0.0."""
    return np.round(v, 3) + 0.0 if np.ndim(v) else round(float(v), 3) + 0.0


def _seq(v):
    return v if hasattr(v, "__len__") else [v]


def load_line(line):
    with open(os.path.join(ROOT, "data", f"line{line}.json"), encoding="utf-8") as f:
        return json.load(f)
