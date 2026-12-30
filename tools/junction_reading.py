# SPDX-License-Identifier: AGPL-3.0-or-later
"""The junctions on and near the tram network read from the orthophoto (#1505): each arm's lanes with their arrows and its
stop line, which lane may drive where, and what is wrong with the paths the build draws through the junction.

    python -P -E tools/junction_reading.py --plan --data DIR          # the set: plan.json, its counts, all and per line
    python -P -E tools/junction_reading.py --draw 18 --seed 1505      # a sample's numbers, drawn from the plan by a seed
    python -P -E tools/junction_reading.py --pictures 1-40            # NNNN.jpg, NNNN.build-K.jpg, NNNN.json (--fetch: missing tiles)
    python -P -E tools/junction_reading.py --check read/A-001.json    # is a reader's file well formed; what is wrong, by junction
    python -P -E tools/junction_reading.py --agree A B                # two readers' records against each other, by field
    python -P -E tools/junction_reading.py --faults F --data DIR      # the build's paths held to the survey, by the path
    python -P -E tools/junction_reading.py --against A F              # a reader's verdicts against that check
    python -P -E tools/junction_reading.py --arms 1B,12C              # arms alone, large, on both flights: arms/NNNNX.jpg (--fetch)
    python -P -E tools/junction_reading.py --gather A --anew L N      # raw/junction-reading/readings.json.gz, in the city's frame
    python -P -E tools/junction_reading.py --pack                     # every reader's file, the plan and the draws: readers.json.gz
    python -P -E tools/junction_reading.py --unpack                   # and back into --out

tools/street_reading.py read the streets between the junctions (#556); this tool reads what lies between their ends.

**The set** (`planned`): the junctions of the lanes' build (tools/junction_areas.py `areas`; no fork, no driveway's node)
with a track of a timetable's route, on the ground, within NEAR m of the hull of their throats and nodes, that have two
arms a car may drive between. --data is the folder of the division, the roads, the lanes and what belongs to them (a
build's try in reports/); what is not there is read from data/.

**A picture** is north up, to scale, its rulers in m from the junction's middle: x to the east, y to the north, a dot
each 5 m. The plain one names the arms (A, B, ... clockwise from the north) and lays a small ruler across each, SET_BACK m
outside the line where the build ends the arm's lanes: its metres run to the right as a driver sees it who comes IN by
that arm. The build's ones lay what we have built over the same photo: the paths, PATHS a picture, each numbered
(`NNNN.json` is their list: from which arm and lane to which), the survey's kerbs, the tracks and the stop lines.
Neither says anything about whether the build is right.

**A record** (read/<reader>-<batch>.json): docs/research/junction-reading.md, as each reader had it. `problems` holds a
file to it: a name or a number the picture's legend does not have is refused.

**The file** (raw/junction-reading/readings.json.gz) is the build's alone; no page loads it.
"""
import argparse
import glob
import gzip
import json
import math
import os
import pickle
import random
import re
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import city_lanes as cl  # noqa: E402
import junction_paths as jp  # noqa: E402
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "reports", "junction-reading")
RAW = os.path.join(ROOT, "raw", "junction-reading", "readings.json.gz")
READERS = os.path.join(ROOT, "raw", "junction-reading", "readers.json.gz")
NEAR = jp.NEAR       # m from a junction's hull to a route's track: on or by the tram's network
SMALL = ("service", "track", "busway", "living_street")   # (an arm of these is no street's in the counts by size)
SET_BACK = 4.0       # m outside an arm's throat its ruler lies: the first car's length behind the stop line
MARGIN = 14.0        # m of the arms a picture shows beyond the hull
SIDE_PX = 1500       # px: a picture's longest side
SCALE = 24.0         # px a metre at the most
FINE = 13.0          # px a metre: under this the junction is cut into parts of PART m as well
PART = 62.0          # m: a part's side
PATHS = 10           # paths on one of the build's pictures
RULER = 40
ARM_IN, ARM_OUT, ARM_SCALE = 10.0, 24.0, 22.0   # m into the junction and out of it, and px a metre, of an arm's close-up
SHEET = 1560         # px: the longest side of a sheet of close-ups
YELLOW, CYAN, KERB, TRACK, STOP = (255, 225, 0), (0, 230, 240), (0, 255, 120), (90, 170, 255), (255, 60, 60)
PATH_COLOURS = ((255, 0, 255), (255, 150, 0), (0, 235, 235), (160, 255, 0), (255, 90, 120), (170, 120, 255),
                (255, 225, 0), (0, 200, 120), (255, 130, 220), (120, 200, 255))
KERBS = (5,)         # data/city.zps.json's kinds that bound a road, a sidewalk or an island (`Hranice_dopravní_stavby...`)
SHADE, SHADE_SHARE, DEEP_SHARE = 75, 0.12, 0.35   # of 255, and the share of a picture in shade over which it is lifted, and
                                                  # over which the other flight is shown as well
LIFT = (2.1, 1.7, 1.3)   # how much brighter shade is drawn over the picture's own, per colour (the sky's light is blue)


# ---------------------------------------------------------------------------------------------------------------------
# the city as built

