# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands under a roof on posts: its posts, and the metro staircase with its low wall and its glass (#199).

IPR's model of a roof on posts is a roof with its walls dropped to the street, so tools/tile_passages.py lifts it off the
ground, and it hung in the air. The survey knows what carries it (tools/zps_pieces.py): the posts' feet, the low bases
rows of posts stand on, and the staircases under a roof. `stand()` gives a roof its parts, by one rule for all:

- **A staircase under the roof** is a metro entrance: a low wall round it, posts on the wall every PANE m or less, and
  glass between them up to the roof. One side is left open: the side that alone has the survey's staircase edge and no
  wall. Where the survey draws all sides alike (a roof just over its staircase: a glass box, Palmovka, Na Knížecí) it is
  the end with more to walk on before it.
- **Posts** where the survey has their feet, and along its low bases. The rest of a roof over a staircase is carried in
  line with the staircase's wall on the tracks' side, every SPAN m or less, and at the ends of its other wall: never at
  the platform's edge (Vltavská, Smíchovské nádraží; photographs, #199). A roof with neither has one row down its middle.
- **Colours** of a place are facts (data/truth.json `canopies`: photographs), else grey.

A part is (its corners (n, 3), three a triangle, `k`, its colour): `k` as a tile's file has it, PLAIN or GLASS.
"""
import math

import numpy as np
import shapely

PLAIN, GLASS = 1, 2
LOW = 1.1          # m: the low wall round a staircase
THICK = 0.18       # m: how thick it is
PANE = 2.2         # m between the posts of the glass
SPAN = 5.0         # m between a roof's posts
FRAME, POST = 0.10, 0.20   # m: a glass wall's post, a roof's
BASE = 0.45        # m: a surveyed base's height
SUNK = 0.4         # m a part goes under the ground at its foot
BOX = 0.75         # of a roof's plan: a staircase that fills it makes it a glass box
OWN_POST = (1e-4, 1.0)     # m2: a surveyed foot of this size is a post's
GREY = {"roof": "#a9a7a0", "frame": "#4b4f52", "wall": "#8b8a84", "glass": "#9db4c0"}


def quad(p, out, n):
    """A flat piece's two triangles, their faces the way `n` says."""
    p = np.asarray(p, float)
    for t in (p[[0, 1, 2]], p[[0, 2, 3]]):
        c = np.cross(t[1] - t[0], t[2] - t[0])
        if np.linalg.norm(c) > 1e-6:
            out.append(t if c @ n > 0 else t[::-1])


def block(corners, z0, z1, out):
    """An upright block over a convex plan (n, 2) from z0 to z1, and its top."""
    c = np.asarray(corners, float)
    mid = c.mean(axis=0)
    for a, b in zip(c, np.roll(c, -1, axis=0)):
        if math.dist(a, b) > 1e-3:
            quad([[*a, z0], [*b, z0], [*b, z1], [*a, z1]], out, np.array([*((a + b) / 2 - mid), 0.0]))
    for i in range(1, len(c) - 1):
        t = np.array([[*c[0], z1], [*c[i], z1], [*c[i + 1], z1]])
        out.append(t if np.cross(t[1] - t[0], t[2] - t[0])[2] > 0 else t[::-1])


def post(at, along, wide, z0, z1, out):
    """A square post `wide` m across, its sides along `along`."""
    u = np.asarray(along, float) * wide / 2
    v = np.array([-u[1], u[0]])
    block([at - u - v, at + u - v, at + u + v, at - u + v], z0, z1, out)


def sides(ring):
    """A closed outline's sides [(from, to)], the slivers left out."""
    c = shapely.get_coordinates(ring)
    return [(a, b) for a, b in zip(c[:-1], c[1:]) if math.dist(a, b) > 0.05]


def spread(a, b, most):
    """Points from a to b, `most` m apart or less, both ends among them."""
    n = max(1, math.ceil(math.dist(a, b) / most - 1e-6))
    return [a + (b - a) * i / n for i in range(n + 1)]


