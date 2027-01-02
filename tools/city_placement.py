# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands on the track, placed per edge of the city's graph and direction (#1025; #715 step 4, for #34): the
signals with their rules' outputs, the stops with their signs and stop points, the crossings over the track, and the
speeds where one edge carries both directions.

    python -P -E tools/city_placement.py            # data/city.placement.json
    python -P -E tools/city_placement.py --check    # the five lines' own direction against their line files, and the
                                                    # counts of their second direction (reports/city_placement.check.json)

**The rules** are tools/placement.py's, which place a line's signals and stop points along its route; here they run
along walks over the graph: every route of the timetable (data/city.routes.json, one a shape), and for an edge and
direction no route takes, the track through it continued CHAIN m either way by the straightest pass
(tools/track_paths.py), in the way trams run there (data/city.speeds.json `dir`; both ways where it is not known). The
inputs are the city's as a line's build reads them for its corridor: OSM's traffic signals, crossings, roads and tram
crossings from the snapshot's extract (tools/osm_local.py; the reaches and groups of placement.point_kind and
raw_signals), the stops bound to their platforms and signs (data/city.stops.json, data/city.platforms.json `points`,
tools/stop_points.py), the survey's areas (data/city.dtm.json) for the Vienna-type stops, the timetable package's
request stops (data/tram.gtfs.zip). A road's conflict with the track is found once per edge (the first point of each
of its segments within HIT m of the track, as placement.route_conflicts walks it) and read along each walk.

**A place** is [edge, m]: m along the edge from its first node (this graph's `build`); `dir` 1 is the way from the
edge's first node, -1 back. The page reads a list along any route by its edges (src/graphRoute.js).

**Signals** (`signals`): one where walks find it on the same edge and direction within SAME m of each other (its `s0`);
`id` OSM's first traffic signal of its junction, `dir` the way at `at`; `goDir` the way its GO aspect shows (src/game.js:
the route's heading TURN rad or more left or right from 5 m before the conflict to 30 m past it, else straight; where
the route takes one reviewed switch from the earlier of the approach anchor and the stop line
to LAMP_SIGNAL m past the conflict, the way that switch's lamp names: signal_ways, lamp_names),
`distant` true where a distant signal stands before it (src/game.js _initDistantSignals: where the tightest radius
DISTANT_LOOK m before it is under DISTANT_R m, not within DISTANT_FIRST m of the walk's start, DISTANT_GAP m past the
last one's main signal, nor with another signal within DISTANT_CLEAR m before it), DISTANT_BACK m before it along the
way each route came, which the route measures (approaches meeting before the signal would put a place on tracks a
few m apart, line 23 s 7685: one route's not on the other's), `backCross`
where the opposite track passes its conflict (every track within BACK_REACH m running the other way, nearest first, one
place each: oncoming trams stop there on red; a route takes the first its back route passes, so a junction's turning
tracks beside the straight one do not hide it; #1057). Where the walks through it decide differently
(their routes part before the conflict ahead, or the stops before it differ), the record is the one of the most trips
and `ways` holds the rest by the leg the walks leave the track they share by (`leg`: the end key `edge*2+end` of the
edge entered, src/trackGraph.js endKey; null: the walk ends first) or, where they part only behind it, by the leg
they arrive by (`from`: the end key of the edge left), each with the fields that differ, `none` where a walk has no
signal there. A route takes the first listed it passes (`leg` within AHEAD pieces on, `from` within AHEAD before, on that pass of the head). `walks`: how many walks it was placed on.
One head an approach (`one_head`, #1234): heads on two legs just past a facing switch, or on one with another on its
trunk, or two at one stop line, are one signal, the others its `ways` by their legs and `merged` the heads it was.
Where other tracks join at that fork's node, `lines` [[edge, m, dir], ...] are its stop lines on them (#1607); `at` lies
on the track of the most trips. A route has every head whose stop line it passes its way, its s0 on it or not
(src/placementAlong.js signalRecords).

A line at its junction's edge with no signal of the survey's past it but one before it goes back to that signal (`rule`
surveySignal, to_signals, #1035).

**Stops** (`stops`): per platform, keyed by the timetable's stop id (one a platform and direction): the stop point the
stop rules give (`point`: beside the sign, else STOP_AHEAD past the timetable's point), the sign (`sign`, `signSrc`,
`signOff` where its pole stands clear of the track), the platform's ends along the track (`p0`, `p1`), the timetable
point's side and offset (`side`, `off`), `request`, `vienna` (the kerb's offset or null); and its platform as the game
reads it (#1058, tools/stop_platform.py: `inner`, `outer`, `surveyed`, `standIn`, `shelterOuter`, `band`, m right of
the track; `strip`, the strip the page draws; `post` [place, off], its sign's pole; `shelter` [place, off, model], a rule's shelter
where no surveyed one stands near).

**Crossings** (`crossings`): OSM's pedestrian, tram and level crossings, each on every edge within its reach, no
direction; and the roads and footways over the track (`roads`): where each OSM way crosses an edge, with its kind.

**Switches** (`switches`, #1057): each facing switch a walk passes the way it faces it, keyed by its trunk (`trunk`: the
end key `edge*2+end` it is faced from, src/trackGraph.js), `dir` and `at` its fork on the edge arrived by: where the
overhead contact that works it hangs (`contact`: src/game.js's rule, CONTACT_BACK m before the switch, moved out of
where a tram stands at a stop or a signal with its pantograph under it, PANTO m behind the front: the walk's own stops
and every stop of the city's list whose stop point it passes, as the contact hangs in the wire for every tram there,
the line 17 of Vozovna Kobylisy that passes U864Z4P without stopping too; and a contact of a
switch following within FOLLOW m at least CONTACT_GAP m after the one before), so its sign too (src/gameView.js: a
contact sign at the contact), the switch's indicator (`indicator`, INDICATOR_BACK m before it, where the line game hangs
it) and the city's lamp of it (`lamp` [x, y, mount] beside the track, or null: hang_lamps; `lampShows` how it shows
its ways; `number` on its plate and, where one graph fork represents two numbered switches, `secondNumber` on
the second lamp's plate (`secondLamp` [x, y, mount]): number_switches), and for a speed switch
of data/truth.json `speed-switches` (at its number's fork, else its OSM node: speed_switches) (`speed`: its `number`, speeds, and
R01's elements: the number plate, the call signal, the entry signal at PLATE, CALL, ENTRY m before it, the switch
signal at its frog, `frog` m past it where the other leg lies a gauge off), and where the route turns at it (`turn`:
src/indicators.js junctionTurns, the side its trams blink to where it turns over IND_TURN within IND_RUN m past the
switch, and `to`, where the heading has turned 80 % of the way: the blinking ends; null where it goes on). The contact depends on the stops and
signals before the switch, and a signal's stop line on the way out: where walks decide it differently, the record is the
one of the most trips and `ways` holds the others by the leg they leave by (`leg`) or arrive by (`from`), as a signal's. A place before the walk's start
is null.

**The overhead line's supports** (`supports`, #1145): the feature layer's (data/city.features.json, tools/catenary.py
city_records) as the game reads them along a route, each [x, y, 1 on a wall, [[edge, span, side, lat], ...]] (`span` m
along the edge, `side` +1 left the edge's way, `lat` m off the track; the two ends of a rope in a junction's web, 2 where
one is in the air, tools/overhead_webs.py): the signs and signals hang from the spans
(src/gameView.js), the catenary check reads them. The tiles draw them (tools/tile_features.py). **Shelters**
(`shelters`): the surveyed ones' [x, y] (the feature layer's `shelter` records that src/platforms.js shelterOf takes:
1 m long or more, over a metre wide): a rule's shelter gives way to one near it (src/platforms.js), and the tiles draw
them.

**Speeds** (`speeds`): the edges trams run both ways on whose OSM ways post a speed per direction
(`maxspeed:forward` / `:backward`): {edge: [[from, to, km/h], ...] for the way back}; an edge not listed has one speed
both ways (data/city.speeds.json `runs`).
"""
import argparse
import bisect
import csv
import heapq
import io
import itertools
import json
import math
import re
import os
import sys
import time
import zipfile
from collections import Counter, defaultdict

import numpy as np
import shapely
from shapely.geometry import Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import placement as pl  # noqa: E402
import sources  # noqa: E402
import stop_platform  # noqa: E402
import track_graph  # noqa: E402
import track_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.placement.json")
REPORT = os.path.join(ROOT, "reports", "city_placement.check.json")
FORMAT = 1
CHAIN = 300.0    # m of track either way of an edge no route takes: what its signals' rules look at (40 m on, 25 m back,
                 # a platform's 160 m)
SAME = 8.0       # m: a signal's s0 this near on one edge and direction is the same signal on every walk
HIT = 1.2        # m: a road's point this near the track crosses it (placement.route_conflicts)
ALONG = 0.95     # |cos|: a road this much in line with the track runs along it
PIECE_ROUND = 0.006  # m: half a centimetre, the rounding of a route's pieces, and a little
END_REACH = 60.0  # m past a walk's end where a terminus's sign may stand (a route ends at its last timetable point)
BEHIND = 40.0    # m of its walk before a stop's point that its platform and stop type are measured over (31 m and room)
LOOK = 150.0     # m along the walk from a stop's sign where its timetable point and platform are measured
PLATFORM_SIDE, PLATFORM_LEN, PLATFORM_SIGN = 9.0, (10.0, 160.0), 25.0  # (a line's platform match, tools/build_line.py)
POLE_CLEAR = 1.5  # m from the track's centre: a sign's pole nearer stands in the tram's way (tools/build_line.py)
SIGN_SRC = {"truth": "truth", "dtm": "dtmpoints", "osm": "osm"}  # (a point's source as a line's `signSrc`; "rule": none)
LINES = ("17", "22", "23", "37", "9")
PLACE_TOL = 1.0  # m on the ground: two walks' places of a signal this near are one decision
AHEAD = 12       # pieces after a signal's where a route's way out is looked for (its `ways`)
SIG_KEYS = ("s0", "at", "rule", "cross", "edge", "farEdge", "demand", "drop", "hang", "head", "goDir", "distant", "backCross")
# one head an approach (`one_head`, #1234)
SWITCH_PAST = 18.0   # m past a facing switch's fork: heads on two of its legs this near are the approach's one head
HEAD_PAST = 2.0  # m past a stop's sign the signal at its platform's end stops a tram (tools/placement.py platform_rule)
SWITCH_BEFORE = 1.7  # m before the fork that head's stop line stands: the median of the maintainer's 13 placed heads
                     # standing within 4 m before a facing switch (0.2-3.7 m, 2026-12-12)
TRUNK_NEAR = 15.0    # m before a fork: a head on the switch's trunk this near is its approach's head
SAME_AT = 1.0        # m: two heads on one edge and way this near stand at one stop line
DRAWN_RIGHT = 2.4    # m right of its stop line the city page draws a tram head with no pole (src/cityDrive.js lookHeads)
ONE_PLACE = 1.0      # m: heads the page draws this near, facing within 45°, are drawn once (one_place)
# the maintainer's heads of an approach (data/truth.json tramHeadPlaces, tools/city_heads.py --approach-review, #1234)
PLACED_REACH = 8.0   # m from the track a head the maintainer clicked stands, on its right
POLE_TRACKS = 4.0    # m past the track nearest a kept head's pole the tracks it stands for lie (fact_here): a double
#                     track's other one, 3.0-3.4 m off, not a corridor beside the street (Nádraží Braník's 14.7 m)
PLACED_AHEAD = 5.5   # m past its stop line a head stands (tools/city_heads.py HEAD_AHEAD: the answers' median)
COMMON_REACH = 6.0   # m from a track a head of one answer for its tracks side by side stands abreast of its stop line
FOUL = 3.5   # m from a crossing track's centre a stop line stands at least: a tram nearer blocks that track
#              (the T3's 2.5 m and 0.3 m of sway, 2.8 m, is the least; the maintainer on the answers, 2026-12-12, #1234:
#              "better with more space available than just the minimum": at 3.5 m 8 of the 45 answered stop lines
#              move back, median 14.5 m, most 20.5 m; at 2.8 m 7)
CLEAR_BACK = 40.0   # m before its head a stop line clear of the other tracks is looked for; none: it stays, logged
BODY = 30.4   # m behind the stop line a tram waiting at it stands clear of them too: a pair of T3s (tools/loop_rests.py
#              DOUBLE). With its front alone clear, stop lines stood in a junction with the tram's body over the tracks
#              behind (the maintainer, 2026-12-12, #1234: "still some left inside junction like Palmovka, Hradčanská")
CLEAR_AHEAD = 60.0   # m past its head a track that crosses or joins the walk's is looked for (a merge's shallow approach)
TOUCH = 0.5   # m from the walk's path a track crosses or joins it (one beside it, the opposite track, never does)
BESIDE = 10.0   # degrees: a track running alongside the walk's (within BESIDE of its heading) is clear however near: a
#                double track's other track, 3.0-3.4 m off, nearer than FOUL (Náměstí Míru's 3.33 m), and an interlaced one
#                (Flora in Jičínská, its stop line before the zebra), whose trams the right of way keeps apart (the
#                maintainer, 2026-12-12, #1234)
AT_FORK = 1.0       # m past a facing fork a clicked head's stop line may come out and still be the one before it: PLACED_AHEAD
                    # is a median (of 42 lines three come out 0.1-0.7 m past, each its approach's only head there, then none to 1.9)
MARK_NEAR = 50.0   # m from a head clicked a placed head of its node is its (a stop line moved back clear included)
OWN_BACK = 30.0    # m a placed head's stop line may lie before the line its clicked head gave (clear_stop moves it back)
OWN_SIDE = 1.0     # m off the record's way that line may lie: on its track
PLACED_SPAN = (10.0, 20.0)   # m before the first head of an answer's place and past the last, shown or clicked: every OSM
                             # signal there is the answer's (crossing signals the heads hid stood alone without them:
                             # Kobylisy's tram crossing at the straight branch's head, 0.5 m from it)
ROAD_ALONG = math.cos(math.radians(30))   # a road within 30° of the track's heading runs along it (road_way): a signal
#                                          for its other way is not the tram's; one on a road across the track decides
#                                          no tram's way
# a line the rules set too far on, in the junction's mouth, goes back to the survey's signal before it (`to_signals`, #1035)
SIGNAL_POINTS = ("signal", "light_signal")   # the survey's points of a signal on a pole (tools/signal_carriers.py SIGNALS)
SIGNAL_OUT = (1.0, 6.0)   # m right of the track its signal stands (tools/city_heads.py OUT_MAX)
SIGNAL_CLEAR = 1.6   # m from every track's centreline a signal's pole stands at least (signal_carriers.TRACK_CLEAR)
SIGNAL_AHEAD = 12.0  # m past a line a signal is its own head: the line stays (signal_carriers.AHEAD)
SIGNAL_LEVEL = 0.5   # m past a line a signal still stands level with it, not past it: the routes' own metres differ by
#                     centimetres (one of 237 signals near such a line flipped, -4 to +2 cm; the next stands 0.92 m past)
SIGNAL_BACK = 25.0   # m before it one is looked for (of 22 read on the orthophoto the farthest stood 24.3 m)
SIGNAL_GROUP = 5.0   # m: signals this near one another are one place, its first the line's (either side of a zebra)
SIGNAL_LINE = 4.0    # m before the signal the line stands: the bar painted on the track lies a median 4.1 m before the
#                     pole at 15 of them (2.5-5.9 m; the leaf-off flight of April 2026), the maintainer's first 54 lines 4.2
SIGNAL_CROSS = 15.0  # m past a line a footway's crossing has its head at it (city_heads.CROSS_REACH): the line stays
WAY_KEYS = tuple(k for k in SIG_KEYS if k not in ("s0", "at", "rule", "drop"))
# the facing switches' contacts and signs (src/game.js _initSwitches, _contactPos, _speedSwitchAt; src/gameView.js
# _speedSwitch; #1057)
PANTO = 4.5             # m behind the front: the first car's pantograph, which works the contacts (src/tram.js PANTO_FROM_FRONT)
CONTACT_BACK = 22.0     # m before the switch its contact hangs, out of the stops' and signals' standing zones
CONTACT_GAP, FOLLOW = 4.0, 40.0   # m: contacts of switches following within FOLLOW m keep their order, CONTACT_GAP m apart
INDICATOR_BACK = 8.0    # m before the switch its indicator hangs over the track (the line game's; the city's: hang_lamps)
# the switch's lamp past it on a support right of its ways (hang_lamps; the maintainer, #1252: "the closest pole on the
# right that would be visible from the cab usually, no extreme angles")
LAMP_AHEAD, LAMP_SIDE = 30.0, 10.0  # m: past the switch along its way in, and right of it, a support may stand
LAMP_ANGLE = math.radians(40)       # off ahead from the eye at most, the front at the switch (src/cab.js: 48 half-width)
EYE_BACK = 1.2                      # m the driver's eye sits behind the front (src/cab.js EYE.back)
LAMP_CLEAR = 1.5                    # m from each way's axis a support stands at least (POLE_CLEAR)
LAMP_RUN = 40.0                     # m of each way looked at
# (the maintainer, 2026-12-14, on the pack's lamps: "switch lamp overlapping and hanging directly overhead - put them on
# side, and make sure they're not placed inside buildings"; then: "I wouldn't put in on new posts, put the lamps on
# existing pole or hang it from a wire after a switch, just not directly overhead")
# m past the switch a lamp hangs from the wire where no support serves, in turn: the cab sees a lamp 6.15 m up 8 m ahead
# of the eye (src/models.js), so until the front reaches the switch; then nearer and further along
WIRE_PAST = (8.0, 6.0, 10.0, 4.0, 12.0, 14.0, 16.0, 18.0, 20.0)
WIRE_SIDE = (2.0, 2.5, 3.0, 1.5)    # m from the outermost way's axis it hangs beside the track, in turn
LAMP_SIGNAL = 30.0                  # m past a signal's conflict a switch's lamp names its GO aspect's way (go_dir's)
# m along each way out a switch's lamp reads where it leads, as a signal's GO aspect reads the route (go_dir: 30 m past
# the conflict, its heading over 8 m, TURN rad): two ways turning over TURN to opposite sides show left and right with
# no straight (the maintainer, 2026-12-14: "the signals were right all along, that points to changing the switch aspect
# rule to read the same way ahead like the signals already do")
LAMP_AHEAD_LOOK, LAMP_AHEAD_SPAN = 30.0, 8.0
# a switch's number, on a plate under its lamp (the maintainer, 2026-12-14, a photo of switch 663's): OSM's `ref` of the
# switch node at its fork, the nearest within NUMBER_NEAR m, where every switch node within NUMBER_CLEAR m as near has
# the same (a crossover's trailing switch lies a few metres off; one switch is often a node on both tracks' ways)
NUMBER_NEAR, NUMBER_CLEAR = 4.0, 1.5
LEG_LOOK = 14.0                     # m along a leg for where it leads (src/cityLamps.js LEG_LOOK)
LAMP_BEHIND = (3.0, 8.0, 15.0, 25.0)  # m before the switch: a lamp a building hides from the cab at all of them is unseen
LAMP_JOIN = math.radians(20)        # between two ways into one set of points for one lamp to serve both
LAMP_GAP = 0.8                      # m between two lamps at least (a lamp's box: 0.62 m wide, src/models.js)
LAMP_BOX = 0.62                     # m: a lamp's box's width (src/models.js)
LAMP_PAIR_NEAR = 15.0               # m from a facing switch's fork to the next one on its leg: their lamps may hang
                                    # one behind the other (685P and 685L 4.16 m apart, 517L1 and 517L2 14.7 m)
LAMP_HIDE = 0.25                    # the share of a lamp's box another may cover, seen as the tram comes
LAMP_SEEN = (15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0)   # m before the first fork the cab looks from
LAMP_PAIR = 1.0                     # m between two lamps hung side by side (1.9 degrees apart 30 m off)
BESIDE_ALONG = (0.0, 1.0, -1.0, 2.0, -2.0)   # m along the way in from beside the other lamp a lamp is tried at
FACE_FROM = 15.0                    # m back along the way in, the point a lamp beside the track faces (src/cityLamps.js)
LEG_LOOK = 14.0                     # m along a leg for the side it turns to (src/cityLamps.js LEG_LOOK)
LAMP_OFF = 0.25                     # m from a pole's axis to the tram its lamp hangs
WALL_OUT = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5)   # m from a wall's rosette towards the tram its lamp is tried at
BLD_PAD = 0.3                       # m a lamp keeps from a building's outline (its box 0.3 m deep)
LAMP_NEAR_BLD = 60.0                # m from a switch the buildings are read (LAMP_AHEAD + LAMP_SIDE + room)
PLATE, CALL, ENTRY = 190.0, 160.0, 27.0   # m before a speed switch: its number plate, call signal, entry signal (R01)
SPEED_SWITCH_NEAR = 15.0  # m from the fork a speed switch's OSM node lies (R07 9 m from line 9's, R09 on it)
SWITCH_GAP = 3.0        # m: a facing switch this near the one before is the same place (src/graphRoute.js)
GAUGE, FROG_RANGE = 1.435, (5.0, 25.0)   # (src/graphRoute.js frogAt)
SW_KEYS = ("contact", "indicator", "speed", "turn")
IND_TURN, IND_RUN = math.radians(30), 40.0   # a junction turn the indicators blink for (src/indicators.js TURN, TURN_RUN)
# a signal's way out, the opposite track's crossing, its distant signal (src/game.js _initSignals, _initDistantSignals)
TURN = 0.45             # rad the route turns through the junction: the GO aspect shows left or right
BACK_REACH = 15.0       # m from the conflict the opposite track is looked for
DISTANT_BACK, DISTANT_R, DISTANT_LOOK = 120.0, 110.0, (20.0, 140.0)   # m: a distant signal before a signal hidden in a curve
DISTANT_FIRST, DISTANT_GAP, DISTANT_CLEAR = 30.0, 60.0, 20.0


def r2(v):
    return round(float(v), 2)


class Net:
    """The graph's edges as polylines in metres, `m` along each from its first node (tools/graph_routes.py edge_length)."""

    def __init__(self, g):
        n = len(g["edges"]["a"])
        self.pts = [np.asarray(track_graph.edge_points(g, i), dtype=float) for i in range(n)]
        self.cum = [np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]) for p in self.pts]
        self.length = [float(c[-1]) for c in self.cum]
        self.lines = [shapely.LineString(p) for p in self.pts]
        self.tree = shapely.STRtree(self.lines)

    def _i(self, e, m):
        c = self.cum[e]
        return min(max(int(np.searchsorted(c, m, side="right")) - 1, 0), len(c) - 2)

    def at(self, e, m):
        p, c = self.pts[e], self.cum[e]
        i = self._i(e, m)
        u = (m - c[i]) / ((c[i + 1] - c[i]) or 1e-9)
        return (float(p[i][0] + (p[i + 1][0] - p[i][0]) * u), float(p[i][1] + (p[i + 1][1] - p[i][1]) * u))

    def heading(self, e, m):
        p = self.pts[e]
        i = self._i(e, m)
        dx, dy = p[i + 1] - p[i]
        ln = math.hypot(dx, dy) or 1e-9
        return dx / ln, dy / ln

    def cut(self, e, f, t):
        """Edge e's points from metre f to metre t (backwards where t < f)."""
        lo, hi = min(f, t), max(f, t)
        inner = [tuple(map(float, q)) for q, m in zip(self.pts[e], self.cum[e]) if lo < m < hi]
        out = [self.at(e, lo)] + inner + [self.at(e, hi)]
        return out if t >= f else out[::-1]

    def project(self, e, x, y):
        return float(self.lines[e].project(Point(x, y)))


