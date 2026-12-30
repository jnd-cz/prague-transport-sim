# SPDX-License-Identifier: AGPL-3.0-or-later
"""The streets read whole from the orthophoto, picture after picture (#556): the strips from kerb to kerb, every painted
line with its type, the arrows, words and symbols, stop lines, zebras with their width, and what the surface is.

    python -P -E tools/street_reading.py --plan                  # the tram routes' streets cut into pictures: plan.json
    python -P -E tools/street_reading.py --add more.json         # further stretches put behind the plan's pictures, as `added` cuts them
    python -P -E tools/street_reading.py --pictures 1-200        # NNNN.jpg of them (--fetch asks IPR for a missing tile)
    python -P -E tools/street_reading.py --check read/A-01.json  # is a reader's file well formed; what is wrong, by picture
    python -P -E tools/street_reading.py --agree A B             # two readers' files against each other
    python -P -E tools/street_reading.py --score A               # the build's division against a reader's strips
    python -P -E tools/street_reading.py --score J --of A        # and one reader's strips against another's, by the same rule
    python -P -E tools/street_reading.py --gather                # raw/street-reading/readings.json.gz, in the city's frame
    python -P -E tools/street_reading.py --draw 120 --seed 1223  # a judge's pictures: any of the plan but the temporary ones
    python -P -E tools/street_reading.py --pack                  # the readers' files, the plan and the draw: raw/street-reading/readers.json.gz
    python -P -E tools/street_reading.py --unpack                # and back into --out, for --score, --agree and --gather

tools/lane_reading.py measured on 49 stations how far such a reading can be trusted; this one covers the streets.

**A picture** is a stretch of up to CORE m of a street, straightened along the road's laid line, MARGIN m of its
neighbours at either end, HALF m either way across. The rulers are in m: across from the road's line, right positive; up
the picture from the stretch's start (0) to its end. A dot each 5 m helps the eye. The two cyan ticks at the sides are
the heights the strips are read at. NNNN.lift.jpg has its dark parts lifted, where a fifth of the picture is dark.

**The plan** (`planned`): the road edges a timetable route's track runs in or beside (lane_reading.network) joined into
chains straight on through their junctions, the longest first; a stretch nine tenths of which lies in pictures already
planned (a street OSM draws as two ways) is left out. A picture keeps its own frame (`line`, a point each STEP m), so
that a reading finds its place in the city without the road graph it was planned on. The streets' ends at the tram junctions
and the other stretches no picture showed came later (`added`): they follow with numbers of their own, the first ones stay.

**A reading** (reports/street-reading/read/<reader>-<batch>.json): how is in docs/research/street-reading.md. Its
vocabulary is LINES, MARKS and SURFACES here; `problems` holds a file to it.

**The file** (raw/street-reading/readings.json.gz) is the build's alone (tools/carriageway.py `Read`): no page loads it. Each
picture's readings settled into one (`settled`), with its frame and the photo's flight.
"""
import argparse
import glob
import gzip
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lane_reading  # noqa: E402
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "reports", "street-reading")
RAW = os.path.join(ROOT, "raw", "street-reading", "readings.json.gz")
READERS = os.path.join(ROOT, "raw", "street-reading", "readers.json.gz")
CORE, MARGIN = 50.0, 5.0    # m of street a picture answers for, and shows beyond it at either end
HALF = 18.0                 # m across, either way
SCALE = 20                  # px a metre
STEP = 2.0                  # m between the frame's points
TURN_ON = 40.0              # degrees: an edge this straight on past a node goes on the chain
SAME_WAY = 20.0            # degrees: two streets nearer than this run along each other
BESIDE = 13.0               # m across from a planned picture's line: read there
CUT_MIN = 2.2               # m: a strip cut by the picture's side is compared from this
SAME_ROW = 3.0              # m: two readers' rows this near are one
SHORT = 8.0                 # m: a chain shorter than this has no picture
RULER = 40
MOST_LANES = 8             # driven in one row, all ways: more is a slip (the widest read has 8)
YELLOW, CYAN = (255, 225, 0), (0, 230, 240)
DARK, DARK_SHARE = 60, 0.2

STRIPS = (*lane_reading.READ_KINDS, "platform")
BASIS = (*lane_reading.BASIS, "cut")    # (cut: the strip goes on past the picture)
LINES = ("solid", "dashed", "dense", "double", "solid+dashed", "wide", "wide dashed", "cycle dashed", "kerb line", "bay", "other")
COLOURS = ("white", "yellow", "orange", "blue", "red")
MARKS = {
    "arrow": ("left", "through", "right", "left+through", "through+right", "left+right", "all", "merge left", "merge right", "u-turn"),
    "word": None, "number": None, "symbol": None,     # (any text: BUS, TAXI, ŠKOLA; 30; "disabled", "pedestrian")
    "bike": ("strip", "lane", "box", "crossing"),     # (in its own strip, in a car lane, in a box before a stop line)
    "stop line": ("", "dashed", "tram"), "give way": ("",),   # (teeth or a dashed line across)
    "zebra": ("", "yellow", "worn", "signals only"),  # (signals only: two dashed lines, no bars)
    "bike crossing": ("",), "hatching": ("",), "box": ("",),      # (a yellow box of crossed lines: keep clear)
    "stop box": ("bus", "tram"), "zigzag": ("white", "yellow"), "rumble": ("",),    # (rumble: bars across that slow down)
    "raised": ("table", "cushion", "bump", "blocks"), "tactile": ("",), "island": ("",), "colour": COLOURS, "other": None,
}
DRIVEN = ("drive", "rails", "bus")
SURFACES = ("asphalt", "setts", "slabs", "concrete", "panels", "grass", "ballast", "unknown")


