# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car and walkers' heads where they stand, and every head's controller (#1035 step 2, for #33): what
tools/city_heads.py adds to the tram heads in data/city.heads.json.

**A controller** (`ctl`, #33's note of 2026-12-06): one id for every tram, car and walkers' head of a junction, a place:
`j{node}`, the lowest OSM node of the road junction (data/city.roads.json `junctions`, #16); `c{crossing}`, a signalled
crossing of its own (a tram's level crossing, a footway's crossing of a road or track away from any signalled
junction), by the crossing's key; `p{edge}:{mm}`, the tram placement's junction middle where no road or footway meets.
A junction is signalled where an approach's stop line is OSM's traffic signals, or a tram head guards it.

**Car heads:** one per approach into a signalled junction a car or bus may drive (#16's `approaches`; a service road's or
living street's only where OSM maps its signal or a zebra there, MAPPED_ONLY), keyed by the
approach's OSM way, the way it runs along it and the OSM node it enters the junction by (`car@{way}{+|-}>{node}`): its stop line `stop` [edge, mm,
dir] on the road graph (the approach's stop place, street_graph.approaches: OSM's signal, else ZEBRA_CLEAR before the zebra,
on its edge or back along the street, else the junction's edge; `stopSrc` osm, zebra or edge; `fact` where the
maintainer placed it, the street's edge nearest within STOP_FACT_REACH m), its lanes, the exits its movements lead to (`exits` [[edge, dir]], the junction's
edges out, until #556's lanes turn them), and its pole: the archive survey's signal point on the kerb's side nearest
the spot CAR_AHEAD m past the stop line and CAR_KERB m beyond the carriageway's edge (its lanes that way LANE m each;
a one-way street's half), within CAR_REACH m of it, else that spot.

**Walkers' heads:** two per signalled crossing of a footway over a road or a track (#16's `crossings`, control
signals), one at each end facing across, keyed `walk@{crossing}>{0|1}`: the ends are where the footway graph's own
ways through the crossing run out across what it crosses (their far node within END_MAX m, else END_AT m on), one end
found is mirrored; its pole the survey's signal point within WALK_REACH m of the end, else the end. Both ends are one
signal group. `button` where OSM tags the crossing `button_operated=yes`.

**A head's class** (`cls`) says how its place was decided, for the review set by rule and sample: car `survey` (a
survey point at the spot), `spot`, `edge` (no stop line or zebra mapped: the junction's edge), `inner` (its street
runs from another signalled junction under INNER m: a compound junction's inner link); walkers `survey`,
`end`, `mirrored`; a crossing with no end found gets no head and is counted.
"""
import math
from collections import defaultdict

import numpy as np
import shapely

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
# road classes that get a car head only where OSM maps their signal or a zebra before the junction: driveways, parking
# aisles and park ways meeting a signalled junction's node had nothing mapped (3 of 10 junction's-edge approaches
# sampled on the orthophoto), a bus road with its painted line before the zebra had (#1035, 2026-12-07)
MAPPED_ONLY = {"service", "living_street"}
INNER = 40.0    # m: an approach whose street runs from another signalled junction shorter than this is a compound
#                junction's inner link (a tram reservation's or a median's crossing: 582 car heads, #1035, 2026-12-07)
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
        inner = of[s0] >= 0 and of[s0] in signalled and acc0 + R.edges[q0]["length"] < INNER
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
                    **({"poleId": int(got[0])} if got else {}), "_at": (x, y, hx, hy), "_app": (a["edge"], d)})
    return out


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
    if c["kind"] == "road" and isinstance(c.get("road"), list):
        _, _, lx, ly = R.point(c["road"][0], c["road"][1] / 1000.0)
    elif c.get("track") and net is not None:
        lx, ly = net.heading(c["track"][0], c["track"][1] / 1000.0)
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
        if n < 1e-6 or abs(ux * lx + uy * ly) / n > ACROSS:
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


def walker_heads(R, F, crossings, of, signalled, ctl, tram_ctl, S, tree, buttons, net=None):
    """The walkers' heads, two per signalled crossing; and the signalled crossings with no end found."""
    out, none, seen = [], [], set()
    for c in crossings:
        if c.get("control") != "signals" or c["kind"] not in ("road", "tram"):
            continue
        ck = crossing_key(c)
        if ck in seen:    # (one crossing on several track edges: its heads once)
            continue
        seen.add(ck)
        ends, mirrored = crossing_ends(F, R, c, net)
        if not ends:
            none.append(ck)
            continue
        cc = tram_ctl.get(ck)
        if cc is None and c["kind"] == "road" and isinstance(c.get("road"), list):
            e = R.edges[c["road"][0]]
            m = c["road"][1] / 1000.0
            j = junction_near(R, of, [(e["a"], m), (e["b"], e["length"] - m)], signalled=signalled)
            if j >= 0 and j in signalled:
                cc = ctl[j]
        cc = cc or f"c{ck}"
        moves = {"crossing": ck, **({"roads": [R.edges[c["road"][0]]["way"]]} if c["kind"] == "road" and isinstance(
            c.get("road"), list) else {}), **({"tracks": [c["track"][0]]} if c.get("track") else {})}
        for k, (ex, ey) in enumerate(ends):
            ox, oy = ends[1 - k]
            got = survey_near(tree, S, ex, ey, WALK_REACH)
            cls = "survey" if got else ("mirrored" if mirrored and k == 1 else "end")
            out.append({"id": f"walk@{ck}>{k}", "kind": "walk", "ctl": cc, "group": f"walk@{ck}",
                        "stop": [round(ex, 2), round(ey, 2)], "faces": [round(ox, 2), round(oy, 2)],
                        "moves": moves, "cls": cls, "pole": got[1] if got else [round(ex, 2), round(ey, 2)],
                        "poleSrc": "survey" if got else "rule", **({"poleId": int(got[0])} if got else {}),
                        **({"button": True} if c.get("id") in buttons else {})})
    return out, none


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
    return shapely.STRtree(shapely.points(np.asarray(P).reshape(-1, 2))) if len(P) else None
