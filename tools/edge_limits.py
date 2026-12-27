# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed limits on every edge of the city's track graph, per direction (#1056): what the page worked out along a
line's route at every start (src/route.js `speedLimits`, src/speedRules.js), once for every track and either way.

    python -P -E tools/edge_limits.py              # data/city.limits.json
    python -P -E tools/test_edge_limits.py --lines   # against each built line's limits on the page

The rules are the page's, as they were (docs/decisions/2026-11-07-speed-limits-and-signs.md):
- **The curve and the posted speed** (`base`): each metre of an edge from its first node allows the speed of its
  radius (data/city.curvature.json) with its cant's credit (data/city.cant.json): `curve-lateral-acceleration`
  unbalanced plus what the cant takes, in whole km/h, at least `small-radius-speed`, and that speed under SMALL_RADIUS;
  never above the posted speed (data/city.speeds.json), and `max-speed` where none is posted. The car's own top speed
  is the page's (the build knows no car). A metre's speed holds from CURVE_AHEAD m before it to `restriction-past` m
  after it, the way a tram runs: so the stretches differ by direction, and may start before the edge's end they are
  entered by, on whatever piece of a route comes before.
- **OSM's 15 km/h pieces at trackwork** are the trackwork's own stretches: a posted run at `switch-facing-speed` with a
  switch or a crossing within NEAR_TRACKWORK m of it, along the track, counts as untagged.
