# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where walkers go beside a street (#1189), for the tiles' `network` layer (tools/tile_network.py).

    python -P -E tools/walk_places.py    # walkers' lines along the city's tram tracks: on the rails, on the road, beside

The footway graph (tools/street_graph.py) has streets in it: a sidewalk tagged on the street, the survey's beside it, or
the street itself where neither is known. Of these lines along a tram track 14.5 km lay on the rails and 11.9 km on the
road beside them (2026-12-19, the maintainer: "people walking in the middle of the road on the streets where trams
drive"), for four reasons, each with its rule here:

- **A side on the rails or the road** (`sides`). A street the survey gives no sidewalk gets one by its lanes
  (tile_network.stand_in_sides), both sides alike: the inner side of a street's half lies on the tracks between the
  halves (Sokolovská, Kolbenova), and where the road is wider than its lanes the outer one lies on the road. Such a place
  moves out to the kerb, WALK_IN m past the road's surface, MOVE m at the most, never over a track, evenly along the
  street; a side with a footway of its own along it is that footway's, none here. The survey's own sides are checked
  the same and not moved: 1 m into a strip narrower than that is the far side's road. A side with fewer than GOOD of
  its stations off the road is none: its walkers take the other.
- **A tram track that is a way for buses** (`tram_way`): OSM has it as a service road or a busway. Nobody walks there.
- **A street walked on its own line, a footway mapped beside it** (`beside`): OSM has the footway and the street says
  nothing of it. The street is left out.
- **Leaving out cuts no one off** (`left_out`): where the footways beside are joined only over such a street, the least
  of it stays, the pieces along a track last. A street's piece inside a junction (STUB m) that now ends there goes too,
  and a footway's that now ends on the road or the rails (where it met the street's line, Na Rozcestí at Sokolovská).

A street along a track with no footway beside it and no sidewalk known keeps its walkers, at its edge by its lanes.
"""
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAIL = 2.0       # m: a walker's place this near a track's axis is on it (the car's side stands 1.25 m out)
WALK_IN = 1.0    # m past the road's surface the walkers' line runs (tile_network STAND_OUT)
MOVE = 6.0       # m a place by the lanes is moved out at most to find the kerb
TRY = 0.5        # m between the places tried
GOOD = 0.5       # the share of a side's stations that must be off the road for the side to be one
ALONG = 0.94     # |cos|: a way this much in line with another runs along it
BESIDE = (1.5, 12.0)   # m from the street's line a footway along it is its sidewalk, mapped apart (street_graph SIDE_OUT)
BESIDE_SHARE = 0.7     # the share of an edge's stations with one
TRAM_NEAR = 4.0  # m: a street's line this near a track along half of it is a street trams drive
STUB = 40.0      # m: a street's piece this short, left ending in a junction, leads nowhere
OWN = ("footway", "path", "pedestrian")


def tram_way(tags):
    """Whether an OSM highway is a tram track buses may use: no one's pavement."""
    return tags.get("highway") in ("service", "busway") and "tram" in (tags.get("railway"), tags.get("embedded_rails")) \
        and tags.get("foot") not in ("yes", "designated")


