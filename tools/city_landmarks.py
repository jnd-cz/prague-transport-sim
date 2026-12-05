# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's landmarks (#715 stage D, step 4): #610's rule over the whole city's 3D buildings (raw/geoportal/budovy3d,
tools/budovy3d.py: the model of 2020), set against IPR's surface model of 2026 (raw/ipr-dsm), and the review of where
the two disagree.

    python -P -E tools/city_landmarks.py             # the counts
    python -P -E tools/city_landmarks.py --review    # reports/review/city-landmarks.json
    python -P -E tools/city_landmarks.py --import    # its answers (reports/reviews/line*.json) into data/truth.json
    python -P -E tools/city_landmarks.py --build     # data/tiles/landmarks.bin (a city step of tools/rebuild.py)

The file (tools/tile_file.py's, read by src/cityLandmarks.js): the header lists each landmark's ID, origin `o` (x, y,
z), corners `nv`, triangles `nt`, middle `c`, height `h` and `base`; the payload holds every landmark's corners (int16
x3, Q m from its origin), then every landmark's triangles (uint16 x3, its own corners), then the silhouette: the
terrain's mean every SIL blocks (uint16 heights, `sil` in the header), drawn with the landmarks past the far plane.

The rule (src/landmarks.js LANDMARK_*, src/buildings.js buildLod2): a building TALL m high, or HIGH m standing RISE m
over the ground's median along the tracks (the page takes its line's route; here every track of the city, a point every
GROUND_STEP m). Seen: within SEEN m of a track, where the landmarks' haze ends in dry weather.

