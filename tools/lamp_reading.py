# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street lamps within 150 m of a tram track read from the orthophoto: which stand, their form, height and family (#1542).

    python -P -E tools/lamp_reading.py --plan                    # the lamps, numbered, the most visible first: plan.json
    python -P -E tools/lamp_reading.py --sample                  # the calibration's: the photographed streets and 100 random lamps
    python -P -E tools/lamp_reading.py --order                   # the sheets and batches of the set, and the second reader's tenth
    python -P -E tools/lamp_reading.py --bands                   # what tier 2 still lacks in new batches, the nearest band of the track first
    python -P -E tools/lamp_reading.py --tiles --flight apr [--batches 1-20] [--ask]   # the photo's tiles they lack (--ask fetches them)
    python -P -E tools/lamp_reading.py --sheets [--batches 1-20] # draw them (goes on where it stopped)
    python -P -E tools/lamp_reading.py --check FILE              # a reader's file held to the rules
    python -P -E tools/lamp_reading.py --agree A B               # two readers' records of the same lamps
    python -P -E tools/lamp_reading.py --judge                   # the readers against the controls and the photographed streets
    python -P -E tools/lamp_reading.py --final FILE              # the third blind reader's words on the lamps gone for one of two -> final.json
    python -P -E tools/lamp_reading.py --gather                  # every reading by lamp, and the readers' files: raw/lamp-reading/
    python -P -E tools/lamp_reading.py --unpack                  # the readers' files back from raw/lamp-reading/readers.json.gz

The method, the sun and the words are tools/support_reading.py's (#1511), whose sun.json and sun-august.json are made with
`support_reading.py --out reports/lamp-reading --sun [--flight summer]`. What a reader is told: docs/research/lamp-reading.md.

**The set** (`lamps`): the archive's lamp points (raw/dtmpoints/prague.json) within REACH m of a track above the ground, each lamp once:
the second layer's twin of a first layer's point within TWIN m, and a point within tools/lamp_types.py's SAME m of a kept one, are left
out and named with the kept one (`also`). `tier` 1 stands within STREET m of a track, 2 is seen from a track past the houses, 3 is not.