class Places:
    """The walkers' places of a footway graph `F` beside its streets. `tracks` [shapely lines], `road(x, y)` whether
    points lie on the road's surface (arrays), `tags` {way id: OSM's tags}."""

    def __init__(self, F, tracks, road, tags=None):
        import shapely
        self.F, self.E, self.road, self.tags = F, F["edges"], road, tags or {}
        self.tracks = list(tracks)
        self.tree = shapely.STRtree(self.tracks)
        self.c = Counter()
        self.own, self.own_tree, self.none = [], shapely.STRtree([]), {}

    def footways(self, walked):
        """The footways of their own among the walked edges, for the streets beside them."""
        import shapely
        import tile_network as tn
        E, names = self.E, self.F["classes"]
        self.own = [shapely.LineString(tn.points(E["xy"][i])) for i in np.nonzero(walked)[0].tolist()
                    if E["on"][i] == 0 and names[E["cls"][i]] in OWN and not E["level"][i]]
        self.own_tree = shapely.STRtree(self.own)

    def stations(self, i):
        """An edge's stations: their points and the unit normals to its right."""
        import tile_network as tn
        p = tn.points(self.E["xy"][i])
        s = tn.arc(p)
        q, h = tn.at(p, s, tn.stations(s[-1]))
        return q, h, np.c_[h[:, 1], -h[:, 0]]

    def on_rails(self, pts):
        import shapely
        out = np.zeros(len(pts), bool)
        if len(pts):
            out[np.unique(self.tree.query(shapely.points(pts), predicate="dwithin", distance=RAIL)[0])] = True
        return out

    def over_track(self, a, b):
        """Whether a track lies between points a and b."""
        import shapely
        out = np.zeros(len(a), bool)
        if len(a):
            out[np.unique(self.tree.query(shapely.linestrings(np.stack([a, b], 1)), predicate="intersects")[0])] = True
        return out

    def side(self, q, out, cm, given):
        """One side's offsets (cm, 0 none) with the places on the rails or the road moved out or taken away. `out` the
        unit vectors to that side, `given` whether the survey gives them."""
        d = np.asarray(cm, float) / 100
        have = np.flatnonzero(d > 0)
        if not len(have):
            return [0] * len(d)
        q, out, d0 = q[have], out[have], d[have]
        best, left = np.zeros(len(have)), np.ones(len(have), bool)
        for step in np.arange(0.0, (0.0 if given else MOVE) + 1e-9, TRY):
            k = np.flatnonzero(left)
            if not len(k):
                break
            at = q[k] + out[k] * (d0[k] + step)[:, None]
            edge = q[k] + out[k] * (d0[k] + step - (0.0 if given else WALK_IN - 0.25))[:, None]   # (the kerb behind them)
            ok = ~self.road(at[:, 0], at[:, 1]) & ~self.road(edge[:, 0], edge[:, 1]) & ~self.on_rails(at)
            if not given:   # (no place by the lanes over a track from the lanes' edge: the other half's, or the bed)
                ok &= ~self.over_track(q[k] + out[k] * (d0[k] - WALK_IN)[:, None], at)
            best[k[ok]] = d0[k[ok]] + step
            left[k[ok]] = False
        kind = "survey" if given else "by the lanes"
        self.c[f"places {kind}"] += len(have)
        self.c[f"places {kind}, moved out"] += int(((best > d0 + 1e-6)).sum())
        self.c[f"places {kind}, taken away"] += int(left.sum())
        if (best > 0).mean() < GOOD:
            return [0] * len(d)
        full = np.zeros(len(d))
        full[have] = best
        if not given:
            full[have] = evenly(full[have])
        return np.round(full * 100).astype(int).tolist()

    def sides(self, walked, stand):
        """{edge: ([left cm], [right cm], whether by the lanes)} for the streets' sidewalks, None where no side is
        left; `stand`: tile_network.stand_in_sides."""
        E, out = self.E, {}
        for i in np.nonzero(walked)[0].tolist():
            given = E["side"][i]
            sd = given or stand.get(i)
            if not sd or E["level"][i]:
                continue
            q, h, n = self.stations(i)
            got = []
            for x, v in zip(sd, (-n, n)):
                x = (list(x) + [0] * len(q))[:len(q)]
                if not given and any(x) and self._along(q, h, self.own, self.own_tree, *BESIDE, v).mean() >= BESIDE_SHARE:
                    self.c["sides by the lanes that are a footway of its own"] += 1
                    x = [0] * len(q)
                got.append(self.side(q, v, x, bool(given)))
            out[i] = (got[0], got[1], not given) if any(map(any, got)) else None
        return out

    def crosses(self, i):
        """Whether an edge's line meets a track: the graph is split where they cross."""
        import shapely
        import tile_network as tn
        return len(self.tree.query(shapely.LineString(tn.points(self.E["xy"][i])), predicate="dwithin", distance=0.2)) > 0

    def ends_in_road(self, i, node):
        """Whether a footway of its own, on the ground, ends at `node` on the road or the rails."""
        import tile_network as tn
        E = self.E
        if E["on"][i] != 0 or E["level"][i]:
            return False
        at = tn.points(E["xy"][i])[[0 if E["a"][i] == node else -1]]
        return bool(self.road(at[:, 0], at[:, 1])[0] or self.on_rails(at)[0])

    def along_track(self, i, near=TRAM_NEAR):
        """The share of an edge's stations with a track within `near` m running along it."""
        q, h, _ = self.stations(i)
        return self._along(q, h, self.tracks, self.tree, 0.0, near).mean()

    def _along(self, q, h, lines, tree, lo, hi, out_to=None):
        """Whether a line of `lines` runs along each station (q, its heading h) lo to hi m from it; `out_to`: on the
        side these unit vectors point to."""
        import shapely
        if not len(lines):
            return np.zeros(len(q), bool)
        pt = shapely.points(q)
        out = np.zeros(len(q), bool)
        a, b = tree.query(pt, predicate="dwithin", distance=hi)
        for x, y in zip(a.tolist(), b.tolist()):
            if out[x]:
                continue
            ln = lines[y]
            m = ln.project(pt[x])
            u, v = ln.interpolate(max(m - 2, 0)), ln.interpolate(min(m + 2, ln.length))
            d = np.array([v.x - u.x, v.y - u.y])
            L = np.hypot(*d)
            at = ln.interpolate(m)
            out[x] = L > 1 and abs(d @ h[x]) / L > ALONG and ln.distance(pt[x]) >= lo and (
                out_to is None or (at.x - q[x][0]) * out_to[x][0] + (at.y - q[x][1]) * out_to[x][1] > 0)
        return out

    def beside(self, walked):
        """The walked edges on a street's own line, or with no side left, that a footway of its own runs beside: {edge:
        share of its stations}. Call with the sides checked (`self.none`)."""
        out = {}
        for i in self.roadway(walked):
            q, h, _ = self.stations(i)
            out[i] = float(self._along(q, h, self.own, self.own_tree, *BESIDE).mean())
        return out

    def roadway(self, walked):
        """The walked edges whose walkers are on the road: the streets walked on (`on` 2) and those with no side left."""
        E = self.E
        return [i for i in np.nonzero(walked)[0].tolist() if not E["level"][i] and
                (E["on"][i] == 2 or (E["on"][i] in (1, 3) and self.none.get(i)))]

    def tram_streets(self, walked):
        """The streets walked on their own line that trams drive: their walkers go at the edge of the lanes."""
        E = self.E
        return {i for i in np.nonzero(walked)[0].tolist() if E["on"][i] == 2 and not E["level"][i] and
                not tram_way(self.tags.get(E["way"][i], {})) and self.along_track(i) >= 0.5}

    def fix(self, walked, stand):
        """(the walked edges without those left out, the sides {edge: [[left cm], [right cm]]}, whose are by the lanes
        (a set), the counts)."""
        E = self.E
        self.footways(walked)
        got = self.sides(walked, stand)
        self.none = {i: True for i, v in got.items() if v is None}
        tram = {i for i in np.nonzero(walked)[0].tolist() if E["on"][i] != 0 and tram_way(self.tags.get(E["way"][i], {}))}
        share = self.beside(walked)
        out = tram | {i for i, v in share.items() if v >= BESIDE_SHARE}
        track = {i for i in out if self.along_track(i) >= 0.5}
        keep = left_out(E, walked, out, lambda i: E["length"][i] * (1000 if i in tram else 30 if i in track else 1))
        km = lambda s: round(sum(E["length"][i] for i in s) / 1e6, 2)  # noqa: E731
        self.c.update({"km tram tracks for buses": km(tram), "km streets with a footway beside": km(out - tram),
                       "km kept, the footways' only link": km(keep), "km kept along a track": km(keep & track)})
        now = walked.copy()
        now[list(out - keep)] = False
        road = set(self.roadway(now))
        ends = stubs(E, walked, now, road, {i for i in road if E["length"][i] <= STUB * 1000 and self.crosses(i)}, self.ends_in_road)
        now[list(ends)] = False
        self.c["km pieces of a street left ending in a junction"] = km(ends & road)
        self.c["km pieces of a footway left ending on the road"] = km(ends - road)
        sides = {i: [v[0], v[1]] for i, v in got.items() if v and now[i]}
        return now, sides, {i for i, v in got.items() if v and v[2]}, self.c


