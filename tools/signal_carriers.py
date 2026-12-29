# SPDX-License-Identifier: AGPL-3.0-or-later
"""What carries each signal head (#1035): a post, an arm mast, a shared traction mast or a house front. tools/city_heads.py
calls `assign` last and writes each head's `carrier` into data/city.heads.json; its `pole` stays as it was.

    python -P -E tools/signal_carriers.py                    # the counts and the check on data/city.heads.json
    python -P -E tools/signal_carriers.py --heads FILE        # on another build's file
    python -P -E tools/signal_carriers.py --assign [--out FILE]  # the carriers made again from data/ alone (a rule's try)
    python -P -E tools/signal_carriers.py --review           # the heads with no carrier, the survey's signals near each
    python -P -E tools/signal_carriers.py --draw OUT.jpg ID [ID ...] [--half M]   # heads on the orthophoto, to scale

The check fails (exit 1) on a pole in a roadway or on a track that neither a source nor a mark for review accounts for;
tools/test_signal_carriers.py runs it on the data that is there.

**A carrier** (`carrier`): `kind` post, arm (a mast of its own with an arm), mast (a mast of the overhead line), front (a
house's front) or none (marked for review); `rule` what chose it; `src` where its pole comes from (survey, fact, rule);
`pole` [x, y] where that is not the head's own `pole`; where the head hangs off its pole `hang` [x, y], `reach` m and
`dir`, the way the arm runs; `doubt` 1 on a car's pole of the rule's where the survey has a signal within DOUBT m but none
there (on the photo 5 of 15 such are real, of the others 5 of 6, 2026-12-28): a plain post on its kerb, no arm, until a
photo settles it (the maintainer, 2026-12-28), but for a head they hung themselves; `h` m from the ground to the head's lower
edge; `face`, the way its light goes. Both ways are degrees clockwise from north, as the features' headings.

**Where a pole may stand** (`Ground.blocked`): not within TRACK_CLEAR m of a track's centreline and not on the survey's
road, parking, cycle or railway area (the highest level's at the place; a small hole in a road's area is an island),
nor, where the survey has no area within SURVEYED m, within the lanes of a road's line. The tram's own bed carries a new
pole where it is open (ballast, grass: data/city.styles.json); a paved one is driven on. **The survey's own signal points
count as standing** wherever they are off the tracks: of 16 in a "road" looked at on the orthophoto of April 2026, 15
stand on a refuge or an island the survey's areas do not show, one is gone (2026-12-27).

**The rule**, in this order (`rule`):
1. `stands`: the pole may stand where it is: a post there. `refuge`: the same for a survey's point inside a road's area.
   `front`: a survey's point on a building. Within MAST_SAME m of a mast of the overhead line it is that mast.
2. A head the maintainer placed over a road or on a track stays there and hangs from the nearest survey's signal pole
   within FACT_REACH m, else from a kerb (FACT_KERB m) or a mast as below (`signalPole`, `kerb`, `tractionMast`); with
   none, `placed`: a post where they put it.
3. A rule's pole that may not stand there, for a tram or a car (`square`): `signalPole`, the survey's signal pole on the
   right beside the way, a car's up to CAR_FAR m out or within SNAP m of its kerb below. The arm runs square to the way:
   on the orthophoto they do, from poles 5-9 m from the rule's spot (16 tram heads looked at; of 13 more drawn at random
   and readable 10 lie on a real pole and arm, 2026-12-27). `kerb`: with none, a pole KERB_CLEAR m behind the first kerb
   square to the way, the right side first; a car's left kerb on a one-way street only (on a two-way one it is the
   oncoming cars'), its right one also where the survey has no area behind it. An arm never crosses another track (the
   contact wire) and reaches ARM_MAX m at most. A head within ARM_MIN m of its pole stands on it, and so does a car's
   within ARM_MIN m of a kerb and one on a one-way street of one lane (8 of 12 on the photo have no arm), but for a pole
   past FACT_REACH m: there the street has more lanes beside its line. `tractionMast`: with no kerb, the nearest mast in
   reach; and where a new pole would stand within MAST_SHARE m of a mast, that mast instead.
4. A walkers' head never hangs: its pole goes on along the crossing to the first place it may stand (`kerb`), else to a
   survey's signal pole or a mast near by, else on over the next tracks and lanes (`farSide`: no refuge between).
5. `review`: nothing in reach. The head keeps its place and is counted. Many have their stop line too far on, in the
   junction's mouth: `--review` lists the survey's signals no head of the kind stands on, on the right of the way, up to
   LINE_BACK m before the line, with the heads of other kinds that stand there.

Where a head hangs: a tram's HEAD_OUT m right of its track; a car's over the middle of a one-way street's lanes, else
CAR_REACH m in from its pole, never left of its first lane's middle (the maintainer's 21 heads on arms: a median 5.7 m
from the pole on one-way streets, 0.3 m right of the line; 3.1 m on the others). Heads on one arm hang HEAD_GAP m apart.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import street_heads as sh  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACK_CLEAR = 1.6     # m from a track's centreline to a pole at least (#1035: the tram's half width is 1.25)
KERB_CLEAR = 0.9      # m behind the kerb a pole of the rule's stands (the survey's 2,629 at a road: a median 0.96)
ARM_MAX = 6.0         # m an arm reaches (docs/research/signal-heads.md: 1 to 6 m)
ARM_MIN = 1.5         # m: a head nearer its pole than this stands on it
FACT_REACH = 8.0      # m from a head the maintainer placed to its pole (street_heads.ARM)
FACT_KERB = 7.5       # m: and to a kerb with no pole known there (theirs hung up to 7.3 m out; past it the head stands on a
#                       refuge the survey lacks: Lihovar, the one of 7 on the orthophoto)
HEAD_OUT = 3.4        # m right of the track a tram's head hangs (city_heads.HEAD_OUT)
CAR_REACH = 3.5       # m of a car head's arm on a two-way street (TSK's standard arm)
AHEAD = {"tram": (1.0, 12.0), "car": (1.0, 10.0)}    # m past its stop line a head's pole is looked for
BACK = -2.0           # m: and with none there back to this side of the line (a line set in the junction's mouth: its
#                       pole on the island's nose before it; the front stands 3 m before the line)
MAST_SAME = 0.6       # m: a signal's point and a mast's this near are one mast
CAR_FAR = 10.5        # m from its street's line a car's pole of the survey is looked for (a line in the tram's track: the kerb
#                       is 8 to 10 m out); one of the rule's to FACT_REACH only (past it 2 of 8 were there on the photo)
DOUBT = 40.0          # m: the survey has a signal this near a car's pole of the rule's, so it has the junction, and none there
GAP_OUT = 2.5         # m past where the kerb was expected a verge the survey has no area of is taken for one (further: a house)
SNAP = 4.0            # m: a survey's signal this near where the rule would make a car's pole is its pole
OWN_LANE = 1.6        # m right of a two-way street's line a car head hangs at least: over the middle of its own first lane
HEAD_GAP = 0.7        # m between two heads on one arm (a tram's board is 0.45 m wide)
MAST_SHARE = 1.5      # m: a new pole this near a mast or another head's pole is that one (city_heads.SHARE)
WALK_ON = 5.0         # m past the crossing's end a walkers' pole may move along it
WALK_OVER = 16.0      # m: and with no place there, on to the far side (tracks and lanes crossed at once)
WALK_SIDE = 2.5       # m beside the crossing's line a survey's signal pole of the far side stands
STRIP = 0.5           # m: a strip narrower than this carries no pole of the rule's
WALK_NEAR = 4.0       # m to a survey's signal pole or a mast for one with nowhere to stand
LINE_BACK = 30.0      # m before a stop line set too far on its real signal is looked for (`--review`)
STEP = 0.25           # m
ISLE = 400.0          # m2: a hole this small in a road's area is an island the survey left without its area
SURVEYED = 5.0        # m: the survey's areas this near a place speak for it, not OSM's lanes
LOW = {"tram": 2.86, "car": 2.44, "walk": 2.30}    # m, a head's lower edge on a post (signal-heads.md)
HIGH = 5.2            # m, on an arm over a carriageway (the same)
EYE = (2.39, 1.2, 3.0)    # m: the driver's eye over the rail, behind the front (src/cabframe.js), the front from the line
ROADWAY = {"road", "parking", "cycle", "rail"}
STAND = {"hole", "tram", "island", "median", "sidewalk", "platform", "paved", "green"}
OPEN_BED = {"ballast", "grass"}    # (city.styles.json's: no wheels on them; setts, panels and embedded rails are paved)
SIGNALS, WALL_SIGNAL, MASTS = ("signal", "light_signal"), "signal_on_building", ("catenary_pole",)
KINDS = ("post", "arm", "mast", "front", "none")


def compass(dx, dy):
    """The way (dx, dy) in degrees clockwise from north."""
    return round(math.degrees(math.atan2(dx, dy))) % 360


def r2(p):
    return [round(float(p[0]), 2), round(float(p[1]), 2)]


class Points:
    """Points [(x, y)] looked up by distance."""

    def __init__(self, xy):
        self.xy = [tuple(map(float, p[:2])) for p in xy]
        self.tree = shapely.STRtree(shapely.points(np.asarray(self.xy, float).reshape(-1, 2))) if self.xy else None

    def near(self, p, reach):
        """The points within `reach` m of p, the nearest first."""
        if self.tree is None:
            return []
        got = [self.xy[i] for i in self.tree.query(shapely.Point(p[:2]), predicate="dwithin", distance=reach).tolist()]
        return sorted(got, key=lambda q: (math.dist(p[:2], q), q))


class Ground:
    """What lies where: the survey's areas [(class, level, polygon)], the tracks' centrelines, the roads' [(line,
    m to the lanes' edge on its right, on its left)] and `open_bed`(track, m along it), whether its bed is ballast or
    grass there."""

    def __init__(self, areas, tracks, roads=(), open_bed=None):
        self.areas, self.tracks, self.roads = list(areas), list(tracks), list(roads)
        self.open_bed = open_bed or (lambda i, m: True)    # (whether track i's bed is open at m along it)
        for c, lv, p in areas:
            for q in getattr(p, "geoms", [p]) if c in ROADWAY else ():
                for r in q.interiors if q.geom_type == "Polygon" else ():
                    if (isle := shapely.Polygon(r)).area <= ISLE:
                        self.areas.append(("hole", lv, isle))
        tree = lambda g: shapely.STRtree(g) if g else None  # noqa: E731
        self.at, self.tt = tree([a[2] for a in self.areas]), tree(self.tracks)
        self.rt = tree([r[0] for r in self.roads])
        self.widest = max((max(r[1:]) for r in self.roads), default=0.0)
        self.known = {}

    def track(self, p):
        """m from p to the nearest track's centreline."""
        if self.tt is None:
            return math.inf
        q = shapely.Point(p[:2])
        return self.tracks[self.tt.nearest(q)].distance(q)

    def surface(self, p):
        """The survey's classes at p on its highest level there (level 0 and up); an empty set outside its areas."""
        if self.at is None:
            return set()
        got = [self.areas[i] for i in self.at.query(shapely.Point(p[:2]), predicate="intersects").tolist()]
        top = max((lv for _, lv, _ in got), default=0)
        cs = {c for c, lv, _ in got if lv == top}
        return cs if cs == {"hole"} else cs - {"hole"}    # (what lies in the hole says what it is)

    def surveyed(self, p):
        return self.at is not None and len(self.at.query(shapely.Point(p[:2]), predicate="dwithin", distance=SURVEYED)) > 0

    def in_lanes(self, p):
        """Whether p lies within the lanes of a road's line."""
        if self.rt is None:
            return False
        q = shapely.Point(p[:2])
        for i in self.rt.query(q, predicate="dwithin", distance=self.widest).tolist():
            line, right, left = self.roads[i]
            d = line.distance(q)
            if d >= max(right, left):
                continue
            s = line.project(q)
            a, b = line.interpolate(max(0.0, s - 0.5)), line.interpolate(min(line.length, s + 0.5))
            on_right = (p[0] - a.x) * (b.y - a.y) - (p[1] - a.y) * (b.x - a.x) > 0
            if d < (right if on_right else left):
                return True
        return False

    def blocked(self, p):
        """Why no pole stands at p: "track", "road", or None. A standing area beside a road's wins over it (they meet at
        the kerb, and an island lies in its road)."""
        k = (round(p[0], 2), round(p[1], 2))
        if k not in self.known:
            if self.track(k) < TRACK_CLEAR:
                self.known[k] = "track"
            else:
                cs = self.surface(k)
                road = not cs & STAND and (bool(cs & ROADWAY) or (not cs and self.in_lanes(k) and not self.surveyed(k)))
                self.known[k] = "road" if road else None
        return self.known[k]

    def free(self, p, bed=True, gap=False):
        """Whether a new pole may stand at p: not blocked, and in the survey's reach on a standing area of it (a house has
        none, stairs are none); `bed`: the tram's own too, where it is open (a paved one is driven on); `gap`: also where
        the survey has no area (verges it left out)."""
        if self.blocked(p) is not None:
            return False
        cs = self.surface(p)
        return bool(cs & (STAND - {"tram"})) or (bed and "tram" in cs and self.on_open(p)) or not cs and (gap or not self.surveyed(p))

    def on_open(self, p):
        """Whether the bed of the track nearest p is open there."""
        if self.tt is None:
            return True
        q = shapely.Point(p[:2])
        i = int(self.tt.nearest(q))
        return self.open_bed(i, self.tracks[i].project(q))

    def beside(self, x, y, nx, ny, start, reach, over=False, bed=True, gap=False):
        """m out from (x, y) along (nx, ny) to where a pole stands behind the first kerb from `start` on, or None
        beyond `reach` m or past another track (`over`: on past it). A strip narrower than twice KERB_CLEAR takes it in
        its middle, one under STRIP m none."""
        at = lambda d: (x + nx * d, y + ny * d)  # noqa: E731
        d, first = start, None
        while d <= reach + 2 * KERB_CLEAR:
            if not over and self.track(at(d)) < TRACK_CLEAR / 2 and d > start:
                break
            if self.free(at(d), bed, gap):
                first = d if first is None else first
                if d - first >= 2 * KERB_CLEAR:
                    break
            elif first is not None:
                if d - first > STRIP:
                    break
                first = None
            d += STEP
        if first is None:
            return None
        out = first + min(KERB_CLEAR, max(0.0, d - STEP - first) / 2 if d - first < 2 * KERB_CLEAR else KERB_CLEAR)
        return out if out <= reach and self.free(at(out), bed, gap) else None

    def crosses(self, a, b):
        """Whether an arm from a to b passes over a track's centreline."""
        if self.tt is None or a == b:
            return False
        return len(self.tt.query(shapely.LineString([a, b]), predicate="intersects")) > 0


