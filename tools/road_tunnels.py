# SPDX-License-Identifier: AGPL-3.0-or-later
"""The height of the roads in tunnels (#1244), for the tiles' `network` layer (tools/tile_network.py roads).

    python -P -E tools/road_tunnels.py    # the city's tunnels measured against the ground over them

The ground over a tunnel is the hill or the street above it, not the road. The page graded each tunnel straight between
its two ends (src/cityTraffic.js spans), and took a fork underground, where a ramp joins, for an end at the street above:
of 29.0 km of road in tunnels 12.4 km lay within half a metre of the ground or over it, and the cars of Blanka drove
about Letná and Hradčanská on the surface (a player, 2026-12-18).

**The rule**, over the tunnels as one network (the road edges of `level` -1, data/city.roads.json):
- **A portal** is a node where a road of another level meets the tunnel, or where the tunnel's edge ends alone. Its height
  is the road's floor there: the lowest ground over the MOUTH m of the street outside (the ground at the mouth itself is
  the hill's face over it).
- **Between the portals** the height runs evenly along the road, at a fork the mean of the ways that meet there, each by
  its length.
- **Under cover.** Where OSM says the road is covered (`tunnel`, `covered`) it lies at least COVER m under the ground,
  from GRADE times the way in from the nearest portal on: where the land dips under the even line (Bubenečský tunel under
  the Vltava and Stromovka), the road goes with it. A road with `layer` -1 alone lies open under a bridge: the even line.
- **On a passage's floor.** Under a street, a track or a railway of the survey (its areas of level 1 and above, `over`)
  the ground is not the cover but what the passage runs on. Where such an area lies CLEAR m or more over the ground at
  a third of an edge's stations or more, within COVER / GRADE m of a portal, the edge's forks lie no higher than the ground;
  and where the ground at those stations is about the even line too (their median within FLOOR m) the road lies on the
  ground. Off that to the even line where the two part: a hump FLOOR_END m from the line is none of the road's. As
  cover it took Průběžná's road and nábřeží Edvarda Beneše's 2.6 m under the floor drawn there, and since #1638 left
  the passages their own ground Divadelní's 1.5 m and Nad Zlíchovem's 1.8 m.

No height here is surveyed. It keeps the cars off the surface and at their portals' floor. A tunnel with a shape
of its own (#1152) will have its road's.
"""
import heapq
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOUTH = 12.0     # m of the street outside a portal its floor is read over (src/cityTraffic.js PORTAL)
MOUTH_STEP = 3.0
COVER = 6.0      # m from the ground down to a covered road: its clearance, 4.2 m at least on city streets, and the roof
CLEAR = 2.5      # m from the ground up to a deck a road passes under
FLOOR = 1.0      # m: the ground this near the even line is the passage's floor (Nad Zlíchovem's, on a slope, 0.7 m)
FLOOR_END = 1.6  # m: and this far from it a hump or a pit the road does not take; between, a share of it
FLOOR_STEP = 3.0
GRADE = 0.12     # the cover's growth a metre in from the portal (a ramp's steepest, and no step at the mouth)


def roofed(tags):
    """Whether a road of `level` -1 runs under cover: OSM's tunnel or covered, not `layer` alone."""
    return tags.get("tunnel") not in (None, "no", "building_passage") or tags.get("covered") not in (None, "no")


def points(xy):
    return np.cumsum(np.asarray(xy, float).reshape(-1, 2), axis=0) / 1000


def arc(p):
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


