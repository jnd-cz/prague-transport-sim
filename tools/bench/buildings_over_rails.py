# SPDX-License-Identifier: AGPL-3.0-or-later
"""How near the drawn buildings come to the rails under them: the lowest face over every track (#199).

    python -P -E tools/bench/buildings_over_rails.py [--root DIR] [--list N]

tools/tile_passages.py cuts the space the trams need out of the buildings over a track, and then draws walls and a
ceiling into the opening. #1633 counted what it cut and looked at the pictures from the street; its tests had level
rails. Nothing read what it had drawn, and the ceilings of three depot halls lay as low as 1.8 m over rails that climb
inside. So this reads the finished tiles (data/tiles/TILE.objects.bin, `buildings`): straight up from the axis of every
track and SIDE m to either side of it, each STEP m, the lowest face more than FROM over the rail
(data/city.heights.json; under it are floors and thresholds), and the upright faces the track runs through on the way to
the next sample: the lower edge of a wall that hangs over it, 0 for one that stands on the floor.

A place is a fault where that face is under TRAM. The candidate of 31 December had 1,004 such samples at six places, the
data before #1633 had 18 or more at four, walls right across a track. Exit 1 with one that is not in KNOWN, or with more
samples or a lower face than it says there, with one of KNOWN that is not found, or where fewer than SEEN samples lie
under a building: then the tiles were not all read."""
import argparse
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEP = 2.0    # m along a track
SIDE = 1.2    # m: about half a tram's width
FROM = 0.3    # m
TRAM = 3.2    # m over the rail: a tram's roof, its pantograph down
PLACE = 80.0  # m: samples this near are one place (a hall)
SEEN = 30000  # samples under a building at the least (32,573 on 31 December): with fewer, tiles were left out
LOWER = 0.05  # m: a known place's lowest face may move this much, the tile files' step
# {place: (its middle, samples, the lowest, why)}: no ceiling of ours: the model's own roof, or its step to the next
KNOWN = {
    "Vozovna Žižkov": ((4093, -227), 33, 2.97, "the hall's own roof and the step up to it, over rails that climb 3.3 m inside"),
    "Vozovna Střešovice": ((-2275, 1055), 9, 2.73, "a low roof of the model's own, beside the track's axis only"),
    "Vozovna Strašnice": ((4485, -1839), 6, 3.07, "the hall's own roof"),
}


