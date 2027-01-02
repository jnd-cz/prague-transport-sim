# SPDX-License-Identifier: AGPL-3.0-or-later
"""The setts of a junction as one area: over its tracks and what lies between them, asphalt that is asphalt left out (#1407).

    python -P -E tools/junction_setts.py                     # the measure: junctions, holes, asphalt stretches by what tells of them
    python -P -E tools/junction_setts.py --list              # and each junction: where, its beds by style, what is filled
    python -P -E tools/junction_setts.py --write             # and assets/track/junctions.json, for the prototype behind ?bed=
    python -P -E tools/junction_setts.py --readings FILE     # the orthophoto's readings from elsewhere than READINGS

The build lays a bed along each track by itself (data/city.beds.json) in that track's own style (data/city.styles.json). In a
junction that leaves road between the tracks, and stretches of asphalt where the orthophoto has setts. Here:

- **Special trackwork** is where two tracks lie nearer than two of a street do: their strips of HALF m each side overlap (a
  switch until the two are clear of each other, a crossing).
- **A junction** is the tracks' stretches with it, PAD m on, and what is between two such stretches of one track within JOIN m:
  from fork to fork. Stretches that touch are one junction.
- **Its asphalt** stays asphalt where the maintainer answered so (ANSWERS), and where the orthophoto reads as asphalt. It becomes
  setts where the orthophoto reads as setts (tools/style_reading.py, #1114). A stretch nobody could read goes with the rest of its
  junction only where hardly any asphalt was read there (setts by MOST to 1, over FEW m at least); else it stays as the build has it.
- **It is a junction of setts** where they are more than SHARE of its paved beds then. Any other is left as the build has it.
- **Its area** is its beds of setts, the gaps between them (closed over WEDGE m from each side: 4 m between two beds side by side,
  about 1 m where two run apart at 45 degrees) and the holes that a disc of HOLE m does not enter (a larger one keeps its own surface). Only a street's surface is taken (STREET): never an island, a platform, a
  pavement or grass, by the survey (data/city.dtm.json). Beds of grass, ballast and panels are no part of it.

A reading is no fact. The build lays only the surest of setts, grass and ballast itself (`photo` in the styles, tools/style_reading.py `settled`), and those are
no answer here (ANSWERS). An answer on a card of #1114 becomes a fact in the styles, and then counts here as one.
The build lays the areas by this rule, with the same readings (tools/track_frame.py); the page reads the file only where a tile is without them.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely
from shapely.ops import substring

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
import edge_beds  # noqa: E402
import track_beds  # noqa: E402
import track_graph  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/track/junctions.json"
READINGS = ROOT / "reports/review/track-style-readings.json"
HALF = 1.3     # m: a street's two tracks are 3.0 m apart and more, so their strips keep clear
PAD = 2.0      # m: the setts begin before the switch's tip
JOIN = 40.0    # m
LEAST = 0.3    # m2: an overlap smaller is two edges end to end
SHARE = 0.5
ANSWERS = ("user", "surface", "review", "piece")   # the sections of data/city.styles.json that are the maintainer's
MOST, FEW = 10.0, 4.0  # setts read to asphalt read (at Chotkovy sady 4 to 1, and the road over the tracks is asphalt); m
BESIDE, ALONG = 2.4, 0.95   # m from a read strip's line, cosine to it: another track of the same street is not it
WEDGE, HOLE = 2.0, 4.5   # m
STREET = ("road", "tram", "paved", "parking", "cycle", "median")
FORMAT = 1
ATTRIBUTION = "Orthophoto, Streets, Tracks (DTM Praha): datový podklad © IPR Praha (CC BY 4.0). Map data: © OpenStreetMap contributors (ODbL)."


def special(lines):
    """[[(from, to), ...] m along each line where another lies nearer than a street's second track]."""
    strips = [shapely.buffer(q, HALF, cap_style="flat") for q in lines]
    tree, out = shapely.STRtree(strips), [[] for _ in lines]
    for i, j in zip(*tree.query(strips, predicate="intersects")):
        if i >= j:
            continue
        for q in shapely.get_parts(strips[i].intersection(strips[j])):
            if q.area < LEAST:
                continue
            for k in (i, j):
                s = shapely.line_locate_point(lines[k], shapely.points(shapely.get_coordinates(q)))
                out[k].append((float(s.min()), float(s.max())))
    return out


def stretches(parts, length):
    """The special stretches of one track with PAD and joined over JOIN: [(from, to), ...]."""
    out = []
    for a, b in sorted(parts):
        a, b = max(0.0, a - PAD), min(length, b + PAD)
        if out and a - out[-1][1] <= JOIN:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(q) for q in out]


def closing(area, r):
    return area.buffer(r, join_style="mitre", mitre_limit=2).buffer(-r, join_style="mitre", mitre_limit=2)


