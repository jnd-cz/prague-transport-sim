# SPDX-License-Identifier: AGPL-3.0-or-later
"""One controller per junction area (#33): the areas, their conflicts, intergreens and stages, worked out from the city's
graphs (docs/decisions/2026-12-23-junction-controller.md; src/junctionCore.js runs its plans). The areas are a prototype
beside tools/junctions.py that nothing in the game reads yet. **`--records` is a step of the build:** data/city.plans.json,
a plan for each of today's records on its own (`records`), which the city's page runs with `?core=1` (src/coreProgram.js).

    python -P -E tools/junction_plan.py --records          # data/city.plans.json (tools/rebuild.py's city phase)
    python -P -E tools/junction_plan.py                    # the city's counts
    python -P -E tools/junction_plan.py --at j25972472     # the area that holds a controller of today's, printed
    python -P -E tools/junction_plan.py --out reports/junction-plans.json   # every area's plan
    python -P -E tools/junction_plan.py --far 20 30 40 50 60 100     # the areas by how far a movement is followed (3 min)
    python -P -E tools/junction_plan.py --lefts own        # every left turn over the tracks on a green of its own (or `yield`)

**A movement** is a way past a head's stop line: a tram's along each timetable route through its head
(data/city.routes.json), a car's along each path of its group's lanes (data/city.lanes.json; its road's centre line
where the lanes have none), a walker's across its crossing. It is followed to the next stop line of its own kind, FAR m
at most: past that another signal, or the driver's own sight, answers for it.

**Two movements meet** where their middles come within NEAR m: at an angle, joining into one way, or head on. Two that
start from one stop line are one queue. A meeting is **permitted** (TP 81 App. J, p. 162: such a pair gets no intergreen,
the rule of the road decides) between a car that has turned and the walkers over the street it turns into (a turn is
TURN within BEND m: a street that bends is none), and between opposite streets where one turns left; two lanes of one
approach that join past the junction only have one signal there, and two neighbouring ones whose ways cross (SSZ 5.068's
VB and VD). Two lanes further apart whose ways cross are a conflict, and so are two streets opposite with
nothing but left turns that cross: nobody there would have to give way. A car whose lane lies on the rails is one queue with the tram. Who gives way is in the plan: `soft` the cars that
turn over walkers, `left` the cars that turn left before the street opposite or the trams, or over the lane beside them,
each with the metres to where they meet. Of two streets opposite each may turn left before the other: the group's `turns`
are the connectors its cars turn left on, so one car of every two that meet gives way, and two that both turn pass clear.
A car on the rails is behind the tram or before it, but where a left turn takes it over the tram's way again it gives way
too. Every other meeting is a **conflict**, and a pair with one has the longest
clearance of all its meetings, the permitted ones too. A group with no way past its stop line in the data meets nobody: it
is marked `blind`.

**A left turn has one of three kinds** (the maintainer, #1492, 2026-12-23: it depends on the place). On the **full** green it
goes with the street opposite and the trams beside it, and gives way to them (TP 81 3.3.1.2, the way to prefer). On a green
of its **own**, an arrow, it meets nobody but walkers (3.3.1.1). **Held**, it is on the full green, but its street and the
trams beside it that go the same way do not go together (SSZ 7.163, a fact). `left_kind` reads which: a fact (data/truth.json
`junctionPrograms`), else own where two lanes or more only turn left (3.3.1.2: necessary there), else full, and `assumed`
in the plan. Lanes that only turn left get a group of their own then (`{group}:left`), else the whole street waits with it.

**A junction area** is the controllers of today whose movements meet, joined till none does, but not over a line a fact
draws between them (`junctionPrograms` `apart`: large squares are several junctions, the same answer). What still meets
over it is in the plan (`across`), guarded by nobody. Two records that hold one stop line or one crossing between them are
one junction too (`one_place`), and so are those a fact names (`together`); a crossing both have is one group, whose other
name is in the plan (`also`), so its heads show one thing. Named by the first `j` of
them (the maintainer, #33, 2026-12-06: the junction's lowest OSM node), `of` holds them all.

**An intergreen** (TP 81 App. J: tm = tv - tn + tb, whole seconds, table J3) runs from the end of one group's green to the
start of the other's, the longest over every point where their movements are within reach of each other. A tram's speeds are
the table's, never above the game's own limit there (data/city.limits.json). At least the amber (a tram's warning), and
AMBER + 1 s from a car to a walker (p. 162).

**Stages** are sets of groups with no conflict: the fewest that hold every group (TP 81 3.3.2: as few as will do), each
filled up with whatever else fits, in the order that loses the least time between them (3.3.3).
"""
import argparse
import gzip
import itertools
import json
import math
import os
import sys
import zlib
from collections import Counter, defaultdict

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import city_lanes as cl  # noqa: E402
import junctions as jn  # noqa: E402
import sources  # noqa: E402
from atomic import replacing  # noqa: E402
from track_graph import edge_points  # noqa: E402

ROOT = jn.ROOT
OUT = os.path.join(ROOT, "data", "city.plans.json")
FORMAT = 1
STEP = 0.5                          # m between a path's samples
FAR = {"tram": 60.0, "car": 60.0}   # m a movement is followed with no signal of its own before (measured: the record)
NEAR = {("tram", "tram"): 2.6, ("car", "tram"): 2.3, ("tram", "walk"): 2.8, ("car", "car"): 2.0, ("car", "walk"): 2.5}
JOINED = 1.2                        # m between two middles that run one way: they are on one track or lane
ALONG = 0.9                         # |cos| of two headings: side by side
TURN = math.radians(40)             # a car's turn (tools/city_lanes.py TURN)
BEND = 20.0                         # m a turn is made in: a street that bends so far in more is driven straight on
OPPOSED = -0.7                      # cos of two approaches' headings: streets opposite each other
LEVEL, SIDE = 12.0, 12.0            # m along and across between two stop lines of one approach
BESIDE = 4.5                        # m between the stop lines of two lanes with none between them
ROUND = math.radians(150)           # a turn by more: right round, or a sharp one to the other side (bend)
ANGLE, PAST = math.cos(math.radians(20)), 8.0    # two ways cross: at over 20 degrees, and still apart PAST m on
WALK = 1.4                          # m/s (J3)
CAR = (9.7, 7.0)                    # m/s straight on, turning (J3)
TRAM_IN, TRAM_OUT = 7.0, 9.7        # m/s entering and clearing on straight track (J3)
START_UP, PULL = 2.0, 1.0            # s from a tram's go to its start, m/s2 it starts with (ours)
LENGTH = {"tram": 15.0, "car": 5.0}    # m (J3; 15 m for every tram, p. 162)
CAR_SAFE = 2.0                      # s (J3)
AMBER = 3                           # s after a car's green (3.3.8); the tram's end-of-go warning lasts as long
MIN_GREEN = 5                       # s, every kind (3.3.8)
ACROSS = 2 / 3                      # of a crossing walked in its least green (3.3.8, 7.3)
CYCLES = {1: 60, 2: 60, 3: 80}      # s a program of that many stages aims at, else CYCLE (3.3.6: best 50-80, most 100)
CYCLE = 90
LEFTS = {"own": "own", "yield": "full"}    # --lefts: one kind for every left turn, to measure
ORDER = 7                           # stages up to which every order is tried
ALONE = (AMBER + 1, 5)              # s from a lone tram head's go to the cross street's green and back (`plan`)
ON_DEMAND = 5.0                     # m from both stop lines to where a lone head's trams and its walkers meet (src/cityJunctions.js ALONE_MEET)
SETTLE = 3                          # s after an entry's warning before a shared section's other entry may go: a tram that passed as its go
                                    # ended has reached the contact that counts it in (src/junction.js SETTLE)