The surface model's tall structures: its BLOCK m blocks' highest (surface - terrain), the blocks of TALL m and more
joined where they touch. Two kinds of card (the maintainer, #715, 2026-12-05: both reviewed before they count):
- a building the rule picks that the surface sees under HIGH m over its footprint and DROP m under the model's height:
  gone or lower since 2020, or standing as the model has it (a spire the surface's 1 m cells miss); the model's
  features of one building (their boxes within TOUCH m) on one card;
- a structure of TALL m with no building of the model within NEAR m that reaches DROP m under its top (a chimney
  beside its plant's hall is not the hall), BIG_TOP m tall or of BIG_AREA m² over TALL m: a tower,
  a mast, a chimney or a building of after 2020 the model lacks, or no landmark (a crane, trees on a slope, the
  surface's error).
data/truth.json `landmarks` holds the answers, each keyed by the building's ID in the 3D buildings or the structure's
highest block in S-JTSK; a place it settles gets no card.
"""
import argparse
import glob
import json
import os
import sys
import time
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "geoportal", "budovy3d")
SET = os.path.join("reports", "review", "city-landmarks.json")
ISSUE, LINE = 715, "17"
TALL, HIGH, RISE = 40.0, 30.0, 60.0    # m: src/landmarks.js LANDMARK_TALL, LANDMARK_HIGH, LANDMARK_RISE (#610)
SEEN = 950.0 * 5                       # m: the dry fog's end (src/weather.js) times LANDMARK_STRETCH (src/landmarks.js)
GROUND_STEP = 50.0                     # m: as src/buildings.js samples its route's ground
BLOCK = 8                              # m: the surface's blocks (1 m cells, 8 x 8 a block)
NEAR = 30.0                            # m: a model's building of HIGH m this near a structure's blocks is the structure
DROP = 10.0   # m: a building the surface sees this much lower is asked (of the rule's 1,870 seen, 99 % agree within 6 m)
TOUCH = 5.0   # m: the model's features whose boxes come this near are one building on one card (a building in parts)
BIG_TOP, BIG_AREA = 80.0, (500.0, 5000.0)   # m, m²: the structures asked (#715, 2026-12-05: ~50 cards)
Q = 0.05                               # m: a landmark's corners in the file (as data/lineN.bld.bin keeps a building's)
# A chimney of the 3D buildings stays a landmark where the review says it is gone (the maintainer, #715, 2026-12-06:
# "Chimneys are important landmarks, I would consider showing even the older ones which has been torn down since
# then"): a feature CHIMNEY[0]-CHIMNEY[1] m across and CHIMNEY[2] times as high. Michle's 120 m chimney beside the 140 m
# one (6.8 m across, gone by 2026); the masts the review found gone are 2.4-2.5 m across.
CHIMNEY = (4.0, 15.0, 4.0)
TOWER = 3.0   # m: a tower, a mast or a chimney the 3D buildings lack is drawn as a column this wide at its highest block
SIL, SIL_UNIT, SIL_NONE = 12, 0.05, 65535   # the silhouette: 12 x 12 blocks (96 m) a cell, its heights' unit, none
KIND_LOW, KIND_NEW = "landmark the surface misses", "structure the 3D buildings lack"
UNSURE = "unsure"
LOW_OPTIONS = {"it stands as the 3D buildings have it: a landmark": True,
               "gone or lower since 2020: no landmark": False}
NEW_OPTIONS = {"a tower, a mast or a chimney: a landmark": ("tower", True),
               "a building newer than the 3D buildings (2020): a landmark": ("building", True),
               "a crane or scaffolding: no landmark": ("crane", False),
               "trees, a slope or the surface model's error: no landmark": ("none", False)}
NOTE = ("The city's landmarks as the maintainer answered the review of where IPR's 3D buildings (2020) and its surface "
        "model (2026) disagree (tools/city_landmarks.py, #715). `buildings`: a building of the 3D buildings the landmark "
        "rule picks (src/landmarks.js) that the surface sees under LANDMARK_HIGH; `landmark` whether it is one, keyed by "
        "its feature ID in the layer (`b3d:N`; `members` every feature of a building in parts). `structures`: a structure the surface sees LANDMARK_TALL m tall with no "
        "building of the 3D buildings there, keyed by its highest 8 m block's centre in S-JTSK (`dsm@E,N`); `what` "
        "tower, building, crane or none, `landmark` whether it is drawn as one, `top` its height over the terrain (m), "
        "`area` its blocks of LANDMARK_TALL m (m²), `name` the maintainer's. x, y in the city frame (tools/geo.py). A "
        "chimney found gone stays a landmark (the maintainer, 2026-12-06; tools/city_landmarks.py CHIMNEY).")
READER = ("tools/city_landmarks.py: a building of the 3D buildings the landmark rule picks is left out where `buildings` "
          "says it is gone, unless it is a chimney; a structure of the surface model the model lacks is a landmark where "
          "`structures` says so, a tower as a slender column (#715); --import writes it")


def buildings(raw=RAW):
    """The 3D buildings: {"id": feature IDs, "lo", "hi": their lowest and highest x, y, z, "tris": {ID: triangles}}."""
    import mosty3d
    tris = mosty3d.load(raw)
    n = len(tris)
    ids, lo, hi = np.zeros(n, np.int64), np.zeros((n, 3)), np.zeros((n, 3))
    for i, (fid, t) in enumerate(tris.items()):
        v = t.reshape(-1, 3)
        ids[i], lo[i], hi[i] = fid, v.min(axis=0), v.max(axis=0)
    return {"id": ids, "lo": lo, "hi": hi, "tris": tris}


def track_points(root=ROOT, step=10.0):
    """Points every `step` m along every track of the city (data/city.graph.json), x, y in the city frame."""
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    out = []
    for xy in g["edges"]["xy"]:
        a = np.cumsum(np.asarray(xy, float).reshape(-1, 2), axis=0) / 1000   # (mm, each point a step from the last)
        s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]
        at = np.arange(0.0, s[-1], step)
        out += [np.c_[np.interp(at, s, a[:, 0]), np.interp(at, s, a[:, 1])], a[-1:]]
    return np.concatenate(out)


def picked(b, ground):
    """The rule's buildings (a mask over `b`): TALL m high, or HIGH m standing RISE m over `ground`."""
    h = b["hi"][:, 2] - b["lo"][:, 2]
    return (h >= TALL) | ((h >= HIGH) & (b["lo"][:, 2] >= ground + RISE))


def surface_blocks(dsm, dtm):
    """The surface model's BLOCK m blocks: {"top": the highest surface - terrain in each, "zs": the surface's highest,
    "tmin", "tmean": the terrain's lowest and mean (NaN where none), "corner": the top-left block's top-left corner in
    S-JTSK}. A surface tile over 2 x 2 terrain tiles, the terrain's cell under the surface's: its centres lie 0.78 m
    west and 0.11 m north of the surface's (tools/ipr_dtm.py), which moves a block's height by the slope times that."""
    import ipr_dtm
    if abs(dsm.e0 - dtm.e0) >= 1 or abs(dsm.n0 - dtm.n0) >= 1 or dsm.tw != 2 * dtm.tw or dsm.th != 2 * dtm.th:
        raise SystemExit(f"the surface's grid ({dsm.e0}, {dsm.n0}, {dsm.tw}) is not the terrain's ({dtm.e0}, {dtm.n0}, "
                         f"{dtm.tw}) as this reads them")
    W, H = dsm.w // BLOCK, dsm.h // BLOCK
    top, zs, tmin, tmean = (np.full((H, W), np.nan, np.float32) for _ in range(4))
    bh, bw = dsm.th // BLOCK, dsm.tw // BLOCK
    for ty in range(-(-dsm.h // dsm.th)):
        for tx in range(dsm.ntx):
            r0, c0 = ty * bh, tx * bw
            rr, cc = min(bh, H - r0), min(bw, W - c0)
            if rr <= 0 or cc <= 0:
                continue
            s = dsm.decode(tx, ty)
            if np.isnan(s).all():
                continue
            t = np.full_like(s, np.nan)
            for dy in (0, 1):
                for dx in (0, 1):
                    ix, iy = 2 * tx + dx, 2 * ty + dy
                    if ix < dtm.ntx and iy * dtm.th < dtm.h:
                        t[dy * dtm.th:(dy + 1) * dtm.th, dx * dtm.tw:(dx + 1) * dtm.tw] = ipr_dtm.ground(dtm.decode(ix, iy))
            with warnings.catch_warnings(), np.errstate(all="ignore"):
                warnings.simplefilter("ignore", RuntimeWarning)   # (a block of no cells stays NaN)
                blocks = lambda a: a.reshape(bh, BLOCK, bw, BLOCK)  # noqa: E731
                top[r0:r0 + rr, c0:c0 + cc] = np.nanmax(blocks(s - t), axis=(1, 3))[:rr, :cc]
                zs[r0:r0 + rr, c0:c0 + cc] = np.nanmax(blocks(s), axis=(1, 3))[:rr, :cc]
                tmin[r0:r0 + rr, c0:c0 + cc] = np.nanmin(blocks(t), axis=(1, 3))[:rr, :cc]
                tmean[r0:r0 + rr, c0:c0 + cc] = np.nanmean(blocks(t), axis=(1, 3))[:rr, :cc]
    return {"top": top, "zs": zs, "tmin": tmin, "tmean": tmean, "corner": (dsm.e0 - 0.5, dsm.n0 + 0.5)}


def structures(top, corner):
    """The surface's structures of TALL m: [{"e", "n": the highest block's centre (S-JTSK), "top": its height, "area":
    the structure's blocks (m²), "box": (r0, r1, c0, c1) its blocks, "label": its blocks' number in labels(top)}]."""
    from scipy import ndimage
    lab, n = ndimage.label(np.nan_to_num(top) >= TALL)
    if not n:
        return []
    ids = np.arange(1, n + 1)
    hmax = ndimage.maximum(np.nan_to_num(top), lab, ids)
    pos = ndimage.maximum_position(np.nan_to_num(top), lab, ids)
    size = ndimage.sum(np.ones_like(lab), lab, ids) * BLOCK * BLOCK
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab)):
        r, c = pos[i]
        out.append({"e": corner[0] + (c + 0.5) * BLOCK, "n": corner[1] - (r + 0.5) * BLOCK, "top": float(hmax[i]),
                    "area": float(size[i]), "box": (sl[0].start, sl[0].stop, sl[1].start, sl[1].stop), "label": i + 1})
    return out


def labels(top):
    """The blocks of TALL m and more, numbered by the structure they belong to (as structures() numbers them)."""
    from scipy import ndimage
    return ndimage.label(np.nan_to_num(top) >= TALL)[0]


def surface_over(top, corner, frame, lo, hi):
    """The surface's highest block over each box (x, y in the city frame), NaN where it has none."""
    out = np.full(len(lo), np.nan)
    for i in range(len(lo)):
        (e0, n0), (e1, n1) = frame.to_jtsk(lo[i, 0], lo[i, 1]), frame.to_jtsk(hi[i, 0], hi[i, 1])
        c0, c1 = int((e0 - corner[0]) // BLOCK), int((e1 - corner[0]) // BLOCK) + 1
        r0, r1 = int((corner[1] - n1) // BLOCK), int((corner[1] - n0) // BLOCK) + 1
        c0, r0 = max(c0, 0), max(r0, 0)
        a = top[r0:r1, c0:c1]
        if a.size and not np.isnan(a).all():
            out[i] = np.nanmax(a)
    return out


def measure(root=ROOT, raw=RAW, log=print):
    """Everything the cards and the counts read."""
    import ipr_dsm
    import ipr_dtm
    from geo import Frame
    from scipy.spatial import cKDTree
    t0 = time.time()
    frame = Frame()
    b = buildings(raw)
    log(f"{len(b['id'])} buildings in the 3D buildings, {time.time() - t0:.0f} s")
    pts = track_points(root)
    track = cKDTree(pts)
    dtm = ipr_dtm.IprDtm(fills=None)
    g = pts[::int(GROUND_STEP // 10)]
    ge, gn = frame.to_jtsk(g[:, 0], g[:, 1])
    gz = dtm.sample(ge, gn)
    ground = float(np.nanmedian(gz))
    lm = picked(b, ground)
    cx, cy = (b["lo"][:, 0] + b["hi"][:, 0]) / 2, (b["lo"][:, 1] + b["hi"][:, 1]) / 2
    dist = track.query(np.c_[cx, cy])[0]
    seen = lm & (dist <= SEEN)
    log(f"the ground's median along the tracks {ground:.1f} m; the rule picks {int(lm.sum())}, {int(seen.sum())} seen, "
        f"{time.time() - t0:.0f} s")
    blocks = surface_blocks(ipr_dsm.IprDsm(), dtm)
    top, corner = blocks["top"], blocks["corner"]
    log(f"the surface's blocks, {time.time() - t0:.0f} s")
    sur = np.full(len(lm), np.nan)
    i = np.flatnonzero(seen)
    sur[i] = surface_over(top, corner, frame, b["lo"][i], b["hi"][i])
    st = structures(top, corner)
    h = b["hi"][:, 2] - b["lo"][:, 2]
    tall = np.flatnonzero(h >= HIGH)
    near = cKDTree(np.c_[cx[tall], cy[tall]])
    reach = np.hypot(b["hi"][tall, 0] - b["lo"][tall, 0], b["hi"][tall, 1] - b["lo"][tall, 1]).max() / 2 if len(tall) else 0
    for s in st:
        s["x"], s["y"] = (float(v) for v in frame.from_jtsk(s["e"], s["n"]))
        s["track"] = float(track.query((s["x"], s["y"]))[0])
        r0, r1, c0, c1 = s["box"]
        half = max(r1 - r0, c1 - c0) * BLOCK / 2
        s["near"] = 0.0   # (the model's tallest building near it: a chimney beside its plant's hall is not the hall)
        for k in near.query_ball_point((s["x"], s["y"]), half + NEAR + reach):
            j = tall[k]
            if (b["lo"][j, 0] - NEAR - half <= s["x"] <= b["hi"][j, 0] + NEAR + half and
                    b["lo"][j, 1] - NEAR - half <= s["y"] <= b["hi"][j, 1] + NEAR + half):
                s["near"] = max(s["near"], float(h[j]))
        s["model"] = s["near"] >= s["top"] - DROP
    log(f"{len(st)} structures of {TALL:.0f} m in the surface, {time.time() - t0:.0f} s")
    return {"b": b, "ground": ground, "picked": lm, "seen": seen, "dist": dist, "surface": sur, "structures": st,
            "frame": frame, "blocks": blocks}


def parts(b, idx):
    """`idx` (rows of `b`) grouped where their boxes come within TOUCH m (one building in several features), each
    group in the order of its features' IDs."""
    idx = sorted(int(i) for i in idx)
    group = {i: i for i in idx}

    def root(i):
        while group[i] != i:
            i = group[i]
        return i
    for k, i in enumerate(idx):
        for j in idx[k + 1:]:
            if np.all(b["lo"][i, :2] - TOUCH <= b["hi"][j, :2]) and np.all(b["lo"][j, :2] - TOUCH <= b["hi"][i, :2]):
                group[root(j)] = root(i)
    out = {}
    for i in idx:
        out.setdefault(root(i), []).append(i)
    return [sorted(g, key=lambda i: int(b["id"][i])) for g in out.values()]


def asked(s):
    """A structure of the surface asked about: seen, no model's building there, tall or large."""
    return (s["track"] <= SEEN and not s["model"] and
            (s["top"] >= BIG_TOP or BIG_AREA[0] <= s["area"] <= BIG_AREA[1]))


def cards(m, truth=None):
    """The review's cards, the places data/truth.json `landmarks` settles left out."""
    known = {i for k in ("buildings", "structures") for f in (truth or {}).get("landmarks", {}).get(k, [])
             for i in [f["id"], *f.get("members", [])]}
    b, out = m["b"], []
    h = b["hi"][:, 2] - b["lo"][:, 2]
    for g in parts(b, np.flatnonzero(m["seen"] & (m["surface"] < HIGH) & (m["surface"] < h - DROP))):
        ids = [f"b3d:{int(b['id'][i])}" for i in g]
        if known.intersection(ids):
            continue
        lo, hi = b["lo"][g].min(axis=0), b["hi"][g].max(axis=0)
        x, y = (lo[:2] + hi[:2]) / 2
        hh, s = hi[2] - lo[2], float(np.max(m["surface"][g]))
        out.append({"kind": KIND_LOW, "id": ids[0], **({"members": ids} if len(ids) > 1 else {}),
                    "title": f"a landmark {hh:.0f} m high in the 3D buildings (2020), {s:.0f} m in the surface model (2026)",
                    "x": round(float(x), 2), "y": round(float(y), 2), "mag": round(float(hh - s), 1), "status": "review",
                    "height": round(float(hh), 1), "surface": round(s, 1), "base": round(float(lo[2]), 1),
                    "marks": [{"x": round(float(x), 2), "y": round(float(y), 2), "label": "the building's middle",
                               "color": "#ff2fd0"}],
                    "options": [*LOW_OPTIONS, UNSURE],
                    "info": (f"IPR's 3D buildings (2020) have a building {hh:.0f} m high here (its base at {lo[2]:.0f} m"
                             + (f", in {len(ids)} parts" if len(ids) > 1 else "") + "), which the landmark rule draws far "
                             f"away. IPR's surface model of 2026 sees at most {s:.0f} m over the terrain within its "
                             f"outline. Does it stand as the 3D buildings have it (a slender spire the surface's 1 m cells "
                             f"miss), or is it gone or lower now? The orthophoto (2026) and Street View show it.")})
    for s in m["structures"]:
        sid = f"dsm@{s['e']:.0f},{s['n']:.0f}"
        if not asked(s) or sid in known:
            continue
        out.append({"kind": KIND_NEW, "id": sid, "title": f"a structure {s['top']:.0f} m high the 3D buildings lack "
                                                          f"({s['area']:.0f} m² over {TALL:.0f} m)",
                    "x": round(s["x"], 2), "y": round(s["y"], 2), "mag": round(s["top"], 1), "status": "review",
                    "top": round(s["top"], 1), "area": round(s["area"]), "track": round(s["track"]),
                    "marks": [{"x": round(s["x"], 2), "y": round(s["y"], 2), "label": "its highest 8 m block",
                               "color": "#ff2fd0"}],
                    "options": [*NEW_OPTIONS, UNSURE],
                    "info": (f"IPR's surface model (2026) sees something {s['top']:.0f} m over the terrain here, "
                             f"{s['area']:.0f} m² of it {TALL:.0f} m or more, {s['track'] / 1000:.1f} km from the nearest "
                             f"track; the 3D buildings (2020) have "
                             + (f"at most {s['near']:.0f} m" if s.get("near") else f"no building of {HIGH:.0f} m")
                             + f" within {NEAR:.0f} m. What is it? A landmark answer draws it far away as a block of its "
                             f"outline; a name in the note is kept with it.")})
    out.sort(key=lambda c: -c["mag"])
    return out


def write_set(found, root=ROOT):
    from atomic import replacing
    path = os.path.join(root, SET)
    if not found:
        if os.path.exists(path):
            os.remove(path)   # (a set with no card left is no set, #729)
        return path
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE,
                   "title": "The city's landmarks: where the 3D buildings (2020) and the surface model (2026) disagree",
                   "findings": found}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return path


def newest_answers(folder, found):
    """{card ID: the newest answer} of the cards `found` ({ID: card}) in every line's answers."""
    out = {}
    for path in sorted(glob.glob(os.path.join(folder, "line*.json"))):
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") in (KIND_LOW, KIND_NEW) and r.get("id") in found and r.get("v"):
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    return out


def fact(card, r):
    """data/truth.json `landmarks` fact of one answer: (its list, the fact), or a str: why it is held."""
    v = r["v"]
    if v == UNSURE or v not in card["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
    note = " ".join(str(r.get("note") or "").split())
    source = f"maintainer, review {SET.replace(os.sep, '/')}, {day} (#{ISSUE}): {v}" + (f"; note: {note}" if note else "")
    at = [card["x"], card["y"]]
    if card["kind"] == KIND_LOW:
        return "buildings", {"id": card["id"], **({"members": card["members"]} if card.get("members") else {}), "at": at,
                             "height": card["height"], "surface": card["surface"], "landmark": LOW_OPTIONS[v],
                             "source": source}
    what, lm = NEW_OPTIONS[v]
    return "structures", {"id": card["id"], "at": at, "top": card["top"], "area": card["area"], "what": what,
                          "landmark": lm, **({"name": note} if note and lm else {}), "source": source}


def import_answers(root=ROOT, reviews=None, log=print):
    """The set's answers into data/truth.json `landmarks` (a newer answer replaces a fact of the same ID)."""
    from city_stops_review import write_section
    with open(os.path.join(root, SET), encoding="utf-8") as f:
        found = {c["id"]: c for c in json.load(f)["findings"]}
    p = os.path.join(root, "data", "truth.json")
    with open(p, encoding="utf-8") as f:
        truth = json.load(f)
    sec = truth.get("landmarks", {})
    lists = {k: {f["id"]: f for f in sec.get(k, [])} for k in ("buildings", "structures")}
    held = {}
    for i, r in newest_answers(reviews or os.path.join(root, "reports", "reviews"), found).items():
        got = fact(found[i], r)
        if isinstance(got, str):
            held[got] = held.get(got, 0) + 1
            continue
        lists[got[0]][i] = got[1]
    section = {"note": NOTE, **{k: [v[i] for i in sorted(v)] for k, v in lists.items()}}
    if section != sec:
        write_section(p, "landmarks", section)
        if truth.get("readers", {}).get("landmarks") != READER:
            write_section(p, "readers", {**truth["readers"], "landmarks": READER})
    log(f"data/truth.json landmarks: {len(section['buildings'])} buildings, {len(section['structures'])} structures; held: "
        + (", ".join(f"{n} {k}" for k, n in held.items()) or "none"))
    return section


def box(x0, y0, x1, y1, z0, z1):
    """A box's top and four sides, faces out, (12, 3, 3) triangles."""
    a, b, cc, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)   # (counter-clockwise from above)
    out = [[(*a, z1), (*b, z1), (*cc, z1)], [(*a, z1), (*cc, z1), (*d, z1)]]
    for p, q in ((a, b), (b, cc), (cc, d), (d, a)):
        out += [[(*p, z0), (*q, z0), (*q, z1)], [(*p, z0), (*q, z1), (*p, z1)]]
    return out


def columns(cells, blocks, frame, width=None):
    """A structure drawn as a column per BLOCK m block ((row, col) of `cells`): from the terrain's lowest in it to the
    surface's highest, x, y, z in the city frame; (k, 3, 3) triangles, the top and the four sides, faces out. `width`:
    a column that wide at each block's middle instead (a mast, a spire, a chimney)."""
    corner, out = blocks["corner"], []
    for r, c in cells:
        z0, z1 = float(blocks["tmin"][r, c]), float(blocks["zs"][r, c])
        if not (z1 > z0):
            continue
        (x0, x1), (y0, y1) = frame.from_jtsk(np.array([corner[0] + c * BLOCK, corner[0] + (c + 1) * BLOCK]),
                                              np.array([corner[1] - (r + 1) * BLOCK, corner[1] - r * BLOCK]))
        if width:
            mx, my, w = (x0 + x1) / 2, (y0 + y1) / 2, width / 2
            x0, x1, y0, y1 = mx - w, mx + w, my - w, my + w
        out += box(float(x0), float(y0), float(x1), float(y1), z0, z1)
    return np.asarray(out, float).reshape(-1, 3, 3)


def chimney(lo, hi):
    """A feature of the 3D buildings shaped as a chimney (CHIMNEY), by its box."""
    side = float(max(hi[0] - lo[0], hi[1] - lo[1]))
    return CHIMNEY[0] <= side <= CHIMNEY[1] and hi[2] - lo[2] >= CHIMNEY[2] * side


def encode(tris, q=Q):
    """One landmark's triangles as the file keeps them: (its origin (x, y, z), its distinct corners at `q` m from the
    origin (int16 x3), the triangles' corners (uint16 x3)); a triangle the rounding folds to a line is left out."""
    v = np.round(np.asarray(tris, float).reshape(-1, 3) / q).astype(np.int64)
    o = v.min(axis=0)
    u, inv = np.unique(v - o, axis=0, return_inverse=True)
    if len(u) > 65535 or u.max() > 32767:
        raise ValueError(f"a landmark of {len(u)} corners, {u.max() * q:.0f} m across: more than the file's int16 and "
                         f"uint16 keep")
    t = inv.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return o * q, u.astype("<i2"), t.astype("<u2")


def silhouette(blocks, frame, n=SIL):
    """The terrain's mean over n x n BLOCK m blocks, the whole surface model's extent: {x0, y0 (its north-west corner in
    the city frame), step, w, h, z0, unit, none}, and the heights (uint16, rows from the north)."""
    t = blocks["tmean"]
    H, W = t.shape[0] // n, t.shape[1] // n
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)   # (a cell of no terrain: none)
        z = np.nanmean(t[:H * n, :W * n].reshape(H, n, W, n), axis=(1, 3))
    z0 = float(np.floor(np.nanmin(z)))
    q = np.where(np.isnan(z), SIL_NONE, np.clip(np.round((z - z0) / SIL_UNIT), 0, SIL_NONE - 1)).astype("<u2")
    x0, y0 = (float(v) for v in frame.from_jtsk(blocks["corner"][0], blocks["corner"][1]))
    return {"x0": round(x0, 2), "y0": round(y0, 2), "step": n * BLOCK, "w": W, "h": H, "z0": z0, "unit": SIL_UNIT,
            "none": SIL_NONE}, q


def build(root=ROOT, raw=RAW, out=None, log=print):
    """data/tiles/landmarks.bin: every landmark of the rule seen from a track, less the buildings the review says are
    gone, with the structures it says are landmarks, and the terrain's silhouette. Returns the header."""
    import tile_file
    from atomic import replacing
    m = measure(root, raw, log)
    b, frame, blocks = m["b"], m["frame"], m["blocks"]
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        sec = json.load(f).get("landmarks", {})
    gone = {i for f in sec.get("buildings", []) if not f["landmark"] for i in [f["id"], *f.get("members", [])]}
    items, kept = [], []   # (id, triangles, height, base); the gone chimneys kept
    for i in np.flatnonzero(m["seen"]):
        fid = f"b3d:{int(b['id'][i])}"
        if fid in gone and chimney(b["lo"][i], b["hi"][i]):
            kept.append(fid)
        elif fid in gone:
            continue
        items.append((fid, b["tris"][b["id"][i]], b["hi"][i, 2] - b["lo"][i, 2], b["lo"][i, 2]))
    if kept:
        log(f"kept, chimneys the review found gone: {', '.join(kept)}")
    st = {f"dsm@{s['e']:.0f},{s['n']:.0f}": s for s in m["structures"]}
    lab = labels(blocks["top"]) if any(f["landmark"] for f in sec.get("structures", [])) else None
    for f in sec.get("structures", []):
        s = st.get(f["id"])
        if not f["landmark"]:
            continue
        if s is None:   # (the surface's structure is no longer where the answer was given: the answer is held)
            log(f"held: {f['id']}: no structure of the surface there now")
            continue
        if f["what"] == "tower":   # (a column at its highest block: a mast or a spire on a building the model has)
            corner = blocks["corner"]
            cells = [(int((corner[1] - s["n"]) // BLOCK), int((s["e"] - corner[0]) // BLOCK))]
            t = columns(cells, blocks, frame, TOWER)
        else:
            r0, r1, c0, c1 = s["box"]
            rr, cc = np.nonzero(lab[r0:r1, c0:c1] == s["label"])
            t = columns(zip((rr + r0).tolist(), (cc + c0).tolist()), blocks, frame)
        if len(t):
            items.append((f["id"], t, float(t[:, :, 2].max() - t[:, :, 2].min()), float(t[:, :, 2].min())))
    head = {"layer": "landmarks", "q": Q, "rule": [TALL, HIGH, RISE], "ground": round(m["ground"], 1), "ids": [],
            "o": [], "nv": [], "nt": [], "c": [], "h": [], "base": []}
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        head["graph"] = json.load(f)["build"]
    vs, ts = [], []
    for fid, t, h, base in items:
        o, u, tri = encode(t)
        lo, hi = u.min(axis=0) * Q + o, u.max(axis=0) * Q + o
        head["ids"].append(fid)
        head["o"] += [round(float(v), 2) for v in o]
        head["nv"].append(len(u))
        head["nt"].append(len(tri))
        head["c"] += [round(float(lo[0] + hi[0]) / 2, 1), round(float(lo[1] + hi[1]) / 2, 1)]
        head["h"].append(round(float(h), 1))
        head["base"].append(round(float(base), 1))
        vs.append(u.tobytes())
        ts.append(tri.tobytes())
    head["sil"], sil = silhouette(blocks, frame)
    blob = tile_file.pack(head, b"".join(vs) + b"".join(ts) + sil.tobytes())
    path = out or os.path.join(root, "data", "tiles", "landmarks.bin")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "wb") as fh:
        fh.write(blob)
    log(f"{os.path.relpath(path, root)}: {len(items)} landmarks ({len(gone) - len(kept)} gone by the review), "
        f"{sum(head['nt'])} triangles, {sum(head['nv'])} corners; the silhouette {head['sil']['w']} x {head['sil']['h']} "
        f"at {head['sil']['step']} m; {len(blob) / 1e6:.2f} MB")
    return head


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--review", action="store_true", help="write the review set")
    ap.add_argument("--import", dest="imp", action="store_true", help="its answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    ap.add_argument("--build", action="store_true", help="data/tiles/landmarks.bin, the page's landmarks and silhouette")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        import_answers(reviews=a.reviews)
        return 0
    if a.build:
        build(log=lambda s: print(s, flush=True))
        return 0
    m = measure(log=lambda s: print(s, flush=True))
    b, lm, seen = m["b"], m["picked"], m["seen"]
    tris = np.array([len(m["b"]["tris"][f]) for f in b["id"][seen]])
    print(f"the rule's landmarks: {int(lm.sum())}, seen from a track {int(seen.sum())} ({int(tris.sum())} triangles); "
          f"under {HIGH:.0f} m in the surface {int((m['surface'] < HIGH).sum())}, and {DROP:.0f} m under the model "
          f"{int(((m['surface'] < HIGH) & (m['surface'] < b['hi'][:, 2] - b['lo'][:, 2] - DROP)).sum())}")
    st = m["structures"]
    print(f"the surface's structures of {TALL:.0f} m seen: {sum(s['track'] <= SEEN for s in st)}, of them with no "
          f"building of the model {sum(s['track'] <= SEEN and not s['model'] for s in st)}, asked {sum(asked(s) for s in st)}")
    if a.review:
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            found = cards(m, json.load(f))
        print(f"{len(found)} cards ({sum(c['kind'] == KIND_LOW for c in found)} {KIND_LOW}, "
              f"{sum(c['kind'] == KIND_NEW for c in found)} {KIND_NEW}) -> {write_set(found)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
