# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which tram platforms have a PID departure board, read from the orthophoto by its shadow (#1572).

    python -P -E tools/board_reading.py --plan             # the trial's platforms and their shuffled pictures: plan.json, batches.json
    python -P -E tools/board_reading.py --tiles            # the photo's tiles all 634 platforms need, and those not here (asks for none)
    python -P -E tools/board_reading.py --fetch 33         # ... asks for those not here, if they are that many or fewer
    python -P -E tools/board_reading.py --plan --rest reports/board-reading --out reports/board-reading/rest   # all other platforms
    python -P -E tools/board_reading.py --again --out …    # a second pass over the platforms whose two readings differ
    python -P -E tools/board_reading.py --boards FILE --out … --with …   # every platform's answer over several folders
    python -P -E tools/board_reading.py --table FILE --propose FILE   # what pidBoards would be with them: never written to data/
    python -P -E tools/board_reading.py --pictures         # those not drawn yet (heavy queue, shared)
    python -P -E tools/board_reading.py --check FILE       # a reader's file held to the rules
    python -P -E tools/board_reading.py --score            # the readings against data/truth.json pidBoards, and against each other
    python -P -E tools/board_reading.py --compare          # where the masts were read against tools/tile_platforms.py's estimate
    python -P -E tools/board_reading.py --sources          # OSM's display tags and the timetable against the boards known and read

What a reader is told: docs/research/board-reading.md. What was found: docs/research/board-reading-2026-12.md.
Everything lies in reports/board-reading/. --tiles, --plan and --pictures want raw/ortho-tiles, --sources raw/osm, raw/proj and raw/PID_GTFS.zip. The two sun files there are tools/support_reading.py --sun's (sun.json, sun-august.json).

**A picture** is one platform on one flight (7 and 8 April 2026, or 12 and 13 August 2026), the tram driving to the right, in rows of up to
ROW m, two rows a file (NNN.1.jpg, NNN.2.jpg, NNN.3.jpg). April and August of a platform have unrelated numbers and are never in one batch, so that a
reader answers for each alone. Nothing says which stop it is, nor whether a board is known there. Where much of it lies in shade a twin
with the shade taken out is beside it (NNN.1.lift.jpg).
Beside the rows the shadow a board casts there on that day is drawn at the photo's own scale (`board_shadow`), with a stop post's.

**The platforms**: all with a board in data/truth.json (`known`), and CONTROLS others: `opposite` a known one, `large` (most lines) and
`small` (one or two lines). Nobody has said of any control that it has no board: they are unknown, not negatives.

