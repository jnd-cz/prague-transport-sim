# SPDX-License-Identifier: AGPL-3.0-or-later
"""The placement record's numbers (#1150, docs/decisions/2026-12-09-placement-record.md): what stands where today,
file by file and tile by tile, the same things written as the record's two cuts, and an estimate for the whole city.

    python -I tools/heavy.py --shared 3,4 --expect 10m "#1150 bench" -- python -P -E tools/bench/placement_record.py --json OUT
    python -P -E tools/bench/placement_record.py [--osm PATH|none] [--json OUT] [--quick] [--threads 4]

**Today** (`files`, `facts`, `tiles`): each city file that says where something stands, its bytes (raw and brotli at
deploy.py's quality 11) and its records per kind; data/truth.json's facts that place a thing; each tile layer of
data/tiles.json, its files, bytes and records, and the bytes of a tile's objects (every layer but the ground).

**The record** (`record`): the same things as records of the one shape (`build_records`): an id, a kind, the place
(x, y in the city frame, z the build's height), a heading, what it stands on, the source and the kind's own fields.
Cut two ways: by the tile the place lies in (the tile's objects file: the records, with the buildings' meshes, the
rails, decks, tunnels and zebra bars beside them as today's payloads) and by (edge, m, dir) for the kinds a rule
reads (sorted by edge and m). A tile's record section is written in each of FORMS (`section`): all JSON as today's
features layer, numbers as little-endian arrays, and the tile container's integer differences with each group on the
lattice its source gives (`lattice`: the cm where all its places are whole cm, else the mm), with and without ids. Buildings, trees and walls carry no id today (tools/geoportal.py drops the
models' and the register's): they get distinct stand-ins of ID_DIGITS digits, the most real ids could cost.

**Heights** (`heights`): the drawn records inside a deck's outline (the survey's areas of level 1 or more) against the
deck, and the catenary supports against the rail of the track each carries.

**The city** (`city`, needs the OSM extract: --osm, default raw/osm/praha.osm.pbf, else the main checkout's): Prague's
boundary (OSM relation PRAHA_REL), the 500 m tiles over it, and per kind group a proxy counted within the group's
reach of a track (the 98th percentile of its records' distance to the nearest edge) against the whole city: road
length (the survey's points, railings, shelters), area (trees), OSM's own nodes (OSM's furniture), buildings,
signalled nodes (car and walkers' heads). The tram's own kinds stay as they are.

--quick skips brotli of today's tile layers (the slow part, ~2 min); --json writes every number.
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import struct
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import brotli
import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import geo  # noqa: E402
import tile_file  # noqa: E402
from city_placement import Net  # noqa: E402

DATA = os.path.join(ROOT, "data")
PRAHA_REL = 435514     # OSM: Praha, boundary=administrative, admin_level=8
ID_DIGITS = 9          # a stand-in id's digits where the build drops the source's (buildings, trees)
QUALITY = 11           # tools/deploy.py
# the city files that say where something stands (#1150's "Now"), and the junctions and rests that point at them
FILES = ["placement", "features", "heads", "platforms", "stops", "geo", "decks", "structures", "junctions", "rests"]

# kind -> the cuts it goes to: "t" the tile's objects file (drawn), "e" the edge and junction index (a rule reads it)
CUTS = {"tram_stop_line": "e", "stop_point": "e", "contact": "te", "indicator": "te", "track_crossing": "e",
        "car_stop_line": "e", "walk_stop_line": "e", "tram_head": "t", "car_head": "t", "walk_head": "t",
        "signal_pole": "t", "stop_sign": "te"}   # every other kind: "t"


def brot(b):
    return len(brotli.compress(b, quality=QUALITY))


def jbytes(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load(name):
    p = os.path.join(DATA, f"city.{name}.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def span(v):
    """'a' or 'a-b': the least and the most of v."""
    a, b = min(v), max(v)
    return f"{a:g}" if a == b else f"{a:g}-{b:g}"


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))] if v else 0


# ------------------------------------------------------------------------------------------------ today: the files
def file_kinds(name, j):
    """{list: records} of a city file, as the placement record would count them."""
    if name == "placement":
        return {k: len(j[k]) for k in ("signals", "stops", "switches", "crossings", "roads", "supports", "shelters") if k in j}
    if name == "features":
        c = Counter()
        for g in j["groups"]:
            c[g["kind"]] += len(g["id"])
        return dict(c.most_common())
    if name == "heads":
        return {f"heads:{k}": v for k, v in Counter(h["kind"] for h in j["heads"]).items()}
    if name == "platforms":
        return {"platforms": len(j["platforms"]), "points": len(j["points"])}
    if name == "stops":
        return {"stops": len(j["stops"])}
    if name == "geo":
        return {"trees": len(j["trees"]), "walls": len(j["walls"]),
                "buildings": sum(len(c["b"]) for c in j["buildings"]["chunks"])}
    if name in ("decks", "structures"):
        return {k: sum(len(x) for x in v) if all(isinstance(x, list) for x in v) else len(v)
                for k, v in j.items() if isinstance(v, list)}
    if name == "junctions":
        return {"junctions": len(j["junctions"]), "groups": sum(len(x["groups"]) for x in j["junctions"])}
    return {k: len(v) for k, v in j.items() if isinstance(v, list)}


def measure_files(pool):
    out = {}
    for n in FILES:
        p = os.path.join(DATA, f"city.{n}.json")
        if not os.path.exists(p):
            out[n] = None
            continue
        raw = open(p, "rb").read()
        out[n] = {"bytes": len(raw), "brotli": pool.submit(brot, raw), "kinds": file_kinds(n, json.loads(raw))}
    bld = os.path.join(DATA, "city.bld.bin")
    if os.path.exists(bld):
        raw = open(bld, "rb").read()
        out["bld.bin"] = {"bytes": len(raw), "brotli": pool.submit(brot, raw), "kinds": {}}
    for v in out.values():
        if v:
            v["brotli"] = v["brotli"].result()
    return out


# ------------------------------------------------------------------------------------------------ today: the tiles
def measure_tiles(pool, quick):
    index = tile_file.load_index()
    layers = defaultdict(lambda: {"files": 0, "bytes": 0, "brotli": 0, "count": 0})
    per_tile = {}
    jobs = []
    for t in index["tiles"]:
        objs, files = 0, 0
        for L, v in t.items():
            if not (isinstance(v, dict) and "bytes" in v):
                continue
            files += 1
            d = layers[L]
            d["files"] += 1
            d["bytes"] += v["bytes"]
            d["count"] += v.get("count", 0) or v.get("triangles", 0) or 0
            if L != "ground":
                objs += v["bytes"]
                if not quick:
                    jobs.append((L, pool.submit(lambda n=t["name"], L=L: brot(open(tile_file.path(n, L), "rb").read()))))
        per_tile[t["name"]] = {"files": files, "objects": objs}
    for L, f in jobs:
        layers[L]["brotli"] += f.result()
    return index, dict(layers), per_tile


# ------------------------------------------------------------------------------------------------ today: the facts
PLACING = {"features": "facts", "stopSigns": "signs", "tramSignals": "facts", "streetHeads": "facts", "tractionPoles": "poles"}


def placing_facts():
    """{section: facts} of data/truth.json's sections that place, move or drop a thing (§4's changes)."""
    with open(os.path.join(DATA, "truth.json"), encoding="utf-8") as f:
        t = json.load(f)
    return {k: len(t.get(k, {}).get(v, [])) for k, v in PLACING.items()}


# ------------------------------------------------------------------------------------------------ the records
def rec(_id, _kind, _src, _x, _y, _z=None, _h=None, _on="ground", _edge=None, **p):
    """A record: its fields, and `p` the kind's own (a name of those may be any word, `kind` and `edge` too)."""
    return {"id": _id, "kind": _kind, "src": _src, "x": _x, "y": _y, "z": _z, "h": _h, "on": _on, "edge": _edge, "p": p}


