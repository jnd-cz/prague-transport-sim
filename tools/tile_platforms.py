# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops' platforms the survey does not draw, as raised strips, and every stop's sign and rule's shelter, cut to
the city's 500 m tiles (#1058, #31).

    python -P -E tools/tile_platforms.py    # the tiles' platforms layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure

**The strips.** The build lays one for every stop of the city whose record has a `strip` (data/city.placement.json,
tools/stop_platform.py: its ends along the track, `inner` and `outer` m right of it the way trams run): cross-sections
about every STEP m, the top TOP m over the top of rail there (data/city.heights.json), a kerb face down to KERB_UNDER m
under the rail on the track's side, down to the tiles' ground on the far side and at both ends. A cross-section with a
point of the strip within CLEAR m of another track's line is left out with the pieces beside it (#581: a strip across
a loop's tracks). (A line's world laid such a strip at every start along its own route until the tiles had them.)

**The signs and the rule's shelters** (`furniture`): each stop's sign at its pole (the record's `post`: a place on the
track and the metres left of it the way trams run) and its rule's shelter (`shelter`: the same, and its model), for
every stop and direction: the page stands them from the tiles for whatever track the tram is on, in place of its own
rules along one route (src/platforms.js buildStop and buildPlatforms until #1058). Each with its heading (the way
trams run there, the chord over CHORD m either side, as the page's routes offset a point), the stop's name, its
platform's letter and lines (data/city.stops.json) and whether it is a request stop.
- **The height** each stands on: the tiles' ground at its place where the survey draws the stop's platform or the
  stop is Vienna-type (the sidewalk), and that ground is within STAND_NEAR m of the strip's top there (a deck over
  the stop, a hole in the ground: not it); else TOP m over the top of rail, the strip's top. (The page stood them TOP
  over the rail everywhere but at a line's own Vienna-type stops.) One with neither height is left out and counted.

