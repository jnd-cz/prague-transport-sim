# SPDX-License-Identifier: AGPL-3.0-or-later
"""The carriageway's division for the city (#556; step 1 of docs/decisions/2026-12-10-city-traffic.md §8): at stations
along every road edge of data/city.roads.json open to cars or buses, the strips from kerb to kerb: driving lanes with
widths, the tram space and its kind, parking strips nobody drives on, cycle and bus lanes, shoulders.

    python -P -E tools/carriageway.py                     # data/city.carriageway.json and its counts
    python -P -E tools/carriageway.py --box x0,y0,x1,y1   # the edges with a station in the box only (a day's try)
    python -P -E tools/carriageway.py --no-write --json OUT   # the counts alone
    python -P -E tools/carriageway.py --sample            # reports/review/carriageway.json, the calibration set
    python -P -E tools/carriageway.py --score [--reviews reports/reviews]   # the rules' score per answer and class

The rules are profily-ulic's (docs/research/profily-ulic/rules.md, MIT, (c) 2026 Bára Soukupová: its order of the
division and its numbers), on our data and along the street, not at one cut:

1. **Stations** every STATION m along each edge's line; across each, a line ACROSS m either side (offsets in m,
   positive to the right of the edge's direction a to b).
2. **The extent** (`reach`): the street surface's road cells (data/city.streets.bin, 0.5 m: the survey's road, tram and
   parking areas; none on a platform data/truth.json gives, `given_platforms`) across the station, the run of them under
   the edge's line. A median or island of the survey
   (data/city.dtm.json) beside a two-way edge with no other road's line beyond it is inside the carriageway, a strip
   of its own. Another road edge's line in the same run (a street OSM maps as two) shares it: the run is cut half way
   between them, or at the middle of the tracks between them. The survey's tram areas (a separate bed) cut it at their
   edge. Along the edge a kerb that leaves its neighbours' median by over MOUTH m takes the median: a junction's mouth
   does not widen a street. A station with no road cell under it (a bridge, a tunnel, outside the surface) and an edge
   inside a junction (`inner_edge`: between two nodes of one of the roads file's junctions, under INNER_OWN m) keep
   OSM's line, its lanes and the class's width (SRC, a letter a station in the edge's `src`).
3. **Parking** at each kerb, the first source that says so: the survey's parking area in the run (a bay), TSK's
   sections and reserved stalls (raw/ipr-layers, the polygon's reach across the station), OSM's parking areas, OSM's
   `parking:<side>` tags, (not within JUNCTION_CLEAR m of a junction's end of the edge). The estimate by § 25 of act
   361/2000 (`estimate`: a residential or unclassified street outside the paid zones with 3 m left per direction and
   3.5 m to a rail, at a kerb with a sidewalk) is written and not applied (ESTIMATE_HOLDS: it was right at two of its
   ten sampled stations). On a car park's aisle (the edge's line runs through a parking area of the survey, or OSM
   tags the way service=parking_aisle) a lane is AISLE_LANE m at most and what is left beside the lanes is its
   stalls (`lot_parking`). A strip leaves MIN_LANE m to drive on.
   **A bus bay** (`with_bays`, #1298): at the kerb where a stop of the timetable's buses has its post
   (raw/PID_GTFS.zip, `bus_stops`; the stations BAY_BACK m before the post and BAY_ON past it, the way its buses
   run) and no other source gives a strip, a strip BAY m wide whose source is `bus stop`, where the carriageway
   leaves BAY_ROOM m beside its lanes at their widest: a stop in the lane has none. Neither the survey nor TSK draws
   a bay (Ohrada's is plain road in both) and OSM tags `bus_bay` on 21 ways of the city.
4. **The tram space**: each of the track graph's axes in the share, not on a separate bed, ± TRAM_HALF m (data/truth.json
   `carriageway.tramHalf`, the maintainer's word); spaces under MIN_LANE m apart are one. A two-way edge's directions
   part at its middle.
5. **Cycle lanes** (the roads file's `cyc`: a painted lane, a contraflow lane, a dashed strip cars may run over) CYCLE m
   at their direction's kerb. The dashed strip (OSM's `soft_lane`) stands where a full one has no room: it is made where
   each car lane beside it keeps SOFT_LANE m, and takes no lane away.
6. **Driving lanes** per direction: OSM's count (one where it tags none), at most as many as fit beside the tram space
   at MIN_LANE m (one, narrow, from BESIDE_MIN m); a two-way carriageway with under SINGLE m to drive on and no track is one lane used both ways
   (direction 0); what does not fit drives on the rails (one lane a direction; the rest is counted as dropped). An
   edge has one count per direction from end to end: its stations' most common. A lane is an even share of its band,
   at most the class's cap (`cap`: 3.75 m on TSK's MK I, a motorway or a trunk; 4.5 m on residential, unclassified
   and service roads; else 4 m); what is left, from SHOULDER m, is a shoulder at the kerb. Bus lanes: OSM's
   `bus:lanes` / `psv:lanes` where `designated`, `busway:<side>=lane`, a busway.
   **A street that was read** (`Read`, raw/street-reading/readings.json.gz: the tram routes' streets, tools/street_reading.py)
   is divided as read, whatever the rules above say, within the station's share and with OSM's direction on a one-way street
   (`as_read` has where a reading does not hold and `along_read` what an edge makes of its stations' readings: one count of
   lanes along it, or, with --turn-lanes, one more count where lanes begin before its junction, `pocket`; the counts say how often each). Two readers who differ in the lanes leave the rules'.
   **The tram's kind** at a station: `bed` (a separate bed beside the carriageway), `reserved` (every lane fits beside
   the space), `shared` (a lane on the rails), else none.
7. **Along the edge**: a direction's lane is on the rails or beside them as most of the stations round it
   (`ride_along`); a side with no kerb within the cast (a mouth wider than it, a square) takes the edge's kerb.
8. **The paint** (`repaint`, where raw/lane-marks/ has the photo's reading: tools/lane_marks.py): the lanes' edges go
   onto the painted lines seen at the station, a strip's edge beside a line with them; the paint adds a lane only
   between two lines and takes none away. Which boundary of the lanes a line is, is told along the edge
   (`line_roles`: the same line at every station it is seen at; a line seen at one station alone is not read).
9. **A lane keeps its place** (`settle`): each run of stations with the same lanes is laid along the edge, a painted
   station's lanes carried to those CARRY stations either way and eased into the station's own over EASE more, the
   others the median of their neighbours.
   A station under a level over the road (the survey's areas of level 1 and up: a bridge's deck) is read as any
   other but is `under`: the photo shows the deck, so it is neither read for paint nor sampled.

**The file** (data/city.carriageway.json, the build's own: tools/city_lanes.py reads it for data/city.lanes.json,
#1188; the page loads it only for the F8 overlay): `roads` the road graph's build, `station` m, `kinds`, `sources` (a
parking strip's), `tram`, `srcs`, `edges`: per edge `e` its index, `n` stations, `src` a letter a station (s the
survey's carriageway, the others OSM's line: o no carriageway under it, x outside the street surface, b a bridge or a
tunnel, j inside a junction), `tram` a digit a station (TRAM), `kerb` [left, right] cm a station (null without the
survey), `strips`: [kind, direction (1 a to b, -1 back, 0 none; a driving lane's 0: used both ways), number from the driver's left (for parking and
shoulders the side: -1 left, 1 right, 0 inside), [left edge cm a station], [right edge cm], extra] where extra is a
parking strip's source a station (a digit of `sources`, `-` none), a driving lane's `1` where it is on the rails and a
bus lane's `t` where taxis may use it; a parking strip has a seventh, its orientation a station (p parallel, a angled,
r perpendicular: TSK states none, so its sections' is orient_tsk's from their depth and length per stall); a strip
absent at a station has null there. An edge with a station divided as read has `read`, a digit a station: 2 as its picture
was read, 1 so with half the weight (a guessed edge, deep shade, a very wide lane), 0 by the rules.

**The calibration** (--sample; AGENTS.md: calibrate before it holds): stations in classes by the rule that decided them
(the tram's kind, the parking's source, how the lanes fit), tools/review_rule.py's sample of each drawn on the city's
page with every strip at its width over the orthophoto; the answers `right`, `lane count wrong`, `parking wrong`,
`width off`, `tram kind wrong`. --score counts them per class: the share right is the rule's score, and each later
change is measured on the same cards.
"""
import argparse
import gzip
import json
import math
import os
import sys
import time
import zlib
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "data", "city.carriageway.json")
SET = os.path.join(ROOT, "reports", "review", "carriageway.json")
ISSUE = 556
STATION = 10.0      # m between stations
ACROSS = 20.0       # m either side the carriageway is looked for
STEP = 0.25         # m between the cells read across (half the surface's grid)
NEAR = 1.0          # m: the edge's line lies on the carriageway when a road cell is this near it
OFF_LINE = 3.0      # m: else the run this near it is its carriageway (OSM's line drawn beside it, or on an island)
PLATFORM_HALF = 1.5  # m either side of a platform OSM draws as a line (a stand-in strip is 2.6 m wide, tools/stop_platform.py)
ISLAND = 4.0        # m: the widest median or island inside one carriageway
PARALLEL = math.cos(math.radians(35))   # another line across a station runs along the street within this
MOUTH = 1.5         # m: a kerb this far from its neighbours' median takes the median (a junction's mouth, a driveway)
WINDOW = 5          # stations of that median
MIN_LANE = 2.5      # m: the narrowest lane that counts as fitting (rules.md 2)
INNER_OWN = 25.0    # m: an edge between two nodes of one junction from this long has a carriageway of its own
SINGLE = 2 * MIN_LANE   # m: a two-way carriageway with less than this to drive on is one lane used both ways (two
# lanes do not fit; read on the orthophoto, 2026-12-10: all ten sampled streets of 2.4-4.8 m are one-lane roads)
AISLE_LANE = 3.0    # m: the widest lane of a car park's aisle (read on the orthophoto, 2026-12-10: aisles of about 6 m
# between stalls 5 m deep, where the class's 4.5 m a lane left the stalls 3 m)
JUNCTION_CLEAR = 8.0   # m from an edge's end at a junction: no parking there by OSM's tag alone (§ 27: 5 m from a
# junction's edge; the tag is the whole way's, and two of the sample's ten such strips lay across a junction's mouth)
ESTIMATE_HOLDS = False   # § 25's estimate is not applied: of its ten sampled stations read on the orthophoto
# (2026-12-10) two were right, six wrong (a junction's mouth, the other kerb's cars, a turning lane), two unreadable
TRAM_HALF = 1.75    # m: a track's space either side of its axis (data/truth.json carriageway.tramHalf)
RIDE_MIN = 2.0      # m: the narrowest lane kept beside the rails where the edge's stations round it have theirs there
BESIDE_MIN = 2.0    # m beside the tram's space: one lane fits there, narrow (the maintainer, 2026-12-13: Zborovská has
# two narrow car lanes beside the tracks in the middle, where 2.1 to 2.55 m is left; the space's TRAM_HALF holds the
# tram's own clearance, a car is 1.8 m wide)
RIDE_ROUND = 3      # stations either way whose lanes say whether a station's are on the rails
SHOULDER = 1.0      # m: what is left beside the lanes is a shoulder from this (rules.md 7)
CYCLE = 1.5         # m: a painted cycle lane (rules.md 3)
SOFT_LANE = 2.2     # m: the narrowest car lane beside a dashed cycle strip (2.35 and 2.65 m read on the orthophoto, #556)
PARK_MIN = 1.0      # m: a parking strip narrower than this in the carriageway is cars on the kerb: no strip
BAY = 3.0           # m: a bus bay's strip at its kerb (a bus is 2.55 m wide; Ohrada's bay is 3.4 m on the photo)
BAY_ROOM = 2.5      # m left beside the lanes at their widest: from this a bus stop's kerb has a bay
BAY_LANE = 3.25     # m: the lane kept beside a bay
BAY_BACK, BAY_ON = 30.0, 10.0   # m of bay before the stop's post (where the bus's front stands) and past it
BAY_NEAR = 20.0     # m from a road edge's line: a stop's post further off is not that road's
BAY_KERB = (-3.0, 6.0)   # m from the kerb outwards within which a stop's post is at that kerb
PARK_TAG = {"parallel": 2.0, "diagonal": 4.0, "perpendicular": 5.0}   # m by OSM's orientation; untagged: parallel
PARK_REACH = 0.75   # m: a parking polygon ending this near the kerb reaches it
LAW_LANE = 3.0      # m a direction a parked car leaves free (§ 25 para. 3)
LAW_RAIL = 3.5      # m from a parked car to the nearest rail (§ 25 para. 2)
RAIL = 0.7175       # m: a rail from its track's axis (1,435 mm gauge)
LAW_PARK = 2.0      # m: the estimate's parallel strip
ZONE = 150.0        # m: a station this near one of TSK's sections is in a paid zone (TSK surveyed its parking)
SIDEWALK = 3.0      # m beyond a kerb within which a sidewalk makes it an outer kerb
TSK_NEAR = 12.0     # m: TSK's street section this near a station, along the street, gives its class
CAP = {"motorway": 3.75, "trunk": 3.75, "residential": 4.5, "unclassified": 4.5, "service": 4.5, "living_street": 4.5,
       "road": 4.5}
CAP_ELSE = 4.0
CAP_MK1 = 3.75
# m a lane by OSM class where the survey is not read (tools/bench/city_lanes.py LANE_W)
LANE_W = {"motorway": 3.5, "trunk": 3.5, "primary": 3.25, "secondary": 3.25, "tertiary": 3.0, "busway": 3.5}
LANE_DEFAULT = 2.75
# the photo's painted lines (tools/lane_marks.py; `repaint`)
PAINT_RUN = 2       # stations in a row a painted line is seen at before a lane's edge goes by it
PAINT_STRONG = 0.6  # and its presence times those stations (five at most) at least: a faint mark needs a longer line
PAINT_KERB = 0.45   # m: a mark this near a kerb or a strip's edge is that edge's own (kerb stones, an edge line)
PAINT_RAIL = 0.3    # m: a mark this near a rail is the rail
PAINT_SNAP = 0.7    # m: the edge of a parking strip, a cycle lane or the tram's space this near a mark is that line
PAINT_MERGE = 0.6   # m: marks nearer than this are one line (a double line): the stronger's place
PAINT_NARROW = 2.3  # m: a painted gap narrower than this is no lane (rules.md, lane markings: under 2.3 m the rules stay)
CARRY = 5           # stations a painted station's lanes are carried along the edge, to those with no paint of their own
EASE = 4            # stations past those over which the painted lanes give way to the station's own, a share each
SETTLE = 5          # stations: a lane's edge with no paint near is the median of this many round it, then the mean of three
PAINT_WIDE = 6.0    # m: a painted gap wider than this a lane is not one lane's: the lanes keep the class's cap
PAINT_CHAIN = 1.0   # m: a painted line this near where it was last seen along the edge is the same line (two lanes' lines
                    # lie PAINT_NARROW apart at least; an edge's own line bends this far in a station on a curve)
PAINT_GAP = 5       # stations a line may go unseen and be the same line still (cars, a shadow, a crossing)
PAINT_OUT = 1.9     # m: a line this far outside the rules' lanes (half a lane at the widest cap) is not their edge
ARROW = (1.1, 2.4)  # m from a line to an arrow in the middle of the lane beside it (a cycle lane's sign lies nearer)
ARROW_ON = 4.6      # m at most from that arrow to the next lane's (PAINT_NARROW at least)
ARROWS_READ = False  # the reading's arrows are not used: tools/lane_marks.py's BLOB marks are mostly not arrows (a
                     # sample of 12 stations on the photo, 2026-12-12: 2 of 10 were a symbol of paint, the rest pale
                     # cars, a lorry, hatching's bars, a lamp's light; 2 of a station's 3 arrows not found)
KINDS = ("drive", "bus", "cycle", "parking", "shoulder", "tram", "median")
SOURCES = ("survey", "tsk", "osm area", "osm tag", "estimate", "bus stop", "read")
BAY_SRC = SOURCES.index("bus stop")
READ_SRC = SOURCES.index("read")
TRAM = ("none", "bed", "reserved", "shared")
# a parking strip's orientation (its letter in the file); a strip's `extra` in the division is source + 10 * orientation
ORIENT = ("unknown", "parallel", "angled", "perpendicular")
ORIENT_LETTER = "-par"
# a station's source, a letter in the edge's `src`
SRC = {"s": "the survey's carriageway", "o": "OSM's line: no carriageway under it on the street surface",
       "x": "OSM's line: outside the street surface", "b": "OSM's line: a bridge or a tunnel", "j": "OSM's line: inside a junction"}
ESTIMATE = {"residential", "unclassified"}
TSK_PARKING = ("DOP_CUR_DOP_ZPS_USEKY_P", "DOP_CUR_DOP_ZPS_ZAS_P", "DOP_CUR_DOP_ZPS_SPEC_P", "DOP_CUR_DOP_ZPS_ZTP_SDR_P",
               "DOP_CUR_DOP_ZPS_ZTP_RZ_P")
TSK_CLASS = "DOP_CUR_DOP_TSK_ULICUSPAKOM_L"
ANSWERS = ("right", "lane count wrong", "parking wrong", "width off", "tram kind wrong", "unsure")
COLORS = {"drive": "#e8e8e8", "rails": "#ff5a36", "bus": "#ffb000", "cycle": "#3ad15b", "parking": "#3e9dff",
          "shoulder": "#8a8f98", "tram": "#c04bff", "median": "#2f6f3a"}
# on a close-up a reading goes by (picture): a lane's and a shoulder's outline in colours no road mark has
READ_COLORS = {"drive": "#ff00ff", "shoulder": "#ff9600", "parking": "#00ebff"}


# ---------------------------------------------------------------------------------------------------------------------
# the division of one station: plain numbers in, strips out (tools/test_carriageway.py)

def src_of(extra):
    """A parking strip's source (SOURCES' index) from its `extra`."""
    return extra % 10


def orient_of(extra):
    """A parking strip's orientation (ORIENT's index) from its `extra`."""
    return extra // 10


def orient_by_depth(depth):
    """The orientation of parking `depth` m deep where no stall count says (rules.md: to 3.2 m parallel, to 4.6 m
    angled, deeper perpendicular)."""
    return 1 if depth <= 3.2 else 2 if depth <= 4.6 else 3


def orient_tsk(area, length, stalls):
    """The orientation of one of TSK's sections from its mean depth (area / length) and its length per stall
    (rules.md, profily-ulic's orientFromStalls): from 4.9 m deep perpendicular, under 3 m parallel, between them by
    the stalls: under 3.4 m each perpendicular, to 4.8 m angled, longer parallel. TSK states no orientation."""
    depth = area / length if length > 0 else 0.0
    if depth >= 4.9:
        return 3
    if depth < 3.0:
        return 1
    if not stalls:
        return orient_by_depth(depth)
    per = length / stalls
    return 3 if per < 3.4 else 2 if per < 4.8 else 1


def cap(cls, mk=0):
    """The widest lane of a road of OSM's class `cls`, TSK's class `mk` (1 to 4, 0 none)."""
    c = cls.replace("_link", "")
    return CAP_MK1 if mk == 1 else CAP.get(c, CAP_ELSE)


def tram_spaces(tracks, lo, hi):
    """The tram spaces of track axes at offsets `tracks`, cut to [lo, hi]: [(from, to, [axes])], those under MIN_LANE
    apart as one."""
    out = []
    for t in sorted(tracks):
        a, b = t - TRAM_HALF, t + TRAM_HALF
        if out and a - out[-1][1] < MIN_LANE:
            out[-1] = (out[-1][0], b, out[-1][2] + [t])
        else:
            out.append((a, b, [t]))
    return [(max(a, lo), min(b, hi), ts) for a, b, ts in out if min(b, hi) - max(a, lo) > 0.05]


def estimate(cls, oneway, width, tracks, lo, hi, kerb, sidewalk, zone):
    """§ 25's estimate of parallel parking on a carriageway [lo, hi] no source says anything of: (left, right) strip
    widths. `kerb` and `sidewalk`: per side whether the share ends at a kerb and has a sidewalk beyond it."""
    if cls not in ESTIMATE or zone:
        return 0.0, 0.0
    one, both = ((LAW_LANE + LAW_PARK, LAW_LANE + 2 * LAW_PARK) if oneway else
                 (2 * LAW_LANE + LAW_PARK, 2 * LAW_LANE + 2 * LAW_PARK))
    ok = []
    for side, edge in ((0, lo), (1, hi)):
        inner = edge + LAW_PARK if side == 0 else edge - LAW_PARK
        clear = all(abs(inner - t) - RAIL >= LAW_RAIL for t in tracks)
        ok.append(bool(kerb[side] and sidewalk[side] and clear))
    if width >= both and all(ok):
        return LAW_PARK, LAW_PARK
    if width >= one and any(ok):   # one side: the right-hand one where both would do (a driver parks on the right)
        return (0.0, LAW_PARK) if ok[1] else (LAW_PARK, 0.0)
    return 0.0, 0.0


