# SPDX-License-Identifier: AGPL-3.0-or-later
"""The names of the streets along the city's tracks and of the city's quarters, for a place's name on the page (#1107).

    python -P -E tools/city_names.py        # writes data/city.names.json

Review mode on the city's tiles (src/cityMain.js) has no line's roads to name a place by. From OSM's local extract:
`streets`, every named highway way with a point within REACH m of a track edge of the city's graph ({n: name, p:
[[x, y], ...]}, as a line's `roads` carry them), and `places`, OSM's place nodes of a suburb, a quarter or a
neighbourhood ({n, kind, x, y}): a point's quarter is the nearest of them, a name to find the place by, not a boundary.
"""
import json
import sys
from pathlib import Path

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_graph  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'city.names.json'
REACH = 120.0   # m from a track: the streets a place on or beside the tracks is named by
PLACES = ('suburb', 'quarter', 'neighbourhood')


def streets(ways, xy_of, tracks, reach=REACH):
    """[{n, p}] of the named ways (Overpass elements) with a point within `reach` of a track (shapely lines)."""
    tree = shapely.STRtree(tracks)
    out = []
    for w in ways:
        name = (w.get('tags') or {}).get('name')
        geom = w.get('geometry') or []
        if not name or len(geom) < 2:
            continue
        p = [xy_of(g['lat'], g['lon']) for g in geom]
        line = shapely.LineString(p)
        if any(tracks[int(k)].distance(line) <= reach for k in tree.query(line.buffer(reach))):
            out.append({'n': name, 'p': [[round(x, 1), round(y, 1)] for x, y in p]})
    return out


def places(nodes, xy_of):
    """[{n, kind, x, y}] of the place nodes that name a part of the city."""
    out = []
    for n in nodes:
        t = n.get('tags') or {}
        if t.get('place') in PLACES and t.get('name'):
            x, y = xy_of(n['lat'], n['lon'])
            out.append({'n': t['name'], 'kind': t['place'], 'x': round(x, 1), 'y': round(y, 1)})
    return sorted(out, key=lambda q: (q['n'], q['x'], q['y']))


def build(root=ROOT):
    import geo
    import osm_local
    import sources
    graph = json.loads((root / 'data' / 'city.graph.json').read_text(encoding='utf-8'))
    F = geo.Frame()
    xy_of = lambda lat, lon: tuple(float(v) for v in F.xy(lat, lon))  # noqa: E731
    tracks = [shapely.LineString(track_graph.edge_points(graph, e)) for e in range(len(graph['edges']['a']))]
    st = streets(osm_local.ways(lambda t: 'highway' in t and 'name' in t), xy_of, tracks)
    pl = places(osm_local.nodes(lambda t: t.get('place') in PLACES), xy_of)
    prov = sources.stamp('city_names.py', {'streets': sources.entry('streets', [0, 0, len(st)], 'named ways')})
    return {'format': 1, 'graph': graph['build'], 'reach': REACH, 'streets': st, 'places': pl,
            'provenance': prov, 'attribution': sources.attribution(prov)}


def main():
    from atomic import replacing
    out = build()
    with replacing(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f"the city's names: {len(out['streets'])} named ways within {REACH:.0f} m of a track "
          f"({len({s['n'] for s in out['streets']})} names), {len(out['places'])} quarters; wrote {OUT.name}")


if __name__ == '__main__':
    main()
