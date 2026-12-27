# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's slice of the city in a line's shape (#715 step 4, stage C): what the ground build reads of a line
(tools/ground_mesh.py `build(ln, within=box)`), taken from the city's files for one tile and the ring round it.

    python -P -E tools/city_tile.py e-1487_n-2089            # the slice: tracks, heights filled, survey areas
    python -P -E tools/city_tile.py e-1487_n-2089 --against  # its tracks against each line's that lists the tile
    python -P -E tools/city_tile.py --lines                  # the same over every tile the lines' ground files list
    python -P -E tools/city_tile.py --lines --beds [--every 10]   # the beds' surface (tools/bed_surface.py) from the
                                                             # slice against each line's, on every 10th tile
    python -P -E tools/city_tile.py --lines --rules          # the rules a line's route keys: decks in plan, rock
                                                             # tunnels, platforms, from the slice against each line's

What a slice holds (the stage's first pieces; the issue lists the rest):

- **A track is an edge** of the graph (data/city.graph.json) that reaches into the tile's box: its points `p`, its
  heights `zs` every 2 m from its first node (data/city.heights.json) with their gaps filled as a line's are
  (tools/line_heights.py `fill_gaps`: the lidar plus the edge's own lift, shifted to meet the heights at both sides),
  its `lift` and `styles` (data/city.styles.json), its `bed` (data/city.beds.json, tools/edge_beds.py), its `spans`,
  `ramps` and `tunnels` (data/city.decks.json, data/city.structures.json) as runs in metres from its first node, and
  its lean (`crossLevel`, `cant`). A line's track is a chain of OSM's ways within 60 m of its route; a tile holds
  every track. A slice has no route: the rules a line's route keys read each track as its own (tools/ground_mesh.py
  `paths_of`, `runs_of`; tools/ground_partition.py `_deck_context`).
- **The survey** is the areas of data/city.dtm.json whose ring reaches into the box (a line's reach 80 m from its
  route).
- **A platform** of data/city.platforms.json with a point in the box lies along its own track: the path trams run
  on it, its edge continued 150 m either way (tools/track_paths.py), with its top of rail (`rail`), its ends `s0`,
  `s1`, `side` and `far` along that path as a line's along its route (tools/placement.py `along`), and its stop type
  (`vienna`, placement.vienna on the survey round it). tools/ground_mesh.py `platform_planes` lays its plane on it.
  Of the five lines' 338 drawn platforms 325 are the slice's too, on the same side at 320 (the five apart drawn by a
  line along the other path), of the same stop type at all 325. The 13 others are a line's stops with no OSM platform
  (31 m back from the stop, 5 of them Vienna-type): the city flags them for review (tools/city_stops_review.py) and
  a platform the maintainer gives is one of the city's (2026-12-02).

The box is the tile with `ring` tiles round it (tools/ground_place.py `tiles_of`, tools/city_tiles.py `ring`): what a
tile's build may read (docs/knowledge.md, What a tile's ground reads).
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import city_tiles  # noqa: E402
import geo  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RING = 1
NEAR = 0.3   # m in plan: a line's track sample and an edge are one track (--against)


def cell(name):
    """(e, n) of a tile's name (tools/geo.py tile_name)."""
    m = re.fullmatch(r"e(-?\d+)_n(-?\d+)", name)
    if not m:
        raise SystemExit(f"not a tile's name: {name} (as e-1487_n-2089)")
    return int(m.group(1)), int(m.group(2))


def box_of(e, n, ring=RING, margin=None):
    """The local box (x0, y0, x1, y1) of the tile with `ring` tiles round it, or with `margin` metres round it."""
    if margin is not None:
        a = geo.tile_box(e, n)
        return (a[0] - margin, a[1] - margin, a[2] + margin, a[3] + margin)
    a, b = geo.tile_box(e - ring, n - ring), geo.tile_box(e + ring, n + ring)
    return (a[0], a[1], b[2], b[3])


