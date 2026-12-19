# SPDX-License-Identifier: AGPL-3.0-or-later
"""Acquire and report district DI set 7, without importing it into the world (#61).

    python -P -E tools/dtm_di.py --fetch     # the districts not held yet, from upstream; stage raw/dtm-di/
    python -P -E tools/dtm_di.py             # offline, from the snapshot; JSON -> reports/dtm-di.json

District selection: every district the city's tram ways cross (OSM's, depots and sidings included: the track graph
is the whole network's, #715) and both paths of the five built lines, by the administrative boundaries of the pinned
local OSM extract. The provider currently lists JVF ZIPs for DI, not the ZPS GPKG packages.
Publishing a source snapshot remains a separate, user-approved snapshot.py publish command.
"""
import argparse
from collections import Counter
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing
from geo import Frame, load_line

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'raw' / 'dtm-di'
LINES = (9, 17, 22, 23, 37)
CATALOGUE = 'https://geoportalpraha.cz/backend/selectmongo'
DATASET = '50DF58EE-2B3B-42B7-A414-3D2809159B8C'
DOWNLOADS = 'https://geoportalpraha.cz/api/get-dtm-download-metadata?code=07'
BASE = 'https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/'
POLICY = 'https://geoportalpraha.cz/backend/getdokument/1'
NS = {'obj': 'objtyp', 'atr': 'atr', 'cmn': 'cmn', 'di': 'dopinf',
      'gml': 'http://www.opengis.net/gml/3.2'}
FLAGS = ('NeuplnaData', 'TridaPresnostiPoloha', 'TridaPresnostiVyska',
         'ZpusobPorizeniDI', 'UrovenUmisteniObjektuDI')
# An object's record: ZaznamObjektu in JVF 1.4.3, ZaznamObjektuRefV in 1.5.0.2 (#980: the first 1.5.0.2 export, state
# 2026-11-30, holds the same objects under the new name, its attribute groups in the object type's namespace and its
# geometry in a cmn:Linie3D wrapper, which './/gml:LineString' and './/atr:…' reach through).
RECORDS = ('ZaznamObjektu', 'ZaznamObjektuRefV')


