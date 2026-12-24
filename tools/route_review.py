# SPDX-License-Identifier: AGPL-3.0-or-later
"""A shown route read on the orthophoto (#1487, the beta's gate 4): what the build stands along it, drawn over close-ups
of IPR's photo, measured, and the faults read there as review cards.

    python -P -E tools/route_review.py --list                 # what stands along the two first rides, measured, by kind
    python -P -E tools/route_review.py --pictures             # the close-ups: reports/route-review/<ride>/NNN.jpg, .json
    python -P -E tools/route_review.py --pictures --ride drive --only 12,13 --lift    # the shade taken out, into lifted/
    python -P -E tools/route_review.py --pictures --flight summer    # the same on another flight (tools/lane_marks.py), into summer/
    python -P -E tools/route_review.py --gaps 36              # rule 1's poles off the rides, a sample over the city: gaps/
    python -P -E tools/route_review.py --gather               # the readers' files as readings.json, the sheets of the second reading
    python -P -E tools/route_review.py --table                # the faults by class and by the rule that makes them
    python -P -E tools/route_review.py --cards                # the faults as cards: reports/review/first-rides.json
    python -P -E tools/route_review.py --import               # the cards' answers into data/truth.json

**The rides** (RIDES) are the first screen's: a line and the platforms it begins and ends at, copied on 2026-12-23 from
FIRST_RIDES of src/welcome.js in PR #1468 (#1450), which is not on main yet: compare them once it is. The way is the timetable route's of that line (data/city.routes.json, the one most trips run by) between them.

**A close-up** is WIDE m across the track and LONG m along it, every STEP m of the way, turned so that our tram runs up
the picture: the bare photo on the left, the same with the build's things on the right, each with its number in the
picture's list (the .json beside it), its source and its measures. Outlines only and nothing in white, so that the
painted marks stay visible. The photo is tools/lane_marks.py's (`Photo`, the machine's cache of tiles): a picture with a
tile missing is left out and said so; --fetch asks IPR for it, one request at a time. Two flights answer more than one: in
June the sun stands higher and the shadows lie elsewhere, in April the trees are bare; what both show is there. `lifted`
takes a street's shade out (the light over it divided out, the colour's noise smoothed, the edges sharpened). No picture goes into git but the
few a PR shows. The last picture lies past the way's end: the head at the last stop stands there.

**What is drawn** (`things`), all of it as the city's page stands it:
- tram heads (T, red): the build's pole (data/city.heads.json) and the stop line; a square where the page stands the
  model when that is not the pole (`shown`: src/cityDrive.js lookHeads, PAGE_OUT m right of the stop line, #1035);
- car heads (C, orange) with their stop lines, walkers' heads (W, yellow);
- the survey's signal points no head stands on (U, magenta: the archive's, kept as evidence, not drawn by the game);
- the overhead line's supports (P, green: a pole a ring, a wall rosette a triangle, their spans thin);
- the stops (S, blue): the platform's strip, its sign, its shelter and the line where the front stops;
- the zebras (Z, pink): the tiles' own bars.
The tracks are thin cyan lines, ours orange. Lamp posts are small grey rings: on the photo they look like the others.

**Measured** for each pole and sign: m from the nearest track's centre line (`track`), the survey's area it stands in
(`on`: road, tram, sidewalk, island ..., data/city.dtm.json) and the nearest other pole (`pair`); for a tram head also m
from its stop line to its pole (`ahead`, `out`). ON_TRACK, IN_ROAD and TWICE are what `flags` says of them. A flag is a
place to look at, not a fault: a card is made of what was read on the photo alone.

**The readings.** Whoever reads the pictures writes reports/route-review/read/<any>.json, a file a stretch: {"read":
[{"ride", "picture", "hard": what could not be read}], "faults": [{"ride", "picture", "class" (CLASSES), "things": their
numbers, "ids", "text", "real_px": [u, v] the real thing on the right half or null, "sure": high, medium or low}]}.
--gather brings them into the city's frame, each fault once, and draws every one enlarged (sheetNN.jpg) for a second
reading by another pair of eyes; what that one finds goes into checked.json by the fault's id ({"drop": why}, or the
fields to read otherwise, or a fault the first missed), and --gather again takes it in. A pole read within ON_SURVEY m of a point of the archive stands on that point (raw/dtmpoints/city.json,
where the checkout holds it: a head on a signal before a pole, `archive`): a reading made without the archive that ends
on its pole is confirmed by it. A fault's rule (RULES: the file
and function that makes it) follows from its class and its thing (`rule_of`).

**A card** asks whether the reading is right, the thing's place marked yellow and the place read blue. --import writes
only what an answer settles for its place (`facts_of`): a head's pole or stop line at the place read or clicked, no head
where the fault is `head_false`, an overhead-line pole where the survey has none. "The right place is not seen" never
takes a head out. The other faults are for their rules to mend and give no fact: `write_set` shows a sample of them a
rule (tools/review_rule.py) and every card that can give a fact.

**Settled on the photo.** The maintainer's word of 2026-12-23: what the photos show may be settled by examining them, and
a zebra goes across the tracks only where a photo shows it. reports/route-review/settled.json names the readings a
third, enlarged look on both flights settled ({id: {"v": the answer, "seen": the flight that shows it, "look": what
settled it}}), second.json who read which of them again and when, and whether they knew the first reading. --cards keeps them in the set's file under `settled` and asks only for the rest; --import takes them as
answers, their facts saying they were read on the photo, and an answer of the maintainer's goes before one.
"""
import argparse
import bisect
import glob
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "route-review")
RIDES = {"drive": ("17", "U583Z1P", "U237Z7P"), "ride": ("22", "U483Z2P", "U531Z2P")}
STEP, LONG, WIDE = 40.0, 50.0, 44.0   # m: a close-up every STEP m, LONG m along the track and WIDE m across it
SCALE = 20       # px a metre
LIFT = 0.85      # how much of a place's own light is divided out of a lifted picture (1: all of it)
SIDE = 24.0      # m either side of the way a thing is listed
PAGE_OUT = 2.4   # m right of the stop line the page stands a tram head (src/cityDrive.js lookHeads)
SHOWN = 1.0      # m between the page's place of a head and the build's pole worth a mark
ON_TRACK = 1.6   # m from a track's centre line: half a T3 and a little (#1399 point 6)
STATION = 0.5    # m along a track: two supports holding it this near are one station's (tools/catenary.py Rule.supports)
TWICE = 1.5      # m: two poles this near are one pole drawn twice (#1234)
AREAS = ("road", "parking", "tram", "cycle")   # the survey's areas no pole stands in
COLOURS = {"tram": (255, 40, 40), "car": (255, 140, 0), "walk": (255, 225, 0), "unused": (255, 0, 255),
           "support": (0, 230, 60), "stop": (40, 110, 255), "zebra": (255, 105, 180), "track": (0, 220, 230),
           "ours": (255, 150, 60), "lamp": (150, 150, 150)}
KIND = "route place"
LETTER = {"tram": "T", "car": "C", "walk": "W", "unused": "U", "support": "P", "stop": "S", "zebra": "Z"}


def load(name, root=ROOT):
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        return json.load(f)


def way(routes, line, first, last):
    """The pieces (edge, dir, from, to) of the route of `line` most trips run by, from platform `first` to `last`."""
    best = None
    for r in routes:
        ids = [s[0] for s in r.get("stops") or ()]
        if str(r.get("route")) != line or first not in ids or last not in ids[ids.index(first):]:
            continue
        if best is None or r.get("trips", 0) > best[0]:
            i = ids.index(first)
            best = (r.get("trips", 0), r, r["stops"][i][1], r["stops"][ids.index(last, i)][1])
    if best is None:
        raise SystemExit(f"no route of line {line} from {first} to {last}")
    _, r, a, b = best
    out, s = [], 0.0
    for e, d, f, t in r["edges"]:
        ln = abs(t - f)
        lo, hi = max(a, s), min(b, s + ln)
        if hi - lo > 1e-6:
            sg = 1 if t >= f else -1
            out.append((int(e), int(d), f + sg * (lo - s), f + sg * (hi - s)))
        s += ln
    return out, r["shape"], b - a


class Way:
    """The way as a polyline, `s` m along it."""

    def __init__(self, net, pieces):
        P = []
        for e, _, f, t in pieces:
            for q in net.cut(e, f, t):
                if not P or math.dist(q, P[-1]) > 1e-6:
                    P.append(q)
        self.along(P)
        self.on = {(e, d) for e, d, *_ in pieces}

    def along(self, P):
        import shapely
        self.pts = np.asarray(P, float)
        self.cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self.pts, axis=0).T))])
        self.length = float(self.cum[-1])
        self.line = shapely.LineString(self.pts)

    def at(self, s):
        """The place s m along; past the end straight on."""
        if s > self.length:
            (ax, ay), (bx, by) = self.at(self.length - 2.0), self.at(self.length)
            ln = math.dist((ax, ay), (bx, by)) or 1e-9
            return bx + (bx - ax) / ln * (s - self.length), by + (by - ay) / ln * (s - self.length)
        s = max(s, 0.0)
        return tuple(float(np.interp(s, self.cum, self.pts[:, k])) for k in (0, 1))

    def heading(self, s, half=8.0):
        a, b = self.at(s - half), self.at(s + half)
        ln = math.dist(a, b) or 1e-9
        return float((b[0] - a[0]) / ln), float((b[1] - a[1]) / ln)

    def place(self, x, y):
        """(s, m to the right of the way) of a point."""
        import shapely
        s = float(self.line.project(shapely.Point(x, y)))
        (px, py), (hx, hy) = self.at(s), self.heading(s, 2.0)
        return s, float((x - px) * hy - (y - py) * hx)