class Walk:
    """A walk over the graph: pieces (edge, dir, from, to) and the route along them (tools/placement.py Route), `s`
    the pieces' metres in turn. `core`: the (edge, dir) whose findings it gives (None: all)."""

    def __init__(self, net, pieces, trips=0, name="", core=None):
        self.pieces, pts, s = [], [], 0.0
        for e, d, f, t in pieces:
            for q in net.cut(e, f, t):
                if not pts or math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) > 1e-6:
                    pts.append(q)
            ln = abs(t - f)
            self.pieces.append((e, d, f, t, s, s + ln))
            s += ln
        self.length = s
        self.R = pl.Route(pts if len(pts) > 1 else pts + [(pts[0][0] + 0.01, pts[0][1])])
        self.trips, self.name, self.core = trips, name, core
        self.starts = [p[4] for p in self.pieces]
        self.on = defaultdict(list)
        for k, p in enumerate(self.pieces):
            self.on[(p[0], p[1])].append(k)

    def place(self, s):
        """(edge, m, dir) at walk position s (clamped to the walk)."""
        k = max(0, min(bisect.bisect_right(self.starts, s) - 1, len(self.pieces) - 1))
        e, d, f, t, s0, s1 = self.pieces[k]
        u = max(0.0, min(s1 - s0, s - s0))
        return e, f + u if t >= f else f - u, d

    def s_of(self, e, m, d, beyond=0.0):
        """The walk's s at the place (edge e, m) passed the way d, or None; up to `beyond` m before its first piece or
        past its last on their edges (s below 0 or over its length: a terminus's sign past the route's end)."""
        for k in self.on.get((e, d), ()):
            _, _, f, t, s0, _ = self.pieces[k]
            # (a route's pieces are written to the centimetre, data/city.routes.json: a place at its edge's very end
            # lay 3 mm past the piece that ends there and was on no walk; Libuš's stop was left out, 633 stops of 634)
            if min(f, t) - PIECE_ROUND <= m <= max(f, t) + PIECE_ROUND:
                return s0 + abs(min(max(m, min(f, t)), max(f, t)) - f)
        if beyond > 0:
            for k in (0, len(self.pieces) - 1):
                pe, pd, f, t, s0, s1 = self.pieces[k]
                if (pe, pd) != (e, d):
                    continue
                u = (m - f) * pd    # (metres on from the piece's start the way it is passed)
                if k == 0 and -beyond <= u < 0:
                    return u
                if k == len(self.pieces) - 1 and 0 <= u - (s1 - s0) <= beyond:
                    return s0 + u
        return None

    def gives(self, e, d):
        return self.core is None or (e, d) in self.core

    def nearest_in(self, xs, ys, lo, hi, step=1.0):
        """For each point, (s, d, lateral) of the walk's nearest point between lo and hi to `step` m (stop_points.nearest_in,
        a loop's walk passes a place twice); lateral: + left of travel."""
        lo, hi = max(0.0, lo), min(self.R.length, hi)
        ss = np.arange(lo, hi + 1e-9, step) if hi > lo else np.array([lo])
        R = self.R
        qx, qy = np.interp(ss, R.s, R.p[:, 0]), np.interp(ss, R.s, R.p[:, 1])
        out = []
        for x, y in zip(xs, ys):
            dd = np.hypot(qx - x, qy - y)
            k = int(np.argmin(dd))
            _, _, hx, hy = R.at(float(ss[k]))
            out.append((float(ss[k]), float(dd[k]), hx * (y - qy[k]) - hy * (x - qx[k])))
        return out


# ---------------------------------------------------------------- the walks
def route_walks(net, routes):
    """A walk per route of the timetable whose edges differ (the trips of those with the same edges summed)."""
    by = {}
    for r in routes:
        key = tuple((p[0], p[1], round(p[2], 2), round(p[3], 2)) for p in r["edges"])
        if key in by:
            by[key].trips += r["trips"]
            continue
        by[key] = Walk(net, [tuple(p[:4]) for p in r["edges"]], r["trips"], r["shape"])
        by[key].route = r
    return list(by.values())


def chain_walk(net, T, e, d):
    """The track through edge e the way d, continued CHAIN m either way by the straightest pass (track_paths.Tracks)."""
    fwd, back = T._on(e, 1, CHAIN), T._on(e, 0, CHAIN)
    seq = [(x, -dx) for x, dx in reversed(back)] + [(e, 1)] + fwd
    if d < 0:
        seq = [(x, -dx) for x, dx in reversed(seq)]
    return Walk(net, [(x, dx, 0.0, net.length[x]) if dx > 0 else (x, dx, net.length[x], 0.0) for x, dx in seq],
                0, f"chain {e} {d:+d}", core={(e, d)})


def chain_walks(net, g, run, walks):
    """Walks for the edges and directions no route takes to their far end: the way trams run on the edge, both where it
    is not known. (An edge a route ends partway along is walked on too: a facing switch at its far end was placed by no
    walk, #1241: Olšanské hřbitovy's 1673, line 15's route reaching its D's sign 26.5 m along it.)"""
    took = {(e, d) for w in walks for e, d, _, t, _, _ in w.pieces
            if (t >= net.lines[e].length - 0.05 if d > 0 else t <= 0.05)}
    T = track_paths.Tracks(g, run)
    out = []
    for e in range(len(net.lines)):
        for d in ((run[e],) if run[e] else (1, -1)):
            if (e, d) not in took:
                out.append(chain_walk(net, T, e, d))
    return out


# ---------------------------------------------------------------- the city's inputs
def osm_inputs(net, xy=None, levels=None):
    """OSM's points along the track ({ids, xy, kind, reach}), its tram crossings [(x, y)] and its roads over the
    track (placement.road records widened by the tram ways, with their `way` id), from the snapshot's extract;
    `levels` the edges' bridges and tunnels (grade_separated)."""
    import osm_local
    from geo import Frame
    xy = xy or Frame().xy

    def pts(geom):
        xs, ys = xy([q["lat"] for q in geom], [q["lon"] for q in geom])
        return list(zip(map(float, xs), map(float, ys)))
    nodes = osm_local.nodes(lambda t: pl.point_kind(t) is not None or t.get("crossing") == "traffic_signals"
                            or t.get("railway") == "tram_crossing" or pl.signal_source(t))
    tram_ways = osm_local.ways(lambda t: t.get("railway") in ("tram", "light_rail"))
    on_tram = {n for w in tram_ways if w["tags"].get("railway") == "tram" for n in w.get("nodes", ())}
    roads = osm_local.ways(lambda t: t.get("highway") in pl.ROAD_WIDTH)
    foot = osm_local.ways(lambda t: t.get("highway") in pl.FOOT and t.get("highway") not in pl.ROAD_WIDTH)
    return dict(inputs(net, nodes, tram_ways, on_tram, roads, pts, foot, levels), tram_ways=tram_ways, pts=pts,
                levels=levels)


def fact_poles(net, root=ROOT):
    """Where the maintainer's heads kept stand (data/truth.json `tramSignals` facts with a `pole`): {OSM node: [((hx, hy)
    the way the tram runs or None, (x, y), the reach)]}, the reach POLE_TRACKS m past the graph's track nearest the
    pole: the tracks a head there stands for (fact_here)."""
    try:
        with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
            facts = json.load(f).get("tramSignals", {}).get("facts", [])
    except OSError:
        return {}
    out = {}
    for f in facts:
        if not f.get("head") or not f.get("pole"):
            continue
        q = shapely.Point(*f["pole"])
        near = min(float(shapely.distance(net.lines[int(e)], q)) for e in net.tree.query(q.buffer(60.0)))             if len(net.tree.query(q.buffer(60.0))) else None
        if near is not None:
            out.setdefault(int(f["node"]), []).append((tuple(f["toward"]) if f.get("toward") else None,
                                                       tuple(f["pole"]), near + POLE_TRACKS))
    return out


def fact_here(w, s, poles):
    """Whether the maintainer's head kept for the walk's way at s stands by its track: its pole within the reach
    fact_poles gives, or none placed. The 5424946141 head at Nádraží Braník was answered for the loop's track at the
    street's level, its pole 2.9 m from it ("the blue one has no level crossing here", 2026-12-06, #1035), and stood
    on line 17's corridor 14.7 m away running the same way (the maintainer 2026-12-13, #1234)."""
    _, _, hx, hy = w.R.at(s)
    for t, xy, reach in poles or ():
        if t is None or t[0] * hx + t[1] * hy > 0.5:
            _, d = w.R.nearest(*xy)
            return d is not None and d <= reach
    return True


def guarded(net, points, ways, levels=None):
    """Which OSM signals stand for a tram signal: on a tram way (placement.on_tram) its `face` and the reach of its own
    track; else `guards` (placement.guards): what it guards meets a tram track, and `meets` {edge: [m]} where it meets
    the graph's (placement.passed), `over` where it passes the graph's over or under (`levels`: grade_separated)."""
    W = pl.Ways(ways)
    facts, poles = pl.head_facts(), fact_poles(net)
    for p in points:
        if p["kind"] != "signal":
            continue
        t = p.pop("tags")
        if p["id"] in facts:
            p["facts"] = facts[p["id"]]
        if p["id"] in poles:
            p["poles"] = poles[p["id"]]
        face = pl.on_tram(p["x"], p["y"], t, W)
        p["sig"] = pl.signal_kind(t, face)
        if face is not None:
            p["face"], p["reach"] = face, pl.TRAM_REACH
        else:
            p["way"] = road_way(p["x"], p["y"], t, W)
            g = pl.guards(p["x"], p["y"], t, W)
            p["guards"] = W.meets_tram(g)
            meets, over, g = {}, {}, W.at_street(g)
            if p["guards"] and g:
                q = shapely.points(g)
                for k, e in zip(*net.tree.query(q, predicate="dwithin", distance=pl.GUARD_MEET)):
                    m = round(net.project(int(e), *g[int(k)]), 0)
                    sep = levels is not None and any(lo <= m <= hi for lo, hi in levels[int(e)])
                    (over if sep else meets).setdefault(int(e), set()).add(m)
            p["meets"] = meets
            if over:
                p["over"] = over


