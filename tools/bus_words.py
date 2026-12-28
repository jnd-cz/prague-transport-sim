# SPDX-License-Identifier: AGPL-3.0-or-later
"""The painted BUS words along the whole of every bus lane OSM tags on the streets read, on both flights (#556).
PR #1497's question 2: where OSM has a bus lane and a picture shows no word, is the word missing along the lane, or
only from that picture?

    python -P -E tools/bus_words.py --lanes                    # the lanes, each from where its tag begins to where it ends: lanes.json
    python -P -E tools/bus_words.py --lanes --busways          # and the bus roads OSM draws as ways of their own (highway=busway)
    python -P -E tools/bus_words.py --strips [--only 3,7-9]    # each lane cut along its length, April beside August (--fetch asks
                                                               # IPR for a missing tile, one at a time; a refusal ends the run)
    python -P -E tools/bus_words.py --place 12 340 [3.5]       # lane 12 at 340 m along (3.5 m to its right): x, y, lat, lon
    python -P -E tools/bus_words.py --gather read/A-*.json     # the readers' strips as one draft of the words: words.tsv
    python -P -E tools/bus_words.py --table                    # the words found (WORDS) per lane and in all, as Markdown
    python -P -E tools/bus_words.py --places                   # every word of WORDS with its place: x, y in the city's frame, lat, lon
    python -P -E tools/bus_words.py --side 12 340 --name N     # a place on both flights side by side, for a review picture (--span m)

Scratch under reports/bus-words/ (--out). Nothing here is read by a build.

**A lane** is a run of OSM ways that follow each other straight on (TURN_ON) and all carry a bus lane the same way along:
`bus:lanes` / `psv:lanes` with `designated`, `busway[:side]=lane`, as tools/carriageway.py `osm_tags` reads them (the tags
the build makes its bus lanes from), or with --busways a `highway=busway`. It is kept where ON_READ m of it, or half, lie
along a picture of the streets read (tools/street_reading.py's plan), and followed past the read streets to its end. Its
line is OSM's, in the way it is driven: 0 m where the tag begins.

**A strip** (strips/LLL-KK.jpg; LLL-KK.lift.jpg with the shade lifted where DARK_SHARE of it is dark) is CORE m of a lane straightened, MARGIN m of its neighbours at either end, HALF m either
way across, driven up the picture, so a word of this lane stands upright and one of the oncoming lane on its head. Left
the leaf-off flight of 7 and 8 April 2026, right that of 12 and 13 August 2026, both sampled at SCALE px a metre (April's
own 0.05 m; August's is flown at 0.1 m and served at 0.05). The rulers are in m: along from the lane's start, across from
OSM's line, right positive. LEAD m before the tag's first node and after its last are shown too: OSM's nodes are not the
paint's ends.

**The words** (WORDS, docs/research/bus-lane-words-2026-12.tsv) are read by eye from the strips, one row a word and
flight: the lane, `april` or `august`, m along, m across, what (`BUS`, `TAXI`, `BUS TAXI`; `hidden` with `to`: a stretch
where trees, shade, vehicles or works hide the lane; `note`: what else marks the lane; `read`: who read all of the lane's
strips, so a lane with no word has a row too), state (`clear`, `worn`, `part`:
partly under something, `beside`: upright, but in another lane than the tagged one, the tracks or a lane beside, and
`POZOR BUS`, which warns the others). A word
counts for the lane where it stands upright in it (`up` 1) within EDGE m of the tag's ends; the oncoming lane's is `up` 0.

**The table**: per lane its length, the words on each flight, the gap between them, the read pictures of its own road
that lie along it (their line within OWN m of the lane's: a picture of the carriageway beside was read for that road's
lanes) and how many of them show a word (within the picture's own stretch and margin), and one verdict. With
raw/street-reading/readings.json.gz there (it is not in the snapshot yet) the pictures' own readings are set beside:
which had a `bus` strip or a BUS mark where a word stands in view.
"""
import argparse
import csv
import gzip
import json
import math
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import street_reading as S  # noqa: E402
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "reports", "bus-words")
WORDS = os.path.join(ROOT, "docs", "research", "bus-lane-words-2026-12.tsv")
FIELDS = ("lane", "flight", "m", "to", "x", "up", "what", "state", "note")
FLIGHTS = (("april", "leafoff", "7-8 April 2026"), ("august", "summer", "12-13 August 2026"))
CORE, MARGIN = 60.0, 5.0    # m of lane a strip answers for, and shows beyond it at either end
LEAD = 15.0                 # m shown before the tag's first node and after its last
HALF = 12.0                 # m across, either way
SCALE = 20                  # px a metre
TURN_ON = S.TURN_ON         # degrees: a way this straight on past a node carries the lane on
ON_READ = 20.0              # m of a lane along a read picture: it is one of the streets read
BESIDE = S.BESIDE           # m across from a picture's line
IN_VIEW = S.MARGIN          # m beyond a picture's stretch its reader still saw
OWN = 2.5                   # m across: a picture whose own line lies this near the lane's is of the lane's own road
EDGE = 8.0                  # m before a tag's first node and past its last: a word there is still the lane's
SAME_M, SAME_X = 6.0, 2.5   # m along and across: two readings this near are one word
HIDDEN = 0.5                # a lane with no word and this share of it hidden: cannot be seen
REFUSALS = re.compile(r"HTTP Error (401|403|407|429)\b")
YELLOW, CYAN = (255, 225, 0), (0, 230, 240)
DARK, DARK_SHARE = S.DARK, 0.15   # a strip this much in shade has a copy with its dark parts lifted (.lift.jpg)
LIT, GAIN, LIFT_OVER = 105.0, 5.0, 2.0   # of 255, times, m: how `lifted` brings shade up
RULER, GAP, TOP = 44, 56, 62