def divide(lo, hi, tracks, oneway, lanes, widest, park=((0.0, None), (0.0, None)), cyc=(0, 0), kerb=(True, True),
           bed=False, force=None, inner=(), ride=None):
    """One station's strips on its edge's share [lo, hi] of the carriageway.

    tracks: the track axes' offsets in the share (not on a separate bed); oneway: 1, -1 or 0; lanes: OSM's (a to b,
    back), 0 not tagged; widest: the lane cap; park: (left, right) each (width m, source); cyc: (a to b, back) the
    roads file's cycle lane kind; kerb: (left, right) whether the share ends at a kerb (not at another road's half or
    a track's middle); bed: a separate bed lies beside the share; force: {direction: lanes} the edge's count; inner: [(from, to,
    source)] parking inside the carriageway, away from its kerbs (a row between two carriageways); ride: {direction:
    True its lanes on the rails here, False beside them} as the edge's stations round this one have them (`ride_along`:
    a band beside the rails a cell either side of MIN_LANE put a lane on the rails at every other station); beside
    them only where RIDE_MIN m is there.
    Returns {"strips": [(kind, direction, number, from, to, extra)], "tram": TRAM's index, "fit": {direction: lanes
    that fit}, "dropped": lanes OSM counts that have no place, "narrow": a lane under MIN_LANE}."""
    strips, a0, b0 = [], lo, hi
    for side, (w, src) in ((-1, park[0]), (1, park[1])):
        w = min(w, max(0.0, (b0 - a0) - MIN_LANE)) if w else 0.0   # (one lane is left: a two-way street's both ways)
        if w >= PARK_MIN:
            if side < 0:
                strips.append(("parking", 0, -1, a0, a0 + w, src))
                a0 += w
            else:
                strips.append(("parking", 0, 1, b0 - w, b0, src))
                b0 -= w
    kerb = (kerb[0], kerb[1])
    spaces = tram_spaces(tracks, a0, b0)
    for k, (a, b, _) in enumerate(spaces):
        strips.append(("tram", 0, k, a, b, None))
    rows = []
    for a, b, src in sorted(inner):   # (not over a tram space or another row)
        a, b = max(a, a0), min(b, b0)
        if b - a >= PARK_MIN and not any(a < sb and sa < b for sa, sb, _ in spaces) and not any(a < y and x < b for x, y in rows):
            rows.append((a, b))
            strips.append(("parking", 0, 0, a, b, src))
    if force is not None and 0 in force and (oneway or spaces):   # (the edge is one lane both ways; a track here
        force = {1: 1, -1: 1}                                      # parts the directions all the same)
    single = not oneway and not spaces and (0 in force if force is not None else b0 - a0 < SINGLE)
    dirs = (0,) if single else (oneway,) if oneway else (1, -1)
    want = {d: max(1, (lanes[0] if d > 0 else lanes[1]) or (lanes[0] if oneway else 0)) if d else 1 for d in dirs}
    if single:   # one lane for both directions (direction 0)
        zones = {0: (a0, b0)}
    elif oneway:
        zones = {oneway: (a0, b0)}
    elif spaces:
        g = min(spaces, key=lambda s: abs((s[0] + s[1]) / 2))
        mid = (g[0] + g[1]) / 2
        zones = {1: (mid, b0), -1: (a0, mid)}
    else:
        n = force or want
        mid = a0 + (b0 - a0) * n[-1] / (n[1] + n[-1])
        for a, b in rows:   # (a row of parking in the middle parts the directions)
            if a - 0.5 <= mid <= b + 0.5 or (len(rows) == 1 and a > a0 + MIN_LANE and b < b0 - MIN_LANE):
                mid = (a + b) / 2
        zones = {1: (mid, b0), -1: (a0, mid)}
    fit, dropped, narrow, on_rails = {}, 0, False, False
    for d in dirs:
        za, zb = zones[d]
        # the free bands of the zone and its parts of the tram spaces; a band's end at the share's kerb takes the shoulder
        cuts = sorted((max(a, za), min(b, zb), ts) for a, b, ts in spaces if min(b, zb) - max(a, za) > 0.05)
        blocks = sorted([(a, b) for a, b, _ in cuts] + [(max(a, za), min(b, zb)) for a, b in rows if min(b, zb) - max(a, za) > 0.05])
        bands, x = [], za
        for a, b in blocks:
            if a - x > 0.05:
                bands.append([x, a])
            x = b
        if zb - x > 0.05:
            bands.append([x, zb])
        # the cycle lane at its direction's kerb (a contraflow lane: the kerb its riders keep to, the other one)
        kind = cyc[0 if d > 0 else 1] if d else 0
        took = {}   # a band's end the cycle lane took: (band, end) -> its strip's index
        if oneway and not kind and cyc[1 if d > 0 else 0] == 5:
            kind, c_side = 5, -d
        else:
            c_side = d
        soft = {}   # the band a dashed strip was cut from -> the car lanes it keeps
        if kind in (1, 5, 6) and bands:
            bnd = bands[-1] if c_side > 0 else bands[0]
            at_kerb = (bnd[1] >= b0 - 0.05 and kerb[1]) if c_side > 0 else (bnd[0] <= a0 + 0.05 and kerb[0])
            wide = bnd[1] - bnd[0]
            k = max(1, min(int((wide + 0.01) / MIN_LANE), (force or want)[d]))
            if at_kerb and (wide - CYCLE >= k * SOFT_LANE if kind == 6 else wide - CYCLE >= MIN_LANE):
                if kind == 6:
                    soft[len(bands) - 1 if c_side > 0 else 0] = k
                if c_side > 0:
                    took[(len(bands) - 1, 1)] = len(strips)
                    strips.append(("cycle", d if kind != 5 else -d, 1, bnd[1] - CYCLE, bnd[1], None))
                    bnd[1] -= CYCLE
                else:
                    took[(0, 0)] = len(strips)
                    strips.append(("cycle", d if kind != 5 else -d, -1, bnd[0], bnd[0] + CYCLE, None))
                    bnd[0] += CYCLE
        room = [int((b - a + 0.01) / MIN_LANE) for a, b in bands]
        if cuts:   # (beside the tram's space a narrow lane fits: BESIDE_MIN)
            room = [max(r, int(b - a + 0.01 >= BESIDE_MIN)) for r, (a, b) in zip(room, bands)]
        room = [max(r, soft.get(i, 0)) for i, r in enumerate(room)]
        n = (force or want)[d]
        take = [0] * len(bands)
        told = (ride or {}).get(d) if cuts else None
        if told is not True:
            for i in sorted(range(len(bands)), key=lambda i: -(bands[i][1] - bands[i][0])):
                take[i] = min(room[i], n - sum(take))
            if told is False and n - sum(take) and bands:
                i = max(range(len(bands)), key=lambda i: bands[i][1] - bands[i][0])
                if (bands[i][1] - bands[i][0]) / (take[i] + n - sum(take)) >= RIDE_MIN:
                    take[i] += n - sum(take)
        rails = n - sum(take)
        placed = []   # (from, to, on the rails)
        if rails and cuts:
            if not force:   # one lane on the rails; OSM's others have no place
                dropped += rails - 1
                rails = 1
            # the space's part nearest the zone's free band (the track a car of this direction drives on)
            part = max(cuts, key=lambda c: c[1] - c[0])
            axes = [t for t in part[2] if part[0] - 0.05 <= t <= part[1] + 0.05]
            if rails == 1 and axes:
                t = max(axes) if d > 0 else min(axes)
                w = min(MIN_LANE + 0.5, part[1] - part[0])
                a = min(max(t - w / 2, part[0]), part[1] - w)
                placed.append((a, a + w, True))
            else:
                w = (part[1] - part[0]) / rails
                placed += [(part[0] + i * w, part[0] + (i + 1) * w, True) for i in range(rails)]
            on_rails = True
        elif rails:   # no tracks to share: the lanes that do not fit
            if force or not sum(take):
                i = max(range(len(bands)), key=lambda i: bands[i][1] - bands[i][0]) if bands else None
                if i is None:
                    bands, take, i = [[za, zb]], [0], 0
                take[i] += rails if force else 1
                dropped += 0 if force else rails - 1
                narrow = True
            else:
                dropped += rails
        fit[d] = sum(take) + sum(1 for p in placed if p[2])
        for bi, ((a, b), k) in enumerate(zip(bands, take)):
            if not k:
                if b - a >= SHOULDER:
                    side = 1 if b >= b0 - 0.05 else -1 if a <= a0 + 0.05 else 0
                    strips.append(("shoulder", 0, side, a, b, None))
                continue
            w = min(widest, (b - a) / k)
            rest = (b - a) - k * w
            # (a band's end is at the share's limit also where the cycle lane lies between: the shoulder goes outside it)
            at_lim = [e for e, at in ((0, a <= a0 + 0.05 or (bi, 0) in took), (1, b >= b0 - 0.05 or (bi, 1) in took)) if at]
            ends = [e for e in at_lim if kerb[e]] or at_lim   # (at a kerb first; else at the share's own limit)
            if rest >= SHOULDER and ends:
                each = rest / len(ends)
                for e in ends:
                    c = took.get((bi, e))
                    shift = CYCLE if c is not None else 0.0
                    if e == 0:
                        strips.append(("shoulder", 0, -1, a - shift, a - shift + each, None))
                        if c is not None:
                            strips[c] = strips[c][:3] + (a - shift + each, a + each) + strips[c][5:]
                        a += each
                    else:
                        strips.append(("shoulder", 0, 1, b + shift - each, b + shift, None))
                        if c is not None:
                            strips[c] = strips[c][:3] + (b - each, b + shift - each) + strips[c][5:]
                        b -= each
            w = (b - a) / k
            if w < MIN_LANE - 0.01:
                narrow = True
            placed += [(a + i * w, a + (i + 1) * w, False) for i in range(k)]
        placed.sort(key=lambda p: p[0] * d)   # from the driver's left
        for i, (a, b, r) in enumerate(placed):
            strips.append(("drive", d, i, a, b, "1" if r else None))
    tram = 3 if on_rails else 2 if spaces else 1 if bed else 0
    return {"strips": strips, "tram": tram, "fit": fit, "dropped": dropped, "narrow": narrow}


def on_line(cls, oneway, lanes, count=None):
    """The lanes about OSM's line where the survey has no carriageway: [("drive", direction, number, from, to, None)],
    each the class's width (tools/bench/city_lanes.py lanes_of)."""
    w = LANE_W.get(cls.replace("_link", ""), LANE_DEFAULT)
    out = []
    if count and 0 in count and not oneway:   # (the edge's surveyed stations are one lane for both ways)
        return [("drive", 0, 0, -w / 2, w / 2, None)]
    if oneway:
        n = (count or {}).get(oneway) or max(1, (lanes[0] if oneway > 0 else lanes[1]) or lanes[0])
        xs = sorted(((i - n / 2) * w for i in range(n)), key=lambda a: a * oneway)
        return [("drive", oneway, i, a, a + w, None) for i, a in enumerate(xs)]
    for d, tagged in ((1, lanes[0]), (-1, lanes[1])):
        n = (count or {}).get(d) or max(1, tagged)
        for i in range(n):
            a = i * w if d > 0 else -(i + 1) * w
            out.append(("drive", d, i, a, a + w, None))
    return out


def paint_lines(marks, lo, hi, kerb, tracks):
    """The offsets of the painted lines a lane's edge may go by, of a station's marks [(offset, presence, width,
    run)]: seen at PAINT_RUN stations in a row and PAINT_STRONG, not a rail, not at a kerb; marks under PAINT_MERGE
    apart are one."""
    rails = [t + sg * RAIL for t in tracks for sg in (-1, 1)]
    ms = sorted((m[0], m[1] * min(m[3], 5)) for m in marks if m[3] >= PAINT_RUN
                and (m[1] * min(m[3], 5) >= PAINT_STRONG or m[1] == 0.0)   # (presence 0: taken through by `bridge`)
                and lo + (PAINT_KERB if kerb[0] else 0.1) < m[0] < hi - (PAINT_KERB if kerb[1] else 0.1)
                and all(abs(m[0] - r) > PAINT_RAIL for r in rails))
    out = []
    for off, wgt in ms:
        if out and off - out[-1][0] < PAINT_MERGE:
            if wgt > out[-1][1]:
                out[-1] = (off, wgt)
        else:
            out.append((off, wgt))
    return [m[0] for m in out]


def lanes_beside(line, arrows, side):
    """How many lanes the arrows show on one side of a line (-1 its left, 1 its right): one for an arrow ARROW from
    it, in the middle of the lane beside the line, and one more for each arrow a lane further on."""
    n, at = 0, line
    for a in sorted((a for a in arrows if (a - line) * side > 0), key=lambda a: abs(a - line)):
        d = abs(a - at)
        if (ARROW[0] <= d <= ARROW[1]) if n == 0 else (PAINT_NARROW <= d <= ARROW_ON):
            n, at = n + 1, a
        elif n or d > ARROW[1]:
            break
    return n


def inner_edge(E, e, node_j):
    """An edge inside a junction: between two nodes of one of the roads file's junctions (`node_j`: {node: junction})
    and under INNER_OWN m. It has no kerbs of its own to read (the crossing streets' carriageway lies either side) and
    keeps OSM's line. A longer one is a street's piece: a slip road, an approach between a fork and its stop line
    (the roads file's junctions hold the forks' nodes for their signals). On OSM's line Kbelská's west approach of
    37 m (8030, 850) lay 1.2 m off its kerbs, and 256 such edges of the city held a driving lane of 15 m and more."""
    j = node_j.get(E["a"][e])
    return j is not None and j == node_j.get(E["b"][e]) and E["length"][e] < INNER_OWN * 1000


def line_roles(got, lines, res, arrows=None):
    """Which boundary of its lanes each painted line is, decided along the edge. A station alone tells it by where the
    rules' lanes lie there, and they lie by its kerbs: where a bay, a mouth or hatching moves a kerb, the centre line
    of one station was a lane's edge at the next and the lanes a whole lane aside (the city's first reading: 1,039 of
    the 1,958 new steps over 1 m lay between two painted stations).

    `lines` {station: [offset, ...]} (paint_lines'), `res` the stations' division by the rules. A line within
    PAINT_CHAIN of where one was last seen, PAINT_GAP stations back at most, at the same count of lanes, is that line:
    a chain (the nearest pairs first). A chain's role is the boundary, 0 (left of the first driving lane across) to n
    (right of the last), with the least sum of the line's distances to the rules' boundary over its stations. The
    chains take theirs the surest first (by how far their second best lies), and one seen at a station with a chain
    that has its role takes a role beyond it: the next at least where they lie PAINT_NARROW apart (two lines a lane
    apart are two boundaries: with the same one a lane more than the rules' lay left of them at one station and right
    at the next). Across a station the roles do not fall. A line seen at one station alone, with a station read
    either side of it, has no role (None) and is not read: its lanes stood a metre and more from both neighbours'
    (a word, a patch, a line the stations beside it took for their kerb's). Nor is a line that lies over PAINT_OUT
    outside the rules' lanes at the middle one of its stations: the far side of a row of parking boxes, of a cycle
    lane no tag has, of a bay (read as the lanes' edge it drew the lane 3 m aside, off where the cars drive).
    `arrows` {station: [offset, ...]}: an arrow lies in the middle of a lane, so a line has as many lanes left of it
    at least as arrows lie left of it lane by lane (`lanes_beside`), and likewise right: a solid edge line with its
    two lanes' arrows left of it is no divider, however near the rules' divider it lies. Where the two sides' arrows
    ask for more lanes than the rules have, they say nothing.
    `lines` has every station read, with [] where it has no line.
    Returns ({station: [role a line]}, {"told": the lines that took a role their own station had not, "alone": those
    seen at one station alone, "outside": those outside the lanes, "arrows": those an arrow gave another role})."""
    bounds = {}
    for q in lines:
        ls = sorted((s for s in res[q]["strips"] if s[0] == "drive"), key=lambda s: s[3])
        if ls:
            bounds[q] = [(ls[0][3],)] + [(a[4], b[3]) for a, b in zip(ls, ls[1:])] + [(ls[-1][4],)]
    cost = lambda q, m: [min(abs(m - v) for v in b) for b in bounds[q]]  # noqa: E731
    chains, open_ = [], []   # a chain: {"at": {station: line's index}}, kept open with its last station and offset
    for q in got:
        if q not in bounds:
            continue
        open_ = [c for c in open_ if q - c["q"] <= PAINT_GAP + 1]
        pairs = sorted((abs(m - c["off"]), i, n) for i, m in enumerate(lines[q]) for n, c in enumerate(open_)
                       if c["n"] == len(bounds[q]) and abs(m - c["off"]) <= PAINT_CHAIN)
        of, taken = {}, set()
        for _, i, n in pairs:
            if i not in of and n not in taken:
                of[i] = open_[n]
                taken.add(n)
        for i, m in enumerate(lines[q]):
            c = of.get(i)
            if c is None:
                c = {"n": len(bounds[q]), "at": {}}
                chains.append(c)
                open_.append(c)
            c["at"][q] = i
            c["q"], c["off"] = q, m
    total = [np.sum([cost(q, lines[q][i]) for q, i in c["at"].items()], axis=0) for c in chains]
    sure = [float(np.partition(t, 1)[1] - t.min()) for t in total]
    alone = {n for n, c in enumerate(chains) if len(c["at"]) == 1 and all(q + d in lines for q in c["at"] for d in (-1, 1))}
    role, outside, by_arrow = {}, set(), 0
    for n in sorted(set(range(len(chains))) - alone, key=lambda n: -sure[n]):
        at, j = chains[n]["at"], np.arange(len(total[n]))
        ok = np.ones(len(j), dtype=bool)
        for m, r in role.items():
            both = at.keys() & chains[m]["at"].keys()
            if not both:
                continue
            gap = float(np.median([lines[q][at[q]] - lines[q][chains[m]["at"][q]] for q in both]))
            far = abs(gap) >= PAINT_NARROW
            ok &= (j > r if far else j >= r) if gap > 0 else (j < r if far else j <= r)
        r = int(np.argmin(np.where(ok, total[n], np.inf) if ok.any() else total[n]))
        if arrows:
            left = max(lanes_beside(lines[q][i], arrows.get(q, ()), -1) for q, i in at.items())
            right = max(lanes_beside(lines[q][i], arrows.get(q, ()), 1) for q, i in at.items())
            shown = ok & (j >= left) & (j <= len(j) - 1 - right)
            if (left or right) and shown.any():
                was, r = r, int(np.argmin(np.where(shown, total[n], np.inf)))
                by_arrow += len(at) * (r != was)
        if r in (0, len(j) - 1) and np.median([(lines[q][i] - max(bounds[q][-1])) if r else (min(bounds[q][0]) - lines[q][i])
                                              for q, i in at.items()]) > PAINT_OUT:
            outside.add(n)
        else:
            role[n] = r
    roles, changed = {q: [None] * len(lines[q]) for q in bounds}, 0
    for n, r in role.items():
        for q, i in chains[n]["at"].items():
            roles[q][i] = r
            changed += int(np.argmin(cost(q, lines[q][i]))) != r
    for q, r in roles.items():
        last = None
        for i in range(len(r)):
            if r[i] is not None:
                r[i] = last = r[i] if last is None else max(r[i], last)
    return roles, {"told": changed, "alone": len(alone), "outside": len(outside), "arrows": by_arrow}


