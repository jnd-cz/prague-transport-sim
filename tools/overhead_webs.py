# SPDX-License-Identifier: AGPL-3.0-or-later
"""The wire webs over junctions, read on orthophotos, as the city's supports carry them (#1234, the maintainer,
2026-12-24): data/truth.json `overheadWebs` into the feature layer's records and their heights.

    python -P -E tools/overhead_webs.py    # each web in data/city.features.json: its ropes, the wires they hold, its supports

A junction's wires hang from a net: ropes from the poles round it, tied to each other in knots in the air, each holding
the wires it crosses (docs/research/junction-webs-2026-12.md). The rule of tools/catenary.py stands a span across each
track every so often, a pole of its own where it knows none, so a read web takes the place of the rule's spans there.

**A web in truth.json**: `knots` [[x, y], ...], the points in the air where ropes meet; `ropes` [[end, end], ...], an
end the number of a knot, the id of a support's source (`ti:...` DPP's pole, `dtmp:...` a post of the archive's that DPP's
list has not; one within ONE m of a surveyed pole is that pole), or [x, y, "wall"] on a house and [x, y, "wire"] at the last wire it holds; `posts` {id: [x, y, what]}: the
`post`s and `lamp`s of the archive its ropes hang from and those `seen` on the photo alone; `none`: places where the rule
stood a pole and none stands; `moved` {id: [x, y]}: a surveyed pole that stands there and not where its source has it.

**What the build makes of it** (`apply`, after tools/catenary.py city_records): a record a rope (`catenary_rope`: its
`line` from end to end, its `holds` [[edge, m, m along the rope, the first end's side: +1 left as the edge runs], ...]), and the supports its ropes hang from, marked
`web`. A span the rule or a support of the web's carried within REACH m along the track of a hold goes, and a support
of the rule's left with none; so does the rule's pole at a place of `none`, and one beside a post read is that post. A
surveyed pole no rope was read at keeps its own span or arm.
**The heights** (`heights`, tools/tile_features.py): a rope is tied to its support SPAN_OVER m over the rail of the
hold nearest it, a hold lies OVER m over its wire, a knot where the ropes that meet there pull it (straight ropes, each
pulling alike), and no rope is steeper than SLOPE: a hold or a knot near a pole lies higher, a hold on a longer hanger.
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIND = "catenary_rope"
REACH = 10.0       # m along the track from a hold: a span of the rule nearer is the web's (12 took 9 more and left the wire 12.8 m from a hold at Karlovo namesti, 10 leaves 10.5)
CROSS = 25.0       # degrees: a rope at a smaller angle to a track runs along it and holds it not
END = 0.3          # m from a rope's end: a wire nearer is held by the ropes past the knot, not twice
SAME = 0.25        # m along a rope: two tracks this near and alike (a switch's tongues) are one wire
BESIDE = 2.5       # m: a pole of the rule this near a post read is that post, this near a place seen empty it goes
ONE = 0.6          # m: a post read this near a surveyed pole is that pole (the archive has most of DPP's poles as posts of its own, #1234)
EMPTY = 8.0         # m: a post read this near such a place takes the spans of the rule's pole there
ON_WIRE = 1.6      # m: an end at a wire is moved onto the track this near
SPAN_OVER = 6.74   # m over the rail a rope is tied to its support (tools/tile_features.py)
CLEAR, RISE = 0.3, 1.0  # m: a rope at that height this far over a pole's foot stays there, else it is held RISE over the foot (tools/tile_features.py)
OVER = 0.30        # m a rope lies over the wire it holds (src/tileOverhead.js DELTA_RISE)
SLOPE = 0.3        # a rope's steepest (src/tileOverhead.js ROPE_SLOPE)
WHAT = {"lamp": "dtmpoints:lamp", "post": "dtmpoints", "seen": "truth"}   # a post's source in its record


def read(root=ROOT):
    """data/truth.json's webs, [] without them."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as fh:
        return json.load(fh).get("overheadWebs", {}).get("webs", [])


def none_places(webs):
    """[(x, y)] where no pole stands by the readings: the rule stands none near (tools/catenary.py NONE_NEAR)."""
    return [(x, y) for w in webs for x, y in w.get("none", ())]


def moved(pts, webs):
    """The surveyed supports `pts` (x, y, wall, {sid, ...}), those a reading saw standing elsewhere at that place."""
    at = {sid: xy for w in webs for sid, xy in w.get("moved", {}).items()}
    return [(*at[q[3]["sid"]], *q[2:]) if q[3].get("sid") in at else q for q in pts]