class Straight(Way):
    """LONG m straight through a place, the way (hx, hy)."""

    def __init__(self, x, y, hx, hy):
        self.along([(x - hx * LONG / 2, y - hy * LONG / 2), (x + hx * LONG / 2, y + hy * LONG / 2)])
        self.on = set()


def across(x, y, hx, hy, left, right):
    """A line across the heading at (x, y), `left` m to its left and `right` m to its right."""
    return [(x - hy * left, y + hx * left), (x + hy * right, y - hx * right)]


def zebra_bars(root, pts):
    """{tile file: [bar corners (4, 2)]} of the tiles the points lie in, as the page draws them (tools/tile_zebras.py)."""
    import geo
    import tile_file
    out = []
    e, n = geo.tile_index([p[0] for p in pts], [p[1] for p in pts])
    for t in sorted({(int(a) + i, int(b) + j) for a, b in zip(e, n) for i in (-1, 0, 1) for j in (-1, 0, 1)}):
        path = tile_file.path(f"e{t[0]}_n{t[1]}", tile_file.OBJECTS, root)
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            head, body = tile_file.unpack(f.read())
        for layer, at, size in head["sections"]:
            if layer == "zebras":
                h, b = tile_file.unpack(body[at:at + size])
                q = np.frombuffer(b[:h["bars"] * 48], "<f4").reshape(-1, 4, 3)
                out.extend((q[:, :, :2] + np.asarray(h["o"][:2])).tolist())
    return out


def crossings_of(bars, gap=2.5):
    """The bars grouped into crossings: bars whose middles lie within `gap` m of each other."""
    import shapely
    if not bars:
        return []
    mid = np.asarray(bars).mean(axis=1)
    tree = shapely.STRtree(shapely.points(mid))
    seen, out = set(), []
    for i in range(len(bars)):
        if i in seen:
            continue
        todo, group = [i], []
        seen.add(i)
        while todo:
            k = todo.pop()
            group.append(k)
            for j in tree.query(shapely.Point(mid[k]), predicate="dwithin", distance=gap).tolist():
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        out.append([bars[k] for k in group])
    return out


def groups(feat, kinds):
    """The feature file's records of `kinds`: dicts of their columns (`xy` as x, y)."""
    for g in feat["groups"]:
        if g["kind"] in kinds:
            cols = [k for k, v in g.items() if isinstance(v, list) and k != "xy"]
            for i in range(len(g["id"])):
                yield {**{k: g[k][i] for k in cols}, "kind": g["kind"], "source": g["source"],
                       "x": g["xy"][2 * i], "y": g["xy"][2 * i + 1]}


class City:
    """The built city's things, measured once for every ride."""

    def __init__(self, root=ROOT):
        import shapely
        import city_placement
        import street_heads as sh
        self.root = root
        self.graph = load("city.graph.json", root)
        self.net = city_placement.Net(self.graph)
        self.routes = load("city.routes.json", root)["routes"]
        self.heads = load("city.heads.json", root)["heads"]
        self.place = load("city.placement.json", root)
        self.feat = load("city.features.json", root)
        self.platforms = load("city.platforms.json", root)["platforms"]
        self.roads = sh.Graph(load("city.roads.json", root))
        self.areas, self.atree = sh.survey_areas(load("city.dtm.json", root))
        self.shapely, self.sh = shapely, sh

    def track(self, x, y):
        """m from a point to the nearest track's centre line."""
        p = self.shapely.Point(x, y)
        i = self.net.tree.nearest(p)
        return float(self.net.lines[i].distance(p))

    def ground(self, x, y):
        """The survey's areas a point stands in."""
        p = self.shapely.Point(x, y)
        return sorted({self.areas[i][0] for i in self.atree.query(p, predicate="within").tolist()}) if self.atree else []

    def things(self, w):
        """What stands within SIDE m of the way `w`: [{kind, id, x, y, s, right, ...}] in the way's order."""
        out = []
        reach = w.line.buffer(SIDE)

        def add(kind, rid, x, y, **more):
            if not reach.contains(self.shapely.Point(x, y)):
                return
            s, right = w.place(x, y)
            out.append({"kind": kind, "id": rid, "x": round(x, 2), "y": round(y, 2), "s": round(s, 1),
                        "right": round(right, 2), **more})
        # (the page's heads: src/cityJunctions.js, a signal neither dropped nor drawn by another's head)
        drawn = {f"{r['id'].split('/')[-1]}@{r['at'][0]}{'+' if r['dir'] > 0 else '-'}": r for r in self.place["signals"]
                 if not r.get("drop")}
        used = set()
        for h in self.heads:
            if h.get("poleId"):
                used.add(h["poleId"])
            if not h.get("pole"):
                continue
            x, y = h["pole"]
            base = {"src": h["poleSrc"], "ctl": h.get("ctl")}
            if h["kind"] == "tram":
                e, m = h["at"]
                sx, sy = self.net.at(e, m)
                hx, hy = (v * h["dir"] for v in self.net.heading(e, m))
                page = (sx + hy * PAGE_OUT, sy - hx * PAGE_OUT)
                rec = drawn.get(h["id"].split("#")[0], {})
                add("tram", h["id"], x, y, **base, rule=h.get("rule"), ahead=h["off"][0], out=h["off"][1] * h["side"],
                    ours=(e, h["dir"]) in w.on, goDir=rec.get("goDir"), stop=[round(sx, 2), round(sy, 2)],
                    heading=[round(hx, 4), round(hy, 4)], hidden=bool(rec.get("shownBy")),
                    **({"shown": [round(page[0], 2), round(page[1], 2)]} if math.dist(page, (x, y)) > SHOWN else {}))
            elif h["kind"] == "car":
                k, mm, d = h["stop"]
                sx, sy, hx, hy = self.roads.point(k, mm / 1000.0)
                r = self.roads.edges[k]
                out_m = self.sh.kerb_out(r, d)
                add("car", h["id"], x, y, **base, cls=h.get("cls"), stopSrc=h.get("stopSrc"), stop=[round(sx, 2), round(sy, 2)],
                    heading=[round(hx * d, 4), round(hy * d, 4)], half=[out_m if r.get("oneway") else 0.0, out_m])
            else:
                add("walk", h["id"], x, y, **base, cls=h.get("cls"), faces=h.get("faces"))
        for r in groups(self.feat, ("signal", "light_signal", "signal_on_building")):
            if r["id"] not in used:
                add("unused", r["id"], r["x"], r["y"], what=r["kind"])
        for r in groups(self.feat, ("catenary_pole", "wall_rosette", "catenary_node")):
            spans = [[r["edge"], r["span"]]] + [q[:2] for q in r.get("also") or ()]
            feet = [self.net.at(e, m) for e, m in spans if e is not None]
            add("support", r["id"], r["x"], r["y"], what=r["kind"], src=r["source"], style=r.get("style"), label=r.get("label"),
                feet=[[round(a, 2), round(b, 2)] for a, b in feet])
        sup = [t for t in out if t["kind"] == "support"]
        held = [(f, t) for t in sup if not t["src"].startswith("rule") for f in t["feet"]]
        for t in sup:    # (a rule's support stands across from a surveyed one, or fills a gap between two)
            if t["src"].startswith("rule"):
                t["by"] = "across" if any(math.dist(f, q) <= STATION for f in t["feet"] for q, _ in held) else "gap"
        for st in self.place["stops"]:
            (e, m), left = st["post"]
            d = st["dir"]
            x, y = self.net.at(e, m)
            hx, hy = (v * d for v in self.net.heading(e, m))
            strip = None
            if st.get("p0") and st.get("p1") and "inner" in st and st["p0"][0] == st["p1"][0]:
                line = self.net.cut(st["p0"][0], st["p0"][1], st["p1"][1])
                L = self.shapely.LineString(line)
                a, b = (L.offset_curve(-v) for v in (st["inner"], st["outer"]))
                if a.geom_type == b.geom_type == "LineString" and not a.is_empty and not b.is_empty:
                    strip = [[round(p, 2), round(q, 2)] for p, q in [*a.coords, *reversed(b.coords)]]
            px, py = self.net.at(*st["point"])
            shelter = None
            if st.get("shelter"):
                (se, sm), sl = st["shelter"][0], st["shelter"][1]
                qx, qy = self.net.at(se, sm)
                gx, gy = (v * d for v in self.net.heading(se, sm))
                shelter = [round(qx - gy * sl, 2), round(qy + gx * sl, 2)]
            add("stop", st["id"], x - hy * left, y + hx * left, name=st["name"], src=st.get("signSrc"), surveyed=st.get("surveyed"),
                strip=strip, point=[round(px, 2), round(py, 2)], heading=[round(hx, 4), round(hy, 4)], shelter=shelter)
        for r in groups(self.feat, ("shelter",)):
            add("shelter", r["id"], r["x"], r["y"], stop=r.get("stop"), heading=r.get("heading"), size=[r.get("length"), r.get("width")])
        for r in groups(self.feat, ("light_on_pole", "pole", "lattice_mast")):
            add("lamp", r["id"], r["x"], r["y"], what=r["kind"])
        for bars in crossings_of(zebra_bars(self.root, [w.at(s) for s in np.arange(0, w.length + 50, 50)])):
            c = np.asarray(bars).reshape(-1, 2).mean(axis=0)
            add("zebra", f"zebra@{c[0]:.0f},{c[1]:.0f}", float(c[0]), float(c[1]), bars=[[[round(p, 2) for p in q] for q in b] for b in bars])
        self.measure(out)
        out.sort(key=lambda t: (t["s"], t["kind"], t["id"]))
        return out

    def measure(self, things):
        """`track`, `on`, `pair` and `flags` of the poles and signs."""
        poles = [t for t in things if t["kind"] in ("tram", "car", "walk", "stop") or t["kind"] == "support" and t["what"] == "catenary_pole"]
        for t in poles:
            t["track"] = round(self.track(t["x"], t["y"]), 2)
            t["on"] = self.ground(t["x"], t["y"])
            near = [(math.dist((t["x"], t["y"]), (q["x"], q["y"])), q) for q in poles if q is not t]
            near = [(d, q) for d, q in near if d <= TWICE]
            flags = []
            if t["track"] < ON_TRACK:
                flags.append("on the track")
            if any(a in AREAS for a in t["on"]) and not flags:
                flags.append("in the " + next(a for a in AREAS if a in t["on"]))
            apart = min((d for d, _ in near if d > 0.02), default=None)    # (heads sharing a pole stand on one point)
            if apart is not None:
                d, q = min(((d, q) for d, q in near if d > 0.02), key=lambda v: v[0])
                t["pair"] = [q["kind"], q["id"], round(d, 2)]
                flags.append("a second pole")
            if t["kind"] == "tram" and t.get("shown"):
                a = self.ground(*t["shown"])
                t["shownOn"] = a
            t["flags"] = flags


