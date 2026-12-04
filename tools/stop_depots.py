# SPDX-License-Identifier: AGPL-3.0-or-later
"""The depot nearest by track to every tram platform (#985 step 5): data/city.depots.json, which the vehicle runs read
where the timetable states no depot (tools/vehicle_runs.py rule 3, src/gtfsRuns.js).

    python -P -E tools/stop_depots.py                 # data/city.graph.json + raw/PID_GTFS.zip -> data/city.depots.json

For each platform of the pinned feed's tram trips, two depots:
- `in`: where a tram ends up first if it leaves service here and drives on (its direction of arrival), as runs that end
  at an open terminus do (Sídliště Řepy, Lehovec, Radlická; evening and night runs among them: the user, #985);
- `out`: the depot from which a tram reaches the platform soonest in its direction of departure (a pull-out).
Distances run over the city's track graph as trams drive it (its passes: no reversing), except at a depot: reversing
inside or right next to one is permitted (the user, 2026-12-02, #985), at the graph's nodes within REVERSE of a depot
yard's track ends. A depot is its yard: the graph's track ends within YARD of its stop (data/truth.json vehicleRuns).
Measured on 2026-10-21 (#985): for the 133 runs ending at an open terminus `in` names the run's pull-out depot on
111 (the straight line: 88); line 4's runs at Radlická, with no depot in the feed, get Motol, as observed in service.
"""
import collections
import csv
import heapq
import io
import json
import math
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAPH = os.path.join(ROOT, "data", "city.graph.json")
GTFS_ZIP = os.path.join(ROOT, "raw", "PID_GTFS.zip")
TRUTH = os.path.join(ROOT, "data", "truth.json")
OUT = os.path.join(ROOT, "data", "city.depots.json")
YARD = 450.0     # m: a depot's yard: the graph's track ends this near its stop
REVERSE = 150.0  # m: reversing permitted at the graph's nodes this near a yard's track ends
SNAP = 40.0      # m: a platform farther from every track is left out
CELL = 100.0