class Tracks:
    """The city's edges: `pts` their points, as tools/track_graph.py edge_points gives them."""

    def __init__(self, pts):
        import shapely
        self.lines = [shapely.LineString([q[:2] for q in p]) if len(p) > 1 else None for p in pts]
        self.has = [e for e, g in enumerate(self.lines) if g is not None]
        self.tree = shapely.STRtree([self.lines[e] for e in self.has])
        self.ends = defaultdict(list)     # (a node's place -> [(edge, whether its end)])
        for e in self.has:
            c = self.lines[e].coords
            for q, last in ((c[0], False), (c[-1], True)):
                self.ends[round(q[0], 1), round(q[1], 1)].append((e, last))

    def heading(self, e, m):
        g = self.lines[e]
        a, b = g.interpolate(max(0.0, m - 0.5)), g.interpolate(min(g.length, m + 0.5))
        d = math.hypot(b.x - a.x, b.y - a.y) or 1.0
        return (b.x - a.x) / d, (b.y - a.y) / d

    def side(self, e, m, a, b):
        """The side of an edge's track the end `a` of a rope from a to b holding it at m lies on: +1 left as the edge runs."""
        hx, hy = self.heading(e, m)
        return 1 if hx * (a[1] - b[1]) - hy * (a[0] - b[0]) > 0 else -1

    def nearest(self, x, y, reach):
        """(edge, m, x, y) of the track nearest a point within `reach` m, None where there is none."""
        import shapely
        P = shapely.Point(x, y)
        near = [self.has[i] for i in self.tree.query(P.buffer(reach))]
        e = min(near, key=lambda e: self.lines[e].distance(P), default=None)
        if e is None or self.lines[e].distance(P) > reach:
            return None
        m = self.lines[e].project(P)
        q = self.lines[e].interpolate(m)
        return e, m, q.x, q.y

    def holds(self, a, b, wire=(False, False)):
        """[(edge, m, d)] in the order of d: the tracks a rope from a to b crosses, m along each, d along the rope; at an end
        that is at a `wire`, that track too."""
        import shapely
        L = math.dist(a, b)
        if L < 0.1:
            return []
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        rope, out = shapely.LineString([a, b]), []
        for i in self.tree.query(rope.buffer(0.05)):
            e = self.has[i]
            hit = self.lines[e].intersection(rope)
            for q in [hit] if hit.geom_type == "Point" else getattr(hit, "geoms", []):
                if q.geom_type != "Point":
                    continue
                d, m = (q.x - a[0]) * ux + (q.y - a[1]) * uy, self.lines[e].project(q)
                hx, hy = self.heading(e, m)
                if END <= d <= L - END and abs(hx * uy - hy * ux) >= math.sin(math.radians(CROSS)):
                    out.append((e, m, d))
        for q, at, is_wire in ((a, 0.0, wire[0]), (b, L, wire[1])):
            n = self.nearest(*q, 0.1) if is_wire else None
            if n:
                out.append((n[0], n[1], at))
        kept = []
        for e, m, d in sorted(out, key=lambda t: (t[2], t[0])):
            if kept:
                (h, k), (hx, hy) = self.heading(*kept[-1][:2]), self.heading(e, m)
                if d - kept[-1][2] <= SAME and abs(h * hy - k * hx) < 0.18:
                    continue
            kept.append((e, m, d))
        return kept

    def along(self, e, m, reach):
        """{edge: [(from, to)]}: the track within `reach` m of (edge, m), over the nodes where it goes on ahead."""
        out, todo, seen = defaultdict(list), [(e, m, 1, reach), (e, m, -1, reach)], {}
        while todo:
            e, m, way, left = todo.pop()
            if seen.get((e, way), -1.0) >= left:
                continue
            seen[e, way] = left
            n = self.lines[e].length
            to = m + way * left
            out[e].append((max(0.0, min(m, to)), min(n, max(m, to))))
            rest = left - (n - m if way > 0 else m)
            if rest <= 0:
                continue
            c = self.lines[e].coords
            q, (hx, hy) = c[-1] if way > 0 else c[0], self.heading(e, n if way > 0 else 0.0)
            for f, last in self.ends[round(q[0], 1), round(q[1], 1)]:
                if f == e:
                    continue
                w, k = (-1, self.lines[f].length) if last else (1, 0.0)
                gx, gy = self.heading(f, k)
                if (hx * gx + hy * gy) * way * w > 0.7:
                    todo.append((f, k, w, rest))
        return out


