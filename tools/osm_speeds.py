# SPDX-License-Identifier: AGPL-3.0-or-later
"""Posted speeds and dedicated track along a built line, from the OSM tram ways (the data
OpenRailwayMap shows: `maxspeed` on railway=tram ways).

Every 5 m along the route: the `maxspeed` of the OSM tram way under the track (0 = untagged), and
whether the track is dedicated (no vehicle road along it: its own corridor, where curves may be
canted). Reads the Overpass cache written by build_line.py, writes `speed` into data/lineN.json:
  {"step": 5, "osm": [km/h or 0, ...], "dedicated": [0/1, ...], "source": "..."}
A posted speed in data/truth.json `postedSpeeds` (seen by the maintainer, keyed by the OSM way id) holds over that way's
`maxspeed` (#612); its state against OSM (holds, matches, changed: tools/sources.py fact_state) goes into the
provenance's `facts` (#670, tools/fact_status.py).

The city's track graph (data/city.graph.json, tools/track_graph.py) takes them once for every edge (#715, the city data
model's §2): data/city.speeds.json, each edge's posted speeds as `runs` [[from, to, km/h], ...] in metres from its first
node (0: untagged), from every tram way of the city's OSM extract, and the way trams run on the edge: `dir` 1 from its
first node to its second, -1 the other way, 0 both or unknown (OSM draws each track as a way of its own, one-way on 2,169
of 2,625; no tram way posts a speed per direction). Which way lies along an edge is sampled every 5 m; where it changes,
the run ends at the OSM node the two ways share (or the way's end where it stops), projected onto the edge, not at a
sample, which rounded the change by up to 2.5 m (the maintainer, #715, 2026-11-30). Not yet: whether the track is
dedicated (it reads the roads beside it).

Usage:  python tools/osm_speeds.py --line 22
        python -P -E tools/osm_speeds.py --graph    # data/city.speeds.json
"""
import glob
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 5.0
CELL = 20.0  # m: the grids' cell
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
import sources  # noqa: E402


def speed(tags):
    v = (tags or {}).get("maxspeed", "")
    try:
        return int(str(v).split(";")[0].split()[0])
    except (ValueError, IndexError):  # untagged, "none", "walk"
        return 0


def corrections(truth):
    """data/truth.json `postedSpeeds` by OSM way id."""
    return {f["way"]: f for f in truth.get("postedSpeeds", [])}


def way_speeds(els, fixes):
    """Each tram way's posted speed: its `maxspeed`, or the correction for it, which applies whatever OSM tags; and
    each correction's state against what OSM tags now (sources.fact_state: `osm` is what the way tagged when the fact
    was recorded)."""
    out, facts = {}, []
    for w in els:
        if w["type"] != "way":
            continue
        v = speed(w.get("tags"))
        f = fixes.get(w["id"])
        if f:
            facts.append({"id": sources.fact_id("postedSpeeds", f), "state": sources.fact_state(f["maxspeed"], f["osm"], v or None),
                          "way": w["id"], "now": v or None, "recorded": f["osm"], "fact": f["maxspeed"]})
            v = f["maxspeed"]
        out[w["id"]] = v
    return out, facts


def seg_dist(p, a, b):
    sx, sy = b[0] - a[0], b[1] - a[1]
    l2 = sx * sx + sy * sy or 1e-9
    u = max(0.0, min(1.0, ((p[0] - a[0]) * sx + (p[1] - a[1]) * sy) / l2))
    return math.hypot(a[0] + sx * u - p[0], a[1] + sy * u - p[1]), sx, sy


