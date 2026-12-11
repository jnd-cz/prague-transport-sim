# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's lanes (#1188; step 2 of docs/decisions/2026-12-10-city-traffic.md §8): data/city.lanes.json, what cars
and buses drive on, from the carriageway's division (tools/carriageway.py, data/city.carriageway.json), the road
graph's junctions and approaches, the heads and their groups, and the track graph.

    python -P -E tools/city_lanes.py                          # data/city.lanes.json and its counts
    python -P -E tools/city_lanes.py --no-write --json OUT    # the counts alone
    python -P -E tools/city_lanes.py --carriageway F --out G  # from another division's file (a --box build: a day's try)

**A lane** is a strip of the division nobody else drives on: of kind `drive`, `bus` (a bus lane; `taxi` where taxis
may use it), `cycle`, or `parking` (nobody drives there, also where no car stands: the maintainer, PR #1187). Its
identity is (road edge, direction, kind, number): direction 1 the edge's a to b, -1 back, 0 a lane used both ways
(and a parking strip's); the number counts a direction's driving lanes from the driver's left, a parking strip's its
side (-1 left of a to b, 1 right, 0 a row inside). Its place is its edge's line in data/city.roads.json moved across:
`off` the middle's offset and `w` the width, cm, positive to the right of a to b, one figure where every station has
the same and else one a station (null where the lane is not there: a parking strip begins and ends, the paint shows a
lane more for a stretch). The stations are the division's: n = max(1, round(length / `station`)) of them along the
edge, at (k + 0.5) / n of its length. A lane's `on` says per station whether it lies on the rails (1) where the
division read the survey.

**Connectors** (`connectors`, lane to lane): at a junction, from each approach's driving lanes at its end to each
exit's at its start: straight on lane to lane (the lanes over share the last), a turn from the lane on its side;
by OSM's `turn:lanes` where the way has it and it counts the approach's lanes (`connectors`); at a signalled approach
only to the exits its car head leads to (data/city.heads.json). At a node where two edges
meet and no junction is, the lanes run on (`joins`, the same shape).
**Lights and stop lines**: `group` [lane, index into `groups`] the group of the lane's approach's car head
(data/city.junctions.json); `stops` [lane, mm along its edge] the approach's stop place for each of its lanes;
`unlit` [lane, reason] a lane of an approach OSM signals with no head: `inner` (an edge inside its junction) or
`side` (street_heads.py gives its approach none: it gives way).
**The track**: `rails` [lane, cm from, cm to along the lane's edge, track edge, mm from, mm to] where a lane runs on
a track (within ON_RAILS m of its axis and ON_TURN of its direction); `crossings` [index into the roads file's
crossings, lane, cm along its edge] for each lane a crossing's road edge has there; `over` [connector, track edge,
mm] where a connector's chord crosses a track.
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "data", "city.lanes.json")
ISSUE = 1188
KINDS = ("drive", "bus", "cycle", "parking")   # the division's kinds that are lanes
DRIVEN = ("drive", "bus")
TURN = math.radians(40)     # a connector turning more than this is a turn, from the lane on its side
BACK = math.radians(150)    # and more than this, in a junction of several nodes, the way back: none
ALONG = 4.0                 # m between a lane's points tested against the track
ON_RAILS = 1.6              # m from a track's axis: a car there drives on the rails (#556's comment, Karmelitská)
ON_TURN = math.cos(math.radians(30))


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def points(flat):
    """An edge's points in m from the file's mm differences."""
    a = np.asarray(flat, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(a, axis=0) / 1000.0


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


def connectors(n_in, n_out, angle, several=False, marked=None):
    """The lane pairs [(lane in, lane out)] of one movement, lanes numbered from the driver's left: straight on lane to
    lane (the lanes over share the last), a turn from the lane on its side into the lane on that side.
    marked: OSM's `turn:lanes` of the approach, per lane the set of what it is marked for (`left`, `through`, `right`;
    empty: anything), where it counts the approach's lanes: the movement then leaves by the lanes marked for it, a
    left turn's and the way straight on's from the exit's left lane on, a right turn's up to its right lane. A
    movement no lane is marked for goes by the rule (the tag is the street's as mapped, not a ban)."""
    if several and abs(angle) > BACK:
        return []
    kind = "left" if angle > TURN else "right" if angle < -TURN else "through"
    if marked and len(marked) == n_in:
        mine = [i for i, m in enumerate(marked) if not m or kind in m]
        if mine and any(marked):
            if kind == "right":
                return [(i, max(0, n_out - len(mine) + k)) for k, i in enumerate(mine)]
            return [(i, min(k, n_out - 1)) for k, i in enumerate(mine)]
    if kind == "left":
        return [(0, 0)]
    if kind == "right":
        return [(n_in - 1, n_out - 1)]
    return [(min(i, n_in - 1), min(i, n_out - 1)) for i in range(max(n_in, n_out))]


def turn_marks(value):
    """OSM's `turn:lanes` value as per lane, from the driver's left, the set of left, through, right it is marked for
    (slight and sharp turns as their side's, a merge as the way straight on; `none` and an empty place: anything)."""
    out = []
    for lane in value.split("|"):
        got = set()
        for word in lane.split(";"):
            w = word.strip()
            if "left" in w and not w.startswith("merge"):
                got.add("left")
            elif "right" in w and not w.startswith("merge"):
                got.add("right")
            elif w == "through" or w.startswith("merge"):
                got.add("through")
            elif w == "reverse":
                got.add("left")
        out.append(got)
    return out


def turn_tags(E):
    """{(edge, direction): per lane its marks} of the road edges whose OSM way has `turn:lanes` (the edge's a to b is
    its way's direction; the tag with no direction is a one-way street's own)."""
    import osm_local
    of = defaultdict(list)
    for e, w in enumerate(E["way"]):
        of[w].append(e)
    out = {}
    for w in osm_local.ways(lambda t: "highway" in t and any(k.startswith("turn:lanes") for k in t)):
        t = w["tags"]
        for e in of.get(w["id"], ()):
            for key, d in (("turn:lanes:forward", 1), ("turn:lanes:backward", -1), ("turn:lanes", E["oneway"][e] or 1)):
                if t.get(key) and (e, d) not in out:
                    out[(e, d)] = turn_marks(t[key])
    return out


def station_frame(p, n):
    """The division's stations along an edge's points: (x, y, nx, ny) arrays of n, the normal to the right of a to b
    (tools/carriageway.py `stations`: the same places)."""
    d = np.diff(p, axis=0)
    ln = np.hypot(d[:, 0], d[:, 1])
    cum = np.concatenate([[0], np.cumsum(ln)])
    s = (np.arange(n) + 0.5) * cum[-1] / n
    k = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(ln) - 1)
    safe = np.where(ln[k] > 0, ln[k], 1)
    t = (s - cum[k]) / safe
    return p[k, 0] + d[k, 0] * t, p[k, 1] + d[k, 1] * t, d[k, 1] / safe, -d[k, 0] / safe, s


def lanes_from(C):
    """Every lane of the division's file C: the table L (edge, dir, i, kind, off, w, on: per lane; off and w in cm, a
    figure or one a station) and, per (edge, direction), the driving lanes at the direction's far end (`into`: where
    it enters a junction) and at its near end (`out_of`), each from the driver's left."""
    kinds = C["kinds"]
    L = {k: [] for k in ("edge", "dir", "i", "kind", "off", "w", "on", "taxi")}
    into, out_of = defaultdict(list), defaultdict(list)
    for rec in C["edges"]:
        e = rec["e"]
        ends = defaultdict(lambda: ([], []))
        for s in rec["strips"]:
            kind = kinds[s[0]]
            if kind not in KINDS:
                continue
            a, b = s[3], s[4]
            off = [None if x is None else (x + y) // 2 for x, y in zip(a, b)]
            w = [None if x is None else y - x for x, y in zip(a, b)]
            if all(v is None for v in off):
                continue
            flat = lambda v: v[0] if all(x == v[0] for x in v) else v   # noqa: E731
            ln = len(L["edge"])
            L["edge"].append(e), L["dir"].append(s[1]), L["i"].append(s[2]), L["kind"].append(KINDS.index(kind))
            L["off"].append(flat(off)), L["w"].append(flat(w))
            extra = s[5] if len(s) > 5 else ""
            L["on"].append(extra if kind == "drive" and "1" in extra else None)
            L["taxi"].append(bool(kind == "bus" and "t" in extra))
            if kind in DRIVEN:
                for d in ((s[1],) if s[1] else (1, -1)):   # (a lane used both ways is each direction's)
                    far, near = (-1, 0) if d > 0 else (0, -1)
                    if off[far] is not None:
                        ends[d][0].append((off[far] * d, ln))
                    if off[near] is not None:
                        ends[d][1].append((off[near] * d, ln))
        for d, (far, near) in ends.items():
            into[(e, d)] = [ln for _, ln in sorted(far)]
            out_of[(e, d)] = [ln for _, ln in sorted(near)]
    return L, into, out_of


def junction_paths(R, H, into, out_of, P, turns=None):
    """The connectors of every junction and the joins between them: (pairs [(lane, lane)], joins [(lane, lane)], the
    counts, the car heads by their stop's (edge, direction)). turns: `turn_tags`' marks."""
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

    pairs, joins, st = [], [], Counter()
    for j, ns in enumerate(R["junctions"]):
        inner = {e for n in ns for e in at[n] if node_j.get(E["a"][e]) == j and node_j.get(E["b"][e]) == j}
        exits = []
        for n in ns:
            for e in at[n]:
                if e in inner:
                    continue
                d = 1 if E["a"][e] == n else -1
                if out_of.get((e, d)):
                    exits.append((e, d))
        st["junctions"] += 1
        for a in apps.get(j, ()):
            lin = into.get((a["edge"], a["dir"]))
            if not lin:
                continue
            st["approaches"] += 1
            h = head.get(tuple(a.get("stopEdge", (a["edge"], a["dir"])))) or head.get((a["edge"], a["dir"]))
            allowed = {tuple(x) for x in h["exits"]} if h else None
            hi, n_moves = heading_in(a["edge"], a["dir"]), 0
            marked = (turns or {}).get((a["edge"], a["dir"]))
            if marked:
                st["approaches with turn:lanes"] += 1
                st["of them counting the approach's lanes"] += len(marked) == len(lin)
            for e, d in exits:
                if e == a["edge"] or (allowed is not None and (e, d) not in allowed):
                    continue
                lout = out_of[(e, d)]
                c = connectors(len(lin), len(lout), turn(hi, heading_out(e, d)), len(ns) > 1, marked)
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
            lin, lout = into.get((x, dx)), out_of.get((y, dy))
            if lin and lout:
                st["joins"] += 1
                st["joins where the lanes' number changes"] += len(lin) != len(lout)
                joins.extend((lin[min(i, len(lin) - 1)], lout[min(i, len(lout) - 1)]) for i in range(max(len(lin), len(lout))))
    st["connectors"] = len(pairs)
    st["join pairs"] = len(joins)
    return pairs, joins, dict(st), head


def lights(R, H, J, into, head):
    """Each signalled approach's car head and group: (the counts, {lane: group}, the groups, {lane: stop mm},
    {lane: why it has no light at a signalled junction})."""
    E = R["edges"]
    groups = {}
    for j in J["junctions"]:
        for g in j["groups"]:
            groups[g["id"]] = (j["ctl"], g["kind"])
    node_j = {n: j for j, ns in enumerate(R["junctions"]) for n in ns}
    st, lane_group, none, stops, unlit = Counter(), {}, Counter(), {}, {}
    for a in R["approaches"]:
        mine = into.get((a["edge"], a["dir"]))
        if not mine:
            continue
        key = tuple(a.get("stopEdge", (a["edge"], a["dir"])))
        h = head.get(key) or head.get((a["edge"], a["dir"]))
        for ln in into.get(key) or mine:   # (the stop lies on the approach's own edge, or on the one before it)
            stops[ln] = int(a["stop"])
        if a["kind"] == "signals":
            st["signalled approaches"] += 1
            st["with a car head"] += bool(h)
            st["with a head and its group"] += bool(h and h["group"] in groups)
            if not (h and h["group"] in groups):    # (street_heads.py gives none on a compound junction's inner link,
                # on a service road with nothing mapped, or where the maintainer said so)
                st["lanes on them with no head"] += len(mine)
                none[R["classes"][E["cls"][a["edge"]]]] += 1
                e = a["edge"]
                inner = node_j.get(E["a"][e]) is not None and node_j.get(E["a"][e]) == node_j.get(E["b"][e])
                for ln in mine:
                    unlit[ln] = "inner" if inner else "side"
        elif h:
            st["approaches OSM maps no signal on, with a car head (a tram's or walkers' junction)"] += 1
        if h and h["group"] in groups:
            for ln in mine:
                lane_group[ln] = h["group"]
    st["car heads"] = sum(1 for h in H["heads"] if h["kind"] == "car")
    st["car heads with a group"] = sum(1 for h in H["heads"] if h["kind"] == "car" and h["group"] in groups)
    st["lanes with a group"] = len(lane_group)
    st["lanes at a signalled approach with neither a group nor a reason"] = sum(
        1 for a in R["approaches"] if a["kind"] == "signals"
        for ln in into.get((a["edge"], a["dir"])) or () if ln not in lane_group and ln not in unlit)
    return ({**st, "signalled approaches with no head, by class": dict(none.most_common())}, lane_group, groups, stops, unlit)


MOUTH_MAX = 30.0   # m: a lane ends no further than this before its edge's end
MOUTH_SHARE = 0.45  # and no further than this share of its edge
MOUTH_ANGLE = 0.26  # sine of 15 degrees: an edge going on at less than this is no crossing street
MOUTH_HALF = 3.5    # m: half a street the division has no station of


def junction_inner(R):
    """The road edges with both ends in one junction: a path through passes over them, they hold no lane."""
    E, node_j = R["edges"], {n: j for j, ns in enumerate(R["junctions"]) for n in ns}
    return {e for e in range(len(E["a"])) if E["a"][e] in node_j and node_j[E["a"][e]] == node_j.get(E["b"][e])}


def mouths(C, R, P):
    """Where each edge's lanes end before a node where streets meet: {(edge, 0 at a | 1 at b): m back from the node}.
    Back to where the edge's own kerbs clear the kerbs of every street crossing it there: for a crossing street of
    half width w at angle t to an edge of half width h, (w + h |cos t|) / sin t; half widths are the division's kerbs
    at the edge's last three stations there. No more than MOUTH_MAX m and MOUTH_SHARE of the edge."""
    E = R["edges"]
    half = {}
    for ed in C["edges"]:
        k = ed.get("kerb")
        if not k:
            continue
        for end, sl in ((0, slice(0, 3)), (1, slice(-3, None))):
            v = [float(np.median([abs(x) for x in side[sl] if x is not None])) for side in k
                 if any(x is not None for x in side[sl])]
            if v:
                half[(ed["e"], end)] = max(v) / 100   # (the wider side: the lanes clear both kerbs)
    at = defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append((e, 0)), at[E["b"][e]].append((e, 1))

    def away(e, end):
        p = P.get(e)
        if p is None:
            p = points(E["xy"][e])
        v = p[1] - p[0] if end == 0 else p[-2] - p[-1]
        return v / (np.hypot(*v) or 1)
    out = {}
    for n, es in at.items():
        if len(es) < 3:
            continue
        u = {x: away(*x) for x in es}
        for x in es:
            if x[0] not in P:
                continue
            h, d = half.get(x, MOUTH_HALF), 0.0
            for y in es:
                if y == x:
                    continue
                sin, cos = abs(u[x][0] * u[y][1] - u[x][1] * u[y][0]), abs(u[x][0] * u[y][0] + u[x][1] * u[y][1])
                if sin >= MOUTH_ANGLE:
                    d = max(d, (half.get(y, MOUTH_HALF) + h * cos) / sin)
            if d:
                out[x] = round(float(min(d, MOUTH_MAX, MOUTH_SHARE * E["length"][x[0]] / 1000)), 2)
    return out


def lane_line(L, ln, P, frames):
    """A lane's middle as points (m) in its edge's direction a to b, and the m along the edge of each: the stations
    where it is there, each moved across by its offset; a lane of one figure is its edge's line moved across."""
    e, off = L["edge"][ln], L["off"][ln]
    if not isinstance(off, list):
        p = offset_line(P[e], off / 100)
        d = np.diff(P[e], axis=0)
        return p, np.concatenate([[0], np.cumsum(np.hypot(d[:, 0], d[:, 1]))])
    x, y, nx, ny, s = frames(e, len(off))
    k = np.asarray([i for i, v in enumerate(off) if v is not None])
    o = np.asarray([off[i] for i in k]) / 100
    return np.stack([x[k] + nx[k] * o, y[k] + ny[k] * o], axis=1), s[k]


def on_rails(G, L, P, frames):
    """The lanes' stretches on the rails as intervals [lane, cm from, cm to along its edge, track edge, mm from, mm
    to], and the counts."""
    tp = [points(x) for x in G["edges"]["xy"]]
    tl = np.array([shapely.LineString(p) for p in tp], dtype=object)
    tree = shapely.STRtree(tl)
    near = {e for e, p in P.items() if len(tree.query(shapely.LineString(p), predicate="dwithin", distance=ON_RAILS + 8))}
    out, metres = [], 0.0
    for ln in range(len(L["edge"])):
        if L["edge"][ln] not in near or KINDS[L["kind"][ln]] not in DRIVEN:
            continue
        p, along = lane_line(L, ln, P, frames)
        if len(p) < 2:
            continue
        line = shapely.LineString(p)
        n = max(2, int(line.length / ALONG) + 1)
        s = np.linspace(0, line.length, n)
        seg = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        on_edge = np.interp(s, seg, along)   # (m along the edge of each tested point)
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
                ok = abs(float(v @ u)) / ((np.hypot(*v) or 1) * (np.hypot(*u) or 1)) >= ON_TURN
            if ok and run and run[3] == int(idx[k]):
                run[2], run[5] = on_edge[k], m[k]
            else:
                if run and run[2] > run[1]:
                    out.append(run)
                    metres += run[2] - run[1]
                run = [ln, on_edge[k], on_edge[k], int(idx[k]), m[k], m[k]] if ok else None
        if run and run[2] > run[1]:
            out.append(run)
            metres += run[2] - run[1]
    iv = [[r[0], round(r[1] * 100), round(r[2] * 100), r[3], round(r[4] * 1000), round(r[5] * 1000)] for r in out]
    return iv, {"road edges within reach of a track": len(near), "intervals": len(iv), "lane km on the rails": round(metres / 1000, 1)}, (tl, tree)


def crossed(R, L, P, frames):
    """Per crossing of the roads file with a road edge, the lanes that edge has there: [crossing, lane, cm along the
    edge] (a parking strip is crossed like a lane: a walker steps through it)."""
    E = R["edges"]
    of = defaultdict(list)
    for ln, e in enumerate(L["edge"]):
        of[e].append(ln)
    out, n = [], 0
    for c, x in enumerate(R["crossings"]):
        e = x.get("road")
        if e is None:
            continue
        if isinstance(e, list):   # (a footway's crossing: [road edge, mm]; a track's level crossing: the edge alone)
            e, s = e[0], e[1] / 1000
        if e not in of or e not in P:
            continue
        if not isinstance(x["road"], list):
            s = float(shapely.line_locate_point(shapely.LineString(P[e]), shapely.Point(x["xy"][0] / 1000, x["xy"][1] / 1000)))
        total = E["length"][e] / 1000
        hit = False
        for ln in of[e]:
            off = L["off"][ln]
            if isinstance(off, list):
                k = min(len(off) - 1, max(0, int(s / total * len(off)))) if total > 0 else 0
                if off[k] is None:
                    continue
            out.append([c, ln, round(s * 100)])
            hit = True
        n += hit
    return out, {"crossings with a road edge that has lanes": n, "lanes crossed": len(out)}


def over_track(pairs, L, P, frames, track):
    """Where a connector's chord (its lane's end to the next lane's start) crosses a track: [connector, track edge, mm]."""
    tl, tree = track
    ends = {}

    def end(ln, far):
        if (ln, far) not in ends:
            p, _ = lane_line(L, ln, P, frames)
            d = L["dir"][ln] or 1
            ends[(ln, far)] = p[-1 if (d > 0) == far else 0] if len(p) else None
        return ends[(ln, far)]
    out = []
    segs, ids = [], []
    for c, (a, b) in enumerate(pairs):
        pa, pb = end(a, True), end(b, False)
        if pa is None or pb is None or np.hypot(*(pb - pa)) < 0.5:
            continue
        segs.append(shapely.LineString([pa, pb]))
        ids.append(c)
    if not segs:
        return out
    segs = np.asarray(segs, dtype=object)
    ia, ib = tree.query(segs, predicate="crosses")
    for i, j in zip(ia.tolist(), ib.tolist()):
        pt = shapely.intersection(segs[i], tl[j])
        for g in shapely.get_parts(pt):
            if shapely.get_type_id(g) == 0:
                out.append([ids[i], int(j), int(round(float(shapely.line_locate_point(tl[j], g)) * 1000))])
    return out


NARROW = 2.3    # m: a driving lane narrower than this (rules.md: under 2.3 m no lane fits)
KINK = 1.0      # m: a lane's middle moving more than this across from one station to the next
DOUBLED = 2.2   # m: another edge's lane the same way this near (two lanes where one is)


def realistic(R, L, P, frames, surface=None, platforms=None):
    """The driving lanes against the street surface, the platforms and each other, at their stations: what tools/lint.js
    `lanes-realistic` counts on a line's network, on the city's lanes. Counted, not judged:
      narrow    a station where a lane is under NARROW m wide
      kink      a step from one station to the next where a lane's middle moves over KINK m across
      off       a station whose lane's middle is on no road cell of the street surface (where the surface has its square)
      stop      a station whose lane's middle lies in a tram platform's outline
      doubled   a station with another edge's lane the same way within DOUBLED m"""
    from scipy.spatial import cKDTree
    X, Y, HX, HY, ED, n = [], [], [], [], [], Counter()
    for ln in range(len(L["edge"])):
        if KINDS[L["kind"][ln]] not in DRIVEN:
            continue
        e, off, w = L["edge"][ln], L["off"][ln], L["w"][ln]
        m = len(off) if isinstance(off, list) else max(1, int(round(R["edges"]["length"][e] / 1000 / R.get("station", 10.0))))
        x, y, nx, ny, _ = frames(e, m) if isinstance(off, list) else station_frame(P[e], m)
        o = np.asarray([np.nan if v is None else v / 100 for v in off]) if isinstance(off, list) else np.full(m, off / 100)
        ws = np.asarray([np.nan if v is None else v / 100 for v in w]) if isinstance(w, list) else np.full(m, w / 100)
        ok = np.isfinite(o)
        n["stations"] += int(ok.sum())
        n["narrow"] += int((ws[ok] < NARROW - 0.005).sum())
        both = ok[1:] & ok[:-1]
        n["steps"] += int(both.sum())
        n["kink"] += int((np.abs(np.diff(o))[both] > KINK).sum())
        d = L["dir"][ln] or 1
        X += (x[ok] + nx[ok] * o[ok]).tolist()
        Y += (y[ok] + ny[ok] * o[ok]).tolist()
        HX += (-ny[ok] * d).tolist()
        HY += (nx[ok] * d).tolist()
        ED += [e] * int(ok.sum())
    X, Y, HX, HY, ED = (np.asarray(v) for v in (X, Y, HX, HY, ED))
    if surface is not None and len(X):
        cells = np.concatenate([surface.at(X[a:a + 50000], Y[a:a + 50000]) for a in range(0, len(X), 50000)])
        has = np.asarray([(int(i), int(j)) in surface.sq for i, j in zip(np.floor(X / surface.cell), np.floor(Y / surface.cell))])
        n["stations on the street surface's squares"] = int(has.sum())
        n["off"] = int((has & ((cells & 1) == 0)).sum())
    if platforms and len(X):
        polys = [shapely.Polygon(p["p"]) for p in platforms["platforms"] if len(p["p"]) > 2]
        tree = shapely.STRtree(np.asarray(polys, dtype=object))
        hit, _ = tree.query(shapely.points(X, Y), predicate="within")
        n["stop"] = len(set(hit.tolist()))
    if len(X) > 1:
        pairs = cKDTree(np.stack([X, Y], axis=1)).query_pairs(DOUBLED, output_type="ndarray")
        if len(pairs):
            a, b = pairs[:, 0], pairs[:, 1]
            same = (ED[a] != ED[b]) & (HX[a] * HX[b] + HY[a] * HY[b] > 0.9)
            n["doubled"] = len(set(a[same].tolist()) | set(b[same].tolist()))
    return dict(n)


def build(C, R, H, J, G, turns=None, surface=None, platforms=None, log=print):
    """The lanes file's content and its counts."""
    E = R["edges"]
    T, t0 = {}, time.perf_counter()

    def lap(name):
        nonlocal t0
        T[name] = round(time.perf_counter() - t0, 2)
        t0 = time.perf_counter()
    inner = junction_inner(R)
    L, into, out_of = lanes_from({**C, "edges": [ed for ed in C["edges"] if ed["e"] not in inner]})
    P = {e: points(E["xy"][e]) for e in set(L["edge"])}
    M = mouths(C, R, P)
    # (each lane's span along its edge, cm: from the mouth at a to the mouth at b)
    L["from"] = [int(round(M.get((e, 0), 0) * 100)) for e in L["edge"]]
    L["to"] = [int(round(E["length"][e] / 10 - M.get((e, 1), 0) * 100)) for e in L["edge"]]
    held = {}

    def frames(e, n):
        if e not in held:
            held[e] = station_frame(P[e], n)
        return held[e]
    kinds = Counter(KINDS[k] for k in L["kind"])
    km = Counter()
    per = Counter()
    for ln, e in enumerate(L["edge"]):
        off = L["off"][ln]
        share = 1.0 if not isinstance(off, list) else sum(v is not None for v in off) / len(off)
        km[KINDS[L["kind"][ln]]] += E["length"][e] / 1e6 * share
    for (e, d), v in into.items():
        per[len(v)] += 1
    numbers = {"lanes": {"road edges with a lane": len(P), "lanes": len(L["edge"]), "by kind": dict(kinds),
                         "km by kind": {k: round(v, 1) for k, v in km.items()},
                         "lanes with an offset a station (the others one figure)": sum(isinstance(o, list) for o in L["off"]),
                         "driving lanes used both ways": sum(1 for ln in range(len(L["edge"])) if L["dir"][ln] == 0 and KINDS[L["kind"][ln]] in DRIVEN),
                         "edge directions by driving lanes at their far end": dict(sorted(per.items())),
                         "edges inside a junction, with no lane": len(inner & {ed["e"] for ed in C["edges"]}),
                         "edge ends cut back to their junction's mouth": len(M),
                         "m cut back, median and 90th percentile": [round(float(np.percentile(list(M.values()), q)), 1) for q in (50, 90)] if M else []}}
    lap("lanes")
    pairs, joins, numbers["junctions"], head = junction_paths(R, H, into, out_of, P, turns)
    lap("junctions")
    numbers["lights"], lane_group, groups, stops, unlit = lights(R, H, J, into, head)
    lap("lights")
    iv, numbers["track"], track = on_rails(G, L, P, frames)
    # (the stretches on the rails inside the lane's span; the mouth's part is the connectors', `over`)
    iv = [[ln, max(a, L["from"][ln]), min(b, L["to"][ln]), *rest] for ln, a, b, *rest in iv if min(b, L["to"][ln]) > max(a, L["from"][ln])]
    lap("rails")
    cross, numbers["crossings"] = crossed(R, L, P, frames)
    over = over_track(pairs + joins, L, P, frames, track)
    numbers["track"]["connectors and joins over a track"] = len({c for c, _, _ in over})
    lap("crossings")
    numbers["lanes-realistic"] = realistic({**R, "station": C["station"]}, L, P, frames, surface, platforms)
    lap("realistic")
    gi = {g: i for i, g in enumerate(sorted(set(lane_group.values())))}
    doc = {"format": 1, "roads": R["build"], "carriageway": C.get("roads"), "station": C["station"], "kinds": list(KINDS),
           "lanes": {"edge": L["edge"], "dir": L["dir"], "i": L["i"], "kind": L["kind"], "off": L["off"], "w": L["w"],
                     "from": L["from"], "to": L["to"],
                     "on": {str(ln): v for ln, v in enumerate(L["on"]) if v}, "taxi": [ln for ln, v in enumerate(L["taxi"]) if v]},
           "connectors": {"a": [a for a, _ in pairs], "b": [b for _, b in pairs]},
           "joins": {"a": [a for a, _ in joins], "b": [b for _, b in joins]},
           "groups": sorted(gi), "group": [[ln, gi[g]] for ln, g in sorted(lane_group.items())],
           "stops": [[ln, mm] for ln, mm in sorted(stops.items())], "unlit": [[ln, why] for ln, why in sorted(unlit.items())],
           "rails": iv, "crossings": cross, "over": over}
    numbers["seconds"] = T
    return doc, numbers


def write(doc, numbers, C, path=OUT):
    import sources
    doc = dict(doc)
    doc["counts"] = numbers
    prov = (C.get("provenance") or {}).get("lists", {}).get("lanes")
    if prov:
        doc["provenance"] = sources.stamp("city_lanes.py", {"lanes": {k: prov[k] for k in ("layer", "levels", "count", "unit")}})
        doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--carriageway", help="the division's file (data/city.carriageway.json)")
    ap.add_argument("--out", help="write here instead of data/city.lanes.json")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--json", help="the counts, written here")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.perf_counter()
    src = a.carriageway or os.path.join(ROOT, "data", "city.carriageway.json")
    if not os.path.exists(src):
        raise SystemExit(f"city_lanes: no {os.path.relpath(src, ROOT)}: python -P -E tools/carriageway.py first")
    with open(src, encoding="utf-8") as f:
        C = json.load(f)
    R, H, J, G = (load(f"city.{n}.json") for n in ("roads", "heads", "junctions", "graph"))
    if C.get("roads") != R["build"]:
        raise SystemExit("city_lanes: the division is of another road graph: tools/carriageway.py first")
    if a.carriageway and not (a.out or a.no_write):
        raise SystemExit("city_lanes: another division's lanes are not the city's file: give --out or --no-write")
    import carriageway
    doc, numbers = build(C, R, H, J, G, turn_tags(R["edges"]), carriageway.Surface(), load("city.platforms.json"))
    if not a.no_write:
        numbers["bytes"] = write(doc, numbers, C, a.out or OUT)
        try:
            import brotli
            numbers["brotli"] = len(brotli.compress(open(a.out or OUT, "rb").read(), quality=9))
        except ImportError:
            pass
    numbers["seconds"]["all"] = round(time.perf_counter() - t0, 1)
    try:
        import psutil
        mi = psutil.Process().memory_info()
        numbers["peak MB"] = round(getattr(mi, "peak_wset", mi.rss) / 2**20)
    except ImportError:
        pass
    text = json.dumps(numbers, indent=1, ensure_ascii=False)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
