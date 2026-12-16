# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import Geoportál Praha (IPR Praha) open data for a built line: LOD2 3D buildings, retaining
walls and individual trees along the route.

Sources (CC BY 4.0, "data base © IPR Praha"):
  - Budovy 3D (I3S SceneServer, mesh pyramids, Web Mercator, absolute heights)
  - Opěrné zdi (retaining walls, lines with height)
  - Sdílená data o zeleni - vegetační prvky - body (individual trees)
  - Stromořadí (tree rows)

Usage:  python -P -E tools/geoportal.py --line 22 [--fetch] [--refresh]
        python -P -E tools/geoportal.py --city [--fetch]      # round every track of data/city.graph.json (#715)
Needs data/lineN.json (from build_line.py). Writes data/lineN.geo.json + data/lineN.bld.bin, for a comparison: no build
reads them (a line's heights, structures and ground read the city's, #1145).
Reads the services' answers from the snapshot (raw/geoportal/lineN/, the feature services' raw/geoportal/cells/); an answer that is not there is an
error unless --fetch downloads it (then publish a new snapshot with it before data-publish, #223).
--refresh downloads every answer again.

--city does the same round every track of the city's graph (#715 step 4, stage C: a tile's ground reads the walls and
the roofs): the corridor is CORRIDOR m round every edge, the I3S answers are kept in raw/geoportal/city/, the feature
services' cells are the lines' shared ones, and it writes data/city.geo.json + data/city.bld.bin. The network's corridor
is 58.5 km2 against the five lines' 28.7 (2026-12-02): about 0.8 GB of answers.
"""
import gzip
import json
import math
import os
import struct
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY = "--city" in sys.argv
LINE = "city" if CITY else sys.argv[sys.argv.index("--line") + 1] if "--line" in sys.argv else "22"
NAME = "city" if CITY else f"line{LINE}"   # (the files': data/<NAME>.geo.json, raw/geoportal/<NAME>/)
REFRESH = "--refresh" in sys.argv
FETCH = "--fetch" in sys.argv or REFRESH
FETCHED = []  # (answers downloaded in this run: new snapshot files)
CACHE = os.path.join(ROOT, "raw", "geoportal", NAME)
CELLS = os.path.join(ROOT, "raw", "geoportal", "cells")   # (the feature services' answers, per cell: query())
os.makedirs(os.path.join(CACHE, "i3s"), exist_ok=True)
os.makedirs(CELLS, exist_ok=True)

BLD = "https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/Budovy_3D_WSL1/SceneServer/layers/0"
BRIDGES = "https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/Mosty_3D_WSL1/SceneServer/layers/0"
WALLS = "https://mp.iprpraha.cz/arcgis/rest/services/Hosted/HM_CUR_HM_HLUKOCHR_OPERNEZDI_L/FeatureServer/0"
TREES = "https://mp.iprpraha.cz/arcgis/rest/services/Hosted/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0"
TREE_ROWS = "https://mp.iprpraha.cz/arcgis/rest/services/Hosted/URK_CUR_URK_SS_STROMORADI_L/FeatureServer/0"

CORRIDOR = 220.0     # m either side of the route, like the OSM buildings
CHUNK = 400.0        # m, building mesh chunks (frustum culling)
Q = 0.05             # m, vertex quantisation
R_EARTH = 6378137.0


def fetch(url, cache_name=None, binary=False):
    path = os.path.join(CACHE, cache_name) if cache_name else None
    if path and os.path.exists(path) and not REFRESH:
        with open(path, "rb") as f:
            data = f.read()
    else:
        # (a cache miss used to download silently: the 2026-11-03 snapshot had to add 8 such tiles, #223)
        if not FETCH:
            raise SystemExit(f"{os.path.relpath(path, ROOT) if path else url}: not in raw/ (the snapshot, tools/snapshot.py fetch); --fetch downloads it, then publish a new snapshot before data-publish")
        FETCHED.append(path)
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "tram-game-prototype/0.1"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                break
            except Exception as e:
                print("  retry", attempt, e)
                time.sleep(3 * (attempt + 1))
        else:
            raise SystemExit("download failed: " + url)
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        if path:
            with replacing(path, "wb") as f:
                f.write(data)
    return data if binary else json.loads(data)


# ------------------------------------------------------------------ coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
if CITY:
    import track_graph
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        _g = json.load(f)
    PATHS = [[list(q) for q in track_graph.edge_points(_g, e)] for e in range(len(_g["edges"]["a"]))]
    line = {"path": PATHS[0]}
else:
    with open(os.path.join(ROOT, "data", f"line{LINE}.json"), encoding="utf-8") as f:
        line = json.load(f)
    PATHS = [line["path"]]
from atomic import replacing  # noqa: E402
from geo import Frame  # noqa: E402
import geo_cells  # noqa: E402
import sources  # noqa: E402
F = Frame()  # the city frame: the one conversion (tools/geo.py)


def to_local(lat, lon):
    x, y = F.xy(lat, lon)
    return float(x), float(y)


def merc_to_latlon(mx, my):
    return math.degrees(2 * math.atan(math.exp(my / R_EARTH)) - math.pi / 2), math.degrees(mx / R_EARTH)


def latlon_to_merc(lat, lon):
    return math.radians(lon) * R_EARTH, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R_EARTH


# route samples (local), every 5 m of the route (of every edge for the city) and every other point of the way back
path = line["path"]
samples = []
for pth in PATHS:
    for (x0, y0), (x1, y1) in zip(pth, pth[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 5))
        for k in range(n):
            samples.append((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))
    samples.append(tuple(pth[-1]))
for p in line.get("pathBack", [])[::2]:
    samples.append(tuple(p))
from scipy.spatial import cKDTree  # noqa: E402
_TREE = cKDTree(samples)


def route_dist(x, y, reach=CORRIDOR + 60):
    """The distance to the nearest route sample, or inf where none lies within `reach` (the callers compare it with
    less than reach: a grid of 50 m cells searched as far took a minute a line; the city has 70,000 samples)."""
    return float(_TREE.query((x, y), distance_upper_bound=reach)[0])


# ------------------------------------------------------------------ buildings (I3S)
def i3s_buildings(service=BLD, cache="i3s", label="buildings"):
    """Meshes of an IPR I3S SceneServer (Budovy 3D, Mosty 3D share the geometry layout)."""
    pages = {}
    os.makedirs(os.path.join(CACHE, cache), exist_ok=True)

    def node(i):
        p = i // 64
        if p not in pages:
            pages[p] = fetch(f"{service}/nodepages/{p}?f=json", f"{cache}/np{p}.json")["nodes"]
        return pages[p][i % 64]

    # descend into every node whose bounding sphere comes near the route corridor
    leaves, stack = [], [0]
    while stack:
        n = node(stack.pop())
        c, hs = n["obb"]["center"], n["obb"]["halfSize"]
        lat, lon = merc_to_latlon(c[0], c[1])
        x, y = to_local(lat, lon)
        scale = math.cos(math.radians(lat))  # mercator metres -> ground metres
        radius = math.hypot(hs[0], hs[1]) * scale
        if radius < 3000 and route_dist(x, y, reach=radius + CORRIDOR + 50) > radius + CORRIDOR:
            continue
        if n.get("children"):
            stack.extend(n["children"])
        elif n.get("mesh"):
            leaves.append(n)
    print(f"{label}: {len(leaves)} leaf nodes along the route")

    seen, out = set(), []
    for k, n in enumerate(leaves):
        res = n["mesh"]["geometry"]["resource"]
        raw = fetch(f"{service}/nodes/{res}/geometries/0", f"{cache}/g{res}.bin", binary=True)
        vc, fc = struct.unpack_from("<II", raw, 0)
        off = 8
        pos = struct.unpack_from(f"<{vc * 3}f", raw, off); off += vc * 12
        off += vc * 12 + vc * 8 + vc * 4            # normals, uv0, colour
        fids = struct.unpack_from(f"<{fc}Q", raw, off); off += fc * 8
        ranges = struct.unpack_from(f"<{fc * 2}I", raw, off)
        cx, cy, cz = n["obb"]["center"]
        for f in range(fc):
            if fids[f] in seen:
                continue
            t0, t1 = ranges[2 * f], ranges[2 * f + 1]
            verts = []
            for t in range(t0, t1 + 1):
                for v in range(3):
                    i = (t * 3 + v) * 3
                    lat, lon = merc_to_latlon(cx + pos[i], cy + pos[i + 1])
                    x, y = to_local(lat, lon)
                    verts.append((x, y, cz + pos[i + 2]))
            if not verts:
                continue
            mx = sum(v[0] for v in verts) / len(verts)
            my = sum(v[1] for v in verts) / len(verts)
            if route_dist(mx, my) > CORRIDOR:
                continue
            seen.add(fids[f])
            out.append(verts)
        if (k + 1) % 20 == 0:
            print(f"  {k + 1}/{len(leaves)} nodes, {len(out)} {label}")
    return out


def write_buildings(buildings, kinds=None):
    """Quantised binary: per chunk an origin, then Int16 x,y,z triangles (non-indexed).
    `kinds` (parallel to buildings): 0 building, 1 bridge; stored per chunk as "k"."""
    kinds = kinds or [0] * len(buildings)
    kind_of = {id(b): k for b, k in zip(buildings, kinds)}
    chunks = defaultdict(list)
    for b in buildings:
        mx = sum(v[0] for v in b) / len(b)
        my = sum(v[1] for v in b) / len(b)
        chunks[(math.floor(mx / CHUNK), math.floor(my / CHUNK))].append(b)
    table, blob, voff = [], bytearray(), 0
    for (ci, cj), bs in sorted(chunks.items()):
        allv = [v for b in bs for v in b]
        ox = (ci + 0.5) * CHUNK
        oy = (cj + 0.5) * CHUNK
        oz = round(sum(v[2] for v in allv) / len(allv), 1)
        counts = []
        for b in bs:
            for x, y, z in b:
                blob += struct.pack("<hhh", *(max(-32768, min(32767, round(c / Q))) for c in (x - ox, y - oy, z - oz)))
            counts.append(len(b))
        entry = {"o": [ox, oy, oz], "v": voff, "n": len(allv), "b": counts}
        if any(kind_of[id(b)] for b in bs):
            entry["k"] = [kind_of[id(b)] for b in bs]
        table.append(entry)
        voff += len(allv)
    dst = os.path.join(ROOT, "data", f"{NAME}.bld.bin")
    with replacing(dst, "wb") as f:
        f.write(blob)
    print(f"buildings: {len(buildings)} in {len(table)} chunks, {voff} vertices, {len(blob) / 1e6:.1f} MB")
    return {"file": f"{NAME}.bld.bin", "q": Q, "chunks": table}


# ------------------------------------------------------------------ feature services
def query(service, name, fields, out_sr=4326):
    """Features in the corridor's cells (tools/geo_cells.py); geometry as lat/lon, or as S-JTSK with out_sr=5514 (see
    trees()). An answer is named by its cell, shared by the lines: answers named by a box's number along the route stood
    for another place after a route change, up to 1.7 km off, with no error (#326)."""
    feats = {}
    for ix, iy in sorted({c for pth in PATHS for c in geo_cells.cells(pth, CORRIDOR)}):
        x0, y0, x1, y1 = geo_cells.bounds(ix, iy)
        la0, lo0, la1, lo1 = (float(v) for v in F.bbox([(x0, y0), (x1, y1)], 0.0))
        offset = 0
        while True:
            q = urllib.parse.urlencode({
                "where": "1=1", "geometry": f"{lo0},{la0},{lo1},{la1}", "geometryType": "esriGeometryEnvelope",
                "inSR": 4326, "outSR": out_sr, "spatialRel": "esriSpatialRelIntersects", "outFields": fields,
                "returnGeometry": "true", "resultOffset": offset, "resultRecordCount": 2000, "f": "json"})
            d = fetch(f"{service}/query?{q}", os.path.join(CELLS, f"{name}{'' if out_sr == 4326 else out_sr}_{ix}_{iy}_{offset}.json"))
            for ft in d.get("features", []):
                at = ft["attributes"]
                feats[at.get("objectid", at.get("OBJECTID", id(ft)))] = ft
            if not d.get("exceededTransferLimit"):
                break
            offset += 2000
    return list(feats.values())


def walls():
    out = []
    for ft in query(WALLS, "walls", "*"):
        for part in ft["geometry"].get("paths", []):
            pts = [to_local(lat, lon) for lon, lat in part]
            if min(route_dist(x, y) for x, y in pts) > 40:
                continue
            out.append({"p": [[round(x, 2), round(y, 2)] for x, y in pts], "h": round(ft["attributes"].get("vyska") or 2.0, 2)})
    print(f"retaining walls: {len(out)}")
    return out


# vegetation element (kod_vp, the layer's coded values) -> kind in the game:
# 0 deciduous tree, 1 conifer, 2 bush / hedge, 3 plants in a container, 4 tree-row sample;
# climbers (101, on facades and walls) and beds / lawns are not drawn
VP_KIND = {71: "tree", 61: "tree", 81: "tree", 51: 2, 41: 2, 131: 2, 21: 3}


def trees():
    out, kinds = [], {}
    # The tree register as lat/lon, like the tree rows and the other layers (#1155). Until November 2026 its lat/lon
    # lay ~10 m off the survey and it was asked for as S-JTSK, which gave the shift back (#8); the layer was published
    # anew by 2026-12-03 with its lat/lon right, and the S-JTSK answer was then the one 10 m off. The check below
    # (tools/tree_fit.py) holds the trees to the rows at every build: the service may change again.
    reg = []
    for ft in query(TREES, "trees", "*"):
        g = ft.get("geometry") or {}
        pts = g.get("points") or ([[g["x"], g["y"]]] if "x" in g else [])  # multipoint or point
        a = ft["attributes"]
        kind = VP_KIND.get(a.get("kod_vp"))
        if kind is None:
            continue
        if kind == "tree":
            kind = 1 if a.get("kod_drevin") == 1 else 0
        for lon, lat in pts:
            x, y = to_local(lat, lon)
            if route_dist(x, y) <= CORRIDOR:
                out.append([round(x, 1), round(y, 1), kind])
                kinds[kind] = kinds.get(kind, 0) + 1
                if kind in (0, 1):
                    reg.append((x, y))
    rows = 0
    for ft in query(TREE_ROWS, "treerows", "*"):
        for part in (ft.get("geometry") or {}).get("paths", []):
            pts = [to_local(lat, lon) for lon, lat in part]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 9))
                for k in range(n):
                    x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
                    if route_dist(x, y) <= CORRIDOR:
                        out.append([round(x, 1), round(y, 1), 4]); rows += 1
    print(f"trees: {len(out)} ({rows} from tree rows), register kinds {dict(sorted(kinds.items()))}")
    import tree_fit
    tree_fit.check(reg, [t[:2] for t in out if t[2] == 4])   # (stops the build where the register's frame is not the rows')
    return out