**`bar`** is how wide the panel's shadow falls beside its mast's, in metres, if the panel hangs square to the track: near 0 the sun shone
along the panel and the shadow is a bare stroke, however sharp the photo.
"""
import argparse
import glob
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import support_reading as SR  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "board-reading")
SEED = 1572
FLIGHTS = {"april": "leafoff", "august": "summer"}
CONTROLS = {"opposite": 14, "large": 9, "small": 9}
NAMED = ("Malostranská",)        # looked for by the maintainer and not in the data: always among the large ones
ROW, ENDS = 30.0, 2.0            # m of platform a row at most, and m shown past each of its ends
LEFT, RIGHT = 2.5, 11.5          # m shown left and right of the track
SCALE = 46                       # px a metre (the photo has 14; enlarged for the eye)
SIDE = 250                       # px of the column with the shadows
BATCH = 10
LETTERS = "abcde"               # a picture's rows (the longest platform, Ústřední dílny DP H, is 127 m)
READERS = ("A", "B")
PANEL, LOW, TOP = 1.40, 2.55, 3.25     # m: the board of src/stopModels.js (width, lower and upper edge)
POST, POST_TOP = 0.56, 3.45            # m: a stop's post
SEEN, SURE = ("seen", "none", "?"), ("high", "medium", "low")
WAYS = ("across", "along", "?")
SAME = 1.5                       # m within which two readings are of one mast
CYAN, YELLOW = (0, 235, 235), (255, 225, 0)


def rd(name, root=ROOT):
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------------------------------------------------
# where a platform lies

def platform_way(s, line_of):
    """The track beside a platform, from its rear end to its front: [(x, y)] about 1 m apart. `line_of(e)`: a function of an edge giving
    (its length, m -> (x, y)). Over two edges the pieces that meet are taken."""
    def piece(e, a, b):
        _, at = line_of(e)
        n = max(1, int(round(abs(b - a))))
        return [at(a + (b - a) * i / n) for i in range(n + 1)]
    (e, a), (f, b) = s["p0"], s["p1"]
    if e == f:
        return piece(e, a, b)
    best = None
    for p in (0.0, line_of(e)[0]):
        for q in (0.0, line_of(f)[0]):
            u, v = piece(e, a, p), piece(f, q, b)
            gap = math.dist(u[-1], v[0])
            if best is None or gap < best[0]:
                best = gap, u + v[1:]
    return best[1] if best[0] < 3.0 else None


def along(way, m):
    """The point m metres on along a way (before its start and past its end straight on)."""
    left = m
    if m < 0:
        (x0, y0), (x1, y1) = way[0], way[min(3, len(way) - 1)]
        d = math.dist((x0, y0), (x1, y1)) or 1.0
        return x0 + (x1 - x0) * m / d, y0 + (y1 - y0) * m / d
    for (x0, y0), (x1, y1) in zip(way, way[1:]):
        d = math.dist((x0, y0), (x1, y1))
        if left <= d and d > 0:
            return x0 + (x1 - x0) * left / d, y0 + (y1 - y0) * left / d
        left -= d
    (x0, y0), (x1, y1) = way[-1], way[max(0, len(way) - 4)]
    d = math.dist((x0, y0), (x1, y1)) or 1.0
    return x0 + (x0 - x1) * left / d, y0 + (y0 - y1) * left / d


def length(way):
    return sum(math.dist(p, q) for p, q in zip(way, way[1:]))


def rows(way):
    """A platform's rows from its rear to its front: [(from m, to m, View)], the track LEFT m under a row's upper edge."""
    whole = length(way) + 2 * ENDS
    n = max(1, math.ceil(whole / ROW - 1e-6))
    out = []
    for i in range(n):
        a, b = -ENDS + whole * i / n, -ENDS + whole * (i + 1) / n
        (x0, y0), (x1, y1), (xm, ym) = along(way, a), along(way, b), along(way, (a + b) / 2)
        d = math.dist((x0, y0), (x1, y1)) or 1.0
        hx, hy = (x1 - x0) / d, (y1 - y0) / d
        off = (RIGHT - LEFT) / 2
        cx, cy = (x0 + x1) / 4 + xm / 2, (y0 + y1) / 4 + ym / 2     # (between the chord and the curve)
        out.append((a, b, SR.View(cx + hy * off, cy - hx * off, hx, hy, wide=b - a, high=LEFT + RIGHT, scale=SCALE)))
    return out


def to_platform(way, x, y):
    """(m from the platform's front end back, m right of the track) of a place."""
    best, m = None, 0.0
    for (x0, y0), (x1, y1) in zip(way, way[1:]):
        d = math.dist((x0, y0), (x1, y1))
        if d == 0:
            continue
        hx, hy = (x1 - x0) / d, (y1 - y0) / d
        t = (x - x0) * hx + (y - y0) * hy
        k = min(max(t, 0.0), d)
        off = math.dist((x, y), (x0 + hx * k, y0 + hy * k))
        if best is None or off < best[0]:
            best = off, m + t, (x - x0) * hy - (y - y0) * hx
        m += d
    return round(m - best[1], 2), round(best[2], 2)


# ---------------------------------------------------------------------------------------------------------------------
# the shadow

def board_shadow(way_of_shadow, height_of_sun, heading, towards=1):
    """The shadow of a board whose foot is at (0, 0), in m of (right, up) of a picture whose right is `heading` (degrees from north): the
    mast's line and the panel's four corners. The panel hangs square to the track, `towards` it (1) or away from it (-1)."""
    a = math.radians(way_of_shadow - heading)
    k = 1 / math.tan(math.radians(height_of_sun))
    r, up = math.cos(a) * k, -math.sin(a) * k      # (m on the picture a metre of height throws its shadow)
    mast = [(0.0, 0.0), (r * TOP, up * TOP)]
    panel = [(r * z, up * z + towards * w) for z, w in ((LOW, 0.0), (TOP, 0.0), (TOP, PANEL), (LOW, PANEL))]
    return mast, panel


def bar(way_of_shadow, heading):
    """m the shadow of a panel square to the track reaches to the side of its mast's shadow."""
    return PANEL * abs(math.cos(math.radians(way_of_shadow - heading)))


# ---------------------------------------------------------------------------------------------------------------------
# the plan

def chosen(stops, known, usable, seed=SEED):
    """{id: kind} of the trial's platforms. `stops`: data/city.stops.json's; `usable`: ids that can be drawn on both flights."""
    rnd = random.Random(seed)
    at = {s["id"]: s for s in stops}
    out = {i: "known" for i in known if i in usable}
    free = [s for s in stops if s["id"] in usable and s["id"] not in known]
    names = {at[i]["name"] for i in known}
    opposite = []
    for i in sorted(known):
        near = sorted((math.dist(at[i]["q"], s["q"]), s["id"]) for s in free if s["name"] == at[i]["name"])
        if near and near[0][1] not in opposite:
            opposite.append(near[0][1])
    out.update({i: "opposite" for i in rnd.sample(opposite, min(CONTROLS["opposite"], len(opposite)))})
    day = lambda s: sum(1 for n in s["lines"] if n.isdigit() and int(n) < 90)  # noqa: E731
    others = [s for s in free if s["name"] not in names]
    large = [s["id"] for s in others if s["name"] in NAMED][:2]
    for s in sorted(others, key=lambda s: (-day(s), s["id"])):
        if len(large) < CONTROLS["large"] and s["id"] not in large and not any(at[i]["name"] == s["name"] for i in large if s["name"] not in NAMED):
            large.append(s["id"])
    out.update({i: "large" for i in large})
    small = sorted(s["id"] for s in others if 0 < day(s) <= 2 and s["id"] not in out)
    out.update({i: "small" for i in rnd.sample(small, min(CONTROLS["small"], len(small)))})
    return out


def shuffled(ids, seed=SEED, size=BATCH, first_number=101):
    """The pictures' numbers and batches: ({n: (id, flight)}, {batch: [n]}), no platform twice in a batch. The first half of the batches has
    every platform once, the second half its other flight."""
    rnd = random.Random(seed + 1)
    ids = sorted(ids)
    halves = {i: rnd.random() < 0.5 for i in ids}
    first = [(i, "april" if halves[i] else "august") for i in ids]
    second = [(i, "august" if halves[i] else "april") for i in ids]
    rnd.shuffle(first)
    rnd.shuffle(second)
    order = first + second
    numbers = list(range(first_number, first_number + len(order)))
    rnd.shuffle(numbers)
    pictures, batches = {}, {}
    for part, base in ((range(len(first)), 1), (range(len(first), len(order)), 1 + math.ceil(len(first) / size))):
        for k, j in enumerate(part):
            pictures[numbers[j]] = order[j]
            batches.setdefault(f"{base + k // size:02d}", []).append(numbers[j])
    return pictures, batches


class City:
    def __init__(self, root=ROOT):
        import city_placement
        self.net = city_placement.Net(rd("city.graph.json", root))
        self.stops = rd("city.stops.json", root)["stops"]
        self.placed = {s["id"]: s for s in rd("city.placement.json", root)["stops"]}
        self.known = rd("truth.json", root)["pidBoards"]

    def way(self, i):
        s = self.placed[i]
        if "p0" not in s:
            return None
        return platform_way(s, lambda e: (self.net.length[e], lambda m: self.net.at(e, m)))


def tiles_of(way):
    import lane_marks
    out = set()
    for _, _, v in rows(way):
        c = [v.place(a, b) for a in (0, v.wide) for b in (-v.high / 2, v.high / 2)]
        x0, x1, y0, y1 = (math.floor(f(q[k] for q in c) / lane_marks.TILE) for k in (0, 1) for f in (min, max))
        out |= {(i, j) for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)}
    return out