def spans_of(o):
    return [[o.get("edge"), o.get("span"), o.get("side"), o.get("lat")], *(list(s) for s in o.get("also") or ())]


def _find(webs, recs, known, tracks, log):
    """(the webs' ropes with their ends' places, {id: record} of the supports they hang from, the new ones among them)."""
    by, new, used, out = {o["id"]: o for o in recs}, [], {}, []
    survey = {q[3]["sid"]: q for q in known}

    def support(sid, web):
        for kind in ("catenary_pole", "wall_rosette"):
            if f"{kind}:{sid}" in by:
                return by[f"{kind}:{sid}"]
        wall, label = False, None
        if sid in survey:
            x, y, wall, m = survey[sid]
            source, label = m["source"], m.get("label")
        elif sid in web.get("posts", {}):
            x, y, what = web["posts"][sid]
            d, same = min(((math.hypot(q[0] - x, q[1] - y), k) for k, q in survey.items() if not q[2]), default=(math.inf, None))
            if d < ONE:
                log["posts read that are a surveyed pole"] += 1
                return support(same, web)
            source = WHAT[what]
        else:
            return None
        o = {"id": f"{'wall_rosette' if wall else 'catenary_pole'}:{sid}", "kind": "wall_rosette" if wall else "catenary_pole",
             "x": round(x, 3), "y": round(y, 3), "mount": "wall" if wall else "ground", "source": source, **({"label": label} if label else {})}
        by[o["id"]] = o
        new.append(o)
        log["supports the rule had not, " + source] += 1
        return o

    for web in webs:
        for i, rope in enumerate(web["ropes"]):
            ends = []
            for end in rope:
                if isinstance(end, int):
                    ends.append((*web["knots"][end], end, "knot"))
                elif isinstance(end, str):
                    o = support(end, web)
                    if o is None:
                        log["ropes left out, their support not known"] += 1
                        break
                    used[o["id"]] = o
                    ends.append((o["x"], o["y"], o["id"], "wall" if o["kind"] == "wall_rosette" else "pole"))
                elif end[2] == "wall":
                    sid = f"seen:{end[0]:.1f},{end[1]:.1f}"
                    if f"wall_rosette:{sid}" not in by:
                        new.append({"id": f"wall_rosette:{sid}", "kind": "wall_rosette", "x": end[0], "y": end[1], "mount": "wall", "source": "truth"})
                        by[new[-1]["id"]] = new[-1]
                    used[f"wall_rosette:{sid}"] = by[f"wall_rosette:{sid}"]
                    ends.append((end[0], end[1], f"wall_rosette:{sid}", "wall"))
                else:
                    n = tracks.nearest(end[0], end[1], ON_WIRE)
                    if n is None:
                        log["ends at no track"] += 1
                    ends.append((*(n[2:] if n else end[:2]), None, "wire"))
            if len(ends) == 2:
                out.append((web, i, *ends))
    return out, used, new


def _real(recs, used, none, log):
    """(the records, {ids}): a pole of the rule's within BESIDE m of a post a rope read hangs from is that post, which takes
    its spans; so does one within EMPTY m of a pole at a place seen empty (at Nábřeží Kapitána Jaroše the rule keeps two such
    across from a wall, the real posts 6 m off). The ids of the others at empty places, whose spans go with them."""
    posts = [u for u in used.values() if u["kind"] == "catenary_pole"]
    out, empty = [], set()
    for o in recs:
        if o["source"].startswith("rule") and o["id"] not in used and o["kind"] == "catenary_pole":
            bare = any(math.hypot(x - o["x"], y - o["y"]) < BESIDE for x, y in none)
            d, _, post = min(((math.hypot(u["x"] - o["x"], u["y"] - o["y"]), u["id"], u) for u in posts), default=(math.inf, "", None))
            if d < (EMPTY if bare else BESIDE):
                spans = [s for s in spans_of(post) + spans_of(o) if s[0] is not None]
                post["edge"], post["span"], post["side"], post["lat"] = spans[0]
                if len(spans) > 1:
                    post["also"] = spans[1:]
                log["poles of the rule's that are a post read"] += 1
                continue
            if bare:
                empty.add(o["id"])
        out.append(o)
    return out, empty


