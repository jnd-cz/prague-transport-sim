# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tram platforms, and the timetable's stops bound to them (#715 step 4;
docs/decisions/2026-12-01-world-and-service.md, decisions 5-7).

    python -P -E tools/city_platforms.py           # data/city.platforms.json and data/city.stops.json
    python -P -E tools/city_platforms.py --check   # against each built line's `platforms`, nothing written
    python -P -E tools/city_platforms.py --flags   # the stops with no platform and the names that differ, nothing written

**The world** (`data/city.platforms.json`), built without a timetable: OSM's tram platform ways (`tram_platform`,
tools/platform_match.py) with a point within SIDE m of a track of the city's graph, each with what OSM says of it
({p, area, w, shelter, name, way}) and the track it lies beside: the graph's edge (`edge`, this build's number), its
side of the way trams run there (`side`: -1 right, the doors' side; 1 left) and whether that way is known (`known`).
The track is measured as tools/track_paths.py continues an edge, not along a route. Of the tracks a platform lies
within SIDE of, one whose doors' side it is on comes first (an island between two tracks is the platform of the
track it is right of), then the nearest.

**The service** (`data/city.stops.json`): the pinned timetable's tram stops (`tram_lines`) within STOP_NEAR m of a
track, each bound to the platform it stands on by a line's rules (`match`: the nearest pairs first, the stop on the
platform's side of its track, up to AHEAD m past the end OSM drew). `platform` is the platform's index in this
build's city.platforms.json, or null: a stop with no platform, flagged for review. `twin` and `unused` list the
platforms left without a stop: another OSM way of one that has it, or one no tram stops at in this timetable.

`joined` gives a line's records from the two ({p, area, w, shelter, name, code, stop, lines, id, twin, unused, fb},
a stop without a platform as its point): what tools/dtm.py --city names the shelters' stops by, and what `--check`
compares with each line's `platforms`.

**The stop points** (tools/stop_points.py): the world's file lists them (`points`: where a tram's front stops, from
the maintainer's placed signs, the survey's, OSM's stop positions and a rule) and each platform those along it; the
service's file gives each stop its point (`point`, with `ref` and `far`).

**The maintainer's word** (data/truth.json, from tools/city_stops_review.py's review, #967): a platform OSM lacks
(`cityPlatforms`) is a platform of the world beside OSM's (`given`: the stop it was asked for; `type`), so a stop binds
to it as to OSM's; a stop whose timetable point is wrong (`stopPlaces`, `misplaced`) is bound at its place, the
timetable's point kept as `feed`. Each says where it may no longer be needed: OSM drew the platform since, or the
timetable moved the stop.
"""
import argparse
import glob
import json
import math
import os
import re
import sys
import unicodedata

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import platform_match as pm  # noqa: E402
import sources  # noqa: E402
import track_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.platforms.json")
STOPS = os.path.join(ROOT, "data", "city.stops.json")
FORMAT = 2
STOP_NEAR = 10.0   # m: a PID tram stop this near a track is on it (tools/platforms.py)
OWN_TRACK = 0.5    # m: a platform's track is a stop's own when the stop is no farther from it than from its nearest
REAR = 5.0         # m before a platform's rear end that a stop sharing it may stand (tools/stop_points.py BACK)
BOTH_NEAR = 3.0    # m: a place of data/truth.json `platformsBothWays` this near a platform names it
# (what tools/platforms.py writes of a platform; tools/placement.py adds where a line draws it: path, side, s0, s1 ...)
FIELDS = ("p", "area", "w", "shelter", "name", "code", "stop", "lines", "id", "twin", "unused", "gtfs", "fb")
# a platform's fields in the world's file (`given`, `type`: one the maintainer gave, data/truth.json cityPlatforms)
WORLD = ("p", "area", "w", "shelter", "name", "way", "edge", "side", "known", "points", "given", "type")
CAR = 15.2         # m: a T3 over its couplers (src/tram.js), what a platform given by its cars is long a car
POLE_OFF = 2.5     # m right of its track: a platform given by its front and cars (the median of the survey's 700 sign
                   # poles beside the city's tracks, 1.5-6.6 m, 2026-12-02)
GIVEN_NEAR = 4.0   # m: an OSM platform this near both ends of a given one is that platform (the fact may go)
FEED_MOVED = 1.0   # m: a stopPlaces fact whose timetable point the timetable has moved since is said


def is_platform(t):
    return t.get("public_transport") == "platform" or t.get("railway") == "platform"


def osm_platforms(ways, xy, tracks, side=pm.SIDE):
    """OSM's tram platforms with a point within `side` of `tracks` (lines): {p, area, w, shelter, name, way}, as
    tools/platforms.py reads a line's."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if "geometry" not in e or len(e["geometry"]) < 2 or not pm.tram_platform(t):
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [[round(float(a), 2), round(float(b), 2)] for a, b in zip(x, y)]
        near = tree.query(shapely.points(pts), predicate="dwithin", distance=side)
        if not len(near[0]):
            continue
        area = int(pts[0] == pts[-1] and len(pts) > 3)
        try:
            w = float(str(t.get("width", "")).replace(",", ".").split()[0])
        except (ValueError, IndexError):
            w = 0
        out.append({"p": pts[:-1] if area else pts, "area": area, "w": w, "shelter": int(t.get("shelter") == "yes"),
                    "name": t.get("name", ""), "way": e.get("id")})
    return out


