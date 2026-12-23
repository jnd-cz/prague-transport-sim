# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the pinned sources hold of Prague's railways, and how good it is (#65): a report, no build step reads it.

    python -P -E tools/railway_report.py                 # the tables, and reports/railway.json
    python -P -E tools/railway_report.py --index FILE    # the missing packages' sizes from a saved index of set 7
    python -P -E tools/railway_report.py --raw DIR       # other packages than the pinned (a folder with a provenance.json)

DI, the regional DTM's transport layer, has every railway track's axis (`OsaKolejeZeleznicniTrate`) in the packages the
tram tracks come from (raw/dtm-di, tools/dtm_di.py). The report compares them with OSM's `railway=rail` ways of the
pinned extract, their heights with IPR's 1 m terrain, and where they cross the tram tracks with the solved top of rail
(data/city.graph.json, city.heights.json). It writes nothing into data/. What was found: docs/research/railways.md.

A record stands whole in every package whose district it touches: kept once here. Three things to know of the layer:
its heights are numbers everywhere, some of them wrong (OFF); it keeps lifted track (`not in OSM`); a track surveyed
again stands beside its old record (COPY, `copied`): `newest` keeps the later entry of the two.
"""
import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, box
from shapely.ops import substring

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtm_di  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAYER = 'OsaKolejeZeleznicniTrate'
NEAR = 3.0        # m: OSM's way this near a DI track is the same track (neighbouring tracks lie 4 m and more apart)
STEP = 2.0        # m between the samples of a way
OFF = 1.0         # m from the terrain (the median offset taken off) in the open: a height to distrust
COPY = 1.0, 40.0  # m beside another chain, for this long at least: the same track twice. A switch's legs part by 1 m
                  # within 24 m of its tip on 300 m radius, and their records are 33 m long
STEP_UP = 0.3     # m between the heights of two records' ends that meet: a step no track has
SITE = 45.0       # m: crossings of tracks this near each other are one place


def tracks(raw=None):
    """[{id, coords (the city frame, height), attrs, sources: []}]: the railway track records of the packages, each once
    (as tools/dtmp_tracks.py `_di_parse` reads the trams'), and {district code: its records' count and length}."""
    from dtmp_tracks import xyz
    raw = raw or dtm_di.RAW
    out, seen, per = [], set(), {}
    for entry in json.loads((raw / 'provenance.json').read_text(encoding='utf-8'))['packages']:
        with zipfile.ZipFile(raw / entry['file']) as z:
            root = ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.xml'))))
        n = m = 0
        for rec in dtm_di.records(root.find(f'.//obj:{LAYER}', dtm_di.NS)):
            attrs = {e.tag.split('}')[-1]: e.text for e in rec.iter() if e.tag.startswith('{atr}') and len(e) == 0}
            for pos in rec.findall('.//gml:posList', dtm_di.NS):
                v = [float(a) for a in pos.text.split()]
                coords = xyz([v[i:i + 3] for i in range(0, len(v), 3)])
                n, m = n + 1, m + length(coords)
                key = (attrs.get('ID'), tuple(coords))
                if key not in seen:
                    seen.add(key)
                    out.append({'id': attrs.get('ID'), 'coords': coords, 'attrs': attrs, 'sources': []})
        per[entry['code']] = {'name': entry['name'], 'state': entry['state'][:10], 'records': n, 'km': m / 1000}
    return out, per


def length(coords):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(coords, coords[1:]))


def along(line, step=STEP):
    """Points in the middle of equal pieces of about `step` m along a line or its parts, and the pieces' lengths."""
    pts, m = [], []
    for part in getattr(line, 'geoms', [line]):
        if part.geom_type == 'LineString' and part.length > 0:
            n = max(1, round(part.length / step))
            pts += [part.interpolate((k + 0.5) * part.length / n) for k in range(n)]
            m += [part.length / n] * n
    return pts, m


def missing(lines, others, near=NEAR):
    """Per line, its metres farther than `near` from every one of `others`."""
    tree, out = shapely.STRtree(others), []
    for line in lines:
        pts, m = along(line)
        if not pts:
            out.append(0.0)
            continue
        close = set(tree.query(pts, predicate='dwithin', distance=near)[0].tolist())
        out.append(sum(v for k, v in enumerate(m) if k not in close))
    return out


