# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pedestrian crossings' zebra paint cut to the city's 500 m tiles, each bar on the tiles' ground (#1059, #31).

    python -P -E tools/tile_zebras.py    # the tiles' zebras layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure
    python -P -E tools/tile_zebras.py --plan   # the tiles whose key changed, and why (--all: build every tile)

A line's world paints them at every start along its own roads (src/streets.js buildZebras): 0.5 m bars every metre
along OSM's painted crossing ways, 3 m long across the walking direction, none on a tram track but where a photo
shows them, each corner at the ground's height there. Here the same rule runs once for every painted crossing within reach of a track
of the city (tools/city_osm.py city_roads: a road record's `z`), on the tiles' own ground, so that Start needs only
the window's tiles' bars.

**A signalled crossing OSM maps as a node alone** (`crossing=traffic_signals`, or `highway=traffic_signals` with
`traffic_signals=crossing`, not on a tram way: a line's `peds`, tools/osm_signals.py) with no painted crossing way
within WAY_NEAR m gets one made, as the page makes it: across the nearest car road of ROAD_MIN m or wider within
ROAD_NEAR m, kerb to kerb (Palackého náměstí: the two crossings from the island over the road had no paint).

**On a tram track** a crossing's bars are drawn only where a photo shows them (data/truth.json `zebraTracks`, by OSM's
way): some of Prague's are painted across the tracks and some are not, and no source says which (the maintainer,
2026-12-23, #1487). Every other crossing keeps the rule. A fact whose way is no painted crossing here any more, or lies
FACT_OFF m or more from where it was read, is said and not used.

**Where a bar goes:** to the tile its middle lies in. One with a corner off the tiles' ground is left out.

**A tile is built again only when its key changed** (tools/layer_keys.py, #1243): its bars' corners in plan, as
`placed` lays them, and the ground of the tiles they stand on, by its files' digests. Reading OSM's ways takes most of
a run; laying the bars on the ground the rest.

**A tile's file** (tools/tile_file.py), beside its ground's: the header holds the origin `o` [x, y, z] (the tile's
middle, the bars' mean height) and `bars`, how many; the payload Float32 x, y, z of a bar's four corners in turn
(the walking direction's left behind, left ahead, right ahead, right behind), from `o`, the z OVER m over the ground.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "zebras"
STEP = 0.5          # m: a crossing way is walked in pieces this long; a bar is one piece
PERIOD = 1.0        # m: a bar on the first half of each
FIRST = 0.4         # m from the way's start: no bar before it
HALF = 1.5          # m: a bar reaches this far either side of the way (3 m across the walking direction)
OVER = 0.135        # m over the ground the paint is drawn (src/streets.js)
OFF_TRACK = 1.75    # m: no bar with its middle this near a track's line ...
OFF_TRACK_END = 1.6  # ... or an end this near
FACT_OFF = 15.0     # m: a way this far from where its fact was read is another crossing now
WAY_NEAR = 4.0      # m: a signalled node this near a painted crossing way has its paint
ROAD_NEAR, ROAD_MIN = 6.0, 5.0   # m: the road a made crossing goes across: this near the node, this wide or wider


def seg_near(p, x, y):
    """(the distance of (x, y) from a polyline, the unit heading of its nearest segment)."""
    best = (math.inf, 0.0, 0.0)
    for i in range(1, len(p)):
        (ax, ay), (bx, by) = p[i - 1], p[i]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
        d = math.hypot(ax + dx * t - x, ay + dy * t - y)
        if d < best[0]:
            ln = math.sqrt(l2)
            best = (d, dx / ln, dy / ln)
    return best


def made(peds, ways, roads):
    """The crossing ways made for signalled nodes [(x, y)] with no painted way near: [[(x, y), (x, y)]]. `roads`:
    the city's road records (tools/city_osm.py road: p, w, c, f, t)."""
    import shapely
    wtree = shapely.STRtree([shapely.LineString(w) for w in ways]) if ways else None
    car = [r for r in roads if r.get("c") and not r.get("f") and not r.get("t") and r.get("w", 0) >= ROAD_MIN and len(r["p"]) >= 2]
    rtree = shapely.STRtree([shapely.LineString(r["p"]) for r in car]) if car else None
    out = []
    for x, y in peds:
        pt = shapely.Point(x, y)
        if wtree is not None and len(wtree.query(pt, predicate="dwithin", distance=WAY_NEAR - 1e-9)):
            continue
        best = None
        for j in (rtree.query(pt, predicate="dwithin", distance=ROAD_NEAR - 1e-9).tolist() if rtree is not None else []):
            d, hx, hy = seg_near(car[j]["p"], x, y)
            if d < ROAD_NEAR and (best is None or d < best[0]):
                best = (d, hx, hy, car[j]["w"] / 2)
        if best is None:
            continue
        _, hx, hy, half = best
        cx, cy = -hy, hx
        out.append([(x - cx * half, y - cy * half), (x + cx * half, y + cy * half)])
    return out


def signalled(root=ROOT):
    """OSM's signalled pedestrian crossings near the city's tracks that are no tram way's node: [(x, y)]."""
    import shapely
    import city_osm
    import osm_local
    from geo import Frame
    F = Frame()
    _, tracks = city_osm.city_tracks(root)
    tree = shapely.STRtree(tracks)
    tram = {n for w in osm_local.ways(lambda t: t.get("railway") == "tram") for n in (w.get("nodes") or [])}

    def ped(t):
        return t.get("crossing") == "traffic_signals" or (t.get("highway") == "traffic_signals" and t.get("traffic_signals") == "crossing")
    out = []
    for n in osm_local.nodes(ped):
        if n.get("id") in tram or not ped(n.get("tags", {})) or n.get("tags", {}).get("railway") == "tram_crossing":
            continue
        x, y = (float(v) for v in F.xy(n["lat"], n["lon"]))
        if len(tree.query(shapely.Point(x, y), predicate="dwithin", distance=city_osm.ROAD_REACH)):   # (as far as the roads they cross)
            out.append((x, y))
    return out


def densify(p, step=STEP):
    out = [tuple(p[0])]
    for i in range(1, len(p)):
        (ax, ay), (bx, by) = p[i - 1], p[i]
        n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / step))
        out += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(1, n + 1)]
    return out


def bars(way):
    """A crossing way's bars as the page lays them: [(the middle (x, y), its two ends, its four corners in plan)]."""
    path, out, acc = densify(way), [], 0.0
    for i in range(1, len(path)):
        a, b = path[i - 1], path[i]
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
        acc += ln
        if acc % PERIOD > 0.5 or acc < FIRST:
            continue
        hx, hy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        nx, ny = -hy * HALF, hx * HALF
        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        out.append((c, ((c[0] + nx, c[1] + ny), (c[0] - nx, c[1] - ny)),
                    ((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny))))
    return out


def painted_over(ids, ways, root=ROOT):
    """The places in `ways` of the crossings a photo shows painted across the tracks (data/truth.json `zebraTracks`).
    ids: each way's OSM id (None for a made one); OSM's way cut in two is both. A fact that finds no crossing ends the
    run: OSM drew the way anew, and the zebra would lose its bars unseen."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        facts = json.load(f).get("zebraTracks", {}).get("ways", [])
    out, lost = set(), []
    for f in facts:
        mine = {k for k, i in enumerate(ids) if i == f["id"] and seg_near(ways[k], *f["at"])[0] < FACT_OFF}
        if not mine:
            lost.append(f"{f['id']} at {f['at']}")
        out |= mine
    if lost:
        raise SystemExit(f"zebras: data/truth.json zebraTracks: no painted crossing of that way within {FACT_OFF:.0f} m: {'; '.join(lost)}. "
                         "Name the way that is there now")
    return out


def placed(ways, track_dist, T, E0, N0, over=()):
    """The bars off the tracks: (their corners in plan (n, 4, 2), their middles (n, 2), the tiles their middles lie in
    (n, 2) ints), and the counts. `track_dist(xy)`: each point's distance to the nearest track. over: the places in
    `ways` of those whose bars cross the tracks (`painted_over`)."""
    B, free = [], []
    for k, w in enumerate(ways):
        mine = bars(w)
        B += mine
        free += [k in over] * len(mine)
    counts = {"ways": len(ways), "bars": len(B), "on a track": 0, "off the ground": 0, "painted over a track": 0}
    if not B:
        return np.zeros((0, 4, 2)), np.zeros((0, 2)), np.zeros((0, 2), int), counts
    mid = np.array([b[0] for b in B])
    ends = np.array([b[1] for b in B]).reshape(-1, 2)
    on = (track_dist(mid) < OFF_TRACK) | (track_dist(ends).reshape(-1, 2) < OFF_TRACK_END).any(axis=1)
    free = np.array(free, bool)
    counts["painted over a track"] = int((on & free).sum())
    on &= ~free
    counts["on a track"] = int(on.sum())
    C = np.array([b[2] for b in B])[~on]                     # (n, 4, 2)
    mid = mid[~on]
    tl = np.column_stack([np.floor((mid[:, 0] + E0) / T), np.floor((mid[:, 1] + N0) / T)]).astype(int)
    return C, mid, tl, counts


def keyed(C, tl, index, T, E0, N0):
    """{(e, n): {part: digest}} of every tile a bar lies in (tools/layer_keys.py): its bars' corners in plan, the
    ground of the tiles they stand on, the graph."""
    import layer_keys
    G, out = layer_keys.ground(index), {}
    for e, n in sorted(set(map(tuple, tl.tolist()))):
        Q = C[(tl[:, 0] == e) & (tl[:, 1] == n)]
        on = sorted({(math.floor((x + E0) / T), math.floor((y + N0) / T)) for x, y in Q.reshape(-1, 2).tolist()})
        out[(e, n)] = {"bars": layer_keys.hash_of(Q), "ground": layer_keys.hash_of([[*c, G.get(c)] for c in on]),
                       "graph": index.get("graph")}
    return out


def cut(ways, track_dist, ground, T, E0, N0, only=None, over=()):
    """{(e, n): (bars, 4, 3) corners with their heights}, and the counts. `track_dist(xy)`: each point's distance to
    the nearest track; `ground(xs, ys)`: heights, NaN off the tiles. only: these tiles' bars alone. over: as `placed`."""
    C, mid, tl, counts = placed(ways, track_dist, T, E0, N0, over)
    if not len(C):
        return {}, counts
    if only is not None:
        m = np.array([(e, n) in only for e, n in tl.tolist()], bool)
        C, mid = C[m], mid[m]
    z = ground(C[:, :, 0].ravel(), C[:, :, 1].ravel()).reshape(-1, 4)
    ok = np.isfinite(z).all(axis=1)
    counts["off the ground"] = int((~ok).sum())
    C, z, mid = C[ok], z[ok] + OVER, mid[ok]
    out = {}
    ke, kn = np.floor((mid[:, 0] + E0) / T).astype(int), np.floor((mid[:, 1] + N0) / T).astype(int)
    for e, n in sorted(set(zip(ke.tolist(), kn.tolist()))):
        m = (ke == e) & (kn == n)
        out[(e, n)] = np.concatenate([C[m], z[m][:, :, None]], axis=2)
    counts["drawn"] = int(len(C))
    return out, counts


def zebras_file(name, graph, Q, box):
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(Q[:, :, 2].mean()), 2)]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "bars": int(len(Q))}
    return tile_file.pack(header, (Q - np.asarray(o)).astype("<f4").tobytes())