**A sheet** shows LAMPS places, each on three flights (`FLIGHTS`): April and August 2026, which say what stands, and April 2024, the sharpest, which shows
form and height where 2026 is dark (the maintainer's advice, 2026-12-24). A panel with much shade is drawn with it taken out. A panel is turned so that shadows fall straight up it, and has the archive's point at its [0, 0]: a column's shadow then runs
up from its foot, the arm's and the luminaire's shadows lie aside of it as far as they do in the air, and the shadow's length gives the
height (`height`: length x tan of the sun's height, which azimuth and date give). So a reader writes down points, not guesses of metres.

**The bands** (`banded`): tier 2's order went over the city from south to north, so a reading that stops leaves the north out. Its lamps no reader has had
are put into new batches by their distance from the track (BANDS), so that wherever the reading stops the most visible are done.

**Controls**: one place in CONTROL is no lamp but bare ground near one. A reader is told that some places have none, not which.
"""
import argparse
import contextlib
import glob
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import lamp_levels  # noqa: E402
import support_reading as SR  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = SR.ROOT
OUT = os.path.join(ROOT, "reports", "lamp-reading")
RAW = os.path.join(ROOT, "raw", "lamp-reading")
POINTS = os.path.join(ROOT, "raw", "dtmpoints", "prague.json")

CODES = {606560: "pole", 606570: "decorative", 606561: "building"}   # (the archive's codes: tools/features.py DTMP)
FIRST = "DTMP_CUR_TMISZNAK_B"
REACH = 150.0      # m from a track
STREET = 20.0      # m from a track: the lamps of the tram's own street
TWIN = 1.0         # m: the second layer's point of a lamp the first has
SAME = 1.6         # m: two records of one lamp (tools/lamp_types.py SAME, PR #1522)
SIGHT = 10.0       # m between the places on a track a lamp is looked for from

ASIDE, UP, DOWN = 5.5, 15.0, 3.0   # m of a panel: either side of the place, up along the shadow, down behind it
SCALE = 20         # px a metre (April's photo has 14, August's 10)
LEFT, FOOT, HEAD = 22, 18, 20      # px of a panel's rulers and of a place's title
LAMPS, ACROSS = 8, 2               # places a sheet, beside each other
SHEETS = 12        # sheets a batch
FEW = 6            # ... of the calibration
CONTROL = 16       # one control for this many lamps
ONCE_MORE = "V"    # the reader of the places read once more (again()): its word goes before the first's
SHADE = 9011       # from this batch on V reads again what was `none` in deep shade under the older instructions: the row's `was` keeps the word before
SECOND = 5001      # the second reader's batches begin here
SEED = 1542
BANDS = (40.0, 80.0, REACH)   # m from a track: tier 2's bands (it begins past STREET)
AGAIN = 48         # places of tier 2 two readers have before the rest of it, a control in eight: do they agree as tier 1's did?
YELLOW, WHITE = (255, 225, 0), (235, 235, 235)

STREETS = {"Na Poříčí": "arm", "Mariánské hradby": "arm", "Štefánikův most": "two", "Hlávkův most": "more", "most Legií": "lantern",
           "Vítězná": "lantern"}   # what the maintainer's photos show there (data/truth.json streetLamps of PR #1522)
ALONG = 16.0       # m from a photographed street's line

FORMS = {"arm": "one luminaire out on an arm", "two": "two luminaires", "more": "three or more", "top": "a luminaire on the column's top, no arm",
         "span": "hung on a wire across", "wall": "on a wall", "?": "cannot be told"}
SEEN_BY = ("foot", "shadow", "lean", "2024", "2025")
FAMILIES = ("street", "park", "historic", "stop", "?")
FLIGHTS = {"apr": "leafoff", "aug": "summer", "apr24": "leafoff2024", "jun25": "true2025"}
TITLES = {"apr": "APRIL 2026", "aug": "AUGUST 2026", "apr24": "APRIL 2024", "jun25": "JUNE 2025, TRUE"}
PANELS = ("apr", "aug", "apr24")   # those every place has; June 2025, where houses do not lean, only the places again() is given it for
NOW = ("apr", "aug")      # the flights that say what stands today
WAY = {"apr": 10.0, "aug": 25.0, "apr24": 15.0, "jun25": -60.0}   # degrees: where a flight's shadows fall till its sun file says it better
LIT = {"apr": 0.12, "apr24": 0.12, "aug": 0.3, "jun25": 0.3}      # share of a panel in shade from which it is drawn with the shade taken out
NORTH = -7.8       # degrees: the true bearing of the city frame's north, which the sun goes by (S-JTSK's grid in Prague; 0.3 either way over the city)
LOW, HIGH = 0.6, 16.0   # m: a height out of these is a misread shadow (a bollard lamp by a path is about 1 m high)
ARM = 5.5          # m: ... and so is an arm longer than this (the longest seen plainly is 4.8, over a crossing)
MOVED = 1.0        # m: a foot farther than this from the archive's point is `off`
ASKEW = 15.0       # degrees a read shadow may lie off the panel's up
CURVED = 25.0      # ... of a column that itself curves over the road, which the note says
DARK = 0.45        # share of shade from which a panel shows little of a column: `none` there says in the note why a lamp would show
CHECKED = (1,)     # the tiers a blind check has found fit for a build; lamps of the others are marked `unchecked`
PAIR = 2.0         # m: two standing lamps this near, one of them read off its point, may be one
ROW = ("n", "id", "at", "tier", "track", "stands", "readers", "unchecked", "was", "third", "level")     # what a lamp's row keeps when no reader's lamp counts
UNLISTED = "on no list"   # final.json's `aside_list`: neither the archive nor the finds have the lamp beside
AGREED = 1.5       # m between the feet two readers give one lamp (tools/lamp_search.py NEAR)
KNOWN = 1.0        # m: a read foot this near the archive's point of another lamp is that lamp's


# ---------------------------------------------------------------------------------------------------------------------
# the set

def once(points):
    """[(x, y, kind, id, layer)] each lamp once: [{"at", "kind", "id", "also"}]. The first layer's points go before the second's."""
    order = sorted(range(len(points)), key=lambda i: (points[i][4] != FIRST, points[i][3]))
    if not order:
        return []
    xy = np.array([p[:2] for p in points], float)
    tree, of, out = cKDTree(xy), {}, []
    for i in order:
        if i in of:
            continue
        of[i], also = len(out), []
        for j in tree.query_ball_point(xy[i], SAME):
            if j != i and j not in of and (points[j][4] == points[i][4] or math.dist(xy[i], xy[j]) <= TWIN or points[i][4] == FIRST):
                of[j] = len(out)
                also.append(points[j][3])
        out.append({"at": [round(float(xy[i][0]), 2), round(float(xy[i][1]), 2)], "kind": points[i][2], "id": points[i][3], "also": sorted(also)})
    return out


def archive(path=POINTS):
    """The archive's lamp points in the city frame: [(x, y, kind, id, layer)], the ids data/city.features.json has."""
    from geo import Frame
    got = [(q["geometry"], q["attributes"], q["layer"]) for q in SR.load(path)["features"] if q["attributes"]["ctmtp_kod"] in CODES]
    xs, ys = Frame().xy(np.array([g["y"] for g, _, _ in got]), np.array([g["x"] for g, _, _ in got]))
    return [(float(x), float(y), CODES[a["ctmtp_kod"]], f"dtmp:{'' if ln == FIRST else 'ads:'}{a['objectid']}", ln) for x, y, (_, a, ln) in zip(xs, ys, got)]


def houses(bounds):
    """The outlines of OSM's buildings in the local extract, as shapes of the city frame."""
    import osm_local
    from geo import Frame
    f, out = Frame(), []
    for w in osm_local.ways(lambda t: "building" in t and t.get("building") != "roof"):
        q = w["geometry"]
        if len(q) >= 4:
            x, y = f.xy(np.array([p["lat"] for p in q]), np.array([p["lon"] for p in q]))
            if x.max() > bounds[0] and x.min() < bounds[2] and y.max() > bounds[1] and y.min() < bounds[3]:
                out.append(shapely.Polygon(np.c_[x, y]))
    return shapely.make_valid(np.array(out, object))


def seen(xy, eyes, walls, reach=REACH, near=24, log=print):
    """Whether each place can be seen from one of the `eyes` within `reach` m past the `walls` (shapes); a wall within 1 m of the place itself does
    not hide it. The nearest `near` eyes are asked, those farther by steps."""
    tree, wall = cKDTree(eyes), shapely.STRtree(walls)
    out = np.zeros(len(xy), bool)
    rows, ends = [], []
    for i, js in enumerate(tree.query_ball_point(xy, reach)):
        js = sorted(js, key=lambda j: math.dist(xy[i], eyes[j]))
        for j in js[:near] + js[near::4]:
            rows.append(i)
            ends.append(eyes[j])
    rows, ends = np.array(rows, int), np.array(ends, float).reshape(-1, 2)
    if not len(rows):
        return out
    a = xy[rows]
    way = ends - a
    far = np.maximum(np.hypot(way[:, 0], way[:, 1]), 1e-6)[:, None]
    lines = shapely.linestrings(np.stack([a + way / far * np.minimum(1.0, far / 2), ends], axis=1))
    for k in range(0, len(lines), 50000):
        hit = np.zeros(len(lines[k:k + 50000]), bool)
        hit[wall.query(lines[k:k + 50000], predicate="intersects")[0]] = True
        out[rows[k:k + 50000][~hit]] = True
    log(f"{out.sum()} of {len(xy)} lamps seen from a track ({len(lines)} lines of sight)")
    return out


def controls(places, walls, rng, one_in=CONTROL):
    """Bare places near lamps, one for `one_in` lamps: 5 to 9 m from a lamp, no lamp within 5 m, not in or beside a house."""
    xy = np.array([p["at"] for p in places], float)
    tree, wall, out = cKDTree(xy), shapely.STRtree(walls), []
    for i in rng.sample(range(len(places)), len(places) // one_in):
        for _ in range(20):
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(5.0, 9.0)
            q = xy[i][0] + r * math.sin(a), xy[i][1] + r * math.cos(a)
            if tree.query(q)[0] >= 5.0 and not len(wall.query(shapely.Point(q).buffer(1.5), predicate="intersects")):
                out.append({**places[i], "at": [round(q[0], 2), round(q[1], 2)], "id": None, "also": [], "kind": "control"})
                break
    return out


def planned(root=ROOT, log=print):
    """The set: {"graph", "lamps": [{"n", "id", "kind", "at", "also", "track", "tier"}]}, the controls among them."""
    import city_placement
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    net, roof = city_placement.Net(g), SR.covered(root, g)
    tracks = shapely.union_all(net.lines)
    if roof is not None:
        tracks = tracks.difference(roof)
    shapely.prepare(tracks)
    points = archive()
    d = shapely.distance(shapely.points(np.array([p[:2] for p in points])), tracks)
    near = [p for p, m in zip(points, d) if m <= REACH]
    places = once(near)
    xy = np.array([p["at"] for p in places], float)
    log(f"{len(points)} lamp points, {len(near)} within {REACH:.0f} m of a track, {len(places)} lamps {dict(Counter(p['kind'] for p in places))}")
    eyes = np.array([ln.interpolate(m).coords[0] for ln in shapely.get_parts(shapely.line_merge(tracks)) for m in np.arange(0.0, ln.length + SIGHT, SIGHT)])
    walls = houses((*(xy.min(0) - 50), *(xy.max(0) + 50)))
    log(f"{len(walls)} houses")
    look = seen(xy, eyes, walls, log=log)
    for p, s in zip(places, look):
        p["track"] = round(float(shapely.distance(shapely.Point(p["at"]), tracks)), 1)
        p["tier"] = 1 if p["track"] <= STREET else 2 if s else 3
    rng = random.Random(SEED)
    bare = controls(places, walls, rng)
    for p in bare:
        p["track"] = round(float(shapely.distance(shapely.Point(p["at"]), tracks)), 1)
    every = sorted(places + bare, key=lambda p: (p["tier"], *walk(p["at"])))
    for n, p in enumerate(every, 1):
        p["n"] = n
    log(f"tiers: {dict(Counter(p['tier'] for p in places))}; {len(bare)} controls")
    return {"graph": g["build"], "points": SR.load(POINTS).get("fetched"), "lamps": every}


def walk(at, cell=200.0):
    """A sorting key that keeps neighbours together: squares row by row, there and back."""
    i, j = math.floor(at[0] / cell), math.floor(at[1] / cell)
    return j, i if j % 2 == 0 else -i, at[0], at[1]


# ---------------------------------------------------------------------------------------------------------------------
# which lamps, on which sheet

def along(name, xy, root=ROOT):
    """The indices of the places within ALONG m of a street's line (data/city.names.json)."""
    import lane_marks  # noqa: F401  (the names are read as tools/lamp_types.py reads them)
    lines = [shapely.LineString(np.asarray(s["p"], float).reshape(-1, 2)) for s in SR.load(os.path.join(root, "data", "city.names.json"))["streets"]
             if s["n"] == name and np.asarray(s["p"], float).size >= 4]
    return np.nonzero(shapely.distance(shapely.points(xy), shapely.union_all(lines)) <= ALONG)[0] if lines else np.zeros(0, int)


def held(at, photo, back=UP + 1.0):
    """Whether all the photo's tiles round a place are here."""
    import lane_marks
    x, y = at
    return all(photo.has(i, j) for i in {math.floor((x + a) / lane_marks.TILE) for a in (-back, 0, back)}
               for j in {math.floor((y + b) / lane_marks.TILE) for b in (-back, 0, back)})


def sampled(plan, photos, each=12, some=100, log=print):
    """The calibration's lamps: up to `each` of a photographed street, `some` drawn at random of those whose tiles are here (both flights first), and one
    control in eight. {"streets": {name: [n]}, "random": [n], "controls": [n]}."""
    rng = random.Random(SEED + 1)
    ps = plan["lamps"]
    real = [p for p in ps if p["kind"] != "control"]
    xy = np.array([p["at"] for p in real])
    out, taken = {}, set()
    for name in STREETS:
        have = [real[i] for i in along(name, xy) if real[i]["tier"] == 1 and real[i]["n"] not in taken and held(real[i]["at"], photos["apr"])]
        out[name] = sorted(p["n"] for p in rng.sample(have, min(each, len(have))))
        taken |= set(out[name])
    both = [p["n"] for p in real if p["n"] not in taken and all(held(p["at"], f) for f in photos.values())]
    drawn = sorted(rng.sample(both, min(some, len(both))))
    bare = [p["n"] for p in ps if p["kind"] == "control" and held(p["at"], photos["apr"])]
    mine = sorted(rng.sample(bare, min(len(bare), (len(taken) + len(drawn)) // 8)))
    log(f"{sum(map(len, out.values()))} lamps of {len(out)} streets, {len(drawn)} of {len(both)} with both flights here, {len(mine)} controls")
    return {"streets": out, "random": drawn, "controls": mine}


def sheets_of(ns, first=1, size=LAMPS):
    return {first + i // size: ns[i:i + size] for i in range(0, len(ns), size)}


def ordered(plan, sample, log=print):
    """{batch: {sheet: [n]}}: the calibration (batches 1 on, shuffled), the set tier by tier, the second reader's random tenth from SECOND on, in the
    order of the set. No batch has lamps of two tiers but the calibration's."""
    rng = random.Random(SEED + 2)
    cal = [n for v in sample["streets"].values() for n in v] + sample["random"] + sample["controls"]
    rng.shuffle(cal)
    rest = [p["n"] for p in plan["lamps"] if p["n"] not in set(cal)]
    tenth = sorted(rng.sample(rest, round(len(rest) / 10)))
    out, sheet, notes = {}, 1, {}
    tier = {p["n"]: p.get("tier", 1) for p in plan["lamps"]}
    parts = [("calibration", cal, 1, FEW)] + [(f"tier {t}", [n for n in rest if tier[n] == t], None, SHEETS) for t in (1, 2, 3)]
    second = [n for t in (1, 2, 3) for n in tenth if tier[n] == t]
    parts += [(f"second reader, tier {t}", [n for n in second if tier[n] == t], SECOND if t == 1 else None, SHEETS) for t in (1, 2, 3)]
    for what, ns, batch, size in parts:
        if not ns:
            continue
        batch = batch or max(int(k) for k in out) + 1
        got = list(sheets_of(ns, sheet).items())
        sheet += len(got)
        for i in range(0, len(got), size):
            out[f"{batch + i // size:04d}"] = {f"{s:05d}": v for s, v in got[i:i + size]}
        notes[what] = [batch, batch + (len(got) - 1) // size]
        log(f"{what}: {len(ns)} places, {len(got)} sheets, batches {notes[what][0]} to {notes[what][1]}")
    return {"batches": out, "parts": notes}


def band(p):
    return next((i for i, m in enumerate(BANDS) if p["track"] <= m), len(BANDS) - 1)


def banded(plan, order, begun, tier=2, log=print):
    """The order with the tier's batches no reader has begun (`begun`: the names of those that have files) made anew: AGAIN places for two readers first, as many of
    each band, then the bands one after another, then the second reader's tenth (the same lamps as before) in the same way."""
    ps, rng = {p["n"]: p for p in plan["lamps"]}, random.Random(SEED + 3)
    left = {b: s for b, s in order["batches"].items() if b not in begun and all(ps[n]["tier"] == tier for v in s.values() for n in v)}
    lists = {second: [n for b, s in left.items() if (int(b) >= SECOND) == second for v in s.values() for n in v] for second in (False, True)}
    cal, each = [], (AGAIN - AGAIN // 8) // len(BANDS)
    for i in range(len(BANDS)):
        of = [n for n in lists[False] if band(ps[n]) == i and ps[n]["kind"] != "control"]
        cal += rng.sample(of, min(each, len(of)))
    bare = [n for n in lists[False] if ps[n]["kind"] == "control"]
    cal += rng.sample(bare, min(AGAIN // 8, len(bare)))
    rng.shuffle(cal)
    out = {b: s for b, s in order["batches"].items() if b not in left}
    parts, sheet = dict(order["parts"]), max(int(s) for v in order["batches"].values() for s in v) + 1
    todo = [(f"tier {tier} again, two readers", cal, False)]
    for second in (False, True):
        for i, m in enumerate(BANDS):
            ns = sorted((n for n in lists[second] if n not in set(cal) and band(ps[n]) == i), key=lambda n: walk(ps[n]["at"]))
            todo.append((f"{'second reader, ' if second else ''}tier {tier} up to {m:.0f} m", ns, second))
    for what, ns, second in todo:
        if not ns:
            continue
        batch = max(int(b) for b in order["batches"] | out if (SECOND <= int(b) < 9000) == second and int(b) < 9000) + 1   # (from 9001 on: places read once more)
        got = list(sheets_of(ns, sheet).items())
        sheet += len(got)
        for i in range(0, len(got), SHEETS):
            out[f"{batch + i // SHEETS:04d}"] = {f"{s:05d}": v for s, v in got[i:i + SHEETS]}
        parts[what] = [batch, batch + (len(got) - 1) // SHEETS]
        log(f"{what}: {len(ns)} places, {len(got)} sheets, batches {parts[what][0]} to {parts[what][1]}")
    return {"batches": out, "parts": parts}


# ---------------------------------------------------------------------------------------------------------------------
# the sheets

def panel(at, azimuth, scale=SCALE):
    """A place's frame: up is the way shadows fall; the place itself DOWN m above its lower edge."""
    a = math.radians(azimuth)
    hx, hy, c = math.cos(a), -math.sin(a), (UP - DOWN) / 2
    return SR.View(at[0] - c * hy, at[1] + c * hx, hx, hy, 2 * ASIDE, UP + DOWN, scale)


def place(view, x, y):
    """The city's m of a panel's [x, y] (aside of the place, up along the shadow)."""
    return view.place(x + ASIDE, y - (UP - DOWN) / 2)


def height(length, azimuth, day):
    """m of a column whose shadow is `length` m long and falls towards `azimuth` in the city's frame. Without NORTH August's heights came out 7 to
    16 % under April's, the more the farther east the shadows fell; with it 2 % over, everywhere the same (306 lamps read on both, 2026-12-25)."""
    return length * math.tan(math.radians(SR.sun_height(azimuth + NORTH, day)))


def drawn_panel(a, title):
    """A panel's photo with rulers in metres from the place and a dot each 5 m."""
    from PIL import Image, ImageDraw
    h, w = a.shape[:2]
    img = Image.new("RGB", (LEFT + w + 6, h + FOOT + 14), (20, 20, 20))
    img.paste(Image.fromarray(a), (LEFT, 14))
    d, f = ImageDraw.Draw(img), SR.font(12)
    d.text((LEFT, 0), title, fill=YELLOW, font=f)
    X, Y = lambda x: LEFT + (x + ASIDE) * SCALE, lambda y: 14 + (UP - y) * SCALE   # noqa: E731
    for m in range(-int(DOWN), int(UP) + 1):
        k = 7 if m % 5 == 0 else 3
        d.line((LEFT - k, Y(m), LEFT - 1, Y(m)), fill=YELLOW)
        d.line((LEFT + w, Y(m), LEFT + w + k - 2, Y(m)), fill=YELLOW)
        if m % 5 == 0:
            d.text((LEFT - 8, Y(m)), str(m), fill=YELLOW, font=f, anchor="rm")
            for x in (-5, 0, 5):
                if (x, m) != (0, 0):      # (a dot on the place would hide what stands there)
                    d.rectangle((X(x) - 1, Y(m) - 1, X(x), Y(m)), fill=YELLOW)
    for m in range(-int(ASIDE), int(ASIDE) + 1):
        d.line((X(m), 14 + h, X(m), 14 + h + (6 if m % 5 == 0 else 3)), fill=YELLOW)
        if m % 5 == 0:
            d.text((X(m), 14 + h + 6), str(m), fill=YELLOW, font=f, anchor="ma")
    return img


def cell(p, photos, shadows):
    """A place's panels beside each other: (image, legend), or None where April's photo is not here."""
    from PIL import Image, ImageDraw
    import route_review as RR
    panels, legend = [], {}
    for name in PANELS:
        title = TITLES[name]
        az = shadows[name].way(*p["at"]) if shadows.get(name) else None
        a = None if az is None else panel(p["at"], az).photo(photos[name])
        if a is None:
            if name == "apr":
                return None
            continue
        shaded = float((a.mean(axis=2) < SR.SHADE).mean())
        legend[name] = {"way": round(az, 1), "shaded": round(shaded, 2)}
        dark = shaded >= LIT[name]
        panels.append(drawn_panel(RR.lifted(a) if dark else SR.stretched(a), title + (", shade out" if dark else "")))
    w, h = len(PANELS) * (panels[0].width + 4), panels[0].height + HEAD
    img = Image.new("RGB", (w, h), (20, 20, 20))
    ImageDraw.Draw(img).text((LEFT, 1), f"n {p['n']}      nearest tram track {p['track']:.0f} m", fill=WHITE, font=SR.font(15))
    for i, q in enumerate(panels):
        img.paste(q, (i * (q.width + 4), HEAD))
    return img, legend


def draw(plan, order, only=None, out=OUT, photos=None, shadows=None, log=print):
    """SSSSS.jpg of the sheets not drawn yet; SSSSS.json, written last, says what each place's panels are."""
    from PIL import Image
    import lane_marks
    photos = photos or {k: lane_marks.Photo(f, fetch=False, log=log) for k, f in FLIGHTS.items()}
    if shadows is None:
        shadows = {}
        for k, f in FLIGHTS.items():
            path = os.path.join(out, SR.SUN_FILE[f])
            shadows[k] = SR.Shadows(SR.load(path)["poles"]) if os.path.exists(path) else None
    ps, n, missing = {p["n"]: p for p in plan["lamps"]}, 0, 0
    for batch, sheets in order["batches"].items():
        if only is not None and int(batch) not in only:
            continue
        for s, ns in sheets.items():
            name = os.path.join(out, "sheets", s)
            if os.path.exists(name + ".json"):
                continue
            cells = [cell(ps[k], photos, shadows) for k in ns]
            if any(c is None for c in cells):
                missing += 1
                continue
            w, h = cells[0][0].width + 10, cells[0][0].height + 6
            img = Image.new("RGB", (w * ACROSS, h * math.ceil(len(cells) / ACROSS)), (90, 90, 120))
            for i, (c, _) in enumerate(cells):
                img.paste(c, ((i % ACROSS) * w, (i // ACROSS) * h))
            os.makedirs(os.path.dirname(name), exist_ok=True)
            with replacing(name + ".jpg", "wb") as f:
                img.save(f, format="JPEG", quality=90)
            SR.save(name + ".json", {str(k): c[1] for k, c in zip(ns, cells)})
            n += 1
            if n % 50 == 0:
                log(f"{n} sheets drawn, up to {s}")
    log(f"{n} sheets drawn, {missing} without April's photo")
    return missing


def again(ns, batch, order, out=OUT, size=SHEETS, extra=None, plan=None, photo=None, shadows=None):
    """Batches from `batch` on for places to be read once more: their cells cut out of the sheets that have them, so no photo is needed; with `extra`, a flight of
    FLIGHTS, its panel is drawn beside them. Adds them to `order`."""
    from PIL import Image
    import route_review as RR
    ps = {p["n"]: p for p in plan["lamps"]} if extra else {}
    where = {n: (s, i) for sheets in order["batches"].values() for s, v in sheets.items() for i, n in enumerate(v) if os.path.exists(os.path.join(out, "sheets", s + ".json"))}
    last = max(int(s) for sheets in order["batches"].values() for s in sheets)
    ns = [n for n in ns if n in where]
    for i in range(0, len(ns), LAMPS):
        name, some, img = f"{last + 1 + i // LAMPS:05d}", ns[i:i + LAMPS], None
        legend = {}
        for k, n in enumerate(some):
            s, j = where[n]
            with Image.open(os.path.join(out, "sheets", s + ".jpg")) as old:
                w, h = old.width // ACROSS, panel_height()
                c = old.crop((j % ACROSS * w, j // ACROSS * h, (j % ACROSS + 1) * w, (j // ACROSS + 1) * h))
            legend[str(n)] = {f: v for f, v in SR.load(os.path.join(out, "sheets", s + ".json"))[str(n)].items()}
            if extra:
                az = shadows.way(*ps[n]["at"])
                a = panel(ps[n]["at"], az).photo(photo)
                wide = Image.new("RGB", (w + int(2 * ASIDE * SCALE) + LEFT + 10, h), (20, 20, 20))
                wide.paste(c.crop((0, 0, w - 10, h)), (0, 0))
                if a is not None:
                    shaded = float((a.mean(axis=2) < SR.SHADE).mean())
                    dark = shaded >= LIT[extra]
                    wide.paste(drawn_panel(RR.lifted(a) if dark else SR.stretched(a), TITLES[extra] + (", shade out" if dark else "")), (w - 10, HEAD))
                    legend[str(n)][extra] = {"way": round(az, 1), "shaded": round(shaded, 2)}
                c, w = wide, wide.width
            img = img or Image.new("RGB", (w * ACROSS, h * math.ceil(len(some) / ACROSS)), (90, 90, 120))
            img.paste(c, (k % ACROSS * w, k // ACROSS * h))
        with replacing(os.path.join(out, "sheets", name + ".jpg"), "wb") as f:
            img.save(f, format="JPEG", quality=92)
        SR.save(os.path.join(out, "sheets", name + ".json"), legend)
        order["batches"].setdefault(f"{batch + i // LAMPS // size:04d}", {})[name] = some
    return order


def panel_height():
    """px of a place on a sheet, its margin with it (cell(), draw())."""
    return int(round((UP + DOWN) * SCALE)) + FOOT + 14 + HEAD + 6


@contextlib.contextmanager
def turn(path=None):
    """One request of the photo's service at a time among the sessions of a machine: the lock file of the tiles' cache, held for a request and its pause."""
    import lane_marks
    path = path or os.path.join(lane_marks.cache_dir(), "fetch.lock")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+") as f:
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError:      # (Windows)
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        yield


def tiles(plan, order, only=None, flight="apr", ask=False, log=print, photo=None, out=OUT, lock=None):
    """The tiles of a flight (of FLIGHTS) the sheets need and the cache lacks; with `ask` fetched one by one, stopping at the first not given."""
    import lane_marks
    photo, ps, need = photo or lane_marks.Photo(FLIGHTS[flight], log=log), {p["n"]: p for p in plan["lamps"]}, {}
    path = os.path.join(out, SR.SUN_FILE[FLIGHTS[flight]])
    shadows = SR.Shadows(SR.load(path)["poles"]) if os.path.exists(path) else None
    for batch, sheets in order["batches"].items():
        if only is None or int(batch) in only:
            for n in (n for ns in sheets.values() for n in ns):
                at = ps[n]["at"]
                v = panel(at, shadows.way(*at) if shadows else WAY[flight])
                c = [v.place(a, b) for a in (0, v.wide) for b in (-v.high / 2, v.high / 2)]
                x0, x1, y0, y1 = (math.floor(f(q[k] for q in c) / lane_marks.TILE) for k in (0, 1) for f in (min, max))
                need.update({(i, j): 1 for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)})
    lack = [q for q in need if not photo.has(*q)]
    log(f"{len(need)} tiles of {flight}, {len(lack)} not here")
    size = 0
    for i, q in enumerate(lack if ask else ()):
        try:
            with turn(lock):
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
    return 0 if ask else len(lack)


# ---------------------------------------------------------------------------------------------------------------------
# the records

def on_panel(q):
    return isinstance(q, list) and len(q) == 2 and SR.number(*q) and abs(q[0]) <= ASIDE + 0.5 and -DOWN - 0.5 <= q[1] <= UP + 0.5


def measured(shadow, azimuth, day):
    """What the points of a panel say: {"high" m, "turned" degrees the read shadow lies off the panel's up, "arms": [[aside, along] m of each
    luminaire from the column's top]}, or None. The sun's height is that of the way the shadows of the poles round it fall (`azimuth`): a read direction errs by 2 degrees or more."""
    if not shadow or not shadow.get("bend"):
        return None
    f, b = shadow["foot"], shadow["bend"]
    turned = math.degrees(math.atan2(b[0] - f[0], b[1] - f[1]))
    return {"high": height(math.dist(f, b), azimuth, day), "turned": turned,
            "arms": [[q[0] - b[0], q[1] - b[1]] for q in shadow.get("lamps", ())]}


def dark(legend):
    """Whether every flight of 2026 a place has lies in deep shade."""
    now = [legend[k]["shaded"] for k in NOW if "shaded" in legend.get(k, ())]
    return bool(now) and min(now) >= DARK


def problems(r, legend=None):
    """What is wrong with a lamp's record."""
    out, st = [], r.get("stands")
    legend = legend or {k: {"way": w} for k, w in WAY.items()}
    if st not in ("there", "none", "?") and not (isinstance(st, list) and len(st) == 3 and st[0] == "off" and on_panel(st[1:])):
        out.append('stands: "there", ["off", x, y], "none" or "?"')
    elif isinstance(st, list) and not MOVED * 0.7 < math.hypot(*st[1:]) <= 6.5:
        out.append("stands: a foot within 1 m of [0, 0] is `there`; one over 6 m away is another lamp")
    if st in ("none", "?"):
        if any(r.get(k) for k in ("form", "family", "shadow")):
            out.append("a place with no lamp, or none that can be told, has no form, family or shadow")
        if st == "?" and not r.get("note"):
            out.append("say in the note what hides it")
        if st == "none" and not r.get("note") and dark(legend):
            out.append("deep shade on both flights of 2026: say in the note what shows there that a lamp would, or `?`")
    else:
        if r.get("form") not in FORMS:
            out.append(f"form is one of {tuple(FORMS)}")
        if r.get("family") not in FAMILIES:
            out.append(f"family is one of {FAMILIES}")
        if r.get("sure") not in SR.SURE:
            out.append(f"sure is one of {SR.SURE}")
        by = r.get("by")
        if not isinstance(by, list) or not by or set(by) - set(SEEN_BY):
            out.append(f"by is a list of {SEEN_BY}")
        elif {"2024", "2025"} & set(by) and r.get("sure") == "high":
            out.append("a lamp only 2024 or 2025 shows is `medium` at most: it may be gone")
    for k, s in (r.get("shadow") or {}).items():
        if k not in legend or not isinstance(s, dict) or not on_panel(s.get("foot")) or s.get("bend") is not None and not on_panel(s["bend"]) \
                or not isinstance(s.get("lamps", []), list) or not all(on_panel(q) for q in s.get("lamps", ())):
            out.append(f"shadow {k}: a flight the sheet shows, foot [x, y], bend [x, y] or null, lamps [[x, y], ...]")
            continue
        got = measured(s, legend[k]["way"], SR.FLOWN_BY[FLIGHTS[k]])
        if got is None:
            continue
        if abs(got["turned"]) > (CURVED if "curve" in (r.get("note") or "") else ASKEW):
            out.append(f"shadow {k}: a shadow falls about straight up the panel; foot and bend lie {got['turned']:.0f} degrees off it: one column's?")
        if not LOW <= got["high"] <= HIGH:
            out.append(f"shadow {k}: {got['high']:.1f} m high: look again")
        if any(math.hypot(*q) > ARM for q in got["arms"]):
            out.append(f"shadow {k}: an arm over {ARM} m: look again")
        want = {"arm": 1, "top": 1, "two": 2}.get(r.get("form"))
        if s.get("lamps") and (want and len(s["lamps"]) != want or r.get("form") == "more" and len(s["lamps"]) < 3):
            out.append(f"shadow {k}: {len(s['lamps'])} luminaires for the form {r['form']}")
        if r.get("form") == "arm" and got["arms"] and math.hypot(*got["arms"][0]) < 0.4:
            out.append(f"shadow {k}: the luminaire is over the column's top: `top`?")
    for q in r.get("others", ()):
        if not (isinstance(q, list) and len(q) == 3 and q[0] in legend and q[0] in NOW and on_panel(q[1:]) and math.hypot(*q[1:]) > 2.0):
            out.append('others: ["apr" or "aug", x, y] of another lamp\'s foot, over 2 m from [0, 0]')
    return out


def checked(path, plan, order, out=OUT, log=print):
    """A reader's file held to the rules and to its batch's lamps; how many records have something wrong."""
    doc, ps, bad = SR.load(path), {p["n"]: p for p in plan["lamps"]}, 0
    sheets = order["batches"][doc["batch"]]
    legends = {int(n): leg for s in sheets for n, leg in SR.load(os.path.join(out, "sheets", s + ".json")).items()}
    got = [r.get("n") for r in doc["lamps"]]
    for n in sorted(set(legends) - set(got)):
        log(f"{n}: no record")
    for n in {n for n in got if got.count(n) > 1 or n not in legends}:
        log(f"{n}: twice, or not of this batch")
    for r in doc["lamps"]:
        found = problems(r, legends.get(r["n"])) if r.get("n") in ps else []
        bad += bool(found)
        for x in found:
            log(f"{r['n']}: {x}")
    bad += len(set(legends) ^ set(got))
    log(f"{len(doc['lamps'])} records of {len(legends)}, {bad} with something wrong")
    return bad


def reader(name, out=OUT, batches=None):
    """{n: record} of one reader's files."""
    got = {}
    for p in sorted(glob.glob(os.path.join(out, "read", f"{name}-*.json"))):
        doc = SR.load(p)
        if batches is None or int(doc["batch"]) in batches:
            got.update({r["n"]: r for r in doc["lamps"]})
    return got


def word(r):
    return r["stands"] if isinstance(r["stands"], str) else "off"


def legends_of(out=OUT):
    got = {}
    for p in glob.glob(os.path.join(out, "sheets", "*.json")):
        got.update({int(n): leg for n, leg in SR.load(p).items()})
    return got


def figure(r, legend):
    """A record's height and arms: {flight: measured()}."""
    return {k: m for k, s in (r.get("shadow") or {}).items() if k in legend and (m := measured(s, legend[k]["way"], SR.FLOWN_BY[FLIGHTS[k]]))}


def high(r, legend):
    """A record's height: of the first flight, in the order of FLIGHTS, that shows its shadow whole."""
    got = figure(r, legend)
    return next((got[k]["high"] for k in FLIGHTS if k in got), None)


def agree(one, two, legends, log=print):
    """How often two readers say the same of the lamps both had."""
    n, off, both = Counter(), defaultdict(list), sorted(set(one) & set(two))
    words = Counter()
    for k in both:
        a, b = one[k], two[k]
        words[" / ".join(sorted((word(a), word(b))))] += 1
        n["lamps"] += 1
        n["stands the same"] += ("none" if word(a) == "none" else "?" if word(a) == "?" else "yes") == ("none" if word(b) == "none" else "?" if word(b) == "?" else "yes")
        if word(a) in ("none", "?") or word(b) in ("none", "?"):
            continue
        n["both see a lamp"] += 1
        for f in ("form", "family"):
            told = "?" not in (a[f], b[f])
            n[f"{f}: both tell"] += told
            n[f"{f}: the same"] += told and a[f] == b[f]
        if a["form"] != b["form"]:
            words["form " + " / ".join(sorted((a["form"], b["form"])))] += 1
        ha, hb = high(a, legends[k]), high(b, legends[k])
        if ha and hb:
            off["height, two readers"].append(abs(ha - hb))
    for r, leg in [(r, legends[k]) for m in (one, two) for k, r in m.items()]:
        got = figure(r, leg)
        for k in ("aug", "apr24", "jun25"):
            if k in got and "apr" in got:
                off[f"height, one reader's {k} less apr"].append(got[k]["high"] - got["apr"]["high"])
                off[f"... {k}, without sign"].append(abs(got[k]["high"] - got["apr"]["high"]))
    log(json.dumps({"n": dict(n), "words": dict(words.most_common()), "m (median, 90 %, of)": {k: [*SR.shares(v), len(v)] for k, v in off.items()}}, ensure_ascii=False, indent=1))
    return n, words, off


def judge(plan, sample, legends, out=OUT, log=print):
    """Each reader against what is known without them: the controls, and the forms the maintainer's photos show on the six streets."""
    names = sorted({os.path.basename(p).split("-")[0] for p in glob.glob(os.path.join(out, "read", "*-*.json"))})
    kinds, told = {p["n"]: p["kind"] for p in plan["lamps"]}, {}
    for name in names:
        got = reader(name, out)
        t = told[name] = {"controls": Counter(word(got[n]) for n in got if kinds[n] == "control"), "by the archive's kind": defaultdict(Counter), "streets": {}}
        for n, r in got.items():
            t["by the archive's kind"][kinds[n]][word(r)] += 1
        for street, ns in sample["streets"].items():
            rs = [(got[n], legends[n]) for n in ns if n in got]
            hs = [h for r, leg in rs if (h := high(r, leg))]
            t["streets"][f"{street} ({STREETS[street]})"] = {"stands": Counter(word(r) for r, _ in rs), "form": Counter(r["form"] for r, _ in rs if r.get("form")),
                                                             "family": Counter(r["family"] for r, _ in rs if r.get("family")), "height": [round(float(np.median(hs)), 1), len(hs)] if hs else None}
        log(name + ": " + json.dumps(t, ensure_ascii=False, indent=1))
    return told


# ---------------------------------------------------------------------------------------------------------------------
# the readings by lamp

def rise(ground, at, shadow, azimuth):
    """m the ground (tools/ipr_dtm.py) rises from a shadow's foot to where the column's top falls: a shadow that climbs a bank is that much too short. 0 where
    the terrain has no height."""
    from geo import ORIGIN
    v = panel(at, azimuth)
    (x0, y0), (x1, y1) = place(v, *shadow["foot"]), place(v, *shadow["bend"])
    z = ground.sample(np.array([x0, x1]) + ORIGIN[0], np.array([y0, y1]) + ORIGIN[1])
    return float(z[1] - z[0]) if np.isfinite(z).all() else 0.0


WIRED = re.compile(r"mast with wires|wire mast|holds the (tram|wire)|tram wire|carries the")   # (readers were not asked: what a note says in passing)
GUESSED = re.compile(r"guess|estimat|usual|carried down|inferred")


def rough(r):
    """Whether a record's height rests on a point the reader did not see: no foot among what was seen, or a note that says so."""
    return "foot" not in r.get("by", ()) or bool(GUESSED.search(r.get("note", "").lower()))


def uncertain(r):
    """Whether a lamp's record counts as `?`: seen on an older flight alone and `low`, it may be gone (the blind check of tier 1, PR #1546: of two such lamps
    looked at neither shows in 2026)."""
    return word(r) in ("there", "off") and r.get("sure") == "low" and bool({"2024", "2025"} & set(r.get("by", ())))


def paired(rows):
    """Marks lamps that would stand within PAIR m of each other, one of them off its point: `pair` names the other, so that one lamp is not drawn twice."""
    ps = [(r.get("foot") or r["at"], r) for r in rows if word(r) in ("there", "off") and "is" not in r]
    if len(ps) < 2:
        return 0
    n, tree = 0, cKDTree(np.array([p for p, _ in ps], float))
    for i, j in tree.query_pairs(PAIR):
        a, b = ps[i][1], ps[j][1]
        if "off" in (word(a), word(b)):
            a["pair"], b["pair"], n = b["id"], a["id"], n + 1
    return n


def agreed_gone(row):
    """Whether a lamp is gone for every reader it had, two at least, or for the third where these two differ: what a removal list may take."""
    return row["stands"] == "none" and (row.get("third") == "gone" or len(row["readers"]) > 1 and set(row["readers"]) == {"none"})


def ruled(told, rs):
    """The record a lamp counts with after the third reader's word on it (final.json), `rs`: [(reader, record)]."""
    if told["state"] == "stands":      # (as the reader has it who saw it)
        return next(r for _, r in rs if word(r) in ("there", "off"))
    return {"stands": "none" if told["state"] == "gone" else "?",
            "note": f"the third reader: {told.get('why') or 'not read, no tiles'}; the first: {rs[0][1].get('note', '')}"}


def beside(told, others):
    """The lamp a third reader saw 2 to 6 m from a gone one and no list has: {"at", "readers"}, with form and family where another reader's foot is there too.
    `others`: [(foot, record or None)] of the lamps the other readers saw round this one."""
    if told.get("aside_list") != UNLISTED:
        return None
    near = sorted((d, i) for i, (q, _) in enumerate(others) if (d := math.dist(q, told["aside"])) <= AGREED)
    r = others[near[0][1]][1] if near else None
    return {"at": told["aside"], "readers": 1 + bool(near), **({k: r[k] for k in ("form", "family")} if r else {})}


def left(points, lamps, rows):
    """The archive's `points` without those of the lamps that are gone for every reader: a new lamp beside one of these is no lamp of the archive.
    `lamps`: once()'s, or a plan's, which name the points a lamp has beside its own."""
    gone = {r["id"] for r in rows if agreed_gone(r)}
    out = {i for p in lamps if p["id"] in gone for i in (p["id"], *p.get("also", ()))}
    return [p for p in points if p[3] not in out]


def by_lamp(plan, legends, out=OUT, log=print, ground=None):
    """{"lamps": [row], "extra": [[x, y, readers]]}: every lamp's readings together, and lamps seen that the archive has not."""
    names = sorted({os.path.basename(p).split("-")[0] for p in glob.glob(os.path.join(out, "read", "*-*.json"))}, key=lambda k: (k != ONCE_MORE, k))
    readers, shadows = {k: reader(k, out) for k in names}, {}
    shade, before = reader(ONCE_MORE, out, range(SHADE, 10000)), reader(ONCE_MORE, out, range(1, SHADE))
    for k, f in FLIGHTS.items():
        path = os.path.join(out, SR.SUN_FILE[f])
        shadows[k] = SR.Shadows(SR.load(path)["poles"]) if os.path.exists(path) else None
    points = archive()
    known = cKDTree(np.array([p[:2] for p in points]))
    if ground is None:
        from ipr_dtm import IprDtm
        ground = IprDtm()
    path = os.path.join(out, "checked.json")
    settled = SR.load(path) if os.path.exists(path) else {}   # ({n: {"stands", "why"}}: what the blind check says of a record goes before every reader)
    path = os.path.join(out, "final.json")
    final = {r["n"]: r for r in SR.load(path)} if os.path.exists(path) else {}   # (the third reader's word on the lamps gone for one of two, #1656)
    path = os.path.join(out, lamp_levels.FILE)
    level = SR.load(path) if os.path.exists(path) else {}     # ({n: [kind, source]}: another level lies there, tools/lamp_levels.py)
    rows, more, n, around = [], [], Counter(), defaultdict(list)
    for p in plan["lamps"]:
        rs = [(k, r[p["n"]]) for k, r in readers.items() if p["n"] in r]
        for k, r in rs:
            feet = [place(panel(p["at"], legends[p["n"]][f]["way"]), x, y) for f, x, y in r.get("others", ())]
            more += [(*q, k, p["n"]) for q in feet]
            around[p["n"]] += [(q, None) for q in feet]
            if isinstance(r["stands"], list):
                around[p["n"]].append((place(panel(p["at"], legends[p["n"]]["apr"]["way"]), *r["stands"][1:]), r))
        if p["kind"] == "control" or not rs:
            n["controls" if p["kind"] == "control" else "not read"] += 1
            continue
        first = rs[0][1]
        told = settled.get(str(p["n"]))
        if told or uncertain(first):
            first = {"n": p["n"], "stands": told["stands"] if told else "?", "note": f"{told['why'] if told else 'seen on an older flight only, low'}; the reader: {first.get('note', '')}"}
            n["... settled by the check" if told else "... an older flight's, low"] += 1
        elif p["n"] in final and len(rs) > 1:
            first = ruled(final[p["n"]], rs)
            n[f"... the third reader's: {final[p['n']]['state']}"] += 1
        row = {k: p[k] for k in ("n", "id", "at", "tier", "track")}
        row["stands"] = first["stands"]
        row["readers"] = [word(r) for _, r in rs]
        if p["n"] in final and not told:
            row["third"] = final[p["n"]]["state"]
            if b := beside(final[p["n"]], around[p["n"]]):
                row["beside"] = {**b, "at": [round(float(v), 2) for v in b["at"]]}
        if p["tier"] not in CHECKED:
            row["unchecked"] = True
        if p["n"] in shade:
            row["was"] = word(before.get(p["n"]) or next(r for k, r in rs if k != ONCE_MORE))
        n[word(first)] += 1
        if word(first) not in ("none", "?"):
            row.update({k: first[k] for k in ("form", "family", "sure", "by")})
            if len(rs) > 1 and rs[1][1] is not first and word(rs[1][1]) not in ("none", "?"):
                row["second"] = {k: rs[1][1][k] for k in ("form", "family")}
            leg, got = legends[p["n"]], figure(first, legends[p["n"]])
            f = next((k for k in FLIGHTS if k in got), None)
            if f:
                a = math.radians(leg[f]["way"])
                up = rise(ground, p["at"], first["shadow"][f], leg[f]["way"])
                row["high"], row["rise"], row["from"] = round(got[f]["high"] + up, 1), round(up, 1), f
                if rough(first):
                    row["rough"] = True
                row["arms"] = [[round(math.hypot(u, v), 1), round((math.degrees(a + math.atan2(u, v))) % 360)] for u, v in got[f]["arms"]]
            if isinstance(first["stands"], list):
                row["foot"] = [round(v, 2) for v in place(panel(p["at"], legends[p["n"]]["apr"]["way"]), *first["stands"][1:])]
                d, i = known.query(row["foot"])
                if d <= KNOWN and points[i][3] not in (p["id"], *p["also"]):
                    row["is"] = points[i][3]      # (the archive has that lamp too: this one is gone, or was moved there)
                    n["off, another lamp's foot"] += 1
        if str(p["n"]) in level and (first["stands"] in ("none", "?") or "is" in row):     # (the photo shows the top level only)
            row["level"] = level[str(p["n"])]
            if first["stands"] != "?":
                n["... may stand on a level under what the photo shows"] += 1
                n[word(first)] -= 1
                n["?"] += 1
                n["off, another lamp's foot"] -= "is" in row
                first = {"stands": "?", "note": f"not readable from above, {lamp_levels.KINDS[row['level'][0]]}; the reader: {first.get('note', '')}"}
                row = {k: row[k] for k in ROW if k in row} | {"stands": "?"}
        if first.get("note"):
            row["note"] = first["note"]
            if word(first) not in ("none", "?") and WIRED.search(first["note"].lower()):
                row["wired"] = True
        rows.append(row)
    n["pairs within 2 m"] = paired(rows)
    extra, stay = [], left(points, plan["lamps"], rows)
    known = cKDTree(np.array([p[:2] for p in stay])) if stay else None
    for x, y, k, m in more:
        if (known is None or known.query((x, y))[0] > 2.5) and not any(math.dist((x, y), q[:2]) <= 2.0 for q in extra):
            extra.append([round(x, 2), round(y, 2), k, m])
    log(f"{len(rows)} lamps read ({dict(n)}), {len(extra)} seen that the archive has not")
    return {"lamps": rows, "extra": extra}


PACKED = ("plan.json", "sample.json", "order.json", "checked.json", "final.json", lamp_levels.FILE, *SR.SUN_FILE.values())


def gather(plan, out=OUT, raw=RAW, log=print):
    """Every reading by lamp, and the readers' own files, into raw/lamp-reading/."""
    legends = legends_of(out)
    got = by_lamp(plan, legends, out, log)
    doc = {"format": 1, "graph": plan["graph"], "flights": {"apr": "IPR Praha, 7 and 8 April 2026", "aug": "IPR Praha, 12 and 13 August 2026",
                                                                      "apr24": "IPR Praha, 7 and 8 April 2024", "jun25": "IPR Praha, true orthophoto, 30 June 2025"}, **got}
    a = SR.squeezed(os.path.join(raw, "lamps.json.gz"), doc)
    files = {os.path.basename(p): SR.load(p) for p in sorted(glob.glob(os.path.join(out, "read", "*.json")))}
    b = SR.squeezed(os.path.join(raw, "readers.json.gz"), {"lamps": doc, "read": files, "legend": legends, "files": {
        k: SR.load(os.path.join(out, k)) for k in PACKED if os.path.exists(os.path.join(out, k))}})
    for name in ("lamps.json.gz", "readers.json.gz"):
        with open(os.path.join(raw, name), "rb") as f:
            log(f"{name} sha256 {hashlib.sha256(f.read()).hexdigest()}")
    log(f"raw/lamp-reading: lamps.json.gz {a / 1000:.0f} kB, readers.json.gz {b / 1000:.0f} kB")
    return got


def unpack(out=OUT, raw=RAW, log=print):
    doc = SR.load(os.path.join(raw, "readers.json.gz"))
    SR.squeezed(os.path.join(raw, "lamps.json.gz"), doc["lamps"])
    for name, got in doc["read"].items():
        SR.save(os.path.join(out, "read", name), got)
    for name, got in doc["files"].items():
        SR.save(os.path.join(out, name), got)
    for batch in doc["files"]["order.json"]["batches"].values():
        for s, ns in batch.items():
            if all(str(n) in doc["legend"] for n in ns):
                SR.save(os.path.join(out, "sheets", s + ".json"), {str(n): doc["legend"][str(n)] for n in ns})
    log(f"{len(doc['read'])} files, {len(doc['legend'])} places into {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, words in (("plan", "the lamps, numbered"), ("sample", "the calibration's"), ("order", "sheets and batches"), ("bands", "tier 2's unread lamps in new batches by distance"), ("tiles", "the photo's tiles they lack"),
                        ("sheets", "draw them"), ("judge", "the readers against the controls and the photographed streets"),
                        ("gather", "the readings by lamp"), ("unpack", "the readers' files back")):
        ap.add_argument(f"--{name}", action="store_true", help=words)
    ap.add_argument("--ask", action="store_true", help="--tiles: fetch them (the maintainer approves a run)")
    ap.add_argument("--flight", choices=tuple(FLIGHTS), default="apr")
    ap.add_argument("--batches", help="these batches: 1-20")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--final", metavar="FILE", help="take the third reader's words on the lamps gone for one of two (#1656)")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    only = SR.ranged(a.batches) if a.batches else None
    if a.plan:
        SR.save(os.path.join(a.out, "plan.json"), planned())
    if a.unpack:
        unpack(a.out)
    plan = SR.load(os.path.join(a.out, "plan.json"))
    if a.sample:
        import lane_marks
        SR.save(os.path.join(a.out, "sample.json"), sampled(plan, {k: lane_marks.Photo(f, fetch=False) for k, f in FLIGHTS.items()}))
    if a.order:
        SR.save(os.path.join(a.out, "order.json"), ordered(plan, SR.load(os.path.join(a.out, "sample.json"))))
    if a.bands:
        path = os.path.join(a.out, "order.json")
        begun = {os.path.basename(p)[:-5].split("-", 1)[1] for p in glob.glob(os.path.join(a.out, "read", "*-*.json"))}
        SR.save(path, banded(plan, SR.load(path), begun))
    if a.tiles or a.sheets or a.check:
        order = SR.load(os.path.join(a.out, "order.json"))
        if a.tiles and tiles(plan, order, only, a.flight, a.ask):
            return 1
        if a.sheets and draw(plan, order, only, a.out):
            return 1
        if a.check:
            return 1 if checked(a.check, plan, order, a.out) else 0
    if a.agree:
        agree(*(reader(x, a.out, only) for x in a.agree), legends_of(a.out))
    if a.judge:
        judge(plan, SR.load(os.path.join(a.out, "sample.json")), legends_of(a.out), a.out)
    if a.final:
        SR.save(os.path.join(a.out, "final.json"), [r for r in SR.load(a.final)["records"] if "n" in r])
    if a.gather:
        gather(plan, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