def open_sides(edge, survey, box):
    """Which of a staircase's sides one walks in by (their numbers)."""
    lines = survey.near("edges", shapely.union_all([shapely.LineString(s) for s in edge]).buffer(0.5))
    drawn = shapely.union_all(lines).buffer(0.25) if lines else shapely.Polygon()
    got = [i for i, s in enumerate(edge) if shapely.LineString(s).intersection(drawn).length > 0.6 * math.dist(*s)]
    if got and not box and sum(math.dist(*edge[i]) for i in got) < 0.5 * sum(math.dist(*s) for s in edge):
        return got
    # (its two ends: the shortest sides over a metre and a half; the one with more to walk on before it)
    ends = sorted((i for i, s in enumerate(edge) if math.dist(*s) > 1.5), key=lambda i: math.dist(*edge[i]))[:2]
    room = shapely.union_all([shapely.LineString(s) for s in edge]).convex_hull

    def before(i):
        g = shapely.LineString(edge[i]).buffer(3.0, cap_style="flat").difference(room)
        return round(shapely.union_all(survey.near("walks", g)).intersection(g).area, 1)
    return [max(ends, key=before)] if ends else []


def enclosure(stair, survey, box, floor, under, look, parts):
    """A staircase's low wall, its posts and its glass, up to the roof's underside: the sides [(from, to, open?)]."""
    edge = sides(stair.simplify(0.35 if not box else 0.6).exterior)
    walk_in = open_sides(edge, survey, box)
    wall, frame, glass = parts["wall"], parts["frame"], parts["glass"]
    mid = np.array(stair.centroid.coords[0])
    for i, (a, b) in enumerate(edge):
        t = (b - a) / math.dist(a, b)
        n = np.array([-t[1], t[0]])
        n = n if n @ (mid - a) > 0 else -n     # (into the staircase)
        for p in (a, b):
            post(p + (n * FRAME / 2), t, FRAME, floor(p) - SUNK, under + 0.03, frame)
        if i in walk_in:
            continue
        low = min(floor(a), floor(b))
        block([a, b, b + n * THICK, a + n * THICK], low - SUNK, low + LOW, wall)
        for p in spread(a, b, PANE)[1:-1]:
            post(p + n * THICK / 2, t, FRAME, low + LOW - 0.02, under + 0.03, frame)
        p, q = a + n * THICK / 2, b + n * THICK / 2
        quad([[*p, low + LOW], [*q, low + LOW], [*q, under], [*p, under]], glass, np.array([*-n, 0.0]))
        # (a rail along the glass's middle)
        rail = low + LOW + (under - low - LOW) * 0.5
        block([p - n * 0.03, q - n * 0.03, q + n * 0.03, p + n * 0.03], rail - 0.03, rail + 0.03, frame)
    return [(a, b, i in walk_in) for i, (a, b) in enumerate(edge)]


def rows(plan, stairs, drawn, tracks):
    """The places of the posts of a roof's part with no staircase under it."""
    inner = plan.buffer(-0.4)
    free = plan.buffer(-0.1).difference(shapely.union_all(stairs).buffer(1.2)) if stairs else inner
    out = []
    for edge in drawn:
        long = sorted((s for s in edge if not s[2]), key=lambda s: -math.dist(s[0], s[1]))[:2]
        if tracks is not None:
            long.sort(key=lambda s: shapely.LineString(s[:2]).centroid.distance(tracks))
        for k, (a, b, _) in enumerate(long):
            t = (b - a) / math.dist(a, b)
            line = shapely.LineString([a - t * 60, b + t * 60])
            for g in shapely.get_parts(line.intersection(free)):
                if g.length > 1.0:
                    p, q = shapely.get_coordinates(g)[[0, -1]]
                    # (a roof ends a little past its last post)
                    p, q = (e + t * 0.35 * np.sign((m - e) @ t) if plan.boundary.distance(shapely.Point(e)) < 0.2 else e
                            for e, m in ((p, q), (q, p)))
                    out += spread(p, q, SPAN) if k == 0 else [p, q]
    if not drawn:
        r = shapely.get_coordinates(plan.minimum_rotated_rectangle.exterior)[:4]
        if math.dist(r[0], r[1]) > math.dist(r[1], r[2]):
            r = np.roll(r, -1, axis=0)
        line = shapely.LineString([(r[0] + r[1]) / 2, (r[2] + r[3]) / 2])
        for g in shapely.get_parts(line.intersection(inner)):
            if g.length > 0.5:
                out += spread(*shapely.get_coordinates(g)[[0, -1]], SPAN)
    return out


