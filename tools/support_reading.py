# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overhead line's supports read from the orthophoto along the whole tram network, and the build held against them (#1511).

    python -P -E tools/support_reading.py --sun                      # which way shadows fall, from DPP's own poles: sun.json
    python -P -E tools/support_reading.py --plan                     # the pictures of the network: plan.json
    python -P -E tools/support_reading.py --order                    # ... their batches, those with most to settle first
    python -P -E tools/support_reading.py --pictures [--batches 1-20] [--only 12,13]   # (in the heavy queue; goes on where it stopped)
    python -P -E tools/support_reading.py --sun --pictures --flight summer     # the same of the flight of August 2026
    python -P -E tools/support_reading.py --tiles --flight summer    # its tiles alone (--batches as above)
    python -P -E tools/support_reading.py --check FILE [--first]     # a reader's file held to the rules
    python -P -E tools/support_reading.py --agree A B                # two readers' records of the same pictures
    python -P -E tools/support_reading.py --judge                    # the readings against what is known without them
    python -P -E tools/support_reading.py --gather                   # every reading by place: raw/support-reading/
    python -P -E tools/support_reading.py --compare                  # the build against the reading, by line
    python -P -E tools/support_reading.py --unpack                   # the readers' files back from raw/support-reading/readers.json.gz

What a reader is told: docs/research/support-reading.md. What was found: docs/research/support-reading-2026-12.md.

