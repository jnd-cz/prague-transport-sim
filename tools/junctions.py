# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's signalled junctions as their controllers read them (#33): per controller its signal groups and the
conflicts between their movements, from the heads of data/city.heads.json (#1035).

    python -P -E tools/junctions.py                  # data/city.junctions.json
    python -P -E tools/junctions.py --ctl j4696978825 # one controller's record, printed; writes nothing

**A controller** is the heads with one `ctl` (#33's note of 2026-12-06, the maintainer's answer: named by the road
junction's lowest OSM node, `j{node}`; tools/street_heads.py). **A signal group** is the heads with one `group`: a tram
or car head alone until the turns and #556's lanes part them, a crossing's two walkers' heads together.

**A group's movements** are its paths from its stop line, in metres of the city frame:
- a tram head's: from `stop` [edge, mm, dir] along the track graph (data/city.graph.json) to each of its `exits`, then
  EXIT_IN m into the exit, the shortest way;
- a car head's: from `stop` along its approach on the road graph (data/city.roads.json) to the junction's node, and on
  to each of its `exits` and EXIT_IN m into it, the shortest way through the junction's nodes; never back the way it
  came;
- a walkers' head's: from its `stop` (the crossing's end) to the end it `faces`.

**A conflict** is two groups whose movements meet: a point of one within the two half widths (WIDTH) of a point of
the other. Each is written as [group a, group b, m from a's stop line, m from b's stop line] where they first meet, the
pair's least such sum over their movements: the distances the controller times its intergreens by (src/junction.js).
Two groups of one crossing's walkers never conflict; a tram or car head's movements that only share their stop edge do
not either (the same queue).

**The stops before a tram head**: each platform a timetable route reaching the head's stop line passes within BEFORE m
before it, [GTFS stop id, m]: the controller times the tram's go to its departure there (the maintainer, #33,
2026-11-26).

**The trolley wire contacts** (`contacts`, the maintainer on #33, 2026-12-08: Prague's tram detectors are contacts on
the trolley wire, anonymous, one pulse per current collector): per tram group, along each timetable route through its
head,
- a check-in (`in`) IN_BACK m before the stop sign of the stop before (BEFORE m at most, the nearest), so that a tram
  standing with its front at the sign has its first collector (4.5 m behind the front) past it and its second, a car
  on, before it (the maintainer on #1195's PR, 2026-12-10, from a photo of Kobylisy: about 6 m; at the sign itself the
  first collector passed it only as the tram left, 277 contacts); on a free track FREE_IN m out, so that the go comes
  before the tram must slow down;
- a check-out (`out`) OUT_PAST m past the farthest point where the group's movement meets another (its rear has
  cleared it), OUT_MIN m past the stop line at least.
Check-ins on one track within SAME m of each other are one, with every group that put one there (two heads at one
stop line: the contact cannot tell which way the tram goes, src/junction.js calls each till the tram checks out).
Check-outs on one track within OUT_SAME m are one, at the farthest: past a merging switch one contact serves both ways
in (Kobylisy, the maintainer). Each is {id, kind, at: [edge, mm, dir], groups}. These are defaults; a place's contacts
are to be set by a review (not yet).
"""
import argparse
import heapq
import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import sources  # noqa: E402
import street_heads as sh  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.junctions.json")
FORMAT = 1
EXIT_IN = 20.0     # m into an exit a movement's path runs
REACH = 120.0      # m: the longest way from a stop line to an exit looked for
STRAIGHT = 60.0    # m on along its own edge where a movement's exit is the edge it stops on
ALONG = 0.9        # |cos| of two paths' headings where they meet: side by side (one queue, a street shared), no conflict
STEP = 0.5         # m between a path's samples
WIDTH = {"tram": 2.6, "car": 2.0, "walk": 3.0}    # m across: a T3's body, a car's, a crossing's stripes
BEFORE = 150.0     # m before a tram head's stop line a platform counts as the stop before it
FREE_IN = 150.0    # m before the stop line a check-in contact lies on a free track (no stop within BEFORE)
IN_BACK = 6.0      # m before the stop's sign a check-in contact lies (the maintainer, #1195's PR: Kobylisy, about 6 m)
OUT_PAST = 15.0    # m past the farthest meeting point of the group's movement the check-out lies (a T3's length)
OUT_MIN = 20.0     # m past the stop line a check-out lies at least
SAME = 3.0         # m on one track within which check-ins are one
OUT_SAME = 25.0    # m on one track within which check-outs are one, at the farthest


def resample(pts, step=STEP):
    """A polyline [(x, y)] as points every `step` m: [(x, y, m from its start, hx, hy)], the heading the way it runs."""
    out = _resample(pts, step)
    res = []
    for i, (x, y, s) in enumerate(out):
        j0, j1 = max(0, i - 1), min(len(out) - 1, i + 1)
        dx, dy = out[j1][0] - out[j0][0], out[j1][1] - out[j0][1]
        L = math.hypot(dx, dy) or 1.0
        res.append((x, y, s, dx / L, dy / L))
    return res


def _resample(pts, step):
    out = [(pts[0][0], pts[0][1], 0.0)]
    s, carry = 0.0, 0.0
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        L = math.hypot(bx - ax, by - ay)
        t = step - carry
        while t <= L:
            out.append((ax + (bx - ax) * t / L, ay + (by - ay) * t / L, s + t))
            t += step
        carry = (carry + L) % step if L else carry
        s += L
    if out[-1][2] < s - 1e-6:
        out.append((pts[-1][0], pts[-1][1], s))
    return out


def piece(pts, cum, f, t):
    """The points of a polyline (cumulative lengths `cum`) from m f to m t, either way."""
    lo, hi = min(f, t), max(f, t)
    inner = [p for p, c in zip(pts, cum) if lo < c < hi]
    out = [point_at(pts, cum, lo)] + inner + [point_at(pts, cum, hi)]
    return out if t >= f else out[::-1]


def point_at(pts, cum, m):
    m = max(0.0, min(cum[-1], m))
    for i in range(1, len(cum)):
        if cum[i] >= m:
            L = cum[i] - cum[i - 1]
            u = 0.0 if L <= 0 else (m - cum[i - 1]) / L
            return (pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u)
    return pts[-1]


class Edges:
    """A graph's edges as polylines with ends: `pts[k]`, `cum[k]`, `a[k]`, `b[k]`, `at[node]` the edges meeting there."""

    def __init__(self, pts, a, b):
        self.pts, self.a, self.b = pts, a, b
        self.cum = []
        for P in pts:
            c = [0.0]
            for (ax, ay), (bx, by) in zip(P, P[1:]):
                c.append(c[-1] + math.hypot(bx - ax, by - ay))
            self.cum.append(c)
        self.at = defaultdict(list)
        for k in range(len(pts)):
            self.at[a[k]].append(k)
            self.at[b[k]].append(k)

    def length(self, k):
        return self.cum[k][-1]

    def out_of(self, node):
        """The edges leaving `node`: [(edge, dir)] (a loop both ways)."""
        out = []
        for k in self.at[node]:
            if self.a[k] == node:
                out.append((k, 1))
            if self.b[k] == node:
                out.append((k, -1))
        return out

    def path(self, stop, exits, avoid_back=False, nodes=None):
        """From `stop` (edge, m, dir) to each exit (edge, dir), the shortest way within REACH m, then EXIT_IN m into the
        exit: {exit: [(x, y)]}. `nodes`: the only nodes it may pass (a junction's); `avoid_back`: not out along the
        stop's own edge the other way."""
        e0, m0, d0 = stop
        out = {}
        for ex, dx in exits:
            if ex == e0 and dx == d0:    # (straight on along its own edge: through the junction, STRAIGHT m)
                end = min(self.length(e0), m0 + STRAIGHT) if d0 > 0 else max(0.0, m0 - STRAIGHT)
                out[(ex, dx)] = piece(self.pts[e0], self.cum[e0], m0, end)
        start = self.b[e0] if d0 > 0 else self.a[e0]
        first = (self.length(e0) - m0) if d0 > 0 else m0
        want = {(ex, dx) for ex, dx in exits if (ex, dx) not in out and not (avoid_back and ex == e0)}
        if not want:
            return out
        best = {start: (first, None)}
        heap = [(first, start)]
        prev = {}
        while heap:
            d, n = heapq.heappop(heap)
            if d > best[n][0] or d > REACH:
                continue
            for k, dk in self.out_of(n):
                if (k, dk) in want and (k, dk) not in out:
                    seq, x = [], n
                    while x != start:
                        seq.append(prev[x])
                        x = self.a[prev[x][0]] if prev[x][1] > 0 else self.b[prev[x][0]]
                    pts = piece(self.pts[e0], self.cum[e0], m0, self.length(e0) if d0 > 0 else 0.0)
                    for k2, d2 in reversed(seq):
                        pts += piece(self.pts[k2], self.cum[k2], 0.0, self.length(k2)) if d2 > 0 else \
                            piece(self.pts[k2], self.cum[k2], self.length(k2), 0.0)
                    L = min(EXIT_IN, self.length(k))
                    pts += piece(self.pts[k], self.cum[k], 0.0, L) if dk > 0 else \
                        piece(self.pts[k], self.cum[k], self.length(k), self.length(k) - L)
                    out[(k, dk)] = pts
                if k == e0:
                    continue
                n2 = self.b[k] if dk > 0 else self.a[k]
                if nodes is not None and n2 not in nodes:
                    continue
                d2 = d + self.length(k)
                if n2 not in best or d2 < best[n2][0]:
                    best[n2] = (d2, n)
                    prev[n2] = (k, dk)
                    heapq.heappush(heap, (d2, n2))
            if len(out) == len(exits):
                break
        return out


def meet(A, B, near):
    """Where two paths (resampled) first meet across each other: (m along A, m along B), the least sum, or None. Points
    where they run side by side, either way (|cos| over ALONG), are no meeting: one queue, or a street the tram shares.
    Nor is where two paths from one stop line, the same way, part (straight on and a turn): till they are `near` apart
    they are one queue, and where they part they leave each other."""
    best = None
    n2 = near * near
    split = -1.0
    if A and B and (A[0][0] - B[0][0]) ** 2 + (A[0][1] - B[0][1]) ** 2 < n2 \
            and A[0][3] * B[0][3] + A[0][4] * B[0][4] >= ALONG:
        split = float("inf")
        for (ax, ay, sa, *_), (bx, by, *_) in zip(A, B):
            if (ax - bx) ** 2 + (ay - by) ** 2 >= n2:
                split = sa
                break
    for ax, ay, sa, ahx, ahy in A:
        if best is not None and sa >= best[0] + best[1]:
            break
        for bx, by, sb, bhx, bhy in B:
            if sa <= split + near and sb <= split + near:
                continue
            if (ax - bx) ** 2 + (ay - by) ** 2 < n2 and abs(ahx * bhx + ahy * bhy) < ALONG \
                    and (best is None or sa + sb < best[0] + best[1]):
                best = (sa, sb)
                break
    return best


def conflicts(groups):
    """[[a, b, m, m]] for every pair of groups whose movements meet (module docstring)."""
    out = []
    for i, ga in enumerate(groups):
        for gb in groups[i + 1:]:
            if ga["kind"] == "walk" and gb["kind"] == "walk":
                continue
            near = (WIDTH[ga["kind"]] + WIDTH[gb["kind"]]) / 2
            hit = None
            for A in ga["paths"]:
                for B in gb["paths"]:
                    m = meet(A, B, near)
                    if m and (hit is None or sum(m) < sum(hit)):
                        hit = m
            if hit is not None:
                out.append([ga["id"], gb["id"], round(hit[0], 1), round(hit[1], 1)])
    return out


def route_at(r, e0, d0, m0):
    """Where a route passes edge e0 the way d0 at m0 along it: m along the route, or None."""
    s = 0.0
    for e, d, f, t in r.get("edges", ()):
        if int(e) == e0 and int(d) == d0 and min(f, t) - 0.5 <= m0 <= max(f, t) + 0.5:
            return s + abs(m0 - f)
        s += abs(t - f)
    return None


def route_point(r, at):
    """The track place m `at` along a route: (edge, m along the edge, dir), or None past its end."""
    s = 0.0
    for e, d, f, t in r.get("edges", ()):
        L = abs(t - f)
        if at <= s + L + 1e-6:
            return int(e), f + (at - s) * (1 if t >= f else -1), int(d)
        s += L
    return None


def stops_before(head, routes, track):
    """The platforms before a tram head's stop line on the routes through it: [[stop id, m]], the nearest first."""
    e0, mm, d0 = head["stop"]
    m0 = mm / 1000.0
    found = {}
    for r in routes:
        at = route_at(r, e0, d0, m0)
        if at is None:
            continue
        for st in r.get("stops", ()):
            if 0 < at - st[1] <= BEFORE:
                found[st[0]] = min(found.get(st[0], 1e9), round(at - st[1], 1))
    return sorted(([k, v] for k, v in found.items()), key=lambda kv: kv[1])


def contacts(groups, heads, routes, conf):
    """The trolley wire contacts of one controller's tram groups (module docstring): [{id, kind, at, groups}]."""
    far = defaultdict(float)
    for a, b, ma, mb in conf:
        far[a] = max(far[a], ma)
        far[b] = max(far[b], mb)
    raw = defaultdict(list)    # (kind, edge, dir) -> [(m, group)]
    for g in groups:
        if g["kind"] != "tram":
            continue
        for h in heads[g["id"]]:
            e0, mm, d0 = h["stop"]
            for r in routes:
                at = route_at(r, e0, d0, mm / 1000.0)
                if at is None:
                    continue
                st = [s for _, s, *_ in r.get("stops", ()) if 0 < at - s <= BEFORE]
                s_in = max(0.0, max(st) - IN_BACK) if st else max(0.0, at - FREE_IN)
                s_out = at + max(OUT_MIN, far[g["id"]] + OUT_PAST)
                for kind, s in (("in", s_in), ("out", s_out)):
                    p = route_point(r, s)
                    if p:
                        raw[(kind, p[0], p[2])].append((p[1], g["id"]))
    out = []
    for (kind, e, d), ms in sorted(raw.items()):
        ms.sort()
        run = [ms[0]]
        for x in ms[1:] + [None]:
            if x is not None and x[0] - run[-1][0] <= (SAME if kind == "in" else OUT_SAME):
                run.append(x)
                continue
            m = sum(y[0] for y in run) / len(run) if kind == "in" else (run[-1][0] if d > 0 else run[0][0])
            out.append({"id": f"{kind}{e}{'+' if d > 0 else '-'}{round(m)}", "kind": kind,
                        "at": [e, round(m * 1000), d], "groups": sorted({y[1] for y in run})})
            run = [x]
    return out


def record(ctl, heads, track, roads, junction_nodes, routes):
    """One controller's record: {ctl, groups: [{id, kind, heads, stop, before?, button?}], conflicts}."""
    by = defaultdict(list)
    for h in heads:
        by[h["group"]].append(h)
    groups = []
    for gid in sorted(by):
        hs = by[gid]
        h = hs[0]
        g = {"id": gid, "kind": h["kind"], "heads": sorted(x["id"] for x in hs)}
        if h["kind"] == "tram":
            e, mm, d = h["stop"]
            paths = track.path((e, mm / 1000.0, d), [tuple(x) for x in h.get("exits", ())])
            g["before"] = stops_before(h, routes, track)
        elif h["kind"] == "car":
            e, mm, d = h["stop"]
            jn = junction_nodes(h)
            paths = roads.path((e, mm / 1000.0, d), [tuple(x) for x in h.get("exits", ())], avoid_back=True,
                               nodes=jn)
        else:
            paths = {"across": [tuple(h["stop"]), tuple(h["faces"])]}    # (both ends' heads: one path)
            if any(x.get("button") for x in hs):
                g["button"] = True
        g["paths"] = [resample(p) for p in paths.values() if len(p) > 1]
        g["moves"] = len(g["paths"])
        groups.append(g)
    conf = conflicts(groups)
    rec = {"ctl": ctl, "groups": [{k: v for k, v in g.items() if k != "paths"} for g in groups], "conflicts": conf}
    cs = contacts(groups, by, routes, conf)
    if cs:
        rec["contacts"] = cs
    return rec


def load(root=ROOT):
    def L(f):
        with open(os.path.join(root, "data", f), encoding="utf-8") as fh:
            return json.load(fh)
    g, R, H, RT = L("city.graph.json"), L("city.roads.json"), L("city.heads.json"), L("city.routes.json")
    if H.get("graph") != g["build"] or R.get("graph") != g["build"]:
        raise SystemExit(f"junctions: city.heads.json is of graph {H.get('graph')}, city.roads.json of {R.get('graph')}, "
                         f"the graph is {g['build']}")
    n = len(g["edges"]["a"])
    track = Edges([track_graph.edge_points(g, i) for i in range(n)], g["edges"]["a"], g["edges"]["b"])
    G = sh.Graph(R)
    roads = Edges([e["pts"] for e in G.edges], [e["a"] for e in G.edges], [e["b"] for e in G.edges])
    node_of = {nid: i for i, nid in enumerate(G.ids)}
    jof = {}
    for ns in R["junctions"]:
        for x in ns:
            jof[x] = set(ns)

    def junction_nodes(h):
        """The nodes of the road junction a car head's approach enters (`car@{way}{+|-}>{node}`)."""
        node = node_of.get(int(h["id"].rsplit(">", 1)[1]))
        return jof.get(node, {node})
    return g, R, H, RT, track, roads, junction_nodes


def build(root=ROOT, only=None, log=print):
    g, R, H, RT, track, roads, junction_nodes = load(root)
    by = defaultdict(list)
    for h in H["heads"]:
        if h.get("ctl") and (only is None or h["ctl"] == only):
            by[h["ctl"]].append(h)
    recs = [record(c, hs, track, roads, junction_nodes, RT["routes"]) for c, hs in sorted(by.items())]
    cs = [c for r in recs for c in r.get("contacts", ())]
    log(f"{len(recs)} controllers, {sum(len(r['groups']) for r in recs)} signal groups, "
        f"{sum(len(r['conflicts']) for r in recs)} conflicts, {len(cs)} contacts "
        f"({sum(c['kind'] == 'in' for c in cs)} in, {sum(c['kind'] == 'in' and len(c['groups']) > 1 for c in cs)} of "
        f"them shared; {sum(c['kind'] == 'out' and len(c['groups']) > 1 for c in cs)} check-outs shared)")
    return {"junctions": recs, "graph": g["build"], "roads": R.get("build")}


def write(res, out=OUT):
    prov = sources.stamp("junctions.py", {"junctions": sources.entry(
        "signals", [len(res["junctions"]), len(res["junctions"])], "controllers")})
    doc = {"format": FORMAT, "graph": res["graph"], "roads": res["roads"], "junctions": res["junctions"],
           "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ctl", help="one controller's record, printed; writes nothing")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = build(only=a.ctl)
    if a.ctl:
        print(json.dumps(res["junctions"], ensure_ascii=False, indent=1))
        return 0
    write(res)
    print(f"wrote {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