def road_way(x, y, tags, ways):
    """The way traffic passes an OSM road signal tagged for one direction of its road (traffic_signals:direction
    forward or backward, as placement.on_tram reads a tram way's): (dx, dy) along the road there; None where it is
    for both ways or on no road."""
    dr = tags.get("traffic_signals:direction")
    if dr not in ("forward", "backward"):
        return None
    for i, j in ways.at.get(pl._key((x, y)), []):
        t, p = ways.ways[i]
        if t.get("highway") not in pl.ROAD_WIDTH or len(p) < 2:
            continue
        a, b = p[max(0, j - 1)], p[min(len(p) - 1, j + 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        k = 1 if dr == "forward" else -1
        return ((b[0] - a[0]) / L * k, (b[1] - a[1]) / L * k)
    return None


def in_junction(sig, lenient, C, keep=()):
    """The walk's signals but the `lenient` ones (walk_points: a road signal whose road meets other tracks alone) where
    the walk's track crosses nothing from GUARD_PASSED m before it to GUARD_ROAD m past (the conflicts `C`): those
    stand for a junction's head where the walk's track is in the junction, not by it. Nádraží Braník's on Modřanská
    and U Kempinku guard the loop's track at the street's level; line 17's corridor beside them, on its embankment
    and bridge, had their heads (the maintainer 2026-12-13, #1234: "the dedicated corridor gets no signal and the
    level track going to Nádraží Braník loop keeps its signal"). The maintainer's (`keep`) stay."""
    if not lenient:
        return sig
    off = {(s, i) for s, i in lenient if i not in keep
           and not any(s - pl.GUARD_PASSED <= c["s"] <= s + pl.GUARD_ROAD for c in C)}
    return [q for q in sig if (q[0], q[1]) not in off]


def walk_levels(w, levels):
    """The walk's stretches [(s0, s1)] on a bridge or in a tunnel (grade_separated per edge)."""
    out = []
    for e, _, f, t, s0, *_ in w.pieces:
        a, b = min(f, t), max(f, t)
        for lo, hi in levels[e]:
            lo, hi = max(lo, a), min(hi, b)
            if lo < hi:
                out.append(tuple(sorted((s0 + abs(lo - f), s0 + abs(hi - f)))))
    return out


def grade_separated(structures):
    """Per edge of the graph its spans [(lo, hi)] in m on a bridge or in a tunnel (data/city.structures.json,
    tools/graph_structures.py): a street there passes over or under the track."""
    return [list(map(tuple, b)) + list(map(tuple, t)) for b, t in zip(structures["bridges"], structures["tunnels"])]


def inputs(net, nodes, tram_ways, on_tram, roads, pts, foot=(), levels=None):
    """The OSM inputs near the graph's tracks (osm_inputs; elements as tools/osm_local.py gives them)."""
    points, tram = [], []
    # (what crosses the track at a node is its way's kind, not its tag: a footway's crossing tagged tram_level_crossing)
    walked, driven = set(), set()    # (`roads` holds the footways the game draws as roads too: placement.ROAD_WIDTH)
    for w in [*roads, *foot]:
        (walked if w.get("tags", {}).get("highway") in pl.FOOT else driven).update(w.get("nodes", ()))
    walked -= driven
    for el in nodes:
        t = el.get("tags", {})
        (x, y), = pts([el])
        # (OSM's tram signals at a crossing over the track: tools/osm_signals.py `tram`)
        if t.get("railway") == "tram_crossing" or (t.get("crossing") == "traffic_signals" and el["id"] in on_tram):
            tram.append((x, y))
        kind = pl.point_kind(t)
        if kind and kind[0] != "signal":
            points.append({"id": el["id"], "x": x, "y": y, "kind": kind[0], "reach": kind[1],
                           "foot": kind[0] == "crossing" or el["id"] in walked})
        if pl.signal_source(t):
            points.append({"id": el["id"], "x": x, "y": y, "kind": "signal", "reach": pl.SIGNAL_REACH, "tags": t})
    if points:
        near = net.tree.query(shapely.points([(p["x"], p["y"]) for p in points]), predicate="dwithin",
                              distance=pl.SIGNAL_REACH)[0]
        points = [points[i] for i in sorted(set(int(i) for i in near))]
        # (what each signal guards: the roads, footways and tram ways near the track)
        ways = [w for w in list(roads) + list(foot) + list(tram_ways)]
        lines = [shapely.LineString(pts(w["geometry"])) for w in ways]
        near = set(int(i) for i in net.tree.query(lines, predicate="dwithin",
                                                  distance=pl.SIGNAL_REACH + pl.GUARD_ROAD)[0]) if lines else set()
        guarded(net, points, [(ways[i]["tags"], list(lines[i].coords)) for i in sorted(near)], levels)
        points = [p for p in points if p.get("guards", True) or any(f[1] for f in p.get("facts", ()))]
    rds = []
    lines = [shapely.LineString(pts(w["geometry"])) for w in roads]
    near = sorted(set(int(i) for i in net.tree.query(lines, predicate="dwithin", distance=HIT + 1)[0])) if lines else []
    for i in near:
        r = pl.road(roads[i].get("tags", {}), list(lines[i].coords))
        if r is not None:
            r["way_id"] = roads[i]["id"]
            rds.append(r)
    # (the roads as the game widens them, by the tram ways' tracks)
    tracks = [{"p": [list(q) for q in pts(w["geometry"])]} for w in tram_ways]
    return {"points": points, "tram": tram, "roads": pl.widened(rds, tracks)}


def edge_hits(net, roads):
    """{edge: [(road, segment, k, m, cos)]}: each road segment's first point within HIT m of the edge (k: its metre along
    the segment), m along the edge there, |cos| of the angle between them (placement.route_conflicts per edge)."""
    hits = defaultdict(list)
    segs = [(ri, j) for ri, r in enumerate(roads) if not r.get("t") for j in range(1, len(r["p"]))]
    if not segs:
        return hits
    a = np.array([roads[ri]["p"][j - 1][:2] for ri, j in segs], dtype=float)
    b = np.array([roads[ri]["p"][j][:2] for ri, j in segs], dtype=float)
    L = np.maximum(np.hypot(*(b - a).T), 1e-9)
    mid = shapely.points((a + b) / 2)
    pairs = net.tree.query(mid, predicate="dwithin", distance=L / 2 + 3)
    for si, e in zip(*pairs):
        si, e = int(si), int(e)
        ri, j = segs[si]
        r = roads[ri]
        ln = float(L[si])
        ts = np.arange(0.0, ln + 1e-9, 1.0)
        xs = a[si][0] + (b[si][0] - a[si][0]) * ts / ln
        ys = a[si][1] + (b[si][1] - a[si][1]) * ts / ln
        d = shapely.distance(net.lines[e], shapely.points(xs, ys))
        k = np.nonzero(d <= HIT)[0]
        if not len(k):
            continue
        k = int(k[0])
        x, y = float(xs[k]), float(ys[k])
        if r.get("b"):
            chain = r["p"]
            if min(math.hypot(q[0] - x, q[1] - y) for q in (chain[0], chain[-1])) > 25:
                continue
        m = net.project(e, x, y)
        # (OSM's road and track share the node they cross at, often a bend of the track: the metre comes out a last bit
        # before it or behind it, by the machine, and the angle was one side's or the other's. Always the side behind, #1618)
        hx, hy = net.heading(e, m + 1e-6)
        cos = abs(((b[si][0] - a[si][0]) * hx + (b[si][1] - a[si][1]) * hy) / ln)
        hits[e].append((ri, j, k, m, cos))
    return hits


def request_stops(gtfs):
    """The stop ids where most of the timetable's calls are on request (pickup or drop-off type 3; tools/build_line.py
    reads a line's first trip)."""
    if not os.path.exists(gtfs):
        return set()
    n, req = Counter(), Counter()
    with zipfile.ZipFile(gtfs) as z:
        for r in csv.DictReader(io.TextIOWrapper(z.open("stop_times.txt"), encoding="utf-8-sig")):
            n[r["stop_id"]] += 1
            req[r["stop_id"]] += r["pickup_type"] == "3" or r["drop_off_type"] == "3"
    return {k for k in n if req[k] * 2 > n[k]}


def survey(areas, near, reach=60.0):
    """placement.Survey of the survey's areas whose box lies within `reach` m of a point of `near`."""
    if not near:
        return pl.Survey([])
    tree = shapely.STRtree(shapely.points(near))
    keep = []
    for a in areas:
        r = a["r"][0] if a["r"] and isinstance(a["r"][0][0], (list, tuple)) else a["r"]
        if not r:
            continue
        xs, ys = [q[0] for q in r], [q[1] for q in r]
        if len(tree.query(shapely.box(min(xs), min(ys), max(xs), max(ys)), predicate="dwithin", distance=reach)):
            keep.append(a)
    return pl.Survey(keep)


# ---------------------------------------------------------------- placing along a walk
def walk_conflicts(w, hits, roads, crossings, tram, stops, levels=None):
    """placement.route_conflicts along the walk: the roads' from the edges' hits (each segment's first along it on the
    walk's pieces), the crossings' and tram signals' by point_conflicts. None where the walk runs on a bridge or in a
    tunnel (`levels`, grade_separated): the road passes under or over it (U Kempinku under line 17's corridor at
    Nádraží Braník stood a stop line on the bridge before it, #1234)."""
    spans = walk_levels(w, levels) if levels is not None else []
    best = {}
    for e, d, f, t, s0, _ in w.pieces:
        lo, hi = min(f, t), max(f, t)
        for ri, j, k, m, cos in hits.get(e, ()):
            if lo - 1e-6 <= m <= hi + 1e-6 and ((ri, j) not in best or k < best[(ri, j)][0]):
                best[(ri, j)] = (k, s0 + abs(m - f), cos)
    out = []
    for (ri, _), (_, s, cos) in best.items():
        if cos < ALONG and not any(lo <= s <= hi for lo, hi in spans):
            r = roads[ri]
            out.append({"s": s, "start": s - (r.get("w") or 3) / 2 / max(0.3, math.sqrt(1 - cos * cos)),
                        "car": bool(not r.get("f") and r.get("c")), "yard": bool(not r.get("f") and not r.get("c"))})
    return sorted(out + pl.point_conflicts(w.R, crossings, tram, stops), key=lambda c: c["s"])


def walk_points(w, points, tree, aside=None, lenient=None, feet=None):
    """OSM's signals [(s, id, kind)] and crossings [s] along the walk, each within its reach (placement.point_kind),
    and the signals the maintainer's word keeps as heads (placement.head_fact); one whose stop line the maintainer
    placed stands there, kind 'placed' (placement.head_at). `aside` gathers the road signals for the other way
    (road_way): the junction's all the same (junction_middles). `lenient` gathers (s, id) of the road signals whose
    road meets other tracks alone, not this walk's: in_junction keeps those where the walk's track is in the
    junction. `feet` gathers the footways' crossings [s] over the walk's own track (to_signals)."""
    near = sorted(set(int(i) for i in tree.query(shapely.points(w.R.samples), predicate="dwithin",
                                                   distance=pl.SIGNAL_REACH)[1])) if len(points) else []
    sig, cross, keep = [], [], set()
    positions = w.R.nearest_many([(points[i]["x"], points[i]["y"]) for i in near], pl.SIGNAL_REACH)
    for i, (s, d) in zip(near, positions):
        p = points[i]
        if s is None or d >= p["reach"]:
            continue
        if p["kind"] == "signal":
            # (the tram way's own signal: the way it faces, placement.on_tram)
            face = p.get("face")
            if face and face != (0.0, 0.0):
                _, _, hx, hy = w.R.at(s)
                if hx * face[0] + hy * face[1] <= 0:
                    continue
            # (the maintainer's word, placement.head_fact: it decides; else a road's signal past its crossing of
            # this walk's track is none, placement.passed)
            fact = pl.head_fact({p["id"]: p["facts"]}, p["id"], *w.R.at(s)[2:]) if p.get("facts") else None
            if fact and not fact_here(w, s, p.get("poles")):
                fact = None    # (another track's head: the rules decide, fact_here)
            if fact is False:
                continue
            if fact:
                keep.add(p["id"])
                # (a stop line the maintainer placed: the head stands there, placement.head_at)
                at = pl.head_at({p["id"]: p["facts"]}, p["id"], *w.R.at(s)[2:])
                s2, d2 = w.R.nearest(*at) if at else (None, None)
                if s2 is not None and d2 < pl.HEAD_AT and abs(s2 - s) < pl.SIGNAL_GROUP:
                    sig.append((s2, p["id"], "placed"))
                    continue
            elif not p.get("guards", True):
                continue
            else:
                # (a road signal for one direction of a road running along the track is the trams' going that way
                # alone: Trojská's two, one each way 52 m apart, stood for both, the maintainer 2026-12-13, #1234:
                # "signals for each direction are placed in different place and only for that direction")
                way = p.get("way")
                other = bool(way) and float(np.dot(w.R.at(s)[2:], way)) <= -ROAD_ALONG
                met = [m for m in (w.s_of(e, m, dd) for e, ms in (p.get("meets") or {}).items() for m in ms
                                   for dd in (1, -1)) if m is not None]
                if pl.passed(s, met):
                    continue
                # (what it guards meets this walk's track only where the track is on a bridge or in a tunnel: not
                # its; Nádraží Braník's, U Kempinku's under line 17's corridor, the loop's track at the street's
                # level keeping them, the maintainer 2026-12-13, #1234: "the dedicated corridor gets no signal and
                # the level track going to Nádraží Braník loop keeps its signal")
                if not met and any(w.s_of(e, m, dd) is not None for e, ms in (p.get("over") or {}).items() for m in ms
                                   for dd in (1, -1)):
                    continue
                if not met and lenient is not None and "meets" in p:    # (what it guards is known: guarded)
                    lenient.append((s, p["id"]))
                if other:
                    if aside is not None:
                        aside.append((s, p["id"], p.get("sig")))
                    continue
            sig.append((s, p["id"], p.get("sig")))
        else:
            cross.append(s)
            if feet is not None and p.get("foot") and d < pl.LEVEL_REACH:
                feet.append(s)
    return sig, pl.merged_crossings(cross), keep


def junction_middles(raw, every):
    """Each group of raw_signals' with what it guards (`cross`) as raw_signals finds it among `every` signal of the
    junction, the road signals for the other way (walk_points' `aside`) included: they stand for no head of this way,
    but where the junction is (its middle; a head on the track whose junction's last signal stands over GAP m past it
    guards its own place). Without them Nádraží Braník's stop line on line 17 guarded a point 4 m past it, under the
    railway bridge, 19 m short of the junction's middle, and 165 records' moved. How many."""
    n = 0
    for r in raw:
        ids = set(r["ids"])
        g = next((g for g in every if ids <= set(g["ids"])), None)
        if g is not None and g["cross"] != r["cross"]:
            r["cross"] = g["cross"]
            n += 1
    return n


def walk_stops(w, stops, places, plats, flags):
    """The stops on the walk, as a line's `stops` ({s, sign, p0, p1, side, off, request} by s), each with its `id` and
    `k` (its index in city.stops.json)."""
    out = []
    for k, st in enumerate(stops):
        pe = places[k]
        if pe is None:
            continue
        s_sign = w.s_of(pe["edge"], pe["m"], pe["dir"], beyond=END_REACH)
        if s_sign is None:
            continue
        (s, d, lat), = w.nearest_in([st["q"][0]], [st["q"][1]], s_sign - LOOK, s_sign + LOOK)
        rec = {"id": st["id"], "k": k, "name": st["name"], "s": s, "off": d, "side": "left" if lat > 0 else "right",
               "request": st["id"] in flags}
        if pe["src"] not in ("rule", None):
            rec["sign"], rec["signSrc"] = s_sign, SIGN_SRC.get(pe["src"], pe["src"])
            if pe.get("off") is not None and pe["off"] <= -POLE_CLEAR:
                rec["signOff"] = pe["off"]
        at = rec.get("sign", s)
        pl_ = plats[st["platform"]] if st.get("platform") is not None else None
        if pl_ is not None:
            pr = w.nearest_in([q[0] for q in pl_["p"]], [q[1] for q in pl_["p"]], at - LOOK, at + LOOK)
            rec["plat"] = pr
            pr = [q for q in pr if q[1] < PLATFORM_SIDE]
            if len(pr) >= 2:
                s0, s1 = min(q[0] for q in pr), max(q[0] for q in pr)
                if PLATFORM_LEN[0] <= s1 - s0 <= PLATFORM_LEN[1] and s0 - PLATFORM_SIGN <= at <= s1 + PLATFORM_SIGN:
                    rec["p0"], rec["p1"] = s0, max(s1, rec.get("sign", s1))
        out.append(rec)
    return sorted(out, key=lambda r: r.get("sign", r["s"]))


def platform_of(st, plat):
    """The stop's platform along its walk (tools/stop_platform.py): the one bound to it (`plat`, its index) by its
    points, the timetable's where none is bound; None where it is not drawn along the walk."""
    if plat is None:
        return stop_platform.gtfs_platform(st["s"], st["off"], st["side"])
    return stop_platform.platform_along(st.get("plat"))


def no_lane(given, said):
    """Whether the maintainer's facts say a platform stands at the stop: `given` the type of a platform given
    (data/truth.json cityPlatforms), `said` the kind of its fact in `stopPlatforms` (#894)."""
    return "platform" in (given, said)


def vienna_of(w, srv, target, P):
    """The stop's Vienna type along the walk (placement.stop_types): over its platform `P` where that is the stop's own
    (on the doors' side, over the stop zone), else over the 30 m before the point."""
    if stop_platform.own(P, target):
        return pl.vienna(w.R, srv, P["s0"], P["s1"])
    return pl.vienna(w.R, srv, target - 31, target - 1)


def place_walk(w, hits, ins, tree, stops, places, plats, flags, approaches=(), passes=None, net=None, cleared=None,
               gone=None, poles=None):
    """The signals and stops along the walk by the line's rules: (signals, stops, targets, conflicts, raw signals);
    `approaches` the maintainer's heads of an approach (approach_heads) in place of OSM's there. `cleared` gathers
    (trips, m moved back or None where none is clear) of the stop lines clear_signals moves, `gone` the OSM signals the
    answers drop (placed_approaches)."""
    st = walk_stops(w, stops, places, plats, flags)
    aside, lenient, feet = [], [], []
    sig, cross, keep = walk_points(w, ins["points"], tree, aside, lenient, feet)
    sig, keep, spans = placed_approaches(w, sig, keep, approaches, passes, net, gone, aside)
    targets = pl.stop_points(st, w.R.length)
    C = walk_conflicts(w, hits, ins["roads"], cross, ins["tram"], st, ins.get("levels"))
    sig = in_junction(sig, lenient, C, keep)
    raw = pl.raw_signals(sig, w.R.length, keep)
    if aside:
        junction_middles(raw, pl.raw_signals(sig + aside, w.R.length, keep))
    raw = own_heads(raw, sig, w.R.length)
    placed, _ = pl.place_signals(raw, C, st, targets)
    to_signals(w, placed, poles, feet, passes)
    placed, _ = pl.platform_rule(placed, st, targets)
    answered_places(placed, spans)
    if net is not None:
        clear_signals(w, placed, net, passes, cleared)
    return placed, st, targets, C, raw, cross


def signal_points(feats, net):
    """The survey's signals that stand clear of every track: (their points, a tree of them), or None with none."""
    P = [g["xy"][2 * i:2 * i + 2] for g in (feats or {}).get("groups", []) if g["kind"] in SIGNAL_POINTS
         for i in range(len(g["id"]))]
    if not P:
        return None
    pts = shapely.points(np.asarray(P, float))
    near = net.tree.query_nearest(pts, all_matches=False)
    clear = shapely.distance(pts[near[0]], np.asarray(net.lines, dtype=object)[near[1]]) >= SIGNAL_CLEAR
    P = [P[i] for i in near[0][clear].tolist()]
    return (P, shapely.STRtree(shapely.points(np.asarray(P, float)))) if P else None


def to_signals(w, placed, poles, feet=(), passes=None):
    """A stop line the rules set at its junction's edge (junctionEdge, afterJunction) with no signal of the survey's on
    its right within SIGNAL_AHEAD m past it, but one level with it (SIGNAL_LEVEL) or up to SIGNAL_BACK m before it,
    stands too far on, where no head can stand: it goes SIGNAL_LINE m before that signal (`rule` surveySignal; #1035, the
    maintainer 2026-12-28: these first). Not where a footway's crossing (`feet`) lies within SIGNAL_CROSS m past the line,
    whose head stands at the crossing, nor onto the signal of the head before it, nor back past a facing switch
    (`passes`), where the head would hold the trams of its other ways too. Changes `placed` in place. How many."""
    P, tree = poles or ([], None)
    if not P:
        return 0
    n, mine = 0, None
    live = sorted((d for d in placed if not d.get("drop")), key=lambda d: d["s"])
    for k, d in enumerate(live):
        if d.get("rule") not in ("junctionEdge", "afterJunction") or any(0 <= c - d["s"] <= SIGNAL_CROSS for c in feet):
            continue
        if mine is None:
            ids = sorted(set(tree.query(shapely.points(w.R.samples), predicate="dwithin", distance=SIGNAL_OUT[1] + 2)[1].tolist()))
            mine = []
            for (x, y), (s, far) in zip((P[i] for i in ids), w.R.nearest_many([P[i] for i in ids], SIGNAL_OUT[1])):
                if s is not None and SIGNAL_OUT[0] <= far <= SIGNAL_OUT[1]:
                    px, py, hx, hy = w.R.at(s)
                    if (x - px) * hy - (y - py) * hx > 0:
                        mine.append(s)
            mine.sort()
        s = d["s"]
        if any(SIGNAL_LEVEL < q - s <= SIGNAL_AHEAD for q in mine):
            continue
        before = max((o["s"] for o in live[:k]), default=-math.inf)
        back = [q for q in mine if s - SIGNAL_BACK <= q <= s + SIGNAL_LEVEL and q > before + SIGNAL_AHEAD]
        if not back:
            continue
        to = max(0.0, min(q for q in back if back[-1] - q <= SIGNAL_GROUP) - SIGNAL_LINE)
        if any(to < f[0] < s for f in facing_on(w, passes or {})):
            continue
        d["s"], d["rule"] = to, "surveySignal"
        n += 1
    return n


def clear_signals(w, placed, net, passes, cleared=None):
    """Every signal's stop line by the line's rules moved back clear of the tracks the walk crosses or joins
    (clear_stop), as the maintainer's placed heads' are (the maintainer, 2026-12-12, #1234, on the 36 places it moves:
    "mostly good changes"). Not a platform's head: its stop line is the stop's end (platform_rule). One that would
    come back to within BODY m past the walk's stop line before it is that one's, dropped (`rule` heldBefore):
    Lihovar's signalled zebra on the junction's far side, 30 m back to 8 m past the maintainer's head before the
    junction ("is this the only stop line on the track in this direction?", 2026-12-13)."""
    mine, prev = None, None
    for d in sorted(placed, key=lambda d: d["s"]):
        if d.get("drop"):
            continue
        if d.get("placed") or d.get("rule") in ("platformHead", "platformHang"):
            prev = d["s"]
            continue
        if mine is None:
            mine = own_tracks(w, passes) | switched(w, passes)
        s1, ok = clear_stop(w, d["s"], net, mine)
        if s1 < d["s"] and prev is not None and s1 - prev < BODY:
            d["drop"], d["rule"] = True, "heldBefore"
            if cleared is not None:
                cleared.append((w.trips, "held"))
            continue
        if s1 < d["s"]:
            if cleared is not None:
                cleared.append((w.trips, round(d["s"] - s1, 1)))
            d["s"] = s1
        elif not ok and cleared is not None:
            cleared.append((w.trips, None))
        prev = d["s"]


def heading_on(w, s, span):
    """src/route.js heading: the chord from s - span to s + span along the walk."""
    a, b = w.R.at(s - span), w.R.at(s + span)
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy) or 1
    return dx / ln, dy / ln


def radius_on(w, s):
    """src/route.js _radius: the radius at the nearest metre (tools/cant.py radius: the turn over 16 m), memoised."""
    k = max(0, min(math.ceil(w.length), round(s)))
    cache = w.__dict__.setdefault("_radii", {})
    if k not in cache:
        m = k
        a, b = heading_on(w, m - 8, 4), heading_on(w, m + 8, 4)
        d = math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1])))
        cache[k] = 16 / d if d > 1e-4 else 1e6
    return cache[k]


def go_dir(w, cross):
    """The way the GO aspect shows (src/game.js _initSignals): left or right where the route turns over TURN rad from 5 m
    before the conflict to 30 m past it."""
    h0, h1 = heading_on(w, cross - 5, 5), heading_on(w, cross + 30, 8)
    turn = math.atan2(h0[0] * h1[1] - h0[1] * h1[0], h0[0] * h1[0] + h0[1] * h1[1])
    return "left" if turn > TURN else "right" if turn < -TURN else "straight"


def back_cross(net, run, x, y, hx, hy, reach=BACK_REACH):
    """[[edge, m], ...] of the tracks within `reach` m of (x, y) that trams run against the heading (hx, hy) (the way
    they run there, data/city.speeds.json `dir`, both where it is not known: within 60° of the opposite), each at its
    nearest point, nearest first, or None: where oncoming trams stop on the signal's red. A route takes the first of
    them its back route passes (src/route.js nearestOnHeading on the line's back route: within a junction the turning
    tracks lie nearer than the straight one it runs)."""
    found = []
    for e in net.tree.query(Point(x, y).buffer(reach)):
        e = int(e)
        m = net.project(e, x, y)
        px, py = net.at(e, m)
        dd = math.hypot(px - x, py - y)
        if dd >= reach:
            continue
        ex, ey = net.heading(e, m)
        if not any((ex * hx + ey * hy) * r < -0.5 for r in ((run[e],) if run[e] else (1, -1))):
            continue
        found.append((dd, e, m))
    return [[e, r2(m)] for _, e, m in sorted(found)] or None


def lamp_names(net, trunk, legs, shows=None):
    """The switch's legs (ends) named as its lamp shows them (src/cityLamps.js _names): the leg most in line with the
    way in LEG_LOOK m on straight, the others left or right of it; `shows` the maintainer's answer (sides: left and right
    with no straight; other: the other of two legs straight). Also its fork and the way in's heading (unit)."""
    def pt(k, d):
        e, L = k >> 1, net.length[k >> 1]
        return net.at(e, min(L, d)) if k & 1 == 0 else net.at(e, max(0.0, L - d))
    (nx, ny), (bx, by) = pt(trunk, 0.0), pt(trunk, 3.0)
    hl = math.hypot(nx - bx, ny - by) or 1e-9
    hx, hy = (nx - bx) / hl, (ny - by) / hl
    a = []
    for k in legs:
        px, py = pt(k, LEG_LOOK)
        vx, vy = px - nx, py - ny
        a.append(math.atan2(hx * vy - hy * vx, hx * vx + hy * vy))
    if len(a) == 2 and shows == "sides":
        return {k: "left" if a[i] > a[1 - i] else "right" for i, k in enumerate(legs)}, (nx, ny), (hx, hy)
    j = min(range(len(a)), key=lambda i: abs(a[i]))
    if len(a) == 2 and shows == "other":
        j = 1 - j
    return {k: "straight" if i == j else "left" if a[i] > a[j] else "right" for i, k in enumerate(legs)}, (nx, ny), (hx, hy)


def ways_ahead(net, passes, trunk, look=LAMP_AHEAD_LOOK, span=LAMP_AHEAD_SPAN):
    """{leg: the rad its way turns off the way in, `look` m on (its heading over the last `span` m)}: each way followed
    on through the nodes past the switch, straight on (the leg most in line) at a further fork."""
    def pt(k, d):
        e, L = k >> 1, net.length[k >> 1]
        return net.at(e, min(L, d)) if k & 1 == 0 else net.at(e, max(0.0, L - d))

    def along(pts, s):
        acc = 0.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if acc + ln >= s:
                u = (s - acc) / (ln or 1e-9)
                return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            acc += ln
        return pts[-1]
    (nx, ny), (bx, by) = pt(trunk, 0.0), pt(trunk, 5.0)
    hl = math.hypot(nx - bx, ny - by) or 1e-9
    hx, hy = (nx - bx) / hl, (ny - by) / hl
    out = {}
    for leg in passes.get(trunk, ()):
        k, pts, d = leg, [pt(leg, 0.0)], 0.0
        for _ in range(20):
            e, L = k >> 1, net.length[k >> 1]
            pts += (net.cut(e, 0, L) if k & 1 == 0 else net.cut(e, L, 0))[1:]
            d += L
            nxt = passes.get(k ^ 1, [])
            if d >= look or not nxt:
                break
            if len(nxt) > 1:
                ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]

                def dev(j, ux=ux, uy=uy, x=pts[-1]):
                    a = pt(j, min(5.0, net.length[j >> 1]))
                    vx, vy = a[0] - x[0], a[1] - x[1]
                    return abs(math.atan2(ux * vy - uy * vx, ux * vx + uy * vy))
                nxt = [min(nxt, key=dev)]
            k = nxt[0]
        (ax, ay), (cx, cy) = along(pts, look - span), along(pts, look)
        vx, vy = cx - ax, cy - ay
        out[leg] = math.atan2(hx * vy - hy * vx, hx * vx + hy * vy)
    return out


def sides_ahead(turns):
    """Whether a switch's lamp shows left and right by its ways ahead (ways_ahead): two, turning over TURN to opposite
    sides."""
    v = list(turns.values())
    return len(v) == 2 and max(v) > TURN and min(v) < -TURN


def answered_lamp(lamps, net, trunk):
    """The maintainer's answer on how the lamp of the switch at end `trunk` shows its ways (sides, other, rule), or
    None: `lamps` {"facts": [(x, y, hx, hy, shows)], "passes": passes_of}; the fact of its fork within
    switch_lamps_review NEAR m, its way in within TURN degrees."""
    import switch_lamps_review as slr
    legs = lamps["passes"].get(trunk, ())
    _, (nx, ny), (hx, hy) = lamp_names(net, trunk, legs)
    for x, y, fx, fy, shows in lamps["facts"]:
        if math.hypot(x - nx, y - ny) <= slr.NEAR and fx * hx + fy * hy >= math.cos(math.radians(slr.TURN)):
            return shows if shows in ("sides", "other", "rule") else None
    return None


def lamp_facts(facts):
    """data/truth.json switchLamps `places` as answered_lamp takes them."""
    from geo import Frame
    F, out = Frame(), []
    for f in facts:
        x, y = map(float, F.xy(*f["at"]))
        h = math.radians(f["heading"])
        out.append((x, y, math.cos(h), math.sin(h), f["shows"]))
    return out