**A picture** is STEP m of track (tools/style_reading.py's strips: every track once, a double track's other one beside it),
the way running to the right, SIDE m either side, `SCALE` px a metre, from the leaf-off flight. A strip's piece that others
already show, or that lies in a tunnel or a hall, has none. NNNN.jpg is the bare photo with rulers, NNNN.lift.jpg the same
with its shade taken out where there is much of it, NNNN.build.jpg the build's supports over it, numbered, without saying what
placed them. NNNN.aug.jpg is the flight of 12 and 13 August 2026, whose light has more contrast and whose masts lean another way, for what
April leaves unclear (the maintainer's advice, 2026-12-24). `u` is m along from the picture's left edge, `v` m up from its middle.

**The sun** (`sun`): a mast's shadow is the best evidence of it. DPP's surveyed poles say which way shadows fall round each
place: the darkest ray from each pole, the median of the SUN_NEAR nearest (`shadow_way`). Its azimuth and the date
give the sun's height, so the length of a mast's shadow (`shadow_length`). Both are drawn beside every picture.

**The ray** (`Ray`): the same measure without a reader. How much darker the shadow's ray from a place is than the ground on both sides
of it. DPP's poles and places with no pole say what a value is worth (--judge). It does not move a read foot: along the shadow, where a
reader errs, it is blind.

**On a deck** the photo, laid on the ground's height, shows everything 1 to 2.5 m off its place (docs/knowledge.md, #1234): what is
read there says that a support stands, not where (`deck`).

**The build** is a features file (--supports, data/city.features.json by default). Nothing here decides where a support stands: that is
tools/catenary.py's and tools/support_fit.py's (#1234), and raw/support-reading/readings.json.gz is a source for them.
"""
import argparse
import datetime
import glob
import gzip
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
import shapely.ops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import route_review as RR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "support-reading")
RAW = os.path.join(ROOT, "raw", "support-reading")
FEATURES = os.path.join(ROOT, "data", "city.features.json")

STEP = 50.0        # m of the way a picture is there for
MARGIN = 2.0       # m more of it shown at each end
SIDE = 22.0        # m either side of the way: as far as a support is looked for (tools/catenary.py SURVEY_LAT)
SCALE = 26         # px a metre (the photo has 14)
SHOWN = 0.95       # share of a piece's samples other pictures hold for it to need none
INNER = 3.0        # m inside a picture's edges a track counts as shown by it
RULER = 40         # px of the rulers
SUNDIAL = 130      # px of the column that says which way shadows fall
SHADE = 62         # mean of a pixel under which it lies in shade (tools/junction_reading.py's measure, PR #1507)
SHADED = 0.12      # share of a picture in shade from which its lifted twin is drawn
BATCH = 12         # pictures a batch
YELLOW, CYAN, BUILD = (255, 225, 0), (0, 235, 235), (255, 120, 0)

FLOWN = datetime.date(2026, 4, 7)    # (tools/lane_marks.py FLIGHTS: 7 and 8 April 2026)
FLOWN_BY = {"leafoff": FLOWN, "summer": datetime.date(2026, 8, 12), "leafoff2024": datetime.date(2024, 4, 7), "true2025": datetime.date(2025, 6, 30)}   # (the summer service still describes itself as 8.6.2024; its
# picture is IPR's archive layer ort_hist_2026, 12 and 13 August, pixel for pixel at six places, 2026-12-24)
SUN_FILE = {"leafoff": "sun.json", "summer": "sun-august.json", "leafoff2024": "sun-2024.json", "true2025": "sun-2025.json"}
ROUND = {"true2025": -60.0}   # degrees from north round which a flight's shadows are looked for (0 for the others): June 2025 was flown in the morning
LATITUDE = 50.08
SUN_NEAR = 15      # poles whose rays give a place's shadow
SUN_CLEAR = 0.25   # the ray's measure from which a pole's own shadow counts
MAST = 8.5         # m: the mast the shadow beside a picture is drawn for

KINDS = {"mast": "a pole that holds the wire: an arm, a span or a gate leads from it to the tracks",
         "gate": "two feet and a beam over the tracks",
         "pole": "a tall pole of the tram's street of which no wire or arm to the tracks is seen"}   # (walls: of 60 known anchors readers had 2)
HOLDS = ("arm", "both", "span", "arm+span", "beam", "?")
SEEN_BY = ("foot", "shadow", "lean", "wire", "august")
SURE = ("high", "medium", "low")
WITH = ("lamp", "signal", "sign")
QUALITY = ("clear", "partly", "unreadable")
SAME = 1.5         # m: a support read this near another reading's is the same one, and a built one this near is where it was read
ALONG = 2.5        # m: ... and this near along the way shadows fall, where a foot is hard to tell from the leaning mast (--judge)
ON_DECK = 3.5      # m: ... and this near on a deck
NEARBY = 4.0       # m: a built support this near a read one with none nearer is that one, off its place
AT_EDGE = 1.5      # m: "none" said of a mark this near a picture's edge says nothing: the mast may stand outside
FROM_EDGE = 6.0    # m: a real support's place told of a mark ("off") counts by itself from this far inside, else with a second word for it
FIRST = "A"        # the first reader; another's places count where the first or the second flight has them too
AGAIN = "E"        # ... who read again, with the second flight, the pictures the first had without it: there this one is the first


# ---------------------------------------------------------------------------------------------------------------------
# the sun

def sun_height(azimuth, day=FLOWN, latitude=LATITUDE):
    """The sun's height (degrees) when shadows fall towards `azimuth` (degrees from north) on that day."""
    n = day.timetuple().tm_yday
    decl = math.radians(23.44) * math.sin(math.radians(360 / 365.24 * (n - 80.5)))
    lat, az = math.radians(latitude), math.radians(azimuth + 180)
    # sin(decl) = sin(lat) sin(h) + cos(lat) cos(h) cos(az)
    a, b = math.sin(lat), math.cos(lat) * math.cos(az)
    return math.degrees(math.asin(math.sin(decl) / math.hypot(a, b)) - math.atan2(b, a))


def shadow_length(azimuth, high=MAST, day=FLOWN):
    """m of the shadow of a mast `high` m tall."""
    return high / math.tan(math.radians(sun_height(azimuth, day)))


class Ray:
    """How much darker the ground is along a shadow's ray from a place than on both sides of it (natural logarithm of the
    brightness; the ray's brighter quarter against the darker side's middle, so that a broad shade gives nothing)."""

    def __init__(self, photo, near=1.0, far=6.0, step=0.1):
        self.photo, self.r = photo, np.arange(near, far, step)

    def fan(self, x, y, azimuths):
        """The measure for each azimuth of an evenly spaced fan (its two ends serve as sides), or None without a photo."""
        a = np.radians(np.asarray(azimuths, float))
        g = self.photo.at(x + np.outer(np.sin(a), self.r), y + np.outer(np.cos(a), self.r))
        if g is None:
            return None
        g = np.log(g.mean(axis=-1) + 8.0)
        mid, bright = np.median(g, axis=1), np.percentile(g, 75, axis=1)
        k = max(1, int(round(10.0 / (azimuths[1] - azimuths[0]))))
        i = np.arange(len(a))
        return np.minimum(mid[np.maximum(i - k, 0)], mid[np.minimum(i + k, len(a) - 1)]) - bright

    def at(self, x, y, azimuth, slack=4.0):
        """The measure at a place whose shadows fall towards `azimuth`, give or take `slack` degrees."""
        fan = np.arange(azimuth - slack - 10.0, azimuth + slack + 10.1, 2.0)
        got = self.fan(x, y, fan)
        return None if got is None else float(got[5:-5].max())

    def best(self, x, y, azimuth, reach=1.0, step=0.2):
        """(measure, x, y) of the best place within `reach` m: the measure less a little for each metre off."""
        out = (-9.0, x, y)
        n = int(round(reach / step))
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                d = math.hypot(i, j) * step
                if d <= reach + 1e-6:
                    v = self.at(x + i * step, y + j * step, azimuth)
                    if v is not None and v - 0.05 * d > out[0]:
                        out = (v - 0.05 * d, x + i * step, y + j * step)
        return out


def known_poles(root=ROOT, features=None):
    """DPP's surveyed poles as the build holds them: [(x, y, id)]."""
    with open(features or os.path.join(root, "data", "city.features.json"), encoding="utf-8") as f:
        feat = json.load(f)
    return [(r["x"], r["y"], r["id"]) for r in RR.groups(feat, ("catenary_pole",)) if r["source"] == "dtm-ti-wms"]


def sun(photo, poles, log=print, far=6.0, middle=0.0):
    """[[x, y, azimuth]] of the poles with a clear shadow, those agreeing with the ones round them."""
    ray, fan, got = Ray(photo, far=far), middle + np.arange(-90.0, 90.1, 2.0), []
    for x, y, _ in sorted(poles, key=lambda p: (p[0] // 100, p[1] // 100)):
        best = (SUN_CLEAR, None)
        for dx, dy in ((0, 0), (0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)):
            m = ray.fan(x + dx, y + dy, fan)
            if m is not None and m[5:-5].max() > best[0]:
                k = 5 + int(np.argmax(m[5:-5]))
                best = (float(m[k]), float(fan[k]))
        if best[1] is not None:
            got.append([round(x, 1), round(y, 1), best[1]])
    ways = Shadows(got)
    kept = [p for p in got if abs(p[2] - ways.way(p[0], p[1])) <= 8.0]
    log(f"{len(poles)} poles of DPP's, {len(got)} with a clear shadow, {len(kept)} of them the way the ones round them fall")
    return kept


class Shadows:
    """Which way shadows fall at a place."""

    def __init__(self, points):
        from scipy.spatial import cKDTree
        a = np.asarray(points, float)
        self.az, self.tree = a[:, 2], cKDTree(a[:, :2])

    def way(self, x, y):
        _, i = self.tree.query((x, y), min(SUN_NEAR, len(self.az)))
        return float(np.median(self.az[np.atleast_1d(i)]))


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

class View:
    """A picture's frame: the way to the right, u from its left edge, v up from its middle."""

    def __init__(self, x, y, hx, hy, wide=STEP + 2 * MARGIN, high=2 * SIDE, scale=SCALE):
        self.x, self.y, self.hx, self.hy, self.wide, self.high, self.scale = x, y, hx, hy, wide, high, scale
        self.w, self.h = int(round(wide * scale)), int(round(high * scale))

    def place(self, u, v):
        """The city's m of a place on the picture."""
        a = u - self.wide / 2
        return self.x + a * self.hx - v * self.hy, self.y + a * self.hy + v * self.hx

    def uv(self, x, y):
        dx, dy = x - self.x, y - self.y
        return dx * self.hx + dy * self.hy + self.wide / 2, dy * self.hx - dx * self.hy

    def holds(self, x, y, inner=0.0):
        u, v = self.uv(x, y)
        return inner <= u <= self.wide - inner and abs(v) <= self.high / 2 - inner

    def px(self, x, y):
        u, v = self.uv(x, y)
        return RULER + u * self.scale, RULER + (self.high / 2 - v) * self.scale

    def photo(self, photo):
        c, r = np.meshgrid((np.arange(self.w) + 0.5) / self.scale, self.high / 2 - (np.arange(self.h) + 0.5) / self.scale)
        X, Y = self.place(c, r)
        got = photo.at(X, Y)
        return None if got is None else np.clip(got, 0, 255).astype(np.uint8)

    def turned(self, azimuth):
        """A direction of the city (degrees from north) on the picture: (right, up)."""
        a = math.radians(azimuth)
        ex, ey = math.sin(a), math.cos(a)
        return ex * self.hx + ey * self.hy, ey * self.hx - ex * self.hy


def stretched(a):
    """A photo with its light spread over the whole range, the same for every colour."""
    lo, hi = np.percentile(a.mean(axis=2), (0.5, 99.5))
    return np.clip((a - lo) * (245.0 / max(hi - lo, 60.0)) + 5, 0, 255).astype(np.uint8)


def view_of(p):
    return View(*p["at"], *p["heading"])


def covered(root, graph, what="tunnels", aside=1.0):
    """The network's stretches in a tunnel or a hall (or on `bridges`) and `aside` m round them, as one shape to ask."""
    import city_placement
    net = city_placement.Net(graph)
    with open(os.path.join(root, "data", "city.structures.json"), encoding="utf-8") as f:
        runs = json.load(f)[what]
    lines = [shapely.LineString(net.cut(e, a, b)) for e, rs in enumerate(runs) for a, b in rs if b - a > 0.5]
    return shapely.union_all([ln.buffer(aside) for ln in lines]) if lines else None


def planned(root=ROOT, log=print):
    """The network's pictures: [{"n", "tier", "at", "heading", "tracks" (edges it shows)}] and how much track they show."""
    import style_reading as S
    g, _, T, ss, _, _, _ = S.planned(root)
    roof = covered(root, g)
    shapely.prepare(roof)
    out, views, cells, left = [], [], defaultdict(list), Counter()
    for st in ss:
        line = st["line"]
        n = max(1, math.ceil(line.length / STEP - 0.05))
        for i in range(n):
            a, b = line.length * i / n, line.length * (i + 1) / n
            ps = [q[1:3] for q in S.samples(shapely.ops.substring(line, a, b), 2.0)]
            free = [p for p in ps if not shapely.contains_xy(roof, *p)]
            if not free:
                left["in a tunnel or a hall"] += 1
                continue
            near = {k for x, y in free for k in cells[(math.floor(x / 60), math.floor(y / 60))]}
            if sum(any(views[k].holds(x, y, INNER) for k in near) for x, y in free) >= SHOWN * len(free):
                left["shown by others"] += 1
                continue
            m = (a + b) / 2
            p, q, r = (line.interpolate(v) for v in (max(0.0, m - STEP / 2), min(line.length, m + STEP / 2), m))
            ln = math.hypot(q.x - p.x, q.y - p.y) or 1.0
            v = View(r.x if n > 1 or line.length > 30 else (p.x + q.x) / 2, r.y if n > 1 or line.length > 30 else (p.y + q.y) / 2,
                     (q.x - p.x) / ln, (q.y - p.y) / ln)
            out.append({"n": len(out) + 1, "tier": st["tier"], "at": [round(v.x, 2), round(v.y, 2)], "heading": [round(v.hx, 5), round(v.hy, 5)]})
            views.append(v)
            c = [v.place(x, y) for x in (0, v.wide) for y in (-v.high / 2, v.high / 2)]
            for i2 in range(math.floor(min(q[0] for q in c) / 60), math.floor(max(q[0] for q in c) / 60) + 1):
                for j2 in range(math.floor(min(q[1] for q in c) / 60), math.floor(max(q[1] for q in c) / 60) + 1):
                    cells[i2, j2].append(len(views) - 1)
    # what track the pictures show, held to the whole network
    metres = Counter()
    for e, ln in enumerate(T.lines):
        k = max(1, round(ln.length / 5))
        for i in range(k):
            p = ln.interpolate(ln.length * (i + 0.5) / k)
            on = [c for c in cells[(math.floor(p.x / 60), math.floor(p.y / 60))] if views[c].holds(p.x, p.y, 1.0)]
            kind = "in a tunnel or a hall" if shapely.contains_xy(roof, p.x, p.y) else "shown" if on else "not shown"
            metres[kind] += ln.length / k
            for c in on:
                out[c].setdefault("tracks", set()).add(e)
    for p in out:
        p["tracks"] = sorted(p.get("tracks", ()))
    log(f"{len(out)} pictures; pieces left out: {dict(left)}; km of track: { {k: round(v / 1000, 1) for k, v in metres.items()} }")
    return {"graph": g["build"], "pictures": out, "km": {k: round(v / 1000, 2) for k, v in metres.items()}}


class Built:
    """The build's supports of a features file."""

    def __init__(self, path=FEATURES, root=ROOT):
        import city_placement
        with open(path, encoding="utf-8") as f:
            feat = json.load(f)
        with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
            self.graph = json.load(f)
        if feat["graph"] != self.graph["build"]:
            raise SystemExit(f"support_reading: {path} is of graph {feat['graph']}, data/ of {self.graph['build']}")
        self.net = city_placement.Net(self.graph)
        self.all = []
        for r in RR.groups(feat, ("catenary_pole", "wall_rosette")):
            spans = [[r["edge"], r["span"]]] + [q[:2] for q in r.get("also") or ()]
            self.all.append({"id": r["id"], "kind": r["kind"], "x": r["x"], "y": r["y"], "src": r["source"], "style": r.get("style"),
                             "label": r.get("label"), "at": [(int(e), m) for e, m in spans if e is not None], "edges": sorted({int(e) for e, _ in spans if e is not None}),
                             "feet": [self.net.at(e, m) for e, m in spans if e is not None]})
        self.tree = shapely.STRtree([shapely.Point(r["x"], r["y"]) for r in self.all])

    def on(self, view):
        """Those standing on a picture, from left to right."""
        box = shapely.Point(view.x, view.y).buffer(math.hypot(view.wide, view.high) / 2 + 1)
        got = [self.all[i] for i in self.tree.query(box).tolist()]
        return sorted((r for r in got if view.holds(r["x"], r["y"])), key=lambda r: (view.uv(r["x"], r["y"])[0], r["id"]))


BENT = 8.0         # m of its recorded place within which a span's rope is to cross its track (src/tileOverhead.js, #1234)
FAR = 20.0         # m from a track's place to the nearest support's foot on it: past it the stretch is a long one with none
SECOND = 501       # the second reader's batches begin here
SEED = 1511


def in_doubt(plan, built):
    """How much a picture has to settle: the rule's supports on it, twice what stands where a rope crosses no track of its own, a
    stretch of track over FAR m from any support's foot (3) and a gate's feet (1)."""
    stations = defaultdict(list)
    for s in built.all:
        for q in s["at"]:
            stations[q[0], q[1]].append(s)
    bent = []
    for (e, m), v in stations.items():
        if len(v) == 2:
            rope = shapely.LineString([(q["x"], q["y"]) for q in v])
            x, y = built.net.at(e, m)
            got = rope.intersection(built.net.lines[e])
            if got.is_empty or got.distance(shapely.Point(x, y)) > BENT:
                bent.append((x, y))
    held = defaultdict(list)
    for e, m in stations:
        held[e].append(m)
    out = {}
    for p in plan["pictures"]:
        v = view_of(p)
        on = built.on(v)
        far = False
        for e in p["tracks"]:
            ln = built.net.lines[e]
            for m in np.arange(FAR, ln.length - FAR, 4.0):
                far |= v.holds(*built.net.at(e, m), 2.0) and min((abs(m - q) for q in held.get(e, ())), default=99.0) > FAR + 1
        out[p["n"]] = sum(s["src"].startswith("rule") for s in on) + 2 * sum(v.holds(*q) for q in bent) + 3 * far \
            + sum(str(s["style"]).startswith("gate") for s in on)
    return out


def ordered(plan, built, done=(), size=BATCH, log=print):
    """The batches: the pictures with something to settle one after another, `size` to a batch, the batch with most of it first; the others after
    them; then a random tenth of all for a second reader, from batch SECOND on."""
    import random
    score = in_doubt(plan, built)
    rest = [p["n"] for p in plan["pictures"] if p["n"] not in set(done)]
    out = {}
    for some in ([n for n in rest if score[n]], [n for n in rest if not score[n]]):
        groups = [some[i:i + size] for i in range(0, len(some), size)]
        groups.sort(key=lambda g: -sum(score[n] for n in g) / len(g))
        out.update({f"{i:03d}": g for i, g in enumerate(groups, len(out) + 1)})
        log(f"{len(some)} pictures up to batch {len(out)}")
    tenth = sorted(random.Random(SEED).sample(rest, round(len(rest) / 10)))
    out.update({f"{SECOND + i:03d}": tenth[i * size:(i + 1) * size] for i in range(math.ceil(len(tenth) / size))})
    log(f"{sum(score.values())} to settle; {len(tenth)} for a second reader from batch {SECOND}")
    return out


def font(size):
    return RR.font(size)


def sheet(view, a, title, azimuth, day=FLOWN):
    """The photo with its rulers, a dot each 5 m and the shadow of a mast beside it: (image, its pen)."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (view.w + 2 * RULER + SUNDIAL, view.h + 2 * RULER), (20, 20, 20))
    img.paste(Image.fromarray(a), (RULER, RULER))
    d, f = ImageDraw.Draw(img), font(15)
    d.text((RULER, 2), title, fill=YELLOW, font=f)
    X, Y = lambda u: RULER + u * view.scale, lambda v: RULER + (view.high / 2 - v) * view.scale   # noqa: E731
    for m in range(0, int(view.wide) + 1):
        k = 10 if m % 5 == 0 else 5
        for y, s in ((RULER, -1), (RULER + view.h, 1)):
            d.line((X(m), y, X(m), y + s * k), fill=YELLOW)
        if m % 5 == 0:
            d.text((X(m), RULER + view.h + 12), str(m), fill=YELLOW, font=f, anchor="ma")
            if m > 8:
                d.text((X(m), RULER - 11), str(m), fill=YELLOW, font=f, anchor="mb")
    half = int(view.high / 2)
    for m in range(-half, half + 1):
        k = 10 if m % 5 == 0 else 5
        for x, s in ((RULER, -1), (RULER + view.w, 1)):
            d.line((x, Y(m), x + s * k, Y(m)), fill=YELLOW)
        if m % 5 == 0:
            d.text((RULER - 12, Y(m)), str(m), fill=YELLOW, font=f, anchor="rm")
            d.text((RULER + view.w + 12, Y(m)), str(m), fill=YELLOW, font=f, anchor="lm")
            for u in range(0, int(view.wide) + 1, 5):
                d.rectangle((X(u) - 1, Y(m) - 1, X(u) + 1, Y(m) + 1), fill=YELLOW)
    # which way a mast's shadow falls, half as long as it lies on the picture
    r, up = view.turned(azimuth)
    long = shadow_length(azimuth, day=day)
    k = view.scale / 2
    cx, cy = RULER + view.w + SUNDIAL / 2 + 22 - r * long * k / 2, RULER + 60 + abs(up) * long * k / 2 + up * long * k / 2
    q = (cx + r * long * k, cy - up * long * k)
    d.line((cx, cy, *q), fill=CYAN, width=4)
    d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), outline=CYAN, width=3)
    d.text((RULER + view.w + SUNDIAL // 2 + 22, RULER + 80 + abs(up) * long * k), f"shadow of a\n{MAST:.1f} m mast:\n{long:.1f} m this\nway (the ring:\nits foot; drawn\nhalf as long)", fill=CYAN, font=font(13), anchor="ma",
           align="center")
    return img, d


def over(view, d, supports):
    """The build's supports over a picture; {number: support}."""
    f, numbers, taken = font(18), {}, []
    for i, s in enumerate(supports, 1):
        x, y = view.px(s["x"], s["y"])
        for q in s["feet"]:
            d.line((x, y, *view.px(*q)), fill=BUILD, width=1)
        if s["kind"] == "wall_rosette":
            d.polygon([(x, y - 10), (x - 9, y + 7), (x + 9, y + 7)], outline=BUILD, width=3)
        else:
            d.ellipse((x - 11, y - 11, x + 11, y + 11), outline=BUILD, width=3)
        for dx, dy in ((14, -24), (14, 6), (-30, -24), (-30, 6), (14, -42), (-30, 24)):
            box = (x + dx, y + dy, x + dx + 12 * len(str(i)), y + dy + 20)
            if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken):
                break
        taken.append(box)
        d.text(box[:2], str(i), fill=BUILD, font=f, stroke_width=3, stroke_fill=(0, 0, 0))
        numbers[str(i)] = s
    return numbers


def tiles(plan, only=None, flight="leafoff", log=print, photo=None):
    """The photo's tiles the pictures need and the cache lacks, asked for one by one until all are here or one is not given. Nothing but
    the fetch: next to no computing, so it needs no turn in the heavy queue."""
    import lane_marks
    photo, need = photo or lane_marks.Photo(flight, log=log), {}
    for p in plan["pictures"]:
        if only is None or p["n"] in only:
            view = view_of(p)
            c = [view.place(u, v) for u in (0, view.wide) for v in (-view.high / 2, view.high / 2)]
            x0, x1, y0, y1 = (math.floor(f(q[k] for q in c) / lane_marks.TILE) for k in (0, 1) for f in (min, max))
            need.update({(i, j): 1 for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)})
    lack = [q for q in need if not photo.has(*q)]
    log(f"{len(need)} tiles of {flight}, {len(lack)} to ask for")
    size = 0
    for i, q in enumerate(lack):
        try:
            given = photo.download(*q)
        except lane_marks.Refused as err:
            log(f"refused: {err}")
            given = False
        if not given:
            log(f"stopped at tile {q}: {len(lack) - i} still lacking")
            return len(lack) - i
        size += os.path.getsize(photo.path(*q))
        if (i + 1) % 100 == 0 or i + 1 == len(lack):
            log(f"{i + 1} of {len(lack)}, {size / 1e6:.0f} MB")
    return 0


def pictures_august(plan, only=None, out=OUT, fetch=False, log=print, photo=None):
    """NNNN.aug.jpg of the pictures without one: the flight of August 2026 with its own shadows beside it."""
    import lane_marks
    photo = photo or lane_marks.Photo("summer", fetch=fetch, log=log)
    shadows = Shadows(load(os.path.join(out, SUN_FILE["summer"]))["poles"])
    n = missing = 0
    for p in plan["pictures"]:
        name = os.path.join(out, f"{p['n']:04d}.aug.jpg")
        if only is not None and p["n"] not in only or os.path.exists(name):
            continue
        view = view_of(p)
        a = view.photo(photo)
        if a is None:
            missing += 1
            continue
        with replacing(name, "wb") as f:
            sheet(view, stretched(a), f"{p['n']:04d}   AUGUST 2026; the way runs to the right; u along it, v up; metres", shadows.way(view.x, view.y),
                  FLOWN_BY["summer"])[0].save(f, format="JPEG", quality=88)
        n += 1
        if n % 100 == 0:
            log(f"{n} of August drawn, up to {p['n']}")
    log(f"{n} pictures of August drawn, {missing} without a tile; {photo.asked} tiles fetched")
    return missing


def save(path, doc, **kw):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), **kw)