def stand_in(x, y):
    """A stand-in for a source's id the build drops (a tree's, a model's): ID_DIGITS digits from a hash of the place,
    as distinct and as unordered as real ids could be, so that they cost what real ids would at most."""
    h = hashlib.sha256(f"{float(x):.2f},{float(y):.2f}".encode()).digest()
    return str(10 ** (ID_DIGITS - 1) + int.from_bytes(h[:8], "little") % (9 * 10 ** (ID_DIGITS - 1)))


def heading_of(net, e, m, d):
    ux, uy = net.heading(e, m)
    if d < 0:
        ux, uy = -ux, -uy
    return round(math.degrees(math.atan2(ux, uy)) % 360, 1)


def build_records(index, net, heights):
    """Every placed thing of today's city files and tile layers as a record of the one shape. Returns (records,
    notes): notes counts what merged into an existing record and what stays outside the record."""
    R, notes = [], Counter()

    def rail_z(e, m):
        z = heights["z"][e] if heights else None
        if not z:
            return None
        i = min(len(z) - 1, max(0, int(round(m / heights["step"]))))
        return z[i] / 1000.0

    def on_edge(_id, _kind, _src, e, m, d, **p):
        x, y = net.at(e, m)
        R.append(rec(_id, _kind, _src, round(x, 3), round(y, 3), rail_z(e, m), heading_of(net, e, m, d or 1),
                     "edge", (e, round(m, 2), d), **p))

    # the tiles' features (the city's feature layer with each record's ground height)
    for t in index["tiles"]:
        if "features" not in t:
            continue
        h, _ = tile_file.unpack(open(tile_file.path(t["name"], "features"), "rb").read())
        for g in h["groups"]:
            n = len(g["id"])
            cols = [k for k, v in g.items() if isinstance(v, list) and len(v) == n and k not in ("id", "xy", "gz", "heading")]
            for i in range(n):
                hd = g["heading"][i] if "heading" in g else None
                R.append(rec(g["id"][i], g["kind"], g["source"], g["xy"][2 * i], g["xy"][2 * i + 1], g["gz"][i], hd,
                             g["mount"], None, **{c: g[c][i] for c in cols if g[c][i] is not None}))
    # trees (the tiles': place, kind, ground, scale, height, crown) and buildings (a model each, its mesh a blob)
    for t in index["tiles"]:
        if "trees" in t:
            h, _ = tile_file.unpack(open(tile_file.path(t["name"], "trees"), "rb").read())
            for x, y, k, gz, *rest in h["trees"]:
                R.append(rec("tree:" + stand_in(x, y), "tree", "trees", x, y, gz, None, "ground", None, form=k, size=rest))
        if "buildings" in t:
            h, pay = tile_file.unpack(open(tile_file.path(t["name"], "buildings"), "rb").read())
            P = np.frombuffer(pay, dtype="<i2").reshape(-1, 3).astype(float) * h["q"] + np.asarray(h["o"])
            v = 0
            for bi, cnt in enumerate(h["b"]):
                c = P[v:v + cnt].mean(axis=0)
                k = (h.get("k") or [0] * len(h["b"]))[bi]
                R.append(rec("lod2:" + stand_in(*c[:2]), "bridge_model" if k == 1 else "building", "mosty3d" if k == 1 else "lod2",
                             round(float(c[0]), 2), round(float(c[1]), 2), round(float(P[v:v + cnt, 2].min()), 2), None,
                             "ground", None, cls=h["c"][bi], lift=h["lift"][bi], mesh=[v, cnt]))
                v += cnt
        if "walls" in t:
            h, _ = tile_file.unpack(open(tile_file.path(t["name"], "walls"), "rb").read())
            for w in h["walls"]:
                x, y, z = w["p"][0]
                R.append(rec("wall:" + stand_in(x, y), "retaining_wall", "walls", x, y, z, None, "ground", None,
                             line=[[round(a - x, 2), round(b - y, 2), round(c - z, 2)] for a, b, c in w["p"]], height=w["h"]))
    # the placement (city.placement.json): the markers the rules read, at their places on the track
    pl = load("placement")
    skip = {"id", "dir", "at", "s0", "point", "sign", "p0", "p1", "contact", "indicator", "on"}
    for s in pl["signals"]:
        e, m = s["at"]
        on_edge(s["id"], "tram_stop_line", "rule:" + s.get("rule", "placement"), e, m, s["dir"],
                **{k: v for k, v in s.items() if k not in skip})
    for s in pl["stops"]:
        e, m = s["point"]
        on_edge("stop_point:" + s["id"], "stop_point", "rule:stop", e, m, s["dir"], stop=s["id"],
                **{k: v for k, v in s.items() if k in ("request", "vienna", "side", "off")})
        if s.get("sign"):
            if s.get("signSrc") in ("dtmpoints", "zps"):
                notes["stop sign: the survey's record (merged)"] += 1
            else:
                e, m = s["sign"]
                on_edge("stop_sign:" + s["id"], "stop_sign", s.get("signSrc") or "rule:stop", e, m, s["dir"], stop=s["id"])
    for s in pl["switches"]:
        for k in ("contact", "indicator"):
            if not s.get(k):
                notes[f"switch without {k}"] += 1
                continue
            e, m = s[k]
            on_edge(f"{k}:{s['id']}", k, "rule:switch", e, m, s["dir"], switch=s["id"])
    for c in pl["crossings"]:
        e, m = c["on"][0]
        on_edge(c["id"], "track_crossing", "osm", e, m, 0, kind=c["kind"], also=c["on"][1:])
    notes["roads over the track: edge intervals, not records"] = len(pl["roads"])
    # the heads (city.heads.json): a head drawn on its pole; its stop line a marker on its graph
    hd = load("heads")
    poles = set()
    for x in hd["heads"]:
        k = x["kind"]
        rule = {f: x[f] for f in ("ctl", "group", "exits", "guards", "moves", "lanes", "button", "cls", "rule") if f in x}
        if k == "tram":
            e, m = x["at"]
            px, py = x.get("pole") or net.at(e, m)
            R.append(rec(x["id"], "tram_head", x.get("poleSrc", "rule"), px, py, rail_z(e, m), heading_of(net, e, m, x["dir"]),
                         x.get("poleId") or "pole", None, side=x.get("side"), off=x.get("off"), stopLine=x.get("osm") or x["id"]))
        else:
            px, py = x.get("pole") or x["stop"][:2]
            R.append(rec(x["id"], f"{k}_head", x.get("poleSrc", "rule"), px, py, None, None, x.get("poleId") or "pole", None,
                         **{f: x[f] for f in ("faces", "side", "off") if f in x}))
            st = x["stop"]
            if k == "car":   # [road edge, mm, dir] on the road graph
                R.append(rec("stop:" + x["id"], "car_stop_line", x.get("stopSrc", "rule"), None, None, None, None, "edge",
                             (st[0], st[1] / 1000, st[2]), head=x["id"], **rule))
            else:            # a walkers' stop: the crossing's end, on the footway graph
                R.append(rec("stop:" + x["id"], "walk_stop_line", x.get("basis", "rule"), st[0], st[1], None, None, "ground",
                             None, head=x["id"], walk=x.get("walk"), **rule))
        if x.get("pole") and not x.get("poleId"):
            key = (round(x["pole"][0], 1), round(x["pole"][1], 1))
            if key not in poles:
                poles.add(key)
                R.append(rec(f"signal_pole@{key[0]},{key[1]}", "signal_pole", "rule:pole", key[0], key[1], None, None, "ground", None))
        elif x.get("poleId"):
            notes["head on a survey pole (the pole's record exists)"] += 1
    return R, notes