def write(out, graph, index, root=ROOT, kept=None):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): ([bytes a tile], the tiles
    built {name: {layer: entry}}, their files {digest: bytes}). kept: {name: ((e, n), entry, file)} of the tiles not
    built, written as they are."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes, built, blobs = set(), [], {}, {}
    for (e, n), Q in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = zebras_file(name, graph, Q, box)
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": int(len(Q))}
        sizes.append(len(blob))
        built[name], blobs[entry[LAYER]["digest"]] = {LAYER: entry[LAYER]}, blob
    for name, ((e, n), e_, blob) in sorted((kept or {}).items()):
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = dict(e_)
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no bar now: its old file)
    index.setdefault("layers", {})[LAYER] = {"over": OVER}
    import sources
    index["provenance"] = sources.stamp("tile_zebras.py", prev=index.get("provenance"), lists={
        "zebras": sources.single("crossings", "osm", sum(e[LAYER]["count"] for e in entries.values() if LAYER in e), "bars of OSM's painted crossings, on the tiles' ground")})   # (the checkout's snapshot: OSM's extract is dated from it)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes, built, blobs


def main():
    import shapely
    import city_osm
    import geo as G
    import layer_keys
    import stepcache
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="build every tile, whatever its key (tools/layer_keys.py)")
    ap.add_argument("--plan", action="store_true", help="say which tiles' keys changed and why; build nothing")
    ap.add_argument("--tiles", default="", help="build these tiles too (names, comma-separated): a check of the keys' reach")
    a = ap.parse_args()
    t0 = time.time()
    tr = None
    if not a.plan:   # (what the run reads: the tiles' keys, tools/layer_keys.py reads)
        tr = stepcache._Tracer(ROOT, os.path.join(tile_file.layers_dir(ROOT), "tile_zebras.trace"))
        tr.install()
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    graph, roads, _ = city_osm.city_roads()
    if index.get("graph") != graph:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph}: python -P -E tools/rebuild.py")
    painted = [r for r in roads if r.get("z") and len(r["p"]) >= 2]
    ways = [r["p"] for r in painted]
    peds = signalled()
    extra = made(peds, ways, roads)
    ways += extra
    over = painted_over([r.get("id") for r in painted] + [None] * len(extra), ways)
    _, tracks = city_osm.city_tracks()
    tree = shapely.STRtree(tracks)

    def track_dist(xy):
        _, d = tree.query_nearest(shapely.points(np.asarray(xy, float)), return_distance=True, all_matches=False)
        return d
    T, (E0, N0) = index["tile"], index["origin"]
    C, _, tl, _ = placed(ways, track_dist, T, E0, N0, over)
    deps = keyed(C, tl, index, T, E0, N0)
    taken = layer_keys.taken(tr) if tr else ()
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    names = {c: names.get(c) or G.tile_name(*c) for c in deps}
    dd = {names[c]: v for c, v in deps.items()}
    K = layer_keys.Keys("tile_zebras")
    keys, stale = layer_keys.plan(K, dd, a.all, [t for t in a.tiles.split(",") if t], "tile_zebras")
    if a.plan:
        for t, ws in sorted(stale.items())[:40]:
            print(f"  {t}: {'; '.join(ws)}")
        if len(stale) > 40:
            print(f"  and {len(stale) - 40} more")
        return 0
    only = {c for c in deps if names[c] in stale}
    out, counts = cut(ways, track_dist, tile_objects.CityGround(index), T, E0, N0, only=None if len(only) == len(deps) else only, over=over)
    at = {names[c]: c for c in deps}
    kept = {t: (at[t], e, b) for t, (e, b) in layer_keys.kept(K, dd, stale, LAYER).items()}
    sizes, built, blobs = write(out, graph, index, kept=kept)
    modules, pkgs, _, missing = tr.found()
    if missing:
        raise SystemExit(f"tile_zebras: {missing} child process(es) left no trace")
    K.note(sorted(stale), keys, dd, layer_keys.reads(tr, modules, pkgs, taken=taken), built, blobs)
    K.k["tiles"] = {t: v for t, v in K.k["tiles"].items() if t in keys}   # (a tile no bar lies in now: no key)
    K.save()
    print(f"{len(only)} of {len(deps)} tiles built, {len(kept)} kept as they were")
    s = sorted(sizes)
    print(f"zebras: {counts['ways']} painted crossings ({len(extra)} of them made for {len(peds)} signalled nodes), {counts['bars']} bars; {counts['painted over a track']} "
          f"painted over a track at {len(over)} crossings (data/truth.json), {counts['on a track']} on a track and "
          f"{counts['off the ground']} off the tiles' ground left out; {counts.get('drawn', 0)} bars over {len(out)} tiles")
    if s:
        print(f"  files: {sum(s) / 1e6:.2f} MB in all, a tile {s[len(s) // 2] / 1e3:.1f} kB median, {s[-1] / 1e3:.1f} kB at most; {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
