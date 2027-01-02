# SPDX-License-Identifier: AGPL-3.0-or-later
"""A key per tile of the city's ground (#715 C5): what a tile's build read, kept beside the tile, so that a change
builds again the tiles it reaches and no others.

    python -P -E tools/city_ground.py --city --plan             # the tiles whose key changed, why, and their blocks
    python -P -E tools/city_ground.py --city --build --changed  # those built again

A tile's ground reads no farther than REACH round it: built in any block whose margin is REACH, a tile is the same
mesh (866 of 866 tiles in 3 x 3 and in 5 x 5 blocks, #1010). Its key has two parts.

- **What the block's process read** (`reads`): the modules under tools/ it imported with their hashes (but the heavy
  jobs' queue, tools/stepcache.py QUEUE: keys from before #1208 hold them, and they are not compared), the packages'
  versions, and every file under the checkout it read or listed: tools/stepcache.py's tracer in the block's process
  records them as a rebuild step's (city_ground one_block). On Anděl's tile (2026-12-04): 38 modules, and besides the
  city's files IPR's 1 m raster, the pits' fills, the OSM extract, the projection's grid, data/truth.json by the
  sections read, and tools/city_osm.py (the OSM layers' cache is named by its text). A module or a file that changed
  since makes each tile of that block stale. The city's files read by box (PLACED) are left out here, keyed by place,
  and so is the manifest (NOT_GROUND).
- **The city's files by place** (`places`): each record of a file the build reads by box is hashed, and a tile's
  digest per source is a sum of the hashes of the records within REACH of it (a multiset: their order is no part of
  it): the graph's edges, each by its stretch within the tile's reach with that stretch's entries of EDGE_FILES and
  the passes at the ends it holds (_Stretches), the survey's areas and lines, the platforms (with the edges of the
  track they lie beside, tools/track_paths.py, each by its stretch near the platform and its whole line, and the
  survey round them), the pits' fills the raster takes, by their cells,
  the OSM layers a tile takes (tools/city_tile.py osm_layers), the street squares, Geoportál's walls, trees and LOD2
  chunks, the city mesh's triangles, the city's tiles that have ground (City.ground) and the files' fields that are
  no record (`fields`, every tile's: a step, a unit, the platforms' points). A record's index is no part of its hash:
  an edge added renumbers the edges after it, and the tiles those pass through are not stale for that. A file outside
  the checkout that a build reads is keyed here too: the city mesh by its triangles, the OSM layers by their records,
  the OSM extract by its id (osm_local.base_id).

keys.json beside the tiles (reports/city-ground/) holds each tile's places and the reads of the block that built it
(by their hash: a block's tiles share one), written as each block ends.
"""
import hashlib
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.ops import substring

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import geo  # noqa: E402

FORMAT = 4   # (2: the survey's footings, the platforms' stop points and the pits' fills by place, #1044's proof;
            # 3: an edge's stretch within a tile's reach, _Stretches, for the tiles and the platforms' rails;
            # 4: the shelters and the posted headroom by place, the street file's survey log in no key, #1208)
REACH = 200.0   # m round a tile: what its ground reads (tools/city_ground.py BLOCK_MARGIN)
EDGE_FILES = ("city.heights.json", "city.styles.json", "city.beds.json", "city.decks.json", "city.structures.json",
              "city.crosslevel.json", "city.cant.json", "city.speeds.json", "city.trackframe.json")
OTHER_FILES = ("city.dtm.json", "city.zps.json", "city.platforms.json", "city.streets.json", "city.geo.json", "ipr.fills.json")
BINARY = ("city.streets.bin", "city.bld.bin")
PLACED = tuple(f"data/{n}" for n in ("city.graph.json", *EDGE_FILES, *OTHER_FILES, *BINARY)) + ("reports/city-coverage.json",)
FRAME = "city.trackframe.json"   # (read by the ground alone, #1407: what else is keyed by place leaves it out)
PLACED_UNDER = ("raw/osm/city-osm/",)   # (the OSM layers' file where no TRAMDATA_CACHE holds it: tools/city_tile.py osm_cache)
# (read by the block's process, of no ground: the snapshot's name, which tools/city_ground.py build_block notes in a
# tile's record as what it was built from)
NOT_GROUND = ("data/MANIFEST.json",)
# (records with a place that sat in every tile's `fields` whole: one shelter or one posted clearance changed made
# every tile and every street square stale, #1208. Placed by their outline: the shelters among the survey's areas, the
# headroom among the edges)
PLACED_FIELDS = {"city.dtm.json": ("shelters", "areas", "ring"), "city.structures.json": ("headroom", "edges", "p"),
                 "city.trackframe.json": ("areas", "areas", "p")}
# (a file's fields of no ground or street: the street file's `survey`, which areas took the lidar, a log of the whole
# city read by no build: in every key, a change of the survey anywhere made every tile and square stale, #1208)
NOT_KEYED = {"city.streets.json": ("survey",)}
NOT_CONTENT = ("provenance", "attribution", "graph")   # (a file's fields of no ground: graph, the graph's build id
                                                       # the files are checked against; the edges' content is keyed)