# ------------------------------------------------------------------------------------------------ writing the cuts
OWN = {"kind", "src", "on", "n", "q", "id", "idPrefix", "onId", "xy", "z", "zNone", "h", "turned", "arrays", "at"}
# an id as a prefix and a number (`dtmp:1354617`, `osm:node/8598496988`); a number with leading zeros stays text
NUMBERED = re.compile(r"^(.*?\D|)([1-9]\d{0,17}|0)$")
FORMS = ("json", "json, cm", "arrays", "differences", "differences, mm", "differences, cm", "differences, no stand-in ids",
         "differences, no ids")
STAND_INS = {"tree", "building", "bridge_model", "retaining_wall"}   # the kinds whose ids are stand_in()s


def id_family(r):
    """Where a record's id comes from, for the ids' shares."""
    i = r["id"]
    if r["kind"] in STAND_INS:
        return "stand-ins for the trees', models' and walls' ids"
    if i.startswith("dtmp:"):
        return "dtmp: the archive survey's objectid (dtmp: and dtmp:ads:)"
    if ":ti:" in i:
        return "ti: the overhead-line supports' survey id"
    if i.startswith("osm:"):
        return "osm: OSM's node"
    if r["kind"] in ("tram_head", "car_head", "walk_head"):
        return "heads: OSM node and edge, way and node, crossing"
    if r["src"].startswith("rule") or "@" in i:
        return "a rule's: kind and place"
    return "others (" + r["src"] + ")"


def lattice(records):
    """A group's lattice, m: the centimetre where its source gives every place and height in whole centimetres (the
    survey, the registers, the models, OSM's as the build rounds it), else the millimetre, the data model's (§1): what a
    rule computes, or the build moves (a rosette put on its wall). From the places themselves, so nothing is rounded.
    (The tiles' corners are whole metres: a place on the cm is on the cm from its corner too.)"""
    def cm(v):
        return v is None or abs(v * 100 - round(v * 100)) < 1e-6
    return 0.01 if all(cm(r["x"]) and cm(r["y"]) and cm(r["z"]) for r in records) else 0.001


def zigzag(a):
    a = np.asarray(a, dtype=np.int64)
    return ((a << 1) ^ (a >> 63)).astype(np.uint64)


def varint(a):
    out = bytearray()
    for v in np.asarray(a, dtype=np.uint64).tolist():
        while v >= 0x80:
            out.append(v & 0x7F | 0x80)
            v >>= 7
        out.append(v)
    return bytes(out)


def groups_of(records):
    """[((kind, src, on), records)], `on` "record" where a record stands on another one."""
    groups = defaultdict(list)
    for r in records:
        groups[(r["kind"], r["src"], r["on"] if isinstance(r["on"], str) and ":" not in r["on"] else "record")].append(r)
    return sorted(groups.items())


