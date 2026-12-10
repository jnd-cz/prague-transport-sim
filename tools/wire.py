# SPDX-License-Identifier: AGPL-3.0-or-later
"""The contact wire's height over the rail heads, in the build: src/wire.js's rule as it stands, in Python (#1059, #71).

The page derives it at every start along one line's route (src/buildings.js bridgeWire, src/wire.js). For the city's
tiles it is the build's (tools/edge_wire.py), over every track at once: `Ceilings` holds the structures' points over
the tracks and lifts the undersides that leave less than the posted or legal clearance, `make_wire` reads the low
points along every track and answers the wire's height anywhere, `headroom_at` the clearance posted near a place.
The constants, the cells and the order of every step are src/wire.js's: tools/test_wire_build.py runs both on the same
inputs and holds the results together. What each number is and where it comes from is said there, once.
"""
import math
from collections import OrderedDict

COLLECTOR = 1.0
WIRE_FROM = 3.6
WIRE_UNDER = 0.15
WIRE_MIN = 3.9
WIRE_GRADE = 1 / 250
CLEARANCE = 4.2
CLEAR_MARGIN, SLAB_LEFT = 0.1, 0.3
LIFT_REACH = 12
TOP_NEAR = 0.45
HEADROOM_REACH = 20
SAME_LEVEL = 3
LOW_STEP, BESIDE = 0.5, 6
CELL = 0.5
PLACE = 60          # m: low points, and lifted ones, this near each other are one place
LIFT_CELL = 16


def jsround(v):
    """JavaScript's Math.round: halves go up."""
    return math.floor(v + 0.5)


def cell(v, size=CELL):
    return math.floor(v / size)


def headroom_at(ways):
    """The clearance posted near a place: `ways` [{p: [[x, y], ...], mh}]; the answer the highest of the ways within
    HEADROOM_REACH m, or 0."""
    boxes = []
    for w in ways or []:
        p = w.get("p") or []
        if not (w.get("mh") or 0) > 0 or len(p) < 2:
            continue
        boxes.append((w["mh"], p, min(q[0] for q in p) - HEADROOM_REACH, max(q[0] for q in p) + HEADROOM_REACH,
                      min(q[1] for q in p) - HEADROOM_REACH, max(q[1] for q in p) + HEADROOM_REACH))

    def at(x, y):
        mh = 0
        for wmh, p, x0, x1, y0, y1 in boxes:
            if wmh <= mh or x < x0 or x > x1 or y < y0 or y > y1:
                continue
            for i in range(len(p) - 1):
                ex, ey = p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1]
                u = max(0.0, min(1.0, ((x - p[i][0]) * ex + (y - p[i][1]) * ey) / max(ex * ex + ey * ey, 1e-9)))
                if math.hypot(p[i][0] + u * ex - x, p[i][1] + u * ey - y) <= HEADROOM_REACH:
                    mh = wmh
                    break
        return mh
    return at


def measured_at(places):
    """The clearance measured over the rails at a place (data/truth.json `measuredClearances`, #1059): `places`
    [{x, y, reach, rail}]; the answer the structure's underside over the rail (m) of the place within its reach, or 0."""
    P = [(p["x"], p["y"], p.get("reach") or 15.0, p["rail"]) for p in places or () if (p.get("rail") or 0) > 0]

    def at(x, y):
        for px, py, r, h in P:
            if math.hypot(px - x, py - y) <= r:
                return h
        return 0
    return at


