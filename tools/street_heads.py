# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car and walkers' heads where they stand, and every head's controller (#1035 step 2, for #33): what
tools/city_heads.py adds to the tram heads in data/city.heads.json.

**A controller** (`ctl`, #33's note of 2026-12-06): one id for every tram, car and walkers' head of a junction, a place:
`j{node}`, the lowest OSM node of the road junction (data/city.roads.json `junctions`, #16); `c{crossing}`, a signalled
crossing of its own (a tram's level crossing, a footway's crossing of a road or track away from any signalled
junction), by the crossing's key; `p{edge}:{mm}`, the tram placement's junction middle where no road or footway meets.
A junction is signalled where an approach's stop line is OSM's traffic signals, or a tram head guards it. Controllers
that a segment of two walks joined crosses (two carriageways, each its junction's) are one, the walk's own (joined_ctls,
tools/city_heads.py).

**Car heads:** one per approach into a signalled junction a car or bus may drive (#16's `approaches`; a service road's or
living street's only where OSM maps its signal or a zebra there, MAPPED_ONLY), keyed by the
approach's OSM way, the way it runs along it and the OSM node it enters the junction by (`car@{way}{+|-}>{node}`): its stop line `stop` [edge, mm,
dir] on the road graph (the approach's stop place, street_graph.approaches: OSM's signal, else ZEBRA_CLEAR before the zebra,
on its edge or back along the street, else the junction's edge; `stopSrc` osm, zebra or edge; `fact` where the
maintainer placed it, the street's edge nearest within STOP_FACT_REACH m; `survey` where it stood in the junction's mouth
with the survey's signal before it and went back to it, `stopWas` what it was: to_signals; `app` [edge, dir] the approach
where the stop line lies on another edge), its lanes, the exits its movements lead to (`exits` [[edge, dir]], the junction's
edges out, until #556's lanes turn them), and its pole: the archive survey's signal point on the kerb's side nearest
the spot CAR_AHEAD m past the stop line and CAR_KERB m beyond the carriageway's edge (its lanes that way LANE m each;
a one-way street's half), within CAR_REACH m of it, else that spot.

**Walkers' heads:** two per segment of a walk across a street, one at each end facing across (the maintainer,
2026-12-07: a crossing over a street with tracks is parts, each way and the tracks, each with heads at both ends). A
walk is the signalled crossings of a footway over a road or a track (#16's `crossings`, control signals) whose ends
meet (walks); a crossing's ends are where the footway graph's own ways through it run out across what it crosses
(their far node within END_MAX m, else END_AT m on; one found is mirrored). Its segments (walk_segments): the runs of
the survey's areas a walker crosses along it (road, parking, tram, rail, cycle), parted where a waiting place (an
island, a median, a sidewalk) is WAIT m deep or more, within the walk's ends; a crossing no run covers spans its
road's lanes or TRACK_HALF m either side of its track. Keyed `walk@{crossing keys joined by +}>{0|1}` (`{walk}~{n}`
for a run no crossing is mapped on), end 0 toward the first crossing's end 0; its pole the survey's signal point within
WALK_REACH m of the end, else BACK m past the end on the walk's line, onto the sidewalk or island. Both ends are one signal group. `button` where OSM tags a crossing of it
`button_operated=yes`.

**A head's class** (`cls`) says how its place was decided, for the review set by rule and sample: car `survey` (a
survey point at the spot), `spot`, `edge` (no stop line or zebra mapped: the junction's edge), `inner` (its street
runs from another signalled junction under INNER m: a compound junction's inner link); walkers `survey` (a survey
point at the end), `end` (the end where the survey's areas part the walk), `lanes` (the end from the road's lanes or
the track's span); a crossing with no end found gets no head and is counted.
"""
import math
from collections import defaultdict

import numpy as np
import shapely

import ties

LANE = 3.25        # m a lane, where OSM gives the lanes (one each way where it does not)
# (measured 2026-12-06 on the 1,489 car stop lines OSM maps as traffic signals: the survey's nearest signal point on
# the right stands a median 4.6 m past the stop line (q25-q75 2.7-6.0) and 2.1 m beyond the carriageway's edge
# (1.2-3.3), for the 918 with one within 15 m along; a point within CAR_REACH m of that spot for 656 of them)
CAR_AHEAD = 4.6    # m past the stop line a car head's pole is expected
CAR_KERB = 2.1     # m beyond the carriageway's edge
CAR_REACH = 4.0    # m from that spot the survey's signal point is looked for
WALK_REACH = 2.5   # m from a crossing's end
END_MAX = 20.0     # m: a crossing way this long or shorter ends at its far node
END_AT = 8.0       # m on along a longer one
ACROSS = 0.7       # |cos|: a footway leaving the crossing's node this far from in line with what it crosses runs across
AT_BEND = 0.005    # m: before and after a crossing's node on what it crosses: across either way there is across (#1618)
# a walk across a street in segments (#1035, the maintainer 2026-12-07: a crossing over a street with tracks is parts,
# one each way and the tracks, each with its heads at both ends)
CROSSED = ("road", "parking", "tram", "rail", "cycle")    # the survey's surfaces a walker crosses (data/city.dtm.json)
WAITED = ("island", "median", "sidewalk", "platform", "paved", "green")    # and those a walker waits on
WAIT = 1.0         # m along the walk: a waiting place this deep or deeper parts it
TRACK_HALF = 1.6   # m either side of a track's crossing a walker crosses where the survey has no area
WALK_JOIN = 2.0    # m: two crossings' ends this near, or an end on the other's node, are one walk
SAME_SEG = 1.5     # m: two walks' segments with both ends this near are one (joined_walks)
SEG_MIN = 1.5      # m: a run of crossed survey area shorter than this, with no crossing mapped on it, is no segment
BEYOND = 12.0      # m past the walk's ends a run it crosses may go on to its edge
BACK = {"survey": 1.0, "lanes": 2.0}    # m past a segment's end, on the walk's line, its head stands with no survey
# point near: on the survey's area 1.0 (the maintainer's 20 heads 0.87 m median, the survey's own points 1.0 m), past the
# lanes' guess at the kerb 2.0 (their 20 heads 2.26 m: parking and the gutter lie outside the lanes); half the waiting
# area's depth at most between two segments of one walk (2026-12-07, #1035)
# road classes that get a car head only where OSM maps their signal or a zebra before the junction: driveways, parking
# aisles and park ways meeting a signalled junction's node had nothing mapped (3 of 10 junction's-edge approaches
# sampled on the orthophoto), a bus road with its painted line before the zebra had (#1035, 2026-12-07)
MAPPED_ONLY = {"service", "living_street"}
INNER = 40.0    # m: an approach whose street runs from another signalled junction shorter than this is a compound
#                junction's inner link (a tram reservation's or a median's crossing: 582 car heads, #1035, 2026-12-07):
#                no head there (city_heads.py), the maintainer's cards 10 of 10 none, one with OSM's signal mapped
ARM = 8.0    # m from its pole a head hangs on a signal arm over the lane: the maintainer's arm heads stood 2.1-7.3 m
#              from the survey's point on 14 cards (#1035, 2026-12-07)
# a car's stop line set too far on, in the junction's mouth, goes back to the survey's signal before it (`to_signals`, #1035)
LINE_MOUTH = 16.5    # m before its junction's node at most such a line stands (street_graph.EDGE_AT's 13 and 16 m)
LINE_BACK = 20.0     # m along its street before it the signal is looked for (of 21 read on the orthophoto at most 16.4)
LINE_OUT = (1.0, 10.5)    # m right of its street's line that signal stands (tools/signal_carriers.py CAR_FAR)
LINE_AHEAD = 10.0    # m past a line a signal is its own head: the line stays (signal_carriers.AHEAD)
LINE_GROUP = 5.0     # m: signals this near one another are one place, its first the line's (either side of a zebra)
LINE_ROOM = 1.5      # m from its street's start a line stands at least (street_graph.CLEAR)
TRACK_CLEAR = 1.6    # m from every track's centreline a signal's pole stands at least (signal_carriers.TRACK_CLEAR)
STOP_FACT_REACH = 10.0    # m from the street's line a stop line the maintainer placed is taken onto it
CTL_REACH = 40.0   # m along its road from a signalled junction's node: a signalled crossing is that junction's


def flat_pts(v):
    """Flat mm points, each after the first as the difference from the one before (#16): [(x, y)] m."""
    out, x, y = [], 0, 0
    for i in range(0, len(v), 2):
        x, y = (v[i], v[i + 1]) if i == 0 else (x + v[i], y + v[i + 1])
        out.append((x / 1000.0, y / 1000.0))
    return out


class Graph:
    """A street graph's file (data/city.roads.json, data/city.footways.json) as lists: nodes (id, xy m, n), edges (a, b,
    way, length m, pts m and the attributes)."""

    def __init__(self, doc):
        N, E = doc["nodes"], doc["edges"]
        self.ids = N["id"]
        self.xy = [(N["xy"][2 * i] / 1000.0, N["xy"][2 * i + 1] / 1000.0) for i in range(len(N["id"]))]
        self.n = N["n"]
        self.edges = []
        for k in range(len(E["a"])):
            e = {key: E[key][k] for key in E if key not in ("xy", "length")}
            e["pts"] = flat_pts(E["xy"][k])
            e["length"] = E["length"][k] / 1000.0
            self.edges.append(e)
        self.at = defaultdict(list)    # node: [edge index]
        for k, e in enumerate(self.edges):
            self.at[e["a"]].append(k)
            self.at[e["b"]].append(k)

    def point(self, k, m):
        """(x, y, hx, hy) at m along edge k from its `a`."""
        P = self.edges[k]["pts"]
        acc = 0.0
        for i in range(len(P) - 1):
            L = math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1])
            if acc + L >= m or i == len(P) - 2:
                t = 0.0 if L < 1e-9 else max(0.0, min(1.0, (m - acc) / L))
                hx, hy = ((P[i + 1][0] - P[i][0]) / L, (P[i + 1][1] - P[i][1]) / L) if L > 1e-9 else (1.0, 0.0)
                return P[i][0] + (P[i + 1][0] - P[i][0]) * t, P[i][1] + (P[i + 1][1] - P[i][1]) * t, hx, hy
            acc += L
        return P[-1][0], P[-1][1], 1.0, 0.0

    def leaving(self, k, node):
        """(x, y) a few metres along edge k away from `node` (one of its ends), and the edge's far node."""
        e = self.edges[k]
        if e["a"] == node:
            return self.point(k, min(3.0, e["length"]))[:2], e["b"]
        return self.point(k, max(0.0, e["length"] - 3.0))[:2], e["a"]


def crossing_key(c):
    """A crossing's stable key (#33's note, 5): its kind's letter (`l` a road over the track, `t` a footway over it, `r`
    a footway over a road) and its OSM node; with none, its track place (`l@{edge}:{mm}`). One OSM node is one
    crossing of its kind: #16 records one where it lies on several track edges (on 2-4 of them at 177 nodes, where
    the edges meet), and a footway's node over both a road and a track is two (100)."""
    k = c["kind"][0]
    if c.get("id"):
        return f"{k}{c['id']}"
    if c.get("track"):
        return f"{k}@{c['track'][0]}:{c['track'][1]}"
    return f"{k}@{c['xy'][0]}:{c['xy'][1]}"


def junction_ctl(R, junctions):
    """{junction index: its controller id, `j` and its lowest OSM node}."""
    out = {}
    for j, v in enumerate(junctions):
        ids = [R.ids[i] for i in v if R.ids[i]]
        out[j] = f"j{min(ids)}" if ids else f"j{v[0]}"
    return out


def survey_near(tree, P, x, y, reach, right=None):
    """The survey's point nearest (x, y) within `reach` m: (index, [x, y]) or None. `right` (x0, y0, hx, hy): only a
    point to the right of that line."""
    if tree is None:
        return None
    best = None
    for i in tree.query(shapely.Point(x, y), predicate="dwithin", distance=reach).tolist():
        if right:
            x0, y0, hx, hy = right
            if (P[i][0] - x0) * hy - (P[i][1] - y0) * hx <= 0.5:
                continue
        d = math.hypot(P[i][0] - x, P[i][1] - y)
        if best is None or d < best[0]:
            best = (d, i)
    return (best[1], [round(float(P[best[1]][0]), 2), round(float(P[best[1]][1]), 2)]) if best else None


def kerb_out(e, d):
    """m from the road's line to its carriageway's edge on the right of a car running way `d` along edge `e`."""
    fwd, back = (e.get("lanes") or [0, 0])
    if e.get("oneway"):
        return max(1, fwd + back) * LANE / 2
    return max(1, fwd if d > 0 else back) * LANE


def car_heads(R, junctions, of, approaches, signalled, ctl, S, tree):
    """The car heads: one per approach into a signalled junction a car or bus may drive (a SIGNAL_MAPPED_ONLY road's only
    where OSM maps its signal or a zebra before the junction)."""
    import street_graph as sg
    out = []
    for a in approaches:
        j = a["junction"]
        if j not in signalled:
            continue
        e = R.edges[a["edge"]]
        if not (e.get("car") or e.get("psv")):
            continue
        if sg.CLASSES[e["cls"]] in MAPPED_ONLY and a["src"] not in ("osm", "zebra"):
            continue
        d = a["dir"]
        node = e["b"] if d > 0 else e["a"]
        m = a["stop"] / 1000.0
        q, dq = a.get("stopEdge") or (a["edge"], d)    # (the stop line back along the street, before this edge)
        x, y, hx, hy = R.point(q, m)
        hx, hy = hx * dq, hy * dq
        out_m = kerb_out(R.edges[q], dq) + CAR_KERB
        sx, sy = x + hx * CAR_AHEAD + hy * out_m, y + hy * CAR_AHEAD - hx * out_m
        got = survey_near(tree, S, sx, sy, CAR_REACH, (x, y, hx, hy))
        chain = sg.street_back(R, R.at, of, a["edge"], d, reach=INNER)
        q0, dq0, acc0 = chain[-1]
        s0 = R.edges[q0]["a"] if dq0 > 0 else R.edges[q0]["b"]
        inner = (not a.get("inner") and of[s0] >= 0 and of[s0] in signalled
                 and acc0 + R.edges[q0]["length"] < INNER)    # (not the maintainer's stop line inside one junction)
        cls = "inner" if inner else "edge" if a["src"] in ("edge", "node") else ("survey" if got else "spot")
        pole = got[1] if got else [round(sx, 2), round(sy, 2)]
        exits = []
        group = set(junctions[j])
        for k in {k for i in group for k in R.at[i]}:
            f = R.edges[k]
            if f["a"] in group and f["b"] in group:
                continue
            if f["a"] in group and f.get("oneway", 0) in (0, 1) and k != a["edge"]:
                exits.append([k, 1])
            if f["b"] in group and f.get("oneway", 0) in (0, -1) and k != a["edge"]:
                exits.append([k, -1])
        hid = f"car@{e['way']}{'+' if d > 0 else '-'}>{R.ids[node] or node}"
        out.append({"id": hid, "kind": "car", "ctl": ctl[j], "group": hid, "stop": [q, a["stop"], dq],
                    "stopSrc": a["src"], "lanes": a.get("lanes") or 0, "exits": sorted(exits), "cls": cls,
                    "pole": pole, "poleSrc": "survey" if got else "rule",
                    **({"poleId": int(got[0])} if got else {}), "_at": (x, y, hx, hy), "_app": (a["edge"], d), "_osm": a.get("kind")})
    return out


def to_signals(R, of, cars, S, net=None, keep=(), walked=()):
    """The car heads whose stop line stands in the junction's mouth (LINE_MOUTH m before its node at most) with no signal of
    the survey's at its spot nor on the right within LINE_AHEAD m past it, but one up to LINE_BACK m before it along the
    approach's own street: the line goes CAR_AHEAD m before that signal, its pole onto it (`stopSrc` survey; `stopWas` the
    source it had). Not onto a signal another car head stands on, nor past the street's start, where the road graph
    parts the street at another junction's node. `keep`: the heads whose line the maintainer placed. `walked`: the poles
    [(x, y)] the walkers' heads stand on. A car head may share one, but where OSM maps no signal on the approach (`kind`
    none) such a pole is no sign of one: car@1343045353+>1826343255 is the road out of its junction, the pole its slip
    road's walkers'. A tram head's pole is: a bus lane on the track has the tram's signal (car@1333010641+>11299877819).
    [(id, m moved)]."""
    import street_graph as sg
    pts = shapely.points(np.asarray(S, float).reshape(-1, 2))
    clear = np.ones(len(pts), bool)
    if net is not None and len(pts):
        i, e = net.tree.query_nearest(pts, all_matches=False)
        clear[i] = shapely.distance(pts[i], np.asarray(net.lines, dtype=object)[e]) >= TRACK_CLEAR
    tree = shapely.STRtree(pts) if len(pts) else None
    taken, moved = {h["poleId"] for h in cars if "poleId" in h}, []
    shared = {(round(float(x), 2), round(float(y), 2)) for x, y in walked}
    shared = {i for i, q in enumerate(S) if (round(float(q[0]), 2), round(float(q[1]), 2)) in shared}
    for h in cars if tree is not None else ():
        if "poleId" in h or h["cls"] == "inner" or h["id"] in keep:
            continue
        P, ends, s = [], [], 0.0    # (the street the way it is driven, [(edge, dir, its start, its end)] along it)
        for q, dq, _ in reversed(sg.street_back(R, R.at, of, *h["_app"], reach=80.0)):
            e = R.edges[q]
            P.extend(e["pts"][::dq][1:] if P else e["pts"][::dq])
            ends.append((q, dq, s, s + e["length"]))
            s += e["length"]
        line, (q0, mm, d0) = shapely.LineString(P), h["stop"]
        a, b = next((a, b) for q, dq, a, b in ends if (q, dq) == (q0, d0))
        at = a + mm / 1000.0 if d0 > 0 else b - mm / 1000.0
        if s - at > LINE_MOUTH:
            continue
        near = []
        for i in tree.query(shapely.Point(h["_at"][:2]), predicate="dwithin", distance=LINE_BACK + LINE_OUT[1]).tolist():
            v = line.project(pts[i])
            c, u, w = line.interpolate(v), line.interpolate(max(0.0, v - 0.5)), line.interpolate(min(line.length, v + 0.5))
            n = math.dist((u.x, u.y), (w.x, w.y)) or 1.0
            right = ((S[i][0] - c.x) * (w.y - u.y) - (S[i][1] - c.y) * (w.x - u.x)) / n
            if clear[i] and LINE_OUT[0] <= right <= LINE_OUT[1] and abs(c.distance(pts[i]) - right) < 0.5:
                near.append((v, i))
        if any(at < v <= at + LINE_AHEAD for v, _ in near):
            continue
        used = taken | shared if h["_osm"] == "none" else taken
        back = sorted((v, i) for v, i in near if at - LINE_BACK <= v <= at and i not in used)
        first = next(((v, i) for v, i in back if back[-1][0] - v <= LINE_GROUP), None)
        if first is None or first[0] - CAR_AHEAD < LINE_ROOM:
            continue
        to = first[0] - CAR_AHEAD
        q, dq, a, b = next(z for z in ends if z[2] <= to <= z[3])
        h["stop"] = [q, round((to - a if dq > 0 else b - to) * 1000), dq]
        x, y, hx, hy = R.point(q, h["stop"][1] / 1000.0)
        h.update(stopWas=h["stopSrc"], stopSrc="survey", pole=[round(float(v), 2) for v in S[first[1]]], poleSrc="survey",
                 poleId=first[1], cls="survey", _at=(x, y, hx * dq, hy * dq))
        taken.add(first[1])
        moved.append((h["id"], round(at - to, 1)))
    return moved


def stop_on(R, of, edge, d, xy, reach=STOP_FACT_REACH):
    """[edge, mm, dir] of the approach (`edge` run way `d`)'s street nearest `xy` (a stop line the maintainer placed),
    back from the junction through the street's own nodes (street_graph.street_back), or None beyond `reach` m."""
    import street_graph as sg
    best = None
    for q, dq, _ in sg.street_back(R, R.at, of, edge, d, reach=80.0):
        e = R.edges[q]
        m = sg.along(e, xy)
        p = sg.point_at(e, m)
        dist = math.hypot(p[0] - xy[0], p[1] - xy[1])
        if dist <= reach and (best is None or dist < best[0]):
            best = (dist, [q, round(m * 1000), dq])
    return best[1] if best else None


def crossing_ends(F, R, c, net=None):
    """The ends of signalled crossing `c` on the footway graph: [(x, y)] (0, 1 or 2), and whether one was mirrored."""
    fk = c.get("foot")
    if fk is None:
        return [], False
    cx, cy = F.xy[fk]
    # (the crossing's node is a point of the street's line: where that bends there, 1 mm would say whose direction holds)
    if c["kind"] == "road" and isinstance(c.get("road"), list):
        k, m = c["road"][0], c["road"][1] / 1000.0
        ways = [R.point(k, max(0.0, m + d))[2:] for d in (-AT_BEND, AT_BEND)]
    elif c.get("track") and net is not None:
        k, m = c["track"][0], c["track"][1] / 1000.0
        ways = [net.heading(k, max(0.0, m + d)) for d in (-AT_BEND, AT_BEND)]
    else:
        return [], False
    cand = []
    for k in F.at[fk]:
        e = F.edges[k]
        if e.get("on") != 0:
            continue
        (px, py), far = F.leaving(k, fk)
        ux, uy = px - cx, py - cy
        n = math.hypot(ux, uy)
        if n < 1e-6 or min(abs(ux * lx + uy * ly) for lx, ly in ways) / n > ACROSS:
            continue
        L = e["length"]
        end = F.xy[far] if L <= END_MAX else F.point(k, END_AT if e["a"] == fk else L - END_AT)[:2]
        cand.append(((ux / n, uy / n), end))
    if not cand:
        return [], False
    best = None
    for i in range(len(cand)):
        for j in range(i + 1, len(cand)):
            dot = cand[i][0][0] * cand[j][0][0] + cand[i][0][1] * cand[j][0][1]
            if dot < -0.5 and (best is None or dot < best[0]):
                best = (dot, cand[i][1], cand[j][1])
    if best:
        return [best[1], best[2]], False
    (u, end) = cand[0]
    return [end, (2 * cx - end[0], 2 * cy - end[1])], True


def survey_areas(dtm):
    """The survey's areas at the street's level (data/city.dtm.json `areas`) a walk across a street meets: [(class,
    polygon)] and their STRtree; the crossed ones (CROSSED) and the waiting ones."""
    out = []
    for a in dtm.get("areas", ()):
        if a.get("l") != 0 or a["c"] not in CROSSED + WAITED:
            continue
        try:
            p = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or ()])
        except (ValueError, TypeError):
            continue
        out.append((a["c"], p if p.is_valid else shapely.make_valid(p)))
    return out, (ties.STRtree([p for _, p in out]) if out else None)


