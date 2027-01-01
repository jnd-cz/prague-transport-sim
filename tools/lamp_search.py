# SPDX-License-Identifier: AGPL-3.0-or-later
"""Street lamps the archive lacks, looked for on IPR Praha's orthophotos of April and August 2026 (#1542; the maintainer, 30 December 2026).

    python -P -E tools/lamp_search.py --plan                             # the windows and the sheets -> reports/lamp-search/plan.json
    python -P -E tools/lamp_search.py --tiles --ask --batches 1-4        # the photo's tiles they lack, one at a time
    python -P -E tools/lamp_search.py --sheets --batches 1-4             # draw them, and each reader's task
    python -P -E tools/lamp_search.py --check reports/lamp-search/read/A-0001.json
    python -P -E tools/lamp_search.py --third --ask                      # sheets and tasks of a third reading where the first two differ
    python -P -E tools/lamp_search.py --pair                             # the readings of each window -> found.json, and the readers' score; with --batches the score of these alone
    python -P -E tools/lamp_search.py --final FILE                       # the last blind reader's words on the finds marked `low` -> final.json
    python -P -E tools/lamp_search.py --gather                           # the finds and the readers' own files -> raw/lamp-search/

tools/lamp_reading.py asks of each lamp of the archive whether it stands. This one looks where the archive has none. **A window** is SIDE m square, north up,
on both flights beside each other; lamps known to stand are ringed, and the reader (docs/research/lamp-search.md) marks the foot of every other one.
**The sets**, in the order they are read:

| set | the windows |
|---|---|
| pilot | round lamps read as standing, their rings left out: how many does a reader find? |
| lit, street, path | OSM's streets tagged `lit=yes`, its other streets, its lit paths, within REACH m of a track, where no lamp of the archive stands within GAP m for LEAST m |
| rebuilt | streets where three lamps or more within 50 m went, and they are two fifths of those there |
| osm | OSM's own lamps with none of the archive within FAR m |

HIDDEN windows of the pilot's kind are mixed into every batch, so each reader is measured. **A find counts** when two readings put a foot within NEAR m of each
other and no lamp of the archive is within CLOSE m, those gone for both of tools/lamp_reading.py's readers left out: both readers', one of them surer than `low`; or, where one reader alone has it or both doubt, a third reader's on
tools/lamp_reading.py's closer sheets with 2024 beside. A find at a pole of the overhead line, or one a reader calls a mast without telling its form, counts only where that third reader makes out the luminaire. `found.json` has its place in the city frame, what it hangs on, form, family, height, the window and the
flights it was read from, and every reader's words. What stays open is in `single` and is not built.
**The finds marked `low`** had one more blind reader (#1656, `--final`): `final` is its word. `lamp` counts, at that reader's foot; the others are in `single` (`refused`, `open`,
`no tiles`), and so are low posts no light was seen on. A lamp that reader saw beside a gone one, where another reader's foot is too, is a find of the set `beside`.
"""
import argparse
import glob
import gzip
import hashlib
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import date

import numpy as np
import shapely
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import lamp_reading as L  # noqa: E402
import support_reading as SR  # noqa: E402
from atomic import replacing  # noqa: E402

OUT = os.path.join(SR.ROOT, "reports", "lamp-search")
RAW = os.path.join(SR.ROOT, "raw", "lamp-search")
SIDE, SCALE = 36.0, 14       # m of a window, px a metre (April's photo has 14)
STEP = 30.0                  # m of a street a window takes: its neighbours overlap by the rest
ACROSS, DOWN, SHEETS = 2, 2, 12     # windows a sheet, sheets a batch
HIDDEN = 3                   # windows a batch whose known lamps are not ringed
PILOT = 96                   # ... of the pilot
REACH = 600.0                # m from a track (the game draws lamps to about 560)
GAP, LEAST = 30.0, 60.0      # m
FAR = 10.0                   # m
NEAR = 1.5                   # m between the feet two readers give one lamp
KNOWN = 2.5                  # m from a known lamp: found
CLOSE = 4.0                  # m from a lamp of the archive: that one, its foot read wrong (two of the pilot's, 2.6 and 3.3 m off)
SAME = 2.0                   # m: one lamp found from two windows
POLE = 2.0                   # m from a pole of the overhead line: maybe only that
FLIGHTS = {"apr": date(2026, 4, 7), "aug": date(2026, 8, 12)}
STREETS = {"primary", "secondary", "tertiary", "residential", "living_street", "unclassified", "pedestrian", "primary_link", "secondary_link", "tertiary_link"}
PATHS = {"footway", "path", "cycleway", "steps", "service"}
SETS = ("pilot", "lit", "street", "path", "rebuilt", "osm")
HANGS = ("column", "mast", "wall", "span", "?")
GROUNDS = ("street", "path", "yard", "rail", "?")
FORMS = ("arm", "top", "two", "more", "?")
FAMILIES = ("street", "park", "historic", "stop", "other", "?")
SURE = ("high", "medium", "low")
SEEN = ("foot", "shadow", "lean")
READERS = ("A", "B")
YELLOW, CYAN, WHITE = (255, 225, 0), (0, 220, 255), (235, 235, 235)