def lacking(ways):
    """{flight: ({tile} needed, {tile} not here, {id} of a platform without one)}."""
    import lane_marks
    out = {}
    for name, flight in FLIGHTS.items():
        photo, need, no, bad = lane_marks.Photo(flight, fetch=False), set(), set(), set()
        for i, way in ways.items():
            t = tiles_of(way)
            miss = {q for q in t if not photo.has(*q)}
            need |= t
            no |= miss
            if miss:
                bad.add(i)
        out[name] = need, no, bad
    return out


def fetch(ways, most, log=print):
    """The tiles `ways` lack, asked of the provider one after another into the machine's cache: none where they are more than `most`,
    and no more once it refuses (lane_marks.Refused)."""
    import lane_marks
    want = [(name, q) for name, (_, no, _) in lacking(ways).items() for q in sorted(no)]
    if len(want) > most:
        sys.exit(f"{len(want)} tiles are not here, more than the {most} allowed: none asked for")
    size = 0
    for name, q in want:
        photo = lane_marks.Photo(FLIGHTS[name], log=log)
        if not photo.download(*q):
            log(f"{name} {q}: not had")
            continue
        size += os.path.getsize(photo.path(*q))
    log(f"{len(want)} tiles asked for, {size / 2**20:.1f} MB had")


def pinned(name, tiles):
    """How many of the tiles the snapshot holds (the others are the machine's cache's alone)."""
    import lane_marks
    return sum(os.path.exists(os.path.join(lane_marks.RAW_TILES, FLIGHTS[name], f"{i}_{j}.jpg")) for i, j in tiles)


def plan(out=OUT, rest=None, log=print):
    """The trial's plan, or that of every platform the plan in the folder `rest` has not (numbers from 1001)."""
    c = City()
    ways = {s["id"]: c.way(s["id"]) for s in c.stops}
    ways = {i: w for i, w in ways.items() if w}
    held = lacking(ways)
    usable = {i for i in ways if not any(i in bad for _, _, bad in held.values())}
    for i in sorted(set(c.known) - usable):
        log(f"{i}: known, and not to be drawn on both flights")
    if rest:
        had = SR.load(os.path.join(rest, "plan.json"))["platforms"]
        kinds = {i: "rest" for i in sorted(usable - set(had))}
        pictures, batches = shuffled(kinds, first_number=1001)
    else:
        kinds = chosen(c.stops, c.known, usable)
        pictures, batches = shuffled(kinds)
    SR.save(os.path.join(out, "plan.json"), {"platforms": kinds, "pictures": {str(n): v for n, v in sorted(pictures.items())}, "seed": SEED})
    SR.save(os.path.join(out, "batches.json"), batches)
    log(f"{len(kinds)} platforms {dict(Counter(kinds.values()))}, {len(pictures)} pictures in {len(batches)} batches")


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

def draw(photo, way, band, shadow, day, n, flight, lift=False):
    """A picture's files as images: [Image], or None where a tile is not here, or where `lift` is asked and little of it lies in shade."""
    from PIL import Image, ImageDraw
    R, f, small = SR.RULER, SR.font(15), SR.font(13)
    strips, all_rows = [], rows(way)
    photos = [v.photo(photo) for _, _, v in all_rows]
    if any(g is None for g in photos) or lift and np.mean([(g.mean(axis=2) < SR.SHADE).mean() for g in photos]) < SR.SHADED:
        return None
    for k, ((_, _, v), got) in enumerate(zip(all_rows, photos)):
        img = Image.new("RGB", (v.w + 2 * R + SIDE, v.h + 2 * R), (20, 20, 20))
        img.paste(Image.fromarray(SR.RR.lifted(got) if lift else SR.stretched(got)), (R, R))
        d = ImageDraw.Draw(img)
        X, Y = lambda u: R + u * SCALE, lambda q: R + (v.high / 2 - q) * SCALE   # noqa: E731, B023
        d.text((R, 2), f"{n}   row {LETTERS[k]}   {flight.upper()} 2026   the tram drives to the right; u along, v up; metres{'   (shade taken out)' if lift else ''}", fill=YELLOW, font=f)
        for m in range(int(v.wide) + 1):
            s = 10 if m % 5 == 0 else 5
            d.line((X(m), R + v.h, X(m), R + v.h + s), fill=YELLOW)
            if m % 5 == 0:
                d.text((X(m), R + v.h + 12), str(m), fill=YELLOW, font=f, anchor="ma")
        for m in range(-int(v.high / 2), int(v.high / 2) + 1):
            s = 10 if m % 5 == 0 else 5
            for x, w in ((R, -1), (R + v.w, 1)):
                d.line((x, Y(m), x + w * s, Y(m)), fill=YELLOW)
            if m % 5 == 0:
                d.text((R - 12, Y(m)), str(m), fill=YELLOW, font=f, anchor="rm")
        total = length(way)
        for m in np.arange(0.0, total + 0.01, total / max(1, round(total / 2.0))):
            (x0, y0), (x1, y1) = along(way, m - 0.5), along(way, m + 0.5)
            q = math.dist((x0, y0), (x1, y1)) or 1.0
            for off in band:
                x, y = v.px((x0 + x1) / 2 + (y1 - y0) / q * off, (y0 + y1) / 2 - (x1 - x0) / q * off)
                if R < x < R + v.w and R < y < R + v.h:
                    d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=CYAN)
        if k % 2 == 0:
            heading = math.degrees(math.atan2(v.hx, v.hy))
            sundial(d, R + v.w + 45, shadow, SR.sun_height(shadow, day), heading, small)
        strips.append(img)
    files = []
    for i in range(0, len(strips), 2):
        two = strips[i:i + 2]
        img = Image.new("RGB", (max(s.width for s in two), sum(s.height for s in two)), (20, 20, 20))
        y = 0
        for s in two:
            img.paste(s, (0, y))
            y += s.height
        files.append(img)
    return files