**PID boards** (#1572): data/truth.json identifies the platforms with a display (board_sites). Its mast stands at the
fact's `at` where it was read on the orthophoto (board_read), and says `read`; else it is estimated from the post along
the track, clear of shelters and within the platform's band (board_place). Where the ground is another
level, stand the mast on the tile's walkable bridge deck near rail height (Lihovar D, above another sidewalk).
Each board goes to the tile of its own mast.

**Where each goes:** a strip to the tile its middle lies in, whole; a sign or a shelter to the tile of its own point.
A strip whose ends lie on two edges of the graph is left out and counted (none on graph 5aebb959).

**A tile's file** (tools/tile_file.py), in its objects file: the header holds the origin `o` [x, y, z] (the tile's
middle, the strips' mean height, else the signs'), `strips`, how many, and `runs` [the tops' vertices, the kerbs'
vertices]; `signs` [{id (the stop's), x, y, z, h (the heading, radians from east), name, code, lines, request}] and
`shelters` [{id, x, y, z, h, model, name}]; `boards` [{id, x, y, z, h, name, code, back, across, read}]; the payload Float32 x, y, z of each triangle's corners from `o`, the
tops' triangles first, then the kerbs'. The index's layer entry says `furniture`: FURNITURE.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "platforms"
STEP = 2.0          # m: a cross-section about this often along the strip
TOP = 0.18          # m: the strip's top over the top of rail (src/platforms.js)
KERB_UNDER = 0.06   # m under the top of rail the kerb's face on the track's side goes down to
GROUND_UNDER = 0.05  # m: the far face goes this far into the ground, and stays this far under the top at least
CLEAR = 0.8         # m: no cross-section with a point this near another track's line (src/platforms.js STRIP_CLEAR)
FURNITURE = 1       # the signs' and shelters' records as the page reads them (src/tileObjects.js)
CHORD = 3.0         # m either side: the chord a sign's heading is read over (src/route.js offset)
STAND_NEAR = 1.0    # m: the ground a sign stands on is no further than this from the strip's top there
TRAM_SIDE = 1.3      # m from the track's axis a PID board's panel stays off where its mast was read (a tram is 2.5 m wide)
READ_FAR = 12.0      # m right of the track a mast read stands at most (Nádraží Vysočany I: 10.4, a Vienna-type stop's wide sidewalk)


def sections(m0, m1):
    """The metres of a strip's cross-sections from m0 to m1 along its edge."""
    n = max(2, math.ceil(abs(m1 - m0) / STEP))
    return [m0 + (m1 - m0) * k / n for k in range(n + 1)]


def strip(at, heading, rail, d, m0, m1, inner, outer, ground, clear):
    """One strip's triangles: (tops [(3, 3)], kerbs [(3, 3)], the metres left out). `at(m)`, `heading(m)`: the track's
    point and unit heading at m of its edge; `rail(m)`: its top of rail; `d`: +1 where trams run the edge's way;
    `ground(x, y)`: the tiles' ground, NaN off it; `clear(points)`: whether no other track is within CLEAR m of them."""
    def cross(m):
        (x, y), (hx, hy) = at(m), heading(m)
        rx, ry = hy * d, -hx * d                       # (to the right the way trams run)
        off = lambda lat: (x + rx * lat, y + ry * lat)  # noqa: E731
        probe, lat = [], inner + CLEAR
        while lat <= outer + 1e-6:
            probe.append(off(lat))
            lat += 0.5
        if probe and not clear(probe):
            return None
        zt, (ix, iy), (ox, oy) = rail(m), off(inner), off(outer)
        top, zg = zt + TOP, ground(ox, oy)
        # (off the tiles, or the ground over STAND_NEAR m under the rail, a stop on a deck the tiles' ground lies far
        # under, Lihovar's on the bridge's approach 9 m over it: the far face as the track's side, no wall down to it)
        if not math.isfinite(zg) or zg < zt - STAND_NEAR:
            zg = zt - KERB_UNDER
        else:
            zg = min(top - GROUND_UNDER, zg - GROUND_UNDER)
        return {"I": (ix, iy), "O": (ox, oy), "zi": zt - KERB_UNDER, "zg": zg, "top": top}

    tops, kerbs = [], []
    quad = lambda out, a, b, c, e: out.extend(((a, b, c), (a, c, e)))  # noqa: E731
    end = lambda c: quad(kerbs, (*c["I"], c["zi"]), (*c["O"], c["zg"]), (*c["O"], c["top"]), (*c["I"], c["top"]))  # noqa: E731
    S = sections(m0, m1)
    prev, left = None, 0.0
    for k, m in enumerate(S):
        c = cross(m)
        if c is None:
            if prev:
                end(prev)
            if k:
                left += abs(m1 - m0) / (len(S) - 1)
            prev = None
            continue
        if prev:
            p = prev
            quad(tops, (*p["I"], p["top"]), (*c["I"], c["top"]), (*c["O"], c["top"]), (*p["O"], p["top"]))
            quad(kerbs, (*p["I"], p["zi"]), (*c["I"], c["zi"]), (*c["I"], c["top"]), (*p["I"], p["top"]))
            quad(kerbs, (*p["O"], p["zg"]), (*c["O"], c["zg"]), (*c["O"], c["top"]), (*p["O"], p["top"]))
        else:
            end(c)
        prev = c
    if prev:
        end(prev)
    return tops, kerbs, left


def build(stops, net, rail_of, ground, other_tracks, T, E0, N0):
    """{(e, n): [(tops, kerbs)]} of the stops' strips, and the counts. `rail_of(e)`: m -> the top of rail on edge e, or
    None where the edge has no heights; `other_tracks(e, points)`: the least distance from the points to a track's
    line that is not edge e's."""
    out, counts = {}, {"strips": 0, "drawn": 0, "two edges": 0, "no heights": 0, "left out, m": 0.0, "metres": 0.0}
    for st in stops:
        if "strip" not in st:
            continue
        counts["strips"] += 1
        (e0, m0), (e1, m1), inner, outer = st["strip"]
        if e0 != e1:
            counts["two edges"] += 1
            continue
        rail = rail_of(e0)
        if rail is None:
            counts["no heights"] += 1
            continue
        tops, kerbs, left = strip(lambda m, e=e0: net.at(e, m), lambda m, e=e0: net.heading(e, m), rail, st["dir"], m0, m1, inner, outer,
                                  ground, lambda pts, e=e0: other_tracks(e, pts) >= CLEAR)
        counts["left out, m"] += left
        if not tops:
            continue
        counts["drawn"] += 1
        counts["metres"] += abs(m1 - m0) - left
        x, y = net.at(e0, (m0 + m1) / 2)
        out.setdefault((math.floor((x + E0) / T), math.floor((y + N0) / T)), []).append((tops, kerbs))
    return out, counts


def board_deck(layer, x, y, top):
    """Height of a walking surface (not the slab, street below or a roof) near the platform top."""
    header, payload = layer
    ox, oy, oz = header["o"]
    a = np.frombuffer(payload, "<f4").reshape(-1, 3)
    best, start = None, 0
    for cls, (n, *_) in zip(header["classes"], header["runs"]):
        end = start + n
        if cls in ("platform", "sidewalk", "island", "paved"):
            for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in a[start:end].astype(float).reshape(-1, 3, 3):
                d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if not d:
                    continue
                u = ((by - cy) * (x - ox - cx) + (cx - bx) * (y - oy - cy)) / d
                v = ((cy - ay) * (x - ox - cx) + (ax - cx) * (y - oy - cy)) / d
                if min(u, v, 1 - u - v) < -1e-7:
                    continue
                z = float(oz + u * az + v * bz + (1 - u - v) * cz)
                if abs(z - top) <= STAND_NEAR and (best is None or abs(z - top) < abs(best - top)):
                    best = z
        start = end
    return best


def board_decks(index, root=ROOT):
    """Look up only tiles under elevated boards. Deck triangles belong to the tile of their centroid, so
    include neighbours within the deck mesh size. Use this build's layer first (stepcache, #1243)."""
    from tile_decks import MESH
    T, (E0, N0) = index["tile"], index["origin"]
    by = {(t["e"], t["n"]): t for t in index["tiles"] if "decks" in t}
    cache = {}

    def at(x, y, top):
        def near(q):
            return range(math.floor((q - MESH) / T), math.floor((q + MESH) / T) + 1)

        for e in near(x + E0):
            for n in near(y + N0):
                t = by.get((e, n))
                if not t:
                    continue
                name = t["name"]
                if name not in cache:
                    digest = t["decks"]["digest"]
                    path = tile_file.path(name, "decks", root)
                    blob = None
                    if os.path.exists(path):
                        with open(path, "rb") as f:
                            blob = f.read()
                    if not blob or tile_file.digest(blob) != digest:
                        blob = tile_file.blob(name, "decks", root)
                    if not blob or tile_file.digest(blob) != digest:
                        raise ValueError(f"{name}: build decks before platforms")
                    cache[name] = tile_file.unpack(blob)
                z = board_deck(cache[name], x, y, top)
                if z is not None:
                    return z
        return None

    return at


def board_sites(truth):
    """data/truth.json's platforms with a PID board: {id: fact}. One that `pidBoardsAbsent` says has none may not be among them."""
    both = set(truth["pidBoards"]) & set(truth.get("pidBoardsAbsent") or {})
    if both:
        raise ValueError(f"PID boards both there and absent in data/truth.json: {sorted(both)}")
    return truth["pidBoards"]


def board_read(st, at, net, way):
    """The same as board_place for a mast read on the orthophoto, `at` [x, y]: its metres along the stop's edge, left of the track, and
    behind the post. It may stand off the drawn band (a sidewalk is wider), but by the platform and with its panel clear of the trams."""
    d, ahead = st["dir"], way(*st["point"], st["dir"])
    edges = dict.fromkeys([st["point"][0], st["p0"][0], st["p1"][0]])   # (a platform may run on over the next edge)
    e, t = min(((e, net.project(e, *at)) for e in edges), key=lambda q: math.dist(net.at(*q), at))
    (x, y), (hx, hy) = net.at(e, t), way(e, t, d)
    if e != st["point"][0] and hx * ahead[0] + hy * ahead[1] < 0:       # (the next edge, drawn the other way: as stand())
        hx, hy, d = -hx, -hy, -d
    across = (at[0] - x) * hy - (at[1] - y) * hx
    off = max([0.0, math.dist((x + hy * across, y - hx * across), at)]
              + [side * d * (stop - t) for side, (edge, stop) in ((1, st["p0"]), (-1, st["p1"])) if edge == e])
    if off > 2 or across - 1.32 < TRAM_SIDE or across > READ_FAR:
        raise ValueError(f"{st['id']}: the PID board read at {at} is not on its platform ({off:.1f} m past its end, {across:.1f} m right of the track)")
    px, py = net.at(*st["post"][0])
    return (e, t), -across, round((px - x) * hx + (py - y) * hy, 1)


def board_place(st, net, way, shelters):
    """Place and metres right of the track for a PID mast. The 1.40 m housing reaches 1.32 m towards the
    track from the mast, so leave at least 1.50 m on that side. Aim a metre inside the far edge for railings
    (Palackého náměstí, Okrouhlická). On a narrow platform keep the whole 30 cm foot inside the band.
    Legacy tiles use the same estimates in src/pidBoards.js until their next rebuild."""
    (e, m), _ = st["post"]
    d = st["dir"]
    inner, outer = st["band"]
    across = round(max(inner + 1.5, min(4.0, outer - 1.0)), 2)
    if across + 0.16 > outer or st["point"][0] != e:
        raise ValueError(f"{st['id']}: check PID board clearance or post edge")
    # Keep ahead of the rule shelter at 12 m. For surveyed shelters all we have here is their centre.
    # Allow for half a double shelter (4 m) plus clearance, and move behind it if necessary.
    back = 7 if st.get("shelter") else 8
    while True:
        t = m - d * back
        if not (0 <= t <= net.length[e]) or any(edge == e and side * d * (t - stop) < 0.16
                                                for side, (edge, stop) in ((1, st["p0"]), (-1, st["p1"]))):
            raise ValueError(f"{st['id']}: no room for PID board on the platform")
        x, y = net.at(e, t)
        hx, hy = way(e, t, d)
        if not any(abs((sx - x) * hx + (sy - y) * hy) < 5 and -2.5 < (sx - x) * hy - (sy - y) * hx - across < 1.4
                   for sx, sy in shelters):
            return (e, t), -across, back
        back = max(15, back + 1)


def furniture(stops, platform_of, net, rail_of, ground, T, E0, N0, *, boards=None, shelters=(), deck=None):
    """{(e, n): {"signs": [...], "shelters": [...], "boards": [...]}} of every stop's sign and rule's shelter, and the counts.
    `platform_of`: {stop id: its record of data/city.stops.json (code, lines)}; `net.at(e, m)`, `net.length[e]`;
    `rail_of`, `ground`: as build()'s."""
    out, boards = {}, boards or {}
    counts = {"signs": 0, "shelters": 0, "boards": 0, "on deck": 0, "on the ground": 0, "on the top": 0, "ground too far": 0, "no height": 0,
              "off": [], "far": []}   # (the ground's height over the strip's top where a thing stands on it; the ones too far)

    def way(e, m, d):
        a, b = net.at(e, max(0.0, m - CHORD)), net.at(e, min(net.length[e], m + CHORD))
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        return (b[0] - a[0]) / ln * d, (b[1] - a[1]) / ln * d

    def stand(st, place, off, ahead, kind):
        """(x, y, z, heading) of a thing `off` m left of the track at `place` the way trams run, or None."""
        e, m = place
        hx, hy = way(e, m, st["dir"])
        if e != st["point"][0] and hx * ahead[0] + hy * ahead[1] < 0:   # (the next edge, drawn the other way)
            hx, hy = -hx, -hy
        x0, y0 = net.at(e, m)
        x, y = x0 - hy * off, y0 + hx * off
        rail = rail_of(e)
        top = rail(m) + TOP if rail is not None else None
        zg = ground(x, y) if st.get("surveyed") or st.get("vienna") is not None else math.nan
        zd = None
        if kind == "boards" and deck and top is not None and (not math.isfinite(zg) or abs(zg - top) > STAND_NEAR):
            zd = deck(x, y, top)
        if zd is not None:
            counts["on deck"] += 1
            z = zd
        elif math.isfinite(zg) and (top is None or abs(zg - top) <= STAND_NEAR):
            counts["on the ground"] += 1
            if top is not None:
                counts["off"].append(zg - top)
            z = zg
        elif top is not None:
            counts["ground too far" if math.isfinite(zg) else "on the top"] += 1
            if math.isfinite(zg):
                counts["far"].append((st["name"], st["id"], round(zg - top, 2)))
            z = top
        else:
            counts["no height"] += 1
            return None
        return round(x, 2), round(y, 2), round(z, 2), round(math.atan2(hy, hx), 4)

    for st in stops:
        if "post" not in st:
            continue
        ahead = way(st["point"][0], st["point"][1], st["dir"])
        p = platform_of.get(st["id"]) or {}
        read = boards[st["id"]].get("at") if st["id"] in boards else None
        board = board_read(st, read, net, way) if read else board_place(st, net, way, shelters) if st["id"] in boards else None
        for kind, rec in (("signs", st["post"]), ("shelters", st.get("shelter")), ("boards", board)):
            at = rec and stand(st, rec[0], rec[1], ahead, kind)
            if not at:
                continue
            x, y, z, h = at
            d = {"id": st["id"], "x": x, "y": y, "z": z, "h": h, "name": st["name"]}
            if kind == "signs":
                d.update(code=p.get("code"), lines=p.get("lines") or [], request=bool(st.get("request")))
            elif kind == "boards":
                d.update(code=p.get("code"), back=rec[2], across=round(-rec[1], 2), **({"read": True} if read else {}))
            else:
                d["model"] = rec[2]
            counts[kind] += 1
            out.setdefault((math.floor((x + E0) / T), math.floor((y + N0) / T)), {"signs": [], "shelters": [], "boards": []})[kind].append(d)
    missing = set(boards) - {b["id"] for tile in out.values() for b in tile["boards"]}
    if missing or counts["boards"] != len(boards):
        raise ValueError(f"unplaced or duplicate PID boards: {sorted(missing)}")
    return out, counts


def platforms_file(name, graph, strips, box, things=None):
    tops = np.array([t for s in strips for t in s[0]], dtype=float).reshape(-1, 3)
    kerbs = np.array([t for s in strips for t in s[1]], dtype=float).reshape(-1, 3)
    things = things or {"signs": [], "shelters": []}
    zs = tops[:, 2] if len(tops) else np.array([t["z"] for k in ("signs", "shelters", "boards") for t in things.get(k, [])])
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(zs.mean()), 2)]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "strips": len(strips), "runs": [len(tops), len(kerbs)],
              "signs": things["signs"], "shelters": things["shelters"], "boards": things.get("boards", [])}
    return tile_file.pack(header, (np.concatenate([tops, kerbs]) - np.asarray(o)).astype("<f4").tobytes())


