# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public TI map service's supports kept while it is served (#277; the maintainer, 2026-12-04: the TI files are no
longer open data, the map service still draws and answers): the service's drawing of its supports layer and its
answer at each support drawn, along what the game needs, in the maintainer's order:

1. `tram`: every track of the city's graph (data/city.graph.json); a support within TRAM m of a track is asked (a
   street's width: the hooks on buildings, THMP's, a median 9.4 m out and 34 of 298 in the last 5 m of the first run's
   25 m, so more stand further);
2. `trolleybus`: the trolleybus routes' shapes of the timetable (raw/PID_GTFS.zip, route_type 11) and a square of
   2 END m round each shape's end (the loops and the stands at a terminus); a support within ROAD m of a shape;
3. `rail`: the railway's yards and stations (OSM's landuse=railway) whole, then its tracks (railway=rail, sidings too)
   within RAIL m: Správa železnic's poles and the lamps of stations and yards;
4. `streets`: the streets (OSM's, STREETS) within CENTRE_R of Staroměstské náměstí, STREET m each way, where 1-3 drew
   no window: the hooks on the old town's buildings, a lamp's span wire across the street (the maintainer, 2026-12-06:
   1,248 of the 1,285 hooks 1-3 found stand within 3 km of the centre, where 1-3 drew 71 % of the streets);
5. `rest`: every support drawn in the windows of 1-4 and not asked yet (the lamps the archive misses, mostly).

A window is the service's drawing of 2 WIN m at 0.2 m a pixel (tools/ti_supports.py `drawing`, `dots`), on a grid of
STEP m in the city frame, inside Prague's boundary (OSM); its PNG is kept as drawn (raw/dtm-ti-wms/drawings/), its dots by place. A support is asked as
tools/ti_supports.py asks (`question`, the layers ASK) unless one within KNOWN m was asked before (the archive's
second-layer poles, tools/ti_supports.py's dots, this scan's). Everything is kept in raw/dtm-ti-wms/scan.json as the
service gives it. A request a second (PAUSE), one at a time; a run stops at `--until` and the next one goes on.

    python -P -E tools/ti_scan.py                                  # what is held, by phase and kind
    python -P -E tools/ti_scan.py --run --until 07:00              # draws and asks, phase by phase, until then
    python -P -E tools/ti_scan.py --run --phases tram,trolleybus   # some phases only

The service: "DTM kraje - WMS technická infrastruktura" (public part, no login); IPR's rules I.8, CC BY 4.0,
datový podklad © IPR Praha (tools/ti_supports.py).
"""
import argparse
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import ti_supports as T  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw", "dtm-ti-wms", "scan.json")
PNGS = os.path.join(ROOT, "raw", "dtm-ti-wms", "drawings")      # (each folder a zip of the snapshot's, unzipped flat)
ST_PNGS = os.path.join(ROOT, "raw", "dtm-ti-wms", "stations")
CABLE_PNGS = os.path.join(ROOT, "raw", "dtm-ti-wms", "cables")
GTFS = os.path.join(ROOT, "raw", "PID_GTFS.zip")
PHASES = ("tram", "trolleybus", "rail", "streets", "rest")
WIN = T.WIN              # m: half a drawing's side (160 m at 0.2 m a pixel), and the grid's step
TRAM, ROAD, RAIL = 60.0, 40.0, 40.0   # m from a track or route: a support asked
END = 120.0              # m: half the square round a trolleybus shape's end
CENTRE = (50.0875, 14.4213)   # Staroměstské náměstí (WGS 84)
CENTRE_R = 4000.0        # m: the streets phase's reach from it
STREET = 30.0            # m from a street's axis: its buildings' facades
STREETS = ("primary", "secondary", "tertiary", "residential", "living_street", "unclassified", "pedestrian")
STEP = 150.0             # m between two windows' centres (a window is 2 WIN = 160 m: 10 m of overlap)
KNOWN = T.KNOWN          # m: a support this near one asked before is that one
PAUSE = 1.0              # s between two requests
ASK = "sdil_st_ti_podp_zar,el_ved_trasa,el_ved_zar"   # the supports, the electric routes, the electric devices
BOX = (49.94, 14.22, 50.18, 14.71)   # S, W, N, E: Prague (the service draws nothing outside it)


def grid(x, y, half=WIN):
    return (round(x / half) * half, round(y / half) * half)


def trolleybus(frame, path=GTFS):
    """(the trolleybus shapes as shapely lines in the city frame, their ends as points) of the timetable."""
    import zipfile
    import shapely
    with zipfile.ZipFile(path) as z:
        def rows(name):
            return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))
        routes = {r["route_id"] for r in rows("routes.txt") if r["route_type"] == "11"}
        shapes = {t["shape_id"] for t in rows("trips.txt") if t["route_id"] in routes}
        pts = {}
        for s in rows("shapes.txt"):
            if s["shape_id"] in shapes:
                pts.setdefault(s["shape_id"], []).append((int(s["shape_pt_sequence"]), float(s["shape_pt_lat"]), float(s["shape_pt_lon"])))
    lines = []
    for k in sorted(pts):
        v = sorted(pts[k])
        x, y = frame.xy([p[1] for p in v], [p[2] for p in v])
        xy = list(zip((float(a) for a in x), (float(b) for b in y)))
        if len(xy) > 1:
            lines.append(shapely.LineString(xy))
    ends = [shapely.Point(ln.coords[i]) for ln in lines for i in (0, -1)]
    return lines, ends


def railway(frame):
    """(the yards and stations as shapely polygons, the tracks as lines) of OSM's local extract in BOX, city frame."""
    import osm_local
    import shapely

    def xy(g):
        x, y = frame.xy([p["lat"] for p in g], [p["lon"] for p in g])
        return list(zip((float(a) for a in x), (float(b) for b in y)))
    yards = [shapely.Polygon(xy(w["geometry"])) for w in osm_local.ways(lambda t: t.get("landuse") == "railway", bbox=BOX)
             if len(w.get("geometry") or []) >= 4]
    rails = [shapely.LineString(xy(w["geometry"])) for w in osm_local.ways(lambda t: t.get("railway") == "rail", bbox=BOX)
             if len(w.get("geometry") or []) >= 2]
    return [p.buffer(0) for p in yards if p.area > 0], sorted(rails, key=lambda r: -r.length)


def streets(frame, reach=CENTRE_R, width=STREET):
    """The streets (OSM's local extract, STREETS) within `reach` m of the centre, `width` m each way, as one shapely
    shape in the city frame."""
    import osm_local
    import shapely
    cx, cy = (float(v) for v in frame.xy(*CENTRE))
    disc = shapely.Point(cx, cy).buffer(reach)
    out = []
    for w in osm_local.ways(lambda t: t.get("highway") in STREETS, bbox=BOX):
        g = w.get("geometry") or []
        if len(g) < 2:
            continue
        x, y = frame.xy([p["lat"] for p in g], [p["lon"] for p in g])
        ln = shapely.LineString(list(zip((float(a) for a in x), (float(b) for b in y))))
        if ln.intersects(disc):
            out.append(ln.intersection(disc).buffer(width))
    return shapely.union_all(out) if out else shapely.Polygon()


def prague(frame):
    """Prague's boundary (OSM's administrative relation, admin_level 4: 496 km2) as a shapely polygon, city frame: the
    service draws nothing outside it."""
    import osm_local
    import shapely
    from shapely.ops import polygonize, unary_union
    rs = osm_local.relations(lambda t: t.get("boundary") == "administrative" and t.get("name") == "Praha")
    r = min(rs, key=lambda r: int(r["tags"].get("admin_level", 99)))
    refs = {m["ref"] for m in r["members"] if m["type"] == "way" and m["role"] in ("outer", "")}
    ls = []
    for w in osm_local.ways(lambda t: t.get("boundary") == "administrative" or "admin_level" in t):
        if w["id"] in refs:
            x, y = frame.xy([p["lat"] for p in w["geometry"]], [p["lon"] for p in w["geometry"]])
            ls.append(shapely.LineString(list(zip((float(a) for a in x), (float(b) for b in y)))))
    return unary_union(list(polygonize(unary_union(ls))))


def tiles(zone, step=STEP, half=WIN):
    """The window centres (city frame) on a grid of `step` m whose window (2 `half` m: the neighbours overlap by
    2 half - step m, so a support's dot on a border is whole in one) meets `zone`, from the west, each once."""
    import shapely
    if zone.is_empty:
        return []
    shapely.prepare(zone)
    x0, y0, x1, y1 = zone.bounds
    out = []
    for gx in range(int((x0 - half) // step), int((x1 + half) // step) + 2):
        for gy in range(int((y0 - half) // step), int((y1 + half) // step) + 2):
            c = (gx * step, gy * step)
            if zone.intersects(shapely.box(c[0] - half, c[1] - half, c[0] + half, c[1] + half)):
                out.append((float(c[0]), float(c[1])))
    return out


def plan(root=ROOT, frame=None):
    """[(phase, [window centres], the zone a support is asked in (shapely, city frame))] in the maintainer's order;
    within a phase its first part first (the trolleybus termini, the railway's yards), and a window once over all."""
    import city_tiles
    import shapely
    from geo import Frame
    F = frame or Frame()
    city = prague(F)
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        tracks = city_tiles.edges(json.load(f))
    tl, ends = trolleybus(F, os.path.join(root, os.path.relpath(GTFS, ROOT)))
    yards, rails = railway(F)
    parts = [("tram", [shapely.union_all([t.buffer(TRAM) for t in tracks])]),
             ("trolleybus", [shapely.union_all([shapely.box(p.x - END, p.y - END, p.x + END, p.y + END) for p in ends]),
                             shapely.union_all([t.buffer(ROAD) for t in tl])]),
             ("rail", [shapely.union_all(yards), shapely.union_all([r.buffer(RAIL) for r in rails])]),
             ("streets", [streets(F)])]
    out, seen = [], set()
    for phase, zones in parts:
        zones = [z.intersection(city) for z in zones]
        wins = []
        for z in zones:
            for c in tiles(z):
                if c not in seen:
                    seen.add(c)
                    wins.append(c)
        out.append((phase, wins, shapely.union_all(zones)))
    return out


class Held:
    """What the scan holds (scan.json) and the places asked before it, by 5 m cell in S-JTSK."""

    def __init__(self, doc, before=()):
        self.doc = doc
        doc.setdefault("windows", {})
        doc.setdefault("found", {})
        self.cell = {}
        for e, n in before:
            self.mark(e, n)
        for r in doc["found"].values():
            self.mark(r["e"], r["n"])

    def mark(self, e, n):
        self.cell.setdefault((int(e // 5), int(n // 5)), []).append((e, n))

    def seen(self, e, n):
        i, j = int(e // 5), int(n // 5)
        return any(abs(p[0] - e) <= KNOWN and abs(p[1] - n) <= KNOWN
                   for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for p in self.cell.get((a, b), ()))


def question(e, n):
    q = T.question(e, n)
    q["layers"] = q["query_layers"] = ASK
    return q


def fetch_png(params, url=T.URL, pause=PAUSE):
    """The service's drawing as PNG bytes."""
    import urllib.parse
    import urllib.request
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "tatra-t3-prague-game/0.1 (ti scan)"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as ex:   # (a reset now and then: wait and ask again)
            print(f"  {ex}; retrying", flush=True)
            time.sleep(pause * 10 * (attempt + 1))
    raise SystemExit("the map service does not draw: " + url)


def grey(png):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(png)).convert("L"))


def run(steps, frame, held, phases=PHASES, draw=fetch_png, ask=None, pause=PAUSE, stop=None, log=print, save=None,
        pngs=PNGS):
    """Draws each window of the phases not drawn yet and asks each support drawn in the phase's zone and not asked
    before; then `rest` asks what the windows drew and no phase asked. `stop()` true ends it. Returns (windows, asks)."""
    import shapely
    import city_signs
    ask = ask or city_signs.ask
    nw = na = 0
    since = [0]

    def do_ask(e, n, phase, window):
        nonlocal na
        held.mark(e, n)
        res = ask(question(e, n), T.URL)
        if "features" not in res:
            raise SystemExit(f"the map service: {str(res)[:200]}")
        held.doc["found"][f"{e:.1f},{n:.1f}"] = {"e": e, "n": n, "phase": phase, "window": window, "t": time.strftime("%Y-%m-%d"),
                                                  "features": [{"layer": f.get("layerName"), **f.get("properties", {})} for f in res["features"]]}
        na += 1
        since[0] += 1
        if save and since[0] >= 100:
            save()
            since[0] = 0
        if pause:
            time.sleep(pause)

    for phase, wins, zone in steps:
        if phase not in phases:
            continue
        if zone is not None:
            shapely.prepare(zone)
        todo = [c for c in wins if f"{c[0]:.0f},{c[1]:.0f}" not in held.doc["windows"]]
        log(f"{phase}: {len(wins)} windows, {len(todo)} not drawn yet")
        for x, y in todo:
            if stop and stop():
                return nw, na
            key = f"{x:.0f},{y:.0f}"
            e0, n0 = (float(v) for v in frame.to_jtsk(x, y))
            png = draw(T.drawing(e0, n0))
            if pngs:
                os.makedirs(pngs, exist_ok=True)
                with replacing(os.path.join(pngs, f"{e0:.0f}_{n0:.0f}.png"), "wb") as fh:
                    fh.write(png)
            dots = T.dots(grey(png), e0, n0)
            held.doc["windows"][key] = {"phase": phase, "e": round(e0, 2), "n": round(n0, 2), "dots": [[e, n] for e, n in dots],
                                        "t": time.strftime("%Y-%m-%d")}
            nw += 1
            asked = 0
            for e, n in dots:
                lx, ly = (float(v) for v in frame.from_jtsk(e, n))
                if zone is not None and not shapely.contains_xy(zone, lx, ly):
                    continue
                if held.seen(e, n):
                    continue
                if stop and stop():
                    return nw, na
                do_ask(e, n, phase, key)
                asked += 1
            log(f"{phase} {key}: {len(dots)} drawn, {asked} asked ({nw} windows, {na} asked this run, {len(held.doc['found'])} held)")
            if save and nw % 10 == 0:
                save()
            if pause:
                time.sleep(pause)
    if "rest" in phases:
        left = [(w["dots"], k) for k, w in held.doc["windows"].items()]
        log(f"rest: the supports drawn in {len(left)} windows and not asked")
        for dots, key in left:
            for e, n in dots:
                if held.seen(e, n):
                    continue
                if stop and stop():
                    return nw, na
                do_ask(e, n, "rest", key)
    return nw, na


# ---- the extras (the maintainer, 2026-12-05): small marks, the electric network's stations, the cables' drawings ----

SMALL = 4                # pixels: a mark this big or more, re-read from the kept drawings (a support cut by a border)
ST_HALF, ST_STEP = 400.0, 780.0    # m: a station drawing's half side (1 m a pixel: at 2 m the service draws only the large
                                   # stations, 36 over Prague, all PRE's, 2026-12-05) and the grid's step
ST_NEAR = 400.0          # m from a tram or trolleybus track or a railway: a station asked (DPP's traction substations)
ST_ASK = "el_ved_st_p,el_ved_st_b"
EXTRAS = ("small", "stations", "cables")


def small(held, frame, ask=None, pause=PAUSE, stop=None, log=print, save=None, pngs=PNGS):
    """The marks of SMALL pixels or more in the kept drawings not asked yet: asked as `small`."""
    n = 0
    for key, w in list(held.doc["windows"].items()):
        p = os.path.join(pngs, f"{w['e']:.0f}_{w['n']:.0f}.png")
        if not os.path.exists(p):
            continue
        with open(p, "rb") as fh:
            got = T.dots(grey(fh.read()), w["e"], w["n"], least=SMALL)
        for e, nn in got:
            if held.seen(e, nn):
                continue
            if stop and stop():
                return n
            _ask(held, e, nn, "small", key, ask, pause, save)
            n += 1
    log(f"small: {n} asked")
    return n


def _ask(held, e, n, phase, window, ask=None, pause=PAUSE, save=None, layers=None, into="found"):
    import city_signs
    ask = ask or city_signs.ask
    if into == "found":
        held.mark(e, n)
    q = question(e, n)
    if layers:
        q["layers"] = q["query_layers"] = layers
    res = ask(q, T.URL)
    if "features" not in res:
        raise SystemExit(f"the map service: {str(res)[:200]}")
    rec = {"e": e, "n": n, "phase": phase, "window": window, "t": time.strftime("%Y-%m-%d"),
           "features": [{"layer": f.get("layerName"), **f.get("properties", {})} for f in res["features"]]}
    if into == "found":
        held.doc["found"][f"{e:.1f},{n:.1f}"] = rec
    else:
        held.doc.setdefault(into, {}).setdefault("found", {})[f"{e:.1f},{n:.1f}"] = rec
    if save and len(held.doc.get(into, {}).get("found", held.doc["found"])) % 100 == 0:
        save()
    if pause:
        time.sleep(pause)


def blobs(rgb, e0, n0, half, least=2):
    """The inked areas of a drawing (an RGB array) as [(e, n, pixels)] S-JTSK."""
    import numpy as np
    from scipy import ndimage
    px = rgb.shape[0]
    lab, k = ndimage.label(np.any(np.asarray(rgb)[:, :, :3] < 245, axis=2))
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        m = int((lab[sl] == i).sum()) if sl is not None else 0
        if m < least:
            continue
        cy, cx = ndimage.center_of_mass(lab[sl] == i)
        cy, cx = cy + sl[0].start, cx + sl[1].start
        out.append((round(e0 - half + (cx + 0.5) / px * 2 * half, 1), round(n0 + half - (cy + 0.5) / px * 2 * half, 1), m))
    return out


def stations(held, frame, near, city, draw=fetch_png, ask=None, pause=PAUSE, stop=None, log=print, save=None, pngs=ST_PNGS):
    """The electric network's stations over Prague: drawings of 2 ST_HALF m, each station within ST_NEAR m of `near`
    (shapely, city frame) asked."""
    import numpy as np
    import shapely
    from PIL import Image
    st = held.doc.setdefault("stations", {"tiles": {}, "found": {}})
    if st.get("half") != ST_HALF:   # (drawings of another scale kept apart)
        old = {k: v for k, v in st.items() if k != "half"}
        if old.get("tiles"):
            held.doc[f"stations_{st.get('half', 800.0):.0f}"] = old
        st = held.doc["stations"] = {"half": ST_HALF, "tiles": {}, "found": {}}
    shapely.prepare(near)
    wins = tiles(city.intersection(near.buffer(ST_NEAR)), ST_STEP, ST_HALF)
    log(f"stations: {len(wins)} drawings, {sum(f'{x:.0f},{y:.0f}' not in st['tiles'] for x, y in wins)} not drawn yet")
    n = 0
    for x, y in wins:
        key = f"{x:.0f},{y:.0f}"
        if stop and stop():
            return n
        e0, n0 = (float(v) for v in frame.to_jtsk(x, y))
        if key not in st["tiles"]:
            p = T.drawing(e0, n0, ST_HALF)
            p["layers"] = "el_ved_st_p"
            png = draw(p)
            if pngs:
                os.makedirs(pngs, exist_ok=True)
                with replacing(os.path.join(pngs, f"{e0:.0f}_{n0:.0f}_{ST_HALF:.0f}.png"), "wb") as fh:
                    fh.write(png)
            st["tiles"][key] = {"e": round(e0, 1), "n": round(n0, 1),
                                "blobs": blobs(np.asarray(Image.open(io.BytesIO(png)).convert("RGB")), e0, n0, ST_HALF)}
            if pause:
                time.sleep(pause)
        for e, nn, m in st["tiles"][key]["blobs"]:
            if f"{e:.1f},{nn:.1f}" in st["found"]:
                continue
            lx, ly = (float(v) for v in frame.from_jtsk(e, nn))
            if not shapely.dwithin(near, shapely.Point(lx, ly), ST_NEAR):
                continue
            if stop and stop():
                return n
            _ask(held, e, nn, "stations", key, ask, pause, save, layers=ST_ASK, into="stations")
            n += 1
        if save:
            save()
    log(f"stations: {n} asked, {len(st['found'])} held")
    return n


def cables(held, frame, draw=fetch_png, pause=PAUSE, stop=None, log=print, save=None, pngs=CABLE_PNGS):
    """The electric routes' drawing (el_ved_trasa: every owner's cables) over each tram and trolleybus window, kept."""
    cb = held.doc.setdefault("cables", {})
    todo = [(k, w) for k, w in held.doc["windows"].items() if w["phase"] in ("tram", "trolleybus") and k not in cb]
    log(f"cables: {len(todo)} drawings to make")
    for i, (key, w) in enumerate(todo, 1):
        if stop and stop():
            return i - 1
        p = T.drawing(w["e"], w["n"])
        p["layers"] = "el_ved_trasa"
        png = draw(p)
        os.makedirs(pngs, exist_ok=True)
        with replacing(os.path.join(pngs, f"{w['e']:.0f}_{w['n']:.0f}.png"), "wb") as fh:
            fh.write(png)
        cb[key] = len(png)
        if save and i % 20 == 0:
            save()
            log(f"cables: {i} of {len(todo)}")
        if pause:
            time.sleep(pause)
    return len(todo)


def until(hhmm, clock=time.time):
    """stop(): true from the next `hhmm` (local time) on."""
    h, m = (int(v) for v in hhmm.split(":"))
    now = time.localtime(clock())
    end = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, h, m, 0, 0, 0, -1))
    if end <= clock():
        end += 86400
    return lambda: clock() >= end


def before(root=ROOT):
    """The places tools/ti_supports.py asked (S-JTSK): the archive's second-layer poles and the dots of its runs."""
    import geo
    p = os.path.join(root, os.path.relpath(T.OUT, T.ROOT))
    out = []
    with open(os.path.join(root, os.path.relpath(T.POINTS, T.ROOT)), encoding="utf-8") as f:
        out += [(e, n) for _, e, n in T.poles(json.load(f), geo.Frame())]
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            out += [(r["e"], r["n"]) for r in json.load(f).get("gaps", {}).get("found", {}).values()]
    return out


def summary(doc):
    by = {}
    for r in doc.get("found", {}).values():
        k = (r["phase"], T.what(r))
        by[k] = by.get(k, 0) + 1
    ws = {}
    for w in doc.get("windows", {}).values():
        ws[w["phase"]] = ws.get(w["phase"], 0) + 1
    lines = [f"{len(doc.get('windows', {}))} windows drawn ({', '.join(f'{n} {p}' for p, n in ws.items()) or 'none'}), "
             f"{len(doc.get('found', {}))} supports asked"]
    for p in PHASES:
        got = {k: n for (ph, k), n in by.items() if ph == p}
        if got:
            lines.append(f"  {p}: " + ", ".join(f"{n} {k}" for k, n in sorted(got.items(), key=lambda kv: -kv[1])))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="store_true", help="draw and ask")
    ap.add_argument("--phases", default=",".join(PHASES), help="of " + ",".join(PHASES))
    ap.add_argument("--extras", default="", help="of " + ",".join(EXTRAS) + ": after the phases (--phases none: alone)")
    ap.add_argument("--until", default="07:00", help="local time to stop at (HH:MM), or none: one pass to the end")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    doc = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as fh:
            doc = json.load(fh)
    if a.run:
        from geo import Frame
        phases = [p.strip() for p in a.phases.split(",") if p.strip() and p.strip() != "none"]
        bad = [p for p in phases if p not in PHASES]
        if bad:
            raise SystemExit(f"no phase {', '.join(bad)}: {', '.join(PHASES)}")
        doc.update({"source": T.SOURCE, "service": T.SERVICE, "url": T.URL, "layers": ASK})
        held = Held(doc, before())
        F = Frame()
        steps = plan(frame=F)
        for p, w, _ in steps:
            print(f"{p}: {len(w)} windows planned", flush=True)

        def save():
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            with replacing(OUT, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False)
        stop = None if a.until == "none" else until(a.until)
        nw, na = run(steps, F, held, phases=phases, stop=stop, log=lambda s: print(s, flush=True), save=save)
        save()
        log = lambda s: print(s, flush=True)  # noqa: E731
        ex = [x.strip() for x in a.extras.split(",") if x.strip()]
        if "small" in ex:
            na += small(held, F, stop=stop, log=log, save=save)
            save()
        if "stations" in ex:
            import shapely
            near = shapely.union_all([z for _, _, z in steps])
            stations(held, F, near, prague(F), stop=stop, log=log, save=save)
            save()
        if "cables" in ex:
            cables(held, F, stop=stop, log=log, save=save)
            save()
        print(f"{nw} windows drawn and {na} supports asked this run -> {os.path.relpath(OUT, ROOT)}", flush=True)
    print(summary(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
