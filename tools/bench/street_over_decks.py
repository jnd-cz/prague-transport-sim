# SPDX-License-Identifier: AGPL-3.0-or-later
"""A lower road or walk drawn on the street, track or deck over it: where, and how much (#1638).

    python -P -E tools/bench/street_over_decks.py [--root DIR] [--at X,Y [--reach M]] [--jobs N] [--list N] [--json OUT]

The survey has every area of level 1 or more over the ground (data/city.dtm.json, drawn by tools/tile_decks.py), and
the tiles' ground (data/tiles/TILE.ground.bin) one level a place. Every STEP m under those areas, the ground's highest
triangle is a fault where all of these hold:

- it shows a road or a walk (KIND: the survey's class under it, a track's bed is none);
- it stands at an upper surface or over it (LOW under it at the most), so it hides it, and tools/tile_decks.py leaves
  that surface out where the ground "holds" it;
- no upper surface within SAME m of its height is of its own kind (a bridge's outline, `deck`, says nothing: it counts
  only where nothing else is there);
- it stands RAISED m or more over IPR's bare raster: something passes below;
- no level-0 road or walk of the survey stands within SAME m of it: its surface was lifted off its own height. A street
  at grade over a passage of its own level (-1) is the street, though its track is an area of level 1: Milady
  Horákové (-1658, 1093), and Libeňský most (3284, 1350).

Without RAISED the survey's double areas count too: 4,747 m2 of data 2026-12-28a where an area of level 1 lies on the
ground itself and nothing passes under it (#732).
Exit 0: a measure."""
import argparse
import collections
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEP = 0.5     # m between the points
LOW = 0.12     # m: tools/tile_decks.py COVERED: the ground this near a deck's top takes its place
SAME = 0.6     # m: an upper surface this near the ground's height is the one the ground shows
RAISED = 1.0   # m over IPR's raster
PLACE = 40.0   # m: faults this near are one place
KIND = {"road": "road", "parking": "road", "sidewalk": "walk", "cycle": "walk", "paved": "walk", "island": "walk",
        "platform": "walk", "median": "walk", "tram": "track", "rail": "track"}


def wrong(z, cls, lidar, up_z, up_cls):
    """Whether the ground at a point (height z, survey class cls, IPR's raster there) hides one of the upper surfaces
    over it (heights up_z, classes up_cls) with another kind: that surface's class, or None."""
    k = KIND.get(cls)
    if k not in ("road", "walk") or not z - lidar >= RAISED:
        return None
    up = [(u, c) for u, c in zip(up_z, up_cls) if c != "deck"] or list(zip(up_z, up_cls))
    hid = [(u, c) for u, c in up if z >= u - LOW]
    if not hid or any(KIND.get(c) == k and abs(u - z) < SAME for u, c in up):
        return None
    return max(hid)[1]


def places(points, reach=PLACE):
    """Faults [(x, y, ...)] by place: lists, those within `reach` m of one another together, the largest first."""
    if not points:
        return []
    import shapely
    xy = np.asarray([p[:2] for p in points], float)
    zone = shapely.union_all(shapely.buffer(shapely.points(np.unique(np.round(xy / 4) * 4, axis=0)), reach / 2 + 3, quad_segs=2))
    parts = shapely.get_parts(zone)
    pi, gi = shapely.STRtree(parts).query(shapely.points(xy), predicate="within")
    by = collections.defaultdict(list)
    for p, g in zip(pi.tolist(), gi.tolist()):
        by[g].append(points[p])
    return sorted(by.values(), key=len, reverse=True)


_W = {}


def start(root):
    import tile_decks
    import tile_objects
    import wall_lines
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    _W["decks"] = tile_decks.Decks(areas)
    with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
        _W["ground"] = tile_objects.CityGround(json.load(f), root)
    # (the level-0 roads and walks by the same reader, which takes the levels over 0)
    _W["own"] = tile_decks.Decks([dict(a, l=1) for a in areas if a.get("l", 0) == 0 and KIND.get(a.get("c")) in ("road", "walk")])
    _W["lidar"] = wall_lines.ipr_lidar()