def load(path):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pictures(plan, built, only=None, out=OUT, fetch=False, log=print, photo=None):
    """The pictures not drawn yet (NNNN.json is written last, so one with it is whole)."""
    import lane_marks
    photo = photo or lane_marks.Photo(fetch=fetch, log=log)
    shadows = Shadows(load(os.path.join(out, "sun.json"))["poles"])
    n = missing = 0
    for p in plan["pictures"]:
        name = os.path.join(out, f"{p['n']:04d}")
        if only is not None and p["n"] not in only or os.path.exists(name + ".json"):
            continue
        view = view_of(p)
        a = view.photo(photo)
        if a is None:
            missing += 1
            log(f"{p['n']}: a tile of the photo is not held (--fetch asks for it)")
            continue
        az = shadows.way(view.x, view.y)
        shaded = float((a.mean(axis=2) < SHADE).mean())
        title = f"{p['n']:04d}   the way runs to the right; u along it, v up; metres"
        bare = stretched(a)
        sheet(view, bare, title, az)[0].save(name + ".jpg", quality=90)
        lit = RR.lifted(a) if shaded >= SHADED else bare
        if shaded >= SHADED:
            sheet(view, lit, title + "   (shade taken out)", az)[0].save(name + ".lift.jpg", quality=88)
        img, d = sheet(view, lit, title + "   THE BUILD'S SUPPORTS", az)
        numbers = over(view, d, built.on(view))
        img.save(name + ".build.jpg", quality=88)
        save(name + ".json", {**p, "shaded": round(shaded, 2), "shadow": az, "build": {
            k: {"id": s["id"], "at": [round(q, 2) for q in view.uv(s["x"], s["y"])]} for k, s in numbers.items()}})
        n += 1
        if n % 100 == 0:
            log(f"{n} drawn, up to {p['n']}")
    log(f"{n} pictures drawn, {missing} without a tile; {photo.asked} tiles fetched")
    return missing