class Refused(Exception):
    """The provider refused a tile: nothing more is asked of it in this run (AGENTS.md)."""


# ---------------------------------------------------------------------------------------------------------------------
# the lanes

def directed(ways, bus):
    """The lanes' pieces: {(way, d): (first node, last node, points [[x, y]] as driven)}. ways: {id: (nodes, points)};
    bus: {id: the directions (1 along the way, -1 against it) with a bus lane}."""
    out = {}
    for w, ds in bus.items():
        if w not in ways:
            continue
        nodes, p = ways[w]
        p = np.asarray(p, float)
        for d in ds:
            out[(w, d)] = (nodes[0], nodes[-1], p) if d > 0 else (nodes[-1], nodes[0], p[::-1])
    return out


def chained(pieces):
    """[[piece, ...]] in driving order: a piece goes on into the straightest piece that begins at its last node (TURN_ON
    at most, never its own way back), where it is that piece's straightest way in too. The longest chains first."""
    begins, ends = defaultdict(list), defaultdict(list)
    for k, (a, b, _) in pieces.items():
        begins[a].append(k)
        ends[b].append(k)

    def best(k, others, forward):
        got = []
        for o in others:
            if o[0] == k[0]:
                continue
            a, b = (pieces[k][2], pieces[o][2]) if forward else (pieces[o][2], pieces[k][2])
            t = S.bend(a, b)
            if t <= TURN_ON:
                got.append((t, o))
        return min(got, default=(None, None))[1]
    nxt = {}
    for k, (_, b, _) in pieces.items():
        o = best(k, begins[b], True)
        if o is not None and best(o, ends[pieces[o][0]], False) == k:
            nxt[k] = o
    first = set(pieces) - set(nxt.values())
    out, used = [], set()
    for k in sorted(first) + sorted(pieces):   # (the second run: what is left is a ring, begun at its least piece)
        if k in used:
            continue
        run = []
        while k is not None and k not in used:
            used.add(k)
            run.append(k)
            k = nxt.get(k)
        out.append(run)
    return sorted(out, key=lambda r: (-sum(length(pieces[k][2]) for k in r), r))


def length(p):
    return float(np.hypot(*np.diff(np.asarray(p, float), axis=0).T).sum())


def joined(pieces, run):
    """A chain's line: its pieces' points one after another, a shared node once."""
    p = pieces[run[0]][2]
    for k in run[1:]:
        p = np.concatenate([p, pieces[k][2][1:]])
    return p


def along(line, pts, half=BESIDE):
    """Where points lie by a line: (m along it, m to its right, whether beside it: within its ends and `half` m)."""
    p = np.asarray(line, float)
    a, d = p[:-1], np.diff(p, axis=0)
    ln = np.maximum((d ** 2).sum(axis=1), 1e-12)
    cum = np.concatenate([[0], np.cumsum(np.sqrt(ln))])
    v = np.asarray(pts, float)[:, None] - a[None]
    t = (v * d[None]).sum(axis=2) / ln
    c = np.clip(t, 0, 1)
    off = v - c[..., None] * d[None]
    near = np.hypot(off[..., 0], off[..., 1])
    k = near.argmin(axis=1)
    r = np.arange(len(k))
    right = np.sign(off[r, k, 0] * d[k, 1] - off[r, k, 1] * d[k, 0])
    end = ((k == 0) & (t[r, k] < -1e-6)) | ((k == len(d) - 1) & (t[r, k] > 1 + 1e-6))
    return cum[k] + c[r, k] * np.sqrt(ln[k]), near[r, k] * right, (near[r, k] <= half) & ~end


