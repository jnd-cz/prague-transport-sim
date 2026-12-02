# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's slice of the city in a line's shape (#715 step 4, stage C): what the ground build reads of a line
(tools/ground_mesh.py `build(ln, within=box)`), taken from the city's files for one tile and the ring round it.

    python -P -E tools/city_tile.py e-1487_n-2089            # the slice: tracks, heights filled, survey areas
    python -P -E tools/city_tile.py e-1487_n-2089 --against  # its tracks against each line's that lists the tile
    python -P -E tools/city_tile.py --lines                  # the same over every tile the lines' ground files list
    python -P -E tools/city_tile.py --lines --beds [--every 10]   # the beds' surface (tools/bed_surface.py) from the
                                                             # slice against each line's, on every 10th tile

So far the tracks and the survey (the stage's first piece; the issue lists the rest):

- **A track is an edge** of the graph (data/city.graph.json) that reaches into the tile's box: its points `p`, its
  heights `zs` every 2 m from its first node (data/city.heights.json) with their gaps filled as a line's are
  (tools/line_heights.py `fill_gaps`: the lidar plus the edge's own lift, shifted to meet the heights at both sides),
  its `lift` and `styles` (data/city.styles.json), its `bed` (data/city.beds.json, tools/edge_beds.py) and its
  `spans` and `tunnels` (data/city.decks.json, data/city.structures.json) as runs in metres from its first node. A line's track is a chain of OSM's ways within
  60 m of its route; a tile holds every track.
- **The survey** is the areas of data/city.dtm.json whose ring reaches into the box (a line's reach 80 m from its
  route).

The box is the tile with `ring` tiles round it (tools/ground_place.py `tiles_of`, tools/city_tiles.py `ring`): what a
tile's build may read (docs/knowledge.md, What a tile's ground reads).
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import city_tiles  # noqa: E402
import geo  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RING = 1
NEAR = 0.3   # m in plan: a line's track sample and an edge are one track (--against)


def cell(name):
    """(e, n) of a tile's name (tools/geo.py tile_name)."""
    m = re.fullmatch(r"e(-?\d+)_n(-?\d+)", name)
    if not m:
        raise SystemExit(f"not a tile's name: {name} (as e-1487_n-2089)")
    return int(m.group(1)), int(m.group(2))


def box_of(e, n, ring=RING):
    """The local box (x0, y0, x1, y1) of the tile with `ring` tiles round it."""
    a, b = geo.tile_box(e - ring, n - ring), geo.tile_box(e + ring, n + ring)
    return (a[0], a[1], b[2], b[3])


class City:
    """The city's files a slice reads, each on first use."""

    def __init__(self, root=ROOT):
        self.root, self._kept = root, {}

    def file(self, name):
        if name not in self._kept:
            with open(os.path.join(self.root, "data", name), encoding="utf-8") as f:
                self._kept[name] = json.load(f)
            if name != "city.graph.json" and self._kept[name].get("graph") not in (None, self.graph["build"]):
                raise SystemExit(f"data/{name} is of graph {self._kept[name].get('graph')}, the graph is {self.graph['build']}")
        return self._kept[name]

    def has(self, name):
        return name in self._kept or os.path.exists(os.path.join(self.root, "data", name))

    @property
    def graph(self):
        return self.file("city.graph.json")

    @property
    def lines(self):
        if "lines" not in self._kept:
            self._kept["lines"] = city_tiles.edges(self.graph)
            self._kept["tree"] = shapely.STRtree(self._kept["lines"])
        return self._kept["lines"]

    def edges_in(self, box):
        """The edges that reach into the box, in their order."""
        _ = self.lines
        return sorted(int(k) for k in self._kept["tree"].query(shapely.box(*box), predicate="intersects"))


def runs(v):
    """A file's runs of one edge as [[from, to]] (each may carry more: a style, a source)."""
    return [[float(r[0]), float(r[1])] for r in (v or [])]


def track(city, e, surface=None):
    """Edge e as a drawn track: {edge, p, zs (m every `step` from its first node, None where nothing fills it), lift,
    styles, bed, spans, tunnels, crossLevel, cant, filled (m of heights that were gaps)}. `surface(xy)` -> the ground there,
    or None."""
    g, h, st = city.graph, city.file("city.heights.json"), city.file("city.styles.json")
    p = [[float(x), float(y)] for x, y in track_graph.edge_points(g, e)]
    zs = [None if z is None else z / 1000.0 for z in h["z"][e]]
    # (an edge without a lift of its own lies on its bed: no lift of its own, as a line's track on the default style)
    lift = {"step": st["lift"]["step"], "unit": st["lift"]["unit"], "v": list(st["lift"]["v"][e] or [])}
    filled = 0.0
    if surface is not None and any(z is None for z in zs) and len(p) > 1:
        import line_heights
        line = city.lines[e]

        def own(xy):
            z = surface(xy)
            if z is None:
                return None
            if not lift["v"]:
                return z
            k = min(max(line.project(shapely.Point(xy)) / lift["step"], 0.0), len(lift["v"]) - 1)
            return z + lift["v"][int(round(k))] * lift["unit"]
        filled = line_heights.fill_gaps([tuple(q) for q in p], zs, None, own, step=h["step"])
    out = {"edge": e, "p": p, "zs": zs, "step": h["step"], **({"lift": lift} if lift["v"] else {}), "styles": [[float(a), float(b), s] for a, b, s, *_ in st["styles"][e]],
           "filled": round(float(filled), 1)}
    if city.has("city.beds.json") and city.file("city.beds.json")["bed"][e]:
        out["bed"] = city.file("city.beds.json")["bed"][e]   # (tools/edge_beds.py: as a line's `tracks[].bed`)
    for key, name, field in (("spans", "city.decks.json", "spans"), ("tunnels", "city.structures.json", "tunnels")):
        if city.has(name):
            out[key] = runs(city.file(name)[field][e])
    # (the rails' lean, + = the left rail lower as the edge is drawn: tools/edge_cross_level.py on paved track,
    # tools/edge_cant.py on dedicated track; bed_surface.Beds._tilt adds the two as a line's route does)
    for key, name in (("crossLevel", "city.crosslevel.json"), ("cant", "city.cant.json")):
        if city.has(name) and city.file(name)[key][e]:
            out[key] = {"step": city.file(name)["step"], "unit": city.file(name)["unit"], "v": city.file(name)[key][e]}
    return out


def areas(city, box):
    """The survey's areas (data/city.dtm.json) whose ring reaches into the box, with their index in the file."""
    key = "area boxes"
    if key not in city._kept:
        city._kept[key] = np.array([[min(q[0] for q in a["r"]), min(q[1] for q in a["r"]), max(q[0] for q in a["r"]), max(q[1] for q in a["r"])]
                                    for a in city.file("city.dtm.json")["areas"]])
    b = city._kept[key]
    hit = np.nonzero((b[:, 0] <= box[2]) & (b[:, 2] >= box[0]) & (b[:, 1] <= box[3]) & (b[:, 3] >= box[1]))[0]
    A = city.file("city.dtm.json")["areas"]
    return [(int(i), A[int(i)]) for i in hit]


def slice_of(city, e, n, ring=RING, surface=None, survey=True):
    """The tile's slice: {tile, box, graph, tracks, areas ([index in the city's file, the area])}."""
    box = box_of(e, n, ring)
    return {"tile": geo.tile_name(e, n), "box": list(box), "graph": city.graph["build"],
            "tracks": [track(city, k, surface) for k in city.edges_in(box)],
            "areas": areas(city, box) if survey and city.has("city.dtm.json") else []}


def z_at(t, s):
    """A track's height at s metres along it (between its samples), None beside a gap."""
    k = min(max(s / t["step"], 0.0), len(t["zs"]) - 1.000001)
    i = int(k)
    a, b = t["zs"][i], t["zs"][i + 1]
    return None if a is None or b is None else a + (b - a) * (k - i)


def against(sl, line, e, n):
    """The slice's tracks against a line's drawn tracks inside the middle tile: {line_m, city_m (metres of track in
    the tile), shared_m (of the line's, an edge within NEAR), dz (the heights' differences, m, where both have one,
    a sample every 2 m of the line's track), bed_m (of the line's track with a bed)}."""
    mid = shapely.box(*geo.tile_box(e, n))
    edges = [shapely.LineString(t["p"]) for t in sl["tracks"]]
    tree = shapely.STRtree(edges) if edges else None
    out = {"line_m": 0.0, "city_m": float(sum(g.intersection(mid).length for g in edges)), "shared_m": 0.0, "dz": [], "bed_m": 0.0}
    for t in line.get("tracks", []):
        if len(t["p"]) < 2:
            continue
        g = shapely.LineString([q[:2] for q in t["p"]])
        part = g.intersection(mid).length
        if not part:
            continue
        out["line_m"] += part
        out["bed_m"] += part if t.get("bed") else 0.0
        step = 2.0
        for k in range(int(g.length // step) + 1):
            q = g.interpolate(k * step)
            if not mid.contains(q) or tree is None:
                continue
            j = int(tree.nearest(q))
            if edges[j].distance(q) > NEAR:
                continue
            out["shared_m"] += step
            za = None
            if t.get("zs"):
                i = min(k, len(t["zs"]) - 1)
                za = t["zs"][i]
            zb = z_at(sl["tracks"][j], edges[j].project(q))
            if za is not None and zb is not None:
                out["dz"].append(zb - za)
    return out


def as_line(sl):
    """The slice in a line's shape with no route, as the ground's tools take one (tools/bed_surface.py Beds: every
    track by its own heights, lift, styles, bed and cross level)."""
    step = sl["tracks"][0]["step"] if sl["tracks"] else 2.0
    return {"line": "city", "tile": sl["tile"], "heights": {"step": step},
            "tracks": [t for t in sl["tracks"] if len(t["p"]) > 1 and all(z is not None for z in t["zs"])]}


def beds_against(sl, line_beds, e, n):
    """The beds' surface built from the slice against a line's (bed_surface.Beds of its file), inside the middle tile,
    at the line's own bed rows: each row's two rails and a point half way to each edge. {points (with the line's
    surface), both (the slice's has one too), dz (m, the slice's less the line's), dtilt (m: the difference of the two
    rails' height difference, per row with both rails in both)}."""
    import bed_surface
    mid = geo.tile_box(e, n)
    mine = bed_surface.Beds(as_line(sl))
    xs, ys, row = [], [], []
    for rows in line_beds.rows:
        for x, y, nx, ny, off, _ in rows:
            if not (mid[0] <= x < mid[2] and mid[1] <= y < mid[3]):
                continue
            for o in ((off[0] + off[1]) / 2, off[1], off[2], (off[2] + off[3]) / 2):
                xs.append(x + nx * o)
                ys.append(y + ny * o)
            row.append(len(xs) - 4)
    out = {"points": 0, "both": 0, "dz": np.zeros(0), "dtilt": np.zeros(0)}
    if not xs:
        return out
    a, b = line_beds.surface_at(xs, ys), mine.surface_at(xs, ys)
    has = np.isfinite(a)
    both = has & np.isfinite(b)
    out.update(points=int(has.sum()), both=int(both.sum()), dz=(b - a)[both])
    r = np.asarray(row)
    ok = both[r + 1] & both[r + 2]
    out["dtilt"] = ((b[r + 2] - b[r + 1]) - (a[r + 2] - a[r + 1]))[ok]
    return out


def terrain():
    from import_track_heights import Terrain
    T = Terrain()

    def at(xy):
        z = T([xy[0]], [xy[1]])[0]
        return None if z is None or z != z else float(z)
    return at


def summary(sl):
    tr = sl["tracks"]
    m = sum(shapely.LineString(t["p"]).length for t in tr)
    gaps = sum(z is None for t in tr for z in t["zs"])
    return (f"{sl['tile']} (graph {sl['graph']}): {len(tr)} edges reach its box, {m / 1000:.2f} km; {sum(t['filled'] for t in tr):.0f} m of "
            f"heights filled, {gaps} samples left without one; {len(sl['areas'])} survey areas")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tiles", nargs="*", help="tile names (e-1487_n-2089)")
    ap.add_argument("--ring", type=int, default=RING)
    ap.add_argument("--against", action="store_true", help="the tracks against each line's that lists the tile")
    ap.add_argument("--lines", action="store_true", help="--against over every tile the lines' ground files list")
    ap.add_argument("--beds", action="store_true", help="the beds' surface from the slice against each line's")
    ap.add_argument("--every", type=int, default=1, help="--lines: every n-th tile")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    city = City()
    listed = city_tiles.listed()
    cells = sorted(listed)[::a.every] if a.lines else [cell(t) for t in a.tiles]
    if not cells:
        ap.error("a tile's name, or --lines")
    surface = terrain()
    files, tot, beds, bt = {}, {}, {}, {}
    for e, n in cells:
        sl = slice_of(city, e, n, a.ring, surface, survey=not a.lines)
        if not a.lines:
            print(summary(sl))
        if not (a.against or a.lines or a.beds):
            continue
        for ln in listed.get((e, n), []):
            if ln not in files:
                with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
                    files[ln] = json.load(f)
            if a.beds:
                if ln not in beds:
                    import bed_surface
                    beds[ln] = bed_surface.Beds(files[ln])
                r = beds_against(sl, beds[ln], e, n)
                t = bt.setdefault(ln, {"tiles": 0, "points": 0, "both": 0, "dz": [], "dtilt": []})
                t["tiles"] += 1
                t["points"] += r["points"]
                t["both"] += r["both"]
                t["dz"].append(r["dz"])
                t["dtilt"].append(r["dtilt"])
                if not a.lines:
                    d, dt = np.abs(r["dz"]), np.abs(r["dtilt"])
                    print(f"   line {ln} beds: {r['points']} points of its rows, {r['both']} on the slice's beds too; within 1 cm "
                          f"{100 * float((d <= .01).mean()) if len(d) else 0:.1f} %, 3 cm {100 * float((d <= .03).mean()) if len(d) else 0:.1f} %, "
                          f"the most {float(d.max()) * 1000 if len(d) else 0:.0f} mm; the rails' tilt within 5 mm "
                          f"{100 * float((dt <= .005).mean()) if len(dt) else 0:.1f} %")
                continue
            r = against(sl, files[ln], e, n)
            t = tot.setdefault(ln, {"tiles": 0, "line_m": 0.0, "city_m": 0.0, "shared_m": 0.0, "bed_m": 0.0, "dz": []})
            t["tiles"] += 1
            for k in ("line_m", "city_m", "shared_m", "bed_m"):
                t[k] += r[k]
            t["dz"] += r["dz"]
            if not a.lines:
                d = np.abs(np.array(r["dz"])) if r["dz"] else np.array([0.0])
                print(f"   line {ln}: its tracks {r['line_m']:.0f} m in the tile ({r['bed_m']:.0f} m with a bed), the city's {r['city_m']:.0f} m; "
                      f"{r['shared_m']:.0f} m of the line's on an edge; heights apart: median {np.median(d) * 1000:.0f} mm, "
                      f"over 1 cm {int((d > .01).sum()) * 2} m, the most {d.max() * 1000:.0f} mm")
    if a.lines and a.beds:
        print("| line | tiles | points of its bed rows | on the slice's beds too | within 1 cm | 3 cm | 10 cm | the most | "
              "the rails' tilt within 2 mm | 5 mm | 10 mm |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for ln, t in sorted(bt.items(), key=lambda kv: (len(kv[0]), kv[0])):
            d, dt = np.abs(np.concatenate(t["dz"])), np.abs(np.concatenate(t["dtilt"]))
            if not len(d):
                continue
            print(f"| {ln} | {t['tiles']} | {t['points']} | {100 * t['both'] / max(1, t['points']):.1f} % | "
                  + " | ".join(f"{100 * float((d <= v).mean()):.1f} %" for v in (.01, .03, .10))
                  + f" | {float(d.max()) * 1000:.0f} mm | " + " | ".join(f"{100 * float((dt <= v).mean()):.1f} %" for v in (.002, .005, .010)) + " |")
        return 0
    if a.lines:
        print("| line | tiles | its tracks in them | on an edge of the city | the city's tracks in them | heights apart: median | over 1 cm | over 5 cm | the most |")
        print("|---|---|---|---|---|---|---|---|---|")
        for ln, t in sorted(tot.items(), key=lambda kv: (len(kv[0]), kv[0])):
            d = np.abs(np.array(t["dz"])) if t["dz"] else np.array([0.0])
            print(f"| {ln} | {t['tiles']} | {t['line_m'] / 1000:.1f} km | {t['shared_m'] / 1000:.1f} km | {t['city_m'] / 1000:.1f} km | "
                  f"{np.median(d) * 1000:.0f} mm | {int((d > .01).sum()) * 2} m | {int((d > .05).sum()) * 2} m | {d.max() * 1000:.0f} mm |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