def repaint(strips, marks, lo, hi, kerb, tracks, widest, roles=None):
    """A station's strips with the lanes' edges on the photo's painted lines (`marks`: tools/lane_marks.py's of the
    station, offsets in its frame); None where the paint says nothing of it (no line on its lanes, or a lane on the
    rails: the rules stay).

    The lanes and shoulders of the rules lie in bands between the kerbs, the parking strips, the cycle lanes and the
    tram's space. A band's end at such a strip goes to a line within PAINT_SNAP of it (the strip's edge with it; the
    tram's space keeps its own and a lane is only ever cut back from it). The lines inside a band part it into gaps.
    A gap under PAINT_NARROW holds no lane (a shoulder from SHOULDER m: a cycle lane no tag has, hatching, a strip of
    parking no source has). The band keeps the rules' count of lanes, each in the gap its middle lies in (with `roles`,
    line_roles' of the station's lines: as many between two lines as their roles are apart, and the rules whole
    where a gap has no room for its own), and a gap
    with a line on both its sides that would have none is a lane more (a lane the rules lack: one line beside a kerb
    is not enough to make a lane; a line along one lane used both ways parts its directions). The paint never takes
    a lane away: where the gaps have no room for the rules' lanes at MIN_LANE, or two lines lie nearer each other
    than PAINT_NARROW, the band keeps the rules whole (lanes narrower than the rules know, a crossing's bars, an
    island's hatching, and the arrows: they lie in the middle of their lanes and read as lines). A gap's lanes are even shares of it
    between two lines, and lie against the painted side at the class's cap where the other side has no line.
    Returns {"strips", "fit": {direction: lanes}, "narrow"}."""
    if any(s[0] == "drive" and s[5] == "1" for s in strips):
        return None
    ms = paint_lines(marks, lo, hi, kerb, tracks)
    if not ms:
        return None
    role_of = None
    if roles is not None and len(roles) == len(ms):
        role_of = {m: r for m, r in zip(ms, roles) if r is not None}
        ms = list(role_of)
        if not ms:
            return None
    across = sorted((s for s in strips if s[0] == "drive"), key=lambda s: s[3])
    free = sorted((s for s in strips if s[0] in ("drive", "shoulder")), key=lambda s: s[3])
    fixed = [list(s) for s in strips if s[0] not in ("drive", "shoulder")]
    bands = []
    for s in free:
        if bands and s[3] - bands[-1][1] < 0.06:
            bands[-1][1] = s[4]
            bands[-1][2].append(s)
        else:
            bands.append([s[3], s[4], [s]])
    out, used, narrow = [], False, False
    for x, y, members in bands:
        ends = []
        for side, v in ((0, x), (1, y)):
            adj = next((f for f in fixed if abs((f[4] if side == 0 else f[3]) - v) < 0.06), None)
            near = [m for m in ms if abs(m - v) <= PAINT_SNAP] if adj is not None else []
            if adj is not None and adj[0] == "tram":   # (a lane is not widened into the tram's space)
                near = [m for m in near if (m >= v if side == 0 else m <= v)]
            if near:
                v = min(near, key=lambda m: abs(m - v))
                if adj[0] != "tram":
                    adj[4 if side == 0 else 3] = v
            ends.append((v, bool(near)))
        (x, mx), (y, my) = ends
        rule = sorted((s for s in members if s[0] == "drive"), key=lambda s: s[3])
        inner = [m for m in ms if x + PAINT_KERB < m < y - PAINT_KERB]
        if not rule or not (inner or mx or my):
            out += members   # (nothing painted on this band, or nothing drives on it)
            continue
        bounds, painted = [x] + inner + [y], [mx] + [True] * len(inner) + [my]
        gaps = [(bounds[i], bounds[i + 1], painted[i], painted[i + 1]) for i in range(len(bounds) - 1)]
        wide = [g for g in gaps if g[1] - g[0] >= PAINT_NARROW]
        fits = sum(max(1, int((g[1] - g[0] + 0.01) / MIN_LANE)) for g in wide)
        if fits < len(rule) or any(g[2] and g[3] and g[1] - g[0] < PAINT_NARROW for g in gaps):
            # lines nearer each other than a lane is wide, or no room between them for the rules' lanes: lanes narrower
            # than the rules know, a crossing's bars, an island's hatching, and the arrows, which lie in the middle of
            # their lanes and read as lines half a lane from the kerb: the paint is not read here
            out += members
            continue
        if role_of is not None:   # (the lanes left of a line: its role, counted from this band's first lane)
            n0 = across.index(rule[0])
            left = [0] + [min(len(rule), max(0, role_of[m] - n0)) for m in inner] + [len(rule)]
            by_role = [max(0, b - a) for a, b in zip(left, left[1:])]
            if any(h > (max(1, int((g[1] - g[0] + 0.01) / MIN_LANE)) if g[1] - g[0] >= PAINT_NARROW else 0)
                   for g, h in zip(gaps, by_role)):
                # a lane's place by its lines has no room for it (a cycle lane or a parking strip stands where the
                # paint shows the lane): a lane does not go over a line to another place: the rules stay
                out += members
                continue
        used = True
        # how many lanes each gap holds: the rules' count over the band, where the gaps take it
        need = [1 if g[2] and g[3] and g[1] - g[0] <= PAINT_WIDE else 0 for g in wide]   # (lines on both sides: a lane)
        if [s[1] for s in rule] == [0]:   # (a line along one lane used both ways parts its directions)
            need = [1] * len(wide)
        room = [max(1, int((g[1] - g[0] + 0.01) / MIN_LANE)) for g in wide]
        if role_of is None:
            held = [sum(1 for s in rule if g[0] < (s[3] + s[4]) / 2 <= g[1]) for g in wide]
        else:
            held = [by_role[gaps.index(g)] for g in wide]
        take = [max(n, min(r, h)) for n, r, h in zip(need, room, held)]
        # (with the lines' roles a gap between two lines that holds none of the rules' lanes is a lane more than their
        # count: taking it from them laid the lane beside the centre line over that line at one station of an edge)
        want = max(len(rule), sum(need)) if role_of is None else len(rule) + sum(max(0, n - h) for n, h in zip(need, held))
        while sum(take) < want:
            i = max((i for i in range(len(wide)) if take[i] < room[i]), key=lambda i: (wide[i][1] - wide[i][0]) / (take[i] + 1))
            take[i] += 1
        while sum(take) > want:
            i = min((i for i in range(len(wide)) if take[i] > need[i]), key=lambda i: (wide[i][1] - wide[i][0]) / take[i])
            take[i] -= 1
        count = dict(zip(wide, take))
        lanes = []   # (from, to)
        for g in gaps:
            u, v, line_lo, line_hi = g
            w, n = v - u, count.get(g, 0)
            if not n:   # no lane: a cycle lane no tag has, hatching, a strip of parking no source has, a kerb's margin
                if w >= SHOULDER:
                    out.append(("shoulder", 0, -1 if u <= lo + 0.06 else 1 if v >= hi - 0.06 else 0, u, v, None))
                continue
            lw = w / n
            if (not line_lo or not line_hi or lw > PAINT_WIDE) and lw > widest:   # a side with no line: the lanes lie against
                lw = widest                                                        # the painted one at the cap, a shoulder at the other
                rest = w - n * lw
                if rest < SHOULDER:
                    lw, rest = w / n, 0.0
                elif not line_lo and line_hi:
                    out.append(("shoulder", 0, -1 if u <= lo + 0.06 else 0, u, u + rest, None))
                    u += rest
                elif not line_hi and line_lo:
                    out.append(("shoulder", 0, 1 if v >= hi - 0.06 else 0, v - rest, v, None))
                else:   # (lines on both sides of a gap too wide, or on neither: the lanes in its middle)
                    u += rest / 2
            lanes += [(u + j * lw, u + (j + 1) * lw) for j in range(n)]
            if lw < MIN_LANE - 0.01:
                narrow = True
        # the directions in the rules' order across: those driving back on the left of those driving on
        was = [s[1] for s in rule]
        if 0 in was:   # (a line down the middle of what the rules took for one lane both ways)
            dirs = [0] if len(lanes) == 1 else [-1] * (len(lanes) // 2) + [1] * (len(lanes) - len(lanes) // 2)
        elif -1 in was and 1 in was and len(lanes) > 1:
            back = was.count(-1) if len(lanes) == len(was) else min(len(lanes) - 1, max(1, round(was.count(-1) * len(lanes) / len(was))))
            dirs = [-1] * back + [1] * (len(lanes) - back)
        else:
            dirs = [was[0] if len(set(was)) == 1 else 1] * len(lanes)
        for (a_, b_), d in zip(lanes, dirs):
            out.append(("drive", d, 0, a_, b_, None))
    if not used:
        return None
    # the lanes' numbers from the driver's left, per direction
    done, fit = [tuple(f) for f in fixed], Counter()
    for d in (1, -1, 0):
        mine = sorted((s for s in out if s[0] == "drive" and s[1] == d), key=lambda s: s[3] * (d or 1))
        done += [("drive", d, i) + s[3:] for i, s in enumerate(mine)]
        if mine:
            fit[d] = len(mine)
    done += [s for s in out if s[0] != "drive"]
    return {"strips": done, "fit": dict(fit), "narrow": narrow}


def bridge(rows):
    """Along an edge, a painted line seen at the station before and the one after and not at this one (a car on it, a
    shadow) is taken as running through: rows per station its marks or None; changed in place. Returns how many."""
    n = 0
    for q in range(1, len(rows) - 1):
        if rows[q] is None or not rows[q - 1] or not rows[q + 1]:
            continue
        for m in rows[q - 1]:
            if m[3] < PAINT_RUN:
                continue
            nxt = min((x for x in rows[q + 1] if x[3] >= PAINT_RUN), key=lambda x: abs(x[0] - m[0]), default=None)
            if nxt is None or abs(nxt[0] - m[0]) > 2 * 0.35:
                continue
            at = (m[0] + nxt[0]) / 2
            if all(abs(x[0] - at) > 0.35 for x in rows[q]):
                rows[q] = rows[q] + [(at, 0.0, m[2], max(m[3], nxt[3]))]
                n += 1
    return n


def along(M):
    """Offsets [station, lane] laid along an edge: the median of the SETTLE stations round each (at the edge's ends of
    those there are: an end station is a junction's mouth as often as not, and must not stand for itself), then the
    mean of three."""
    n, h = len(M), SETTLE // 2
    m = np.stack([np.median(M[max(0, i - h): i + h + 1], axis=0) for i in range(n)])
    return np.stack([m[max(0, i - 1): i + 2].mean(axis=0) for i in range(n)])


def settle(got, res, args):
    """Along an edge a lane keeps its place from station to station: the lanes of each run of stations in a row with
    the same lanes a direction (none of them on the rails) are laid along it. A painted station's lanes stand; a
    station within CARRY of one takes the painted lanes (between two: by its place between them: the line runs on
    under a car or a shadow); any other takes the median of SETTLE stations round it, then the mean of three (a kerb
    read a cell nearer, a bay, a mouth: an even share of the width moved every lane with it), and over the EASE
    stations past CARRY a share of each (where the paint stood over a metre from the rules' lanes the whole of it
    was one step: 329 of the city's first reading). A lane stays between its
    station's kerbs and beside its tram's space: a station where that leaves a lane narrower than it was keeps its own
    (so does one where a lane would take more than PAINT_SNAP of a parking strip or a cycle lane).
    The parking strips, cycle lanes and shoulders beside a moved lane end at it. Returns (stations moved, of them by a
    painted station's lanes)."""
    moved = carried = 0
    runs, cur = [], []
    key = lambda q: (tuple(sorted(res[q]["fit"].items())), any(s[0] == "drive" and s[5] == "1" for s in res[q]["strips"]))  # noqa: E731
    for q in got:
        if cur and (q - cur[-1] != 1 or key(q) != key(cur[-1])):
            runs.append(cur)
            cur = []
        cur.append(q)
    if cur:
        runs.append(cur)
    for run in runs:
        lanes = {q: sorted((s for s in res[q]["strips"] if s[0] == "drive"), key=lambda s: s[3]) for q in run}
        n = len(lanes[run[0]])
        if len(run) < 2 or not n or key(run[0])[1] or any(len(lanes[q]) != n for q in run):
            continue
        A = np.asarray([[s[3] for s in lanes[q]] for q in run])
        B = np.asarray([[s[4] for s in lanes[q]] for q in run])
        P = np.asarray([bool(res[q].get("paint")) for q in run])
        TA, TB = along(A), along(B)
        by_paint = np.zeros(len(run), dtype=bool)
        pi = np.flatnonzero(P)
        for i in np.flatnonzero(~P):
            before, after = pi[pi < i], pi[pi > i]
            b = before[-1] if len(before) and i - before[-1] <= CARRY + EASE else None
            a = after[0] if len(after) and after[0] - i <= CARRY + EASE else None
            if a is None and b is None:
                continue
            by_paint[i] = True
            share = lambda d: 1.0 if d <= CARRY else 1.0 - (d - CARRY) / (EASE + 1)  # noqa: E731
            if a is not None and b is not None:
                w = (i - b) / (a - b)
                ta, tb, g = A[b] * (1 - w) + A[a] * w, B[b] * (1 - w) + B[a] * w, max(share(i - b), share(a - i))
            else:
                j = b if a is None else a
                ta, tb, g = A[j], B[j], share(abs(i - j))
            TA[i], TB[i] = ta * g + TA[i] * (1 - g), tb * g + TB[i] * (1 - g)
        for i, q in enumerate(run):
            if P[i] or (np.abs(TA[i] - A[i]).max() <= 0.05 and np.abs(TB[i] - B[i]).max() <= 0.05):
                continue
            # (a parking strip or a cycle lane of the station gives way by PAINT_SNAP at most: a source put it there)
            hard = sorted([(-1e9, args[q]["lo"]), (args[q]["hi"], 1e9)] + [(s[3], s[4]) for s in res[q]["strips"] if s[0] == "tram"]
                          + [(s[3] + PAINT_SNAP, s[4] - PAINT_SNAP) for s in res[q]["strips"]
                             if s[0] in ("parking", "cycle") and s[4] - s[3] > 2 * PAINT_SNAP])
            new, ok = [], True
            for j, s in enumerate(lanes[q]):
                c = (s[3] + s[4]) / 2
                lo = max((y for _, y in hard if y <= c + 1e-6), default=-1e9)
                hi = min((x for x, _ in hard if x >= c - 1e-6), default=1e9)
                a, b = max(float(TA[i, j]), lo), min(float(TB[i, j]), hi)
                if b - a < min(MIN_LANE, s[4] - s[3]) - 0.01 or (j and a < new[-1][1] - 0.01):
                    ok = False
                    break
                new.append((a, b))
            if not ok:
                continue
            strips, beside, kept = [], set(), True   # (the lanes' outer edges a strip lay at)
            for s in res[q]["strips"]:
                if s[0] == "drive":
                    j = lanes[q].index(s)
                    s = s[:3] + new[j] + s[5:]
                elif s[0] != "tram":
                    a, b = s[3], s[4]
                    for j, l in enumerate(lanes[q]):
                        if abs(b - l[3]) < 0.06:
                            b = new[j][0]
                            beside.add((j, 0))
                        if abs(a - l[4]) < 0.06:
                            a = new[j][1]
                            beside.add((j, 1))
                    # a strip a moved lane now reaches into gives way to it (one not beside it: a shoulder lay
                    # between; left as it was, 268 stations of the city had a lane over their parking strip)
                    w = b - a
                    for na, nb in new:
                        if a < nb - 0.01 and b > na + 0.01:
                            a, b = (a, min(b, na)) if a + b < na + nb else (max(a, nb), b)
                    if b - a < (SHOULDER if s[0] == "shoulder" else PARK_MIN):
                        if s[0] in ("parking", "cycle") and w >= PARK_MIN and b - a < w - 0.01:
                            # (a source's strip is not given up to a lane laid over it: the station keeps its
                            # lanes. One beside a lane that only followed it is dropped as before: kept, the one
                            # station's lanes jumped out of the run and back at 376 places of the city, 206 more
                            # steps over 1 m)
                            kept = False
                            break
                        continue
                    s = s[:3] + (a, b) + s[5:]
                strips.append(s)
            if not kept:
                continue
            # what an outer lane left at its kerb is a shoulder
            first, last = lanes[q][0], lanes[q][-1]
            if (0, 0) not in beside and new[0][0] - first[3] >= SHOULDER:
                strips.append(("shoulder", 0, -1 if first[3] <= args[q]["lo"] + 0.06 else 0, first[3], new[0][0], None))
            if (n - 1, 1) not in beside and last[4] - new[-1][1] >= SHOULDER:
                strips.append(("shoulder", 0, 1 if last[4] >= args[q]["hi"] - 0.06 else 0, new[-1][1], last[4], None))
            res[q] = {**res[q], "strips": strips}
            moved += 1
            carried += bool(by_paint[i])
    return moved, carried


READ = os.path.join(ROOT, "raw", "street-reading", "readings.json.gz")   # tools/street_reading.py --gather
READ_ROW = 14.0        # m along the street a read row speaks (the rows stand 23 m apart)
READ_HALF = 18.0       # m either side a picture shows: a share that goes past it is not read (every reader misses the lane cut there)
# what is not taken, and what weighs less: by how often two readers of one row agree (4,514 rows, #556): right in every respect
# 81 % of the rows with none of these, 52 % with a lane under READ_LANE, 33 % with one over READ_WIDE; 64-66 % where a lane's
# edge was guessed or its road lies in the shade (READ_DARK of it), 41 % with a lane from READ_LOOSE to READ_WIDE
READ_LANE = 2.2        # m: the narrowest lane taken
READ_WIDE = 7.0        # m: the widest
READ_LOOSE = 6.0
READ_DARK = 0.4        # of the road read
HALF_TRUST = 0.5       # such a station's voice in its edge's count (a sure one's: 1), and its weight along the street (street_lay)
POCKET = 3             # stations (30 m): the least length of lanes that begin along an edge before its junction (`pocket`)
POCKET_MOUTH = 2       # the last stations, the junction's own mouth: a picture shows the road past the stop line there
POCKET_AGREE = 0.8     # of the readings on each side of the change, by their trust, that have the side's count
READ_ON = 3            # stations: a station not read takes the division of the nearest one read, this near, where the
READ_ON_KERB = 0.75    # m: road's two sides are within this of where they are there (`run_on`)
READ_FEWER = 2 / 3     # more than this of an edge's readings, two stations at the least, before they take away a lane OSM tags
READ_COVER = 1 / 3     # of an edge's stations: with fewer read the edge's count is the rules'
READ_SAME = 0.7        # m: two readings with a lane's middle this near have the same lane there (tools/junction_reading.py SEAM)
READ_KERB = 1.0        # m: an outer edge read this near the share's end is the survey's kerb
DRIVEN = ("drive", "rails", "bus")
WIDER = "one lane for both ways, read where the street is a lane narrower"    # (`as_read`'s refusal that `along_read` keeps)


class Read:
    """The streets read from their pictures (tools/street_reading.py, docs/research/street-reading.md): the strips at
    a station, in the station's own frame."""

    def __init__(self, doc):
        self.pics = [p for p in doc["pictures"] if p["rows"]]
        self.lines = [shapely.LineString(p["line"]) for p in self.pics]
        self.tree = shapely.STRtree(self.lines)

    def at(self, x, y, nx, ny, lo, hi):
        """The strips read across the share [lo, hi] at the station (x, y), nx, ny its right: [(kind, direction along
        the edge, from, to, basis)] of the picture whose line lies nearest and shows the share, and the part of that road in
        deep shade, and whether the station lies past the picture's rows; None where none does."""
        tx, ty, here, best = -ny, nx, shapely.Point(x, y), None
        for i in self.tree.query(here, predicate="dwithin", distance=READ_HALF).tolist():
            line = self.lines[i]
            m = line.project(here)
            a, b = line.interpolate(max(m - 1, 0)), line.interpolate(min(m + 1, line.length))
            d = math.hypot(b.x - a.x, b.y - a.y)
            ux, uy = (b.x - a.x) / d, (b.y - a.y) / d
            cos = ux * tx + uy * ty
            foot = line.interpolate(m)
            along = (x - foot.x) * ux + (y - foot.y) * uy     # (past the line's end)
            off = (x - foot.x) * uy - (y - foot.y) * ux       # the station's place across the picture
            sign = 1 if cos > 0 else -1
            ends = sorted((off + sign * lo, off + sign * hi))
            if abs(cos) < 0.94 or abs(along) > STATION / 2 or ends[0] < -READ_HALF or ends[1] > READ_HALF:
                continue
            if best is None or abs(off) < abs(best[1]):
                best = (i, off, sign, m)
        if best is None:
            return None
        i, off, sign, m = best
        got = between(self.pics[i]["rows"], m)
        if got is None:
            return None
        out = [(s[0], s[1] * sign, *sorted((sign * (s[2] - off), sign * (s[3] - off))), s[4]) for s in got[0]]
        at = [r[0] for r in self.pics[i]["rows"]]
        return sorted(out, key=lambda s: s[2]), got[1], not min(at) <= m <= max(at)


def between(rows, m):
    """(The strips at `m` m along a picture, their share in the shade): between two rows with the same strips by the place
    between them, else the nearer row's; None past READ_ROW of any."""
    rows = sorted(rows, key=lambda r: r[0])
    near = min(rows, key=lambda r: abs(r[0] - m))
    if abs(near[0] - m) > READ_ROW:
        return None
    dark = near[2] if len(near) > 2 else 0.0
    a = max((r for r in rows if r[0] <= m), key=lambda r: r[0], default=None)
    b = min((r for r in rows if r[0] > m), key=lambda r: r[0], default=None)
    if a is None or b is None or [s[:2] for s in a[1]] != [s[:2] for s in b[1]]:
        return near[1], dark
    f = (m - a[0]) / (b[0] - a[0])
    return [[p[0], p[1], p[2] + f * (q[2] - p[2]), p[3] + f * (q[3] - p[3]), p[4]] for p, q in zip(a[1], b[1])], dark


def as_read(strips, lo, hi, oneway, tracks=(), lanes=0, dark=0.0, past=False):
    """One station's division as read: what `divide` returns, of the strips read across its share [lo, hi]; or the
    words for why the reading does not hold there. A track no `tram` strip was read at (`tracks`: cars or buses drive on it)
    has its space under the lanes, as `divide` gives it. The survey's kerb goes before a read one (READ_KERB) and OSM's
    oneway before a read direction: on a one-way street a lane read the other way is the tram's where a track of it lies in
    the lane (cars drive on the track of their own way alone), else a second lane along where OSM counts as many (`lanes`),
    else the reading does not hold. But the two halves of a road no line parts, which a reader is told to see as one lane each way
    (an edge by `guess`), are one lane where OSM has it one-way with no more than one. One lane for both ways does not hold `past`
    the picture's rows where the surveyed street is a lane wider: its mouth has widened there. `trust`: what the station's reading weighs (HALF_TRUST)."""
    own = [s for s in strips if min(s[3], hi) - max(s[2], lo) > 0.5 * (s[3] - s[2])]
    if not any(s[0] in DRIVEN for s in own):
        return "no lane read on the share"
    two = [k for k, s in enumerate(own) if s[0] in DRIVEN]
    if oneway and lanes <= 1 and len(two) == 2 and two[1] == two[0] + 1:
        a, b = (own[k] for k in two)
        if a[0] == b[0] == "drive" and a[1] * b[1] < 0 and "guess" in (a[4], b[4]) and "cut" not in (a[4], b[4]) and abs(b[2] - a[3]) < 0.3:
            own[two[0]:two[1] + 1] = [("drive", oneway, a[2], b[3], "guess")]
    if any(s[4] == "cut" for s in own if s[0] in DRIVEN):
        return "the picture ends in a lane"
    rows, placed = [], []
    for k, s in enumerate(own):
        a, b = s[2], s[3]
        if k == 0 and abs(a - lo) <= READ_KERB or a < lo:
            a = lo
        if k == len(own) - 1 and abs(b - hi) <= READ_KERB or b > hi:
            b = hi
        if s[0] in DRIVEN and b - a < READ_LANE:
            return f"a lane under {READ_LANE:g} m" if s[3] - s[2] < READ_LANE else "a read lane wider than the share leaves"
        if s[0] in DRIVEN and b - a > READ_WIDE:
            return f"a lane over {READ_WIDE:g} m"
        if b - a > 0.2:
            rows.append((s[0], s[1], a, b, s[4]))
    first, last = rows[0], rows[-1]
    against = [s for s in rows if s[0] in DRIVEN and s[1] == -oneway] if oneway else []
    if against and any(s[0] in DRIVEN and s[1] == oneway for s in rows):
        trams = [s for s in against if any(s[2] < t < s[3] for t in tracks)]
        if len(trams) < len(against) and lanes != sum(s[0] in DRIVEN for s in rows) - len(trams):
            return "a lane read against OSM's one way"
        rows = [s for s in rows if s not in trams]
    ways = {s[1] for s in rows if s[0] in DRIVEN}
    n = sum(s[0] in DRIVEN for s in rows)
    if oneway:
        turn = lambda d: oneway   # noqa: E731
    elif n == 1:
        if past and hi - lo - sum(s[3] - s[2] for s in rows) > MIN_LANE:
            return WIDER
        turn = lambda d: 0        # noqa: E731
    elif not {1, -1} <= ways:
        return "one way read on a two-way road"
    else:
        turn = lambda d: d        # noqa: E731
    out, fit, sides = [], Counter(), Counter()
    for s in rows:
        kind, d, a, b = s[:4]
        side = -1 if s is first else 1 if s is last else 0
        if kind in DRIVEN:
            placed.append((kind, turn(d), a, b))
        elif kind in ("parking", "angled"):
            by = max(2, orient_by_depth(b - a)) if kind == "angled" else 1
            out.append(("parking", 0, side, a, b, READ_SRC + 10 * by))
        elif kind == "cycle":
            out.append(("cycle", turn(d) or (1 if a + b > lo + hi else -1), 0, a, b, None))
        elif kind == "tram":
            out.append(("tram", 0, sides["tram"], a, b, None))
            sides["tram"] += 1
        elif b - a >= SHOULDER:          # (a median, an island, a shoulder: road nobody drives on)
            out.append(("shoulder", 0, side, a, b, None))
    for a, b, _ in tram_spaces([t for t in tracks if not any(s[0] == "tram" and s[3] <= t <= s[4] for s in out)], lo, hi):
        out.append(("tram", 0, sides["tram"], a, b, None))
        sides["tram"] += 1
    placed.sort(key=lambda s: s[2])
    for d in {s[1] for s in placed}:
        mine = [s for s in placed if s[1] == d]
        for i, (kind, _, a, b) in enumerate(mine if d >= 0 else mine[::-1]):
            out.append(("bus" if kind == "bus" else "drive", d, i, a, b, "1" if kind == "rails" else None))
        fit[d] = len(mine)
    tram = 3 if any(s[0] == "rails" for s in placed) else 2 if sides["tram"] else 0
    loose = dark >= READ_DARK or any(s[4] == "guess" or s[3] - s[2] > READ_LOOSE for s in rows if s[0] in DRIVEN)
    return {"strips": out, "tram": tram, "fit": dict(fit), "dropped": 0, "narrow": any(s[3] - s[2] < MIN_LANE - 0.01 for s in placed),
            "read": HALF_TRUST if loose else 1.0}


def at_mouth(mouth, d, places):
    """The lanes a junction's reading has across this edge's end (`junction_paths.read_mouths`, #1505): (the edge's station
    that lies nearest the ruler they were read on, the strips in that station's frame as `Read.at` gives them); None
    where a lane was left out as a guess (their count is not the street's), one's way was not told, or no station lies
    by the ruler. d: 1 where the edge's line runs into that junction, else -1. places: a station's (x, y, nx, ny) each."""
    lanes = mouth["lanes"]
    if mouth["guessed"] or any(s[1] not in ("in", "out") for s in lanes if s[0] in DRIVEN) or not any(s[0] in DRIVEN for s in lanes):
        return None
    ax, ay = mouth["at"]
    along, q = min((abs((ax - x) * -ny + (ay - y) * nx), q) for q, (x, y, nx, ny) in enumerate(places))
    if along > STATION:
        return None
    x, y, nx, ny = places[q]
    out = []
    for kind, way, (mx, my), w, basis, *_ in lanes:
        m = (mx - x) * nx + (my - y) * ny
        out.append((kind, d if way == "in" else -d if way == "out" else 0, m - w / 2, m + w / 2, basis))
    return q, sorted(out, key=lambda s: s[2])


def with_mouths(read, mouths, rule, n):
    """An edge's street readings `read` with its junctions' readings in ({station: `as_read`} each; #1505): at the stop line the
    junction's goes before the street's (its picture is nearer), so `mouths`' station takes it. Its count of lanes is the
    edge's where the edge is no longer than POCKET stations: it is all stop line, and a street reading with another count
    goes. On a longer edge a mouth with a lane more than the rules (`rule`) says nothing of the street: there the
    street's own readers had that lane 50 to 100 m back at 12 of 61 edges, and with a lane fewer at 9 of 15. It is a lane that
    begins before the junction (#1508), so the station keeps the street's reading. So it does where the two agree, every lane's
    middle within READ_SAME: there is nothing to settle, and one station of another reader among its neighbours is a step.
    A station the junction's reading takes is marked `mouth` (`along_read`: its reader wrote lanes down, no parking)."""
    short = n <= POCKET
    more = {q for q, r in mouths.items() if any(m > rule.get(d, 0) for d, m in r["fit"].items()) and 0 not in rule}
    middles = lambda r: [(s[1], s[2], (s[3] + s[4]) / 2) for s in sorted(r["strips"], key=lambda s: s[1:3]) if s[0] in ("drive", "bus")]   # noqa: E731
    same = {q for q, r in mouths.items() if q in read and read[q]["fit"] == r["fit"]
            and all(abs(a[2] - b[2]) <= READ_SAME for a, b in zip(middles(read[q]), middles(r)))}
    take = {q: read[q] if q in same else {**r, "mouth": True} for q, r in mouths.items() if short or q not in more}
    if short and take:
        said = {tuple(sorted(r["fit"].items())) for r in take.values()}
        read = {q: r for q, r in read.items() if tuple(sorted(r["fit"].items())) in said}
    return {**read, **take}, len(set(take) - same), len(same), len(mouths) - len(take)


def pocket(fits, d, n, asked=None):
    """The lanes of direction d (1 along the edge, -1 against it) that begin along an edge of n stations before the junction
    they lead to: (the first of the stations with them, counted along d, the count before, the count there); None where
    the readings show none. fits: {station: (that direction's lanes as read, the reading's trust)}.

    The count may change once. It grows; the lanes that begin are there for POCKET stations at the least; and on both
    sides POCKET_AGREE of the readings, by their trust, have the side's count, two readings at the least. The last
    POCKET_MOUTH stations are the junction's own mouth, where a picture shows the road past the stop line: they are not
    asked where others before them are. A change within POCKET stations of the edge's first two is none: that is the
    mouth of the junction behind, where a street is read narrower or wider, and the lanes run on from there. asked: the count the junction's own reading has there, which goes before."""
    seen = sorted((q if d > 0 else n - 1 - q, *v) for q, v in fits.items())      # (counted along the way the cars go)
    best = None
    for i in range(2, len(seen) - 1):
        first = seen[i][0]
        if n - first < POCKET:
            break
        if first < POCKET + POCKET_MOUTH:
            continue
        before, there = seen[:i], [s for s in seen[i:] if s[0] < n - POCKET_MOUTH]
        there = there if len(there) >= 2 else seen[i:]
        sides = []
        for side in (before, there):
            c = Counter()
            for _, k, trust in side:
                c[k] += trust
            k, most = max(c.items(), key=lambda x: (x[1], -x[0]))
            sides.append((k, most, sum(c.values()), sum(s[1] == k for s in side)))
        (a, m0, t0, n0), (b, m1, t1, n1) = sides
        if not 0 < a < b or min(n0, n1) < 2 or m0 < POCKET_AGREE * t0 or m1 < POCKET_AGREE * t1 or seen[i][1] != b or (asked and b != asked):
            continue
        off = t0 - m0 + t1 - m1      # (the readings the change does not explain: the fewest; at a tie the earliest)
        if best is None or off < best[0]:
            best = (off, first, a, b)
    return best and best[1:]


def left_of(before, there, d, a, b):
    """How many of the lanes that begin (a before, b after) lie left of the ones that run on, for the driver: where the
    a lanes of the station `before` lie nearest a lanes in a row of the station `there`."""
    mids = lambda r: [(s[3] + s[4]) / 2 for s in sorted((s for s in r["strips"] if s[0] in ("drive", "bus") and s[1] == d), key=lambda s: s[2])]   # noqa: E731
    x, y = mids(before), mids(there)
    return min(range(b - a + 1), key=lambda o: (sum(abs(p - q) for p, q in zip(x, y[o:o + a])), o))


def along_read(got, read, res, args, count, told=None, n=None, leads=(), asked=None, tagged=0, wider=()):
    """An edge's stations with its readings (`read`: station -> `as_read`) in: ({station: its division}, the edge's count,
    its bus lanes {(direction, number)} as read, what was not taken, its pockets).

    An edge has one count of lanes a direction, read or ruled, and a lane is the same kind along it: a lane there at one
    station and not at the next is none a car can drive (taken station by station, 844 of the city's lanes ended or began
    within their edge). The count is what most of the readings say, by their trust; the rules' (`count`) where fewer than
    READ_COVER of the stations were read, or where a station not read has no room for the read one; and always what the
    maintainer says of the way (`told`: {direction: lanes}). A station whose reading counts otherwise is the rules', with
    the edge's count. A lane is a bus lane where most of its readings have it one.

    One station's reading may add a lane to the rules' count and may not take one away that OSM tags too (`tagged`: the lanes
    OSM counts, both ways): that takes two stations and more than READ_FEWER of the readings. A reader misses a lane in the shade or
    at the picture's side, and the tag lags behind the paint: of twenty edges whose count one station had carried, looked
    at on the photo, the reading was right at all seven clear ones with a lane more and at three of the seven with a lane
    fewer (the second review's Milady Horákové, two lanes and one built).

    One lane for both ways is the edge's only where no station refused it for being a lane wider (`wider`: `as_read`'s WIDER):
    the edge's one count would put that lane on the widened mouth all the same, a shoulder either side of it (8.5, 5.2 and
    5.2 m, the third review's point 3). The rules' count stands then on the whole edge.

    A station nobody read takes the division of one read near it (`run_on`), but not a junction's (`mouth`) with another count of
    parking strips than its own: the junctions' readers wrote lanes down and no parking, and beside 218 edges' ends 6.9 km of
    parking went where cars stand (#1505, PR #1538's form 2: 0.4 km gone, 0.3 km come).

    **The one change of count**: lanes that begin before the junction at the direction's far end (`leads`: the directions
    that lead to one, or on into the street's next edge; `pocket`; the coordinating session's finding, #1505: a turn lane of the last tens of metres). Pockets:
    {direction: (the stations with them, how many of them lie left of the lanes that run on, the lanes before, there)}; the
    numbers of the lanes there are still the station's own, from the driver's left. asked: {direction: the lanes the
    junction's reading has at that end}. n: the edge's stations."""
    key = lambda f: tuple(sorted(f.items()))   # noqa: E731
    parked = lambda strips: sum(s[0] == "parking" for s in strips)   # noqa: E731
    note = Counter()
    ok = {q: r for q, r in read.items() if all(r["fit"].get(d) == n_ for d, n_ in (told or {}).items())}
    at_pocket = ()
    note["another count than the maintainer's"] = len(read) - len(ok)
    n = n or max(got) + 1
    found = {}
    for d in leads:
        if d not in (told or {}) and all(0 not in r["fit"] for r in ok.values()):
            p = pocket({q: (r["fit"].get(d, 0), r["read"]) for q, r in ok.items()}, d, n, (asked or {}).get(d))
            if p:
                found[d] = ({q for q in range(n) if (q if d > 0 else n - 1 - q) >= p[0]}, p[1], p[2])
    for pockets in ((found, {}) if found else ({},)):
        votes = Counter()
        for q, r in ok.items():      # (a station with the lanes that begin speaks for the count before them)
            votes[key({**r["fit"], **{d: a for d, (at, a, b) in pockets.items() if q in at and r["fit"].get(d) == b}})] += r["read"]
        rule = key(count)
        best = min(votes, key=lambda f: (-votes[f], f != rule, sum(m for _, m in f), f), default=rule)
        if best != rule and len(ok) < READ_COVER * len(got):
            best = rule
        lanes = sum(m for _, m in best)
        if best != rule and lanes < min(tagged, sum(m for _, m in rule)) and not pockets \
                and (sum(key(r["fit"]) == best for r in ok.values()) < 2 or votes[best] <= READ_FEWER * sum(votes.values()) + 1e-9):
            best = rule
            note["edges where too few readings had fewer lanes than OSM tags: the rules' count kept"] += 1
        if best != rule and 0 in dict(best) and any(q not in ok or 0 not in ok[q]["fit"] for q in wider):
            best = rule
            note["edges read as one lane for both ways with a mouth a lane wider: the rules' count kept"] += 1
        for f in (best, rule):
            here = lambda q: key({**dict(f), **{d: b for d, (at, a, b) in pockets.items() if q in at}})   # noqa: B023, E731
            if any(dict(f).get(d) != a for d, (_, a, _) in pockets.items()):
                fits = False
                continue
            use = {q: r for q, r in ok.items() if key(r["fit"]) == here(q)}
            rest = {q: res[q] if key(res[q]["fit"]) == here(q) else {**divide(**args[q], force=dict(here(q))), "dropped": res[q]["dropped"]}
                    for q in got if q not in use}
            fits = all(key(r["fit"]) == here(q) and all(s[4] - s[3] >= READ_LANE for s in r["strips"] if s[0] == "drive")
                       for q, r in rest.items())
            if fits or (f == rule and not pockets):
                break
            note["edges whose read count has no room at a station not read: the rules' kept"] += not pockets
        if fits or not pockets:
            at_pocket = {q for at, _, _ in pockets.values() for q in at}
            break
        note["edges with lanes read as beginning before the junction, but no room for them: one count kept"] += 1
    for q in rest:
        near = min((x for x in use if abs(x - q) <= READ_ON and (x in at_pocket) == (q in at_pocket)), key=lambda x: (abs(x - q), x), default=None) \
            if q not in read else None
        on = run_on(use[near]["strips"], args[near], args[q]) if near is not None else None
        if on and use[near].get("mouth") and parked(on) != parked(rest[q]["strips"]):
            on = None
            note["edges' stations beside a junction's reading with other parking: their own division kept"] += 1
        if on:
            rest[q] = {**rest[q], "strips": on, "tram": use[near]["tram"], "narrow": use[near]["narrow"]}
            note["edges' stations between two read or beside one: its division run on"] += 1
    out = {**rest, **use}
    laid = {}
    for d, (at, a, b) in pockets.items():
        first = min(at) if d > 0 else max(at)
        # (which side they begin on: by the stations read nearest the change on either side of it)
        near, there = (min((q for q in out if (q in at) == x), key=lambda q: (q not in use, abs(q - first))) for x in (False, True))  # noqa: B023
        laid[d] = (at, left_of(out[near], out[there], d, a, b), a, b)
        note["edges where lanes begin before the junction, as read"] += 1
        note["edges' stations with them"] += len(at)
    note["another count than the edge's"] = len(ok) - len(use)
    note["edges whose count is the readings', not the rules'"] = int(f != rule)
    bus = Counter()
    for q, r in use.items():
        for s in r["strips"]:
            if s[0] in ("drive", "bus"):
                at, left, *_ = laid.get(s[1], ((), 0))
                bus[(s[1], s[2] - (left if q in at else 0))] += r["read"] * (1 if s[0] == "bus" else -1)
    plain = {q: {**r, "strips": [("drive",) + tuple(s[1:]) if s[0] == "bus" else s for s in r["strips"]]} for q, r in use.items()}
    return {**rest, **plain}, dict(f), {lane for lane, m in bus.items() if m > 0}, note, laid


def run_on(strips, a, b):
    """The strips read at one station (its share and tracks `a`: divide's arguments) at another of the edge (`b`), or None where the road
    is another there: a side or a track over READ_ON_KERB away. Its sides are the station's own, what lies between them moves
    with the road's middle."""
    if max(abs(a["lo"] - b["lo"]), abs(a["hi"] - b["hi"])) > READ_ON_KERB or len(a["tracks"]) != len(b["tracks"]) \
            or any(abs(s - t) > READ_ON_KERB for s, t in zip(sorted(a["tracks"]), sorted(b["tracks"]))):
        return None
    by = (b["lo"] + b["hi"] - a["lo"] - a["hi"]) / 2
    # (a bus lane is the edge's to say, `along_read`)
    move = lambda v: b["lo"] if abs(v - a["lo"]) < 0.01 else b["hi"] if abs(v - a["hi"]) < 0.01 else min(max(v + by, b["lo"]), b["hi"])   # noqa: E731
    out = [("drive" if s[0] == "bus" else s[0], *s[1:3], move(s[3]), move(s[4]), *s[5:]) for s in strips]
    return out if all(s[4] - s[3] >= (READ_LANE if s[0] == "drive" else 0.2) for s in out) else None


def numbered(strips, q, pockets, back=False):
    """A station's driving lanes by the number of the lane that runs on (0 the first of them from the driver's left; one that
    begins on their left is -1), of `along_read`'s pockets; back: from those to the edge's own numbers, from 0, the same
    for a lane all along the edge."""
    out = []
    for s in strips:
        at, left, *_ = pockets.get(s[1], ((), 0)) if s[0] in ("drive", "bus") else ((), 0)
        by = left if back else -left if q in at else 0
        out.append((*s[:2], s[2] + by, *s[3:]) if by else s)
    return out


def read_streets(path=READ):
    """The readings' file, or None without it."""
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return Read(json.load(f))


class Paint:
    """tools/lane_marks.py's reading by OSM way and place: a station's marks in the station's own frame."""

    def __init__(self, doc):
        self.by = defaultdict(list)
        for way, rows in doc["ways"].items():
            for row in rows:
                x, y, head, lo, hi, dark, flat = row[:7]
                arrows, hatch = (row[7], row[8]) if len(row) > 8 else ((), ())   # (the file's format 2 has them)
                h = math.radians(head / 10)
                self.by[int(way)].append((x / 100, y / 100, math.cos(h), math.sin(h), dark / 100,
                                          [(flat[i] / 100, flat[i + 1] / 100, flat[i + 2] / 100, flat[i + 3]) for i in range(0, len(flat), 5)],
                                          [v / 100 for v in arrows], [(hatch[i] / 100, hatch[i + 1] / 100) for i in range(0, len(hatch), 2)]))
        self.xy = {w: np.asarray([(r[0], r[1]) for r in rows]) for w, rows in self.by.items()}

    def station(self, way, x, y, nx, ny):
        """The reading at the station of `way` nearest (x, y) with what turns its offsets into those along (nx, ny):
        (its row, sign, shift); None where none was read within half a station."""
        rows = self.by.get(way)
        if not rows:
            return None
        d = self.xy[way] - (x, y)
        i = int(np.argmin(d[:, 0] ** 2 + d[:, 1] ** 2))
        sx, sy, hx, hy = rows[i][:4]
        if math.hypot(sx - x, sy - y) > STATION / 2 + 1:
            return None
        cos = hx * -ny + hy * nx   # (the reading's heading against this edge's direction)
        if abs(cos) < 0.94:
            return None
        return rows[i], 1.0 if cos > 0 else -1.0, (sx - x) * nx + (sy - y) * ny

    def at(self, way, x, y, nx, ny):
        """The marks read there, as offsets along (nx, ny); None where none was read."""
        got = self.station(way, x, y, nx, ny)
        if got is None:
            return None
        row, sign, shift = got
        return [(sign * m[0] + shift, m[1], m[2], m[3]) for m in row[5]]

    def signs(self, way, x, y, nx, ny):
        """The arrows and words read there, and the hatched stretches: ([offset, ...], [(from, to), ...])."""
        got = self.station(way, x, y, nx, ny)
        if got is None:
            return [], []
        row, sign, shift = got
        return (sorted(sign * a + shift for a in row[6]),
                sorted(tuple(sorted((sign * a + shift, sign * b + shift))) for a, b in row[7]))


def smooth(v):
    """A kerb's offsets along an edge (NaN where it was not read): a value over MOUTH from the median of the WINDOW
    stations round it takes that median, and so does a NaN that has one."""
    v = np.asarray(v, dtype=float)
    if not np.isfinite(v).any():
        return v
    n, h = len(v), WINDOW // 2
    out = v.copy()
    for k in range(n):
        w = v[max(0, k - h): k + h + 1]
        w = w[np.isfinite(w)]
        if not len(w):
            continue
        m = float(np.median(w))
        if not np.isfinite(v[k]) or abs(v[k] - m) > MOUTH:
            out[k] = m
    if not np.isfinite(out).all():   # (a gap longer than the window: from the nearest read)
        idx = np.arange(n)
        good = np.isfinite(out)
        out[~good] = np.interp(idx[~good], idx[good], out[good])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# reading the city's files

def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def points(flat):
    """An edge's points in m from the file's mm differences."""
    a = np.asarray(flat, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(a, axis=0) / 1000.0


def given_platforms(truth=None, stops=None, platforms=None):
    """The tram platforms the maintainer's facts give (data/truth.json `stopPlatforms`, kind platform), as polygons:
    OSM's outline, a line PLATFORM_HALF m wide either side. The survey is older than some of them and has the road
    there: Želivského O's makeshift strip of concrete slabs, its lane's middle 3.7 m right of the track (the maintainer,
    2026-12-19: "don't let cars drive there")."""
    truth, stops, platforms = truth or load("truth.json"), stops or load("city.stops.json"), platforms or load("city.platforms.json")
    of = {s["id"]: s.get("platform") for s in stops["stops"]}
    out = []
    for fact in truth.get("stopPlatforms", {}).get("stops", ()):
        k = of.get(fact["id"]) if fact["kind"] == "platform" else None
        if k is None:
            continue
        rec = platforms["platforms"][k]
        p = rec["p"]
        g = shapely.Polygon(p).buffer(0) if rec.get("area") and len(p) > 2 else \
            shapely.LineString(p).buffer(PLATFORM_HALF, cap_style="flat")
        if not g.is_empty:
            out.append(g)
    return out


class Surface:
    """The street surface's cells by place: 1 a road cell, 2 a sidewalk cell, 0 neither or no square. A road cell on a
    platform the facts give (`given_platforms`; `cut`, polygons) is none."""

    def __init__(self, meta=None, path=None, cut=None):
        self.cut = given_platforms() if cut is None and meta is None else list(cut or ())
        self.cuts = shapely.STRtree(self.cut) if self.cut else None
        self.meta = meta or load("city.streets.json")
        self.path = path or os.path.join(ROOT, "data", "city.streets.bin")
        self.cell, self.grid, self.side = self.meta["cell"], self.meta["grid"], self.meta["side"]
        self.sq = {(q["i"], q["j"]): q for q in self.meta["squares"]}
        self.held = {}

    def square(self, key):
        if key not in self.held:
            q = self.sq[key]
            with open(self.path, "rb") as f:
                f.seek(q["offset"])
                raw = zlib.decompress(f.read(q["bytes"]))
            nb = self.side * self.side // 8
            road = np.unpackbits(np.frombuffer(raw[:nb], dtype=np.uint8)).reshape(self.side, self.side)
            walk = np.unpackbits(np.frombuffer(raw[nb:2 * nb], dtype=np.uint8)).reshape(self.side, self.side)
            self.held[key] = (road | (walk << 1)).astype(np.uint8)
        return self.held[key]

    def at(self, x, y):
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        i = np.floor(x / self.cell).astype(np.int64)
        j = np.floor(y / self.cell).astype(np.int64)
        out = np.zeros(x.shape, dtype=np.uint8)
        key = i * 100000 + j
        for k in np.unique(key):
            ki, kj = int(i.flat[np.argmax(key.flat == k)]), int(j.flat[np.argmax(key.flat == k)])
            if (ki, kj) not in self.sq:
                continue
            m = key == k
            col = np.clip(np.floor((x[m] - ki * self.cell) / self.grid).astype(int), 0, self.side - 1)
            row = np.clip(np.floor(((kj + 1) * self.cell - y[m]) / self.grid).astype(int), 0, self.side - 1)
            out[m] = self.square((ki, kj))[row, col]
        if self.cuts is not None:
            road = np.flatnonzero(out.ravel() == 1)
            hit, _ = self.cuts.query(shapely.points(x.ravel()[road], y.ravel()[road]), predicate="intersects")
            out.ravel()[road[hit]] = 0
        return out


def stations(P, edges):
    """Every station of the edges: arrays edge, s, x, y, nx, ny (the normal to the right of a to b), and per edge its
    slice."""
    E, S, X, Y, NX, NY, where = [], [], [], [], [], [], {}
    for e in edges:
        p = P[e]
        d = np.diff(p, axis=0)
        ln = np.hypot(d[:, 0], d[:, 1])
        cum = np.concatenate([[0], np.cumsum(ln)])
        total = cum[-1]
        if total <= 0:
            continue
        n = max(1, int(round(total / STATION)))
        s = (np.arange(n) + 0.5) * total / n
        k = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(ln) - 1)
        t = (s - cum[k]) / np.where(ln[k] > 0, ln[k], 1)
        ux, uy = d[k, 0] / np.where(ln[k] > 0, ln[k], 1), d[k, 1] / np.where(ln[k] > 0, ln[k], 1)
        where[e] = (len(E), len(E) + n)
        E += [e] * n
        S += s.tolist()
        X += (p[k, 0] + d[k, 0] * t).tolist()
        Y += (p[k, 1] + d[k, 1] * t).tolist()
        NX += uy.tolist()
        NY += (-ux).tolist()
    return {k: np.asarray(v) for k, v in zip("e s x y nx ny".split(), (E, S, X, Y, NX, NY))}, where


def cross_lines(st):
    a = np.stack([st["x"] - st["nx"] * ACROSS, st["y"] - st["ny"] * ACROSS], axis=1)
    b = np.stack([st["x"] + st["nx"] * ACROSS, st["y"] + st["ny"] * ACROSS], axis=1)
    return shapely.linestrings(np.stack([a, b], axis=1))


def crossings(st, cross, lines, skip=None):
    """Where other lines cross the stations' cross lines along the street: (station, line, offset, cos of the line's
    direction against the edge's) of each crossing within PARALLEL. skip: per station the line that is its own."""
    lines = np.asarray(lines, dtype=object)
    tree = shapely.STRtree(lines)
    ia, ib = tree.query(cross, predicate="intersects")
    if skip is not None:
        keep = skip[ia] != ib
        ia, ib = ia[keep], ib[keep]
    if not len(ia):
        z = np.zeros(0)
        return z.astype(int), z.astype(int), z, z
    pts = shapely.intersection(cross[ia], lines[ib])
    c, idx = shapely.get_coordinates(pts, return_index=True)
    ia, ib = ia[idx], ib[idx]
    off = (c[:, 0] - st["x"][ia]) * st["nx"][ia] + (c[:, 1] - st["y"][ia]) * st["ny"][ia]
    m = shapely.line_locate_point(lines[ib], shapely.points(c))
    ln = shapely.length(lines[ib])
    p0 = shapely.get_coordinates(shapely.line_interpolate_point(lines[ib], np.maximum(m - 0.5, 0)))
    p1 = shapely.get_coordinates(shapely.line_interpolate_point(lines[ib], np.minimum(m + 0.5, ln)))
    t = p1 - p0
    tl = np.hypot(t[:, 0], t[:, 1])
    tl[tl == 0] = 1
    cos = (t[:, 0] * -st["ny"][ia] + t[:, 1] * st["nx"][ia]) / tl   # (the edge's direction is its normal turned left)
    keep = np.abs(cos) >= PARALLEL
    return ia[keep], ib[keep], off[keep], cos[keep]


def intervals(st, cross, polys):
    """Where polygons lie on the stations' cross lines: (station, polygon, from, to) of each piece."""
    polys = np.asarray(polys, dtype=object)
    if not len(polys):
        z = np.zeros(0)
        return z.astype(int), z.astype(int), z, z
    tree = shapely.STRtree(polys)
    ia, ib = tree.query(cross, predicate="intersects")
    if not len(ia):
        z = np.zeros(0)
        return z.astype(int), z.astype(int), z, z
    cut = shapely.intersection(cross[ia], polys[ib])
    parts, idx = shapely.get_parts(cut, return_index=True)
    line = shapely.get_type_id(parts) == 1
    parts, idx = parts[line], idx[line]
    ia, ib = ia[idx], ib[idx]
    a = shapely.get_coordinates(shapely.get_point(parts, 0))
    b = shapely.get_coordinates(shapely.get_point(parts, -1))
    oa = (a[:, 0] - st["x"][ia]) * st["nx"][ia] + (a[:, 1] - st["y"][ia]) * st["ny"][ia]
    ob = (b[:, 0] - st["x"][ia]) * st["nx"][ia] + (b[:, 1] - st["y"][ia]) * st["ny"][ia]
    return ia, ib, np.minimum(oa, ob), np.maximum(oa, ob)


def grouped(ia, *cols):
    """{station: [tuple of the columns' values]} of parallel arrays."""
    out = defaultdict(list)
    for row in zip(ia.tolist(), *(c.tolist() if hasattr(c, "tolist") else c for c in cols)):
        out[row[0]].append(row[1:])
    return out


def survey_areas(classes):
    """The survey's level-0 areas of the classes as (polygons, their class)."""
    polys, cls = [], []
    for a in load("city.dtm.json")["areas"]:
        if a["l"] != 0 or a["c"] not in classes or len(a["r"]) < 3:
            continue
        try:
            g = shapely.Polygon([p[:2] for p in a["r"]], [[p[:2] for p in h] for h in a.get("h", ()) if len(h) >= 3])
        except (ValueError, shapely.errors.GEOSException):
            continue
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty:
            continue
        polys.append(g)
        cls.append(a["c"])
    return polys, cls


def survey_above():
    """The survey's areas of a level over the ground (a bridge's deck and what lies on it) as polygons: the orthophoto
    shows them, not the street beneath (the maintainer, 2026-12-11, of a railway's ballast over a street: "was
    different level in the ortophoto, not a real defect of the road underneath, similar to other bridges")."""
    polys = []
    for a in load("city.dtm.json")["areas"]:
        if a["l"] < 1 or len(a["r"]) < 3:
            continue
        try:
            g = shapely.Polygon([p[:2] for p in a["r"]])
        except (ValueError, shapely.errors.GEOSException):
            continue
        g = g if g.is_valid else g.buffer(0)
        if not g.is_empty:
            polys.append(g)
    return polys


def sources_missing(root=None):
    """The snapshot's files the city's file is built from that are not in raw/: TSK's layers, the paint's and
    the streets' readings and the timetable (the bus stops' posts).
    A build without them goes by the rules alone where they would speak, which a --box try may do and the city's
    file may not: it would be another division, under the same name (#1223, question 2: they come with its batch)."""
    root = root or ROOT
    want = [f"raw/ipr-layers/{n}.json.gz" for n in (*TSK_PARKING, TSK_CLASS)] + \
        ["raw/lane-marks/marks.json.gz", "raw/PID_GTFS.zip", os.path.relpath(READ, ROOT).replace(os.sep, "/")]
    return [p for p in want if not os.path.exists(os.path.join(root, p))]


def tsk_layer(name):
    path = os.path.join(ROOT, "raw", "ipr-layers", name + ".json.gz")
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)["features"]