class Tunnels:
    """`E` the roads' edges (a, b, xy, level), `ground` (x, y) -> heights (NaN off it), `covered` the edges under cover
    (`roofed`), `over` (x, y) -> [[height, ...] per point]: the survey's surfaces of level 1 and above over them, None
    none. `height(e, st)`: the road's height st m along edge e from its `a`; `passages`: the edges on a passage's floor."""

    def __init__(self, E, ground, covered, over=None):
        self.E, self.ground, self.covered, self.over = E, ground, set(covered), over
        at = defaultdict(list)
        for e, (a, b) in enumerate(zip(E["a"], E["b"])):
            at[a].append(e)
            at[b].append(e)
        self.edges = [e for e, v in enumerate(E["level"]) if v < 0]
        self.p = {e: points(E["xy"][e]) for e in self.edges}
        self.s = {e: arc(self.p[e]) for e in self.edges}
        self.at = {n: at[n] for e in self.edges for n in (E["a"][e], E["b"][e])}
        self.z = {n: self._floor(n) for n, es in self.at.items() if len(es) == 1 or any(E["level"][e] >= 0 for e in es)}
        self.portals = set(self.z)
        self._ways_in()
        self.decked = {e: m for e in self.covered if e in self.s for m in [self._decked(e)] if m is not None}
        self._solve()
        self.passages = {e for e in self.decked if self._on_a_floor(e)}

    def _out(self, e, n, m):
        """Points m metres from node n along edge e."""
        p = self.p.get(e)
        p = points(self.E["xy"][e]) if p is None else p
        if self.E["b"][e] == n:
            p = p[::-1]
        s = arc(p)
        m = m[m <= s[-1]]
        return np.c_[np.interp(m, s, p[:, 0]), np.interp(m, s, p[:, 1])]

    def _floor(self, n):
        """The road's floor at a portal: the lowest ground over MOUTH m of the streets outside (a bridge's is the
        valley's: not read), with none straight on out of the tunnel."""
        m = np.arange(0, MOUTH + 0.1, MOUTH_STEP)
        q = [self._out(e, n, m) for e in self.at[n] if self.E["level"][e] == 0]
        if not q:
            e = next(e for e in self.at[n] if self.E["level"][e] < 0)
            p = self.p[e][::-1] if self.E["b"][e] == n else self.p[e]
            d = (p[0] - p[1]) / (np.hypot(*(p[0] - p[1])) or 1)
            q = [p[0] + m[:, None] * d]
            if any(self.E["level"][o] > 0 for o in self.at[n]):
                q = [p[:1]]
        q = np.concatenate(q)
        z = self.ground(q[:, 0], q[:, 1])
        return float(np.nanmin(z)) if np.isfinite(z).any() else math.nan

    def _ways_in(self):
        """`far`: each node's way to the nearest portal, m along the tunnels."""
        self.far = dict.fromkeys(self.portals, 0.0)
        heap = [(0.0, n) for n in self.portals]
        heapq.heapify(heap)
        while heap:
            d, n = heapq.heappop(heap)
            if d > self.far[n]:
                continue
            for e in self.at[n]:
                if e not in self.s:
                    continue
                o, t = self.E["a"][e] + self.E["b"][e] - n, d + self.s[e][-1]
                if t < self.far.get(o, math.inf):
                    self.far[o] = t
                    heapq.heappush(heap, (t, o))

    def cover(self, d):
        return np.minimum(COVER, GRADE * np.asarray(d, float))

    def under(self, xy, z, d):
        """Which points xy (n, 2) with the ground at z, d m in from a portal, a passage runs through: the lowest surface
        CLEAR m or more over the ground is one of the survey's over it (bool)."""
        if self.over is None or not len(xy):
            return np.zeros(len(xy), bool)
        near = np.asarray(d, float) < COVER / GRADE
        up = self.over(xy[:, 0], xy[:, 1])
        return near & np.array([any(h - g >= CLEAR for h in t) for t, g in zip(up, z)], bool)

    def _at(self, e, st):
        """Edge e st m from its `a`: the ground there and the way in from a portal, and the points."""
        L = self.s[e][-1]
        p = np.c_[np.interp(st, self.s[e], self.p[e][:, 0]), np.interp(st, self.s[e], self.p[e][:, 1])]
        d = np.minimum(self.far.get(self.E["a"][e], math.inf) + st, self.far.get(self.E["b"][e], math.inf) + L - st)
        return np.asarray(self.ground(p[:, 0], p[:, 1]), float), d, p

    def _line(self, e, st):
        """The even line's height st m along edge e."""
        a, b = self.z[self.E["a"][e]], self.z[self.E["b"][e]]
        return a + (b - a) * st / (self.s[e][-1] or 1)

    def _decked(self, e):
        """The stations of edge e (m) in a passage under the survey's surfaces, None where they are under a third of all."""
        st = np.linspace(0, self.s[e][-1], max(2, math.ceil(self.s[e][-1] / FLOOR_STEP) + 1))
        g, d, p = self._at(e, st)
        m = self.under(p, g, d)
        return st[m] if 3 * m.sum() >= len(m) else None

    def _on_a_floor(self, e):
        st = self.decked[e]
        return float(np.median(np.abs(self._at(e, st)[0] - self._line(e, st)))) <= FLOOR

    def _solve(self):
        """The forks' heights: each the mean of its neighbours' by 1 / length, one under cover no higher than its
        cover allows (one in a passage no higher than its floor); those at that limit are held there and the rest found
        again."""
        inner = sorted(set(self.at) - self.portals)
        if not inner:
            return
        xy = np.array([self._out(self.at[n][0], n, np.zeros(1))[0] for n in inner])
        floor = [any(e in self.decked for e in self.at[n]) for n in inner]
        cap = self.ground(xy[:, 0], xy[:, 1]) - np.where(floor, 0.0, self.cover([self.far.get(n, math.inf) for n in inner]))
        cap = np.where([any(e in self.covered for e in self.at[n]) for n in inner], cap, np.inf)
        held = {}
        while True:
            free = [n for n in inner if n not in held]
            ix = {n: i for i, n in enumerate(free)}
            A, b = np.zeros((len(free), len(free))), np.zeros(len(free))
            for n, i in ix.items():
                for e in self.at[n]:
                    o, w = self.E["a"][e] + self.E["b"][e] - n, 1 / max(self.s[e][-1], 0.1)
                    z = held.get(o, self.z.get(o))
                    if o != n and (o in ix or math.isfinite(z)):
                        A[i, i] += w
                        if o in ix:
                            A[i, ix[o]] -= w
                        else:
                            b[i] += w * z
            z = np.linalg.lstsq(A, b, rcond=None)[0]
            over = [n for n, i in ix.items() if z[i] > cap[inner.index(n)] + 1e-6]
            if not over:
                break
            held.update({n: float(cap[inner.index(n)]) for n in over})
        self.z.update(held)
        self.z.update({n: float(z[i]) for n, i in ix.items()})

    def height(self, e, st):
        st = np.asarray(st, float)
        z, (g, d, _) = self._line(e, st), self._at(e, st)
        if e in self.passages:
            off = g - z
            share = np.clip((FLOOR_END - np.abs(off)) / (FLOOR_END - FLOOR), 0, 1)
            z = z + np.where(np.isfinite(off), off, 0.0) * np.where(np.isfinite(off), share, 0.0)
        elif e in self.covered:
            z = np.fmin(z, g - self.cover(d))
        return z

    def measure(self, step=5.0, rules=None):
        """km of the covered roads but the passages' by the way in from a portal and the depth under the ground: {name: Counter}."""
        out = {}
        for name, rule in (rules or {"the rule": self.height}).items():
            c = out[name] = Counter()
            for e in self.edges:
                if e not in self.covered or e in self.passages or not (self.E["car"][e] or self.E["psv"][e]):
                    continue
                L = self.s[e][-1]
                st = np.arange(step / 2, max(L, step / 2 + 0.1), step)
                p = np.c_[np.interp(st, self.s[e], self.p[e][:, 0]), np.interp(st, self.s[e], self.p[e][:, 1])]
                g = self.ground(p[:, 0], p[:, 1])
                d = np.minimum(self.far.get(self.E["a"][e], math.inf) + st, self.far.get(self.E["b"][e], math.inf) + L - st)
                deep = g - rule(e, st)
                w = L / len(st) / 1000
                for k, m in (("km", d >= 0), ("under 0.5 m deep", deep < 0.5), ("30 m in or more", d >= 30),
                             ("30 m in, under 0.5 m deep", (d >= 30) & (deep < 0.5)), ("30 m in, under 3 m deep", (d >= 30) & (deep < 3)),
                             ("no ground", ~np.isfinite(g))):
                    c[k] += float(m.sum()) * w
        return out


