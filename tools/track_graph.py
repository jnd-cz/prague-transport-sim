# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph as a built file (#715 step 1; docs/decisions/2026-11-29-city-data-model.md §1, §2, §6).

    python -P -E tools/track_graph.py            # data/city.graph.json from DI's network (tools/di_network.py)

DI's network (`di_network.load_network`: the chains split into edges where tracks meet, with the maintainer's switch
tips and orthophoto tracks; kept per machine for its sources and code) is the city's: every line takes its part of
it. Until now it lived only inside each line's build; this writes it once, for every step and, later, the page. Its
edges are written as the game draws them: fitted as smooth curves over the whole network at once (`di_network.Drawn`,
tools/track_curve.py, 48 s), as each line's build fits those it draws; DI's polylines, which step at their vertices,
gave radii 10 % off the lines' on 5-29 % of their curves (tools/bench/graph_curvature.py).

The file, column-wise as the feature layer (2026-11-28-feature-layer.md):
- `nodes`: `xy` (flat [x, y, ...] in millimetres of the city frame: S-JTSK minus tools/geo.py ORIGIN), `kind`
  (fork, crossing, end, branch, meet, mid, gap, interlaced, touch: why DI's tracks meet there) and `di`. `xy` is the
  node as drawn: where the fitted tracks meet (a switch slid back along its through track to where its branch is
  tangent, #1220: 28 nodes 0.3-3.0 m from DI's on 2026-12-11; before, `xy` was DI's place and 127 edge ends lay over
  5 cm from it, up to 0.46 m). `di` is the network's own place of the node, by which the nodes are ordered and
  tools/graph_routes.py finds the network's nodes in the file (the maintainer, #1220: one place of a switch for
  every reader).
- `edges`: `a`, `b` (node numbers, a < b), `src` (the source of its geometry: di, dtmp, ortho), `records` (DI's record
  IDs it was made from), `length` (mm) and `xy` (its points from a to b, flat, in mm, each after the first as the
  difference from the one before; simplified to 1 mm, so no point lies over 1 mm off the network's line).
- `passes`: [edge, end, edge, end, ...] four numbers a pass: a tram arriving by the first edge's end (0: its a, 1: its
  b) may leave the node by the second's. Each pass is listed once; it holds both ways.

**Not the trams' track:** DI's records include the Petřín funicular, which is not the tram graph's (the maintainer,
#988). An edge OSM has as `railway=funicular` along most of it, and as no tram way, is left out (`funicular`, 5 edges,
584 m on 2026-12-02). Disused and abandoned track stays: whether it belongs depends on the place (Maniny – Palmovka is
kept in the game).

The numbers of nodes and edges are this build's (§1: no ID for a track edge across builds): nodes in the order of
their (x, y), edges by (a, b) and then their first points. What must outlive a rebuild is keyed by its place.
`build` is the CRC-32 of the graph's own lists: a file that names an edge names it with this build.
"""
import json
import math
import os
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
from atomic import replacing  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.graph.json")
FORMAT = 1
MM = 1000
SIMPLIFY = 0.001  # m: the edges' lines simplified this far (a point dropped lies within it of the line kept)
SOURCES = ("ortho", "di", "dtmp", "osm")  # (an edge's `src`, in the order of sources.LAYERS["tracks"])


def mm(v):
    return int(round(v * MM))


OVERLAP = 0.5   # of an edge within NEAR_OSM m of OSM's funicular: the funicular's
NEAR_OSM = 3.0  # m


def funicular(net, ways=None):
    """The network's edges that are a funicular's track: within NEAR_OSM m of OSM's `railway=funicular` ways over OVERLAP
    of their length, and of no `railway=tram` way so. `ways`: {railway: [city frame lines]}, else OSM's from the
    snapshot's extract."""
    import shapely
    if ways is None:
        ways = osm_lines(("funicular", "tram"))
    if not ways.get("funicular"):
        return set()
    trees = {k: (shapely.STRtree(v), v) for k, v in ways.items() if v}

    def along(line, kind):
        if kind not in trees:
            return 0.0
        tree, ls = trees[kind]
        zone = line.buffer(NEAR_OSM)
        return sum(ls[int(i)].intersection(zone).length for i in tree.query(zone, predicate="intersects"))
    out = set()
    for e, ed in net.edges.items():
        line = ed["line"]
        if line.length > 0 and along(line, "funicular") >= OVERLAP * line.length and along(line, "tram") < OVERLAP * line.length:
            out.add(e)
    return out