def lowest(faces, xy, z):
    """The lowest height over z (n) of the triangles `faces` (m, 3, 3) straight over the points xy (n, 2), of those more
    than FROM over it; inf where there is none."""
    p, q, r = faces[:, 0], faces[:, 1], faces[:, 2]
    det = (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (r[:, 0] - p[:, 0]) * (q[:, 1] - p[:, 1])
    k = np.abs(det) > 1e-4   # (an upright face is over nothing: crossed)
    p, q, r, det = p[k], q[k], r[k], det[k]
    out = np.full(len(xy), np.inf)
    for j, (x, y) in enumerate(xy):
        u = ((x - p[:, 0]) * (r[:, 1] - p[:, 1]) - (r[:, 0] - p[:, 0]) * (y - p[:, 1])) / det
        v = ((q[:, 0] - p[:, 0]) * (y - p[:, 1]) - (x - p[:, 0]) * (q[:, 1] - p[:, 1])) / det
        m = (u >= 0) & (v >= 0) & (u + v <= 1)
        h = p[m, 2] + u[m] * (q[m, 2] - p[m, 2]) + v[m] * (r[m, 2] - p[m, 2]) - z[j]
        h = h[h > FROM]
        if len(h):
            out[j] = h.min()
    return out


def crossed(faces, xy, to, z):
    """The lowest height over z (n) of the upright triangles of `faces` that the ways from xy to `to` (n, 2) run through:
    their lower edge there, 0 where that is not over FROM and the face goes on higher; inf where there is none."""
    n = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    T = faces[np.abs(n[:, 2]) <= 0.02 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)]
    out = np.full(len(xy), np.inf)
    if not len(T):
        return out
    # (upright, a triangle is a line in plan: from its corner a to b, the furthest apart)
    d = np.hypot(*np.moveaxis(T[:, [1, 2, 0], :2] - T[:, :, :2], 2, 0))
    i, r = d.argmax(axis=1), np.arange(len(T))
    a, b = T[r, i], T[r, (i + 1) % 3]
    e = b[:, :2] - a[:, :2]
    T, a, e = T[d.max(axis=1) > 1e-6], a[d.max(axis=1) > 1e-6], e[d.max(axis=1) > 1e-6]
    along = ((T[:, :, :2] - a[:, None, :2]) * e[:, None]).sum(axis=2) / (e ** 2).sum(axis=1)[:, None]   # (0 to 1)
    for j, (p, q) in enumerate(zip(xy, to)):
        w = q - p
        det = w[0] * e[:, 1] - w[1] * e[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = ((a[:, 0] - p[0]) * e[:, 1] - (a[:, 1] - p[1]) * e[:, 0]) / det
            v = ((a[:, 0] - p[0]) * w[1] - (a[:, 1] - p[1]) * w[0]) / det
        for t in np.flatnonzero((np.abs(det) > 1e-9) & (u >= 0) & (u < 1) & (v >= 0) & (v <= 1)):
            h = []
            for f, g in ((0, 1), (1, 2), (2, 0)):
                s, m = along[t, f], along[t, g]
                if min(s, m) <= v[t] <= max(s, m) and abs(m - s) > 1e-9:
                    h.append(T[t, f, 2] + (v[t] - s) / (m - s) * (T[t, g, 2] - T[t, f, 2]) - z[j])
            if h and max(h) > FROM and max(h) - min(h) > 0.01:
                out[j] = min(out[j], min(h) if min(h) > FROM else 0.0)
    return out


def samples(tracks):
    """(points (n, 2), the rail's height there, the next point of the same way) on every track's axis and SIDE to either
    side, each STEP m and at the track's end."""
    P, Z, Q = [], [], []
    for E in tracks.E.values():
        p = np.asarray(E["p"], float)[:, :2]
        m = np.r_[0.0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        s = np.arange(0.0, m[-1] + 0.01, STEP)
        s = np.r_[s, m[-1]] if m[-1] - s[-1] > 0.01 else s
        def at(v, p=p, m=m):
            return np.column_stack([np.interp(v, m, p[:, 0]), np.interp(v, m, p[:, 1])])
        c, d = at(s), at(np.minimum(s + 0.5, m[-1])) - at(np.maximum(s - 0.5, 0.0))
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        z = np.interp(s, m, np.asarray(E["z"], float))
        for side in (0.0, SIDE, -SIDE):
            at_side = c + side * n
            P.append(at_side)
            Q.append(np.concatenate([at_side[1:], at_side[-1:]]))
            Z.append(z)
    return np.concatenate(P), np.concatenate(Z), np.concatenate(Q)


def models(name, root):
    """The buildings of a tile, each a (m, 3, 3)."""
    import tile_file
    h, b = tile_file.read(name, "buildings", root)
    P = np.frombuffer(b, "<i2").reshape(-1, 3).astype(float) * np.asarray(h["q"], float) + np.asarray(h["o"], float)
    at = 0
    for n in h["b"]:
        yield P[at:at + n].reshape(-1, 3, 3)
        at += n


def measure(root=ROOT):
    """(points, the lowest face over each or across the way from it to the next). A way is asked of every building it
    touches: one that begins before the wall runs through it too."""
    from scipy.spatial import cKDTree
    import tile_decks
    import tile_file
    P, Z, Q = samples(tile_decks.city_tracks(root))
    tree, low = cKDTree(P), np.full(len(P), np.inf)
    lo, hi = np.minimum(P, Q), np.maximum(P, Q)
    for t in tile_file.load_index(root)["tiles"]:
        if "buildings" not in t:
            continue
        for T in models(t["name"], root):
            a, b = T[:, :, :2].min(axis=(0, 1)), T[:, :, :2].max(axis=(0, 1))
            j = np.array(tree.query_ball_point((a + b) / 2, float(np.hypot(*(b - a))) / 2 + STEP + 0.1), int)
            j = j[((hi[j] >= a) & (lo[j] <= b)).all(axis=1)] if len(j) else j
            if len(j):
                low[j] = np.minimum(low[j], np.minimum(lowest(T, P[j], Z[j]), crossed(T, P[j], Q[j], Z[j])))
    return P, low


def places(P, low, under=TRAM, reach=PLACE):
    """The samples under `under` by place: [(middle, how many, the lowest)], the most first."""
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    k = np.flatnonzero(low < under)
    if not len(k):
        return []
    _, of = connected_components(cKDTree(P[k]).sparse_distance_matrix(cKDTree(P[k]), reach), directed=False)
    out = [(P[k[of == g]].mean(axis=0), int((of == g).sum()), float(low[k[of == g]].min())) for g in range(of.max() + 1)]
    return sorted(out, key=lambda r: -r[1])


def faults(rows, known=None):
    """What of places() is not in KNOWN, grew or came lower, and what of KNOWN is not there, as text. A known place stands
    for one."""
    bad, left = [], list((KNOWN if known is None else known).values())
    for at, n, z in rows:
        k = next((v for v in left if np.hypot(*(np.asarray(v[0]) - at)) < PLACE), None)
        if k:
            left.remove(k)
        if k is None or n > k[1] or z < k[2] - LOWER:
            bad.append(f"({at[0]:.0f}, {at[1]:.0f}): {n} samples with a building's face under {TRAM} m over the rail, the lowest at {z:.2f} m"
                       + (f"; {k[1]} from {k[2]:.2f} m are known ({k[3]})" if k else ""))
    return bad + [f"({k[0][0]}, {k[0][1]}): nothing under {TRAM} m, where {k[1]} samples are known: mended, or not read" for k in left]


def check(root=ROOT, known=None, seen=SEEN):
    """(measure()'s points and heights, places(), the faults)."""
    P, low = measure(root)
    rows, n = places(P, low), int(np.isfinite(low).sum())
    return P, low, rows, faults(rows, known) + ([f"only {n:,} samples lie under a building, of {seen:,} at the least: not all was read"] if n < seen else [])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=ROOT, help="the checkout whose data/ is measured")
    ap.add_argument("--list", type=int, default=20)
    a = ap.parse_args(argv)
    P, low, rows, bad = check(a.root)
    print(f"{len(P):,} samples over the tracks, {int(np.isfinite(low).sum()):,} of them under a building; its lowest face under "
          + ", ".join(f"{v} m: {int((low < v).sum())}" for v in (TRAM, 3.5, 4.2)))
    for at, n, z in rows[:a.list]:
        print(f"  ({at[0]:.0f}, {at[1]:.0f}): {n} under {TRAM} m, the lowest {z:.2f} m over the rail")
    print("\n".join(["FAULT " + b for b in bad]) or "no building stands in a tram's way")
    return int(bool(bad))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