def shown(line, pictures, boxes=None):
    """The read pictures along a lane's line: [{"n", "from", "to" (m of the lane its stretch covers), "way" (1: read the way
    the lane is driven, -1 against it), "x" (m the picture's own line lies right of the lane's)}], in the lane's order."""
    line = np.asarray(line, float)
    lo, hi = line.min(axis=0) - BESIDE, line.max(axis=0) + BESIDE
    boxes = boxes or [(np.min(p["line"], axis=0), np.max(p["line"], axis=0)) for p in pictures]
    out = []
    for p, (u, v) in zip(pictures, boxes):
        if not ((u <= hi).all() and (v >= lo).all()):
            continue
        q = np.asarray(p["line"], float)
        s, x, ok = along(line, q)
        ok &= S.along(line, q)
        if ok.sum() < 2 or s[ok].max() - s[ok].min() < 2 * S.STEP:
            continue
        i, j = np.flatnonzero(ok)[[0, -1]]
        out.append({"n": p["n"], "from": round(float(s[ok].min()), 1), "to": round(float(s[ok].max()), 1),
                    "way": 1 if s[j] >= s[i] else -1, "x": round(float(np.median(x[ok])), 1)})
    return sorted(out, key=lambda r: (r["from"], r["n"]))


def bus_ways(frame, busways=False):
    """OSM's ways with a bus lane, by tools/carriageway.py's reading of OSM's own tags (without the facts of
    data/truth.json over them, so a lane a fact takes away stays in this record under its number): ({way: (nodes,
    points)}, {way: its directions}, {way: tags}); with `busways` the bus roads of their own too (both ways, or the one way)."""
    import carriageway
    import osm_local
    tagged = {w: sorted(r["bus"]) for w, r in carriageway.osm_tags(frame, facts={})[0].items() if "bus" in r}
    ways, tags = {}, {}
    for w in osm_local.ways(lambda t: "highway" in t and (t["highway"] == "busway" or any(k.startswith(("busway", "bus:lanes", "psv:lanes")) for k in t))):
        t = w["tags"]
        if w["id"] not in tagged:
            if not busways or t["highway"] != "busway":
                continue
            tagged[w["id"]] = [1] if t.get("oneway") in ("yes", "1", "true") else [1, -1]
        g = w["geometry"]
        x, y = frame.xy(np.asarray([p["lat"] for p in g]), np.asarray([p["lon"] for p in g]))
        ways[w["id"]] = (w["nodes"], np.stack([x, y], axis=1))
        tags[w["id"]] = t
    return ways, {w: d for w, d in tagged.items() if w in ways}, tags


def lanes_of(ways, bus, tags, pictures, frame=None):
    """The lanes on the streets read: [{"n", "id", "name", "kind", "ways", "length", "line", "read" m of it along a picture,
    "pictures": `shown`, "tags"}], by name and place."""
    pieces = directed(ways, bus)
    boxes = [(np.min(p["line"], axis=0), np.max(p["line"], axis=0)) for p in pictures]
    out = []
    own = lambda k: tags.get(k[0], {}).get("highway") == "busway"   # noqa: E731  (a bus road is no lane's next way)
    for run in [r for kind in (False, True) for r in chained({k: v for k, v in pieces.items() if own(k) == kind})]:
        line, total = S.evenly(joined(pieces, run))
        pics = shown(line, pictures, boxes)
        read = merged([(p["from"], p["to"]) for p in pics], total)
        if read < min(ON_READ, total / 2):
            continue
        t = [tags.get(k[0], {}) for k in run]
        names = [n for n, _ in Counter(x.get("name") for x in t if x.get("name")).most_common()]
        said = sorted({f"{k}={v}" for x in t for k, v in x.items() if k.startswith(("bus:lanes", "psv:lanes", "busway", "taxi:lanes"))})
        rec = {"id": f"w{run[0][0]}{'+' if run[0][1] > 0 else '-'}", "name": " / ".join(names) or "(no name)",
               "kind": "busway" if all(x.get("highway") == "busway" for x in t) else "lane",
               "ways": [[w, d] for w, d in run], "length": round(total, 1), "read": round(read, 1),
               "line": np.round(line, 2).tolist(), "pictures": pics, "tags": said}
        if frame is not None:
            for key, at in (("from", line[0]), ("end", line[-1])):
                lat, lon = frame.ll(at[0], at[1])
                rec[key] = [round(float(lat), 6), round(float(lon), 6)]
        out.append(rec)
    out.sort(key=lambda r: (r["kind"] != "lane", r["name"], r["line"][0]))
    for n, r in enumerate(out, 1):
        r["n"] = n
    return out