class City:
    """The city's files a slice reads, each on first use."""

    def __init__(self, root=ROOT):
        self.root, self._kept = root, {}

    def file(self, name):
        if name not in self._kept:
            with open(os.path.join(self.root, "data", name), encoding="utf-8") as f:
                self._kept[name] = json.load(f)
            if name != "city.graph.json" and self._kept[name].get("graph") not in (None, self.graph["build"]):
                raise SystemExit(f"data/{name} is of graph {self._kept[name].get('graph')}, the graph is {self.graph['build']}")
        return self._kept[name]

    def has(self, name):
        return name in self._kept or os.path.exists(os.path.join(self.root, "data", name))

    @property
    def graph(self):
        return self.file("city.graph.json")

    @property
    def lines(self):
        if "lines" not in self._kept:
            self._kept["lines"] = city_tiles.edges(self.graph)
            self._kept["tree"] = shapely.STRtree(self._kept["lines"])
        return self._kept["lines"]

    def edges_in(self, box):
        """The edges that reach into the box, in their order."""
        _ = self.lines
        return sorted(int(k) for k in self._kept["tree"].query(shapely.box(*box), predicate="intersects"))

    def ground(self, box):
        """The city's tiles that reach into the box: [[e, n]] of those within city_tiles.REACH of a track, whole (the
        city's ground, tools/street_profile.py city_area). A slice's ground is these and not what lies near the
        tracks of its own box: a tile 1.1 km from the nearest track has none in its box and took the whole of it,
        while its neighbour with that track in its margin took the 1.2 km arc round it, and the two ended at
        different places along their shared side (10 of 904 sides of the lines' tiles, 162 points, #715)."""
        _ = self.lines
        (e0, e1), (n0, n1) = geo.tile_index([box[0], box[2]], [box[1], box[3]])
        cells = [(e, n) for e in range(int(e0), int(e1) + 1) for n in range(int(n0), int(n1) + 1)]
        if "ground" not in self._kept:
            self._kept["ground"] = dict.fromkeys(city_tiles.extra(self.root), True)
        ground = self._kept["ground"]
        missing = [c for c in cells if c not in ground]
        if missing:
            sq = shapely.box(*np.array([geo.tile_box(*c) for c in missing]).T)
            hit = self._kept["tree"].query(sq, predicate="dwithin", distance=city_tiles.REACH)[0]
            ground.update(dict.fromkeys(missing, False))
            for k in np.unique(hit):
                ground[missing[k]] = True
        return [list(c) for c in cells if ground[c]]


def runs(v):
    """A file's runs of one edge as [[from, to]] (each may carry more: a style, a source)."""
    return [[float(r[0]), float(r[1])] for r in (v or [])]


def track(city, e, surface=None):
    """Edge e as a drawn track: {edge, p, zs (m every `step` from its first node, None where nothing fills it), lift,
    styles, bed, spans, ramps, tunnels, crossLevel, cant, filled (m of heights that were gaps)}. `surface(xy)` -> the ground there,
    or None."""
    g, h, st = city.graph, city.file("city.heights.json"), city.file("city.styles.json")
    p = [[float(x), float(y)] for x, y in track_graph.edge_points(g, e)]
    zs = [None if z is None else z / 1000.0 for z in h["z"][e]]
    # (an edge without a lift of its own lies on its bed: no lift of its own, as a line's track on the default style)
    lift = {"step": st["lift"]["step"], "unit": st["lift"]["unit"], "v": list(st["lift"]["v"][e] or [])}
    filled = 0.0
    if surface is not None and any(z is None for z in zs) and len(p) > 1:
        import line_heights
        line = city.lines[e]

        def own(xy):
            z = surface(xy)
            if z is None:
                return None
            if not lift["v"]:
                return z
            k = min(max(line.project(shapely.Point(xy)) / lift["step"], 0.0), len(lift["v"]) - 1)
            return z + lift["v"][int(round(k))] * lift["unit"]
        filled = line_heights.fill_gaps([tuple(q) for q in p], zs, None, own, step=h["step"])
    out = {"edge": e, "p": p, "zs": zs, "step": h["step"], **({"lift": lift} if lift["v"] else {}), "styles": [[float(a), float(b), s] for a, b, s, *_ in st["styles"][e]],
           "filled": round(float(filled), 1)}
    if city.has("city.beds.json") and city.file("city.beds.json")["bed"][e]:
        out["bed"] = city.file("city.beds.json")["bed"][e]   # (tools/edge_beds.py: as a line's `tracks[].bed`)
    for key, name, field in (("spans", "city.decks.json", "spans"), ("ramps", "city.decks.json", "ramps"),
                             ("tunnels", "city.structures.json", "tunnels")):
        if city.has(name):
            out[key] = runs(city.file(name)[field][e])
    # (the rails' lean, + = the left rail lower as the edge is drawn: tools/edge_cross_level.py on paved track,
    # tools/edge_cant.py on dedicated track; bed_surface.Beds._tilt adds the two as a line's route does)
    for key, name in (("crossLevel", "city.crosslevel.json"), ("cant", "city.cant.json")):
        if city.has(name) and city.file(name)[key][e]:
            out[key] = {"step": city.file(name)["step"], "unit": city.file(name)["unit"], "v": city.file(name)[key][e]}
    return out


