# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every drawn track's bed width, each side, by its style and the survey (#547).

    python -P -E tools/track_beds.py --line 37              # the widths' report (track_styles.py writes them)
    python -P -E tools/track_beds.py --calibrate 9,17,22,23,37   # the style widths, measured on the survey

The track style was too narrow: it should cover a wider area, the strip between two tracks running together in both
directions filled with the same style (maintainer, #547). Until #547 every bed was a 2.7 m ribbon.

Each side of a track, every `heights.step` m along its `p` (as `zs`), from its axis:
- **in the survey's area of its style** (tram for paved track, green for grass, rail for ballast: GROUP): out to that
  area's edge, MIN to MAX m;
- **elsewhere** (a paved track in the carriageway, a line without survey): the style's WIDTH, the median of the first
  case measured on the five lines (`--calibrate`);
- **a paired track beside it** (another drawn track within PAIR m, parallel): to the middle of the strip between them,
  the side marked `meet` (the page lays the edge at the two tracks' mean height there, as terrain.js heightAt lays the
  street between them);
- **another track nearer** (a diamond, a track leaving at a switch): no further than where its axis is nearer than
  ours (the bisector), so no bed lies over another's rail (#165) except where the two axes are within a gauge (a
  switch's tongue, a diamond's middle), and never inside its own rails.
The widths of the first two are smoothed by a running median over SMOOTH samples before the others cut them.