class Carriers:
    def __init__(self, ground, signals=(), walls=(), masts=(), facts=()):
        self.g = ground
        self.signals = Points([p for p in signals if ground.track(p) >= TRACK_CLEAR])
        self.walls = Points(walls)
        # (masts: [(x, y, whether a source has it)]; a rule's own only where a pole may stand)
        self.masts = Points([p for p in masts if (ground.track(p) >= TRACK_CLEAR if p[2] else ground.blocked(p) is None)])
        self.ruled = {p[:2] for p in masts if not p[2]}    # (the masts no source has: the placement's rule put them)
        self.hung = []    # (where heads hang so far)
        self.made = {}    # (the poles the rule made: a cell of MAST_SHARE m: [(x, y)])
        for p in facts:    # (a pole the maintainer placed serves the heads round it too)
            if ground.blocked(p) is None:
                self._keep(p)

    def _keep(self, p):
        self.made.setdefault((math.floor(p[0] / MAST_SHARE), math.floor(p[1] / MAST_SHARE)), []).append(tuple(p))

    def _shared(self, p):
        """(pole, whether it is a mast) for a new pole wanted at p: a mast or a pole made before within MAST_SHARE m."""
        for q in self.masts.near(p, MAST_SHARE):
            return q, True
        i, j = math.floor(p[0] / MAST_SHARE), math.floor(p[1] / MAST_SHARE)
        near = [q for a in (-1, 0, 1) for b in (-1, 0, 1) for q in self.made.get((i + a, j + b), ())
                if math.dist(p, q) <= MAST_SHARE]
        return (min(near, key=lambda q: (math.dist(p, q), q)), False) if near else (tuple(p), None)

    def _mast(self, q):
        """Where mast q comes from."""
        return "rule" if tuple(q) in self.ruled else "survey"

    def _new(self, rule, want, hang=None):
        """The carrier of a head for which the rule wants a pole at `want`: a mast or a pole made before near by, else a
        new one; None where the arm from a shared pole would pass over a track."""
        pole, mast = self._shared(want)
        if hang and self.g.crosses(pole, hang):
            return None
        if mast is None:
            self._keep(pole)
        return self._on("tractionMast", self._mast(pole), pole, hang, True) if mast else self._on(rule, "rule", pole, hang)

    def _on(self, rule, src, pole, hang=None, mast=False):
        """The carrier of a head on `pole`, hung at `hang` where that is ARM_MIN m from it or more; where another head
        hangs already, HEAD_GAP m nearer the pole."""
        while hang and any(math.dist(hang, q) < HEAD_GAP - 0.05 for q in self.hung):
            far = math.dist(pole, hang)
            if far < HEAD_GAP:
                break
            hang = tuple(h + (p - h) * HEAD_GAP / far for p, h in zip(pole, hang))
        reach = math.dist(pole, hang) if hang else 0.0
        c = {"kind": "mast" if mast else "arm" if reach >= ARM_MIN else "post", "rule": rule, "src": src, "pole": r2(pole)}
        if reach >= ARM_MIN:
            self.hung.append(tuple(hang))
            c.update(hang=r2(hang), reach=round(reach, 2), dir=compass(hang[0] - pole[0], hang[1] - pole[1]))
        return c

    def standing(self, h):
        """The carrier of a head whose pole may stand where it is, or None."""
        p, src = tuple(h["pole"]), h["poleSrc"]
        src = src if src in ("survey", "fact") else "rule"
        if h.get("poleKind") == WALL_SIGNAL and src == "survey" or src != "rule" and self.walls.near(p, 0.1):
            return {**self._on("front", "survey", p), "kind": "front"}
        why = self.g.blocked(p)
        surveyed = src != "rule" and bool(self.signals.near(p, 1.0 if src == "fact" else 0.1))
        if why == "track" or why and not surveyed:
            return None
        mast = self.masts.near(p, MAST_SAME)
        return self._on("refuge" if why else "stands", src, p, mast=bool(mast))

    def square(self, x, y, hx, hy, ahead, out, window, reach=None, near=None, sides=(1, -1), arm=True):
        """The carrier of a head beside the way (x, y, hx, hy) `ahead` m on, its arm square to the way. It hangs `out`
        m to the right, or where `reach` is given that far in from its pole. `near` m to the right (a car's): where the
        rule had its pole, the kerb nearest that is taken, and within ARM_MIN m of it the head stands on its post. `sides`:
        whose kerbs are tried, right 1, left -1. Without `arm` (one lane) the head stands on its
        post, but for one past FACT_REACH m, where the street has more lanes beside its line."""
        nx, ny = hy, -hx
        def at(a, d, s=1): return (x + hx * a + s * nx * d, y + hy * a + s * ny * d)
        def hung(a, d, s=1):    # (where the head of a pole d m out hangs)
            to = max(out, d - (min(ARM_MAX, reach) if reach else ARM_MAX)) if d > out and (arm or d > FACT_REACH) else d
            hang = at(a, to, s)
            ok = (not self.g.crosses(at(a, d, s), hang) and self.g.track(hang) >= TRACK_CLEAR - 0.05
                  and (a >= window[0] or a + EYE[1] + EYE[2] >= to))    # (seen under 45 degrees aside while waiting)
            return hang if ok else None
        start, far = TRACK_CLEAR if near is None else 1.0, out + FACT_REACH if near is None else FACT_REACH
        wide = far if near is None else CAR_FAR    # (how far the survey's poles are looked for)
        for lo, hi in (window, (BACK, window[0])):
            best = None
            for q in self.signals.near(at(ahead, out), wide + window[1]):
                a, d = (q[0] - x) * hx + (q[1] - y) * hy, (q[0] - x) * nx + (q[1] - y) * ny
                if lo <= a <= hi and start <= d <= wide and hung(a, d):
                    cost = abs(a - ahead) + 0.5 * max(0.0, d - out)
                    if best is None or (cost, q) < best[:2]:
                        best = (cost, q, hung(a, d))
            if best:
                return self._on("signalPole", "survey", best[1], best[2], bool(self.masts.near(best[1], MAST_SAME)))
        # (the right side first, at the head's own place and then along; a car's right kerb with no area behind it, too)
        for s, gap in [(q, g) for q in sides for g in ((False, True) if q > 0 and near is not None else (False,))]:
            for off in (0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, -4.0, -5.0, -6.0, -7.0, -8.0, 4.0, 5.0):
                a = ahead + off
                if not BACK <= a <= max(window[1], ahead):
                    continue
                ds = [self.g.beside(*at(a, 0), s * nx, s * ny, start, min(far, near + GAP_OUT) if gap else far, bed=near is None,
                                    gap=gap)]
                if near is not None and s > 0:
                    ds.append(self.g.beside(*at(a, 0), nx, ny, near, near + GAP_OUT if gap else max(far, near + ARM_MIN), bed=False,
                                            gap=gap))
                    d = min((d for d in ds if d is not None), key=lambda d: abs(d - near), default=None)
                    if d is not None and (c := self._snap(at(a, d), x, y, hx, hy, 1, hung)):
                        return c
                    if d is not None and abs(d - near) <= ARM_MIN:
                        return self._new("kerb", at(a, d))
                else:
                    d = ds[0]
                if d is None or not hung(a, d, s):
                    continue
                c = near is not None and self._snap(at(a, d, s), x, y, hx, hy, s, hung)
                c = c or self._new("kerb", at(a, d, s), hung(a, d, s))
                if c:
                    return c
        for q in self.masts.near(at(ahead, out), ARM_MAX):
            a, d = (q[0] - x) * hx + (q[1] - y) * hy, (q[0] - x) * nx + (q[1] - y) * ny
            if BACK <= a <= window[1] + 3 and d > 0 and hung(a, d):
                return self._on("tractionMast", self._mast(q), q, hung(a, d), True)
        return None

    def _snap(self, want, x, y, hx, hy, s, hung):
        """The carrier on the survey's signal pole within SNAP m of `want`, on the same side `s` of the way, or None; its
        head stands on it where an arm would cross a track or could not be seen."""
        for q in self.signals.near(want, SNAP):
            a, d = (q[0] - x) * hx + (q[1] - y) * hy, s * ((q[0] - x) * hy - (q[1] - y) * hx)
            if d >= 0 and a >= BACK:
                return self._on("signalPole", "survey", q, hung(a, d, s), bool(self.masts.near(q, MAST_SAME)))
        return None

    def placed(self, hang, hx, hy, sides=(1, -1)):
        """The carrier of a head the maintainer placed at `hang` where no pole stands, the way there (hx, hy)."""
        ok = lambda q: not self.g.crosses(q, hang)  # noqa: E731
        for s in sides:    # (the right side first: an arm comes from the kerb there)
            for q in self.signals.near(hang, FACT_REACH):
                if ok(q) and s * ((q[0] - hang[0]) * hy - (q[1] - hang[1]) * hx) > -0.5:
                    return self._on("signalPole", "survey", q, hang, bool(self.masts.near(q, MAST_SAME)))
            d = self.g.beside(*hang, s * hy, -s * hx, 0.0, FACT_KERB)
            if d is not None:
                c = self._new("kerb", (hang[0] + s * hy * d, hang[1] - s * hx * d), hang)
                if c:
                    return c
        for q in self.masts.near(hang, FACT_REACH):
            if ok(q):
                return self._on("tractionMast", self._mast(q), q, hang, True)
        return self._on("placed", "fact", hang)

    def walker(self, h):
        """The carrier of a walkers' head whose pole may not stand where the rule put it, or None: a post on along the
        crossing; `farSide` where that is past more tracks or lanes (no refuge between: all are crossed at once, and the
        walkers who set out opposite see it over there)."""
        (ex, ey), (fx, fy) = h["stop"], h["faces"]
        n = math.dist((ex, ey), (fx, fy)) or 1.0
        ux, uy, far = (ex - fx) / n, (ey - fy) / n, None
        d = self.g.beside(ex, ey, ux, uy, 0.0, WALK_ON)
        if d is not None:
            return self._new("kerb", (ex + ux * d, ey + uy * d))
        for pts, rule, mast in ((self.signals, "signalPole", False), (self.masts, "tractionMast", True)):
            for q in pts.near((ex, ey), WALK_NEAR):
                if (q[0] - ex) * ux + (q[1] - ey) * uy > -0.5 and not self.g.crosses((ex, ey), q):
                    return self._on(rule, self._mast(q) if mast else "survey", q, mast=mast)
        for q in self.signals.near((ex + ux * WALK_OVER / 2, ey + uy * WALK_OVER / 2), WALK_OVER):    # (the far side's own)
            a, d = (q[0] - ex) * ux + (q[1] - ey) * uy, abs((q[0] - ex) * uy - (q[1] - ey) * ux)
            if 0 < a <= WALK_OVER and d <= WALK_SIDE:
                far = [(a, q)] if far is None else far + [(a, q)]
        d = self.g.beside(ex, ey, ux, uy, 0.0, WALK_OVER, over=True)
        if far and (d is None or min(far)[0] <= d + WALK_SIDE):
            return self._on("farSide", "survey", min(far)[1])
        if d is None:
            return None
        return self._new("farSide", (ex + ux * d, ey + uy * d))

    def of(self, h, way):
        """Head h's carrier; `way` (x, y, hx, hy, lanes): its stop line's place, the way it is met and, for a car's
        on a one-way street, its lanes (0 on a two-way one)."""
        x, y, hx, hy, lanes = way
        kind, pole = h["kind"], tuple(h["pole"])
        sides = (1,) if kind == "car" and not lanes else (1, -1)    # (a two-way street's left kerb is the oncoming cars')
        if h.get("arm"):    # (the maintainer's word: it hangs there; its pole theirs or the survey's where one may stand)
            hang = tuple(h["arm"])
            if math.dist(hang, pole) > 0.1 and (self.g.blocked(pole) is None or self.signals.near(pole, 0.1)):
                c = self._on("stands", "fact", pole, hang, bool(self.masts.near(pole, MAST_SAME)))
            else:
                c = self.placed(hang, hx, hy, sides)
        else:
            c = self.standing(h)
            if c is None and kind == "walk":
                c = self._on("placed", "fact", pole) if h["poleSrc"] == "fact" else self.walker(h)
            elif c is None and h["poleSrc"] == "fact":
                c = self.placed(pole, hx, hy, sides)
            elif c is None:
                a = (pole[0] - x) * hx + (pole[1] - y) * hy
                lo, hi = AHEAD[kind]
                if kind == "tram":
                    c = self.square(x, y, hx, hy, a, HEAD_OUT, (lo, max(hi, a + 3)))
                else:
                    c = self.square(x, y, hx, hy, a, 0.0 if lanes else OWN_LANE, (lo, max(hi, a + 3)), None if lanes else CAR_REACH,
                                    near=max(1.0, (pole[0] - x) * hy - (pole[1] - y) * hx), sides=sides, arm=lanes != 1)
            if c is None:
                c = {"kind": "none", "rule": "review", "src": "rule", "pole": r2(pole)}
        if kind == "car" and c["src"] == "rule" and c["rule"] == "kerb" and self.signals.near(c["pole"], DOUBT):
            c["doubt"] = 1
            if "hang" in c and h["poleSrc"] != "fact" and not h.get("arm"):    # (a guessed pole carries no arm)
                self.hung.pop()
                c = {k: v for k, v in c.items() if k not in ("hang", "reach", "dir")} | {"kind": "post"}
        c["h"] = HIGH if "hang" in c else LOW[kind]
        c["face"] = compass(h["faces"][0] - x, h["faces"][1] - y) if kind == "walk" else compass(-hx, -hy)
        if c["pole"] == r2(pole):
            del c["pole"]
        return c


