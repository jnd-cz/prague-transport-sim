# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey polygons visible to the shared track height samples, in survey order (#1381)."""
import bisect
import hashlib
import json
import math
import os

CELL = 25  # m. A larger cell retains more irrelevant areas. No interpolation across cells.


def cells(points):
    rows = {}
    for x, y in points:
        rows.setdefault(math.floor(y / CELL), set()).add(math.floor(x / CELL))
    return [[y, sorted(xs)] for y, xs in sorted(rows.items())]


def select(areas, window):
    """Keep entire polygons including holes. A polygon may surround a bin with no vertex near it."""
    rows = window["rows"]
    ys = [y for y, _ in rows]
    selected = []
    for a in areas:
        level = a.get("l")
        classes = window["surface"] if level == 0 else window["under"] if (level or 0) < 0 else ()
        r = a.get("r") or []
        if a.get("c") not in classes or len(r) < 3:
            continue
        x, y = zip(*(p[:2] for p in r))
        left, right = math.floor(min(x) / CELL), math.floor(max(x) / CELL)
        lo, hi = math.floor(min(y) / CELL), math.floor(max(y) / CELL)
        for i in range(bisect.bisect_left(ys, lo), bisect.bisect_right(ys, hi)):
            xs = rows[i][1]
            j = bisect.bisect_left(xs, left)
            if j < len(xs) and xs[j] <= right:
                selected.append(a)
                break
    return selected


def digest(window, areas):
    h = hashlib.sha256(json.dumps(window, sort_keys=True).encode())
    for a in areas:
        h.update(json.dumps(a, separators=(",", ":"), sort_keys=True).encode())
    return h.hexdigest()


def read(path, points, surface, under):
    """The solver and cache validation use the very same selection, including its order."""
    import stepcache
    window = {"rows": cells(points), "surface": sorted(surface), "under": sorted(under)}
    with open(path, encoding="utf-8") as f:
        areas = select(json.load(f)["areas"], window)
    for t in stepcache._TRACERS:
        if t.on and os.path.abspath(path) == os.path.join(t.root, "data", "city.dtm.json"):
            t.height_window = [window, digest(window, areas)]
    return areas


def matches(path, record):
    try:
        window, expected = record
        with open(path, encoding="utf-8") as f:
            areas = select(json.load(f)["areas"], window)
        return digest(window, areas) == expected
    except (OSError, KeyError, TypeError, IndexError, ValueError):
        return False