class Ceilings:
    """The structures' points over the tracks by CELL m cell, each once to 0.1 m in plan and 5 cm in height. A point is
    [x, y, its height as lifted, the rail under it, its height in the model]."""

    def __init__(self):
        self.cells = OrderedDict()     # (ix, iy) -> [points], in the order the cells were first met, as the page's Map
        self.seen = set()
        self.count = 0
        self.lifted = []

    def add(self, x, y, z, zr=math.nan):
        key = (jsround(x * 10), jsround(y * 10), jsround(z * 20))
        if key in self.seen:
            return
        self.seen.add(key)
        self.cells.setdefault((cell(x), cell(y)), []).append([x, y, z, zr, z])
        self.count += 1

    def _near(self, x, y, r):
        for ix in range(cell(x - r), cell(x + r) + 1):
            for iy in range(cell(y - r), cell(y + r) + 1):
                c = self.cells.get((ix, iy))
                if c:
                    yield c

    def highest(self, x, y, r):
        """The highest point of the models within r m of (x, y) in plan, or None."""
        top = None
        for c in self._near(x, y, r):
            for p in c:
                if (top is None or p[4] > top) and math.hypot(p[0] - x, p[1] - y) <= r:
                    top = p[4]
        return top

    def lift(self, posted, measured=None):
        """The undersides lifted to the clearance: one clearance for the points that touch (cells within 1 m of each
        other), the highest posted near any of them or CLEARANCE; a point lower over its rail than that, CLEAR_MARGIN
        and the wire's gap comes up to it, or to SLAB_LEFT m under the model's top over it. Where a clearance was
        measured near any of them (`measured(x, y)`: the underside over the rail, measured_at), the model is low there as
        a whole: all its points come up by as much as brings its lowest over its rail to the height measured (`shift`),
        the margin and the gap left out, and the wire hangs WIRE_UNDER under it (Královka's footbridge: the model's
        underside 3.61 m over the rails and its top 4.13 m, measured 4.15 m, the survey's walkway on it 4.37 m; #1059).
        Returns `lifted`."""
        self.lifted = []
        done = set()
        for k0 in list(self.cells):
            if k0 in done:
                continue
            done.add(k0)
            cells, stack, mh, me = [], [k0], 0, 0
            while stack:
                k = stack.pop()
                c = self.cells[k]
                ix, iy = cell(c[0][0]), cell(c[0][1])
                cells.append(c)
                mh = max(mh, posted((ix + 0.5) * CELL, (iy + 0.5) * CELL))
                if measured:
                    me = max(me, measured((ix + 0.5) * CELL, (iy + 0.5) * CELL))
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        n = (ix + dx, iy + dy)
                        if n in self.cells and n not in done:
                            done.add(n)
                            stack.append(n)
            if me:
                shift = max((p[3] + me - p[4] for c in cells for p in c if p[3] == p[3]), default=0.0)
                if shift > 0.005:
                    for c in cells:
                        for p in c:
                            p[2] = p[4] + shift
                            if p[3] == p[3]:
                                self.lifted.append({"x": p[0], "y": p[1], "zr": p[3], "from": p[4], "z": p[2], "to": p[2],
                                                    "mh": me, "shift": shift})
                continue
            mh = mh or CLEARANCE
            for c in cells:
                for p in c:
                    zr, z0 = p[3], p[4]
                    if zr != zr:
                        continue
                    to = zr + max(mh + CLEAR_MARGIN, WIRE_MIN) + WIRE_UNDER
                    if z0 >= to:
                        continue
                    z = min(to, self.highest(p[0], p[1], TOP_NEAR) - SLAB_LEFT)
                    if z > z0 + 0.005:
                        p[2] = z
                        self.lifted.append({"x": p[0], "y": p[1], "zr": zr, "from": z0, "z": z, "to": to, "mh": mh})
        return self.lifted

    def lowest(self, x, y, z0, z1, r=COLLECTOR):
        """The lowest point within r m of (x, y) in plan between the heights z0 and z1, or None."""
        low = None
        for c in self._near(x, y, r):
            for p in c:
                z = p[2]
                if z0 <= z <= z1 and (low is None or z < low) and math.hypot(p[0] - x, p[1] - y) <= r:
                    low = z
        return low


