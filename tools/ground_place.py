# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ground of one place, built in about a minute with the full build's code (#757):

    python -P -E tools/ground_place.py krejcarek-ramp           # a place of data/truth.json groundPlaces
    python -P -E tools/ground_place.py --all | --list
    python -P -E tools/ground_place.py --locality                # the fixed set with one ring and two (#865)
    python -P -E tools/ground_place.py --rule walls,kerbs        # the places of rules (tools/ground_rules.py)
    python -P -E tools/ground_place.py --line 37 --at 3915,316 [--reach 60]
    (--ring N: tiles built round the place's own, default 1; --rings: also built with one ring more and the two
    compared; --mesh DIR: a city mesh folder other than the current inputs')

A place is a point of a line and a reach round it. Its ground is built for the tiles its reach touches (the middle) and
`ring` tiles round them, by tools/ground_mesh.py build(within=...): the same partition, faces, heights and weld as the
line's build, of that box only. Then, per place, into reports/places/NAME/:

- **locality**: the middle tiles against the line's written file (data/lineN.ground.*), vertex for vertex and triangle
  for triangle. A tile's ground should depend on the tile and its ring only; a vertex at another height or a triangle
  cut another way is a rule that read something farther off, or the written file is of other tools or data: after a
  rule's change the written file says what the change moved, and --rings (the same tools, one ring more) says what
  still reads farther off. Each moved point is named by what gave it its height (the weld's label).
- **measures** inside the reach, of the place's build and of the written file: the steps' walls (their length by
  height), the steep faces that are no wall (a crumpled slope), the area per class.
- **sections** (a place's `sections`: a line from one point to another, and what is expected along it): the ground
  sampled every SECTION_STEP m along the line, of the build, of the written file and of IPR's 1 m raster. Per section:
  the metres that slope (neither level nor a wall: a rise over run between SLOPING's two), the metres more than
  OFF_LIDAR off the raster, the largest step, the farthest the ground strays from the straight line between the
  section's ends, and the metres more than OFF_SURVEY off the survey's street surface where it has one
  (tools/survey_street.py, #1018). `expect` gives the most of each the place may have: a wall with level ground
  either side expects few sloping metres; a ramp or a flight of stairs little off its chord. A key ending " at least"
  gives the least: a kerb that must stand, as the section's rise from its first point to its last. A profile picture
  per section.
- **pictures**: built.png and written.png, the ground from above at the reach (ground_mesh.picture).
- --written: nothing built, the written file measured alone (seconds).
- --overlay: the line's ground file with the place's middle tiles replaced by the build's, into
  reports/places/NAME/overlay/data/, for tools/shot.py --overlay: the game drawn with the place's ground, nothing
  published. (The network file is the written one; a tile's border may crack where the rule moved it.)

Several places take one shared heavy-job turn and build --jobs of them at once, each in its own process (#843): a
place's build runs on one core, so 36 places one after another took an hour of the machine's 24 cores. Each place's
lines print whole, in the list's order. One place runs as it is.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from geo import tile_box, tile_index, tile_name  # noqa: E402

REACH = 60.0  # m: a place's reach where it names none
WALL_BANDS = (0.1, 0.3, 1.0)  # m: the walls' lengths are counted over each height
STEEP = 1.0  # rise over run: a face that is no wall and steeper than this (45 degrees) is counted as steep
SECTION_STEP = 0.25  # m: a section's samples
SLOPING = (0.2, 3.0)  # rise over run: between these the ground slopes; under, it is level; over, it is a wall
OFF_LIDAR = 0.5  # m: the ground this far from IPR's raster is off it (the raster spreads a wall over 1-2 m)
Q = 1000
JOBS = 4  # places built at once (#843)
# (what one place's build takes, as the heavy-job queue counts it: GB alone and with --rings, heavy.py --history of
# 2026-11-24 (the most of --all 3.5 GB, of --rings 5.0); one core, its CPU time 99 s in 94 s of wall)
PLACE_GB = (3.5, 5.0)
PLACE_S = (110.0, 220.0)  # s: a place's expected time where it has no report yet (the median of --all, #843)


def places(root=ROOT):
    """data/truth.json groundPlaces: {name: {line, at, reach?, issue, ...}}."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        return {k: v for k, v in (json.load(f).get("groundPlaces") or {}).items() if isinstance(v, dict)}


def tiles_of(at, reach, ring=1):
    """(the middle tiles [(e, n)], the box (x0, y0, x1, y1) of them and `ring` tiles round them)."""
    (e0, e1), (n0, n1) = tile_index([at[0] - reach, at[0] + reach], [at[1] - reach, at[1] + reach])
    mid = [(e, n) for e in range(int(e0), int(e1) + 1) for n in range(int(n0), int(n1) + 1)]
    a, b = tile_box(int(e0) - ring, int(n0) - ring), tile_box(int(e1) + ring, int(n1) + ring)
    return mid, (a[0], a[1], b[2], b[3])


def in_tiles(x, y, mid):
    e, n = tile_index(x, y)
    return np.isin(e * 100003 + n, [a * 100003 + b for a, b in mid])


def keys(a):
    """Rows of an integer array as one comparable value each."""
    a = np.ascontiguousarray(a, np.int64)
    return a.view([("", np.int64)] * a.shape[1]).ravel()


def tri_keys(V, F):
    """Each triangle as its three corners' (x, y, z) mm, the corners in a fixed order."""
    P = V[F]
    order = np.lexsort((P[:, :, 2], P[:, :, 1], P[:, :, 0]), axis=1)
    return keys(np.take_along_axis(P, order[:, :, None], 1).reshape(len(F), 9))


def written(ln, mid, root=ROOT):
    """The written file's middle tiles: (V mm, F, cls ids), or None where the line has no tiled file or lacks one."""
    import ground_mesh as gm
    p = os.path.join(root, "data", f"line{ln}.ground.json")
    if not os.path.exists(p):
        return None
    layout = json.load(open(p, encoding="utf-8"))
    by_name = {t["name"]: t for t in layout.get("tiles") or []}
    with open(os.path.join(root, "data", f"line{ln}.ground.bin"), "rb") as f:
        blob = f.read()
    Vs, Fs, Cs, n = [], [], [], 0
    for e, t in mid:
        tl = by_name.get(tile_name(e, t))
        if tl is None:
            continue
        V, by = gm.decode_one(blob[tl["offset"]:tl["offset"] + tl["bytes"]], tl["layout"])
        Vs.append(np.round(V * Q).astype(np.int64))
        for c, f in by.items():
            Fs.append(f + n)
            Cs.append(np.full(len(f), gm.CLASS_IDS[c]))
        n += len(V)
    if not Vs:
        return None
    V = np.vstack(Vs)
    u, inv = np.unique(V, axis=0, return_inverse=True)  # (the tiles' shared border vertices as one)
    return u, inv.ravel()[np.vstack(Fs)], np.concatenate(Cs)


def middle(built, mid):
    """A build's triangles whose centre lies in the middle tiles, as a tile of the file holds them: (V mm, F, cls)."""
    V, F = built["V"], built["F"]
    cen = V[F].mean(1) / Q
    m = in_tiles(cen[:, 0], cen[:, 1], mid)
    used, fl = np.unique(F[m], return_inverse=True)
    return V[used], fl.reshape(-1, 3), built["cls"][m]


def locality(mine, theirs, corners=None):
    """The place's build against the written file on the middle tiles (each (V mm, F, cls)): the vertices and triangles
    of one that the other lacks; the points both hold at another height, by what gave the build's vertex its height
    (corners: the build's {x, y, z, label})."""
    (V, F, _), (W, G, _) = mine, theirs
    kv, kw = keys(V), keys(W)
    only_v, only_w = V[~np.isin(kv, kw)], W[~np.isin(kw, kv)]
    kt, ku = tri_keys(V, F), tri_keys(W, G)
    rep = {"vertices": {"built": len(V), "written": len(W), "only built": len(only_v), "only written": len(only_w)},
           "triangles": {"built": len(F), "written": len(G), "only built": int((~np.isin(kt, ku)).sum()),
                         "only written": int((~np.isin(ku, kt)).sum())}}
    rep["same %"] = round(100 * (1 - len(only_w) / max(len(W), 1)), 3)
    # the same point in the plane at another height
    pa, pb = keys(only_v[:, :2]), keys(only_w[:, :2])
    both = np.intersect1d(pa, pb)
    moved, where = [], []
    zb = {}
    for k, z in zip(pb.tolist(), only_w[:, 2].tolist()):
        zb.setdefault(k, []).append(z)
    for k, v in zip(pa.tolist(), only_v.tolist()):
        if k in zb:
            moved.append(min(abs(v[2] - z) for z in zb[k]) / Q)
            where.append(v)
    moved = np.asarray(moved)
    rep["points at another height"] = {
        "points": int(len(both)), "median cm": round(float(np.median(moved)) * 100, 1) if len(moved) else 0,
        "max cm": round(float(moved.max()) * 100, 1) if len(moved) else 0,
        "over 1 / 5 / 20 cm": [int((moved > c / 100).sum()) for c in (1, 5, 20)]}
    rep["points in one only"] = {"built": int((~np.isin(pa, pb)).sum()), "written": int((~np.isin(pb, pa)).sum())}
    if corners is not None and len(where):
        ck = keys(np.column_stack([np.round(corners["x"] * Q), np.round(corners["y"] * Q), np.round(corners["z"] * Q)]).astype(np.int64))
        order = np.argsort(ck)
        j = np.clip(np.searchsorted(ck[order], keys(np.asarray(where, np.int64))), 0, len(ck) - 1)
        lab = np.asarray(corners["label"], dtype=object)[order[j]]
        by = {}
        for name, d in zip(lab.tolist(), moved.tolist()):
            by.setdefault(str(name), []).append(d)
        rep["points at another height"]["by what gave the height"] = {
            k: {"points": len(v), "max cm": round(max(v) * 100, 1)} for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))}
        worst = np.argsort(-moved)[:5]
        rep["points at another height"]["the farthest"] = [
            {"at": [where[i][0] / Q, where[i][1] / Q], "cm": round(float(moved[i]) * 100, 1), "by": str(lab[i])} for i in worst.tolist()]
    return rep


def measures(V, F, cls, box):
    """What stands in a box (x0, y0, x1, y1) of a mesh (V mm): the steps' walls by height, the steep faces that are no
    wall, the area per class."""
    import ground_mesh as gm
    P = V[F] / Q
    cen = P.mean(1)
    m = (cen[:, 0] >= box[0]) & (cen[:, 0] <= box[2]) & (cen[:, 1] >= box[1]) & (cen[:, 1] <= box[3])
    P, c = P[m], cls[m]
    wall = c == gm.CLASS_IDS["wall"]
    out = {"triangles": int(m.sum())}
    # a wall stands on one edge in the plane: the edge's length, and its height the taller of its two ends (whichever
    # way its triangles cut it)
    ends = {}
    for tri in np.round(P[wall] * Q).astype(np.int64).tolist():
        at = {}
        for x, y, z in tri:
            at.setdefault((x, y), []).append(z)
        if len(at) != 2:
            continue
        e = ends.setdefault(tuple(sorted(at)), {})
        for p, zs in at.items():
            lo, hi = e.get(p, (zs[0], zs[0]))
            e[p] = (min(lo, *zs), max(hi, *zs))
    run = np.array([np.hypot(a[0] - b[0], a[1] - b[1]) / Q for a, b in ends])
    rise = np.array([max(hi - lo for lo, hi in e.values()) / Q for e in ends.values()])
    out["walls"] = {"m": round(float(run.sum()), 1), "tallest m": round(float(rise.max()), 2) if len(rise) else 0.0,
                    **{f"m over {b} m": round(float(run[rise > b].sum()), 1) if len(rise) else 0.0 for b in WALL_BANDS}}
    G = P[~wall]
    n = np.cross(G[:, 1] - G[:, 0], G[:, 2] - G[:, 0])
    area = np.abs(n[:, 2]) / 2
    slope = np.hypot(n[:, 0], n[:, 1]) / np.maximum(np.abs(n[:, 2]), 1e-12)
    names = {i: k for k, i in gm.CLASS_IDS.items()}
    out["steep faces that are no wall"] = {
        "m2 in plan": round(float(area[slope > STEEP].sum()), 1), "triangles": int((slope > STEEP).sum()),
        "by class": {names[int(i)]: round(float(area[(slope > STEEP) & (c[~wall] == i)].sum()), 1)
                     for i in np.unique(c[~wall][slope > STEEP]).tolist()}}
    out["m2 by class"] = {names[int(i)]: round(float(area[c[~wall] == i].sum()), 1) for i in np.unique(c[~wall]).tolist()}
    return out


def section_line(a, b):
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / SECTION_STEP) + 1)
    px, py = np.linspace(a[0], b[0], n), np.linspace(a[1], b[1], n)
    return np.hypot(px - a[0], py - a[1]), px, py


def lidar_at(px, py):
    """IPR's raster at local points."""
    from geo import Frame
    from ipr_dtm import IprDtm
    F = Frame()
    return np.asarray(IprDtm().sample(px + F.E0, py + F.N0), float)


OFF_SURVEY = 0.2  # m: the ground this far from the survey's street surface (tools/survey_street.py) is off it (#1018)
_SURVEY = {}


def survey_at(ln, px, py):
    """The survey's street surface (tools/survey_street.py: the carriageway areas that hold it, NaN elsewhere) at local
    points of line ln."""
    import survey_street
    from geo import Frame
    from ipr_dtm import IprDtm
    if str(ln) not in _SURVEY:
        import covers
        with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
            _SURVEY[str(ln)] = survey_street.SurveyStreet(json.load(f), IprDtm(), Frame(), covers=covers.of_line(ln))
    box = ((float(np.min(px)), float(np.min(py))), (float(np.max(px)), float(np.max(py))))
    return _SURVEY[str(ln)].at(box, np.asarray(px, float), np.asarray(py, float))


def section_measures(d, z, lidar=None, survey=None):
    """What a profile (distances d, heights z, NaN off the mesh) does: see the module's text."""
    run, rise = np.diff(d), np.abs(np.diff(z))
    ok = np.isfinite(rise)
    slope = np.where(ok, rise / np.maximum(run, 1e-9), 0.0)
    fin = np.flatnonzero(np.isfinite(z))
    out = {"m": round(float(d[-1]), 2), "off the mesh m": round(float(run[~ok].sum()), 2),
           "sloping m": round(float(run[ok & (slope > SLOPING[0]) & (slope < SLOPING[1])].sum()), 2),
           "largest step m": round(float(rise[ok].max()), 2) if ok.any() else 0.0}
    if len(fin) >= 2:
        i, j = fin[0], fin[-1]
        chord = z[i] + (z[j] - z[i]) * (d - d[i]) / max(d[j] - d[i], 1e-9)
        out["off the chord m"] = round(float(np.nanmax(np.abs(z - chord))), 2)
        out["rise m"] = round(float(z[j] - z[i]), 2)
    if lidar is not None:
        off = np.abs(z - lidar) > OFF_LIDAR
        out["off the lidar m"] = round(float(SECTION_STEP * np.count_nonzero(off & np.isfinite(z))), 2)
    if survey is not None and np.isfinite(survey).any():
        with np.errstate(invalid="ignore"):
            off = np.abs(z - survey) > OFF_SURVEY
        out["off the survey m"] = round(float(SECTION_STEP * np.count_nonzero(off)), 2)
    return out


LEAST = " at least"  # an expectation's key ending so gives the least of the measure (a kerb that must stand: "rise m at least")


def held(m, expect):
    """The expectations a section's measures break: {measure: (has, the most allowed)}; of a key ending LEAST, the least."""
    out = {}
    for k, v in (expect or {}).items():
        low = k.endswith(LEAST)
        has = m.get(k[:-len(LEAST)] if low else k)
        if has is None or (has < v if low else has > v):
            out[k] = (has, v)
    return out


def profile_picture(path, d, lines, title=""):
    """The profiles of one section, to scale: lines [(name, z, colour)]."""
    from PIL import Image, ImageDraw
    zs = np.concatenate([z[np.isfinite(z)] for _, z, _ in lines if np.isfinite(z).any()] or [np.zeros(1)])
    z0, z1 = float(zs.min()) - 0.5, float(zs.max()) + 0.5
    w = 900
    px = (w - 60) / max(float(d[-1]), 1e-9)
    h = int(min(700, max(160, (z1 - z0) * px + 50)))
    pz = (h - 50) / (z1 - z0)
    im = Image.new("RGB", (w, h), (255, 255, 255))
    dr = ImageDraw.Draw(im)
    for zt in range(int(math.ceil(z0)), int(z1) + 1):
        y = h - 25 - (zt - z0) * pz
        dr.line([(50, y), (w - 10, y)], fill=(225, 225, 225))
        dr.text((4, y - 6), f"{zt}", fill=(120, 120, 120))
    for k, (name, z, col) in enumerate(lines):
        pts = [(50 + a * px, h - 25 - (b - z0) * pz) if np.isfinite(b) else None for a, b in zip(d.tolist(), z.tolist())]
        for p, q in zip(pts, pts[1:]):
            if p and q:
                dr.line([p, q], fill=col, width=2)
        dr.text((60 + 150 * k, 4), name, fill=col)
    dr.text((60 + 150 * len(lines), 4), title, fill=(60, 60, 60))
    im.save(path)


def sections(pl, meshes, out):
    """A place's sections on each mesh ({name: (V, F, cls)}): [{name, from, to, expect, per mesh its measures and what
    they break}], and a profile picture each."""
    import ground_mesh as gm
    res = []
    colours = {"built": (200, 40, 40), "written": (110, 110, 110)}
    for k, sec in enumerate(pl.get("sections") or []):
        d, px, py = section_line(sec["from"], sec["to"])
        lid = lidar_at(px, py)
        svy = survey_at(pl["line"], px, py)
        row = {"name": sec["name"], "from": sec["from"], "to": sec["to"], "expect": sec.get("expect") or {},
               "lidar": section_measures(d, lid)}
        lines = [("IPR 1 m raster", lid, (0, 160, 200))]
        if np.isfinite(svy).any():
            lines.append(("survey's street", svy, (40, 160, 40)))
        for name, m in meshes.items():
            z = gm.mesh_at(m[0], m[1], px, py)
            row[name] = section_measures(d, z, lid, svy)
            row[name]["breaks"] = held(row[name], sec.get("expect"))
            lines.append((name, z, colours.get(name, (0, 0, 0))))
        profile_picture(os.path.join(out, f"section{k + 1}.png"), d, lines, sec["name"])
        res.append(row)
    return res


def overlay(ln, built, mid, out, root=ROOT):
    """The written ground file of line ln with the tiles `mid` taken from `built`, into out/data/: (the tiles replaced,
    those the written file lacks)."""
    import ground_mesh as gm
    with open(os.path.join(root, "data", f"line{ln}.ground.json"), encoding="utf-8") as f:
        layout = json.load(f)
    with open(os.path.join(root, "data", f"line{ln}.ground.bin"), "rb") as f:
        blob = f.read()
    V, F = built["V"], built["F"]
    cen = V[F].mean(1) / Q
    m = in_tiles(cen[:, 0], cen[:, 1], mid)
    used, fl = np.unique(F[m], return_inverse=True)
    nb, nl = gm.encode_tiles(V[used], fl.reshape(-1, 3), built["cls"][m], built["draw"][m], built["area"][m])
    mine = {t["name"]: nb[t["offset"]:t["offset"] + t["bytes"]] for t in nl["tiles"]}
    lay = {t["name"]: t["layout"] for t in nl["tiles"]}
    parts, tiles, off, done = [], [], 0, []
    for t in layout["tiles"]:
        b = blob[t["offset"]:t["offset"] + t["bytes"]]
        tl = t["layout"]
        if t["name"] in mine:
            b, tl = mine[t["name"]], lay[t["name"]]
            done.append(t["name"])
        tiles.append(dict(t, offset=off, bytes=len(b), layout=tl))
        parts.append(b)
        off += len(b)
    layout["tiles"] = tiles
    # (and the level-1 areas the place's ground holds as a cover: the page draws no slab of theirs, #824)
    layout["covered"] = sorted(set(layout.get("covered") or []) | set(built.get("covered") or []))
    layout["vertices"] = int(sum(t["layout"]["vertices"] for t in tiles))
    layout["classes"] = {c: int(sum(t["layout"]["classes"].get(c, 0) for t in tiles)) for c in gm.CLASS_IDS}
    layout["triangles"] = int(sum(layout["classes"].values()))
    for name in gm.LAYERS:
        names = {}
        for t in tiles:
            for c, v in (t["layout"].get(name) or {}).items():
                names.setdefault(c, set()).update(v)
        if names:
            layout[name] = {c: sorted(v) for c, v in names.items()}
    d = os.path.join(out, "data")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"line{ln}.ground.bin"), "wb") as f:
        f.write(b"".join(parts))
    with open(os.path.join(d, f"line{ln}.ground.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(layout, f, separators=(",", ":"), ensure_ascii=False)
    return done, [tile_name(e, n) for e, n in mid if tile_name(e, n) not in done]


def by_class(V, F, cls):
    import ground_mesh as gm
    return V / Q, {c: F[cls == i] for c, i in gm.CLASS_IDS.items()}


STREETS_MARGIN = 50.0  # m past a place's reach: the street surface's squares built round it (--streets)


def streets_of(ln, within):
    """The street surface's squares reaching a box (`within`: the place's reach and STREETS_MARGIN), built by these
    tools in place of the file's (ground_mesh.STREETS): {"squares", "cells changed" (over 1 cm, against the file),
    "most m"}. Past them the build reads the file: what a rule changes shows on the place, not on its ring."""
    import ground_mesh as gm
    import street_profile
    sq = street_profile.rebuilt(ln, within)
    gm.STREETS[str(ln)] = sq
    try:
        old, _ = street_profile.read_streets(ln, ROOT)
    except OSError:
        old = {}
    n, most = 0, 0.0
    for k, (_, _, zr, zw) in sq.items():
        o = old.get(k)
        for a, b in ((zr, o[2] if o else None), (zw, o[3] if o else None)):
            b = np.full(a.shape, np.nan) if b is None else b
            d = np.where(np.isfinite(a) & np.isfinite(b), np.abs(a - b), np.where(np.isfinite(a) != np.isfinite(b), np.inf, 0))
            n += int((d > 0.01).sum())
            fin = d[np.isfinite(d)]
            most = max(most, float(fin.max()) if len(fin) else 0.0)
    return {"squares": len(sq), "cells changed": n, "most m": round(most, 2)}


def run(name, pl, ring=1, mesh=None, threads=4, out=None, log=print, rings=False, build=True, over=False, streets=False):
    """One place built, compared and measured: its report (also written to reports/places/NAME/place.json). build=False:
    the written file alone. streets: the street surface's squares round it built too, by these tools (streets_of)."""
    import ground_mesh as gm
    ln, at, reach = str(pl["line"]), pl["at"], float(pl.get("reach") or REACH)
    mid, within = tiles_of(at, reach, ring)
    box = (at[0] - reach, at[1] - reach, at[0] + reach, at[1] + reach)
    t0 = time.time()
    built = mine = None
    m = STREETS_MARGIN
    st = streets_of(ln, (box[0] - m, box[1] - m, box[2] + m, box[3] + m)) if streets and build else None
    if build:
        built = gm.build(ln, mesh, threads, log=lambda s: None, within=within)
        gm.fit_mouths(ln, built, log=lambda s: None)
        mine = middle(built, mid)
    secs = time.time() - t0
    theirs = written(ln, mid)
    rep = {"place": name, "line": ln, "at": at, "reach": reach, "issue": pl.get("issue"),
           "tiles": [tile_name(e, n) for e, n in mid], "ring": ring, "seconds": round(secs, 1)}
    if st is not None:
        rep["streets"] = st
    if mine is not None:
        rep["built"] = measures(*mine, box)
    if theirs is not None:
        rep["written"] = measures(*theirs, box)
        if mine is not None:
            rep["locality"] = locality(mine, theirs, built.get("corners"))
    if rings and build:  # (the same tools with one ring more: what in the middle depends on what lies past the ring)
        wider = gm.build(ln, mesh, threads, log=lambda s: None, within=tiles_of(at, reach, ring + 1)[1])
        gm.fit_mouths(ln, wider, log=lambda s: None)
        rep["rings"] = locality(mine, middle(wider, mid), built.get("corners"))
        rep["seconds with the wider ring"] = round(time.time() - t0, 1)
    out = out or os.path.join(ROOT, "reports", "places", name)
    os.makedirs(out, exist_ok=True)
    px = max(2, min(8, int(900 / (2 * reach))))
    if over and built is not None:
        rep["overlay"] = dict(zip(("tiles replaced", "tiles the written file lacks"), overlay(ln, built, mid, os.path.join(out, "overlay"))))
    meshes = {k: v for k, v in (("built", mine), ("written", theirs)) if v is not None}
    rep["sections"] = sections(pl, meshes, out)
    if mine is not None:
        gm.picture(ln, box, os.path.join(out, "built.png"), px, by_class(*mine))
    if theirs is not None:
        gm.picture(ln, box, os.path.join(out, "written.png"), px, by_class(*theirs))
    with open(os.path.join(out, "place.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
    log(line_of(rep))
    return rep


def city_run(tile, ring=1, mesh=None, threads=4, out=None, log=print, streets=False):
    """A tile's ground built from the city's files (#715 stage C5): the tile's slice of the city in a line's shape
    (tools/city_tile.py, its OSM layers too) held as the city's line (tools/place_files.py HELD) and built by
    ground_mesh.build(within=the tile and `ring` tiles round it), then against each line's written copy of the tile
    (locality: the vertices and triangles one has, the points at another height). Its report and the pictures into
    reports/places/city-TILE/. A line's copy holds the tracks within 60 m of its route and its survey 80 m round it,
    the tile every track and the survey of the whole box: beds and streets the line's copy has as terrain differ by
    rule (the issue's expected differences)."""
    import city_tile
    import city_tiles
    import ground_mesh as gm
    import place_files
    e, n = city_tile.cell(tile)
    city = city_tile.City(ROOT)
    t0 = time.time()
    sl = city_tile.slice_of(city, e, n, ring, city_tile.terrain(), osm=True)
    place_files.HELD[place_files.CITY] = (city_tile.as_line(sl), {"areas": [a for _, a in sl["areas"]]})
    mid, within = [(e, n)], city_tile.box_of(e, n, ring)
    try:
        # (the city's street surface: its file, data/city.streets.* (street_profile --city, a rebuild step), else or with
        # `streets` its squares over the box built here, 26 s a square)
        if streets or not os.path.exists(place_files.data(ROOT, place_files.CITY, "streets.json")):
            import street_profile
            t1 = time.time()
            gm.STREETS[place_files.CITY] = street_profile.rebuilt(place_files.CITY, within)
            log(f"city {tile}: {len(gm.STREETS[place_files.CITY])} squares of the street surface in {time.time() - t1:.0f} s")
        built = gm.build(place_files.CITY, mesh, threads, log=log, within=within)
    finally:
        place_files.HELD.pop(place_files.CITY, None)
        gm.STREETS.pop(place_files.CITY, None)
    mine = middle(built, mid)
    box = tile_box(e, n)
    rep = {"tile": tile, "ring": ring, "seconds": round(time.time() - t0, 1),
           "slice": {k: len(sl.get(k) or []) for k in ("tracks", "areas", "platforms", *city_tile.OSM)},
           "built": measures(*mine, box), "lines": {}}
    for ln in city_tiles.listed().get((e, n), []):
        theirs = written(ln, mid)
        if theirs is not None:
            rep["lines"][ln] = {"written": measures(*theirs, box), "locality": locality(mine, theirs, built.get("corners"))}
    out = out or os.path.join(ROOT, "reports", "places", f"city-{tile}")
    os.makedirs(out, exist_ok=True)
    px = 4
    gm.picture(place_files.CITY, box, os.path.join(out, "built.png"), px, by_class(*mine))
    for ln in rep["lines"]:
        gm.picture(ln, box, os.path.join(out, f"line{ln}.png"), px, by_class(*written(ln, mid)))
    with open(os.path.join(out, "place.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
    log(f"city {tile}: {rep['built']['triangles'] if 'triangles' in rep['built'] else ''} built in {rep['seconds']:.0f} s; "
        + "; ".join(f"line {ln} {r['locality']['same %']} % of its vertices the same, "
                    f"{r['locality']['points at another height']['points']} at another height" for ln, r in rep["lines"].items()))
    return rep


def estimate(name, rings=False):
    """A place's expected seconds: its last report's build time and a little for the measures, else PLACE_S."""
    try:
        with open(os.path.join(ROOT, "reports", "places", name, "place.json"), encoding="utf-8") as f:
            r = json.load(f)
        s = r.get("seconds with the wider ring" if rings else "seconds")
        if s:
            return float(s) + 10.0
    except (OSError, ValueError):
        pass
    return PLACE_S[1 if rings else 0]


def one(job):
    """A place in a worker process (many()): (its name, whether it ran, all it printed, a failure's traceback too)."""
    import contextlib
    import io
    import traceback
    name, pl, kw = job
    # (a text stream over bytes, not a StringIO: tools imported during the build reconfigure sys.stdout, #843)
    buf, ok = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="replace", newline="\n"), True
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            run(name, pl, **kw)
        except (Exception, SystemExit):  # (a SystemExit would end the worker and leave its place unanswered)
            traceback.print_exc()
            ok = False
    buf.flush()
    return name, ok, buf.buffer.getvalue().decode("utf-8", "replace")


def many(todo, a, work=one, out=None):
    """Several places in one shared turn of the heavy jobs (#843), a.jobs at once in worker processes, the longest
    first. The turn queues for one place, then sizes the workers to what the queue leaves free once it comes
    (HeavyJob.room) and claims what they take together. Each place's lines print whole, in the list's order; a failure prints its place's
    and stops the rest. a.jobs 1: one after another in this process."""
    import multiprocessing
    from baseline_store import HeavyJob
    out = out or sys.stdout
    gb = PLACE_GB[1 if a.rings else 0]
    kw = dict(ring=a.ring, mesh=a.mesh, threads=a.threads, rings=a.rings, over=a.overlay, streets=getattr(a, "streets", False))
    n = max(1, min(a.jobs, len(todo)))
    est = {k: estimate(k, a.rings) for k in todo}

    def expect(n):  # (n at once, the longest first: the board's and the watch's time, and the backfill's)
        return sum(est.values()) / n + max(est.values())
    # (it queues for one place, so that it starts as soon as one fits beside the other shared jobs, and takes up to n
    # of what they leave once its turn comes, as headless.py sizes its pages)
    heavy = HeavyJob("ground places", share={"gb": gb, "cores": 1}, expect=expect(n))
    with heavy:
        room = heavy.room()
        n = max(1, min(n, int(room["gb"] // gb), int(room["cores"])))
        heavy.claim(gb=gb * n, cores=n)
        heavy.expect(expect(n))
        if n == 1:
            for k, v in todo.items():
                run(k, v, log=lambda s: print(s, file=out, flush=True), **kw)
            return 0
        print(f"{len(todo)} places, {n} at once, the longest first", file=out, flush=True)
        names, done, shown = list(todo), {}, 0
        jobs = [(k, todo[k], kw) for k in sorted(todo, key=lambda k: -est[k])]
        with multiprocessing.get_context("spawn").Pool(n) as pool:  # (its end terminates the workers still building)
            for name, ok, text in pool.imap_unordered(work, jobs):
                done[name] = text
                while shown < len(names) and (names[shown] in done or not ok):
                    if names[shown] in done:
                        out.write(done[names[shown]])
                    shown += 1
                out.flush()
                if not ok:
                    raise SystemExit(f"ground_place: {name} failed (its lines above); the places still building were stopped")
    return 0


def line_of(rep):
    w, loc = rep.get("written"), rep.get("locality")
    b = rep.get("built") or w
    which = "built" if rep.get("built") else "written"
    s = (f"{rep['place']} (line {rep['line']}, {rep['at'][0]:.0f}, {rep['at'][1]:.0f}, #{rep['issue']}): {rep['seconds']:.0f} s; "
         f"walls over 0.3 m {b['walls']['m over 0.3 m']} m, tallest {b['walls']['tallest m']} m; "
         f"steep faces {b['steep faces that are no wall']['m2 in plan']} m2")
    for sec in rep.get("sections") or []:
        m = sec.get(which) or {}
        s += (f"\n    section \"{sec['name']}\": {'FAILS ' + str(m['breaks']) if m.get('breaks') else 'holds' if sec['expect'] else 'no expectation'}"
              f" (sloping {m.get('sloping m')} m, off the lidar {m.get('off the lidar m')} m, largest step {m.get('largest step m')} m, "
              f"off the chord {m.get('off the chord m')} m)")
    if rep.get("streets"):
        t = rep["streets"]
        s += f"\n    streets: {t['squares']} squares built, {t['cells changed']} cells over 1 cm off the file's (most {t['most m']} m)"
    if w and rep.get("built"):
        s += f" (written: {w['walls']['m over 0.3 m']} m, {w['walls']['tallest m']} m, {w['steep faces that are no wall']['m2 in plan']} m2)"
    if loc:
        p = loc["points at another height"]
        s += (f"; locality {loc['same %']} %: {p['points']} points at another height (max {p['max cm']} cm), "
              f"{loc['triangles']['only built']} triangles cut another way")
    if rep.get("rings"):
        p, r = rep["rings"]["points at another height"], rep["rings"]
        s += (f"; against one ring more {r['same %']} %: {p['points']} points at another height (max {p['max cm']} cm), "
              f"{r['triangles']['only built']} triangles cut another way")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--line")
    ap.add_argument("--at", help="X,Y of a place not in the list (with --line)")
    ap.add_argument("--reach", type=float)
    ap.add_argument("--ring", type=int, default=1)
    ap.add_argument("--rings", action="store_true", help="also build with one ring more and compare the two")
    ap.add_argument("--written", action="store_true", help="build nothing: measure the written file alone")
    ap.add_argument("--overlay", action="store_true", help="also write the line's ground file with the place's tiles replaced")
    ap.add_argument("--streets", action="store_true", help="also build the street surface's squares round the place by "
                    "these tools, in place of the line's file (#653): a street surface rule tried on places")
    ap.add_argument("--mesh")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--jobs", type=int, default=JOBS, help="several places: how many build at once, each in its own "
                    "process (#843); 1: one after another in this one")
    ap.add_argument("--locality", action="store_true", help="the fixed locality set (tools/ground_rules.py) with one "
                    "ring and with two: exit 1 unless each is 0 triangles and 0 heights differing (#865)")
    ap.add_argument("--rule", help="the places of these rules (tools/ground_rules.py RULES), comma-separated (#865)")
    ap.add_argument("--city", help="a tile (e-1487_n-2089) built from the city's files, against each line's copy of it "
                    "(#715 stage C5)")
    a = ap.parse_args(argv)
    if a.city:
        import snapshot
        from baseline_store import HeavyJob
        snapshot.require_current_data(ROOT)
        with HeavyJob("city tile", share={"gb": PLACE_GB[0], "cores": 1}, expect=PLACE_S[1]):
            city_run(a.city, a.ring, a.mesh, a.threads, streets=a.streets)
        return 0
    import ground_rules as gr
    known = places()
    if a.list:
        of = {}
        for r, v in gr.RULES.items():
            for p in v["places"]:
                of.setdefault(p, []).append(r)
        for k, v in known.items():
            print(f"{k}: line {v['line']} ({v['at'][0]}, {v['at'][1]}), reach {v.get('reach') or REACH} m, #{v.get('issue')} "
                  f"[{', '.join(of.get(k, [])) or 'in no rule'}{', locality' if k in gr.LOCALITY else ''}]: {v.get('what', '')}")
        print("rules:", "; ".join(f"{r} ({len(v['places'])}): {v['what']}" for r, v in gr.RULES.items()))
        return 0
    todo, names = {}, list(a.names)
    if a.at:
        x, y = (float(v) for v in a.at.split(","))
        todo[f"line{a.line}_{x:.0f}_{y:.0f}"] = {"line": a.line, "at": [x, y], "reach": a.reach, "issue": None}
    if a.rule:
        rules = [r.strip() for r in a.rule.split(",") if r.strip()]
        if bad := [r for r in rules if r not in gr.RULES]:
            raise SystemExit(f"ground_place: no rule {', '.join(bad)} (the rules: {', '.join(gr.RULES)})")
        names += gr.places_of(rules)
        a.streets = a.streets or gr.with_streets(rules)  # (a street surface rule shows only on its squares built)
    if a.locality:
        a.rings = True
        for k, v in gr.LOCALITY.items():
            if isinstance(v, dict):
                todo[k] = {"line": v["line"], "at": v["at"], "reach": a.reach, "issue": 812}
            else:
                names.append(k)
    for k in (known if a.all else dict.fromkeys(names)):
        if k not in known:
            raise SystemExit(f"ground_place: no place {k} in data/truth.json groundPlaces (--list)")
        todo[k] = dict(known[k], **({"reach": a.reach} if a.reach else {}))
    if not todo:
        ap.error("a place's name, --all, --list, --rule, --locality, or --line with --at")
    import snapshot
    snapshot.require_current_data(ROOT)  # (#835)
    t0 = time.time()
    if a.written or (len(todo) == 1 and not a.rings):
        for k, v in todo.items():
            run(k, v, a.ring, a.mesh, a.threads, build=not a.written, over=a.overlay, streets=a.streets)
        return 0
    rc = many(todo, a)
    if a.locality:
        return judge(list(gr.LOCALITY), since=t0) or rc
    return rc


def judge(names, since=0.0, root=ROOT, log=print):
    """The locality set's verdict from the places' reports of this run (written since `since`): 0 when each is the same
    with one ring more (no vertex and no triangle in one build only), else 1."""
    bad = []
    for k in names:
        try:
            p = os.path.join(root, "reports", "places", k, "place.json")
            with open(p, encoding="utf-8") as f:
                r = json.load(f).get("rings") if os.path.getmtime(p) >= since else None
        except (OSError, ValueError):
            r = None
        if r is None:
            bad.append(f"{k}: no report with one ring more from this run")
            continue
        n = [r["vertices"]["only built"], r["vertices"]["only written"], r["triangles"]["only built"], r["triangles"]["only written"]]
        if any(n):
            p = r["points at another height"]
            bad.append(f"{k}: {n[2]} / {n[3]} triangles and {n[0]} / {n[1]} vertices in one build only, "
                       f"{p['points']} points at another height (max {p['max cm']} cm)")
    log(f"locality set: {len(names) - len(bad)} of {len(names)} the same with one ring more" + "".join(f"\n    {b}" for b in bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
