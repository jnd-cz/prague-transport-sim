# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's buildings, retaining walls and trees cut to its 500 m tiles, with their heights from the build (#715 stage
D step 5, #30 step 1): what the page places on the ground at load today, so that Start needs only the window's tiles.

    python -P -E tools/tile_objects.py    # data/tiles/TILE.{buildings,trees,walls}.bin, their part of data/tiles.json, the measure

**From** the city's Geoportál layers (data/city.geo.json and data/city.bld.bin, tools/geoportal.py --city: LOD2 and
Mosty 3D within 220 m of a track, the retaining walls' lines, the city's tree register), the ground of the city's tiles
(data/tiles/TILE.ground.bin: the highest triangle under a point, as the page's ground answers it), the tracks of
data/city.graph.json and OSM's building footprints round them (tools/city_osm.py city_buildings).

**What the build now gives, that the page derived per object at load** (src/buildings.js buildLod2, src/trees.js):
- a building's **walls on the survey's outline** under its eaves, where the model dropped them from the roof's edge into
  the street (tools/tile_walls.py, #984);
- its **sunk foundation**: its points within SINK_FROM m of its lowest come down SINK m (the model's own, no ground);
- the **openings** a track or a street has through it, cut out of the model and lined (tools/tile_passages.py, #199;
  before, every building with a corner within 2.5 m of a track lost its whole ground floor);
- its **class** (CLASSES, src/buildings.js buildingClass): by the OSM building's kind under its centroid, the share of its
  roof that is flat, its height and its footprint's box (the page: the line's OSM footprints);
- a wall point's **ground height**;
- which **trees** stand and each one's crown (tools/tile_trees.py: the rows' samples, a tree under a roof or on a
  track, a crown narrowed at a facade or lifted over the wire; its size by its place, raised to IPR's surface model's
  height where that reads more).
A bridge model (Mosty 3D, `k` 1) is cut as the tiles draw it (tools/tile_bridges.py, #1059): the trams' space of
every track clipped out of it, its underside lifted to the clearance, its top brought under the tiles' ground; the
index says so (`layers.buildings.bridges` 1) and the page draws the models of such data, of no other. The landmarks
are one city-wide list (stage D step 4), not here.

**Where an object goes:** a building to the tile its centroid lies in, a tree to its point's, a wall to its middle's;
one that reaches into another tile stays whole in its own (the page draws a tile's objects with the tile, and a tile's
neighbours are in the window with it). A tile with none of a layer has no file of it.

**A tile's file** (tools/tile_file.py) per layer, beside its ground's:
- `buildings`: the header holds the quantisation `q`, the origin `o` [x, y, z] (the tile's middle, the vertices' mean
  height), per building its vertex count `b`, its class `c` (an index into data/tiles.json layers.buildings.classes),
  `k` (1 drawn plain: a bridge model, class `bridge`, or a part of the building before it: a passage's lining, a roof on
  posts and what carries it; 2 its glass) where any is one, `paint` {a record's number: its colour, else concrete},
  `seed` {a cut building's number: [x, y] in 0.1 m, the middle of its whole model, which its colours are drawn by}, `lift` (0 for all since #199: the storeys count from the sunk foot); the payload
  Int16 x, y, z per vertex of each building's triangles in turn (as data/city.bld.bin), from `o` in `q` m, cuts and
  sinking applied;
- `trees`: the header's `trees`, a tree [x, y, kind, z, bottom, top, radius] (the crown's bottom and top over z, its
  radius, m), a bush or a container [x, y, kind, z, size] (tools/tile_trees.py); OSM's woods filled with their trees;
- `walls`: the header's `walls` [{p: [[x, y, z]], h}].
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402
import tile_walls  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS = ("buildings", "trees", "walls")
SINK_FROM, SINK = 0.3, 2.5    # m (src/buildings.js: the foundation sunk to hide the terrain's gaps)
CLASSES = ("old", "panel", "church", "industrial", "glass", "bridge")
CHURCH = {"church", "cathedral", "chapel", "religious", "synagogue", "mosque", "temple", "monastery"}
INDUSTRIAL = {"industrial", "warehouse", "garage", "garages", "service", "hangar", "factory", "manufacture",
              "storage_tank", "transportation", "train_station", "shed", "depot", "parking"}
OFFICE = {"office", "commercial", "retail", "hotel", "supermarket", "hospital", "university", "public"}
RESID = {"apartments", "residential", "yes", "dormitory", "flats"}


def building_class(kind, flat, height, area):
    """src/buildings.js buildingClass."""
    if kind in CHURCH:
        return "church"
    if kind in INDUSTRIAL:
        return "industrial"
    if kind in OFFICE and flat > 0.8 and height > 12:
        return "glass"
    if kind in RESID and flat > 0.85 and height >= 15 and area >= 250:
        return "panel"
    if flat > 0.9 and height < 9 and area > 600:
        return "industrial"
    return "old"


def flat_share(P):
    """The share of a model's roof (faces up to within 72 degrees of level, by area) that is flat (within 14 degrees):
    src/buildings.js's classify. P: (n, 3) its triangles' corners in turn."""
    A, B, C = P[0::3], P[1::3], P[2::3]
    N = np.cross(B - A, C - A)
    L = np.linalg.norm(N, axis=1)
    ok = L > 1e-6
    up = np.zeros(len(L))
    up[ok] = np.abs(N[ok, 2]) / L[ok]
    roof = L[up > 0.3].sum()
    return float(L[up > 0.97].sum() / roof) if roof else 0.0


def tile_of(x, y, T, E0, N0):
    return int(math.floor((x + E0) / T)), int(math.floor((y + N0) / T))


def decode_buildings(geo, blob, only_kind=None):
    """data/city.bld.bin as its chunks list it: [(the triangles' corners (n, 3) in m, the kind: 0 a building, 1 a
    bridge model)]. With only_kind, decode that kind alone (the arch for tools/tile_decks.py)."""
    q = geo["q"]
    arr = np.frombuffer(blob, dtype="<i2").reshape(-1, 3)
    if only_kind is None:
        arr = arr.astype(float) * q
    out = []
    for ch in geo["chunks"]:
        o = np.asarray(ch["o"], float)
        v = ch["v"]
        kinds = ch.get("k") or [0] * len(ch["b"])
        for i, count in enumerate(ch["b"]):
            if only_kind is None or kinds[i] == only_kind:
                corners = arr[v:v + count]
                out.append(((corners if only_kind is None else corners * q) + o, kinds[i]))
            v += count
    return out


# A stop's shelter the survey has a footprint of is drawn as its model (src/platforms.js); IPR's LOD2 has some shelters
# as solids of their own (Spojovaci A: one covering 11.81 of the footprint's 14.00 m2). A solid over at least
# SURROGATE_COVER of a footprint, its box at most SURROGATE_BOX times the footprint's area and SURROGATE_TALL m high,
# is that shelter, left out; a building beside it covers none of the footprint and stays (src/buildings.js, #889: a
# line's world decided it at each start; here since #1145).
SURROGATE_COVER, SURROGATE_BOX, SURROGATE_TALL = 0.5, 3.0, 4.5


def shelter_boxes(recs):
    """The feature layer's shelters as the solids are tested against them: [(sample points (n, 2) every 0.5 m over the
    footprint, its area, its box)]. A record under 1 m long or a metre wide or less is no shelter (src/platforms.js
    shelterOf)."""
    out = []
    for o in recs:
        if o.get("kind") != "shelter" or o.get("length") is None or o.get("width") is None or o["length"] < 1 or o["width"] <= 1:
            continue
        h = math.radians(o.get("heading") or 0.0)
        fx, fy = math.sin(h), math.cos(h)
        lx, ly = fy, -fx
        a = np.arange(-o["length"] / 2 + 0.25, o["length"] / 2, 0.5)
        b = np.arange(-o["width"] / 2 + 0.25, o["width"] / 2, 0.5)
        A, B = np.meshgrid(a, b, indexing="ij")
        pts = np.column_stack([(o["x"] + A * lx + B * fx).ravel(), (o["y"] + A * ly + B * fy).ravel()])
        r = math.hypot(o["length"], o["width"]) / 2
        out.append((pts, o["length"] * o["width"], (o["x"] - r, o["y"] - r, o["x"] + r, o["y"] + r)))
    return out


def surrogate(P, shelters):
    """Whether a building's solid (its triangles' corners, (n, 3)) is one of the shelters (shelter_boxes())."""
    x0, y0, z0 = P.min(axis=0)
    x1, y1, z1 = P.max(axis=0)
    if z1 - z0 > SURROGATE_TALL:
        return False
    for pts, area, (sx0, sy0, sx1, sy1) in shelters:
        if x1 < sx0 or x0 > sx1 or y1 < sy0 or y0 > sy1 or (x1 - x0) * (y1 - y0) > SURROGATE_BOX * area:
            continue
        a, b, c = P[0::3, :2], P[1::3, :2], P[2::3, :2]
        px, py = pts[:, 0][:, None], pts[:, 1][:, None]
        d1 = (px - b[:, 0]) * (a[:, 1] - b[:, 1]) - (a[:, 0] - b[:, 0]) * (py - b[:, 1])
        d2 = (px - c[:, 0]) * (b[:, 1] - c[:, 1]) - (b[:, 0] - c[:, 0]) * (py - c[:, 1])
        d3 = (px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (py - a[:, 1])
        inside = ~(((d1 < 0) | (d2 < 0) | (d3 < 0)) & ((d1 > 0) | (d2 > 0) | (d3 > 0)))
        if inside.any(axis=1).sum() >= SURROGATE_COVER * len(pts):
            return True
    return False


def sunk(P):
    """A model's points with its foundation SINK m deeper."""
    P = P.copy()
    P[P[:, 2] < float(P[:, 2].min()) + SINK_FROM, 2] -= SINK
    return P


def place_building(P, kind, kind_at, bridges=None, openings=None, walls=None):
    """A building's points with the foundation sunk and its openings cut, its class and its other parts: (P, class,
    [(corners (n, 3), k, colour)]). `kind_at(x, y)`: OSM's kind; `bridges`: the bridge models' cutter
    (tools/tile_bridges.py Cutter), without it a model stays as it is; `openings`: tools/tile_passages.py Openings,
    without it none is cut; `walls`: tools/tile_walls.py Walls, without it no wall is set back."""
    if kind == 1:
        return bridges.cut(P) if bridges is not None else P.copy(), "bridge", []
    model, taken = P, None    # (its class is the whole model's, whatever is cut out of it)
    zmin = float(model[:, 2].min())
    P = sunk(model)
    if walls is not None and (openings is None or openings.canopy(P) is None):    # (a roof on posts has no walls)
        P = sunk(walls.push(model)[0])
        taken = walls.taken
    cx, cy = float(model[:, 0].mean()), float(model[:, 1].mean())
    area = float((P[:, 0].max() - P[:, 0].min()) * (P[:, 1].max() - P[:, 1].min()) * 0.6)
    cls = building_class(kind_at(cx, cy), flat_share(model), float(P[:, 2].max()) - zmin, area)
    parts = []
    if openings is not None:
        P, parts, _ = openings.cut(P, taken)
    return P, cls, parts


def near_tiles(only, T, E0, N0, margin):
    """Whether a box (x0, y0, x1, y1) lies within `margin` of one of the tiles `only` {(e, n)}."""
    def near(x0, y0, x1, y1):
        e0, n0 = tile_of(x0 - margin, y0 - margin, T, E0, N0)
        e1, n1 = tile_of(x1 + margin, y1 + margin, T, E0, N0)
        return any((e, n) in only for e in range(e0, e1 + 1) for n in range(n0, n1 + 1))
    return near


def cut(geo, blob, ground, kind_at, T, E0, N0, log=print, plant=None, bridges=None, shelters=(), only=None,
        margin=0.0, openings=None, walls=None):
    """Every object of the city to its tile: {tile (e, n): {layer: [records]}}, and the measure's counts.
    `plant(trees, placed buildings, keep)`: the trees' records and what became of each (tools/tile_trees.py), `keep(x,
    y)` the woods' trees it plants; without it a tree is its place and its ground alone. `shelters`: shelter_boxes(); a
    building that is one of them is left out. `only`: the tiles {(e, n)} built (#1243), each object of theirs as in a
    run of every tile: the buildings and trees within `margin` of them are placed too, the roofs and the neighbours a
    tree is decided against, and are not written."""
    out = defaultdict(lambda: defaultdict(list))
    span = Counter()
    t0 = time.time()
    surrogates = 0
    near = near_tiles(only, T, E0, N0, margin) if only is not None else None
    roofs = []   # (the buildings placed for the roofs alone)
    B = decode_buildings(geo["buildings"], blob)
    for i, (P, kind) in enumerate(B):
        # (a building goes to the tile its middle lies in: the sinking moves no point sideways, and the cuts do not move
        # a model between tiles)
        key = tile_of(float(P[:, 0].mean()), float(P[:, 1].mean()), T, E0, N0)
        mine = only is None or key in only
        if not mine and not near(float(P[:, 0].min()), float(P[:, 1].min()), float(P[:, 0].max()), float(P[:, 1].max())):
            continue
        if kind != 1 and shelters and surrogate(P, shelters):
            surrogates += mine
            continue
        P2, cls, parts = place_building(P, kind, kind_at, bridges, openings, walls)
        parts = [p for p in parts if len(p[0])]
        if not len(P2) and not parts:
            continue     # (a model the cuts left nothing of)
        if not mine:
            roofs += [q for q in (P2, *(p[0] for p in parts)) if len(q)]
            continue
        if len(P2):
            # (one whose plan was cut or set back keeps the colours of its whole model: `was`)
            out[key]["buildings"].append((P2, cls, kind, {"was": P[:, :2]} if kind != 1 and not np.array_equal(P2[:, :2], P[:, :2]) else None))
        for q, k, colour in parts:
            out[key]["buildings"].append((q, cls, k, {"paint": colour} if colour else None))
        P2 = np.concatenate([P2, *(p[0] for p in parts)])
        tiles = {tile_of(x, y, T, E0, N0) for x, y in ((P2[:, 0].min(), P2[:, 1].min()), (P2[:, 0].max(), P2[:, 1].max()),
                                                         (P2[:, 0].min(), P2[:, 1].max()), (P2[:, 0].max(), P2[:, 1].min()))}
        span[len(tiles)] += 1
        if (i + 1) % 20000 == 0:
            log(f"  {i + 1}/{len(B)} buildings ({time.time() - t0:.0f} s)")
    trees = geo.get("trees") or []
    planted = None
    if trees and plant:
        keep = (lambda x, y: near(x, y, x, y)) if near is not None else None
        recs, planted = plant([t for t in trees if keep is None or keep(t[0], t[1])],
                              [rec[0] for layers in out.values() for rec in layers["buildings"]] + roofs, keep)
        for r in recs:
            key = tile_of(r[0], r[1], T, E0, N0)
            if only is None or key in only:
                out[key]["trees"].append(r)
    elif trees:
        X = np.array([t[0] for t in trees], float)
        Y = np.array([t[1] for t in trees], float)
        Z = ground(X, Y)
        for t, z in zip(trees, Z.tolist()):
            if only is not None and tile_of(t[0], t[1], T, E0, N0) not in only:
                continue
            out[tile_of(t[0], t[1], T, E0, N0)]["trees"].append(
                [round(t[0], 2), round(t[1], 2), t[2] if len(t) > 2 else 0, round(z, 2) if math.isfinite(z) else None])
    for w in geo.get("walls") or []:
        p = np.asarray(w["p"], float)
        mid = ((p[:, 0].min() + p[:, 0].max()) / 2, (p[:, 1].min() + p[:, 1].max()) / 2)
        if only is not None and tile_of(*mid, T, E0, N0) not in only:
            continue
        Z = ground(p[:, 0], p[:, 1])
        out[tile_of(*mid, T, E0, N0)]["walls"].append({"p": [[round(x, 2), round(y, 2), round(z, 2) if math.isfinite(z) else None]
                                                              for (x, y), z in zip(p[:, :2].tolist(), Z.tolist())],
                                                        "h": w.get("h")})
    return out, {"buildings": len(B), "span": dict(span), "trees": len(trees), "walls": len(geo.get("walls") or []),
                 "surrogates": surrogates,
                 **({"planted": dict(planted)} if planted is not None else {})}


def reach(geo, blob, T, E0, N0):
    """{tile (e, n): the tiles its objects reach {(e, n)}, itself among them}: a building by its box, a wall by its
    points' box, a tree by its point (tools/layer_keys.py: a tile's key holds the places of every tile its objects
    reach)."""
    out = defaultdict(set)

    def add(key, x0, y0, x1, y1):
        e0, n0 = tile_of(x0, y0, T, E0, N0)
        e1, n1 = tile_of(x1, y1, T, E0, N0)
        out[key].update((e, n) for e in range(e0, e1 + 1) for n in range(n0, n1 + 1))
        out[key].add(key)
    for P, _ in decode_buildings(geo["buildings"], blob):
        add(tile_of(float(P[:, 0].mean()), float(P[:, 1].mean()), T, E0, N0),
            float(P[:, 0].min()), float(P[:, 1].min()), float(P[:, 0].max()), float(P[:, 1].max()))
    for w in geo.get("walls") or []:
        p = np.asarray(w["p"], float)
        add(tile_of((p[:, 0].min() + p[:, 0].max()) / 2, (p[:, 1].min() + p[:, 1].max()) / 2, T, E0, N0),
            p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max())
    for t in geo.get("trees") or []:
        add(tile_of(t[0], t[1], T, E0, N0), t[0], t[1], t[0], t[1])
    return out


def buildings_file(name, graph, recs, q, T, E0, N0, e, n):
    """A tile's buildings file: (bytes, the count)."""
    ox, oy = (e + 0.5) * T - E0, (n + 0.5) * T - N0
    allz = np.concatenate([P[:, 2] for P, *_ in recs])
    oz = round(float(allz.mean()), 1)
    o = np.array([ox, oy, oz])
    Q = np.concatenate([np.clip(np.rint((P - o) / q), -32768, 32767) for P, *_ in recs]).astype("<i2")
    header = {"tile": name, "layer": "buildings", "graph": graph, "q": q, "o": [ox, oy, oz],
              "b": [len(P) for P, *_ in recs], "c": [CLASSES.index(c) for _, c, _, _ in recs],
              "lift": [0.0] * len(recs)}
    if any(k for _, _, k, _ in recs):
        header["k"] = [int(k) for _, _, k, _ in recs]
    more = [(i, m) for i, (*_, m) in enumerate(recs) if m]
    if any("paint" in m for _, m in more):
        header["paint"] = {str(i): m["paint"] for i, m in more if "paint" in m}
    if any("was" in m for _, m in more):
        # (the place the page draws a building's colours by: the mean of its corners as a file has them, src/tileObjects.js)
        at = {i: np.array([ox, oy]) + np.rint((m["was"] - [ox, oy]) / q).mean(axis=0) * q for i, m in more if "was" in m}
        header["seed"] = {str(i): [int(math.floor(v * 10 + 0.5)) for v in xy.tolist()] for i, xy in at.items()}
    return tile_file.pack(header, Q.tobytes()), len(recs)


def write(out, graph, q, index, root=ROOT, bridges_cut=False, kept=None, bridges=None):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): ({layer: [bytes a tile]},
    {tile's name: {layer: its entry}} of the tiles built, {digest: bytes}). `kept`: {tile's name: (e, n, {layer:
    (entry, bytes)})} of the tiles not built (#1243), written as they were; `bridges`: the bridge models in them all
    (the provenance's count), else out's."""
    from atomic import replacing
    from geo import tile_box
    T, (E0, N0) = index["tile"], index["origin"]
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        for layer in LAYERS:
            t.pop(layer, None)
    sizes = defaultdict(list)
    keep = set()
    built, blobs = defaultdict(dict), {}
    for name, (e, n, layers) in sorted((kept or {}).items()):
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        for layer, (ent, blob) in layers.items():
            tile_file.put(name, layer, blob, root)
            keep.add(tile_file.name_of(name, layer))
            entry[layer] = dict(ent)
    for (e, n), layers in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        for layer in LAYERS:
            recs = layers.get(layer)
            if not recs:
                continue
            if layer == "buildings":
                blob, count = buildings_file(name, graph, recs, q, T, E0, N0, e, n)
            else:
                blob, count = tile_file.pack({"tile": name, "layer": layer, "graph": graph, layer: recs}, b""), len(recs)
            tile_file.put(name, layer, blob, root)
            keep.add(tile_file.name_of(name, layer))
            entry[layer] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": count}
            built[name][layer] = dict(entry[layer])
            blobs[entry[layer]["digest"]] = blob
            sizes[layer].append(len(blob))
    tile_file.prune(LAYERS, keep, root, list(entries.values()))    # (a tile with none of a layer now: its old file)
    index.setdefault("layers", {})["buildings"] = {"classes": list(CLASSES), "q": q, **({"bridges": 1} if bridges_cut else {})}
    index["layers"]["trees"] = {}
    index["layers"]["walls"] = {}
    n = {layer: sum(e[layer]["count"] for e in entries.values() if layer in e) for layer in LAYERS}
    if bridges is None:
        bridges = sum(1 for layers in out.values() for _, c, _, _ in layers.get("buildings", ()) if c == "bridge")
    import sources
    index["provenance"] = sources.stamp("tile_objects.py", prev=index.get("provenance"), lists={
        "buildings": sources.single("buildings", "lod2", n["buildings"] - bridges, "models: walls on the survey's outline, the "
                                    "foundation sunk, a passage's openings cut and lined, classed, cut to the tiles"),
        "buildings[k=1]": sources.single("structures", "mosty3d", bridges, "models"),
        "trees": sources.single("trees", "trees", n["trees"], "features, on the tiles' ground"),
        "walls": sources.single("walls", "walls", n["walls"], "features, on the tiles' ground")}, root=root)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes, dict(built), blobs


# ---------------------------------------------------------------- the city's inputs
class CityGround:
    """The ground of the city's tiles (data/tiles/TILE.ground.bin) by point: the highest triangle under it, as the
    page's ground answers it (tools/network.py Survey.hit on one tile's file); NaN off the tiles. Keeps KEEP tiles."""
    KEEP = 40

    def __init__(self, index, root=ROOT, samples=None):
        self.root, self.T, (self.E0, self.N0) = root, index["tile"], index["origin"]
        self.samples = samples
        self.names = {(t["e"], t["n"]): t["name"] for t in index["tiles"] if "ground" in t}
        self.sv = {}

    def _survey(self, key):
        import network
        if key in self.sv:
            self.sv[key] = self.sv.pop(key)    # (the most recent last)
            return self.sv[key]
        h, payload = tile_file.read(self.names[key], "ground", self.root)
        s = network.Survey.__new__(network.Survey)
        entry = {"e": key[0], "n": key[1], "offset": 0, "bytes": len(payload), "layout": h["layout"]}
        s.layout = {"tile": self.T, "origin": [self.E0, self.N0], "tiles": [entry]}
        s.blob, s.T, s.E0, s.N0 = payload, self.T, self.E0, self.N0
        s.tiles, s.names, s.ids, s.kinds, s.cache, s.under, s.grid = {key: entry}, [""], {"": 0}, [], {}, [], None
        self.sv[key] = s
        while len(self.sv) > self.KEEP:
            self.sv.pop(next(iter(self.sv)))
        return s

    def surface(self, x, y):
        """The survey's class of the ground at a point ('road', 'sidewalk', ...), '' where it is none of the survey's."""
        k = tile_of(x, y, self.T, self.E0, self.N0)
        if k not in self.names:
            return ""
        s = self._survey(k)
        cid, _, kk = s.hit(np.array([x]), np.array([y]))
        return s.names[int(cid[0])] if kk[0] >= 0 and s.kinds[int(kk[0])] == "survey" else ""

    def levels(self, xs, ys):
        """Every ground triangle under each point (the decks and what lies under them): (the point's index, the
        triangle's height there, its kind ('survey', 'bed', 'terrain', ...), its survey class), arrays; a tile's own
        lookup as network.Survey.hit reads it, without its choice of the highest."""
        import network
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        keys = [tile_of(x, y, self.T, self.E0, self.N0) for x, y in zip(xs.tolist(), ys.tolist())]
        by = defaultdict(list)
        for i, k in enumerate(keys):
            by[k].append(i)
        P, Z, K, C = [], [], [], []
        for k, idx in by.items():
            if k not in self.names:
                continue
            s, m = self._survey(k), np.asarray(idx)
            g = s._tile(k)
            px, py = xs[m] - g["x0"], ys[m] - g["y0"]
            gi, gj = np.floor(px / network.GRID).astype(np.int64), np.floor(py / network.GRID).astype(np.int64)
            ok = (gi >= 0) & (gj >= 0) & (gi < g["side"]) & (gj < g["side"])
            c = np.where(ok, gj * g["side"] + gi, 0)
            a, b = g["start"][c], g["start"][c + 1]
            cnt = np.where(ok, b - a, 0)
            pt = np.repeat(np.arange(len(m)), cnt)
            t = g["tris"][np.repeat(a, cnt) + np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)]
            V = g["TV"][t]
            lx, ly, lz = g["lx"], g["ly"], g["lz"]
            ax, ay, bx, by_, cx, cy = lx[V[:, 0]], ly[V[:, 0]], lx[V[:, 1]], ly[V[:, 1]], lx[V[:, 2]], ly[V[:, 2]]
            qx, qy = px[pt], py[pt]
            d = (by_ - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            with np.errstate(invalid="ignore", divide="ignore"):
                w0 = ((by_ - cy) * (qx - cx) + (cx - bx) * (qy - cy)) / d
                w1 = ((cy - ay) * (qx - cx) + (ax - cx) * (qy - cy)) / d
            w2 = 1 - w0 - w1
            hit = (d != 0) & (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
            z = w0 * lz[V[:, 0]] + w1 * lz[V[:, 1]] + w2 * lz[V[:, 2]]
            kinds, names = np.array(s.kinds + [""], str), np.array(s.names, str)
            P.append(m[pt[hit]])
            Z.append(z[hit])
            K.append(kinds[g["TK"][t[hit]]])
            C.append(names[g["TA"][t[hit]]])
        if not P:
            e = np.zeros(0)
            return e.astype(np.int64), e, e.astype(str), e.astype(str)
        return np.concatenate(P), np.concatenate(Z), np.concatenate(K), np.concatenate(C)

    def triangles(self, x0, y0, x1, y1):
        """The ground's triangles that may reach the box x0..x1, y0..y1 (those of its grid cells): ((n, 3, 3) corners
        x, y, z, their kinds, their survey classes), as `levels` reads them (tools/tile_decks.py cuts a deck's top
        where the ground lies at it)."""
        import network
        (e0, n0), (e1, n1) = tile_of(x0, y0, self.T, self.E0, self.N0), tile_of(x1, y1, self.T, self.E0, self.N0)
        V, K, C = [], [], []
        for e in range(min(e0, e1), max(e0, e1) + 1):
            for n in range(min(n0, n1), max(n0, n1) + 1):
                if (e, n) not in self.names:
                    continue
                s = self._survey((e, n))
                g = s._tile((e, n))
                side, G = g["side"], network.GRID
                i0, i1 = (max(0, min(side - 1, int(math.floor((v - g["x0"]) / G)))) for v in (x0, x1))
                j0, j1 = (max(0, min(side - 1, int(math.floor((v - g["y0"]) / G)))) for v in (y0, y1))
                cells = (np.arange(j0, j1 + 1)[:, None] * side + np.arange(i0, i1 + 1)[None, :]).ravel()
                a, b = g["start"][cells], g["start"][cells + 1]
                if not (b - a).sum():
                    continue
                t = np.unique(np.concatenate([g["tris"][u:w] for u, w in zip(a.tolist(), b.tolist())]))
                W = g["TV"][t]
                V.append(np.stack([g["lx"][W] + g["x0"], g["ly"][W] + g["y0"], g["lz"][W]], axis=-1))
                K.append(np.array(s.kinds + [""], str)[g["TK"][t]])
                C.append(np.array(s.names, str)[g["TA"][t]])
        if not V:
            return np.zeros((0, 3, 3)), np.zeros(0, str), np.zeros(0, str)
        return np.concatenate(V), np.concatenate(K), np.concatenate(C)

    def __call__(self, xs, ys):
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        z = np.full(len(xs), np.nan)
        keys = [tile_of(x, y, self.T, self.E0, self.N0) for x, y in zip(xs.tolist(), ys.tolist())]
        by = defaultdict(list)
        for i, k in enumerate(keys):
            by[k].append(i)
        for k, idx in by.items():
            if k in self.names:
                idx = np.asarray(idx)
                x, y = xs[idx], ys[idx]
                if self.samples is None:
                    z[idx] = self._survey(k).hit(x, y)[1]
                else:
                    z[idx] = self.samples(k, tile_file.path(self.names[k], "ground", self.root), x, y,
                                          lambda k=k, x=x, y=y: self._survey(k).hit(x, y)[1])
        return z


def building_kinds(rail, extra=(), log=print):
    """Keep the original rail footprint index intact. Adding distant ways to an STRtree can reverse the
    order of hits for overlapping footprints and give an untouched building another class (#1381)."""
    import shapely

    def index(records):
        pairs = [(r, shapely.Polygon(r["p"])) for r in records]
        valid = [(r, p) for r, p in pairs if p.is_valid and not p.is_empty]
        return [r for r, _ in valid], shapely.STRtree([p for _, p in valid])

    start = time.time()
    core, tree = index(rail)
    added, outer = index(extra)
    log(f"OSM's building footprints: {len(core) + len(added)} ({time.time() - start:.0f} s to index)")

    def kind_at(x, y):
        point = shapely.Point(x, y)
        hits = tree.query(point, predicate="within")
        if len(hits):
            return core[hits[0]].get("k") or "yes"
        if added:
            hits = outer.query(point, predicate="within")
            if len(hits):
                # Extra areas can grow in any order. Resolve ties by the stable OSM way id.
                return min((added[i] for i in hits), key=lambda r: r["id"]).get("k") or "yes"
        return "yes"
    return kind_at


def city_inputs(root=ROOT, log=print):
    """(geo, blob, ground, kind_at, the index, the graph's build) of the city."""
    import city_osm
    with open(os.path.join(root, "data", "city.geo.json"), encoding="utf-8") as f:
        geo = json.load(f)
    with open(os.path.join(root, "data", geo["buildings"]["file"]), "rb") as f:
        blob = f.read()
    index = tile_file.load_index(root)
    if index is None:
        raise SystemExit("tile_objects: no data/tiles.json (city_ground.py --publish, a rebuild step)")
    g, tracks = city_osm.city_tracks(root)
    if geo.get("graph") not in (None, g["build"]) or index.get("graph") != g["build"]:
        raise SystemExit(f"tile_objects: city.geo.json of graph {geo.get('graph')}, data/tiles.json of {index.get('graph')}, "
                         f"the graph is {g['build']}")
    import city_tiles
    rail = city_osm.city_buildings(root)
    extra = []
    if city_tiles.extra(root):
        from geo import Frame
        import osm_local
        all_ways = rail
        reach = city_osm.BUILDING_REACH
        rail = city_osm.cached_layer("buildings", [g, reach],
                                     lambda: city_osm.buildings(osm_local.ways(lambda t: "building" in t), Frame().xy, tracks, reach))
        existing = {r["id"] for r in rail}
        extra = [r for r in all_ways if r["id"] not in existing]
    kind_at = building_kinds(rail, extra, log)
    return geo, blob, CityGround(index, root), kind_at, index, g["build"]


def building_openings(ground, root=ROOT, log=print):
    """The openings through buildings over the city's tracks and OSM's passages (tools/tile_passages.py); None, with a
    line saying so, where the build has no data/city.wire.json yet (every building stays closed)."""
    import city_osm
    import shapely
    import tile_decks
    import tile_passages
    import tile_vaults
    import zps_pieces
    from geo import Frame
    import osm_local
    tracks = tile_decks.city_tracks(root)
    if tracks is None:
        log("no data/city.wire.json: no opening is cut through a building")
        return None
    ways = tile_passages.passage_ways(osm_local.ways(lambda t: t.get("tunnel") == "building_passage"), Frame().xy)
    log(f"the openings through buildings: {len(tracks.E)} edges, {len(ways)} of OSM's passages")
    roofs = tile_passages.canopies(osm_local.ways(lambda t: t.get("building") == "roof" or "building" in t and t.get("amenity") == "shelter"), Frame().xy)
    known = [q for q in (shapely.Polygon(b["p"]) for b in city_osm.city_buildings(root)) if q.is_valid] + roofs
    facts, closed = tile_vaults.facts(root)
    log(f"the passages that are facts: {len(facts)}, OSM's that are indoors: {', '.join(sorted(set(closed.values())))}")
    return tile_passages.Openings(tracks, ways, ground, roofs, known, zps_pieces.city(root, log), facts, closed,
                                  tile_passages.looks(root))


def bridge_cutter(ground, root=ROOT, log=print):
    """The bridge models' cutter over the city's tracks, the wire's height over them and the tiles' ground; None, with
    a line saying so, where the build has no data/city.wire.json yet (tools/edge_wire.py, a city step after the heights)."""
    import tile_bridges

    def read(name):
        with open(os.path.join(root, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    if not os.path.exists(os.path.join(root, "data", "city.wire.json")):
        log("no data/city.wire.json: the bridge models are written as they are, and the page leaves them out")
        return None
    graph, heights, W = read("graph"), read("heights"), read("wire")
    if W.get("graph") != graph["build"] or heights.get("graph") != graph["build"]:
        raise SystemExit(f"tile_objects: city.wire.json of graph {W.get('graph')}, city.heights.json of {heights.get('graph')}, the graph is {graph['build']}")
    # (the edges with their top of rail, the wire over them and the rails' lift over their bed: a model's top in the
    # trams' sweep goes under the bed, tools/tile_bridges.py)
    import tile_decks
    tracks = tile_decks.city_tracks(root)
    # (the survey's decks' carriageways: its areas of level 1 or more, tools/zps_decks.py)
    import shapely
    polys, areas = [], read("dtm").get("areas", [])
    for a in areas:
        if (a.get("l") or 0) >= 1 and a.get("c") in tile_bridges.DECK_ROADS and len(a["r"]) >= 3:
            g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
            g = g if g.is_valid else g.buffer(0)
            if not g.is_empty:
                polys.append(g)
    tree = shapely.STRtree(polys) if polys else None

    def on_deck(xy):
        hit = np.zeros(len(xy), bool)
        if tree is not None and len(xy):
            hit[np.unique(tree.query(shapely.points(np.asarray(xy, float)), predicate="within")[0])] = True
        return hit
    log(f"the bridge models' cutter: {len(tracks.E)} edges, {len(W.get('lifted') or [])} lifted points, {len(polys)} carriageways on decks")
    # (the surfaces a model's top goes under: the tiles' ground and, over it, the survey's decks the tiles draw,
    # tools/tile_decks.py)
    decks = tile_decks.Decks(areas, tracks)
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        tile_decks.complete_walks(decks, tile_decks.bridge_walks(json.load(f)))

    def levels(xs, ys):
        a, b = ground.levels(xs, ys), decks.levels(xs, ys)
        return tuple(np.concatenate([u, v]) for u, v in zip(a, b))
    not_over = not_crossed(graph, root, log)
    return tile_bridges.Cutter(tracks, tile_bridges.Lifts(W.get("lifted"), W["unit"]), levels, on_deck, not_over, tile_bridges.PavingEdges(decks))


def not_crossed(graph, root=ROOT, log=print):
    """[(x, y, reach, {edge, ...})]: the tracks a place's structure does not cross (data/truth.json
    `measuredClearances`, a place's `notOver`, DI records) as the graph's edges that carry them."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        places = (json.load(f).get("measuredClearances") or {}).get("places") or []
    by = {}
    for e, recs in enumerate(graph["edges"].get("records") or []):
        for r in recs or ():
            by.setdefault(str(r), set()).add(e)
    out = []
    for p in places:
        if not p.get("notOver"):
            continue
        edges = set().union(*(by.get(str(r), set()) for r in p["notOver"]))
        if not edges:
            raise SystemExit(f"data/truth.json measuredClearances {p['id']}: none of its notOver records {p['notOver']} is on a track of the graph")
        out.append((p["x"], p["y"], p["reach"], edges))
        log(f"  {p['id']}: the model not over edges {sorted(edges)} within {p['reach']} m")
    return out


def tree_planter(ground, root=ROOT, log=print):
    """`plant` for cut(): tools/tile_trees.py over the city's tracks with their heights, the tiles' ground and its
    classes, and IPR's surface model where raw/ has it (else every tree's size is by its place)."""
    import city_osm
    import tile_trees
    _, lines = city_osm.city_tracks(root)
    z, step = None, 2.0
    try:
        with open(os.path.join(root, "data", "city.heights.json"), encoding="utf-8") as f:
            h = json.load(f)
        z, step = [[None if v is None else v / 1000 for v in e] if e else None for e in h["z"]], h["step"]
    except OSError:
        pass
    tracks = tile_trees.Tracks(lines, z, step)
    canopy = None
    try:
        import geo
        from ipr_dsm import IprDsm
        dsm, (ox, oy) = IprDsm(), geo.ORIGIN
        ring = [(0.0, 0.0)] + [(d * math.cos(a * math.pi / 4), d * math.sin(a * math.pi / 4)) for d in (tile_trees.CANOPY / 2, tile_trees.CANOPY) for a in range(8)]

        def canopy(xs, ys, zs):
            top = np.full(len(xs), -np.inf)
            for dx, dy in ring:
                v = dsm.sample(xs + dx + ox, ys + dy + oy)
                top = np.where(np.isfinite(v), np.maximum(top, v), top)
            return np.where(np.isfinite(top), top - zs, np.nan)
    except (OSError, ImportError, SystemExit) as e:
        log(f"the surface model not read ({e}): every tree's size by its place")

    # (OSM's woods round the tracks: the register has no tree in them, tools/tile_trees.py wood_trees, #1145)
    woods = []
    try:
        woods = tile_trees.wood_trees([g["p"] for g in city_osm.city_green(root) if g["t"] == "wood"])
        log(f"the woods' trees: {len(woods)}")
    except (OSError, SystemExit) as e:
        log(f"OSM's woods not read ({e}): no tree in them")

    def plant(trees, buildings, keep=None):
        t0 = time.time()
        # (after the register's: a register tree keeps its cell; `keep`: those of a run of some tiles, #1243)
        trees = list(trees) + [w for w in woods if keep is None or keep(w[0], w[1])]
        roofs = tile_trees.Roofs(buildings)
        log(f"the roofs over the trees: {len(roofs.t)} triangles in {len(roofs.grid)} cells ({time.time() - t0:.0f} s)")
        recs, what = tile_trees.plant(trees, ground, roofs, tracks, ground.surface, canopy)
        log(f"the trees: {len(recs)} of {len(trees)} stand ({time.time() - t0:.0f} s)")
        return recs, what
    return plant


def measure(sizes, counts):
    """The measure's lines: per layer the tiles built, their bytes (median, 90th percentile, most), the whole; the
    buildings over two tiles or more. (The lines' own files are no more read for it: a step of the city reads no line's
    file, #1208.)"""
    lines = []
    for layer in LAYERS:
        v = sorted(sizes.get(layer) or [0])
        lines.append(f"| {layer} | {len(sizes.get(layer) or [])} | {v[len(v) // 2] / 1e3:.1f} kB | "
                     f"{v[int(len(v) * 0.9)] / 1e3:.1f} kB | {v[-1] / 1e3:.1f} kB | {sum(v) / 1e6:.1f} MB |")
    return {"table": lines, "span": counts.get("span", {}), "counts": counts}


def plan(index, geo, blob, K, root=ROOT, every=False, ask=(), log=print):
    """(the cells {(e, n)}, their names, the keys {name: key}, the dependencies' digests, the stale tiles {name:
    [reasons]}) of the tiles' objects (tools/layer_keys.py). every: each tile stale; ask: these tiles too."""
    import geo as G
    import layer_keys
    t0 = time.time()
    T, (E0, N0) = index["tile"], index["origin"]
    deps = reach(geo, blob, T, E0, N0)
    cells = sorted(set(deps) | {c for d in deps.values() for c in d} | {(t["e"], t["n"]) for t in index.get("tiles") or []})
    names = {c: G.tile_name(*c) for c in cells}
    now = layer_keys.now(cells, index, root)
    # Of bridgeEdges the cutter uses only the completed sidewalks. Key those by place
    # here, including models based in another tile that reach them.
    import tile_decks
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        walks = tile_decks.bridge_walks(json.load(f))
    for walk in walks:
        for c in tile_decks.tiles_of(tile_decks.bridge_box(walk), T, E0, N0):
            if c in names:
                now[names[c]].setdefault("walks", []).append(walk)
    dd = {names[c]: {names[d]: layer_keys.digest(now[names[d]]) for d in sorted(deps.get(c) or {c})} for c in cells}
    keys = {t: layer_keys.key_of(d) for t, d in dd.items()}
    stale = {t: ["--all"] for t in keys} if every else K.stale(keys, dd, root)
    for t in ask:
        if t not in keys:
            raise SystemExit(f"tile_objects: no tile {t}")
        stale.setdefault(t, ["asked"])
    why = Counter(w.split(" of ")[0] for ws in stale.values() for w in ws)
    log(f"the keys of {len(keys)} tiles ({time.time() - t0:.0f} s): {len(stale)} to build" +
        (f" ({', '.join(f'{k} {v}' for k, v in why.most_common())})" if stale else ""))
    return cells, names, keys, dd, stale


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="build every tile, whatever its key (tools/layer_keys.py)")
    ap.add_argument("--plan", action="store_true", help="say which tiles' keys changed and why; build nothing")
    ap.add_argument("--tiles", default="", help="build these tiles too (names, comma-separated): a check of the keys' reach")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    import layer_keys
    import stepcache
    tr = None
    if not a.plan:   # (what the run reads: the tiles' keys, tools/layer_keys.py reads)
        tr = stepcache._Tracer(ROOT, os.path.join(tile_file.layers_dir(ROOT), "tile_objects.trace"))
        tr.install()
    index = tile_file.load_index()
    if index is None:
        raise SystemExit("tile_objects: no data/tiles.json (city_ground.py --publish, a rebuild step)")
    with open(os.path.join(ROOT, "data", "city.geo.json"), encoding="utf-8") as f:
        geo = json.load(f)
    with open(os.path.join(ROOT, "data", geo["buildings"]["file"]), "rb") as f:
        blob = f.read()
    K = layer_keys.Keys("tile_objects")
    cells, names, keys, dd, stale = plan(index, geo, blob, K, every=a.all, ask=[t for t in a.tiles.split(",") if t])
    if a.plan:
        for t, ws in sorted(stale.items())[:40]:
            print(f"  {t}: {'; '.join(ws)}")
        if len(stale) > 40:
            print(f"  and {len(stale) - 40} more")
        return 0
    T, (E0, N0) = index["tile"], index["origin"]
    only = {c for c in cells if names[c] in stale}
    out, counts, graph, bridges, shelters = {}, {"buildings": 0, "trees": 0, "walls": 0, "surrogates": 0, "span": {}}, index.get("graph"), None, ()
    openings = walls = None
    if only:
        geo, blob, ground, kind_at, index, graph = city_inputs()
        bridges, openings, walls = bridge_cutter(ground), building_openings(ground), tile_walls.city()
        # (the stops' shelters of the feature layer: a solid of IPR's that is one of them is not drawn twice)
        try:
            import features
            with open(os.path.join(ROOT, "data", "city.features.json"), encoding="utf-8") as f:
                shelters = shelter_boxes(features.records([g for g in json.load(f)["groups"] if g["kind"] == "shelter"]))
        except OSError as e:
            print(f"the feature layer not read ({e}): no solid left out for a shelter")
        whole = len(only) == len(cells)
        out, counts = cut(geo, blob, ground, kind_at, T, E0, N0, plant=tree_planter(ground), bridges=bridges, openings=openings,
                          shelters=shelters, only=None if whole else only, margin=layer_keys.MARGIN, walls=walls)
    # (the tiles not built: their files as the run that built them wrote them, from the keys' store)
    kept, nb = {}, 0
    for c in cells:
        t = names[c]
        if t in stale:
            continue
        k = K.k["tiles"][t]
        layers = {layer: (e, K.blob(e["digest"])) for layer, e in (k.get("entries") or {}).items()}
        if layers:
            kept[t] = (c[0], c[1], layers)
        nb += k.get("bridges", 0)
    mine = {names[c]: sum(1 for _, cl, _, _ in out.get(c, {}).get("buildings", ()) if cl == "bridge") for c in only}
    sizes, built, blobs = write(out, graph, geo["buildings"]["q"], index,
                                bridges_cut=os.path.exists(os.path.join(ROOT, "data", "city.wire.json")),
                                kept=kept, bridges=nb + sum(mine.values()))
    modules, pkgs, _, missing = tr.found()
    if missing:
        raise SystemExit(f"tile_objects: {missing} child process(es) left no trace")
    reads = layer_keys.reads(tr, modules, pkgs)
    # plan() has already keyed this section by the geometry it contributes.
    facts = reads["inputs"].get("data/truth.json")
    if isinstance(facts, dict):
        facts.get("sections", {}).pop("bridgeEdges", None)
    K.note(sorted(stale), keys, dd, reads, built, blobs, {t: {"bridges": n} for t, n in mine.items()})
    K.k["tiles"] = {t: v for t, v in K.k["tiles"].items() if t in keys}   # (a tile no object reaches now: no key)
    K.save()
    m = measure(sizes, counts)
    print(f"{len(only)} of {len(cells)} tiles built, {len(kept)} kept as they were: {counts['buildings']} buildings, "
          f"{counts['trees']} trees, {counts['walls']} walls ({time.time() - t0:.0f} s)")
    if not only:
        return 0
    print("| layer | tiles | median | 90th percentile | most | all |\n|---|---|---|---|---|---|")
    print("\n".join(m["table"]))
    print("buildings by the tiles their box reaches:", m["span"])
    cls = Counter(c for layers in out.values() for _, c, _, _ in layers.get("buildings", ()))
    print("classes:", dict(cls))
    if openings is not None:
        # (each building opened: a rule from OSM and the tracks alone says what it decided, #199)
        by = Counter("+".join(o["kinds"]) for o in openings.log)
        print(f"buildings opened: {len(openings.log)} ({', '.join(f'{k} {n}' for k, n in by.most_common())})")
        for o in openings.log:
            print(f"  ({o['x']}, {o['y']}): {'+'.join(o['kinds'])}, {o['inside']} m of track inside, {o['cut']} faces cut"
                  + (f", {' '.join(o['facts'])}" if o.get("facts") else "") + (f", {o['stands']}" if o.get("stands") else ""))
    print(f"solids left out for the stop's shelter standing there: {counts['surrogates']} of {len(shelters)} shelters")
    if walls is not None:
        print("the buildings' walls against the survey's outline:", dict(walls.counts.most_common()),
              f"({sum(o['area'] for o in walls.log):.0f} m2 of ground freed, {sum(o['faces'] for o in walls.log)} faces more)")
    if bridges is not None:
        print("the bridge models, cut for the tiles:", bridges.counts)
    if counts.get("planted"):
        print("the trees, by what became of each:", dict(sorted(counts["planted"].items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