# ---------------------------------------------------------------------------------------------------------------------
# the plan

def turned(p):
    return np.asarray(p)[::-1]


def bend(a, b):
    """Degrees between the end of line a and the start of line b."""
    def way(q):
        n = min(len(q) - 1, 3)
        return q[n] - q[0]
    u, v = -way(turned(a)), way(np.asarray(b))
    lu, lv = math.hypot(*u), math.hypot(*v)
    return 180.0 if not lu or not lv else math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v) / lu / lv))))


def chains(edges):
    """[(edge ids, points)]: edges {id: (a, b, points)} joined straight on through their nodes, each edge once, the
    longest edge's chain first."""
    at = defaultdict(list)
    for e, (a, b, _) in edges.items():
        at[a].append(e)
        at[b].append(e)
    left = set(edges)

    def length(e):
        d = np.diff(np.asarray(edges[e][2]), axis=0)
        return float(np.hypot(d[:, 0], d[:, 1]).sum())
    out = []
    for e in sorted(edges, key=lambda e: (-length(e), e)):
        if e not in left:
            continue
        left.discard(e)
        a, b, p = edges[e]
        ids, p = [e], np.asarray(p, float)
        for _ in range(2):     # (on past its end; then, turned round, past its start)
            while True:
                best = None
                for o in at[b]:
                    if o not in left:
                        continue
                    line = np.asarray(edges[o][2], float)
                    for far, q in [(edges[o][1], line)] * (edges[o][0] == b) + [(edges[o][0], turned(line))] * (edges[o][1] == b):
                        k = bend(p, q)
                        if k <= TURN_ON and (best is None or (k, o) < best[:2]):
                            best = (k, o, far, q)
                if best is None:
                    break
                _, o, b, q = best
                left.discard(o)
                ids.append(o)
                p = np.concatenate([p, q[1:] if np.hypot(*(q[0] - p[-1])) < 0.5 else q])
            ids, p, a, b = ids[::-1], turned(p), b, a
        out.append((ids, p))
    return out


def evenly(p, step=STEP):
    """The line's points every `step` m or a little less, its corners rounded over 6 m; (points, its length)."""
    d = np.hypot(*np.diff(p, axis=0).T)
    p = p[np.concatenate([[True], d > 1e-6])]
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    n = max(2, int(math.ceil(cum[-1] / step)) + 1)
    s = np.linspace(0, cum[-1], n)
    q = np.stack([np.interp(s, cum, p[:, 0]), np.interp(s, cum, p[:, 1])], axis=1)
    pad = np.concatenate([2 * q[:1] - q[1:4][::-1], q, 2 * q[-1:] - q[-4:-1][::-1]]) if n >= 4 else None
    if pad is not None and len(pad) == n + 6:
        w = np.array([1, 2, 3, 4, 3, 2, 1]) / 16.0
        q = np.stack([np.convolve(pad[:, k], w, "valid") for k in (0, 1)], axis=1)
    return q, float(cum[-1])


def frame(line, y, x):
    """The city's points at `y` m along a picture's line (outside it: straight on) and `x` m to its right. Arrays."""
    p = np.asarray(line, float)
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    y, x = np.asarray(y, float), np.asarray(x, float)
    t = np.gradient(p, cum, axis=0)
    t /= np.hypot(t[:, 0], t[:, 1])[:, None]
    c = np.clip(y, 0, cum[-1])
    px, py = np.interp(c, cum, p[:, 0]), np.interp(c, cum, p[:, 1])
    tx, ty = np.interp(c, cum, t[:, 0]), np.interp(c, cum, t[:, 1])
    n = np.hypot(tx, ty)
    tx, ty, over = tx / n, ty / n, y - c
    return px + tx * over + ty * x, py + ty * over - tx * x


def inside(line, pts, half=BESIDE):
    """Which points lie beside a picture's line (within its ends, `half` m across)."""
    p = np.asarray(line, float)
    a, d = p[:-1], np.diff(p, axis=0)
    ln = (d ** 2).sum(axis=1)
    v = np.asarray(pts, float)[:, None] - a[None]
    t = (v * d[None]).sum(axis=2) / ln
    near = np.hypot(*(v - np.clip(t, 0, 1)[..., None] * d[None]).transpose(2, 0, 1))
    k = near.argmin(axis=1)
    r = np.arange(len(k))
    end = ((k == 0) & (t[r, k] < -1e-6)) | ((k == len(d) - 1) & (t[r, k] > 1 + 1e-6))
    return (near[r, k] <= half) & ~end