Written by tools/track_styles.py as `tracks[i].bed`: {l, r} in cm (left and right of `p`'s direction), `meet` the
sides that meet a paired track (1 left, 2 right). Drawn by src/world.js.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from route import Route  # noqa: E402

GAUGE = 0.72           # m: a rail from the axis (src/world.js)
RAIL = 1.35            # m: the bed's half width before #547 (the report's before)
MIN, MAX = 1.0, 3.0    # m: the bed's half width from the survey's area (MAX: the track corridor the street is laid to,
                       # src/groundDraw.js flushDtm)
PAIR = (2.0, 6.0)      # m: a parallel track this far is the paired one (the opposite track, heights.backOff)
PARALLEL = 0.95        # |cos| of the angle between two tracks counted parallel
STEP_OUT = 0.1         # m: the survey read across the track
SMOOTH = 5             # samples of the running median
GROUP = {"embedded": ("tram",), "setts": ("tram",), "panels": ("tram",), "grass": ("green", "tram"), "ballast": ("rail", "tram")}
# m: the half width where the survey holds no area of the style, the median of its areas' half width measured on lines
# 9, 17, 22, 23 and 37 (`--calibrate`, 2026-11-13)
WIDTH = {"embedded": 1.7, "setts": 1.7, "panels": 1.9, "grass": 2.0, "ballast": 2.5}   # (setts: as embedded, #574)
NEAR_ROUTE = 6         # m: a track this near our route takes the route's style (src/world.js styleAt)
RANK = {"tram": 3, "rail": 3, "green": 2}


class Areas:
    """The survey's ground-level areas, read for many points at once."""

    def __init__(self, dtm):
        from track_styles import ground_area
        self.c, polys = [], []
        for a in dtm.get("areas", []):
            if not ground_area(a) or len(a["r"]) < 3:
                continue
            p = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
            if not p.is_valid:
                p = p.buffer(0)
            if not p.is_empty:
                self.c.append(a["c"])
                polys.append(p)
        self.polys = np.asarray(polys, dtype=object)
        shapely.prepare(self.polys)
        self.tree = shapely.STRtree(polys) if polys else None

    def classes(self, xy):
        """The set of classes at each point of xy (n x 2)."""
        out = [set() for _ in range(len(xy))]
        if self.tree is None or not len(xy):
            return out
        pi, ai = self.tree.query(shapely.points(xy))
        inside = shapely.contains_xy(self.polys[ai], xy[pi, 0], xy[pi, 1])
        for p, a in zip(pi[inside], ai[inside]):
            out[int(p)].add(self.c[int(a)])
        return out

    def keys(self, lines):
        """Ground classes and complete polygons within reach of each edge's transverse probes."""
        hashes = [(c, hashlib.sha256(p.wkb).hexdigest()) for c, p in zip(self.c, self.polys)]
        for line in lines:
            if line is None or self.tree is None:
                yield []
                continue
            x0, y0, x1, y1 = line.bounds
            pad = MAX + STEP_OUT
            box = shapely.box(x0 - pad, y0 - pad, x1 + pad, y1 + pad)
            yield [hashes[k] for k in sorted(self.tree.query(box))]

    def street(self):
        """The ground-level street areas, one geometry (what shows beside a bed)."""
        from track_styles import ground_area  # noqa: F401
        keep = [p for p, c in zip(self.polys, self.c) if c in ("road", "parking", "tram", "paved", "cycle", "green")]
        return shapely.union_all(keep) if keep else shapely.Polygon()


def styles_along(data, i, ss, xy):
    """The style at each sample of track i: the route's within NEAR_ROUTE m of it (the other direction's track's own
    where it lies nearer that track, `stylesBack`, #584), else the track's own sections."""
    route = LineString([q[:2] for q in data["path"]])
    secs = data.get("styles") or []
    own = data["tracks"][i].get("styles") or []
    pts = shapely.points(xy)
    dr = shapely.distance(pts, route)
    near = dr < NEAR_ROUTE
    rs = shapely.line_locate_point(route, pts)
    if data.get("stylesBack") and len(data.get("pathBack") or []) > 1:
        on_back = shapely.distance(pts, LineString([q[:2] for q in data["pathBack"]])) < dr
    else:
        on_back = [False] * len(ss)
    out = []
    for k, s in enumerate(ss):
        if near[k]:
            sec = data["stylesBack"] if on_back[k] else secs
            out.append(next((q["style"] for q in sec if q["s0"] <= rs[k] <= q["s1"]), "panels"))
        else:
            out.append(next((c for a, b, c in own if a <= s <= b), "panels"))
    return out


def neighbours(tree, i, xy, normals, reach):
    """Other tracks across each sample, nearest first. Keep every point of a multiple crossing."""
    rays = shapely.linestrings(np.stack([xy + normals * 0.05, xy + normals * reach], axis=1))
    sample, edge = tree.query(rays, predicate="intersects")
    other = edge != i
    sample, lines = sample[other], tree.geometries[edge[other]]
    parts, src = shapely.get_parts(shapely.intersection(rays[sample], lines), return_index=True)
    points = shapely.get_type_id(parts) == shapely.GeometryType.POINT
    src, parts = src[points], parts[points]
    lines = lines[src]
    along = shapely.line_locate_point(lines, parts)
    a = shapely.line_interpolate_point(lines, np.maximum(0, along - 1))
    b = shapely.line_interpolate_point(lines, np.minimum(shapely.length(lines), along + 1))
    delta = shapely.get_coordinates(b) - shapely.get_coordinates(a)
    hits = [[] for _ in xy]
    for k, pt, (dx, dy) in zip(sample[src], shapely.get_coordinates(parts), delta, strict=True):
        nx, ny = normals[k]
        parallel = abs(dx * ny - dy * nx) / (math.hypot(dx, dy) or 1) >= PARALLEL
        hits[k].append((math.hypot(*(pt - xy[k])), parallel))
    return [sorted(row) for row in hits]


def track_bed(data, i, lines, tree, areas, step, probe=None):
    """Track i's bed: {l, r, meet} (module docstring), or None for a track too short to sample. `probe` collects
    {style: [half width]} where the survey's area holds the track and no other track is across (`--calibrate`)."""
    tr = data["tracks"][i]
    tl = lines[i]
    if tl is None or tl.length < 0.5:
        return None
    rt = Route(tr["p"])
    L = rt.length
    n = len(tr.get("zs") or []) or int(L / step) + 2
    ss = [min(k * step, L) for k in range(n)]
    at = [rt.at(s) for s in ss]
    xy = np.array([[a[0], a[1]] for a in at])
    st = styles_along(data, i, ss, xy)
    offs = np.arange(GAUGE + 0.08, MAX + 1e-6, STEP_OUT)
    no = len(offs)
    others = [lines[int(k)] for k in tree.query(tl.buffer(MAX + 1)) if int(k) != i and lines[int(k)] is not None]
    others = shapely.union_all(others) if others else None
    out = {"l": [], "r": [], "meet": [0] * n}
    for side, key, bit in ((1, "l", 1), (-1, "r", 2)):
        nrm = np.array([[-a[3] * side, a[2] * side] for a in at])
        q = (xy[:, None, :] + nrm[:, None, :] * offs[None, :, None]).reshape(-1, 2)
        cls = areas.classes(q) if areas is not None else None
        # (the bisector to every other track: no further than where another axis is nearer than ours)
        if others is not None:
            pts = shapely.points(q)
            nearer = (shapely.distance(pts, others) < shapely.distance(pts, tl)).reshape(n, no)
        w, cut, pair = [], [], []
        for k, across in enumerate(neighbours(tree, i, xy, nrm, 2 * MAX)):
            ok = set(GROUP[st[k]])
            if cls is not None and cls[k * no] & ok:
                ext = offs[0]
                for j in range(no):
                    if not cls[k * no + j] & ok:
                        break
                    ext = offs[j]
                wk, held = max(MIN, min(MAX, ext)), True
            else:
                wk, held = WIDTH[st[k]], False
            if probe is not None and held and not across:
                probe.setdefault(st[k], []).append(wk)
            w.append(wk)
            c = MAX
            if others is not None and nearer[k].any():
                j = int(np.argmax(nearer[k]))
                c = offs[j - 1] if j else offs[0]
            cut.append(c)
            d, par = across[0] if across else (None, False)
            pair.append(d / 2 if par and PAIR[0] <= d <= PAIR[1] else None)
        w = np.array(w)
        if len(w) >= SMOOTH:
            pad = np.pad(w, SMOOTH // 2, mode="edge")
            w = np.median(np.lib.stride_tricks.sliding_window_view(pad, SMOOTH), axis=1)
        w = np.minimum(w, cut)
        for k in range(n):
            if pair[k] is not None:
                w[k] = pair[k]
                out["meet"][k] |= bit
        out[key] = [int(round(v * 100)) for v in w]
    return out


def beds(data, survey_dtm, probe=None, *, store=None):
    """{track index: bed} for every drawn track."""
    step = (data.get("heights") or {}).get("step", 2.0)
    lines = []
    for tr in data.get("tracks") or []:
        pts = [q[:2] for q in tr.get("p") or []]
        lines.append(LineString(pts) if len(pts) >= 2 else None)
    tree = shapely.STRtree([g if g is not None else Point(1e9, 1e9) for g in lines])
    areas = Areas(survey_dtm) if survey_dtm else None
    out = {}
    keys = areas.keys(lines) if store and areas and probe is None else None
    reused = 0
    for i in range(len(lines)):
        if keys is not None:
            key = store.key(i, data["tracks"][i], next(keys))
            body = store.get(key)
        else:
            body = None
        if body is None:
            b = track_bed(data, i, lines, tree, areas, step, probe)
            if keys is not None:
                store.put(key, json.dumps(b, separators=(",", ":")).encode())
        else:
            reused += 1
            b = json.loads(body)
        if b is not None:
            out[i] = b
    if keys is not None:
        print(f"  track beds: reused {reused} of {len(lines)} edges")
    return out


def outline(tr, bed, old=False, strip=False, keep=None):
    """The bed's outline as a polygon (old: the 2.7 m ribbon before #547; strip: only its sides that meet a paired
    track, beyond the rail; keep: the samples it covers, a stretch between two kept ones, tools/ground_partition.py)."""
    rt = Route(tr["p"])
    n = len(bed["l"])
    step = rt.length / max(1, n - 1)
    quads = []
    prev = None
    for k in range(n):
        x, y, hx, hy = rt.at(min(k * step, rt.length))
        cur = []
        for key, bit, side in (("l", 1, 1), ("r", 2, -1)):
            w = RAIL if old else bed[key][k] / 100
            inner = GAUGE if strip else 0
            if strip and not bed["meet"][k] & bit:
                w = inner
            cur.append(((x - hy * side * inner, y + hx * side * inner), (x - hy * side * w, y + hx * side * w)))
        if prev is not None and (keep is None or keep[k - 1] and keep[k]):
            for j in range(2):
                q = shapely.Polygon([prev[j][0], prev[j][1], cur[j][1], cur[j][0]])
                if q.area > 1e-6:
                    quads.append(q if q.is_valid else q.buffer(0))
        prev = cur
    return shapely.union_all(quads) if quads else shapely.Polygon()


def report(data, survey_dtm, bs):
    """Per line, before (2.7 m ribbons) and after: the bed area, the bed between paired tracks beyond their rails, the
    survey's street showing within 3 m of a track (m²)."""
    lines = [LineString([q[:2] for q in tr["p"]]) for i, tr in enumerate(data["tracks"]) if i in bs]
    near = shapely.union_all([g.buffer(3) for g in lines])
    tr = data["tracks"]
    old = shapely.union_all([outline(tr[i], b, True) for i, b in bs.items()])
    new = shapely.union_all([outline(tr[i], b) for i, b in bs.items()])
    so = shapely.union_all([outline(tr[i], b, True, True) for i, b in bs.items()])
    sn = shapely.union_all([outline(tr[i], b, False, True) for i, b in bs.items()])
    street = Areas(survey_dtm).street().intersection(near) if survey_dtm else shapely.Polygon()
    return {"bed m2": [round(old.area), round(new.area)], "between paired m2": [round(so.area), round(sn.area)],
            "street showing m2": [round(street.difference(old).area), round(street.difference(new).area)]}


def calibrate(lines):
    """The median half width of the survey's area of each style beside its tracks, where it holds them and no other
    track is across."""
    vals = {}
    for line in lines:
        dp = ROOT / "data" / f"line{line}.dtm.json"
        if dp.exists():
            beds(json.loads((ROOT / "data" / f"line{line}.json").read_text(encoding="utf-8")),
                 json.loads(dp.read_text(encoding="utf-8")), vals)
    for k, v in sorted(vals.items()):
        print(f"{k}: n {len(v)}, p10 {np.percentile(v, 10):.2f}, median {np.median(v):.2f}, p90 {np.percentile(v, 90):.2f}")


def main():
    if "--calibrate" in sys.argv:
        calibrate(sys.argv[sys.argv.index("--calibrate") + 1].split(","))
        return
    if "--line" not in sys.argv:
        sys.exit(__doc__)
    line = sys.argv[sys.argv.index("--line") + 1]
    data = json.loads((ROOT / "data" / f"line{line}.json").read_text(encoding="utf-8"))
    dp = ROOT / "data" / f"line{line}.dtm.json"
    dtm = json.loads(dp.read_text(encoding="utf-8")) if dp.exists() else None
    bs = beds(data, dtm)
    print(f"line {line}: " + json.dumps(report(data, dtm, bs)))


if __name__ == "__main__":
    main()
