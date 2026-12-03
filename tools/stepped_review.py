# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/lint.js `steppedCurves`' rule in Python (#368, #672): where a polyline turns in a step within a curve.
tools/di_network.py states the stepped-curve answers (data/truth.json trackSources.steppedAnswers) on DI's own lines
by it; tools/test_stepped_review_page.py holds it to lint.js itself.

The review set this tool wrote, reports/review/stepped-curves.json (#368, closed), had no place left and its writer was
removed with it (#729).
"""
import math

SHORT, LONG = 2.5, 12.5  # m either side: the check's STEP_SHORT and STEP_LONG (tools/lint.js)


def along(p):
    """(length, at(s)) of a polyline of [x, y, ...] points, linear between them."""
    cum = [0.0]
    for a, b in zip(p, p[1:]):
        cum.append(cum[-1] + math.dist(a[:2], b[:2]))

    def at(s):
        s = max(0.0, min(cum[-1], s))
        lo, hi = 0, len(cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if cum[mid] <= s else (lo, mid)
        t = (s - cum[lo]) / ((cum[hi] - cum[lo]) or 1e-9)
        return (p[lo][0] + (p[hi][0] - p[lo][0]) * t, p[lo][1] + (p[hi][1] - p[lo][1]) * t)
    return cum[-1], at


def circle_radius(a, b, c):
    """The radius of the circle through three points, at most 1e6 m (a line), as the check computes it."""
    ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
    cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return 1e6 if cross <= 1e-9 else min(1e6, ab * bc * ca / (2 * cross))


STEP_RATIO, STEP_CURVE = 3, 1500  # tools/lint.js steppedCurves: R25 under STEP_CURVE m and R5 * STEP_RATIO under R25


def turn(a, b, c):
    """lint.js turn: the sign of the turn a -> b -> c."""
    v = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
    return (v > 0) - (v < 0)


def stepped_places(p):
    """tools/lint.js steppedCurves on one polyline (#672): every 2 m from LONG to its length less LONG, where the radius
    over 25 m is under STEP_CURVE and over STEP_RATIO times the radius over 5 m, but a reverse curve's middle (the two
    halves turning opposite ways, the 5 m radius no tighter than either half's): [{'s', 'xy', 'r5', 'r25'}]."""
    L, at = along(p)
    out = []
    s = LONG
    while s < L - LONG:
        r5, r25 = circle_radius(at(s - SHORT), at(s), at(s + SHORT)), circle_radius(at(s - LONG), at(s), at(s + LONG))
        if r25 < STEP_CURVE and r5 * STEP_RATIO < r25:
            h = LONG / 2
            a0, a1, m, b1, b0 = at(s - LONG), at(s - h), at(s), at(s + h), at(s + LONG)
            if not (turn(a0, a1, m) * turn(m, b1, b0) < 0 and r5 >= min(circle_radius(a0, a1, m), circle_radius(m, b1, b0))):
                out.append({'s': s, 'xy': m, 'r5': r5, 'r25': r25})
        s += 2
    return out
