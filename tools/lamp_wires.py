# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which of the archive's lamps hang on a wire across the street, and which would stand as a column in the roadway (#1089).

    python -P -E tools/lamp_wires.py            # the counts, and the rule held against the orthophoto's reading
    python -P -E tools/lamp_wires.py --check    # the wires in data/tiles: each end on a drawn wall (exit 1 where one is not, or with no wire at all)
    python -P -E tools/lamp_wires.py --dark [--out FILE.json]   # the places that stay unlit, by street and quarter

tools/lamp_types.py asks decide() before its rules by place. The maintainer, 27 December 2026: in Revoluční the lamps stood
in the middle of the street, where they hang on wires between the houses. The rule agreed the same day: hung where a record says
so, else left out and counted, for no column stands in a roadway.

**What tells it.** The archive's point has a code and nothing else, so three other records do, in this order:

- `gone`     the orthophoto's reading (raw/lamp-reading, #1542; checked tiers only) sees no lamp there, nor one near that is this
             point's: none, and no light
- `off`      it sees the lamp stand off its point, 1 to 6 m away (a median 2.8 m): none drawn at the point, its light kept (`light`)
- `read`     it sees one hung on a wire
- `wall`     the archive's code "on a building" (606561) more than CLEAR m inside a roadway
- `hook`     a point more than EDGE m inside a roadway with one of the lighting company's hooks on a house within HOOK m (the map
             service's answers, raw/dtm-ti-wms: 1,569 hooks). Of the lamps in a roadway within 3 km of the centre 78 % have one, of those on
             a pavement 2 %. Of 89 such lamps whose form the reading tells, 85 hang
- `photo`    data/truth.json `streetLamps` says `span` for the street, by a photo
- `roadway`  more than CLEAR m inside a roadway or within RAIL m of a track's middle, on no support, none of the above, and the reading
             has not seen it stand: no lamp drawn, its light kept (`light`), counted
- `nowire`   it hangs, and no two walls drawn within LONGEST m of each other hold a wire over it: the same