TRACK = 1.5                         # m across: two tram stop lines within it are on one track
TWIN = 2.5                          # m: two crossings whose ends are this near are one
PEAK = 0.03                         # of the feed's trips in a weekday's busiest hour (16,252 in it, 7,302 on Tuesday 2026-10-27, 16-17 h)
HEADWAY, USED = 8.0, 0.65           # s between two trams over a stop line; of a go that trams with no preference may need (ours)
CLOSE = 25.0                        # m from both stop lines: a meeting in the junction itself (for the measurements)
COVERS = 300                        # least covers compared


# ---------------------------------------------------------------- the movements

def sampled(pts):
    """[x, y, m, hx, hy] rows every STEP m of a polyline, or None."""
    p = np.asarray(pts, dtype=float)
    if len(p) < 2:
        return None
    p = p[np.concatenate([[True], np.hypot(*np.diff(p, axis=0).T) > 1e-6])]
    if len(p) < 2:
        return None
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    s = np.arange(0, cum[-1] + 1e-9, STEP)
    x, y = np.interp(s, cum, p[:, 0]), np.interp(s, cum, p[:, 1])
    a, b = np.maximum(s - 1.0, 0), np.minimum(s + 1.0, cum[-1])
    hx, hy = np.interp(b, cum, p[:, 0]) - np.interp(a, cum, p[:, 0]), np.interp(b, cum, p[:, 1]) - np.interp(a, cum, p[:, 1])
    n = np.hypot(hx, hy)
    n[n == 0] = 1
    return np.stack([x, y, s, hx / n, hy / n], axis=1)


def cut(p, m):
    """A polyline's first m metres."""
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    m = min(m, cum[-1])
    return np.vstack([p[cum < m - 1e-6], [[np.interp(m, cum, p[:, 0]), np.interp(m, cum, p[:, 1])]]])