def planned(edges):
    """The pictures of the edges: [{"n", "edges", "length", "line": [[x, y], ...]}]."""
    out, boxes = [], []
    for ids, p in chains(edges):
        q, length = evenly(np.asarray(p, float))
        if length < SHORT:
            continue
        k = int(math.ceil(length / CORE))
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        for i in range(k):
            s = np.linspace(cum[-1] * i / k, cum[-1] * (i + 1) / k, max(2, int(math.ceil(cum[-1] / k / STEP)) + 1))
            line = np.stack([np.interp(s, cum, q[:, 0]), np.interp(s, cum, q[:, 1])], axis=1)
            seen = np.zeros(len(line), bool)
            lo, hi = line.min(axis=0) - BESIDE, line.max(axis=0) + BESIDE
            for j, (a, b) in enumerate(boxes):
                if (a <= hi).all() and (b >= lo).all():
                    seen |= inside(out[j]["line"], line)
            if seen.mean() >= 0.9:
                continue
            boxes.append((line.min(axis=0), line.max(axis=0)))
            out.append({"n": len(out) + 1, "edges": ids if k == 1 else None, "length": round(float(s[-1] - s[0]), 2),
                        "line": np.round(line, 2).tolist()})
    return out


def plan(log=print):
    net = lane_reading.Network()
    used = {s["e"] for s in lane_reading.network(net)}
    E = net.E
    doc = {"flight": "leafoff", "roads": net.R["build"], "pictures": planned({e: (E["a"][e], E["b"][e], np.asarray(net.P[e])) for e in used})}
    for p in doc["pictures"]:
        p.pop("edges")
        m = len(p["line"]) // 2
        x, y = p["line"][m]
        p["id"] = f"{round(x)},{round(y)}"
    log(f"{len(doc['pictures'])} pictures, {sum(p['length'] for p in doc['pictures']) / 1000:.1f} km of street, of {len(used)} road edges")
    return doc


def stretch(edges, at, e, a, b):
    """The line of edge e from `a` m along it to `b` m, against its own way where b < a; past its end on along the edge that
    goes straight on (TURN_ON), as far as there is one. at: {node: its edges}."""
    na, nb, p = edges[e]
    p = np.asarray(p, float)
    if b < a:
        whole = float(np.hypot(*np.diff(p, axis=0).T).sum())
        p, nb, a, b = turned(p), na, whole - a, whole - b
    used = {e}
    while True:
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        if cum[-1] >= b:
            break
        on = []
        for o in at[nb]:
            if o not in used:
                u, v, q = edges[o]
                on += [(bend(p, r), o, far, r) for far, r in [(v, np.asarray(q, float))] * (u == nb) + [(u, turned(q))] * (v == nb)]
        best = min(on, key=lambda x: x[:2], default=None)
        if best is None or best[0] > TURN_ON:
            break
        _, o, nb, q = best
        used.add(o)
        p = np.concatenate([p, q[1:]])
    b = min(b, cum[-1])
    keep = (cum > a) & (cum < b)
    ends = [[np.interp(s, cum, p[:, k]) for k in (0, 1)] for s in (a, b)]
    return np.concatenate([ends[:1], p[keep], ends[1:]])


def along(line, pts):
    """Which of the points of a line run the way the picture's line `line` does there, or against it (within SAME_WAY degrees):
    a picture of the street they cross shows them, but was not read for them."""
    def way(p):
        t = np.gradient(np.asarray(p, float), axis=0)
        return t / np.hypot(t[:, 0], t[:, 1])[:, None]
    p = np.asarray(line, float)
    near = np.hypot(*(np.asarray(pts, float)[:, None] - p[None]).transpose(2, 0, 1)).argmin(axis=1)
    return np.abs((way(pts) * way(p)[near]).sum(axis=1)) >= math.cos(math.radians(SAME_WAY))


