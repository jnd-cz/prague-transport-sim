# SPDX-License-Identifier: AGPL-3.0-or-later
"""A place's lanes as ribbons of their width on the orthophoto (#1681), one build beside another: what a car may use of
the road, whether it lies on the road, and whether two lanes lie over each other.

    python -P -E tools/lane_ribbons.py --stop "Karlovo náměstí"                  # a stop's place, this checkout's lanes
    python -P -E tools/lane_ribbons.py --at=-315.8,-1245 --half 55 --name Karlovo
    python -P -E tools/lane_ribbons.py --street Karmelitská                      # picture after picture along a street
    python -P -E tools/lane_ribbons.py --stop Flora --build today=. --build read=../tg-556-now
    python -P -E tools/lane_ribbons.py --places FILE.json --build today=. --lanes trial=FILE.json

`--build NAME=DIR` is a checkout with its data (repeat it, a panel each; default: this one). Lanes and the tools that read
them go together, as formats and the road edges' numbers differ between commits: each checkout's lanes are read by its
own tools, in a process of its own, and nothing is written into it. `--lanes NAME=FILE` is a panel of lanes made
elsewhere (tools/lane_trace.py), per place's slug a record as `Build.window` gives. `--places`: [{"slug", "name", "at":
[x, y], "half", "region": [[x, y], ...]}], the region (if any) what is counted. Arguments with a minus sign take `=`.

**In a picture**, north up: a lane is a ribbon filled between its two edges, coloured by its kind and the way it is
driven; an edge of a made lane is dashed where nothing seen holds it (`guess`). A junction's path is a ribbon of a car's
width with its middle line. The kerb is the white line: the rim of the survey's own road, tram and parking areas
(data/city.dtm.json, level 0, less the platforms the facts give), not the 0.5 m cells the build asks, which are a
staircase at this scale. Red line: a ribbon's side off that road by over OFF m (not the tram's own body, not under a
bridge or in a tunnel, and not where the survey has nothing at all). Red field: two lanes over each other by over OVER m. White ticks: on the rails.

**A lane on the rails** is drawn as the strip the division gives it (data/city.carriageway.json), its driven line where
it is: the build moves the line onto the track's axis and leaves the strip where it was (city_lanes.py `onto_rails`).
Half the width either side of the axis, as a first try drew it, put it over its neighbour where no lane is.

**The numbers** (under each panel, and in numbers.json beside the pictures; of the region where a place has one): metres
of lane edge, of them off the road (a parking strip's apart: many stand on the sidewalk by right) and over another lane; the driving lanes under NARROW m and their metres; of the
junction paths' sides the metres off the road; and per path its least radius and the room between a car driven along it
(CAR, its middle on the line) and the kerb, negative over it.

Pictures go to reports/lane-ribbons/ (`--out`): <slug>.jpg with the panels side by side, and each panel alone for a
phone. The photo is the leaf-off flight's tiles this machine holds (tools/lane_marks.py `Photo`); a tile it has not is
left grey, or asked of the service with --fetch. Pictures are looked at, never committed.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "reports", "lane-ribbons")
STEP = 0.5        # m between a ribbon's points
MARGIN = 12.0     # m round the window lanes are kept in
OFF = 0.15        # m past the kerb before a ribbon's side counts as off the road (the survey's own error)
OVER = 0.15       # m inside another lane before a side counts as over it
NARROW = 2.3      # m: a driving lane under this is too narrow
BODY = 2.5        # m from a track's axis: its body, green or a bed, no fault (tools/city_lanes.py BODY)
CAR_HALF = 0.9    # m (tools/city_lanes.py)
CAR = (4.5, 1.8)  # m: the car driven along a path, its middle on the line
ROAD = ("road", "tram", "parking")
COLOURS = {"ne": (20, 110, 255), "sw": (0, 225, 235), "both": (255, 225, 0), "bus": (255, 135, 0), "cycle": (40, 215, 40),
           "parking": (190, 80, 255)}
LEGEND = [("ne", "driving, north or east"), ("sw", "driving, south or west"), ("both", "both ways"), ("bus", "bus"),
          ("cycle", "cycle"), ("parking", "parking")]
RED = (255, 0, 0)
W = 1300          # px a panel
SS = 2            # drawn this many times larger, then reduced
FILL, PATH, PATH_MOST, CROSSED = 0.33, 0.20, 0.45, 0.60
ARROWS = 25.0     # m between a lane's arrows
GREY = 0.35       # the photo under the ribbons loses this share of its colour


# -- a checkout's lanes, read by its own tools (in a process of its own: `--extract`) ----------------------------------

def resample(q, step=STEP):
    """A polyline's points every `step` m, its ends where they are, along a cubic through them; where the cubic leaves
    the polyline by over 0.3 m (points in a knot), along the polyline. None for a line of no length."""
    q = np.asarray(q, dtype=float).reshape(-1, 2)
    if len(q) > 1:
        q = q[np.concatenate([[True], np.hypot(*np.diff(q, axis=0).T) > 1e-3])]
    if len(q) < 2:
        return None
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    s = np.linspace(0, cum[-1], max(2, int(round(cum[-1] / step)) + 1))
    lin = np.stack([np.interp(s, cum, q[:, 0]), np.interp(s, cum, q[:, 1])], axis=1)
    if len(q) > 2:
        from scipy.interpolate import CubicSpline
        p = CubicSpline(cum, q, bc_type="natural")(s)
        if np.hypot(*(p - lin).T).max() < 0.3:
            return p
    return lin


def normals(q):
    """The unit normals to the right of a line's points."""
    t = np.gradient(np.asarray(q, dtype=float), axis=0)
    ln = np.hypot(t[:, 0], t[:, 1])
    ln[ln == 0] = 1
    return np.stack([t[:, 1] / ln, -t[:, 0] / ln], axis=1)