def areas(city, box):
    """The survey's areas (data/city.dtm.json) whose ring reaches into the box, with their index in the file. Read by
    box where the machine keeps the file's cut (tools/boxed.py): parsed whole it is 0.5 GB and 2.4 s of every build's
    process, and its 69,079 boxes 3 s more (#715)."""
    name = "city.dtm.json"
    if name not in city._kept:
        import boxed
        got = boxed.read(os.path.join(city.root, "data", name), "areas", boxed.ring_box, box)
        if got is not None:
            if got[0].get("graph") not in (None, city.graph["build"]):
                raise SystemExit(f"data/{name} is of graph {got[0].get('graph')}, the graph is {city.graph['build']}")
            city._kept["dtm head"] = got[0]   # (the file's other keys: its provenance, lowered())
            return got[1]
    key = "area boxes"
    if key not in city._kept:
        city._kept[key] = np.array([[min(q[0] for q in a["r"]), min(q[1] for q in a["r"]), max(q[0] for q in a["r"]), max(q[1] for q in a["r"])]
                                    for a in city.file("city.dtm.json")["areas"]])
    b = city._kept[key]
    hit = np.nonzero((b[:, 0] <= box[2]) & (b[:, 2] >= box[0]) & (b[:, 1] <= box[3]) & (b[:, 3] >= box[1]))[0]
    A = city.file("city.dtm.json")["areas"]
    return [(int(i), A[int(i)]) for i in hit]


LOWERED_REACH = 6.0   # m round the box: a lowered stretch's reach (ground_mesh.lowered_heights: its 4 m width / 2 and
                      # the 0.5 m its ramp of 1:8 climbs at most)


def lowered(city, box):
    """The city's kerb report's lowered stretches (tools/kerbs.py, #303) within LOWERED_REACH of the box, in the
    provenance's shape tools/ground_mesh.py `lowered_kerbs` reads from a survey file."""
    head = city._kept.get("dtm head")
    if head is None and "city.dtm.json" not in city._kept:
        areas(city, (np.inf, np.inf, -np.inf, -np.inf))   # (the boxed cut's head, no area parsed)
        head = city._kept.get("dtm head")
    if head is None:
        head = city.file("city.dtm.json")
    k = ((((head.get("provenance") or {}).get("lists") or {}).get("areas") or {}).get("checks") or {}).get("kerbs") or {}
    lo = k.get("lowered") or {}
    x0, y0, x1, y1 = box[0] - LOWERED_REACH, box[1] - LOWERED_REACH, box[2] + LOWERED_REACH, box[3] + LOWERED_REACH
    st = [s for s in lo.get("stretches") or [] if x0 <= s["x"] <= x1 and y0 <= s["y"] <= y1]
    return {"lists": {"areas": {"checks": {"kerbs": {"lowered": {"rule": lo.get("rule") or {}, "stretches": st}}}}}}


def survey_of(city, sl):
    """The survey a tile's ground reads in the place of a line's dtm.json (place_files.HELD): the slice's areas and the
    lowered stretches round its box (lowered()). With the areas alone every kerb of a tile stood at its plain height
    at the crossings, from the tiles' first ground (#1010) on: the city's survey holds 9,989 stretches with a height,
    a tile read none (#1145)."""
    return {"areas": [a for _, a in sl["areas"]], "provenance": lowered(city, sl["box"])}


PLATFORM_SURVEY = 15.0   # m round a platform's points: the survey its stop type is read from (placement.vienna: 12 m out)