def added(doc, edges, wanted, log=print):
    """The plan with a picture for each stretch of `wanted` ([edge, from m, to m], `stretch`; at most CORE m), numbered on from its
    last. Of a stretch only the longest part no picture along it shows is taken; nothing where that is under SHORT m."""
    at, n = defaultdict(list), Counter()
    for e, (a, b, _) in edges.items():
        at[a].append(e)
        at[b].append(e)
    pics = list(doc["pictures"])
    boxes = [(np.min(p["line"], axis=0), np.max(p["line"], axis=0)) for p in pics]
    for e, a, b in wanted:
        line, length = evenly(stretch(edges, at, e, a, b))
        lo, hi = line.min(axis=0) - BESIDE, line.max(axis=0) + BESIDE
        seen = np.zeros(len(line), bool)
        for p, (u, v) in zip(pics, boxes):
            if (u <= hi).all() and (v >= lo).all():
                seen |= inside(p["line"], line) & along(p["line"], line)
        runs = np.flatnonzero(np.diff(np.concatenate([[1], seen.astype(int), [1]])))
        i, j = max(zip(runs[::2], runs[1::2]), key=lambda r: r[1] - r[0], default=(0, 0))
        line = line[i:j]
        length = float(np.hypot(*np.diff(line, axis=0).T).sum()) if j - i > 1 else 0.0
        if length < SHORT or length > CORE + STEP:
            n["shown already, or too short"] += 1
            continue
        x, y = line[len(line) // 2]
        pics.append({"n": pics[-1]["n"] + 1, "length": round(length, 2), "line": np.round(line, 2).tolist(), "id": f"{round(x)},{round(y)}", "added": e})
        boxes.append((line.min(axis=0), line.max(axis=0)))
        n["pictures added"] += 1
    log(", ".join(f"{v} {k}" for k, v in n.items()))
    return {**doc, "pictures": pics}


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

def draw(photo, pic):
    """(the picture, its lifted copy or None) as PIL images; None where a tile is missing."""
    from PIL import Image, ImageDraw
    length = pic["length"]
    w, h = int(2 * HALF * SCALE), int(round((length + 2 * MARGIN) * SCALE))
    c, r = np.meshgrid((np.arange(w) + 0.5) / SCALE - HALF, length + MARGIN - (np.arange(h) + 0.5) / SCALE)
    got = photo.at(*frame(pic["line"], r, c))
    if got is None:
        return None
    a = np.clip(got, 0, 255).astype(np.uint8)
    out = []
    for img in (a, lane_reading.lifted(a) if (a.mean(axis=2) < DARK).mean() > DARK_SHARE else None):
        if img is None:
            out.append(None)
            continue
        im = Image.new("RGB", (w + 2 * RULER, h + 2 * RULER), (20, 20, 20))
        im.paste(Image.fromarray(img), (RULER, RULER))
        d = ImageDraw.Draw(im)
        f = lane_reading.font(14)
        X, Y = lambda m: RULER + (m + HALF) * SCALE, lambda m: RULER + (length + MARGIN - m) * SCALE   # noqa: E731
        d.text((3, 3), f"{pic['n']}", fill=YELLOW, font=f)
        for m in range(-int(HALF), int(HALF) + 1):
            k = 12 if m % 2 == 0 else 6
            for y0, y1 in ((RULER - k, RULER), (RULER + h, RULER + h + k)):
                d.line((X(m), y0, X(m), y1), fill=YELLOW, width=2)
            if m % 2 == 0:
                d.text((X(m), RULER - 28), str(m), fill=YELLOW, font=f, anchor="ma")
                d.text((X(m), RULER + h + 13), str(m), fill=YELLOW, font=f, anchor="ma")
        for m in range(0, int(length) + 1):
            k = 12 if m % 5 == 0 else 6
            for x0, x1 in ((RULER - k, RULER), (RULER + w, RULER + w + k)):
                d.line((x0, Y(m), x1, Y(m)), fill=YELLOW, width=2)
            if m % 5 == 0:
                d.text((RULER - 14, Y(m)), str(m), fill=YELLOW, font=f, anchor="rm")
                d.text((RULER + w + 14, Y(m)), str(m), fill=YELLOW, font=f, anchor="lm")
                for x in range(-15, 16, 5):
                    d.rectangle((X(x) - 1, Y(m) - 1, X(x) + 1, Y(m) + 1), fill=YELLOW)
        for m in (0.0, length):
            for x0, x1 in ((RULER, RULER + 16), (RULER + w - 16, RULER + w)):
                d.line((x0, Y(m), x1, Y(m)), fill=YELLOW, width=3)
        for m in rows_of(pic):
            for x0, x1 in ((RULER, RULER + 26), (RULER + w - 26, RULER + w)):
                d.line((x0, Y(m), x1, Y(m)), fill=CYAN, width=3)
        out.append(im)
    return out


def rows_of(pic):
    """The heights the strips are read at: a quarter and three quarters of the stretch; a short one's middle."""
    return [round(pic["length"] / 2, 1)] if pic["length"] < 20 else [round(pic["length"] / 4, 1), round(pic["length"] * 3 / 4, 1)]


def pictures(doc, only, fetch=False, out=OUT, log=print):
    import lane_marks
    photo = lane_marks.Photo(flight=doc["flight"], fetch=fetch, log=log)
    os.makedirs(out, exist_ok=True)
    done, missing = 0, []
    for p in doc["pictures"]:
        if p["n"] not in only:
            continue
        got = draw(photo, p)
        if got is None:
            missing.append(p["n"])
            continue
        for name, im in (("", got[0]), (".lift", got[1])):
            if im is not None:
                im.save(os.path.join(out, f"{p['n']:04d}{name}.jpg"), quality=90)
        done += 1
    log(f"{done} pictures in {out}; tiles fetched {photo.asked}" + (f"; a tile missing at {missing} (--fetch)" if missing else ""))
    return missing


# ---------------------------------------------------------------------------------------------------------------------
# the readings

def number(*v):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v)


