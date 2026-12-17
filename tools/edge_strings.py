# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tracks as the strings that govern its streets (#715 step 4, stage C): what tools/street_profile.py
`_track_centre` reads of a line's route and its opposite track, for every edge of the graph, each stretch of track once.

    python -P -E tools/edge_strings.py                 # the strings' count and lengths, the pairs' and the lone track's
    python -P -E tools/edge_strings.py --check         # against each built line's own centre (street_profile._track_centre)

A line's street surface starts from its tracks: the centre between the route and the opposite track, at their surface
level, tilted as the two tops of rail lie (street_profile.track_streets). A line has one route for it. The city has
edges, so:
- **strings** (`strings`): the edges put end to end, each in one string, from the longest edge on (the way it is
  drawn) by the straightest pass to an edge not yet taken (tools/track_paths.py `_on`'s rule). A line's centre runs on
  through its switches; an edge's would end at each, and a street string under 10 m is none
  (street_profile.track_streets);
- **the track beside** (tools/edge_cross_level.py `beside`, `opposite`: another track ACROSS_MIN-ACROSS_MAX m off and
  parallel, the one that goes on where several are), with its own top of rail and its own style's lift: a pair's
  surface is the mean of its two tracks' (a line takes its route's lift for both, so the two differ by half a lift
  where one track's grass starts some metres before the other's);
- **each pair once** (`Strings.runs`): two tracks side by side each read the other, and their centres are one line.
  The first reading keeps it; a later sample whose centre lies within SAME m of one kept is left out (not turned into
  a lone track: that would be a second surface 1.5 m beside the first). The later one is often the same string's: a
  string runs out, round a terminal loop and back beside itself.