def windows(length):
    """The close-ups' middles, m along the way: STEP m apart, the first and last LONG / 2 - 5 m in from the ends, and
    one past the end (the last stop's head stands 5-10 m on)."""
    n = max(1, math.ceil((length + 10 - LONG) / STEP) + 1)
    return [round(LONG / 2 - 5 + (length + 10 - LONG) * k / max(1, n - 1), 1) for k in range(n)] + [round(length + LONG / 2 - 5, 1)]


class View:
    """A close-up's frame: our tram runs up the picture."""

    def __init__(self, w, s):
        self.x, self.y = w.at(s)
        self.hx, self.hy = w.heading(s)
        self.w, self.h = int(WIDE * SCALE), int(LONG * SCALE)

    def px(self, x, y):
        dx, dy = x - self.x, y - self.y
        return (self.w / 2 + (dx * self.hy - dy * self.hx) * SCALE, self.h / 2 - (dx * self.hx + dy * self.hy) * SCALE)

    def holds(self, x, y, by=0.0):
        u, v = self.px(x, y)
        return -by * SCALE <= u <= self.w + by * SCALE and -by * SCALE <= v <= self.h + by * SCALE

    def photo(self, photo):
        c, r = np.meshgrid(np.arange(self.w) + 0.5, np.arange(self.h) + 0.5)
        right, up = (c - self.w / 2) / SCALE, (self.h / 2 - r) / SCALE
        got = photo.at(self.x + right * self.hy + up * self.hx, self.y - right * self.hx + up * self.hy)
        return None if got is None else np.clip(got, 0, 255).astype(np.uint8)


def font(size):
    from PIL import ImageFont
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(img, view, city, w, things):
    """The things over the photo; returns {number: thing} of those numbered."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    f, small = font(17), font(14)
    P = view.px
    taken = []

    def label(x, y, text, col):
        for dx, dy in ((9, -20), (9, 5), (-34, -20), (-34, 5), (9, -36), (9, 21), (-34, -36), (-34, 21), (26, -8), (-54, -8)):
            box = (x + dx, y + dy, x + dx + 10 * len(text), y + dy + 17)
            if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken):
                break
        taken.append(box)
        d.text((box[0], box[1]), text, fill=col, font=f, stroke_width=3, stroke_fill=(0, 0, 0))

    def ring(x, y, r, col, wd=3):
        d.ellipse((x - r, y - r, x + r, y + r), outline=col, width=wd)

    def line(pts, col, wd):
        d.line([P(*q) for q in pts], fill=col, width=wd)
    box = city.shapely.Point(view.x, view.y).buffer(math.hypot(WIDE, LONG) / 2)
    for i in city.net.tree.query(box, predicate="intersects").tolist():
        line(city.net.pts[i], COLOURS["track"], 1)
    line(w.pts, COLOURS["ours"], 1)
    numbers, count = {}, Counter()

    def number(t):
        k = LETTER[t["kind"]]
        count[k] += 1
        numbers[f"{k}{count[k]}"] = t
        return f"{k}{count[k]}"
    for t in things:
        kind, col = t["kind"], COLOURS.get(t["kind"])
        near = view.holds(t["x"], t["y"], 0.5)
        x, y = P(t["x"], t["y"])
        if kind == "lamp" and near:
            ring(x, y, 5, COLOURS["lamp"], 2)
        elif kind == "zebra" and any(view.holds(*np.mean(b, axis=0)) for b in t["bars"]):
            for b in t["bars"]:
                d.polygon([P(*q) for q in b], outline=col)
            c = min(t["bars"], key=lambda b: math.dist(np.mean(b, axis=0), (view.x, view.y)))
            label(*P(*np.mean(c, axis=0)), number(t), col)
        elif kind == "support" and (near or any(view.holds(*q) for q in t["feet"])):
            for q in t["feet"]:
                line([(t["x"], t["y"]), q], col, 1)
            if near:
                if t["what"] == "wall_rosette":
                    d.polygon([(x, y - 9), (x - 8, y + 6), (x + 8, y + 6)], outline=col, width=3)
                elif t["what"] == "catenary_pole":
                    ring(x, y, 9, col)
                label(x, y, number(t), col)
        elif kind == "stop" and (near or t["strip"] and any(view.holds(*q) for q in t["strip"])):
            if t["strip"]:
                line([*t["strip"], t["strip"][0]], col, 2)
            line(across(*t["point"], *t["heading"], 1.3, 1.3), col, 4)
            if t["shelter"]:
                u, v = P(*t["shelter"])
                d.rectangle((u - 12, v - 12, u + 12, v + 12), outline=col, width=2)
            ring(x, y, 8, col)
            label(x, y, number(t), col)
        elif kind == "shelter" and near:
            a = math.radians(t["heading"] or 0.0)
            fx, fy = math.sin(a), math.cos(a)    # (degrees from north, where its front faces: src/features.js yaw)
            ln, wd = (t["size"][0] or 4.0) / 2, (t["size"][1] or 1.6) / 2
            q = [(t["x"] + fx * p * wd - fy * r * ln, t["y"] + fy * p * wd + fx * r * ln) for p, r in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
            line([*q, q[0]], COLOURS["stop"], 2)
        elif kind == "tram" and not t["hidden"] and (near or view.holds(*t["stop"])):
            line(across(*t["stop"], *t["heading"], 1.3, 1.3), col, 5)
            line([t["stop"], (t["x"], t["y"])], col, 1)
            ring(x, y, 10, col)
            if t.get("shown"):
                u, v = P(*t["shown"])
                d.rectangle((u - 7, v - 7, u + 7, v + 7), outline=col, width=3)
            label(x, y, number(t), col)
        elif kind == "car" and (near or view.holds(*t["stop"])):
            line(across(*t["stop"], *t["heading"], *t["half"]), col, 5)
            line([t["stop"], (t["x"], t["y"])], col, 1)
            ring(x, y, 10, col)
            label(x, y, number(t), col)
        elif kind == "walk" and near:
            ring(x, y, 7, col)
            label(x, y, number(t), col)
        elif kind == "unused" and near:
            d.line((x - 7, y - 7, x + 7, y + 7), fill=col, width=3)
            d.line((x - 7, y + 7, x + 7, y - 7), fill=col, width=3)
            label(x, y, number(t), col)
    for m in range(0, int(LONG) + 1, 10):    # (a scale up the left edge, every 10 m)
        v = view.h - m * SCALE
        d.line((0, v, 12, v), fill=(255, 225, 0), width=3)
        d.text((15, v - 16), f"{m}", fill=(255, 225, 0), font=small, stroke_width=2, stroke_fill=(0, 0, 0))
    return numbers


TELLS = ("id", "by", "x", "y", "s", "right", "src", "rule", "cls", "goDir", "ahead", "out", "ours", "stopSrc", "what", "style", "label", "name",
         "surveyed", "track", "on", "pair", "shown", "shownOn", "flags", "stop", "heading")


def lifted(img):
    """The picture with its shade taken out, so that what lies in a street's shadow reads like the rest: the light over
    each place (the median round it) divided out of the brightness, the colour's noise smoothed, the edges sharpened."""
    from scipy import ndimage as nd
    grey = np.array([0.299, 0.587, 0.114])
    x = img / 255.0
    bright = nd.gaussian_filter(x, (0.7, 0.7, 0)) @ grey + 1 / 255
    colour = nd.gaussian_filter(x, (2.2, 2.2, 0)) + 1 / 255
    colour /= (colour @ grey)[..., None]
    light = nd.gaussian_filter(nd.median_filter(bright[::8, ::8], 9, mode="nearest"), 2, mode="nearest")
    light = nd.zoom(light, [a / b for a, b in zip(bright.shape, light.shape)], order=1)
    out = bright * (0.42 / np.maximum(light, 0.02)) ** LIFT
    out += (out - nd.gaussian_filter(out, 3)) * 1.2
    return (np.clip(out[..., None] * (1 + (colour - 1) * 0.8), 0, 1) * 255).astype(np.uint8)