def problems(r, length=None):
    """What is wrong with one picture's reading, as sentences; [] when it is well formed."""
    out = []
    if r.get("quality") not in lane_reading.QUALITY:
        out.append(f"quality {r.get('quality')!r}")
    if not r.get("rows") and r.get("quality") != "unreadable":
        out.append("no rows")
    for row in r.get("rows", ()):
        if len(row) != 2 or not number(row[0]):
            out.append(f"a row is [y, strips]: {str(row)[:60]}")
            continue
        if length and not -MARGIN <= row[0] <= length + MARGIN:
            out.append(f"row {row[0]} is outside the picture")
        if any(o is not row and len(o) == 2 and number(o[0]) and abs(o[0] - row[0]) < 1 for o in r["rows"]):
            out.append(f"row {row[0]} is there twice")
        if sum(len(s) == 6 and s[0] in DRIVEN for s in row[1]) > MOST_LANES:
            out.append(f"row {row[0]}: over {MOST_LANES} lanes")
        if any(len(s) == 6 and number(s[2], s[3]) and not -HALF - 0.5 <= s[2] < s[3] <= HALF + 0.5 for s in row[1]):
            out.append(f"row {row[0]}: a strip past the picture's side")
        last = None
        for s in row[1]:
            if len(s) != 6 or s[0] not in STRIPS or s[1] not in (-1, 0, 1) or not number(s[2], s[3]) or s[2] >= s[3] \
                    or s[4] not in BASIS or s[5] not in SURFACES:
                out.append(f"row {row[0]}: strip {s}")
            elif last is not None and s[2] < last - 0.11:
                out.append(f"row {row[0]}: strip {s} begins left of {last}")
            last = s[3] if len(s) == 6 and number(s[2], s[3]) else last
    for ln in r.get("lines", ()):
        if len(ln) != 7 or ln[0] not in LINES or ln[1] not in COLOURS or not number(*ln[2:6]) or ln[2] >= ln[4] or ln[6] not in (0, 1):
            out.append(f"line {ln}")
        elif length and not (-MARGIN - 0.5 <= ln[2] and ln[4] <= length + MARGIN + 0.5):
            out.append(f"line {ln} is outside the picture")
    for m in r.get("marks", ()):
        ok = len(m) in (8, 9) and m[0] in MARKS and isinstance(m[1], str) and number(*m[2:6]) and m[2] < m[3] and m[4] < m[5] \
            and m[6] in (-1, 0, 1) and m[7] in (0, 1) and (len(m) == 8 or number(m[8]))
        if not ok:
            out.append(f"mark {m}")
        elif MARKS[m[0]] is not None and m[1] not in MARKS[m[0]]:
            out.append(f"mark {m}: {m[0]} is one of {MARKS[m[0]]}")
        elif length and not -MARGIN <= (m[2] + m[3]) / 2 <= length + MARGIN:
            out.append(f"mark {m} is outside the picture")
    return out


def reader(name, out=OUT):
    """{picture: reading} of a reader's files. Two different readings of one picture by one reader: refused, the later would
    stand for no reason."""
    got = {}
    for p in sorted(glob.glob(os.path.join(out, "read", f"{name}-*.json"))):
        with open(p, encoding="utf-8") as f:
            for r in json.load(f)["read"]:
                if got.setdefault(r["n"], r) != r:
                    raise SystemExit(f"street_reading: reader {name} has two readings of picture {r['n']}, one in {os.path.basename(p)}")
    return got


def met(a, b, near=1.0):
    """Two marks are the same: of one type, their middles within `near` m or half their size."""
    if a[0] != b[0]:
        return False
    return all(abs((a[i] + a[i + 1]) - (b[i] + b[i + 1])) / 2 <= max(near, 0.5 * min(a[i + 1] - a[i], b[i + 1] - b[i])) for i in (2, 4))


def paired(one, two):
    """The marks both have, [(a, b)], and what either has alone."""
    left, pairs, alone = list(two), [], []
    for a in one:
        b = next((b for b in left if met(a, b)), None)
        if b is None:
            alone.append(a)
        else:
            left.remove(b)
            pairs.append((a, b))
    return pairs, alone, left