class Wire:
    """`make_wire`'s answer: `over(x, y, zr)`, `low`, `drops`, `impossible`, `lifts`, `lift_at`, `lift_near`."""

    def __init__(self, normal, ceilings):
        self.normal, self.ceilings = normal, ceilings
        self.low, self.boxes, self.drops, self.impossible, self.lifts = [], [], [], [], []
        self._lifts, self._near = [], {}

    def over(self, x, y, zr):
        h = self.normal
        for points, x0, x1, y0, y1 in self.boxes:
            if x < x0 or x > x1 or y < y0 or y > y1:
                continue
            for p in points:
                if abs(p["zr"] - zr) > SAME_LEVEL + 0.08 * (abs(p["x"] - x) + abs(p["y"] - y)):
                    continue
                d = math.hypot(p["x"] - x, p["y"] - y)
                v = p["h"] + d * WIRE_GRADE
                if d < BESIDE:
                    v = max(WIRE_MIN, min(v, p["zr"] + p["h"] - zr + d * WIRE_GRADE))
                if v < h:
                    h = v
        return h

    def lift_near(self, x0, y0, x1, y1):
        return any(x1 >= d["x0"] - LIFT_REACH and x0 <= d["x1"] + LIFT_REACH and y1 >= d["y0"] - LIFT_REACH and y0 <= d["y1"] + LIFT_REACH
                   for d in self._lifts)

    def lift_at(self, x, y):
        if not self._near:
            return None
        best, bd = None, LIFT_REACH
        for ix in range(cell(x - LIFT_REACH, LIFT_CELL), cell(x + LIFT_REACH, LIFT_CELL) + 1):
            for iy in range(cell(y - LIFT_REACH, LIFT_CELL), cell(y + LIFT_REACH, LIFT_CELL) + 1):
                for p in self._near.get((ix, iy), ()):
                    d = math.hypot(p["x"] - x, p["y"] - y)
                    if d <= bd:
                        bd, best = d, p
        return best


def low_points(tracks, ceilings, normal):
    """Each track read every LOW_STEP m for what stands over its collector: [{x, y, zr, h, under}] where the wire is lower
    than normal. A track is {smooth: [[x, y], ...], z: [...]}."""
    low = []
    if not ceilings.count:
        return low
    # (the tracks' stretches near no structure are passed by their 8 m cells: 364 km of the city's track is read in
    # seconds, not minutes; the page reads one line's)
    coarse = {(cell(ix * CELL, 8.0), cell(iy * CELL, 8.0)) for ix, iy in ceilings.cells}
    for t in tracks:
        sm, zs = t["smooth"], t["z"]
        for i in range(len(sm)):
            a, b = sm[i], sm[min(i + 1, len(sm) - 1)]
            za, zb = zs[i], zs[min(i + 1, len(sm) - 1)]
            cx, cy = cell(a[0], 8.0), cell(a[1], 8.0)
            cx1, cy1 = cell(b[0], 8.0), cell(b[1], 8.0)
            if not any((u, v) in coarse for u in range(min(cx, cx1) - 1, max(cx, cx1) + 2) for v in range(min(cy, cy1) - 1, max(cy, cy1) + 2)):
                continue
            n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / LOW_STEP))
            for k in range(n):
                u = k / n
                x, y, zr = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, za + (zb - za) * u
                c = ceilings.lowest(x, y, zr + WIRE_FROM, zr + normal + WIRE_UNDER)
                if c is None:
                    continue
                h = max(WIRE_MIN, c - zr - WIRE_UNDER)
                if h < normal - 0.005:
                    low.append({"x": x, "y": y, "zr": zr, "h": h, "under": c - zr})
    return low


def r2(v):
    return jsround(v * 100) / 100


