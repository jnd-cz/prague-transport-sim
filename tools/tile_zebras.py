# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pedestrian crossings' zebra paint cut to the city's 500 m tiles, each bar on the tiles' ground (#1059, #31).

    python -P -E tools/tile_zebras.py    # data/tiles/TILE.zebras.bin, their part of data/tiles.json, the measure

A line's world paints them at every start along its own roads (src/streets.js buildZebras): 0.5 m bars every metre
along OSM's painted crossing ways, 3 m long across the walking direction, none on a tram track (as in Prague), each
corner at the ground's height there. Here the same rule runs once for every painted crossing within reach of a track
of the city (tools/city_osm.py city_roads: a road record's `z`), on the tiles' own ground, so that Start needs only
the window's tiles' bars.

**A signalled crossing OSM maps as a node alone** (`crossing=traffic_signals`, or `highway=traffic_signals` with
`traffic_signals=crossing`, not on a tram way: a line's `peds`, tools/osm_signals.py) with no painted crossing way
within WAY_NEAR m gets one made, as the page makes it: across the nearest car road of ROAD_MIN m or wider within
ROAD_NEAR m, kerb to kerb (Palackého náměstí: the two crossings from the island over the road had no paint).

**Where a bar goes:** to the tile its middle lies in. One with a corner off the tiles' ground is left out.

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


def cut(ways, track_dist, ground, T, E0, N0):
    """{(e, n): (bars, 4, 3) corners with their heights}, and the counts. `track_dist(xy)`: each point's distance to
    the nearest track; `ground(xs, ys)`: heights, NaN off the tiles."""
    B = [b for w in ways for b in bars(w)]
    counts = {"ways": len(ways), "bars": len(B), "on a track": 0, "off the ground": 0}
    if not B:
        return {}, counts
    mid = np.array([b[0] for b in B])
    ends = np.array([b[1] for b in B]).reshape(-1, 2)
    on = (track_dist(mid) < OFF_TRACK) | (track_dist(ends).reshape(-1, 2) < OFF_TRACK_END).any(axis=1)
    counts["on a track"] = int(on.sum())
    C = np.array([b[2] for b in B])[~on]                     # (n, 4, 2)
    mid = mid[~on]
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


def write(out, graph, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    os.makedirs(os.path.join(root, "data", "tiles"), exist_ok=True)
    keep, sizes = set(), []
    for (e, n), Q in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = zebras_file(name, graph, Q, box)
        with replacing(tile_file.path(name, LAYER, root), "wb") as fh:
            fh.write(blob)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": int(len(Q))}
        sizes.append(len(blob))
    for f in os.listdir(os.path.join(root, "data", "tiles")):    # (a tile with no bar now: its old file)
        if f.endswith(f".{LAYER}.bin") and f not in keep:
            os.remove(os.path.join(root, "data", "tiles", f))
    index.setdefault("layers", {})[LAYER] = {"over": OVER}
    import sources
    index["provenance"] = sources.stamp("tile_zebras.py", prev=index.get("provenance"), lists={
        "zebras": sources.single("crossings", "osm", sum(len(q) for q in out.values()), "bars of OSM's painted crossings, on the tiles' ground")})   # (the checkout's snapshot: OSM's extract is dated from it)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    import shapely
    import city_osm
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    t0 = time.time()
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    graph, roads, _ = city_osm.city_roads()
    if index.get("graph") != graph:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph}: python -P -E tools/rebuild.py")
    ways = [r["p"] for r in roads if r.get("z") and len(r["p"]) >= 2]
    peds = signalled()
    extra = made(peds, ways, roads)
    ways += extra
    _, tracks = city_osm.city_tracks()
    tree = shapely.STRtree(tracks)

    def track_dist(xy):
        _, d = tree.query_nearest(shapely.points(np.asarray(xy, float)), return_distance=True, all_matches=False)
        return d
    T, (E0, N0) = index["tile"], index["origin"]
    out, counts = cut(ways, track_dist, tile_objects.CityGround(index), T, E0, N0)
    sizes = write(out, graph, index)
    s = sorted(sizes)
    print(f"zebras: {counts['ways']} painted crossings ({len(extra)} of them made for {len(peds)} signalled nodes), {counts['bars']} bars; {counts['on a track']} on a track and "
          f"{counts['off the ground']} off the tiles' ground left out; {counts.get('drawn', 0)} bars over {len(out)} tiles")
    if s:
        print(f"  files: {sum(s) / 1e6:.2f} MB in all, a tile {s[len(s) // 2] / 1e3:.1f} kB median, {s[-1] / 1e3:.1f} kB at most; {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
