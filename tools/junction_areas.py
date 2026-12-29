# SPDX-License-Identifier: AGPL-3.0-or-later
"""A junction as the lanes see it (#1188; the plan in that issue, 2026-12-11): an area with arms, not OSM's nodes.

    python -P -E tools/junction_areas.py --carriageway F [--at x,y,half] [--json OUT]   # the counts (and a place's junctions)

**Why**: OSM maps a junction's inside as nodes and short edges (a carriageway each, the track's busways, the links
across a median). Lanes drawn on them leave stubs in the middle, links missing and paths through a junction made of
several (the maintainer, 2026-12-11, of Spojovací, Ohrada, Balabenka and Kbelská). So:

- **A junction** is the nodes where three or more driven edges meet (`seeds`), those that belong together as one:
  joined by an edge no longer than their two reaches (a node's reach: the widest half carriageway of its edges and
  REACH m), or by an edge across a median (`median_link`: at both its ends it crosses carriageways that run side by
  side, one-way against each other). A roundabout's ring joins nothing: each of its entries is a junction.
- **An arm** is a street reaching the junction as one bundle: the edges leaving it within ARM_ANGLE of one another
  and ARM_APART m side by side (both carriageways, the track's busways).
- **A throat** is the one line across an arm where the junction begins, square to the arm: at the furthest of, per
  edge of the arm, its stop line (the roads file's approach, where OSM has the line or the crossing), the outer
  edge of a crossing near the junction, and where the edge's kerbs clear the crossing streets' (`city_lanes.mouths`).
  Every lane of the arm ends there, entering or leaving.
- **The inside** is every edge and node between the throats: they hold no lane. They say only whether one may drive
  from an arm to another (`city_lanes.junction_paths`).
- **The area** (`area`) is the survey's road surface inside the throats: the road cells within the hull of the
  throats' ends, joined to the junction's nodes, closed at each throat; its islands are its holes.

Two junctions whose throats meet on the edge between them (under JOIN_UNDER m left) are one (`areas` joins them and
looks again); a driveway's node (`minor_seeds`) joins a junction only within HOLD and SHARED m of its node: further
out the edge's lanes end HOLD m before it, whatever stop line, crossing or kerbs lie past or by it, and it stays apart
with its moves its own (the user, 2026-12-13: Blatiny, line 9 at -8668, -1222, a parking's way in on the north carriageway joined for
the south one's crosswalk, its paths running across the tracks, and its turn in begun past the zebra at its mouth;
Ohrada's western arm, a parking between the stop line and the junction with paths to every arm). Across a
median it is the crossing's (the user, 2026-12-13, line 9 at -8668, -1222: a service road across the tram reservation
between a dual carriageway's two one-way halves was two driveways' nodes, their throats sharing it; a lane 1.1 m long
was left over the tracks and the paths looped into it).

- **A fork** (one-way edges parting or merging) is no junction: the lanes run through it. The branch that goes on
  keeps its lanes from the node; any other begins where its line is clear of that one's carriageway (`fork_clear`:
  OSM draws a slip road's first metres across the street it leaves).
- **A slip road** is its junction's (`slip_roads`): a chain of one-way edges from a fork on one arm to a fork on
  another, round the corner's island. It keeps its lane, with its own stop line; the junction's record names it
  (`slips`), its forks name the junction (`of`), and the same turn through the junction's middle is closed (the
  maintainer, 2026-12-11, of Ohrada, Spojovací and Kbelská: the connector lanes belong to the junction and stand
  under its signal).
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict, deque

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import city_lanes as cl  # noqa: E402
import ties  # noqa: E402

REACH = 4.0         # m beyond the widest half carriageway at a node: its reach (a crossing's depth)
MEDIAN = 45.0       # m: the longest edge across a median
ARM_ANGLE = math.radians(30)
ARM_APART = 30.0    # m side by side: the edges of one arm
ARM_LOOK = (4.0, 22.0)   # m out along an edge: where an arm's direction is read
STOP_MAX = 45.0     # m: a stop line further from the junction than this is another place's
CROSSING_NEAR = 10.0     # m beyond the kerbs' mouth: a crossing this near belongs to the junction
CROSSING_HALF = 2.5      # m: half a crossing along the street
SIDE = 3.0          # m a throat's line runs on beyond its outer edges' kerbs
ROUNDS = 6
REACH_HALF = 6.0    # m: the widest half carriageway a node's reach counts (a junction's flare reads wider)
JOIN_UNDER = 6.0    # m of lane left between what two junctions' throats must have, under which they are one (a
                    # car's length: the piece between a dual carriageway's two crossings is no street)
SHARED = 2.0        # m of lane left on a driveway or aisle whose two throats share it
HOLD = 7.0          # m of lane a junction's lanes end before a driveway's node beyond its kerbs (a car's length and
                    # more: a turn in takes its room there)
LEFT = 6.0          # m of lane two junctions' kerb corners leave between them (a car's length)
FORK_MAX = 30.0     # m: the furthest a fork's branch begins from its node
SLIP_LEN = 150.0    # m: the longest slip road
SLIP_TURN = (math.cos(math.radians(40)), math.cos(math.radians(150)))   # the turn a slip road serves, its cosines
CORNER = 6.0        # m: a kerb's corner; where no stop line or crossing says, the throat lies this far beyond
                    # where the straight kerbs would meet (the maintainer, 2026-12-11, of Zenklova x Vojenova's
                    # south arm: about a car and a half further back)


def drawn(e, P, E):
    return P[e] if e in P else cl.points(E["xy"][e])


def seeds(R, driven):
    """{node: [(edge, end)]} of the nodes where three or more driven edges end."""
    E, at = R["edges"], defaultdict(list)
    for e in driven:
        if E["a"][e] != E["b"][e]:
            at[E["a"][e]].append((e, 0)), at[E["b"][e]].append((e, 1))
    return {n: v for n, v in at.items() if len(v) >= 3}, at


def away(p, end, lo=0.0, hi=6.0):
    """The direction an edge runs from its end, read between lo and hi m along it."""
    q = p if end == 0 else p[::-1]
    seg = np.diff(q, axis=0)
    cum = np.concatenate([[0], np.cumsum(ties.hypot(seg[:, 0], seg[:, 1]))])
    hi = min(hi, float(cum[-1]))
    lo = min(lo, hi / 2)
    v = np.array([np.interp(hi, cum, q[:, 0]) - np.interp(lo, cum, q[:, 0]), np.interp(hi, cum, q[:, 1]) - np.interp(lo, cum, q[:, 1])])
    return v / (ties.hypot(*v) or 1)


def median_link(e, R, at, P, ring=(), last=None, m=None):
    """Whether edge e crosses a median: at both its ends another edge crosses it (within 55 degrees of square), the
    two side by side (within 25 degrees), and driven one way against each other. With `last` (edge, its end) and m,
    the same of a chain of m metres through nodes where two edges meet, e then its first edge with its end."""
    E = R["edges"]
    first, last = (e, 0) if last is None else e, (e, 1) if last is None else last
    m = E["length"][e] / 1000 if m is None else m
    if m > MEDIAN or first[0] in ring or last[0] in ring:
        return False

    def crossing(x0, end0):
        n, w, out = E["a"][x0] if end0 == 0 else E["b"][x0], away(drawn(x0, P, E), end0), []
        for x, xe in at[n]:
            if x == x0 or x in ring or not E["oneway"][x]:
                continue
            v = away(drawn(x, P, E), xe)
            if abs(float(v @ w)) < 0.57:
                # the way it is driven: a to b, so from its a end it leaves, from its b end it arrives
                out.append(v if xe == 0 else -v)
        return out
    return any(float(x @ y) < -0.9 for x in crossing(*first) for y in crossing(*last))


def clusters(R, driven, half, P, ring=(), joined=(), minor=()):
    """{seed node: junction id} by the rules above; joined: pairs of nodes that are one junction whatever else."""
    E = R["edges"]
    S, at = seeds(R, driven)
    up = {n: n for n in S}
    cls = E.get("cls")
    service = {i for i, c in enumerate(R.get("classes", ())) if c == "service"}

    def find(n):
        while up[n] != n:
            up[n] = up[up[n]]
            n = up[n]
        return n

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            up[max(a, b)] = min(a, b)
    reach = {n: min(REACH_HALF, max(half.get(x, cl.MOUTH_HALF) for x in v)) + REACH for n, v in S.items()}
    for n, v in S.items():
        for e, end in v:
            if e in ring:
                continue
            # the edge's far end, through the nodes where two edges meet
            m, x, xe, far = E["length"][e] / 1000, e, end, None
            for _ in range(8):
                far = E["b"][x] if xe == 0 else E["a"][x]
                if far in S or len(at[far]) != 2:
                    break
                x, xe = next((y, ye) for y, ye in at[far] if y != x)
                m += E["length"][x] / 1000
                if x in ring:
                    break
            # (a driveway's node joins across a median only by the driveway: the street's own edge between a
            # parking's way in and way out is no link across one)
            apart = n not in minor and far not in minor
            if far in S and far != n and x not in ring and (
                    (apart and m <= reach[n] + reach[far])
                    or ((apart or (cls is not None and cls[e] in service)) and median_link((e, end), R, at, P, ring, (x, 1 - xe), m))):
                union(n, far)
    for a, b in joined:
        if a in up and b in up:
            union(a, b)
    return {n: find(n) for n in S}, at


CHAIN = 90.0        # m: how far out an arm's edge is followed through the nodes where two edges meet
HULL_OUT = 15.0     # m: the furthest a throat is moved out of the other throats' hull
FORK = 0.5          # sine of 30 degrees: a node whose edges all run within this of one line is a fork, no junction


def minor_seeds(R, S, P):
    """The seeds that are a driveway's: but for their service roads, two edges of one street going on (within 37
    degrees). A street's lanes and its stop line pass them; they join no junction but the one whose throat lies
    beyond them."""
    E = R["edges"]
    if "cls" not in E:
        return set()
    service = {i for i, c in enumerate(R["classes"]) if c == "service"}
    out = set()
    for n, v in S.items():
        main = [x for x in v if E["cls"][x[0]] not in service]
        if len(main) == 2 and len(v) > 2 and float(away(drawn(main[0][0], P, E), main[0][1]) @ away(drawn(main[1][0], P, E), main[1][1])) < -0.8:
            out.add(n)
    return out


def fork_clear(links, info, R, half, stops, crossings):
    """{link's index: m} at a fork: of its one-way edges leaving side by side, and of those arriving, all but the one
    that goes on begin (end) where their line is clear of its carriageway: half of that and half of their own apart,
    less half a metre; FORK_MAX m at most, leaving LEFT m of the branch. The one that goes on: the only one that is
    no link road, else the widest. A branch's lane keeps its stop line and its crossings: one leaving begins a
    car's length before its stop line and before its first crossing, one arriving ends at its stop line and beyond
    its last crossing (OSM's line is then nearer the street than the road is)."""
    E, names, out = R["edges"], R.get("classes", ()), {}

    def w(i):
        return half.get(links[i], cl.MOUTH_HALF)
    for end in (0, 1):
        side = [i for i, (e, x) in enumerate(links) if x == end and E["oneway"][e]]
        if len(side) < 2:
            continue
        plain = [i for i in side if "cls" in E and not names[E["cls"][links[i][0]]].endswith("_link")]
        keep = plain[0] if len(plain) == 1 else max(side, key=w)
        line = shapely.LineString(info[keep][2])
        for i in side:
            if i == keep:
                continue
            q, cum = info[i][2], info[i][3]
            top = max(0.0, min(FORK_MAX, float(cum[-1]) - LEFT))
            for x, xe, base in info[i][4]:
                for c in crossings.get((x, xe), ()):
                    top = min(top, max(0.0, base + c - CROSSING_HALF - 1.0))
                if end == 0 and (x, 1 - xe) in stops:      # (driven away: its stop line lies towards its far end)
                    top = min(top, max(0.0, base + E["length"][x] / 1000 - stops[(x, 1 - xe)][0] - LEFT))
                if end == 1 and (x, xe) in stops:
                    top = min(top, base + stops[(x, xe)][0])
            need, s, got = w(keep) + min(w(i), 3.5) - 0.5, 1.0, top
            while s < top:
                if line.distance(shapely.Point(float(np.interp(s, cum, q[:, 0])), float(np.interp(s, cum, q[:, 1])))) >= need:
                    got = s
                    break
                s += 1.0
            out[i] = got
    return out


def chain(e, end, R, at, P, node_j, minor=()):
    """An edge from its junction's end on, through the nodes where two edges meet and past a driveway's (`minor`), up
    to CHAIN m or the next junction: (its points, their m, [(edge, end towards the junction, m at which it starts)],
    the node it ends at)."""
    E = R["edges"]
    service = {i for i, c in enumerate(R.get("classes", ())) if c == "service"}
    pts, pieces, base, x, xe, far = [], [], 0.0, e, end, None
    for _ in range(12):
        q = drawn(x, P, E) if xe == 0 else drawn(x, P, E)[::-1]
        pts.append(q if not pts else q[1:])
        pieces.append((x, xe, base))
        base += E["length"][x] / 1000
        far = E["b"][x] if xe == 0 else E["a"][x]
        nxt = [y for y in at[far] if y[0] != x]
        if far in minor and E["cls"][x] not in service:
            nxt = [y for y in nxt if E["cls"][y[0]] not in service]
        elif far in node_j:
            break
        if len(nxt) != 1 or base > CHAIN:
            break
        x, xe = nxt[0]
    q = np.concatenate(pts)
    seg = np.diff(q, axis=0)
    return q, np.concatenate([[0], np.cumsum(ties.hypot(seg[:, 0], seg[:, 1]))]), pieces, far


def arms_of(ns, node_j, R, at, P, half, M, stops, crossings, ring=(), minor=()):
    """The arms of the junction of seed nodes ns: [{links, axis, origin, t, side}], a link (its chain's pieces, m along
    the chain to the throat, the node the chain ends at); and the junction's inside edges (between two of its nodes)."""
    E, j = R["edges"], node_j[ns[0]]
    links, inside = [], set()
    for n in ns:
        for e, end in at[n]:
            far = E["b"][e] if end == 0 else E["a"][e]
            if node_j.get(far) == j and e not in ring:
                inside.add(e)
            elif E["a"][e] != E["b"][e]:
                links.append((e, end))
    if not links:
        return [], inside
    fork = False
    if len(ns) == 1:
        u = [away(drawn(e, P, E), end) for e, end in links]
        fork = all(abs(float(a[0] * b[1] - a[1] * b[0])) < FORK for a in u for b in u)
        # (one-way edges parting or merging, none crossing another: one in or one out, the others within 75 degrees
        # of its line)
        if not fork and all(E["oneway"][e] for e, _ in links):
            ins = [i for i, (e, end) in enumerate(links) if end == 1]
            outs = [i for i, (e, end) in enumerate(links) if end == 0]
            if len(ins) == 1 or len(outs) == 1:
                one, rest = (ins[0], outs) if len(ins) == 1 else (outs[0], ins)
                fork = bool(rest) and all(float(u[one] @ u[i]) < -math.cos(math.radians(75)) for i in rest)
    # (an edge that comes back to the junction through nodes where two edges meet is inside, with them)
    kept, chains = [], []
    for e, end in links:
        c = chain(e, end, R, at, P, node_j, minor)
        if node_j.get(c[3]) == j and e not in ring:
            inside.update(x for x, _, _ in c[2])
        else:
            kept.append((e, end))
            chains.append(c)
    links = kept
    if not links:
        return [], inside
    info = []
    for (e, end), (q, cum, pieces, far) in zip(links, chains):
        lo, hi = min(ARM_LOOK[0], cum[-1] / 4), min(ARM_LOOK[1], float(cum[-1]))
        v = np.array([np.interp(hi, cum, q[:, 0]) - np.interp(lo, cum, q[:, 0]), np.interp(hi, cum, q[:, 1]) - np.interp(lo, cum, q[:, 1])])
        info.append((v / (ties.hypot(*v) or 1), q[0], q, cum, pieces, far))
    clear = fork_clear(links, info, R, half, stops, crossings) if fork else {}
    # (an edge joins an arm only if it runs with every edge of it: by pairs a street's edges would chain round a
    # square into one arm, Palackého náměstí)
    cls = E.get("cls")
    service = {i for i, c in enumerate(R.get("classes", ())) if c == "service"}

    def together(i, k):
        (u, a), (v, b) = info[i][:2], info[k][:2]
        if float(u @ v) <= math.cos(ARM_ANGLE) or links[i][0] in ring or links[k][0] in ring:
            return False
        if cls is not None and (cls[links[i][0]] in service) != (cls[links[k][0]] in service):
            return False       # (a driveway beside a street is no carriageway of it)
        side = abs(float((b - a)[0] * u[1] - (b - a)[1] * u[0]))
        return side < ARM_APART and abs(float((b - a) @ u)) < 2 * ARM_APART
    groups = defaultdict(list)
    for i in sorted(range(len(links)), key=lambda i: math.atan2(info[i][0][1], info[i][0][0])):
        g = next((g for g, idx in groups.items() if all(together(i, k) for k in idx)), None)
        groups[len(groups) if g is None else g].append(i)
    arms, ringed = [], any(e in ring for e, _ in links)
    # (a driveway's node: the street's lanes run through it, only the driveway ends at a throat)
    through = {i for i, (e, _) in enumerate(links) if len(ns) == 1 and ns[0] in minor and cls[e] not in service}
    for idx in groups.values():
        axis = np.sum([info[i][0] for i in idx], axis=0)
        axis /= ties.hypot(*axis) or 1
        origin = np.mean([info[i][1] for i in idx], axis=0)
        marked, kerbs, beyond, lat = [], [], [], []
        for i in idx:
            e, end = links[i]
            _, _, q, cum, pieces, _ = info[i]
            h = half.get((e, end), cl.MOUTH_HALF)
            side = float((q[0] - origin)[0] * axis[1] - (q[0] - origin)[1] * axis[0])   # to the right of the axis
            lat += [side - h, side + h]
            if e in ring or fork or i in through:
                kerbs.append(0.0)
                continue
            mouth = min(M.get((e, end), 0.0), float(cum[-1]))
            other = info[i][5] in node_j and node_j[info[i][5]] != j
            if ringed:     # (a roundabout's entry: its lanes end at the ring's edge, past the crossing)
                kerbs.append(float((np.array([np.interp(mouth, cum, q[:, 0]), np.interp(mouth, cum, q[:, 1])]) - origin) @ axis))
                continue
            where = lambda t, q=q, cum=cum, origin=origin, axis=axis: float(   # noqa: E731
                (np.array([np.interp(t, cum, q[:, 0]), np.interp(t, cum, q[:, 1])]) - origin) @ axis)
            kerbs.append(where(mouth))
            # (the stop line of the direction driving in, and the crossings near the junction, along the chain)
            for x, xe, base in pieces:
                s, osm = stops.get((x, xe), (None, None))
                # (a stop set before a crossing is the junction's whose crossing it is: the nearer one's)
                if s is not None and base + s <= STOP_MAX and (osm or not other or base + s <= float(cum[-1]) / 2):
                    marked.append(where(base + s))
                for c in crossings.get((x, xe), ()):
                    if base + c <= float(cum[-1]):
                        w = where(min(base + c + CROSSING_HALF, float(cum[-1])))
                        (marked if base + c <= mouth + CROSSING_NEAR else beyond).append(w)
        still = any(links[i][0] in ring for i in idx) or fork or all(i in through for i in idx)
        # (what the throat must have, and what it would like: the corner is given up where another junction's throat
        # needs the room, `areas`)
        firm = max(marked) if marked else float(np.median(kerbs))
        tau = firm if marked or still or ringed or (len(ns) == 1 and ns[0] in minor) else firm + CORNER
        arms.append({"idx": idx, "axis": axis, "origin": origin, "t": tau, "side": (min(lat) - SIDE, max(lat) + SIDE),
                     "fork": fork, "beyond": sorted(beyond), "still": still, "marked": bool(marked), "firm": firm})
    # (a throat inside the hull of the other arms' throats is in the junction's middle: out to the hull's edge, and to
    # the crossing just beyond it)
    if len(arms) >= 3:
        for arm in arms:
            if arm["still"] or arm["marked"]:
                continue
            others = [p for o in arms if o is not arm for p in throat_line(o, 0.0)]   # (kerb to kerb)
            hull = shapely.multipoints(np.asarray(others)).convex_hull
            moved = 0.0
            while moved < HULL_OUT and shapely.contains_xy(hull, *(arm["origin"] + arm["axis"] * arm["t"])):
                arm["t"] += 1.0
                moved += 1.0
            if moved:
                near = [w for w in arm["beyond"] if arm["t"] - CROSSING_HALF <= w <= arm["t"] + CROSSING_NEAR]
                if near:
                    arm["t"] = max(near)
    for arm in arms:
        out, tau, axis, origin = [], arm["t"], arm["axis"], arm["origin"]
        for i in arm.pop("idx"):
            e, end = links[i]
            _, _, q, cum, pieces, far = info[i]
            d = (q - origin) @ axis

            def crossed(tau, d=d, cum=cum, q=q):
                """Where the chain crosses the line at tau, going out (its end if it never does)."""
                k = next((m for m in range(1, len(q)) if d[m] >= tau > d[m - 1]), None)
                if k is None:
                    return float(cum[-1]) if d[-1] < tau else 0.0
                return float(cum[k - 1] + (tau - d[k - 1]) / (d[k] - d[k - 1]) * (cum[k] - cum[k - 1]))
            lone = e in ring or fork or i in through
            t = clear.get(i, 0.0) if lone else crossed(tau)
            out.append({"pieces": pieces, "t": t, "firm": 0.0 if lone else min(t, crossed(arm["firm"])), "far": far,
                        "len": float(cum[-1]), "t0": t})
        arm["links"] = out
    return arms, inside


class Driveways:
    """Track every driveway a chain passed, including those on links later classified as inside."""

    def __init__(self, minor):
        self.minor, self.seen = minor, set()

    def __contains__(self, node):
        if node in self.minor:
            self.seen.add(node)
            return True
        return False


def round_arms(cache, ns, minor, *args):
    """Only junctions merge and only driveways disappear between rounds. For the same ordered members,
    a chain ends at the same seed unless a driveway it visited has gone. Copy the fields adjusted by fitting."""
    key = tuple(ns)
    if key not in cache or not cache[key][0] <= minor:
        driveways = Driveways(minor)
        arms, inside = arms_of(ns, *args, minor=driveways)
        cache[key] = driveways.seen, arms, inside
    _, arms, inside = cache[key]
    return [{**a, "links": [dict(link) for link in a["links"]]} for a in arms], inside


def throat_line(arm, beyond=SIDE):
    """An arm's throat as its two end points (m): across the arm at its line, from `beyond` m left of its leftmost
    kerb to as much right of its rightmost."""
    o, u = arm["origin"] + arm["axis"] * arm["t"], arm["axis"]
    r = np.array([u[1], -u[0]])
    return o + r * (arm["side"][0] + SIDE - beyond), o + r * (arm["side"][1] - SIDE + beyond)


def stops_and_crossings(R, P):
    """Per edge end (edge, end at the junction): (the m from that end of the stop line the roads file has for the
    direction driving to it, whether it is OSM's line and not one set before a crossing: `src`), and the m of each
    crossing on the edge."""
    E, stops, crossings = R["edges"], {}, defaultdict(list)
    for a in R["approaches"]:
        e, d = a.get("stopEdge", (a["edge"], a["dir"]))
        if a.get("src") not in ("osm", "zebra"):
            continue
        length = E["length"][e] / 1000
        stops[(e, 1 if d > 0 else 0)] = (length - a["stop"] / 1000 if d > 0 else a["stop"] / 1000, a["src"] == "osm")
    for x in R["crossings"]:
        if isinstance(x.get("road"), list) and "foot" in x:
            e, s = x["road"][0], x["road"][1] / 1000
            crossings[(e, 0)].append(s)
            crossings[(e, 1)].append(E["length"][e] / 1000 - s)
    return stops, crossings


def areas(C, R, P, ring=(), log=None):
    """The junctions of the division C: (inside, node_g, cut, junctions, counts).
      inside   the edges that hold no lane (between a junction's nodes, or wholly before a throat)
      node_g   {node: junction} of every node inside a junction
      cut      {(edge, end): m} where the edge's lanes end before that end
      junctions [{id, nodes, arms: [{links: [(edge, end, m)], throat: (point, point)}], fork, driveway (a driveway's
               node: the street's lanes run through it)}], with `slips` where
               the junction has slip roads and `of` in a fork that is a junction's (`slip_roads`)"""
    E = R["edges"]
    driven = set(P)
    half = cl.half_widths(C, R, P)
    M = cl.mouths(C, R, P, ring)
    stops, crossings = stops_and_crossings(R, P)
    cls = E.get("cls")
    service = {i for i, c in enumerate(R.get("classes", ())) if c == "service"}

    def is_service(x):
        return cls is not None and cls[x] in service
    joined, n, cache = set(), Counter(), {}
    S, _ = seeds(R, driven)
    drive = minor_seeds(R, S, P)
    for _ in range(ROUNDS):
        # (a driveway's node is in no junction's reach; one found before a throat is that junction's, by `joined`)
        minor = drive - {n for pair in joined for n in pair}
        node_j, at = clusters(R, driven, half, P, ring, joined, drive)
        members = defaultdict(list)
        for nd, j in node_j.items():
            members[j].append(nd)
        inside, cut, node_g, out, again, why, held = set(), {}, dict(node_j), [], set(), {}, 0
        recs, link_at = [], {}
        for j, ns in members.items():
            arms, ins = round_arms(cache, ns, minor, node_j, R, at, P, half, M, stops, crossings, ring)
            street = any(not is_service(link["pieces"][0][0]) for arm in arms for link in arm["links"])
            for arm in arms:
                for link in arm["links"]:
                    link["j"], link["street"] = j, street
                    link_at[link["pieces"][0][:2]] = link
            recs.append((j, ns, arms, ins))
        # the chain between two junctions holds both their throats: what each must have first; the kerbs' corners out
        # of what is left over a car's length. Where even the first does not fit they are one junction: but a
        # driveway or an aisle never joins a street's junction to what is at its other end, its throats share it.
        for key, link in link_at.items():
            x, xe, _ = link["pieces"][-1]
            o = link_at.get((x, 1 - xe))
            if o is None or o["j"] == link["j"] or o["pieces"][-1][0] != key[0] or (x, 1 - xe) < key:
                continue
            room, firm = link["len"], link["firm"] + o["firm"]
            if firm > room - JOIN_UNDER:
                if room > 2 * SHARED and (link["street"] or o["street"]) and all(is_service(y) for y, _, _ in link["pieces"]):
                    for z in (link, o):
                        z["t"] = z["firm"] = min(z["firm"], z["firm"] * (room - SHARED) / firm)
                else:
                    pair = (members[link["j"]][0], members[o["j"]][0])
                    again.add(pair)
                    why[pair] = "throats meeting between edges %d and %d" % (key[0], x)
                continue
            wish = link["t"] + o["t"] - firm
            if wish > max(room - LEFT - firm, 0.0):
                for z in (link, o):
                    z["t"] = z["firm"] + (z["t"] - z["firm"]) * max(room - LEFT - firm, 0.0) / wish
        for j, ns, arms, ins in recs:
            inside |= ins
            for x in ins:
                node_g[E["a"][x]] = node_g[E["b"][x]] = j
            rec = {"id": j, "nodes": ns, "arms": [], "fork": bool(arms and arms[0]["fork"]),
                   "driveway": len(ns) == 1 and ns[0] in minor}
            for arm in arms:
                links = []
                for link in arm["links"]:
                    pieces, t, far = link["pieces"], link["t"], link["far"]
                    # (a driveway's node before the throat: but within HOLD and SHARED m of the junction's node, its
                    # lanes end HOLD m before it and the driveway is no part of the junction, whatever stop line,
                    # crossing or kerbs lie past or by it; a car's stop stays the stop line's, `city_lanes.lights`.
                    # The kerbs' clearing is no measure: at a junction of streets meeting at a slant it is MOUTH_MAX)
                    for x, xe, base in pieces[1:]:
                        nd = E["a"][x] if xe == 0 else E["b"][x]
                        if base > t + 1e-6:
                            break
                        if nd in minor and node_j[nd] != j and base >= HOLD + SHARED:
                            t = base - HOLD
                            held += 1
                            break
                    whole = t >= link["len"] - 0.01
                    # (the pieces wholly before the throat are inside; the lanes end on the piece the throat is on)
                    k = max(i for i, (_, _, base) in enumerate(pieces) if base <= t + 1e-6)
                    if whole and far in node_j and node_j[far] != j:
                        again.add((ns[0], far))      # (the throat lies beyond the next junction: the two are one)
                        why[(ns[0], far)] = "throat beyond the next junction"
                    if whole and far not in node_j:
                        k = len(pieces)              # (a dead end or a long chain: all of it inside)
                    for x, xe, _ in pieces[:k]:
                        if x not in ring:
                            inside.add(x)
                            beyond = E["b"][x] if xe == 0 else E["a"][x]
                            if beyond in minor and node_j[beyond] != j:
                                again.add((ns[0], beyond))    # (a driveway before the throat: the junction's)
                                why[(ns[0], beyond)] = "a driveway before the throat"
                            node_g[beyond] = j
                    if k < len(pieces):
                        x, xe, base = pieces[k]
                        left = round(min(max(t - base, 0.0), E["length"][x] / 1000), 2)
                        cut[(x, xe)] = max(cut.get((x, xe), 0.0), left)
                        links.append((x, xe, left))
                        link["at"] = (x, xe)
                # (the throat's line where the lanes end: back by as much as its links gave up)
                arm["t"] -= max([0.0] + [link["t0"] - link["t"] for link in arm["links"]])
                rec["arms"].append({"links": links, "throat": throat_line(arm)})
            out.append(rec)
        # (and where two chains are not each other's: two throats that meet on one edge)
        for (e, end), t in cut.items():
            if e in ring or e in inside or is_service(e):
                continue
            if t + cut.get((e, 1 - end), 0.0) > E["length"][e] / 1000 - JOIN_UNDER + 0.05:   # (LEFT m is left by wish)
                a, b = node_g.get(E["a"][e]), node_g.get(E["b"][e])
                # (a driveway's node, the street's lanes running through it, keeps apart: held before, above)
                if a is not None and b is not None and a != b and a in members and b in members and not any(
                        len(members[g]) == 1 and members[g][0] in minor for g in (a, b)):
                    again.add((members[a][0], members[b][0]))
                    why[(members[a][0], members[b][0])] = "throats meeting on edge %d" % e
        again -= joined
        if log:
            for pair in sorted(again):
                log(pair, why.get(pair))
        n["rounds"] += 1
        n["driveways left out of a junction, its lanes held before them"] = held
        if not again:
            break
        joined |= again
    n.update(slip_roads(recs, out, R))
    for key in list(cut):
        if key[0] in inside:
            del cut[key]
    for r in out:
        for arm in r["arms"]:
            arm["links"] = [x for x in arm["links"] if x[0] not in inside]
    n.update({"junctions": len(out), "of several nodes": sum(len(r["nodes"]) > 1 for r in out), "forks": sum(r["fork"] for r in out),
              "arms": sum(len(r["arms"]) for r in out), "arms of several edges": sum(len(a["links"]) > 1 for r in out for a in r["arms"]),
              "edges inside": len(inside), "junctions joined for the lane left between them": len(joined)})
    return inside, node_g, cut, out, dict(n)


def slip_roads(recs, out, R):
    """A junction's slip roads, written into its record (`slips`: [{edges, from, to, closes}]) and its forks' (`of`:
    the junction): a chain of one-way edges, SLIP_LEN m at most, from a fork that an arm's chain ends at to a fork
    that another arm's does (within CHAIN m of the junction each, `chain`), the two arms a turn apart (40 to 150
    degrees: the sample of 2026-12-11 had a trunk road's carriageway passing a junction by, its way straight on). closes: (the edge whose lanes enter the
    junction from the first fork, the edge whose lanes leave it to the second): the slip road's own turn, not driven
    through the junction's middle; None where the two are not driven so, and where the slip road is no link road
    by OSM's class (the samples of 2026-12-11: a triangle's leg, a street round a green; nothing says their corner
    is closed, and a way closed wrongly is worse than one too many). A fork two arms end at is the junction's
    too. recs: `areas`' (junction, its nodes, its arms, its inside) of the records `out`. Returns the counts."""
    E, names = R["edges"], R.get("classes", ())
    fork_rec = {ns[0]: r for (_, ns, _, _), r in zip(recs, out) if r["fork"]}
    fork_links = {ns[0]: [link for arm in arms for link in arm["links"]] for (_, ns, arms, _), r in zip(recs, out) if r["fork"]}
    n = Counter({"slip roads": 0, "forks that are a junction's": 0})
    for (_, _, arms, _), rec in zip(recs, out):
        if rec["fork"]:
            continue
        reach = defaultdict(dict)      # fork: {arm: its link there}
        for k, arm in enumerate(arms):
            for link in arm["links"]:
                if link["far"] in fork_links:
                    reach[link["far"]][k] = link
        seen = set()
        for f1 in sorted(reach):
            if len(reach[f1]) >= 2:
                fork_rec[f1]["of"] = rec["id"]
            for link in fork_links[f1]:
                f2, edges = link["far"], [x for x, _, _ in link["pieces"]]
                if (f2 == f1 or f2 not in reach or link["len"] > SLIP_LEN or frozenset(edges) in seen
                        or not all(E["oneway"][x] for x in edges)):
                    continue
                src, dst = (f1, f2) if link["pieces"][0][1] == 0 else (f2, f1)
                # (a turn from one arm into another: both forks on one arm are its carriageways parting and meeting
                # again, and two arms in one line a carriageway that passes the junction by)
                pair = [(a, b) for ka, a in sorted(reach[src].items()) for kb, b in sorted(reach[dst].items())
                        if ka != kb and SLIP_TURN[1] < -float(arms[ka]["axis"] @ arms[kb]["axis"]) < SLIP_TURN[0]]
                if not pair:
                    continue
                seen.add(frozenset(edges))
                # (driven into the junction from the first fork, and out of it to the second)
                driven = [(a["at"][0], b["at"][0]) for a, b in pair if "at" in a and "at" in b
                          and (not E["oneway"][a["at"][0]] or a["at"][1] == 1) and (not E["oneway"][b["at"][0]] or b["at"][1] == 0)]
                link = "cls" in E and all(names[E["cls"][x]].endswith("_link") for x in edges)
                rec.setdefault("slips", []).append({"edges": edges if src == f1 else edges[::-1], "from": src, "to": dst,
                                                    "closes": driven[0] if driven and link else None})
                n["slip roads that are link roads"] += link
                fork_rec[f1]["of"] = fork_rec[f2]["of"] = rec["id"]
                n["slip roads"] += 1
    n["forks that are a junction's"] = sum("of" in r for r in fork_rec.values())
    return dict(n)


def area(rec, surface, cell=0.5):
    """A junction's area on the street surface: (mask, x0, y0, cell), the road cells within the hull of its throats'
    ends and its nodes' places (given as rec['at']), joined to those places, closed at each throat."""
    pts = [p for a in rec["arms"] for p in a["throat"]] + list(rec["at"])
    hull = shapely.MultiPoint([tuple(p) for p in pts]).convex_hull.buffer(1.0)
    x0, y0, x1, y1 = hull.bounds
    nx, ny = int((x1 - x0) / cell) + 2, int((y1 - y0) / cell) + 2
    gx, gy = x0 + (np.arange(nx) + 0.5) * cell, y0 + (np.arange(ny) + 0.5) * cell
    X, Y = np.meshgrid(gx, gy)
    free = ((surface.at(X.ravel(), Y.ravel()) & 1) > 0).reshape(ny, nx) & shapely.contains_xy(hull, X, Y)
    for a in rec["arms"]:
        p, q = a["throat"]
        m = int(ties.hypot(*(q - p)) / (cell / 2)) + 1
        for u in np.linspace(0, 1, m):
            c = p + (q - p) * u
            i, k = int((c[1] - y0) / cell), int((c[0] - x0) / cell)
            if 0 <= i < ny and 0 <= k < nx:
                free[i, k] = False
    mask, queue = np.zeros((ny, nx), dtype=bool), deque()
    for p in rec["at"]:
        i, k = int((p[1] - y0) / cell), int((p[0] - x0) / cell)
        # (a node on the track's body or an island: the nearest road cell within 4 m)
        best = None
        for di in range(-8, 9):
            for dk in range(-8, 9):
                a, b = i + di, k + dk
                if 0 <= a < ny and 0 <= b < nx and free[a, b] and (best is None or di * di + dk * dk < best[0]):
                    best = (di * di + dk * dk, a, b)
        if best and not mask[best[1], best[2]]:
            mask[best[1], best[2]] = True
            queue.append(best[1:])
    while queue:
        i, k = queue.popleft()
        for a, b in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            if 0 <= a < ny and 0 <= b < nx and free[a, b] and not mask[a, b]:
                mask[a, b] = True
                queue.append((a, b))
    return mask, x0, y0, cell


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--carriageway", required=True, help="the division's file")
    ap.add_argument("--at", help="x,y,half: list the junctions with a node in this square")
    ap.add_argument("--json", help="the counts, written here")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.perf_counter()
    with open(a.carriageway, encoding="utf-8") as f:
        C = json.load(f)
    R = cl.load("city.roads.json")
    P = {ed["e"]: cl.points(R["edges"]["xy"][ed["e"]]) for ed in C["edges"]}
    inside, node_g, cut, out, n = areas(C, R, P, cl.ring_edges(R["edges"]))
    n["seconds"] = round(time.perf_counter() - t0, 1)
    if a.at:
        x, y, h = (float(v) for v in a.at.split(","))
        xy = R["nodes"]["xy"]
        for r in out:
            if any(abs(xy[2 * nd] / 1000 - x) < h and abs(xy[2 * nd + 1] / 1000 - y) < h for nd in r["nodes"]):
                print(r["id"], len(r["nodes"]), "nodes;", "arms:", [[(e, end, t) for e, end, t in arm["links"]] for arm in r["arms"]])
    text = json.dumps(n, indent=1, ensure_ascii=False)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