def apply(recs, webs, pts, known=(), log=None):
    """The city's supports with the webs in the place of the rule's spans (the module's text): `recs` tools/catenary.py
    city_records', `pts` the edges' points, `known` the surveyed supports as (x, y, wall, {sid, source, label}).
    `log`: a Counter of what was done."""
    log = Counter() if log is None else log
    if not webs:
        return recs
    recs = [dict(o) for o in recs]
    tracks = Tracks(pts)
    ropes, used, new = _find(webs, recs, known, tracks, log)
    recs, empty = _real(recs, used, none_places(webs), log)
    for o in new:
        o["style"] = "wall" if o["kind"] == "wall_rosette" else "span"
    recs += new
    out, cover = [], defaultdict(list)
    for web, i, a, b in ropes:
        holds = tracks.holds(a[:2], b[:2], (a[3] == "wire", b[3] == "wire"))
        for e, m, _ in holds:
            for f, runs in tracks.along(e, m, REACH).items():
                cover[f] += runs
        log["ropes"] += 1
        log["holds"] += len(holds)
        out.append({"id": f"{KIND}:{web['id']}:{i}", "kind": KIND, "x": round((a[0] + b[0]) / 2, 3), "y": round((a[1] + b[1]) / 2, 3),
                    "mount": "air", "source": "truth", "web": web["id"], "line": [round(v, 2) for v in (*a[:2], *b[:2])],
                    "ends": [a[2], b[2]], "tied": [a[3], b[3]], "holds": [[e, round(m, 2), round(d, 2), tracks.side(e, m, a, b)] for e, m, d in holds]})
    by = defaultdict(list)
    for o in recs:
        for e, m, *_ in spans_of(o):
            if e is not None:
                by[e, m].append(o)
    gone = {k for k, os_ in by.items() if any(o["id"] in empty for o in os_)
            or any(u <= k[1] <= v for u, v in cover.get(k[0], ())) and any(o["id"] in used or o["source"].startswith("rule") for o in os_)}
    log["spans of the rule's gone"] += len(gone)
    kept = []
    for o in recs:
        old = spans_of(o)
        left = [s for s in old if (s[0], s[1]) not in gone]
        if len(left) < len(old):
            if not left and o["source"].startswith("rule") and o["id"] not in used:
                log["the rule's supports gone"] += 1
                continue
            for k in ("edge", "span", "side", "lat", "also"):
                o.pop(k, None)
            if left:
                o["edge"], o["span"], o["side"], o["lat"] = left[0]
                if len(left) > 1:
                    o["also"] = left[1:]
            else:
                o["style"] = "wall" if o["kind"] == "wall_rosette" else "span"
                if o["id"] not in used:
                    # (a pole with no rope read: it stands, as high as the poles of the web beside it)
                    o["web"] = min(out, key=lambda r: math.hypot(r["x"] - o["x"], r["y"] - o["y"]))["web"]
                    log["surveyed poles with no rope read and no span left"] += 1
        kept.append(o)
    owner = {e: web["id"] for web, _, a, b in ropes for e in (a[2], b[2]) if isinstance(e, str)}
    for o in kept:
        if o["id"] in owner:
            o["web"] = owner[o["id"]]
            if o["kind"] == "catenary_pole" and o.get("style") == "arm":
                o["style"] = "span+arm" if o.get("edge") is not None else "span"
    return kept + out