def road_grid(roads):
    """The vehicle roads (centre line + width) in a CELL grid, for the dedicated test."""
    rgrid = {}
    for r in roads:
        half = r.get("w", 6) / 2
        for a, b in zip(r["p"], r["p"][1:]):
            for ix in range(int(min(a[0], b[0]) // CELL), int(max(a[0], b[0]) // CELL) + 1):
                for iy in range(int(min(a[1], b[1]) // CELL), int(max(a[1], b[1]) // CELL) + 1):
                    rgrid.setdefault((ix, iy), []).append((a, b, half))
    return rgrid


def in_street(rgrid, p):
    """Whether a point of a track lies in a road: within its half width and a metre of its centre line."""
    key = (int(p[0] // CELL), int(p[1] // CELL))
    for ix in (key[0] - 1, key[0], key[0] + 1):
        for iy in (key[1] - 1, key[1], key[1] + 1):
            for ca, cb, half in rgrid.get((ix, iy), []):
                if seg_dist(p, ca, cb)[0] < half + 1.0:
                    return True
    return False


def corridors(ded):
    """The dedicated samples with the stretches shorter than 60 m taken out: junction gaps, not corridors."""
    n = len(ded)
    k = 0
    while k < n:
        if ded[k]:
            j = k
            while j < n and ded[j]:
                j += 1
            if (j - k) * STEP < 60:
                for m in range(k, j):
                    ded[m] = 0
            k = j
        else:
            k += 1
    return ded


def dedicated(path, roads):
    """speed.dedicated every STEP m of a path alone (tools/edge_cant.py: an edge's path has its speeds from the
    graph's runs): 1 where no vehicle road runs along the track, in stretches of 60 m and more."""
    rgrid = road_grid(roads)
    acc = [0.0]
    for a, b in zip(path, path[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    ded, i, s = [], 0, 0.0
    while s <= acc[-1]:
        while i < len(path) - 2 and acc[i + 1] < s:
            i += 1
        a, b = path[i], path[i + 1]
        u = (s - acc[i]) / (acc[i + 1] - acc[i] or 1e-9)
        ded.append(0 if in_street(rgrid, (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)) else 1)
        s += STEP
    return corridors(ded)


def along(path, els, nodes, roads, speeds):
    """speed.osm and speed.dedicated every STEP m of path, and how many samples each way gave."""
    # way segments with their speed, in a 20 m grid
    grid = {}
    for w in els:
        if w["type"] != "way":
            continue
        pts = [nodes[n] for n in w["nodes"] if n in nodes]
        for a, b in zip(pts, pts[1:]):
            for ix in range(int(min(a[0], b[0]) // CELL), int(max(a[0], b[0]) // CELL) + 1):
                for iy in range(int(min(a[1], b[1]) // CELL), int(max(a[1], b[1]) // CELL) + 1):
                    grid.setdefault((ix, iy), []).append((a, b, speeds[w["id"]], w["id"]))

    rgrid = road_grid(roads)

    acc = [0.0]
    for a, b in zip(path, path[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    osm, ded, by_way = [], [], {}
    i = 0
    s = 0.0
    while s <= acc[-1]:
        while i < len(path) - 2 and acc[i + 1] < s:
            i += 1
        a, b = path[i], path[i + 1]
        seg = acc[i + 1] - acc[i] or 1e-9
        u = (s - acc[i]) / seg
        p = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
        hx, hy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        key = (int(p[0] // CELL), int(p[1] // CELL))
        best, bd, way = 0, 2.0, None
        for ca, cb, v, wid in grid.get(key, []):
            d, sx, sy = seg_dist(p, ca, cb)
            l = math.hypot(sx, sy) or 1
            if d < bd and abs((sx * hx + sy * hy) / l) > 0.7:
                best, bd, way = v, d, wid
        osm.append(best)
        if way is not None:
            by_way[way] = by_way.get(way, 0) + 1
        ded.append(0 if in_street(rgrid, p) else 1)
        s += STEP

    return osm, corridors(ded), by_way


MATCH = 2.0, 0.7  # m, |cos|: a sample's way lies this near and runs this close to the track's direction (as along())
ALONG = 0.95      # |cos|: a way votes for the way trams run on an edge only running this close along it (18°): in a grid of
                  # crossings a crossing way within MATCH voted a 7.7 m edge against its own track's direction (line 9)


TIE = 0.5         # m: a way this much farther than the nearest is as near (two tracks converging at a fork)


def own_way(seen):
    """[(s, near, way)]: each sample's way, from `seen` [(s, {way: (d, ...)} within MATCH)]: the nearest, but a way
    that is nearest only by a hair is the edge's own (the one most of its samples have nearest): one whose every
    nearest sample has the edge's own way within TIE m as well. At a fork the two tracks' ways converge: within 6 m of
    the switch north of Okrouhlická the western curve's way (maxspeed 10) lay 0.1 m from the straight's edge, nearer
    than the straight's own way, and gave every route to Ke Stírce 10 km/h over 11 m of a straight (#1268). A way the
    track goes on by stays its own, the sample at their shared node too (its stretch is cut there, `_cut`)."""
    nearest = [min(near, key=lambda w: near[w][0]) if near else None for _, near in seen]
    count = {}
    for w in nearest:
        if w is not None:
            count[w] = count.get(w, 0) + 1
    if not count:
        return [(s, near, None) for s, near in seen]
    own = max(count, key=lambda w: count[w])
    hair = {w for w in count if w != own}
    for (s, near), w in zip(seen, nearest):
        if w in hair and not (own in near and near[own][0] <= near[w][0] + TIE):
            hair.discard(w)
    return [(s, near, own if w in hair else w) for (s, near), w in zip(seen, nearest)]


def oneway(tags):
    """1: trams run the way's direction only; -1: against it only; 0: both ways or untagged."""
    v = (tags or {}).get("oneway")
    return 1 if v in ("yes", "true", "1") else -1 if v == "-1" else 0


def _project(path, acc, p):
    """(s, distance) of point p on the polyline `path` (`acc` its points' metres along it)."""
    best = (0.0, float("inf"))
    for j, (a, b) in enumerate(zip(path, path[1:])):
        d, sx, sy = seg_dist(p, a, b)
        if d < best[1]:
            l2 = sx * sx + sy * sy or 1e-9
            u = max(0.0, min(1.0, ((p[0] - a[0]) * sx + (p[1] - a[1]) * sy) / l2))
            best = (acc[j] + u * math.sqrt(l2), d)
    return best


def _cut(path, acc, pts_of, wa, wb, sa, sb):
    """Where along an edge way wa's stretch gives way to wb's (None: no way there), between their samples at sa and sb:
    the node the two ways share, or the way's end where only one is there, projected onto the edge within MATCH m and
    between the two samples (they saw which way lies there), the one nearest their middle; else the middle."""
    if wa is not None and wb is not None:
        keys = {(round(x, 3), round(y, 3)) for x, y in pts_of[wa]}
        cands = [p for p in pts_of[wb] if (round(p[0], 3), round(p[1], 3)) in keys]
    else:
        w = pts_of[wa if wa is not None else wb]
        cands = [w[0], w[-1]]
    mid, best = (sa + sb) / 2, None
    for p in cands:
        s, d = _project(path, acc, p)
        if d <= MATCH[0] and sa - 1e-6 <= s <= sb + 1e-6 and (best is None or abs(s - mid) < abs(best - mid)):
            best = s
    return mid if best is None else best


def edge_runs(samples, path, acc, pts_of):
    """[[from, to, km/h], ...] of one edge from its samples [(s, km/h, way or None)]: the stretches of one way each,
    ended where the ways change (`_cut`), then those of one speed joined."""
    runs = []
    for s, v, w in samples:
        if runs and runs[-1][3] == w:
            runs[-1][1] = s
        else:
            runs.append([s, s, v, w])
    for a, b in zip(runs, runs[1:]):
        c = min(max(_cut(path, acc, pts_of, a[3], b[3], a[1], b[0]), a[0]), b[1])
        a[1] = b[0] = c
    runs[0][0], runs[-1][1] = 0.0, acc[-1]
    out = []
    for f, t, v, _ in runs:
        if out and out[-1][2] == v:
            out[-1][1] = round(t, 2)
        elif t - f > 1e-6 or not out:
            out.append([round(f, 2), round(t, 2), v])
    return out


def graph_speeds(g, ways, xy, fixes):
    """Every edge of the graph g: (its posted speeds' runs [[from, to, km/h], ...] in metres from its first node, the way
    trams run on it), from `ways` (OSM elements with their `geometry`, as tools/osm_local.py gives them; xy(lats, lons)
    the frame's conversion), and the postedSpeeds facts' states for the ways under the edges."""
    import track_graph
    speeds, facts = way_speeds([dict(w, type="way") for w in ways], fixes)
    grid, pts_of = {}, {}
    for w in ways:
        xs, ys = xy([q["lat"] for q in w["geometry"]], [q["lon"] for q in w["geometry"]])
        pts = list(zip([float(v) for v in xs], [float(v) for v in ys]))
        pts_of[w["id"]] = pts
        one = oneway(w.get("tags"))
        for a, b in zip(pts, pts[1:]):
            for ix in range(int(min(a[0], b[0]) // CELL), int(max(a[0], b[0]) // CELL) + 1):
                for iy in range(int(min(a[1], b[1]) // CELL), int(max(a[1], b[1]) // CELL) + 1):
                    grid.setdefault((ix, iy), []).append((a, b, speeds[w["id"]], w["id"], one))
    out_v, out_dir, by_way = [], [], {}
    for i in range(len(g["edges"]["a"])):
        path = track_graph.edge_points(g, i)
        acc = [0.0]
        for a, b in zip(path, path[1:]):
            acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        votes, j, s = {1: 0, -1: 0, 0: 0}, 0, 0.0
        n = max(1, math.ceil(acc[-1] / STEP - 1e-9))
        seen = []   # (s, {way: (d, km/h, vote, aligned)} within MATCH) every STEP m
        for k in range(n + 1):
            s = min(acc[-1], k * STEP)
            while j < len(path) - 2 and acc[j + 1] < s:
                j += 1
            a, b = path[j], path[j + 1] if len(path) > 1 else path[j]
            seg = (acc[j + 1] - acc[j]) if len(path) > 1 else 0.0
            seg = seg or 1e-9
            u = (s - acc[j]) / seg
            p = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            hx, hy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
            near = {}
            for ca, cb, v, wid, one in grid.get((int(p[0] // CELL), int(p[1] // CELL)), []):
                d, sx, sy = seg_dist(p, ca, cb)
                ln = math.hypot(sx, sy) or 1
                cos = (sx * hx + sy * hy) / ln
                if d < MATCH[0] and abs(cos) > MATCH[1] and (wid not in near or d < near[wid][0]):
                    near[wid] = (d, v, one * (1 if cos > 0 else -1), abs(cos) > ALONG)
            seen.append((s, near))
        vs = []   # (s, km/h, way)
        for s, near, way in own_way(seen):
            d, v, vote, aligned = near[way] if way is not None else (0, 0, 0, False)
            vs.append((s, v, way))
            if way is not None:
                by_way[way] = by_way.get(way, 0) + 1
                if aligned:
                    votes[vote] += 1
        out_v.append(edge_runs(vs, path, acc, pts_of))
        # (the way trams run: what most of its samples' ways say; both ways where they say so or disagree)
        out_dir.append(1 if votes[1] > votes[-1] + votes[0] else -1 if votes[-1] > votes[1] + votes[0] else 0)
    return out_v, out_dir, [f for f in facts if by_way.get(f["way"])], by_way


def write_graph(dst=None):
    """data/city.speeds.json from data/city.graph.json and every tram way of the city's OSM extract."""
    from geo import Frame
    from atomic import replacing
    import osm_local
    graph = os.path.join(ROOT, "data", "city.graph.json")
    if not os.path.exists(graph):
        sys.exit("no data/city.graph.json: tools/track_graph.py first")
    g = json.load(open(graph, encoding="utf-8"))
    ways = osm_local.ways(lambda t: t.get("railway") == "tram")
    fixes = corrections(json.load(open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8")))
    v, d, facts, by_way = graph_speeds(g, ways, Frame().xy, fixes)
    out = {"format": 2, "graph": g["build"], "runs": v, "dir": d,
           "source": "OpenStreetMap railway=tram maxspeed and oneway (as shown by OpenRailwayMap)"}
    n = sum(1 for x in v for _ in x)
    tagged = sum(1 for x in v for r in x if r[2])
    held = sum(by_way.get(w, 0) for w in fixes)   # (samples along the ways a fact holds)
    out["provenance"] = sources.stamp("osm_speeds.py", {"osm": sources.entry(
        "speeds", [held, tagged, n - tagged], "the edges' runs: samples on the facts' ways, runs posted, runs untagged")},
        facts={"postedSpeeds": facts})
    out["attribution"] = sources.attribution(out["provenance"])
    dst = dst or os.path.join(ROOT, "data", "city.speeds.json")
    with replacing(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    metres = sum(r[1] - r[0] for x in v for r in x)
    posted = sum(r[1] - r[0] for x in v for r in x if r[2])
    print(f"the graph's speeds ({g['build']}): {len(v)} edges, {n} runs, maxspeed on {100 * posted / max(metres, 1):.0f} % "
          f"of {metres / 1000:.1f} km; "
          f"trams run one way on {sum(1 for x in d if x)} edges, both or unknown on {sum(1 for x in d if not x)}; "
          f"{len(by_way)} of {len(ways)} tram ways met; wrote {os.path.relpath(dst, ROOT)}")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--graph" in sys.argv:
        write_graph()
        return
    from geo import Frame
    from atomic import replacing
    line_id = sys.argv[sys.argv.index("--line") + 1] if "--line" in sys.argv else "22"
    dst = os.path.join(ROOT, "data", f"line{line_id}.json")
    line = json.load(open(dst, encoding="utf-8"))
    F = Frame()  # the city frame: the one conversion (tools/geo.py)

    # the Overpass cache of this line's tracks (a run like 9 -> 10 has its own folder, line 22 the raw/ root;
    # another line's answers there are not this line's, #87)
    cands = glob.glob(os.path.join(ROOT, "raw", f"run{line_id}-*", "tracks.json")) + [
        os.path.join(ROOT, "raw", f"line{line_id}", "tracks.json")] + (
        [os.path.join(ROOT, "raw", "tracks.json")] if line_id == "22" else [])
    src = next((p for p in cands if os.path.exists(p)), None) or sys.exit(
        f"no cached tracks for line {line_id}: run build_line.py first")
    els = json.load(open(src, encoding="utf-8"))["elements"]
    nodes = {e["id"]: tuple(float(v) for v in F.xy(e["lat"], e["lon"])) for e in els if e["type"] == "node"}
    fixes = corrections(json.load(open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8")))
    roads = [r for r in line["roads"] if not r.get("f") and r.get("c")]
    speeds, facts = way_speeds(els, fixes)
    osm, ded, by_way = along(line["path"], els, nodes, roads, speeds)
    held = sum(by_way.get(w, 0) for w in fixes)
    facts = [f for f in facts if by_way.get(f["way"])]  # the ways under this line's track
    for f in facts:
        print(f"{f['id']}: {f['state']}, OSM {f['now'] or 'none'}; {by_way[f['way']]} samples at {f['fact']} km/h")

    # (#715 step 2: the posted speeds read along the line's route from the city graph's runs, which end at the OSM nodes
    # where the speed changes, where the line has its route and the graph's speeds are of its graph; the dedicated track
    # and the facts' places stay the line's own sampling: the graph has no roads beside its edges yet)
    source = "OpenStreetMap railway=tram maxspeed (as shown by OpenRailwayMap)"
    city = os.path.join(ROOT, "data", "city.speeds.json")
    route = line.get("route")
    if route and route.get("path") and os.path.exists(city):
        sp = json.load(open(city, encoding="utf-8"))
        if sp.get("format") == 2 and sp["graph"] == route["graph"]:
            import edge_lists
            own, osm = osm, edge_lists.speeds(route["path"], sp["runs"], len(osm), STEP)
            moved = sum(1 for a, b in zip(own, osm) if a != b)
            print(f"line {line_id}: speeds from the city graph's runs along the route; {moved} of {len(osm)} samples "
                  f"differ from the line's own sampling")
            source += ", read along the route from the city graph's runs (data/city.speeds.json)"
    line["speed"] = {"step": STEP, "osm": osm, "dedicated": ded, "source": source}
    # (a sample without a posted speed is 0: the game's curvature and switch limits hold there)
    tagged = sum(1 for v in osm if v)
    line["provenance"] = sources.stamp("osm_speeds.py", {"speed": sources.entry(
        "speeds", [held, tagged - held, len(osm) - tagged], f"{STEP:g} m samples")}, line.get("provenance"),
        facts={"postedSpeeds": facts})
    line["attribution"] = sources.attribution(line["provenance"])
    # (written whole and renamed: tools/rebuild.py runs other steps that read this file at the same time)
    with replacing(dst, "w", encoding="utf-8") as fh:
        json.dump(line, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"line {line_id}: {len(osm)} samples, maxspeed on {100 * tagged / len(osm):.0f} % "
          f"({', '.join(f'{v}: {osm.count(v)}' for v in sorted(set(osm)) if v)}), dedicated {100 * sum(ded) / len(ded):.0f} %")


if __name__ == "__main__":
    main()