class City:
    """The lanes' build read back: its junctions with their arms, and the paths through each as drawn."""

    def __init__(self, data=None, box=None):
        """data: the folder of the build looked at; box: (x, y, half): only the streets by that place (a quick look)."""
        self.data, self.box = data, box
        C, R, L = self.load("city.carriageway.json"), self.load("city.roads.json"), self.load("city.lanes.json")
        if not C["roads"] == R["build"] == L["roads"]:
            raise SystemExit("junction_reading: the division, the roads and the lanes are of different builds")
        self.C, self.R, self.doc, self.E = C, R, L, R["edges"]
        self.P = {ed["e"]: cl.laid(ed["laid"]) if ed.get("laid") else cl.points(self.E["xy"][ed["e"]]) for ed in C["edges"]}
        if box:
            x, y, h = box
            self.P = {e: p for e, p in self.P.items() if (np.abs(np.asarray(p) - (x, y)).max(axis=1) < h).any()}
            C["edges"] = [ed for ed in C["edges"] if ed["e"] in self.P]
        self.junctions = self.areas()
        self.L = {k: L["lanes"][k] for k in ("edge", "dir", "i", "kind", "off", "w", "from", "to")}
        self.held, self.spans = {}, {}
        self.lanes_of = defaultdict(list)
        for ln, e in enumerate(self.L["edge"]):
            if e in self.P:
                self.lanes_of[e].append(ln)
        self.stop_of = defaultdict(list)
        for ln, mm in L["stops"]:
            self.stop_of[ln].append(mm)
        self.routes = self.load("city.routes.json")
        G = self.load("city.graph.json")
        self.tracks = {k: cl.points(xy) for k, xy in enumerate(G["edges"]["xy"])}

    def load(self, name):
        p = os.path.join(self.data or "", name)
        if not self.data or not os.path.exists(p):
            p = os.path.join(ROOT, "data", name)
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    def areas(self):
        """`junction_areas.areas`' records of this division: two minutes' work, kept beside the data it was made from."""
        import junction_areas
        key = f"{self.doc['build']}-{self.R['build']}"
        path = os.path.join(self.data or os.path.join(ROOT, "reports"), f"areas-{key}.pickle")
        if not self.box and os.path.exists(path):
            with open(path, "rb") as f:
                return pickle.load(f)
        ring = cl.ring_edges(self.E)
        _, _, _, out, _ = junction_areas.areas(self.C, self.R, self.P, ring)
        if not self.box:
            with replacing(path, "wb") as f:
                pickle.dump(out, f)
        return out

    def frames(self, e, n):
        if e not in self.held:
            self.held[e] = cl.station_frame(self.P[e], n)
        return self.held[e]

    def span(self, ln):
        """A lane's middle between its ends, a to b."""
        if ln not in self.spans:
            self.spans[ln] = cl.lane_span(self.L, ln, self.P, self.frames, self.L["from"][ln] / 100, self.L["to"][ln] / 100)
        return self.spans[ln]

    def path(self, k):
        """The points of path k of the file's connectors, or None: its cubic pieces (`c`, and `k` round an island; as the
        page draws them, src/cityOverlay.js junctionLine)."""
        con = self.doc["connectors"]
        a, b, c = con["a"][k], con["b"][k], con["c"][5 * k:5 * k + 5]
        p, q = self.span(a), self.span(b)
        if len(p) < 2 or len(q) < 2:
            return None
        p0, p1 = p[-1 if c[4] & 1 else 0], q[-1 if c[4] & 2 else 0]
        u = np.linspace(0, 1, 25)[:, None]
        knots = [(p0, None, np.array(c[:2]) / 10)]
        for rec in self.knots.get(k, ()):
            at, i, o = np.array(rec[:2]) / 100, -np.array(rec[2:4]) / 10, np.array(rec[4:6]) / 10
            knots.append((at, i, o))
        knots.append((p1, np.array(c[2:4]) / 10, None))
        out = []
        for (s, _, o), (t, i, _) in zip(knots, knots[1:]):
            out.append((1 - u) ** 3 * s + 3 * (1 - u) ** 2 * u * (s + o) + 3 * (1 - u) * u ** 2 * (t + i) + u ** 3 * t)
        return np.concatenate(out)

    @property
    def knots(self):
        if not hasattr(self, "_knots"):
            self._knots = {r[0]: [r[1 + 6 * i:7 + 6 * i] for i in range((len(r) - 1) // 6)] for r in self.doc["connectors"].get("k", ())}
        return self._knots

    def by_end(self):
        """{(edge, its end): [(path, whether it leaves that end's lane into the junction)]}."""
        con, out = self.doc["connectors"], defaultdict(list)
        for k, (a, b) in enumerate(zip(con["a"], con["b"])):
            if self.L["edge"][a] not in self.P or self.L["edge"][b] not in self.P:
                continue
            w = con["c"][5 * k + 4]
            out[(self.L["edge"][a], w & 1)].append((k, True))
            out[(self.L["edge"][b], w >> 1)].append((k, False))
        return out


def level_of(rec, city):
    lv = [city.E["level"][e] for a in rec["arms"] for e, _, _ in a["links"]]
    return Counter(lv).most_common(1)[0][0] if lv else 0


def arms_named(rec, centre):
    """The arms with a link, clockwise from the north: [{"name", "links", "throat", "o", "in" (the way in), "r" (to an
    incoming driver's right)}]. o: the throat's middle."""
    out = []
    for a in rec["arms"]:
        if not a["links"]:
            continue
        p, q = (np.asarray(v, float) for v in a["throat"])
        o = (p + q) / 2
        r = (q - p) / (np.hypot(*(q - p)) or 1)
        # (throat_line runs from the left to the right of the way OUT: an incoming driver's right is the other way)
        r = -r
        way = np.array([-r[1], r[0]])
        out.append({"links": [list(x) for x in a["links"]], "p": p, "q": q, "o": o, "r": r, "in": way, "half": float(np.hypot(*(q - p)) / 2)})
    out.sort(key=lambda a: math.atan2(a["o"][0] - centre[0], a["o"][1] - centre[1]) % (2 * math.pi))
    for i, a in enumerate(out):
        a["name"] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i]
    return out


def lanes_at(city, arm):
    """The build's driven lanes at an arm's throat, by the arm's ruler: [(m to an incoming driver's right, lane, "in" /
    "out" / "both", kind)]."""
    ends = {(e, end) for e, end, _ in arm["links"]}
    out = []
    for e, end in ends:
        for ln in city.lanes_of.get(e, ()):
            if cl.KINDS[city.L["kind"][ln]] not in cl.DRIVEN:
                continue
            q = city.span(ln)
            if len(q) < 2:
                continue
            p = q[-1] if end else q[0]
            d = city.L["dir"][ln]
            way = "both" if d == 0 else "in" if (d > 0) == bool(end) else "out"
            out.append((round(float((p - arm["o"]) @ arm["r"]), 2), ln, way, cl.KINDS[city.L["kind"][ln]]))
    return sorted(out)


def legend(city, rec, by_end):
    """A junction as its pictures name it: the arms with the build's lanes by number, and the paths."""
    nodes = city.R["nodes"]["xy"]
    h = jp.hull(rec, nodes)
    c = np.round(np.array(h.centroid.coords[0]), 1)
    arms = arms_named(rec, c)
    lane_name, arm_of = {}, {}
    for a in arms:
        a["lanes"] = lanes_at(city, a)
        for way in ("in", "out"):
            # (numbered from the driver's left: an incoming driver's right is the ruler's, one going out has it on the left)
            mine = [x for x in a["lanes"] if x[2] in (way, "both")]
            for i, x in enumerate(mine if way == "in" else mine[::-1]):
                lane_name[(x[1], way)] = i + 1
        for e, end, _ in a["links"]:
            arm_of[(e, end)] = a["name"]
    paths, seen = [], set()
    con = city.doc["connectors"]
    for (e, end) in arm_of:
        for k, into in by_end.get((e, end), ()):
            if not into or k in seen:
                continue
            seen.add(k)
            a, b, w = con["a"][k], con["b"][k], con["c"][5 * k + 4]
            if cl.KINDS[city.L["kind"][a]] not in cl.DRIVEN:
                continue
            to = arm_of.get((city.L["edge"][b], w >> 1))
            paths.append({"k": k, "from": arm_of[(e, end)], "lane": lane_name.get((a, "in")), "to": to, "into": lane_name.get((b, "out"))})
    paths.sort(key=lambda p: (p["from"], p["lane"] or 0, p["to"] or "~", p["into"] or 0))
    for i, p in enumerate(paths):
        p["no"] = i + 1
    return {"centre": c.tolist(), "hull": h, "arms": arms, "paths": paths}


def planned(city, near=NEAR, log=print):
    """The set as a document: its junctions, the large ones first, the counts by the distance to the track and per line."""
    xy, by_end, con = city.R["nodes"]["xy"], city.by_end(), city.doc["connectors"]
    rows, counts, left = [], Counter(), []
    for rec in city.junctions:
        if rec["fork"] or rec.get("driveway"):
            counts["forks and driveways' nodes, no junction of their own"] += 1
        elif level_of(rec, city) != 0:
            counts["not on the ground"] += 1
        else:
            left.append(rec)
    for rec, (h, dist, lines) in zip(left, jp.near_lines(left, xy, city.routes, city.tracks, city.load("city.structures.json"))):
        if dist is None:
            continue
        links = {(e, end) for a in rec["arms"] for e, end, _ in a["links"]}
        n_paths = sum(1 for x in links for k, into in by_end.get(x, ()) if into and cl.KINDS[city.L["kind"][con["a"][k]]] in cl.DRIVEN)
        if not n_paths or sum(bool(a["links"]) for a in rec["arms"]) < 2:
            counts["no path a car drives"] += 1
            continue
        x0, y0, x1, y1 = h.bounds
        c = h.centroid
        cls = Counter(city.R["classes"][city.E["cls"][e]] for e, _ in links)
        rows.append({"id": f"{round(c.x)},{round(c.y)}", "node": city.R["nodes"]["id"][rec["nodes"][0]], "at": [round(c.x, 1), round(c.y, 1)],
                     "size": [round(x1 - x0, 1), round(y1 - y0, 1)], "dist": round(dist, 1), "lines": lines,
                     "arms": sum(bool(a["links"]) for a in rec["arms"]), "paths": n_paths, "service": sum(v for k, v in cls.items() if k in SMALL),
                     "rec": rec["id"]})
    for r in rows:
        for m in (0, 5, 10, 15, 20, 30, 45, 60):
            counts[f"within {m} m of a track"] += r["dist"] <= m
            counts[f"within {m} m of a track, three arms or more of streets"] += r["dist"] <= m and r["arms"] - r["service"] >= 3
    keep = sorted((r for r in rows if r["dist"] <= near), key=lambda r: (-r["arms"] * r["paths"], r["id"]))
    for i, r in enumerate(keep):
        r["n"] = i + 1
    per = Counter(x for r in keep for x in r["lines"])
    per = dict(sorted(per.items(), key=lambda x: (len(x[0]), x[0])))
    log(json.dumps(dict(counts), ensure_ascii=False, indent=1))
    log(f"{len(keep)} junctions within {near:g} m, {sum(r['paths'] for r in keep)} paths; per line "
        + ", ".join(f"{k} {v}" for k, v in per.items()))
    return {"near": near, "lanes": city.doc["build"], "roads": city.R["build"], "data": city.data and os.path.basename(city.data),
            "counts": dict(counts), "per line": per, "junctions": keep}


def faults(city, log=print):
    """The survey's check (tools/junction_paths.py) of a lanes' file as it is, without building it again: its counts, and
    {path: faults}."""
    import carriageway
    con, xy = city.doc["connectors"], city.R["nodes"]["xy"]
    recs = [r for r in city.junctions if not r["fork"] and not r.get("driveway")]
    near = jp.near_lines(recs, xy, city.routes, city.tracks, city.load("city.structures.json"))
    of = {(e, end): r["id"] for r in recs for a in r["arms"] for e, end, _ in a["links"]}
    lines, skip, junction = [], set(), {}
    for k, a in enumerate(con["a"]):
        e = city.L["edge"][a]
        # (one lane on a level over the ground and one on it: they meet on the ground)
        if cl.KINDS[city.L["kind"][a]] not in cl.DRIVEN or (city.E["level"][e] and city.E["level"][city.L["edge"][con["b"][k]]]):
            skip.add(k)
        lines.append(None if k in skip else city.path(k))
        j = of.get((e, con["c"][5 * k + 4] & 1))
        if j is not None:
            junction[k] = j
    tree = shapely.STRtree(np.asarray([shapely.LineString(p) for p in city.tracks.values()], dtype=object))
    got, seen = jp.check(lines, carriageway.Surface(), tree, jp.outlines(city.load("city.platforms.json")), skip)
    n = jp.tally(got, seen, junction, {r["id"]: ln for r, (_, _, ln) in zip(recs, near)}, beyond=jp.read_beyond(cl.junctions_read(), recs, city.R["nodes"].get("id")))
    log(json.dumps({k: v for k, v in n.items() if not k.startswith("places")}, ensure_ascii=False))
    return n, got


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

class View:
    """A box of the city drawn north up: its photo, and the pixels of a place given in m from the junction's middle."""

    def __init__(self, photo, centre, box, scale):
        from PIL import Image
        self.c, self.scale = np.asarray(centre, float), scale
        self.x0, self.y0, self.x1, self.y1 = box
        self.w, self.h = int(round((self.x1 - self.x0) * scale)), int(round((self.y1 - self.y0) * scale))
        X, Y = np.meshgrid(self.c[0] + self.x0 + (np.arange(self.w) + 0.5) / scale, self.c[1] + self.y1 - (np.arange(self.h) + 0.5) / scale)
        got = photo.at(X, Y)
        self.a = None if got is None else np.clip(got, 0, 255).astype(np.uint8)
        self.Image = Image

    def shaded(self):
        """The share of the picture in shade."""
        return float((self.a.mean(axis=2) < SHADE).mean())

    def lifted(self):
        return lifted(self.a, self.scale)

    def px(self, p):
        """Pixels of places in the city's m."""
        q = np.asarray(p, float).reshape(-1, 2) - self.c
        return np.stack([RULER + (q[:, 0] - self.x0) * self.scale, RULER + (self.y1 - q[:, 1]) * self.scale], axis=1)

    def sheet(self, title, a=None):
        """The photo with its rulers and dots: (image, its pen, a font)."""
        from PIL import ImageDraw

        import lane_reading
        im = self.Image.new("RGB", (self.w + 2 * RULER, self.h + 2 * RULER), (20, 20, 20))
        im.paste(self.Image.fromarray(self.a if a is None else a), (RULER, RULER))
        d, f = ImageDraw.Draw(im), lane_reading.font(14)
        d.text((RULER, 4), title, fill=YELLOW, font=f)
        X, Y = lambda m: RULER + (m - self.x0) * self.scale, lambda m: RULER + (self.y1 - m) * self.scale   # noqa: E731
        step = 5 if self.scale >= 12 else 10
        for m in range(math.ceil(self.x0), math.floor(self.x1) + 1):
            for y0, y1 in ((RULER - (10 if m % 5 == 0 else 5), RULER), (RULER + self.h, RULER + self.h + (10 if m % 5 == 0 else 5))):
                d.line((X(m), y0, X(m), y1), fill=YELLOW)
            if m % step == 0:
                d.text((X(m), RULER + self.h + 12), str(m), fill=YELLOW, font=f, anchor="ma")
                d.text((X(m), RULER - 12), str(m), fill=YELLOW, font=f, anchor="mb")
        for m in range(math.ceil(self.y0), math.floor(self.y1) + 1):
            for x0, x1 in ((RULER - (10 if m % 5 == 0 else 5), RULER), (RULER + self.w, RULER + self.w + (10 if m % 5 == 0 else 5))):
                d.line((x0, Y(m), x1, Y(m)), fill=YELLOW)
            if m % step == 0:
                d.text((RULER - 12, Y(m)), str(m), fill=YELLOW, font=f, anchor="rm")
                d.text((RULER + self.w + 12, Y(m)), str(m), fill=YELLOW, font=f, anchor="lm")
                for x in range(math.ceil(self.x0 / step) * step, math.floor(self.x1) + 1, step):
                    d.rectangle((X(x) - 1, Y(m) - 1, X(x) + 1, Y(m) + 1), fill=YELLOW)
        return im, d, f


def lifted(a, scale):
    """A photo with its shade brightened and what is lit left as it is: the mask of the dark, smoothed over a quarter of
    a metre so that a dark car or a pole's shadow makes no halo."""
    from PIL import Image, ImageFilter
    m = Image.fromarray(((a.mean(axis=2) < SHADE) * 255).astype(np.uint8))
    m = np.asarray(m.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(max(1.0, scale * 0.25))), dtype=np.float32) / 255
    return np.clip(a * (1 + np.asarray(LIFT, dtype=np.float32) * m[..., None]), 0, 255).astype(np.uint8)


def rows_of(widths, most):
    """Pictures of these widths laid in rows no wider than `most`: [[index]]."""
    out, at = [[]], 0
    for i, w in enumerate(widths):
        if out[-1] and at + w > most:
            out.append([])
            at = 0
        out[-1].append(i)
        at += w
    return out


def arm_close(photo, arm, size=None):
    """An arm from ARM_OUT m before its ruler to ARM_IN m past it, turned so that its cars come in upwards and the ruler
    grows to the right: the photo's lanes, arrows and stop lines at one scale whatever the junction's size. None without
    a tile. size: (m in, m out, px a metre, px wide) other than the sheets'."""
    from PIL import Image, ImageDraw

    import lane_reading
    far_in, far_out, s, sheet = size or (ARM_IN, ARM_OUT, ARM_SCALE, SHEET)
    o = arm["o"] - arm["in"] * SET_BACK
    H = min(arm["half"] + 2.5, sheet / 2 / s - 1)
    w, h = int(2 * H * s), int((far_in + far_out) * s)
    x, y = np.meshgrid((np.arange(w) + 0.5) / s - H, far_in - (np.arange(h) + 0.5) / s)
    got = photo.at(o[0] + arm["r"][0] * x + arm["in"][0] * y, o[1] + arm["r"][1] * x + arm["in"][1] * y)
    if got is None:
        return None
    im = Image.fromarray(lifted(np.clip(got, 0, 255).astype(np.uint8), s))
    d, f = ImageDraw.Draw(im), lane_reading.font(17)
    X, Y = lambda m: (m + H) * s, (far_in * s)   # noqa: E731
    d.line((0, Y, w, Y), fill=CYAN)
    for m in range(-int(H), int(H) + 1):
        d.line((X(m), Y, X(m), Y + (12 if m % 5 == 0 else 6)), fill=CYAN, width=2 if m % 5 == 0 else 1)
        if m % 5 == 0:
            outlined(d, (X(m), Y + 22), str(m), CYAN, f)
    for m in range(-int(far_out) + 1, int(far_in)):     # (how far in, up its right side)
        d.line((w, Y - m * s, w - (12 if m % 5 == 0 else 6), Y - m * s), fill=CYAN)
        if m % 5 == 0 and m:
            outlined(d, (w - 26, Y - m * s), str(m), CYAN, f)
    outlined(d, (8, 6), arm["name"], CYAN, lane_reading.font(34), "la")
    d.rectangle((0, 0, w - 1, h - 1), outline=(20, 20, 20), width=3)
    return im


def boxes(box):
    """(the scale of a picture of the box, the parts it is drawn in as well where that is too small to read)."""
    x0, y0, x1, y1 = box
    scale = min(SCALE, SIDE_PX / max(x1 - x0, y1 - y0))
    if scale >= FINE:
        return scale, []

    def cuts(a, b):
        n = max(1, math.ceil((b - a - 6) / (PART - 6)))
        step = 0 if n == 1 else (b - a - PART) / (n - 1)
        return [(a, b)] if n == 1 else [(a + i * step, a + i * step + PART) for i in range(n)]
    return scale, [(xa, ya, xb, yb) for ya, yb in cuts(y0, y1)[::-1] for xa, xb in cuts(x0, x1)]


def outlined(d, xy, text, fill, f, anchor="mm"):
    d.text(tuple(xy), text, fill=fill, font=f, anchor=anchor, stroke_width=3, stroke_fill=(0, 0, 0))


def arm_rulers(v, d, f, big, leg):
    """Each arm's ruler, across it SET_BACK m outside its throat, with its name on the outer side."""
    for a in leg["arms"]:
        o = a["o"] - a["in"] * SET_BACK
        n = int(math.ceil(a["half"]))
        q = v.px([o - a["r"] * n, o + a["r"] * n])
        d.line([tuple(q[0]), tuple(q[1])], fill=CYAN)
        for m in range(-n, n + 1):
            k = 0.7 if m % 5 == 0 else 0.35
            t = v.px([o + a["r"] * m, o + a["r"] * m - a["in"] * k])
            d.line([tuple(t[0]), tuple(t[1])], fill=CYAN, width=2 if m % 5 == 0 else 1)
            if m % 5 == 0:
                outlined(d, v.px(o + a["r"] * m - a["in"] * 1.4)[0], str(m), CYAN, f)
        # (the way in, 1 m a tick, at the ruler's right end: how far on a stop line or a zebra lies)
        e = o + a["r"] * n
        q = v.px([e, e + a["in"] * 10])
        d.line([tuple(q[0]), tuple(q[1])], fill=CYAN)
        for m in range(1, 11):
            t = v.px([e + a["in"] * m, e + a["in"] * m - a["r"] * (0.7 if m % 5 == 0 else 0.35)])
            d.line([tuple(t[0]), tuple(t[1])], fill=CYAN)
            if m % 5 == 0:
                outlined(d, v.px(e + a["in"] * m + a["r"] * 0.9)[0], str(m), CYAN, f)
        outlined(d, v.px(o - a["in"] * 4.0)[0], a["name"], CYAN, big)


def arrow_head(d, p, q, fill, size=9):
    v = np.asarray(q, float) - p
    v /= np.hypot(*v) or 1
    r = np.array([-v[1], v[0]])
    d.polygon([tuple(q + v * size), tuple(q - r * size * 0.55), tuple(q + r * size * 0.55)], fill=fill)


def groups_of(paths, most=PATHS):
    """The paths in the pictures' groups: an entering arm's together, small arms' joined, a large one's cut."""
    by = defaultdict(list)
    for p in paths:
        by[p["from"]].append(p)
    out = []
    for arm in sorted(by):
        got = by[arm]
        if out and len(out[-1]) + len(got) <= most:
            out[-1] += got
        else:
            out += [got[i:i + most] for i in range(0, len(got), most)]
    return out


class Drawer:
    """What the pictures lay over the photo, each kind in a tree: the survey's kerbs, the tracks, the stop lines."""

    def __init__(self, city, photo, other=None):
        from PIL import Image
        self.Image = Image
        self.city, self.photo, self.other = city, photo, other
        Z = city.load("city.zps.json")
        self.kerbs = np.asarray([shapely.LineString(np.asarray(ln[3:], float).reshape(-1, 3)[:, :2]) for ln in Z["lines"]
                                 if ln[0] in KERBS and ln[2] > 1], dtype=object)
        self.kerb_tree = shapely.STRtree(self.kerbs)
        self.track = np.asarray([shapely.LineString(p) for p in city.tracks.values()], dtype=object)
        self.track_tree = shapely.STRtree(self.track)

    def lines(self, v, d, lines, tree, fill, width=1):
        box = shapely.box(v.c[0] + v.x0, v.c[1] + v.y0, v.c[0] + v.x1, v.c[1] + v.y1)
        for i in tree.query(box, predicate="intersects").tolist():
            got = shapely.intersection(lines[i], box)
            for g in getattr(got, "geoms", [got]):
                q = shapely.get_coordinates(g)
                if len(q) > 1:
                    d.line([tuple(p) for p in v.px(q)], fill=fill, width=width)

    def plain(self, n, leg, box):
        """[(name, image)]: the junction as the photo has it, with the arms' names and rulers."""
        import lane_reading
        big = lane_reading.font(30)
        scale, parts = boxes(box)
        out = []
        for name, b, sc in [("", box, scale)] + [(f".part-{i + 1}", b, SIDE_PX / PART) for i, b in enumerate(parts)]:
            v = View(self.photo, leg["centre"], b, sc)
            if v.a is None:
                return None
            share = v.shaded()
            shots = [(name, v.lifted(), " (shade lifted)") if share > SHADE_SHARE else (name, None, "")]
            w = View(self.other, leg["centre"], b, sc) if self.other and not name and share > DEEP_SHARE else None
            if w is not None and w.a is not None:
                shots.append((".summer", w.a, " (August 2026: newer paint, trees in leaf)"))
            for nm, a, say in shots:
                im, d, f = v.sheet(f"{n}{nm}{say}", a)
                arm_rulers(v, d, f, big, leg)
                out.append((nm, im))
        close = [arm_close(self.photo, arm) for arm in leg["arms"]]
        if any(c is None for c in close):
            return None
        rows, each = rows_of([c.width for c in close], SHEET), max(1, int(SHEET // close[0].height))
        for k in range(0, len(rows), each):
            part = rows[k:k + each]
            im = self.Image.new("RGB", (max(sum(close[i].width for i in r) for r in part), sum(close[r[0]].height for r in part)), (20, 20, 20))
            for j, r in enumerate(part):
                x = 0
                for i in r:
                    im.paste(close[i], (x, j * close[0].height))
                    x += close[i].width
            out.append((f".arms-{k // each + 1}", im))
        return out

    def build(self, n, leg, box):
        """[(name, image)]: the build over the photo, PATHS paths a picture, framed to them."""
        import lane_reading
        city, out = self.city, []
        big = lane_reading.font(22)
        c = np.asarray(leg["centre"])
        for g, group in enumerate(groups_of(leg["paths"])):
            pts = {p["no"]: city.path(p["k"]) for p in group}
            got = [q for q in pts.values() if q is not None]
            if not got:
                continue
            al = np.concatenate(got) - c
            lo, hi = al.min(axis=0) - 5, al.max(axis=0) + 5
            mid, half = (lo + hi) / 2, np.maximum((hi - lo) / 2, 17.0)
            b = (*(mid - half), *(mid + half))
            v = View(self.photo, c, b, min(SCALE + 6, SIDE_PX / float(2 * half.max())))
            if v.a is None:
                return None
            im, d, f = v.sheet(f"{n}.build-{g + 1}: paths " + ", ".join(str(p["no"]) for p in group), v.lifted() if v.shaded() > SHADE_SHARE else None)
            self.lines(v, d, self.kerbs, self.kerb_tree, KERB)
            self.lines(v, d, self.track, self.track_tree, TRACK)
            for arm in leg["arms"]:
                for _, ln, way, _ in arm["lanes"]:
                    q = city.span(ln)
                    if way != "out":
                        for l2, mm in ((ln, mm) for mm in city.stop_of.get(ln, ())):
                            self.stop(v, d, l2, mm)
                    d.line([tuple(p) for p in v.px(q)], fill=CYAN)
                outlined(d, np.clip(v.px(arm["o"] - arm["in"] * 3)[0], RULER + 14, [RULER + v.w - 14, RULER + v.h - 14]), arm["name"], CYAN, big)
            used = []
            for i, p in enumerate(group):
                q = pts[p["no"]]
                if q is None:
                    continue
                col = PATH_COLOURS[i % len(PATH_COLOURS)]
                x = v.px(q)
                d.line([tuple(t) for t in x], fill=col, width=2)
                arrow_head(d, x[-3], x[-1], col)
                s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(x, axis=0).T))])
                best = None
                for share in (0.5, 0.38, 0.62, 0.28, 0.72, 0.18, 0.82, 0.1):
                    at = np.array([np.interp(s[-1] * share, s, x[:, 0]), np.interp(s[-1] * share, s, x[:, 1])])
                    room = min([np.hypot(*(at - u)) for u in used] or [99])
                    if best is None or room > best[0] + 1:
                        best = (room, at)
                    if room > 24:
                        break
                used.append(best[1])
                outlined(d, best[1], str(p["no"]), col, lane_reading.font(17))
            out.append((f".build-{g + 1}", im))
        return out

    def stop(self, v, d, ln, mm):
        """The build's stop line across a lane."""
        city = self.city
        e, m = city.L["edge"][ln], mm / 1000
        q = city.span(ln)
        p = q[-1] if city.L["dir"][ln] > 0 else q[0]
        t = cl.tangent(city.P[e], cl.along(city.P[e]), m)
        r = np.array([t[1], -t[0]]) * 1.5
        x = v.px([p - r, p + r])
        d.line([tuple(x[0]), tuple(x[1])], fill=STOP, width=3)


