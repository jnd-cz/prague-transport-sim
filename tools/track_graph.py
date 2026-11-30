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
- `nodes`: `xy` (flat [x, y, ...] in millimetres of the city frame: S-JTSK minus tools/geo.py ORIGIN) and `kind`
  (fork, crossing, end, branch, meet, mid, gap, interlaced, touch: why DI's tracks meet there).
- `edges`: `a`, `b` (node numbers, a < b), `src` (the source of its geometry: di, dtmp, ortho), `records` (DI's record
  IDs it was made from), `length` (mm) and `xy` (its points from a to b, flat, in mm, each after the first as the
  difference from the one before; simplified to 1 mm, so no point lies over 1 mm off the network's line).
- `passes`: [edge, end, edge, end, ...] four numbers a pass: a tram arriving by the first edge's end (0: its a, 1: its
  b) may leave the node by the second's. Each pass is listed once; it holds both ways.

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


def graph(net, drawn=None):
    """The file's lists from a di_network.Network (or anything with its nodes, edges and passes), and the network's
    edge behind each of the file's (in its order). `drawn`: {edge: its fitted points from a to b} (di_network.Drawn),
    else the network's lines."""
    from shapely.geometry import LineString
    used = sorted({ed[k] for ed in net.edges.values() for k in ("a", "b")})
    order = sorted(used, key=lambda n: (mm(net.nodes[n]["xy"][0]), mm(net.nodes[n]["xy"][1]), n))
    num = {n: i for i, n in enumerate(order)}
    rows = []
    for e, ed in net.edges.items():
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
        "nodes": {"xy": [v for n in order for v in (mm(net.nodes[n]["xy"][0]), mm(net.nodes[n]["xy"][1]))],
                  "kind": [net.nodes[n]["kind"] for n in order]},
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


def drawn_points(net):
    """Every edge's points as the game draws it: the network fitted as smooth curves at once (di_network.Drawn)."""
    import di_network
    geo = di_network.Drawn(net, list(net.edges))
    return {e: geo.pts[e] for e in net.edges if e in geo.pts}, geo.report  # (by edge, from its a to its b)


def write(net, path=OUT, drawn=None):
    g, olds = graph(net, drawn)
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
    drawn, report = drawn_points(net)
    print(f"drawn: {len(drawn)} of {len(net.edges)} edges fitted; " + ", ".join(f"{k} {v if not isinstance(v, list) else len(v)}" for k, v in report.items()))
    g, olds = write(net, drawn=drawn)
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
