# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tiles' `network` layer (#1189, step 3 of #1140; docs/decisions/2026-12-10-city-traffic.md §3, §4, §6): what
walkers and cars read in a tile besides the city's road and lane graphs: the footway graph cut to the 500 m tiles with
its sidewalks and heights, the crossings with their walkers' groups and buttons, the doors, the platforms' accesses
and the roads' heights and cross slope.

    python -P -E tools/tile_network.py [--tiles e-1475_n-2087,...] [--json OUT]
                                         # the tiles' network layer (data/tiles/TILE.objects.bin), its part of data/tiles.json

**From** data/city.footways.json and data/city.roads.json (tools/street_graph.py), data/city.heads.json (the walkers'
heads, tools/street_heads.py), data/city.platforms.json, data/city.lanes.json (tools/city_lanes.py, #1188), the
placement record's stops (data/city.placement.json) on the track graph (data/city.graph.json), the ground of the
city's tiles (data/tiles/TILE.ground.bin, the highest triangle under a point as the page reads it:
tools/tile_objects.py CityGround) and OSM's buildings and metro entrances from the snapshot's extract (raw/osm, for
the doors).

**Only the largest component is walked** (§3: 97.8 % of the walked km): an edge of a smaller piece, or one closed to
walkers (`walk` 0), is in no tile.

**Stations.** A footway edge's heights are read where its sidewalks are (tools/street_graph.py edge_sides): every STEP m
from its `a` and at its `b`, on the edge's line; a road edge's the same way, with the ground ACROSS m left and right of
its line for its cross slope. A road in a tunnel (`level` -1) has its height under the ground by tools/road_tunnels.py
(#1244), no cross slope. A footway on a bridge or in a tunnel, or a station off the tiles' ground has no height (NO_Z):
the ground there is not the way's (a question of the PR, #1189).

**The survey's decks** (data/city.dtm.json, the tops tools/tile_decks.py draws, #733). A road on a bridge stands on its
deck (`bridge_decks`: along its chain as the page joins it, src/cityTraffic.js spans, from the street's height where it
runs onto it, the same deck station to station), and between the decks the survey has on the line from one to the
next, or to the street's height at the chain's end. Before, every car on a bridge stood on the line between the ground
at its chain's two ends, the ground under the deck where OSM's bridge begins on it.
A street on the ground whose station lies under a deck the street runs onto takes that deck (`onto_decks`): OSM's
bridge often begins past the survey's deck end, up to 7 m on, and the ground under the deck there lies up to 8 m low
(21 of the 27 joints of 19 tiles whose cars stepped over 1 m, PR #1447).
A walked way the roads file's `over` puts on a deck over a track's tunnel (#449) follows that deck from the place it
crosses the track (`over_decks`): the ground at the deck's edge is the cutting's slope, whose height says nothing of
the way's, and by it 28 of the 85 such stations stood on the cutting's floor.

**A run** is an edge's piece in one tile: its points lying in the tile with the point before and after, so a tile's runs
share their end points with the neighbours' (an edge cut by a tile's edge is two runs or more), and its stations from
the one at or before its first point to the one at or after its last. A road edge's run is its stations within the tile
with the station before and after.

**What goes where:** a run to its tile; a crossing, a door and a platform's accesses to the tile its point (the
platform's outline's middle) lies in. A tile not in data/tiles.json (no ground) gets nothing; the measure counts what
fell outside.

**A tile's file** (tools/tile_file.py), a section of its objects file. The header: `o` [x, y, z] (the tile's middle and
the mean of its stations' heights), `footways` (the footway build) and `roads` (the roads' build) it was cut from, and