def agree(one, two, log=print):
    """Two readers over the pictures both read: the strips at the rows by lane_reading's comparison, the marks by type."""
    both = sorted(set(one) & set(two))
    log(f"{len(both)} pictures read by both; quality the same at {sum(one[n]['quality'] == two[n]['quality'] for n in both)}")
    rows = [[{"n": (n, y), "quality": r[n]["quality"], "strips": judged(strips)}
             for n in both for y, strips in r[n].get("rows", ())] for r in (one, two)]
    log("strips: " + ", ".join(f"{k} {v}" for k, v in lane_reading.agreement(*rows).items()))
    n, wide, zeb = defaultdict(Counter), [], []
    for p in both:
        if "unreadable" in (one[p]["quality"], two[p]["quality"]):
            continue
        length = max((r[0] for r in one[p]["rows"]), default=0)
        a, b = ([m for m in r[p].get("marks", ()) if m[7]] for r in (one, two))
        pairs, x, y = paired(a, b)
        for q, r in pairs:
            n[q[0]]["both"] += 1
            n[q[0]]["same value"] += q[1] == r[1]
            if q[0] == "zebra":
                zeb.append(abs((q[3] - q[2]) - (r[3] - r[2])))
        # (what one is sure of and the other has as unsure is no contradiction)
        for ms, other in ((x, two[p]), (y, one[p])):
            for q in ms:
                n[q[0]]["one, the other unsure" if any(met(q, o) for o in other.get("marks", ()) if not o[7]) else "one alone"] += 1
        wide.append(length)
    for k in MARKS:
        if n[k]:
            log(f"  {k}: " + ", ".join(f"{a} {b}" for a, b in n[k].items()))
    if zeb:
        log(f"  zebra width: median difference {np.median(zeb):.2f} m, within 0.5 m {sum(z <= 0.5 for z in zeb)} of {len(zeb)}")
    return n


def judged(strips):
    """A row's strips as lane_reading compares them: no platforms, an edge at the picture's side held to nothing."""
    return [[*s[:4], "guess" if s[4] == "cut" else s[4]] for s in strips if s[0] in lane_reading.READ_KINDS]


def whole(strips):
    """Without the narrow rest of a strip that goes on past the picture's side: its lane is not the picture's to tell."""
    return [s for s in strips if s[3] - s[2] >= CUT_MIN or (s[2] > -HALF + 0.05 and s[3] < HALF - 0.05)]


def station(net, x, y, tx, ty, near=8.0):
    """(edge, station, the station's offset from the point, 1 where its edge runs with (tx, ty), else -1) of the division
    nearest the point, along the street; None where none is within `near` m across and a station's length along."""
    best = None
    for i in net.tree.query(net.sh.Point(x, y).buffer(near), predicate="intersects").tolist():
        e = net.ids[i]
        net.at(e, 0)
        X, Y, nx, ny, _ = net.frames[e]
        q = int(np.argmin(np.hypot(X - x, Y - y)))
        cos = -ny[q] * tx + nx[q] * ty      # (the edge's direction: the normal to its right, turned left)
        off = (X[q] - x) * ty - (Y[q] - y) * tx
        along = (X[q] - x) * tx + (Y[q] - y) * ty
        if abs(cos) >= lane_reading.PARALLEL and abs(along) <= 6 and (best is None or abs(off) < abs(best[2])):
            best = (e, q, float(off), 1 if cos > 0 else -1)
    return best


def against(net, doc, read):
    """[(picture, y, the station, the faults of the build's division there)] for each row of the readings."""
    out = []
    for p in doc["pictures"]:
        r = read.get(p["n"])
        if not r or r["quality"] == "unreadable":
            continue
        for y, strips in r["rows"]:
            if not 0 <= y <= p["length"]:
                continue
            (x0, x1), (y0, y1) = frame(p["line"], [y - 1, y + 1], [0, 0])
            d = math.hypot(x1 - x0, y1 - y0)
            at = station(net, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / d, (y1 - y0) / d)
            mine = whole(judged(strips))
            if at is None or not mine:
                continue
            e, q, off, sign = at
            build = lane_reading.turned(net.profile(e, q, 2 * HALF), off, sign)
            out.append((p["n"], y, at, lane_reading.compare(mine, build), mine, build))
    return out


def between_readers(doc, one, two):
    """`against`, but with a second reader's strips in the build's place: how right a reader is by the rule the build is held to."""
    out = []
    for p in doc["pictures"]:
        a, b = one.get(p["n"]), two.get(p["n"])
        if not a or not b or "unreadable" in (a["quality"], b["quality"]):
            continue
        for y, strips in a["rows"]:
            other, mine = next((s for z, s in b["rows"] if abs(z - y) < SAME_ROW), None), whole(judged(strips))
            if other is not None and mine:
                other = whole(judged(other))
                out.append((p["n"], y, None, lane_reading.compare(mine, other), mine, other))
    return out


def score(rows, log=print):
    """The build's division (or a reader) against the readings, `against`: how many rows `lane_reading.compare` finds no fault in, and each
    fault's count. That is not every respect: a cycle strip's side and way, the tram's space and the shoulders are not compared."""
    n = Counter(f for r in rows for f in lane_reading.faults_of(r[3]))
    right = sum(not lane_reading.faults_of(r[3]) for r in rows)
    log(f"{len(rows)} rows of {len({r[0] for r in rows})} pictures; no fault found in {right} ({100 * right / max(1, len(rows)):.0f} %)")
    log("  " + ", ".join(f"{f} {n[f]}" for f in lane_reading.FAULTS if n[f]))
    return rows


def lanes(strips):
    """What two readers must have the same for a row to stand: the lanes and cycle lanes across, those cut left out."""
    return [(s[0], s[1]) for s in strips if s[0] in ("drive", "rails", "bus", "cycle") and s[4] != "cut"]