def write(out, graph, index, root=ROOT, things=None):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]. `out`: the
    tiles' strips; `things`: their signs and shelters (furniture)."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes = set(), []
    things = things or {}
    for e, n in sorted(set(out) | set(things)):
        strips = out.get((e, n), [])
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = platforms_file(name, graph, strips, box, things.get((e, n)))
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        th = things.get((e, n)) or {"signs": [], "shelters": []}
        count = len(strips) + sum(len(th.get(k, [])) for k in ("signs", "shelters", "boards"))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": count}
        sizes.append(len(blob))
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no strip now: its old file)
    index.setdefault("layers", {})[LAYER] = {"top": TOP, "furniture": FURNITURE}
    import sources
    index["provenance"] = sources.stamp("tile_platforms.py", prev=index.get("provenance"), lists={
        "platforms": sources.single("stops", "osm", sum(len(s) for s in out.values()),
                                    "strips of the stops' platforms the survey does not draw, between OSM's ends along the track"),
        "signs": sources.single("stops", "gtfs", sum(len(t["signs"]) for t in things.values()),
                                "the stops' signs at their poles, with the timetable's names, letters and lines"),
        "boards": sources.single("furniture", "truth", sum(len(t.get("boards", [])) for t in things.values()),
                                 "PID departure boards on confirmed platforms, their masts where they were read on the orthophoto, else estimated"),
        "shelters": sources.single("stops", "osm", sum(len(t["shelters"]) for t in things.values()),
                                   "a rule's shelter where OSM tags a stop's platform with one and the survey has none")})
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # (stop names in the report; -E keeps cp1252 in a file)
    import shapely
    import city_placement as cp
    import tile_objects
    import tile_tracks
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--placement", default=cp.OUT)
    a = ap.parse_args()
    t0 = time.time()
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    rd = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))  # noqa: E731
    graph, heights, cstops = rd("city.graph.json"), rd("city.heights.json"), rd("city.stops.json")
    plc = json.load(open(a.placement, encoding="utf-8"))
    for name, d in (("data/tiles.json", index), ("data/city.heights.json", heights), (os.path.relpath(a.placement, ROOT), plc),
                    ("data/city.stops.json", cstops)):
        if d.get("graph") != graph["build"]:
            sys.exit(f"{name} is of graph {d.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    if not any("band" in s for s in plc["stops"]):
        sys.exit(f"{os.path.relpath(a.placement, ROOT)} has no stop's platform fields (#1058): tools/city_placement.py first")
    net = cp.Net(graph)

    def rail_of(e):
        z = tile_tracks.heights_of(heights["z"][e])
        return None if z is None else (lambda m: tile_tracks.along(z, heights["step"], 1.0, m))

    def other_tracks(e, pts):
        best = math.inf
        for x, y in pts:
            p = shapely.Point(x, y)
            for j in net.tree.query(p, predicate="dwithin", distance=CLEAR).tolist():
                if j != e:
                    best = min(best, float(net.lines[j].distance(p)))
        return best
    ground = tile_objects.CityGround(index)
    T, (E0, N0) = index["tile"], index["origin"]
    zg = lambda x, y: float(ground(np.array([x]), np.array([y]))[0])  # noqa: E731
    out, c = build(plc["stops"], net, rail_of, zg, other_tracks, T, E0, N0)
    things, f = furniture(plc["stops"], {s["id"]: s for s in cstops["stops"]}, net, rail_of, zg, T, E0, N0,
                          boards=board_sites(rd("truth.json")), shelters=plc["shelters"], deck=board_decks(index))
    sizes = write(out, graph["build"], index, things=things)
    print(f"platforms: {c['strips']} stops with a platform the survey does not draw; {c['drawn']} strips over {len(out)} tiles, "
          f"{c['metres']:.0f} m ({c['left out, m']:.0f} m left out over other tracks; {c['two edges']} on two edges and "
          f"{c['no heights']} on an edge with no heights left out)")
    print(f"  {f['signs']} signs, {f['boards']} PID boards and {f['shelters']} rule's shelters of {len(plc['stops'])} stops over {len(things)} tiles: "
          f"{f['on the ground']} on the tiles' ground, {f['on deck']} on a deck, {f['on the top']} on the strip's top (no surveyed platform or "
          f"no ground there), {f['ground too far']} where the ground is over {STAND_NEAR} m from it, {f['no height']} with no height left out")
    if f["off"]:
        q = np.percentile(f["off"], [5, 50, 95])
        print(f"  the ground under them over the strip's top: {q[1]:+.2f} m the median, {q[0]:+.2f} to {q[2]:+.2f} m the middle 90 %")
    for name, sid, dz in f["far"]:
        print(f"  ground too far: {name} ({sid}): {dz:+.2f} m")
    if sizes:
        print(f"  files: {sum(sizes) / 1e3:.1f} kB in all, {max(sizes) / 1e3:.1f} kB at most; {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
