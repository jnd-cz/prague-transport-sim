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
- `gone`    also off the roadway: every reader of the orthophoto sees none there, the place is open to the sky and no main street goes dark
            by it (tools/lamp_changes.py, #1542): none, and no light
- `found`   a lamp the reading saw where the archive has none (the same). Its type: a photographed street's, then the family it was read as
            (`park`, historic `lantern`), then the rules by place, where a street's lamp is never a park's; hung on a wire where it was read so; one on a
            house wall has no model yet, `light`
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
ON_MAST = ("twin", "quad", "head", "pendants", "column", "short", "flat")  # require a placed support
TYPES = ("crook", "crook:green", "level", "lantern", "park", *ON_MAST, "span")
WALL = "light_on_building"
SUPPORTS = ("catenary_pole", "wall_rosette")
UNDRAWN = ("none", "light")   # no lamp is drawn: none there, or one nobody has seen whose light is kept (tools/lamp_wires.py UNSEEN)
FIGURES = ("star", "comet", "angel", "girl", "bell")   # (src/xmasModels.js)
HERE = 3.0       # m from a fact's place to its lamp
FAMILY = {"park": "park", "stop": "park", "historic": "lantern"}   # what a lamp the reading found was read as; any other goes by its place
ROAD = 12.0      # m from a carriageway's middle: 39,434 of the 59,898 lamps
TURN = 40.0      # m: a lamp farther from any road turns nowhere
SAME = 1.6       # m: two records of one lamp
READ_AT = 3.0    # m from a bridge's mast: a lamp the orthophoto's reading found there is that mast's
FOUND = "lamps-found"   # (the source of those: tools/lamp_changes.py add())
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
        if f.get("bridgeOnly"):
            continue  # the selected deck alone, after cutting the tiles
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
            d = [math.dist(p, f["at"]) if t not in UNDRAWN else math.inf for p, t in zip(xy, lamps)]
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


def over_roads(groups, features, masts, known, gone, surfaces, town, reading, removed=(), found=()):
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
        q["on"] = q["id"] in removed or i < n and (masts[i] is not None or i in gone) or not q["wall"] and by[i] <= W.FOOT
        if q["id"] in found:      # (a foot two readers put there: it hangs where they say so, and nowhere else)
            q["on"] = found[q["id"]]["hang"] != "span"
    reading = {**reading, **{k: "span" for k, f in dict(found).items() if f["hang"] == "span"}}
    got = W.decide(points, surfaces.inside(xy), town, reading, {i for i, t in known.items() if t == "span"})
    return {i: v for i, v in got.items() if i < n}, {i - n: v for i, v in got.items() if i >= n}


def assign(features, roads, names, facts, xmas=(), streets=None, removed=(), found=None):
    """Writes `lamp`, `lampBy`, `mast`, `heading`, `xmas` and `wire` into the lamps' groups of a feature layer; the counts by (type, rule).
    `streets`: (surfaces, town, reading) of tools/lamp_wires.py, without which no lamp hangs and none is left out of a roadway. `removed`: the ids of
    the lamps that are gone, `found`: {id: {"hang", "family"}} of those the reading added (tools/lamp_changes.py)."""
    found = found or {}
    for g in features["groups"]:      # (named once before: tools/lamp_changes.py asks which lamps give light first)
        for k in ("wire", *(("lamp", "lampBy") if g["kind"] == WALL else ())):
            if g["kind"] in (*KINDS, WALL):
                g.pop(k, None)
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
    ids = [i for g in groups for i in g["id"]]
    out = {k for k, i in enumerate(ids) if i in removed}
    left = [k for k in range(len(xy)) if k not in out]      # (a new lamp beside a gone one is no second record of it)
    known, gone = fact_types(facts, names, xy), {left[k] for k in doubles(xy[left], [masts[k] for k in left])}
    inner = np.hypot(xy[:, 0] - INNER[0][0], xy[:, 1] - INNER[0][1]) <= INNER[1]
    over, walls = over_roads(groups, features, masts, known, gone, *streets, removed, found) if streets else ({}, {})
    rows = []
    for i in range(len(xy)):
        on, new = masts[i] is not None, found.get(ids[i])
        if i in out:
            rows.append(("none", "gone", None, None, None))
            continue
        if i in gone:
            rows.append(("none", "same", None, None, None))
            continue
        if i in over:
            lamp, by, wire = over[i]
            by = "found" if new and lamp == "span" else by
            rows.append((lamp, by, None, None, wire))
            continue
        lamp, by = known.get(i), "fact"
        if lamp == "span" or lamp in ON_MAST and not on:
            lamp = None
        if lamp is None:
            family = new and FAMILY.get(new["family"])
            near = to_street[i] <= ROAD or on or bool(new) and new["family"] == "street"
            lamp, by = (family, "found") if family else (("lantern", "code") if code[i] and near else ("park", "park") if not near else
                        ("crook:green", "inner") if inner[i] else ("crook", "street"))
        if new:
            lamp, by = "light" if new["hang"] == "wall" else lamp, "found"
        turn = None
        if to_road[i] <= TURN:
            d = P[road[i]] - xy[i]
            turn = int(round(math.degrees(math.atan2(d[0], d[1])))) % 360
        rows.append((lamp, by, masts[i], turn, None))
    hung = figures(xmas, names, xy, [r[0] for r in rows])
    at = 0
    for g in groups:
        g["xmas"] = [hung.get(at + i) for i in range(len(g["id"]))]
        part = rows[at:at + len(g["id"])]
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
        log["xmas " + f] += 1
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
    used, moved, added, lit = set(), {}, {}, []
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
            lit.append(mast or xy[j].tolist())
            turn = 0 if head == "pendants" else math.copysign(90, l) * (-1 if head == "short" else 1)
            g["lamp"][i], g["lampBy"][i], g["mast"][i] = head, "bridge", mast
            g["heading"][i] = round((along + turn) % 360, 3)
            if not isinstance(g.get("headingFrom"), list):
                g["headingFrom"] = [g.get("headingFrom")] * len(g["id"])
            g["headingFrom"][i] = r["id"]
    # A lamp the orthophoto's reading found here is the bridge's own, whatever its height: its foot is read at the head,
    # up to an arm's length beside the deck, where the ground is the river's (17 of 3,033; #1542).
    for at in lit:
        for j in tree.query_ball_point(at, READ_AT):
            _, g, i = points[j]
            if j not in used and g.get("source") == FOUND and g["lamp"][i] != "none":
                g["lamp"][i], g["lampBy"][i], g["heading"][i] = "none", "same", None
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


def of_city(features, root=ROOT, areas=None, walls=None, ground=None, changes=True):
    """assign() with the city's own files (tools/tile_features.py main); `areas`: data/city.dtm.json's, `walls`: lamp_wires.Walls
    and `ground`: tile_objects.CityGround, if the caller has them. The hanging lamps' wires are tied to the tiles' buildings, so
    those are built before. `changes`: with the lamps the orthophoto's reading takes away and adds (tools/lamp_changes.py), else the archive's alone."""
    import lamp_wires as W
    import tile_file
    import track_graph
    from tile_objects import CityGround
    index = tile_file.load_index(root)
    truth, names = read("truth.json", root), read("city.names.json", root)["streets"]
    graph = read("city.graph.json", root)
    town = W.Town(W.houses_of(root), W.hooks_of(root), [track_graph.edge_points(graph, i) for i in range(len(graph["edges"]["a"]))],
                  walls or W.Walls(index, root), ground or CityGround(index, root))
    rest = (read("city.roads.json", root), names, truth["streetLamps"]["streets"], truth["christmasLights"]["figures"],
            (W.Surfaces(areas or read("city.dtm.json", root)["areas"]), town, W.reading_of(root)))
    log = assign(features, *rest)
    if not changes:
        return log
    import lamp_changes
    got = lamp_changes.of_city(features, root)
    return assign(features, *rest, got["go"], lamp_changes.add(features, got["new"]))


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