def way_of(h, net, R):
    """(x, y, hx, hy, a one-way street's lanes, else 0) of head h at its stop line."""
    if h["kind"] == "tram":
        e, m = h["at"]
        (x, y), (hx, hy), d = net.at(e, m), net.heading(e, m), h["dir"]
        return x, y, hx * d, hy * d, 0
    if h["kind"] == "car":
        k, mm, d = h["stop"]
        x, y, hx, hy = R.point(k, mm / 1000.0)
        return x, y, hx * d, hy * d, max(1, sum(R.edges[k].get("lanes") or [0])) if R.edges[k].get("oneway") else 0
    (x, y), (fx, fy) = h["stop"], h["faces"]
    n = math.dist((x, y), (fx, fy)) or 1.0
    return x, y, (fx - x) / n, (fy - y) / n, 0


def ground_of(dtm, net, R, styles):
    """The city's Ground from the survey's areas, the track graph, the road graph and the track styles of every edge
    (data/city.styles.json `styles`)."""
    areas = []
    for a in dtm.get("areas", ()):
        if a.get("l", 0) < 0 or a["c"] not in ROADWAY | STAND or len(a["r"]) < 4:
            continue
        p = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in r] for r in a.get("h") or ()])
        areas.append((a["c"], a["l"], p if p.is_valid else shapely.make_valid(p)))
    roads = [(shapely.LineString(e["pts"]), sh.kerb_out(e, 1), sh.kerb_out(e, -1)) for e in R.edges
             if (e.get("car") or e.get("psv")) and not e.get("level") and e["length"] > 0.05]
    own = [e for e, ln in enumerate(net.lines) if ln.length > 0.05]
    return Ground(areas, [net.lines[e] for e in own], roads,
                  lambda i, m: any(a <= m <= b and s in OPEN_BED for a, b, s, *_ in styles[own[i]]))


