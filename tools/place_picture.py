# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture of a place for review (#715, #940): IPR Praha's orthophoto with the city track graph's edges (numbered,
arrows the way trams run, optionally coloured by the lines that run them), OSM's tram ways with the nodes they share,
OSM's tram platforms (yellow, outlined: what tools/city_platforms.py binds the stops to), the stop signs (the survey's
where raw/dtmpoints/city.signs.json is there, the maintainer's placed ones) and the timetable's stops labelled with
what uses them (the tram routes arriving or leaving there, the buses).

    python -P -E tools/place_picture.py --stop "Sídliště Řepy" --lines 9,10        # centred on the stop's platforms
    python -P -E tools/place_picture.py --at=-2935,105 --half 110 --osm --name Královka
    python -P -E tools/place_picture.py --stop Kotlářka --no-edges --osm --out reports/places/kotlarka.jpg
    python -P -E tools/place_picture.py --stop Libuš --points --half 45   # where each stop's front stops (#967)

`--points` draws each stop's point as data/city.stops.json binds it (tools/city_platforms.py, tools/stop_points.py): a
white ring where the front stops, a line to its sign's pole, labelled with the stops that use it and the point's source.

The image is the leaf-off flight of 2026 (`ort/mimovegetacni_letecke_snimkovani`, CC BY 4.0, IPR Praha; tools/sources.py
`ortho`), fetched per place and cached beside the picture in reports/places/; a picture is looked at, never committed.
The graph and the routes are data/city.graph.json, city.speeds.json and city.routes.json; the platforms raw/'s GTFS;
OSM's ways its local extract. Arguments with a minus sign take `=` (--at=-2935,105).
"""
import argparse
import csv
import io
import json
import math
import os
import sys
import urllib.request
import zipfile
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE = "https://gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer/exportImage"
W = 1300           # px: the picture's side
PALETTE = [(230, 40, 40), (40, 120, 255), (0, 170, 80), (230, 150, 0), (170, 60, 230), (0, 190, 200), (230, 50, 160),
           (120, 120, 30)]
# the track styles as bands (--styles): a band of the bed's width over the photo, the scheme's and the default's apart
STYLE_COLOURS = {"embedded": (40, 90, 255), "setts": (225, 0, 225), "panels": (255, 40, 40), "grass": (0, 215, 60),
                 "ballast": (255, 140, 0), None: (255, 235, 0)}
BED = 2.7          # m: a bed's width (tools/track_styles.py BED)
LINE_COLOURS = [(215, 30, 120), (20, 110, 230), (0, 150, 70), (220, 120, 0), (120, 60, 200)]
PLATFORM, SIGN, PLACED = (255, 225, 0), (225, 30, 30), (0, 160, 60)   # OSM's platforms; the survey's signs; the placed ones


def to_px(x0, y0, half, w=W):
    """The city frame to the picture's pixels (north up) around (x0, y0), `half` m each way."""
    sc = w / (2 * half)
    return lambda x, y: ((x - x0 + half) * sc, (y0 + half - y) * sc)


def platform_uses(routes, names, keep=None):
    """{GTFS stop ID: ["tram 9 arrives", ...]}: the covered routes ending and starting at each platform (`keep`: only
    these lines, where any of them use it)."""
    out = defaultdict(set)
    for r in routes:
        if r.get("status") != "covered" or not r.get("stops"):
            continue
        out[r["stops"][-1][0]].add((r["route"], "arrives"))
        out[r["stops"][0][0]].add((r["route"], "leaves"))
    res = {}
    for sid, uses in out.items():
        mine = [u for u in uses if keep and u[0] in keep] or sorted(uses)
        res[sid] = [f"tram {ln} {how}" for ln, how in sorted(mine, key=lambda u: (u[0].zfill(3), u[1]))]
    return res


def gtfs_stops(name=None):
    """The GTFS stops (location_type 0), each {id, name, code, lat, lon}, and {stop ID: other routes' short names}."""
    with zipfile.ZipFile(os.path.join(ROOT, "raw", "PID_GTFS.zip")) as z:
        rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))  # noqa: E731
        stops = [{"id": r["stop_id"], "name": r["stop_name"], "code": r["platform_code"], "lat": float(r["stop_lat"]),
                  "lon": float(r["stop_lon"])} for r in rd("stops.txt") if r["location_type"] == "0"
                 and (name is None or r["stop_name"] == name)]
        kind = {r["route_id"]: (r["route_short_name"], r["route_type"]) for r in rd("routes.txt")}
        ids = {s["id"] for s in stops}
        other = defaultdict(set)
        for r in rd("route_stops.txt"):
            if r["stop_id"] in ids and kind.get(r["route_id"], ("", "0"))[1] != "0":
                other[r["stop_id"]].add(kind[r["route_id"]][0])
    return stops, other


