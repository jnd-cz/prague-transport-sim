# SPDX-License-Identifier: AGPL-3.0-or-later
"""The feature layer (#14): every placed object round the city's tracks as one record, data/city.features.json.

    python -P -E tools/features.py --line 17                 # a line's file, for a comparison: no build reads it (#1145)
    python -P -E tools/features.py --line 17 --geojson OUT   # the records as GeoJSON (EPSG:5514), for a review; no game input
    python -P -E tools/features.py --city                    # data/city.features.json: round every track of the graph (#973)
    python -P -E tools/features.py --city --check            # the written city file against each built line's

A record: `id` (the source's own, the same on every line that sees the object), `kind`, `x`, `y` (the city frame, m),
`heading` (compass degrees, clockwise from north, the way the object's front, its model's +Z, faces) with `headingFrom`
(what decided it), `mount` (ground, wall), `source` (a level of tools/sources.py's furniture chain), and what the
kind's source knows beside (a shelter's footprint and stop). A height only where the source has one: the game stands
the rest on its ground. The model is the kind's (src/features.js); a record names a `variant` only where it differs.

The file holds the records in groups, one per kind, source and mount, column by column (`records()` gives them
back): a line has some 20,000 of them. Sources, in the furniture chain's order (tools/sources.py): the maintainer's
facts (data/truth.json `features`: a record moved, turned, dropped or given its model by its id, or an object the
sources lack), the archive survey's points (raw/dtmpoints, fetched by tools/dtm_points.py), the surveyed shelter
footprints (data/lineN.dtm.json, tools/zps_shelters.py) and holes in its sidewalks, its railings along stop platforms
(raw/dtm's KR packages, as IPR's railing modules), OSM's nodes of the kinds the survey does not record (benches, waste
baskets, bicycle parking, bollards, post boxes, advertising columns; the snapshot's extract), and what stands by the
game's rules: the catenary's poles and wall rosettes (tools/catenary.py, which reads data/lineN.geo.json's retaining
walls). The design: docs/decisions/2026-11-28-feature-layer.md.

**The city's** (`--city`, #973, #715 step 4): the same records round every track of the city's graph, once, from the
city's files in a line's place (`city_place`): the graph's edges as the tracks, the roads round them (tools/city_osm.py),
the city's platforms and survey (data/city.platforms.json, data/city.dtm.json), OSM's nodes within CORRIDOR of a track,
the survey's railings of the districts raw/dtm/ holds. The archive survey's points are raw/dtmpoints/city.json where
that is fetched, else the lines' answers together (`city_points`): the objects along the five lines only, and the
file says so (`points`). The catenary's supports stand by the rule along the graph's edges, not a line's route
(tools/catenary.py `city_records`), so they are the city's own and not a line's. `--check` reads each built line's file
against it: a record of a line is in the city's with its id, kind and place, or listed with what differs.
"""
import argparse
import collections
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves it out)
import sources  # noqa: E402
from atomic import replacing  # noqa: E402
from geo import ORIGIN, ROOT  # noqa: E402

VERSION = 1

# the archive survey's point codes (DTMP ctmtp_kod) we keep, and the kind each is
DTMP = {
    605250: 'signal', 605251: 'signal_on_building', 605161: 'light_signal',
    605240: 'stop_sign', 605241: 'stop_sign_on_building',
    606010: 'pole', 706010: 'pole_low_voltage', 606021: 'lattice_mast',
    606560: 'light_on_pole', 606570: 'decorative_light_on_pole', 606561: 'light_on_building',
    605270: 'traffic_sign', 605280: 'warning_beacon', 606780: 'clock',
    # street detail (ground covers and small furniture)
    106200: 'manhole', 406081: 'manhole', 306081: 'manhole', 506081: 'manhole', 606081: 'manhole', 706081: 'manhole', 206081: 'manhole', 106081: 'manhole',
    106300: 'gutter_inlet', 406130: 'hydrant_cap', 406120: 'hydrant', 406140: 'valve_cap', 306140: 'valve_cap',
    736750: 'phone_booth', 606650: 'transformer', 408170: 'fountain',
}
WALL = {'signal_on_building', 'stop_sign_on_building', 'light_on_building'}  # (the survey's "on a building" codes)
ADS_LAYER = 'DTMP_CUR_TMISZNAK_ADS_B'  # the archive's second point layer (tools/city_points.py): its objects are numbered apart
# one shaft is often recorded twice, under two networks' codes: one cover per MERGE m (each way) of a kind
MERGED = {'manhole', 'gutter_inlet', 'hydrant_cap', 'hydrant', 'valve_cap'}
MERGE = 0.3
# the archive's two layers hold many objects twice (of the second layer's lights on poles round the city's tracks 13,966
# of 39,420 lie within 0.1 m of a first-layer one, 23,101 within 1 m; of its manholes 25,342 of 44,176 within 0.5 m and
# 506 more within 1 m, #973): a second-layer point this near a first-layer one of its kind is that object
TWIN, TWIN_COVER = 1.0, 0.5  # m: a standing object (a light is recorded at its lamp or at its pole); a cover
STREET = {'gutter_inlet'}  # (kinds that lie along the nearest street)
CELL = 20.0  # m: the street segments are looked up by their middle's cell, the cell around a point and its eight neighbours
# (a group's columns beside id and xy, where any record has one; headingFrom is one value for the group where all its
# headings came one way, else a column too)
COLUMNS = ('heading', 'z', 'length', 'width', 'stop', 'variant', 'bench', 'capacity', 'fixed', 'edge', 'span', 'side', 'lat', 'also',
           'label', 'on', 'ids', 'ties', 'style',   # (a surveyed support's number, NB n or ÚD n; a light's support; the
                                                    # records it is, #277; an air node's two points its wire runs to,
                                                    # #1174; a support's style, tools/catenary.py styles, #1234)
           'web', 'line', 'ends', 'tied', 'holds')  # (a junction's web and its ropes: tools/overhead_webs.py, #1234)

# OSM's nodes of the kinds the survey does not record (docs/research/osm2world/objects.md, idea 1): the kind of a node's
# tags, None for the rest. Ways (a row of bollards, a guard rail) are not read yet.
OSM_KINDS = ('bench', 'waste_basket', 'bicycle_parking', 'post_box', 'bollard', 'advertising_column')


def osm_kind(t):
    a = t.get('amenity')
    if a in ('bench', 'waste_basket', 'bicycle_parking', 'post_box'):
        return a
    if t.get('barrier') == 'bollard':
        return 'bollard'
    if t.get('advertising') == 'column':
        return 'advertising_column'
    return None


# (kinds whose front faces the nearest way when OSM gives no direction; a bicycle parking's stands stand at right angles
# to it, src/furniture.js)
FACING = {'bench', 'waste_basket', 'post_box', 'bicycle_parking'}
REACH = 15.0  # m: a way further than this turns nothing
POINTS = 'N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW'.split()


def direction(v):
    """OSM's `direction` as compass degrees: a number, or a point of the compass (N, NNE …); None for the rest
    (forward, backward, ranges)."""
    if v is None:
        return None
    v = v.strip().upper()
    if v in POINTS:
        return POINTS.index(v) * 22.5
    try:
        return float(v) % 360
    except ValueError:
        return None