def sundial(d, x0, shadow, sun, heading, font):
    """A board's shadow with its panel to either side of the mast, and a stop post's, at the photo's scale."""
    def put(points, cy, fill=None, width=2):
        q = [(x0 + 95 + p[0] * SCALE, cy - p[1] * SCALE) for p in points]
        if fill:
            d.polygon(q, fill=fill)
        else:
            d.line(q, fill=CYAN, width=width)
        return q
    y = 22
    for towards, words in ((1, "a board's shadow here,\npanel towards the track"), (-1, "or away from it")):
        mast, panel = board_shadow(shadow, sun, heading, towards)
        ys = [p[1] for p in mast + panel] + [towards * PANEL]
        cy = y + 34 + max(ys) * SCALE
        d.text((x0, y), words, fill=CYAN, font=font)
        xs = [p[0] for p in mast + panel]
        shift = -(min(xs) + max(xs)) / 2
        put([(p[0] + shift, p[1]) for p in panel], cy, fill=CYAN)
        (fx, fy), _ = put([(p[0] + shift, p[1]) for p in mast], cy, width=4)
        d.line((fx, fy, fx, fy - towards * PANEL * SCALE), fill=YELLOW, width=3)
        d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), outline=YELLOW, width=2)
        y = cy - min(ys) * SCALE + 14
    d.text((x0, y), f"(ring: its foot;\nyellow: the panel itself\nfrom above, a thin line)\nshadow {TOP / math.tan(math.radians(sun)):.1f} m long;\na lamp's is {8.5 / math.tan(math.radians(sun)):.0f} m", fill=CYAN, font=font)


def pictures(out=OUT, only=None, log=print):
    import lane_marks
    c, p = City(), SR.load(os.path.join(out, "plan.json"))
    photo = {k: lane_marks.Photo(v, fetch=False, log=log) for k, v in FLIGHTS.items()}
    sun = {k: SR.Shadows(SR.load(os.path.join(out, SR.SUN_FILE[v]))["poles"]) for k, v in FLIGHTS.items()}
    n = 0
    for k, (i, flight) in p["pictures"].items():
        if only and int(k) not in only or os.path.exists(os.path.join(out, "pictures", f"{k}.json")):
            continue
        way = c.way(i)
        mid = along(way, length(way) / 2)
        az = sun[flight].way(*mid)
        got = draw(photo[flight], way, c.placed[i]["band"], az, SR.FLOWN_BY[FLIGHTS[flight]], k, flight)
        if got is None:
            log(f"{k}: a tile is not here")
            continue
        lit = draw(photo[flight], way, c.placed[i]["band"], az, SR.FLOWN_BY[FLIGHTS[flight]], k, flight, lift=True) or []
        os.makedirs(os.path.join(out, "pictures"), exist_ok=True)
        for end, images in ((".jpg", got), (".lift.jpg", lit)):
            for j, img in enumerate(images, 1):
                with replacing(os.path.join(out, "pictures", f"{k}.{j}{end}"), "wb") as f:
                    img.save(f, format="JPEG", quality=92)
        SR.save(os.path.join(out, "pictures", f"{k}.json"), {"files": len(got), "lift": bool(lit), "rows": len(rows(way)), "shadow": az})
        n += 1
    log(f"{n} pictures drawn")


# ---------------------------------------------------------------------------------------------------------------------
# the records

def pair(q):
    return isinstance(q, list) and len(q) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in q)