**A lamp left out still lights the street**, everywhere but where the reading shows none (the maintainer, 28 December 2026, on PR
#1588's count: without it 177 of these points had no lit lamp within DARK m). So `roadway`, `nowire` and `off` are written as `light`:
nothing is drawn, and the light of a hung lamp falls from over the point (src/lampModels.js). Nobody has seen the first two, and 13 % of
the lamps read near the tracks were gone, so some light a place that is dark today. At `off` the reading shows the lamp, a few metres
from the archive's point: PR #1588's count took these 70 for gone with the 208 where it shows none, which left 36 places unlit, 19 of them
beside a lamp that stands. `gone` and a second record of a lamp (`same`) are `none` and give no light.
`python -P -E tools/lamp_wires.py --dark` lists the places that stay unlit: a point of `gone` with nothing lit within DARK m.

One the reading saw stand keeps the type of the rules by place: a column on a strip the survey does not part from the roadway.
None of the 441 such lamps without a hook hangs.

**The wire** is the shortest line from house to house over the point, which is the one square across the street; one from a hook,
or to one, goes before it. **Its ends lie on walls the page draws**: the tiles' own buildings (tools/tile_objects.py) cut level ENDS m
over the street, where the wire is tied. A hook holds one where such a wall is within SNAP m of it. A house that is drawn lower, or
not at all, holds none, and a wire over a lower house's roof or through a corner is none either. `python -P -E tools/lamp_wires.py --check`
holds the built tiles to it: each end within OFF_WALL m of a drawn wall, or it fails.

**One lamp or two:** the archive has one point a wire. In narrow streets it lies in the wire's middle,
in wide ones at a third (Vodičkova 0.25, Jindřišská 0.33, Ječná 0.35 of the length), and there the maintainer's photos, the
reading and the survey's points show the second lamp as far from the other end: of 172 such wires 32 have something seen across, of
295 with the point in the middle 4. So a point nearer an end than TWO of the length gets its fellow. The maintainer, 27 December
2026: pairs in Spálená, Lazarská, Vodičkova, Ječná and Revoluční, single ones in the middle in Lidická, both as the points have
it; of the 111 wires over tram tracks 101 have two. Points of one wire are one record. The share is taken between the houses'
outlines on the map, which the points follow closer than the walls drawn.

**Not settled here:** lamps let into a structure. On Trojský most they sit under the arches (the maintainer): of the archive's 98 points
there the 67 in a tram's way are left out, the others go by the rules by place until each such place is looked at.

`wire` of a record: [x, y, x, y] of its ends and the share of the length at which each lamp hangs; the drawing: src/lampModels.js.
"""
import gzip
import json
import math
import os
import sys
from collections import Counter

import numpy as np
import shapely
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READING = os.path.join("raw", "lamp-reading", "lamps.json.gz")
HOOKS = (os.path.join("raw", "dtm-ti-wms", "scan.json"), os.path.join("raw", "dtm-ti-wms", "supports.json"))

WAY = ("road", "tram", "parking", "cycle")     # the survey's surfaces a roadway is made of (data/city.dtm.json `c`)
UNDER = ("road", "tram")                       # ... and those a lamp there stands on
OFF = ("island", "median", "platform", "sidewalk", "green", "paved", "stairs")   # what lies over them where both are drawn
EDGE = 0.5      # m inside a roadway: a lamp with a hook near (of 29 at 0.5 to 1 m the 8 read all hang)
CLEAR = 1.0     # m inside a roadway: one without
RAIL = 1.6      # m from a track's middle: in a tram's way, whatever surface the survey has there (Trojský most: none)
HOOK = 18.0     # m from a hook: 16, 18 and 20 m give 632, 637 and 637 lamps within 3 km of the centre
FOOT = 1.0      # m from a support or a house: it stands by that, not in the roadway
REACH = 36.0    # m from a lamp to the house its wire is tied to
BESIDE = 1.5    # m off a wire: a point of the same one
APART = 2.5     # m along a wire: two lamps, not one recorded twice
TWO = 0.40      # of a wire's length: a point nearer an end has a second lamp across
SNAP = 2.5      # m between a hook and the wall of the house it is drawn on
ENDS = 9.06     # m over the ground under the lamp a wire is tied (src/lampModels.js DIM: spanHigh + spanBar's axis + spanSag)
STEEP = 0.3     # of a face's normal, upright: a wall, not a roof
OFF_WALL = 0.1  # m: an end farther from every drawn wall hangs in the air (--check; a tile's corners are kept to 0.01 m)
LONGEST = 45.0  # m: a wire from house to house (Revoluční's are 24, Ječná's 25)
TIED = 6.0      # m a wire may be longer for each end on a known hook
LOW = 3.0       # m over the ground: a house drawn there and not at ENDS is too low to hold a wire
ASLANT = 1.5    # of the least way across from house to house, low ones too: a wire is no longer, or it runs along the street
TURNS = 24      # ways a wire is tried: every 7.5 degrees
UNSEEN = "light"   # the type of a lamp left out whose light is kept: no body, no wire at its point (src/lampModels.js)
DARK = 25.0     # m: a point left out with no lit lamp nearer is a dark place (a street's lamps stand a median 22 m apart, #1089)
NEAR = 30.0     # m from a track's middle: a dark place a driver sees
STREET, QUARTER = 40.0, 1500.0   # m to a named street's line and to a quarter's node: a place's name, as the page gives it (src/review.js)


def load(path):
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def needed(path, root=ROOT):
    """The path of a pinned input the rule cannot go without; the build stops where it is missing. Without the reading the rule
    ran on in silence and left out 762 lamps as `roadway`, not 385 (the review of PR #1588)."""
    if not os.path.exists(os.path.join(root, path)):
        sys.exit(f"no {path.replace(os.sep, '/')}: the hanging street lamps are decided by it (tools/lamp_wires.py, #1089). Fetch the pinned "
                 "inputs: python -I tools/snapshot.py fetch")
    return os.path.join(root, path)


def hooks_of(root=ROOT):
    """The lighting company's hooks on houses, (x, y) in the city frame."""
    import ti_supports as T
    from geo import Frame
    got = []
    for path, part in zip(HOOKS, (lambda d: d["found"], lambda d: d.get("gaps", {}).get("found", {}))):
        got += [(r["e"], r["n"]) for r in part(load(needed(path, root))).values() if T.what(r) == "hook"]
    f, out = Frame(), {}
    for e, n in got:
        x, y = (float(v) for v in f.from_jtsk(e, n))
        out.setdefault((round(x), round(y)), (x, y))   # (one hook answered from two places)
    return list(out.values())


def reading_of(root=ROOT):
    """{id of an archive's point: `span`, `stands`, `off` or `gone`} of the reading's checked tiers. `gone` only where every reader sees none: of the lamps
    gone for one of two the blind check has 15 of 19 standing or in doubt (#1656). One the third reader settled as gone is left to tools/lamp_changes.py, which
    keeps it where its street would go dark."""
    from lamp_reading import agreed_gone
    out = {}
    for r in load(needed(READING, root))["lamps"]:
        if r.get("unchecked"):
            continue
        # (one read off its point, ["off", x, y], stands elsewhere: at its own point there is none, and its light falls there all the same)
        word = ("span" if r.get("form") == "span" else "stands" if r["stands"] == "there" else None if r["stands"] == "?" or r["stands"] == "none" and (not agreed_gone(r) or r.get("third"))
                else "gone" if r["stands"] == "none" else "off")
        if word:
            for i in [r["id"], *(r.get("also") or [])]:
                out[i] = word
    return out


def houses_of(root=ROOT):
    """The outlines of the houses, as src's buildings are drawn from (tools/tile_objects.py)."""
    import city_osm
    return [shapely.Polygon(b["p"]) for b in city_osm.city_buildings(root) if len(b["p"]) >= 3]


class Surfaces:
    """The survey's surfaces at street level: how far inside a roadway a point lies."""

    def __init__(self, areas):
        keep = [(a["c"], shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", ()) if len(h) > 2]))
                for a in areas if a["l"] == 0 and a["c"] in WAY + OFF and len(a["r"]) > 2]
        self.kind = np.array([c for c, _ in keep], dtype=object)
        self.shape = shapely.make_valid(np.array([p for _, p in keep], dtype=object)) if keep else np.array([], dtype=object)
        self.tree = shapely.STRtree(self.shape)

    def inside(self, xy, most=3.0):
        """m from each point to the edge of the roadway it lies in, `most` at most; None where it lies in none."""
        out = [None] * len(xy)
        if not len(xy) or not len(self.shape):
            return out
        P, on = shapely.points(np.asarray(xy, float)), [set() for _ in range(len(xy))]
        for i, j in self.tree.query(P, predicate="intersects").T:
            on[i].add(self.kind[j])
        for i, s in enumerate(on):
            if not s & set(UNDER) or s & set(OFF):
                continue
            box = P[i].buffer(most)
            near = self.tree.query(box, predicate="intersects")
            way = shapely.union_all([self.shape[j] for j in near if self.kind[j] in WAY])
            off = [self.shape[j] for j in near if self.kind[j] in OFF]
            out[i] = float(min(shapely.distance(P[i], shapely.difference(box, way)) if not way.covers(box) else most,
                               shapely.distance(P[i], shapely.union_all(off)) if off else most, most))
        return out


class Walls:
    """The walls of the houses as the tiles draw them (tools/tile_objects.py, bridge models left out), cut level at a height."""

    def __init__(self, index, root=ROOT):
        self.root, self.T, (self.E0, self.N0) = root, index["tile"], index["origin"]
        self.tiles, self.held = {(t["e"], t["n"]): t for t in index["tiles"] if "buildings" in t}, {}
        if not self.tiles:
            sys.exit("data/tiles.json has no buildings, which the hanging lamps' wires are tied to: python -P -E tools/tile_objects.py first")

    def _faces(self, key):
        """A tile's steep triangles: (their corners (n, 3, 3), the least and the most of each)."""
        import tile_file
        if key not in self.held:
            V = np.zeros((0, 3, 3))
            if key in self.tiles:
                h, blob = tile_file.unpack(tile_file.layer_blob(self.tiles[key], "buildings", self.root))
                V = (np.frombuffer(blob, "<i2").reshape(-1, 3) * h["q"] + np.array(h["o"])).reshape(-1, 3, 3)
                house = np.repeat(np.array(h.get("k") or [0] * len(h["b"])) == 0, np.array(h["b"]) // 3)
                N = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
                size = np.linalg.norm(N, axis=1)
                V = V[house & (size > 1e-6) & (np.abs(N[:, 2]) < STEEP * size)]
            self.held[key] = (V, V.min(axis=1), V.max(axis=1))
        return self.held[key]

    def __call__(self, p, z, reach):
        """The walls' lines at the height `z` within `reach` m of `p`, (n, 2, 2). A house is in the tile of its middle: the
        eight round the point's are asked too."""
        e, n = int(math.floor((p[0] + self.E0) / self.T)), int(math.floor((p[1] + self.N0) / self.T))
        got = []
        for key in ((e + i, n + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
            V, lo, hi = self._faces(key)
            V = V[(lo[:, 0] < p[0] + reach) & (hi[:, 0] > p[0] - reach) & (lo[:, 1] < p[1] + reach) & (hi[:, 1] > p[1] - reach) & (lo[:, 2] < z) & (hi[:, 2] > z)]
            if len(V):
                got.append(cut_level(V, z))
        return np.concatenate(got) if got else np.zeros((0, 2, 2))


def cut_level(V, z):
    """The lines in which the triangles V (n, 3, 3) cross the height `z`, (m, 2, 2)."""
    a, b = V, V[:, [1, 2, 0]]
    over = a[:, :, 2] > z
    crosses = over != np.roll(over, -1, axis=1)
    V, a, b, crosses = (q[crosses.sum(axis=1) == 2] for q in (V, a, b, crosses))
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (z - a[:, :, 2]) / (b[:, :, 2] - a[:, :, 2])
        q = a[:, :, :2] + s[:, :, None] * (b[:, :, :2] - a[:, :, :2])
    return q[crosses].reshape(-1, 2, 2)


def nearest_on(p, S):
    """(m from `p` to the nearest of the lines S, the point there); (inf, None) without one."""
    if not len(S):
        return math.inf, None
    d = S[:, 1] - S[:, 0]
    s = np.clip(((p - S[:, 0]) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-9), 0, 1)
    at = S[:, 0] + s[:, None] * d
    far = np.hypot(*(at - p).T)
    return float(far.min()), at[far.argmin()]


def first_on(p, u, S, most=REACH):
    """m from `p` the way `u` to the first of the lines S, None past `most`."""
    if not len(S):
        return None
    d, v = S[:, 1] - S[:, 0], S[:, 0] - p
    n = u[0] * d[:, 1] - u[1] * d[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t, s = (v[:, 0] * d[:, 1] - v[:, 1] * d[:, 0]) / n, (v[:, 0] * u[1] - v[:, 1] * u[0]) / n
    t = t[(np.abs(n) > 1e-9) & (s >= -1e-6) & (s <= 1 + 1e-6) & (t > 0.05) & (t <= most)]
    return float(t.min()) if len(t) else None


class Town:
    """What a wire is tied to, the houses drawn and the hooks on them, and the tram tracks no column may stand on. `walls(p, z,
    reach)`: the drawn walls' lines at a height (Walls), `ground(xs, ys)`: the height of the ground as the tiles draw it."""

    def __init__(self, houses, hooks, tracks=(), walls=None, ground=None):
        self.walls, self.ground = walls, ground
        ok = [h if h.is_valid else shapely.make_valid(h) for h in houses]
        self.houses, self.htree = np.array(ok, dtype=object), shapely.STRtree(ok)
        self.hooks = np.asarray(hooks, float).reshape(-1, 2)
        self.ktree = cKDTree(self.hooks) if len(self.hooks) else None
        self.rails = shapely.STRtree([shapely.LineString(t) for t in tracks if len(t) > 1])

    def rail_near(self, xy):
        """m from each point to the nearest track's middle."""
        if not len(self.rails) or not len(xy):
            return np.full(len(xy), np.inf)
        return self.rails.query_nearest(shapely.points(np.asarray(xy, float)), return_distance=True, all_matches=False)[1]

    def hook_near(self, xy):
        """m from each point to the nearest hook."""
        return self.ktree.query(np.asarray(xy, float).reshape(-1, 2))[0] if self.ktree is not None and len(xy) else np.full(len(xy), np.inf)

    def house_near(self, p):
        j = self.htree.nearest(shapely.Point(p)) if len(self.houses) else None
        return math.inf if j is None else float(self.houses[j].distance(shapely.Point(p)))

    def outline(self, p, u):
        """m from `p` the way `u` to the first house's outline on the map, whatever its height; None past REACH."""
        line = shapely.LineString([p, np.asarray(p) + u * REACH])
        d = [shapely.distance(shapely.Point(p), line.intersection(self.houses[j])) for j in self.htree.query(line, predicate="intersects")]
        return float(min(d)) if d else None

    def end(self, p, u, S, low):
        """The end of a wire from `p` the way `u` on one of the walls S: (the point, whether a hook holds it, m from `p` to the
        house's outline there, else to the wall); None where nothing holds it. `low`: the walls nearer the ground."""
        best = None
        for k in self.ktree.query_ball_point(p, REACH) if self.ktree is not None else ():   # (a hook within 8 degrees of the way)
            v = self.hooks[k] - p
            d = float(np.hypot(*v))
            if d > 1 and float(v @ u) / d > 0.990 and (best is None or d < best[0]):
                best = (d, v / d, self.hooks[k])
        at = tied = None
        if best is not None:   # (on the wall as drawn, the hook up to SNAP m before or behind it, or beside its corner)
            d = first_on(p, best[1], S)
            if d is not None and abs(d - best[0]) <= SNAP:
                at, tied = p + best[1] * d, True
            else:
                off, q = nearest_on(best[2], S)
                if off <= SNAP and np.hypot(*(q - p)) > 1:
                    at, tied = q, True
        if at is None:
            d = first_on(p, u, S)
            if d is None:
                return None
            at, tied = p + u * d, False
        d = float(np.hypot(*(at - p)))
        out = self.outline(p, (at - p) / d)
        if not tied and least(out, first_on(p, u, low)) < d - SNAP:
            return None   # (over a lower house to one behind it)
        return at, tied, out if out is not None and abs(out - d) <= SNAP else d

    def wire(self, p):
        """[x, y, x, y, share, middle]: the ends of the wire over `p`, where on it `p` hangs and where the middle between the
        houses' outlines is; None where nothing holds one."""
        p = np.asarray(p, float)
        z = float(self.ground(p[:1], p[1:])[0]) + ENDS
        S = self.walls(p, z, REACH + SNAP) if math.isfinite(z) else ()
        if not len(S):
            return None
        low = self.walls(p, z - ENDS + LOW, REACH)
        tries = [np.array([math.cos(a), math.sin(a)]) for a in np.arange(TURNS) * math.pi / TURNS]
        across = min(sum(least(self.outline(p, v), first_on(p, v, low), first_on(p, v, S)) for v in (-u, u)) for u in tries)
        most = min(LONGEST, ASLANT * across)
        for k in self.ktree.query_ball_point(p, HOOK) if self.ktree is not None else ():   # (from a hook, over the lamp, across)
            v = p - self.hooks[k]
            if np.hypot(*v) > 1:
                tries.append(v / np.hypot(*v))
        best = None
        for u in tries:
            a, b = self.end(p, -u, S, low), self.end(p, u, S, low)
            if not a or not b:
                continue
            length = float(np.hypot(*(a[0] - p)) + np.hypot(*(b[0] - p)))
            cost = length - TIED * (a[1] + b[1])
            if length > (LONGEST if a[1] and b[1] else most) or best is not None and cost >= best[0] - 1e-9:
                continue
            straight = between(p, a[0], b[0], S)
            if straight:
                best = (cost, (straight[0], a[2]), (straight[1], b[2]))
        if best is None:
            return None
        a, b = sorted(best[1:], key=lambda q: (round(float(q[0][0]), 1), float(q[0][1])))   # (the western end first)
        length = float(np.hypot(*(b[0] - a[0])))
        own = float((p - a[0]) @ (b[0] - a[0])) / length ** 2
        return [*a[0].tolist(), *b[0].tolist(), own, own + (b[1] - a[1]) / 2 / length]


def least(*ways):
    return min((w for w in ways if w is not None), default=math.inf)


def between(p, a, b, S):
    """The ends of the wire from `a` to `b`, straight past `p`, at the first of the walls S it meets on each side; None where that
    is more than SNAP m before an end: it would run through a house."""
    n = float(np.hypot(*(b - a)))
    if n <= 3:
        return None
    u = (b - a) / n
    t = float((p - a) @ u)
    m, out = a + u * t, []
    for v, far in ((-u, t), (u, n - t)):
        d = least(first_on(m, v, S), far)
        if d < far - SNAP:
            return None
        out.append(m + v * d)
    return out


def shares(own, middle, length):
    """Where the lamps of a wire hang, by its points' shares, the wire's own first: one point's fellow across where it lies nearer
    an end than TWO, as far from the `middle` between the houses' outlines."""
    out = []
    for s in own:
        if all(abs(s - q) * length > APART for q in out):
            out.append(s)
    if len(out) == 1 and abs(out[0] - middle) > 0.5 - TWO:
        out.append(2 * middle - out[0])
    return sorted(out)


def decide(points, inside, town, reading, photographed=()):
    """{index: (lamp, by, wire or None)} of the points that hang or are left out. `points`: [{"id", "xy", "wall": coded on a
    building, "on": stands on a mast or by a support}], `inside`: Surfaces.inside of them, `photographed`: the indices whose
    street a photo shows with hung lamps. A point it does not name goes by the rules by place."""
    xy = np.array([q["xy"] for q in points], float).reshape(-1, 2)
    hook, rail, out, hung = town.hook_near(xy), town.rail_near(xy), {}, {}
    for i, q in enumerate(points):
        deep, word = inside[i] or 0.0, reading.get(q["id"])
        if q["on"]:
            continue
        if rail[i] <= RAIL:
            deep = max(deep, 2 * CLEAR)
        over = deep > CLEAR and town.house_near(xy[i]) > FOOT
        if word == "span":
            hung[i] = "read"
        elif q["wall"]:
            if over and word == "off":
                out[i] = (UNSEEN, "off", None)
            elif over and word != "gone":
                hung[i] = "wall"
        elif deep <= EDGE:
            continue
        elif word == "gone":
            out[i] = ("none", "gone", None)
        elif word == "off":
            out[i] = (UNSEEN, "off", None)
        elif hook[i] <= HOOK:
            hung[i] = "hook"
        elif i in photographed:
            hung[i] = "photo"
        elif over and word != "stands":
            out[i] = (UNSEEN, "roadway", None)
    wires, ends = {}, {}
    for i in sorted(hung, key=lambda i: (hook[i] > HOOK, points[i]["wall"], points[i]["id"])):   # (a wire is laid from the point whose hook is known)
        for k, (a, b) in ends.items():   # (on a wire laid before: another lamp of it, or the same once more)
            v = b - a
            n = float(np.hypot(*v))
            t = float((xy[i] - a) @ v) / n
            if 0 < t < n and abs(float(v[0] * (xy[i] - a)[1] - v[1] * (xy[i] - a)[0])) / n <= BESIDE:
                wires[k][4].append(t / n)
                out[i] = ("none", "same", None)
                break
        else:
            w = town.wire(xy[i])
            if w is None:
                out[i] = (UNSEEN, "nowire", None)
                continue
            wires[i], ends[i] = [*w[:4], [w[4]], w[5]], (np.array(w[:2]), np.array(w[2:4]))
    for i, (*e, own, middle) in wires.items():
        out[i] = ("span", hung[i], [round(v, 2) for v in e] + [round(s, 3) for s in shares(own, middle, math.dist(e[:2], e[2:4]))])
    return out


def lights(features):
    """Where light falls from once tools/lamp_types.py has named the lamps: (the places [x, y] of the lamps that give light, drawn
    or not; the points left out that give none, [(id, [x, y], rule)]). A lamp on a mast is at its mast, the lamps of a wire along
    it; a second record of a lamp (`same`) is neither."""
    lit, dark = [], []
    for g in features["groups"]:
        lamps = g.get("lamp") or ()
        wires, masts = (g.get(k) or [None] * len(lamps) for k in ("wire", "mast"))
        for k, lamp in enumerate(lamps):
            p = [float(v) for v in g["xy"][2 * k:2 * k + 2]]
            if lamp == "none":
                if g["lampBy"][k] != "same":
                    dark.append((g["id"][k], p, g["lampBy"][k]))
            elif wires[k]:
                ax, ay, bx, by, *at = wires[k]
                lit += [[ax + (bx - ax) * t, ay + (by - ay) * t] for t in at]
            elif lamp:
                lit.append(masts[k] or p)
    return lit, dark


def dark_places(features, tracks=(), names=None, stops=()):
    """The points left out that stay unlit, with no lamp that gives light within DARK m, by quarter and street: [{id, x, y, by,
    light: m to the nearest one, track: m to the nearest track's middle, street, quarter, stop: the nearest one's name, stopAway: m
    to it}]. `tracks`: their lines, `names`: data/city.names.json, whose streets are those within 120 m of a track, `stops`:
    data/city.stops.json's, for a place no street names."""
    lit, dark = lights(features)
    if not dark:
        return []
    xy = np.array([p for _, p, _ in dark], float)
    far = cKDTree(np.array(lit, float)).query(xy)[0] if lit else np.full(len(xy), np.inf)
    lines = [shapely.LineString(t) for t in tracks if len(t) > 1]
    rail = shapely.STRtree(lines).query_nearest(shapely.points(xy), return_distance=True, all_matches=False)[1] if lines else np.full(len(xy), np.inf)
    streets = [(s["n"], shapely.LineString(s["p"])) for s in (names or {}).get("streets", ()) if len(s["p"]) > 1]
    tree = shapely.STRtree([line for _, line in streets])
    out = []
    for k, (i, p, by) in enumerate(dark):
        if far[k] <= DARK:
            continue
        near = tree.query_nearest(shapely.Point(p), max_distance=STREET, all_matches=False) if streets else ()
        d, quarter = min(((math.dist(p, (q["x"], q["y"])), q["n"]) for q in (names or {}).get("places", ())), default=(math.inf, None))
        away, stop = min(((math.dist(p, s["q"]), s["name"]) for s in stops), default=(None, None))
        out.append({"id": i, "x": round(p[0], 1), "y": round(p[1], 1), "by": by, "light": None if math.isinf(far[k]) else round(float(far[k]), 1),
                    "track": None if math.isinf(rail[k]) else round(float(rail[k]), 1), "street": streets[int(near[0])][0] if len(near) else None,
                    "quarter": quarter if d <= QUARTER else None, "stop": stop, "stopAway": None if away is None else round(away)})
    return sorted(out, key=lambda r: (r["quarter"] or "~", r["street"] or "~", r["x"], r["y"]))


def faults(records, walls):
    """What is wrong with the built wires, a line each: an end in the air or a wire through a house. `records`: (the lamp's id, its
    `wire`, its `gz`)."""
    out = []
    for i, w, gz in records:
        if gz is None:
            out.append(f"{i}: a wire and no ground under the lamp")
            continue
        a, b = np.array(w[:2]), np.array(w[2:4])
        middle, z = (a + b) / 2, gz + ENDS
        S = walls(middle, z, float(np.hypot(*(b - a))) / 2 + SNAP)
        off = [nearest_on(q, S)[0] for q in (a, b)]
        if max(off) > OFF_WALL:
            out.append(f"{i} at {middle.round().tolist()}: its ends {' and '.join('over ' + str(SNAP) if d > SNAP else str(round(d, 2)) for d in off)} m from a drawn wall")
        elif between(middle, a, b, S) is None or any(np.hypot(*(p - q)) > OFF_WALL for p, q in zip(between(middle, a, b, S), (a, b))):
            out.append(f"{i} at {middle.round().tolist()}: it runs through a drawn wall")
    return out


def on_wires(groups):
    """The lamps on a wire of a tile's groups, for faults()."""
    return [(i, w, gz) for g in groups for i, w, gz in zip(g["id"], g.get("wire") or (), g["gz"]) if w]


def check(root=ROOT):
    """The wires of data/tiles held to the buildings of data/tiles; 1 where one is at fault, or where there is none."""
    import tile_file
    index = tile_file.load_index(root)
    if not index:
        sys.exit("no data/tiles.json: python -I tools/snapshot.py data-fetch")
    got = [r for t in index["tiles"] if "features" in t for r in on_wires(tile_file.read(t["name"], "features", root)[0]["groups"])]
    if not got:
        print("no wire over the street in data/tiles: built without the rule, python -P -E tools/tile_features.py builds them")
        return 1
    bad = faults(got, Walls(index, root))
    print("\n".join([*bad, f"{len(got)} wires over the street, {len(bad)} at fault"]))
    return 1 if bad else 0


def say_dark(features, out=None, root=ROOT):
    """The places that stay unlit as lines, a quarter a block; `out`: also as JSON, with each place's latitude and longitude."""
    import lamp_types
    import track_graph
    from atomic import replacing
    from geo import Frame
    graph = lamp_types.read("city.graph.json", root)
    got = dark_places(features, [track_graph.edge_points(graph, i) for i in range(len(graph["edges"]["a"]))], lamp_types.read("city.names.json", root),
                      lamp_types.read("city.stops.json", root)["stops"])
    lat, lon = Frame().ll([r["x"] for r in got], [r["y"] for r in got]) if got else ((), ())
    for r, a, b in zip(got, lat, lon):
        r["lat"], r["lon"] = round(float(a), 6), round(float(b), 6)
    print(f"{len(got)} places stay unlit: no lamp there today by the orthophoto's reading, and nothing lit within {DARK:g} m. "
          f"{sum(1 for r in got if r['track'] is not None and r['track'] <= NEAR)} of them within {NEAR:g} m of a track")
    quarter, m = False, lambda v, what: "" if v is None else f", {v:g} m from {what}"   # noqa: E731
    for r in got:
        if r["quarter"] != quarter:
            quarter = r["quarter"]
            print(quarter or "no quarter's node within 1.5 km")
        light = "no light at all" if r["light"] is None else f"the nearest light {r['light']:g} m"
        print(f"  {r['street'] or 'no named street within 40 m'}: {r['id']} at {r['x']:g}, {r['y']:g} ({r['lat']:.5f}, {r['lon']:.5f})"
              f"{m(r['stopAway'], 'the stop ' + str(r['stop']))}{m(r['track'], 'a track')}, {light}")
    if out:
        with replacing(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"dark": DARK, "near": NEAR, "places": got}, f, ensure_ascii=False, indent=1)


def main():
    import lamp_types
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--check" in sys.argv[1:]:
        sys.exit(check())
    features = lamp_types.read("city.features.json")
    log = lamp_types.of_city(features)
    if "--dark" in sys.argv[1:]:
        return say_dark(features, sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv[1:] else None)
    print("\n".join(lamp_types.say(log)))
    reading, held = reading_of(), Counter()
    for g in features["groups"]:
        for i, lamp, by in zip(g["id"], g.get("lamp") or (), g.get("lampBy") or ()):
            if by in ("hook", "wall", "photo", "roadway"):
                held[by, lamp, reading.get(i, "not read")] += 1
    for (by, lamp, word), n in sorted(held.items()):
        print(f"  {by}: {lamp}, the reading says {word}: {n}")


if __name__ == "__main__":
    main()