Nothing is written: a build asks for the tracks near a box (`Strings.near`), and the strings reaching it are worked
out then, each once a process (the whole city's 347 km take 30 s: 163 km of pairs, 21 km of track alone).
"""
import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import track_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 1.0    # m between a string's samples (tools/street_profile.py STEP)
SAME = 0.8    # m: a pair's centre this near one already kept is the same line (samples 1 m apart, staggered by half)
PAIR = (1.5, 6.0)   # m between two tracks whose centre is one string (street_profile._track_centre)
OWN = 5       # samples: a string's own samples this near along it are its neighbours, not a second reading
MARGIN = 20.0  # m round a box: the strings a build of it reads (street_profile REACH 15 m across)


def strings(T):
    """The graph's edges as strings [[(edge, dir)]], each edge in one; dir 1: the edge from its a to its b."""
    taken, out = set(), []
    for e in sorted(range(len(T.pts)), key=lambda e: (-T.length[e], e)):
        if e in taken:
            continue
        taken.add(e)
        seq = [(e, 1)]
        for end in (1, 0):
            x, k = e, end
            while True:
                hx, hy = T._out(x, k)
                best = None
                for e2, k2 in T.next.get((x, k), ()):
                    if e2 in taken:
                        continue
                    ix, iy = T._out(e2, k2)       # (leaving e2 by k2 is the reverse of entering it there)
                    turn = -(hx * ix + hy * iy)   # 1: straight on
                    if best is None or turn > best[0]:
                        best = (turn, e2, k2)
                if best is None:
                    break
                _, x, k2 = best
                taken.add(x)
                k = 1 - k2
                d = 1 if k2 == 0 else -1          # (as walked away from the first edge)
                if end:
                    seq.append((x, d))
                else:
                    seq.insert(0, (x, -d))
        out.append(seq)
    return out


class Strings:
    """The city's strings and, on demand, their centres. `g` the graph; `z` its heights (mm per `step` m from each
    edge's first node, data/city.heights.json); `lift` data/city.styles.json's ({step, unit, v}) or None."""

    def __init__(self, g, z, step, lift=None):
        self.T = track_paths.Tracks(g, [0] * len(g["edges"]["a"]))
        self.z, self.step, self.lift = z, step, lift
        self.seqs = strings(self.T)
        self.of = {e: k for k, seq in enumerate(self.seqs) for e, _ in seq}
        self._raw, self._all = {}, None
        self.sample_dir = None   # optional directory private to one city street build

    @classmethod
    def load(cls, root=ROOT):
        def read(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        g, h, st = read("city.graph.json"), read("city.heights.json"), read("city.styles.json")
        for name, d in (("city.heights.json", h), ("city.styles.json", st)):
            if d["graph"] != g["build"]:
                sys.exit(f"data/{name} is of graph {d['graph']}, the graph is {g['build']}: build it first")
        return cls(g, h["z"], h["step"], st.get("lift"))

    def height(self, e, t):
        """Edge e's top of rail t m from its first node, or None (tools/edge_cross_level.py City.height)."""
        z = self.z[e]
        f = min(max(t / self.step, 0.0), len(z) - 1.000001)
        i = int(f)
        a, b = z[i], z[min(i + 1, len(z) - 1)]
        return None if a is None or b is None else (a + (b - a) * (f - i)) / 1000

    def _lift(self, e, t):
        v = self.lift["v"][e] if self.lift else None
        if not v:
            return 0.0
        f = min(max(t / self.lift["step"], 0.0), len(v) - 1.0)
        i = min(int(f), max(0, len(v) - 2))
        j = min(i + 1, len(v) - 1)
        a, b = v[i], v[j]
        if a is None or b is None:
            return 0.0
        return (a + (b - a) * (f - i)) * self.lift["unit"]

    def raw(self, k):
        """String k every STEP m: (p, t, top of rail, lift, the offset of the track beside it (left > 0, NaN: none),
        that track's top of rail)."""
        if k in self._raw:
            return self._raw[k]
        # A long string can reach many squares, including squares handed to replacement workers.
        # Only the samples are independent of the square. runs() still decides which pairs to keep.
        if self.sample_dir:
            path = os.path.join(self.sample_dir, f"{k}.npz")
            if os.path.isfile(path):
                with np.load(path) as data:
                    self._raw[k] = tuple(data.values())
                return self._raw[k]
        from edge_cross_level import beside_many, chords, opposite
        T, seq = self.T, self.seqs[k]
        n = int(sum(T.length[e] for e, _ in seq) / STEP) + 1
        p, t, zr, lf, cands = np.zeros((n, 2)), np.zeros((n, 2)), np.full(n, np.nan), np.zeros(n), []
        i, s0 = 0, 0.0
        for e, d in seq:
            line, length = T.lines[e], T.length[e]
            end = min(n, math.floor((s0 + length + 1e-9) / STEP) + 1)
            u = np.clip(np.arange(i, end) * STEP - s0, 0.0, length)
            ts = u if d > 0 else length - u
            points, vectors = chords(line, ts, length, 0.5)
            stations = []
            for at, (x, y), (dx, dy) in zip(ts.tolist(), points.tolist(), vectors.tolist()):
                m = math.hypot(dx, dy) or 1e-9
                ux, uy = d * dx / m, d * dy / m
                p[i], t[i] = (x, y), (ux, uy)
                z = self.height(e, at)
                zr[i] = np.nan if z is None else z
                lf[i] = self._lift(e, at)
                stations.append((x, y, ux, uy))
                i += 1
            cands.extend(beside_many(self, {e}, stations))
            s0 += length
        off, zb = opposite(cands)
        off += [None] * (n - len(off))
        zb += [None] * (n - len(zb))
        self._raw[k] = (p, t, zr, lf, np.array([np.nan if v is None else v for v in off], float),
                        np.array([np.nan if v is None else v for v in zb], float))
        if self.sample_dir and not os.path.isfile(path):
            from atomic import replacing
            # Two workers may finish the same string together. Publish only complete arrays.
            try:
                with replacing(path, "wb") as f:
                    np.savez(f, *self._raw[k])
            except PermissionError:   # Windows: another worker already opened the winner's file
                if not os.path.isfile(path):
                    raise
        return self._raw[k]

    def runs(self, ks):
        """The strings `ks` (in their order) as street_profile._track_centre gives a line: {k: [(s, c, t, zc, g, half)]},
        each pair kept by its first reading among them. Whether a sample is kept depends on the strings near it only:
        the strings round a box give the same there as the whole city's do (`near`)."""
        from scipy.spatial import cKDTree
        grid, out, ks = {}, {}, sorted(ks)
        if not ks:
            return out
        # (every track's lift where it runs: a pair's surface is the mean of its two tracks', whichever reads it)
        lifts = np.concatenate([self.raw(j)[3] for j in ks])
        tree = cKDTree(np.concatenate([self.raw(j)[0] for j in ks]))
        for j in ks:
            p, t, zr, lf, off, zb = self.raw(j)
            n = np.column_stack([-t[:, 1], t[:, 0]])
            two = np.isfinite(zb) & np.isfinite(off) & (np.abs(off) > PAIR[0]) & (np.abs(off) < PAIR[1])
            half = np.where(two, off / 2, 0.0)
            c = p + n * half[:, None]
            lb = lf.copy()
            if two.any():
                d, i = tree.query(p[two] + n[two] * off[two, None], distance_upper_bound=1.0)
                lb[two] = np.where(np.isfinite(d), lifts[np.minimum(i, len(lifts) - 1)], lf[two])
            zc = np.where(two, (zr - lf + zb - lb) / 2, zr - lf)
            with np.errstate(invalid="ignore", divide="ignore"):
                g = np.where(two, (zb - zr) / np.where(two, off, 1.0), np.nan)   # (rise per metre towards +n)
            keep = np.ones(len(p), bool)
            for i in np.flatnonzero(two):
                x, y = c[i]
                cx, cy = int(math.floor(x)), int(math.floor(y))
                # (a string's own samples next to this one are not another reading; its way back through a loop is)
                if any((x - a) ** 2 + (y - b) ** 2 <= SAME ** 2 and (k2 != j or abs(i2 - i) > OWN)
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1) for a, b, k2, i2 in grid.get((cx + dx, cy + dy), ())):
                    keep[i] = False
                else:
                    grid.setdefault((cx, cy), []).append((x, y, j, int(i)))
            s = np.arange(len(p)) * STEP
            out[j], i = [], 0
            while i < len(p):
                if not keep[i]:
                    i += 1
                    continue
                j2 = i
                while j2 < len(p) and keep[j2]:
                    j2 += 1
                out[j].append((s[i:j2], c[i:j2], t[i:j2], zc[i:j2], g[i:j2], half[i:j2]))
                i = j2
        return out

    def centre(self, k):
        """String k's runs, of the whole city's (`runs` of every string, worked out once)."""
        if self._all is None:
            self._all = self.runs(range(len(self.seqs)))
        return self._all[k]

    def near(self, box, margin=MARGIN):
        """The strings reaching within `margin` of box ((x0, y0), (x1, y1)) as one (s, c, t, zc, g, half), a sample of
        no height before each run. Only those strings are worked out, whole (a string's samples take seconds once)."""
        import shapely
        hit = self.T.tree.query(shapely.box(box[0][0] - margin, box[0][1] - margin, box[1][0] + margin, box[1][1] + margin),
                                predicate="intersects")
        parts = [[], [], [], [], [], []]
        at = 0.0
        for k, runs in self.runs({self.of[int(e)] for e in hit}).items():
            for run in runs:
                along = run[0] - run[0][0] + at + STEP
                gap = (np.array([at]), run[1][:1], run[2][:1], np.array([np.nan]), np.array([np.nan]), np.array([0.0]))
                for col, a, b in zip(parts, gap, (along,) + run[1:]):
                    col.append(a)
                    col.append(b)
                at = float(along[-1]) + STEP
        if not parts[0]:
            return (np.zeros(0), np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0), np.zeros(0), np.zeros(0))
        return tuple(np.concatenate(col) for col in parts)