def osm_points(nodes, to_xy, inside):
    """OSM's nodes (osm_local.nodes) as records: the kinds osm_kind names, inside(lat, lon) the line's corridor. A
    `direction` the node has is its heading; `support` a wall or a pole is its mount; a bench without a backrest and a
    bicycle parking's type are the variant, its capacity kept."""
    out = []
    for el in nodes:
        t = el.get('tags', {})
        kind = osm_kind(t)
        if not kind or not inside(el['lat'], el['lon']):
            continue
        x, y = to_xy(el['lat'], el['lon'])
        sup = t.get('support')
        o = {'id': f"osm:node/{el['id']}", 'kind': kind, 'x': round(x, 2), 'y': round(y, 2), 'source': 'osm',
             'mount': 'wall' if sup == 'wall' else 'pole' if sup in ('pole', 'street_lamp', 'lamp') else 'ground'}
        if (h := direction(t.get('direction'))) is not None:
            o['heading'], o['headingFrom'] = round(h, 1), 'osm'
        if kind == 'bench' and t.get('backrest') == 'no':
            o['variant'] = 'backless'
        if kind == 'bicycle_parking':
            if t.get('bicycle_parking'):
                o['variant'] = t['bicycle_parking']
            if (t.get('capacity') or '').isdigit():
                o['capacity'] = int(t['capacity'])
        out.append(o)
    return out