def osm_lines(kinds):
    """{railway: [city frame lines]} of OSM's ways with those railway tags."""
    import numpy as np
    import shapely
    import osm_local
    from geo import Frame
    F, out = Frame(), {k: [] for k in kinds}
    for w in osm_local.ways(lambda t: t.get("railway") in kinds):
        gm = w["geometry"]
        x, y = F.xy([q["lat"] for q in gm], [q["lon"] for q in gm])
        xs, ys = np.ravel(x), np.ravel(y)
        if len(xs) > 1:
            out[w["tags"]["railway"]].append(shapely.LineString(list(zip(xs, ys))))
    return out


def graph(net, drawn=None, leave=(), pos=None):
    """The file's lists from a di_network.Network (or anything with its nodes, edges and passes), and the network's
    edge behind each of the file's (in its order). `drawn`: {edge: its fitted points from a to b} (di_network.Drawn),
    else the network's lines. `leave`: the network's edges left out (`funicular`), with their passes. `pos`: {node:
    its place as drawn} (di_network.Drawn `pos`), else the network's."""
    from shapely.geometry import LineString
    edges = {e: ed for e, ed in net.edges.items() if e not in set(leave)}
    used = sorted({ed[k] for ed in edges.values() for k in ("a", "b")})
    order = sorted(used, key=lambda n: (mm(net.nodes[n]["xy"][0]), mm(net.nodes[n]["xy"][1]), n))
    num = {n: i for i, n in enumerate(order)}
    rows = []
    for e, ed in edges.items():
        line = LineString(drawn[e]) if drawn and e in drawn else ed["line"]
        coords = list(line.simplify(SIMPLIFY, preserve_topology=False).coords) if len(line.coords) > 2 else list(line.coords)
        a, b, flip = num[ed["a"]], num[ed["b"]], False
        if a > b:
            a, b, flip = b, a, True
            coords = coords[::-1]
        pts = [(mm(x), mm(y)) for x, y, *_ in coords]
        rows.append({"old": e, "flip": flip, "a": a, "b": b, "src": ed["src"], "length": mm(line.length), "pts": pts,
                     "records": sorted({str(r["id"]) if isinstance(r, dict) else str(r) for r in ed.get("records") or []})})
    rows.sort(key=lambda r: (r["a"], r["b"], r["pts"][0], r["pts"][1] if len(r["pts"]) > 1 else r["pts"][0], r["length"]))
    enum = {r["old"]: (i, r["flip"]) for i, r in enumerate(rows)}

    def end(old, k):  # (an old edge's end in the new numbering: its end flips with the edge)
        i, flip = enum[old]
        return i, (1 - k) if flip else k
    passes = set()
    for (e, k), outs in net.passes.items():
        if e not in enum:
            continue
        p = end(e, k)
        for (f, j) in outs:
            if f in enum:
                q = end(f, j)
                passes.add(min(p, q) + max(p, q))
    flat_xy = []
    for r in rows:
        px, py = r["pts"][0]
        out = [px, py]
        for x, y in r["pts"][1:]:
            out += [x - px, y - py]
            px, py = x, y
        flat_xy.append(out)
    g = {
        "nodes": {"xy": [mm(v) for n in order for v in ((pos or {}).get(n) or net.nodes[n]["xy"])[:2]],
                  "kind": [net.nodes[n]["kind"] for n in order],
                  "di": [v for n in order for v in (mm(net.nodes[n]["xy"][0]), mm(net.nodes[n]["xy"][1]))]},
        "edges": {"a": [r["a"] for r in rows], "b": [r["b"] for r in rows], "src": [r["src"] for r in rows],
                  "records": [r["records"] for r in rows], "length": [r["length"] for r in rows], "xy": flat_xy},
        "passes": [v for p in sorted(passes) for v in p],
    }
    return g, [r["old"] for r in rows]


def build_id(g):
    """The CRC-32 of the graph's lists, as 8 hex digits (the lines' build ID is their file's, tools/build_id.py)."""
    body = json.dumps({k: g[k] for k in ("nodes", "edges", "passes")}, sort_keys=True, separators=(",", ":"))
    return f"{zlib.crc32(body.encode('utf-8')):08x}"


def edge_points(g, i):
    """Edge i's points in metres of the city frame, from a to b (the reader's side of the file's `xy`)."""
    flat = g["edges"]["xy"][i]
    x, y = flat[0], flat[1]
    out = [(x / MM, y / MM)]
    for k in range(2, len(flat), 2):
        x += flat[k]
        y += flat[k + 1]
        out.append((x / MM, y / MM))
    return out