def pictures(city, ride, only=None, photo=None, out=OUT, lift=False, fetch=False, log=print, flight="leafoff"):
    from PIL import Image
    import lane_marks
    photo = photo or lane_marks.Photo(flight, fetch=fetch, log=log)
    out = os.path.join(out, *([flight] if flight != "leafoff" else []), *(["lifted"] if lift else []))
    line, first, last = RIDES[ride]
    pieces, shape, length = way(city.routes, line, first, last)
    w = Way(city.net, pieces)
    things = city.things(w)
    folder = os.path.join(out, ride)
    os.makedirs(folder, exist_ok=True)
    places = windows(w.length)
    n = 0
    for k, s in enumerate(places):
        if only and k not in only:
            continue
        view = View(w, s)
        img = view.photo(photo)
        if img is None:
            log(f"route_review: {ride} {k}: a tile of the photo is not held (--fetch asks for it)")
            continue
        img = lifted(img) if lift else img
        bare, over = Image.fromarray(img), Image.fromarray(img)
        numbers = draw(over, view, city, w, things)
        both = Image.new("RGB", (view.w * 2 + 8, view.h), (0, 0, 0))
        both.paste(bare, (0, 0))
        both.paste(over, (view.w + 8, 0))
        both.save(os.path.join(folder, f"{k:03d}.jpg"), quality=88)
        with open(os.path.join(folder, f"{k:03d}.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"ride": ride, "picture": k, "s": s, "at": [round(view.x, 2), round(view.y, 2)],
                       "heading": [round(view.hx, 4), round(view.hy, 4)], "scale": SCALE, "size": [view.w, view.h],
                       "things": {q: {f: t[f] for f in TELLS if t.get(f) is not None and t[f] != ""} for q, t in numbers.items()}},
                      fh, ensure_ascii=False, indent=0)
        n += 1
    log(f"route_review: {ride}: line {line} ({shape}), {length:.0f} m, {len(places)} close-ups, {n} written to {folder}; "
        f"{photo.asked} tiles fetched")
    return things


# ---------------------------------------------------------------- the readings, their cards and their table
# a rule that makes faults: where it is, what it does. (`gather` takes a fault's by its class and its thing, `rule_of`;
# checked.json's `rule` says otherwise)
RULES = {
    "support-gap": ("tools/catenary.py Rule.fill (SURVEY_GAP x interval)",
                    "a gap of over 1.5 spans (37.5 m on the straight; since #1487 1.9 spans there) between two surveyed supports gets the rule's own between them"),
    "support-place": ("tools/catenary.py Rule.supports, Rule.anchor", "across from a surveyed support alone on its side the rule stands "
                      "one of its own, past the tracks and the roadway of OSM's centre lines and widths"),
    "support-source": ("tools/catenary.py survey_points", "which surveyed poles are supports of the overhead line"),
    "support-second": ("tools/catenary.py Rule.surveyed, Rule.supports", "which surveyed supports carry the wire: on a side the one nearest "
                       "the tracks alone, another less than half a span along is not drawn, nor a pole over 9 m out with no place across"),
    "support-arm": ("tools/catenary.py city_records, one_arm, outer", "which tracks a surveyed pole's arm or span holds, and where along them"),
    "tram-pole": ("tools/city_heads.py pole_of, spot", "a tram head without a survey point within 4 m of the spot 5.5 m past its stop line "
                  "stands on that spot, 3.4 m right, or at the crossing it guards, whatever the surface there"),
    "tram-line": ("tools/placement.py signal rules (junctionEdge, platformHang, platformHead ...)", "a tram's stop line from OSM's signal "
                  "node and the junction's edge, the painted line not asked"),
    "car-pole": ("tools/street_heads.py car_heads (kerb_out, CAR_REACH)", "a car head without a survey point near stands past OSM's lanes "
                 "by 2.1 m, whatever the surface there"),
    "car-line": ("tools/street_graph.py approaches (EDGE_AT)", "a cars' stop line at OSM's signal node or the zebra before the junction, "
                 "else a set distance before its node; the painted line not asked"),
    "car-head": ("tools/street_heads.py signalled_junctions, car_heads", "which approaches of which junctions have car heads"),
    "walk-pole": ("tools/street_heads.py walker_heads, walk_segments", "the walkers' heads: which segments of a crossing have them, and "
                  "1-2 m past its end"),
    "zebra-tracks": ("tools/tile_zebras.py placed (OFF_TRACK, OFF_TRACK_END)", "no bar on a tram track"),
    "zebra-osm": ("tools/city_osm.py road (`z`)", "which of OSM's crossing ways are zebras"),
    "zebra-bars": ("tools/tile_zebras.py bars", "the bars stand square to OSM's way, along the whole of it"),
    "platform": ("tools/stop_platform.py", "a stop's platform strip: one width and the platform's length"),
    "shelter": ("tools/stop_platform.py (`shelter`)", "a stop's shelter where the survey has none: whether and where"),
    "sign": ("tools/stop_points.py", "a stop's sign and the point its trams stop at"),
    "track": ("tools/network.py", "the tracks' centre lines"),
    "twice": ("tools/city_heads.py share_poles", "heads near each other share a pole; a head and an overhead-line pole never do"),
    "fact": ("tools/city_heads.py fact_of", "the maintainer's mark of a tram head (data/truth.json tramSignals `pole`) is its pole's place, also "
             "where the head hangs on an arm over the lane (a car head's mark has `arm` for that, a tram's nothing)"),
    "one-off": ("", "no rule: a place of its own"),
}
# a fault's class: its title, and the rule of a thing's kind (`*`: any)
CLASSES = {
    "head_off": ("a head off its real pole", {"tram": "tram-pole", "car": "car-pole", "walk": "walk-pole"}),
    "head_in_road": ("a head's pole in the roadway, on a zebra or on a track", {"tram": "tram-pole", "car": "car-pole", "walk": "walk-pole"}),
    "head_missing": ("a signal the photo shows and the build lacks", {"*": "car-head"}),
    "head_false": ("a head where there are no signals", {"tram": "tram-line", "car": "car-head", "walk": "walk-pole"}),
    "head_double": ("two heads or poles for one", {"tram": "tram-pole", "car": "car-pole", "walk": "walk-pole"}),
    "stop_line_off": ("a stop line off the painted one", {"tram": "tram-line", "car": "car-line"}),
    "support_in_road": ("an overhead-line pole in the roadway", {"*": "support-place"}),
    "support_off": ("an overhead-line pole off its real place", {"*": "support-place"}),
    "support_false": ("an overhead-line pole where none stands", {"*": "support-place"}),
    "support_missing": ("an overhead-line pole the build lacks", {"*": "support-source"}),
    "support_double": ("two overhead-line poles for one", {"*": "support-place"}),
    "support_arm": ("a pole's arm or span other than the photo's", {"*": "support-arm"}),
    "platform_off": ("a platform strip off the platform", {"*": "platform"}),
    "platform_missing": ("a platform the build lacks", {"*": "platform"}),
    "sign_off": ("a stop's sign off its pole", {"*": "sign"}),
    "stop_point_off": ("the point the tram stops at off the platform's end", {"*": "sign"}),
    "shelter_off": ("a shelter off the real one", {"*": "shelter"}),
    "shelter_missing": ("a shelter the build lacks", {"*": "shelter"}),
    "shelter_false": ("a shelter where none stands", {"*": "shelter"}),
    "zebra_missing": ("a painted zebra with no bars", {"*": "zebra-osm"}),
    "zebra_tracks": ("a zebra painted across the tracks that ours leaves out there", {"*": "zebra-tracks"}),
    "zebra_off": ("a zebra turned or off the painted one", {"*": "zebra-bars"}),
    "zebra_false": ("bars where nothing is painted", {"*": "zebra-bars"}),
    "track_off": ("a track off the real one", {"*": "track"}),
    "other": ("another fault", {"*": "one-off"}),
}
SURE = ("high", "medium", "low")
SAME = 6.0       # m: two readings of a class this near with no thing named are one
ON_SURVEY = 1.0  # m: a pole read this near a surveyed point is that one (the photo lies up to 1.5 m off on a bridge's
                 # deck). The place then is the survey's. The close-ups draw the archive's unused signals (U) and lamp posts,
                 # so such a reading says which of the points it is, and is no measure of the archive (#1490)
SIGNALS, POLES = (605250,), (606010, 706010, 606021, 606560, 606570)   # the archive's kinds (tools/features.py DTMP)
SET, ISSUE, LINE = "first-rides.json", 1487, "city"
AS_READ = "as read: it stands at the blue mark"
NONE_THERE = "as read: there is none here"    # (of a false thing only: it takes a head out)
NOT_HERE = "as read: ours is wrong, the right place is not seen"
SO = "as read: this is a fault"
FINE = "no fault: the build has it right"
ELSE = "elsewhere: click where it is"
BY_PHOTO = "photo"    # a settled reading's `by`
READ_ON = {"april": "read on IPR's orthophoto of 7-8 April 2026", "june": "read on IPR's orthophoto of 8 June 2024",
           "both": "read on IPR's orthophotos of 7-8 April 2026 and 8 June 2024"}    # by the flight that shows it (`seen`)