# ---------------------------------------------------------------------------------------------------------------------
# the records

def number(*v):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def on_picture(q):
    return isinstance(q, list) and len(q) == 2 and number(*q) and -0.5 <= q[0] <= STEP + 2 * MARGIN + 0.5 and abs(q[1]) <= SIDE + 0.5


def problems(r, build=None):
    """What is wrong with a record; `build`: the numbers its second part must judge (None: its first part alone)."""
    out = []
    if r.get("q") not in QUALITY:
        out.append(f"q is one of {QUALITY}")
    if r.get("q") != "clear" and not r.get("why"):
        out.append("say in `why` what cannot be seen")
    if r.get("q") == "unreadable" and r.get("supports"):
        out.append("an unreadable picture has no supports")
    ids = []
    for s in r.get("supports", ()):
        k = s.get("id")
        ids.append(k)
        if s.get("k") not in KINDS:
            out.append(f"support {k}: k is one of {tuple(KINDS)}")
        if not on_picture(s.get("at")):
            out.append(f"support {k}: at is [u, v] on the picture")
        if (s.get("k") == "gate") != ("to" in s) or "to" in s and not on_picture(s["to"]):
            out.append(f"support {k}: a gate, and only a gate, has its other foot in `to`")
        if s.get("hold") not in HOLDS or (s.get("k") == "gate") != (s.get("hold") == "beam") or (s.get("k") == "pole") != (s.get("hold") == "?"):
            out.append(f"support {k}: hold is one of {HOLDS}; beam a gate's, ? a pole's")
        by = s.get("by")
        if not isinstance(by, list) or not by or set(by) - set(SEEN_BY):
            out.append(f"support {k}: by is a list of {SEEN_BY}")
        elif set(by) - {"august"} == {"wire"} and s.get("sure") != "low":
            out.append(f"support {k}: a mast known by its wire alone is `low`")
        if s.get("sure") not in SURE:
            out.append(f"support {k}: sure is one of {SURE}")
        if set(s.get("with", ())) - set(WITH):
            out.append(f"support {k}: with is of {WITH}")
    if len(set(ids)) != len(ids) or None in ids:
        out.append("each support has an id of its own")
    for w in r.get("loose", ()):
        if not (isinstance(w, list) and len(w) == 4 and on_picture(w[:2]) and on_picture(w[2:])):
            out.append("loose: [u, v, u, v] of each cross wire with an end you do not see held")
    for w in r.get("nodes", ()):
        if not (isinstance(w, list) and len(w) == 3 and on_picture(w[:2]) and w[2] in SURE):
            out.append(f"nodes: [u, v, sure] of each place where a cross wire ends in the air on two others; sure is one of {SURE}")
    at = [(s["id"], s["at"]) for s in r.get("supports", ()) if on_picture(s.get("at"))]
    out += [f"supports {a} and {b} stand {math.dist(p, q):.1f} m apart: one support?" for i, (a, p) in enumerate(at) for b, q in at[i + 1:] if math.dist(p, q) < 0.6]
    if build is not None:
        got = r.get("build", {})
        if set(got) != set(build):
            out.append(f"build: judge every number once; missing {sorted(set(build) - set(got), key=int)}, unknown {sorted(set(got) - set(build))}")
        for k, v in got.items():
            if not (v in ("there", "none", "?") or isinstance(v, list) and len(v) == 3 and v[0] == "off" and on_picture(v[1:])):
                out.append(f'build {k}: "there", ["off", u, v], "none" or "?"')
        if set(r.get("withdrawn", ())) - set(ids):
            out.append("withdrawn: ids of supports")
    return out


