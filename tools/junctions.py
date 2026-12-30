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
  EXIT_IN m into the exit, the shortest way (STRAIGHT m in all where the stop line stands within AT_FORK m before a fork);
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
  before the tram must slow down. A route that begins past that point (a trip from the stop before) puts none: the
  routes that run there do; only where none does, at its start;
- a check-out (`out`) OUT_PAST m past the farthest point where the group's movement meets another (its rear has
  cleared it), OUT_MIN m past the stop line at least.
Check-ins on one track within SAME m of each other are one, with every group that put one there (two heads at one
stop line: the contact cannot tell which way the tram goes, src/junction.js calls each till the tram checks out).
Check-outs on one track within OUT_SAME m are one, at the farthest: past a merging switch one contact serves both ways
in (Kobylisy, the maintainer). Each is {id, kind, at: [edge, mm, dir], groups}. These are defaults; a place's contacts
are to be set by a review (not yet).

**A shared section** (#1218; the maintainer on #1197, 2026-12-11: one controller that lets a direction in only when
the section is empty) is a stretch of SHARE_MIN m or more where the tracks of two opposite directions lie within SHARE m
of each other, so that two trams cannot pass (Letenská's interlaced track at Malostranské náměstí, the only one with
heads on the graph today), or one edge the timetable's routes run both ways. Its **entry heads** are the nearest tram
head before each end on that end's edge, SHARE_HEAD m at most. The controllers of the two entry heads become one
record, named by the first of them (`of`: all of them), and it gets `sections`: [{id, groups: [a, b], enter: [m, m],
leave: [m, m], with, ways}], each entry group's metres from its stop line to where it enters the section and to where
it has left it, and `with`: per entry group the other tram groups of the record whose stop line lies on its way till
WITH_PAST m past the section, [[group, m from the entry's stop line]] (a tram held at one of them stands in the section:
the controller lets it in only in a stage where that one goes too). Each entry group gets an `enter` contact ENTER_PAST m past its stop line (a collector past it is in the
section, till it checks out) and its check-out OUT_PAST m past the section's far end. src/junction.js gives an entry
group its go only while no collector of the other is between the two. A section with no head before an end gets no
controller and is listed (`build`'s log).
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
AT_FORK = 3.0      # m before a fork a tram head stands at it: its paths run STRAIGHT m past its stop line on every leg, as a head's on one
STRAIGHT = 60.0    # m on along its own edge where a movement's exit is the edge it stops on
ALONG = 0.9        # |cos| of two paths' headings where they meet: side by side (one queue, a street shared), no conflict
STEP = 0.5         # m between a path's samples
WIDTH = {"tram": 2.6, "car": 2.0, "walk": 3.0}    # m across: a T3's body, a car's, a crossing's stripes
BEFORE = 150.0     # m before a tram head's stop line a platform counts as the stop before it
FREE_IN = 150.0    # m before the stop line a check-in contact lies on a free track (no stop within BEFORE)
IN_BACK = 6.0      # m before the stop's sign a check-in contact lies (the maintainer, #1195's PR: Kobylisy, about 6 m)
OUT_PAST = 15.0    # m past the farthest meeting point of the group's movement the check-out lies (a T3's length)
OUT_MIN = 20.0     # m past the stop line a check-out lies at least
SHARE = 2.6        # m between two tracks' centre lines under which two trams' bodies meet (a T3's width, WIDTH)
SHARE_MIN = 25.0   # m: the shortest stretch that is a shared section (two tracks crossing at a flat angle share less)
SHARE_GAP = 3.0    # m along a track a stretch's samples may lie apart
SHARE_HEAD = 100.0 # m before a section's end the tram head that guards it may stand
ENTER_PAST = 2.0   # m past an entry head's stop line its `enter` contact lies
WITH_PAST = 30.0   # m past a section's far end a head still holds a tram in it (a 2×T3's length)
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

    def path(self, stop, exits, avoid_back=False, nodes=None, at_fork=0.0):
        """From `stop` (edge, m, dir) to each exit (edge, dir), the shortest way within REACH m, then EXIT_IN m into the
        exit: {exit: [(x, y)]}. `nodes`: the only nodes it may pass (a junction's); `avoid_back`: not out along the
        stop's own edge the other way; `at_fork`: from a stop line this near before the exits' fork the path runs STRAIGHT m
        in all, not EXIT_IN m into the exit (Výtoň under the bridge, #1487: a zebra 32 m past the fork on one leg)."""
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
                    L = min(max(EXIT_IN, STRAIGHT - d) if d <= at_fork else EXIT_IN, self.length(k))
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


def contacts(groups, heads, routes, conf, sections=()):
    """The trolley wire contacts of one controller's tram groups (module docstring): [{id, kind, at, groups}]."""
    far = defaultdict(float)
    for a, b, ma, mb in conf:
        far[a] = max(far[a], ma)
        far[b] = max(far[b], mb)
    entry = set()
    for sec in sections:
        for gid, m in zip(sec["groups"], sec["leave"]):
            far[gid] = max(far[gid], m)
            entry.add(gid)
    raw = defaultdict(list)    # (kind, edge, dir) -> [(m, group)]
    # (a route that begins past where its check-in lies, a trip from the stop before: (group, head) -> its starts. The
    # contact is the other routes', which run there; clamped to its start, at the stop's sign, it was a second contact of
    # the group that a tram standing at the stop had not reached and that called it again as it left: Starý Hloubětín,
    # line 37's route on the city's page stood 26 s for the call by hand, #1195. Put at the start only where no route
    # runs there)
    starts, placed = defaultdict(list), set()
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
                s_in = max(st) - IN_BACK if st else at - FREE_IN
                s_out = at + max(OUT_MIN, far[g["id"]] + OUT_PAST)
                kinds = [("out", s_out)] + ([("enter", at + ENTER_PAST)] if g["id"] in entry else [])
                if s_in >= 0:
                    kinds.append(("in", s_in))
                    placed.add((g["id"], h["id"]))
                else:
                    starts[(g["id"], h["id"])].append(route_point(r, 0.0))
                for kind, s in kinds:
                    p = route_point(r, s)
                    if p:
                        raw[(kind, p[0], p[2])].append((p[1], g["id"]))
    for (gid, hid), ps in starts.items():
        if (gid, hid) not in placed:
            for p in ps:
                if p:
                    raw[("in", p[0], p[2])].append((p[1], gid))
    out = []
    for (kind, e, d), ms in sorted(raw.items()):
        ms.sort()
        run = [ms[0]]
        for x in ms[1:] + [None]:
            if x is not None and x[0] - run[-1][0] <= (OUT_SAME if kind == "out" else SAME):
                run.append(x)
                continue
            m = sum(y[0] for y in run) / len(run) if kind != "out" else (run[-1][0] if d > 0 else run[0][0])
            out.append({"id": f"{kind}{e}{'+' if d > 0 else '-'}{round(m)}", "kind": kind,
                        "at": [e, round(m * 1000), d], "groups": sorted({y[1] for y in run})})
            run = [x]
    return out


def shared_sections(track, routes):
    """The stretches two opposite directions share (module docstring): [{ways: [[edge, dir, m in, m out], [...]],
    length}], `m in` where that way enters the stretch along its edge and `m out` where it has left it."""
    use = defaultdict(set)
    for r in routes:
        for e, d, *_ in r.get("edges", ()):
            use[int(e)].add(int(d))
    out = []
    for e in sorted(use):    # (one edge run both ways: a single track, its whole length)
        if len(use[e]) == 2 and track.length(e) >= SHARE_MIN:
            L = round(track.length(e), 1)
            out.append({"ways": [[e, 1, 0.0, L], [e, -1, L, 0.0]], "length": L})
    cell = 4.0
    grid = defaultdict(list)
    S = {}
    for e in sorted(use):
        S[e] = resample(track.pts[e], 1.0)
        for i, (x, y, *_) in enumerate(S[e]):
            grid[(int(x // cell), int(y // cell))].append((e, i))
    near = defaultdict(list)    # (edge, dir, edge, dir) -> [(m on the first, m on the second)]
    for e in sorted(S):
        for x, y, m, hx, hy in S[e]:
            cx, cy = int(x // cell), int(y // cell)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for e2, j in grid.get((cx + dx, cy + dy), ()):
                        if e2 <= e:
                            continue
                        x2, y2, m2, hx2, hy2 = S[e2][j]
                        if (x - x2) ** 2 + (y - y2) ** 2 >= SHARE * SHARE:
                            continue
                        for d1 in sorted(use[e]):
                            for d2 in sorted(use[e2]):
                                if d1 * d2 * (hx * hx2 + hy * hy2) < -ALONG:
                                    near[(e, d1, e2, d2)].append((m, m2))
    for (e, d1, e2, d2), ms in sorted(near.items()):
        ms.sort()
        run = [ms[0]]
        for x in ms[1:] + [None]:
            if x is not None and x[0] - run[-1][0] <= SHARE_GAP:
                run.append(x)
                continue
            a0, a1 = run[0][0], run[-1][0]
            b0, b1 = min(y[1] for y in run), max(y[1] for y in run)
            if a1 - a0 >= SHARE_MIN:
                way = lambda d, lo, hi: [lo, hi] if d > 0 else [hi, lo]  # noqa: E731
                out.append({"ways": [[e, d1] + [round(v, 1) for v in way(d1, a0, a1)],
                                     [e2, d2] + [round(v, 1) for v in way(d2, b0, b1)]], "length": round(a1 - a0, 1)})
            run = [x]
    return out


def entry_head(way, heads):
    """The tram head that guards a section's end: the nearest before where `way` [edge, dir, m in, m out] enters it, on
    its edge, SHARE_HEAD m back at most (one at the very end counts, 3 m in): (head, m from its stop line to the
    entry), or None."""
    e, d, m_in, _ = way
    best = None
    for h in heads:
        if h["kind"] != "tram" or not h.get("ctl") or h["stop"][0] != e or h["stop"][2] != d:
            continue
        back = (m_in - h["stop"][1] / 1000.0) * d
        if -3.0 <= back <= SHARE_HEAD and (best is None or back < best[1]):
            best = (h, back)
    return best


def sections_of(track, routes, heads, log=print):
    """The shared sections with a head before each end: [{id, heads: [id, id], ctls: [ctl, ctl], groups, enter, leave,
    ways, length}]; the others are logged."""
    out = []
    for sec in shared_sections(track, routes):
        ends = [entry_head(w, heads) for w in sec["ways"]]
        name = "s" + "-".join(f"{w[0]}{'+' if w[1] > 0 else '-'}" for w in sec["ways"])
        if not all(ends):
            log(f"shared section {name}, {sec['length']} m, ways {sec['ways']}: no tram head before "
                f"{'either end' if not any(ends) else 'one end'}, no controller")
            continue
        through = []
        for (h0, back), w in zip(ends, sec["ways"]):
            reach = max(0.0, back) + abs(w[3] - w[2]) + WITH_PAST
            ws = {}
            for h in heads:
                if h["kind"] != "tram" or not h.get("ctl") or h is h0 or h["stop"][0] != w[0] or h["stop"][2] != w[1]:
                    continue
                m = (h["stop"][1] - h0["stop"][1]) / 1000.0 * w[1]
                if 0 < m <= reach and h["ctl"] in [x["ctl"] for x, _ in ends]:
                    ws[h["group"]] = round(m, 1)
            through.append(sorted(([g, m] for g, m in ws.items()), key=lambda x: x[1]))
        out.append({"id": name, "heads": [h["id"] for h, _ in ends], "ctls": [h["ctl"] for h, _ in ends], "with": through,
                    "groups": [h["group"] for h, _ in ends], "enter": [round(max(0.0, b), 1) for _, b in ends],
                    "leave": [round(max(0.0, b) + abs(w[3] - w[2]), 1) for (_, b), w in zip(ends, sec["ways"])],
                    "ways": sec["ways"], "length": sec["length"]})
    return out


def record(ctl, heads, track, roads, junction_nodes, routes, sections=()):
    """One controller's record: {ctl, groups: [{id, kind, heads, stop, before?, button?}], conflicts, sections?, of?}."""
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
            paths = track.path((e, mm / 1000.0, d), [tuple(x) for x in h.get("exits", ())], at_fork=AT_FORK)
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
    if sections:
        rec["of"] = sorted({c for sec in sections for c in sec["ctls"]})
        rec["sections"] = [{k: sec[k] for k in ("id", "groups", "enter", "leave", "with", "ways")} for sec in sections]
    cs = contacts(groups, by, routes, conf, sections)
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
    # (a shared section's two entry heads: one controller, named by the first of theirs)
    secs = sections_of(track, RT["routes"], H["heads"], log)
    one = {}
    for sec in secs:
        cs = sorted({one.get(c, c) for c in sec["ctls"]})
        for c in list(one) + sec["ctls"]:
            if one.get(c, c) in cs:
                one[c] = cs[0]
    by = defaultdict(list)
    for h in H["heads"]:
        c = one.get(h.get("ctl"), h.get("ctl"))
        if c and (only is None or c == one.get(only, only)):
            by[c].append(h)
    recs = [record(c, hs, track, roads, junction_nodes, RT["routes"],
                   [sec for sec in secs if one[sec["ctls"][0]] == c]) for c, hs in sorted(by.items())]
    for sec in secs:
        log(f"shared section {sec['id']}, {sec['length']} m: heads {sec['heads']}, controller {one[sec['ctls'][0]]} "
            f"(of {sorted(set(sec['ctls']))}), enter {sec['enter']} m, leave {sec['leave']} m")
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