def frame_of(leg):
    x0, y0, x1, y1 = leg["hull"].bounds
    c = leg["centre"]
    return (x0 - c[0] - MARGIN, y0 - c[1] - MARGIN, x1 - c[0] + MARGIN, y1 - c[1] + MARGIN)


def pictures(city, doc, only, fetch=False, out=OUT, log=print):
    import lane_marks
    photo = lane_marks.Photo(flight=doc.get("flight", "leafoff"), fetch=fetch, log=log)
    other = lane_marks.Photo(flight="summer", fetch=fetch, log=log)
    # (one with its legend is drawn; to draw it again, take its files away)
    only = {n for n in only if not (os.path.exists(os.path.join(out, f"{n:04d}.json")) and any(".arms" in p for p in legend_of(n, out)["plain"]))}
    drawer, by_end = Drawer(city, photo, other), city.by_end()
    recs = {r["id"]: r for r in city.junctions}
    os.makedirs(out, exist_ok=True)
    done, missing, shots = 0, [], 0
    for j in doc["junctions"]:
        if j["n"] not in only:
            continue
        leg = legend(city, recs[j["rec"]], by_end)
        box = frame_of(leg)
        a, b = drawer.plain(j["n"], leg, box), drawer.build(j["n"], leg, box)
        if a is None or b is None:
            missing.append(j["n"])
            continue
        for old in glob.glob(os.path.join(out, f"{j['n']:04d}.*")):
            os.remove(old)
        for name, im in a + b:
            im.save(os.path.join(out, f"{j['n']:04d}{name}.jpg"), quality=90)
        save(os.path.join(out, f"{j['n']:04d}.json"), told(j, leg, [n for n, _ in a], [n for n, _ in b]))
        done, shots = done + 1, shots + len(a) + len(b)
        if done % 25 == 0:
            log(f"{done} of {len(only)} junctions drawn")
    log(f"{done} junctions, {shots} pictures in {out}; tiles fetched {photo.asked} leaf-off, {other.asked} summer"
        + (f"; a tile missing at {missing} (--fetch)" if missing else ""))
    return missing