def strip_edges(off, w, strip=None, on=None):
    """A lane's two edges, cm across its edge's line a station: (left, right). Half its width either side of its middle;
    at a station on the rails (`on`) the division's own strip (left, right), where that is known."""
    n = max(len(v) for v in (off, w, strip[0] if strip else ()) if isinstance(v, list)) if any(
        isinstance(v, list) for v in (off, w, strip and strip[0])) else 1
    full = lambda v: v if isinstance(v, list) else [v] * n   # noqa: E731
    left, right = [], []
    for k, (o, b) in enumerate(zip(full(off), full(w))):
        if o is None or b is None:
            left.append(None), right.append(None)
        elif strip and on and on[min(k, len(on) - 1)] and strip[0][k] is not None:
            left.append(strip[0][k]), right.append(strip[1][k])
        else:
            left.append(o - b / 2), right.append(o + b / 2)
    return left, right


class Build:
    """A checkout's built lanes."""

    def __init__(self, checkout):
        self.dir = os.path.abspath(checkout)
        sys.path.insert(0, os.path.join(self.dir, "tools"))
        import city_lanes as cl
        if os.path.normcase(os.path.abspath(cl.ROOT)) != os.path.normcase(self.dir):
            raise SystemExit(f"lane_ribbons: city_lanes came from {cl.ROOT}, not {self.dir}")
        self.cl, build = cl, self
        self.C, self.R, D = (cl.load(f"city.{n}.json") for n in ("lanes", "roads", "carriageway"))
        if not self.C["roads"] == self.R["build"] == D["roads"]:
            raise SystemExit(f"lane_ribbons: {self.dir}: the lanes, the division and the road graph are of different builds")
        self.L, self.E = self.C["lanes"], self.R["edges"]
        lay = dict(zip(self.C["laid"]["edge"], self.C["laid"]["p"])) if self.C.get("laid") else {}
        memo = {}

        class Points(dict):
            def __missing__(s, e):
                s[e] = cl.laid(lay[e]) if e in lay else cl.points(self.E["xy"][e])
                return s[e]
        self.P = Points()

        def frames(e, n):
            if (e, n) not in memo:
                memo[(e, n)] = cl.station_frame(build.P[e], n)
            return memo[(e, n)]
        self.frames = frames
        self.by_edge, self.rails, self.ends = {}, {}, {}
        for ln, e in enumerate(self.L["edge"]):
            self.by_edge.setdefault(e, []).append(ln)
        for ln, a, b, *_ in self.C.get("rails", ()):
            self.rails.setdefault(ln, []).append((a / 100, b / 100))
        self.strip = {(r["e"], s[1], D["kinds"][s[0]], s[2]): (s[3], s[4]) for r in D["edges"] for s in r["strips"]
                      if D["kinds"][s[0]] in cl.DRIVEN}
        self.first = np.asarray([x[:2] for x in self.E["xy"]], dtype=float) / 1000
        self.length = np.asarray(self.E["length"], dtype=float) / 1000
        self.knots = {name: {k[0]: k[1:] for k in self.C[name].get("k", ())} for name in ("connectors", "joins")}
        for name in ("connectors", "joins"):
            for i, (a, b) in enumerate(zip(self.C[name]["a"], self.C[name]["b"])):
                self.ends.setdefault(a, []).append((name, i)), self.ends.setdefault(b, []).append((name, i))
        self.held = {}

    def line(self, ln, off=None):
        """A lane's driven line between its ends; with `off` (cm a station) the line at those offsets, smoothed alike."""
        L = self.L if off is None else {"edge": {ln: self.L["edge"][ln]}, "off": {ln: off}}
        return self.cl.drive_line(L, ln, self.P, self.frames, self.L["from"][ln] / 100, self.L["to"][ln] / 100)

    def lane(self, ln):
        """A lane's record (None where nothing of it is left between its ends)."""
        if ln in self.held:
            return self.held[ln]
        L, e = self.L, self.L["edge"][ln]
        kind, rec = self.C["kinds"][L["kind"][ln]], None
        strip, runs = self.strip.get((e, L["dir"][ln], kind, L["i"][ln])), self.rails.get(ln, ())
        on = None
        if strip and runs:
            s = self.frames(e, len(strip[0]))[4]
            on = [any(a <= v <= b for a, b in runs) for v in s]
        left, right = strip_edges(L["off"][ln], L["w"][ln], strip, on)
        flat = lambda v: v[0] if len(v) == 1 else v   # noqa: E731 (one figure: the edge's own points)
        q = [resample(self.line(ln, o)) for o in (None, flat(left), flat(right))]
        if all(x is not None for x in q):
            mid = q[0]
            m = np.linspace(L["from"][ln] / 100, L["to"][ln] / 100, len(mid))
            rec = {"ln": ln, "edge": e, "kind": kind, "dir": L["dir"][ln], "i": L["i"][ln],
                   "level": int(self.E["level"][e]), "on": [int(any(a <= v <= b for a, b in runs)) for v in m],
                   **{k: np.round(v, 2).tolist() for k, v in zip(("mid", "left", "right"), q)}}
        self.held[ln] = rec
        return rec

    def path(self, name, i):
        """A junction's path or a lane's going on over a node: its record."""
        J, L, E, cl = self.C[name], self.L, self.E, self.cl
        a, b, c = J["a"][i], J["b"][i], J["c"][5 * i:5 * i + 5]
        la, lb = self.lane(a), self.lane(b)
        if la is None or lb is None:
            return None
        A, B = (np.asarray(r["mid"][-1 if c[4] & bit else 0]) for r, bit in ((la, 1), (lb, 2)))
        z, k = np.zeros(2), self.knots[name].get(i, ())
        kn = [(A, z, np.asarray(c[:2]) / 10)]
        for j in range(0, len(k) - 5, 6):
            kn.append((np.asarray(k[j:j + 2]) / 100, np.asarray(k[j + 2:j + 4]) / 10, np.asarray(k[j + 4:j + 6]) / 10))
        kn.append((B, -np.asarray(c[2:4]) / 10, z))
        mid = resample(cl.knotted(kn, 33))
        if mid is None:
            return None
        rec = {"list": name, "i": i, "a": a, "b": b, "kind": la["kind"], "dir": la["dir"] or 0,
               "level": 0 if E["level"][L["edge"][a]] == 0 == E["level"][L["edge"][b]] else 1}
        n = normals(mid)
        if name == "joins":   # (the lane going on: from the one's two edges to the other's)
            rim = [np.asarray([r["left"][-1 if c[4] & bit else 0], r["right"][-1 if c[4] & bit else 0]]) for r, bit in ((la, 1), (lb, 2))]
            lo, hi = (np.sort((rim[j] - mid[-j]) @ n[-j]) for j in (0, 1))   # (its edges' places across the join's line)
            t = np.linspace(0, 1, len(mid))[:, None]
            left, right = mid + n * (lo[0] + (hi[0] - lo[0]) * t), mid + n * (lo[1] + (hi[1] - lo[1]) * t)
        else:
            h = CAR_HALF if la["kind"] in cl.DRIVEN else 0.5
            left, right = mid - n * h, mid + n * h
        return {**rec, **{k: np.round(v, 2).tolist() for k, v in (("mid", mid), ("left", left), ("right", right))}}

    def window(self, x0, y0, half):
        """The lanes and paths with a point within `half` + MARGIN m of (x0, y0) either way."""
        reach = half + MARGIN
        hit = lambda r: r and any(abs(x - x0) < reach and abs(y - y0) < reach for x, y in r["mid"])   # noqa: E731
        near = np.nonzero(np.hypot(self.first[:, 0] - x0, self.first[:, 1] - y0) < reach * 1.5 + self.length)[0].tolist()
        lanes = [ln for e in near for ln in self.by_edge.get(e, ()) if hit(self.lane(ln))]
        paths = sorted({p for ln in lanes for p in self.ends.get(ln, ())})
        return {"build": self.C["build"], "lanes": [self.lane(ln) for ln in lanes],
                "paths": [r for r in (self.path(*p) for p in paths) if hit(r)]}