def pass_kinks(g, step=1.0):
    """How far each tram's way turns at its node beyond its curve's own turn, in degrees: [(kink, node, (x, y), pass index)].
    The way's points `step` m apart from the node either way; the turn at the node less the mean of the turns one step
    before and after it (a curve of one radius through the node, or starting at it, reads 0; DI's chord onto a through
    track reads its angle). An edge under two steps long is read at its middle and its end (the legs of a depot's
    crossings are 1-2 m); one under 0.3 m not at all."""
    E, P = g["edges"], g["passes"]
    pts = {}

    def along(line, d):
        run = 0.0
        for p, q in zip(line, line[1:]):
            l = math.dist(p, q)
            if l > 0 and run + l >= d:
                t = (d - run) / l
                return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
            run += l
        return None
    ang = lambda p, q: math.atan2(q[1] - p[1], q[0] - p[0])  # noqa: E731
    turn = lambda u, v: math.degrees((v - u + math.pi) % (2 * math.pi) - math.pi)  # noqa: E731
    out = []
    for k in range(0, len(P), 4):
        e, ee, f, fe = P[k:k + 4]
        for i in (e, f):
            if i not in pts:
                pts[i] = edge_points(g, i)
        a = pts[e] if ee == 0 else pts[e][::-1]      # (from the node outward)
        b = pts[f] if fe == 0 else pts[f][::-1]
        la, lb = (sum(math.dist(p, q) for p, q in zip(l, l[1:])) for l in (a, b))
        if min(la, lb) < 0.3:
            continue
        sa, sb = (step if l >= 2 * step else l / 2 for l in (la, lb))
        q = [along(a, 2 * sa) or a[-1], along(a, sa), a[0], along(b, sb), along(b, 2 * sb) or b[-1]]
        h = [ang(q[i], q[i + 1]) for i in range(4)]
        t = [turn(h[i], h[i + 1]) for i in range(3)]
        out.append((abs(t[1] - (t[0] + t[2]) / 2), E["a"][e] if ee == 0 else E["b"][e], a[0], k // 4))
    return out


def drawn_points(net):
    """Every edge's points as the game draws it: the network fitted as smooth curves at once (di_network.Drawn), the
    fit's report and each node's place as drawn."""
    import di_network
    geo = di_network.Drawn(net, list(net.edges))
    return {e: geo.pts[e] for e in net.edges if e in geo.pts}, geo.report, dict(geo.pos)  # (by edge, from its a to its b)


def write(net, path=OUT, drawn=None, leave=(), pos=None):
    g, olds = graph(net, drawn, leave, pos)
    g = {"format": FORMAT, "build": build_id(g), **g}
    counts = [sum(s == k for s in g["edges"]["src"]) for k in SOURCES]
    g["provenance"] = sources.stamp("track_graph.py", {"edges": sources.entry("tracks", counts, "edges")},
                                    facts={k: v for k, v in (getattr(net, "facts", None) or {}).items()})
    g["attribution"] = sources.attribution(g["provenance"])
    with replacing(path, "w", encoding="utf-8") as fh:
        json.dump(g, fh, ensure_ascii=False, separators=(",", ":"))
    return g, olds


def off(g, olds, net, drawn=None):
    """The largest distance (m) between an edge as written and the line behind it (drawn, else the network's)."""
    from shapely.geometry import LineString
    return max(LineString(edge_points(g, i)).hausdorff_distance(LineString(drawn[old]) if drawn and old in drawn else net.edges[old]["line"])
               for i, old in enumerate(olds))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import di_network
    net = di_network.load_network()
    drawn, report, pos = drawn_points(net)
    print(f"drawn: {len(drawn)} of {len(net.edges)} edges fitted; " + ", ".join(f"{k} {v if not isinstance(v, list) else len(v)}" for k, v in report.items()))
    leave = funicular(net)
    print(f"left out: {len(leave)} edges of a funicular, {sum(net.edges[e]['line'].length for e in leave):.0f} m")
    g, olds = write(net, drawn=drawn, leave=leave, pos=pos)
    n, e = len(g["nodes"]["kind"]), len(g["edges"]["a"])
    km = sum(g["edges"]["length"]) / MM / 1000
    pts = sum(len(x) // 2 for x in g["edges"]["xy"])
    worst = off(g, olds, net, drawn)
    print(f"track graph {g['build']}: {n} nodes, {e} edges, {km:.1f} km, {len(g['passes']) // 4} passes, {pts} points "
          f"(of {sum(len(ed['line'].coords) for ed in net.edges.values())} in the network's lines), at most "
          f"{worst * MM:.2f} mm off them, {os.path.getsize(OUT) / 1e6:.2f} MB: {os.path.relpath(OUT, ROOT)}")
    # (simplified to SIMPLIFY and rounded to the millimetre: a point off by both at most)
    return 0 if worst <= SIMPLIFY + 0.5 / MM * math.sqrt(2) + 1e-9 else 1


if __name__ == "__main__":
    sys.exit(main())