ALONE = (10.0, 38.0, 31.0, 1560)   # m into the junction, m out of it, px a metre at the most and px wide at the most, of an arm shown alone


def arms_alone(which, fetch=False, out=OUT, log=print, photos=None):
    """Pictures of single arms ([(junction, arm)]) for a second reading: from its last ALONE m, turned as in the sheets, the leaf-off
    flight and the summer's side by side in arms/NNNNX.jpg; one too wide for that has a file a flight. One drawn already is
    left, so a stopped run goes on where it was. A flight without its tile is left out and named."""
    import lane_marks
    from PIL import Image
    photos = photos or {f: lane_marks.Photo(flight=f, fetch=fetch, log=log) for f in ("leafoff", "summer")}
    folder, done, lacking = os.path.join(out, "arms"), 0, []
    os.makedirs(folder, exist_ok=True)
    for at, (n, name) in enumerate(which):
        path = os.path.join(folder, f"{n:04d}{name}")
        if glob.glob(path + ".*jpg"):
            continue
        a = legend_of(n, out)["arms"][name]
        way = np.asarray(a["in"], float)
        arm = {"o": np.asarray(a["o"], float), "in": way, "r": np.array([way[1], -way[0]]), "half": a["half"], "name": name}
        wide = 2 * min(a["half"] + 2.5, 22.0)
        beside = wide * 2 * ALONE[2] <= ALONE[3]
        scale = min(ALONE[2], ALONE[3] / wide)
        got = {f: im for f, im in ((f, arm_close(p, arm, (*ALONE[:2], scale, ALONE[3]))) for f, p in photos.items()) if im}
        lacking += [f"{n}{name} {f}" for f in photos if f not in got]
        if beside and len(got) == 2:
            one, two = got.values()
            im = Image.new("RGB", (one.width + two.width + 6, one.height), (255, 225, 0))
            im.paste(one, (0, 0))
            im.paste(two, (one.width + 6, 0))
            got = {"both": im}
        for f, im in got.items():
            with replacing(f"{path}.{f}.jpg" if f != "both" else path + ".jpg", "wb") as g:
                im.save(g, "JPEG", quality=92)
        done += 1
        if done % 50 == 0:
            log(f"{at + 1} of {len(which)} arms; tiles fetched {photos['summer'].asked}", flush=True)
    log(f"{done} arms drawn of {len(which)} asked for; a flight without its tile: {lacking or 'none'}")


def told(j, leg, plain, build):
    """What a reader is told of a junction besides its pictures, and what `problems` and `gather` need of it."""
    return {"n": j["n"], "id": j["id"], "centre": leg["centre"],
            "plain": [f"{j['n']:04d}{x}.jpg" for x in plain], "build": [f"{j['n']:04d}{x}.jpg" for x in build],
            "arms": {a["name"]: {"half": round(a["half"], 1), "o": np.round(a["o"], 2).tolist(), "in": np.round(a["in"], 4).tolist()} for a in leg["arms"]},
            "paths": [[p["no"], p["from"], p["lane"], p["to"], p["into"]] for p in leg["paths"]],
            "k": [p["k"] for p in leg["paths"]]}


def ranged(text):
    out = set()
    for x in text.split(","):
        a, _, b = x.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the readings

QUALITY = ("clear", "partly", "unreadable")
KINDS = ("drive", "bus", "rails", "tram", "cycle", "parking", "shoulder", "median", "platform")
DRIVEN = ("drive", "bus", "rails")
AUGUST = "2026-08-12/13"   # the summer flight
COMPARED = "august: same or changed, by reader"   # of draws.json
SHUT = 2.5           # m: a strip no car drives that is as wide as a lane
WAYS = ("in", "out", "both", "-", "?")   # "?": a lane whose way is not seen
BASIS = ("paint", "kerb", "cars", "rails", "guess")
ARROWS = ("left", "through", "right", "left+through", "through+right", "left+right", "all", "none", "?")
ISLANDS = ("refuge", "traffic", "green", "platform")
MOVE_BASIS = ("arrow", "line", "cars", "shape")
NEVER = ("arrow", "line", "one-way", "island")
FAULTS = ("kerb", "corner", "island", "platform", "oncoming", "tram", "kink", "s-bend", "wide", "tight", "lane", "forbidden", "other")
# (the maintainer's three classes of #1505)
CLASSES = {"kerb": "through a kerb", "corner": "through a kerb", "island": "through an obstacle", "platform": "through an obstacle",
           "kink": "unnatural shape", "s-bend": "unnatural shape", "wide": "unnatural shape", "tight": "unnatural shape"}
LANE_MIN, LANE_MAX = 2.0, 7.0    # m: a car lane narrower or wider than this is refused
PAST = 4.0                       # m past a ruler's end a strip may reach


def number(*v):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v)


def lanes_read(arm, way):
    """An arm's driven strips of a way ("in", "out"), each from its driver's left."""
    got = [s for s in arm.get("strips", ()) if s[0] in DRIVEN and s[1] in (way, "both")]
    return got if way == "in" else got[::-1]


def arm_problems(name, a, half):
    out, last = [], None
    if a.get("q") not in QUALITY:
        out.append(f"{name}: q {a.get('q')!r}")
    if not a.get("strips") and a.get("q") != "unreadable":
        out.append(f"{name}: no strips")
    for s in a.get("strips", ()):
        if not (isinstance(s, list) and len(s) == 6 and s[0] in KINDS and s[1] in WAYS and number(s[2], s[3]) and s[2] < s[3] and s[4] in BASIS):
            out.append(f"{name}: strip {s}")
            continue
        inward = s[0] in DRIVEN and s[1] in ("in", "both")
        if (s[5] not in ARROWS) if inward else s[5] != "":
            out.append(f"{name}: arrow {s[5]!r} of {s[:2]}")
        if s[0] in DRIVEN and (s[1] == "-" or not LANE_MIN <= s[3] - s[2] <= LANE_MAX):
            out.append(f"{name}: a lane of {s[3] - s[2]:.1f} m, way {s[1]}")
        if s[2] < -half - PAST or s[3] > half + PAST:
            out.append(f"{name}: strip {s[:4]} past the ruler ({half} m either way)")
        if last is not None and abs(s[2] - last) > 0.35:
            out.append(f"{name}: strip {s[:4]} does not begin where the last ends ({last})")
        last = s[3]
    for x in a.get("stop", ()):
        if not (isinstance(x, list) and len(x) == 3 and number(*x) and x[0] < x[1]):
            out.append(f"{name}: stop line {x}")
    for x in a.get("zebra", ()):
        if not (isinstance(x, list) and len(x) == 4 and number(*x) and x[0] < x[1] and x[2] < x[3]):
            out.append(f"{name}: zebra {x}")
    if a.get("signal") not in (0, 1):
        out.append(f"{name}: signal {a.get('signal')!r}")
    return out


def problems(r, leg):
    """What is wrong with one junction's record against its legend (NNNN.json), as sentences; [] when it holds."""
    out = []
    if r.get("quality") not in QUALITY:
        out.append(f"quality {r.get('quality')!r}")
    arms = r.get("arms") or {}
    if set(arms) != set(leg["arms"]):
        out.append(f"arms {sorted(arms)}, the picture has {sorted(leg['arms'])}")
    known = {k: v for k, v in arms.items() if k in leg["arms"]}
    for k, a in known.items():
        out += arm_problems(k, a, leg["arms"][k]["half"])
    n_in = {k: len(lanes_read(a, "in")) for k, a in known.items()}
    n_out = {k: len(lanes_read(a, "out")) for k, a in known.items()}
    pairs = set()
    for m in r.get("moves", ()):
        if not (isinstance(m, list) and len(m) == 5 and m[0] in n_in and m[2] in n_in and number(m[1], m[3]) and m[4] in MOVE_BASIS):
            out.append(f"move {m}")
        elif not 1 <= m[1] <= n_in[m[0]]:
            out.append(f"move {m}: arm {m[0]} has {n_in[m[0]]} lanes in")
        elif not (0 <= m[3] <= n_out[m[2]] and n_out[m[2]]):
            out.append(f"move {m}: arm {m[2]} has {n_out[m[2]]} lanes out")
        else:
            pairs.add((m[0], m[2]))
    for m in r.get("never", ()):
        if not (isinstance(m, list) and len(m) == 3 and m[0] in arms and m[1] in arms and m[2] in NEVER):
            out.append(f"never {m}")
        elif (m[0], m[1]) in pairs:
            out.append(f"never {m}: a move drives it")
    numbers = {str(p[0]) for p in leg["paths"]}
    paths = r.get("paths") or {}
    if set(paths) != numbers:
        out.append(f"paths missing {sorted(numbers - set(paths), key=int)}, not in the pictures {sorted(set(paths) - numbers)}")
    for k, faults in paths.items():
        if faults == "?":     # (not judged)
            continue
        for x in faults if isinstance(faults, list) else [faults]:
            if not (isinstance(x, list) and len(x) == 3 and x[0] in FAULTS and number(x[1], x[2])):
                out.append(f"path {k}: {x}")
    for m in r.get("missing", ()):
        if not (isinstance(m, list) and len(m) == 3 and (m[0], m[2]) in pairs):
            out.append(f"missing {m}: no such move")
    for x in r.get("withdrawn", ()):
        if not (isinstance(x, str) and all(a in arms for a in x.split("-")) and len(x.split("-")) < 3):
            out.append(f"withdrawn {x!r}: an arm, or a way as A-C")
    if not set(r.get("works", ())) <= set(arms):
        out.append(f"works {r['works']}: arms")
    for k, x in r.get("again", {}).items():
        if k not in known or len(x["arrows"]) != n_in[k] or not set(x["arrows"]) <= set(ARROWS):
            out.append(f"again {k}: arrows {x['arrows']}")
        if not all(b in arms and b != k and v[0] in ("open", "closed", "?") and (v[0] != "closed" or v[1] in NEVER) for b, v in [*x["ways"].items(), *x.get("third", {}).items()]):
            out.append(f"again {k}: ways {x['ways']}")
        if not all(any([s[2], s[3]] == u for s in arms[k]["strips"]) for u in x.get("unseen", ())):
            out.append(f"again {k}: no strip {x['unseen']}")
    for x in r.get("islands", ()):
        if not (isinstance(x, list) and len(x) == 5 and number(*x[:4]) and x[0] <= x[2] and x[1] <= x[3] and x[4] in ISLANDS):
            out.append(f"island {x}")
    return out