def copied(lines, near=COPY[0], run=COPY[1]):
    """Metres of track drawn twice: the longest line first, a stretch of `run` m or more of a later line within `near`
    m of the lines before it is their copy."""
    order = sorted(range(len(lines)), key=lambda i: -lines[i].length)
    rank = {i: k for k, i in enumerate(order)}
    tree, total = shapely.STRtree(lines), 0.0
    for i in order:
        pts, m = along(lines[i])
        if not pts:
            continue
        a, b = tree.query(pts, predicate='dwithin', distance=near)
        close = {int(p) for p, j in zip(a, b) if rank[int(j)] < rank[i]}
        k = 0
        while k < len(pts):
            e = k
            while e < len(pts) and e in close:
                e += 1
            if (e - k) * m[0] >= run:
                total += (e - k) * m[0]
            k = max(e, k + 1)
    return total


def age(rec):
    """A record's place in the order of entry: the day it came into DI, its survey's year, its number."""
    a = rec['attrs']
    year = int(a.get('RokGeodetickehoPorizeni') or 0)
    return (a.get('DatumVkladu') or '')[:10], year if 1900 < year < 2100 else 0, rec['id'] or ''


def newest(recs, near=COPY[0], tail=6.0):
    """[(record, line)]: what is left of each record where no later one (`age`) lies within `near` m; pieces under
    `tail` m between two cuts are dropped with them. The legs of switches lose their first metres too."""
    lines, ages, out = [LineString([c[:2] for c in r['coords']]) for r in recs], [age(r) for r in recs], []
    tree = shapely.STRtree(lines)
    for i, line in enumerate(lines):
        later = [int(j) for j in tree.query(line, predicate='dwithin', distance=near) if ages[int(j)] > ages[i]]
        pts, m = along(line)
        if not later or not pts:
            out.append((recs[i], line))
            continue
        close = shapely.distance(np.array(pts, dtype=object), shapely.MultiLineString([lines[j] for j in later])) <= near
        k = 0
        while k < len(pts):
            e = k
            while e < len(pts) and not close[e]:
                e += 1
            if (e - k) * m[0] >= tail or (e > k and e - k == len(pts)):
                out.append((recs[i], substring(line, k * m[0], e * m[0])))
            k = max(e, k + 1)
    return out


def steps(recs):
    """{month of entry: [joints of two of its records, those with a step over STEP_UP]}: ends within 0.5 m."""
    ends = [(i, r['coords'][k]) for i, r in enumerate(recs) for k in (0, -1)]
    pts, out = [Point(c[:2]) for _, c in ends], defaultdict(lambda: [0, 0])
    for a, b in shapely.STRtree(pts).query(pts, predicate='dwithin', distance=0.5).T.tolist():
        (i, p), (j, q) = ends[a], ends[b]
        if a < b and i != j and age(recs[i])[0][:7] == age(recs[j])[0][:7]:
            row = out[age(recs[i])[0][:7]]
            row[0] += 1
            row[1] += abs(p[2] - q[2]) > STEP_UP
    return dict(out)


def height_at(coords, s):
    """The record's height s m along it."""
    cum = np.concatenate([[0.0], np.cumsum([math.dist(a[:2], b[:2]) for a, b in zip(coords, coords[1:])])])
    return float(np.interp(s, cum, [c[2] for c in coords]))


def off_terrain(recs, ground, structures, mid=None):
    """(km in the open, the median height over the terrain, km farther than OFF from that, or from `mid`): every 5 m of the
    records outside `structures` (a geometry: bridges and tunnels). `ground(x, y)`: terrain heights of arrays of places."""
    x, y, z = [], [], []
    for r in recs:
        line = LineString([c[:2] for c in r['coords']])
        n = max(1, round(line.length / 5.0))
        for k in range(n):
            s = (k + 0.5) * line.length / n
            p = line.interpolate(s)
            x.append(p.x), y.append(p.y), z.append(height_at(r['coords'], s))
    x, y, z = np.array(x), np.array(y), np.array(z)
    d = z - ground(x, y)
    d = d[np.isfinite(d) & ~shapely.contains_xy(structures, x, y)]
    own = float(np.median(d)) if len(d) else math.nan
    return len(d) * 5 / 1000, own, float(np.sum(np.abs(d - (own if mid is None else mid)) > OFF)) * 5 / 1000


def crossings(recs, edges, rail_z):
    """Where the records cross the tram's edges: [{at, tracks, over: (least, most)}], a place per SITE m; `over` the
    railway's height less the tram rail's (negative: the railway passes under). `rail_z(edge, s)`: the tram's rail."""
    tree, pts = shapely.STRtree(edges), []
    for r in recs:
        line = LineString([c[:2] for c in r['coords']])
        for j in tree.query(line, predicate='crosses'):
            hit = line.intersection(edges[int(j)])
            for p in getattr(hit, 'geoms', [hit]):
                if p.geom_type == 'Point':
                    pts.append((p.x, p.y, height_at(r['coords'], line.project(p)) - rail_z(int(j), edges[int(j)].project(p))))
    if not pts:
        return []
    zones = shapely.union_all([Point(p[:2]).buffer(SITE) for p in pts])
    out = []
    for zone in getattr(zones, 'geoms', [zones]):
        here = [p for p in pts if zone.contains(Point(p[:2]))]
        out.append({'at': [round(zone.centroid.x), round(zone.centroid.y)], 'tracks': len(here),
                    'over': [round(min(p[2] for p in here), 1), round(max(p[2] for p in here), 1)]})
    return sorted(out, key=lambda c: c['over'])


