# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the track is laid in, read by eye on IPR's orthophoto, for the cards of tools/style_pieces.py (#1114).

    python -P -E tools/style_reading.py                      # the kept readings against the built styles, by class
    python -P -E tools/style_reading.py --pictures [--fetch] [--only 0-16]   # the sheets to read (in the heavy queue)
    python -P -E tools/style_reading.py --keep [--answers FOLDER]            # the readers' rows -> track-style-readings.json
    python -P -E tools/style_reading.py --amend FILE         # later looks at single tracks into the kept readings
    python -P -E tools/style_reading.py --figures            # how well they read, from the files of the repository alone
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

A strip follows one track of a double track, and an answer on a card is laid on both. reports/style-reading/twins.jsonl
says how the other track beside a stretch looks: {"strip": 12, "from": 3.0, "to": 40.5, "other": "same" | "differs" |
"unseen"}, by whoever looked at it on the same strip; only a stretch whose other track is the same is offered on both.

**--keep** writes them by place, metres along each strip, into reports/review/track-style-readings.json, whatever graph
comes next, with how they stand to the maintainer's answers (`judged`): a third of the answers, by squares of SQUARE m,
may teach the readers what a style looks like (`teaches`); the readings are judged on the rest. A reading is offered
on a card as an answer only where BAR of all those read so, FEW at least, were that style, whatever is built there
(`trusted`): what nobody looked at may be any of them. The build itself lays the same readings, but only where nothing else than the
default panels lies (`settled`, tools/edge_styles.py `lay_photo`; the maintainer, 2026-12-24). reports/review/track-style-calibration.json keeps what the
figures come from: each answer with its reading, the rows a second reader read blind, the rows read again.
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
PAST_END = 0.3   # m past the end of a strip whose length `Seen.ends` knows that it still speaks for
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
        self.ends = {}     # {strip: its length} of those that meet others end to end on one track: each speaks for its own metres alone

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
                    if k in self.ends and not -PAST_END <= s + along <= self.ends[k] + PAST_END:
                        continue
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
          "grass": "grass", "paved": "paved", "not grass": "not grass", "the surface changes here": "border", "no change here": "none",
          "changes": "border", "same": "none", "border": "border", "none": "none"}   # (as given, as imported, as kept)


def square(x, y):
    return f"{math.floor(x / SQUARE)},{math.floor(y / SQUARE)}"


def teaches(x, y):
    """Whether an answer at (x, y) is shown to the readers (else it is held back, to judge their readings by)."""
    return int(hashlib.sha256(square(x, y).encode()).hexdigest(), 16) % TEACH == 0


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


def evidence(T, truth, frame, root=ROOT, stores=None, notes=False):
    """The maintainer's answers of what a track is laid in: [{"id", "answer", "what", "line", "teach"}]: the exact
    pieces, the grass and open-track cards and the marks of data/truth.json, the surface cards from there, and those not
    imported because the styles already said so: from `stores` (the folder of the review stores), without it as
    reports/review/track-style-calibration.json keeps them. With `notes` also the surface cards answered "unsure" with a
    word on it ("note"), and an answer between whose points no tram runs, on the straight line between them ("loose"):
    nothing to judge a reading by, but theirs to be named on a card; and "held": every track the build holds an answer on
    (tools/track_marks.py `stretch`). `one`: the answer names one track, and says nothing of the one beside it."""
    got = {}

    def add(i, answer, pts, what, note="", one=False):
        if answer in ANSWER or notes and note and str(answer).startswith("unsure"):
            got[i] = {"id": i, "answer": ANSWER.get(answer, "note"), "what": what, "pts": pts, "note": note, "one": one}
    xy = lambda ps: [tuple(frame.xy(*p)) for p in ps]  # noqa: E731
    for k, m in enumerate(truth["trackStyles"]):
        add(f"mark-{k}", m["style"], xy(m["between"]), "mark", one="track" in m)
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
    if not stores and os.path.exists(os.path.join(root, JUDGED)):
        with open(os.path.join(root, JUDGED), encoding="utf-8") as f:
            cal = json.load(f)
        for r in cal["answers"] + [{**q, "what": "surface "} for q in cal.get("notes", ())]:
            if r["what"].startswith("surface "):
                given[r["id"]] = given.get(r["id"], (r["answer"],))[0], r.get("note", "")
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
        if str(a.get("source", "")).startswith(SP.PHOTO):    # (a reading's fact, tools/style_second.py: no answer of theirs to judge readings by)
            continue
        add(a["id"], a["style"], xy(a["between"]), "piece placed" if a.get("placed") else "piece", one="ends" in a)
    passes, out = track_marks.passes_of(T), []
    for e in got.values():
        pts, one = e.pop("pts"), e["one"]
        parts = between(T, passes, *pts)
        line = parts and SP.line_of(T, parts)
        if line is None and notes:
            e, line = {**e, "loose": True}, LineString(pts)
        if line is None or line.length < 2.0:
            continue
        m = line.interpolate(0.5, normalized=True)
        if notes:
            on = track_marks.stretch(T, passes, *pts, reach=track_marks.ONE if one else track_marks.REACH, turn=False)   # (as tools/track_styles.py lays it)
            e["held"] = shapely.MultiLineString([substring(T.lines[k], *x) for k, v in on.items() for x in v if x[1] - x[0] > 0.01])
        out.append({**e, "line": line, "teach": teaches(m.x, m.y), "square": square(m.x, m.y)})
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