def extract(checkout, places):
    """The places' records of a checkout's lanes, {slug: record}, by its own tools in a process of its own."""
    with tempfile.TemporaryDirectory() as tmp:
        ask, got = os.path.join(tmp, "ask.json"), os.path.join(tmp, "got.json")
        with open(ask, "w", encoding="utf-8") as f:
            json.dump(places, f)
        r = subprocess.run([sys.executable, "-P", "-E", "-B", "-X", "utf8", os.path.abspath(__file__), "--extract", checkout, ask, got])
        if r.returncode:
            raise SystemExit(f"lane_ribbons: the lanes of {checkout} were not read")
        with open(got, encoding="utf-8") as f:
            return json.load(f)


# -- the road, and what lies off it --------------------------------------------------------------------------------------

def polygon(rec):
    import shapely
    g = shapely.Polygon([p[:2] for p in rec["r"]], [[p[:2] for p in h] for h in rec.get("h", ()) if len(h) >= 3])
    return g if g.is_valid else g.buffer(0)


class Survey:
    """The road by the survey's own outlines: its level-0 road, tram and parking areas less the `cut` polygons."""

    def __init__(self, areas, cut=(), tracks=()):
        import shapely
        self.polys = [g for g in (polygon(a) for a in areas if a["l"] == 0 and a["c"] in ROAD and len(a["r"]) > 2) if not g.is_empty]
        self.all = [g for g in (polygon(a) for a in areas if a["l"] == 0 and len(a["r"]) > 2) if not g.is_empty]
        self.high = shapely.STRtree([g for g in (polygon(a) for a in areas if a["l"] != 0 and a["c"] in ROAD and len(a["r"]) > 2) if not g.is_empty])
        self.tree, self.tree_all = shapely.STRtree(self.polys), shapely.STRtree(self.all)
        self.cut, self.tracks = list(cut), shapely.STRtree(list(tracks))
        self.held = {}

    def road(self, box):
        """(The road in the box as one shape, what of the box the survey has at all)."""
        import shapely
        if box not in self.held:
            b = shapely.box(*box)
            g = shapely.union_all([self.polys[i] for i in self.tree.query(b)], grid_size=0.001)
            for c in self.cut:
                if c.intersects(b):
                    g = g.difference(c)
            whole = shapely.union_all([self.all[i] for i in self.tree_all.query(b)], grid_size=0.001)
            # (slivers between two areas of one road are no kerb)
            g = g.buffer(0.02, join_style="mitre").buffer(-0.02, join_style="mitre")
            self.held[box] = g.intersection(b), whole.intersection(b)
        return self.held[box]

    def off(self, q, road, reach=OFF):
        """Which of the points lie off the road by over `reach` m, a track's body and a bridge's road apart."""
        import shapely
        p = shapely.points(np.asarray(q, dtype=float))
        out = shapely.distance(p, road) > reach
        k = np.flatnonzero(out)
        if len(k) and len(self.high.geometries):
            out[k[np.unique(self.high.query(p[k], predicate="dwithin", distance=0.5)[0])]] = False
        k = np.flatnonzero(out)
        if len(k) and len(self.tracks.geometries):
            near, _ = self.tracks.query(p[k], predicate="dwithin", distance=BODY)
            out[k[np.unique(near)]] = False
        return out