def osm_rail():
    """OSM's railway=rail ways: [(line, tags)] in the city frame."""
    import osm_local
    from geo import Frame
    frame, out = Frame(), []
    for w in osm_local.ways(lambda t: t.get('railway') == 'rail'):
        x, y = frame.xy([g['lat'] for g in w['geometry']], [g['lon'] for g in w['geometry']])
        out.append((LineString(list(zip(np.ravel(x), np.ravel(y)))), w['tags']))
    return out


def kind(tags):
    return tags.get('service') or tags.get('usage') or 'other'


def tram():
    """The city graph's edges as lines, and the solved top of rail on them."""
    import track_graph
    g = json.loads((ROOT / 'data' / 'city.graph.json').read_text(encoding='utf-8'))
    h = json.loads((ROOT / 'data' / 'city.heights.json').read_text(encoding='utf-8'))

    def rail_z(e, s):
        z = h['z'][e]
        v = z[min(len(z) - 1, round(s / h['step']))]
        return math.nan if v is None else v / 1000
    return [LineString(track_graph.edge_points(g, e)) for e in range(len(g['edges']['a']))], rail_z


def sizes(index):
    """{district code: (state, bytes)} of the newest JVF packages an index of set 7 lists (or a saved catalogue)."""
    data = json.loads(Path(index).read_text(encoding='utf-8'))
    out = {}
    for f in (f for row in (data['downloads'] if isinstance(data, dict) else data) for f in row['formats']):
        if f['format'] == 'JVF' and f['platnost'][:10] >= out.get(f['obec_kod'], ('',))[0]:
            out[f['obec_kod']] = (f['platnost'][:10], int(f['velikost']))
    return out


def batches(recs, ground, structures, mid):
    """{month of entry: its records, km, km in the open, their median over the terrain, km off it, joints, stepped}."""
    by, joints, out = defaultdict(list), steps(recs), {}
    for r in recs:
        by[age(r)[0][:7]].append(r)
    for month, rs in sorted(by.items()):
        km, own, off = off_terrain(rs, ground, structures, mid)
        out[month] = {'records': len(rs), 'km': sum(length(r['coords']) for r in rs) / 1000, 'open_km': km,
                      'over_terrain_m': own, 'off_terrain_km': off, 'joints': joints.get(month, [0, 0])}
    return out


