# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which turns the city's cars can reach from the lane they are in (#1508): counted in the lane graph alone, no drive.

    python -P -E tools/lane_reach.py                          # data/city.lanes.json, all and per tram line
    python -P -E tools/lane_reach.py --data DIR --data DIR2   # the files of other builds beside it (a trial's folder)
    python -P -E tools/lane_reach.py --json OUT --list 17     # the numbers, and the dead turns by line 17

A **turn** is a way from one edge (and direction) to the next by the file's paths (`connectors`, `joins`), over the lanes
cars or buses may drive on. **Dead**: every lane that has it starts with nothing leading into it, while another lane of
the same edge does have a way in (the counter of PR #1497's session, posted on #1508; its city-wide figures are this
tool's). **One lane**: the approach has two driving lanes or more and one of them alone has the turn: a car in another
lane cannot make it. **Never chosen**: the turns no car takes under the traffic's rule without lane changes
(src/traffic.js `_chooseNext`: of a lane's ways the one nearest straight on, 0.8 at most of chance added): from each lane
that has it another way always scores more. **By changing** (`changes`): the dead turns a car reaches from a lane beside,
where the two lanes' strips adjoin (within ADJOIN m, no island or platform between) over ROOM m at least.

**A tram line's turns** are those of the approaches ending within NEAR m of the tracks its routes run
(data/city.routes.json); a turn at two lines' tracks counts for both.
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEAR = 15.0     # m from an approach's end to a line's track: the junction is on the line (as #1505 counts them)
ADJOIN = 0.6    # m between two strips' edges at most: paint, no kerb (src/laneChange.js ADJOIN, the same)
ROOM = 20.0     # m two lanes run beside each other, at least, for a car to change
CHANCE = 0.8    # (src/traffic.js _chooseNext)


def read(folder):
    out = []
    for name in ("city.lanes.json", "city.roads.json"):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def driven(f, kinds=("drive", "bus")):
    """The lanes of those kinds, and per (edge, direction) theirs from the driver's left."""
    L, on = f["lanes"], {f["kinds"].index(k) for k in kinds if k in f["kinds"]}
    lanes = {a for a in range(len(L["edge"])) if L["kind"][a] in on}
    per = defaultdict(list)
    for a in sorted(lanes, key=lambda a: L["i"][a]):
        per[(L["edge"][a], L["dir"][a])].append(a)
    return lanes, per


def turns(f, lanes):
    """{(edge, dir): {(edge, dir): {lanes that have it}}}, the lanes something leads into, and per lane its ways out
    [(turn, cosine of its bend, the lane it leads to)]."""
    L, out, into, ways = f["lanes"], {}, set(), defaultdict(list)
    for x in ("connectors", "joins"):
        P = f[x]
        for k, (a, b) in enumerate(zip(P["a"], P["b"])):
            into.add(b)
            if a not in lanes:
                continue
            t = (L["edge"][b], L["dir"][b])
            out.setdefault((L["edge"][a], L["dir"][a]), {}).setdefault(t, set()).add(a)
            c = P["c"][5 * k:5 * k + 4] if P.get("c") else [1, 0, -1, 0]
            n = math.hypot(c[0], c[1]) * math.hypot(c[2], c[3])
            ways[a].append((t, -(c[0] * c[2] + c[1] * c[3]) / n if n else 1.0, b))
    return out, into, ways


def beside(f, R, a, b):
    """The metres lanes a and b, one edge's, run beside each other with their strips adjoining."""
    L, e = f["lanes"], f["lanes"]["edge"][a]
    length = R["edges"]["length"][e] / 1000
    n = max([len(v) for v in (L["off"][a], L["off"][b], L["w"][a], L["w"][b]) if isinstance(v, list)] or [1])
    at = [[(v[k] if isinstance(v, list) else v) for k in range(n)] for v in (L["off"][a], L["off"][b], L["w"][a], L["w"][b])]
    ok = sum(None not in s and abs(s[0] - s[1]) - (s[2] + s[3]) / 2 <= ADJOIN * 100 for s in zip(*at))
    span = (min(L["to"][a], L["to"][b]) - max(L["from"][a], L["from"][b])) / 100
    return min(span, length * ok / n)


def never(out, ways, L):
    """The turns no car's draw can take: from each lane that has it another way always scores more."""
    got = set()
    for s, ts in out.items():
        for t, src in ts.items():
            for a in src:
                score = [(w == t, c + (0.1 if L["i"][b] == L["i"][a] else 0)) for w, c, b in ways[a]]
                top = max(c for mine, c in score if mine)
                if not any(not mine and c >= top + CHANCE for mine, c in score):
                    break
            else:
                got.add((s, t))
    return got


def dead(out, per, into):
    r = set()
    for s, ts in out.items():
        if any(a in into for a in per[s]):
            r |= {(s, t) for t, src in ts.items() if not any(a in into for a in src)}
    return r


def by_change(f, R, turns_, out, per, into):
    """Those of `turns_` a fed lane reaches by changing from lane to lane beside."""
    got, room = set(), {}
    for s, t in turns_:
        lanes = per[s]
        for a in out[s][t]:
            i = lanes.index(a)
            for step in (-1, 1):
                j = i
                while 0 <= j + step < len(lanes):
                    p = (lanes[j], lanes[j + step])
                    if p not in room:
                        room[p] = beside(f, R, *p)
                    if room[p] < ROOM:
                        break
                    j += step
                    if lanes[j] in into:
                        got.add((s, t))
                        break
    return got


def tram_lines(R):
    """{line: {(edge, dir): the approaches ending by its tracks}}."""
    from scipy.spatial import cKDTree
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        G = json.load(f)["edges"]["xy"]
    with open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8") as f:
        routes = json.load(f)["routes"]
    pts, edge = [], []
    for e in sorted({x[0] for r in routes for x in r["edges"]}):
        p = np.cumsum(np.asarray(G[e], float).reshape(-1, 2), axis=0) / 1000
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        for s in np.arange(0, d[-1] + 5, 5):
            pts.append((np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])))
            edge.append(e)
    ends, key = [], []
    for e, xy in enumerate(R["edges"]["xy"]):
        p = np.cumsum(np.asarray(xy, float).reshape(-1, 2), axis=0) / 1000
        ends += [p[-1], p[0]]
        key += [(e, 1), (e, -1)]
    near = cKDTree(np.array(pts)).query_ball_point(np.array(ends), NEAR)
    of = defaultdict(set)
    for k, hit in zip(key, near):
        for i in hit:
            of[edge[i]].add(k)
    out = defaultdict(set)
    for r in routes:
        for x in r["edges"]:
            out[str(r["route"])] |= of[x[0]]
    return out


