# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build a compact game data file for one Prague tram line.

Sources:
  - OpenStreetMap from the snapshot's local extract (route geometry, tram track network, crossings,
    traffic signals, buildings, roads, green areas, water)  -- (c) OSM contributors, ODbL
  - PID GTFS (stops + timetable)  -- ROPID / data.pid.cz, CC BY 4.0
  - ČÚZK DMR 5G bare-earth terrain (lidar) via the ags.cuzk.gov.cz ImageServer  -- CC BY 4.0

Usage:  python -P -E tools/build_line.py --line N [--headsign "..."] [--refresh] [--fetch]
        python -P -E tools/build_line.py --line 9 --then 10      (one vehicle run: 9, continuing as 10)
The sources come from the pinned snapshot in raw/; output goes to data/lineN.json. A terrain grid that is
not in raw/, or covers too little of the route's box, is put together from the other lines' grids; where these do
not hold it either, that is an error unless --fetch downloads it (then publish a new snapshot before data-publish). --refresh redoes the cached OSM answers; with --fetch it also
downloads the terrain again.

With --then, the path is not taken from the OSM route relations (they describe the regular
route, not diversions) but from the PID GTFS shapes of the two trips, matched onto the OSM tram
track network; the corridor queries then use the matched OSM ways.
"""
import base64
import csv
import datetime as dt
import glob
import io
import json
import math
import os
import struct
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1250

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
OUT = os.path.join(ROOT, "data")

def _arg(name, default):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


LINE = _arg("--line", "22")
THEN = _arg("--then", None)  # the vehicle continues as this line at the terminus (GTFS run)
# a line without an OSM route relation (substitute lines like 37): its GTFS shapes are matched onto
# the OSM track graph, as for a vehicle run (also chosen by itself when OSM has no relation)
GTFS_ONLY = "--gtfs" in sys.argv
GTFS_ROUTE = f"L{LINE}"
GTFS_DIRECTION = "0"
SERVICE_DATE = None  # the day of the timetable built from, where it is not the feed's first (service_date)
GTFS_ZIP = os.path.join(RAW, "PID_GTFS.zip")
# per-line download cache (line 22 keeps the original location)
if THEN:
    RAW = os.path.join(RAW, f"run{LINE}-{THEN}")
    os.makedirs(RAW, exist_ok=True)
elif LINE != "22":
    RAW = os.path.join(RAW, f"line{LINE}")
    os.makedirs(RAW, exist_ok=True)

DEM_SERVICE = "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer/exportImage"
DEM_STEP = 10.0     # terrain grid spacing (m)
DEM_MARGIN = 700.0  # terrain extends this far around the route bbox (m)
POLE_CLEAR = 1.5    # m from the track's centre: a stop sign's pole nearer stands in the tram's way (half its 2.5 m body, #685)

REFRESH = "--refresh" in sys.argv
# the path and the opposite path from the timetable's routes over the city graph (data/city.routes.json,
# tools/graph_routes.py; #715 step 2, the maintainer on #937: a line starts and ends where the trips it drives do);
# --match-osm matches the line's OSM route over DI's network instead, as before
FROM_ROUTES = "--match-osm" not in sys.argv
FETCH = "--fetch" in sys.argv  # downloads what raw/ lacks; a cache miss is an error without it (#223)
# decimals of the tracks' and paths' coordinates: the fitted curves (#204) to the millimetre (to the centimetre, points
# 0.4 m apart scatter 0.7° in direction and a 19 m curve read 15.5 m over 2 m at Právnická fakulta)
XY = 3


# ---------------------------------------------------------------- OSM (the local extract of the snapshot)
# The queries keep their Overpass QL text (it says what is asked), but are answered from the snapshot's
# OSM extract (tools/osm_local.py, raw/osm/praha.osm.pbf; python -P -E for pyosmium). The Overpass API is
# no longer used. A cached answer in raw/lineN/ is kept only while it came from the same extract, query
# and emulation code (osm_local.answer_key).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import game_lines  # noqa: E402
from geo import Frame  # noqa: E402
from gtfs_runs import pair_continuations  # noqa: E402
from route import path_ext  # noqa: E402
import placement  # noqa: E402
import sources  # noqa: E402
from vehicle_runs import feed_dates  # noqa: E402
from stop_signs_review import pole, sign_state  # noqa: E402  (a stop sign fact's state, #670; its pole, #685)
try:
    import osm_local
except ImportError:
    raise SystemExit("needs pyosmium (python -m pip install --user osmium) and python -P -E")


def overpass(name, query, optional=False):
    if not osm_local.available():
        raise SystemExit("no raw/osm/praha.osm.pbf: run python -I tools/snapshot.py fetch")
    key = osm_local.answer_key(query)
    path = os.path.join(RAW, name + ".json")
    if os.path.exists(path) and not REFRESH:
        with open(path, encoding="utf-8") as f:
            js = json.load(f)
        if js.get("osm_key") == key:
            return js
    js = osm_local.emulate(name, query)
    if not js["elements"] and not optional and name != "relations":
        raise SystemExit("local OSM: nothing for " + name)
    js["osm_base"], js["osm_key"] = osm_local.base_id(), key
    with replacing(path, "w", encoding="utf-8") as f:
        json.dump(js, f)
    return js


def route_query(rel_id):
    return f"[out:json][timeout:120];relation({rel_id})->.r;way(r.r)->.w;.r out body;.w out body;.w >;out skel qt;"


def norm_name(n):
    return " ".join((n or "").lower().replace("-", " ").split())


def pick_relations(headsign):
    """OSM route relations of the line: the one ending at the GTFS headsign, and its opposite."""
    rels = overpass("relations", "[out:json][timeout:60];relation[type=route][route=tram]"
                    f"[ref=\"{LINE}\"](49.9,14.2,50.2,14.7);out tags;")["elements"]
    if not rels:
        print(f"no OSM route relation for tram {LINE}: built from its GTFS shapes")
        return None, None
    hs = norm_name(headsign)
    main = (next((r for r in rels if norm_name(r["tags"].get("to")) == hs), None)
            or next((r for r in rels if hs and hs in norm_name(r["tags"].get("to"))), None) or rels[0])
    f, t = norm_name(main["tags"].get("from")), norm_name(main["tags"].get("to"))
    back = (next((r for r in rels if r is not main and norm_name(r["tags"].get("from")) == t and norm_name(r["tags"].get("to")) == f), None)
            or next((r for r in rels if r is not main and norm_name(r["tags"].get("from")) == t), None)
            or next((r for r in rels if r is not main), None))
    print(f"relations: {main['id']} {main['tags'].get('name')} / back {back and back['id']}")
    return main["id"], back["id"] if back else None


def service_date():
    """The day the build takes its trips from: the pinned feed's first (feed_info.txt), its release day, the one the feed
    lays out run by run (tools/vehicle_runs.py rule 1), so a new pin moves it (#1436); SERVICE_DATE where that is set."""
    if SERVICE_DATE:
        return SERVICE_DATE
    with zipfile.ZipFile(GTFS_ZIP) as z:
        first = feed_dates(z)
    if not first:
        raise SystemExit("raw/PID_GTFS.zip names no first day (feed_info.txt): set SERVICE_DATE in tools/build_line.py")
    return dt.datetime.strptime(first[0], "%Y%m%d").date()


def gtfs_headsign():
    """Direction-0 headsign with the most trips on the service date (or --headsign)."""
    if "--headsign" in sys.argv:
        return _arg("--headsign", "")
    z = zipfile.ZipFile(GTFS_ZIP)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))
    ymd, wd = service_date().strftime("%Y%m%d"), service_date().strftime("%A").lower()
    active = {c["service_id"] for c in rd("calendar.txt") if c["start_date"] <= ymd <= c["end_date"] and c[wd] == "1"}
    for c in rd("calendar_dates.txt"):
        if c["date"] == ymd:
            (active.add if c["exception_type"] == "1" else active.discard)(c["service_id"])
    c = Counter(r["trip_headsign"] for r in rd("trips.txt")
                if r["route_id"] == GTFS_ROUTE and r["direction_id"] == GTFS_DIRECTION and r["service_id"] in active)
    if not c:
        raise SystemExit(f"no GTFS trips for {GTFS_ROUTE}")
    return c.most_common(1)[0][0]


if THEN or GTFS_ONLY:
    GTFS_HEADSIGN = OSM_RELATION = OSM_RELATION_BACK = Q_ROUTE = Q_ROUTE_BACK = None
else:
    GTFS_HEADSIGN = gtfs_headsign()
    OSM_RELATION, OSM_RELATION_BACK = pick_relations(GTFS_HEADSIGN)
    GTFS_ONLY = OSM_RELATION is None
if THEN or GTFS_ONLY:
    GTFS_HEADSIGN = OSM_RELATION = OSM_RELATION_BACK = Q_ROUTE = Q_ROUTE_BACK = None
    R = None  # set from the matched path in main()
else:
    R = f"relation({OSM_RELATION})->.r;way(r.r)->.w;"
    Q_ROUTE = route_query(OSM_RELATION)
    Q_ROUTE_BACK = route_query(OSM_RELATION_BACK) if OSM_RELATION_BACK else None
RUN = bool(THEN or GTFS_ONLY)  # path, stops and timetable from GTFS (plan_run / plan_line)