def to_frame(rings, F):
    """Rings or paths of [lon, lat] as arrays in the city frame."""
    out = []
    for r in rings:
        a = np.asarray(r, dtype=float)
        x, y = F.xy(a[:, 1], a[:, 0])
        out.append(np.stack([np.asarray(x), np.asarray(y)], axis=1))
    return out


def tsk_parking(F):
    """TSK's parking sections and reserved stalls as (polygons in the city frame, each one's orientation: ORIENT's
    index by orient_tsk); None without the snapshot's layers."""
    polys, orient = [], []
    for name in TSK_PARKING:
        feats = tsk_layer(name)
        if feats is None:
            return None
        for f in feats:
            rings = to_frame((f.get("geometry") or {}).get("rings") or (), F)
            if not rings or len(rings[0]) < 4:
                continue
            g = shapely.Polygon(rings[0])
            g = g if g.is_valid else g.buffer(0)
            if g.is_empty:
                continue
            box = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g))
            length = max(math.hypot(*(box[1] - box[0])), math.hypot(*(box[2] - box[1]))) if len(box) >= 4 else 0.0
            try:
                stalls = int(f["attributes"].get("ps_zps") or 0)
            except ValueError:
                stalls = 0
            polys.append(g)
            orient.append(orient_tsk(g.area, length, stalls))
    return polys, orient


