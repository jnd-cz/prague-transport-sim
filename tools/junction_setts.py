# SPDX-License-Identifier: AGPL-3.0-or-later
"""The setts of a junction as one area: from fork to fork over all its tracks, and what lies between them (#1407).

    python -P -E tools/junction_setts.py                     # the measure: junctions, holes, legs of another style
    python -P -E tools/junction_setts.py --write             # and assets/track/junctions.json, for the prototype behind ?bed=

The build lays a bed along each track by itself (data/city.beds.json) in that track's own style (data/city.styles.json). In a
junction that leaves road between the tracks and legs of another style, where the orthophoto has one field of setts. Here:

- **Special trackwork** is where two tracks lie nearer than two of a street do: their strips of HALF m each side overlap (a
  switch until the two are clear of each other, a crossing).
- **A junction** is the tracks' stretches with it, PAD m on, and what is between two such stretches of one track within JOIN m:
  from fork to fork. Stretches that touch are one junction.
- **It is setts** where SHARE of its beds are.
- **Its area** is its beds, the gaps between them that a disc of WEDGE m radius does not enter, and the holes that one of HOLE m
  does not (a larger one keeps its own surface). Only a street's surface is taken (STREET): never an island, a platform, a
  pavement or grass, by the survey (data/city.dtm.json).

The rule is meant for the build (tools/track_styles.py for the styles, tools/ground_partition.py for the areas); until then the
page reads the file.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import shapely
from shapely.ops import substring

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
import edge_beds  # noqa: E402
import track_beds  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/track/junctions.json"
HALF = 1.3     # m: a street's two tracks are 3.0 m apart and more, so their strips keep clear
PAD = 2.0      # m: the setts begin before the switch's tip
JOIN = 40.0    # m
LEAST = 0.3    # m2: an overlap smaller is two edges end to end
SHARE = 0.35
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


def fill(beds, street):
    """(The junction's area, what of it no bed covers): the beds, the gaps between them and the holes, on the street only."""
    a = shapely.union_all([beds, closing(beds, WEDGE)])
    holes = [h for q in shapely.get_parts(a) if q.geom_type == "Polygon" for h in map(shapely.Polygon, q.interiors) if h.buffer(-HOLE).is_empty]
    more = shapely.union_all([a, *holes]).difference(beds)
    more = shapely.union_all([q for q in shapely.get_parts(more.intersection(street)) if q.geom_type == "Polygon" and q.area > 0.02])
    return shapely.union_all([beds, more]), more


def bed_of(track, bed, a, b):
    """The outline of a track's bed from a to b m."""
    line, n = shapely.LineString(track["p"]), len(bed["l"])
    step = line.length / max(1, n - 1)
    i, j = int(np.floor(a / step)), int(np.ceil(b / step))
    o = track_beds.outline(track, bed, keep=[i <= k <= j for k in range(n)])
    return o if a < 0.01 and b > line.length - 0.01 else o.intersection(substring(line, a, b).buffer(track_beds.MAX + 0.2, cap_style="flat"))


def junctions(tracks, beds, styles, street):
    """[{area, fill, tracks: [(edge, from, to)], m2: {style: m2 of its beds}, setts: whether it is}, ...]"""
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
        m2 = {}
        for e, a, b, _ in g:
            for r in styles[e]:
                u, v = max(a, r[0]), min(b, r[1])
                if v - u > 0.05:
                    m2[r[2]] = m2.get(r[2], 0.0) + bed_of(tracks[e], beds[e], u, v).area
        setts = m2.get("setts", 0) > SHARE * sum(m2.values())
        area, more = fill(shapely.union_all([p[3] for p in g]), street(g)) if setts else (None, None)
        out.append({"area": area, "fill": more, "tracks": [p[:3] for p in g], "m2": m2, "setts": setts})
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


def write(found, graph, path=OUT):
    rings = lambda q: [[round(float(v), 2) for xy in r.coords[:-1] for v in xy] for r in (q.exterior, *q.interiors)]  # noqa: E731
    areas = [rings(q) for j in found if j["setts"] for q in shapely.get_parts(j["area"].simplify(0.03)) if q.geom_type == "Polygon" and q.area > 1]
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"format": FORMAT, "graph": graph, "attribution": ATTRIBUTION, "areas": areas}, f, separators=(",", ":"), ensure_ascii=False)
    return len(areas)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help=f"write {OUT.relative_to(ROOT)}")
    ap.add_argument("--list", action="store_true", help="each junction: where, its beds by style, what is filled")
    a = ap.parse_args()
    read = lambda n: json.loads((ROOT / "data" / f"city.{n}.json").read_text(encoding="utf-8"))  # noqa: E731
    graph, styles = read("graph"), read("styles")["styles"]
    found = junctions(edge_beds.as_tracks(graph, styles)["tracks"], read("beds")["bed"], styles, streets(read("dtm")))
    setts = [j for j in found if j["setts"]]
    other = [j for j in setts if sum(j["m2"].values()) - j["m2"]["setts"] > 1]
    print(f"{len(found)} junctions, {len(setts)} of setts; {sum(j['fill'].area for j in setts):.0f} m2 between their beds in "
          f"{sum(len(shapely.get_parts(j['fill'])) for j in setts)} pieces; {len(other)} with {sum(sum(j['m2'].values()) - j['m2']['setts'] for j in other):.0f} m2 "
          f"of another style in them; {sum(1 for j in found if not j['setts'] and j['m2'].get('setts', 0) > 1)} with some setts are left as they are")
    if a.list:
        for j in sorted(found, key=lambda j: -j["m2"].get("setts", 0)):
            x, y = shapely.union_all([shapely.Point(0, 0)] if j["area"] is None else [j["area"]]).centroid.coords[0]
            print(json.dumps({"at": [round(x), round(y)], "edges": sorted({e for e, *_ in j["tracks"]})[:3], "m2": {k: round(v) for k, v in j["m2"].items()},
                              "setts": j["setts"], "fill": round(j["fill"].area) if j["setts"] else 0}))
    if a.write:
        print(f"{write(found, graph['build'])} areas, {OUT.stat().st_size} bytes")
    return found


if __name__ == "__main__":
    main()