HID = ("", "unpainted", "shade", "crowns", "bridge", "cars", "works", "blur")   # what leaves a lane of an arm read alone a guess
BY = ("leafoff", "summer", "both")


def alone_problems(x, out=OUT):
    """What is wrong with one arm's record of a second reading (`arms_alone`'s pictures), as sentences."""
    try:
        half = legend_of(x["n"], out)["arms"][x["arm"]]["half"]
    except (KeyError, TypeError, ValueError, OSError):
        return [f"no arm {x.get('n')}{x.get('arm')}"]
    bad = arm_problems(x["arm"], x, half)
    unsure = x.get("q") == "unreadable" or any(s[4] == "guess" for s in x.get("strips", ()) if len(s) == 6 and s[0] in DRIVEN)
    if x.get("hid") not in HID or unsure != bool(x["hid"]):
        bad.append(f"{x['arm']}: hid {x.get('hid')!r}" + (" with a lane by guess or none read" if unsure else " and every lane seen"))
    if x.get("q") == "unreadable" and x.get("strips"):
        bad.append(f"{x['arm']}: unreadable, with strips")
    if x.get("by") not in BY:
        bad.append(f"{x['arm']}: by {x.get('by')!r}")
    if x.get("works", 0) not in (0, 1):
        bad.append(f"{x['arm']}: works {x['works']!r}")
    return bad


def alone(name, out=OUT):
    """{(junction, arm): record} of a reader's second readings, arms/read/<name>-<batch>.json, and what was refused."""
    got, refused = {}, {}
    for path in sorted(glob.glob(os.path.join(out, "arms", "read", f"{name}-*.json"))):
        with open(path, encoding="utf-8") as f:
            for x in json.load(f)["arms"]:
                bad = alone_problems(x, out)
                (refused if bad else got)[(x["n"], x["arm"])] = bad or x
    return got, refused


def legend_of(n, out=OUT):
    with open(os.path.join(out, f"{n:04d}.json"), encoding="utf-8") as f:
        return json.load(f)


def reader(name, out=OUT):
    """{junction: record} of a reader's files, and what each was refused for (`problems`)."""
    got, refused = {}, {}
    for path in sorted(glob.glob(os.path.join(out, "read", f"{name}-*.json"))):
        with open(path, encoding="utf-8") as f:
            for r in json.load(f)["junctions"]:
                bad = problems(r, legend_of(r["n"], out))
                (refused if bad else got)[r["n"]] = bad or r
    return got, refused


def turn_kind(leg, a, b):
    """"left", "through", "right" of the way from arm a to arm b, by the arms' directions."""
    u, w = np.asarray(leg["arms"][a]["in"]), -np.asarray(leg["arms"][b]["in"])
    ang = math.degrees(math.atan2(u[0] * w[1] - u[1] * w[0], u @ w))
    return "through" if abs(ang) <= 35 else "left" if ang > 0 else "right"


def fields(r, leg):
    """A record as the fields two readers are held to: {field: {key: value}}; a key one of them lacks is a difference."""
    F = defaultdict(dict)
    for k, a in r["arms"].items():
        if a["q"] == "unreadable" or any(s[0] in DRIVEN and s[1] == "?" for s in a["strips"]):
            F["arm read"][k] = False
            continue
        F["arm read"][k] = True
        for way in ("in", "out"):
            got = lanes_read(a, way)
            F[f"lanes {way}"][k] = len(got)
            if way == "in":
                F["arrows"][k] = [s[5] for s in got]
            F["lane places"][k + way] = [round((s[2] + s[3]) / 2, 2) for s in got]
        F["bus lane"][k] = sum(s[0] == "bus" for s in a["strips"])
        F["cycle strip"][k] = sum(s[0] == "cycle" for s in a["strips"])
        F["tracks under the ruler"][k] = any(s[0] in ("tram", "rails") for s in a["strips"])
        F["stop line"][k] = bool(a.get("stop"))
        F["zebra"][k] = bool(a.get("zebra"))
        F["signal seen"][k] = a.get("signal")
        if a.get("stop"):
            F["stop line's place"][k] = float(np.mean([x[2] for x in a["stop"]]))
    pairs = {(m[0], m[2]) for m in r["moves"]}
    for a in r["arms"]:
        for b in r["arms"]:
            if a != b and F["arm read"][a] and F["arm read"][b]:
                F["way allowed"][a + b] = (a, b) in pairs
                if (a, b) in pairs:
                    F["from which lanes"][a + b] = sorted({m[1] for m in r["moves"] if (m[0], m[2]) == (a, b)})
                    if turn_kind(leg, a, b) == "left":
                        lanes = F["from which lanes"][a + b]
                        F["left turn's own lane"][a + b] = all(not any(m[0] == a and m[1] == x and m[2] != b for m in r["moves"]) for x in lanes)
    for k, faults in r["paths"].items():
        if faults == "?":
            continue
        names = {x[0] for x in faults}
        F["path right"][k] = not names
        for cls in sorted(set(CLASSES.values())):
            F["path " + cls][k] = any(CLASSES.get(x) == cls for x in names)
        F["path forbidden"][k] = "forbidden" in names
        F["path on the wrong lane"][k] = "lane" in names
    return F


def same(field, x, y):
    if field == "lane places":
        return len(x) == len(y) and all(abs(a - b) <= 0.5 for a, b in zip(x, y))
    if field == "stop line's place":
        return abs(x - y) <= 1.0
    if field == "arrows":
        return len(x) == len(y) and all(a == b or "?" in (a, b) for a, b in zip(x, y))
    return x == y


def agree(one, two, legs, log=print):
    """Two readers' records of the same junctions, field by field: {field: {"n", "same", "one", "two", "both"}} (one, two,
    both: how many each says yes to, where the field is a yes or no: agreement on a rare thing is read there)."""
    T, off = {}, defaultdict(list)
    for n in sorted(set(one) & set(two)):
        A, B = fields(one[n], legs[n]), fields(two[n], legs[n])
        for f in sorted(set(A) | set(B)):
            t = T.setdefault(f, Counter())
            for k in sorted(set(A[f]) & set(B[f])):
                x, y = A[f][k], B[f][k]
                t["n"] += 1
                ok = same(f, x, y)
                t["same"] += ok
                if isinstance(x, bool):
                    t["one"] += x
                    t["two"] += y
                    t["both"] += x and y
                if not ok:
                    off[f].append((n, k, x, y))
    for f, t in T.items():
        log(f"{f:28} {t['same']:5} of {t['n']:5}  {100 * t['same'] / max(1, t['n']):5.1f} %"
            + (f"   yes: {t['one']} / {t['two']}, both {t['both']}" if t["one"] or t["two"] else ""))
    return T, off


def against(read, legs, faults, log=print):
    """A reader's verdicts of the build's paths against the survey's check of the same paths (--faults' file): per class
    how many both, only the reader and only the check fault, and those two lists' [junction, path, place]. The two know
    nothing of each other: where they differ one of them is wrong."""
    classes = {"an obstacle": ({"kerb", "corner", "island", "platform"}, set(jp.OBSTACLES)),
               "a shape": ({k for k, v in CLASSES.items() if v == "unnatural shape"}, set(jp.SHAPES))}
    out = {}
    for name, (words, kinds) in classes.items():
        n, only = Counter(), {"the reader": [], "the check": []}
        for j, r in sorted(read.items()):
            for no, k in zip((str(p[0]) for p in legs[j]["paths"]), legs[j]["k"]):
                if r["paths"][no] == "?":
                    n["not judged"] += 1
                    continue
                a = [x for x in r["paths"][no] if x[0] in words]
                b = {x: v for x, v in faults.get(str(k), {}).items() if x in kinds}
                n["both" if a and b else "the reader" if a else "the check" if b else "neither"] += 1
                if a and not b:
                    only["the reader"].append([j, no, *a[0]])
                elif b and not a:
                    c = legs[j]["centre"]
                    only["the check"].append([j, no, *((x, round(v[0] - c[0], 1), round(v[1] - c[1], 1)) for x, v in b.items())])
        out[name] = {"n": dict(n), "only": only}
        log(f"{name}: both {n['both']}, the reader alone {n['the reader']}, the check alone {n['the check']}, neither {n['neither']}")
    return out


# ---------------------------------------------------------------------------------------------------------------------
# where a junction meets its streets

SEAM_OUT = (0.0, 5.0, 10.0)   # m outside an arm's ruler its street's reading (tools/street_reading.py) is asked for, the first that shows the street
SEAM = 0.7                    # m a lane's middle may lie beside the other side's and still be the same lane


def crossing(q, o, way, r):
    """Where the line q crosses the ruler at o (r along it), in m along the ruler; q's nearer end where it stops short."""
    u, v = (q - o) @ way, (q - o) @ r
    at = np.flatnonzero(np.diff(np.sign(u)) != 0)
    if len(at):
        i = at[np.argmin(np.abs(v[at]))]
        f = u[i] / (u[i] - u[i + 1])
        return float(v[i] + f * (v[i + 1] - v[i]))
    return float(v[np.argmin(np.abs(u))])


def meets(street, junction, off=SEAM):
    """How the lanes of one way across an arm agree, each side its lanes' middles from low to high: None, "count" or
    "place"."""
    if len(street) != len(junction):
        return "count"
    return "place" if any(abs(a - b) > off for a, b in zip(sorted(street), sorted(junction))) else None


