# SPDX-License-Identifier: AGPL-3.0-or-later
"""The archived technical map's street lines at the city's bridges: road and path edges, railings, barriers (#1018).

    python -P -E tools/dtmp_lines.py --places   # the boxes that would be asked, nothing fetched
    python -P -E tools/dtmp_lines.py --fetch    # explicit upstream acquisition (on the maintainer's word)
    python -P -E tools/dtmp_lines.py            # offline report from the snapshot

The archive's line layer (liniové značky, the one tools/dtmp_tracks.py takes the track axes from) holds 1.56 million
lines of these codes over the whole city (counted 2026-12-07): they are taken only where a deck may be built from them,
in boxes REACH round every way OSM tags a bridge that the city's roads hold (tools/city_osm.py city_roads) or that
carries a tram track, and round every deck the build made itself (`inv` in data/city.dtm.json: a structure OSM does not
tag). The boxes asked go into the snapshot (places.json), so what the snapshot holds does not depend on a later OSM
or build. Each line keeps its heights (Bpv) and its record's dates; a line is evidence where the current survey draws
no deck (Libeňský most's main span during its rebuild), never over the survey.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dtm_di import sha, write_json

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'raw' / 'dtmp-lines'
LAYER = 'https://gs-pub.praha.eu/arcgis/rest/services/dtmp/dtmp/MapServer/10'
# CTMTP_KOD: what the line is (the layer's own labels, raw/dtmp-tracks/layer10.json)
CODES = {
    61530: 'railing',        # zábradlí
    71422: 'wall',           # komunikace - zeď opěrná svislá
    71425: 'bridge',         # mostky, propustky
    71430: 'bridge-unseen',  # mostky, propustky - shora neviditelné
    71522: 'barrier',        # komunikace - svodidlo jednostranné
    71540: 'barrier',        # komunikace - svodidlo zdvojené
    71800: 'road',           # komunikace - komunikace, přístřešky, metro
    71810: 'road-unseen',    # komunikace - shora neviditelná hranice
    81800: 'path',           # zeleň - chodníky
    81810: 'path-unseen',    # zeleň - chodníky - shora neviditelné
}
WHERE = 'CTMTP_KOD IN (' + ','.join(map(str, sorted(CODES))) + ')'
REACH = 30.0   # m round a bridge's way: its deck's edges, sidewalks and railings, and where the street comes onto it
GRID = 10.0    # m the boxes are rounded out to
BATCH = 500    # lines per answer (the service gives 1000 at most)
LIMIT = 150000  # lines: more than this is no longer "at the bridges"; the fetch stops and says so
PAUSE = 0.5    # s between requests


def request(params, url=LAYER + '/query'):
    data = urllib.parse.urlencode(params).encode()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=120) as r:
                result = json.load(r)
            if 'error' in result:
                raise ValueError(result['error'])
            return result
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(5)


def boxes(lines, reach=REACH, grid=GRID):
    """The boxes round the lines ([(x, y), …] each, any frame in metres): each connected piece of their `reach` buffer
    gives its bounds, rounded out to `grid`; a box inside another is left out. Sorted, so the same lines ask the same."""
    import math
    import shapely
    geoms = [shapely.LineString(p) if len(p) > 1 else shapely.Point(p[0]) for p in lines if len(p)]
    if not geoms:
        return []
    u = shapely.union_all([g.buffer(reach) for g in geoms])
    out = set()
    for g in getattr(u, 'geoms', [u]):
        a, b, c, d = g.bounds
        out.add((math.floor(a / grid) * grid, math.floor(b / grid) * grid, math.ceil(c / grid) * grid, math.ceil(d / grid) * grid))
    inside = lambda p, q: p != q and q[0] <= p[0] and q[1] <= p[1] and q[2] >= p[2] and q[3] >= p[3]
    return sorted(p for p in out if not any(inside(p, q) for q in out))


def bridge_lines(root=ROOT, dtm=None):
    """The ways a deck may be built along, in the city's frame: (points, why) for the city's roads and footways OSM tags
    a bridge, the tram ways it tags a bridge (a track being rebuilt too: tools/dtmp_tracks.py structure_mask), and the
    outlines of the decks the build made (`inv` in `dtm`, data/city.dtm.json unless given)."""
    import city_osm
    import osm_local
    from geo import Frame
    out = []
    for r in city_osm.city_roads(str(root))[1]:
        if r.get('b') and len(r['p']) > 1:
            out.append(([tuple(q[:2]) for q in r['p']], 'road'))
    tram = lambda t: 'tram' in (t.get('railway'), t.get('disused:railway'), t.get('construction:railway'), t.get('construction'))
    F = Frame()
    for w in osm_local.ways(lambda t: tram(t) and t.get('bridge', 'no') != 'no'):
        x, y = F.xy([p['lat'] for p in w['geometry']], [p['lon'] for p in w['geometry']])
        out.append((list(zip(map(float, x), map(float, y))), 'tram'))
    dtm = Path(dtm) if dtm else Path(root) / 'data' / 'city.dtm.json'
    if dtm.exists():
        for a in json.loads(dtm.read_text(encoding='utf-8'))['areas']:
            if a.get('inv') and len(a['r']) > 2:
                out.append(([tuple(q[:2]) for q in a['r']], 'made'))
    return out


def places(root=ROOT, dtm=None):
    """What is asked: the boxes in S-JTSK (EPSG:5514), and what they were drawn round."""
    from geo import Frame
    lines = bridge_lines(root, dtm)
    F = Frame()
    bx = []
    for a, b, c, d in boxes([p for p, _ in lines]):
        (e0, e1), (n0, n1) = F.to_jtsk([a, c], [b, d])
        bx.append([round(float(e0)), round(float(n0)), round(float(e1)), round(float(n1))])
    return {'reach': REACH, 'grid': GRID, 'srs': 5514, 'ways': dict(sorted(Counter(w for _, w in lines).items())),
            'm2': round(sum((b[2] - b[0]) * (b[3] - b[1]) for b in bx)), 'boxes': bx}


def acquire(root=ROOT, limit=LIMIT, dtm=None):
    RAW.mkdir(parents=True, exist_ok=True)
    metadata = request({'f': 'json'}, LAYER)
    if not metadata.get('hasZ'):
        raise ValueError('archive no longer advertises Z')
    write_json(RAW / 'layer10.json', metadata)
    pl = places(root, dtm)
    write_json(RAW / 'places.json', pl)
    ids = set()
    for k, b in enumerate(pl['boxes']):
        got = request({'f': 'json', 'where': WHERE, 'geometry': ','.join(map(str, b)), 'geometryType': 'esriGeometryEnvelope',
                       'inSR': 5514, 'spatialRel': 'esriSpatialRelIntersects', 'returnIdsOnly': 'true'})
        if 'objectIds' not in got:
            raise ValueError(f'box {b}: no ID list in the answer')
        ids.update(got['objectIds'] or [])
        if len(ids) > limit:
            raise SystemExit(f'over {limit} lines after {k + 1} of {len(pl["boxes"])} boxes: not fetched (--limit)')
        if k % 25 == 24:
            print(f'archive lines: {k + 1}/{len(pl["boxes"])} boxes, {len(ids)} lines', flush=True)
        time.sleep(PAUSE)
    wanted = sorted(ids)
    write_json(RAW / 'ids.json', {'objectIds': wanted})
    print(f'archive lines: {len(wanted)} lines in {len(pl["boxes"])} boxes', flush=True)
    pages = []
    for offset in range(0, len(wanted), BATCH):
        batch = wanted[offset:offset + BATCH]
        query = {'f': 'json', 'objectIds': ','.join(map(str, batch)), 'outFields': '*', 'outSR': 5514,
                 'returnGeometry': 'true', 'returnZ': 'true'}
        name = f'page-{offset // BATCH:03}.json'
        if not (RAW / name).exists():  # (a stopped fetch goes on: the IDs are sorted, a page is its batch)
            page = request(query)
            if page.get('exceededTransferLimit'):
                raise ValueError('archive truncated an explicit ID batch')
            if sorted(f['attributes']['OBJECTID'] for f in page.get('features', [])) != batch:
                raise ValueError('archive did not return the requested ID batch exactly')
            if not page.get('hasZ') or page['spatialReference'].get('latestWkid', page['spatialReference'].get('wkid')) != 5514:
                raise ValueError('archive response lacks EPSG:5514 and Z')
            write_json(RAW / name, page)
            time.sleep(PAUSE)
        else:
            page = json.loads((RAW / name).read_text(encoding='utf-8'))
            if sorted(f['attributes']['OBJECTID'] for f in page.get('features', [])) != batch:
                raise ValueError(f'{name} is of another ID list: remove raw/dtmp-lines/page-*.json and fetch again')
        pages.append({'file': name, 'sha256': sha(RAW / name), 'query': query})
        if (offset // BATCH) % 10 == 9:
            print(f'archive lines: {offset + len(batch)}/{len(wanted)}', flush=True)
    for old in RAW.glob('page-*.json'):
        if old.name not in {p['file'] for p in pages}:
            old.unlink()
    write_json(RAW / 'provenance.json', {
        'layer': LAYER, 'query_url': LAYER + '/query', 'acquired': datetime.now(timezone.utc).isoformat(), 'where': WHERE,
        'codes': {str(k): v for k, v in sorted(CODES.items())},
        'licence': 'CC BY 4.0, datový podklad © IPR Praha; IPR download-service terms I.8 (raw/dtm-di/terms.pdf)',
        'archive_period': 'DTMP operation ended 2024-06-30; record dates retained individually',
        'places': 'places.json', 'places_sha256': sha(RAW / 'places.json'),
        'ids_sha256': sha(RAW / 'ids.json'), 'pages': pages})
    return len(wanted)


def checked(raw=RAW):
    """The snapshot's provenance, each file checked against its hash there."""
    provenance = json.loads((raw / 'provenance.json').read_text(encoding='utf-8'))
    for name, key in (('ids.json', 'ids_sha256'), ('places.json', 'places_sha256')):
        if sha(raw / name) != provenance[key]:
            raise ValueError(f'{raw / name}: source hash mismatch')
    for page in provenance['pages']:
        if sha(raw / page['file']) != page['sha256']:
            raise ValueError(f'{raw / page["file"]}: source hash mismatch')
    return provenance