def survey(root=ROOT):
    """The checkout's survey."""
    import shapely
    sys.path.insert(0, HERE)
    import carriageway
    load = lambda n: json.load(open(os.path.join(root, "data", n), encoding="utf-8"))   # noqa: E731, SIM115
    tracks = [shapely.LineString(carriageway.points(x)) for x in load("city.graph.json")["edges"]["xy"]]
    return Survey(load("city.dtm.json")["areas"], carriageway.given_platforms(), tracks)


def ribbon(r):
    """A lane's ribbon as a shape."""
    import shapely
    g = shapely.Polygon(r["left"] + r["right"][::-1])
    return g if g.is_valid else shapely.union_all([shapely.make_valid(g)]).buffer(0)


def metres(q, flag, inside):
    """Of a line's points, the metres `inside` (a flag a point) and of them the metres flagged."""
    d = np.hypot(*np.diff(np.asarray(q, dtype=float), axis=0).T)
    share = lambda f: float((d * (f[1:].astype(float) + f[:-1]) / 2).sum())   # noqa: E731
    return share(inside), share(inside & flag)


def radius(mid, reach=1.5):
    """The least radius of a line (m), of the circle through each point and those `reach` m before and after it."""
    q = resample(mid, 0.25)
    if q is None or len(q) < 2 * int(reach / 0.25) + 1:
        return None
    k = int(reach / 0.25)
    a, b, c = q[:-2 * k], q[k:-k], q[2 * k:]
    la, lb, lc = (np.hypot(*(u - v).T) for u, v in ((a, b), (b, c), (a, c)))
    area = np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / 2
    bend = float((4 * area / np.maximum(la * lb * lc, 1e-9)).max())
    return 1 / bend if bend > 1e-3 else 1000.0


def swept(mid, car=CAR):
    """What a car driven along a line takes of the road, its middle on the line and lying along it: a shape."""
    import shapely
    q = resample(mid, 0.5)
    n = normals(q)
    t = np.stack([-n[:, 1], n[:, 0]], axis=1)
    L, B = car[0] / 2, car[1] / 2
    return shapely.union_all([shapely.Polygon([p + u * a * L + v * b * B for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))])
                              for p, u, v in zip(q, t, n)])


def room(body, road):
    """The room between a shape on the road and the road's rim (m); negative: how far the shape reaches over it."""
    import shapely
    over = body.difference(road)
    if over.area < 1e-3:
        return float(body.distance(road.boundary))
    return -float(shapely.distance(shapely.points(shapely.get_coordinates(over)), road).max())


