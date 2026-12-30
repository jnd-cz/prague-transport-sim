# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the overhead line's supports stand, by the game's rule, in the build (#14): its poles and wall rosettes as the
feature layer's records (tools/features.py), which src/catenary.js draws.

    python -P -E tools/catenary.py 17          # the line's supports: counts, and the first few

The rule (it was src/catenary.js's, run at each page load; docs/knowledge.md, "Catenary poles"): a span every 12, 18
or 25 m by the curve's radius (25 on the straight since #277, the surveyed spans' median; it was 32); on each side the anchor is the first place beyond the tracks and the carriageway (a
pole 0.45 m past it), a facade there or just behind the sidewalk (a wall rosette), a retaining wall's foot, or a bridge's
parapet at 8.4 m. A far anchor across a wide street with a close one on the other side gives way to a bracket arm from
the close pole; a single anchor over 9 m out carries nothing. The arithmetic is the page's, in the same order
(tools/route.py Route), so that a support stands where the page stood it.

Each record: `kind` `catenary_pole` or `wall_rosette`, `x`, `y`, `mount` (`ground`, `wall`), `source` `rule:placement`,
and the span it carries: `span` (its route position, m), `side` (+1 left of the line's direction, -1 right) and `lat`
(m off the route). Its `id` is the kind and its place to 0.1 m in S-JTSK: the rule has no source identity. A support
that carries further spans (two spans anchored at one place, as line 9's route over the city graph has at three) is one
record, the others in `also` [[span, side, lat], ...].

The city's (#973, `city_records`): the same rule along every track of the graph, not a line's route. The edges are
joined into runs through the nodes (`runs`: on into the edge that turns least, no more than TURN degrees), the longest
edges first, and each run is a route of its own. A station beside one that a run before it carries with a support on
both sides (within BESIDE m across its heading and ALONG m along it: the other track of a pair, the first metres of a
turnout's leg) hangs from that one's span and gets none; beside one with an arm over its own track alone it has its own
(#1174). So does a station beside one of its own run's more than PASS m along it (a run up one track and back down the
other round a loop). Such a station still keeps a surveyed pole standing alone within a bracket arm of it: the pole
holds this track by its arm as it holds the one beside (`supports`, `keep`). A rule's support within FOLD m of another of its kind is that one (`fold`). A record names its `edge` and the `span` along it (m from the edge's start), its
`side` by the edge's direction, and `also` holds [[edge, span, side, lat], ...]. No wall rosettes on retaining walls:
the city has no walls yet.

**From the survey** (#277, `survey_points`, `Survey`, `Rule.supports(survey=...)`): where a source has the overhead
line's supports, the spans hang from them (docs/knowledge.md, "Catenary poles"; the decision
docs/decisions/2026-12-05-catenary-supports.md). Such a record's `id` is the kind and its source's id (`ti:` the map
service's object, `dtmp:` the archive's, `placed:` the maintainer's), `source` its source (tools/sources.py: `dtm-ti-wms`,
`dtmpoints`, `truth`), and `label` DPP's pole
number, `NB n` or `ÚD n` where the service gives one.

**Set right first** (#1234, tools/support_fit.py, the city's): the surveyed supports on a bridge stand on their row along
its deck, and the two feet of a gate over the tracks (Barrandov's arches, the portals below Krejcárek) square to them.

**Air nodes** (#1174, the city's only: `Rule.air_nodes`): on a bridge the poles may stand farther apart than a span, and
the spans between them hang from nodes in the air, each held by a wire from the pole or node before it to the one after
it (the maintainer's drawing, 2026-12-10). A gap between two surveyed stations on one bridge over NODE_SPAN intervals
gets up to NODE_MAX such stations; a record `kind` `catenary_node`, `mount` `air`, `source` `rule:node`, its `ties`
[[x, y], [x, y]] the two points that wire runs to (src/tileOverhead.js draws it).
"""
import bisect
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves it out)
from geo import ORIGIN, ROOT  # noqa: E402
from route import Route  # noqa: E402

BRIDGE_LAT = 8.4  # m: on a bridge the pole stands on the parapet (where the deck's edge is not known: `deck_edge`)
EDGE_IN = 0.3  # m: on a bridge the rule's pole stands this far inside the deck's edge, on its parapet (#1174)
LAMP_KODS = (606560, 606570)  # the archive's lamp posts, plain and decorative (tools/features.py KINDS)
ON_LAMP = ("on the surveyed lamp post", "confirmed as marked (dtmpoints:lamp)")  # tractionPoles `how`: the place is the archive's lamp's
NONE_NEAR = 6.0  # m: the rule stands no span whose pole comes this near a place known to have none (tractionPoles `none`, #1234)
ASKEW = 20.0     # m along the track: a surveyed pole this near across holds the span where the rule's would stand at such a place
LAMP_REACH = 12.0  # m from a bridge's track: a lamp post there carries the wire (the maintainer, 2026-12-02, #277)
LAMP_CLEAR = 20.0  # m: a lamp post with a support a source has this near is not one: the bridge's own poles carry it
TURN = 30.0  # degrees: a run of the city's edges goes on through a node into the edge that turns least, no more than this
BESIDE, ALONG = 6.5, 16.0  # m across and along a station's heading: one a run before it carries there carries this one too
PASS = 64.0  # m along a run: its own station beside one this far back or on is of another pass over the place (`free`)
TRACK_CLEAR = 2.3  # m from a track centre line: not a place for a pole
FACADE_REACH = 5.5  # m past the kerb a facade carries the span on a rosette (at most 16 m off the route)
SURVEY_LAT = 22.0  # m off the route: a surveyed support this near carries the run's spans (as far as the rule looks)
CORRIDOR = 5.0     # m: tracks beside the route with no more than this between them are its corridor; a surveyed support
                   # SURVEY_LAT past the corridor's outer track carries the run's spans too (`corridor`, #1332)
CORRIDOR_MAX = 14.0  # m from the route: the corridor looked for no further
CENTRE_R, CENTRE_PAST = 60.0, 6.0  # m: on a curve under CENTRE_R, a surveyed support on its inner side within CENTRE_PAST
                                   # m of the radius is a loop's centre pole: it carries the run's spans, as the
                                   # radial spans of a terminus' loop hang from it (Sídliště Ďáblice's 137 46, 28 m from
                                   # the loop's outer track, #1332)
CENTRE_ALONG = 4.0  # m along the track from a station's normal: a centre pole this near it holds that station's span
INSULATOR = "ÚD"   # DPP's label of a section insulator's pole: a station of its own where another would leave it out (#1545)
SURVEY_PAIR = 12.0  # m along: surveyed supports this close on the two sides hang one span (a cross-span's ends,
                   # often staggered: of the surveyed supports alone on their side, 21 % had one across within 12 m and
                   # 52 % none within 60 m, 2026-12-05, #277)
ARM = 9.0  # m off the route: a pole alone carries a bracket arm this far out (src/catenary.js draws none further)
SURVEY_CLEAR = 1.0  # m off the route: a surveyed support nearer is not of it (a centre pole between two tracks stands 1-2.3 m
                    # from each: 247 of line 17's surveyed supports, 26 NB among them, were left out at TRACK_CLEAR, #277)
SPARE_LAT = 8.0  # m off the route: an archive pole (606010) this near stands where the rule finds no place (`spare_at`)
POLE_KOD = 606010  # the archive's pole (tools/features.py DTMP)
SURVEY_GAP = 1.9  # intervals: a gap between surveyed spans longer than this gets the rule's, spaced evenly across it. At 1.5
                  # the rule stood poles in gaps of 37.5-47.5 m that have none: IPR's photo shows no support in 32 of 34 such
                  # gaps sampled over the city, a wire 2 m from the rule's in one, 9 m from it in one (#1487, 2026-12)
SURVEY_GAP_CURVE = 1.5  # intervals: the same on a curve (an interval under the straight's): the sample had none there, and
                        # the wire between two poles 23 m apart on a curve of 40 m would hang 1.6 m off the track's middle.
                        # Between two walls too: every gap sampled had poles. Where one end is a wall the photo shows the
                        # cross wire, not the rosette: none in 31 of the 49 such gaps, one in 5, 13 in shade or under crowns
STRAIGHT = 25  # m: the interval on the straight (`interval`)
OTHER_ALONE = 20.0  # m: another owner's overhead line pole with a DPP pole this near is a lamp or DPP's own (`alone`)
FOLD = 1.0  # m: a rule's support this near another of its kind is that one (`fold`)
FOLD_FAR = 3.0  # m: so is one this near, its spans measured again from the one kept (`fold`, #1234)
ARM_PAST = 0.8  # m: a bracket arm reaches past its track (src/catenary.js, src/tileOverhead.js)
CROSS_NEAR = 1.0  # m along a track: a span crossing it this near one of its own is that one (`cross`)
OUTER = 6.0  # m: a track this near a pole on its side away from the pole's own track takes an arm from it (`outer`)
SAME_TRACK = 1.0  # m: two edges' points this near are one track (a switch's two edges run together past its node)
FAN = 45.0  # degrees: a support's arms leaving this near one of its lines are that one (`one_arm`; at 30, a V of two
            # arms 35-40 degrees apart stayed on surveyed poles; 60 reaches into junctions' wires, #1234)
TROLLEYBUS_SERIES = 600  # DPP's pole numbers from 600 are the trolleybus's (6xx-8xx: 832 of 834 along its routes;
                         # the tram's 0xx-2xx: 6,572 of 6,609 of the archive's poles, 2026-12-05, #277)
NODE_SPAN = 1.2  # intervals: on a bridge, a gap between two stations of surveyed poles longer than this is hung from air
                 # nodes, spaced evenly, no span longer than this (the maintainer's drawing, 2026-12-10, #1174)
NODE_MAX = 2     # air nodes in one gap at most (the drawing has one or two): a longer gap gets the rule's poles
NODE_IN = 1 / 3  # an air node stands this far from its outer track to the line between its poles (the drawing)
NODE_OUT = 1.0   # m past its outer track at least
# on a street, across from a surveyed support: an air node between the poles before and after on its side, not a pole of the
# rule's between them (the maintainer, 2026-12-24, #1234). Read on two flights at 40 such places: no pole of the wire's at
# any mark, the node seen at 6 and likely at 7; the wires could not be read at most of the others
NODE_ROW = 45.0  # m: the two poles that hold it stand no farther apart (60 m apart, it hung 15-30 m from our mark at 3 places)
NODE_MID = 8.0   # m: it hangs midway between them, one no more than this farther along from it than the other
NODE_NEAR = 7.0  # m: a surveyed support this near along on its side is the span's own, askew: no node beside it
NODE_LEVEL = 4.0  # m: the two poles stand on one row, their distances from the track no more than this apart
NODE_TURN = 8.0  # degrees: the track turns no more than this from 12 m before it to 12 m after
NODE_POST = (4.0, 12.0)  # m along and past our mark: an archive's lamp post or pole this near may carry the span itself
GATE_GAP = 60.0  # m: nothing of the rule's stands between a gate (tools/support_fit.py) and the next support this near: on
                 # Barrandov's line the arches stand 20-49 m apart, and the rule stood a pair of poles or air nodes half
                 # way between them, 57 times, where the photos and the orthophoto show none (#1234)
ARM_ON = 80.0    # m: between two surveyed one-sided arms on one side, each this near, the rule's support is an arm too (it
                 # stood a pair of poles with a span there, 38 times over 15 edges, #1234)


def _round(v):
    """JavaScript's Math.round (halves up), not Python's (halves to even)."""
    return math.floor(v + 0.5)


def _f32(v):
    return struct.unpack('f', struct.pack('f', v))[0]


def densify(line, max_len=4.0):
    """src/worldMesh.js densify: a point at least every max_len m."""
    out = [tuple(line[0][:2])]
    for a, b in zip(line, line[1:]):
        n = math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / max_len)
        for k in range(1, n + 1):
            out.append((a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n))
    return out


class Segments:
    """src/worldMesh.js SegmentIndex: segments in cells, the distance to the nearest one's edge within the cells around."""

    def __init__(self, cell=10):
        self.cell, self.map = cell, {}

    def add(self, a, b, w=0.0):
        c, hw = self.cell, w / 2
        seg = (a[0], a[1], b[0], b[1], hw)
        for i in range(math.floor((min(a[0], b[0]) - hw) / c), math.floor((max(a[0], b[0]) + hw) / c) + 1):
            for j in range(math.floor((min(a[1], b[1]) - hw) / c), math.floor((max(a[1], b[1]) + hw) / c) + 1):
                self.map.setdefault((i, j), []).append(seg)

    def add_line(self, line, w=0.0):
        for a, b in zip(line, line[1:]):
            self.add(a, b, w)

    def dist(self, x, y):
        c = self.cell
        ci, cj = math.floor(x / c), math.floor(y / c)
        best = math.inf
        for i in (ci - 1, ci, ci + 1):
            for j in (cj - 1, cj, cj + 1):
                for ax, ay, bx, by, hw in self.map.get((i, j), ()):
                    dx, dy = bx - ax, by - ay
                    l2 = dx * dx + dy * dy or 1e-9
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
                    best = min(best, math.hypot(ax + dx * t - x, ay + dy * t - y) - hw)
        return best


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < ((xj - xi) * (y - yi)) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class Footprints:
    """src/worldMesh.js FootprintIndex: whether a point lies inside one of the rings."""

    def __init__(self, rings, cell=25):
        self.cell, self.map = cell, {}
        for ring in rings:
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            e = (ring, min(xs), min(ys), max(xs), max(ys))
            for i in range(math.floor(e[1] / cell), math.floor(e[3] / cell) + 1):
                for j in range(math.floor(e[2] / cell), math.floor(e[4] / cell) + 1):
                    self.map.setdefault((i, j), []).append(e)

    def inside(self, x, y):
        for ring, x0, y0, x1, y1 in self.map.get((math.floor(x / self.cell), math.floor(y / self.cell)), ()):
            if x0 <= x <= x1 and y0 <= y <= y1 and _in_ring(x, y, ring):
                return True
        return False


def widen_tram_streets(roads, tracks):
    """src/streets.js widenTramStreets: the width of each road the tracks run down, as the page widens it (a copy)."""
    idx = Segments(10)
    for t in tracks:
        idx.add_line(t['p'])
    out = []
    for r in roads:
        w = r['w']
        if not r.get('f') and r['w'] >= 5 and len(r['p']) >= 2:
            pts = densify(r['p'], 5)
            n = near = both = 0
            for i, (x, y) in enumerate(pts):
                n += 1
                if idx.dist(x, y) < 2.6:
                    near += 1
                a, c = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
                hx, hy = c[0] - a[0], c[1] - a[1]
                hl = math.hypot(hx, hy) or 1
                ox, oy = (-hy / hl) * 1.6, (hx / hl) * 1.6
                if idx.dist(x + ox, y + oy) < 0.8 and idx.dist(x - ox, y - oy) < 0.8:
                    both += 1
            if near / n >= 0.6:
                w += 3.2 * (2 if both / n > 0.3 else 1)
        out.append(w)
    return out


def one_gate(meta, others):
    """Whether a surveyed support and those of a station (`others`, their anchors) may hang one span: a gate's foot only with
    its other, a pole only with poles (at Barrandov straight masts stand 3 and 9 m from an arch, #1234)."""
    return all((meta.get("gate") is None) == (a[4].get("gate") is None)
               and (meta.get("gate") is None or math.dist(meta["across"], a[2:4]) < 0.05) for a in others)


class Rule:
    """The supports' rule over a line's data: data/lineN.json (path, pathExt, tracks, roads, buildings, spans,
    curvature) and data/lineN.geo.json's walls."""

    def __init__(self, line, walls=(), place=None):
        self.route = Route(line['path'], line.get('pathExt'))
        cv = line['curvature']
        self.curv, self.unit = cv['path'], cv['unit']
        n = math.ceil(self.route.length / 5) + 1
        self.radii = [_f32(self._radius(i * 5)) for i in range(n)]
        self.bridges = line.get('spans') or []
        if place is not None:  # (a run of the city's: the tracks, streets, houses and walls are the city's, read once)
            self.tracks, self.roads, self.houses, self.walls = place.tracks, place.roads, place.houses, place.walls
            self.decks = getattr(place, 'decks', None)
            return
        self.decks = None
        self.tracks = Segments(10)
        for t in line['tracks']:
            self.tracks.add_line(t.get('smooth') or densify(t['p'], 1.5))
        self.roads = Segments(12)
        for r, w in zip(line['roads'], widen_tram_streets(line['roads'], line['tracks'])):
            if not r.get('f') and not r.get('b'):
                self.roads.add_line(r['p'], w - 0.6)
        self.houses = Footprints([b['p'] for b in line.get('buildings', [])])
        self.walls = Segments(10)
        for w in walls:
            self.walls.add_line(w['p'], 0.8)

    def _radius(self, s):
        k = self.curv[max(0, min(len(self.curv) - 1, _round(s)))]
        return 1 / (k * self.unit) if k else 1e6

    def radius_at(self, s):
        return self.radii[max(0, min(len(self.radii) - 1, _round(s / 5)))]

    def on_bridge(self, s):
        return any(s > a - 4 and s < b + 4 for a, b in self.bridges)

    def offset(self, s, lateral):
        """src/route.js offset: the point lateral m to the left (+) of the route at s."""
        x, y, _, _ = self.route.at(s)
        hx, hy = self.route.heading(s, 3)
        return x - hy * lateral, y + hx * lateral

    def track_dist(self, x, y):
        return self.tracks.dist(x, y)

    def deck_edge(self, s, side):
        """On a bridge, the rule's pole's lat on one side (+1 left, -1 right) of route position s: EDGE_IN m inside the
        deck's edge, walking out from the track over the deck (the survey's areas of level 1 and more, `decks`); None
        where the deck is not known there or reaches past 16 m (BRIDGE_LAT then). On #1174's eight river bridges the
        rule stood its poles 8.4 m from one track, wherever the parapet was: on Mánesův most 1.6 m past it, over the
        river."""
        if self.decks is None:
            return None
        on, lat = False, TRACK_CLEAR
        while lat <= 16.0:
            x, y = self.offset(s, side * lat)
            inside = self.decks.inside(x, y)
            if on and not inside:
                return round(max(TRACK_CLEAR, lat - 0.2 - EDGE_IN), 2)
            on = on or inside
            lat += 0.2
        return None

    def anchor(self, s, side):
        """(wall, lat, x, y) on one side (+1 left, -1 right) of route position s, or None."""
        def at(lat, wall=False):
            x, y = self.offset(s, side * lat)
            return wall, lat, x, y
        if self.on_bridge(s):
            lat = self.deck_edge(s, side)
            return at(BRIDGE_LAT if lat is None else lat)
        lat = 2.4
        while lat <= 22:
            x, y = self.offset(s, side * lat)
            if self.houses.inside(x, y):
                return (True, lat - 0.1, x, y) if lat <= 16 else None  # (the rosette's point is where the facade was met)
            if self.walls.dist(x, y) < 0:
                return at(lat - 0.5) if self.track_dist(x, y) > 2.2 else None
            if not (self.track_dist(x, y) < TRACK_CLEAR or self.roads.dist(x, y) < 0):
                k, top = lat + 0.8, min(lat + FACADE_REACH, 16)
                while k <= top:
                    wx, wy = self.offset(s, side * k)
                    if self.houses.inside(wx, wy):
                        return True, k - 0.1, wx, wy
                    k += 0.4
                return at(lat + 0.45)
            lat += 0.4
        return None

    def stations(self):
        s, out = 8, []
        while s <= self.route.length:
            R = self.radius_at(s)
            out.append(s)
            s += 12 if R < 50 else 18 if R < 100 else 25   # (25 m on the straight too: the surveyed spans' median there is
                                                             # 24-26 m; it was 32, the maintainer, #277)
        return out

    def tracks_lat(self, s):
        out, lat = [0.0], -6.0
        while lat <= 6:
            if abs(lat) >= 2:
                x, y = self.offset(s, lat)
                if self.track_dist(x, y) < 0.15 and not any(abs(v - lat) < 1.5 for v in out):
                    out.append(lat)
            lat += 0.25
        return out

    def centre(self, s, lat):
        """Whether a support `lat` m off the route at s (+ left) stands at the centre of the curve there: on its inner
        side, on a curve under CENTRE_R m, within CENTRE_PAST m of its radius (a pole on the inner side near the track
        is a pole of the curve: 607 were taken so in the city, #1332)."""
        t = self.route.turn(s)
        if not t or (t > 0) != (lat > 0):
            return False
        r = 16.0 / abs(t)
        return r < CENTRE_R and abs(abs(lat) - r) <= CENTRE_PAST

    def centre_at(self, s, side):
        """A loop's centre pole (`centres`, Rule.surveyed) as the anchor on one side at s: one within CENTRE_ALONG m of
        the normal there and at the curve's centre (`centre`); None where none is."""
        x, y, _, _ = self.route.at(s)
        hx, hy = self.route.heading(s, 3)
        for q in getattr(self, "centres", ()):
            dx, dy = q[0] - x, q[1] - y
            lat = dy * hx - dx * hy
            if abs(dx * hx + dy * hy) <= CENTRE_ALONG and (lat > 0) == (side > 0) and self.centre(s, lat):
                return (False, abs(lat), q[0], q[1], q[3])
        return None

    def corridor(self, s, side):
        """m from the route to the outer track of its corridor on one side (+1 left, -1 right) at s: tracks no more than
        CORRIDOR m apart from the route on, within CORRIDOR_MAX; 0 where none."""
        last, lat = 0.0, 0.25
        while lat <= CORRIDOR_MAX and lat - last <= CORRIDOR + 1.5:
            x, y = self.offset(s, side * lat)
            if lat - last >= 1.5 and self.track_dist(x, y) < 0.15:
                last = lat
            lat += 0.25
        return last

    def interval(self, s):
        R = self.radius_at(s)
        return 12 if R < 50 else 18 if R < 100 else STRAIGHT

    def fill(self, marks, gap=None):
        """The rule's stations round the surveyed ones (`marks`, sorted): in a gap of over `gap` (SURVEY_GAP) intervals
        (SURVEY_GAP_CURVE on a curve), spans spaced evenly across it, about an interval apart; before the first and after
        the last, on at the interval to the route's ends (the rule's first station at 8 m)."""
        out = []
        s = marks[0] - self.interval(marks[0])
        while s >= 8:
            out.append(s)
            s -= self.interval(s)
        out.reverse()
        for a, b in zip(marks, marks[1:]):
            iv = self.interval((a + b) / 2)
            if b - a > ((gap or SURVEY_GAP) if iv >= STRAIGHT else SURVEY_GAP_CURVE) * iv:
                n = round((b - a) / iv)
                out += [a + (b - a) * k / n for k in range(1, n)]
        s = marks[-1] + self.interval(marks[-1])
        while s <= self.route.length:
            out.append(s)
            s += self.interval(s)
        return out

    def surveyed(self, survey):
        """[(s, {side: (wall, lat, x, y, meta)})]: the surveyed supports along the route (`survey`, a Survey) as span
        stations, the two sides' within SURVEY_PAIR m one station; on each side the one nearest the tracks. A second
        one on a side more than half an interval along from the first is a station of its own: on a curve the span is
        12 m, and SURVEY_PAIR took the next pole of the side for a pair's, so it stood by (Sídliště Ďáblice's loop, 137 31
        and 137 36; 422 of DPP's poles and 860 rosettes stood by so in the city, #1332). A section insulator's pole
        that no track of the city would hang from so (`survey.own`, city_records) is a station of its own here, with the
        nearest support across within SURVEY_PAIR, the rest as without the two (#1545)."""
        got = survey.along(self.route, CENTRE_R + CENTRE_PAST) if survey is not None else []
        # (a loop's centre pole holds a radial span at every station of its curve, not at its nearest point alone: every
        # pole as far as a centre may be, each station's normal tested, `centre_at`)
        self.centres = [q for s, lat, q in got if not q[2] and abs(lat) > SURVEY_CLEAR]
        got = [g for g in got if abs(g[1]) >= SURVEY_CLEAR and 0.5 < g[0] < self.route.length - 0.5
               and (abs(g[1]) <= SURVEY_LAT or abs(g[1]) <= SURVEY_LAT + self.corridor(g[0], 1 if g[1] > 0 else -1)
                    or self.centre(g[0], g[1]))]
        got.sort(key=lambda g: g[0])
        out = self.grouped(got)
        # (by its place along: a route out and back passes one pole twice, and held on the one pass it may be lost on the
        # other, ÚD 29 by Prazske Jezulatko)
        held = {(id(a[4]), at[side]) for _, sides, _, at in out for side, a in sides.items()}
        own = survey.own if survey is not None else {}
        lost = [g for g in got if own and abs(g[1]) <= own.get(g[2][3]['sid'], 0) and (id(g[2][3]), g[0]) not in held]
        if lost:
            mine, used = [], set()
            for g in lost:
                if id(g) in used:   # (the other end of one before)
                    continue
                across = [(abs(h[0] - g[0]), abs(h[1]), k) for k, h in enumerate(got) if id(h) not in used and h[1] * g[1] < 0
                          and abs(h[0] - g[0]) <= SURVEY_PAIR and one_gate(h[2][3], [(g[2][2], abs(g[1]), *g[2][:2], g[2][3])])]
                pair = [g] + ([got[min(across)[2]]] if across else [])
                used.update(id(q) for q in pair)
                mine += self.grouped(sorted(pair, key=lambda q: q[0]))
            out = sorted(self.grouped([g for g in got if id(g) not in used]) + mine, key=lambda st: sum(st[0]) / len(st[0]))
        # (a pole known to carry its own arm hangs no span: what stands across from it is left out, support_fit's `alone`)
        return [(sum(ss) / len(ss), {k: a for k, a in sides.items() if a[4].get('alone')} or sides) for ss, sides, _, _ in out]

    def grouped(self, got):
        """The supports `got` [(s, lat, support)], by s, as stations: [[[s, ...], {side: anchor}, its first s, {side: s}]]."""
        out = []
        for g in got:
            s, lat, (x, y, wall, meta) = g
            side = 1 if lat > 0 else -1
            a = (wall, abs(lat), x, y, meta)
            if out and s - out[-1][2] <= SURVEY_PAIR and one_gate(meta, out[-1][1].values()) and not (side in out[-1][3] and s - out[-1][3][side] > self.interval(s) / 2):
                st = out[-1]   # (a second one on a side: the nearer the tracks carries, the other stands by)
                if side not in st[1] or abs(lat) < st[1][side][1]:
                    st[1][side] = a
                    st[3][side] = s
                    st[0].append(s)
                continue
            out.append([[s], {side: a}, s, {side: s}])
        return out

    def over_bridge(self, a, b):
        """Whether route positions a and b lie on one bridge."""
        return any(a > u - 4 and b < v + 4 for u, v in self.bridges)

    def outer_track(self, s, side):
        """m from the route to its outermost track on one side (+1 left, -1 right) at s (0: the route's own)."""
        tl = self.tracks_lat(s)
        return max(tl) if side > 0 else -min(tl)

    def air_nodes(self, a, b, A, B, keep=None):
        """[(s, side, (False, lat, x, y, meta))]: the anchors of the spans between two stations of surveyed poles on a
        bridge, a and b, whose anchors are A and B ({side: anchor}, a pole past the outer track on each side): air nodes
        (meta {"source": "rule:node", "ties": [[x, y], [x, y]]}: the wire that holds the node runs from the pole or node
        before it to the one after it, the maintainer's drawing, #1174), NODE_IN of the way out from the outer track to
        the line between the poles. The gap's stations spaced evenly, no span over NODE_SPAN intervals."""
        n = math.ceil((b - a) / (NODE_SPAN * self.interval((a + b) / 2)))
        ss = [s for s in (a + (b - a) * k / n for k in range(1, n)) if not keep or keep(s)]
        out = []
        for side in (1, -1):
            pa, pb = A[side], B[side]
            chain = []
            for s in ss:
                track = self.outer_track(s, side)
                pole = pa[1] + (pb[1] - pa[1]) * (s - a) / (b - a)
                lat = track + max(NODE_OUT, NODE_IN * (pole - track))
                chain.append((s, lat, *self.offset(s, side * lat)))
            at = [(pa[2], pa[3]), *((x, y) for _, _, x, y in chain), (pb[2], pb[3])]
            for i, (s, lat, x, y) in enumerate(chain):
                ties = [[round(at[i][0], 2), round(at[i][1], 2)], [round(at[i + 2][0], 2), round(at[i + 2][1], 2)]]
                out.append((s, side, (False, lat, x, y, {"source": "rule:node", "ties": ties})))
        return out

    def street_node(self, s, side, lat, row, posts=()):
        """The air node that holds the span of a surveyed support across, on one side (+1 left, -1 right) of route position
        s, where the rule would stand its support `lat` m off: (False, lat, x, y, meta) as `air_nodes` gives them, its wire
        tied to the surveyed poles before and after it on that side (`row`: [(s, anchor)] there, sorted); None where they
        do not stand as the examined places have them (NODE_ROW), or a post of `posts` [(s, lat (+ left))] stands at our
        mark or past it (NODE_POST)."""
        if self.interval(s) < STRAIGHT:
            return None
        x, y, _, _ = self.route.at(s)
        hx, hy = self.route.heading(s, 3)
        # (where the poles stand, m along from s: a station lies between its two sides' supports)
        by = sorted(((q[2] - x) * hx + (q[3] - y) * hy, i) for i, (t, q) in enumerate(row) if abs(t - s) <= NODE_ROW + SURVEY_PAIR)
        k = bisect.bisect_left(by, (0.0, 0))
        if not 0 < k < len(by):
            return None
        (a, i), (b, j) = by[k - 1], by[k]
        A, B = row[i][1], row[j][1]
        track = self.outer_track(s, side)
        if A[0] or B[0] or A[4].get('gate') or B[4].get('gate') or b - a > NODE_ROW or abs(a + b) > NODE_MID or min(-a, b) < NODE_NEAR:
            return None
        if abs(A[1] - B[1]) > NODE_LEVEL or min(A[1], B[1]) <= track + NODE_OUT:
            return None
        if any(self.track_dist(A[2] + (B[2] - A[2]) * i / 40, A[3] + (B[3] - A[3]) * i / 40) < TRACK_CLEAR / 2 for i in range(41)):
            return None   # (another track runs between them: a fork, whose wires pull more ways than one)
        (ux, uy), (vx, vy) = self.route.heading(s - 12, 3), self.route.heading(s + 12, 3)
        if abs(math.degrees(math.atan2(ux * vy - uy * vx, ux * vx + uy * vy))) > NODE_TURN:
            return None
        along, past = NODE_POST
        if any(abs(t - s) < along and -along < v * side - lat < past for t, v in posts):
            return None
        pole = A[1] - (B[1] - A[1]) * a / (b - a)
        out = track + max(NODE_OUT, NODE_IN * (pole - track))
        return (False, out, *self.offset(s, side * out), {"source": "rule:node", "ties": [[round(q[2], 2), round(q[3], 2)] for q in (A, B)]})

    def askew(self, sv, none):
        """The surveyed stations `sv` [(s, {side: anchor})] where a far pole alone would have the rule's across from it at
        a place of `none`: its span goes askew to the surveyed pole across within ASKEW m along, at the station where it
        crosses the track (north of Hlávkův most DPP's pairs stand 15 and 17 m askew, and the rule's square across stood in
        the roadway, #1234); with no such pole it holds nothing, and the station goes."""
        out, used = [], set()
        for k, (s, sides) in enumerate(sv):
            if k in used or len(sides) != 1:
                continue
            (side, q), = sides.items()
            a = None if q[0] or q[1] <= ARM else self.anchor(s, -side)
            if not a or all(math.dist(a[2:4], p) > NONE_NEAR for p in none):
                continue
            used.add(k)
            near = [(abs(t - s), j) for j, (t, o) in enumerate(sv) if j != k and abs(t - s) <= ASKEW and -side in o and not o[-side][0]]
            if near:
                j = min(near)[1]
                t, o = sv[j]
                if len(o) == 1:
                    used.add(j)
                out.append((s + (t - s) * q[1] / (q[1] + o[-side][1]), {side: q, -side: o[-side]}))
        return sorted([v for k, v in enumerate(sv) if k not in used] + out, key=lambda v: v[0])

    def arm_on(self, s, marks, lone):
        """(side, anchor) where the rule's station at s goes on a row of surveyed one-sided arms: the marks before and
        after it are both of one pole with its arm (`lone`: {s: (side, lat)}), on one side, each within ARM_ON m. The
        pole stands as far off as theirs, in proportion. None elsewhere, and where a house stands there."""
        k = bisect.bisect_left(marks, s)
        if not 0 < k < len(marks):
            return None
        a, b = marks[k - 1], marks[k]
        if a not in lone or b not in lone or lone[a][0] != lone[b][0] or s - a > ARM_ON or b - s > ARM_ON:
            return None
        side = lone[a][0]
        lat = lone[a][1] + (lone[b][1] - lone[a][1]) * (s - a) / ((b - a) or 1.0)
        x, y = self.offset(s, side * lat)
        return None if self.houses.inside(x, y) else (side, (False, lat, x, y))

    def spare_at(self, s, spare):
        """(s', {side: (False, lat, x, y, meta)}): where the rule's station at s finds no place to stand (a junction's
        width, no kerb in reach), the archive's poles near the track within half an interval along hold the span, as
        the surveyed do: one each side within SURVEY_PAIR m along a span between them, else the nearest one's arm. The
        archive's poles within 8 m of a track are the overhead line's by where they stand (docs/knowledge.md); 50 of the
        62 gaps over 40 m had one, Řepy's junction to Motol two in the median (dtmp:964228, 964229), #1332."""
        half = self.interval(s) / 2
        best = {}
        for s2, lat, q in spare:
            if abs(s2 - s) <= half and SURVEY_CLEAR <= abs(lat) <= SPARE_LAT:
                side = 1 if lat > 0 else -1
                if side not in best or abs(s2 - s) < abs(best[side][0] - s):
                    best[side] = (s2, lat, q)
        if not best:
            return None
        if len(best) == 2 and abs(best[1][0] - best[-1][0]) > SURVEY_PAIR:
            best = {k: v for k, v in best.items() if v is min(best.values(), key=lambda t: abs(t[0] - s))}
        s2 = sum(v[0] for v in best.values()) / len(best)
        return s2, {side: (False, abs(lat), q[0], q[1], q[3]) for side, (_, lat, q) in best.items()}

    def supports(self, keep=None, survey=None, nodes=False, spare=None, posts=None):
        """[(s, side, (wall, lat, x, y[, meta]))]: the anchors each span hangs from, in the page's order; only the
        stations keep(s) passes, where given. With `survey` (a Survey), the spans hang from the surveyed supports where
        they stand (meta: their source), a side without one from the rule's anchor, and the rule's stations fill only
        where no surveyed one stands within SURVEY_FILL of their interval; one that finds no place stands at the archive's
        poles of `spare` (a Survey) there, `spare_at`. A surveyed station keep(s) refuses gives its
        pole's arm alone; one that holds nothing (a far pole with no place across) is as if it were not there. With `nodes`, a gap on a bridge between two
        surveyed stations over NODE_SPAN intervals is hung from air nodes (air_nodes) where NODE_MAX of them do, and a
        surveyed support's span on a street from one across from it (street_node; `posts`: a Survey of the archive's)."""
        out, got = [], {}
        sv = self.surveyed(survey) if survey is not None else []
        none = survey.none if survey is not None else ()
        if none:
            sv = self.askew(sv, none)
        rows = {side: [(s, sides[side]) for s, sides in sv if side in sides] for side in (1, -1)} if nodes else {}
        stood = [(s, lat) for s, lat, _ in posts.along(self.route, SURVEY_LAT + NODE_POST[1])] if posts is not None else []
        gates, lone = set(), {}   # (the stations of gates; those of one surveyed pole with its arm: its side and lat)
        marks = []   # (the surveyed stations that hold the wire, here or from a span beside: the rule fills round them)
        for s, sides in sv:
            L, R = sides.get(1), sides.get(-1)
            if L and R and all(len(q) > 4 and q[4].get('gate') for q in (L, R)):
                gates.add(s)
            if keep and not keep(s):
                # (beside a station whose span crosses this track too: the rule adds nothing, but a surveyed pole alone
                # within a bracket arm of this track holds it by its arm as it does the track beside, #1174)
                marks.append(s)
                a = L or R
                if not (L and R) and not a[0] and a[1] <= ARM:
                    lone[s] = (1 if L else -1, a[1])
                    out.append((s, 1 if L else -1, a))
                continue
            if not (L and R):   # (a loop's centre pole across: a radial span from it, #1332)
                c = self.centre_at(s, -1 if L else 1)
                if c:
                    sides = {**sides, (-1 if L else 1): c}
                    L, R = sides.get(1), sides.get(-1)
            if not (L and R):   # (a pole alone near the tracks carries a bracket arm; a rosette or a far pole a span)
                a = L or R
                if a[0] or a[1] > ARM:
                    L, R = L or self.anchor(s, 1), R or self.anchor(s, -1)
            if L and R:
                tl = self.tracks_lat(s)
                fl, fr = L[1] - max(tl), R[1] - (-min(tl))
                if fl > 9 and fr < 5 and not R[0] and 1 not in sides:
                    L = None
                elif fr > 9 and fl < 5 and not L[0] and -1 not in sides:
                    R = None
            if not (L and R) and (L or R)[1] > ARM:
                # (too far for a bracket arm, and nothing across: the page draws none, nor does the rule; and it is no
                # mark: it holds no wire, so the rule's stations fill past it as if it were not there. As a mark it
                # left the track bare for two intervals, 47-53 m, #1174)
                continue
            marks.append(s)
            if not (L and R) and not (L or R)[0]:
                lone[s] = (1 if L else -1, (L or R)[1])
            if nodes and L and R and len(sides) == 1 and not self.on_bridge(s):
                if 1 in sides:
                    R = self.street_node(s, -1, R[1], rows[-1], stood) or R
                else:
                    L = self.street_node(s, 1, L[1], rows[1], stood) or L
            for side, a in ((1, L), (-1, R)):
                if a:
                    out.append((s, side, a))
                    got.setdefault(s, {})[side] = a
        # (a gap of SURVEY_GAP_CURVE to SURVEY_GAP intervals takes the rule's span only where it hangs from two walls)
        fills = self.fill(marks, SURVEY_GAP_CURVE) if marks else self.stations()
        walls = set(fills) - set(self.fill(marks)) if marks else ()
        shut = [(a, b) for a, b in zip(marks, marks[1:]) if (a in gates or b in gates) and b - a <= GATE_GAP]
        fills = [s for s in fills if not any(a < s < b for a, b in shut)]
        near = spare.along(self.route, SPARE_LAT) if spare is not None else []
        if nodes and marks:
            # (a gap with a pole past the outer track at both its ends on both sides, as the drawing has them: between
            # centre poles, Trojský most's, the wire hangs from their arms, #1174)
            def outside(s, side):
                q = got[s].get(side)
                return q is not None and not q[0] and q[1] > self.outer_track(s, side) + NODE_OUT
            gaps = [(a, b) for a, b in zip(marks, marks[1:]) if a in got and b in got and self.over_bridge(a, b)
                    and NODE_SPAN * self.interval((a + b) / 2) < b - a <= (NODE_MAX + 1) * NODE_SPAN * self.interval((a + b) / 2)
                    and all(outside(s, side) for s in (a, b) for side in (1, -1)) and (a, b) not in shut]
            if gaps:
                fills = [s for s in fills if not any(a < s < b for a, b in gaps)]
                for a, b in gaps:
                    out += self.air_nodes(a, b, got[a], got[b], keep)
        for s in fills:
            if keep and not keep(s):
                continue
            L, R = self.anchor(s, 1), self.anchor(s, -1)
            cl, cr = self.centre_at(s, 1), self.centre_at(s, -1)   # (a loop's centre pole: a radial span from it)
            L, R = cl or L, cr or R
            if none and any(a and math.dist(a[2:4], q) <= NONE_NEAR for a in (L, R) for q in none):
                continue   # (looked for on the photo and not there: the wire hangs from the supports before and after, #1234)
            if s in walls and not (L and R and L[0] and R[0]):
                continue
            on = None if s in walls else self.arm_on(s, marks, lone)   # (no pole stands in such a gap, so no arm's either, #1487)
            if on:
                L, R = (on[1], None) if on[0] > 0 else (None, on[1])
            if L and R:
                tl = self.tracks_lat(s)
                fl, fr = L[1] - max(tl), R[1] - (-min(tl))
                if fl > 9 and fr < 5 and not R[0] and not cl:
                    L = None
                elif fr > 9 and fl < 5 and not L[0] and not cr:
                    R = None
            if not L and not R or not (L and R) and (L or R)[1] > 9:
                # (no place, or too far for a bracket arm: the archive's poles there, if any)
                got = self.spare_at(s, near) if near else None
                if got is None or (keep and not keep(got[0])):
                    continue
                s, sides = got
                L, R = sides.get(1), sides.get(-1)
                if not (L and R) and (L or R)[1] > ARM:
                    continue
            for side, a in ((1, L), (-1, R)):
                if a:
                    out.append((s, side, a))
        if sv:
            out.sort(key=lambda q: (q[0], -q[1]))
        return out


class Survey:
    """The surveyed supports (x, y in the city frame, wall, meta {sid, source, label}) by cell, for a route's run; `none`:
    the places known to have no support (none_places); `own`: {sid: m} the supports that are a station of their own on a
    track within so many m of them (lost_insulators)."""

    def __init__(self, pts, cell=25.0, none=()):
        self.cell, self.grid, self.none, self.own = cell, {}, none, {}
        for q in pts:
            self.grid.setdefault((math.floor(q[0] / cell), math.floor(q[1] / cell)), []).append(q)

    def along(self, route, reach):
        """[(s, lat (+ left), support)] of the supports within `reach` m of the route's points, each at its nearest
        point of every pass of the route by it: a run that comes by a place twice, up one track and back down the
        other, more than PASS m further along, meets the support on both passes. At its one nearest point alone, the
        other pass saw none and stood the rule's pole 1-2 m beside the real one (#1174)."""
        near = {}
        c, p, ss = self.cell, route.p, route.s
        for i in range(len(p) - 1):
            a, b = p[i], p[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if not L2:
                continue
            for gx in range(math.floor((min(a[0], b[0]) - reach) / c), math.floor((max(a[0], b[0]) + reach) / c) + 1):
                for gy in range(math.floor((min(a[1], b[1]) - reach) / c), math.floor((max(a[1], b[1]) + reach) / c) + 1):
                    for q in self.grid.get((gx, gy), ()):
                        t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
                        px, py = a[0] + dx * t, a[1] + dy * t
                        d = math.hypot(q[0] - px, q[1] - py)
                        if d <= reach:
                            cross = dx * (q[1] - a[1]) - dy * (q[0] - a[0])
                            near.setdefault(id(q), (q, []))[1].append((ss[i] + (ss[i + 1] - ss[i]) * t, d, d if cross > 0 else -d))
        out = []
        for q, cand in near.values():
            cand.sort()
            best = cand[0]
            for prev, v in zip(cand, cand[1:] + [None]):
                if v is None or v[0] - prev[0] > PASS:   # (the pass ends: its nearest point)
                    out.append((best[0], best[2], q))
                    best = v
                elif v[1] < best[1]:
                    best = v
        return out


def ti_support(r):
    """What the TI map service's answer `r` gives the tram's overhead line: ('dpp', label) for DPP's tram pole
    (numbered, unnumbered, NB n, ÚD n), ('trolleybus', label) for DPP's trolleybus pole (its number from
    TROLLEYBUS_SERIES), ('other', None) for another owner's overhead line pole but Správa železnic's, else None. The
    hooks on buildings are no tram support: 11 of 12 sampled hold a lamp's span wire only (the maintainer's sample
    review, reports/review/ti-samples.json, #277)."""
    import ti_supports as T
    w = T.what(r)
    if w not in ("numbered", "unnumbered", "NB", "ÚD", "traction"):
        return None
    sup = [f for f in r["features"] if f.get("layer") == "sdil_st_ti_podp_zar"]
    if w == "traction":
        return None if any("Správa železnic" in (f.get("nazevvlastnika") or "") for f in sup) else ("other", None)
    label = None
    for f in sup:
        d = f.get("popisobjektu") or ""
        if " - " in d and "Dopravní podnik" in (f.get("nazevvlastnika") or ""):
            label = d.split(" - ", 1)[1].strip() or None
            break
    num = (label or "").replace("NB ", "").replace("ÚD ", "")[:3]
    return ("trolleybus" if num.isdigit() and int(num) >= TROLLEYBUS_SERIES else "dpp"), label


def alone(others, dpp, reach=None):
    """Of `others` [(x, y, ...)] (other owners' overhead line poles), those with no DPP pole of `dpp` [(x, y)] within
    `reach` (OTHER_ALONE) m: the city's "traction poles" are mostly lamps, and one carrying the wire beside DPP's is
    the same pole recorded twice (the maintainer's 12 samples: the 3 carrying both 2.5-3.4 m from DPP's, the 6 lamps
    4.2-14.7 m, 2 unsure 10.4-10.5 m, one carrying both 27.6 m from any, #277)."""
    reach = OTHER_ALONE if reach is None else reach
    if not len(dpp):
        return list(others)
    from scipy.spatial import cKDTree
    t = cKDTree([(p[0], p[1]) for p in dpp])
    return [q for q in others if t.query((q[0], q[1]))[0] > reach]


def survey_points(root=ROOT, frame=None):
    """The overhead line's supports a source has, as Survey's points (#277): the TI map service's (its answers at the
    archive's second-layer poles, raw/dtm-ti-wms/supports.json, and at the poles its drawings showed, there and in
    raw/dtm-ti-wms/scan.json: the tram's poles of DPP, numbered or not, and other owners' overhead line poles where no
    DPP pole stands near (`alone`); not the trolleybus's, by their number, nor Správa železnic's, nor the hooks on
    buildings: `ti_support`), the archive's wall brackets (raw/dtmpoints/city.json, 606031) and the poles the
    maintainer placed (data/truth.json tractionPoles; one answer's two within FOLD_FAR m one: `placed_once`). OSM's
    masts are a check only (the maintainer, #15). Two within 1 m are one, the first of these sources kept."""
    import ti_supports as T
    from geo import Frame
    F = frame or Frame()
    out, cells, dpp, others = [], {}, [], []

    def add(e, n, wall, sid, source, label=None, xy=None):
        x, y = xy if xy else (float(v) for v in F.from_jtsk(e, n))
        k = (math.floor(x), math.floor(y))
        for i in (k[0] - 1, k[0], k[0] + 1):
            for j in (k[1] - 1, k[1], k[1] + 1):
                for q in cells.get((i, j), ()):
                    if math.hypot(q[0] - x, q[1] - y) <= 1.0:
                        return
        q = (x, y, wall, {"sid": sid, "source": source, **({"label": label} if label else {})})
        cells.setdefault(k, []).append(q)
        out.append(q)

    def take(r, sid):
        got = ti_support(r)
        if got is None:
            return
        sup = [f for f in r["features"] if f.get("layer") == "sdil_st_ti_podp_zar"]
        tid = next((f.get("id") for f in sup if f.get("id")), None)
        x, y = (float(v) for v in F.from_jtsk(r["e"], r["n"]))
        if got[0] == "other":
            others.append((x, y, f"ti:{tid}" if tid else sid))
            return
        dpp.append((x, y))
        if got[0] == "dpp":
            add(None, None, False, f"ti:{tid}" if tid else sid, "dtm-ti-wms", got[1], xy=(x, y))

    base = os.path.join(root, "raw", "dtm-ti-wms")
    with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    pos = {str(o): (e, n) for o, e, n in T.poles(raw, F)}
    with open(os.path.join(base, "supports.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    for o, r in sorted(doc.get("poles", {}).items()):
        if o in pos:
            take({**r, "e": pos[o][0], "n": pos[o][1]}, f"dtmp:ads:{o}")
    found = list(doc.get("gaps", {}).get("found", {}).values())
    sp = os.path.join(base, "scan.json")
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as fh:
            found += list(json.load(fh).get("found", {}).values())
    for r in found:
        take(r, f"ti:{r['e']:.1f},{r['n']:.1f}")
    for x, y, sid in alone(others, dpp):
        add(None, None, False, sid, "dtm-ti-wms", xy=(x, y))
    for f in raw["features"]:
        if f["attributes"].get("ctmtp_kod") == T.WALL and "geometry" in f:
            x, y = F.xy(f["geometry"]["y"], f["geometry"]["x"])
            add(None, None, True, f"dtmp:{f['attributes']['objectid']}", "dtmpoints", xy=(float(x), float(y)))
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as fh:
        placed = json.load(fh).get("tractionPoles", {})
    on_lamp = {(q["x"], q["y"]) for q in placed.get("poles", []) if q.get("how") in ON_LAMP}
    for x, y in placed_once(placed.get("poles", [])):
        n = len(out)
        add(None, None, False, f"placed:{x:.1f},{y:.1f}", "truth", xy=(x, y))
        if len(out) > n and (x, y) in on_lamp:
            out[-1][3]["surveyed"] = True   # (tools/support_fit.py moves it onto no row)
    return out


def none_places(root=ROOT):
    """[(x, y)] where no support stands, on the maintainer's word (data/truth.json tractionPoles `none`)."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as fh:
        return [(q["x"], q["y"]) for q in json.load(fh).get("tractionPoles", {}).get("none", ())]


def placed_once(poles, far=FOLD_FAR):
    """The placed poles' [x, y], two of one answer (`id`, its card) within `far` m one pole at their middle: a pole
    clicked twice (poles@-735176,-1045754's two 2.26 m apart, #1234); poles of two cards stay as they are."""
    out = []
    for q in poles:
        k = next((i for i, (x, y, c) in enumerate(out) if c == q.get("id") and math.hypot(x - q["x"], y - q["y"]) <= far), None)
        if k is None:
            out.append((q["x"], q["y"], q.get("id")))
        else:
            x, y, c = out[k]
            out[k] = ((x + q["x"]) / 2, (y + q["y"]) / 2, c)
    return [(x, y) for x, y, _ in out]


def records(line, walls=(), survey=None):
    """The supports as the feature layer's records; with `survey` (a Survey), from the surveyed supports where they
    stand (Rule.supports), each with its source's id and `label` (DPP's pole number, `NB n`, `ÚD n`)."""
    out, at = [], {}
    rule = Rule(line, walls)
    for s, side, (wall, lat, x, y, *meta) in (rule.supports(survey=survey) if survey is not None else rule.supports()):
        kind = 'wall_rosette' if wall else 'catenary_pole'
        e, n = round(x + ORIGIN[0], 1), round(y + ORIGIN[1], 1)
        m = meta[0] if meta else None
        fid = f"{kind}:{m['sid']}" if m else f'{kind}:rule:{e},{n}'
        if fid in at:   # (one support at one place: it carries this span too)
            at[fid].setdefault('also', []).append([round(s, 2), side, round(lat, 3)])
            continue
        at[fid] = {'id': fid, 'kind': kind, 'x': round(x, 3), 'y': round(y, 3), 'mount': 'wall' if wall else 'ground',
                   'source': m['source'] if m else 'rule:placement', 'span': round(s, 2), 'side': side,
                   'lat': round(lat, 3), **({'label': m['label']} if m and m.get('label') else {})}
        out.append(at[fid])
    return out


def _leaving(pts, reach=3.0):
    """The unit direction of a point list leaving its first point: the chord to the point `reach` m along it."""
    left = reach
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d >= left:
            q = (a[0] + (b[0] - a[0]) * left / d, a[1] + (b[1] - a[1]) * left / d)
            break
        left -= d
    else:
        q = pts[-1]
    dx, dy = q[0] - pts[0][0], q[1] - pts[0][1]
    ln = math.hypot(dx, dy) or 1.0
    return dx / ln, dy / ln


def runs(a, b, pts, turn=TURN):
    """The graph's edges as runs: [[(edge, reversed), ...]], every edge in one, from the longest edge not yet in a
    run. At a node the edges go on in pairs, the pair that turns least first, none turning more than `turn` degrees: a
    turnout's stem goes on into its straighter leg, and the other leg starts or ends a run of its own. a, b: the edges'
    nodes; pts: their points from a to b."""
    at = {}
    for e in range(len(a)):
        for n in {a[e], b[e]}:
            at.setdefault(n, []).append(e)
    length = [sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:])) for ps in pts]
    limit = math.cos(math.radians(turn))
    used, out, on = set(), [], {}

    def away(e, node):
        return _leaving(pts[e] if a[e] == node else pts[e][::-1])

    for node, es in sorted(at.items()):
        pairs = []
        for i, e in enumerate(es):
            for n in es[i + 1:]:
                if a[e] != b[e] and a[n] != b[n]:
                    (hx, hy), (nx, ny) = away(e, node), away(n, node)
                    c = -(hx * nx + hy * ny)
                    if c >= limit:
                        pairs.append((-c, e, n))
        for _, e, n in sorted(pairs):
            if (e, node) not in on and (n, node) not in on:
                on[e, node], on[n, node] = n, e
    for e0 in sorted(range(len(a)), key=lambda e: (-length[e], e)):
        if e0 in used:
            continue
        used.add(e0)
        run = [(e0, False)]
        if a[e0] != b[e0]:
            for fwd in (True, False):
                e, node = e0, b[e0] if fwd else a[e0]
                while True:
                    n = on.get((e, node))
                    if n is None or n in used:  # (the track ends or turns off here, or the run has come round)
                        break
                    used.add(n)
                    leaves = a[n] == node  # (the edge's own direction leaves this node)
                    if fwd:
                        run.append((n, not leaves))
                    else:
                        run.insert(0, (n, leaves))
                    e, node = n, b[n] if leaves else a[n]
        out.append(run)
    return out


def tube_runs(structures, join=6.0):
    """Each edge's stretches in a tunnel of its own, [[from, to]] m along it (data/city.structures.json `tunnels` whose
    `tunnel_kinds` say `tube`; runs `join` m or nearer end to end as one, as tools/tile_tunnels.py joins them)."""
    kinds = structures.get('tunnel_kinds')
    out = []
    for e, ts in enumerate(structures.get('tunnels') or []):
        runs = []
        for k, (u, v) in enumerate(ts):
            if kinds is None or kinds[e][k] != 'tube':
                continue
            if runs and u - runs[-1][1] <= join:
                runs[-1][1] = max(runs[-1][1], v)
            else:
                runs.append([u, v])
        out.append(runs)
    return out


class Decks:
    """The survey's decks (data/city.dtm.json's areas of level 1 and more) as a point test: a bridge's outline, its
    parapets included (#1174: on the eight river bridges with trams 15-33 m across, within 0.5 m of OSM's outlines)."""

    def __init__(self, polys):
        import shapely
        self.polys = [p for p in polys if not p.is_empty]
        self.tree = shapely.STRtree(self.polys)

    @classmethod
    def of(cls, areas):
        import shapely
        return cls([shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or () if len(h) >= 3]).buffer(0)
                    for a in areas if a.get("l", 0) >= 1 and len(a.get("r") or ()) >= 3])

    def inside(self, x, y):
        import shapely
        return len(self.tree.query(shapely.Point(x, y), predicate="intersects")) > 0


def bridge_lamps(lamps, pts, spans, survey, reach=LAMP_REACH, clear=LAMP_CLEAR):
    """The lamp posts that carry the wire on a bridge, as Survey's points (x, y, wall, meta): a bridge's lamp posts carry
    it (the maintainer, 2026-12-02, #277), and the build stood its rule's poles beside them (#1174). `lamps`: [(x, y,
    sid)] the archive's (LAMP_KODS); one within `reach` m of a track's bridge (`spans`: per edge [[from, to]] m along it,
    `pts` the edges' points) and with no support of `survey` (Survey's points) within `clear` m: where a bridge has poles
    of its own (Trojský most's DPP poles, the ones the maintainer placed), its lamps are lamps. Two within 1 m are one."""
    import shapely
    from shapely.ops import substring
    runs = []
    for e, rs in enumerate(spans or ()):
        if len(pts[e]) > 1:
            line = shapely.LineString(pts[e])
            runs += [substring(line, u, v) for u, v, *_ in (rs or ()) if v > u]
    if not runs or not lamps:
        return []
    tree = shapely.STRtree(runs)
    sv = shapely.STRtree([shapely.Point(q[0], q[1]) for q in survey]) if survey else None
    out, cells = [], {}
    for x, y, sid in lamps:
        p = shapely.Point(x, y)
        if not len(tree.query(p, predicate="dwithin", distance=reach)):
            continue
        if sv is not None and len(sv.query(p, predicate="dwithin", distance=clear)):
            continue
        k = (math.floor(x), math.floor(y))
        if any(math.hypot(q[0] - x, q[1] - y) <= 1.0 for i in (k[0] - 1, k[0], k[0] + 1) for j in (k[1] - 1, k[1], k[1] + 1)
               for q in cells.get((i, j), ())):
            continue
        q = (x, y, False, {"sid": sid, "source": "dtmpoints:lamp"})
        cells.setdefault(k, []).append(q)
        out.append(q)
    return out


def archive_lamps(root=ROOT, frame=None):
    """The archive's lamp posts (LAMP_KODS, raw/dtmpoints/city.json): [(x, y, sid)] in the city frame."""
    from geo import Frame
    F = frame or Frame()
    with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    out = []
    for f in raw["features"]:
        if f["attributes"].get("ctmtp_kod") in LAMP_KODS and "geometry" in f:
            x, y = F.xy(f["geometry"]["y"], f["geometry"]["x"])
            out.append((float(x), float(y), f"dtmp:{f['attributes']['objectid']}"))
    return out


def archive_poles(root=ROOT, frame=None):
    """The archive's poles (POLE_KOD, raw/dtmpoints/city.json, both layers) as Survey's points in the city frame."""
    from geo import Frame
    F = frame or Frame()
    with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    out = []
    for f in raw["features"]:
        if f["attributes"].get("ctmtp_kod") == POLE_KOD and "geometry" in f:
            x, y = F.xy(f["geometry"]["y"], f["geometry"]["x"])
            ads = "ads:" if f.get("layer", "").endswith("ADS_B") else ""
            out.append((float(x), float(y), False, {"sid": f"dtmp:{ads}{f['attributes']['objectid']}", "source": "dtmpoints"}))
    return out


def lost_insulators(recs, survey, pts, beside=BESIDE):
    """{sid: m} of the section insulators none of `recs` has: DPP's numbers ÚD n whose every pole stood by for a nearer
    one, on each track that sees it. An insulator hangs from a support of its own between the others, 7 and 12 m from the
    next by Michelska and U Zvonu, and with its pole its diamond went too (13 of the city's 265 numbers, #1545). It is
    asked of the city, not of a run of track: a pole that one track rightly leaves to another hangs from that other. The
    pole of the number nearest a track of `pts` (per edge its points), on the tracks up to `beside` m further than that
    one: the pair it stands by (none of the city's hangs from a track farther off alone, 2026-12-30). A number's second
    pole stands by as before (43, 64 and 268 have two 3-9 m apart): the page hangs an insulator at each that stands."""
    have, lost = {o.get('label') for o in recs}, {}
    for q in (q for cell in survey.grid.values() for q in cell):
        label = q[3].get('label', '')
        if label.startswith(INSULATOR) and label not in have:
            d = min(math.dist(q[:2], foot(q, a, b)) for p in pts for a, b in zip(p, p[1:]))
            if d <= SURVEY_LAT:
                lost[label] = min(lost.get(label, (math.inf, '')), (d, q[3]['sid']))
    return {sid: d + beside for d, sid in lost.values()}


def foot(q, a, b):
    """The point of the segment a-b nearest `q`."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)))
    return a[0] + dx * t, a[1] + dy * t


def city_records(graph, curvature, roads, buildings=(), spans=(), walls=(), survey=None, **files):
    """The supports round every track of the city's graph (`track_records`), and once more with the section insulators
    none of its tracks hung from as stations of their own (`lost_insulators`)."""
    recs = track_records(graph, curvature, roads, buildings, spans, walls, survey, **files)
    if survey is not None:
        import track_graph
        survey.own = lost_insulators(recs, survey, [[(x, y) for x, y, *_ in track_graph.edge_points(graph, e)]
                                                    for e in range(len(graph['edges']['a']))])
        if survey.own:
            recs = track_records(graph, curvature, roads, buildings, spans, walls, survey, **files)
            survey.own = {}
    return recs


def track_records(graph, curvature, roads, buildings=(), spans=(), walls=(), survey=None, tubes=(), decks=None, spare=None, posts=None):
    """The supports round every track of the city's graph, as the feature layer's records (the module's text).
    graph: data/city.graph.json; curvature: data/city.curvature.json; roads: the city's (tools/city_osm.py), buildings
    [{p: ring}], spans: the bridges per edge, [[from, to]] m along it (data/city.structures.json's `bridges`); tubes:
    the tunnels per edge (tube_runs): in one the rule stands no support, the wire hangs from the tube's roof (a pole of
    the rule's stood on the street over Barrandov's tunnels, 44 of them, #1152); a support a source has there stays, a
    rosette on the tunnel's wall (Trebenicka's 9). decks: Decks, where a bridge's poles stand at its parapet (deck_edge).
    spare: the archive's poles (a Survey of archive_poles), where a station of the rule finds no place (Rule.spare_at).
    posts: the archive's lamp posts and poles (a Survey), where no air node hangs across a street (Rule.street_node)."""
    import track_graph
    a, b = graph['edges']['a'], graph['edges']['b']
    pts = [[(x, y) for x, y, *_ in track_graph.edge_points(graph, e)] for e in range(len(a))]
    curv, unit, step = curvature['curvature'], 1.0 / curvature['K'], curvature['step']
    place = Rule({'path': pts[0], 'curvature': {'path': [0], 'unit': unit}, 'tracks': [{'p': p} for p in pts],
                  'roads': roads, 'buildings': buildings}, walls)
    place.decks = decks
    carried, cell = {}, 2 * ALONG
    out, at = [], {}
    made = sorted(runs(a, b, pts), key=lambda r: (-sum(graph['edges']['length'][e] for e, _ in r), r[0][0]))
    for ri, run in enumerate(made):
        path, cv, bridges, starts = [], [], [], []
        for e, rev in run:
            ps = pts[e][::-1] if rev else pts[e]
            ln = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:]))
            s0 = starts[-1][0] + starts[-1][1] if starts else 0.0
            starts.append((s0, ln, e, rev))
            path += ps[1:] if path else ps
            k = [curv[e][min(len(curv[e]) - 1, _round(i * 1.0 / step))] for i in range(math.ceil(ln))] if curv[e] else [0] * math.ceil(ln)
            cv += k[::-1] if rev else k
            for u, v in (spans[e] if spans else ()):
                bridges.append((s0 + ln - v, s0 + ln - u) if rev else (s0 + u, s0 + v))
        rule = Rule({'path': path, 'curvature': {'path': cv or [0], 'unit': unit}, 'spans': bridges}, place=place)

        def free(s, rule=rule, ri=ri):
            # (a station beside one a run before it carries, with a support on both sides, hangs from its span: it
            # crosses this track too, `cross`; beside one with an arm over its own track alone it has its own)
            x, y, _, _ = rule.route.at(s)
            hx, hy = rule.route.heading(s, 3)
            ci, cj = math.floor(x / cell), math.floor(y / cell)
            for i in (ci - 1, ci, ci + 1):
                for j in (cj - 1, cj, cj + 1):
                    for qx, qy, qr, qa in carried.get((i, j), ()):
                        dx, dy = qx - x, qy - y
                        if qr != ri and qa and abs(dx * hx + dy * hy) <= ALONG and abs(dy * hx - dx * hy) <= BESIDE:
                            return False
            return True

        sup = rule.supports(free, survey, nodes=True, spare=spare, posts=posts)
        sides = {}
        for s, side, _ in sup:
            sides.setdefault(s, set()).add(side)
        # (so does one beside this run's own station with a support on both sides, more than PASS m back along it: a run
        # that passes a place twice, up one track and back down the other round a terminus' loop, stood the rule's
        # poles on both passes 1-2 m apart along the track, on Barrandov's viaducts 8 km apart along the run, #1174)
        # (not a surveyed pole alone on its arm: it holds this pass's track as it holds the other's, `supports`)
        arm = {s for s, _, (wall, _, _, _, *meta) in sup if len(sides[s]) == 1 and not wall and meta and meta[0].get('sid')}
        own, drop = {}, set()
        for s in sorted(sides):
            x, y, _, _ = rule.route.at(s)
            hx, hy = rule.route.heading(s, 3)
            ci, cj = math.floor(x / cell), math.floor(y / cell)
            if s not in arm and any(qa and abs(qs - s) > PASS and abs((qx - x) * hx + (qy - y) * hy) <= ALONG and abs((qy - y) * hx - (qx - x) * hy) <= BESIDE
                   for i in (ci - 1, ci, ci + 1) for j in (cj - 1, cj, cj + 1) for qx, qy, qs, qa in own.get((i, j), ())):
                drop.add(s)
                continue
            own.setdefault((ci, cj), []).append((x, y, s, len(sides[s]) == 2))

        for s, side, (wall, lat, x, y, *meta) in sup:
            if s in drop:
                continue
            cx, cy, _, _ = rule.route.at(s)
            key, across = (math.floor(cx / cell), math.floor(cy / cell)), len(sides[s]) == 2
            if (cx, cy, ri, across) not in carried.get(key, ()):
                carried.setdefault(key, []).append((cx, cy, ri, across))
            s0, ln, e, rev = next(t for t in reversed(starts) if t[0] <= s)
            pos, sd = (s0 + ln - s, -side) if rev else (s - s0, side)
            m = meta[0] if meta else None
            node = bool(m and m.get('ties'))   # (an air node between poles: Rule.air_nodes, street_node)
            kind = 'wall_rosette' if wall else 'catenary_node' if node else 'catenary_pole'
            if (not m or node) and tubes and any(u <= pos <= v for u, v in tubes[e]):
                continue
            fid = f"{kind}:{m['sid']}" if m and m.get('sid') else f'{kind}:rule:{round(x + ORIGIN[0], 1)},{round(y + ORIGIN[1], 1)}'
            if fid in at:   # (one support at one place: it carries this span too)
                at[fid].setdefault('also', []).append([e, round(pos, 2), sd, round(lat, 3)])
                continue
            at[fid] = {'id': fid, 'kind': kind, 'x': round(x, 3), 'y': round(y, 3),
                       'mount': 'wall' if wall else 'air' if node else 'ground',
                       'source': m['source'] if m else 'rule:placement', 'edge': e, 'span': round(pos, 2), 'side': sd,
                       'lat': round(lat, 3), **({'label': m['label']} if m and m.get('label') else {}),
                       **({'ties': m['ties']} if node else {}), **({'gate': m['gate'], 'ties': [m['across']]} if m and m.get('gate') else {})}
            out.append(at[fid])
    out = fold(out, pts=pts)[0]
    cross(out, pts)
    outer(out, pts)
    one_arm(out, pts)
    styles(out, pts)
    return out


STYLES = ('span', 'arm', 'centre', 'span+arm', 'wall', 'node', 'gate:arch', 'gate:twin', 'gate:portal')
BOTH_WAYS = 90.0   # degrees: a pole's arms leaving farther apart than this reach over tracks on both its sides


def styles(recs, pts, both=BOTH_WAYS):
    """Each support's `style`, what the page draws it as (the maintainer, #1234, 2026-12-15), from the spans it carries
    once one_arm has set them: `span` a pole with span wires only (each to a support across), `arm` a pole with bracket
    arms to its tracks on one side, `centre` a pole with arms over tracks on both sides (farther apart than `both`
    degrees), `span+arm` a pole with both, `wall` a rosette, `node` an air node,
    `gate:arch`, `gate:twin` (two arches side by side) and `gate:portal` a foot of a gate over the tracks (its `gate`, from
    tools/support_fit.py, which goes; its `ties` the other foot), whose span hangs between its legs. A span another support shares is a wire;
    one alone, an arm, unless its track lies farther than ARM, where the page draws no arm. A pole with neither (all its
    spans beyond an arm's reach) is `arm`, a bracket's pole. Returns the count of each."""
    by = {}
    for o in recs:
        for e, m, _, _ in _spans(o):
            by.setdefault((e, m), []).append(o)
    n = dict.fromkeys(STYLES, 0)
    lim = math.radians(both)
    for o in recs:
        if o['kind'] != 'catenary_pole':
            o['style'] = 'wall' if o['kind'] == 'wall_rosette' else 'node'
            n[o['style']] += 1
            continue
        wires, arms = 0, []
        for e, m, _, lat in _spans(o):
            if e is None or m is None:
                continue
            if any(q is not o for q in by.get((e, m), ())):
                wires += 1
            elif (lat or 0.0) <= ARM and len(pts[e]) > 1:
                p = _at(pts[e], m)
                arms.append(math.atan2(p[1] - o['y'], p[0] - o['x']))
        apart = any(abs((a - b + math.pi) % (2 * math.pi) - math.pi) > lim for a in arms for b in arms)
        gate = o.pop('gate', None)
        o['style'] = f'gate:{gate}' if gate and wires else ('span+arm' if arms else 'span') if wires else 'centre' if apart else 'arm'
        n[o['style']] += 1
    return n


def _at(p, m):
    """The point `m` m along the polyline `p`."""
    for a, b in zip(p, p[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        if m <= ln:
            u = m / ln if ln else 0.0
            return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
        m -= ln
    return p[-1]


def one_arm(recs, pts, fan=FAN):
    """How many arms were moved: a support holds the tracks on one side of it by one arm, or by the one wire it has
    there, not by an arm to each side by side at a small angle (the maintainer, #1234). Each span stood where the track
    passes nearest the support (the runs, `fold`, `outer`), so where tracks part, as in a depot's fan or at a switch, one
    pole had arms a few degrees apart: 519 supports with two lines within 45 degrees of each other, 67 after this (the
    rest mostly an arm whose track the line crosses past the arm's reach; 625 arms moved, median 0.09 m along their
    track, at most 6.2 m; a trial on the city's published data, 2026-12-12). Its lines in turn, the wires first
    (a span another anchor shares: their line is the other anchor's) and then its arms nearest track first: an arm
    leaving within `fan` degrees of a line before it is that line, its track held where the line crosses it (`also`'s
    entry moved along the edge, or, where it held its edge at an end, onto the edge going on from there; where the line
    holds that one there already, the arm is that one and goes), unless the line crosses it nearer than TRACK_CLEAR to
    the support or beyond its reach (the wire's other anchor, an arm's ARM). `pts`: the edges' points."""
    import shapely
    lines = [shapely.LineString(p) if len(p) > 1 else None for p in pts]
    by = {}
    for o in recs:
        for e, m, _, _ in _spans(o):
            by.setdefault((e, m), []).append(o)
    # (the edges that go on from an edge's ends: a track parted at a switch's node goes on as the next edge, and the
    # line may cross it there; 2 cm: one node)
    ends = {}
    for e, p in enumerate(pts):
        if len(p) > 1:
            for q in (p[0], p[-1]):
                ends.setdefault((round(q[0], 2), round(q[1], 2)), set()).add(e)
    nxt = [set().union(*(ends.get((round(q[0], 2), round(q[1], 2)), set()) for q in (p[0], p[-1]))) - {e} if len(p) > 1 else set()
           for e, p in enumerate(pts)]
    lim, n = math.radians(fan), 0
    for o in recs:
        sp = _spans(o)
        if len(sp) < 2:
            continue
        items = []
        for i, (e, m, _, lat) in enumerate(sp):
            if e is None or m is None or lines[e] is None:
                continue
            other = [q for q in by.get((e, m), ()) if q is not o]
            if other:
                q = other[0]
                items.append((0, 0.0, i, math.atan2(q['y'] - o['y'], q['x'] - o['x']), math.hypot(q['x'] - o['x'], q['y'] - o['y'])))
            else:
                # (an arm over its edge's end last: the track goes on there as the next edge, which an arm of the same
                # reach may hold a metre on, and that one's line serves both)
                p = lines[e].interpolate(m)
                tail = min(m, lines[e].length - m) <= 1.0
                items.append((1 + tail, lat or 0.0, i, math.atan2(p.y - o['y'], p.x - o['x']), ARM))
        items.sort(key=lambda t: t[:2])
        bases, moved, drop = [], False, set()
        for arm, _, i, th, reach in items:
            base = next((b for b in bases if abs((th - b[0] + math.pi) % (2 * math.pi) - math.pi) <= lim), None)
            if base is None:
                bases.append((th, reach))
                continue
            if not arm:
                continue   # (two wires: each its other anchor's)
            e0 = sp[i][0]
            ray = shapely.LineString([(o['x'], o['y']), (o['x'] + math.cos(base[0]) * base[1], o['y'] + math.sin(base[0]) * base[1])])
            P, was = shapely.Point(o['x'], o['y']), lines[e0].interpolate(sp[i][1])
            hits = []
            # (its own edge, else, where it held it at an end, an edge going on from there: a surveyed pole at Dvorce
            # holding edge 672 in its middle went onto another, and 672 had 48 m with no span)
            at_end = min(sp[i][1], lines[e0].length - sp[i][1]) <= 1.0
            for e in (e0, *(sorted(nxt[e0]) if at_end else ())):
                if lines[e] is None:
                    continue
                hit = lines[e].intersection(ray)
                hits += [(q.distance(was), e, q) for q in ([hit] if hit.geom_type == 'Point' else getattr(hit, 'geoms', []))
                         if q.geom_type == 'Point' and q.distance(P) >= TRACK_CLEAR]
                if hits:
                    break
            if not hits:
                continue
            _, e, q = min(hits, key=lambda t: t[0])
            m2, ln = lines[e].project(q), lines[e].length
            if e == e0 and abs(m2 - sp[i][1]) < 0.01:
                continue   # (on the line already)
            if any(s[0] == e and abs(s[1] - m2) <= CROSS_NEAR for j, s in enumerate(sp) if j != i and j not in drop):
                # (the track, or the one going on, is held on that line there already: this arm is that one, it goes;
                # on its own edge too, where 149 supports held one span twice, #1332)
                drop.add(i)
                moved = True
                n += 1
                continue
            u, v = lines[e].interpolate(max(0.0, m2 - 0.5)), lines[e].interpolate(min(ln, m2 + 0.5))
            hl = math.hypot(v.x - u.x, v.y - u.y) or 1.0
            c = (v.x - u.x) / hl * (o['y'] - q.y) - (v.y - u.y) / hl * (o['x'] - q.x)
            sp[i] = [e, round(m2, 2), 1 if c > 0 else -1, round(abs(c), 3)]
            moved = True
            n += 1
        if moved:
            sp = [s for j, s in enumerate(sp) if j not in drop]
            o['edge'], o['span'], o['side'], o['lat'] = sp[0]
            if len(sp) > 1:
                o['also'] = sp[1:]
            else:
                o.pop('also', None)
    return n


def _spans(o):
    """A record's spans, its own first: [[edge, span, side, lat], ...]."""
    return [[o.get('edge'), o.get('span'), o.get('side'), o.get('lat')], *(list(a) for a in o.get('also') or ())]


def outer(recs, pts, reach=OUTER, near=CROSS_NEAR, same=SAME_TRACK):
    """How many arms were added: a pole between two tracks (a centre pole) carries an arm outwards too, over the track
    on its side away from its own track (`also`, with the pole as its one anchor: the page draws the arm to ARM_PAST m
    past it). Its span or its one arm ran inwards only, and the outer track's hanger hung from nothing: Trojský most's
    poles 147 04 to 08 carried edge 1468 alone, the other track none (src/catenary.js had it for a line's own world,
    #1138; the tiles' records lacked it, #1174). A track within `reach` m of the pole, on the far side of the line from
    the pole to its own track, with no span within `near` m along it, takes one; one arm a track: an edge whose point
    lies within `same` m of a track the pole already serves is that track (at a switch the edges of both ways run
    together, and a pole there took an arm over each, up to 6). `pts`: the edges' points."""
    import shapely
    lines = [shapely.LineString(p) if len(p) > 1 else None for p in pts]
    ids = [e for e, g in enumerate(lines) if g is not None]
    tree = shapely.STRtree([lines[e] for e in ids])
    have = {}
    for o in recs:
        for e, m, _, _ in [[o.get("edge"), o.get("span"), None, None], *(o.get("also") or [])]:
            if e is not None and m is not None:
                have.setdefault(e, []).append(m)
    n = 0
    for o in recs:
        if o.get("kind") != "catenary_pole" or o.get("edge") is None or o.get("span") is None or lines[o["edge"]] is None:
            continue
        P = shapely.Point(o["x"], o["y"])
        own = lines[o["edge"]].interpolate(o["span"])
        vx, vy = own.x - o["x"], own.y - o["y"]   # (inwards: from the pole to its own track)
        mine = {o["edge"], *(a[0] for a in o.get("also") or ())}
        served = [own, *(lines[a[0]].interpolate(a[1]) for a in o.get("also") or () if lines[a[0]] is not None)]
        near_first = sorted(tree.query(P.buffer(reach), predicate="intersects").tolist(), key=lambda k: lines[ids[k]].distance(P))
        for k in near_first:
            e2 = ids[k]
            if e2 in mine:
                continue
            m2 = lines[e2].project(P)
            q = lines[e2].interpolate(m2)
            dx, dy = q.x - o["x"], q.y - o["y"]
            if math.hypot(dx, dy) > reach or dx * vx + dy * vy >= 0:   # (too far, or on the pole's inner side)
                continue
            if any(q.distance(s) < same for s in served):   # (a track it serves already, by another edge)
                continue
            if any(abs(m2 - v) <= near for v in have.get(e2, ())):
                continue
            ln = lines[e2].length
            u, v = lines[e2].interpolate(max(0.0, m2 - 0.5)), lines[e2].interpolate(min(ln, m2 + 0.5))
            hl = math.hypot(v.x - u.x, v.y - u.y) or 1.0
            c = (v.x - u.x) / hl * (o["y"] - q.y) - (v.y - u.y) / hl * (o["x"] - q.x)
            o.setdefault("also", []).append([e2, round(m2, 2), 1 if c > 0 else -1, round(abs(c), 3)])
            have.setdefault(e2, []).append(m2)
            mine.add(e2)
            served.append(q)
            n += 1
    return n


def cross(recs, pts, near=CROSS_NEAR, past=ARM_PAST):
    """How many spans were added: a span over every other track it passes, in place (`also` of its supports). A run's
    span crosses the street, and the run beside it places none where one stands (`free` in city_records), so the span
    was its run's edge's alone: a page reading a route on the other track found no span there (line 9 on its way back
    at Slánská), and the tiles hung no delta over that track's wire. The wire between the two anchors, or a lone
    anchor's arm to `past` m beyond its track, crosses an edge at m: the span is that edge's too there, each anchor on its
    side of it and as far off, unless the edge has a span within `near` m (#1145). `pts`: the edges' points."""
    import shapely
    lines = [shapely.LineString(p) if len(p) > 1 else None for p in pts]
    ids = [e for e, g in enumerate(lines) if g is not None]
    tree = shapely.STRtree([lines[e] for e in ids])
    by, have = {}, {}
    for o in recs:
        for e, m, sd, lat in [[o.get("edge"), o.get("span"), o.get("side"), o.get("lat")], *(o.get("also") or [])]:
            if e is None or m is None:
                continue
            by.setdefault((e, m), []).append((o, sd))
            have.setdefault(e, []).append(m)
    n = 0
    for (e, m), anchors in by.items():
        if lines[e] is None:
            continue
        L, R = next((o for o, sd in anchors if sd > 0), None), next((o for o, sd in anchors if sd < 0), None)
        if L is not None and R is not None:
            seg = shapely.LineString([(L["x"], L["y"]), (R["x"], R["y"])])
        else:
            a = L if L is not None else R
            p = lines[e].interpolate(m)
            dx, dy = p.x - a["x"], p.y - a["y"]
            d = math.hypot(dx, dy)
            if d < 1e-6:
                continue
            seg = shapely.LineString([(a["x"], a["y"]), (p.x + dx / d * past, p.y + dy / d * past)])
        mid = seg.interpolate(0.5, normalized=True)
        for k in tree.query(seg, predicate="intersects").tolist():
            e2 = ids[k]
            if e2 == e:
                continue
            hit = lines[e2].intersection(seg)
            pts2 = [hit] if hit.geom_type == "Point" else [g for g in getattr(hit, "geoms", []) if g.geom_type == "Point"]
            if not pts2:
                continue
            q = min(pts2, key=lambda g: g.distance(mid))
            m2 = lines[e2].project(q)
            if any(abs(m2 - v) <= near for v in have.get(e2, ())):
                continue
            ln = lines[e2].length
            u, v = lines[e2].interpolate(max(0.0, m2 - 0.5)), lines[e2].interpolate(min(ln, m2 + 0.5))
            hl = math.hypot(v.x - u.x, v.y - u.y) or 1.0
            hx, hy = (v.x - u.x) / hl, (v.y - u.y) / hl
            for o, _ in anchors:
                c = hx * (o["y"] - q.y) - hy * (o["x"] - q.x)
                o.setdefault("also", []).append([e2, round(m2, 2), 1 if c > 0 else -1, round(abs(c), 3)])
            have.setdefault(e2, []).append(m2)
            n += 1
    return n


def fold(recs, r=FOLD, far=FOLD_FAR, pts=None):
    """(the records, how many were folded): a rule's support within r m of another support of its kind (surveyed,
    placed by hand, or the rule's for a run before it) is that one: it goes, and the spans it carried hang from the one
    kept (`also`). The runs place their supports apart, and a run beside another stood its own where the other's
    surveyed pole carried only that track: 160 pairs 0.03-1.0 m apart in the city, 107 of two rule's poles, 46 a
    surveyed and a rule's, 7 a placed and a rule's, none of them with spans on one edge (#1145).
    With the edges' points `pts`, one within `far` m is that one too, its spans measured again from the one kept (m
    along, side, m off), unless the kept one would then stand within TRACK_CLEAR m of a track it carries or further than
    ARM from it: two runs between two tracks each stood a pole 2.9 m in from its own, 1-3 m apart, where one centre
    pole carries both (68 pairs within 2 m, 130 within 3 m, #1234). Where the one kept cannot carry the other's spans, a
    rule's pole may be the other way round: the later one is kept and carries both. And where either already carries a
    span past ARM, it holds that track by a cross-span, which holds the other's tracks as far, FOLD_FAR more: the depot
    fans' runs stood cross-span poles 1-3 m apart with spans to 28 m off. With both, the 25 pairs with a rule's pole
    left within 3 m fold, and no edge loses a support between its ends (#1234)."""
    import shapely
    lines = {}

    def line(e):
        if e not in lines:
            lines[e] = shapely.LineString(pts[e]) if pts is not None and e is not None and len(pts[e]) > 1 else None
        return lines[e]

    def again(p, spans, arm=ARM):    # (the spans measured from p, or None where p cannot carry one)
        out = []
        for e, _, _, _ in spans:
            g = line(e)
            if g is None:
                return None
            P = shapely.Point(p['x'], p['y'])
            m = g.project(P)
            q, a, b = g.interpolate(m), g.interpolate(max(0.0, m - 0.5)), g.interpolate(min(g.length, m + 0.5))
            lat = q.distance(P)
            if not TRACK_CLEAR <= lat <= arm:
                return None
            left = (b.x - a.x) * (p['y'] - q.y) - (b.y - a.y) * (p['x'] - q.x) > 0
            out.append([e, round(m, 2), 1 if left else -1, round(lat, 3)])
        return out
    def spans_of(o):
        return [[o['edge'], o['span'], o['side'], o['lat']], *(o.get('also') or [])]

    def arm(o, p):    # (a pole holding a track beyond the arm does so by a cross-span: it holds the other's as far)
        most = max((s[3] or 0.0) for q in (o, p) for s in spans_of(q))
        return ARM if most <= ARM else most + far
    reach = far if pts is not None else r
    cells, gone, n = {}, set(), 0
    for k, o in sorted(enumerate(recs), key=lambda t: t[1]['source'] == 'rule:placement'):   # (stable: the runs' order)
        i, j = math.floor(o['x'] / reach), math.floor(o['y'] / reach)
        if o['source'] == 'rule:placement':
            near = sorted(((math.hypot(recs[q]['x'] - o['x'], recs[q]['y'] - o['y']), q) for di in (-1, 0, 1)
                           for dj in (-1, 0, 1) for q in cells.get((o['kind'], i + di, j + dj), ())
                           if math.hypot(recs[q]['x'] - o['x'], recs[q]['y'] - o['y']) <= reach), key=lambda t: t[0])
            spans = spans_of(o)
            for d, q in near:
                p = recs[q]
                if d <= r:
                    carried = spans
                else:
                    carried = again(p, spans, arm(o, p))
                if carried is not None:
                    p.setdefault('also', []).extend(carried)
                    gone.add(k)
                    n += 1
                    break
                if p['source'] != 'rule:placement':
                    continue
                back = again(o, spans_of(p), arm(o, p))   # (the other way round: o kept, carrying p's spans)
                if back is not None:
                    o.setdefault('also', []).extend(back)
                    gone.add(q)
                    cells[(p['kind'], math.floor(p['x'] / reach), math.floor(p['y'] / reach))].remove(q)
                    n += 1
                    break
            if k in gone:
                continue
        cells.setdefault((o['kind'], i, j), []).append(k)
    return [o for k, o in enumerate(recs) if k not in gone], n


def main(argv=None):
    line_id = (argv or sys.argv[1:] or ['17'])[0]
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    line = json.load(open(os.path.join(ROOT, 'data', f'line{line_id}.json'), encoding='utf-8'))
    gp = os.path.join(ROOT, 'data', 'city.geo.json')   # (the city's walls: a line's own file went, #1145)
    walls = json.load(open(gp, encoding='utf-8')).get('walls', []) if os.path.exists(gp) else []
    recs = records(line, walls)
    print(f"line {line_id}: {sum(o['kind'] == 'catenary_pole' for o in recs)} poles, {sum(o['kind'] == 'wall_rosette' for o in recs)} rosettes "
          f"over {len({o['span'] for o in recs})} spans")
    for o in recs[:4]:
        print(o)


if __name__ == '__main__':
    main()