WORD = "settled on the maintainer's word of 2026-12-23 that what the photo shows may be"
UNSURE = "unsure"
MOVED = 3.0      # m: an answer given on a card whose pin has moved further since is asked again
RULE_S = "confirmed, for its rule to mend"
# the faults an answer with a place settles: the thing itself is the one placed (not a missing head's neighbours, a
# doubled one's twin, an arm)
HEAD_FACTS = ("head_off", "head_in_road", "head_false", "stop_line_off")
SUPPORT_FACTS = ("support_off", "support_in_road", "support_missing", "support_false")
OURS, READ = "#ffd60a", "#3e9dff"
READ_NOTE = " A `source` that says it was read on the orthophoto (#1487) is not the maintainer's own answer."   # (of every section)
WAS_NOTE = " `lineWas`: where the build had the stop line a fact moved; `poleWas`: the pole a later answer replaced (tools/route_review.py, #1487)."
HOW_NOTE = " `how`: placed on the map, confirmed as marked (the mark's source in brackets) or read on the orthophoto."
MORE_NOTES = {"tramSignals": (READ_NOTE, WAS_NOTE), "streetHeads": (READ_NOTE, WAS_NOTE), "tractionPoles": (READ_NOTE, HOW_NOTE)}
NOTES = {"zebraTracks": "OSM's painted crossings (`id`, the way) whose zebra a photo shows painted across the tram tracks, read at `at` "
         "(x, y in the city frame, tools/geo.py). tools/tile_zebras.py draws their bars over the tracks too; at every other crossing it "
         "leaves them out there, as Prague paints some across and some not (the maintainer, 2026-12-23, #1487)." + READ_NOTE}


def pixel_place(doc, u, v):
    """The city place (x, y) of pixel (u, v) of the right half of the picture `doc` (its .json)."""
    w, h = doc["size"]
    right, up = (u - w - 8 - w / 2) / doc["scale"], (h / 2 - v) / doc["scale"]
    hx, hy = doc["heading"]
    return doc["at"][0] + right * hy + up * hx, doc["at"][1] - right * hx + up * hy


def rule_of(cls, things):
    """The key in RULES of a fault of class `cls` on `things` (their records)."""
    by = CLASSES[cls][1]
    if "support-place" in by.values() and things and things[0].get("by"):
        return "support-gap" if any(t.get("by") == "gap" for t in things) else "support-place"
    if any(t["kind"] == "tram" and t.get("src") == "fact" and by.get("tram") == "tram-pole" for t in things):
        return "fact"
    return next((by[t["kind"]] for t in things if t["kind"] in by), by.get("*") or next(iter(by.values())))