def stand(plan, under, survey, ground, tracks=None, look=None):
    """([(corners, k, colour)], {what: how many}) of what stands under a roof of outline `plan` whose underside is at
    `under`. `survey`: zps_pieces.Pieces; `ground(xs, ys)`; `tracks`: their lines near it, one geometry; `look`: the
    place's colours."""
    look = {**GREY, **(look or {})}
    parts = {"wall": [], "frame": [], "glass": []}
    c = shapely.get_coordinates(plan)
    level = ground(c[:, 0], c[:, 1])
    level = float(np.median(level[np.isfinite(level)])) if np.isfinite(level).any() else under - 3.0

    def floor(p):
        z = float(ground(np.array([p[0]]), np.array([p[1]]))[0])
        return z if math.isfinite(z) and abs(z - level) < 1.2 else level     # (not a pit's or a deck's under it)
    stairs = [g for s in survey.near("stairs", plan) for g in [s.intersection(plan.buffer(-0.12))]
              if g.geom_type == "Polygon" and g.area > 5.0]
    box = bool(stairs) and shapely.union_all(stairs).area > BOX * plan.area
    drawn = [enclosure(s, survey, box, floor, under, look, parts) for s in stairs]
    round_stairs = shapely.union_all(stairs).buffer(0.6) if stairs else shapely.Polygon()
    at = [np.array(g.centroid.coords[0]) for g in survey.near("pillars", plan)
          if OWN_POST[0] < g.area < OWN_POST[1] and plan.contains(g.centroid) and not round_stairs.contains(g.centroid)]
    surveyed, bases = len(at), 0
    for plinth in survey.near("plinths", plan):
        for g in shapely.get_parts(plinth.intersection(plan).difference(round_stairs)):
            if g.geom_type != "Polygon" or g.area < 0.2:
                continue
            r = shapely.get_coordinates(g.minimum_rotated_rectangle.exterior)[:4]
            r = np.roll(r, -1, axis=0) if math.dist(r[0], r[1]) > math.dist(r[1], r[2]) else r
            block(r, floor(r.mean(axis=0)) - SUNK, floor(r.mean(axis=0)) + BASE, parts["wall"])
            bases += 1
            p, q = (r[0] + r[1]) / 2, (r[2] + r[3]) / 2
            t = (q - p) / max(math.dist(p, q), 1e-6)
            for s in spread(p + t * 0.25, q - t * 0.25, SPAN) if math.dist(p, q) > 1.0 else [(p + q) / 2]:
                if all(math.dist(s, o) > 1.5 for o in at):
                    at.append(s)
    if not box and surveyed < 4 or not at and not stairs:
        for s in rows(plan, stairs, drawn, tracks):
            if all(math.dist(s, o) > 2.5 for o in at):
                at.append(s)
    r = shapely.get_coordinates(plan.minimum_rotated_rectangle.exterior)
    along = (r[1] - r[0]) / max(math.dist(r[0], r[1]), 1e-6)
    for p in at:
        post(np.asarray(p), along, POST, floor(p) - SUNK, under + 0.03, parts["frame"])
    out = [(np.array(v).reshape(-1, 3), GLASS if k == "glass" else PLAIN, look.get(k)) for k, v in parts.items() if v]
    return out, {"stairs": len(stairs), "posts": len(at), "surveyed": surveyed, "bases": bases, "box": int(box)}