def make_wire(tracks, ceilings, normal):
    """The wire over every track of `tracks` under `ceilings` (as lifted); `normal` its height where nothing is over it."""
    W = Wire(normal, ceilings)
    low = low_points(tracks, ceilings, normal)
    places = []
    for p in low:
        d = next((q for q in places if math.hypot(q["x"] - p["x"], q["y"] - p["y"]) < PLACE), None)
        if d is None:
            d = {"x": p["x"], "y": p["y"], "wire": p["h"], "under": p["under"], "points": []}
            places.append(d)
        d["points"].append(p)
        if p["under"] < d["under"]:
            d.update(x=p["x"], y=p["y"], wire=p["h"], under=p["under"])

    def shown(d):
        return {"x": jsround(d["x"]), "y": jsround(d["y"]), "wire": r2(d["wire"]), "under": r2(d["under"]), "points": len(d["points"]),
                "reach": jsround((normal - d["wire"]) / WIRE_GRADE)}
    impossible = [d for d in places if d["under"] < WIRE_MIN + WIRE_UNDER]
    out = {id(p) for d in impossible for p in d["points"]}
    W.low = [p for p in low if id(p) not in out]
    for d in places:
        if any(d is q for q in impossible):
            continue
        R = max(BESIDE, *((normal - p["h"]) / WIRE_GRADE for p in d["points"]))
        W.boxes.append((d["points"], min(p["x"] for p in d["points"]) - R, max(p["x"] for p in d["points"]) + R,
                        min(p["y"] for p in d["points"]) - R, max(p["y"] for p in d["points"]) + R))
        W.drops.append(shown(d))
    W.impossible = [shown(d) for d in impossible]
    one = set()
    for p in ceilings.lifted:
        d = next((q for q in W._lifts if math.hypot(q["x"] - p["x"], q["y"] - p["y"]) < PLACE), None)
        if d is None:
            d = {"x": p["x"], "y": p["y"], "from": math.inf, "to": math.inf, "mh": p["mh"], "points": 0, "x0": p["x"], "x1": p["x"], "y0": p["y"], "y1": p["y"]}
            W._lifts.append(d)
        d["points"] += 1
        if p["from"] - p["zr"] < d["from"]:
            d.update({"x": p["x"], "y": p["y"], "from": p["from"] - p["zr"], "mh": p["mh"]})
        d["to"] = min(d["to"], p["z"] - p["zr"])
        d["x0"], d["x1"], d["y0"], d["y1"] = min(d["x0"], p["x"]), max(d["x1"], p["x"]), min(d["y0"], p["y"]), max(d["y1"], p["y"])
        m = (math.floor(p["x"]), math.floor(p["y"]))
        if m in one:
            continue
        one.add(m)
        W._near.setdefault((cell(p["x"], LIFT_CELL), cell(p["y"], LIFT_CELL)), []).append(p)
    W.lifts = [{"x": jsround(d["x"]), "y": jsround(d["y"]), "from": r2(d["from"]), "to": r2(d["to"]), "mh": d["mh"], "points": d["points"]} for d in W._lifts]
    return W


def over_many(W, xs, ys, zrs):
    """`W.over` at many places at once (numpy arrays): the same terms, a box's points against the places inside it."""
    import numpy as np
    xs, ys, zrs = (np.asarray(v, float) for v in (xs, ys, zrs))
    h = np.full(len(xs), float(W.normal))
    for points, x0, x1, y0, y1 in W.boxes:
        m = np.flatnonzero((xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1))
        if not len(m):
            continue
        P = np.array([[p["x"], p["y"], p["zr"], p["h"]] for p in points])
        for s in range(0, len(m), 2000):     # (in slices: a place's points against 2,000 places at a time)
            k = m[s:s + 2000]
            dx, dy = xs[k, None] - P[None, :, 0], ys[k, None] - P[None, :, 1]
            d = np.hypot(dx, dy)
            v = P[None, :, 3] + d * WIRE_GRADE
            beside = np.maximum(WIRE_MIN, np.minimum(v, P[None, :, 2] + P[None, :, 3] - zrs[k, None] + d * WIRE_GRADE))
            v = np.where(d < BESIDE, beside, v)
            v = np.where(np.abs(P[None, :, 2] - zrs[k, None]) > SAME_LEVEL + 0.08 * (np.abs(dx) + np.abs(dy)), np.inf, v)
            h[k] = np.minimum(h[k], v.min(axis=1))
    return h