def archive(path=None):
    """[(x, y, kind, id)] of the archive's signals and poles; none where the checkout has no raw/."""
    from geo import Frame
    path = path or os.path.join(ROOT, "raw", "dtmpoints", "city.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        got = [(q["geometry"], q["attributes"]) for q in json.load(f)["features"] if q["attributes"]["ctmtp_kod"] in SIGNALS + POLES]
    xs, ys = Frame().xy(np.array([g["y"] for g, _ in got]), np.array([g["x"] for g, _ in got]))
    return [(float(x), float(y), a["ctmtp_kod"], f"dtmp:{a['objectid']}") for x, y, (_, a) in zip(xs, ys, got)]


def on_survey(place, points, kinds):
    """The archive's point a pole read at `place` stands on: of `kinds` within ON_SURVEY m, a signal before a pole, then
    the nearest; None where there is none."""
    near = [(q[2] not in SIGNALS, math.dist(place, q[:2]), q) for q in points if q[2] in kinds and math.dist(place, q[:2]) <= ON_SURVEY]
    return min(near)[2] if near else None


def surveyed(root=ROOT):
    """[(x, y, id)] of the overhead line's supports a source has (tools/catenary.py survey_points), the placed ones of
    data/truth.json left out; none where the checkout has no raw/."""
    import catenary
    if not os.path.exists(os.path.join(root, "raw", "dtm-ti-wms", "supports.json")):
        return []
    return [(x, y, m["sid"] + (f" ({m['label']})" if m.get("label") else "")) for x, y, _, m in catenary.survey_points(root) if m["source"] != "truth"]


def gather(folder=OUT, log=print, points=None, supports=None):
    """The readers' files (read/*.json) as one list of faults in the city's frame, each once, checked.json over them.
    points: the archive's (`archive`); supports: the overhead line's surveyed ones (`surveyed`): a pole read where one
    stands needs no fact, the build has it and leaves it out (the rule `support-second`).

    checked.json is the second reading: {fault id: {"drop": why}} for a reading that does not hold, or the fields read
    otherwise ("class", "rule", "text", "sure", "place"); an id it alone has is a fault added ("ride" and "s" needed)."""
    from geo import ORIGIN
    supports = (surveyed() if points is None else []) if supports is None else supports
    points = archive() if points is None else points
    docs, things = {}, defaultdict(dict)
    for ride in RIDES:
        for path in sorted(glob.glob(os.path.join(folder, ride, "[0-9]*.json"))):
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
            docs[ride, doc["picture"]] = doc
            for number, t in doc["things"].items():
                kind = next(k for k, c in LETTER.items() if c == number[0])
                things[ride].setdefault(t["id"], {**t, "kind": kind})
    faults, read = {}, defaultdict(dict)
    for path in sorted(glob.glob(os.path.join(folder, "read", "*.json"))):
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        for r in got["read"]:
            read[r["ride"]][r["picture"]] = r.get("hard") or ""
        for f in got["faults"]:
            doc = docs[f["ride"], f["picture"]]
            mine = [things[f["ride"]][i] for i in f["ids"] if i in things[f["ride"]]]
            real = pixel_place(doc, *f["real_px"]) if f.get("real_px") else None
            at = (mine[0]["x"], mine[0]["y"]) if mine else real
            if at is None:
                log(f"route_review: {f['ride']} {f['picture']} {f['class']}: neither a thing nor a place, left out")
                continue
            key = "+".join(sorted(t["id"] for t in mine)) or f"{at[0] + ORIGIN[0]:.0f},{at[1] + ORIGIN[1]:.0f}"
            fault = {"id": f"{f['class']}:{key}", "class": f["class"], "ride": f["ride"], "picture": f["picture"],
                     "s": mine[0]["s"] if mine else doc["s"], "x": round(at[0], 2), "y": round(at[1], 2),
                     "things": [{k: t[k] for k in ("id", "kind", "x", "y", "src", "by", "stop", "heading") if k in t} for t in mine],
                     "place": [round(v, 2) for v in real] if real else None, "rule": rule_of(f["class"], mine),
                     "text": f["text"], "sure": f["sure"]}
            ids = {t["id"] for t in mine}
            twin = next((o for o in faults.values() if o["ride"] == f["ride"] and o["class"] == f["class"] and (
                ids & {t["id"] for t in o["things"]} if ids or o["things"] else math.dist(at, (o["x"], o["y"])) <= SAME)), None)
            if twin is None:
                faults[fault["id"]] = fault
            elif SURE.index(fault["sure"]) < SURE.index(twin["sure"]):    # (the neighbours overlap: the surer reading)
                del faults[twin["id"]]
                faults[fault["id"]] = fault
    checked = os.path.join(folder, "checked.json")
    dropped = {}
    if os.path.exists(checked):
        with open(checked, encoding="utf-8") as f:
            for i, c in json.load(f).items():
                if "drop" in c:
                    if i in faults:
                        dropped[i] = {**faults.pop(i), "drop": c["drop"]}
                    else:
                        log(f"route_review: checked.json drops {i}, which no reader has")
                    continue
                old = faults.pop(i, {"id": i, "picture": None, "things": [], "place": None, "sure": "high"})
                new = {**old, **c}
                if new["class"] != old.get("class"):
                    new["rule"] = c.get("rule") or rule_of(new["class"], new["things"])
                    new["id"] = f"{new['class']}:{i.split(':', 1)[1]}"
                faults[new["id"]] = new
    unused = [(t["x"], t["y"], SIGNALS[0], t["id"]) for q in things.values() for t in q.values() if t["kind"] == "unused"]
    for f in faults.values():    # (a pole's own place; a painted line has none)
        kinds = SIGNALS + POLES if f["class"] in ("head_off", "head_in_road") else POLES if f["class"] in SUPPORT_FACTS else ()
        on = on_survey(f["place"], unused + points, kinds) if f["place"] and kinds else None
        if on:
            f.update(readAt=f["place"], place=[round(on[0], 2), round(on[1], 2)], onSurvey=on[3])
        has = min((q for q in supports if math.dist(q[:2], f["place"]) <= ON_SURVEY), key=lambda q: math.dist(q[:2], f["place"]),
                  default=None) if f["class"] in ("support_missing", "support_off") and f["place"] else None
        if has:
            f.update(rule="support-second", held=f"the survey has this pole, {has[2]}, and the rule leaves it out")
    order = list(RIDES)
    out = {"faults": sorted(faults.values(), key=lambda f: (order.index(f["ride"]), f["s"], f["id"])),
           "dropped": sorted(dropped.values(), key=lambda f: (order.index(f["ride"]), f["s"], f["id"])),
           "read": {r: {str(k): v for k, v in sorted(read[r].items())} for r in RIDES}}
    return out


def table(got):
    """[(rule, {class: {ride: faults}}, faults, things)] by the rule, the one with the most faults first."""
    by = defaultdict(lambda: defaultdict(Counter))
    things = Counter()
    for f in got["faults"]:
        by[f["rule"]][f["class"]][f["ride"]] += 1
        things[f["rule"]] += max(1, len(f["things"]))
    n = {r: sum(sum(c.values()) for c in cs.values()) for r, cs in by.items()}
    return [(r, {c: dict(v) for c, v in sorted(by[r].items())}, n[r], things[r]) for r in sorted(by, key=lambda r: (-n[r], r))]


def printed(got, log=print):
    rides = list(RIDES)
    log("| Fault | " + " | ".join(rides) + " | Rule that makes it |\n|---|" + "---:|" * len(rides) + "---|")
    n = Counter((f["class"], f["rule"], f["ride"]) for f in got["faults"])
    for cls, rule in sorted({(c, r) for c, r, _ in n}, key=lambda k: (list(CLASSES).index(k[0]), k[1])):
        log(f"| {CLASSES[cls][0]} (`{cls}`) | " + " | ".join(str(n[cls, rule, r]) for r in rides)
            + f" | {RULES[rule][0] or RULES[rule][1]} |")
    log("\nBy rule:")
    for k, (rule, cs, faults, things) in enumerate(table(got), 1):
        log(f"{k}. {rule}: {faults} faults, {things} things ({', '.join(f'{c} {sum(v.values())}' for c, v in cs.items())}): "
            f"{RULES[rule][0]}: {RULES[rule][1]}")
    log(f"\n{len(got['faults'])} faults, {len(got['dropped'])} readings dropped on the second reading; pictures read: "
        + ", ".join(f"{r} {len(v)}" for r, v in got["read"].items()))


def marked(fault, thing):
    """Whether `thing` stands where the maintainer placed it, in the way the fault says is wrong."""
    return thing.get("src") == "fact" and fault.get("fault", fault.get("class")) != "stop_line_off"


def cards(got):
    """The findings of the review set: a card a fault, its thing marked yellow and the place read on the photo blue.
    The first answer writes nothing: where the reading's own would write a fact, `no fault` stands before it (#1490)."""
    out = []
    for f in got["faults"]:
        marks = []
        for t in f["things"]:
            stop = f["class"] == "stop_line_off" and t.get("stop")
            x, y = t["stop"] if stop else (t["x"], t["y"])
            whose = "the maintainer's own mark" if marked(f, t) else "ours"
            marks.append({"x": x, "y": y, "label": f"{whose}: the stop line" if stop else whose, "color": OURS})
        placed = f["class"] not in ("zebra_missing", "zebra_tracks", "zebra_off", "zebra_false", "platform_off", "support_arm", "other")
        if f["place"]:
            label = "read on the photo" if not f.get("onSurvey") else "the survey's own pole" + (", read there on the photo" if f["sure"] != "low" else "")
            marks.append({"x": f["place"][0], "y": f["place"][1], "label": label, "color": READ})
        first = SO if not placed else AS_READ if f["place"] else NONE_THERE if f["class"].endswith("_false") else NOT_HERE
        options = [first, FINE, *([ELSE] if placed else []), UNSURE]
        out.append({"kind": KIND, "id": f["id"], "class": f["rule"], "title": f"{f['ride']}, {f['s']:.0f} m: {CLASSES[f['class']][0]}",
                    "x": f["x"], "y": f["y"], "mag": len(SURE) - SURE.index(f["sure"]), "status": "review", "marks": marks,
                    "options": options, "place_options": {ELSE: 1} if placed else {}, **({"pick": True} if placed else {}),
                    "info": f"{f['text']} (read {f['sure']}; the rule: {RULES[f['rule']][1]})",
                    "rule": f["rule"], "fault": f["class"], "things": f["things"], "place": f["place"], "ride": f["ride"], "s": f["s"],
                    "sure": f["sure"], "reading": first, **{k: f[k] for k in ("held", "onSurvey", "ways") if f.get(k)}})
        c = out[-1]
        c["fact"], writes = any(gives(c, v) for v in options), gives(c, first)
        if writes:
            c["options"] = [FINE, first, *options[2:]]
        own = any(marked(f, t) for t in f["things"])
        c["info"] += (f" No fact of this place is written: {f['held']}." if f.get("held") else
                      " The answer is for the rule: no fact of this place is written." if not c["fact"] else
                      (f" Suggested: \"{first}\". It becomes" if f["sure"] != "low" else f" The reading is a guess; \"{first}\" becomes")
                      + " a fact of this place" + (" in place of the maintainer's own mark; \"no fault\" keeps the mark." if own else ".")
                      if writes else " Only a place clicked becomes a fact" + (", in place of the maintainer's own mark." if own else "."))
    return out


def newest(folder, found):
    """{card id: the newest answer} of the cards `found`, from the lines' stores and the city's (the set opens on the
    city's page, whose answers are reports/reviews/city.json's)."""
    out = {}
    for path in sorted(glob.glob(os.path.join(folder, "line*.json"))) + glob.glob(os.path.join(folder, "city.json")):
        with open(path, encoding="utf-8") as f:
            items = json.load(f)["items"]
        for r in items.values() if isinstance(items, dict) else items:
            if r.get("kind") == KIND and r.get("id") in found and r.get("v") and r.get("t", 0) >= out.get(r["id"], r).get("t", 0):
                out[r["id"]] = r
    return out


def gives(card, v):
    """Whether the answer `v` of a card writes a fact."""
    return not isinstance(facts_of(card, {"v": v, "px": card["x"], "py": card["y"]}), str)


def second_readings(listed):
    """{reading: {on, by, blind, crops}}: who read each again, of second.json's [{on, by, blind, read: {reading: its crops}}]."""
    out = {}
    for r in listed:
        for i, crops in r["read"].items():
            if i in out:
                raise SystemExit(f"route_review: second.json has {i} twice")
            out[i] = {"on": r["on"], "by": r["by"], "blind": r["blind"], **({"crops": crops} if crops else {})}
    return out


def unfit(card, a):
    """Why the photo does not settle a card as settled.json's `a` says ({v, look, seen}, `again` its second reading's
    record); None where it does. What writes a fact, or says there is nothing, needs more than what stays its rule's (#1490)."""
    v, seen = a.get("v"), a.get("seen")
    if v not in card["options"] or v in (ELSE, UNSURE):
        return f"{v!r} is no answer the photo gives: {card['options']}"
    if v == NONE_THERE and seen != "both":
        return "that there is none needs the spot clear on both flights (seen: both)"
    if not gives(card, v):
        return None
    if seen not in READ_ON:
        return f"a fact names the flight that shows it (seen: {', '.join(READ_ON)})"
    again = a.get("again")
    if card["sure"] != "high" and not (again and (again["blind"] or seen == "both")):
        return (f"a reading {card['sure']} of itself gives a fact only where a second reader read the same (second.json), "
                "one who knew the first reading on both flights")
    if any(marked(card, t) for t in card["things"]):
        return "the maintainer placed it: a card asks"
    return None


def settled_cards(every, settled, second=()):
    """The cards a closer look settled, each with its answer `v`, `by` the photo and what settled it (`look`); `again`
    is who read it a second time, from second.json alone: a reading that says so of itself is refused (#1490)."""
    out, twice = [], second_readings(second)
    for i in twice:
        if i not in settled:
            raise SystemExit(f"route_review: second.json names {i}, which settled.json does not settle")
    for i, a in settled.items():
        if "again" in a:
            raise SystemExit(f"route_review: settled.json, {i}: a second reading is recorded in second.json, with who read it and when")
        a = {**a, **({"again": twice[i]} if i in twice else {})}
        if i not in every:
            raise SystemExit(f"route_review: settled.json names {i}, which is no reading (--gather)")
        c = every[i]
        why = unfit(c, a)
        if why:
            raise SystemExit(f"route_review: settled.json, {i}: {why}")
        out.append({**{k: c[k] for k in ("id", "title", "x", "y", "rule", "fault", "things", "place", "ride", "s", "options", "sure", "held", "onSurvey", "ways") if c.get(k) is not None},
                    "v": a["v"], "by": BY_PHOTO, "look": a["look"], **{k: a[k] for k in ("seen", "again") if a.get(k)}})
    return sorted(out, key=lambda c: (list(RIDES).index(c["ride"]), c["s"], c["id"]))


def write_set(got, graph, root=ROOT, reviews=None, log=print, settled=None, second=()):
    """The set: every card that asks for a place's fact, and of the others a sample a rule (tools/review_rule.py), the
    answers in reports/reviews/ counted. A card answered leaves it: --import first. settled, second: settled.json's
    and second.json's."""
    import review_rule
    from atomic import replacing
    every = {c["id"]: c for c in cards(got)}
    done = settled_cards(every, settled or {}, second)
    said = {**{c["id"]: c for c in done}, **newest(reviews or os.path.join(root, "reports", "reviews"), every)}
    members, rules = defaultdict(list), {}
    for i, c in every.items():
        place = c["fact"] and c["fault"] != "support_false"    # (confirmed, a false support is its rule's to take away)
        cls = f"{c['class']} place" if place and i not in {q["id"] for q in done} else c["class"]
        members[cls].append(i)
        rules[cls] = None if cls.endswith(" place") else f"the readings hold and the rule is to be mended: {RULES[c['class']][1]}"
        c["class"] = cls
    said = {i: None if r["v"] == UNSURE else r["v"] != FINE for i, r in said.items()}
    classes, asked, _ = review_rule.plan(dict(sorted(members.items())), rules, said)
    found = [{**c, "class": asked[i]} for i, c in every.items() if i in asked]
    path = os.path.join(root, "reports", "review", SET)
    doc = {"schema": 1, "issue": ISSUE, "line": LINE, "graph": graph, "title": "The two first rides' routes read on the orthophoto",
           "rule": "Is what was read on the photo so?", "answer_key": "id",
           "photo": "IPR's orthophoto of 7-8 April 2026, 5 cm a pixel", "read": got["read"], "classes": classes, "findings": found,
           "byRule": sorted(set(every) - set(asked) - set(said)), **({"settled": done} if done else {})}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    log(f"{SET}: {len(found)} cards of {len(every)} faults, {sum(c['fact'] for c in found)} of them can give a fact; "
        f"{len(done)} settled on the photo, {len(doc['byRule'])} left to their rule")
    return doc


def head_facts(card, place, none, answer, source):
    """The facts [(section, fact)] of the heads of a card: `place` where the head or its stop line is, `none`: no head."""
    line, out = card["fault"] == "stop_line_off", []
    for t in card["things"]:
        same = {"class": card["fault"], "x": t["x"], "y": t["y"], **({"lineWas": t["stop"]} if line and t.get("stop") else {}), "source": source}
        if t["kind"] == "tram":
            node, _, key = t["id"].split("#")[0].partition("@")
            fact = {"id": t["id"].split("#")[0], "node": int(node), "edge": int(key[:-1]), "dir": 1 if key[-1] == "+" else -1,
                    "toward": t["heading"], "head": not none, **({} if none else {"at" if line else "pole": place}), "answer": answer, **same}
            out.append(("tramSignals", fact))
        elif t["kind"] in ("car", "walk"):
            out.append(("streetHeads", {"id": t["id"], "kind": t["kind"], "head": not none,
                                        **({} if none else {"stop" if line else "pole": place}), "answer": answer, **same}))
    return out


def onto(old, new):
    """A head's new answer on the fact it has already: that one's own class, answer and source stay, the new source after
    them; the head, its pole or its stop line are the new answer's, a pole it replaces kept as `poleWas`, the place the
    build had its stop line at as `lineWas`."""
    if not old:
        return new
    source = old["source"] if new["source"] in old["source"] else f"{old['source']}; {new['source']}"
    was = {"poleWas": old["pole"]} if new.get("pole") and old.get("pole") and new["pole"] != old["pole"] else {}
    return {**old, **{k: new[k] for k in ("head", "pole", "at", "stop", "lineWas") if k in new}, **was, "source": source}


def facts_of(card, r):
    """[(section of data/truth.json, fact)] of a card's answer, or why it gives none (a string)."""
    v = r["v"]
    if v == UNSURE or v not in card["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    if math.dist((r.get("x", card["x"]), r.get("y", card["y"])), (card["x"], card["y"])) > MOVED:
        return "given on another build's card (its pin moved): ask again"
    if v == FINE:
        return "the reading does not hold: the build has it right"
    if v == ELSE and "px" not in r:
        return "its place was not placed"
    if card.get("held"):
        return f"held: {card['held']}"
    if v == NOT_HERE:    # (a head whose pole or line is wrong is still a head)
        return f"{RULE_S}: {RULES[card['rule']][0] or 'none'}"
    place = [round(r["px"], 2), round(r["py"], 2)] if v == ELSE else card.get("place")
    when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
    source = f"the maintainer's answer, reports/review/{SET} ({when}, #{ISSUE}): {v}" + (f"; note: {r['note']}" if r.get("note") else "")
    if r.get("by") == BY_PHOTO:
        at = f", the pole the archive has there ({card['onSurvey']})" if card.get("onSurvey") else ""
        a = r.get("again")
        again = (f"; read the same by a second reader {'not told' if a['blind'] else 'who knew'} the first reading ({a['by']}, {a['on']})") if a else ""
        source = f"{READ_ON.get(r.get('seen'), READ_ON['both'])}{at}, {WORD} (reports/review/{SET}, #{ISSUE}): {r['look']}{again}"
    if card["fault"] in HEAD_FACTS and (v != NONE_THERE or card["fault"] == "head_false"):
        got = head_facts(card, place, v == NONE_THERE, v, source)
        if got:
            return got
    if card["fault"] == "zebra_tracks" and card.get("ways"):    # (OSM's crossing: tools/tile_zebras.py painted_over)
        return [("zebraTracks", {"id": w, "at": card["place"], "source": source}) for w in card["ways"]]
    if card["fault"] in SUPPORT_FACTS and place and v in (AS_READ, ELSE):
        if any(not t["src"].startswith("rule") for t in card["things"]):    # (it would stand beside the survey's, which stays)
            return "held: the survey's own pole stands there, and a placed one does not take it away"
        return [("tractionPoles", {"id": card["id"], "x": place[0], "y": place[1], "how": "read on the orthophoto", "source": source})]
    return f"{RULE_S}: {RULES[card['rule']][0] or 'none'}"


READERS = {"zebraTracks": "tools/tile_zebras.py painted_over: the crossings whose bars go over the tram tracks too; tools/route_review.py "
                          "--import writes it (#1487)"}


def do_import(root=ROOT, reviews=None, log=print):
    """The answers into data/truth.json: a head's pole or stop line (tramSignals, streetHeads) and an overhead-line pole
    (tractionPoles), a crossing painted across the tracks (zebraTracks). The other faults are their rules': listed, no
    fact written. The set's settled readings are answers too, the maintainer's own before them."""
    from city_stops_review import write_section
    with open(os.path.join(root, "reports", "review", SET), encoding="utf-8") as f:
        doc = json.load(f)
    done = {c["id"]: c for c in doc.get("settled", ())}
    found = {**done, **{c["id"]: c for c in doc["findings"]}}
    path = os.path.join(root, "data", "truth.json")
    with open(path, encoding="utf-8") as f:
        truth = json.load(f)
    part = {"tramSignals": "facts", "streetHeads": "facts", "tractionPoles": "poles", "zebraTracks": "ways"}
    new = defaultdict(list)
    answers = {**done, **newest(reviews or os.path.join(root, "reports", "reviews"), found)}
    for i, r in sorted(answers.items()):
        got = facts_of(found[i], r)
        if isinstance(got, str):
            log(f"  {i}: {got}")
            continue
        for section, fact in got:
            new[section].append(fact)
    for section, facts in new.items():
        truth.setdefault(section, {"note": NOTES.get(section, ""), part[section]: []})
        old = {f["id"]: f for f in truth[section][part[section]]} if section != "tractionPoles" else None
        if old is None:    # (a card of tools/pole_review.py has many poles of one id: only this set's are replaced)
            ids = {f["id"] for f in facts}
            kept = [f for f in truth[section]["poles"] if f["id"] not in ids] + facts
        else:    # (a head's pole and its stop line are two cards, and a fact another review gave stays in the rest)
            for f in facts:
                same = next((q for q in old.values() if section == "tramSignals" and q["node"] == f["node"] and q.get("toward")
                             and q["toward"][0] * f["toward"][0] + q["toward"][1] * f["toward"][1] > 0.5), None)
                i = f["id"] if f["id"] in old or same is None else same["id"]    # (a fact of an earlier graph's edge: city_heads.fact_of)
                read, was = tuple(READ_ON.values()), old.get(i)
                if was and f["source"].startswith(read) and not was["source"].startswith(read):
                    lost = [k for k in ("pole", "at", "stop") if was.get(k) and f.get(k) and was[k] != f[k]]
                    if lost:
                        raise SystemExit(f"route_review: {i}: the photo's reading would replace the maintainer's {', '.join(lost)}: a card asks")
                old[i] = f if section == "zebraTracks" else onto(old.get(i), f)
            kept = list(old.values())
        if section in READERS and section not in truth.get("readers", {}):    # (every section names its reader, tools/test_truth.py)
            write_section(path, "readers", {**truth.get("readers", {}), section: READERS[section]})
        note = truth[section].get("note", "")
        note += "".join(q for q in MORE_NOTES.get(section, (READ_NOTE,)) if q not in note)
        write_section(path, section, {**truth[section], "note": note, part[section]: sorted(kept, key=lambda f: (f["id"], f.get("x", 0), f.get("y", 0)))})
        log(f"data/truth.json {section}: {len(facts)} facts")
    return {k: len(v) for k, v in new.items()}


def sheets(got, folder=OUT, half=9.0, cols=3, rows=4, log=print):
    """The faults' own close-ups for the second reading, cols x rows a sheet: the bare photo beside the drawn one,
    `half` m each way of the middle between ours and the place read, the place a blue cross."""
    from PIL import Image, ImageDraw
    r = int(half * SCALE)
    cell = (4 * r + 12, 2 * r + 22)
    place = {}
    for ride in RIDES:
        for k in range(1000):
            path = os.path.join(folder, ride, f"{k:03d}.json")
            if not os.path.exists(path):
                break
            with open(path, encoding="utf-8") as f:
                place[ride, k] = json.load(f)
    n = 0
    for first in range(0, len(got["faults"]), cols * rows):
        sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows))
        for i, f in enumerate(got["faults"][first:first + cols * rows]):
            pts = [tuple(t.get("stop") if f["class"] == "stop_line_off" and t.get("stop") else (t["x"], t["y"])) for t in f["things"]]
            pts += [tuple(f["place"])] if f["place"] else []
            x, y = (sum(p[a] for p in pts) / len(pts) for a in (0, 1)) if pts else (f["x"], f["y"])
            doc = min((d for (q, _), d in place.items() if q == f["ride"]), key=lambda d: math.dist(d["at"], (x, y)))
            hx, hy = doc["heading"]
            dx, dy = x - doc["at"][0], y - doc["at"][1]
            u, v = doc["size"][0] / 2 + (dx * hy - dy * hx) * SCALE, doc["size"][1] / 2 - (dx * hx + dy * hy) * SCALE
            img = Image.open(os.path.join(folder, f["ride"], f"{doc['picture']:03d}.jpg"))
            ox, oy = i % cols * cell[0], i // cols * cell[1]
            box = [int(u - r), int(v - r), int(u + r), int(v + r)]
            for side, off in ((0, 0), (doc["size"][0] + 8, 2 * r + 4)):
                part = img.crop((side, 0, side + doc["size"][0], doc["size"][1])).crop(box)
                sheet.paste(part, (ox + off, oy + 20))
            d = ImageDraw.Draw(sheet)
            if f["place"]:
                dx, dy = f["place"][0] - doc["at"][0], f["place"][1] - doc["at"][1]
                a = ox + 2 * r + 4 + doc["size"][0] / 2 + (dx * hy - dy * hx) * SCALE - box[0]
                b = oy + 20 + doc["size"][1] / 2 - (dx * hx + dy * hy) * SCALE - box[1]
                d.line((a - 9, b, a + 9, b), fill=(0, 160, 255), width=3)
                d.line((a, b - 9, a, b + 9), fill=(0, 160, 255), width=3)
            d.text((ox + 4, oy + 2), f"{first + i} {f['ride']} {doc['picture']} {f['class']} {f['sure']}", fill=(255, 225, 0), font=font(15))
        sheet.save(os.path.join(folder, f"sheet{n:02d}.jpg"), quality=88)
        n += 1
    log(f"route_review: {n} sheets of {len(got['faults'])} faults in {folder}")