def corridor_queries(R):
    """Overpass queries for everything around the route ways in set .w (defined by R)."""
    global Q_TRACKS, Q_POINTS, Q_BUILDINGS, Q_ROADS, Q_GREEN, Q_WATER, Q_PLATFORMS, Q_STOPPOS
    Q_TRACKS = f"[out:json][timeout:120];{R}way(around.w:60)[railway~\"^(tram|light_rail)$\"]->.t;.t out body;.t >;out body qt;"
    Q_POINTS = (f"[out:json][timeout:120];{R}"
                "(node(around.w:35)[highway=traffic_signals];"
                "node(around.w:6)[railway~\"^(tram_level_crossing|level_crossing|tram_crossing|crossing)$\"];"
                "node(around.w:15)[highway=crossing];);out body qt;")
    Q_PLATFORMS = (f"[out:json][timeout:120];{R}(way(around.w:20)[public_transport=platform];"
                   "way(around.w:20)[railway=platform];);out tags geom qt;")
    Q_STOPPOS = (f"[out:json][timeout:120];{R}(node(around.w:6)[public_transport=stop_position][tram=yes];"
                 "node(around.w:6)[railway=tram_stop];);out body qt;")
    # (the world reaches ~220 m either side: roads, buildings and green; 2026-10-23, was 90-120 m)
    Q_BUILDINGS = f"[out:json][timeout:180];{R}way(around.w:220)[building];out tags geom qt;"
    Q_ROADS = (f"[out:json][timeout:180];{R}way(around.w:200)[highway~\"^(motorway|trunk|primary|secondary|tertiary|"
               "residential|unclassified|living_street|service|pedestrian|footway|primary_link|secondary_link|"
               "tertiary_link|trunk_link)$\"];out tags geom qt;")
    Q_GREEN = (f"[out:json][timeout:180];{R}(way(around.w:240)[landuse~\"^(grass|forest|meadow|recreation_ground|"
               "village_green|cemetery|allotments)$\"];way(around.w:240)[leisure~\"^(park|garden|pitch)$\"];"
               "way(around.w:240)[natural~\"^(wood|scrub|grassland)$\"];);out tags geom qt;")
    Q_WATER = f"[out:json][timeout:180];{R}(relation(around.w:250)[natural=water];way(around.w:250)[natural=water];);out geom qt;"


if R:
    corridor_queries(R)


# ---------------------------------------------------------------- geometry
class Proj(Frame):
    # x = east, y = north (metres) in the city frame: the one conversion (tools/geo.py)
    def __call__(self, lat, lon):
        x, y = self.xy(lat, lon)
        return float(x), float(y)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(v):
    l = math.hypot(v[0], v[1]) or 1.0
    return (v[0] / l, v[1] / l)


def angle_between(u, v):
    u, v = norm(u), norm(v)
    return math.degrees(math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))))


class Polyline:
    def __init__(self, pts):
        self.pts = pts
        self.s = [0.0]
        for i in range(1, len(pts)):
            self.s.append(self.s[-1] + dist(pts[i - 1], pts[i]))
        self.length = self.s[-1]
        # spatial hash of segments for fast projection
        self.cell = 50.0
        self.grid = defaultdict(list)
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            for cx in range(int(math.floor(min(x0, x1) / self.cell)), int(math.floor(max(x0, x1) / self.cell)) + 1):
                for cy in range(int(math.floor(min(y0, y1) / self.cell)), int(math.floor(max(y0, y1) / self.cell)) + 1):
                    self.grid[(cx, cy)].append(i)

    def project(self, p, s_min=-1e9, s_max=1e9, radius=1):
        """Return (s, distance, side) of nearest point; side>0 means p is left of the direction of travel."""
        best = (None, 1e18, 0)
        cx, cy = int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell))
        segs = set()
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                segs.update(self.grid.get((cx + dx, cy + dy), ()))
        if not segs:
            segs = range(len(self.pts) - 1)
        for i in segs:
            a, b = self.pts[i], self.pts[i + 1]
            ab = (b[0] - a[0], b[1] - a[1])
            l2 = ab[0] ** 2 + ab[1] ** 2 or 1e-9
            t = max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / l2))
            q = (a[0] + ab[0] * t, a[1] + ab[1] * t)
            s = self.s[i] + t * math.sqrt(l2)
            if s < s_min or s > s_max:
                continue
            d = dist(p, q)
            if d < best[1]:
                side = ab[0] * (p[1] - a[1]) - ab[1] * (p[0] - a[0])
                best = (s, d, side)
        return best

    def at(self, s):
        s = max(0.0, min(self.length, s))
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] <= s:
                lo = mid
            else:
                hi = mid
        a, b = self.pts[lo], self.pts[hi]
        seg = self.s[hi] - self.s[lo] or 1e-9
        t = (s - self.s[lo]) / seg
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


# ---------------------------------------------------------------- route chaining
def chain_route(rel, ways):
    members = [m["ref"] for m in rel["members"] if m["type"] == "way" and m["role"] in ("", "forward", "backward")]
    members = [m for m in members if m in ways]
    chain = []
    for idx, wid in enumerate(members):
        w = ways[wid]
        nxt = set(ways[members[idx + 1]]) if idx + 1 < len(members) else None
        if not chain:
            # orient the first way so that its end touches the next one
            if nxt and w[0] in nxt and w[-1] not in nxt:
                w = w[::-1]
            chain = list(w)
            continue
        end = chain[-1]
        closed = w[0] == w[-1]
        opts = []
        for k in [i for i, n in enumerate(w) if n == end]:
            if closed:
                ring = w[:-1]
                k %= len(ring)
                opts.append(ring[k:] + ring[:k] + [ring[k]])
                rev = ring[::-1]
                kk = rev.index(ring[k])
                opts.append(rev[kk:] + rev[:kk] + [rev[kk]])
            else:
                opts.append(w[k:])
                opts.append(w[:k + 1][::-1])
        opts = [o for o in opts if len(o) > 1]
        if not opts:
            print(f"  ! gap before way {wid} (chain end {end})")
            # attach nearest end anyway; gaps are reported, and bridged geometrically
            opts = [w, w[::-1]]
            chain.append(None)
        best = None
        for o in opts:
            if nxt is None:
                cand = o
            else:
                hit = next((i for i, n in enumerate(o) if n in nxt and i > 0), None)
                if hit is None:
                    continue
                cand = o[:hit + 1]
            if best is None or (nxt is None and len(cand) > len(best)):
                best = cand
        if best is None:
            best = max(opts, key=len)
        chain.extend(best[1:] if chain[-1] is not None else best)
    return [n for n in chain if n is not None]


# ---------------------------------------------------------------- terrain (ČÚZK DMR 5G)
def read_tiff_f32(data):
    """Minimal reader for an uncompressed single-band float32 TIFF (strips or tiles)."""
    bo = "<" if data[:2] == b"II" else ">"
    (ifd,) = struct.unpack(bo + "I", data[4:8])
    (n,) = struct.unpack(bo + "H", data[ifd:ifd + 2])
    sizes = {1: 1, 3: 2, 4: 4, 11: 4, 12: 8, 16: 8}
    fmt = {1: "B", 3: "H", 4: "I", 11: "f", 12: "d", 16: "Q"}
    tags = {}
    for i in range(n):
        tag, typ, cnt, val = struct.unpack(bo + "HHI4s", data[ifd + 2 + i * 12: ifd + 14 + i * 12])
        if typ not in fmt:
            continue
        size = sizes[typ] * cnt
        raw = val if size <= 4 else data[struct.unpack(bo + "I", val)[0]:][:size]
        tags[tag] = struct.unpack(bo + fmt[typ] * cnt, raw[:size])
    w, h = tags[256][0], tags[257][0]
    if tags.get(259, (1,))[0] != 1 or tags.get(258, (32,))[0] != 32:
        raise ValueError("expected an uncompressed float32 TIFF")
    out = [[0.0] * w for _ in range(h)]
    if 324 in tags:  # tiled layout
        tw, th = tags[322][0], tags[323][0]
        across = (w + tw - 1) // tw
        for t, off in enumerate(tags[324]):
            ty, tx = divmod(t, across)
            vals = struct.unpack(bo + "f" * (tw * th), data[off:off + tw * th * 4])
            for r in range(th):
                y = ty * th + r
                if y >= h:
                    break
                for c in range(tw):
                    x = tx * tw + c
                    if x < w:
                        out[y][x] = vals[r * tw + c]
    else:  # strips
        rps = tags.get(278, (h,))[0]
        for k, off in enumerate(tags[273]):
            rows = min(rps, h - k * rps)
            vals = struct.unpack(bo + "f" * (w * rows), data[off:off + w * rows * 4])
            for r in range(rows):
                out[k * rps + r] = list(vals[r * w:(r + 1) * w])
    return out


