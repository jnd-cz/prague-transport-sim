# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's tram tracks where DI has none: the depots' halls and fans, a yard's sidings (#1037).

    python -P -E tools/osm_tracks.py --calibrate    # OSM against the network where both have a track, per kind
    python -P -E tools/osm_tracks.py                # what OSM alone has: by depot, joined to the network or not

The city's track graph is DI's (tools/di_network.py, with the archive and the maintainer's orthophoto tracks). DI
lacks most depot track: OSM draws 17.8 km of `railway=tram` with `service=yard` farther than GAP m from every edge
of the network. The maintainer (2026-12-04, #1037): OSM-only tracks are kept; (2026-12-07): "calibrate first, try to
fit them exactly where they meet", and where the two disagree DI wins unless OSM's way is the newer.

**Calibration** (`--calibrate`): every OSM tram way sampled every STEP m; a sample within MATCH m of the network is
of a track both have, and its distance to the network's line is OSM's error there (DI's own is centimetres). By kind:
street track (no `service`), yard track (`service=yard`), sidings and spurs; and against the edges the maintainer drew
on the orthophoto (`src` ortho) alone.

**OSM alone** (`only`): a way's runs of samples farther than GAP m from every edge of the network, at least MIN_RUN m
long. `railway=tram` in use only: construction, disused and abandoned track stay out (#1037 point 3).

**Joined where they meet** (`extend`): an OSM-only run goes on, along its own way or over a node OSM shares with
another tram way, onto track the network has. There its end is put on the network's line (the nearest point of the
edge the way runs along), the edge split at that point, and the run's offset from the network there is taken out of
the run over BLEND m: the run starts exactly on DI's track and is OSM's own from BLEND m on. Inside a depot the runs
meet at OSM's shared nodes.
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import substring

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 2.0        # m between a way's samples
MATCH = 3.0       # m: a sample this near the network is of a track both have (#1037: the 17.8 km are farther)
GAP = 3.0         # m: a sample farther than this from every edge is OSM's alone
MIN_RUN = 6.0     # m: a shorter run alone is the drawing's wobble at a switch
BLEND = 15.0      # m over which a joined run's offset from the network is taken out
IN_USE = ("tram",)
KINDS = ("street", "yard", "siding", "spur", "crossover")
ADDED = ("yard", "siding", "spur", "crossover")   # the kinds whose OSM-only track joins the network


def kind_of(tags):
    return tags.get("service") if tags.get("service") in KINDS else "street"


def tram_ways(frame=None):
    """OSM's tram ways in use: [{id, kind, nodes: [ids], xy: [(x, y)], line}] in the city frame."""
    import osm_local
    from geo import Frame
    F = frame or Frame()
    out = []
    for w in osm_local.ways(lambda t: t.get("railway") in IN_USE):
        gm = w["geometry"]
        x, y = F.xy([q["lat"] for q in gm], [q["lon"] for q in gm])
        xy = list(zip(np.ravel(x).tolist(), np.ravel(y).tolist()))
        if len(xy) < 2:
            continue
        out.append({"id": w["id"], "kind": kind_of(w["tags"]), "tags": w["tags"], "nodes": list(w.get("nodes") or []),
                    "xy": xy, "line": LineString(xy)})
    return out


def samples(line, step=STEP):
    n = max(1, int(math.ceil(line.length / step)))
    return [line.length * i / n for i in range(n + 1)]


class Near:
    """The network's edges by distance: `dist(points)` the distance of each to the nearest edge, and that edge."""
    def __init__(self, lines, ids=None):
        self.lines, self.ids = list(lines), list(ids if ids is not None else range(len(lines)))
        self.tree = shapely.STRtree(self.lines)

    def dist(self, pts):
        if not len(pts) or not self.lines:
            return np.full(len(pts), np.inf), [None] * len(pts)
        idx, d = self.tree.query_nearest(shapely.points(np.asarray(pts, float)), return_distance=True, all_matches=False)
        out, who = np.full(len(pts), np.inf), [None] * len(pts)
        for i, j, dd in zip(idx[0].tolist(), idx[1].tolist(), d.tolist()):
            out[i], who[i] = dd, self.ids[j]
        return out, who


def calibrate(ways, near, match=MATCH):
    """{kind: the distances (m) of its samples within `match` of the network}, and each kind's metres sampled."""
    by, metres = defaultdict(list), defaultdict(float)
    for w in ways:
        ss = samples(w["line"])
        d, _ = near.dist([w["line"].interpolate(s).coords[0] for s in ss])
        by[w["kind"]].extend(d[d <= match].tolist())
        metres[w["kind"]] += w["line"].length
    return by, metres


def only(ways, near, gap=GAP, min_run=MIN_RUN):
    """[{way, kind, s0, s1}]: a way's runs farther than `gap` from every edge, `min_run` m or more."""
    out = []
    for i, w in enumerate(ways):
        ss = samples(w["line"])
        d, _ = near.dist([w["line"].interpolate(s).coords[0] for s in ss])
        far = d > gap
        k = 0
        while k < len(ss):
            if not far[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(ss) and far[j + 1]:
                j += 1
            # (the run reaches half a step past its far samples, to the way's ends)
            s0 = 0.0 if k == 0 else (ss[k - 1] + ss[k]) / 2
            s1 = w["line"].length if j == len(ss) - 1 else (ss[j] + ss[j + 1]) / 2
            if s1 - s0 >= min_run:
                out.append({"way": i, "kind": w["kind"], "s0": s0, "s1": s1})
            k = j + 1
    return out


NEAR1 = 1.5       # m: a segment's sample this near the network runs along its track
COVERED = 0.6     # of a segment's samples so near: the network has the segment's track
JOIN = 3.0        # m: a node OSM shares with a track the network has joins the network's edge this near
NODE_AT = 1.0     # m: a join this near one of the network's nodes is that node
ALONG = 5.0       # m: a segment that leaves an edge this near the edge's dead end goes on from that end
DEAD_END = 3.0    # m: the dead end within this of the segment there


def segments(ways):
    """Each way cut at OSM's junction nodes (a node of two tram ways, or twice in one) and at its ends:
    [{way, kind, id, ends: (key, key), xy}]; a key is OSM's node id, or (way, index) where the extract gives none."""
    from collections import Counter
    count = Counter(n for w in ways for n in w["nodes"])
    out = []
    for wi, w in enumerate(ways):
        xy = w["xy"]
        keys = w["nodes"] if len(w["nodes"]) == len(xy) else [("way", wi, k) for k in range(len(xy))]
        start = 0
        for k in range(1, len(xy)):
            if k == len(xy) - 1 or count[keys[k]] > 1:
                if math.dist(xy[start], xy[k]) > 0 or k - start > 1:
                    out.append({"way": wi, "kind": w["kind"], "id": w["id"], "ends": (keys[start], keys[k]), "xy": xy[start:k + 1]})
                start = k
    return out


def dense(xy, step=STEP):
    line = LineString(xy)
    n = max(1, int(math.ceil(line.length / step)))
    return [line.interpolate(line.length * i / n).coords[0] for i in range(n + 1)]


def blended(xy, v0, v1, blend=BLEND):
    """The points moved by v0 at the start and v1 at the end, each taken out over `blend` m, or over the piece where it is
    shorter."""
    acc = [0.0]
    for i in range(1, len(xy)):
        acc.append(acc[-1] + math.dist(xy[i - 1], xy[i]))
    L, out = acc[-1], []
    b = min(blend, L) or 1.0    # (a piece shorter than the blend: from one end's move to the other's along it)
    for (x, y), t in zip(xy, acc):
        w0, w1 = max(0.0, 1 - t / b), max(0.0, 1 - (L - t) / b)
        out.append((x + v0[0] * w0 + v1[0] * w1, y + v0[1] * w0 + v1[1] * w1))
    return out


def extend(net, ways=None, log=print):
    """OSM's tram track the network lacks added to it (a di_network.Network), joined where they meet; the report."""
    ways = tram_ways() if ways is None else ways
    ids = list(net.edges)
    near = Near([net.edges[e]["line"] for e in ids], ids)
    segs = segments(ways)
    report = defaultdict(float)
    for sg in segs:
        sg["pts"] = dense(sg["xy"])
        sg["line"] = LineString(sg["pts"])
        sg["d"], sg["who"] = near.dist(sg["pts"])
        far = sg["d"] > GAP
        step = sg["line"].length / max(1, len(sg["pts"]) - 1)
        sg["only"] = bool(float((sg["d"] <= NEAR1).mean()) < COVERED and (far.sum() * step >= MIN_RUN or far.all()))
        if not sg["only"] and float((sg["d"] <= NEAR1).mean()) < COVERED:
            report["segments off the network's track and not far from it, left out (m)"] += sg["line"].length
    # street track (no `service`) that OSM alone has is where the two disagree, not a gap of DI's: DI wins (maintainer,
    # #1037); listed for the review, not added
    net.osm_street = []
    for sg in segs:
        if sg["only"] and sg["kind"] not in ADDED:
            sg["only"] = False
            mid = sg["line"].interpolate(0.5, normalized=True)
            net.osm_street.append({"way": sg["id"], "m": round(sg["line"].length, 1), "xy": [round(mid.x, 1), round(mid.y, 1)],
                                   "far": round(float(sg["d"].max()), 1)})
            report["street track OSM alone has, DI wins: listed (m)"] += sg["line"].length
    for sg in segs:
        sg["at"] = [None, None]   # the network's node an end is put on

    def joins(k, p):
        """OSM's node `k` at `p` meets the network: on an edge, or near one that OSM's covered track shares it with."""
        d, who = near.dist([p])
        return who[0] is not None and (d[0] <= NODE_AT or (k in covered_keys and d[0] <= JOIN))

    def groups(only):
        """The segments in groups that share nodes: [[segments]]."""
        by = defaultdict(list)
        for sg in only:
            for k in sg["ends"]:
                by[k].append(sg)
        seen, out = set(), []
        for sg in only:
            if id(sg) in seen:
                continue
            comp, stack = [], [sg]
            seen.add(id(sg))
            while stack:
                q = stack.pop()
                comp.append(q)
                for k in q["ends"]:
                    for r in by[k]:
                        if id(r) not in seen:
                            seen.add(id(r))
                            stack.append(r)
            out.append(comp)
        return out

    def joined(comp):
        return any(sg["at"][end] is not None or joins(k, sg["pts"][0] if end == 0 else sg["pts"][-1])
                   for sg in comp for end, k in enumerate(sg["ends"]))

    def dead_end(e):
        """The edge's nodes where it ends alone."""
        ed = net.edges[e]
        return [n for n in (ed["a"], ed["b"]) if len(net.at[n]) == 1]

    # a segment that runs along an edge to the edge's dead end goes on from that end (DI has the track's first part)
    only = [sg for sg in segs if sg["only"]]
    for sg in only:
        for end in (0, 1):
            order = range(len(sg["pts"])) if end == 0 else range(len(sg["pts"]) - 1, -1, -1)
            run = []
            for i in order:
                if sg["d"][i] > NEAR1:
                    break
                run.append(i)
            if len(run) < 2 or len(run) == len(sg["pts"]):
                continue
            e = sg["who"][run[-1]]
            # (any run will do: OSM's hall track starts at the door, 4 m before the end of DI's track into the hall)
            for n in dead_end(e):
                p = Point(net.nodes[n]["xy"])
                if sg["line"].distance(p) <= DEAD_END and math.dist(sg["pts"][run[-1]], net.nodes[n]["xy"]) <= ALONG + DEAD_END:
                    cut = sg["line"].project(p)
                    part = substring(sg["line"], cut, sg["line"].length) if end == 0 else substring(sg["line"], 0, cut)
                    if part.length >= 1.0:
                        sg["pts"], sg["line"] = list(part.coords), part
                        sg["at"][end] = n
                        report["ends going on from a dead end of the network"] += 1
                    break
    # a segment left out that leads to a node of OSM's own track off the network is its connector: one that leaves DI's
    # track at a flat angle is never GAP m from it for MIN_RUN m (Hloubetin: the hall's west tracks, the fan behind it)
    while True:
        covered_keys = {k for sg in segs if not sg["only"] for k in sg["ends"]}
        own = {}
        for sg in segs:
            if sg["only"]:
                for end, k in enumerate(sg["ends"]):
                    if sg["at"][end] is None:
                        own[k] = sg["pts"][0] if end == 0 else sg["pts"][-1]
        more = False
        for sg in segs:
            if sg["only"] or sg["kind"] not in ADDED or float((sg["d"] <= NEAR1).mean()) >= COVERED:
                continue
            if any(k in own and near.dist([own[k]])[0][0] > JOIN for k in sg["ends"]):
                sg["only"] = more = True
                report["connectors taken in: to a node of OSM's track off the network (m)"] += sg["line"].length
                report["segments off the network's track and not far from it, left out (m)"] -= sg["line"].length
        if not more:
            break
    only = [sg for sg in segs if sg["only"]]
    # a group OSM itself joins to nothing stays out: no tram gets there
    keep = []
    for comp in groups(only):
        if joined(comp):
            keep.extend(comp)
        else:
            report["groups apart from the network, left out"] += 1
            report["m apart from the network, left out"] += sum(sg["line"].length for sg in comp)
    only = keep
    degree = defaultdict(int)
    for sg in only:
        for k in sg["ends"]:
            degree[k] += 1
    # the nodes: one of the network's where OSM's node joins a track it has, else OSM's own
    node_of, splits = {}, defaultdict(list)
    place = {}
    for sg in only:
        for end, k in enumerate(sg["ends"]):
            if sg["at"][end] is None:
                place.setdefault(k, sg["pts"][0] if end == 0 else sg["pts"][-1])
    for k, p in place.items():
        d, who = near.dist([p])
        if who[0] is not None and (d[0] <= NODE_AT or (k in covered_keys and d[0] <= JOIN)):
            e = who[0]
            line = net.edges[e]["line"]
            s = line.project(Point(p))
            if s <= NODE_AT:
                node_of[k] = net.edges[e]["a"]
            elif line.length - s <= NODE_AT:
                node_of[k] = net.edges[e]["b"]
            else:
                splits[e].append((s, k))
        elif k in covered_keys:
            report["ends OSM joins to a track the network has, with no edge near: left open"] += 1
    for e, cuts in splits.items():
        cur, done, last = e, 0.0, None
        for s, k in sorted(cuts):
            if s - done < NODE_AT and done > 0:      # (two of OSM's nodes within a metre along the edge: one node)
                node_of[k] = last
                continue
            last = net.split(cur, s - done, "branch")
            node_of[k] = last
            cur, done = max(net.edges), s
            report["branches off the network's track (an edge split)"] += 1
    for k, p in place.items():
        if k not in node_of:
            node_of[k] = net._node(p, "fork" if degree[k] >= 3 else "end" if degree[k] == 1 else "joint")
    for sg in only:
        a = sg["at"][0] if sg["at"][0] is not None else node_of[sg["ends"][0]]
        b = sg["at"][1] if sg["at"][1] is not None else node_of[sg["ends"][1]]
        pa, pb = net.nodes[a]["xy"], net.nodes[b]["xy"]
        if a == b or sg["line"].length < 0.5:
            report["segments between one node, left out"] += 1
            continue
        v0 = (pa[0] - sg["pts"][0][0], pa[1] - sg["pts"][0][1])
        v1 = (pb[0] - sg["pts"][-1][0], pb[1] - sg["pts"][-1][1])
        report["the largest move onto the network (m)"] = max(report["the largest move onto the network (m)"], math.hypot(*v0), math.hypot(*v1))
        net.add_edge(a, b, blended(sg["pts"], v0, v1), "osm", [f"osm:way/{sg['id']}"])
        for n in (a, b):
            net.nodes[n]["osm"] = True
        report["edges"] += 1
        report["m"] += sg["line"].length
        report[f"m of {sg['kind']}"] += sg["line"].length
    # (two tracks between one pair of nodes, a yard's passing loop: the network keeps one edge a pair of nodes, the
    # second split at its middle, tools/di_network.py unique_pairs)
    net.unique_pairs()
    for n, v in net.nodes.items():
        if any(net.edges[e]["src"] == "osm" for e, _ in net.at[n]):
            v["osm"] = True
    net.index()
    if log:
        log("OSM's tracks the network lacks: " + ", ".join(f"{k} {v:.0f}" if v >= 10 or float(v).is_integer() else f"{k} {v:.2f}" for k, v in report.items()))
    net.report.update({f"osm: {k}": v for k, v in report.items()})
    return dict(report)


def table(by, metres):
    """The calibration's rows: kind, km of OSM's ways, samples on a track both have, the distances' percentiles."""
    rows = []
    for k in sorted(by, key=lambda k: -len(by[k])):
        d = np.asarray(by[k])
        if not len(d):
            rows.append((k, metres[k] / 1000, 0, None))
            continue
        rows.append((k, metres[k] / 1000, len(d), np.percentile(d, [50, 75, 90, 95, 99]).round(2).tolist()))
    return rows


def network_lines(net=None, root=ROOT):
    """(edge ids, lines, sources) of the network: a di_network.Network, else the built data/city.graph.json."""
    if net is not None:
        ids = list(net.edges)
        return ids, [net.edges[e]["line"] for e in ids], [net.edges[e]["src"] for e in ids]
    import track_graph
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    n = len(g["edges"]["a"])
    return list(range(n)), [LineString(track_graph.edge_points(g, e)) for e in range(n)], list(g["edges"]["src"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--calibrate", action="store_true", help="OSM against the network where both have a track")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ids, lines, src = network_lines()
    # (against the tracks of the other sources: the graph's own `osm` edges are these ways)
    keep = [i for i, v in enumerate(src) if v != "osm"]
    ids, lines, src = [ids[i] for i in keep], [lines[i] for i in keep], [src[i] for i in keep]
    ways = tram_ways()
    near = Near(lines, ids)
    if a.calibrate:
        print(f"OSM's tram ways in use: {len(ways)}, {sum(w['line'].length for w in ways) / 1000:.1f} km; the network {sum(x.length for x in lines) / 1000:.1f} km")
        print("| OSM's kind | km of ways | samples on a track both have | median | 75 % | 90 % | 95 % | 99 % |\n|---|---|---|---|---|---|---|---|")
        for k, km, n, p in table(*calibrate(ways, near)):
            print(f"| {k} | {km:.1f} | {n} | " + (" | ".join(f"{v:.2f} m" for v in p) if p else "- | - | - | - | -") + " |")
        for name in ("ortho", "dtmp"):
            sub = [i for i, s in enumerate(src) if s == name]
            if sub:
                by, m = calibrate(ways, Near([lines[i] for i in sub]))
                d = np.asarray([v for vs in by.values() for v in vs])
                if len(d):
                    print(f"against the {len(sub)} edges of `{name}` alone: {len(d)} samples, median {np.median(d):.2f} m, 90 % {np.percentile(d, 90):.2f} m, 95 % {np.percentile(d, 95):.2f} m")
        return 0
    runs = only(ways, near)
    by = defaultdict(float)
    for r in runs:
        by[r["kind"]] += r["s1"] - r["s0"]
    print(f"OSM alone, farther than {GAP:.0f} m from every edge: {len(runs)} runs, {sum(by.values()) / 1000:.2f} km: "
          + ", ".join(f"{k} {v / 1000:.2f} km" for k, v in sorted(by.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
