# SPDX-License-Identifier: AGPL-3.0-or-later
"""A passage of a known shape through a building: an arch, a pointed one or a flat ceiling on columns (#199).

tools/tile_passages.py takes out of a building what a tram or a street needs, a box. Where somebody has looked at the
place, its opening is a fact (data/truth.json `buildingPassages`, read by `facts()`): the middle of it at its two
mouths (`from`, `to`, local metres), how wide it is and its shape, over the rails or the street. `cut()` takes it out
of a model: every wall across it keeps its own outline round the arch, a stone surround stands FRAME_DEEP m proud of the wall
(`frame` false: none), and the vault, its sides and the survey's columns in it (tools/zps_pieces.py; `columns`) are
parts of their own.

The shapes, as heights over an offset from the middle: `arch` an ellipse from `spring` to `crown`, `pointed` two arcs
that meet at `crown`, `flat` a ceiling at `crown`.
"""
import json
import math
import os

import numpy as np
import shapely

from tile_canopies import block, quad

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHAPES = ("arch", "pointed", "flat")
PARTS = 12         # an arch's straight pieces
FRAME, FRAME_DEEP = 0.35, 0.12   # m: a mouth's stone surround, and how proud of the wall it stands
ALONG = 0.25       # a wall whose run's part across the passage is less than this runs along it
ACROSS = 0.6       # one with more than this has a surround
HEAD = 0.5         # m a side of a track's middle: the wire needs its whole height there