- `runs` [[edge, first point, points, first station, stations, sides, on]] (the footway build's edge numbers; a point's
  and a station's number along its edge from its `a`; sides 0 none, 1 the survey's, 2 a stand-in; `on` the edge's: 0
  its own way, 1 a sidewalk tagged on the street, 2 the street's carriageway, 3 the survey's sidewalk along a street,
  tools/street_graph.py). **A stand-in** (`stand_in_sides`, #1192): a street's sidewalk (`on` 1 or 3) the survey gives
  no sides stands STAND_OUT m past the outer strip of its street's lanes (data/city.lanes.json, the road edge of its
  OSM way nearest each station), both sides: else the walkers walked the street's line, in the car lanes. Every side is
  checked against the road's surface and the tracks, and the streets with a footway of their own beside them and the
  tram tracks for buses are left out (tools/walk_places.py, #1189);
- `roads` is the build; `ways` [[road edge, first station, stations]] the road edges' runs;
- `crossings` [[id, kind, control, x, y, foot node, road edge, road mm, track edge, track mm, [group, ...], button]]
  (cm in the city frame; -1 where the crossing has no such place; `kind` and `control` indices into the index's
  `layers.network` `kinds` and `controls`; a `level` crossing's road place is its road node: road edge -1, road mm the
  node; groups indices into `groups`, the walkers' groups by their id (data/city.heads.json); button 1 where a head of
  those groups has one; then [lane, ...] the lanes it crosses, numbers of data/city.lanes.json, at its road place);
- `groups` [id, ...] the walkers' groups the tile's crossings name;
- `doors` [[edge, mm, x, y, ix, iy, metro]]: a building's door where its outline comes nearest the walked graph within
  DOOR_REACH m, the point on the edge (mm along it) and DOOR_IN m inside the building (cm), as tools/network.py
  find_doors does for a line; a metro entrance (metro 1) on the nearest edge within ENTRANCE_REACH m, its inside point
  the entrance's;
- `accesses` [[platform, OSM way, edge, mm, d cm]]: per platform of data/city.platforms.json every walked edge within
  ACCESS_REACH m of its outline, at the edge's point nearest it (d its distance, 0 on or in it); a platform with none
  that near takes its nearest walked edge (and the measure counts it);
- `stopLanes` [[stop, lane, cm from, cm to, cm right of the track]]: per Vienna-type stop (the placement record's
  `vienna`: boarders cross the road from the sidewalk, the decision record's §6.4) in the tile of its stop point, the
  driving lanes going the tram's way between the track (ON_TRACK m left of its axis: cars on the rails) and the kerb
  along the stop's platform, each with its span along its edge, the stop's area on it, and its middle's place right
  of the track's axis there (`stop_lanes`). The maintainer, PR #1260, 2026-12-13: only these wait, a lane against the
  tram does not; a car on a lane beside the tram (over PASS m right of the axis: Újezd, Dělnická, Vysočanská from
  the centre) stops behind the tram that enters the stop and enters the area once the tram moves again (after its
  doors close would do). The rule is the traffic's (#1190).
The tile's `laneKey` identifies its ordered lane records. Crossing and stop lane numbers are local slots.
The index entry's `laneIds` maps slots to the current city lane numbers and `lanes` names their build.
Older headers with `lanes` already use city numbers. Renumbering elsewhere now changes only the index.

The payload, little-endian: every run's points x, y as Int32 mm from `o` (the footway build's own mm: a point two tiles
share is the same in both), then, Int16, every run's stations' z (cm from
`o`'s, NO_Z none), then the sides [left, right] (cm from the edge's line, 0 no sidewalk) of the runs with sides, then per
road station z (cm from `o`'s) and the cross slope left and right (‰, the rise away from the line).

The lanes' own heights are a road edge's moved across (a lane is its edge's line moved sideways, §4): z + slope ×
offset on the lane's side.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import walk_places  # noqa: E402
import road_tunnels  # noqa: E402
import tile_file  # noqa: E402
import city_cache  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "network"
STEP = 3.0              # m between an edge's stations (tools/street_graph.py SIDE_STEP: where the sidewalks are given)
ACROSS = 3.0            # m left and right of a road's line its cross slope is read
NO_Z = -32768           # a station with no height
DECK_NEAR = 2.0         # m: a deck over a street's station this near the street's own height off the decks is the street's
DECK_UNDER = 0.15       # m: the ground this far under that deck or more is the ground under it, not the street (`onto_decks`)
DECK_GAP = 15.0         # m: a walk that comes to a deck at its height within this on both sides walks over it (`onto_decks`)
DECK_FOLLOW = 1.0       # m: along a bridge, the deck this near the station before's is the same deck (`bridge_decks`)
GROUND_FOLLOW = 0.45    # m: along a bridge with no deck over it, the ground this near the station before's (15 %) and
                        # DECK_NEAR m of the line between its streets' heights is its road's (OSM's bridge on the land)
CAR_SKIP = ("roof", "rail", "green", "wall", "stairs", "tunnel", "underpass")   # (the survey's classes no car stands on)
FOOT_SKIP = ("roof", "rail", "wall", "tunnel", "underpass")
STEPS = 2               # the footways' class `steps` (tools/street_graph.py FOOT_CLASSES)
ABUT = 5.0              # m past a deck over a tunnel the ground is still the cutting's slope (tools/street_graph.py ABUT)
SLOPE_MAX = 32767       # ‰
ACCESS_REACH = 5.0      # m: a walked edge this near a platform's outline is a way onto it (§6: 674 of 677 within it)
DOOR_REACH = 8.0        # m: a building's outline this near a walked edge has a door on it (tools/network.py find_doors)
DOOR_OUTLINE = 3.0      # m between the outline's points tried
DOOR_WALK = 2.0         # m between the edge's points tried
DOOR_IN = 1.5           # m into the building towards its middle
ENTRANCE_REACH = 15.0   # m: a metro entrance is a door on the nearest walked edge this near (tools/network.py)
STAND_OUT = 1.0         # m past the outer strip's edge a sidewalk the survey does not give stands (`stand_in_sides`)
STAND_NEAR = 2.0        # m: a road edge of the same way this near a station is the street the sidewalk is tagged on
KINDS = ("road", "tram", "level")
CONTROLS = ("signals", "zebra", "none", "unknown")


def points(flat):
    """An edge's points in m from the file's mm differences."""
    a = np.asarray(flat, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(a, axis=0) / 1000.0


def arc(p):
    """The arc length at each point of a polyline."""
    d = np.hypot(*np.diff(p, axis=0).T) if len(p) > 1 else np.zeros(0)
    return np.concatenate([[0.0], np.cumsum(d)])


def stations(L):
    """The metres along an edge of length L of its stations: every STEP from `a`, and `b` (street_graph.edge_sides)."""
    n = int(L // STEP) + 1
    return np.minimum(np.arange(n + (L > (n - 1) * STEP + 0.5)) * STEP, L)


def at(p, s, m):
    """Points (x, y) and unit headings at metres m along the polyline p with arc lengths s."""
    m = np.clip(np.asarray(m, float), 0, s[-1])
    k = np.clip(np.searchsorted(s, m, side="right") - 1, 0, max(0, len(s) - 2))
    if len(p) < 2:
        return np.repeat(p[:1], len(m), 0), np.tile([1.0, 0.0], (len(m), 1))
    seg = p[k + 1] - p[k]
    ln = np.hypot(seg[:, 0], seg[:, 1])
    t = np.where(ln > 0, (m - s[k]) / np.where(ln > 0, ln, 1), 0)
    h = seg / np.where(ln > 0, ln, 1)[:, None]
    return p[k] + seg * t[:, None], h


def largest(F):
    """Per footway edge whether it is walked and of the graph's largest component (by its km), and that share."""
    E = F["edges"]
    par = list(range(len(F["nodes"]["id"])))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    walk = [i for i in range(len(E["a"])) if E["walk"][i]]
    for i in walk:
        ra, rb = find(E["a"][i]), find(E["b"][i])
        if ra != rb:
            par[ra] = rb
    km = Counter()
    for i in walk:
        km[find(E["a"][i])] += E["length"][i]
    top = km.most_common(1)[0][0]
    out = np.zeros(len(E["a"]), bool)
    for i in walk:
        out[i] = find(E["a"][i]) == top
    return out, km[top] / max(1, sum(km.values()))


def cut(p, key):
    """The runs of a polyline over the tiles: [(tile, lo, hi)], its points lo..hi-1 the ones lying in the tile with the
    point before and after (`key` the tile of each point)."""
    out, a = [], 0
    for k in range(1, len(p) + 1):
        if k == len(p) or key[k] != key[a]:
            out.append((key[a], max(0, a - 1), min(len(p), k + 1)))
            a = k
    return out


def run_stations(s, lo, hi, st):
    """The stations of a run of points lo..hi-1 (arc lengths s, stations st): (first, count), from the one at or
    before its first point to the one at or after its last."""
    k0 = max(0, int(np.searchsorted(st, s[lo] + 1e-9, side="right")) - 1)
    k1 = min(len(st) - 1, int(np.searchsorted(st, s[hi - 1] - 1e-9, side="left")))
    return k0, k1 - k0 + 1


def tile_keys(xy, T, E0, N0):
    return list(zip(np.floor((xy[:, 0] + E0) / T).astype(int).tolist(), np.floor((xy[:, 1] + N0) / T).astype(int).tolist()))


def z_cm(z):
    """Heights (m) as Int16 cm, NO_Z where none (the tile's base is taken off later)."""
    return np.where(np.isfinite(z), np.round(z * 100), np.nan)


def strip_edges(lanes):
    """{road edge: (left, right)} m: how far left and right of the edge's line (a to b) the outer strip of its lanes
    (data/city.lanes.json, every kind: driving, bus, cycle, parking) reaches, by its stations' offsets and widths (one
    figure or one a station, null where the lane is not)."""
    L = lanes["lanes"]
    out = {}
    for e, off, w in zip(L["edge"], L["off"], L["w"]):
        n = max(len(off) if isinstance(off, list) else 1, len(w) if isinstance(w, list) else 1)
        offs = off if isinstance(off, list) else [off] * n
        ws = w if isinstance(w, list) else [w] * n
        pairs = [(o, ww) for o, ww in zip(offs, ws) if o is not None and ww is not None]
        if not pairs:
            continue
        lo, hi = min(o - ww / 2 for o, ww in pairs) / 100, max(o + ww / 2 for o, ww in pairs) / 100
        a, b = out.get(e, (0.0, 0.0))
        out[e] = (max(a, -lo), max(b, hi))
    return out


def near_on(q, p):
    """(distance, heading) of polyline p's point nearest each of the points q: arrays (n,), (n, 2)."""
    a, d = p[:-1], np.diff(p, axis=0)
    ln2 = np.maximum((d ** 2).sum(1), 1e-12)
    t = np.clip((((q[:, None, :] - a[None]) * d[None]).sum(2)) / ln2[None], 0, 1)
    x = a[None] + t[..., None] * d[None]
    dist = np.hypot(*(q[:, None, :] - x).transpose(2, 0, 1))
    k = dist.argmin(1)
    h = d[k] / np.sqrt(ln2[k])[:, None]
    return dist[np.arange(len(q)), k], h


def stand_in_sides(F, R, lanes, walked, log=print, also=()):
    """{footway edge: [[left cm ...], [right cm ...]]} at its stations, for a street's sidewalk (`on` 1 tagged on it, 3
    the survey's along it) the survey gives no sides: STAND_OUT m past the outer strip of the lanes of the road edge of
    the same way nearest each station (within STAND_NEAR m), each side of it; 0 where none is (the walker on the line).
    A stand-in (#1192): OSM's side tags are not read, so both sides get one. `also`: the edges walked on the street
    itself that get one too, a street trams drive (tools/walk_places.py). Counts by km."""
    E, RE = F["edges"], R["edges"]
    c = Counter()
    if not lanes or "way" not in E or "way" not in RE:
        return {}, c
    reach = strip_edges(lanes)
    by_way = defaultdict(list)
    for e, wy in enumerate(RE["way"]):
        if e in reach:
            by_way[wy].append(e)
    rp = {}
    out = {}
    for i in np.nonzero(walked)[0].tolist():
        if (E["on"][i] not in (1, 3) and i not in also) or E["side"][i]:
            continue
        km = E["length"][i] / 1e6
        c[f"km of sidewalks (on {E['on'][i]}) with no survey sides"] += km
        cand = by_way.get(E["way"][i], [])
        if not cand:
            c["km with no road edge of their way with lanes"] += km
            continue
        p = points(E["xy"][i])
        s = arc(p)
        st = stations(s[-1])
        q, h = at(p, s, st)
        best = np.full(len(st), np.inf)
        left, right = np.zeros(len(st)), np.zeros(len(st))
        for e in cand:
            if e not in rp:
                rp[e] = points(RE["xy"][e])
            d, rh = near_on(q, rp[e])
            same = (rh * h).sum(1) >= 0          # (the sidewalk's way and the road's: left and right swap where not)
            a, b = reach[e]
            take = (d < best) & (d <= STAND_NEAR)
            best = np.where(take, d, best)
            left = np.where(take, np.where(same, a, b) + STAND_OUT, left)
            right = np.where(take, np.where(same, b, a) + STAND_OUT, right)
        if not np.isfinite(best).any():
            c["km with no road edge of their way within STAND_NEAR"] += km
            continue
        out[i] = [np.round(left * 100).astype(int).tolist(), np.round(right * 100).astype(int).tolist()]
        c["km given a stand-in"] += km
    for k in c:
        c[k] = round(c[k], 1)
    log(f"  sidewalks with no survey sides: {dict(c)}")
    return out, c


def footways(F, walked, ground, T, E0, N0, log=print, stand=None, sides=None, decks=None,
             over=None):
    """{tile: [run]} of the walked edges, a run {edge, p0, p (m), k0, z (m, NaN none), side [[l, r]] or None, on (the
    edge's `on`), stand (its sides are `stand`'s stand-in)}; counts. `stand`: {edge: sides} for the street's sidewalks
    the survey gives none (`stand_in_sides`); `sides`: the sides of every street checked against the road and the
    tracks (walk_places), (sides {edge: ...}, the edges whose are a stand-in's), instead of both; `decks`: the survey's
    decks (SurveyDecks: a footway's station under a deck it runs onto takes it, `onto_decks`), None none; `over`: {way: [(x, y)]}, where
    a way lies on a deck over a track's tunnel (`over_decks`)."""
    E = F["edges"]
    on = E.get("on") or [0] * len(E["a"])
    stand = stand or {}
    out, c = defaultdict(list), Counter()
    jobs = []
    for i in np.nonzero(walked)[0].tolist():
        p = points(E["xy"][i])
        s = arc(p)
        st = stations(s[-1])
        xy, _ = at(p, s, st)
        jobs.append((i, p, s, st, xy))
    XY = np.concatenate([j[4] for j in jobs])
    t0 = time.time()
    Z = ground(XY[:, 0], XY[:, 1])
    log(f"  footways: {len(XY):,} stations' ground in {time.time() - t0:.0f} s")
    tops = decks.tops(XY[:, 0], XY[:, 1], FOOT_SKIP) if decks is not None else None
    at_z, decked = 0, []
    if tops is not None:
        for i, _, _, st, _ in jobs:
            tp = tops[at_z:at_z + len(st)]
            if not E["level"][i] and any(tp):
                decked.append((i, *onto_decks(Z[at_z:at_z + len(st)], tp), tp))
            at_z += len(st)
        decked = [(i, z, tp, moved) for i, z, moved, tp in decked]
        c["stations on a deck a walk they meet came onto"] = join_decks(E, decked)
    decked = {i: (z, moved) for i, z, _, moved in decked}
    at_z = 0
    for i, p, s, st, xy in jobs:
        z = Z[at_z:at_z + len(st)].copy()
        tp = tops[at_z:at_z + len(st)] if tops is not None else None
        at_z += len(st)
        if E["level"][i]:
            z[:] = np.nan
            c["stations on a bridge or in a tunnel"] += len(st)
        elif tp is not None:
            z, moved = decked[i] if i in decked else (z, np.zeros(len(z), bool))
            c["stations under a deck their footway runs onto, on it"] += int(moved.sum())
            here = [q for q in (over or {}).get(E["way"][i], ()) if min(np.hypot(*(xy - q).T)) <= STEP] if over else []
            if here:
                z, n = over_decks(z, st, xy, tp, here)
                c["stations on a deck over a track's tunnel"] += n
        c["stations"] += len(st)
        c["stations off the ground"] += int((~np.isfinite(z)).sum()) - (len(st) if E["level"][i] else 0)
        side, std = E["side"][i], False
        if sides is not None:
            side, std = sides[0].get(i), i in sides[1]
        elif not side and i in stand:
            side, std = stand[i], True
        for key, lo, hi in cut(p, tile_keys(p, T, E0, N0)):
            k0, n = run_stations(s, lo, hi, st)
            sd = [[side[0][k], side[1][k]] for k in range(k0, k0 + n)] if side else None
            out[key].append({"edge": i, "p0": lo, "p": p[lo:hi], "k0": k0, "z": z[k0:k0 + n], "side": sd, "on": on[i], "stand": std})
            c["runs"] += 1
    c["edges"] = len(jobs)
    return out, c


class SurveyDecks:
    """The survey's decks as the tiles draw them (tools/tile_decks.py Decks: their tops, LIFT over the survey's heights)."""

    def __init__(self, decks):
        import tile_decks
        self.d, self.lift = decks, tile_decks.LIFT

    def tops(self, xs, ys, skip):
        """[[height, ...] per point]: the tops of the decks over each point, of the classes not in `skip`."""
        out = [[] for _ in range(len(xs))]
        pi, _, z = self.d.hits(np.asarray(xs, float), np.asarray(ys, float), skip=skip)
        for p, h in zip(pi.tolist(), z.tolist()):
            out[p].append(h + self.lift)
        return out


def onto_decks(z, tops):
    """A street's stations under a deck it runs onto (`tops` [[deck top, ...] per station]): a station whose ground lies
    DECK_UNDER m or more under a deck within DECK_NEAR m of the street's own height off the decks (its nearest station
    with no deck over it) takes that deck. So do those left whose street comes to the deck within DECK_NEAR m of it on
    both sides, DECK_GAP m apart at the most: the nearest ground beside a deck over a passage can be the passage's
    (Legerova, (524, -1147), #1638); its stations beside the deck in there lie on the line. Returns the heights and the
    stations moved (bool)."""
    z = np.array(z, float)
    moved = np.zeros(len(z), bool)
    free = np.array([not t for t in tops], bool) & np.isfinite(z)
    if free.all() or not free.any():
        return z, moved
    fi = np.flatnonzero(free)
    for k in np.flatnonzero(~free).tolist():
        ref = z[fi[np.argmin(np.abs(fi - k))]]
        c = [h for h in tops[k] if abs(h - ref) <= DECK_NEAR and not h < z[k] + DECK_UNDER]
        if c:
            z[k], moved[k] = min(c, key=lambda h: abs(h - ref)), True
    gap = int(DECK_GAP / STEP)
    for k in np.flatnonzero(~free & ~moved & np.isfinite(z)).tolist():
        if moved[k]:
            continue
        for h in sorted(tops[k]):
            if h - z[k] <= DECK_NEAR:
                continue
            a = next((i for i in range(k - 1, max(-1, k - gap), -1) if abs(z[i] - h) <= DECK_NEAR), None)
            b = next((i for i in range(k + 1, min(len(z), k + gap)) if abs(z[i] - h) <= DECK_NEAR), None)
            if a is None or b is None or b - a > gap:
                continue
            on = {i: min(tops[i], key=lambda t: abs(t - h)) for i in range(a + 1, b) if tops[i]}
            on = {a: z[a], b: z[b], **{i: t for i, t in on.items() if abs(t - h) <= DECK_FOLLOW}}
            i = np.arange(a + 1, b)
            z[i], moved[i] = np.interp(i, sorted(on), [on[j] for j in sorted(on)]), True
            break
    return z, moved


def join_decks(E, jobs):
    """The walks that meet one another on a deck (jobs [(edge, heights, tops, moved)] of the ground's, the heights and
    `moved` changed in place): a node where a walk came onto a deck lies on it. A walk under decks along its whole length
    has no ground of its own beside them, and `onto_decks` leaves it below; from such a node it takes its decks too, but
    steps only their end there. Národní's sidewalk over Divadelní meets the steps down to it by a walk of 2 m, all of it
    on the deck, which lay 5 m under both (#1638). Returns how many stations moved."""
    at, n = defaultdict(list), 0
    for j, (e, z, tops, moved) in enumerate(jobs):
        at[E["a"][e]].append((j, 0))
        at[E["b"][e]].append((j, -1))
    on = [(node, float(jobs[j][1][k])) for node, v in at.items() for j, k in v if jobs[j][3][k]]
    while on:
        node, h = on.pop()
        for j, k in at[node]:
            e, z, tops, moved = jobs[j]
            c = [t for t in tops[k] if abs(t - h) <= DECK_FOLLOW and not t < z[k] + DECK_UNDER]
            if moved[k] or not c:
                continue
            whole = all(tops) and not moved.any() and E["cls"][e] != STEPS
            along = range(len(z)) if k == 0 else range(len(z) - 1, -1, -1)
            last = h
            for i in along if whole else along[:1]:
                c = [t for t in tops[i] if abs(t - last) <= DECK_FOLLOW]
                if not c:
                    break
                last = min(c, key=lambda t: abs(t - last))
                if last >= z[i] + DECK_UNDER:
                    z[i], moved[i] = last, True
                    n += 1
            if moved[along[-1]] and len(z) > 1:
                on.append((E["a"][e] + E["b"][e] - node, float(z[along[-1]])))
    return n


def over_decks(z, st, xy, tops, places):
    """The heights z of a walked way's stations (`st` m along it, at `xy`, `tops` the decks over each) where it lies on a
    deck over a track's tunnel at `places` [(x, y)] (#449): from the lowest deck over the ground there, both ways,
    station by station the deck within DECK_FOLLOW m of the one before; past the deck's end the stations within ABUT m
    lie on the line to the next one. Returns (the heights, how many stations these gave)."""
    ground, z, on = np.array(z, float), np.array(z, float), set()
    for q in places:
        near = np.hypot(*(np.asarray(xy, float) - q).T)
        k0 = min((k for k in range(len(z)) if tops[k]), key=lambda k: near[k], default=None)
        if k0 is None or near[k0] > STEP or k0 in on:
            continue
        for way in (range(k0, len(z)), range(k0, -1, -1)):
            h, k1 = None, None
            for k in way:
                c = [t for t in tops[k] if h is None or abs(t - h) <= DECK_FOLLOW]
                if not c:
                    break
                h = min(c) if h is None else min(c, key=lambda t: abs(t - h))
                z[k], k1 = h, k
                on.add(k)
            rest = [k for k in way if (k - k1) * way.step > 0]
            end = next((k for k in rest if abs(st[k] - st[k1]) > ABUT), None)
            if end is None or not np.isfinite(ground[end]):
                continue    # (the way ends on the slope: the next one's ground is not known here)
            for k in rest[:rest.index(end)]:
                if not tops[k]:
                    z[k] = h + (ground[end] - h) * abs(st[k] - st[k1]) / abs(st[end] - st[k1])
                    on.add(k)
    return z, len(on)


def side_decks(zs, tops, z, at):
    """A road's sides at its stations `at` that took a deck: each the deck there within DECK_NEAR m of its station's
    height nearest it, where one lies over the ground; else the ground's."""
    zs = np.array(zs, float)
    for k in np.flatnonzero(at).tolist():
        c = [h for h in tops[k] if abs(h - z[k]) <= DECK_NEAR and not h < zs[k]]
        if c:
            zs[k] = min(c, key=lambda h: abs(h - z[k]))
    return zs


def chains(E):
    """The bridges' chains of road edges as the page joins them (src/cityTraffic.js spans): an edge of level 1 or more
    on through a node where exactly one other edge of a bridge, not yet in the chain, meets it. [[(edge, forward), ...]],
    each edge in the first chain that holds it."""
    lv, A, B = E["level"], E["a"], E["b"]
    at = defaultdict(list)
    for e in range(len(A)):
        if lv[e] > 0:
            at[A[e]].append(e)
            at[B[e]].append(e)
    seen, out = set(), []
    for e0 in range(len(A)):
        if lv[e0] <= 0 or e0 in seen:
            continue
        mine = {e0}
        ch = [(e0, True)]
        for node, back in ((B[e0], False), (A[e0], True)):
            while True:
                nxt = [o for o in at[node] if o not in mine]
                if len(nxt) != 1:
                    break
                o = nxt[0]
                mine.add(o)
                fa = A[o] == node
                if back:
                    ch.insert(0, (o, not fa))
                else:
                    ch.append((o, fa))
                node = B[o] if fa else A[o]
        seen |= mine
        out.append(ch)
    return out


def bridge_decks(E, got, ground, decks, c):
    """The stations of the roads on bridges on the survey's decks (got {edge: [stations, xy, z, left z, right z]},
    filled in). Along each chain (`chains`) from each end a ground road meets, at that road's height there (its
    station at the node, `onto_decks` already): station by station the surface nearest the one before: a deck over it
    within DECK_FOLLOW m, else within DECK_NEAR m; with none over it the ground within GROUND_FOLLOW m and DECK_NEAR m
    of the line between the streets' heights (OSM's bridge on the land past the survey's deck end). Where the walks from the two ends differ, the one from the nearer end. The stations
    neither reaches lie on the line between those found and the street ends, with no cross slope; with none found,
    between the chain's ends, an end no ground road meets at the ground there (the page's span, src/cityTraffic.js)."""
    lv, A, B = E["level"], E["a"], E["b"]
    ends = defaultdict(list)   # node -> the ground roads' heights at it
    for e, (st, _, z, _, _) in got.items():
        if not lv[e]:
            ends[A[e]].append(z[0])
            ends[B[e]].append(z[-1])
    todo = []
    for ch in chains(E):
        if not any(e in got for e, _ in ch):
            continue
        pts = [points(E["xy"][e]) if f else points(E["xy"][e])[::-1] for e, f in ch]
        lens = [float(arc(p)[-1]) for p in pts]
        n0 = A[ch[0][0]] if ch[0][1] else B[ch[0][0]]
        n1 = B[ch[-1][0]] if ch[-1][1] else A[ch[-1][0]]
        todo.append((ch, lens, n0, n1, pts[0][0], pts[-1][-1]))
    far = np.array([p for *_, p0, p1 in todo for p in (p0, p1)], float).reshape(-1, 2)
    gz = ground(far[:, 0], far[:, 1]) if len(far) else np.zeros(0)
    for i, (ch, lens, n0, n1, _, _) in enumerate(todo):
        street = []   # (the street's height at each end, NaN where no ground road meets it)
        for n in (n0, n1):
            v = [h for h in ends.get(n, ()) if np.isfinite(h)]
            street.append(float(np.median(v)) if v else np.nan)
        L = sum(lens) or 1.0
        rows, s0 = [], 0.0
        for (e, f), n in zip(ch, lens):
            if e in got:
                st = got[e][0]
                for k in range(len(st)):
                    rows.append((s0 + (st[k] if f else n - st[k]), e, k))
            s0 += n
        rows.sort()
        xy = np.array([got[e][1][k] for _, e, k in rows], float)
        nrm = {}
        for e in {e for _, e, _ in rows}:
            p = points(E["xy"][e])
            _, h = at(p, arc(p), got[e][0])
            nrm[e] = np.stack([-h[:, 1], h[:, 0]], 1)
        side = np.array([nrm[e][k] for _, e, k in rows], float)
        q = np.concatenate([xy, xy + side * ACROSS, xy - side * ACROSS])
        tops = decks.tops(q[:, 0], q[:, 1], CAR_SKIP)
        gr = ground(xy[:, 0], xy[:, 1])
        m = len(rows)
        S = np.array([r[0] for r in rows], float)
        walks, line = [], street[0] + (street[1] - street[0]) * S / L
        for h0, order in ((street[0], range(m)), (street[1], range(m - 1, -1, -1))):
            Z, deck, prev = np.full(m, np.nan), np.zeros(m, bool), h0
            if np.isfinite(h0):
                for j in order:
                    on = np.isfinite(gr[j]) and (not np.isfinite(line[j]) or abs(gr[j] - line[j]) <= DECK_NEAR)
                    cand = tops[j] or ([float(gr[j])] if on else [])
                    for reach in ((DECK_FOLLOW, DECK_NEAR) if tops[j] else (GROUND_FOLLOW,)):
                        near = [h for h in cand if abs(h - prev) <= reach]
                        if near:
                            Z[j] = prev = min(near, key=lambda h: abs(h - prev))
                            deck[j] = bool(tops[j])
                            break
            walks.append((Z, deck))
        (Za, Da), (Zb, Db) = walks
        first = np.isfinite(Za) & (~np.isfinite(Zb) | (np.abs(Za - Zb) <= DECK_FOLLOW) | (S <= L / 2))
        Z, deck = np.where(first, Za, Zb), np.where(first, Da, Db)
        found = np.isfinite(Z)
        c["stations on a bridge on a deck of the survey"] += int((found & deck).sum())
        c["stations on a bridge on the ground past the survey's deck"] += int((found & ~deck).sum())
        ks, vs = [S[found]], [Z[found]]
        for s_, h, g in ((0.0, street[0], gz[2 * i]), (L, street[1], gz[2 * i + 1])):
            if np.isfinite(h) or (not found.any() and np.isfinite(g)):
                ks.append([s_])
                vs.append([h if np.isfinite(h) else float(g)])
        ks, vs = np.concatenate(ks), np.concatenate(vs)
        o = np.argsort(ks, kind="stable")
        fill = np.interp(S, ks[o], vs[o]) if len(ks) else np.full(m, np.nan)
        c["stations on a bridge between its decks"] += int((~found & np.isfinite(fill)).sum())
        for j, (_, e, k) in enumerate(rows):
            _, _, z, zl, zr = got[e]
            if deck[j]:
                z[k] = Z[j]
                for zs, tt in ((zl, tops[m + j]), (zr, tops[2 * m + j])):
                    near = [h for h in tt if abs(h - Z[j]) <= DECK_FOLLOW / 2]
                    zs[k] = min(near, key=lambda h: abs(h - Z[j])) if near else Z[j]
            elif found[j]:
                z[k] = zl[k] = zr[k] = Z[j]
            else:
                z[k] = zl[k] = zr[k] = fill[j]


def roads(R, ground, T, E0, N0, log=print, tunnels=None, decks=None):
    """{tile: [way]} of the road edges open to cars or buses: {edge, k0, z, left, right (m; slopes as rises a m)}.
    `tunnels`: the tunnels' heights (road_tunnels.Tunnels), None none; `decks`: the survey's decks (SurveyDecks), None
    none (a road on a bridge has no height then)."""
    E = R["edges"]
    out, c = defaultdict(list), Counter()
    jobs, XY = [], []
    for e in range(len(E["a"])):
        if not (E["car"][e] or E["psv"][e]):
            continue
        p = points(E["xy"][e])
        s = arc(p)
        st = stations(s[-1])
        xy, h = at(p, s, st)
        nrm = np.stack([-h[:, 1], h[:, 0]], 1)   # (to the left)
        jobs.append((e, st, xy))
        XY += [xy, xy + nrm * ACROSS, xy - nrm * ACROSS]
    XY = np.concatenate(XY)
    t0 = time.time()
    Z = ground(XY[:, 0], XY[:, 1])
    log(f"  roads: {len(XY):,} points' ground in {time.time() - t0:.0f} s")
    tops = decks.tops(XY[:, 0], XY[:, 1], CAR_SKIP) if decks is not None else None
    k, got = 0, {}
    for e, st, xy in jobs:
        n = len(st)
        z, zl, zr = Z[k:k + n].copy(), Z[k + n:k + 2 * n].copy(), Z[k + 2 * n:k + 3 * n].copy()
        tp = tops[k:k + 3 * n] if tops is not None else None
        k += 3 * n
        if E["level"][e] < 0 and tunnels:
            z = zl = zr = tunnels.height(e, st)
            c["stations in a tunnel"] += n
            c["stations in a tunnel with no height"] += int((~np.isfinite(z)).sum())
        elif E["level"][e]:
            z[:] = zl[:] = zr[:] = np.nan
            c["stations on a bridge" if E["level"][e] > 0 else "stations in a tunnel"] += n
        elif tp is not None:
            z, moved = onto_decks(z, tp[:n])
            zl, zr = side_decks(zl, tp[n:2 * n], z, moved), side_decks(zr, tp[2 * n:], z, moved)
            c["stations under a deck their street runs onto, on it"] += int(moved.sum())
        c["stations"] += n
        got[e] = [st, xy, z, zl, zr]
    if decks is not None:
        bridge_decks(E, got, ground, decks, c)
    for e, (st, xy, z, zl, zr) in got.items():
        left, right = (zl - z) / ACROSS, (zr - z) / ACROSS
        keys = tile_keys(xy, T, E0, N0)
        for key, lo, hi in cut(xy, keys):
            out[key].append({"edge": e, "k0": lo, "z": z[lo:hi], "left": left[lo:hi], "right": right[lo:hi]})
            c["runs"] += 1
    c["edges"] = len(jobs)
    return out, c


def crossings(R, H, T, E0, N0, lanes=None):
    """{tile: [crossing]} of the roads file's crossings, with their walkers' groups and buttons (data/city.heads.json:
    a walkers' head names the crossings it leads over, 'r' a road's id and 't' a track's) and the lanes they cross
    (data/city.lanes.json `crossings`: [crossing, lane, cm along its edge], the crossing's road place)."""
    over = defaultdict(list)
    for c, ln, _ in (lanes or {}).get("crossings", ()):
        over[c].append(ln)
    groups, button = defaultdict(set), set()
    for h in H["heads"]:
        if h["kind"] != "walk":
            continue
        for k in (h.get("moves") or {}).get("crossings", ()):
            groups[k].add(h["group"])
        if h.get("button"):
            button.add(h["group"])
    out, c = defaultdict(list), Counter()
    for ci, x in enumerate(R["crossings"]):
        key = (math.floor((x["xy"][0] / 1000 + E0) / T), math.floor((x["xy"][1] / 1000 + N0) / T))
        road = x.get("road")
        re_, rm = (road[0], road[1]) if isinstance(road, list) else (-1, road if road is not None else -1)
        tr = x.get("track") or (-1, -1)
        g = sorted(groups.get(("t" if x["kind"] == "tram" else "r") + str(x["id"]), ()))
        out[key].append({"id": x["id"], "kind": KINDS.index(x["kind"]), "control": CONTROLS.index(x["control"]),
                         "x": round(x["xy"][0] / 10), "y": round(x["xy"][1] / 10), "foot": x.get("foot", -1),
                         "road": [re_, rm], "track": list(tr), "groups": g, "button": int(any(q in button for q in g)),
                         "lanes": sorted(over.get(ci, ()))})
        c["crossings"] += 1
        c["naming the lanes they cross"] += bool(over.get(ci))
        c["of a footway"] += "foot" in x
        c["signalled of a footway"] += "foot" in x and x["control"] == "signals"
        c["signalled of a footway with a walkers' group"] += "foot" in x and x["control"] == "signals" and bool(g)
        c["with a button"] += bool(g) and any(q in button for q in g)
    return out, c


STOP_STEP = 2.0         # m between the places along a stop where its lanes are looked for
ON_TRACK = 1.0          # m left of the track's axis a lane's middle may lie and be on the rails (cars behind the tram)
SAME_WAY = 0.7          # the cosine over which a lane goes the tram's way
NO_ENDS = (31.0, 1.0)   # m before its stop point: a stop with no platform's ends, the tram's length (city_placement vienna_of)
STOP_IN = 1.0           # m of a lane inside a stop's area at the least: less is a lane that touches its corner
PASS = 2.15             # m right of the track's axis over which a lane's car passes a standing tram: half the tram's
                        # body (2.5 m) and half a car (city_lanes.CAR_HALF)


def stop_lanes(S, G, R, lanes, T, E0, N0):
    """{tile: [[stop, lane, cm from, cm to, cm right of the track]]}: per Vienna-type stop of the placement record
    (`vienna`: the kerb's offset right of the track; boarders cross the road from the sidewalk, the record's §6.4) the
    driving lanes going the tram's way whose middle lies between ON_TRACK m left of the track's axis and the kerb,
    along the stop between its platform's ends (`p0`, `p1`; where the record has none, NO_ENDS m before its stop point
    on its edge): the stop's area, which a car enters only once the tram moves again. Each lane with its span along
    its edge where its middle is inside the area (the edge's own metres, as the lanes file's), STOP_IN m of it at the
    least, and its middle's place right of the track's axis (the median along the stop). Read every STOP_STEP m
    across the stop, a lane that touched the area's corner had a record of no length (Letenské náměstí, Tusarova,
    Vozovna Žižkov, Březiněveská: 0 to 1.7 m inside); by the area itself the span is the lane's part in it. In the
    tile of the stop's point. Counts, and the stops with none."""
    import shapely
    import city_lanes as cl
    L, E, kinds = lanes["lanes"], R["edges"], lanes["kinds"]
    laid_of = dict(zip(lanes["laid"]["edge"], lanes["laid"]["p"])) if lanes.get("laid") else {}
    tp = [points(x) for x in G["edges"]["xy"]]

    def metres(e, pt):
        """A point's place along edge e, in the edge's own metres (a laid edge's line is not as long as OSM's)."""
        p = np.asarray(P[e])
        return float(np.interp(shapely.line_locate_point(shapely.LineString(p), pt), arc(p), cl.along(P[e])))

    def on_track(place):
        e, m = place
        p = tp[e]
        s = arc(p)
        return np.array([np.interp(m, s, p[:, 0]), np.interp(m, s, p[:, 1])])
    P, held = {}, {}

    def frames(e, n):
        if e not in held:
            held[e] = cl.station_frame(P[e], n)
        return held[e]
    ids, geo, way = [], [], []
    for ln in range(len(L["edge"])):
        if kinds[L["kind"][ln]] not in ("drive", "bus") or not L["dir"][ln]:
            continue
        e = L["edge"][ln]
        if e not in P:   # (an edge laid on its street's line: the lanes file's)
            P[e] = cl.laid(laid_of[e]) if e in laid_of else cl.points(E["xy"][e])
        q = cl.lane_span(L, ln, P, frames, L["from"][ln] / 100, L["to"][ln] / 100)
        if len(q) < 2:
            continue
        ids.append(ln)
        geo.append(shapely.LineString(q))
        v = (q[-1] - q[0]) * L["dir"][ln]
        way.append(v / (np.hypot(*v) or 1))
    tree = shapely.STRtree(np.asarray(geo, dtype=object))
    out, c, none, passing = defaultdict(list), Counter(), [], []
    for st in S["stops"]:
        if st.get("vienna") is None:
            continue
        c["Vienna-type stops"] += 1
        p0, p1 = st.get("p0"), st.get("p1")
        if not p0 or not p1:
            e, m = st["point"]
            d, n_e = st.get("dir") or 1, float(arc(tp[e])[-1])
            p0, p1 = ([e, min(max(m - d * back, 0.0), n_e)] for back in NO_ENDS)
            c["with no platform's ends: the tram's length before its point"] += 1
        a, b = on_track(p0), on_track(p1)
        d = b - a
        n = float(np.hypot(*d))
        if n < 1.0:
            c["with no length"] += 1
            continue
        h = d / n
        right = np.array([h[1], -h[0]])
        kerb = float(st["vienna"])
        area = shapely.Polygon([a - right * ON_TRACK, b - right * ON_TRACK, b + right * kerb, a + right * kerb])
        span, across = {}, defaultdict(list)
        for j in tree.query(area, predicate="intersects").tolist():
            if float(way[j] @ h) < SAME_WAY:
                continue
            inside = geo[j].intersection(area)
            if inside.length < STOP_IN:
                c["lanes touching a stop's area under STOP_IN m: none"] += 1
                continue
            ln = ids[j]
            ends = shapely.get_coordinates(inside)
            ms = [metres(L["edge"][ln], shapely.Point(q)) for q in ends]
            span[ln] = (min(ms), max(ms))
            for u in np.linspace(0.0, n, max(2, int(n / STOP_STEP) + 1)):
                s = a + h * u
                pt = inside.intersection(shapely.LineString([s - right * ON_TRACK, s + right * kerb]))
                if not pt.is_empty:
                    pt = pt if pt.geom_type == "Point" else pt.representative_point()
                    across[ln].append(float((np.array([pt.x, pt.y]) - s) @ right))
            if not across[ln]:   # (inside between two of the cuts: its middle's place there)
                q = shapely.get_coordinates(inside.interpolate(0.5, normalized=True))[0]
                across[ln].append(float((q - a) @ right))
        x, y = on_track(st["point"])
        key = (math.floor((x + E0) / T), math.floor((y + N0) / T))
        beside = []
        for ln, (lo, hi) in sorted(span.items()):
            off = float(np.median(across[ln]))
            out[key].append([st["id"], ln, round(lo * 100), round(hi * 100), round(off * 100)])
            beside += [ln] * (off > PASS)
        c["with a lane between the track and the kerb"] += bool(span)
        c["lanes"] += len(span)
        c["with a lane beside the tram (a car held behind the tram entering the stop)"] += bool(beside)
        c["lanes beside the tram"] += len(beside)
        if beside:
            passing.append({"stop": st["id"], "name": st.get("name"), "at": [round(float(x), 1), round(float(y), 1)], "lanes": beside})
        if not span:
            none.append({"stop": st["id"], "name": st.get("name"), "at": [round(float(x), 1), round(float(y), 1)]})
    c["stops with a lane beside the tram"] = passing
    return out, c, none


def walk_lines(F, walked):
    import shapely
    E = F["edges"]
    idx = np.nonzero(walked)[0]
    lines = [shapely.LineString(points(E["xy"][i])) for i in idx.tolist()]
    return idx, lines, shapely.STRtree(lines)


def accesses(P, F, idx, lines, tree, T, E0, N0):
    """{tile: [[platform, way, edge, mm, d cm]]}: per platform every walked edge within ACCESS_REACH m of its outline,
    at the edge's point nearest it; one with none that near its nearest edge. Counts."""
    import shapely
    from shapely.ops import nearest_points
    out, c, far = defaultdict(list), Counter(), []
    for k, pl in enumerate(P["platforms"]):
        g = shapely.make_valid(shapely.Polygon(pl["p"])) if len(pl["p"]) > 2 else shapely.LineString(pl["p"])
        near = tree.query(g, predicate="dwithin", distance=ACCESS_REACH).tolist()
        if not near:
            j, d = tree.query_nearest(g, return_distance=True, all_matches=False)
            near = [int(j[0])]
            far.append({"platform": k, "name": pl.get("name"), "m": round(float(d[0]), 1)})
        mid = g.centroid
        key = (math.floor((mid.x + E0) / T), math.floor((mid.y + N0) / T))
        c["platforms"] += 1
        for j in sorted(near):
            ln = lines[j]
            inside = ln.intersection(g) if g.area > 0 else None
            if inside is not None and not inside.is_empty:
                q = inside.interpolate(0.5, normalized=True) if inside.length > 0 else inside.representative_point()
                m, d = ln.project(q), 0.0
            else:
                a, _ = nearest_points(ln, g)
                m, d = ln.project(a), float(ln.distance(g))
            out[key].append([k, pl.get("way") or 0, int(idx[j]), round(m * 1000), round(d * 100)])
            c["accesses"] += 1
    c["platforms with none within reach"] = len(far)
    return out, c, far


def osm_doors(root=ROOT, log=print):
    """OSM's buildings as rings and its metro entrances, in the city frame, from the snapshot's extract."""
    import osm_local
    from geo import Frame
    import city_osm
    if not osm_local.available():
        log("  doors: no OSM extract (raw/osm/praha.osm.pbf): none")
        return [], []
    F = Frame()
    rings = []
    for e in osm_local.ways(lambda t: "building" in t):
        t = e.get("tags", {})
        geom = e.get("geometry") or []
        if t.get("building") in ("roof", "construction", "no") or len(geom) < 3:
            continue
        if t.get("building:min_level") or t.get("min_height"):
            continue
        x, y = F.xy([q["lat"] for q in geom], [q["lon"] for q in geom])
        r = city_osm.ring([(float(a), float(b)) for a, b in zip(x, y)])
        if len(r) >= 3:
            rings.append(r)
    nodes = osm_local.nodes(lambda t: t.get("railway") == "subway_entrance")
    ex, ey = F.xy([q["lat"] for q in nodes], [q["lon"] for q in nodes]) if nodes else ([], [])
    return rings, [(float(a), float(b)) for a, b in zip(ex, ey)]


def doors(rings, entrances, F, idx, lines, T, E0, N0):
    """{tile: [[edge, mm, x, y, ix, iy, metro]] (cm)}: tools/network.py find_doors' rule over the walked graph, a door in
    the tile of its point on the edge. Counts."""
    from scipy.spatial import cKDTree
    W, S, X = [], [], []
    for j, ln in enumerate(lines):
        L = ln.length
        m = np.arange(math.floor(L / DOOR_WALK) + 1) * DOOR_WALK
        p = np.asarray(ln.coords)
        q, _ = at(p, arc(p), m)
        W.append(np.full(len(m), j))
        S.append(m)
        X.append(q)
    W, S, X = np.concatenate(W), np.concatenate(S), np.concatenate(X)
    tree = cKDTree(X)
    out, c = defaultdict(list), Counter()

    def put(j, x, y, ix, iy, metro, m):
        key = (math.floor((x + E0) / T), math.floor((y + N0) / T))
        out[key].append([int(idx[W[j]]), round(m * 1000), round(x * 100), round(y * 100), round(ix * 100), round(iy * 100), metro])

    for r in rings:
        ring = np.asarray(r, float)
        cx, cy = ring.mean(axis=0)
        closed = np.vstack([ring, ring[:1]])
        s = arc(closed)
        fs, _ = at(closed, s, np.arange(math.floor(s[-1] / DOOR_OUTLINE) + 1) * DOOR_OUTLINE)
        d, m = tree.query(fs, distance_upper_bound=DOOR_REACH + 1e-3)
        ok = np.isfinite(d) & (d <= DOOR_REACH)
        c["buildings"] += 1
        if not ok.any():
            continue
        k = int(np.argmin(np.where(ok, d, np.inf)))
        j = int(m[k])
        fx, fy = fs[k]
        to_c = math.hypot(cx - fx, cy - fy) or 1
        put(j, X[j, 0], X[j, 1], fx + (cx - fx) / to_c * DOOR_IN, fy + (cy - fy) / to_c * DOOR_IN, 0, S[j])
        c["doors"] += 1
    for ex, ey in entrances:
        d, j = tree.query((ex, ey))
        c["metro entrances"] += 1
        if d <= ENTRANCE_REACH:
            put(int(j), X[j, 0], X[j, 1], ex, ey, 1, S[j])
            c["metro doors"] += 1
    return out, c


def network_file(name, graph, builds, box, runs, ways, xs, ds, acs, sls=()):
    """A tile's layer file (the module's docstring) and its count (runs)."""
    zs = [r["z"] for r in runs] + [w["z"] for w in ways]
    zz = np.concatenate(zs) if zs else np.zeros(0)
    zz = zz[np.isfinite(zz)]
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(zz.mean()), 2) if len(zz) else 0.0]
    pts = np.concatenate([r["p"] for r in runs]) if runs else np.zeros((0, 2))
    P = (np.round(pts * 1000).astype(np.int64) - np.round(np.asarray(o[:2]) * 1000).astype(np.int64)).astype("<i4")

    def cmz(z):
        v = np.round((np.asarray(z, float) - o[2]) * 100)
        return np.where(np.isfinite(v), np.clip(v, NO_Z + 1, 32767), NO_Z).astype("<i2")

    def slope(v):
        v = np.round(np.asarray(v, float) * 1000)
        return np.where(np.isfinite(v), np.clip(v, -SLOPE_MAX, SLOPE_MAX), 0).astype("<i2")
    Z = np.concatenate([cmz(r["z"]) for r in runs]) if runs else np.zeros(0, "<i2")
    SD = np.asarray([v for r in runs if r["side"] for kk in r["side"] for v in kk], "<i2") if runs else np.zeros(0, "<i2")
    WZ = [np.stack([cmz(w["z"]), slope(w["left"]), slope(w["right"])], 1).ravel() for w in ways]
    WZ = np.concatenate(WZ).astype("<i2") if WZ else np.zeros(0, "<i2")
    groups = sorted({g for x in xs for g in x["groups"]})
    gi = {g: i for i, g in enumerate(groups)}
    header = {"tile": name, "layer": LAYER, "graph": graph, **builds, "o": o,
              "runs": [[r["edge"], r["p0"], len(r["p"]), r["k0"], len(r["z"]), (2 if r.get("stand") else 1) if r["side"] else 0,
                        r.get("on", 0)] for r in runs],
              "ways": [[w["edge"], w["k0"], len(w["z"])] for w in ways],
              "crossings": [[x["id"], x["kind"], x["control"], x["x"], x["y"], x["foot"], *x["road"], *x["track"],
                             [gi[g] for g in x["groups"]], x["button"], x.get("lanes", [])] for x in xs],
              "groups": groups, "doors": ds, "accesses": acs, "stopLanes": list(sls),
              "counts": [len(P), len(Z), len(SD) // 2, len(WZ) // 3]}
    payload = P.tobytes() + Z.tobytes() + np.asarray(SD, "<i2").tobytes() + WZ.tobytes()
    return tile_file.pack(header, payload)


def read(blob):
    """A layer file as arrays: (header, {points (n, 2) m, z (m, NaN none), sides (n, 2) cm, ways (n, 3) [z m, ‰, ‰]})."""
    h, pay = tile_file.unpack(blob)
    n_p, n_z, n_s, n_w = h["counts"]
    P = np.frombuffer(pay, "<i4", count=2 * n_p).reshape(-1, 2) / 1000 + np.asarray(h["o"][:2])
    a = np.frombuffer(pay, "<i2", count=n_z + 2 * n_s + 3 * n_w, offset=8 * n_p)
    Z = a[:n_z].astype(float)
    Z = np.where(Z == NO_Z, np.nan, Z / 100 + h["o"][2])
    S = a[n_z:n_z + 2 * n_s].reshape(-1, 2)
    W = a[n_z + 2 * n_s:].reshape(-1, 3).astype(float)
    W[:, 0] = np.where(W[:, 0] == NO_Z, np.nan, W[:, 0] / 100 + h["o"][2])
    return h, {"points": P, "z": Z, "sides": S, "ways": W}


class GroundSamples:
    """Cache per source tile. A run can extend past its tile and road slopes sample either side."""

    def __init__(self, folder, T, E0, N0):
        self.store = city_cache.Store(folder, ("tile_network", "tile_objects", "tile_file", "network"), [T, E0, N0])
        self.files = {}
        self.used = self.total = 0

    def __call__(self, tile, path, x, y, calculate):
        if path not in self.files:
            self.files[path] = city_cache.file_hash(path)
        key = self.store.key(tile, self.files[path], hashlib.sha256(x).hexdigest(), hashlib.sha256(y).hexdigest())
        self.total += len(x)
        body = self.store.get(key)
        if body is not None and len(body) == 8 * len(x):
            self.used += len(x)
            return np.frombuffer(body, dtype="<f8")
        z = calculate()
        self.store.put(key, np.asarray(z, dtype="<f8").tobytes())
        return z


def city_doors(F, idx, lines, T, E0, N0, log):
    """The walked graph and OSM extract determine doors independently of lanes and ground coverage."""
    import geo
    import osm_local
    import scipy
    folder = city_cache.directory("network-doors")
    store = None
    if folder and osm_local.available():
        import stepcache
        packages = stepcache.versions(["osmium"])
        store = city_cache.Store(folder, ("tile_network", "city_osm", "geo", "osm_local"),
                                 [T, E0, N0, scipy.__version__, geo.pyproj.__version__, geo.pyproj.proj_version_str, packages])
        key = store.key(city_cache.file_hash(osm_local.PRAHA), city_cache.file_hash(os.path.join(geo.GRID_DIR, geo.GRID)),
                        city_cache.digest(F))
        body = store.get(key)
        if body is not None:
            stepcache.reused_reads({"packages": packages}, ROOT)
            rows, counts = json.loads(body)
            log(f"  reused doors in {len(rows)} tiles")
            return {tuple(k): v for k, v in rows}, Counter(counts)
    rings, entrances = osm_doors(log=log)
    result, counts = doors(rings, entrances, F, idx, lines, T, E0, N0) if rings or entrances else ({}, Counter())
    if store:
        store.put(key, json.dumps([list(result.items()), counts], separators=(",", ":")).encode())
    return result, counts


def build(F, R, H, P, ground, T, E0, N0, rings=(), entrances=(), only=None, log=print, lanes=None, S=None, G=None,
          tunnels=None, places=None, decks=None):
    """{tile: (runs, ways, crossings, doors, accesses, stop lanes)} and the counts. `only`: the tiles (e, n) kept, None
    all; lanes: data/city.lanes.json, S: data/city.placement.json, G: data/city.graph.json (without them the crossings
    name no lanes and the stops none); tunnels: the roads' heights in them (road_tunnels.Tunnels); places: the walkers'
    places beside the streets checked (walk_places.Places): without it every street keeps its walkers as the graph has
    them; decks: the survey's decks (SurveyDecks), None none."""
    walked, share = largest(F)
    log(f"  the largest component: {int(walked.sum()):,} edges, {share:.1%} of the walked km")
    sides, cp = None, Counter()
    if places is not None:
        stand, _ = stand_in_sides(F, R, lanes, walked, log, also=places.tram_streets(walked))
        walked, got, by_lanes, cp = places.fix(walked, stand)
        sides = (got, by_lanes)
        F = dict(F, edges=dict(F["edges"], walk=walked.astype(int).tolist()))   # (the cached doors know it by this)
        log(f"  walkers off the road and the rails: {dict(cp)}")
    keep = (lambda k: True) if only is None else (lambda k: k in only)
    walked_all = walked
    if only is not None:   # (the edges reaching the tiles kept, by their box: a trial needs not read the city's ground)
        lo = np.array([min(k[0] for k in only) * T - E0, min(k[1] for k in only) * T - N0]) - 1
        hi = np.array([(max(k[0] for k in only) + 1) * T - E0, (max(k[1] for k in only) + 1) * T - N0]) + 1
        reaches = lambda flat: bool(((p := points(flat)).min(0) <= hi).all() and (p.max(0) >= lo).all())  # noqa: E731
        walked = walked.copy()
        for i in np.nonzero(walked)[0].tolist():
            walked[i] = reaches(F["edges"]["xy"][i])
    stand, cst = stand_in_sides(F, R, lanes, walked, log) if sides is None else ({}, Counter())
    over = defaultdict(list)    # (a way over a track's tunnel on a deck, tools/street_graph.py)
    for o in R.get("over") or ():
        if o["on"] == "foot" and o["by"] != "ground":
            over[o["way"]].append((o["xy"][0] / 1000, o["xy"][1] / 1000))
    runs, cf = footways(F, walked, ground, T, E0, N0, log, stand, sides, decks, over)
    cf.update({f"stand-in: {k}": v for k, v in cst.items()})
    if only is not None:
        E = R["edges"]
        on = [int(bool((E["car"][e] or E["psv"][e]) and reaches(E["xy"][e]))) for e in range(len(E["a"]))]
        R = dict(R, edges=dict(E, car=on, psv=[0] * len(on)))
    ways, cr = roads(R, ground, T, E0, N0, log, tunnels, decks)
    xs, cx = crossings(R, H, T, E0, N0, lanes)
    sls, cs, no_lanes = stop_lanes(S, G, R, lanes, T, E0, N0) if (lanes and S and G) else ({}, Counter(), [])
    idx, lines, tree = walk_lines(F, walked_all)
    acs, ca, far = accesses(P, F, idx, lines, tree, T, E0, N0)
    if rings is None:
        ds, cd = city_doors(F, idx, lines, T, E0, N0, log)
    else:
        ds, cd = doors(rings, entrances, F, idx, lines, T, E0, N0) if (rings or entrances) else ({}, Counter())
    keys = {k for d in (runs, ways, xs, ds, acs, sls) for k in d if keep(k)}
    out = {k: (runs.get(k, []), ways.get(k, []), xs.get(k, []), ds.get(k, []), acs.get(k, []), sls.get(k, [])) for k in keys}
    counts = {"largest component's share of the walked km": round(share, 4), "footways": dict(cf), "walkers' places": dict(cp), "roads": dict(cr),
              "crossings": dict(cx), "accesses": dict(ca), "platforms apart": far, "doors": dict(cd),
              "stops with no platform": dict(cs), "stops with no platform and no lane found": no_lanes}
    return out, counts


class LaneRefs:
    """Local slots in order of use. Two strips on one edge can have the same kind, direction and i."""

    def __init__(self, lanes):
        self.lanes = lanes["lanes"]
        self.rules = [lanes["roads"], lanes["station"], lanes["kinds"], self.lanes["smooth"]]
        self.taxi = set(self.lanes["taxi"])
        self.ordinal = []
        seen = Counter()
        for e in self.lanes["edge"]:
            self.ordinal.append(seen[e])
            seen[e] += 1

    def record(self, i):
        if not 0 <= i < len(self.ordinal):
            raise ValueError(f"unknown lane {i}")
        return [self.ordinal[i], *[self.lanes[k][i] for k in ("edge", "dir", "i", "kind", "off", "w", "from", "to")],
                self.lanes["on"].get(str(i)), i in self.taxi]

    def local(self, xs, sls):
        slots = {}

        def slot(i):
            return slots.setdefault(i, len(slots))

        crossings = [dict(x, lanes=[slot(i) for i in x.get("lanes", [])]) for x in xs]
        stops = [[s, slot(i), *rest] for s, i, *rest in sls]
        key = city_cache.digest([self.rules, [self.record(i) for i in slots]])[:32]
        return crossings, stops, {"laneKey": key, "laneIds": list(slots)}


def write(out, graph, builds, index, root=ROOT, only=None, refs=None):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): {bytes a tile, outside}."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    if only is not None and refs and index.get("layers", {}).get(LAYER, {}).get("lanes") not in (None, builds["lanes"]):
        raise ValueError("the lanes changed: rebuild the full network before selecting tiles")
    if only is None:
        for t in entries.values():
            t.pop(LAYER, None)
    keep, sizes, outside = set(), [], Counter()
    for (e, n), (runs, ways, xs, ds, acs, sls) in sorted(out.items()):
        name = names.get((e, n))
        if name is None or "ground" not in entries[name]:
            outside["tiles"] += 1
            outside["runs"] += len(runs)
            outside["crossings"] += len(xs)
            outside["doors"] += len(ds)
            outside["accesses"] += len(acs)
            outside["stop lanes"] += len(sls)
            continue
        mapping, header = {}, builds
        if refs:
            xs, sls, mapping = refs.local(xs, sls)
            mapping["lanes"] = builds["lanes"]
            header = {"footways": builds["footways"], "roads": builds["roads"], "laneKey": mapping["laneKey"]}
        blob = network_file(name, graph, header, tile_box(e, n), runs, ways, xs, ds, acs, sls)
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entries[name][LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": len(runs), **mapping}
        sizes.append(len(blob))
    if only is None:
        tile_file.prune((LAYER,), keep, root, list(entries.values()))
    index.setdefault("layers", {})[LAYER] = {"kinds": list(KINDS), "controls": list(CONTROLS), "step": STEP,
                                             "across": ACROSS, "noZ": NO_Z, **builds}
    import sources
    n_runs = sum(len(v[0]) for v in out.values())
    index["provenance"] = sources.stamp("tile_network.py", prev=index.get("provenance"), lists={
        "network": sources.single("streets", "osm", n_runs, "footway runs of the city's footway graph cut to the tiles")})
    index["attribution"] = sources.attribution(index["provenance"])
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return {"sizes": sizes, "outside": dict(outside)}


def brotli_sizes(names, root=ROOT):
    """Keep the quality-11 size for each distinct layer, independent of lane numbering."""
    import brotli
    quality = 11
    folder = city_cache.directory("network-brotli")
    store = city_cache.Store(folder, ("tile_network",), [brotli.__version__, quality]) if folder else None
    reused = 0
    out = []
    for n in names:
        b = tile_file.blob(n, LAYER, root)
        if b is None:
            continue
        if store:
            key = store.key(hashlib.sha256(b).hexdigest())
            body = store.get(key)
            if body is not None and len(body) == 8:
                out.append(int.from_bytes(body, "little"))
                reused += 1
                continue
        size = len(brotli.compress(b, quality=quality))
        out.append(size)
        if store:
            store.put(key, size.to_bytes(8, "little"))
    if store:
        print(f"  reused {reused} of {len(out)} network Brotli sizes")
    return out


def pct(v, qs=(50, 90, 100)):
    return [round(float(x) / 1e3, 1) for x in np.percentile(v, qs)] if len(v) else []


def main(argv=None):
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tiles", help="only these tiles (names, comma-separated): a trial; the other tiles keep theirs")
    ap.add_argument("--no-doors", action="store_true", help="no doors (no OSM extract read)")
    ap.add_argument("--json", help="the counts and sizes, written here")
    a = ap.parse_args(argv)
    t0 = time.time()
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    rd = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))  # noqa: E731
    F, R, H, P = rd("city.footways.json"), rd("city.roads.json"), rd("city.heads.json"), rd("city.platforms.json")
    graph = index.get("graph")
    for name, d in (("city.footways.json", F), ("city.roads.json", R), ("city.heads.json", H), ("city.platforms.json", P)):
        if d.get("graph") != graph:
            sys.exit(f"data/{name} is of graph {d.get('graph')}, the tiles of {graph}: python -P -E tools/rebuild.py")
    if R.get("footways") not in (None, F["build"]):
        sys.exit(f"data/city.roads.json names footways {R.get('footways')}, data/city.footways.json is {F['build']}")
    if not os.path.exists(os.path.join(ROOT, "data", "city.lanes.json")):
        sys.exit("no data/city.lanes.json: the city's lanes first (python -P -E tools/city_lanes.py --areas)")
    lanes, S, G = rd("city.lanes.json"), rd("city.placement.json"), rd("city.graph.json")
    if lanes.get("roads") != R["build"]:
        sys.exit(f"data/city.lanes.json is of roads {lanes.get('roads')}, data/city.roads.json is {R['build']}: tools/city_lanes.py first")
    if S.get("graph") != graph:
        sys.exit(f"data/city.placement.json is of graph {S.get('graph')}, the tiles of {graph}: python -P -E tools/rebuild.py")
    T, (E0, N0) = index["tile"], index["origin"]
    only = None
    if a.tiles:
        by = {t["name"]: (t["e"], t["n"]) for t in index["tiles"]}
        only = {by[n] for n in a.tiles.split(",")}
    print(f"read in {time.time() - t0:.0f} s")
    folder = city_cache.directory("network-ground")
    samples = GroundSamples(folder, T, E0, N0) if folder else None
    ground = tile_objects.CityGround(index, samples=samples)
    import tile_decks
    areas = rd("city.dtm.json")["areas"]
    tunnels = road_tunnels.Tunnels(R["edges"], ground, road_tunnels.covered_edges(R["edges"], road_tunnels.osm_tags(R["edges"])),
                                   road_tunnels.surfaces_over(areas))
    decks = SurveyDecks(tile_decks.Decks(areas, tile_decks.city_tracks()))
    out, counts = build(F, R, H, P, ground, T, E0, N0, [] if a.no_doors else None, only=only, lanes=lanes, S=S, G=G, tunnels=tunnels,
                        places=walk_places.city(F, G), decks=decks)
    if samples:
        print(f"  reused {samples.used:,} of {samples.total:,} network ground samples")
    builds = {"footways": F["build"], "roads": R["build"], "lanes": lanes.get("build")}
    res = write(out, graph, builds, index, only=only, refs=LaneRefs(lanes))
    sizes = res["sizes"]
    names = [t["name"] for t in index["tiles"] if LAYER in t and (only is None or (t["e"], t["n"]) in only)]
    br = brotli_sizes(names)
    counts["files"] = {"tiles": len(sizes), "bytes": sum(sizes), "kB a tile p50/p90/max": pct(sizes),
                       "brotli": sum(br), "brotli kB a tile p50/p90/max": pct(br), "outside the tiles": res["outside"]}
    counts["seconds"] = round(time.time() - t0, 1)
    text = json.dumps(counts, indent=1, ensure_ascii=False)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