class Segments:
    """Line segments with their ends' heights on a grid: src/worldMesh.js SegmentIndex's `within`, `heightAt`, `lowest`."""

    def __init__(self, size=10):
        self.size, self.map = size, {}

    def add(self, a, b, za=0.0, zb=0.0):
        seg = (a[0], a[1], b[0], b[1], za, zb)
        for i in range(cell(min(a[0], b[0]), self.size), cell(max(a[0], b[0]), self.size) + 1):
            for j in range(cell(min(a[1], b[1]), self.size), cell(max(a[1], b[1]), self.size) + 1):
                self.map.setdefault((i, j), []).append(seg)

    def _segs(self, x, y):
        ci, cj = cell(x, self.size), cell(y, self.size)
        for i in range(ci - 1, ci + 2):
            for j in range(cj - 1, cj + 2):
                yield from self.map.get((i, j), ())

    @staticmethod
    def _d2(e, x, y):
        dx, dy = e[2] - e[0], e[3] - e[1]
        t = max(0.0, min(1.0, ((x - e[0]) * dx + (y - e[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
        return (e[0] + dx * t - x) ** 2 + (e[1] + dy * t - y) ** 2, t

    def within(self, x, y, r):
        return any(math.sqrt(self._d2(e, x, y)[0]) < r for e in self._segs(x, y))

    def height_at(self, x, y, r):
        best, z = r * r, None
        for e in self._segs(x, y):
            d, t = self._d2(e, x, y)
            if d < best:
                best, z = d, e[4] + (e[5] - e[4]) * t
        return z

    def lowest(self, x, y, r):
        z = None
        for e in self._segs(x, y):
            low = min(e[4], e[5])
            if z is not None and low >= z:
                continue
            if self._d2(e, x, y)[0] <= r * r:
                z = low
        return z


REACH = COLLECTOR + 0.1   # m: a model's point this near a track in plan is over its collector (src/buildings.js bridgeWire)
SCAN = 0.5                # m: a model's triangle is halved down to this
TOP_OVER = 30             # m over the rails: how far up the models are read for their tops
TRACK_REACH = 6           # m: a point this near a track has that track's rail under it (src/world.js)


def scan(ceilings, own, near, a, b, c):
    """A model's triangle's points over a track, into `ceilings`: src/buildings.js bridgeWire's `scan`. `own`: the
    tracks' Segments (10 m cells, with heights), `near`: the same in 4 m cells."""
    stack = [(a, b, c)]
    while stack:
        a, b, c = stack.pop()
        cx, cy = (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3
        r = math.sqrt(max((a[0] - cx) ** 2 + (a[1] - cy) ** 2, (b[0] - cx) ** 2 + (b[1] - cy) ** 2, (c[0] - cx) ** 2 + (c[1] - cy) ** 2)) + REACH
        if r <= 9:
            low = own.lowest(cx, cy, r)
            if low is None or max(a[2], b[2], c[2]) <= low + WIRE_FROM:
                continue
        lab, lbc, lca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        m = max(lab, lbc, lca)
        if m <= SCAN:
            for p in (a, b, c):
                if not near.within(p[0], p[1], REACH):
                    continue
                zr = own.height_at(p[0], p[1], TRACK_REACH)
                if zr is not None and zr + WIRE_FROM < p[2] < zr + TOP_OVER:
                    ceilings.add(p[0], p[1], p[2], zr)
            continue

        def mid(p, q):
            return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2)
        # (pushed in reverse: the page's recursion takes the first half first, and a point is kept by who adds it first)
        if m == lab:
            d = mid(a, b)
            stack.extend(((d, b, c), (a, d, c)))
        elif m == lbc:
            d = mid(b, c)
            stack.extend(((a, d, c), (a, b, d)))
        else:
            d = mid(c, a)
            stack.extend(((d, b, c), (a, b, d)))