def facing_ways(recs, roads, kinds=FACING, reach=REACH):
    """The heading of the kinds that face a way, where nothing gave one: towards the nearest point of a footway or a
    carriageway (line.json's roads) within `reach` (in place)."""
    grid = {}
    for r in roads:
        for a, b in zip(r['p'], r['p'][1:]):
            grid.setdefault((math.floor((a[0] + b[0]) / 2 / CELL), math.floor((a[1] + b[1]) / 2 / CELL)), []).append((a, b))
    for o in recs:
        if o['kind'] not in kinds or o.get('heading') is not None:
            continue
        best = None
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for a, b in grid.get((math.floor(o['x'] / CELL) + gx, math.floor(o['y'] / CELL) + gy), ()):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    t = max(0.0, min(1.0, ((o['x'] - a[0]) * dx + (o['y'] - a[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
                    px, py = a[0] + dx * t, a[1] + dy * t
                    d = math.hypot(px - o['x'], py - o['y'])
                    if d > 0.05 and d <= reach and (best is None or d < best[0]):
                        best = (d, px, py)
        if best:
            o['heading'] = round(math.degrees(math.atan2(best[1] - o['x'], best[2] - o['y'])) % 360, 1)
            o['headingFrom'] = 'way'
    return recs


# A fact over the layer (data/truth.json `features` `facts`): `id` a record's (its place where the source gave it
# recorded in `was`), or `truth:<name>` for an object the sources lack (with `kind`, `x`, `y`); what it sets: `x`, `y`
# (moved), `heading` (turned), `drop` (the source's record is not there), `variant` (its model), `bench` (a shelter's
# bench where its model has one: `compact`, src/shelters.js compactBench), and its `source`.
NEAR = 0.5  # m: the source gives the fact's place (matches)
SAME = 0.05  # m: the source's place is what it was when the fact was recorded
TURN = 5.0  # degrees: the source gives the fact's heading
SEEN = 2.0  # m: an object the sources lacked is there now, of its kind
CORRIDOR = 60.0  # m: a fact belongs to a line whose path passes this near its place


def _turn(a, b):
    return abs((a - b + 180) % 360 - 180)


def near_paths(paths, r=CORRIDOR):
    """A function (x, y) -> whether a point lies within r of the polylines."""
    grid = {}
    for p in paths:
        for a, b in zip(p, p[1:]):
            for gx in range(math.floor(min(a[0], b[0]) / r), math.floor(max(a[0], b[0]) / r) + 1):
                for gy in range(math.floor(min(a[1], b[1]) / r), math.floor(max(a[1], b[1]) / r) + 1):
                    grid.setdefault((gx, gy), []).append((a, b))

    def near(x, y):
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for a, b in grid.get((math.floor(x / r) + gx, math.floor(y / r) + gy), ()):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
                    if math.hypot(a[0] + dx * t - x, a[1] + dy * t - y) <= r:
                        return True
        return False
    return near


def apply_facts(recs, facts, near):
    """The facts whose place lies near(x, y) the line, over the records: (the records, each fact's state, as
    tools/sources.py fact_state says it: holds, matches, changed). A record a fact touched names what it set (`fixed`)."""
    by = {o['id']: o for o in recs}
    dropped, added, states = set(), [], []
    for f in facts:
        was = f.get('was') or {}
        at = (f['x'], f['y']) if 'kind' in f else (was.get('x'), was.get('y'))
        if at[0] is None or not near(*at):
            continue
        o, parts = by.get(f['id']), []
        if 'kind' in f:  # (an object the sources lack: matches once a source has one of its kind there)
            there = any(p['kind'] == f['kind'] and math.dist((p['x'], p['y']), at) < SEEN for p in recs)
            parts.append('matches' if there else 'holds')
            o = {'id': f['id'], 'kind': f['kind'], 'x': f['x'], 'y': f['y'], 'mount': f.get('mount', 'ground'), 'source': 'truth'}
            for c in ('heading', 'variant', 'bench', 'z', 'length', 'width', 'stop', 'capacity'):
                if c in f:
                    o[c] = f[c]
            if 'heading' in f:
                o['headingFrom'] = 'truth'
            o['fixed'] = 'added'
            added.append(o)
        elif o is None:
            parts.append('matches' if f.get('drop') else 'changed')  # (gone from the source: dropped there too, or moved)
        else:
            src = math.dist((o['x'], o['y']), at)
            fixed = []
            if f.get('drop'):
                parts.append('holds' if src < SAME else 'changed')
                dropped.add(o['id'])
                fixed.append('drop')
            if 'x' in f:
                parts.append(sources.fact_state((f['x'], f['y']), at, (o['x'], o['y']),
                                                same=lambda a, b: math.dist(a, b) < NEAR, unchanged=lambda a, b: math.dist(a, b) < SAME))
                o['x'], o['y'] = f['x'], f['y']
                fixed.append('place')
            elif src >= SAME:
                parts.append('changed')  # (the fact's record moved in the source since it was recorded)
            if 'heading' in f:
                parts.append(sources.fact_state(f['heading'], was.get('heading'), o.get('heading'),
                                                same=lambda a, b: _turn(a, b) < TURN, unchanged=lambda a, b: _turn(a, b) < 0.5))
                o['heading'], o['headingFrom'] = f['heading'], 'truth'
                fixed.append('heading')
            for c in ('variant', 'bench'):  # (its model, and a shelter's bench where the model has one: `compact`)
                if c in f:
                    parts.append('matches' if o.get(c) == f[c] else 'holds')
                    o[c] = f[c]
                    fixed.append(c)
            o['fixed'] = ','.join(fixed)
        state = 'changed' if 'changed' in parts else 'matches' if parts and all(p == 'matches' for p in parts) else 'holds'
        states.append({'id': f['id'], 'state': state})
    return [o for o in recs if o['id'] not in dropped] + added, states


def path_boxes(path):
    """The line in pieces of ~800 m, each to be asked for as its bounding box (the archive survey's query,
    tools/dtm_points.py, and OSM's corridor here)."""
    boxes, cur, acc = [], [path[0]], 0.0
    for a, b in zip(path, path[1:]):
        acc += math.dist(a[:2], b[:2])
        cur.append(b)
        if acc > 800:
            boxes.append(cur)
            cur, acc = [b], 0.0
    if len(cur) > 1:
        boxes.append(cur)
    return boxes


def survey_points(raw, to_xy):
    """The archive survey's points as records. raw: raw/dtmpoints/lineN.json; to_xy(lat, lon) -> the city frame. A point
    of the archive's second layer (`layer`, the city's answer) has `dtmp:ads:` before its number."""
    out = []
    for f in raw['features']:
        kind = DTMP.get(f['attributes']['ctmtp_kod'])
        if not kind or 'geometry' not in f:
            continue
        x, y = to_xy(f['geometry']['y'], f['geometry']['x'])
        out.append({'id': f"dtmp:{'ads:' if f.get('layer') == ADS_LAYER else ''}{f['attributes']['objectid']}", 'kind': kind, 'x': round(x, 2), 'y': round(y, 2),
                    'mount': 'wall' if kind in WALL else 'ground', 'source': 'dtmpoints'})
    return out


ON_SUPPORT = 1.0  # m: an archive pole or a light this near a surveyed overhead line pole is that pole, or stands on it
LIGHTS = ('light_on_pole', 'decorative_light_on_pole')


def on_supports(recs, supports, r=ON_SUPPORT):
    """(kept, dropped count) of `recs`: the archive's poles (`pole`) within r m of a surveyed overhead line pole
    (`supports` from tools/catenary.py whose source is not the rule) are that pole: dropped, their ids in its `ids`; a light on a
    pole there stands on it: kept, `on` the support's id (#277: on line 17, 102 poles and 178 lights stood within
    0.5 m of one, the same place recorded twice)."""
    cells = {}
    for o in supports:
        if o['kind'] == 'catenary_pole' and o['source'] != 'rule:placement':
            cells.setdefault((math.floor(o['x']), math.floor(o['y'])), []).append(o)
    if not cells:
        return recs, 0
    kept, dropped = [], 0
    for o in recs:
        if o['kind'] in ('pole',) + LIGHTS:
            i, j = math.floor(o['x']), math.floor(o['y'])
            near = [p for di in (-1, 0, 1) for dj in (-1, 0, 1) for p in cells.get((i + di, j + dj), ())
                    if math.hypot(p['x'] - o['x'], p['y'] - o['y']) <= r]
            if near:
                sup = min(near, key=lambda p: math.hypot(p['x'] - o['x'], p['y'] - o['y']))
                if o['kind'] == 'pole':
                    sup.setdefault('ids', []).append(o['id'])
                    dropped += 1
                    continue
                o = {**o, 'on': sup['id']}
        kept.append(o)
    return kept, dropped


def twins(recs):
    """(kept, dropped count): the records without those of the archive's second layer (`dtmp:ads:`) that have a
    first-layer record of their kind within TWIN m (TWIN_COVER for a cover)."""
    first = {}
    for o in recs:
        if o['id'].startswith('dtmp:') and not o['id'].startswith('dtmp:ads:'):
            first.setdefault((o['kind'], math.floor(o['x']), math.floor(o['y'])), []).append(o)
    kept, dropped = [], 0
    for o in recs:
        if o['id'].startswith('dtmp:ads:'):
            r = TWIN_COVER if o['kind'] in MERGED else TWIN
            i, j = math.floor(o['x']), math.floor(o['y'])
            if any(math.hypot(p['x'] - o['x'], p['y'] - o['y']) <= r
                   for di in (-1, 0, 1) for dj in (-1, 0, 1) for p in first.get((o['kind'], i + di, j + dj), ())):
                dropped += 1
                continue
        kept.append(o)
    return kept, dropped


def merge(recs, kinds=MERGED, r=MERGE):
    """(kept, dropped count): of a kind in `kinds`, one record per r m each way, the first by (x, y)."""
    kept, cells, dropped = [], {}, 0
    for o in sorted(recs, key=lambda o: (o['kind'], o['x'], o['y'], o['id'])):
        if o['kind'] not in kinds:
            kept.append(o)
            continue
        i, j = math.floor(o['x'] / r), math.floor(o['y'] / r)
        near = (p for di in (-1, 0, 1) for dj in (-1, 0, 1) for p in cells.get((o['kind'], i + di, j + dj), ()))
        if any(abs(p['x'] - o['x']) < r and abs(p['y'] - o['y']) < r for p in near):
            dropped += 1
            continue
        cells.setdefault((o['kind'], i, j), []).append(o)
        kept.append(o)
    return kept, dropped


def street_bearing(roads):
    """A function (x, y) -> the compass bearing (degrees) of the nearest carriageway segment, None where none is near.
    roads: line.json's (`p` polyline, `c` a carriageway, `f` a footway)."""
    grid = {}
    for r in roads:
        if not r.get('c') or r.get('f'):
            continue
        for a, b in zip(r['p'], r['p'][1:]):
            grid.setdefault((math.floor((a[0] + b[0]) / 2 / CELL), math.floor((a[1] + b[1]) / 2 / CELL)), []).append((a, b))

    def bearing(x, y):
        best = None
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for a, b in grid.get((math.floor(x / CELL) + gx, math.floor(y / CELL) + gy), ()):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
                    d = math.hypot(a[0] + dx * t - x, a[1] + dy * t - y)
                    if best is None or d < best[0]:
                        best = (d, math.degrees(math.atan2(dx, dy)) % 360)
        return None if best is None else round(best[1], 1)
    return bearing


def along_streets(recs, roads, kinds=STREET):
    """The heading of the kinds that lie along a street: the nearest carriageway segment's (in place)."""
    bearing = street_bearing(roads)
    for o in recs:
        if o['kind'] in kinds and (b := bearing(o['x'], o['y'])) is not None:
            o['heading'], o['headingFrom'] = b, 'street'
    return recs


# A surveyed shelter's model of IPR's catalogue by its footprint (src/shelters.js; the page chose it at each start
# until #1058): over SHELTER_DOUBLE m long a double (P.7, with closed sides and no citylight, as the single P.3);
# narrower than SHELTER_NARROW, the mean of the catalogue's two depths (1.438 and 1.858 m), the narrow P.12 (no narrow
# double in the catalogue: the P.7, counted). Under 1 m long, or a metre wide or less, it is no shelter: 'none'. A
# fact's `variant` stays (data/truth.json `features`).
SHELTER_NARROW, SHELTER_DOUBLE = (1.438 + 1.858) / 2, 6.0


def shelter_model(length, width):
    if length < 1 or width <= 1:
        return 'none'
    if length >= SHELTER_DOUBLE:
        return 'P.7'
    return 'P.12' if width < SHELTER_NARROW else 'P.3'


def shelter_models(recs):
    """Each shelter record's `variant` where no fact names it; {the model: how many, 'narrow doubles': n}."""
    n = {}
    for o in recs:
        if o['kind'] != 'shelter':
            continue
        if not o.get('variant'):
            o['variant'] = shelter_model(o['length'], o['width'])
            if o['variant'] == 'P.7' and o['width'] < SHELTER_NARROW:
                n['narrow doubles'] = n.get('narrow doubles', 0) + 1
        n[o['variant']] = n.get(o['variant'], 0) + 1
    return n


def nearest_on(lines):
    """A function (x, y) -> the nearest point (x, y) on the polylines `lines` (of [x, y, ...] points), on their segments;
    None for none. A vertex is no stand-in: where a track's vertices stand far apart, the nearest one can be another
    track's behind the point (#1399: Kubánské náměstí A's shelter faced away from its track 3.9 m off)."""
    segs = [(a[:2], b[:2]) for t in lines for a, b in (zip(t, t[1:]) if len(t) > 1 else [(t[0], t[0])] if t else [])]
    if not segs:
        return None
    if len(segs) > 20000:  # (the city's tracks: the same point, the first of equals, found at once)
        import numpy as np
        A = np.array([a for a, _ in segs], float)
        AB = np.array([b for _, b in segs], float) - A
        L2 = np.maximum((AB ** 2).sum(1), 1e-12)

        def near(x, y):
            t = np.clip(((x - A[:, 0]) * AB[:, 0] + (y - A[:, 1]) * AB[:, 1]) / L2, 0, 1)
            qx, qy = A[:, 0] + AB[:, 0] * t, A[:, 1] + AB[:, 1] * t
            k = int(np.argmin((qx - x) ** 2 + (qy - y) ** 2))
            return float(qx[k]), float(qy[k])
        return near

    def near(x, y):
        best = None
        for (ax, ay), (bx, by) in segs:
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
            q = (ax + dx * t, ay + dy * t)
            d = (q[0] - x) ** 2 + (q[1] - y) ** 2
            if best is None or d < best[0]:
                best = (d, q)
        return best[1]
    return near


# Whose a shelter is (#889, read on the orthophoto at 53 of the 298): a tram platform's within TRAM_PLATFORM of its
# outline (from 2.5 to 5 m the same shelters turn), else a bus stop's, on a road whose centre line is within BUS_ROAD
# (from 12 to 30 m the same). `tram` False is no proof of a bus stop: some shelters named by a tram platform stand 3.6 to
# 6.6 m from its outline, and a bus stop's (Černý kůň C) 5.1 m, so no distance parts them. Those are right because the
# road by them lies on the track's side or none is within reach.
TRAM_PLATFORM, BUS_ROAD = 3.0, 20.0  # m


def shelters(footprints, tracks, roads=()):
    """The surveyed shelter footprints (dtm.json `shelters`) as records. The front faces where people board: of the two
    ways across the footprint's long side, the one towards the nearest point of `tracks` (polylines of [x, y]), on
    their segments (nearest_on). One away from every tram platform (`tram` False, hole_shelters) is a bus stop's: it
    faces the nearest of `roads` (where buses run) within BUS_ROAD, and a track only where there is none. A tram
    platform's faces its track though a road runs nearer behind it (#1399: Kubánské náměstí A, its track 3.9 m before
    it, the road's centre line 3.3 m behind); a bus stop's its road though a track runs nearer behind it (#889: Černý
    kůň C, the track 8.4 m behind over a wall, the road's centre line 10 m before)."""
    track, road = nearest_on(tracks), nearest_on(roads)
    out = []
    for s in footprints:
        along = math.radians(s['bearing'])  # (the long side, from the x axis)
        nx, ny = -math.sin(along), math.cos(along)
        at = (s['x'], s['y'])
        q = road(*at) if road and not s.get('tram', True) else None
        if q is None or math.dist(q, at) > BUS_ROAD:
            q = track(*at) if track else None
        if q and (q[0] - at[0]) * nx + (q[1] - at[1]) * ny < 0:
            nx, ny = -nx, -ny
        e, n = round((s['x'] + ORIGIN[0]) / 2) * 2, round((s['y'] + ORIGIN[1]) / 2) * 2  # (S-JTSK, to 2 m: no source ID)
        out.append({'id': f'shelter:zps:{e},{n}', 'kind': 'shelter', 'x': s['x'], 'y': s['y'],
                    'heading': round(math.degrees(math.atan2(nx, ny)) % 360, 1), 'headingFrom': 'footprint',
                    'mount': 'ground', 'source': 'zps', 'z': s['z'], 'length': s['length'], 'width': s['width'],
                    'stop': (s.get('stop') or {}).get('id')})
    return out


# A shelter's hole in the survey's sidewalks, squares and islands (tools/zps_shelters.py takes only the platforms'): IPR's
# single shelter is 4.04 x 1.86 m, its double 7.08 m long (src/shelters.js), and the survey's holes come 3.7-4.3 and
# 7.5-8.2 m long, 1.2-2.0 m wide. Taken where OSM has a stop within HOLE_STOP or a shelter within HOLE_SHELTER: of such
# holes along the five lines 66 % of the singles and 91 % of the doubles are, of the other holes 2.5-12 x 0.8-3 m 11 %
# (#889, 2026-11-29).
HOLE_AREAS = ('sidewalk', 'paved', 'island')
SINGLE, DOUBLE, HOLE_WIDTH = (3.7, 4.3), (7.5, 8.2), (1.2, 2.0)
HOLE_STOP, HOLE_SHELTER = 30.0, 15.0  # m
HOLE_NAMED, HOLE_NAMED_STOP = 15.0, 25.0  # m: a platform's outline this near, else its stop point, names the shelter's stop


def _near(points, cell=50.0):
    """A function (x, y, r) -> whether one of the points lies within r (r <= cell)."""
    grid = {}
    for p in points:
        grid.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append(p)
    return lambda x, y, r: any(math.dist(p, (x, y)) <= r for gx in (-1, 0, 1) for gy in (-1, 0, 1)
                               for p in grid.get((math.floor(x / cell) + gx, math.floor(y / cell) + gy), ()))


def hole_shelters(areas, stops, osm_shelters, tracks, platforms=(), roads=()):
    """(records, a count of the holes passed over): the shelter-sized holes of the survey's `areas` (dtm.json, rings of
    [x, y, z]) where OSM has a stop (`stops`, [x, y]) or a shelter (`osm_shelters`) near. `platforms` (line.json's) name
    the stop, and tell a tram platform's shelter, which faces the nearest of `tracks` (polylines), from a bus stop's,
    which faces the nearest of `roads` (shelters)."""
    from shapely.geometry import LineString, Point, Polygon
    from zps_shelters import _rect
    near_stop, near_shelter = _near(stops), _near(osm_shelters)
    # (a platform OSM draws as a line, as Vozovna Žižkov's, has its stop point named from further)
    named = [((Polygon(p['p']) if len(p['p']) > 2 else LineString(p['p'])) if len(p.get('p') or ()) > 1 else None,
              Point(p['stop']) if p.get('stop') else None, p['id']) for p in platforms if p.get('id')]
    outlines = [g for g, _, _ in named if g is not None] + [Polygon(p['p']) if len(p['p']) > 2 else LineString(p['p'])
                                                            for p in platforms if not p.get('id') and len(p.get('p') or ()) > 1]
    out, skipped = [], 0
    for a in areas:
        if a['c'] not in HOLE_AREAS:
            continue
        for h in a.get('h', ()):
            if len(h) < 4:
                continue
            poly = Polygon([(p[0], p[1]) for p in h])
            if not poly.is_valid:
                continue
            ln, wd, brg = _rect(poly)
            if not ((SINGLE[0] <= ln <= SINGLE[1] or DOUBLE[0] <= ln <= DOUBLE[1]) and HOLE_WIDTH[0] <= wd <= HOLE_WIDTH[1]):
                continue
            c = poly.centroid
            if not (near_stop(c.x, c.y, HOLE_STOP) or near_shelter(c.x, c.y, HOLE_SHELTER)):
                skipped += 1
                continue
            zs = [p[2] for p in h if len(p) > 2 and p[2] is not None]
            stop = min(((poly.distance(g) if g is not None and poly.distance(g) < HOLE_NAMED else
                         poly.distance(q) if q is not None and poly.distance(q) < HOLE_NAMED_STOP else 1e9, i) for g, q, i in named),
                       default=(1e9, None))
            out.append({'x': round(c.x, 2), 'y': round(c.y, 2), 'length': round(ln, 2), 'width': round(wd, 2), 'bearing': round(brg, 1),
                        'z': round(sum(zs) / len(zs), 2) if zs else None, 'stop': {'id': stop[1]} if stop[0] < 1e9 else None,
                        'tram': any(g.distance(c) <= TRAM_PLATFORM for g in outlines)})
    return shelters(out, tracks, roads), skipped


# The survey's railings (ZPS KR `Zábradlí`, 3D lines) along a stop's platform (within RAIL_ALONG m of one of its
# `platform` areas; maintainer, #928: stop platforms only for now): IPR's railing modules, the straight two-bar with glass
# Z.6 (2 m) along each run and the Z.2 (1 m) where at least 1 m is left (maintainer, #928), flush, so that none
# overlaps: what is left under 1 m stays open at the run's free end, and railings whose ends meet (within RAIL_JOIN m:
# 88 ends of the five lines' platform railings touch, 13 more are 0.2-0.5 m apart, the next over 0.5 m) are one railing
# (maintainer, #928). Measured on
# lines 17 and 9: 9.3 and 11.9 km of the survey's railings within 15 m of a track, 449 and 1,079 m of them along a
# platform or island; OSM has 2.5 and 3.3 km of railing-like barriers there (#889, 2026-11-29). Modules on the five
# lines (9, 17, 22, 23, 37), platforms only: 551, 394, 617, 179, 135. The rest (an island's, an embankment's, a
# stair's, a bridge's) is not drawn yet. A railing by a platform is drawn only where its line stands on a surface there
# (within RAIL_LEVEL m of the platform's height, the survey's ground areas' or the lidar's; the survey's railing lines
# lie at their foot): the railings of the bridge over Slánská's platforms, 7-8 m over the ground, passed within 1 m in
# plan and stood across both tracks (#1145); a railing on a bank 2-5 m over a platform in a cutting (line 17) stays.
RAIL_ALONG, RAIL_LONG, RAIL_SHORT = 1.0, 2.0, 1.0  # (m: the modules' lengths)
RAIL_LEVEL = 1.5
RAIL_MODELS = ('railing-glass', 'railing-glass-short')  # (Z.6, Z.2: the default where nothing names the make)
RAIL_AREAS = ('platform',)
RAIL_JOIN = 0.5
RAIL_SLACK = 0.05  # m: a module may reach this far past its run's end (the survey's own precision)


RAIL_TURN = 15.0  # degrees: a railing's line turning more at a vertex starts a new run of modules there


def _chains(lines):
    """The railings joined where their ends meet (within RAIL_JOIN m), the closest ends first: [(ID, [(x, y) ...])],
    a joined railing's ID its lines' in order, joined by '+'."""
    out = [(str(fid), [(p[0], p[1]) for p in loc]) for fid, loc in lines]
    while True:
        best = None
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                for ei in (0, -1):
                    for ej in (0, -1):
                        d = math.dist(out[i][1][ei], out[j][1][ej])
                        if d < RAIL_JOIN and (best is None or d < best[0]):
                            best = (d, i, j, ei, ej)
        if best is None:
            return out
        d, i, j, ei, ej = best
        (ia, a), (ib, b) = out[i], out[j]
        a = a[::-1] if ei == 0 else a  # (a ends where b starts)
        b = b[::-1] if ej == -1 else b
        out[i] = (f'{ia}+{ib}', a + (b[1:] if d < 0.01 else b))
        del out[j]


def _runs(pts):
    """The pieces of a polyline between its vertices where it turns more than RAIL_TURN."""
    out, cur = [], [pts[0]]
    for i in range(1, len(pts)):
        cur.append(pts[i])
        if i < len(pts) - 1:
            a, b, c = pts[i - 1], pts[i], pts[i + 1]
            h1, h2 = math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(c[1] - b[1], c[0] - b[0])
            if abs((math.degrees(h2 - h1) + 180) % 360 - 180) > RAIL_TURN:
                out.append(cur)
                cur = [pts[i]]
    out.append(cur)
    return [r for r in out if len(r) > 1]


def _along(run, cum, d):
    """The point d m along a run (cum: its vertices' distances)."""
    for i in range(1, len(run)):
        if cum[i] >= d or i == len(run) - 1:
            t = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) or 1.0)
            return run[i - 1][0] + (run[i][0] - run[i - 1][0]) * t, run[i - 1][1] + (run[i][1] - run[i - 1][1]) * t
    return run[-1]


def _z(p):
    """A survey point's height or None (gpkg gives it as a list, [] without one)."""
    z = p[2] if len(p) > 2 else None
    if isinstance(z, (list, tuple)):
        z = z[0] if z else None
    return z


def _z_near(loc, x, y):
    """The height of polyline `loc` ([(x, y, z) ...]) at its point nearest (x, y), between its vertices; None where
    its vertices have none."""
    best = None
    for a, b in zip(loc, loc[1:]):
        za, zb = _z(a), _z(b)
        if za is None or zb is None:
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)))
        d = math.hypot(a[0] + t * dx - x, a[1] + t * dy - y)
        if best is None or d < best[0]:
            best = (d, za + t * (zb - za))
    return best[1] if best else None


