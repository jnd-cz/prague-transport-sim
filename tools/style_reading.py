# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the track is laid in, read by eye on IPR's orthophoto, for the cards of tools/style_pieces.py (#1114).

    python -P -E tools/style_reading.py                      # the kept readings against the built styles, by class
    python -P -E tools/style_reading.py --pictures [--fetch] [--only 0-16]   # the sheets to read (in the heavy queue)
    python -P -E tools/style_reading.py --keep [--answers FOLDER]            # the readers' rows -> track-style-readings.json
    python -P -E tools/style_reading.py --osm                # ... and against OSM's surface tags of the tram ways
    python -P -E tools/style_reading.py --check 203,517      # rows with their reading and the built style beside them

**The sheets** (reports/style-reading/sheets/NNN.jpg) show every track of data/city.graph.json once, straightened along
its way, WIDE m either side, five rows of ROW m under a ruler in metres, from the leaf-off flight tools/lane_marks.py
names. They are bare: neither the built style nor an answer is on them, so a reader is not led by either. The order is the
first screen's two rides, the five lines, the other routes by their trips, then loops, sidings and depots.

**A reader** writes one line a row into reports/style-reading/read/*.jsonl:
    {"row": 203, "runs": [[0, 31.5, "ballast", "sure"], [31.5, 80, "paved", "likely"]], "why": "shade", "note": ""}
end to end over the row, a style of the build (`READ`), or `paved` (flat paving, its kind not seen), `unreadable`
(hidden) or `other`; `sure` or `likely`. The last line of a row wins.

**--keep** writes them by place, metres along each strip, into reports/review/track-style-readings.json, whatever graph
comes next, with how they stand to the maintainer's answers (`judged`): a third of the answers, by squares of SQUARE m,
may teach the readers what a style looks like (`teaches`); the readings are judged on the rest. A reading is offered
on a card as an answer only where it told its style from the built one in BAR of FEW such answers or more (`trusted`).
"""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString
from shapely.ops import substring

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import style_pieces as SP  # noqa: E402
import track_marks  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "style-reading")
LINES = ("9", "17", "22", "23", "37")
RIDES = (("17", "U583Z1P", "U237Z7P"), ("22", "U483Z2P", "U531Z2P"))   # (tools/route_review.py RIDES: the first screen's)
SIDE = 6.0       # m: track this near a strip's axis, and along it, is seen in that strip
ALIGN = 0.9      # cosine: ... and runs along it
STEP = 2.0       # m between the samples of the cover
SHORT = 8.0      # m: a shorter run of track no strip shows gets none of its own (it lies in a switch another strip shows)
ROW = 80.0       # m a row of a sheet shows
WIDE = 8.0       # m either side of the axis
SCALE = 20       # px a metre
ROWS = 5         # rows a sheet


def ways(T):
    """The graph's track as ways, whatever it is laid in: tools/style_pieces.py `chains` with one style everywhere."""
    runs = [[[0.0, T.length[e], "track", {}]] for e in range(len(T.lines))]
    return [c["parts"] for c in SP.chains(T, runs)]


def route_parts(route, first=None, last=None):
    """A route's pieces [(edge, from, to)] from platform `first` to `last`."""
    a, b = 0.0, 1e12
    if first is not None:
        ids = [s[0] for s in route.get("stops") or ()]
        if first not in ids or last not in ids[ids.index(first):]:
            return None
        i = ids.index(first)
        a, b = route["stops"][i][1], route["stops"][ids.index(last, i)][1]
    out, s = [], 0.0
    for e, _, f, t in route["edges"]:
        ln = abs(t - f)
        lo, hi = max(a, s), min(b, s + ln)
        if hi - lo > 1e-6:
            sg = 1 if t >= f else -1
            u, v = (max(0.0, round(f + sg * (q - s), 6)) for q in (lo, hi))   # (shapely counts a metre under 0 from the end)
            out.append((int(e), u, v))
        s += ln
    return out


def plan(T, routes, lines=LINES, rides=RIDES):
    """[(tier, parts)] in the order the reading goes: the two rides, the lines' routes, the other routes by their trips,
    then what no route runs on."""
    trips = lambda r: -float(r.get("trips") or 0)  # noqa: E731
    out = []
    for ln, a, b in rides:
        got = [p for r in sorted(routes, key=trips) if str(r.get("route")) == ln and (p := route_parts(r, a, b))]
        if got:
            out.append(("ride", got[0]))
    for r in sorted((r for r in routes if str(r.get("route")) in lines), key=lambda r: (lines.index(str(r["route"])), trips(r))):
        out.append(("lines", route_parts(r)))
    for r in sorted((r for r in routes if str(r.get("route")) not in lines), key=trips):
        out.append(("network", route_parts(r)))
    return out + [("rest", p) for p in ways(T)]


class Seen:
    """The samples of the strips so far, on a grid: whether a place on a track lies in one."""

    def __init__(self, side=SIDE, align=ALIGN):
        self.side, self.align, self.cells = side, align, {}

    def add(self, k, s, x, y, hx, hy):
        self.cells.setdefault((math.floor(x / self.side), math.floor(y / self.side)), []).append((x, y, hx, hy, k, s))

    def near(self, x, y, hx, hy, reach=None):
        """(strip, m along it, m to its right) of the nearest strip that shows the place, or None."""
        i, j = math.floor(x / self.side), math.floor(y / self.side)
        best = None
        for u in (i - 1, i, i + 1):
            for v in (j - 1, j, j + 1):
                for px, py, qx, qy, k, s in self.cells.get((u, v), ()):
                    dx, dy = x - px, y - py
                    along, off = dx * qx + dy * qy, dx * qy - dy * qx
                    if abs(off) <= (reach or self.side) and abs(along) <= STEP and abs(hx * qx + hy * qy) >= self.align:
                        if best is None or abs(off) < abs(best[2]):
                            best = (k, s + along, off)
        return best


def samples(line, step=STEP):
    """[(s, x, y, hx, hy)] along a line."""
    n = max(1, math.ceil(line.length / step))
    ss = np.linspace(0.0, line.length, n + 1)
    pts = shapely.get_coordinates(shapely.line_interpolate_point(line, ss))
    a = shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(ss - 1.5, 0.0)))
    b = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(ss + 1.5, line.length)))
    h = b - a
    h /= np.maximum(np.hypot(h[:, 0], h[:, 1]), 1e-9)[:, None]
    return [(float(s), float(p[0]), float(p[1]), float(q[0]), float(q[1])) for s, p, q in zip(ss, pts, h)]


def fresh(tier, parts, walked):
    """The runs of a way's parts on pieces of edge no way before has gone over: [(tier, parts)]."""
    run, out = [], []
    for e, a, b in parts:
        key = (e, round(min(a, b)), round(max(a, b)))
        if key in walked:
            if run:
                out.append((tier, run))
            run = []
        else:
            walked.add(key)
            run.append((e, a, b))
    return out + ([(tier, run)] if run else [])


def strips(T, order, short=SHORT):
    """The strips that show every track once, in the plan's order: ([{"tier", "line"}], the `Seen` of them). A track
    beside a strip's axis (the other track of a double track) is seen in that strip and gets none of its own."""
    seen, out, walked = Seen(), [], set()
    for tier, parts in (q for t, ps in order for q in fresh(t, ps, walked)):
        line = SP.line_of(T, parts)
        if line is None or line.length < 1.0:
            continue
        ss = samples(line)
        run = []
        for q in ss + [None]:
            if q is not None and seen.near(*q[1:]) is None:
                run.append(q)
                continue
            if len(run) > 1 and run[-1][0] - run[0][0] >= short:
                k = len(out)
                out.append({"tier": tier, "line": substring(line, run[0][0], run[-1][0])})
                for s, x, y, hx, hy in run:
                    seen.add(k, s - run[0][0], x, y, hx, hy)
            run = []
    return out, seen


def rows(ss, row=ROW):
    """The strips cut into rows of `row` m at most (a twentieth over): [(strip, from, to)]."""
    out = []
    for k, st in enumerate(ss):
        ln = st["line"].length
        n = max(1, math.ceil(ln / row - 0.05))
        out += [(k, ln * i / n, ln * (i + 1) / n) for i in range(n)]
    return out


def strip_photo(photo, line, a, b, wide=WIDE, scale=SCALE):
    """The photo along the line from a to b m, straightened: the way runs to the right, its left side is up. None where
    a tile is missing."""
    w, h = max(1, round((b - a) * scale)), round(2 * wide * scale)
    s = a + (np.arange(w) + 0.5) / scale
    p = shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(s, 0, line.length)))
    q0 = shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(s - 2.0, 0, line.length)))
    q1 = shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(s + 2.0, 0, line.length)))
    d = q1 - q0
    d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
    p = p + d * (s - np.clip(s, 0, line.length))[:, None]   # (past an end straight on)
    off = wide - (np.arange(h) + 0.5) / scale               # m to the left
    X = p[None, :, 0] - off[:, None] * d[None, :, 1]
    Y = p[None, :, 1] + off[:, None] * d[None, :, 0]
    got = photo.at(X, Y)
    return None if got is None else np.clip(got, 0, 255).astype(np.uint8)


def font(size):
    from PIL import ImageFont
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


RULER = 26       # px of the ruler over a row
AXIS = (0, 220, 230)


def sheet(bands, scale=SCALE, wide=WIDE, side=22):
    """Rows of straightened photo one under another, each under its ruler: [(name, photo or None, length)]. Nothing is
    drawn on the photo; the track the strip follows is marked in the margins."""
    from PIL import Image, ImageDraw
    w = side * 2 + max(round(ln * scale) for _, _, ln in bands)
    h = round(2 * wide * scale)
    img = Image.new("RGB", (w, len(bands) * (h + RULER)), (24, 24, 24))
    d, f = ImageDraw.Draw(img), font(17)
    for i, (name, got, ln) in enumerate(bands):
        y = i * (h + RULER)
        d.text((2, y + 2), name, fill=(255, 220, 0), font=f)
        for m in range(0, int(ln) + 1, 5):
            x = side + m * scale
            d.line([(x, y + RULER - (10 if m % 10 == 0 else 5)), (x, y + RULER)], fill=(230, 230, 230), width=2)
            if m % 10 == 0 and m:
                d.text((x + 4, y + 2), str(m), fill=(230, 230, 230), font=f)
        if got is None:
            d.text((side + 200, y + RULER + h // 2), "no photo", fill=(255, 220, 0), font=f)
        else:
            img.paste(Image.fromarray(got), (side, y + RULER))
        c = y + RULER + h // 2
        for x, dx in ((2, 14), (w - 3, -14)):
            d.polygon([(x, c - 8), (x, c + 8), (x + dx, c)], fill=AXIS)
    return img


FLOWN = {"leafoff": "7 and 8 April 2026"}    # (tools/lane_marks.py FLIGHTS)
TEACH = 3        # one square in TEACH of the maintainer's answers shows the readers what a style looks like
SQUARE = 500.0   # m: ... by squares, so that a place is not asked beside one shown
ANSWER = {"setts": "setts", "asphalt (embedded)": "embedded", "panels": "panels", "embedded": "embedded", "ballast": "ballast",
          "grass": "grass", "paved": "paved", "not grass": "not grass", "the surface changes here": "border", "no change here": "none"}


def teaches(x, y):
    """Whether an answer at (x, y) is shown to the readers (else it is held back, to judge their readings by)."""
    key = f"{math.floor(x / SQUARE)},{math.floor(y / SQUARE)}"
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % TEACH == 0


def between(T, passes, a, b):
    """The track between two points as [(edge, from, to)], by the tracks nearest them a tram runs between, or None."""
    bound = track_marks.SLACK * math.dist(a, b) + 60.0
    p, q = shapely.Point(a), shapely.Point(b)
    ends = [sorted(track_marks.near(T, z), key=lambda n: T.lines[n[0]].distance(w)) for z, w in ((a, p), (b, q))]
    best = None
    for i, u in enumerate(ends[0][:4]):
        for j, v in enumerate(ends[1][:4]):
            for m, n in ((u, v), (v, u)):
                w = track_marks.way(T, passes, m, n, bound)
                if w and (best is None or i + j < best[0]):
                    best = (i + j, w)
    return best and [(e, t0, t1) for e, _, t0, t1 in best[1]]


def evidence(T, truth, frame, root=ROOT, stores=None):
    """The maintainer's answers of what a track is laid in: [{"id", "answer", "what", "line", "teach"}]: the exact
    pieces, the grass and open-track cards and the marks of data/truth.json, the surface cards from there and, with
    `stores` (the folder of the review stores), those not imported because the styles already said so."""
    got = {}

    def add(i, answer, pts, what, note=""):
        if answer in ANSWER:
            got[i] = {"id": i, "answer": ANSWER[answer], "what": what, "pts": pts, "note": note}
    xy = lambda ps: [tuple(frame.xy(*p)) for p in ps]  # noqa: E731
    for k, m in enumerate(truth["trackStyles"]):
        add(f"mark-{k}", m["style"], xy(m["between"]), "mark")
    for a in truth["grassReview"]["answers"] if isinstance(truth["grassReview"], dict) else truth["grassReview"]:
        add(a["id"], a["answer"], xy(a["between"]), "grass card")
    for a in truth["openTrackReview"]["answers"] if isinstance(truth["openTrackReview"], dict) else truth["openTrackReview"]:
        add(a["id"], a["answer"], xy(a["between"]), "open track card")
    cards, given = {}, {}
    folder = os.path.join(root, "reports", "review")
    for n in sorted(os.listdir(folder)):
        if n.startswith("track-surface-"):
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                cards.update({c["id"]: c for c in json.load(f)["findings"]})
    for a in truth["trackSurfaceReview"]["answers"]:
        given[a["id"]] = (a["answer"], "")
        cards.setdefault(a["id"], a)
    for n in sorted(os.listdir(stores)) if stores else ():
        if n.startswith("line") and n.endswith(".json"):
            with open(os.path.join(stores, n), encoding="utf-8") as f:
                d = json.load(f)
            for r in d.get("items", d).values():
                if r.get("kind") == "track surface" and r.get("v"):
                    given[r["id"]] = (r["v"], r.get("note") or "")
    for i, (v, note) in given.items():
        if i in cards:
            add(i, v, xy(cards[i]["between"]), "surface " + cards[i]["what"], note)
    for a in truth["trackPieces"]["answers"]:
        add(a["id"], a["style"], xy(a["between"]), "piece placed" if a.get("placed") else "piece")
    passes, out = track_marks.passes_of(T), []
    for e in got.values():
        parts = between(T, passes, *e.pop("pts"))
        line = parts and SP.line_of(T, parts)
        if line is None or line.length < 2.0:
            continue
        m = line.interpolate(0.5, normalized=True)
        out.append({**e, "line": line, "teach": teaches(m.x, m.y)})
    return out


def planned(root=ROOT):
    """(the graph's tracks, the styles file, the strips, what they show, the rows, the reader of data/)."""
    g, st, T, read = SP.load(root)
    ss, seen = strips(T, plan(T, read("city.routes.json")["routes"]))
    return g, st, T, ss, seen, rows(ss), read


def pictures(only=None, fetch=False, out=OUT, log=print):
    """The rows as sheets of ROWS (reports/style-reading/sheets/NNN.jpg) and what each row shows (rows.json): neither
    the built style nor anybody's answer is on a sheet or beside it."""
    from lane_marks import Photo
    g, _, _, ss, _, rr, _ = planned()
    photo = Photo(fetch=fetch, log=log)
    os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
    with replacing(os.path.join(out, "rows.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"graph": g["build"], "flight": photo.flight,
                   "strips": [{"tier": s["tier"], "line": [[round(x, 2), round(y, 2)] for x, y in s["line"].coords]} for s in ss],
                   "rows": [[k, round(a, 2), round(b, 2)] for k, a, b in rr]}, f, separators=(",", ":"))
    n = missing = 0
    for q in range(math.ceil(len(rr) / ROWS)):
        if only is not None and q not in only:
            continue
        bands = []
        for i in range(q * ROWS, min(len(rr), (q + 1) * ROWS)):
            k, a, b = rr[i]
            got = strip_photo(photo, ss[k]["line"], a, b)
            missing += got is None
            bands.append((str(i), got, b - a))
        sheet(bands).save(os.path.join(out, "sheets", f"{q:03d}.jpg"), quality=88)
        n += 1
    log(f"{n} sheets of {len(rr)} rows, {sum(s['line'].length for s in ss) / 1000:.0f} km of way in {len(ss)} strips; "
        f"{photo.asked} tiles asked for, {missing} rows without a photo")


READ = ("embedded", "setts", "panels", "grass", "ballast")     # the build's styles
BLIND = ("paved", "unreadable", "other")   # read as flat paving of a kind not seen, as hidden, as none of the build's
SURE = ("sure", "likely")


def check_row(r, length):
    """What is wrong with a reader's row, or None: its runs lie end to end over the row, their words known."""
    at = 0.0
    if not r.get("runs"):
        return "no runs"
    for q in r["runs"]:
        if len(q) != 4 or q[2] not in READ + BLIND or q[3] not in SURE:
            return f"a run {q}"
        if abs(q[0] - at) > 0.75 or q[1] <= q[0]:
            return f"runs not end to end at {q[0]}"
        at = q[1]
    return None if abs(at - length) <= 2.5 else f"the runs end at {at}, the row at {length:.1f}"


def load_rows(out=OUT):
    with open(os.path.join(out, "rows.json"), encoding="utf-8") as f:
        d = json.load(f)
    for st in d["strips"]:
        st["line"] = LineString(st["line"])
    return d


def read_rows(folder, d, log=print):
    """{row: the reader's record} of the .jsonl files in a folder, the last one of a row winning; what is wrong is said
    and left out."""
    got, bad = {}, []
    for n in sorted(os.listdir(folder)):
        if not n.endswith(".jsonl"):
            continue
        with open(os.path.join(folder, n), encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    k, a, b = d["rows"][int(r["row"])]
                    wrong = check_row(r, b - a)
                except (ValueError, KeyError, IndexError, TypeError) as err:
                    wrong, r = f"{type(err).__name__}: {err}", {}
                if wrong:
                    bad.append(f"{n}:{i} row {r.get('row')}: {wrong}")
                else:
                    got[int(r["row"])] = {**r, "by": n[:-6]}
    for b in bad:
        log("left out", b)
    return got


def on_strips(got, d):
    """{strip: [[from, to, style, sure, why], ...]} in metres along each strip, runs of one style and one sureness that
    meet joined (over a row's end too)."""
    out = {}
    for i in sorted(got):
        k, a, b = d["rows"][i]
        runs = got[i]["runs"]
        for j, (u, v, style, sure) in enumerate(runs):
            u, v = a + min(u, b - a), b if j == len(runs) - 1 else a + min(v, b - a)
            why = got[i].get("why", "") if style in BLIND else ""
            rs = out.setdefault(k, [])
            if rs and rs[-1][2] == style and rs[-1][3] == sure and abs(rs[-1][1] - u) < 0.75:
                rs[-1][1] = round(v, 1)
            else:
                rs.append([round(u, 1), round(v, 1), style, sure, why])
    return out


class Reading:
    """The readings by place: what was read of the track at a point, whichever graph the point is on."""

    def __init__(self, strips_, runs):
        self.lines, self.runs, self.seen = strips_, runs, Seen()
        for k, ln in enumerate(strips_):
            if k in runs:
                for s, x, y, hx, hy in samples(ln, 1.0):
                    self.seen.add(k, s, x, y, hx, hy)

    def at(self, x, y, hx, hy):
        """(style, sure, why, m beside the strip's axis) or None where nothing was read. The other track of
        a double track has the reading of the one the strip follows; the maintainer's answers judge both alike."""
        got = self.seen.near(x, y, hx, hy)
        if got is None:
            return None
        k, s, off = got
        a, b, style, sure, why = min(self.runs[k], key=lambda r: max(r[0] - s, s - r[1], 0.0))   # (the first of two that meet at s)
        return (style, sure, why, off) if max(a - s, s - b) <= 0.6 else None

    def along(self, line, step=0.5):
        """[[from, to, style, sure], ...] read along a line, m from its start; style None where nothing was read."""
        out = []
        ss = samples(line, step)
        half = ss[1][0] / 2 if len(ss) > 1 else 0.0
        for s, x, y, hx, hy in ss:
            g = self.at(x, y, hx, hy)
            q = (g[0], g[1]) if g else (None, "")
            if out and (out[-1][2], out[-1][3]) == q:
                out[-1][1] = min(line.length, s + half)
            else:
                out.append([out[-1][1] if out else 0.0, min(line.length, s + half), *q])
        return out


def shares(runs, sure=None):
    """{style: its share of the length} of runs read along a line."""
    n = sum(r[1] - r[0] for r in runs) or 1e-9
    out = {}
    for a, b, style, how in runs:
        if sure is None or how == sure or style in BLIND or style is None:
            out[style] = out.get(style, 0.0) + (b - a) / n
    return out


def told(runs, most=0.5):
    """(the style read on most of what could be read, sure or likely, the share that could be read)."""
    m = {}
    for a, b, style, sure in runs:
        if style in READ:
            m.setdefault(style, {}).setdefault(sure, 0.0)
            m[style][sure] += b - a
    n, seen = sum(r[1] - r[0] for r in runs) or 1e-9, sum(sum(v.values()) for v in m.values())
    if not m:
        return None, "", 0.0
    best = max(m, key=lambda k: sum(m[k].values()))
    return best, "sure" if m[best].get("sure", 0.0) >= most * sum(m[best].values()) else "likely", seen / n


def judged(ev, reading):
    """The readings against the maintainer's held-back answers: [{"id", "answer", "what", "read", "sure", "seen", "teach",
    "right"}]; `read` None where under a third of the place could be read."""
    out = []
    for e in ev:
        runs = reading.along(e["line"])
        read, sure, seen = told(runs)
        r = {k: e[k] for k in ("id", "answer", "what", "teach", "note")} | {"read": read if seen >= 1 / 3 else None, "sure": sure, "seen": round(seen, 2),
                                                                           "length": round(e["line"].length)}
        if e["answer"] in ("border", "none"):
            kinds = [q[2] for q in runs if q[2] in READ and q[1] - q[0] >= 1.5]
            r["read"] = None if seen < 0.6 else "border" if len(set(kinds)) > 1 else "none"
            r["right"] = r["read"] and r["read"] == e["answer"]
        elif r["read"] is None:
            r["right"] = None
        else:
            r["right"] = {"paved": read in ("embedded", "setts", "panels"), "not grass": read != "grass"}.get(e["answer"], read == e["answer"])
        out.append(r)
    return out


GAP = 12.0       # m: a blind stretch this short between two runs of one style is that style (a tram, a crown)
NEAR = 3.0       # m: a border read this near the built one is the same border
LEAST = 2.0      # m: a shorter run within a piece joins its neighbours
ERROR = 0.5      # m: the 18 ends the maintainer placed at a change of surface (one street) have a read border within it,
                 # two blind readings differ by 0.3 at most in nine of ten borders both have (2026-12-23)
BAR, FEW = 0.9, 5   # a reading is offered as an answer where it was right in BAR of at least FEW held-back answers


def cleaned(runs, gap=GAP):
    """Runs read along a piece as its reading: [[from, to, style or None, "sure" | "likely" | ""]]: blind and unread
    stretches None, one up to `gap` m between two runs of a style that style, a run under NEAR m at an end or LEAST m
    within joined to its neighbour, runs of one style one. A run is sure where most of it is."""
    rs = [[a, b, style if style in READ else None, (b - a) if sure == "sure" and style in READ else 0.0] for a, b, style, sure in runs]

    def joined(rs):
        out = []
        for r in rs:
            if out and out[-1][2] == r[2]:
                out[-1][1], out[-1][3] = r[1], out[-1][3] + r[3]
            else:
                out.append(list(r))
        return out
    rs = joined(rs)
    k = 1
    while k < len(rs) - 1:
        p, q, r = rs[k - 1:k + 2]
        if q[2] is None and p[2] == r[2] and p[2] and q[1] - q[0] <= gap:
            rs[k - 1:k + 2] = [[p[0], r[1], p[2], p[3] + r[3]]]
        else:
            k += 1
    while len(rs) > 1:
        small = [i for i, r in enumerate(rs) if r[1] - r[0] < (NEAR if i in (0, len(rs) - 1) else LEAST)]
        if not small:
            break
        k = min(small, key=lambda i: rs[i][1] - rs[i][0])
        j = max((j for j in (k - 1, k + 1) if 0 <= j < len(rs)), key=lambda j: rs[j][1] - rs[j][0])
        rs[j][0], rs[j][1] = min(rs[j][0], rs[k][0]), max(rs[j][1], rs[k][1])
        del rs[k]
        rs = joined(rs)
    return [[round(a, 1), round(b, 1), st, ("sure" if n >= 0.5 * (b - a) else "likely") if st else ""] for a, b, st, n in rs]


def outcome(built, runs):
    """How a piece's reading stands to what is built: "same", "border" (only an end or both are laid in something
    else), "inside" (something else within it), "other" (most of what is seen is something else), "unread" (under a
    third of it seen); and whether what decides that was read for sure."""
    n = sum(r[1] - r[0] for r in runs) or 1e-9
    size = lambda rs: sum(r[1] - r[0] for r in rs)  # noqa: E731
    sure = lambda rs: size([r for r in rs if r[3] == "sure"]) >= 0.5 * size(rs)  # noqa: E731
    seen = [r for r in runs if r[2]]
    if size(seen) < n / 3:
        return "unread", False
    ours, not_ours = [r for r in seen if r[2] == built], [r for r in seen if r[2] != built]
    if not not_ours:
        return "same", sure(ours)
    if size(not_ours) > size(ours):
        return "other", sure(not_ours)
    return ("border" if all(r[0] < 0.5 or r[1] > n - 0.5 for r in not_ours) else "inside"), sure(not_ours)


def compared(ps, reading):
    """Each built piece (tools/style_pieces.py `pieces`) with what was read of it: [{"track", "runs", "paved", "outcome",
    "sure"}]: `runs` in metres along its track number `track`, of a double track the one nearer a strip's axis (the
    readers were asked about that one); `paved` the share read as flat paving, its kind seen or not."""
    out = []
    for p in ps:
        best = None
        for i, t in enumerate(p["tracks"]):
            got = [reading.at(*q[1:]) for q in samples(t, 5.0)]
            off = [abs(g[3]) for g in got if g]
            key = (-round(len(off) / len(got), 1), sum(off) / len(off) if off else 99.0)
            if best is None or key < best[0]:
                best = (key, i)
        raw = reading.along(p["tracks"][best[1]])
        runs = cleaned(raw)
        how, sure = outcome(p["style"], runs)
        paved = sum(v for k, v in shares(raw).items() if k in ("paved", "embedded", "setts", "panels"))
        out.append({"track": best[1], "runs": runs, "paved": round(paved, 2), "outcome": how, "sure": sure})
    return out


def tally(marks):
    """[[answer, read, sure, how many]] of the held-back answers that name one style and whose place could be read."""
    n = {}
    for m in marks:
        if not m["teach"] and m["answer"] in READ and m["read"]:
            k = (m["answer"], m["read"], m["sure"])
            n[k] = n.get(k, 0) + 1
    return [[*k, v] for k, v in sorted(n.items())]


def record(table, read, sure, built):
    """(right, all) of the held-back answers that are one of the two styles and were read as `read`."""
    right = sum(n for a, r, s, n in table if (a, r, s) == (read, read, sure))
    wrong = sum(n for a, r, s, n in table if (a, r, s) == (built, read, sure) and built != read)
    return right, right + wrong


def trusted(table, read, sure, built, bar=BAR, few=FEW):
    """Whether a reading tells its style from the built one: of the held-back answers that are one of the two and were
    read so, `few` at least and `bar` of them are what was read. (Asphalt is mistaken for closely laid setts, but
    never for ballast: a reading is good against one built style and not against another.)"""
    right, n = record(table, read, sure, built)
    return n >= few and right >= bar * n


KEPT = os.path.join("reports", "review", "track-style-readings.json")


def keep(answers=None, root=ROOT, out=OUT, log=print):
    """The readers' rows into reports/review/track-style-readings.json, judged by the maintainer's answers."""
    from geo import Frame
    d = load_rows(out)
    got = read_rows(os.path.join(out, "read"), d, log)
    runs = on_strips(got, d)
    _, _, T, read = SP.load(root)
    marks = judged(evidence(T, read("truth.json"), Frame(), root, answers), Reading([s["line"] for s in d["strips"]], runs))
    body = {"about": "What the track is laid in, read by eye (Claude) on IPR's leaf-off orthophoto (tools/style_reading.py, #1114): along each "
                     "strip [from, to, style, sure, why not seen] in metres. Readings, not facts: the build does not use them.",
            "flight": d["flight"], "flown": FLOWN.get(d["flight"], ""), "agreement": tally(marks),
            "strips": [{"tier": s["tier"], "line": [[round(x, 1), round(y, 1)] for x, y in s["line"].simplify(0.05).coords],
                        "length": round(s["line"].length, 1), "runs": runs[k]} for k, s in enumerate(d["strips"]) if k in runs]}
    head = json.dumps({k: v for k, v in body.items() if k != "strips"}, ensure_ascii=False, indent=1)[:-2]
    with replacing(os.path.join(root, KEPT), "w", encoding="utf-8", newline="\n") as f:
        f.write(head + ',\n "strips": [\n' + ",\n".join("  " + json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in body["strips"]) + "\n ]\n}\n")
    log(f"{KEPT}: {len(got)} of {len(d['rows'])} rows, {sum(s['length'] for s in body['strips']) / 1000:.0f} km of way in {len(body['strips'])} strips")
    calibration(marks, log)
    return body


def kept(root=ROOT):
    """(the kept readings by place, the file's body), or None where nothing is kept."""
    path = os.path.join(root, KEPT)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        body = json.load(f)
    lines, runs = [], {}
    for k, s in enumerate(body["strips"]):
        ln = LineString(s["line"])
        lines.append(ln)
        z = ln.length / s["length"]    # (the line kept to 0.1 m is some cm shorter or longer than the strip read)
        runs[k] = [[a * z, b * z, *q] for a, b, *q in s["runs"]]
    return Reading(lines, runs), body


def calibration(marks, log=print):
    """The confusion table on the maintainer's held-back answers, a sureness a column, and each reading that differs."""
    held = [m for m in marks if not m["teach"]]
    reads = [(r, s) for r in READ for s in SURE]
    log(f"the maintainer's answers against the readings: {len(held)} held back, {len(marks) - len(held)} may have taught the readers")
    log("| answered | " + " | ".join(f"{r}, {s}" for r, s in reads) + " | not seen |\n|---" + "|---" * (len(reads) + 1) + "|")
    for a in READ + ("paved", "not grass"):
        ms = [m for m in held if m["answer"] == a]
        if ms:
            log(f"| {a} | " + " | ".join(str(sum((m["read"], m["sure"]) == q for m in ms) or "") for q in reads) + f" | {sum(not m['read'] for m in ms) or ''} |")
    for a, what in (("border", "a change of surface"), ("none", "no change")):
        ms = [m for m in held if m["answer"] == a]
        log(f"{what} answered at {len(ms)} places: read so at {sum(m['read'] == a for m in ms)}, otherwise at {sum(bool(m['read']) and m['read'] != a for m in ms)}")
    for m in marks:
        if m["right"] is False:
            log(f"  {m['id']}: {m['answer']}, read {m['read']} ({m['sure']}){', teaching' if m['teach'] else ''} {m['note']}".rstrip())


def against_osm(reading, step=5.0, log=print):
    """What was read beside OSM's `surface` of the tram way there (whoever mapped it, not the maintainer): metres."""
    import osm_local
    from geo import Frame
    F, seen, tags, n = Frame(), Seen(3.0), [], {}
    for w in osm_local.ways(lambda t: t.get("railway") == "tram" and t.get("surface")):
        pts = [tuple(F.xy(q["lat"], q["lon"])) for q in w["geometry"]]
        if len(pts) > 1:
            tags.append(w["tags"]["surface"])
            for s, x, y, hx, hy in samples(LineString(pts)):
                seen.add(len(tags) - 1, s, x, y, hx, hy)
    for k, runs in reading.runs.items():
        for a, b, style, sure, _ in runs:
            ln = reading.lines[k]
            for s, x, y, hx, hy in samples(substring(ln, a, min(b, ln.length)), step) if b - a > 2 * step else ():
                got = seen.near(x, y, hx, hy)
                if got:
                    key = (style, sure, tags[got[0]])
                    n[key] = n.get(key, 0) + step
    cols = sorted({k[2] for k in n}, key=lambda c: -sum(v for k, v in n.items() if k[2] == c))
    log("| read, m along tram ways OSM names the surface of | " + " | ".join(cols) + " |\n|---" + "|---" * len(cols) + "|")
    for q in [(r, s) for r in READ + BLIND for s in SURE]:
        if any(k[:2] == q for k in n):
            log(f"| {q[0]}, {q[1]} | " + " | ".join(f"{n.get((*q, c), 0):.0f}" for c in cols) + " |")


def bars(img, y, side, runs, name, scale=SCALE, high=20):
    """A row's runs as bars in the styles' colours (tools/style_pieces.py COLOUR) at y px, each with its word."""
    from PIL import ImageDraw
    d, f = ImageDraw.Draw(img), font(14)
    for a, b, style, sure in runs:
        x0, x1 = side + a * scale, side + b * scale
        d.rectangle([x0, y, x1 - 1, y + high - 2], fill=SP.COLOUR.get(style, "#555555"))
        d.line([(x0, y), (x0, y + high)], fill="#000000", width=2)
        word = SP.NAME.get(style, style or "no track") + (" ?" if sure == "likely" else "")
        d.text((x0 + 4, y + 1), next((w for w in (f"{name}: {word}", word) if d.textlength(w, font=f) < x1 - x0 - 6), ""), fill="#ffffff", font=f)


def check(only, root=ROOT, out=OUT, log=print):
    """Rows with what was read of them and what is built there as bars under the photo: one picture a call, for whoever
    checks a reading (reports/style-reading/check.jpg). The readers never see it."""
    from PIL import Image
    from lane_marks import Photo
    d, photo = load_rows(out), Photo(fetch=False, log=log)
    reading, _ = kept(root)
    _, st, T, _ = SP.load(root)
    ps = SP.pieces(T, st["styles"])
    built = Reading([t for p in ps for t in p["tracks"]], dict(enumerate([[0.0, t.length, p["style"], "sure", ""]] for p in ps for t in p["tracks"])))
    tiles = []
    for i in only:
        k, a, b = d["rows"][i]
        line = substring(d["strips"][k]["line"], a, b)
        img = sheet([(str(i), strip_photo(photo, d["strips"][k]["line"], a, b), b - a)])
        full = Image.new("RGB", (img.width, img.height + 44), (24, 24, 24))
        full.paste(img, (0, 0))
        bars(full, img.height + 2, 22, reading.along(line), "read")
        bars(full, img.height + 23, 22, built.along(line), "built")
        tiles.append(full)
    page = Image.new("RGB", (max(t.width for t in tiles), sum(t.height for t in tiles)), (24, 24, 24))
    y = 0
    for t in tiles:
        page.paste(t, (0, y))
        y += t.height
    path = os.path.join(out, "check.jpg")
    page.save(path, quality=85)
    log(path)


def numbers(text):
    """{3, 4, 5, 9} of "3-5,9"."""
    out = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


HOW = ("same", "border", "inside", "other", "unread")


def report(root=ROOT, log=print):
    """The built pieces against the kept readings, by what laid them."""
    got = kept(root)
    if got is None:
        log(f"no {KEPT}: --pictures, read them, --keep")
        return 1
    reading, body = got
    _, st, T, read = SP.load(root)
    ps = [p for p in SP.pieces(T, st["styles"]) if p["length"] >= SP.MIN_CARD]
    cs = compared(ps, reading)
    along = {}
    for ln in LINES:
        route = read(f"line{ln}.json")["route"]
        for x in (route.get("path") or []) + (route.get("pathBack") or []):
            along.setdefault(x[0], []).append(x)
    ours = [SP.route_s(p, along) is not None for p in ps]
    for name, on in (("on the five lines", [c for c, o in zip(cs, ours) if o]), ("in the city", cs)):
        log(f"{len(on)} pieces of {SP.MIN_CARD:.0f} m and more {name}: " + ", ".join(f"{h} {sum(c['outcome'] == h for c in on)}" for h in HOW)
            + f"; {sum(c['outcome'] != 'unread' and c['sure'] for c in on)} told for sure")
    n = {}
    for p, c in zip(ps, cs):
        n.setdefault(SP.klass(p), dict.fromkeys(HOW, 0))[c["outcome"]] += 1
    log("| built (style, what laid most of it) | " + " | ".join(HOW) + " |\n|---" + "|---" * len(HOW) + "|")
    for k, v in sorted(n.items(), key=lambda kv: -sum(kv[1].values())):
        log(f"| {k} | " + " | ".join(str(v[h] or "") for h in HOW) + " |")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--pictures", action="store_true", help="draw the sheets")
    ap.add_argument("--only", type=numbers, help="sheets, as 0-40,55")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for the tiles the cache has not")
    ap.add_argument("--keep", action="store_true", help="the readers' rows into " + KEPT.replace(os.sep, "/"))
    ap.add_argument("--answers", help="a folder of review stores, for answers data/truth.json does not hold")
    ap.add_argument("--osm", action="store_true", help="the kept readings against OSM's surface tags")
    ap.add_argument("--check", type=numbers, help="rows, as 203,517: a picture of each with its reading and the built style")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.pictures:
        pictures(a.only, a.fetch)
    elif a.keep:
        keep(a.answers)
    elif a.check:
        check(sorted(a.check))
    elif a.osm:
        against_osm(kept()[0])
    else:
        return report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
