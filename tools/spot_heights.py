# SPDX-License-Identifier: AGPL-3.0-or-later
"""The built ground against the survey's spot heights, which the build never reads (#63).

    python -P -E tools/spot_heights.py --packages DIR                        # DIR: set 1 packages (ZPS_PB, .gpkg.zip or .jvf.zip)
    python -P -E tools/spot_heights.py --packages DIR --districts 500054 --places 40 --json reports/spots.json

Set 1 of the regional technical map holds the survey's points. Most are corners of the lines of set 3, which the build
has. The points of the type "Výškový bod na terénu" are heights taken on the ground, also in the middle of roads and
sidewalks, where the built ground is only laid between the lines. Those over APART m from every vertex of the lines in
raw/dtm/ are what the build has not seen: an independent check of data/tiles/*.ground.bin. Only level 0 is compared
(a bridge's deck and what is under it would be mixed).

A point is compared with the surface at its place; where several lie there, with the nearest in height. Three tables:
every class of the ground, the same within NEAR m of a track, and the places where the ground is more than OFF m from
the spot while the city's lidar has the spot's height to AGREES m: two sources against the build, so a fault of ours
and not a wrong spot or a street rebuilt since. Such points within PLACE m are one place. Places are made of STREET's
surfaces only: the terrain away from the streets is a coarse mesh on purpose, and is only counted.

The packages are downloaded by the person who runs it, outside raw/ (DATA.md, regional DTM: set 1 of the index).
"""
import argparse
from collections import Counter
import glob
import json
import os
import re
import struct
import sys
import tempfile
import zipfile

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpkg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = re.compile(r"VS_CZ010_MOMC_(\d{6})_(\d{8})_ZPS_PB\.(gpkg|jvf)(\.zip)?")
SPOT = "Výškový_bod_na_terénu"
APART = 1.0     # m from any line vertex: a height the build has not read
NEAR = 25.0     # m from a track's axis: the street the tram runs in
OFF = 0.20      # m: a step one sees; the survey's class 3 is 0.12 m
AGREES = 0.08   # m: the lidar has the spot's height
PLACE = 40.0    # m
STREET = ("road", "sidewalk", "tram", "platform", "cycle", "parking", "island", "median", "paved", "stairs", "deck")


def points_of(geom, out):
    """Every point of a geometry (gpkg.py's (kind, coordinates)) into `out`, as (x, y)."""
    def walk(c):
        if isinstance(c[0], (int, float)):
            out.append((c[0], c[1]))
        else:
            for part in c:
                walk(part[1] if isinstance(part[0], str) else part)
    walk(geom[1])


def spots(path):
    """(x, y, z), the accuracy class of the height, of a package's spot heights at level 0 that have a height."""
    with tempfile.TemporaryDirectory() as tmp:
        if path.endswith(".gpkg.zip"):
            with zipfile.ZipFile(path) as z:
                path = z.extract(next(n for n in z.namelist() if n.endswith(".gpkg")), tmp)
        rows = [(*f["geom"][1][:3], f.get("TridaPresnostiVyska") or 9) for name in gpkg.layers(path) if SPOT in name
                for f in gpkg.features(path, name)
                if f["geom"] and len(f["geom"][1]) > 2 and f["geom"][1][2] and not int(f.get("UrovenUmisteniObjektuZPS") or 0)]
    return np.asarray(rows, float).reshape(-1, 4)


def ground_at(tri, cls, x, y, z):
    """The built height at each point and its class: of the triangles over a point the nearest to its height `z`.
    tri: (n, 3, 3), cls: their classes. NaN and "" where no triangle lies."""
    out, name = np.full(len(x), np.nan), np.full(len(x), "", object)
    if not len(tri) or not len(x):
        return out, name
    pi, ti = shapely.STRtree(shapely.polygons(tri[:, [0, 1, 2, 0], :2])).query(shapely.points(x, y), predicate="intersects")
    a, b, c = (tri[ti, k] for k in range(3))
    u, v, w = b - a, c - a, np.column_stack([x[pi], y[pi]]) - a[:, :2]
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    ok = np.abs(det) > 1e-9
    pi, ti, a, u, v, w, det = (q[ok] for q in (pi, ti, a, u, v, w, det))
    h = a[:, 2] + (w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0]) / det * u[:, 2] + (u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]) / det * v[:, 2]
    for k in np.lexsort((-np.abs(h - z[pi]), pi)):   # (the nearest last: it stays)
        out[pi[k]], name[pi[k]] = h[k], cls[ti[k]]
    return out, name


def tile_triangles(path):
    """The triangles of a tile's ground, walls left out, and the class of each."""
    import ground_mesh
    with open(path, "rb") as f:
        raw = f.read()
    n = struct.unpack("<I", raw[8:12])[0]
    V, by, area = ground_mesh.decode_one(raw[12 + n:], json.loads(raw[12:12 + n])["layout"], area=True)
    parts = [(V[t], np.asarray([a or c for a in area[c]], object) if c in area else np.full(len(t), c, object))
             for c, t in by.items() if c != "wall" and len(t)]   # (a triangle of no survey area: its class of the mesh)
    if not parts:
        return np.empty((0, 3, 3)), np.empty(0, object)
    return np.concatenate([p for p, _ in parts]), np.concatenate([c for _, c in parts])


def row(name, r, lidar):
    """A table's row: the built ground less the spot, m."""
    lid = lidar[np.isfinite(lidar)]
    return (f"| {name} | {len(r)} | {np.median(r):+.3f} | {np.median(abs(r)):.3f} | {np.percentile(abs(r), 90):.3f} | "
            f"{(abs(r) > OFF).mean():.1%} | " + (f"{np.median(abs(lid)):.3f} |" if len(lid) else "– |"))