def tsk_classes(F):
    """TSK's street sections as (lines, their MK class 1 to 4 or 0); None without the layer."""
    feats = tsk_layer(TSK_CLASS)
    if feats is None:
        return None
    lines, mk = [], []
    for f in feats:
        for p in to_frame((f.get("geometry") or {}).get("paths") or (), F):
            if len(p) >= 2:
                lines.append(shapely.LineString(p))
                mk.append(int(f["attributes"].get("tridamk") or 0))
    return lines, mk


BUS_KEYS = ("bus:lanes", "psv:lanes")


def side_tags(t, way, key):
    """A tag by side of a way: (left, right) from `<key>:left|right|both`."""
    both = t.get(f"{key}:both")
    return t.get(f"{key}:left", both), t.get(f"{key}:right", both)


def osm_tags(F, facts=None):
    """Per OSM way what its tags say of parking and bus lanes: {way: {"park": (left, right) each (width m, ORIENT's index) (None: nothing
    said, width 0: none), "bus": {direction: lane numbers from the driver's left, or "kerb"}, "taxi": the same of
    `taxi:lanes`, "aisle": a car park's aisle (service=parking_aisle)}}; and OSM's parking areas at
    the street as polygons. facts: `lane_facts`, over the tags of a way OSM says any of this of ({}: OSM's alone)."""
    import osm_local
    facts = lane_facts() if facts is None else facts

    def wanted(t):
        if "highway" not in t:
            return False
        return t.get("service") == "parking_aisle" or \
            any(k.startswith("parking:") or k.startswith("busway") or k.startswith("bus:lanes")
                or k.startswith("psv:lanes") or k.startswith("taxi:lanes") for k in t)
    out = {}
    for w in osm_local.ways(wanted):
        t, rec = {**w["tags"], **facts.get(w["id"], {})}, {}
        park = []
        for side, v in zip(("left", "right"), side_tags(t, w, "parking")):
            if v is None:   # (the scheme before 2022: parking:lane:<side>=parallel|diagonal|perpendicular|no...)
                old = t.get(f"parking:lane:{side}", t.get("parking:lane:both"))
                if old in PARK_TAG:
                    park.append((PARK_TAG[old], list(PARK_TAG).index(old) + 1))
                elif old in ("no", "no_parking", "no_stopping"):
                    park.append((0.0, 0))
                else:
                    park.append(None)
                continue
            if v in ("lane", "street_side", "half_on_kerb"):
                o = t.get(f"parking:{side}:orientation", t.get("parking:both:orientation", "parallel"))
                wdt = PARK_TAG.get(o, PARK_TAG["parallel"])
                park.append((wdt / 2 if v == "half_on_kerb" else wdt, list(PARK_TAG).index(o) + 1 if o in PARK_TAG else 1))
            elif v in ("no", "on_kerb", "shoulder", "separate"):
                park.append(None if v == "separate" else (0.0, 0))   # (separate: mapped as an area)
            else:
                park.append(None)
        if any(p is not None for p in park):
            rec["park"] = tuple(park)
        bus, taxi = {}, {}
        for key in BUS_KEYS + ("taxi:lanes",):
            for sfx, d in (("", 1), (":forward", 1), (":backward", -1)):
                v = t.get(key + sfx)
                into = taxi if key == "taxi:lanes" else bus
                if v and d not in into:
                    ix = [i for i, x in enumerate(v.split("|")) if x.strip() == "designated"]
                    if ix and len(ix) < len(v.split("|")):
                        into[d] = ix
        left, right = side_tags(t, w, "busway")
        if t.get("busway") == "lane":
            left = right = "lane"
        ow = t.get("oneway") in ("yes", "1", "true")
        if right == "lane":
            bus.setdefault(1, "kerb")
        if left == "lane":
            bus.setdefault(1 if ow else -1, "kerb" if not ow else "left")
        if bus:
            rec["bus"] = bus
        if taxi:
            rec["taxi"] = taxi
        if t.get("service") == "parking_aisle":
            rec["aisle"] = True
        if rec:
            out[w["id"]] = rec
    areas = []
    for w in osm_local.ways(lambda t: t.get("amenity") == "parking"
                            and t.get("parking") in ("street_side", "lane", "half_on_kerb")):
        g = w["geometry"]
        if len(g) < 4:
            continue
        x, y = F.xy(np.asarray([p["lat"] for p in g]), np.asarray([p["lon"] for p in g]))
        poly = shapely.Polygon(np.stack([np.asarray(x), np.asarray(y)], axis=1))
        if not poly.is_valid:
            poly = poly.buffer(0)
        if not poly.is_empty:
            areas.append(poly)
    return out, areas


# ---------------------------------------------------------------------------------------------------------------------
# the build

def reach(M):
    """Per station the run of road cells under its line, from the cells across it (M: stations x cells, bit 0 road):
    (from, to) cell indices, -1 where no road cell lies within OFF_LINE of the line; and whether the line itself is on
    it (within NEAR)."""
    road = (M & 1).astype(bool)
    n, w = road.shape
    mid = w // 2
    start = np.zeros((n, w), dtype=np.int16)
    end = np.zeros((n, w), dtype=np.int16)
    start[:, 0] = 0
    for j in range(1, w):
        start[:, j] = np.where(road[:, j - 1], start[:, j - 1], j)
    end[:, w - 1] = w - 1
    for j in range(w - 2, -1, -1):
        end[:, j] = np.where(road[:, j + 1], end[:, j + 1], j)
    lo = np.full(n, -1, dtype=np.int32)
    hi = np.full(n, -1, dtype=np.int32)
    on = np.zeros(n, dtype=bool)
    near, far = int(round(NEAR / STEP)), int(round(OFF_LINE / STEP))
    for k in range(far + 1):   # the nearest road cell, the line's own side first
        for j in ((mid,) if k == 0 else (mid + k, mid - k)):
            take = (lo < 0) & road[:, j]
            lo[take], hi[take] = start[take, j], end[take, j]
            if k <= near:
                on[take] = True
    return lo, hi, on, start, end