def terrain_of_others(e0, n0, e1, n1):
    """(grid, extent) of the box (S-JTSK, whole cells) put together from the grids raw/ holds for the other lines, or None
    where they miss a cell nearer the route than half the margin. They are one export on one lattice: where two overlap
    they hold the same heights (all 734,461 cells in line 9's box, 2026-12-31, #1436), so a line whose route is new needs
    no download. A cell none holds, out in the margin, is no data: filled from its neighbours like the export's own."""
    s = DEM_STEP
    nx, ny = round((e1 - e0) / s), round((n1 - n0) / s)
    grid, had = [[-9999.0] * nx for _ in range(ny)], [bytearray(nx) for _ in range(ny)]
    for meta_path in sorted(glob.glob(os.path.join(ROOT, "raw", "**", "terrain5514.json"), recursive=True)):
        with open(meta_path) as f:
            ext = json.load(f)["extent"]
        if ext["xmax"] <= e0 or ext["xmin"] >= e1 or ext["ymax"] <= n0 or ext["ymin"] >= n1 or ext["xmin"] % s or ext["ymax"] % s:
            continue
        with open(meta_path[:-5] + ".tif", "rb") as f:
            g = read_tiff_f32(f.read())
        if round((ext["xmax"] - ext["xmin"]) / s) != len(g[0]) or round((ext["ymax"] - ext["ymin"]) / s) != len(g):
            continue   # (cells of another size)
        c0, r0 = round((ext["xmin"] - e0) / s), round((n1 - ext["ymax"]) / s)
        for r in range(max(0, r0), min(ny, r0 + len(g))):
            row = g[r - r0]
            for c in range(max(0, c0), min(nx, c0 + len(row))):
                if not had[r][c]:
                    grid[r][c], had[r][c] = row[c - c0], 1
    k = min(int(DEM_MARGIN / 2 / s), (nx - 1) // 2, (ny - 1) // 2)
    if not all(all(row[k:nx - k]) for row in had[k:ny - k]):
        return None
    print(f"terrain: {nx}x{ny} grid put together from the other lines' ({sum(nx - sum(r) for r in had)} cells of its margin in none)")
    return grid, {"xmin": e0, "ymin": n0, "xmax": e1, "ymax": n1}


def fetch_terrain(P, x_min, x_max, y_min, y_max):
    """Bare-earth elevation grid (DEM_STEP m) for the box (game metres) on the S-JTSK grid: cell edges
    at whole multiples of DEM_STEP in S-JTSK, as the survey data. Cached in raw/terrain5514.*"""
    (e0, n0), (e1, n1) = P.to_jtsk(x_min, y_min), P.to_jtsk(x_max, y_max)
    e0, n0 = math.floor(e0 / DEM_STEP) * DEM_STEP, math.floor(n0 / DEM_STEP) * DEM_STEP
    e1, n1 = math.ceil(e1 / DEM_STEP) * DEM_STEP, math.ceil(n1 / DEM_STEP) * DEM_STEP
    nx, ny = round((e1 - e0) / DEM_STEP), round((n1 - n0) / DEM_STEP)
    path, meta_path = os.path.join(RAW, "terrain5514.tif"), os.path.join(RAW, "terrain5514.json")
    have = os.path.exists(path) and os.path.exists(meta_path)
    short = 0.0
    if have:
        with open(meta_path) as f:
            ext = json.load(f)["extent"]
        short = max(0.0, ext["xmin"] - e0, ext["ymin"] - n0, e1 - ext["xmax"], n1 - ext["ymax"])
    # a cached grid a few cells short (the route's ends moved) still leaves most of the margin; one short
    # by more than half of it no longer surrounds the route (a cache miss used to download silently, #223)
    made = terrain_of_others(e0, n0, e1, n1) if (not have or short > DEM_MARGIN / 2) and not FETCH else None
    if not made and (not have or short > DEM_MARGIN / 2 or (REFRESH and FETCH)):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        if not FETCH:
            why = "not in raw/" if not have else f"covers the route's box {short:.0f} m short of its {DEM_MARGIN:.0f} m margin"
            raise SystemExit(f"{rel}: {why} (the snapshot, tools/snapshot.py fetch); --fetch downloads it,"
                             " then publish a new snapshot before data-publish")
        q = urllib.parse.urlencode({
            "bbox": f"{e0},{n0},{e1},{n1}", "bboxSR": 5514, "imageSR": 5514,
            "size": f"{nx},{ny}", "format": "tiff", "pixelType": "F32", "noData": -9999,
            "interpolation": "RSP_BilinearInterpolation", "compression": "None", "f": "json"})
        print(f"terrain: requesting {nx}x{ny} grid")
        hdr = {"User-Agent": "tram-game-prototype/0.1"}
        with urllib.request.urlopen(urllib.request.Request(DEM_SERVICE + "?" + q, headers=hdr), timeout=300) as r:
            meta = json.loads(r.read())
        if "href" not in meta:
            raise SystemExit(f"terrain export failed: {meta}")
        with urllib.request.urlopen(urllib.request.Request(meta["href"], headers=hdr), timeout=300) as r:
            tif = r.read()
        with replacing(path, "wb") as f:
            f.write(tif)
        with replacing(meta_path, "w") as f:
            json.dump(meta, f)
        print(f"terrain: {rel} downloaded: publish a snapshot with it before data-publish")
    elif short and not made:
        print(f"terrain: the cached grid covers the route's box {short:.0f} m short of the margin (kept)")
    if made:
        grid, ext = made
    else:
        with open(path, "rb") as f:
            grid = read_tiff_f32(f.read())
        with open(meta_path) as f:
            ext = json.load(f)["extent"]
    h, w = len(grid), len(grid[0])
    de = (ext["xmax"] - ext["xmin"]) / w
    dn = (ext["ymax"] - ext["ymin"]) / h
    # fill no-data cells (the export's -9999, and anything under the floor: sources.TERRAIN_FLOOR) from their neighbours
    valid = [[v >= sources.TERRAIN_FLOOR for v in row] for row in grid]
    for _ in range(100):
        holes = 0
        for y in range(h):
            for x in range(w):
                if valid[y][x]:
                    continue
                acc = [grid[yy][xx] for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                       if 0 <= yy < h and 0 <= xx < w and valid[yy][xx]]
                if acc:
                    grid[y][x] = sum(acc) / len(acc)
                    valid[y][x] = True
                else:
                    holes += 1
        if not holes:
            break
    flat = [v for row in grid for v in row]
    base = math.floor(min(flat))
    packed = struct.pack("<" + "h" * len(flat), *[max(-32768, min(32767, round((v - base) * 10))) for v in flat])
    x0, y0 = (float(v) for v in P.from_jtsk(ext["xmin"] + de / 2, ext["ymax"] - dn / 2))  # NW cell centre
    print(f"terrain: {w}x{h} cells, {min(flat):.1f}-{max(flat):.1f} m")
    return {"x0": round(x0, 2), "y0": round(y0, 2), "dx": round(de, 4), "dy": round(-dn, 4),
            "nx": w, "ny": h, "base": base, "scale": 0.1, "data": base64.b64encode(packed).decode()}


# ---------------------------------------------------------------- GTFS run (line, continuing as another)
def gtfs_open():
    z = zipfile.ZipFile(GTFS_ZIP)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))
    ymd, wd = service_date().strftime("%Y%m%d"), service_date().strftime("%A").lower()
    active = {c["service_id"] for c in rd("calendar.txt") if c["start_date"] <= ymd <= c["end_date"] and c[wd] == "1"}
    for c in rd("calendar_dates.txt"):
        if c["date"] == ymd:
            (active.add if c["exception_type"] == "1" else active.discard)(c["service_id"])
    return rd, active


def secs(hms):
    h, m, s_ = (int(x) for x in hms.split(":"))
    return h * 3600 + m * 60 + s_


def plan_run(first, then):
    """A vehicle run: trips of `first` ending at a terminus, each continuing as the next trip of
    `then` in the same GTFS block. Also the opposite direction's shapes (for oncoming trams)."""
    rd, active = gtfs_open()
    active_trips = {t["trip_id"]: t for t in rd("trips.txt") if t["service_id"] in active}
    blocks = {t.get("block_id") for t in active_trips.values() if t["route_id"] == f"L{first}" and t.get("block_id")}
    # Other routes in these blocks matter: an intervening trip is not a direct continuation.
    trips = {tid: t for tid, t in active_trips.items() if t["route_id"] in (f"L{first}", f"L{then}")
             or t.get("block_id") in blocks}
    st = defaultdict(list)
    for r in rd("stop_times.txt"):
        if r["trip_id"] in trips:
            st[r["trip_id"]].append(r)
    for v in st.values():
        v.sort(key=lambda r: int(r["stop_sequence"]))
    pat = lambda tid: tuple(r["stop_id"] for r in st[tid])
    by = defaultdict(list)
    for tid in st:
        if trips[tid]["route_id"] in (f"L{first}", f"L{then}"):
            by[(trips[tid]["route_id"][1:], pat(tid))].append(tid)
    # the first line's pattern whose last stop is where a pattern of the second line starts
    starts_then = {p[0] for (l, p) in by if l == then}
    cand = [(len(v), p) for (l, p), v in by.items() if l == first and p[-1] in starts_then]
    if not cand:
        raise SystemExit(f"no trip of {first} ends where a trip of {then} starts")
    pa = max(cand)[1]
    term = pa[-1]
    pb = max((len(v), p) for (l, p), v in by.items() if l == then and p[0] == term)[1]
    ta = sorted(by[(first, pa)], key=lambda t: secs(st[t][-1]["arrival_time"]))
    tb = sorted(by[(then, pb)], key=lambda t: secs(st[t][0]["departure_time"]))
    pairs, rejected, unused = pair_continuations(trips, st, ta, tb)
    print(f"service date {service_date().isoformat()}")  # (read by tools/audit_run_timetable.py)
    for a, b, gap in pairs:
        print(f"paired {a} {st[a][-1]['arrival_time']} -> {b} {st[b][0]['departure_time']} "
              f"block {trips[a]['block_id']}, gap {gap}s")
    for tid, why in rejected:
        print(f"unmatched arrival {tid} {st[tid][-1]['arrival_time']}: {why}")
    for tid in unused:
        print(f"unmatched departure {tid} {st[tid][0]['departure_time']}")
    print(f"continuation gaps (seconds): {dict(sorted(Counter(gap for _, _, gap in pairs).items()))}")
    if not pairs:
        raise SystemExit(f"no verified {first}->{then} continuations in GTFS blocks")
    timetable = [[secs(r["departure_time"]) for r in st[a][:-1]] +
                 [secs(r["departure_time"]) for r in st[b]] for a, b, _ in pairs]
    shape_of = lambda tids: Counter(trips[t]["shape_id"] for t in tids).most_common(1)[0][0]
    # opposite direction: `then` arriving at the terminus, then `first` leaving it
    # (arrival and departure platforms of a terminus have different stop ids: compare names)
    names = {r["stop_id"]: r["stop_name"] for r in rd("stops.txt")}
    tname = names[term]
    back_b = [v for (l, p), v in by.items() if l == then and names[p[-1]] == tname]
    back_a = [v for (l, p), v in by.items() if l == first and names[p[0]] == tname]
    back = []
    if back_b and back_a:
        back = [shape_of(max(back_b, key=len)), shape_of(max(back_a, key=len))]
    flags = {}
    for r in st[ta[0]] + st[tb[0]]:
        flags[r["stop_id"]] = flags.get(r["stop_id"], False) or r["pickup_type"] == "3" or r["drop_off_type"] == "3"
    stop_ids = list(pa) + list(pb[1:])
    print(f"run {first}->{then}: {len(pa)} + {len(pb) - 1} stops, change at stop {len(pa) - 1}, "
          f"{len(timetable)} paired trips, shapes {shape_of(ta)} + {shape_of(tb)}, back {back}")
    return {"stops": stop_ids, "change": len(pa) - 1, "timetable": timetable, "flags": flags,
            "shapes": [shape_of(ta), shape_of(tb)], "back": back}