def plan(out=OUT, log=print):
    """The plan of the streets read: the readers' own where it is unpacked, else made again (the same 3,911 pictures)."""
    for p in (os.path.join(S.OUT, "plan.json"), os.path.join(out, "plan.json")):
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
    doc = S.plan(log)
    os.makedirs(out, exist_ok=True)
    with replacing(os.path.join(out, "plan.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
    return doc


# ---------------------------------------------------------------------------------------------------------------------
# the strips

def windows(total):
    """A lane's strips as (from, to) m along it, margins in: CORE m each, from LEAD before its start to LEAD past its end."""
    k = max(1, int(math.ceil((total + 2 * LEAD) / CORE)))
    return [(-LEAD + i * CORE - MARGIN, -LEAD + (i + 1) * CORE + MARGIN) for i in range(k)]


def cut(photo, line, a, b, half=HALF):
    """The lane from a to b m along, straightened and driven up the picture: uint8 [rows, columns, 3]; None where a tile is
    missing."""
    w, h = int(round(2 * half * SCALE)), int(round((b - a) * SCALE))
    c, r = np.meshgrid((np.arange(w) + 0.5) / SCALE - half, b - (np.arange(h) + 0.5) / SCALE)
    got = photo.at(*S.frame(line, r, c))
    return None if got is None else np.clip(got, 0, 255).astype(np.uint8)


def lifted(img):
    """The shade brought up to the lit road's grey, the lit parts as they are: each pixel by what LIT is of the brightness
    around it (LIFT_OVER m), GAIN at most. Paint in shade keeps its share over the asphalt, which is what a reader needs."""
    from PIL import Image, ImageFilter
    grey = Image.fromarray(img.mean(axis=2).astype(np.uint8)).filter(ImageFilter.BoxBlur(LIFT_OVER * SCALE))
    gain = np.clip(LIT / np.maximum(np.asarray(grey, np.float32), 1.0), 1.0, GAIN)
    return np.clip(img * gain[..., None], 0, 255).astype(np.uint8)


def sheet(parts, lane, a, b, title):
    """The flights' cuts of one stretch side by side with their rulers: a PIL image. parts: [(label, array or None)]."""
    from PIL import Image, ImageDraw

    import lane_reading
    h, w = next(p.shape[:2] for _, p in parts if p is not None)
    im = Image.new("RGB", (RULER + len(parts) * w + (len(parts) - 1) * GAP + RULER, TOP + h + 8), (20, 20, 20))
    d = ImageDraw.Draw(im)
    f, small = lane_reading.font(15), lane_reading.font(13)
    d.text((4, 3), title, fill=YELLOW, font=f)
    Y = lambda m: TOP + (b - m) * SCALE   # noqa: E731
    for i, (label, part) in enumerate(parts):
        x0 = RULER + i * (w + GAP)
        if part is None:
            d.text((x0 + 8, TOP + 8), f"{label}: a tile is missing", fill=YELLOW, font=f)
        else:
            im.paste(Image.fromarray(part), (x0, TOP))
        d.text((x0 + 4, 21), label, fill=CYAN, font=small)
        for m in range(-int(HALF), int(HALF) + 1, 2):
            x = x0 + (m + HALF) * SCALE
            d.line((x, TOP - (9 if m % 4 == 0 else 5), x, TOP), fill=YELLOW, width=1)
            if m % 4 == 0 and abs(m) < HALF:
                d.text((x - 6, TOP - 23), f"{m}", fill=YELLOW, font=small)
        for m in range(int(math.ceil(a / 5)) * 5, int(b) + 1, 5):
            y, big = Y(m), m % 10 == 0
            for xa, xb in ((x0 - (10 if big else 5), x0), (x0 + w, x0 + w + (10 if big else 5))):
                d.line((xa, y, xb, y), fill=YELLOW if 0 <= m <= lane["length"] else CYAN, width=2 if big else 1)
            if big:
                d.text((x0 - RULER + 2 if i == 0 else x0 - GAP + 14, y - 8), f"{m}", fill=YELLOW if 0 <= m <= lane["length"] else CYAN, font=small)
    return im


def careful(msg):
    """lane_marks' log: a provider's refusal ends the run, where its Photo only writes it down and asks again."""
    if REFUSALS.search(msg):
        raise Refused(msg)
    print(msg)


def photos(fetch=False):
    import lane_marks
    return [(name, lane_marks.Photo(flight=flight, fetch=fetch, log=careful)) for name, flight, _ in FLIGHTS]


def strips(lanes, only=None, fetch=False, out=OUT, log=print):
    """The strips of the lanes (`only`: their numbers): strips/LLL-KK.jpg, and strips.json, what each shows."""
    import lane_marks
    stop = (Refused, getattr(lane_marks, "Refused", Refused))
    ph = photos(fetch)
    os.makedirs(os.path.join(out, "strips"), exist_ok=True)
    index, missing = [], []
    try:
        for lane in lanes:
            if only and lane["n"] not in only:
                continue
            for k, (a, b) in enumerate(windows(lane["length"]), 1):
                name = f"{lane['n']:03d}-{k:02d}.jpg"
                parts = [(f"{label}, {days}", cut(p, lane["line"], a, b)) for (label, _, days), (_, p) in zip(FLIGHTS, ph)]
                if all(p is None for _, p in parts):
                    missing.append(name)
                    continue
                missing += [f"{name} ({label})" for label, p in parts if p is None]
                title = f"lane {lane['n']}  strip {k}  {lane['name']}  {a + MARGIN:.0f} to {b - MARGIN:.0f} m of {lane['length']:.0f} m  driven up"
                sheet(parts, lane, a, b, title).save(os.path.join(out, "strips", name), quality=92, subsampling=0)
                index.append({"file": name, "lane": lane["n"], "from": a, "to": b})
                if any(p is not None and (p.mean(axis=2) < DARK).mean() > DARK_SHARE for _, p in parts):
                    dim = [(label, None if p is None else lifted(p)) for label, p in parts]
                    sheet(dim, lane, a, b, title + "  (shade lifted)").save(os.path.join(out, "strips", name[:-4] + ".lift.jpg"), quality=92, subsampling=0)
                    index[-1]["lift"] = name[:-4] + ".lift.jpg"
    except stop as err:
        log(f"bus_words: the service refused, nothing more is asked: {err}")
        return 1
    finally:
        log(f"{len(index)} strips in {os.path.join(out, 'strips')}; tiles asked of the service: " + ", ".join(f"{n} {p.asked}" for n, p in ph)
            + (f"; a tile missing at {len(missing)}: {missing[:6]} (--fetch)" if missing else ""))
    at, cut_now = os.path.join(out, "strips.json"), {r["lane"] for r in index}
    if os.path.exists(at):     # (the other lanes' strips stay listed)
        with open(at, encoding="utf-8") as f:
            index = sorted([r for r in json.load(f) if r["lane"] not in cut_now] + index, key=lambda r: r["file"])
    with replacing(at, "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, indent=0)
    return 0


def side_by_side(lane, m, x=0.0, half_along=18.0, half=HALF, fetch=False, note=""):
    """A place of a lane on both flights, for a review picture: a PIL image, or None where a tile is missing."""
    parts = [(f"{label}, {days}", cut(p, lane["line"], m - half_along, m + half_along, half)) for (label, _, days), (_, p) in zip(FLIGHTS, photos(fetch))]
    if any(p is None for _, p in parts):
        return None
    parts = [(label + ", shade lifted" if dark else label, lifted(p) if dark else p)
             for label, p in parts for dark in [(p.mean(axis=2) < DARK).mean() > DARK_SHARE]]
    return sheet(parts, lane, m - half_along, m + half_along, f"lane {lane['n']}  {lane['name']}  at {m:.0f} m of {lane['length']:.0f} m  {note}")


def place(lane, m, x=0.0, frame=None):
    """A lane's m along and x to its right in the city's frame and on the globe: (x, y, lat, lon)."""
    px, py = S.frame(lane["line"], np.asarray([m], float), np.asarray([x], float))
    if frame is None:
        from geo import Frame
        frame = Frame()
    lat, lon = frame.ll(px, py)
    return float(px[0]), float(py[0]), float(np.ravel(lat)[0]), float(np.ravel(lon)[0])


def places(lanes, found, frame=None):
    """Every BUS and TAXI word found with its place: [(lane's No., street, flight, m, x across, up, what, state, x, y, lat, lon)]."""
    if frame is None:
        from geo import Frame
        frame = Frame()
    out = []
    for lane in lanes:
        for r in found.get(lane["id"], []):
            if r["what"] not in ("hidden", "note", "read"):
                px, py, lat, lon = place(lane, r["m"], r["x"] or 0.0, frame)
                out.append((lane["n"], lane["name"], r["flight"], r["m"], r["x"], int(r["up"]), r["what"], r["state"],
                            round(px, 1), round(py, 1), round(lat, 6), round(lon, 6)))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the words and the table

def words(path=WORDS):
    """The rows read: {lane id: [{"flight", "m", "to", "x", "up", "what", "state", "note"}]}."""
    out = defaultdict(list)
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader((ln for ln in f if not ln.startswith("#")), delimiter="\t"):
            if r["flight"] not in [n for n, *_ in FLIGHTS] + [""]:
                raise SystemExit(f"bus_words: {path}: a flight {r['flight']!r}")
            num = lambda v: float(v) if v not in ("", None) else None   # noqa: E731
            out[r["lane"]].append({**r, "m": num(r["m"]), "to": num(r["to"]), "x": num(r["x"]), "up": r["up"] != "0"})
    return dict(out)


def gathered(reads, lanes, index):
    """The readers' strips as the words' rows: a word two strips or two readers have (SAME_M along, SAME_X across, one
    flight, one way up) is one row, at their mean, with who saw it in its note; hidden stretches and notes as they are.
    reads: {reader: [{"file", "words": [{"flight", "m", "x", "up", "what", "state"}], "hidden": [{"flight", "from", "to",
    "by"}], "note"}]}; index: strips.json."""
    of = {r["file"][:-4]: r for r in index}
    ids = {r["n"]: r["id"] for r in lanes}
    marks, rest, by = defaultdict(list), [], defaultdict(lambda: defaultdict(set))
    for who, strips_read in sorted(reads.items()):
        for s in strips_read:
            name = s["file"].replace(".lift", "").replace(".jpg", "")
            if name not in of:
                raise SystemExit(f"bus_words: reader {who} read {s['file']!r}, which is no strip")
            lane, a, b = ids[of[name]["lane"]], of[name]["from"], of[name]["to"]
            by[lane][who].add(name)
            for w in s.get("words", ()):
                if not any(t in w["what"].upper() for t in ("BUS", "TAXI")):
                    continue     # (P+R, POZOR TRAM, a school's name: not a bus lane's word)
                if w["flight"] not in [n for n, *_ in FLIGHTS] or not a - 1 <= w["m"] <= b + 1 or abs(w["x"]) > HALF + 1:
                    raise SystemExit(f"bus_words: reader {who}, {s['file']}: a word {w} outside the strip")
                group = marks[(lane, w["flight"], bool(w.get("up", 1)), "BUS" in w["what"].upper())]
                k = next((k for k in group if abs(k["m"][0] - w["m"]) <= SAME_M and abs(k["x"][0] - w["x"]) <= SAME_X), None)
                if k is None:
                    k = {"m": [], "x": [], "what": w["what"].upper(), "state": w.get("state", "clear"), "who": set(), "unsure": set()}
                    group.append(k)
                k["m"].append(w["m"])
                k["x"].append(w["x"])
                k["who"].add(who)
                if not w.get("sure", 1):
                    k["unsure"].add(who)
                if len(k["m"]) > 1:
                    if len(w["what"]) > len(k["what"]):
                        k["what"] = w["what"].upper()
                    k["state"] = max(k["state"], w.get("state", "clear"), key=("clear", "worn", "part").index)
            for h in s.get("hidden", ()):
                rest.append({"lane": lane, "flight": h["flight"], "m": max(a, h["from"]), "to": min(b, h["to"]), "x": "", "up": "", "what": "hidden",
                             "state": "", "note": f"{h.get('by', '')} ({who})"})
    rows = list(rest)
    every = Counter(r["lane"] for r in index)
    for lane_n, lane in ids.items():     # (who read the whole lane: a lane with no row else was read too)
        whole = sorted(who for who, names in by[lane].items() if len(names) == every[lane_n])
        if whole:
            rows.append({"lane": lane, "flight": "", "m": 0, "to": "", "x": "", "up": "", "what": "read", "state": "", "note": "all strips by " + "+".join(whole)})
    for (lane, flight, up, _), group in marks.items():
        for k in group:
            rows.append({"lane": lane, "flight": flight, "m": round(statistics.mean(k["m"])), "to": "", "x": round(statistics.mean(k["x"]), 1),
                         "up": int(up), "what": k["what"], "state": k["state"],
                         "note": "read by " + "+".join(sorted(k["who"])) + (", unsure " + "+".join(sorted(k["unsure"])) if k["unsure"] else "")})
    order = {r["id"]: r["n"] for r in lanes}
    return sorted(rows, key=lambda r: (order[r["lane"]], r["what"] != "read", r["flight"], r["what"] == "hidden", r["m"]))


def written(rows, path):
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(FIELDS) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(k, "")) for k in FIELDS) + "\n")