def _at_level(loc, plats, refs, ground=None):
    """Whether a railing's line (loc) stands on a surface where it passes a platform: at its points every metre within
    RAIL_ALONG of a platform's polygon (`plats`), any within RAIL_LEVEL m of the height of a ring of `refs` ([(polygon,
    ring with z)]: the platforms', the survey's ground areas') within RAIL_ALONG of it, or of `ground` there (f(xs,
    ys) -> heights, NaN where none: the lidar's, which keeps the ground under a bridge and has the banks the survey
    leaves out). A line without heights is taken at the level, and so is a point by no height to compare with."""
    from shapely.geometry import Point
    if all(_z(p) is None for p in loc):
        return True
    for a, b in zip(loc, loc[1:]):
        n = max(1, int(math.dist(a[:2], b[:2])))
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            pt = Point(x, y)
            if all(g.distance(pt) >= RAIL_ALONG for g in plats):
                continue
            zr = _z_near(loc, x, y)
            zs = [_z_near(list(r) + [r[0]], x, y) for g, r in refs if g.distance(pt) < RAIL_ALONG]
            if ground is not None:
                zs.append(float(ground([x], [y])[0]))
            zs = [z for z in zs if z is not None and math.isfinite(z)]
            if zr is None or not zs or any(abs(zr - z) <= RAIL_LEVEL for z in zs):
                return True
    return False