def covered_edges(E, ways):
    """The road edges of `level` -1 under cover, by their ways' tags ({way id: tags})."""
    return [e for e, v in enumerate(E["level"]) if v < 0 and roofed(ways.get(abs(E["way"][e]), {}))]


def osm_tags(E):
    import osm_local
    ids = {abs(E["way"][e]) for e, v in enumerate(E["level"]) if v < 0}
    return {w["id"]: w.get("tags", {}) for w in osm_local.ways(lambda t: "highway" in t) if w["id"] in ids}


def surfaces_over(areas):
    """`over` for Tunnels: the survey's areas (data/city.dtm.json) of level 1 and above but the roofs."""
    import tile_decks
    decks = tile_decks.Decks(areas)

    def over(xs, ys):
        out = [[] for _ in range(len(xs))]
        pi, _, z = decks.hits(np.asarray(xs, float), np.asarray(ys, float))
        for p, h in zip(pi.tolist(), z.tolist()):
            out[p].append(h)
        return out
    return over


def main():
    import tile_objects
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with open(os.path.join(ROOT, "data", "city.roads.json"), encoding="utf-8") as fh:
        E = json.load(fh)["edges"]
    with open(os.path.join(ROOT, "data", "tiles.json"), encoding="utf-8") as fh:
        ground = tile_objects.CityGround(json.load(fh))
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as fh:
        T = Tunnels(E, ground, covered_edges(E, osm_tags(E)), surfaces_over(json.load(fh)["areas"]))
    print(f"{len(T.edges)} road edges in tunnels, {len(T.covered)} under cover, {len(T.passages)} of them on a passage's floor, {len(T.portals)} portals, {len(T.at) - len(T.portals)} forks and bends between")
    for name, c in T.measure().items():
        print(f"  {name}: " + ", ".join(f"{k} {v:.2f}" for k, v in c.items()))
    steep = sorted(((abs(np.diff(T.height(e, [0, T.s[e][-1]]))[0]) / T.s[e][-1], e) for e in T.edges if T.s[e][-1] > 30), reverse=True)
    print("  steepest: " + ", ".join(f"{100 * g:.0f} % way {E['way'][e]} ({T.s[e][-1]:.0f} m)" for g, e in steep[:6]))
    bad = [n for n, z in T.z.items() if not math.isfinite(z)]
    print(f"  {len(bad)} nodes with no height")


if __name__ == "__main__":
    main()