def is_word(r, flight=None, total=None):
    """A BUS of the lane itself: upright, not in a lane beside (`beside`), within EDGE m of the tag's ends."""
    return "BUS" in r["what"] and r["up"] and r["state"] != "beside" and (flight is None or r["flight"] == flight) \
        and (total is None or -EDGE <= r["m"] <= total + EDGE)


def merged(spans, total):
    """m of a lane under the spans [(from, to)], each counted once and held to the lane."""
    got, end = 0.0, 0.0
    for a, b in sorted((max(0.0, a), min(total, b)) for a, b in spans):
        if b > max(a, end):
            got += b - max(a, end)
            end = b
    return got


def readings(path=None):
    """{picture: its record} of the streets' readings, {} where the file is not there."""
    path = path or S.RAW
    if not os.path.exists(path):
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return {p["n"]: p for p in json.load(f)["pictures"]}


def read_bus(rec, pic):
    """What a picture's reading has of a lane's bus lane: (a `bus` strip driven the lane's way, a BUS mark for it)."""
    way = pic["way"]
    strip = any(s[0] == "bus" and s[1] in (way, 0) for _, row, *_ in rec.get("rows") or rec.get("then") or () for s in row)
    mark = any(m[0] == "word" and "BUS" in m[1].upper() and m[6] in (way, 0) for m, _ in rec.get("marks", ()))
    return strip, mark