def lidar_ground():
    """IPR's lidar in the city frame as it is (tools/ipr_dtm.py): f(xs, ys) -> heights, NaN where it has none; None
    without the raster."""
    from geo import Frame
    from ipr_dtm import TIF, IprDtm
    if not os.path.exists(TIF):
        return None
    D, F = IprDtm(fills=None), Frame()
    return lambda xs, ys: D.sample(*F.to_jtsk(xs, ys))


def railing_modules(lines, areas, tracks, ground=None):
    """The railing records: `lines` the survey's railings ([(ID, [(x, y, z) ...])], the city frame), `areas` dtm.json's,
    `tracks` polylines, `ground` the lidar's (lidar_ground) or None; a module's front faces the nearest track."""
    from shapely.geometry import LineString, Polygon
    from shapely.strtree import STRtree
    def shape(r):
        g = Polygon([(p[0], p[1]) for p in r])
        return g if g.is_valid else g.buffer(0)
    rings = [a['r'] for a in areas if a['c'] in RAIL_AREAS and len(a['r']) > 2]
    polys = [shape(r) for r in rings]
    if not polys:
        return []
    tree = STRtree(polys)
    grings = [a['r'] for a in areas if not a.get('l') and a['c'] not in RAIL_AREAS and len(a['r']) > 2]  # (the ground's)
    gpolys = [shape(r) for r in grings]
    gtree = STRtree(gpolys) if gpolys else None
    pts = [p for t in tracks for p in t]
    out = []
    near = []
    for fid, loc in lines:
        ls = LineString([(p[0], p[1]) for p in loc])
        by = [i for i in tree.query(ls.buffer(RAIL_ALONG)) if polys[i].distance(ls) < RAIL_ALONG]
        if not by:
            continue
        near_ground = [i for i in gtree.query(ls.buffer(RAIL_ALONG))] if gtree is not None else []
        refs = [(polys[i], rings[i]) for i in by] + [(gpolys[i], grings[i]) for i in near_ground]
        if _at_level(loc, [polys[i] for i in by], refs, ground):
            near.append((fid, loc))
    for fid, loc in _chains(near):
        k = 0
        runs = _runs(loc)
        for r, run in enumerate(runs):
            if r == 0 and len(runs) > 1:  # (the first of several runs from its corner back: what is left at the free end)
                run = run[::-1]
            cum = [0.0]
            for u, v in zip(run, run[1:]):
                cum.append(cum[-1] + math.dist(u, v))
            L, at, mods = cum[-1], 0.0, []
            while L - at >= RAIL_LONG - RAIL_SLACK:
                mods.append((at, at + RAIL_LONG, RAIL_MODELS[0]))
                at += RAIL_LONG
            if L - at >= RAIL_SHORT - RAIL_SLACK:
                mods.append((at, at + RAIL_SHORT, RAIL_MODELS[1]))
            for d0, d1, model in mods:
                (x0, y0), (x1, y1) = _along(run, cum, d0), _along(run, cum, d1)
                x, y = (x0 + x1) / 2, (y0 + y1) / 2
                ln = math.hypot(x1 - x0, y1 - y0) or 1.0
                nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
                if pts:
                    px, py = min(pts, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)[:2]
                    if (px - x) * nx + (py - y) * ny < 0:
                        nx, ny = -nx, -ny
                out.append({'id': f'railing:zps:{fid}:{k}', 'kind': 'railing', 'x': round(x, 2), 'y': round(y, 2),
                            'heading': round(math.degrees(math.atan2(nx, ny)) % 360, 1), 'headingFrom': 'track',
                            'mount': 'ground', 'source': 'zps', 'variant': model})
                k += 1
    return out