def section(records, x0, y0, form="differences"):
    """A tile's record section (FORMS): the records in groups by (kind, src, on), column by column, places from the
    tile's south-west corner, z over 0, a heading in tenths of a degree; the kind's own fields as JSON columns.
    - json: every column JSON, places and z in mm (today's features layer, widened to every kind); "json, cm" on the cm;
    - arrays: places, z and headings as little-endian int32 and int16 after the JSON header, in mm;
    - differences: the tile container's form (docs/decisions/2026-11-06-tile-container.md): each group on the
      lattice its source gives (`q`, lattice()), its records row by row, x, y and z as zigzag varints of the difference to the record
      before, the heading as a varint (0 none), and the ids, where they share a prefix and end in a number, as that
      number's differences; "differences, mm" and ", cm" every group on one lattice; "differences, no stand-in ids" without the
      stand-ins' ids (STAND_INS), "differences, no ids" without any, for their shares."""
    head, pay = [], []
    for (kind, src, on), rs in groups_of(records):
        g = {"kind": kind, "src": src, "on": on, "n": len(rs)}
        H = [r["h"] for r in rs]
        turned = any(h is not None for h in H)
        if form in ("json", "json, cm", "arrays"):
            g["id"] = [r["id"] for r in rs]
            u = 100 if form == "json, cm" else 1000
            if u == 100:
                g["q"] = 0.01
            xy = [round((r["x"] - x0) * u) for r in rs] + [round((r["y"] - y0) * u) for r in rs]
            z = [round(r["z"] * u) if r["z"] is not None else -2**31 for r in rs]
            hh = [round(h * 10) if h is not None else -1 for h in H]
            if form == "arrays":
                g["arrays"] = ["xy:i4", "z:i4"] + (["h:i2"] if turned else [])
                pay.append(struct.pack(f"<{len(xy)}i", *xy) + struct.pack(f"<{len(z)}i", *z))
                if turned:
                    pay.append(struct.pack(f"<{len(hh)}h", *hh))
            else:
                g["xy"], g["z"] = xy, z
                if turned:
                    g["h"] = hh
        else:
            q = g["q"] = {"differences, mm": 0.001, "differences, cm": 0.01}.get(form) or lattice(rs)
            X = np.array([round((r["x"] - x0) / q) for r in rs], np.int64)
            Y = np.array([round((r["y"] - y0) / q) for r in rs], np.int64)
            o = np.lexsort((X, Y))
            rs, X, Y, H = [rs[i] for i in o], X[o], Y[o], [H[i] for i in o]
            Z = np.array([round(r["z"] / q) if r["z"] is not None else 0 for r in rs], np.int64)
            ids = form in ("differences", "differences, mm", "differences, cm")
            if ids or form == "differences, no stand-in ids" and kind not in STAND_INS:
                m = [NUMBERED.match(r["id"]) for r in rs]
                if all(m):   # (a prefix table; with more than one, each record's prefix index first, and each number
                    # the difference to the number before it of the same prefix: `dtmp:` and `dtmp:ads:` are two
                    # layers of the archive, numbered apart, in one group)
                    pre = sorted({x.group(1) for x in m})
                    g["idPrefix"] = pre[0] if len(pre) == 1 else pre
                    k = [pre.index(x.group(1)) for x in m] if len(pre) > 1 else [0] * len(m)
                    last, d = [0] * len(pre), []
                    for i, x in zip(k, m):
                        v = int(x.group(2))
                        d.append(v - last[i])
                        last[i] = v
                    pay.append((varint(k) if len(pre) > 1 else b"") + varint(zigzag(d)))
                else:
                    g["id"] = [r["id"] for r in rs]
            g["zNone"] = [i for i, r in enumerate(rs) if r["z"] is None] or None
            pay.append(varint(zigzag(np.diff(X, prepend=0))) + varint(zigzag(np.diff(Y, prepend=0))) +
                       varint(zigzag(np.diff(Z, prepend=0))))
            if turned:
                g["turned"] = 1   # (the headings follow the places)
                pay.append(varint([0 if h is None else round(h * 10) + 1 for h in H]))
        if on == "record":
            g["onId"] = [r["on"] for r in rs]
        for k in sorted({k for r in rs for k in r["p"]}):   # (a kind's own field named as a group's key: `_` before it)
            g[k if k not in OWN else "_" + k] = [r["p"].get(k) for r in rs]
        head.append({k: v for k, v in g.items() if v is not None})
    return tile_file.pack({"groups": head}, b"".join(pay))


def edge_cut(records):
    """The index the rules read: per kind, its records in the order of their edge and m along it, each with its id,
    (edge, m in cm, dir) and the rule's fields; a marker off the graphs' edges (a walkers' stop at its crossing's end)
    keeps its place (mm) and the build's order, its crossing's two ends together (sorted by place they are 2 % more)."""
    out = defaultdict(lambda: defaultdict(list))
    rs = [r for r in records if "e" in CUTS.get(r["kind"], "t")]
    rs.sort(key=lambda r: (r["kind"],) + ((0, r["edge"][0], r["edge"][1]) if r["edge"] else (1, 0, 0)))
    for r in rs:
        g = out[r["kind"]]
        g["id"].append(r["id"])
        if r["edge"]:
            e, m, d = r["edge"]
            g["at"] += [e, round(m * 100), d]
        else:
            g["at"] += [round(r["x"] * 1000), round(r["y"] * 1000), 0]
        for k, v in r["p"].items():
            g.setdefault(k if k not in OWN else "_" + k, [None] * (len(g["id"]) - 1)).append(v)
        for k in g:
            if k not in ("id", "at") and len(g[k]) < len(g["id"]):
                g[k].append(None)
    return jbytes(out)