# ---------------------------------------------------------------------------------------------------------------------
# the windows

def cover(points, side=SIDE, step=STEP):
    """Middles of windows that hold every point at least (side - step) / 2 m inside, few of them."""
    pts, out = np.asarray(points, float).reshape(-1, 2), []
    if not len(pts):
        return out
    tree, left, half = cKDTree(pts), np.ones(len(pts), bool), step / 2
    for i in range(len(pts)):
        if not left[i]:
            continue
        near = np.array([k for k in tree.query_ball_point(pts[i], step) if left[k]])
        c = pts[i] + np.clip(pts[near].mean(0) - pts[i], -half + 1, half - 1)
        inside = np.array(tree.query_ball_point(c, step))
        left[inside[np.abs(pts[inside] - c).max(1) <= half]] = False
        left[i] = False
        out.append((round(float(c[0]), 1), round(float(c[1]), 1)))
    return out


def standing(rows, points):
    """(the feet of the lamps known to stand, all the archive's places but those read as gone) from the lamps read and the archive's points once each."""
    word, feet, places = {r["id"]: r for r in rows}, [], []
    for p in points:
        r = word.get(p["id"])
        if r is None:
            places.append(p["at"])
        elif r["stands"] == "none" or "is" in r:
            continue
        else:
            places.append(r.get("foot") or p["at"])
            if r["stands"] != "?" and r.get("sure") in ("high", "medium"):
                feet.append(places[-1])
    return feet, places


def bare(lines, points, tracks):
    """{set: [(x, y, source)]}: places each 5 m along the `lines` [(set, line, source)] in runs of LEAST m and more with no lamp within GAP m."""
    tree, got = cKDTree(np.asarray(points, float)), []
    for k, line, source in lines:
        q = shapely.get_coordinates(shapely.line_interpolate_point(line, np.arange(2.5, line.length, 5.0)))
        if len(q):
            ok = (tree.query(q)[0] > GAP) & (shapely.distance(shapely.points(q), tracks) <= REACH)
            got += [(*map(float, p), k, source) for p in q[ok]]
    if not got:
        return {}
    import scipy.sparse as sp
    xy = np.array([g[:2] for g in got])
    pairs = cKDTree(xy).query_pairs(8.0, output_type="ndarray")
    label = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (len(xy), len(xy))), False)[1]
    long, out = np.bincount(label) * 5.0 >= LEAST, defaultdict(list)
    for g, m in zip(got, label):
        if long[m]:
            out[g[2]].append((g[0], g[1], g[3]))
    return out


def groups(rows):
    """The places of lamps gone with two others or more within 50 m, two fifths of the lamps there."""
    at, gone = np.array([r["at"] for r in rows]), np.array([r["stands"] == "none" for r in rows])
    near = cKDTree(at).query_ball_point(at[gone], 50.0)
    return [tuple(q) for q, js in zip(at[gone], near) if gone[js].sum() >= 3 and gone[js].mean() >= 0.4]