PLATFORM_SURVEY = 15.0   # m round a platform: the survey its stop type is read from (tools/city_tile.py)
SOURCES = ("edges", "areas", "lines", "platforms", "osm", "streets", "geo", "fills", "terrain", "ground", "fields")
KEYS = "keys.json"


# ---------------------------------------------------------------- hashes
def _plain(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    raise TypeError(f"tile_keys: no hash for a {type(v).__name__}")


def h128(obj):
    """Two 64-bit halves of the SHA-256 of a JSON value, keys sorted."""
    d = hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                  default=_plain).encode("utf-8")).digest()
    return int.from_bytes(d[:8], "little"), int.from_bytes(d[8:16], "little")


def _mix(a):
    """splitmix64's finaliser over a uint64 array."""
    a = (a ^ (a >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    a = (a ^ (a >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return a ^ (a >> np.uint64(31))


def rows128(R):
    """Two 64-bit hashes of each row of an integer array (n, k): (h1, h2)."""
    R = np.asarray(R).astype(np.int64).view(np.uint64)
    out = []
    with np.errstate(over="ignore"):
        for seed in (0x9E3779B97F4A7C15, 0xD1B54A32D192ED03):
            h = np.full(len(R), seed, np.uint64)
            for k in range(R.shape[1]):
                h = _mix(h ^ R[:, k])
            out.append(h)
    return out[0], out[1]


class Sums:
    """Per cell and source the multiset of record hashes: two sums mod 2**64 and a count. The cells are the world's
    tiles (geo.tile_box) or any grid of `size` m squares whose cell (i, j) is the box from (i * size - origin[0],
    j * size - origin[1]): the street surface's squares (tools/street_profile.py, origin 0), named by `name`."""

    def __init__(self, cells, size=None, origin=None, name=None):
        self.size = float(size or geo.TILE)
        self.origin = tuple(origin) if origin is not None else tuple(geo.ORIGIN)
        self.name = name or geo.tile_name
        self.cells = [tuple(int(v) for v in c) for c in cells]
        code = np.array([e * 1_000_003 + n for e, n in self.cells], np.int64)
        self.order = np.argsort(code)
        self.code = code[self.order]
        self.e = (min(c[0] for c in self.cells), max(c[0] for c in self.cells)) if self.cells else (0, -1)
        self.n = (min(c[1] for c in self.cells), max(c[1] for c in self.cells)) if self.cells else (0, -1)
        self.s = {k: np.zeros((len(self.cells), 3), np.uint64) for k in SOURCES}

    def spread(self, B, reach=REACH):
        """(record, tile) index pairs of every record box B (n, 4: x0, y0, x1, y1, local) that meets a tile's box grown
        by `reach`, the tiles those asked for."""
        B = np.asarray(B, float).reshape(-1, 4)
        O, T = self.origin, self.size
        with np.errstate(invalid="ignore"):
            e0 = np.maximum(np.ceil((B[:, 0] + O[0] - reach) / T) - 1, self.e[0])
            e1 = np.minimum(np.floor((B[:, 2] + O[0] + reach) / T), self.e[1])
            n0 = np.maximum(np.ceil((B[:, 1] + O[1] - reach) / T) - 1, self.n[0])
            n1 = np.minimum(np.floor((B[:, 3] + O[1] + reach) / T), self.n[1])
        ok = np.isfinite(B).all(1) & (e1 >= e0) & (n1 >= n0)
        idx = np.flatnonzero(ok)
        ce, cn = (e1[idx] - e0[idx] + 1).astype(np.int64), (n1[idx] - n0[idx] + 1).astype(np.int64)
        cnt = ce * cn
        rec = np.repeat(idx, cnt)
        k = np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        cnr = np.repeat(cn, cnt)
        e = np.repeat(e0[idx].astype(np.int64), cnt) + k // cnr
        n = np.repeat(n0[idx].astype(np.int64), cnt) + k % cnr
        code = e * 1_000_003 + n
        at = np.clip(np.searchsorted(self.code, code), 0, max(len(self.code) - 1, 0))
        hit = (self.code[at] == code) if len(self.code) else np.zeros(len(code), bool)
        return rec[hit], self.order[at[hit]]

    def add(self, source, B, h1, h2, reach=REACH):
        """Records with boxes B and hashes (h1, h2) into each tile they reach; (records of no place: count)."""
        rec, tile = self.spread(B, reach)
        s = self.s[source]
        with np.errstate(over="ignore"):
            np.add.at(s[:, 0], tile, np.asarray(h1, np.uint64)[rec])
            np.add.at(s[:, 1], tile, np.asarray(h2, np.uint64)[rec])
        np.add.at(s[:, 2], tile, np.uint64(1))

    def every(self, source, h1, h2):
        """Hashes that go into every tile (a file's fields, a record of no place)."""
        s = self.s[source]
        with np.errstate(over="ignore"):
            s[:, 0] += np.uint64(h1)
            s[:, 1] += np.uint64(h2)
        s[:, 2] += np.uint64(1)

    def box(self, c):
        """A cell's local box (x0, y0, x1, y1)."""
        T, O = self.size, self.origin
        return (c[0] * T - O[0], c[1] * T - O[1], (c[0] + 1) * T - O[0], (c[1] + 1) * T - O[1])

    def digests(self):
        return {self.name(*c): {k: "%016x%016x.%d" % tuple(int(v) for v in self.s[k][i]) for k in SOURCES}
                for i, c in enumerate(self.cells)}


def _box(P):
    """The box (x0, y0, x1, y1) of points [[x, y, ...]]."""
    P = np.array([q[:2] for q in P], float)
    return (P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max())


def split_fields(d, n=None):
    """A file's top-level fields as (per-record lists {name: list} where n is given (lists of n entries, also one
    level down, as styles' lift.v), the rest {name: value}), NOT_CONTENT left out."""
    per, rest = {}, {}
    for k, v in d.items():
        if k in NOT_CONTENT:
            continue
        if n is not None and isinstance(v, list) and len(v) == n:
            per[k] = v
        elif n is not None and isinstance(v, dict):
            for k2, v2 in v.items():
                if isinstance(v2, list) and len(v2) == n:
                    per[f"{k}.{k2}"] = v2
                else:
                    rest[f"{k}.{k2}"] = v2
        else:
            rest[k] = v
    return per, rest


# ---------------------------------------------------------------- places
def load(root=ROOT, mesh=None, osm=True, leave=()):
    """What places() reads: the city's files, the city mesh (`mesh`: its folder, else the current inputs'; False: none,
    for what reads no mesh) and the OSM layers (osm=False: none), each loaded whole (866 tiles: 5 s, 3.3 GB at the most
    with places(), 2026-12-04). `leave`: files of the city's left out, a step's own outputs (the street squares are
    no input of themselves: with them their keys never held, the file's squares being others after each build, #1208)."""
    import city_terrain
    import city_tile
    import city_tiles
    import osm_local
    data = {}
    if extra := city_tiles.extra(root):
        data["extra tiles"] = extra
    for name in ("city.graph.json", *EDGE_FILES, *OTHER_FILES):
        p = os.path.join(root, "data", name)
        if os.path.exists(p) and name not in leave:
            with open(p, encoding="utf-8") as f:
                data[name] = json.load(f)
    for name in BINARY:
        p = os.path.join(root, "data", name)
        if os.path.exists(p) and name not in leave:
            with open(p, "rb") as f:
                data[name] = f.read()
    if mesh is not False:
        m = np.load(os.path.join(mesh or city_terrain.cached()[0], "mesh.npz"))
        data["mesh"] = (m["v"], m["t"], m["origin"])
    if osm:
        city = city_tile.City(root)
        city._kept["city.graph.json"] = data["city.graph.json"]
        data["osm"] = {k: v for k, (v, _) in city_tile.osm_layers(city).items()}
        data["osm extract"] = osm_local.base_id()
    return data


def places_of(data, cells, reach=REACH, size=None, origin=None, name=None):
    """{cell's name: {source: digest}} of `cells` from the loaded files (load()): the world's tiles [(e, n)], or the
    cells of another grid (Sums: size, origin, name), each with the records within `reach` of it."""
    import city_tile
    import track_graph
    import track_paths
    S = Sums(cells, size, origin, name)
    S.every("fields", *h128({"format": FORMAT, "reach": reach, "osm extract": data.get("osm extract")}))
    g = data["city.graph.json"]
    E, N = g["edges"], g["nodes"]
    ne = len(E["a"])
    node = lambda j: [N["xy"][2 * j], N["xy"][2 * j + 1], N["kind"][j]]  # noqa: E731
    per = {"graph": {k: v for k, v in E.items() if k not in ("a", "b")}}
    S.every("fields", *h128({"graph": {k: v for k, v in g.items() if k not in ("edges", "nodes", "passes", "build", *NOT_CONTENT)}}))
    for name in EDGE_FILES:
        if name in data:
            p, rest = split_fields(data[name], ne)
            per[name] = p
            S.every("fields", *h128({name: _placed_fields(S, name, rest, reach)}))
    eb = np.array([_box(track_graph.edge_points(g, i)) for i in range(ne)], float).reshape(-1, 4)
    stretches = _Stretches(g, per, data, node)
    _add_edges_clipped(S, stretches, eb, reach)

    ab, ah = np.zeros((0, 4)), np.zeros((0, 2), np.uint64)
    if "city.dtm.json" in data:
        d = data["city.dtm.json"]
        # (every list of outlines is placed: the areas, and the footings batch I added; for the platforms' survey the
        # areas alone, as city_tile.platforms reads them)
        ringed = [k for k, v in d.items() if isinstance(v, list) and v and isinstance(v[0], dict) and "r" in v[0]]
        for k in ringed:
            A = d[k]
            kb = np.array([_box(a["r"]) if a.get("r") else (np.inf,) * 4 for a in A], float).reshape(-1, 4)
            kh = np.array([h128({k: a}) if k != "areas" else h128(a) for a in A], np.uint64).reshape(-1, 2)
            # (whole: an area's heights inside come from all its outline, and one round the whole reach has no side
            # near it; clipped to the sides that reach a tile, two tiles kept a key whose mesh changed, #1044's proof)
            S.add("areas", kb, kh[:, 0], kh[:, 1], reach)
            _every_unplaced(S, "areas", kb, kh)
            if k == "areas":
                ab, ah = kb, kh
        rest = split_fields({k: v for k, v in d.items() if k not in ringed})[1]
        S.every("fields", *h128({"city.dtm.json": _placed_fields(S, "city.dtm.json", rest, reach)}))
    if "city.zps.json" in data:
        import boxed
        d = data["city.zps.json"]
        L = d["lines"]
        lb = np.array([boxed.line_box(r) for r in L], float).reshape(-1, 4)
        lh = np.array([h128(r) for r in L], np.uint64).reshape(-1, 2)
        S.add("lines", lb, lh[:, 0], lh[:, 1], reach)
        _every_unplaced(S, "lines", lb, lh)
        S.every("fields", *h128({"city.zps.json": split_fields({k: v for k, v in d.items() if k != "lines"})[1]}))
    if "city.platforms.json" in data and "city.speeds.json" in data:
        d = data["city.platforms.json"]
        T = track_paths.Tracks(g, data["city.speeds.json"]["dir"])
        pb, ph = [], []
        for pl in d["platforms"]:
            b = _box(pl["p"])
            chain = None
            if pl.get("edge") is not None:
                seq, known = T.chain(pl["edge"])
                # (the rail's edges, each by its stretch within RAIL_REACH of the platform: the path runs
                # track_paths.REACH, 150 m, past the platform's edge either way)
                rb = (b[0] - RAIL_REACH, b[1] - RAIL_REACH, b[2] + RAIL_REACH, b[3] + RAIL_REACH)
                # (and each one's whole line: the rail is whole edges, 2.4 km long at e-1474_n-2096, and its heights
                # are read every 2 m from the chain's start, so a far vertex of an edge moved by a mm moves every
                # sample at the platform; with the lengths alone two tiles kept a key whose platform moved by a mm)
                chain = [["%016x%016x" % (stretches.hash(x, rb) or (0, 0)), dr,
                          "%016x%016x" % h128(np.round(shapely.get_coordinates(stretches.lines[x]), 3).tolist())]
                         for x, dr in seq] + [known]
            near = (b[0] - PLATFORM_SURVEY, b[1] - PLATFORM_SURVEY, b[2] + PLATFORM_SURVEY, b[3] + PLATFORM_SURVEY)
            hit = np.flatnonzero((ab[:, 0] <= near[2]) & (ab[:, 2] >= near[0]) & (ab[:, 1] <= near[3]) & (ab[:, 3] >= near[1])) if len(ab) else []
            survey = sorted("%016x%016x" % (int(ah[k, 0]), int(ah[k, 1])) for k in hit)
            pb.append(b)
            ph.append(h128({"platform": {k: v for k, v in pl.items() if k != "edge"}, "chain": chain, "survey": survey}))
        # (the stop points, each by its place, its edge by that edge's own hash: batch I renumbered the edges, 429 to 426
        # at the first point, and every tile's key changed with them)
        for q in d.get("points") or []:
            pts = [q[k] for k in ("on", "at") if q.get(k)]
            if not pts:
                continue
            pb.append(_box(pts))
            e = q.get("edge")
            ph.append(h128({"point": {k: v for k, v in q.items() if k != "edge"},
                            "edge": None if e is None else "%016x%016x" % (stretches.hash(e, (pb[-1][0] - RAIL_REACH, pb[-1][1] - RAIL_REACH, pb[-1][2] + RAIL_REACH, pb[-1][3] + RAIL_REACH)) or (0, 0))}))
        if pb:
            ph = np.array(ph, np.uint64)
            S.add("platforms", np.array(pb), ph[:, 0], ph[:, 1], reach)
        S.every("fields", *h128({"city.platforms.json": split_fields({k: v for k, v in d.items() if k not in ("platforms", "points")})[1]}))
    if "ipr.fills.json" in data:
        _add_fills(S, data["ipr.fills.json"], reach)
    for layer, recs in sorted((data.get("osm") or {}).items()):
        if recs:
            ob = np.array([_box(r["p"]) for r in recs])
            oh = np.array([h128({"layer": layer, **r}) for r in recs], np.uint64)
            S.add("osm", ob, oh[:, 0], oh[:, 1], reach)
    if "city.streets.json" in data:
        d, blob = data["city.streets.json"], data.get("city.streets.bin", b"")
        c = d["cell"]
        sb = np.array([(q["i"] * c, q["j"] * c, (q["i"] + 1) * c, (q["j"] + 1) * c) for q in d["squares"]], float).reshape(-1, 4)
        sh = np.array([h128({"square": {k: v for k, v in q.items() if k != "offset"},
                             "blob": hashlib.sha256(blob[q["offset"]:q["offset"] + q["bytes"]]).hexdigest()})
                       for q in d["squares"]], np.uint64).reshape(-1, 2)
        S.add("streets", sb, sh[:, 0], sh[:, 1], reach)
        # (not the file's own `keys`, the squares' keys of its last build: with them in every key a street step that ran
        # made each ground tile stale, 866 built again in 21 min as they were, and no square's key ever held, the
        # file's keys being other ones after each build, #1208)
        S.every("fields", *h128({"city.streets.json": split_fields({k: v for k, v in d.items() if k not in (
            "squares", "keys", *NOT_KEYED["city.streets.json"])})[1]}))
    if "city.geo.json" in data:
        _add_geo(S, data["city.geo.json"], data.get("city.bld.bin", b""), reach)
    if data.get("mesh") is not None:
        V, F, o = data["mesh"]
        _add_mesh(S, V, F, o, reach)
    city = city_tile.City(ROOT)
    city._kept["city.graph.json"] = g
    city._kept["ground"] = dict.fromkeys(data.get("extra tiles", ()), True)
    for i, c in enumerate(S.cells):
        x0, y0, x1, y1 = S.box(c)
        S.s["ground"][i, :2] = h128(sorted(map(tuple, city.ground((x0 - reach, y0 - reach, x1 + reach, y1 + reach)))))
        S.s["ground"][i, 2] = 1
    return S.digests()


def _placed_fields(S, name, rest, reach):
    """A file's fields of no record (split_fields' rest) without those PLACED_FIELDS places: each of their records into
    the tiles its outline reaches, by its hash with the field's name (a record without an outline: every tile's)."""
    if name not in PLACED_FIELDS or PLACED_FIELDS[name][0] not in rest:
        return rest
    field, source, outline = PLACED_FIELDS[name]
    R = rest[field]
    B = np.array([_box(r[outline]) if r.get(outline) else (np.inf,) * 4 for r in R], float).reshape(-1, 4)
    H = np.array([h128({field: r}) for r in R], np.uint64).reshape(-1, 2)
    S.add(source, B, H[:, 0], H[:, 1], reach)
    _every_unplaced(S, source, B, H)
    return {k: v for k, v in rest.items() if k != field}


def _every_unplaced(S, source, B, H):
    """Records of no place (a survey line with a point of none reaches every box: tools/boxed.py line_box) go into
    every tile."""
    bad = ~np.isfinite(np.asarray(B, float)).all(1)
    for k in np.flatnonzero(bad):
        S.every(source, int(H[k, 0]), int(H[k, 1]))


END_NEAR = 0.5   # m: an edge's stretch this near its end holds the end's node and the passes through it
RAIL_REACH = 300.0   # m round a platform: its rail's edges (track_paths.REACH 150 m past the platform's edge, a
                     # platform up to 120 m long)


def _clip(v, step, a, b, box):
    """An edge's entry of a per-edge list cut to its stretch [a, b] (m from its first node): a list by `step` m from
    the stretch's first entry before a to its first after b, with that index; runs [from, to, ...] that overlap it;
    places {x, y} within `box`; a dict of such lists each cut; anything else whole."""
    if isinstance(v, dict):
        return {k: (_clip(x, step, a, b, box) if isinstance(x, list) else x) for k, x in v.items()}
    if not isinstance(v, list) or not v:
        return v
    if step and all(x is None or isinstance(x, (int, float)) for x in v):
        i0, i1 = max(0, int(a // step)), min(len(v) - 1, int(math.ceil(b / step)))
        return [i0, v[i0:i1 + 1]]
    if all(isinstance(r, list) and len(r) >= 2 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)) for r in v):
        return [r for r in v if max(r[0], r[1]) >= a and min(r[0], r[1]) <= b]
    if all(isinstance(r, dict) and "x" in r and "y" in r for r in v):
        return [r for r in v if box[0] <= r["x"] <= box[2] and box[1] <= r["y"] <= box[3]]
    return v


class _Stretches:
    """An edge's stretch within a box and that stretch's entries, hashed (_clip): what a tile's key takes of an edge
    (batch H against batch I, #1044's proof, left 109 tiles stale for a change along a long edge more than 200 m from
    them, the median 321 m, and none of them changed), and a platform's rail of the edges round it. The stretch is
    grown to the known heights on either side, as a gap in them is filled between its two ends (tools/city_tile.py
    track, line_heights.fill_gaps). The edge's ends and the passes through them go with the stretch that holds them; a
    pass names the edge it goes on to by that edge's way out of the node, not its number. Not in it: the DI records an
    edge is drawn from and its length (the ground reads its points)."""

    def __init__(self, g, per, data, node):
        import track_graph
        self.E, self.per, self.node = g["edges"], per, node
        ne = len(self.E["a"])
        self.lines = [shapely.LineString(track_graph.edge_points(g, i)) for i in range(ne)]
        self.steps = {}
        for name in EDGE_FILES:
            if name in data:
                rest = split_fields(data[name], ne)[1]
                for k in per.get(name, {}):
                    self.steps[(name, k)] = rest.get(k.split(".")[0] + ".step") if "." in k else rest.get("step")
        self.zs = (per.get("city.heights.json") or {}).get("z")
        self.zstep = self.steps.get(("city.heights.json", "z")) or 2.0
        self.src = (per.get("graph") or {}).get("src", [None] * ne)
        self.on = [[] for _ in range(ne)]
        P = g.get("passes") or []
        for k in range(0, len(P) - 3, 4):
            (a, ka), (b, kb) = (P[k], P[k + 1]), (P[k + 2], P[k + 3])
            self.on[a].append([ka, self.way_out(b, kb)])
            self.on[b].append([kb, self.way_out(a, ka)])

    def way_out(self, i, end):   # (the unit direction leaving edge i by its end, to 1e-3)
        c = shapely.get_coordinates(self.lines[i])
        p, q = (c[-1], c[-2]) if end else (c[0], c[1])
        d = p - q
        n = float(np.hypot(*d)) or 1.0
        return [round(float(d[0] / n), 3), round(float(d[1] / n), 3)]

    def hash(self, i, rb):
        """(h1, h2) of edge i's stretch within the box rb (x0, y0, x1, y1), None where it does not reach it."""
        line = self.lines[i]
        part = shapely.intersection(line, shapely.box(*rb))
        if part.is_empty:
            return None
        L = line.length
        ss = shapely.line_locate_point(line, shapely.points(shapely.get_coordinates(part)))
        a, b = float(ss.min()), float(ss.max())
        if self.zs is not None and self.zs[i]:
            z, st = self.zs[i], self.zstep
            ia, ib = min(len(z) - 1, int(a // st)), min(len(z) - 1, int(math.ceil(b / st)))
            while ia > 0 and z[ia] is None:
                ia -= 1
            while ib < len(z) - 1 and z[ib] is None:
                ib += 1
            a, b = min(a, ia * st), max(b, ib * st)
        at0, at1 = a <= END_NEAR, b >= L - END_NEAR
        piece = shapely.get_coordinates(substring(line, a, b)) if b > a else np.zeros((0, 2))
        E = self.E
        return h128({"pts": np.round(piece, 3).tolist(),
                     "ends": [self.node(E["a"][i]) if at0 else None, self.node(E["b"][i]) if at1 else None],
                     "passes": sorted(p for p in self.on[i] if (p[0] == 0 and at0) or (p[0] == 1 and at1)),
                     "lists": {f"{f}:{key}": _clip(v[i], self.steps.get((f, key)), a, b, rb)
                               for f, d in self.per.items() if f != "graph" for key, v in d.items()},
                     "src": self.src[i]})


def _add_edges_clipped(S, st, eb, reach):
    """The edges, each tile taking of an edge only its stretch within the tile's reach (_Stretches)."""
    rec, tile = S.spread(eb, reach)
    h1, h2, keep = np.zeros(len(rec), np.uint64), np.zeros(len(rec), np.uint64), np.zeros(len(rec), bool)
    for k, (i, t) in enumerate(zip(rec.tolist(), tile.tolist())):
        x0, y0, x1, y1 = S.box(S.cells[t])
        h = st.hash(i, (x0 - reach, y0 - reach, x1 + reach, y1 + reach))
        if h is not None:
            h1[k], h2[k] = h
            keep[k] = True
    s = S.s["edges"]
    with np.errstate(over="ignore"):
        np.add.at(s[:, 0], tile[keep], h1[keep])
        np.add.at(s[:, 1], tile[keep], h2[keep])
    np.add.at(s[:, 2], tile[keep], np.uint64(1))


FILLS_APPLIED = ("filled", "ramps", "falls")   # (the records whose cells the raster takes: tools/ipr_pits.py load)


def _add_fills(S, d, reach):
    """IPR's pits, ramps and falls that the raster takes (data/ipr.fills.json, tools/ipr_pits.py load: FILLS_APPLIED), each by
    its cells alone ([column, row, height], 1 m each), placed at its point grown by their spread either way. The pits
    and ramps kept as they are, each record's other fields and the file's words are no input of the ground (#1044's
    proof: 120 tiles stale for the fills and their mesh as it was)."""
    B, H = [], []
    for k in FILLS_APPLIED:
        for r in d.get(k) or []:
            c = np.array([q[:2] for q in r.get("cells") or []], float).reshape(-1, 2)
            w = float(np.ptp(c, axis=0).max()) + 1.0 if len(c) else 1.0
            B.append((r["x"] - w, r["y"] - w, r["x"] + w, r["y"] + w))
            H.append(h128(r.get("cells") or []))
    if B:
        H = np.array(H, np.uint64).reshape(-1, 2)
        S.add("fills", np.array(B, float).reshape(-1, 4), H[:, 0], H[:, 1], reach)


def _add_geo(S, d, blob, reach):
    """Geoportál's layers (data/city.geo.json, tools/geoportal.py): the retaining walls, the trees and IPR's LOD2
    buildings by their chunks in data/city.bld.bin, each chunk by its vertices' extent."""
    B, H = [], []
    for w in d.get("walls") or []:
        B.append(_box(w["p"]))
        H.append(h128({"wall": w}))
    for t in d.get("trees") or []:
        B.append((t[0], t[1], t[0], t[1]))
        H.append(h128({"tree": t}))
    bld = d.get("buildings") or {}
    q = bld.get("q", 1.0)
    for c in bld.get("chunks") or []:
        raw = blob[c["v"] * 6:(c["v"] + c["n"]) * 6]
        v = np.frombuffer(raw, "<i2").reshape(-1, 3).astype(float) * q
        B.append((c["o"][0] + v[:, 0].min(), c["o"][1] + v[:, 1].min(), c["o"][0] + v[:, 0].max(), c["o"][1] + v[:, 1].max())
                 if len(v) else (np.inf,) * 4)
        H.append(h128({"chunk": {k: x for k, x in c.items() if k != "v"}, "blob": hashlib.sha256(raw).hexdigest()}))
    if B:
        H = np.array(H, np.uint64).reshape(-1, 2)
        B = np.array(B, float).reshape(-1, 4)
        S.add("geo", B, H[:, 0], H[:, 1], reach)
        _every_unplaced(S, "geo", B, H)
    rest = {k: v for k, v in d.items() if k not in ("walls", "trees", "buildings")}
    rest["buildings"] = {k: v for k, v in bld.items() if k != "chunks"}
    S.every("fields", *h128({"city.geo.json": split_fields(rest)[1]}))


def _add_mesh(S, V, F, o, reach, chunk=2_000_000):
    """The city mesh's triangles (tools/ground_partition.py mesh_in_box reads those whose box meets its box), each
    hashed by its corners' integer coordinates from its least corner on, in chunks."""
    V = np.asarray(V)
    x = o[0] + V[:, 0].astype(float)
    y = o[1] - V[:, 1].astype(float)
    for a in range(0, len(F), chunk):
        T = np.asarray(F[a:a + chunk], np.int64)
        C = V[T].astype(np.int64)                                     # (m, 3, 3)
        key = C[:, :, 0] * 4_000_000_007 + C[:, :, 1] * 1_000_003 + C[:, :, 2]
        first = np.argmin(key, 1)
        C = np.take_along_axis(C, ((first[:, None] + np.arange(3)) % 3)[:, :, None], 1)
        h1, h2 = rows128(C.reshape(len(C), 9))
        tx, ty = x[T], y[T]
        B = np.column_stack([tx.min(1), ty.min(1), tx.max(1), ty.max(1)])
        S.add("terrain", B, h1, h2, reach)


def places(cells, root=ROOT, reach=REACH, mesh=None, size=None, origin=None, name=None, osm=True, leave=()):
    # (mesh=False: no ground, so not the ground's own file either; here, not at the callers', whose code is in their keys)
    return places_of(load(root, mesh, osm, (*leave, FRAME) if mesh is False else leave), cells, reach, size, origin, name)


# ---------------------------------------------------------------- what a block's process read
def reads_of(tracer, modules, packages, out, root=ROOT):
    """What a traced process read (tools/stepcache.py _Tracer; modules and packages as its found() gave them):
    {python, packages, modules, inputs, listings}, each file by its state as the tracer hashed it, data/truth.json by
    the sections read. The folder the tiles are written to (`out`) is no input: a tile's files there are probed and
    removed before they are written. Nor is the heavy jobs' queue (stepcache.QUEUE, #1208)."""
    import stepcache
    o = stepcache.relpath(os.path.abspath(root), out)
    mine = lambda r: o is not None and (r == o or r.startswith(o + "/"))  # noqa: E731
    mods = {r: tracer.hashes.state(r) for r in sorted(modules) if r not in stepcache.QUEUE}
    with tracer.lock:   # (a copy: the process may still be reading, reads_live)
        got, lists = dict(tracer.inputs), list(tracer.lists)
    inputs = {r: s for r, s in sorted(got.items())
              if r not in mods and r not in stepcache.QUEUE and r not in stepcache.DERIVED and r != "." and not mine(r)}
    for r, s in sorted(tracer.found_sections.items()):
        if r in inputs and inputs[r] not in (None, "dir", "?") and not s["all"] and s["keys"] and s["opens"] == s["parses"]:
            inputs[r] = {"sections": s["keys"]}
    # (numpy: imported by the process before its tracer began, and its sums split by its version's kernels)
    return {"python": sys.version.split()[0], "packages": stepcache.versions(sorted({*packages, "numpy"})), "modules": mods,
            "inputs": inputs,
            "listings": {r: stepcache.listing(root, r) for r in sorted(lists) if not mine(r)}}


NOT_READS = ("tools/stepcache.py", "tools/tile_keys.py")   # (the bookkeeping's own modules: no input of what is built)


def reads_live(tracer, out=None, root=ROOT):
    """What a traced process has read so far, its tracer left on (reads_of after found() ends the tracing): a worker
    that builds square after square reports with each square what it read until then, never less than the square's
    own."""
    import stepcache
    r0 = os.path.abspath(root)
    mods, pkgs = set(), set()
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        r = stepcache.relpath(r0, f) if f else None
        if r:
            if r not in NOT_READS:
                mods.add(r)
        elif f and "." not in name and name not in sys.stdlib_module_names and name not in tracer.before:
            pkgs.add(name)
    tracer.found_sections = tracer.sections()
    return reads_of(tracer, mods, pkgs, out, root)


def merged_reads(many):
    """One reads record for what several processes read (reads_of's), each file with the state it was read in; a
    file two read in different states counts as changed now (no state of it is "?")."""
    out = {"python": None, "packages": {}, "modules": {}, "inputs": {}, "listings": {}}
    for r in many:
        if r is None:
            continue
        out["python"] = out["python"] or r.get("python")
        for part in ("packages", "modules", "listings"):
            for k, v in (r.get(part) or {}).items():
                out[part][k] = v if out[part].get(k, v) == v else "?"
        for k, v in (r.get("inputs") or {}).items():
            have = out["inputs"].get(k)
            if isinstance(v, dict) and isinstance(have, dict):
                secs = dict(have["sections"])
                for name, h in v["sections"].items():
                    secs[name] = h if secs.get(name, h) == h else "?"
                out["inputs"][k] = {"sections": secs}
            elif have is None:
                out["inputs"][k] = v
            elif have != v:
                out["inputs"][k] = "?"
    return out


def reads_hash(reads):
    return hashlib.sha256(json.dumps(reads, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def changed_reads(reads, root=ROOT, hashes=None):
    """What of a block's reads differs now: [reasons] (empty: none)."""
    import stepcache
    hashes = hashes or stepcache.Hashes(root, os.path.join(stepcache.cache_dir(root), "hashes.json"))
    out = []
    if reads.get("python") != sys.version.split()[0]:
        out.append(f"python {reads.get('python')}")
    now = stepcache.versions(sorted(reads.get("packages") or {}))
    out += [f"package {k}" for k, v in sorted((reads.get("packages") or {}).items()) if now.get(k) != v]
    out += [f"code {r}" for r, h in reads.get("modules", {}).items() if r not in stepcache.QUEUE and hashes.state(r) != h]
    for r, s in reads.get("inputs", {}).items():
        if r in stepcache.QUEUE or r in stepcache.DERIVED or r in PLACED or r.startswith(PLACED_UNDER) or r in NOT_GROUND:
            continue
        if isinstance(s, dict):
            try:
                with open(os.path.join(root, r), encoding="utf-8") as f:
                    whole = json.load(f)
            except (OSError, ValueError):
                whole = None
            if not isinstance(whole, dict) or any(
                    (stepcache.section_hash(whole[k]) if k in whole else None) != h for k, h in s["sections"].items()):
                out.append(f"input {r}")
        elif hashes.state(r) != s:
            out.append(f"input {r}")
    out += [f"listing {r}" for r, h in reads.get("listings", {}).items() if stepcache.listing(root, r) != h]
    return out


# ---------------------------------------------------------------- the planner
def load_keys(gdir):
    try:
        with open(os.path.join(gdir, KEYS), encoding="utf-8") as f:
            k = json.load(f)
        return k if k.get("format") == FORMAT else {"format": FORMAT, "tiles": {}, "reads": {}}
    except (OSError, ValueError):
        return {"format": FORMAT, "tiles": {}, "reads": {}}


def save_keys(gdir, keys):
    """keys.json whole (a temporary name, then renamed), the reads no tile names left out."""
    used = {t["reads"] for t in keys["tiles"].values()}
    keys["reads"] = {k: v for k, v in keys["reads"].items() if k in used}
    os.makedirs(gdir, exist_ok=True)
    p = os.path.join(gdir, KEYS)
    tmp = f"{p}.{os.getpid()}.part"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(keys, f, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, p)


def note_block(keys, names, now, reads):
    """The tiles `names` of a block built: their places now and the block's reads."""
    h = reads_hash(reads)
    keys["reads"][h] = reads
    for t in names:
        keys["tiles"][t] = {"places": now[t], "reads": h}


def stale(names, now, keys, root=ROOT):
    """{tile: [reasons]} of the tiles whose key differs from the one written when they were built; a tile not built
    has the reason "not built"."""
    seen, out = {}, {}
    for t in names:
        k = keys["tiles"].get(t)
        if k is None:
            out[t] = ["not built"]
            continue
        why = [f"places {s}" for s in SOURCES if k["places"].get(s) != now[t].get(s)]
        r = k["reads"]
        if r not in seen:
            seen[r] = changed_reads(keys["reads"][r], root) if r in keys["reads"] else ["no reads"]
        why += seen[r]
        if why:
            out[t] = why
    return out
