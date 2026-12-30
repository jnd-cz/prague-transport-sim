# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overhead line's surveyed supports set right before the build hangs its spans from them (#1234): the gates over both
tracks made one piece, and the supports on a bridge put on their row along its deck.

    python -P -E tools/support_fit.py          # what moves, by bridge and by gates: before and after, and what is left

**Why** (the maintainer, 2026-12-23): portals and supports on bridges are to stand where they do relative to the deck, "to
get rid of manual clicked position or automated reading errors". Of 148 supports placed by hand on bridges 11 stood over
0.5 m past the deck's edge, of DPP's 102 there 23; and a gate's two feet stood up to 2.4 m askew. A click on the orthophoto
errs where the deck is high: the photo is set on the ground, and Krejcárek's deck lies about 1 m aside in it.

**The row** (`rows`, `on_row`): a bridge's supports stand in a row a fixed way in from the deck's edge, each side its own:
0.1-0.4 m on Dvorecký most, 2.0-2.5 m on Čechův. The row is the median of DPP's there (ROW_MIN or more, else all sources'),
taken only where they agree (ROW_SPREAD). A support within ROW_MOVE m of its row goes onto it, square to the track; one
farther off stays and is listed. Lamp posts and the rule's poles are not moved (`tools/catenary.py` deck_edge sets those), nor
is a pole placed on a surveyed lamp post (`surveyed`): the survey's own point is better than a row.

**The gates** (data/truth.json `supportGates`: the stretches with arches or portals, which are twins, which have one foot
in the sources): two supports across the track from each other there are one gate. It stands square to the track at DPP's
foot where one of the two is DPP's, else at the feet's middle; on a bridge its feet on the rows, else its width its own
where both feet are DPP's and the median of the gates round it otherwise. A foot no source has is set across from its other,
one placed by hand beside DPP's own (SAME_FOOT) is left out.

**A pole the maintainer placed** (data/truth.json `tractionPoles`) moves by HOLD m at most unseen: where a gate would move
one farther, or leave it out for DPP's foot beside it, it stays where it was placed, its gate askew, until its card is
answered (tools/gate_feet_review.py; the answers `supportGates` `placed`: `fit` true, or false for one that stays).

A moved point keeps its source and its id, so what the source says is still found by it. The gate goes into the point's meta
(`gate`: arch, twin or portal; `across`: its other foot), from which tools/catenary.py stands no other support between two
gates (GATE_GAP) and names the style.
"""
import json
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from geo import ROOT  # noqa: E402

DECK_REACH = 20.0   # m from the track: a deck's edge looked for no further
ROW_NEAR = 3.0      # m: a support this near the deck's edge, either side of it, may be of its row
ROW_MIN = 4         # supports: fewer make no row
ROW_SPREAD = 0.35   # m: the row's supports' median distance from its median at most; more is no row
DECK_SEAM = 1.2    # m: decks of the survey this near each other across the track are one (Štefánikův most's has a strip out)
ROW_OUT = -0.5      # m: a row farther past the deck's edge is none: the outline is not the deck's there
ROW_MOVE = 1.0      # m across: a support is put on its row from this near
GATE_NEAR = 9.5     # m: a support this near a gates' stretch's line may be a gate's foot
GATE_SKEW = 3.0     # m along the track: two feet this near across from each other are one gate
GATE_WIDE = (8.5, 13.0)  # m between a gate's feet
SAME_FOOT = 3.0     # m: a foot placed by hand this near one of DPP's is that one (gates stand 20 m and more apart)
HOLD = 1.0          # m: a pole the maintainer placed moves farther only on the maintainer's answer
GATE_ROUND = 3      # gates each way whose median width one has whose own is not surveyed on both feet
TWIN_NEAR = 2.5     # m: a twin's place in data/truth.json from its gate's middle; a lone foot's from its support
LAMP = "dtmpoints:lamp"


def _heading(line, m):
    a, b = line.interpolate(max(0.0, m - 1.0)), line.interpolate(min(line.length, m + 1.0))
    d = math.hypot(b.x - a.x, b.y - a.y) or 1.0
    return (b.x - a.x) / d, (b.y - a.y) / d


class Tracks:
    """The graph's edges: the one nearest a point, and a point across one."""

    def __init__(self, pts):
        import shapely
        self.lines = [shapely.LineString(p) if len(p) > 1 else None for p in pts]
        self.ids = [e for e, g in enumerate(self.lines) if g is not None]
        self.tree = shapely.STRtree([self.lines[e] for e in self.ids])

    def nearest(self, x, y):
        """(edge, m along it, lat: + left)."""
        import shapely
        P = shapely.Point(x, y)
        e = self.ids[int(self.tree.nearest(P))]
        m, lat = self.on(e, x, y)
        return e, m, lat

    def on(self, e, x, y):
        import shapely
        m = self.lines[e].project(shapely.Point(x, y))
        q, (hx, hy) = self.lines[e].interpolate(m), _heading(self.lines[e], m)
        lat = hx * (y - q.y) - hy * (x - q.x)
        return m, lat

    def across(self, e, m, lat):
        q, (hx, hy) = self.lines[e].interpolate(m), _heading(self.lines[e], m)
        return q.x - hy * lat, q.y + hx * lat


