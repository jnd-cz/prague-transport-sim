# SPDX-License-Identifier: AGPL-3.0-or-later
"""A supplied track height that no track can have and the ground contradicts is not used (#1510).

    python -P -E tools/height_vertices.py           # the vertices of the pinned records it rejects, with their evidence
    python -P -E tools/height_vertices.py --json reports/height-vertices.json

The archive's track records are survey points ~10 m apart, typed or copied with a height each, and a few carry a wrong
digit: the rule finds 28 points among 54,191 of them and DI's 105,907, 18 within 6 cm of a whole number of metres off
(docs/knowledge.md, "A lone height a whole metre off"). DI's newer records copied some, three as a record's end with straight
lines to it: at Nádražní one point 1.00 m too high on each track made a hump 72 m long.

A vertex is rejected where all of this holds (`lone`):
- it stands LONE_OFF m or more off the straight line through the vertices either side of it (the next ones at least
  LONE_NEAR m away, past the record's end on the record that goes on, no more than LONE_SPAN m apart), and the bend
  through the three is tighter than the tightest vertical curve a track is built with (data/truth.json `vertical-radius-min`,
  500 m). So a ramp's, a bridge's or a portal's own vertices stay: their grades join in such curves;
- the lidar ground (2023) and the surface model (2026) both say so: each has the vertex LONE_OFF m or more off, the
  same way, once the two neighbours' own offset to it is taken off. On a deck or in a tunnel one of the two reads
  another level and the vertex is not judged by it alone;
- both neighbours lie within CALM m of both: the points either side are the ground's, so it is the one between that is
  wrong, not the reverse. Where they do not, the ground has changed since a flight and is no judge: a record of 2024 at
  the depot Hostivař, 0.5 m over the lidar of 2023 along its length.

What is used instead (`settled`): in the archive the line through the two neighbours, as between any two of its
vertices. DI's heights that hang on such a point (its own lone vertex, or one repeating the archive's: `hung`) are left
out as far as the record runs straight from it, and a repeated one's as far as they stand off the archive its way (`ramp`); the
staging then takes the archive there, else the curve bridges it.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dtmp_tracks import good_z  # noqa: E402

LONE_OFF = 0.5    # m off the line through its neighbours, and off each ground
LONE_NEAR = 1.0   # m: a neighbour nearer than this is the same point again (two records' ends, a doubled vertex)
LONE_SPAN = 60.0  # m between the two neighbours: past it the line between them says nothing (track_profile.HELD_GAP)
CALM = 0.45       # m: a neighbour's height off the lidar and off the surface model. The 33 vertices rejected at 0.6 have
                  # neighbours up to 0.40 m off, and three 0.51-0.59 m, all three in records newer than the lidar's flight.
                  # Beside a wrong vertex the next ones look wrong too, by half as much: they have it, off the ground, beside them
JOIN = 0.3        # m between two records' ends that go on into each other (the chains' own join)
STRAIGHT = 0.95   # cosine between them there
HANG_REACH = 100.0  # m round a rejected point the archive is read in for that
SAME_XY, SAME_Z = 0.3, 0.05  # m: a DI vertex this near a rejected one of the archive is the same measurement
RAMP = 0.02       # m: a DI vertex this near the straight line from a wrong one hangs on it
RAMP_OFF = 0.05   # m: and one further off the archive's settled height than this, the wrong one's way


def _ends(paths):
    """The records' ends by 1 m cell: (path index, its vertices from that end)."""
    out = defaultdict(list)
    for k, p in enumerate(paths):
        c = p['coords']
        if len(c) > 1:
            out[int(c[0][0] // 1), int(c[0][1] // 1)].append((k, c))
            out[int(c[-1][0] // 1), int(c[-1][1] // 1)].append((k, c[::-1]))
    return out


def _goes_on(ends, k, a, b):
    """The vertices of the record that goes on straightest from record k's end b, reached from a; b's own copy left out."""
    best = None
    gx, gy = int(b[0] // 1), int(b[1] // 1)
    la = math.dist(a[:2], b[:2])
    for i in (gx - 1, gx, gx + 1):
        for j in (gy - 1, gy, gy + 1):
            for k2, c in ends.get((i, j), ()):
                lb = math.dist(c[0][:2], c[1][:2])
                if k2 == k or math.dist(c[0][:2], b[:2]) > JOIN or not la or not lb:
                    continue
                cos = ((b[0] - a[0]) * (c[1][0] - c[0][0]) + (b[1] - a[1]) * (c[1][1] - c[0][1])) / (la * lb)
                if cos >= STRAIGHT and (best is None or cos > best[0]):
                    best = (cos, c[1:])
    return best[1] if best else []


def neighbour(paths, ends, k, i, step):
    """The next vertex with a height at least LONE_NEAR m from vertex i of record k, going `step` (1 or -1) along it and
    on over its end: (distance, vertex) or None."""
    c = paths[k]['coords']
    own = c[i + 1:] if step > 0 else c[:i][::-1]
    before = c[i - step] if 0 <= i - step < len(c) else None  # (for the direction, where i is the end itself)
    d, last = 0.0, c[i]
    for n, part in enumerate((own, None)):
        if n:
            back = own[-2] if len(own) > 1 else c[i] if own else before
            part = _goes_on(ends, k, back, last) if back is not None else []
        for v in part:
            d, last = d + math.dist(last[:2], v[:2]), v
            if d > LONE_SPAN:
                return None
            if d >= LONE_NEAR and good_z(v[2]):
                return d, v
    return None


def lone(paths, ground, surface, radius):
    """The vertices the rule rejects: [{path, vertex, id, xy, z, line, off, lidar, surface, gaps}], `off` the vertex over the
    line through its neighbours, `lidar` and `surface` how far off each has it. `ground` and `surface` give the heights at
    lists of x and y."""
    ends, found = _ends(paths), []
    for k, p in enumerate(paths):
        for i, v in enumerate(p['coords']):
            if not good_z(v[2]):
                continue
            a, b = (neighbour(paths, ends, k, i, step) for step in (-1, 1))
            if a is None or b is None or a[0] + b[0] > LONE_SPAN:
                continue
            line = a[1][2] + (b[1][2] - a[1][2]) * a[0] / (a[0] + b[0])
            off = v[2] - line
            if abs(off) >= LONE_OFF and a[0] * b[0] / (2 * abs(off)) < radius:
                found.append((k, i, v, a, b, line, off))
    pts = [q for _, _, v, a, b, _, _ in found for q in (v, a[1], b[1])]
    reads = [read([q[0] for q in pts], [q[1] for q in pts]) for read in (ground, surface)] if pts else []
    out = []
    for n, (k, i, v, a, b, line, off) in enumerate(found):
        apart = []
        for z in reads:
            at, na, nb = (q[2] - float(h) for q, h in zip(pts[3 * n:3 * n + 3], z[3 * n:3 * n + 3]))
            if at != at or not (abs(na) <= CALM and abs(nb) <= CALM):  # (no height there, or a neighbour off the ground)
                break
            apart.append(at - (na * b[0] + nb * a[0]) / (a[0] + b[0]))
        if len(apart) == 2 and all(d * off > 0 and abs(d) >= LONE_OFF for d in apart):
            out.append({'path': k, 'vertex': i, 'id': paths[k]['id'], 'xy': [v[0], v[1]], 'z': v[2], 'line': line, 'off': off,
                        'lidar': apart[0], 'surface': apart[1], 'gaps': [a[0], b[0]]})
    return out


def hung(paths, wrong):
    """DI's vertices that repeat a rejected one of the archive's: [(path index, vertex index, the archive's)]."""
    cell = defaultdict(list)
    for w in wrong:
        cell[int(w['xy'][0] // 1), int(w['xy'][1] // 1)].append(w)
    out = []
    for k, p in enumerate(paths):
        for i, v in enumerate(p['coords']):
            gx, gy = int(v[0] // 1), int(v[1] // 1)
            w = next((w for a in (gx - 1, gx, gx + 1) for b in (gy - 1, gy, gy + 1) for w in cell.get((a, b), ())
                      if good_z(v[2]) and math.dist(w['xy'], v[:2]) <= SAME_XY and abs(w['z'] - v[2]) <= SAME_Z), None)
            if w:
                out.append((k, i, w))
    return out


def ramp(coords, i, step, apart=lambda v: 0.0):
    """The vertices that hang on a wrong one, i, going `step`: as far as the record runs straight in height from it, the
    straight run's far end left out (it is a height of its own; the record's end too), and on while `apart(v)`, how far a
    vertex stands off the archive the wrong one's way, is over RAMP_OFF."""
    at, d = [], 0.0
    j = i + step
    while 0 <= j < len(coords) and good_z(coords[j][2]):
        d += math.dist(coords[j][:2], coords[j - step][:2])
        at.append((j, d))
        far = d and (coords[j][2] - coords[i][2]) / d
        if any(abs(coords[i][2] + far * e - coords[n][2]) > RAMP for n, e in at):
            at.pop()
            break
        j += step
    out = [n for n, _ in at[:-1]]
    j = out[-1] + step if out else i + step
    while 0 <= j < len(coords) and good_z(coords[j][2]) and apart(coords[j]) > RAMP_OFF:
        out.append(j)
        j += step
    return out


def _off_archive(archive, w):
    """How far a vertex stands off the archive's settled records round the rejected point w, w's way (0 off them)."""
    x, y = w['xy']
    near = [(a, b) for p in archive for a, b in zip(p['coords'], p['coords'][1:]) if good_z(a[2]) and good_z(b[2])
            and min(a[0], b[0]) - HANG_REACH < x < max(a[0], b[0]) + HANG_REACH
            and min(a[1], b[1]) - HANG_REACH < y < max(a[1], b[1]) + HANG_REACH]

    def apart(v):
        best = None
        for a, b in near:
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((v[0] - a[0]) * dx + (v[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
            d = math.dist(v[:2], (a[0] + t * dx, a[1] + t * dy))
            if d <= SAME_XY and (best is None or d < best[0]):
                best = (d, a[2] + t * (b[2] - a[2]))
        return math.copysign(1.0, w['off']) * (v[2] - best[1]) if best else 0.0
    return apart


def settled(di, archive, ground, surface, radius):
    """DI's and the archive's records without the heights the rule rejects, and the list of them. Records it does not touch
    are the same objects."""
    wrong = [dict(w, dataset='archive') for w in lone(archive, ground, surface, radius)]
    own = [dict(w, dataset='di') for w in lone(di, ground, surface, radius)]
    archive, di = list(archive), list(di)
    for w in wrong:
        c = list(archive[w['path']]['coords'])
        c[w['vertex']] = (*c[w['vertex']][:2], w['line'])
        archive[w['path']] = {**archive[w['path']], 'coords': c}
    seen = {(w['path'], w['vertex']) for w in own}
    copies = [(k, i, w) for k, i, w in hung(di, wrong) if (k, i) not in seen]
    own += [{**w, 'path': k, 'vertex': i, 'id': di[k]['id'], 'dataset': 'di', 'repeats': w['id']} for k, i, w in copies]
    gone = defaultdict(set)
    for w in own:
        c, more = di[w['path']]['coords'], [_off_archive(archive, w)] if 'repeats' in w else []
        at = {w['vertex'], *ramp(c, w['vertex'], -1, *more), *ramp(c, w['vertex'], 1, *more)}
        gone[w['path']] |= at
        w['heights'] = len(at)
    for k, at in gone.items():
        di[k] = {**di[k], 'coords': [(*v[:2], None) if i in at else v for i, v in enumerate(di[k]['coords'])]}
    return di, archive, [{k: v for k, v in w.items() if k not in ('path',)} for w in wrong + own]


def grounds():
    """The lidar ground and the surface model at our frame's points."""
    import numpy as np
    from geo import ORIGIN
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    read = lambda m: lambda xs, ys: m.sample(np.array(xs) + ORIGIN[0], np.array(ys) + ORIGIN[1])  # noqa: E731
    return read(IprDtm()), read(IprDsm())


def told(w):
    """A rejected vertex in one line."""
    return (f"{w['dataset']} {w['id']} at ({w['xy'][0]:.1f}, {w['xy'][1]:.1f}): {w['z']:.2f} m, {w['off']:+.2f} off its neighbours' "
            f"line ({w['gaps'][0]:.0f} and {w['gaps'][1]:.0f} m away), {w['lidar']:+.2f} off the lidar, {w['surface']:+.2f} off the surface model"
            + (f", repeats the archive's {w['repeats']}" if 'repeats' in w else '')
            + (f", {w['heights']} heights left out" if 'heights' in w else ''))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--json', type=Path)
    args = ap.parse_args()
    from dtmp_tracks import archive_data, di_data
    from track_profile import radii
    out = settled(di_data()[1], archive_data()[2], *grounds(), radii()['min'])[2]
    for w in sorted(out, key=lambda w: -abs(w['off'])):
        print(told(w))
    print(f"{sum(w['dataset'] == 'archive' for w in out)} of the archive's vertices, {sum(w['dataset'] == 'di' for w in out)} of DI's")
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