def lane_facts():
    """{OSM way: tags}: a way's lanes by the maintainer's word where OSM's tags say otherwise (data/truth.json
    `roadLanes`), in OSM's own keys (`turn:lanes:forward`, `turn:lanes:backward`: each lane named, from the driver's
    left; `bus:lanes`, `busway:right`: a bus lane OSM has and the street has not), read over the way's tags by
    `turn_counts` and `osm_tags` here and by tools/city_lanes.py `turn_tags`."""
    try:
        facts = (load("truth.json").get("roadLanes") or {}).get("facts", [])
    except OSError:
        return {}
    return {int(f["way"]): dict(f["tags"]) for f in facts}


def turn_counts(facts=None):
    """{way: {1 | -1: n}}: the lanes OSM's `turn:lanes` lists for a direction of a way (forward: `turn:lanes:forward`,
    or a one-way street's `turn:lanes`). The tag names each lane, so where it lists more than `lanes` counts, the
    count is wrong (`more_lanes`). facts: `lane_facts`, over the way's tags (a way OSM gives no such tag too)."""
    import osm_local
    facts = lane_facts() if facts is None else facts
    out = {}

    def read(way, t):
        rec = {}
        fwd = t.get("turn:lanes:forward") or (t.get("turn:lanes") if t.get("oneway") in ("yes", "true", "1") else None)
        if fwd:
            rec[1] = len(fwd.split("|"))
        if t.get("turn:lanes:backward"):
            rec[-1] = len(t["turn:lanes:backward"].split("|"))
        if rec:
            out[way] = rec
    for w in osm_local.ways(lambda t: "highway" in t and any(k.startswith("turn:lanes") for k in t)):
        read(w["id"], {**w["tags"], **facts.get(w["id"], {})})
    for way, t in facts.items():
        if way not in out:
            read(way, t)
    return out


def told_lanes(facts=None):
    """{way: {1 | -1: n}}: the lanes the maintainer names for a direction of a way (`lane_facts`): no reading goes before
    them (`along_read`)."""
    out = {}
    for way, t in (lane_facts() if facts is None else facts).items():
        got = {d: len(t[k].split("|")) for d, k in ((1, "turn:lanes:forward"), (-1, "turn:lanes:backward")) if t.get(k)}
        if got:
            out[way] = got
    return out


def more_lanes(lanes, turns):
    """An edge's lanes each way [forward, backward] with a direction's count raised to what its `turn:lanes` lists,
    where OSM counts that direction at all (a count of 0 is no count: the rules' own)."""
    if not turns:
        return lanes
    return [max(n, turns.get(d, 0)) if n else n for n, d in zip(lanes, (1, -1))]


def read_inputs(log):
    import geo
    F = geo.Frame()
    R = load("city.roads.json")
    G = load("city.graph.json")
    if R.get("graph") != G["build"]:
        raise SystemExit("carriageway: data/city.roads.json is of another track graph: tools/street_graph.py first")
    t0 = time.perf_counter()
    polys, cls = survey_areas({"tram", "parking", "median", "island"})
    log(f"survey areas {len(polys)} in {time.perf_counter() - t0:.1f} s")
    t0 = time.perf_counter()
    tags, osm_areas = osm_tags(F)
    log(f"OSM tags of {len(tags)} ways, {len(osm_areas)} parking areas in {time.perf_counter() - t0:.1f} s")
    t0 = time.perf_counter()
    tsk = tsk_parking(F)
    mk = tsk_classes(F)
    log(f"TSK: {len(tsk[0]) if tsk is not None else 'no'} parking polygons, {len(mk[0]) if mk else 'no'} sections in "
        f"{time.perf_counter() - t0:.1f} s")
    import lane_marks
    doc = lane_marks.load()
    if doc is not None:
        log(f"painted lines: {sum(len(v) for v in doc['ways'].values())} stations of {len(doc['ways'])} ways "
            f"({doc['flight']}, read on roads {doc['roads']})")
    t0 = time.perf_counter()
    posts = bus_stops(F)
    log(f"bus stops: {len(posts) if posts is not None else 'no timetable'} posts in {time.perf_counter() - t0:.1f} s")
    return {"R": R, "G": G, "survey": (polys, cls), "tags": tags, "osm_areas": osm_areas, "tsk": tsk, "mk": mk,
            "turns": turn_counts(), "told": told_lanes(), "bus_stops": posts,
            "read": read_streets(), "surface": Surface(), "paint": Paint(doc) if doc is not None else None, "above": survey_above()}


def truth_half():
    """The tram's half space from data/truth.json (the maintainer's figure); the module's where the section is absent."""
    try:
        t = load("truth.json").get("carriageway") or {}
    except OSError:
        return TRAM_HALF
    return float((t.get("tramHalf") or {}).get("m", TRAM_HALF))


def build(inp, box=None, log=print, turn_lanes=False):
    """The division of every edge open to cars or buses (those with a station in `box`): (edges for the file, the
    stations' table for the counts and the sample). turn_lanes: the lanes read as beginning along an edge are built
    (`pocket`); without, they are counted and every edge has one count of lanes: a car does not change lane to reach a
    turn yet (#1508), and a turn only such a lane has would lose its cars (the maintainer, 2026-12-24)."""
    global TRAM_HALF
    TRAM_HALF = truth_half()
    R, G, surf = inp["R"], inp["G"], inp["surface"]
    E, cl = R["edges"], R["classes"]
    car = [e for e in range(len(E["a"])) if E["car"][e] or E["psv"][e]]
    P = {e: points(E["xy"][e]) for e in car}
    T = {}
    t0 = time.perf_counter()
    st, where = stations(P, car)
    if box:
        inside = (st["x"] >= box[0]) & (st["x"] <= box[2]) & (st["y"] >= box[1]) & (st["y"] <= box[3])
        pick = sorted(set(st["e"][inside].tolist()))
        st, where = stations(P, pick)
    n = len(st["e"])
    T["stations"] = time.perf_counter() - t0
    log(f"{len(where)} edges, {n} stations")
    stops_at = stops_on_edges(inp.get("bus_stops"), P, E["oneway"])
    t0 = time.perf_counter()
    offs = np.arange(-ACROSS, ACROSS + 1e-9, STEP)
    M = np.zeros((n, len(offs)), dtype=np.uint8)
    for a in range(0, n, 20000):
        b = min(n, a + 20000)
        M[a:b] = surf.at(st["x"][a:b, None] + st["nx"][a:b, None] * offs, st["y"][a:b, None] + st["ny"][a:b, None] * offs)
    lo_i, hi_i, on, run_start, run_end = reach(M)
    in_sq = np.asarray([(int(i), int(j)) in surf.sq for i, j in zip(np.floor(st["x"] / surf.cell), np.floor(st["y"] / surf.cell))])
    T["kerbs"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    cross = cross_lines(st)
    road_lines = [shapely.LineString(P[e]) for e in car]
    car_ix = {e: k for k, e in enumerate(car)}
    own = np.asarray([car_ix[e] for e in st["e"].tolist()])
    ra, rb, roff, rcos = crossings(st, cross, road_lines, own)
    lvl = np.asarray(E["level"])
    same = lvl[np.asarray(car)[rb]] == lvl[st["e"][ra]] if len(ra) else np.zeros(0, bool)
    axes = grouped(ra[same], roff[same], np.asarray(car)[rb][same])
    track_lines = [shapely.LineString(points(x)) for x in G["edges"]["xy"]]
    ta, _, toff, _ = crossings(st, cross, track_lines)
    tracks = grouped(ta, toff)
    polys, pcls = inp["survey"]
    sa, sb, s0, s1 = intervals(st, cross, polys)
    areas = grouped(sa, np.asarray(pcls, dtype=object)[sb] if len(sb) else [], s0, s1)
    park_iv = defaultdict(list)
    for src, ps, known in ((1, inp["tsk"][0] if inp["tsk"] else None, inp["tsk"][1] if inp["tsk"] else None),
                           (2, inp["osm_areas"], None)):
        if ps:
            pa, pb, p0, p1 = intervals(st, cross, ps)
            for k, j, a, b in zip(pa.tolist(), pb.tolist(), p0.tolist(), p1.tolist()):
                park_iv[k].append((a, b, src, known[j] if known else orient_by_depth(b - a)))
    over = defaultdict(list)   # a level over the road across a station: [(from, to)]
    if inp.get("above"):
        oa, _, o0, o1 = intervals(st, cross, inp["above"])
        for k, a, b in zip(oa.tolist(), o0.tolist(), o1.tolist()):
            over[k].append((a, b))
    zone = np.zeros(n, dtype=bool)
    if inp["tsk"]:
        zt = shapely.STRtree(np.asarray(inp["tsk"][0], dtype=object))
        za, _ = zt.query(shapely.points(st["x"], st["y"]), predicate="dwithin", distance=ZONE)
        zone[np.unique(za)] = True
    mk_of = {}
    if inp["mk"]:
        ma, mb, moff, _ = crossings(st, cross, inp["mk"][0])
        best = {}
        for k, j, o in zip(ma.tolist(), mb.tolist(), moff.tolist()):
            if abs(o) <= TSK_NEAR and (k not in best or abs(o) < best[k][0]):
                best[k] = (abs(o), inp["mk"][1][j])
        per = defaultdict(list)
        for k, (_, c) in best.items():
            per[int(st["e"][k])].append(c)
        mk_of = {e: Counter(v).most_common(1)[0][0] for e, v in per.items()}
    T["across"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    node_j = {nd: j for j, ns in enumerate(R["junctions"]) for nd in ns}
    deg = Counter(E["a"]) + Counter(E["b"])     # (of a node: 1 the road's end, 2 two edges of one street, more a junction)
    mid = len(offs) // 2
    out, table, heur = [], [], Counter()

    for e, (a, b) in where.items():
        cls = cl[E["cls"][e]]
        base = cls.replace("_link", "")
        ow, lanes, cyc = E["oneway"][e], E["lanes"][e], E["cyc"][e]
        told = more_lanes(lanes, (inp.get("turns") or {}).get(E["way"][e]))
        heur["edges with more lanes by their turn:lanes than their lanes tag counts"] += list(told) != list(lanes)
        lanes = told
        tag = inp["tags"].get(E["way"][e], {})
        widest = cap(cls, mk_of.get(e, 0))
        inner = inner_edge(E, e, node_j)
        ks = list(range(a, b))
        src = ["s"] * len(ks)
        shares = [None] * len(ks)
        if inner or E["level"][e]:
            src = ["j" if inner else "b"] * len(ks)
        else:
            for q, k in enumerate(ks):
                if lo_i[k] < 0:
                    src[q] = "o" if in_sq[k] else "x"
                    continue
                shares[q] = share(k, offs, mid, lo_i, hi_i, M, run_start, run_end, ow, axes.get(k, ()), tracks.get(k, ()),
                                  areas.get(k, ()), E, e)
            if sum(s is not None for s in shares) * 2 < len(ks):   # mostly off the survey: the whole edge by OSM
                shares = [None] * len(ks)
                src = ["o" if c == "s" else c for c in src]
        got = [q for q, s in enumerate(shares) if s]
        if got:   # the kerbs along the edge: a mouth takes its neighbours' median; a gap, and a side with no kerb
            # within the cast, is filled from them
            for side in (0, 1):
                raw = np.asarray([shares[q]["lim"][side] if shares[q] and shares[q]["kerb"][side] else np.nan
                                  for q in range(len(ks))])
                if np.isfinite(raw).any():
                    sm = smooth(raw)
                    for q in range(len(ks)):
                        if shares[q] is None:
                            continue
                        if shares[q]["kerb"][side] and abs(sm[q] - shares[q]["lim"][side]) > 1e-9:
                            shares[q]["lim"][side] = float(sm[q])
                            shares[q]["moved"][side] = True
                        elif shares[q]["open"][side] and np.isfinite(sm[q]) and (sm[q] > 0.5 if side else sm[q] < -0.5):
                            # no kerb within the cast (a mouth wider than it, a square): the edge's kerb runs on
                            shares[q]["lim"][side] = float(sm[q])
                            shares[q]["kerb"][side] = shares[q]["moved"][side] = True
                            heur["an open side given the edge's kerb"] += 1
        # each station's parking, then the lanes that fit, the edge's count, and the strips with it
        res = [None] * len(ks)
        args = [None] * len(ks)
        for q in got:
            s, k = shares[q], ks[q]
            l, r = s["lim"]
            trk = [t for t in s["tracks"] if l - TRAM_HALF < t < r + TRAM_HALF]
            if r - l < MIN_LANE + 0.5 and trk:   # a strip of road cells along a track (a bus lane on the bed): the
                t = min(trk, key=lambda t: abs(t - (l + r) / 2))   # road is the tram's space, its lane on the rails
                l, r = min(l, t - TRAM_HALF), max(r, t + TRAM_HALF)
                s["lim"], s["kerb"] = [l, r], [False, False]
                trk = [t for t in s["tracks"] if l - TRAM_HALF < t < r + TRAM_HALF]
                heur["a road narrower than a lane along a track: the tram's space is the road"] += 1
            if r - l < 1.0:
                shares[q], src[q] = None, "o"
                continue
            along = float(st["s"][k])
            at_end = (along < JUNCTION_CLEAR and E["a"][e] in node_j) or \
                (E["length"][e] / 1000 - along < JUNCTION_CLEAR and E["b"][e] in node_j)
            park, rows = parking(k, s, l, r, park_iv.get(k, ()), None if at_end else tag.get("park"), ow, base, trk,
                                 M[k], offs, bool(zone[k]), heur)
            # (a bus stop's post at a kerb of this station: its bay, where the carriageway has the room)
            at = {side for m, side, off, m0, m1 in stops_at.get(e, ())
                  if m0 <= along <= m1 and s["kerb"][side] and BAY_KERB[0] <= abs(off) - abs(r if side else l) <= BAY_KERB[1]}
            if at:
                heur["stations at a bus stop's kerb"] += len(at)
                was = park
                park = with_bays(park, at, l, r, trk, ow, lanes, widest)
                heur["of them with a bay"] += sum(a != b for a, b in zip(was, park))
            args[q] = dict(lo=l, hi=r, tracks=trk, oneway=ow, lanes=lanes,
                           widest=min(widest, AISLE_LANE) if s["lot"] or tag.get("aisle") else widest, park=park, cyc=cyc,
                           kerb=tuple(s["kerb"]), bed=s["bed"], inner=rows)
            res[q] = divide(**args[q])
        got = [q for q in got if shares[q]]
        count = None
        if got:
            # the edge's lanes: its stations' most common (one both ways or a count each way; the fewer where they tie)
            c = Counter(tuple(sorted(res[q]["fit"].items())) for q in got)
            top = max(c.values())
            count = dict(min((f for f, m in c.items() if m == top), key=lambda f: (sum(v for _, v in f), f)))
            for q in got:
                if res[q]["fit"] != count:
                    res[q] = {**divide(**args[q], force=count), "dropped": res[q]["dropped"]}
            for q, r in ride_along(got, res).items():
                new = divide(**args[q], force=count, ride=r)
                if any((s[5] == "1") != r[s[1]] for s in new["strips"] if s[0] == "drive" and s[1] in r):
                    continue   # (no room beside the rails here, or no track to ride on)
                res[q] = {**new, "dropped": res[q]["dropped"]}
                heur["a station's lanes on the rails or beside them as the stations round it"] += 1
            evened = even(got, res, args, count)
            heur["a lane kept beside the rails at one narrow station"] += evened
        if got and inp.get("paint"):   # the lanes' edges onto the photo's painted lines, where it shows them
            rows, arrows = [None] * len(ks), {}
            for q in got:
                k = ks[q]
                at = (E["way"][e], float(st["x"][k]), float(st["y"][k]), float(st["nx"][k]), float(st["ny"][k]))
                rows[q] = inp["paint"].at(*at)
                arrows[q] = inp["paint"].signs(*at)[0]
            heur["a painted line taken through a station it was not seen at"] += bridge(rows)
            ruled = {q: res[q] for q in got}
            roles, n = line_roles(got, {q: paint_lines(rows[q], args[q]["lo"], args[q]["hi"], args[q]["kerb"], args[q]["tracks"])
                                        for q in got if rows[q] is not None}, res, arrows if ARROWS_READ else None)
            heur["painted lines whose place among the lanes was told by the edge's other stations"] += n["told"]
            heur["painted lines seen at one station alone between two read: not read"] += n["alone"]
            heur["painted lines far outside the rules' lanes along the edge: not read"] += n["outside"]
            heur["painted lines at stations where an arrow told their place among the lanes"] += n["arrows"]
            for q in got:
                if rows[q]:
                    new = repaint(res[q]["strips"], rows[q], args[q]["lo"], args[q]["hi"], args[q]["kerb"],
                                  args[q]["tracks"], args[q]["widest"], roles.get(q))
                    if new:
                        res[q] = {**res[q], **new, "paint": True}
            # a count of lanes the paint gives one station alone, with neither neighbour's: the rules' stays there
            fits = {q: res[q]["fit"] for q in got}
            for q in got:
                near = [fits[x] for x in (q - 1, q + 1) if x in fits]
                if res[q].get("paint") and fits[q] != ruled[q]["fit"] and near and all(f != fits[q] for f in near):
                    res[q] = ruled[q]
                    heur["a painted lane count no neighbour has: the rules' kept"] += 1
        got = [q for q in got if res[q]]
        if got:
            m, c = settle(got, res, args)
            heur["stations whose lanes were laid along the edge (their neighbours' median, or a painted station's)"] += m
            heur["of them by a painted station's lanes"] += c
        read, buses, pockets, mouths, beside, asked, wider = {}, (), {}, {}, {}, {}, set()
        for q in got if inp.get("read") else ():      # the street as read from its picture, where one shows it
            k, a = ks[q], args[q]
            seen = inp["read"].at(*(float(st[c][k]) for c in ("x", "y", "nx", "ny")), a["lo"], a["hi"])
            beside[q] = seen
            new = as_read(seen[0], a["lo"], a["hi"], ow, a["tracks"], max(lanes), *seen[1:]) if seen else "no picture"
            if isinstance(new, str):
                heur["not divided as read: " + new] += 1
                wider |= {q} if new == WIDER else set()
                continue
            read[q] = {**new, "tram": new["tram"] or (1 if a["bed"] else 0)}
        for d in (1, -1) if got and inp.get("mouths") else ():      # its two ends as the junctions' own pictures were read
            m = inp["mouths"].get((e, d))
            m = m and at_mouth(m, d, [tuple(float(st[c][k]) for c in ("x", "y", "nx", "ny")) for k in ks])
            if not m or m[0] not in got:
                continue
            q, strips = m
            a, clear = args[q], lambda s, over: all(min(s[1], o[1]) - max(s[0], o[0]) < 0.3 for o in over)
            rest = [s for s in (beside.get(q) or ((), 0))[0] if s[0] not in DRIVEN and s[0] != "cycle" and clear(s[2:4], [o[2:4] for o in strips])]
            new = as_read(sorted(strips + rest, key=lambda s: s[2]), a["lo"], a["hi"], ow, a["tracks"], max(lanes))
            if isinstance(new, str):
                heur["a junction's reading of a street's end not taken: " + new] += 1
                continue
            if not beside.get(q):      # (the junction's reader wrote no parking down: the rules')
                new["strips"] += [s for s in res[q]["strips"] if s[0] == "parking" and clear(s[3:5], [o[3:5] for o in new["strips"] if o[0] != "shoulder"])]
            mouths[q], asked[d] = {**new, "tram": new["tram"] or (1 if a["bed"] else 0)}, new["fit"].get(d)
        if mouths:
            read, taken, same, more = with_mouths(read, mouths, count, len(ks))
            heur["streets' ends taken as the junction's picture was read"] += taken
            heur["streets' ends the street's and the junction's reading agree on"] += same
            heur["streets' ends with a lane more in the junction's reading than along the street: not built (#1508)"] += more
        if read:
            leads = [d for d in (1, -1) if deg[E["b" if d > 0 else "a"][e]] > 1]
            if not turn_lanes:
                heur["edges read with lanes that begin before the junction, not built (--turn-lanes, #1508)"] += any(
                    pocket({q: (r["fit"].get(d, 0), r["read"]) for q, r in read.items()}, d, len(ks)) for d in leads)
                leads = []
            new, count, buses, note, pockets = along_read(got, read, res, args, count, inp["told"].get(E["way"][e]), len(ks),
                                                          leads, asked, sum(lanes), wider)
            for q, r in new.items():
                res[q] = r
                heur["stations divided as read"] += bool(r.get("read"))
                heur["of them at half weight (a guessed edge, deep shade, a very wide lane)"] += r.get("read") == HALF_TRUST
            for k, n in note.items():
                heur[k if k.startswith("edges") else "not divided as read: " + k] += n
        bus = tag.get("bus") or ({1: "all", -1: "all"} if base == "busway" else {})
        strips_at = []
        for q, k in enumerate(ks):
            if res[q]:
                strips = lot_parking(res[q]["strips"], shares[q]["lot"], bool(tag.get("aisle")))
            else:
                strips = on_line(cls, ow, lanes, {**(count or {}), **{d: b for d, (at, _, _, b) in pockets.items() if q in at}})
            strips = numbered(strips, q, pockets)
            strips = [("bus",) + tuple(s[1:]) if s[0] == "drive" and s[1:3] in buses else s for s in strips]
            run_on = [s for s in strips if s[1] not in pockets or s[0] not in ("drive", "bus") or 0 <= s[2] < pockets[s[1]][2]]
            strips = [bus_lane(s, bus, count or {}, run_on, tag.get("taxi") or {}) if s in run_on else s for s in strips]
            strips = numbered(strips, q, pockets, back=True)
            strips_at.append(strips)
            r_ = res[q] or {}
            table.append({"k": k, "e": e, "src": src[q], "cls": base, "mk": mk_of.get(e, 0), "tram": r_.get("tram", 0),
                          "dropped": r_.get("dropped", 0), "narrow": bool(r_.get("narrow")), "strips": strips,
                          "lim": tuple(shares[q]["lim"]) if shares[q] else None, "tagged": bool(lanes[0] or lanes[1]),
                          "moved": tuple(shares[q]["moved"]) if shares[q] else (False, False), "oneway": ow,
                          "lot": bool(shares[q] and (shares[q]["lot"] or tag.get("aisle"))),
                          "paint": bool(r_.get("paint")), "read": r_.get("read") or 0,
                          "under": bool(shares[q] and any(a < shares[q]["lim"][1] and b > shares[q]["lim"][0]
                                                          for a, b in over.get(k, ())))})
        out.append(edge_record(e, ks, src, [r["tram"] if r else 0 for r in res], shares, strips_at))
        if any(p[1] for p in pockets.values()):
            out[-1]["first"] = {d: p[1] for d, p in pockets.items()}    # (for the smoothing: street_lay.apply)
        if read:   # (what stands there as read: 2 a station as its picture was read, 1 the same at half weight, 0 the rules')
            out[-1]["read"] = "".join(str(int(round(2 * ((r or {}).get("read") or 0)))) for r in res)
    T["division"] = time.perf_counter() - t0
    return out, table, st, {"seconds": {k: round(v, 2) for k, v in T.items()}, "heuristics": dict(heur)}


def lot_parking(strips, lot, aisle=False):
    """A car park's aisle: what is left beside its lanes is its stalls. Where the edge's line runs through one of the
    survey's parking areas (`lot`: its interval) the shoulders within it are parking strips of the survey's; on a way
    OSM tags service=parking_aisle (`aisle`) every shoulder is one, of OSM's tag. Each by its depth."""
    if not lot and not aisle:
        return strips
    out = []
    for s in strips:
        if s[0] == "shoulder":
            if lot and s[3] >= lot[0] - 0.3 and s[4] <= lot[1] + 0.3:
                s = ("parking", 0, s[2], s[3], s[4], 0 + 10 * orient_by_depth(s[4] - s[3]))
            elif aisle:
                s = ("parking", 0, s[2], s[3], s[4], 3 + 10 * orient_by_depth(s[4] - s[3]))
        out.append(s)
    return out


def ride_along(got, res):
    """Per station the directions whose lanes are on the rails where most of the stations within RIDE_ROUND of it
    have them beside, or the other way: {station: {direction: True on the rails}}. A tie leaves a station as it is."""
    out = defaultdict(dict)
    for d in (1, -1):
        on = {}
        for q in got:
            mine = [s[5] == "1" for s in res[q]["strips"] if s[0] == "drive" and s[1] == d]
            if mine and res[q]["tram"] in (2, 3):
                on[q] = any(mine)
        for q, v in on.items():
            near = [on[x] for x in range(q - RIDE_ROUND, q + RIDE_ROUND + 1) if x in on]
            yes = sum(near)
            if yes * 2 != len(near) and (yes * 2 > len(near)) != v:
                out[q][d] = not v
    return out


def even(got, res, args, count):
    """A lone station where a lane goes onto the rails between two where every lane fits beside them takes its
    neighbours' limits (a kerb read a cell nearer there): a strip keeps its place from station to station. `got`: the
    edge's surveyed stations in order; returns how many were evened."""
    n = 0
    for i in range(1, len(got) - 1 if 0 not in count else 0):
        p, q, r = got[i - 1], got[i], got[i + 1]
        if q - p != 1 or r - q != 1 or res[q]["tram"] != 3 or res[p]["tram"] != 2 or res[r]["tram"] != 2:
            continue
        a = dict(args[q], lo=(args[p]["lo"] + args[r]["lo"]) / 2, hi=(args[p]["hi"] + args[r]["hi"]) / 2)
        if not all(a["lo"] < t < a["hi"] for t in a["tracks"]):
            continue
        new = divide(**a, force=count)
        if new["tram"] == 2:
            res[q] = {**new, "dropped": res[q]["dropped"]}
            n += 1
    return n


def share(k, offs, mid, lo_i, hi_i, M, run_start, run_end, oneway, axes, tracks, areas, E, e):
    """A station's share of the carriageway: {"lim": [left, right] offsets, "kerb": [left, right] whether each is a
    kerb, "tracks": the track axes not on a bed, "bed": a separate bed beside it, "median": [(from, to)],
    "parks": the survey's parking pieces}."""
    lo, hi = int(lo_i[k]), int(hi_i[k])
    half = STEP / 2
    l, r = float(offs[lo]) - half, float(offs[hi]) + half
    kerb = [lo > 0, hi < len(offs) - 1]   # (a run to the end of the cast: open, no kerb read)
    others = sorted(o for o, _ in axes)
    medians = []
    if not oneway:   # a median or island beside a two-way edge, no other road's line beyond: inside its carriageway
        for a, b in sorted((a, b) for c, a, b in areas if c in ("median", "island")):
            if b - a > ISLAND:
                continue
            if a >= r - 0.5 and a - r <= 0.75:   # right of the run
                j = int(np.searchsorted(offs, b + STEP))
                if j < len(offs) and M[k, j] & 1:
                    far = float(offs[run_end[k, j]]) + half
                    if not any(b < o < far for o in others):
                        medians.append((r, float(offs[j]) - half))
                        r, kerb[1] = far, run_end[k, j] < len(offs) - 1
            elif b <= l + 0.5 and l - b <= 0.75:
                j = int(np.searchsorted(offs, a - STEP, side="right")) - 1
                if j >= 0 and M[k, j] & 1:
                    far = float(offs[run_start[k, j]]) - half
                    if not any(far < o < a for o in others):
                        medians.append((float(offs[j]) + half, l))
                        l, kerb[0] = far, run_start[k, j] > 0
    beds = sorted((a, b) for c, a, b in areas if c == "tram" and b - a > 1.0)
    on_bed = lambda t: any(a - 0.1 <= t <= b + 0.1 for a, b in beds)   # noqa: E731
    bed = False
    for a, b in beds:   # a separate bed cuts the share at its edge (the line itself on a bed: left as it is)
        if a <= 0 <= b:
            continue
        if 0 < a < r:
            r, kerb[1], bed = a, False, True
        elif l < b < 0:
            l, kerb[0], bed = b, False, True
    trk = sorted(float(t[0]) for t in tracks if not on_bed(float(t[0])))
    # another road's line in the run: half way to it, or the middle of the tracks between
    right = [o for o in others if 0.5 < o < r]
    left = [o for o in others if l < o < -0.5]
    cut = [None, None]   # ("axis": the limit is half way to another road's line, with nothing between)
    if right:
        o = min(right)
        between = [t for t in trk if 0 < t < o]
        r, kerb[1], cut[1] = (sum(between) / len(between) if between else o / 2), False, None if between else "axis"
    if left:
        o = max(left)
        between = [t for t in trk if o < t < 0]
        l, kerb[0], cut[0] = (sum(between) / len(between) if between else o / 2), False, None if between else "axis"
    parks = [(a, b) for c, a, b in areas if c == "parking" and not (a <= 0 <= b)]
    lot = next(((a, b) for c, a, b in areas if c == "parking" and a <= 0 <= b), None)
    far = ACROSS - STEP   # (a side with no kerb because the road cells ran on to the cast's end)
    return {"lot": lot, "lim": [l, r], "kerb": kerb, "tracks": trk, "bed": bed, "median": medians, "parks": parks,
            "moved": [False, False], "cut": cut, "open": [not kerb[0] and l <= -far, not kerb[1] and r >= far]}


def parking(k, s, l, r, polys, tagged, oneway, cls, tracks, row, offs, zone, heur):
    """A station's parking at its two kerbs: ((width, source), (width, source)), the first source that says so."""
    out = []
    mid = (l + r) / 2
    for side in (0, 1):
        shared = not s["kerb"][side] and s["cut"][side] == "axis"   # (a row of parking between two roads' lines)
        if not s["kerb"][side] and not shared:
            out.append((0.0, None))
            continue
        edge = r if side else l

        def strip(a, b, side=side, edge=edge):
            """The width at this kerb of a piece [a, b] across the station; 0 when it is not at the kerb."""
            if side:
                if b < edge - PARK_REACH or a >= edge or a <= mid:
                    return 0.0
                return edge - max(a, l)
            if a > edge + PARK_REACH or b <= edge or b >= mid:
                return 0.0
            return min(b, r) - edge
        found = None
        for src, pieces in ((0, () if shared else [(a, b, orient_by_depth(b - a)) for a, b in s["parks"]]),
                            (1, [(a, b, o) for a, b, c, o in polys if c == 1]),
                            (2, [(a, b, o) for a, b, c, o in polys if c == 2])):
            w, o = max(((strip(a, b), o) for a, b, o in pieces), default=(0.0, 0))
            if w >= PARK_MIN:
                found = (w, src + 10 * o)
                break
        if shared:
            found = found or (0.0, None)
        if found is None and tagged and tagged[side] is not None:
            found = (tagged[side][0], 3 + 10 * tagged[side][1]) if tagged[side][0] >= PARK_MIN else (0.0, None)
        out.append(found)
    if (out[0] is None or out[1] is None) and ESTIMATE_HOLDS:   # the estimate where nothing says anything of a kerb
        beyond = []
        for side in (0, 1):
            edge = r if side else l
            j0 = int(np.searchsorted(offs, edge))
            js = range(j0, min(len(offs), j0 + int(SIDEWALK / STEP))) if side else range(max(0, j0 - int(SIDEWALK / STEP)), j0)
            beyond.append(any(row[j] & 2 for j in js))
        free = [out[i] is None for i in (0, 1)]
        taken = sum(o[0] for o in out if o)
        el, er = estimate(cls, oneway, (r - l) - taken, tracks, l, r, (s["kerb"][0] and free[0], s["kerb"][1] and free[1]),
                          beyond, zone)
        if el or er:
            heur["§ 25 estimate, stations"] += 1
        out = [o if o is not None else ((w, 4 + 10) if w else (0.0, None)) for o, w in zip(out, (el, er))]
    out = [o if o is not None else (0.0, None) for o in out]
    rows = []
    for a, b, c, o in polys:   # a row of parking inside the carriageway, at neither kerb and not on the edge's own line
        if a <= l + PARK_REACH or b >= r - PARK_REACH or b - a < 1.5 or a <= 0 <= b:
            continue
        if not any(a - RAIL < t < b + RAIL for t in tracks):
            rows.append((a, b, c + 10 * o))
    return tuple(out), rows


def bus_stops(F, path=None):
    """The posts of the timetable's stops that buses or trolleybuses call at, as an array of (x, y) in the city's
    frame (raw/PID_GTFS.zip: the routes of type 3 and 11, their trips' stops); None without the timetable."""
    import csv
    import io
    import zipfile
    path = path or os.path.join(ROOT, "raw", "PID_GTFS.zip")
    if not os.path.exists(path):
        return None
    with zipfile.ZipFile(path) as z:
        rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))   # noqa: E731
        routes = {r["route_id"] for r in rd("routes.txt") if r["route_type"] in ("3", "11")}
        trips = {r["trip_id"] for r in rd("trips.txt") if r["route_id"] in routes}
        called = {r["stop_id"] for r in rd("stop_times.txt") if r["trip_id"] in trips}
        ll = [(float(r["stop_lat"]), float(r["stop_lon"])) for r in rd("stops.txt") if r["stop_id"] in called]
    if not ll:
        return np.zeros((0, 2))
    x, y = F.xy([a for a, _ in ll], [b for _, b in ll])
    return np.stack([np.asarray(x, float), np.asarray(y, float)], axis=1)