def checked(path, out=OUT, first=False, log=print):
    bad = 0
    doc = load(path)
    for r in doc["pictures"]:
        leg = load(os.path.join(out, f"{r['n']:04d}.json"))
        got = problems(r, None if first else leg["build"])
        bad += bool(got)
        for x in got:
            log(f"{r['n']}: {x}")
    log(f"{len(doc['pictures'])} records, {bad} with something wrong")
    return bad


def reader(name, out=OUT):
    """{picture: record} of one reader's files."""
    got = {}
    for p in sorted(glob.glob(os.path.join(out, "read", f"{name}-*.json"))):
        for r in load(p)["pictures"]:
            got[r["n"]] = r
    return got


def stands(r):
    """A record's supports but those its reader takes back (and the calibration's walls)."""
    gone = set(r.get("withdrawn", ()))
    return [s for s in r.get("supports", ()) if s["id"] not in gone and s["k"] in KINDS]


def pairs(one, two, reach):
    """The nearest pairs of two lists of places, each used once: [(i, j, m)]."""
    ds = sorted((math.dist(p, q), i, j) for i, p in enumerate(one) for j, q in enumerate(two) if math.dist(p, q) <= reach)
    a, b, out = set(), set(), []
    for m, i, j in ds:
        if i not in a and j not in b:
            a.add(i)
            b.add(j)
            out.append((i, j, m))
    return out


def feet(s):
    return [s["at"], s["to"]] if s["k"] == "gate" else [s["at"]]


INSIDE = 1.0       # m inside a picture's edge: nearer the edge one reader may leave out what the other has


def agree(one, two, log=print):
    """How far two readers have the same: by kind the supports both have, one alone has, their places and what they hold."""
    n, off, verdicts, clear = Counter(), defaultdict(list), Counter(), lambda q: INSIDE <= q[0] <= STEP + 2 * MARGIN - INSIDE and abs(q[1]) <= SIDE - INSIDE
    both = sorted(set(one) & set(two))
    for k in both:
        a, b = stands(one[k]), stands(two[k])
        n["pictures"] += 1
        n["the same quality"] += one[k]["q"] == two[k]["q"]
        if "unreadable" in (one[k]["q"], two[k]["q"]):
            continue
        fa, fb = ([(s, q) for s in x for q in feet(s)] for x in (a, b))
        got = pairs([q for _, q in fa], [q for _, q in fb], SAME)
        ia, ib = {i for i, _, _ in got}, {j for _, j, _ in got}
        for i, j, m in got:
            s, t = fa[i][0], fb[j][0]
            kind = s["k"] if s["k"] == t["k"] else "/".join(sorted((s["k"], t["k"])))
            n[f"both: {kind}"] += 1
            off[kind].append(m)
            if s["k"] == t["k"] == "mast":
                n["masts both have"] += 1
                n["... holding the same"] += s["hold"] == t["hold"]
                n["... with a lamp or without, the same"] += ("lamp" in s.get("with", ())) == ("lamp" in t.get("with", ()))
        for side, have in ((fa, ia), (fb, ib)):
            for i, (s, q) in enumerate(side):
                if i not in have and clear(q):
                    n[f"one alone: {s['k']}, {s['sure']}"] += 1
        for i, x in one[k].get("build", {}).items():
            y = two[k].get("build", {}).get(i)
            if y is not None:
                w = [v if isinstance(v, str) else "off" for v in (x, y)]
                verdicts[" / ".join(sorted(w))] += 1
    log(json.dumps({"n": dict(sorted(n.items())), "built supports": dict(verdicts.most_common()),
                    "m apart (median, 90 %)": {k: [round(float(np.percentile(v, p)), 2) for p in (50, 90)] for k, v in off.items()}}, ensure_ascii=False, indent=1))
    return n, off, verdicts


def ranged(text):
    out = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the readings by place

AT_SURVEY = 1.2    # m: a read foot this near a surveyed point is that one
LAMPS = (606560, 606570)


class Known:
    """What the sources know of poles and wall anchors: the survey's supports (tools/catenary.py survey_points: DPP's map and the
    archive's wall brackets) and the archive's other poles and lamp posts; the maintainer's poles apart."""

    def __init__(self, root=ROOT):
        import catenary
        self.sup = [(x, y, m["sid"], "wall" if wall else "dpp" if m["source"] == "dtm-ti-wms" else "archive")
                    for x, y, wall, m in catenary.survey_points(root) if m["source"] != "truth"]
        self.other = [(x, y, i, "lamp" if k in LAMPS else "signal" if k in RR.SIGNALS else "archive") for x, y, k, i in RR.archive()]
        with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
            self.placed = [(q["x"], q["y"], q["id"], "placed" if "maintainer" in q["source"][:12] else "read") for q in json.load(f)["tractionPoles"]["poles"]]
        self.trees = {k: shapely.STRtree([shapely.Point(q[:2]) for q in getattr(self, k)]) for k in ("sup", "other", "placed")}

    def near(self, which, x, y, reach):
        """[(m, point)] within `reach` m, the nearest first."""
        ps = getattr(self, which)
        got = [ps[i] for i in self.trees[which].query(shapely.Point(x, y).buffer(reach)).tolist()]
        return sorted((math.dist((x, y), q[:2]), q) for q in got if math.dist((x, y), q[:2]) <= reach)