def table(title, m, off, lidar, cls):
    print(f"\n{title}\n\n| surface | spots | built less spot, median | distance, median | 9 in 10 within | over {OFF} m | the lidar's distance, median |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    if m.any():
        print(row("all", off[m], lidar[m]))
        for c, n in Counter(cls[m]).most_common():
            if n >= 20:
                print(row(c, off[m & (cls == c)], lidar[m & (cls == c)]))


def gather(m, x, y, off, cls, tracks):
    """The faults of `m` joined into places, those with the most spots first."""
    left, out = m.copy(), []
    for i in np.flatnonzero(m)[np.argsort(-abs(off[m]))]:
        if not left[i]:
            continue
        c = left & (np.hypot(x - x[i], y - y[i]) < PLACE)
        left &= ~c
        px, py = float(np.median(x[c])), float(np.median(y[c]))
        street, stop = tracks.name(px, py)
        out.append({"x": round(px), "y": round(py), "street": street, "stop": stop, "spots": int(c.sum()),
                    "off": round(float(np.median(off[c])), 2), "surfaces": dict(Counter(cls[c]).most_common(3)),
                    "track": round(float(tracks.distance([shapely.Point(px, py)])[0]))})
    return sorted(out, key=lambda p: -p["spots"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--packages", required=True, metavar="DIR")
    ap.add_argument("--districts", help="comma separated codes (all of DIR without)")
    ap.add_argument("--places", type=int, default=25)
    ap.add_argument("--json")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from scipy.spatial import cKDTree
    from dtm_months import Tracks
    from dtm_packages import select_packages
    from geo import tile_index
    from ipr_dtm import IprDtm
    only = set(a.districts.split(",")) if a.districts else None
    files = {m[1]: f for f in sorted(glob.glob(os.path.join(a.packages, "*ZPS_PB*"))) if (m := NAME.fullmatch(os.path.basename(f)))}
    files = {d: f for d, f in files.items() if only is None or d in only}
    if not files:
        sys.exit(f"no set 1 package (VS_CZ010_MOMC_<district>_<yyyymmdd>_ZPS_PB.gpkg.zip) in {a.packages}")
    tracks, ipr, rows, away, seen = Tracks(), IprDtm(), [], [], {}
    for p in select_packages(ROOT, districts=sorted(files)):
        P, corners = spots(files[p.district]), []
        for name in gpkg.layers(p.kr):
            for f in gpkg.features(p.kr, name):
                if f["geom"]:
                    points_of(f["geom"], corners)
        d = cKDTree(np.asarray(corners, float)).query(P[:, :2])[0] if len(P) else np.empty(0)
        seen[p.district] = {"spots": len(P), "apart": int((d > APART).sum()), "month": NAME.fullmatch(os.path.basename(files[p.district]))[2]}
        print(f"{p.district}: {len(P)} spot heights on the ground, {seen[p.district]['apart']} over {APART} m from every line's vertex", flush=True)
        rows.append(P[d > APART])
        away.append(d[d > APART])
    P = np.concatenate(rows)
    x, y, z = P[:, 0] - tracks.F.E0, P[:, 1] - tracks.F.N0, P[:, 2]
    lidar = np.asarray(ipr.sample(P[:, 0], P[:, 1]), float) - z
    off, cls = np.full(len(P), np.nan), np.full(len(P), "", object)
    e, n = tile_index(x, y)
    for te, tn in sorted({(int(i), int(j)) for i, j in zip(e, n)}):
        path = os.path.join(ROOT, "data", "tiles", f"e{te}_n{tn}.ground.bin")
        if os.path.exists(path):
            m = np.flatnonzero((e == te) & (n == tn))
            h, cls[m] = ground_at(*tile_triangles(path), x[m], y[m], z[m])
            off[m] = h - z[m]
    on = np.isfinite(off)
    near = on & (tracks.distance(shapely.points(x, y)) <= NEAR)
    print(f"\n{len(P)} spots the build has not read, {on.sum()} of them on built ground, {near.sum()} within {NEAR:.0f} m of a track")
    table("The whole built ground", on, off, lidar, cls)
    table(f"Within {NEAR:.0f} m of a track", near, off, lidar, cls)
    bad = on & (abs(off) > OFF) & (abs(lidar) < AGREES)
    street = bad & np.isin(cls, STREET)
    found = gather(street, x, y, off, cls, tracks)
    print(f"\n{bad.sum()} spots with the ground over {OFF} m off and the lidar within {AGREES} m of the spot, {street.sum()} of them on "
          f"street surfaces ({(street & (off < 0)).sum()} too low), in {len(found)} places; {(street & near).sum()} spots in "
          f"{sum(p['track'] <= NEAR for p in found)} places by the tracks; the most spots:")
    for q in found[:a.places]:
        print(f"- {q['street']} by {q['stop']} ({q['x']}, {q['y']}), {q['track']} m from a track: {q['spots']} spots, ground "
              f"{q['off']:+.2f} m; " + ", ".join(f"{k} {v}" for k, v in q["surfaces"].items()))
    if a.json:
        from atomic import replacing
        with replacing(a.json, "w", encoding="utf-8") as fh:
            json.dump({"districts": seen, "places": found,
                       "faults": [[round(float(v), 2) for v in (x[i], y[i], z[i], off[i], lidar[i])] + [cls[i]] for i in np.flatnonzero(bad)]},
                      fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