def ortho(x0, y0, half, cache):
    """The orthophoto of the window, W px a side, cached at `cache`."""
    from PIL import Image
    from geo import ORIGIN
    if not os.path.exists(cache):
        e0, n0 = x0 + ORIGIN[0] - half, y0 + ORIGIN[1] - half
        url = (f"{SERVICE}?bbox={e0},{n0},{e0 + 2 * half},{n0 + 2 * half}&bboxSR=5514&imageSR=5514&size={W},{W}"
               f"&format=png&f=image")
        req = urllib.request.Request(url, headers={"User-Agent": "tram-game-prototype/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            Image.open(io.BytesIO(r.read())).convert("RGB").save(cache)
    return Image.open(cache).convert("RGB").resize((W, W))


def arrow(d, P, p, q, col):
    """An arrowhead at q pointing from p (city frame points)."""
    hx, hy = q[0] - p[0], q[1] - p[1]
    m = math.hypot(hx, hy) or 1
    hx, hy = hx / m, hy / m
    tip = P(*q)
    l1 = P(q[0] - 5 * hx + 2.6 * hy, q[1] - 5 * hy - 2.6 * hx)
    l2 = P(q[0] - 5 * hx - 2.6 * hy, q[1] - 5 * hy + 2.6 * hx)
    d.polygon([tip, l1, l2], fill=col + (255,))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stop", help="centre on this GTFS stop name's platforms, and label them")
    ap.add_argument("--at", help="x,y in the city frame (write --at=-2935,105)")
    ap.add_argument("--half", type=float, default=100.0, help="m from the centre to the picture's edge")
    ap.add_argument("--lines", help="colour the edges these lines' routes run, and keep their uses on the labels")
    ap.add_argument("--osm", action="store_true", help="OSM's tram ways too, numbered, their shared nodes ringed")
    ap.add_argument("--no-edges", action="store_true")
    ap.add_argument("--styles", nargs="?", const=os.path.join(ROOT, "data", "city.styles.json"),
                    help="every edge's track style as a band of the bed's width (data/city.styles.json, or the file given: "
                         "a build's before a rule change), each section's end ticked; yellow where no section is")
    ap.add_argument("--no-platforms", action="store_true")
    ap.add_argument("--points", action="store_true", help="each stop's point, where its front stops (data/city.stops.json)")
    ap.add_argument("--name", help="the title, without --stop")
    ap.add_argument("--out")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from PIL import Image, ImageDraw, ImageFont
    from shapely.geometry import LineString, box
    from geo import Frame
    import track_graph
    F = Frame()
    stops, other = gtfs_stops()
    if a.stop:
        mine = [s for s in stops if s["name"] == a.stop]
        if not mine:
            sys.exit(f"no stop named {a.stop!r} in the timetable")
        pts = [tuple(map(float, F.xy(s["lat"], s["lon"]))) for s in mine]
        x0, y0 = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    elif a.at:
        x0, y0 = map(float, a.at.split(","))
    else:
        sys.exit("--stop or --at")
    title = a.stop or a.name or f"({x0:.0f}, {y0:.0f})"
    import unicodedata
    plain = unicodedata.normalize("NFKD", title.lower()).encode("ascii", "ignore").decode()
    slug = "".join(c if c.isalnum() else "-" for c in plain).strip("-") or "place"
    out = a.out or os.path.join(ROOT, "reports", "places", f"{slug}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cache = os.path.join(os.path.dirname(out), f"{slug}-{x0:.0f}_{y0:.0f}_{a.half:.0f}-ortho.png")
    im = Image.blend(ortho(x0, y0, a.half, cache), Image.new("RGB", (W, W), (255, 255, 255)), 0.25)
    d = ImageDraw.Draw(im, "RGBA")
    P = to_px(x0, y0, a.half)
    win = box(x0 - a.half, y0 - a.half, x0 + a.half, y0 + a.half)
    try:
        font, bold, big = (ImageFont.truetype("arial.ttf", 16), ImageFont.truetype("arialbd.ttf", 18),
                           ImageFont.truetype("arialbd.ttf", 23))
    except OSError:
        font = bold = big = ImageFont.load_default()
    lines = [x for x in (a.lines or "").split(",") if x]
    routes = json.load(open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8"))["routes"]
    legend = []
    n_platforms = 0
    if not a.no_platforms:   # (OSM's tram platforms under the tracks: what the stops are bound to, tools/city_platforms.py)
        import osm_local
        import platform_match
        for w in osm_local.ways(lambda t: t.get("public_transport") == "platform" or t.get("railway") == "platform",
                                bbox=tuple(float(v) for v in F.bbox([(x0 - a.half, y0 - a.half), (x0 + a.half, y0 + a.half)]))):
            if len(w.get("geometry") or []) < 2 or not platform_match.tram_platform(w.get("tags", {})):
                continue
            xs, ys = F.xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
            pts = [P(float(x), float(y)) for x, y in zip(xs, ys)]
            if len(pts) > 3 and w["geometry"][0] == w["geometry"][-1]:
                d.polygon(pts, fill=PLATFORM + (90,))
            else:
                d.line(pts, fill=PLATFORM + (170,), width=9)
            d.line(pts, fill=(0, 0, 0, 255), width=2)
            n_platforms += 1
    if a.styles:
        from shapely.ops import substring
        g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
        with open(a.styles, encoding="utf-8") as fh:
            st = json.load(fh)
        if st.get("graph") != g.get("build"):
            sys.exit(f"{a.styles} is of graph {st.get('graph')}, the graph is {g.get('build')}")
        wpx = max(3, round(BED * W / (2 * a.half)))
        seen = {}
        for i in range(len(g["edges"]["a"])):
            ln = LineString(track_graph.edge_points(g, i))
            if not ln.intersects(win):
                continue
            secs, at = [], 0.0
            for s0, s1, style, source in sorted(st["styles"][i]):
                if s0 - at > 0.5:
                    secs.append((at, s0, None, "no section"))
                secs.append((s0, s1, style, source))
                at = max(at, s1)
            if ln.length - at > 0.5:
                secs.append((at, ln.length, None, "no section"))
            for s0, s1, style, source in secs:
                part = substring(ln, s0, s1)
                if part.geom_type != "LineString" or not part.intersects(win):
                    continue
                col = STYLE_COLOURS.get(style, (255, 255, 255))
                # (the bed's two edges, and a faint fill: the rails and what they lie in stay seen)
                d.line([P(*c) for c in part.coords], fill=col + (45,), width=wpx)
                for side in (BED / 2, -BED / 2):
                    edge = part.offset_curve(side)
                    for piece in getattr(edge, "geoms", [edge]):
                        if piece.geom_type == "LineString" and len(piece.coords) > 1:
                            d.line([P(*c) for c in piece.coords], fill=col + (255,), width=3)
                for end in (part.coords[0], part.coords[-1]):   # (a section's end: a white dot)
                    q = P(*end)
                    d.ellipse([q[0] - 4, q[1] - 4, q[0] + 4, q[1] + 4], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
                key = (style or "default (panels)", source)
                seen[key] = seen.get(key, 0) + part.intersection(win).length
        y = 70
        for (style, source), m in sorted(seen.items(), key=lambda kv: -kv[1]):
            col = STYLE_COLOURS.get(None if style.startswith("default") else style, (255, 255, 255))
            d.rectangle([12, y, 40, y + 16], fill=col + (255,), outline=(255, 255, 255))
            d.text((48, y - 2), f"{style}, {source}: {m:.0f} m", fill=(0, 0, 0), font=font, stroke_width=3, stroke_fill=(255, 255, 255))
            y += 24
    if not a.no_edges:
        g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
        oneway = json.load(open(os.path.join(ROOT, "data", "city.speeds.json"), encoding="utf-8"))["dir"]
        by_line = {}
        for k, ln in enumerate(lines):   # (the later line drawn over the earlier where they share an edge)
            for r in routes:
                if r["route"] == ln and r.get("status") == "covered":
                    for e in r["edges"]:
                        by_line[e[0]] = LINE_COLOURS[k % len(LINE_COLOURS)]
            legend.append((ln, LINE_COLOURS[k % len(LINE_COLOURS)]))
        labels, k = [], 0
        for i in range(len(g["edges"]["a"])):
            ln = LineString(track_graph.edge_points(g, i))
            if not ln.intersects(win):
                continue
            col = by_line.get(i) or (PALETTE[k % len(PALETTE)] if not lines else (120, 120, 120))
            k += 1
            d.line([P(*c) for c in ln.coords], fill=col + (235,), width=6 if i in by_line else 4)
            dr = oneway[i] or 0
            for f in ((0.3, 0.7) if ln.length > 40 else (0.5,)) if dr else ():
                t = ln.length * f
                p, q = ln.interpolate(t - 2 * dr), ln.interpolate(t + 2 * dr)
                arrow(d, P, (p.x, p.y), (q.x, q.y), col)
            part = ln.intersection(win)
            m = part.interpolate(0.5, normalized=True) if not part.is_empty else ln.interpolate(0.5, normalized=True)
            labels.append((P(m.x, m.y), str(i), col))
        for (px, py), t, col in labels:
            d.text((px + 5, py - 9), t, fill=col, font=bold, stroke_width=3, stroke_fill=(255, 255, 255))
    if a.osm:
        import osm_local
        la0, lo0 = map(float, F.ll(x0 - a.half, y0 - a.half))
        la1, lo1 = map(float, F.ll(x0 + a.half, y0 + a.half))
        ws = osm_local.ways(lambda t: t.get("railway") == "tram",
                            bbox=(min(la0, la1), min(lo0, lo1), max(la0, la1), max(lo0, lo1)))
        shared = defaultdict(int)
        for w in ws:
            for n in set(w["nodes"]):
                shared[n] += 1
        for k, w in enumerate(ws):
            xs, ys = F.xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
            pts = [P(float(x), float(y)) for x, y in zip(xs, ys)]
            col = PALETTE[(k + 3) % len(PALETTE)]
            d.line(pts, fill=col + (200,), width=2)
            for n, p in zip(w["nodes"], pts):
                if shared[n] > 1:
                    d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], outline=(0, 0, 0), width=2)
            m = pts[len(pts) // 2]
            d.text((m[0] + 4, m[1] + 4), f"w{w['id']}" + (f" {w['tags']['maxspeed']}" if w["tags"].get("maxspeed") else ""),
                   fill=col, font=font, stroke_width=3, stroke_fill=(255, 255, 255))
    n_signs = 0
    if not a.no_platforms:   # (the stop signs: the survey's, where it was fetched, and the maintainer's placed ones)
        sp = os.path.join(ROOT, "raw", "dtmpoints", "city.signs.json")
        marks = []
        if os.path.exists(sp):
            with open(sp, encoding="utf-8") as fh:
                raw = json.load(fh)["signs"]
            xs, ys = F.xy([q["lat"] for q in raw], [q["lon"] for q in raw])
            marks += [(float(x), float(y), SIGN) for x, y in zip(xs, ys)]
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as fh:
            marks += [(q["x"], q["y"], PLACED) for q in json.load(fh).get("stopSigns", {}).get("signs", [])]
        for x, y, col in marks:
            q = P(x, y)
            if 0 <= q[0] <= W and 0 <= q[1] <= W:
                d.polygon([(q[0], q[1] - 8), (q[0] + 8, q[1]), (q[0], q[1] + 8), (q[0] - 8, q[1])], fill=col + (255,), outline=(255, 255, 255))
                n_signs += 1
    n_points = 0
    if a.points:   # (where each stop's front stops: the city's stop points, tools/stop_points.py, #967)
        with open(os.path.join(ROOT, "data", "city.platforms.json"), encoding="utf-8") as fh:
            world = json.load(fh)
        with open(os.path.join(ROOT, "data", "city.stops.json"), encoding="utf-8") as fh:
            users = defaultdict(list)
            for s in json.load(fh)["stops"]:
                if s.get("point") is not None:
                    users[s["point"]].append(s["code"] if s["name"] == title else f"{s['name']} {s['code']}")
        src = {"truth": "placed", "dtm": "the survey's sign", "osm": "OSM's stop position", "rule": "the rule's"}
        for k, codes in users.items():
            p = world["points"][k]
            q = P(*p["on"])
            if not (0 <= q[0] <= W and 0 <= q[1] <= W):
                continue
            if p.get("at"):
                d.line([P(*p["at"]), q], fill=(255, 255, 255, 255), width=3)
            for r, col in ((14, (0, 0, 0)), (11, (255, 255, 255))):
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], outline=col + (255,), width=4)
            text = f"{', '.join(sorted(codes))} stop{'s' if len(codes) == 1 else ''} here ({src[p['src']]})"
            tx = q[0] - 20 - d.textlength(text, font=bold) if q[0] > W * 0.62 else q[0] + 20
            d.text((tx, q[1] + 12), text, fill=(0, 0, 0), font=bold, stroke_width=4, stroke_fill=(255, 255, 255))
            n_points += 1
    if not a.no_platforms:
        names = {s["id"]: s["name"] for s in stops}
        uses = platform_uses(routes, names, set(lines))
        seen = {}
        for s in stops:   # (a bus platform is listed with and without its P suffix: one label)
            k = (s["code"], s["lat"], s["lon"])
            if k in seen:
                other[seen[k]["id"]] |= other.get(s["id"], set())
            else:
                seen[k] = s
        for s in seen.values():
            x, y = map(float, F.xy(s["lat"], s["lon"]))
            q = P(x, y)
            if not (0 <= q[0] <= W and 0 <= q[1] <= W):
                continue
            bus = sorted(other.get(s["id"], ()), key=lambda v: (len(v), v))
            text = "; ".join(uses.get(s["id"], [])) or ("bus " + ", ".join(bus[:6]) + (" …" if len(bus) > 6 else "")
                                                         if bus else "")
            if s["name"] != title:
                text = f"{s['name']}: {text}" if text else s["name"]
            d.rectangle([q[0] - 9, q[1] - 9, q[0] + 9, q[1] + 9], fill=(0, 0, 0), outline=(255, 230, 0), width=3)
            lab = s["code"] or "?"
            tw = d.textlength(lab + "  " + text, font=bold)
            tx = q[0] - 14 - tw if q[0] > W * 0.62 else q[0] + 14
            d.text((tx, q[1] - 12), lab, fill=(0, 0, 0), font=big, stroke_width=4, stroke_fill=(255, 230, 0))
            d.text((tx + d.textlength(lab + " ", font=big), q[1] - 9), text, fill=(0, 0, 0), font=bold, stroke_width=4,
                   stroke_fill=(255, 255, 255))
    la, lo = F.ll(x0, y0)
    keys = "; ".join(f"line {ln}" for ln, _ in legend)
    parts = (["the graph's edges numbered, arrows the way trams run" + (f" (coloured: {keys}, their routes' edges)" if keys
                                                                          else "")]
             + (["OSM's ways (w<id> maxspeed), rings where they share a node"] if a.osm else [])
             + (["OSM's tram platforms in yellow, outlined"] if n_platforms else [])
             + (["stop signs as diamonds: the survey's red, the maintainer's placed ones green"] if n_signs else [])
             + (["each stop's point (where its front stops) a white ring, a line to its sign's pole"] if n_points else [])
             + ["the timetable's stops by their letters", "north up", "orthophoto IPR Praha 2026, CC BY 4.0"])
    rows = [""]
    for p in parts:   # (the caption wrapped to the picture's width)
        t = f"{rows[-1]}; {p}" if rows[-1] else p
        if d.textlength(t, font=font) > W - 28 and rows[-1]:
            rows.append(p)
        else:
            rows[-1] = t
    d.rectangle([0, 0, W, 36 + 22 * len(rows)], fill=(255, 255, 255, 220))
    d.text((14, 6), f"{title}  ({x0:.0f}, {y0:.0f})  {float(la):.5f} N {float(lo):.5f} E", fill=(0, 0, 0), font=big)
    for k, row in enumerate(rows):
        d.text((14, 34 + 22 * k), row, fill=(0, 0, 0), font=font)
    top = 46 + 22 * len(rows)   # (the legend below the caption)
    for k, (ln, col) in enumerate(legend):
        d.rectangle([W - 120, top + 4 + 26 * k, W - 96, top + 20 + 26 * k], fill=col)
        d.text((W - 90, top + 26 * k), f"line {ln}", fill=(0, 0, 0), font=bold, stroke_width=3, stroke_fill=(255, 255, 255))
    if out.lower().endswith((".jpg", ".jpeg")):
        im.convert("RGB").save(out, quality=85)
    else:
        im.save(out)
    print("drew", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
