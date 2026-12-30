# SPDX-License-Identifier: AGPL-3.0-or-later
"""How far the buildings' walls stand over the survey's streets at a walker's height (#984), per line and for the city.

    python -I tools/heavy.py --shared 5,1 --expect 6m "#984 walls" -- python -P -E tools/bench/walls.py [--lines 9,17,22] [--near 25]
        # IPR's models as they come, and with tools/tile_walls.py's rule
    python -P -E tools/bench/walls.py --built     # the buildings as data/tiles/ has them
    ... --json OUT     # each building over a street, with its place, the area by class and what the rule said

Each model is cut level at AT m over its foot (the foot lies about 1 m under the ground at its lowest corner): the plan
of its walls there. Of that plan, what lies outside the survey's buildings (level 0, those over the ground and its
roofs, tools/tile_walls.py) and over a street of data/city.dtm.json is counted: by class, by its farthest point from
the survey's outline, by its distance to a track's axis, and whether it lies in the trams' space (the T3's sweep,
tools/tile_bridges.py half_width). A line's models are those with their middle within --near m of its path (the issue's
measure of 2026-12-02), the city's are all. The cut reads the triangles alone, not the rule's own regions.
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import tile_objects  # noqa: E402
import tile_walls  # noqa: E402

AT = 2.51           # m over a model's foot (off the 5 cm grid: no cut along a floor or a soffit)
CRACK = 0.3         # m
TRACK = 3.0         # m from a track's axis (the issue's)
BANDS = ((0.1, 0.3), (0.3, 1.0), (1.0, 2.0), (2.0, np.inf))   # m past the survey's outline
WALK = ("sidewalk", "stairs", "paved")
SOME = 0.05         # m2: a part smaller than this is none


def section(P, z, plan):
    """The plan of a model's walls at height z: the cells its cut encloses that lie under its roof."""
    T = P.reshape(-1, 3, 3)
    T = T[(T[:, :, 2].min(axis=1) < z) & (T[:, :, 2].max(axis=1) > z)]
    if not len(T):
        return shapely.Polygon()
    ends = []
    for i in range(3):
        a, b = T[:, i], T[:, (i + 1) % 3]
        cross = (a[:, 2] > z) != (b[:, 2] > z)
        u = (z - a[:, 2]) / np.where(cross, b[:, 2] - a[:, 2], 1.0)
        ends.append(np.where(cross[:, None], a[:, :2] + (b[:, :2] - a[:, :2]) * u[:, None], np.nan))
    E = np.stack(ends, axis=1)
    order = np.argsort(np.isnan(E[:, :, 0]), axis=1, kind="stable")[:, :2]
    S = np.take_along_axis(E, order[:, :, None], axis=1)
    S = np.round(S / tile_walls.GRID) * tile_walls.GRID
    S = S[np.hypot(*(S[:, 1] - S[:, 0]).T) > 1e-6]
    if not len(S):
        return shapely.Polygon()
    # (walls that end within CRACK m of each other meet: a model's corner and one beside it on the grid)
    ends = np.array(sorted(tile_walls.loose_ends(P.reshape(-1, 3, 3), z)), float).reshape(-1, 2) * tile_walls.GRID
    if len(ends) > 1:
        a, b = np.triu_indices(len(ends), 1)
        near = np.hypot(*(ends[a] - ends[b]).T) < CRACK
        S = np.concatenate([S, np.stack([ends[a[near]], ends[b[near]]], axis=1)])
    cells = shapely.get_parts(shapely.polygonize([shapely.union_all(shapely.linestrings(S), grid_size=tile_walls.GRID)]))
    cells = [c for q in cells for c in shapely.get_parts(q)]
    return shapely.union_all([c for c in cells if c.intersection(plan).area > 0.5 * c.area]) if cells else shapely.Polygon()


class Measure:
    def __init__(self, walls, areas, tracks):
        self.w = walls
        self.ground = [(a["c"], shapely.make_valid(shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or [] if len(h) >= 3])))
                       for a in areas if not a.get("l") and a["c"] in tile_walls.STREETS and len(a["r"]) >= 3]
        self.gtree = shapely.STRtree([g for _, g in self.ground])
        self.tracks = tracks
        self.ttree = shapely.STRtree(tracks.lines())
        self.edges = list(tracks.E)

    def swept(self, part):
        """Whether the trams' space of a track reaches `part`."""
        for k in self.ttree.query(part, predicate="dwithin", distance=4.0):
            E = self.tracks.E[self.edges[k]]
            p = np.asarray(E["p"])
            seg = shapely.linestrings(np.stack([p[:-1], p[1:]], axis=1))
            hw = np.maximum(np.asarray(E["hw"])[:-1], np.asarray(E["hw"])[1:])
            if (shapely.distance(seg, part) < hw).any():
                return True
        return False

    def of(self, P, plan=None):
        """What of a model's walls stands over a street: {"area": {class: m2}, "past": m, "track": m, "swept"}, or None."""
        plan = tile_walls.plan_of(P) if plan is None else plan
        if plan.is_empty:
            return None
        cut = section(P, float(P[:, 2].min()) + AT, plan)
        near = self.w.tree.query(cut, predicate="intersects")
        if cut.is_empty or not len(near):
            return None
        solid = shapely.union_all(self.w.solid[near])
        rest = cut.difference(solid)
        area, parts = {}, []
        for k in self.gtree.query(rest, predicate="intersects"):
            c, g = self.ground[k]
            q = tile_walls.areal(rest.intersection(g))
            if q.area > SOME:
                area[c] = area.get(c, 0.0) + q.area
                parts.append(q)
        if not parts:
            return {"area": {}, "past": 0.0, "track": None, "swept": False}
        part = shapely.union_all(parts)
        past = float(shapely.distance(shapely.points(shapely.get_coordinates(part)), solid).max())
        d = self.ttree.query_nearest(part, return_distance=True)[1]
        return {"area": area, "past": past, "track": float(d[0]) if len(d) else None, "swept": self.swept(part)}


