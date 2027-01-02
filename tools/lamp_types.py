# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which street lamp stands at each of the city archive's lamp points, by what it hangs and which way it turns (#1089).

    python -P -E tools/lamp_types.py            # the counts by type and by rule, over the network and by the photographed places

tools/tile_features.py calls assign() and cuts its columns into the tiles; src/lampModels.js draws them.

**The archive gives a point and a code**, no height, no arm, no type: its `uhel` (angle) is 0 on every one of the 39,420
points that have the field, and its "decorative" code (606570) stands on plain lamps along Bělohorská and not on the
historic ones of most Legií. So the type is a decision (`lampBy` names the rule, F8 paints it), in this order:

- `bridge`  after fitting to decks in tile_features, the crossing's photographed head on a shared mast
- `hanger`  converging light points under an arch where a column would foul the track, kept without columns
- `gone`, `off`, `read`, `wall`, `hook`, `photo`, `roadway`, `nowire`: a lamp over a roadway. It hangs on a wire between the houses, `span`, with its
            `wire`, or is left out: no column stands in a roadway unless the orthophoto's reading saw it (tools/lamp_wires.py). One left
            out is `light`, nothing drawn and its light kept, but where the reading shows no lamp: `none`
- `fact`    data/truth.json `streetLamps`: the type the maintainer's photo of that street shows
- `code`    the archive's decorative code beside a carriageway: the historic `lantern`
- `street`  a carriageway within ROAD m: the swan-neck lamp, `crook`, grey
- `inner`   the same within INNER of the Old Town Square: painted dark green, `crook:green`
- `park`    no carriageway within ROAD m (paths, parks, loops, service roads): the low post, `park`
- `same`    a second record within SAME m of one drawn (the archive has the column and its luminaire, or two surveys): none

`mast`: the place [x, y] of the overhead-line support the feature layer says the lamp stands on (`on`, the archive's lamp
within 1 m of it: tools/features.py, #277; 2,171 lamps): its head stands on the mast and it has no column of its own. `heading`: the compass way to the nearest carriageway's
middle within TURN m, in whole degrees; null where there is none. Lamps on buildings get no type, no model yet, but for those
the archive has over a roadway (`wall`).
`xmas`: the Christmas figure on the lamp's mast or column in Advent, one of FIGURES, where a photo shows it (data/truth.json
`christmasLights`: a street whose every lamp has one, or a single lamp by its place), else null; src/xmasModels.js draws them.
Where the photo shows that one lamp to be of another type or to turn another way than the rules say, its fact's `lamp` and
`heading` hold. What each figure rests on: docs/research/street-lamps.md.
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
ON_MAST = ("twin", "quad", "head", "pendants", "column", "short", "flat")  # require a placed support
TYPES = ("crook", "crook:green", "level", "lantern", "park", *ON_MAST, "span")
WALL = "light_on_building"
SUPPORTS = ("catenary_pole", "wall_rosette")
UNDRAWN = ("none", "light")   # no lamp is drawn: none there, or one nobody has seen whose light is kept (tools/lamp_wires.py UNSEEN)
FIGURES = ("star", "comet", "angel", "girl", "bell", "tree", "gift", "reindeer", "snowman", "nicholas", "church", "carp", "ribbon", "wave",
           "sheaf", "fountain", "arc", "trio", "band", "kite", "butterfly")   # (src/xmasModels.js)
