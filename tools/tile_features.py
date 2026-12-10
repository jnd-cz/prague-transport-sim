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

**A support stands on its track's structure** (#1174): the tiles' ground holds one level a place, so under a bridge it is
the ground below the deck, and a catenary pole there stood from the river or the valley up to the wire (455 of the
city's 11,256 more than 2 m under their own rail on batch N's data, 144 of them on the Barrandov line's viaducts). A support
carries a track (`edge`, `span`: m along it): where that track's top of rail (data/city.heights.json) stands more than
STAND m over the ground under the support, the support stands on the track's structure, its foot FOOT m under the rail,
and its `on` says so (`track`; `ground` where it stands on the ground; a tile's group has the column where one of its
records stands off the ground). A support whose rail is more than STAND m *under*
the ground there keeps the ground's height and is counted (110 on batch N's data, 75 of them surveyed: a pole on a
slope or a wall's top above its track, or by a track under a structure, where no pole is drawn); the page hangs the
span from such a pole (src/tileOverhead.js anchorZ). A wall rosette hangs at its
span's height (src/tileOverhead.js), so its `gz` is the ground's.

**A point on a deck** (#1174): the survey's points (covers, inlets, lights, poles, signs) carry no level, and a point
inside a deck's outline (the survey's areas of level 1 or more, as the page reads them: tools/zps_decks.py PageDecks)
may lie on the deck or on the street under it. Where the deck stands more than DECK_OVER m over the tiles' ground there
(2,038 records on batch N's data, the deck a median 8.7 m up), the record stands on the deck (DECK_LIFT over it, `on`:
`deck`) where data/truth.json's `deckPoints` says so, or where under the deck is the water or no surveyed surface
(`open`: 792; src/terrain.js deckOver's rule for a line's own world, #1138); where the survey has a street under the
deck too (`street`: 1,246) it keeps the ground's until the review set by rule and sample (tools/deck_points_review.py)
calibrates a rule for it. Each decision is counted by the record's group (GROUPS).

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
SUPPORTS = ("catenary_pole",)        # the kinds that stand on their track's structure where it is over the ground
STAND = 2.0     # m: a support's rail this far over the ground under it: it stands on the track's structure (#1174)
FOOT = 0.5      # m: such a support's foot under its rail: inside the deck or the bed the track lies on
DECK_OVER = 2.0  # m: a deck this far over the tiles' ground under a point: the point may lie on it (#1174)
DECK_LIFT = 0.02  # m: a point on a deck lies this far over it (src/terrain.js deckOver)
GROUPS = {   # a kind's group, for the decisions on decks and the review set's classes (tools/deck_points_review.py)
    **dict.fromkeys(("manhole", "valve_cap", "hydrant_cap", "gutter_inlet"), "cover"),
    **dict.fromkeys(("light_on_pole", "decorative_light_on_pole"), "light"),
    **dict.fromkeys(("pole", "traffic_sign", "signal", "stop_sign", "light_signal", "bollard", "pole_low_voltage",
                     "warning_beacon", "lattice_mast"), "post"),
}
# (their own rules, a wall's, the air's)
NOT_ON_DECKS = ("catenary_pole", "wall_rosette", "catenary_node", "light_on_building", "signal_on_building")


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


def rails(heights):
    """rail(edge, m): the top of rail m metres along an edge (data/city.heights.json: every `step` m from the edge's
    first node), None where the edge has none."""
    import tile_tracks
    step, Z, edges = heights["step"], heights["z"], {}

    def rail(e, m):
        if e is None or m is None or not 0 <= int(e) < len(Z):
            return None
        e = int(e)
        if e not in edges:
            edges[e] = tile_tracks.heights_of(Z[e])
        z = edges[e]
        if not z:
            return None
        k = max(m / step, 0.0)
        i = int(k)
        return z[-1] if i >= len(z) - 1 else z[i] + (z[i + 1] - z[i]) * (k - i)
    return rail


def stand(g, z, rail, log=None):
    """A support group's heights where it stands on its track's structure (STAND, FOOT): (heights, its `on` column).
    `log`: a Counter of the decisions by source ("track", "over": more than STAND m under the ground there, kept)."""
    z = np.array(z, float)
    on = ["ground"] * len(z)
    for i, (e, m) in enumerate(zip(g.get("edge") or [None] * len(z), g.get("span") or [None] * len(z))):
        r = rail(e, m) if rail else None
        if r is None or not math.isfinite(z[i]):
            continue
        if r - z[i] > STAND:
            z[i], on[i] = r - FOOT, "track"
            if log is not None:
                log["track", g.get("source")] += 1
        elif log is not None and z[i] - r > STAND:
            log["over", g.get("source")] += 1
    return z, on


class Decks:
    """The survey's decks over the tiles' ground (#1174): data/city.dtm.json's areas, the decks as the page reads them
    (tools/zps_decks.py PageDecks) and the level-0 areas under them."""

    def __init__(self, areas):
        import shapely
        import zps_decks
        self.decks = zps_decks.PageDecks(areas)
        polys, self.cls0 = [], []
        for a in areas:
            if a["l"] == 0 and len(a.get("r") or ()) >= 3:
                p = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or () if len(h) >= 3]).buffer(0)
                if not p.is_empty:
                    polys.append(p)
                    self.cls0.append(a["c"])
        self.tree0 = shapely.STRtree(polys)

    def over(self, x, y, gz):
        """Per point: None, or (the deck's class, its height, `open` or `street`, its index in self.decks) where the highest
        deck holding the point stands more than DECK_OVER m over `gz`: `open` where under it the survey has the water or no
        area, else `street`."""
        import shapely
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = [None] * len(x)
        cands = self.decks.candidates(x, y)
        at = [i for i, c in enumerate(cands) if c and math.isfinite(gz[i]) and max(z for _, z in c) - gz[i] > DECK_OVER]
        if not at:
            return out
        pi, gi = self.tree0.query(shapely.points(x[at], y[at]), predicate="within")
        under = defaultdict(set)
        for i, j in zip(pi.tolist(), gi.tolist()):
            under[at[i]].add(self.cls0[j])
        for i in at:
            j, z = max(cands[i], key=lambda jz: jz[1])
            u = under.get(i)
            out[i] = (self.decks.cls[j], z, "open" if not u or "water" in u else "street", j)
        return out


