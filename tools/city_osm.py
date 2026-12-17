# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's layers round the city's tracks (#715 step 4): what tools/build_line.py reads round one line's ways, read once
round every track of the city's graph:
- the green areas, which the city's survey sorts its medians by (tools/dtm.py --city, tools/zps_medians.py);
- the roads and footways within ROAD_REACH m of a track, as a line's `roads`, each with OSM's way and its nodes: the
  track styles read which cross a track (tools/edge_styles.py), the tiles' street surfaces and the road, lane and
  footway graphs are built from them, their pieces joined at the tiles' edges by the nodes
  (docs/decisions/2026-11-29-city-data-model.md §3);
- the crossing nodes on the tracks (OSM's level crossings and pedestrian crossings), as a line finds its `crossings`;
- the buildings within a reach of a track, as a line's `buildings` (footprint, height, kind) with OSM's way: the
  catenary's rule hangs its spans from the facades by the track (tools/catenary.py, #973); the tiles take the wider reach.
The water comes with the tiles' inputs.

    python -P -E tools/city_osm.py          # the counts
"""
import json
import math
import os
import sys

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GREEN_REACH = 240.0   # m from a track (tools/build_line.py Q_GREEN)
APART = 0.6           # m: a ring's points nearer than this to the one before are left out (build_line's `ring`)
LANDUSE = {"grass", "forest", "meadow", "recreation_ground", "village_green", "cemetery", "allotments"}
LEISURE = {"park", "garden", "pitch"}
NATURAL = {"wood", "scrub", "grassland"}
ROAD_REACH = 200.0    # m from a track (tools/build_line.py Q_ROADS)
HIGHWAYS = {"motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "living_street",
            "service", "pedestrian", "footway", "primary_link", "secondary_link", "tertiary_link", "trunk_link"}
WIDTHS = {"motorway": 16, "trunk": 14, "primary": 12, "secondary": 10, "tertiary": 8, "primary_link": 7,
          "secondary_link": 7, "tertiary_link": 6, "trunk_link": 7, "residential": 6.5, "unclassified": 6,
          "living_street": 5, "service": 4, "pedestrian": 6, "footway": 2.5}   # m by class (tools/build_line.py)
CAR = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "motorway_link",
       "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
LEVEL = {"tram_level_crossing", "level_crossing"}   # OSM's railway=* of a road across the track
CROSSING_REACH = 15.0  # m from a track: the crossing nodes kept (a line takes them within 4 and 8 m of its path)
BUILDING_REACH = 220.0  # m from a track (tools/build_line.py Q_BUILDINGS)
LOW = {"garage", "garages", "shed", "kiosk", "hut", "service", "carport"}
HOUSES = {"house", "detached", "semidetached_house", "bungalow"}


def is_green(t):
    """OSM's green as a line takes it (tools/build_line.py Q_GREEN)."""
    return t.get("landuse") in LANDUSE or t.get("leisure") in LEISURE or t.get("natural") in NATURAL


def ring(pts):
    """A way's points as a line's ring: those APART m and more from the one kept before, the closing point dropped,
    to 0.1 m (tools/build_line.py `ring`)."""
    out = []
    for p in pts:
        if not out or math.dist(out[-1], p) > APART:
            out.append(p)
    if len(out) > 2 and math.dist(out[0], out[-1]) < APART:
        out.pop()
    return [[round(x, 1), round(y, 1)] for x, y in out]


def green(ways, xy, tracks, reach=GREEN_REACH):
    """The green areas within `reach` of `tracks` (lines in the city frame): [{"p": ring, "t": "wood" | "grass"}], as
    a line's `green`."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if len(e.get("geometry") or []) < 2 or not is_green(t):
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [(float(a), float(b)) for a, b in zip(x, y)]
        if not len(tree.query(shapely.LineString(pts), predicate="dwithin", distance=reach)):
            continue
        r = ring(pts)
        if len(r) >= 3:
            wood = t.get("landuse") == "forest" or t.get("natural") in ("wood", "scrub")
            out.append({"p": r, "t": "wood" if wood else "grass"})
    return out


def is_road(t):
    return t.get("highway") in HIGHWAYS


def road(t, pts):
    """A line's road record from a way's tags and its points in the city frame (tools/build_line.py): {p, w, f: a
    footway, c: cars drive it, z: a painted crossing, n: its name, b: on a bridge, t: in a tunnel, ln, lf, lb: lanes,
    o: one way}."""
    hw = t.get("highway")
    w = WIDTHS.get(hw, 5)
    if "lanes" in t:
        try:
            w = max(w, int(t["lanes"].split(";")[0]) * 3.2)
        except ValueError:
            pass
    r = {"p": [[round(x, 1), round(y, 1)] for x, y in pts], "w": w,
         "f": 1 if hw in ("footway", "pedestrian", "living_street") else 0,
         "c": 1 if hw in CAR and t.get("service") is None
         and not any(t.get(k) in ("no", "private", "destination", "delivery") for k in ("access", "vehicle", "motor_vehicle", "motorcar"))
         else 0}
    if hw == "footway" and t.get("footway") == "crossing" and (
            t.get("crossing") in ("zebra", "marked", "uncontrolled", "traffic_signals", "pedestrian_signals")
            or t.get("crossing:markings") not in (None, "no") or t.get("crossing_ref") == "zebra"):
        r["z"] = 1
    if t.get("name"):
        r["n"] = t["name"]
    if t.get("bridge") not in (None, "no"):
        r["b"] = 1
    if t.get("tunnel") == "yes":
        r["t"] = 1
    for tag, k in (("lanes", "ln"), ("lanes:forward", "lf"), ("lanes:backward", "lb")):
        try:
            n = int(str(t.get(tag, "")).split(";")[0])
            if 0 < n < 9:
                r[k] = n
        except ValueError:
            pass
    ow = t.get("oneway")
    if ow in ("yes", "true", "1") or t.get("junction") == "roundabout":
        r["o"] = 1
    elif ow == "-1":
        r["o"] = -1
    return r


def roads(ways, xy, tracks, reach=ROAD_REACH):
    """The roads and footways within `reach` of `tracks`: a line's records, each with OSM's way (`id`) and its nodes
    (`nodes`, one a point). A passage through a building and a way drawn as an area are left out, as on a line."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if len(e.get("geometry") or []) < 2 or not is_road(t) or t.get("tunnel") == "building_passage" or t.get("area") == "yes":
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [(float(a), float(b)) for a, b in zip(x, y)]
        if not len(tree.query(shapely.LineString(pts), predicate="dwithin", distance=reach)):
            continue
        out.append({**road(t, pts), "id": e.get("id"), "nodes": list(e.get("nodes") or [])})
    return out


def is_crossing(t):
    return t.get("railway") in LEVEL | {"tram_crossing", "crossing"} or t.get("highway") == "crossing"


def crossing_nodes(nodes, xy, tracks, reach=CROSSING_REACH):
    """OSM's crossing nodes within `reach` of `tracks`: [{at: [x, y], id, level: 1 for a road's level crossing}]."""
    tree = shapely.STRtree(tracks)
    out = []
    for n in nodes:
        t = n.get("tags", {})
        if not is_crossing(t):
            continue
        x, y = (float(v) for v in xy(n["lat"], n["lon"]))
        if len(tree.query(shapely.Point(x, y), predicate="dwithin", distance=reach)):
            out.append({"at": [round(x, 2), round(y, 2)], "id": n.get("id"), **({"level": 1} if t.get("railway") in LEVEL else {})})
    return out


def height(t, way):
    """A building's height in m as a line gives it (tools/build_line.py): OSM's `height`, its levels, else by its kind
    (the way's id varies the guess)."""
    h = None
    try:
        if "height" in t:
            h = float(t["height"].split()[0].replace(",", "."))
        elif "building:levels" in t:
            h = float(t["building:levels"].split(";")[0]) * 3.2 + 1.5
    except (ValueError, IndexError):
        pass
    if h is None:
        kind = t.get("building")
        h = 3.0 if kind in LOW else 7.0 + (way % 3) if kind in HOUSES else 22.0 if kind in ("church", "cathedral") else 14.0 + (way % 7) * 1.6
    return round(min(h, 120), 1)


def buildings(ways, xy, tracks, reach=BUILDING_REACH):
    """The buildings within `reach` of `tracks`: a line's records ({p: ring, h, k}) with OSM's way (`id`). A roof, a
    building site and a part that starts above the ground (an overhang, a passage) are left out, as on a line."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if "building" not in t or t["building"] in ("roof", "construction", "no") or len(e.get("geometry") or []) < 3:
            continue
        if t.get("building:min_level") or t.get("min_height"):
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [(float(a), float(b)) for a, b in zip(x, y)]
        r = ring(pts)
        if len(r) < 3 or not len(tree.query(shapely.LineString(pts), predicate="dwithin", distance=reach)):
            continue
        out.append({"p": r, "h": height(t, e.get("id") or 0), "k": t["building"][:12], "id": e.get("id")})
    return out


def city_buildings(root=ROOT, reach=BUILDING_REACH):
    """The buildings within `reach` of every track of data/city.graph.json, from the snapshot's OSM extract."""
    from geo import Frame
    import osm_local
    g, tracks = search_area(root)
    return cached_layer("buildings", [g, reach],
                        lambda: buildings(osm_local.ways(lambda t: "building" in t), Frame().xy, tracks, reach))


def city_tracks(root=ROOT):
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    return g, [shapely.LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]


def search_area(root):
    """Include the optional tiles in area queries. Leave city_tracks() strictly rails for physical tests."""
    import city_tiles
    import geo
    g, tracks = city_tracks(root)
    extra = city_tiles.extra(root)
    if extra:
        tracks.extend(shapely.box(*geo.tile_box(*c)) for c in extra)
        g = {**g, "extra tiles": extra}
    return g, tracks


def cached_layer(name, graph, build):
    """Share city layers across steps. Key the input geometry and projection even on a hit."""
    import hashlib
    import geo
    import osm_local
    from atomic import replacing
    cache = os.environ.get("TRAMDATA_CACHE")
    if not cache:
        return build()
    h = hashlib.sha256()
    for path in (__file__, track_graph.__file__, geo.__file__, osm_local.__file__, os.path.join(geo.GRID_DIR, geo.GRID)):
        with open(path, "rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    h.update(json.dumps([graph, osm_local.base_id(), shapely.__version__, shapely.geos_version,
                         geo.pyproj.__version__, geo.pyproj.proj_version_str], separators=(",", ":")).encode())
    path = os.path.join(cache, "city-osm", f"{name}-{h.hexdigest()}.bin")
    try:
        with open(path, "rb") as f:
            digest, body = f.read(32), f.read()
        if hashlib.sha256(body).digest() == digest:
            return json.loads(body)
    except (OSError, ValueError):
        pass
    result = build()
    body = json.dumps(result, separators=(",", ":")).encode()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "wb") as f:
        f.write(hashlib.sha256(body).digest())
        f.write(body)
    return result