TIE = 0.05   # m: paths this near the nearest one in a platform's mean distance tie (world)


class Beside:
    """The tracks a platform or a stop can lie beside, as tools/platform_match.py takes its paths: called with points,
    it gives the paths of the edges within SIDE of them; of those whose way is known and whose doors' side the points
    are on, when there are any, else all of them."""

    def __init__(self, tracks):
        self.T = tracks
        self.edge = {}   # id(Route) -> (edge, known)

    def __call__(self, pts):
        cands = []
        for e in self.T.near(pts, pm.SIDE + 0.5):
            rt, known = self.T.path(e)
            self.edge[id(rt)] = (e, known)
            cands.append((rt, known))
        doors = [rt for rt, known in cands if known and (b := pm.beside(pts, rt)) and b[0] < 0]
        return doors or [rt for rt, _ in cands]

    def own(self, rt, pts):
        """The points' mean distance to the line of the path's own edge."""
        import shapely
        line = self.T.lines[self.edge[id(rt)][0]]
        return sum(line.distance(shapely.Point(x, y)) for x, y in pts) / len(pts)


def world(platforms, beside):
    """Each of OSM's platforms with the track it lies beside: `edge`, `side`, `known` (none of them off every track's
    path: a platform within SIDE of a track at one point only)."""
    for p in platforms:
        pts = [q[:2] for q in p["p"]]
        # (the nearest path, as tools/platform_match.py nearest_path; a track's path runs on past its edge's ends, so
        # two edges that meet at a node tie where a platform lies beside one of them: of those within TIE m of the
        # nearest, the edge whose own line the points lie nearest. The maintainer's platform at Ústřední dílny DP G,
        # beside edge 2390 from its first metre, went to the edge before it, and its stop point to that edge's end,
        # 37 m before the front the maintainer gave; Lihovar D the same, #967's answers)
        cands = [(rt, b) for rt in beside(pts) if (b := pm.beside(pts, rt))]
        best = min((b[3] for _, b in cands), default=None)
        on = min(((rt, b) for rt, b in cands if b[3] <= best + TIE), key=lambda t: beside.own(t[0], pts), default=None)
        if on:
            rt, b = on
            p["edge"], p["known"] = beside.edge[id(rt)][0], int(beside.edge[id(rt)][1])
            p["side"] = b[0]
    return platforms


