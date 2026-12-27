# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which of the archive's lamps hang on a wire across the street, and which would stand as a column in the roadway (#1089).

    python -P -E tools/lamp_wires.py            # the counts, and the rule held against the orthophoto's reading

tools/lamp_types.py asks decide() before its rules by place. The maintainer, 27 December 2026: in Revoluční the lamps stood
in the middle of the street, where they hang on wires between the houses. The rule agreed the same day: hung where a record says
so, else left out and counted, for no column stands in a roadway.

**What tells it.** The archive's point has a code and nothing else, so three other records do, in this order:

- `gone`     the orthophoto's reading (raw/lamp-reading, #1542; checked tiers only) sees no lamp there: none
- `read`     it sees one hung on a wire
- `wall`     the archive's code "on a building" (606561) more than CLEAR m inside a roadway
- `hook`     a point more than EDGE m inside a roadway with one of the lighting company's hooks on a house within HOOK m (the map
             service's answers, raw/dtm-ti-wms: 1,569 hooks). Of the lamps in a roadway within 3 km of the centre 78 % have one, of those on
             a pavement 2 %. Of 89 such lamps whose form the reading tells, 85 hang
- `photo`    data/truth.json `streetLamps` says `span` for the street, by a photo
- `roadway`  more than CLEAR m inside a roadway or within RAIL m of a track's middle, on no support, none of the above, and the reading
             has not seen it stand: none, counted
- `nowire`   it hangs, and no two houses within LONGEST m of each other hold a wire over it: none, counted

One the reading saw stand keeps the type of the rules by place: a column on a strip the survey does not part from the roadway.
None of the 441 such lamps without a hook hangs.

**The wire** is the shortest line from house to house over the point, which is the one square across the street; one from a hook,
or to one, goes before it. Its ends lie on the fronts of the houses drawn.

**One lamp or two:** the archive has one point a wire. In narrow streets it lies in the wire's middle,
in wide ones at a third (Vodičkova 0.25, Jindřišská 0.33, Ječná 0.35 of the length), and there the maintainer's photos, the
reading and the survey's points show the second lamp as far from the other end: of 172 such wires 32 have something seen across, of
295 with the point in the middle 4. So a point nearer an end than TWO of the length gets its fellow. The maintainer, 27 December
2026: pairs in Spálená, Lazarská, Vodičkova, Ječná and Revoluční, single ones in the middle in Lidická, both as the points have
it; of the 105 wires over tram tracks 97 have two. Points of one wire are one record.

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
SNAP = 2.5      # m between a hook and the front of the house it is drawn on
LONGEST = 45.0  # m: a wire from house to house (Revoluční's are 24, Ječná's 25)
TIED = 6.0      # m a wire may be longer for each end on a known hook
TURNS = 24      # ways a wire is tried: every 7.5 degrees


def load(path):
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def hooks_of(root=ROOT):
    """The lighting company's hooks on houses, (x, y) in the city frame; none without the map service's answers."""
    import ti_supports as T
    from geo import Frame
    got = []
    for path, part in zip(HOOKS, (lambda d: d["found"], lambda d: d.get("gaps", {}).get("found", {}))):
        path = os.path.join(root, path)
        if os.path.exists(path):
            got += [(r["e"], r["n"]) for r in part(load(path)).values() if T.what(r) == "hook"]
    f, out = Frame(), {}
    for e, n in got:
        x, y = (float(v) for v in f.from_jtsk(e, n))
        out.setdefault((round(x), round(y)), (x, y))   # (one hook answered from two places)
    return list(out.values())


def reading_of(root=ROOT):
    """{id of an archive's point: `span`, `stands` or `gone`} of the reading's checked tiers; {} without it."""
    path, out = os.path.join(root, READING), {}
    if not os.path.exists(path):
        return out
    for r in load(path)["lamps"]:
        if r.get("unchecked"):
            continue
        # (one read off its point stands elsewhere: at its own point there is none)
        word = "span" if r.get("form") == "span" else "stands" if r["stands"] == "there" else None if r["stands"] == "?" else "gone"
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