def masts_of(feat):
    """The overhead line's masts: [(x, y, whether a source has it, not the placement's rule)]."""
    return [(*g["xy"][2 * i:2 * i + 2], not g["source"].startswith("rule")) for g in feat["groups"] if g["kind"] in MASTS
            for i in range(len(g["id"]))]


def of_kinds(feat, kinds):
    return [(g["xy"][2 * i], g["xy"][2 * i + 1]) for g in feat["groups"] if g["kind"] in kinds for i in range(len(g["id"]))]


def assign(heads, ground, feat, net, R):
    """Gives every head its `carrier`: those with a pole of a source first, whose poles the rule's then share."""
    c = Carriers(ground, of_kinds(feat, SIGNALS), of_kinds(feat, (WALL_SIGNAL,)), masts_of(feat),
                 [h["pole"] for h in heads if h["poleSrc"] == "fact" and not h.get("arm")])
    order = {"tram": 0, "car": 1, "walk": 2}
    for h in sorted(heads, key=lambda h: (h["poleSrc"] not in ("fact", "survey"), order[h["kind"]], h["id"])):
        h["carrier"] = c.of(h, way_of(h, net, R))
    return c


def pole_at(h):
    return (h.get("carrier") or {}).get("pole") or h["pole"]


def check(heads, ground):
    """The heads' poles in a roadway or on a track: before {(kind, why): n} for the file's `pole`, after for the
    carriers', and {what accounts for one that is left: [head id]}, "nothing" the failure. `source`: a survey's
    signal point in a road's area; `placed`: the maintainer's place; `review`: marked."""
    before, after, left = Counter(), Counter(), defaultdict(list)
    for h in heads:
        why = ground.blocked(h["pole"])
        if why:
            before[h["kind"], why] += 1
        c = h.get("carrier")
        why = c and ground.blocked(pole_at(h))
        if why:
            after[h["kind"], why] += 1
            sourced = c["src"] == "survey" or c["rule"] == "refuge"
            theirs = c["rule"] in ("placed", "stands", "signalPole") and c["src"] in ("fact", "survey")
            by = ("review" if c["kind"] == "none" else "source" if sourced and why == "road" else "placed" if theirs
                  else "nothing")
            left[by].append(h["id"])
    return before, after, left