def judged(lane, rows, read=None):
    """One lane's line of the table: its words by flight, their gaps, the pictures along it and the verdict. The pictures
    were read on April's flight, so a picture holds a word where April has one within its stretch and IN_VIEW m beyond:
    `held`; `faint` those of them whose only word is worn to a ghost. Only the pictures of the lane's own road count
    (OWN): one of the carriageway beside, or of the road beside a bus road on the tracks, was read for that road's lanes
    (`beside`, and `seen` those of them with the lane's April word in their stretch)."""
    total = lane["length"]
    mine = {n: sorted((r["m"], r["state"]) for r in rows if is_word(r, n, total)) for n, *_ in FLIGHTS}
    at = {n: [m for m, _ in v] for n, v in mine.items()}
    hid = {n: merged([(r["m"], r["to"]) for r in rows if r["what"] == "hidden" and r["flight"] == n], total) for n, *_ in FLIGHTS}
    every = sorted(set(at["april"]) | {m for m in at["august"] if all(abs(m - o) > SAME_M + 2 for o in at["april"])})
    gaps = [b - a for a, b in zip(every, every[1:])]
    pics, held, faint, missed, known = [p for p in lane["pictures"] if abs(p["x"]) <= OWN], [], [], [], 0
    beside = [p for p in lane["pictures"] if abs(p["x"]) > OWN]
    within = lambda p: [st for m, st in mine["april"] if p["from"] - IN_VIEW <= m <= p["to"] + IN_VIEW]   # noqa: E731
    seen = [p["n"] for p in beside if within(p)]
    for p in pics:
        inside = within(p)
        if inside:
            held.append(p["n"])
            if all(st == "worn" for st in inside):
                faint.append(p["n"])
        if read and p["n"] in read:
            known += 1
            strip, mark = read_bus(read[p["n"]], p)
            if inside and not strip and not mark:
                missed.append(p["n"])
    if every:
        verdict = "words on both flights" if at["april"] and at["august"] else "words in August only" if at["august"] else "words in April only"
        if pics:
            verdict += f"; {len(pics) - len(held)} of {len(pics)} read pictures show none"
        if missed:
            verdict += f"; in view and not read at {len(missed)} of {len(held)}"
    elif min(hid.values()) >= HIDDEN * total:
        verdict = "cannot be seen"
    else:
        verdict = "no word on either flight"
    return {"lane": lane, "at": at, "hidden": hid, "every": every, "gaps": gaps, "pictures": len(pics), "held": held, "faint": faint,
            "beside": len(beside), "seen": seen, "missed": missed, "known": known, "verdict": verdict,
            "notes": [r["note"] for r in rows if r["what"] == "note" and r["note"]]}