AGAIN = "zz-"     # the files of rows read again after the first reading (the last in the order, so theirs hold)


def read_rows(folder, d, log=print, again=True):
    """{row: the reader's record} of the .jsonl files in a folder, the last one of a row winning; what is wrong is said
    and left out."""
    got, bad = {}, []
    for n in sorted(os.listdir(folder)):
        if not n.endswith(".jsonl") or (n.startswith(AGAIN) and not again):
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

    def __init__(self, strips_, runs, twins=None):
        self.lines, self.runs, self.seen, self.twins = strips_, runs, Seen(), twins or {}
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

    def at_twin(self, x, y, hx, hy):
        """Whose reading holds at a place on a track: "own" (the strip's axis is this track), else how this track was seen
        beside it: "same", "differs", "unseen"."""
        got = self.seen.near(x, y, hx, hy)
        if got is None:
            return "unseen"
        if abs(got[2]) <= OWN:
            return "own"
        return next((w for p, r, w in self.twins.get(got[0], ()) if p - 1.5 <= got[1] <= r + 1.5), "unseen")

    def twin(self, line, a, b):
        """How the other track looks beside a track from a to b m along it: "same", "differs", "unseen" (said so, or not
        looked at): the worst of what was said along it."""
        said = set()
        for s, *q in samples(line, 1.0):
            if a + 0.5 <= s <= b - 0.5 or b - a < 2.0 and a <= s <= b:
                got = self.seen.near(*q)
                said.add(next((w for p, r, w in self.twins.get(got[0], ()) if p - 1.5 <= got[1] <= r + 1.5), "unseen") if got else "unseen")
        return "differs" if "differs" in said else "same" if said == {"same"} else "unseen"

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


MOST = 0.9       # a style read along a stretch is sure where this share of its metres was read for sure