class Lanes:
    """The lane file's paths: from a lane's stop place over the junction's connectors into the lanes past it."""

    def __init__(self, C, R):
        self.C, self.L = C, C["lanes"]
        E = R["edges"]
        lay = {e: C["laid"]["p"][i] for i, e in enumerate(C["laid"]["edge"])} if C.get("laid") else {}
        memo = {}

        class Points(dict):
            def __missing__(s, e):
                s[e] = cl.laid(lay[e]) if e in lay else cl.points(E["xy"][e])
                return s[e]
        self.P = Points()

        def frames(e, n):
            if (e, n) not in memo:
                memo[(e, n)] = cl.station_frame(self.P[e], n)
            return memo[(e, n)]
        self.frames = frames
        self.stop = {ln: mm / 1000.0 for ln, mm in C["stops"]}
        self.group = {ln: C["groups"][g] for ln, g in C["group"]}
        self.of = defaultdict(list)
        for ln, g in self.group.items():
            self.of[g].append(ln)
        self.out = defaultdict(list)     # (lane, the way it is driven) -> [(list, path, next lane, its way)]
        for name in ("connectors", "joins"):
            J = C[name]
            for i, (a, b) in enumerate(zip(J["a"], J["b"])):
                f = J["c"][5 * i + 4]
                self.out[(a, 1 if f & 1 else -1)].append((name, i, b, -1 if f & 2 else 1))
        self.knots = {name: {k[0]: k[1:] for k in C[name].get("k", ())} for name in ("connectors", "joins")}
        self._line = {}

    def line(self, ln, way):
        if ln not in self._line:
            self._line[ln] = cl.drive_line(self.L, ln, self.P, self.frames, self.L["from"][ln] / 100, self.L["to"][ln] / 100)
        q = self._line[ln]
        return q if way > 0 else q[::-1]

    def back(self, ln, way):
        """The metres from a lane's stop line to its end."""
        end = (self.L["to"][ln] if way > 0 else self.L["from"][ln]) / 100
        return max(0.0, (end - self.stop.get(ln, end)) * way)

    def curve(self, name, i, A, B):
        """A path's cubic pieces from A to B (tools/city_lanes.py `connectors`, `k`)."""
        c = self.C[name]["c"][5 * i:5 * i + 4]
        z = np.zeros(2)
        kn, k = [(A, z, np.asarray(c[:2]) / 10)], self.knots[name].get(i, ())
        for j in range(0, len(k) - 5, 6):
            kn.append((np.asarray(k[j:j + 2]) / 100, np.asarray(k[j + 2:j + 4]) / 10, np.asarray(k[j + 4:j + 6]) / 10))
        kn.append((B, -np.asarray(c[2:4]) / 10, z))
        t = np.linspace(0, 1, 13)[:, None]
        return np.vstack([(1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * (a + ao) + 3 * (1 - t) * t ** 2 * (b - bi) + t ** 3 * b
                          for (a, _, ao), (b, bi, _) in zip(kn, kn[1:])])

    def paths(self, ln, far):
        """Every path from lane ln's stop line to the next one, `far` m at most: [(points, the
        connectors on it, [(m, from lane, to lane)])]."""
        L, way = self.L, self.L["dir"][ln] or 1
        q = self.line(ln, way)
        if len(q) < 2:
            return []
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        s0 = max(0.0, cum[-1] - self.back(ln, way))
        head = q[-1:] if s0 >= cum[-1] - 1e-6 else \
            np.vstack([[np.interp(s0, cum, q[:, 0]), np.interp(s0, cum, q[:, 1])], q[cum > s0 + 1e-6]])
        out = []

        def on(ln, way, pts, seen, by=()):
            went = False
            for name, i, b, wb in self.out.get((ln, way), ()):
                nb = self.line(b, wb) if b not in seen and L["kind"][b] <= 1 else ()
                if len(nb) < 2:
                    continue
                went = True
                p = np.vstack([pts, self.curve(name, i, pts[-1], nb[0])[1:], nb[1:]])
                over = (*by, (float(np.hypot(*np.diff(pts, axis=0).T).sum()), ln, b))
                m = float(np.hypot(*np.diff(p, axis=0).T).sum())
                stop = m - self.back(b, wb) if b in self.stop and b in self.group else None
                if stop is not None or m >= far:
                    out.append((cut(p, min(far, m if stop is None else stop)), over))
                else:
                    on(b, wb, p, seen | {b}, over)
            if not went and len(pts) > 1:
                out.append((pts, by))
        on(ln, way, head, {ln})
        return out


def tram_ways(h, routes_at, track, stops_on, far):
    """A tram head's ways on along the timetable's routes to the next tram head, `far` m at most: {((edge, dir), ...):
    [(edge, dir, from m, to m)]}."""
    e0, mm, d0 = h["stop"]
    m0 = mm / 1000.0
    out = {}
    for r, k in routes_at.get((e0, d0), ()):
        _, _, f, t = r["edges"][k]
        if not min(f, t) - 0.5 <= m0 <= max(f, t) + 0.5:
            continue
        ps, left = [], far
        for j in range(k, len(r["edges"])):
            e, d, f, t = r["edges"][j]
            e, d = int(e), int(d)
            a = m0 if j == k else f
            ends = [m for m in stops_on.get((e, d), ()) if (m - a) * d > (1.0 if j == k else 0.0) and (t - m) * d >= 0]
            b = min(ends, key=lambda m: (m - a) * d) if ends else t
            last = bool(ends) or abs(b - a) >= left
            if abs(b - a) > left:
                b = a + left * d
            ps.append((e, d, a, b))
            left -= abs(b - a)
            if last:
                break
        out[tuple((e, d) for e, d, _, _ in ps)] = ps
    return out


def tram_limit(limits, pieces, n):
    """The game's limit (m/s) at each of a tram path's n samples (data/city.limits.json: the curves, the points)."""
    s, v = np.arange(n) * STEP, np.full(n, 99.0)
    at = 0.0
    for e, d, a, b in pieces:
        on = (s >= at - 1e-6) & (s <= at + abs(b - a) + 1e-6)
        m = a + (s[on] - at) * d
        w = np.full(len(m), 99.0)
        for kind in ("base", "fine"):
            for f, t, k in limits[kind][e][0 if d > 0 else 1]:
                hit = (m >= f) & (m <= t)
                w[hit] = np.minimum(w[hit], k)
        v[on] = np.minimum(v[on], w)
        at += abs(b - a)
    return v / 3.6


def programs(root=ROOT):
    """What is known of single junctions' programs (data/truth.json `junctionPrograms`): [{id, group, left: own | full | held}] a
    street's left turns, by today's car group; [{id, apart: [[controller]]}] the junctions a square is; [{id, together:
    [controller]}] what is one junction; [{id, prefer: 0, controllers}] where trams have no preference; [{id, lead: [[tram group,
    the next junction's]]}] neighbours timed so that a tram passes both in one go."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        return json.load(f).get("junctionPrograms", {}).get("facts", [])


def left_kind(turns, said=None, why="fact"):
    """(own, full or held, why) for a street's left turns, or None where it has none. turns: per lane, whether each of its ways
    is a left turn; said: a fact's word, or (why: "all") the one asked for every street."""
    if not any(map(any, turns)):
        return None
    if said:
        return said, why
    return ("own", "two lanes") if sum(map(all, turns)) >= 2 else ("full", "assumed")


def left_turns(groups, facts=(), lefts=None):
    """Each street's left turns, their kind written on its group (`left`, `why`). On a green of their own, the lanes that
    only turn left leave the group for one of theirs, `{group}:left`; where they share their lane with another way, the
    whole street has that green."""
    said = {f["group"]: f["left"] for f in facts if f.get("left")}
    if set(said) - set(groups):
        raise ValueError(f"junction_plan: no such group in junctionPrograms: {sorted(set(said) - set(groups))}")
    for i, G in list(groups.items()):
        if G["kind"] != "car" or not G["paths"]:
            continue
        by = defaultdict(list)
        for k, p in zip(G["lane"], G["paths"]):
            by[k].append(bend(p) > TURN)
        word = (LEFTS[lefts], "all") if lefts else (said.get(i), "fact")
        got = left_kind(list(by.values()), *word)
        if not got:
            continue
        only = {k for k, v in by.items() if all(v)}
        if got[0] == "own" and only and len(only) < len(by):
            n = [k in only for k in G["lane"]]
            over = G.get("over") or [()] * len(n)
            groups[f"{i}:left"] = {**G, "id": f"{i}:left", "paths": [p for p, x in zip(G["paths"], n) if x], "lanes": len(only),
                                   "lane": [k for k, x in zip(G["lane"], n) if x], "over": [k for k, x in zip(over, n) if x], "left": "own", "why": got[1]}
            G.update(paths=[p for p, x in zip(G["paths"], n) if not x], lane=[k for k, x in zip(G["lane"], n) if not x],
                     over=[k for k, x in zip(over, n) if not x], lanes=G["lanes"] - len(only))
            got = left_kind([v for k, v in by.items() if k not in only], *word)
        if got:
            G["left"], G["why"] = got
    return groups


def after_go(m):
    """s from a tram's go to its front at the next stop line, m on: it starts from a stand, START_UP s after the go."""
    v = TRAM_IN
    return START_UP + (math.sqrt(2 * m / PULL) if m < v * v / 2 / PULL else v / PULL + (m - v * v / 2 / PULL) / v)


def told(facts, ars, groups):
    """What facts say of whole junctions, for their plans: ({area: prefer}, {area: [[tram group, the next area, its tram group,
    s]]}). A name no area has is an error: the facts are of another build."""
    at = {c: a for a, v in ars.items() for c in v["of"]}
    prefer, leads = {}, defaultdict(list)
    for f in facts:
        if "prefer" in f:
            for c in f["controllers"]:
                if c not in at:
                    raise ValueError(f"junction_plan: {f['id']}: no controller {c}")
                prefer[at[c]] = f["prefer"]
        for a, b in f.get("lead", ()):
            if not {a, b} <= set(groups):
                raise ValueError(f"junction_plan: {f['id']}: no such group in {[a, b]}")
            A, B = groups[a], groups[b]
            if at[A["ctl"]] == at[B["ctl"]]:
                raise ValueError(f"junction_plan: {f['id']}: {a} and {b} are one junction's")
            leads[at[A["ctl"]]].append([a, at[B["ctl"]], b, round(after_go(math.dist(A["paths"][0][0, :2], B["paths"][0][0, :2])))])
    return prefer, leads


def one_place(groups):
    """What two groups are one place: crossings that lie on each other become one group (the other's id in its `also`), and
    the records that hold them, or one tram stop line, are one junction's (`with`, a group's: the other controllers)."""
    ids = sorted(i for i, G in groups.items() if G["kind"] in ("walk", "tram") and G["paths"])
    at = np.array([groups[i]["paths"][0][0, :2] for i in ids] + [groups[i]["paths"][0][-1, :2] for i in ids])
    for x, y in sorted({tuple(sorted((a % len(ids), b % len(ids)))) for a, b in cKDTree(at).query_pairs(4.0)} if ids else ()):
        a, b = groups.get(ids[x]), groups.get(ids[y])
        if x == y or not a or not b or a["kind"] != b["kind"]:
            continue
        A, B = a["paths"][0], b["paths"][0]
        if a["kind"] == "walk":
            near = lambda p, q: math.hypot(*(p[:2] - q[:2])) <= TWIN  # noqa: E731
            if not (near(A[0], B[0]) and near(A[-1], B[-1]) or near(A[0], B[-1]) and near(A[-1], B[0])):
                continue
            a["also"] = sorted({*a.get("also", ()), ids[y], *b.get("also", ())})
            if a.get("button") and not b.get("button"):    # (it goes by itself for the one, so for both)
                del a["button"]
            del groups[ids[y]]
        elif (A[0, 3] * B[0, 3] + A[0, 4] * B[0, 4] < ALONG or math.hypot(*(B[0, :2] - A[0, :2])) > 4.0
              or abs((B[0, 0] - A[0, 0]) * A[0, 4] - (B[0, 1] - A[0, 1]) * A[0, 3]) > TRACK):
            continue
        a["with"] = sorted({*a.get("with", ()), b["ctl"], *b.get("with", ())} - {a["ctl"]})
    return groups


def movements(far=None, log=print, lefts=None, facts=None):
    """Every signal group of the city with its movements: {group id: {id, kind, ctl, heads, paths, limits (a tram's),
    ways (a tram's edges), lanes, lane and over (of each path of a car's, the lane it starts in, its connectors), left and why (left_turns), trips, button}}."""
    far = {**FAR, **(far or {})}
    g, R, H, RT, track, roads, junction_nodes = jn.load()

    def load(name):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            return json.load(f)
    C, V = load("city.lanes.json"), load("city.limits.json")
    if C["roads"] != R["build"] or V["graph"] != g["build"]:
        raise SystemExit("junction_plan: data/city.lanes.json or city.limits.json is of another build (tools/rebuild.py's city phase)")
    lanes = Lanes(C, R)
    routes_at, stops_on = defaultdict(list), defaultdict(list)
    for r in RT["routes"]:
        for k, (e, d, *_) in enumerate(r.get("edges", ())):
            routes_at[(int(e), int(d))].append((r, k))
    for h in H["heads"]:
        if h["kind"] == "tram" and h.get("ctl"):
            stops_on[(h["stop"][0], h["stop"][2])].append(h["stop"][1] / 1000.0)
    groups, src = {}, Counter()
    for h in H["heads"]:
        if not h.get("ctl"):
            continue
        gid = h["group"]
        G = groups.setdefault(gid, {"id": gid, "kind": h["kind"], "ctl": h["ctl"], "heads": [], "paths": [], "limits": [],
                                    "ways": [], "lanes": 0, "lane": [], "over": [], "trips": 0})
        G["heads"].append(h["id"])
        if h["kind"] == "tram":
            e, mm, d = h["stop"]
            ways = tram_ways(h, routes_at, track, stops_on, far["tram"])
            G["trips"] = sum(r.get("trips", 0) for r, k in routes_at.get((e, d), ())
                             if min(r["edges"][k][2:4]) - 0.5 <= mm / 1000 <= max(r["edges"][k][2:4]) + 0.5)
            for seq, ps in ways.items():
                q = sampled([p for e, _, a, b in ps for p in jn.piece(track.pts[e], track.cum[e], a, b)])
                if q is not None:
                    G["paths"].append(q), G["limits"].append(tram_limit(V, ps, len(q))), G["ways"].append(seq)
            if not ways:    # (no route of the timetable: its exits)
                for (x, dx), p in track.path((e, mm / 1000.0, d), [tuple(x) for x in h.get("exits", ())]).items():
                    q = sampled(p)
                    if q is not None:    # (the lowest limit of the two edges, all the way)
                        low = min(k for i, di in ((e, d), (x, dx)) for kind in ("base", "fine") for *_, k in [(99.0,), *V[kind][i][0 if di > 0 else 1]])
                        G["paths"].append(q), G["limits"].append(np.full(len(q), low / 3.6)), G["ways"].append(((e, d), (x, dx)))
            src["tram: routes" if ways else "tram: exits"] += 1
        elif h["kind"] == "car":
            ps = [(ln, *p) for ln in lanes.of.get(gid, ()) for p in lanes.paths(ln, far["car"])]
            G["lanes"] = len(lanes.of.get(gid, ())) or h.get("lanes") or 1
            src["car: lanes" if ps else "car: roads"] += 1
            if not ps:
                e, mm, d = h["stop"]
                ps = [(None, p, ()) for p in roads.path((e, mm / 1000.0, d), [tuple(x) for x in h.get("exits", ())], avoid_back=True,
                                                    nodes=junction_nodes(h)).values()]
            for ln, p, over in ps:
                q = sampled(p)
                if q is not None:
                    G["paths"].append(q), G["lane"].append(ln), G["over"].append(over)
        else:
            if h.get("button"):
                G["button"] = True
            if not G["paths"]:
                q = sampled([tuple(h["stop"]), tuple(h["faces"])])
                G["paths"] += [q] if q is not None else []
                src["walk"] += 1
    log(f"{len(groups)} signal groups; their movements from {dict(src)}")
    return left_turns(one_place(groups), programs() if facts is None else facts, lefts)


# ---------------------------------------------------------------- where they meet, and how long one clears for the other

def bend(A, i=-1):
    """The turn made from the stop line to sample i, radians, left positive. One right round is told from a sharp one to the
    other side by the way it went."""
    a, b = A[0], A[i]
    r = math.atan2(a[3] * b[4] - a[4] * b[3], a[3] * b[3] + a[4] * b[4])
    if abs(r) > ROUND:
        h = np.unwrap(np.arctan2(A[:i % len(A) + 1, 4], A[:i % len(A) + 1, 3]))
        r = math.copysign(abs(r) if (h[-1] - h[0]) * r > 0 else 2 * math.pi - abs(r), h[-1] - h[0])
    return r


def meet(A, B, near, walk=False, joins=False):
    """The samples of two movements within reach of each other: a boolean matrix (A's x B's), or None where they do not
    meet: they never come near, or run side by side, or leave one stop line together. `joins`: they are known to end on
    one track."""
    d2 = (A[:, None, 0] - B[None, :, 0]) ** 2 + (A[:, None, 1] - B[None, :, 1]) ** 2
    hit = d2 < near * near
    if not hit.any():
        return None
    dot = A[:, None, 3] * B[None, :, 3] + A[:, None, 4] * B[None, :, 4]
    if not joins and hit[0, 0] and dot[0, 0] >= ALONG:
        return None
    if walk:
        return hit
    cross, one = hit & (np.abs(dot) < ALONG), (d2 < JOINED ** 2) & (np.abs(dot) >= ALONG)
    return hit if cross.any() or one.any() else None


def again(A, B, near):
    """As `meet`, for two that leave one stop line together: where their ways cross after they were apart, or None."""
    hit = (A[:, None, 0] - B[None, :, 0]) ** 2 + (A[:, None, 1] - B[None, :, 1]) ** 2 < near * near
    i, j = (int(np.argmin(hit.any(axis=k))) for k in (1, 0))    # (the first sample of each with nothing of the other near)
    hit[:i], hit[:, :j] = False, False
    dot = A[:, None, 3] * B[None, :, 3] + A[:, None, 4] * B[None, :, 4]
    return hit if i and j and (hit & (np.abs(dot) < ALONG)).any() else None


def first(A, B, hit):
    """Where two movements first meet: (sample of A, of B), the least way from both stop lines."""
    S = np.where(hit, A[:, None, 2] + B[None, :, 2], 1e9)
    return np.unravel_index(np.argmin(S), S.shape)


def one_approach(a, b):
    """Whether two car stop lines (path rows) are one street's: side by side, driven one way."""
    d = b[0] - a[0], b[1] - a[1]
    along, over = d[0] * a[3] + d[1] * a[4], d[0] * a[4] - d[1] * a[3]
    return a[3] * b[3] + a[4] * b[4] >= ALONG and abs(along) < LEVEL and abs(over) < SIDE


def turned(A, i):
    """Whether a car has turned by sample i: TURN away from its stop line's way, and as much of it within BEND m."""
    if abs(bend(A, i)) <= TURN:
        return False
    h = np.unwrap(np.arctan2(A[:i + 1, 4], A[:i + 1, 3]))
    return any(np.abs(h[k:] - h[:-k]).max() > TURN for k in range(1, min(int(BEND / STEP), len(h) - 1) + 1))


def crosses(A, B):
    """Whether two ways cross, not join: their middle lines do at an angle, and are apart again PAST m on."""
    p, r, q, s = A[:-1, None, :2], np.diff(A[:, :2], axis=0)[:, None], B[None, :-1, :2], np.diff(B[:, :2], axis=0)[None]
    x, d = r[..., 0] * s[..., 1] - r[..., 1] * s[..., 0], q - p
    with np.errstate(divide="ignore", invalid="ignore"):
        t, u = (d[..., 0] * s[..., 1] - d[..., 1] * s[..., 0]) / x, (d[..., 0] * r[..., 1] - d[..., 1] * r[..., 0]) / x
    for i, j in zip(*np.nonzero((np.abs(x) > 1e-9) & (t >= 0) & (t < 1) & (u >= 0) & (u < 1))):
        a = A[min(i + int(PAST / STEP), len(A) - 1)]
        if abs(A[i, 3] * B[j, 3] + A[i, 4] * B[j, 4]) < ANGLE and np.hypot(B[:, 0] - a[0], B[:, 1] - a[1]).min() > JOINED:
            return True
    return False


def permitted(ka, A, i, kb, B, j, left=(None, None), queue=False):
    """Whether two movements that meet may go together, one giving way by the rule of the road (TP 81 p. 162). left: the kind of
    A's group's left turns, of B's. queue: a car and a tram that left one stop line, one behind the other."""
    if ka == "car" and kb == "walk":
        return turned(A, i)
    if ka == "walk" and kb == "car":
        return turned(B, j)
    if ka == kb == "car" and one_approach(A[0], B[0]):
        return math.hypot(B[0][0] - A[0][0], B[0][1] - A[0][1]) <= BESIDE or not crosses(A, B)
    if ka == kb == "car":
        turns = [bend(X) > TURN for X in (A, B)]
        return A[0][3] * B[0][3] + A[0][4] * B[0][4] < OPPOSED and any(turns) and not any(t and k == "own" for t, k in zip(turns, left))
    if {ka, kb} == {"car", "tram"}:    # (a left turn over the tracks beside it, trams either way)
        C, T, kind = (A, B, left[0]) if ka == "car" else (B, A, left[1])
        if queue:
            return kind != "own"
        same = C[0][3] * T[0][3] + C[0][4] * T[0][4] > 0
        return kind != "own" and not (kind == "held" and same) and bend(C) > TURN and abs(C[0][3] * T[0][3] + C[0][4] * T[0][4]) > -OPPOSED and abs(bend(T)) < TURN
    return False


def gives_way(A, B):
    """Which of two permitted car movements gives way (0 A, 1 B): the left turn before the street opposite, the sharper turn
    of two neighbouring lanes whose ways cross; or None: lanes of one approach that join, two left turns opposite each
    other, which pass clear by the rule."""
    if one_approach(A[0], B[0]):
        return int(abs(bend(B)) > abs(bend(A))) if crosses(A, B) else None
    a, b = bend(A) > TURN, bend(B) > TURN
    return None if a == b else 0 if a else 1


def times(G, k):
    """Movement k of group G: (s from the start of its green its front is at each sample, s from the end of its green its
    rear has left it, the safety time in that)."""
    A, kind = G["paths"][k], G["kind"]
    m = A[:, 2]
    if kind == "walk":    # (from either kerb)
        return np.minimum(m, m[-1] - m) / WALK, np.maximum(m, m[-1] - m) / WALK
    if kind == "car":
        v = CAR[1] if any(abs(bend(A, i)) > TURN for i in range(0, len(A), 4)) or abs(bend(A)) > TURN else CAR[0]
        return m / v, (m + LENGTH["car"]) / v + CAR_SAFE
    vi, vo = np.minimum(TRAM_IN, G["limits"][k]), np.minimum(TRAM_OUT, G["limits"][k])
    more = int(LENGTH["tram"] / STEP)
    ti = np.concatenate([[0], np.cumsum(STEP / vi[:-1])])
    to = np.concatenate([[0], np.cumsum(STEP / np.concatenate([vo, np.full(more, vo[-1])]))])
    kmh = vo[0] * 3.6
    return ti, to[more:more + len(A)] + (0 if kmh < 15.5 else 1 if kmh < 20.5 else 2 if kmh < 25.5 else 3)


def seconds(t):
    """Whole seconds: under 0.3 s over down, else up; none negative (TP 81 J.1.4)."""
    return max(0, math.ceil(t - 0.3 - 1e-9))


def least(a, b):
    """The least intergreen from kind a to kind b: nobody starts in another's amber or warning."""
    return 0 if a == "walk" else AMBER + (1 if a == "car" and b == "walk" else 0)


def turns(G, ways=None):
    """The connectors a car group's cars turn on, [[lane, lane]], by the lanes the traffic knows them by: that on which each
    way that turns left has turned for good; or each of `ways` (numbers of paths), to either side. [] where only the
    streets are known."""
    out = set()
    for k, (p, over) in enumerate(zip(G["paths"], G.get("over") or ())):
        if not over or (k not in ways if ways is not None else bend(p) <= TURN):
            continue
        a = np.array([bend(p, i) for i in range(len(p))]) * (1 if bend(p) > 0 else -1)
        i = int(np.nonzero(np.append(a <= min(TURN, a[-1] / 2), True)[:-1])[0][-1]) + 1
        out.add(max((c for c in over if c[0] <= p[min(i, len(p) - 1), 2]), default=over[0])[1:])
    return [list(x) for x in sorted(out)]


def pairs(groups, log=print):
    """Every two groups of the city whose movements meet: {(a, b): {m: (m, m) where they first do, ig: (s a then b, s b
    then a) or None where all their meetings are permitted, give: the same seconds then too, left: {which of the two has a
    turn that gives way to the other, a car or a tram (0 a, 1 b): None, its left turns; or, of two lanes side by side, the sharper turns of it (turns)}}}."""
    ids = sorted(groups)
    pts, own = [], []
    for k, i in enumerate(ids):
        for p in groups[i]["paths"]:
            pts.append(p[::4, :2]), own.append(np.full(len(p[::4]), k))
    pts, own = np.vstack(pts), np.concatenate(own)
    near = cKDTree(pts).query_pairs(4.5, output_type="ndarray")
    ab = np.unique(np.sort(np.stack([own[near[:, 0]], own[near[:, 1]]], axis=1), axis=1), axis=0)
    T = {i: [times(groups[i], k) for k in range(len(groups[i]["paths"]))] for i in ids}
    out, how = {}, Counter()
    for x, y in ab[ab[:, 0] != ab[:, 1]]:
        a, b = groups[ids[x]], groups[ids[y]]
        ka, kb, lefts = a["kind"], b["kind"], (a.get("left"), b.get("left"))
        if ka == kb == "walk":
            continue
        w = NEAR[tuple(sorted((ka, kb)))]
        best, soft, ig, give, left, open_ = None, None, [None, None], [0, 0], {}, False
        for p, A in enumerate(a["paths"]):
            for q, B in enumerate(b["paths"]):
                # (two tracks that join from their stop lines on: no queue of one, whatever their angle)
                joins = ka == kb == "tram" and a["ways"][p][0] != b["ways"][q][0] and set(a["ways"][p]) & set(b["ways"][q])
                hit, queue = meet(A, B, w, "walk" in (ka, kb), joins), False
                if hit is None and {ka, kb} == {"car", "tram"} and bend(A if ka == "car" else B) > TURN:    # (a car's lane on the rails: turning left it meets the tram behind it again)
                    hit, queue = again(A, B, w), True
                if hit is None:
                    continue
                i, j = first(A, B, hit)
                m = (float(A[i, 2]), float(B[j, 2]))
                (ai, ao), (bi, bo) = T[a["id"]][p], T[b["id"]][q]
                I, J = np.nonzero(hit)
                s = float((ao[I] - bi[J]).max()), float((bo[J] - ai[I]).max())
                if permitted(ka, A, i, kb, B, j, lefts, queue):
                    soft = min(soft or m, m, key=sum)
                    give = [max(x, y) for x, y in zip(give, s)]
                    if ka == kb == "car":
                        who = gives_way(A, B)
                        if who is not None:
                            left.setdefault(who, set())
                            if one_approach(A[0], B[0]):
                                left[who].add(q if who else p)
                        open_ = open_ or who is None and crosses(A, B)
                    elif "tram" in (ka, kb):
                        left.setdefault(int(kb == "car"), set())
                    continue
                best = min(best or m, m, key=sum)
                ig = [max(ig[0] or 0, s[0]), max(ig[1] or 0, s[1])]
        if best is None and soft is None:
            continue
        if best:    # (never green together, so whoever clears the longest counts, also on the ways that alone would be permitted)
            ig = [max(x, y) for x, y in zip(ig, give)]
        if best is None and open_ and not left:    # (they cross, and nobody would have to give way)
            best, ig = soft, give
        how[tuple(sorted((ka, kb))) + ("conflict" if best else "permitted",)] += 1
        both = max(least(ka, kb), seconds((ig if best else give)[0])), max(least(kb, ka), seconds((ig if best else give)[1]))
        out[(a["id"], b["id"])] = {"m": tuple(round(v, 1) for v in best or soft), "ig": both if best else None, "give": both,
                                  "left": {} if best else {k: turns(b if k else a, v) if v else None for k, v in sorted(left.items())}}
    log(f"{len(out)} pairs meet: " + ", ".join(f"{a}-{b} {k} {n}" for (a, b, k), n in sorted(how.items())))
    return out


def areas(groups, prs, apart=(), together=()):
    """The junction areas (module docstring): {name: {of: [today's controllers], groups: [ids]}}. apart: [[[controller]]]:
    each the parts of one square, with no area over the line between them; together: [[controller]], each one junction."""
    up, part = {}, {c: (k, n) for k, parts in enumerate(apart) for n, cs in enumerate(parts) for c in cs}

    def find(a):
        while up.get(a, a) != a:
            a = up[a]
        return a

    def join(x, y):
        x, y = find(x), find(y)
        if x != y:
            up[max(x, y)] = min(x, y)
    for a, b in prs:
        x, y = groups[a]["ctl"], groups[b]["ctl"]
        p, q = part.get(x), part.get(y)
        if p and q and p[0] == q[0] and p[1] != q[1]:
            continue
        join(x, y)
    for x, y in [(G["ctl"], c) for G in groups.values() for c in G.get("with", ())] + [(cs[0], c) for cs in together for c in cs[1:]]:
        join(x, y)
    for parts in apart:    # (joined all the same by a controller the fact does not name: the fact is short of one)
        ends = [{find(c) for c in cs} for cs in parts]
        if any(a & b for a, b in itertools.combinations(ends, 2)):
            raise ValueError(f"junction_plan: {parts} are kept apart, and another controller joins them")
    by = defaultdict(list)
    for i, G in sorted(groups.items()):
        by[find(G["ctl"])].append(i)
    out = {}
    for ids in by.values():
        of = sorted({c for i in ids for c in (groups[i]["ctl"], *groups[i].get("with", ()))})
        js = sorted((c for c in of if c.startswith("j")), key=lambda c: int(c[1:]))
        out[js[0] if js else of[0]] = {"of": of, "groups": ids}
    return out


# ---------------------------------------------------------------- the stages

def cliques(ids, conf):
    """Every largest set of groups with no conflict among them (Bron-Kerbosch, a pivot): [frozenset]."""
    free = {a: {b for b in ids if b != a and (a, b) not in conf} for a in ids}
    out = []

    def grow(r, p, x):
        if not p and not x:
            out.append(frozenset(r))
            return
        piv = max(sorted(p | x), key=lambda u: len(p & free[u]))
        for v in sorted(p - free[piv]):
            grow(r | {v}, p & free[v], x & free[v])
            p = p - {v}
            x = x | {v}
    grow(set(), set(ids), set())
    return sorted(out, key=lambda c: (-len(c), sorted(c)))


def covers_of(ids, sets, n, most):
    """The covers of `ids` by n of `sets` at most, `most` at most: [[set]]."""
    out, seen = [], set()

    def pick(left, got):
        if len(out) >= most:
            return
        if not left:
            k = frozenset(got)
            if k not in seen:
                seen.add(k)
                out.append([sets[i] for i in sorted(k)])
            return
        if len(got) == n:
            return
        hard = min(sorted(left), key=lambda g: sum(g in s for s in sets))    # (the group in the fewest sets first)
        for i, s in enumerate(sets):
            if hard in s:
                pick(left - s, got + [i])
    pick(set(ids), [])
    return out


def covers(ids, sets, most=COVERS):
    """The covers of `ids` by the fewest of `sets`."""
    return next(c for n in range(1, len(ids) + 1) if (c := covers_of(ids, sets, n, most)))


def change(S, T, ig, soft):
    """The s from the end of stage S to the last start of a group of stage T. Walkers never start while cars that turn over
    them run on (TP 81 6.1.3): those stop for it."""
    return max([ig[(a, b)] for b in T - S for a in S - T if (a, b) in ig] +
               [soft[(a, b)] for b in T - S for a in S if (a, b) in soft] or [0])


def ordered(stages, ig, soft):
    """The stages in the order that loses the least time between them, and that time."""
    n = len(stages)
    if n < 3:
        return stages, sum(change(stages[i], stages[(i + 1) % n], ig, soft) for i in range(n)) if n > 1 else 0
    M = [[change(a, b, ig, soft) for b in stages] for a in stages]
    cost = lambda o: sum(M[o[i]][o[(i + 1) % n]] for i in range(n))  # noqa: E731
    if n <= ORDER:
        best = min(((0,) + p for p in itertools.permutations(range(1, n))), key=cost)
    else:
        best = [0]
        while len(best) < n:
            best.append(min((k for k in range(n) if k not in best), key=lambda k: M[best[-1]][k]))
        better = True
        while better:
            better = False
            for i in range(1, n - 1):
                for j in range(i + 1, n):
                    o = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                    if cost(o) < cost(best):
                        best, better = o, True
    return [stages[i] for i in best], cost(best)


def plan(name, groups, prs, busy=None, **more):
    """A controller's plan for src/junctionCore.js: {ctl, groups: [{id, kind, min, button?}], ig: [[a, b, s a then b, s b
    then a]], soft: [[cars, walkers, s]], left: [[cars that turn, the cars or the tram they give way to, m to where they
    meet, the other's, and of two lanes side by side the connectors that give way (else the group's `turns`)]], stages:
    [{groups, min, green}], cycle, lost}. A car group in `left` has its `turns` (turns). No least green is under a second:
    the core never shows such a go.

    `busy`, where trams have no preference: {tram group: trams an hour}. Their stage's green is long enough for them.
    `groups`: [{id, kind, walk (m of its crossing), lanes, left?: own | full, why?, button?}]; `prs`: {(a, b): {ig}} among
    them (pairs)."""
    # (trams alone, nothing they give way to: a head at a crossing or a junction whose cars and walkers no data has. A cross
    # street nobody drew, as src/cityJunctions.js `alone` has it, and said to be assumed)
    lone = [g["id"] for g in groups if g["kind"] == "tram" and not any(g["id"] in k and v["ig"] for k, v in prs.items())]
    if len(lone) == len(groups):
        groups = [*groups, {"id": f"{name}~cross", "kind": "car", "assumed": True}]
        prs = {(i, f"{name}~cross"): {"ig": ALONE} for i in lone}
    gs = []
    for g in groups:
        r = {"id": g["id"], "kind": g["kind"], "min": MIN_GREEN}
        if g["kind"] == "walk":
            r["min"] = max(MIN_GREEN, math.ceil(ACROSS * g.get("walk", 0) / WALK))
        for k in ("button", "yields", "assumed", "asks", "also", "turns", "blind"):
            if g.get(k):
                r[k] = g[k]
        if g.get("left"):    # (its left turns' kind, and where that comes from)
            r["left"], r["why"] = g["left"], g["why"]
        if r["min"] < 1:
            raise ValueError(f"junction_plan: {name}: {g['id']} has no least green")
        gs.append(r)
    by, lanes = {g["id"]: g for g in gs}, {g["id"]: g.get("lanes") or 1 for g in groups}
    ig, soft = {}, {}    # (soft: a turning car group, the walkers it gives way to, the s from its end to their start)
    for (a, b), v in prs.items():
        if v["ig"] is None:
            for x, y, s in ((a, b, v["give"][0]), (b, a, v["give"][1])):
                if (by[x]["kind"], by[y]["kind"]) == ("car", "walk"):
                    soft[(x, y)] = s
        else:
            ig[(a, b)], ig[(b, a)] = v["ig"]
    for (a, b), v in prs.items():    # (a tram gives way to nobody: the core would hold its driver to it)
        for x in v.get("left", ()) if v["ig"] is None else ():
            if by[(a, b)[x]]["kind"] != "car":
                raise ValueError(f"junction_plan: {name}: {(a, b)[x]} is no car and gives way to {(a, b)[1 - x]}")
    ids = sorted(by)
    need = lambda s: max(by[i]["min"] for i in s)  # noqa: E731
    best = None
    for cov in covers(ids, cliques(ids, ig)):
        order, lost = ordered(cov, ig, soft)
        cost = lost + sum(need(s) for s in order)
        if best is None or cost < best[0]:
            best = (cost, order, lost)
    cost, order, lost = best
    n = len(order)
    # (the green over the least ones to the program's cycle, by the lanes that wait for each stage: no flows are known)
    spare = max(0, CYCLES.get(n, CYCLE) - cost)
    held = [set(s) - set().union(*(t for t in order if t is not s)) if n > 1 else set(s) for s in order]
    w = [max([lanes[i] for i in h if by[i]["kind"] == "car"] or [0]) for h in held]
    w = [x or (0.5 if any(by[i]["kind"] != "tram" for i in h) else 0) for x, h in zip(w, held)]
    w = w if sum(w) else [1] * n
    stages = [{"groups": sorted(s), "min": need(s), "green": need(s) + round(spare * x / sum(w))} for s, x in zip(order, w)]
    for _ in range(4 if busy else 0):    # (a longer go makes a longer cycle, with more trams in it)
        cycle = lost + sum(s["green"] for s in stages)
        for s in stages:
            s["green"] = max(s["green"], *(math.ceil(busy.get(i, 0) * cycle / 3600 * HEADWAY / USED) for i in s["groups"]))
    return {"ctl": name, **more, "groups": gs, "ig": [[a, b, s, ig[(b, a)]] for (a, b), s in sorted(ig.items()) if a < b],
            "soft": [[a, b, s] for (a, b), s in sorted(soft.items())],
            "left": sorted(([k[x], k[1 - x], v["m"][x], v["m"][1 - x], *([on] if on is not None else [])] for k, v in prs.items() if v["ig"] is None for x, on in v.get("left", {}).items()), key=lambda r: r[:2]),
            "stages": stages, "cycle": lost + sum(s["green"] for s in stages), "lost": lost}


def from_record(rec, demand=False, **more):
    """The plan of one of today's records (data/city.junctions.json) on its own: its conflicts are the first meeting's
    metres alone, so each is cleared by the two kinds' speeds on straight track, and none is permitted. As src/junction.js
    reads the record: a lone head's cross street (`plan`), or the walkers with a button of an on-demand crossing (`demand`,
    #1309), who give way to the trams (`yields`); a shared section's two entries (`sections`, #1218) never go together, each
    goes only when a tram asks (`asks`), and takes the conflicts of the heads on its way through."""
    groups, meets = [dict(g) for g in rec["groups"]], {(a, b): (ma, mb) for a, b, ma, mb in rec["conflicts"]}
    if demand:
        meets.update({(g["id"], f"{rec['ctl']}~walk"): (ON_DEMAND, ON_DEMAND) for g in groups})
        groups.append({"id": f"{rec['ctl']}~walk", "kind": "walk", "button": True, "yields": True, "assumed": True})
    kind, entries = {g["id"]: g["kind"] for g in groups}, {}
    for s in rec.get("sections", ()):
        entries[tuple(s["groups"])] = {"ig": (AMBER + SETTLE, AMBER + SETTLE)}
        for g, ws in zip(s["groups"], s.get("with", ())):
            next(x for x in groups if x["id"] == g)["asks"] = True
            for w, *_ in ws:
                for (a, b), (ma, mb) in list(meets.items()):
                    if w in (a, b) and (x := b if a == w else a) != g and not {(g, x), (x, g)} & {*meets, *entries}:
                        meets[(g, x)] = (ma, mb) if a == w else (mb, ma)
    out = {}
    for (a, b), (ma, mb) in meets.items():
        def run(k, m, clear):
            if k == "walk":
                return m / WALK
            v = CAR[0] if k == "car" else TRAM_OUT if clear else TRAM_IN
            return (m + LENGTH[k]) / v + (CAR_SAFE if k == "car" else 3) if clear else m / v
        ka, kb = kind[a], kind[b]
        wide = {"tram": 2.6, "car": 2.0, "walk": 3.0}    # (tools/junctions.py WIDTH: past the meeting by the other's)
        out[(a, b)] = {"ig": (max(least(ka, kb), seconds(run(ka, ma + wide[kb], True) - run(kb, mb, False))),
                              max(least(kb, ka), seconds(run(kb, mb + wide[ka], True) - run(ka, ma, False))))}
    return plan(rec["ctl"], groups, {**out, **entries}, **more)


def records(root=ROOT, facts=None):
    """The plan of every record of data/city.junctions.json, as the page runs them with `?core=1`: (plans, the junction file
    as read, its CRC-32). A record with an on-demand head of the placement (`demand`) has its walkers. Of the
    facts (`programs`), those of whole junctions are used: no preference (`prefer`, with the trips of its trams for their
    stage's green) and two timed for one go (`lead`). A street's left turns (`left`) and what is one junction (`apart`,
    `together`) are the areas' (`city`)."""
    def load(name):
        with open(os.path.join(root, "data", name), "rb") as f:
            return f.read()
    raw = load("city.junctions.json")
    J, place, H, RT, g = (json.loads(b) for b in (raw, *map(load, ("city.placement.json", "city.heads.json", "city.routes.json", "city.graph.json"))))
    if not J["graph"] == g["build"] == H["graph"]:
        raise SystemExit(f"junction_plan: city.junctions.json is of graph {J['graph']}, city.heads.json of {H['graph']}, the graph is {g['build']}")
    facts = programs(root) if facts is None else facts
    on = {f"{str(d['id']).split('/')[-1]}@{d['at'][0]}{'+' if d['dir'] > 0 else '-'}" for d in place["signals"] if d.get("demand")}
    demand = {r["ctl"] for r in J["junctions"] if any(h in on for x in r["groups"] if x["kind"] == "tram" for h in x["heads"])}
    for r in J["junctions"]:
        if r["ctl"] in demand and (r["conflicts"] or r.get("sections") or any(x["kind"] != "tram" for x in r["groups"])):
            demand.discard(r["ctl"])    # (it has streets or walkers of its own: src/cityJunctions.js `alone`)
    of = {x["id"]: r["ctl"] for r in J["junctions"] for x in r["groups"]}
    stop = {h["group"]: h["stop"] for h in H["heads"] if h["kind"] == "tram"}
    runs = defaultdict(list)
    for r in RT["routes"]:
        for e, d, a, b, *_ in r.get("edges", ()):
            runs[(int(e), int(d))].append((min(a, b) - 0.5, max(a, b) + 0.5, r.get("trips", 0)))

    def trips(i):
        e, mm, d = stop[i]
        return sum(n for a, b, n in runs[(e, d)] if a <= mm / 1000 <= b)

    def line(i):
        p = np.asarray(edge_points(g, stop[i][0]))
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        return np.interp(stop[i][1] / 1000, cum, p[:, 0]), np.interp(stop[i][1] / 1000, cum, p[:, 1])
    none, leads = set(), defaultdict(list)
    for f in facts:
        if f.get("prefer") == 0:
            if set(f["controllers"]) - set(of.values()):
                raise ValueError(f"junction_plan: {f['id']}: no controller {f['controllers']}")
            none.update(f["controllers"])
        for a, b in f.get("lead", ()):
            if not {a, b} <= set(of) or of[a] == of[b]:
                raise ValueError(f"junction_plan: {f['id']}: {[a, b]} are not two junctions' groups")
            leads[of[a]].append([a, of[b], b, round(after_go(math.dist(line(a), line(b))))])
    out = []
    for r in J["junctions"]:
        c = r["ctl"]
        p = from_record(r, c in demand, **({"prefer": 0, "busy": {x["id"]: trips(x["id"]) * PEAK for x in r["groups"] if x["kind"] == "tram"}} if c in none else {}),
                        **({"leads": leads[c]} if c in leads else {}))
        out.append({k: v for k, v in p.items() if v or k not in ("soft", "left", "lost")})
    return out, J, f"{zlib.crc32(raw):08x}"


def write_records(out=OUT, root=ROOT):
    """data/city.plans.json: the plans of `records`, `graph` the graph's build and `junctions` the CRC-32 of the junction file
    they were made from, which the page holds against the one it loaded (src/coreProgram.js readPlans)."""
    plans, J, crc = records(root)
    prov = sources.stamp("junction_plan.py", {"plans": sources.entry("signals", [len(plans), len(plans)], "controllers")}, root=root)
    doc = {"format": FORMAT, "graph": J["graph"], "junctions": crc, "plans": plans, "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return doc


def city(lefts=None, far=None, log=print, facts=None):
    """Every area's plan, and what they were made of: (plans, groups, pairs). With each, for the measurements: the trips
    a day of its tram groups and its pairs that meet within CLOSE m. lefts: one of LEFTS, for every left turn."""
    facts = programs() if facts is None else facts
    groups = movements(far, log, lefts, facts)
    prs = pairs(groups, log)
    ars = areas(groups, prs, *([f[k] for f in facts if f.get(k)] for k in ("apart", "together")))
    prefer, leads = told(facts, ars, groups)
    at = {i: a for a, v in ars.items() for i in v["groups"]}
    mine, across = defaultdict(dict), defaultdict(list)
    for (a, b), v in prs.items():
        if at[a] == at[b]:
            mine[at[a]][a, b] = v
        elif v["ig"]:
            across[at[a]].append([a, b, *v["m"]]), across[at[b]].append([b, a, *v["m"][::-1]])
    out = []
    named = {i for k, v in prs.items() if v["left"] for i in k if groups[i]["kind"] == "car"}
    for a, v in sorted(ars.items()):
        gs = [{**({"turns": turns(groups[i])} if i in named else {}), **{k: groups[i].get(k) for k in ("id", "kind", "lanes", "trips", "button", "left", "why", "also")},
               "walk": float(groups[i]["paths"][0][-1, 2]) if groups[i]["kind"] == "walk" and groups[i]["paths"] else 0, "blind": not groups[i]["paths"]} for i in v["groups"]]
        out.append(plan(a, gs, mine[a], of=v["of"], trips={g["id"]: g["trips"] for g in gs if g["kind"] == "tram"},
                        close=[f"{x}|{y}" for (x, y), k in sorted(mine[a].items()) if k["ig"] and max(k["m"]) <= CLOSE],
                        **({"across": sorted(across[a])} if across[a] else {}), **({"prefer": prefer[a]} if a in prefer else {}),
                        **({"busy": {g["id"]: g["trips"] * PEAK for g in gs if g["kind"] == "tram"}} if prefer.get(a) == 0 else {}),
                        **({"leads": leads[a]} if a in leads else {})))
    return out, groups, prs


def size(plans):
    """(bytes, bytes gzipped) of the plans as the page would load them."""
    b = json.dumps([{k: v for k, v in p.items() if k not in ("trips", "close")} for p in plans], ensure_ascii=False, separators=(",", ":")).encode()
    return len(b), len(gzip.compress(b))


def by_far(fars, log=print):
    """The areas by how far a movement is followed past its stop line."""
    log("| followed for, m | areas | with trams | groups in the largest |\n|---|---|---|---|")
    for f in (None, *fars):
        G = movements({"tram": f, "car": f} if f else None, lambda *a: None, facts=())
        ars = areas(G, pairs(G, log=lambda *a: None) if f else {}).values()
        log(f"| {f'{f:g}' if f else 'each controller alone'} | {len(ars)} | {sum(any(G[i]['kind'] == 'tram' for i in v['groups']) for v in ars)} | "
            f"{max(len(v['groups']) for v in ars)} |")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--at", help="a controller of today's: its area's plan, printed")
    ap.add_argument("--records", action="store_true", help="write data/city.plans.json: the plan of each of today's records")
    ap.add_argument("--out", help="write every area's plan")
    ap.add_argument("--lefts", choices=LEFTS, help="every left turn on a green of its own, or giving way, whatever the place says")
    ap.add_argument("--far", type=float, nargs="+", help="m a movement is followed: the areas for each")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.far:
        by_far(a.far)
        return 0
    if a.records:
        doc = write_records()
        n = Counter(len(p["stages"]) for p in doc["plans"])
        print(f"{len(doc['plans'])} plans of data/city.junctions.json {doc['junctions']} ({doc['graph']}), stages {sorted(n.items())}, "
              f"{sum(any(g.get('assumed') for g in p['groups']) for p in doc['plans'])} with a cross street or walkers assumed, "
              f"{sum(p.get('prefer') == 0 for p in doc['plans'])} with no preference; wrote {os.path.basename(OUT)} ({os.path.getsize(OUT) / 1000:.0f} kB)")
        return 0
    plans, groups, prs = city(a.lefts)
    if a.at:
        print(json.dumps([p for p in plans if a.at in p["of"]], ensure_ascii=False, indent=1))
        return 0
    kinds = Counter("".join(sorted({g["kind"][0] for g in p["groups"]})) for p in plans)
    print(f"{len(plans)} junction areas of {sum(len(p['of']) for p in plans)} controllers, "
          f"{sum(n for k, n in kinds.items() if 't' in k)} with trams (of {len({g['ctl'] for g in groups.values() if g['kind'] == 'tram'})} controllers with trams); by kinds {dict(kinds)}")
    split = [p for p in plans if any(groups[a]["ctl"] != groups[b]["ctl"] for a, b in (x.split("|") for x in p["close"]))]
    print(f"areas of two records or more: {sum(len(p['of']) > 1 for p in plans)}; whose records conflict within {CLOSE:g} m of both stop lines: {len(split)}; "
          f"crossings two groups had: {sum(len(g['also']) for g in groups.values() if g.get('also'))}")
    print(f"controllers an area: {sorted(Counter(len(p['of']) for p in plans).items())}")
    print(f"trams alone, with a cross street assumed: {sum(any(g.get('assumed') for g in p['groups']) for p in plans)}")
    blind = [g for g in groups.values() if not g["paths"]]
    print(f"groups with no way past their stop line in the data, which no conflict can be worked out for (`blind`): {dict(Counter(g['kind'] for g in blind))}, "
          f"with {sum(g['trips'] for g in blind)} trips of the timetable")
    print(f"stages: {sorted(Counter(len(p['stages']) for p in plans).items())}")
    cars = [v for (x, y), v in prs.items() if v["ig"] is None and groups[x]["kind"] == groups[y]["kind"] == "car"]
    print(f"car pairs that go together: {len(cars)}, a turn gives way in {sum(bool(v['left']) for v in cars)}")
    over = {k for k, v in prs.items() if v["ig"] is None and "tram" in (groups[k[0]]["kind"], groups[k[1]]["kind"])}
    print(f"left turns that give way to a tram: {len(over)} pairs, in {sum(any('tram' in (groups[a]['kind'], groups[b]['kind']) for a, b, *_ in p['left']) for p in plans)} areas; "
          f"streets with a left turn, by its kind and why: {dict(Counter((g['left'], g['why']) for g in groups.values() if g.get('left')))}")
    print(f"areas held apart by a fact: {sum('across' in p for p in plans)}, their conflicts over the line: {sum(len(p.get('across', ())) for p in plans) // 2}")
    with open(os.path.join(ROOT, "data", "city.junctions.json"), "rb") as f:
        now = f.read()
    recs = json.loads(now)["junctions"]
    own = [from_record(r) for r in recs]
    kept = json.dumps([{k: r[k] for k in ("contacts", "sections") if k in r} for r in recs], ensure_ascii=False, separators=(",", ":")).encode()
    for name, (n, z) in (("the areas' plans", size(plans)), ("plans of today's records", size(own)), ("data/city.junctions.json", (len(now), len(gzip.compress(now)))),
                         ("its contacts and shared sections", (len(kept), len(gzip.compress(kept))))):
        print(f"{name}: {n / 1e6:.2f} MB, {z / 1e3:.0f} kB gzipped")
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(plans, f, ensure_ascii=False)
        print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
