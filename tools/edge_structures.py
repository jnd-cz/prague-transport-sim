# SPDX-License-Identifier: AGPL-3.0-or-later
"""The structures under every edge of the city's graph (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §2):
where a track runs on a bridge, which spans have a deck it lies on, the walled ramps up to them, and the roads under
it with their clearance: a line's `spans`, `realDecks`, `ramps` and `underpasses`, once for each track.

    python -P -E tools/edge_structures.py              # data/city.decks.json
    python -P -E tools/edge_structures.py --check      # against each built line's lists, read along its route

The rules are tools/line_structures.py's, unchanged (`structures`). Each edge is given to them as a line of its own,
continued both ways (tools/edge_styles.py `chain`: a span is merged with another within 6 m and judged a deck as a
whole, so it is read over more than the edge), with OSM's bridges, tunnels and the roads under it
(data/city.structures.json), the built top of rail (data/city.heights.json), the city's survey (data/city.dtm.json:
the tram beds on a structure, the ground-level surface), Mosty 3D's models and IPR's terrain. What lies on the edge
itself is kept, in metres from its first node.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import edge_lists  # noqa: E402
from edge_styles import chain  # noqa: E402
import line_structures as LS  # noqa: E402
import sources  # noqa: E402
import track_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.decks.json")
FORMAT = 1
NEAR = 30.0   # m round a path: the survey's beds and the bridge models a rule can read (SIDE and the samples' reach)
KINDS = ("spans", "realDecks", "ramps")


class City:
    """What the rules read of the city, once."""

    def __init__(self, root=ROOT):
        def load(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        self.g = load("city.graph.json")
        self.build = self.g["build"]
        self.T = track_paths.Tracks(self.g, load("city.speeds.json")["dir"])
        st = load("city.structures.json")
        self.bridges, self.tunnels, self.under = st["bridges"], st["tunnels"], st["under"]
        h = load("city.heights.json")
        if h["graph"] != self.build:
            sys.exit(f"data/city.heights.json is of graph {h['graph']}, the graph is {self.build}: tools/line_heights.py first")
        self.z, self.step = h["z"], h["step"]
        dtm = load("city.dtm.json")
        self.surface = LS.Surface(dtm)
        self.beds = [a for a in dtm.get("areas", []) if a.get("l", 0) >= 1 and a["c"] == "tram" and len(a["r"]) >= 3]
        self.bed_tree = shapely.STRtree([shapely.Polygon([q[:2] for q in a["r"]]) for a in self.beds]) if self.beds else None
        from mosty3d import Bridges
        m = Bridges()
        self.tris = m.tris[:, :, :2] if len(m.tris) else []
        self.tri_tree = m.tree if len(m.tris) else None
        from geo import Frame
        from import_track_heights import Terrain
        from ipr_dtm import IprDtm
        terrain, bare, F = Terrain(), IprDtm(), Frame()
        self.lidar_at = lambda x, y: terrain([x], [y])[0]

        def bare_at(x, y):
            v = float(bare.sample(*F.to_jtsk(x, y)))
            return v if math.isfinite(v) else None
        self.bare_at = bare_at

    def height(self, e, t):
        """The top of rail of edge e at t metres from its first node, or None."""
        z = self.z[e]
        f = min(max(t / self.step, 0.0), len(z) - 1.000001)
        i = int(f)
        a, b = z[i], z[min(i + 1, len(z) - 1)]
        return None if a is None or b is None else (a + (b - a) * (f - i)) / 1000


def as_line(city, e):
    """(a line's data for edge e's path as tools/line_structures.py reads it, the survey's beds and the models' triangles
    round it, the edge's stretch of its route positions, its direction in the path); None where the path has no bridge,
    no bed on a structure, no model and no road under it: nothing to find."""
    T = city.T
    pts, pieces, own, dr = chain(T, e)
    path = shapely.LineString(pts)
    box = path.buffer(NEAR)
    beds = [city.beds[int(k)] for k in sorted(city.bed_tree.query(box, predicate="intersects"))] if city.bed_tree is not None else []
    tris = [[tuple(q) for q in city.tris[int(k)]] for k in sorted(city.tri_tree.query(box, predicate="intersects"))] if city.tri_tree is not None else []
    by = lambda runs: edge_lists.intervals(pieces, runs, 0.0)  # noqa: E731
    bridges = by(city.bridges)
    clear = []
    for x, d, t0, t1, s0, _ in pieces:
        for at, mh, kind, name, way, src, tunnel in city.under[x]:
            if min(t0, t1) <= at <= max(t0, t1):
                p = T.lines[x].interpolate(at)
                clear.append({"s": round(s0 + abs(at - t0), 1), "x": round(p.x, 2), "y": round(p.y, 2), "mh": mh, "src": src,
                              "kind": kind, "name": name, "tunnel": tunnel, "way": way})
    if not (beds or tris or bridges or clear):
        return None
    along = edge_lists.Along(pieces)
    n = math.ceil(pieces[-1][5] / city.step) + 1
    zs = []
    for k in range(n):
        hit = along.at(min(k * city.step, pieces[-1][5]))
        zs.append(city.height(hit[0], hit[1]) if hit else None)
    data = {"path": pts, "bridges": bridges, "tunnels": by(city.tunnels), "heights": {"step": city.step, "path": zs},
            "clearances": sorted(clear, key=lambda c: c["s"])}
    return data, beds, tris, own, dr


def edge_structures(city, e):
    """Edge e's {spans, realDecks, ramps: [[from, to], ...] in metres from its first node; underpasses: a line's records
    with `at` for their place along the edge}."""
    out = {k: [] for k in (*KINDS, "underpasses")}
    got = as_line(city, e)
    if got is None:
        return out
    data, beds, tris, (s0, s1), dr = got
    found = LS.structures(data, {"areas": beds}, tris, city.surface.at, city.lidar_at, city.bare_at)
    for kind, runs in zip(KINDS, (found[0], found[1], found[3])):
        for a, b in runs:
            a, b = max(a, s0), min(b, s1)
            if b - a > 0.05:
                out[kind].append([round(a - s0, 1), round(b - s0, 1)] if dr > 0 else [round(s1 - b, 1), round(s1 - a, 1)])
        out[kind].sort()
    for c in found[2]:
        if s0 <= c["s"] <= s1:
            out["underpasses"].append({**{k: v for k, v in c.items() if k != "s"}, "at": round(c["s"] - s0 if dr > 0 else s1 - c["s"], 1)})
    return out


def pairs(mine, theirs, reach=6.0):
    """A line's intervals against the edges': (paired, the largest end gap in metres, the line's unpaired, the edges')."""
    used, worst, alone = set(), 0.0, []
    for a, b in mine:
        k = next((k for k, (c, d) in enumerate(theirs) if k not in used and min(b, d) - max(a, c) > 0), None)
        if k is None:
            alone.append([a, b])
            continue
        used.add(k)
        worst = max(worst, abs(theirs[k][0] - a), abs(theirs[k][1] - b))
    return len(mine) - len(alone), worst, alone, [t for k, t in enumerate(theirs) if k not in used]


def check(decks, line):
    """A built line's lists against the edges' along its route: {kind: pairs(...)}, and for the roads under it
    (found by both, the line's alone, the edges' alone, the largest difference of `need` in metres)."""
    pieces = line["route"]["path"]
    out = {k: pairs(line.get(k) or [], edge_lists.intervals(pieces, [d[k] for d in decks], 0.0)) for k in KINDS}
    theirs = []
    for x, d, t0, t1, s0, _ in pieces:
        for u in decks[x]["underpasses"]:
            if min(t0, t1) <= u["at"] <= max(t0, t1):
                theirs.append((s0 + abs(u["at"] - t0), u))
    both, worst, used = 0, 0.0, set()
    mine = line.get("underpasses") or []
    for c in mine:
        k = next((k for k, (s, u) in enumerate(theirs) if k not in used and abs(s - c["s"]) < 3.0 and u["mh"] == c["mh"]), None)
        if k is not None:
            used.add(k)
            both += 1
            worst = max(worst, abs(theirs[k][1]["need"] - c["need"]))
    out["underpasses"] = (both, len(mine) - both, len(theirs) - both, worst)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with each built line's lists along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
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
        todo = sorted({x[0] for L in lines.values() for x in L["route"]["path"]})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges")
    decks = [{k: [] for k in (*KINDS, "underpasses")} for _ in range(n)]
    for k, e in enumerate(todo):
        decks[e] = edge_structures(city, e)
        if (k + 1) % 400 == 0:
            print(f"  {k + 1} edges, {time.time() - t0:.0f} s", flush=True)
    km = lambda kind: sum(b - a for d in decks for a, b in d[kind]) / 1000  # noqa: E731
    print(f"the tracks' structures ({city.build}): on a span {km('spans'):.1f} km, on a deck {km('realDecks'):.1f} km, walled ramps "
          f"{km('ramps'):.1f} km; {sum(len(d['underpasses']) for d in decks)} roads under the track; {time.time() - t0:.0f} s")
    if args.check:
        print("| line | " + " | ".join(f"{k}: paired, largest end gap, the line's alone, the edges' alone" for k in KINDS)
              + " | roads under: both, the line's alone, the edges' alone, largest difference of need |\n|" + "---|" * (len(KINDS) + 2))
        for ln, L in lines.items():
            r = check(decks, L)
            cells = [f"{r[k][0]} of {len(L.get(k) or [])}, {r[k][1]:.1f} m, {r[k][2] or 0}, {r[k][3] or 0}" for k in KINDS]
            u = r["underpasses"]
            print(f"| {ln} | " + " | ".join(cells) + f" | {u[0]}, {u[1]}, {u[2]}, {u[3]:.3f} m |")
        return 0
    doc = {"format": FORMAT, "graph": city.build, **{k: [d[k] for d in decks] for k in (*KINDS, "underpasses")}}
    doc["provenance"] = sources.stamp("edge_structures.py", {"spans": sources.single("structures", "osm", sum(len(d["spans"]) for d in decks), "edge runs")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
