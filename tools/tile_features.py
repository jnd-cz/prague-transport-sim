# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's placed objects cut to its 500 m tiles, each with the height of the ground it stands on (#715 stage D,
#31): what the page draws a tile's street detail and furniture from, so that Start needs only the window's tiles.

    python -P -E tools/tile_features.py    # the tiles' features layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure

**From** the city's feature layer (data/city.features.json, tools/features.py --city: the covers, inlets and hydrants,
the benches, bins, stands, bollards and railings, the lights, poles, signs and shelters; 312,639 records on batch L's
data) and the ground of the city's tiles (data/tiles/TILE.ground.bin).

**What the build now gives, that the page asked of the ground per record at load** (src/streets.js buildStreetDetail,
src/furniture.js buildFurniture: `ground.surface(x, y)` for each of a line's records, and the track's height for a
cover between the rails): `gz`, the height of the tiles' ground under the record: the highest triangle there, the bed
of a paved track among them (so a cover between the rails lies on the bed with no rule of its own); null off the
tiles' ground.

**A support stands on its track's structure** (#1174): the tiles' ground holds one level a place, so under a bridge it is
the ground below the deck, and a catenary pole there stood from the river or the valley up to the wire (455 of the
city's 11,256 more than 2 m under their own rail on batch N's data, 144 of them on the Barrandov line's viaducts). A support
carries a track (`edge`, `span`: m along it): where that track's top of rail (data/city.heights.json) stands more than
STAND m over the ground under the support, the support stands on the track's structure, its foot FOOT m under the rail,
and its `on` says so (`track`; `ground` where it stands on the ground; a tile's group has the column where one of its
records stands off the ground). A support that only a junction's web hangs from carries no track, and takes the one of
the hold nearest it, as its ropes' height does (`web_tracks`, #1234). A support whose rail is more than STAND m *under*
the ground there keeps the ground's height and is counted (110 on batch N's data, 75 of them surveyed: a pole on a
slope or a wall's top above its track, or by a track under a structure, where no pole is drawn). A wall rosette hangs
at its span's height, so its `gz` is the ground's.

**The height each span hangs from** (`hangs`, #1059: the page worked it out per tile at each start, src/tileOverhead.js
before #1055's sweep): `hz`, a support's anchor height for the span it carries (m above sea level), and each `also`
entry's fifth value for its own: a span hangs SPAN_OVER m over its track's top of rail as the tiles draw it
(`drawn_rails`); a span whose two anchors carry
spans over several tracks hangs at the highest of them (one wire between the anchors, #1174); a pole on ground over
that height, or less than CLEAR m under it, holds it RISE m over its foot (a pole on a slope or a wall's top above its
track, #1174, #1234); a wall rosette and an air node hold it at the span's height; a gate's span hangs lower, between its legs (GATE_OVER, #1234). None where no span hangs there: the track is under a structure at the span
(the wire file's `roofs`, tools/edge_wire.py: the wire hangs from the structure; where the file has none, a wire LOW m
or more under normal), the track has no height, or a lone anchor stands more than ARM_MAX m off its track (no bracket
arm reaches). The build sees every tile at once, so a span whose anchors lie in two tiles hangs at one height.

**A junction's web** (#1234, tools/overhead_webs.py): a rope's record gets its points with their heights (`p`: [x, y, z,
...] from end to end), `hung` (the wires it holds: [the point's number, edge, m, the wire's height, the way it runs x, y])
and `tied` (what each end is: `pole`, `wall`, `knot` or `wire`), and a support its ropes hang from `rope`, the height they
are tied at: the page draws them as they stand.

**A point on a deck** (#1174): the survey's points (covers, inlets, lights, poles, signs) carry no level, and a point
inside a deck's outline (the survey's areas of level 1 or more, as the page reads them: tools/zps_decks.py PageDecks)
may lie on the deck or on the street under it. Where the deck stands more than DECK_OVER m over the tiles' ground there
(2,038 records on batch N's data, the deck a median 8.7 m up), the record stands on the deck (DECK_LIFT over it, `on`:
`deck`) where data/truth.json's `deckPoints` says so, or where under the deck is the water or no surveyed surface
(`open`: 792; src/terrain.js deckOver's rule for a line's own world, #1138); where the survey has a street under the
deck too (`street`: 1,246) it keeps the ground's until the review set by rule and sample (tools/deck_points_review.py)
calibrates a rule for it. An answer that says `deck` holds under a lower deck too (#1638). Each decision is counted by
the record's group (GROUPS).

**A shelter's stop by name** (#1058): `name`, the timetable's name of its `stop` (data/city.stops.json), beside it,
for the name on its fascia (src/platforms.js buildShelters): a tile has no line's platforms to look it up in.

**Where a record goes:** to the tile its point lies in. Every kind goes, drawn yet or not, so that a kind the page
learns to draw needs no build.

**A street lamp's type** (#1089): `lamp`, `lampBy`, `mast` and `heading`, by tools/lamp_types.py; `xmas`, its Christmas
figure, only in a tile that has one; `wire`, the wire over the street a lamp hangs on (tools/lamp_wires.py), as `xmas`. A wire is
tied to the walls of the tiles' buildings (tools/tile_objects.py, before this); one that ends in the air stops the build.

**A bicycle parking's stands** (#720: the page spread them at each start, src/furniture.js): `stands`, each stand's x,
y and the ground's height under it, [x, y, gz, ...] a record: (capacity + 1) // 2 of them (one without a capacity),
STAND_GAP m apart side by side along its front, the row's middle at the record's point. On a slope each stands on its
own ground; the page stood them all at the record's. A stand whose ground is more than STAND_STEP m from the
record's keeps the record's height: there it reaches onto another level (a stairwell's edge by the railway bridge at
Vyšehrad stood one 3.9 m up).

**A tile's file** (tools/tile_file.py), beside its ground's: the header is a feature file of the tile's records
(`version`, `groups`: each group's columns as data/city.features.json has them, cut to the tile, with `gz`); no payload.
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "features"
KEYS = ("kind", "source", "mount")   # a group's own; every other key that is a list as long as its `id` is a column
SUPPORTS = ("catenary_pole",)        # the kinds that stand on their track's structure where it is over the ground
STAND = 2.0     # m: a support's rail this far over the ground under it: it stands on the track's structure (#1174)
FOOT = 0.5      # m: such a support's foot under its rail: inside the deck or the bed the track lies on
DECK_OVER = 2.0  # m: a deck this far over the tiles' ground under a point: the point may lie on it (#1174)
DECK_LIFT = 0.02  # m: a point on a deck lies this far over it (src/terrain.js deckOver)
GROUPS = {   # a kind's group, for the decisions on decks and the review set's classes (tools/deck_points_review.py)
    **dict.fromkeys(("manhole", "valve_cap", "hydrant_cap", "gutter_inlet"), "cover"),
    **dict.fromkeys(("light_on_pole", "decorative_light_on_pole"), "light"),
    **dict.fromkeys(("pole", "traffic_sign", "signal", "stop_sign", "light_signal", "bollard", "pole_low_voltage",
                     "warning_beacon", "lattice_mast"), "post"),
}
# (their own rules, a wall's, the air's)
NOT_ON_DECKS = ("catenary_pole", "wall_rosette", "catenary_node", "catenary_rope", "light_on_building", "signal_on_building")
HANGS = ("catenary_pole", "wall_rosette", "catenary_node")   # the kinds a span hangs from (`hangs`)
SPAN_OVER = 6.74   # m over the top of rail a span hangs from (src/catenary.js, a line's world)
GATE_OVER = {'gate:arch': 6.05, 'gate:twin': 6.05, 'gate:portal': 5.9}   # m: between a gate's legs, tied to them (docs/research/overhead-supports.md, #1234)
LINE_GAP = 60.0    # m along: two arches this near carry each track's feeder line from one to the other (`gate_lines`)
CLEAR = 0.3        # m: a span at its normal height this far over a pole's foot stays there: 0.4 m on the wall by the embankment (059 12, a photo, #1234)
RISE = 1.0         # m over its foot a pole on ground over its span's height holds the span: the masts there stand 1.0 to 1.8 m out of it by their shadows (#1174, #1234)
ARM_MAX = 9.0      # m off its track: a lone anchor farther carries no bracket arm (tools/catenary.py ARM)
LOW = 0.3          # m under its normal height: the wire there hangs from a structure (where the wire file has no roofs)
STAND_GAP = 1.0    # m between a bicycle parking's stands, side by side (docs/research/osm2world/objects.md, idea 8)
STAND_STEP = 0.3   # m: a stand whose ground is this far from its record's stands at the record's height (another level)


def stands(g, z, zs, ground):
    """A bicycle parking group's `stands` column (the module's text): its records' stands, [x, y, gz, ...] each, the
    ground asked at each stand and moved as the record's height was from the ground's at its point (`z` the record's
    heights, `zs` the ground's there: a record on a deck keeps its stands on it)."""
    xy = np.asarray(g["xy"], float).reshape(-1, 2)
    caps = g.get("capacity") or [None] * len(xy)
    head = g.get("heading") or [0] * len(xy)
    pts, own = [], []
    for i, (x, y) in enumerate(xy.tolist()):
        n = max(1, -(-(caps[i] or 2) // 2))
        h = math.radians(head[i] or 0)
        for k in range(n):
            a = (k - (n - 1) / 2) * STAND_GAP   # (along the front: at right angles to the way it faces)
            pts.append((x - a * math.cos(h), y + a * math.sin(h)))
            own.append(i)
    gz = ground(np.array([p[0] for p in pts]), np.array([p[1] for p in pts])) if pts else np.zeros(0)
    out = [[] for _ in xy]
    for (px, py), i, zg in zip(pts, own, gz.tolist()):
        lift = z[i] - zs[i] if math.isfinite(z[i]) and math.isfinite(zs[i]) else 0.0
        zr = z[i] if math.isfinite(z[i]) else None
        zz = zg + lift if math.isfinite(zg) and (zr is None or abs(zg + lift - zr) <= STAND_STEP) else zr
        out[i] += [round(px, 2), round(py, 2), None if zz is None else round(float(zz), 2)]
    return out


def columns(group):
    """The names of a group's per-record columns (`xy` holds two numbers a record)."""
    n = len(group["id"])
    return [k for k, v in group.items() if k != "xy" and isinstance(v, list) and len(v) == n]


def stop_names(root=ROOT):
    """{GTFS stop id: its name} of data/city.stops.json; {} without it."""
    path = os.path.join(root, "data", "city.stops.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {s["id"]: s["name"] for s in json.load(f)["stops"] if s.get("id") and s.get("name")}


def rails(heights):
    """rail(edge, m): the top of rail m metres along an edge (data/city.heights.json: every `step` m from the edge's
    first node), None where the edge has none."""
    import tile_tracks
    step, Z, edges = heights["step"], heights["z"], {}

    def rail(e, m):
        if e is None or m is None or not 0 <= int(e) < len(Z):
            return None
        e = int(e)
        if e not in edges:
            edges[e] = tile_tracks.heights_of(Z[e])
        z = edges[e]
        if not z:
            return None
        k = max(m / step, 0.0)
        i = int(k)
        return z[-1] if i >= len(z) - 1 else z[i] + (z[i + 1] - z[i]) * (k - i)
    return rail


def drawn_rails(heights, graph):
    """rail(edge, m) as the tiles' tracks draw it (tools/tile_tracks.py edge_points: the heights at the edge's own
    points and where the profile bends between them, #1407, straight between those), None where the edge has none: a span hangs over the rail as drawn (the heights
    every 2 m hold steps a track point's line passes over: 0.35 m on edge 2536, whose span hung 0.34 m off the drawn
    rail)."""
    import tile_tracks
    import track_graph
    edges = {}

    def rail(e, m):
        if e is None or m is None or not 0 <= int(e) < len(heights["z"]):
            return None
        e = int(e)
        if e not in edges:
            z, pts = tile_tracks.heights_of(heights["z"][e]), track_graph.edge_points(graph, e)
            P = tile_tracks.edge_points(pts, z, heights["step"], [], None) if z and len(pts) > 1 else None
            edges[e] = (np.array([p[5] for p in P]), np.array([p[2] for p in P])) if P else None
        if edges[e] is None:
            return None
        return float(np.interp(m, *edges[e]))
    return rail


def web_tracks(groups):
    """{support id: (edge, m)}: the hold nearest each support that carries no track of its own, only ropes of a junction's
    web (tools/overhead_webs.py): of the wires the webs hold, as their ropes are tied by (heights() there)."""
    holds, at = [], []
    for g in groups:
        for (x0, y0, x1, y1), hung in zip(g.get("line") or (), g.get("holds") or ()):
            length = math.hypot(x1 - x0, y1 - y0) or 1.0
            for e, m, d, *_ in hung or ():
                holds.append((e, m))
                at.append((x0 + (x1 - x0) * d / length, y0 + (y1 - y0) * d / length))
    if not at:
        return {}
    at, out = np.asarray(at, float), {}
    for g in groups:
        if g["kind"] not in SUPPORTS or "web" not in g:
            continue
        for i, (fid, web) in enumerate(zip(g["id"], g["web"])):
            if web and (g.get("edge") or [None] * len(g["id"]))[i] is None:
                out[fid] = holds[int(np.argmin(np.hypot(*(at - g["xy"][2 * i:2 * i + 2]).T)))]
    return out


def stand(g, z, rail, log=None, held=None):
    """A support group's heights where it stands on its track's structure (STAND, FOOT): (heights, its `on` column).
    `held`: web_tracks(), the track of a support that has none. `log`: a Counter of the decisions by source ("track", "over": more than STAND m under the ground there, kept)."""
    z = np.array(z, float)
    on = ["ground"] * len(z)
    for i, (e, m) in enumerate(zip(g.get("edge") or [None] * len(z), g.get("span") or [None] * len(z))):
        if e is None and held:
            e, m = held.get(g["id"][i], (e, m))
        r = rail(e, m) if rail else None
        if r is None or not math.isfinite(z[i]):
            continue
        if r - z[i] > STAND:
            z[i], on[i] = r - FOOT, "track"
            if log is not None:
                log["track", g.get("source")] += 1
        elif log is not None and z[i] - r > STAND:
            log["over", g.get("source")] += 1
    return z, on


def hangs(groups, zs, rail, under):
    """The height each support's span hangs from (SPAN_OVER, RISE, ARM_MAX; the module's text): {group index: (`hz`
    column, `also` column with each entry's fifth value)} for the groups of HANGS. `zs`: each group's heights (its `gz`
    as the tiles get it); `rail`: rails(); `under(edge, m)`: whether the track there is under a structure."""
    anchors = defaultdict(list)   # (edge, span) -> [(group, record, entry: -1 its own span, else its `also` index, side, lat)]
    for gi, g in enumerate(groups):
        if g["kind"] not in HANGS:
            continue
        n_ = len(g["id"])
        side, lat = g.get("side") or [None] * n_, g.get("lat") or [None] * n_
        for i in range(n_):
            e, s = (g.get("edge") or [None] * n_)[i], (g.get("span") or [None] * n_)[i]
            if e is not None and s is not None and side[i] is not None:
                anchors[e, s].append((gi, i, -1, side[i], lat[i] or 0.0))
            for k, (ae, asp, aside, alat, *_) in enumerate((g.get("also") or [None] * n_)[i] or []):
                anchors[ae, asp].append((gi, i, k, aside, alat))
    xy = lambda gi, i: (round(groups[gi]["xy"][2 * i], 2), round(groups[gi]["xy"][2 * i + 1], 2))   # noqa: E731
    top, pair, n = {}, {}, Counter()
    for (e, s), a in anchors.items():
        r = rail(e, s) if rail else None
        if r is None:
            n["spans with no track's height"] += 1
            continue
        if under is not None and under(e, s):
            n["spans under a structure (the wire hangs from it)"] += 1
            continue
        sides = {1 if x[3] > 0 else -1: x for x in a}   # (as the page took them: the last on each side)
        if len(sides) == 1 and next(iter(sides.values()))[4] > ARM_MAX:
            n["lone anchors too far for an arm"] += 1
            continue
        style = {(groups[x[0]].get("style") or [None] * (x[1] + 1))[x[1]] for x in sides.values()}
        top[e, s] = r + (GATE_OVER.get(next(iter(style)), SPAN_OVER) if len(style) == 1 and len(sides) == 2 else SPAN_OVER)
        if len(sides) == 2:
            pair[e, s] = tuple(sorted(xy(x[0], x[1]) for x in sides.values()))
    highest = defaultdict(lambda: -math.inf)
    for k, p in pair.items():
        highest[p] = max(highest[p], top[k])
    hz = {gi: [None] * len(g["id"]) for gi, g in enumerate(groups) if g["kind"] in HANGS}
    also = {gi: [[list(v[:4]) + [None] for v in (x or [])] if x else x for x in (g.get("also") or [None] * len(g["id"]))]
            for gi, g in enumerate(groups) if g["kind"] in HANGS}
    for k, a in anchors.items():
        if k not in top:
            continue
        t = highest[pair[k]] if k in pair else top[k]
        n["spans over several tracks at their highest"] += k in pair and highest[pair[k]] > top[k] + 1e-6
        for gi, i, j, _, _ in a:
            z = zs[gi][i]
            h = t if groups[gi]["kind"] != "catenary_pole" or not math.isfinite(z) or t >= z + CLEAR else z + RISE
            n["poles over their span, held RISE over the foot"] += groups[gi]["kind"] == "catenary_pole" and h > t
            if j < 0:
                hz[gi][i] = round(h, 2)
            else:
                also[gi][i][j][4] = round(h, 2)
        n["spans"] += 1
    return {gi: (hz[gi], also[gi]) for gi in hz}, n


def gate_lines(groups, hz):
    """{group index: its `ties` column} with, for an arch, the next one along its track: [the other foot, [x, y, x, y, the
    height that one's rope is tied at]]. Each track's feeder line runs over Barrandov's arches from one to the next (the
    maintainer's photos, #1234), and the next may stand in another tile."""
    gates, on = {}, defaultdict(list)    # ({the feet: (x, y, x, y, hz)}, edge -> [(span, the feet)])
    out = {gi: [list(t) if t else t for t in g["ties"]] for gi, g in enumerate(groups) if g["kind"] == "catenary_pole" and "ties" in g and "style" in g}
    name = {}
    for gi, ties in out.items():
        g = groups[gi]
        for i, t in enumerate(ties):
            if g["style"][i] not in ("gate:arch", "gate:twin") or not t or hz[gi][i] is None:
                continue
            a, b = sorted((tuple(round(float(v), 1) for v in g["xy"][2 * i:2 * i + 2]), tuple(round(float(v), 1) for v in t[0][:2])))
            name[gi, i] = (a, b)
            gates[a, b] = [*a, *b, hz[gi][i]]
            for e, s in ((g["edge"][i], g["span"][i]), *((v[0], v[1]) for v in (g.get("also") or [None] * (i + 1))[i] or [])):
                on[e].append((s, (a, b)))
    following = {}
    for at in on.values():
        at.sort()
        for (s, k), (s2, k2) in zip(at, at[1:]):
            if k != k2 and s2 - s <= LINE_GAP and following.get(k2) != k:   # (the other track's edge may run back)
                following.setdefault(k, k2)
    for (gi, i), k in name.items():
        if k in following:
            out[gi][i].append(gates[following[k]])
    return out


def under_of(graph, wire):
    """under(edge, m): whether the track there is under a structure, by the wire file's `roofs` (tools/tile_tracks.py
    roof_runs), or where it has none its wire LOW m or more under normal; None without the files."""
    if graph is None or wire is None:
        return None
    import tile_tracks
    import track_graph
    roofs = {(round(x, 1), round(y, 1)) for x, y in wire["roofs"]} if "roofs" in wire else None
    runs = {}

    def under(e, m):
        e = int(e)
        if roofs is None:
            h = wire["h"].get(str(e))
            return bool(h) and tile_tracks.along(h, wire["step"], wire["unit"], m) < wire["normal"] - LOW
        if e not in runs:
            pts = track_graph.edge_points(graph, e)
            length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
            runs[e] = tile_tracks.roof_runs(pts, int(length / wire["step"]) + 2, wire["step"], roofs) if len(pts) > 1 else []
        return any(a <= m <= b for a, b in runs[e])
    return under


class Decks:
    """The survey's decks over the tiles' ground (#1174): data/city.dtm.json's areas, the decks as the page reads them
    (tools/zps_decks.py PageDecks) and the level-0 areas under them."""

    def __init__(self, areas):
        import shapely
        import zps_decks
        self.decks = zps_decks.PageDecks(areas)
        polys, self.cls0 = [], []
        for a in areas:
            if a["l"] == 0 and len(a.get("r") or ()) >= 3:
                p = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or () if len(h) >= 3]).buffer(0)
                if not p.is_empty:
                    polys.append(p)
                    self.cls0.append(a["c"])
        self.tree0 = shapely.STRtree(polys)

    def over(self, x, y, gz, said=None):
        """Per point: None, or (the deck's class, its height, `open` or `street`, its index in self.decks) where the highest
        deck holding the point stands more than DECK_OVER m over `gz`: `open` where under it the survey has the water or no
        area, else `street`. `said`: per point whether an answer puts it on the deck: then any height over `gz` will do
        (a mast at Jiráskovo náměstí, (-722, -1226), 1.7 m under the upper sidewalk it stands on, #1638)."""
        import shapely
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = [None] * len(x)
        cands = self.decks.candidates(x, y)
        at = [i for i, c in enumerate(cands) if c and math.isfinite(gz[i]) and max(z for _, z in c) - gz[i] > (0 if said is not None and said[i] else DECK_OVER)]
        if not at:
            return out
        pi, gi = self.tree0.query(shapely.points(x[at], y[at]), predicate="within")
        under = defaultdict(set)
        for i, j in zip(pi.tolist(), gi.tolist()):
            under[at[i]].add(self.cls0[j])
        for i in at:
            j, z = max(cands[i], key=lambda jz: jz[1])
            u = under.get(i)
            out[i] = (self.decks.cls[j], z, "open" if not u or "water" in u else "street", j)
        return out


def on_decks(g, xy, z, decks, facts=None, log=None):
    """A group's heights where its records lie on a deck (Decks.over): (heights, its `on` column, or None where none
    does). `facts`: {record id: "deck" or "ground"} (data/truth.json deckPoints); `log`: a Counter of the decisions
    (on, why, group)."""
    if decks is None or g["kind"] in NOT_ON_DECKS:
        return z, None
    over = decks.over(xy[:, 0], xy[:, 1], z, [(facts or {}).get(i) == "deck" for i in g["id"]])
    if not any(over):
        return z, None
    z, on, grp = np.array(z, float), ["ground"] * len(z), GROUPS.get(g["kind"], "other")
    for i, o in enumerate(over):
        if o is None:
            continue
        cls, zd, under, _ = o
        said = (facts or {}).get(g["id"][i])
        # (a lamp the orthophoto's reading found stands on the level a photo from above shows: #1542)
        read = g.get("source") == "lamps-found"
        to, why = (said, "fact") if said in ("deck", "ground") else ("deck", "seen") if read else ("deck", under) if under == "open" else ("ground", under)
        if to == "deck":
            z[i], on[i] = zd + DECK_LIFT, "deck"
        if log is not None:
            log[to, why, grp] += 1
    return z, on


def webs(groups, zs, rail, wire, under, heading, log=None):
    """The groups with the junctions' webs in them as the page reads them (the module's text): {group index: group}, for the
    ropes' and those with a support of a web. `wire(edge, m)`: the wire over the rail, m; `heading(edge, m)`: the way it runs."""
    import overhead_webs
    recs, foot = [], {}
    for gi, g in enumerate(groups):
        if g["kind"] != overhead_webs.KIND and "web" not in g:
            continue
        cols = columns(g)
        for i, fid in enumerate(g["id"]):
            recs.append({**{c: g[c][i] for c in cols}, "kind": g["kind"], "x": g["xy"][2 * i], "y": g["xy"][2 * i + 1]})
            foot[fid] = float(zs[gi][i])
    lines, tops = overhead_webs.heights(recs, rail, wire, under, foot, log)
    out = {}
    for gi, g in enumerate(groups):
        if g["kind"] == overhead_webs.KIND:
            g = {k: v for k, v in g.items() if k not in ("line", "ends", "holds", "web")}
            got = [lines.get(i, ([], [])) for i in g["id"]]
            g["p"] = [p for p, _ in got]
            g["hung"] = [[[*h, *(round(v, 3) for v in heading(h[1], h[2]))] for h in hung] for _, hung in got]
        elif "web" in g:
            g = {k: v for k, v in g.items() if k != "web"}
            g["rope"] = [tops.get(i) for i in g["id"]]
        else:
            continue
        out[gi] = g
    return out


def wire_over(graph, wire):
    """(wire(edge, m): the contact wire over the rail, m (data/city.wire.json), heading(edge, m): the way the track runs)."""
    import tile_tracks
    import track_graph
    edges = {}

    def over(e, m):
        h = wire["h"].get(str(int(e)))
        return tile_tracks.along(h, wire["step"], wire["unit"], m) if h else wire["normal"]

    def heading(e, m):
        e = int(e)
        if e not in edges:
            p = np.asarray(track_graph.edge_points(graph, e), float)[:, :2]
            edges[e] = p, np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        p, d = edges[e]
        i = min(max(int(np.searchsorted(d, m)) - 1, 0), len(p) - 2)
        v = p[i + 1] - p[i]
        return tuple((v / (np.hypot(*v) or 1.0)).tolist())
    return over, heading


def cut(features, ground, T, E0, N0, names=None, rail=None, log=None, decks=None, facts=None, under=None, drawn=None, over=None):
    """{(e, n): [groups]}: each group's records by the tile of their point, in the group's order, with `gz`, and a
    group with a `stop` column its stops' `name` from `names` ({id: name}). `rail`: rails(), so that a support stands
    on its track's structure where the track is over the ground (stand(); `log` its decisions), and the height its span
    hangs from (hangs(), over `drawn`'s rail, drawn_rails(), else `rail`'s; `under` its stretches under a structure;
    `over` wire_over()'s two, for the junctions' webs); `decks`: Decks, so that a point lies on a deck where it should
    (on_decks(), `facts` the answers, `log` the decisions too)."""
    out = defaultdict(list)
    # (the ground under every record asked once, tile by tile: a group at a time it read each tile's ground again for
    # each of the 35 groups, 407 s for the city)
    groups = [g for g in features["groups"] if len(g["id"])]
    every = np.concatenate([np.asarray(g["xy"], float).reshape(-1, 2) for g in groups]) if groups else np.zeros((0, 2))
    zs = ground(every[:, 0], every[:, 1])
    held = web_tracks(groups)
    at, heights = 0, []
    for g in groups:
        n = len(g["id"])
        xy = np.asarray(g["xy"], float).reshape(-1, 2)
        z = zs[at:at + n]
        at += n
        on = None
        if g["kind"] in SUPPORTS:
            z, on = stand(g, z, rail, log, held)
        else:
            z, on = on_decks(g, xy, z, decks, facts, log)
        if g["kind"] == "bicycle_parking":
            g["stands"] = stands(g, z, zs[at - n:at], ground)
        heights.append((z, on))
    hung, counts = hangs(groups, [z for z, _ in heights], drawn or rail, under)
    if log is not None:
        for k, v in counts.items():
            log["hang", k] += v
    lines = gate_lines(groups, {gi: h for gi, (h, _) in hung.items()})
    spun = webs(groups, [z for z, _ in heights], drawn or rail, over[0], under, over[1], log) if over else {}
    for gi, (g, (z, on)) in enumerate(zip(groups, heights)):
        g = spun.get(gi, g)
        if gi in lines:
            g = {**g, "ties": lines[gi]}
        if gi in hung:
            g = {**g, "hz": hung[gi][0], **({"also": hung[gi][1]} if "also" in g else {})}
        xy = np.asarray(g["xy"], float).reshape(-1, 2)
        ke = np.floor((xy[:, 0] + E0) / T).astype(int)
        kn = np.floor((xy[:, 1] + N0) / T).astype(int)
        cols = columns(g)
        by = defaultdict(list)
        for i, key in enumerate(zip(ke.tolist(), kn.tolist())):
            by[key].append(i)
        for key, idx in by.items():
            part = {k: v for k, v in g.items() if k != "xy" and k not in cols}
            part["xy"] = [v for i in idx for v in g["xy"][2 * i:2 * i + 2]]
            for c in cols:
                part[c] = [g[c][i] for i in idx]
            for k in ("xmas", "wire", *(("lamp", "lampBy") if part["kind"] == "light_on_building" else ())):
                if not any(part.get(k) or ()):
                    part.pop(k, None)
            part["gz"] = [round(float(z[i]), 2) if math.isfinite(z[i]) else None for i in idx]
            if on is not None and any(on[i] != "ground" for i in idx):   # (`on` where something stands off the ground)
                part["on"] = [on[i] for i in idx]
            if "stop" in cols and names is not None:
                part["name"] = [names.get(s) if s else None for s in part["stop"]]
            out[key].append(part)
    return out


def write(out, graph, version, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes, total = set(), [], 0
    for (e, n), groups in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in tile_box(e, n)]})
        count = sum(len(g["id"]) for g in groups)
        blob = tile_file.pack({"tile": name, "layer": LAYER, "graph": graph, "version": version, "groups": groups}, b"")
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": count}
        sizes.append(len(blob))
        total += count
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no record now: its old file)
    index.setdefault("layers", {})[LAYER] = {"version": version}
    import sources
    new = sum(len(g["id"]) for groups in out.values() for g in groups if g.get("source") == "lamps-found")   # (tools/lamp_changes.py: #1542)
    index["provenance"] = sources.stamp("tile_features.py", prev=index.get("provenance"), lists={
        "features": sources.entry("furniture", [{"dtmpoints": total - new, "lamps-found": new}.get(s, 0) for s in sources.LAYERS["furniture"]],
                                  "features, cut to the tiles, on the tiles' ground")}, root=root)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def _load(name, root=ROOT):
    """data/NAME as read, None where it is not there."""
    path = os.path.join(root, "data", name)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    with open(os.path.join(ROOT, "data", "city.features.json"), encoding="utf-8") as f:
        features = json.load(f)
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if features.get("graph") not in (None, index.get("graph")):
        sys.exit(f"data/city.features.json is of graph {features.get('graph')}, data/tiles.json of {index.get('graph')}: python -P -E tools/rebuild.py")
    from tile_objects import CityGround
    T, (E0, N0) = index["tile"], index["origin"]
    names = stop_names()
    with open(os.path.join(ROOT, "data", "city.heights.json"), encoding="utf-8") as f:
        heights = json.load(f)
    if heights.get("graph") not in (None, index.get("graph")):
        sys.exit(f"data/city.heights.json is of graph {heights.get('graph')}, data/tiles.json of {index.get('graph')}: python -P -E tools/rebuild.py")
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
        facts = {x["id"]: x["on"] for x in truth.get("deckPoints", {}).get("facts", []) if x.get("on")}
    import lamp_types
    import lamp_wires
    import tile_decks
    fitted = tile_decks.Decks(areas)
    added = tile_decks.complete_walks(fitted, tile_decks.bridge_walks(truth))
    profiles = tile_decks.bridge_profiles(truth, fitted)
    del fitted
    decks = Decks(areas + added)
    ground, walls = CityGround(index), lamp_wires.Walls(index)
    lamp_types.of_city(features, areas=areas, walls=walls, ground=ground)   # (each street lamp's type, mast, way and wire: #1089)
    del areas
    log = Counter()
    graph = _load("city.graph.json")
    wire = _load("city.wire.json")
    out = cut(features, ground, T, E0, N0, names, rails(heights), log, decks, facts, under_of(graph, wire),
              drawn_rails(heights, graph) if graph else None, wire_over(graph, wire) if graph and wire else None)
    lamp_types.bridge_lamps(out, profiles)
    lamps = lamp_types.tile_counts(out)
    air = lamp_wires.faults([r for groups in out.values() for r in lamp_wires.on_wires(groups)], walls)
    if air:
        sys.exit("wires of street lamps that hang in the air or run through a house (tools/lamp_wires.py):\n  " + "\n  ".join(air))
    sizes = write(out, index.get("graph"), features["version"], index)
    kinds = Counter()
    off = Counter()
    for groups in out.values():
        for g in groups:
            kinds[g["kind"]] += len(g["id"])
            off[g["kind"]] += sum(1 for v in g["gz"] if v is None)
    n = sum(kinds.values())
    s = sorted(sizes)
    print(f"features: {n} records of {len(kinds)} kinds over {len(out)} tiles; {sum(off.values())} off the tiles' ground "
          f"({', '.join(f'{k} {v}' for k, v in off.most_common(4))})")
    for what, say in (("track", f"stand on their track's structure (its rail more than {STAND:g} m over the ground under them)"),
                      ("over", f"stand more than {STAND:g} m over their rail, on the ground there")):
        by = {k[1]: c for k, c in log.items() if len(k) == 2 and k[0] == what}
        print(f"  supports: {sum(by.values())} {say} ({', '.join(f'{s} {c}' for s, c in sorted(by.items(), key=lambda kv: -kv[1])) or 'none'})")
    for (to, why), say in ((("deck", "fact"), "on a deck by the answers"), (("deck", "open"), "on a deck over the water or no surveyed surface"),
                           (("deck", "seen"), "on a deck, found there by the orthophoto's reading"),
                           (("ground", "fact"), "under a deck by the answers"),
                           (("ground", "street"), "under a deck over a surveyed street, until the review set's rule (asked)")):
        by = {k[2]: c for k, c in log.items() if len(k) == 3 and k[:2] == (to, why)}
        print(f"  points: {sum(by.values())} {say} ({', '.join(f'{k} {c}' for k, c in sorted(by.items(), key=lambda kv: -kv[1])) or 'none'})")
    hang = {k[1]: c for k, c in log.items() if len(k) == 2 and k[0] == "hang"}
    print(f"  spans: {hang.get('spans', 0)} hung ({', '.join(f'{k} {c}' for k, c in sorted(hang.items()) if k != 'spans') or 'none left out'})")
    print("  " + "\n  ".join(lamp_types.say(lamps)))
    stops = [v for gs in out.values() for g in gs if "name" in g for v in zip(g["stop"], g["name"])]
    print(f"  stops named: {sum(1 for s, n in stops if n)} of the {sum(1 for s, _ in stops if s)} records with a stop "
          f"({len(names)} stops in data/city.stops.json)")
    print(f"  files: {sum(s) / 1e6:.1f} MB in all, a tile {s[len(s) // 2] / 1000:.1f} kB median, {s[int(len(s) * 0.9)] / 1000:.1f} kB "
          f"at the 90th percentile, {s[-1] / 1000:.1f} kB at most; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