def table(lanes, found, read=None, kind=None):
    """The table as Markdown lines, and the totals: ([line], Counter). kind: `lane` or `busway` alone."""
    out = ["| No. | Street, OSM ways | m | BUS April | BUS August | gap m | read pictures of its road | with a word in view (only a worn one) | verdict |",
           "|---:|---|---:|---:|---:|---|---:|---:|---|"]
    n = Counter()
    for lane in lanes:
        if kind and lane["kind"] != kind:
            continue
        if lane["id"] not in found:
            n["lanes not read"] += 1
            continue
        j = judged(lane, found[lane["id"]], read)
        gap = "" if not j["gaps"] else f"{statistics.median(j['gaps']):.0f} ({min(j['gaps']):.0f}-{max(j['gaps']):.0f})"
        ways = ", ".join(str(w) for w, _ in lane["ways"][:2]) + (f" and {len(lane['ways']) - 2} more" if len(lane["ways"]) > 2 else "")
        name = lane["name"] if lane["name"] != "(no name)" or "from" not in lane else "at {:.5f}, {:.5f}".format(*lane["from"])
        out.append(f"| {lane['n']} | {name} ({ways}) | {lane['length']:.0f} | {len(j['at']['april'])} | {len(j['at']['august'])} | {gap} | "
                   f"{j['pictures']} | {len(j['held'])} ({len(j['faint'])}) | {j['verdict']}{'. ' + ' '.join(j['notes']) if j['notes'] else ''} |")
        n["lanes"] += 1
        n["m"] += lane["length"]
        n[j["verdict"].split(";")[0]] += 1
        n["read pictures along the lanes"] += j["pictures"]
        n["of them with an April word in view"] += len(j["held"])
        n["of those with only a worn one"] += len(j["faint"])
        if j["at"]["april"]:
            n["read pictures along lanes with a word in April"] += j["pictures"]
            n["of them with none in view"] += j["pictures"] - len(j["held"])
        n["pictures of a road beside"] += j["beside"]
        n["of them with the lane's April word in their stretch"] += len(j["seen"])
        n["BUS words in April"] += len(j["at"]["april"])
        n["BUS words in August"] += len(j["at"]["august"])
        n["pictures whose readings are here"] += j["known"]
        n["a word in view and not read"] += len(j["missed"])
    return out, n


# ---------------------------------------------------------------------------------------------------------------------