def problems(r, n_rows):
    out = []
    if r.get("q") not in SR.QUALITY:
        out.append(f"q is one of {SR.QUALITY}")
    if r.get("q") != "clear" and not r.get("why"):
        out.append("say in `why` what hides the platform")
    if r.get("board") not in SEEN:
        out.append(f"board is one of {SEEN}")
    if r.get("board") == "none" and r.get("q") == "unreadable":
        out.append("an unreadable picture's board is ?")
    if not r.get("look"):
        out.append("say in `look` what the shadow looked like, or what you looked at and left out")
    marks = ([r.get("mark")] if r.get("board") == "seen" else []) + list(r.get("also") or [])
    if r.get("board") != "seen" and r.get("mark") is not None:
        out.append("mark only where a board is seen; a doubtful place goes in `also`")
    for m in marks:
        if not isinstance(m, dict) or m.get("row") not in tuple(LETTERS[:n_rows]) or not pair(m.get("foot")) or m.get("sure") not in SURE or m.get("panel") not in WAYS:
            out.append(f"a mark has row (a to {LETTERS[n_rows - 1]}), foot [u, v], sure {SURE} and panel {WAYS}")
        elif not (-0.5 <= m["foot"][0] <= ROW + 0.5 and abs(m["foot"][1]) <= (LEFT + RIGHT) / 2 + 0.5):
            out.append("the foot is not on the picture")
    return out


def check(path, out=OUT, log=print):
    doc = SR.load(path)
    want, bad = set(SR.load(os.path.join(out, "batches.json"))[doc["batch"]]), 0
    got = [r["n"] for r in doc["pictures"]]
    if set(got) != want or len(got) != len(want):
        bad += 1
        log(f"batch {doc['batch']}: missing {sorted(want - set(got))}, not asked {sorted(set(got) - want)}")
    for r in doc["pictures"]:
        for x in problems(r, SR.load(os.path.join(out, "pictures", f"{r['n']}.json"))["rows"]):
            bad += 1
            log(f"{r['n']}: {x}")
    log(f"{len(got)} records, {bad} things wrong")
    return bad


def answers(out=OUT):
    """{reader: {n: record}}."""
    got = defaultdict(dict)
    for p in sorted(glob.glob(os.path.join(out, "read", "*-*.json"))):
        doc = SR.load(p)
        for r in doc["pictures"]:
            got[doc["reader"]][r["n"]] = r
    return got


def spots(c, p, got):
    """{platform: {(reader, flight): (x, y)}} of every board read."""
    out = defaultdict(dict)
    for n, (i, flight) in p["pictures"].items():
        rs = rows(c.way(i))
        for reader, recs in got.items():
            m = (recs.get(int(n)) or {}).get("mark")
            if m:
                out[i][reader, flight] = rs[LETTERS.index(m["row"])][2].place(*m["foot"])
    return out


def compare(out=OUT, table=None, log=print):
    """The masts read of the known boards against the placement rule's. August counts where a board was read on it. `table`: a file of
    --boards: every board in it, by its `at`."""
    import tile_platforms
    c = City()
    boards_of = {i: r for i, r in SR.load(table).items() if r["stands"]} if table else None
    at = {i: {("", "august"): r["at"]} for i, r in boards_of.items()} if table else spots(c, SR.load(os.path.join(out, "plan.json")), answers(out))
    shelters = rd("city.placement.json")["shelters"]
    names = {s["id"]: f"{s['name']} {s['code']}" for s in c.stops}

    def heading(e, t, d):
        a, b = c.net.at(e, max(0.0, t - 3)), c.net.at(e, min(c.net.length[e], t + 3))
        k = d / (math.dist(a, b) or 1.0)
        return (b[0] - a[0]) * k, (b[1] - a[1]) * k
    off = []
    for i in boards_of or c.known:
        st = c.placed[i]
        try:
            (e, t), v, back = tile_platforms.board_place(st, c.net, heading, shelters)
        except (ValueError, KeyError) as err:
            log(f"{names[i]:28s}the rule has no place: {err}")
            continue
        (x, y), (hx, hy) = c.net.at(e, t), heading(e, t, st["dir"])
        rule = x - hy * v, y + hx * v
        if not at[i]:
            log(f"{names[i]:28s}not read; the rule {back} m behind the post, {-v:.1f} right of the track")
            continue
        got = [q for (_, f), q in at[i].items() if f == "august"] or list(at[i].values())
        x, y = (sum(q[k] for q in got) / len(got) for k in (0, 1))
        way = c.way(i)
        (b, a), post = to_platform(way, x, y), to_platform(way, *c.net.at(*st["post"][0]))
        off.append((abs(b - post[0] - back), math.dist((x, y), rule), a + v, b - post[0]))
        log(f"{names[i]:28s}read {b - post[0]:5.1f} m behind the post, {a:4.1f} right of the track; the rule {back} and {-v:.1f}; {off[-1][1]:.1f} m apart")
    if off:
        log(f"{len(off)} masts: along {np.median([q[0] for q in off]):.1f} m from the rule's in the middle, within 3 m at {sum(q[0] <= 3 for q in off)}; "
            f"{np.median([q[1] for q in off]):.1f} m apart in the middle, {max(q[1] for q in off):.1f} at most; {np.median([q[2] for q in off]):+.1f} m further from the track; "
            f"read {min(q[3] for q in off):.0f} to {max(q[3] for q in off):.0f} m behind the post, {np.median([q[3] for q in off]):.0f} in the middle")


LIVE = ("realtime", "yes", "digital", "interactive")     # OSM's departures_board that is a display
NEAR_OSM = 8.0           # m from a platform's track within which an OSM object without its ref:PID is that platform's
HUB = 150.0              # m from a platform to a metro's or a railway's stop
GTFS = os.path.join(ROOT, "raw", "PID_GTFS.zip")
DAY = "20261021"         # a Wednesday of the pinned timetable


def osm_word(t):
    """What an OSM object says of a live display: "yes", "no" or None."""
    a, b = t.get("departures_board"), t.get("passenger_information_display")
    return "yes" if b == "yes" or a in LIVE else "no" if a or b == "no" else None