def told(runs, most=MOST):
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
        r = {k: e[k] for k in ("id", "answer", "what", "teach", "note", "square") if k in e} | {"read": read if seen >= 1 / 3 else None, "sure": sure, "seen": round(seen, 2),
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
ERROR = 0.6      # m: a border both see is read this near (`--figures`: the maintainer's placed ends, a second blind reading)
BAR, FEW = 0.9, 5   # a reading is offered as an answer where BAR of all held-back answers read so, FEW at least, were it
PAVED = ("embedded", "setts", "panels")


def cleaned(runs, gap=GAP):
    """Runs read along a piece as its reading, end to end: [[from, to, style or None, sure]]: a style "sure" or
    "likely" (`MOST` of its metres), a stretch without one "" (hidden or not read), "paved" or "other". A hidden one up
    to `gap` m between two runs of a style is that style, and so is one seen only as paved between two of one paved
    style; a run under NEAR m at an end or LEAST m within joins its neighbour; runs of one style are one."""
    return [r[:4] for r in _cleaned(runs, gap)]


def cores(runs, gap=GAP):
    """The same runs, each only as far as its style itself was read: a neighbour under NEAR m that `cleaned` joins to it
    moves no border of it. These are what a card says and an answer writes."""
    return [[r[4], r[5], *r[2:4]] for r in _cleaned(runs, gap)]


def _cleaned(runs, gap):
    kind = lambda st: st if st in ("paved", "other") else ""  # noqa: E731
    # [from, to, style, what a blind one was seen as, m read for sure, m read, the style's own from and to]
    rs = [[a, b, st if st in READ else None, "" if st in READ else kind(st), (b - a) if st in READ and sure == "sure" else 0.0,
           (b - a) if st in READ else 0.0, a, b] for a, b, st, sure in runs]

    def one(p, r):
        return [p[0], r[1], p[2], p[3], p[4] + r[4], p[5] + r[5], p[6], r[7]]

    def joined(rs):
        out = []
        for r in rs:
            if out and out[-1][2:4] == r[2:4]:
                out[-1] = one(out[-1], r)
            else:
                out.append(list(r))
        return out
    rs = joined(rs)
    k = 1
    while k < len(rs) - 1:
        p, q, r = rs[k - 1:k + 2]
        if q[2] is None and p[2] == r[2] and p[2] and q[1] - q[0] <= gap and (not q[3] or (q[3] == "paved" and p[2] in PAVED)):
            rs[k - 1:k + 2] = [one(p, r)]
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
    return [[round(a, 1), round(b, 1), st, ("sure" if n >= MOST * m else "likely") if st else seen, round(c, 1), round(d, 1)]
            for a, b, st, seen, n, m, c, d in rs]


def against(built, run):
    """Whether a run says the track is not laid in what is built: another style, paving in grass or ballast, or none of
    the build's styles."""
    return run[2] != built if run[2] else run[3] == "other" or (run[3] == "paved" and built not in PAVED)


def outcome(built, runs):
    """How a piece's reading stands to what is built: "same", "border" (only an end or both are laid in something
    else), "inside" (something else within it), "other" (most of what is seen is something else), "unread" (under a
    third of it seen); and whether every run that decides that was read for sure."""
    n = sum(r[1] - r[0] for r in runs) or 1e-9
    size = lambda rs: sum(r[1] - r[0] for r in rs)  # noqa: E731
    ours, not_ours = [r for r in runs if r[2] == built], [r for r in runs if against(built, r)]
    if size(ours + not_ours) < n / 3:
        return "unread", False
    if not not_ours:
        return "same", all(r[3] == "sure" for r in ours)
    sure = all(r[3] == "sure" for r in not_ours)
    if size(not_ours) > size(ours):
        return "other", sure
    return ("border" if all(r[0] < 0.5 or r[1] > n - 0.5 for r in not_ours) else "inside"), sure


def compared(ps, reading):
    """Each built piece (tools/style_pieces.py `pieces`) with what was read of it: [{"track", "runs", "paved", "outcome",
    "sure"}]: `runs` (`cores`) in metres along its track number `track`, of a double track the one nearer a strip's axis (the
    readers were asked about that one); `twin` how the other track looks along what was read otherwise than built, None
    of a single track (`Reading.twin`); `paved` the share read as flat paving, its kind seen or not; `taken` the
    stretches within a run that were not read themselves ([from, to, "paved" or "" hidden]) and took its style (`GAP`);
    `raw` what was read before any of that (`Reading.along`)."""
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
        said = {reading.twin(p["tracks"][best[1]], *r[:2]) for r in cores(raw) if against(p["style"], r)} if len(p["tracks"]) > 1 else None
        twin = said and ("differs" if "differs" in said else "unseen" if "unseen" in said else "same")
        taken = [[round(a, 1), round(b, 1), "paved" if st == "paved" else ""] for a, b, st, _ in raw if st in ("paved", "unreadable", None) and b - a >= 0.5
                 and any(r[2] and r[0] - 0.05 <= a and b <= r[1] + 0.05 for r in cores(raw))]
        out.append({"track": best[1], "runs": cores(raw), "raw": raw, "taken": taken, "twin": twin or None, "paved": round(paved, 2), "outcome": how, "sure": sure})
    return out


def tally(marks):
    """[[answer, read, sure, how many]] of the held-back answers that name one style and whose place could be read."""
    n = {}
    for m in marks:
        if not m["teach"] and m["answer"] in READ and m["read"]:
            k = (m["answer"], m["read"], m["sure"])
            n[k] = n.get(k, 0) + 1
    return [[*k, v] for k, v in sorted(n.items())]


def record(table, read, sure):
    """(right, all, {what the others were: how many}) of the held-back answers read as `read`."""
    was = {}
    for a, r, s, n in table:
        if (r, s) == (read, sure):
            was[a] = was.get(a, 0) + n
    right = was.pop(read, 0)
    return right, right + sum(was.values()), was


def trusted(table, read, sure, bar=BAR, few=FEW):
    """Whether a reading may be offered as an answer: of all held-back answers read so, `few` at least and `bar` of them
    are what was read. (Not "of those that are it or the built style": where a rule or the default laid the track, what
    is built says nothing of what is there, and asphalt read over default panels is as often closely laid setts as
    asphalt read over setts; the review of PR #1498.)"""
    right, n, _ = record(table, read, sure)
    return n >= few and right >= bar * n


KEPT = os.path.join("reports", "review", "track-style-readings.json")
JUDGED = os.path.join("reports", "review", "track-style-calibration.json")


ABOUT = ("What the track is laid in, read by eye (Claude) on IPR's leaf-off orthophoto (tools/style_reading.py, #1114): along each "
         "strip [from, to, style, sure, why not seen] in metres. Readings, not facts: the build lays them only where nothing "
         "but the default panels would lie, and only the trusted ones (`settled`).")


def write_kept(body, root=ROOT):
    head = json.dumps({k: v for k, v in body.items() if k != "strips"}, ensure_ascii=False, indent=1)[:-2]
    with replacing(os.path.join(root, KEPT), "w", encoding="utf-8", newline="\n") as f:
        f.write(head + ',\n "strips": [\n' + ",\n".join("  " + json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in body["strips"]) + "\n ]\n}\n")


def amend(looks, root=ROOT, log=print):
    """Later looks at single tracks into the kept readings: each {"line": [[x, y], ...] (city metres), and "runs":
    [[from, to, style, sure, why]] of a track in a strip's axis, taking the place of what was read there, or "other":
    "same" | "differs" | "unseen" of a track beside a strip, looked at itself: how it is laid against what was read of the
    strip's own track}. The strips under them are what was read before."""
    reading, body = kept(root)
    done = [0, 0]
    for look in looks:
        line = LineString(look["line"])
        on = [(s, reading.seen.near(*q)) for s, *q in samples(line, 1.0)]
        for a, b, *said in look.get("runs", ()):
            by = {}
            for s, g in on:
                if g and abs(g[2]) <= OWN and a <= s <= b:
                    by.setdefault(g[0], []).append(g[1])
            for k, at in by.items():
                runs, lo, hi = body["strips"][k]["runs"], round(min(at), 1), round(max(at), 1)
                left = [[max(r[0], x), min(r[1], y), *r[2:]] for r in runs for x, y in ((-1e9, lo), (hi, 1e9)) if min(r[1], y) - max(r[0], x) > 0.05]
                body["strips"][k]["runs"] = sorted(left + [[lo, hi, *said, *[""] * (3 - len(said))]])
                done[0] += 1
        by = {}
        for s, g in on if look.get("other") else ():
            if g and abs(g[2]) > OWN:
                by.setdefault(g[0], []).append(g[1])
        for k, at in by.items():
            body["strips"][k]["twins"] = [[round(min(at), 1), round(max(at), 1), look["other"]], *body["strips"][k].get("twins", ())]
            done[1] += 1
    write_kept({**body, "about": ABOUT}, root)
    log(f"{KEPT}: {done[0]} stretches read again, {done[1]} looks at the track beside a strip")


def keep(answers=None, root=ROOT, out=OUT, log=print):
    """The readers' rows into reports/review/track-style-readings.json, judged by the maintainer's answers."""
    from geo import Frame
    d = load_rows(out)
    folder, mine = os.path.join(out, "read"), os.path.join(out, "mine")
    got, first = read_rows(folder, d, log), read_rows(folder, d, lambda *a: None, again=False)
    second = read_rows(mine, d, log) if os.path.isdir(mine) else {}
    runs, twins = on_strips(got, d), {}
    path = os.path.join(out, "twins.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in map(json.loads, f):
                twins.setdefault(r["strip"], []).append([r["from"], r["to"], r["other"]])
    _, _, T, read = SP.load(root)
    ev, F = evidence(T, read("truth.json"), Frame(), root, answers, notes=True), Frame()
    ev, noted = [e for e in ev if e["answer"] != "note" and not e.get("loose")], [e for e in ev if e["answer"] == "note" or e.get("loose")]
    lines = [s["line"] for s in d["strips"]]
    marks = judged(ev, Reading(lines, runs))
    body = {"about": ABOUT,
            "flight": d["flight"], "flown": FLOWN.get(d["flight"], ""), "agreement": tally(marks),
            "strips": [{"tier": s["tier"], "line": [[round(x, 1), round(y, 1)] for x, y in s["line"].simplify(0.05).coords],
                        "length": round(s["line"].length, 1), "runs": runs[k],
                        **({"twins": twins[k]} if k in twins else {})} for k, s in enumerate(d["strips"]) if k in runs]}
    write_kept(body, root)
    was = {m["id"]: m for m in judged(ev, Reading(lines, on_strips(first, d)))}
    places = {e["id"]: [round(float(v), 5) for v in F.ll(*e["line"].interpolate(0.5, normalized=True).coords[0])] for e in ev}
    cal = {"about": "What the figures of tools/style_reading.py come from (`--figures`, #1114): every answer of the maintainer that names what a "
                    "track is laid in with what was read there; the rows read a second time without the first reading; the rows read again after "
                    "the first reading and why.",
           "answers": [{"id": m["id"], "at": places[m["id"]], "square": m["square"], "what": m["what"], "answer": m["answer"], "read": m["read"],
                        "sure": m["sure"], "seen": m["seen"], "teach": m["teach"], **({"note": m["note"]} if m["note"] else {}),
                        **({"first": [was[m["id"]]["read"], was[m["id"]]["sure"]]} if [was[m["id"]][k] for k in ("read", "sure")] != [m["read"], m["sure"]] else {})}
                       for m in sorted(marks, key=lambda m: m["id"])],
           "notes": [{"id": e["id"], "answer": "unsure" if e["answer"] == "note" else e["answer"], "note": e["note"]} for e in sorted(noted, key=lambda e: e["id"])],
           "second": [{"row": i, "first": got[i]["runs"], "second": second[i]["runs"]} for i in sorted(second) if i in got],
           "again": [{"row": i, "first": first[i]["runs"] if i in first else None, "now": got[i]["runs"], "note": got[i].get("note", "")}
                     for i in sorted(got) if got[i]["by"].startswith(AGAIN)]}
    with replacing(os.path.join(root, JUDGED), "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n" + ",\n".join(f' "{k}": ' + (json.dumps(v, ensure_ascii=False) if isinstance(v, str) else "[\n" + ",\n".join(
            "  " + json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in v) + "\n ]") for k, v in cal.items()) + "\n}\n")
    log(f"{KEPT}: {len(got)} of {len(d['rows'])} rows, {sum(s['length'] for s in body['strips']) / 1000:.0f} km of way in {len(body['strips'])} strips")
    figures(root, log)
    return body


def kept(root=ROOT):
    """(the kept readings by place, the file's body), or None where nothing is kept."""
    path = os.path.join(root, KEPT)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        body = json.load(f)
    lines, runs, twins = [], {}, {}
    for k, s in enumerate(body["strips"]):
        ln = LineString(s["line"])
        lines.append(ln)
        z = ln.length / s["length"]    # (the line kept to 0.1 m is some cm shorter or longer than the strip read)
        runs[k] = [[a * z, b * z, *q] for a, b, *q in s["runs"]]
        twins[k] = [[a * z, b * z, w] for a, b, w in s.get("twins", ())]
    return Reading(lines, runs, twins), body


OWN = 1.5        # m: a track this near a strip's axis is the one that was read; one farther beside it is another track
SOURCE = "photo"   # what the styles' file calls a section laid by a reading (data/city.styles.json)


def seen_on(line, a, b, reading):
    """Whether what was read from a to b m along a track is of that track: it lies in the axis of the strips that were
    read there, or whoever looked at the other track beside them saw it laid the same (all but NEAR m of it)."""
    said = [reading.at_twin(*q) for s, *q in samples(line, 1.0) if a <= s <= b]
    no = sum(w not in ("own", "same") for w in said)
    return "differs" not in said and no <= NEAR and no < len(said) / 2


def to_lay(p, reading, table):
    """What a reading lays of a piece the default laid, along each of its tracks: [[(from, to, style), ...], ...] in
    metres; what was not read of that track itself (`seen_on`) is left out, None where nothing remains. Each track is read by its own place
    (the two of a piece need not end side by side), a style as far as it was read itself (`cores`), and to the track's
    end where it was read to within NEAR m of it."""
    out = []
    for t in p["tracks"]:
        rs = []
        for a, b, style, sure in cores(reading.along(t)):
            if style and against(p["style"], (a, b, style, sure)) and trusted(table, style, sure) and seen_on(t, a, b, reading):
                rs.append((0.0 if a < NEAR else a, t.length if t.length - b < NEAR else b, style))
        out.append(rs)
    return out if any(out) else None


def defaults(ps):
    """The pieces the default panels laid, of MIN_CARD m and more. An exact piece of panels within one (data/truth.json
    `trackPieces`: a crossing's 3.5 m between ballast and ballast at Nadrazi Modrany) neither ends it nor counts as what
    laid it: the default's metres either side are judged as they were without it, and only they are laid (`on_edges`).
    As another source's panels it took the photo's ballast off 160 m of track there (#1545). The default's own metres are
    MIN_CARD and more: a sliver beside a long exact piece goes with it, as a short piece goes with its neighbours."""
    return [{**p, "by": {"default": p["by"]["default"]}} for p in ps
            if p["by"].get("default", 0.0) >= SP.MIN_CARD and set(p["by"]) <= {"default", *SP.PINNED}]


def settled(T, styles, truth, root=ROOT, frame=None, log=print):
    """The pieces of track only the default laid (`panels` where no fact, source or rule says) that the readings settle
    (the maintainer, 2026-12-24, #1114): [(piece, its comparison, `to_lay`)]. What a card would offer "as read"
    (tools/style_pieces.py `group`: every style read against the built one read for sure and trusted, the other track of
    a double track seen the same, nothing against an answer of the maintainer) on a piece of MIN_CARD m and more, no metre of
    which anything but the default and an exact piece's panels laid (`defaults`); and not where only the track beside it
    was looked at (`seen_on`)."""
    got = kept(root)
    if got is None:
        return []
    if frame is None:
        from geo import Frame
        frame = Frame()
    reading, table = got[0], got[1]["agreement"]
    ps = defaults(SP.pieces(T, styles))
    ev, out, beside = evidence(T, truth, frame, root, notes=True), [], []
    for p, c in zip(ps, compared(ps, reading)):
        if SP.group(p, c, table, SP.answers_at(p, ev, c)) != "offered":
            continue
        lay = to_lay(p, reading, table)
        (beside if lay is None else out).append((p, c, lay))
    log(f"  read on the orthophoto: {len(out)} of {len(ps)} pieces only the default laid"
        + (f"; {len(beside)} more only on the track beside them, left as they are" if beside else ""))
    return out


def on_edges(T, found, styles):
    """The settled pieces as sections {edge: [[from, to, style, SOURCE], ...]} in metres from its first node, only where
    the edge has no section."""
    out = {}
    for p, _, lay in found:
        for line, parts, runs in zip(p["tracks"], p["parts"], lay):
            z, at = line.length / sum(abs(b - a) for _, a, b in parts), 0.0
            for e, a, b in parts:
                n = abs(b - a) * z
                for s0, s1, style in runs:
                    u, v = max(s0, at), min(s1, at + n)
                    if v - u <= 0.05:
                        continue
                    lo, hi = sorted(a + (b - a) * (s - at) / n for s in (u, v))
                    for x0, x1 in free(lo, hi, styles[e]):
                        out.setdefault(e, []).append([round(x0, 1), round(x1, 1), style, SOURCE])
                at += n
    return out


def free(lo, hi, secs, least=0.5):
    """What of [lo, hi] no section covers, `least` m and more."""
    out, at = [], lo
    for a, b, *_ in sorted(secs):
        if a - at >= least and at < hi:
            out.append((at, min(a, hi)))
        at = max(at, b)
    return out + ([(at, hi)] if hi - at >= least else [])


def calibration(marks, log=print):
    """The confusion table on the maintainer's held-back answers, a sureness a column, and each reading that differs."""
    held = [m for m in marks if not m["teach"]]
    reads = [(r, s) for r in READ for s in SURE]
    log(f"the maintainer's answers against the readings: {len(held)} held back, {len(marks) - len(held)} may have taught the readers")
    log("| answered | " + " | ".join(f"{r}, {s}" for r, s in reads) + " | not seen | from squares |\n|---" + "|---" * (len(reads) + 2) + "|")
    for a in READ + ("paved", "not grass"):
        ms = [m for m in held if m["answer"] == a]
        if ms:
            log(f"| {a} | " + " | ".join(str(sum((m["read"], m["sure"]) == q for m in ms) or "") for q in reads) + f" | {sum(not m['read'] for m in ms) or ''} | {len({m['square'] for m in ms})} |")
    for a, what in (("border", "a change of surface"), ("none", "no change")):
        ms = [m for m in held if m["answer"] == a]
        log(f"{what} answered at {len(ms)} places: read so at {sum(m['read'] == a for m in ms)}, otherwise at {sum(bool(m['read']) and m['read'] != a for m in ms)}")
    for m in marks:
        if m["right"] is False:
            log(f"  {m['id']}: {m['answer']}, read {m['read']} ({m['sure']}){', teaching' if m['teach'] else ''}")


def borders(runs):
    """[(m, style before, style after)] where one of the build's styles was read to give way to another."""
    return [(p[1], p[2], q[2]) for p, q in zip(runs, runs[1:]) if p[2] in READ and q[2] in READ and p[2] != q[2]]


def twice(second, log=print, step=0.5, reach=8.0):
    """A second blind reading against the first: the metres of each style, and the borders both have."""
    m, off, missed = {}, [], 0
    for r in second:
        a, b = r["second"], r["first"]
        at = lambda runs, s: next((q for q in runs if s < q[1]), runs[-1])  # noqa: E731
        for i in range(int(min(a[-1][1], b[-1][1]) / step)):
            p, q = at(a, (i + 0.5) * step), at(b, (i + 0.5) * step)
            if p[2] in READ and q[2] in READ:
                for k in ("all", q[3]):
                    m.setdefault((p[2], k), {}).setdefault(q[2], 0.0)
                    m[p[2], k][q[2]] += step
        for s, p, q in borders(a):
            near = [abs(s - t) for t, u, v in borders(b) if (u, v) == (p, q) and abs(s - t) < reach]
            off += [min(near)] if near else []
            missed += not near
    log(f"{len(second)} rows read twice, the second time without the first reading (both by Claude: how steady a reading is, not how true):")
    for st in READ:
        a, b = m.get((st, "all"), {}), m.get((st, "sure"), {})
        if a:
            log(f"  {st} the second time, {sum(a.values()):.0f} m: the same the first time on {a.get(st, 0) / sum(a.values()):.1%}"
                + (f", {b.get(st, 0) / sum(b.values()):.1%} where that was sure" if b else ""))
    off.sort()
    if off:
        log(f"  {len(off)} borders in both, {off[len(off) // 2]:.1f} m apart in the median, nine in ten within {off[int(0.9 * (len(off) - 1))]:.1f} m; "
            f"{missed} of the second's not in the first")


def placed(answers, reading, frame, log=print):
    """The ends the maintainer placed on the map of an exact piece against the borders read: an end two pieces share
    counts once, and the nearest change of what was read counts, whatever its styles."""
    ends = []
    for a in answers:
        for p in a["between"] if a.get("placed") else ():
            q = tuple(float(v) for v in frame.xy(*p))
            if not any(math.dist(q, e) < 3.0 for e, _ in ends):
                ends.append((q, teaches(*q)))
    got = []
    for q, teach in ends:
        off = [abs(a[1] - ln.project(shapely.Point(q))) for k, ln in enumerate(reading.lines) if k in reading.runs and ln.distance(shapely.Point(q)) < 4.5
               for a, b in zip(reading.runs[k], reading.runs[k][1:]) if a[2] != b[2]]
        got.append((min(off, default=math.inf), teach))
    near = [o for o, _ in got if o <= 5.0]
    log(f"{len(got)} ends the maintainer placed: a read border within 5 m of {len(near)}" + (
        f", the farthest {max(near):.2f} m; {sum(t for o, t in got if o <= 5.0)} of them in squares that may have taught" if near else ""))
    return got


def figures(root=ROOT, log=print):
    """How well the readings read, from the files of the repository alone."""
    from geo import Frame
    with open(os.path.join(root, JUDGED), encoding="utf-8") as f:
        cal = json.load(f)
    right = lambda m: None if not m["read"] else {"paved": m["read"] in PAVED, "not grass": m["read"] != "grass"}.get(  # noqa: E731
        m["answer"], m["read"] == m["answer"])
    calibration([{**m, "right": right(m)} for m in cal["answers"]], log)
    table = tally(cal["answers"])
    for st in READ:
        for sure in SURE:
            r, n, was = record(table, st, sure)
            if n:
                sq = {m["square"] for m in cal["answers"] if not m["teach"] and (m["read"], m["sure"]) == (st, sure) and m["answer"] in READ}
                log(f"read {st} ({sure}): right in {r} of {n}" + (" (else " + ", ".join(f"{k} {v}" for k, v in was.items()) + ")" if was else "")
                    + f", in {len(sq)} squares; {'offered' if trusted(table, st, sure) else 'not offered'} on cards")
    held = [m for m in cal["answers"] if not m["teach"] and "first" in m]
    log(f"{len(cal['again'])} rows were read again after the first reading; it changed {len(held)} held-back answers' readings"
        + "".join(f"; {m['id']} {m['answer']}: {m['first'][0]} ({m['first'][1]}) -> {m['read']} ({m['sure']})" for m in held))
    twice(cal["second"], log)
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        placed(json.load(f)["trackPieces"]["answers"], kept(root)[0], Frame(), log)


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
    ap.add_argument("--amend", metavar="FILE", help="later looks at single tracks (JSON lines, `amend`) into the kept readings")
    ap.add_argument("--answers", help="a folder of review stores, for answers data/truth.json does not hold")
    ap.add_argument("--figures", action="store_true", help="how well the readings read, from the repository's files")
    ap.add_argument("--osm", action="store_true", help="the kept readings against OSM's surface tags")
    ap.add_argument("--check", type=numbers, help="rows, as 203,517: a picture of each with its reading and the built style")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.pictures:
        pictures(a.only, a.fetch)
    elif a.keep:
        keep(a.answers)
    elif a.amend:
        with open(a.amend, encoding="utf-8") as f:
            amend([json.loads(q) for q in f if q.strip()])
    elif a.figures:
        figures()
    elif a.check:
        check(sorted(a.check))
    elif a.osm:
        against_osm(kept()[0])
    else:
        return report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