def settled(reads):
    """One record of a picture's readings, the first reader's first: (rows that stand, rows in dispute, marks).

    A row stands where one reader alone has it, or where two of its readers have the same lanes across: with the first of the
    two's edges. Else it is in dispute and the build does not see it. A mark any reader saw is there, as the one sure of it
    gave it, with how many saw it; what one of two missed is still paint."""
    rows, dispute = [], []
    reads = [r for r in reads if r["quality"] != "unreadable"]
    if not reads:
        return [], [], []
    for y, strips in reads[0]["rows"]:
        had = [strips] + [next((o for z, o in r["rows"] if abs(z - y) < SAME_ROW), None) for r in reads[1:]]
        had = [o for o in had if o is not None]
        good = next((a for k, a in enumerate(had) if any(lanes(a) == lanes(b) for b in had[k + 1:])), None)
        if len(had) == 1 or good is not None:
            rows.append([y, good or strips])
        else:
            dispute.append([y, had])
    marks = []
    for r in reads:
        for m in r.get("marks", ()):
            k = next((k for k in marks if met(k[0], m)), None)
            if k is None:
                marks.append([m, 1])
            else:
                k[1] += 1
                if m[7] and not k[0][7]:
                    k[0] = m
    return rows, dispute, marks


def dark(photo, pic, y, strips):
    """The share in deep shade of the road read across a picture at `y`, 3 m either way along: what a reader sees little of."""
    road = [s for s in strips if s[0] in DRIVEN]
    if not road:
        return 0.0
    X, Y = np.meshgrid(np.arange(min(s[2] for s in road), max(s[3] for s in road), 0.2), np.arange(y - 3, y + 3.01, 0.25))
    got = photo.at(*frame(pic["line"], Y, X))
    if got is None:
        raise SystemExit(f"street_reading: a tile of picture {pic['n']} is missing: --pictures {pic['n']} --fetch")
    return round(float((got.mean(axis=2) < DARK).mean()), 2)


def temporary(out=OUT, first=None):
    """{picture: why} of `temporary.json`: road works and paint of a day ({"pictures": {"N" or "N-M": why}}); of its first
    `first` entries alone, as the list stood when a judge's pictures were drawn."""
    at, works = os.path.join(out, "temporary.json"), {}
    if os.path.exists(at):
        with open(at, encoding="utf-8") as f:
            for k, why in list(json.load(f)["pictures"].items())[:first]:
                works.update(dict.fromkeys(ranged(k), why))
    return works


def drawn(doc, n, seed, leave=(), last=math.inf):
    """A judge's pictures: n of the plan's, any but those in `leave`, by the seed. last: the plan's last picture when they
    were drawn, as `added` puts more behind it."""
    return sorted(random.Random(seed).sample([p["n"] for p in doc["pictures"] if p["n"] not in leave and p["n"] <= last], n))


PACKED = ("plan.json", "temporary.json", "second.json", "judge.json", "draw.json")


def pack(out=OUT, path=READERS, log=print):
    """Every reader's files with the plan, the temporary pictures, why a picture was read twice and the judge's draw, as one:
    what the readings (`gather`) and every figure of docs/research/lane-reading-2026-12.md are made from."""
    doc = {"issue": 556, "files": {}}
    for p in [os.path.join(out, n) for n in PACKED] + sorted(glob.glob(os.path.join(out, "read", "*.json"))):
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                doc["files"][os.path.relpath(p, out).replace(os.sep, "/")] = json.load(f)
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "wb") as f:
        f.write(gzip.compress(text, 9, mtime=0))
    log(f"{len(doc['files'])} files, {len(text) / 1e6:.1f} MB, {os.path.getsize(path) / 1e6:.2f} MB packed, in {path}")