def survey_railings(line_id, root, line, districts=None):
    """The survey's railings (ZPS KR `Zábradlí`) within 40 m cells around the line's tracks: [(ID, [(x, y, z) ...])].
    districts: these packages, not the line's (the city's: those raw/dtm/ holds)."""
    import gpkg
    from dtm_packages import DTM, HOLD, select_packages
    from geo import Frame
    if districts is None and (line_id not in DTM or line_id in HOLD):
        return []
    F = Frame()
    cells = {(int(p[0] // 40) + dx, int(p[1] // 40) + dy) for t in line['tracks'] for p in t['p'] for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    keep, out, seen = gpkg.near(cells, 40, (F.E0, F.N0)), [], set()
    for package in select_packages(root, districts=districts if districts is not None else DTM[line_id]):
        for t in gpkg.layers(package.kr):
            if not t.endswith('_Zábradlí'):
                continue
            for f in gpkg.features(package.kr, t, keep=keep):
                g = f['geom']
                if not g or f.get('ID') in seen:  # (a line on a district border is in both districts' packages)
                    continue
                seen.add(f.get('ID'))
                for n, pts in enumerate([g[1]] if g[0] == 'LineString' else [p[1] for p in g[1]]):
                    out.append((f.get('ID') if n == 0 else f"{f.get('ID')}.{n}", [(x - F.E0, y - F.N0, z) for x, y, *z in pts]))
    return out


def pack(recs):
    """The records as groups (kind, source, mount), each column by column, sorted: the file's `groups`."""
    groups = {}
    for o in sorted(recs, key=lambda o: (o['kind'], o['source'], o['mount'], o['x'], o['y'], o['id'])):
        groups.setdefault((o['kind'], o['source'], o['mount']), []).append(o)
    out = []
    for (kind, source, mount), rs in groups.items():
        g = {'kind': kind, 'source': source, 'mount': mount, 'id': [o['id'] for o in rs],
             'xy': [v for o in rs for v in (o['x'], o['y'])]}
        froms = {o['headingFrom'] for o in rs if o.get('heading') is not None}
        if len(froms) == 1:
            g['headingFrom'] = froms.pop()
        elif froms:
            g['headingFrom'] = [o.get('headingFrom') if o.get('heading') is not None else None for o in rs]
        for c in COLUMNS:
            if any(o.get(c) is not None for o in rs):
                g[c] = [o.get(c) for o in rs]
        out.append(g)
    return out


def records(groups):
    """The file's groups back as records."""
    out = []
    for g in groups:
        for i, fid in enumerate(g['id']):
            o = {'id': fid, 'kind': g['kind'], 'x': g['xy'][2 * i], 'y': g['xy'][2 * i + 1], 'mount': g['mount'], 'source': g['source']}
            for c in COLUMNS:
                if c in g and g[c][i] is not None:
                    o[c] = g[c][i]
            if 'heading' in o:
                o['headingFrom'] = g['headingFrom'][i] if isinstance(g['headingFrom'], list) else g['headingFrom']
            out.append(o)
    return out


def compile_line(raw, line, dtm=None, to_xy=None, osm=(), inside=None, facts=(), transit=((), (), ()), railings=(), supports=(),
                 ground=None):
    """A line's file (without its provenance), the count per level of the furniture chain and the facts' states:
    raw/dtmpoints' answer, data/lineN.json, data/lineN.dtm.json or None, OSM's nodes (osm_local.nodes) with
    inside(lat, lon) the line's corridor, data/truth.json's `features` facts, `transit` OSM's stops and shelters ([x, y]
    each) that confirm a shelter's hole in the survey's sidewalks and the roads buses run on (polylines) it may face, `railings` the survey's (survey_railings), the
    catenary's supports by the game's rule (tools/catenary.py records), `ground` the lidar's (lidar_ground)."""
    pts, twin = twins(survey_points(raw, to_xy))
    pts, dropped = merge(pts)
    supports = [dict(o) for o in supports]
    pts, on = on_supports(pts, supports)
    dropped += on
    along_streets(pts, line['roads'])
    paths = line.get('paths') or [line['path'], line.get('pathBack') or []]  # (the city's: every edge of the graph)
    shel = shelters((dtm or {}).get('shelters', ()), paths)
    holes, passed = hole_shelters((dtm or {}).get('areas', ()), transit[0], transit[1], [t['p'] for t in line.get('tracks', [])],
                                  line.get('platforms', ()), transit[2])
    have = {o['id'] for o in shel}
    shel += [o for o in holes if o['id'] not in have]
    shel += railing_modules(railings, (dtm or {}).get('areas', ()), [t['p'] for t in line.get('tracks', [])], ground)
    street = facing_ways(osm_points(osm, to_xy, inside or (lambda lat, lon: True)), line['roads'])
    recs, states = apply_facts(pts + shel + street + list(supports), facts, near_paths(paths))
    models = shelter_models(recs)
    if models:
        print('  shelters by model: ' + ', '.join(f'{v} {k}' for k, v in sorted(models.items())))
    ids = [o['id'] for o in recs]
    if len(set(ids)) != len(ids):
        raise ValueError('two features with one id')
    counts = [sum(o['source'] == s for o in recs) for s in sources.LAYERS['furniture']]
    # (`twins` only where the answer holds both layers: a line's file stays as it was)
    return ({'version': VERSION, 'groups': pack(recs), 'merged': dropped, 'holesPassed': passed} | ({'twins': twin} if twin else {}),
            counts, states)


def geojson(recs, line):
    """The records as a GeoJSON collection in S-JTSK (EPSG:5514), as data/lineN.built.geojson is."""
    return {'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': 'urn:ogc:def:crs:EPSG::5514'}},
            'properties': {'line': str(line), 'origin': list(ORIGIN)},
            'features': [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(o['x'] + ORIGIN[0], 2), round(o['y'] + ORIGIN[1], 2)]},
                          'properties': {k: v for k, v in o.items() if k not in ('x', 'y')} | {'type': o['kind']}} for o in recs]}


def transit(frame):
    """OSM's stops (bus stops, platforms, stop positions, tram stops) and public transport shelters (nodes, and ways'
    middles), [x, y] each: what confirms a shelter's hole in the survey's sidewalks (hole_shelters); and the roads a
    bus stop's shelter faces, polylines: every carriageway but a tunnel's or a motorway's or trunk's slip road
    (Hradčanská's shelters stand over the one, their backs to the other, 4 and 7 m off), and the busways, which the
    build's roads leave out (Dejvická's), and the streets closed to cars but not to buses, whole, not only round the
    tracks (Na Míčánkách's shelter is 313 m from one).
    A service road is none, though buses may use it: a depot's runs behind Nádraží Hostivař F's shelter."""
    import city_osm
    import osm_local
    stop = lambda t: t.get('highway') == 'bus_stop' or t.get('public_transport') in ('platform', 'stop_position') or t.get('railway') == 'tram_stop'  # noqa: E731
    shelter = lambda t: t.get('amenity') == 'shelter' and t.get('shelter_type') in (None, 'public_transport')  # noqa: E731
    stops = [frame.xy(n['lat'], n['lon']) for n in osm_local.nodes(stop)]
    sh = [frame.xy(n['lat'], n['lon']) for n in osm_local.nodes(lambda t: shelter(t) or (t.get('shelter') == 'yes' and stop(t)))]
    ways = osm_local.ways(shelter)
    at = osm_local.node_coords([i for w in ways for i in w['nodes']]) if ways else {}
    for w in ways:
        xy = [frame.xy(*at[i]) for i in w['nodes'] if i in at]
        if xy:
            sh.append((sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)))
    # (closed to cars but not to buses: U Výstaviště, `motor_vehicle` no and `psv` yes; `road` has no `c` for it)
    bus_street = lambda t: (t.get('highway') in city_osm.CAR and t.get('service') is None  # noqa: E731
                            and any(t.get(k) in ('yes', 'designated') for k in ('bus', 'psv')))
    ways = osm_local.ways(lambda t: t.get('tunnel') != 'yes' and t.get('highway') not in ('motorway_link', 'trunk_link')
                          and (t.get('highway') == 'busway' or bool(city_osm.road(t, ())['c']) or bus_street(t)))
    at = osm_local.node_coords([i for w in ways for i in w['nodes']]) if ways else {}
    roads = [[frame.xy(*at[i]) for i in w['nodes'] if i in at] for w in ways]
    return stops, sh, [r for r in roads if len(r) > 1]