def signal_ways(w, net, placed, run, lamps=None, said=None):
    """Per placed signal of the walk (by its index): its goDir, distant signal's s or None, and backCross. `lamps`
    (answered_lamp's): a single facing switch with a reviewed indication names the movement even when the track
    bends beyond it (#1415). Include a stop line moved onto one leg. `said` counts these decisions."""
    live = sorted((i for i, d in enumerate(placed) if not d.get("drop")), key=lambda i: placed[i]["s"])
    fs = facing_on(w, lamps["passes"]) if lamps and lamps["facts"] else []
    out = {}
    for i, d in enumerate(placed):
        x, y, hx, hy = w.R.at(d["cross"])
        gd = go_dir(w, d["cross"])
        if fs and not d.get("drop"):
            start = min(d.get("s0", d["s"]), d["s"])
            got = [(trunk, leg) for s, _, trunk, leg in fs if start <= s <= d["cross"] + LAMP_SIGNAL]
            if len(got) == 1:
                trunk, leg = got[0]
                sh = answered_lamp(lamps, net, trunk)
                if sh:
                    gd = lamp_names(net, trunk, lamps["passes"][trunk], sh)[0].get(leg, gd)
                    if said is not None:
                        said[f"{gd}, as the lamp ({sh})"] += 1
        out[i] = {"goDir": gd, "distant": None, "backCross": back_cross(net, run, x, y, hx, hy)}
    last = -1e9
    for i in live:
        g = placed[i]["s"]
        lo, hi = g - DISTANT_LOOK[1], g - DISTANT_LOOK[0]
        min_r = min((radius_on(w, lo + 10 * k) for k in range(math.ceil((hi - lo) / 10))), default=1e6)
        ds = g - DISTANT_BACK
        if min_r > DISTANT_R or ds < DISTANT_FIRST or ds - last < DISTANT_GAP:
            continue
        if any(j != i and ds - DISTANT_CLEAR < placed[j]["s"] < g for j in live):
            continue
        out[i]["distant"] = ds
        last = g
    return out


def signal_record(w, d, st, more=None):
    """A placed signal of the walk as places: (edge, dir) of its s0 and the record; `more` its signal_ways."""
    def at(s):
        e, m, _ = w.place(s)
        return [e, r2(m)]
    e0, m0, d0 = w.place(d["s0"])
    ea, ma, da = w.place(d["s"])
    rec = {"id": f"osm:node/{d['ids'][0]}", "dir": da, "s0": [e0, r2(m0)], "at": [ea, r2(ma)], "rule": d.get("rule"),
           "cross": at(d["cross"])}
    if len(set(d["ids"])) > 1:    # (every OSM signal of its group: an answer on the place names them all, #1234)
        rec["ids"] = sorted({int(i) for i in d["ids"]})
    for k in ("edge", "farEdge"):
        if d.get(k) is not None:
            rec[k] = at(d[k])
    for k in ("demand", "drop", "hang"):
        if d.get(k):
            rec[k] = True
    if d.get("approach"):    # (the answer that dropped it: answered_places)
        rec["approach"] = d["approach"]
    if d.get("head") is not None:
        rec["head"] = st[d["head"]]["id"]
    if more:
        rec["goDir"] = more["goDir"]
        if more["distant"] is not None:
            rec["distant"] = True
        if more["backCross"] is not None:
            rec["backCross"] = more["backCross"]
    return (e0, d0, m0), rec


def stop_record(w, st, target, vienna, pe):
    """A stop's record (the module's docstring, Stops); `pe` its sign's place (stop_places): the sign stands there, past
    the walk's end too."""
    def at(s):
        e, m, _ = w.place(s)
        return [e, r2(m)]
    sign = [pe["edge"], r2(pe["m"])] if "sign" in st else None
    rec = {"id": st["id"], "name": st["name"], "dir": pe["dir"], "point": sign if sign and abs(target - st["sign"]) < 1e-6
           else at(target), "sign": sign}
    for k in ("signSrc", "signOff"):
        if k in st:
            rec[k] = st[k]
    rec.update({"side": st["side"], "off": r2(st["off"]), "request": st["request"], "vienna": vienna})
    for k in ("p0", "p1"):
        if k in st:
            rec[k] = at(st[k])
    return rec


def stop_behind(net, T, w, st, target, pe, stops, places, plats, flags):
    """A stop whose walk begins within BEHIND m before its stop point, on the track through its place continued behind
    it (chain_walk): (walk, the stop along it, its stop point there), or None where the track begins there too. Its
    platform, the street beside it and the 30 m before the point lie behind the walk's start, where a walk's s ends: on
    the route that begins at Karlovo náměstí B the stop read as Vienna-type with a kerb 6 m out, its island not found;
    44 stops had no platform's ends (#1058)."""
    cw = chain_walk(net, T, pe["edge"], pe["dir"])
    one = next((x for x in walk_stops(cw, stops, places, plats, flags) if x["id"] == st["id"]), None)
    if one is None:
        return None
    # (its stop point by the stop rule along this walk: a sign behind the first walk's start is reached)
    t, = pl.stop_points([one], cw.R.length)
    return (cw, one, t) if t >= BEHIND else None


def stop_things(w, srv, st, target, rec, P, plat, shelters, said=None):
    """The stop's platform as the game reads it (tools/stop_platform.py, #1058), for its record `rec`: its widths, kind,
    band, walk lanes, its sign's pole and a rule's shelter, along the walk that placed it. `P`: its platform along the
    walk (platform_of), `plat` the platform's record."""
    def at(s):
        e, m, _ = w.place(s)
        return [e, r2(m)]
    t = stop_platform.stop_things(w.R, srv, target, rec["vienna"], P, plat,
                                  st.get("sign"), st.get("signOff"), shelters, said=said)
    out = stop_platform.record(t, at)
    if "signOff" in st:   # (the pole at the sign's own place, past the walk's end too)
        out["post"][0] = rec["sign"]
    return out


# ---------------------------------------------------------------- merging the walks
def same_decision(a, b, net, tol=None):
    """Whether two walks placed a signal alike: the same rule, flags and stop it hangs at, and each place within `tol` m
    on the ground (the same point read on two walks lands on either side of a node, or a few cm apart); s0, OSM's
    place, is not a decision."""
    tol = PLACE_TOL if tol is None else tol
    if any(a.get(k) != b.get(k) for k in ("rule", "demand", "drop", "hang", "head", "goDir", "distant", "approach")):
        return False
    for k in ("at", "cross", "edge", "farEdge", "backCross"):
        pa, pb = a.get(k), b.get(k)
        if (pa is None) != (pb is None):
            return False
        if pa is None:
            continue
        if k == "backCross":    # (a list of places)
            if len(pa) != len(pb) or any(math.dist(net.at(*qa), net.at(*qb)) > tol for qa, qb in zip(pa, pb)):
                return False
        elif math.dist(net.at(*pa), net.at(*pb)) > tol:
            return False
    return True


def _lap(w, ks, k, lines=(), line=None):
    """The walk's pieces ks up to where it comes round to piece k's track again, or to a head's stop line (`lines`, its
    (edge, dir)s) at another pass than this one's (`line`, its piece): past it is another pass's way."""
    here = w.pieces[k][:2]
    return [w.pieces[i] for i in itertools.takewhile(
        lambda i: w.pieces[i][:2] != here and (i == line or w.pieces[i][:2] not in lines), ks)]


def ahead(w, e, d, m, n=AHEAD, lines=(), line=None):
    """The end keys of the edges the walk enters in the n pieces after the one holding (e, m) the way d, within the lap."""
    for k in w.on.get((e, d), ()):
        f, t = w.pieces[k][2], w.pieces[k][3]
        if min(f, t) - 1e-6 <= m <= max(f, t) + 1e-6:
            return [p[0] * 2 + (0 if p[1] > 0 else 1) for p in _lap(w, range(k + 1, min(len(w.pieces), k + 1 + n)), k, lines, line)]
    return []


def behind(w, e, d, m, n=AHEAD, lines=(), line=None):
    """The end keys of the edges the walk left in the n pieces before the one holding (e, m) the way d, nearest first, within the lap."""
    for k in w.on.get((e, d), ()):
        f, t = w.pieces[k][2], w.pieces[k][3]
        if min(f, t) - 1e-6 <= m <= max(f, t) + 1e-6:
            return [p[0] * 2 + (1 if p[1] > 0 else 0) for p in _lap(w, range(k - 1, max(0, k - n) - 1, -1), k, lines, line)]
    return []