def on_decks(g, xy, z, decks, facts=None, log=None):
    """A group's heights where its records lie on a deck (Decks.over): (heights, its `on` column, or None where none
    does). `facts`: {record id: "deck" or "ground"} (data/truth.json deckPoints); `log`: a Counter of the decisions
    (on, why, group)."""
    if decks is None or g["kind"] in NOT_ON_DECKS:
        return z, None
    over = decks.over(xy[:, 0], xy[:, 1], z)
    if not any(over):
        return z, None
    z, on, grp = np.array(z, float), ["ground"] * len(z), GROUPS.get(g["kind"], "other")
    for i, o in enumerate(over):
        if o is None:
            continue
        cls, zd, under, _ = o
        said = (facts or {}).get(g["id"][i])
        to, why = (said, "fact") if said in ("deck", "ground") else ("deck", under) if under == "open" else ("ground", under)
        if to == "deck":
            z[i], on[i] = zd + DECK_LIFT, "deck"
        if log is not None:
            log[to, why, grp] += 1
    return z, on


def cut(features, ground, T, E0, N0, names=None, rail=None, log=None, decks=None, facts=None):
    """{(e, n): [groups]}: each group's records by the tile of their point, in the group's order, with `gz`, and a
    group with a `stop` column its stops' `name` from `names` ({id: name}). `rail`: rails(), so that a support stands
    on its track's structure where the track is over the ground (stand(); `log` its decisions); `decks`: Decks, so that
    a point lies on a deck where it should (on_decks(), `facts` the answers, `log` the decisions too)."""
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
        on = None
        if g["kind"] in SUPPORTS:
            z, on = stand(g, z, rail, log)
        else:
            z, on = on_decks(g, xy, z, decks, facts, log)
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
            if on is not None and any(on[i] != "ground" for i in idx):   # (`on` where something stands off the ground)
                part["on"] = [on[i] for i in idx]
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
    with open(os.path.join(ROOT, "data", "city.heights.json"), encoding="utf-8") as f:
        heights = json.load(f)
    if heights.get("graph") not in (None, index.get("graph")):
        sys.exit(f"data/city.heights.json is of graph {heights.get('graph')}, data/tiles.json of {index.get('graph')}: python -P -E tools/rebuild.py")
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        decks = Decks(json.load(f)["areas"])
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        facts = {x["id"]: x["on"] for x in json.load(f).get("deckPoints", {}).get("facts", []) if x.get("on")}
    log = Counter()
    out = cut(features, CityGround(index), T, E0, N0, names, rails(heights), log, decks, facts)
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
    for what, say in (("track", f"stand on their track's structure (its rail more than {STAND:g} m over the ground under them)"),
                      ("over", f"stand more than {STAND:g} m over their rail, on the ground there")):
        by = {k[1]: c for k, c in log.items() if len(k) == 2 and k[0] == what}
        print(f"  supports: {sum(by.values())} {say} ({', '.join(f'{s} {c}' for s, c in sorted(by.items(), key=lambda kv: -kv[1])) or 'none'})")
    for (to, why), say in ((("deck", "fact"), "on a deck by the answers"), (("deck", "open"), "on a deck over the water or no surveyed surface"),
                           (("ground", "fact"), "under a deck by the answers"),
                           (("ground", "street"), "under a deck over a surveyed street, until the review set's rule (asked)")):
        by = {k[2]: c for k, c in log.items() if len(k) == 3 and k[:2] == (to, why)}
        print(f"  points: {sum(by.values())} {say} ({', '.join(f'{k} {c}' for k, c in sorted(by.items(), key=lambda kv: -kv[1])) or 'none'})")
    stops = [v for gs in out.values() for g in gs if "name" in g for v in zip(g["stop"], g["name"])]
    print(f"  stops named: {sum(1 for s, n in stops if n)} of the {sum(1 for s, _ in stops if s)} records with a stop "
          f"({len(names)} stops in data/city.stops.json)")
    print(f"  files: {sum(s) / 1e6:.1f} MB in all, a tile {s[len(s) // 2] / 1000:.1f} kB median, {s[int(len(s) * 0.9)] / 1000:.1f} kB "
          f"at the 90th percentile, {s[-1] / 1000:.1f} kB at most; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