def given_platforms(facts, T):
    """The platforms the maintainer gave (data/truth.json `cityPlatforms`), as OSM's are read, with `given` (the stop's
    ID they were asked for) and `type` ("platform", "street"): by their two ends (`ends`), or by the front end on the
    track and `cars` T3s back from it the way trams run there, POLE_OFF m right of the track. A front by no track is
    said."""
    import stop_points
    out = []
    for f in facts:
        if f.get("ends"):
            p = [[round(float(a), 2), round(float(b), 2)] for a, b in f["ends"]]
        else:
            hit = stop_points.on_track(T, *f["front"], stop_points.TRUTH_SIDE)
            if not hit:
                print(f"  ! data/truth.json cityPlatforms: {f.get('stop')} {f.get('code', '')}: its front {f['front']} lies by no track")
                continue
            e, s, _, _ = hit
            rt, L = T.path(e)[0], f["cars"] * CAR
            n = max(1, math.ceil(L / 5.0))   # (a point every 5 m or less: the track may curve)
            p = []
            for k in range(n + 1):
                qx, qy, hx, hy = rt.at(max(0.0, s - L + k * L / n))
                p.append([round(qx + hy * POLE_OFF, 2), round(qy - hx * POLE_OFF, 2)])
        out.append({"p": p, "area": 0, "w": 0, "shelter": 0, "name": f.get("stop", ""), "way": None,
                    "given": f["id"], "type": f.get("type", "platform")})
    return out


def given_drawn(given, osm, near=GIVEN_NEAR):
    """[(the given platform, OSM's way)] where OSM draws a platform within `near` m of both its ends now: the fact may go
    (a fact over a source states whether it is still needed, DATA.md)."""
    out = []
    for g in given:
        ends = (g["p"][0], g["p"][-1])
        w = next((o["way"] for o in osm if all(pm.dist(q, o["p"], o.get("area")) <= near for q in ends)), None)
        if w is not None:
            out.append((g, w))
    return out


def placed_stops(stops, facts, moved=FEED_MOVED):
    """The timetable's stops with the maintainer's word on them (data/truth.json `stopPlaces`, by the stop's ID): one
    `misplaced` takes its place `at` as its point (`q`), the timetable's kept as `feed`. A fact whose stop the timetable
    has no more, or whose point it moved over `moved` m since (`feed` as recorded), is said."""
    by = {f["id"]: f for f in facts}
    for s in stops:
        f = by.pop(s["id"], None)
        if f is None:
            continue
        if f.get("feed") and math.dist(f["feed"], s["q"]) > moved:
            print(f"  ! data/truth.json stopPlaces: {s['name']} {s['code']} ({s['id']}): the timetable's point moved "
                  f"{math.dist(f['feed'], s['q']):.1f} m since the fact: look again")
        if f.get("kind") == "misplaced" and f.get("at"):
            s["feed"], s["q"] = s["q"], [round(float(v), 2) for v in f["at"]]
    for f in by.values():
        print(f"  ! data/truth.json stopPlaces: {f.get('stop')} {f.get('code', '')} ({f['id']}) is not a tram stop of the timetable")
    return stops


def gtfs_stops(rd, active, xy, tracks, near=STOP_NEAR):
    """PID's tram platforms within `near` of a track (`tracks`: lines): [{id, name, code, q, lines}]."""
    lines_of = pm.tram_lines(rd, active)
    tree = shapely.STRtree(tracks)
    out = []
    for r in rd("stops.txt"):
        if r["stop_id"] not in lines_of:
            continue
        x, y = xy(float(r["stop_lat"]), float(r["stop_lon"]))
        q = [round(float(x), 2), round(float(y), 2)]
        if len(tree.query(shapely.Point(q), predicate="dwithin", distance=near)):
            out.append({"id": r["stop_id"], "name": r["stop_name"], "code": r["platform_code"], "q": q,
                        "lines": sorted(lines_of[r["stop_id"]], key=lambda v: (len(v), v))})
    return out