def load(out=OUT):
    p = os.path.join(out, "lanes.json")
    if not os.path.exists(p):
        raise SystemExit(f"bus_words: no {p}: --lanes first")
    with open(p, encoding="utf-8") as f:
        return json.load(f)["lanes"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--lanes", action="store_true")
    ap.add_argument("--busways", action="store_true", help="with --lanes: the bus roads of their own too")
    ap.add_argument("--strips", action="store_true")
    ap.add_argument("--only", metavar="N,N-M")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--place", nargs="+", type=float, metavar=("LANE", "M"))
    ap.add_argument("--side", nargs="+", type=float, metavar=("LANE", "M"))
    ap.add_argument("--name", default="side", help="with --side: the picture's name under --out")
    ap.add_argument("--span", type=float, default=36.0, help="with --side: m of lane shown")
    ap.add_argument("--gather", nargs="+", metavar="FILE", help="readers' files ({reader, read: [...]}) as one draft of the words: words.tsv under --out")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--places", action="store_true", help="every word found with x, y, lat, lon, as TSV")
    ap.add_argument("--words", default=WORDS)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    if a.lanes:
        from geo import Frame
        frame = Frame()
        doc = plan(a.out)
        ways, bus, tags = bus_ways(frame, a.busways)
        got = lanes_of(ways, bus, tags, doc["pictures"], frame)
        os.makedirs(a.out, exist_ok=True)
        with replacing(os.path.join(a.out, "lanes.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"issue": 556, "roads": doc.get("roads"), "lanes": got}, f, ensure_ascii=False, separators=(",", ":"))
        by = Counter(r["kind"] for r in got)
        print(f"{len(bus)} OSM ways with a bus lane; on the streets read: " + ", ".join(
            f"{v} {k}s, {sum(r['length'] for r in got if r['kind'] == k) / 1000:.1f} km ({sum(r['read'] for r in got if r['kind'] == k) / 1000:.1f} km along a picture)"
            for k, v in by.items()) + f"; {sum(len(windows(r['length'])) for r in got)} strips")
        for r in got:
            print(f"{r['n']:3d} {r['kind']:6s} {r['length']:7.0f} m  {len(r['pictures']):3d} pictures  {r['id']:14s} {r['name']}")
        return 0
    if a.strips:
        return strips(load(a.out), S.ranged(a.only) if a.only else None, a.fetch, a.out)
    if a.place or a.side:
        v = a.place or a.side
        lane = next((r for r in load(a.out) if r["n"] == int(v[0])), None)
        if lane is None or len(v) < 2:
            raise SystemExit("bus_words: --place LANE M [X]")
        m, x = v[1], v[2] if len(v) > 2 else 0.0
        px, py, lat, lon = place(lane, m, x)
        print(f"lane {lane['n']} {lane['name']} at {m:.0f} m, {x:+.1f} m: x {px:.1f}, y {py:.1f}; {lat:.6f}, {lon:.6f}")
        if a.side:
            im = side_by_side(lane, m, x, half_along=a.span / 2, fetch=a.fetch, note=f"{lat:.6f}, {lon:.6f}")
            if im is None:
                raise SystemExit("bus_words: a tile is missing (--fetch)")
            im.save(os.path.join(a.out, f"{a.name}.jpg"), quality=92, subsampling=0)
            print(os.path.join(a.out, f"{a.name}.jpg"))
        return 0
    if a.gather:
        reads = defaultdict(list)
        for p in a.gather:
            with open(p, encoding="utf-8") as f:
                doc = json.load(f)
            reads[doc["reader"]] += doc["read"]
        with open(os.path.join(a.out, "strips.json"), encoding="utf-8") as f:
            index = json.load(f)
        rows = gathered(reads, load(a.out), index)
        written(rows, os.path.join(a.out, "words.tsv"))
        print(f"{sum('BUS' in r['what'] for r in rows)} BUS words, {sum(r['what'] == 'hidden' for r in rows)} hidden stretches of {len(reads)} readers in {os.path.join(a.out, 'words.tsv')}")
        return 0
    if a.places:
        print("\t".join(("No.", "street", "flight", "m", "across", "up", "what", "state", "x", "y", "lat", "lon")))
        for t in places(load(a.out), words(a.words)):
            print("\t".join([str(v) if not isinstance(v, float) else f"{v:g}" for v in t[:8]] + [f"{v:.1f}" for v in t[8:10]] + [f"{v:.6f}" for v in t[10:]]))
        return 0
    if a.table:
        for kind in ("lane", "busway"):
            lines, n = table(load(a.out), words(a.words), readings(), kind)
            if n["lanes"]:
                print(f"{kind}s\n\n" + "\n".join(lines) + "\n\n" + "\n".join(f"{v:g} {k}" for k, v in n.items()) + "\n")
        return 0
    ap.print_usage()
    return 2


if __name__ == "__main__":
    sys.exit(main())
