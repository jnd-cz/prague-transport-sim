# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which street lamp stands at each of the city archive's lamp points, by what it hangs and which way it turns (#1089).

    python -P -E tools/lamp_types.py            # the counts by type and by rule, over the network and by the photographed places

tools/tile_features.py calls assign() and cuts its columns into the tiles; src/lampModels.js draws them.

**The archive gives a point and a code**, no height, no arm, no type: its `uhel` (angle) is 0 on every one of the 39,420
points that have the field, and its "decorative" code (606570) stands on plain lamps along Bělohorská and not on the
historic ones of most Legií. So the type is a decision (`lampBy` names the rule, F8 paints it), in this order:

- `fact`    data/truth.json `streetLamps`: the type the maintainer's photo of that street shows
- `code`    the archive's decorative code beside a carriageway: the historic `lantern`
- `street`  a carriageway within ROAD m: the swan-neck lamp, `crook`, grey
- `inner`   the same within INNER of the Old Town Square: painted dark green, `crook:green`
- `park`    no carriageway within ROAD m (paths, parks, loops, service roads): the low post, `park`
- `same`    a second record within SAME m of one drawn (the archive has the column and its luminaire, or two surveys): none

`mast`: the place [x, y] of the overhead-line support the feature layer says the lamp stands on (`on`, the archive's lamp
within 1 m of it: tools/features.py, #277; 2,171 lamps): its head stands on the mast and it has no column of its own. `heading`: the compass way to the nearest carriageway's
middle within TURN m, in whole degrees; null where there is none. Lamps on buildings get no type: no model yet.
`xmas`: the Christmas figure on the lamp's mast or column in Advent, one of FIGURES, where a photo shows it (data/truth.json
`christmasLights`: a street whose every lamp has one, or a single lamp by its place), else null; src/xmasModels.js draws them.
What each figure rests on: docs/research/street-lamps.md.
"""
import json
import math
import os
import sys
from collections import Counter

import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KINDS = ("light_on_pole", "decorative_light_on_pole")
TYPES = ("crook", "crook:green", "level", "lantern", "park", "twin", "quad")   # (src/lampModels.js PARTS and paints)
FIGURES = ("star", "comet", "angel", "girl", "bell")   # (src/xmasModels.js)
HERE = 3.0       # m from a fact's place to its lamp
ON_MAST = ("twin", "quad")   # (known on overhead masts only: a lamp of such a street with no mast is a crook)
ROAD = 12.0      # m from a carriageway's middle: 39,434 of the 59,898 lamps
TURN = 40.0      # m: a lamp farther from any road turns nowhere
SAME = 1.6       # m: two records of one lamp
INNER = ((-30.0, -20.0), 2200.0)   # the Old Town Square and a radius, m: the photographed columns are dark green inside, grey outside
ALONG = 16.0     # m from a named street's line: the lamps of a fact's street
STEP = 2.0       # m between the points a road's line is searched by


def line_points(lines):
    """[(points of a polyline, its value)] as points at most STEP m apart, and each one's value."""
    P, K = [], []
    for q, k in lines:
        q = np.asarray(q, float).reshape(-1, 2)
        for a, b in zip(q[:-1], q[1:]):
            n = max(1, int(math.ceil(np.hypot(*(b - a)) / STEP)))
            P.append(a + (b - a) * (np.arange(n + 1)[:, None] / n))
            K += [k] * (n + 1)
    return (np.concatenate(P) if P else np.zeros((0, 2))), K


def carriageways(roads):
    """The points of the roads open to cars or buses above the ground (data/city.roads.json), and whether each is a street
    (not a service road)."""
    e, names = roads["edges"], roads["classes"]
    lines = [(np.cumsum(np.asarray(xy, float).reshape(-1, 2), 0) / 1000, names[c] != "service")
             for xy, c, car, psv, level in zip(e["xy"], e["cls"], e["car"], e["psv"], e["level"]) if (car or psv) and level >= 0]
    P, K = line_points(lines)
    return P, np.asarray(K, bool)


def nearest(points, at):
    """(distance, index) of each `at`'s nearest of `points`; infinite where there are none."""
    if not len(points) or not len(at):
        return np.full(len(at), np.inf), np.zeros(len(at), int)
    return cKDTree(points).query(at)


def fact_types(facts, names, xy):
    """{index into xy: type} of the lamps along the facts' streets (data/city.names.json's lines, within ALONG m)."""
    out = {}
    for f in facts:
        if f["lamp"] not in TYPES:
            raise ValueError(f"streetLamps {f['id']}: {f['lamp']!r} is not one of {TYPES}")
        P, _ = line_points([(s["p"], 0) for s in names if s["n"] == f["street"]])
        if not len(P):
            raise ValueError(f"streetLamps {f['id']}: no street {f['street']!r} in data/city.names.json")
        d, _ = nearest(P, xy)
        ends = f.get("within")   # ([x0, y0, x1, y1]: the part of the street the photo speaks for)
        for i in np.nonzero(d <= ALONG)[0]:
            if not ends or (ends[0] <= xy[i][0] <= ends[2] and ends[1] <= xy[i][1] <= ends[3]):
                out[int(i)] = f["lamp"]
    return out