def waiting(heads, ways, signals):
    """[(head, [(m along the way from its stop line, m to the right, the point, [the heads of other kinds on it])])] for the
    heads marked for review: the survey's signals no head of the same kind stands on, within LINE_BACK m before the line to
    its place and from 1 to CAR_FAR m on the right, the nearest the line first. A pole may carry heads of several kinds, so
    one of another kind does not take it, but it is no free pole either: they are named (#1587's review)."""
    used = defaultdict(list)
    for h in heads:
        if h["carrier"]["kind"] != "none":
            used[tuple(r2(pole_at(h)))].append(h)
    got = []
    for h, (x, y, hx, hy, _) in zip(heads, ways):
        if h["carrier"]["kind"] == "none":
            at = [((q[0] - x) * hx + (q[1] - y) * hy, (q[0] - x) * hy - (q[1] - y) * hx, q, [o["id"] for o in used.get(tuple(r2(q)), ())])
                  for q in signals.near((x, y), LINE_BACK + CAR_FAR) if h["kind"] not in {o["kind"] for o in used.get(tuple(r2(q)), ())}]
            got.append((h, sorted((c for c in at if -LINE_BACK <= c[0] <= 1.0 and 1.0 <= c[1] <= CAR_FAR), reverse=True)))
    return got


def seen(h, way):
    """Degrees a tram head hung on an arm stands above the driver's eye, the tram waiting at its line."""
    x, y, hx, hy, _ = way
    q = h["carrier"]["hang"]
    d = math.hypot((q[0] - x) * hx + (q[1] - y) * hy + EYE[1] + EYE[2], (q[0] - x) * hy - (q[1] - y) * hx)
    return math.degrees(math.atan2(h["carrier"]["h"] + 0.25 - EYE[0], d))


