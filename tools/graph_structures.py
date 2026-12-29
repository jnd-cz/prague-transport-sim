# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's structures along the city's track graph (#715 step 1; docs/decisions/2026-11-29-city-data-model.md §2).

    python -P -E tools/graph_structures.py        # data/city.structures.json from data/city.graph.json and OSM

For every edge of data/city.graph.json (tools/track_graph.py), from the city's OSM extract (tools/osm_local.py):
- `bridges`, `tunnels`: the runs along the edge [from, to] in metres from its first node where an OSM tram way lies
  along it tagged as on a bridge (`bridge` not "no"), or in a tunnel (`tunnel` not "no", `covered=yes` or a layer
  under 0 that is no cutting's), as tools/build_line.py reads a line's; runs under BRIDGE_MIN / TUNNEL_MIN m left out,
  as there. A tunnel of its own (`tube`, below) is whole where OSM's ways only seem to break it (`whole`, #449): they
  lie up to 5 m off the graph's tracks underground, past NEAR, and Barrandov's west tunnel had 103 m without a tunnel
  under a roundabout on one track; its streets were level crossings there. The break is false only where OSM's nearest
  tram way along it is a tunnel's all the way (the city's seven are; in its four true ones it is open track's).
- `tunnel_kinds`: what each of the edge's `tunnels` runs is, from the tags of the ways along it (#1152): `tube`, a
  tunnel of its own (`tunnel=yes`: Vysehrad, Barrandov's two), or `hall`, a track under a roof or inside a building
  (`covered=yes`, `tunnel=covered`, `tunnel=building_passage`: the depots' halls), which is its building's to draw.
- `under`: the roads crossing under the edge with their clearance, as tools/clearances.py lists a line's: a road
  that posts `maxheight` (`maxheight:physical` first) or crosses on one of the edge's bridges; the posted metres, or
  4.2 m on car roads and 2.5 m on footways where there is no sign (`default`, untagged), null for `below_default`.
  [at, mh, kind, name, way id, the tag as given, tunnel].
- `headroom` (one list for the city): the ways near the tracks that post a clearance (tools/headroom.py).
Not yet: the survey's decks and IPR's ramps (tools/line_structures.py reads each line's survey): they come with the
survey by tile (#715 step 4).
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
from atomic import replacing  # noqa: E402
import headroom  # noqa: E402
from headroom import CAR, metres  # noqa: E402
import sources  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.structures.json")
WALK = {"footway", "cycleway", "path", "pedestrian", "steps", "track", "bridleway"}  # (tools/clearances.py)
SAMPLE = 1.0                 # m along an edge where the tram ways are read
NEAR, ALONG = 2.0, 0.7       # m, |cos|: a tram way along the edge (tools/osm_speeds.py)
BRIDGE_MIN, TUNNEL_MIN = 8.0, 3.0  # m: shorter runs are left out (tools/build_line.py spans)
TUBE_NEAR = 8.0              # m: OSM's tram way this near along a break in a tube says whether it is one (`whole`)
CELL = 20.0


def on_bridge(t):
    return t.get("bridge") not in (None, "no")


def in_tunnel(t):
    # (a layer under 0 alone is a tunnel only off a cutting: Barrandov's cuttings, `cutting=right` and `layer=-1`,
    # the stop Chaplinovo namesti in one, were tunnels, the only 7 ways of the city's trams a layer alone decided, #1152)
    layer = t.get("layer", "0")
    return (t.get("tunnel") not in (None, "no") or t.get("covered") == "yes"
            or (layer.lstrip("-").isdigit() and int(layer) < 0 and t.get("cutting") in (None, "no")))


HALL = {"covered", "building_passage"}  # (`tunnel`'s values of a track under a roof or through a building)


def tunnel_kind(t):
    """What a way in a tunnel is: `tube`, a tunnel of its own, or `hall`, under a roof or inside a building."""
    v = t.get("tunnel")
    return "tube" if v not in (None, "no") and v not in HALL else "hall" if v in HALL or t.get("covered") == "yes" else "tube"


def _grid(ways, xy):
    grid = {}
    for w in ways:
        xs, ys = xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
        pts = list(zip([float(v) for v in xs], [float(v) for v in ys]))
        kind = "bridge" if on_bridge(w["tags"]) else "tunnel" if in_tunnel(w["tags"]) else None
        for a, b in zip(pts, pts[1:]):
            for ix in range(int(min(a[0], b[0]) // CELL), int(max(a[0], b[0]) // CELL) + 1):
                for iy in range(int(min(a[1], b[1]) // CELL), int(max(a[1], b[1]) // CELL) + 1):
                    grid.setdefault((ix, iy), []).append((a, b, kind, tunnel_kind(w["tags"]) if kind == "tunnel" else None))
    return grid


def _runs(flags, step, kind, least):
    """The runs of `kind` among an edge's samples, [[from, to], ...]: those of `least` m or more, and any that reach the
    edge's end, where the structure may go on along the next edge (a line joins them and drops a short one whole, #715:
    a bridge starting 3.8 m before an edge's end lost that piece, and began 3.6 m late on line 9 at s 19,925)."""
    out, start = [], None
    for k, f in enumerate(flags + [None]):
        if f == kind and start is None:
            start = k
        elif f != kind and start is not None:
            a, b = start * step, (k - 1) * step
            if b - a >= least or (b - a > 0 and (start == 0 or k == len(flags))):
                out.append([round(a, 1), round(b, 1)])
            start = None
    return out


def _structure_ends(trams, xy):
    """{(cell x, cell y): [(x, y, kind), ...]}: where each bridge or tunnel way of the trams begins and ends."""
    out = {}
    for w in trams:
        kind = "bridge" if on_bridge(w["tags"]) else "tunnel" if in_tunnel(w["tags"]) else None
        if kind is None:
            continue
        xs, ys = xy([w["geometry"][k]["lat"] for k in (0, -1)], [w["geometry"][k]["lon"] for k in (0, -1)])
        for x, y in zip(xs, ys):
            out.setdefault((int(float(x) // CELL), int(float(y) // CELL)), []).append((float(x), float(y), kind))
    return out


def _snap(line, rs, ends, kind, step):
    """Each run's ends moved to the node where its structure's way begins or ends, projected onto the edge: within NEAR
    m of it and a sample and a half of the run's end (the node lies between the run's last sample and the next, a
    hair past it at the Most Legií's east end; the samples put an end up to a metre off the node a line's span ends
    at, #715 step 2)."""
    from shapely.geometry import Point
    out = []
    for a, b in rs:
        got = []
        for v in (a, b):
            q = line.interpolate(v)
            best = None
            for cx in (int(q.x // CELL) - 1, int(q.x // CELL), int(q.x // CELL) + 1):
                for cy in (int(q.y // CELL) - 1, int(q.y // CELL), int(q.y // CELL) + 1):
                    for x, y, k in ends.get((cx, cy), ()):
                        if k != kind or line.distance(Point(x, y)) > NEAR:
                            continue
                        t = line.project(Point(x, y))
                        if abs(t - v) <= 1.5 * step and (best is None or abs(t - v) < abs(best - v)):
                            best = t
            got.append(v if best is None else best)
        if got[1] > got[0]:
            out.append([round(got[0], 2), round(got[1], 2)])
    return out


def runs(g, trams, xy):
    """Each edge's bridge and tunnel runs from the tram ways along it, their ends at the structures' nodes."""
    from shapely.geometry import LineString
    grid = _grid(trams, xy)
    ends = _structure_ends(trams, xy)
    bridges, tunnels, kinds, lines = [], [], [], []
    for i in range(len(g["edges"]["a"])):
        line = LineString(track_graph.edge_points(g, i))
        lines.append(line)
        n = max(1, math.ceil(line.length / SAMPLE - 1e-9))
        flags, subs = [], []
        for k in range(n + 1):
            t = min(line.length, k * SAMPLE)
            p, q = line.interpolate(t), line.interpolate(min(line.length, t + 0.5))
            o = line.interpolate(max(0.0, t - 0.5))
            hx, hy = q.x - o.x, q.y - o.y
            hl = math.hypot(hx, hy) or 1
            best, bd, sub = None, NEAR, None
            for a, b, kind, tk in grid.get((int(p.x // CELL), int(p.y // CELL)), []):
                sx, sy = b[0] - a[0], b[1] - a[1]
                l2 = sx * sx + sy * sy or 1e-9
                u = ((p.x - a[0]) * sx + (p.y - a[1]) * sy) / l2
                if not -0.01 <= u * math.sqrt(l2) <= math.sqrt(l2) + 0.01:
                    continue  # (beside the way, not past its end: else every run grew NEAR m at its ends)
                d = math.hypot(a[0] + sx * u - p.x, a[1] + sy * u - p.y)
                # (at a structure's end its way and the one before it are as near: the structure's, so a run begins at
                # its node, as a line's span does)
                if (d < bd or (d == bd and kind)) and abs((sx * hx + sy * hy) / (math.sqrt(l2) * hl)) > ALONG:
                    best, bd, sub = kind, d, tk
            flags.append(best)
            subs.append(sub if best == "tunnel" else None)
        bridges.append(_snap(line, _runs(flags, SAMPLE, "bridge", BRIDGE_MIN), ends, "bridge", SAMPLE))
        tunnels.append(_snap(line, _runs(flags, SAMPLE, "tunnel", TUNNEL_MIN), ends, "tunnel", SAMPLE))
        # (a run's kind: that of most of its samples)
        ks = []
        for a, b in tunnels[-1]:
            got = [s for s in subs[max(0, math.floor(a / SAMPLE)):math.ceil(b / SAMPLE) + 1] if s]
            ks.append("hall" if got and 2 * got.count("hall") > len(got) else "tube")
        kinds.append(ks)
    return bridges, *whole(lines, tunnels, kinds, trams, xy)


def whole(lines, tunnels, kinds, trams, xy):
    """The edges' tunnel runs with a tube's false breaks closed, in new lists (runs, kinds): two tube runs next to each
    other on an edge are one where the nearest of OSM's tram ways along the track (within TUBE_NEAR m, |cos| over ALONG)
    is a tunnel of its own at each SAMPLE m between them. Open track there, or no way at all, keeps the break, however
    short; so does a tunnel across the track."""
    import shapely
    segs, tube = [], []
    for w in trams:
        xs, ys = xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
        pts = [(float(x), float(y)) for x, y in zip(xs, ys)]
        new = [shapely.LineString(q) for q in zip(pts, pts[1:]) if q[0] != q[1]]
        segs += new
        tube += [in_tunnel(w["tags"]) and tunnel_kind(w["tags"]) == "tube"] * len(new)
    tree = shapely.STRtree(segs)

    def under_ground(line, m):
        p, o, q = line.interpolate(m), line.interpolate(max(0.0, m - 0.5)), line.interpolate(min(line.length, m + 0.5))
        best, bd = False, math.inf
        for j in tree.query(p, predicate="dwithin", distance=TUBE_NEAR):
            (x0, y0), (x1, y1) = segs[int(j)].coords
            cos = ((x1 - x0) * (q.x - o.x) + (y1 - y0) * (q.y - o.y)) / segs[int(j)].length / (o.distance(q) or 1)
            d = segs[int(j)].distance(p)
            # (as near: where a tunnel's way meets the open one, the break is a tunnel's end and the other's beginning)
            if abs(cos) > ALONG and (d < bd or (d == bd and not tube[int(j)])):
                best, bd = tube[int(j)], d
        return best

    out = [[list(r) for r in rs] for rs in tunnels], [list(ks) for ks in kinds]
    for line, rs, ks in zip(lines, *out):
        k = 0
        while k + 1 < len(rs):
            a, b = rs[k][1], rs[k + 1][0]
            n = max(1, math.ceil((b - a) / SAMPLE))
            if ks[k] == ks[k + 1] == "tube" and all(under_ground(line, a + (b - a) * i / n) for i in range(n + 1)):
                rs[k:k + 2], ks[k:k + 2] = [[rs[k][0], rs[k + 1][1]]], ["tube"]
            else:
                k += 1
    return out


def under(g, roads, xy, bridges):
    """Each edge's roads crossing under it with their clearance (tools/clearances.py's rule for a line)."""
    import shapely
    from shapely.geometry import LineString
    from shapely.ops import substring
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    tree = shapely.STRtree(lines)
    # (a road on one of the tracks' bridges, within 5 m of it, as a line's: the bridge may begin on the next edge, past
    # the node, a metre from the crossing: Palackého most's east end over the quay road, line 9)
    spans = [substring(lines[j], a, b) for j, rs in enumerate(bridges) for a, b in rs]
    stree = shapely.STRtree(spans) if spans else None
    out = [[] for _ in lines]
    for w in roads:
        t = w.get("tags") or {}
        hw = t.get("highway")
        kind = "car" if hw in CAR else "walk" if hw in WALK else None
        if not kind or on_bridge(t) or len(w.get("geometry") or ()) < 2:
            continue  # (a road on a bridge passes over, not under)
        xs, ys = xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
        road = LineString(list(zip([float(v) for v in xs], [float(v) for v in ys])))
        raw = t.get("maxheight:physical") or t.get("maxheight")
        for j in tree.query(road, predicate="intersects"):
            j = int(j)
            for pt in shapely.get_parts(road.intersection(lines[j])):
                if pt.geom_type != "Point":
                    continue
                at = lines[j].project(pt)
                on = stree is not None and len(stree.query(pt, predicate="dwithin", distance=5.0)) > 0
                if raw is None and not on:
                    continue  # an ordinary level crossing
                if raw in (None, "default", "none"):
                    mh = 4.2 if kind == "car" else 2.5
                elif raw == "below_default":
                    mh = None
                else:
                    mh = metres(raw)
                out[j].append([round(at, 1), mh, kind, t.get("name"), w["id"], raw or "assumed", t.get("tunnel")])
    for x in out:
        x.sort(key=lambda c: c[0])
    return out


def build(g, trams, roads, xy):
    bridges, tunnels, kinds = runs(g, trams, xy)
    return {"bridges": bridges, "tunnels": tunnels, "tunnel_kinds": kinds, "under": under(g, roads, xy, bridges),
            "headroom": headroom.posted(roads + trams, [track_graph.edge_points(g, i) for i in range(len(g["edges"]["a"]))], xy)}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from geo import Frame
    import osm_local
    graph = os.path.join(ROOT, "data", "city.graph.json")
    if not os.path.exists(graph):
        sys.exit("no data/city.graph.json: tools/track_graph.py first")
    g = json.load(open(graph, encoding="utf-8"))
    trams = osm_local.ways(lambda t: t.get("railway") == "tram")
    roads = osm_local.ways(lambda t: t.get("highway") in CAR | WALK)
    out = {"format": 1, "graph": g["build"], **build(g, trams, roads, Frame().xy)}
    nb, nt = sum(len(x) for x in out["bridges"]), sum(len(x) for x in out["tunnels"])
    nu = sum(len(x) for x in out["under"])
    fb = sum(1 for x in out["under"] for c in x if c[5] in ("assumed", "default", "none", "below_default"))
    out["provenance"] = sources.stamp("graph_structures.py", {
        "bridges": sources.single("structures", "osm", nb, "edge runs"), "tunnels": sources.single("structures", "osm", nt, "edge runs"),
        "under": sources.entry("clearances", [nu - fb, fb]), "headroom": sources.entry("headroom", [len(out["headroom"])])})
    out["attribution"] = sources.attribution(out["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    km = lambda rs: sum(b - a for x in rs for a, b in x) / 1000  # noqa: E731
    print(f"the graph's structures ({g['build']}): bridges {nb} runs, {km(out['bridges']):.1f} km; tunnels {nt} runs, "
          f"{km(out['tunnels']):.1f} km; {nu} roads crossing under ({nu - fb} posted); {len(out['headroom'])} ways posting a "
          f"clearance near the tracks; wrote {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
