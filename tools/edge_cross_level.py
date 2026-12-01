# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cross level of street track on every edge of the city's graph (#715 step 4;
docs/decisions/2026-11-29-city-data-model.md §2): a line's `crossLevel` along its route, once for each track.

    python -P -E tools/edge_cross_level.py              # data/city.crosslevel.json
    python -P -E tools/edge_cross_level.py --check      # against each built line's `crossLevel`, read along its route
    python -P -E tools/edge_cross_level.py --check --written --list 6   # the written file's, each line's 6 largest

The rule is tools/cross_level.py's, unchanged (`build`: where paved double track tilts with its street, from IPR's
plane across both tracks, the survey's and the two tracks' own tops of rail, at junctions and in curves, anchored
where a surveyed track crosses). Each edge is given to it as a line of its own, continued both ways
(tools/edge_styles.py `as_line`: its switches and crossings), with
- its top of rail and curvature from the graph's files (data/city.heights.json, data/city.curvature.json),
- the track beside it: another track ACROSS m off and parallel, the one that goes on where several are (`beside`,
  `opposite`), with its own top of rail (a line's `backOff` and `backZ`, which tools/line_heights.py takes from the
  line's opposite route),
- its styles and spans (data/city.styles.json, data/city.decks.json), the tracks crossing it with their heights,
- IPR's terrain, the city's survey and the maintainer's answers.
Kept: the edge's own stretch, every STEP m from its first node, in 0.01 mm, + = the left rail lower as the edge is
drawn (a route running it the other way reads the other sign).

A line's and the edges' differ where (DEVELOPING.md has the numbers):
- the line has no route of its own beside it (another line's track, a loop): the line stays level, the pair tilts;
- the rule's limits are met by a hair: a fall of 0.98 % in the line and 1.02 % on the edge (LEVEL 1 %), a plane's
  residual of 20 mm against 22 (RESID); a line's fitted path lies some centimetres from the graph's edge;
- an edge's path runs through a junction another way than the line's route: a tilted stretch ends some metres on.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import cross_level as CL  # noqa: E402
import edge_lists  # noqa: E402
import edge_styles  # noqa: E402
from line_heights import ACROSS_MAX, ACROSS_MIN, ANGLE  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.crosslevel.json")
FORMAT = 1
NEAR = 30.0   # m round a path: the tracks crossing it and the survey's street areas the rule can read
PAST = 0.25   # m along the path past an edge's end: beyond it the edge is no longer beside the point


class City(edge_styles.City):
    """What the rule reads of the city, once (with tools/edge_styles.py's: the tracks, the crossings, the facts)."""

    def __init__(self, root=ROOT):
        super().__init__(root, survey=False)

        def load(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        for name in ("city.heights.json", "city.curvature.json", "city.styles.json", "city.decks.json"):
            if load(name)["graph"] != self.build:
                sys.exit(f"data/{name} is not of graph {self.build}: build it first")
        h = load("city.heights.json")
        self.z, self.step = h["z"], h["step"]
        cu = load("city.curvature.json")
        self.curv, self.curv_k = cu["curvature"], cu["K"]
        self.styles = load("city.styles.json")["styles"]
        self.spans = load("city.decks.json")["spans"]
        self.src = self.g["edges"]["src"]
        self.areas = [a for a in load("city.dtm.json")["areas"] if a.get("l") == 0 and len(a.get("r") or []) >= 3]
        self.area_tree = shapely.STRtree([shapely.Polygon([q[:2] for q in a["r"]]) for a in self.areas])
        from geo import Frame
        from ipr_dtm import IprDtm
        F, ipr = Frame(), IprDtm()
        self.sample = lambda x, y: ipr.sample(x + F.E0, y + F.N0)

    def height(self, e, t):
        z = self.z[e]
        f = min(max(t / self.step, 0.0), len(z) - 1.000001)
        i = int(f)
        a, b = z[i], z[min(i + 1, len(z) - 1)]
        return None if a is None or b is None else (a + (b - a) * (f - i)) / 1000


def beside(city, on, x, y, ux, uy):
    """The tracks beside a point of a path heading (ux, uy): [(offset, top of rail, how parallel)] of the other tracks
    (not of `on`) ACROSS_MIN-ACROSS_MAX m to its side and parallel within ANGLE, left > 0 (tools/line_heights.py
    `across`, which has the line's opposite route for it)."""
    T, out = city.T, []
    p = shapely.Point(x, y)
    for e in T.near([(x, y)], ACROSS_MAX):
        if e in on:
            continue
        line = T.lines[e]
        t = line.project(p)
        q = line.interpolate(t)
        a, b = line.interpolate(max(0.0, t - 1)), line.interpolate(min(line.length, t + 1))
        n = math.hypot(b.x - a.x, b.y - a.y) or 1
        lat = (q.y - y) * ux - (q.x - x) * uy
        z = city.height(e, t)
        cos = abs(ux * (b.x - a.x) + uy * (b.y - a.y)) / n
        if not ACROSS_MIN <= abs(lat) <= ACROSS_MAX or p.distance(q) > ACROSS_MAX or z is None or cos < math.cos(math.radians(ANGLE)):
            continue
        # (an edge that ended before this point is not beside it: its end is the nearest of it, behind or ahead, and
        # its end's height stood in for the next edge's some metres on: 86 mm on a 3.6 % grade, line 23 at s 3,454)
        if (t <= 1e-6 or t >= line.length - 1e-6) and abs((q.x - x) * ux + (q.y - y) * uy) > PAST:
            continue
        out.append((round(lat, 2), round(z, 3), cos))
    return out


def opposite(cands):
    """The opposite track at each station of a path, of the tracks beside it there (`beside`): (offsets, tops of rail),
    None where none runs beside. Where several do (a turnout's leg runs nearer than the opposite track for some metres
    before it parts, a third track), the one that goes on from the station before: the nearest in offset to the last
    one taken; with none before, the most parallel, then the nearest. A line has its opposite route for this; taken
    station by station the leg's rails stood in for the pair's and set a crossing's tilt by them (line 23 at s 2,660:
    49 mm one way where the line has 38 the other)."""
    off, zs, last = [], [], None
    for c in cands:
        if not c:
            off.append(None)
            zs.append(None)
            last = None
            continue
        pick = min(c, key=(lambda v, last=last: abs(v[0] - last)) if last is not None else (lambda v: (-round(v[2], 2), abs(v[0]))))
        last = pick[0]
        off.append(pick[0])
        zs.append(pick[1])
    return off, zs


def as_line(city, e):
    """(a line's data for edge e's path as tools/cross_level.py reads it, the survey's street areas round it, the
    edge's stretch of its route positions, its direction in the path)."""
    T = city.T
    data, own, dr = edge_styles.as_line(city, e)
    pieces = data["route"]["path"]
    on = {x for x, *_ in pieces}
    rt, _ = T.path(e)
    length = pieces[-1][5]
    along = edge_lists.Along(pieces)
    n = math.ceil(length / city.step) + 1
    zs, cands = [], []
    for k in range(n):
        s = min(k * city.step, length)
        hit = along.at(s)
        zs.append(city.height(hit[0], hit[1]) if hit else None)
        cands.append(beside(city, on, *rt.at(s)))
    off, zb = opposite(cands)
    curv = []
    for k in range(int(length) + 1):
        hit = along.at(min(float(k), length))
        c = city.curv[hit[0]] if hit else []
        curv.append(c[min(int(round(hit[1])), len(c) - 1)] if c else 0)
    styles = []
    for x, d, t0, t1, s0, _ in pieces:
        for a, b, style, _src in city.styles[x]:
            lo, hi = sorted((s0 + abs(a - t0), s0 + abs(b - t0)))
            styles.append({"s0": lo, "s1": hi, "style": style})
    box = shapely.LineString(data["path"]).buffer(NEAR)
    tracks = []
    for k in sorted(T.tree.query(box, predicate="intersects")):
        k = int(k)
        if k not in on and city.src[k] == "di":
            tracks.append({"p": [list(q) for q in T.pts[k]], "src": "di", "zs": [None if v is None else v / 1000 for v in city.z[k]]})
    areas = [city.areas[int(k)] for k in sorted(city.area_tree.query(box, predicate="intersects"))]
    data = {**data, "heights": {"step": city.step, "path": zs, "backOff": off, "backZ": zb},
            "curvature": {"step": 1, "unit": 1 / city.curv_k, "path": curv}, "styles": styles, "tracks": tracks,
            "spans": edge_lists.intervals(pieces, city.spans, 0.0)}
    return data, areas, own, dr


def edge_cross_level(city, e):
    """Edge e's cross level every STEP m from its first node, in 0.01 mm (+ = the left rail lower, as the edge is drawn);
    None where it is level throughout."""
    data, areas, (s0, s1), dr = as_line(city, e)
    tris = CL.survey_tris(areas)
    survey = (lambda x, y: CL.sample_tris(tris, np.asarray(x, float), np.asarray(y, float))) if len(tris) else None
    c = np.asarray(CL.build(data, city.sample, city.truth, survey)["path"], float)
    n = int((s1 - s0) / CL.STEP) + 2
    t = np.minimum(np.arange(n) * CL.STEP, s1 - s0)
    v = np.interp((s0 + t) if dr > 0 else (s1 - t), np.arange(len(c)) * CL.STEP, c) * dr
    out = [int(round(x)) for x in v]
    return out if any(out) else None


def level_at(v, t, step=CL.STEP):
    """An edge's cross level (0.01 mm, every STEP m) at t metres from its first node, in metres."""
    if not v:
        return 0.0
    f = max(0.0, min(len(v) - 1.0, t / step))
    i = min(int(f), max(0, len(v) - 2))
    return (v[i] * (1 - (f - i)) + v[min(i + 1, len(v) - 1)] * (f - i)) * 1e-5


def check(levels, line, key="path"):
    """A built line's cross level against the edges' along its route (`key`: path, or pathBack with its route):
    {samples, same: within 2 mm, tilted: those the line tilts 2 mm and more, tilted_same, worst: (metres, s), and, for
    the path, alone: the samples where the line has no opposite route beside it, alone_tilt: of them those an edge
    tilts 2 mm and more, pair_worst}. A line knows one track beside it, its own way back; an edge every track: where
    another line's track runs beside a line's only track the pair tilts and the line stays level."""
    pieces = line["route"][key]
    mine = line["crossLevel"].get(key) or []
    off = line["heights"].get("backOff") if key == "path" else None
    along = edge_lists.Along(pieces)
    r = {"samples": len(mine), "same": 0, "tilted": 0, "tilted_same": 0, "worst": (0.0, None), "alone": 0, "alone_tilt": 0,
         "pair_worst": (0.0, None)}
    for k, v in enumerate(mine):
        hit = along.at(k * CL.STEP)
        if not hit:
            continue
        a, b = v * 1e-5, level_at(levels[hit[0]], hit[1]) * hit[2]
        d = abs(a - b)
        r["same"] += d <= 0.002
        if abs(a) >= 0.002:
            r["tilted"] += 1
            r["tilted_same"] += d <= 0.002
        if d > r["worst"][0]:
            r["worst"] = (d, k * CL.STEP)
        if off is not None and (k >= len(off) or off[k] is None):
            r["alone"] += 1
            r["alone_tilt"] += abs(b) >= 0.002
        elif d > r["pair_worst"][0]:
            r["pair_worst"] = (d, k * CL.STEP)
    return r


def runs(levels, line, key="path"):
    """The stretches of a line's route where its cross level and the edges' differ by over 2 mm, the largest first:
    [(s0, s1, the largest difference in metres, the line's there, the edges' there, the line alone there)]."""
    mine = line["crossLevel"].get(key) or []
    off = line["heights"].get("backOff") if key == "path" else None
    along = edge_lists.Along(line["route"][key])
    out, cur = [], None
    for k, v in enumerate(mine):
        hit = along.at(k * CL.STEP)
        a, b = v * 1e-5, (level_at(levels[hit[0]], hit[1]) * hit[2] if hit else 0.0)
        d = abs(a - b)
        if d <= 0.002:
            cur = None
            continue
        if cur is None:
            cur = [k * CL.STEP, k * CL.STEP, 0.0, a, b, True]
            out.append(cur)
        cur[1] = k * CL.STEP
        cur[5] = cur[5] and off is not None and (k >= len(off) or off[k] is None)
        if d > cur[2]:
            cur[2:5] = d, a, b
    return sorted((tuple(r) for r in out), key=lambda r: -r[2])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--written", action="store_true", help="with --check: the levels of data/city.crosslevel.json, not worked out again")
    ap.add_argument("--list", type=int, default=0, help="with --check: each line's N largest differing stretches")
    ap.add_argument("--check", action="store_true", help="compare with each built line's crossLevel along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import time
    t0 = time.time()
    city = City()
    n = len(city.T.lines)
    lines = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")), key=lambda q: (len(q), q)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(p))
        if m and (not args.lines or m.group(1) in args.lines.split(",")):
            with open(p, encoding="utf-8") as f:
                lines[m.group(1)] = json.load(f)
    todo = range(n)
    if args.check and args.lines:
        todo = sorted({x[0] for L in lines.values() for key in ("path", "pathBack") for x in L["route"].get(key) or []})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges")
    levels = [None] * n
    if args.check and args.written:
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
        if doc["graph"] != city.build:
            sys.exit(f"{os.path.relpath(OUT, ROOT)} is of graph {doc['graph']}, the graph is {city.build}: write it first")
        levels, todo = doc["crossLevel"], ()
    for k, e in enumerate(todo):
        levels[e] = edge_cross_level(city, e)
        if (k + 1) % 200 == 0:
            print(f"  {k + 1} edges, {time.time() - t0:.0f} s", flush=True)
    tilted = sum(sum(1 for x in v if abs(x) >= 200) for v in levels if v) * CL.STEP / 1000
    print(f"the tracks' cross level ({city.build}): {sum(1 for v in levels if v)} edges tilt, {tilted:.1f} km by 2 mm and more; "
          f"{time.time() - t0:.0f} s")
    if args.check:
        print("| line | route | samples | within 2 mm | where the line tilts 2 mm and more: within 2 mm | the largest difference | "
              "the line alone there (no opposite route): samples, of them an edge tilts | the largest where the line has its pair |\n"
              "|---|---|---|---|---|---|---|---|")
        for ln, L in lines.items():
            for key in ("path", "pathBack"):
                if not L["route"].get(key) or not L["crossLevel"].get(key):
                    continue
                r = check(levels, L, key)
                at = lambda w: f"{w[0] * 1000:.0f} mm" + (f" at s {w[1]:.0f}" if w[1] is not None else "")  # noqa: E731
                print(f"| {ln} | {'ours' if key == 'path' else 'the other way'} | {r['samples']} | {r['same']} "
                      f"({100 * r['same'] / max(1, r['samples']):.1f} %) | {r['tilted_same']} of {r['tilted']} | {at(r['worst'])} | "
                      + (f"{r['alone']}, {r['alone_tilt']} | {at(r['pair_worst'])} |" if key == "path" else " | |"))
        for ln, L in lines.items() if args.list else ():
            for key in ("path", "pathBack"):
                if not L["route"].get(key) or not L["crossLevel"].get(key):
                    continue
                rs = runs(levels, L, key)
                print(f"line {ln} {'ours' if key == 'path' else 'the other way'}: {len(rs)} stretches differ, "
                      f"{sum(r[1] - r[0] + CL.STEP for r in rs):.0f} m")
                for s0, s1, d, a, b, alone in rs[:args.list]:
                    print(f"   s {s0:.0f}-{s1:.0f}: {d * 1000:.0f} mm (the line {a * 1000:+.0f}, the edges {b * 1000:+.0f})"
                          + (", the line alone there" if alone else ""))
        return 0
    doc = {"format": FORMAT, "graph": city.build, "step": CL.STEP, "unit": 1e-5, "crossLevel": levels}
    doc["provenance"] = sources.stamp("edge_cross_level.py", {"crossLevel": sources.single("terrain", "ipr-dtm", sum(1 for v in levels if v), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