def bind(platforms, stops, beside):
    """The timetable's stops on the world's platforms: (stops with `platform`: the index or None; the platforms left
    without one that are another way of one with it, `twin`; those no tram stops at, `unused`).
    First a line's rule, one stop a platform (`match`). Then each stop left over takes the platform of its own track
    (the track nearest the stop, to OWN_TRACK) that it stands along, on its side first:
    - `shares`: the platform has its stop already. A terminus has its arrival and departure stops along one platform
      (Královka H and G on the inner loop track; the maintainer, #962, 2026-12-01).
    - `across`: the stop stands on the other side of that track. A loop's second track lets its passengers off onto
      the track's surface beside the common platform (Olšanské hřbitovy; the maintainer, #962, 2026-12-01).
    The other direction's platform is never taken so: its track is not the stop's."""
    on = pm.match(platforms, stops, beside)
    paths = [pm.nearest_path([q[:2] for q in p["p"]], beside) for p in platforms]
    at = {i: j for j, i in on.items()}
    how = {}
    for i, st in enumerate(stops):
        if i in at:
            continue
        own = beside.T.near([st["q"]], STOP_NEAR)
        if not own:
            continue
        d_own = min(beside.T.lines[e].distance(shapely.Point(st["q"])) for e in own)
        cands = []
        for j, p in enumerate(platforms):
            d = pm.dist(st["q"], p["p"], p.get("area"))
            if not paths[j] or d >= pm.AHEAD:
                continue
            rt, (side, s0, s1, _) = paths[j]
            b = pm.beside([st["q"]], rt)
            # (along the platform itself: from REAR m before its rear end to AHEAD past its front, where a stop point
            # may stand; a stop 15 m behind a platform's rear end is not on it: Ústřední dílny DP G, on the road at
            # the junction before B's, the maintainer, #715, 2026-12-01)
            if not b or b[3] > d_own + OWN_TRACK or not s0 - REAR <= b[1] < s1 + pm.AHEAD:
                continue
            cands.append((not (b[0] == side or b[3] <= pm.ON_TRACK), d, j))
        if cands:
            across, _, j = min(cands)
            at[i] = j
            how[i] = {**({"shares": 1} if j in on else {}), **({"across": 1} if across else {})}
            on.setdefault(j, i)
    marks = [dict(p, **({"stop": stops[on[j]]["q"]} if j in on else {})) for j, p in enumerate(platforms)]
    pm.leftovers(marks, beside)
    bound = [dict(s, platform=at.get(i), **how.get(i, {})) for i, s in enumerate(stops)]
    return bound, [j for j, m in enumerate(marks) if m.get("twin")], [j for j, m in enumerate(marks) if m.get("unused")]


def joined(platforms, bound, twin=(), unused=()):
    """A line's platform records from the world's platforms and the stops bound to them."""
    out = [{k: p[k] for k in ("p", "area", "w", "shelter", "name")} for p in platforms]
    for s in bound:
        if s["platform"] is not None and not s.get("shares"):
            out[s["platform"]].update({"name": s["name"], "code": s["code"], "stop": s["q"], "lines": s["lines"], "id": s["id"]})
    for j in twin:
        out[j]["twin"] = 1
    for j in unused:
        out[j]["unused"] = 1
    for s in bound:   # (a line's record holds one stop: a second stop of a platform is a point of its own, as one with none)
        if s["platform"] is None or s.get("shares"):
            out.append({"p": [s["q"]], "gtfs": 1, "area": 0, "w": 0, "shelter": 0, "name": s["name"], "code": s["code"],
                        "stop": s["q"], "lines": s["lines"], "id": s["id"]})
    for pl in out:
        pl["fb"] = 1 if pl.get("gtfs") else 0
    return out


def load_joined(root=ROOT):
    """(the graph build the files are of, a line's records) from data/city.platforms.json and data/city.stops.json."""
    with open(os.path.join(root, "data", "city.platforms.json"), encoding="utf-8") as f:
        W = json.load(f)
    with open(os.path.join(root, "data", "city.stops.json"), encoding="utf-8") as f:
        S = json.load(f)
    if W.get("format") != FORMAT or S["graph"] != W["graph"]:
        sys.exit("data/city.platforms.json and data/city.stops.json are not of one build: tools/city_platforms.py first")
    return W["graph"], joined(W["platforms"], S["stops"], S["twin"], S["unused"])


def plain(name):
    """A name without its accents and capitals, for telling a spelling apart from another name."""
    return "".join(c for c in unicodedata.normalize("NFD", name.casefold()) if not unicodedata.combining(c))