def summary(S):
    """{strings, km, pairs km (the centres kept), lone km, left out km (the pairs' second reading), short km (runs under
    10 m, which make no street string)}."""
    out = {"strings": len(S.seqs), "km": 0.0, "pairs km": 0.0, "lone km": 0.0, "left out km": 0.0, "short km": 0.0}
    for k in range(len(S.seqs)):
        n = len(S.raw(k)[0])
        kept = 0
        for s, _, _, _, _, half in S.centre(k):
            kept += len(s)
            two = np.abs(half) > 0
            out["pairs km"] += float(two.sum()) * STEP / 1000
            out["lone km"] += float((~two).sum()) * STEP / 1000
            if len(s) < 10:
                out["short km"] += len(s) * STEP / 1000
        out["km"] += n * STEP / 1000
        out["left out km"] += (n - kept) * STEP / 1000
    return {k: round(v, 2) if isinstance(v, float) else v for k, v in out.items()}


def _along(c2, v, q, j):
    """Values v of string samples c2 read at points q, between each one's nearest sample j and the neighbour q lies
    towards (the samples lie STEP apart: on a 6 % grade the nearest one is up to 3 cm off)."""
    out = v[j].copy()
    for dj in (-1, 1):
        k = np.clip(j + dj, 0, len(c2) - 1)
        seg = c2[k] - c2[j]
        m = (seg ** 2).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            u = ((q - c2[j]) * seg).sum(1) / m
        ok = (m > 0) & (m < (1.5 * STEP) ** 2) & (u > 0) & (u <= 1) & np.isfinite(v[k])
        out[ok] = v[j][ok] + (v[k][ok] - v[j][ok]) * u[ok]
    return out