def judge(doc, sv, place):
    """Marks a record's ribbons (`fl`, `fr`: a side's points off the road; `ol`, `or`: over another lane; `laps`: the
    fields two lanes share) and counts them: the numbers of the docstring."""
    import shapely
    (x0, y0), half = place["at"], place["half"]
    far = half + MARGIN + 60
    road, known = sv.road((x0 - far, y0 - far, x0 + far, y0 + far))
    region = shapely.Polygon(place["region"]) if place.get("region") else shapely.box(x0 - half, y0 - half, x0 + half, y0 + half)
    shapely.prepare(region)
    inside = lambda q: shapely.covers(region, shapely.points(np.asarray(q)))   # noqa: E731
    lanes = doc["lanes"]
    shapes = [ribbon(r) for r in lanes]
    joined = {frozenset((p["a"], p["b"])) for p in doc["paths"]}
    tree = shapely.STRtree(shapes)
    n = {"lane edge m": 0.0, "off road m": 0.0, "parking off road m": 0.0, "over a lane m": 0.0, "narrow lane m": 0.0, "path side m": 0.0, "path off road m": 0.0}
    doc["laps"], slim, count = [], set(), 0
    for i, r in enumerate(lanes):
        ground = r["level"] == 0
        others = [j for j in tree.query(shapes[i]).tolist() if j != i and lanes[j]["level"] == r["level"]
                  and frozenset((r["ln"], lanes[j]["ln"])) not in joined]
        cores = shapely.union_all([shapes[j].buffer(-OVER) for j in others]) if others else None
        for j in others:
            lap = shapes[i].intersection(shapes[j].buffer(-OVER)) if j > i else None
            if lap is not None and lap.area > 0.1:
                doc["laps"] += [np.round(np.asarray(g.exterior.coords), 2).tolist() for g in shapely.get_parts(lap) if g.geom_type == "Polygon"]
        for side, f, o in (("left", "fl", "ol"), ("right", "fr", "or")):
            q = np.asarray(r[side])
            off = sv.off(q, road) & shapely.dwithin(known, shapely.points(q), 0.3) if ground else np.zeros(len(q), dtype=bool)
            over = shapely.covers(cores, shapely.points(q)) if cores is not None else np.zeros(len(q), dtype=bool)
            r[f], r[o] = off.astype(int).tolist(), over.astype(int).tolist()
            here = inside(q)
            whole, bad = metres(q, off, here)
            n["lane edge m"] += whole
            n["parking off road m" if r["kind"] == "parking" else "off road m"] += bad
            n["over a lane m"] += metres(q, over, here)[1]
        if r["kind"] in ("drive", "bus"):
            q = np.asarray(r["mid"])
            here = inside(q)
            wide = shapely.distance(shapely.points(r["left"]), shapely.LineString(r["right"]))
            wide = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(wide)), wide)
            bad = metres(q, wide < NARROW, here)[1]
            n["narrow lane m"] += bad
            count += bool(here.any())
            if bad >= 3:
                slim.add(r["ln"])
    n["driving lanes"], n["narrow lanes"] = count, len(slim)
    n["paths"] = {}
    for r in doc["paths"]:
        ground = r["level"] == 0
        for side, f in (("left", "fl"), ("right", "fr")):
            q = np.asarray(r[side])
            off = sv.off(q, road) & shapely.dwithin(known, shapely.points(q), 0.3) if ground else np.zeros(len(q), dtype=bool)
            r[f] = off.astype(int).tolist()
            whole, bad = metres(q, off, inside(q))
            if r["list"] == "joins":
                n["lane edge m"] += whole
                n["off road m"] += bad
            else:
                n["path side m"] += whole
                n["path off road m"] += bad
        if r["list"] != "joins" and r["kind"] in ("drive", "bus") and ground and inside(r["mid"]).mean() > 0.5:
            least = radius(r["mid"])
            n["paths"][f"{r['a']}-{r['b']}"] = {"radius m": None if least is None else round(least, 1), "room m": round(room(swept(r["mid"]), road), 2)}
    return {k: round(v, 1) if isinstance(v, float) else v for k, v in n.items()}


# -- the picture -----------------------------------------------------------------------------------------------------------

def photo(x0, y0, half, fetch=False, flight="leafoff"):
    """The window of a flight at its tiles' own pixels; a tile not held is grey."""
    from PIL import Image
    sys.path.insert(0, HERE)
    import lane_marks
    ph = lane_marks.Photo(flight, fetch=fetch)
    T, px = lane_marks.TILE, lane_marks.PX
    n = int(round(T / px))
    i0, i1 = math.floor((x0 - half) / T), math.floor((x0 + half - 1e-6) / T)
    j0, j1 = math.floor((y0 - half) / T), math.floor((y0 + half - 1e-6) / T)
    sheet = Image.new("RGB", ((i1 - i0 + 1) * n, (j1 - j0 + 1) * n), (128, 128, 128))
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            tile = ph.tile(i, j)
            if tile is not None:
                sheet.paste(Image.fromarray(tile), ((i - i0) * n, (j1 - j) * n))   # (rows go south)
    left, top = (x0 - half - i0 * T) / px, ((j1 + 1) * T - (y0 + half)) / px
    return sheet.crop((round(left), round(top), round(left + 2 * half / px), round(top + 2 * half / px)))


def colour_of(kind, way, mid):
    """A ribbon's colour: its kind's; a driving lane's by the way it is driven, north or east against south or west."""
    if kind in ("bus", "cycle", "parking"):
        return COLOURS[kind]
    if not way:
        return COLOURS["both"]
    v = (np.asarray(mid[-1]) - np.asarray(mid[0])) * way
    return COLOURS["ne"] if -45 <= math.degrees(math.atan2(v[1], v[0])) < 135 else COLOURS["sw"]


def runs(flags):
    """[(first, last)] of the runs of true in a list."""
    out, start = [], None
    for k, f in enumerate([*flags, False]):
        if f and start is None:
            start = k
        elif not f and start is not None:
            out.append((start, k - 1))
            start = None
    return out