def walks(F, recs):
    """The signalled crossings `recs` [(key, crossing, ends)] joined into walks across a street: two whose ends meet
    within WALK_JOIN m, or one's end on the other's node (a carriageway's crossing ending at the track's): [[index]]."""
    up = list(range(len(recs)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    P, owner = [], []
    for i, (_, c, ends) in enumerate(recs):
        for q in list(ends) + [F.xy[c["foot"]]]:
            P.append(q)
            owner.append(i)
    if P:
        tree = ties.STRtree(shapely.points(np.asarray(P, dtype=float).reshape(-1, 2)))
        for k, q in enumerate(P):
            for j in tree.query(shapely.Point(q), predicate="dwithin", distance=WALK_JOIN).tolist():
                a, b = find(owner[k]), find(owner[j])
                if a != b:
                    up[a] = b
    groups = defaultdict(list)
    for i in range(len(recs)):
        groups[find(i)].append(i)
    return sorted((sorted(v, key=lambda i: recs[i][0]) for v in groups.values()), key=lambda v: recs[v[0]][0])


def walk_segments(F, R, recs, areas=None, atree=None):
    """A walk's segments, each crossed without a place to wait: (origin, axis, [(from, to m along the axis, [crossing
    keys], basis)]). The axis runs across the street from the walk's first crossing's end 0 to its end 1. Where the
    survey has the street's areas, a segment is a run of them crossed (CROSSED) parted by a waiting place WAIT m deep or
    more (an island, a median, a sidewalk); a run between the walk's ends with no crossing mapped on it is a segment
    too. A crossing no run covers spans its road's lanes (LANE m each, kerb_out) or TRACK_HALF m either side of its
    track (`basis` lanes)."""
    k0, c0, e0 = recs[0]
    ux, uy = e0[1][0] - e0[0][0], e0[1][1] - e0[0][1]
    n = math.hypot(ux, uy) or 1.0
    ux, uy = ux / n, uy / n
    ox, oy = F.xy[c0["foot"]]

    def s_of(q):
        return (q[0] - ox) * ux + (q[1] - oy) * uy
    lo = min(s_of(q) for _, _, ends in recs for q in ends)
    hi = max(s_of(q) for _, _, ends in recs for q in ends)
    own = []
    for k, c, _ in recs:
        sc = s_of(F.xy[c["foot"]])
        if c["kind"] == "road" and isinstance(c.get("road"), list):
            e = R.edges[c["road"][0]]
            _, _, hx, hy = R.point(c["road"][0], c["road"][1] / 1000.0)
            left = -hy * ux + hx * uy > 0    # (the axis runs to the road's left: its far side the -1 way's lanes)
            a, b = kerb_out(e, 1), kerb_out(e, -1)
            own.append((sc - (a if left else b), sc + (b if left else a), k, sc))
        else:
            own.append((sc - TRACK_HALF, sc + TRACK_HALF, k, sc))
    runs = []
    if atree is not None:
        a0, b0 = min(lo, min(q[0] for q in own)) - BEYOND, max(hi, max(q[1] for q in own)) + BEYOND
        line = shapely.LineString([(ox + ux * a0, oy + uy * a0), (ox + ux * b0, oy + uy * b0)])
        for i in atree.query(line, predicate="intersects").tolist():
            cls, poly = areas[i]
            if cls not in CROSSED:
                continue
            cut = line.intersection(poly)
            for part in getattr(cut, "geoms", [cut]):
                if part.is_empty or part.geom_type != "LineString":
                    continue
                t = sorted(a0 + line.project(shapely.Point(q)) for q in part.coords)
                runs.append([t[0], t[-1]])
    runs.sort()
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] < WAIT:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    home = {}    # (each crossing's run: the one it lies in, else the nearest within 1 m)
    for _, _, k, sc in own:
        d, i = min(((max(a - sc, sc - b, 0.0), i) for i, (a, b) in enumerate(merged)), default=(math.inf, -1))
        if d <= 1.0:
            home[k] = i
    segs = []
    for i, (a, b) in enumerate(merged):
        ks = [k for _, _, k, _ in own if home.get(k) == i]
        if b < lo - 1.0 or a > hi + 1.0:    # (beyond the walk's ends: another street's)
            continue
        # (a run over the walk's end goes on to its edge, the footway's end lying mid-road; one going on further runs
        # along a street, and stops at the walk's end)
        a = a if a >= lo - BEYOND + 1.0 else lo - 1.0
        b = b if b <= hi + BEYOND - 1.0 else hi + 1.0
        if b - a >= SEG_MIN or ks:
            segs.append([a, b, ks, "survey"])
    for a, b, k, sc in sorted(own):
        if any(k in q[2] for q in segs):
            continue
        hit = next((q for q in segs if q[0] - WAIT < b and a < q[1] + WAIT), None)
        if hit:    # (overlapping a run or another crossing's own span: one segment)
            hit[0], hit[1] = min(hit[0], a), max(hit[1], b)
            hit[2].append(k)
        else:
            segs.append([a, b, [k], "lanes"])
    segs.sort()
    return (ox, oy), (ux, uy), [(a, b, ks, basis) for a, b, ks, basis in segs]


def joined_walks(F, R, recs, areas=None, atree=None):
    """The walks (`walks`) with those crossed in one go made one: [(its crossings' recs, walk_segments)], and the heads
    the joined ones had apart, [(id, its end, the other)] (an answer on a head keeps its place). Two walks with a
    segment between the same two kerbs (both ends within SAME_SEG m, either way round) are one walk: two crossing nodes
    on one zebra whose own ends do not meet, a carriageway each. Before, each gave the segment its two heads, on two
    controllers as often as not: 41 pairs of heads in one place, one red and one green (a player's note
    fb-20261219-204238 at Divadlo Na Fidlovačce, #733)."""
    groups, was = walks(F, recs), []
    while True:
        got = [walk_segments(F, R, [recs[i] for i in v], areas, atree) for v in groups]
        ends, owner, names = [], [], []
        for n, ((ox, oy), (ux, uy), segs) in enumerate(got):
            for k, (a, b, ks, _) in enumerate(segs):
                ends.append(((ox + ux * a, oy + uy * a), (ox + ux * b, oy + uy * b)))
                owner.append(n)
                names.append(seg_key(recs[groups[n][0]][0], ks, k))
        if not ends:
            return [], was
        into = list(range(len(groups)))
        tree = ties.STRtree(shapely.points(np.asarray([p for p, _ in ends], float)))
        for i, (p, q) in enumerate(ends):
            for at, to in ((p, q), (q, p)):
                for j in tree.query(shapely.Point(at), predicate="dwithin", distance=SAME_SEG).tolist():
                    if into[owner[j]] != into[owner[i]] and math.dist(to, ends[j][1]) <= SAME_SEG:
                        old, new = sorted((into[owner[i]], into[owner[j]]), reverse=True)
                        into = [new if k == old else k for k in into]
        if len(set(into)) == len(groups):
            return [([recs[i] for i in v], g) for v, g in zip(groups, got)], was
        many = {k for k in into if into.count(k) > 1}
        was += [(f"walk@{names[i]}>{e}", q[e], q[1 - e]) for i, q in enumerate(ends) if into[owner[i]] in many for e in (0, 1)]
        merged = defaultdict(list)
        for n, v in enumerate(groups):
            merged[into[n]] += v
        groups = sorted((sorted(v, key=lambda i: recs[i][0]) for v in merged.values()), key=lambda v: recs[v[0]][0])


def seg_key(first, ks, n):
    """A segment's key: its crossings', else its walk's first crossing's and its number in the walk."""
    return "+".join(ks) if ks else f"{first}~{n}"


def walker_heads(R, F, crossings, of, signalled, ctl, tram_ctl, S, tree, buttons, net=None, areas=None, atree=None):
    """The walkers' heads, two per segment of a walk across a street (walk_segments); and the signalled crossings with
    no end found."""
    recs, none, seen = [], [], set()
    for c in crossings:
        if c.get("control") != "signals" or c["kind"] not in ("road", "tram"):
            continue
        ck = crossing_key(c)
        if ck in seen:    # (one crossing on several track edges: its heads once)
            continue
        seen.add(ck)
        ends, _ = crossing_ends(F, R, c, net)
        if len(ends) == 2:
            recs.append((ck, c, ends))
        else:
            none.append(ck)
    by = {r[0]: r[1] for r in recs}
    out = []
    walked, was = joined_walks(F, R, recs, areas, atree)
    apart = {recs[i][0]: n for n, v in enumerate(walks(F, recs)) for i in v}    # (each crossing's walk before they joined)
    for wrecs, ((ox, oy), (ux, uy), segs) in walked:
        wk = wrecs[0][0]
        for n, (a, b, ks, basis) in enumerate(segs):
            key = seg_key(wk, ks, n)
            own = segment_ctls(R, of, signalled, ctl, tram_ctl, by, ks)
            cc = own[0] if own else f"c{ks[0] if ks else wk}"
            # (a segment of walks joined: the others' controllers are its own, joined_ctls; one walk's segment keeps its
            # first crossing's alone, as before)
            joins = sorted(set(own) - {cc}) if len({apart[k] for k in ks}) > 1 else []
            roads_ = sorted({R.edges[by[k]["road"][0]]["way"] for k in ks
                             if by[k]["kind"] == "road" and isinstance(by[k].get("road"), list)})
            tracks = sorted({by[k]["track"][0] for k in ks if by[k].get("track")})
            moves = {"crossing": ks[0] if ks else wk, "crossings": ks, **({"roads": roads_} if roads_ else {}),
                     **({"tracks": tracks} if tracks else {})}
            pts = [(ox + ux * a, oy + uy * a), (ox + ux * b, oy + uy * b)]
            gaps = (a - segs[n - 1][1] if n else math.inf, segs[n + 1][0] - b if n + 1 < len(segs) else math.inf)
            for k_, (ex, ey) in enumerate(pts):
                fx, fy = pts[1 - k_]
                got = survey_near(tree, S, ex, ey, WALK_REACH)
                back = min(BACK[basis], gaps[k_] / 2) * (-1 if k_ == 0 else 1)
                cls = "survey" if got else ("end" if basis == "survey" else "lanes")
                out.append({"id": f"walk@{key}>{k_}", "kind": "walk", "ctl": cc, "group": f"walk@{key}",
                            "stop": [round(ex, 2), round(ey, 2)], "faces": [round(fx, 2), round(fy, 2)],
                            "moves": moves, "cls": cls, "seg": round(b - a, 2), "basis": basis,
                            "walk": [[round(ox + ux * t, 2), round(oy + uy * t, 2)] for t in (segs[0][0], segs[-1][1])],
                            "pole": got[1] if got else [round(ex + ux * back, 2), round(ey + uy * back, 2)],
                            "poleSrc": "survey" if got else "rule", **({"poleId": int(got[0])} if got else {}),
                            **({"button": True} if any(by[k].get("id") in buttons for k in ks) else {}),
                            "_was": [i for i, p, q in was if i != f"walk@{key}>{k_}"
                                     and math.dist(p, (ex, ey)) <= SAME_SEG and math.dist(q, (fx, fy)) <= SAME_SEG],
                            **({"_joins": joins} if joins else {})})
    return out, none


def segment_ctls(R, of, signalled, ctl, tram_ctl, by, ks):
    """The controllers of a walk segment's crossings `ks`, its own first: a tram head's that guards one (`tram_ctl`), then
    the signalled junction's nearest along the road from each road crossing, in their order; each once."""
    own = [tram_ctl[k] for k in ks if k in tram_ctl]
    for k in ks:
        c = by[k]
        if c["kind"] == "road" and isinstance(c.get("road"), list):
            e = R.edges[c["road"][0]]
            m = c["road"][1] / 1000.0
            j = junction_near(R, of, [(e["a"], m), (e["b"], e["length"] - m)], signalled=signalled)
            if j >= 0 and j in signalled:
                own.append(ctl[j])
    return list(dict.fromkeys(own))


def joined_ctls(walkers):
    """{controller: the one it is part of} for the controllers a segment of walks joined crosses besides its own
    (`_joins`, walker_heads): one zebra across two carriageways under one signal program is one controller's, its own the
    first seen. Before, a walk made of two (joined_walks) took its first crossing's controller and the other kept its
    cars without the walkers they wait for: 10 car groups on green through the walkers' green, and at Plzeňská and
    Radlická a car of one stood in line 9's oncoming tram four times in a seed (the batch of 25 December, #733). (Every
    segment's other controllers made one would join 62 pairs: one walk's crossings at two junctions, as main has them.)"""
    into = {}

    def root(c):
        while c in into:
            c = into[c]
        return c
    for h in walkers:
        for o in h.get("_joins", ()):
            a, b = root(h["ctl"]), root(o)
            if a != b:
                into[b] = a
    return {c: root(c) for c in into}


def junction_near(R, of, starts, reach=CTL_REACH, signalled=None):
    """The road junction nearest along the road graph from `starts` [(node, m already gone)], within `reach` m: a
    signalled one if any lies within reach (`signalled`), else any; -1 none."""
    import heapq
    dist, q = {}, [(m, n) for n, m in starts]
    heapq.heapify(q)
    found = []
    while q:
        m, n = heapq.heappop(q)
        if n in dist or m > reach:
            continue
        dist[n] = m
        if of[n] >= 0:
            found.append((m, of[n]))
        for k in R.at[n]:
            e = R.edges[k]
            if e.get("level"):
                continue
            o = e["b"] if e["a"] == n else e["a"]
            if o not in dist:
                heapq.heappush(q, (m + e["length"], o))
    if signalled is not None:
        sig = [j for _, j in found if j in signalled]
        if sig:
            return sig[0]
    return found[0][1] if found else -1


def tram_ctl(h, crossings, of, ctl, R=None, signalled=None):
    """A tram head's controller: the road junction nearest along the road from the first level crossing it guards
    (within CTL_REACH m: a tram crossing a street at a junction crosses it at a node of its own), else that crossing's
    own, else the first footway crossing it guards, else the placement's junction middle."""
    for ck, _ in h["guards"]:
        c = crossings.get(ck)
        if c and c["kind"] == "level" and isinstance(c.get("road"), int):
            j = junction_near(R, of, [(c["road"], 0.0)], signalled=signalled) if R is not None else of[c["road"]]
            return ctl[j] if j >= 0 else f"c{ck}"
    for ck, _ in h["guards"]:
        c = crossings.get(ck)
        if c and c["kind"] == "tram":
            return f"c{ck}"
    e, m = h.get("cross") or h["at"]
    return f"p{e}:{round(m * 1000)}"


def signalled_junctions(approaches, extra=()):
    """The junctions an approach's OSM stop line is a traffic signal of, and `extra` (those a tram head guards)."""
    return {a["junction"] for a in approaches if a.get("kind") == "signals"} | set(extra)


def survey_tree(P):
    return ties.STRtree(shapely.points(np.asarray(P).reshape(-1, 2))) if len(P) else None
