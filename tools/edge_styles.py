# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track styles on every edge of the city's graph (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §2):
what a line's `styles` are along its route, laid once for each track, whichever lines run it.

    python -P -E tools/edge_styles.py                # data/city.styles.json
    python -P -E tools/edge_styles.py --check        # against each built line's sections by the same facts, along its route
    python -P -E tools/edge_styles.py --check --lines 23 --list 20

The rules are tools/track_styles.py's, unchanged (`sections`: the maintainer's marks, the grassed-track list, the
answered reviews, the survey's grass, the lidar's open ballast, the holes at streets, footways and platforms, the
junctions and road crossings). They read a stretch of track with what lies round it, so each edge is given to them as
a line of its own (`as_line`): the edge continued both ways as tools/track_paths.py runs it (a rule looks some tens of
metres along the track: a platform's hole, a junction's pad, a run of grass joined over a gap), with
- the roads, footways and crossing nodes of the city (tools/city_osm.py), the platforms (data/city.platforms.json),
- the other tracks round it, its facing switches from the graph's passes, its bridges and tunnels
  (data/city.structures.json),
- the city's survey (data/city.dtm.json) and the facts (data/truth.json).
The sections on the edge itself are kept: [[from, to, style, source], ...] in metres from its first node; and the
rails' height over the bed by them (`lift`, every 2 m of the edge, in mm: a line's `lift` along its route).
"""
import argparse
import glob
import json
import os
import re
import sys

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import city_osm  # noqa: E402
import edge_lists  # noqa: E402
import platform_match as pm  # noqa: E402
import sources  # noqa: E402
import track_paths  # noqa: E402
import track_styles as TS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.styles.json")
FORMAT = 1
NEAR = 40.0          # m round a path: the roads, tracks and platforms a rule can read
CROSS, LEVEL = 8.0, 4.0   # m from the path: OSM's crossing nodes on it, a road's level crossing (tools/build_line.py)
CROSS_APART = 25.0   # m: a crossing nearer the one before is the same place (tools/build_line.py)
SWITCH_GAP = 3.0     # m: two forks this near are one place (tools/di_network.py)
SIGN_PAST = 10.0     # m past a platform's front end that its stop point may stand, for its hole in the grass


class City:
    """What the rules read of the city, once: the tracks, their structures, the roads and crossings, the platforms, the
    survey and the facts."""

    def __init__(self, root=ROOT, survey=True):
        def load(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        self.g = load("city.graph.json")
        self.build = self.g["build"]
        self.T = track_paths.Tracks(self.g, load("city.speeds.json")["dir"])
        st = load("city.structures.json")
        self.bridges, self.tunnels = st["bridges"], st["tunnels"]
        _, self.roads, nodes = city_osm.city_roads(root)
        self.road_tree = shapely.STRtree([shapely.LineString(r["p"]) for r in self.roads])
        self.nodes = nodes
        self.node_tree = shapely.STRtree(shapely.points([n["at"] for n in nodes])) if nodes else None
        plats = load("city.platforms.json")
        if plats["graph"] != self.build:
            sys.exit(f"data/city.platforms.json is of graph {plats['graph']}, the graph is {self.build}: tools/city_platforms.py first")
        self.platforms, self.points = plats["platforms"], plats.get("points", [])
        self.plat_tree = shapely.STRtree([shapely.Polygon(p["p"]) if len(p["p"]) >= 3 else shapely.LineString(p["p"])
                                          if len(p["p"]) > 1 else shapely.Point(p["p"][0]) for p in self.platforms])
        self.truth = load("truth.json")
        self.survey = TS.Survey(load("city.dtm.json")) if survey else None


def chain(T, e):
    """An edge's path as a line's: (points, the route's pieces [[edge, dir, from, to, s0, s1], ...], the edge's own
    stretch of it (s0, s1), its direction in the path)."""
    seq, _ = T.chain(e)
    pts, pieces, s, own, dr = [], [], 0.0, None, 1
    for x, d in seq:
        for q in (T.pts[x] if d > 0 else T.pts[x][::-1]):
            if not pts or pts[-1] != q:
                pts.append(q)
        n = T.length[x]
        pieces.append([x, d, 0.0 if d > 0 else n, n if d > 0 else 0.0, s, s + n])
        if x == e:
            own, dr = (s, s + n), d
        s += n
    return [list(p) for p in pts], pieces, own, dr


def as_line(city, e):
    """(a line's data for edge e's path, as tools/track_styles.py reads it; the edge's stretch of its route positions;
    its direction in the path)."""
    import di_network
    T = city.T
    pts, pieces, own, dr = chain(T, e)
    rt, _ = T.path(e)
    path = shapely.LineString(pts)
    on = {x for x, *_ in pieces}
    box = path.buffer(NEAR)
    roads = [city.roads[int(k)] for k in sorted(city.road_tree.query(box, predicate="intersects"))]
    cross = []
    for k in (city.node_tree.query(box, predicate="intersects") if city.node_tree is not None else ()):
        n = city.nodes[int(k)]
        p = shapely.Point(n["at"])
        if path.distance(p) < (LEVEL if n.get("level") else CROSS):
            cross.append(path.project(p))
    crossings = []
    for s in sorted(cross):
        if not crossings or s - crossings[-1] >= CROSS_APART:
            crossings.append(round(s, 1))
    platforms, stops = [], []
    for k in sorted(city.plat_tree.query(box, predicate="intersects")):
        pl = city.platforms[int(k)]
        platforms.append({"p": pl["p"]})
        if pl.get("edge") in on:   # (a platform of this track: its own extent, to its stop point, as a line's stop has it)
            b = pm.beside([q[:2] for q in pl["p"]], rt)
            if b:
                # (its stop point where that stands just past its front end; a sign farther on in its window is another's:
                # Staré Strašnice's platform took one 40 m on, and its hole in the grass with it)
                ahead = [rt.nearest(*city.points[i]["on"])[0] for i in pl.get("points", ()) if not city.points[i].get("back")]
                stops.append({"name": "", "s": b[2], "p0": b[1],
                              "p1": max([b[2]] + [s for s in ahead if s is not None and s <= b[2] + SIGN_PAST])})
    switches, at = [], 0.0
    for (x, d, *_), (y, dy, *_) in zip(pieces, pieces[1:]):
        at += T.length[x]
        alts = [z for z in T.next.get((x, 1 if d > 0 else 0), ()) if z != (y, 0 if dy > 0 else 1)]
        if not alts or (switches and at - switches[-1]["s"] < SWITCH_GAP):
            continue
        frog = di_network._frog(T.lines[alts[0][0]], lambda dd, s=at: rt.at(min(rt.length, s + dd))[:2])
        switches.append({"s": round(at, 1), **({"frog": frog} if frog is not None else {})})
    tracks = [{"p": [list(q) for q in T.pts[int(k)]]} for k in sorted(T.tree.query(box, predicate="intersects")) if int(k) not in on]
    by = lambda runs: edge_lists.intervals(pieces, runs, 0.0)  # noqa: E731
    data = {"line": "city", "path": pts, "stops": sorted(stops, key=lambda s: s["s"]), "roads": roads, "crossings": crossings,
            "platforms": platforms, "switches": switches, "tracks": tracks, "bridges": by(city.bridges), "tunnels": by(city.tunnels),
            "route": {"graph": city.build, "path": pieces}}
    return data, own, dr


def edge_sections(city, e, opens=True, lift=False):
    """Edge e's style sections: [[from, to, style, source], ...] in metres from its first node, by from. With `lift`,
    (the sections, the rails' height over the bed every LIFT_STEP m from its first node, in mm, or None where it is
    nowhere over the bed): a style's offset blends in inside its section's ends (tools/track_styles.py `lift`), and a
    section's ends can lie on the next edge, so it is read off the whole path's sections."""
    data, (s0, s1), dr = as_line(city, e)
    found = ()
    if opens:
        import open_track
        found = open_track.found(data)
    secs = TS.sections(data, city.truth, city.survey, found)
    out = []
    for x in secs:
        a, b = max(x["s0"], s0), min(x["s1"], s1)
        if b - a <= 0.05:
            continue
        lo, hi = (a - s0, b - s0) if dr > 0 else (s1 - b, s1 - a)
        out.append([round(lo, 1), round(hi, 1), x["style"], x["source"]])
    if not lift:
        return sorted(out)
    off = TS.offsets(city.truth)
    n = int((s1 - s0) / TS.LIFT_STEP) + 2
    v = [round(TS.lift(secs, off, (s0 + min(k * TS.LIFT_STEP, s1 - s0)) if dr > 0 else (s1 - min(k * TS.LIFT_STEP, s1 - s0))) * 1000)
         for k in range(n)]
    return sorted(out), (v if any(v) else None)


def lift_at(v, t):
    """An edge's lift (mm, every LIFT_STEP m) at t metres from its first node, in metres."""
    if not v:
        return 0.0
    f = max(0.0, min(len(v) - 1.001, t / TS.LIFT_STEP))
    i = int(f)
    return (v[i] * (1 - (f - i)) + v[i + 1] * (f - i)) / 1000