def records(layer):
    """A layer's object records, by their local name (RECORDS). A layer whose ZaznamyObjektu holds elements of another
    name raises: a renamed record would otherwise read as a layer with no objects (#980)."""
    if layer is None:
        return []
    out = [el for el in layer.iter() if el.tag.rsplit('}', 1)[-1] in RECORDS]
    other = {rec.tag for box in layer.iter() if box.tag.rsplit('}', 1)[-1] == 'ZaznamyObjektu'
             for rec in box if rec.tag.rsplit('}', 1)[-1] not in RECORDS}
    if other and not out:
        raise ValueError(f'{layer.tag}: records of unknown element {sorted(other)}; expected one of {RECORDS} (#980)')
    return out


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with replacing(path, 'w', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def districts(lines=LINES, buffer=0.0, network=False, paths=None, extra=None):
    """Intersect complete line segments (including pathBack), not sampled points or bounding boxes;
    with a buffer, the corridor around them (the ZPS street survey's, dtm_packages.CORRIDOR). With network, also
    every district OSM's tram ways cross by over a metre (DI's: Praha 15's and Štěrboholy's depots and yards,
    Slivenec's line, a spur in Zličín were missing with the five lines', #715). `paths` ({name: geometry in the
    city frame}) stands in for the lines' files: the city's steps give the graph's tracks, and read no line's file
    (one a rebuild writes after them, so that a second rebuild ran them again, #1208)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    if paths is None:
        frame = Frame()
        paths = {}
        for line in lines:
            data = load_line(line)
            if data.get('frame') != {'crs': 'EPSG:5514', 'origin': list(frame.to_jtsk(0, 0))}:
                raise ValueError(f'line {line}: rebuild in the city frame first')
            paths[line] = unary_union([LineString([p[:2] for p in data[key]])
                                       for key in ('path', 'pathBack') if data.get(key)])
        rows = _rail_districts(paths, buffer, network)
    else:
        rows = _city_districts(paths, buffer, network)
    # A boundary tile can straddle Prague. Only actual rail paths must be wholly covered.
    found = []
    for district, needed, poly in rows:
        if extra is not None and poly.intersects(extra):
            district = dict(district, lines=[*district["lines"], "extra tiles"])
        if needed or district["lines"]:
            found.append(district)
    return sorted(found, key=lambda d: d['code'])


def _city_districts(paths, buffer, network):
    """Keep all 57 polygons, including ones no track touches, for later PID expansions."""
    import city_cache
    import geo
    import osm_local
    import shapely
    import stepcache

    folder = city_cache.directory("survey-districts")
    if not folder:
        return _rail_districts(paths, buffer, network)
    packages = stepcache.versions(["osmium"])
    store = city_cache.Store(folder, ("dtm_di", "geo", "osm_local"),
                             [geo.pyproj.__version__, geo.pyproj.proj_version_str, packages])
    key = store.key(city_cache.file_hash(osm_local.PRAHA), sha(Path(geo.GRID_DIR) / geo.GRID),
                    buffer, network, [(name, hashlib.sha256(path.wkb).hexdigest()) for name, path in paths.items()])
    body = store.get(key)
    if body is not None:
        stepcache.reused_reads({"packages": packages}, ROOT)
        return [(d, needed, shapely.from_wkb(bytes.fromhex(poly))) for d, needed, poly in json.loads(body)]
    rows = _rail_districts(paths, buffer, network)
    store.put(key, json.dumps([(d, needed, poly.wkb_hex) for d, needed, poly in rows]).encode())
    return rows


def _rail_districts(paths, buffer, network):
    import osmium
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    from osm_local import PRAHA, relations

    frame = Frame()
    areas = {line: path.buffer(buffer) if buffer else path for line, path in paths.items()}
    tram = None
    if network:
        from osm_local import ways as osm_ways
        tram = []
        for w in osm_ways(lambda t: t.get('railway') == 'tram'):
            x, y = frame.xy([g['lat'] for g in w['geometry']], [g['lon'] for g in w['geometry']])
            tram.append(LineString(zip(x, y)))
        tram = unary_union(tram)
    rels = relations(lambda t: t.get('admin_level') == '9' and 'ref:cobe' in t
                     and t.get('name', '').startswith('Praha'))
    if len(rels) != 57:
        raise ValueError(f'expected all 57 Prague districts in the pinned extract, found {len(rels)}')
    ids = {m['ref'] for r in rels for m in r['members'] if m['type'] == 'way'}
    ways = {}
    for way in osmium.FileProcessor(PRAHA, osmium.osm.NODE | osmium.osm.WAY).with_locations():
        if way.is_way() and way.id in ids:
            x, y = frame.xy([n.location.lat for n in way.nodes], [n.location.lon for n in way.nodes])
            ways[way.id] = LineString(zip(x, y))
    if ids - ways.keys():
        raise ValueError('district boundary ways missing from the pinned extract')
    rows = []
    for rel in rels:
        members = rel['members']
        outer = [ways[m['ref']] for m in members if m['type'] == 'way' and m['role'] == 'outer']
        inner = [ways[m['ref']] for m in members if m['type'] == 'way' and m['role'] == 'inner']
        poly = unary_union(list(polygonize(outer))).difference(unary_union(list(polygonize(inner))))
        if poly.is_empty or not poly.is_valid:
            raise ValueError(f"invalid district boundary: {rel['tags']['name']}")
        hits = [line for line, area in areas.items() if poly.intersects(area)]
        district = {'code': rel['tags']['ref:cobe'], 'name': rel['tags']['name'],
                    'lines': hits, 'osm_relation': rel['id']}
        needed = not hits and tram is not None and poly.intersection(tram).length > 1.0
        rows.append((district, needed, poly))
    coverage = unary_union([poly for _, _, poly in rows])
    for line, path in paths.items():
        missing = path.difference(coverage).length
        if missing > 0.01:
            raise ValueError(f'line {line}: {missing:.2f} m outside district coverage')
    return rows


def get(url, body=None):
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                     headers={'Content-Type': 'application/json'} if body else {})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def acquire(selected, day=None):
    """The JVF package of every selected district not held yet, at the index's newest state: its size checked against
    the index, the ZIP tested, its URL, state and hash added to provenance.json after each package (a run that stops
    keeps what it fetched). A first acquisition also keeps the dataset's catalogue record and the provider's terms;
    a later one keeps the index it read as catalogue-<day>.json beside them and leaves the held packages as they are,
    so districts of different states stand side by side (2026-11-30: the index listed only 2026-09-30, the held
    packages were 2026-10-31's and their paths answered 404; #715)."""
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / 'provenance.json'
    first = not path.exists()
    prov = json.loads(path.read_text(encoding='utf-8')) if not first else {
        'packages': [], 'terms_url': POLICY,
        'licence_basis': 'IPR provision rules I.8: CC BY 4.0 for download services; '
                         'catalogue openData=false retained in catalogue.json'}
    held = {p['code'] for p in prov['packages']}
    wanted = [d for d in selected if d['code'] not in held]
    if not wanted:
        print(f'every district held ({len(held)})')
        return
    catalogue = json.loads(get(DOWNLOADS))
    index = None
    if first:
        metadata = json.loads(get(CATALOGUE, {'id': DATASET}))
        write_json(RAW / 'catalogue.json', {'metadata_url': CATALOGUE, 'metadata_body': {'id': DATASET},
                                          'metadata': metadata, 'downloads_url': DOWNLOADS,
                                          'downloads': catalogue})
        # Capture the provider's terms alongside the ambiguous catalogue flag, not a guessed licence.
        for name, url in [('terms.pdf', POLICY), ('access.html',
                'https://portal.dtm-praha-sck.cz/poskytovani-dat/zpusoby-poskytovani-prazskych-dat-dtm')]:
            with replacing(RAW / name, 'wb') as f:
                f.write(get(url))
    else:
        index = f'catalogue-{day or date.today().isoformat()}.json'
        write_json(RAW / index, {'downloads_url': DOWNLOADS, 'downloads': catalogue})
    for district in wanted:
        entries = [f for row in catalogue for f in row['formats']
                   if f['obec_kod'] == district['code'] and f['format'] == 'JVF']
        if not entries:
            raise ValueError(f"no JVF package: {district['name']}")
        e = max(entries, key=lambda e: e['platnost'])
        name = e['soubor_nazev']
        if Path(name).name != name or not name.endswith('_DI.jvf.zip'):
            raise ValueError(f'unexpected package name: {name}')
        url = BASE + e['kod_stazeni']
        content = get(url)
        if len(content) != int(e['velikost']):
            raise ValueError(f'{name}: download size differs from catalogue')
        with replacing(RAW / name, 'wb') as f:
            f.write(content)
        with zipfile.ZipFile(RAW / name) as z:
            if z.testzip():
                raise ValueError(f'{name}: corrupt ZIP')
        entry = district | {'file': name, 'url': url, 'state': e['platnost'], 'sha256': sha(RAW / name)}
        if index:
            entry['catalogue'] = index
        prov['packages'] = sorted(prov['packages'] + [entry], key=lambda p: p['code'])
        write_json(path, prov)
        print(f"downloaded {district['name']}: {len(content):,} bytes", flush=True)


def classify_z(values):
    import math
    if not values or any(not math.isfinite(v) for v in values):
        return 'missing_or_nonfinite'
    if all(v == 0 for v in values):
        return 'zero'
    return 'mixed' if any(v == 0 for v in values) else 'numeric'


def package_report(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith('.xml')]
        if len(names) != 1:
            raise ValueError(f'{path}: expected one JVF XML')
        root = ET.fromstring(z.read(names[0]))
    if root.findtext('.//di:TypDatoveSady', namespaces=NS) != '7':
        raise ValueError(f'{path}: not DI set 7')
    layers = {}
    for kind in ('OsaKolejeTramvajoveDrahy', 'OsaTramvajoveDrahy'):
        layer = root.find(f'.//obj:{kind}', NS)
        recs = records(layer)
        zcounts, flags, dates = Counter(), {f: Counter() for f in FLAGS}, {}
        for record in recs:
            lists = record.findall('.//gml:posList', NS)
            values = []
            for line in record.findall('.//gml:LineString', NS):
                if line.get('srsName') != 'EPSG:5514' or line.get('srsDimension') != '3':
                    raise ValueError(f'{path}: expected EPSG:5514 3D track geometry')
            for pos in lists:
                coords = [float(v) for v in (pos.text or '').split()]
                if len(coords) % 3:
                    raise ValueError(f'{path}: invalid 3D position list')
                values.extend(coords[2::3])
            zcounts[classify_z(values)] += 1
            for field in FLAGS:
                flags[field][record.findtext('.//atr:' + field, default='missing', namespaces=NS)] += 1
            for field in ('DatumVkladu', 'DatumZmeny'):
                value = record.findtext('.//atr:' + field, namespaces=NS)
                if value:
                    dates.setdefault(field, []).append(value)
        layers[kind] = {'features': len(recs), 'z': dict(sorted(zcounts.items())),
                        'flags': {k: dict(sorted(v.items())) for k, v in flags.items()},
                        'dates': {k: {'min': min(v), 'max': max(v)} for k, v in dates.items()}}
    if not any(v['features'] for v in layers.values()):
        raise ValueError(f'{path}: neither expected tram layer has records; check the JVF schema')
    return {'jvf': root.findtext('.//cmn:VerzeJVFDTM', namespaces=NS),
            'state': root.findtext('.//di:DatumPlatnosti', namespaces=NS), 'layers': layers}


def report(selected):
    provenance = json.loads((RAW / 'provenance.json').read_text(encoding='utf-8'))
    packages = {p['code']: p for p in provenance['packages']}
    rows = []
    for district in selected:
        entry = packages[district['code']]
        path = RAW / entry['file']
        if sha(path) != entry['sha256']:
            raise ValueError(f'{path}: hash differs from provenance')
        result = package_report(path)
        if datetime.fromisoformat(result['state']) != datetime.fromisoformat(entry['state']):
            raise ValueError(f'{path}: XML date differs from catalogue')
        rows.append(district | result | {'file': entry['file'], 'sha256': entry['sha256']})
        tracks = result['layers']['OsaKolejeTramvajoveDrahy']
        print(f"{district['name']:18} {district['code']} lines={district['lines']} "
              f"tracks={tracks['features']} Z={tracks['z']}")
    return {'lines': list(LINES), 'districts': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='refresh source files from the provider')
    parser.add_argument('--output', type=Path, default=ROOT / 'reports' / 'dtm-di.json')
    args = parser.parse_args()
    selected = districts(network=True)
    if args.fetch:
        acquire(selected)
    write_json(args.output, report(selected))
    print(f'Report: {args.output}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