def profile(f, heads=()):
    """[(the offset from the middle, the height over the floor)] of an opening, from side to side. `heads`: [(an offset,
    a height)] of the wires in it: the ceiling is at least that high HEAD m a side of each."""
    w, spring, crown = f["wide"] / 2, f.get("spring", f["crown"]), f["crown"]
    if f["shape"] == "flat":
        z = max([crown, *(h for _, h in heads)])
        return [(-w, z), (w, z)]
    t = np.linspace(-1, 1, PARTS + 1)
    if f["shape"] == "pointed":
        # (two arcs of 1.6 half widths: Prague's gate towers)
        k = np.sqrt(np.clip(1 - ((np.abs(t) + 0.6) / 1.6) ** 2, 0, 1)) / math.sqrt(1 - (0.6 / 1.6) ** 2)
    else:
        k = np.sqrt(np.clip(1 - t ** 2, 0, 1))
    for o, h in heads:
        share = float(np.interp(min((abs(o) + HEAD) / w, 0.95), t[PARTS // 2:], k[PARTS // 2:]))
        crown = max(crown, spring + (h - spring) / share)
    return list(zip((w * t).tolist(), (spring + (crown - spring) * k).tolist()))


def facts(root=ROOT):
    """data/truth.json buildingPassages: (the openings, {OSM's way id: why it is not opened})."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        s = json.load(f).get("buildingPassages") or {}
    for p in s.get("openings") or []:
        if p["shape"] not in SHAPES or not 0 < p["wide"] < 20 or not p.get("spring", p["crown"]) <= p["crown"] or not p.get("source"):
            raise SystemExit(f"data/truth.json buildingPassages {p.get('id')}: no such opening ({p})")
    return s.get("openings") or [], {w: p["id"] for p in s.get("closed") or [] for w in p["ways"]}


def corridor(f):
    """An opening's plan."""
    a, b = np.array(f["from"], float), np.array(f["to"], float)
    return shapely.LineString([a, b]).buffer(f["wide"] / 2, cap_style="flat")


def ring_sides(r, back, t, deep, out):
    """The thickness of a surround `r` (a polygon in a wall's own coordinates)."""
    for g in shapely.get_parts(r):
        for e in (g.exterior, *g.interiors) if g.geom_type == "Polygon" else ():
            q = shapely.get_coordinates(e)
            for p0, p1 in zip(q[:-1], q[1:]):
                size = math.dist(p0, p1)
                if size < 0.01:
                    continue
                w = np.array([-(p1 - p0)[1], (p1 - p0)[0]]) / size
                if g.contains(shapely.Point((p0 + p1) / 2 + w * 0.01)):
                    w = -w
                k = np.array([p0, p1, p1, p0])
                quad(np.vstack([back(k[:2]), back(k[2:], deep)]), out, np.array([*(t * w[0]), w[1]]))


def cut(T, plan, f, floor, heads=(), columns=()):
    """A model's triangles (n, 3, 3) without the opening `f`, and its parts' triangles: (the model's, the parts', the
    walls cut). `floor`: the rails' or the street's height in it; `heads`: profile(); `columns`: outlines that stand in it."""
    import tile_passages as tp
    a, b = np.array(f["from"], float), np.array(f["to"], float)
    long = math.dist(a, b)
    u = (b - a) / long
    n = np.array([-u[1], u[0]])
    prof = np.array([(o, z + floor) for o, z in profile(f, heads)])
    o0, o1, z0 = prof[0, 0], prof[-1, 0], floor - 1.0
    region = corridor(f)
    size = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    length = np.linalg.norm(size, axis=1)
    up = (np.abs(size[:, 2]) < tp.UPRIGHT * np.maximum(length, 1e-9)) & (length > 1e-9)
    hit = up & np.array([up[i] and shapely.LineString(t[:, :2]).distance(region) < 1e-6 for i, t in enumerate(T)], bool)
    keep, new, parts, walls = np.ones(len(T), bool), [], [], 0
    for wall in tp.walls_of(T, up, hit):
        W = T[wall]
        P = W.reshape(-1, 3)
        d = P[:, None, :2] - P[None, :, :2]
        i, j = np.unravel_index(np.argmax((d ** 2).sum(axis=2)), d.shape[:2])
        o, run = P[i, :2], math.dist(P[i, :2], P[j, :2])
        if run < 0.01:
            continue
        t = (P[j, :2] - o) / run
        normal = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0]).sum(axis=0)
        normal = normal / np.linalg.norm(normal)
        faces = shapely.polygons(np.column_stack([(P[:, :2] - o) @ t, P[:, 2]]).reshape(-1, 3, 2))
        face = shapely.union_all(faces[shapely.area(faces) > 1e-6])
        c = float(t @ n)

        def back(q, out=0.0, o=o, t=t, normal=normal):
            return np.column_stack([o + np.outer(q[:, 0], t) + normal[:2] * out, q[:, 1]])
        if abs(c) < ALONG:
            # (a wall along the passage: what stands inside goes)
            q = shapely.LineString([o, o + t * run]).intersection(region)
            if q.length < 0.05:
                continue
            v = (shapely.get_coordinates(q) - o) @ t
            off = float((np.array(q.interpolate(0.5, normalized=True).coords[0]) - a) @ n)
            hole, ring = shapely.box(v.min(), z0, v.max(), float(np.interp(off, prof[:, 0], prof[:, 1]))), None
        else:
            def s(k, o=o, c=c):
                return (k - (o - a) @ n) / c
            if not -0.05 <= (o + t * s((o0 + o1) / 2) - a) @ u <= long + 0.05:
                continue
            hole = shapely.Polygon([(s(o0), z0), *((s(k), z) for k, z in prof), (s(o1), z0)]).buffer(0)
            ring = hole.buffer(FRAME, join_style="mitre").difference(hole) if f.get("frame", True) and abs(c) > ACROSS else None
        if hole.intersection(face).area < 0.01:
            continue
        keep[wall] = False
        walls += 1
        new += tp.triangles(face.difference(hole), back, normal)
        if ring is not None:
            r = ring.intersection(face).intersection(shapely.box(-1e4, floor - 0.2, 1e4, 1e5))
            parts += tp.triangles(r, lambda q: back(q, FRAME_DEEP), normal)
            ring_sides(r, back, t, FRAME_DEEP, parts)
    if not walls:
        return T, np.zeros((0, 3, 3)), 0
    # (what of its floors and roofs reaches into the passage)
    flat, _ = tp.take_out(T[~up], region, z0, float(prof[:, 1].min()))
    inner = plan.buffer(-0.01)
    for (oa, za), (ob, zb) in zip(prof[:-1], prof[1:]):
        band = shapely.Polygon([a + n * oa, a + n * ob, b + n * ob, b + n * oa]).intersection(inner)
        down = np.array([*(n * (zb - za)), -(ob - oa)])
        parts += tp.triangles(band, lambda q, oa=oa, za=za, ob=ob, zb=zb: np.column_stack([q, za + (zb - za) * ((q - a) @ n - oa) / (ob - oa)]), down / np.linalg.norm(down))
    for k, z, sign in ((o0, prof[0, 1], 1), (o1, prof[-1, 1], -1)):
        for g in shapely.get_parts(shapely.LineString([a + n * k, b + n * k]).intersection(inner)):
            if g.length > 0.05:
                p, q = shapely.get_coordinates(g)[[0, -1]]
                quad([[*p, z0], [*q, z0], [*q, z], [*p, z]], parts, np.array([*(n * sign), 0.0]))
    for g in columns:
        off = (np.array(g.centroid.coords[0]) - a) @ n
        block(shapely.get_coordinates(g.minimum_rotated_rectangle.exterior)[:4], z0, float(np.interp(off, prof[:, 0], prof[:, 1])), parts)
    return np.concatenate([flat, T[up & keep], np.array(new).reshape(-1, 3, 3)]), np.array(parts).reshape(-1, 3, 3), walls