def count(folder):
    f, R = read(folder)
    lanes, per = driven(f)
    out, into, ways = turns(f, lanes)
    D = dead(out, per, into)
    several = {(s, t) for s, ts in out.items() if len(per[s]) > 1 for t in ts}
    sets = {"turns": {(s, t) for s, ts in out.items() for t in ts}, "several lanes": several,
            "one lane": {(s, t) for s, t in several if len(out[s][t]) == 1}, "dead": D,
            "by changing": by_change(f, R, D, out, per, into), "never chosen": never(out, ways, f["lanes"])}
    sets["never, several lanes"] = sets["never chosen"] & several
    lines = tram_lines(R)
    near = set().union(*lines.values())
    rows = {"city": {k: len(v) for k, v in sets.items()},
            "tram junctions": {k: sum(s in near or (s[1] == 0 and ((s[0], 1) in near or (s[0], -1) in near)) for s, _ in v) for k, v in sets.items()}}
    for ln in sorted(lines, key=lambda x: (len(x), x)):
        rows[ln] = {k: sum(s in lines[ln] for s, _ in v) for k, v in sets.items()}
    return rows, D, lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", action="append", help="a folder with city.lanes.json and city.roads.json (data/)")
    ap.add_argument("--json", help="the numbers there")
    ap.add_argument("--list", metavar="LINE", help="the dead turns by a line's tracks")
    a = ap.parse_args()
    res = {}
    for folder in a.data or [os.path.join(ROOT, "data")]:
        rows, D, lines = count(folder)
        res[folder] = rows
        cols = list(rows["city"])
        print(folder)
        print(f"{'':>16}" + "".join(f"{c:>21}" for c in cols))
        for name, r in rows.items():
            print(f"{name:>16}" + "".join(f"{r[c]:>21,}" for c in cols))
        if a.list:
            for s, t in sorted(D):
                if s in lines[a.list]:
                    print(f"  {s[0]}{'+' if s[1] > 0 else '-'} > {t[0]}")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    sys.exit(main())