def city_roads(root=ROOT):
    """(the graph's build, the roads, the crossing nodes) round every track of data/city.graph.json."""
    from geo import Frame
    import osm_local
    g, tracks = search_area(root)
    F = Frame()
    rs, cs = cached_layer("roads", g, lambda: [roads(osm_local.ways(is_road), F.xy, tracks),
                                             crossing_nodes(osm_local.nodes(is_crossing), F.xy, tracks)])
    return g["build"], rs, cs


def city_green(root=ROOT):
    """The green round every track of data/city.graph.json, from the snapshot's OSM extract."""
    from geo import Frame
    import osm_local
    g, tracks = search_area(root)
    return cached_layer("green", g, lambda: green(osm_local.ways(is_green), Frame().xy, tracks))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = city_green()
    print(f"green within {GREEN_REACH:.0f} m of the city's tracks: {len(out)} areas, {sum(a['t'] == 'wood' for a in out)} wood")
    _, rs, cs = city_roads()
    km = sum(shapely.LineString(r["p"]).length for r in rs) / 1000
    print(f"roads and footways within {ROAD_REACH:.0f} m: {len(rs)} ways, {km:.0f} km ({sum(r['f'] for r in rs)} footways, "
          f"{sum(r['c'] for r in rs)} for cars, {sum(r.get('z', 0) for r in rs)} painted crossings); crossing nodes within "
          f"{CROSSING_REACH:.0f} m of a track: {len(cs)} ({sum(c.get('level', 0) for c in cs)} level crossings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
