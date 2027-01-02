# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks per tile (#1059, #720): every area of level 1 or more of data/city.dtm.json (a bridge's
carriageway, sidewalks, tram strip and outline, a railway on its bridge, a roof) as the page draws them over a line's
ground (src/groundDraw.js buildDtm's slabs), written as triangles the page of the tiles draws as they are.

    python -P -E tools/tile_decks.py          # the tiles' decks layer (data/tiles/TILE.objects.bin) and its part of data/tiles.json
    python -P -E tools/tile_decks.py --plan   # the tiles whose key changed, and why (--all: build every tile)

A tile is built again only when its key changed (tools/layer_keys.py, #1243): the areas that reach it, each with the
areas and the tracks within REACH m of it (they cut it, lay it at a track and thin it) as Decks holds them, and the
tile's own ground (a triangle is left out where its ground holds that surface).

The tiles' ground holds one level a place, the ground's; a bridge's surface is the survey's deck over it, fitted to
its rails by the build (tools/zps_decks.py, #1106). Per area:

- **the top**: its outline triangulated and cut to MESH m, each corner's height read from the outline's points as the
  page reads a deck (zps_decks.PageDecks: RING_STEP m apart, by inverse distance to the fourth power), LIFT over it;
  a deck a track drives (`trk`, #1134) in the build's own triangles, which hold its rails (`tri` with the points `p`
  on the tracks' axes), read linear in them;
- **at a track**: a corner within CAP_REACH m of a track's axis that stands over the level a street beside that track
  lies at (STREET_BELOW under the rails' heads, less the rails' lift over their bed where they stand on one,
  data/city.styles.json `lift`: src/heights.js, src/groundDraw.js flushDtm) is laid there: a track's deck and a tram
  strip whole (up to CAP_OVER m over: a strip the build did not mark as a track's stood 0.19 m over the bed for 420 m of
  line 37's bridge, 2 cm over the rails' heads), another deck only up to CAP_NEAR m, which leaves a kerb standing
  (src/groundDraw.js capDecks), so
  the rails stand out of the deck they run on, and an open track's bed is not under it (0.14 m of deck lay over the bed
  on a bridge of line 9, s 24424, where the line's own deck lay 0.03 m under it, #1145);
- **the underside and the sides**: a slab SLAB m thick (the build's `t` where it says, a roof ROOF), as thin over a
  track as leaves SLAB_OVER m between the wire (data/city.wire.json) and its underside, to SLAB_MIN;
- nothing inside the trams' space (within ENVELOPE m of a track, from RAIL_OVER over the rails to the wire);
- a bridge's outline (class deck), one coarse area under all the bridge carries, only where no other area of a
  structure lies within OUTLINE_REACH m over or under it (cut to OUTLINE_EDGE m along such an area's border, by its
  triangles' centres);
- nothing where the tiles' ground already holds that surface: a top is cut along the ground's own triangles of a
  street (the survey's) or of a track's bed whose three corners lie within COVERED m of it (a street the ground keeps
  as the cover over a passage; a bed the ground carries onto a deck past OSM's bridge end 1-5 cm over it, where the two
  crossed in patches at Hlubočepy, #733). Before, a whole triangle went where a street lay at its middle, a bed never;
- **a track's strip** (the maintainer, 21 December, #733: a tram bridge's deck stays concrete and carries its open
  track's strips): the top of a tram strip, of a bridge's outline or of a track's own deck within STRIP_REACH m of a
  track with a style (data/city.styles.json) is cut into that track's strip, `bed:<style>` in the ground's colour of
  that bed: STRIP_OPEN m each side of an open track (ballast, grass), the paving's width (tools/track_beds.py WIDTH)
  of a paved one, the paved strips first; the rest concrete (`deck`), or the paving where the nearest track is paved.
  Two open tracks side by side lie in one bed (the maintainer, 22 December: no thin strip between them on Krejcárek;
  a bed reaches further towards the other track than outwards): the deck between their strips, up to STRIP_JOIN m
  wide, is theirs too (as tools/track_beds.py lays a paired track's bed to the middle between them), in the nearer
  track's style where the two differ. Outwards each strip stays STRIP_OPEN m.
  With paved tracks alone near, the whole triangle is the nearest one's paving, as the ground draws a paved track's;
- the underside and the sides of every area but a roof as `slab`, concrete.

**A bridge's parapets** (#720; src/groundDraw.js flushDtm drew them along a line's own route at each start): the decks
are level across their ways (tools/zps_decks.py, the maintainer, 2026-12-07), and where the fit laid a corner lower
than the survey had it, the survey's height is still the area's `r0` (tools/deck_fit.py): on the Krejcárek viaduct the survey's tram strips run up to the parapet's top (the user,
#549: "flat deck at track's level and model the parapet by what's left on top"). On a bridge span (data/city.structures.json
`bridges`) that carries track alone (no carriageway of level 1 or more within FLAT_REACH m of the track along it), a
tram strip's or walkway's (WALK) outline edge along a track, PARAPET_CLEAR to FLAT_REACH m from it, whose two corners
the survey had PARAPET_MIN m or more over the deck, is the deck's edge under the parapet's top: a wall that high
(PARAPET_H), PARAPET_T m thick towards the track, its outer face a metre further down (class `wall`). A side whose
survey kept no top (its walkway flat out to the edge) gets one on its outermost edges, as high as the other parapets
along that track (their median), else PARAPET_STD: the city's survey has none on its 17 track-only spans (Krejcárek's
strips 0.3-0.5 m over the deck, where the line's data had 0.9-1.3 m; the Mosty 3D models flat there), and the
maintainer: "yes, let's put them on and see how it looks" (2026-12-15, #720). On a span with a carriageway no parapet is drawn (Čechův most's sidewalks 0.66-0.73 m
over the rails are a kerb over the road, the maintainer, #549).

**Road bridges with a photographed railing** (#1573): `bridgeEdges` in data/truth.json marks their spans, openings
and special posts. Intersect the fitted pavement of each side with cross sections at EDGE_STEP m. Keep the outside of
the paving and the height there, including its LIFT. Where the sidewalk itself is missing between a kerb and the
outer apron, complete_walks lays it on the opposite sidewalk's grade. A track-only viaduct takes its fitted wall
heights instead. An arch with hangers takes its upper pin positions from the city's bridge triangles. Only drawing
fields go to the deck header, the same full profile for all tiles of a span.

`Decks.levels` answers the decks under a point as tools/tile_objects.py CityGround.levels answers the ground: the
bridge models' tops go under them (tools/tile_bridges.py under_ground).

The file (tools/tile_file.py): the header's `runs` [[corners, r, g, b, 0]], a run a class, and `classes`, their names
in the runs' order (the checks read which triangle is a sidewalk's: tools/bench/crossingSlab.js, #1145), then every
corner as float32 x, y, z from the header's `o`, three a triangle: the layer of the tunnels, drawn the same way.
Stdlib, numpy, shapely."""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import tile_file  # noqa: E402

LAYER = "decks"
MESH = 5.0           # m: a top's triangles (src/terrain.js DtmSurface splits a deck's to 5 m)
LIFT = 0.02          # m: a deck's top over its surveyed height (src/groundDraw.js)
SLAB, ROOF = 1.0, 0.3   # m: a deck's thickness where the build says none, a roof's
SLAB_OVER, SLAB_MIN = 0.15, 0.1   # m: an underside over the wire, the thinnest slab (src/groundDraw.js)
TRACK_NEAR = 1.5     # m of a track: an area over it is thinned
TRACK_OVER = 3.0     # m over the rails: an area this high is over the track, lower it carries it or lies beside
ENVELOPE, RAIL_OVER = 3.0, 0.4    # m: the trams' space either side of a track, and from this far over the rails
SIDE_PIECE = 1.0     # m: an outline's side over a track is held against the trams' space in pieces this long
OUTLINE_REACH, OUTLINE_EDGE = 3.0, 1.0   # m: a bridge's outline under another area; its triangles cut to this
COVERED = 0.12       # m: the tiles' ground this near a deck's top is that surface already
COVER_KINDS = ("survey", "bed")   # (the ground's kinds that are a deck's surface where they lie at it; its terrain
#                                    there is the lidar reading the deck, which stays: tools/ground_mesh.py)
STRIP_REACH = 8.0    # m: a deck's triangle this near a track is cut into the track's strips
STRIP_OPEN = 1.6     # m each side of an open track's axis: its sleepers (2.4-2.6 m) and a shoulder
STRIP_JOIN = 3.0     # m: deck this narrow between two open tracks' strips is their one bed (tracks to 6.2 m apart;
#                      tools/track_beds.py PAIR: a parallel track within 6 m is the paired one)
OPEN = ("ballast", "grass")   # (an open track's styles; the others are paving)
STRIPPED = ("tram", "deck")   # (the areas a track's strips are laid on, besides a track's own deck)
STREET_BELOW = 0.052  # m: a street beside a track under its rails' heads (src/heights.js STREET_BELOW)
CAP_REACH, CAP_OVER, CAP_NEAR = 1.85, 0.5, 0.12   # m: src/groundDraw.js capDecks' reach from a track's axis, and how far
#                                                    over the street's level a track's deck and another deck are laid from
CAP_CLASSES = {"deck", "road", "tram", "paved", "cycle", "parking"}
CAP_WHOLE = {"tram"}   # (a tram strip is what a track runs on, never a kerb: laid as a track's deck)
RING_STEP = 2.0      # m between an outline's points a height is read from (tools/zps_decks.py RING_STEP)
NORMAL = 5.34        # m: the wire over the rails where the build's file has none lower
REACH = 10.0         # m round an area: the areas and the tracks it reads (ENVELOPE + MESH, CAP_REACH and less)
WALK = {"tram", "paved", "sidewalk"}   # (a bridge's areas laid at its track's level, and those its parapets stand on)
FLAT_REACH = 8.0     # m of a track: a bridge's walkways that may carry its parapets (src/groundDraw.js flushDtm)
PARAPET_MIN, PARAPET_H, PARAPET_T = 0.5, (0.6, 1.3), 0.3   # m: a parapet's top over the deck, its height, its thickness
PARAPET_STD = 1.0    # m: a parapet's height where the survey has none (the maintainer, 2026-12-15, #720)
PARAPET_CLEAR, PARAPET_BIN, PARAPET_OUTER = 2.5, 4.0, 0.6  # m: from the track; the stretch an outermost edge is found
#                                                            in; how near the outermost an edge is one
PARAPET_ALONG = 0.9  # an outline's edge this near the track's direction (cosine) is along it, not across the deck
# (src/groundDraw.js DTM_COLORS)
COLORS = {"road": "#55565a", "parking": "#5e5f63", "cycle": "#7d5a52", "tram": "#6c675d", "sidewalk": "#a39d90",
          "island": "#9b968a", "median": "#9b968a", "platform": "#b3ad9f", "paved": "#9b968b", "stairs": "#aaa59a",
          "green": "#6f8a4e", "water": "#5d7f95", "deck": "#b5b4b0", "rail": "#6a6258", "roof": "#5f6266", "wall": "#8a8172",
          "slab": "#b5b4b0"}
# (a track's strip on a deck in the colour the ground draws its bed: src/groundDraw.js STYLE_BED_HEX)
COLORS.update({f"bed:{k}": v for k, v in {"grass": "#5d7c3a", "ballast": "#6e6457", "panels": "#a3a097", "embedded": "#55565a",
                                          "setts": "#7a7268"}.items()})


def rgb(c):
    h = COLORS.get(c, COLORS["paved"])
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def dense(rings):
    """An outline's points every RING_STEP m with their heights (zps_decks.PageDecks._dense)."""
    out = []
    for r in rings:
        r = np.asarray(r, float)
        for p, q in zip(r, np.roll(r, -1, axis=0)):
            n = max(1, int(math.ceil(math.hypot(q[0] - p[0], q[1] - p[1]) / RING_STEP)))
            out.append(p + (q - p) * (np.arange(n)[:, None] / n))
    return np.concatenate(out)


def read_z(d, xy):
    """Heights at xy (n, 2) inside an outline whose points are d (m, 3): the page's ringZ."""
    xy = np.asarray(xy, float).reshape(-1, 2)
    out = np.empty(len(xy))
    for a in range(0, len(xy), 4096):
        q = xy[a:a + 4096]
        d2 = (q[:, None, 0] - d[None, :, 0]) ** 2 + (q[:, None, 1] - d[None, :, 1]) ** 2
        w = 1 / (d2 * d2 + 1e-3)
        out[a:a + 4096] = (w * d[None, :, 2]).sum(axis=1) / w.sum(axis=1)
    return out


def split2(tris, limit):
    """2D triangles halved along their longest side down to `limit` m."""
    out, stack = [], [(a, b, c, 0) for a, b, c in tris]
    while stack:
        a, b, c, depth = stack.pop()
        lab, lbc, lca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        m = max(lab, lbc, lca)
        if m <= limit or depth > 14:
            out.append((a, b, c))
            continue
        if m == lab:
            d = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            stack += [(d, b, c, depth + 1), (a, d, c, depth + 1)]
        elif m == lbc:
            d = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2)
            stack += [(a, d, c, depth + 1), (a, b, d, depth + 1)]
        else:
            d = ((c[0] + a[0]) / 2, (c[1] + a[1]) / 2)
            stack += [(d, b, c, depth + 1), (a, b, d, depth + 1)]
    return out


class Decks:
    """The areas of level 1 or more with a height at every corner: `polys`, `cls`, `rings`, `dense`, `t`, and `tin`,
    a track's deck's own triangles ({'v': corners (n, 3), 'i': (m, 3)}, None for another deck). With `tracks`
    (tile_bridges.Tracks) a deck at a track lies no higher than the street beside it (`cap`)."""

    def __init__(self, areas, tracks=None):
        import shapely
        self.tracks, self.tops = tracks, {}
        self.polys, self.cls, self.rings, self.dense, self.t, self.ids, self.tin, self.up = [], [], [], [], [], [], [], []
        for k, a in enumerate(areas):
            self.add(k, a)
        self.tree = shapely.STRtree(self.polys) if self.polys else None
        for j, T in enumerate(self.tin):   # (a track's deck's corners at the level they are drawn at)
            if T is not None:
                self.cap_all(T["v"], j)

    def add(self, k, a):
        import shapely
        if (a.get("l") or 0) < 1 or len(a.get("r") or ()) < 3:
            return
        rings = [a["r"]] + [h for h in a.get("h") or () if len(h) >= 3]
        if any(q[2] is None for r in rings for q in r):
            return
        poly = shapely.Polygon([q[:2] for q in rings[0]], [[q[:2] for q in h] for h in rings[1:]])
        poly = poly if poly.is_valid else poly.buffer(0)
        if poly.is_empty or poly.area < 0.01:
            return
        self.polys.append(poly)
        self.cls.append(a["c"])
        self.rings.append([np.asarray(r, float) for r in rings])
        self.dense.append(dense(rings))
        self.t.append(ROOF if a["c"] == "roof" else float(a.get("t") or SLAB))
        self.ids.append(k)
        self.tin.append(self._tin(a, rings))
        self.up.append(self._up(a))

    @staticmethod
    def _up(a):
        """{(x, y): m} how far the survey had a corner over where the fit laid it (tools/deck_fit.py keeps the survey
        build's rings as `r0`, `h0` where it changed them), the corners it lowered."""
        if "r0" not in a:
            return {}
        now = {(round(q[0], 2), round(q[1], 2)): q[2] for r in [a["r"]] + list(a.get("h") or ()) for q in r}
        out = {}
        for r in [a["r0"]] + list(a.get("h0") or ()):
            for q in r:
                k = (round(q[0], 2), round(q[1], 2))
                if k in now and q[2] is not None and now[k] is not None and q[2] - now[k] > 0:
                    out[k] = round(q[2] - now[k], 2)
        return out

    @staticmethod
    def _tin(a, rings):
        """A track's deck's triangles as the build wrote them (tools/zps_decks.py: `tri`, corner numbers three by
        three over the outline's corners, its holes' and the points `p`); None for another deck, or one without them."""
        if not a.get("trk") or not a.get("tri"):
            return None
        v = np.asarray([q for r in rings for q in r] + list(a.get("p") or ()), float)
        i = np.asarray(a["tri"], int).reshape(-1, 3)
        if not len(i) or i.max() >= len(v) or np.isnan(v).any():
            return None
        return {"v": v, "i": i}

    def street(self, x, y):
        """The level a street lies at beside the nearest track within CAP_REACH m of a place, or None."""
        if self.tracks is None:
            return None
        key = (round(x, 2), round(y, 2))
        if key not in self.tops:
            best = None
            for e, (d, i, t) in self.tracks.near(x, y, CAP_REACH).items():
                E = self.tracks.E[e]
                if best is None or d < best[0]:
                    L = E.get("lift")   # (the rails over their bed, m at each point: city_tracks)
                    lift = L[i] + (L[i + 1] - L[i]) * t if L else 0.0
                    best = (d, E["z"][i] + (E["z"][i + 1] - E["z"][i]) * t - lift - STREET_BELOW)
            self.tops[key] = best[1] if best else None
        return self.tops[key]

    def cap(self, x, y, z, j):
        """Deck j's height at a place as it is drawn: laid to the street's level beside a track where it stands over it."""
        if self.cls[j] not in CAP_CLASSES:
            return z
        top = self.street(x, y)
        if top is None:
            return z
        over = z - top
        return top if 1e-4 < over <= (CAP_OVER if self.tin[j] is not None or self.cls[j] in CAP_WHOLE else CAP_NEAR) else z

    def cap_all(self, P, j):
        """(n, 3) corners of deck j laid, in place."""
        if self.tracks is not None and self.cls[j] in CAP_CLASSES:
            for k in range(len(P)):
                P[k, 2] = self.cap(float(P[k, 0]), float(P[k, 1]), float(P[k, 2]), j)
        return P

    def lin(self, j, xy):
        """Heights at xy (n, 2) on a track's deck j, linear in the triangle that holds each point (the nearest one a
        hair off its edge)."""
        import shapely
        T = self.tin[j]
        if "planes" not in T:
            A, B, C = (T["v"][T["i"][:, k]] for k in range(3))
            d = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
            ok = np.abs(d) > 1e-12
            T["planes"] = A[ok], B[ok], C[ok], d[ok]
        A, B, C, d = T["planes"]
        xy = np.asarray(xy, float).reshape(-1, 2)
        out = np.empty(len(xy))

        def weights(q, k):
            dx, dy = q[..., 0] - C[k, 0], q[..., 1] - C[k, 1]
            u = ((B[k, 1] - C[k, 1]) * dx + (C[k, 0] - B[k, 0]) * dy) / d[k]
            v = ((C[k, 1] - A[k, 1]) * dx + (A[k, 0] - C[k, 0]) * dy) / d[k]
            return np.minimum(np.minimum(u, v), 1 - u - v), u, v

        def heights(k, u, v):
            u, v = np.clip(u, -0.2, 1.2), np.clip(v, -0.2, 1.2)
            return u * A[k, 2] + v * B[k, 2] + (1 - u - v) * C[k, 2]

        todo = np.arange(len(xy))
        if len(d) >= 64 and len(xy) * len(d) >= 8192:
            # Only a triangle whose box contains q can have a positive minimum weight. Keep the original
            # triangle order for ties. Points on or outside the boundary still search the whole deck.
            if "boxes" not in T:
                lo, hi = np.minimum.reduce([A, B, C]), np.maximum.reduce([A, B, C])
                T["boxes"] = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))
            i, k = T["boxes"].query(shapely.points(xy))
            score, u, v = weights(xy[i], k)
            order = np.lexsort((k, -score, i))
            first = order[np.unique(i[order], return_index=True)[1]]
            hit = first[score[first] > 1e-10]
            out[i[hit]] = heights(k[hit], u[hit], v[hit])
            todo = np.setdiff1d(todo, i[hit], assume_unique=True)
        chunk = max(1, min(2048, 1_000_000 // len(d))) if len(d) else 2048
        for a in range(0, len(todo), chunk):
            ids = todo[a:a + chunk]
            score, u, v = weights(xy[ids, None], slice(None))
            k = np.argmax(score, axis=1)
            r = np.arange(len(ids))
            out[ids] = heights(k, u[r, k], v[r, k])
        return out

    def hits(self, xs, ys, skip=("roof",)):
        """(the point's index, the deck's, its height there) for every deck a point lies in, arrays."""
        import shapely
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        if self.tree is None or not len(xs):
            return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
        pi, di = self.tree.query(shapely.points(xs, ys), predicate="within")
        keep = np.array([self.cls[j] not in skip for j in di.tolist()], bool) if len(di) else np.zeros(0, bool)
        pi, di = pi[keep], di[keep]
        z = np.empty(len(pi))
        for j in np.unique(di).tolist():
            m = di == j
            q = np.column_stack([xs[pi[m]], ys[pi[m]]])
            if self.tin[j] is not None:
                z[m] = self.lin(j, q)
            else:
                z[m] = read_z(self.dense[j], q)
                if self.tracks is not None and self.cls[j] in CAP_CLASSES:
                    z[m] = [self.cap(float(x), float(y), float(v), j) for (x, y), v in zip(q.tolist(), z[m].tolist())]
        return pi, di, z

    def levels(self, xs, ys):
        """The decks under each point as CityGround.levels answers the ground: (the point's index, the height, 'survey',
        the class; a bridge's outline as 'paved'), arrays."""
        pi, di, z = self.hits(xs, ys)
        cls = np.array([("paved" if self.cls[j] == "deck" else self.cls[j]) for j in di.tolist()], str)
        return pi, z, np.full(len(pi), "survey"), cls

    def top(self, j, mesh=MESH):
        """Deck j's top: (n, 3, 3) triangles of `mesh` m (a bridge's outline OUTLINE_EDGE along another area's border),
        at the heights they are drawn at; with no `mesh`, its outline's own triangles (the underside's). A track's
        deck: the build's triangles as they are."""
        import shapely
        if self.tin[j] is not None:
            return self.tin[j]["v"][self.tin[j]["i"]].copy()
        tris = []
        poly = self.polys[j]
        for g in getattr(poly, "geoms", [poly]):
            if g.geom_type != "Polygon" or g.area < 0.01:
                continue
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                c = list(t.exterior.coords)[:3]
                if len(c) == 3:
                    tris.append(tuple((float(x), float(y)) for x, y in c))
        if mesh:
            tris = split2(tris, mesh)
        if mesh and self.cls[j] == "deck" and tris:   # (cut finer only where another area's border crosses a triangle)
            T = np.asarray(tris, float)
            P = np.concatenate([T, T.mean(axis=1, keepdims=True)], axis=1).reshape(-1, 2)
            pi, _, _ = self.hits(P[:, 0], P[:, 1], skip=("roof", "deck"))
            inside = np.zeros(len(P), bool)
            inside[pi] = True
            inside = inside.reshape(-1, 4)
            mixed = inside.any(axis=1) & ~inside.all(axis=1)
            tris = [t for t, m in zip(tris, mixed.tolist()) if not m] + split2([t for t, m in zip(tris, mixed.tolist()) if m], OUTLINE_EDGE)
        if not tris:
            return np.zeros((0, 3, 3))
        P = np.asarray(tris, float).reshape(-1, 2)
        uniq, inv = np.unique(np.round(P, 3), axis=0, return_inverse=True)
        z = read_z(self.dense[j], uniq)[inv.reshape(-1)]
        return self.cap_all(np.concatenate([P, z[:, None]], axis=1), j).reshape(-1, 3, 3)


def nearest_track(tracks, x, y, r):
    """(edge, distance, foot x, foot y, top of rail, the rails' lift over their bed, m along the edge, heading x, y)
    of the nearest track within r m of a point, or None."""
    best = None
    for e, (d, i, t) in tracks.near(x, y, r).items():
        if best is None or d < best[1]:
            best = (e, d, i, t)
    if best is None:
        return None
    e, d, i, t = best
    E = tracks.E[e]
    (ax, ay), (bx, by) = E["p"][i], E["p"][i + 1]
    ln = math.hypot(bx - ax, by - ay) or 1e-9
    lift = E["lift"][i] + (E["lift"][i + 1] - E["lift"][i]) * t if E.get("lift") else 0.0
    m = E["m"][i] + (E["m"][i + 1] - E["m"][i]) * t if E.get("m") else None
    return (e, d, ax + (bx - ax) * t, ay + (by - ay) * t, E["z"][i] + (E["z"][i + 1] - E["z"][i]) * t, lift, m,
            (bx - ax) / ln, (by - ay) / ln)


def style_on(tracks, e, i, t):
    """Track e's style (data/city.styles.json) at segment i's point t, or None. In a gap between its styles (a bridge:
    the ground draws no bed there, so tools/track_styles.py gives it none) the nearer open style of the stretches before
    and after it, else the nearer paving: a tram viaduct between ballast and panels carries ballast."""
    E = tracks.E[e]
    if not E.get("m") or not E.get("styles"):
        return None
    m = E["m"][i] + (E["m"][i + 1] - E["m"][i]) * t
    S = E["styles"]
    on = next((r[2] for r in S if r[0] - 0.1 <= m <= r[1] + 0.1), None)
    if on is not None:
        return on
    before = max((r for r in S if r[1] <= m), key=lambda r: r[1], default=None)
    after = min((r for r in S if r[0] >= m), key=lambda r: r[0], default=None)
    sides = [(r[2] not in OPEN, abs(m - r[1]) if r is before else abs(r[0] - m), r[2]) for r in (before, after) if r is not None]
    return min(sides)[2] if sides else None


def pieces(tri, keep):
    """A triangle's (3, 3) part inside shapely geometry `keep` as triangles (n, 3, 3) on its plane, wound as it is."""
    import shapely
    tri = np.asarray(tri, float)
    g = shapely.intersection(shapely.Polygon(tri[:, :2]), keep)
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if g.is_empty or g.area < 1e-4 or abs(d) < 1e-9:
        return np.zeros((0, 3, 3))
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type != "Polygon" or p.area < 1e-4:
            continue
        for s in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
            q = np.asarray(s.exterior.coords, float)[:3]
            w = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[1, 1] - q[0, 1]) * (q[2, 0] - q[0, 0])
            if abs(w) < 2e-5:
                continue
            if w * d < 0:
                q = q[[0, 2, 1]]
            u = ((q[:, 0] - ax) * (cy - ay) - (q[:, 1] - ay) * (cx - ax)) / d
            v = ((bx - ax) * (q[:, 1] - ay) - (by - ay) * (q[:, 0] - ax)) / d
            out.append(np.column_stack([q, az + u * (bz - az) + v * (cz - az)]))
    return np.asarray(out).reshape(-1, 3, 3)


def ground_cut(tris, ground):
    """Deck tops (n, 3, 3, as drawn less LIFT) against the tiles' ground: each top's part the ground does not hold
    (COVER_KINDS within COVERED of the drawn top at all three corners of a ground triangle), [(n, 3, 3)], and how many
    went whole and how many were cut."""
    import shapely
    out, gone, cut = [t[None] for t in tris], 0, 0
    if not len(tris):
        return out, gone, cut
    P = np.concatenate([tris, tris.mean(axis=1, keepdims=True)], axis=1).reshape(-1, 3)
    pt, z, kind, _ = ground.levels(P[:, 0], P[:, 1])
    near = np.isin(kind, COVER_KINDS) & (np.abs(z - P[pt, 2] - LIFT) <= COVERED)
    for k in np.unique(pt[near] // 4).tolist():
        t = tris[k]
        lo, hi = t[:, :2].min(axis=0), t[:, :2].max(axis=0)
        V, K, _ = ground.triangles(lo[0] - 0.1, lo[1] - 0.1, hi[0] + 0.1, hi[1] + 0.1)
        V = V[np.isin(K, COVER_KINDS)]
        if not len(V):
            continue
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
        d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(d) < 1e-9:
            continue
        u = ((V[..., 0] - ax) * (cy - ay) - (V[..., 1] - ay) * (cx - ax)) / d
        v = ((bx - ax) * (V[..., 1] - ay) - (by - ay) * (V[..., 0] - ax)) / d
        at = (np.abs(V[..., 2] - (az + u * (bz - az) + v * (cz - az)) - LIFT) <= COVERED).all(axis=1)
        at &= np.abs((V[:, 1, 0] - V[:, 0, 0]) * (V[:, 2, 1] - V[:, 0, 1]) - (V[:, 1, 1] - V[:, 0, 1]) * (V[:, 2, 0] - V[:, 0, 0])) > 1e-6
        if not at.any():
            continue
        own = shapely.Polygon(t[:, :2])
        held = shapely.intersection(shapely.union_all(shapely.polygons(V[at][:, :, :2])).buffer(1e-4), own)
        if held.area < 0.01:
            continue
        if held.area >= own.area - 0.01:
            out[k], gone = np.zeros((0, 3, 3)), gone + 1
            continue
        out[k], cut = pieces(t, shapely.difference(own, held)), cut + 1
    return out, gone, cut


def strips(tri, tracks, cls):
    """A top triangle (3, 3) of a deck of class `cls` cut into the strips of the tracks with a style within STRIP_REACH
    m of it: [(class, (n, 3, 3))], or None where no such track lies near (the deck keeps its own class), nor an open
    one by a bridge's outline (concrete, beside a paved track's own area)."""
    import shapely
    import track_beds
    mx, my = float(tri[:, 0].mean()), float(tri[:, 1].mean())
    r = float(np.hypot(tri[:, 0] - mx, tri[:, 1] - my).max())   # (from any part of it)
    near = sorted((d, e, style_on(tracks, e, i, t)) for e, (d, i, t) in tracks.near(mx, my, STRIP_REACH + r).items())
    near = [(d, e, s) for d, e, s in near if s is not None]
    if not near:
        return None
    nearest = near[0][2]
    if not any(s in OPEN for _, _, s in near):
        return None if cls == "deck" else [(f"bed:{nearest}", tri[None])]
    own = shapely.Polygon(tri[:, :2])
    reach = own.buffer(3.5)
    width = lambda s: STRIP_OPEN if s in OPEN else track_beds.WIDTH.get(s, STRIP_OPEN)   # noqa: E731
    out, used = [], shapely.Polygon()
    g = STRIP_JOIN / 2
    for paved in (True, False):
        by = {}
        for _, e, s in near:
            if (s in OPEN) == paved:
                continue
            line = shapely.intersection(shapely.LineString(tracks.E[e]["p"]), reach)
            if not line.is_empty:
                by.setdefault(s, []).append(shapely.buffer(line, width(s), cap_style="flat", quad_segs=2))
        beds = {s: shapely.union_all(v) for s, v in by.items()}
        if not paved and beds:
            # (one bed: what lies between the open strips, under STRIP_JOIN m across, closed over; a closing keeps
            # each strip's outer edge. Each style its own first, then the rest of it to the nearest open track's)
            joined = {s: shapely.buffer(shapely.buffer(b, g, quad_segs=4), -g, quad_segs=4) for s, b in beds.items()}
            near_open = next(s for _, _, s in near if s in OPEN)
            whole = shapely.buffer(shapely.buffer(shapely.union_all(list(beds.values())), g, quad_segs=4), -g, quad_segs=4)
            joined[near_open] = shapely.union(joined.get(near_open, shapely.Polygon()),
                                              shapely.difference(whole, shapely.union_all(list(joined.values()))))
            beds = joined
        for s in sorted(beds, key=lambda s: (s != near[0][2], s)):
            b = shapely.difference(shapely.intersection(beds[s], own), used)
            if b.area > 1e-3:
                used = shapely.union(used, b)
                P = pieces(tri, b)
                if len(P):
                    out.append((f"bed:{s}", P))
    rest = pieces(tri, shapely.difference(own, used))
    if len(rest):
        out.append(("deck" if nearest in OPEN else f"bed:{nearest}", rest))
    return out


def on_bridges(decks, tracks, bridges):
    """A bridge's walkways (the module's text): decks.laid {area: {(ring, corner): (how far the survey had it over the
    deck, the span carries track alone)}} of each WALK area's outline corners within FLAT_REACH m of a track on a
    bridge span. bridges: per edge [[from, to], ...] m along it. Returns the counts."""
    import shapely
    roads = [j for j in range(len(decks.polys)) if decks.cls[j] == "road"]
    rtree = shapely.STRtree([decks.polys[j] for j in roads]) if roads else None
    roaded, n = {}, {"flat spans": 0, "spans with a carriageway": 0, "corners on bridges": 0, "on a flat span": 0}
    decks.laid = {}

    def span(e, m):
        for k, (a, b) in enumerate(bridges[e] if e < len(bridges) else ()):
            if a <= m <= b:
                key = (e, k)
                if key not in roaded:
                    E = tracks.E[e]
                    pts = [p for p, mm in zip(E["p"], E["m"]) if a <= mm <= b]
                    geom = shapely.LineString(pts) if len(pts) > 1 else shapely.Point(pts[0]) if pts else None
                    roaded[key] = bool(geom is not None and rtree is not None
                                       and len(rtree.query(geom, predicate="dwithin", distance=FLAT_REACH)))
                    n["spans with a carriageway" if roaded[key] else "flat spans"] += 1
                return not roaded[key]
        return None

    for j in range(len(decks.polys)):
        if decks.cls[j] not in WALK:
            continue
        got = {}
        for ri, ring in enumerate(decks.rings[j]):
            for k in range(len(ring)):
                x, y = float(ring[k, 0]), float(ring[k, 1])
                t = nearest_track(tracks, x, y, FLAT_REACH)
                flat = span(t[0], t[6]) if t is not None and t[6] is not None else None
                if flat is None:
                    continue   # (not on a bridge)
                got[ri, k] = (decks.up[j].get((round(x, 2), round(y, 2)), 0.0), flat)
                n["corners on bridges"] += 1
                n["on a flat span"] += flat
        if got:
            decks.laid[j] = got
    return n


def parapets(decks, tracks):
    """The parapets on the flat spans (the module's text): [(p, q, h, ix, iy)], p and q (x, y, z) the deck's edge
    under it, (ix, iy) the way to the track; and the counts."""
    edges, outer = [], {}
    for j, L in getattr(decks, "laid", {}).items():
        for ri, ring in enumerate(decks.rings[j]):
            for k in range(len(ring)):
                k2 = (k + 1) % len(ring)
                if (ri, k) not in L or (ri, k2) not in L or not (L[ri, k][1] and L[ri, k2][1]):
                    continue
                p, q = ring[k], ring[k2]
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                t = nearest_track(tracks, mx, my, FLAT_REACH)
                if t is None or t[1] < PARAPET_CLEAR:
                    continue
                e, d, tx, ty, _, _, m, hx, hy = t
                ex, ey = q[0] - p[0], q[1] - p[1]
                el = math.hypot(ex, ey) or 1e-9
                if abs(ex * hx + ey * hy) / el < PARAPET_ALONG:
                    continue   # (across the deck: an area's end, not its edge)
                lp, lq = ((v[1] - ty) * hx - (v[0] - tx) * hy for v in (p, q))
                side = 1 if lp + lq > 0 else -1
                bins = [(e, side, math.floor((m + (v[0] - tx) * hx + (v[1] - ty) * hy) / PARAPET_BIN)) for v in (p, q)]
                for b, lv in zip(bins, (lp, lq)):
                    outer[b] = max(outer.get(b, 0.0), abs(lv))
                edges.append((p, q, L[ri, k][0], L[ri, k2][0], e, bins, (lp, lq), ((tx - mx) / d, (ty - my) / d)))
    own = {}
    for p, q, op, oq, e, _, _, _ in edges:
        if op >= PARAPET_MIN and oq >= PARAPET_MIN:
            own.setdefault(e, []).append(min(op, oq))
    usual = {e: sorted(vs)[len(vs) // 2] for e, vs in own.items()}
    out, n = [], {"parapets from the survey": 0, "parapets on the other side": 0, "parapets of the standard height": 0}
    seen = set()
    for p, q, op, oq, e, bins, ls, (ix, iy) in edges:
        key = tuple(sorted(((round(float(p[0]), 1), round(float(p[1]), 1)), (round(float(q[0]), 1), round(float(q[1]), 1)))))
        if key in seen:
            continue   # (an edge two areas share: one wall)
        seen.add(key)
        mine = op >= PARAPET_MIN and oq >= PARAPET_MIN
        edge = all(abs(lv) >= outer[b] - PARAPET_OUTER for b, lv in zip(bins, ls))
        if not mine and not edge:
            continue
        u = usual.get(e)
        h = max(PARAPET_H[0], min(PARAPET_H[1], min(op, oq) if mine else u if u is not None else PARAPET_STD))
        out.append((tuple(map(float, p)), tuple(map(float, q)), h, ix, iy))
        n["parapets from the survey" if mine else "parapets on the other side" if u is not None else "parapets of the standard height"] += 1
    return out, n


def parapet_tris(par):
    """A parapet's triangles: its outer face from a metre under the deck's edge, its inner face PARAPET_T m towards
    the track, its top (src/groundDraw.js buildParapets)."""
    p, q, h, ix, iy = par

    def P(v, k, dz):
        return (v[0] + ix * PARAPET_T * k, v[1] + iy * PARAPET_T * k, v[2] + LIFT + dz)
    out = []
    for a, b, c, d in ((P(p, 0, -1), P(q, 0, -1), P(q, 0, h), P(p, 0, h)), (P(q, 1, 0), P(p, 1, 0), P(p, 1, h), P(q, 1, h)),
                       (P(p, 0, h), P(q, 0, h), P(q, 1, h), P(p, 1, h))):
        out += [[a, b, c], [a, c, d]]
    return out


def over_track(tracks, x, y, r):
    """[(top of rail, the wire's height over it)] of the tracks within r m of a point."""
    out = []
    for e, (_, i, t) in tracks.near(x, y, r).items():
        E = tracks.E[e]
        out.append((E["z"][i] + (E["z"][i + 1] - E["z"][i]) * t, E["wire"][i] + (E["wire"][i + 1] - E["wire"][i]) * t))
    return out


def tiles_of(box, T, E0, N0):
    """The tiles (e, n) a box (x0, y0, x1, y1) reaches."""
    return {(e, n) for e in range(math.floor((box[0] + E0) / T), math.floor((box[2] + E0) / T) + 1)
            for n in range(math.floor((box[1] + N0) / T), math.floor((box[3] + N0) / T) + 1)}


def box_of(decks, j):
    """Deck j's box: its outline's, and its triangles' points where it is a track's deck."""
    x0, y0, x1, y1 = decks.polys[j].bounds
    if decks.tin[j] is not None:
        v = decks.tin[j]["v"]
        x0, y0, x1, y1 = min(x0, v[:, 0].min()), min(y0, v[:, 1].min()), max(x1, v[:, 0].max()), max(y1, v[:, 1].max())
    return (float(x0), float(y0), float(x1), float(y1))


EDGE_REACH = 20.0    # m from a bridge baseline, excluding paths branching onto the bank
EDGE_STEP = 0.1      # m, short square returns at staircase and piers
EDGE_ERROR = 0.08    # m, keep a straight bay across the survey's centimetre scatter


def bridge_frame(r):
    """The city origin and the along/left unit vectors of a bridge (src/bridgeModels.js frame)."""
    x, y, a, b = r["axis"]
    length = math.hypot(a - x, b - y)
    if not length:
        raise ValueError(f"invalid bridge axis {r['id']}")
    return np.array([x, y]), np.array([[a - x, b - y], [y - b, a - x]]) / length


def bridge_box(r):
    x, y, a, b = r["axis"]
    w = 85 if r.get("profile") == "recesses" else EDGE_REACH
    return min(x, a) - w, min(y, b) - w, max(x, a) + w, max(y, b) + w


def cross_sections(decks, r, classes, stations, sign, outer=True):
    """Offset and fitted elevation at each cross section. Only intersect longitudinal limits of this
    deck, so an island path across a stair or a second crossing below cannot extend the parapet."""
    import shapely
    origin, axes = bridge_frame(r)
    near = decks.tree.query(shapely.box(*bridge_box(r))) if decks.tree is not None else []
    rings = [decks.rings[j][0] for j in sorted(near) if decks.cls[j] in classes]
    if not rings:
        raise ValueError(f"{r['id']}: no {classes} on deck")
    a, b = np.concatenate(rings), np.concatenate([np.roll(q, -1, axis=0) for q in rings])
    for p in (a, b):
        p[:, :2] = (p[:, :2] - origin) @ axes.T
        p[:, 1] *= sign
    keep = (np.maximum(a[:, 1], b[:, 1]) > 0) & (np.abs(b[:, 0] - a[:, 0]) > 1e-8)
    a, b = a[keep], b[keep]
    out = []
    for start in range(0, len(stations), 256):
        s = stations[start:start + 256]
        t = (s[:, None] - a[:, 0]) / (b[:, 0] - a[:, 0])
        l = a[:, 1] + t * (b[:, 1] - a[:, 1])
        z = a[:, 2] + t * (b[:, 2] - a[:, 2])
        hit = (t >= -1e-8) & (t <= 1 + 1e-8) & (l > 0) & (l <= EDGE_REACH)
        # Recessed strips, sidewalk and edge paving meet at the same grade to within a kerb.
        # Ignore a separate island landing beyond the walkway (Legií).
        inner = np.min(np.where(hit, l, np.inf), axis=1, initial=np.inf)
        if classes == ("sidewalk", "paved"):
            hit &= l <= inner[:, None] + 7
        if not hit.any(axis=1).all():
            gap = s[np.flatnonzero(~hit.any(axis=1))[0]]
            raise ValueError(f"{r['id']}: no {classes} on side {sign} at {gap:.2f} m")
        levels = np.where(hit, z, np.nan)
        if np.any(np.nanmax(levels, axis=1) - np.nanmin(levels, axis=1) > 0.4):
            raise ValueError(f"{r['id']}: ambiguous levels on side {sign} at {s[0]:.2f}–{s[-1]:.2f} m")
        idx = np.arange(len(s)), np.argmax(np.where(hit, l if outer else -l, -np.inf), axis=1)
        out.append(np.column_stack([l[idx], z[idx]]))
    return np.concatenate(out).T


def bridge_walks(truth):
    """Only the placement facts which affect the model cutter and the drawn sidewalk."""
    return [{k: r[k] for k in ("id", "axis", "spans", "completeWalk")}
            for r in truth.get("bridgeEdges", {}).get("crossings", []) if r.get("completeWalk")]


def city_decks(root=ROOT):
    """Use the same completed walks for the network and the bridge ways as for the drawn decks."""
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        decks = Decks(json.load(f)["areas"], city_tracks(root))
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        complete_walks(decks, bridge_walks(json.load(f)))
    return decks


def complete_walks(decks, walks):
    """Between a surveyed kerb and its outer apron, use the opposite walk's elevation. Build a
    normal sidewalk so the shell cutter, fitted levels, top, ends and underside agree.
    Return the added areas for the feature layer's own deck index."""
    import shapely
    added = []
    for r in walks:
        sign = {"left": 1, "right": -1}[r["completeWalk"]]
        origin, axes = bridge_frame(r)
        a, b = r["spans"]
        s = np.linspace(a, b, math.ceil((b - a) / SIDE_PIECE) + 1)
        inner, street = cross_sections(decks, r, ("road",), s, sign)
        outer, _ = cross_sections(decks, r, ("paved",), s, sign, outer=False)
        _, z = cross_sections(decks, r, ("sidewalk",), s, -sign)
        if np.any((outer - inner < 1) | (outer - inner > 4) | (np.abs(z - street) > 0.35)):
            raise ValueError(f"{r['id']}: unverified sidewalk gap")

        # Trace the inner edge forwards and the outside back to the start.
        sl = np.column_stack([np.r_[s, s[::-1]], sign * np.r_[inner, outer[::-1]]])
        ring = np.column_stack([origin + sl @ axes, np.r_[z, z[::-1]]])
        poly = shapely.Polygon(ring[:, :2])
        if any(decks.cls[j] == "sidewalk" and poly.intersection(decks.polys[j]).area > 0.1
               for j in decks.tree.query(poly)):
            raise ValueError(f"{r['id']}: sidewalk already present")
        added.append({"c": "sidewalk", "l": 1, "r": ring.tolist()})
        decks.add(-len(added), added[-1])
        decks.tree = shapely.STRtree(decks.polys)
    return added


def railing_run(decks, r, side, sign, start, end):
    """Reduce the paving to its corners between special posts. A pier's plinth projects
    through the rail. The rail itself continues to the plinth along the adjacent bays."""
    import shapely
    posts = r.get("posts", {})
    kind = posts.get("kind")
    special = [m for m in posts.get(side, []) if start <= m <= end]
    s = np.unique(np.r_[np.linspace(start, end, math.ceil((end - start) / EDGE_STEP) + 1), special])
    l, z = cross_sections(decks, r, ("sidewalk", "paved"), s, sign)
    if kind in ("pier", "block"):
        reach = 2.8 if kind == "pier" else 1.0
        keep = np.ones(len(s), bool)
        for m in special:
            if start < m < end:
                keep &= np.abs(s - m) > reach
        l = np.interp(s, s[keep], l[keep])
    # A cap group marks the roots and nose of a rounded lookout. Read its roots
    # on the straight, away from the almost perpendicular first and last chord.
    special_ids = np.searchsorted(s, special)
    bows = {}
    if kind == "cap":
        if len(special_ids) % 3 or any(m < start + 0.25 or m > end - 0.25 for m in special):
            raise ValueError(f"{r['id']}: incomplete lookout on {side}")
        for i, j, k in special_ids.reshape(-1, 3):
            l[i] = l[np.searchsorted(s, s[i] - 0.25)]
            l[k] = l[np.searchsorted(s, s[k] + 0.25)]
            for a, b in ((i, j), (j, k)):
                dx, dy = s[b] - s[a], l[b] - l[a]
                rise = (l[a:b] - l[a]) * dx - (s[a:b] - s[a]) * dy
                bows[a] = round(float(np.max(rise) / math.hypot(dx, dy)), 2)
                if not 0 < bows[a] < 1:
                    raise ValueError(f"{r['id']}: missing lookout at {s[a]}")
    ids = np.unique(np.r_[0, special_ids, len(s) - 1])
    run = []
    # A lattice bay turns at the nose of a rounded projection, a capped return
    # follows its curve. Keep these straight chords within the coping width.
    tolerance = 0.39 if r["profile"] == "lattice" else 0.17 if kind == "cap" else EDGE_ERROR
    for i, j in zip(ids, ids[1:]):
        first = len(run)
        if i not in bows:
            line = shapely.LineString(np.column_stack([s[i:j + 1], l[i:j + 1]]))
            run.extend([[round(u, 2), round(sign * v, 2)] for u, v in list(line.simplify(tolerance).coords)[:-1]])
        else:
            run.append([float(s[i]), round(sign * float(l[i]), 2)])
        if s[i] in special:
            run[first].append(kind)
            if i in bows:
                run[-1].append(bows[i])
    run.append([end, round(sign * float(l[-1]), 2)])
    if end in special:
        run[-1].append(kind)
    return run, s, z + LIFT


def bridge_profiles(truth, decks, walls=None):
    """Common fitted profiles for the feature and deck builds. A run always has its complete
    repeat origin and grade on both sides of any tile joint. Only decks need wall profiles."""
    import shapely
    lamps = {s["id"]: s for s in truth.get("streetLamps", {}).get("streets", [])}
    out, ids = [], set()
    for r in truth.get("bridgeEdges", {}).get("crossings", []):
        if r["id"] in ids or not r.get("source") or r["pitch"] <= 0:
            raise ValueError(f"invalid bridge edge {r['id']}")
        ids.add(r["id"])
        profile = dict(r)
        if "lamps" in r:
            lamp = lamps[r["lamps"]]
            profile.update(head=lamp["lamp"], extend=lamp.get("extend", False))
        spans = r["spans"]
        if r["profile"] == "recesses":
            if walls is None:
                continue
            origin, axes = bridge_frame(r)
            lo, hi = spans
            pts = np.array([p for wall in walls for p in wall[:2]], float).reshape(-1, 3)
            s, l = ((pts[:, :2] - origin) @ axes.T).T
            use = (s >= lo - 2) & (s <= hi + 2) & (abs(l) < 85)
            order = np.argsort(s[use])
            s, z = s[use][order], pts[use, 2][order] + LIFT
            if len(s) < 2 or s[0] > lo + 3 or s[-1] < hi - 3:
                raise ValueError(f"{r['id']}: missing fitted wall")
            stations = np.linspace(lo, hi, math.ceil((hi - lo) / RING_STEP) + 1)
            grade = np.interp(stations, s, z)
        else:
            grades = []
            for side, sign in (("left", 1), ("right", -1)):
                profile[side] = []
                last = -math.inf
                limits = spans[side] if isinstance(spans, dict) else [spans]
                posts = r.get("posts", {}).get(side, [])
                if not limits or sorted(set(posts)) != posts or any(not any(a <= m <= b for a, b in limits) for m in posts):
                    raise ValueError(f"invalid {side} limits or posts on {r['id']}")
                for a, b in limits:
                    if a <= last or b <= a:
                        raise ValueError(f"invalid {side} run on {r['id']}")
                    run, s, z = railing_run(decks, r, side, sign, a, b)
                    profile[side].append(run)
                    grades.append((s, z))
                    last = b
            lo, hi = min(s[0] for s, _ in grades), max(s[-1] for s, _ in grades)
            stations = np.linspace(lo, hi, math.ceil((hi - lo) / RING_STEP) + 1)
            levels = np.array([np.interp(stations, s, z, left=np.nan, right=np.nan) for s, z in grades])
            covered = np.any(np.isfinite(levels), axis=0)
            stations = stations[covered]
            levels = levels[:, covered]
            if np.any(np.nanmax(levels, axis=0) - np.nanmin(levels, axis=0) > 0.35):
                raise ValueError(f"{r['id']}: different decks at opposing edges")
            grade = np.nanmean(levels, axis=0)
        line = shapely.LineString(np.column_stack([stations, grade]))
        profile["level"] = [[round(s, 2), round(z, 3)] for s, z in line.simplify(0.018).coords]
        out.append(profile)
    return out


def arch_pins(r, models):
    """Slice the Mosty 3D arch at each hanger station. Locate paired pins inboard of the
    narrower outside face. Intersect their verticals with the underside, including both
    forks at either end. Test each side separately, since the mesh isn't symmetric."""
    origin, axes = bridge_frame(r)
    h = r["hangers"]
    a, b = h["ends"]
    p = models.reshape(-1, 3).copy()
    p[:, :2] = (p[:, :2] - origin) @ axes.T
    p[:, 1] -= h["origin"] + h["drift"] * p[:, 0]
    tri = p.reshape(-1, 3, 3)
    close = (abs(tri[:, :, 1]) < 2 * h["lateral"]).any(axis=1)
    tri = tri[close]
    out = []
    for s in np.linspace(a, b, h["pairs"]):
        floor = np.interp(s, *np.asarray(r["level"]).T) + TRACK_OVER
        cut = tri[(tri[:, :, 0].min(axis=1) <= s) & (tri[:, :, 0].max(axis=1) > s)]
        u, v = cut.reshape(-1, 3), np.roll(cut, 1, axis=1).reshape(-1, 3)
        hit = (u[:, 0] > s) != (v[:, 0] > s)
        u, v = u[hit], v[hit]
        xy = u[:, 1:] + (v[:, 1:] - u[:, 1:]) * ((s - u[:, 0]) / (v[:, 0] - u[:, 0]))[:, None]
        seg = xy.reshape(-1, 2, 2)
        seg = seg[(seg[:, :, 1] > floor).all(axis=1)]
        if not len(seg):
            raise ValueError(f"{r['id']}: missing arch at {s:.2f} m")
        half = min(seg[:, :, 0].max(), -seg[:, :, 0].min()) - h["inset"]
        top = []
        for l in (-half, half):
            v, w = seg[:, 0], seg[:, 1]
            hit = (v[:, 0] > l) != (w[:, 0] > l)
            if not hit.any() or not 0 < half < h["lateral"]:
                raise ValueError(f"{r['id']}: pin off arch at {s:.2f} m")
            v, w = v[hit], w[hit]
            z = v[:, 1] + (w[:, 1] - v[:, 1]) * (l - v[:, 0]) / (w[:, 0] - v[:, 0])
            top.append(round(float(z.min()), 3))
        out.append([round(float(s), 4), round(float(half), 3), *top])
    return out


def bridge_models(root=ROOT):
    """Read only bridge models from the city's quantized building chunks."""
    import tile_objects
    with open(os.path.join(root, "data", "city.geo.json"), encoding="utf-8") as f:
        geo = json.load(f)["buildings"]
    with open(os.path.join(root, "data", geo["file"]), "rb") as f:
        parts = [p for p, _ in tile_objects.decode_buildings(geo, f.read(), only_kind=1)]
    return np.concatenate(parts) if parts else np.empty((0, 3))


def edge_profiles(truth, T, E0, N0, decks, walls, models):
    """Only the page's fields are part of either a tile or its key."""
    by = {}
    fields = ("id", "profile", "axis", "pitch", "estimated", "level", "left", "right", "arches", "markings", "path", "pathInfill")
    for p in bridge_profiles(truth, decks, walls):
        r = {k: p[k] for k in fields if k in p}
        if "hangers" in p:
            r["hangers"] = {k: v for k, v in p["hangers"].items() if k != "inset"}
            r["hangers"]["crown"] = arch_pins(p, models)
        for key in tiles_of(bridge_box(r), T, E0, N0):
            by.setdefault(key, []).append(r)
    return by


def keyed(decks, tracks, index, T, E0, N0, profiles=None):
    """{(e, n): {part: digest}} of every tile an area reaches (tools/layer_keys.py): the areas that reach it, in their
    order, each with the areas and the tracks within REACH m of it; the tile's ground; the graph."""
    import shapely
    import layer_keys
    boxes = [box_of(decks, j) for j in range(len(decks.polys))]
    own = [layer_keys.hash_of({"c": decks.cls[j], "r": decks.rings[j], "t": decks.t[j],
                               "tin": decks.tin[j], "up": sorted(decks.up[j].items())}) for j in range(len(boxes))]
    tree = shapely.STRtree([shapely.box(*b) for b in boxes]) if boxes else None
    E = sorted(tracks.E) if tracks is not None else []
    eh = [layer_keys.hash_of(tracks.E[e]) for e in E]
    ebox = [shapely.box(*np.min(tracks.E[e]["p"], axis=0), *np.max(tracks.E[e]["p"], axis=0)) for e in E]
    etree = shapely.STRtree(ebox) if ebox else None
    G, graph = layer_keys.ground(index), index.get("graph")
    by = {}
    for j, b in enumerate(boxes):
        q = shapely.box(b[0] - REACH, b[1] - REACH, b[2] + REACH, b[3] + REACH)
        near = sorted(own[k] for k in tree.query(q).tolist() if k != j)
        tr = sorted(eh[k] for k in etree.query(q).tolist()) if etree is not None else None
        h = layer_keys.hash_of([own[j], near, tr])
        for c in tiles_of(b, T, E0, N0):
            by.setdefault(c, []).append(h)
    deps = {c: {"areas": layer_keys.hash_of(v), "ground": G.get(c), "graph": graph} for c, v in by.items()}
    for c, runs in (profiles or {}).items():
        if c in deps:
            deps[c]["edges"] = layer_keys.hash_of(runs)
    return deps


def build(decks, tracks, ground, T, E0, N0, log=print, only=None, walls=()):
    """{(e, n): {class: [corner, ...]}} of the decks' triangles by tile, and the counts. only: these tiles alone (the
    areas that reach them built, the others' triangles left out), as a build of every tile has them. walls: the
    parapets (`parapets`), as `wall` triangles."""
    out = {}
    n = {"areas": 0, "top": 0, "in space": 0, "outline under another area": 0, "own": 0, "cut by the ground": 0, "in strips": 0,
         "sides": 0, "sides in space": 0, "thinned": 0, "tin": sum(1 for t in decks.tin if t is not None)}

    def put(tri, c):
        mx, my = (tri[0][0] + tri[1][0] + tri[2][0]) / 3, (tri[0][1] + tri[1][1] + tri[2][1]) / 3
        key = (math.floor((mx + E0) / T), math.floor((my + N0) / T))
        out.setdefault(key, {}).setdefault(c, []).extend(tri)

    for j in range(len(decks.polys)):
        if only is not None and not (tiles_of(box_of(decks, j), T, E0, N0) & only):
            continue
        c = decks.cls[j]
        tris = decks.top(j)
        if not len(tris):
            continue
        mid = tris.mean(axis=1)
        keep = np.ones(len(tris), bool)
        if c == "deck" and decks.tin[j] is None:   # (a track's own deck is drawn whole)
            pi, di, z = decks.hits(mid[:, 0], mid[:, 1], skip=("roof", "deck"))
            under = np.abs(z - mid[pi, 2]) <= OUTLINE_REACH
            cut = np.zeros(len(tris), bool)
            cut[np.unique(pi[under])] = True
            n["outline under another area"] += int((cut & keep).sum())
            keep &= ~cut
        # (over a track: one thickness an area, as thin as the wire asks; nothing in the trams' space)
        thin = decks.t[j]
        if tracks is not None:
            for k, t in enumerate(tris):
                if not tracks.near(mid[k, 0], mid[k, 1], ENVELOPE + MESH):
                    continue
                for v in (*t, (t[0] + t[1]) / 2, (t[1] + t[2]) / 2, (t[2] + t[0]) / 2, mid[k]):
                    for zr, wh in over_track(tracks, v[0], v[1], TRACK_NEAR):
                        if v[2] >= zr + TRACK_OVER:
                            thin = max(SLAB_MIN, min(thin, v[2] - zr - wh - SLAB_OVER))
                if keep[k] and any(zr + RAIL_OVER < mid[k, 2] < zr + wh + SLAB_OVER for zr, wh in over_track(tracks, mid[k, 0], mid[k, 1], ENVELOPE)):
                    keep[k] = False
                    n["in space"] += 1
            if thin < decks.t[j]:
                n["thinned"] += 1
        n["areas"] += 1
        # (the tiles' ground holds this surface already: the top cut along its triangles; then a track's strips)
        parts, gone, cut = ground_cut(tris[keep], ground)
        n["own"] += gone
        n["cut by the ground"] += cut
        stripped = tracks is not None and (c in STRIPPED or decks.tin[j] is not None)
        side = "slab" if c != "roof" else c
        for P in parts:
            for t in P:
                got = strips(t, tracks, c) if stripped else None
                n["in strips"] += got is not None
                for cc, Q in got or [(c, t[None])]:
                    for p, q, r in Q.tolist():
                        put([(p[0], p[1], p[2] + LIFT), (q[0], q[1], q[2] + LIFT), (r[0], r[1], r[2] + LIFT)], cc)
                n["top"] += 1
        if c != "deck":   # (the underside: of every triangle the area has but those in the trams' space)
            for t in decks.top(j, None):
                m = t.mean(axis=0)
                if tracks is not None and any(zr + RAIL_OVER < m[2] - thin < zr + wh + SLAB_OVER for zr, wh in over_track(tracks, m[0], m[1], ENVELOPE)):
                    continue
                p, q, r = (tuple(map(float, v)) for v in t)
                put([(p[0], p[1], p[2] - thin), (r[0], r[1], r[2] - thin), (q[0], q[1], q[2] - thin)], side)
        for ring in decks.rings[j]:
            ring = decks.cap_all(ring.copy(), j)
            for p, q in zip(ring, np.roll(ring, -1, axis=0)):
                # (in pieces of at most SIDE_PIECE m, those in the trams' space left out: an outline crossing a track
                # under the wire stood across it, Královka's footbridge 3.6-3.7 m over the south track, #1145)
                k = max(1, math.ceil(math.dist(p[:2], q[:2]) / SIDE_PIECE)) if tracks is not None else 1
                for i in range(k):
                    u, w = i / k, (i + 1) / k
                    a = tuple(float(p[m] + (q[m] - p[m]) * u) + (LIFT if m == 2 else 0.0) for m in range(3))
                    b = tuple(float(p[m] + (q[m] - p[m]) * w) + (LIFT if m == 2 else 0.0) for m in range(3))
                    if tracks is not None:
                        mx, my, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
                        if any(zr + RAIL_OVER < mz < zr + wh + SLAB_OVER for zr, wh in over_track(tracks, mx, my, ENVELOPE)):
                            n["sides in space"] += 1
                            continue
                    a0, b0 = (a[0], a[1], a[2] - thin), (b[0], b[1], b[2] - thin)
                    put([a0, b0, b], side)
                    put([a0, b, a], side)
                n["sides"] += 1
    for par in walls:
        for tri in parapet_tris(par):
            put(tri, "wall")
    if only is not None:
        out = {k: v for k, v in out.items() if k in only}
    return out, n


def decks_file(name, graph, by_class, box, profiles=()):
    """A tile's file from its triangles by class."""
    pts = np.asarray([p for c in sorted(by_class) for p in by_class[c]], float)
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(pts[:, 2].mean()), 2)]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "runs": [[len(by_class[c]), *rgb(c), 0] for c in sorted(by_class)],
              "classes": sorted(by_class)}
    if profiles:
        header["edges"] = profiles
    return tile_file.pack(header, (pts - np.asarray(o)).astype("<f4").tobytes())


def write(out, graph, index, root=ROOT, kept=None, profiles=None):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): ([bytes a tile], the tiles
    built {name: {layer: entry}}, their files {digest: bytes}). kept: {name: ((e, n), entry, file)} of the tiles not
    built, written as they are."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes, built, blobs = set(), [], {}, {}
    for (e, n), by_class in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = decks_file(name, graph, by_class, box, (profiles or {}).get((e, n)))
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": sum(len(v) for v in by_class.values()) // 3}
        sizes.append(len(blob))
        built[name], blobs[entry[LAYER]["digest"]] = {LAYER: entry[LAYER]}, blob
    for name, ((e, n), e_, blob) in sorted((kept or {}).items()):
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = dict(e_)
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no deck now: its old file)
    index.setdefault("layers", {})[LAYER] = {"edges": 1}
    import sources
    index["provenance"] = sources.stamp("tile_decks.py", prev=index.get("provenance"), lists={
        "decks": sources.single("structures", "zps", sum(e[LAYER]["count"] for e in entries.values() if LAYER in e), "triangles of the survey's decks: tops, undersides, sides")})
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes, built, blobs


def city_tracks(root=ROOT):
    """tile_bridges.Tracks of the city's edges with the wire's height, each edge with its rails' `lift` over their bed
    at its points and its `styles` where data/city.styles.json has them; None with no data/city.wire.json."""
    import tile_bridges
    import tile_tracks
    import track_graph

    def read(name):
        with open(os.path.join(root, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    if not os.path.exists(os.path.join(root, "data", "city.wire.json")):
        return None
    graph, heights, W = read("graph"), read("heights"), read("wire")
    try:
        ST = read("styles")
    except OSError:
        ST = {}
    L, styles = ST.get("lift") or {}, ST.get("styles") or []
    edges, lifts, ms = [], {}, {}
    for e in range(len(graph["edges"]["a"])):
        z = tile_tracks.heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        if z is None or len(pts) < 2:
            continue
        lift = (L["v"][e], L["step"], L["unit"]) if L.get("v") and L["v"][e] else None
        P = tile_tracks.edge_points(pts, z, heights["step"], [], lift)
        h = W["h"].get(str(e))
        wh = [tile_tracks.along(h, W["step"], W["unit"], p[5]) for p in P] if h else [W.get("normal", NORMAL)] * len(P)
        edges.append((e, [(p[0], p[1]) for p in P], [p[2] for p in P], wh))
        if lift:
            lifts[e] = [p[4] for p in P]
        ms[e] = [p[5] for p in P]
    tracks = tile_bridges.Tracks(edges)
    for e, v in lifts.items():
        tracks.E[e]["lift"] = v
    for e, v in ms.items():
        tracks.E[e]["m"] = v   # (m along the edge at each point: a bridge's span, `lay`)
        if e < len(styles) and styles[e]:
            tracks.E[e]["styles"] = styles[e]   # ([[m from, m to, style], ...]: a track's strips on a deck, `strips`)
    return tracks


def main():
    import geo as G
    import layer_keys
    import stepcache
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="build every tile, whatever its key (tools/layer_keys.py)")
    ap.add_argument("--plan", action="store_true", help="say which tiles' keys changed and why; build nothing")
    ap.add_argument("--tiles", default="", help="build these tiles too (names, comma-separated): a check of the keys' reach")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    tr = None
    if not a.plan:   # (what the run reads: the tiles' keys, tools/layer_keys.py reads)
        tr = stepcache._Tracer(ROOT, os.path.join(tile_file.layers_dir(ROOT), "tile_decks.trace"))
        tr.install()
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        graph = json.load(f)["build"]
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if index.get("graph") != graph:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph}: python -P -E tools/rebuild.py")
    tracks = city_tracks()
    if tracks is None:
        print("no data/city.wire.json: the decks over a track keep their whole thickness (tools/edge_wire.py)")
    T, (E0, N0) = index["tile"], index["origin"]
    decks = Decks(areas, tracks)
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    complete_walks(decks, bridge_walks(truth))
    walls, laid = [], {}
    if tracks is not None:
        with open(os.path.join(ROOT, "data", "city.structures.json"), encoding="utf-8") as f:
            laid = on_bridges(decks, tracks, json.load(f)["bridges"])
        walls, pn = parapets(decks, tracks)
        laid.update(pn)
    profiles = edge_profiles(truth, T, E0, N0, decks, walls, bridge_models())
    deps = keyed(decks, tracks, index, T, E0, N0, profiles)
    taken = layer_keys.taken(tr) if tr else ()
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    names = {c: names.get(c) or G.tile_name(*c) for c in deps}
    dd = {names[c]: v for c, v in deps.items()}
    K = layer_keys.Keys("tile_decks")
    keys, stale = layer_keys.plan(K, dd, a.all, [t for t in a.tiles.split(",") if t], "tile_decks")
    if a.plan:
        for t, ws in sorted(stale.items())[:40]:
            print(f"  {t}: {'; '.join(ws)}")
        if len(stale) > 40:
            print(f"  and {len(stale) - 40} more")
        return 0
    only = {c for c in deps if names[c] in stale}
    out, n = build(decks, tracks, tile_objects.CityGround(index), T, E0, N0, only=None if len(only) == len(deps) else only,
                   walls=walls)
    at = {names[c]: c for c in deps}
    kept = {t: (at[t], e, b) for t, (e, b) in layer_keys.kept(K, dd, stale, LAYER).items()}
    sizes, built, blobs = write(out, graph, index, kept=kept, profiles=profiles)
    modules, pkgs, _, missing = tr.found()
    if missing:
        raise SystemExit(f"tile_decks: {missing} child process(es) left no trace")
    K.note(sorted(stale), keys, dd, layer_keys.reads(tr, modules, pkgs, taken=taken), built, blobs)
    K.k["tiles"] = {t: v for t, v in K.k["tiles"].items() if t in keys}   # (a tile no area reaches now: no key)
    K.save()
    print(f"{len(only)} of {len(deps)} tiles built, {len(kept)} kept as they were")
    print("  bridges' walkways and parapets: " + ", ".join(f"{k} {v}" for k, v in laid.items()))
    print(f"decks: {n['areas']} areas of level 1 or more, {n['top']} triangles on top ({n['outline under another area']} of a bridge's outline "
          f"under another area, {n['in space']} in the trams' space, {n['own']} the ground's own left out and {n['cut by the ground']} cut "
          f"along it, {n['in strips']} cut into a track's strips), "
          f"{n['sides']} sides ({n['sides in space']} pieces in the trams' space left out), {n['thinned']} areas thinned over a track, {n['tin']} tracks' decks in the build's triangles")
    if sizes:
        s = sorted(sizes)
        print(f"  files: {sum(s) / 1e6:.2f} MB over {len(s)} tiles, a tile {s[len(s) // 2] / 1e3:.1f} kB median, {s[-1] / 1e3:.1f} kB at most; {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