def deck_lat(decks, tracks, e, m, side, reach=DECK_REACH):
    """m from edge e's track at m out to the edge of the deck it lies on, on one side (+1 left); None where it lies on
    none or the deck goes on past `reach`."""
    import shapely
    a, b = tracks.across(e, m, 0.0), tracks.across(e, m, side * reach)
    ray = shapely.LineString([a, b])
    near = [decks.polys[i] for i in decks.tree.query(ray, predicate="intersects")]
    if not near:
        return None
    cut = shapely.unary_union(near).intersection(ray)
    bits = sorted(sorted(math.hypot(x - a[0], y - a[1]) for x, y in g.coords) for g in getattr(cut, "geoms", [cut]) if g.geom_type == "LineString")
    far = 0.0
    for bit in bits:
        if bit[0] - far > (DECK_SEAM if far else 0.3):
            break
        far = max(far, bit[-1])
    return far if 0.0 < far < reach - 0.05 else None


def rows(at):
    """{key: the row's distance in from the deck's edge}: at [(key, source, distance in)]; the module's text."""
    by = {}
    for key, source, d in at:
        if abs(d) <= ROW_NEAR and source != LAMP:
            by.setdefault(key, []).append((source, d))
    out = {}
    for key, v in by.items():
        for ds in ([d for s, d in v if s == "dtm-ti-wms"], [d for _, d in v]):
            if len(ds) >= ROW_MIN:
                mid = statistics.median(ds)
                if mid >= ROW_OUT and statistics.median(abs(d - mid) for d in ds) <= ROW_SPREAD:
                    out[key] = mid
                    break
    return out


def bridge_of(spans, e, m):
    return next((k for k, (u, v, *_) in enumerate(spans[e] or ()) if u - 4 < m < v + 4), None) if spans else None


