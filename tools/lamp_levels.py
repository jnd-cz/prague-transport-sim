# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which lamps of the archive the orthophoto cannot show, because another level lies over them (#1542).

    python -P -E tools/lamp_levels.py          # -> reports/lamp-reading/levels.json, and how the readings fall on it

A photo from above shows the top level. The archive (raw/dtmpoints/) has a lamp's place without its height, so where two levels lie
over each other nobody can say from it which one a lamp stands on, and a lamp of the lower one is read as gone: a bare carriageway, in
truth the deck over it. The maintainer (30 December 2026): such lamps come off the removal list if there is something beneath.
tools/lamp_reading.py `--gather` therefore counts a lamp with such a place and no lamp seen as `?`, not as gone.

**The levels**, from the survey's areas of data/city.dtm.json (level over or under 0) and the local OSM extract:

| kind | what |
|---|---|
| deck | a bridge or a street over another: survey areas of level 1 and up, OSM's bridge outlines, bridge ways at their width |
| roof | a roof on posts: the survey's and OSM's (`building=roof`), a `covered` way |
| passage | a way through a house (`tunnel=building_passage`) |
| low | an underpass, a vestibule or a shallow tunnel: survey areas of level -1 and down that people or cars use, OSM's tunnel ways of layer -1 |

A place counts within AROUND m of one. **Not levels:** the metro's and the railway's tubes and road tunnels of layer -2 and deeper, which
lie under ordinary streets; and a deck over water, where no lamp stands beneath.