APART = 10.0     # m between a street's figures: of two records closer than that, the nearer to its line has one
HERE = 3.0       # m from a fact's place to its lamp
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
    """{index into xy: type} of the lamps along the facts' streets (data/city.names.json's lines, within ALONG m or the fact's
    own `reach`), or of the one lamp at a fact's place."""
    out = {}
    for f in facts:
        if f["lamp"] not in TYPES:
            raise ValueError(f"streetLamps {f['id']}: {f['lamp']!r} is not one of {TYPES}")
        if f.get("bridgeOnly"):
            continue  # the selected deck alone, after cutting the tiles
        if "at" in f:
            d, i = nearest(np.asarray(xy, float).reshape(-1, 2), np.asarray([f["at"]], float))
            if d[0] > HERE:
                raise ValueError(f"streetLamps {f['id']}: no lamp within {HERE} m of {f['at']}")
            out[int(i[0])] = f["lamp"]
            continue
        P, _ = line_points([(s["p"], 0) for s in names if s["n"] == f["street"]])
        if not len(P):
            raise ValueError(f"streetLamps {f['id']}: no street {f['street']!r} in data/city.names.json")
        d, _ = nearest(P, xy)
        ends = f.get("within")   # ([x0, y0, x1, y1]: the part of the street the photo speaks for)
        for i in np.nonzero(d <= f.get("reach", ALONG))[0]:
            if not ends or (ends[0] <= xy[i][0] <= ends[2] and ends[1] <= xy[i][1] <= ends[3]):
                out[int(i)] = f["lamp"]
    return out


def figures(facts, names, xy, lamps):
    """{index into xy: fact} of the lamps that carry a Christmas figure: the drawn lamps of a fact's type along its street, or
    the drawn lamp nearest a fact's place. A place without a lamp within HERE m is an error: the archive's point has moved; so
    is a low post, which is no taller than a figure."""
    out = {}
    for f in facts:
        if f["figure"] not in FIGURES:
            raise ValueError(f"christmasLights {f['id']}: {f['figure']!r} is not one of {FIGURES}")
        if "at" in f:
            d = [math.dist(p, f["at"]) if t not in UNDRAWN else math.inf for p, t in zip(xy, lamps)]
            i = int(np.argmin(d)) if d else -1
            if i < 0 or d[i] > HERE:
                raise ValueError(f"christmasLights {f['id']}: no lamp within {HERE} m of {f['at']}")
            hung = [i]
        else:
            along = [i for i in fact_types([f], names, xy) if lamps[i] == f["lamp"]]
            P, _ = line_points([(s["p"], 0) for s in names if s["n"] == f["street"]])
            d, _ = nearest(P, xy)
            hung = []
            for i in sorted(along, key=lambda i: (d[i], i)):
                if all(math.dist(xy[i], xy[j]) >= APART for j in hung):
                    hung.append(i)
        if any(lamps[i] == "park" for i in hung):
            raise ValueError(f"christmasLights {f['id']}: its lamp is a low post")
        out.update({i: f for i in hung})
    return out


def doubles(xy, held):
    """The records that repeat a kept one within SAME m: of a pair the one on a mast stays (`held`), else the first."""
    order = sorted(range(len(xy)), key=lambda i: (not held[i], i))
    tree, gone = cKDTree(xy) if len(xy) else None, set()
    for i in order:
        if i not in gone:
            gone.update(j for j in tree.query_ball_point(xy[i], SAME) if j != i and j not in gone)
    return gone


def over_roads(groups, features, masts, known, gone, surfaces, town, reading):
    """tools/lamp_wires.py's decisions on the lamps' groups and on those the archive has on buildings: ({index into the first's
    lamps: (lamp, by, wire)}, the same of the second's)."""
    import lamp_wires as W
    stand = [g["xy"][2 * k:2 * k + 2] for g in features["groups"] if g["kind"] in SUPPORTS for k in range(len(g["id"]))]
    points = [{"id": i, "xy": g["xy"][2 * k:2 * k + 2], "wall": False} for g in groups for k, i in enumerate(g["id"])]
    n = len(points)
    points += [{"id": i, "xy": g["xy"][2 * k:2 * k + 2], "wall": True} for g in features["groups"] if g["kind"] == WALL for k, i in enumerate(g["id"])]
    xy = [q["xy"] for q in points]
    by, _ = nearest(np.asarray(stand, float).reshape(-1, 2), np.asarray(xy, float).reshape(-1, 2))
    for i, q in enumerate(points):
        q["on"] = i < n and (masts[i] is not None or i in gone) or not q["wall"] and by[i] <= W.FOOT
    got = W.decide(points, surfaces.inside(xy), town, reading, {i for i, t in known.items() if t == "span"})
    return {i: v for i, v in got.items() if i < n}, {i - n: v for i, v in got.items() if i >= n}