def fit(points, pts, spans, decks, gates=None, arms=None):
    """(the points, the report): Survey's points (x, y, wall, meta) with those on bridges on their rows and the gates' feet
    square; pts the edges' points, spans the bridges per edge, decks a catenary.Decks, gates data/truth.json's
    `supportGates`, arms its `supportArms` (each such point's meta gets `alone`: tools/catenary.py hangs no span from it).
    The report: {"rows": {key: distance}, "moved": [...], "left": [...], "gates": [...], "twice": [...], "held": [(a placed
    pole's index, where the fit has it, what it is there)], answered or not}."""
    alone = {q["sid"] for q in (arms or {}).get("poles", ())}
    points = [(*q[:3], {**q[3], "alone": True}) if q[3]["sid"] in alone else q for q in points]
    tracks, out = Tracks(pts), list(points)
    place, at = {}, []
    for i, (x, y, wall, meta) in enumerate(points):
        if wall:
            continue
        e, m, lat = tracks.nearest(x, y)
        if abs(lat) > DECK_REACH:
            continue
        place[i] = [e, m, lat, None, None]
        k = bridge_of(spans, e, m)
        if k is None or decks is None:
            continue
        side = 1 if lat > 0 else -1
        edge = deck_lat(decks, tracks, e, m, side)
        if edge is not None:
            place[i][3:] = [(e, k, side), edge - abs(lat)]
            at.append(((e, k, side), meta["source"], edge - abs(lat)))
    row = rows(at)
    rep = {"rows": row, "moved": [], "left": [], "gates": [], "held": []}
    feet = set()

    def stays(i, to, what):
        """Whether a placed pole the fit has farther off than HOLD, at `to`, stays: no answer lets it go."""
        if i is None or points[i][3]["source"] != "truth" or math.dist(points[i][:2], to) <= HOLD:
            return False
        rep["held"].append((i, to, what))
        got = next((q for q in (gates or {}).get("placed", ()) if math.dist(points[i][:2], (q["x"], q["y"])) < 0.05), None)
        return not (got and got["fit"])
    for g in find_gates(points, place, tracks, gates or {}, twice := set()):
        got = square(g, points, place, tracks, spans, decks, row)
        if got is None:
            rep["left"].append((g["a"], "a gate with no width"))
            continue
        if any([stays(i, p, f"a foot of a gate, {g['name']}") for i, p in got]):
            got = [(i, p if i is None else points[i][:2]) for i, p in got]
        for (i, (x, y)), (_, other) in zip(got, got[::-1]):
            meta = {**(points[i][3] if i is not None else {"source": "truth", "sid": f"foot:{x:.1f},{y:.1f}"}),
                    "gate": g["kind"], "across": [round(v, 3) for v in other]}
            if i is None:
                out.append((x, y, False, meta))
            else:
                feet.add(i)
                out[i] = (x, y, False, meta)
        rep["gates"].append({**g, "feet": [p for _, p in got]})
    for i in sorted(twice):
        foot = min((points[j][:2] for j in place if points[j][3]["source"] == "dtm-ti-wms"), key=lambda p: math.dist(p, points[i][:2]))
        if stays(i, foot, "DPP's foot a second time"):
            twice.discard(i)
            feet.add(i)
    rep["twice"] = sorted(twice)
    for i, (e, m, lat, key, d) in place.items():
        if i in twice or i in feet or key is None or points[i][3]["source"] == LAMP or points[i][3].get("surveyed"):
            continue
        if key not in row:
            if abs(d) > 0.5:
                rep["left"].append((i, "no row on this side", key, d))
            continue
        by = d - row[key]
        if abs(by) > ROW_MOVE:
            rep["left"].append((i, "far off its row", key, d))
        elif abs(by) > 0.02:
            x, y = tracks.across(e, m, lat + (by if lat > 0 else -by))
            out[i] = (x, y, False, points[i][3])
            rep["moved"].append((i, key, d, by))
    return [q for i, q in enumerate(out) if i not in twice], rep