def heights(recs, rail, wire, under=None, foot=None, log=None):
    """({rope id: (its points [x, y, z, ...] from end to end, `hung` [[point, edge, m, the wire's z], ...])}, {support id:
    the height its ropes are tied at}) of the records with a `web`. `rail(e, m)`: the top of rail; `wire(e, m)`: the wire
    over it, m; `under(e, m)`: whether a structure stands over it, whose wire hangs from the structure; `foot`: {support
    id: its foot's height}."""
    log = Counter() if log is None else log
    ropes = [o for o in recs if o["kind"] == KIND]
    sup = [o for o in recs if o["kind"] in ("catenary_pole", "wall_rosette") and o.get("web")]
    at, lines, places = {}, {}, []          # (a node -> [z, whether it is tied fast, its least, [(node, m)]])
    for o in ropes:
        x0, y0, x1, y1 = o["line"]
        L = math.hypot(x1 - x0, y1 - y0) or 1.0
        nodes = []
        for i, (d, h) in enumerate([(0.0, None), *((h[2], h) for h in o["holds"] or ()), (L, None)]):
            z = rail(h[0], h[1]) if h else None
            if h and (z is None or (under is not None and under(h[0], h[1]))):
                log["holds under a structure"] += 1
                continue
            p = (x0 + (x1 - x0) * d / L, y0 + (y1 - y0) * d / L)
            if h:
                places.append((*p, z, z + wire(h[0], h[1])))
            nodes.append([d, p, h, z])
        lines[o["id"]] = (o, L, nodes)
    if not places:
        return {}, {}
    from scipy.spatial import cKDTree
    tree = cKDTree([p[:2] for p in places])

    def near(x, y):
        return places[int(tree.query((x, y))[1])]
    tops = {}
    for o in sup:
        z = near(o["x"], o["y"])[2] + SPAN_OVER
        f = (foot or {}).get(o["id"])
        tops[o["id"]] = f + RISE if f is not None and math.isfinite(f) and o["kind"] == "catenary_pole" and z < f + CLEAR else z
    links = defaultdict(list)
    named = {}
    for rid, (o, L, nodes) in lines.items():
        keys = []
        for i, (d, p, h, z) in enumerate(nodes):
            if h:      # (at an end that lies at a wire the end is the hold)
                k = (rid, i)
                at[k] = [z + wire(h[0], h[1]) + OVER, False, z + wire(h[0], h[1]) + OVER]
            else:
                end = o["ends"][0 if i == 0 else 1]
                if isinstance(end, int):
                    k = (o["web"], end)
                    at.setdefault(k, [near(*p)[3] + OVER + 0.3, False, None])
                elif end is not None and end in tops:
                    k = end
                    at[k] = [tops[end], True, None]
                else:   # (an end at a wire: as its hold)
                    k = (rid, i)
                    at[k] = [near(*p)[3] + OVER, False, near(*p)[3] + OVER]
            keys.append((k, d))
        named[rid] = keys
        for (k, d), (q, e) in zip(keys, keys[1:]):
            if e - d < 0.05:
                continue
            links[k].append((q, e - d))
            links[q].append((k, e - d))
    for _ in range(400):
        most = 0.0
        for k, v in at.items():
            if v[1] or not links[k]:
                continue
            if v[2] is None:
                w = sum(1.0 / d for _, d in links[k])
                z = sum(at[q][0] / d for q, d in links[k]) / w
            else:
                z = v[2]
            z = max(z, max(at[q][0] - SLOPE * d for q, d in links[k]))   # (a knot close to a pole too: Výstaviště, 1.5 m off)
            most = max(most, abs(z - v[0]))
            v[0] = z
        if most < 0.002:
            break
    out = {}
    for rid, (o, L, nodes) in lines.items():
        p, hung, last = [], [], None
        for (d, q, h, z), (k, _) in zip(nodes, named[rid]):
            if last is not None and d - last < 0.05:    # (the end at a wire and its hold: one point)
                if h:
                    p[-1] = round(at[k][0], 2)
                    hung.append([len(p) // 3 - 1, h[0], h[1], round(z + wire(h[0], h[1]), 2)])
                continue
            if h:
                hung.append([len(p) // 3, h[0], h[1], round(z + wire(h[0], h[1]), 2)])
            p += [round(q[0], 2), round(q[1], 2), round(at[k][0], 2)]
            last = d
        out[rid] = (p, hung)
    return out, {k: round(v, 2) for k, v in tops.items()}


def main():
    import features
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with open(os.path.join(ROOT, "data", "city.features.json"), encoding="utf-8") as fh:
        recs = [o for o in features.records(json.load(fh)["groups"]) if o.get("web")]
    print("| junction | ropes | knots | wires held | supports: DPP's | the archive's posts | its lamps | seen only | poles with no rope read |\n|---|---|---|---|---|---|---|---|---|")
    for w in read():
        mine = [o for o in recs if o["web"] == w["id"]]
        ropes = [o for o in mine if o["kind"] == KIND]
        tied = {e for o in ropes for e in o["ends"]}
        by = Counter(o["source"] for o in mine if o["id"] in tied)
        print(f"| {w['name']} | {len(ropes)} | {len(w['knots'])} | {sum(len(o.get('holds') or ()) for o in ropes)} | {by['dtm-ti-wms']} | {by['dtmpoints']} | "
              f"{by['dtmpoints:lamp']} | {by['truth']} | {sum(o['kind'] != KIND and o['id'] not in tied for o in mine)} |")


if __name__ == "__main__":
    main()