def seams(city, plan, streets, read=None, log=print):
    """Each arm of the plan's junctions held to its street: the lanes the build brings to the junction, the lanes its
    street was read to have there (`streets`: carriageway.Read), and the lanes the junction's own reader saw (`read`).
    {"n": counts, "off": [[junction, arm, way, who against whom, "count" / "place", one, other, x, y]]}."""
    recs, by_end = {r["id"]: r for r in city.junctions}, city.by_end()
    n, off = Counter(), []
    for j in plan["junctions"]:
        leg = legend(city, recs[j["rec"]], by_end)
        for arm in leg["arms"]:
            o = arm["o"] - arm["in"] * SET_BACK
            build = {"in": [], "out": []}
            for _, ln, way, _ in arm["lanes"]:
                m = crossing(city.span(ln), o, arm["in"], arm["r"])
                for w in (("in", "out") if way == "both" else (way,)):
                    build[w].append(m)
            sides = {"the build": build}
            for back in SEAM_OUT:
                at = o - arm["in"] * back
                got = streets.at(*at, *arm["r"], -arm["half"], arm["half"])
                if got and any(s[0] in DRIVEN and -arm["half"] <= (s[2] + s[3]) / 2 <= arm["half"] for s in got[0]):
                    lanes = [s for s in got[0] if s[0] in DRIVEN and -arm["half"] <= (s[2] + s[3]) / 2 <= arm["half"]]
                    # (one lane alone is a street of one lane: the way is OSM's to say, as in the division)
                    one = len(lanes) == 1
                    sides["the street's reading"] = {w: [(s[2] + s[3]) / 2 for s in lanes if (build[w] if one else s[1] == d)]
                                                     for w, d in (("in", 1), ("out", -1))}
                    break
            a = read and read.get(j["n"], {}).get("arms", {}).get(arm["name"])
            if a and a["q"] != "unreadable" and not any(s[0] in DRIVEN and s[1] == "?" for s in a["strips"]):
                sides["the junction's reading"] = {w: [(s[2] + s[3]) / 2 for s in lanes_read(a, w)] for w in ("in", "out")}
            n["arms"] += 1
            names = list(sides)
            for i, one in enumerate(names):
                for two in names[i + 1:]:
                    pair = f"{one} and {two}"
                    n[pair + ": arms"] += 1
                    bad = [(w, meets(sides[one][w], sides[two][w])) for w in ("in", "out")]
                    n[pair + ": the same lanes"] += not any(b for _, b in bad)
                    for w, b in bad:
                        if b:
                            n[f"{pair}: another {b}, {w}"] += 1
                            off.append([j["n"], arm["name"], w, pair, b, *([round(x, 1) for x in sorted(sides[k][w])] for k in (one, two)),
                                        *np.round(o, 1).tolist()])
            if len(names) == 3:
                n["arms with all three"] += 1
                b, st, ju = (sides[k] for k in names)
                fit = {k: not any(meets(x[w], y[w]) for w in ("in", "out")) for k, x, y in (("b-s", b, st), ("s-j", st, ju), ("b-j", b, ju))}
                n["both readings against the build"] += fit["s-j"] and not fit["b-s"]
                n["the street's reading alone"] += fit["b-j"] and not fit["s-j"]
                n["the junction's reading alone"] += fit["b-s"] and not fit["s-j"]
    log(json.dumps(dict(sorted(n.items())), ensure_ascii=False, indent=1))
    return {"n": dict(n), "off": off}


def checked(path, out=OUT, log=print, first=False):
    """A reader's file held to `problems`; first: its records' first part only, before the build is looked at."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    bad = 0
    if "arms" in doc:      # (arms read alone, `arms_alone`)
        for x in doc["arms"]:
            got = alone_problems(x, out)
            bad += bool(got)
            for y in got:
                log(f"{x.get('n')}: {y}")
        log(f"{len(doc['arms'])} arms, {bad} with something wrong")
        return bad
    for r in doc["junctions"]:
        leg = legend_of(r["n"], out)
        got = problems({**r, "paths": {}, "missing": []}, {**leg, "paths": []}) if first else problems(r, leg)
        bad += bool(got)
        for x in got:
            log(f"{r['n']}: {x}")
    log(f"{len(doc['junctions'])} records, {bad} with something wrong")
    return bad


def lefts(doc, plan, log=print):
    """The table #33 asks for (street signals): a row an arm of each junction read that a car comes in by, as tab-separated text: the
    junction's place (x,y in the city's m) and tram lines, the arm's place and its cars' heading, its lanes in, the arms a left
    turn leads to, how many of the lanes in are a guess (no paint, kerb, rails or cars seen), whether every lane of that turn is its own ("" not known), whether a painted arrow says so, its stop line (m further in than
    the ruler, "" none seen), a zebra over it, a signal's mast or shadow seen (0 says only that none was seen)."""
    lines = {j["id"]: j["lines"] for j in plan["junctions"]}
    head = ["junction", "lines", "arm", "x", "y", "heading", "lanes in", "by guess", "arrows", "left to", "left's own lane", "left by an arrow", "stop line",
            "zebra", "signal seen", "quality"]
    rows, n = ["\t".join(head)], Counter()
    for j in doc["junctions"]:
        leg = {"arms": j["frames"]}
        for k, a in sorted(j["arms"].items()):
            came = lanes_read(a, "in")
            if a["q"] == "unreadable" or not came:
                continue
            mine = [m for m in j["moves"] if m[0] == k]
            left = sorted({m[2] for m in mine if turn_kind(leg, k, m[2]) == "left"})
            of = {m[1] for m in mine if m[2] in left}
            if 0 in of:
                # (the lanes were counted anew since the ways were read: only an arrow for left alone still says it)
                own = arrow = any(s[5] == "left" for s in came)
                n["whose left turn's lane is not known"] += not own
            else:
                own = bool(of) and not any(m[1] in of and m[2] not in left for m in mine)
                arrow = bool(of) and all("left" in came[i - 1][5] for i in of)
            f = j["frames"][k]
            n["arms cars come in by"] += 1
            n["with a left turn"] += bool(left)
            n["whose left turn has a lane of its own"] += own
            n["of them by a painted arrow"] += own and arrow
            n["with a stop line"] += bool(a.get("stop"))
            n["where a signal was seen"] += a.get("signal") == 1
            rows.append("\t".join(str(v) for v in (
                j["id"], ",".join(lines.get(j["id"], ())), k, *f["o"], round(math.degrees(math.atan2(f["in"][0], f["in"][1])) % 360), len(came), sum(s[4] == "guess" for s in came),
                "|".join(s[5] for s in came), ",".join(left), "" if 0 in of and not own else int(own), int(arrow), a["stop"][0][2] if a.get("stop") else "",
                int(bool(a.get("zebra"))), a.get("signal"), a["q"])))
    log(json.dumps(dict(n), ensure_ascii=False))
    return "\n".join(rows) + "\n", dict(n)


PACKED = ("plan.json", "draws.json", "works.json")


def pack(out=OUT, path=READERS, log=print):
    """The readers' files, the legends they were read by, the plan and the draws, in one file."""
    doc = {"read": {}, "legend": {}, "files": {}, "arms": {}}
    for p in sorted(glob.glob(os.path.join(out, "arms", "read", "*.json"))):
        with open(p, encoding="utf-8") as f:
            doc["arms"][os.path.basename(p)] = json.load(f)
    for p in sorted(glob.glob(os.path.join(out, "read", "*.json"))):
        with open(p, encoding="utf-8") as f:
            doc["read"][os.path.basename(p)] = got = json.load(f)
        for r in got["junctions"]:
            doc["legend"].setdefault(str(r["n"]), legend_of(r["n"], out))
    for name in PACKED:
        if os.path.exists(os.path.join(out, name)):
            with open(os.path.join(out, name), encoding="utf-8") as f:
                doc["files"][name] = json.load(f)
    squeezed(path, doc)
    log(f"{len(doc['read'])} files, {len(doc['legend'])} junctions: {os.path.relpath(path, ROOT)}, {os.path.getsize(path)} bytes")