def parse(raw=RAW):
    """The lines, in the city's frame with the archive's heights (Bpv): [{"id", "code", "kind" (CODES), "changed" (the
    record's last date, ms), "coords": [(x, y, z or None)]}], a path each. A line of a code not asked, or one twice,
    stops the read: the pages are not what the provenance says."""
    from geo import Frame
    provenance = checked(raw)
    ids = json.loads((raw / 'ids.json').read_text(encoding='utf-8'))['objectIds']
    F, seen, out = Frame(), set(), []
    for page in provenance['pages']:
        for feature in json.loads((raw / page['file']).read_text(encoding='utf-8'))['features']:
            at = feature['attributes']
            if at['OBJECTID'] in seen or at['CTMTP_KOD'] not in CODES:
                raise ValueError('duplicate archive line or a code not asked')
            seen.add(at['OBJECTID'])
            for path in feature.get('geometry', {}).get('paths', []):
                x, y = F.from_jtsk([v[0] for v in path], [v[1] for v in path])
                out.append({'id': at['OBJECTID'], 'code': at['CTMTP_KOD'], 'kind': CODES[at['CTMTP_KOD']],
                            'changed': at.get('DAT_ZMENA') or at.get('DAT_VZNIK'),
                            'coords': [(float(a), float(b), v[2] if len(v) > 2 else None) for a, b, v in zip(x, y, path)]})
    if sorted(seen) != sorted(ids):
        raise ValueError('archive pages do not match the ID inventory')
    return out