def gaps_of(supports, edges):
    """[(gap in m, s, id)] of the rule's poles along a route's `edges` (edge, dir, from, to) that stand in a gap between
    two surveyed stations. supports: {edge: [(m, id, whether the rule's)]}."""
    S, U, s = [], [], 0.0
    for e, _, f, t in edges:
        for m, i, rule in supports.get(int(e), ()):
            if min(f, t) - 1e-6 <= m <= max(f, t) + 1e-6:
                (U if rule else S).append((s + abs(m - f), i))
        s += abs(t - f)
    S = sorted(q for q, _ in S)
    out = []
    for q, i in sorted(U):
        k = bisect.bisect(S, q)
        if 0 < k < len(S) and min(q - S[k - 1], S[k] - q) > STATION:
            out.append((S[k] - S[k - 1], q, i))
    return out


def gap_sample(city, n, apart=400.0, off=150.0, lo=37.5, hi=47.5):
    """n places of the city where the rule fills a gap of lo-hi m, `apart` m from each other and `off` m off the rides, in
    a fixed order of their ids' hashes: [{id, x, y, hx, hy, gap, route}]."""
    import review_rule
    from shapely import Point
    sup, at = defaultdict(list), {}
    for r in groups(city.feat, ("catenary_pole", "wall_rosette", "catenary_node")):
        rule = r["source"].startswith("rule")
        for e, m in [[r["edge"], r["span"]]] + [q[:2] for q in r.get("also") or ()]:
            if e is not None:
                sup[int(e)].append((m, r["id"], rule))
                if rule and r["kind"] == "catenary_pole":
                    at.setdefault(r["id"], (int(e), m))
    found = {}
    for r in city.routes:
        for gap, _, i in gaps_of(sup, r["edges"]):
            if i in at and (i not in found or gap < found[i][0]):
                found[i] = (gap, r["route"])
    rides = [Way(city.net, way(city.routes, *q)[0]).line for q in RIDES.values()]
    out = []
    for i in review_rule.order(found):
        gap, route = found[i]
        x, y = city.net.at(*at[i])
        if lo < gap <= hi and all(q.distance(Point(x, y)) > off for q in rides) and all(math.dist((x, y), (o["x"], o["y"])) > apart for o in out):
            hx, hy = city.net.heading(*at[i])
            out.append({"id": i, "x": x, "y": y, "hx": hx, "hy": hy, "gap": round(gap, 1), "route": route})
            if len(out) == n:
                break
    return out