def groups_of(found, net, walks):
    """The walks' signals grouped: those whose s0 lie within SAME m of a group's first on the same track (one walk passes
    the other's s0 the same way: at a junction two tracks' signals stand a few metres apart)."""
    cells, groups = defaultdict(list), []
    for wi, recs in sorted(found.items()):
        for (e, d, m), rec in recs:
            x, y = net.at(e, m)
            hx, hy = net.heading(e, m)
            hx, hy = hx * d, hy * d
            cx, cy = int(x // SAME), int(y // SAME)
            hit = None
            for gx in (cx - 1, cx, cx + 1):
                for gy in (cy - 1, cy, cy + 1):
                    for g in cells[(gx, gy)]:
                        x0, y0, hx0, hy0 = g["xy"]
                        if math.hypot(x - x0, y - y0) < SAME and hx * hx0 + hy * hy0 > 0.7 and wi not in g["have"]:
                            (wj, (e0, d0, m0)), = list(g["keys"].items())[:1]
                            if walks[wj].s_of(e, m, d) is not None or walks[wi].s_of(e0, m0, d0) is not None:
                                hit = g
                                break
                    if hit:
                        break
                if hit:
                    break
            if hit is None:
                hit = {"xy": (x, y, hx, hy), "have": {}, "keys": {}}
                groups.append(hit)
                cells[(cx, cy)].append(hit)
            hit["have"][wi] = rec
            hit["keys"][wi] = (e, d, m)
    return groups


def merge_signals(walks, found, net):
    """The signals of all walks as one list (the module's docstring, Signals); and counts of how they merged."""
    passing = defaultdict(list)  # (edge, dir) -> the walks giving it
    for wi, w in enumerate(walks):
        for k in w.on:
            if w.gives(*k):
                passing[k].append(wi)
    out, n = [], Counter()
    for gr in groups_of(found, net, walks):
        have = gr["have"]
        place = dict(gr["keys"])
        for key in dict.fromkeys(gr["keys"].values()):
            for wi in passing[key[:2]]:
                if wi not in place and walks[wi].s_of(key[0], key[2], key[1]) is not None:
                    place[wi] = key
        # the variants: walks that decided alike, by trips; None the walks that pass with no signal here
        reps, of = [], {}
        for wi in place:
            if wi not in have:
                of[wi] = None
                continue
            k = next((i for i, r in enumerate(reps) if same_decision(r, have[wi], net)), None)
            if k is None:
                reps.append(have[wi])
                k = len(reps) - 1
            of[wi] = k
        trips = Counter()
        for wi, k in of.items():
            trips[k] += walks[wi].trips or 1
        base_k = max((k for k in trips if k is not None), key=lambda k: (trips[k], -k))
        base = dict(reps[base_k])
        base["id"] = Counter(rec["id"] for rec in have.values()).most_common(1)[0][0]
        base["walks"] = len(have)
        if len(trips) > 1:
            # each other variant by the leg its walks take and the base's do not (src/graphRoute.js reads a route's
            # way out so: the first listed whose edge end it enters within AHEAD pieces)
            # way out so: the first listed whose edge end it enters within AHEAD pieces); where the walks part only
            # behind it (another approach measures the platform before it, or groups its junction's signals
            # otherwise), by the leg they arrive by (`from`: the end key of an edge left within AHEAD pieces before)
            seqs = {wi: ahead(walks[wi], *place[wi]) for wi in place}
            backs = {wi: behind(walks[wi], *place[wi]) for wi in place}
            base_legs = {x for wi, k in of.items() if k == base_k for x in seqs[wi]}
            base_from = {x for wi, k in of.items() if k == base_k for x in backs[wi]}
            ways = {}
            for wi, k in of.items():
                if k == base_k:
                    continue
                leg = next((("leg", x) for x in seqs[wi] if x not in base_legs), None)
                if leg is None:
                    leg = next((("from", x) for x in backs[wi] if x not in base_from), None)
                if leg is None:
                    if seqs[wi]:
                        n["walks read as the most trips'"] += 1
                        continue
                    leg = ("leg", None)
                if leg in ways and ways[leg][0] != k:
                    n["legs whose walks differ"] += 1
                    if trips[k] <= trips[ways[leg][0]]:
                        continue
                ways[leg] = (k, wi)
            listed = []
            for (how, leg), (k, _) in sorted(ways.items(), key=lambda q: (q[0][0] == "from", q[0][1] is None, q[0][1] or 0)):
                if k is None:
                    listed.append({how: leg, "none": True})
                    continue
                v = reps[k]
                listed.append({how: leg, **{f: v.get(f) for f in SIG_KEYS + ("dir",) if f != "s0" and v.get(f) != base.get(f)}})
            if listed:
                base["ways"] = listed
                n["with ways"] += 1
        n["signals"] += 1
        out.append(base)
    return out, n


def head_key(rec):
    """A signal record's head id (tools/city_heads.py key, tools/signal_review.py)."""
    return f"{rec['id'].split('/')[-1]}@{rec['at'][0]}{'+' if rec['dir'] > 0 else '-'}"


def facing_behind(passes, L, e, m, d, reach, uses=None):
    """The facing switch the place (edge e, m, the way d) lies past within `reach` m: (trunk, leg, m past its fork) as
    end keys (edge*2+end, passes_of), or None (a join behind it first). Where two tracks join at the fork's node, it is
    faced from both: the trunk of the most trips (`uses`: trunk_uses), else the first."""
    leg, dist = e * 2 + (0 if d > 0 else 1), (m if d > 0 else L[e] - m)
    while dist <= reach:
        came = passes.get(leg, [])
        fac = [c for c in came if len(passes.get(c, ())) >= 2]
        if fac:
            return max(fac, key=lambda c: (uses or {}).get(c, 0)), leg, dist
        if len(came) != 1:
            return None
        leg = came[0] ^ 1      # (the tram ran along that edge, from its other end)
        dist += L[leg // 2]
    return None


def facing_ahead(passes, L, e, m, d, reach):
    """The facing switch ahead of the place within `reach` m: (trunk, m before its fork) or None."""
    arr, dist = e * 2 + (1 if d > 0 else 0), (L[e] - m if d > 0 else m)
    while dist <= reach:
        nx = passes.get(arr, [])
        if len(nx) >= 2:
            return arr, dist
        if len(nx) != 1:
            return None
        arr = nx[0] ^ 1
        dist += L[arr // 2]
    return None


def trunk_uses(walks):
    """{end key: the trips a day of the walks that leave an edge by it on to another}."""
    out = Counter()
    for w in walks:
        for p in w.pieces[:-1]:
            out[p[0] * 2 + (1 if p[1] > 0 else 0)] += w.trips or 0
    return out


def joined_trunks(passes, t):
    """The other ends (end keys) that lead into a leg of the fork faced from `t`: tracks that join at its very node."""
    return sorted({c for leg in passes.get(t, ()) for c in passes.get(leg, ()) if c != t})


def one_head(signals, g, net, lamps=None, uses=None):
    """One head an approach (the maintainer, 2026-12-12, #1234: "there should be only one and not further over tracks at
    the junction"): the signals in use (not `drop`) that stand on two or more legs of a facing switch within SWITCH_PAST
    m past its fork, or on one of them with another on its trunk within TRUNK_NEAR m before the fork, are one signal;
    and two on one edge and way within SAME_AT m. Each kind of head was found per track: an OSM signal near a switch
    lies within reach of both legs, and each leg's walks placed it at their own conflict (Kobylisy: one signal two heads
    4.3 m apart on two legs, run by two controllers; Patočkova x Milady Horákové: two signals 9 and 10 m past the fork).
    The one kept: the trunk's, where it has one; else the one of the most walks, its stop line moved SWITCH_BEFORE m
    before the fork (`rule` beforeSwitch). Each other becomes one of its `ways` by the leg it stood on (its fields that
    differ: its junction, the way its GO aspect shows; the stop line is the one kept), its own `leg` ways after it with
    it; `merged` lists the heads it was. A signal alone on the legs whose own ways leave by another leg of the fork
    (its routes go both ways) moves before the fork the same way, its ways as they were but for a stop line of their own
    past the fork, which becomes the moved one (#1399). Heads further past (Ohrada from Krejcárek: 21.6 and 23.3 m, the branch to
    Ohrada crossing the opposite track early, the straight one standing at the junction's edge: the maintainer,
    2026-12-12) stay. Where two tracks join at the fork's node, the head moved before it stands on the one of the most
    trips (`uses`: trunk_uses) and has a stop line on each other (`lines`), unless that has a head of its own within
    TRUNK_NEAR m: at Vinice it went onto the loop's track, the first found, and 427 trips a day passed it at stop by the
    other (a player's note of 2026-12-25, #1607). Returns (signals, counts)."""
    passes, L, n = passes_of(g), net.length, Counter()
    behind = lambda e, m, d: facing_behind(passes, L, e, m, d, SWITCH_PAST, uses)  # noqa: E731
    ahead = lambda e, m, d: facing_ahead(passes, L, e, m, d, TRUNK_NEAR)  # noqa: E731

    def path(e, m, d, to, reach=200.0):
        # (the end keys of the edges entered from (e, m) the way d up to edge `to`, the nearest way; None: not within reach)
        start = e * 2 + (1 if d > 0 else 0)
        if e == to:
            return []
        seen, todo = {start}, [(L[e] - m if d > 0 else m, start, [])]
        while todo:
            dist, arr, seq = heapq.heappop(todo)
            for nx in passes.get(arr, ()):
                if nx // 2 == to:
                    return seq + [nx]
                a2 = nx ^ 1
                if a2 not in seen and dist + L[nx // 2] <= reach:
                    seen.add(a2)
                    heapq.heappush(todo, (dist + L[nx // 2], a2, seq + [nx]))
        return None

    def join(base, others):
        # (the others as the base's ways, by their legs; a leg the base decides itself already stays the base's)
        mine = {w["leg"] for w in base.get("ways", ()) if "leg" in w}
        new = []
        for o, leg in others:
            base.setdefault("merged", []).append(head_key(o))
            base["ids"] = sorted(set(base.get("ids") or [int(base["id"].split("/")[-1])])
                                 | set(o.get("ids") or [int(o["id"].split("/")[-1])]))
            if leg is None or leg in mine:
                n["heads joined with no way of their own"] += 1
                continue
            diff = {k: o.get(k) for k in WAY_KEYS if o.get(k) != base.get(k)}
            for w in o.get("ways", ()):
                if "leg" in w:    # (its routes parting further on; one arriving by a leg behind is the base's way)
                    new.append({"leg": w["leg"], **diff, **{k: v for k, v in w.items() if k in WAY_KEYS}})
            new.append({"leg": leg, **diff})
            mine.add(leg)
        if new:    # (before the base's own: a route by another leg takes its leg's first)
            base["ways"] = new + base.get("ways", [])

    live = [i for i, r in enumerate(signals) if not r.get("drop") and not r.get("approach")]   # (the maintainer's: as placed)
    legs, trunks = defaultdict(list), defaultdict(list)
    for i in live:
        r = signals[i]
        b = behind(r["at"][0], r["at"][1], r["dir"])
        if b:
            legs[b[0]].append((i, b[1], b[2]))
            continue
        a = ahead(r["at"][0], r["at"][1], r["dir"])
        if a:
            trunks[a[0]].append((i, a[1]))
    gone = set()

    def before(t):
        """The place SWITCH_BEFORE m before the fork faced from end key t, and the way there."""
        e = t // 2
        return [e, r2(max(0.0, L[e] - SWITCH_BEFORE) if t % 2 else min(L[e], SWITCH_BEFORE))], (1 if t % 2 else -1)

    def move(r, t):
        """Record r before the fork faced from t, with a stop line on each track that joins there and has no head."""
        (r["at"], r["dir"]), r["rule"] = before(t), "beforeSwitch"
        more = [[*at, d] for c in joined_trunks(passes, t) if not trunks.get(c) for at, d in (before(c),)]
        if more:
            r["lines"] = more
            n["stop lines on a track that joins at the fork"] += len(more)

    for t, ls in sorted(legs.items()):
        tr = sorted(trunks.get(t, ()), key=lambda q: q[1])
        if len({leg for _, leg, _ in ls}) < 2 and not tr:
            # (a signal alone on the fork's legs whose own routes leave by another of them: one head before the fork,
            # its way by the other leg kept, as the joined heads' (Olšanské náměstí toward Flora: 0.3 m past the fork on
            # the straight leg, its right turn's way on the trunk; the maintainer, #1399: the head shows straight and
            # right); none to join
            for i, leg, _ in ls:
                r = signals[i]
                if any(w.get("leg") in passes.get(t, ()) and w["leg"] != leg for w in r.get("ways", ())):
                    move(r, t)
                    for w in r.get("ways", ()):    # (a way's own stop line past the fork is the moved one's)
                        if "at" in w and w["at"][0] != t // 2:
                            del w["at"]
                    if lamps and (sh := answered_lamp(lamps, net, t)):    # (its legs as their lamp, #1415: as below)
                        names = lamp_names(net, t, passes[t], sh)[0]
                        r["goDir"] = names[leg]
                        for w in r.get("ways", ()):
                            if w.get("leg") in names:
                                w["goDir"] = names[w["leg"]]
                    n["heads past a switch moved before it, their routes by its other leg"] += 1
            continue
        # A head on each outgoing leg can become one before the fork only here, after signal_ways.
        # Set each leg before join computes its differences from the default movement (#1415).
        if lamps and (sh := answered_lamp(lamps, net, t)):
            names = lamp_names(net, t, passes[t], sh)[0]
            for i, leg, _ in ls:
                signals[i]["goDir"] = names[leg]
        if tr:
            base, others = signals[tr[0][0]], ls
            n["heads past a switch joined to its trunk's"] += len(ls)
        else:
            ls = sorted(ls, key=lambda q: (-(signals[q[0]].get("walks") or 0), q[2], q[0]))
            base, others = signals[ls[0][0]], ls[1:]
            move(base, t)
            n["approaches' heads moved before their switch"] += 1
            n["heads past a switch joined"] += len(others)
        join(base, [(signals[i], leg) for i, leg, _ in others])
        gone |= {i for i, _, _ in others}
    # (two at one stop line: the other's leg the first edge its way to its junction enters that the kept one's does not)
    by = defaultdict(list)
    for i in live:
        if i not in gone:
            by[(signals[i]["at"][0], signals[i]["dir"])].append(i)
    for v in by.values():
        v.sort(key=lambda i: signals[i]["at"][1])
        k = 0
        while k < len(v) - 1:
            a, b = signals[v[k]], signals[v[k + 1]]
            if b["at"][1] - a["at"][1] > SAME_AT:
                k += 1
                continue
            keep, other = (a, v[k + 1]) if (a.get("walks") or 0) >= (b.get("walks") or 0) else (b, v[k])
            pk = path(*keep["at"], keep["dir"], keep["cross"][0]) if keep.get("cross") else None
            po = path(*signals[other]["at"], signals[other]["dir"], signals[other]["cross"][0]) if signals[other].get("cross") else None
            leg = next((x for x in po if x not in set(pk or ())), None) if po is not None else None
            join(keep, [(signals[other], leg)])
            gone.add(other)
            n["heads at one stop line joined"] += 1
            v.remove(other)
    return [r for i, r in enumerate(signals) if i not in gone], n


def one_place(signals, net):
    """Tram heads the city page draws within ONE_PLACE m of each other, facing within 45°, are drawn once (#1399, "never
    two models in one place": OSM node 4415534262 at Flora from Olšanské náměstí, its records on the two legs of a fork
    43.5 m past it, where they cross, drawn 0.13 m apart; and near Flora the other way, OSM's 12200022794 moved before
    its switch by one_head onto the head the maintainer placed for both tracks side by side). The record of the most
    walks is drawn, the others `shownBy` its key; each still stops its own route's trams, and the drawn one shows them
    its aspect (src/cityJunctions.js face). Where: DRAWN_RIGHT m right of the stop line, or the pole the maintainer
    clicked. How many."""
    n, spots = 0, []
    for r in sorted((r for r in signals if not r.get("drop") and not r.get("shownBy")),
                    key=lambda r: (-(r.get("walks") or 0), head_key(r))):
        x, y = net.at(*r["at"])
        hx, hy = (v * r["dir"] for v in net.heading(*r["at"]))
        p = r["pole"] if r.get("approach") and r.get("pole") else (x + hy * DRAWN_RIGHT, y - hx * DRAWN_RIGHT)
        keep = next((k for k, q, kx, ky in spots if math.dist(p, q) <= ONE_PLACE and hx * kx + hy * ky > 0.7), None)
        if keep is None:
            spots.append((r, p, hx, hy))
        else:
            r["shownBy"] = head_key(keep)
            n += 1
    return n


def past_signs(signals, stops, net):
    """No stop line along a platform, short of its stop sign (the maintainer, 2026-12-19, #733: a signal stands past the
    sign, often at the crossing behind it). tools/placement.py platform_rule sees to it on the walks, HEAD_PAST m past
    the sign, but one_head moves a joined head back before its fork, and a head the maintainer clicked is not its to move:
    at Palackého náměstí the fork lies 0.1 m past the sign, so the line came 1.6 m before it, its surveyed pole 4.3 m past
    it, and a tram at red stood 5 m short of its stop. Such a line moves to HEAD_PAST m past the sign, no further than the
    route's crossing or its edge's end (the fork: still one head before it). A way's own line too. Only on the sign's own
    edge. [(head key, stop id, m moved)]."""
    by = defaultdict(list)
    for st in stops:
        if st.get("sign") and st.get("p0"):
            by[(st["sign"][0], st["dir"])].append(st)
    out = []
    for r in signals:
        if r.get("drop"):
            continue
        for q in (r, *(w for w in r.get("ways", ()) if "at" in w)):
            (e, m), d = q["at"], r["dir"]
            for st in by.get((e, d), ()):
                sign, p0 = st["sign"][1], st["p0"]
                start = p0[1] if p0[0] == e else (0.0 if d > 0 else net.length[e])
                if not (m - start) * d >= 0 < (sign - m) * d:
                    continue
                room = [HEAD_PAST, (net.length[e] - sign) if d > 0 else sign]
                cross = q.get("cross") or r["cross"]
                if cross[0] == e and (cross[1] - sign) * d > 0:
                    room.append((cross[1] - sign) * d)
                q["at"] = [e, r2(sign + d * min(room))]
                out.append((head_key(r), st["id"], r2((q["at"][1] - m) * d)))
                break
    return out


def stop_before(net, passes, e, m, d, back, depth=0):
    """The places `back` m before (edge e, m) the way d: [(edge, m, dir)], on into the track before its edge where it
    starts sooner (a fork's trunk; at a merge, each track joining it)."""
    left = back - (m if d > 0 else net.length[e] - m)
    if left <= 0:
        return [(e, m - d * back, d)]
    prev = (passes or {}).get(e * 2 + (0 if d > 0 else 1), ())
    if not prev or depth > 8:
        return [(e, 0.0 if d > 0 else net.length[e], d)]
    out = []
    for p in prev:
        pe, pd = p // 2, (1 if p % 2 else -1)    # (the end it leaves by: its b end, run toward it, or its a end)
        out += stop_before(net, passes, pe, net.length[pe] if pd > 0 else 0.0, pd, left, depth + 1)
    return out


def approach_heads(facts, net, xy, run=None, passes=None):
    """The maintainer's heads of an approach (data/truth.json `tramHeadPlaces`, tools/city_heads.py --approach-review,
    #1234), each answer's OSM signals (`nodes`) replaced by the heads clicked where they stand (`poles`, lat/lon): a head
    is the nearest track's that runs the answer's way (`toward`; the way trams run there, data/city.speeds.json `dir`
    `run`) within PLACED_REACH m: one its card's heads stood on before another, whichever side (a head on an arm over
    the tracks: Sokolovská's 3.0 m from a track no route runs, 3.3 m from its card's), then one it stands on the right
    of, then the nearest; its stop
    line PLACED_AHEAD m before it, on
    the track before where its own starts sooner (stop_before: a head by a fork stands for every branch); a line that
    comes out within AT_FORK m past the fork stands SWITCH_BEFORE m before it (Výtoň under the bridge, 0.6 m past on the
    turning track: the straight trams passed a head at stop for good; the maintainer's street picture of 2026-12-27
    shows it at go straight on). Not
    both tracks' where it stands between two: at Ohrada the straight track's head stands 1.2 m from the turning one,
    which leaves it at 7 degrees. [{id, nodes, heads: [(edge, m, dir, [x, y]), ...], old: the stop lines and ways of
    the heads its card showed (`stops`)}]; an answer that says the heads are as drawn (`asDrawn`) changes nothing."""
    out = []
    for f in facts:
        once = f["heads"] if f.get("oneHead") else None    # (as drawn, but one head: drawn once, mark_approaches)
        if not f.get("poles") and not f.get("none") and once is None:
            continue
        tx, ty = f["toward"]
        heads = []
        card = {int(re.match(r"\d+", k.split("@")[1]).group()) for k in f.get("heads") or () if "@" in k}
        for la, lo in f.get("poles") or ():
            (px,), (py,) = xy([la], [lo])
            px, py = float(px), float(py)
            near = []
            for e in net.tree.query(Point(px, py).buffer(PLACED_REACH)):
                e = int(e)
                m = net.project(e, px, py)
                qx, qy = net.at(e, m)
                hx, hy = net.heading(e, m)
                c = hx * tx + hy * ty
                if abs(c) < 0.5 or math.hypot(px - qx, py - qy) > PLACED_REACH:
                    continue
                d = 1 if c > 0 else -1
                if run is not None and run[e] and run[e] != d:
                    continue    # (trams run it the other way: Kobylisy's other track)
                lat = (px - qx) * hy * d - (py - qy) * hx * d    # (+: right of the way the tram runs)
                end = m < 0.05 or m > net.length[e] - 0.05    # (beyond the edge: at a fork, every leg's end is as near)
                near.append((end, e not in card, lat <= 0, abs(lat), e, m, d))
            for *_, e, m, d in sorted(near)[:1]:
                for se, sm, sd in stop_before(net, passes, e, m, d, PLACED_AHEAD):
                    if passes and (b := facing_behind(passes, net.length, se, sm, sd, AT_FORK)):
                        se, sd = b[0] // 2, (1 if b[0] % 2 else -1)
                        sm = max(0.0, net.length[se] - SWITCH_BEFORE) if sd > 0 else min(net.length[se], SWITCH_BEFORE)
                    heads.append((se, r2(sm), sd, [r2(px), r2(py)]))
        old = []
        for la, lo, hx, hy in f.get("stops", ()):
            (ox,), (oy,) = xy([la], [lo])
            old.append((float(ox), float(oy), hx, hy))
        out.append({"id": f["id"], "nodes": {int(v) for v in f["nodes"]}, "heads": heads, "old": old, "toward": (tx, ty),
                    "common": bool(f.get("common")), "none": bool(f.get("none")), "once": once, "moved": [], "stuck": 0})
    return out


def s_at(w, x, y, hx, hy, reach=1.0):
    """The walk's s where it passes the stop line (x, y) the way (hx, hy) within `reach` m, or None."""
    s, d = w.R.nearest(x, y)
    if s is None or d > reach:
        return None
    _, _, wx, wy = w.R.at(s)
    return s if wx * hx + wy * hy > 0.7 else None


def placed_approaches(w, sig, keep, approaches, passes, net=None, gone=None, aside=None):
    """The walk's OSM signals with the maintainer's heads of an approach in place of theirs (approach_heads): on a walk
    that passes one of the heads the card showed or one clicked, the answer's OSM signals are dropped, and every other
    from PLACED_SPAN m before the first of those to PLACED_SPAN m past the last (a node stands for other approaches'
    heads too: Kobylisy's from Střelničná, which pass neither, keep theirs); and each head clicked it passes is a
    signal placed there, kept: a head before a fork signals for every branch, one past it for its own (Ohrada from
    Krejcárek: the first head for both, the straight one's at the junction's edge, the maintainer 2026-12-12: "if the
    earlier of heads is shown to both directions then it must signalize to both of them. The latter one can show the
    stop or go for just that direction"). An answer with no head (`none`) drops them and places none; one whose head stands
    for its tracks side by side (`common`) places it on a walk that passes none clicked, abreast of its stop line.
    Each stop line is then the latest clear of the other tracks (clear_stop, with the walk's `net`). (sig, keep, the
    answered places [(lo, hi, the answer's id)] along the walk: answered_places); `gone` gathers the OSM signals
    dropped, (s, node, the answer's id): answered_signals; from `aside` (walk_points) they go too."""
    if not approaches:
        return sig, keep, []
    spans, mine = [], None
    for a in approaches:
        if a.get("once") is not None:
            continue
        got = sorted((s, k) for k, (e, m, d, _) in enumerate(a["heads"]) if (s := w.s_of(e, m, d)) is not None)
        old = [s for o in a["old"] if (s := s_at(w, *o)) is not None]
        if not got and not old:
            continue
        if not got and a.get("common") and net is not None:
            got = sorted((s, k) for k, (e, m, d, _) in enumerate(a["heads"])
                         if (s := s_at(w, *net.at(e, m), *(v * d for v in net.heading(e, m)), COMMON_REACH)) is not None)
        ss = [s for s, _ in got] + old
        lo, hi = min(ss) - PLACED_SPAN[0], max(ss) + PLACED_SPAN[1]
        spans.append((lo, hi, a["id"]))
        for q in sig + (aside or []):
            if gone is not None and (q[1] in a["nodes"] or lo <= q[0] <= hi):
                gone.append((q[0], q[1], a["id"]))
        sig = [q for q in sig if q[1] not in a["nodes"] and not lo <= q[0] <= hi]
        if aside:
            aside[:] = [q for q in aside if q[1] not in a["nodes"] and not lo <= q[0] <= hi]
        if not got:
            continue
        # (each head clicked its own of the answer's nodes where it has as many: two heads on one track one after the
        # other are two keys, `{node}@{edge}{dir}`; the last node for any more)
        nodes, poles = sorted(a["nodes"]), list(dict.fromkeys(tuple(h[3]) for h in a["heads"]))
        for s, k in got:
            node = nodes[min(poles.index(tuple(a["heads"][k][3])), len(nodes) - 1)]
            if net is not None:
                if mine is None:
                    mine = own_tracks(w, passes) | switched(w, passes)
                s2, ok = clear_stop(w, s, net, mine)
                a["moved"].append(round(s - s2, 1))
                a["stuck"] += (not ok) and bool(w.trips)    # (a timetable route's: a chain walk starting at the
                #                                             switch sees nothing behind it, Švehlova's four)
                s = s2
            sig.append((s, node, "placed"))
            keep = keep | {node}
    return sig, keep, spans


def own_heads(raw, sig, length):
    """tools/placement.py raw_signals' groups, with every head the maintainer placed standing as its own: the line's
    rules join the signals within SIGNAL_GROUP m of the one before into one junction's, which its first head stands for,
    and the second of two heads clicked one after the other was lost (Ohrada's straight one 21 m past the one for both
    branches, Karlovo náměstí's 28 m past its first, #1234). Not within SIGNAL_END m of the walk's ends, as raw_signals."""
    out = list(raw)
    for s, node, *kind in sig:
        if kind and kind[0] == "placed" and not any(abs(r["s"] - s) < 0.01 for r in out) \
                and pl.SIGNAL_END <= s <= length - pl.SIGNAL_END:
            out.append({"s": s, "cross": s, "ids": [node], "own": True, "placed": True, "keep": True})
    return sorted(out, key=lambda r: r["s"])


def own_tracks(w, passes):
    """The walk's edges and the other legs of the facing switches it passes: the tracks its stop line may stand by."""
    mine = {p[0] for p in w.pieces}
    for k in range(len(w.pieces) - 1):
        e, d = w.pieces[k][:2]
        trunk = e * 2 + (1 if d > 0 else 0)
        if len(passes.get(trunk, ())) >= 2:
            e2, d2 = w.pieces[k + 1][:2]
            leg = e2 * 2 + (0 if d2 > 0 else 1)
            mine |= {x // 2 for x in passes[trunk] if x != leg}
    return mine


def switched(w, passes):
    """The tracks a switch joins to the walk's, merging into it or leaving it, anywhere along it: a merge needs no stop
    line, the trams' right of way decides which goes first there (src/cityTrams.js _giveWay); only a track crossing
    the walk's does (the maintainer, 2026-12-12, #1234: "merging tracks need no stop line, signals and stop line are in
    front of a junction": Albertov, Bílá labuť, Náměstí Míru)."""
    out = set()
    for e, *_ in w.pieces:
        for end in (e * 2, e * 2 + 1):
            out |= {x // 2 for x in (passes or {}).get(end, ())}
    return out


def clear_stop(w, s, net, mine, foul=FOUL, body=BODY):
    """The walk's latest s' <= s where a tram waiting with its front there stands clear, its front and its `body` m
    behind, of every track that crosses or joins its path (within TOUCH m of it from CLEAR_BACK + body m before s to
    CLEAR_AHEAD m past), `foul` m from its centre: not its own nor one a switch joins to it (`mine`: own_tracks,
    switched), nor where one runs alongside it (BESIDE). The maintainer on the answers (2026-12-12, #1234): the stop line stays in front of the head and
    before another track's clearance, not to block its traffic, "better with more space available than just the
    minimum". (s', found): (s, False) where none is within CLEAR_BACK m. Behind the walk's start counts as clear."""
    ss = np.arange(s, max(0.0, s - CLEAR_BACK - body) - 1e-9, -0.5)
    if len(ss) < 2:
        return s, True
    R = w.R
    xy = np.column_stack([np.interp(ss, R.s, R.p[:, 0]), np.interp(ss, R.s, R.p[:, 1])])
    ahead = np.arange(s, min(R.length, s + CLEAR_AHEAD) + 1e-9, 0.5)
    path = shapely.LineString(np.vstack([xy[::-1], np.column_stack([np.interp(ahead, R.s, R.p[:, 0]),
                                                                    np.interp(ahead, R.s, R.p[:, 1])])]))
    others = [e for e in map(int, net.tree.query(path.buffer(foul))) if e not in mine
              and shapely.distance(net.lines[e], path) < TOUCH]
    if not others:
        return s, True
    pts = shapely.points(xy)
    hd = np.gradient(xy, axis=0)
    hd /= np.maximum(np.hypot(hd[:, 0], hd[:, 1]), 1e-9)[:, None]
    near = np.zeros(len(ss), bool)
    cos_beside = math.cos(math.radians(BESIDE))
    for e in others:
        ln = net.lines[e]
        dist = shapely.distance(ln, pts)
        t = shapely.line_locate_point(ln, pts)
        a = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.maximum(t - 1.0, 0.0)))
        b = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.minimum(t + 1.0, ln.length)))
        th = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
        alongside = np.abs((th * hd).sum(axis=1)) >= cos_beside
        near |= (dist < foul) & ~alongside
    n = int(round(body / 0.5))
    run = np.concatenate([np.cumsum(near[::-1])[::-1], [0]])    # (near points from each one back to the window's end)
    for k in np.flatnonzero(ss >= s - CLEAR_BACK - 1e-9):
        if run[k] - run[min(k + n + 1, len(ss))] == 0:
            return float(ss[k]), True
    return s, False


def answered_places(placed, spans):
    """A signal the walk's rules stood inside an answered place (placed_approaches) that is not one of its heads is
    dropped (`rule` answeredPlace): a junction's signal past it, moved back to its edge (afterJunction, junctionEdge),
    stood where the answer says no head stands (Ohrada's next junction, its turning trams). `approach` the answer's id:
    a line's signal there takes the answer's head before it, with its car lanes (src/cityLists.js, Palackého náměstí's
    on line 17). How many."""
    n = 0
    for d in placed:
        if d.get("drop") or d.get("placed"):
            continue
        a = next((a for lo, hi, a in spans if lo <= d["s"] <= hi), None)
        if a is not None:
            d["drop"], d["rule"], d["approach"] = True, "answeredPlace", a
            n += 1
    return n


def answered_signals(w, gone, st):
    """The OSM signals an answer dropped on the walk (placed_approaches `gone`) as dropped records at their own place,
    `approach` the answer's id, [(key, record)]: a line's signal there takes the answer's head before it, with its car
    lanes (src/cityLists.js, which pairs them last). The rules never saw them, so no record stood where the line's
    did: line 17's at s 8085, 53 m past the answer's head, and line 22's at s 12490 kept their own cycle beside it
    (test_line_junctions, #1234)."""
    out = []
    for s, node, a in gone:
        key, rec = signal_record(w, {"s": s, "s0": s, "cross": s, "ids": [node], "rule": "answeredPlace", "drop": True,
                                     "approach": a}, st)
        if w.gives(key[0], key[1]):
            out.append((key, rec))
    return out


def add_answered(signals, found):
    """The records answered_signals gave, one a node, edge and way (the first walk's), after the walks' merge: none
    whose key a merged record has (its decision stands). How many."""
    have, n = {head_key(r) for r in signals}, 0
    for _, rec in found:
        k = head_key(rec)
        if k not in have:
            have.add(k)
            signals.append(rec)
            n += 1
    return n


def mark_approaches(signals, approaches, net):
    """The records the maintainer's heads of an approach gave (its node's placed heads within MARK_NEAR m of a head
    clicked): `approach` its answer's id, `pole` where its head stands (tools/city_heads.py stands it there): the head
    clicked whose stop line it is, the first whose line lies on its track its way from its line to OWN_BACK m on (clear_stop
    moves a line back; approach-50.10166-14.47387's two OSM heads 12 m apart on one track take its two clicked 25 m apart), else the
    nearest. Not the nearest first: at Milady Horákové past Hradčanská the straight track's line lies 3.9 m from the
    turning track's head on the right and 8 m before its own on the island, which drew both on the right (#1234).
    One head for its tracks side by side (`common`), and one as drawn (`once`: the card's heads), is drawn once: by
    the record that stands rightmost the way trams go, the others `shownBy` its key (src/cityJunctions.js). An answer
    with no head this way (`none`) drops its nodes' heads that way within MARK_NEAR m of its card's stop lines
    (`answeredNone`: Do Vozovny's on a track no route runs). How many."""
    n, mine = 0, {}
    for r in signals:    # (a node two answers share is the one's whose head stands nearest: Zenklova's and Sokolovská's)
        if r.get("drop") or r.get("rule") != "placedHead":
            continue
        x, y = net.at(*r["at"])
        node = int(str(r["id"]).split("/")[-1])
        heads = [(i, h) for i, a in enumerate(approaches) if a.get("once") is None and node in a["nodes"] for h in a["heads"]]
        hx, hy = (v * r["dir"] for v in net.heading(*r["at"]))
        own = []
        for i, h in heads:
            lx, ly = net.at(h[0], h[1])
            gx, gy = (v * h[2] for v in net.heading(h[0], h[1]))
            ahead, side = (lx - x) * hx + (ly - y) * hy, (lx - x) * hy - (ly - y) * hx
            if gx * hx + gy * hy > 0.9 and abs(side) <= OWN_SIDE and -0.05 <= ahead <= OWN_BACK:
                own.append((ahead, i, h[3]))
        best = min(own, default=None)
        if best is None:
            best = min(((math.hypot(h[3][0] - x, h[3][1] - y), i, h[3]) for i, h in heads), default=None)
        if best is not None and math.hypot(best[2][0] - x, best[2][1] - y) <= MARK_NEAR:
            r["approach"], r["pole"] = approaches[best[1]]["id"], best[2]
            mine.setdefault(best[1], []).append(r)
            n += 1
    for a in approaches:    # (no head this way: its node's heads that way at the place go, a walk's that passed none too)
        if not a.get("none"):
            continue
        tx, ty = a["toward"]
        for r in signals:
            if r.get("drop") or int(str(r["id"]).split("/")[-1]) not in a["nodes"]:
                continue
            x, y = net.at(*r["at"])
            hx, hy = (v * r["dir"] for v in net.heading(*r["at"]))
            if hx * tx + hy * ty > 0.5 and any(math.hypot(o[0] - x, o[1] - y) <= MARK_NEAR for o in a["old"]):
                r["drop"], r["rule"] = True, "answeredNone"
    for i, a in enumerate(approaches):
        if a.get("once") is not None:
            group = [r for r in signals if head_key(r) in a["once"] and not r.get("drop")]
        elif a.get("common"):
            group = mine.get(i, [])
        else:
            continue
        tx, ty = a["toward"]
        shown = max(group, key=lambda r: (lambda p: p[0] * ty - p[1] * tx)(net.at(*r["at"])), default=None)
        for r in group:
            if r is not shown:
                r["shownBy"] = head_key(shown)
    return n


# ---------------------------------------------------------------- the facing switches (#1057)
def passes_of(g):
    """{end key: [end keys a tram may go on by]} in src/trackGraph.js's order (a switch's legs in it)."""
    out = defaultdict(list)
    P = g["passes"]
    for i in range(0, len(P), 4):
        x, y = P[i] * 2 + P[i + 1], P[i + 2] * 2 + P[i + 3]
        out[x].append(y)
        if y != x:
            out[y].append(x)
    return out


def facing_on(w, passes):
    """The facing switches along the walk as src/graphRoute.js facing finds them: [(s, piece index, trunk, leg)], one
    where forks lie within SWITCH_GAP m of the one before (a crossover's)."""
    out = []
    for k in range(len(w.pieces) - 1):
        e, d = w.pieces[k][:2]
        trunk = e * 2 + (1 if d > 0 else 0)
        if len(passes.get(trunk, ())) < 2:
            continue
        s = w.pieces[k][5]
        if out and s - out[-1][0] < SWITCH_GAP:
            continue
        e2, d2 = w.pieces[k + 1][:2]
        out.append((s, k, trunk, e2 * 2 + (0 if d2 > 0 else 1)))
    return out


def contact_at(s, targets, signals):
    """src/game.js _contactPos: CONTACT_BACK m before the switch at s, but not where a tram stands with its pantograph
    at a stop (its stop point in `targets`) or a signal (its stop line in `signals`): after the standing zone where 10 m
    are left before the switch, else before it where that is within 75 m."""
    zones = [(t - 20 - PANTO - 3, t + 12 - PANTO + 2) for t in targets] + [(g - 3 - 18 - PANTO, g - PANTO + 1) for g in signals]
    c = s - CONTACT_BACK
    for _ in range(3):
        z = next((z for z in zones if z[0] < c < z[1]), None)
        if z is None:
            break
        if s - (z[1] + 4) >= 10:
            c = z[1] + 4
        elif s - (z[0] - 2) <= 75:
            c = z[0] - 2
        else:
            break
    return c


def frog_on(w, net, s, leg):
    """How far past the fork at s the leg's edge lies a gauge off the walk, to 0.5 m, or None outside FROG_RANGE."""
    line = net.lines[leg >> 1]
    for k in range(1, int(FROG_RANGE[1] * 2) + 1):
        d = k * 0.5
        if s + d > w.R.length:
            return None
        x, y, _, _ = w.R.at(s + d)
        if line.distance(Point(x, y)) >= GAUGE:
            return d if d >= FROG_RANGE[0] else None
    return None


def stop_points_by_edge(stops):
    """The city's stop records' stop points by (edge, dir): {(e, d): [m, ...]}."""
    out = defaultdict(list)
    for st in stops:
        if st.get("point"):
            out[(st["point"][0], st["dir"])].append(st["point"][1])
    return out


def passed_points(w, points):
    """The walk's s of every stop point (stop_points_by_edge) it passes, by s (src/cityLists.js: the city's stops along
    the route, data.cityStopPoints)."""
    out = []
    for e, d, f, t, s0, _ in w.pieces:
        for m in points.get((e, d), ()):
            if min(f, t) - 1e-6 <= m <= max(f, t) + 1e-6:
                out.append(s0 + abs(m - f))
    return sorted(out)


def heads_on(w, signals):
    """The heads in use a tram of the walk stands before, as its route reads them (city_placement_check.walk_signals): [{ s }]. A
    walk by a track that joins at a head's fork passes one of its `lines` and maybe neither its own nor its s0 (Vinice)."""
    import city_placement_check as cpc
    es = {p[0] for p in w.pieces}
    near = [x for x in signals if any(q[0] in es for q in (x["s0"], x["at"], *x.get("lines", ())))]
    return [{"s": at} for _, at, r in cpc.walk_signals(w, near) if not r.get("drop")]


def walk_switches(w, net, passes, targets, placed, speed_switches=()):
    """The facing switches the walk gives, each [(trunk, dir), record] (the module's docstring, Switches)."""
    sigs = [d["s"] for d in placed if not d.get("drop")]
    fs = facing_on(w, passes)
    contacts = []
    for i, (s, _, _, _) in enumerate(fs):
        c = contact_at(s, targets, sigs)
        if i and c < contacts[-1] + CONTACT_GAP and s - fs[i - 1][0] < FOLLOW:
            c = min(contacts[-1] + CONTACT_GAP, s - PANTO - 1)
        contacts.append(c)

    def at(v):
        if v < 0 or v > w.length:
            return None
        e, m, _ = w.place(v)
        return [e, r2(m)]
    out = []
    for (s, k, trunk, leg), c in zip(fs, contacts):
        e, d, _, t = w.pieces[k][:4]
        if not w.gives(e, d):
            continue
        rec = {"id": f"switch:{trunk}", "trunk": trunk, "dir": d, "at": [e, r2(t)], "contact": at(c),
               "indicator": at(s - INDICATOR_BACK)}
        tr = turn_at(w, s)
        rec["turn"] = {"side": tr[0], "to": at(tr[1])} if tr else None
        sp = speed_switch_at(speed_switches, net.at(e, t), heading_on(w, s - 1, 1))
        if sp:
            alt = next(z for z in passes[trunk] if z != leg)
            rec["speed"] = {"number": sp["number"], "straight": sp.get("straight"), "diverging": sp.get("diverging"),
                            "plate": at(s - PLATE), "call": at(s - CALL), "entry": at(s - ENTRY), "frog": frog_on(w, net, s, alt)}
        out.append(((trunk, d), rec))
    return out


def speed_switch_at(speed_switches, at, h):
    """The speed switch (speed_switches) whose fork is at `at`, the way in heading `h`: within its own `near` m, and
    within TURN degrees of its `heading` where it has one; or None."""
    import switch_lamps_review as slr
    for q in speed_switches:
        if math.hypot(q["x"] - at[0], q["y"] - at[1]) >= q.get("near", SPEED_SWITCH_NEAR):
            continue
        if q.get("heading") is not None:
            a = math.radians(q["heading"])
            if (math.cos(a) * h[0] + math.sin(a) * h[1]) / (math.hypot(*h) or 1.0) < math.cos(math.radians(slr.TURN)):
                continue
        return q
    return None


def turn_at(w, s):
    """src/indicators.js junctionTurns at the switch at s: (side, s where the blinking ends) or None."""
    h0 = heading_on(w, s, 3)

    def ang(v):
        h = heading_on(w, v, 3)
        return math.atan2(h0[0] * h[1] - h0[1] * h[0], h0[0] * h[0] + h0[1] * h[1])
    d = ang(s + IND_RUN)
    if abs(d) < IND_TURN:
        return None
    s1 = s
    while s1 < s + 2 * IND_RUN and abs(ang(s1)) < 0.8 * abs(d):
        s1 += 2
    return ("left" if d > 0 else "right"), s1


def osm_switches():
    """The snapshot's OSM switch nodes (railway=switch) in the city's frame: [(x, y, ref or None)]."""
    import osm_local
    from geo import Frame
    F = Frame()
    out = []
    for n in osm_local.nodes(lambda t: t.get("railway") == "switch"):
        x, y = F.xy(n["lat"], n["lon"])
        out.append((float(x), float(y), (n.get("tags") or {}).get("ref")))
    return out


def plate_number(ref):
    """An OSM ref as the plate reads it: "647.L" is the register's and the plate's 647L, "U 17" U17."""
    return str(ref or "").replace(".", "").replace(" ", "").strip()


def number_switches(switches, net, nodes, log=None, facts=()):
    """A facing switch's plate numbers from data/truth.json `switchNumbers` (`facts`: within switch_lamps_review
    NEAR m and TURN degrees of the fork and way in), else the OSM node's `ref` (NUMBER_NEAR, NUMBER_CLEAR).
    Only a fact can give a second lamp its own number on a shared graph fork. Counts."""
    n = Counter()
    if facts:
        import switch_lamps_review as slr
        from geo import Frame
        frame = Frame()
        for rec in switches:
            x, y = net.at(*rec["at"])
            hx, hy = net.heading(*rec["at"])
            if rec.get("dir", 1) < 0:
                hx, hy = -hx, -hy
            f = slr.fact_for(facts, frame, (x, y), (hx, hy))
            if f:
                rec["number"] = f["number"]
                if f.get("secondNumber"):
                    rec["secondNumber"] = f["secondNumber"]
                n["from the register (data/truth.json switchNumbers)"] += 1
    if not nodes:
        return n
    xy = np.array([(x, y) for x, y, _ in nodes], float)
    for rec in switches:
        if rec.get("number"):
            continue
        x, y = net.at(*rec["at"])
        d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
        i0 = int(np.argmin(d))
        if d[i0] > NUMBER_NEAR:
            n["no OSM switch node at the fork"] += 1
            continue
        # (the nodes as near as the nearest within NUMBER_CLEAR m: a crossover's two, or one switch on both tracks'
        # ways; their ref where they all have the same)
        refs = {nodes[i][2] for i in np.flatnonzero(d <= min(d[i0] + NUMBER_CLEAR, NUMBER_NEAR))}
        if len(refs) > 1:
            n["OSM switch nodes alike near with other refs: none taken"] += 1
            continue
        ref = refs.pop()
        if not ref:
            n["its OSM node without a ref"] += 1
            continue
        rec["number"] = plate_number(ref)
        n["numbered"] += 1
    return n


def lamp_buildings(points, root=ROOT, near=LAMP_NEAR_BLD):
    """The buildings a switch's lamp may not stand in, within `near` m of `points` (the switches): STRtrees of IPR's
    LOD2 model in plan (tools/street_profile.py lod2_plan: data/city.geo.json, .bld.bin) and of OSM's outlines (the
    snapshot's extract; a roof, a building site and a part above the ground left out as tools/city_osm.py buildings
    does). The tiles draw both."""
    import osm_local
    import street_profile
    from geo import Frame
    pts = np.asarray(points, float).reshape(-1, 2)
    if not len(pts):
        return []
    box = (pts[:, 0].min() - near, pts[:, 1].min() - near, pts[:, 0].max() + near, pts[:, 1].max() + near)
    out = [t for t in [street_profile.lod2_plan("city", root, box)] if t is not None]
    ways = [w for w in osm_local.ways(lambda t: "building" in t and t["building"] not in ("roof", "construction", "no")
                                      and not t.get("building:min_level") and not t.get("min_height"))
            if len(w.get("geometry") or []) >= 3]
    if not ways:
        return out
    n = np.cumsum([0] + [len(w["geometry"]) for w in ways])
    x, y = Frame().xy([q["lat"] for w in ways for q in w["geometry"]], [q["lon"] for w in ways for q in w["geometry"]])
    x, y = np.asarray(x, float), np.asarray(y, float)
    cells = {(int(cx), int(cy)) for cx, cy in np.floor(pts / near)}
    keep = []
    for i in range(len(ways)):
        cx, cy = int(math.floor(x[n[i]] / near)), int(math.floor(y[n[i]] / near))
        if any((cx + dx, cy + dy) in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            p = shapely.Polygon(np.column_stack([x[n[i]:n[i + 1]], y[n[i]:n[i + 1]]]))
            if p.is_valid and p.area > 1.0:
                keep.append(p)
    if keep:
        out.append(shapely.STRtree(keep))
    return out


def hang_lamps(switches, net, g, supports, facts=(), buildings=(), log=None, routed=None):
    """Each facing switch's lamp (`lamp`: [x, y, mount], where its box hangs) beside the track, where the maintainer has
    it (#1252: past the switch, the closest pole on the right the cab sees; 2026-12-14: "put them on side, and make sure
    they're not placed inside buildings"): on the closest support right of all its ways (a pole 0, LAMP_OFF m from its
    axis to the tram; a wall's rosette 1, out of the wall) that the cab sees until its front reaches the switch,
    LAMP_ANGLE off ahead at most from the eye EYE_BACK m behind the front; else from the wire (2) WIRE_SIDE m right of
    its rightmost way WIRE_PAST m past it (the overhead line's span wire), else so left of its leftmost way; else none
    (`lamp` None: a hall's track, or no room). A lamp hangs LAMP_CLEAR m from every track's axis at least, never over
    the track, BLD_PAD m out of the `buildings` (STRtrees: lamp_buildings) and LAMP_GAP m from every lamp hung before
    it: the switches in turn, so two switches never share a place. A place a building hides from the cab all the way in
    (LAMP_BEHIND) gives way to the next one it does not hide, and is kept only where there is none (seven lamps of 710,
    among them Smíchov's 507, which its loop's lamp had covered for, #1607). A switch
    of data/truth.json `switchLamps` (`facts`, its `places`) shows its ways as the maintainer answered (`lampShows`:
    sides, other, rule or none; tools/switch_lamps_review.py); a switch with no answer whose two ways lead to opposite
    sides ahead (ways_ahead, sides_ahead) shows left and right (`lampShows` sides). Counts of each mount; `log` names the
    switches left with no place right of the track.
    Where tracks join at the fork's very node it is one set of points faced from each (joined_trunks): one lamp, hung
    for the way in of the most walks, the others' records `lampOf` its trunk and with its place (share_lamps, after
    lamps_beside), where they show the same number and way of naming and come in within LAMP_JOIN of it (Vinice's 639
    twice, a player's note of 2026-12-25, #1607)."""
    a, b = g["edges"]["a"], g["edges"]["b"]
    ends = defaultdict(list)
    for i in range(len(a)):
        ends[a[i]].append(i * 2)
        ends[b[i]].append(i * 2 + 1)
    sp = np.array([[s[0], s[1], s[2]] for s in supports], dtype=float).reshape(-1, 3)
    n = Counter()
    taken = []          # (the lamps hung so far)
    passes = passes_of(g)
    if facts:
        import geo
        import switch_lamps_review
        frame = geo.Frame()

    def run(k, d):
        """End k's edge from that end for d m: its points."""
        e, L = k >> 1, net.length[k >> 1]
        return net.cut(e, 0, min(L, d)) if k & 1 == 0 else net.cut(e, L, max(0.0, L - d))

    def free(x, y, clear=LAMP_CLEAR):
        """Clear of every track, every building and every lamp hung before."""
        p = Point(x, y)
        if len(net.tree.query(p, predicate="dwithin", distance=clear)):
            return False
        if any(len(t.query(p, predicate="dwithin", distance=BLD_PAD)) for t in buildings):
            return False
        return all(math.hypot(x - u, y - v) >= LAMP_GAP for u, v in taken)

    by_trunk = {r["trunk"]: r for r in switches}

    def way_in(t):
        (x1, y1), (x0, y0) = run(t, 3.0)[0], run(t, 3.0)[-1]
        q = math.hypot(x1 - x0, y1 - y0) or 1e-9
        return (x1 - x0) / q, (y1 - y0) / q

    main = {}           # (a joined track's trunk -> the one whose lamp it reads)
    for rec in switches:
        t = rec["trunk"]
        same = [t, *(c for c in joined_trunks(passes, t) if c in by_trunk and set(passes[c]) == set(passes[t]))]
        first = max(same, key=lambda c: (by_trunk[c].get("walks") or 0, -c))
        (ux, uy), (vx, vy) = way_in(t), way_in(first)
        if first != t and ux * vx + uy * vy >= math.cos(LAMP_JOIN) and all(
                rec.get(k) == by_trunk[first].get(k) for k in ("number", "secondNumber", "speed")):
            main[t] = first

    for rec in sorted(switches, key=lambda r: r["trunk"] in main):    # (a joined one after its first: its lamp known)
        t = rec["trunk"]
        node = (a if t & 1 == 0 else b)[t >> 1]
        back = run(t, 3.0)
        (nx, ny), (px, py) = back[0], back[-1]
        hl = math.hypot(nx - px, ny - py) or 1e-9
        hx, hy = (nx - px) / hl, (ny - py) / hl
        fx, fy = run(t, 15.0)[-1]       # (the point a lamp beside the track faces, src/cityLamps.js FACE_FROM)
        legs = []
        for k in ends[node]:
            if k == t:
                continue
            q = run(k, LAMP_RUN)
            if len(q) > 1 and (q[1][0] - nx) * hx + (q[1][1] - ny) * hy > 0:
                legs.append(shapely.LineString(q))
        if not legs:
            continue
        # (how it shows its ways, a lamp hung or not, as the ride's chip reads it: the maintainer's answer, else left
        # and right where its two ways lead to opposite sides ahead)
        f = facts and switch_lamps_review.fact_for(facts, frame, (nx, ny), (hx, hy))
        if f:
            rec["lampShows"] = f["shows"]
            n["answered"] += 1
        elif sides_ahead(ways_ahead(net, passes, t)):
            rec["lampShows"] = "sides"
            n["sides ahead"] += 1
        if t in main and by_trunk[main[t]].get("lampShows") == rec.get("lampShows"):
            rec["lampOf"] = main[t]
            n["a joined track's: the first's lamp"] += 1
            continue

        def side_of_all(x, y, sg, legs=legs):
            """Right (sg 1) or left (-1) of every way."""
            for ln in legs:
                m = ln.project(Point(x, y))
                p0, p1 = ln.interpolate(max(0.0, m - 0.5)), ln.interpolate(min(ln.length, m + 0.5))
                if sg * ((p1.x - p0.x) * (y - p0.y) - (p1.y - p0.y) * (x - p0.x)) >= 0:   # (+ left of the way)
                    return False
            return True

        eyes = [face_point(net, passes, t, d) for d in LAMP_BEHIND]

        def hidden(x, y, eyes=eyes):
            """Whether a building stands between it and the cab all the way in."""
            return bool(buildings) and all(any(len(b.query(shapely.LineString([e, (x, y)]), predicate="intersects"))
                                               for b in buildings) for e in eyes)

        def seen(x, y, nx=nx, ny=ny, hx=hx, hy=hy):
            vx, vy = x - nx, y - ny
            al, lat = vx * hx + vy * hy, hx * vy - hy * vx
            return al >= 0 and math.atan2(abs(lat), al + EYE_BACK) <= LAMP_ANGLE

        best = unseen = None        # (unseen: the first place, behind a building)
        if len(sp):
            vx, vy = sp[:, 0] - nx, sp[:, 1] - ny
            al, lat = vx * hx + vy * hy, hx * vy - hy * vx
            ok = (al >= 0) & (al <= LAMP_AHEAD) & (lat < 0) & (-lat <= LAMP_SIDE) & (np.arctan2(-lat, al + EYE_BACK) <= LAMP_ANGLE)
            for i in sorted(np.flatnonzero(ok), key=lambda i: al[i]):
                sx, sy, wall = sp[i, 0], sp[i, 1], int(sp[i, 2])
                ux, uy = fx - sx, fy - sy
                ul = math.hypot(ux, uy) or 1e-9
                for o in (WALL_OUT if wall else (LAMP_OFF,)):
                    x, y = sx + ux / ul * o, sy + uy / ul * o
                    if side_of_all(x, y, 1) and free(x, y, LAMP_CLEAR if wall else LAMP_CLEAR - LAMP_OFF):
                        if hidden(x, y):
                            unseen = unseen or [r2(x), r2(y), wall]
                            continue
                        best = [r2(x), r2(y), wall]
                        break
                if best:
                    break
        def wire(sg, behind=False, hidden=hidden, legs=legs, side_of_all=side_of_all, seen=seen, hx=hx, hy=hy, nx=nx, ny=ny):
            # (from the wire beside the outermost way on that side)
            for past in WIRE_PAST:
                for off in WIRE_SIDE:
                    far = None
                    for ln in legs:
                        p = ln.interpolate(min(ln.length, past))
                        q = ln.interpolate(max(0.0, min(ln.length, past) - 0.5))
                        dx, dy = p.x - q.x, p.y - q.y
                        dl = math.hypot(dx, dy) or 1e-9
                        x, y = p.x + sg * dy / dl * off, p.y - sg * dx / dl * off   # (right of the way for sg 1)
                        lt = sg * (hx * (y - ny) - hy * (x - nx))
                        if far is None or lt < far[2]:
                            far = (x, y, lt)
                    if side_of_all(far[0], far[1], sg) and seen(far[0], far[1]) and free(far[0], far[1]) \
                            and (behind or not hidden(far[0], far[1])):
                        return [r2(far[0]), r2(far[1]), 2]
            return None

        if best is None:
            best = wire(1)
        if best is None:
            best = wire(-1)
            if best:
                n["left"] += 1
                log and log(f"  {rec['id']}: no place right of its ways, from the wire left of them at {best[:2]}")
        if best is None:
            best = unseen or wire(1, True) or wire(-1, True)
            if best:
                n["behind a building"] += 1
                log and log(f"  {rec['id']}: every place beside its ways behind a building, at {best[:2]}")
        if best is None:
            # (no place beside the track: in a hall, its tracks inside a building's outline, where a depot's switches
            # are worked by hand, the maintainer, #1252; or among other tracks)
            p = legs[0].interpolate(min(legs[0].length, WIRE_PAST[0]))
            hall = any(len(t.query(p, predicate="within")) for t in buildings)
            rec["lamp"] = None
            n["hall" if hall else "none"] += 1
            log and log(f"  {rec['id']}: no place beside its ways{', the track in a building' if hall else ''}: no lamp")
            continue
        taken.append(best[:2])
        rec["lamp"] = best
        n[("pole", "wall", "wire")[best[2]]] += 1
        if rec.get("secondNumber"):
            # A combined P then L fork still has two lamps (maintainer, 2026-12-16). Keep L left of the ways.
            other = wire(-1) or wire(-1, True)
            if other is None and best[2] == 2:
                # A parallel track can leave no room on the left. Keep L at the clear wire point and move P
                # farther right along that span, checking its sight line and clearance again.
                x, y = r2(best[0] + hy), r2(best[1] - hx)
                if side_of_all(x, y, 1) and seen(x, y) and free(x, y):
                    other, rec["lamp"] = best, [x, y, 2]
            rec["secondLamp"] = other
            if other:
                taken.append(rec["lamp"][:2] if other is best else other[:2])
                n["wire"] += 1
                n["paired"] += 1
            else:
                log and log(f"  {rec['id']}: no clear place left of its ways for {rec['secondNumber']}")
    n.update(lamps_beside(switches, net, g, buildings, log, routed))
    share_lamps(switches)
    return n


def share_lamps(switches):
    """A joined track's switch record given its first's lamp (`lampOf`, hang_lamps): where it hangs and what it faces."""
    by_trunk = {r["trunk"]: r for r in switches}
    for r in switches:
        o = by_trunk.get(r.get("lampOf"))
        if o:
            r.update({k: o[k] for k in ("lamp", "secondLamp", "lampFaces", "lampArm") if k in o})


def face_point(net, passes, t, d=FACE_FROM):
    """(x, y) d m back from end t's switch along the way trams come to it: up its trunk, and on over the edge before
    where the trunk is shorter, through a node with one way on (the page took the trunk alone: 685L's trunk is
    4.16 m long, so its lamp faced 685P's fork, #1252)."""
    k, left = t, d
    for _ in range(16):
        e, L = k >> 1, net.length[k >> 1]
        on = passes.get(k ^ 1) or []
        if L >= left or len(on) != 1:
            return tuple(net.at(e, min(L, left)) if k & 1 == 0 else net.at(e, max(0.0, L - left)))
        left -= L
        k = on[0]
    return tuple(net.at(k >> 1, 0.0) if k & 1 == 0 else net.at(k >> 1, net.length[k >> 1]))


def lamps_beside(switches, net, g, buildings=(), log=None, routed=None):
    """Lamps of close switches hung side by side (the maintainer, 2026-12-18: "place them side by side when it makes
    sense for nearby switches so they don't get hidden one behind another", 685P and 685L). Every lamp gets the point
    it faces, `lampFaces` (face_point). A facing switch whose next facing switch lies on one of its legs within
    LAMP_PAIR_NEAR m, whose lamp covers more than LAMP_HIDE of the other's box from LAMP_SEEN m before the first fork
    (LAMP_BOX wide, the eye on the track), hangs its pair beside each other across the way in, at the place along of
    the lamp that stays, both facing the first switch's way in:
    - one turning right and one left (a P then an L): the right one's lamp stays right of the ways, the left one's
      hangs from the wire left of both switches' ways, as one fork's P and L do (hang_lamps, secondNumber); where a
      parallel track leaves no room on the left (685P and 685L, the other way's track 3 m off), L takes P's place and
      P hangs LAMP_PAIR m farther right, L left of P as the driver sees them;
    - both turning one way (L1 then L2), or one of no side: the second's lamp LAMP_PAIR m beside the first's, farther
      from the track, on its mount (the switch met first nearer the track: the maintainer, 2026-12-18).
    The lamp moved off a pole's or a wall's place holds on by an arm to the one it hangs beside (`lampArm`: where
    the arm meets it). A pair with no free place beside stays as it was, logged. Only the timetable's track: both
    switches' ways in on `routed` (the edges the timetable's routes run on; None: every track). A depot's switches are
    mostly thrown by hand and stay as hang_lamps hangs them (the maintainer, 2026-12-18: "they don't need to be grouped
    together"). Counts: beside, its kinds, no room, off the timetable's track."""
    a, b = g["edges"]["a"], g["edges"]["b"]
    ends = defaultdict(list)
    for i in range(len(a)):
        ends[a[i]].append(i * 2)
        ends[b[i]].append(i * 2 + 1)
    passes = passes_of(g)
    n = Counter()
    by_trunk = {r["trunk"]: r for r in switches}
    node_of = lambda k: (a if k & 1 == 0 else b)[k >> 1]     # noqa: E731
    for r in switches:
        if r.get("lamp"):
            r["lampFaces"] = [r2(v) for v in face_point(net, passes, r["trunk"])]

    def frame(r):
        """Its fork node, the fork's place and the unit way in there."""
        t = r["trunk"]
        e, L = t >> 1, net.length[t >> 1]
        (nx, ny), q = (net.at(e, 0.0), net.at(e, min(3.0, L))) if t & 1 == 0 else (net.at(e, L), net.at(e, max(0.0, L - 3.0)))
        hl = math.hypot(nx - q[0], ny - q[1]) or 1e-9
        return node_of(t), nx, ny, (nx - q[0]) / hl, (ny - q[1]) / hl

    def legs_of(r):
        node, nx, ny, hx, hy = frame(r)
        out = []
        for k in ends[node]:
            if k == r["trunk"]:
                continue
            e, L = k >> 1, net.length[k >> 1]
            q = net.cut(e, 0, min(L, LAMP_RUN)) if k & 1 == 0 else net.cut(e, L, max(0.0, L - LAMP_RUN))
            if len(q) > 1 and (q[1][0] - nx) * hx + (q[1][1] - ny) * hy > 0:
                out.append((k, shapely.LineString(q)))
        return out

    def turn_of(r):
        """'left', 'right' or None: the side its leg off the straight one turns to (src/cityLamps.js _names)."""
        node, nx, ny, hx, hy = frame(r)
        ang = []
        for k, ln in legs_of(r):
            p = ln.interpolate(min(ln.length, LEG_LOOK))
            vx, vy = p.x - nx, p.y - ny
            ang.append(math.atan2(hx * vy - hy * vx, hx * vx + hy * vy))
        if len(ang) != 2:
            return None
        off = max(ang, key=abs)
        return "left" if off > 0 else "right"

    def covered(r1, l1, l2):
        """The most one lamp covers of the other's box as the tram comes to r1's fork."""
        node, nx, ny, _, _ = frame(r1)
        worst = 0.0
        for d in LAMP_SEEN:
            ex, ey = face_point(net, passes, r1["trunk"], d)
            if math.hypot(ex - nx, ey - ny) < d - 0.5:
                break
            d1, d2 = math.hypot(l1[0] - ex, l1[1] - ey), math.hypot(l2[0] - ex, l2[1] - ey)
            th = abs(math.atan2(l1[1] - ey, l1[0] - ex) - math.atan2(l2[1] - ey, l2[0] - ex))
            th = min(th, 2 * math.pi - th)
            worst = max(worst, 1 - th / ((LAMP_BOX / d1 + LAMP_BOX / d2) / 2))
        return worst

    def free(x, y, skip):
        p = Point(x, y)
        if len(net.tree.query(p, predicate="dwithin", distance=LAMP_CLEAR)):
            return False
        if any(len(t.query(p, predicate="dwithin", distance=BLD_PAD)) for t in buildings):
            return False
        for o in switches:
            for key in ("lamp", "secondLamp"):
                q = o.get(key)
                if q and not (o is skip and key == "lamp") and math.hypot(x - q[0], y - q[1]) < LAMP_GAP:
                    return False
        return True

    def side_of_all(x, y, sg, lines):
        for ln in lines:
            m = ln.project(Point(x, y))
            p0, p1 = ln.interpolate(max(0.0, m - 0.5)), ln.interpolate(min(ln.length, m + 0.5))
            if sg * ((p1.x - p0.x) * (y - p0.y) - (p1.y - p0.y) * (x - p0.x)) >= 0:   # (+ left of the way)
                return False
        return True

    def seen(r, x, y):
        _, nx, ny, hx, hy = frame(r)
        vx, vy = x - nx, y - ny
        al, lat = vx * hx + vy * hy, hx * vy - hy * vx
        return al >= 0 and math.atan2(abs(lat), al + EYE_BACK) <= LAMP_ANGLE

    paired = set()
    for r1 in switches:
        if not r1.get("lamp") or r1.get("secondLamp") or id(r1) in paired:
            continue
        for k, _ in legs_of(r1):
            s2 = by_trunk.get(k ^ 1)
            if (not s2 or s2 is r1 or not s2.get("lamp") or s2.get("secondLamp") or id(s2) in paired
                    or net.length[k >> 1] > LAMP_PAIR_NEAR):
                continue
            if max(covered(r1, r1["lamp"], s2["lamp"]), covered(r1, s2["lamp"], r1["lamp"])) <= LAMP_HIDE:
                continue
            if routed is not None and not (r1["trunk"] >> 1 in routed and k >> 1 in routed):
                n["beside: off the routes"] += 1
                continue
            _, nx, ny, hx, hy = frame(r1)
            ux, uy = -hy, hx                                   # (left of the way in)

            def lat(p, nx=nx, ny=ny, ux=ux, uy=uy):
                return (p[0] - nx) * ux + (p[1] - ny) * uy

            def along(p, nx=nx, ny=ny, hx=hx, hy=hy):
                return (p[0] - nx) * hx + (p[1] - ny) * hy

            t1, t2 = turn_of(r1), turn_of(s2)
            lines = [ln for _, ln in legs_of(r1)] + [ln for _, ln in legs_of(s2)]
            moves, kind = None, None
            if {t1, t2} == {"left", "right"}:
                right, left = (r1, s2) if t1 == "right" else (s2, r1)
                if lat(right["lamp"]) < 0:
                    # (P stays right of the ways; L from the wire left of both switches' ways, across from it)
                    al = along(right["lamp"])
                    cut = shapely.LineString([(nx + al * hx - 30 * ux, ny + al * hy - 30 * uy),
                                              (nx + al * hx + 30 * ux, ny + al * hy + 30 * uy)])
                    hits = [lat((p.x, p.y)) for ln in lines for p in shapely.get_parts(cut.intersection(ln))
                            if p.geom_type == "Point"]
                    edge = max(hits) if hits else 0.0
                    for off in WIRE_SIDE:
                        for da in (0.0, 1.0, -1.0, 2.0, -2.0):
                            x = nx + (al + da) * hx + (edge + off) * ux
                            y = ny + (al + da) * hy + (edge + off) * uy
                            if side_of_all(x, y, -1, lines) and seen(r1, x, y) and free(x, y, left):
                                moves, kind = [(left, [r2(x), r2(y), 2])], "right and left"
                                break
                        if moves:
                            break
                    if moves is None:
                        # (a parallel track leaves no room on the left: L at P's place and P LAMP_PAIR m farther
                        # right, as one fork's P and L, hang_lamps; L left of P as the driver sees them)
                        for da in BESIDE_ALONG:
                            x = right["lamp"][0] - LAMP_PAIR * ux + da * hx
                            y = right["lamp"][1] - LAMP_PAIR * uy + da * hy
                            if seen(r1, x, y) and free(x, y, right):
                                moves = [(left, list(right["lamp"])), (right, [r2(x), r2(y), right["lamp"][2]])]
                                kind = "right and left, on the right"
                                break
            if moves is None:
                # (one side: the second beside the first, farther from the track)
                sg = 1 if lat(r1["lamp"]) > 0 else -1
                for da in BESIDE_ALONG:
                    x = r1["lamp"][0] + sg * LAMP_PAIR * ux + da * hx
                    y = r1["lamp"][1] + sg * LAMP_PAIR * uy + da * hy
                    if seen(r1, x, y) and free(x, y, s2):
                        moves, kind = [(s2, [r2(x), r2(y), r1["lamp"][2]])], "one side"
                        break
            if moves is None:
                n["beside: no room"] += 1
                log and log(f"  {r1['id']} and {s2['id']}: their lamps hide one another, no free place beside")
                continue
            for moved, lamp in moves:
                moved["lamp"] = lamp
            # (a lamp moved off its support's place, a pole's or a wall's, holds on by an arm to the lamp it hangs
            # beside: `lampArm`, where the arm meets that lamp; one hung from the wire needs none)
            out, other = moves[-1][0], (r1 if moves[-1][0] is s2 else s2)
            if out["lamp"][2] in (0, 1):
                out["lampArm"] = list(other["lamp"][:2])
            s2["lampFaces"] = r1["lampFaces"]
            paired.update((id(r1), id(s2)))
            n["beside"] += 1
            n[f"beside: {kind}"] += 1
            break
    return n


def same_switch(a, b, net, tol=None):
    """Whether two walks placed a switch's contact and signs alike: each place both have within `tol` m on the ground (a
    walk that starts nearer the switch lacks the places before it; that is no other decision)."""
    tol = PLACE_TOL if tol is None else tol

    def near(pa, pb):
        return pa is None or pb is None or math.dist(net.at(*pa), net.at(*pb)) <= tol
    if not (near(a["contact"], b["contact"]) and near(a["indicator"], b["indicator"])):
        return False
    ta, tb = a.get("turn"), b.get("turn")
    if (ta is None) != (tb is None) or (ta and (ta["side"] != tb["side"] or not near(ta["to"], tb["to"]))):
        return False
    sa, sb = a.get("speed"), b.get("speed")
    if (sa is None) != (sb is None):
        return False
    return sa is None or (sa["number"] == sb["number"] and all(near(sa[k], sb[k]) for k in ("plate", "call", "entry"))
                          and (sa["frog"] is None or sb["frog"] is None or abs(sa["frog"] - sb["frog"]) <= tol))


def merge_switches(walks, found, net):
    """The switches of all walks as one list, and counts: per trunk and direction the record of the most trips (of
    those alike, the one with the most places), the others by the leg they leave or arrive by (`ways`: `leg`, `from`)."""
    by = defaultdict(dict)
    for wi, recs in found.items():
        for key, rec in recs:
            by[key].setdefault(wi, rec)
    out, n = [], Counter()
    for key in sorted(by):
        have = by[key]
        reps, of = [], {}
        for wi, rec in have.items():
            k = next((i for i, r in enumerate(reps) if same_switch(r, rec, net)), None)
            if k is None:
                reps.append(rec)
                k = len(reps) - 1
            of[wi] = k
        trips = Counter()
        for wi, k in of.items():
            trips[k] += walks[wi].trips or 1
        base_k = max(trips, key=lambda k: (trips[k], -k))
        full = lambda r: sum(r[f] is not None for f in ("contact", "indicator"))  # noqa: E731
        base_wi = max((wi for wi, k in of.items() if k == base_k), key=lambda wi: (full(have[wi]), walks[wi].trips, -wi))
        base = dict(have[base_wi])
        base["walks"] = len(have)
        if len(reps) > 1:
            # (a signal past the switch stands by the way out, so its contact: by the leg taken first, as a signal's
            # ways, then by the one arrived by)
            place = {wi: (key[0] >> 1, key[1], have[wi]["at"][1]) for wi in have}
            seqs = {wi: ahead(walks[wi], *place[wi]) for wi in have}
            backs = {wi: behind(walks[wi], *place[wi]) for wi in have}
            base_legs = {x for wi, k in of.items() if k == base_k for x in seqs[wi]}
            base_from = {x for wi, k in of.items() if k == base_k for x in backs[wi]}
            ways = {}
            for wi, k in sorted(of.items(), key=lambda q: -(walks[q[0]].trips or 1)):
                if k == base_k:
                    continue
                leg = next((("leg", x) for x in seqs[wi] if x not in base_legs), None)
                if leg is None:
                    leg = next((("from", x) for x in backs[wi] if x not in base_from), None)
                if leg is None:
                    n["walks read as the most trips'"] += 1
                    continue
                if leg in ways and ways[leg] != k:
                    n["legs whose walks differ"] += 1
                    continue
                ways[leg] = k
            listed = [{how: leg, **{f: reps[k].get(f) for f in SW_KEYS if reps[k].get(f) != base.get(f)}}
                      for (how, leg), k in sorted(ways.items(), key=lambda q: (q[0][0] == "from", q[0][1]))]
            if listed:
                base["ways"] = listed
                n["with ways"] += 1
        n["switches"] += 1
        n["speed switches"] += "speed" in base
        out.append(base)
    return out, n


def speed_switches(truth, nodes=()):
    """data/truth.json's speed switches in the city's frame: [{number, straight, diverging, x, y, near?, heading?}]. Each
    lies where its number stands: the fork of the same number in `switchNumbers` (within NUMBER_NEAR m, by its way
    in), else OSM's one switch node of that `ref` (`nodes`: osm_switches, within NUMBER_NEAR m); only without either
    at its own OSM node of the list (R07, R09: within SPEED_SWITCH_NEAR m, from any way). The list gives all nine a
    node for the readers that take the node itself (src/speedSigns.js, tools/speed_survey.py); here the reviewed
    place with its way in wins, so a fork faced the other way a few metres off stays another switch's (#1568's
    review: with the node first, R02, R05, R06 and R08 matched from the reversed approach too). Before, the seven with
    no node of their own had a plate with their number and no switch signal, speed or registration (a player's note
    fb-20261219-083546 at R03, #733, #380)."""
    import geo
    lists = (truth.get("operation") or {}).get("lists") or []
    entries = next((x["entries"] for x in lists if x.get("id") == "speed-switches"), [])
    F, out = geo.Frame(), []
    for q in entries:
        o, rec = q.get("osm") or {}, {"number": q["number"], "straight": q.get("straight"), "diverging": q.get("diverging")}
        fact = next((f for f in (truth.get("switchNumbers") or {}).get("places", ()) if f["number"] == q["number"]), None)
        refs = [(x, y) for x, y, ref in nodes if plate_number(ref) == q["number"]]
        if fact:
            x, y = F.xy(*fact["at"])
            rec.update(near=NUMBER_NEAR, heading=fact["heading"])
        elif len(refs) == 1:
            (x, y), rec["near"] = refs[0], NUMBER_NEAR
        elif o.get("lat") is not None and o.get("lon") is not None:
            x, y = F.xy(o["lat"], o["lon"])
        else:
            continue
        out.append({**rec, "x": float(x), "y": float(y)})
    return out


def stop_places(net, stops, points, walks, run):
    """Each stop's sign as {edge, m, dir, src, off}: the edge and point of its stop point (city.platforms.json `points`),
    the way the routes that call there pass it (by trips), else the way trams run on the edge, else the way its pole
    stands right of; None without a point."""
    out = []
    votes = defaultdict(Counter)
    for w in walks:
        for sid, _, _ in getattr(w, "route", {}).get("stops", ()):
            votes[sid][w] += w.trips or 1
    for st in stops:
        if st.get("point") is None:
            # (no stop point bound: the place the routes that call there give its timetable point, without a sign)
            best = max(votes[st["id"]].items(), key=lambda q: q[1], default=None)
            if best is None:
                out.append(None)
                continue
            w = best[0]
            e, m, dd = w.place(next(s for sid, s, _ in w.route["stops"] if sid == st["id"]))
            out.append({"edge": e, "m": m, "dir": dd, "src": None, "off": None})
            continue
        p = points[st["point"]]
        e = p["edge"]
        m = net.project(e, *p["on"])
        d = Counter()
        for w, c in votes[st["id"]].items():
            for dd in (1, -1):
                if w.s_of(e, m, dd) is not None:
                    d[dd] += c
        if d:
            dd = d.most_common(1)[0][0]
        elif run[e]:
            dd = run[e]
        elif p.get("at"):
            hx, hy = net.heading(e, m)
            qx, qy = net.at(e, m)
            dd = 1 if hx * (p["at"][1] - qy) - hy * (p["at"][0] - qx) < 0 else -1
        else:
            dd = 1
        out.append({"edge": e, "m": m, "dir": dd, "src": p["src"], "off": p.get("off")})
    return out


def crossing_records(net, points):
    """OSM's crossings on every edge within their reach: [{id, kind, on: [[edge, m], ...]}]."""
    out = []
    for p in points:
        if p["kind"] == "signal":
            continue
        pt = Point(p["x"], p["y"])
        on = []
        for e in sorted(int(i) for i in net.tree.query(pt, predicate="dwithin", distance=p["reach"])):
            if net.lines[e].distance(pt) < p["reach"]:
                on.append([e, r2(net.project(e, p["x"], p["y"]))])
        if on:
            out.append({"id": f"osm:node/{p['id']}", "kind": p["kind"], "on": on})
    return out


def road_records(hits, roads):
    """Where each OSM way crosses an edge (its first segment's hit there, at an angle): [{way, kind, on, half}], `half`
    the metres of track it covers either side (the road's width over the angle's sine)."""
    out = []
    for e in sorted(hits):
        first = {}
        for ri, j, k, m, cos in hits[e]:
            if cos < ALONG and (ri not in first or (j, k) < first[ri][:2]):
                first[ri] = (j, k, m, cos)
        for ri, (_, _, m, cos) in sorted(first.items(), key=lambda q: q[1][2]):
            r = roads[ri]
            kind = "car" if not r.get("f") and r.get("c") else "foot" if r.get("f") else "road"
            out.append({"way": r["way_id"], "kind": kind, "on": [e, r2(m)],
                        "half": r2((r.get("w") or 3) / 2 / max(0.3, math.sqrt(1 - cos * cos)))})
    return out


def direction_speeds(net, run, ways, pts, step=5.0):
    """{edge: {"fwd": runs, "back": runs}} for the edges trams run both ways on (`run` 0) beside an OSM tram way that
    posts a speed per direction (`maxspeed:forward`, `:backward`, else its `maxspeed` that way): every `step` m the
    nearest such way within MATCH m running along the track (tools/osm_speeds.py graph_speeds), its speed the way the
    edge is passed; runs [[from, to, km/h]] in metres along the edge, 0 where none says."""
    import osm_speeds
    tagged = [w for w in ways if "maxspeed:forward" in w.get("tags", {}) or "maxspeed:backward" in w.get("tags", {})]
    if not tagged:
        return {}
    segs = []
    for w in tagged:
        t = w["tags"]
        v = osm_speeds.speed(t)
        fwd = osm_speeds.speed({"maxspeed": t.get("maxspeed:forward")}) or v
        back = osm_speeds.speed({"maxspeed": t.get("maxspeed:backward")}) or v
        q = pts(w["geometry"])
        segs += [(a, b, fwd, back) for a, b in zip(q, q[1:])]
    tree = shapely.STRtree([shapely.LineString([a, b]) for a, b, _, _ in segs])
    near, out = osm_speeds.MATCH, {}
    for e in sorted(set(int(i) for i in tree.query(net.lines, predicate="dwithin", distance=near[0])[0])):
        if run[e]:
            continue
        L = net.length[e]
        runs = {1: [], -1: []}
        for k in range(max(1, math.ceil(L / step - 1e-9)) + 1):
            m = min(L, k * step)
            p = net.at(e, m)
            hx, hy = net.heading(e, m)
            best = None
            for i in tree.query(Point(p), predicate="dwithin", distance=near[0]):
                a, b, fwd, back = segs[int(i)]
                dd, sx, sy = osm_speeds.seg_dist(p, a, b)
                cos = (sx * hx + sy * hy) / (math.hypot(sx, sy) or 1)
                if abs(cos) > near[1] and (best is None or dd < best[0]):
                    best = (dd, fwd if cos > 0 else back, back if cos > 0 else fwd)
            for dd, v in ((1, best[1] if best else 0), (-1, best[2] if best else 0)):
                r = runs[dd]
                if r and r[-1][2] == v:
                    r[-1][1] = r2(m)
                else:
                    if r:
                        r[-1][1] = r2(m)
                    r.append([r2(m), r2(m), v])
        if runs[1] != runs[-1]:
            out[str(e)] = {"fwd": runs[1], "back": runs[-1]}
    return out


# ---------------------------------------------------------------- the build
def load(root=ROOT):
    rd = lambda n: json.load(open(os.path.join(root, "data", n), encoding="utf-8"))  # noqa: E731
    return {"graph": rd("city.graph.json"), "routes": rd("city.routes.json"), "stops": rd("city.stops.json"),
            "platforms": rd("city.platforms.json"), "speeds": rd("city.speeds.json"),
            "speedSwitches": speed_switches(rd("truth.json"), osm_switches()),
            # (the maintainer's word on a platform OSM draws and the survey does not, #1058)
            "stopPlatforms": {f["id"]: f["kind"] for f in rd("truth.json").get("stopPlatforms", {}).get("stops", [])},
            # (the maintainer's heads of an approach, #1234)
            "headPlaces": rd("truth.json").get("tramHeadPlaces", {}).get("facts", []),
            # (the maintainer's answers on how a switch's lamp shows its ways, #1252)
            "switchLamps": rd("truth.json").get("switchLamps", {}).get("places", []),
            # (the site's register of radio-controlled switches matched to their forks, #1252)
            "switchNumbers": rd("truth.json").get("switchNumbers", {}).get("places", [])}


def build(d, ins, srv_areas, flags, log=print, extra=(), net=None):
    """The file's lists from the city's files `d` and the OSM inputs `ins` (inputs()); `extra`: more walks to place on
    (the check's), returned with their results as `extra`."""
    g = d["graph"]
    for k in ("routes", "stops", "platforms", "speeds"):
        if d[k]["graph"] != g["build"]:
            raise SystemExit(f"data/city.{k}.json is of graph {d[k]['graph']}, the graph is {g['build']}: rebuild it first")
    t0 = time.time()
    net = net or Net(g)
    run = d["speeds"]["dir"]
    walks = route_walks(net, d["routes"]["routes"])
    n_routes = len(walks)
    walks += chain_walks(net, g, run, walks)
    extra = [Walk(net, p, 0, name) for name, p in extra]
    log(f"walks: {n_routes} routes, {len(walks) - n_routes} chains of the edges no route takes ({time.time() - t0:.0f} s)")
    hits = edge_hits(net, ins["roads"])
    log(f"roads over the track: {len(ins['roads'])}, {sum(len(v) for v in hits.values())} crossings of an edge "
        f"({time.time() - t0:.0f} s)")
    stops, plats, points = d["stops"]["stops"], d["platforms"]["platforms"], d["platforms"]["points"]
    places = stop_places(net, stops, points, walks[:n_routes], run)
    tree = shapely.STRtree(shapely.points([(p["x"], p["y"]) for p in ins["points"]])) if ins["points"] else None
    srv = survey(srv_areas, [net.at(p["edge"], p["m"]) for p in places if p])
    found, stop_found, extra_out, sw_found, cleared, gone_found = {}, {}, [], {}, [], []
    passes, sp = passes_of(g), d.get("speedSwitches") or []
    # (the maintainer's answers on the switches' lamps, which the signals before them follow, #1252)
    lamps, said_lamps = {"facts": lamp_facts(d.get("switchLamps") or ()), "passes": passes}, Counter()
    import geo
    apps = approach_heads(d.get("headPlaces") or (), net, geo.Frame().xy, run, passes)
    walk_time, signal_time = 0.0, 0.0
    for wi, w in enumerate(walks + extra):
        gone = []
        start = time.perf_counter()
        placed, st, targets, C, raw, cross = place_walk(w, hits, ins, tree, stops, places, plats, flags, apps, passes, net,
                                                        cleared, gone, d.get("poles"))
        split = time.perf_counter()
        walk_time += split - start
        recs, more = [], signal_ways(w, net, placed, run, lamps, said_lamps)
        for i, sd in enumerate(placed):
            key, rec = signal_record(w, sd, st, more[i])
            if w.gives(key[0], key[1]):
                recs.append((key, rec))
        signal_time += time.perf_counter() - split
        if wi >= len(walks):
            extra_out.append({"walk": w, "signals": placed, "records": recs, "stops": st, "targets": targets, "C": C,
                              "raw": raw, "cross": cross})
            continue
        found[wi] = recs
        gone_found += answered_signals(w, gone, st)
        sw_found[wi] = (targets, placed)
        for s, t in zip(st, targets):
            pe = places[s["k"]]
            if not w.gives(pe["edge"], pe["dir"]):
                continue
            if s["id"] not in stop_found or w.trips > stop_found[s["id"]][0]:
                stop_found[s["id"]] = (w.trips, wi, s, t)
    log(f"placed along the walks ({time.time() - t0:.0f} s), of which positioning took {walk_time:.1f} s "
        f"and signal decisions {signal_time:.1f} s")
    log("signals before a switch the maintainer answered how its lamp shows (per walk): "
        + (", ".join(f"{v} {k}" for k, v in sorted(said_lamps.items())) or "none"))
    mv = sorted(m for t, m in cleared if t and isinstance(m, float))
    log(f"stop lines moved back clear of the tracks they cross or join (clear_signals): {len(mv)} on the routes' walks "
        f"(median {mv[len(mv) // 2] if mv else 0} m, over 10 m {sum(m > 10 for m in mv)}, most {mv[-1] if mv else 0} m), "
        f"none clear within {CLEAR_BACK:.0f} m on {sum(1 for t, m in cleared if t and m is None)}, held by the stop line "
        f"before on {sum(1 for t, m in cleared if t and m == 'held')}")
    signals, n = merge_signals(walks, found, net)
    n_app = mark_approaches(signals, apps, net)
    moved = [v for a in apps for v in a["moved"] if v > 0]
    log(f"the maintainer's heads of an approach: {len(apps)} answers, {sum(len(a['heads']) for a in apps)} heads placed, "
        f"{n_app} signals of them, {sum(1 for r in signals if r.get('shownBy'))} drawn by another; stop lines moved back "
        f"clear of other tracks on {len(moved)} walks (median {sorted(moved)[len(moved) // 2] if moved else 0} m, most "
        f"{max(moved, default=0)} m), none clear within {CLEAR_BACK:.0f} m on {sum(a['stuck'] for a in apps)}: "
        + (", ".join(f"{a['id']} {a['stuck']}" for a in apps if a["stuck"]) or "-"))
    signals, n1 = one_head(signals, g, net, lamps, trunk_uses(walks))
    log(f"one head an approach: {dict(n1)}")
    log(f"OSM signals the answers drop, kept as dropped records for the line's signals there (answered_signals): "
        f"{add_answered(signals, gone_found)} of {len(gone_found)} on the walks")
    out_stops, T, n_behind = [], track_paths.Tracks(g, run), 0
    n_given = 0
    for sid, (_, wi, s, t) in sorted(stop_found.items()):
        w, pe = walks[wi], places[s["k"]]
        if t < BEHIND:
            # (the walk begins at the stop: its platform and the street beside it lie behind the walk's start)
            got = stop_behind(net, T, w, s, t, pe, stops, places, plats, flags)
            if got:
                w, s, t = got
                n_behind += 1
        bound = stops[s["k"]].get("platform")
        P = platform_of(s, bound)
        said, vienna = (d.get("stopPlatforms") or {}).get(sid), vienna_of(w, srv, t, P)
        # (a platform the maintainer gave, data/truth.json cityPlatforms, #967, of `type` "platform" is no Vienna-type
        # stop whatever carriageway the survey has beside it: Lihovar C and D on the bridge's approach read as ones,
        # their kerbs 4.9 and 5.3 m out in a survey of the ground under the bridge. A "street" one says only that the
        # stop has no platform strip of its own (maintainer, PR #1301: "sidewalk level"), so its kind stays the
        # survey's: Líbeznická and Pražské Jezulátko board from the sidewalk 1.4 m right of the track)
        given = plats[bound].get("type") if bound is not None and plats[bound].get("given") else None
        # (and where the maintainer's facts say a platform stands, whatever the survey has: Trojská's, rebuilt since, #894)
        if no_lane(given, said) and vienna is not None:
            vienna, n_given = None, n_given + 1
        if said == "street" and vienna is None and stop_platform.own(P, t):
            vienna = stop_platform.kerb(w.R, srv, P["s0"], P["s1"])
        out_stops.append(stop_record(w, s, t, vienna, pe))
        out_stops[-1].update(stop_things(w, srv, s, t, out_stops[-1], P, plats[bound] if bound is not None else {},
                                         d.get("shelters") or (), said))
    log(f"stops whose walk begins at them, measured on the track continued behind: {n_behind}")
    log("stop lines along a platform moved past its stop sign (past_signs): "
        + (", ".join(f"{k} at {sid} {m} m" for k, sid, m in past_signs(signals, out_stops, net)) or "none"))
    log(f"tram heads drawn in one place, drawn once (one_place): {one_place(signals, net)}")
    log(f"the maintainer's platforms of type platform that read as Vienna-type and are none: {n_given}")
    # (the switches once the stops are known: a contact keeps clear of every stop point a walk passes, its own or not)
    points = stop_points_by_edge(out_stops)
    # (and of the signals as they stand once merged, read along the walk as its route reads them (src/cityLists.js): one
    # head an approach moves a junction's heads on a switch's legs to one before its fork, #1234, which a walk's own
    # placed did not know: line 17's contacts 7 m from the page's at s 9081 and 10086)
    for wi, (targets, placed) in sw_found.items():
        w = walks[wi]
        sw_found[wi] = walk_switches(w, net, passes, targets + passed_points(w, points), heads_on(w, signals), sp)
    for x in extra_out:
        x["switches"] = walk_switches(x["walk"], net, passes, x["targets"] + passed_points(x["walk"], points), heads_on(x["walk"], signals), sp)
    switches, n_sw = merge_switches(walks, sw_found, net)
    rules = Counter(s["rule"] for s in signals)
    log(f"signals: {len(signals)} {dict(rules)}; {n['with ways']} decided per way out ({n['legs whose walks differ']} legs whose "
        f"walks still differ, {n["walks read as the most trips'"]} walks that differ with no leg of their own); stops: {len(out_stops)} of {len(stops)}, {sum(1 for s in out_stops if s['sign'] is None)} "
        f"without a sign, {sum(1 for s in out_stops if s['vienna'] is not None)} Vienna-type ({time.time() - t0:.0f} s)")
    log(f"switches: {n_sw['switches']} facing switches and the way each is faced, {n_sw['speed switches']} speed switches; "
        f"{n_sw['with ways']} decided per way in ({n_sw['legs whose walks differ']} legs whose walks still differ, "
        f"{n_sw["walks read as the most trips'"]} walks that differ with no leg of their own) ({time.time() - t0:.0f} s)")
    return {"signals": signals, "stops": out_stops, "switches": switches, "crossings": crossing_records(net, ins["points"]),
            "roads": road_records(hits, ins["roads"]), "net": net, "walks": walks, "extra": extra_out, "hits": hits, "found": found,
            "again": lambda w, ins2: place_walk(w, hits, ins2, tree, stops, places, plats, flags, apps, passes, net,
                                                       poles=d.get("poles"))}


IN_AIR = 2   # a support's third value: the end of a rope in a junction's web that is a knot or lies at a wire (#1234)


def overhead(feats):
    """(supports, shelters, the supports' count per source) from the feature layer's file: the module's text."""
    import features
    supports, shelters, by = [], [], Counter()
    for o in features.records([gr for gr in (feats or {}).get("groups", []) if gr["kind"] in ("catenary_pole", "wall_rosette", "shelter", "catenary_rope")]):
        if o["kind"] == "catenary_rope":
            # (a rope of a junction's web, tools/overhead_webs.py: a span over each wire it holds, its ends the two anchors)
            x0, y0, x1, y1 = o["line"]
            length = math.dist((x0, y0), (x1, y1))
            for x, y, way, at, tied in ((x0, y0, 1, 0.0, o["tied"][0]), (x1, y1, -1, length, o["tied"][1])) if o["holds"] else ():
                supports.append([r2(x), r2(y), {"pole": 0, "wall": 1}.get(tied, IN_AIR), [[e, r2(m), sd * way, r2(abs(d - at))] for e, m, d, sd in o["holds"]]])
            by[o["source"]] += bool(o["holds"])
            continue
        if o["kind"] == "shelter":
            if o.get("length", 0) >= 1 and o.get("width", 0) > 1:
                shelters.append([r2(o["x"]), r2(o["y"])])
            continue
        if o.get("edge") is None:
            continue
        spans = [[o["edge"], r2(o["span"]), o["side"], r2(o["lat"])], *([e, r2(m), sd, r2(lt)] for e, m, sd, lt in o.get("also") or [])]
        supports.append([r2(o["x"]), r2(o["y"]), int(o["kind"] == "wall_rosette"), spans])
        by[o["source"]] += 1
    return supports, shelters, by


def write(res, g, dst=OUT, speeds=None, feats=None, log=print, lamps=(), buildings=None, switch_nodes=None, numbers=()):
    """`buildings`: what the lamps keep out of (lamp_buildings; None: read here); `switch_nodes`: OSM's switch nodes
    (osm_switches; None: read here)."""
    supports, shelters, by = overhead(feats)
    # (the edges the timetable's routes run on, as the page's src/freeRide.js depotEdges reads them: the lamps of close
    # switches side by side there only, lamps_beside)
    routed = {pc[0] for w in res.get("walks") or [] if getattr(w, "route", None) for pc in w.pieces} or None
    if res.get("switches") and res.get("net"):
        nn = number_switches(res["switches"], res["net"], osm_switches() if switch_nodes is None else switch_nodes,
                             facts=numbers)
        log("switch numbers (OSM's ref at the fork, a plate under the lamp): " + ", ".join(f"{v} {k}" for k, v in nn.items()))
        if buildings is None:
            xy = [res["net"].at(r["at"][0], r["at"][1]) for r in res["switches"]]
            buildings = lamp_buildings(xy)
        n = hang_lamps(res["switches"], res["net"], g, supports, lamps, buildings, log, routed)
        log(f"switch lamps: {n['pole']} on a pole, {n['wall']} on a wall, {n['wire']} from the wire beside the track "
            f"({n['left']} left for lack of room on the right, {n['paired']} paired); none at {n['hall']} in a hall and "
            f"{n['none']} with no place beside the track; {n['answered']} shown as the maintainer answered "
            f"(data/truth.json switchLamps), {n['sides ahead']} left and right by where their ways lead {LAMP_AHEAD_LOOK:.0f} m on; "
            f"close switches' lamps side by side: {n['beside']} ({n['beside: right and left']} right and left, "
            f"{n['beside: right and left, on the right']} both right, L nearer the track, {n['beside: one side']} on one side), "
            f"{n['beside: no room']} hiding one another with no free place beside, "
            f"{n['beside: off the routes']} off the timetable's track left as they are")
    out = {"format": FORMAT, "graph": g["build"], "signals": res["signals"], "stops": res["stops"],
           "switches": res.get("switches", []), "crossings": res["crossings"], "roads": res["roads"], "speeds": speeds or {},
           "supports": supports, "shelters": shelters}
    out["provenance"] = sources.stamp("city_placement.py", {
        "supports": sources.entry("furniture", [by.get(k, 0) for k in sources.LAYERS["furniture"]], "supports"),
        "signals": sources.entry("signals", [len(res["signals"]), 0], "junctions"),
        "stops": sources.entry("signs", [sum(1 for s in res["stops"] if s.get("signSrc") == k) for k in ("truth", "dtmpoints", "osm")]
                               + [sum(1 for s in res["stops"] if s["sign"] is None)], "stops"),
        "crossings": sources.single("signals", "osm", len(res["crossings"]))})
    out["attribution"] = sources.attribution(out["provenance"])
    with replacing(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="the five lines against their line files; writes reports/ only")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    d = load()
    net = Net(d["graph"])
    ins = osm_inputs(net, levels=grade_separated(json.load(open(os.path.join(ROOT, "data", "city.structures.json"),
                                                                  encoding="utf-8"))))
    print(f"OSM: {len(ins['points'])} points near the track, {len(ins['tram'])} tram crossings, {len(ins['roads'])} roads "
          f"({time.time() - t0:.0f} s)")
    areas = json.load(open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8"))["areas"]
    flags = request_stops(os.path.join(ROOT, "data", "tram.gtfs.zip"))
    # (the overhead line's supports, the surveyed shelters and signals, the feature layer's: tools/features.py --city
    # before this; a rule's shelter gives way to a surveyed one, #1058)
    fp = os.path.join(ROOT, "data", "city.features.json")
    feats = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else None
    if feats and feats.get("graph") != d["graph"]["build"]:
        raise SystemExit(f"data/city.features.json is of graph {feats.get('graph')}, the graph is {d['graph']['build']}: tools/features.py --city first")
    d["poles"] = signal_points(feats, net)
    if a.check:
        import city_placement_check
        city_placement_check.run(d, ins, areas, flags)
        return
    d["shelters"] = overhead(feats)[1]
    res = build(d, ins, areas, flags, net=net)
    speeds = direction_speeds(net, d["speeds"]["dir"], ins["tram_ways"], ins["pts"])
    out = write(res, d["graph"], a.out, speeds, feats, lamps=d["switchLamps"], numbers=d["switchNumbers"])
    print("stops: " + ", ".join(f"{v} {k}" for k, v in stop_platform.counts(out["stops"]).items()))
    print(f"wrote {os.path.relpath(a.out, ROOT)}: {len(out['signals'])} signals, {len(out['stops'])} stops, "
          f"{len(out['switches'])} facing switches, "
          f"{len(out['crossings'])} crossings, {len(out['roads'])} roads over the track, {len(out['supports'])} supports of the "
          f"overhead line, {len(out['shelters'])} surveyed shelters, {len(speeds)} edges with a "
          f"speed per direction (of {sum(1 for w in ins['tram_ways'] if any(k in w['tags'] for k in ('maxspeed:forward', 'maxspeed:backward')))} "
          f"OSM tram ways posting one) ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