class Graph:
    """The track graph for routing: arrival states (edge, end), the moves the passes allow, and reversing at depots."""

    def __init__(self, g):
        self.build = g["build"]
        nx = g["nodes"]["xy"]
        self.node = [(nx[i] / 1000, nx[i + 1] / 1000) for i in range(0, len(nx), 2)]
        self.kind = g["nodes"]["kind"]
        self.a, self.b = g["edges"]["a"], g["edges"]["b"]
        self.pts = [track_graph.edge_points(g, i) for i in range(len(self.a))]
        self.L = [sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:])) for ps in self.pts]
        self.moves = collections.defaultdict(list)
        ps = g["passes"]
        for i in range(0, len(ps), 4):
            e1, k1, e2, k2 = ps[i:i + 4]
            self.moves[(e1, k1)].append((e2, k2))
            self.moves[(e2, k2)].append((e1, k1))
        self.at = collections.defaultdict(list)  # node -> (edge, end) touching it
        for e in range(len(self.a)):
            self.at[self.a[e]].append((e, 0))
            self.at[self.b[e]].append((e, 1))
        self.reverse = set()
        self.grid = collections.defaultdict(list)
        for e, ps in enumerate(self.pts):
            acc = 0.0
            for (x0, y0), (x1, y1) in zip(ps, ps[1:]):
                seg = math.hypot(x1 - x0, y1 - y0)
                for cx in range(int(min(x0, x1) // CELL), int(max(x0, x1) // CELL) + 1):
                    for cy in range(int(min(y0, y1) // CELL), int(max(y0, y1) // CELL) + 1):
                        self.grid[(cx, cy)].append((e, x0, y0, x1, y1, acc, seg))
                acc += seg

    def node_of(self, e, k):
        return self.b[e] if k else self.a[e]

    def snap(self, x, y):
        """(distance off, edge, offset along it) of the nearest track, or None."""
        best = None
        cx, cy = int(x // CELL), int(y // CELL)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for e, x0, y0, x1, y1, acc, seg in self.grid.get((cx + i, cy + j), ()):
                    if seg == 0:
                        continue
                    t = max(0.0, min(1.0, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / seg ** 2))
                    d = math.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0))
                    if best is None or d < best[0]:
                        best = (d, e, acc + t * seg)
        return best

    def run(self, starts):
        """Dijkstra over arrival states from [(cost, edge, end)]: {(edge, end): cost}."""
        dist, h = {}, list(starts)
        heapq.heapify(h)
        while h:
            c, e, k = heapq.heappop(h)
            if (e, k) in dist:
                continue
            dist[(e, k)] = c
            nxt = self.moves[(e, k)] + ([(e, k)] if self.node_of(e, k) in self.reverse else [])
            for e2, k2 in nxt:  # (leave by e2 from its end k2: arrive at its other end)
                if (e2, 1 - k2) not in dist:
                    heapq.heappush(h, (c + self.L[e2], e2, 1 - k2))
        return dist

    @staticmethod
    def from_point(e, s, d, L):
        """The arrival state a tram at offset s of edge e reaches going d (0: a -> b, 1: b -> a)."""
        return [(L[e] - s, e, 1)] if d == 0 else [(s, e, 0)]

    def leave(self, dist, e, k):
        """The cheapest cost to start along edge e from its end k, by a pass into it (or reversing onto it)."""
        best = math.inf
        for e1, k1 in self.moves[(e, k)]:
            best = min(best, dist.get((e1, k1), math.inf))
        if self.node_of(e, k) in self.reverse:
            best = min(best, dist.get((e, k), math.inf))
        return best

    def to_point(self, dist, e, s, d):
        return self.leave(dist, e, 0) + s if d == 0 else self.leave(dist, e, 1) + (self.L[e] - s)


def read_stops(path=GTFS_ZIP):
    """The tram platforms of every day of the feed: {stop id: (name, lat, lon)}, and the neighbours each has in the
    trips: {stop id: (a stop before it, a stop after it)} (the most frequent of each)."""
    with zipfile.ZipFile(path) as z:
        rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))
        tram = {r["route_id"] for r in rd("routes.txt") if r["route_type"] == "0"}
        trips = {r["trip_id"] for r in rd("trips.txt") if r["route_id"] in tram}
        seq = collections.defaultdict(list)
        for r in rd("stop_times.txt"):
            if r["trip_id"] in trips:
                seq[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
        before, after = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
        for rows in seq.values():
            ids = [s for _, s in sorted(rows)]
            for p, q in zip(ids, ids[1:]):
                if p != q:
                    after[p][q] += 1
                    before[q][p] += 1
        used = set(before) | set(after)
        stops = {r["stop_id"]: (r["stop_name"], float(r["stop_lat"]), float(r["stop_lon"]))
                 for r in rd("stops.txt") if r["stop_id"] in used and r["stop_lat"]}
    near = {s: (before[s].most_common(1)[0][0] if before[s] else None, after[s].most_common(1)[0][0] if after[s] else None)
            for s in stops}
    return stops, near


def depot_yards(G, facts, stops, xy):
    """{depot: [its yard's end nodes]}: the graph's track ends within YARD of its stops' centroid; the nodes near
    them get reversing."""
    yards = {}
    for d in facts["depots"]:
        pts = [xy[s] for s, v in stops.items() if v[0] == d["stop"] and s in xy]
        if not pts:
            continue
        x, y = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        ends = [n for n, (a, b) in enumerate(G.node) if G.kind[n] == "end" and math.hypot(a - x, b - y) <= YARD]
        if ends:
            yards[d["name"]] = ends
    for ends in yards.values():
        for n0 in ends:
            p = G.node[n0]
            G.reverse.update(n for n, q in enumerate(G.node) if math.hypot(q[0] - p[0], q[1] - p[1]) <= REVERSE)
    return yards


def direction(G, frm, to):
    """The direction (0: a -> b, 1: b -> a) of travel at `to` (a snap), arriving from `frm` by the shortest path."""
    best, bd = math.inf, None
    for d0 in (0, 1):
        dist = G.run(G.from_point(frm[1], frm[2], d0, G.L))
        for d in (0, 1):
            c = G.to_point(dist, to[1], to[2], d)
            if frm[1] == to[1] and d0 == d and (to[2] - frm[2]) * (1 if d == 0 else -1) > 0:
                c = min(c, abs(to[2] - frm[2]))
            if c < best:
                best, bd = c, d
    return bd


KEEP = 3  # the nearest depots kept a platform (a depot may serve only some lines: data/truth.json vehicleRuns)


def depots_by_track(G, yards, stops, near, xy):
    """{stop id: {"in": [[depot, m], ...], "out": [[depot, m], ...]}}: the KEEP nearest, nearest first, each where the
    graph reaches one."""
    snaps = {s: G.snap(*xy[s]) for s in stops}
    snaps = {s: v for s, v in snaps.items() if v and v[0] <= SNAP}
    # the pull-outs: from each yard, driving out along its tracks (either way: reversing is permitted there)
    from_yard = {}
    for name, ends in yards.items():
        starts = [(G.L[e], e, 1 - k) for n in ends for e, k in G.at[n]]
        from_yard[name] = G.run(starts)
    out = {}
    for s, sn in snaps.items():
        prev, nxt = near[s]
        rec = {}
        d_in = direction(G, snaps[prev], sn) if prev in snaps else None
        d_out = 1 - direction(G, snaps[nxt], sn) if nxt in snaps else d_in
        if d_in is None:
            d_in = d_out
        if d_in is not None:
            dist = G.run(G.from_point(sn[1], sn[2], d_in, G.L))
            near_in = sorted((min((dist.get(ek, math.inf) for n in ends for ek in G.at[n]), default=math.inf), name)
                             for name, ends in yards.items())
            if near_in and near_in[0][0] < math.inf:
                rec["in"] = [[name, round(m)] for m, name in near_in[:KEEP] if m < math.inf]
        if d_out is not None:
            near_out = sorted((G.to_point(dist_y, sn[1], sn[2], d_out), name) for name, dist_y in from_yard.items())
            if near_out and near_out[0][0] < math.inf:
                rec["out"] = [[name, round(m)] for m, name in near_out[:KEEP] if m < math.inf]
        if rec:
            out[s] = rec
    return out


def build(graph=GRAPH, gtfs=GTFS_ZIP, truth=TRUTH, places=None):
    with open(graph, encoding="utf-8") as f:
        G = Graph(json.load(f))
    with open(truth, encoding="utf-8") as f:
        facts = json.load(f)["vehicleRuns"]
    stops, near = read_stops(gtfs)
    if places is None:
        import geo
        ids = list(stops)
        x, y = geo.Frame().xy([stops[s][1] for s in ids], [stops[s][2] for s in ids])
        xy = {s: (float(a), float(b)) for s, a, b in zip(ids, x, y)}
    else:
        xy = places(stops)
    yards = depot_yards(G, facts, stops, xy)
    table = depots_by_track(G, yards, stops, near, xy)
    return {"format": 1, "graph": G.build, "yard": YARD, "reverse": REVERSE,
            "yards": {k: len(v) for k, v in yards.items()}, "stops": dict(sorted(table.items()))}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    d = build()
    with replacing(a.out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    ins = collections.Counter(v["in"][0][0] for v in d["stops"].values() if "in" in v)
    print(f"graph {d['graph']}: {len(d['stops'])} platforms; yards {d['yards']}")
    print("pull-in depot by platform:", dict(ins.most_common()))
    print(f"{os.path.getsize(a.out) / 1e3:.0f} kB: {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # (the yards' names: a rebuild's log is cp1252 under -E)
    sys.exit(main())