def gap_sheets(city, sample, folder=None, fetch=False, log=print):
    """The sampled gaps as close-ups, two a sheet, the bare photo beside the drawn one, and their list."""
    from PIL import Image
    import lane_marks
    folder = folder or os.path.join(OUT, "gaps")
    os.makedirs(folder, exist_ok=True)
    photo = lane_marks.Photo(fetch=fetch, log=log)
    sheet, held = None, []
    for k, g in enumerate(sample):
        here = Straight(g["x"], g["y"], g["hx"], g["hy"])
        view = View(here, LONG / 2)
        img = view.photo(photo)
        if img is None:
            log(f"route_review: gap {k} at {g['x']:.0f},{g['y']:.0f}: a tile of the photo is not held (--fetch asks for it)")
        else:
            bare, over = Image.fromarray(img), Image.fromarray(img)
            numbers = draw(over, view, city, here, [t for t in city.things(here) if t["kind"] in ("support", "lamp")])
            held.append({**g, "k": k, "rule": sorted(q for q, t in numbers.items() if t["src"].startswith("rule"))})
            both = Image.new("RGB", (view.w * 2 + 8, view.h + 8))
            both.paste(bare, (0, 0))
            both.paste(over, (view.w + 8, 0))
            sheet = sheet or Image.new("RGB", (both.width, both.height * 2))
            sheet.paste(both, (0, both.height * ((len(held) - 1) % 2)))
        if sheet and (len(held) % 2 == 0 and img is not None or k == len(sample) - 1):
            sheet.resize((sheet.width * 4 // 5, sheet.height * 4 // 5)).save(os.path.join(folder, f"gaps{(len(held) - 1) // 2:02d}.jpg"), quality=88)
            sheet = None
    with open(os.path.join(folder, "gaps.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(held, f, ensure_ascii=False, indent=1)
    log(f"route_review: {len(held)} gaps of the sample in {folder}; {photo.asked} tiles fetched")


def listed(city, log=print):
    """The counts by kind and flag along each ride."""
    for ride, (line, first, last) in RIDES.items():
        pieces, shape, length = way(city.routes, line, first, last)
        things = city.things(Way(city.net, pieces))
        log(f"\n{ride}: line {line} ({shape}), {length:.0f} m")
        for kind in LETTER:
            mine = [t for t in things if t["kind"] == kind]
            flags = Counter(f for t in mine for f in t.get("flags", ()))
            log(f"  {kind:8} {len(mine):4}  " + ", ".join(f"{f}: {n}" for f, n in flags.most_common()))
        off = [t for t in things if t["kind"] == "tram" and t.get("shown") and not t["hidden"]]
        log(f"  tram heads the page stands over {SHOWN:.0f} m from their pole: {len(off)}")
        for t in things:
            if t.get("flags"):
                log(f"    s {t['s']:7.1f}  {t['kind']:8} {t['id']}  {', '.join(t['flags'])}  track {t['track']} m, on {'/'.join(t['on']) or '-'}, "
                    f"{t.get('src')}" + (f", {t['pair'][2]} m from {t['pair'][0]} {t['pair'][1]}" if t.get("pair") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", action="store_true", help="what stands along the rides, by kind, and the flags")
    ap.add_argument("--pictures", action="store_true", help="the close-ups into reports/route-review/")
    ap.add_argument("--gather", action="store_true", help="the readers' files as one list: readings.json, the sheets of the second reading")
    ap.add_argument("--cards", action="store_true", help=f"readings.json as the review set {SET}")
    ap.add_argument("--import", dest="do_import", action="store_true", help="the cards' answers into data/truth.json")
    ap.add_argument("--table", action="store_true", help="readings.json counted by class and by rule")
    ap.add_argument("--ride", choices=sorted(RIDES), help="this ride only")
    ap.add_argument("--gaps", type=int, metavar="N", help="sheets of N gaps the rule fills elsewhere in the city, 37.5-47.5 m long")
    ap.add_argument("--lift", action="store_true", help="with --pictures: the shade taken out, into reports/route-review/lifted/")
    ap.add_argument("--flight", default="leafoff", help="with --pictures: the photo's flight (tools/lane_marks.py FLIGHTS), into its own folder")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for the photo's tiles this machine does not hold")
    ap.add_argument("--only", help="these pictures only (their numbers, a comma between)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not (a.list or a.pictures or a.gather or a.cards or a.table or a.do_import or a.gaps):
        ap.error("--list, --pictures, --gather, --cards, --table, --gaps or --import")
    if a.do_import:
        do_import()
    path = os.path.join(OUT, "readings.json")
    if a.gather:
        from atomic import replacing
        got = gather()
        with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(got, fh, ensure_ascii=False, indent=1)
        sheets(got)
    if a.cards or a.table:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        if a.table:
            printed(got)
        if a.cards:
            looked = {}
            for name in ("settled", "second"):
                file = os.path.join(OUT, f"{name}.json")
                if os.path.exists(file):
                    with open(file, encoding="utf-8") as f:
                        looked[name] = json.load(f)
            write_set(got, load("city.graph.json")["build"], **looked)
    if not (a.list or a.pictures or a.gaps):
        return 0
    city = City()
    if a.gaps:
        gap_sheets(city, gap_sample(city, a.gaps), fetch=a.fetch)
    if a.list:
        listed(city)
    if a.pictures:
        only = {int(v) for v in a.only.split(",")} if a.only else None
        for ride in [a.ride] if a.ride else list(RIDES):
            pictures(city, ride, only, lift=a.lift, fetch=a.fetch, flight=a.flight)
    return 0


if __name__ == "__main__":
    sys.exit(main())
