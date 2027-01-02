# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram routes of the pinned timetable over the city's track graph (#715 step 2; docs/decisions/2026-11-29-city-data-model.md §2).

    python -P -E tools/graph_routes.py              # data/city.routes.json
    python -P -E tools/graph_routes.py --limit 5    # the first five shapes only (timing, trying)

Every shape the timetable's tram trips run on (GTFS `shape_id`, day and night lines, regular and diverted: the
game's time picks the trips, the record's "timetable's state") is a route: its points matched over the graph's
edges as they are drawn (`di_network.Match`, the hidden Markov model each line's build matches its route with, here
over data/city.graph.json's drawn edges, never against the way trams run on an edge: data/city.speeds.json), with
pieces off the network where the graph has no track under the shape.

A route: `route` (the line's number), `route_id`, `direction`, `shape`, `trips` (how many run on it), `edges`
[[edge, dir, from, to], ...] in order (`dir` 1 from the edge's first node to its second, -1 back; `from`, `to` in metres
along the edge from its first node), `off` [[x, y, metres], ...] (where it left the network, and how far it ran off),
`length` (m), `stops` [[GTFS stop ID, s, metres aside], ...] of its most common trip's stop pattern: s along the route
where the tram's front stops, beside the stop's sign (data/city.stops.json's stop point in data/city.platforms.json, as
city_placement.py places it), else STOP_AHEAD past the timetable's point; metres aside, the timetable's point off the
route (#1241). A route starts (ends) at its timetable shape's ends, reaching back (on) to its first (last) stop's sign
where that stands beyond them, and a route whose loop leaves it by a switch it passed just before its end ends on the
loop's leg (`ends`; Vysočanská's 31, matched onto the straight one).
`turn` [start, end] (a covered route): how a tram turns there between this route and another meeting it at that stop's
name (`ends`; the maintainer, #937, #940): "loop", going on never reversing (round the nearest loop back, `turnM` the
metres); "depot", a pull-in (pull-out) run on into (out of) a depot near it, which turns the tram (`turnM` the metres); "triangle",
backing into the starting stop and driving off forward (Zvonařka: a single-direction tram, with
reversing); "single", a single track's end left driving the other way (Libuš, Pankrác: a bidirectional tram only); null
where no route meets it there.
The file's `frame`, `depots`, `signs` and `loops` are what the page's matcher reads (#1017, src/routeMatch.js: another
timetable's shapes matched in the page as here): lat/lon to the city frame (frame_fit), the depots' tracks' edges
(depot_edges), each stop's sign {stop ID: [edge, m, x, y]} (stop_signs) and the loop tracks (loop_tracks, city frame).
Its `status`: "covered"; "no track for N m at (x, y)" for its longest piece off the network of GAP m or more; or
"no connection at (x, y)" where its next edge does not continue the last through one of the graph's passes (DI's network
has no switch where the trams turn: 7 places on 2026-11-29). #715: a route the graph does not cover is listed with its
reason.
"""
import argparse
import csv
import io
import json
import math
import os
import sys
import time
import zipfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
from atomic import replacing  # noqa: E402
import sources  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GTFS = os.path.join(ROOT, "raw", "PID_GTFS.zip")
OUT = os.path.join(ROOT, "data", "city.routes.json")
GAP = 50.0  # m: a route off the network for a piece this long has no track there (DI's districts left out: Praha 15's
           # 1.6 km at Hostivař, Slivenec's 330-370 m). Shorter pieces are the shape's drawing, not missing track: 2,328
           # pieces of 4-20 m at 100 places, where a shape runs 4-7 m beside the tracks along the street or to a stop's pole


PULL_IN, PULL_OUT = "8", "7"   # PID's `trip_operation_type` in stop_times.txt: 8 zátah, the stops after a trip leaves its
                               # regular route for the depot (the apps' "zatahující spoj", *7); 7 výjezd, the stops before it
                               # joins it from the depot; 1 regular; 9 and 10 runs off the route or to another line
                               # (pid.cz/o-systemu/opendata, the maintainer on #940)


def gtfs():
    """The tram routes' shapes: {shape_id: {route_id, route, direction, trips, stops (the most common pattern),
    pullIn, pullOut (the share of its trips ending in a pull-in to a depot, starting in a pull-out from one)}}, every
    shape's points, every stop's place (lat, lon)."""
    z = zipfile.ZipFile(GTFS)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))  # noqa: E731
    routes = {r["route_id"]: r for r in rd("routes.txt") if r["route_type"] == "0"}
    trips = {t["trip_id"]: t for t in rd("trips.txt") if t["route_id"] in routes}
    pattern = defaultdict(list)
    for r in rd("stop_times.txt"):
        if r["trip_id"] in trips:
            pattern[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"], r.get("trip_operation_type", "")))
    by_shape = defaultdict(list)
    for tid, t in trips.items():
        by_shape[t["shape_id"]].append(tid)
    out = {}
    for sid, tids in by_shape.items():
        t0 = trips[tids[0]]
        rows = [sorted(pattern[t]) for t in tids]
        pats = Counter(tuple(s for _, s, _ in r) for r in rows)
        out[sid] = {"route_id": t0["route_id"], "route": routes[t0["route_id"]]["route_short_name"],
                    "direction": int(t0["direction_id"] or 0), "trips": len(tids), "stops": list(pats.most_common(1)[0][0]),
                    "pullIn": round(sum(r[-1][2] == PULL_IN for r in rows) / len(rows), 2),
                    "pullOut": round(sum(r[0][2] == PULL_OUT for r in rows) / len(rows), 2)}
    pts = defaultdict(list)
    for r in rd("shapes.txt"):
        if r["shape_id"] in out:
            pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
    stops = {r["stop_id"]: (float(r["stop_lat"]), float(r["stop_lon"])) for r in rd("stops.txt") if r["stop_lat"]}
    return out, {k: [(la, lo) for _, la, lo in sorted(v)] for k, v in pts.items()}, stops


def edge_map(net, g):
    """{network edge: (graph edge, flipped)} of the edges the graph holds. The graph numbers its nodes by their places
    and its edges by their nodes (tools/track_graph.py; no two edges share a pair of nodes), so the map follows from the
    nodes' places (`nodes.di`, mm; `nodes.xy` in a file without it): the network's nodes at the graph's places, numbered as the graph numbers them. An
    edge the graph left out (a funicular's, track_graph.funicular, #988) has a node the graph lacks and no entry; the
    graph's numbering moved with those nodes, and the batch's rebuild stopped on it (2026-12-03). A KeyError: the graph
    is of another network. A node may stand 1 mm off its place in the graph, where no other node stands on it: the graph
    in use can be older than a change of the last digit of a crossing's place (#1618: one node of 1,846)."""
    mm = lambda v: int(round(v * 1000))  # noqa: E731
    xy = g["nodes"].get("di") or g["nodes"]["xy"]   # (`di`: the network's places; `xy` is the node as drawn, #1220)
    places = {(xy[2 * i], xy[2 * i + 1]) for i in range(len(xy) // 2)}
    own = {n: (mm(net.nodes[n]["xy"][0]), mm(net.nodes[n]["xy"][1])) for ed in net.edges.values() for n in (ed["a"], ed["b"])}
    free = places - set(own.values())
    near = lambda p: next((q for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (q := (p[0] + dx, p[1] + dy)) in free), p)  # noqa: E731
    at = {n: p if p in places else near(p) for n, p in own.items()}.get
    used = sorted(n for n in own if at(n) in places)
    num = {n: i for i, n in enumerate(sorted(used, key=lambda n: (*at(n), n)))}
    if len(num) != len(xy) // 2:
        raise KeyError(f"the graph's {len(xy) // 2} nodes are not the network's {len(num)} at their places")
    index = {(a, b): i for i, (a, b) in enumerate(zip(g["edges"]["a"], g["edges"]["b"]))}
    out = {}
    for e, ed in net.edges.items():
        if ed["a"] not in num or ed["b"] not in num:
            continue   # (an edge the graph left out)
        a, b = num[ed["a"]], num[ed["b"]]
        out[e] = (index[(min(a, b), max(a, b))], a > b)
    if len(out) != len(index):
        raise KeyError(f"{len(index) - len(out)} of the graph's edges are none of the network's")
    return out


def network_on_graph(g):
    """DI's network (di_network.load_network) with its edges' lines as the graph draws them, and the map from its edges
    to the graph's (edge_map)."""
    from shapely.geometry import LineString
    import di_network
    net = di_network.load_network()
    to_graph = edge_map(net, g)
    for e, (i, flip) in to_graph.items():
        pts = track_graph.edge_points(g, i)
        net.edges[e]["line"] = LineString(pts[::-1] if flip else pts)
    return net, to_graph


def on_network(edges, net, g, to_graph):
    """A route's edges as the graph numbers them ([[graph edge, dir, from, to], ...], metres along the graph's drawn edge
    from its first node) as pieces over DI's network [(edge, dir, t0, t1)], t along the network's own line as
    di_network.Match gives them: scaled by the two lines' lengths, as di_network.Drawn.piece scales the other way, and
    held to the line (a route's metres are rounded to the centimetre: an end at -0.003 m is read by shapely from the
    line's far end, and line 17's path ran a 1,968 m chord across Troja so)."""
    from shapely.geometry import LineString
    back = {i: (e, flip) for e, (i, flip) in to_graph.items()}
    out = []
    for i, d, a, b in edges:
        e, flip = back[i]
        L = net.edges[e]["line"].length
        f = L / (LineString(track_graph.edge_points(g, i)).length or 1.0)
        a, b = min(max(a * f, 0.0), L), min(max(b * f, 0.0), L)
        if flip:
            d, a, b = -d, L - a, L - b
        out.append((e, d, a, b))
    return out


def to_graph_pieces(pieces, ends, net, g, to_graph):
    """A route's pieces over DI's network [(edge, dir, t0, t1)] (or ('off', points)), with the route position where each
    ends along the line's drawn path (di_network.Drawn.route), as the graph numbers them: [[graph edge, dir, from, to, s0,
    s1], ...], metres along the graph's drawn edge from its first node and along the line's path (on_network's inverse;
    #715 step 2: a line's lists at `s` read from the edges). A piece off the network is left out."""
    out, s0 = [], 0.0
    for p, s1 in zip(pieces, ends):
        if p[0] != "off":
            e, d, a, b = p
            i, flip = to_graph[e]
            L = net.edges[e]["line"].length or 1.0
            f = edge_length(g, i) / L
            if flip:
                d, a, b = -d, L - a, L - b
            out.append([i, 1 if d > 0 else -1, round(a * f, 3), round(b * f, 3), round(s0, 3), round(s1, 3)])
        s0 = s1
    return out


def joined(routes, g, oneway, bound=2000.0):
    """The routes of several shapes run one after another (a vehicle's run: line 9 continuing as line 10) as one list
    of edges: each next one from where the graph's shortest way reaches its start from the last one's end (a turning
    loop between them). None where the graph has no way within `bound` m."""
    lengths = [edge_length(g, i) for i in range(len(g["edges"]["a"]))]
    passes = passes_of(g)
    out = [list(p) for p in routes[0]]
    for nxt in routes[1:]:
        e, d, _, t = out[-1]
        f, fd, u, _ = nxt[0]
        if f == e and fd == d and (u - t) * d >= -1.0:
            out[-1][3] = nxt[0][3]
            out += [list(p) for p in nxt[1:]]
            continue
        w = shortest_way(lengths, passes, oneway, e, d, t, f, fd, u, bound)
        if w is None:
            return None
        way = w[1]
        out[-1][3] = way[0][3]
        out += [list(p) for p in way[1:-1]]
        out += [[f, fd, way[-1][2], nxt[0][3]]] + [list(p) for p in nxt[1:]]
    return out


def edge_length(g, i):
    from shapely.geometry import LineString
    return LineString(track_graph.edge_points(g, i)).length


AT_NODE = 0.05  # m: a piece reaching this near its edge's end ends at the node


def breaks(lengths, passes, edges):
    """[(index of the piece, its edge, the next piece's edge)] where the next piece does not continue the last: on the
    same edge, or at the node the last left by through a pass. `lengths`: each graph edge's length; `passes`:
    {(edge, end): {(edge, end), ...}}."""
    out = []
    for k, ((e, d, t0, t1), (f, d2, u0, u1)) in enumerate(zip(edges, edges[1:])):
        if f == e and abs(u0 - t1) < 1.0:
            continue
        end = 1 if t1 >= lengths[e] - AT_NODE else 0 if t1 <= AT_NODE else None
        start = 0 if u0 <= AT_NODE else 1 if u0 >= lengths[f] - AT_NODE else None
        if end is not None and start is not None and (f, start) in passes.get((e, end), ()):
            continue
        out.append((k, e, f))
    return out


REPAIR = (150.0, 300.0, 500.0)  # m before and after a break where the way round it starts and ends, tried in turn
REPAIR_FIT = 0.05, 15.0         # the way may differ from the shape between the same points by this share, at least this


def shortest_way(lengths, passes, oneway, e, d, t, f, fd, u, bound):
    """The shortest way over the passes from t m along edge e running in direction d (1 from its first node) to u m
    along f running in fd, never against the way trams run (`oneway` per graph edge): (metres, [[edge, dir, from, to], ...])
    or None within `bound` m."""
    import heapq
    end0 = 1 if d > 0 else 0
    heap, seen = [((lengths[e] - t) if d > 0 else t, e, end0, ((e, d, t, lengths[e] if d > 0 else 0.0),))], set()
    while heap:
        dist, x, end, trail = heapq.heappop(heap)
        if (x, end) in seen or dist > bound:
            continue
        seen.add((x, end))
        for (y, yend) in passes.get((x, end), ()):
            yd = 1 if yend == 0 else -1
            if oneway[y] and oneway[y] != yd:
                continue
            if y == f and yd == fd:
                return dist + (u if fd > 0 else lengths[f] - u), [list(p) for p in trail] + [[f, fd, 0.0 if fd > 0 else lengths[f], u]]
            heapq.heappush(heap, (dist + lengths[y], y, 1 - yend, trail + ((y, yd, 0.0 if yd > 0 else lengths[y], lengths[y] if yd > 0 else 0.0),)))
    return None


def _at(edges, s):
    acc = 0.0
    for k, (e, d, t0, t1) in enumerate(edges):
        run = abs(t1 - t0)
        if acc + run >= s:
            return k, t0 + (s - acc) * (1 if t1 >= t0 else -1)
        acc += run
    return len(edges) - 1, edges[-1][3]


def repair(edges, shape, lines, lengths, passes, oneway):
    """A route's breaks mended where the graph has the way (the maintainer's rule from the OSM tracks at Strossmayerovo
    náměstí, #715: match the shortest way between points outside the junction): from REPAIR m before a break to REPAIR m
    after it, the graph's shortest way, if as long as the shape between the same points within REPAIR_FIT. A shape drawn
    along the straight track while the turning one runs beside it (Chotkova, 170 m), or 8 m off the outer track through
    a junction (Štefánikův most), left the matcher off the network. Returns the mended edges and how many were mended."""
    mended = 0
    for _ in range(20):
        cut = breaks(lengths, passes, edges)
        if not cut:
            break
        k = cut[0][0]
        s_gap = sum(abs(p[3] - p[2]) for p in edges[:k + 1])
        total = sum(abs(p[3] - p[2]) for p in edges)
        done = False
        for reach in REPAIR:
            kb, tb = _at(edges, max(0.0, s_gap - reach))
            ka, ta = _at(edges, min(total, s_gap + reach))
            if kb > k or ka <= k:
                continue
            pb, pa = lines[edges[kb][0]].interpolate(tb), lines[edges[ka][0]].interpolate(ta)
            want = abs(shape.project(pa) - shape.project(pb))
            w = shortest_way(lengths, passes, oneway, edges[kb][0], edges[kb][1], tb, edges[ka][0], edges[ka][1], ta,
                             want * (1 + REPAIR_FIT[0]) + REPAIR_FIT[1])
            if w and abs(w[0] - want) <= max(REPAIR_FIT[1], REPAIR_FIT[0] * want):
                way = [[e, d, round(a, 2), round(b, 2)] for e, d, a, b in w[1]]
                edges = edges[:kb] + [[edges[kb][0], edges[kb][1], edges[kb][2], way[0][3]]] + way[1:-1] +                     [[edges[ka][0], edges[ka][1], way[-1][2], edges[ka][3]]] + edges[ka + 1:]
                mended += 1
                done = True
                break
        if not done:
            break
    return edges, mended


TURN_BOUND = 5000.0  # m: the way on from a route's end to the next route's start, round the nearest loop back: a
                     # variant ending at a stop with no loop near it runs on to one (diverted to Plzeňka, the trams turn
                     # at Smíchovské nádraží; Dvorce: the maintainer, #940)
JOIN_WITHIN = 300.0  # m of the next route's start where the tram may join it: a loop's two tracks between the same
                     # switches, the arriving shape matched onto the outer, the departing one onto the inner (Bílá Hora:
                     # the tram joins it 42 m on, at the switch out)
LEAVE_WITHIN = 50.0  # m before a route's end where the tram may take the other way at a switch: the arriving shape matched
                     # onto the wrong leg of the last switch (Výstaviště: onto the westbound track into the Planetárium
                     # stub, 3 m past the switch where the loop's track leaves; the maintainer, #940: a regular loop)
FORWARD = 300.0      # m a tram runs on from a route's end before it may stop and back
BACK = 250.0         # m it backs: out of a single track's end, or into a triangle's starting stop (Zvonařka)
NEAR_LOOP = 1500.0   # m: a way round this short is the terminus's own loop; longer, a depot nearer than it turns the tram
DEPOT_REACH = 2000.0  # m from a pull-in's end into a depot's tracks (from them to a pull-out's start), for `turnM`: the run
                      # goes on into the depot, which has a loop or another way to turn of its own, and needs no terminus
                      # outside (the maintainer, #940)
REST_NEAR = 4.0      # m: a resting place's track (data/truth.json loopTracks) lies this near its point
PAIR_NEAR = 500.0     # m between an end and a start of any line that meet where neither name nor line pairs them
PAIR_SHARE = 0.5      # a line turning at a stop on its regular route arrives and leaves again about as often: the fewer
                      # trips at least this share of the more (Kobylisy 214 in, Březiněveská 208 out; Starý Hloubětín's
                      # 32 pull-outs of line 12 against its 2 trips into Vozovna Hloubětín)
KINDS = ("loop", "depot", "triangle", "single")  # (the better first: what a single-direction tram can do, then what it cannot)


def stop_names():
    """{GTFS stop ID: its name}."""
    with zipfile.ZipFile(GTFS) as z:
        return {r["stop_id"]: r["stop_name"] for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig"))}


def way_on(lengths, passes, oneway, a, b, bound=TURN_BOUND, how=None):
    """The metres a tram runs, never reversing, from route a's end onto route b within JOIN_WITHIN m of b's start
    ([[edge, dir, from, to], ...] each): ahead of a's end on the same edge, already on a's way the same way (0), or over
    the passes, from a's end or from a switch it passed within LEAVE_WITHIN m before it; None where it cannot. `how`, a
    dict, gets the best way's `keep` (a's pieces up to the switch it leaves by; len(a): from a's end) and `way` (its
    pieces from there; the metres are counted from there)."""
    e, d, _, t = a[-1]
    froms, back = [(e, d, t, len(a))], abs(t - a[-1][2])
    for k in range(len(a) - 2, -1, -1):   # (the ends of a's pieces before its last, the nearest first)
        if back > LEAVE_WITHIN:
            break
        x, xd, x0, x1 = a[k]
        froms.append((x, xd, x1, k + 1))
        back += abs(x1 - x0)
    acc, best = 0.0, None   # (the shortest of the ways onto b's pieces: the first one found ran 3.3 km round the streets
    for f, fd, u, u1 in b:  # at Depo Hostivař, onto b's start, where one of 400 m joined it 91 m on)
        if acc > JOIN_WITHIN:
            break
        if f == e and fd == d and (u - t) * d >= -1.0:
            return max(0.0, (u - t) * d)
        if any(x == f and xd == fd and min(x0, x1) - 1.0 <= u <= max(x0, x1) + 1.0 for x, xd, x0, x1 in a):
            return 0.0
        for x, xd, tx, keep in froms:
            w = shortest_way(lengths, passes, oneway, x, xd, tx, f, fd, u, bound if best is None else min(bound, best))
            if w is not None and (best is None or w[0] < best):
                best = w[0]
                if how is not None:
                    how.update(keep=keep, way=w[1])
        acc += abs(u1 - u)
    return best


def backed(lengths, passes, oneway, a, b, facing):
    """Whether a tram from route a's end, running on at most FORWARD m (the way trams run) and then backing at most BACK m
    (a backing move against the way trams run too), comes to route b's start moving b's way (`facing` 1: it then drives on
    with its back first, a single track's end, for a bidirectional tram only) or against it (-1: it backs into the starting
    stop and drives off forward, a triangle)."""
    e, d, _, t = a[-1]
    f, fd, u, _ = b[0]
    m = fd * facing
    free = [0] * len(lengths)
    stops = [(e, d, t)]   # (where it may stop to back: a's end, and each edge's far end it reaches)
    heap, seen = [((lengths[e] - t) if d > 0 else t, e, 1 if d > 0 else 0)], set()
    import heapq
    while heap:
        dist, x, end = heapq.heappop(heap)
        if (x, end) in seen or dist > FORWARD:
            continue
        seen.add((x, end))
        stops.append((x, 1 if end == 1 else -1, lengths[x] if end == 1 else 0.0))
        for (y, yend) in passes.get((x, end), ()):
            yd = 1 if yend == 0 else -1
            if not (oneway[y] and oneway[y] != yd):
                heapq.heappush(heap, (dist + lengths[y], y, 1 - yend))
    for x, xd, tx in stops:
        if x == f and -xd == m and (u - tx) * m >= -1.0:
            return True
        if shortest_way(lengths, passes, free, x, -xd, tx, f, m, u, BACK) is not None:
            return True
    return False


def turn_of(lengths, passes, oneway, a, b, bound=TURN_BOUND, how=None):
    """How a tram turns from route a's end onto route b: ("loop", metres), ("triangle", None), ("single", None) or None;
    `how` as way_on's."""
    m = way_on(lengths, passes, oneway, a, b, bound, how)
    if m is not None:
        return "loop", m
    for kind, facing in (("triangle", -1), ("single", 1)):
        if backed(lengths, passes, oneway, a, b, facing):
            return kind, None
    return None


def depot_edges(g, yards, near=3.0, share=0.5):
    """The graph's edges that are a depot's tracks: over `share` of their length within `near` m of `yards` (OSM's tram
    ways with service=yard, city frame lines)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    if not yards:
        return set()
    zone = unary_union([y.buffer(near) for y in yards])
    out = set()
    for i in range(len(g["edges"]["a"])):
        line = LineString(track_graph.edge_points(g, i))
        if line.length > 0 and line.intersection(zone).length >= share * line.length:
            out.add(i)
    return out


def osm_yards():
    """OSM's tram ways with service=yard (the depots' tracks), as city frame lines."""
    from shapely.geometry import LineString
    from geo import Frame
    import osm_local
    f, out = Frame(), []
    for w in osm_local.ways(lambda t: t.get("railway") == "tram" and t.get("service") == "yard"):
        x, y = f.xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
        out.append(LineString(list(zip(map(float, x), map(float, y)))))
    return out


def to_depot(lengths, passes, oneway, depots, e, d, t, bound=DEPOT_REACH):
    """The metres from t m along edge e running in direction d, never reversing, into a depot's track, or None."""
    import heapq
    if e in depots:
        return 0.0
    heap, seen = [((lengths[e] - t) if d > 0 else t, e, 1 if d > 0 else 0)], set()
    while heap:
        dist, x, end = heapq.heappop(heap)
        if (x, end) in seen or dist > bound:
            continue
        seen.add((x, end))
        for (y, yend) in passes.get((x, end), ()):
            yd = 1 if yend == 0 else -1
            if oneway[y] and oneway[y] != yd:
                continue
            if y in depots:
                return dist
            heapq.heappush(heap, (dist + lengths[y], y, 1 - yend))
    return None


def from_depots(lengths, passes, oneway, depots, bound=DEPOT_REACH):
    """{(edge, end): metres}: how far a tram runs out of the depots' tracks, never reversing, to enter each edge at that
    end (its far end, where the next edge begins), within `bound`."""
    import heapq
    heap, best = [], {}
    for x in depots:
        for end in (0, 1):
            heapq.heappush(heap, (0.0, x, end))
    while heap:
        dist, x, end = heapq.heappop(heap)
        if (x, end) in best or dist > bound:
            continue
        best[(x, end)] = dist
        for (y, yend) in passes.get((x, end), ()):
            yd = 1 if yend == 0 else -1
            if not (oneway[y] and oneway[y] != yd):
                heapq.heappush(heap, (dist + lengths[y], y, 1 - yend))
    return best


def loop_tracks(truth=None):
    """data/truth.json loopTracks as [{terminus, arrive, lines (set), points (city frame)}], one per track: where each
    line's trams rest in a terminus loop of several tracks (the maintainer, #940); `terminus` the stop name they leave
    from again, `arrive` the one they arrive at (the same unless the fact names another). A track's regular and diverted lines rest
    there alike (a diverted line ends at that terminus only while diverted); a line listed regular on one track and
    diverted on another rests on its regular one."""
    from geo import Frame
    path = truth or os.path.join(ROOT, "data", "truth.json")
    facts = json.load(open(path, encoding="utf-8")).get("loopTracks", {}).get("places", [])
    f, out = Frame(), []
    for x in facts:
        regular = {str(v) for t in x.get("tracks", ()) for v in t.get("lines", ())}
        for t in x.get("tracks", ()):   # (a place may give only crossings OSM lacks, tools/loop_rests.py)
            lines = {str(v) for v in t.get("lines", ())} | {str(v["line"]) for v in t.get("diverted", ())
                                                            if str(v["line"]) not in regular}
            # (not one of no line's own, another's overflow; nor one reached from another platform than the timetable's routes
            # end at: no way round from their ends passes it but by another lap; tools/loop_rests.py has both, #1608)
            if not lines or t.get("arrives"):
                continue
            out.append({"terminus": x["terminus"], "arrive": x.get("arrive", x["terminus"]), "lines": lines,
                        "points": [tuple(map(float, f.xy(la, lo))) for la, lo in t["at"]]})
    return out


def rest_way(lengths, passes, oneway, lines, tree, a, b, points, bound=TURN_BOUND):
    """The metres from route a's end to route b round a resting place: onto a track within REST_NEAR of one of `points`
    the way trams run there, and on from it onto b (way_on); the shortest, or None."""
    from shapely.geometry import Point
    e, d, _, t = a[-1]
    best = None
    for q in points:
        p = Point(q)
        for c in tree.query(p.buffer(REST_NEAR)):
            c = int(c)
            if lines[c].distance(p) > REST_NEAR:
                continue
            u = lines[c].project(p)
            for cd in ((oneway[c],) if oneway[c] else (1, -1)):
                if c == e and cd == d and (u - t) * d >= -1.0:
                    m1 = max(0.0, (u - t) * d)
                else:
                    w = shortest_way(lengths, passes, oneway, e, d, t, c, cd, u, bound)
                    if w is None:
                        continue
                    m1 = w[0]
                m2 = way_on(lengths, passes, oneway, [[c, cd, u, u]], b, bound)
                if m2 is not None and (best is None or m1 + m2 < best):
                    best = m1 + m2
    return best


def ends(routes, names, lengths, passes, oneway, bound=TURN_BOUND, depots=(), places=None, rests=(), lines=None):
    """Each covered route's `turn` [start, end] (the module's docstring) and, for a loop, `turnM` [start, end]: the
    metres round. Routes meet at a stop by its name (the arrival and departure platforms of a terminus have different
    IDs); an end no route meets so meets the same line's routes the other way, and one still without a way any route
    ending (starting) within PAIR_NEAR m of it (`places`: {stop ID: (x, y)}), after the depots; of the ways two routes
    meet the best counts (KINDS, the shorter loop). The timetable's pull-ins and pull-outs turn in the depot (`depots`:
    its tracks' edges); so does an end with no other way within DEPOT_REACH of one (Vinice: the first trips of the
    morning start there unmarked, the run from the depot ending before the first stop), and an unmarked one within
    DEPOT_REACH at a stop its line passes on its regular route and never turns at (`pulled`)."""
    ok = [r for r in routes if r["status"] == "covered" and r["edges"] and r["stops"]]
    last = lambda r: names.get(r["stops"][-1][0])  # noqa: E731
    first = lambda r: names.get(r["stops"][0][0])  # noqa: E731
    for r in ok:
        r["turn"], r["turnM"] = [None, None], [None, None]
    rank = lambda k, m: (KINDS.index(k[0]) if k else 9, m if m is not None else 0)  # noqa: E731

    def better(r, i, got):
        if got and rank(got, got[1]) < rank((r["turn"][i],) if r["turn"][i] else None, r["turnM"][i]):
            r["turn"][i], r["turnM"][i] = got[0], (round(got[1], 1) if got[1] is not None else None)
    left = {}   # (id(a): (metres, a, how) of a's shortest loop, where it leaves a by a switch before its end)

    def meet(pairs):
        for a, b in pairs:
            how = {}
            got = turn_of(lengths, passes, oneway, a["edges"], b["edges"], bound, how)
            better(a, 1, got)
            better(b, 0, got)
            if got and got[0] == "loop" and (id(a) not in left or got[1] < left[id(a)][0]):
                left[id(a)] = (got[1], a, how)
    meet((a, b) for a in ok for b in ok if a is not b and last(a) is not None and last(a) == first(b))
    # (where no route meets an end at that stop's name, the same line's routes the other way: the trams go on round the
    # nearest loop back, to a start of another name; line 17 arrives at Sídliště Modřany and leaves from Levského)
    alone = lambda r, i: not any(o is not r and (last(o) == first(r) if i == 0 else first(o) == last(r)) for o in ok)  # noqa: E731
    meet((a, b) for a in ok if alone(a, 1) for b in ok
         if b is not a and b.get("route") == a.get("route") and b.get("direction") != a.get("direction"))
    meet((a, b) for b in ok if alone(b, 0) for a in ok
         if a is not b and a.get("route") == b.get("route") and a.get("direction") != b.get("direction"))
    # (a pull-in ends in a depot and a pull-out starts in one, as the timetable marks them (PULL_IN, PULL_OUT): the depot
    # turns the tram; `turnM` the metres into it (out of it) where its tracks are known, within DEPOT_REACH)
    out = from_depots(lengths, passes, oneway, depots) if depots else {}
    passed = {}   # (each line's stops on its regular route: those its routes pass, neither first nor last, but for the runs
    for r in ok:  # into and out of depots, which pass a block loop's stops: Kobylisy B on the way into Vozovna Kobylisy)
        if r.get("pullIn", 0) < 0.5 and r.get("pullOut", 0) < 0.5:
            passed.setdefault(r.get("route"), set()).update(s[0] for s in r["stops"][1:-1])

    tally = {}    # ((line, direction, stop ID, 0 start or 1 end): the unmarked trips starting or ending there)
    for r in ok:
        for i in (0, 1):
            if r.get("pullIn" if i else "pullOut", 0) < 0.5:
                k = (r.get("route"), r.get("direction"), r["stops"][-1 if i else 0][0], i)
                tally[k] = tally.get(k, 0) + r.get("trips", 1)

    def pulled(r, i):
        # (the timetable leaves a pull-out unmarked where its first stop lies on the line's regular route, and a pull-in
        # where its last does: the maintainer, #940, line 12's and 37's first trips from Starý Hloubětín B out of Vozovna
        # Hloubětín. A line that turns there leaves again the other way from a stop of that name or one within PAIR_NEAR m
        # about as often (PAIR_SHARE): line 17 at Vozovna Kobylisy, and at Kobylisy, round the block to Březiněveská;
        # line 9 at Vozovna Motol round the depot's tracks to Hotel Golf, the terminus of a diversion on 31 Oct and
        # 1 Nov 2026, the maintainer, #940)
        s = r["stops"][-1 if i else 0][0]
        if s not in passed.get(r.get("route"), ()):
            return False
        mine = tally.get((r.get("route"), r.get("direction"), s, i), 0)
        for (ln, d, t, j), n in tally.items():
            if ln != r.get("route") or d == r.get("direction") or j == i:
                continue
            if (names.get(t) == names.get(s) or places and s in places and t in places
                    and math.dist(places[s], places[t]) <= PAIR_NEAR) and min(n, mine) >= PAIR_SHARE * max(n, mine):
                return False
        return True
    for r in ok:
        for i in (0, 1):
            marked = r.get("pullIn" if i == 1 else "pullOut", 0) >= 0.5
            if not marked and (r["turn"][i] is not None or not depots) and not (depots and pulled(r, i)):
                continue
            if marked:
                r["turn"][i], r["turnM"][i] = "depot", None
            if depots:
                if i == 1:
                    e, d, _, t = r["edges"][-1]
                    m = to_depot(lengths, passes, oneway, depots, e, d, t)
                else:
                    f, fd, u, _ = r["edges"][0]
                    if f in depots:
                        m = 0.0
                    else:   # (out of a depot's track to the node f is run from, then along f to the start)
                        k = 0 if fd > 0 else 1
                        m = min((out[p] for p in passes.get((f, k), ()) if p in out), default=None)
                        m = None if m is None else m + (u if fd > 0 else lengths[f] - u)
                if m is not None and m <= DEPOT_REACH:
                    r["turn"][i], r["turnM"][i] = "depot", round(m, 1)
    # (a line's trams rest in a loop of several tracks where data/truth.json loopTracks says: the way round between its
    # arrival and its next departure there passes the resting track, longer than the shortest or not)
    if rests and lines is not None:
        import shapely
        tree = shapely.STRtree(lines)
        for f in rests:
            arr = [a for a in ok if last(a) == f.get("arrive", f["terminus"]) and str(a.get("route")) in f["lines"]]
            dep = [b for b in ok if first(b) == f["terminus"] and str(b.get("route")) in f["lines"]]
            got = {}
            for a in arr:
                for b in dep:
                    m = rest_way(lengths, passes, oneway, lines, tree, a["edges"], b["edges"], f["points"], bound)
                    if m is not None:
                        for r, i in ((a, 1), (b, 0)):
                            got[(id(r), i)] = (r, i, min(m, got.get((id(r), i), (r, i, m))[2]))
            for r, i, m in got.values():
                r["turn"][i], r["turnM"][i] = "loop", round(m, 1)
    # (an end still without a way, and no depot near: any route ending (starting) near it, of any line: a block loop's two
    # stops, Kobylisy and Březiněveská 300 m on)
    if places:
        near = lambda s, t: s in places and t in places and math.dist(places[s], places[t]) <= PAIR_NEAR  # noqa: E731
        meet((a, b) for a in ok if a["turn"][1] is None for b in ok
             if b is not a and near(a["stops"][-1][0], b["stops"][0][0]))
        meet((a, b) for b in ok if b["turn"][0] is None for a in ok
             if a is not b and near(a["stops"][-1][0], b["stops"][0][0]))
    # (a route whose loop leaves it by a switch before its end ends on the leg the loop takes, as far past the switch
    # as it ran: its shape matched onto the other leg, the line on, #1241: Vysočanská's 31 on 2172, 8.6 m past the switch
    # into the loop, 2171; from there the way round ran on 2.2 km and back; `left` the metres moved)
    for m, a, how in left.values():
        k = how.get("keep", len(a["edges"]))
        if a["turn"][1] != "loop" or k >= len(a["edges"]) or a["turnM"][1] != round(m, 1):
            continue
        past = sum(abs(t - f) for _, _, f, t in a["edges"][k:])
        tail, run = [], 0.0
        for e, d, f, t in how["way"]:
            if run + abs(t - f) >= past:
                tail.append([e, d, f, round(f + d * (past - run), 2)])
                break
            tail.append([e, d, f, t])
            run += abs(t - f)
        a["edges"] = [list(x) for x in a["edges"][:k]] + [x for x in tail if abs(x[3] - x[2]) > AT_NODE]
        a["turnM"][1] = round(m - past, 1)
        a["left"] = round(past, 1)
    return ok


STOP_TRACK = 3.5   # m: a platform's own track lies this near its GTFS position (Depo Hostivař's A, B and C: 2.1-2.4 m)
RIGHT_REACH = 5.0  # m: a track with the platform on its right, in the way the tram runs, this far (a single-direction tram
                   # has its doors on the right; Sídliště Řepy's C lies 1.6 m left of one track and 4.2 m right of its own,
                   # the departure platforms side by side facing one way: the maintainer, #940)
ANCHOR_JOIN = 300.0  # m along the route where a start (end) moved to its platform's track rejoins it


def _heading(lines, piece, at_start):
    """The unit heading of a route piece at its start (or end), along the way it runs."""
    from shapely.geometry import Point  # noqa: F401
    e, d, t0, t1 = piece
    ln = lines[e]
    t = t0 if at_start else t1
    a, b = ln.interpolate(max(0.0, t - 1.0)), ln.interpolate(min(ln.length, t + 1.0))
    vx, vy = (b.x - a.x) * d, (b.y - a.y) * d
    n = math.hypot(vx, vy) or 1.0
    return vx / n, vy / n


def anchor_ends(edges, first, last, lines, lengths, passes, oneway, tree=None):
    """The route's edges with its start (end) on the track nearest its first (last) stop's platform, where the matcher
    put it on a parallel one: the maintainer, #940, by the platforms' letters, which say where each trip starts and ends
    in a loop of several tracks (Depo Hostivař: line 19 ends at C on the inner ring and leaves from B on the middle one,
    where the shape was matched onto the outer, A's). `first`, `last`: the platforms' points (city frame) or None. The
    platform's track is the nearest running the route's way with the platform on its right within RIGHT_REACH, else the
    nearest within STOP_TRACK; where it is not the route's own, the start moves there and the graph's shortest way from
    there joins the route within ANCHOR_JOIN; an end so to the platform's track."""
    from shapely.geometry import Point
    import shapely
    if not edges:
        return edges
    tree = tree or shapely.STRtree(lines)

    def candidates(p, heading):
        """[(0 on the right | 1 on the left, metres, edge, dir, at)] the platform's tracks, the best first."""
        out = []
        for c in tree.query(p.buffer(RIGHT_REACH)):
            c = int(c)
            dist = lines[c].distance(p)
            if dist > RIGHT_REACH:
                continue
            u = lines[c].project(p)
            a, b = lines[c].interpolate(max(0.0, u - 1.0)), lines[c].interpolate(min(lines[c].length, u + 1.0))
            dot = (b.x - a.x) * heading[0] + (b.y - a.y) * heading[1]
            d = 1 if dot > 0 else -1
            if oneway[c] and oneway[c] != d:
                continue
            vx, vy = (b.x - a.x) * d, (b.y - a.y) * d
            right = (p.x - a.x) * vy - (p.y - a.y) * vx > 0
            if not right and dist > STOP_TRACK:
                continue
            out.append((0 if right else 1, dist, c, d, u))
        return sorted(out)

    def better_than_own(cs, e):
        """The candidates ranked before the route's own track e (all of them where e is not one)."""
        out = []
        for x in cs:
            if x[2] == e:
                break
            out.append(x)
        return out
    if first is not None:
        p = Point(first)
        cs = better_than_own(candidates(p, _heading(lines, edges[0], True)), edges[0][0])
        if cs:
            best = None
            for _, _, c, d, u in cs:
                acc = 0.0
                for k, (f, fd, t0, t1) in enumerate(edges):
                    if acc > ANCHOR_JOIN:
                        break
                    w = shortest_way(lengths, passes, oneway, c, d, u, f, fd, t0, ANCHOR_JOIN)
                    if w and (best is None or w[0] + acc < best[0]):
                        best = (w[0] + acc, k, [list(q) for q in w[1]])
                    acc += abs(t1 - t0)
                if best:
                    break   # (the platform's nearest track that joins)
            if best:   # (the way's last piece runs on the route's piece k up to where k starts: one piece)
                _, k, way = best
                edges = [[e, d, round(a, 2), round(b, 2)] for e, d, a, b in way[:-1]] + \
                        [[edges[k][0], edges[k][1], round(way[-1][2], 2), edges[k][3]]] + [list(q) for q in edges[k + 1:]]
    if last is not None:
        p = Point(last)
        cs = better_than_own(candidates(p, _heading(lines, edges[-1], False)), edges[-1][0])
        if cs:
            best = None
            for _, _, c, d, u in cs:
                acc = 0.0
                for k in range(len(edges) - 1, -1, -1):
                    f, fd, t0, t1 = edges[k]
                    if acc > ANCHOR_JOIN:
                        break
                    w = shortest_way(lengths, passes, oneway, f, fd, t1, c, d, u, ANCHOR_JOIN)
                    if w and (best is None or w[0] + acc < best[0]):
                        best = (w[0] + acc, k, [list(q) for q in w[1]])
                    acc += abs(t1 - t0)
                if best:
                    break
            if best:   # (the way's first piece runs on from where the route's piece k ends: one piece)
                _, k, way = best
                edges = [list(q) for q in edges[:k]] + [[edges[k][0], edges[k][1], edges[k][2], round(way[0][3], 2)]] + \
                        [[e, d, round(a, 2), round(b, 2)] for e, d, a, b in way[1:]]
    return edges


def passes_of(g):
    out = defaultdict(set)
    p = g["passes"]
    for k in range(0, len(p), 4):
        out[(p[k], p[k + 1])].add((p[k + 2], p[k + 3]))
        out[(p[k + 2], p[k + 3])].add((p[k], p[k + 1]))
    return out


def _piece_points(lines, piece):
    from shapely.ops import substring
    e, d, t0, t1 = piece
    seg = substring(lines[e], min(t0, t1), max(t0, t1))
    c = list(seg.coords) if seg.geom_type == "LineString" else [seg.coords[0]]
    return c[::-1] if t0 > t1 else c


def one_way_match(oneway):
    """di_network.Match that never runs an edge against the way trams run on it (`oneway`: {network edge: 1 along its
    line, -1 against it, 0 both}). A GTFS shape wanders across the street: matched freely it crossed from one track of
    a double track to the other through 5 m off the network, mid-street (line 1, edges 1373 and 1374); build_line
    avoids that by matching the shape onto OSM's one-way tracks first."""
    import di_network

    class OneWay(di_network.Match):
        def _candidates(self, samples, heads):
            out = super()._candidates(samples, heads)
            return [{k: v for k, v in c.items() if not oneway.get(k[0]) or k[1] == oneway[k[0]]} for c in out]
    return OneWay


def route_of(net, to_graph, pts, matcher=None):
    """A shape's points (city frame) matched over the network: (edges as the graph numbers them, off pieces, the
    matched line, its length)."""
    import di_network
    m = (matcher or di_network.Match)(net, pts)
    edges, off = [], []
    for p in m.pieces:
        if p[0] == "off":
            ln = sum(math.dist(a, b) for a, b in zip(p[1], p[1][1:]))
            off.append([round(p[1][0][0], 1), round(p[1][0][1], 1), round(ln, 1)])
            continue
        e, d, t0, t1 = p
        i, flip = to_graph[e]
        L = net.edges[e]["line"].length
        if flip:
            d, t0, t1 = -d, L - t0, L - t1
        edges.append([i, 1 if d > 0 else -1, round(t0, 2), round(t1, 2)])
    return edges, off, m.points, m.length


STOP_AHEAD = 6.0   # m: without a sign the front stops this far past the timetable's point (tools/placement.py STOP_AHEAD)
SIGN_NEAR = 5.0    # m: a stop's sign place (on its track) this near the route lies on it
SIGN_LOOK = 150.0  # m along the route from the timetable's point where its sign is looked for (city_placement.py LOOK)
SIGN_REACH = 60.0  # m past a route's start (end) its first (last) stop's sign may stand (city_placement.py END_REACH)


def stop_signs(root=ROOT, build=None):
    """{stop ID: (edge, m, (x, y))}: each stop's sign on its track, data/city.stops.json's bound stop point in
    data/city.platforms.json (the survey's or the maintainer's sign, OSM's stop position; none where a rule placed it):
    where city_placement.py's stop_places puts the sign and its stop point (#1241)."""
    from shapely.geometry import LineString, Point
    rd = lambda n: json.load(open(os.path.join(root, "data", n), encoding="utf-8"))  # noqa: E731
    st, pf = rd("city.stops.json"), rd("city.platforms.json")
    if build is not None and (st["graph"] != build or pf["graph"] != build):
        sys.exit("data/city.stops.json or city.platforms.json is of another graph: tools/city_platforms.py first")
    g = rd("city.graph.json")
    lines, out = {}, {}
    for s in st["stops"]:
        p = pf["points"][s["point"]] if s.get("point") is not None else None
        if p is None or p.get("src") in (None, "rule"):
            continue
        e = p["edge"]
        if e not in lines:
            lines[e] = LineString(track_graph.edge_points(g, e))
        out[s["id"]] = (e, lines[e].project(Point(*p["on"])), tuple(p["on"]))
    return out


def to_signs(edges, first, last, lengths, passes, oneway):
    """The route's edges with its start moved back to its first stop's sign where that stands behind it, on its first
    edge or the one before, within SIGN_REACH m; its end on to its last stop's sign so (`first`, `last`: stop_signs'
    (edge, m, xy) or None). A route matched from the timetable's shape starts and ends at its points, which stand off the
    signs: Vysočanská's A 11 m past its sign (#1241)."""
    edges = [list(p) for p in edges]
    if first and edges:
        e, d, f, _ = edges[0]
        se, m, _ = first
        if se == e and 0 < (f - m) * d <= SIGN_REACH:
            edges[0][2] = round(m, 2)
        elif se != e:
            for y, yend in passes.get((e, 0 if d > 0 else 1), ()):
                yd = 1 if yend == 1 else -1   # (it runs y towards the node e starts at)
                run = (lengths[y] - m) if yd > 0 else m
                if y == se and not (oneway[y] and oneway[y] != yd) and run + abs(f - (0 if d > 0 else lengths[e])) <= SIGN_REACH:
                    edges[0][2] = round(0.0 if d > 0 else lengths[e], 2)   # (from e's first node, where y ends)
                    edges.insert(0, [y, yd, round(m, 2), round(lengths[y] if yd > 0 else 0.0, 2)])
                    break
    if last and edges:
        e, d, _, t = edges[-1]
        se, m, _ = last
        if se == e and 0 < (m - t) * d <= SIGN_REACH:
            edges[-1][3] = round(m, 2)
        elif se != e:
            for y, yend in passes.get((e, 1 if d > 0 else 0), ()):
                yd = 1 if yend == 0 else -1   # (it runs y away from the node e ends at)
                run = m if yd > 0 else (lengths[y] - m)
                if y == se and not (oneway[y] and oneway[y] != yd) and run + abs((lengths[e] if d > 0 else 0) - t) <= SIGN_REACH:
                    edges[-1][3] = round(lengths[e] if d > 0 else 0.0, 2)   # (on to e's last node, where y begins)
                    edges.append([y, yd, round(0.0 if yd > 0 else lengths[y], 2), round(m, 2)])
                    break
    return edges


def stop_s(rl, q, sign):
    """[s, offset] of a stop on the route's line `rl`: its stop point, beside its sign (`sign`: stop_signs' or None) where
    that lies on the route within SIGN_LOOK m of the timetable's point `q`, else STOP_AHEAD past that point; the offset
    the timetable point's off the route (#1241: the route's stops were its timetable points, 140 of 615 more than 3 m
    off their signs)."""
    from shapely.geometry import Point
    from shapely.ops import substring
    s0, off = rl.project(q), rl.distance(q)
    if sign is not None:
        lo, hi = max(0.0, s0 - SIGN_LOOK), min(rl.length, s0 + SIGN_LOOK)
        part, p = substring(rl, lo, hi), Point(*sign[2])
        if part.geom_type == "LineString" and part.distance(p) <= SIGN_NEAR:
            return [round(lo + part.project(p), 1), round(off, 1)]
    return [round(min(s0 + STOP_AHEAD, rl.length), 1), round(off, 1)]


END_AT = 2.0   # m: a route starting (ending) this near its first (last) stop's timetable point starts (ends) at that stop


def cut_edges(edges, lo, hi):
    """The route's pieces from s = lo to s = hi."""
    out, acc = [], 0.0
    for e, d, f, t in edges:
        a, b = acc, acc + abs(t - f)
        acc = b
        if b <= lo + 1e-9 or a >= hi - 1e-9:
            continue
        out.append([e, d, round(f + d * (max(lo, a) - a), 2), round(f + d * (min(hi, b) - a), 2)])
    return out


FRAME_DEG = 3          # the page's lat/lon to the city frame (#1017, src/routeMatch.js frameXY): a cubic in them,
FRAME_STEP = 0.01      # its residuals on a grid this many degrees of latitude apart (of longitude 1.5 times), bilinear
FRAME_MARGIN = 3000.0  # m round the graph's nodes: 13 mm at most off tools/geo.py's (2026-12-18; degree 6 alone: 25 mm)


def frame_fit(g, F):
    """data/city.routes.json `frame`: lat/lon to the city frame for the page's matcher (#1017), which matches a timetable's
    shapes in the page as main() does here (geo.Frame: the ČÚZK grid's transformation, which the page has not). `xy`
    = the cubic's `cx`, `cy` in u = (lon - lon0) * 100, v = (lat - lat0) * 100 (terms u^i v^j, i = 0..deg, j = 0..deg - i)
    plus the residual grid's `rx`, `ry` (mm, rows by latitude from `lat`, `cols` a row from `lon`) between its nodes;
    `error` the most it lies off geo.Frame over the box (m)."""
    import numpy as np
    nodes = np.array(g["nodes"]["xy"], float).reshape(-1, 2) / 1000
    (x0, y0), (x1, y1) = nodes.min(0) - FRAME_MARGIN, nodes.max(0) + FRAME_MARGIN
    terms = [(i, j) for i in range(FRAME_DEG + 1) for j in range(FRAME_DEG + 1 - i)]
    gx, gy = (a.ravel() for a in np.meshgrid(np.linspace(x0, x1, 61), np.linspace(y0, y1, 61)))
    lat, lon = (np.asarray(a) for a in F.ll(gx, gy))
    la0, lo0 = round(float(lat.mean()), 3), round(float(lon.mean()), 3)
    A = lambda la, lo: np.stack([((lo - lo0) * 100) ** i * ((la - la0) * 100) ** j for i, j in terms], 1)  # noqa: E731
    # (to 1e-7 m a unit of its term, before the residuals are taken: the solver's last bits are the machine's, #1618)
    cx, cy = (np.round(np.linalg.lstsq(A(lat, lon), v, rcond=None)[0], 7) + 0.0 for v in (gx, gy))
    s, w, n, e = F.bbox([(x0, y0), (x1, y1)])
    step, lstep = FRAME_STEP, FRAME_STEP * 1.5
    la, lo = np.arange(s - step, n + 2 * step, step), np.arange(w - lstep, e + 2 * lstep, lstep)
    GL, GO = np.meshgrid(la, lo, indexing="ij")
    tx, ty = (np.asarray(a) for a in F.xy(GL.ravel(), GO.ravel()))
    rx = np.round((tx - A(GL.ravel(), GO.ravel()) @ cx) * 1000).astype(int).reshape(GL.shape)
    ry = np.round((ty - A(GL.ravel(), GO.ravel()) @ cy) * 1000).astype(int).reshape(GL.shape)

    def at(R, qa, qo):
        fi, fj = (qa - la[0]) / step, (qo - lo[0]) / lstep
        i, j = np.floor(fi).astype(int), np.floor(fj).astype(int)
        a, b = fi - i, fj - j
        return (R[i, j] * (1 - a) * (1 - b) + R[i + 1, j] * a * (1 - b) + R[i, j + 1] * (1 - a) * b + R[i + 1, j + 1] * a * b) / 1000
    vx, vy = (a.ravel() for a in np.meshgrid(np.linspace(x0, x1, 157), np.linspace(y0, y1, 157)))
    vla, vlo = (np.asarray(a) for a in F.ll(vx, vy))
    err = np.hypot(A(vla, vlo) @ cx + at(rx, vla, vlo) - vx, A(vla, vlo) @ cy + at(ry, vla, vlo) - vy).max()
    return {"lat0": la0, "lon0": lo0, "deg": FRAME_DEG, "cx": cx.tolist(), "cy": cy.tolist(),
            "lat": round(float(la[0]), 6), "lon": round(float(lo[0]), 6), "step": step, "lstep": lstep, "rows": len(la),
            "cols": len(lo), "rx": rx.ravel().tolist(), "ry": ry.ravel().tolist(), "error": round(float(err), 4)}


def _route_init(g, directions):
    global _network, _to_graph, _matcher
    _network, _to_graph = network_on_graph(g)
    _matcher = one_way_match({e: (-directions[i] if flip else directions[i]) for e, (i, flip) in _to_graph.items()})


def _match_shape(xy):
    start = time.monotonic()
    result = route_of(_network, _to_graph, xy, _matcher)
    return result, time.monotonic() - start


def match_shapes(g, directions, shapes, jobs):
    """Match independent shapes in timetable order. Repairs and terminal decisions stay in the parent."""
    import sysinfo
    from concurrent.futures import ProcessPoolExecutor
    n = min(len(shapes), sysinfo.workers(1.0, most=jobs))
    if n <= 1:
        _route_init(g, directions)
        yield from map(_match_shape, shapes)
    else:
        with ProcessPoolExecutor(n, initializer=_route_init, initargs=(g, directions)) as pool:
            yield from pool.map(_match_shape, shapes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--jobs", type=int, default=os.environ.get("TRAM_CITY_JOBS", "1"), help="maximum workers matching shapes")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from shapely.geometry import LineString, Point
    from geo import Frame
    F = Frame()
    graph = os.path.join(ROOT, "data", "city.graph.json")
    if not os.path.exists(graph):
        sys.exit("no data/city.graph.json: tools/track_graph.py first")
    g = json.load(open(graph, encoding="utf-8"))
    t0 = time.time()
    shapes, pts, stops = gtfs()
    # (the way trams run on each edge, data/city.speeds.json, in the network's own direction of each edge)
    sp = json.load(open(os.path.join(ROOT, "data", "city.speeds.json"), encoding="utf-8"))
    if sp["graph"] != g["build"]:
        sys.exit("data/city.speeds.json is of another graph: tools/osm_speeds.py --graph first")
    print(f"{len(shapes)} shapes of {len({s['route_id'] for s in shapes.values()})} tram routes; the network on the graph "
          f"{g['build']} ({time.time() - t0:.0f} s)", flush=True)
    passes = passes_of(g)
    glines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    lengths = [x.length for x in glines]
    import shapely
    tree = shapely.STRtree(glines)
    mended_total = 0
    signs = stop_signs(build=g["build"])

    def stops_on(line, ids):
        """The route's `stops` on its line: [ID, s, offset] (stop_s), or [ID, None, None]."""
        rl = LineString(line) if len(line) > 1 else None
        st = []
        for sid_ in ids:
            if sid_ not in stops or rl is None:
                st.append([sid_, None, None])
                continue
            x, y = F.xy(*stops[sid_])
            st.append([sid_, *stop_s(rl, Point(float(x), float(y)), signs.get(sid_))])
        return st

    def by_sign(line, stop):
        """Whether the route's stop [ID, s, offset] stands at its sign."""
        q = signs.get(stop[0])
        if q is None or stop[1] is None or len(line) < 2:
            return False
        return LineString(line).interpolate(stop[1]).distance(Point(*q[2])) <= SIGN_NEAR

    def at_ends(line, ids):
        """Whether the route starts at its first stop's timetable point, and ends at its last's (END_AT)."""
        if len(line) < 2 or not ids:
            return False, False
        rl = LineString(line)
        s = [rl.project(Point(*map(float, F.xy(*stops[k])))) if k in stops else None for k in (ids[0], ids[-1])]
        return s[0] is not None and s[0] <= END_AT, s[1] is not None and s[1] >= rl.length - END_AT
    order = sorted(shapes, key=lambda s: (shapes[s]["route"].zfill(3), shapes[s]["direction"], -shapes[s]["trips"], s))
    if args.limit:
        order = order[:args.limit]
    out = []
    paths = []
    for sid in order:
        xs, ys = F.xy([p[0] for p in pts[sid]], [p[1] for p in pts[sid]])
        xy = [(float(x), float(y)) for x, y in zip(xs, ys)]
        paths.append([p for i, p in enumerate(xy) if not i or math.dist(p, xy[i - 1]) > 0.5])
    matched = match_shapes(g, sp["dir"], paths, args.jobs)
    for k, (sid, xy, (result, elapsed)) in enumerate(zip(order, paths, matched, strict=True)):
        sh = shapes[sid]
        t1 = time.time()
        edges, off, line, length = result
        edges, mended = repair(edges, LineString(xy), glines, lengths, passes, sp["dir"])
        ends_at = [F.xy(*stops[sh["stops"][k]]) if sh["stops"] and sh["stops"][k] in stops else None for k in (0, -1)]
        moved = anchor_ends(edges, *[(float(q[0]), float(q[1])) if q is not None else None for q in ends_at], glines, lengths,
                            passes, sp["dir"], tree)
        if moved != edges:
            edges, mended = moved, mended + 1
        if mended:
            mended_total += mended
            line = [p for piece in edges for p in _piece_points(glines, piece)]
            length = LineString(line).length
        # (a route matched from its shape starts and ends at its first and last stops' timetable points; it starts and
        # ends at those stops' points instead, beside their signs, reaching them where they stand beyond, cut where
        # they stand before: the page's trips start and end standing at their stops, #1241)
        at0, at1 = at_ends(line, sh["stops"])
        signed = to_signs(edges, *[signs.get(sh["stops"][k]) if sh["stops"] else None for k in (0, -1)], lengths, passes,
                          sp["dir"])
        if signed != edges:
            edges = signed
            line = [p for piece in edges for p in _piece_points(glines, piece)]
            length = LineString(line).length
        st = stops_on(line, sh["stops"])
        # (only to a stop at its sign: one without stands STOP_AHEAD past its timetable point wherever the route starts)
        lo = st[0][1] if at0 and by_sign(line, st[0]) and 0.05 < st[0][1] <= SIGN_REACH else 0.0
        hi = st[-1][1] if at1 and by_sign(line, st[-1]) and 0.05 < length - st[-1][1] <= SIGN_REACH else length
        if (lo > 0.0 or hi < length) and hi - lo > 1.0:
            edges = cut_edges(edges, lo, hi)
            line = [p for piece in edges for p in _piece_points(glines, piece)]
            length = LineString(line).length
            st = stops_on(line, sh["stops"])
        off_m = sum(o[2] for o in off)
        gap = max(off, key=lambda o: o[2]) if off else None
        cut = breaks(lengths, passes, edges)
        if cut:
            q = LineString(track_graph.edge_points(g, cut[0][1])).interpolate(edges[cut[0][0]][3])
        out.append({"route": sh["route"], "route_id": sh["route_id"], "direction": sh["direction"], "shape": sid, "trips": sh["trips"],
                    "pullIn": sh["pullIn"], "pullOut": sh["pullOut"],
                    "edges": edges, "off": off, "length": round(length, 1), "stops": st,
                    "status": (f"no track for {gap[2]:.0f} m at ({gap[0]:.0f}, {gap[1]:.0f})" if gap and gap[2] >= GAP
                               else f"no connection at ({q.x:.0f}, {q.y:.0f})" if cut else "covered")})
        print(f"[{k + 1}/{len(order)}] {sh['route']} dir {sh['direction']} {sid} ({sh['trips']} trips): {len(edges)} edges, "
              f"{length / 1000:.2f} km, off {off_m:.0f} m, {elapsed + time.time() - t1:.1f} s", flush=True)
    names = stop_names()
    xs = {k: F.xy(*v) for k, v in stops.items()}
    depots, rests = depot_edges(g, osm_yards()), loop_tracks()
    ends(out, names, lengths, passes, sp["dir"], depots=depots,
         places={k: (float(x), float(y)) for k, (x, y) in xs.items()}, rests=rests, lines=glines)
    moved = [r for r in out if r.pop("left", None) is not None]
    for r in moved:   # (an end moved onto the leg its loop takes: its line, length and stops again)
        line = [p for piece in r["edges"] for p in _piece_points(glines, piece)]
        r["length"], r["stops"] = round(LineString(line).length, 1), stops_on(line, [s[0] for s in r["stops"]])
    print(f"{len(moved)} routes end on the leg their loop takes: "
          + ", ".join(f"{r['route']} {r['shape']} at {names.get(r['stops'][-1][0], r['stops'][-1][0])}" for r in moved))
    for kind in KINDS[1:] + (None,):
        at = sorted({names.get(s, s) for r in out if r.get("turn") for k, s in ((0, r["stops"][0][0]), (1, r["stops"][-1][0]))
                     if r["turn"][k] == kind})
        print(f"route ends turning by {kind or 'no way'}: {len(at)} stops{': ' + ', '.join(at[:30]) if kind else ''}")
    res = {"format": 1, "graph": g["build"], "routes": out}
    # (what the page's matcher reads, #1017: src/routeMatch.js matches another timetable's shapes as main() does)
    res["frame"] = frame_fit(g, F)
    res["depots"] = sorted(depots)
    res["signs"] = {k: [e, round(m, 4), q[0], q[1]] for k, (e, m, q) in sorted(signs.items())}  # (as the tool reads them)
    res["loops"] = [{"terminus": f["terminus"], "arrive": f["arrive"], "lines": sorted(f["lines"]),
                     "points": [[round(x, 3), round(y, 3)] for x, y in f["points"]]} for f in rests]
    print(f"the page's matcher: lat/lon to the frame within {res['frame']['error'] * 1000:.0f} mm, {len(depots)} depot "
          f"tracks, {len(signs)} stop signs, {len(rests)} loop tracks")
    res["provenance"] = sources.stamp("graph_routes.py", {"routes": sources.single("timetable", "gtfs", len(out), "shapes")})
    res["attribution"] = sources.attribution(res["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
    covered = [r for r in out if r["status"] == "covered"]
    print(f"{mended_total} breaks mended by the graph's shortest way between points outside the junction")
    print(f"{len(covered)} of {len(out)} shapes covered; {len({r['route'] for r in covered})} lines with a covered shape; "
          f"{time.time() - t0:.0f} s; wrote {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