def everyone(out=OUT):
    """{reader: {picture: record}} of every reader's files; a letter's files are one reader's."""
    names = sorted({os.path.basename(p).split("-")[0] for p in glob.glob(os.path.join(out, "read", "*-*.json"))})
    return {n: reader(n, out) for n in names}


def settled(records):
    """One picture's supports from its readers' records, [(letter, record)] in the order of trust: [(support, [letters that have
    it], of how many, whether one of them saw it on the second flight)]. A support is the first reader's that has it."""
    got = []
    for name, r in records:
        if r["q"] == "unreadable":
            continue
        mine = stands(r)
        hit = pairs([g[0]["at"] for g in got], [s["at"] for s in mine], SAME)
        taken = {j for _, j, _ in hit}
        for i, j, _ in hit:
            got[i][1].append((name, mine[j]))
        got += [[s, [(name, s)]] for j, s in enumerate(mine) if j not in taken]
    of = len([1 for _, r in records if r["q"] != "unreadable"])
    return [(s, [name for name, _ in who], of, any("august" in t["by"] for _, t in who)) for s, who in got]


def word(v):
    return v if isinstance(v, str) else v[0]


def firm(name, n, again):
    """Whether a reader's places on a picture count by themselves: the first reader's, but where the picture was read again."""
    return name == AGAIN or name == FIRST and n not in again


def verdict(said, at, azimuth, deck):
    """What the readers' words say of a built support that stands at `at`: (word, the real support's place or None). `said`:
    [{"word", "edge": the mark's m from the picture's edge, "at": an "off" word's place, "backed": whether that place counts}].
    The tolerance comes first: a real support within a reading's error of the mark is "there". "none" and "off" both say that no
    mast stands at the mark and are counted together against "there"; "off" is said if any says it, and with a place only where
    one word was given well inside its picture or two have the same. None: as many for as against."""
    there, bare, off = 0, 0, []
    for v in said:
        if v["word"] == "there":
            there += 1
        elif v["word"] == "none":
            bare += v["edge"] >= AT_EDGE
        elif v["word"] == "off" and v["backed"]:
            if displaced(v["at"][0] - at[0], v["at"][1] - at[1], azimuth, deck):
                off.append(v)
            else:
                there += 1
    if not there + bare + len(off):
        return "?", None
    if there == bare + len(off):
        return None, None
    if there > bare + len(off):
        return "there", None
    good = [v["at"] for i, v in enumerate(off) if v["edge"] > FROM_EDGE or any(math.dist(v["at"], w["at"]) <= SAME for j, w in enumerate(off) if j != i)]
    return ("off" if off else "none"), (good[0] if good else None)


def together(rows, reach=SAME):
    """Supports read on several pictures, each once: rows [{"at", ...}] in the order of trust; a later one within `reach` m of a
    kept one of another picture is that one (`pictures` holds both)."""
    kept, cells = [], defaultdict(list)
    for r in rows:
        x, y = r["at"]
        i, j = math.floor(x / 4), math.floor(y / 4)
        near = [(math.dist(kept[k]["at"], (x, y)), k) for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for k in cells[a, b]
                if not set(kept[k]["pictures"]) & set(r["pictures"])]
        near = [q for q in near if q[0] <= reach]
        if near:
            k = min(near)[1]
            kept[k]["pictures"] += r["pictures"]
            kept[k]["read"] = [a + b for a, b in zip(kept[k]["read"], r["read"])]
        else:
            cells[i, j].append(len(kept))
            kept.append(r)
    return kept


def displaced(dx, dy, azimuth, deck):
    """Whether two places so far apart are more so than a reading's own error: aside of the shadow, along it, on a deck."""
    if deck:
        return math.hypot(dx, dy) > ON_DECK
    ux, uy = math.sin(math.radians(azimuth)), math.cos(math.radians(azimuth))
    return abs(dx * uy - dy * ux) > SAME or abs(dx * ux + dy * uy) > ALONG


def of_a_source(what, look):
    """The verdict on a source's pole the readers deny or are at odds over. It goes on nobody's "none": it is looked at, one
    by one (looked.json: {"is", "note"}), and stays "to look at" until then."""
    return {"said": what or "at odds", **({"mark": look["is"], "note": look.get("note", "")} if look else {"mark": "to look at"})}


def by_place(plan, built, out=OUT, photo=None, log=print, known=None):
    """Every reading in the city's frame: {"supports", "built", "verdicts", "loose", "nodes", "pictures"}. A node hangs in the
    air: the photo shows it aside of its place on the ground, the way the masts lean."""
    import lane_marks
    ray, shadows = Ray(photo or lane_marks.Photo(fetch=False)), Shadows(load(os.path.join(out, "sun.json"))["poles"])
    decks = covered(ROOT, built.graph, "bridges", 12.0)
    known, readers, rows, said, loose, n = known or Known(), everyone(out), [], defaultdict(list), [], Counter()
    nodes, again = [], set(readers.get(AGAIN, ()))
    feet_of = [view.place(*q) for p in plan["pictures"] for view in [view_of(p)] for name, r in readers.items() if p["n"] in r and firm(name, p["n"], again)
               for s in stands(r[p["n"]]) for q in feet(s)]
    trusted = shapely.STRtree([shapely.Point(q) for q in feet_of])
    has = lambda x, y: len(trusted.query(shapely.Point(x, y), "dwithin", SAME)) > 0   # noqa: E731
    for p in plan["pictures"]:
        records = sorted(((name, r[p["n"]]) for name, r in readers.items() if p["n"] in r), key=lambda q: (not firm(q[0], p["n"], again), q[0]))
        if not records:
            n["not read"] += 1
            continue
        n[records[0][1]["q"]] += 1
        view, leg = view_of(p), load(os.path.join(out, f"{p['n']:04d}.json"))
        inward = lambda u, v, view=view: min(u, view.wide - u, view.high / 2 - abs(v))   # noqa: E731
        for name, r in records:
            sun2 = [q for s in stands(r) if "august" in s["by"] for q in feet(s)]
            for k, v in r.get("build", {}).items():
                row = {"word": word(v), "reader": name, "picture": p["n"], "edge": round(inward(*leg["build"][k]["at"]), 1)}
                if row["word"] == "off":
                    q = view.place(*v[1:])
                    row["at"] = [round(z, 2) for z in q]
                    row["backed"] = firm(name, p["n"], again) or has(*q) or any(math.dist(v[1:], z) <= SAME for z in sun2)
                said[leg["build"][k]["id"]].append(row)
        for s, who, of, second in settled(records):
            x, y = view.place(*s["at"])
            m = ray.at(x, y, shadows.way(x, y))
            row = {"at": [round(x, 2), round(y, 2)], "k": s["k"], "hold": s["hold"], "by": s["by"], "sure": s["sure"], "with": s.get("with", []),
                   "ray": None if m is None else round(m, 2), "read": [len(who), of], "pictures": [p["n"]], "edge": inward(*s["at"])}
            if not (second or any(firm(name, p["n"], again) for name in who) or has(x, y)):
                row["loose place"] = True
            if s["k"] == "gate":
                row["to"] = [round(q, 2) for q in view.place(*s["to"])]
            if shapely.contains_xy(decks, x, y):
                row["deck"] = True
            if s.get("note"):
                row["note"] = s["note"]
            rows.append(row)
        for w in records[0][1].get("loose", ()):
            loose.append([round(q, 2) for q in (*view.place(*w[:2]), *view.place(*w[2:]))])
        for u, v, sure in records[0][1].get("nodes", ()):
            nodes.append([*(round(q, 2) for q in view.place(u, v)), sure])
    rows.sort(key=lambda r: ("loose place" in r, SURE.index(r["sure"]), -r["edge"]))
    kept = together(rows)
    for r in kept:
        del r["edge"]
        for which, name in (("sup", "survey"), ("placed", "placed"), ("other", "archive")):
            near = known.near(which, *r["at"], AT_SURVEY)
            near = [q for q in near if which != "sup" or q[1][3] != "wall"]
            if near:
                r[name] = near[0][1][2]
    kept.sort(key=lambda r: (r["pictures"][0], r["at"]))
    place, verdicts = {b["id"]: b for b in built.all}, {}
    looked = load(os.path.join(out, "looked.json")) if os.path.exists(os.path.join(out, "looked.json")) else {}
    for i, ws in said.items():
        b = place.get(i)
        if b is None or b["kind"] == "wall_rosette":      # (what holds a wire on a front is not seen from above)
            continue
        what, at = verdict(ws, (b["x"], b["y"]), shadows.way(b["x"], b["y"]), shapely.contains_xy(decks, b["x"], b["y"]))
        verdicts[i] = {"mark": what or "at odds", **({"at": at} if at else {})}
        if not b["src"].startswith("rule") and what in ("none", "off", None):
            verdicts[i] = of_a_source(what, looked.get(i))
    log(f"{sum(v for k, v in n.items() if k != 'not read')} pictures read ({dict(n)}), {len(rows)} supports, {len(kept)} by place, {len(said)} built ones judged")
    return {"supports": kept, "built": dict(said), "verdicts": verdicts, "loose": loose, "nodes": nodes, "pictures": dict(n)}


