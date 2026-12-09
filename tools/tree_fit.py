# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the tree register's trees lie in the frame the tree rows lie in (#1155): used by tools/geoportal.py at every
build of the trees; no command of its own.

IPR's hosted layers are stored in Web Mercator, each loaded from S-JTSK with its own datum shift (docs/knowledge.md,
"Layer registration"). The tree register's lat/lon lay ~10 m off until November 2026 and was asked for as S-JTSK, which
gave the shift back; the layer was published anew by 2026-12-03 with its lat/lon right, and from then the S-JTSK answer
was the one 10 m off: 40,711 trees went into the city's data on carriageways and nothing noticed.

The tree rows (another layer, lines drawn along a row) are the reference: a register tree that belongs to a row lies
within ON_ROW m of one of the row's samples (a sample every 9 m). Measured on the two fetches (the trees within NEAR m
of a sample):

| | on a row | median to a row | best shift |
|---|---|---|---|
| right (fetched 2026-11-06, 13,012 trees) | 74 % | 3.0 m | (0, 0) |
| 10 m off (fetched 2026-12-03, 5,666 trees) | 17 % | 7.2 m | (+6, +8) m, then 3.0 m |
| four cells asked again 2026-12-08, lat/lon | 82-93 % | 2.1-2.9 m | |
| the same as S-JTSK | 0-9 % | 6.6-8.7 m | |

check() stops a build whose trees fit better at a shift than where they are.
"""
import numpy as np

NEAR = 15.0       # m: a register tree this near a row's sample is taken to belong to a row
ON_ROW = 4.6      # m: half the samples' spacing: on the row
REACH, STEP = 14, 2   # m: the shifts tried, and their step
LEAST = 200       # trees by a row the check needs for a verdict
MOVED = 3.0       # m: a best shift past this, with BETTER m less to the rows, is a frame error
BETTER = 1.5
MOST = 6000       # trees the shifts are tried on (every n-th: the same at every run)


def row_fit(trees, rows):
    """The register's trees ((n, 2), m) against the rows' samples ((m, 2)): {"near": trees within NEAR m of a sample,
    "onRow": their share within ON_ROW, "median": their median distance to a sample, "shift": the (dx, dy) that
    brings them nearest, "medianAt": their median distance there}; None without trees or samples."""
    from scipy.spatial import cKDTree
    T, R = np.asarray(trees, float).reshape(-1, 2), np.asarray(rows, float).reshape(-1, 2)
    if not len(T) or not len(R):
        return None
    tree = cKDTree(R)
    d = tree.query(T)[0]
    P = T[d < NEAR]
    if not len(P):
        return {"near": 0, "onRow": 0.0, "median": None, "shift": (0, 0), "medianAt": None}
    Q = P[::max(1, len(P) // MOST)]
    best = (float(np.median(tree.query(Q)[0])), (0, 0))
    for dx in range(-REACH, REACH + 1, STEP):
        for dy in range(-REACH, REACH + 1, STEP):
            m = float(np.median(tree.query(Q + (dx, dy))[0]))
            if m < best[0] - 1e-9:
                best = (m, (dx, dy))
    return {"near": int(len(P)), "onRow": float((d[d < NEAR] < ON_ROW).mean()), "median": float(np.median(d[d < NEAR])),
            "shift": best[1], "medianAt": best[0]}


def verdict(fit):
    """None where the trees lie on their rows or too few say; else what is wrong, in a sentence."""
    if not fit or fit["near"] < LEAST:
        return None
    dx, dy = fit["shift"]
    if (dx * dx + dy * dy) ** 0.5 > MOVED and fit["medianAt"] < fit["median"] - BETTER:
        return (f"the tree register's trees lie {fit['median']:.1f} m from the tree rows at the median ({100 * fit['onRow']:.0f} % on a "
                f"row), and {fit['medianAt']:.1f} m when moved by ({dx:+d}, {dy:+d}) m: the service's frame changed "
                "(tools/tree_fit.py, docs/knowledge.md \"Layer registration\"); ask it both ways and see which lies on the rows")
    return None


def check(trees, rows, log=print):
    """row_fit() said, and SystemExit where verdict() finds the frame wrong."""
    fit = row_fit(trees, rows)
    if fit and fit["near"]:
        log(f"the register's trees against the tree rows: {fit['near']} by a row, {100 * fit['onRow']:.0f} % on it, "
            f"median {fit['median']:.1f} m (best shift {fit['shift']}: {fit['medianAt']:.1f} m)")
    bad = verdict(fit)
    if bad:
        raise SystemExit(bad)
    return fit