def main():
    dst = os.path.join(ROOT, "data", f"{NAME}.geo.json")
    if "--trees-only" in sys.argv:
        # refresh only the vegetation of an existing file (from the download cache)
        geo = json.load(open(dst, encoding="utf-8"))
        geo["trees"] = trees()
        geo["provenance"] = sources.stamp("geoportal.py", {"trees": sources.single("trees", "trees", len(geo["trees"]))},
                                          geo.get("provenance"))
        geo["attribution"] = sources.attribution(geo["provenance"])
        with replacing(dst, "w", encoding="utf-8") as f:
            json.dump(geo, f, ensure_ascii=False, separators=(",", ":"))
        print(f"wrote {dst}")
        return
    geo = {}
    geo["walls"] = walls()
    geo["trees"] = trees()
    blds = i3s_buildings()
    bridges = i3s_buildings(BRIDGES, "i3s_bridges", "bridges")
    geo["buildings"] = write_buildings(blds + bridges, [0] * len(blds) + [1] * len(bridges))
    # (the binary holds both: kind 0 a building, 1 a bridge)
    geo["provenance"] = sources.stamp("geoportal.py", {
        "walls": sources.single("walls", "walls", len(geo["walls"])),
        "trees": sources.single("trees", "trees", len(geo["trees"])),
        "buildings": sources.single("buildings", "lod2", len(blds), "models"),
        "buildings[k=1]": sources.single("structures", "mosty3d", len(bridges), "models")})
    geo["attribution"] = sources.attribution(geo["provenance"])
    if CITY:
        geo["graph"] = _g["build"]
    dst = os.path.join(ROOT, "data", f"{NAME}.geo.json")
    with replacing(dst, "w", encoding="utf-8") as f:
        json.dump(geo, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {dst}")
    if FETCHED:
        print(f"{len(FETCHED)} answers downloaded into raw/geoportal/{NAME}/ and raw/geoportal/cells/: publish a snapshot with them before data-publish")


if __name__ == "__main__":
    main()