CITY_OUT = 'city.features.json'


def city_points(root):
    """(the archive survey's points round the city's tracks as a raw answer, what they are): raw/dtmpoints/city.json
    where it is fetched, else the lines' answers together, each object once (`objectid`): the five lines' corridors."""
    import glob
    import re
    p = os.path.join(root, 'raw', 'dtmpoints', 'city.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as fh:
            return json.load(fh), 'the network'
    feats, fetched, lines = {}, [], []
    for q in sorted(glob.glob(os.path.join(root, 'raw', 'dtmpoints', 'line*.json'))):
        m = re.fullmatch(r'line(\d+)\.json', os.path.basename(q))
        if not m:
            continue
        with open(q, encoding='utf-8') as fh:
            raw = json.load(fh)
        lines.append(m.group(1))
        fetched.append(raw['fetched'])
        for f in raw['features']:
            feats.setdefault(f['attributes']['objectid'], f)
    return {'fetched': max(fetched) if fetched else None, 'features': list(feats.values())}, 'lines ' + ', '.join(sorted(lines, key=int))


def city_place(root):
    """The city in a line's place (#973): (the graph's build, what compile_line reads of a line's file, the survey's
    districts raw/dtm/ holds). The tracks and `paths` are the graph's edges, the roads the city's with OSM's ids
    (tools/city_osm.py), the platforms the city's with the timetable's stops bound (tools/city_platforms.py)."""
    import city_osm
    import city_platforms
    import dtm
    import track_graph
    with open(os.path.join(root, 'data', 'city.graph.json'), encoding='utf-8') as fh:
        g = json.load(fh)
    edges = [[list(q[:2]) for q in track_graph.edge_points(g, i)] for i in range(len(g['edges']['a']))]
    build, roads, _ = city_osm.city_roads(root)
    built, plats = city_platforms.load_joined(root)
    for name, b in (('the roads', build), ('data/city.platforms.json', built)):
        if b != g['build']:
            raise SystemExit(f"{name} are of graph {b}, the graph is {g['build']}: tools/city_platforms.py first")
    place = dtm.city_place(root)
    return g['build'], {'paths': edges, 'tracks': [{'p': e} for e in edges], 'roads': roads, 'platforms': plats}, place['districts']


SUPPORT_REACH = 25.0  # m from a track: the buildings the catenary's rule reads (it looks 22 m to each side)


def survey_of(root):
    """The overhead line's surveyed supports (tools/catenary.py survey_points, #277) as a catenary.Survey, or None
    without the map service's answers (raw/dtm-ti-wms/supports.json): the rule alone then."""
    import catenary
    if not os.path.exists(os.path.join(root, 'raw', 'dtm-ti-wms', 'supports.json')):
        return None
    return catenary.Survey(catenary.survey_points(root), none=catenary.none_places(root))


def city_supports(root, roads):
    """The catenary's supports round every track of the graph (tools/catenary.py city_records)."""
    import catenary
    import city_osm
    import overhead_webs
    import support_fit
    files, webs = {}, overhead_webs.read(root)
    for name in ('graph', 'curvature', 'structures'):  # (OSM's bridges: the survey's decks come after the lines' heights)
        with open(os.path.join(root, 'data', f'city.{name}.json'), encoding='utf-8') as fh:
            files[name] = json.load(fh)
    for name in ('curvature', 'structures'):
        if files[name].get('graph') != files['graph']['build']:
            raise SystemExit(f"data/city.{name}.json is of graph {files[name].get('graph')}, the graph is {files['graph']['build']}")
    decks = None
    if os.path.exists(os.path.join(root, 'data', 'city.dtm.json')):   # (a bridge's poles at its parapet: catenary.deck_edge)
        with open(os.path.join(root, 'data', 'city.dtm.json'), encoding='utf-8') as fh:
            decks = catenary.Decks.of(json.load(fh)['areas'])
    survey = None
    if os.path.exists(os.path.join(root, 'raw', 'dtm-ti-wms', 'supports.json')):
        # (the surveyed supports, and on a bridge the lamp posts that carry the wire where no pole of a source stands
        # near: catenary.bridge_lamps, #1174)
        import track_graph
        g = files['graph']
        pts = overhead_webs.moved(catenary.survey_points(root), webs)
        edges = [[(x, y) for x, y, *_ in track_graph.edge_points(g, e)] for e in range(len(g['edges']['a']))]
        with open(os.path.join(root, 'data', 'truth.json'), encoding='utf-8') as fh:
            truth = json.load(fh)
        pts, fitted = support_fit.fit(pts, edges, files['structures']['bridges'], decks, truth.get('supportGates'), truth.get('supportArms'))
        print(f"  supports: {len(fitted['moved'])} on bridges moved onto their row, {len(fitted['gates'])} gates squared, {len(fitted['held'])} placed ones wait for the maintainer or have an answer (tools/gate_feet_review.py)")
        lamps = catenary.bridge_lamps(catenary.archive_lamps(root), edges, files['structures']['bridges'], pts)
        print(f"  supports: {len(pts)} surveyed, {len(lamps)} lamp posts on bridges carrying the wire")
        survey = catenary.Survey(pts + lamps, none=catenary.none_places(root) + overhead_webs.none_places(webs))
    poles = catenary.archive_poles(root) if survey else []
    posts = catenary.Survey(poles + [(x, y, False, {"sid": sid}) for x, y, sid in catenary.archive_lamps(root)]) if survey else None
    recs = catenary.city_records(files['graph'], files['curvature'], roads, city_osm.city_buildings(root, SUPPORT_REACH),
                                 files['structures']['bridges'], survey=survey, tubes=catenary.tube_runs(files['structures']),
                                 decks=decks, spare=catenary.Survey(poles) if survey else None, posts=posts)
    if survey and webs:   # (the junctions whose ropes are read, in the place of the rule's spans there, #1234)
        log = collections.Counter()
        recs = overhead_webs.apply(recs, webs, edges, pts + lamps, log)
        print(f"  supports: {len(webs)} junctions' webs as read ({', '.join(f'{v} {k}' for k, v in log.items())})")
    return recs


def check(city, line, inside=None):
    """A line's records against the city's (both as `records` gives them): {'same': n, 'moved': [(id, m)], 'kind': [ids],
    'missing': {(kind, source): n}, 'inside': n, 'turned': n, 'rule': n}. Same: the id, the kind and the place within
    5 cm. What stands by a rule along the line's route (`rule`: the catenary's supports) is the line's own: the city's
    stand by the same rule along its edges, at other places. `inside`: of the missing, those inside(x, y) the city's
    corridor, where the city should have them (a line's boxes reach hundreds of metres from a track where its route
    runs diagonally: what it has out there is not the city's)."""
    by = {o['id']: o for o in city}
    out = {'same': 0, 'moved': [], 'kind': [], 'missing': {}, 'inside': 0, 'turned': 0, 'rule': 0}
    for o in line:
        c = by.get(o['id'])
        if o['source'].startswith('rule:'):
            out['rule'] += 1
        elif c is None:
            k = (o['kind'], o['source'])
            out['missing'][k] = out['missing'].get(k, 0) + 1
            out['inside'] += bool(inside and inside(o['x'], o['y']))
        elif c['kind'] != o['kind']:
            out['kind'].append(o['id'])
        elif math.hypot(c['x'] - o['x'], c['y'] - o['y']) > 0.05:
            out['moved'].append((o['id'], round(math.hypot(c['x'] - o['x'], c['y'] - o['y']), 2)))
        else:
            out['same'] += 1
            out['turned'] += 'heading' in o and abs((c.get('heading', o['heading']) - o['heading'] + 180) % 360 - 180) > 1.0
    return out


def city_main(a):
    """--city: the city's file, or with --check the written one against each built line's."""
    import glob
    import re
    from geo import Frame
    out_path = os.path.join(a.root, 'data', CITY_OUT)
    if a.check:
        with open(out_path, encoding='utf-8') as fh:
            doc = json.load(fh)
        city = records(doc['groups'])
        print(f"data/{CITY_OUT} (graph {doc['graph']}, the survey's points of {doc['points']}): {len(city)} records")
        with open(os.path.join(a.root, 'data', 'city.graph.json'), encoding='utf-8') as fh:
            g = json.load(fh)
        import track_graph
        inside = near_paths([track_graph.edge_points(g, i) for i in range(len(g['edges']['a']))])
        print(f'| line | records | the same | moved over 5 cm | another kind | turned over 1° | by a rule along its route | not in the city\'s '
              f'| of them within {CORRIDOR:.0f} m of a track |\n|---|---|---|---|---|---|---|---|---|')
        for q in sorted(glob.glob(os.path.join(a.root, 'data', 'line*.features.json')), key=lambda q: (len(q), q)):
            ln = re.fullmatch(r'line(\d+)\.features\.json', os.path.basename(q)).group(1)
            with open(q, encoding='utf-8') as fh:
                recs = records(json.load(fh)['groups'])
            r = check(city, recs, inside)
            miss = ', '.join(f'{n} {k} ({s})' for (k, s), n in sorted(r['missing'].items(), key=lambda kv: -kv[1])) or 'none'
            print(f"| {ln} | {len(recs)} | {r['same']} | {len(r['moved'])} | {len(r['kind'])} | {r['turned']} | {r['rule']} | {miss} | {r['inside']} |")
        return
    import osm_local
    if not osm_local.available():
        raise SystemExit('no raw/osm/praha.osm.pbf: run python -I tools/snapshot.py fetch')
    frame = Frame()
    build, line, districts = city_place(a.root)
    raw, what = city_points(a.root)
    with open(os.path.join(a.root, 'data', 'city.dtm.json'), encoding='utf-8') as fh:
        dtm = json.load(fh)
    if dtm.get('graph') != build:
        raise SystemExit(f"data/city.dtm.json is of graph {dtm.get('graph')}, the graph is {build}: tools/dtm.py --city first")
    truth = json.load(open(os.path.join(a.root, 'data', 'truth.json'), encoding='utf-8'))
    near = near_paths(line['paths'])
    inside = lambda lat, lon: near(*frame.xy(lat, lon))  # noqa: E731
    osm = osm_local.nodes(lambda t: osm_kind(t) is not None)
    out, counts, states = compile_line(raw, line, dtm, frame.xy, osm, inside, sources.overriding(truth, 'features'), transit(frame),
                                       survey_railings(None, a.root, line, districts), city_supports(a.root, line['roads']),
                                       lidar_ground())
    out['graph'], out['points'], out['fetched'] = build, what, raw['fetched']
    out['provenance'] = sources.stamp('features.py', {'groups': sources.entry('furniture', counts, checks={'merged': out['merged']})},
                                      facts={'features': states})
    out['attribution'] = sources.attribution(out['provenance'])
    with replacing(out_path, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(',', ':'))
    kinds = {}
    for g in out['groups']:
        kinds[g['kind']] = kinds.get(g['kind'], 0) + len(g['id'])
    print(f"the city (graph {build}; the survey's points of {what}): " + ', '.join(f'{v} {k}' for k, v in sorted(kinds.items(), key=lambda kv: -kv[1]))
          + f"; {out['merged']} merged, {out.get('twins', 0)} in both of the archive's layers; {out['holesPassed']} shelter-sized holes with no stop by them -> data/{CITY_OUT} "
          f"({os.path.getsize(out_path) / 1e6:.1f} MB)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--line', default='17')
    ap.add_argument('--city', action='store_true', help='the city\'s file, round every track of the graph (data/city.features.json)')
    ap.add_argument('--check', action='store_true', help='with --city: the written file against each built line\'s; writes nothing')
    ap.add_argument('--geojson', help='write the records as GeoJSON here instead of the line\'s file')
    ap.add_argument('--root', default=ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if a.city:
        return city_main(a)
    from geo import Frame
    data = lambda name: os.path.join(a.root, 'data', f'line{a.line}.{name}')  # noqa: E731
    line = json.load(open(data('json'), encoding='utf-8'))
    raw = json.load(open(os.path.join(a.root, 'raw', 'dtmpoints', f'line{a.line}.json'), encoding='utf-8'))
    dtm = json.load(open(data('dtm.json'), encoding='utf-8')) if os.path.exists(data('dtm.json')) else None
    truth = json.load(open(os.path.join(a.root, 'data', 'truth.json'), encoding='utf-8'))
    import osm_local
    if not osm_local.available():
        raise SystemExit('no raw/osm/praha.osm.pbf: run python -I tools/snapshot.py fetch')
    frame = Frame()
    # (OSM's corridor: the archive survey's, boxes of ~800 m of the route and 60 m around them, tools/dtm_points.py)
    boxes = [frame.bbox(pts, 60) for pts in path_boxes(line['path'])]
    inside = lambda lat, lon: any(s <= lat <= n and w <= lon <= e for s, w, n, e in boxes)  # noqa: E731
    osm = osm_local.nodes(lambda t: osm_kind(t) is not None)
    gp = data('geo.json')
    walls = json.load(open(gp, encoding='utf-8')).get('walls', []) if os.path.exists(gp) else []
    import catenary
    out, counts, states = compile_line(raw, line, dtm, frame.xy, osm, inside, sources.overriding(truth, 'features'), transit(frame),
                                       survey_railings(a.line, a.root, line) if dtm else (), catenary.records(line, walls, survey_of(a.root)),
                                       lidar_ground() if dtm else None)
    if a.geojson:
        with replacing(a.geojson, 'w', encoding='utf-8') as fh:
            json.dump(geojson(records(out['groups']), a.line), fh, ensure_ascii=False, separators=(',', ':'))
        print(f"line {a.line}: {sum(counts)} features -> {a.geojson}")
        return
    out['fetched'] = raw['fetched']
    out['provenance'] = sources.stamp('features.py', {'groups': sources.entry('furniture', counts, checks={'merged': out['merged']})},
                                      facts={'features': states})
    out['attribution'] = sources.attribution(out['provenance'])
    with replacing(data('features.json'), 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(',', ':'))
    counts = {}
    for g in out['groups']:
        counts[g['kind']] = counts.get(g['kind'], 0) + len(g['id'])
    print(f"line {a.line}: " + ', '.join(f'{v} {k}' for k, v in sorted(counts.items(), key=lambda kv: -kv[1]))
          + f"; {out['merged']} merged; {out['holesPassed']} shelter-sized holes with no stop by them; facts: " + (', '.join(f"{s['id']} {s['state']}" for s in states) or 'none')
          + f" -> data/line{a.line}.features.json")


if __name__ == '__main__':
    main()