def unpack(out=OUT, path=READERS, log=print):
    """The packed files back under `out`; one that is there and says otherwise is left, and the run stops."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        files = json.load(f)["files"]
    for name, doc in files.items():
        p = os.path.abspath(os.path.join(out, *name.split("/")))
        if not re.fullmatch(r"(read/)?[\w-]+\.json", name):
            raise SystemExit(f"street_reading: {path} names a file {name!r}")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                if json.load(f) != doc:
                    raise SystemExit(f"street_reading: {p} is not the packed one: --out another folder")
            continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with replacing(p, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    log(f"{len(files)} files in {out}")


def gather(doc, names, out=OUT, path=RAW, log=print, photo=None):
    """The readers' files as the one the build reads, each row with its share in the shade (`dark`); a reading that is not
    well formed (`problems`) is refused and counted; the rows of the pictures of road works (`temporary`) are kept apart."""
    of = {n: reader(n, out) for n in names}
    works = temporary(out)
    lost = {n: sorted(set(r) - {p["n"] for p in doc["pictures"]}) for n, r in of.items()}
    if any(lost.values()):
        raise SystemExit("street_reading: read, but not in the plan: " + "; ".join(f"{n}: {v}" for n, v in lost.items() if v))
    if photo is None:
        import lane_marks
        photo = lane_marks.Photo(flight=doc["flight"], fetch=False, log=log)
    pics, n = [], Counter()
    for p in doc["pictures"]:
        had = [r[p["n"]] for r in of.values() if p["n"] in r]
        reads = [r for r in had if not problems(r, p["length"])]
        n["readings refused, not well formed"] += len(had) - len(reads)
        if not reads:
            continue
        rows, dispute, marks = settled(reads)
        rows = [[y, strips, dark(photo, p, y, strips)] for y, strips in rows]
        rec = {**p, "readers": len(reads), "quality": reads[0]["quality"], "rows": rows, "marks": marks,
               "lines": reads[0].get("lines", []), "note": [r["note"] for r in reads if r.get("note")]}
        if dispute:
            rec["dispute"] = dispute
        if p["n"] in works:
            rec.update(rows=[], works=works[p["n"]], then=rows)
        pics.append(rec)
        n.update({"rows": len(rec["rows"]), "rows in dispute": len(dispute), "pictures of road works": p["n"] in works})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = json.dumps({"flight": doc["flight"], "issue": 556, "pictures": pics}, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    with replacing(path, "wb") as f:
        f.write(gzip.compress(text, 9, mtime=0))
    log(f"{len(pics)} pictures read ({', '.join(f'{v} {k}' for k, v in n.items())}), {len(text) / 1e6:.2f} MB, "
        f"{os.path.getsize(path) / 1e6:.2f} MB packed, in {path}")


def ranged(text):
    out = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--add", metavar="JSON", help="[[edge, from m, to m], ...]: a picture more for each")
    ap.add_argument("--pictures", metavar="N,N-M")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--check", nargs="+", metavar="FILE")
    ap.add_argument("--agree", nargs=2, metavar="READER")
    ap.add_argument("--score", metavar="READER", help="the build's division against a reader's rows")
    ap.add_argument("--of", metavar="READER", help="with --score: this reader's rows judged in the build's place")
    ap.add_argument("--draw", type=int, metavar="N", help="a judge's N pictures, written to judge.json with how they were drawn (draw.json)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--pack", action="store_true")
    ap.add_argument("--unpack", action="store_true")
    ap.add_argument("--root", default=ROOT, help="with --score: the checkout whose data/ is judged")
    ap.add_argument("--gather", nargs="*", metavar="READER")
    ap.add_argument("--file", default=RAW, help="with --gather: the file to write")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    if a.unpack:
        unpack(a.out)
    at = os.path.join(a.out, "plan.json")
    if a.plan:
        os.makedirs(a.out, exist_ok=True)
        with replacing(at, "w", encoding="utf-8", newline="\n") as f:
            json.dump(plan(), f, separators=(",", ":"))
    with open(at, encoding="utf-8") as f:
        doc = json.load(f)
    if a.add:
        net = lane_reading.Network()
        if net.R["build"] != doc["roads"]:
            raise SystemExit(f"street_reading: the plan is of roads {doc['roads']}, data/city.roads.json is {net.R['build']}: its edges have other numbers")
        with open(a.add, encoding="utf-8") as f:
            doc = added(doc, {e: (net.E["a"][e], net.E["b"][e], np.asarray(p)) for e, p in net.P.items() if net.E["car"][e]}, json.load(f))
        with replacing(at, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, separators=(",", ":"))
    if a.pictures:
        pictures(doc, ranged(a.pictures), a.fetch, a.out)
    bad = 0
    if a.check:
        of = {p["n"]: p["length"] for p in doc["pictures"]}
        for path in a.check:
            with open(path, encoding="utf-8") as f:
                got = json.load(f)["read"]
            for r in got:
                wrong = [f"picture {r.get('n')} is not in the plan"] if r.get("n") not in of else problems(r, of[r["n"]])
                bad += len(wrong)
                for t in wrong:
                    print(f"{os.path.basename(path)} {r.get('n')}: {t}")
            print(f"{os.path.basename(path)}: {len(got)} pictures")
    if a.agree:
        agree(*(reader(n, a.out) for n in a.agree))
    if a.draw:
        works, entries = temporary(a.out), 0
        if os.path.exists(os.path.join(a.out, "temporary.json")):
            with open(os.path.join(a.out, "temporary.json"), encoding="utf-8") as f:
                entries = len(json.load(f)["pictures"])
        for name, got in (("judge.json", drawn(doc, a.draw, a.seed, works)), ("draw.json", {"n": a.draw, "seed": a.seed, "temporary": entries, "last": max(p["n"] for p in doc["pictures"])})):
            with replacing(os.path.join(a.out, name), "w", encoding="utf-8", newline="\n") as f:
                json.dump(got, f)
    if a.score:
        works = temporary(a.out)
        read = {n: r for n, r in reader(a.score, a.out).items() if n not in works}
        score(between_readers(doc, read, reader(a.of, a.out)) if a.of else against(lane_reading.Network(a.root), doc, read))
    if a.pack:
        pack(a.out)
    if a.gather is not None:
        gather(doc, a.gather or ["A"], a.out, a.file)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
