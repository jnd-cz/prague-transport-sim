# SPDX-License-Identifier: AGPL-3.0-or-later
"""The signs photos show (data/truth.json `trackSigns`, #1521), each at its place on the city's track graph: the plates
that limit the speed for tools/edge_limits.py, the others for tools/track_plates.py. A module, no command.

A fact gives its place on the track (`at`, lat and lon) and the way it is read (`heading`): it stands on the edge nearest
it within NEAR m that runs within TURN degrees of that way. One that finds no edge is reported, not guessed.
"""
import math

SPEED = ("restriction", "point", "smallRadius", "switchV")   # the kinds with a limit (tools/edge_limits.py)
NEAR = 4.0     # m from a fact's place to its track (the other direction's lies 3 m off: `heading` tells them apart)
TURN = 40.0    # degrees between a fact's heading and its track's


def facts(truth):
    return (truth.get("trackSigns") or {}).get("facts") or []


def project(G, e, x, y):
    """(m off, m along) of the point from edge e of tools/edge_limits.py's Graph."""
    p, c, best = G.pts[e], G.cum[e], (math.inf, 0.0)
    for k in range(len(p) - 1):
        (ax, ay), (bx, by) = p[k][:2], p[k + 1][:2]
        ex, ey = bx - ax, by - ay
        l2 = ex * ex + ey * ey
        t = max(0.0, min(1.0, ((x - ax) * ex + (y - ay) * ey) / l2)) if l2 > 0 else 0.0
        best = min(best, (math.hypot(ax + ex * t - x, ay + ey * t - y), c[k] + t * math.sqrt(l2)))
    return best


def heading(G, e, m):
    """The unit way of edge e at m, from its first node on."""
    a, b = G.at(e, m - 1.0), G.at(e, m + 1.0)
    n = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    return (b[0] - a[0]) / n, (b[1] - a[1]) / n


def near_edges(G, x, y, reach):
    """[(m off, edge, m along)] of the edges within `reach` m of the point, the nearest first."""
    out = []
    for e in range(G.n):
        p = G.pts[e]
        if min(q[0] for q in p) - reach > x or max(q[0] for q in p) + reach < x or min(q[1] for q in p) - reach > y or max(q[1] for q in p) + reach < y:
            continue
        d, m = project(G, e, x, y)
        if d <= reach:
            out.append((d, e, m))
    return sorted(out)


def place(G, x, y, degrees, reach=NEAR):
    """(edge, m, dir) of the track nearest (x, y) that runs the way `degrees`, or None."""
    hx, hy = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    for _, e, m in near_edges(G, x, y, reach):
        tx, ty = heading(G, e, m)
        c = tx * hx + ty * hy
        if abs(c) >= math.cos(math.radians(TURN)):
            return e, m, 1 if c > 0 else -1
    return None


def placed(G, some, xy, log=print):
    """[(fact, edge, m, dir)] of the facts with a heading; `xy(lat, lon)`: the city frame's (tools/geo.py Frame)."""
    out = []
    for f in some:
        x, y = (float(v) for v in xy(*f["at"]))
        at = place(G, x, y, f["heading"])
        if at is None:
            log(f"data/truth.json trackSigns {f['id']}: no track within {NEAR:g} m of its place that way")
            continue
        out.append((f, *at))
    return out