def lines(raw=RAW):
    """parse(), kept per machine by the snapshot's provenance (tools/dtmp_tracks.py kept)."""
    from dtmp_tracks import kept
    checked(raw)
    return kept('dtmp-lines', [sha(raw / 'provenance.json')], lambda: parse(raw), code=('dtmp_lines.py',))


def report(ls):
    import math
    rows = {}
    for ln in ls:
        r = rows.setdefault((ln['code'], ln['kind']), [0, 0.0, 0, 0])
        c = ln['coords']
        r[0] += 1
        r[1] += sum(math.dist(p[:2], q[:2]) for p, q in zip(c, c[1:]))
        r[2] += len(c)
        r[3] += sum(1 for p in c if p[2] is not None and p[2] > 100)
    return rows


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--places', action='store_true', help='print what would be asked; nothing is fetched')
    ap.add_argument('--fetch', action='store_true', help='ask the archive (on the maintainer\'s word)')
    ap.add_argument('--limit', type=int, default=LIMIT)
    ap.add_argument('--decks', help='the built survey file whose made decks are asked round too (data/city.dtm.json)')
    args = ap.parse_args()
    if args.places:
        pl = places(dtm=args.decks)
        print(f'{len(pl["boxes"])} boxes, {pl["m2"] / 1e6:.2f} km2, round {pl["ways"]}')
        return 0
    if args.fetch:
        acquire(limit=args.limit, dtm=args.decks)
    if not (RAW / 'provenance.json').exists():
        print('raw/dtmp-lines is not in this snapshot (python -P -E tools/dtmp_lines.py --fetch, on the maintainer\'s word)')
        return 1
    ls = lines()
    print(f'{len(ls)} lines of {len(json.loads((RAW / "places.json").read_text(encoding="utf-8"))["boxes"])} boxes '
          f'(acquired {checked()["acquired"][:10]})')
    for (code, kind), (n, m, pts, withz) in sorted(report(ls).items()):
        print(f'  {code} {kind:14} {n:7d} lines {m / 1000:8.1f} km, {withz}/{pts} points with a height')
    return 0


if __name__ == '__main__':
    sys.exit(main())