def find_gates(points, place, tracks, gates, twice):
    """[{kind, a, b (the feet's indices, b None where no source has it), name}]: the pairs across the track from each
    other along the stretches of `gates`. Into `twice` go the placed feet that are one of DPP's a second time."""
    import shapely
    out, used = [], set()
    lone, twins = ([(q["x"], q["y"]) for q in gates.get(k, ())] for k in ("lone", "twins"))
    straight = {q["sid"] for q in gates.get("poles", ())}

    def near(q, x, y):
        return any(math.hypot(x - u, y - v) <= TWIN_NEAR for u, v in q)
    for s in gates.get("stretches", ()):
        line = shapely.LineString(s["line"])
        on = []
        for i in place:
            x, y = points[i][:2]
            P = shapely.Point(x, y)
            if i not in used and points[i][3]["sid"] not in straight and points[i][3]["source"] != LAMP and line.distance(P) <= GATE_NEAR and 0 < line.project(P) < line.length:
                on.append(i)
        for i in on:
            if points[i][3]["source"] == "truth" and any(
                    points[j][3]["source"] == "dtm-ti-wms" and math.dist(points[i][:2], points[j][:2]) <= SAME_FOOT for j in on):
                twice.add(i)
        on = [i for i in on if i not in twice]
        pairs = []
        for i in on:
            e, m, lat = place[i][:3]
            for j in on:
                # (across: on the other side of i's track, i the nearer the track's left; each measured on i's edge)
                if j == i or lat <= 0:
                    continue
                mj, lj = tracks.on(e, *points[j][:2])
                if lj < 0 and abs(mj - m) <= GATE_SKEW and GATE_WIDE[0] <= lat - lj <= GATE_WIDE[1]:
                    pairs.append((abs(mj - m), i, j))
        for _, i, j in sorted(pairs):
            if i in used or j in used:
                continue
            used |= {i, j}
            mid = ((points[i][0] + points[j][0]) / 2, (points[i][1] + points[j][1]) / 2)
            kind = "twin" if s["kind"] == "arch" and near(twins, *mid) else s["kind"]
            out.append({"kind": kind, "a": i, "b": j, "name": s["name"], "at": line.project(shapely.Point(mid))})
        for i in on:
            if i not in used and near(lone, *points[i][:2]):
                used.add(i)
                kind = "twin" if s["kind"] == "arch" and near(twins, *points[i][:2]) else s["kind"]
                out.append({"kind": kind, "a": i, "b": None, "name": s["name"], "at": line.project(shapely.Point(points[i][:2]))})
    out.sort(key=lambda g: (g["name"], g["at"]))
    # (each one's width: its own where both feet are DPP's, else the median of the gates round it)
    own = [abs(place[g["a"]][2]) + abs(tracks.on(place[g["a"]][0], *points[g["b"]][:2])[1]) if g["b"] is not None else None for g in out]
    dpp = [g["b"] is not None and all(points[k][3]["source"] == "dtm-ti-wms" for k in (g["a"], g["b"])) for g in out]
    for n, g in enumerate(out):
        around = [w for k, w in enumerate(own) if w is not None and abs(k - n) <= GATE_ROUND and out[k]["name"] == g["name"]]
        g["width"] = own[n] if dpp[n] else statistics.median(around) if around else None
        g["own"] = own[n]
    return out


def square(g, points, place, tracks, spans, decks, row):
    """[(index or None, (x, y)), ...]: a gate's two feet on one line square to the track; None where it has no width."""
    a, b = g["a"], g["b"]
    e, ma, la = place[a][:3]
    feet = [(a, ma, la)] + ([(b, *tracks.on(e, *points[b][:2]))] if b is not None else [])
    dpp = [f for f in feet if points[f[0]][3]["source"] == "dtm-ti-wms"]
    m = statistics.mean(f[1] for f in dpp or feet)
    g["skew"] = abs(feet[0][1] - feet[-1][1])
    side = 1 if la > 0 else -1
    lat = {}
    k = bridge_of(spans, e, m)
    if k is not None and decks is not None:
        for sd, i in ((side, a), (-side, b)):
            key = place[i][3] if i is not None else None
            edge = deck_lat(decks, tracks, e, m, sd)
            if edge is not None and key in row and abs(edge - row[key] - abs(next(f[2] for f in feet if f[0] == i))) <= ROW_MOVE:
                lat[sd] = edge - row[key]   # (else the outline has a gap or a lay-by there)
    if len(lat) < 2:
        if g["width"] is None:
            return None
        if lat:
            (sd, v), = lat.items()
            lat[-sd] = g["width"] - v
        elif len(feet) == 2 and len(dpp) != 1:   # (about the feet's middle)
            mid = (feet[0][2] + feet[1][2]) / 2
            lat = {1: mid + g["width"] / 2, -1: g["width"] / 2 - mid}
        else:                                    # (from DPP's foot, or the one there is)
            _, _, v = (dpp or feet)[0]
            sd = 1 if v > 0 else -1
            lat = {sd: abs(v), -sd: g["width"] - abs(v)}
    return [(a, tracks.across(e, m, side * lat[side])), (b, tracks.across(e, m, -side * lat[-side]))]