class Panel:
    """A picture of a window under way: fills at once, the junction paths' sum and the lines over them at the end."""

    def __init__(self, base, x0, y0, half):
        from PIL import Image
        self.n, self.x0, self.y0, self.half = W * SS, x0, y0, half
        self.sc = self.n / (2 * half)
        grey = base.convert("L").convert("RGB")
        self.img = np.asarray(Image.blend(base, grey, GREY).resize((self.n, self.n), Image.BICUBIC), dtype=np.float32).copy()
        self.lines, self.polys = [], []
        self.sum = np.zeros((self.n, self.n, 3), dtype=np.float32)
        self.count = np.zeros((self.n, self.n), dtype=np.uint8)

    def px(self, q):
        q = np.asarray(q, dtype=float)
        return np.stack([(q[:, 0] - self.x0 + self.half) * self.sc, (self.y0 + self.half - q[:, 1]) * self.sc], axis=1)

    def fill(self, ring, col, alpha=None):
        """A field of a colour; with no alpha it is one of the paths', summed."""
        from PIL import Image, ImageDraw
        p = self.px(ring)
        lo, hi = np.maximum(np.floor(p.min(axis=0)).astype(int) - 1, 0), np.minimum(np.ceil(p.max(axis=0)).astype(int) + 1, self.n)
        if (hi <= lo).any():
            return
        m = Image.new("L", (int(hi[0] - lo[0]), int(hi[1] - lo[1])), 0)
        ImageDraw.Draw(m).polygon([tuple(v) for v in p - lo], fill=255)
        m, at = np.asarray(m) > 0, (slice(lo[1], hi[1]), slice(lo[0], hi[0]))
        if alpha is None:
            self.sum[at][m] += np.asarray(col, dtype=np.float32)
            self.count[at][m] += 1
        else:
            self.img[at] += (np.asarray(col, dtype=np.float32) - self.img[at]) * (m * alpha)[:, :, None]

    def line(self, pts, col, width):
        if len(pts) > 1:
            self.lines.append(([tuple(p) for p in self.px(pts)], col, width * SS))

    def dashed(self, pts, col, width, on=3, off=3):
        for k in range(0, len(pts) - 1, on + off):
            self.line(pts[k:k + on + 1], col, width)

    def arrow(self, at, h, col, size=1.0):
        at, h = np.asarray(at), np.asarray(h)
        n = np.array([h[1], -h[0]])
        self.polys.append(([tuple(p) for p in self.px([at + h * 1.3 * size, at - h * 1.1 * size + n * 0.75 * size, at - h * 0.5 * size,
                                                       at - h * 1.1 * size - n * 0.75 * size])], col))

    def kerb(self, road):
        import shapely
        for g in shapely.get_parts(road):
            for ring in [g.exterior, *g.interiors] if g.geom_type == "Polygon" else ():
                q = np.asarray(ring.coords)
                self.line(q, (40, 40, 40), 4)
                self.line(q, (255, 255, 255), 2)

    def done(self):
        from PIL import Image, ImageDraw
        a = np.minimum(PATH_MOST, 1 - (1 - PATH) ** self.count.astype(np.float32))[:, :, None]
        self.img += (self.sum / np.maximum(self.count, 1)[:, :, None] - self.img) * a
        im = Image.fromarray(np.clip(self.img, 0, 255).astype(np.uint8), "RGB")
        d = ImageDraw.Draw(im)
        for pts, col, width in self.lines:
            d.line(pts, fill=col, width=int(width), joint="curve")
        for pts, col in self.polys:
            d.polygon(pts, fill=col, outline=(0, 0, 0))
        return im.resize((W, W), Image.LANCZOS)


def draw(base, doc, place, road):
    """A judged record's panel."""
    (x0, y0), half = place["at"], place["half"]
    pn = Panel(base, x0, y0, half)
    pn.kerb(road)
    red = []
    strips, seen = list(doc["lanes"]), set()
    for r in doc["paths"]:
        key = frozenset((r["a"], r["b"]))
        if r["list"] == "joins" and key not in seen:   # (a lane both ways goes on both ways: one ribbon)
            seen.add(key)
            strips.append(r)
    for r in strips:
        col = colour_of(r["kind"], r["dir"], r["mid"])
        pn.fill(r["left"] + r["right"][::-1], col, FILL)
        for side, f, by in (("left", "fl", "sl"), ("right", "fr", "sr")):
            weak = [s == "guess" for s in r.get(by) or [""] * len(r[side])]
            for a, b in runs([not v for v in weak]):
                pn.line(r[side][max(a - 1, 0):b + 1], col, 2)
            for a, b in runs(weak):
                pn.dashed(r[side][max(a - 1, 0):b + 2], col, 2)
            red += [(r[side][max(a - 1, 0):b + 2], 4) for a, b in runs(r[f])]
        mid = np.asarray(r["mid"])
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(mid, axis=0).T))])
        if "ln" not in r:
            continue
        for end in (0, -1):
            pn.line([r["left"][end], r["right"][end]], col, 1)
        if r["kind"] != "parking" and cum[-1] > 5:
            k = max(1, int(round(cum[-1] / ARROWS)))
            for s in (np.arange(k) + 0.5) * cum[-1] / k:
                i = int(np.clip(np.searchsorted(cum, s), 1, len(mid) - 1))
                h = (mid[i] - mid[i - 1]) / (np.hypot(*(mid[i] - mid[i - 1])) or 1)
                size = 0.7 if r["kind"] == "cycle" else 1.0
                for way in (r["dir"],) if r["dir"] else (1, -1):
                    pn.arrow(mid[i] + h * (0 if r["dir"] else 1.4 * way), h * way, col, size)
        nm = normals(mid) * 0.7
        for a, b in runs(r.get("on") or ()):
            for k in range(a + 2, b, 5):
                pn.line([mid[k] - nm[k], mid[k] + nm[k]], (255, 255, 255), 1)
    for r in doc["paths"]:
        if r["list"] == "joins":
            continue
        col = colour_of(r["kind"], r["dir"] or 1, r["mid"] if (r["dir"] or 1) > 0 else r["mid"][::-1])   # (a path runs as it is driven)
        pn.fill(r["left"] + r["right"][::-1], col)
        pn.line(r["mid"], col, 1)
        for side, f in (("left", "fl"), ("right", "fr")):
            red += [(r[side][max(a - 1, 0):b + 2], 3) for a, b in runs(r[f])]
    for ring in doc["laps"]:
        pn.fill(ring, RED, CROSSED)
    for pts, width in red:
        pn.line(pts, RED, width)
    return pn.done()


