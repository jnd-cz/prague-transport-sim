# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track styles on every edge of the city's graph (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §2):
what a line's `styles` are along its route, laid once for each track, whichever lines run it.

    python -P -E tools/edge_styles.py                # data/city.styles.json
    python -P -E tools/edge_styles.py --check        # against each built line's sections by the same facts, along its route
    python -P -E tools/edge_styles.py --check --lines 23 --list 20
    python -P -E tools/edge_styles.py --written      # the written sections kept, their lift worked out again

The rules are tools/track_styles.py's, unchanged (`sections`: the maintainer's marks, the grassed-track list, the
answered reviews, the survey's grass, the lidar's open ballast, the holes at streets, footways and platforms, the
junctions and road crossings). They read a stretch of track with what lies round it, so each edge is given to them as
a line of its own (`as_line`): the edge continued both ways as tools/track_paths.py runs it (a rule looks some tens of
metres along the track: a platform's hole, a junction's pad, a run of grass joined over a gap), with
- the roads, footways and crossing nodes of the city (tools/city_osm.py), the platforms (data/city.platforms.json),
- the other tracks round it, its facing switches from the graph's passes, its bridges and tunnels
  (data/city.structures.json),
- the city's survey (data/city.dtm.json) and the facts (data/truth.json).
The sections on the edge itself are kept: [[from, to, style, source], ...] in metres from its first node. Where after
all of them only the default panels lie on a whole piece of track, the readings of the orthophoto lay it (`photo`:
tools/style_reading.py `settled`, #1114): last, over nothing, and once for the whole city, as a piece runs over many
edges. A line's file takes them from here (tools/track_styles.py `with_photo`). And the rails' height over the bed by them (`lift`, every 2 m of the edge, in mm: a line's `lift` along its route), worked
out from all the edges' sections as one field over the graph (tools/edge_lift.py), not edge by edge.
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
import edge_lift  # noqa: E402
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
LIFT_NEAR = 0.03     # m: a line's lift and the edges' this near differ by where a ramp starts, by 2 m at most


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
        self.scheme = TS.Scheme.load(root)   # (IPR's network scheme, the baseline: tools/ipr_track_scheme.py, #1112)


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


def edge_sections(city, e, opens=True):
    """Edge e's style sections: [[from, to, style, source], ...] in metres from its first node, by from."""
    return path_sections(city, [e], opens)[0]


def path_sections(city, edges, opens=True):
    """Lay the whole directed path once. Each requested edge reads its own stretch, in its own direction."""
    data, _, _ = as_line(city, edges[0])
    return _sections(city, edges, data, city.survey, opens)


def _sections(city, edges, data, survey, opens):
    found = ()
    if opens:
        import open_track
        found = open_track.found(data)
    secs = TS.sections(data, city.truth, survey, found, scheme=city.scheme)
    spans = {x: (s0, s1, d) for x, d, _, _, s0, s1 in data["route"]["path"]}
    return [clip_sections(secs, *spans[e]) for e in edges]


class SurveyReads:
    """Keep the exact answers used by a path, including boundary ties and negative probes."""

    def __init__(self, survey):
        self.survey = survey
        self.queries = []

    def class_at(self, x, y):
        value = self.survey.class_at(x, y)
        self.queries.append((False, float(x), float(y), value))
        return value

    def carriageway(self, x, y):
        value = self.survey.carriageway(x, y)
        self.queries.append((True, float(x), float(y), value))
        return value

    @staticmethod
    def matches(survey, queries):
        return all((survey.carriageway(x, y) if road else survey.class_at(x, y)) == value
                   for road, x, y, value in queries)


def style_store(folder, root=ROOT):
    """The common inputs to track marks, the scheme and open_track's rail and terrain samples."""
    import city_cache
    import dtmp_tracks
    import geo
    import ipr_dtm
    di = dtmp_tracks.di_checked()
    archive, _ = dtmp_tracks.archive_checked()
    files = [os.path.join(root, "data", name + ".json") for name in ("city.graph", "city.speeds", "truth")]
    files.extend([ipr_dtm.TIF, os.path.join(geo.GRID_DIR, geo.GRID)])
    scheme = os.path.join(root, "data", "city.scheme.json")
    shared = [city_cache.file_hash(p) for p in files]
    shared += [di, archive, city_cache.file_hash(scheme) if os.path.exists(scheme) else None,
               geo.pyproj.__version__, geo.pyproj.proj_version_str, ipr_dtm.PILLOW_LZW,
               getattr(getattr(ipr_dtm, "Image", None), "__version__", None)]
    return city_cache.Store(folder, ("edge_styles", "track_styles", "track_graph", "track_paths", "track_marks",
                                     "graph_routes", "edge_lists", "open_track", "route", "dtmp_tracks", "dtm_di",
                                     "geo", "sources", "ipr_dtm", "ipr_pits"), shared)


class CachedStyles:
    def __init__(self, store):
        self.store = store

    def __call__(self, city, edges):
        # Rebuild the path description each time. It includes the actual roads,
        # crossings, switches, stops and platforms, in the order the rules see.
        data, _, _ = as_line(city, edges[0])
        key = self.store.key(edges, data, city.scheme is not None)
        body = self.store.get(key)
        if body is not None:
            rows, queries = json.loads(body)
            if SurveyReads.matches(city.survey, queries):
                return rows, True
        reads = SurveyReads(city.survey)
        rows = _sections(city, edges, data, reads, True)
        self.store.put(key, json.dumps([rows, reads.queries], separators=(",", ":")).encode())
        return rows, False


def clip_sections(secs, s0, s1, dr):
    out = []
    for x in secs:
        a, b = max(x["s0"], s0), min(x["s1"], s1)
        if b - a <= 0.05:
            continue
        lo, hi = (a - s0, b - s0) if dr > 0 else (s1 - b, s1 - a)
        out.append([round(lo, 1), round(hi, 1), x["style"], x["source"]])
    return sorted(out)


def path_groups(tracks, todo):
    """Edges with identical directed surroundings, longer paths first to keep the last workers busy."""
    groups = {}
    for e in todo:
        groups.setdefault(tuple(tracks.chain(e)[0]), []).append(e)
    return [groups[p] for p in sorted(groups, key=lambda p: -sum(tracks.length[e] for e, _ in p))]


def _start_paths(factory, calculate):
    global _city, _calculate
    _city, _calculate = factory(), calculate


def _path(edges):
    return _calculate(_city, edges)


def fill_paths(city, todo, values, calculate, jobs, start):
    """Scatter path results back into graph order before the shared lift or junction pass."""
    import time
    from concurrent.futures import ProcessPoolExecutor
    import sysinfo
    groups = path_groups(city.T, todo)
    if not groups:
        return
    n = min(len(groups), sysinfo.workers(3.5, most=jobs))
    print(f"  {len(groups)} directed paths, {n} workers", flush=True)

    def collect(results):
        done = reused = 0
        for edges, rows in zip(groups, results, strict=True):
            if isinstance(calculate, CachedStyles):
                rows, hit = rows
                reused += hit
            for e, row in zip(edges, rows, strict=True):
                values[e] = row
            if done // 200 < (done + len(edges)) // 200:
                print(f"  {done + len(edges)} edges, {time.time() - start:.0f} s", flush=True)
            done += len(edges)
        if isinstance(calculate, CachedStyles):
            print(f"  styles: reused {reused} of {len(groups)} paths", flush=True)

    if n == 1:
        collect(calculate(city, edges) for edges in groups)
    else:
        with ProcessPoolExecutor(n, initializer=_start_paths, initargs=(type(city), calculate)) as pool:
            collect(pool.map(_path, groups))


def lay_photo(city, styles, root=ROOT, log=print):
    """The readings of the orthophoto laid where only the default panels lie (tools/style_reading.py `settled`, #1114), into
    `styles`; the settled pieces."""
    import style_reading as R
    found = R.settled(city.T, styles, city.truth, root, log=log)
    for e, secs in R.on_edges(city.T, found, styles).items():
        styles[e] = sorted(styles[e] + secs)
    return found


def lifts_of(city, styles):
    """Every edge's lift from the edges' sections (tools/edge_lift.py `field`), in mm every LIFT_STEP m."""
    ed = city.g["edges"]
    return edge_lift.field(ed["a"], ed["b"], city.T.length, styles, TS.offsets(city.truth), city.g["passes"])


def lift_at(v, t, length=None):
    """An edge's lift (mm, every LIFT_STEP m from its first node, the last sample at its end) at t metres, in metres."""
    if not v:
        return 0.0
    f = max(0.0, min(len(v) - 1.0, t / TS.LIFT_STEP))
    i = min(int(f), max(0, len(v) - 2))
    j = min(i + 1, len(v) - 1)
    # (the last sample stands at the edge's end, nearer than a step to the one before)
    w = f - i if length is None or j < len(v) - 1 else min(1.0, (t - i * TS.LIFT_STEP) / max(1e-9, length - i * TS.LIFT_STEP))
    return (v[i] * (1 - w) + v[j] * w) / 1000


def lift_steps(city, lifts, limit=0.01):
    """The passes between two edges where the lift at their shared node differs by over `limit` m: [(metres, edge, end,
    edge, end)], the largest first. A tram runs from one onto the other: the bed would step there."""
    P, T, out = city.g["passes"], city.T, []
    for i in range(0, len(P), 4):
        a, ea, b, eb = P[i:i + 4]
        d = abs(lift_at(lifts[a], T.length[a] if ea else 0.0, T.length[a]) - lift_at(lifts[b], T.length[b] if eb else 0.0, T.length[b]))
        if d > limit:
            out.append((d, a, ea, b, eb))
    return sorted(out, reverse=True)


def check_lift(city, lifts, line, mine, off):
    """A line's lift by its sections `mine` against the edges', every LIFT_STEP m of its route: (samples, those within
    a millimetre, those within LIFT_NEAR, the largest difference in metres and its route position, the stretches over
    LIFT_NEAR [(s0, s1, the largest difference)] the largest first). A ramp is 17 mm a metre at its steepest: a
    section's end 0.1 m off, as the sections are written, is 2 mm there, and the lidar's ballast is read every 2 m from
    a path's start, so a run's end falls up to 2 m apart on an edge's path and on a line's."""
    along = edge_lists.Along(line["route"]["path"])
    n = int(line["route"]["path"][-1][5] / TS.LIFT_STEP)
    same, near, worst, runs = 0, 0, (0.0, None), []
    for k in range(n + 1):
        s = k * TS.LIFT_STEP
        hit = along.at(s)
        d = abs(TS.lift(mine, off, s) - (lift_at(lifts[hit[0]], hit[1], city.T.length[hit[0]]) if hit else 0.0))
        same += d <= 0.001
        near += d <= LIFT_NEAR
        if d > worst[0]:
            worst = (d, s)
        if d > LIFT_NEAR:
            if runs and runs[-1][1] >= s - TS.LIFT_STEP:
                runs[-1][1:] = [s, max(runs[-1][2], d)]
            else:
                runs.append([s, s, d])
    return n + 1, same, near, worst, sorted(runs, key=lambda r: -r[2])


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
    ap.add_argument("--jobs", type=int, default=os.environ.get("TRAM_CITY_JOBS", "1"), help="maximum workers for independent directed paths")
    ap.add_argument("--check", action="store_true", help="compare with each built line's styles along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
    ap.add_argument("--list", type=int, default=0, help="with --check: the N longest runs that differ, per line")
    ap.add_argument("--written", action="store_true", help="the sections of data/city.styles.json, not laid again (their lift is)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import time
    t0 = time.time()
    city = City()
    n = len(city.T.lines)
    lines = {}
    # (the built lines only for --check: the city's build reads none, a rebuild writes them after it, #1208)
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")) if args.check else (), key=lambda q: (len(q), q)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(p))
        if m and (not args.lines or m.group(1) in args.lines.split(",")):
            with open(p, encoding="utf-8") as f:
                lines[m.group(1)] = json.load(f)
    todo = range(n)
    if args.check and args.lines:
        # (with the edges the lift at theirs reads: a bed's end up to a ramp away, on another edge)
        ed = city.g["edges"]
        todo = edge_lift.around(ed["a"], ed["b"], city.T.length, {x[0] for L in lines.values() for x in L["route"]["path"]})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges")
    styles = [[] for _ in range(n)]
    if args.written:
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
        if doc["graph"] != city.build:
            sys.exit(f"{os.path.relpath(OUT, ROOT)} is of graph {doc['graph']}, the graph is {city.build}: lay the styles first")
        styles, todo = doc["styles"], ()
    import city_cache
    folder = city_cache.directory("track-styles") if not (args.check or args.written) else None
    calculate = CachedStyles(style_store(folder)) if folder else path_sections
    fill_paths(city, todo, styles, calculate, args.jobs, t0)
    if not (args.check or args.written):   # (--check holds the rules on an edge against those on a line: a line only copies these)
        lay_photo(city, styles)
    lifts = lifts_of(city, styles)
    by, src = {}, {}
    for secs in styles:
        for a, b, style, source in secs:
            by[style] = by.get(style, 0) + b - a
            src[(style, source)] = src.get((style, source), 0) + b - a
    print(f"the tracks' styles ({city.build}): " + ", ".join(f"{k} {v / 1000:.1f} km" for k, v in sorted(by.items()))
          + f"; {time.time() - t0:.0f} s")
    print("  by what laid them: " + ", ".join(f"{st} ({so}) {v / 1000:.1f}" for (st, so), v in sorted(src.items())))
    steps = lift_steps(city, lifts)
    print(f"the lift: {sum(1 for v in lifts if v)} edges lifted; it steps by over 10 mm at {len(steps)} of {len(city.g['passes']) // 4} passes"
          + "".join(f"\n   {d * 1000:.0f} mm: edge {a} ({style_at(styles[a], city.T.length[a] - 0.2 if ea else 0.2) or 'panels'}) "
                    f"- edge {b} ({style_at(styles[b], city.T.length[b] - 0.2 if eb else 0.2) or 'panels'})"
                    for d, a, ea, b, eb in steps[:args.list]))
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
                mine = TS.sections(L, city.truth, TS.Survey(json.load(f)), open_track.found(L), scheme=city.scheme)
            same, differ, runs = check(styles, L, mine)
            lifted.append((ln, *check_lift(city, lifts, L, mine, TS.offsets(city.truth))))
            total = same + sum(differ.values())
            what = ", ".join(f"{a or 'panels'} / {b or 'panels'} {v}" for (a, b), v in sorted(differ.items(), key=lambda kv: -kv[1]))
            print(f"| {ln} | {total} | {same} ({100 * same / max(1, total):.1f} %) | {total - same} | {what} |")
            for s0, s1, a, b in sorted(runs, key=lambda r: r[0] - r[1])[:args.list]:
                print(f"    s {s0:.0f}-{s1:.0f} ({s1 - s0 + 1:.0f} m): the line's {a or 'panels'}, the edges' {b or 'panels'}")
        print(f"| line | lift samples | within 1 mm | within {LIFT_NEAR * 1000:.0f} mm | stretches over that | the largest difference |\n"
              "|---|---|---|---|---|---|")
        for ln, total, same, near, (d, at), runs in lifted:
            print(f"| {ln} | {total} | {same} ({100 * same / max(1, total):.1f} %) | {near} ({100 * near / max(1, total):.2f} %) | "
                  f"{len(runs)} | {d * 1000:.0f} mm" + (f" at s {at:.0f}" if at is not None else "") + " |")
            for s0, s1, dd in runs[:args.list]:
                print(f"    s {s0:.0f}-{s1:.0f}: {dd * 1000:.0f} mm")
        return 0
    doc = {"format": FORMAT, "graph": city.build, "styles": styles, "lift": {"step": TS.LIFT_STEP, "unit": 0.001, "v": lifts}}
    doc["provenance"] = sources.stamp("edge_styles.py", {
        "styles": sources.single("streets", "zps", sum(1 for s in styles if s), "edges"),
        "read": sources.single("trackSurface", "ortho", sum(1 for s in styles if any(x[3] == "photo" for x in s)), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
