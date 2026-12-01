# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tram platforms (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §2-§3): every tram platform
beside a track of the city's graph, each with PID's stop where one stands on it, once for the city.

    python -P -E tools/city_platforms.py           # data/city.platforms.json
    python -P -E tools/city_platforms.py --check   # against each built line's `platforms`, nothing written

As tools/platforms.py builds a line's (the rules: tools/platform_match.py), with the city in the line's place:
- **OSM's platforms:** the tram platform ways (`tram_platform`) with a point within SIDE m of a track of the graph,
  any track: a platform no route passes is kept, marked as a line's are (`unused`, or `twin`).
- **PID's stops:** every tram stop of the pinned timetable (`tram_lines`) within STOP_NEAR m of a route.
- **The paths a platform lies beside** are the timetable's routes over the graph (data/city.routes.json), in their
  direction of travel: a stop point stands where the tram's front stops, up to AHEAD m past the end OSM drew, which on
  the graph can be the next edge. A set of routes that covers every (edge, direction) any route runs is enough
  (`covering`: the routes sharing a track give a platform the same side and distance).

Each platform is a line's record: {p, area, w, shelter, name} with {stop, id, code, lines} or `twin` / `unused`, `fb`
(PID's point where OSM has no platform), the same on every line that passes it. A line's own list differs from the
city's where the line saw less: a stop of another line beside its track, taken for unused or left out.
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
import platform_match as pm  # noqa: E402
import sources  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.platforms.json")
ROUTES = os.path.join(ROOT, "data", "city.routes.json")
FORMAT = 1
STOP_NEAR = 10.0   # m: a PID tram stop this near a route is on it (tools/platforms.py)
REACH = 60.0       # m round a platform's or a stop's points: the routes it can lie beside (over SIDE and AHEAD)
# (what tools/platforms.py writes of a platform; tools/placement.py adds where a line draws it: path, side, s0, s1 ...)
FIELDS = ("p", "area", "w", "shelter", "name", "code", "stop", "lines", "id", "twin", "unused", "gtfs", "fb")


def is_platform(t):
    return t.get("public_transport") == "platform" or t.get("railway") == "platform"


def covering(routes):
    """The routes that between them run every (edge, direction) any covered route runs: the one running the most not
    yet run first, ties by its shape's name."""
    todo = {r["shape"]: {(e, d) for e, d, _, _ in r["edges"]} for r in routes if r.get("status") == "covered" and r["edges"]}
    out, left = [], set().union(*todo.values()) if todo else set()
    while left:
        shape = min(todo, key=lambda s: (-len(todo[s] & left), s))
        out.append(shape)
        left -= todo.pop(shape)
    return out


def route_points(lines, edges):
    """A route's points over the graph's edges (`lines`), its pieces end to end."""
    from graph_routes import _piece_points
    out = []
    for piece in edges:
        for q in _piece_points(lines, piece):
            q = (round(q[0], 3), round(q[1], 3))
            if not out or out[-1] != q:
                out.append(q)
    return out


def osm_platforms(ways, xy, tracks, side=pm.SIDE):
    """A line's platform records from OSM's ways (tools/platforms.py), those with a point within `side` of `tracks`."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if "geometry" not in e or len(e["geometry"]) < 2 or not pm.tram_platform(t):
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [[round(float(a), 2), round(float(b), 2)] for a, b in zip(x, y)]
        near = tree.query(shapely.points(pts), predicate="dwithin", distance=side)
        if not len(near[0]):
            continue
        area = int(pts[0] == pts[-1] and len(pts) > 3)
        try:
            w = float(str(t.get("width", "")).replace(",", ".").split()[0])
        except (ValueError, IndexError):
            w = 0
        out.append({"p": pts[:-1] if area else pts, "area": area, "w": w,
                    "shelter": int(t.get("shelter") == "yes"), "name": t.get("name", "")})
    return out


def gtfs_stops(rd, active, xy, paths, near=STOP_NEAR):
    """PID's tram platforms within `near` of a route (`paths`: their lines): [{id, name, code, q, lines}]."""
    lines_of = pm.tram_lines(rd, active)
    tree = shapely.STRtree(paths)
    out = []
    for r in rd("stops.txt"):
        if r["stop_id"] not in lines_of:
            continue
        x, y = xy(float(r["stop_lat"]), float(r["stop_lon"]))
        q = [round(float(x), 2), round(float(y), 2)]
        if len(tree.query(shapely.Point(q), predicate="dwithin", distance=near)):
            out.append({"id": r["stop_id"], "name": r["stop_name"], "code": r["platform_code"], "q": q,
                        "lines": sorted(lines_of[r["stop_id"]], key=lambda v: (len(v), v))})
    return out


def platforms(out, gtfs, routes):
    """`out` (OSM's platforms) with PID's stops on them, the leftovers marked and PID's stops without a platform added,
    as tools/platforms.py does for a line; `routes`: [(its line, its Route)]."""
    tree = shapely.STRtree([ln for ln, _ in routes])

    def near(pts):
        box = shapely.box(min(q[0] for q in pts) - REACH, min(q[1] for q in pts) - REACH,
                          max(q[0] for q in pts) + REACH, max(q[1] for q in pts) + REACH)
        return [routes[int(k)][1] for k in sorted(tree.query(box, predicate="intersects"))]

    on = pm.match(out, gtfs, near)
    used = set(on.values())
    for j, i in on.items():
        s = gtfs[i]
        out[j].update({"name": s["name"], "code": s["code"], "stop": s["q"], "lines": s["lines"], "id": s["id"]})
    pm.leftovers(out, near)
    for i, s in enumerate(gtfs):
        if i not in used:
            out.append({"p": [s["q"]], "gtfs": 1, "area": 0, "w": 0, "shelter": 0, "name": s["name"], "code": s["code"],
                        "stop": s["q"], "lines": s["lines"], "id": s["id"]})
    for pl in out:
        pl["fb"] = 1 if pl.get("gtfs") else 0
    return out


def build(root=ROOT):
    """The city's platforms from the graph, its routes, OSM's extract and the pinned timetable."""
    from build_line import gtfs_open
    from geo import Frame
    import osm_local
    from placement import Route
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(ROUTES if root == ROOT else os.path.join(root, "data", "city.routes.json"), encoding="utf-8") as f:
        R = json.load(f)
    if R["graph"] != g["build"]:
        sys.exit(f"data/city.routes.json is of graph {R['graph']}, the graph is {g['build']}: tools/graph_routes.py first")
    F = Frame()
    lines = [shapely.LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    by_shape = {r["shape"]: r for r in R["routes"]}
    routes = []
    for shape in covering(R["routes"]):
        pts = route_points(lines, by_shape[shape]["edges"])
        if len(pts) > 1:
            routes.append((shapely.LineString(pts), Route(pts)))
    rd, active = gtfs_open()
    stops = gtfs_stops(rd, active, F.xy, [ln for ln, _ in routes])
    out = platforms(osm_platforms(osm_local.ways(is_platform), F.xy, lines), stops, routes)
    return g, out, {"routes": len(routes), "stops": len(stops)}


def lines_check(out, root=ROOT):
    """Each built line's `platforms` against the city's: [(line, its platforms, the same, differ [(name, code, what)],
    not in the city's [name])], a platform being the same one by its outline."""
    by = {json.dumps(p["p"]): p for p in out}
    rows = []
    for path in sorted(glob.glob(os.path.join(root, "data", "line*.json")), key=lambda p: (len(p), p)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(path))
        if not m:
            continue
        with open(path, encoding="utf-8") as f:
            mine = json.load(f).get("platforms") or []
        same, differ, missing = 0, [], []
        for p in mine:
            c = by.get(json.dumps(p["p"]))
            if c is None:
                missing.append(f"{p.get('name')} {p.get('code', '')}".strip())
            elif all(p.get(k) == c.get(k) for k in FIELDS):
                same += 1
            else:
                differ.append((p.get("name"), p.get("code", ""), {k: (p.get(k), c.get(k)) for k in FIELDS if p.get(k) != c.get(k)}))
        rows.append((m.group(1), len(mine), same, differ, missing))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with each built line's platforms; write nothing")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    g, out, n = build()
    osm = sum(1 for p in out if not p["fb"])
    print(f"the city's platforms ({g['build']}): {len(out)} ({osm} of OSM, {sum(p['area'] for p in out)} areas, "
          f"{len(out) - osm} from PID only); {n['stops']} PID tram platforms, {sum(1 for p in out if p.get('stop') and not p['fb'])} "
          f"on an OSM platform; {sum(p.get('twin', 0) for p in out)} the other way of one, {sum(p.get('unused', 0) for p in out)} "
          f"unused; beside {n['routes']} routes covering the timetable's tracks")
    if args.check:
        print("| line | platforms | the same | differ | not in the city's |\n|---|---|---|---|---|")
        for ln, total, same, differ, missing in lines_check(out):
            print(f"| {ln} | {total} | {same} | {len(differ)} | {len(missing)} |")
            for name, code, what in differ:
                print(f"    {name} {code}: {what}")
            for name in missing:
                print(f"    not in the city's: {name}")
        return 0
    doc = {"format": FORMAT, "graph": g["build"], "platforms": out}
    doc["provenance"] = sources.stamp("city_platforms.py", {"platforms": sources.entry("stops", [osm, len(out) - osm])})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