def check_lift(lifts, line, mine, off):
    """A line's lift by its sections `mine` against the edges', every LIFT_STEP m of its route: (samples, those within
    a millimetre, the largest difference in metres and its route position)."""
    along = edge_lists.Along(line["route"]["path"])
    n = int(line["route"]["path"][-1][5] / TS.LIFT_STEP)
    same, worst = 0, (0.0, None)
    for k in range(n + 1):
        s = k * TS.LIFT_STEP
        hit = along.at(s)
        d = abs(TS.lift(mine, off, s) - (lift_at(lifts[hit[0]], hit[1]) if hit else 0.0))
        same += d <= 0.001
        if d > worst[0]:
            worst = (d, s)
    return n + 1, same, worst


def style_at(secs, t):
    return next((x[2] for x in secs if x[0] <= t <= x[1]), None)


def check(styles, line, mine, step=1.0):
    """A line's style sections `mine` against the edges' read along its route: (metres the same, {(the line's, the
    edges'): metres}, the runs that differ [(s0, s1, the line's, the edges')])."""
    pieces = line["route"]["path"]
    along = edge_lists.Along(pieces)
    n = int(pieces[-1][5] // step)
    same, differ, runs = 0, {}, []
    for k in range(n + 1):
        s = k * step
        a = next((x["style"] for x in mine if x["s0"] <= s <= x["s1"]), None)
        hit = along.at(s)
        b = style_at(styles[hit[0]], hit[1]) if hit else None
        if a == b:
            same += 1
            continue
        differ[(a, b)] = differ.get((a, b), 0) + 1
        if runs and runs[-1][1] >= s - step and runs[-1][2:] == [a, b]:
            runs[-1][1] = s
        else:
            runs.append([s, s, a, b])
    return same, differ, runs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with each built line's styles along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
    ap.add_argument("--list", type=int, default=0, help="with --check: the N longest runs that differ, per line")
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
        todo = sorted({x[0] for L in lines.values() for x in L["route"]["path"]})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges")
    styles, lifts = [[] for _ in range(n)], [None] * n
    for k, e in enumerate(todo):
        styles[e], lifts[e] = edge_sections(city, e, lift=True)
        if (k + 1) % 200 == 0:
            print(f"  {k + 1} edges, {time.time() - t0:.0f} s", flush=True)
    by = {}
    for secs in styles:
        for a, b, style, _ in secs:
            by[style] = by.get(style, 0) + b - a
    print(f"the tracks' styles ({city.build}): " + ", ".join(f"{k} {v / 1000:.1f} km" for k, v in sorted(by.items()))
          + f"; {time.time() - t0:.0f} s")
    if args.check:
        lifted = []
        print("| line | metres | the same | differ | by (the line's, the edges') |\n|---|---|---|---|---|")
        for ln, L in lines.items():
            if L["route"]["graph"] != city.build:
                print(f"| {ln} | built against graph {L['route']['graph']}: not compared | | | |")
                continue
            # (the line's sections as the facts give them now, not its built file's: the two are laid by the same facts)
            import open_track
            with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
                mine = TS.sections(L, city.truth, TS.Survey(json.load(f)), open_track.found(L))
            same, differ, runs = check(styles, L, mine)
            lifted.append((ln, *check_lift(lifts, L, mine, TS.offsets(city.truth))))
            total = same + sum(differ.values())
            what = ", ".join(f"{a or 'panels'} / {b or 'panels'} {v}" for (a, b), v in sorted(differ.items(), key=lambda kv: -kv[1]))
            print(f"| {ln} | {total} | {same} ({100 * same / max(1, total):.1f} %) | {total - same} | {what} |")
            for s0, s1, a, b in sorted(runs, key=lambda r: r[0] - r[1])[:args.list]:
                print(f"    s {s0:.0f}-{s1:.0f} ({s1 - s0 + 1:.0f} m): the line's {a or 'panels'}, the edges' {b or 'panels'}")
        print("| line | lift samples | within 1 mm | the largest difference |\n|---|---|---|---|")
        for ln, total, same, (d, at) in lifted:
            print(f"| {ln} | {total} | {same} ({100 * same / max(1, total):.1f} %) | {d * 1000:.0f} mm" + (f" at s {at:.0f}" if at is not None else "") + " |")
        return 0
    doc = {"format": FORMAT, "graph": city.build, "styles": styles, "lift": {"step": TS.LIFT_STEP, "unit": 0.001, "v": lifts}}
    doc["provenance"] = sources.stamp("edge_styles.py", {"styles": sources.single("tracks", "di", sum(1 for s in styles if s), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