def stops_on_edges(posts, P, oneway):
    """Each post on its road edge: {edge: [(m along it, side 0 left or 1 right of a to b, m across from its line,
    from m, to m along it)]}: the nearest edge's line within BAY_NEAR; the bay's reach along the edge is BAY_BACK
    before the post and BAY_ON past it the way the buses at that kerb run (a to b at the right kerb, back at the
    left; a one-way street's way at both)."""
    out = defaultdict(list)
    if posts is None or not len(posts) or not P:
        return out
    ids = list(P)
    lines = np.array([shapely.LineString(P[e]) for e in ids], dtype=object)
    tree = shapely.STRtree(lines)
    pts = shapely.points(posts)
    pi, li = tree.query(pts, predicate="dwithin", distance=BAY_NEAR)
    best = {}
    for p, i, d in zip(pi.tolist(), li.tolist(), shapely.distance(pts[pi], lines[li]).tolist()):
        if p not in best or d < best[p][1]:
            best[p] = (i, d)
    for p, (i, _) in best.items():
        e, line = ids[i], lines[i]
        m = float(shapely.line_locate_point(line, pts[p]))
        a, b = (shapely.get_coordinates(shapely.line_interpolate_point(line, v))[0] for v in (max(m - 1.0, 0.0), min(m + 1.0, line.length)))
        u = (b - a) / (np.hypot(*(b - a)) or 1.0)
        off = float((posts[p][0] - a[0]) * u[1] - (posts[p][1] - a[1]) * u[0])   # (to the right of a to b)
        side = 1 if off > 0 else 0
        way = oneway[e] or (1 if side else -1)
        out[e].append((m, side, off, m - (BAY_BACK if way > 0 else BAY_ON), m + (BAY_ON if way > 0 else BAY_BACK)))
    return out


def with_bays(park, sides, l, r, tracks, oneway, lanes, widest):
    """A station's kerb strips with a bus bay at the kerbs of `sides` (0 left, 1 right: a bus stop's post stands
    there): where the carriageway leaves BAY_ROOM m beside its lanes at their widest, the strips other sources give
    and the tram's space, a strip BAY m wide at each such kerb no other source has a strip at, as long as the lanes
    keep BAY_LANE m each and the bay is BAY_ROOM wide. A bay is a kerb strip nobody drives on, its source `bus stop`
    (a stop in the lane has no room: none)."""
    n = max(1, lanes[0] or lanes[1]) if oneway else max(1, lanes[0]) + max(1, lanes[1])
    tram = sum(b - a for a, b, _ in tram_spaces(tracks, l, r))
    out = list(park)
    if (r - l) - sum(w for w, _ in out) - tram - n * widest < BAY_ROOM:
        return tuple(out)
    for side in sorted(sides):
        if out[side][0]:
            continue
        w = min(BAY, (r - l) - sum(w for w, _ in out) - tram - n * BAY_LANE)
        if w >= BAY_ROOM:
            out[side] = (w, BAY_SRC + 10)   # (parallel to the kerb)
    return tuple(out)


def bus_lane(s, bus, count, strips, taxi=()):
    """A driving lane OSM tags a bus lane becomes one; its extra is `t` where `taxi:lanes` designates it too."""
    if s[0] != "drive" or s[1] not in bus:
        return s
    which = bus[s[1]]
    n = sum(1 for x in strips if x[0] in ("drive", "bus") and x[1] == s[1])   # (a bus lane as read counts too)
    hit = which == "all" or (which == "kerb" and s[2] == n - 1 and n > 1) or (which == "left" and s[2] == 0 and n > 1) \
        or (isinstance(which, list) and s[2] in which)
    if not hit:
        return s
    also = isinstance(taxi, dict) and s[2] in (taxi.get(s[1]) or ())
    return ("bus",) + s[1:5] + ("t" if also else s[5],)


def edge_record(e, ks, src, tram, shares, strips_at):
    """An edge's record for the file: its strips by identity, each with its edges at every station."""
    cm = lambda v: None if v is None else int(round(v * 100))   # noqa: E731
    keys = {}
    for q, strips in enumerate(strips_at):
        seen = Counter()
        for kind, d, i, a, b, extra in strips:
            key = (kind, d, i, seen[(kind, d, i)])
            seen[(kind, d, i)] += 1
            rec = keys.setdefault(key, {"a": [None] * len(ks), "b": [None] * len(ks), "x": ["-"] * len(ks), "o": ["-"] * len(ks)})
            rec["a"][q], rec["b"][q] = cm(a), cm(b)
            if kind == "parking":
                rec["x"][q], rec["o"][q] = str(src_of(extra)), ORIENT_LETTER[orient_of(extra)]
            else:
                rec["x"][q] = str(extra) if extra is not None else "-"
        if shares[q]:
            for j, (a, b) in enumerate(shares[q]["median"]):
                rec = keys.setdefault(("median", 0, j, 0), {"a": [None] * len(ks), "b": [None] * len(ks), "x": ["-"] * len(ks), "o": []})
                rec["a"][q], rec["b"][q] = cm(a), cm(b)
    order = sorted(keys, key=lambda key: (KINDS.index(key[0]), -key[1], key[2], key[3]))
    return {"e": e, "n": len(ks), "src": "".join(src), "tram": "".join(str(t) for t in tram),
            "kerb": [[cm(s["lim"][0]) if s else None for s in shares], [cm(s["lim"][1]) if s else None for s in shares]],
            "strips": [[KINDS.index(key[0]), key[1], key[2], keys[key]["a"], keys[key]["b"]]
                       + (["".join(keys[key]["x"])] if key[0] in ("drive", "bus", "parking") else [])
                       + (["".join(keys[key]["o"])] if key[0] == "parking" else []) for key in order]}


def counts(table, R, edges):
    """The division's numbers: km by tram kind, parking by source, lanes by count and width, shoulders, the sources."""
    E = R["edges"]
    ds = {}
    for rec in edges:
        ds[rec["e"]] = E["length"][rec["e"]] / 1e6 / rec["n"]   # km a station
    km = Counter()
    lanes_n, width, park, shoulder, src, turned, taxi = Counter(), Counter(), Counter(), 0.0, Counter(), Counter(), 0.0
    by_cls = defaultdict(Counter)
    dropped = narrow = moved = 0
    painted, under = Counter(), 0.0
    for t in table:
        d = ds[t["e"]]
        if t.get("paint"):
            painted[t["cls"]] += d
        under += d if t.get("under") else 0
        src[SRC[t["src"]]] += d
        if t["src"] == "s":
            km[TRAM[t["tram"]]] += d
            by_cls[t["cls"]][TRAM[t["tram"]]] += d
            moved += sum(t["moved"])
        per = Counter()
        for kind, dr, i, a, b, extra in t["strips"]:
            if kind in ("drive", "bus"):
                per[dr] += 1
                w = b - a
                bin_ = "under 2.5" if w < 2.495 else "2.5-3.0" if w < 3.0 else "3.0-3.5" if w < 3.5 else \
                    "3.5-4.0" if w < 4.0 else "4.0-4.5" if w <= 4.505 else "over 4.5"
                width[("on the rails" if extra == "1" else "bus lane" if kind == "bus" else bin_)] += d
                taxi += d if extra == "t" else 0
            elif kind == "parking":
                park[SOURCES[src_of(extra)]] += d
                turned[ORIENT[orient_of(extra)]] += d
            elif kind == "shoulder":
                shoulder += d
            elif kind == "cycle":
                km["cycle lane"] += d
        for dr, n in per.items():
            lanes_n[n if dr else "one for both ways"] += d
        dropped += t["dropped"]
        narrow += t["narrow"]
    r1 = lambda c: {str(k): round(v, 1) for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))}   # noqa: E731
    return {"edges": len(edges), "stations": len(table),
            "km by source": r1(src),
            "carriageway km by tram kind (the survey's stations)": r1({k: km[k] for k in TRAM}),
            "the same by OSM class": {c: r1(v) for c, v in sorted(by_cls.items())},
            "parking strip km by source": r1(park), "parking strip km by orientation": r1(turned),
            "bus lane km open to taxis (taxi:lanes)": round(taxi, 1),
            "edge-direction km by lanes": r1(lanes_n),
            "lane km by width": r1(width),
            "shoulder km": round(shoulder, 1), "cycle lane km": round(km["cycle lane"], 1),
            "stations where a lane OSM counts has no place": sum(1 for t in table if t["dropped"]),
            "lanes dropped there": dropped,
            "stations with a lane under 2.5 m": narrow,
            "kerbs moved to their neighbours' median (a mouth)": moved,
            "km with the lanes' edges on the photo's painted lines": round(sum(painted.values()), 1),
            "stations with the lanes' edges on the photo's painted lines": sum(1 for t in table if t.get("paint")),
            "painted km by OSM class": r1(painted),
            "stations divided as their picture was read": sum(1 for t in table if t.get("read")),
            "km under a level over the road (not read, not sampled)": round(under, 1)}


