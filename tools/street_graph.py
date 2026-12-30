# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's road and footway graphs beside its track graph (#16; the maintainer's direction of 2026-12-04: built
for the city, not per line, part of the baseline every line is driven on).

    python -P -E tools/street_graph.py            # data/city.roads.json and data/city.footways.json
    python -P -E tools/street_graph.py --stats    # the numbers per line (its tiles) and for the city; writes nothing

**What is in them.** OSM's ways from the snapshot's extract (tools/osm_local.py) that touch the city's tiles
(tools/city_tiles.py: every 500 m tile within 1,200 m of the track graph, data/city.graph.json):
- the **road graph**: the ways cars, buses and lorries drive (ROAD), split into edges at every node two of them share
  and where one crosses a track at the street's level. A node is OSM's node (`id`), so a tile's piece of the graph
  joins the next one's by ID (docs/decisions/2026-11-29-city-data-model.md §3); a node made where a road crosses a
  track OSM has no shared node for has `id` 0 and is known by its place.
- the **footway graph**: the ways people walk (FOOT), the same way; a street's sidewalks where OSM tags them on the
  street (`sidewalk`, not `separate`), the streets OSM tags none on where the survey has them, and the streets walked
  on their carriageway (WALKED_ON) run along the street's line, the edge's `on` saying which. The **survey's
  sidewalks** (its sidewalk and cycle areas, DTM ZPS, every district package: read_survey) give such an edge `side`,
  where its walkers walk: each side's offset from the street's line every SIDE_STEP m, the first of those areas out to
  SIDE_OUT m and SIDE_IN m into it, none where OSM's own footway runs within COVER m (it is that sidewalk, mapped
  apart) or OSM says that side has none or a separate one; on a street OSM tags a sidewalk on, only the sides it tags.