**Calibration** (the 22,060 lamps read by 29 December 2026): of the lamps told, 10 % are read as gone where no level is near, 34 % at a deck and
38 % over an underpass; from 2 m past the edge on the share is the ordinary one, and over the metro's tubes too. So of the 264 gone lamps
the rule takes about 60 are really gone, and nobody can say which. IPR's surface model, which the rule does not read, stands 2.5 m or more
over the terrain at 68 % of the gone lamps at a deck and at 3 % of those the rule leaves (trees, houses' edges).
"""
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import support_reading as SR  # noqa: E402

OUT = os.path.join(SR.ROOT, "reports", "lamp-reading")
FILE = "levels.json"
AROUND = 2.0      # m: the archive's points and the outlines are that far apart, and a deck leans that far in the photo
LANE = 3.25       # m: a lane of a bridge OSM gives no width
HALF = {"motorway": 7.0, "trunk": 6.0, "primary": 5.5, "secondary": 5.0, "tertiary": 4.5, "residential": 4.0, "unclassified": 4.0, "service": 3.0, "pedestrian": 3.0}
WAY = 2.0         # m: ... of the others: a footway, a track
USED = {"underpass", "sidewalk", "road", "paved", "cycle", "stairs", "parking", "island", "tram"}   # survey classes of a level under the street with room for a lamp
RAILS = {"rail", "tram", "light_rail"}
NOT_BUILT = {"proposed", "construction", "elevator"}
KINDS = {"passage": "in a passage through a house", "roof": "under a roof", "deck": "under a bridge or a street above",
         "low": "in an underpass or a tunnel below the street"}      # (the order in which a place under several is named)


def number(v, other):
    try:
        return float(str(v).replace(",", ".").split(";")[0].split()[0])
    except (ValueError, IndexError):
        return other


def half(t):
    """m from an OSM way's line to its side."""
    if "width" in t:
        return number(t["width"], 2 * WAY) / 2
    if "lanes" in t:
        return number(t["lanes"], 2) * LANE / 2
    return HALF.get(t.get("highway", "").replace("_link", ""), WAY)


def yes(t, k):
    return t.get(k, "no") != "no"


def kind(t, ring):
    """What level an OSM way makes at its place: "deck", "roof", "passage", "low", or None; `ring` whether it is an outline."""
    if ring and (t.get("man_made") == "bridge" or t.get("building") == "bridge"):
        return "deck"
    if ring and t.get("building") == "roof":
        return "roof"
    if t.get("highway", "proposed") in NOT_BUILT and t.get("railway") not in RAILS:
        return None
    if t.get("tunnel") == "building_passage":
        return "passage"
    if yes(t, "tunnel") and t.get("tunnel") != "culvert":
        return "low" if number(t.get("layer", "-1"), -1) >= -1 and t.get("railway") != "rail" else None
    if yes(t, "covered"):
        return "roof"
    if yes(t, "bridge"):
        return "deck"
    return "low" if "layer" not in t and number(t.get("level", "0"), 0) < 0 else None      # (the metro's vestibules: docs/knowledge.md)


def outline(ring, holes=()):
    g = shapely.Polygon([p[:2] for p in ring], [[p[:2] for p in h] for h in holes if len(h) >= 3])
    return g if g.is_valid else g.buffer(0)


def surveyed(areas):
    """([(kind, shape, source)], [water]) of the survey's areas."""
    out, water = [], []
    for a in areas:
        level, c = a.get("l", 0), a.get("c")
        if len(a["r"]) < 3:
            continue
        k = "water" if c == "water" else "roof" if level >= 1 and c == "roof" else "deck" if level >= 1 else "low" if level <= -1 and c in USED else None
        if k == "water":
            water.append(outline(a["r"], a.get("h", ())))
        elif k:
            out.append((k, outline(a["r"], a.get("h", ())), f"survey: {c}, level {level}"))
    return out, water


def mapped(ways, frame):
    """[(kind, shape, source)] of OSM's ways."""
    out = []
    for w in ways:
        g, t = w["geometry"], w["tags"]
        if len(g) < 2:
            continue
        x, y = frame.xy(np.array([p["lat"] for p in g]), np.array([p["lon"] for p in g]))
        ring = len(g) >= 4 and g[0] == g[-1]
        k = kind(t, ring)
        if k:
            solid = ring and ("building" in t or "man_made" in t)
            shape = outline(np.c_[x, y]) if solid else shapely.LineString(np.c_[x, y]).buffer(half(t))
            out.append((k, shape, f"OSM way {w['id']}: {t.get('highway') or t.get('railway') or t.get('building') or t.get('man_made')}"))
    return out


def levels(xy, over, water=()):
    """[(kind, source) or None] for each place of `xy`: the first of KINDS that lies there."""
    points, got = shapely.points(np.asarray(xy, float)), defaultdict(list)
    wet = set(shapely.STRtree(list(water)).query(points, predicate="within")[0].tolist()) if len(water) else set()
    if len(over):
        for i, j in zip(*(v.tolist() for v in shapely.STRtree([s[1] for s in over]).query(points, predicate="dwithin", distance=AROUND))):
            if over[j][0] != "deck" or i not in wet:
                got[i].append((over[j][0], over[j][2]))
    order = list(KINDS)
    return [min(got[i], key=lambda q: (order.index(q[0]), q[1])) if i in got else None for i in range(len(points))]


def everything(xy, root=SR.ROOT, log=print):
    """What `levels` asks for, over the box of the places."""
    import ground_partition
    import osm_local
    from geo import Frame
    frame, xy = Frame(), np.asarray(xy, float)
    box = [*(xy.min(0) - 60), *(xy.max(0) + 60)]
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        over, water = surveyed(json.load(f)["areas"])
    n, bbox = len(over), frame.bbox([box[:2], box[2:]], 20.0)
    over += mapped(osm_local.ways(lambda t: kind(t, True) is not None or kind(t, False) is not None, bbox=bbox), frame)
    water += shapely.get_parts(ground_partition.osm_water(shapely.box(*box), frame)).tolist()
    log(f"{n} areas of the survey and {len(over) - n} ways of OSM on another level, {len(water)} waters")
    return over, water


def main():
    plan = SR.load(os.path.join(OUT, "plan.json"))
    lamps = [p for p in plan["lamps"] if p["kind"] != "control"]
    got = levels([p["at"] for p in lamps], *everything([p["at"] for p in lamps]))
    SR.save(os.path.join(OUT, FILE), {str(p["n"]): list(q) for p, q in zip(lamps, got) if q})
    print(f"{sum(q is not None for q in got)} of {len(lamps)} lamps have another level: {dict(Counter(q[0] for q in got if q))} -> {FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