class Town:
    """What a wire is tied to, the houses drawn and the hooks on them, and the tram tracks no column may stand on."""

    def __init__(self, houses, hooks, tracks=()):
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

    def front(self, p, u):
        """m from `p` the way `u` to the first house's front, None past REACH."""
        s = shapely.LineString([p, np.asarray(p) + u * REACH])
        d = [shapely.distance(shapely.Point(p), s.intersection(self.houses[j])) for j in self.htree.query(s, predicate="intersects")]
        return float(min(d)) if d else None

    def end(self, p, u):
        """m from `p` the way `u` to where a wire is tied: a hook within 8 degrees of the way, else the house's front."""
        wall, best = self.front(p, u), None
        for k in self.ktree.query_ball_point(p, REACH) if self.ktree is not None else ():
            v = self.hooks[k] - p
            d = float(np.hypot(*v))
            if d > 1 and float(v @ u) / d > 0.990 and (best is None or d < best[0]):
                best = (d, v / d)
        if best is None:
            return (wall, u, False) if wall else None
        at = self.front(p, best[1])   # (on the wall as drawn, the hook up to SNAP m before or behind it)
        if at is not None and at < best[0] - SNAP:
            return wall and (wall, u, False)   # (a hook behind another house)
        return (at if at is not None and at <= best[0] + SNAP else best[0]), best[1], True

    def wire(self, p):
        """[x, y, x, y, share]: the ends of the wire over `p` and where on it `p` hangs; None where nothing holds one."""
        p = np.asarray(p, float)
        tries = [np.array([math.cos(a), math.sin(a)]) for a in np.arange(TURNS) * math.pi / TURNS]
        for k in self.ktree.query_ball_point(p, HOOK) if self.ktree is not None else ():   # (from a hook, over the lamp, across)
            v = p - self.hooks[k]
            if np.hypot(*v) > 1:
                tries.append(v / np.hypot(*v))
        best = None
        for u in tries:
            a, b = self.end(p, -u), self.end(p, u)
            if not a or not b or a[0] + b[0] > LONGEST:
                continue
            cost = a[0] + b[0] - TIED * (a[2] + b[2])
            if best is None or cost < best[0] - 1e-9:
                best = (cost, p + a[1] * a[0], p + b[1] * b[0])
        if best is None:
            return None
        a, b = sorted(best[1:], key=lambda q: (round(float(q[0]), 1), float(q[1])))   # (the western end first)
        length = float(np.hypot(*(b - a)))
        return [*a.tolist(), *b.tolist(), float((p - a) @ (b - a)) / length ** 2] if length > 3 else None


def shares(own, length):
    """Where the lamps of a wire hang, by its points' shares, the wire's own first: one point's fellow across where it lies nearer
    an end than TWO."""
    out = []
    for s in own:
        if all(abs(s - q) * length > APART for q in out):
            out.append(s)
    if len(out) == 1 and min(out[0], 1 - out[0]) < TWO:
        out.append(1 - out[0])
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
            if over and word != "gone":
                hung[i] = "wall"
        elif deep <= EDGE:
            continue
        elif word == "gone":
            out[i] = ("none", "gone", None)
        elif hook[i] <= HOOK:
            hung[i] = "hook"
        elif i in photographed:
            hung[i] = "photo"
        elif over and word != "stands":
            out[i] = ("none", "roadway", None)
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
                out[i] = ("none", "nowire", None)
                continue
            wires[i], ends[i] = [*w[:4], [w[4]]], (np.array(w[:2]), np.array(w[2:4]))
    for i, (*e, own) in wires.items():
        out[i] = ("span", hung[i], [round(v, 2) for v in e] + [round(s, 3) for s in shares(own, math.dist(e[:2], e[2:4]))])
    return out


def main():
    import lamp_types
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    features = lamp_types.read("city.features.json")
    log = lamp_types.of_city(features)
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