- **crossings** (in the roads file, one list for both graphs and the track graph): where a road or a footway crosses
  a track at the street's level (`kind` level or tram), and where a footway crosses a road at OSM's crossing node
  (`kind` road); each with its `control` (signals, zebra, none, unknown: OSM's crossing tags) and its places on each
  graph it lies on: `track` [edge, mm along it] (the track graph's edge of `graph`), `road` [edge, mm], `foot` the
  footway graph's node. One record a crossing: trams, cars and walkers read the same identity (the maintainer, #16).
- **over a track's tunnel** (#449): a way OSM puts at the street's level that crosses a track inside its tunnel
  (data/city.structures.json `tunnels` of kind `tube`) passes over it: no crossing, no node there, no car or walker
  meets the tram. Not where OSM has the way and a tram way of the tunnel share the crossing's node (they meet at the
  rails, the way tagged a tunnel itself or not), nor in a `hall` (a depot's, a building's passage: the street runs in
  under the same roof). One decision (`OverTunnels`) for a way across the track and a street ending at it (`touch`). Where the survey has a deck over the crossing
  (data/city.dtm.json, level 1 and up), or the maintainer says the way lies on one (data/truth.json `tunnelRoads`),
  the ground under the way is the tunnel's floor: over the cut and along that deck a road's edges are a bridge's
  (`level` 1, `deck_stretches`), split where it comes onto it; a walked way stays whole at the street's level, its
  heights the deck's by tools/tile_network.py `over_decks` (a footway on a bridge has none and is walked unseen).
  Elsewhere the ground over the tunnel is the street and the way stays on it. A
  fact also says where a way does run through the tunnel at the rails (`passes` "through"): that crossing stays. A fact
  holds within FACT_AT m of its place, not along the whole way, and before OSM's nodes, tags and tunnels. Each such place
  is in the roads file's `over`: [{way, on: road or foot, track: [edge, mm], xy, by: deck, fact or ground}], a street's
  end with `touch` 1.
- **junctions** (roads file): the road graph's nodes where three edges or more meet, joined into one junction where
  an edge of at most JOIN m links two of them, JOIN_ONE m where it is one-way or a link (a dual carriageway's crossing
  is four of OSM's nodes; a bridge's edge or a motorway's joins none: an interchange's ramps meet it at merges; nor
  does an edge with a stop line or crossing mapped inside it, where a car may stop; the maintainer's word on a pair of
  nodes, data/truth.json streetJunctions from tools/junction_review.py's cards, wins over the rule; where it says
  cars still wait on the edge inside one junction, the edge is an approach of it too, `inner`);
  and per junction
  its **approaches**: each edge a car may enter it by, with the **stop place** on it (mm from the edge's `a`):
  OSM's stop line where one is mapped on it within STOP_REACH m (traffic signals, stop, give way, by their direction),
  else before the last zebra in the way (ZEBRA_CLEAR m before its crossing node; a zebra OSM tags on a crossing way
  with no node on the road, on the road's level, counts); else the same back along the street through its own nodes (`stopEdge` [edge, dir] the edge it lies on);
  else the junction's edge, EDGE_AT m before its node by the street's class, within the street (#1035; `src` osm,
  zebra or edge). OSM's signal within AT_NODE m of the node is the junction's (`kind` signals, `sig`), not its stop
  line; its `lanes` that way (OSM's).
  The stop line per lane and the lanes' places across the carriageway are #556's division's.

**The files**, column-wise as data/city.graph.json (tools/track_graph.py): `nodes` (`id`, `xy` flat mm in the city
frame, `n` the edges meeting there), `edges` (`a`, `b`, `way` OSM's way ID, `length` mm, `xy` its points flat in mm,
each after the first as the difference from the one before, and per graph its attributes below), `build` the CRC-32 of
the file's own lists, `graph` the track graph's build the track places are of. Roads' edges: `cls` (CLASSES index),
`oneway` (1 the way from a to b, -1 back, 0 both), `lanes` [that way, back] (0 not tagged), `level` (1 on a bridge
or a deck over a track's tunnel, -1 in a tunnel, else 0, as placement.separated), `car` (1 open to cars: placement.road's `c`), `psv` (1 open to
buses: a bus lane or a street closed to the rest is a road too). Footways' edges: `cls`
(FOOT_CLASSES), `on` (0 its own way, 1 a sidewalk tagged on the street, 2 the street's carriageway, 3 the survey's
sidewalk along a street OSM tags none on), `level`, `walk` (0 a cycleway closed to walkers), `side` (on 1 and 3: [left,
right] of the way's direction, each a list of offsets in cm from the edge's line at its points every SIDE_STEP m from
`a` and at `b`, 0 where that side has no sidewalk; null without the survey's).
The edges keep OSM's topology: a walker on a sidewalk reaches the street's node and crosses there.

**Bicycles** ride both graphs, with no graph of their own (the maintainer, 2026-12-06: Prague's cycling is mostly
shared roads, bus lanes, painted lanes, footways open to bikes): a road edge's `bike` (1 bikes may ride it: not a
motorway or a `motorroad`, no `bicycle=no` or `use_sidepath`), `cyc` [the way's own direction, back] the cycle lane OSM
tags on the street each way (CYC_KINDS: 1 a painted lane, 2 a track, 3 a bus lane shared, 4 a shared lane's marks,
5 a lane against a one-way street's traffic, 6 a dashed strip cars may run over) and `contra` (1 a one-way street bikes
ride both ways, `oneway:bicycle=no` or a contraflow lane); a footway edge's `bike` (0 no, 1 allowed: a path, `bicycle=yes`; 2 designated: a cycleway,
`bicycle=designated`; steps none unless tagged) and `seg` (`segregated`: 1 yes, 2 no, 0 not tagged).
"""
import argparse
import json
import math
import os
import re
import sys
import time
import zlib
from collections import Counter, defaultdict

import shapely
import shapely.ops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import placement as pl  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROADS_OUT = os.path.join(ROOT, "data", "city.roads.json")
FOOT_OUT = os.path.join(ROOT, "data", "city.footways.json")
FORMAT = 1
MM = 1000
CLASSES = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary",
           "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street", "service",
           "busway", "road")
ROAD = set(CLASSES)
FOOT_CLASSES = ("footway", "path", "steps", "pedestrian", "cycleway", "platform", "corridor", "elevator", "bridleway",
                "track") + CLASSES
FOOT = {"footway", "path", "steps", "pedestrian", "platform", "corridor", "elevator", "bridleway", "track"}
WALKED_ON = {"living_street", "residential", "service", "unclassified", "road"}  # (walked on where no sidewalk is
                                                                                 # tagged: no kerb apart)
NO_WALK = {"motorway", "motorway_link", "trunk", "trunk_link"}
ALONG = 0.95     # |cos|: a way this much in line with the track runs along it, crossing it nowhere (city_placement)
SNAP = 3.0       # m: OSM's node of the way on a tram way this near a crossing is the crossing's (its identity)
TOUCH = 1.2      # m: a road's node this near a track it does not cross meets it there (a side street ending on the
                 # tram's street: its cars cross the track turning; tools/city_placement.py HIT)
JOIN = 15.0      # m: a road edge this short between two nodes of three edges or more joins them into one junction
JOIN_ONE = 28.0  # m: a one-way or link edge this short does (a dual carriageway's two halves, a turning lane); the
#                  maintainer's cards (#16, 2026-12-07): one-way or link edges up to 20 m one junction 14 of 16, 20-28
#                  m 11 of 12, 28-30 m 0 of 2 (two-way edges stay at JOIN: over 15 m one 3 of the sample's 14)
DECK_BY = 3.0    # m: a survey's deck this near where a way crosses over a track's tunnel is the one it lies on
FACT_AT = 10.0   # m: a fact's place (tunnelRoads `at`) speaks for the tracks its way crosses this near it (a pair, 3-5 m)
CUT = 4.0        # m either side of a tunnel's track the ground is its floor, not the street's
LANE = 3.5       # m: a lane's width, for the strip of a road that is over the cut
ABUT = 5.0       # m past a deck's end the ground may still be the cutting's slope: the span stands on the ground there
PIECE = 10.0     # m: a shorter piece of a way beside or between its stretches on a deck is the deck's
PIECE_END = 25.0  # m: and one this short up to the way's end (the division reads the ground by a station each 10 m: at
#                  Těšnov 20 m between the deck and the merge lost one of its two lanes)
STOP_REACH = 40.0  # m before a junction where an approach's mapped stop line is looked for
CLEAR = 1.5      # m: the least a stop line stands from the street's start (another junction)
# m before a zebra's crossing node (mid-crosswalk) the stop line stands where none is mapped: OSM's own signal stop
# lines stand a median 5.3 m before the crossing node just ahead (q25-q75 3.9-6.1, 801 approaches, batch L), the
# orthophoto's painted ones 5.5 m (7 of 30 sampled, #1035, 2026-12-07)
ZEBRA_CLEAR = 5.3
# m before the junction's node the stop line stands where neither a stop line nor a zebra is mapped along the street
# (the junction's edge, #1035): the median of the 1,803 mapped ones at signalled junctions (batch L's data,
# 2026-12-07), by the street's class; no better told by the crossing road's width (its lanes mostly untagged)
EDGE_AT = {"main": 16.0, "link": 20.0, "minor": 13.0}
AT_NODE = 3.0    # m: OSM's signal this near the junction's node is the junction's ("it has lights"), not a stop line
STOP_TAGS = {"traffic_signals": "signals", "stop": "stop", "give_way": "give_way"}
# the survey's sidewalks along a street (tools/network.py's rule for a line's, #683, from the survey's own areas)
# (measured city-wide on the sides OSM speaks of, 2026-12-06: the survey's sidewalk or cycle area within 12 m of the
# street's line is found on 85 % of the sides OSM has a sidewalk on, its own way or tagged on the street, and on 15 % of
# those it says have none and maps no footway beside; with `paved` 86 % and 24 %, within 20 m 88 % and 43 %; from the
# survey's kerb, as network.py from the fitted one, worse: its carriageway runs on into car parks and cross streets)
WALK_AREAS = ("sidewalk", "cycle")    # the survey's classes a street's sidewalk is
SIDE_STEP = 3.0    # m between a street's samples
SIDE_OUT = (0.5, 12.0)    # m out from the street's line where its sidewalk is looked for, each side
SIDE_IN = 1.0      # m into the sidewalk the walkers' line runs (network.py's)
SIDE_RUN = 15.0    # m: a shorter run of sidewalk is none (network.py's)
COVER = 5.0        # m: OSM's own footway this near the survey's sidewalk is that sidewalk, mapped (network.py's COVER)


def mm(v):
    return int(round(v * MM))


def control(tags):
    """A crossing's control from OSM's tags: signals, zebra, none or unknown."""
    c = tags.get("crossing")
    if c == "traffic_signals" or tags.get("crossing:signals") == "yes" or tags.get("highway") == "traffic_signals":
        return "signals"
    if c in ("zebra", "marked", "uncontrolled") or tags.get("crossing:markings") not in (None, "no") \
            or tags.get("crossing_ref") == "zebra":
        return "zebra"
    if c in ("unmarked", "no", "informal") or tags.get("crossing:markings") == "no":
        return "none"
    return "unknown"


def below(tags):
    """Whether OSM puts a way under the street by its floor alone (`level`, no tunnel or layer; #1244): the metro's
    vestibules and the passages under a square, whose walkers stood on the street over them. A walkers' way with a floor
    -1 or lower, a stair up from it too (`-1;0`); not a sidewalk (a sunken street's). A road only as a garage's aisle or
    indoors: a street's `level` (Angolská's -1) is the building's beside it."""
    floors = [float(v) for part in tags.get("level", "").split(";")
              if (m := re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)(?:-(-?\d+(?:\.\d+)?))?\s*", part)) for v in m.groups() if v]
    if not floors or min(floors) > -1:
        return False
    if tags.get("highway") in FOOT | {"cycleway"}:
        return tags.get("footway") != "sidewalk"
    return max(floors) <= -1 and (tags.get("service") == "parking_aisle" or tags.get("indoor") not in (None, "no")
                                  or tags.get("covered") not in (None, "no") or tags.get("tunnel") not in (None, "no"))


def level(tags):
    """1 on a bridge, -1 in a tunnel or below, 0 at the street's level (placement.separated, else `below`)."""
    if not pl.separated(tags):
        return -1 if below(tags) else 0
    if tags.get("bridge") not in (None, "no"):
        return 1
    if tags.get("tunnel") not in (None, "no"):
        return -1
    try:
        return 1 if float(tags.get("layer", "0").split(";")[0]) > 0 else -1
    except ValueError:
        return 0


def lanes(tags, way_dir):
    """OSM's lanes the way from a to b (`way_dir` 1, the way's own) and back: [ahead, back], 0 where not tagged."""
    def n(k):
        try:
            return int(str(tags.get(k, "")).split(";")[0])
        except ValueError:
            return 0
    fwd, back, total = n("lanes:forward"), n("lanes:backward"), n("lanes")
    ow = oneway(tags)
    if ow:
        one = fwd or total
        fwd, back = (one, 0) if ow > 0 else (0, one)
    elif total and not (fwd or back):
        fwd = back = total // 2 if total > 1 else 0
    elif total and fwd and not back:
        back = max(0, total - fwd)
    elif total and back and not fwd:
        fwd = max(0, total - back)
    return [fwd, back] if way_dir > 0 else [back, fwd]


def oneway(tags):
    """1 one way along the OSM way, -1 against it, 0 both."""
    ow = tags.get("oneway")
    if ow in ("yes", "true", "1") or tags.get("junction") in ("roundabout", "circular") \
            or tags.get("highway") in ("motorway", "motorway_link") and ow != "no":
        return 1
    return -1 if ow == "-1" else 0


def psv(tags):
    """1 where buses may drive the road: open to vehicles, or to buses (`bus`, `psv`) where closed to the rest."""
    if any(tags.get(k) in ("yes", "designated", "permissive") for k in ("bus", "psv")):
        return 1
    return 0 if any(tags.get(k) in ("no", "private") for k in ("access", "vehicle", "motor_vehicle")) else 1


def side_tags(tags):
    """OSM's word on each side's sidewalk [left, right] along the way: 1 tagged on the street, 0 separate or none, None
    not said."""
    out = [None, None]
    for k, i in (("left", 0), ("right", 1)):
        for v in (tags.get("sidewalk"), tags.get("sidewalk:both"), tags.get(f"sidewalk:{k}")):
            if v in ("both", k, "yes"):
                out[i] = 1
            elif v in ("separate", "no", "none") or (v in ("left", "right") and v != k and out[i] is None):
                out[i] = 0
    return out


YES = ("yes", "designated", "permissive")
# OSM's cycle lanes on a street (`cycleway`, `cycleway:left|right|both`): a road edge's `cyc` per direction
CYC = {"lane": 1, "track": 2, "share_busway": 3, "opposite_share_busway": 3, "shared_lane": 4, "opposite_lane": 5,
       "opposite_track": 5, "opposite": 5, "soft_lane": 6}
CYC_KINDS = ("none", "lane", "track", "shared bus lane", "shared lane", "contraflow", "soft lane")


def road_bike(tags):
    """A road's bicycle flags: (bike: 1 bikes may ride it, 0 not; cyc: [the way's own direction, back] the cycle lane
    kind each way (CYC, 0 none); contra: 1 a one-way street bikes ride both ways)."""
    hw, b = tags.get("highway", ""), tags.get("bicycle")
    closed = hw.startswith("motorway") or tags.get("motorroad") == "yes" or b in ("no", "use_sidepath") or (
        any(tags.get(k) in ("no", "private") for k in ("access", "vehicle")) and b not in YES)
    ow = oneway(tags)
    contra = int(bool(ow) and tags.get("oneway:bicycle") == "no")
    fwd = back = 0
    both = CYC.get(tags.get("cycleway"), 0) or CYC.get(tags.get("cycleway:both"), 0)
    right, left = CYC.get(tags.get("cycleway:right"), 0), CYC.get(tags.get("cycleway:left"), 0)
    if ow:    # (the lanes as the traffic runs: a left one on a one-way street against it where it says so)
        if both == 5:
            back = 5
        elif both:
            fwd = both
            back = both if contra and tags.get("cycleway:both") else 0
        fwd = right if right and right != 5 else fwd
        if left:
            if left == 5 or tags.get("cycleway:left:oneway") == "-1" or contra:
                back = left
            else:
                fwd = fwd or left
        back = 5 if right == 5 else back
        if back:
            contra = 1
        fwd, back = (fwd, back) if ow > 0 else (back, fwd)
    else:
        fwd = back = both
        fwd, back = right or fwd, left or back
    return (0 if closed else 1), [fwd, back], contra


def foot_bike(tags, on, road=None):
    """A walked edge's flags: (walk: 1 walkers may use it; bike: 0 no, 1 bikes may, 2 designated for them; seg: 1
    segregated, 2 not, 0 not tagged). `road`: road_bike's for a street walked on its carriageway (`on` 2)."""
    hw, b, f = tags.get("highway"), tags.get("bicycle"), tags.get("foot")
    walk = 0 if f == "no" or (hw == "cycleway" and f not in YES) else 1
    if on == 2:
        bike = road[0] if road else 1
    elif on in (1, 3):
        bike = 1 if any(tags.get(k) in YES for k in ("sidewalk:bicycle", "sidewalk:both:bicycle",
                                                     "sidewalk:right:bicycle", "sidewalk:left:bicycle")) else 0
    elif b in ("no", "dismount", "use_sidepath"):
        bike = 0
    elif hw == "cycleway" or b == "designated":
        bike = 2
    elif b in ("yes", "permissive"):
        bike = 1
    else:
        bike = 1 if hw in ("path", "track", "bridleway") else 0
    return walk, bike, {"yes": 1, "no": 2}.get(tags.get("segregated"), 0)


def walked(tags):
    """The footway graph's `on` for an OSM way: 0 its own, 1 a sidewalk along the street, 2 on the carriageway, None
    not walked (a motorway, or a street whose sidewalks are their own ways or none)."""
    hw = tags.get("highway")
    if tags.get("area") == "yes" or (tags.get("foot") == "no" and not (
            hw == "cycleway" or tags.get("bicycle") in YES)) or (
            tags.get("access") in ("no", "private") and tags.get("foot") not in YES and tags.get("bicycle") not in YES):
        return None
    if hw in FOOT or hw == "cycleway":    # (a cycleway closed to walkers too, its `walk` 0: the bikes' own ways)
        return 0
    if hw not in ROAD or hw in NO_WALK:
        return None
    # Both sides can be answered separately. On Dukelských hrdinů (left no, right separate) the
    # residential fallback put walkers on the rails beside the mapped sidewalk (#1376).
    sides = side_tags(tags)
    if 1 in sides:
        return 1
    if sides == [0, 0]:
        return None
    return 2 if hw in WALKED_ON or tags.get("foot") in ("yes", "designated") else None


class Graph:
    """One graph from OSM ways: `ways` [(way, points m [(x, y)], node ids, attributes)]; `split` {way index: [(at, (x,
    y), node id or 0)]} where an edge must end mid-segment or at a node the way does not share (the track crossings:
    `at` is (segment index, t along it)); `force` the OSM nodes every way through them is split at (a footway's crossing
    over a road: the road's node, met by the crossing way mid-way)."""

    def __init__(self, ways, split=None, force=()):
        split = split or {}
        uses = Counter()
        for _, _, ids, _ in ways:
            for k, n in enumerate(ids):
                uses[n] += 1 if 0 < k < len(ids) - 1 else 2  # (an end is a node whatever shares it)
        for n in force:
            uses[n] += 2
        cut = defaultdict(list)    # way index: sorted [(segment index, t, xy, node id)]
        for wi, pts in split.items():
            cut[wi] = sorted(pts, key=lambda q: q[0])
        self.node_of, self.nodes, self.edges = {}, [], []
        self.ways = ways

        def node(nid, xy):
            key = nid or ("x", round(xy[0], 3), round(xy[1], 3))
            k = self.node_of.get(key)
            if k is None:
                k = self.node_of[key] = len(self.nodes)
                self.nodes.append({"id": nid, "xy": xy, "n": 0})
            return k
        for wi, (way, P, ids, attrs) in enumerate(ways):
            marks = [(k, 0.0, P[k], ids[k]) for k in range(len(P)) if k in (0, len(P) - 1) or uses[ids[k]] > 1]
            for (k, t), xy, nid in [((q[0][0], q[0][1]), q[1], q[2]) for q in cut.get(wi, ())]:
                marks.append((k, t, xy, nid))
            marks.sort(key=lambda q: (q[0], q[1]))
            dedup = []
            for m in marks:
                if dedup and math.hypot(m[2][0] - dedup[-1][2][0], m[2][1] - dedup[-1][2][1]) < 0.01:
                    if m[3] and not dedup[-1][3]:
                        dedup[-1] = m
                    continue
                dedup.append(m)
            cum = [0.0]    # (m along the way at each of its points: an edge's `s0`, where it starts on its way)
            for k in range(1, len(P)):
                cum.append(cum[-1] + math.hypot(P[k][0] - P[k - 1][0], P[k][1] - P[k - 1][1]))
            for (k0, t0, xy0, n0), (k1, t1, xy1, n1) in zip(dedup, dedup[1:]):
                if t1 > 0.0:    # (the cut lies past P[k1], within its segment)
                    pts = [xy0] + [P[k] for k in range(k0 + 1, k1 + 1)] + [xy1]
                else:
                    pts = [xy0] + [P[k] for k in range(k0 + 1, k1)] + [xy1]
                a, b = node(n0, xy0), node(n1, xy1)
                if a == b and len(pts) < 3:
                    continue
                L = sum(math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts)))
                s0 = cum[k0] + (t0 * (cum[k0 + 1] - cum[k0]) if t0 > 0.0 else 0.0)
                self.edges.append({"a": a, "b": b, "way": way, "pts": pts, "length": L, "wi": wi, "s0": s0, **attrs})
                self.nodes[a]["n"] += 1
                self.nodes[b]["n"] += 1

    def pieces(self):
        """[[edge indexes]] joined at nodes, largest (by length) first."""
        up = list(range(len(self.nodes)))

        def find(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i
        for e in self.edges:
            ra, rb = find(e["a"]), find(e["b"])
            if ra != rb:
                up[ra] = rb
        by = defaultdict(list)
        for i, e in enumerate(self.edges):
            by[find(e["a"])].append(i)
        return sorted(by.values(), key=lambda v: -sum(self.edges[i]["length"] for i in v))


def edge_lines(g):
    """The track graph's edges as shapely lines in m."""
    import track_graph
    return [shapely.LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]


def tubes(structures):
    """Per track edge its tunnels of their own [(from, to)] in m (data/city.structures.json; not a `hall`)."""
    return [[tuple(r) for r, k in zip(rs, ks) if k == "tube"]
            for rs, ks in zip(structures["tunnels"], structures["tunnel_kinds"])]


def tunnel_facts(root=ROOT):
    """The maintainer's word on ways at a track's tunnel (data/truth.json tunnelRoads): {way: [("over" or "through",
    (x, y)), ...]}."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    out = defaultdict(list)
    for f in truth.get("tunnelRoads", {}).get("facts", []):
        out[f["way"]].append((f["passes"], tuple(f["at"])))
    return dict(out)


class OverTunnels:
    """Whether a way that comes to a track passes over the track's tunnel or meets its rails (#449), one decision for a
    way across the track (`track_crossings`) and a street's end at it (`touch`). `spans`: `tubes`; `facts`:
    `tunnel_facts`; `tube_nodes`: OSM's nodes of the tram ways in a tunnel of their own."""

    def __init__(self, spans=None, facts=None, tube_nodes=()):
        self.spans, self.facts, self.tube_nodes, self.used = spans, facts or {}, tube_nodes, set()

    def said(self, ways, xy):
        """The fact on any of `ways` within FACT_AT m of xy: "through", "over" or None (the nearest fact's)."""
        near = [(math.dist(at, xy), w, k) for w in ways for k, (_, at) in enumerate(self.facts.get(w, ()))]
        d, w, k = min(near, default=(math.inf, 0, 0))
        if d > FACT_AT:
            return None
        self.used.add((w, k))
        return self.facts[w][k][0]

    def tube(self, ti, m):
        """Whether the track's place is in a tunnel of its own."""
        return bool(self.spans) and any(a <= m <= b for a, b in self.spans[ti])

    def meets(self, ways, xy, ti, m, nid=0):
        """Whether the ways are at the rails in the tunnel whatever their own level: a fact's word, else OSM's node
        `nid` the way shares with a tram way of the tunnel."""
        said = self.said(ways, xy)
        return said == "through" if said else nid in self.tube_nodes and self.tube(ti, m)

    def over(self, ways, xy, ti, m, nid=0):
        """Whether ways at the street's level pass over the track there: a fact's word, else in a tunnel where they
        share no node with it."""
        said = self.said(ways, xy)
        return said == "over" if said else self.tube(ti, m) and nid not in self.tube_nodes

    def unused(self):
        """The facts [(way, passes, at)] no way was asked about: the way, the track or OSM moved from the place."""
        return [(w, *f) for w, fs in self.facts.items() for k, f in enumerate(fs) if (w, k) not in self.used]


def survey_decks(root=ROOT):
    """The survey's decks a way may lie on (data/city.dtm.json, level 1 and up, no roof) as polygons."""
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    out = [shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or () if len(h) > 2])
           for a in areas if (a.get("l") or 0) > 0 and a["c"] != "roof" and len(a.get("r") or ()) > 2]
    return [p if p.is_valid else p.buffer(0) for p in out]


def deck_near(tree, at):
    """The survey's decks (an STRtree of them, or None) a way at the point `at` lies on: within DECK_BY m."""
    return [int(i) for i in tree.query(at, predicate="dwithin", distance=DECK_BY)] if tree is not None else []


def deck_stretches(ways, passed, tracks, rule, decks=()):
    """The stretches of the ways that lie on a deck over a track's tunnel: ({way index: [(from, to)] m along it}, what
    each of `passed` stands on: "deck", "fact" or "ground"). `passed`: track_crossings' crossings over a tunnel;
    `rule`: OverTunnels. On a deck where the survey has one within DECK_BY m of the crossing, or a fact says "over". The
    stretch: where the way's strip (its lanes) is over the cut (CUT m either side of the tunnel's tracks), and on along
    the survey's deck as long as the way's line lies on it, and ABUT m more at both ends; one less than PIECE_END m from
    the way's end or PIECE m from the next stretch runs on to it."""
    found, by = defaultdict(list), []
    tree = shapely.STRtree(decks) if len(decks) else None
    open_ = {(ti, max(0.0, m - FACT_AT), min(tracks[ti].length, m + FACT_AT)) for _, _, ti, m in passed if not rule.tube(ti, m)}
    cuts = [(e, a, b) for e, rs in enumerate(rule.spans or ()) for a, b in rs] + sorted(open_)    # (a fact's, no tunnel known)
    cuts = [shapely.ops.substring(tracks[e], a, b).buffer(CUT, cap_style="flat") for e, a, b in cuts]
    cut = shapely.STRtree(cuts) if cuts else None
    for wi, xy, ti, m in passed:
        wid, P, _, attrs = ways[wi]
        at, line = shapely.Point(xy), shapely.LineString(P)
        near = deck_near(tree, at)
        said = rule.said([wid], xy) == "over"
        by.append("fact" if said else "deck" if near else "ground")
        if by[-1] == "ground":
            continue
        half = (sum(attrs.get("lanes") or ()) or 2) * LANE / 2 if "lanes" in attrs else LANE / 2
        strip = line.buffer(half, cap_style="flat").intersection(shapely.union_all([cuts[int(i)] for i in cut.query(at, predicate="dwithin", distance=CUT)]))
        part = min(shapely.get_parts(strip), key=lambda g: g.distance(at))
        s = [line.project(shapely.Point(q)) for q in part.exterior.coords]
        lo, hi = min(s), max(s)
        if near:
            on = line.intersection(shapely.union_all([decks[int(i)].buffer(0.05) for i in tree.query(line, predicate="intersects")]))
            runs = sorted(sorted(line.project(shapely.Point(g.coords[k])) for k in (0, -1)) for g in shapely.get_parts(on) if g.length > 0)
            for a, b in runs + runs[::-1]:    # (a deck's areas one after the other, either way from the cut)
                if a <= hi and b >= lo:
                    lo, hi = min(lo, a), max(hi, b)
        found[wi].append((max(0.0, lo - ABUT), min(line.length, hi + ABUT)))
    out, ends = {}, set()
    # (the ways of the most lanes first: only one runs on to a node by PIECE_END, two there would be one span turned back)
    for wi, v in sorted(found.items(), key=lambda q: (-sum(ways[q[0]][3].get("lanes") or ()), q[0])):
        L, ids, keep = shapely.LineString(ways[wi][1]).length, ways[wi][2], []
        for lo, hi in sorted(v):
            lo = 0.0 if lo < (PIECE if ids[0] in ends else PIECE_END) else lo
            hi = L if L - hi < (PIECE if ids[-1] in ends else PIECE_END) else hi
            if keep and lo - keep[-1][1] < PIECE:
                keep[-1] = (keep[-1][0], max(hi, keep[-1][1]))
            else:
                keep.append((lo, hi))
        ends |= {ids[0]} if keep[0][0] == 0 else set()
        ends |= {ids[-1]} if keep[-1][1] == L else set()
        out[wi] = keep
    return out, by


def cut_at(P, m):
    """((segment, t), (x, y)) of the place `m` m along a way's points: Graph's `split`."""
    for k in range(len(P) - 1):
        L = math.hypot(P[k + 1][0] - P[k][0], P[k + 1][1] - P[k][1])
        if m < L or k == len(P) - 2:
            t = min(1.0, m / L) if L else 0.0
            return (k, t), (P[k][0] + (P[k + 1][0] - P[k][0]) * t, P[k][1] + (P[k + 1][1] - P[k][1]) * t)
        m -= L


def lifted(G, stretches):
    """Graph G's edges on a deck over a track's tunnel (deck_stretches): a bridge's (`level` 1), `over` True."""
    for e in G.edges:
        mid = e["s0"] + e["length"] / 2
        if any(lo <= mid <= hi for lo, hi in stretches.get(e["wi"], ())):
            e["level"], e["over"] = 1, True


def track_crossings(ways, tracks, tram_nodes, rule=None, passed=None):
    """Where each way at the street's level crosses a track of the graph: {way index: [((segment, t), (x, y), OSM
    node or 0, track edge, m along it)]}. A way's node on a tram way within SNAP m is the crossing's (OSM's crossing);
    where the way runs along the track (|cos| over ALONG) it crosses nothing there. Nor where it
    passes over the track's tunnel (`rule`: OverTunnels): (way index, (x, y), track edge, m along it) goes to `passed`.
    A way on a bridge or in a tunnel crosses only where that rule has it at the rails."""
    rule = rule or OverTunnels()
    out = defaultdict(list)
    if not ways or not tracks:
        return out
    tree = shapely.STRtree(tracks)
    lines = [shapely.LineString(P) for _, P, _, _ in ways]
    for wi, ti in zip(*tree.query(lines, predicate="intersects")):
        wi, ti = int(wi), int(ti)
        way, P, ids, attrs = ways[wi]
        T = tracks[ti]
        for k in range(len(P) - 1):
            seg = shapely.LineString([P[k], P[k + 1]])
            if not seg.intersects(T):
                continue
            hit = seg.intersection(T)
            for h in getattr(hit, "geoms", [hit]):
                if h.is_empty or h.geom_type != "Point":
                    continue
                x, y = h.x, h.y
                m = T.project(h)
                d = 0.5
                p0, p1 = T.interpolate(max(0.0, m - d)), T.interpolate(min(T.length, m + d))
                tx, ty = p1.x - p0.x, p1.y - p0.y
                sx, sy = P[k + 1][0] - P[k][0], P[k + 1][1] - P[k][1]
                n1, n2 = math.hypot(tx, ty), math.hypot(sx, sy)
                if n1 < 1e-9 or n2 < 1e-9 or abs((tx * sx + ty * sy) / n1 / n2) > ALONG:
                    continue
                # (OSM's node of this way on a tram way near it: the crossing's identity, the edge split there)
                best, nid, at = SNAP, 0, None
                for j in range(len(P)):
                    if ids[j] in tram_nodes:
                        dd = math.hypot(P[j][0] - x, P[j][1] - y)
                        if dd < best:
                            best, nid, at = dd, ids[j], j
                if attrs.get("level"):
                    if not rule.meets([way], (x, y), ti, m, nid):
                        continue
                elif rule.over([way], (x, y), ti, m, nid):
                    # (once a way and track, as a crossing: a node on the track is on two segments)
                    if passed is not None and not any(q[0] == wi and q[2] == ti and math.dist(q[1], (x, y)) < SNAP for q in passed):
                        passed.append((wi, (x, y), ti, m))
                    continue
                if nid:
                    xy, where = P[at], ((at, 0.0) if at < len(P) - 1 else (at - 1, 1.0))
                    m = T.project(shapely.Point(xy))
                else:
                    xy = (x, y)
                    t = math.hypot(x - P[k][0], y - P[k][1]) / n2
                    where = (k, t) if t < 1.0 else (k + 1, 0.0) if k + 1 < len(P) - 1 else (k, 1.0)
                out[wi].append((where, xy, nid, ti, m))
    # (one crossing a way and track: two hits within SNAP m are the same, as at a node shared)
    for wi, v in out.items():
        v.sort(key=lambda q: q[0])
        keep = []
        for q in v:
            if keep and keep[-1][3] == q[3] and math.hypot(q[1][0] - keep[-1][1][0], q[1][1] - keep[-1][1][1]) < SNAP:
                continue
            keep.append(q)
        out[wi] = keep
    return out


def pair(G, e):
    """An edge's two ends as OSM's node IDs, sorted (a junction fact's key), or None where one has none."""
    a, b = G.nodes[e["a"]]["id"], G.nodes[e["b"]]["id"]
    return (min(a, b), max(a, b)) if a and b else None


def joins(G, e, held=False, join=JOIN, join_one=JOIN_ONE):
    """Whether the rule joins edge `e`'s two ends, each a node of three edges or more, into one junction: at most `join`
    m long, `join_one` m one-way or a link; not a bridge's or a motorway's (an interchange's ramps meet the motorway at
    merges, not at one junction); not `held`, an edge a stop line or crossing is mapped on (a car may stop there)."""
    c = CLASSES[e["cls"]]
    return (e["length"] <= (join_one if e["oneway"] or c.endswith("_link") else join) and not e["level"]
            and not c.startswith("motorway") and not held)


def junctions(G, join=JOIN, join_one=JOIN_ONE, held=(), facts=None):
    """The road graph's junctions: [[node indexes]], the nodes of three edges or more joined by an edge `joins`
    joins (`held`: the edges a stop line or crossing is mapped on), or as the maintainer's word `facts` {pair: join}
    says; each node's junction (or -1)."""
    J = [i for i, n in enumerate(G.nodes) if n["n"] >= 3]
    up = {i: i for i in J}
    facts = facts or {}

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for ei, e in enumerate(G.edges):
        if e["a"] not in up or e["b"] not in up or e["a"] == e["b"]:
            continue
        word = facts.get(pair(G, e))
        if word if word is not None else joins(G, e, ei in held, join, join_one):
            ra, rb = find(e["a"]), find(e["b"])
            if ra != rb:
                up[ra] = rb
    groups = defaultdict(list)
    for i in J:
        groups[find(i)].append(i)
    out = sorted((sorted(v) for v in groups.values()), key=lambda v: v[0])
    of = [-1] * len(G.nodes)
    for k, v in enumerate(out):
        for i in v:
            of[i] = k
    return out, of


def along(e, xy):
    """m along edge `e` (its pts) of the point nearest `xy`."""
    best, s, acc = math.inf, 0.0, 0.0
    P = e["pts"]
    for i in range(len(P) - 1):
        ax, ay = P[i]
        bx, by = P[i + 1]
        L = math.hypot(bx - ax, by - ay)
        t = 0.0 if L < 1e-9 else max(0.0, min(1.0, ((xy[0] - ax) * (bx - ax) + (xy[1] - ay) * (by - ay)) / L / L))
        d = math.hypot(ax + (bx - ax) * t - xy[0], ay + (by - ay) * t - xy[1])
        if d < best:
            best, s = d, acc + L * t
        acc += L
    return s


def edge_group(cls):
    """EDGE_AT's group of a road class (CLASSES index)."""
    name = CLASSES[cls]
    if name.endswith("_link"):
        return "link"
    return "main" if name in ("motorway", "trunk", "primary", "secondary", "tertiary") else "minor"


def street_back(G, at, of, ei, d, reach=STOP_REACH):
    """The approach's street back from its junction: [(edge, dir, m from the junction's node to the edge's end nearer
    it)], from edge `ei` run way `d` back through nodes of its own (two edges, no junction) until `reach` m."""
    out, acc = [], 0.0
    while True:
        e = G.edges[ei]
        out.append((ei, d, acc))
        acc += e["length"]
        s = e["a"] if d > 0 else e["b"]
        if acc >= reach or of[s] >= 0 or len(at[s]) != 2:
            return out
        ei = at[s][0] if at[s][1] == ei else at[s][1]
        d = 1 if G.edges[ei]["b"] == s else -1


def on_street(G, chain, far):
    """(edge, m from its a) `far` m before the junction's node along `chain` (street_back), within the street."""
    for ei, d, acc in chain:
        L = G.edges[ei]["length"]
        if far <= acc + L or ei == chain[-1][0]:
            f = min(far - acc, L)
            return ei, d, (L - f if d > 0 else f)


def approaches(G, groups, of, places, stops=None):
    """Each junction's approaches: [{edge, dir, junction, stop: m from a, src, sig, kind, lanes}], `stopEdge` [edge,
    dir] where the stop line lies on an edge before the approach's own. `places` {edge: [(m, kind, OSM node, its
    direction 1/-1/0 along the edge or None)]}: the stop lines and crossings mapped on it. `stops` {node pair: OSM node
    or True}: an edge inside a junction cars still wait on (junction_stops), an approach of it too (`inner`).
    The stop line: OSM's on the approach's edge (`osm`), else CLEAR before its zebra (`zebra`); else the same back
    along the street through its own nodes, where OSM splits a street into ways (STOP_REACH from the node); else
    the junction's edge, EDGE_AT before its node, within the street (`edge`). (Before #1035 the last was the node
    itself, the junction's middle: 673 of the 2,476 car heads at signalled junctions, batch L.)"""
    out = []
    at = defaultdict(list)
    for ei, e in enumerate(G.edges):
        at[e["a"]].append(ei)
        at[e["b"]].append(ei)
    for ei, e in enumerate(G.edges):
        for d, end in ((1, e["b"]), (-1, e["a"])):
            j = of[end]
            start = e["a"] if d > 0 else e["b"]
            if j < 0:
                continue
            inner = of[start] == j
            if inner:    # (inside its junction: an approach only where the maintainer says cars wait on it)
                w = (stops or {}).get(pair(G, e))
                if not w or (w is not True and w != G.nodes[end]["id"]):
                    continue
            if e["oneway"] and e["oneway"] != d:
                continue
            L = e["length"]
            def far(m, L=L, d=d):    # (m before the junction's node)
                return L - m if d > 0 else m
            stop, src, sig, kind = (L if d > 0 else 0.0), "node", None, "none"
            mapped = [(far(m), m, k, n) for m, k, n, dd in places.get(ei, ()) if k in STOP_TAGS.values()
                      and (dd in (None, 0) or dd == d) and far(m) <= STOP_REACH]
            mark = [q for q in mapped if q[0] < AT_NODE]    # (the junction's own tag: signalled, its line elsewhere)
            if mark:
                _, _, kind, sig = min(mark)
            mapped = [q for q in mapped if q[0] >= AT_NODE]
            zebras = [(far(m), m) for m, k, n, dd in places.get(ei, ()) if k == "zebra" and far(m) <= STOP_REACH]
            where = None
            if mapped:
                _, stop, kind, sig = min(mapped)
                src = "osm"
            else:    # (CLEAR before the zebra, or back along the street; else the junction's edge)
                chain = street_back(G, at, of, ei, d, reach=STOP_REACH + ZEBRA_CLEAR)
                total = chain[-1][2] + G.edges[chain[-1][0]]["length"]
                found = [(1, min(zebras)[0], min(zebras)[0] + ZEBRA_CLEAR, "none", None, "zebra")] if zebras else []
                for q, dq, acc in (() if zebras else chain[1:]):
                    Lq = G.edges[q]["length"]
                    for m, k, n, dd in places.get(q, ()):
                        f = acc + (Lq - m if dq > 0 else m)
                        if f > STOP_REACH:
                            continue
                        if k in STOP_TAGS.values() and dd in (None, 0, dq) and f >= AT_NODE:
                            found.append((0, f, f, k, n, "osm"))
                        elif k == "zebra":
                            found.append((1, f, f + ZEBRA_CLEAR, "none", None, "zebra"))
                if found:
                    _, _, f, k_, n_, src = min(found)
                    if src == "osm" or not mark:
                        kind, sig = k_, n_
                else:
                    f, src = min(EDGE_AT[edge_group(e["cls"])], max(0.0, total - CLEAR)), "edge"
                q, dq, stop = on_street(G, chain, min(f, total))
                if q != ei:
                    where = [q, dq]
            out.append({"edge": ei, "dir": d, "junction": j, "stop": stop, "src": src, "sig": sig, "kind": kind,
                        "lanes": e["lanes"][0 if d > 0 else 1], **({"stopEdge": where} if where else {}),
                        **({"inner": True} if inner else {})})
    return out


def crossing_ways(osm_ways, R, places):
    """`places` with the zebras OSM tags on a crossing way (`footway=crossing`, its crossing tags a zebra's or
    signals') where it crosses a road with no crossing node there (#1035): for the approaches' stop lines only, so the
    junctions stay as the nodes made them."""
    lines = [shapely.LineString(e["pts"]) for e in R.edges]
    tree = shapely.STRtree(lines)
    out = defaultdict(list, {k: list(v) for k, v in places.items()})
    for wid, P, ids, t in osm_ways:
        if t.get("footway") != "crossing" or control(t) not in ("zebra", "signals") or len(P) < 2:
            continue
        w = shapely.LineString(P)
        for ei in tree.query(w, predicate="crosses"):
            ei = int(ei)
            if (0 if R.edges[ei].get("over") else R.edges[ei]["level"]) != level(t):
                continue    # (a footbridge's or an underpass's crossing over another level, #1035's orthophoto)
            hit = w.intersection(lines[ei])
            for pt in getattr(hit, "geoms", [hit]):
                if pt.geom_type != "Point":
                    continue
                m = lines[ei].project(pt)
                if not any(k in ("zebra", "crossing") and abs(m - q) < 3.0 for q, k, *_ in out[ei]):
                    out[ei].append((m, "zebra", wid, None))
    return out


def read_survey(root=ROOT):
    """The survey's walking areas at the street's level (WALK_AREAS, DTM ZPS OPL: every district package of the
    snapshot, tools/dtm_packages.py) as shapely polygons in the city frame; [] without the packages."""
    import geo
    import gpkg
    import zps_layers
    from dtm_packages import select_packages
    F = geo.Frame()
    try:
        packages = select_packages(root)
    except (SystemExit, OSError, ValueError):
        return []
    out, seen = [], set()

    def walk(geom):
        t, c = geom
        if t == "Polygon":
            yield c
        elif t == "MultiPolygon":
            for part in c:
                yield from walk(part)
    for p in packages:
        for t in gpkg.layers(p.opl):
            try:
                cls = zps_layers.classify(t)
            except ValueError:
                continue
            if cls not in WALK_AREAS:
                continue
            for f in gpkg.features(p.opl, t):
                if not f["geom"] or (f.get("UrovenUmisteniObjektuZPS") or 0) != 0:
                    continue
                for rings in walk(f["geom"]):
                    key = tuple((q[0], q[1]) for q in rings[0])
                    if key in seen:    # (an area on a district border is in both districts' packages, #316)
                        continue
                    seen.add(key)
                    loc = [[(q[0] - F.E0, q[1] - F.N0) for q in r] for r in rings]
                    poly = shapely.Polygon(loc[0], [r for r in loc[1:] if len(r) > 3])
                    if not poly.is_valid:
                        poly = shapely.make_valid(poly)
                    if not poly.is_empty:
                        out.append(poly)
    return out


def survey_street(tags):
    """Whether the survey may give a street its sidewalks: a road walkers may use, at the street's level, whose
    sidewalks OSM does not map as ways of their own or deny on both sides."""
    hw = tags.get("highway")
    if hw not in ROAD or hw in NO_WALK or level(tags) or tags.get("area") == "yes" or tags.get("foot") == "no":
        return False
    if tags.get("access") in ("no", "private") and tags.get("foot") not in YES:
        return False
    return side_tags(tags) != [0, 0]


def survey_sidewalks(lines, polys, footways=()):
    """The survey's sidewalk along each street of `lines` [shapely lines]: {line index: (s m along it every SIDE_STEP,
    [left offsets, right offsets] m out from it, NaN where none)}. Each sample's sidewalk is the first walking area out
    to SIDE_OUT m each side, SIDE_IN m into it; where OSM's own footway `footways` runs within COVER m of it, none
    (OSM maps it apart); a run under SIDE_RUN m is none."""
    import numpy as np
    out = {}
    if not polys or not lines:
        return out
    tree = shapely.STRtree(polys)
    ftree = shapely.STRtree(list(footways)) if footways else None
    S, idx = [], []
    for li, L in enumerate(lines):
        n = int(L.length // SIDE_STEP) + 1
        s = np.minimum(np.arange(n + (L.length > (n - 1) * SIDE_STEP + 0.5)) * SIDE_STEP, L.length)
        S.append(s)
        idx.append(np.full(len(s), li))
    s_all, l_all = np.concatenate(S), np.concatenate(idx)
    G = np.array(lines, dtype=object)[l_all]
    P = shapely.line_interpolate_point(G, s_all)
    A = shapely.line_interpolate_point(G, np.maximum(s_all - 0.5, 0.0))
    B = shapely.line_interpolate_point(G, s_all + 0.5)
    px, py = shapely.get_x(P), shapely.get_y(P)
    hx, hy = shapely.get_x(B) - shapely.get_x(A), shapely.get_y(B) - shapely.get_y(A)
    hn = np.hypot(hx, hy)
    hn[hn < 1e-9] = 1.0
    hx, hy = hx / hn, hy / hn
    off = []
    for side in (1, -1):    # (left of the way's direction, then right)
        nx, ny = -hy * side, hx * side
        a0, a1 = SIDE_OUT
        segs = shapely.linestrings(np.stack([np.stack([px + nx * a0, py + ny * a0], 1),
                                             np.stack([px + nx * a1, py + ny * a1], 1)], 1))
        si, pi = tree.query(segs, predicate="intersects")
        d = np.full(len(segs), np.nan)
        if len(si):
            hit = shapely.intersection(segs[si], np.array(polys, dtype=object)[pi])
            dd = shapely.distance(P[si], hit)
            ok = np.isfinite(dd)
            best = np.full(len(segs), np.inf)
            np.minimum.at(best, si[ok], dd[ok])
            d = np.where(np.isfinite(best), best + SIDE_IN, np.nan)
        if ftree is not None:
            q = np.isfinite(d)
            k = np.flatnonzero(q)
            pts = shapely.points(px[k] + nx[k] * d[k], py[k] + ny[k] * d[k])
            near = ftree.query(pts, predicate="dwithin", distance=COVER)[0]
            d[k[np.unique(near)]] = np.nan
        off.append(d)
    start = 0
    for li, s in enumerate(S):
        sides = []
        for d in off:
            v = d[start:start + len(s)].copy()
            k = 0
            while k < len(v):    # (runs: a shorter one than SIDE_RUN is none)
                if np.isnan(v[k]):
                    k += 1
                    continue
                j = k
                while j + 1 < len(v) and not np.isnan(v[j + 1]):
                    j += 1
                if s[j] - s[k] < SIDE_RUN:
                    v[k:j + 1] = np.nan
                k = j + 1
            sides.append(v)
        start += len(s)
        if any(not np.isnan(v).all() for v in sides):
            out[li] = (s, sides)
    return out


def edge_sides(e, found):
    """A footway edge's sidewalks from its way's survey_sidewalks: [left, right] offsets in cm at the edge's own samples
    (every SIDE_STEP m from its `a`, and its `b`), 0 where none; None where the survey has none along it."""
    import numpy as np
    s, sides = found
    L = e["length"]
    n = int(L // SIDE_STEP) + 1
    t = np.minimum(np.arange(n + (L > (n - 1) * SIDE_STEP + 0.5)) * SIDE_STEP, L) + e["s0"]
    k = np.clip(np.searchsorted(s, t), 1, len(s) - 1)
    k = np.where(np.abs(s[k - 1] - t) <= np.abs(s[k] - t), k - 1, k)    # (the nearest sample of the way's)
    out = [[0 if np.isnan(v) else max(1, round(v * 100)) for v in d[k].tolist()] for d in sides]
    return out if any(any(v) for v in out) else None


def junction_facts(root=ROOT):
    """The maintainer's word on which of OSM's road nodes are one junction (data/truth.json streetJunctions, written by
    tools/junction_review.py --import): {(node, node): join}."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    return {tuple(f["nodes"]): bool(f["join"]) for f in truth.get("streetJunctions", {}).get("facts", [])}


def junction_stops(root=ROOT):
    """The maintainer's stop lines inside one junction (data/truth.json streetJunctions `stop`): {(node, node): the OSM
    node the cars wait before, or True each way the edge is driven}."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    return {tuple(f["nodes"]): f["stop"] for f in truth.get("streetJunctions", {}).get("facts", [])
            if f.get("join") and f.get("stop")}


def read_osm(cells, xy, src=None):
    """OSM's highway ways touching the tiles `cells`, the tram ways' nodes {id: whether a way of a tunnel of its own
    has it}, and the tagged nodes of the highways (stop lines, crossings): (ways, tram_nodes, tagged {id: tags})."""
    import geo
    import graph_structures as gs
    import osm_local
    hw = osm_local.ways(lambda t: "highway" in t and t.get("area") != "yes", src=src)
    keep = []
    for w in hw:
        g = w["geometry"]
        x, y = xy([q["lat"] for q in g], [q["lon"] for q in g])
        e, n = geo.tile_index(x, y)
        if any((int(a), int(b)) in cells for a, b in zip(e, n)):
            if len(w["nodes"]) != len(g):
                continue
            keep.append((w["id"], list(zip(map(float, x), map(float, y))), w["nodes"], w["tags"]))
    tram = osm_local.ways(lambda t: t.get("railway") in ("tram", "light_rail"), src=src)
    tram_nodes = {n: False for w in tram for n in w["nodes"]}
    tram_nodes.update((n, True) for w in tram if gs.in_tunnel(w["tags"]) and gs.tunnel_kind(w["tags"]) == "tube" for n in w["nodes"])
    tagged = {n["id"]: n["tags"] for n in osm_local.nodes(
        lambda t: t.get("highway") in ("crossing", "traffic_signals", "stop", "give_way")
        or t.get("railway") in ("tram_crossing", "level_crossing", "crossing"), src=src)}
    return keep, tram_nodes, tagged


def build(osm_ways, tram_nodes, tagged, g, log=print, survey=None, junction_facts=None, junction_stops=None,
          structures=None, decks=(), tunnel_facts=None):
    """The two graphs and the crossings from OSM's ways [(id, pts m, node ids, tags)] and the track graph `g`; `survey`
    the survey's walking areas (read_survey), which give the streets their sidewalks (`on` 1 or 3, the edges' `side`);
    `structures` OSM's structures along the tracks (data/city.structures.json), `decks` survey_decks, `tunnel_facts`
    tunnel_facts(): the ways over a track's tunnel (OverTunnels, deck_stretches). `tram_nodes`: read_osm's, or a set of
    nodes none of which is in a tunnel."""
    t0 = time.time()
    roads, foot = [], []
    # (the survey's sidewalks along the streets: OSM's own footways beside them are those sidewalks, mapped apart)
    cand = [(wid, P, t) for wid, P, ids, t in osm_ways if survey_street(t)]
    own = [shapely.LineString(P) for _, P, _, t in osm_ways
           if walked(t) == 0 and t.get("footway") != "crossing" and not level(t)]
    found = survey_sidewalks([shapely.LineString(P) for _, P, _ in cand], survey or [], own)
    side_of = {}
    for li, (s_, sides) in found.items():
        wid, _, t = cand[li]
        st = side_tags(t)
        tagged_street = 1 in st
        sides = [v if (st[i] == 1 if tagged_street else st[i] != 0) else v * float("nan")
                 for i, v in enumerate(sides)]
        side_of[wid] = (s_, sides)
    for wid, P, ids, t in osm_ways:
        hw = t.get("highway")
        if hw in ROAD:    # (every road, whatever its access: a bus's, a private one; `car` and `psv` say who drives it)
            r = pl.road(t, P) or {}
            bike, cyc, contra = road_bike(t)
            roads.append((wid, P, ids, {"cls": CLASSES.index(hw), "oneway": oneway(t), "lanes": lanes(t, 1),
                                         "level": level(t), "car": int(bool(r.get("c"))), "psv": psv(t),
                                         "bike": bike, "cyc": cyc, "contra": contra}))
        on = walked(t)
        if on != 1 and wid in side_of and survey_street(t) and any(
                v == v for d in side_of[wid][1] for v in d.tolist()):
            on = 3    # (a street OSM tags no sidewalk on, walked on the survey's)
        if on is not None:
            cls = hw if hw in FOOT_CLASSES else "cycleway"
            walk, bike, seg = foot_bike(t, on, road_bike(t) if hw in ROAD else None)
            foot.append((wid, P, ids, {"cls": FOOT_CLASSES.index(cls), "on": on, "level": level(t), "walk": walk,
                                       "bike": bike, "seg": seg}))
    tracks = edge_lines(g)
    spans = tubes(structures) if structures else [[] for _ in tracks]
    rule = OverTunnels(spans, tunnel_facts, {n for n, v in tram_nodes.items() if v} if isinstance(tram_nodes, dict) else ())
    pr, pf = [], []
    xr = track_crossings(roads, tracks, tram_nodes, rule, pr)
    xf = track_crossings(foot, tracks, tram_nodes, rule, pf)
    (dr, br), (_, bf) = (deck_stretches(w, p, tracks, rule, decks) for w, p in ((roads, pr), (foot, pf)))
    over = [{"way": ways[wi][0], "on": on, "track": [ti, mm(m)], "xy": xy, "by": by}
            for on, ways, p, bs in (("road", roads, pr, br), ("foot", foot, pf, bf)) for (wi, xy, ti, m), by in zip(p, bs)]
    log(f"OSM: {len(roads)} road ways, {len(foot)} walked ways; over the track: {sum(map(len, xr.values()))} road "
        f"crossings, {sum(map(len, xf.values()))} footway crossings ({time.time() - t0:.0f} s)")
    log(f"over a track's tunnel: {len(pr)} places of roads, {len(pf)} of footways ({dict(Counter(q['by'] for q in over))}); "
        f"{len(dr)} road ways on a deck there")

    def splits(ways, xs, ds):
        out = {wi: [(q[0], q[1], q[2]) for q in v] for wi, v in xs.items()}
        for wi, v in ds.items():
            L = shapely.LineString(ways[wi][1]).length
            out.setdefault(wi, []).extend((*cut_at(ways[wi][1], m), 0) for r in v for m in r if 0 < m < L)
        return out
    R = Graph(roads, splits(roads, xr, dr))
    lifted(R, dr)
    on_road = {n for _, _, ids, _ in roads for n in ids if tagged.get(n, {}).get("highway") == "crossing"}
    Fg = Graph(foot, splits(foot, xf, {}), force=on_road)    # (none lifted: tile_network over_decks)
    for e in Fg.edges:
        e["side"] = edge_sides(e, side_of[e["way"]]) if e["on"] in (1, 3) and e["way"] in side_of else None
    # (the crossings: one record each, its places on the graphs it lies on)
    crossings = []
    at_node = {}

    def node_at(G, xy, nid):
        key = nid or ("x", round(xy[0], 3), round(xy[1], 3))
        return G.node_of.get(key)

    for G, xs, kind, gk in ((R, xr, "level", "road"), (Fg, xf, "tram", "foot")):
        for wi, v in xs.items():
            for where, xy, nid, ti, m in v:
                k = node_at(G, xy, nid)
                key = (nid or (round(xy[0], 1), round(xy[1], 1)), ti)
                rec = at_node.get(key)
                if rec is None:
                    tags = tagged.get(nid, {}) if nid else {}
                    rec = at_node[key] = {"id": nid, "xy": xy, "kind": kind, "control": control(tags),
                                          "track": [ti, mm(m)]}
                    crossings.append(rec)
                rec[gk] = k
    # (a road whose node lies on a track it does not cross there: a side street meeting the tram's street, `touch`)
    tree = shapely.STRtree(tracks)
    near = defaultdict(list)    # track edge: the crossings' points on it
    for c in crossings:
        near[c["track"][0]].append(c["xy"])
    ends = [i for i, n in enumerate(R.nodes) if n["id"]]
    lvl = defaultdict(int)
    for e in R.edges:
        if e["level"]:
            lvl[e["a"]] += 1
            lvl[e["b"]] += 1
    heads = defaultdict(list)    # node: the ways out of it along its edges (the first 3 m)
    ways_at = defaultdict(set)   # node: OSM's ways there
    deck_tree, touched = shapely.STRtree(decks) if len(decks) else None, Counter()
    for e in R.edges:
        ways_at[e["a"]].add(e["way"])
        ways_at[e["b"]].add(e["way"])
        P = e["pts"]
        heads[e["a"]].append((point_at(e, min(3.0, e["length"])), P[0]))
        heads[e["b"]].append((point_at(e, max(0.0, e["length"] - 3.0)), P[-1]))
    pts = shapely.points([R.nodes[i]["xy"] for i in ends])
    for k, ti in zip(*tree.query(pts, predicate="dwithin", distance=TOUCH)):
        i, ti = ends[int(k)], int(ti)
        xy = R.nodes[i]["xy"]
        T, here = tracks[ti], sorted(ways_at[i])
        m = T.project(shapely.Point(xy))
        if (lvl[i] and not rule.meets(here, xy, ti, m, R.nodes[i]["id"])) or any(math.dist(q, xy) < SNAP for q in near[ti]):
            continue    # (a bridge's or a tunnel's end; a crossing of that track at the node or beside it)
        p0, p1 = T.interpolate(max(0.0, m - 0.5)), T.interpolate(min(T.length, m + 0.5))
        tx, ty = p1.x - p0.x, p1.y - p0.y
        if not any(abs((q[0] - o[0]) * tx + (q[1] - o[1]) * ty) < ALONG * math.hypot(q[0] - o[0], q[1] - o[1])
                   * math.hypot(tx, ty) for q, o in heads[i]):
            continue    # (every way out of it runs along the track: a bus on the tram's track, the street beside it)
        if rule.over(here, xy, ti, m, R.nodes[i]["id"]):
            # (its edges stay on the ground, a deck there or not: none of the city's ends on one; the log says)
            if any(o["track"][0] == ti and o["on"] == "road" and math.dist(o["xy"], xy) < SNAP for o in over):
                continue    # (a way across it there says it already)
            by = "fact" if rule.said(here, xy) else "deck" if deck_near(deck_tree, shapely.Point(xy)) else "ground"
            over.append({"way": here[0], "on": "road", "track": [ti, mm(m)], "xy": xy, "by": by, "touch": 1})
            touched[by] += 1
            continue
        near[ti].append(xy)
        crossings.append({"id": R.nodes[i]["id"], "xy": xy, "kind": "level", "touch": 1,
                          "control": control(tagged.get(R.nodes[i]["id"], {})),
                          "track": [ti, mm(tracks[ti].project(shapely.Point(xy)))], "road": i})
    log(f"streets ending over a track's tunnel: {sum(touched.values())} ({dict(touched)})")
    for w, passes, at in rule.unused():
        log(f"WARNING: the tunnelRoads fact on way {w} (\"{passes}\" at {at[0]:g}, {at[1]:g}) meets no track within {FACT_AT:g} m")
    # (a footway over a road at OSM's crossing node: on the road graph a place on its edge, on the footway graph the node)
    road_nodes = defaultdict(list)    # OSM node: [(edge, m)]
    for ei, e in enumerate(R.edges):
        _, P, ids, _ = R.ways[e["wi"]]
        for nid in ids:
            if nid in tagged and tagged[nid].get("highway") in ("crossing", "traffic_signals", "stop", "give_way"):
                road_nodes[nid].append(ei)
    places, seen = defaultdict(list), set()
    for nid, eis in road_nodes.items():
        t = tagged[nid]
        for ei in sorted(set(eis)):
            e = R.edges[ei]
            _, P, ids, _ = R.ways[e["wi"]]
            xy = P[ids.index(nid)]
            m = along(e, xy)
            if math.hypot(xy[0] - point_at(e, m)[0], xy[1] - point_at(e, m)[1]) > 0.05:
                continue    # (the way's node on another of its edges)
            hw = t.get("highway")
            if hw == "crossing":
                places[ei].append((m, "zebra" if control(t) in ("zebra", "signals") else "crossing", nid, None))
                fk = Fg.node_of.get(nid)
                if fk is not None and nid not in seen:
                    seen.add(nid)
                    crossings.append({"id": nid, "xy": xy, "kind": "road", "control": control(t), "road": [ei, mm(m)],
                                      "foot": fk})
            else:
                dd = direction(t, e, R.ways[e["wi"]], nid)
                places[ei].append((m, STOP_TAGS[hw], nid, dd))
    # (a stop line or crossing mapped inside an edge, not at its ends: a car may stop there, so its ends are two junctions)
    held = {ei for ei, v in places.items() for m, *_ in v if 0.5 < m < R.edges[ei]["length"] - 0.5}
    groups, of = junctions(R, held=held, facts=junction_facts)
    app = approaches(R, groups, of, crossing_ways(osm_ways, R, places), junction_stops)
    log(f"graphs: roads {len(R.nodes)} nodes, {len(R.edges)} edges, {len(groups)} junctions, {len(app)} approaches; "
        f"footways {len(Fg.nodes)} nodes, {len(Fg.edges)} edges; crossings {len(crossings)} "
        f"({time.time() - t0:.0f} s)")
    return {"roads": R, "foot": Fg, "crossings": crossings, "junctions": groups, "of": of, "approaches": app,
            "places": places, "held": held, "over": over}


def point_at(e, m):
    P = e["pts"]
    acc = 0.0
    for i in range(len(P) - 1):
        L = math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1])
        if acc + L >= m or i == len(P) - 2:
            t = 0.0 if L < 1e-9 else max(0.0, min(1.0, (m - acc) / L))
            return (P[i][0] + (P[i + 1][0] - P[i][0]) * t, P[i][1] + (P[i + 1][1] - P[i][1]) * t)
        acc += L
    return P[-1]


def direction(tags, e, way, nid):
    """A stop line's direction along edge `e`: 1 the way from its a, -1 back, 0 both or not tagged (OSM's `direction`
    or `traffic_signals:direction` forward/backward is along its way)."""
    d = tags.get("traffic_signals:direction") or tags.get("direction")
    if d not in ("forward", "backward"):
        return 0
    _, P, ids, _ = way
    k = ids.index(nid)
    # (the way's own direction against the edge's at the node)
    j = k + 1 if k + 1 < len(P) else k - 1
    wx, wy = (P[j][0] - P[k][0], P[j][1] - P[k][1]) if j > k else (P[k][0] - P[j][0], P[k][1] - P[j][1])
    m = along(e, P[k])
    a, b = point_at(e, max(0.0, m - 0.5)), point_at(e, min(e["length"], m + 0.5))
    same = (b[0] - a[0]) * wx + (b[1] - a[1]) * wy >= 0
    s = 1 if d == "forward" else -1
    return s if same else -s


def flat(pts):
    """Points as flat mm, each after the first as the difference from the one before (tools/track_graph.py)."""
    out, px, py = [], 0, 0
    for i, (x, y) in enumerate(pts):
        X, Y = mm(x), mm(y)
        out += [X, Y] if i == 0 else [X - px, Y - py]
        px, py = X, Y
    return out


def columns(G, keys):
    nodes = {"id": [n["id"] for n in G.nodes], "xy": [v for n in G.nodes for v in (mm(n["xy"][0]), mm(n["xy"][1]))],
             "n": [n["n"] for n in G.nodes]}
    edges = {"a": [e["a"] for e in G.edges], "b": [e["b"] for e in G.edges], "way": [e["way"] for e in G.edges],
             "length": [mm(e["length"]) for e in G.edges], "xy": [flat(e["pts"]) for e in G.edges]}
    for k in keys:
        edges[k] = [e[k] for e in G.edges]
    return nodes, edges


def crc(*parts):
    return f"{zlib.crc32(json.dumps(parts, separators=(',', ':')).encode()) & 0xffffffff:08x}"


def write(res, g, roads_out=ROADS_OUT, foot_out=FOOT_OUT):
    R, Fg = res["roads"], res["foot"]
    rn, re_ = columns(R, ("cls", "oneway", "lanes", "level", "car", "psv", "bike", "cyc", "contra"))
    fn, fe = columns(Fg, ("cls", "on", "level", "walk", "bike", "seg", "side"))
    xs = [{k: (([mm(v[0]), mm(v[1])] if k == "xy" else v)) for k, v in c.items()} for c in res["crossings"]]
    app = [{**a, "stop": mm(a["stop"])} for a in res["approaches"]]
    jn = res["junctions"]
    ov = [{**c, "xy": [mm(v) for v in c["xy"]]} for c in res["over"]]
    fb = crc(fn, fe)
    rb = crc(rn, re_, xs, jn, app, fb, ov)
    prov = sources.stamp("street_graph.py", {
        "edges": sources.single("streets", "osm", len(R.edges), "edges"),
        "crossings": sources.single("crossings", "osm", len(xs), "crossings")})
    out = {"format": FORMAT, "build": rb, "graph": g["build"], "footways": fb, "classes": list(CLASSES),
           "nodes": rn, "edges": re_, "junctions": jn, "approaches": app, "crossings": xs, "over": ov,
           "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(roads_out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    nz = sum(1 for e in Fg.edges if e.get("side"))
    fprov = sources.stamp("street_graph.py", {"edges": sources.entry("streets", [nz, 0, len(Fg.edges) - nz], "edges")})
    fout = {"format": FORMAT, "build": fb, "graph": g["build"], "roads": rb, "classes": list(FOOT_CLASSES),
            "nodes": fn, "edges": fe, "provenance": fprov, "attribution": sources.attribution(fprov)}
    with replacing(foot_out, "w", encoding="utf-8") as fh:
        json.dump(fout, fh, ensure_ascii=False, separators=(",", ":"))
    return out, fout


# ---------------------------------------------------------------- the numbers per line
def stats(res, g, routes, cells_of, log=print):
    """Per line (its route's track edges, its tiles) and for the city: the graphs' numbers, the crossings on its
    track, the footway graph's pieces."""
    import geo
    R, Fg = res["roads"], res["foot"]
    rows = []
    lines = sorted({str(r.get("route")) for r in routes}, key=lambda v: (len(v), v))
    edges_of = defaultdict(set)
    for r in routes:
        for e, *_ in r.get("edges", ()):
            edges_of[str(r.get("route"))].add(int(e))

    def tile_of(xy):
        e, n = geo.tile_index([xy[0]], [xy[1]])
        return int(e[0]), int(n[0])
    rtile = [tile_of(n["xy"]) for n in R.nodes]
    ftile = [tile_of(n["xy"]) for n in Fg.nodes]
    pieces = Fg.pieces()
    piece_of = {}
    for k, v in enumerate(pieces):
        for i in v:
            piece_of[i] = k
    for ln in ["all"] + lines:
        cells = cells_of(ln)
        rn = [i for i, t in enumerate(rtile) if t in cells]
        rs = set(rn)
        deg = Counter(R.nodes[i]["n"] for i in rn)
        js = {res["of"][i] for i in rn if res["of"][i] >= 0}
        multi = sum(1 for j in js if len(res["junctions"][j]) > 1)
        app = [a for a in res["approaches"] if R.edges[a["edge"]]["a"] in rs or R.edges[a["edge"]]["b"] in rs]
        src = Counter(a["src"] for a in app)
        te = edges_of.get(ln) if ln != "all" else None
        xs = [c for c in res["crossings"] if c.get("track") and (te is None or c["track"][0] in te)]
        ck = Counter(c["kind"] for c in xs)
        cid = sum(1 for c in xs if c["id"])
        fe = [i for i, e in enumerate(Fg.edges) if ftile[e["a"]] in cells]
        L = sum(Fg.edges[i]["length"] for i in fe)
        byp = Counter()
        for i in fe:
            byp[piece_of[i]] += Fg.edges[i]["length"]
        top = max(byp.values()) if byp else 0
        rows.append({"line": ln, "tiles": len(cells), "road nodes": len(rn), "pass": deg.get(2, 0),
                     "junction nodes": sum(v for k, v in deg.items() if k >= 3), "junctions": len(js),
                     "of 2+ nodes": multi, "approaches": len(app), "stop osm": src.get("osm", 0),
                     "stop zebra": src.get("zebra", 0), "stop edge": src.get("edge", 0),
                     "level": ck.get("level", 0), "tram": ck.get("tram", 0), "with OSM node": cid,
                     "foot km": round(L / 1000, 1),
                     "survey's sidewalks km": round(sum(sum(1 for v in d if v) for i in fe for d in (
                         Fg.edges[i].get("side") or ())) * SIDE_STEP / 1000, 1),
                     "streets walked on them km": round(sum(Fg.edges[i]["length"] for i in fe
                                                            if Fg.edges[i]["on"] == 3) / 1000, 1),
                     "foot pieces": len(byp),
                     "largest": round(top / L, 3) if L else 0})
    return rows


def bike_stats(res):
    """The bicycles' network city-wide: km per kind, and the pieces the edges a bike has a way of its own on fall into
    without the plain roads (a cycleway, a footway or path open to bikes, a street with a cycle lane, shared bus lane,
    shared lane's marks or open against its one way), joined where they share a node (OSM's ID, else the place)."""
    R, Fg = res["roads"], res["foot"]
    km = Counter()
    for e in R.edges:
        L = e["length"] / 1000
        if not e["bike"]:
            km["roads closed to bikes"] += L
        for k in e["cyc"]:
            if k:
                km[f"street: {CYC_KINDS[k]} (each way)"] += L
        if e["contra"]:
            km["street: one-way, bikes both ways"] += L
    for e in Fg.edges:
        L = e["length"] / 1000
        cls = FOOT_CLASSES[e["cls"]]
        if e["on"] == 1 and e["bike"]:
            km["sidewalk open to bikes"] += L
        if e["on"]:
            continue
        if cls == "cycleway":
            km["cycleway" + (", walkers too" if e["walk"] else "")] += L
        elif e["bike"] == 2:
            km[f"{cls} designated for bikes" + (", segregated" if e["seg"] == 1 else "")] += L
        elif e["bike"] == 1:
            km[f"{cls} open to bikes"] += L
    up = {}

    def find(k):
        up.setdefault(k, k)
        while up[k] != k:
            up[k] = up[up[k]]
            k = up[k]
        return k

    def key(n):
        return n["id"] or ("x", round(n["xy"][0], 1), round(n["xy"][1], 1))
    def pieces(foot_ok, road_ok):
        up.clear()
        used = []
        for G, ok in ((Fg, foot_ok), (R, road_ok)):
            for e in G.edges:
                if ok(e):
                    a, b = find(key(G.nodes[e["a"]])), find(key(G.nodes[e["b"]]))
                    up[a] = b
                    used.append((G, e))
        by = Counter()
        for G, e in used:
            by[find(key(G.nodes[e["a"]]))] += e["length"] / 1000
        total = sum(by.values())
        sizes = sorted(by.values(), reverse=True)
        return {"km": round(total, 1), "pieces": len(sizes), "the largest km": round(sizes[0], 1) if sizes else 0,
                "the largest's share": round(sizes[0] / total, 3) if total else 0,
                "pieces of 1 km or more": sum(1 for v in sizes if v >= 1),
                "pieces under 200 m": sum(1 for v in sizes if v < 0.2), "the ten largest km": [round(v, 1) for v in sizes[:10]]}
    # (any way a bike has of its own; and the ways made for bikes alone: cycleways, ways designated for them, a street's
    # painted lane, track, shared bus lane or contraflow lane, not a shared lane's marks)
    every = pieces(lambda e: e["on"] == 0 and e["bike"], lambda e: e["bike"] and (any(e["cyc"]) or e["contra"]))
    made = pieces(lambda e: e["on"] == 0 and e["bike"] == 2, lambda e: e["bike"] and any(k in (1, 2, 3, 5, 6) for k in e["cyc"]))
    return {k: round(v, 1) for k, v in sorted(km.items())}, {"open to bikes": every, "made for bikes": made}


def table(rows):
    keys = list(rows[0])
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for r in rows:
        out.append("| " + " | ".join(f"{r[k]:,}" if isinstance(r[k], int) else str(r[k]) for k in keys) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stats", action="store_true", help="the numbers per line and for the city; writes nothing")
    ap.add_argument("--json", help="the numbers also as JSON here")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import city_tiles
    import geo
    t0 = time.time()
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    lines = city_tiles.edges(g)
    cells = set(city_tiles.tiles(lines))
    osm_ways, tram_nodes, tagged = read_osm(cells, geo.Frame().xy)
    print(f"OSM read: {len(osm_ways)} highway ways in the city's {len(cells)} tiles ({time.time() - t0:.0f} s)")
    survey = read_survey()
    print(f"survey: {len(survey)} sidewalk and cycle areas ({time.time() - t0:.0f} s)")
    structures = json.load(open(os.path.join(ROOT, "data", "city.structures.json"), encoding="utf-8"))
    if structures["graph"] != g["build"]:
        sys.exit(f"data/city.structures.json is of graph {structures['graph']}, data/city.graph.json is {g['build']}: "
                 "tools/graph_structures.py first")
    res = build(osm_ways, tram_nodes, tagged, g, survey=survey, junction_facts=junction_facts(),
                junction_stops=junction_stops(), structures=structures, decks=survey_decks(), tunnel_facts=tunnel_facts())
    if a.stats:
        routes = json.load(open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8"))["routes"]

        def cells_of(ln):
            if ln == "all":
                return cells
            es = {int(e) for r in routes if str(r.get("route")) == ln for e, *_ in r.get("edges", ())}
            return set(city_tiles.tiles([lines[e] for e in es]))
        rows = [r for r in stats(res, g, routes, cells_of) if r["line"] in ("all", "9", "17", "22", "23", "37")]
        print(table(rows))
        km, pieces = bike_stats(res)
        print("bicycles, km:", json.dumps(km, ensure_ascii=False, indent=1))
        print("bicycles, the pieces without the plain roads:", json.dumps(pieces, ensure_ascii=False))
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump({"lines": rows, "bike km": km, "bike pieces": pieces}, f, indent=1, ensure_ascii=False)
        return 0
    out, fout = write(res, g)
    print(f"wrote data/city.roads.json ({os.path.getsize(ROADS_OUT) / 1e6:.1f} MB, build {out['build']}) and "
          f"data/city.footways.json ({os.path.getsize(FOOT_OUT) / 1e6:.1f} MB, build {fout['build']}) "
          f"({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