def report(heads, ground, net=None, R=None, out=print):
    by = Counter((h["carrier"]["kind"], h["carrier"]["rule"], h["carrier"]["src"], h["kind"]) for h in heads if h.get("carrier"))
    kinds = ("tram", "car", "walk")
    out(f"{'carrier':34}" + "".join(f"{k:>7}" for k in kinds))
    for k in sorted({b[:3] for b in by}, key=lambda k: (KINDS.index(k[0]), k)):
        out(f"{' '.join(k):34}" + "".join(f"{by[(*k, q)]:7}" for q in kinds))
    for what in KINDS:
        out(f"{'all ' + what:34}" + "".join(f"{sum(n for b, n in by.items() if b[0] == what and b[3] == q):7}" for q in kinds))
    before, after, left = check(heads, ground)
    for name, c in (("before", before), ("after", after)):
        out(f"poles in a roadway, {name:14}" + "".join(f"{c[q, 'road']:7}" for q in kinds))
        out(f"poles on a track, {name:16}" + "".join(f"{c[q, 'track']:7}" for q in kinds))
    kind = {h["id"]: h["kind"] for h in heads}
    for why in ("source", "placed", "review", "nothing"):
        n = Counter(kind[i] for i in left[why])
        out(f"  left, by {why:24}" + "".join(f"{n[q]:7}" for q in kinds))
    hung = [h for h in heads if "hang" in (h.get("carrier") or ())]
    if hung:
        for q in kinds:
            v = [h["carrier"]["reach"] for h in hung if h["kind"] == q]
            if v:
                out(f"arms, {q}: {len(v)}, reach p10 {np.percentile(v, 10):.1f} p50 {np.percentile(v, 50):.1f} p90 "
                    f"{np.percentile(v, 90):.1f} max {max(v):.1f} m; {sum(r > ARM_MAX for r in v)} over {ARM_MAX:.0f} m")
        up = [seen(h, way_of(h, net, R)) for h in hung if h["kind"] == "tram"] if net else []
        if up:
            out(f"tram heads on arms above the waiting driver's eye: p50 {np.percentile(up, 50):.0f} p90 "
                f"{np.percentile(up, 90):.0f} max {max(up):.0f} degrees")
    return left