- **The trackwork** (`fine`, D 1/2 § 25.4-5): a facing switch from TIP m before its fork to its frog on the leg taken,
  a trailing one from its frog on the leg come by to TIP m past the fork (straight or diverging by the legs' lines), a
  crossing DIAMOND m either side of its node, each `restriction-past` m on; written on the edge of the leg (a facing
  switch's: from TIP m before the leg's entry, on the route's piece before).
- **The speed switches** (`speedSwitches`, D 1/2 § 30, #380): their facing stretches stay in `fine` at the facing
  switch's speed and are listed again with the leg's speed of `speed-switches`, which the page allows while the switch
  signal shows its number (the tram registered at the receiver: src/edgeLimits.js, src/game.js).
- **The local rules by place** (`trojska-descent`): from the stop `from` to the next one, `to`, where OSM posts no
  speed, by the timetable's routes that run from one straight to the other (data/city.routes.json, the stops' points of
  data/city.placement.json).
- `gentle`: `base` at the autopilot's milder GENTLE_A, which it eases towards with time in hand (src/autopilot.js).

The file: `limits` an edge each, [forward, back] (forward: from its first node on), each [[from, to, km/h], ...] in m
along the edge from its first node, `from` < `to`; a stretch past the edge's ends continues along the route's
pieces either side. `base` covers each edge whole, half-open [from, to) a metre each; `fine` holds the metres from
floor(from) to floor(to), as the page's restrictions did. A route reads them along its pieces (src/edgeLimits.js):
the lowest of `base` and `fine` at a metre is the limit, `fine` alone the restriction a derailment is judged by.
- **The turning loops** (`loop-speed`, D 1/2 § 25.4 e): tools/track_loops.py's rule run on the graph, as `loops`,
  each a path [[edge, dir], ...] from the switch into the loop to the switch out of it: a route that follows one whole
  (or starts or ends on it) is held to `loop-speed` over it (track_loops.on_route), one that only shares an edge is not.
- **The speed boards** (`signs`, D 1/2 § 49.13-22; src/speedSigns.js's rules until #1056): where the posted speed
  changes (not for OSM's own pieces at trackwork nor a change under MIN_STRETCH m), the warning a braking distance before
  a fall of WARN_DROP or more, the curves under SMALL_RADIUS away from trackwork, the listed dangerous gradients
  (data/truth.json `dangerous-gradients`, where their stretch falls the most: data/city.heights.json), an arrow past a
  fork the route leaves by its diverging branch. They depend on the track before them, so they are planned along every
  timetable route (data/city.routes.json) and kept as places {kind, at [edge, m], dir, from}: `from` the ends the routes
  that have the board came onto its edge by (-1: a route starting there), which a route must come by to read it; a
  warning's `for`, the restriction's place, which the route must pass.
- **The plates photos show** (data/truth.json `trackSigns`, tools/sign_facts.py, #1521), that OSM's posted speeds do not
  have: each holds its `length` from its place (a point restriction with none, POINT_LONG) and `restriction-past` m
  more, a switch's "V" plate over the diverging leg of the next switch it faces (V_AHEAD), as a facing
  switch's stretch does. Each stands among `signs` with its `fact`, in place of the rule's own of its kind within
  SAME_BOARD m.
Not here: a stop's pass point (src/speedRules.js stopPassPoints, from the stops the route reads). After the lines'
heights (tools/rebuild.py CITY_AFTER: the gradients read data/city.heights.json).
"""
import argparse
import bisect
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import sign_facts  # noqa: E402
import sources  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.limits.json")
FORMAT = 1
FACTS = {"facing": "switch-facing-speed", "trailingDiverging": "switch-trailing-diverging-speed",
         "trailingStraight": "switch-trailing-straight-speed", "crossing": "crossing-speed", "general": "max-speed",
         "smallRadius": "small-radius-speed", "past": "restriction-past", "curveAccel": "curve-lateral-acceleration",
         "loop": "loop-speed"}
PLACES = ["trojska-descent"]
SMALL_RADIUS = 25      # m: a curve under it has its sign and `small-radius-speed` (src/speedSigns.js SMALL_RADIUS)
CURVE_AHEAD = 5        # m a curve's limit starts before the radius asks for it (src/route.js CURVE_AHEAD)
GRID = 0.1             # m between the speeds read along an edge: a route's metres fall between the edge's
GENTLE_A = 0.8         # m/s²: the autopilot's curves with time in hand (src/autopilot.js, src/route.js A_LAT)
G = 9.81
GAUGE_W = 1.5          # m between the rails' contact points the cant is over (src/route.js)
TIP = 4.0              # m before the fork (src/speedRules.js TIP)
FROG = 11.5            # m past the fork where none is measured (src/speedRules.js FROG)
DIAMOND = 3.0          # m either side of a crossing node (src/speedRules.js DIAMOND)
NEAR_TRACKWORK = 15.0  # m (src/speedRules.js NEAR_TRACKWORK)
V_AHEAD = 40.0         # m from a "V" plate to the switch it stands for (D 1/2 § 49.20)
POINT_LONG = 10.0      # m a point restriction holds past its plate where its fact gives no length: OSM's own at Krejcárek
SAME_BOARD = 40.0      # m along the track within which a photographed plate and the rule's of its kind are one
ALT_LOOK = 14.0        # m along a leg for its line (src/graphRoute.js ALT_LOOK)
GAUGE, FROG_RANGE = 1.435, (5.0, 25.0)   # (src/graphRoute.js frogAt)


def end_key(e, end):
    return e * 2 + end


class Graph:
    """data/city.graph.json as the page reads it (src/trackGraph.js): the passes in the file's order, the switches by
    their trunk, the edges' points."""

    def __init__(self, g):
        self.g, self.build = g, g["build"]
        E = g["edges"]
        self.a, self.b, self.kind = E["a"], E["b"], g["nodes"]["kind"]
        self.n = len(self.a)
        self.pts = [track_graph.edge_points(g, i) for i in range(self.n)]
        self.cum = []
        for p in self.pts:
            c = [0.0]
            for i in range(1, len(p)):
                c.append(c[-1] + math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]))
            self.cum.append(c)
        self.length = [c[-1] for c in self.cum]
        self.passes = {}
        P = g["passes"]
        for i in range(0, len(P), 4):
            x, y = end_key(P[i], P[i + 1]), end_key(P[i + 2], P[i + 3])
            self.passes.setdefault(x, []).append(y)
            if y != x:
                self.passes.setdefault(y, []).append(x)
        self.switches = {k: v for k, v in self.passes.items() if len(v) > 1}   # trunk -> legs (src/trackGraph.js)

    def node_at(self, k):
        return self.b[k >> 1] if k & 1 else self.a[k >> 1]

    def point_along(self, e, end, d):
        """The point d m along edge e from its end `end`, clamped (src/trackGraph.js pointAlong)."""
        L = self.length[e]
        return self.at(e, L - d if end else d)

    def at(self, e, t):
        c, p = self.cum[e], self.pts[e]
        t = max(0.0, min(c[-1], t))
        i = max(0, min(len(c) - 2, bisect.bisect_right(c, t) - 1))
        seg = (c[i + 1] - c[i]) or 1e-9
        u = (t - c[i]) / seg
        return (p[i][0] + (p[i + 1][0] - p[i][0]) * u, p[i][1] + (p[i + 1][1] - p[i][1]) * u)

    def distance_to(self, e, x, y):
        p, best = self.pts[e], math.inf
        for k in range(len(p) - 1):
            a, b = p[k], p[k + 1]
            ex, ey = b[0] - a[0], b[1] - a[1]
            l2 = ex * ex + ey * ey
            t = max(0.0, min(1.0, ((x - a[0]) * ex + (y - a[1]) * ey) / l2)) if l2 > 0 else 0.0
            best = min(best, math.hypot(a[0] + ex * t - x, a[1] + ey * t - y))
        return best

    def straightest(self, k):
        """Of the ends a tram leaving by end k may enter by, the one going on most nearly straight, or None."""
        outs = self.passes.get(k) or []
        if not outs:
            return None
        here, back = self.point_along(k >> 1, k & 1, 0.0), self.point_along(k >> 1, k & 1, 3.0)
        d = (here[0] - back[0], here[1] - back[1])

        def turn(y):
            t = self.point_along(y >> 1, y & 1, 3.0)
            v = (t[0] - here[0], t[1] - here[1])
            return -(d[0] * v[0] + d[1] * v[1]) / ((math.hypot(*d) * math.hypot(*v)) or 1)
        return min(outs, key=lambda y: (turn(y), y))

    def walk(self, k, d):
        """The point d m on from the node at end k into its edge, on along the straightest passes past its other end."""
        e = k >> 1
        while d > self.length[e]:
            nxt = self.straightest(end_key(e, 1 - (k & 1)))
            if nxt is None:
                break
            d -= self.length[e]
            k, e = nxt, nxt >> 1
        return self.point_along(e, k & 1, d)


def speed_facts(truth):
    facts = truth.get("operation", {}).get("facts", [])
    by = {f["id"]: f for f in facts}
    out = {}
    for k, i in FACTS.items():
        v = by.get(i, {}).get("value")
        if not isinstance(v, (int, float)):
            raise SystemExit(f"data/truth.json operation: no value for the fact {i}")
        out[k] = v
    out["places"] = []
    for i in PLACES:
        f = by.get(i)
        if not f or not f.get("place") or not isinstance(f.get("value"), list):
            raise SystemExit(f"data/truth.json operation: no place and speeds for the fact {i}")
        out["places"].append({**f["place"], "v": max(f["value"]), "id": i})
    return out


def design_speed(osm, r, cant, facts, accel):
    """km/h a metre allows (src/route.js _designSpeed without the car's top speed)."""
    floor = facts["smallRadius"]
    v = floor if r < SMALL_RADIUS else max(floor, math.floor(math.sqrt((accel + cant * G / GAUGE_W) * r) * 3.6))
    cap = osm if osm else facts["general"]
    return min(cap, v)


def run_value(runs, t):
    """The value of the run [from, to, value] holding t (tools/edge_lists.py run_value)."""
    v = 0
    for f, _, x in runs:
        if f <= t + 1e-9:
            v = x
        else:
            break
    return v


def trackwork_nodes(G):
    """The nodes a switch or a crossing stands at."""
    out = {G.node_at(k) for k in G.switches}
    out |= {i for i, k in enumerate(G.kind) if k == "crossing"}
    return out


def without_own_pieces(G, runs, facts):
    """Each edge's posted runs with OSM's pieces at `switch-facing-speed` near trackwork set to 0 (untagged): a piece,
    with the pieces of that speed it runs on into over the nodes, that has a switch or a crossing within
    NEAR_TRACKWORK m of it along the track (src/speedRules.js withoutOwnPieces)."""
    at, v15 = trackwork_nodes(G), facts["facing"]

    def near(k, reach):
        """A trackwork node within `reach` m on from the node at end k, away from its edge."""
        seen, stack = set(), [(k, reach)]
        while stack:
            k, left = stack.pop()
            if G.node_at(k) in at:
                return True
            for y in G.passes.get(k) or ():
                if (y, left) in seen:
                    continue
                seen.add((y, left))
                L = G.length[y >> 1]
                if L <= left:
                    stack.append((end_key(y >> 1, 1 - (y & 1)), left - L))
        return False

    def touching(k):
        """The ends past the node at end k whose edge's run at that end is at v15 too."""
        out = []
        for y in G.passes.get(k) or ():
            r = runs[y >> 1]
            if r and (r[-1][2] if y & 1 else r[0][2]) == v15:
                out.append(y)
        return out

    out = [[list(x) for x in r] for r in runs]
    for e, r in enumerate(runs):
        L = G.length[e]
        for j, (f, t, v) in enumerate(r):
            if v == v15 and any(near_end(G, runs, e, end, gap, near, touching) for end, gap in ((0, f), (1, L - t))):
                out[e][j][2] = 0
    return out


def near_end(G, runs, e, end, gap, near, touching):
    """A trackwork node within NEAR_TRACKWORK m of a piece's end `gap` m from edge e's end `end`: past that end (the
    pieces of the same speed it runs on into, over the nodes, with it)."""
    k = end_key(e, end)
    if gap > 1e-6:
        return gap < NEAR_TRACKWORK and near(k, NEAR_TRACKWORK - gap)
    seen, todo = {k}, [k]
    while todo:
        x = todo.pop()
        if near(x, NEAR_TRACKWORK):
            return True
        for y in touching(x):
            far, rr, L = end_key(y >> 1, 1 - (y & 1)), runs[y >> 1], G.length[y >> 1]
            if len(rr) == 1:
                if far not in seen:
                    seen.add(far)
                    todo.append(far)
                continue
            # (its piece ends inside that edge: the trackwork past its end within reach)
            rest = L - (rr[0][1] if not (y & 1) else L - rr[-1][0])
            if rest < NEAR_TRACKWORK and near(far, NEAR_TRACKWORK - rest):
                return True
    return False


def rle(vals):
    """[[first, last, v]] of equal values."""
    out = []
    for i, v in enumerate(vals):
        if out and out[-1][2] == v:
            out[-1][1] = i
        else:
            out.append([i, i, v])
    return out


def r1(x):
    return float(round(x, 2))


def speeds_on(L, cv, K, cs, runs, facts, accel):
    """(t, km/h) every GRID m of an edge of length L from its first node: the radius (K / r a metre, read between the
    metres as tools/edge_lists.py does), the cant (every `step` m) and the posted runs there."""
    import numpy as np
    t = np.append(np.arange(0.0, L, GRID), L)
    if cv:
        k = np.round(np.interp(np.minimum(t, len(cv) - 1.0), np.arange(len(cv)), np.asarray(cv, dtype=float)))
    else:
        k = np.zeros_like(t)
    r = np.where(k > 0, K / np.maximum(k, 1), 1e6)
    c = cs["c"] or []   # (none on an edge the cant was not read for: level)
    if c:
        f = np.clip(t / cs["step"], 0.0, max(0.0, len(c) - 1.001))
        ca = np.abs(np.interp(f, np.arange(len(c)), np.asarray(c, dtype=float))) * cs["unit"]
    else:
        ca = np.zeros_like(t)
    starts = np.asarray([x[0] for x in runs], dtype=float)
    vals = np.asarray([x[2] for x in runs], dtype=float)
    osm = vals[np.clip(np.searchsorted(starts, t + 1e-9, side="right") - 1, 0, len(vals) - 1)] if len(vals) else np.zeros_like(t)
    floor = facts["smallRadius"]
    v = np.maximum(floor, np.floor(np.sqrt((accel + ca * G / GAUGE_W) * r) * 3.6))
    v = np.where(r < SMALL_RADIUS, floor, v)
    return t, np.minimum(np.where(osm > 0, osm, facts["general"]), v)


def base_limits(G, curv, K, cant, runs, facts, accel):
    """[[forward], [back]] an edge each: its speeds (speeds_on) as stretches, widened the way a tram runs: each from
    CURVE_AHEAD m before it to `past` m after."""
    past = facts["past"]
    out = []
    for e in range(G.n):
        L = G.length[e]
        t, v = speeds_on(L, curv[e], K, cant[e], runs[e], facts, accel)
        fwd, back = [], []
        for a, b, x in rle(v.tolist()):
            lo, hi = (t[a] - GRID / 2 if a else 0.0), (min(L, t[b] + GRID / 2) if b < len(t) - 1 else L)
            fwd.append([r1(lo - CURVE_AHEAD), r1(hi + past), int(x)])
            back.append([r1(lo - past), r1(hi + CURVE_AHEAD), int(x)])
        out.append([fwd, back])
    return out


def loops(G):
    """[[[edge, dir], ...]]: the turning loops' paths (tools/track_loops.py's rule on the graph), the way round, dir 1
    from the edge's first node."""
    import di_network
    import track_loops
    from shapely.geometry import LineString

    class Net:     # (the city's graph as the rule reads DI's network)
        through, out_dir = di_network.Network.through, di_network.Network.out_dir

        def __init__(self):
            xy = G.g["nodes"]["xy"]
            self.nodes = {i: {"xy": (xy[2 * i] / 1000, xy[2 * i + 1] / 1000)} for i in range(len(xy) // 2)}
            self.edges = {e: {"a": G.a[e], "b": G.b[e], "line": LineString(G.pts[e])} for e in range(G.n) if len(G.pts[e]) > 1}
            self.passes, self.at = {}, {}
            for k, ys in G.passes.items():
                self.passes[(k >> 1, k & 1)] = [(y >> 1, y & 1) for y in ys]
            for e in self.edges:
                for end in (0, 1):
                    self.at.setdefault(G.node_at(end_key(e, end)), []).append((e, end))
    return sorted({tuple((e, d) for e, d in c["path"]) for c in track_loops.find(Net())})


def frog_at(G, alt_edge, on):
    """How far along a leg from its fork the other leg (alt_edge) lies a gauge off, to 0.5 m, or None outside
    FROG_RANGE; `on(d)` the leg's point d m from the fork (src/graphRoute.js frogAt)."""
    for k in range(1, int(FROG_RANGE[1] * 2) + 1):
        d = k * 0.5
        x, y = on(d)
        if G.distance_to(alt_edge, x, y) >= GAUGE:
            return d if d >= FROG_RANGE[0] else None
    return None


def _unit(x, y):
    l = math.hypot(x, y) or 1
    return x / l, y / l


def trackwork(G, facts, faced=None):
    """([[forward], [back]] an edge each, and the counts): the switches' and crossings' stretches on the edges of the
    legs they are passed by, in m along the edge, past its ends where they reach over the node. `faced`: a dict given
    is filled with each facing switch's stretch on each leg, (trunk, leg) -> [edge, dir, from, to]."""
    past = facts["past"]
    out = [[[], []] for _ in range(G.n)]
    count = {"facing": 0, "trailing": 0, "crossing": 0}

    def put(k_entry, lo, hi, v, exit_=False):
        """A stretch [lo, hi] in m from the node at end k (into the edge from it: entry; along the edge to it: exit),
        on that edge in its direction."""
        e, end = k_entry >> 1, k_entry & 1
        L = G.length[e]
        if not exit_:
            d = 0 if end == 0 else 1     # entered by its first node: forward
            a, b = (lo, hi) if end == 0 else (L - hi, L - lo)
        else:
            d = 0 if end == 1 else 1     # left by its last node: forward
            a, b = (L + lo, L + hi) if end == 1 else (-hi, -lo)
        out[e][d].append([r1(a), r1(b), v])
        return [e, d, r1(a), r1(b)]

    for trunk, legs in G.switches.items():
        node = G.node_at(trunk)
        here = G.point_along(trunk >> 1, trunk & 1, 0.0)
        for leg in legs:
            # facing: the tram leaves the trunk's edge by `trunk` and enters `leg`
            z = next(x for x in legs if x != leg)
            fr = frog_at(G, z >> 1, lambda d, leg=leg: G.walk(leg, d))
            at = put(leg, -TIP, (fr if fr is not None else FROG) + past, facts["facing"])
            if faced is not None:
                faced[(trunk, leg)] = at
            count["facing"] += 1
            # trailing: by `leg` to the node, on into the trunk's edge; not where the leg's end is a trunk itself
            # (faced there: src/graphRoute.js trackwork), nor at a crossing
            if leg in G.switches or G.kind[node] == "crossing":
                continue
            others = [x for x in legs if x != leg]
            z = others[0]
            on = _unit(*[a - b for a, b in zip(G.walk(trunk, 2.0), here)])
            back = G.walk(leg, ALT_LOOK)
            v_route = (back[0] - here[0], back[1] - here[1])
            tgt = G.point_along(z >> 1, z & 1, ALT_LOOK)
            v_alt = (tgt[0] - here[0], tgt[1] - here[1])
            in_route = -(on[0] * v_route[0] + on[1] * v_route[1]) / (math.hypot(*v_route) or 1)
            in_alt = -(on[0] * v_alt[0] + on[1] * v_alt[1]) / (math.hypot(*v_alt) or 1)
            fr = frog_at(G, z >> 1, lambda d, leg=leg: G.walk(leg, d))
            v = facts["trailingDiverging"] if in_route < in_alt else facts["trailingStraight"]
            put(leg, -(fr if fr is not None else FROG), TIP + past, v, exit_=True)
            count["trailing"] += 1
    for k in range(2 * G.n):
        if G.kind[G.node_at(k)] == "crossing" and G.passes.get(k):
            put(k, -DIAMOND, DIAMOND + past, facts["crossing"], exit_=True)
            count["crossing"] += 1
    return out, count


def speed_switches(G, placement, faced, facts):
    """The speed switches' stretches (D 1/2 § 30, #380): a speed switch (data/city.placement.json `switches` with
    `speed`, data/truth.json `speed-switches`) is passed at the number its switch signal shows, the leg's speed of the
    list, once the tram has registered at its receiver; at `facing` without. Its stretch on each leg stays in `fine` at
    `facing` (a page that does not know this list holds the tram to it) and is listed here with the leg's speed, the
    same stretch to the decimetre, for the page to raise while the number shows (src/edgeLimits.js): [{number, trunk,
    leg, edge, dir, from, to, v}] (dir 0 forward, 1 back). The leg most in line takes the straight speed."""
    out, seen = [], set()
    for rec in placement.get("switches") or ():
        sp, trunk = rec.get("speed"), rec.get("trunk")
        if not sp or trunk in seen or trunk not in G.switches:
            continue
        seen.add(trunk)
        straight = G.straightest(trunk)
        for leg in G.switches[trunk]:
            v = sp.get("straight") if leg == straight else sp.get("diverging")
            at = faced.get((trunk, leg))
            if at is None or not v or v <= facts["facing"]:
                continue
            e, d, a, b = at
            out.append({"number": sp["number"], "trunk": trunk, "leg": leg, "edge": e, "dir": d, "from": a, "to": b, "v": v})
    return out


def photographed(G, placed, facts, faced):
    """The photographed plates' (sign_facts.placed) limits and boards: ([(edge, dir, from, to, v)] for `base`, the same
    for `fine`, their `signs`). dir 0 forward, 1 back."""
    past, posted, fine, boards = facts["past"], [], [], []
    for f, e, m, d in placed:
        v = f["v"]
        if f["kind"] == "switchV":
            trunk = facing_ahead(G, e, m, d)
            if trunk is None:
                raise SystemExit(f"data/truth.json trackSigns {f['id']}: no switch faced within {V_AHEAD:g} m of the plate")
            straight = G.straightest(trunk)
            for leg in G.switches[trunk]:
                if leg != straight and (trunk, leg) in faced:
                    fe, fd, a, b = faced[(trunk, leg)]
                    fine.append((fe, fd, a, b, v))
        else:
            to = m + d * (f.get("length", POINT_LONG) + past)
            posted.append((e, 0 if d > 0 else 1, r1(min(m, to)), r1(max(m, to)), v))
        board = {"kind": f["kind"], "v": v, "at": [e, r1(m)], "dir": d,
                 "from": sorted({-1, *(G.passes.get(end_key(e, 0 if d > 0 else 1)) or ())}), "fact": f["id"]}
        if f.get("arrow"):
            board["curve" if f["kind"] == "smallRadius" else "arrow"] = f["arrow"]
        boards.append(board)
    return posted, fine, boards


def facing_ahead(G, e, m, d):
    """The trunk of the first switch faced from (e, m) going the way d within V_AHEAD m, or None."""
    k, left = end_key(e, 1 if d > 0 else 0), V_AHEAD - (G.length[e] - m if d > 0 else m)
    while left >= 0:
        if k in G.switches:
            return k
        outs = G.passes.get(k) or ()
        if len(outs) != 1:
            return None
        left -= G.length[outs[0] >> 1]
        k = outs[0] ^ 1
    return None


def with_photographed(boards, seen):
    """`boards` with the photographed ones, the rule's of the same kind, edge and way within SAME_BOARD m of one out."""
    out = [b for b in boards if not any(b["kind"] == s["kind"] and b["dir"] == s["dir"] and b["at"][0] == s["at"][0]
                                        and abs(b["at"][1] - s["at"][1]) <= SAME_BOARD for s in seen)]
    return sorted(out + seen, key=lambda b: (b["at"], b["dir"], b["kind"]))


def place_stretches(G, routes, placement, runs, facts):
    """The local rules by place on the edges between their two stops, where OSM posts no speed: [(edge, dir, from,
    to, v)] (dir 0 forward, 1 back), by the timetable's routes that run from one stop straight to the other."""
    stops = placement["stops"]
    out = set()
    for p in facts["places"]:
        for r in routes:
            pieces, s = [], 0.0
            for e, d, a, b in r.get("edges") or ():
                pieces.append((e, d, a, b, s, s + abs(b - a)))
                s += abs(b - a)
            # the route's stops in order: each stop record whose point lies on a piece passed its way
            on = []
            for st in stops:
                pt = st.get("point")
                if not pt:
                    continue
                for e, d, a, b, s0, s1 in pieces:
                    if e == pt[0] and d == st["dir"] and min(a, b) - 1e-6 <= pt[1] <= max(a, b) + 1e-6:
                        on.append((s0 + abs(pt[1] - a), st["name"]))
                        break
            on.sort()
            for (sa, na), (sb, nb) in zip(on, on[1:]):
                if na != p["from"] or nb != p["to"]:
                    continue
                for e, d, a, b, s0, s1 in pieces:
                    lo, hi = max(s0, sa), min(s1, sb)
                    if hi <= lo:
                        continue
                    ta, tb = a + (lo - s0) * d, a + (hi - s0) * d
                    t0, t1 = min(ta, tb), max(ta, tb)
                    # (where OSM posts no speed on the edge)
                    for f, t, v in runs[e]:
                        x0, x1 = max(f, t0), min(t, t1)
                        if x1 > x0 and not v:
                            out.add((e, 0 if d > 0 else 1, r1(x0), r1(x1), p["v"]))
    return sorted(out)


def build(root=ROOT):
    def load(name):
        with open(os.path.join(root, "data", name), encoding="utf-8") as f:
            return json.load(f)
    g = load("city.graph.json")
    G = Graph(g)
    parts = {n: load(f"city.{n}.json") for n in ("curvature", "cant", "speeds", "routes", "placement", "heights")}
    for n, d in parts.items():
        if d.get("graph") != G.build:
            raise SystemExit(f"data/city.{n}.json is of graph {d.get('graph')}, the graph is {G.build}: python -P -E tools/rebuild.py")
    truth = load("truth.json")
    facts = speed_facts(truth)
    curv, K = parts["curvature"]["curvature"], parts["curvature"]["K"]
    cn = parts["cant"]
    cant = [{"step": cn["step"], "unit": cn["unit"], "c": c} for c in cn["cant"]]
    raw = parts["speeds"]["runs"]
    runs = without_own_pieces(G, raw, facts)
    base = base_limits(G, curv, K, cant, runs, facts, facts["curveAccel"])
    gentle = base_limits(G, curv, K, cant, runs, facts, GENTLE_A)
    faced = {}
    fine, count = trackwork(G, facts, faced)
    fast = speed_switches(G, parts["placement"], faced, facts)
    count["speed switches"] = len({x["trunk"] for x in fast})
    places = place_stretches(G, parts["routes"]["routes"], parts["placement"], raw, facts)
    for e, d, a, b, v in places:
        fine[e][d].append([a, b, v])
    known = [f for f in sign_facts.facts(truth) if f["kind"] in sign_facts.SPEED]
    seen, posted, slow = [], [], []
    if known:
        from geo import Frame
        posted, slow, seen = photographed(G, sign_facts.placed(G, known, Frame().xy), facts, faced)
        for lst, new in ((base, posted), (gentle, posted), (fine, slow)):
            for e, d, a, b, v in new:
                lst[e][d].append([a, b, v])
                lst[e][d].sort()
    lp = loops(G)
    count["loop"] = len(lp)
    lists = {x["id"]: x for x in truth.get("operation", {}).get("lists", [])}
    gradients = [x for x in (lists.get("dangerous-gradients") or {}).get("entries", [])
                 if x.get("kind") == "dangerous-gradient" and x.get("from") and x.get("to")]
    boards = signs(G, parts["routes"]["routes"], runs, curv, K, parts["heights"]["z"], parts["placement"]["stops"], gradients)
    boards = with_photographed(boards, seen)
    count["signs"], count["photographed"] = len(boards), len(seen)
    for f in fine:
        for x in f:
            x.sort()
    count["place"] = len(places)
    prov = sources.stamp("edge_limits.py", {"limits": sources.single("tracks", "dtm-di", G.n, "edges")})
    return {"format": FORMAT, "graph": G.build,
            "facts": {k: v for k, v in facts.items() if k != "places"}, "ids": FACTS, "places": facts["places"],
            "ahead": CURVE_AHEAD, "gentleAccel": GENTLE_A, "smallRadius": SMALL_RADIUS,
            "base": base, "gentle": gentle, "fine": fine, "speedSwitches": fast, "loops": [[list(x) for x in p] for p in lp], "signs": boards,
            "photographed": {"base": posted, "fine": slow},   # (the stretches of theirs above, for the check without them)
            "counts": count,
            "provenance": prov, "attribution": sources.attribution(prov)}


# ------------------------------------------------------------------ the speed signs (src/speedSigns.js's rules until #1056)
GENERAL_SIGN = 50      # km/h: `max-speed`, the speed a route runs at with no sign (src/speedSigns.js GENERAL)
MIN_STRETCH = 25       # m: a posted change shorter than this gets no sign
WARN_DROP = 30         # km/h: § 49.15, the warning board where the speed falls by this or more
SERVICE_BRAKE = 0.7    # m/s²: the braking distance (D 1/2 § 2.8)
NEAR_SIGN = 35         # m: a warning this close to another board gives way
SWITCH_GAP = 3.0       # m: forks this near the one before are one place (src/graphRoute.js SWITCH_GAP)
SLIVER = 1.0           # m: a posted piece shorter than this is where OSM's ways join, not a speed
ARROW_REACH = 15       # m past a fork a sign holds for the branch taken (src/speedSigns.js withArrows)
SIGN_KINDS_ARROW = ("restriction", "point", "switchV", "slow")


def braking_distance(v):
    ms = v / 3.6
    return math.ceil(ms * ms / (2 * SERVICE_BRAKE) / 5) * 5


def plan_signs(runs, trackwork, small, gradients):
    """The boards a route takes (src/speedSigns.js planSigns): `runs` [[from, to, km/h]] of the posted speeds along it
    (0: none, the general speed), `trackwork` its switches' and crossings' s, `small` [{from, to, side}] its curves under
    SMALL_RADIUS, `gradients` [{from, to, permille, up}]."""
    out = []

    def on_trackwork(a, b):
        return any(a - NEAR_TRACKWORK < s < b + NEAR_TRACKWORK for s in trackwork)
    signed = []
    for a, b, v in runs:
        v = v or GENERAL_SIGN
        own = v == 15 and on_trackwork(a, b)
        short = b - a < MIN_STRETCH and v != GENERAL_SIGN
        speed = None if own or short else v
        if signed and (speed is None or speed == signed[-1][2]):
            signed[-1][1] = b
            continue
        signed.append([a, b, GENERAL_SIGN if speed is None else speed])
    for (a0, a1, av), (b0, b1, bv) in zip(signed, signed[1:]):
        if bv == av:
            continue
        if bv > GENERAL_SIGN:
            out.append({"kind": "higher", "v": bv, "s": b0})
        elif bv < GENERAL_SIGN:
            out.append({"kind": "restriction", "v": bv, "s": b0})
            if av - bv >= WARN_DROP and b0 > braking_distance(av):
                out.append({"kind": "warning", "digit": bv // 10, "s": b0 - braking_distance(av), "for": b0})
        else:
            out.append({"kind": "higherEnd" if av > GENERAL_SIGN else "end", "s": b0})
    for c in small:
        if not on_trackwork(c["from"], c["to"]):
            out.append({"kind": "smallRadius", "s": c["from"], "curve": c["side"], "v": 15})
    for d in gradients:
        out.append({"kind": "climb" if d["up"] else "descent", "permille": d["permille"], "s": d["from"]})
        out.append({"kind": "climbEnd" if d["up"] else "descentEnd", "permille": d["permille"], "s": d["to"]})
    out.sort(key=lambda g: g["s"])
    kept = []
    for g in out:
        prev = kept[-1] if kept else None
        if prev and g["s"] - prev["s"] < NEAR_SIGN and (g["kind"] == "warning" or prev["kind"] == "warning"):
            if g["kind"] != "warning":
                kept.pop()
                kept.append(g)
            continue
        kept.append(g)
    return kept


class RouteWalk:
    """A route's pieces [(edge, dir, from, to)] over the graph with their s (the edges' own metres), its points and what
    it passes at each node."""

    def __init__(self, G, edges):
        self.G, self.p, s = G, [], 0.0
        for e, d, a, b in edges:
            self.p.append((e, 1 if d > 0 else -1, a, b, s, s + abs(b - a)))
            s += abs(b - a)
        self.length = s
        self.starts = [x[4] for x in self.p]

    def place(self, s):
        """(piece index, edge, t) at s."""
        k = max(0, min(len(self.p) - 1, bisect.bisect_right(self.starts, s) - 1))
        e, d, a, b, s0, s1 = self.p[k]
        return k, e, a + (s - s0) * d

    def at(self, s):
        _, e, t = self.place(max(0.0, min(self.length, s)))
        return self.G.at(e, t)

    def heading(self, s, span):
        a, b = self.at(s - span), self.at(s + span)
        return _unit(b[0] - a[0], b[1] - a[1])

    def exit(self, k):
        e, d = self.p[k][0], self.p[k][1]
        return end_key(e, 1 if d > 0 else 0)

    def entry(self, k):
        e, d = self.p[k][0], self.p[k][1]
        return end_key(e, 0 if d > 0 else 1)


def _angle(u, v):
    c = (u[0] * v[0] + u[1] * v[1]) / ((math.hypot(*u) * math.hypot(*v)) or 1)
    return math.acos(max(-1.0, min(1.0, c)))


def route_inputs(G, w, runs, curv, K, heights, stops, gradient_list):
    """What the sign rule reads along a route: its posted runs, its trackwork's s, its curves under SMALL_RADIUS, its
    listed gradients and its facing switches with the branch taken (src/graphRoute.js facing)."""
    posted = []
    for e, d, a, b, s0, s1 in w.p:
        lo, hi = min(a, b), max(a, b)
        part = []
        for f, t, v in runs[e]:
            x0, x1 = max(f, lo), min(t, hi)
            if x1 > x0 + 1e-9:
                part.append([s0 + (x0 - a) * d, s0 + (x1 - a) * d, v] if d > 0 else [s0 + (a - x1), s0 + (a - x0), v])
        part.sort()
        for x in part:
            if posted and posted[-1][2] == x[2] and abs(posted[-1][1] - x[0]) < 1e-6:
                posted[-1][1] = x[1]
            else:
                posted.append(x)
    # (OSM's slivers where its ways join, under SLIVER m, take the speed before them: a 0.03 m piece of 15 km/h split a
    # 30 km/h stretch of 41 m into two under MIN_STRETCH on line 17 at Hercovka, and its board went)
    joined = []
    for x in posted:
        if joined and (x[1] - x[0] < SLIVER or joined[-1][2] == x[2]):
            joined[-1][1] = x[1]
        else:
            joined.append(list(x))
    posted = joined
    work, facing = [], []
    for k in range(len(w.p) - 1):
        s = w.p[k][5]
        node = G.node_at(w.exit(k))
        if G.kind[node] == "crossing":
            work.append(s)
            continue
        if w.exit(k) in G.switches:
            work.append(s)
            if facing and s - facing[-1]["s"] < SWITCH_GAP:
                continue
            legs = G.switches[w.exit(k)]
            z = next(x for x in legs if x != w.entry(k + 1))
            here, back, ahead = w.at(s), w.at(max(0.0, s - 2)), w.at(s + ALT_LOOK)
            d_in = _unit(here[0] - back[0], here[1] - back[1])
            v_route = (ahead[0] - here[0], ahead[1] - here[1])
            tgt = G.point_along(z >> 1, z & 1, ALT_LOOK)
            v_alt = (tgt[0] - here[0], tgt[1] - here[1])
            cr = d_in[0] * v_route[1] - d_in[1] * v_route[0]
            ca = d_in[0] * v_alt[1] - d_in[1] * v_alt[0]
            facing.append({"s": s, "diverging": _angle(d_in, v_route) > _angle(d_in, v_alt), "side": "left" if cr > ca else "right"})
        elif w.entry(k + 1) in G.switches:
            work.append(s)
    # the curves under SMALL_RADIUS, every 2 m, at least 6 m (src/speedSigns.js smallRadiusCurves): read at the edges'
    # own even metres, so that every route finds a curve at the same place
    small, run = [], None
    for e, d, a, b, s0, s1 in w.p:
        lo, hi = min(a, b), max(a, b)
        ts = [2.0 * i for i in range(math.ceil(lo / 2 - 1e-9), math.floor(hi / 2 + 1e-9) + 1)]
        for t in (ts if d > 0 else ts[::-1]):
            s = s0 + abs(t - a)
            if run and abs(s - run["to"]) < 1e-6:
                continue      # (a node's metre, read on both its edges)
            cv = curv[e]
            k = cv[min(int(t), len(cv) - 1)] if cv else 0
            r = K / k if k else 1e6
            if r < SMALL_RADIUS:
                ha, hb = w.heading(s - 1, 1), w.heading(s + 1, 1)
                if not run:
                    run = {"from": s, "to": s, "turn": 0.0}
                run["to"] = s
                run["turn"] += ha[0] * hb[1] - ha[1] * hb[0]
            elif run:
                if run["to"] - run["from"] >= 6:
                    small.append({"from": run["from"], "to": run["to"], "side": "left" if run["turn"] > 0 else "right"})
                run = None
    if run and run["to"] - run["from"] >= 6:
        small.append({"from": run["from"], "to": run["to"], "side": "left" if run["turn"] > 0 else "right"})
    # the listed dangerous gradients between their stops (src/speedSigns.js locateGradients)
    grads = []
    if gradient_list:
        def height(s):
            _, e, t = w.place(max(0.0, min(w.length, s)))
            z = heights[e] or []
            vals = [(i, v) for i, v in enumerate(z) if v is not None]
            if not vals:
                return 0.0
            f = t / 2.0
            lo = max((x for x in vals if x[0] <= f), default=vals[0], key=lambda x: x[0])
            hi = min((x for x in vals if x[0] >= f), default=vals[-1], key=lambda x: x[0])
            if hi[0] == lo[0]:
                return lo[1] / 1000
            return (lo[1] + (hi[1] - lo[1]) * (f - lo[0]) / (hi[0] - lo[0])) / 1000
        for gr in gradient_list:
            a = next((q for q in stops if q[1] == gr["from"]), None)
            b = next((q for q in stops if q[1] == gr["to"]), None)
            if not a or not b:
                continue
            s0, s1 = min(a[0], b[0]), max(a[0], b[0])
            ln = min(gr.get("length") or s1 - s0, s1 - s0)
            up = (a[0] < b[0]) != bool(gr.get("descending"))
            best, most, s = s0, -math.inf, s0
            while s + ln <= s1 + 0.1:
                dz = (height(s + ln) - height(s)) * (1 if up else -1)
                if dz > most:
                    most, best = dz, s
                s += 10
            # (not rounded to the route's whole metres, as the page's: the 10 m steps run from the stop's own point, the same
            # place on every route)
            grads.append({"from": best, "to": best + ln, "permille": round(gr["gradient"]), "up": up})
    return posted, work, small, grads, facing


def with_arrows(signs, facing):
    """A board within ARROW_REACH m past a facing switch the route leaves by its diverging branch carries its arrow."""
    for g in signs:
        if g["kind"] not in SIGN_KINDS_ARROW:
            continue
        w = next((x for x in facing if x["diverging"] and x["s"] - 2 <= g["s"] <= x["s"] + ARROW_REACH), None)
        if w:
            g["arrow"] = "right" if w["side"] == "right" else "left"
    return signs


def route_stops(w, placement_stops):
    """[(s, name)] of the stops whose point the route passes their way, by s."""
    on = []
    for st in placement_stops:
        pt = st.get("point")
        if not pt:
            continue
        for e, d, a, b, s0, s1 in w.p:
            if e == pt[0] and d == st["dir"] and min(a, b) - 1e-6 <= pt[1] <= max(a, b) + 1e-6:
                on.append((s0 + abs(pt[1] - a), st["name"]))
                break
    return sorted(on)


def signs(G, routes, runs, curv, K, heights, placement_stops, gradient_list):
    """The boards of every timetable route as places: {kind, at [edge, m], dir, from [the end entered by, -1 at a route's
    start], ...}, one record a place and kind, with every end a route that has it came by (a board at a change of the
    posted speed where an edge is entered stands only for the routes that come from a slower or faster track)."""
    out = {}
    for r in routes:
        if not r.get("edges"):
            continue
        w = RouteWalk(G, r["edges"])
        posted, work, small, grads, facing = route_inputs(G, w, runs, curv, K, heights, route_stops(w, placement_stops), gradient_list)
        for g in with_arrows(plan_signs(posted, work, small, grads), facing):
            k, e, t = w.place(g["s"])
            came = w.exit(k - 1) if k else -1
            rec = {x: y for x, y in g.items() if x not in ("s", "for")}
            if "for" in g:
                _, fe, ft = w.place(g["for"])
                rec["for"] = [fe, r1(ft)]
            key = (e, r1(t), w.p[k][1], json.dumps(rec, sort_keys=True))
            if key not in out:
                out[key] = {**rec, "at": [e, r1(t)], "dir": w.p[k][1], "from": set()}
            out[key]["from"].add(came)
    res = []
    for key in sorted(out, key=lambda x: (x[0], x[1], x[2], x[3])):
        x = out[key]
        x["from"] = sorted(x["from"])
        res.append(x)
    return res


# ------------------------------------------------------------------ reading along a route (src/edgeLimits.js's)
def along(lim, pieces, length, key="base"):
    """km/h a metre from 0 to ceil(length) along a route's pieces [[edge, dir, from, to, s0, s1], ...]: `base` (the
    lowest of each metre's stretches, half-open) and `fine` (floor(from) to floor(to)); 99 where none."""
    n = int(math.ceil(length)) + 1
    base, fine = [99.0] * n, [99.0] * n
    for e, d, a, b, s0, s1 in pieces:
        if abs(b - a) < 1e-9 or s1 - s0 < 1e-9:
            continue
        k = (b - a) / (s1 - s0)
        side = 0 if d > 0 else 1

        def s_of(t, a=a, s0=s0, k=k):
            return s0 + (t - a) / k
        for lst, arr, half in ((lim[key][e][side], base, True), (lim["fine"][e][side] if key == "base" else [], fine, False)):
            for f, t, v in lst:
                sa, sb = sorted((s_of(f), s_of(t)))
                if half:
                    m0, m1 = math.ceil(sa - 1e-9), math.ceil(sb - 1e-9) - 1
                else:
                    m0, m1 = math.floor(sa), math.floor(sb)
                for m in range(max(0, m0), min(n - 1, m1) + 1):
                    if v < arr[m]:
                        arr[m] = v
    if key == "base":
        for a, b in loops_on(lim["loops"], pieces):
            for m in range(max(0, math.floor(a)), min(n - 1, math.floor(b + lim["facts"]["past"])) + 1):
                fine[m] = min(fine[m], lim["facts"]["loop"])
    # (a metre no stretch holds half-open, the route's last at its edge's very end: the metre before it)
    for m in range(n):
        if base[m] == 99.0:
            base[m] = base[m - 1] if m else next((v for v in base if v != 99.0), 99.0)
    return base, fine


def loops_on(paths, pieces):
    """[[from, to]] in route metres of the loops' paths the route follows whole, or starts or ends on
    (tools/track_loops.py on_route; src/edgeLimits.js loopsOn)."""
    seq = []
    for e, d, a, b, s0, s1 in pieces:
        d = 1 if d > 0 else -1
        if seq and seq[-1][:2] == [e, d]:
            seq[-1][3] = s1
        else:
            seq.append([e, d, s0, s1])
    out = []
    for path in paths:
        k = len(path)
        for i in range(len(seq)):
            for j in range(k):
                if seq[i][:2] != path[j] or (j and i):
                    continue
                m = 0
                while j + m < k and i + m < len(seq) and seq[i + m][:2] == path[j + m]:
                    m += 1
                if j + m < k and i + m != len(seq):
                    continue
                out.append([seq[i][2], seq[i + m - 1][3]])
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1] + 0.5:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [x for x in merged if x[1] - x[0] > 0.5]


def main():
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args()
    out = build()
    with replacing(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    c = out["counts"]
    nb = sum(len(x) for e in out["base"] for x in e)
    nf = sum(len(x) for e in out["fine"] for x in e)
    print(f"the edges' speed limits ({out['graph']}): {nb} stretches of a curve's or a posted speed both ways, {nf} of "
          f"trackwork ({c['facing']} facing legs, {c['trailing']} trailing, {c['crossing']} crossing ends, {c['place']} by "
          f"place; {c['loop']} loops' paths); {c['signs']} speed boards, {c['photographed']} of them from photos; wrote {os.path.basename(OUT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
