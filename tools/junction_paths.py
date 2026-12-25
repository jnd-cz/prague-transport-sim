# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car paths through the city's junctions held to the survey (#1505): which run over a kerb, an island or a stop's
platform, and which have a shape no car drives. tools/city_lanes.py `build` counts them (`junction paths held to the
survey` of its counts): in all, per kind of fault, per tram line and with places.

`check` looks at every path of a driven lane that lies on the ground where the survey's street surface has the square,
each STEP m along it, at its middle and at a car's two sides (SIDE m either way: half a car less half a cell of
the surface, a wheel on the kerb and no less; at the whole half, 14 of the 42 paths it had of 22 junctions read were such as no
reader saw a fault in, a car passing close by a kerb):
- **a car's middle** over a sidewalk, or over an island or a green (no road cell and no sidewalk; a track's body, within
  BODY m of its axis, is a crossing of the rails and no fault);
- **a car's side** over one, for SIDE_RUN m or more: a corner cut;
- **a stop's platform**: over the outline data/city.platforms.json has, where the survey has no road under it (a stop raised in the
  roadway is driven over);
- **not surveyed**: the surface's squares are 300 m wide and the survey in them only a corridor along the tracks, so a cell with
  neither road nor sidewalk is an island, a green or simply not surveyed. Of a path one of whose ends lies on such a cell with neither
  within REACH m (a bridge's deck is no part of the survey either) such cells are not judged, its sidewalks are; one that runs over
  them for more than UNKNOWN of its length is in neither count;
- **lane's end off the road**: within END m of either end the middle lies on no road cell: the lane's fault, counted apart and
  not among the ones above;
- **shape**: `kink` a bend under KINK_R m of radius; `s-bend` it turns one way and then the other by SWING degrees more than the offset
  of its two ends asks of a smooth line (1.5 times the smaller of their headings off the way between them);
  `detour` longer than DETOUR times what an arc between its two ends' headings would be.
A path has every fault that holds. The surface is a grid of 0.5 m, so a run under RUN m at the middle is not counted.

`near_lines` says which junctions are the tram network's, and whose lines: a route's track within NEAR m of the hull of a
junction's throats and nodes. tools/junction_reading.py reads the same set.
"""
import math
from collections import Counter, defaultdict

import numpy as np
import shapely

STEP = 0.25        # m between the points looked at
HALF = 0.9         # m: half a car's width
SIDE = 0.65        # m from the middle that is looked at as a car's side: HALF less half a cell of the surface
BODY = 2.5         # m from a track's axis: its body
END = 1.0          # m at either end of a path: its lanes' own
RUN = 0.75         # m of the middle over a kerb before it counts (the grid's half cell either side)
SIDE_RUN = 1.0     # m of a side over one
KINK_R = 3.5       # m: no car turns on less (its middle at full lock 4.5 m; the sampling's slack)
SWING = 20.0       # degrees each way of an S
DETOUR = 1.35
REACH = 3.0        # m round a path's end where a road or sidewalk cell shows that the survey is there
UNKNOWN = 0.6      # the share of a path over neither road nor sidewalk from which it is not surveyed
NEAR = 15.0        # m from a junction's hull to a route's track
ROADISH, WALK = 1, 2
OBSTACLES = ("middle over a sidewalk", "middle over an island or green", "side over a sidewalk", "side over an island or green",
             "over a stop's platform")
BESIDE = 2.0       # m from a street's line to the line of a road beside it that is not the same roadway drawn twice
GRID = 0.5         # m: the street surface's cells, on which a way round is looked for
WANT = 1.6         # m from a kerb a way round keeps where there is room (half a car and 0.7 m)
KEEP = 1.15        # m from a kerb below which its smoothing pushes it off
BLOCKED = 30.0     # times a free metre's cost: a cell off the road (a lane that ends on one still finds its way)
AROUND = 14.0      # m beyond the two ends that are looked at
PIECE = 9.0        # m of a way round between two of its knots
SHAPES = ("kink", "s-bend", "detour")
KINDS = (*OBSTACLES, "lane's end off the road", *SHAPES)


def marks_of(arrow):
    """A painted arrow's word of the junctions' readings (tools/junction_reading.py ARROWS) as `turn_marks` has a lane's:
    what it leads to; the empty set (anything) where there is none or it was not seen."""
    return {"left", "through", "right"} if arrow == "all" else set() if arrow in ("none", "?", "") else set(arrow.split("+"))


def by_set(n):
    """{what: how many} of a count of (what, the set the junction was read in), and under `by set` each set's own."""
    out, each = Counter(), defaultdict(dict)
    for (what, s), k in n.items():
        if k:
            out[what] += k
            if s:
                each[s][what] = k
    return {**out, **({"by set": dict(each)} if each else {})}


def with_counts(n, more):
    """Two counts of `by_set` with nothing in common, as one."""
    sets = {s: {**n.get("by set", {}).get(s, {}), **more.get("by set", {}).get(s, {})} for s in {**n.get("by set", {}), **more.get("by set", {})}}
    return {k: v for k, v in {**n, **more, "by set": sets}.items() if k != "by set" or v}


def read_beyond(reading, recs, ids):
    """The junctions (their ids of `recs`, `junction_areas.areas`' records) that `reading` has beyond the tram's set, found by the OSM
    node (`ids`: the road nodes') they were read by; None where it has none."""
    nodes = {j["node"] for j in (reading or {}).get("junctions", ()) if j.get("set", "tram") != "tram"}
    return {r["id"] for r in recs if any(ids[k] in nodes for k in r["nodes"])} if nodes and ids else None


def edge_lines(P, ids):
    """(the ids with a line, their lines, their tree)."""
    ids = sorted(e for e in ids if e in P)
    lines = [np.asarray(P[e], float) for e in ids]
    return ids, lines, shapely.STRtree([shapely.LineString(p) for p in lines])


def under(frame, streets, reach=8.0):
    """[(where along the ruler, edge, 1 where its line runs into the junction or -1)] of the edges (`edge_lines`) that cross
    the ruler of a read arm within its span, `reach` m nearer or farther where they end short of it."""
    from junction_reading import SET_BACK
    ids, lines, tree = streets
    way = np.asarray(frame["in"], float)
    r, o = np.array([way[1], -way[0]]), np.asarray(frame["o"], float) - way * SET_BACK
    half, out = frame["half"] + 1, []
    for i in tree.query(shapely.LineString([o - r * half, o + r * half]), predicate="dwithin", distance=reach).tolist():
        q = lines[i]
        u, v = (q - o) @ way, (q - o) @ r
        k = int(np.argmin(np.abs(u)))
        at = np.flatnonzero(np.diff(np.sign(u)) != 0)
        if len(at):
            k = int(at[np.argmin(np.abs(v[at]))])
            side = float(v[k] + u[k] / (u[k] - u[k + 1]) * (v[k + 1] - v[k]))
        elif abs(u[k]) <= reach:
            side = float(v[k])
        else:
            continue
        w = q[min(k + 1, len(q) - 1)] - q[max(k - (k == len(q) - 1), 0)]
        cos = float(w @ way) / (float(np.hypot(*w)) or 1)
        if abs(side) <= half and abs(cos) > 0.85:
            out.append((side, ids[i], 1 if cos > 0 else -1))
    return out


def at_the_line(got, frame, streets):
    """Of the edges `under` a ruler that follow each other in one street, driven in, the one that ends nearest the junction."""
    ids, lines, _ = streets
    of, o = {e: q for e, q in zip(ids, lines)}, np.asarray(frame["o"], float)

    def run(e, d):
        return (of[e][0], of[e][-1]) if d > 0 else (of[e][-1], of[e][0])
    drop = set()
    for _, e, d in got:
        for _, f, g in got:
            if e != f and np.hypot(*(run(e, d)[1] - run(f, g)[0])) < 0.05:
                near = [float(np.hypot(*(run(*x)[1] - o))) for x in ((e, d), (f, g))]
                drop.add((e, d) if near[0] > near[1] else (f, g))
    return [v for v in got if v[1:] not in drop]


# What a reader sees close a way. "one-way" is OSM's to say. A solid line is left out: rails that shine and lines broken in the shade are
# read as one (#1505: where two readers read, three of them closed a way the build drives: none was borne out, one was contradicted.
# Four more of the city's 34 were taken back by their own reader).
CLOSED_BY = ("arrow", "island")


def arrows_close(j, a, b):
    """Whether the arrows a junction's reader wrote down bear out that they close the way from arm a to arm b: one is read on
    every car lane in, and none leads that way by the arms' directions. A lane whose arrow a queue hides, or that has none,
    may lead there (#1505's review: a solid line had been given as an arrow), but not to the left from beside a leftmost lane
    whose arrow is read and has no left: it would cut across it. (To the right it may: a slip road can leave before the ruler.) `borne`: the ways a second reader found closed so
    too, whatever the arms' directions say (a side road that turns back beside the street reads as straight on)."""
    from junction_reading import turn_kind
    way = turn_kind({"arms": j["frames"]}, a, b)
    cars = [marks_of(s[5]) for s in j["arms"][a].get("strips") or () if s[0] in ("drive", "rails") and s[1] in ("in", "both")]
    return f"{a}-{b}" in j.get("borne", ()) or bool(cars) and (
        all(m and way not in m for m in cars) or way == "left" and bool(cars[0]) and way not in cars[0])


def read_closed(doc, P, into, out_of):
    """{((edge, direction) in, (edge, direction) out): the junction's id} of the ways a reader saw closed (`never`), and the
    counts. One closed by an arrow counts only where the arrows read bear it out (`arrows_close`). Arms are found by their place (`under`); a street under two arms' rulers belongs to neither here."""
    streets = edge_lines(P, {e for e, _ in into} | {e for e, _ in out_of})
    out, n = {}, Counter()
    for j in doc["junctions"]:
        said = [v for v in j.get("never", ()) if v[2] in CLOSED_BY]
        lasting = [v for v in said if not j["arms"][v[0]].get("works")]
        n["ways closed to the reader under road works or temporary marking, not taken", j.get("set")] += len(said) - len(lasting)
        said = lasting
        n["ways one-way to the reader, left to OSM", j.get("set")] += sum(v[2] == "one-way" for v in j.get("never", ()))
        n["ways a solid line closes to the reader, not acted on", j.get("set")] += sum(v[2] == "line" for v in j.get("never", ()))
        borne = [v for v in said if v[2] != "arrow" or arrows_close(j, *v[:2])]
        n["ways an arrow closes to the reader, not borne out by the arrows read", j.get("set")] += len(said) - len(borne)
        said = borne
        if not said:
            continue
        at = {a: under(f, streets) for a, f in j["frames"].items()}
        of = Counter(e for got in at.values() for e in {e for _, e, _ in got})
        for a, b, _ in said:
            n["ways read as closed", j.get("set")] += 1
            ins = [(e, d) for _, e, d in at.get(a, ()) if of[e] == 1 and (e, d) in into]
            outs = [(e, -d) for _, e, d in at.get(b, ()) if of[e] == 1 and (e, -d) in out_of]
            if not ins or not outs:
                n["of them between streets not found, or under two arms", j.get("set")] += 1
            out.update({(x, y): j["id"] for x in ins for y in outs})
    return out, by_set(n)


def tracks_at(doc, T):
    """Writes to each arm read where the network's tracks (T: {track edge: its line}) cross its ruler between its first strip and
    its last (`tracks`, m along the ruler): the network knows them, a reader may miss them in the shade. Returns the counts."""
    streets, n = edge_lines(T, set(T)), Counter()
    for j in doc["junctions"]:
        for name, a in j["arms"].items():
            s = a.get("strips")
            if not s:
                continue
            at = sorted({round(v, 1) for v, _, _ in under(j["frames"][name], streets, 0.5) if s[0][2] < v < s[-1][3]})
            a["tracks"] = [v for i, v in enumerate(at) if not i or v - at[i - 1] > 0.5]
            read = any(x[0] in ("tram", "rails") for x in s)
            n["arms over tracks"] += bool(at)
            n["of them with a car lane on the rails the reader does not say so of"] += any(on_rails(x, a) for x in s)
            n["arms with tracks read and none in the network"] += read and not at
    return dict(n)


def on_rails(s, arm, inside=0.3):
    """Whether a track of the network lies in a strip read as a plain car lane (`tracks_at`)."""
    return s[0] == "drive" and any(s[2] + inside < v < s[3] - inside for v in arm.get("tracks", ()))


def with_one_way(mine, w, side, tracks):
    """The lanes `mine` ([low end, high end on the ruler, lane as `read_mouths` hands it on]) of a street a car may drive one way only, `w`,
    without those read against it, and how many went; None where they are not to be told apart from the street's own. Read
    against it are the lanes of the street or carriageway beside this one that the ruler crosses too, and the tram's other track
    (`tracks`). But where a lane against it touches the street's own and the street's line (at `side`) lies nearer the middle of the two than of
    its own alone, the reader saw this very road as two-way: half of it is not its lane, and the picture does not settle the way.
    Its only lane has the way it may be driven unless it was seen the other way; a cycle strip may run against it."""
    from junction_reading import DRIVEN
    other = {"in": "out", "out": "in"}[w]
    cars = [x for x in mine if x[2][0] in DRIVEN]
    against = [x for x in cars if x[2][1] == other]
    own = [x for x in cars if x[2][1] != other]
    if against and own:
        lo, hi = min(x[0] for x in own), max(x[1] for x in own)
        near, off = [lo, hi], abs(side - (lo + hi) / 2)
        for a, b, _ in against:
            if not any(a < t < b for t in tracks) and (abs(a - hi) < 0.3 or abs(b - lo) < 0.3):
                near += [a, b]
        if abs(side - (min(near) + max(near)) / 2) < off - 0.01:
            return None
    kept = [x for x in mine if x not in against]
    if len(own) == 1:
        kept = [(a, b, [x[0], w, *x[2:]] if x[0] in DRIVEN else x) for a, b, x in kept]
    return kept, len(against)


def street_ends(reading, E):
    """What the street division takes of the junctions' readings (#556, #1505), and the one way to it: `read_mouths` of `reading`
    (`city_lanes.junctions_read`) with the ways OSM has, not a built division's. E: the edges of city.roads.json."""
    import city_lanes as cl
    P = {e: cl.points(E["xy"][e]) for e in range(len(E["xy"])) if E["car"][e] or E["psv"][e]}
    return read_mouths(reading, P, {(e, d) for e in P for d in (1, -1) if E["car"][e] and (not E["oneway"][e] or E["oneway"][e] == d)})


def of_a_road_beside(lane, street, others):
    """Whether a lane read at an arm is another road's than the street's: it lies on the line of a road no car may drive, a busway or the
    aisle of a car park (`others`: where their lines cross the ruler), and that line lies BESIDE m from the street's own (`street`), so
    the map does not merely draw one roadway twice. lane: its two edges on the ruler."""
    mid, half = (lane[0] + lane[1]) / 2, (lane[1] - lane[0]) / 2
    return any(abs(x - mid) < min(half, *(abs(s - mid) for s in street)) and min(abs(x - s) for s in street) >= BESIDE for x in others)


def read_mouths(doc, P, ways=None):
    """{(edge, direction in): {"id", "set", "arm", "q", "at", "lanes", "guessed", "against", "beside", "august"}} for the street division (#556, #1505): the lanes read across a
    street's last metres before its junction, only where one edge alone lies under the arm's ruler and under no other
    arm's, or a street's two carriageways, one driven in and one out (each has its own way's lanes). direction: 1 where the edge's line runs into the junction. at: the ruler's 0, SET_BACK m outside the junction's
    mouth. lanes: from the incoming driver's left, [kind, way, (x, y) of its middle, its width, basis, arrow] of the strips a
    car, a bus or a cycle drives. Only lanes that were seen, by their paint, a kerb, rails or cars: guessed is how many more the
    reader made out by guess, so with guessed > 0 the lanes are not all there are; a street with none seen is left out. A lane the
    network's tracks run in is `rails` whatever was read. A car lane that is the street's only one goes `both` ways where `ways` has
    both: a picture shows which way the cars in it stood, not whether others come against them (as in the division, #1497). On a street
    one-way by `ways` the lanes read against it are left out (`with_one_way`), `against` of them. An arm read under road works or temporary
    marking (`works`, tools/junction_reading.py) hands nothing over: its lanes are not the street's to stay. With `ways` a lane of a road beside
    the street that no car may drive is left out too (`of_a_road_beside`), `beside` of them. set: which of the sets of
    `city_lanes.junctions_read` the junction is of. august: what the picture of August 2026 says of them, a word (`junction_reading.by_august`; "works": April's lanes, dug up in August);
    "": they are April's alone, and the street may have been painted or dug up since. Of two junctions that read one end (a short street between them), the one it ends nearest.
    P: {edge: its line}; ways: the (edge, direction)s a car may drive, else all."""
    from junction_reading import DRIVEN, SET_BACK
    asked = ways is not None
    ways = {(e, d) for e in P for d in (1, -1)} if ways is None else set(ways)
    streets, out, held = edge_lines(P, {e for e, _ in ways}), {}, {}
    closed = edge_lines(P, set(P) - {e for e, _ in ways})
    for j in doc["junctions"]:
        at = {}
        for a, f in j["frames"].items():
            got = [v for v in under(f, streets) if v[1:] in ways or (v[1], -v[2]) in ways]
            at[a] = at_the_line(got, f, streets)
        of = Counter(e for got in at.values() for e in {e for _, e, _ in got})
        for a, got in at.items():
            strips = j["arms"].get(a, {}).get("strips") or ()
            ways_of = [{w for w, d in (("in", v[2]), ("out", -v[2])) if (v[1], d) in ways} for v in got]
            two = len(got) == 2 and sorted(map(sorted, ways_of)) == [["in"], ["out"]]
            if not (len(got) == 1 or two) or any(of[v[1]] > 1 for v in got) or not strips or j["arms"][a].get("works"):
                continue
            f = j["frames"][a]
            way = np.asarray(f["in"], float)
            r, o = np.array([way[1], -way[0]]), np.asarray(f["o"], float) - way * SET_BACK
            lanes = [(s[2], s[3], ["rails" if on_rails(s, j["arms"][a]) else s[0], s[1], tuple(np.round(o + r * (s[2] + s[3]) / 2, 2).tolist()),
                                   round(s[3] - s[2], 2), s[4], s[5]]) for s in strips if s[0] in DRIVEN or s[0] == "cycle"]
            others = [s for s, _, _ in under(f, closed)] if asked and closed[0] else []
            own = [x for x in lanes if not (others and x[2][0] != "cycle" and of_a_road_beside(x[:2], [s for s, _, _ in got], others))]
            beside, lanes = len(lanes) - len(own), own
            for v, w in zip(got, ways_of):
                mine, against = [x for x in lanes if x[2][1] in w] if two else lanes, 0
                if asked and not two and len(w) == 1:
                    kept = with_one_way(mine, *w, v[0], j["arms"][a].get("tracks", ()))
                    if kept is None:
                        continue
                    mine, against = kept
                mine = [x for _, _, x in mine]
                if asked and w == {"in", "out"} and sum(x[0] in DRIVEN for x in mine) == 1:
                    mine = [[x[0], "both", *x[2:]] if x[0] in DRIVEN else x for x in mine]
                seen = [x for x in mine if x[4] != "guess"]
                end = np.asarray(P[v[1]][-1 if v[2] > 0 else 0], float)
                far = float(np.hypot(*(end - o)))
                if any(x[0] in DRIVEN for x in seen) and far < held.get(v[1:], math.inf):
                    held[v[1:]] = far
                    out[v[1:]] = {"id": j["id"], "set": j.get("set"), "arm": a, "q": j["arms"][a]["q"], "at": tuple(np.round(o, 2).tolist()),
                                  "lanes": seen, "guessed": len(mine) - len(seen), "against": against, "beside": beside,
                                  "august": j["arms"][a].get("august", "")}
    return out


def read_marks(doc, P, into, reach=8.0):
    """{(edge, direction): (per lane, from the driver's left, its marks, the junction's id)} of the approaches whose arrows
    were read (`doc`: `city_lanes.junctions_read`), and the counts (`by_set`). An arm is found again by its place and not by
    its number: the edges whose line crosses its ruler within its span and its way in, `reach` m nearer or farther where
    they end short of it. Taken only where the arm's lanes were read as many as the division has there, and an arrow was
    seen on one at least."""
    from junction_reading import DRIVEN
    streets = edge_lines(P, {e for e, _ in into})
    out, held, n = {}, {}, Counter()
    for j in doc["junctions"]:
        for name, a in j["arms"].items():
            f = j["frames"][name]
            lanes = [s for s in a.get("strips", ()) if s[0] in DRIVEN and s[1] in ("in", "both")]
            if not lanes or not any(marks_of(s[5]) for s in lanes):
                continue
            n["arms with an arrow read", j.get("set")] += 1
            if a.get("works"):
                n["of them under road works or temporary marking, not taken", j.get("set")] += 1
                continue
            got = at_the_line([v for v in under(f, streets, reach) if v[1:] in into], f, streets)
            # (streets side by side: their lanes in their order, or each lane read to the street whose line it lies nearest)
            share, at = {}, 0
            if sum(len(into[(e, d)]) for _, e, d in got) == len(lanes):
                for _, e, d in sorted(got):
                    share[(e, d)] = lanes[at:at + len(into[(e, d)])]
                    at += len(into[(e, d)])
            elif len(got) > 1:
                for s in lanes:
                    share.setdefault(min((abs(side - (s[2] + s[3]) / 2), e, d) for side, e, d in got)[1:], []).append(s)
                share = {k: v for k, v in share.items() if len(v) == len(into[k])}
            if not share:
                n["of them another count of lanes than the division's" if got else "of them on no approach of the division", j.get("set")] += 1
                continue
            n["of them taken", j.get("set")] += 1
            for side, e, d in got:
                # (a street under two arms' rulers: the arm it lies nearer the middle of)
                if (e, d) in share and abs(side) < held.get((e, d), math.inf):
                    held[(e, d)] = abs(side)
                    out[(e, d)] = ([marks_of(s[5]) for s in share[(e, d)]], j["id"])
    return out, by_set(n)


def hull(rec, xy):
    """A junction's hull: its throats' ends and its nodes. xy: the roads file's nodes, mm."""
    pts = [tuple(p) for a in rec["arms"] for p in a["throat"]] + [(xy[2 * n] / 1000, xy[2 * n + 1] / 1000) for n in rec["nodes"]]
    return shapely.MultiPoint(pts).convex_hull


def route_tracks(routes):
    """{track edge: the timetable's lines that run on it} (data/city.routes.json)."""
    out = defaultdict(set)
    for r in routes["routes"]:
        for e, *_ in r["edges"]:
            out[e].add(r["route"])
    return out


def in_tunnel(S, e, length):
    """Whether OSM has the track edge in a tunnel from end to end (data/city.structures.json)."""
    left = sorted((max(0.0, a), min(length, b)) for a, b in S["tunnels"][e])
    at = 0.0
    for a, b in left:
        if a > at + 2.0:
            return False
        at = max(at, b)
    return bool(left) and at >= length - 2.0


def near_lines(junctions, xy, routes, tracks, structures=None, far=60.0):
    """Per junction (its hull, m to the nearest route's track or None beyond `far`, the lines within NEAR m). tracks: {track
    edge: points}."""
    on = route_tracks(routes)
    ids = [e for e in sorted(on) if not (structures and in_tunnel(structures, e, float(np.hypot(*np.diff(tracks[e], axis=0).T).sum())))]
    lines = np.asarray([shapely.LineString(tracks[e]) for e in ids], dtype=object)
    tree = shapely.STRtree(lines)
    out = []
    for rec in junctions:
        h = hull(rec, xy)
        hits = [(float(lines[i].distance(h)), ids[i]) for i in tree.query(h, predicate="dwithin", distance=far).tolist()]
        out.append((h, min((d for d, _ in hits), default=None),
                    sorted({r for d, e in hits if d <= NEAR for r in on[e]}, key=lambda s: (len(s), s))))
    return out


def outlines(platforms):
    """The stops' platforms OSM draws as areas (data/city.platforms.json), as polygons."""
    out = [shapely.Polygon(p["p"]).buffer(0) for p in (platforms or {}).get("platforms", ()) if p.get("area") and len(p["p"]) > 2]
    return [g for g in out if not g.is_empty]


def runs(mask):
    """The longest run of True in a mask."""
    if not mask.any():
        return 0
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return int((np.flatnonzero(d < 0) - np.flatnonzero(d > 0)).max())


def evenly(q, step=STEP):
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    n = max(2, int(math.ceil(cum[-1] / step)) + 1)
    s = np.linspace(0, cum[-1], n)
    return np.stack([np.interp(s, cum, q[:, 0]), np.interp(s, cum, q[:, 1])], axis=1), float(cum[-1])


def swings(q):
    """How much a path turns in all, left and right added (rad), its headings read over a metre."""
    q, _ = evenly(np.asarray(q, float))
    k = max(1, int(round(1.0 / STEP)))
    v = q[k:] - q[:-k]
    return float(np.abs(np.diff(np.unwrap(np.arctan2(v[:, 1], v[:, 0])))).sum()) if len(v) > 1 else 0.0


def shape_faults(q, length):
    """Which of SHAPES a path's points (each STEP m) show."""
    out = set()
    k = max(1, int(round(1.0 / STEP)))       # (headings over a metre: a cubic's own points are finer than its bend)
    if len(q) < 3 * k + 2 or length < 3.0:
        return out
    v = q[k:] - q[:-k]
    h = np.unwrap(np.arctan2(v[:, 1], v[:, 0]))
    turned = h[k:] - h[:-k]
    if np.abs(turned).max() / 1.0 > 1.0 / KINK_R:
        out.add("kink")
    # (the most it turns left and then right, or right and then left)
    back = max(float((np.maximum.accumulate(h) - h).max()), 0.0), max(float((h - np.minimum.accumulate(h)).max()), 0.0)
    d = q[-1] - q[0]
    chord = float(np.hypot(*d))
    # (two ends that lie aside of each other need an S: their headings to the same side of the way between them)
    off = [(float(x) - math.atan2(d[1], d[0]) + math.pi) % (2 * math.pi) - math.pi for x in (h[0], h[-1])]
    need = 1.5 * min(abs(off[0]), abs(off[1])) if off[0] * off[1] > 0 else 0.0
    if min(back) > math.radians(SWING) + need:
        out.add("s-bend")
    ang = abs(float(h[-1] - h[0]))
    arc = chord * (ang / 2 / math.sin(ang / 2) if 0.05 < ang < 3.0 else 1.0)
    if ang < 2.6 and chord > 3.0 and length > DETOUR * arc:
        out.add("detour")
    return out


def check(lines, surface, tracks=None, platforms=(), skip=()):
    """Per path the faults that hold, {path: {fault: (x, y)}}, and the paths looked at. lines: the paths' points (None:
    no line); surface: `at(x, y)` and `covers(x, y)`; tracks: the tracks' tree; platforms: polygons; skip: the paths not looked at (off the ground)."""
    out, seen, pts, owner, where = {}, [], [], [], []
    for c, q in enumerate(lines):
        if q is None or c in skip or len(q) < 2:
            continue
        e, length = evenly(np.asarray(q, float))
        if length < 2 * END + STEP:
            continue
        seen.append(c)
        t = np.gradient(e, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        r = np.stack([t[:, 1], -t[:, 0]], axis=1) * SIDE
        where.append((c, len(e), length, e))
        pts += [e, e + r, e - r]
        owner.append(len(e))
    if not seen:
        return out, seen
    X = np.concatenate(pts)
    cell = np.concatenate([surface.at(X[a:a + 200000, 0], X[a:a + 200000, 1]) for a in range(0, len(X), 200000)])
    known = np.concatenate([covers(surface, X[a:a + 200000]) for a in range(0, len(X), 200000)])
    off = known & ((cell & ROADISH) == 0)
    walk = off & ((cell & WALK) > 0)
    other = np.flatnonzero(off & ~walk)
    if len(other) and tracks is not None:
        near, _ = tracks.query(shapely.points(X[other]), predicate="dwithin", distance=BODY)
        off[other[np.unique(near)]] = False
    island = off & ~walk
    plat = np.zeros(len(X), bool)
    if len(platforms):
        hit, _ = shapely.STRtree(np.asarray(platforms, dtype=object)).query(shapely.points(X), predicate="intersects")
        plat[np.unique(hit)] = True
        plat &= (cell & ROADISH) == 0
    # (is the survey there: a road cell by either end)
    ring = np.asarray([(r * math.cos(t), r * math.sin(t)) for r in (0.0, REACH / 2, REACH) for t in np.arange(8) * math.pi / 4])
    ends_ = np.asarray([e[i] for _, _, _, e in where for i in (0, -1)])
    by = (ends_[:, None] + ring[None]).reshape(-1, 2)
    there = ((surface.at(by[:, 0], by[:, 1]) & (ROADISH | WALK)) > 0).reshape(len(where), 2, len(ring)).any(axis=2).all(axis=1)
    a, looked = 0, []
    for (c, n, length, e), surveyed in zip(where, there):
        m, sides = slice(a, a + n), (slice(a + n, a + 2 * n), slice(a + 2 * n, a + 3 * n))
        a += 3 * n
        if not known[m].all() or island[m].mean() > UNKNOWN:
            continue
        looked.append(c)
        s = np.linspace(0, length, n)
        body = (s > END) & (s < length - END)
        got = {}
        for name, mask in (("a sidewalk", walk), ("an island or green", island))[:2 if surveyed else 1]:
            on = mask[m] & body
            if runs(on) * STEP >= RUN:
                got["middle over " + name] = e[np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
            else:
                for side in sides:
                    on = mask[side] & body
                    if runs(on) * STEP >= SIDE_RUN:
                        got["side over " + name] = X[side][np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
        on = plat[m] & body
        if runs(on) * STEP >= RUN:
            got["over a stop's platform"] = e[np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
        ends = off[m] & ~body
        if ends.any() and surveyed:
            got["lane's end off the road"] = e[np.flatnonzero(ends)[0]]
        for name in shape_faults(e, length):
            got[name] = e[n // 2]
        if got:
            out[c] = {k: (round(float(v[0]), 1), round(float(v[1]), 1)) for k, v in got.items()}
    return out, looked


def covers(surface, q):
    if hasattr(surface, "covers"):
        return surface.covers(q[:, 0], q[:, 1])
    i, j = np.floor(q[:, 0] / surface.cell).astype(int), np.floor(q[:, 1] / surface.cell).astype(int)
    key = i * 100000 + j
    have = np.asarray(sorted(a * 100000 + b for a, b in surface.sq))
    at = np.clip(np.searchsorted(have, key), 0, max(len(have) - 1, 0))
    return have[at] == key if len(have) else np.zeros(len(q), bool)


def tally(faults, seen, junction_of, lines_of, places=40, beyond=None):
    """The counts of `check`: all, those on the tram network, per line, and the tram network's places. junction_of: {path:
    junction}; lines_of: {junction: its lines}; beyond: the junctions read beyond the network (`read_beyond`), a row of their own."""
    def row(paths):
        n = Counter(k for c in paths for k in faults.get(c, ()))
        return {"paths": len(paths), "with an obstacle's fault": sum(bool(set(faults.get(c, ())) & set(OBSTACLES)) for c in paths),
                "with a shape's fault": sum(bool(set(faults.get(c, ())) & set(SHAPES)) for c in paths), **{k: n[k] for k in KINDS}}
    tram = [c for c in seen if lines_of.get(junction_of.get(c))]
    per = defaultdict(list)
    for c in tram:
        for x in lines_of[junction_of[c]]:
            per[x].append(c)
    spots = defaultdict(list)
    for c in tram:
        for k, (x, y) in faults.get(c, {}).items():
            spots[k].append([c, x, y])
    return {"all junctions": row(seen), "junctions on the tram network": row(tram),
            **({"junctions read beyond it": row([c for c in seen if junction_of.get(c) in beyond])} if beyond is not None else {}),
            "per line": {x: row(v) for x, v in sorted(per.items(), key=lambda t: (len(t[0]), t[0]))},
            "places on the tram network, the first of each": {k: v[:places] for k, v in sorted(spots.items())}}


def field(surface, tracks, x0, y0, nx, ny):
    """Per cell of GRID m from (x0, y0) the m to the nearest place no car drives on: off the road, a track's body apart;
    where the survey has no square, everything is free."""
    from scipy.ndimage import distance_transform_edt
    X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * GRID, y0 + (np.arange(ny) + 0.5) * GRID)
    q = np.stack([X.ravel(), Y.ravel()], axis=1)
    free = (surface.at(q[:, 0], q[:, 1]) & ROADISH) > 0
    free |= ~covers(surface, q)
    if tracks is not None and not free.all():
        # (the cells a track passes, and those within BODY of them: a query a cell of kilometre-long tracks took nine tenths
        # of the time)
        box = shapely.box(x0 - BODY, y0 - BODY, x0 + nx * GRID + BODY, y0 + ny * GRID + BODY)
        m = int(math.ceil(BODY / GRID))
        rail = np.ones((ny + 2 * m, nx + 2 * m), bool)
        for i in tracks.query(box, predicate="intersects").tolist():
            g = shapely.segmentize(shapely.intersection(tracks.geometries[i], box), GRID / 2)
            p = np.floor((shapely.get_coordinates(g) - (x0, y0)) / GRID).astype(int) + m
            p = p[(p >= 0).all(axis=1) & (p[:, 0] < nx + 2 * m) & (p[:, 1] < ny + 2 * m)]
            rail[p[:, 1], p[:, 0]] = False
        if not rail.all():
            free |= (distance_transform_edt(rail)[m:m + ny, m:m + nx] * GRID <= BODY).ravel()
    return distance_transform_edt(np.pad(free.reshape(ny, nx), 1, mode="edge"))[1:-1, 1:-1] * GRID if not free.all() else np.full((ny, nx), 99.0)


def cheapest(D, a, b):
    """The cells of the cheapest way from cell a to cell b (row, column): a metre costs 1 where a car has WANT m of room, more
    nearer to a kerb, BLOCKED times as much off the road."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    ny, nx = D.shape
    cost = np.where(D <= 0, BLOCKED, 1 + 4 * np.clip(WANT - D, 0, None) ** 2)
    ids = np.arange(ny * nx).reshape(ny, nx)
    rows, cols, w = [], [], []
    for di, dk in ((0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (1, -2), (2, -1)):
        ka, kb = max(0, -dk), nx - max(0, dk)
        u, v = ids[:ny - di, ka:kb], ids[di:, ka + dk:kb + dk]
        rows.append(u.ravel()), cols.append(v.ravel())
        w.append(((cost[:ny - di, ka:kb] + cost[di:, ka + dk:kb + dk]) / 2 * GRID * math.hypot(di, dk)).ravel())
    G = coo_matrix((np.concatenate(w), (np.concatenate(rows), np.concatenate(cols))), shape=(ny * nx, ny * nx)).tocsr()
    s, t = int(ids[a]), int(ids[b])
    _, before = dijkstra(G, directed=False, indices=s, return_predecessors=True)
    out = [t]
    while out[-1] != s:
        k = int(before[out[-1]])
        if k < 0:
            return None
        out.append(k)
    k = np.asarray(out[::-1])
    return np.stack([k // nx, k % nx], axis=1)


def way_round(p0, t0, p1, t1, surface, tracks=None, room=2.0, rounds=80):
    """A path from p0 (heading t0) to p1 (heading t1) round what stands between: the cheapest way over the road's cells
    (`cheapest`), drawn smooth like a bent rod that keeps KEEP m off the kerbs, as knots [(point, handle in, handle out)]
    PIECE m apart (tools/city_lanes.py `knotted`). None where there is none."""
    a, b = p0 + t0 * room, p1 - t1 * room
    lo, hi = np.minimum(p0, p1) - AROUND, np.maximum(p0, p1) + AROUND
    nx, ny = (int(math.ceil(v / GRID)) for v in hi - lo)
    D = field(surface, tracks, lo[0], lo[1], nx, ny)

    def cell(p):
        return min(ny - 1, max(0, int((p[1] - lo[1]) / GRID))), min(nx - 1, max(0, int((p[0] - lo[0]) / GRID)))
    got = cheapest(D, cell(a), cell(b))
    if got is None:
        return None
    mid = lo + (got[:, ::-1] + 0.5) * GRID
    q, length = evenly(np.concatenate([[p0, a], mid[1:-1] if len(mid) > 2 else mid[:0], [b, p1]]), 1.0)
    n = len(q)
    if n < 6:
        return None
    # (the ends' own points stay on the lanes' headings)
    held = np.zeros(n, bool)
    held[[0, 1, -2, -1]] = True
    h = length / (n - 1)
    q[1], q[-2] = p0 + t0 * h, p1 - t1 * h
    B = np.zeros((n - 2, n))
    i = np.arange(n - 2)
    B[i, i], B[i, i + 1], B[i, i + 2] = 1, -2, 1
    K = B.T @ B * 6.0 + np.eye(n)
    f = np.flatnonzero(~held)
    inv = np.linalg.inv(K[np.ix_(f, f)])
    fixed = K[np.ix_(f, np.flatnonzero(held))] @ q[held]
    gy, gx = np.gradient(D, GRID)
    for _ in range(rounds):
        r = np.clip(((q[f, 1] - lo[1]) / GRID).astype(int), 0, ny - 1)
        c = np.clip(((q[f, 0] - lo[0]) / GRID).astype(int), 0, nx - 1)
        push = np.clip(KEEP + 0.3 - D[r, c], 0, 1.0)[:, None] * np.stack([gx[r, c], gy[r, c]], axis=1)
        new = inv @ (q[f] + push - fixed)
        still = np.abs(new - q[f]).max() < 0.005
        q[f] = new
        if still:
            break
    q, length = evenly(q, 0.5)
    k = np.round(np.linspace(0, len(q) - 1, max(2, int(round(length / PIECE)) + 1))).astype(int)
    t = np.gradient(q, axis=0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    t[0], t[-1] = t0, t1
    s = length / (len(k) - 1) / 3
    return [(q[j], None if m == 0 else t[j] * s, None if m == len(k) - 1 else t[j] * s) for m, j in enumerate(k)]