def left_out(E, walked, out, weight):
    """The edges of `out` that must stay for the rest of the walked graph to hang together as it did: of least weight
    (Kruskal's), without those leading nowhere else."""
    par = {}

    def find(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    rest = set()
    for i in np.nonzero(walked)[0].tolist():
        if i not in out:
            rest |= {E["a"][i], E["b"][i]}
            par[find(E["a"][i])] = find(E["b"][i])
    keep, at = set(), defaultdict(set)
    for i in sorted(out, key=lambda i: (weight(i), i)):
        a, b = find(E["a"][i]), find(E["b"][i])
        if a != b:
            par[a] = b
            keep.add(i)
            at[E["a"][i]].add(i)
            at[E["b"][i]].add(i)
    ends = [n for n, v in at.items() if len(v) == 1 and n not in rest]
    while ends:   # (a piece ending where nothing else walked is)
        n = ends.pop()
        if len(at[n]) != 1:
            continue
        i = at[n].pop()
        keep.discard(i)
        m = E["b"][i] if E["a"][i] == n else E["a"][i]
        at[m].discard(i)
        if len(at[m]) == 1 and m not in rest:
            ends.append(m)
    return keep


def stubs(E, before, now, road, over=frozenset(), into=lambda i, node: False):
    """The pieces of a street (`road`, edges), and of a footway that ends on the road there (`into`), up to STUB m long that
    end at a node nothing else walked reaches now, and something did before, or that lead over a track (`over`, edges) to
    such an end."""
    was, at = Counter(), defaultdict(set)
    for i in np.nonzero(before)[0].tolist():
        was[E["a"][i]] += 1
        was[E["b"][i]] += 1
    for i in np.nonzero(now)[0].tolist():
        at[E["a"][i]].add(i)
        at[E["b"][i]].add(i)
    out, todo = set(), [n for n, v in at.items() if len(v) == 1 and (was[n] > 1 or v & over)]
    while todo:
        n = todo.pop()
        if len(at[n]) != 1:
            continue
        i = next(iter(at[n]))
        if E["length"][i] > STUB * 1000 or not (i in road or into(i, n)):
            continue
        out.add(i)
        for m in (E["a"][i], E["b"][i]):
            at[m].discard(i)
            if len(at[m]) == 1:
                todo.append(m)
    return out


def evenly(d):
    """A side's offsets from the street without the kerb's steps from station to station: the widest of five, then their
    mean (a parking bay's corner is walked round, not into)."""
    d = np.asarray(d, float)
    ok = np.flatnonzero(d > 0)
    if len(ok) < 2:
        return d
    f = np.interp(np.arange(len(d)), ok, d[ok])
    pad = lambda v: np.pad(v, 2, mode="edge")  # noqa: E731
    wide = np.lib.stride_tricks.sliding_window_view(pad(f), 5).max(1)
    return np.lib.stride_tricks.sliding_window_view(pad(wide), 5).mean(1)


def osm_tags(ways):
    """{way id: tags} of OSM's highways among `ways`, from the snapshot's extract; none without it."""
    import osm_local
    return {w["id"]: w.get("tags", {}) for w in osm_local.ways(lambda t: "highway" in t) if w["id"] in ways} \
        if osm_local.available() else {}


def city(F, G):
    """The city's Places, from its track graph and street surface."""
    import carriageway
    import shapely
    import tile_network as tn
    surface = carriageway.Surface()
    return Places(F, [shapely.LineString(tn.points(x)) for x in G["edges"]["xy"]], lambda x, y: surface.at(x, y) == 1,
                  osm_tags(set(F["edges"]["way"])))


def measure(P, walked, sides):
    """The walkers' lines along the tracks, km: on the rails, on the road, beside them, by what the edge is. `sides`
    {edge: [[left cm], [right cm]]}; an edge with none walks its own line."""
    import shapely
    E, names, out = P.E, {0: "own path", 1: "sidewalk", 2: "street walked on", 3: "sidewalk"}, defaultdict(Counter)
    for i in np.nonzero(walked)[0].tolist():
        if E["level"][i]:
            continue
        q, h, n = P.stations(i)
        sd = sides.get(i)
        rows = [(q + v * (np.asarray((list(x) + [0] * len(q))[:len(q)], float) / 100)[:, None], np.asarray((list(x) + [0] * len(q))[:len(q)]) > 0)
                for x, v in zip(sd, (-n, n))] if sd else [(q, np.ones(len(q), bool))]
        for pts, ok in rows:
            if not ok.any() or not len(P.tree.query(shapely.box(*(pts.min(0) - 14), *(pts.max(0) + 14)))):
                continue
            k = np.flatnonzero(ok)
            k = k[P._along(pts[k], h[k], P.tracks, P.tree, 0.0, 14.0)]
            rails = P.on_rails(pts[k])
            road = P.road(pts[k][:, 0], pts[k][:, 1]) & ~rails
            c = out[names[E["on"][i]]]
            c["on the rails"] += 3 * int(rails.sum())
            c["on the road"] += 3 * int(road.sum())
            c["beside"] += 3 * int(len(k) - rails.sum() - road.sum())
    return out


def main():
    import tile_network as tn
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rd = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))  # noqa: E731
    F, R, L, G = rd("city.footways.json"), rd("city.roads.json"), rd("city.lanes.json"), rd("city.graph.json")
    walked, _ = tn.largest(F)
    P = city(F, G)
    stand, _ = tn.stand_in_sides(F, R, L, walked, log=lambda *a: None, also=P.tram_streets(walked))
    was = {i: F["edges"]["side"][i] or (F["edges"]["on"][i] != 2 and stand.get(i)) for i in np.nonzero(walked)[0].tolist()}
    now, sides, _, c = P.fix(walked, stand)
    for name, m in (("before", measure(P, walked, was)), ("now", measure(P, now, sides))):
        print(f"{name + ', km along a track':28s}{'on the rails':>14s}{'on the road':>14s}{'beside':>10s}")
        for k, v in m.items():
            print(f"  {k:26s}" + "".join(f"{v[x] / 1000:{w}.2f}" for x, w in (("on the rails", 14), ("on the road", 14), ("beside", 10))))
    print({k: v for k, v in c.items()})
    km = lambda w: round(sum(np.asarray(F["edges"]["length"])[w]) / 1e6, 1)  # noqa: E731
    g = dict(F, edges=dict(F["edges"], walk=now.astype(int).tolist()))
    print(f"walked {km(walked)} km, now {km(now)} km, in one piece {km(tn.largest(g)[0])} km")


if __name__ == "__main__":
    main()