def measure_record(records, index, pool):
    T = geo.TILE
    by_tile = defaultdict(list)
    off = 0
    for r in records:
        if "t" not in CUTS.get(r["kind"], "t") or r["x"] is None:
            if r["x"] is None:
                off += 1
            continue
        e, n = geo.tile_index(r["x"], r["y"])
        by_tile[(int(e), int(n))].append(r)
    kinds = Counter(r["kind"] for r in records)
    per_kind_bytes = Counter()
    tiles = {}
    jobs = []
    for (e, n), rs in by_tile.items():
        x0, y0 = e * T - geo.ORIGIN[0], n * T - geo.ORIGIN[1]
        name = geo.tile_name(e, n)
        tiles[name] = {"records": len(rs)}
        for f in FORMS:
            b = section(rs, x0, y0, f)
            tiles[name][f] = len(b)
            jobs.append((name, f, pool.submit(brot, b)))
    for name, f, fut in jobs:
        tiles[name][f + " br"] = fut.result()
    # the lattices the differences form took: records by their group's lattice, and by source on the mm
    lat, mm_by = Counter(), Counter()
    for rs in by_tile.values():
        for _, g in groups_of(rs):
            q = lattice(g)
            lat["cm" if q == 0.01 else "mm"] += len(g)
            if q == 0.001:
                mm_by[f"{g[0]['src']} {g[0]['kind']}"] += len(g)
    # bytes per kind: each kind's records alone, one section per tile, summed (differences, brotli)
    by_kind_tile = defaultdict(lambda: defaultdict(list))
    for (e, n), rs in by_tile.items():
        for r in rs:
            by_kind_tile[r["kind"]][(e, n)].append(r)
    fut = {}
    for k, tl in by_kind_tile.items():
        fut[k] = [pool.submit(lambda rs=rs, e=e, n=n: (lambda b: (len(b), brot(b)))(
            section(rs, e * T - geo.ORIGIN[0], n * T - geo.ORIGIN[1]))) for (e, n), rs in tl.items()]
    for k, fs in fut.items():
        rs = [f.result() for f in fs]
        per_kind_bytes[k] = (sum(a for a, _ in rs), sum(b for _, b in rs))
    # what each family's ids cost: the tiles' sections (differences, brotli) with that family's ids left out
    whole = sum(tiles[t]["differences br"] for t in tiles)
    id_share = {}
    for f in sorted({id_family(r) for rs in by_tile.values() for r in rs}):
        bs = [section([dict(r, id="") if id_family(r) == f else r for r in rs], e * T - geo.ORIGIN[0], n * T - geo.ORIGIN[1])
              for (e, n), rs in by_tile.items()]
        nf = sum(1 for rs in by_tile.values() for r in rs if id_family(r) == f)
        ex = next(r["id"] for rs in by_tile.values() for r in rs if id_family(r) == f)
        id_share[f] = {"records": nf, "example": ex, "brotli": whole - sum(pool.map(brot, bs))}
    E = edge_cut(records)
    ek = Counter(r["kind"] for r in records if "e" in CUTS.get(r["kind"], "t"))
    return {"kinds": dict(kinds.most_common()), "kindBytes": {k: list(v) for k, v in per_kind_bytes.items()},
            "tiles": tiles, "idShare": id_share, "lattices": {"records": dict(lat), "mmBy": dict(mm_by.most_common())}, "edge": {"records": sum(ek.values()), "kinds": dict(ek), "bytes": len(E), "brotli": brot(E)},
            "offTile": off, "notIndexed": sorted(set(tiles) - {t["name"] for t in index["tiles"]})}


# ------------------------------------------------------------------------------------------------ heights (§3)
def deck_z(ring, x, y):
    """A deck's height at (x, y) from its outline's corners, by inverse distance to the fourth power (as the page reads
    a deck, tools/zps_decks.py PageDecks)."""
    d = np.hypot(ring[:, 0] - x, ring[:, 1] - y)
    if d.min() < 0.05:
        return float(ring[d.argmin(), 2])
    w = 1 / d ** 4
    return float((w * ring[:, 2]).sum() / w.sum())


def heights_check(records, net, heights):
    """What the build's height (the tiles' ground under a record, `gz`) does where a deck stands over the ground: the
    drawn records inside an outline of the survey's areas of level 1 or more (data/city.dtm.json), each against the
    highest deck there; and the catenary supports against the rail of the track each one carries (its `edge`), the one
    check with an answer of its own."""
    dtm = load("dtm")
    decks = [(a["c"], np.asarray(a["r"], float)) for a in dtm["areas"] if a.get("l", 0) >= 1 and len(a["r"]) >= 3]
    polys = [shapely.Polygon(r[:, :2]) for _, r in decks]
    keep = [i for i, p in enumerate(polys) if p.is_valid and p.area > 0]
    decks, polys = [decks[i] for i in keep], [polys[i] for i in keep]
    tree = shapely.STRtree(polys)
    recs = [r for r in records if r["x"] is not None and r["z"] is not None and "t" in CUTS.get(r["kind"], "t")]
    pi, ai = tree.query(shapely.points(np.array([[r["x"], r["y"]] for r in recs])), predicate="within")
    over = defaultdict(list)
    for p, a in zip(pi.tolist(), ai.tolist()):
        over[p].append(a)
    under, near, cls = Counter(), 0, Counter()
    gaps = []
    for p, aa in over.items():
        r = recs[p]
        a = max(aa, key=lambda a: deck_z(decks[a][1], r["x"], r["y"]))
        d = deck_z(decks[a][1], r["x"], r["y"]) - r["z"]
        if d > 2:
            under[r["kind"]] += 1
            cls[decks[a][0]] += 1
            gaps.append(d)
        elif d >= -2:
            near += 1
    out = {"records": len(recs), "decks": len(decks), "inside": len(over), "near": near, "under": sum(under.values()),
           "underKinds": dict(under.most_common()), "underClasses": dict(cls.most_common()),
           "underMedian": round(float(np.median(gaps)), 1) if gaps else None}
    # the catenary supports against their own track's rail
    n, low, low5, high, src, cells = 0, 0, 0, 0, Counter(), Counter()
    for r in records:
        if r["kind"] != "catenary_pole" or r["z"] is None or r["p"].get("edge") is None:
            continue
        e = int(r["p"]["edge"])
        z = heights["z"][e] if heights else None
        if not z:
            continue
        rail = z[min(len(z) - 1, int(round(net.project(e, r["x"], r["y"]) / heights["step"])))] / 1000.0
        n += 1
        d = rail - r["z"]
        if d > 2:
            low += 1
            low5 += d > 5
            src[r["src"]] += 1
            cells[(round(r["x"] / 500) * 500, round(r["y"] / 500) * 500)] += 1
        elif d < -2:
            high += 1
    out["supports"] = {"n": n, "under2": low, "under5": low5, "over2": high, "underSources": dict(src.most_common()),
                       "underWhere": [[x, y, c] for (x, y), c in cells.most_common(8)]}
    return out