def assign(features, roads, names, facts, xmas=(), streets=None):
    """Writes `lamp`, `lampBy`, `mast`, `heading`, `xmas` and `wire` into the lamps' groups of a feature layer; the counts by (type, rule).
    A Christmas figure's own fact names its one lamp's type and heading where the photo shows others.
    `streets`: (surfaces, town, reading) of tools/lamp_wires.py, without which no lamp hangs and none is left out of a roadway."""
    groups = [g for g in features["groups"] if g["kind"] in KINDS and len(g["id"])]
    facts = [*facts, *(f for f in xmas if "at" in f and "lamp" in f)]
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
    over, walls = over_roads(groups, features, masts, known, gone, *streets) if streets else ({}, {})
    rows = []
    for i in range(len(xy)):
        on = masts[i] is not None
        if i in gone:
            rows.append(("none", "same", None, None, None))
            continue
        if i in over:
            lamp, by, wire = over[i]
            rows.append((lamp, by, None, None, wire))
            continue
        lamp, by = known.get(i), "fact"
        if lamp == "span" or lamp in ON_MAST and not on:
            lamp = None
        if lamp is None:
            near = to_street[i] <= ROAD or on
            lamp, by = (("lantern", "code") if code[i] and near else ("park", "park") if not near else
                        ("crook:green", "inner") if inner[i] else ("crook", "street"))
        turn = None
        if to_road[i] <= TURN:
            d = P[road[i]] - xy[i]
            turn = int(round(math.degrees(math.atan2(d[0], d[1])))) % 360
        rows.append((lamp, by, masts[i], turn, None))
    hung = figures(xmas, names, xy, [r[0] for r in rows])
    at = 0
    for g in groups:
        mine = [hung.get(at + i, {}) for i in range(len(g["id"]))]
        g["xmas"] = [f.get("figure") for f in mine]
        part = [(*r[:3], f.get("heading", r[3]), r[4]) for r, f in zip(rows[at:], mine)]
        at += len(part)
        g["lamp"], g["lampBy"], g["mast"], g["heading"] = ([r[k] for r in part] for k in range(4))
        g["headingFrom"] = "carriageway"
        if any(r[4] for r in part):
            g["wire"] = [r[4] for r in part]
    at = 0
    for g in features["groups"]:   # (the archive's lamps on buildings: only those that hang over a roadway are named)
        if g["kind"] == WALL:
            part = [walls.get(at + i, (None, None, None)) for i in range(len(g["id"]))]
            at += len(part)
            if any(r[0] for r in part):
                g["lamp"], g["lampBy"], g["wire"] = ([r[k] for r in part] for k in range(3))
            rows += [(r[0], r[1], None, None, r[2]) for r in part if r[0]]
    for lamp, by, mast, _, wire in rows:
        log[lamp, by] += 1
        log["mast"] += mast is not None
        log["wired"] += len(wire) - 4 if wire else 0
    for f in hung.values():
        log["xmas"] += 1
        log["xmas " + f["figure"]] += 1
    return log