def fonts():
    from PIL import ImageFont
    out = []
    for name, size in (("arial.ttf", 22), ("arialbd.ttf", 24), ("arialbd.ttf", 34)):
        try:
            out.append(ImageFont.truetype(name, size))
        except OSError:
            out.append(ImageFont.load_default(size))
    return out


def furniture(im, half, name):
    """North, a 10 m bar and the place's name on a panel."""
    from PIL import ImageDraw
    d, (_, bold, _) = ImageDraw.Draw(im), fonts()
    x, y, bar = 24, W - 34, 10 * W / (2 * half)
    d.rectangle([x - 8, y - 34, x + bar + 8, y + 14], fill=(255, 255, 255))
    d.line([x, y, x + bar, y], fill=(0, 0, 0), width=5)
    d.text((x + bar / 2 - 24, y - 32), "10 m", fill=(0, 0, 0), font=bold)
    nx, ny = W - 44, 70
    d.ellipse([nx - 30, ny - 50, nx + 30, ny + 34], fill=(255, 255, 255))
    d.polygon([(nx, ny - 44), (nx - 12, ny - 12), (nx + 12, ny - 12)], fill=(0, 0, 0))
    d.text((nx - 9, ny - 8), "N", fill=(0, 0, 0), font=bold)
    d.rectangle([12, 12, 28 + d.textlength(name, font=bold), 50], fill=(255, 255, 255))
    d.text((20, 16), name, fill=(0, 0, 0), font=bold)


def words(n):
    """The numbers under a panel."""
    m = lambda v: f"{v:,.0f}".replace(",", " ")   # noqa: E731
    rows = [f"lane edges {m(n['lane edge m'])} m: off the road {m(n['off road m'])} m, over another lane {m(n['over a lane m'])} m; "
            f"driving lanes under {NARROW} m: {n['narrow lanes']} of {n['driving lanes']} ({m(n['narrow lane m'])} m)"]
    if n["parking off road m"] >= 0.5:
        rows[0] = rows[0].replace(" m, over", f" m (parking {m(n['parking off road m'])} m), over", 1)
    p = [v for v in n["paths"].values() if v["radius m"] is not None]
    if p:
        rows.append(f"junction paths' sides off the road {m(n['path off road m'])} of {m(n['path side m'])} m; tightest radius "
                    f"{min(v['radius m'] for v in p):.1f} m; least room to the kerb {min(v['room m'] for v in p):.1f} m")
    return rows