def near_spelling(a, b):
    """Whether two names differ by one letter put in, left out or changed (Okroulická / Okrouhlická, Museum / Muzeum)."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[k:] == b[k + 1:] if len(a) < len(b) else a[k + 1:] == b[k + 1:]


def name_kind(osm, feed):
    """How OSM's name of a platform stands to the timetable's stop name (the record's decision 6): None the same or
    OSM has none; "spelling": capitals, accents or a letter; "suffix": OSM's goes on in brackets (it labels the
    shelter; the sign shows the timetable's); "other": to be asked."""
    if not osm or osm == feed:
        return None
    a, b = plain(osm), plain(feed)
    if a == b or near_spelling(a, b):
        return "spelling"
    if a.startswith(b + " (") or b.startswith(a + " ("):
        return "suffix"
    return "other"


def flags(platforms, bound):
    """(the stops with no platform, [(kind, OSM's name, the stop)] where the names differ)."""
    names = [(k, platforms[s["platform"]]["name"], s) for s in bound if s["platform"] is not None and not s.get("shares")
             and (k := name_kind(platforms[s["platform"]]["name"], s["name"]))]
    return [s for s in bound if s["platform"] is None], names


def both_ways(platforms, places, near=BOTH_NEAR):
    """The platforms served in both directions (indices): those a place of data/truth.json `platformsBothWays` lies on,
    within `near`. Not read from the track: the closed track round Libeňský most has no one way tagged and its platforms
    are each one direction's, and at Libuš and Pankrác each direction has its platform (the maintainer, #965,
    2026-12-01). A place on no platform is said."""
    shapes = [shapely.Polygon(p["p"]) if p["area"] and len(p["p"]) >= 3 else shapely.LineString(p["p"]) if len(p["p"]) > 1
              else shapely.Point(p["p"][0]) for p in platforms]
    out = []
    for at in places:
        d, j = min(((g.distance(shapely.Point(at[:2])), j) for j, g in enumerate(shapes)), default=(None, None))
        if d is None or d > near:
            print(f"  ! data/truth.json platformsBothWays: the place {at} lies on no platform (the nearest {d and round(d, 1)} m off)")
        else:
            out.append(j)
    return sorted(set(out))


def build(root=ROOT):
    """(the graph, the world's platforms, the stops bound, twin, unused, the world's stop points) from the graph, OSM's
    extract, the signs and the pinned timetable."""
    from build_line import gtfs_open
    from geo import Frame
    import osm_local
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(os.path.join(root, "data", "city.speeds.json"), encoding="utf-8") as f:
        sp = json.load(f)
    if sp["graph"] != g["build"]:
        sys.exit(f"data/city.speeds.json is of graph {sp['graph']}, the graph is {g['build']}: tools/osm_speeds.py --graph first")
    F = Frame()
    T = track_paths.Tracks(g, sp["dir"])
    beside = Beside(T)
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    osm = osm_platforms(osm_local.ways(is_platform), F.xy, T.lines)
    given = given_platforms(truth.get("cityPlatforms", {}).get("platforms", []), T)
    for p, w in given_drawn(given, osm):
        print(f"  data/truth.json cityPlatforms: OSM's way {w} draws {p['name']}'s platform ({p['given']}) now: the fact may go")
    platforms = world(osm + given, beside)
    rd, active = gtfs_open()
    stops = placed_stops(gtfs_stops(rd, active, F.xy, T.lines), truth.get("stopPlaces", {}).get("stops", []))
    bound, twin, unused = bind(platforms, stops, beside)
    # the stop points (tools/stop_points.py): the world's from the placed signs, the survey's and OSM's stop positions;
    # then each stop's
    import city_signs
    import stop_points
    from stop_signs_review import stop_positions
    placed = [(s["x"], s["y"]) for s in truth.get("stopSigns", {}).get("signs", [])]
    survey = city_signs.load_signs(F)[1] if os.path.exists(city_signs.OUT) else []
    if not survey:
        print("no raw/dtmpoints/city.signs.json (tools/city_signs.py --fetch): the stop points without the survey's signs")
    named, nodes = {}, []
    for name, lat, lon, _ in stop_positions():
        x, y = (float(v) for v in F.xy(lat, lon))
        named.setdefault(name, []).append((x, y))
        nodes.append((x, y))
    both = both_ways(platforms, [f["at"] for f in truth.get("platformsBothWays", {}).get("places", [])])
    points = stop_points.world(T, platforms, beside, placed, survey, nodes, both)
    # (a sign the maintainer placed for a stop in the city's review, by its ID, #967)
    placed_for = {s["id"]: (s["x"], s["y"]) for s in truth.get("stopSigns", {}).get("signs", []) if s.get("id")}
    stop_points.bind(T, platforms, bound, points, beside, named, placed_for)
    return g, platforms, bound, twin, unused, points


def lines_check(out, root=ROOT):
    """Each built line's `platforms` against the city's: [(line, its platforms, the same, differ [(name, code, what)],
    not in the city's [name])], a platform being the same one by its outline."""
    by = {json.dumps(p["p"]): p for p in out}
    rows = []
    for path in sorted(glob.glob(os.path.join(root, "data", "line*.json")), key=lambda p: (len(p), p)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(path))
        if not m:
            continue
        with open(path, encoding="utf-8") as f:
            mine = json.load(f).get("platforms") or []
        same, differ, missing = 0, [], []
        for p in mine:
            c = by.get(json.dumps(p["p"]))
            if c is None:
                missing.append(f"{p.get('name')} {p.get('code', '')}".strip())
            elif all(p.get(k) == c.get(k) for k in FIELDS):
                same += 1
            else:
                differ.append((p.get("name"), p.get("code", ""), {k: (p.get(k), c.get(k)) for k in FIELDS if p.get(k) != c.get(k)}))
        rows.append((m.group(1), len(mine), same, differ, missing))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with each built line's platforms; write nothing")
    ap.add_argument("--flags", action="store_true", help="the stops with no platform and the names that differ; write nothing")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    g, platforms, bound, twin, unused, points = build()
    none, names = flags(platforms, bound)
    import stop_points
    c = stop_points.summary(points, bound)
    print(f"the city's platforms ({g['build']}): {len(platforms)} of OSM beside a track ({sum(p['area'] for p in platforms)} areas; "
          f"{sum(1 for p in platforms if p.get('side') == -1)} on the doors' side of their track, "
          f"{sum(1 for p in platforms if p.get('side') == 1)} on the left, {sum(1 for p in platforms if 'edge' not in p)} beside no "
          f"path; the way trams run not known at {sum(1 for p in platforms if p.get('known') == 0)})")
    print(f"the timetable's tram stops on a track: {len(bound)}; {len(bound) - len(none)} on a platform "
          f"({sum(1 for s in bound if s.get('shares'))} sharing one, {sum(1 for s in bound if s.get('across'))} across their "
          f"track), {len(none)} with none; "
          f"platforms without a stop: {len(twin)} the other way of one, {len(unused)} unused; OSM's name differs at {len(names)} "
          f"({', '.join(f'{k} {sum(1 for n in names if n[0] == k)}' for k in ('spelling', 'suffix', 'other'))})")
    print(f"stop points: {len(points)} ({', '.join(f'{k} {v}' for k, v in c['points'].items())}; {c['back']} for the other "
          f"direction of track run both ways); the stops' points: {', '.join(f'{k} {v}' for k, v in c['stops'].items())}, "
          f"none {c['none']}; over {stop_points.ASK:.0f} m from their reference {c['far']}; to ask {c['ask']}")
    if args.flags:
        from geo import Frame
        F = Frame()
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            truth = json.load(f)
        # (the maintainer's word on a stop, data/truth.json stopPlaces: what a review card of it says or leaves out)
        known = {f["id"]: f["kind"] for f in truth.get("stopPlaces", {}).get("stops", [])}
        given = sum(1 for s in bound if s["platform"] is not None and platforms[s["platform"]].get("given"))
        print(f"stops with no platform ({sum(1 for s in none if s['id'] in known)} known; {given} stops on a platform the "
              f"maintainer gave, {sum(1 for s in bound if 'feed' in s)} bound at the maintainer's place):")
        for s in sorted(none, key=lambda s: (s["name"], s["code"])):
            lat, lon = (float(v) for v in F.ll(*s["q"]))
            print(f"  {s['name']} {s['code']} ({s['id']}; lines {', '.join(s['lines'])}) {lat:.6f}, {lon:.6f}"
                  + (f"; known: {known[s['id']]}" if s["id"] in known else ""))
        print("stops with no stop point:")
        for s in sorted((s for s in bound if s.get("point") is None), key=lambda s: (s["name"], s["code"])):
            print(f"  {s['name']} {s['code']}" + (f"; known: {known[s['id']]}" if s["id"] in known else ""))
        print(f"the survey's sign over {stop_points.ASK:.0f} m from the stop's reference:")
        for s in sorted((s for s in bound if "far" in s), key=lambda s: -s["far"]):
            lat, lon = (float(v) for v in F.ll(*points[s["point"]]["on"]))
            print(f"  {s['name']} {s['code']}: {s['far']} m from {'OSM' if s['ref'] == 'osm' else 'the timetable'}'s ({lat:.6f}, {lon:.6f})")
        print("sharing a platform, or across their track:")
        for s in sorted((s for s in bound if s.get("shares") or s.get("across")), key=lambda s: (s["name"], s["code"])):
            other = next((o for o in bound if o["platform"] == s["platform"] and o is not s), None)
            print(f"  {s['name']} {s['code']} ({s['id']}): {'shares with ' + other['name'] + ' ' + other['code'] if s.get('shares') and other else 'its own'}"
                  f"{', across its track' if s.get('across') else ''}")
        print("OSM's name is not the timetable's:")
        for kind, osm, s in sorted(names, key=lambda n: (n[0], n[1], n[2]["code"])):
            print(f"  {kind}: {osm} / {s['name']} {s['code']}")
        return 0
    if args.check:
        print("| line | platforms | the same | differ | not in the city's |\n|---|---|---|---|---|")
        for ln, total, same, differ, missing in lines_check(joined(platforms, bound, twin, unused)):
            print(f"| {ln} | {total} | {same} | {len(differ)} | {len(missing)} |")
            for name, code, what in differ:
                print(f"    {name} {code}: {what}")
            for name in missing:
                print(f"    not in the city's: {name}")
        print("| line | stops | the same stop point (0.5 m) | within 2 m | farther | the city has none |\n|---|---|---|---|---|---|")
        for path in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")), key=lambda q: (len(q), q)):
            m = re.fullmatch(r"line(\d+)\.json", os.path.basename(path))
            if not m:
                continue
            with open(path, encoding="utf-8") as f:
                rows = stop_points.line_check(json.load(f), bound, points)
            d = [r for r in rows if r[3] is not None]
            print(f"| {m.group(1)} | {len(rows)} | {sum(1 for r in d if r[3] <= 0.5)} | {sum(1 for r in d if 0.5 < r[3] <= 2)} | "
                  f"{sum(1 for r in d if r[3] > 2)} | {sum(1 for r in rows if r[1] is not None and r[3] is None)} |")
            for name, mine, city, dist in rows:
                if dist is None or dist > 0.5:
                    print(f"    {name}: the line's {mine}, the city's {city}{'' if dist is None else f', {dist:.1f} m apart'}")
        return 0
    doc = {"format": FORMAT, "graph": g["build"], "platforms": [{k: p[k] for k in WORLD if k in p} for p in platforms],
           "points": points}
    doc["provenance"] = sources.stamp("city_platforms.py", {"platforms": sources.entry("stops", [len(platforms), 0])})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    stops = {"format": 1, "graph": g["build"], "stops": bound, "twin": twin, "unused": unused}
    stops["provenance"] = sources.stamp("city_platforms.py", {"stops": sources.entry("stops", [len(bound) - len(none), len(none)])})
    stops["attribution"] = sources.attribution(stops["provenance"])
    with replacing(STOPS, "w", encoding="utf-8") as fh:
        json.dump(stops, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB) and {os.path.relpath(STOPS, ROOT)} "
          f"({os.path.getsize(STOPS) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