def bridge_lamps(out, profiles):
    """Fit the photographed heads to the *placed* supports after tile_features.cut (#1573).
    A crossing's extend fact licenses a missing lamp record, never another support. Follow an
    explicit mast link before looking for an unassigned point on the same level."""
    from tile_decks import bridge_frame
    points = [(key, g, i) for key, groups in out.items() for g in groups
              if g["kind"] in (*KINDS, "catenary_pole") for i, z in enumerate(g["gz"])
              if (z is not None or (g["kind"] in KINDS and g["mast"][i])) and not (g.get("wire") and g["wire"][i])]
    if not points:
        return
    xy = np.array([g["xy"][2*i:2*i+2] for _, g, i in points])
    tree = cKDTree(xy)
    # A lamp's survey point may be on the ground below its own mast (Trojský most).
    linked = {tuple(g["mast"][i]): j for j, (_, g, i) in enumerate(points)
              if g["kind"] in KINDS and g["mast"][i] and g["lamp"][i] != "none"}
    used, moved, added = set(), {}, {}
    for r in profiles:
        if not (head := r.get("head")):
            continue
        if head not in TYPES:
            raise ValueError(f"{r['id']}: unknown bridge lamp {head!r}")
        origin, axes = bridge_frame(r)
        along = math.degrees(math.atan2(*axes[0]))
        lo, hi = r.get("mastRange", (r["level"][0][0] - 1, r["level"][-1][0] + 1))
        spans = {side: [(run[0][0] - 1, run[-1][0] + 1, max(abs(row[1]) for row in run) + 1)
                        for run in r[side]] for side in ("left", "right")}
        width = max(w for runs in spans.values() for _, _, w in runs)
        grade = tuple(zip(*r["level"]))
        arch = r.get("hangers")
        # A mast may sit on the outer face of a post. The deck, not the quay's road,
        # gives the height. Only an explicit end range admits a free-standing column.
        for j in sorted(tree.query_ball_point(origin, math.hypot(max(abs(lo), abs(hi)), width))):
            key, g, i = points[j]
            s, l = axes @ (xy[j] - origin)
            runs = spans["left" if l > 0 else "right"]
            if j in used or not lo <= s <= hi or not any(p <= s <= q and abs(l) <= w for p, q, w in runs):
                continue
            z = g["gz"][i]
            if z is None or abs(z - np.interp(s, *grade)) > 1.5:
                continue
            mast = None
            if g["kind"] == "catenary_pole":
                if g["hz"][i] is None or abs(l) < r.get("minOffset", 3.5):
                    continue
                if arch and arch["median"][0] <= s <= arch["median"][1]:
                    continue
                mast = xy[j].tolist()
                # Two surveyed pier lamps on Hlávkův are 1.9 and 2.0 m along the
                # parapet from the placed masts. Keep the one of a double that draws.
                k = linked.get(tuple(mast))
                if k is None:
                    matches = []
                    for candidate in tree.query_ball_point(mast, 2.1):
                        _, q, n = points[candidate]
                        if candidate in used or q["kind"] not in KINDS or q["mast"][n] or q["lamp"][n] == "none":
                            continue
                        if abs(q["gz"][n] - z) < 1.6:
                            matches.append((math.dist(xy[candidate], mast), candidate))
                    if matches:
                        _, k = min(matches)
                if k in used:
                    continue
                if k is not None:
                    used.add(k)
                    owner, g, i = points[k]
                    if g["gz"][i] is None:
                        g["gz"][i] = z
                    if owner != key:
                        moved[k] = key
                elif r.get("extend"):
                    # Stable identity follows the support even when a new fit moves it.
                    support = g["id"][i]
                    if key not in added:
                        added[key] = {"kind": "light_on_pole", "source": "rule:bridge", "mount": "ground",
                                      "id": [], "xy": [], "gz": [], "fixed": [], "lamp": [], "lampBy": [],
                                      "mast": [], "heading": [], "headingFrom": []}
                        out[key].append(added[key])
                    g = added[key]
                    i = len(g["id"])
                    g["id"].append("light:" + support)
                    g["xy"].extend(mast)
                    g["gz"].append(z)
                    g["fixed"].append("added")
                    for col in ("lamp", "lampBy", "mast", "heading", "headingFrom"):
                        g[col].append(None)
                else:
                    continue
            elif g["mast"][i] or g["lamp"][i] == "none":
                continue
            elif arch and arch["ends"][0] - 1 <= s <= arch["ends"][1] + 1 and abs(l) < arch["lateral"]:
                # Preserve the survey IDs in the inspector. Those converging rows
                # under the arch have no clearance for independent street columns.
                # Keep their light as for other omitted columns (lamp_wires, 28 December).
                g["lamp"][i], g["lampBy"][i] = "light", "hanger"
                continue
            elif not ("standalone" in r and r["standalone"][0] <= s <= r["standalone"][1]):
                continue
            used.add(j)
            turn = 0 if head == "pendants" else math.copysign(90, l) * (-1 if head == "short" else 1)
            g["lamp"][i], g["lampBy"][i], g["mast"][i] = head, "bridge", mast
            g["heading"][i] = round((along + turn) % 360, 3)
            if not isinstance(g.get("headingFrom"), list):
                g["headingFrom"] = [g.get("headingFrom")] * len(g["id"])
            g["headingFrom"][i] = r["id"]
    # One owner even when the lamp point and mast straddle a seam.
    for k in sorted(moved, reverse=True):
        owner, g, i = points[k]
        n = len(g["id"])
        row = {c: [v.pop(i)] if isinstance(v, list) and len(v) == n else v for c, v in g.items() if c != "xy"}
        del g["xy"][2*i:2*i+2]
        row["xy"] = row["mast"][0]
        out[moved[k]].append(row)
        if not g["id"]:
            out[owner].remove(g)