def figures(facts, names, xy, lamps):
    """{index into xy: figure} of the lamps that carry a Christmas figure: the drawn lamps of a fact's type along its street, or
    the drawn lamp nearest a fact's place. A place without a lamp within HERE m is an error: the archive's point has moved."""
    out = {}
    for f in facts:
        if f["figure"] not in FIGURES:
            raise ValueError(f"christmasLights {f['id']}: {f['figure']!r} is not one of {FIGURES}")
        if "at" in f:
            d = [math.dist(p, f["at"]) if t != "none" else math.inf for p, t in zip(xy, lamps)]
            i = int(np.argmin(d)) if d else -1
            if i < 0 or d[i] > HERE:
                raise ValueError(f"christmasLights {f['id']}: no lamp within {HERE} m of {f['at']}")
            out[i] = f["figure"]
        else:
            along = fact_types([{"id": f["id"], "street": f["street"], "lamp": f["lamp"]}], names, xy)
            out.update({i: f["figure"] for i in along if lamps[i] == f["lamp"]})
    return out


def doubles(xy, held):
    """The records that repeat a kept one within SAME m: of a pair the one on a mast stays (`held`), else the first."""
    order = sorted(range(len(xy)), key=lambda i: (not held[i], i))
    tree, gone = cKDTree(xy) if len(xy) else None, set()
    for i in order:
        if i not in gone:
            gone.update(j for j in tree.query_ball_point(xy[i], SAME) if j != i and j not in gone)
    return gone


def assign(features, roads, names, facts, xmas=()):
    """Writes `lamp`, `lampBy`, `mast`, `heading` and `xmas` into the lamps' groups of a feature layer; the counts by (type, rule)."""
    groups = [g for g in features["groups"] if g["kind"] in KINDS and len(g["id"])]
    log = Counter()
    if not groups:
        return log
    xy = np.concatenate([np.asarray(g["xy"], float).reshape(-1, 2) for g in groups])
    code = np.concatenate([np.full(len(g["id"]), g["kind"] == "decorative_light_on_pole") for g in groups])
    poles = {i: g["xy"][2 * k:2 * k + 2] for g in features["groups"] if g["kind"] == "catenary_pole" for k, i in enumerate(g["id"])}
    masts = [poles.get(o) for g in groups for o in (g.get("on") or [None] * len(g["id"]))]
    P, street = carriageways(roads)
    to_street, _ = nearest(P[street], xy)
    to_road, road = nearest(P, xy)
    known, gone = fact_types(facts, names, xy), doubles(xy, masts)
    inner = np.hypot(xy[:, 0] - INNER[0][0], xy[:, 1] - INNER[0][1]) <= INNER[1]
    rows = []
    for i in range(len(xy)):
        on = masts[i] is not None
        if i in gone:
            rows.append(("none", "same", None, None))
            continue
        lamp, by = known.get(i), "fact"
        if lamp in ON_MAST and not on:
            lamp = None
        if lamp is None:
            near = to_street[i] <= ROAD or on
            lamp, by = (("lantern", "code") if code[i] and near else ("park", "park") if not near else
                        ("crook:green", "inner") if inner[i] else ("crook", "street"))
        turn = None
        if to_road[i] <= TURN:
            d = P[road[i]] - xy[i]
            turn = int(round(math.degrees(math.atan2(d[0], d[1])))) % 360
        rows.append((lamp, by, masts[i], turn))
    hung = figures(xmas, names, xy, [r[0] for r in rows])
    at = 0
    for g in groups:
        g["xmas"] = [hung.get(at + i) for i in range(len(g["id"]))]
        part = rows[at:at + len(g["id"])]
        at += len(part)
        g["lamp"], g["lampBy"], g["mast"], g["heading"] = ([r[k] for r in part] for k in range(4))
        g["headingFrom"] = "carriageway"
    for lamp, by, mast, _ in rows:
        log[lamp, by] += 1
        log["mast"] += mast is not None
    for f in hung.values():
        log["xmas"] += 1
        log["xmas " + f] += 1
    return log


def read(name, root=ROOT):
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        return json.load(f)


def of_city(features, root=ROOT):
    """assign() with the city's own files (tools/tile_features.py main)."""
    truth = read("truth.json", root)
    return assign(features, read("city.roads.json", root), read("city.names.json", root)["streets"],
                  truth["streetLamps"]["streets"], truth["christmasLights"]["figures"])


def say(log):
    """The log as lines: a type a line with its rules."""
    kinds = Counter()
    for k, n in log.items():
        if isinstance(k, tuple):
            kinds[k[0]] += n
    out = [f"lamps: {sum(kinds.values())} records, {sum(kinds.values()) - kinds['none']} drawn, {log['mast']} of them on an overhead mast"]
    for t, n in kinds.most_common():
        by = ", ".join(f"{k[1]} {c}" for k, c in sorted(log.items(), key=lambda kv: -kv[1]) if isinstance(k, tuple) and k[0] == t)
        out.append(f"  {t:12} {n:6}  ({by})")
    if log["xmas"]:
        out.append(f"  Christmas figures on {log['xmas']} lamps: " + ", ".join(f"{f} {log['xmas ' + f]}" for f in FIGURES if log["xmas " + f]))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("\n".join(say(of_city(read("city.features.json")))))


if __name__ == "__main__":
    main()