def box_of(b):
    """The faults in a box, [(x, y, upper class, drawn class, m over the upper's nearest, m over the lidar)]."""
    import shapely
    D, area = _W["decks"], shapely.box(*b)
    near = [D.polys[j].intersection(area) for j in D.tree.query(area, predicate="intersects").tolist() if D.cls[j] != "roof"]
    near = shapely.union_all([g for g in near if not g.is_empty]) if near else None
    if near is None or near.is_empty:
        return [], 0
    X, Y = (v.ravel() for v in np.meshgrid(np.arange(b[0] + STEP / 2, b[2], STEP), np.arange(b[1] + STEP / 2, b[3], STEP)))
    m = shapely.contains_xy(near, X, Y)
    X, Y = X[m], Y[m]
    if not len(X):
        return [], 0
    pt, z, _, cls = _W["ground"].levels(X, Y)
    o = np.lexsort((z, pt))
    o = o[np.r_[pt[o][1:] != pt[o][:-1], True]] if len(o) else o
    pt, z, cls = pt[o], z[o], cls[o]
    k = np.isin(cls, [c for c, v in KIND.items() if v in ("road", "walk")])
    pt, z, cls = pt[k], z[k], cls[k]
    if not len(pt):
        return [], len(X)
    X_, Y_ = X[pt], Y[pt]
    g = np.asarray(_W["lidar"](X_, Y_), float)
    pi, _, oz = _W["own"].hits(X_, Y_)
    own = np.zeros(len(X_), bool)
    own[pi[np.abs(oz - z[pi]) < SAME]] = True
    pi, di, uz = D.hits(X_, Y_)
    ups = collections.defaultdict(list)
    for p, d, u in zip(pi.tolist(), di.tolist(), uz.tolist()):
        ups[p].append((u, D.cls[d]))
    out = []
    for p, u in ups.items():
        c = None if own[p] else wrong(z[p], str(cls[p]), g[p], *zip(*u))
        if c:
            out.append((float(X_[p]), float(Y_[p]), c, str(cls[p]), float(z[p] - g[p])))
    return out, len(X)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=ROOT, help="the checkout whose data/ is measured")
    ap.add_argument("--at", help="X,Y: this place alone")
    ap.add_argument("--reach", type=float, default=60.0, help="--at: m round it")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--list", type=int, default=20)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    from multiprocessing import get_context
    with open(os.path.join(a.root, "data", "tiles.json"), encoding="utf-8") as f:
        boxes = [t["box"] for t in json.load(f)["tiles"] if "ground" in t]
    if a.at:
        x, y = (float(v) for v in a.at.split(","))
        r = a.reach
        boxes = [[max(b[0], x - r), max(b[1], y - r), min(b[2], x + r), min(b[3], y + r)] for b in boxes]
        boxes = [b for b in boxes if b[0] < b[2] and b[1] < b[3]]
    with get_context("spawn").Pool(min(a.jobs, len(boxes)), start, (a.root,)) as pool:
        got = pool.map(box_of, boxes, chunksize=4)
    bad, n = [p for g, _ in got for p in g], sum(k for _, k in got)
    m2 = STEP * STEP
    rows = []
    for q in places(bad):
        xy = np.asarray([p[:2] for p in q])
        rows.append({"at": np.round(xy.mean(0)).astype(int).tolist(), "m2": len(q) * m2,
                     "over the lidar m": round(float(np.median([p[4] for p in q])), 1),
                     "hidden <- drawn": {f"{u} <- {d}": k * m2 for (u, d), k in
                                         collections.Counter((p[2], p[3]) for p in q).most_common(4)}})
    print(f"{n * m2:,.0f} m2 under the survey's upper surfaces; a lower road or walk drawn on them: {len(bad) * m2:,.0f} m2 "
          f"at {len(rows)} places, {sum(r['m2'] >= 5 for r in rows)} of 5 m2 or more")
    for r in rows[:a.list]:
        print(f"  {r['at']}: {r['m2']:.0f} m2, {r['over the lidar m']} m over the lidar, {r['hidden <- drawn']}")
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"m2": len(bad) * m2, "places": rows}, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