def tile_counts(out):
    """The final count after deck matches and inferred placements."""
    log = Counter()
    for groups in out.values():
        for g in groups:
            if g["kind"] not in (*KINDS, WALL) or "lamp" not in g:
                continue
            log.update((t, by) for t, by in zip(g["lamp"], g["lampBy"]) if t)
            log["mast"] += sum(p is not None for p in g.get("mast", ()))
            log["wired"] += sum(len(w) - 4 for w in g.get("wire", ()) if w)
            for f in g.get("xmas", ()):
                if f:
                    log["xmas"] += 1
                    log["xmas " + f] += 1
    return log


def read(name, root=ROOT):
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        return json.load(f)


def of_city(features, root=ROOT, areas=None, walls=None, ground=None):
    """assign() with the city's own files (tools/tile_features.py main); `areas`: data/city.dtm.json's, `walls`: lamp_wires.Walls
    and `ground`: tile_objects.CityGround, if the caller has them. The hanging lamps' wires are tied to the tiles' buildings, so
    those are built before."""
    import lamp_wires as W
    import tile_file
    import track_graph
    from tile_objects import CityGround
    index = tile_file.load_index(root)
    truth, names = read("truth.json", root), read("city.names.json", root)["streets"]
    graph = read("city.graph.json", root)
    town = W.Town(W.houses_of(root), W.hooks_of(root), [track_graph.edge_points(graph, i) for i in range(len(graph["edges"]["a"]))],
                  walls or W.Walls(index, root), ground or CityGround(index, root))
    return assign(features, read("city.roads.json", root), names, truth["streetLamps"]["streets"], truth["christmasLights"]["figures"],
                  (W.Surfaces(areas or read("city.dtm.json", root)["areas"]), town, W.reading_of(root)))


def say(log):
    """The log as lines: a type a line with its rules."""
    kinds = Counter()
    for k, n in log.items():
        if isinstance(k, tuple):
            kinds[k[0]] += n
    out = [f"lamps: {sum(kinds.values())} records, {sum(kinds.values()) - sum(kinds[t] for t in UNDRAWN)} drawn, {log['mast']} of them on an overhead mast"]
    for t, n in kinds.most_common():
        by = ", ".join(f"{k[1]} {c}" for k, c in sorted(log.items(), key=lambda kv: -kv[1]) if isinstance(k, tuple) and k[0] == t)
        out.append(f"  {t:12} {n:6}  ({by})")
    if log["wired"]:
        out.append(f"  on wires over the street: {log['wired']} lamps on {kinds['span']} wires")
    if kinds["light"]:
        out.append(f"  not drawn, their light kept: {kinds['light']}")
    if log["xmas"]:
        out.append(f"  Christmas figures on {log['xmas']} lamps: " + ", ".join(f"{f} {log['xmas ' + f]}" for f in FIGURES if log["xmas " + f]))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("\n".join(say(of_city(read("city.features.json")))))


if __name__ == "__main__":
    main()