def sheet(place, panels, out):
    """Saves the panels [(tag, label, picture, rows)] alone and side by side; the sheet's path."""
    from PIL import Image, ImageDraw
    font, bold, big = fonts()
    os.makedirs(out, exist_ok=True)
    framed = []
    for tag, label, im, rows in panels:
        furniture(im, place["half"], place["name"])
        f = Image.new("RGB", (W, 44 + W + 64), (255, 255, 255))
        d = ImageDraw.Draw(f)
        d.text((8, 8), label, fill=(0, 0, 0), font=bold)
        f.paste(im, (0, 44))
        for k, row in enumerate(rows):
            d.text((8, 44 + W + 6 + 28 * k), row, fill=(0, 0, 0), font=font)
        f.save(os.path.join(out, f"{place['slug']}.{tag}.jpg"), quality=88)
        framed.append(f)
    gap, head = 16, 92
    across = len(framed) if len(framed) <= 3 else math.ceil(len(framed) / 2)
    down = math.ceil(len(framed) / across)
    s = Image.new("RGB", (max(across, 2) * (W + gap) + gap, head + down * (framed[0].size[1] + gap)), (255, 255, 255))
    d = ImageDraw.Draw(s)
    d.text((gap, 6), place["name"], fill=(0, 0, 0), font=big)
    x = gap
    for col, text in [(COLOURS[k], t) for k, t in LEGEND] + [(RED, "red line: off the road; red field: lanes over each other")]:
        d.rectangle([x, 56, x + 30, 78], fill=tuple(int(v * 0.5 + 75) for v in col), outline=col, width=3)
        d.text((x + 38, 54), text, fill=(0, 0, 0), font=font)
        x += 38 + d.textlength(text, font=font) + 22
    d.text((x, 54), "white: the survey's kerb; ticks: on the rails", fill=(0, 0, 0), font=font)
    for k, f in enumerate(framed):
        s.paste(f, (gap + (k % across) * (W + gap), head + (k // across) * (f.size[1] + gap)))
    path = os.path.join(out, f"{place['slug']}.jpg")
    s.save(path, quality=88)
    return path


# -- the places -------------------------------------------------------------------------------------------------------------

def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()).strip("-")


def along(lines, half):
    """Windows `half` m each way that cover a street's ways [[[x, y], ...], ...], in order from its south-west end: their middles."""
    pts = np.concatenate([resample(q, 5.0) for q in lines if resample(q, 5.0) is not None])
    left, at, out = np.ones(len(pts), dtype=bool), pts[np.argmin(pts.sum(axis=1))], []
    while left.any():
        k = np.flatnonzero(left)
        near = k[np.argmin(np.hypot(*(pts[k] - at).T))]
        ahead = k[np.hypot(*(pts[k] - pts[near]).T) < 0.9 * half]
        at = pts[ahead[np.argmax(np.hypot(*(pts[ahead] - pts[near]).T))]]
        out.append([round(float(v), 1) for v in at])
        left &= ~((np.abs(pts - at) < 0.95 * half).all(axis=1))
    return out


def find(a):
    """The places asked for: [{"slug", "name", "at", "half"}]."""
    load = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))   # noqa: E731, SIM115
    if a.places:
        with open(a.places, encoding="utf-8") as f:
            got = json.load(f)
        keep = a.only and a.only.split(",")
        return [{"half": a.half, "name": p["slug"], **p} for p in got if not keep or p["slug"] in keep]
    if a.at:
        x, y = map(float, a.at.split(","))
        name = a.name or f"{x:.0f}, {y:.0f}"
        return [{"slug": slug(name), "name": name, "at": [x, y], "half": a.half}]
    if a.stop:
        q = [s["q"] for s in load("city.stops.json")["stops"] if s["name"] == a.stop]
        if not q:
            raise SystemExit(f"lane_ribbons: no stop is called {a.stop}")
        x, y = np.mean(q, axis=0).round(1).tolist()
        return [{"slug": slug(a.stop), "name": a.stop, "at": [x, y], "half": a.half}]
    ways = [s["p"] for s in load("city.names.json")["streets"] if s["n"] == a.street]
    if not ways:
        raise SystemExit(f"lane_ribbons: no street within reach of a track is called {a.street}")
    return [{"slug": f"{slug(a.street)}-{k + 1:02d}", "name": f"{a.street} {k + 1}", "at": at, "half": a.half} for k, at in enumerate(along(ways, a.half))]


def pair(text):
    name, eq, path = text.partition("=")
    if not eq:
        raise argparse.ArgumentTypeError("NAME=PATH")
    return name, path


def main(argv=None):
    if argv is None and sys.argv[1:2] == ["--extract"]:
        _, _, checkout, ask, got = sys.argv
        with open(ask, encoding="utf-8") as f:
            places = json.load(f)
        b = Build(checkout)
        doc = {p["slug"]: b.window(*p["at"], p["half"]) for p in places}
        with open(got, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        return
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--stop", help="a tram stop's name")
    where.add_argument("--at", help="x,y in the city frame (--at=-315.8,-1245)")
    where.add_argument("--street", help="a street's name: pictures along its length")
    where.add_argument("--places", help="a JSON file of places")
    ap.add_argument("--only", help="these slugs of --places")
    ap.add_argument("--name")
    ap.add_argument("--half", type=float, default=55.0, help="m from a picture's middle to its side")
    ap.add_argument("--build", type=pair, action="append", help="NAME=DIR, a checkout; once a panel")
    ap.add_argument("--lanes", type=pair, action="append", default=[], help="NAME=FILE: lanes made elsewhere")
    ap.add_argument("--flight", default="leafoff")
    ap.add_argument("--fetch", action="store_true", help="ask the service for tiles not held")
    ap.add_argument("--numbers", action="store_true", help="numbers.json alone, no pictures: many places in little time")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    places = find(a)
    docs = [(name, extract(path, places)) for name, path in a.build or [("built", ROOT)]]
    for name, path in a.lanes:
        with open(path, encoding="utf-8") as f:
            docs.append((name, json.load(f)))
    sv = survey()
    table = {}
    for p in places:
        if a.numbers:
            table[p["slug"]] = {name: judge(doc[p["slug"]], sv, p) for name, doc in docs if p["slug"] in doc}
            continue
        raw = photo(*p["at"], p["half"], a.fetch, a.flight)
        panels = [("photo", "the photo (IPR Praha, CC BY 4.0, flight: %s)" % a.flight, raw.resize((W, W)), [])]
        (x0, y0), far = p["at"], p["half"] + MARGIN + 60
        for name, doc in docs:
            if p["slug"] not in doc:
                continue
            rec = doc[p["slug"]]
            n = judge(rec, sv, p)
            table.setdefault(p["slug"], {})[name] = n
            panels.append((slug(name), f"{name} ({rec['build']})", draw(raw, rec, p, sv.road((x0 - far, y0 - far, x0 + far, y0 + far))[0]), words(n)))
        path = sheet(p, panels, a.out)
        print(f"lane_ribbons: {os.path.relpath(path, ROOT)}")
        for name, n in table.get(p["slug"], {}).items():
            print(f"  {name}: {'; '.join(words(n))}")
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "numbers.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