def chain_heights(city, seq, surface=None):
    """The top of rail along a chain of edges ([(edge, dir)], tools/track_paths.py): (its points, heights every 2 m
    from its start as the edges' own (track(): gaps filled where `surface` is given), the step)."""
    kept = city._kept.setdefault("tracks", {})
    pts, ends, zs_of = [], [0.0], []
    for x, d in seq:
        if x not in kept:
            kept[x] = track(city, x, surface)
        t = kept[x]
        q = t["p"] if d > 0 else t["p"][::-1]
        for v in q:
            if not pts or pts[-1] != v:
                pts.append(v)
        ln = shapely.LineString(t["p"]).length
        ends.append(ends[-1] + ln)
        zs_of.append((t, d, ln))
    step = kept[seq[0][0]]["step"]
    out = []
    for k in range(int(ends[-1] // step) + 1):
        s = k * step
        i = min(int(np.searchsorted(ends, s, side="right")) - 1, len(zs_of) - 1)
        t, d, ln = zs_of[i]
        u = s - ends[i]
        out.append(z_at(t, u if d > 0 else ln - u))
    return pts, out, step


def platforms(city, box, surface=None):
    """The city's platforms (data/city.platforms.json) with a point in the box, each along its own track as the ground
    reads a line's (tools/placement.py place_platform; tools/ground_mesh.py platform_planes): {name, p, s0, s1, side,
    vienna (the kerb's offset of a Vienna-type stop, or null), far, rail: {p, zs, step}}, `rail` the path of the track
    it lies beside in the way trams run (tools/track_paths.py: the edge continued 150 m either way) with its top of rail.
    s0, s1 and side are along that path, a platform farther than placement.NEAR from it on average, or shorter than
    8 m or longer than 120 m along it, is left out (as a line's). The stop type is judged on the doors' side, from
    the survey's areas within PLATFORM_SURVEY m of the platform."""
    if not city.has("city.platforms.json") or not city.has("city.speeds.json"):
        return []
    import placement
    import track_paths
    if "track paths" not in city._kept:
        city._kept["track paths"] = track_paths.Tracks(city.graph, city.file("city.speeds.json")["dir"])
    T = city._kept["track paths"]
    x0, y0, x1, y1 = box
    out = []
    for pl in city.file("city.platforms.json")["platforms"]:
        if pl.get("edge") is None or not any(x0 <= q[0] < x1 and y0 <= q[1] < y1 for q in pl["p"]):
            continue
        rt, _ = T.path(pl["edge"])
        proj = [rt.nearest(*q[:2]) for q in pl["p"]]
        if any(v is None for v, _ in proj) or sum(d for _, d in proj) / len(proj) > placement.NEAR:
            continue
        at = placement.along(pl, rt, proj, rt)
        if at is None:
            continue
        seq, _ = T.chain(pl["edge"])
        pts, zs, step = chain_heights(city, seq, surface)
        vienna = None
        if at["side"] < 0 and city.has("city.dtm.json"):
            xs, ys = [q[0] for q in pl["p"]], [q[1] for q in pl["p"]]
            near = (min(xs) - PLATFORM_SURVEY, min(ys) - PLATFORM_SURVEY, max(xs) + PLATFORM_SURVEY, max(ys) + PLATFORM_SURVEY)
            vienna = placement.vienna(rt, placement.Survey([a for _, a in areas(city, near)]), at["s0"], at["s1"])
        out.append({"name": pl.get("name"), "p": pl["p"], "s0": at["s0"], "s1": at["s1"], "side": at["side"], "far": at["far"],
                    "vienna": vienna, "rail": {"p": [list(q) for q in pts], "zs": zs, "step": step}})
    return out


OSM = ("roads", "buildings", "green")   # (tools/city_osm.py's layers a slice takes, as a line's of the same names)


def osm_cache(city):
    """Where the city's OSM layers are kept once read: a file by the OSM extract (osm_local.base_id), the graph's build
    and tools/city_osm.py's text, beside osm_local's index (TRAMDATA_CACHE, else raw/osm/). Reading the three layers
    from the extract took 128 s a process (2026-12-03), nearly a tile's build."""
    import hashlib
    import osm_local
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "city_osm.py"), "rb") as f:
        code = hashlib.sha256(f.read()).hexdigest()[:8]
    cache = os.environ.get("TRAMDATA_CACHE")
    d = os.path.join(cache, "city-osm") if cache else os.path.join(osm_local.DIR, "city-osm")
    extra = city_tiles.extra(city.root)
    suffix = "-" + hashlib.sha256(json.dumps(extra).encode()).hexdigest()[:16] if extra else ""
    return os.path.join(d, f"{osm_local.base_id()}-{city.graph['build']}-{code}{suffix}.pickle")


