# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's lanes (#1188; step 2 of docs/decisions/2026-12-10-city-traffic.md §8): data/city.lanes.json, what cars
and buses drive on, from the carriageway's division (tools/carriageway.py, data/city.carriageway.json), the road
graph's junctions and approaches, the heads and their groups, and the track graph.

    python -P -E tools/city_lanes.py                          # data/city.lanes.json and its counts
    python -P -E tools/city_lanes.py --no-write --json OUT    # the counts alone
    python -P -E tools/city_lanes.py --carriageway F --out G  # from another division's file (a --box build: a day's try)
    python -P -E tools/city_lanes.py --areas ...              # a junction as an area with arms (tools/junction_areas.py)

**A lane** is a strip of the division nobody else drives on: of kind `drive`, `bus` (a bus lane; `taxi` where taxis
may use it), `cycle`, or `parking` (nobody drives there, also where no car stands: the maintainer, PR #1187). Its
identity is (road edge, direction, kind, number): direction 1 the edge's a to b, -1 back, 0 a lane used both ways
(and a parking strip's); the number counts a direction's driving lanes from the driver's left, a parking strip's its
side (-1 left of a to b, 1 right, 0 a row inside). Its place is its edge's line moved across: the street's line laid on
its carriageway where the division laid it (`laid`: per edge of a lane, its points [m, x, y, ...] cm, the first
absolute, then differences, m the metres along OSM's line each is at; tools/street_lay.py), else OSM's in
data/city.roads.json. `off` the middle's offset and `w` the width, cm, positive to the right of a to b, one figure
where every station has the same and else one a station (null where the lane is not there: a parking strip begins
and ends, the paint shows a lane more for a stretch); on a laid edge a lane goes on past its first and last station
as through its two nearest. The stations are the division's: n = max(1, round(length / `station`)) of them along the
edge, at (k + 0.5) / n of OSM's length, a laid line's place at OSM's metres there. A lane's `on` says per station
whether it lies on the rails (1) where the division read the survey.

**A lane's span** (`from`, `to`, cm along its edge): a lane ends where its junction begins. A direction's driving
lanes end at its stop line or the crossing before the junction where the roads file has one of OSM's (`stop_lines`:
a driver turns from there on; the edges past it are the junction's, `before_stop`), else at the mouth: where the
edge's kerbs clear those of every street crossing it there (`mouths`). They start at the mouth, further on where a
path needs the room (`give_room`: a turn a circle of R_TURN m, a shift across TAPER times its width along; before a
junction no more than IN_ROOM m; at a node of two edges, where no junction is, a street's own bend a circle of
R_BEND, and a shift one lane has no room for asked of the other). An
edge its two mouths leave under SPAN m of holds no lane: it is its junction's inside, and the nodes it joins are one
junction (`groups`; a roundabout's ring keeps its lanes). `lane_span` is the lane's line between its two ends; **a
car drives it smoothed** (`drive_line`; the lanes' `smooth`: src/route.js smoothPolyline(points, 3, 6), as the line
network's car paths), so that it takes an edge's corner, OSM's, as a curve.
**Connectors** (`connectors`, lane to lane): the paths through a junction, from each entering edge's driving lanes
at their end to the lanes at the start of each leaving edge that a way over the junction's inside reaches
(`junction_paths`): straight on lane to lane (the lanes over share the last), a turn from the lane on its side; by
OSM's `turn:lanes` where the way has it and it counts the approach's lanes (`connectors`); at a signalled approach
only to the exits its car head leads to (data/city.heads.json); never back into its own street, and not the way back
(over 150 degrees) where the approach has another. At a node where two edges meet and no junction is, the lanes run on
(`joins`, the same shape). **A path's curve** is the build's (the maintainer, 2026-12-11: smooth curves from the entry
lane to the exit lane over the whole junction, no needless ways back or switchbacks): `c`, five figures a path: the
two handles of a cubic Bezier, dm from the first lane's end and from the next lane's (x, y, x, y), and which end of
each lane it runs between (1: the first lane's is at its edge's b; 2: the next lane's is). The handles lie along the
edge's direction at each end; a turn's are those of the arc inside the two headings (`curve`). **Fitted in its
junction** (`fit`, step 4 of #1188's plan): a curve with a point over a kerb or an island (no road cell of the street
surface, a track's body apart) or in another lane's strip (oncoming, beside, parking, cycle: `faults`) is tried with
each handle shorter or longer (FIT), the fewest faulty points kept, never sharper than R_MIN m nor turning both ways;
a path with an end off the survey's road is left (its lane is off). **A way back round an island** (`u_turns`; the
user, 2026-12-13: the U-turn at a bus terminus should turn at the median kerb's end): a way back over a kerb or an
island runs straight on to where it clears them, half circles and runs back, through knots: `k` of `connectors`, one
list a path that has them, [path, x, y, ix, iy, ox, oy, ...] a knot, its place in cm and the handles into it and out
of it along the way in dm; the path is the cubic pieces from the first lane's end through its knots to the next
lane's (`c` the first piece's handle and the last's). Counted as suspicious, not judged: the paths with
no room (`cramped`: the next lane starts beside or behind), the sharp turns (under R_TURN, but for a turn right from
the right lane), the ways straight on moving over NEAR_LINE and WIDE m across their lanes' mean heading, the paths
over LONG m, the opposite left turns in each other's way (`apart` parts them where the junction has room), those
still on a fault (by the fault). Every path as written is held to the survey once more, finely and by the tram line
(`junction paths held to the survey`, tools/junction_paths.py: #1505).
**With `--areas`** (the pilots' rules, to be the default once they pass: #1188) the junctions, their inside and the
lanes' ends are `junction_areas.areas`': every lane of an arm ends at its throat; OSM's turn restrictions close ways
(`turn_bans`); where lanes part or merge at a fork they are allotted by their side (`fork_lanes`); a link road's own
turn is left to it (`closed`); a left turn's curve starts later and passes wide of the corner (LEFT_LATE).
**Lights and stop lines**: `group` [lane, index into `groups`] the group of the lane's approach's car head
(data/city.junctions.json); `stops` [lane, mm along its edge] the approach's stop place for each of its lanes (outside its
edge, under 0 or over its length, on a lane past its head's one line: that line, as far before the lane's edge, #1035);
`unlit` [lane, reason] a lane of an approach OSM signals with no head: `inner` (an edge inside its junction) or
`side` (street_heads.py gives its approach none: it gives way).
**Local lanes**: `local` [lane, why] the driving lanes a car takes only to reach a place on them, never through
(`local_edges`: a car park's aisle, a driveway, a drive-through, a fuel station's, a yard, a service road in a car
park's area); the paths into and out of them are there as on any lane.
**The track**: `rails` [lane, cm from, cm to along the lane's edge, track edge, mm from, mm to] where a lane runs on
a track (within ON_RAILS m of its axis and ON_TURN of its direction, on the road's own level: data/city.structures.json;
a driving lane is drawn onto a track only where its trams run the lane's way, data/city.routes.json: `onto_rails`);
`crossings` [index into the roads file's
crossings, lane, cm along its edge] for each lane a crossing's road edge has there (a level crossing: the lanes of
the edges at its road node, at their end there); `over` [path, track edge, mm]
where a path's curve crosses a track (the connectors first, then the joins).
**Its identity**: `build`, the CRC-32 of its lanes and paths (`build_id`): what a reader that names a lane by its
number (a tile's network layer) says it read.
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
LEVEL_END = 2.0             # m past a track's bridge or tunnel that still count as on it (its ends are OSM's)


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def points(flat):
    """An edge's points in m from the file's mm differences."""
    a = np.asarray(flat, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(a, axis=0) / 1000.0


class Laid(np.ndarray):
    """An edge's laid line (tools/street_lay.py): its points, `m` the metres along OSM's line each is at. A place
    along the edge (a station, a lane's end, a stop line) keeps its address in OSM's metres and lies on the laid line
    there (`along`)."""


def laid(flat):
    import street_lay
    m, q = street_lay.laid_points(flat)
    a = q.view(Laid)
    a.m = m
    return a


def along(p):
    """The metres along the edge of each of its points: OSM's metres on a laid line, else the points' own."""
    m = getattr(p, "m", None)
    if m is not None:
        return m
    d = np.diff(p, axis=0)
    return np.concatenate([[0], np.cumsum(np.hypot(d[:, 0], d[:, 1]))])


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


def fork_lanes(n, branches):
    """n lanes parting into branches (each its number of lanes, the branches from the left): per branch its pairs
    [(lane, the branch's lane)]. The left branch takes the lanes from the left on, the right one those up to the
    right, one between them its share across; a lane that none takes leads into the nearest that one does (the wider
    branch's first), so a lane shared by two branches is the one between them. The same, turned round, where lanes
    merge."""
    total, out, start = sum(branches), [], 0
    for b, m in enumerate(branches):
        got = []
        for k in range(m):
            if b == 0 and len(branches) > 1:
                i = k
            elif b == len(branches) - 1:
                i = n - m + k
            else:
                i = round((start + k) * (n - 1) / max(total - 1, 1))
            got.append((min(max(i, 0), n - 1), k))
        out.append(sorted(set(got)))
        start += m
    used = {i for got in out for i, _ in got}
    for i in sorted(set(range(n)) - used):
        _, _, b, k = min((abs(i - x), -branches[b], b, k) for b, got in enumerate(out) for x, k in got if x in used)
        out[b] = sorted(set(out[b]) | {(i, k)})
    return out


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


def turn_tags(E, facts=None):
    """{(edge, direction): per lane its marks} of the road edges whose OSM way has `turn:lanes` (the edge's a to b is
    its way's direction; the tag with no direction is a one-way street's own). facts: {way: tags} the maintainer's
    word over the way's tags (tools/carriageway.py `lane_facts`, data/truth.json `roadLanes`), read where None."""
    import osm_local
    if facts is None:
        import carriageway
        facts = carriageway.lane_facts()
    of = defaultdict(list)
    for e, w in enumerate(E["way"]):
        of[w].append(e)
    out = {}

    def read(way, t):
        for e in of.get(way, ()):
            for key, d in (("turn:lanes:forward", 1), ("turn:lanes:backward", -1), ("turn:lanes", E["oneway"][e] or 1)):
                if t.get(key) and (e, d) not in out:
                    out[(e, d)] = turn_marks(t[key])
    seen = set()
    for w in osm_local.ways(lambda t: "highway" in t and any(k.startswith("turn:lanes") for k in t)):
        seen.add(w["id"])
        read(w["id"], {**w["tags"], **facts.get(w["id"], {})})
    for way, t in facts.items():
        if way not in seen:
            read(way, t)
    return out


LOCAL = {"parking_aisle": "aisle", "driveway": "driveway", "drive-through": "drive-through", "fuel": "fuel", "yard": "yard"}
PARK_MIN = 50.0   # m2: a car park area smaller than this is a mapped space, not a car park


def local_edges(R):
    """{edge: why} of the road edges a car drives on only to reach a place on them, never through (#1188, step 5 of
    the plan: no through lanes on car parks and service aisles): OSM's service=parking_aisle ("aisle"), driveway,
    drive-through, fuel and yard, and a service road with no such tag whose middle lies in an amenity=parking area
    ("car park")."""
    import geo
    import osm_local
    E = R["edges"]
    of = defaultdict(list)
    for e, w in enumerate(E["way"]):
        of[w].append(e)
    out = {}
    for w in osm_local.ways(lambda t: t.get("highway") == "service" and t.get("service") in LOCAL):
        for e in of.get(w["id"], ()):
            out[e] = LOCAL[w["tags"]["service"]]
    F, polys = geo.Frame(), []
    for w in osm_local.ways(lambda t: t.get("amenity") == "parking"):
        g = w["geometry"]
        if len(g) < 4 or w["nodes"][0] != w["nodes"][-1]:
            continue
        x, y = F.xy([q["lat"] for q in g], [q["lon"] for q in g])
        pg = shapely.Polygon(np.stack([x, y], axis=1))
        if pg.is_valid and pg.area > PARK_MIN:
            polys.append(pg)
    service = R["classes"].index("service") if "service" in R["classes"] else -1
    plain = [e for e in range(len(E["a"])) if E["cls"][e] == service and e not in out]
    if polys and plain:
        mid = shapely.line_interpolate_point(np.asarray([shapely.LineString(points(E["xy"][e])) for e in plain], dtype=object), 0.5, normalized=True)
        ia, _ = shapely.STRtree(np.asarray(polys, dtype=object)).query(mid, predicate="within")
        for i in set(ia.tolist()):
            out[plain[i]] = "car park"
    return out


def turn_bans():
    """OSM's turn restrictions (relations of type `restriction`, from a way by a node or ways to a way):
    (ban_at {(from way, via node): {to way}} of the `no_` ones, only_at {(from way, via node): {to way}} of the
    `only_` ones, ban_far {(from way, to way)} of the `no_` ones by a way, which hold across the whole junction,
    the counts). Conditional ones (by hours) and those for other vehicles than cars are left out."""
    import osm_local
    ban_at, only_at, ban_far, n = defaultdict(set), defaultdict(set), set(), Counter()
    for r in osm_local.relations(lambda t: t.get("type") == "restriction"):
        kind = r["tags"].get("restriction")
        if not kind or kind.split("_")[0] not in ("no", "only") or r["tags"].get("except", "") == "motorcar":
            n["left out (conditional, another vehicle's, no kind)"] += 1
            continue
        m = defaultdict(list)
        for x in r["members"]:
            m[(x["role"], x["type"])].append(x["ref"])
        if len(m[("from", "way")]) != 1 or len(m[("to", "way")]) != 1:
            n["left out (not one way from and one to)"] += 1
            continue
        a, b = m[("from", "way")][0], m[("to", "way")][0]
        if m[("via", "node")]:
            (ban_at if kind.startswith("no") else only_at)[(a, m[("via", "node")][0])].add(b)
            n["by a node, " + kind.split("_")[0]] += 1
        elif m[("via", "way")] and kind.startswith("no"):
            ban_far.add((a, b))
            n["by a way, no"] += 1
        else:
            n["left out (only_ by a way)"] += 1
    return dict(ban_at), dict(only_at), ban_far, dict(n)


def station_frame(p, n):
    """The division's stations along an edge's points: (x, y, nx, ny) arrays of n, the normal to the right of a to b
    (tools/carriageway.py `stations`: the same places)."""
    d = np.diff(p, axis=0)
    ln = np.hypot(d[:, 0], d[:, 1])
    cum = along(p)
    s = (np.arange(n) + 0.5) * cum[-1] / n
    k = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(ln) - 1)
    safe = np.where(ln[k] > 0, ln[k], 1)
    dm = cum[k + 1] - cum[k]
    t = (s - cum[k]) / np.where(dm > 0, dm, 1)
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


def tangent(p, cum, s, reach=2.0):
    """An edge's direction a to b at s m along it, over reach m either way."""
    lo, hi = max(0.0, s - reach), min(float(cum[-1]), s + reach)
    if hi - lo < 1e-6:
        lo, hi = 0.0, float(cum[-1])
    v = np.array([np.interp(hi, cum, p[:, 0]) - np.interp(lo, cum, p[:, 0]), np.interp(hi, cum, p[:, 1]) - np.interp(lo, cum, p[:, 1])])
    return v / (np.hypot(*v) or 1)


def lane_span(L, ln, P, frames, lo, hi):
    """A lane's middle from lo to hi m along its edge, a to b: its end points and, between them, the stations where it
    has an offset (a lane of one figure: its edge's points), each moved across. What a page draws and a car drives."""
    e, off = L["edge"][ln], L["off"][ln]
    p = P[e]
    d = np.diff(p, axis=0)
    seg = np.hypot(d[:, 0], d[:, 1])
    cum = along(p)
    if isinstance(off, list):
        _, _, _, _, s = frames(e, len(off))
        ok = np.asarray([v is not None for v in off])
        if not ok.any():
            return np.zeros((0, 2))
        ss, oo = s[ok], np.asarray([v for v in off if v is not None]) / 100
        lo, hi = max(lo, 0.0), min(hi, float(cum[-1]))
        if not ok[0]:    # (a lane that begins along its edge begins half a station before its first)
            lo = max(lo, ss[0] - cum[-1] / len(off) / 2)
        if not ok[-1]:
            hi = min(hi, ss[-1] + cum[-1] / len(off) / 2)
        if hi - lo < 0.5:
            return np.zeros((0, 2))
        at = np.concatenate([[lo], ss[(ss > lo + 0.01) & (ss < hi - 0.01)], [hi]])
        if getattr(p, "m", None) is not None:   # (a laid line's own points between the stations: its curve)
            at = np.unique(np.concatenate([at, cum[(cum > lo + 0.01) & (cum < hi - 0.01)]]))
        o = np.interp(at, ss, oo)
        if getattr(p, "m", None) is not None and len(ss) > 1:
            # (a lane of a laid street, smoothed along it, goes on past its first and last station as through its two
            # nearest: the next edge's lane meets it at the node, where held it would step by the taper of half a
            # station each side, 16 cm at the median of 3,616 joins)
            a0, a1 = at < ss[0], at > ss[-1]
            o[a0] = oo[0] + (at[a0] - ss[0]) * (oo[1] - oo[0]) / (ss[1] - ss[0])
            o[a1] = oo[-1] + (at[a1] - ss[-1]) * (oo[-1] - oo[-2]) / (ss[-1] - ss[-2])
    else:
        lo, hi = max(lo, 0.0), min(hi, float(cum[-1]))
        if hi - lo < 0.5:
            return np.zeros((0, 2))
        at = np.concatenate([[lo], cum[(cum > lo + 0.01) & (cum < hi - 0.01)], [hi]])
        o = np.full(len(at), off / 100)
    k = np.clip(np.searchsorted(cum, at, side="right") - 1, 0, len(seg) - 1)
    safe = np.where(seg[k] > 0, seg[k], 1)
    dm = cum[k + 1] - cum[k]
    t = (at - cum[k]) / np.where(dm > 0, dm, 1)
    return np.stack([p[k, 0] + d[k, 0] * t + d[k, 1] / safe * o, p[k, 1] + d[k, 1] * t - d[k, 0] / safe * o], axis=1)


SMOOTH = (3, 6)   # m: a lane's line as a car drives it, every 3 m, smoothed over 6 m (the lanes' `smooth`)


def drive_line(L, ln, P, frames, lo, hi):
    """A lane's middle as a car drives it: `lane_span`'s points smoothed as src/route.js smoothPolyline(points, 3, 6)
    (tools/network.py `smooth_polyline`; the line network's car paths were so), its two ends where they are. An edge's
    corner (OSM's line turning at a point) is then a curve: of the driving lanes' lines, those turning over 30 degrees
    within 2 m were 7,067 of 46,954, smoothed 2,359 (#1259's question 4)."""
    from network import smooth_polyline
    q = lane_span(L, ln, P, frames, lo, hi)
    return smooth_polyline(q, *SMOOTH) if len(q) > 2 else q


SPAN = 6.0       # m (a car's length and a little): an edge its two mouths leave less of holds no lane, it is its
                  # junction's inside; and a path's room leaves an edge that much
R_TURN = 6.0      # m: the radius a turn is given room for (a car's turning circle between kerbs is 5 to 6 m)
R_BEND = 12.0     # m: and a street's own bend, where two edges meet and no junction is (a lane's middle round a kerb
                  # of 6 to 10 m)
ROOM = 12.0       # m: the most a lane's end is moved back for a turn's room or a shift's length
TAPER = 6.0       # a lane moving 1 m across does so over this many m along
SHIFT = 0.3       # m across: under this two lanes meet as they are
WIDE = 1.5        # m across over which a way straight on is counted (it leaves its line)
LEFT_OVER, LEFT_LATE = math.radians(45), (1.4, 1.15)   # a left turn over this much: its handles this much longer, so
                                  # that it starts later and passes wide of the corner (the maintainer, 2026-12-11)
LONG = 40.0       # m from a path's start to its end over which it is counted (a junction that wide is rare)
SMALL = math.sin(math.radians(12))   # the headings' sine under which a path is a shift across, not an arc


def curve(p0, t0, p1, t1):
    """The path from a lane's end p0 heading t0 to the next lane's start p1 heading t1, as a cubic Bezier's two handle
    lengths (its control points p0 + t0 k0 and p1 - t1 k1) and its kind:
      arc     the two headings' lines meet ahead of p0 and behind p1: a curve inside their triangle, a circle's arc
              where the two legs are equal (it turns one way only, with no loop)
      shift   the headings are one (under 12 degrees apart): an S across over the way along
      back    the way back (over BACK): a half circle
      cramped a turn whose lines do not meet so (the next lane starts beside or behind this one's end): no room for an
              arc; counted
      none    the two points are one, or the lanes are in line (under 12 degrees) and their ends under SHIFT apart:
              they meet as they are (`room` moves them by nothing; a laid street's lanes at its nodes, a few cm
              apart across the laid line's slight corner there)"""
    d = p1 - p0
    dist = float(np.hypot(*d))
    if dist < 0.05:
        return 0.0, 0.0, "none"
    c, s = float(t0 @ t1), float(t0[0] * t1[1] - t0[1] * t1[0])
    ang = math.atan2(abs(s), c)
    if abs(s) <= SMALL and c > 0 and dist < SHIFT:
        return 0.0, 0.0, "none"
    if ang > BACK:
        return dist * 2 / 3, dist * 2 / 3, "back"
    if abs(s) > SMALL:
        la, lb = float(d[0] * t1[1] - d[1] * t1[0]) / s, float(t0[0] * d[1] - t0[1] * d[0]) / s
        if la > 0 and lb > 0:
            q = 4 / 3 * math.tan(ang / 4) / math.tan(ang / 2)
            if s > 0 and ang > LEFT_OVER:      # (a left turn: straight on into the junction first, then round)
                return la * min(q * LEFT_LATE[0], 0.9), lb * min(q * LEFT_LATE[1], 0.9), "arc"
            return la * q, lb * q, "arc"
    f0, f1 = float(d @ t0), float(d @ t1)
    if f0 <= 0 or f1 <= 0:
        return dist / 3, dist / 3, "cramped"
    return f0 / 3 / max(c, 0.5), f1 / 3 / max(c, 0.5), "shift" if abs(s) <= SMALL else "cramped"


def room(p0, t0, p1, t1, radius=R_TURN):
    """How far (m) the lane's end and the next lane's start are to move back for the path between them: a turn's two
    legs radius tan(angle / 2) each (a circle of the radius fits), a shift across TAPER times as long as it is wide."""
    d = p1 - p0
    c, s = float(t0 @ t1), float(t0[0] * t1[1] - t0[1] * t1[0])
    ang = math.atan2(abs(s), c)
    if ang > BACK:
        return 0.0, 0.0
    if abs(s) > SMALL:
        la, lb = float(d[0] * t1[1] - d[1] * t1[0]) / s, float(t0[0] * d[1] - t0[1] * d[0]) / s
        leg = min(ROOM, radius * math.tan(ang / 2))
        return max(0.0, leg - la), max(0.0, leg - lb)
    across = abs(float(d[0] * t0[1] - d[1] * t0[0]))
    if across < SHIFT:
        return 0.0, 0.0
    short = max(0.0, TAPER * across - float(d @ t0)) / 2
    return short, short


def bezier(p0, t0, p1, t1, k0, k1, n=16):
    u = np.linspace(0, 1, n)[:, None]
    c1, c2 = p0 + t0 * k0, p1 - t1 * k1
    return (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * c1 + 3 * (1 - u) * u ** 2 * c2 + u ** 3 * p1


def groups(R, M, lanes_on, ring=(), inside=()):
    """The junctions as the lanes see them: (short, node_g). short: the edges with under SPAN m left between their two
    mouths, which hold no lane (a path through the junction passes over them); node_g: {node: group} of the nodes
    where three or more edge ends meet or a short edge ends, the nodes a short edge joins in one group. A roundabout's
    ring (`ring`) is never short: its lanes are the ring. inside: edges short whatever their mouths (`before_stop`)."""
    E = R["edges"]
    short = {e for e in lanes_on if e not in ring and E["a"][e] != E["b"][e]
             and E["length"][e] / 1000 - M.get((e, 0), 0) - M.get((e, 1), 0) < SPAN and ((e, 0) in M or (e, 1) in M)}
    short |= {e for e in inside if e in lanes_on and e not in ring and E["a"][e] != E["b"][e]}
    ends = Counter()
    for e in range(len(E["a"])):
        ends[E["a"][e]] += 1
        ends[E["b"][e]] += 1
    up = {n: n for n, k in ends.items() if k >= 3}
    for e in short:
        up.setdefault(E["a"][e], E["a"][e]), up.setdefault(E["b"][e], E["b"][e])

    def find(n):
        while up[n] != n:
            up[n] = up[up[n]]
            n = up[n]
        return n
    for e in short:
        x, y = find(E["a"][e]), find(E["b"][e])
        if x != y:
            up[max(x, y)] = min(x, y)
    return short, {n: find(n) for n in up}


CYCLE_ON = math.radians(30)   # a cycle lane goes on through a junction where a driving lane goes on within this


def cycle_paths(pairs, ends, L, P):
    """The cycle lanes' ways straight on through their junctions (the user, 2026-12-13, line 9 at -8668, -1222: the
    cycle lane should go on straight through): where a driving lane's path goes on within CYCLE_ON from its edge to the
    next, the edge's cycle lanes running its way to the next edge's running its way, by their order from the left.
    Returns (pairs, ends) as `junction_paths`'."""
    cyc = defaultdict(list)
    for ln in range(len(L["edge"])):
        if KINDS[L["kind"][ln]] == "cycle" and L["dir"][ln]:
            cyc[(L["edge"][ln], L["dir"][ln])].append(ln)
    if not cyc:
        return [], []

    def way(e, end, into):
        """The travel heading at edge e's end `end`, into its junction (into) or out of it."""
        p = P[e]
        cum = along(p)
        t = tangent(p, cum, float(cum[-1]) if end else 0.0, 4.0)
        return t if (end == 1) == into else -t
    out, done = [], set()
    for (a, b), (ea, eb) in zip(pairs, ends):
        ka, kb = (L["edge"][a], L["dir"][a]), (L["edge"][b], L["dir"][b])
        if (ka, kb) in done or ka not in cyc or kb not in cyc or ka[0] == kb[0]:
            continue
        done.add((ka, kb))
        u, v = way(ka[0], ea, True), way(kb[0], eb, False)
        if math.acos(max(-1.0, min(1.0, float(u @ v)))) > CYCLE_ON:
            continue
        for x, y in zip(sorted(cyc[ka], key=lambda q: L["i"][q]), sorted(cyc[kb], key=lambda q: L["i"][q])):
            out.append(((x, y), (ea, eb)))
    return [p for p, _ in out], [q for _, q in out]


def junction_paths(R, H, into, out_of, P, turns=None, plan=None, bans=None, closed=(), forks=()):
    """The movements of every junction and the joins between them: (pairs [(lane, lane)], joins [(lane, lane)], the
    counts, the car heads by their stop's (edge, direction), ends: per pair then per join (the first lane's end, the
    next lane's: 0 at its edge's a, 1 at its b)). turns: `turn_tags`' marks. plan: (short, node_g) of `groups`, use(edge, direction):
    whether it is driven, the short edges too (`lanes_from` of the whole division), and the mouths; without it every
    node of three ends is its own junction.
    A movement leads from an edge entering a group to an edge leaving it that a way over the group's short edges
    reaches, along their directions and OSM's turn restrictions (bans: `turn_bans`); a signalled approach's only
    to its head's exits. Never back into its own street,
    and not the way back (over BACK between the headings at the two mouths) unless the approach has no other.
    closed: {(edge in, edge out)} left to a junction's slip road (`junction_areas.slip_roads`). Where an approach
    leads straight on (within TURN) into two edges or more at its node, or anywhere in a fork (forks: their
    groups), its lanes part by their side (`fork_lanes`); so do the lanes of two approaches merging into one edge."""
    E = R["edges"]
    short, node_g, use, mouth = plan or (set(), None, None, {})
    at = defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append(e), at[E["b"][e]].append(e)
    if node_g is None:
        node_g = {n: n for n, es in at.items() if len(es) >= 3}
    if use is None:
        use = lambda e, d: bool(into.get((e, d)) or out_of.get((e, d)))   # noqa: E731
    node_j = {n: j for j, ns in enumerate(R["junctions"]) for n in ns}
    head = heads_by_approach(H)
    app = {(a["edge"], a["dir"]): a for a in R["approaches"]}
    members = defaultdict(list)
    for n, g in node_g.items():
        members[g].append(n)
    held = {}

    def heading(e, d, far):
        """The travel heading of (e, d) at its far end (entering a junction) or its near one, at the lane's end."""
        if (e, d, far) not in held:
            p = P[e]
            cum = along(p)
            end = (1 if d > 0 else 0) if far else (0 if d > 0 else 1)
            s = cum[-1] - mouth.get((e, 1), 0) if end else mouth.get((e, 0), 0)
            held[(e, d, far)] = tangent(p, cum, float(s)) * d
        return held[(e, d, far)]
    banned_of = {}

    def banned(a, h):
        """The edge directions leaving the approach's junction (roads file) that its head does not lead to."""
        j = a["junction"]
        if j not in banned_of:
            ns = R["junctions"][j]
            banned_of[j] = {(e, 1 if E["a"][e] == n else -1) for n in ns for e in at[n]
                            if not (node_j.get(E["a"][e]) == j and node_j.get(E["b"][e]) == j)}
        return banned_of[j] - {tuple(x) for x in h["exits"]}

    ban_at, only_at, ban_far = bans or ({}, {}, set())
    ways, osm = E.get("way"), (R.get("nodes") or {}).get("id")

    def way(x):
        return ways[x] if ways else None

    def may(x, node, y):
        """Whether one may drive from edge x into edge y at the node (OSM's restrictions with that node as `via`)."""
        if not osm or not (ban_at or only_at):
            return True
        key = (way(x), osm[node])
        return way(y) not in ban_at.get(key, ()) and (key not in only_at or way(y) in only_at[key])
    pairs, joins, ends, jends, st = [], [], [], [], Counter()
    for g, ns in members.items():
        st["junctions"] += 1
        st["junctions of several nodes"] += len(ns) > 1
        link = defaultdict(list)     # node: [(short edge, direction, the node it leads to, m)]
        exits = defaultdict(list)    # node: [(edge, direction)] leaving the group
        entries = []
        for n in ns:
            for e in at[n]:
                if E["a"][e] == E["b"][e]:
                    continue
                d_out, d_in = (1, -1) if E["a"][e] == n else (-1, 1)
                if e in short:
                    if use(e, d_out):
                        link[n].append((e, d_out, E["b"][e] if d_out > 0 else E["a"][e], E["length"][e] / 1000))
                    continue
                if out_of.get((e, d_out)):
                    exits[n].append((e, d_out))
                if into.get((e, d_in)):
                    entries.append((n, e, d_in))
        # (two approaches or more straight on into one edge: their lanes merge by their side)
        merged = {}
        for n in ns:
            for x in exits[n]:
                near = sorted(((turn(heading(e, d, True), heading(*x, False)), e, d) for m, e, d in entries
                               if (m == n or g in forks) and e != x[0]), reverse=True)
                near = [v for v in near if abs(v[0]) <= TURN]      # (from the left: the one that turns left most)
                if len(near) >= 2:
                    st["edges two approaches merge into"] += 1
                    for (_, e, d), c in zip(near, fork_lanes(len(out_of[x]), [len(into[(e, d)]) for _, e, d in near])):
                        merged[((e, d), x)] = [(i, k) for k, i in c]
        for n, e, d in entries:
            st["approaches"] += 1
            lin = into[(e, d)]
            a = app.get((e, d))
            h = head_of(head, a) if a else None
            no = banned(a, h) if h else ()
            # (the ways on from the edge just driven, at the node it ends at: over the junction's inside edges, by
            # their directions, the head's exits and OSM's turn restrictions there)
            seen, queue, out = {(e, d)}, [(e, n)], set()
            while queue:
                x, at_n = queue.pop()
                for se, sd, y, _ in link[at_n]:
                    if (se, sd) not in no and (se, sd) not in seen and may(x, at_n, se):
                        seen.add((se, sd))
                        queue.append((se, y))
                for xe, xd in exits[at_n]:
                    if xe != e and (xe, xd) not in no:
                        free = may(x, at_n, xe) and (way(e), way(xe)) not in ban_far
                        st["ways a turn restriction closes"] += not free
                        if (e, xe) in closed:
                            st["turns left to the junction's slip road"] += 1
                            st["of them closed by a turn restriction too"] += not free
                        elif free:
                            out.add((xe, xd))
            hi, moves = heading(e, d, True), []
            for xe, xd in sorted(out):
                moves.append((abs(turn(hi, heading(xe, xd, False))) > BACK, xe, xd))
            if any(not back for back, _, _ in moves):
                st["ways back left out"] += sum(back for back, _, _ in moves)
                moves = [m for m in moves if not m[0]]
            elif moves:
                st["approaches whose only way out is back"] += 1
            marked = (turns or {}).get((e, d))
            if marked:
                st["approaches with turn:lanes"] += 1
                st["of them counting the approach's lanes"] += len(marked) == len(lin)
            n_moves = 0
            ahead = sorted(((turn(hi, heading(xe, xd, False)), xe, xd) for _, xe, xd in moves
                            if g in forks or (xe, xd) in exits[n]), reverse=True)      # (from the left)
            ahead = [v for v in ahead if abs(v[0]) <= TURN]
            part = {}
            if len(ahead) >= 2:
                st["approaches whose lanes part by their side"] += 1
                part = {(xe, xd): c for (_, xe, xd), c in zip(ahead, fork_lanes(len(lin), [len(out_of[(xe, xd)]) for _, xe, xd in ahead]))}
            for _, xe, xd in moves:
                lout = out_of[(xe, xd)]
                c = (part.get((xe, xd)) or merged.get(((e, d), (xe, xd)))
                     or connectors(len(lin), len(lout), turn(hi, heading(xe, xd, False)), False, marked))
                n_moves += bool(c)
                pairs.extend((lin[i], lout[k]) for i, k in c)
                ends.extend([(1 if d > 0 else 0, 0 if xd > 0 else 1)] * len(c))
            st["movements"] += n_moves
            st["approaches with no way out"] += not n_moves
            if not n_moves:   # (listed for a reader, #1188: [edge, direction, x, y] where its lanes end)
                x, y = P[e][-1 if d > 0 else 0]
                st.setdefault("approaches with no way out, listed", []).append([e, d, round(float(x), 1), round(float(y), 1)])
    for n, es in at.items():
        es = [e for e in es if e in P]    # (the edges with lanes: one closed to cars is no third street)
        if n in node_g or len(es) != 2:
            st["dead ends"] += len(es) == 1 and n not in node_g
            continue
        for x, y in ((es[0], es[1]), (es[1], es[0])):
            dx = 1 if E["b"][x] == n else -1
            dy = 1 if E["a"][y] == n else -1
            lin, lout = into.get((x, dx)), out_of.get((y, dy))
            if lin and lout and x != y:
                st["joins"] += 1
                st["joins where the lanes' number changes"] += len(lin) != len(lout)
                k = max(len(lin), len(lout))
                joins.extend((lin[min(i, len(lin) - 1)], lout[min(i, len(lout) - 1)]) for i in range(k))
                jends.extend([(1 if dx > 0 else 0, 0 if dy > 0 else 1)] * k)
    st["connectors"] = len(pairs)
    st["join pairs"] = len(joins)
    return pairs, joins, dict(st), head, ends + jends


def shape(pairs, ends, L, P, frames, span):
    """Each pair's path: (p0, t0, p1, t1) or None where a lane has no line. span: {lane: (from, to) m}."""
    held, lines = {}, {}

    def end(ln, at_b):
        if (ln, at_b) not in held:
            if ln not in lines:
                lines[ln] = lane_span(L, ln, P, frames, *span[ln])
            q, e = lines[ln], L["edge"][ln]
            if len(q) < 2:
                held[(ln, at_b)] = None
            else:
                p = P[e]
                cum = along(p)
                held[(ln, at_b)] = (q[-1] if at_b else q[0], tangent(p, cum, span[ln][1] if at_b else span[ln][0]))
        return held[(ln, at_b)]
    out = []
    for (a, b), (ea, eb) in zip(pairs, ends):
        x, y = end(a, ea), end(b, eb)
        # (a lane ended at its edge's b was driven a to b, one ended at a against it; the next one the other way about)
        out.append(None if x is None or y is None else (x[0], x[1] * (1 if ea else -1), y[0], y[1] * (-1 if eb else 1)))
    return out


IN_ROOM = 12.0    # m: the most a lane's end is moved back before its junction where no stop line or crossing holds it
JOIN_SPAN = 1.0   # m of lane kept on an edge whose lane goes on through a join (SPAN is the whole lane's)
# (the user, 2026-12-13: the junction's area too narrow for a smooth turn, widen it where the street branches; at 3 m
# 9,261 of 14,695 turns under R_TURN asked for more, and half of them were under 3 m, a tenth under 1.3)


def give_room(pairs, ends, shapes, L, m_in, m_out, R, ring=(), fixed=(), free=(), joins_from=None):
    """The lanes' ends moved back so that each path has its room (`room`): (the ends of the lanes entering, of those
    leaving: {(edge, end): m}, the counts). A lane entering is moved no more than IN_ROOM m, and not at all where its
    stop line or crossing is known (`fixed`): the turn starts there; one leaving no more than ROOM m, and so one
    entering a fork or a driveway's node (`free`: no one stops there, the lanes shift across or turn before it) or a join
    (the paths from `joins_from` on: two edges meet, no junction is there), whose bend is a street's, a circle of
    R_BEND. Never leaving an edge under SPAN m of lane, JOIN_SPAN where its lane goes on through a join; a roundabout's
    ring is left whole. A shift across whose one lane cannot give
    its share (its edge is short, or its stop line holds it) asks the rest of the other (#1259's question 4: a lane's
    middle stepped across within a metre or two at a node, a car's heading with it)."""
    E = R["edges"]
    jf = len(pairs) if joins_from is None else joins_from
    deg = Counter(E.get("a", ())) + Counter(E.get("b", ()))
    asked = []     # per path: (the first lane's end, the next one's, room asked of each, the first one's most, a shift)
    for c, ((a, b), (ea, eb), sh) in enumerate(zip(pairs, ends, shapes)):
        if sh is None:
            continue
        ra, rb = room(*sh, R_BEND if c >= jf else R_TURN)
        ka, kb = (L["edge"][a], ea), (L["edge"][b], eb)
        most = 0.0 if ka in fixed and ka not in free else ROOM if c >= jf or ka in free else IN_ROOM
        c_, s_ = float(sh[1] @ sh[3]), float(sh[1][0] * sh[3][1] - sh[1][1] * sh[3][0])
        asked.append((ka, kb, ra, rb, most, abs(s_) <= SMALL and math.atan2(abs(s_), c_) <= BACK))

    def settle(extra):
        want_in, want_out = defaultdict(float), defaultdict(float)
        for i, (ka, kb, ra, rb, most, _) in enumerate(asked):
            ra, rb = ra + extra.get((i, 0), 0.0), rb + extra.get((i, 1), 0.0)
            if ra > 0.05 and most > 0:
                want_in[ka] = max(want_in[ka], min(most, ra))
            if rb > 0.05:
                want_out[kb] = max(want_out[kb], min(ROOM, rb))
        o_in, o_out, n, got = dict(m_in), dict(m_out), Counter(), {}
        for e in {e for e, _ in want_in} | {e for e, _ in want_out}:
            if e in ring:
                continue
            at = [max(m_in.get((e, end), 0), m_out.get((e, end), 0)) for end in (0, 1)]
            w = [max(want_in.get((e, end), 0.0), want_out.get((e, end), 0.0)) for end in (0, 1)]
            # (a lane that goes on through a join, two edges meeting, is longer than its edge: JOIN_SPAN of it here)
            on = deg and any(at[end] == 0 and deg[E["a"][e] if end == 0 else E["b"][e]] == 2 for end in (0, 1))
            left = E["length"][e] / 1000 - at[0] - at[1] - (JOIN_SPAN if on else SPAN)
            k = min(1.0, max(0.0, left) / (w[0] + w[1]))
            n["edge ends moved back for a path's room"] += (w[0] > 0) + (w[1] > 0)
            n["of them by less than the room asked (the edge is short)"] += k < 1 and (w[0] > 0) + (w[1] > 0)
            for end in (0, 1):
                for x, (want, src, out) in enumerate(((want_in, m_in, o_in), (want_out, m_out, o_out))):
                    got[(x, e, end)] = want.get((e, end), 0.0) * k
                    if got[(x, e, end)] > 0.05:
                        out[(e, end)] = round(src.get((e, end), 0) + got[(x, e, end)], 2)
        return o_in, o_out, n, got
    o_in, o_out, n, got = settle({})
    # (a shift's room is the two lanes' together: what one did not give, the other is asked for)
    extra = {}
    for i, (ka, kb, ra, rb, most, shift) in enumerate(asked):
        if shift and ra + rb > 0.1:
            short_a, short_b = ra - got.get((0, *ka), 0.0), rb - got.get((1, *kb), 0.0)
            if short_b > 0.05:
                extra[(i, 0)] = short_b
            if short_a > 0.05:
                extra[(i, 1)] = short_a
    if extra:
        o_in, o_out, n, _ = settle(extra)
        n["shifts across one lane had no room for, asked of the other"] = len({i for i, _ in extra})
    return o_in, o_out, dict(n)


CLEAR = 2.3        # m from a track's axis: a car there is clear of a tram's body (1.25 m and its own 0.9 m)
MERGE = math.cos(math.radians(5))   # a lane this much or more off a track's direction comes onto it, it is not on it


def clear_of_track(L, P, frames, span, m_in, track, levels=None, ring=()):
    """The ends of the driven lanes that come onto a track at an angle (5 to 30 degrees off its direction: beyond
    that a lane crosses it, `over`; under it the lane is on the rails) moved back to where a car is clear of a tram's
    body, CLEAR from the track's axis: (the ends {(edge, end): m}, the lanes whose end moved). No more than ROOM m,
    leaving its edge JOIN_SPAN of lane; where the lane is not clear within that, it stays. (Lane 61798 came to the
    rails at 15 degrees and ended 1.5 m from the axis, the path on 3.8 m long: a car on that path, in the body of
    the tram it had not yet met, touched it, line 17. The cars wait before the place their way comes within the
    tram's band: with the lane's end clear that place is on the lane, not on the path past it.)
    span: {lane: (from, to) m along its edge}; m_in: the ends as they are; track: `track_lines`; levels: (the road
    edges' levels, the structures file)."""
    tl, tree = track
    out, moved = dict(m_in), []
    for ln, e in enumerate(L["edge"]):
        if not L["dir"][ln] or KINDS[L["kind"][ln]] not in DRIVEN or e in ring:
            continue
        lo, hi = span[ln]
        p = drive_line(L, ln, P, frames, lo, hi)
        if len(p) < 2:
            continue
        if L["dir"][ln] < 0:
            p = p[::-1]
        end = shapely.Point(p[-1])
        near = [int(t) for t in tree.query(end, predicate="dwithin", distance=CLEAR)]
        if levels:
            near = [t for t in near if levels[0][e] == track_level(levels[1], t, shapely.line_locate_point(tl[t], end))]
        if not near:
            continue
        te = min(near, key=lambda t: shapely.distance(end, tl[t]))
        m = shapely.line_locate_point(tl[te], end)
        a, b = (shapely.get_coordinates(shapely.line_interpolate_point(tl[te], v))[0] for v in (max(m - 1.0, 0.0), m + 1.0))
        way = p[-1] - p[-2]
        cos = abs(float((b - a) @ way)) / ((np.hypot(*(b - a)) * np.hypot(*way)) or 1.0)
        if not ON_TURN <= cos < MERGE:
            continue
        # (back along the lane, by half metres, to the first point clear of the track)
        cum = along(p)
        most = min(ROOM, hi - lo - JOIN_SPAN)
        back = None
        for v in np.arange(0.5, most + 1e-6, 0.5):
            at = cum[-1] - v
            q = (float(np.interp(at, cum, p[:, 0])), float(np.interp(at, cum, p[:, 1])))
            if shapely.distance(shapely.Point(q), tl[te]) >= CLEAR:
                back = float(v)
                break
        if back is None:
            continue
        key = (e, 1 if L["dir"][ln] > 0 else 0)
        was = m_in.get(key, 0.0)
        # (the direction's lanes end together: the furthest back of them)
        out[key] = round(max(out.get(key, 0.0), was + back), 2)
        moved.append(ln)
    return out, moved


def before_stop(R):
    """The edges between a junction and the stop line or crossing before it: from each approach of the roads file whose
    stop lies on an edge before its own (`stopEdge`), the edges back to that one, by nodes where two edges meet, up
    to MOUTH_MAX m in all. A driver past the stop line is in the junction: these edges are its inside."""
    E, at = R["edges"], defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append(e), at[E["b"][e]].append(e)
    out = set()
    for a in R["approaches"]:
        if "stopEdge" not in a or a["stopEdge"][0] == a["edge"] or a.get("src") not in ("osm", "zebra"):
            continue
        e, d, chain, m = a["edge"], a["dir"], [], 0.0
        while e != a["stopEdge"][0] and len(chain) < 6:
            chain.append(e)
            m += E["length"][e] / 1000
            n = E["a"][e] if d > 0 else E["b"][e]      # the node the direction comes from
            nxt = [x for x in at[n] if x != e]
            if len(nxt) != 1 and a["stopEdge"][0] not in nxt:
                chain = None
                break
            e = a["stopEdge"][0] if a["stopEdge"][0] in nxt else nxt[0]
            d = 1 if E["b"][e] == n else -1
        if chain and e == a["stopEdge"][0] and m <= MOUTH_MAX:
            out.update(chain)
    return out


def stop_lines(R, M, P, short=()):
    """{(edge, end): m before the node} where a direction's lanes end by the roads file's approach: its stop line or
    the crossing before the junction (`src` osm or zebra; `edge` is a rule's 13 m, no evidence), on the approach's
    own edge or the one before it (`stopEdge`: then that edge's). No further than MOUTH_MAX m, and leaving SPAN m of the edge."""
    E, out = R["edges"], {}
    for a in R["approaches"]:
        e, d = a.get("stopEdge", (a["edge"], a["dir"]))
        if a.get("src") not in ("osm", "zebra") or e not in P or e in short:
            continue
        length, end = E["length"][e] / 1000, 1 if d > 0 else 0
        back = length - a["stop"] / 1000 if d > 0 else a["stop"] / 1000
        if 0 <= back <= min(MOUTH_MAX, length - M.get((e, 1 - end), 0) - SPAN):
            out[(e, end)] = round(back, 2)
    return out


FIT = (0.35, 0.5, 0.7, 1.0, 1.4, 2.0, 2.8)   # each handle of a path on a fault is tried this much shorter or longer
R_MIN = 4.5       # m: a fitted curve is never sharper than this (a car's middle at full lock), unless the build's was
END = 1.0         # m at either end of a path where its faults are not looked for (its lanes' own ends)
BODY = 2.5        # m from a track's axis: its body, no road cell of the survey and no fault (a path crosses the rails)
INSIDE = 0.3      # m inside another lane's strip before a point is on it
FAULTS = ("a sidewalk", "an island or green", "an oncoming lane", "a lane beside", "a lane across", "a lane both ways",
          "parking", "cycle")
N_FIT = 24        # points a curve is judged on
CAR_HALF = 0.9    # m: half a car's width, the room a path keeps from a kerb or an island either side
FIT_BATCH = 400   # paths whose candidates are judged at once
NEAR_LINE = 0.5   # m across: a way straight on further off its line than this is counted (the plan's check, #1188)


def track_lines(G):
    """The track's edges as lines and their tree."""
    tl = np.array([shapely.LineString(points(x)) for x in G["edges"]["xy"]], dtype=object)
    return tl, shapely.STRtree(tl)


SNAP_BLEND = 0.6   # m outside a lane's strip over which a track's axis still draws it, less the further (`onto_rails`)
PAIR = 4.5         # m between the axes of a street's two tracks at the most (3.0 to 3.5 m on a straight)
CROSSED = 1.0      # m either side of a track's axis: a lane that far off it before and after crosses it
CROSS_REACH = 15.0 # m along the lane before and after its stations on a track where its sides of the track are read
CROSS_LEN = 50.0   # m of stations on a track at the most that a crossing takes (4.2 m across at 5 degrees)
CROSS_FAR = 40.0   # m along the lane before and after where a lane that crossed is still on its side of the track


def track_ways(routes):
    """Which way the trams run each track edge, {edge: {1 (its a to b), -1}}, by the timetable's routes over the track
    graph (data/city.routes.json `routes`). An edge no route runs is in none: its way is not known."""
    out = {}
    for r in routes["routes"]:
        for e, d, *_ in r["edges"]:
            out.setdefault(e, set()).add(1 if d > 0 else -1)
    return out


def track_level(S, te, m):
    """The track's level m along its edge: 1 on a bridge, -1 in a tunnel (data/city.structures.json), else the
    ground's 0, as the roads file gives a road edge's."""
    for runs, lev in ((S["bridges"][te], 1), (S["tunnels"][te], -1)):
        for a, b in runs:
            if a - LEVEL_END <= m <= b + LEVEL_END:
                return lev
    return 0


def tram_way(ways, te, cos, sense):
    """Whether a lane may lie on track edge te: its trams run the lane's way, or their way is not known. cos: the
    track's a to b against the lane's edge's a to b; sense: the lane's travel along its edge (0: both ways)."""
    w = ways.get(te) if ways else None
    return not w or not sense or (1 if cos * sense > 0 else -1) in w


def onto_rails(L, P, frames, track, station=10.0, ways=None, levels=None, counts=None, beds=None):
    """A driving or bus lane on the rails lies on the track's own line (the maintainer, 2026-12-13, Zborovská: the
    track graph's line is precise and smooth, the division's stations 10 m apart and read from the kerbs): each station
    of it whose strip holds the axis of a track running its way (within 30 degrees) takes the nearest such track's
    place across its edge's line; an axis up to SNAP_BLEND outside the strip draws it in part (a lane coming onto the
    rails tapers onto them). A lane beside the rails never holds the axis: the tram's space keeps it TRAM_HALF off.
    (Drawn in part from within ON_RAILS of its middle, a bus lane the division had put 1.4 m off its track bowed 1 m
    along 30 m.) ways: `track_ways`: a track whose trams run against the lane draws none (before, the nearer of two
    tracks in a street did, whichever way it ran: 52 stretches, 0.95 km of lanes lay on a track against its trams, and
    a car on one met a tram head on, line 17 in rain, #1188). levels: (the road edges' levels, the structures file):
    a road in a tunnel under the track, or on a bridge over it, is not on it (the tunnel under Letná's track was).
    Where a lane's strip holds only a track running against it, station after station, and it does not cross that
    track (its stations before and after lie on one side, or it ends there), it takes the line of the track within
    PAIR beside that one whose trams run its way: the division had put it on the wrong track of the street's two (a
    bus lane 300 m along a tram body, a street's second lane in its middle). Not a track on a bed of its own (`beds`:
    the survey's tram areas, a callable telling whether a point lies on one): the lane stays where the division put it
    (lane 24394 went 3-4 m across onto the separate bed of the track beside, line 23's lint at -2335, 508, #1188). A
    carriageway a track swings across
    keeps its line: a car gives way there (`rails`). So does a lane any track crosses, whichever way its trams run:
    a run of stations up to CROSS_LEN long with the lane CROSSED or more off the track on its two sides CROSS_REACH
    before and after, and CROSS_FAR, is not drawn onto it (a siding curving out across a carriageway drew a lane's
    last station 0.55 m across, and a car on it stood 0.19 m inside a passing tram, line 17). counts: a dict that
    takes these rules' counts.
    In place (a lane of one figure becomes one a station where it moves); returns the stations moved."""
    tl, tree = track
    moved, paired, kept, bedded = 0, [0], [0], [0]
    for ln in range(len(L["edge"])):
        if KINDS[L["kind"][ln]] not in ("drive", "bus"):
            continue
        e, off = L["edge"][ln], L["off"][ln]
        n = len(off) if isinstance(off, list) else max(1, int(round(float(along(P[e])[-1]) / station)))
        offs = off if isinstance(off, list) else [off] * n
        wv = L["w"][ln] if isinstance(L["w"][ln], list) else [L["w"][ln]] * n
        x, y, nx, ny, sm = frames(e, n)
        o = np.array([np.nan if v is None else v / 100 for v in offs])
        half = np.array([np.nan if v is None else v / 200 for v in wv])
        ok = np.flatnonzero(~np.isnan(o))
        if not len(ok):
            continue
        pts = shapely.points(x[ok] + nx[ok] * o[ok], y[ok] + ny[ok] * o[ok])
        pi, li = tree.query(pts, predicate="dwithin", distance=float(np.nanmax(half[ok])) + SNAP_BLEND)
        if not len(pi):
            continue
        d = shapely.distance(pts[pi], tl[li])
        f = np.clip(1.0 - (d - half[ok][pi]) / SNAP_BLEND, 0.0, 1.0)
        m = shapely.line_locate_point(tl[li], pts[pi])
        q = shapely.get_coordinates(shapely.line_interpolate_point(tl[li], m))
        q2 = shapely.get_coordinates(shapely.line_interpolate_point(tl[li], m + 1.0))
        q1 = shapely.get_coordinates(shapely.line_interpolate_point(tl[li], m - 1.0))
        u = q2 - q1
        u /= np.where(np.hypot(u[:, 0], u[:, 1]) > 0, np.hypot(u[:, 0], u[:, 1]), 1.0)[:, None]
        cos = u[:, 0] * -ny[ok][pi] + u[:, 1] * nx[ok][pi]   # (the edge's way: (-ny, nx))
        sense = L["dir"][ln] if "dir" in L else 0
        best, wrong = {}, {}
        for j in np.flatnonzero((f > 0) & (np.abs(cos) >= ON_TURN)):
            te = int(li[j])
            if levels and levels[0][e] != track_level(levels[1], te, m[j]):
                continue
            to = best if tram_way(ways, te, cos[j], sense) else wrong
            if pi[j] not in to or d[j] < d[to[pi[j]]]:
                to[int(pi[j])] = j
        # (a station on the track against it, the one running its way only at its strip's edge, is the pair's: drawn
        # by its share towards that one it stayed on the wrong track, 11 cm off its line)
        for i in [i for i in best if i in wrong and d[wrong[i]] < d[best[i]]]:
            del best[i]
        oq = (q[:, 0] - x[ok][pi]) * nx[ok][pi] + (q[:, 1] - y[ok][pi]) * ny[ok][pi]
        new = list(offs)
        line = (sm[ok], x[ok] + nx[ok] * o[ok], y[ok] + ny[ok] * o[ok], -ny[ok], nx[ok])
        for te, run in station_runs(best, li):
            if crosses(tl[te], run, *line):
                kept[0] += len(run)
                continue
            for i in run:
                j, k = best[i], ok[i]
                new[k] = int(round((o[k] + (oq[j] - o[k]) * f[j]) * 100))
                moved += 1
        # (along the wrong track of a pair: the stations whose strip holds only a track running against the lane, a
        # run of them that does not cross it, take the line of the track beside it that runs the lane's way)
        for te, run in station_runs({i: j for i, j in wrong.items() if i not in best}, li):
            if crosses(tl[te], run, *line):
                continue
            for r in run:
                j, k = wrong[r], ok[r]
                to = beside(tl, tree, ways, te, q[j], u[j] * (1.0 if cos[j] * sense > 0 else -1.0),
                            levels and (levels[1], levels[0][e]))
                if to is not None and beds is not None and beds(to):
                    bedded[0] += 1
                    continue
                if to is not None:
                    new[k] = int(round(((to[0] - x[k]) * nx[k] + (to[1] - y[k]) * ny[k]) * 100))
                    moved += 1
                    paired[0] += 1
        if new != list(offs):
            L["off"][ln] = new
    if counts is not None:
        counts["lane stations along a track against them, put on the track beside running their way"] = paired[0]
        counts["lane stations a track crosses, left on their line"] = kept[0]
        counts["lane stations against a track whose track beside lies on a bed of its own, left on their line"] = bedded[0]
    return moved


def tram_beds():
    """Whether a point lies on a tram bed of its own: the survey's level-0 areas of class `tram` (data/city.dtm.json;
    a track in the carriageway lies in the road's area); None without the file."""
    if not os.path.exists(os.path.join(ROOT, "data", "city.dtm.json")):
        return None
    import carriageway
    polys, _ = carriageway.survey_areas({"tram"})
    if not polys:
        return None
    tree = shapely.STRtree(polys)
    return lambda p: len(tree.query(shapely.Point(p[0], p[1]), predicate="intersects")) > 0


def station_runs(of, li):
    """The stations of `of` (station: its pair with a track) as runs of neighbours on one track edge: [(track edge,
    [station])]. li: the pairs' track edges."""
    out = []
    for i in sorted(of):
        te = int(li[of[i]])
        if out and out[-1][0] == te and out[-1][1][-1] == i - 1:
            out[-1][1].append(i)
        else:
            out.append((te, [i]))
    return out


def crosses(track, run, ss, sx, sy, wx, wy):
    """Whether a lane crosses a track's line at a run of its stations: CROSS_REACH before the run and after it the
    lane lies on the track's two sides, CROSSED off it or more, and still so CROSS_FAR before and after (a lane the
    division has weaving about a track comes back: a bus lane along a tram's body did, 1.5 m either way), and the run
    is no longer than CROSS_LEN. ss, sx, sy: the lane's stations as the division has them (m along its edge, their
    points); wx, wy: its edge's way at each, by which the lane runs straight on past its first and last station."""
    if ss[run[-1]] - ss[run[0]] > CROSS_LEN:
        return False

    def side(v):
        if ss[0] < v < ss[-1]:
            return across(track, float(np.interp(v, ss, sx)), float(np.interp(v, ss, sy)))
        k = 0 if v <= ss[0] else len(ss) - 1
        return across(track, float(sx[k] + wx[k] * (v - ss[k])), float(sy[k] + wy[k] * (v - ss[k])))
    a, b = side(ss[run[0]] - CROSS_REACH), side(ss[run[-1]] + CROSS_REACH)
    if not (a * b < 0 and min(abs(a), abs(b)) > CROSSED):
        return False
    a2, b2 = side(ss[run[0]] - CROSS_FAR), side(ss[run[-1]] + CROSS_FAR)
    return a2 * a > 0 and b2 * b > 0 and min(abs(a2), abs(b2)) > CROSSED


def across(line, px, py):
    """A point's place across a line: m left (+) or right of it, by the line's way at the nearest point."""
    m = shapely.line_locate_point(line, shapely.Point(px, py))
    a, c, b = (shapely.get_coordinates(shapely.line_interpolate_point(line, v))[0] for v in (max(m - 1.0, 0.0), m, m + 1.0))
    u = b - a
    return float(((px - c[0]) * -u[1] + (py - c[1]) * u[0]) / (np.hypot(*u) or 1.0))


def beside(tl, tree, ways, te, at, way, level=None):
    """The point on the track beside track edge te at `at` (a point on te) that runs `way` (a unit vector, the lane's
    travel): the nearest within PAIR whose trams the routes run that way; None where there is none. level: (the
    structures file, the road's level): only a track on the road's level."""
    out, least = None, PAIR
    for t in tree.query(shapely.Point(at), predicate="dwithin", distance=PAIR):
        t = int(t)
        if t == te or not ways.get(t):
            continue
        m = shapely.line_locate_point(tl[t], shapely.Point(at))
        a, c, b = (shapely.get_coordinates(shapely.line_interpolate_point(tl[t], v))[0] for v in (max(m - 1.0, 0.0), m, m + 1.0))
        u = (b - a) / (np.hypot(*(b - a)) or 1.0)
        cos = float(u @ way)
        d = float(np.hypot(*(c - at)))
        if abs(cos) < ON_TURN or (1 if cos > 0 else -1) not in ways[t] or d >= least or d < 0.5:
            continue
        if level and level[1] != track_level(level[0], t, m):
            continue
        out, least = c, d
    return out


def strips(L, lines, level=None):
    """The lanes' strips as their middles' segments: (segments, lane, half width m, direction of travel as a unit
    vector or 0 for a lane used both ways, tree, each lane's level). lines: {lane: its points between its ends};
    level: the road edges' (the roads file's: 1 a bridge, -1 a tunnel, 0 the ground)."""
    seg, lane, half, way = [], [], [], []
    for ln, p in lines.items():
        if len(p) < 2:
            continue
        w = L["w"][ln]
        wv = [v for v in w if v is not None] if isinstance(w, list) else [w]
        h = float(np.median(wv)) / 200 if wv else 1.5
        d = L["dir"][ln] or 0
        v = np.diff(p, axis=0)
        m = np.hypot(v[:, 0], v[:, 1])
        for i in np.nonzero(m > 1e-3)[0]:
            seg.append(p[i:i + 2])
            lane.append(ln)
            half.append(h)
            way.append(v[i] / m[i] * d if d else (0.0, 0.0))
    geo = shapely.linestrings(np.asarray(seg).reshape(-1, 2, 2)) if seg else np.zeros(0, dtype=object)
    lev = np.asarray([level[e] if level else 0 for e in L["edge"]], dtype=int)
    return geo, np.asarray(lane, dtype=int), np.asarray(half), np.asarray(way, dtype=float).reshape(-1, 2), shapely.STRtree(geo), lev


def faults(curves, own, L, st, surface=None, track=None):
    """Per curve (its points) how many of its points are on a fault and the faults' names: on no road cell of the
    street surface where the surface has the square, at the path or CAR_HALF m either side of it (a sidewalk; an island
    or green, but for a track's body within BODY m of its axis), or inside the strip of a lane other than its own two (`own`: (lane, lane)), by the lane's kind
    and its direction against the path's: an oncoming lane, a lane beside, a lane across, a lane both ways, a parking
    strip, a cycle lane. Only the lanes on the path's own level count (a lane on a bridge over it is none), and the
    surface only while the path is on the ground. The points within END m of either end are not looked at."""
    bad, names = np.zeros(len(curves), dtype=int), [set() for _ in curves]
    # The fit tries many curves of the same length. Compute their gradients in batches, preserving curve
    # order and keeping each curve's two ends separate, including across gaps in the path list.
    pts, owner, tang = [], [], []
    ids = [k for k, q in enumerate(curves) if q is not None]
    start = 0
    while start < len(ids):
        end = start + 1
        while end < min(start + 4096, len(ids)) and len(curves[ids[end]]) == len(curves[ids[start]]):
            end += 1
        group = ids[start:end]
        q = np.stack([curves[k] for k in group])
        delta = np.diff(q, axis=1)
        cum = np.cumsum(np.hypot(delta[:, :, 0], delta[:, :, 1]), axis=1)
        ok = (cum > END) & (cum < cum[:, -1:] - END)
        i, j = np.nonzero(ok)
        j += 1
        tv = np.gradient(q, axis=1)[i, j]
        pts.append(q[i, j])
        tang.append(tv / np.maximum(np.hypot(tv[:, 0], tv[:, 1]), 1e-9)[:, None])
        owner.append(np.asarray(group)[i])
        start = end
    if not owner or not any(len(o) for o in owner):
        return bad, names
    pts, tang, owner = np.concatenate(pts), np.concatenate(tang), np.concatenate(owner)
    hit = np.zeros(len(pts), dtype=bool)
    geo, lane, half, way, tree, lev = st
    la, lb = ((lev[np.asarray([own[k][i] for k in range(len(curves))], dtype=int)] if len(lev) else np.zeros(len(curves), dtype=int))
              for i in (0, 1))
    ground = ((la == 0) | (lb == 0))[owner]
    if surface is not None:
        def offroad(q):
            c = np.concatenate([surface.at(q[a:a + 50000, 0], q[a:a + 50000, 1]) for a in range(0, len(q), 50000)])
            h = np.asarray([(int(i), int(j)) in surface.sq for i, j in zip(np.floor(q[:, 0] / surface.cell), np.floor(q[:, 1] / surface.cell))], dtype=bool)
            return h & ((c & 1) == 0), c
        # (the car's two sides too, CAR_HALF either way: a path whose middle kept 0.3 m off a bus bay's kerb ran a
        # car's side over it)
        nrm = np.stack([tang[:, 1], -tang[:, 0]], axis=1)
        (oc, cc), (ol, c_l), (orr, c_r) = offroad(pts), offroad(pts + nrm * CAR_HALF), offroad(pts - nrm * CAR_HALF)
        cells = np.where(oc, cc, np.where(ol, c_l, c_r))
        off = (oc | ol | orr) & ground
        walk = off & ((cells & 2) > 0)
        other = np.nonzero(off & ~walk)[0]
        body = np.zeros(len(pts), dtype=bool)
        if len(other) and track is not None:
            near, _ = track[1].query(shapely.points(pts[other]), predicate="dwithin", distance=BODY)
            body[other[np.unique(near)]] = True
        island = off & ~walk & ~body
        for name, m in (("a sidewalk", walk), ("an island or green", island), ("a track's body", body)):
            for k in np.unique(owner[m]).tolist():
                names[k].add(name)
        hit |= walk | island
    if len(geo):
        pp = shapely.points(pts)
        ia, ib = tree.query(pp, predicate="dwithin", distance=float(half.max()))
        oa = np.asarray([own[k][0] for k in range(len(curves))])[owner[ia]]
        ob = np.asarray([own[k][1] for k in range(len(curves))])[owner[ia]]
        lv = lev[lane[ib]]
        other = (lane[ib] != oa) & (lane[ib] != ob) & ((lv == la[owner[ia]]) | (lv == lb[owner[ia]]))
        ia, ib = ia[other], ib[other]
        g = shapely.get_coordinates(geo[ib]).reshape(-1, 2, 2)
        v = g[:, 1] - g[:, 0]
        t = ((pts[ia] - g[:, 0]) * v).sum(axis=1) / np.maximum((v * v).sum(axis=1), 1e-9)
        inside = (t > 0) & (t < 1) & (shapely.distance(pp[ia], geo[ib]) < half[ib] - INSIDE)
        for i in np.nonzero(inside)[0].tolist():
            p, ln = ia[i], lane[ib[i]]
            kind = KINDS[L["kind"][ln]]
            if kind in DRIVEN:
                c = float(way[ib[i]] @ tang[p])
                name = ("a lane both ways" if not way[ib[i]].any() else "an oncoming lane" if c < -0.3 else
                        "a lane beside" if c > 0.3 else "a lane across")
            else:
                name = kind
            names[owner[p]].add(name)
            hit[p] = True
    np.add.at(bad, owner[hit], 1)
    return bad, names


CAR = 2 * CAR_HALF   # m: two paths nearer than this are in each other's way
SPANS = (15.0, 25.0, 40.0)   # m: the opposite left turns are counted by their span (their four ends' furthest two)


def opposite_lefts(parts, lines):
    """The pairs of left turns (over LEFT_OVER) from opposite ways whose boxes meet: [(path, path, m between their
    curves: 0 where they cross, the span of the two: their four ends' furthest two)]."""
    left = [c for c, p0, t0_, p1, t1, *_ in parts if lines[c] is not None and LEFT_OVER < turn(t0_, t1) < BACK]
    if len(left) < 2:
        return []
    geo = np.asarray([shapely.LineString(lines[c]) for c in left], dtype=object)
    part = {pt[0]: pt for pt in parts}
    out = []
    for i, j in zip(*(v.tolist() for v in shapely.STRtree(geo).query(geo))):
        a, b = part[left[i]], part[left[j]]
        if i < j and float(a[2] @ b[2]) < -0.7:
            e = np.array([a[1], a[3], b[1], b[3]])
            span = float(np.hypot(*(e[:, None] - e[None]).reshape(-1, 2).T).max())
            out.append((left[i], left[j], float(shapely.distance(geo[i], geo[j])), span))
    return out


def apart(parts, lines, scaled, kept, own, L, st, surface=None, track=None):
    """Opposite left turns kept out of each other's way where the junction has room (the maintainer, PR #1223,
    2026-12-13: "opposing left turns should avoid collision paths if there's enough space, otherwise keep what fits
    the junction"): a pair whose curves cross or pass under CAR m apart is tried with both curves' handles FIT times
    as long, and the least change is kept that puts them CAR m apart with no point more on a fault (`faults`), no
    curve sharper than R_MIN m unless it was, turning one way, and no other opposite left turn nearer than it was
    (or than CAR). A pair no such curves part keeps its own: what fits the junction. lines, scaled and kept (the
    faults' names) are changed in place. Returns the counts: the pairs in each other's way before and after, by the
    span of the two turns, and those left so by why (`left_why`)."""
    part = {pt[0]: pt for pt in parts}
    pairs = opposite_lefts(parts, lines)
    before = {(c, d): g for c, d, g, _ in pairs}
    want = sorted((g, c, d) for c, d, g, _ in pairs if g < CAR)
    mates = defaultdict(set)
    for c, d, *_ in pairs:
        mates[c].add(d), mates[d].add(c)
    who = sorted({c for _, c, d in want} | {d for _, c, d in want})
    now = {c: scaled.get(c, (1.0, 1.0)) for c in who}
    grid = sorted({(a, b) for a in FIT for b in FIT})
    cand = {}     # {path: [(change, s0, s1, its points, its faults' names)]}: the curves it may take, its own first
    tried = defaultdict(list)   # {path: every curve tried, the ones refused too}: why a pair stays (`left_why`)
    for a in range(0, len(who), FIT_BATCH):
        qs, of = [], []
        for c in who[a:a + FIT_BATCH]:
            _, p0, t0_, p1, t1, k0, k1, _ = part[c]
            for s0, s1 in [now[c]] + [g for g in grid if g != now[c]]:
                qs.append(bezier(p0, t0_, p1, t1, k0 * s0, k1 * s1, N_FIT))
                of.append((c, s0, s1))
        bad, names = faults(qs, [own[c] for c, _, _ in of], L, st, surface, track)
        base = {}
        for (c, s0, s1), b, q, nm in zip(of, bad, qs, names):
            tried[c].append(q)
            k = curvature(q)
            kmax, flips = float(np.abs(k).max()), bool((k > 0.005).any() and (k < -0.005).any())
            if c not in base:
                base[c] = (b, kmax, flips)
                cand[c] = [(0.0, s0, s1, q, nm)]
            elif b <= base[c][0] and kmax <= max(base[c][1], 1 / R_MIN) + 1e-9 and (base[c][2] or not flips):
                cand[c].append((abs(math.log(s0 / now[c][0])) + abs(math.log(s1 / now[c][1])), s0, s1, q, nm))
    at = {c: cand[c][0] for c in who}
    line = lambda c: shapely.LineString(at[c][3] if c in at else lines[c])   # noqa: E731
    done, moved, why = set(), 0, Counter()
    for _, c, d in want:
        if float(shapely.distance(line(c), line(d))) >= CAR:
            continue     # (parted by a curve moved for another pair)
        parted = False
        oc, od = ([at[x]] if x in done else cand[x] for x in (c, d))
        gc, gd = (shapely.linestrings(np.asarray([o[3] for o in v])) for v in (oc, od))
        dist = shapely.distance(gc[:, None], gd[None])
        cost = np.asarray([o[0] for o in oc])[:, None] + np.asarray([o[0] for o in od])[None]
        for i, j in sorted(zip(*np.nonzero(dist >= CAR)), key=lambda ij: cost[ij]):
            # (nor nearer to any other opposite left turn than it was, or than a car's width)
            if all(float(shapely.distance(g[k], line(m))) >= min(CAR, before.get((min(x, m), max(x, m)), CAR)) - 1e-6
                   for x, y, g, k in ((c, d, gc, i), (d, c, gd, j)) for m in mates[x] - {y}):
                at[c], at[d] = oc[i], od[j]
                moved += 1
                parted = True
                break
        if not parted:
            why[left_why(part[c], part[d], tried[c], tried[d], bool((dist >= CAR).any()))] += 1
        done |= {c, d}
    for c in who:
        _, s0, s1, _, nm = at[c]
        if (s0, s1) != now[c]:
            _, p0, t0_, p1, t1, k0, k1, _ = part[c]
            lines[c] = bezier(p0, t0_, p1, t1, k0 * s0, k1 * s1)
            scaled[c] = (s0, s1)
            kept.pop(c, None)
            if nm:
                kept[c] = nm
    return {"pairs": len(pairs), "in each other's way by the fitted curves (crossing, or under a car's width apart)": len(want),
            "of them crossing": sum(g == 0 for g, _, _ in want), "pairs moved apart": moved,
            "pairs no curves parted, by why": dict(sorted(why.items())),
            "by the two turns' span, m": [f"under {SPANS[0]:g}"] + [f"{a:g} to {b:g}" for a, b in zip(SPANS, SPANS[1:])] + [f"over {SPANS[-1]:g}"],
            "pairs by span": [sum(1 for *_, sp in pairs if lo <= sp < hi) for lo, hi in zip((0.0,) + SPANS, SPANS + (math.inf,))],
            "in each other's way by span, before": lefts_by_span(pairs), **lefts_now(parts, lines)}


def lefts_by_span(rows):
    return [sum(1 for *_, g, sp in rows if g < CAR and lo <= sp < hi) for lo, hi in zip((0.0,) + SPANS, SPANS + (math.inf,))]


def lefts_now(parts, lines):
    """The opposite left turns in each other's way as the paths now are (`apart`'s counts, and once more after `ways_round`)."""
    after = opposite_lefts(parts, lines)
    return {"in each other's way now": sum(g < CAR for *_, g, _ in after), "of them crossing now": sum(g == 0 for *_, g, _ in after),
            "in each other's way by span, now": lefts_by_span(after)}


def left_why(a, b, qa, qb, fits):
    """Why a pair of opposite left turns stays in each other's way. a, b: the two paths' parts; qa, qb: every curve
    tried for each; fits: whether two of the curves allowed pass CAR apart (then another turn was in the way)."""
    if fits:
        return "the curves that part them come nearer another opposite left turn"
    if shapely.LineString([a[1], a[3]]).distance(shapely.LineString([b[1], b[3]])) < 1e-6:
        return "the turns cross by their ends (the lines from end to end cross: no curve parts them)"
    ga, gb = shapely.linestrings(np.asarray(qa)), shapely.linestrings(np.asarray(qb))
    if bool((shapely.distance(ga[:, None], gb[None]) >= CAR).any()):
        return "the curves that part them are more on a fault, sharper than R_MIN or turn two ways"
    return "no curve of the handles tried passes a car's width from the other"


def curvature(q):
    """A curve's signed curvature (1/m) at its inner points."""
    d1 = np.gradient(q, axis=0)
    d2 = np.gradient(d1, axis=0)
    return ((d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.maximum(np.hypot(d1[:, 0], d1[:, 1]) ** 3, 1e-9))[1:-1]


U_STEP, U_MOST = 1.0, 24.0   # m: a way back round an island is tried running on this much further each time, at most
KAPPA = 0.5523                 # a cubic's handle over the radius for a quarter circle


def u_turn(p0, t0, p1, t1, s):
    """A way back from a lane's end p0 (heading t0) to the next lane's start p1 (heading t1, the other way) that runs
    straight on s m past the further of the two, half circles across the lanes' gap and runs back: its knots
    [(point, handle in, handle out)], the ends' own first and last (handles along the way, m)."""
    g = p1 - p0
    a1 = float(g @ t0)
    across = g - a1 * t0
    w = float(np.hypot(*across))
    u = across / (w or 1.0)
    r = w / 2
    A = max(0.0, a1) + s
    K1, K2 = p0 + t0 * A, p1 + t0 * (A - a1)
    M = (K1 + K2) / 2 + t0 * r
    q = KAPPA * r
    return [(p0, None, t0 * A / 3), (K1, t0 * A / 3, t0 * q), (M, u * q, u * q), (K2, -t0 * q, -t0 * (A - a1) / 3),
            (p1, -t0 * (A - a1) / 3, None)]


def knotted(kn, n=8):
    """A path through knots as points: the cubic pieces between them."""
    out = []
    for (a, _, ao), (b, bi, _) in zip(kn, kn[1:]):
        la, lb = float(np.hypot(*ao)), float(np.hypot(*bi))
        q = bezier(a, ao / (la or 1.0), b, bi / (lb or 1.0), la, lb, n)
        out.append(q if not out else q[1:])
    return np.vstack(out)


U_POINTS = 96   # a way back is judged on this many points (on N_FIT a median under a metre wide went unseen)


def u_turns(parts, lines, own, L, st, surface=None, track=None):
    """The ways back over a kerb or an island run round its end (`u_turn`): the least s (U_STEP to U_MOST) whose way
    has no point over a kerb or an island, each judged on U_POINTS. Returns ({path: knots}, the counts); the paths'
    lines are replaced."""
    surf = {"a sidewalk", "an island or green"}
    back = [pt for pt in parts if pt[7] == "back"]
    out, n = {}, Counter()
    if surface is None or not back:
        return out, dict(n)
    _, names = faults([bezier(p0, t0_, p1, t1, k0, k1, U_POINTS) for _, p0, t0_, p1, t1, k0, k1, _ in back],
                      [own[pt[0]] for pt in back], L, st, surface, track)
    want = [pt for pt, nm in zip(back, names) if surf & nm]
    steps = np.arange(U_STEP, U_MOST + 1e-9, U_STEP)
    cand, who = [], []
    for c, p0, t0_, p1, t1, *_ in want:
        for s in steps:
            cand.append(knotted(u_turn(p0, t0_, p1, t1, float(s)), U_POINTS // 4))
            who.append((c, float(s)))
    _, names = faults(cand, [own[c] for c, _ in who], L, st, surface, track)
    best = {}
    for (c, s), nm in zip(who, names):
        if not (surf & nm) and c not in best:
            best[c] = s
    part = {pt[0]: pt for pt in want}
    for c, s in best.items():
        _, p0, t0_, p1, t1, *_ = part[c]
        out[c] = u_turn(p0, t0_, p1, t1, s)
        lines[c] = knotted(out[c], 16)
    n["ways back"] = len(back)
    n["over a kerb or an island at first"] = len(want)
    n["run round its end"] = len(out)
    if out:
        n["m run on, median"] = float(np.median(list(best.values())))
    return out, dict(n)


ROUND_TURN = math.radians(60)   # a way round turns this much more at the most than the curve it takes the place of (a turn
                    # that must first go back is none a car makes)
ROUND_POINTS = 64   # a way round is judged on this many points, as the curve it takes the place of
ROUND_STIFF = (6.0, 20.0, 60.0)   # the stiffness a way round is drawn with, the next where the one before is refused: wider bends,
                    # nearer to the kerbs
IN_THE_WAY = 2.4    # m between two paths under which the game's cars wait for each other (src/traffic.js `_conflictOf`)


def evened(q, n):
    """A line's n points, as far apart each."""
    import junction_paths as jp
    q, _ = jp.evenly(np.asarray(q, float))
    return np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(q)), q[:, k]) for k in (0, 1)], axis=1)


def against_trams(lines, track, ways, structures=None):
    """Per path (its points) the m it runs on a track on the ground against every tram the timetable sends there: within ON_RAILS
    of its axis and within 30 degrees of it. ways: `track_ways`; a track no route runs is against nobody."""
    import junction_paths as jp
    out = np.zeros(len(lines))
    tl, tree = track
    for c, q in enumerate(lines):
        if q is None:
            continue
        e, _ = jp.evenly(np.asarray(q, float))
        t = np.gradient(e, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        pts = shapely.points(e)
        hit = set()
        for i, te in zip(*(v.tolist() for v in tree.query(pts, predicate="dwithin", distance=ON_RAILS))):
            w = ways.get(te)
            if not w or i in hit:
                continue
            m = float(shapely.line_locate_point(tl[te], pts[i]))
            if structures and track_level(structures, te, m):
                continue
            a, b = (shapely.get_coordinates(shapely.line_interpolate_point(tl[te], m + d))[0] for d in (-1.0, 1.0))
            u = (b - a) / (float(np.hypot(*(b - a))) or 1.0)
            cos = float(u @ t[i])
            if abs(cos) >= ON_TURN and (1 if cos > 0 else -1) not in w:
                hit.add(i)
        out[c] = jp.STEP * len(hit)
    return out


class Others:
    """The other paths through the junctions about a path that is moved, each where it now is (#1505)."""

    def __init__(self, lines, own, lev):
        self.ids = [c for c, q in enumerate(lines) if q is not None]
        self.geo = {c: shapely.LineString(lines[c]) for c in self.ids}
        self.tree = shapely.STRtree([self.geo[c] for c in self.ids])
        self.own, self.lev = own, lev if len(lev) else None
        self.moved = defaultdict(set)    # {a square of 50 m: the paths moved that touch it}
        self.at = set()

    def squares(self, g, reach=0.0):
        x0, y0, x1, y1 = g.bounds
        return [(i, j) for i in range(int((x0 - reach) // 50), int((x1 + reach) // 50) + 1)
                for j in range(int((y0 - reach) // 50), int((y1 + reach) // 50) + 1)]

    def apart(self, c, d):
        """Whether c and d are two paths a car on one may be in the way of a car on the other by their curves alone: between other
        lanes at both ends (from one lane they part, into one they meet), on one level."""
        (a, b), (e, f) = self.own[c], self.own[d]
        return c != d and a != e and b != f and (self.lev is None or bool({self.lev[a], self.lev[b]} & {self.lev[e], self.lev[f]}))

    def nearer(self, c, q):
        """The first path that c drawn as q would be in the way of and was not: under IN_THE_WAY, where the game's cars begin to
        wait, or under CAR, where they would touch (`apart`); else None. Two paths that were so near already wait as before."""
        g = shapely.LineString(q)
        near = {self.ids[i] for i in self.tree.query(g, predicate="dwithin", distance=IN_THE_WAY).tolist()} - self.at
        near |= {d for k in self.squares(g, IN_THE_WAY) for d in self.moved.get(k, ())}
        for d in sorted(near):
            if self.apart(c, d):
                gap = float(shapely.distance(g, self.geo[d]))
                was = float(shapely.distance(self.geo[c], self.geo[d])) if gap < IN_THE_WAY else 0.0
                if any(gap < near <= was for near in (IN_THE_WAY, CAR)):
                    return d
        return None

    def move(self, c, q):
        if c in self.at:
            for k in self.squares(self.geo[c]):
                self.moved[k].discard(c)
        self.geo[c] = shapely.LineString(q)
        self.at.add(c)
        for k in self.squares(self.geo[c]):
            self.moved[k].add(c)

    def in_the_way(self):
        """How many pairs of paths lie nearer than IN_THE_WAY, and how many of them cross."""
        geo = np.asarray([self.geo[c] for c in self.ids], dtype=object)
        a, b = shapely.STRtree(geo).query(geo, predicate="dwithin", distance=IN_THE_WAY)
        two = np.asarray([i < j and self.apart(self.ids[i], self.ids[j]) for i, j in zip(a.tolist(), b.tolist())], dtype=bool)
        return int(two.sum()), int((shapely.distance(geo[a[two]], geo[b[two]]) == 0).sum()) if two.any() else 0


def ways_round(parts, lines, own, L, st, surface=None, track=None, judged=None, ways=None, structures=None):
    """The paths still over a kerb or an island once fitted, led round it (#1505): two handles bend a curve one way, and a
    corner, a refuge or the head of an island between two lanes' ends needs more. Each is the cheapest way over the road
    drawn smooth (tools/junction_paths.py `way_round`), and kept only where fewer of its points lie on a fault (`faults`:
    the other lanes' strips too), nothing about it is worse than before (`worse_way`, on both as the file holds them) and it
    comes in the way of no other path it was clear of (`Others`). parts: the car paths', `fit`'s, with the
    handles it kept; judged: as there, only a path with both ends on the survey's road is led round. ways, structures:
    `track_ways` and the track's levels. Returns ({path: knots}, the counts); the paths' lines are replaced."""
    import junction_paths as jp
    n = Counter()
    if surface is None:
        return {}, dict(n)
    surf = {"a sidewalk", "an island or green"}
    want = [pt for pt in parts if pt[7] not in ("none", "back") and lines[pt[0]] is not None and (judged is None or judged.get(pt[0], True))]
    tree = track[1] if track else None
    now = [evened(lines[pt[0]], ROUND_POINTS) for pt in want]
    bad, names = faults(now, [own[pt[0]] for pt in want], L, st, surface, track)
    hit = [i for i in range(len(want)) if surf & names[i]]
    n["paths over a kerb or an island once fitted"] = len(hit)
    others = Others(lines, own, st[5])
    n["pairs of paths a car's way apart or less, before"], n["of them crossing, before"] = others.in_the_way()
    out, why = {}, {}

    def told(those):
        """Per path what `worse_way` asks of it: its faults, the m over a kerb, the m against the trams, the tracks crossed."""
        far = {}
        got = jp.check(those, surface, tree, metres=far)[0]
        rails = against_trams(those, track, ways, structures) if track and ways else np.zeros(len(those))
        over = Counter(c for c, _, _ in over_track(those, track)) if track else {}
        return [{"faults": set(got.get(m, ())), "middle": far.get(m, {}).get("middle", 0.0), "side": far.get(m, {}).get("side", 0.0),
                 "against": float(rails[m]), "tracks": over.get(m, 0)} for m in range(len(those))]

    def lead(ids, stiff, over, was, is_):
        """The paths `ids` led round, drawn with `stiff`; returns those refused."""
        kn = [over[i] and jp.way_round(*(np.asarray(v) for v in want[i][1:5]), surface, tree, stiff=stiff, over=over[i]) for i in ids]
        drawn = [as_written(k[0][0], k[-1][0], knot_handles(k), k) if k else None for k in kn]
        new, got = faults([None if q is None else evened(q, ROUND_POINTS) for q in drawn], [own[want[i][0]] for i in ids], L, st, surface, track)
        left = []
        for i, k, q, b, nm, say in zip(ids, kn, drawn, new, got, told(drawn)):
            c = want[i][0]
            no = "no better way" if q is None or b >= bad[i] else "against the other way's lane" if "an oncoming lane" in nm - names[i] else \
                worse_way(was[i], q, is_[i], say) or ("in another path's way" if others.nearer(c, q) is not None else None)
            if no:
                left.append(i)
                why.setdefault(i, no)
                if no == "in another path's way":
                    why[i] = no
                continue
            why.pop(i, None)
            others.move(c, q)
            out[c], lines[c] = k, q
            n["led round, no fault left" if not nm & surf else "led round, less of it on a fault"] += 1
        return left

    def all_of(hit):
        # (a batch of paths at a time, each one's way over the road looked for once)
        for ids in (hit[a:a + FIT_BATCH] for a in range(0, len(hit), FIT_BATCH)):
            over = {i: jp.road_way(*(np.asarray(v) for v in want[i][1:5]), surface, tree) for i in ids}
            was = {i: as_written(want[i][1], want[i][3], path_handles(want[i])) for i in ids}
            is_ = dict(zip(ids, told([was[i] for i in ids])))
            for stiff in ROUND_STIFF:
                ids = lead(ids, stiff, over, was, is_)
    all_of(hit)
    # (two paths side by side past one island: the first had no room beside the second until that was led round too)
    all_of([i for i in hit if why.get(i) == "in another path's way"])
    n["pairs of paths a car's way apart or less, now"], n["of them crossing, now"] = others.in_the_way()
    n.update("left: " + v for v in why.values())
    return out, dict(n)


def worse_way(old, new, was, now):
    """Why a way round is no better than the curve it would take the place of, or None (#1505). old, new: both as the file holds
    them; was, now: what the survey's check says of each (`ways_round` `told`). It runs over a kerb or an island only where the
    curve did, its middle no more m and its middle and sides together no more; it runs no more m on a track against its
    trams and over no more tracks; it turns on no less than R_MIN unless the curve did, and then no sharper; it makes no detour, nor turns ROUND_TURN more in
    all; and it turns out and back only where that clears every kerb."""
    import junction_paths as jp
    hard, more = set(jp.OBSTACLES), now["faults"] - was["faults"]
    if now["faults"] & hard and (not was["faults"] & hard or now["middle"] > was["middle"] or
                                 now["middle"] + now["side"] > was["middle"] + was["side"]):
        return "further over a kerb"
    if now["against"] > was["against"] or now["tracks"] > was["tracks"]:
        return "on the rails against the trams, or over one more track"
    if "kink" in more or jp.sharpest(new) < min(R_MIN, jp.sharpest(old)):
        return "a turn too sharp"
    if "detour" in more or jp.swings(new) > jp.swings(old) + ROUND_TURN:
        return "too long a way"
    if "s-bend" in more and (now["faults"] & hard or not was["faults"] & hard):
        return "out and back, and no kerb the less"
    return None


def fit(parts, lines, own, L, st, surface=None, track=None, judged=None):
    """Each path's curve fitted in its junction (#1188, step 4 of the plan): one with a point on a fault (`faults`,
    on N_FIT points) is tried with each handle FIT times as long, and of the curves with fewer such points the one
    with the fewest is kept, at a tie the least change. A turn keeps turning one way, and no curve is made sharper than
    R_MIN m unless the build's was. parts: (path, p0, t0, p1, t1, k0, k1, kind); lines: the paths' points, replaced
    where a curve is changed; judged: {path: whether its ends lie on the survey's road} (a path with an end on a kerb
    is left as it is: its lane is off). Returns {path: (s0, s1)} and the faults of the build's curves and of those
    kept, {path: names}."""
    fine = [None] * len(lines)
    for c, p0, t0_, p1, t1, k0, k1, kind in parts:
        if kind != "none":
            fine[c] = bezier(p0, t0_, p1, t1, k0, k1, N_FIT)
    bad, names = faults(fine, own, L, st, surface, track)
    first = {c: names[c] for c in range(len(lines)) if names[c]}
    try_ = [pt for pt in parts if bad[pt[0]] and pt[7] != "none" and (judged is None or judged.get(pt[0], True))]
    grid = sorted({(a, b) for a in FIT for b in FIT} - {(1.0, 1.0)}, key=lambda s: abs(math.log(s[0])) + abs(math.log(s[1])))
    base = {}
    for c, *_ in try_:
        k = curvature(fine[c])
        base[c] = (float(np.abs(k).max()), bool((k > 0.005).any() and (k < -0.005).any()))
    best, scaled = {}, {}
    for a in range(0, len(try_), FIT_BATCH):   # (a batch of paths at a time: the candidates' points are many)
        cand, who = [], []
        for c, p0, t0_, p1, t1, k0, k1, kind in try_[a:a + FIT_BATCH]:
            for s0, s1 in grid:
                cand.append(bezier(p0, t0_, p1, t1, k0 * s0, k1 * s1, N_FIT))
                who.append((c, s0, s1))
        got, got_names = faults(cand, [own[c] for c, _, _ in who], L, st, surface, track)
        for (c, s0, s1), b, q, nm in zip(who, got, cand, got_names):
            if b >= best.get(c, (bad[c],))[0]:
                continue
            k = curvature(q)
            kmax, flips = base[c]
            if float(np.abs(k).max()) > max(kmax, 1 / R_MIN) + 1e-9 or (not flips and (k > 0.005).any() and (k < -0.005).any()):
                continue
            best[c] = (b, s0, s1, nm)
    kept = dict(first)
    part = {pt[0]: pt for pt in parts}
    for c, (b, s0, s1, nm) in best.items():
        _, p0, t0_, p1, t1, k0, k1, _ = part[c]
        lines[c] = bezier(p0, t0_, p1, t1, k0 * s0, k1 * s1)
        scaled[c] = (s0, s1)
        kept[c] = nm
        if not nm:
            del kept[c]
    return scaled, first, kept


def as_written(p0, p1, h, kn=None, n=25):
    """A path's points from what the file holds of it, its handles h in dm (`handles`), its knots kn if it has any, more
    finely than the page draws it: what a check of the drawn paths looks at (a curve on N_FIT points shows corners it has not)."""
    a, b = np.asarray(h[:2], float) / 10, -np.asarray(h[2:4], float) / 10
    mid = [(np.round(q, 2), np.round(i, 1), np.round(o, 1)) for q, i, o in (kn or ())[1:-1]]
    return knotted([(p0, None, a), *mid, (p1, b, None)], n)


def path_handles(part):
    """A path's `c` for its own curve (dm): (path, p0, t0, p1, t1, k0, k1, kind)."""
    _, _, t0, _, t1, k0, k1, _ = part
    return [int(round(v * 10)) for v in (t0[0] * k0, t0[1] * k0, -t1[0] * k1, -t1[1] * k1)]


def knot_handles(kn):
    """A path's `c` for its knots: the first piece's handle and the last's (dm)."""
    return [int(round(v * 10)) for v in (*kn[0][2], *(-kn[-1][1]))]


def held_to_survey(found, R, L, pairs, ends, lines, surface, track, platforms, routes, structures, G, metres=None):
    """The counts of tools/junction_paths.py for the paths as they are written (#1505): over a kerb, an island or a
    platform, or of a shape no car drives, by the tram line whose track is at their junction, and `check`'s faults a path."""
    import junction_paths as jp
    E, xy = R["edges"], R["nodes"]["xy"]
    recs = [r for r in found if not r["fork"] and not r.get("driveway")]
    near = jp.near_lines(recs, xy, routes, {k: points(x) for k, x in enumerate(G["edges"]["xy"])}, structures)
    of = {(e, end): r["id"] for r in recs for arm in r["arms"] for e, end, _ in arm["links"]}
    skip = {c for c, (a, b) in enumerate(pairs) if KINDS[L["kind"][a]] not in DRIVEN
            or (E.get("level") and E["level"][L["edge"][a]] and E["level"][L["edge"][b]])}
    junction = {c: of.get((L["edge"][a], ends[c][0])) for c, (a, _) in enumerate(pairs)}
    plats = jp.outlines(platforms)
    got, seen = jp.check(lines[:len(pairs)], surface, track[1], plats, skip, metres)
    return jp.tally(got, seen, junction, {r["id"]: n for r, (_, _, n) in zip(recs, near)}), got


def heads_by_approach(H):
    """{(edge, dir): the car head} by its approach (`app`, where its stop line lies on another edge), else by its stop line's."""
    cars = [h for h in H["heads"] if h["kind"] == "car"]
    head = {(h["stop"][0], h["stop"][2]): h for h in cars if "app" not in h}
    return {**head, **{tuple(h["app"]): h for h in cars if "app" in h}}


def head_of(head, a):
    return head.get((a["edge"], a["dir"])) or head.get(tuple(a.get("stopEdge", ())))


LIT_BACK = 60.0   # m: the lanes that come to a stop line inside their junction end no further back than this


def arriving(R, into, at, e, d, leads=None):
    """The lanes a driver comes by to the stop line on edge `e` run way `d`, where the edge itself lies inside the
    junction and has none (`groups`, `before_stop`), and how far back they end: (lanes, m). Those of the first edge back
    along the way that has any, by nodes one way alone arrives at, up to LIT_BACK m; none where two streets come together
    before it. leads: {lane: {(edge, direction) of the lanes it leads to}}: without the lanes none of whose ways out
    passes the line (`past`), where the street forks before it: they would stand at another way's red. A lane shared by
    both keeps it: it has one light for all its ways, and its cars straight on would pass the signal at red."""
    E, m, line = R["edges"], 0.0, (e, d)
    while not into.get((e, d)):
        m += E["length"][e] / 1000
        n = E["a"][e] if d > 0 else E["b"][e]
        back = [(x, 1 if E["b"][x] == n else -1) for x in at[n] if x != e and E["a"][x] != E["b"][x]]
        back = [(x, q) for x, q in back if E["oneway"][x] in (0, q) and (E["car"][x] or E["psv"][x])]
        if len(back) != 1 or m > LIT_BACK:
            return [], m
        (e, d), = back
    lanes = into[(e, d)]
    if leads is not None and (e, d) != line:
        beyond = past(R, into, at, *line)
        lanes = [ln for ln in lanes if not leads.get(ln) or leads[ln] & beyond]
    return lanes, m


def line_before(R, at, e, d, line):
    """m from a stop line `line` (edge, mm, way) to the start of edge `e` run way `d` past it, over the edges between, by
    nodes one way alone arrives at (`arriving`), up to LIT_BACK m; None where no such way leads back to it."""
    E, m, k = R["edges"], 0.0, (e, d)
    while m <= LIT_BACK:
        n = E["a"][k[0]] if k[1] > 0 else E["b"][k[0]]
        back = [(x, 1 if E["b"][x] == n else -1) for x in at[n] if x != k[0] and E["a"][x] != E["b"][x]]
        back = [(x, q) for x, q in back if E["oneway"][x] in (0, q) and (E["car"][x] or E["psv"][x])]
        if (line[0], line[2]) in back:
            return m + ((E["length"][line[0]] - line[1]) if line[2] > 0 else line[1]) / 1000
        if len(back) != 1:
            return None
        k, = back
        m += E["length"][k[0]] / 1000
    return None


def past(R, into, at, e, d):
    """The edges with lanes, (edge, direction), one comes to past the far end of (e, d), over the edges with none."""
    E, out, seen, queue = R["edges"], set(), {(e, d)}, [(e, d)]
    while queue:
        x, q = queue.pop()
        n = E["b"][x] if q > 0 else E["a"][x]
        for y in at[n]:
            to = (y, 1 if E["a"][y] == n else -1)
            if y == x or to in seen or E["a"][y] == E["b"][y] or E["oneway"][y] not in (0, to[1]):
                continue
            seen.add(to)
            if into.get(to):
                out.add(to)
            elif E["car"][y] or E["psv"][y]:
                queue.append(to)
    return out


def lights(R, H, J, into, head, leads=None):
    """Each signalled approach's car head and group: (the counts, {lane: group}, the groups, {lane: stop mm},
    {lane: why it has no light at a signalled junction}). An approach whose own edge lies inside the junction, past its
    stop line, has its lanes on the stop line's edge (`stopEdge`), or where that lies inside too on the one before it
    (`arriving`, with `leads`): their light is the approach's all the same (#1160: 504 of 1,921 car heads were on no lane,
    and their cars gave way on the tracks at the tram's green)."""
    E = R["edges"]
    at = defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append(e), at[E["b"][e]].append(e)
    groups = {}
    for j in J["junctions"]:
        for g in j["groups"]:
            groups[g["id"]] = (j["ctl"], g["kind"])
    node_j = {n: j for j, ns in enumerate(R["junctions"]) for n in ns}
    st, lane_group, none, stops, unlit = Counter(), {}, Counter(), {}, {}

    def line_of(a):
        """The approach's head, its stop line's edge and way by the roads file, and by the head where the maintainer or the
        survey's signal set it (#1035: cars stop there), else None."""
        h = head_of(head, a)
        return (h, tuple(a.get("stopEdge", (a["edge"], a["dir"]))),
                (h["stop"][0], h["stop"][2]) if h and h.get("stopSrc") in ("survey", "fact") else None)

    def order(a):
        """The approaches with lanes of their own first, then by how far back their lanes end: a lane two lead back to is
        the nearer one's."""
        _, key, line = line_of(a)
        if into.get((a["edge"], a["dir"])):
            return 0, 0.0
        return 1, 0.0 if into.get(line) or into.get(key) else arriving(R, into, at, *(line or key))[1]
    for a in sorted(R["approaches"], key=order):
        own, before, (h, key, line) = into.get((a["edge"], a["dir"])) or (), (), line_of(a)
        mine = own or [ln for ln in into.get(line) or into.get(key) or arriving(R, into, at, *(line or key), leads)[0]
                       if ln not in lane_group and ln not in unlit]
        if not mine:
            st["car heads on no lane"] += bool(h and h["group"] in groups)
            continue
        st["approaches inside their junction, by the lanes before it"] += not own
        # (the stop lies on the approach's own edge, or on the one before it; lanes further back end before it. One inside
        # its junction leaves a lane the line it has, unless it gives it its light: 64 lanes' lines went up to 224 m back)
        for ln in into.get(key) or own:
            if own or (ln not in stops and ln not in lane_group) or (ln in mine and h and h["group"] in groups):
                stops[ln] = int(a["stop"])
        if into.get(line):
            stops.update({ln: int(h["stop"][1]) for ln in (into[line] if own else mine)})
            before = into[line] if own and line != (a["edge"], a["dir"]) else ()    # (they show the light too)
            # (the approach's own lanes, short ones in the junction's mouth, lie past that line: it is theirs too, before
            # them. They keep the light, or their cars would give way as a side street's; at their old place a car that
            # had passed the line on green stopped at a second one 6 to 18 m on)
            gap = line_before(R, at, a["edge"], a["dir"], h["stop"]) if before else None
            if gap is not None:
                stops.update({ln: round(-1000 * gap if a["dir"] > 0 else E["length"][a["edge"]] + 1000 * gap) for ln in own})
            st["approaches with a second stop line past their head's"] += bool(before) and gap is None
        elif line:
            st["placed stop lines on an edge with no lane"] += 1
        # (lanes further back, `arriving`: to their end, which is the stop line's or the crossing's before the junction, not
        # where another approach's cars would stop, one with no head: up to 20 m short of it)
        if not (own or into.get(line) or into.get(key)) and h and h["group"] in groups:
            for ln in mine:
                stops.pop(ln, None)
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
            for ln in (*mine, *before):
                lane_group[ln] = h["group"]
    st["car heads"] = sum(1 for h in H["heads"] if h["kind"] == "car")
    st["car heads with a group"] = sum(1 for h in H["heads"] if h["kind"] == "car" and h["group"] in groups)
    st["lanes with a group"] = len(lane_group)
    st["lanes at a signalled approach with neither a group nor a reason"] = sum(
        1 for a in R["approaches"] if a["kind"] == "signals"
        for ln in into.get((a["edge"], a["dir"])) or () if ln not in lane_group and ln not in unlit)
    return ({**st, "signalled approaches with no head, by class": dict(none.most_common())}, lane_group, groups, stops, unlit)


MOUTH_MAX = 30.0   # m: a lane ends no further than this before its edge's end
MOUTH_ANGLE = 0.5   # sine of 30 degrees: an edge at less than this goes on, forks off or merges: no crossing street
                    # (at 15 degrees a slip road's fork cut four lanes back 30 m: docs/knowledge.md)
MOUTH_HALF = 3.5    # m: half a street the division has no station of


def junction_inner(R):
    """The road edges with both ends in one junction of the roads file (a signal's plan: `lights`)."""
    E, node_j = R["edges"], {n: j for j, ns in enumerate(R["junctions"]) for n in ns}
    return {e for e in range(len(E["a"])) if E["a"][e] in node_j and node_j[E["a"][e]] == node_j.get(E["b"][e])}


HALF_OWN = 25.0   # m: an edge shorter than this reads its junction's width, not its own: its street's next edge says


def half_widths(C, R=None, P=None):
    """{(edge, 0 at a | 1 at b): m} half the carriageway at an edge's end: the division's kerbs at its last three
    stations there (the wider side's median: the lanes clear both kerbs), else its strips' outer edges; held within
    two thirds and one and a half of the same over the whole edge (the last stations lie in the junction's flare).
    With the road graph, an edge under HALF_OWN m (its stations lie in a junction: a stub of 2 m across a wide street
    reads 20 m) takes the mean of the edges its street goes on by at either end, up to four edges on."""
    half = {}

    def read(ed, sl):
        k = ed.get("kerb")
        v = [float(np.median([abs(x) for x in side[sl] if x is not None])) for side in k or ()
             if any(x is not None for x in side[sl])]
        if not v:
            v = [abs(x) for st in ed.get("strips", ()) for side in (st[3], st[4]) for x in side[sl] if x is not None]
        return max(v) / 100 if v else None
    for ed in C["edges"]:
        whole = read(ed, slice(None))
        for end, sl in ((0, slice(0, 3)), (1, slice(-3, None))):
            v = read(ed, sl)
            if v is not None:
                half[(ed["e"], end)] = min(max(v, whole * 2 / 3), whole * 1.5) if whole else v
    if R is None:
        return half
    E = R["edges"]
    at = defaultdict(list)
    for e in range(len(E["a"])):
        at[E["a"][e]].append((e, 0)), at[E["b"][e]].append((e, 1))

    def away(e, end):
        p = P[e] if e in P else points(E["xy"][e])
        v = p[1] - p[0] if end == 0 else p[-2] - p[-1]
        return v / (np.hypot(*v) or 1)

    def on(e, end):
        """The edge end the street goes on by from (e, end)'s node: the straightest other, within 37 degrees."""
        n, u, best = E["b"][e] if end else E["a"][e], away(e, end), None
        for y in at[n]:
            if y[0] != e:
                c = float(u @ away(*y))
                if c < -0.8 and (best is None or c < best[0]):
                    best = (c, y)
        return best and best[1]
    out = dict(half)
    for (e, end) in list(half):
        if E["length"][e] / 1000 >= HALF_OWN:
            continue
        got = []
        for start in (0, 1):
            x = (e, start)
            for _ in range(4):
                x = on(*x)
                if x is None:
                    break
                if E["length"][x[0]] / 1000 >= HALF_OWN and x in half:
                    got.append(half[x])
                    break
                x = (x[0], 1 - x[1])
        out[(e, end)] = float(np.mean(got)) if got else MOUTH_HALF
    return out


def mouths(C, R, P, ring=()):
    """Where each edge's lanes end before a node where streets meet: {(edge, 0 at a | 1 at b): m back from the node}.
    Back to where the edge's own kerbs clear the kerbs of every street crossing it there: for a crossing street of
    half width w at angle t to an edge of half width h, (w + h |cos t|) / sin t (`half_widths`). No more than
    MOUTH_MAX m. A roundabout's ring (`ring`) has none: its lanes are whole. An edge its two mouths leave under SPAN
    m of is its junction's inside (`groups`)."""
    E = R["edges"]
    half = half_widths(C, R, P)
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
            if x[0] not in P or x[0] in ring:
                continue
            h, d = half.get(x, MOUTH_HALF), 0.0
            for y in es:
                if y == x:
                    continue
                sin, cos = abs(u[x][0] * u[y][1] - u[x][1] * u[y][0]), abs(u[x][0] * u[y][0] + u[x][1] * u[y][1])
                if sin >= MOUTH_ANGLE:
                    d = max(d, (half.get(y, MOUTH_HALF) + h * cos) / sin)
            if d:
                out[x] = round(float(min(d, MOUTH_MAX)), 2)
    return out


def ring_edges(E):
    """The road edges of a roundabout's ring (OSM `junction` roundabout or circular)."""
    import osm_local
    ways = {w["id"] for w in osm_local.ways(lambda t: "highway" in t and t.get("junction") in ("roundabout", "circular"))}
    return {e for e, w in enumerate(E["way"]) if w in ways}


def lane_line(L, ln, P, frames):
    """A lane's middle as points (m) in its edge's direction a to b, and the m along the edge of each: the stations
    where it is there, each moved across by its offset; a lane of one figure is its edge's line moved across."""
    e, off = L["edge"][ln], L["off"][ln]
    if not isinstance(off, list):
        return offset_line(P[e], off / 100), along(P[e])
    x, y, nx, ny, s = frames(e, len(off))
    k = np.asarray([i for i, v in enumerate(off) if v is not None])
    o = np.asarray([off[i] for i in k]) / 100
    return np.stack([x[k] + nx[k] * o, y[k] + ny[k] * o], axis=1), s[k]


def on_rails(G, L, P, frames, track=None, levels=None):
    """The lanes' stretches on the rails as intervals [lane, cm from, cm to along its edge, track edge, mm from, mm
    to], and the counts. track: `track_lines(G)` where it is at hand. levels: (the road edges' levels, the structures
    file): a lane on another level than the track there is not on its rails (62 stretches, 1.43 km were: road tunnels
    under a track on the ground, the one under Letná 296 m, #1188)."""
    tp = [points(x) for x in G["edges"]["xy"]]
    tl, tree = track or track_lines(G)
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
            ok = d[k] <= ON_RAILS and not (levels and levels[0][L["edge"][ln]] != track_level(levels[1], int(idx[k]), m[k]))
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
    """Per crossing of the roads file, the lanes it crosses: [crossing, lane, cm along the lane's edge]. A footway's
    crossing (`road` [edge, mm]) the lanes its edge has there (a parking strip is crossed like a lane: a walker steps
    through it); a track's level crossing (`road` the road node, tools/street_graph.py) the lanes of every edge at that
    node, at its end there."""
    E = R["edges"]
    of, at = defaultdict(list), defaultdict(list)
    for ln, e in enumerate(L["edge"]):
        of[e].append(ln)
    for e in range(len(E["a"])):
        at[E["a"][e]].append((e, 0.0))
        at[E["b"][e]].append((e, E["length"][e] / 1000))
    out, n, n_level = [], 0, 0
    for c, x in enumerate(R["crossings"]):
        road = x.get("road")
        if road is None:
            continue
        places = [(road[0], road[1] / 1000)] if isinstance(road, list) else at.get(road, [])
        hit = False
        for e, s in places:
            if e not in of or e not in P:
                continue
            total = E["length"][e] / 1000
            for ln in of[e]:
                off = L["off"][ln]
                if isinstance(off, list):
                    k = min(len(off) - 1, max(0, int(s / total * len(off)))) if total > 0 else 0
                    if off[k] is None:
                        continue
                out.append([c, ln, round(s * 100)])
                hit = True
        n += hit
        n_level += hit and not isinstance(road, list)
    return out, {"crossings with a road edge that has lanes": n, "of them a track's level crossing at a road node": n_level,
                 "lanes crossed": len(out)}


def over_track(lines, track):
    """Where a path through a junction or a join (its curve's points, or None) crosses a track: [path, track edge, mm]."""
    tl, tree = track
    out, segs, ids = [], [], []
    for c, q in enumerate(lines):
        if q is None or np.hypot(*(q[-1] - q[0])) < 0.5:
            continue
        segs.append(shapely.LineString(q))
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
      doubled   a station with another edge's lane the same way within DOUBLED m, both within their lanes' spans
                (`from`, `to`, where the lanes have them: a station in a junction's mouth is no lane) and on one level
                (the roads file's); `doubled, their edges apart` those of them whose edges share no node (two edges
                meeting at a fork, a merge or an edge's end lie that near by their nature). Of 2,757 counted before
                1,841 lay outside a span and 334 on two levels; 126 were of edges apart."""
    from scipy.spatial import cKDTree
    X, Y, HX, HY, ED, IN, n = [], [], [], [], [], [], Counter()
    E = R["edges"]
    for ln in range(len(L["edge"])):
        if KINDS[L["kind"][ln]] not in DRIVEN:
            continue
        e, off, w = L["edge"][ln], L["off"][ln], L["w"][ln]
        m = len(off) if isinstance(off, list) else max(1, int(round(R["edges"]["length"][e] / 1000 / R.get("station", 10.0))))
        x, y, nx, ny, sm = frames(e, m) if isinstance(off, list) else station_frame(P[e], m)
        o = np.asarray([np.nan if v is None else v / 100 for v in off]) if isinstance(off, list) else np.full(m, off / 100)
        ws = np.asarray([np.nan if v is None else v / 100 for v in w]) if isinstance(w, list) else np.full(m, w / 100)
        ok = np.isfinite(o)
        IN += ((sm[ok] >= L["from"][ln] / 100) & (sm[ok] <= L["to"][ln] / 100)).tolist() if "from" in L else [True] * int(ok.sum())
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
    X, Y, HX, HY, ED, IN = (np.asarray(v) for v in (X, Y, HX, HY, ED, IN))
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
            same = (ED[a] != ED[b]) & (HX[a] * HX[b] + HY[a] * HY[b] > 0.9) & IN[a] & IN[b]
            if E.get("level"):
                lev = np.asarray(E["level"])
                same &= lev[ED[a]] == lev[ED[b]]
            n["doubled"] = len(set(a[same].tolist()) | set(b[same].tolist()))
            if "a" in E:
                na, nb = np.asarray(E["a"]), np.asarray(E["b"])
                ea, eb = ED[a], ED[b]
                apart = same & (na[ea] != na[eb]) & (na[ea] != nb[eb]) & (nb[ea] != na[eb]) & (nb[ea] != nb[eb])
                n["doubled, their edges apart"] = len(set(a[apart].tolist()) | set(b[apart].tolist()))
    return dict(n)


def build(C, R, H, J, G, turns=None, surface=None, platforms=None, log=print, ring=(), by_area=False, bans=None, local=None,
          routes=None, structures=None):
    """The lanes file's content and its counts. local: `local_edges`. routes, structures: the timetable's routes over
    the track graph and OSM's structures along it (data/city.routes.json, data/city.structures.json): which way each
    track's trams run and its level, for the lanes on the rails (`onto_rails`, `on_rails`)."""
    E = R["edges"]
    T, t0 = {}, time.perf_counter()

    def lap(name):
        nonlocal t0
        T[name] = round(time.perf_counter() - t0, 2)
        t0 = time.perf_counter()
    # (the whole division first: which way each edge is driven, the short ones too; then the lanes of the edges that
    # are no junction's inside)
    _, into0, out0 = lanes_from(C)
    # (an edge laid on its street's line, tools/street_lay.py: its laid line, OSM's metres along it)
    P = {ed["e"]: laid(ed["laid"]) if ed.get("laid") else points(E["xy"][ed["e"]]) for ed in C["edges"]}
    laid_of = {ed["e"]: ed["laid"] for ed in C["edges"] if ed.get("laid")}
    if by_area:
        # (a junction as an area with arms: tools/junction_areas.py; every lane of an arm ends at its throat)
        import junction_areas
        short, node_g, M, found, area_counts = junction_areas.areas(C, R, P, ring)
        closed = {tuple(s["closes"]) for r in found for s in r.get("slips", ()) if s["closes"]}
        forks = {r["id"] for r in found if r["fork"]}
        fork_ends = {(x, xe) for r in found if r["fork"] for arm in r["arms"] for x, xe, _ in arm["links"]}
        # (the street's lanes through a driveway's node: no stop line holds them, a turn in takes its room before;
        # the user, 2026-12-13, Starý Hloubětín 7905, 845: the turn right began at the node and reached back)
        cls_, service_ = E.get("cls"), {i for i, c in enumerate(R.get("classes", ())) if c == "service"}
        fork_ends |= {(x, xe) for r in found if r.get("driveway") for arm in r["arms"] for x, xe, _ in arm["links"]
                      if cls_ is None or cls_[x] not in service_}
    else:
        M = mouths(C, R, P, ring)
        short, node_g = groups(R, M, set(P), ring, before_stop(R))
        closed, forks, fork_ends = set(), set(), set()
    L, into, out_of = lanes_from({**C, "edges": [ed for ed in C["edges"] if ed["e"] not in short]})
    P = {e: P[e] for e in set(L["edge"])}
    held = {}

    def frames(e, n):
        if e not in held:
            held[e] = station_frame(P[e], n)
        return held[e]
    track = track_lines(G)
    ways = track_ways(routes) if routes else None
    levels = (E["level"], structures) if structures and E.get("level") else None
    rail_counts = {}
    on_track = onto_rails(L, P, frames, track, C["station"], ways, levels, rail_counts, tram_beds())
    kinds = Counter(KINDS[k] for k in L["kind"])
    km = Counter()
    per = Counter()
    for ln, e in enumerate(L["edge"]):
        off = L["off"][ln]
        share = 1.0 if not isinstance(off, list) else sum(v is not None for v in off) / len(off)
        km[KINDS[L["kind"][ln]]] += E["length"][e] / 1e6 * share
    for (e, d), v in into.items():
        per[len(v)] += 1
    lap("lanes")
    use = lambda e, d: bool(into0.get((e, d)) or out0.get((e, d)))   # noqa: E731
    pairs, joins, numbers_j, head, ends = junction_paths(R, H, into, out_of, P, turns, (short, node_g, use, M), bans and bans[:3],
                                                         closed, forks)
    if bans:
        numbers_j["turn restrictions read"] = bans[3]
    cyc_pairs, cyc_ends = cycle_paths(pairs, ends[:len(pairs)], L, P)
    pairs, ends = pairs + cyc_pairs, ends[:len(pairs)] + cyc_ends + ends[len(pairs):]
    numbers_j["cycle lanes' ways straight on"] = len(cyc_pairs)
    numbers_j["connectors"] = len(pairs)
    both = pairs + joins

    stops_at = dict(M) if by_area else stop_lines(R, M, P, short)
    m_in = {**M, **stops_at}

    def spans(m_in, m_out):
        """Each lane's span: a driving lane ends where its direction's lanes do before their junction (the stop line
        or crossing where known, else the mouth) and starts at its edge's mouth; any other lane keeps to the mouths."""
        out = {}
        for ln, e in enumerate(L["edge"]):
            far = None if not L["dir"][ln] or KINDS[L["kind"][ln]] not in DRIVEN else (1 if L["dir"][ln] > 0 else 0)
            b0, b1 = ((m_in if far == end else m_out).get((e, end), 0.0) for end in (0, 1))
            out[ln] = (b0, max(b0, E["length"][e] / 1000 - b1))
        return out
    # (each path's room: the lanes' ends moved back once more where a turn or a shift across needs it)
    m_in, M2, moved = give_room(both, ends, shape(both, ends, L, P, frames, spans(m_in, M)), L, m_in, M, R, ring, stops_at, fork_ends,
                                joins_from=len(pairs))
    moved["approaches ending at their stop line or crossing"] = len(stops_at)
    if by_area:
        moved["areas"] = area_counts
    # (a lane coming onto a track ends clear of a tram's body)
    m_in, merging = clear_of_track(L, P, frames, spans(m_in, M2), m_in, track, levels, ring)
    moved["lanes coming onto a track at an angle, ended clear of a tram's body"] = len(merging)
    span = spans(m_in, M2)
    L["from"] = [int(round(span[ln][0] * 100)) for ln in range(len(L["edge"]))]
    L["to"] = [int(round(span[ln][1] * 100)) for ln in range(len(L["edge"]))]
    span = {ln: (L["from"][ln] / 100, L["to"][ln] / 100) for ln in range(len(L["edge"]))}
    shapes = shape(both, ends, L, P, frames, span)
    # (the way back once more, by the headings at the lanes' ends as they now are: on a bent edge they are not the
    # mouths'; left out where its approach has another path)
    def is_back(c):
        return shapes[c] is not None and abs(turn(shapes[c][1], shapes[c][3])) > BACK
    onward = {(L["edge"][pairs[c][0]], ends[c][0]) for c in range(len(pairs)) if not is_back(c)}
    drop = {c for c in range(len(pairs)) if is_back(c) and (L["edge"][pairs[c][0]], ends[c][0]) in onward}
    if drop:
        keep = [c for c in range(len(both)) if c not in drop]
        pairs = [pairs[c] for c in keep if c < len(pairs)]
        both, ends, shapes = [both[c] for c in keep], [ends[c] for c in keep], [shapes[c] for c in keep]
        numbers_j["ways back left out"] = numbers_j.get("ways back left out", 0) + len(drop)
        numbers_j["connectors"] = len(pairs)
    handles, lines, how, tight, long, wide, near_line, parts = [], [], [Counter(), Counter()], 0, 0, 0, 0, []
    rightmost = {v[-1] for v in into.values() if v}
    for c, sh in enumerate(shapes):
        which = how[c >= len(pairs)]
        if sh is None:
            handles.append([0, 0, 0, 0, ends[c][0] + 2 * ends[c][1]])
            lines.append(None)
            which["no line"] += 1
            continue
        p0, t0_, p1, t1 = sh
        k0, k1, kind = curve(p0, t0_, p1, t1)
        which[kind] += 1
        car = c < len(pairs) and KINDS[L["kind"][pairs[c][0]]] in DRIVEN   # (the counts are the cars' paths')
        if kind == "arc" and car:
            ang = turn(t0_, t1)
            # (a sharp turn, but for the turn right from the right lane: the kerb's own corner)
            tight += min(k0, k1) / (4 / 3 * math.tan(abs(ang) / 4)) < R_TURN - 0.5 and not (ang < 0 and pairs[c][0] in rightmost)
        if kind == "shift" and car:
            # (off its line: across the two lanes' mean heading, which a street's own bend does not move)
            tm = (t0_ + t1) / (np.hypot(*(t0_ + t1)) or 1)
            across = abs(float((p1 - p0)[0] * tm[1] - (p1 - p0)[1] * tm[0]))
            wide += across > WIDE
            near_line += across > NEAR_LINE
        parts.append((c, p0, t0_, p1, t1, k0, k1, kind))
        handles.append(None)
        lines.append(bezier(p0, t0_, p1, t1, k0, k1) if kind != "none" else None)
        long += car and float(np.hypot(*(p1 - p0))) > LONG
    # (each path fitted in its junction: off the kerbs and islands, off the other lanes' strips; `fit`)
    lane_lines = {ln: drive_line(L, ln, P, frames, *span[ln]) for ln in range(len(L["edge"]))}
    st = strips(L, lane_lines, E.get("level"))
    own = [(a, b) for a, b in both]
    judged = None
    if surface is not None:
        ends_ = np.array([q for _, p0, _, p1, _, _, _, _ in parts for q in (p0, p1)]).reshape(-1, 2)
        if len(ends_):
            cells = surface.at(ends_[:, 0], ends_[:, 1])
            sq = np.asarray([(int(i), int(j)) in surface.sq for i, j in zip(np.floor(ends_[:, 0] / surface.cell), np.floor(ends_[:, 1] / surface.cell))], dtype=bool)
            on = (sq & ((cells & 1) > 0)).reshape(-1, 2).all(axis=1)
            judged = {pt[0]: bool(o) for pt, o in zip(parts, on)}
    start = time.perf_counter()
    scaled, first, kept = fit(parts, lines, own, L, st, surface, track, judged)
    fitted = time.perf_counter()
    lefts = apart([pt for pt in parts if pt[0] < len(pairs)], lines, scaled, kept, own, L, st, surface, track)
    separated = time.perf_counter()
    knots, u_counts = u_turns([pt for pt in parts if pt[0] < len(pairs)], lines, own, L, st, surface, track)
    turned = time.perf_counter()
    fitted_parts = [(*pt[:5], *(k * s for k, s in zip(pt[5:7], scaled.get(pt[0], (1.0, 1.0)))), pt[7])
                    for pt in parts if pt[0] < len(pairs) and pt[0] not in knots and KINDS[L["kind"][pairs[pt[0]][0]]] in DRIVEN]
    rounds, round_counts = ways_round(fitted_parts, lines, own, L, st, surface, track, judged, ways, structures)
    lefts.update(lefts_now([pt for pt in parts if pt[0] < len(pairs)], lines))
    # (the faults left are counted of the curve kept, led round or not)
    for c, nm in zip(rounds, faults([evened(lines[c], N_FIT) for c in rounds], [own[c] for c in rounds], L, st, surface, track)[1]):
        kept.pop(c, None)
        if nm:
            kept[c] = nm
    knots.update(rounds)
    log(f"junction paths led round the kerbs in {time.perf_counter() - turned:.1f} s")
    log(f"junction paths fitted in {fitted - start:.1f} s, left turns separated in {separated - fitted:.1f} s, "
        f"U-turns in {turned - separated:.1f} s")
    for c, p0, t0_, p1, t1, k0, k1, kind in parts:
        k0, k1 = k0 * scaled.get(c, (1.0, 1.0))[0], k1 * scaled.get(c, (1.0, 1.0))[1]
        handles[c] = [*path_handles((c, p0, t0_, p1, t1, k0, k1, kind)), ends[c][0] + 2 * ends[c][1]]
        if c in knots:
            handles[c][:4] = knot_handles(knots[c])
    numbers = {"lanes": {"road edges with a lane": len(P), "lanes": len(L["edge"]), "by kind": dict(kinds),
                         "km by kind": {k: round(v, 1) for k, v in km.items()},
                         "lanes with an offset a station (the others one figure)": sum(isinstance(o, list) for o in L["off"]),
                         "lane stations on the rails put on the track's line": on_track,
                         "driving lanes used both ways": sum(1 for ln in range(len(L["edge"])) if L["dir"][ln] == 0 and KINDS[L["kind"][ln]] in DRIVEN),
                         "edge directions by driving lanes at their far end": dict(sorted(per.items())),
                         "edges inside a junction, with no lane": len(short),
                         "edge ends cut back to their junction's mouth": len(M2),
                         "m cut back, median and 90th percentile": [round(float(np.percentile(list(M2.values()), q)), 1) for q in (50, 90)] if M2 else []}}
    numbers["junctions"] = {**numbers_j, **moved, "paths by their curve": dict(how[0]), "joins by their curve": dict(how[1]),
                            "sharp turns (under the turn's radius, not a turn right from the right lane)": tight,
                            f"ways straight on moving over {WIDE} m across": wide,
                            f"ways straight on moving over {NEAR_LINE} m across": near_line,
                            f"paths over {LONG:.0f} m from end to end": long,
                            "opposite left turns": lefts,
                            "ways back round an island": u_counts,
                            "paths led round a kerb or an island": round_counts}
    # (the plan's check of step 4: the paths on a fault, of those whose two ends lie on the survey's road where the
    # surface is read, the build's curves and those kept)
    seen = [c for c in range(len(pairs)) if judged is None or judged.get(c, False)]
    numbers["junctions"]["paths fitted in their junction"] = {
        "paths with both ends on the survey's road": len(seen) if judged is not None else None,
        "on a fault, by the first curve": sum(bool(set(first.get(c, ())) & set(FAULTS)) for c in seen),
        "on a fault, by the curve kept": sum(bool(set(kept.get(c, ())) & set(FAULTS)) for c in seen),
        "by the fault, first": dict(sorted(Counter(n for c in seen for n in first.get(c, ())).items())),
        "by the fault, kept": dict(sorted(Counter(n for c in seen for n in kept.get(c, ())).items())),
        "curves kept with other handles": sum(c < len(pairs) for c in scaled),
        "joins kept with other handles": sum(c >= len(pairs) for c in scaled)}
    if by_area and surface is not None and routes is not None:
        drawn = list(lines[:len(pairs)])
        for pt in parts:
            if pt[0] < len(pairs) and drawn[pt[0]] is not None and pt[7] != "none":
                drawn[pt[0]] = as_written(np.asarray(pt[1], float), np.asarray(pt[3], float), handles[pt[0]], knots.get(pt[0]))
        numbers["junction paths held to the survey"] = held_to_survey(found, R, L, pairs, ends, drawn, surface, track, platforms, routes, structures, G)[0]
    lap("junctions")
    leads = defaultdict(set)
    for (a, b), (_, at_b) in zip(both, ends):
        leads[a].add((L["edge"][b], -1 if at_b else 1))
    numbers["lights"], lane_group, groups_, stops, unlit = lights(R, H, J, into, head, leads)
    lap("lights")
    iv, numbers["track"], track = on_rails(G, L, P, frames, track, levels)
    if ways is not None:
        # (what is left against the trams: a carriageway a track swings across, each a place a car gives way at)
        ag = [r for r in iv if L["dir"][r[0]] and ways.get(r[3]) and (1 if (r[5] >= r[4]) == (L["dir"][r[0]] > 0) else -1) not in ways[r[3]]]
        numbers["track"]["intervals against the track's trams"] = len(ag)
        numbers["track"]["lane km against the track's trams"] = round(sum(r[2] - r[1] for r in ag) / 1e5, 2)
        numbers["track"]["intervals on a track no route runs"] = sum(1 for r in iv if not ways.get(r[3]))
        numbers["track"].update(rail_counts)
    # (the stretches on the rails inside the lane's span; the mouth's part is the paths', `over`)
    iv = [[ln, max(a, L["from"][ln]), min(b, L["to"][ln]), *rest] for ln, a, b, *rest in iv if min(b, L["to"][ln]) > max(a, L["from"][ln])]
    lap("rails")
    cross, numbers["crossings"] = crossed(R, L, P, frames)
    over = over_track(lines, track)
    numbers["track"]["connectors and joins over a track"] = len({c for c, _, _ in over})
    lap("crossings")
    numbers["lanes-realistic"] = realistic({**R, "station": C["station"]}, L, P, frames, surface, platforms)
    lap("realistic")
    gi = {g: i for i, g in enumerate(sorted(set(lane_group.values())))}
    n = len(pairs)
    local = local or {}
    only_local = [[ln, local[e]] for ln, e in enumerate(L["edge"]) if e in local and KINDS[L["kind"][ln]] in DRIVEN]
    numbers["lanes"]["driving lanes for their own places only, by why"] = dict(sorted(Counter(w for _, w in only_local).items()))
    doc = {"format": 1, "roads": R["build"], "carriageway": C.get("roads"), "station": C["station"], "kinds": list(KINDS),
           "lanes": {"edge": L["edge"], "dir": L["dir"], "i": L["i"], "kind": L["kind"], "off": L["off"], "w": L["w"],
                     "from": L["from"], "to": L["to"], "smooth": list(SMOOTH),
                     "on": {str(ln): v for ln, v in enumerate(L["on"]) if v}, "taxi": [ln for ln, v in enumerate(L["taxi"]) if v]},
           "connectors": {"a": [a for a, _ in pairs], "b": [b for _, b in pairs], "c": [v for h in handles[:n] for v in h],
                          "k": [[c] + [int(round(v * f)) for q, i_, o_ in kn[1:-1] for v, f in ((q[0], 100), (q[1], 100), (i_[0], 10), (i_[1], 10), (o_[0], 10), (o_[1], 10))]
                                for c, kn in sorted(knots.items())]},
           "joins": {"a": [a for a, _ in joins], "b": [b for _, b in joins], "c": [v for h in handles[n:] for v in h]},
           "groups": sorted(gi), "group": [[ln, gi[g]] for ln, g in sorted(lane_group.items())],
           "stops": [[ln, mm] for ln, mm in sorted(stops.items())], "unlit": [[ln, why] for ln, why in sorted(unlit.items())],
           "local": only_local,
           "rails": iv, "crossings": cross, "over": over}
    on = sorted(e for e in set(L["edge"]) if e in laid_of)
    doc["laid"] = {"edge": on, "p": [laid_of[e] for e in on]}
    numbers["lanes"]["road edges laid on their street's line"] = len(on)
    doc["build"] = build_id(doc)
    numbers["seconds"] = T
    return doc, numbers


def build_id(doc):
    """The CRC-32 of the file's lanes, connectors and joins, as 8 hex digits (as tools/track_graph.py names its graph)."""
    body = json.dumps({k: doc[k] for k in ("lanes", "connectors", "joins", "laid") if k in doc}, sort_keys=True, separators=(",", ":"))
    return f"{zlib.crc32(body.encode('utf-8')):08x}"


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
    ap.add_argument("--areas", action="store_true", help="the junctions as areas with arms (tools/junction_areas.py; the pilot of #1188's plan)")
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
    doc, numbers = build(C, R, H, J, G, turn_tags(R["edges"]), carriageway.Surface(), load("city.platforms.json"),
                         ring=ring_edges(R["edges"]), by_area=a.areas, bans=turn_bans(), local=local_edges(R),
                         routes=load("city.routes.json"), structures=load("city.structures.json"))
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