def plan_line(line):
    """A line from GTFS alone (no OSM route relation): its most common direction-0 stop pattern on the
    service date, the timetable of the trips with it, and the opposite direction's shape; shaped like
    plan_run's result (no change of line: change -1)."""
    rd, active = gtfs_open()
    trips = {t["trip_id"]: t for t in rd("trips.txt") if t["route_id"] == f"L{line}" and t["service_id"] in active}
    st = defaultdict(list)
    for r in rd("stop_times.txt"):
        if r["trip_id"] in trips:
            st[r["trip_id"]].append(r)
    for v in st.values():
        v.sort(key=lambda r: int(r["stop_sequence"]))
    by = defaultdict(list)
    for tid in st:
        by[(trips[tid]["direction_id"], tuple(r["stop_id"] for r in st[tid]))].append(tid)
    if not any(d == "0" for d, _ in by):
        raise SystemExit(f"no GTFS trips of {line} on the service date")
    pa = max(((len(v), p) for (d, p), v in by.items() if d == "0"))[1]
    ta = sorted(by[("0", pa)], key=lambda t: secs(st[t][0]["departure_time"]))
    timetable = [[secs(r["departure_time"]) for r in st[t]] for t in ta]
    shape_of = lambda tids: Counter(trips[t]["shape_id"] for t in tids).most_common(1)[0][0]  # noqa: E731
    back = [v for (d, p), v in by.items() if d == "1"]
    flags = {r["stop_id"]: (r["pickup_type"] == "3" or r["drop_off_type"] == "3") for r in st[ta[0]]}
    print(f"line {line} from GTFS: {len(pa)} stops, {len(timetable)} trips, shape {shape_of(ta)}, back {back and shape_of(max(back, key=len))}")
    return {"stops": list(pa), "change": -1, "timetable": timetable, "flags": flags,
            "shapes": [shape_of(ta)], "back": [shape_of(max(back, key=len))] if back else []}


def gtfs_shapes(ids):
    rd, _ = gtfs_open()
    pts = defaultdict(list)
    for r in rd("shapes.txt"):
        if r["shape_id"] in ids:
            pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
    return {k: [(la, lo) for _, la, lo in sorted(v)] for k, v in pts.items()}


