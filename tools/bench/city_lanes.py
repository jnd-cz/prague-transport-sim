# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's lane graph, measured before it is built (#1140 step 1, docs/decisions/2026-12-10-city-traffic.md): what
cars, buses and walkers would read on the city's road and footway graphs, its build time and its bytes, city-wide and
per tile. A bench: it writes no data file.

    python -P -E tools/bench/city_lanes.py [--json OUT] [--squares 100] [--quick]

**Lanes** (`lanes`): per road edge of data/city.roads.json open to cars or buses and per direction, OSM's lanes that
way (one where it tags none), each a line beside the edge's own (`lanes_of`: right of a two-way road's line, about a
one-way road's), LANE_W m wide by class. No survey is read here: the kerbs' part is `division`.

**Junctions** (`junctions`): per junction of the road graph, a connector from each approach's lanes to each exit's
(`connectors`: straight on lane to lane, a turn from the lane on its side; never back along the same street); at a
signalled approach only the exits its car head leads to (data/city.heads.json). **Lights** (`lights`): each signalled
approach's car head and that head's group in data/city.junctions.json; an approach with none would need a stand-in.
Joins (`joins`): the nodes where two edges meet and the lanes run on.

**Walkers** (`walkers`): the footway graph's edges walkers use and how it holds together (components by length), the
signalled crossings with a walkers' group and a button, and every platform's way onto the graph (`stops`: the
platform's outline to the nearest walkable edge, and whether that edge is of the largest component).

**The track** (`track`): the crossings of roads with the track as [track edge, mm] (already in the roads file), and
the lanes running on the rails: lane points every ALONG m within ON_RAILS m of a track's axis and within ON_TURN of
its direction, joined into intervals [lane, m from, m to, track edge, mm from, mm to].

**The division** (`division`, #556's cost): on --squares of the street surface's 300 m squares
(data/city.streets.bin, every n-th with a street), each car edge's stations every STATION m, the carriageway's reach
either side read from the survey's road cells (0.5 m) across the edge's line: the stations with a carriageway, its
width against the lanes OSM gives, the time per station, and that time over every station of the city.

**The files** (`files`), each raw and brotli (deploy.py's quality 11; --quick: 5):
- `topology`: the lanes without their points (edge, direction, number, offset and width in cm), the connectors as
  lane pairs, each lane's group, the rail intervals: what a city-wide simulation reads; a lane's line is its edge's
  line in data/city.roads.json moved sideways;
- `points`: every lane's own points in mm, as data/lineN.network.json has them, city-wide and cut to the 500 m tiles
  of data/tiles.json (a lane's points go to the tile each lies in, with the point before and after).
"""
import argparse
import json
import math
import os
import sys
import time
import zlib
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

# m a lane by OSM class where the survey is not read (ČSN 73 6110's 3.5, 3.25 and 3.0 m lanes, 2.75 on a service road)
LANE_W = {"motorway": 3.5, "trunk": 3.5, "primary": 3.25, "secondary": 3.25, "tertiary": 3.0, "busway": 3.5}
LANE_DEFAULT = 2.75
TURN = math.radians(40)     # a connector turning more than this is a turn, from the lane on its side
BACK = math.radians(150)    # and more than this, in a junction of several nodes, the way back: none
ALONG = 4.0                 # m between a lane's points tested against the track
ON_RAILS = 1.6              # m from a track's axis: a car there drives on the rails (#556's comment, Karmelitská)
ON_TURN = math.cos(math.radians(30))
STATION = 10.0              # m between the division's stations
ACROSS = 20.0               # m either side the carriageway is looked for
FOOT_NEAR = (2.0, 5.0, 15.0)


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def points(flat):
    """An edge's points in m from the file's mm differences."""
    a = np.asarray(flat, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(a, axis=0) / 1000.0


def lanes_of(cls, oneway, tagged, car=1, psv=1):
    """The lanes of an edge: [(dir, number from the middle, offset m right of the edge's line in its own direction a to
    b, width m)]. `tagged` is OSM's [lanes a to b, lanes back] (0 not tagged)."""
    if not (car or psv):
        return []
    w = LANE_W.get(cls.replace("_link", ""), LANE_DEFAULT)
    out = []
    if oneway:
        n = max(1, tagged[0] if oneway > 0 else tagged[1] or tagged[0])
        for i in range(n):  # about the line; the lane on the driver's left is number 0
            off = (i - (n - 1) / 2) * w
            out.append((oneway, i, off * oneway, w))
        return out
    for d, n in ((1, tagged[0]), (-1, tagged[1])):
        for i in range(max(1, n)):
            out.append((d, i, d * (i + 0.5) * w, w))
    return out


def offset_line(p, off):
    """A polyline moved `off` m to the right of its direction (each point along its two segments' mean normal)."""
    d = np.diff(p, axis=0)
    ln = np.hypot(d[:, 0], d[:, 1])
    ln[ln == 0] = 1
    n = np.stack([d[:, 1] / ln, -d[:, 0] / ln], axis=1)
    nn = np.vstack([n[:1], (n[:-1] + n[1:]) / 2, n[-1:]])
    l2 = np.hypot(nn[:, 0], nn[:, 1])
    l2[l2 == 0] = 1
    return p + nn / l2[:, None] * off


def turn(h_in, h_out):
    """The turn from heading h_in to h_out, radians, left positive."""
    return math.atan2(h_in[0] * h_out[1] - h_in[1] * h_out[0], h_in[0] * h_out[0] + h_in[1] * h_out[1])


def connectors(n_in, n_out, angle, several=False):
    """The lane pairs [(lane in, lane out)] of one movement, lanes numbered from the driver's left: straight on lane to
    lane (the lanes over share the last), a turn from the lane on its side into the lane on that side."""
    if several and abs(angle) > BACK:
        return []
    if angle > TURN:
        return [(0, 0)]
    if angle < -TURN:
        return [(n_in - 1, n_out - 1)]
    return [(min(i, n_in - 1), min(i, n_out - 1)) for i in range(max(n_in, n_out))]


def components(n, pairs, weight):
    """Union-find over nodes: {root: summed weight of its edges}."""
    par = list(range(n))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    out = Counter()
    for (a, _), w in zip(pairs, weight):
        out[find(a)] += w
    return out, find


def packed(obj, quality):
    import brotli
    raw = json.dumps(obj, separators=(",", ":")).encode()
    return {"bytes": len(raw), "brotli": len(brotli.compress(raw, quality=quality))}


def pct(v, qs=(50, 90, 100)):
    return [round(float(x), 1) for x in np.percentile(v, qs)] if len(v) else []


def road_lanes(R):
    """Every lane of the road graph: per lane its edge, dir, number, offset and width; per (edge, dir) its lanes' ids."""
    E, cl = R["edges"], R["classes"]
    L = {"edge": [], "dir": [], "i": [], "off": [], "w": []}
    by = defaultdict(list)
    for e in range(len(E["a"])):
        for d, i, off, w in lanes_of(cl[E["cls"][e]], E["oneway"][e], E["lanes"][e], E["car"][e], E["psv"][e]):
            by[(e, d)].append(len(L["edge"]))
            L["edge"].append(e), L["dir"].append(d), L["i"].append(i), L["off"].append(off), L["w"].append(w)
    return L, by


def junction_paths(R, H, by, P):
    """The connectors of every junction and the joins between them. Returns (pairs [(lane, lane)], stats)."""
    E = R["edges"]
    node_j = {}
    for j, ns in enumerate(R["junctions"]):
        for n in ns:
            node_j[n] = j
    at = defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append(e), at[E["b"][e]].append(e)
    head = {}
    for h in H["heads"]:
        if h["kind"] == "car":
            head[(h["stop"][0], h["stop"][2])] = h
    apps = defaultdict(list)
    for a in R["approaches"]:
        apps[a["junction"]].append(a)

    def heading_in(e, d):
        p = P[e]
        v = p[-1] - p[-2] if d > 0 else p[0] - p[1]
        return v / (np.hypot(*v) or 1)

    def heading_out(e, d):
        p = P[e]
        v = p[1] - p[0] if d > 0 else p[-2] - p[-1]
        return v / (np.hypot(*v) or 1)

    pairs, st = [], Counter()
    for j, ns in enumerate(R["junctions"]):
        inner = {e for n in ns for e in at[n] if node_j.get(E["a"][e]) == j and node_j.get(E["b"][e]) == j}
        exits = []
        for n in ns:
            for e in at[n]:
                if e in inner:
                    continue
                d = 1 if E["a"][e] == n else -1
                if by.get((e, d)):
                    exits.append((e, d))
        st["junctions"] += 1
        for a in apps.get(j, ()):
            lin = by.get((a["edge"], a["dir"]))
            if not lin:
                continue
            st["approaches"] += 1
            h = head.get(tuple(a.get("stopEdge", (a["edge"], a["dir"])))) or head.get((a["edge"], a["dir"]))
            allowed = {tuple(x) for x in h["exits"]} if h else None
            hi, n_moves = heading_in(a["edge"], a["dir"]), 0
            for e, d in exits:
                if e == a["edge"] or (allowed is not None and (e, d) not in allowed):
                    continue
                lout = by[(e, d)]
                c = connectors(len(lin), len(lout), turn(hi, heading_out(e, d)), len(ns) > 1)
                n_moves += bool(c)
                pairs.extend((lin[i], lout[k]) for i, k in c)
            st["movements"] += n_moves
            st["approaches with no way out"] += not n_moves
    for n, es in at.items():
        if n in node_j or len(es) != 2:
            st["dead ends"] += len(es) == 1 and n not in node_j
            continue
        for x, y in ((es[0], es[1]), (es[1], es[0])):
            dx = 1 if E["b"][x] == n else -1
            dy = 1 if E["a"][y] == n else -1
            lin, lout = by.get((x, dx)), by.get((y, dy))
            if lin and lout:
                st["joins"] += 1
                st["joins where the lanes' number changes"] += len(lin) != len(lout)
                pairs.extend((lin[min(i, len(lin) - 1)], lout[min(i, len(lout) - 1)]) for i in range(max(len(lin), len(lout))))
    st["connectors"] = len(pairs)
    return pairs, dict(st), head


def lights(R, H, J, by, head):
    """Each signalled approach's car head and group; each lane's group index."""
    groups = {}
    for j in J["junctions"]:
        for g in j["groups"]:
            groups[g["id"]] = (j["ctl"], g["kind"])
    st, lane_group, none = Counter(), {}, Counter()
    for a in R["approaches"]:
        if not by.get((a["edge"], a["dir"])):
            continue
        h = head.get(tuple(a.get("stopEdge", (a["edge"], a["dir"])))) or head.get((a["edge"], a["dir"]))
        if a["kind"] == "signals":
            st["signalled approaches"] += 1
            st["with a car head"] += bool(h)
            st["with a head and its group"] += bool(h and h["group"] in groups)
            if not (h and h["group"] in groups):    # (street_heads.py gives none on a compound junction's inner link,
                # on a service road with nothing mapped, or where the maintainer said so)
                st["lanes on them with no head"] += len(by[(a["edge"], a["dir"])])
                none[R["classes"][R["edges"]["cls"][a["edge"]]]] += 1
        elif h:
            st["approaches OSM maps no signal on, with a car head (a tram's or walkers' junction)"] += 1
        if h and h["group"] in groups:
            for ln in by[(a["edge"], a["dir"])]:
                lane_group[ln] = h["group"]
    st["car heads"] = sum(1 for h in H["heads"] if h["kind"] == "car")
    st["car heads with a group"] = sum(1 for h in H["heads"] if h["kind"] == "car" and h["group"] in groups)
    st["lanes with a group"] = len(lane_group)
    return {**st, "signalled approaches with no head, by class": dict(none.most_common())}, lane_group, groups


def walkers(R, F, H, groups, platforms):
    E = F["edges"]
    n = len(F["nodes"]["id"])
    walk = [i for i in range(len(E["a"])) if E["walk"][i]]
    comp, find = components(n, [(E["a"][i], E["b"][i]) for i in walk], [E["length"][i] / 1e6 for i in walk])
    top = comp.most_common(3)
    total = sum(comp.values())
    out = {"edges": len(E["a"]), "walked": len(walk), "km": round(total, 1), "components": len(comp),
           "largest component, km and share": [round(top[0][1], 1), round(top[0][1] / total, 4)],
           "next two, km": [round(t[1], 2) for t in top[1:]],
           "by `on` (0 own way, 1 tagged sidewalk, 2 carriageway, 3 survey's sidewalk), km": {
               str(k): round(sum(E["length"][i] for i in walk if E["on"][i] == k) / 1e6, 1) for k in range(4)}}
    heads = [h for h in H["heads"] if h["kind"] == "walk"]
    keyed = defaultdict(set)
    for h in heads:
        for k in h["moves"].get("crossings", ()):
            keyed[k].add(h["group"])
    cs = Counter()
    for c in R["crossings"]:
        if "foot" not in c:
            continue
        key = ("t" if c["kind"] == "tram" else "r") + str(c["id"])
        cs[f"{c['kind']} / {c['control']}"] += 1
        if c["control"] == "signals":
            g = keyed.get(key)
            cs[f"{c['kind']} signalled, with a walkers' group"] += bool(g and all(x in groups for x in g))
    out["crossings of a footway"] = dict(cs)
    out["walkers' heads"] = len(heads)
    out["walkers' groups"] = len({h["group"] for h in heads})
    out["groups with a button"] = len({h["group"] for h in heads if h.get("button")})
    # the stops: each platform's outline to the nearest walked edge
    lines = np.array([shapely.LineString(points(E["xy"][i])) for i in walk], dtype=object)
    tree = shapely.STRtree(lines)
    main = top[0][0]
    d_all, in_main, far = [], 0, []
    for k, p in enumerate(platforms["platforms"]):
        g = shapely.Polygon(p["p"]) if len(p["p"]) > 2 else shapely.LineString(p["p"])
        i, d = tree.query_nearest(g, return_distance=True, all_matches=False)
        d_all.append(float(d[0]))
        ok = find(E["a"][walk[int(i[0])]]) == main
        in_main += ok
        if d[0] > FOOT_NEAR[-1] or not ok:
            far.append({"platform": k, "name": p.get("name"), "m": round(float(d[0]), 1), "main": bool(ok)})
    d_all = np.asarray(d_all)
    out["stops"] = {"platforms": len(d_all), **{f"within {m:g} m of a walked edge": int((d_all <= m).sum()) for m in FOOT_NEAR},
                    "whose nearest edge is of the largest component": in_main, "m to it, p50/p90/max": pct(d_all),
                    "footway edges of class platform": sum(1 for i in walk if F["classes"][E["cls"][i]] == "platform"),
                    "far or apart": far[:40]}
    return out


def on_rails(R, G, L, P):
    """The lanes' stretches on the rails as intervals, and the level crossings the roads file already holds."""
    tp = [points(x) for x in G["edges"]["xy"]]
    tl = np.array([shapely.LineString(p) for p in tp], dtype=object)
    tree = shapely.STRtree(tl)
    near = set()
    for e, p in P.items():
        if len(tree.query(shapely.LineString(p), predicate="dwithin", distance=ON_RAILS + 8)):
            near.add(e)
    out, metres = [], 0.0
    for ln in range(len(L["edge"])):
        e = L["edge"][ln]
        if e not in near:
            continue
        p = offset_line(P[e], L["off"][ln])
        if L["dir"][ln] < 0:
            p = p[::-1]
        line = shapely.LineString(p)
        n = max(2, int(line.length / ALONG) + 1)
        s = np.linspace(0, line.length, n)
        q = shapely.line_interpolate_point(line, s)
        idx = tree.nearest(q)
        d = shapely.distance(q, tl[idx])
        m = shapely.line_locate_point(tl[idx], q)
        run = None
        for k in range(n):
            ok = d[k] <= ON_RAILS
            if ok and k + 1 < n:  # the lane's direction against the track's there
                a, b = shapely.get_coordinates(q[k]), shapely.get_coordinates(q[k + 1])
                v = (b - a)[0]
                t = tp[idx[k]]
                j = min(len(t) - 2, int(np.searchsorted(np.cumsum(np.hypot(*np.diff(t, axis=0).T)), m[k])))
                u = t[j + 1] - t[j]
                c = abs(float(v @ u)) / ((np.hypot(*v) or 1) * (np.hypot(*u) or 1))
                ok = c >= ON_TURN
            if ok and run and run[3] == int(idx[k]):
                run[2], run[5] = s[k], m[k]
            else:
                if run and run[2] > run[1]:
                    out.append(run)
                    metres += run[2] - run[1]
                run = [ln, s[k], s[k], int(idx[k]), m[k], m[k]] if ok else None
        if run and run[2] > run[1]:
            out.append(run)
            metres += run[2] - run[1]
    iv = [[r[0], round(r[1] * 100), round(r[2] * 100), r[3], round(r[4] * 1000), round(r[5] * 1000)] for r in out]
    kinds = Counter(c["kind"] for c in R["crossings"] if "road" in c and "track" in c)
    return iv, {"road edges within reach of a track": len(near), "intervals": len(iv), "lane km on the rails": round(metres / 1000, 1),
                "level crossings of a road with the track (roads file, [track edge, mm])": dict(kinds)}


def division(R, P, by, n_squares):
    """#556's reach of the carriageway at stations, from the street surface's road cells, on a sample of squares."""
    S = load("city.streets.json")
    cell, grid, side = S["cell"], S["grid"], S["side"]
    sq = sorted((q for q in S["squares"] if q["road"]), key=lambda q: (q["i"], q["j"]))
    pick = sq[:: max(1, len(sq) // n_squares)][:n_squares]
    blob = open(os.path.join(ROOT, "data", "city.streets.bin"), "rb")
    lines = {e: shapely.LineString(p) for e, p in P.items() if by.get((e, 1)) or by.get((e, -1))}
    tree_e = list(lines)
    tree = shapely.STRtree([lines[e] for e in tree_e])
    E, cl = R["edges"], R["classes"]
    t_read = t_cast = 0.0
    stations = covered = 0
    per_lane, by_class, seen = [], defaultdict(list), defaultdict(lambda: [0, 0])
    offs = np.arange(-ACROSS, ACROSS + 1e-9, grid / 2)
    for q in pick:
        t0 = time.perf_counter()
        blob.seek(q["offset"])
        raw = zlib.decompress(blob.read(q["bytes"]))
        nb = side * side // 8
        mask = np.unpackbits(np.frombuffer(raw[:nb], dtype=np.uint8)).reshape(side, side).astype(bool)
        x0, y1 = q["i"] * cell, (q["j"] + 1) * cell
        t_read += time.perf_counter() - t0
        t0 = time.perf_counter()
        box = shapely.box(x0, y1 - cell, x0 + cell, y1)
        for k in tree.query(box, predicate="intersects"):
            e = tree_e[int(k)]
            line = lines[e]
            n = max(1, int(line.length / STATION))
            s = (np.arange(n) + 0.5) * line.length / n
            c = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
            c2 = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(s + 0.5, line.length)))
            t = c2 - c
            tl = np.hypot(t[:, 0], t[:, 1])
            tl[tl == 0] = 1
            nrm = np.stack([t[:, 1] / tl, -t[:, 0] / tl], axis=1)
            inside = (c[:, 0] >= x0) & (c[:, 0] < x0 + cell) & (c[:, 1] >= y1 - cell) & (c[:, 1] < y1)
            lanes_n = len(by.get((e, 1), ())) + len(by.get((e, -1), ()))
            name = "on a bridge or in a tunnel" if E["level"][e] else cl[E["cls"][e]].replace("_link", "")
            for a in np.nonzero(inside)[0]:
                stations += 1
                seen[name][0] += 1
                x = c[a, 0] + nrm[a, 0] * offs
                y = c[a, 1] + nrm[a, 1] * offs
                col = np.floor((x - x0) / grid).astype(int)
                row = np.floor((y1 - y) / grid).astype(int)
                ok = (col >= 0) & (col < side) & (row >= 0) & (row < side)
                m = np.zeros(len(offs), dtype=bool)
                m[ok] = mask[row[ok], col[ok]]
                mid = len(offs) // 2
                if not m[mid - 2: mid + 3].any():
                    continue
                r = mid
                while r + 1 < len(offs) and m[r + 1]:
                    r += 1
                lft = mid
                while lft - 1 >= 0 and m[lft - 1]:
                    lft -= 1
                seen[name][1] += 1
                if E["level"][e]:
                    continue
                covered += 1
                w = offs[r] - offs[lft]
                per_lane.append(w / lanes_n)
                by_class[cl[E["cls"][e]].replace("_link", "")].append(w)
        t_cast += time.perf_counter() - t0
    blob.close()
    city_stations = int(sum(lines[e].length for e in tree_e) / STATION)
    per = t_cast / max(1, stations)
    pl = np.asarray(per_lane)
    return {"squares sampled": len(pick), "of squares with a street": len(sq), "stations (every 10 m)": stations,
            "on the ground with the survey's carriageway under them": covered,
            "stations and those with the carriageway, by class": {k: v for k, v in sorted(seen.items(), key=lambda kv: -kv[1][0])},
            "s reading the squares": round(t_read, 2),
            "s casting": round(t_cast, 2), "ms a station": round(per * 1000, 3),
            "stations over the city's car edges": city_stations, "s for them at that rate": round(per * city_stations, 1),
            "carriageway m per OSM lane, p10/p50/p90": pct(pl, (10, 50, 90)),
            "share under 2.5 m a lane (the lanes do not fit)": round(float((pl < 2.5).mean()), 3) if len(pl) else None,
            "share over 5 m a lane (parking, a shoulder or lanes OSM does not count)": round(float((pl > 5).mean()), 3) if len(pl) else None,
            "carriageway m by class, p50": {k: pct(np.asarray(v), (50,))[0] for k, v in sorted(by_class.items())}}


def per_tile(T, lines, quality):
    """Polylines (m) cut to the tiles of data/tiles.json's lattice: a run of points goes to the tile it lies in, with
    the point before and after; the bytes of each tile's runs as [line, first point, mm differences]."""
    size, ox, oy = T["tile"], T["origin"][0], T["origin"][1]
    listed = {(t["e"], t["n"]) for t in T["tiles"]}
    per = defaultdict(list)
    for ln, p in enumerate(lines):
        q = np.round(p * 1000).astype(np.int64)
        tx = np.floor((p[:, 0] + ox) / size).astype(int)
        ty = np.floor((p[:, 1] + oy) / size).astype(int)
        a = 0
        for k in range(1, len(p) + 1):
            if k == len(p) or tx[k] != tx[a] or ty[k] != ty[a]:
                lo, hi = max(0, a - 1), min(len(p), k + 1)
                seg = q[lo:hi]
                per[(int(tx[a]), int(ty[a]))].append([ln, lo, np.concatenate([seg[:1], np.diff(seg, axis=0)]).ravel().tolist()])
                a = k
    sizes = {key: packed(v, quality) for key, v in per.items()}
    br = np.asarray([s["brotli"] for s in sizes.values()])
    return {"tiles with a line": len(per), "of them not in data/tiles.json": sum(1 for k in per if k not in listed),
            "bytes": int(sum(s["bytes"] for s in sizes.values())), "brotli": int(br.sum()),
            "brotli a tile, p50/p90/max": pct(br), "lines": len(lines), "runs (a line cut by a tile's edge makes more)": sum(len(v) for v in per.values())}


def files(R, L, P, pairs, lane_group, iv, quality):
    gi = {g: i for i, g in enumerate(sorted(set(lane_group.values())))}
    topo = {"format": 0, "roads": R["build"],
            "lanes": {"edge": L["edge"], "dir": L["dir"], "i": L["i"], "off": [round(o * 100) for o in L["off"]],
                      "w": [round(w * 100) for w in L["w"]]},
            "connectors": {"a": [a for a, _ in pairs], "b": [b for _, b in pairs]},
            "groups": sorted(gi), "group": [[ln, gi[g]] for ln, g in sorted(lane_group.items())], "rails": iv}
    out = {"topology": packed(topo, quality)}
    T = load("tiles.json")
    whole, n_pts = [], 0
    lines = []
    for ln in range(len(L["edge"])):
        p = offset_line(P[L["edge"][ln]], L["off"][ln])
        lines.append(p)
        q = np.round(p * 1000).astype(np.int64)
        whole.append(np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist())
        n_pts += len(q)
    out["points, city-wide"] = {**packed(whole, quality), "points": n_pts}
    out["points, per 500 m tile"] = per_tile(T, lines, quality)
    F = load("city.footways.json")
    out["footways' points, per 500 m tile"] = per_tile(T, [points(x) for x in F["edges"]["xy"]], quality)
    import brotli
    for name in ("city.roads.json", "city.footways.json", "city.heads.json", "city.junctions.json"):
        raw = open(os.path.join(ROOT, "data", name), "rb").read()
        out[name] = {"bytes": len(raw), "brotli": len(brotli.compress(raw, quality=quality))}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", help="every number, written here")
    ap.add_argument("--squares", type=int, default=100, help="street squares sampled for the division")
    ap.add_argument("--quick", action="store_true", help="brotli at quality 5")
    a = ap.parse_args(argv)
    T, t0 = {}, time.perf_counter()

    def lap(name):
        nonlocal t0
        T[name] = round(time.perf_counter() - t0, 2)
        t0 = time.perf_counter()

    R, H, J, F, G = (load(f"city.{n}.json") for n in ("roads", "heads", "junctions", "footways", "graph"))
    plats = load("city.platforms.json")
    lap("read")
    E = R["edges"]
    L, by = road_lanes(R)
    P = {e: points(E["xy"][e]) for e in {e for e, _ in by}}
    km = sum(E["length"][e] for e in L["edge"]) / 1e6
    out = {"lanes": {"road edges": len(E["a"]), "open to cars or buses": len(P), "their km": round(sum(E["length"][e] for e in P) / 1e6, 1),
                     "lanes": len(L["edge"]), "lane km": round(km, 1),
                     "edges whose lanes OSM tags": sum(1 for e in P if any(E["lanes"][e])),
                     "lanes by number an edge and direction": dict(sorted(Counter(len(v) for v in by.values()).items()))}}
    lap("lanes")
    pairs, st, head = junction_paths(R, H, by, P)
    out["junctions"] = st
    lap("junctions")
    out["lights"], lane_group, groups = lights(R, H, J, by, head)
    lap("lights")
    out["walkers"] = walkers(R, F, H, groups, plats)
    lap("walkers")
    iv, out["track"] = on_rails(R, G, L, P)
    lap("track")
    out["division"] = division(R, P, by, a.squares)
    lap("division")
    out["files"] = files(R, L, P, pairs, lane_group, iv, 5 if a.quick else 11)
    lap("files")
    out["seconds"] = {**T, "all": round(sum(T.values()), 1)}
    try:
        import psutil
        out["peak MB"] = round(getattr(psutil.Process().memory_info(), "peak_wset", psutil.Process().memory_info().rss) / 2**20)
    except ImportError:
        pass
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