def osm_words(ways):
    """{platform: {"yes", "no"}} by the pinned extract: by OSM's own ref:PID, else by place."""
    import osm_local
    import shapely
    from geo import Frame
    frame, ids = Frame(), sorted(ways)
    lines = [shapely.LineString(ways[i]) for i in ids]
    tree, out, how = shapely.STRtree(lines), defaultdict(set), Counter()
    tagged = lambda t: osm_word(t) is not None and (t.get("tram") == "yes" or t.get("railway") == "tram_stop" or "ref:PID" in t)  # noqa: E731
    for el in osm_local.nodes(tagged) + osm_local.ways(tagged):
        t, pts = el["tags"], el.get("geometry") or [el]
        xy = [frame.xy(q["lat"], q["lon"]) for q in pts]
        refs = [r for r in t.get("ref:PID", "").split(";") if r in ways]
        if not refs and t.get("tram") != "yes" and t.get("railway") != "tram_stop":
            continue
        if not refs:
            m = shapely.LineString(xy).interpolate(0.5, normalized=True) if len(xy) > 1 else shapely.Point(xy[0])
            j = int(tree.nearest(m))
            refs = [ids[j]] if m.distance(lines[j]) <= NEAR_OSM else []
            how["by place" if refs else "no platform near"] += 1
        else:
            how["by ref:PID"] += 1
        for r in refs:
            out[r].add(osm_word(t))
    return out, how


def timetable(day=DAY, path=GTFS):
    """({tram stop point: departures that day}, {"1" metro, "2" rail: [(lat, lon)] of their stop points})."""
    import csv
    import datetime
    import io
    import zipfile
    z = zipfile.ZipFile(path)
    table = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig", newline=""))  # noqa: E731
    week = datetime.datetime.strptime(day, "%Y%m%d").strftime("%A").lower()
    on = {r["service_id"] for r in table("calendar.txt") if r["start_date"] <= day <= r["end_date"] and r[week] == "1"}
    for r in table("calendar_dates.txt"):
        if r["date"] == day:
            (on.add if r["exception_type"] == "1" else on.discard)(r["service_id"])
    kind = {r["route_id"]: r["route_type"] for r in table("routes.txt")}
    trips = {r["trip_id"]: kind[r["route_id"]] for r in table("trips.txt") if r["service_id"] in on}
    calls = defaultdict(Counter)
    for r in csv.reader(io.TextIOWrapper(z.open("stop_times.txt"), "utf-8-sig", newline="")):
        k = trips.get(r[0])
        if k:
            calls[k][r[3]] += 1
    place = {r["stop_id"]: (float(r["stop_lat"]), float(r["stop_lon"])) for r in table("stops.txt") if r["stop_lat"]}
    return calls["0"], {k: [place[i] for i in calls[k] if i in place] for k in "12"}


def sources(out=OUT, table=None, log=print):
    """What OSM and the timetable would have said of the trial's platforms, and how many platforms each names. `table`: a file of --boards,
    whose `stands` is taken in place of the trial's readings."""
    import shapely
    from geo import Frame
    c, p = City(), SR.load(os.path.join(out, "plan.json"))
    ways = {s["id"]: c.way(s["id"]) for s in c.stops}
    ways = {i: w for i, w in ways.items() if w}
    said, how = osm_words(ways)
    calls, hubs = timetable()
    frame = Frame()
    trees = {k: shapely.STRtree([shapely.Point(frame.xy(*q)) for q in v]) for k, v in hubs.items()}
    near = lambda i, k: len(trees[k].query(shapely.LineString(ways[i]).centroid, predicate="dwithin", distance=HUB)) > 0  # noqa: E731
    read = set(spots(c, p, answers(out)))
    known, controls = set(c.known), {i for i, k in p["platforms"].items() if k != "known"}
    log(f"OSM's objects: {dict(how)}")
    rules = {"OSM says yes": {i for i, v in said.items() if "yes" in v}, "OSM says no": {i for i, v in said.items() if v == {"no"}},
             "a metro within 150 m": {i for i in ways if near(i, "1")}, "a railway within 150 m": {i for i in ways if near(i, "2")}}
    rules.update({f"{n} departures a day or more": {i for i in ways if calls[i] >= n} for n in (300, 400, 500, 600)})
    if table:
        t = SR.load(table)
        sets = {w: {i for i, r in t.items() if r["stands"] is v} for v, w in ((True, "with a board"), (False, "without"), (None, "not to be told"))}
        log(f"{'':32s}platforms" + "".join(f"  of {len(v)} {w}" for w, v in sets.items()))
        for k, v in rules.items():
            log(f"{k:32s}{len(v):9d}" + "".join(f"{len(v & q):{len(f'  of {len(q)} {w}')}d}" for w, q in sets.items()))
        return
    log(f"{'':32s}platforms  of {len(known)} known  of {len(read & controls)} controls read  of {len(controls - read)} controls not read")
    for k, v in rules.items():
        log(f"{k:32s}{len(v):9d}{len(v & known):12d}{len(v & read & controls):22d}{len(v & (controls - read)):26d}")