def squeezed(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    with replacing(path, "wb") as f:
        f.write(gzip.compress(body, 9, mtime=0))
    return os.path.getsize(path)


PACKED = ("plan.json", "sun.json", "sun-august.json", "batches.json", "calibration.json", "looked.json")


def gather(plan, built, build_path, out=OUT, raw=RAW, log=print):
    """Every reading by place, and the readers' own files, into raw/support-reading/."""
    import hashlib
    got = by_place(plan, built, out, log=log)
    with open(build_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:12]
    doc = {"format": 2, "graph": plan["graph"], "flight": "IPR Praha's leaf-off orthophoto of 7 and 8 April 2026", "build": digest,
           "supports": got["supports"], "built": {k: v for k, v in sorted(got["built"].items())},
           "verdicts": dict(sorted(got["verdicts"].items())), "loose": got["loose"], "nodes": got["nodes"]}
    a = squeezed(os.path.join(raw, "readings.json.gz"), doc)
    files = {os.path.basename(p): load(p) for p in sorted(glob.glob(os.path.join(out, "read", "*.json")))}
    legends = {str(p["n"]): load(q) for p in plan["pictures"] if os.path.exists(q := os.path.join(out, f"{p['n']:04d}.json"))}
    b = squeezed(os.path.join(raw, "readers.json.gz"), {"read": files, "legend": legends, "files": {
        k: load(os.path.join(out, k)) for k in PACKED if os.path.exists(os.path.join(out, k))}})
    log(f"raw/support-reading: readings.json.gz {a / 1000:.0f} kB, readers.json.gz {b / 1000:.0f} kB")
    return got


def unpack(out=OUT, raw=RAW, log=print):
    doc = load(os.path.join(raw, "readers.json.gz"))
    for name, got in doc["read"].items():
        save(os.path.join(out, "read", name), got)
    for n, leg in doc["legend"].items():
        save(os.path.join(out, f"{int(n):04d}.json"), leg)
    for name, got in doc["files"].items():
        save(os.path.join(out, name), got)
    log(f"{len(doc['read'])} files, {len(doc['legend'])} pictures into {out}")


# ---------------------------------------------------------------------------------------------------------------------
# how far a reading can be trusted, and what it says of the build

def shares(values, cuts=(50, 90)):
    return [round(float(np.percentile(values, c)), 2) for c in cuts] if len(values) else []


def judge(plan, built, out=OUT, only=None, names=None, log=print):
    """The readers held to what is known without them: which of the surveyed and the placed supports on their pictures they
    have, how far off, what else they have, and what they say of the build's supports by what placed them. Of a picture's inner part."""
    import lane_marks
    known, ray, shadows = Known(), Ray(lane_marks.Photo(fetch=False)), Shadows(load(os.path.join(out, "sun.json"))["poles"])
    src = {b["id"]: (b["src"], b["kind"]) for b in built.all}
    n, off, told, rays = Counter(), defaultdict(list), defaultdict(Counter), defaultdict(list)
    for name, read in everyone(out).items():
        if names and name not in names:
            continue
        for p in plan["pictures"]:
            r = read.get(p["n"])
            if r is None or only is not None and p["n"] not in only or r["q"] == "unreadable":
                continue
            view, leg = view_of(p), load(os.path.join(out, f"{p['n']:04d}.json"))
            inside = lambda x, y, view=view: view.holds(x, y, INSIDE)   # noqa: E731
            mine = [(view.place(*q), s) for s in stands(r) for q in feet(s)]
            for which in ("sup", "placed"):
                pts = [q for _, q in known.near(which, view.x, view.y, 40.0) if inside(*q[:2])]
                hit = pairs([q[:2] for q in pts], [m[0] for m in mine], 2.5)
                for i, j, d in hit:
                    if d <= SAME:
                        n[pts[i][3], "read"] += 1
                        off[pts[i][3]].append(d)
                have = {i for i, _, d in hit if d <= SAME}
                for i, q in enumerate(pts):
                    if i not in have:
                        n[q[3], "not read"] += 1
            for (x, y), s in mine:
                if inside(x, y):
                    near = any(known.near(w, x, y, 2.0) for w in ("sup", "placed"))
                    n[f"{s['k']} {s['sure']}", "on a surveyed or placed support" if near else "on an archive pole" if known.near("other", x, y, 2.0) else "on nothing known"] += 1
            for k, v in r.get("build", {}).items():
                b = leg["build"][k]["id"]
                if b not in src or not inside(*view.place(*leg["build"][k]["at"])):
                    continue
                group = f"{src[b][1].split('_')[1]} {src[b][0]}"
                told[group][word(v)] += 1
                m = ray.best(*view.place(*leg["build"][k]["at"]), shadows.way(view.x, view.y))[0]
                rays[group, word(v)].append(m)
    log("known supports: " + json.dumps({k: {w: n[k, w] for w in ("read", "not read")} for k in ("dpp", "placed", "read", "wall", "archive") if n[k, "read"] + n[k, "not read"]}, indent=1))
    log("what else is read: " + json.dumps({f"{k}: {w}": v for (k, w), v in sorted(n.items()) if w.startswith("on ")}, indent=1))
    log("m off (median, 90 %): " + json.dumps({k: shares(v) for k, v in off.items()}))
    log("the build's supports: " + json.dumps({k: dict(v) for k, v in sorted(told.items())}, indent=1))
    log("the ray there (10 %, median, 90 %): " + json.dumps({f"{a}: {b}": shares(v, (10, 50, 90)) for (a, b), v in sorted(rays.items())}, indent=1))
    return n, off, told, rays


def lines_of(root=ROOT):
    """{edge: the lines that run on it}."""
    with open(os.path.join(root, "data", "city.routes.json"), encoding="utf-8") as f:
        on = defaultdict(set)
        for r in json.load(f)["routes"]:
            if not r.get("pullIn") and not r.get("pullOut"):
                for e, *_ in r["edges"]:
                    on[int(e)].add(str(r["route"]))
    return on


def compare(got, built, log=print, reach=9.0):
    """The build against the reading: {"built": {id: what}, "missing": [...], "lines": {line: Counter}, "sources": {...}}."""
    on, count, lines = lines_of(), defaultdict(Counter), defaultdict(Counter)
    kept = [r for r in got["supports"] if r["sure"] != "low" and r["k"] != "pole" and ("loose place" not in r or "archive" in r or "survey" in r)]
    out = {}
    for b in built.all:
        told = got["verdicts"].get(b["id"], {})
        what = "wall" if b["kind"] == "wall_rosette" else told.get("mark", "not on a picture")
        out[b["id"]] = what
        whose = "rule's" if b["src"].startswith("rule") else "source's"
        whats = [what, f"{what}, {whose}"] + ([f"none or off, {whose}"] if what in ("none", "bare", "off") else []) + (["placed, rule's"] if "at" in told else [])
        group = f"{'wall' if b['kind'] == 'wall_rosette' else 'pole'}, {b['src']}"
        used = {x for e in b["edges"] for x in on.get(e, ())}
        for k in (what, *whats[2:]):
            count[group][k] += 1
            count[group + (", on lines" if used else ", no line")][k] += 1
        for ln in used or {"no line"}:
            lines[ln].update(whats)
    missing = []
    for r in kept:
        d, j = min((math.dist(r["at"], (built.all[k]["x"], built.all[k]["y"])), k) for k in [int(built.tree.nearest(shapely.Point(r["at"])))])
        if d <= NEARBY and out[built.all[j]["id"]] in ("there", "off", "at odds", *LOOKED) or d <= SAME:
            continue
        near = built.net.tree.query(shapely.Point(r["at"]).buffer(reach + 13)).tolist()
        edges = sorted((built.net.lines[e].distance(shapely.Point(r["at"])), e) for e in near)
        edges = [e for m, e in edges if m <= edges[0][0] + 5.0]
        row = {**r, "edges": edges, "nearest built": round(d, 1)}
        missing.append(row)
        for ln in {x for e in edges for x in on.get(e, ())} or {"no line"}:
            lines[ln]["missing"] += 1
            lines[ln]["missing, archive"] += "archive" in r
    log(json.dumps({"by source": {k: dict(v) for k, v in sorted(count.items())}, "missing": Counter(r["k"] for r in missing)}, ensure_ascii=False, indent=1))
    return {"built": out, "missing": missing, "lines": {k: dict(v) for k, v in lines.items()}, "sources": {k: dict(v) for k, v in count.items()}}


LOOKED = ("bare", "another post", "to look at")     # what looking at a source's pole the readers deny gives (looked.json); "there", "off" and "?" too


def table(got):
    """compare()'s counts by line as Markdown: of the poles built along each line how many were read; of those the ones the photo
    shows; the rule's with no mast at the mark, and with the real one's place known; the sources' that, looked at, have
    no mast there or are another kind of post; those nobody can tell or readers are at odds over. Then the masts and gates the build lacks, and how many
    of them stand on a pole of the city's archive."""
    out = ["| Line | Poles | Read | There | Rule's, no mast at the mark | ... a real one's place known | A source's, no mast there | A source's, another post | Cannot tell | Lacking | ... on an archive pole |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for ln, n in sorted(got["lines"].items(), key=lambda q: (not q[0].isdigit(), int(q[0]) if q[0].isdigit() else 0, q[0])):
        unsure = n.get("?", 0) + n.get("at odds", 0) + n.get("to look at", 0)
        read = unsure + sum(n.get(k, 0) for k in ("there", "off", "none", "bare", "another post"))
        out.append(f"| {ln} | {read + n.get('not on a picture', 0)} | {read} | " + " | ".join(
            str(n.get(k, 0)) for k in ("there", "none or off, rule's", "placed, rule's", "none or off, source's", "another post")) + f" | {unsure} | {n.get('missing', 0)} | {n.get('missing, archive', 0)} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, words in (("sun", "which way shadows fall"), ("plan", "the pictures of the network"),
                        ("order", "their batches, those with most to settle first"), ("tiles", "ask for the photo's tiles they need"), ("pictures", "draw them")):
        ap.add_argument(f"--{name}", action="store_true", help=words)
    ap.add_argument("--only", help="these pictures: 12,20-31")
    ap.add_argument("--batches", help="these batches' pictures: 1-20")
    ap.add_argument("--supports", default=FEATURES, help="the features file whose supports are the build")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--first", action="store_true", help="... its first part only")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"))
    ap.add_argument("--flight", choices=tuple(FLOWN_BY), default="leafoff", help="--sun, --pictures: of this flight")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for tiles not held")
    for name, words in (("judge", "the readers held to what is known without them"), ("gather", "the readings by place"),
                        ("compare", "the build against the readings"), ("unpack", "the readers' files back")):
        ap.add_argument(f"--{name}", action="store_true", help=words)
    ap.add_argument("--readers", help="--judge: these letters alone")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    only = ranged(a.only) if a.only else None
    if a.batches:
        batches = load(os.path.join(a.out, "batches.json"))
        only = {n for b in ranged(a.batches) for n in batches[f"{b:03d}"]}
    if a.tiles:
        return 1 if tiles(load(os.path.join(a.out, "plan.json")), only, a.flight) else 0
    if a.sun:
        import lane_marks
        poles = known_poles()
        # (a mast's shadow is 5 m long at the least in April and 4 m in June)
        save(os.path.join(a.out, SUN_FILE[a.flight]), {"flight": a.flight, "poles": sun(lane_marks.Photo(a.flight, fetch=a.fetch), poles,
                                                                                        far=4.0 if a.flight == "summer" else 6.0, middle=ROUND.get(a.flight, 0.0))})
    if a.plan:
        save(os.path.join(a.out, "plan.json"), planned())
    if a.order:
        kept = load(os.path.join(a.out, "calibration.json")) if os.path.exists(os.path.join(a.out, "calibration.json")) else {}
        path = os.path.join(a.out, "batches.json")
        old = {k: v for k, v in load(path).items() if int(k) > 900} if os.path.exists(path) else {}
        save(path, {**ordered(load(os.path.join(a.out, "plan.json")), Built(a.supports), [int(n) for n in kept]), **old})
    if a.pictures:
        if a.flight == "summer":
            return 1 if pictures_august(load(os.path.join(a.out, "plan.json")), only, a.out, a.fetch) else 0
        return 1 if pictures(load(os.path.join(a.out, "plan.json")), Built(a.supports), only, a.out, a.fetch) else 0
    if a.check:
        return 1 if checked(a.check, a.out, a.first) else 0
    if a.agree:
        agree(*(reader(x, a.out) for x in a.agree))
    if a.unpack:
        unpack(a.out)
    if a.judge:
        judge(load(os.path.join(a.out, "plan.json")), Built(a.supports), a.out, only, a.readers)
    if a.gather or a.compare:
        plan, built = load(os.path.join(a.out, "plan.json")), Built(a.supports)
        got = gather(plan, built, a.supports, a.out) if a.gather else load(os.path.join(RAW, "readings.json.gz"))
        if a.compare:
            told = compare(got, built)
            save(os.path.join(a.out, "compare.json"), told)
            print(table(told))
    return 0


if __name__ == "__main__":
    sys.exit(main())