def match_shape(shape, net, P):
    """Map-match a GTFS shape (lat/lon) onto the OSM track graph: piecewise Dijkstra in 250 m
    windows along the shape. Edge cost grows with the distance from the shape, more on the left of
    it (Prague runs on the right-hand track), and a lot when running against the shape; turns
    sharper than 75° are not allowed (no reversing at junctions or diamond crossings)."""
    import heapq
    nodes, adj, pos = net["nodes"], net["adj"], net["pos"]
    pts = []
    for la, lo in shape:
        q = P(la, lo)
        if not pts or dist(pts[-1], q) > 1:
            pts.append(q)
    sh = Polyline(pts)
    grid = net["grid"]

    def near(p, r):
        out = []
        for cx in range(int((p[0] - r) // 50), int((p[0] + r) // 50) + 1):
            for cy in range(int((p[1] - r) // 50), int((p[1] + r) // 50) + 1):
                for n in grid.get((cx, cy), ()):
                    if dist(pos[n], p) <= r:
                        out.append(n)
        return out

    def edge_cost(a, b, lo, hi):
        pa, pb = pos[a], pos[b]
        m = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        s_, d, side = sh.project(m, lo, hi, radius=1)
        if s_ is None or d > 30:
            return None
        t0, t1 = sh.at(s_ - 2), sh.at(s_ + 2)
        along = (pb[0] - pa[0]) * (t1[0] - t0[0]) + (pb[1] - pa[1]) * (t1[1] - t0[1])
        k = 1 + (d / 2.5) ** 2 + (0.8 if side > 0 and d > 0.7 else 0) + (6 if along < 0 else 0)
        return dist(pa, pb) * k

    def turn_ok(p, a, b):
        if p is None:
            return True
        return angle_between((pos[a][0] - pos[p][0], pos[a][1] - pos[p][1]), (pos[b][0] - pos[a][0], pos[b][1] - pos[a][1])) <= 75

    # the first node: nearest the shape's start, on its right-hand side (a shape drawn between the two
    # tracks started on the left one at Spojovací, line 37, and stayed there to the next crossover
    # 1.7 km on: there is no way across before it)
    def start_cost(n):
        s_, d, side = sh.project(pos[n], 0, 60, radius=2)
        return dist(pos[n], pts[0]) + (20 if s_ is not None and side > 0 and d > 0.7 else 0)
    start = min(near(pts[0], 40) or near(pts[0], 120), key=start_cost)
    path, state = [start], (None, start)
    s_cur, STEP = 0.0, 250.0
    reach = 200  # how far past the window a node may lie (a node ends a track edge: edges can be long)
    while s_cur < sh.length - 1:
        s_next = min(sh.length, s_cur + STEP)
        lo, hi = s_cur - 60, s_next + 60
        reached = {}

        def is_goal(n):
            # the node lies on the shape at or beyond the end of this window (nodes can be far apart)
            if n not in reached:
                s_, d, _ = sh.project(pos[n], lo, hi + reach, radius=2)
                reached[n] = s_ is not None and d < 25 and s_ >= s_next - (0.5 if s_next >= sh.length else 0)
            return reached[n]
        best = {state: 0.0}
        prev = {}
        heap = [(0.0, 0, state)]
        found, cnt = None, 0
        while heap:
            c, _, st_ = heapq.heappop(heap)
            if c > best.get(st_, 1e18):
                continue
            p, a = st_
            if st_ != state and is_goal(a):
                found = st_
                break
            for b in adj[a]:
                if b == p or not turn_ok(p, a, b):
                    continue
                ec = edge_cost(a, b, lo, hi + reach)
                if ec is None:
                    continue
                ns, nc = (a, b), c + ec
                if nc < best.get(ns, 1e18):
                    best[ns] = nc
                    prev[ns] = st_
                    cnt += 1
                    heapq.heappush(heap, (nc, cnt, ns))
        if found is None:
            # a straight track edge longer than the reach ends past it (line 9 at Motol: 265 m, which
            # fitted only in the old 0.6 % short frame): the same window again, reaching further
            if reach < 800:
                reach *= 2
                continue
            print(f"  ! shape matching stuck at {s_cur:.0f} m of {sh.length:.0f} m")
            break
        seq, x = [], found
        while x != state:
            seq.append(x[1])
            x = prev[x]
        path.extend(reversed(seq))
        state = found
        # continue from where the reached node actually lies (it may be well past the target)
        s_found = sh.project(pos[found[1]], lo, hi + reach, radius=2)[0]
        reach = 200
        s_cur = max(s_next, s_found or s_next)
    print(f"  matched shape: {sh.length / 1000:.2f} km -> {len(path)} track nodes")
    return path


def line_shapes(run):
    """The GTFS shapes of the line's path and of its opposite path: a run's (plan_run, plan_line), else the most common
    shape of the line's trips with its headsign, and of its trips back from where those end (by stop name, as plan_run
    pairs a terminus's arrival and departure platforms)."""
    if run:
        return run["shapes"], run["back"]
    rd, active = gtfs_open()
    trips = [t for t in rd("trips.txt") if t["route_id"] == GTFS_ROUTE and t["service_id"] in active]
    there = [t for t in trips if t["direction_id"] == GTFS_DIRECTION and t["trip_headsign"] == GTFS_HEADSIGN]
    if not there:
        raise SystemExit(f"no GTFS trips of {GTFS_ROUTE} to {GTFS_HEADSIGN}")
    shape = Counter(t["shape_id"] for t in there).most_common(1)[0][0]
    ids = {t["trip_id"] for t in trips}
    first, last = {}, {}
    for r in rd("stop_times.txt"):
        t, k = r["trip_id"], int(r["stop_sequence"])
        if t in ids:
            if t not in first or k < first[t][0]:
                first[t] = (k, r["stop_id"])
            if t not in last or k > last[t][0]:
                last[t] = (k, r["stop_id"])
    names = {r["stop_id"]: r["stop_name"] for r in rd("stops.txt")}
    end = Counter(names[last[t["trip_id"]][1]] for t in there if t["shape_id"] == shape).most_common(1)[0][0]
    back = [t for t in trips if t["direction_id"] != GTFS_DIRECTION and names[first[t["trip_id"]][1]] == end]
    return [shape], ([Counter(t["shape_id"] for t in back).most_common(1)[0][0]] if back else [])


def routes_of_line(net, run, pts, back_pts):
    """The line's route and opposite route (di_network.Routed) from the timetable's routes over the city graph (#715
    step 2): the shapes of line_shapes, a run's joined by the graph's shortest way at the terminus. `pts`, `back_pts`:
    the OSM route's points (where the line's bridges and underpasses lie along it)."""
    import di_network
    import graph_routes
    read = lambda name: json.load(open(os.path.join(ROOT, "data", name), encoding="utf-8"))  # noqa: E731
    g, rs, sp = read("city.graph.json"), read("city.routes.json"), read("city.speeds.json")
    if rs["graph"] != g["build"] or sp["graph"] != g["build"]:
        raise SystemExit("data/city.routes.json or city.speeds.json is of another graph: tools/rebuild.py's city phase first")
    to_graph = graph_routes.edge_map(net, g)  # (a KeyError: the graph is of another network)
    by = {r["shape"]: r for r in rs["routes"]}
    out = []
    for ids, p in zip(line_shapes(run), (pts, back_pts)):
        if not ids:
            out.append(None)
            continue
        for sid in ids:
            if by[sid]["status"] != "covered":
                raise SystemExit(f"the route of shape {sid}: {by[sid]['status']}")
        edges = graph_routes.joined([by[sid]["edges"] for sid in ids], g, sp["dir"])
        if edges is None:
            raise SystemExit(f"no way over the graph from shape {ids[0]}'s end to the next one's start")
        out.append(di_network.Routed(net, graph_routes.on_network(edges, net, g, to_graph), p))
        print(f"route from the timetable's {', '.join(ids)}: {json.dumps(out[-1].report)}")
    return out


def load_network(P):
    """Every tram track in Prague (Overpass, cached), as a node graph in local metres."""
    q = ('[out:json][timeout:180][bbox:49.94,14.22,50.18,14.71];way[railway~"^(tram|light_rail)$"];'
         'out body;>;out skel qt;')
    js = overpass("network_tracks", q)
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in js["elements"] if e["type"] == "node"}
    ways = [e for e in js["elements"] if e["type"] == "way"]
    adj, edge_way = defaultdict(set), {}
    for w in ways:
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            if a in nodes and b in nodes and a != b:
                adj[a].add(b)
                adj[b].add(a)
                edge_way[(a, b)] = edge_way[(b, a)] = w
    pos = {n: P(*ll) for n, ll in nodes.items()}
    grid = defaultdict(list)
    for n, p in pos.items():
        grid[(int(p[0] // 50), int(p[1] // 50))].append(n)
    return {"nodes": nodes, "adj": adj, "edge_way": edge_way, "pos": pos, "grid": grid}


def run_path():
    """Path, opposite path, bridge/tunnel edges and corridor ways of a GTFS run."""
    run = plan_run(LINE, THEN) if THEN else plan_line(LINE)
    shapes = gtfs_shapes(set(run["shapes"]) | set(run["back"]))
    main_shape = shapes[run["shapes"][0]] + [q for sid in run["shapes"][1:] for q in shapes[sid][1:]]
    P0 = Proj()
    net = load_network(P0)
    ids = match_shape(main_shape, net, P0)
    back_ids = []
    if run["back"]:
        back_ids = match_shape(shapes[run["back"][0]] + [q for sid in run["back"][1:] for q in shapes[sid][1:]], net, P0)
    bridge_pairs, tunnel_pairs, way_ids = set(), set(), set()
    for a, b in zip(ids, ids[1:]):
        w = net["edge_way"].get((a, b))
        if not w:
            continue
        way_ids.add(w["id"])
        t = w.get("tags", {})
        if t.get("bridge") not in (None, "no"):
            bridge_pairs.update({(a, b), (b, a)})
        elif t.get("tunnel") not in (None, "no") or t.get("covered") == "yes" or t.get("layer", "0").lstrip("-").isdigit() and int(t.get("layer", "0")) < 0:
            tunnel_pairs.update({(a, b), (b, a)})
    return run, net["nodes"], ids, back_ids, bridge_pairs, tunnel_pairs, sorted(way_ids)


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    run = None
    if RUN:
        run, nodes, path_ids, back_ids, bridge_pairs, tunnel_pairs, way_ids = run_path()
        corridor_queries(f"way(id:{','.join(map(str, way_ids))})->.w;")
        rel = {"tags": {"name": f"Tram {LINE} → {THEN}" if THEN else f"Tram {LINE}"}}
        route = {"elements": []}
    else:
        route = overpass(f"route_{OSM_RELATION}", Q_ROUTE)
        rel = next(e for e in route["elements"] if e["type"] == "relation")
        nodes = {e["id"]: (e["lat"], e["lon"]) for e in route["elements"] if e["type"] == "node"}
        ways = {e["id"]: e["nodes"] for e in route["elements"] if e["type"] == "way"}
        bridge_pairs, tunnel_pairs = set(), set()
    for e in route["elements"]:
        if e["type"] != "way":
            continue
        t = e.get("tags", {})
        pairs = None
        if t.get("bridge") not in (None, "no"):
            pairs = bridge_pairs
        # underpasses / tunnels / covered track: the bare-earth DEM has the embankment above
        elif t.get("tunnel") not in (None, "no") or t.get("covered") == "yes" or t.get("layer", "0").lstrip("-").isdigit() and int(t.get("layer", "0")) < 0:
            pairs = tunnel_pairs
        if pairs is not None:
            for a, b in zip(e["nodes"], e["nodes"][1:]):
                pairs.update({(a, b), (b, a)})

    if not RUN:
        path_ids = chain_route(rel, ways)
    # drop consecutive duplicates
    path_ids = [n for i, n in enumerate(path_ids) if i == 0 or n != path_ids[i - 1]]
    P = Proj()

    # ---------------- track network (OSM topology) and the opposite direction of the line
    tracks = overpass("tracks", Q_TRACKS)
    tnodes = {e["id"]: e for e in tracks["elements"] if e["type"] == "node"}
    tways = [e for e in tracks["elements"] if e["type"] == "way"]
    back_ll, bids = {}, []
    if RUN and back_ids:
        back_ll, bids = nodes, list(back_ids)
    elif Q_ROUTE_BACK:
        back = overpass(f"route_{OSM_RELATION_BACK}", Q_ROUTE_BACK)
        brel = next(e for e in back["elements"] if e["type"] == "relation")
        back_ll = {e["id"]: (e["lat"], e["lon"]) for e in back["elements"] if e["type"] == "node"}
        bways = {e["id"]: e["nodes"] for e in back["elements"] if e["type"] == "way"}
        bids = chain_route(brel, bways)
        bids = [n for i, n in enumerate(bids) if i == 0 or n != bids[i - 1]]

    # ---------------- track geometry: DI's own network, the routes and the corridor's track ways matched over it (#237)
    # (tools/di_network.py): no OSM node is moved; OSM says which of DI's tracks the line uses and what they are
    import di_network
    import track_curve
    lls = {**{nid: (e["lat"], e["lon"]) for nid, e in tnodes.items()}, **back_ll, **nodes}
    lls = {n: ll for n, ll in lls.items() if n in nodes or n in tnodes or n in back_ll}
    allpos = {n: P(*ll) for n, ll in lls.items()}
    net = di_network.load_network()
    print(f"DI network: {json.dumps(net.summary())}")

    def seq(ids):
        return [n for i, n in enumerate(ids) if i == 0 or allpos[n] != allpos[ids[i - 1]]]
    path_ids, bids = seq(path_ids), seq(bids) if bids else bids
    if FROM_ROUTES:
        route_m, back_m = routes_of_line(net, run, [allpos[n] for n in path_ids], [allpos[n] for n in bids])
    else:
        route_m = di_network.Match(net, [allpos[n] for n in path_ids])
        back_m = di_network.Match(net, [allpos[n] for n in bids]) if bids else None
    print(f"route matched: {json.dumps(route_m.report)}" + (f", opposite: {json.dumps(back_m.report)}" if back_m else ""))
    for m in [route_m] + ([back_m] if back_m else []):
        for xy, length in m.off:   # (where DI has no track the route runs on OSM: listed for review)
            lat, lon = P.ll(*xy)
            print(f"  off DI's network: {length:.1f} m from {float(lat):.5f} N {float(lon):.5f} E")
    bridge_ways = {w["id"] for w in tways if w.get("tags", {}).get("bridge") not in (None, "no")}
    whole = route_m.edges | (back_m.edges if back_m else set())
    # (the other legs of the route's facing switches are drawn too: the game shows the switch by them)
    for m in [route_m] + ([back_m] if back_m else []):
        for p, q in zip(m.pieces, m.pieces[1:]):
            if p[0] != "off" and q[0] != "off":
                x, y = (p[0], 1 if p[1] > 0 else 0), (q[0], 0 if q[1] > 0 else 1)
                whole |= {z[0] for z in net.passes.get(x, ()) if z != y}
    stretches, flags = di_network.corridor(net, tways, allpos, bridge_ways, whole)
    stretches = {e: sp for e, sp in stretches.items() if e not in whole}
    drawn_edges = whole | set(stretches)
    geo = di_network.Drawn(net, drawn_edges)
    print(f"drawn edges: {len(drawn_edges)}, on bridges {sum(bool(flags.get(e)) for e in drawn_edges)}")
    if geo.report:
        print(f"track curves: {json.dumps({k: v for k, v in geo.report.items() if not isinstance(v, list)})}")
        for h in geo.report["held_to_network_radius"]:   # (the cost of 18 m, data/truth.json min-radius-network)
            lat, lon = P.ll(*h["xy"])
            print(f"  held to 18 m: points {h['m']} m off (class {h['class_m']} m), {h['radius_m']} m over 2 m, "
                  f"{float(lat):.5f} N {float(lon):.5f} E")

    # where the drawn track has trouble (tools/fork_review.py makes review cards of them, #237): curves held to 18 m,
    # surveyed points the fitted curve misses, curves left tighter than the minimum, stretches off DI's network
    problems = {"held": geo.report.get("held_to_network_radius", []), "misses": geo.report.get("misses", []),
                "tight": geo.report.get("tighter_than_min_radius", []),
                "off": [{"xy": [round(v, 2) for v in xy], "m": round(length, 1)} for m in [route_m] + ([back_m] if back_m else [])
                        for xy, length in m.off]}
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    with replacing(os.path.join(ROOT, "reports", f"track-problems-{LINE}.json"), "w", encoding="utf-8") as f:
        json.dump(problems, f)
    pts, route_ends = geo.route(route_m)
    for i in range(1, len(pts)):
        if dist(pts[i - 1], pts[i]) > 400:
            print(f"  ! long segment {dist(pts[i-1], pts[i]):.0f} m at index {i}")
    path = Polyline(pts)
    # route position of each route node: its place on the matched line, scaled to the fitted one
    node_s = [s * path.length / (route_m.length or 1) for s in route_m.node_s]
    print(f"route: {len(path_ids)} nodes, {len(pts)} points, {path.length/1000:.2f} km")
    def spans(pairs, min_len):
        out = []
        for i in range(len(path_ids) - 1):
            if (path_ids[i], path_ids[i + 1]) in pairs:
                if out and abs(out[-1][1] - node_s[i]) < 1:
                    out[-1][1] = node_s[i + 1]
                else:
                    out.append([node_s[i], node_s[i + 1]])
        return [[round(a, 1), round(b, 1)] for a, b in out if b - a > min_len]
    bridges = spans(bridge_pairs, 8)
    tunnels = spans(tunnel_pairs, 3)
    print(f"route bridges: {bridges}  underpasses/tunnels: {tunnels}")

    switches = geo.facing(route_m, route_ends, path.at)
    for sw in switches:
        sw.pop("node", None)
    print(f"facing switches on route: {len(switches)}")
    trackwork = geo.trackwork(route_m, route_ends, path.at)    # (the speeds of D 1/2 § 25.4-5, src/speedRules.js)
    print(f"trailing switches on route: {len(trackwork['trailing'])}, crossings: {len(trackwork['crossings'])}")
    # turning loops on DI's network by the maintainer's rule, where the route follows one (tools/track_loops.py, loop-speed)
    import track_loops
    trackwork["loops"] = track_loops.on_route(route_m.pieces, route_ends, track_loops.find(net))
    print(f"loops on route: {trackwork['loops']}")
    track_lines = geo.chains(flags, stretches, XY)
    print(f"track chains: {len(track_lines)} (from {len(drawn_edges)} edges)")

    # opposite direction of the line, for oncoming trams
    back_pts, back_ends = geo.route(back_m) if back_m else ([], [])
    path_back = [[round(x, XY), round(y, XY)] for x, y in back_pts]
    def sharp(points):
        # turns over 60 degrees between segments over 0.3 m: the geometry running back on itself (#20)
        n = 0
        for a, b, c in zip(points, points[1:], points[2:]):
            u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
            lu, lv = math.hypot(*u), math.hypot(*v)
            n += lu > 0.3 and lv > 0.3 and (u[0] * v[0] + u[1] * v[1]) / (lu * lv) < 0.5
        return n
    print(f"sharp turns (over 60 degrees): path {sharp(pts)}, pathBack {sharp(back_pts)}")
    track_source = {"path": geo.sources(route_m, route_ends),
                    "pathBack": geo.sources(back_m, back_ends) if back_m else []}
    # (the route over the city graph, each piece with its s along the drawn path: the lists at s read from the edges,
    # tools/edge_lists.py; #715 step 2)
    graph_route = None
    if FROM_ROUTES:
        import graph_routes
        g_city = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
        to_g = graph_routes.edge_map(net, g_city)
        graph_route = {"graph": g_city["build"],
                       "path": graph_routes.to_graph_pieces(route_m.pieces, route_ends, net, g_city, to_g),
                       "pathBack": graph_routes.to_graph_pieces(back_m.pieces, back_ends, net, g_city, to_g) if back_m else []}
        # (the bridges and tunnels read along the route from the city graph's structures, which end at OSM's nodes:
        # the same as the OSM route's own within 0.1 m on four lines; on line 17 up to 1.0 m nearer the nodes, where the
        # route's node positions scaled to the fitted path drifted 0.06 m a km, tools/bench/edge_lists.py)
        city_st = os.path.join(ROOT, "data", "city.structures.json")
        if os.path.exists(city_st):
            import edge_lists
            st = json.load(open(city_st, encoding="utf-8"))
            if st["graph"] == g_city["build"]:
                bridges = edge_lists.intervals(graph_route["path"], st["bridges"], 8)
                tunnels = edge_lists.intervals(graph_route["path"], st["tunnels"], 3)
                print(f"route bridges from the city graph: {bridges}  tunnels: {tunnels}")
    print(f"opposite route: {len(path_back)} nodes")

    # ---------------- crossings and signals
    # (the rules and their reaches are tools/placement.py's, which the city's walks read too: tools/city_placement.py)
    pts_osm = overpass("points", Q_POINTS)
    # (a road's signal only where what it guards meets a tram track, placement.guards: over the corridor's roads,
    # footways and tram ways; the tram ways' own signals, railway=signal, from the tracks' nodes)
    tll = {n: (e["lat"], e["lon"]) for n, e in tnodes.items()}
    guard_ways = placement.Ways(
        [(e.get("tags", {}), [P(g["lat"], g["lon"]) for g in e["geometry"]])
         for e in overpass("roads", Q_ROADS)["elements"] if len(e.get("geometry") or ()) > 1]
        + [(w.get("tags", {}), [P(*tll[n]) for n in w["nodes"] if n in tll]) for w in tways])

    facts = placement.head_facts()    # (the maintainer's word: data/truth.json tramSignals)
    keep = set()

    def guards_track(p, tags, s, d, node):
        a, b = path.at(max(0.0, s - 1)), path.at(s + 1)
        fact = placement.head_fact(facts, node, b[0] - a[0], b[1] - a[1]) if node in facts else None
        if fact is not None:
            if fact:
                keep.add(node)
            return fact
        face = placement.on_tram(p[0], p[1], tags, guard_ways)
        if face is not None:    # (the tram's own: its track alone, the way it faces)
            return d < placement.TRAM_REACH and (b[0] - a[0]) * face[0] + (b[1] - a[1]) * face[1] >= 0
        g = placement.guards(p[0], p[1], tags, guard_ways)
        met = [q[0] for q in map(path.project, guard_ways.at_street(g)) if q[0] is not None and q[1] < placement.GUARD_MEET]
        return guard_ways.meets_tram(g) and not placement.passed(s, met)
    sig_s, cross_s = [], []
    seen = set()
    for e in pts_osm["elements"] + [n for n in tnodes.values() if n.get("tags", {}).get("railway") == "signal"]:
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        p = P(e["lat"], e["lon"])
        s, d, side = path.project(p)
        t = e.get("tags", {})
        if s is None:
            continue
        kind = placement.point_kind(t)
        if kind and kind[0] != "signal" and d < kind[1]:
            cross_s.append(s)
        if placement.signal_source(t) and d < placement.SIGNAL_REACH and guards_track(p, t, s, d, e["id"]):
            # (a stop line the maintainer placed: the head stands there, placement.head_at)
            a, b = path.at(max(0.0, s - 1)), path.at(s + 1)
            at = placement.head_at(facts, e["id"], b[0] - a[0], b[1] - a[1]) if e["id"] in facts else None
            q = path.project(at, s - placement.SIGNAL_GROUP, s + placement.SIGNAL_GROUP) if at else None
            if q and q[0] is not None and q[1] < placement.HEAD_AT:
                sig_s.append((q[0], e["id"], "placed"))
            else:
                sig_s.append((s, e["id"], placement.signal_kind(t, placement.on_tram(p[0], p[1], t, guard_ways))))
    signals = [{"s": round(d["s"], 1), "cross": round(d["cross"], 1), **{k: True for k in ("own", "keep", "placed") if d.get(k)}}
               for d in placement.raw_signals(sig_s, path.length, keep)]
    crossings = [round(s, 1) for s in placement.merged_crossings(cross_s)]
    print(f"signals: {len(signals)}, crossings: {len(crossings)}")

    # ---------------- GTFS
    z = zipfile.ZipFile(GTFS_ZIP)

    def rd(name):
        return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))

    ymd = service_date().strftime("%Y%m%d")
    wd = service_date().strftime("%A").lower()
    active = set()
    for c in rd("calendar.txt"):
        if c["start_date"] <= ymd <= c["end_date"] and c[wd] == "1":
            active.add(c["service_id"])
    for c in rd("calendar_dates.txt"):
        if c["date"] == ymd:
            (active.add if c["exception_type"] == "1" else active.discard)(c["service_id"])

    if RUN:
        st = {}
        pattern = tuple(run["stops"])
    else:
        trips = [t for t in rd("trips.txt")
                 if t["route_id"] == GTFS_ROUTE and t["direction_id"] == GTFS_DIRECTION
                 and t["trip_headsign"] == GTFS_HEADSIGN and t["service_id"] in active]
        shape = Counter(t["shape_id"] for t in trips).most_common(1)[0][0]
        trips = [t for t in trips if t["shape_id"] == shape]
        trip_ids = {t["trip_id"] for t in trips}
        print(f"gtfs: {len(trips)} trips on {ymd}, shape {shape}")
        st = defaultdict(list)
        for r in rd("stop_times.txt"):
            if r["trip_id"] in trip_ids:
                st[r["trip_id"]].append(r)
        patterns = Counter(tuple(r["stop_id"] for r in sorted(v, key=lambda r: int(r["stop_sequence"]))) for v in st.values())
        pattern = patterns.most_common(1)[0][0]
    stop_rows = {}
    for r in rd("stops.txt"):
        if r["stop_id"] in pattern:
            stop_rows[r["stop_id"]] = r

    # request stops: take flags from the first trip with that pattern
    flags = {}
    timetable = []
    for tid, rows in st.items():
        rows.sort(key=lambda r: int(r["stop_sequence"]))
        if tuple(r["stop_id"] for r in rows) != pattern:
            continue
        if not flags:
            flags = {r["stop_id"]: (r["pickup_type"] == "3" or r["drop_off_type"] == "3") for r in rows}
        timetable.append([secs(r["departure_time"]) for r in rows])
    if RUN:
        flags, timetable = run["flags"], run["timetable"]
    timetable.sort(key=lambda t: t[0])

    # tram lines serving each platform (for the stop sign's line plate)
    tram_routes = {r["route_id"]: r["route_short_name"] for r in rd("routes.txt")
                   if r["route_type"] == "0" and r.get("is_night") != "1"}  # day trams only
    stop_lines = defaultdict(set)
    for r in rd("route_stops.txt"):
        if r["stop_id"] in pattern and r["route_id"] in tram_routes:
            stop_lines[r["stop_id"]].add(tram_routes[r["route_id"]])

    stops = []
    s_last = 0.0
    for k, sid in enumerate(pattern):
        r = stop_rows[sid]
        p = P(float(r["stop_lat"]), float(r["stop_lon"]))
        s, d, side = path.project(p, s_min=s_last - 5, radius=2)
        if s is None or d > 60:
            s, d, side = path.project(p, s_min=s_last - 5, radius=40)
        if s is None:
            s0, d0, _ = path.project(p, radius=40)
            raise SystemExit(f"stop {k} {r['stop_name']} not on the route after s {s_last:.0f} "
                             f"(nearest anywhere: s {s0}, {d0} m off)")
        mine = THEN if THEN and k > run["change"] else LINE
        lines = sorted(stop_lines[sid] | {mine} | ({THEN} if run and k == run["change"] else set()), key=lambda x: (len(x), x))
        stops.append({"name": r["stop_name"], "s": round(s, 1), "off": round(d, 1),
                      "side": "left" if side > 0 else "right", "request": flags.get(sid, False), "lines": lines})
        s_last = s
    # The stop sign (označník): the tram front stops beside it (D 1/2 § 27.6, #258). The maintainer's placed sign
    # (data/truth.json stopSigns, keyed by the stop and the next one, or the previous one at a last stop), else
    # the archive DTM's sign beside our track (raw/dtmpoints/lineN.signs.json, tools/dtm_points.py --signs:
    # within 2 m of 22 of the maintainer's 23 placed signs, median 0.4 m; the one miss, Výstaviště, is a street rebuilt
    # since 2024), else OSM's stop position on our own track (the other direction's lies 3-6 m off, on the
    # parallel track, and was taken at 5 stops within 6 m: tools/stop_signs_review.py; within 2 m of 14 of 25),
    # else none (the game: GTFS + STOP_AHEAD).
    # Where the sign's point is its pole on the platform (the maintainer's placed sign, a DTM sign: stop_signs_review.pole),
    # the stop keeps its offset from the track too (`signOff`, + left), and the game stands the sign there; nearer the
    # track's centre than POLE_CLEAR it would stand in the tram's way, and on the left of travel it is another track's
    # (a T3's doors are on the right): those keep the game's fixed place (#685: the sign stands at its actual place on
    # the platform where a source gives it, not at a point on the track; at Královka, the one pole on the left, the
    # DTM's sign is right but belongs to the middle track).
    poles, at_track, other_side = [], [], []

    def pole_at(st_, d, side):
        if side > 0:
            other_side.append(f"{st_['name']} {d:.2f} m")
        elif d >= POLE_CLEAR:
            st_["signOff"] = round(-d, 2)
            poles.append(st_["signOff"])
        else:
            at_track.append(f"{st_['name']} {d:.2f} m")
    truth_signs = json.load(open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8")).get("stopSigns", {}).get("signs", [])
    spos = overpass("stop_positions", Q_STOPPOS, optional=True)["elements"]
    sp_ = os.path.join(ROOT, "raw", "dtmpoints", f"line{LINE}.signs.json")
    dtm_signs = [P(g["lat"], g["lon"]) for g in json.load(open(sp_, encoding="utf-8"))["signs"]] if os.path.exists(sp_) else []
    sign_facts = []  # each applied fact's state against the sign the sources give (#670)
    for k, st_ in enumerate(stops):
        nxt = stops[k + 1]["name"] if k + 1 < len(stops) else None
        prv = stops[k - 1]["name"] if k else None
        f = next((f for f in truth_signs if f["stop"] == st_["name"]
                  and (f.get("towards") == nxt if nxt else f.get("from") == prv)), None)
        cand = []
        for e in spos:
            if e.get("tags", {}).get("name") == st_["name"]:
                q = P(e["lat"], e["lon"])
                s, d, _ = path.project(q, st_["s"] - 100, st_["s"] + 100, radius=3)
                if s is not None and d < 1.5:
                    cand.append((abs(s - st_["s"]), s, tuple(q)))
        osm_s = min(cand)[1] if cand else None
        # the DTM's: on the platform side (right of travel), within 6 m of the track and 40 m of OSM's point
        # (else the GTFS point), the nearest to it (the opposite direction's sign stands on the left: 6 of the
        # 295 stops had a DTM sign on the left only)
        ref = osm_s if osm_s is not None else st_["s"]
        near = []
        for q in dtm_signs:
            s, d, side = path.project(q, ref - 45, ref + 45, radius=3)
            if s is not None and d < 6 and side < 0 and abs(s - ref) < 40:
                near.append((abs(s - ref), s, tuple(q), d, side))
        # the sign the sources give: the build's without the maintainer's (the fact's state, #670)
        chain = ("dtmpoints", *min(near)[2]) if near else ("osm", *min(cand)[2]) if cand else None
        if f:
            s, d, side = path.project((f["x"], f["y"]), st_["s"] - 150, st_["s"] + 150, radius=3)
            if s is not None and d < 8:
                st_["sign"], st_["signSrc"] = round(s, 1), "truth"
                if pole(f, dtm_signs):
                    pole_at(st_, d, side)
                sign_facts.append(sign_state(f, chain))
                continue
            print(f"  ! stop sign of {st_['name']} (truth.json) is not beside the route near the stop: {s} {d}")
        if near:
            st_["sign"], st_["signSrc"] = round(min(near)[1], 1), "dtmpoints"
            pole_at(st_, *min(near)[3:])
        elif osm_s is not None:
            st_["sign"], st_["signSrc"] = round(osm_s, 1), "osm"
    print("stop signs: " + ", ".join(f"{sum(st_.get('signSrc') == k for st_ in stops)} {k}" for k in ("truth", "dtmpoints", "osm"))
          + f", {sum('sign' not in st_ for st_ in stops)} none; the user's: "
          + ", ".join(f"{sum(e['state'] == k for e in sign_facts)} {k}" for k in sources.FACT_STATES
                      if any(e["state"] == k for e in sign_facts)))
    print(f"stop signs at their pole: {len(poles)}" + (f" ({min(map(abs, poles)):.2f}-{max(map(abs, poles)):.2f} m from the track)"
          if poles else "") + f", {len(stops) - len(poles)} at the game's place"
          + (f"; a pole too near the track: {', '.join(at_track)}" if at_track else "")
          + (f"; a pole on the left, another track's: {', '.join(other_side)}" if other_side else ""))
    # platforms (OSM): where along the route each stop's platform begins and ends, so the game
    # can require the whole set to stand alongside it (and let two sets stop one behind another).
    # Matched around the sign where there is one (Hercovka's timetable point is 86 m short of the sign,
    # by the other direction's platform)
    pjs = overpass("platforms", Q_PLATFORMS, optional=True)
    plats = [e for e in pjs["elements"] if "geometry" in e and e.get("tags", {}).get("bus") != "yes"
             or "geometry" in e and e.get("tags", {}).get("tram") == "yes"]
    for st_ in stops:
        best = None
        at = st_.get("sign", st_["s"])
        for e in plats:
            pp = [P(g["lat"], g["lon"]) for g in e["geometry"]]
            if min(dist(q, path.at(at)) for q in pp) > 60:
                continue
            pr = [path.project(q, at - 150, at + 150, radius=3) for q in pp]
            pr = [x for x in pr if x[0] is not None and x[1] < 9]
            if len(pr) < 2:
                continue
            s0, s1 = min(x[0] for x in pr), max(x[0] for x in pr)
            right = sum(1 for x in pr if x[2] < 0) > len(pr) / 2
            if s1 - s0 < 10 or s1 - s0 > 160 or at < s0 - 25 or at > s1 + 25:
                continue
            score = (0 if right else 1, abs((s0 + s1) / 2 - at))
            if best is None or score < best[0]:
                best = (score, s0, s1)
        if best:
            # (the platform reaches the sign at least: OSM's Malostranské náměstí is 7 m too short, maintainer,
            # 2026-11-05)
            st_["p0"], st_["p1"] = round(best[1], 1), round(max(best[2], st_.get("sign", best[2])), 1)
    with_p = [st_ for st_ in stops if "p0" in st_]
    if with_p:
        lens = sorted(st_["p1"] - st_["p0"] for st_ in with_p)
        print(f"platforms: {len(with_p)}/{len(stops)} stops, length {lens[0]:.0f}-{lens[-1]:.0f} m (median {lens[len(lens)//2]:.0f})")
    print(f"stops: {len(stops)}  first {stops[0]['name']} @ {stops[0]['s']}  last {stops[-1]['name']} @ {stops[-1]['s']}")
    far = [st_ for st_ in stops if st_["off"] > 25]
    for st_ in far:
        print(f"  ! stop {st_['name']} is {st_['off']} m from the track")
    if len(far) > len(stops) * 0.15:
        raise SystemExit(f"GTFS stops do not match the route (relation {OSM_RELATION}, headsign {GTFS_HEADSIGN}); try --headsign")

    # ---------------- scenery
    def ring(geom):
        out = []
        for g in geom:
            p = P(g["lat"], g["lon"])
            if not out or dist(out[-1], p) > 0.6:
                out.append(p)
        if len(out) > 2 and dist(out[0], out[-1]) < 0.6:
            out.pop()
        return [[round(x, 1), round(y, 1)] for x, y in out]

    bjs = overpass("buildings", Q_BUILDINGS)
    buildings = []
    for e in bjs["elements"]:
        t = e.get("tags", {})
        if t.get("building") in ("roof", "construction", "no") or "geometry" not in e:
            continue
        r = ring(e["geometry"])
        if len(r) < 3:
            continue
        h = None
        try:
            if "height" in t:
                h = float(t["height"].split()[0].replace(",", "."))
            elif "building:levels" in t:
                h = float(t["building:levels"].split(";")[0]) * 3.2 + 1.5
        except ValueError:
            pass
        if h is None:
            kind = t.get("building")
            if kind in ("garage", "garages", "shed", "kiosk", "hut", "service", "carport"):
                h = 3.0
            elif kind in ("house", "detached", "semidetached_house", "bungalow"):
                h = 7.0 + (e["id"] % 3)
            elif kind in ("church", "cathedral"):
                h = 22.0
            else:
                h = 14.0 + (e["id"] % 7) * 1.6
        if t.get("building:min_level") or t.get("min_height"):
            continue  # overhangs/passages: skip in the prototype
        buildings.append({"p": r, "h": round(min(h, 120), 1), "k": t.get("building", "yes")[:12]})
    print(f"buildings: {len(buildings)}")

    rjs = overpass("roads", Q_ROADS)
    roads = []
    for e in rjs["elements"]:
        if "geometry" not in e:
            continue
        road = placement.road(e.get("tags", {}), [P(g["lat"], g["lon"]) for g in e["geometry"]])
        if road is not None:
            roads.append(road)
    print(f"roads: {len(roads)}")

    gjs = overpass("green", Q_GREEN, optional=True)
    green = []
    for e in gjs["elements"]:
        if "geometry" not in e:
            continue
        t = e.get("tags", {})
        r = ring(e["geometry"])
        if len(r) >= 3:
            wood = t.get("landuse") == "forest" or t.get("natural") in ("wood", "scrub")
            green.append({"p": r, "t": "wood" if wood else "grass"})

    wjs = overpass("water", Q_WATER, optional=True)
    water = []
    for e in wjs["elements"]:
        if e["type"] == "way" and "geometry" in e:
            r = ring(e["geometry"])
            if len(r) >= 3:
                water.append(r)
        elif e["type"] == "relation":
            # assemble outer rings from member ways
            segs = [[(g["lat"], g["lon"]) for g in m["geometry"]] for m in e.get("members", [])
                    if m["type"] == "way" and m.get("role") == "outer" and "geometry" in m]
            while segs:
                cur = segs.pop(0)
                changed = True
                while changed and cur[0] != cur[-1]:
                    changed = False
                    for j, sg in enumerate(segs):
                        if sg[0] == cur[-1]:
                            cur += sg[1:]
                        elif sg[-1] == cur[-1]:
                            cur += sg[::-1][1:]
                        elif sg[-1] == cur[0]:
                            cur = sg + cur[1:]
                        elif sg[0] == cur[0]:
                            cur = sg[::-1] + cur[1:]
                        else:
                            continue
                        segs.pop(j)
                        changed = True
                        break
                if cur[0] == cur[-1] and len(cur) > 3:
                    water.append(ring([{"lat": a, "lon": b} for a, b in cur]))
    print(f"green: {len(green)}, water: {len(water)}")

    terrain = fetch_terrain(P, min(x for x, _ in pts) - DEM_MARGIN, max(x for x, _ in pts) + DEM_MARGIN,
                            min(y for _, y in pts) - DEM_MARGIN, max(y for _, y in pts) + DEM_MARGIN)

    path_xy = [[round(x, XY), round(y, XY)] for x, y in pts]
    out = {
        "line": LINE,
        "name": rel["tags"].get("name"),
        "origin": [round(float(v), 7) for v in P.origin_ll()],  # the city origin (the Marian column)
        "frame": {"crs": "EPSG:5514", "origin": [P.E0, P.N0]},  # game metres = S-JTSK minus this
        "path": path_xy,
        # the track past both termini, which the game's route includes (tools/route.py, #477)
        "pathExt": path_ext({"tracks": track_lines, "path": path_xy}, XY),
        "bridges": bridges,
        "tunnels": tunnels,
        "terrain": terrain,
        "stops": stops,
        "timetable": timetable,
        "switches": switches,
        "trackwork": trackwork,
        "signals": signals,
        "crossings": crossings,
        "tracks": track_lines,
        "pathBack": path_back,
        "trackSource": track_source,
        **({"route": graph_route} if graph_route else {}),
        "trackCurve": {"tol": track_curve.TOL, "fill": track_curve.FILL_TOL},
        "buildings": buildings,
        "roads": roads,
        "green": green,
        "water": water,
    }
    if THEN:
        # the line number changes at this stop (index into stops): passengers of the first line
        # all leave there, the tram waits and departs as the second line
        out["segments"] = [{"line": LINE, "from": 0}, {"line": THEN, "from": run["change"]}]
    # the facts applied over DI on the whole network (data/truth.json switchTips, photoTracks: di_network.py) that lie
    # on the tracks this line draws (its route both ways and the others: a switch's legs), with their state (#670)
    on_tracks = [path] + ([Polyline(back_pts)] if len(back_pts) > 1 else []) + [
        Polyline([q[:2] for q in t["p"]]) for t in track_lines if len(t.get("p") or []) > 1]
    di_facts = {k: [e for e in v if any(pl.project(e["at"])[1] <= 15 for pl in on_tracks)] for k, v in net.facts.items()}
    one = sources.single
    by = lambda ranges: [round(sum(b - a for a, b, s in ranges if s == k)) for k in ("ortho", "di", "dtmp", "osm")]
    out["provenance"] = sources.stamp("build_line.py", {
        "path": sources.entry("tracks", by(track_source["path"]), "m"),
        "pathBack": sources.entry("tracks", by(track_source["pathBack"]), "m"),
        "tracks": sources.entry("tracks", [sum(t["src"] == k for t in track_lines) for k in ("ortho", "di", "dtmp", "osm")], "chains"),
        "switches": one("tracks", "osm", len(switches)),
        "bridges": one("structures", "osm", len(bridges), "route ranges"),
        "tunnels": one("structures", "osm", len(tunnels), "route ranges"),
        "terrain": one("terrain", "coarse", terrain["nx"] * terrain["ny"], "cells"),
        "stops": one("stops", "gtfs", len(stops)),
        "signs": sources.entry("signs", [sum(st_.get("signSrc") == k for st_ in stops) for k in ("truth", "dtmpoints", "osm")]
                               + [sum("sign" not in st_ for st_ in stops)], "stops"),
        "timetable": one("timetable", "gtfs", len(timetable), "trips"),
        "signals": one("signals", "osm", len(signals)), "crossings": one("crossings", "osm", len(crossings)),
        "buildings": one("buildings", "osm", len(buildings)), "roads": one("streets", "osm", len(roads)),
        "green": one("areas", "osm", len(green)), "water": one("areas", "osm", len(water))},
        facts={"stopSigns": sign_facts, **di_facts})
    out["attribution"] = sources.attribution(out["provenance"])
    dst = os.path.join(OUT, f"line{LINE}.json")
    with replacing(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {dst} ({os.path.getsize(dst)/1e6:.2f} MB)")
    # index of built lines for the menu
    idx_path = os.path.join(OUT, "lines.json")
    idx = {}
    if os.path.exists(idx_path):
        with open(idx_path, encoding="utf-8") as f:
            idx = {l["line"]: l for l in game_lines.listed(json.load(f))}
    idx[LINE] = {"line": LINE, "from": stops[0]["name"], "to": stops[-1]["name"],
                 "km": round(path.length / 1000, 1), "stops": len(stops)}
    if THEN:
        idx[LINE].update({"then": THEN, "via": stops[run["change"]]["name"]})
    with replacing(idx_path, "w", encoding="utf-8") as f:
        json.dump(sorted(idx.values(), key=lambda l: int(l["line"])), f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    import heavy
    heavy.turn(f"build_line {LINE}")  # (a heavy job run alone, 60-77 s; under rebuild.py in its turn, #536)
    main()