def load(root=ROOT):
    """(points, edges' points, bridges, decks, gates, arms) as the build has them."""
    import catenary
    import track_graph

    def read(name):
        with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
            return json.load(fh)
    g = read("city.graph.json")
    edges = [[(x, y) for x, y, *_ in track_graph.edge_points(g, e)] for e in range(len(g["edges"]["a"]))]
    return (catenary.survey_points(root), edges, read("city.structures.json")["bridges"],
            catenary.Decks.of(read("city.dtm.json")["areas"]), *(read("truth.json").get(k) for k in ("supportGates", "supportArms")))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    points, *rest = load()
    _, rep = fit(points, *rest)
    by = {}
    for i, key, d, by_ in rep["moved"]:
        by.setdefault(key, []).append((d, by_))
    print(f"{len(points)} surveyed supports; {len(rep['twice'])} placed feet left out, DPP's stand there; {len(rep['moved'])} on bridges moved onto their row, {len(rep['gates'])} gates squared, {len(rep['left'])} left\n")
    print("| edge, bridge, side | the row, m in from the deck's edge | moved | by m, median | most |\n|---|---|---|---|---|")
    for key, r in sorted(rep["rows"].items()):
        v = sorted(abs(q) for _, q in by.get(key, []))
        print(f"| {key[0]}, {key[1]}, {'left' if key[2] > 0 else 'right'} | {r:.2f} | {len(v)} | {statistics.median(v) if v else 0:.2f} | {max(v, default=0):.2f} |")
    print("\n| gates | kind | number | askew before, median | most | feet moved, median | most | width |\n|---|---|---|---|---|---|---|---|")
    for name, kind in sorted({(g["name"], g["kind"]) for g in rep["gates"]}):
        gs = [g for g in rep["gates"] if (g["name"], g["kind"]) == (name, kind)]
        sk = [g["skew"] for g in gs]
        mv = [math.hypot(points[i][0] - p[0], points[i][1] - p[1]) for g in gs for i, p in zip((g["a"], g["b"]), g["feet"]) if i is not None]
        w = [math.dist(*g["feet"]) for g in gs]
        print(f"| {name} | {kind} | {len(gs)} | {statistics.median(sk):.2f} | {max(sk):.2f} | {statistics.median(mv):.2f} | {max(mv):.2f} | {min(w):.2f}-{max(w):.2f} |")
    went = [(abs(by_), i, "onto its row") for i, _, _, by_ in rep["moved"]]
    went += [(math.dist(points[i][:2], p), i, f"a gate's foot, {g['name']}") for g in rep["gates"] for i, p in zip((g["a"], g["b"]), g["feet"]) if i is not None]
    went = sorted((q for q in went if points[q[1]][3]["source"] == "truth" and q[0] > 0.005), reverse=True)
    print(f"\nplaced by the maintainer and moved, {len(went)}:")
    for d, i, what in went:
        print(f"  {points[i][3]['sid']}: {d:.2f} m, {what}")
    print("\nplaced by the maintainer, and over HOLD m from where the fit has them (the review's):")
    for i, to, what in rep["held"]:
        print(f"  {points[i][3]['sid']}: {math.dist(points[i][:2], to):.2f} m off, {what}")
    print("\nleft where they are:")
    for i, why, *rest in rep["left"]:
        x, y, _, meta = points[i]
        print(f"  {meta['sid']} {meta.get('label') or ''} at {x:.1f},{y:.1f}: {why}" + (f", edge {rest[0][0]}, {rest[1]:.2f} m in from the deck's edge" if rest else ""))


if __name__ == "__main__":
    main()
