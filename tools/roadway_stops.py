# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops where one gets off onto the carriageway (#894), held against OSM: which of them, and which of the others, to look at.

    python -P -E tools/roadway_stops.py            # the list, then the stops where it and OSM disagree
    python -P -E tools/roadway_stops.py --check    # exit 1 where they disagree at a stop no fact settles

The list is tools/announcements.py `roadway`: the Vienna-type stops of data/city.placement.json, which the survey's ground
beside the track decides, with the facts of data/truth.json `stopPlatforms` over it. The survey is years old at some
stops, so it is compared with what OSM has beside the track along the stop: the nearest road or cycleway that runs
along it, m right of the track. Where one gets off onto a lane, that lane's line lies within LANE m; past a platform the road's
line lies FAR m out or more. A stop is asked about where the list has it and the road lies past a platform, or the survey
found no kerb behind the lane (placement's 6.0 m stand-in); and where the list has it not and a lane's line lies beside
the track. Most street tracks share their lane with the cars and have no line of their own there: no evidence either way.
An answer is a fact (`kind` "street", "platform" or "ground"), read on the orthophoto: tools/place_picture.py --at=x,y.
Measured on snapshot 2026-12-14a: 13 of 634 stops asked about, 9 of them the survey's errors (7 platforms, 2 lanes).
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = 3.8    # m: a lane's line this near the track is the one beside it (measured 2.1-3.7 m at the stops with one)
FAR = 5.0     # m: a road's line from here out lies past a platform (measured 5.6-7.4 m at the five it told)
REACH = 9.0   # m right of the track looked over
STEP = 3.0    # m between the cross sections along a stop
ALONG = 0.8   # the cosine from which a way runs along the track
SHARE = 0.4   # of the cross sections a way is met in to count
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
         "busway", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "cycleway"}
NO_KERB = 6.0  # m: tools/placement.py vienna's offset where it met no kerb


def beside(route, s, length, tree, lines):
    """The median offset of the nearest way along the last `length` m before `s`, m right of the track, or None."""
    import shapely
    found, n, k = [], 0, STEP
    while k < length and s - k > 1:
        n += 1
        x, y, hx, hy = route.at(s - k)
        ray = shapely.LineString([(x + hy, y - hx), (x + hy * REACH, y - hx * REACH)])
        near = None
        for i in tree.query(ray, predicate="intersects"):
            for q in shapely.get_parts(ray.intersection(lines[int(i)])):
                if q.geom_type != "Point":
                    continue
                m = lines[int(i)].project(q)
                a, b = (lines[int(i)].interpolate(max(0.0, m + d)) for d in (-1, 1))
                run = math.hypot(b.x - a.x, b.y - a.y)
                off = math.hypot(q.x - x, q.y - y)
                if run and abs((b.x - a.x) * hx + (b.y - a.y) * hy) / run >= ALONG and (near is None or off < near):
                    near = off
        if near is not None:
            found.append(near)
        k += STEP
    return sorted(found)[len(found) // 2] if n and len(found) >= SHARE * n else None


def ask(listed, kerb, road):
    """Why a stop is to be looked at, or None (the docstring's rule)."""
    if listed:
        if road is not None and road >= FAR:
            return f"listed, but the road lies {road:.1f} m out, past a platform"
        if kerb == NO_KERB and (road is None or road > LANE):
            return "listed, but the survey found no kerb behind the lane"
    elif road is not None and road < LANE:
        return f"not listed, but a lane lies {road:.1f} m out, beside the track"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 where a stop no fact settles is asked about")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import shapely
    import osm_local
    import track_paths
    from announcements import roadway
    from geo import Frame

    def rd(name):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as fh:
            return json.load(fh)
    placement, facts = rd("city.placement.json"), rd("truth.json")["stopPlatforms"]["stops"]
    code = {s["id"]: s["code"] for s in rd("city.stops.json")["stops"]}
    said, listed = {f["id"]: f["kind"] for f in facts}, roadway(placement, facts)
    frame, lines = Frame(), []
    for w in osm_local.ways(lambda t: t.get("highway") in ROADS and not t.get("tunnel") and t.get("layer", "0") == "0"):
        pts = w.get("geometry") or []
        if len(pts) > 1:
            xs, ys = frame.xy([p["lat"] for p in pts], [p["lon"] for p in pts])
            lines.append(shapely.LineString(list(zip(map(float, xs), map(float, ys)))))
    tree = shapely.STRtree(lines)
    tracks = track_paths.Tracks(rd("city.graph.json"), rd("city.speeds.json")["dir"])
    print(f"{len(listed)} of {len(placement['stops'])} stops let one off onto the carriageway:")
    print("  " + ", ".join(sorted(f"{s['name']} {code[s['id']]}" for s in placement["stops"] if s["id"] in listed)))
    asked = []
    for s in placement["stops"]:
        e, m = s["point"]
        route, q = tracks.path(e)[0], tracks.lines[e].interpolate(m)
        at = shapely.LineString([route.at(x)[:2] for x in range(int(route.length) + 1)]).project(q)
        p0 = s.get("p0")
        length = min(80.0, max(15.0, abs(p0[1] - m))) if p0 and p0[0] == e else 35.0
        was = s.get("vienna")
        why = ask(was is not None, was, beside(route, at, length, tree, lines))
        if why:
            asked.append(s["id"])
            print(f"  {s['name']} {code[s['id']]} ({s['id']}) at {q.x:.0f},{q.y:.0f}: {why}"
                  + (f"; settled: {said[s['id']]}" if s["id"] in said else "; TO LOOK AT"))
    left = [i for i in asked if i not in said]
    print(f"{len(asked)} stops where the survey and OSM disagree, {len(left)} no fact settles")
    return 1 if a.check and left else 0


if __name__ == "__main__":
    sys.exit(main())