def compare(S, line):
    """A built line's own centre (street_profile._track_centre) against the strings', per sample of the line's with a
    height: {samples, pair (the line's pairs), pair found (a string's pair centre within 1 m), lone, lone found, lone in
    a pair (the line reads its track alone where the city has one beside it), dz (m, sorted: the found ones' height
    less the line's), dtilt (per metre, sorted: the pairs')}."""
    import street_profile
    from scipy.spatial import cKDTree
    s, c, t, zc, g, half = street_profile._track_centre(line)
    ok = np.isfinite(zc)
    c, t, zc, g, two = c[ok], t[ok], zc[ok], g[ok], np.abs(half[ok]) > 0
    box = [(float(c[:, 0].min()), float(c[:, 1].min())), (float(c[:, 0].max()), float(c[:, 1].max()))]
    _, c2, t2, z2, g2, h2 = S.near(box)
    has = np.isfinite(z2)
    two2 = np.abs(h2) > 0
    out = {"samples": int(ok.sum()), "pair": int(two.sum()), "lone": int((~two).sum())}
    dz = []
    for name, mine, theirs in (("pair", two, has & two2), ("lone", ~two, has & ~two2)):
        idx = np.flatnonzero(theirs)
        if not len(idx) or not mine.any():
            out[name + " found"] = 0
            continue
        d, i = cKDTree(c2[idx]).query(c[mine], distance_upper_bound=1.0)
        hit = np.isfinite(d)
        j = idx[i[hit]]
        out[name + " found"] = int(hit.sum())
        dz.append(_along(c2, np.where(theirs, z2, np.nan), c[mine][hit], j) - zc[mine][hit])
        if name == "pair":
            # (the tilt towards the line's own +n: a string running the other way reads the other sign)
            same = (t[mine][hit] * t2[j]).sum(1) >= 0
            out["dtilt"] = np.sort(np.where(same, g2[j], -g2[j]) - g[mine][hit])
        else:
            # (a lone sample of the line's with no lone string at it: within half a pair's width of a pair's centre)
            idx2 = np.flatnonzero(has & two2)
            d2, _ = cKDTree(c2[idx2]).query(c[mine][~hit], distance_upper_bound=PAIR[1] / 2 + 0.5) if len(idx2) else (np.zeros(0), None)
            out["lone in a pair"] = int(np.isfinite(d2).sum())
    out["dz"] = np.sort(np.concatenate(dz)) if dz else np.zeros(0)
    out.setdefault("dtilt", np.zeros(0))
    out.setdefault("lone in a pair", 0)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="against each built line's own centre")
    a = ap.parse_args()
    S = Strings.load()
    if not a.check:
        print(json.dumps(summary(S)))
        return
    import glob
    import re
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")), key=lambda q: int(re.findall(r"line(\d+)", q)[-1])
                    if re.fullmatch(r"line\d+\.json", os.path.basename(q)) else 0):
        if not re.fullmatch(r"line\d+\.json", os.path.basename(p)):
            continue
        with open(p, encoding="utf-8") as f:
            line = json.load(f)
        r = compare(S, line)
        dz, dt = np.abs(r["dz"]), np.abs(r["dtilt"])

        def share(v, lim):
            return f"{100 * float((v <= lim).mean()):.1f} %" if len(v) else "-"
        print(f"line {line['line']}: {r['samples']} m of its centre: a pair {r['pair']} m, {r['pair found']} on a string's; "
              f"alone {r['lone']} m, {r['lone found']} on a string's, {r['lone in a pair']} one of a pair in the city; "
              f"height within 1 cm {share(dz, 0.01)}, 3 cm {share(dz, 0.03)}, most {float(dz.max()) if len(dz) else 0:.3f} m; "
              f"tilt within 0.2 % {share(dt, 0.002)}, 0.5 % {share(dt, 0.005)}")


if __name__ == "__main__":
    main()
