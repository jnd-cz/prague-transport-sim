# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vertical track profile: the smallest change to the selected rail heights that keeps every change of grade
within the design radius (#188).

    python -P -E tools/track_profile.py --check          # the review queue's profiles before / after
    python -P -E tools/track_profile.py --calibrate      # against numeric DI (needs reports/track-heights.json)
    python -P -E tools/track_profile.py --steps          # where the curve cannot follow the selected heights, by cause

A tram track is built of grades joined by vertical curves of radius at least 500 m in a street in closed
built-up areas and 1000 m on open track and in switches (data/truth.json trackGeometry, ČSN 73 6412 as quoted
by Hradil 2020). The archived heights wiggle by 0.1-0.3 m at record joints and between vertices (a 0.27 m bump
over 7 m at Hlavní nádraží is a radius of ~75 m), which a driver would feel and the cab view would show. The fit
keeps the data where its curvature is within 1/R and bends it least where it is not; points that the curve
cannot follow lose weight (Tukey), so a lone bump is dropped rather than spread over its neighbours.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
ITERATIONS, ROBUST, TOL = 3000, 6, 1.02  # ADMM steps, robust reweighting rounds, radius tolerance
STEP = .3  # m: a point the curve misses by more is a step (#184's departure threshold), not a wiggle


def radii(truth=None):
    """The design minimum radii (street, open track, switch) from data/truth.json, and the floor under them (`min`: the
    radius gives way to the data no further, the maintainer's rule; the street's radius where there is none)."""
    truth = truth or json.loads((ROOT/'data/truth.json').read_text(encoding='utf-8'))
    facts = {f['id']:f['value'] for f in truth['trackGeometry']['facts']}
    return {'street':facts['vertical-radius-street'],'open':facts['vertical-radius-open-track'],
            'switch':facts['vertical-radius-switch'],'min':facts.get('vertical-radius-min',facts['vertical-radius-street'])}


def curvature(s, z):
    """Second derivative at the inner points of an uneven (s, z) series."""
    out = []
    for i in range(1,len(s)-1):
        h0, h1 = s[i]-s[i-1], s[i+1]-s[i]
        out.append(2*((z[i+1]-z[i])/h1-(z[i]-z[i-1])/h0)/(h0+h1))
    return out


def _second(s):
    """The rows of the second-difference operator: {column: coefficient} for each inner point."""
    rows = []
    for i in range(1,len(s)-1):
        h0, h1 = s[i]-s[i-1], s[i+1]-s[i]
        c = 2/(h0+h1)
        rows.append({i-1:c/h0, i:-c*(1/h0+1/h1), i+1:c/h1})
    return rows


def _factor(n, w, rows, lam):
    """Banded Cholesky of diag(w) + D^T diag(lam) D (pentadiagonal)."""
    A = [[0.0]*3 for _ in range(n)]  # A[i][k]: row i, column i+k
    for i in range(n):
        A[i][0] += w[i]
    for r,l in zip(rows,lam):
        for a,da in r.items():
            for e,de in r.items():
                if e >= a:
                    A[a][e-a] += l*da*de
    L = [[0.0]*3 for _ in range(n)]  # L[i][k]: row i, column i-k
    for i in range(n):
        for k in (2,1):
            j = i-k
            if j < 0:
                continue
            v = A[j][k] - sum(L[i][k+m]*L[j][m] for m in range(1,3-k) if j-m >= 0 and k+m <= 2)
            L[i][k] = v/L[j][0]
        v = A[i][0]-sum(L[i][k]*L[i][k] for k in (1,2) if i-k >= 0)
        L[i][0] = math.sqrt(max(v,1e-12))
    return L


def _back(L, b):
    n = len(L)
    y = [0.0]*n
    for i in range(n):
        y[i] = (b[i]-sum(L[i][k]*y[i-k] for k in (1,2) if i-k >= 0))/L[i][0]
    f = [0.0]*n
    for i in range(n-1,-1,-1):
        f[i] = (y[i]-sum(L[i+k][k]*f[i+k] for k in (1,2) if i+k < n))/L[i][0]
    return f


def _solve(s, z, w, lam):
    """argmin sum w (z-f)^2 + sum lam_i (f''_i)^2."""
    rows = _second(s)
    return _back(_factor(len(s),w,rows,lam[1:-1]),[a*b for a,b in zip(w,z)])


def _sq(x):
    """x squared as a product, the same on every machine: a number's `**` is C's pow, whose last bit is each system's maths
    library's own, and here it goes round the solver's iterations (#1618, tools/ties.py hypot)."""
    return x*x


class _D:
    """The second-difference operator of an uneven s as its three diagonals (numpy), and diag(w) + D^T diag(lam) D, the
    same system for every ADMM step, by its banded Cholesky factor (#205: the list loops of _back and the row sums were
    52 % of line_heights.py; #516: the product with the dense inverse that replaced them, 1.66 ms a step on 3303 points,
    against LAPACK's banded solve, 50 us; docs/decisions/2026-11-13-scipy-banded-solve.md)."""

    def __init__(self, s):
        s = np.asarray(s, dtype=float)
        h0, h1 = s[1:-1]-s[:-2], s[2:]-s[1:-1]
        c = 2/(h0+h1)
        self.n, self.l, self.c, self.r = len(s), c/h0, -c*(1/h0+1/h1), c/h1

    def __call__(self, f):
        return self.l*f[:-2]+self.c*f[1:-1]+self.r*f[2:]

    def T(self, q):
        b = np.zeros(self.n)
        b[:-2] += self.l*q
        b[1:-1] += self.c*q
        b[2:] += self.r*q
        return b

    def system(self, w, lam):
        """diag(w) + D^T diag(lam) D (pentadiagonal): a function solving it for b, by LAPACK's banded Cholesky factor
        (dpbtrf once, dpbtrs a step; O(n) each). Its answers lie within 3e-12 m of the dense inverse's, and the heights
        came out byte-identical (#516)."""
        from scipy.linalg.lapack import dpbtrf, dpbtrs
        lam = np.asarray(lam, dtype=float)
        ab = np.zeros((3, self.n))  # (upper band storage: ab[2] the diagonal, ab[1][j] = A[j-1, j], ab[0][j] = A[j-2, j])
        ab[2] = w
        ab[2, :-2] += lam*self.l*self.l
        ab[2, 1:-1] += lam*self.c*self.c
        ab[2, 2:] += lam*self.r*self.r
        ab[1, 1:-1] += lam*self.l*self.c
        ab[1, 2:] += lam*self.c*self.r
        ab[0, 2:] += lam*self.l*self.r
        cb, info = dpbtrf(ab)
        if info:
            raise np.linalg.LinAlgError(f"the profile's system is not positive definite (dpbtrf: {info})")
        return lambda b: dpbtrs(cb, b)[0]


def _capped(s, z, w, cap, rows, f=None, u=None, y=None):
    """argmin sum w (z-f)^2 subject to |f''_i| <= cap_i, by ADMM on u = D f (one factorisation)."""
    n, m = len(s), len(rows)
    h = sorted(b-a for a,b in zip(s,s[1:]))[(n-1)//2]
    rho = _sq(_sq(max(h,.5)))  # (D's entries ~ 1/h^2: rho D^T D ~ the data weights)
    D = _D(s)
    Ai = D.system(w,[rho]*m)
    z, w, cap = (np.asarray(a, dtype=float) for a in (z, w, cap))
    f = np.array(f if f is not None else z, dtype=float)
    u = np.array(u, dtype=float) if u is not None else np.clip(D(f),-cap,cap)
    y = np.array(y, dtype=float) if y is not None else np.zeros(m)
    wz = w*z
    for it in range(ITERATIONS):
        f = Ai(wz+rho*D.T(u-y))
        d = D(f)
        u = np.clip(d+y,-cap,cap)
        y = y+d-u
        if it % 25 == 24 and np.all(np.abs(d) <= cap*TOL):
            break
    return f.tolist(),u.tolist(),y.tolist()


def vertical_profile(s, z, rmin, weight=None, pins=(), scale=.05, pin_weight=1e6):
    """Heights along one track (s ascending, metres) bent least so that no change of grade is tighter than
    rmin (a number or one per point). weight: confidence per point (0 drops it), pins: indices held fixed (a
    junction's height, a reviewed DI point) with pin_weight, never dropped as outliers. scale: the noise the curve
    may ignore, Tukey's c = 4.685 scale; a point further off than c after a round no longer pulls the curve.
    Returns the heights, per point what was moved (> 2 cm) for the log, and the tightest radius left."""
    n = len(s)
    if n < 3:
        return {'z':list(z),'moved':[],'min_radius':math.inf}
    rmin = [rmin]*n if isinstance(rmin,(int,float)) else list(rmin)
    base = [1.0]*n if weight is None else [float(x) for x in weight]
    pinned = set(pins)
    for i in pinned:
        base[i] = pin_weight
    rows, cap = _second(s), [1/r for r in rmin[1:-1]]
    w, state, c = list(base), (None,None,None), 4.685*scale
    # A robust start: a plain first round bent the whole curve towards one bad record (Malovanka, an 83 m spike
    # over 25 m, moved 32 good points by over 0.3 m; #190), and Tukey then dropped them too. A point further than
    # 2c from the median of its 11 neighbours starts without a pull; the rounds below may bring it back.
    for i in range(n):
        near = sorted(z[max(0,i-5):i+6])
        if abs(z[i]-near[len(near)//2]) > 2*c and i not in pinned:
            w[i] = 1e-4*base[i]
    for _ in range(ROBUST):
        f,u,y = _capped(s,z,w,cap,rows,*state)
        state = (f,u,y)
        nw = [base[i] if i in pinned else base[i]*(_sq(1-_sq((z[i]-f[i])/c)) if abs(z[i]-f[i]) < c else 1e-4*base[i])
              for i in range(n)]
        if max(abs(a-b) for a,b in zip(nw,w)) < .01:
            break
        w = nw
    moved = [{'s':round(s[i],2),'from':round(z[i],3),'to':round(f[i],3)} for i in range(n) if abs(f[i]-z[i]) > .02]
    # (a point the curve misses by more than 0.3 m is not a wiggle but a step: another rule's business, #184)
    steps = [m for m in moved if abs(m['to']-m['from']) > STEP]
    return {'z':f,'moved':moved,'steps':steps,'min_radius':min(implied_radii(s,f),default=math.inf)}


SMOOTH = 1.0  # curvature penalty of the band rule, in h^4 (h the median spacing): smooths noise over ~h, not more


def banded_profile(s, z, rmin, tol, weight=None, smooth=SMOOTH):
    """Heights nearest z (least squares, `weight` per point) that stay within `tol` of it (a number or one per point;
    None: no band there, a held bin or a lone bad point) and turn no tighter than rmin, with a small penalty on
    curvature so that a short noisy stretch is not followed into humps (the band rule, #197, 2026-11-03: "If the
    curve >=500m fits within 10cm then it's solved"). ADMM on u = D f (the radius) and v = f (the band), one banded
    factorisation. Returns the heights, whether the band and the radius are met (`fits`), how far each point lies
    outside its band (`excess`) and the tightest radius."""
    n = len(s)
    rmin = [rmin]*n if isinstance(rmin,(int,float)) else list(rmin)
    tol = [tol]*n if tol is None or isinstance(tol,(int,float)) else list(tol)
    if n < 3:
        return {'z':list(z),'fits':True,'excess':[0.0]*n,'min_radius':math.inf}
    w = [1.0]*n if weight is None else [float(x) for x in weight]
    cap = np.array([1/r for r in rmin[1:-1]])
    h = sorted(b-a for a,b in zip(s,s[1:]))[(n-1)//2]
    rho1, rho2 = _sq(_sq(max(h,.5))), 1.0
    D = _D(s)
    Ai = D.system([wi+rho2 for wi in w],[(smooth+1)*rho1]*(n-2))
    z = np.asarray(z, dtype=float)
    free = np.array([t is None for t in tol])
    t = np.array([0.0 if t is None else t for t in tol])
    lo, hi = np.where(free,-np.inf,z-t), np.where(free,np.inf,z+t)
    wz = np.asarray(w, dtype=float)*z
    f = z.copy()
    u, v = np.clip(D(f),-cap,cap), np.clip(f,lo,hi)
    y1, y2 = np.zeros(n-2), np.zeros(n)
    for it in range(ITERATIONS):
        last = f
        f = Ai(wz+rho2*(v-y2)+rho1*D.T(u-y1))
        d = D(f)
        u = np.clip(d+y1,-cap,cap)
        v = np.clip(f+y2,lo,hi)
        y1 = y1+d-u
        y2 = y2+f-v
        # (feasible is not yet optimal: the curvature penalty acts only as the curve settles, so it must stop moving)
        if (it % 25 == 24 and np.all(np.abs(d) <= cap*TOL) and np.max(np.abs(f-v)) < 1e-3
                and np.max(np.abs(f-last)) < 1e-6):
            break
    excess = np.where(free,0.0,np.maximum(0.0,np.abs(f-z)-t))
    fits = bool(excess.max() <= .005 and np.all(np.abs(D(f)) <= cap*TOL))
    f = f.tolist()
    return {'z':f,'fits':fits,'excess':excess.tolist(),'min_radius':min(implied_radii(s,f),default=math.inf)}


def _thirds(s, z):
    """The third divided differences of an uneven s: each row's four coefficients, [4][n-3], and the differences of z."""
    pos = np.asarray(s, dtype=float)
    C, d = [np.ones(len(pos))], np.asarray(z, dtype=float)
    for k in range(3):
        h = (pos[k + 1:] - pos[:-k - 1]) / (k + 1)
        zero = np.zeros(len(h))
        C = [((C[j - 1][1:] if j else zero) - (C[j][:-1] if j < len(C) else zero)) / h for j in range(len(C) + 1)]
        d = (d[1:] - d[:-1]) / h
    return C, d


def _smoothest(w, C, d):
    """The x with the least sum (w x)^2 + sum (C x + d)^2, C's row i on x[i..i+3], by Givens rotations row by row.

    Plain numbers with + - * / and sqrt alone, which every machine rounds alike. The dense solve of (w^2 + C^T C) x = -C^T d
    before it answered by the order in which the processor's BLAS adds up, 7.5e-10 m apart between two kernels (#1618), and
    took every core for it. This is O(n), and within 1e-12 m of an exact solve where points lie a tenth of a millimetre
    apart, where the dense one was 20 mm off (the tracks' own points lie 2.6 m apart and more: it had no such error there)."""
    sqrt, n = math.sqrt, len(w)
    w, d, (C0, C1, C2, C3) = w.tolist(), d.tolist(), (c.tolist() for c in C)
    R = []    # (row i of the triangle: x[i..i+3]'s coefficients and the right side)
    a0 = a1 = a2 = aq = b0 = b1 = bq = c0 = cq = 0.0    # (the rows i, i+1, i+2 so far, each from its own diagonal on)
    for i in range(n):
        # the point's own pull, w x[i] = 0, into the three rows
        v0, v1, v2, vq = w[i], 0.0, 0.0, 0.0
        r = sqrt(a0 * a0 + v0 * v0)
        c, g = a0 / r, v0 / r
        a0, a1, v1, a2, v2, aq, vq = r, c * a1, -g * a1, c * a2, -g * a2, c * aq, -g * aq
        r = sqrt(b0 * b0 + v1 * v1)
        if r:
            c, g = b0 / r, v1 / r
            b0, b1, v2, bq, vq = r, c * b1 + g * v2, c * v2 - g * b1, c * bq + g * vq, c * vq - g * bq
        r = sqrt(c0 * c0 + v2 * v2)
        if r:
            c, g = c0 / r, v2 / r
            c0, cq = r, c * cq + g * vq
        if i >= n - 3:
            R.append((a0, a1, a2, 0.0, aq))
            a0, a1, a2, aq, b0, b1, bq, c0, cq = b0, b1, 0.0, bq, c0, 0.0, cq, 0.0, 0.0
            continue
        # the curve's row, C x = -d; what is left of it is the row i+3
        v0, v1, v2, v3, vq = C0[i], C1[i], C2[i], C3[i], -d[i]
        r = sqrt(a0 * a0 + v0 * v0)
        c, g = a0 / r, v0 / r
        R.append((r, c * a1 + g * v1, c * a2 + g * v2, g * v3, c * aq + g * vq))
        v1, v2, v3, vq = c * v1 - g * a1, c * v2 - g * a2, c * v3, c * vq - g * aq
        r = sqrt(b0 * b0 + v1 * v1)
        c, g = (b0 / r, v1 / r) if r else (1.0, 0.0)
        a0, a1, v2, a2, v3, aq, vq = r, c * b1 + g * v2, c * v2 - g * b1, g * v3, c * v3, c * bq + g * vq, c * vq - g * bq
        r = sqrt(c0 * c0 + v2 * v2)
        c, g = (c0 / r, v2 / r) if r else (1.0, 0.0)
        b0, b1, v3, bq, vq = r, g * v3, c * v3, c * cq + g * vq, c * vq - g * cq
        c0, cq = v3, vq
    x, x1, x2, x3 = [0.0] * n, 0.0, 0.0, 0.0
    for i in range(n - 1, -1, -1):
        r0, r1, r2, r3, q = R[i]
        x[i] = x0 = (q - r1 * x1 - r2 * x2 - r3 * x3) / r0
        x1, x2, x3 = x0, x1, x2
    return np.array(x)


def whittaker(s, z, wavelength, robust=.2):
    """Heights smoothed by a penalty on their third difference: a wave of `wavelength` m is halved, shorter ones go,
    longer ones stay. A straight grade and a constant vertical curve are left as they are: grades and
    curves are what a track is built of (#358). A point further than `robust` m from the curve stops pulling it (Tukey).
    The same bits on every machine (_smoothest)."""
    z = np.asarray(z, dtype=float)
    if len(z) <= 4:
        return z.copy()
    C, d = _thirds(s, z)
    k = wavelength / (2 * math.pi)
    k = k * k * k
    C, d = [k * c for c in C], k * d
    w, f = np.ones(len(z)), z
    for _ in range(5):
        r = -_smoothest(np.sqrt(w), C, d)    # (solved for the step from z, not for heights of 200 m and more)
        f = z - r
        nw = np.where(np.abs(r) < robust, _sq(1 - _sq(r / robust)), 1e-3)
        if np.max(np.abs(nw - w)) < .02:
            break
        w = nw
    return f


def implied_radii(s, z):
    """The radius each inner point's change of grade implies (inf on a straight grade)."""
    return [1/abs(c) if c else math.inf for c in curvature(s,z)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--check',action='store_true',help="the review queue's profiles: tightest radius before / after")
    ap.add_argument('--calibrate',action='store_true',help='fit the archive along DI paths and compare with numeric DI')
    ap.add_argument('--steps',action='store_true',help='steps of the selected heights by cause; exit 1 on unexplained ones over 1 m')
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if not (args.check or args.calibrate or args.steps):
        ap.error('choose --check, --calibrate or --steps')
    if args.check:
        sys.exit(check())
    if args.steps:
        sys.exit(steps())
    calibrate()


def review_profiles():
    """(decision, place, span id, s, z) of every imported review profile: its samples, or its archive points."""
    sys.path.insert(0,str(ROOT/'tools'))
    import track_span_evidence as t
    from shapely.geometry import LineString, Point
    truth = json.loads((ROOT/'data/truth.json').read_text(encoding='utf-8'))
    queue = json.loads((ROOT/'reports/review/track-heights.json').read_text(encoding='utf-8'))
    result = t.from_reviews(t.truth_answers(truth),queue,'data/truth.json')
    spans = {(f['id'],tuple(map(tuple,s['approval_profile']['xy']))):s for f in t.hydrate_findings(queue)['findings'] for s in f['spans']}
    place = {a['decision']:a['place'] for a in truth['trackHeights']['reviewAnswers']}
    for e in result['span_reviews']:
        d = e['id'][len('review-'):]
        for p in e['profiles']:
            span = spans[(d,tuple(map(tuple,p['xy'])))]
            if p['rule']['type']=='samples':
                pts = p['rule']['samples']
            else:
                line = LineString(p['xy'])
                pts = [[line.project(Point(q['xy'])),z] for q,(_,z) in t._series(span)[1] if q['inside']]
            pts = [a for i,a in enumerate(pts) if i==0 or a[0]-pts[i-1][0] >= 1]  # (points under 1 m apart: one)
            if len(pts) >= 3:
                yield d,place.get(d,d),span['id'],[a[0] for a in pts],[a[1] for a in pts]


BIN, JOIN, TURN = 5.0, .3, 15  # m per calibration bin; DI path ends this close and this many degrees apart chain


def chains(paths):
    """DI paths joined end to end into tracks: at a shared end, the pair that continues straightest (within
    15 degrees) is joined; a switch's diverging path starts a chain of its own. [[(path id, reversed), ...]]
    Ends are grouped by a rounded JOIN grid; two ends the grid left unpaired that lie within JOIN across a cell boundary
    and go on straight are joined too. (With the grid alone 614 such joints, 1 cm apart, were two chains, each solved with
    its own grade up to the joint: +2.5 % into -0.85 % at Malostranské náměstí, -4.2 into -1.2 % at Trojská, #358. Grouping
    every end by distance instead re-paired the three ends of the Malovanka switch, 13 cm apart, and moved its through track.)"""
    ends = {}
    def key(p):
        return (round(p[0]/JOIN),round(p[1]/JOIN))
    def heading(xy, at_start):
        a, b = (xy[0],xy[min(2,len(xy)-1)]) if at_start else (xy[-1],xy[max(-3,-len(xy))])
        return math.atan2(b[1]-a[1],b[0]-a[0])  # (pointing into the path)
    for pid,xy in paths.items():
        if len(xy) < 2:
            continue
        ends.setdefault(key(xy[0]),[]).append((pid,0,heading(xy,True),xy[0]))
        ends.setdefault(key(xy[-1]),[]).append((pid,1,heading(xy,False),xy[-1]))
    # (to a nanoradian: where a switch's two paths leave together both turn alike, and atan2's last bit said which goes on, #1618)
    turn = lambda a, b: round(abs(abs((a[2]-b[2]+math.pi)%(2*math.pi)-math.pi)-math.pi),9)
    link = {}
    def pair(group):
        pairs = sorted((turn(a,b),i,j) for i,a in enumerate(group) for j,b in enumerate(group) if i < j and a[0] != b[0])
        used = set()
        for dev,i,j in pairs:
            if dev > math.radians(TURN) or i in used or j in used:
                continue
            used |= {i,j}
            a, b = group[i], group[j]
            link[(a[0],a[1])] = (b[0],b[1])
            link[(b[0],b[1])] = (a[0],a[1])
    for group in ends.values():
        pair(group)
    # (the ends left over, against the left-over ends of the neighbouring cells)
    left = {k: [e for e in g if (e[0],e[1]) not in link] for k, g in ends.items()}
    for (cx,cy), g in left.items():
        for e in g:
            if (e[0],e[1]) in link:
                continue
            near = [o for dx in (-1,0,1) for dy in (-1,0,1) if (dx,dy) != (0,0) for o in left.get((cx+dx,cy+dy),())
                    if (o[0],o[1]) not in link and o[0] != e[0] and math.dist(e[3][:2],o[3][:2]) <= JOIN]
            if near:
                pair([e, min(near, key=lambda o: turn(e,o))])
    seen, out = set(), []
    for pid in paths:
        if pid in seen or len(paths[pid]) < 2:
            continue
        # walk back to a chain's start, then forward
        cur, end = pid, 0
        for _ in range(len(paths)):
            nxt = link.get((cur,end))
            if not nxt or nxt[0] == pid:
                break
            cur, end = nxt[0], 1-nxt[1]
        chain, cur, rev = [], cur, end == 1
        while cur not in seen:
            seen.add(cur)
            chain.append((cur,rev))
            nxt = link.get((cur,0 if rev else 1))
            if not nxt:
                break
            cur, rev = nxt[0], nxt[1] == 1
        out.append(chain)
    return out


def calibrate(path=ROOT/'reports/track-heights.json', out=ROOT/'reports/track-profile-calibration.json'):
    """Smooth the archive alone along every chain of DI paths and compare the raw and the smoothed heights with
    numeric DI and, on paved track (rails flush with the surface), with the 2023 lidar: does the rule move the
    archive towards the independent surface where it acts?"""
    from shapely.geometry import LineString, Point
    from geo import Frame
    from ipr_dtm import IprDtm
    print(f'reading {path.name}', flush=True)
    staged = json.loads(path.read_text(encoding='utf-8'))
    paths = {g['id']:[tuple(p) for p in g['xy']] for g in staged['geometry'] if g['dataset']=='di'}
    lines = {pid:LineString(xy) for pid,xy in paths.items() if len(xy) >= 2}
    skip = {'structure_hint','structure_unverified','tunnel_unverified','known_archive_disagreement',
            'ambiguous_archive_match','di_archive_height_disagreement'}
    per = {}
    for h in staged['height_samples']:
        if h['di_id'] not in lines or skip & set(h.get('review_flags',[])):
            continue
        arch = [c for c in h.get('candidates',[]) if c['dataset']=='archive' and isinstance(c.get('z'),(int,float))]
        di = h.get('raw_di_z')
        if not arch and not isinstance(di,(int,float)):
            continue
        per.setdefault(h['di_id'],[]).append((lines[h['di_id']].project(Point(h['xy'])),
                                              arch[0]['z'] if arch else None,arch[0]['id'] if arch else None,
                                              di if isinstance(di,(int,float)) else None,h['xy'],
                                              (h.get('construction') or {}).get('kind')=='paved'))
    del staged
    r, F, ipr = radii(), Frame(), IprDtm()
    stats = {'chains':0}
    rows, where = [], []
    for chain in chains(paths):
        offset, pts = 0.0, []
        for pid,rev in chain:
            L = lines.get(pid)
            if L is None:
                continue
            for s,*rest in per.get(pid,[]):
                pts.append((offset+(L.length-s if rev else s),*rest))
            offset += L.length
        bins = {}
        for s,*rest in pts:
            bins.setdefault(int(s//BIN),[]).append(rest)
        series = []
        for b in sorted(bins):
            v = bins[b]
            med = lambda xs: sorted(xs)[len(xs)//2] if xs else None
            xy = v[len(v)//2][3]
            series.append(((b+.5)*BIN,med([x[0] for x in v if x[0] is not None]),med([x[2] for x in v if x[2] is not None]),
                           {x[1] for x in v if x[1] is not None},xy,all(x[4] for x in v)))
        run = []  # (runs of bins with the archive, cut at a gap over 10 m)
        for item in series+[None]:
            if item and item[1] is not None and (not run or item[0]-run[-1][0] <= 2*BIN+1e-6):
                run.append(item); continue
            if len(run) >= 5:
                s = [x[0] for x in run]; a = [x[1] for x in run]
                res = vertical_profile(s,a,r['street'])
                fit = res['z']
                stats['steps'] = stats.get('steps',0)+len(res['steps'])
                stats['runs_with_steps'] = stats.get('runs_with_steps',0)+bool(res['steps'])
                if res['steps']:
                    big = max(res['steps'],key=lambda m:abs(m['to']-m['from']))
                    at = next(x for x in run if abs(x[0]-big['s']) < 1e-6)
                    where.append({'xy':[round(v,1) for v in at[4]],'points':len(res['steps']),'largest_m':round(big['to']-big['from'],2),
                                  'di_chain':chain[0][0]})
                raw_r = [math.inf]+implied_radii(s,a)+[math.inf]
                paved = [i for i,x in enumerate(run) if x[5]]
                lidar = dict(zip(paved,ipr.sample([run[i][4][0]+F.E0 for i in paved],[run[i][4][1]+F.N0 for i in paved]).tolist())) if paved else {}
                for i,(si,ai,di,ids,xy,pv) in enumerate(run):
                    joint = i > 0 and not (ids & run[i-1][3]) or i < len(run)-1 and not (ids & run[i+1][3])
                    lz = lidar.get(i)
                    lid_r = math.inf
                    if 0 < i < len(run)-1 and all(lidar.get(j) is not None for j in (i-1,i,i+1)):
                        lid_r = implied_radii([run[j][0] for j in (i-1,i,i+1)],[lidar[j] for j in (i-1,i,i+1)])[0]
                    rows.append((ai,fit[i],di,raw_r[i] < r['street'],joint,lz if lz is not None and 100 < lz < 500 else None,
                                 lid_r,bool(res['steps'])))
                stats['chains'] += 1
            run = [item] if item and item[1] is not None else []
    stats['bins'] = len(rows)
    def dist(v):
        v = sorted(v)
        return {'n':len(v),**({k:round(v[min(len(v)-1,int(q*len(v)))],3) for k,q in (('p50',.5),('p90',.9),('p99',.99))} if v else {})}
    def compare(sel, k):
        both = [x for x in sel if x[k] is not None]
        return {'raw':dist([abs(x[0]-x[k]) for x in both]),'smoothed':dist([abs(x[1]-x[k]) for x in both]),
                'closer':round(sum(abs(x[1]-x[k]) < abs(x[0]-x[k])-.005 for x in both)/max(1,len(both)),3),
                'further':round(sum(abs(x[1]-x[k]) > abs(x[0]-x[k])+.005 for x in both)/max(1,len(both)),3)}
    groups = {'all':lambda x:True,'smoothed (raw radius < street radius)':lambda x:x[3],
              'smoothed at a record joint':lambda x:x[3] and x[4],'smoothed inside a record':lambda x:x[3] and not x[4],
              'moved over 0.05 m':lambda x:abs(x[1]-x[0]) > .05,
              'smoothed, runs without a step':lambda x:x[3] and not x[7]}
    lidar_rows = [x for x in rows if x[5] is not None and x[6] != math.inf]
    stats['paved_bins_with_lidar_radius'] = len(lidar_rows)
    stats['share_breaking_radius'] = {'archive':round(sum(x[3] for x in lidar_rows)/max(1,len(lidar_rows)),3),
                                      'lidar':round(sum(x[6] < r['street'] for x in lidar_rows)/max(1,len(lidar_rows)),3),
                                      'both':round(sum(x[3] and x[6] < r['street'] for x in lidar_rows)/max(1,len(lidar_rows)),3)}
    where.sort(key=lambda w:-abs(w['largest_m']))
    for w in where:
        w['lat'],w['lon'] = [round(float(v),6) for v in F.ll(*w['xy'])]
    report = {'bin_m':BIN,'radius_m':r['street'],**stats,'steps_at':where,'groups':{}}
    for name,keep in groups.items():
        sel = [x for x in rows if keep(x)]
        report['groups'][name] = {'bins':len(sel),'moved_m':dist([abs(x[1]-x[0]) for x in sel]),
                                  'vs_di':compare(sel,2),'vs_lidar_paved':compare(sel,5)}
    out.write_text(json.dumps(report,indent=1),encoding='utf-8')
    print({k:v for k,v in report.items() if k not in ('groups','steps_at')})
    for w in where[:12]:
        print('  step', w)
    for name,g in report['groups'].items():
        print(f"{name}: {g['bins']} bins, moved {g['moved_m']}")
        for k in ('vs_di','vs_lidar_paved'):
            c = g[k]
            print(f"  {k}: raw {c['raw']} -> smoothed {c['smoothed']}; closer {c['closer']}, further {c['further']}")


HELD_GAP = 60  # m: a held stretch up to this long is bridged by the curve from both sides (#184); a longer one cuts
BIG = 1.0  # m: a step this large needs its cause decided (#190)
STRUCTURE = {'structure_hint','structure_unverified','tunnel_unverified'}


def cause(points, misses, structure=False):
    """Why the curve misses these selected heights: 'structure' (next to a held structure the curve bridges: its
    deck level is the structure review's), 'di' (numeric DI, used as supplied), 'dip' (every point below the
    curve: the archive on the ground under a deck no source maps, which #184's rule bridges with a curve from both
    sides), 'survey', 'terrain' (the 2023 terrain has the same shape: no source disagrees, a question for review),
    'archive' (the archive departs from the terrain, by less than the import's hold threshold)."""
    if structure:
        return 'structure'
    src = [p['src'] for p in points]
    if all(s == 'di' for s in src):
        return 'di'
    if all(m < 0 for m in misses):
        return 'dip'
    if any(s in ('survey','deck') for s in src):
        return 'survey'
    off = sorted(abs(p['z']-p['terrain']) for p in points if p['terrain'] is not None)
    if off and off[len(off)//2] <= .5:
        return 'terrain'
    return 'archive'


def _held_runs(series):
    """Runs of bins no more than 10 m apart that start and end with a selected height; a held stretch over
    HELD_GAP cuts the run, a shorter one stays in it at weight 0."""
    runs, run = [], []
    for x in series:
        if run and x['s']-run[-1]['s'] > 2*BIN+1e-6:
            runs.append(run); run = []
        run.append(x)
        held = 0
        while held < len(run) and run[-1-held]['w'] == 0:
            held += 1
        if held and run[-1]['s']-run[-held]['s'] > HELD_GAP:
            runs.append(run[:-held]); run = []
    runs.append(run)
    for run in runs:
        while run and run[-1]['w'] == 0:
            run.pop()
        while run and run[0]['w'] == 0:
            run.pop(0)
    return [run for run in runs if len(run) >= 5]


def steps(path=ROOT/'reports/track-heights.json', out=ROOT/'reports/track-profile-steps.json'):
    """The import's selected heights along every chain of DI paths, held ones bridged by the curve at weight 0:
    where it cannot follow within 0.3 m, a step, counted by cause (#190). Fails on a step over 1 m that no rule
    explains: numeric DI is used as supplied, anything else that large is a question."""
    from shapely.geometry import LineString, Point
    from geo import Frame
    print(f'reading {path.name}', flush=True)
    staged = json.loads(path.read_text(encoding='utf-8'))
    paths = {g['id']:[tuple(p) for p in g['xy']] for g in staged['geometry'] if g['dataset']=='di'}
    lines = {pid:LineString(xy) for pid,xy in paths.items() if len(xy) >= 2}
    per = {}
    for h in staged['height_samples']:
        if h['di_id'] not in lines:
            continue
        ok = h['status']=='selected' and isinstance(h.get('z'),(int,float))
        per.setdefault(h['di_id'],[]).append((lines[h['di_id']].project(Point(h['xy'])),{
            'z':h['z'] if ok else None,'src':(h.get('height_source') or {}).get('dataset') if ok else None,
            'terrain':h.get('terrain_z'),'xy':h['xy'],'flags':h.get('review_flags',[])}))
    del staged
    r, F = radii(), Frame()
    med = lambda xs: sorted(xs)[len(xs)//2]
    found, stats = [], {'runs':0,'bins':0,'bridged_bins':0}
    for chain in chains(paths):
        offset, bins = 0.0, {}
        for pid,rev in chain:
            L = lines.get(pid)
            if L is None:
                continue
            for s,p in per.get(pid,[]):
                bins.setdefault(int((offset+(L.length-s if rev else s))//BIN),[]).append(p)
            offset += L.length
        series = []
        for b in sorted(bins):
            v = bins[b]
            sel = [p for p in v if p['z'] is not None]
            p = (sel or v)[len(sel or v)//2]
            series.append({'s':(b+.5)*BIN,'z':med([q['z'] for q in sel]) if sel else None,'w':1.0 if sel else 0.0,
                           'src':p['src'],'terrain':p['terrain'],'xy':p['xy'],'flags':p['flags']})
        for run in _held_runs(series):
            last = None
            for x in run:  # (a held bin's height does not pull the curve: any finite value)
                last = x['z'] if x['z'] is not None else last
                x['zf'] = last
            res = vertical_profile([x['s'] for x in run],[x['zf'] for x in run],r['street'],weight=[x['w'] for x in run])
            stats['runs'] += 1
            stats['bins'] += len(run)
            stats['bridged_bins'] += sum(x['w'] == 0 for x in run)
            groups = []
            for i,x in enumerate(run):
                if x['w'] and abs(res['z'][i]-x['z']) > STEP:
                    if groups and x['s']-run[groups[-1][-1]]['s'] <= 20:
                        groups[-1].append(i)
                    else:
                        groups.append([i])
            for g in groups:
                pts = [run[i] for i in g]
                near = [x for x in run if x['w'] == 0 and min(abs(x['s']-p['s']) for p in pts) <= 20]
                big = max(g,key=lambda i:abs(res['z'][i]-run[i]['z']))
                lat, lon = F.ll(*run[big]['xy'])
                t = run[big]['terrain']
                found.append({'cause':cause(pts,[run[i]['z']-res['z'][i] for i in g],
                                            any(STRUCTURE & set(x['flags']) for x in near)),'largest_m':round(run[big]['z']-res['z'][big],2),'points':len(g),
                              'lat':round(float(lat),5),'lon':round(float(lon),5),'di_chain':chain[0][0],
                              'height_minus_terrain_m':None if t is None else round(run[big]['z']-t,2),
                              'flags':sorted({f for p in pts for f in p['flags']})})
    found.sort(key=lambda f:-abs(f['largest_m']))
    by = {}
    for f in found:
        c = by.setdefault(f['cause'],{'runs':0,'points':0,'over_1m':0})
        c['runs'] += 1
        c['points'] += f['points']
        c['over_1m'] += abs(f['largest_m']) > BIG
    bad = [f for f in found if abs(f['largest_m']) > BIG and f['cause'] not in ('di','dip','structure')]
    out.write_text(json.dumps({'radius_m':r['street'],'held_gap_m':HELD_GAP,**stats,'by_cause':by,'steps':found},
                              indent=1),encoding='utf-8')
    print(stats)
    for k,c in sorted(by.items()):
        print(f'{k}: {c}')
    for f in bad:
        print(f"  {f['cause']} {f['largest_m']:+.2f} m, {f['points']} points at {f['lat']}, {f['lon']}"
              f" (height - terrain {f['height_minus_terrain_m']}) {[x for x in f['flags'] if x != 'track_style_defaulted_panels']}")
    print(f'{len(bad)} steps over {BIG:g} m without a rule to explain them')
    return 1 if bad else 0


def check():
    """Every review profile smoothed to the street radius: the tightest radius before and after, worst first.
    Exit 1 if any is left tighter than the radius (the check failing)."""
    r = radii()['street']
    rows = []
    for d,place,span,s,z in review_profiles():
        out = vertical_profile(s,z,r)
        before = min(implied_radii(s,z),default=math.inf)
        rows.append((before,out['min_radius'],max((abs(a-b) for a,b in zip(out['z'],z)),default=0),place,span,len(out['moved'])))
    rows.sort()
    print(f'{len(rows)} profiles smoothed to R >= {r} m; tightest radius before -> after, largest move:')
    for b,a,mv,place,span,n in rows[:15]:
        print(f'  {b:8.0f} -> {a:8.0f} m  {mv:5.2f} m ({n} points)  {place}  {span}')
    bad = [x for x in rows if x[1]*TOL < r]
    print(f'{sum(1 for x in rows if x[0] < r)} profiles broke the radius before, {len(bad)} after')
    return 1 if bad else 0


if __name__=='__main__':
    main()
