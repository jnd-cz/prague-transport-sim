# SPDX-License-Identifier: AGPL-3.0-or-later
"""How near the drawn buildings come to the rails under them: the lowest face over every track (#199).

    python -P -E tools/bench/buildings_over_rails.py [--root DIR] [--list N]

tools/tile_passages.py cuts the space the trams need out of the buildings over a track, and then draws walls and a
ceiling into the opening. #1633 counted what it cut and looked at the pictures from the street; its tests had level
rails. Nothing read what it had drawn, and the ceilings of three depot halls lay as low as 1.8 m over rails that climb
inside. So this reads the finished tiles (data/tiles/TILE.objects.bin, `buildings`): straight up from the axis of every
track and SIDE m to either side of it, each STEP m, the lowest face more than FROM over the rail
(data/city.heights.json; under it are floors and thresholds).

A place is a fault where that face is under TRAM. The candidate of 31 December had 939 such samples in four depots, the
data before #1633, whose buildings had no ground floor there, none. Exit 1 with one that is not in KNOWN, or with more samples than it
says there."""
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
# {place: (its middle, samples, why)}: no ceiling of ours: only the model's floor and its own roof are over the rail there
KNOWN = {
    "Vozovna Žižkov": ((4093, -227), 10, "the hall's own roof, 2.99-3.10 m over rails that climb 3.3 m inside"),
    "Vozovna Střešovice": ((-2275, 1055), 9, "a low roof of the model's own, 2.73-3.01 m over the rail, beside the track's axis only"),
    "Vozovna Strašnice": ((4485, -1839), 6, "the hall's own roof, 3.07-3.18 m over the rail"),
}


def lowest(faces, xy, z):
    """The lowest height over z (n) of the triangles `faces` (m, 3, 3) straight over the points xy (n, 2), of those more
    than FROM over it; inf where there is none."""
    p, q, r = faces[:, 0], faces[:, 1], faces[:, 2]
    det = (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (r[:, 0] - p[:, 0]) * (q[:, 1] - p[:, 1])
    k = np.abs(det) > 1e-4   # (an upright face is over nothing)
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


def samples(tracks):
    """(points (n, 2), the rail's height there) on every track's axis and SIDE to either side, each STEP m."""
    P, Z = [], []
    for E in tracks.E.values():
        p = np.asarray(E["p"], float)[:, :2]
        m = np.r_[0.0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        s = np.arange(0.0, m[-1] + 0.01, STEP)
        def at(v, p=p, m=m):
            return np.column_stack([np.interp(v, m, p[:, 0]), np.interp(v, m, p[:, 1])])
        c, d = at(s), at(np.minimum(s + 0.5, m[-1])) - at(np.maximum(s - 0.5, 0.0))
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        z = np.interp(s, m, np.asarray(E["z"], float))
        for side in (0.0, SIDE, -SIDE):
            P.append(c + side * n)
            Z.append(z)
    return np.concatenate(P), np.concatenate(Z)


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
    """(points, the lowest face over each)."""
    from scipy.spatial import cKDTree
    import tile_decks
    import tile_file
    P, Z = samples(tile_decks.city_tracks(root))
    tree, low = cKDTree(P), np.full(len(P), np.inf)
    for t in tile_file.load_index(root)["tiles"]:
        if "buildings" not in t:
            continue
        for T in models(t["name"], root):
            a, b = T[:, :, :2].min(axis=(0, 1)), T[:, :, :2].max(axis=(0, 1))
            j = np.array(tree.query_ball_point((a + b) / 2, float(np.hypot(*(b - a))) / 2 + 0.1), int)
            j = j[((P[j] >= a) & (P[j] <= b)).all(axis=1)] if len(j) else j
            if len(j):
                low[j] = np.minimum(low[j], lowest(T, P[j], Z[j]))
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
    """What of places() is not in KNOWN, or grew, as text."""
    bad = []
    for at, n, z in rows:
        k = next((v for v in (KNOWN if known is None else known).values() if np.hypot(*(np.asarray(v[0]) - at)) < PLACE), None)
        if k is None or n > k[1]:
            bad.append(f"({at[0]:.0f}, {at[1]:.0f}): {n} samples with a building's face under {TRAM} m over the rail, the lowest at {z:.2f} m"
                       + (f"; {k[1]} are known ({k[2]})" if k else ""))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=ROOT, help="the checkout whose data/ is measured")
    ap.add_argument("--list", type=int, default=20)
    a = ap.parse_args(argv)
    P, low = measure(a.root)
    print(f"{len(P):,} samples over the tracks, {int(np.isfinite(low).sum()):,} of them under a building; its lowest face under "
          + ", ".join(f"{v} m: {int((low < v).sum())}" for v in (TRAM, 3.5, 4.2)))
    rows = places(P, low)
    for at, n, z in rows[:a.list]:
        print(f"  ({at[0]:.0f}, {at[1]:.0f}): {n} under {TRAM} m, the lowest {z:.2f} m over the rail")
    bad = faults(rows)
    print("\n".join(["FAULT " + b for b in bad]) or "no building stands in a tram's way")
    return int(bool(bad))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
