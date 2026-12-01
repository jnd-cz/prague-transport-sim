# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stop signs of the whole city (#715 step 4; docs/decisions/2026-12-01-world-and-service.md, decision 4): the
archived technical map's stop sign points round every track of the city's graph, and how they stand against OSM's
stop positions and the timetable's stop points.

    python -P -E tools/city_signs.py --fetch     # asks the map server: raw/dtmpoints/city.signs.json (a snapshot input)
    python -P -E tools/city_signs.py             # the counts
    python -P -E tools/city_signs.py --list 30   # and the stops without a sign, and those farthest from OSM's point

The source is tools/dtm_points.py's (Archivní DTM Prahy, the state of 30 June 2024, CC BY 4.0, datový podklad © IPR
Praha): the stop signs (zastávka MHD, 605240 and 605241) of its two layers, asked for by the city's tiles within
REACH m of a track (tools/city_tiles.py), a second between two requests. The answers are kept raw, in WGS 84 as the
server gives them.

The counts are by the five lines' rule (tools/stop_signs_review.py, tools/build_line.py): for every tram stop of the
pinned timetable on a route of the graph, the sign right of travel within SIDE m of the track and ALONG m of OSM's
stop position of the same name on that track (else of the timetable's point), the nearest; then how far along the
track it stands from OSM's position and from the timetable's point. The maintainer, #715, 2026-12-01: most places
should have the survey's sign; what matters is how many lie over 2 m from OSM's or the timetable's.
"""
import argparse
import json
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import city_tiles  # noqa: E402
import geo  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw", "dtmpoints", "city.signs.json")
URL = "https://mp.iprpraha.cz/arcgis/rest/services/Hosted/{}/FeatureServer/0/query"
LAYERS = ("DTMP_CUR_TMISZNAK_B", "DTMP_CUR_TMISZNAK_ADS_B")  # (the two archive layers that hold stop signs, #258)
CODES = (605240, 605241)
SOURCE = "Archivní DTM Prahy (stav k 30. 6. 2024), datový podklad © IPR Praha (CC BY 4.0)"
REACH = 60.0     # m from a track: the tiles asked for (a line's boxes reach as far, tools/dtm_points.py)
PAGE = 2000      # records an answer holds at most
SIDE, ALONG = 6.0, 40.0        # m: a stop's sign from its track, and along it from the reference point (build_line)
ON_TRACK, NAMED = 1.5, 100.0   # m: OSM's stop position on the track, and along it from the timetable's point


def envelopes(lines, F, reach=REACH):
    """The requests' boxes (w, s, e, n) in WGS 84: the city's tiles within `reach` of the tracks, each tile's box."""
    out = []
    for e, n in city_tiles.tiles(lines, reach):
        x0, y0, x1, y1 = geo.tile_box(e, n)
        s, w, nn, ee = F.bbox([(x0, y0), (x1, y1)])
        out.append((float(w), float(s), float(ee), float(nn)))
    return out


def ask(params, url):
    q = url + "?" + urllib.parse.urlencode(params)
    for k in range(4):
        try:
            req = urllib.request.Request(q, headers={"User-Agent": "tatra-t3-prague-game/0.1 (dtm points)"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001 (back off and try again)
            print(f"  {e}; retrying", file=sys.stderr)
            time.sleep(5 * (k + 1))
    raise SystemExit("the map server did not answer")


def fetch(boxes, ask=ask, pause=1.0, log=None):
    """Every stop sign in `boxes` from both layers, each once: [{layer, id, kod, lat, lon}] by layer and id."""
    feats = {}
    for layer in LAYERS:
        for i, (w, s, e, n) in enumerate(boxes):
            offset = 0
            while True:
                res = ask({"where": f"ctmtp_kod IN ({','.join(map(str, CODES))})", "geometry": f"{w},{s},{e},{n}",
                           "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                           "outFields": "objectid,ctmtp_kod", "returnGeometry": "true", "outSR": 4326,
                           "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"}, URL.format(layer))
                if "error" in res:
                    raise SystemExit(f"the map server: {res['error']}")
                for f in res.get("features", []):
                    if "geometry" in f:
                        a = f["attributes"]
                        feats[(layer, a["objectid"])] = {"layer": layer, "id": a["objectid"], "kod": a["ctmtp_kod"],
                                                         "lat": f["geometry"]["y"], "lon": f["geometry"]["x"]}
                if not res.get("exceededTransferLimit"):
                    break
                offset += PAGE
            if log and (i + 1) % 25 == 0:
                log(f"{layer}: box {i + 1}/{len(boxes)}, {sum(k[0] == layer for k in feats)} signs")
            if pause:
                time.sleep(pause)
    return sorted(feats.values(), key=lambda f: (f["layer"], f["id"]))


def sign_of(rt, ref, signs):
    """(|s - ref|, s, x, y, d) of the sign the rule gives a stop on the path `rt` (tools/placement.py Route) whose
    reference point lies at `ref`: right of travel, within SIDE of the track and ALONG of the reference, the nearest
    to it along the track; None without one. `signs`: [(x, y)] near the stop."""
    best = None
    for x, y in signs:
        s, d = rt.nearest(x, y)
        if s is None or d >= SIDE or abs(s - ref) >= ALONG:
            continue
        qx, qy, hx, hy = rt.at(s)
        if hx * (y - qy) - hy * (x - qx) >= 0:   # (left of travel: the other direction's)
            continue
        if best is None or abs(s - ref) < best[0]:
            best = (abs(s - ref), s, x, y, d)
    return best


def compare(stops, routes, signs, nodes):
    """Per stop what the sources say: [{name, code, id, q, gtfs (s on its path), osm (s or None), dtm (s or None)}].
    `stops`: the timetable's ({id, name, code, q}); `routes`: [(line, Route)]; `signs`: [(x, y)]; `nodes`: OSM's
    stop positions [(name, x, y)]."""
    rtree = shapely.STRtree([ln for ln, _ in routes])
    stree = shapely.STRtree(shapely.points(signs)) if signs else None
    by_name = {}
    for name, x, y in nodes:
        by_name.setdefault(name, []).append((x, y))
    out = []
    for st in stops:
        pt = shapely.Point(st["q"])
        near = [(routes[int(k)][0].distance(pt), int(k)) for k in rtree.query(pt, predicate="dwithin", distance=10.0)]
        if not near:
            continue
        rt = routes[min(near)[1]][1]
        gs, _ = rt.nearest(*st["q"])
        if gs is None:
            continue
        osm = []
        for x, y in by_name.get(st["name"], ()):
            s, d = rt.nearest(x, y)
            if s is not None and d < ON_TRACK and abs(s - gs) < NAMED:
                osm.append((abs(s - gs), s))
        o = min(osm)[1] if osm else None
        ref = o if o is not None else gs
        cand = [signs[int(k)] for k in stree.query(pt, predicate="dwithin", distance=ALONG + NAMED + SIDE)] if stree is not None else []
        m = sign_of(rt, ref, cand)
        out.append({"name": st["name"], "code": st["code"], "id": st["id"], "q": st["q"], "gtfs": gs, "osm": o,
                    "dtm": m[1] if m else None, "pole": m[4] if m else None})
    return out


def counts(rows):
    """The table's numbers from compare()'s rows."""
    dtm = [r for r in rows if r["dtm"] is not None]
    both = [abs(r["dtm"] - r["osm"]) for r in dtm if r["osm"] is not None]
    feed = [abs(r["dtm"] - r["gtfs"]) for r in dtm]
    over = lambda v, m: sum(1 for d in v if d > m)  # noqa: E731
    return {"stops": len(rows), "dtm": len(dtm), "none": len(rows) - len(dtm),
            "none_osm": sum(1 for r in rows if r["dtm"] is None and r["osm"] is not None),
            "osm": sum(1 for r in rows if r["osm"] is not None),
            "vs_osm": {"n": len(both), "median": statistics.median(both) if both else None, "over2": over(both, 2), "over5": over(both, 5)},
            "vs_gtfs": {"n": len(feed), "median": statistics.median(feed) if feed else None, "over2": over(feed, 2), "over5": over(feed, 5)},
            "either_over2": sum(1 for r in dtm if abs(r["dtm"] - (r["osm"] if r["osm"] is not None else r["gtfs"])) > 2),
            "either_over5": sum(1 for r in dtm if abs(r["dtm"] - (r["osm"] if r["osm"] is not None else r["gtfs"])) > 5)}


def load_signs(F, path=OUT):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    x, y = F.xy([s["lat"] for s in raw["signs"]], [s["lon"] for s in raw["signs"]])
    return raw, [(float(a), float(b)) for a, b in zip(x, y)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", action="store_true", help="ask the map server and write raw/dtmpoints/city.signs.json")
    ap.add_argument("--list", type=int, default=0, help="the stops without a sign, and the N farthest from OSM's point")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    F = geo.Frame()
    with open(track_graph.OUT, encoding="utf-8") as f:
        g = json.load(f)
    lines = city_tiles.edges(g)
    if args.fetch:
        boxes = envelopes(lines, F)
        print(f"{len(boxes)} tiles within {REACH:.0f} m of a track, {len(LAYERS)} layers: about {len(boxes) * len(LAYERS) * 1.5 / 60:.0f} min")
        signs = fetch(boxes, log=print)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with replacing(OUT, "w", encoding="utf-8") as fh:
            json.dump({"fetched": time.strftime("%Y-%m-%d"), "source": SOURCE, "layers": list(LAYERS), "graph": g["build"],
                       "reach": REACH, "signs": signs}, fh, ensure_ascii=False)
        print(f"{len(signs)} stop signs -> {os.path.relpath(OUT, ROOT)}")
        return 0
    from build_line import gtfs_open
    import city_platforms
    from placement import Route
    from stop_signs_review import stop_positions
    raw, signs = load_signs(F)
    near = shapely.STRtree(lines)
    beside = len(set(near.query(shapely.points(signs), predicate="dwithin", distance=SIDE)[0].tolist()))
    with open(city_platforms.ROUTES, encoding="utf-8") as f:
        R = json.load(f)
    by_shape = {r["shape"]: r for r in R["routes"]}
    routes = []
    for shape in city_platforms.covering(R["routes"]):
        pts = city_platforms.route_points(lines, by_shape[shape]["edges"])
        if len(pts) > 1:
            routes.append((shapely.LineString(pts), Route(pts)))
    rd, active = gtfs_open()
    stops = city_platforms.gtfs_stops(rd, active, F.xy, [ln for ln, _ in routes])
    nodes = []
    for name, lat, lon, _ in stop_positions():
        x, y = F.xy(lat, lon)
        nodes.append((name, float(x), float(y)))
    rows = compare(stops, routes, signs, nodes)
    c = counts(rows)
    print(f"the survey's stop signs (fetched {raw['fetched']}): {len(signs)} in the tiles round the tracks, {beside} within {SIDE:.0f} m of a track")
    print(f"the timetable's tram stops on a route: {c['stops']}; with OSM's stop position on their track: {c['osm']}")
    print(f"with the survey's sign by the rule: {c['dtm']} ({100 * c['dtm'] / max(1, c['stops']):.1f} %); without: {c['none']} "
          f"({c['none_osm']} of them with OSM's position)")
    for key, what in (("vs_osm", "OSM's stop position"), ("vs_gtfs", "the timetable's point")):
        v = c[key]
        print(f"the sign along the track from {what}: {v['n']} stops, median {v['median']:.1f} m; over 2 m: {v['over2']}; over 5 m: {v['over5']}")
    print(f"from its reference (OSM's position, else the timetable's point): over 2 m: {c['either_over2']}; over 5 m (the five "
          f"lines' cards): {c['either_over5']}")
    if args.list:
        print("without a sign:")
        for r in sorted((r for r in rows if r["dtm"] is None), key=lambda r: (r["name"], r["code"])):
            lat, lon = (float(v) for v in F.ll(*r["q"]))
            print(f"  {r['name']} {r['code']} ({lat:.6f}, {lon:.6f}){'' if r['osm'] is not None else ', no OSM position'}")
        print("farthest from OSM's position:")
        far = sorted((r for r in rows if r["dtm"] is not None and r["osm"] is not None), key=lambda r: -abs(r["dtm"] - r["osm"]))
        for r in far[:args.list]:
            lat, lon = (float(v) for v in F.ll(*r["q"]))
            print(f"  {r['name']} {r['code']} ({lat:.6f}, {lon:.6f}): {abs(r['dtm'] - r['osm']):.1f} m")
    return 0


if __name__ == "__main__":
    sys.exit(main())