def draw(path, heads, ground, feat, ways, half=10.0, px=640, root=ROOT):
    """The heads on the orthophoto, a cell each (`cell`), three in a row."""
    from PIL import Image
    cols = min(len(heads), 3)
    sheet = Image.new("RGB", (cols * px, -(-len(heads) // cols) * px))
    masts = Points(of_kinds(feat, MASTS))
    for n, (h, way) in enumerate(zip(heads, ways)):
        sheet.paste(cell(h, way, ground, masts, half, px, root), ((n % cols) * px, (n // cols) * px))
    sheet.save(path, quality=85)


def cell(h, way, ground, masts, half, px, root=ROOT):
    """Head h on the orthophoto (raw/ortho-tiles), north up: the edges of the survey's roads orange, the tracks cyan, the
    masts blue, the stop line red; the head's `pole` of before a hollow yellow ring, its carrier's pole a filled one, the
    arm and the head to scale in magenta, the way it faces a short line."""
    from PIL import Image, ImageDraw
    c, pole = h["carrier"], pole_at(h)
    x, y = (pole[0] + h["pole"][0] + way[0]) / 3, (pole[1] + h["pole"][1] + way[1]) / 3
    size, k = round(2 * half / 0.05), px / (2 * half)
    im = Image.new("RGB", (size, size), (90, 90, 90))
    for i in range(math.floor((x - half) / 100), math.floor((x + half) / 100) + 1):
        for j in range(math.floor((y - half) / 100), math.floor((y + half) / 100) + 1):
            f = os.path.join(root, "raw", "ortho-tiles", "leafoff", f"{i}_{j}.jpg")
            if os.path.exists(f):
                im.paste(Image.open(f), (round((i * 100 - x + half) / 0.05), round((y + half - (j + 1) * 100) / 0.05)))
    im = im.resize((px, px), Image.LANCZOS)
    d = ImageDraw.Draw(im)

    def at(p):
        return (p[0] - x + half) * k, (y + half - p[1]) * k

    def ring(p, r, colour, fill=None, width=2):
        a, b = at(p)
        d.ellipse([a - r, b - r, a + r, b + r], outline=colour, fill=fill, width=width)
    box = shapely.box(x - half, y - half, x + half, y + half)
    for i in ground.at.query(box).tolist():
        if ground.areas[i][0] in ROADWAY:
            for q in getattr(ground.areas[i][2], "geoms", [ground.areas[i][2]]):
                for edge in ([q.exterior, *q.interiors] if q.geom_type == "Polygon" else ()):
                    d.line([at(v) for v in edge.coords], fill=(255, 150, 0), width=1)
    for i in ground.tt.query(box).tolist():
        d.line([at(v) for v in ground.tracks[i].coords], fill=(0, 255, 255), width=1)
    for q in masts.near((x, y), half * 1.4):
        ring(q, 5, (70, 130, 255))
    sx, sy, hx, hy = way[:4]
    if h["kind"] != "walk":
        d.line([at((sx - hy * 1.4, sy + hx * 1.4)), at((sx + hy * 1.4, sy - hx * 1.4))], fill=(255, 60, 60), width=3)
    ring(h["pole"], 9, (255, 255, 0))
    hang = c.get("hang") or pole
    if "hang" in c:
        d.line([at(pole), at(hang)], fill=(255, 0, 255), width=max(2, round(0.1 * k)))
    a = math.radians(c["face"])
    fx, fy = math.sin(a), math.cos(a)
    w, deep = (0.23 if h["kind"] == "tram" else 0.175 if "hang" in c else 0.135), 0.24    # (half a head's width, its depth)
    d.polygon([at((hang[0] + s * w * fy + t * fx, hang[1] - s * w * fx + t * fy))
               for s, t in ((-1, 0), (1, 0), (1, deep), (-1, deep))], fill=(255, 0, 255))
    d.line([at(hang), at((hang[0] + fx * 1.2, hang[1] + fy * 1.2))], fill=(255, 0, 255), width=2)
    ring(pole, 5, (0, 0, 0), (255, 255, 0), 1)
    d.rectangle([0, 0, px, 15], fill=(0, 0, 0))
    d.text((3, 2), f"{h['id']}  {c['kind']}, {c['rule']}" + (f", {c['reach']} m" if "hang" in c else ""), fill=(255, 255, 255))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--heads", default=os.path.join(ROOT, "data", "city.heads.json"), help="the heads' file")
    ap.add_argument("--assign", action="store_true", help="make the carriers again from data/ first")
    ap.add_argument("--out", help="write the file with them there")
    ap.add_argument("--review", action="store_true", help="list the heads with no carrier and the survey's signals near them")
    ap.add_argument("--draw", nargs="+", metavar="OUT.jpg ID", help="draw these heads on the orthophoto")
    ap.add_argument("--half", type=float, default=10.0, help="m from a cell's middle to its edge")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import city_placement as cp
    load = lambda f: json.load(open(os.path.join(ROOT, "data", f), encoding="utf-8"))  # noqa: E731
    doc = json.load(open(a.heads, encoding="utf-8"))
    g, roads, feat, dtm, styles = (load(f"city.{f}.json") for f in ("graph", "roads", "features", "dtm", "styles"))
    if doc["graph"] != g["build"] or doc["roads"] != roads["build"] or styles["graph"] != g["build"]:
        raise SystemExit("signal_carriers: the heads are of another graph's or roads' build")
    net, R = cp.Net(g), sh.Graph(roads)
    ground, heads = ground_of(dtm, net, R, styles["styles"]), doc["heads"]
    if a.assign:
        assign(heads, ground, feat, net, R)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    if not all(h.get("carrier") for h in heads):
        raise SystemExit(f"{a.heads}: heads without a carrier (built before #1035's rule; --assign makes them)")
    if a.draw:
        by = {h["id"]: h for h in heads}
        want = [by[i] for i in a.draw[1:]]
        draw(a.draw[0], want, ground, feat, [way_of(h, net, R) for h in want], a.half)
        return 0
    if a.review:
        signals = Points([p for p in of_kinds(feat, SIGNALS) if ground.track(p) >= TRACK_CLEAR])
        rows = waiting(heads, [way_of(h, net, R) for h in heads], signals)
        for h, near in rows:
            print(f"{h['id']:36} {h['kind']:5}", "; ".join(f"{-m:.1f} m before the line, {d:.1f} m right {r2(q)}" + (f" with {', '.join(on)}" if on else "")
                                                              for m, d, q, on in near) or "-")
        n, some = Counter(h["kind"] for h, _ in rows), Counter(h["kind"] for h, near in rows if near)
        free = Counter(h["kind"] for h, near in rows if any(m < 0 and not on for m, _, _, on in near))
        print("with a signal of the survey's near that no head of the kind stands on:", ", ".join(f"{k} {some[k]} of {n[k]}" for k in n))
        print("  before the line, and no head of any kind on it:", ", ".join(f"{k} {free[k]}" for k in n))
        return 0
    left = report(heads, ground, net, R)
    for i in left["nothing"][:20]:
        print("FAIL a pole in a roadway or on a track:", i)
    return 1 if left["nothing"] else 0


if __name__ == "__main__":
    sys.exit(main())