def fill(beds, street, every=None):
    """(The junction's area, what of it no bed covers): the beds of setts, the gaps between them and the holes, on the street only and
    not on another bed (every: all the junction's)."""
    a = shapely.union_all([beds, closing(beds, WEDGE)])
    holes = [h for q in shapely.get_parts(a) if q.geom_type == "Polygon" for h in map(shapely.Polygon, q.interiors) if h.buffer(-HOLE).is_empty]
    more = shapely.union_all([a, *holes]).difference(beds if every is None else beds.union(every))
    more = shapely.union_all([q for q in shapely.get_parts(more.intersection(street)) if q.geom_type == "Polygon" and q.area > 0.02])
    return shapely.union_all([beds, more]), more


def bed_of(track, bed, a, b):
    """The outline of a track's bed from a to b m."""
    line, n = shapely.LineString(track["p"]), len(bed["l"])
    step = line.length / max(1, n - 1)
    i, j = int(np.floor(a / step)), int(np.ceil(b / step))
    o = track_beds.outline(track, bed, keep=[i <= k <= j for k in range(n)])
    return o if a < 0.01 and b > line.length - 0.01 else o.intersection(substring(line, a, b).buffer(track_beds.MAX + 0.2, cap_style="flat"))


def reader(readings):
    """seen(line, m along it): "setts", "embedded" or None: what the orthophoto's reading has on that track there."""
    strips = [(shapely.LineString(r["line"]), r["runs"]) for r in readings["strips"]]
    tree = shapely.STRtree([q for q, _ in strips])

    def way(line, s):
        a, b = line.interpolate(max(0.0, s - 1)), line.interpolate(min(line.length, s + 1))
        return math.atan2(b.y - a.y, b.x - a.x)

    def seen(line, s):
        at, best, style = line.interpolate(s), BESIDE, None
        for i in tree.query(at.buffer(BESIDE)):
            q, runs = strips[i]
            d, m = q.distance(at), q.project(at)
            if d < best and abs(math.cos(way(line, s) - way(q, m))) >= ALONG:
                run = next((r[2] for r in runs if r[0] <= m <= r[1]), None)
                if run in ("setts", "embedded"):
                    best, style = d, run
        return style
    return seen


def kept_readings(path=READINGS):
    """(seen as `reader` has it, the file's hash) of the kept readings, which are committed: without them the setts would lie elsewhere,
    so a build that lacks the file stops."""
    raw = Path(path).read_bytes()
    return reader(json.loads(raw)), hashlib.sha256(raw).hexdigest()[:8]


def pieces(line, a, b, seen):
    """A stretch of asphalt by its reading: [(from, to, "setts" | "embedded" | None), ...], to a metre."""
    n = max(1, round(b - a))
    out = []
    for k in range(n):
        style = seen(line, a + (b - a) * (k + 0.5) / n)
        if out and out[-1][2] == style:
            out[-1][1] = a + (b - a) * (k + 1) / n
        else:
            out.append([a + (b - a) * k / n, a + (b - a) * (k + 1) / n, style])
    return [tuple(q) for q in out]


def judged(asphalt):
    """[(edge, from, to, turned to setts, why), ...] of a junction's asphalt [(edge, from, to, read as, answered), ...]."""
    read = {st: sum(b - a for _, a, b, q, answered in asphalt if q == st and not answered) for st in ("setts", "embedded")}
    rest = read["setts"] >= FEW and read["setts"] >= MOST * read["embedded"]
    return [(e, a, b, False, "answered") if answered else (e, a, b, True, "read as setts") if q == "setts" else
            (e, a, b, False, "read as asphalt") if q == "embedded" else (e, a, b, rest, "not read, the rest setts" if rest else "not read")
            for e, a, b, q, answered in asphalt]


def junctions(tracks, beds, styles, street, seen=lambda line, s: None):
    """[{area, fill, tracks: [(edge, from, to)], m2: {style: m2 of its beds as built}, asphalt: [(edge, from, to, turned, why)],
    setts: whether it is a junction of setts}, ...]"""
    lines = [shapely.LineString(t["p"]) for t in tracks]
    parts = []
    for e, sp in enumerate(special(lines)):
        if beds[e]:
            parts += [(e, a, b, bed_of(tracks[e], beds[e], a, b)) for a, b in stretches(sp, lines[e].length)]
    whole = shapely.get_parts(shapely.union_all([p[3].buffer(0.3) for p in parts]))
    tree, groups = shapely.STRtree(whole), {}
    for p in parts:
        if not p[3].is_empty:
            groups.setdefault(int(tree.nearest(p[3])), []).append(p)
    out = []
    for g in groups.values():
        m2, setts, asphalt = {}, [], []
        for e, a, b, _ in g:
            for r in styles[e]:
                u, v = max(a, r[0]), min(b, r[1])
                if v - u <= 0.05:
                    continue
                q = bed_of(tracks[e], beds[e], u, v)
                m2[r[2]] = m2.get(r[2], 0.0) + q.area
                if r[2] == "setts":
                    setts.append(q)
                elif r[2] == "embedded":
                    asphalt += [(e, *q, r[3] in ANSWERS) for q in pieces(lines[e], u, v, seen)]
        asphalt = judged(asphalt) if setts else []
        bed = lambda q: bed_of(tracks[q[0]], beds[q[0]], q[1], q[2])  # noqa: E731
        kept = [bed(q) for q in asphalt if not q[3]]
        setts += [bed(q) for q in asphalt if q[3]]
        own, rest = sum(q.area for q in setts), sum(q.area for q in kept)
        is_setts = own > 0 and own > SHARE * (own + rest)
        area = more = None
        if is_setts:
            # (where a track of setts crosses one of asphalt the setts go through, but not over an answer or a reading)
            sure = shapely.union_all([bed(q) for q in asphalt if q[4] in ("answered", "read as asphalt")])
            every = shapely.union_all([p[3] for p in g])
            area, more = fill(shapely.union_all(setts).difference(sure), street(g), every)
        out.append({"area": area, "fill": more, "tracks": [p[:3] for p in g], "m2": m2, "asphalt": asphalt, "setts": is_setts})
    return out