def report(index, raw=None):
    from di_tracks import Source
    from geo import ORIGIN
    from ipr_dtm import IprDtm
    recs, per = tracks(raw)
    source = Source('di-rail', recs)
    lines = [c['line'] for c in source.chains]
    osm = osm_rail()
    districts = [(d['code'], d['name'], poly) for d, _, poly in dtm_di._rail_districts({}, 0.0, False)]
    held = shapely.union_all([p for c, _, p in districts if c in per])
    city = shapely.union_all([p for *_, p in districts])
    index_tiles = json.loads((ROOT / 'data' / 'tiles.json').read_text(encoding='utf-8'))['tiles']
    tiles = shapely.union_all([box(*t['box']) for t in index_tiles])
    out = {'districts': per, 'records': len(recs), 'km': sum(length(r['coords']) for r in recs) / 1000,
           'forks': len(source.forks), 'heights_zero': sum(any(not c[2] for c in r['coords']) for r in recs),
           'superseded': source.superseded, 'chains_km': sum(x.length for x in lines) / 1000,
           'copied_km': copied(lines) / 1000, 'areas': {}, 'packages': []}
    for name, area in (('held districts', held), ('game tiles', tiles), ('city', city)):
        cut = [(x.intersection(area), kind(t)) for x, t in osm]
        gone, rows = missing([c for c, _ in cut], lines), defaultdict(lambda: [0.0, 0.0])
        for (c, k), m in zip(cut, gone):
            for key in ('all', k):
                rows[key][0] += c.length / 1000
                rows[key][1] += m / 1000
        mine = [x.intersection(area) for x in lines]
        out['areas'][name] = {'osm': {k: [round(v, 1) for v in r] for k, r in sorted(rows.items(), key=lambda r: -r[1][0])},
                              'di_km': round(sum(x.length for x in mine) / 1000, 1),
                              'di_not_in_osm_km': round(sum(missing(mine, [x for x, _ in osm])) / 1000, 1)}
    structures = shapely.union_all([x.buffer(5) for x, t in osm if t.get('bridge', 'no') != 'no' or t.get('tunnel', 'no') != 'no'])
    dtm = IprDtm()

    def ground(x, y):
        z = np.asarray(dtm.sample(x + ORIGIN[0], y + ORIGIN[1]), float)
        return np.where((z > 100) & (z < 600), z, np.nan)
    out['open_km'], out['over_terrain_m'], out['off_terrain_km'] = off_terrain(source.records, ground, structures)
    out['batches'] = batches([r for r in recs if length(r['coords']) > 0], ground, structures, out['over_terrain_m'])
    cut = [x.intersection(city) for _, x in newest([r for r in recs if length(r['coords']) > 0])]
    out['newest'] = {'km': sum(x.length for x in cut) / 1000, 'not_in_osm_km': sum(missing(cut, [x for x, _ in osm])) / 1000,
                     'copied_km': copied([p for x in cut for p in getattr(x, 'geoms', [x]) if p.geom_type == 'LineString']) / 1000}
    out['tram_crossings'] = crossings(source.records, *tram())
    listed = sizes(index)
    for code, name, poly in districts:
        if code in per:
            continue
        cut = [x.intersection(poly) for x, _ in osm]
        km = sum(c.length for c in cut) / 1000
        if km > 0:
            out['packages'].append({'code': code, 'name': name, 'osm_km': round(km, 1),
                                    'not_in_di_km': round(sum(missing(cut, lines)) / 1000, 1),
                                    'in_tiles_km': round(sum(c.intersection(tiles).length for c in cut) / 1000, 1),
                                    'state': listed[code][0], 'bytes': listed[code][1]})
    out['packages'].sort(key=lambda p: -p['osm_km'])
    return out


def show(r):
    for d in sorted(r['districts'].values(), key=lambda d: -d['km']):
        print(f"{d['name']:16} {d['state']} {d['records']:5} records {d['km']:6.1f} km")
    print(f"once each: {r['records']} records, {r['km']:.1f} km; with a height of 0 or none: {r['heights_zero']}")
    print(f"chains: {r['chains_km']:.1f} km, {r['forks']} forks, {r['superseded']} earlier copies left out; still drawn twice {r['copied_km']:.1f} km")
    for name, a in r['areas'].items():
        print(f"{name}: DI {a['di_km']} km, {a['di_not_in_osm_km']} of it not in OSM; OSM's km, and not in DI:",
              ', '.join(f'{k} {v[0]} / {v[1]}' for k, v in a['osm'].items() if v[0] >= 0.5))
    print(f"heights in the open: {r['over_terrain_m']:+.2f} m over the terrain, {r['off_terrain_km']:.1f} of {r['open_km']:.1f} km over {OFF} m from that")
    print('by month of entry: records, km; in the open km, median over the terrain, km off; joints, with a step over', STEP_UP, 'm')
    for month, b in r['batches'].items():
        print(f"  {month} {b['records']:5} {b['km']:6.1f}; {b['open_km']:6.1f} {b['over_terrain_m']:+.2f} {b['off_terrain_km']:5.1f}; {b['joints'][0]:5} {b['joints'][1]:4}")
    print(f"the later entry of two copies: {r['newest']['km']:.1f} km in the city, {r['newest']['copied_km']:.1f} still twice, {r['newest']['not_in_osm_km']:.1f} not in OSM")
    print(f"places where a railway crosses tram tracks: {len(r['tram_crossings'])}")
    for c in r['tram_crossings']:
        print(f"  {c['at']} {c['tracks']:3} crossings of tracks, the railway {c['over'][0]:+.1f} to {c['over'][1]:+.1f} m from the tram's rail")
    print('packages not held of districts with a railway:')
    for p in r['packages']:
        print(f"  {p['name']:24} {p['code']} OSM {p['osm_km']:5.1f} km, not in DI {p['not_in_di_km']:5.1f}, in the game's tiles {p['in_tiles_km']:5.1f}; {p['state']} {p['bytes']:,} bytes")
    print(f"  {len(r['packages'])} packages, {sum(p['bytes'] for p in r['packages']):,} bytes")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--index', type=Path, default=dtm_di.RAW / 'catalogue-2026-11-30.json')
    ap.add_argument('--raw', type=Path, help='a folder of packages instead of raw/dtm-di')
    ap.add_argument('--output', type=Path, default=ROOT / 'reports' / 'railway.json')
    args = ap.parse_args()
    r = report(args.index, args.raw)
    show(r)
    dtm_di.write_json(args.output, r)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