def squeezed(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    with replacing(path, "wb") as f:
        f.write(gzip.compress(body, 9, mtime=0))


def unpack(out=OUT, path=READERS, log=print):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        doc = json.load(f)
    for name, got in doc["read"].items():
        save(os.path.join(out, "read", name), got)
    for name, got in doc.get("arms", {}).items():
        save(os.path.join(out, "arms", "read", name), got)
    for n, leg in doc["legend"].items():
        save(os.path.join(out, f"{int(n):04d}.json"), leg)
    for name, got in doc["files"].items():
        save(os.path.join(out, name), got)
    log(f"{len(doc['read'])} files, {len(doc['legend'])} junctions into {out}")


def stood_by(r):
    """A record without what its reader takes back after the build's picture (`withdrawn`: an arm, or a way "A-C"): the first
    part stays as it was read in the readers' file, but nothing is built from what its own reader no longer holds."""
    gone = set(r.get("withdrawn", ()))
    if not gone:
        return r
    kept = lambda a, b: not {a, b, f"{a}-{b}"} & gone  # noqa: E731
    return {**r, "arms": {k: {"q": "unreadable", "note": "withdrawn by its reader"} if k in gone else a for k, a in r["arms"].items()},
            "moves": [m for m in r.get("moves", ()) if kept(m[0], m[2])], "never": [m for m in r.get("never", ()) if kept(m[0], m[1])],
            "missing": [m for m in r.get("missing", ()) if kept(m[0], m[2])]}


def looked_again(r):
    """A record with what a second reader saw who was asked about some of its arms alone, on enlarged pictures of two flights and
    without the first answer (`again`: {arm: {"arrows": a word a lane in, "ways": {other arm: [open, closed or ?, why]}, "note"}}).
    An arrow the first did not see is filled in, one they read otherwise is not known (`?`). A way the first gives as closed is
    borne out (`borne`) where the second reads an arrow on every car lane and has it closed by them; it is taken out where the
    second has it open or closed by something else, unless a third reader (`third`: {other arm: [open, closed or ?, why]}) has it
    closed by the same as the second. Ways the first does not name stay out. `unseen`: strips ([from, to]) whose lane the second does not see: a guess
    from then on. The first part stays in the readers' file."""
    if not r.get("again"):
        return r
    arms, never, borne = dict(r["arms"]), [], []
    for k, x in r["again"].items():
        if arms[k]["q"] == "unreadable":
            continue
        words, strips = iter(x["arrows"]), []
        for s in arms[k]["strips"]:
            if s[0] in DRIVEN and s[1] in ("in", "both"):
                w = next(words)
                s = [*s[:5], w if s[5] in ("?", "none") and w != "?" or s[5] == w else s[5] if w == "?" else "?"]
            strips.append([*s[:4], "guess", s[5]] if [s[2], s[3]] in x.get("unseen", ()) else s)
        arms[k] = {**arms[k], "strips": strips}
    for a, b, why in r.get("never", ()):
        x = r["again"].get(a) or {"ways": {}}
        says, by = x["ways"].get(b, ("?", ""))
        if says == "closed" and by != why and list(x.get("third", {}).get(b, ())) == [says, by]:
            why = by
        if says == "open" or says == "closed" and by != why:
            continue
        if says == "closed" and by == "arrow":
            cars = [w for w, s in zip(x["arrows"], lanes_read(arms[a], "in")) if s[0] != "bus"]
            if all(w not in ("?", "none") for w in cars):
                borne.append(f"{a}-{b}")
        never.append([a, b, why])
    return {**r, "arms": arms, "never": never, **({"borne": borne} if borne else {})}


# Words by which a reader says that the lanes are not the street's to stay: works, and paint that is there for their time (orange, or yellow
# over the white). Yellow alone says nothing: a stop's zigzag, a no-parking line and a keep-clear box are yellow too.
WORKS = re.compile(r"\bworks\b|roadworks|building site|under construction|\bdigger|excavator|dug[ -]up|torn[ -]up|\bbeacons|"
                   r"temporar|(crossed|struck) out|\borange (?!car|van|lorry|truck|bus|vehicle)|yellow arrow|arrow[^.;]* in yellow", re.I)
LASTING = re.compile(r"leaf-?off|newer|2026|April|both", re.I)
OVER = re.compile(r"\bgone in\b", re.I)


def works_in(text):
    """The parts of a reader's sentence(s) that speak of works or temporary marking, but of the summer
    flight's alone: the lanes are read on the April one. (The readers were told that the summer flight was the older, of 2024; it is of August 2026.)"""
    return [c for c in re.split(r"[.;]\s|[.;]$", text or "") if WORKS.search(c)
            and not ("summer" in c.lower() and (OVER.search(c) or not LASTING.search(c)))]


def under_works(r):
    """The arms of a junction's record that were read under road works or temporary marking: those the reader names in `works`; a
    record from before that field (#1505) says it in words. An arm's own note speaks of that arm; `why` of the arms it names
    beside the works, between two commas, or of them all where it names none; the junction's note only of paint."""
    if "works" in r:
        return set(r["works"])
    arms = set(r["arms"])
    out = {k for k, a in r["arms"].items() if works_in(a.get("note"))}
    said = [c for part in works_in(r.get("why")) for c in part.split(",") if WORKS.search(c)]
    said += [c for c in works_in(r.get("note")) if re.search(r"(temporary|orange|yellow)[^.;]*(paint|marking|order|signs)|paint[^.;]*temporary", c, re.I)]
    for c in said:
        out |= {x for x in re.findall(r"\b[A-Z]\b", c) if x in arms} or arms
    return out


def seen_lanes(a):
    """(an arm's car lanes, how many of them were seen and not guessed)."""
    got = [s for s in a.get("strips") or () if s[0] in DRIVEN]
    return got, sum(s[4] != "guess" for s in got)


def bears(first, second):
    """Whether each car lane seen in one reading of an arm is seen in another, within 0.8 m and with the same way."""
    seen = [t for t in seen_lanes(second)[0] if t[4] != "guess"]
    return all(any(t[1] == s[1] and abs(t[2] + t[3] - s[2] - s[3]) <= 1.6 for t in seen) for s in seen_lanes(first)[0] if s[4] != "guess")


def alike(one, two):
    """Whether two readings of an arm saw the same car lanes (`bears`, either way), each a bus lane in both or in neither."""
    buses = lambda a: [s for s in seen_lanes(a)[0] if s[0] == "bus" and s[4] != "guess"]   # noqa: E731
    only = [{"strips": buses(a)} for a in (one, two)]
    return bears(one, two) and bears(two, one) and bears(*only) and bears(*only[::-1])


def anew(r, looks, casting=None):
    """A record with the arms read again, alone and on both flights, by a reader who did not know the first answer (`alone`:
    {arm: record}), and what became of each: {arm: word}. The second reading takes the first's place where that saw no lane, and
    where it saw some if the second sees more of them and has each of the seen ones where it was (within 0.8 m, the same
    way). Where the two see a lane otherwise, a third reader decides (`casting`, as `looks`): the one of them whose seen lanes and the
    third's bear each other out; where neither does, the first's lanes stay as a guess. Where an arm's
    lanes change in number a way stays allowed but no longer names its lane there (0); it goes only where no lane is left for it."""
    if not looks:
        return r, {}
    arms, told = dict(r["arms"]), {}
    for k, x in looks.items():
        first, second = arms[k], {f: x[f] for f in ("q", "strips", "stop", "zebra", "signal", "note", "hid", "by") if f in x}
        (one, had), (two, sees) = seen_lanes(first), seen_lanes(second)
        third = (casting or {}).get(k)
        if not sees:
            # (still a guess to the second: what hides it is worth keeping)
            told[k] = "none seen again"
            if one and not had:
                arms[k] = {**first, "hid": x["hid"]}
        elif had and not bears(first, second):
            if not third:
                told[k] = "seen otherwise, the first kept"
            elif bears(second, third) and bears(third, second):
                told[k], arms[k] = "seen otherwise, the third as the second", second
            elif bears(first, third) and bears(third, first):
                told[k] = "seen otherwise, the third as the first"
            else:
                told[k] = "seen three ways, a guess"
                arms[k] = {**first, "strips": [[*s[:4], "guess", s[5]] if s[0] in DRIVEN else s for s in first["strips"]]}
        elif sees <= had:
            told[k] = "no more seen, the first kept"
        else:
            told[k] = "seen now" if sees == len(two) else "seen in part"
            arms[k] = second
    return with_arms(r, arms), told


def with_arms(r, arms, fresh=()):
    """A record with its `arms` as read since. A way whose lanes changed in number, or that is an arm's of `fresh` (its first lanes were
    not the lasting ones), names no lane there any more (0); it goes only where no lane is left for it."""
    n = {k: [[len(lanes_read(a.get(k, {}), w)) for w in ("in", "out")] for a in (r["arms"], arms)] for k in arms}
    names = lambda k, w, lane: lane if n[k][0][w] == n[k][1][w] and k not in fresh else 0  # noqa: E731
    moves = []
    for m in r.get("moves", ()):
        way = [m[0], names(m[0], 0, m[1]), m[2], names(m[2], 1, m[3]), m[4]]
        if n[m[0]][1][0] and n[m[2]][1][1] and way not in moves:
            moves.append(way)
    pairs = {(m[0], m[2]) for m in moves}
    return {**r, "arms": arms, "moves": moves, "missing": [m for m in r.get("missing", ()) if (m[0], m[2]) in pairs]}


def by_august(r, looks, works, second=None, same=()):
    """A record held to the looks at some of its arms with August's picture as the newer (`alone`: {arm: record}, `works` said in each), the
    arms still left out for works and what became of each: (record, works, {arm: word}). works: the arms under works in April. second: the
    looks of a second reader who knew nothing of the first; then August's lanes are taken only where both saw the same ones (`alike`), and one reader alone changes nothing. None: one reader is enough where April saw no lane or only the works' own.
    What is built is the street as it lasts, by the last picture that shows it clear:
      clear in August, works in April: August's lanes take the arm's place whole, and what the works' lanes closed goes with them;
      works in August, clear in April: April's lanes stand, the works are a dated note (`august: "works"`);
      works in both: left out;
      clear in both: a guess is filled in; lanes both readers saw otherwise, every one of them, on August's picture are taken, and so are the arrows
      both read otherwise; else April's stand.
    same: the arms found the same on small pictures of both flights. `august` on an arm: "read" (its lanes were seen on August's picture, close
    up), "same", "works", "disputed" (a reader saw them otherwise there: April's stand); none: April's picture alone, and the street may
    have been painted or dug up since."""
    arms, told, fresh, left = dict(r["arms"]), {}, set(), set(works)
    for k in same:
        if k in arms and k not in works and k not in looks and seen_lanes(arms[k])[1]:
            arms[k] = {**arms[k], "august": "same"}
    for k, x in looks.items():
        april, y = arms[k], (second or {}).get(k)
        both = [x, y] if y else [x]
        (_, had), (two, sees) = seen_lanes(april), seen_lanes(x)
        agreed = second is None or bool(y) and x["works"] == y["works"] and alike(x, y)
        newer = sees and all(z["by"] != "leafoff" for z in both)
        look = {f: v for f, v in x.items() if f not in ("n", "arm", "works")} | ({"august": "read"} if newer else {})
        if any(z["works"] for z in both):
            sure = all(z["works"] for z in both)
            if k in works:
                told[k] = "still under works in August"
            else:
                told[k] = "under works in August, April's lanes stand" if sure else "under works in August to one of two, April's lanes stand"
                arms[k] = {**april, "august": "works" if sure else "disputed"}
        elif k in works:
            told[k] = "open in August to one reader or otherwise to two, left out"
            if agreed:
                told[k] = "open in August, " + ("every lane seen" if len(two) == sees and sees else "some lanes seen" if sees else "no lane seen")
                arms[k] = look
                fresh.add(k)
                left.discard(k)
        elif not sees:
            told[k] = "none seen again"
            if not had and seen_lanes(april)[0]:
                arms[k] = {**april, "hid": x["hid"]}
        elif not had or sees > had and bears(april, x):
            told[k] = "seen to one reader or otherwise to two, April's stand"
            if agreed:
                told[k] = "seen now" if sees == len(two) else "seen in part"
                arms[k] = look
            elif had:
                arms[k] = {**april, "august": "disputed"}
        elif all(alike(april, z) for z in both):
            told[k] = "the same"
            words = [[s[5] for s in lanes_read(z, "in")] for z in (april, *both)]
            if second is not None and agreed and newer and words[1] == words[2] != words[0] and "?" not in words[1] and len(words[0]) == len(words[1]):
                told[k] = "other arrows in August"
                arms[k] = look
                fresh.add(k)
            elif newer:
                arms[k] = {**april, "august": "read"}
        elif second is not None and agreed and newer and all(len(a) == n for a, n in map(seen_lanes, both)):
            told[k] = "other lanes in August"
            arms[k] = look
            fresh.add(k)
        elif all(bears(z, april) and sum(s[0] == "bus" for s in seen_lanes(z)[0]) <= sum(s[0] == "bus" for s in seen_lanes(april)[0]) and not bears(april, z) for z in both):
            told[k] = "some of April's lanes seen, April's stand"
        else:
            told[k] = "seen otherwise, April's stand"
            arms[k] = {**april, "august": "disputed"}
    got = with_arms(r, arms, fresh)
    if fresh:
        got["never"] = [m for m in got.get("never", ()) if m[0] not in fresh]
        if "borne" in got:
            got["borne"] = [w for w in got["borne"] if w.split("-")[0] not in fresh]
    return got, left, told


def same_in_august(path):
    """{junction: {arms}} of draws.json that every reader who held them to small pictures of both flights found the same."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        rows = [row for got in json.load(f).get(COMPARED, {}).values() for row in got]
    other = {(n, k) for n, k, word, *_ in rows if word != "same"}
    out = defaultdict(set)
    for n, k, *_ in rows:
        if (n, k) not in other:
            out[n].add(k)
    return out


def network():
    """{track edge: its line} of the city's tracks, for `gather`."""
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        return {k: cl.points(xy) for k, xy in enumerate(json.load(f)["edges"]["xy"])}


MARKS = {"temporary": "its lanes are those of the works' own paint, not the lasting ones", "closed": "dug up or shut off, its lasting lanes not seen",
         "part": "some of its lanes lie under the works", "lasting": "read by the lasting paint, which the works overrule for now: left as it is"}


def works_of(path, doc):
    """{junction: {arm: word}} of works.json ({} without one), each held to the plan's numbers and to MARKS."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        got = {int(n): arms for n, arms in json.load(f).items()}
    known = {j["n"] for j in doc["junctions"]}
    bad = [f"{n} {a} {w}" for n, arms in got.items() for a, w in arms.items() if n not in known or w not in MARKS]
    if bad:
        raise SystemExit(f"junction_reading: works.json: {bad}")
    return got


def shut_perhaps(doc):
    """[(junction's id, arm, m wide)]: the arms whose lanes are handed on with a strip a lane wide (SHUT m) beside a lane in that the
    reader took for no lane by guess. A lane shut by works looks like it, and so do a bus stop's bay and parking without paint:
    the list is to look at on both flights (--arms), it decides nothing (#1505)."""
    out = []
    for j in doc["junctions"]:
        for k, a in j["arms"].items():
            s = sorted(a.get("strips") or (), key=lambda x: x[2])
            of_in = lambda x: x[0] in DRIVEN and x[1] in ("in", "both") and x[4] != "guess"   # noqa: E731
            wide = [x[3] - x[2] for i, x in enumerate(s) if x[0] == "shoulder" and x[4] == "guess" and x[3] - x[2] >= SHUT
                    and any(of_in(y) and gap < 0.6 for y, gap in ([(s[i - 1], x[2] - s[i - 1][3])] if i else []) + ([(s[i + 1], s[i + 1][2] - x[3])] if i + 1 < len(s) else []))]
            if wide and not a.get("works"):
                out.append((j["id"], k, round(max(wide), 1)))
    return out


def gather(names, out=OUT, path=RAW, log=print, tracks=None, second=None, third=None, august=None):
    """The build's file: each junction's first valid record of the readers `names`, its arms' places in the city's frame, and where
    the network's `tracks` cross each arm's ruler (`junction_paths.tracks_at`).
    A record `problems` refuses is left out and counted, what its reader withdrew too (`stood_by`). `why` goes with it, and an arm read under
    road works or temporary marking is marked (`works`: `under_works`, and by hand those of works.json, `works_of`): nothing is built from its lanes. second: the reader of the
    arms read again alone (`anew`), third: the one who read those where the two differ; a junction unreadable as a whole is there with the arms seen since.
    august: (the reader of arms read again with August's picture as the newer, their second reader or None: `by_august`), after all of that; a record of theirs that does not
    say in its field `works` whether August shows the arm under works is refused: the first readers, and `second`, held April's to be the newer."""
    with open(os.path.join(out, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    of = {j["n"]: j for j in plan["junctions"]}
    done, bad, gone, became = {}, Counter(), Counter(), Counter()
    marked = works_of(os.path.join(out, "works.json"), plan)
    looks, casting = defaultdict(dict), defaultdict(dict)
    for name, into in ((second, looks), (third, casting)):
        got, refused = alone(name, out) if name else ({}, {})
        if name:
            bad[name] += len(refused)
        for (n, k), x in got.items():
            into[n][k] = x
    since, since2 = defaultdict(dict), defaultdict(dict)
    for name, into in zip(august or (), (since, since2)):
        got, refused = alone(name, out) if name else ({}, {})
        if name:
            bad[name] += len(refused) + sum("works" not in x for x in got.values())
        for (n, k), x in got.items():
            if "works" in x:
                into[n][k] = x
    twice = bool(august) and len(august) > 1 and bool(august[1])
    same = same_in_august(os.path.join(out, "draws.json")) if august else {}
    for name in names:
        got, refused = reader(name, out)
        bad[name] += len(refused)
        for n, r in got.items():
            if n not in done and r["quality"] == "unreadable" and (looks.get(n) or any(seen_lanes(x)[1] and not x["works"] and (not twice or k in since2[n]) for k, x in since.get(n, {}).items())):
                r = {**r, "quality": "partly", "moves": [], "never": [], "missing": [], "again": {}, "withdrawn": [], "paths": {k: "?" for k in r["paths"]},
                     "arms": {k: {"q": "unreadable", "strips": []} for k in legend_of(n, out)["arms"]}}
            if n not in done and r["quality"] != "unreadable":
                gone.update("ways" if "-" in x else "arms" for x in r.get("withdrawn", ()))
                gone["arms looked at again"] += len(r.get("again", ()))
                works = under_works(r)
                r, told_ = anew(stood_by(looked_again(r)), looks.get(n), casting.get(n))
                became.update(told_.values())
                works |= {k for k, x in looks.get(n, {}).items() if x.get("works", bool(works_in(x.get("note"))))}
                by_hand = {k for k, word in marked.get(n, {}).items() if word != "lasting"} - works
                gone["arms under road works by works.json alone"] += len(by_hand)
                works |= by_hand
                if n in since or n in same:
                    r, works, told_ = by_august(r, since.get(n, {}), works, since2.get(n, {}) if twice else None, same.get(n, ()))
                    became.update(told_.values())
                r = {**r, "arms": {k: {**a, "works": 1} if k in works else a for k, a in r["arms"].items()}}
                gone["arms under road works or temporary marking"] += len(works)
                leg = legend_of(n, out)
                done[n] = {"id": of[n]["id"], "node": of[n]["node"], "centre": leg["centre"], "reader": name, "frames": leg["arms"],
                           **{k: r[k] for k in ("quality", "why", "arms", "islands", "moves", "never", "borne", "note") if k in r},
                           "paths": {str(k): r["paths"][str(p[0])] for p, k in zip(leg["paths"], leg["k"]) if r["paths"][str(p[0])]},
                           "missing": r.get("missing", [])}
    doc = {"format": 1, "flight": plan.get("flight", "leafoff"), **({"august": AUGUST} if august else {}), "lanes": plan["lanes"], "junctions": [done[n] for n in sorted(done)]}
    if tracks:
        log(json.dumps(jp.tracks_at(doc, tracks)))
    squeezed(path, doc)
    log(f"{len(done)} junctions of {len(of)} in {os.path.relpath(path, ROOT)}; refused {dict(bad)}, withdrawn by their readers or looked at again {dict(gone)}"
        + (f"; arms read anew {dict(became)}" if became else ""))
    return doc


def drawn(plan, k, seed, leave=()):
    """k junctions of the plan by a seed, none of `leave`."""
    ids = [j["n"] for j in plan["junctions"] if j["n"] not in set(leave)]
    return sorted(random.Random(seed).sample(ids, min(k, len(ids))))


def save(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", help="the folder of the lanes' build looked at (else data/)")
    ap.add_argument("--box", help="x,y,half: only the streets by that place (its junctions' numbers are its own: with another --out)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--faults", metavar="JSON", help="the lanes' paths held to the survey (tools/junction_paths.py), the counts and each path's written there")
    ap.add_argument("--pictures", help="1-40,77: the junctions drawn")
    ap.add_argument("--arms", help="1B,12C or a file of them: single arms drawn large on both flights, for a second reading")
    ap.add_argument("--shut", action="store_true", help="the arms with a strip a lane wide beside a lane in that may be a lane shut by works, for --arms")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for a tile the cache does not have")
    ap.add_argument("--draw", type=int, help="that many junctions of the plan by --seed, but for --leave")
    ap.add_argument("--seed", type=int, default=1505)
    ap.add_argument("--leave", default="", help="1-40,77: not drawn")
    ap.add_argument("--check", nargs="+", help="readers' files held to the vocabulary and to their pictures' legends")
    ap.add_argument("--first", action="store_true", help="with --check: the records' first part only, as saved before the build is looked at")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"))
    ap.add_argument("--off", action="store_true", help="with --agree and --against: each difference")
    ap.add_argument("--against", nargs=2, metavar=("READER", "FAULTS"), help="a reader's verdicts of the paths against --faults' file")
    ap.add_argument("--seams", nargs="+", metavar=("JSON", "READER"), help="each arm's lanes held to its street's readings, and to the reader's")
    ap.add_argument("--gather", nargs="+", metavar="READER")
    ap.add_argument("--anew", nargs="+", metavar="READER", help="with --gather: the reader of the arms read again alone, and the one of those where the two differ")
    ap.add_argument("--august", nargs="+", metavar="READER", help="with --gather: the reader of arms read again with August's picture as the newer, and their second reader: then only what both saw is taken")
    ap.add_argument("--lefts", metavar="TSV", help="of the gathered readings: each arm's left turns, stop line and signal (#33)")
    ap.add_argument("--pack", action="store_true")
    ap.add_argument("--unpack", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    plan_path = os.path.join(a.out, "plan.json")
    box = tuple(float(v) for v in a.box.split(",")) if a.box else None
    if a.plan:
        save(plan_path, planned(City(a.data, box)))
    if a.faults:
        n, got = faults(City(a.data))
        save(a.faults, {"counts": n, "paths": {str(k): v for k, v in got.items()}})
    if a.pictures:
        with open(plan_path, encoding="utf-8") as f:
            doc = json.load(f)
        pictures(City(a.data, box), doc, ranged(a.pictures), a.fetch, a.out)
    if a.arms:
        if os.path.exists(a.arms):
            with open(a.arms, encoding="utf-8") as f:
                a.arms = f.read()
        arms_alone([(int(x[:-1]), x[-1]) for x in a.arms.replace("\n", ",").split(",") if x], a.fetch, a.out)
    if a.unpack:
        unpack(a.out)
    if a.draw:
        with open(plan_path, encoding="utf-8") as f:
            print(",".join(str(n) for n in drawn(json.load(f), a.draw, a.seed, ranged(a.leave) if a.leave else ())))
    if a.check:
        return int(any([checked(p, a.out, first=a.first) for p in a.check]))
    if a.agree:
        one, two = (reader(x, a.out)[0] for x in a.agree)
        _, off = agree(one, two, {n: legend_of(n, a.out) for n in set(one) & set(two)})
        if a.off:
            for f, rows in off.items():
                for row in rows:
                    print(f, *row)
    if a.against:
        read = reader(a.against[0], a.out)[0]
        with open(a.against[1], encoding="utf-8") as f:
            got = against(read, {n: legend_of(n, a.out) for n in read}, json.load(f)["paths"])
        if a.off:
            for name, x in got.items():
                for who, rows in x["only"].items():
                    for row in rows:
                        print(f"{name}, {who} alone:", *row)
    if a.seams:
        import carriageway
        with open(plan_path, encoding="utf-8") as f:
            doc = json.load(f)
        read = {}
        for name in a.seams[1:]:
            read = {**reader(name, a.out)[0], **read}
        save(a.seams[0], seams(City(a.data), doc, carriageway.read_streets(), read))
    if a.shut:
        with open(os.path.join(a.out, "plan.json"), encoding="utf-8") as f:
            n = {j["id"]: j["n"] for j in json.load(f)["junctions"]}
        print(",".join(f"{n[i]}{k}" for i, k, _ in shut_perhaps(cl.junctions_read()) if i in n))
    if a.gather:
        gather(a.gather, a.out, tracks=network(), second=(a.anew or [None])[0], third=(a.anew or [None])[-1] if len(a.anew or ()) > 1 else None,
               august=a.august)
    if a.lefts:
        with gzip.open(RAW, "rt", encoding="utf-8") as f:
            doc = json.load(f)
        with open(plan_path, encoding="utf-8") as f, replacing(a.lefts, "w", encoding="utf-8", newline="\n") as g:
            g.write(lefts(doc, json.load(f))[0])
    if a.pack:
        pack(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