def streets(dtm):
    """street(parts of a junction): the survey's street round them, as one area."""
    polys = []
    for a in dtm["areas"]:
        if a.get("l") or a["c"] not in STREET or len(a["r"]) < 3:
            continue
        q = shapely.Polygon([v[:2] for v in a["r"]], [[v[:2] for v in h] for h in a.get("h", []) if len(h) > 2])
        polys.append(q if q.is_valid else q.buffer(0))
    tree = shapely.STRtree(polys)

    def of(parts):
        box = shapely.box(*shapely.total_bounds([p[3] for p in parts]))
        return shapely.union_all([polys[i].intersection(box) for i in tree.query(box, predicate="intersects")])
    return of


def areas_of(found):
    """The junctions of setts as polygons, one part after another."""
    return [q for j in found if j["setts"] for q in shapely.get_parts(j["area"].simplify(0.03)) if q.geom_type == "Polygon" and q.area > 1]


def write(found, graph, path=OUT, readings=None):
    rings = lambda q: [[round(float(v), 2) for xy in r.coords[:-1] for v in xy] for r in (q.exterior, *q.interiors)]  # noqa: E731
    areas = [rings(q) for q in areas_of(found)]
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"format": FORMAT, "graph": graph, "readings": readings, "attribution": ATTRIBUTION, "areas": areas}, f, separators=(",", ":"), ensure_ascii=False)
    return len(areas)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help=f"write {OUT.relative_to(ROOT)}")
    ap.add_argument("--list", action="store_true", help="each junction: where, its beds by style, what is filled")
    ap.add_argument("--readings", type=Path, default=READINGS, help="the orthophoto's readings (tools/style_reading.py --keep)")
    a = ap.parse_args()
    read = lambda n: json.loads((ROOT / "data" / f"city.{n}.json").read_text(encoding="utf-8"))  # noqa: E731
    graph, styles = read("graph"), read("styles")["styles"]
    seen, sha = kept_readings(a.readings) if a.readings.exists() else (lambda line, s: None, None)
    if sha is None:
        print(f"no readings at {a.readings}: every stretch of asphalt stays")
    found = junctions(edge_beds.as_tracks(graph, styles)["tracks"], read("beds")["bed"], styles, streets(read("dtm")), seen)
    setts, some = [j for j in found if j["setts"]], [j for j in found if j["m2"].get("setts", 0) > 0]
    print(f"{len(found)} junctions, {len(some)} with setts, {len(setts)} of setts; {sum(j['fill'].area for j in setts):.0f} m2 of road between "
          f"their beds in {sum(len(shapely.get_parts(j['fill'])) for j in setts)} pieces")
    why = {}
    for j in some:
        for _, u, v, turned, w in j["asphalt"]:
            key = w if j["setts"] or not turned else "in a junction mostly asphalt"
            why[key] = why.get(key, 0.0) + v - u
    print("asphalt in the junctions with setts, m: " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(why.items(), key=lambda q: -q[1])))
    if a.list:
        stops = read("stops")["stops"]
        for j in sorted(some, key=lambda j: -j["m2"]["setts"]):
            x, y = (j["area"] or shapely.MultiPoint([track_graph.edge_points(graph, q[0])[0] for q in j["tracks"]])).centroid.coords[0]
            by = {}
            for _, u, v, _, w in j["asphalt"]:
                by[w] = by.get(w, 0.0) + v - u
            print(json.dumps({"at": [round(x), round(y)], "stop": min(stops, key=lambda s: (s["q"][0] - x) ** 2 + (s["q"][1] - y) ** 2)["name"],
                              "m2": {k: round(v) for k, v in j["m2"].items()}, "setts": bool(j["setts"]), "fill": round(j["fill"].area) if j["setts"] else 0,
                              "asphalt": {k: round(v) for k, v in by.items()}}, ensure_ascii=False))
    if a.write:
        print(f"{write(found, graph['build'], readings=sha)} areas, {OUT.stat().st_size} bytes")
    return found


if __name__ == "__main__":
    main()