# ------------------------------------------------------------------------------------------------ the whole city
def city_estimate(osm, net, records):
    """Prague's area and tiles, and per kind its count today, its reach, its proxy and the factor from the proxy's
    count near the track to the whole city's. One pass over the extract; every point projected in one call; a way
    measured by its segments' middles (inside Prague, how far from a track)."""
    import osmium
    proj = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(osm))), "proj")
    if not geo.have_grid() and os.path.exists(os.path.join(proj, geo.GRID)):
        geo.GRID_DIR = proj   # (a worktree without raw/: the shift grid beside the extract it reads)
    F = geo.Frame()
    t0 = time.time()
    outer = set()
    for o in osmium.FileProcessor(osm, osmium.osm.RELATION):
        if o.id == PRAHA_REL:   # (an object lives only while the file is read: its members are taken here)
            outer = {m.ref for m in o.members if m.type == "w" and m.role in ("outer", "")}
            break
    CAR = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
           "service", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "pedestrian"}
    FOOT = {"footway", "path", "steps", "cycleway"}
    NODE_KINDS = {("amenity", "bench"): "bench", ("amenity", "waste_basket"): "waste_basket",
                  ("amenity", "bicycle_parking"): "bicycle_parking", ("amenity", "post_box"): "post_box",
                  ("barrier", "bollard"): "bollard", ("advertising", "column"): "advertising_column",
                  ("highway", "traffic_signals"): "signals", ("crossing", "traffic_signals"): "signals",
                  ("highway", "bus_stop"): "bus_stop", ("highway", "street_lamp"): "street_lamp"}
    lat, lon = [], []                        # every point read, in turn
    ways = []                                # (what, first point, points): "bnd", "road", "bld"
    pts = defaultdict(list)                  # node kind -> point indices
    for o in osmium.FileProcessor(osm, osmium.osm.NODE | osmium.osm.WAY).with_locations():
        if o.is_node():
            for (k, v), name in NODE_KINDS.items():
                if o.tags.get(k) == v and o.location.valid():
                    pts[name].append(len(lat))
                    lat.append(o.location.lat)
                    lon.append(o.location.lon)
            continue
        hw = o.tags.get("highway")
        what = "bnd" if o.id in outer else "road" if (hw in CAR or hw in FOOT) else "bld" if "building" in o.tags else None
        if what is None:
            continue
        at = len(lat)
        for r in o.nodes:
            if r.location.valid():
                lat.append(r.location.lat)
                lon.append(r.location.lon)
        if len(lat) - at >= 2:
            ways.append((what, at, len(lat) - at))
        else:
            del lat[at:], lon[at:]
    X, Y = F.xy(np.asarray(lat), np.asarray(lon))
    XY = np.column_stack([X, Y])
    bnd = [shapely.LineString(XY[a:a + n]) for w, a, n in ways if w == "bnd"]
    poly = shapely.unary_union(list(shapely.get_parts(shapely.polygonize(bnd))))
    shapely.prepare(poly)
    seg_a = np.concatenate([np.arange(a, a + n - 1) for w, a, n in ways if w == "road"])
    mid = (XY[seg_a] + XY[seg_a + 1]) / 2
    seg_len = np.hypot(*(XY[seg_a + 1] - XY[seg_a]).T)
    bld = np.array([XY[a:a + n].mean(axis=0) for w, a, n in ways if w == "bld"])
    print(f"  the extract read in {time.time() - t0:.0f} s: Prague {poly.area / 1e6:.1f} km²", file=sys.stderr)
    # tiles over Prague
    x0, y0, x1, y1 = poly.bounds
    e0, n0 = (int(v) for v in geo.tile_index(x0, y0))
    e1, n1 = (int(v) for v in geo.tile_index(x1, y1))
    boxes = np.array([shapely.box(*geo.tile_box(e, n)) for e in range(e0, e1 + 1) for n in range(n0, n1 + 1)], dtype=object)
    ntiles = int(np.count_nonzero(shapely.intersects(boxes, poly)))
    tree = shapely.STRtree(net.lines)

    def dist(xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        if not len(xy):
            return np.zeros(0)
        _, d = tree.query_nearest(shapely.points(xy), return_distance=True, all_matches=False)
        return d

    def inside(xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        return shapely.contains_xy(poly, xy[:, 0], xy[:, 1]) if len(xy) else np.zeros(0, bool)
    road_in = inside(mid)
    road_d = dist(mid)
    road_city = float(seg_len[road_in].sum())
    bld_in = bld[inside(bld)]
    bld_d = dist(bld_in)
    node = {k: (lambda xy: (inside(xy), dist(xy)))(XY[np.asarray(v)]) for k, v in pts.items()}
    tracks = shapely.union_all(net.lines)
    area_near = {}
    # each kind's reach from its records, and its proxy's count near the track against the whole city's
    groups = defaultdict(list)
    for r in records:
        if r["x"] is not None:
            groups[r["kind"]].append((r["x"], r["y"]))
    TRAM = {"catenary_pole", "wall_rosette", "tram_stop_line", "stop_point", "stop_sign", "contact", "indicator",
            "track_crossing", "tram_head", "bridge_model"}
    OSMK = {"bench", "waste_basket", "bicycle_parking", "post_box", "bollard", "advertising_column"}
    SIGNALLED = {"car_head", "walk_head", "car_stop_line", "walk_stop_line", "signal_pole"}
    est = {}
    for k, xy in groups.items():
        n = len(xy)
        reach = int(math.ceil(float(np.percentile(dist(xy), 98)) / 25.0) * 25) or 25
        if k in TRAM:
            how, f = "the tram's own", 1.0
        elif k in OSMK or k in SIGNALLED:
            ins, d = node["signals" if k in SIGNALLED else k]
            how = "OSM signalled nodes" if k in SIGNALLED else f"OSM {k} nodes"
            f = int(np.count_nonzero(ins)) / max(1, int(np.count_nonzero(ins & (d <= reach))))
        elif k == "building":
            how, f = "OSM buildings", len(bld_in) / max(1, int(np.count_nonzero(bld_d <= reach)))
        elif k == "tree":
            if reach not in area_near:
                area_near[reach] = shapely.intersection(shapely.buffer(tracks, reach), poly).area
            how, f = "area", poly.area / max(1.0, area_near[reach])
        else:
            how, f = "road length", road_city / max(1.0, float(seg_len[road_in & (road_d <= reach)].sum()))
        est[k] = {"today": n, "reach": reach, "proxy": how, "factor": round(f, 2), "city": round(n * f)}
        if k == "tree":   # (the other proxy, for the range)
            est[k]["byRoad"] = round(road_city / max(1.0, float(seg_len[road_in & (road_d <= reach)].sum())), 2)
    ins, _ = node["bus_stop"]
    return {"area_km2": round(poly.area / 1e6, 1), "tiles": ntiles, "road_km": round(road_city / 1000),
            "buildings_osm": int(len(bld_in)), "kinds": est, "extra": {"OSM bus stops in Prague": int(np.count_nonzero(ins))},
            "seconds": round(time.time() - t0)}


# the city's table in the record, by kinds of one proxy and reach
GROUPS = {
    "trees": ["tree"],
    "valve caps, manholes, lights on poles": ["valve_cap", "manhole", "light_on_pole"],
    "buildings": ["building"],
    "gutter inlets, hydrant caps, signs, signals, poles": ["gutter_inlet", "hydrant_cap", "traffic_sign", "signal", "pole"],
    "the survey's other points (transformers, hydrants, booths, clocks …)": [
        "pole_low_voltage", "transformer", "hydrant", "light_on_building", "phone_booth", "warning_beacon",
        "decorative_light_on_pole", "clock", "lattice_mast", "fountain", "light_signal", "signal_on_building"],
    "OSM's benches, bins, stands, bollards, post boxes, columns": [
        "bench", "waste_basket", "bicycle_parking", "bollard", "post_box", "advertising_column"],
    "railings, shelters, retaining walls": ["railing", "shelter", "retaining_wall"],
    "heads, their poles, walkers' stop lines": ["walk_head", "walk_stop_line", "signal_pole", "car_head"],
    "the tram's own (supports, rosettes, markers, heads, bridge models)": [
        "catenary_pole", "track_crossing", "wall_rosette", "stop_sign", "tram_stop_line", "indicator", "contact",
        "tram_head", "stop_point", "bridge_model"],
}


# ------------------------------------------------------------------------------------------------ the report
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--osm", help="the OSM extract (default raw/osm/praha.osm.pbf, else the main checkout's)")
    ap.add_argument("--json", help="write every number here")
    ap.add_argument("--quick", action="store_true", help="no brotli of today's tile layers")
    ap.add_argument("--threads", type=int, default=4, help="brotli's threads (4: beside a running build)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    out = {}
    with ThreadPoolExecutor(a.threads) as pool:
        files = measure_files(pool)
        out["files"] = files
        print("## Today: the city files that say where something stands\n")
        print("| file | bytes | brotli | records |\n|---|---|---|---|")
        for n, v in files.items():
            if v is None:
                print(f"| city.{n}.json | (not in this data) | | |")
                continue
            ks = ", ".join(f"{k} {c:,}" for k, c in list(v["kinds"].items())[:12]) + (" …" if len(v["kinds"]) > 12 else "")
            if len(v["kinds"]) > 5:
                ks = f"{sum(v['kinds'].values()):,} of {len(v['kinds'])} kinds: {ks}"
            fn = n if n == "bld.bin" else f"city.{n}.json"
            print(f"| {fn} | {v['bytes']:,} | {v['brotli']:,} | {ks} |")
        pf = placing_facts()
        out["facts"] = pf
        print(f"\nThe facts that place a thing (data/truth.json): {sum(pf.values())},"
              f" {', '.join(f'{k} {v}' for k, v in pf.items())}.")
        index, layers, per_tile = measure_tiles(pool, a.quick)
        out["tiles"] = {"layers": layers, "tiles": len(index["tiles"])}
        print(f"\n## Today: the tiles ({len(index['tiles'])} in data/tiles.json)\n")
        print("| layer | files | bytes | brotli | count |\n|---|---|---|---|---|")
        for L, d in sorted(layers.items(), key=lambda kv: -kv[1]["bytes"]):
            print(f"| {L} | {d['files']:,} | {d['bytes']:,} | {d['brotli']:,} | {d['count']:,} |")
        obj = [v["objects"] for v in per_tile.values() if v["objects"]]
        nf = Counter(v["files"] for v in per_tile.values())
        out["tiles"]["objects"] = {"tiles": len(obj), "median": statistics.median(obj), "p95": pct(obj, 0.95), "max": max(obj),
                                   "sum": sum(obj), "filesPerTile": dict(sorted(nf.items()))}
        print(f"\nA tile's objects (every layer but the ground), {len(obj)} tiles with any: median {statistics.median(obj):,.0f} B,"
              f" 95th percentile {pct(obj, 0.95):,} B, largest {max(obj):,} B, all {sum(obj):,} B raw."
              f" Files a tile: {dict(sorted(nf.items()))}.")

        net = Net(load("graph"))
        records, notes = build_records(index, net, load("heights"))
        m = measure_record(records, index, pool)
        out["record"] = {k: v for k, v in m.items() if k != "tiles"}
        out["record"]["notes"] = dict(notes)
        print(f"\n## The record: {len(records):,} records, {len(m['kinds'])} kinds\n")
        print("| kind | records | cuts | tile section bytes (differences) | brotli | B/record brotli |\n|---|---|---|---|---|---|")
        for k, c in m["kinds"].items():
            b = m["kindBytes"].get(k, (0, 0))
            print(f"| {k} | {c:,} | {CUTS.get(k, 't')} | {b[0]:,} | {b[1]:,} | {b[1] / c:.1f} |")
        for k, v in notes.items():
            print(f"- {k}: {v:,}")
        print(f"- records with no place in the city frame (car stop lines on the road graph): {m['offTile']:,}")
        print(f"- tiles with records that data/tiles.json does not list: {len(m['notIndexed'])}")
        print(f"- the stand-in ids (trees, buildings, walls): {ID_DIGITS} digits from a hash of the place, distinct and unordered")
        tl = m["tiles"].values()
        tot = {k: sum(v[k] for v in tl) for k in ("records",) + FORMS + tuple(f + " br" for f in FORMS)}
        out["record"]["tileTotals"] = tot
        print(f"\nThe tile cut: {len(m['tiles'])} tiles, {tot['records']:,} records. Its sections, all tiles:\n")
        print("| form | bytes | brotli |\n|---|---|---|")
        for f in FORMS:
            print(f"| {f} | {tot[f]:,} | {tot[f + ' br']:,} |")
        print("\nThe ids' shares (the sections without that family's ids, against all; differences, brotli):\n")
        print("| ids | records | e.g. | brotli | B each |\n|---|---|---|---|---|")
        for f, v in sorted(m["idShare"].items(), key=lambda kv: -kv[1]["brotli"]):
            print(f"| {f} | {v['records']:,} | `{v['example']}` | {v['brotli']:,} | {v['brotli'] / v['records']:.2f} |")
        la = m["lattices"]
        print(f"\nThe differences form's lattices (a group on the cm where its source gives every place in whole cm):"
              f" records on the cm {la['records'].get('cm', 0):,}, on the mm {la['records'].get('mm', 0):,};"
              f" on the mm by source and kind: {la['mmBy']}.")
        bb = [v["differences br"] for v in tl]
        out["record"]["tileBr"] = {"tiles": len(bb), "median": statistics.median(bb), "p95": pct(bb, 0.95), "max": max(bb)}
        nr, nd = [v["records"] for v in tl], [v["differences"] for v in tl]
        out["record"]["tileRecords"] = {"median": statistics.median(nr), "p95": pct(nr, 0.95), "max": max(nr)}
        print(f"\nA tile's section (differences): brotli median {statistics.median(bb):,.0f} B, 95th {pct(bb, 0.95):,},"
              f" largest {max(bb):,}; decoded from median {statistics.median(nd):,.0f} B, 95th {pct(nd, 0.95):,},"
              f" largest {max(nd):,}. Records a tile: median {statistics.median(nr):,.0f}, 95th {pct(nr, 0.95):,},"
              f" largest {max(nr):,}.")
        rep = {L: layers.get(L, {}) for L in ("features", "trees", "walls")}
        rb = sum(d.get("bytes", 0) for d in rep.values())
        rbr = sum(d.get("brotli", 0) for d in rep.values())
        print(f"It stands for today's features, trees and walls layers ({rb:,} B, {rbr:,} brotli) and the buildings' tables;"
              " the buildings' meshes, rails, decks, tunnels and zebra bars stay payloads beside it.")
        e = m["edge"]
        pl, hd = files["placement"], files["heads"]
        print(f"The edge cut: {e['records']:,} records ({', '.join(f'{k} {v:,}' for k, v in e['kinds'].items())}),"
              f" {e['bytes']:,} B, {e['brotli']:,} brotli; today city.placement.json and city.heads.json are"
              f" {pl['bytes'] + hd['bytes']:,} B, {pl['brotli'] + hd['brotli']:,} brotli.")

        h = heights_check(records, net, load("heights"))
        out["heights"] = h
        s = h["supports"]
        print(f"\n## Heights: the build's ground under a record where a deck stands over it\n\n"
              f"Of the {h['records']:,} drawn records with a height, inside an outline of the survey's {h['decks']:,} areas"
              f" of level 1 or more: {h['inside']:,}; within 2 m of the deck {h['near']:,}, more than 2 m under it"
              f" {h['under']:,} (median {h['underMedian']} m), by kind {h['underKinds']}, by the deck's class"
              f" {h['underClasses']}.\n"
              f"Catenary supports against the rail of the track each carries: {s['n']:,}; more than 2 m under it"
              f" {s['under2']:,} (over 5 m: {s['under5']:,}; by source {s['underSources']}), more than 2 m over it {s['over2']:,}."
              f" Where those under stand (500 m cells, city frame: x, y, supports): {s['underWhere']}.")

    osm = None if a.osm == "none" else a.osm or next((p for p in (os.path.join(ROOT, "raw", "osm", "praha.osm.pbf"),
                                     os.path.join(os.path.dirname(ROOT), "transport-game", "raw", "osm", "praha.osm.pbf"))
                         if os.path.exists(p)), None)
    if osm:
        c = city_estimate(osm, net, records)
        out["city"] = c
        kb = m["kindBytes"]
        print(f"\n## The whole city: Prague {c['area_km2']} km², {c['tiles']:,} tiles of 500 m over it (today {len(index['tiles'])}),"
              f" {c['road_km']:,} km of roads and paths, {c['buildings_osm']:,} OSM buildings\n")
        print("| kind | today | reach m | proxy | × | city | brotli today | brotli city |\n|---|---|---|---|---|---|---|---|")
        tb = cb = 0
        for k, v in sorted(c["kinds"].items(), key=lambda kv: -kv[1]["city"]):
            b = kb.get(k, (0, 0))[1]
            tb += b
            cb += b * v["factor"]
            print(f"| {k} | {v['today']:,} | {v['reach']} | {v['proxy']} | {v['factor']} | {v['city']:,} | {b:,} | {round(b * v['factor']):,} |")
        print("\n| kinds | today | reach, m | proxy | × | the city |\n|---|---|---|---|---|---|")
        for g, ks in GROUPS.items():
            vs = [c["kinds"][k] for k in ks if k in c["kinds"]]
            if not vs:
                continue
            print(f"| {g} | {sum(v['today'] for v in vs):,} | {span([v['reach'] for v in vs])} |"
                  f" {', '.join(sorted({v['proxy'] for v in vs}))} | {span([v['factor'] for v in vs])} | {sum(v['city'] for v in vs):,} |")
        left = sorted(set(c["kinds"]) - {k for ks in GROUPS.values() for k in ks})
        if left:
            print(f"(in no group: {', '.join(left)})")
        tot = out["record"]["tileTotals"]
        whole = round(tot["differences br"] * cb / max(1, tb))   # (a kind alone compresses worse than a whole section)
        # (a car's stop line has no place in the city frame, only on the road graph: its head's factor)
        fe = {k: c["kinds"].get(k, c["kinds"].get(k.replace("_stop_line", "_head"), {"factor": 1.0}))["factor"]
              for k in m["edge"]["kinds"]}
        er = sum(m["edge"]["kinds"].values())
        ec = round(sum(n * fe[k] for k, n in m["edge"]["kinds"].items()))
        print(f"\nRecords: {sum(v['today'] for v in c['kinds'].values()):,} today, {sum(v['city'] for v in c['kinds'].values()):,}"
              f" for the city. The kinds' sections alone {tb:,} B brotli today, about {round(cb):,} for the city"
              f" ({cb / max(1, tb):.2f}×); the tiles' whole sections {tot['differences br']:,} B today, about {whole:,} for the city."
              f" The edge cut's kinds: {er:,} records today ({m['edge']['brotli']:,} B brotli), about {ec:,} for the city"
              f" (about {round(m['edge']['brotli'] * ec / max(1, er)):,} B). {c['extra']}")
        out["city"]["sectionsBrotli"] = {"kindsToday": tb, "kindsCity": round(cb), "today": tot["differences br"], "city": whole}
        if "tree" in c["kinds"]:
            v = c["kinds"]["tree"]
            print(f"Trees by the road length at their reach instead of the area: × {v['byRoad']}, {round(v['today'] * v['byRoad']):,}"
                  f" (by the area: {v['city']:,}): the register is fetched along the tracks only, so its whole count is not known.")
        out["city"]["edge"] = {"today": er, "city": ec, "brotliCity": round(m["edge"]["brotli"] * ec / max(1, er))}
    else:
        print("\n(no OSM extract: the whole city's estimate left out; --osm PATH)")
    print(f"\n({time.time() - t0:.0f} s)")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1, ensure_ascii=False, default=str)


if __name__ == "__main__":
    main()
