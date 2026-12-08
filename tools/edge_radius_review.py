# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track edges whose built heights curve tighter than the floor: cards for review mode on the city's tiles (#1107).

    python -P -E tools/edge_radius_review.py            # writes reports/review/city-track-radius.json
    python -P -E tools/edge_radius_review.py --list     # the places, one a line, nothing written
    python -P -E tools/edge_radius_review.py --import [reports/reviews/city.json]   # the answers into data/truth.json

The heights' solve (tools/line_heights.py) holds a design radius and a floor of 500 m, and its own radius review
(reports/review/track-radius.json) lists only places on the five lines' routes. This reads the built heights of every
edge (data/city.heights.json) at the solve's own scale, 5 m chords, and makes a card of each place under CARD m that
the maintainer's radius answers (data/truth.json trackHeights.radiusAnswers) do not cover and that is not a surface
fill: the built profile, the profile held to the floor, the other track, and the lidar ground and IPR's surface model
along the edge where the snapshot has them. The card's id is its place (lat, lon to 4 decimals), its `chart` what the
page draws (src/cardChart.js). Opened with `?line=city&review=reports/review/city-track-radius.json` (src/cityMain.js).

`--import` takes the cards' answers from the city's store into data/truth.json trackHeights.radiusAnswers, which the
heights' solve reads (tools/height_answers.py): `hold 500 m` as 'hold the radius' at the place (the floor held where
the rails meet, tools/line_heights.py); `keep as built` as 'follow the data'; `follow the ground`, or a note that says
to follow the ground or the lidar, as a 'follow the ground' area: the card's stretch of its edge, AREA_HALF m either
side (the other track with it). An answer `unsure` with no such note gives none. An answer already there (by its
card's id) stays as it is.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
import shapely.ops

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_graph  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'reports' / 'review' / 'city-track-radius.json'
ISSUE = 1107
FLOOR = 500.0   # m: the vertical radius' floor (data/truth.json trackGeometry, #358)
CARD = 400.0    # m: a place under this is a card; 400-475 m at junctions is what the solve's pins leave (line_heights.py SHARE)
CHORD = 5.0     # m: the solve's bins; at the 2 m samples' own scale a 500 m curve between bins reads as corners
REACH = 50.0    # m of the edge each side of the place on its card
SAME = 25.0     # m: places this near each other are one (both tracks, a junction's legs)
ANSWERED = 15.0  # m: an answer covers the places this near it (as line_heights' answers do)
OPTIONS = ['hold 500 m', 'keep as built', 'follow the ground', 'unsure']
AREA_HALF = 4.0  # m either side of the card's stretch of its edge: a 'follow the ground' answer's area (both tracks)
SOURCE = "radius review on the city's tiles (reports/reviews/city.json, #1107)"


def radius_along(z, step):
    """(t, radius) every metre along an edge's heights `z` (m, every `step` m): the circle through the heights CHORD m
    before, at and after t."""
    s = np.arange(len(z)) * step
    t = np.arange(CHORD, s[-1] - CHORD + 1e-9, 1.0)
    if not len(t):
        return t, t
    d2 = np.interp(t + CHORD, s, z) - 2 * np.interp(t, s, z) + np.interp(t - CHORD, s, z)
    return t, CHORD * CHORD / np.maximum(np.abs(d2), 1e-9)


def held(z, step, radius=FLOOR):
    """The profile nearest `z` whose change of grade from sample to sample stays within the radius (bounded least
    squares on the second differences)."""
    from scipy.optimize import lsq_linear
    n, c = len(z), step * step / radius
    A = np.zeros((n, n))
    A[:, 0], A[:, 1] = 1.0, np.arange(n)
    for k in range(2, n):
        A[k:, k] = np.arange(1, n - k + 1)
    lo = np.r_[-np.inf, -np.inf, np.full(n - 2, -c)]
    return A @ lsq_linear(A, np.asarray(z, float), bounds=(lo, -lo), method='bvls', tol=1e-12, max_iter=400).x


def answered_areas(truth, xy_of):
    """The places the maintainer's radius answers cover, as shapely geometries (an answer's area, else its place)."""
    out = []
    for a in ((truth.get('trackHeights') or {}).get('radiusAnswers') or []):
        if a.get('area'):
            out.append(shapely.Polygon([xy_of(lat, lon) for lat, lon in a['area']]).buffer(ANSWERED))
        elif a.get('place'):
            out.append(shapely.Point(xy_of(*a['place'])).buffer(ANSWERED))
    return out


def places(graph, heights, answered=()):
    """[(radius, edge, t, x, y)] of the places under CARD m, tightest first, one per SAME m."""
    step, found = heights['step'], []
    for e, zz in enumerate(heights['z']):
        if len(zz) < 7 or any(v is None for v in zz):
            continue
        z = np.asarray(zz, float) / 1000
        t, r = radius_along(z, step)
        bad = t[r < CARD] if len(t) else t
        line = None
        while len(bad):
            a = bad[0]
            grp = bad[bad - a <= 30]
            bad = bad[bad - a > 30]
            m = (t >= a) & (t <= grp[-1])
            at = float(t[m][np.argmin(r[m])])
            if any(s0 - 6 <= at <= s1 + 6 and v == 'surface' for s0, s1, v in heights['src'][e]):
                continue
            if line is None:
                line = shapely.LineString(track_graph.edge_points(graph, e))
            p = line.interpolate(at)
            if any(g.contains(p) for g in answered):
                continue
            found.append((float(r[m].min()), e, at, p.x, p.y))
    found.sort()
    out = []
    for pl in found:
        if not any(math.hypot(pl[3] - q[3], pl[4] - q[4]) < SAME for q in out):
            out.append(pl)
    return out


def card(graph, heights, lines, tree, pl, ll_of, lidar=None, dsm=None):
    """One place's finding: where it is, what it asks, and its chart."""
    r, e, at, x, y = pl
    step, Z = heights['step'], heights['z']
    line = lines[e]
    i0, i1 = max(0, int((at - REACH) / step)), min(len(Z[e]), int((at + REACH) / step) + 1)
    idx = list(range(i0, i1))
    pts = [line.interpolate(min(line.length, i * step)) for i in idx]
    z = np.array([Z[e][i] / 1000 for i in idx])
    flat = held(z, step)
    # the other track: one edge, the one that runs 1.5-6 m beside the most of the card's points (the nearest edge at
    # each point hopped between the other track and a junction's legs, each on its own height: a line swinging by
    # decimetres that no track has, maintainer, 2026-12-07)
    beside = {}
    for n, p in enumerate(pts):
        for j in tree.query(p.buffer(6)):
            j = int(j)
            if j != e and len(Z[j]) > 1 and all(v is not None for v in Z[j]) and 1.5 <= lines[j].distance(p) <= 6:
                beside.setdefault(j, []).append(n)
    other = [None] * len(pts)
    if beside:
        j = max(beside, key=lambda k: (len(beside[k]), -k))
        zz = Z[j]
        for n in beside[j]:
            f = lines[j].project(pts[n]) / step
            k = min(int(f), len(zz) - 2)
            other[n] = round((zz[k] + (zz[k + 1] - zz[k]) * (f - k)) / 1000, 3)
    series = [{'key': 'built', 'name': 'built', 'color': '#48d5ff', 'y': [round(float(v), 3) for v in z]},
              {'key': 'held', 'name': f'held to {FLOOR:.0f} m', 'color': '#ff9e31', 'dash': '4 3', 'y': [round(float(v), 3) for v in flat]}]
    if any(v is not None for v in other):
        series.append({'key': 'other', 'name': 'other track', 'color': '#5be59b', 'y': other})
    for key, name, color, fn in (('lidar', 'lidar ground', '#bbbbbb', lidar), ('dsm', 'surface model', '#eabf53', dsm)):
        if fn is not None:
            v = fn([p.x for p in pts], [p.y for p in pts])
            if any(q is not None for q in v):
                series.append({'key': key, 'name': name, 'color': color, 'dots': True, 'y': v})
    lat, lon = ll_of(x, y)
    move = round(float(np.abs(flat - z).max()) * 1000)
    src = sorted({v for s0, s1, v in heights['src'][e] if s0 <= (i1 - 1) * step and s1 >= i0 * step})
    return {'kind': 'track radius', 'id': f'edge-radius-{lat:.4f}-{lon:.4f}', 'x': round(x, 2), 'y': round(y, 2),
            'z': round(Z[e][min(len(Z[e]) - 1, round(at / step))] / 1000, 3), 'mag': round(FLOOR - r),
            'status': 'review', 'edge': e, 'radius': round(r),
            'title': f'the built track curves at {r:.0f} m here, under the {FLOOR:.0f} m floor',
            'marks': [{'x': round(x, 2), 'y': round(y, 2), 'label': f'{r:.0f} m', 'color': '#ff2fd0'}],
            'options': OPTIONS,
            'info': (f'The built top of rail of edge {e} bends at a vertical radius of {r:.0f} m here (5 m chords; its heights from '
                     f'{"/".join(src)}). Held to {FLOOR:.0f} m the track would move by up to {move} mm. Is the tight curve real: '
                     'a ridge, a dip, a ramp\'s foot? Then keep it as built. Else hold the floor.'),
            'chart': {'unit': 'm along the edge', 'x': [round(i * step - at, 1) for i in idx],
                      'xy': [[round(p.x, 2), round(p.y, 2)] for p in pts], 'series': series}}


def build(root=ROOT, with_raw=True):
    """The set: every place's card."""
    graph = json.loads((root / 'data' / 'city.graph.json').read_text(encoding='utf-8'))
    heights = json.loads((root / 'data' / 'city.heights.json').read_text(encoding='utf-8'))
    if heights.get('graph') != graph.get('build'):
        raise SystemExit(f"data/city.heights.json is of graph {heights.get('graph')}, the graph is {graph.get('build')}: python -P -E tools/rebuild.py")
    truth = json.loads((root / 'data' / 'truth.json').read_text(encoding='utf-8'))
    import geo
    F = geo.Frame()
    xy_of = lambda lat, lon: tuple(float(v) for v in F.xy(lat, lon))  # noqa: E731
    ll_of = lambda x, y: tuple(float(v) for v in F.ll(x, y))  # noqa: E731
    lidar = dsm = None
    if with_raw:
        clean = lambda v: [None if q is None or q != q else round(float(q), 2) for q in v]  # noqa: E731
        try:
            from import_track_heights import Terrain
            T = Terrain()
            lidar = lambda xs, ys: clean(T(list(xs), list(ys)))  # noqa: E731
        except (OSError, ImportError, SystemExit):
            pass
        try:
            import ipr_dsm
            D = ipr_dsm.IprDsm()
            dsm = lambda xs, ys: clean(D.sample(np.asarray(xs) + geo.ORIGIN[0], np.asarray(ys) + geo.ORIGIN[1]))  # noqa: E731
        except (OSError, ImportError, SystemExit):
            pass
    found = places(graph, heights, answered_areas(truth, xy_of))
    lines = [shapely.LineString(track_graph.edge_points(graph, e)) for e in range(len(heights['z']))]
    tree = shapely.STRtree(lines)
    return {'schema': 1, 'issue': ISSUE, 'line': 'city', 'graph': graph['build'],
            'title': f"The city's track edges under a {CARD:.0f} m vertical radius: real, or to hold the {FLOOR:.0f} m floor",
            'findings': [card(graph, heights, lines, tree, pl, ll_of, lidar, dsm) for pl in found]}


def facts(items, lines, ll_of):
    """The store's answers as data/truth.json radiusAnswers: `items` the store's records, `lines` the edges' lines in
    the city's frame, `ll_of(x, y)` -> (lat, lon)."""
    import datetime
    out = []
    tree = shapely.STRtree(lines)
    for it in items:
        if it.get('kind') != 'track radius' or not str(it.get('id', '')).startswith('edge-radius-'):
            continue
        v, note = it.get('v'), (it.get('note') or '').strip()
        said = note.lower()
        ground = v == 'follow the ground' or (v == 'unsure' and ('follow the ground' in said or 'follow the lidar' in said))
        if not ground and v not in ('hold 500 m', 'keep as built'):
            continue
        day = datetime.datetime.fromtimestamp(it['t'] / 1000, datetime.timezone.utc).strftime('%Y-%m-%d') if it.get('t') else None
        a = {'decision': it['id'], 'place': [round(q, 5) for q in ll_of(it['x'], it['y'])],
             'answer': 'follow the ground' if ground else 'hold the radius' if v == 'hold 500 m' else 'follow the data',
             'quote': f"page answer '{v}'" + (f': {note}' if note else ''), 'source': SOURCE}
        if day:
            a['date'] = day
        if ground:
            pt = shapely.Point(it['x'], it['y'])
            line = lines[int(tree.nearest(pt))]
            at = line.project(pt)
            piece = shapely.ops.substring(line, max(0.0, at - REACH), min(line.length, at + REACH))
            ring = piece.buffer(AREA_HALF, cap_style='flat').simplify(0.5).exterior.coords[:-1]
            a.update(radius_min=int(FLOOR), area=[[round(q, 6) for q in ll_of(x, y)] for x, y in ring],
                     note=f"the area: the card's {2 * REACH:.0f} m of its edge, {AREA_HALF:.0f} m either side (the importer's, not drawn by the maintainer)")
        out.append(a)
    return out


def do_import(store, root=ROOT):
    import geo
    graph = json.loads((root / 'data' / 'city.graph.json').read_text(encoding='utf-8'))
    truth_p = root / 'data' / 'truth.json'
    truth = json.loads(truth_p.read_text(encoding='utf-8'))
    F = geo.Frame()
    lines = [shapely.LineString(track_graph.edge_points(graph, e)) for e in range(len(graph['edges']['a']))]
    items = list(json.loads(Path(store).read_text(encoding='utf-8')).get('items', {}).values())
    got = facts(items, lines, lambda x, y: tuple(float(q) for q in F.ll(x, y)))
    th = truth['trackHeights']
    have = {a.get('decision') for a in th['radiusAnswers']}
    new = [a for a in got if a['decision'] not in have]
    for a in new:
        print(f"  {a['decision']}: {a['answer']}" + (f" (an area of {len(a['area'])} corners)" if a.get('area') else '') + f"  {a['quote']}")
    if new:
        # (an answer a line at the list's end, the file's other lines as they are)
        text = truth_p.read_text(encoding='utf-8')
        key = '\n  "radiusAnswers": '
        end = json.JSONDecoder().raw_decode(text, text.index(key) + len(key))[1]
        close = text.rindex(']', 0, end)
        head = text[:close].rstrip()
        text = head + ''.join(',\n   ' + json.dumps(a, ensure_ascii=False) for a in new) + '\n  ' + text[close:]
        after = json.loads(text)
        want = {**truth, 'trackHeights': {**th, 'radiusAnswers': th['radiusAnswers'] + new}}
        assert after == want
        from atomic import replacing
        with replacing(truth_p, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    print(f"data/truth.json trackHeights.radiusAnswers: {len(new)} new of {len(got)} answers in {store} ({len(items)} records)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--list', action='store_true', help='print the places, write nothing')
    ap.add_argument('--import', dest='imp', nargs='?', const=str(ROOT / 'reports' / 'reviews' / 'city.json'),
                    help="the answers of the city's store into data/truth.json trackHeights.radiusAnswers")
    args = ap.parse_args()
    if args.imp:
        return do_import(args.imp)
    out = build(with_raw=not args.list)
    for f in out['findings']:
        print(f"{f['radius']:4d} m  edge {f['edge']:4d}  ({f['x']:.0f}, {f['y']:.0f})  {f['id']}")
    print(f"{len(out['findings'])} places under {CARD:.0f} m")
    if args.list:
        return
    from atomic import replacing
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with replacing(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'wrote {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