def write(edges, R, numbers, path=OUT):
    import sources
    n_s = sum(rec["src"].count("s") for rec in edges)
    n_o = sum(len(rec["src"]) for rec in edges) - n_s
    n_r = numbers.get("stations divided as their picture was read", 0)
    n_p = numbers.get("stations with the lanes' edges on the photo's painted lines", 0)
    park = Counter()
    for rec in edges:
        for s in rec["strips"]:
            if KINDS[s[0]] == "parking":
                for ch in s[5]:
                    if ch != "-":
                        park[int(ch)] += 1
    doc = {"format": 1, "roads": R["build"], "station": STATION, "kinds": list(KINDS), "sources": list(SOURCES),
           "tram": list(TRAM), "srcs": SRC, "edges": edges, "counts": numbers}
    doc["provenance"] = sources.stamp("carriageway.py", {
        "edges": sources.entry("streets", [n_s, 0, n_o], "stations"),
        "lanes": sources.entry("lanes", [n_r, n_p, n_s - n_r - n_p, n_o], "stations"),
        "parking": sources.entry("parking", [park[READ_SRC], park[0], park[1], park[2] + park[3], park[4]], "stations with a strip")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(path)


# ---------------------------------------------------------------------------------------------------------------------
# the calibration set

RULES = {
    "lanes, painted": "the photo shows painted lines along the street: the lanes' edges are on them, the count the "
                      "rules' unless the paint leaves no room for it or shows a lane more",
    "tram shared": "a lane OSM counts does not fit beside the tram's space at 2.5 m: cars drive on the rails",
    "tram reserved": "every lane OSM counts fits beside the tram's space (the track's axis ± 1.75 m): nobody drives on the rails",
    "tram bed": "the survey's tram area beside the carriageway is a separate bed: the carriageway ends at its edge",
    "parking, survey": "the survey's parking area inside the carriageway is a parking strip",
    "parking, TSK": "TSK's parking section or reserved stall at the kerb is a parking strip as deep as its polygon",
    "parking, OSM area": "OSM's street-side parking area at the kerb is a parking strip as deep as its polygon",
    "parking, OSM tag": "OSM's parking:<side> tag is a parking strip of 2 m (parallel), 4 m (diagonal) or 5 m (perpendicular)",
    "parking, estimate": "§ 25: a residential or unclassified street outside the paid zones wide enough for 3 m a "
                         "direction beside it has a 2 m parking strip at a kerb with a sidewalk",
    "lanes, do not fit": "fewer lanes than OSM counts fit at 2.5 m: the lanes that fit, or one narrow lane a direction",
    "car park": "a car park's aisle (the line runs inside a parking area of the survey, or OSM tags the way "
                "service=parking_aisle): what is left beside its lanes is its stalls",
    "lanes, one both ways": "a two-way street with under 5 m to drive on is one lane used both ways",
    "lanes, shoulder": "the lanes are capped by the road's class and the rest is a shoulder at the kerb",
    "lanes, tagged": "OSM's lanes share the carriageway evenly",
    "lanes, untagged": "no lanes tagged: one lane a direction shares the carriageway evenly",
    "OSM's line": "no surveyed carriageway under the line: OSM's lanes about its line at the class's width",
}


def class_of(t):
    """The class of a station for the sample: the rule that decided the most about it."""
    if t["src"] != "s":
        return "OSM's line" if t["src"] == "o" else None   # (outside the surface, on a bridge: nothing to hold it to)
    if t.get("under"):
        return None   # (under a bridge's deck: the photo shows the deck)
    if t.get("paint"):
        return "lanes, painted"
    if t["tram"] == 3:
        return "tram shared"
    if t["tram"] == 2:
        return "tram reserved"
    if t.get("lot"):
        return "car park"
    srcs = {src_of(x[5]) for x in t["strips"] if x[0] == "parking"}
    for i, name in ((4, "parking, estimate"), (1, "parking, TSK"), (2, "parking, OSM area"), (3, "parking, OSM tag"),
                    (0, "parking, survey")):
        if i in srcs:
            return name
    if t["tram"] == 1:
        return "tram bed"
    if any(x[0] == "drive" and x[1] == 0 for x in t["strips"]):
        return "lanes, one both ways"
    if t["dropped"] or t["narrow"]:
        return "lanes, do not fit"
    if any(x[0] == "shoulder" for x in t["strips"]):
        return "lanes, shoulder"
    return "lanes, tagged" if t["tagged"] else "lanes, untagged"


def signature(strips):
    """A station's division as text: a reading of it on the orthophoto holds while this is the same (each strip's kind,
    direction, edges to 0.1 m, a lane on the rails and a parking strip's source; not what is derived from them)."""
    def mark(k, x):
        return "" if x is None else src_of(x) if k == "parking" else x
    return "|".join(f"{k}{d}:{a:.1f}:{b:.1f}:{mark(k, x)}" for k, d, _, a, b, x in sorted(strips, key=lambda s: (s[3], s[4])))


def readings(path, of):
    """The set's readings that still hold: {id: {"v", "note", "sig"}} of `read` in the file at `path`, each a station
    judged on an orthophoto close-up by whoever built the set (not the maintainer's answer), kept while the station is
    a member (`of`: {id: station}) and its division is as it was read."""
    try:
        with open(path, encoding="utf-8") as f:
            had = json.load(f).get("read") or {}
    except (OSError, ValueError):
        return {}
    return {k: r for k, r in had.items() if k in of and r.get("sig") == signature(of[k]["strips"]) and r.get("v") in ANSWERS}


def station_id(R, t, st):
    """A station's identity: OSM's way and its place to the metre (the same while the road graph's edges are)."""
    return f"w{R['edges']['way'][t['e']]}@{round(float(st['x'][t['k']]))},{round(float(st['y'][t['k']]))}"


def card(R, P, t, st, table_by_edge, cls):
    """A station's card: every strip of its edge drawn at its width over ±3 stations, the station's own labelled."""
    k, e = t["k"], t["e"]
    x, y = float(st["x"][k]), float(st["y"][k])
    rows = table_by_edge[e]
    q = next(i for i, r in enumerate(rows) if r["k"] == k)
    near = rows[max(0, q - 3): q + 4]
    lines, legend = [], []
    for kind, d, i, a, b, extra in t["strips"]:
        pts = []
        for r in near:
            m = next((s for s in r["strips"] if s[:3] == (kind, d, i)), None)
            if m:
                c = (m[3] + m[4]) / 2
                kk = r["k"]
                pts.append([round(float(st["x"][kk] + st["nx"][kk] * c), 2), round(float(st["y"][kk] + st["ny"][kk] * c), 2)])
        if len(pts) < 2:   # a strip of this station alone: a short piece along the street
            c = (a + b) / 2
            ux, uy = -float(st["ny"][k]), float(st["nx"][k])
            pts = [[round(x + st["nx"][k] * c - ux * 4, 2), round(y + st["ny"][k] * c - uy * 4, 2)],
                   [round(x + st["nx"][k] * c + ux * 4, 2), round(y + st["ny"][k] * c + uy * 4, 2)]]
        name = "on the rails" if extra == "1" else \
            f"{ORIENT[orient_of(extra)]} parking ({SOURCES[src_of(extra)]})".replace("unknown ", "") if kind == "parking" else \
            {"drive": "lane", "bus": "bus and taxi lane" if extra == "t" else "bus lane", "cycle": "cycle lane",
             "shoulder": "shoulder", "tram": "tram space"}[kind]
        arrow = " →" if d == 1 else " ←" if d == -1 else " ↔" if kind == "drive" else ""
        label = f"{name}{arrow} {b - a:.1f} m"
        lines.append({"pts": pts, "w": round(max(0.3, b - a - 0.15), 2), "label": label,
                      "color": COLORS["rails" if extra == "1" else kind]})
        legend.append(label)
    E = R["edges"]
    lanes = E["lanes"][e]
    told = f"OSM: {R['classes'][E['cls'][e]]}, " + ("one-way, " if E["oneway"][e] else "two-way, ") + \
        (f"lanes {lanes[0]}+{lanes[1]}" if lanes[0] or lanes[1] else "no lanes tagged")
    wide = f"; kerb to kerb {t['lim'][1] - t['lim'][0]:.1f} m" if t["lim"] else ""
    mk = f"; TSK MK {'I II III IV'.split()[t['mk'] - 1]}" if t["mk"] else ""
    return {"kind": "carriageway", "id": station_id(R, t, st), "x": round(x, 2), "y": round(y, 2), "class": cls,
            "title": f"{cls}: {told.split(',')[0][5:]}", "way": E["way"][e], "edge": e,
            "info": f"{told}{mk}{wide}. From the left of the edge's direction: " + ", ".join(
                lb for _, lb in sorted(zip([s[3] for s in t['strips']], legend))) + f". Tram: {TRAM[t['tram']]}.",
            "lines": lines, "options": list(ANSWERS)}


def verdicts(reviews, ids):
    """{id: (answer, note)} of the newest answer to each of the set's cards, from the answer stores."""
    out = {}
    if not os.path.isdir(reviews):
        return out
    for f in sorted(os.listdir(reviews)):
        if not f.endswith(".json"):
            continue
        try:
            with open(os.path.join(reviews, f), encoding="utf-8") as fh:
                items = json.load(fh).get("items", {})
        except (OSError, ValueError):
            continue
        for rec in items.values():
            if rec.get("kind") == "carriageway" and rec.get("id") in ids and rec.get("v") in ANSWERS:
                if rec["id"] not in out or rec.get("t", 0) > out[rec["id"]][2]:
                    out[rec["id"]] = (rec["v"], rec.get("note", ""), rec.get("t", 0))
    return out


def sample(inp, table, st, reviews, path=SET, log=print):
    """reports/review/carriageway.json: review_rule's sample of each class of stations."""
    import review_rule
    R = inp["R"]
    E = R["edges"]
    P = {}
    by_edge = defaultdict(list)
    for t in table:
        by_edge[t["e"]].append(t)
    members, of = defaultdict(list), {}
    for t in table:
        c = class_of(t)
        if c is None or E["length"][t["e"]] < 30000:   # (a short edge is a junction's: its mouths, not a street's profile)
            continue
        key = station_id(R, t, st)
        if key in of:
            continue
        of[key] = t
        members[c].append(key)
    got = verdicts(reviews, set(of))
    told = {k: (None if v[0] == "unsure" else v[0] == "right") for k, v in got.items()}
    # the stations read on the orthophoto while the set was built: decided like an answer, but for the maintainer's own
    read = readings(path, of)
    # (an answer of "unsure" leaves the reading standing: the maintainer, 2026-12-11, on such cards: "when unsure you
    # can read them again close up with different color highlight to see the white road marks")
    seen = {k: r["v"] == "right" for k, r in read.items() if r["v"] != "unsure" and told.get(k) is None}
    # (an answer against a rule does not split its class: the answers are the rule's score, not its decision.) A station
    # read right is decided; one that could not be read (shadow, a yard) is passed over for the class's next (the
    # maintainer, 2026-12-10: "if some images are hard to read then pick another similar place"); one read wrong keeps
    # its card, for the maintainer to see what the rule does there
    decided = {k: True for k in told if told[k] is not None} | {k: True for k in seen if seen[k]} \
        | {k: None for k, r in read.items() if r["v"] == "unsure" and k not in told}
    classes, cards, _ = review_rule.plan(members, {c: RULES[c] for c in members}, decided, n=review_rule.SAMPLE)
    for c in classes:
        mine = [k for k in members[c["class"]] if k in seen]
        c["against"] = sum(1 for k in members[c["class"]] if told.get(k) is False or seen.get(k) is False)
        c["read"] = {"right": sum(seen[k] for k in mine), "wrong": sum(not seen[k] for k in mine)}
    found = []
    for k, c in sorted(cards.items(), key=lambda kv: (list(RULES).index(kv[1]), kv[0])):
        one = card(R, P, of[k], st, by_edge, c)
        if k in read:   # (what was read there, on its card)
            one["info"] += f" Read on the orthophoto: {read[k]['v']}" + (f" ({read[k]['note']})." if read[k].get("note") else ".")
        found.append(one)
    doc = {"schema": 1, "issue": ISSUE, "line": "city", "roads": R["build"], "answer_key": "id",
           "title": "The carriageway's division: lanes, parking and the tram's space at sampled stations",
           "rule": "Each card is one station of a street with its strips drawn at their widths (white lanes, red a lane "
                   "on the rails, blue parking, violet the tram's space, grey a shoulder, green a cycle lane, amber a bus "
                   "lane). Turn the orthophoto on and say whether the division is right; the answers are the rules' score. "
                   "Each class's sample was read on orthophoto close-ups when the set was built (`read`, each class's "
                   "count; a station that could not be read was passed over for the next): the cards are the stations "
                   "read as wrong, each saying what was seen, and any not read yet.",
           "classes": classes, "findings": found,
           "read": {k: {**r, "class": class_of(of[k])} for k, r in sorted(read.items())}}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    log(f"{len(found)} cards in {len(classes)} classes: " + ", ".join(f"{c['class']} {c['cards']}/{c['members']}" for c in classes))
    return doc


def score(reviews, path=SET):
    """The answers per class: {class: {answer: n}}, with the share right of those not unsure; and beside them the
    set's own readings on the orthophoto (`read`), which an answer to the same station replaces unless it is "unsure":
    the reading of such a station stands."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    cls = {c["id"]: c["class"] for c in doc["findings"]}
    read = doc.get("read") or {}
    got = verdicts(reviews, set(cls) | set(read))
    out, mine = defaultdict(Counter), defaultdict(Counter)
    for k, (v, _, _) in got.items():
        out[cls.get(k) or read[k]["class"]][v] += 1
    for k, r in read.items():
        if k not in got or got[k][0] == "unsure":
            mine[r["class"]][r["v"]] += 1
    rows = {}
    for c in [x["class"] for x in doc["classes"]]:
        n, m = out.get(c, Counter()), mine.get(c, Counter())
        judged = sum(v for a, v in n.items() if a != "unsure")
        both = judged + sum(v for a, v in m.items() if a != "unsure")
        rows[c] = {**{a: n.get(a, 0) for a in ANSWERS}, "cards": sum(1 for v in cls.values() if v == c),
                   "right of judged": round(n.get("right", 0) / judged, 2) if judged else None,
                   "read on the orthophoto": {a: v for a, v in m.items() if v},
                   "right of answered and read": round((n.get("right", 0) + m.get("right", 0)) / both, 2) if both else None}
    return rows


def picture(table, st, x0, y0, half, out):
    """The division over the orthophoto round (x0, y0), `half` m each way: every strip's outline in its colour, half a
    station either way, a driving lane's in magenta: white, or a filled band, hides the painted marks a reading goes by
    (the maintainer, 2026-12-11). tools/place_picture.py's photo, cached beside the picture; looked at, never
    committed."""
    from PIL import Image, ImageDraw
    import place_picture as pp
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img = pp.ortho(x0, y0, half, os.path.splitext(out)[0] + ".ortho.png").convert("RGBA")
    px = pp.to_px(x0, y0, half)
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))   # noqa: E731
    by_edge = defaultdict(list)
    for t in table:
        by_edge[t["e"]].append(t)

    def at(k, c):
        return px(float(st["x"][k] + st["nx"][k] * c), float(st["y"][k] + st["ny"][k] * c))
    for rows in by_edge.values():
        if not any(abs(st["x"][r["k"]] - x0) < half + 15 and abs(st["y"][r["k"]] - y0) < half + 15 for r in rows):
            continue
        for q, r in enumerate(rows):
            k = r["k"]
            ux, uy = -float(st["ny"][k]), float(st["nx"][k])
            for kind, dr, i, a, b, extra in r["strips"]:
                col = rgb(READ_COLORS.get(kind, COLORS[kind]) if extra != "1" else COLORS["rails"])
                # half a station either way (the strip as this station has it)
                h = STATION / 2 * 0.96
                quad = []
                for c, sg in ((a + 0.08, -1), (b - 0.08, -1), (b - 0.08, 1), (a + 0.08, 1)):
                    X = float(st["x"][k] + st["nx"][k] * c + ux * h * sg)
                    Y = float(st["y"][k] + st["ny"][k] * c + uy * h * sg)
                    quad.append(px(X, Y))
                d.line(quad + [quad[0]], fill=col + (255,), width=2)
            if r["lim"]:
                for c in r["lim"]:
                    d.line([at(k, c - 0.01), at(k, c + 0.01)], fill=(255, 255, 0, 255), width=4)
            if r["src"] != "s":
                d.ellipse([at(k, 0)[0] - 3, at(k, 0)[1] - 3, at(k, 0)[0] + 3, at(k, 0)[1] + 3], fill=(255, 0, 0, 255))
    Image.alpha_composite(img, over).convert("RGB").save(out, quality=90)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--box", help="x0,y0,x1,y1 in the city frame: the edges with a station in it (write with --out)")
    ap.add_argument("--out", help="write the file here instead of data/city.carriageway.json")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--json", help="the counts, written here")
    ap.add_argument("--sample", action="store_true", help="write reports/review/carriageway.json")
    ap.add_argument("--score", action="store_true", help="the answers per class; builds nothing")
    ap.add_argument("--reviews", default=os.path.join(ROOT, "reports", "reviews"))
    ap.add_argument("--picture", help="x,y[,half]: the division over the orthophoto there (reports/places/), written "
                                      "to --picture-out; builds the box round it only, writes nothing else")
    ap.add_argument("--picture-out")
    ap.add_argument("--turn-lanes", action="store_true", help="build the lanes read as beginning before a junction too: not before "
                                                              "cars change lane to reach a turn (#1508)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.score:
        print(json.dumps(score(a.reviews), indent=1, ensure_ascii=False))
        return 0
    box = [float(v) for v in a.box.split(",")] if a.box else None
    if a.picture:
        v = [float(x) for x in a.picture.split(",")]
        x0, y0, half = v[0], v[1], (v[2] if len(v) > 2 else 60.0)
        _, table, st, _ = build(read_inputs(print), [x0 - half - 30, y0 - half - 30, x0 + half + 30, y0 + half + 30])
        print(picture(table, st, x0, y0, half, a.picture_out or os.path.join(ROOT, "reports", "places",
                                                                              f"carriageway_{x0:.0f}_{y0:.0f}.jpg")))
        return 0
    if box and not (a.out or a.no_write or a.sample):
        raise SystemExit("carriageway: a --box build is not the city's file: give --out or --no-write")
    if not box:      # (the city's division, wherever it is written: without them it would look whole and be another one)
        miss = sources_missing()
        if miss:
            raise SystemExit(f"carriageway: the city's division needs {', '.join(miss)}: python -I tools/snapshot.py fetch")
    t0 = time.perf_counter()
    inp = read_inputs(print)
    t_read = time.perf_counter() - t0
    edges, table, st, extra = build(inp, box, turn_lanes=a.turn_lanes)
    numbers = counts(table, inp["R"], edges)
    numbers["heuristics"] = extra["heuristics"]
    numbers["seconds"] = {"read": round(t_read, 1), **extra["seconds"]}
    # (the street's line laid on its carriageway, the strips moved onto it: tools/street_lay.py, rule 9)
    import street_lay
    t1, E = time.perf_counter(), inp["R"]["edges"]
    read = defaultdict(list)
    for t in table:
        read[t["e"]].append(t["read"])
    numbers["laid"] = street_lay.apply(edges, E, {r["e"]: points(E["xy"][r["e"]]) for r in edges}, street_lay.ring(E),
                                       (KINDS.index("drive"), KINDS.index("bus")), print, read,
                                       {r["e"]: r.pop("first") for r in edges if "first" in r})
    numbers["seconds"]["laid"] = round(time.perf_counter() - t1, 1)
    if not a.no_write and not (box and not a.out):
        size = write(edges, inp["R"], numbers, a.out or OUT)
        numbers["bytes"] = size
        try:
            import brotli
            numbers["brotli"] = len(brotli.compress(open(a.out or OUT, "rb").read(), quality=9))
        except ImportError:
            pass
    numbers["seconds"]["all"] = round(time.perf_counter() - t0, 1)
    try:
        import psutil
        mi = psutil.Process().memory_info()
        numbers["peak MB"] = round(getattr(mi, "peak_wset", mi.rss) / 2**20)
    except ImportError:
        pass
    if a.sample:
        sample(inp, table, st, a.reviews)
    text = json.dumps(numbers, indent=1, ensure_ascii=False)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