def table(rows, names):
    """The issue's table: `rows` {column: [measures]}."""
    out = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]

    def line(what, fn):
        out.append(f"| {what} | " + " | ".join(fn(rows[n]) for n in names) + " |")
    over = lambda r: [m for m in r if m and m["area"]]  # noqa: E731
    total = lambda r, cs: sum(v for m in over(r) for c, v in m["area"].items() if cs(c))  # noqa: E731
    line("models with a surveyed building", lambda r: f"{sum(m is not None for m in r):,}")
    line("standing over a surveyed street", lambda r: f"{len(over(r)):,}")
    line("over sidewalks", lambda r: f"{total(r, lambda c: c == 'sidewalk'):,.0f} m²")
    line("over paved ground and stairs", lambda r: f"{total(r, lambda c: c in ('paved', 'stairs')):,.0f} m²")
    line("over road, tram, parking, platform", lambda r: f"{total(r, lambda c: c not in WALK):,.0f} m²")
    line("past the outline " + " / ".join(f"{a}-{b} m" if b < 9 else f"over {a:.0f} m" for a, b in BANDS),
         lambda r: " / ".join(f"{sum(a <= m['past'] < b for m in over(r)):,}" for a, b in BANDS))
    line(f"over the street within {TRACK:.0f} m of a track's axis", lambda r: f"{sum(m['track'] is not None and m['track'] < TRACK for m in over(r)):,}")
    line("in the trams' space", lambda r: f"{sum(m['swept'] for m in over(r)):,}")
    return out


def built(root=ROOT):
    """The buildings of data/tiles/ (bridge models left out): [(corners (n, 3), lifted over a track)]."""
    import tile_file
    index = tile_file.load_index(root)
    out = []
    for t in index["tiles"]:
        if "buildings" not in t:
            continue
        h, payload = tile_file.read(t["name"], "buildings", root)
        xyz = np.frombuffer(payload, "<i2").reshape(-1, 3) * h["q"] + np.asarray(h["o"], float)
        v = 0
        for i, n in enumerate(h["b"]):
            if not (h.get("k") or [0] * len(h["b"]))[i]:
                P = xyz[v:v + n].copy()
                if not h["lift"][i]:    # (the foot as the model has it: the foundation's sinking undone)
                    z = P[:, 2].min()
                    P[P[:, 2] < z + tile_objects.SINK_FROM + 0.01, 2] += tile_objects.SINK
                out.append((P, bool(h["lift"][i])))
            v += n
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="9,17,22")
    ap.add_argument("--near", type=float, default=25.0)
    ap.add_argument("--built", action="store_true", help="the buildings of data/tiles/, not the models before and after the rule")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    t0 = time.time()
    walls = tile_walls.city()
    if walls is None:
        return 1
    import tile_decks
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    M = Measure(walls, areas, tile_decks.city_tracks())
    if a.built:
        sides, models = ["built"], [(P, lift) for P, lift in built()]
        print(f"{len(models)} buildings of data/tiles/, {sum(x for _, x in models)} lifted over a track (no wall at the street)")
    else:
        with open(os.path.join(ROOT, "data", "city.geo.json"), encoding="utf-8") as f:
            geo = json.load(f)
        with open(os.path.join(ROOT, "data", geo["buildings"]["file"]), "rb") as f:
            models = [(P, False) for P, k in tile_objects.decode_buildings(geo["buildings"], f.read()) if k != 1]
        sides = ["before", "after"]
    paths = {}
    for n in [n for n in a.lines.split(",") if n]:
        with open(os.path.join(ROOT, "data", f"line{n}.json"), encoding="utf-8") as f:
            paths[f"line {n}"] = shapely.LineString([p[:2] for p in json.load(f)["path"]])
    names = [*paths, "city"]
    rows = {s: {n: [] for n in names} for s in sides}
    places = []
    for i, (P, _) in enumerate(models):
        plan = tile_walls.plan_of(P)
        got = [M.of(P, plan)]
        if not a.built:
            Q, eaves = walls.push(P)
            got.append(M.of(Q, plan) if eaves is not None else got[0])
        mid = shapely.Point(P[:, :2].mean(axis=0))
        mine = [n for n, p in paths.items() if p.distance(mid) <= a.near] + ["city"]
        for s, m in zip(sides, got):
            for n in mine:
                rows[s][n].append(m)
        if got[0] and got[0]["area"]:
            places.append({"i": i, "x": round(mid.x, 1), "y": round(mid.y, 1), "of": mine[:-1], **dict(zip(sides, got))})
        if (i + 1) % 10000 == 0:
            print(f"  {i + 1}/{len(models)} ({time.time() - t0:.0f} s)", flush=True)
    for s in sides:
        print(f"\n**{s}**\n")
        print("\n".join(table(rows[s], names)))
    if not a.built:
        print("\nthe rule:", dict(walls.counts.most_common()),
              f"\n{sum(o['area'] for o in walls.log):,.0f} m2 of ground freed, {sum(o['faces'] for o in walls.log):,} faces more ({time.time() - t0:.0f} s)")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(places, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