def score(out=OUT, log=print):
    c, p, got = City(), SR.load(os.path.join(out, "plan.json")), answers(out)
    readers = [r for r in READERS if r in got]
    seen = defaultdict(dict)        # platform: {(reader, flight): (word, (back, across), sure, record)}
    for n, (i, flight) in p["pictures"].items():
        way = c.way(i)
        rs = rows(way)
        for r in readers:
            rec = got[r].get(int(n))
            if rec is None:
                continue
            at = None
            if rec["board"] == "seen":
                m = rec["mark"]
                at = to_platform(way, *rs[LETTERS.index(m["row"])][2].place(*m["foot"]))
            seen[i][r, flight] = rec["board"], at, (rec.get("mark") or {}).get("sure"), rec
    name = {s["id"]: f"{s['name']} {s['code']}" for s in c.stops}
    table = defaultdict(Counter)
    lines = []
    for i, kind in p["platforms"].items():
        v = seen[i]
        yes = {k for k, x in v.items() if x[0] == "seen"}
        t = table[kind]
        t["platforms"] += 1
        for r in readers:
            t[f"seen by {r} on some flight"] += any(k[0] == r for k in yes)
        for f in FLIGHTS:
            t[f"seen on {f} by some reader"] += any(k[1] == f for k in yes)
            t[f"seen on {f} by every reader"] += all((r, f) in yes for r in readers)
        t["seen at all"] += bool(yes)
        spots = [v[k][1] for k in yes]
        firm = max((sum(math.dist(q, w) <= SAME for w in spots) for q in spots), default=0)
        for k in (2, 3, 4):
            t[f"one place in {k} or more of the four answers"] += firm >= k
        t["not to be told on either flight"] += all(x[0] == "?" for x in v.values())
        lines.append((kind, i, name[i], {f"{r}/{f}": (x[0], x[1], x[2]) for (r, f), x in sorted(v.items())}, firm))
    for kind, t in table.items():
        log(f"\n{kind}")
        for k, n in t.items():
            log(f"  {n:3d}  {k}")
    pairs = {"two readers, one flight": [((readers[0], f), (readers[1], f)) for f in FLIGHTS] if len(readers) > 1 else [],
             "one reader, two flights": [((r, "april"), (r, "august")) for r in readers]}
    for what, ks in pairs.items():
        n = Counter()
        for v in seen.values():
            for a, b in ks:
                if a in v and b in v:
                    n[tuple(sorted((v[a][0], v[b][0])))] += 1
                    if v[a][0] == v[b][0] == "seen":
                        n["same place" if math.dist(v[a][1], v[b][1]) <= SAME else "another place"] += 1
        log(f"\n{what}: " + ", ".join(f"{k if isinstance(k, str) else ' and '.join(k)} {m}" for k, m in n.most_common()))
    for x in sorted(lines, key=lambda x: (x[0], x[2])):
        log(f"{x[0]:9s}{x[1]:10s}{x[2]:32s}{x[4]}  " + "  ".join(f"{k} {w}{'' if at is None else f' {at[0]:.1f} back {at[1]:.1f} right {s}'}" for k, (w, at, s) in x[3].items()))


# ---------------------------------------------------------------------------------------------------------------------
# every platform's answer

def verdict(readings):
    """What a platform's readings come to: (word, the readings at its place). A reading: (flight, word, (x, y) or None).
    "board": two or more readings at one place; "one": a board read once, or at places that differ; "none": nobody read one and August's
    flight, the later one, was seen well enough by somebody; "?": else."""
    seen = [r for r in readings if r[1] == "seen"]
    best = max(([r for r in seen if math.dist(r[2], q[2]) <= SAME] for q in seen), key=lambda g: (len(g), g[0][0] == "august"), default=[])
    if len(best) > 1:
        return "board", best
    if seen:
        return "one", best
    return ("none" if any(r[:2] == ("august", "none") for r in readings) else "?"), []


def unsettled(readings):
    """Whether a second pair of eyes is worth it: the two readings differ, or name two places."""
    return len({r[1] for r in readings}) > 1 or verdict(readings)[0] == "one"


def readings(c, folders):
    """{platform: [(flight, word, (x, y) or None, sure, reader)]} of all the folders' plans."""
    out = defaultdict(list)
    for folder in folders:
        p, got = SR.load(os.path.join(folder, "plan.json")), answers(folder)
        for n, (i, flight) in p["pictures"].items():
            out[i] += []
            for reader, recs in got.items():
                rec = recs.get(int(n))
                if rec:
                    m = rec.get("mark")
                    at = rows(c.way(i))[LETTERS.index(m["row"])][2].place(*m["foot"]) if m else None
                    out[i].append((flight, rec["board"], at, (m or {}).get("sure"), reader))
    return out


def again(out, log=print):
    """Both pictures of every platform `unsettled` into further batches of the plan, from 201: for readers who have not seen them."""
    c, p, batches = City(), SR.load(os.path.join(out, "plan.json")), SR.load(os.path.join(out, "batches.json"))
    ids = {i for i, r in readings(c, [out]).items() if unsettled(r)}
    if any(int(b) > 200 for b in batches):
        sys.exit("the second pass is planned already")
    nth, two, rnd = Counter(), ([], []), random.Random(SEED + 2)
    for n, (i, _) in sorted(p["pictures"].items(), key=lambda q: rnd.random()):
        if i in ids:
            two[nth[i]].append(int(n))
            nth[i] += 1
    new = [half[k:k + BATCH] for half in two for k in range(0, len(half), BATCH)]
    batches.update({str(201 + k): ns for k, ns in enumerate(new)})
    SR.save(os.path.join(out, "batches.json"), batches)
    log(f"{len(ids)} platforms again, {len(new)} batches from 201")