def osm_layers(city, cache=True):
    """The city's OSM layers round its tracks (tools/city_osm.py: the roads and footways, the buildings, the green),
    read once: {name: [records, each with its points `p`]} and each record's box. Kept in a file (osm_cache) for the
    next process; cache=False reads the extract and writes none."""
    if "osm" not in city._kept:
        import pickle
        path = osm_cache(city) if cache else None
        got = None
        if path and os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    got = pickle.load(f)
            except (OSError, EOFError, pickle.UnpicklingError):
                got = None
        if got is None:
            import city_osm
            _, roads, _ = city_osm.city_roads(city.root)
            got = {"roads": roads, "buildings": city_osm.city_buildings(city.root), "green": city_osm.city_green(city.root)}
            if path:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                tmp = f"{path}.{os.getpid()}.part"
                with open(tmp, "wb") as f:
                    pickle.dump(got, f, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(tmp, path)   # (whole or not at all: several tiles' processes may write it at once)
        city._kept["osm"] = {k: (v, np.array([[min(q[0] for q in r["p"]), min(q[1] for q in r["p"]), max(q[0] for q in r["p"]),
                                                max(q[1] for q in r["p"])] for r in v]).reshape(-1, 4)) for k, v in got.items()}
    return city._kept["osm"]


def osm_in(city, box):
    """{name: the records of the city's OSM layer whose points' box reaches into the box}."""
    out = {}
    for k, (recs, b) in osm_layers(city).items():
        hit = np.nonzero((b[:, 0] <= box[2]) & (b[:, 2] >= box[0]) & (b[:, 1] <= box[3]) & (b[:, 3] >= box[1]))[0] if len(b) else []
        out[k] = [recs[int(i)] for i in hit]
    return out


def tubes(city, box):
    """The city's tunnels that reach into the box, in plan with their shapes (tools/tile_tunnels.py plans and shaped,
    #1152): the whole of each, from the city's whole files and IPR's raster over it, so that a tunnel is the same in
    every tile it passes and for every step of a tile's ground. Read once."""
    if "tubes" not in city._kept:
        import tile_tunnels
        need = ("city.heights.json", "city.structures.json", "city.dtm.json")
        if all(city.has(n) for n in need) and city.file("city.structures.json").get("tunnel_kinds"):
            import wall_lines
            under, decks = tile_tunnels.survey_levels(city.file("city.dtm.json"))
            ps = tile_tunnels.plans(city.graph, city.file("city.heights.json"), city.file("city.structures.json"), under, decks)[0]
            lidar, facts = wall_lines.ipr_lidar(), tile_tunnels.facts_of(city.root)
            walls = tile_tunnels.survey_walls(city.root)
            city._kept["tubes"] = [tile_tunnels.opened(tile_tunnels.shaped(p, lidar, facts), facts, walls) for p in ps]
        else:
            city._kept["tubes"] = []
    b = shapely.box(*box)
    return [p for p in city._kept["tubes"] if shapely.union_all([p.outline(), *p.approaches()]).intersects(b)]


def slice_of(city, e, n, ring=RING, surface=None, survey=True, osm=False, margin=None, box=None):
    """The tile's slice: {tile, box, graph, tracks, areas ([index in the city's file, the area]), platforms}, and with
    `osm` the city's OSM layers in the box (OSM: roads, buildings, green). The box: the tile and `ring` tiles round it,
    or `margin` metres round it (box_of), or `box` as given (several tiles': tools/city_ground.py's blocks)."""
    box = box or box_of(e, n, ring, margin)
    return {"tile": geo.tile_name(e, n), "box": list(box), "graph": city.graph["build"], "ground": city.ground(box),
            "tracks": [track(city, k, surface) for k in city.edges_in(box)],
            "areas": areas(city, box) if survey and city.has("city.dtm.json") else [],
            "platforms": platforms(city, box, surface), "tubes": tubes(city, box) if survey else [],
            **(osm_in(city, box) if osm else {})}


def z_at(t, s):
    """A track's height at s metres along it (between its samples), None beside a gap."""
    k = min(max(s / t["step"], 0.0), len(t["zs"]) - 1.000001)
    i = int(k)
    a, b = t["zs"][i], t["zs"][i + 1]
    return None if a is None or b is None else a + (b - a) * (k - i)


def against(sl, line, e, n):
    """The slice's tracks against a line's drawn tracks inside the middle tile: {line_m, city_m (metres of track in
    the tile), shared_m (of the line's, an edge within NEAR), dz (the heights' differences, m, where both have one,
    a sample every 2 m of the line's track), bed_m (of the line's track with a bed)}."""
    mid = shapely.box(*geo.tile_box(e, n))
    edges = [shapely.LineString(t["p"]) for t in sl["tracks"]]
    tree = shapely.STRtree(edges) if edges else None
    out = {"line_m": 0.0, "city_m": float(sum(g.intersection(mid).length for g in edges)), "shared_m": 0.0, "dz": [], "bed_m": 0.0}
    for t in line.get("tracks", []):
        if len(t["p"]) < 2:
            continue
        g = shapely.LineString([q[:2] for q in t["p"]])
        part = g.intersection(mid).length
        if not part:
            continue
        out["line_m"] += part
        out["bed_m"] += part if t.get("bed") else 0.0
        step = 2.0
        for k in range(int(g.length // step) + 1):
            q = g.interpolate(k * step)
            if not mid.contains(q) or tree is None:
                continue
            j = int(tree.nearest(q))
            if edges[j].distance(q) > NEAR:
                continue
            out["shared_m"] += step
            za = None
            if t.get("zs"):
                i = min(k, len(t["zs"]) - 1)
                za = t["zs"][i]
            zb = z_at(sl["tracks"][j], edges[j].project(q))
            if za is not None and zb is not None:
                out["dz"].append(zb - za)
    return out


def as_line(sl):
    """The slice in a line's shape with no route, as the ground's tools take one (tools/bed_surface.py Beds: every
    track by its own heights, lift, styles, bed and cross level)."""
    step = sl["tracks"][0]["step"] if sl["tracks"] else 2.0
    return {"line": "city", "tile": sl["tile"], "box": sl.get("box"), "ground": sl.get("ground"), "heights": {"step": step},
            "tracks": [t for t in sl["tracks"] if len(t["p"]) > 1 and all(z is not None for z in t["zs"])],
            "platforms": sl.get("platforms") or [], "tubes": sl.get("tubes") or [], **{k: sl[k] for k in OSM if k in sl}}


def beds_against(sl, line_beds, e, n):
    """The beds' surface built from the slice against a line's (bed_surface.Beds of its file), inside the middle tile,
    at the line's own bed rows: each row's two rails and a point half way to each edge. {points (with the line's
    surface), both (the slice's has one too), dz (m, the slice's less the line's), dtilt (m: the difference of the two
    rails' height difference, per row with both rails in both)}."""
    import bed_surface
    mid = geo.tile_box(e, n)
    mine = bed_surface.Beds(as_line(sl))
    xs, ys, row = [], [], []
    for rows in line_beds.rows:
        for x, y, nx, ny, off, _ in rows:
            if not (mid[0] <= x < mid[2] and mid[1] <= y < mid[3]):
                continue
            for o in ((off[0] + off[1]) / 2, off[1], off[2], (off[2] + off[3]) / 2):
                xs.append(x + nx * o)
                ys.append(y + ny * o)
            row.append(len(xs) - 4)
    out = {"points": 0, "both": 0, "dz": np.zeros(0), "dtilt": np.zeros(0)}
    if not xs:
        return out
    a, b = line_beds.surface_at(xs, ys), mine.surface_at(xs, ys)
    has = np.isfinite(a)
    both = has & np.isfinite(b)
    out.update(points=int(has.sum()), both=int(both.sum()), dz=(b - a)[both])
    r = np.asarray(row)
    ok = both[r + 1] & both[r + 2]
    out["dtilt"] = ((b[r + 2] - b[r + 1]) - (a[r + 2] - a[r + 1]))[ok]
    return out


def rules_against(sl, line, e, n, lidar):
    """The rules a line's route keys, from the slice against the line's, inside the middle tile (tools/ground_mesh.py):
    {deck: [m2 of the line's decks in plan (span_decks), the slice's, both], rock: [the same of the rock tunnels'
    corridors (rock_tunnels, TUNNEL_ACROSS either side)], platforms: [the line's drawn with a point in the tile, of
    them the slice's too (by their points), the same side, the same stop type, the most metres apart along]}."""
    import ground_mesh as gm
    mid = shapely.box(*geo.tile_box(e, n))
    mine = as_line(sl)

    def areas(L):
        d = gm.span_decks(L)
        paths = gm.paths_of(L)
        rock = [shapely.ops.substring(paths[k][0], max(a - gm.TUNNEL_OUT, 0.0), b + gm.TUNNEL_OUT).buffer(gm.TUNNEL_ACROSS, cap_style="flat")
                for a, b, k in map(gm._run, gm.rock_tunnels(L, lidar))]
        return (d.intersection(mid) if d is not None else shapely.Polygon(),
                shapely.union_all(rock).intersection(mid) if rock else shapely.Polygon())
    (da, ra), (db, rb) = areas(line), areas(mine)
    out = {"deck": [da.area, db.area, da.intersection(db).area], "rock": [ra.area, rb.area, ra.intersection(rb).area]}
    by_p = {tuple(tuple(q[:2]) for q in pf["p"]): pf for pf in mine["platforms"]}
    n_ = same = side = kind = 0
    apart = 0.0
    for pf in line.get("platforms") or []:
        if pf.get("path") is None or not any(mid.contains(shapely.Point(q[:2])) for q in pf["p"]):
            continue
        n_ += 1
        c = by_p.get(tuple(tuple(q[:2]) for q in pf["p"]))
        if c is None:
            continue
        same += 1
        side += c["side"] == pf["side"]
        a, b = pf.get("vienna"), c["vienna"]
        kind += (a is None) == (b is None) and (a is None or abs(a - b) < 0.5)
        apart = max(apart, abs((c["s1"] - c["s0"]) - (pf["s1"] - pf["s0"])))
    out["platforms"] = [n_, same, side, kind, apart]
    return out


def terrain():
    from import_track_heights import Terrain
    T = Terrain()

    def at(xy):
        z = T([xy[0]], [xy[1]])[0]
        return None if z is None or z != z else float(z)
    return at


def summary(sl):
    tr = sl["tracks"]
    m = sum(shapely.LineString(t["p"]).length for t in tr)
    gaps = sum(z is None for t in tr for z in t["zs"])
    return (f"{sl['tile']} (graph {sl['graph']}): {len(tr)} edges reach its box, {m / 1000:.2f} km; {sum(t['filled'] for t in tr):.0f} m of "
            f"heights filled, {gaps} samples left without one; {len(sl['areas'])} survey areas")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tiles", nargs="*", help="tile names (e-1487_n-2089)")
    ap.add_argument("--ring", type=int, default=RING)
    ap.add_argument("--against", action="store_true", help="the tracks against each line's that lists the tile")
    ap.add_argument("--lines", action="store_true", help="--against over every tile the lines' ground files list")
    ap.add_argument("--beds", action="store_true", help="the beds' surface from the slice against each line's")
    ap.add_argument("--rules", action="store_true", help="the rules a line's route keys (decks, rock tunnels, platforms) "
                                                         "from the slice against each line's")
    ap.add_argument("--every", type=int, default=1, help="--lines: every n-th tile")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    city = City()
    listed = city_tiles.listed()
    cells = sorted(listed)[::a.every] if a.lines else [cell(t) for t in a.tiles]
    if not cells:
        ap.error("a tile's name, or --lines")
    surface = terrain()
    files, tot, beds, bt, rt = {}, {}, {}, {}, {}
    lidar = None
    if a.rules:
        import wall_lines
        lidar = wall_lines.ipr_lidar()
    for e, n in cells:
        sl = slice_of(city, e, n, a.ring, surface, survey=not a.lines)
        if not a.lines:
            print(summary(sl))
        if not (a.against or a.lines or a.beds or a.rules):
            continue
        for ln in listed.get((e, n), []):
            if ln not in files:
                with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
                    files[ln] = json.load(f)
            if a.rules:
                r = rules_against(sl, files[ln], e, n, lidar)
                t = rt.setdefault(ln, {"tiles": 0, "deck": np.zeros(3), "rock": np.zeros(3), "platforms": np.zeros(4), "apart": 0.0})
                t["tiles"] += 1
                t["deck"] += r["deck"]
                t["rock"] += r["rock"]
                t["platforms"] += r["platforms"][:4]
                t["apart"] = max(t["apart"], r["platforms"][4])
                if not a.lines:
                    print(f"   line {ln}: decks in plan {r['deck'][0]:.0f} m2, the slice's {r['deck'][1]:.0f}, both {r['deck'][2]:.0f}; "
                          f"rock tunnels {r['rock'][0]:.0f} / {r['rock'][1]:.0f} / {r['rock'][2]:.0f} m2; platforms {r['platforms'][0]}, "
                          f"the slice's {r['platforms'][1]}, side {r['platforms'][2]}, stop type {r['platforms'][3]}, "
                          f"{r['platforms'][4]:.1f} m apart at most")
                continue
            if a.beds:
                if ln not in beds:
                    import bed_surface
                    beds[ln] = bed_surface.Beds(files[ln])
                r = beds_against(sl, beds[ln], e, n)
                t = bt.setdefault(ln, {"tiles": 0, "points": 0, "both": 0, "dz": [], "dtilt": []})
                t["tiles"] += 1
                t["points"] += r["points"]
                t["both"] += r["both"]
                t["dz"].append(r["dz"])
                t["dtilt"].append(r["dtilt"])
                if not a.lines:
                    d, dt = np.abs(r["dz"]), np.abs(r["dtilt"])
                    print(f"   line {ln} beds: {r['points']} points of its rows, {r['both']} on the slice's beds too; within 1 cm "
                          f"{100 * float((d <= .01).mean()) if len(d) else 0:.1f} %, 3 cm {100 * float((d <= .03).mean()) if len(d) else 0:.1f} %, "
                          f"the most {float(d.max()) * 1000 if len(d) else 0:.0f} mm; the rails' tilt within 5 mm "
                          f"{100 * float((dt <= .005).mean()) if len(dt) else 0:.1f} %")
                continue
            r = against(sl, files[ln], e, n)
            t = tot.setdefault(ln, {"tiles": 0, "line_m": 0.0, "city_m": 0.0, "shared_m": 0.0, "bed_m": 0.0, "dz": []})
            t["tiles"] += 1
            for k in ("line_m", "city_m", "shared_m", "bed_m"):
                t[k] += r[k]
            t["dz"] += r["dz"]
            if not a.lines:
                d = np.abs(np.array(r["dz"])) if r["dz"] else np.array([0.0])
                print(f"   line {ln}: its tracks {r['line_m']:.0f} m in the tile ({r['bed_m']:.0f} m with a bed), the city's {r['city_m']:.0f} m; "
                      f"{r['shared_m']:.0f} m of the line's on an edge; heights apart: median {np.median(d) * 1000:.0f} mm, "
                      f"over 1 cm {int((d > .01).sum()) * 2} m, the most {d.max() * 1000:.0f} mm")
    if a.lines and a.rules:
        print("| line | tiles | decks in plan: the line's | the slice's | both | rock tunnels: the line's | the slice's | both | "
              "platforms | the slice's too | the same side | the same stop type | the most apart along |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for ln, t in sorted(rt.items(), key=lambda kv: (len(kv[0]), kv[0])):
            d, r, p = t["deck"], t["rock"], t["platforms"]
            print(f"| {ln} | {t['tiles']} | {d[0]:,.0f} m2 | {d[1]:,.0f} m2 | {d[2]:,.0f} m2 | {r[0]:,.0f} m2 | {r[1]:,.0f} m2 | {r[2]:,.0f} m2 | "
                  f"{p[0]:.0f} | {p[1]:.0f} | {p[2]:.0f} | {p[3]:.0f} | {t['apart']:.1f} m |")
        return 0
    if a.lines and a.beds:
        print("| line | tiles | points of its bed rows | on the slice's beds too | within 1 cm | 3 cm | 10 cm | the most | "
              "the rails' tilt within 2 mm | 5 mm | 10 mm |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for ln, t in sorted(bt.items(), key=lambda kv: (len(kv[0]), kv[0])):
            d, dt = np.abs(np.concatenate(t["dz"])), np.abs(np.concatenate(t["dtilt"]))
            if not len(d):
                continue
            print(f"| {ln} | {t['tiles']} | {t['points']} | {100 * t['both'] / max(1, t['points']):.1f} % | "
                  + " | ".join(f"{100 * float((d <= v).mean()):.1f} %" for v in (.01, .03, .10))
                  + f" | {float(d.max()) * 1000:.0f} mm | " + " | ".join(f"{100 * float((dt <= v).mean()):.1f} %" for v in (.002, .005, .010)) + " |")
        return 0
    if a.lines:
        print("| line | tiles | its tracks in them | on an edge of the city | the city's tracks in them | heights apart: median | over 1 cm | over 5 cm | the most |")
        print("|---|---|---|---|---|---|---|---|---|")
        for ln, t in sorted(tot.items(), key=lambda kv: (len(kv[0]), kv[0])):
            d = np.abs(np.array(t["dz"])) if t["dz"] else np.array([0.0])
            print(f"| {ln} | {t['tiles']} | {t['line_m'] / 1000:.1f} km | {t['shared_m'] / 1000:.1f} km | {t['city_m'] / 1000:.1f} km | "
                  f"{np.median(d) * 1000:.0f} mm | {int((d > .01).sum()) * 2} m | {int((d > .05).sum()) * 2} m | {d.max() * 1000:.0f} mm |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