def planned(root=SR.ROOT, log=print):
    """{"windows": [{"n", "at", "set", "track", "source", "rings", "hidden"}], "batches": {batch: {sheet: [n]}}}"""
    import city_placement
    import osm_local
    from geo import Frame
    with gzip.open(os.path.join(root, "raw", "lamp-reading", "lamps.json.gz"), "rt", encoding="utf-8") as f:
        rows = json.load(f)["lamps"]
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    tracks = shapely.union_all(city_placement.Net(g).lines).difference(SR.covered(root, g))
    shapely.prepare(tracks)
    frame, points, rng = Frame(), L.once(L.archive()), random.Random(L.SEED)
    feet, places = standing(rows, points)
    every = [p["at"] for p in points]
    lines = []
    for w in osm_local.ways(lambda t: t.get("highway") in STREETS | PATHS and all(t.get(k, "no") == "no" for k in ("tunnel", "covered", "bridge"))
                            and t.get("footway") not in ("sidewalk", "crossing") and t.get("area") != "yes" and t.get("lit") != "no"):
        t, q = w["tags"], w["geometry"]
        k = "street" if t["highway"] in STREETS else "path"
        if len(q) < 2 or k == "path" and t.get("lit") != "yes":
            continue
        line = shapely.LineString(np.c_[frame.xy(np.array([p["lat"] for p in q]), np.array([p["lon"] for p in q]))])
        if line.length >= 5 and shapely.distance(line, tracks) <= REACH:
            lines.append(("lit" if k == "street" and t.get("lit") == "yes" else k, line, f"way {w['id']} {t.get('name') or t['highway']}"))
    todo = bare(lines, every, tracks)
    zone = shapely.union_all(shapely.buffer(shapely.points(np.array(groups(rows))), 30.0))
    todo["rebuilt"] = [(*q, source) for k, line, source in lines if line.intersects(zone) for part in shapely.get_parts(line.intersection(zone))
                       for q in shapely.get_coordinates(shapely.line_interpolate_point(part, np.arange(0.0, part.length + 0.1, 5.0))).tolist()]
    nodes = osm_local.nodes(lambda t: t.get("highway") == "street_lamp")
    xy = np.c_[frame.xy(np.array([v["lat"] for v in nodes]), np.array([v["lon"] for v in nodes]))]
    far = (cKDTree(np.array(every)).query(xy)[0] > FAR) & (shapely.distance(shapely.points(xy), tracks) <= REACH)
    todo["osm"] = [(*map(float, q), f"node {v['id']}") for q, v, ok in zip(xy, nodes, far) if ok]
    known, sure, wins, taken = cKDTree(np.array(places)), cKDTree(np.array(feet)), [], []
    log(f"{len(feet)} lamps surely stand; samples {({k: len(v) for k, v in todo.items()})}")

    def window(at, k, source, hidden=False):
        near = [places[j] for j in known.query_ball_point(at, SIDE)]
        inside = [[round(v, 2) for v in q] for q in near if max(abs(q[0] - at[0]), abs(q[1] - at[1])) <= SIDE / 2]
        return {"at": list(at), "set": k, "track": round(float(shapely.distance(shapely.Point(at), tracks)), 1), "source": source, "rings": inside, "hidden": hidden}

    for k in SETS[1:]:
        q = sorted(todo.get(k, ()), key=lambda p: (float(shapely.distance(shapely.Point(p[:2]), tracks)) // 150, p[0], p[1]))
        tree = cKDTree(np.array([p[:2] for p in q])) if q else None
        for at in cover([p[:2] for p in q]):
            if not taken or cKDTree(np.array(taken)).query(at)[0] > 9.0:      # (an earlier set has this window)
                taken.append(at)
                wins.append(window(at, k, q[tree.query(at)[1]][2]))
    size = ACROSS * DOWN * SHEETS
    body = math.ceil(len(wins) / (size - HIDDEN))
    drawn = rng.sample(range(len(feet)), 3 * (PILOT + HIDDEN * body))
    hidden, used = [], []
    for i in drawn:
        at = (round(feet[i][0] + rng.uniform(-10, 10), 1), round(feet[i][1] + rng.uniform(-10, 10), 1))
        w = window(at, "pilot", "a lamp read as standing", True)
        firm = sum(sure.query(q)[0] < 0.1 for q in w["rings"])
        if firm and firm == len(w["rings"]) and (not used or min(math.dist(at, u) for u in used) > 40):
            used.append(at)
            hidden.append(w)
    order = [hidden[:PILOT][i:i + size] for i in range(0, PILOT, size)]
    spare = hidden[PILOT:]
    for i in range(0, len(wins), size - HIDDEN):
        part = wins[i:i + size - HIDDEN] + [spare.pop() for _ in range(min(HIDDEN, len(spare)))]
        rng.shuffle(part)
        order.append(part)
    out, batches, n, s = [], {}, 0, 0
    for b, part in enumerate(order, 1):
        ids = []
        for w in part:
            n += 1
            ids.append(n)
            out.append({"n": n, **w})
        batches[f"{b:04d}"] = {}
        for i in range(0, len(ids), ACROSS * DOWN):
            s += 1
            batches[f"{b:04d}"][f"{s:05d}"] = ids[i:i + ACROSS * DOWN]
    log(f"{len(out)} windows {dict(Counter(w['set'] for w in out))}, {len(batches)} batches")
    return {"format": 1, "graph": g.get("id") or "", "windows": out, "batches": batches}


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

def view(w):
    return SR.View(*w["at"], 1.0, 0.0, SIDE, SIDE, SCALE)


def tiles(plan, only, flight, ask=False, log=print, photo=None):
    """How many of a flight's tiles the windows still lack; with `ask` they are fetched one by one, up to the first not given."""
    import lane_marks
    photo, need = photo or lane_marks.Photo(L.FLIGHTS[flight], log=log), {}
    ws = {w["n"]: w for w in plan["windows"]}
    for b, sheets in plan["batches"].items():
        if only is None or int(b) in only:
            for w in (ws[n] for ns in sheets.values() for n in ns):
                x0, x1, y0, y1 = (math.floor((v + d * (SIDE / 2 + 0.2)) / lane_marks.TILE) for v in w["at"] for d in (-1, 1))
                need.update({(i, j): 1 for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)})
    lack = [q for q in need if not photo.has(*q)]
    log(f"{len(need)} tiles of {flight}, {len(lack)} not here")
    for i, q in enumerate(lack if ask else ()):
        try:
            with L.turn():
                given = photo.download(*q)
        except lane_marks.Refused as err:
            log(f"refused: {err}")
            given = False
        if not given:
            log(f"stopped at tile {q}: {len(lack) - i} still lacking")
            return len(lack) - i
    return 0 if ask else len(lack)


def panel(w, flight, photo):
    """(the picture of a window on a flight, whether its shade is taken out), or None without the photo."""
    from PIL import Image, ImageDraw
    import route_review as RR
    v = view(w)
    a = v.photo(photo)
    if a is None:
        return None
    dark = float((a.mean(axis=2) < SR.SHADE).mean()) >= L.LIT[flight]
    img = Image.fromarray(RR.lifted(a) if dark else SR.stretched(a)).convert("RGB")
    d, px = ImageDraw.Draw(img), lambda x, y: ((x + SIDE / 2) * SCALE, (SIDE / 2 - y) * SCALE)
    for x in range(-12, 13, 6):
        for y in range(-12, 13, 6):
            u, t = px(x, y)
            d.ellipse((u - 1, t - 1, u + 1, t + 1), fill=YELLOW)
    if not w["hidden"]:
        for q in w["rings"]:
            u, t = px(q[0] - w["at"][0], q[1] - w["at"][1])
            d.ellipse((u - 11, t - 11, u + 11, t + 11), outline=CYAN, width=2)
    return img, dark


def draw(plan, only, out=OUT, log=print):
    from PIL import Image, ImageDraw
    import lane_marks
    from atomic import replacing
    photos = {k: lane_marks.Photo(L.FLIGHTS[k], fetch=False, log=lambda *a: None) for k in FLIGHTS}
    shadows = {k: SR.Shadows(SR.load(os.path.join(L.OUT, SR.SUN_FILE[L.FLIGHTS[k]]))["poles"]) for k in FLIGHTS}
    ws, font, n, missing = {w["n"]: w for w in plan["windows"]}, SR.font(13), 0, 0
    left, top, foot, px = 26, 20, 16, int(SIDE * SCALE)
    for b, sheets in plan["batches"].items():
        if only is not None and int(b) not in only:
            continue
        for s, ns in sheets.items():
            name = os.path.join(out, "sheets", s)
            if os.path.exists(name + ".json"):
                continue
            w, h, legend = 2 * (px + left) + 14, top + px + foot + 8, {}
            img = Image.new("RGB", (w * ACROSS, h * DOWN), (60, 60, 80))
            d = ImageDraw.Draw(img)
            for i, k in enumerate(ns):
                x0, y0, legend[str(k)] = (i % ACROSS) * w, (i // ACROSS) * h, {}
                for j, f in enumerate(FLIGHTS):
                    got = panel(ws[k], f, photos[f])
                    if got is None:
                        continue
                    u = x0 + left + j * (px + left)
                    img.paste(got[0], (u, y0 + top))
                    d.text((u, y0 + 3), (f"window {k}   " if not j else "") + L.TITLES[f] + (", shade out" if got[1] else ""), fill=YELLOW if not j else WHITE, font=font)
                    for m in range(-12, 13, 6):
                        d.text((u + (m + SIDE / 2) * SCALE - 8, y0 + top + px + 1), f"{m}", fill=WHITE, font=font)
                        if not j:
                            d.text((x0 + 2, y0 + top + (SIDE / 2 - m) * SCALE - 8), f"{m}", fill=WHITE, font=font)
                    legend[str(k)][f] = {"way": round(shadows[f].way(*ws[k]["at"]), 1), "shade": got[1]}
            if any("apr" not in v for v in legend.values()):
                missing += 1
                continue
            os.makedirs(os.path.dirname(name), exist_ok=True)
            with replacing(name + ".jpg", "wb") as f:
                img.save(f, format="JPEG", quality=90)
            SR.save(name + ".json", legend)
            n += 1
        if all(os.path.exists(os.path.join(out, "sheets", s + ".json")) for s in sheets):
            for r in READERS:
                task(plan, b, r, out)
    log(f"{n} sheets drawn, {missing} without April's photo")
    return missing


def task(plan, b, r, out=OUT):
    sheets = plan["batches"][b]
    own = os.path.join(out, "read", f"{r}-{b}.json")
    os.makedirs(os.path.dirname(own), exist_ok=True)
    os.makedirs(os.path.join(out, "tasks"), exist_ok=True)
    with open(os.path.join(out, "tasks", f"{r}-{b}.md"), "w", encoding="utf-8") as f:
        f.write(f"""You are reader {r} of orthophoto pictures of streets in Prague. Your instructions are in the file {os.path.join(SR.ROOT, 'docs', 'research', 'lamp-search.md')} : read it first, in full, and follow it exactly.

Your batch is {b}: {sum(map(len, sheets.values()))} windows on {len(sheets)} sheets. The sheets are {', '.join(os.path.join(out, 'sheets', s + '.jpg') for s in sheets)}. Read every one with the Read tool.
The windows on them, in reading order (left to right, then down): {'; '.join(s + ': ' + ', '.join(map(str, ns)) for s, ns in sheets.items())}.

Your file is {own} with "reader": "{r}", "batch": "{b}". Open no other file in read/ or tasks/, and nothing in any other folder.

The check, to run at the end (and the only command you run):
cd {SR.ROOT} && export TRAMDATA_CACHE=$HOME/tramdata/cache TMPDIR=/var/tmp TRAM_MACHINE=arch-laptop && python -P -E tools/lamp_search.py --check {own}

Answer at the end in one line of at most 15 words: the batch, how many windows, how many lamps.
""")


# ---------------------------------------------------------------------------------------------------------------------
# the records

def inside(q):
    return isinstance(q, list) and len(q) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= SIDE / 2 + 0.3 for v in q)


def high(lamp, legend):
    """m from the ground to the luminaire, by the shadow's length on the flight that shows its end; None without."""
    f = lamp.get("on")
    return L.height(math.dist(lamp["at"], lamp["tip"]), legend[f]["way"], FLIGHTS[f]) if lamp.get("tip") and f in legend else None


def problems(lamp, w, legend):
    """What is wrong with a lamp's record."""
    if not inside(lamp.get("at")):
        return ["at: [x, y] m from the window's middle, within the window"]
    out = [f"{k}: one of {' '.join(v)}" for k, v in (("hang", HANGS), ("form", FORMS), ("family", FAMILIES), ("ground", GROUNDS), ("sure", SURE)) if lamp.get(k) not in v]
    if not lamp.get("by") or not set(lamp["by"]) <= set(SEEN):
        out.append(f"by: some of {' '.join(SEEN)}")
    if not lamp.get("flights") or not set(lamp["flights"]) <= set(FLIGHTS):
        out.append("flights: apr, aug or both")
    if lamp.get("tip") is not None:
        if not inside(lamp["tip"]) or lamp.get("on") not in legend:
            out.append("tip: [x, y] of the shadow's end, with `on` the flight it was read from; or null")
        else:
            dx, dy = (b - a for a, b in zip(lamp["at"], lamp["tip"]))
            off = abs((math.degrees(math.atan2(dx, dy)) - legend[lamp["on"]]["way"] + 180) % 360 - 180)
            if off > 30:
                out.append(f"tip: shadows on {lamp['on']} fall towards {legend[lamp['on']]['way']:.0f} degrees from up, clockwise; this one lies {off:.0f} off: another lamp's?")
            elif not L.LOW <= high(lamp, legend) <= 20.0:
                out.append(f"tip: a lamp {high(lamp, legend):.1f} m high?")
    if not w["hidden"] and any(math.dist(lamp["at"], (q[0] - w["at"][0], q[1] - w["at"][1])) < 1.0 for q in w["rings"]):
        out.append("at: inside a ring: that lamp is known, leave it out")
    return out


def legends(plan, out=OUT):
    got = {}
    for p in glob.glob(os.path.join(out, "sheets", "*.json")):
        got.update({int(k): v for k, v in SR.load(p).items()})
    return got


def checked(path, plan, out=OUT, log=print):
    """How many windows of a reader's file are wrong or lacking."""
    doc, ws, leg = SR.load(path), {w["n"]: w for w in plan["windows"]}, legends(plan, out)
    want = [n for ns in plan["batches"][doc["batch"]].values() for n in ns]
    got, bad = {r.get("window"): r for r in doc["windows"]}, 0
    for n in want:
        say = ["no record"] if n not in got else [f"lamp {i + 1}: {t}" for i, q in enumerate(got[n].get("lamps", ())) for t in problems(q, ws[n], leg[n])]
        lamps = got.get(n, {}).get("lamps", ())
        say += ["two records within 1 m of each other"] if any(inside(a.get("at")) and inside(b.get("at")) and math.dist(a["at"], b["at"]) < 1 for i, a in enumerate(lamps) for b in lamps[:i]) else []
        for t in say:
            log(f"{n}: {t}")
        bad += bool(say)
    extra = sorted(set(got) - set(want), key=str)
    log(f"{len(got)} windows of {len(want)}, {sum(len(r.get('lamps', ())) for r in got.values())} lamps, {bad} with something wrong" + (f"; not in the batch: {extra}" if extra else ""))
    return bad + len(extra)


def reader(name, out=OUT):
    return {r["window"]: r for p in sorted(glob.glob(os.path.join(out, "read", f"{name}-*.json"))) for r in SR.load(p)["windows"]}


def matched(a, b, near=NEAR):
    """[(i, j)]: the pairs of two lists of places nearest each other first, each place once."""
    got, used = [], (set(), set())
    for _, i, j in sorted((math.dist(p, q), i, j) for i, p in enumerate(a) for j, q in enumerate(b) if math.dist(p, q) <= near):
        if i not in used[0] and j not in used[1]:
            used[0].add(i)
            used[1].add(j)
            got.append((i, j))
    return got


def overhead(root=SR.ROOT):
    """The places of the overhead line's poles in the built features: DPP's map, the archive, the maintainer's answers and the rule's own."""
    with open(os.path.join(root, "data", "city.features.json"), encoding="utf-8") as f:
        return [(x, y) for g in json.load(f)["groups"] if g["kind"] == "catenary_pole" for x, y in zip(g["xy"][::2], g["xy"][1::2])]


def bare_mast(said):
    """Whether a reader took it for a mast and did not make out the luminaire: a new mast is on no list of poles."""
    return any(q["hang"] == "mast" and q["form"] == "?" for q in said)


def finds(plan, one, two, poles=()):
    """[(window, m of the city, what the readers said of it, whether that is enough)] of the windows both have read. Enough: both, and one of them surer than `low`
    (what both call `low` is mostly a tram's mast without a lamp: the pilot), and no bare mast: no pole of the overhead line within POLE m, and none by a reader's own words."""
    got, tree = [], cKDTree(np.asarray(poles, float)) if len(poles) else None
    for w in plan["windows"]:
        if w["n"] in one and w["n"] in two:
            a, b = one[w["n"]].get("lamps", []), two[w["n"]].get("lamps", [])
            pairs = matched([q["at"] for q in a], [q["at"] for q in b])
            said = [[a[i], b[j]] for i, j in pairs] + [[q] for i, q in enumerate(a) if i not in {p[0] for p in pairs}] + [[q] for j, q in enumerate(b) if j not in {p[1] for p in pairs}]
            for v in said:
                at = np.mean([q["at"] for q in v], axis=0) + w["at"]
                got.append((w, [round(float(x), 2) for x in at], v, len(v) == 2 and any(q["sure"] != "low" for q in v) and (tree is None or tree.query(at)[0] > POLE) and not bare_mast(v)))
    return got


def settled(at, third, pole=False):
    """The third reading of a place ([(place, record)]): the foot it gives, None where it sees no lamp, False where it cannot tell or was not asked."""
    r = next((r for q, r in third if math.dist(q, at) < 0.1), None)
    if r is not None and pole and r.get("form") == "?":      # (a mast whose luminaire nobody makes out)
        return False
    if r is None or r["stands"] == "?" or r["stands"] != "none" and r["sure"] == "low":
        return False
    return None if r["stands"] == "none" or r["foot"] is None or math.dist(r["foot"], at) > NEAR else r["foot"]


ON = {"pole": "column", "mast": "mast", "wall": "wall", "wire": "span"}      # what the last reader saw a lamp on, in this tool's words


def last_word(row, final):
    """(the row with the last blind reader's word on it, whether it counts); the row as it is and None where that reader was not asked. The word holds for the
    same lamp seen from another window too."""
    d, f = min(((math.dist(f["find"], row["at"]), f) for f in final), key=lambda q: q[0], default=(math.inf, None))
    if d > SAME:
        return row, None
    counts = f["state"] == "lamp" and f["on"] in ON and "same_as_find" not in f
    row = {**row, "final": f["state"], **({"on": f["on"]} if f.get("on") else {})}
    if counts:
        row.update(at=f["foot"], readings=row["readings"] + 1, **({"hang": ON[f["on"]]} if row["hang"] == "?" else {}))
    return row, counts


def besides(rows, known):
    """The finds of the set `beside`: lamps two readers of tools/lamp_reading.py saw beside a gone one (its `beside`), no lamp of the archive within CLOSE m."""
    tree, out = cKDTree(np.asarray(known, float)), []
    for r in rows:
        b = r.get("beside")
        if b and b["readers"] > 1 and (near := float(tree.query(b["at"])[0])) > CLOSE:
            form = b.get("form", "?")
            out.append({"at": b["at"], "window": None, "set": "beside", "source": r["id"], "track": r["track"], "archive": round(near, 1), "hang": form if form in ("wall", "span") else "?",
                        "form": form if form in FORMS else "?", "family": b.get("family", "?"), "ground": "?", "sure": "medium", "flights": [], "high": None, "readings": b["readers"], "said": []})
    return out


def paired(plan, one, two, leg, known, third=(), poles=(), final=(), more=()):
    """(the lamps that count, those one reading alone has or both doubt, the score on the hidden windows). `known`: the archive's places, without the lamps that are gone (lamp_reading.left())."""
    tree, rows, score, hidden = cKDTree(np.asarray(known, float)), ([], []), Counter(), defaultdict(list)
    masts = cKDTree(np.asarray(poles, float)) if len(poles) else None
    for w, at, said, enough in finds(plan, one, two, poles):
        pole = masts is not None and float(masts.query(at)[0]) <= POLE or bare_mast(said)
        foot = at if enough else settled(at, third, pole)
        if w["hidden"]:
            hidden[w["n"]].append((at, enough, foot))
            continue
        if foot is None:
            score["refused"] += 1
            continue
        near = float(tree.query(foot or at)[0])
        hs = [h for q in said if (h := high(q, leg[w["n"]]))]
        word = None if enough else next((v for q, v in third if math.dist(q, at) < 0.1), None)
        if word and foot:      # (the closer look tells the form better)
            told = {k: word[k] for k in ("form", "family") if word.get(k) not in (None, "?", "wall", "span")}
        row = {
            "at": foot or at, "window": w["n"], "set": w["set"], "source": w["source"], "track": w["track"], "archive": round(near, 1),
            **{k: said[0][k] if all(q[k] == said[0][k] for q in said) else "?" for k in ("hang", "form", "family", "ground")},
            **(told if word and foot else {}), **({"third": word} if word else {}),
            "sure": max((q["sure"] for q in said), key=SURE.index), "flights": sorted({f for q in said for f in q["flights"]}),
            "high": round(float(np.mean(hs)), 1) if hs else None, "readings": len(said) + bool(foot and not enough), **({"pole": True} if pole else {}), "said": said}
        row, counts = last_word(row, final)
        rows[0 if counts or foot and counts is None else 1].append(row)
    rows[0].extend(more)
    for w in plan["windows"]:
        if w["hidden"] and w["n"] in one and w["n"] in two:
            true = [q for q in w["rings"] if max(abs(q[0] - w["at"][0]), abs(q[1] - w["at"][1])) <= SIDE / 2 - 2]      # (a foot on the window's edge is nobody's fault)
            score["windows"] += 1
            for who, lamps in ((READERS[0], [[a + b for a, b in zip(q["at"], w["at"])] for q in one[w["n"]].get("lamps", ())]),
                               (READERS[1], [[a + b for a, b in zip(q["at"], w["at"])] for q in two[w["n"]].get("lamps", ())]),
                               ("both", [at for at, enough, _ in hidden[w["n"]] if enough]), ("counted", [f for _, _, f in hidden[w["n"]] if f])):
                light = "shade" if leg[w["n"]]["apr"]["shade"] else "light"
                hit = len(matched(true, lamps, KNOWN))
                for k in ("", light):
                    score[who, "known" + k] += len(true)
                    score[who, "found" + k] += hit
                score[who, "more"] += len(lamps) - len(matched(w["rings"], lamps, KNOWN))
    out = []
    for part in rows:
        kept = []
        for r in sorted(part, key=lambda r: ("final" in r, -r["readings"], SURE.index(r["sure"]))):
            if r["archive"] > CLOSE and all(math.dist(r["at"], q["at"]) > SAME for q in kept + (out[0] if out else [])):
                kept.append(r)
        out.append(sorted(kept, key=lambda r: (r["window"] or 0, r["at"])))
    return out[0], out[1], score


# ---------------------------------------------------------------------------------------------------------------------
# the third reading: tools/lamp_reading.py's own sheets of the places one reader alone has, or both doubt

THIRD, PLACES = "C", 96      # its letter, places a batch


def asked(known, plan, one, two, old=(), poles=()):
    """The places to be read a third time that are not among the `old` ones."""
    got = finds(plan, one, two, poles)
    tree, sure = cKDTree(np.asarray(known, float)), [at for w, at, _, enough in got if enough]
    seen, out = [p["at"] for p in old], []
    for w, at, _, enough in got:
        if not enough and all(math.dist(at, q) > (0.1 if w["hidden"] else SAME) for q in seen) and (w["hidden"] or tree.query(at)[0] > CLOSE and all(math.dist(at, q) > SAME for q in sure)):
            seen.append(at)
            out.append({"n": len(seen), "at": at, "track": w["track"], "window": w["n"]})
    return out


def third(plan, known, ask, out=OUT, log=print):
    """Adds the places not asked yet, gets their tiles (with `ask`), draws the sheets and writes the readers' tasks."""
    import shutil
    here, path = os.path.join(out, "third"), os.path.join(out, "third", "plan.json")
    os.makedirs(os.path.join(here, "read"), exist_ok=True)
    os.makedirs(os.path.join(here, "tasks"), exist_ok=True)
    for f in L.FLIGHTS.values():
        if os.path.exists(os.path.join(L.OUT, SR.SUN_FILE[f])):
            shutil.copy(os.path.join(L.OUT, SR.SUN_FILE[f]), here)
    doc = SR.load(path) if os.path.exists(path) else {"lamps": []}
    order = SR.load(os.path.join(here, "order.json")) if doc["lamps"] else {"batches": {}}
    new = asked(known, plan, reader("A", out), reader("B", out), doc["lamps"], overhead())
    b, s = len(order["batches"]), sum(map(len, order["batches"].values()))
    for i in range(0, len(new), PLACES):
        ns = [p["n"] for p in new[i:i + PLACES]]
        order["batches"][f"{b + 1 + i // PLACES:04d}"] = {f"{s + 1 + (i + j) // L.LAMPS:05d}": ns[j:j + L.LAMPS] for j in range(0, len(ns), L.LAMPS)}
    doc["lamps"] += new
    SR.save(path, doc)
    SR.save(os.path.join(here, "order.json"), order)
    log(f"{len(new)} places more to read a third time, {len(doc['lamps'])} in all, {len(order['batches'])} batches")
    if any([L.tiles(doc, order, None, f, ask, log, out=here) for f in ("apr", "aug", "apr24")]) or L.draw(doc, order, None, here, log=log):
        return 1
    for b, sheets in order["batches"].items():
        own = os.path.join(here, "read", f"{THIRD}-{b}.json")
        with open(os.path.join(here, "tasks", f"{THIRD}-{b}.md"), "w", encoding="utf-8") as f:
            f.write(f"""You are reader {THIRD} of orthophoto pictures of street lamps in Prague. Your instructions are in the file {os.path.join(SR.ROOT, 'docs', 'research', 'lamp-reading.md')} : read it first, in full, and follow it exactly, but for one thing: no survey has these places. Somebody who looked at the photo from farther off thought there may be a lamp at [0, 0]; about half of them are right, the others took a tram's mast, a sign, a signal, a tree or nothing at all for one.

Your batch is {b}: {sum(map(len, sheets.values()))} places on {len(sheets)} sheets. The sheets are {', '.join(os.path.join(here, 'sheets', s + '.jpg') for s in sheets)}. Read every one with the Read tool.
The places on them, in reading order (left to right, then down): {'; '.join(s + ': ' + ', '.join(map(str, ns)) for s, ns in sheets.items())}.

Your file is {own} with "reader": "{THIRD}", "batch": "{b}". Open no other file in read/ or tasks/, and nothing in any other folder.

The check, to run at the end (and the only command you run):
cd {SR.ROOT} && export TRAMDATA_CACHE=$HOME/tramdata/cache TMPDIR=/var/tmp TRAM_MACHINE=arch-laptop && python -P -E tools/lamp_reading.py --out {here} --check {own}

Answer at the end in one line of at most 15 words: the batch, how many places, how many "?".
""")
    return 0


def thirds(out=OUT):
    """[(place, its third reading with the foot in the city's m)]"""
    here = os.path.join(out, "third")
    if not os.path.exists(os.path.join(here, "plan.json")):
        return []
    ps, got = {p["n"]: p for p in SR.load(os.path.join(here, "plan.json"))["lamps"]}, []
    leg = {int(n): v for p in glob.glob(os.path.join(here, "sheets", "*.json")) for n, v in SR.load(p).items()}
    for n, r in L.reader(THIRD, here).items():
        at, foot = ps[n]["at"], None
        if r["stands"] == "there":
            foot = at
        elif isinstance(r["stands"], list):
            v = L.panel(at, leg[n]["apr"]["way"])
            u0, v0 = v.uv(*at)
            foot = v.place(u0 + r["stands"][1], v0 + r["stands"][2])
        got.append((at, {**r, "foot": [round(float(x), 2) for x in foot] if foot is not None else None}))
    return got


PACKED = ("read/*", "third/read/*", "second/read/*", "second/sheets/*", "second/plan", "second/order", "second/asked", "plan", "found", "final", "third/plan", "third/order",
          "sheets/*", "third/sheets/*")


def gather(out=OUT, raw=RAW, log=print):
    """The finds, and every reader's own files with the plan and what each sheet showed, into raw/lamp-search/ (tools/sources.py READINGS holds both to their hash)."""
    files = {os.path.relpath(p, out).replace(os.sep, "/"): SR.load(p) for p in sorted(p for k in PACKED for p in glob.glob(os.path.join(out, k + ".json")))}
    os.makedirs(raw, exist_ok=True)
    SR.squeezed(os.path.join(raw, "found.json.gz"), files["found.json"])
    with replacing(os.path.join(raw, "readers.json.gz"), "wb") as f:      # (a hand-over is this file, byte for byte)
        f.write(gzip.compress(json.dumps(files, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0))
    for name in ("found.json.gz", "readers.json.gz"):
        with open(os.path.join(raw, name), "rb") as f:
            body = f.read()
        log(f"raw/lamp-search/{name}: {len(body)} bytes, sha256 {hashlib.sha256(body).hexdigest()}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("plan", "tiles", "ask", "sheets", "third", "pair", "gather"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--batches", help="these batches: 1-20")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--final", metavar="FILE")
    a = ap.parse_args(argv)
    path, only = os.path.join(OUT, "plan.json"), SR.ranged(a.batches) if a.batches else None
    if a.plan:
        if glob.glob(os.path.join(OUT, "read", "*.json")):
            raise SystemExit("windows of this plan are read already: a new plan would number them anew")
        SR.save(path, planned())
    if a.final:
        SR.save(os.path.join(OUT, "final.json"), [r for r in SR.load(a.final)["records"] if "find" in r])
    if a.gather:
        return gather()
    plan = SR.load(path)
    if a.tiles and any([tiles(plan, only, f, a.ask) for f in FLIGHTS]):
        return 1
    if a.sheets and draw(plan, only):
        return 1
    if a.check:
        return 1 if checked(a.check, plan) else 0
    if a.third or a.pair:
        with gzip.open(os.path.join(SR.ROOT, "raw", "lamp-reading", "lamps.json.gz"), "rt", encoding="utf-8") as f:
            points, lamps = L.archive(), json.load(f)["lamps"]
            known = [p[:2] for p in L.left(points, L.once(points), lamps)]
    if a.third:
        return third(plan, known, a.ask)
    if a.pair:
        ns = {n for b, v in plan["batches"].items() if only is None or int(b) in only for k in v.values() for n in k}
        some = {**plan, "windows": [w for w in plan["windows"] if w["n"] in ns]}
        final = os.path.join(OUT, "final.json")
        final = (SR.load(final) if os.path.exists(final) else []) + [{"find": r["at"], "state": "refused"} for r in lamps if r.get("third") == "gone"]   # (it stood in April, say)
        both, single, score = paired(some, *(reader(r) for r in READERS), legends(plan), known, thirds(), overhead(), final, besides(lamps, known))
        if only is None:
            SR.save(os.path.join(OUT, "found.json"), {"format": 1, "found": both, "single": single})
        for who in (*READERS, "both", "counted"):
            print(f"{who}: {score[who, 'found']} of {score[who, 'known']} known lamps found, in light {score[who, 'foundlight']} of {score[who, 'knownlight']}, "
                  f"in shade {score[who, 'foundshade']} of {score[who, 'knownshade']}, {score[who, 'more']} more marked ({score['windows']} windows)")
        for k in (*SETS[1:], "beside"):
            print(f"{k}: {sum(r['set'] == k for r in both)} count, {sum(r['set'] == k for r in single)} open")
    return 0


if __name__ == "__main__":
    sys.exit(main())