def boards(folders, path, look=None, log=print):
    """Every platform's answer over the folders' plans, as a table: {id: {name, board, ...}}. `at` is the mast in m of the city's frame: the
    middle of August's readings where there are some, else of April's; `back` and `right` are from the platform's front end and the track.
    `look`: a file of a later, not blind look at the doubtful ones, {"platforms": {id: {"word": "yes", "no" or "doubt", "why"}}}: it settles
    `stands` (True, False, None for not known), and never changes what was read."""
    c, table, counts, looks = City(), {}, Counter(), SR.load(look)["platforms"] if look else {}
    names = {s["id"]: f"{s['name']} {s['code']}" for s in c.stops}
    for i, rs in sorted(readings(c, folders).items(), key=lambda q: names[q[0]]):
        word, best = verdict([r[:3] for r in rs])
        rec = {"name": names[i], "board": word, "known": i in c.known, "read": [f"{r[4]} {r[0]}: {r[1]}{' ' + r[3] if r[3] else ''}" for r in rs]}
        counts[word, i in c.known] += 1
        if best:
            use = [r[2] for r in best if r[0] == "august"] or [r[2] for r in best]
            x, y = (sum(q[k] for q in use) / len(use) for k in (0, 1))
            back, right = to_platform(c.way(i), x, y)
            rec.update(at=[round(x, 2), round(y, 2)], back=back, right=right, readings=len(best), flights=sorted({r[0] for r in best}),
                       spread=round(max(math.dist(p[2], q[2]) for p in best for q in best), 2))
        rec["stands"] = {"board": True, "none": False}.get(word)
        if i in looks:
            rec["look"] = looks[i]
            rec["stands"] = {"yes": True, "no": False}.get(looks[i]["word"])
        counts["stands", rec["stands"], i in c.known] += 1
        table[i] = rec
    SR.save(path, table)
    for word in ("board", "one", "none", "?"):
        log(f"{word:6s}{counts[word, True] + counts[word, False]:4d} platforms, {counts[word, True]} of them among the {len(c.known)} known")
    for v, what in ((True, "a board"), (False, "none"), (None, "not to be told")):
        log(f"after the look, {what}: {counts['stands', v, True] + counts['stands', v, False]}, {counts['stands', v, True]} of them known")
    log(f"{len(table)} platforms in {os.path.relpath(path, ROOT)}")


def propose(table, path, log=print):
    """What data/truth.json's pidBoards would be with the boards read (#1572): the known ones with their source kept and the mast's place where
    it was read, and the others found. A file to look at: this tool never writes data/."""
    known, absent, t = rd("truth.json")["pidBoards"], rd("truth.json").get("pidBoardsAbsent", {}), SR.load(table)
    days = {"april": "7-8 April", "august": "12-13 August"}
    out = {i: dict(v) for i, v in known.items()}
    for i, r in t.items():
        if r["stands"] and i not in absent and "at" not in known.get(i, {}):   # (one placed already stays as it is)
            read = (f"read on IPR Praha's orthophoto{'s' if len(r['flights']) > 1 else ''} of {' and '.join(days[f] for f in r['flights'])} 2026 "
                    f"by {r['readings']} reading{'s' if r['readings'] > 1 else ''}{', confirmed by a later look' if 'look' in r else ''} (#1572)")
            out[i] = {**known.get(i, {}), "at": r["at"], "source": f"{known[i]['source']}; its place {read}" if i in known else f"{r['name']}, {read}"}
    SR.save(path, out)
    log(f"{len(out)} boards, {sum('at' in v for v in out.values())} with a place, {len(set(out) - set(known))} new; "
        f"known without a place: {', '.join(t[i]['name'] if i in t else i for i in known if 'at' not in out[i])}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for k in ("plan", "tiles", "pictures", "score", "compare", "sources"):
        ap.add_argument(f"--{k}", action="store_true")
    ap.add_argument("--rest", metavar="FOLDER", help="with --plan: every platform that folder's plan has not")
    ap.add_argument("--fetch", type=int, metavar="MOST", help="ask the provider for the tiles --tiles names, if they are MOST or fewer (the maintainer's word first)")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--only", help="picture numbers, comma separated")
    ap.add_argument("--again", action="store_true", help="plan a second pass over the platforms whose two readings differ")
    ap.add_argument("--boards", metavar="FILE", help="every platform's answer over --out and the folders of --with, as a table")
    ap.add_argument("--table", metavar="FILE", help="with --sources and --compare: --boards' table, for every platform in place of the trial's")
    ap.add_argument("--propose", metavar="FILE", help="what pidBoards would be with --table's boards: a file to look at")
    ap.add_argument("--look", metavar="FILE", help="with --boards: a later look at the doubtful places")
    ap.add_argument("--with", dest="others", nargs="*", default=[], metavar="FOLDER")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    if a.plan:
        plan(a.out, a.rest)
    if a.fetch:
        c = City()
        fetch({i: w for i, w in ((s["id"], c.way(s["id"])) for s in c.stops) if w}, a.fetch)
    if a.tiles:
        c = City()
        ways = {s["id"]: c.way(s["id"]) for s in c.stops}
        print(f"{len(ways)} platforms, {sum(w is None for w in ways.values())} without their ends in the data")
        for name, (need, no, bad) in lacking({i: w for i, w in ways.items() if w}).items():
            print(f"{name}: {len(need)} tiles, {len(no)} not here, {len(bad)} platforms touch one; {pinned(name, need)} pinned")
    if a.pictures:
        pictures(a.out, {int(n) for n in a.only.split(",")} if a.only else None)
    if a.check:
        sys.exit(1 if check(a.check, a.out) else 0)
    if a.score:
        score(a.out)
    if a.compare:
        compare(a.out, a.table)
    if a.propose:
        propose(a.table, a.propose)
    if a.sources:
        sources(a.out, a.table)
    if a.again:
        again(a.out)
    if a.boards:
        boards([a.out, *a.others], a.boards, a.look)


if __name__ == "__main__":
    main()
