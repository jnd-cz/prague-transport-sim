# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's placed objects cut to its 500 m tiles, each with the height of the ground it stands on (#715 stage D,
#31): what the page draws a tile's street detail and furniture from, so that Start needs only the window's tiles.

    python -P -E tools/tile_features.py    # data/tiles/TILE.features.bin, their part of data/tiles.json, the measure

**From** the city's feature layer (data/city.features.json, tools/features.py --city: the covers, inlets and hydrants,
the benches, bins, stands, bollards and railings, the lights, poles, signs and shelters; 312,639 records on batch L's
data) and the ground of the city's tiles (data/tiles/TILE.ground.bin).

**What the build now gives, that the page asked of the ground per record at load** (src/streets.js buildStreetDetail,
src/furniture.js buildFurniture: `ground.surface(x, y)` for each of a line's records, and the track's height for a
cover between the rails): `gz`, the height of the tiles' ground under the record: the highest triangle there, the bed
of a paved track among them (so a cover between the rails lies on the bed with no rule of its own); null off the
tiles' ground.

**A shelter's stop by name** (#1058): `name`, the timetable's name of its `stop` (data/city.stops.json), beside it,
for the name on its fascia (src/platforms.js buildShelters): a tile has no line's platforms to look it up in.

**Where a record goes:** to the tile its point lies in. Every kind goes, drawn yet or not, so that a kind the page
learns to draw needs no build.

**A tile's file** (tools/tile_file.py), beside its ground's: the header is a feature file of the tile's records
(`version`, `groups`: each group's columns as data/city.features.json has them, cut to the tile, with `gz`); no payload.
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "features"
KEYS = ("kind", "source", "mount")   # a group's own; every other key that is a list as long as its `id` is a column


def columns(group):
    """The names of a group's per-record columns (`xy` holds two numbers a record)."""
    n = len(group["id"])
    return [k for k, v in group.items() if k != "xy" and isinstance(v, list) and len(v) == n]


def stop_names(root=ROOT):
    """{GTFS stop id: its name} of data/city.stops.json; {} without it."""
    path = os.path.join(root, "data", "city.stops.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {s["id"]: s["name"] for s in json.load(f)["stops"] if s.get("id") and s.get("name")}


def cut(features, ground, T, E0, N0, names=None):
    """{(e, n): [groups]}: each group's records by the tile of their point, in the group's order, with `gz`, and a
    group with a `stop` column its stops' `name` from `names` ({id: name})."""
    out = defaultdict(list)
    # (the ground under every record asked once, tile by tile: a group at a time it read each tile's ground again for
    # each of the 35 groups, 407 s for the city)
    groups = [g for g in features["groups"] if len(g["id"])]
    every = np.concatenate([np.asarray(g["xy"], float).reshape(-1, 2) for g in groups]) if groups else np.zeros((0, 2))
    zs = ground(every[:, 0], every[:, 1])
    at = 0
    for g in groups:
        n = len(g["id"])
        xy = np.asarray(g["xy"], float).reshape(-1, 2)
        z = zs[at:at + n]
        at += n
        ke = np.floor((xy[:, 0] + E0) / T).astype(int)
        kn = np.floor((xy[:, 1] + N0) / T).astype(int)
        cols = columns(g)
        by = defaultdict(list)
        for i, key in enumerate(zip(ke.tolist(), kn.tolist())):
            by[key].append(i)
        for key, idx in by.items():
            part = {k: v for k, v in g.items() if k != "xy" and k not in cols}
            part["xy"] = [v for i in idx for v in g["xy"][2 * i:2 * i + 2]]
            for c in cols:
                part[c] = [g[c][i] for i in idx]
            part["gz"] = [round(float(z[i]), 2) if math.isfinite(z[i]) else None for i in idx]
            if "stop" in cols and names is not None:
                part["name"] = [names.get(s) if s else None for s in part["stop"]]
            out[key].append(part)
    return out


def write(out, graph, version, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    os.makedirs(os.path.join(root, "data", "tiles"), exist_ok=True)
    keep, sizes, total = set(), [], 0
    for (e, n), groups in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        count = sum(len(g["id"]) for g in groups)
        blob = tile_file.pack({"tile": name, "layer": LAYER, "graph": graph, "version": version, "groups": groups}, b"")
        with replacing(tile_file.path(name, LAYER, root), "wb") as fh:
            fh.write(blob)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": count}
        sizes.append(len(blob))
        total += count
    for f in os.listdir(os.path.join(root, "data", "tiles")):    # (a tile with no record now: its old file)
        if f.endswith(f".{LAYER}.bin") and f not in keep:
            os.remove(os.path.join(root, "data", "tiles", f))
    index.setdefault("layers", {})[LAYER] = {"version": version}
    import sources
    index["provenance"] = sources.stamp("tile_features.py", prev=index.get("provenance"), lists={
        "features": sources.single("furniture", "dtmpoints", total, "features, cut to the tiles, on the tiles' ground")}, root=root)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    with open(os.path.join(ROOT, "data", "city.features.json"), encoding="utf-8") as f:
        features = json.load(f)
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if features.get("graph") not in (None, index.get("graph")):
        sys.exit(f"data/city.features.json is of graph {features.get('graph')}, data/tiles.json of {index.get('graph')}: python -P -E tools/rebuild.py")
    from tile_objects import CityGround
    T, (E0, N0) = index["tile"], index["origin"]
    names = stop_names()
    out = cut(features, CityGround(index), T, E0, N0, names)
    sizes = write(out, index.get("graph"), features["version"], index)
    kinds = Counter()
    off = Counter()
    for groups in out.values():
        for g in groups:
            kinds[g["kind"]] += len(g["id"])
            off[g["kind"]] += sum(1 for v in g["gz"] if v is None)
    n = sum(kinds.values())
    s = sorted(sizes)
    print(f"features: {n} records of {len(kinds)} kinds over {len(out)} tiles; {sum(off.values())} off the tiles' ground "
          f"({', '.join(f'{k} {v}' for k, v in off.most_common(4))})")
    stops = [v for gs in out.values() for g in gs if "name" in g for v in zip(g["stop"], g["name"])]
    print(f"  stops named: {sum(1 for s, n in stops if n)} of the {sum(1 for s, _ in stops if s)} records with a stop "
          f"({len(names)} stops in data/city.stops.json)")
    print(f"  files: {sum(s) / 1e6:.1f} MB in all, a tile {s[len(s) // 2] / 1000:.1f} kB median, {s[int(len(s) * 0.9)] / 1000:.1f} kB "
          f"at the 90th percentile, {s[-1] / 1000:.1f} kB at most; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
