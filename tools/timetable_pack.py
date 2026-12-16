# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable pack (#1210, docs/decisions/2026-12-10-timetable-pack.md): a GTFS feed as two files of integer columns,
the network (agencies, routes, stops, shapes as shared stop-to-stop segments) and a timetable (stop sequences, time
profiles, trips with day masks, the trams' run chains) for a window of days; and back. The reference that the host's
writer (tools/timetable.php) and the page's reader (src/timetablePack.js) are held to.

    python -P -E tools/timetable_pack.py pack FEED.zip --out DIR [--first YYYY-MM-DD] [--days N]
        [--layout ORDER.json ...] [--into OLD_TIMETABLE.ttp --today YYYY-MM-DD] [--created ISO]
    python -P -E tools/timetable_pack.py show FILE.ttp

`pack` writes network-<crc>.ttp and timetable-<first>-<days>-<crc>.ttp into DIR (the crc: of the files' uncompressed
sections, so it follows the contents whatever zlib compressed them). `--into` merges: the old timetable's days before the
feed's first day (from the window's start, `--today` less KEEP_DAYS) stay as they were, the feed's days are the feed's.
The trams' runs come from tools/vehicle_runs.py's rules, with the run order borrowed from the `--layout` orders.

The format, in short (the decision note has every column):
  file    'TTPK', u16 version, u16 kind (1 network, 2 timetable), varint section count, per section its name, its
          compression (0 stored, 1 deflate-raw), raw and stored lengths, crc32 of the raw bytes; then the bodies
  section columns one after another, each its varint count and its values
  values  uv varint (LEB128), sv zigzag varint, d1 zigzag delta of the previous value in the column, d2 zigzag delta of
          the previous delta, s an index into the file's strings, o 0 for none else index + 1
"""
import argparse
import collections
import csv
import datetime as dt
import io
import json
import math
import os
import struct
import sys
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MAGIC = b"TTPK"
VERSION = 1
NETWORK, TIMETABLE = 1, 2
LATTICE = 100000      # coordinates in 1e-5 degree (1.1 m north, 0.7 m east; PID's shapes run ~1.5 m from a track)
KEEP_DAYS = 31        # days back a merged timetable keeps
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

# every section's columns, in their order: (name, encoding); `meta` lists them for a reader to check
COLUMNS = {
    NETWORK: {
        "agencies": [("id", "s"), ("name", "s"), ("url", "s"), ("timezone", "s")],
        "routes": [("id", "s"), ("agency", "o"), ("short", "s"), ("long", "s"), ("mode", "uv"), ("color", "uv"),
                   ("textColor", "uv"), ("flags", "uv"), ("url", "s")],
        "stops": [("id", "s"), ("name", "s"), ("lat", "d1"), ("lon", "d1"), ("parent", "o"), ("kind", "uv"),
                  ("platform", "s"), ("zone", "s"), ("aswNode", "o"), ("aswStop", "o")],
        "segments": [("points", "uv"), ("lat", "d2"), ("lon", "d2")],
        "shapes": [("id", "s"), ("segments", "uv"), ("segment", "d1")],
    },
    TIMETABLE: {
        "calendars": [("masks", "bytes")],
        "sequences": [("route", "uv"), ("shape", "o"), ("stops", "uv"), ("stop", "d1"), ("flags", "uv"),
                      ("headsign", "s"), ("icons", "s"), ("bikes", "uv"), ("dist", "d1")],
        "profiles": [("sequence", "uv"), ("run", "sv"), ("dwell", "sv")],
        "trips": [("profile", "d1"), ("start", "d1"), ("calendar", "uv"), ("headsign", "s"), ("block", "s"),
                  ("flags", "uv"), ("icons", "s"), ("idKind", "uv"), ("idLine", "uv"), ("idNumber", "uv"),
                  ("idDate", "uv"), ("idText", "s")],
        "runs": [("calendar", "uv"), ("runs", "uv"), ("mode", "uv"), ("group", "s"), ("number", "uv"),
                 ("depot", "s"), ("digit", "uv"), ("night", "uv"), ("order", "s"), ("stitches", "uv"),
                 ("evidence", "s"), ("stretches", "uv"), ("stretchTrips", "uv"), ("stretchDepot", "s"),
                 ("stretchDepotIn", "s"), ("stretchDigit", "uv"), ("trip", "d1")],
    },
}


# ------------------------------------------------------------------ varints and columns
def _uv(out, v):
    if v < 0:
        raise ValueError(f"uv of {v}")
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return


def _zz(v):
    return (v << 1) if v >= 0 else ((-v) << 1) - 1


def _unzz(v):
    return (v >> 1) if not v & 1 else -((v + 1) >> 1)


class Writer:
    """A section's columns, written in COLUMNS' order (checked)."""

    def __init__(self, spec, strings=None):
        self.b, self.spec, self.k, self.strings = bytearray(), spec, 0, strings

    def col(self, name, values):
        want, enc = self.spec[self.k]
        if name != want:
            raise ValueError(f"column {name} where {want} goes")
        self.k += 1
        values = list(values)
        if enc == "bytes":
            _uv(self.b, len(values))
            for v in values:
                _uv(self.b, len(v))
                self.b += v
            return
        _uv(self.b, len(values))
        prev = dprev = 0
        for v in values:
            if enc == "s":
                _uv(self.b, self.strings[v])
            elif enc == "uv":
                _uv(self.b, v)
            elif enc == "o":
                _uv(self.b, 0 if v is None else v + 1)
            elif enc == "sv":
                _uv(self.b, _zz(v))
            elif enc == "d1":
                _uv(self.b, _zz(v - prev))
                prev = v
            elif enc == "d2":
                d = v - prev
                _uv(self.b, _zz(d - dprev))
                prev, dprev = v, d
            else:
                raise ValueError(enc)

    def done(self):
        if self.k != len(self.spec):
            raise ValueError(f"{len(self.spec) - self.k} columns missing")
        return bytes(self.b)


class Reader:
    def __init__(self, data, spec, strings=None):
        self.d, self.p, self.spec, self.k, self.strings = data, 0, spec, 0, strings

    def _v(self):
        v = s = 0
        while True:
            b = self.d[self.p]
            self.p += 1
            v |= (b & 0x7F) << s
            s += 7
            if not b & 0x80:
                return v

    def col(self, name):
        want, enc = self.spec[self.k]
        if name != want:
            raise ValueError(f"column {name} where {want} is")
        self.k += 1
        n = self._v()
        out = []
        if enc == "bytes":
            for _ in range(n):
                m = self._v()
                out.append(bytes(self.d[self.p:self.p + m]))
                self.p += m
            return out
        prev = dprev = 0
        for _ in range(n):
            v = self._v()
            if enc == "s":
                out.append(self.strings[v])
            elif enc == "uv":
                out.append(v)
            elif enc == "o":
                out.append(None if v == 0 else v - 1)
            elif enc == "sv":
                out.append(_unzz(v))
            elif enc == "d1":
                prev += _unzz(v)
                out.append(prev)
            elif enc == "d2":
                dprev += _unzz(v)
                prev += dprev
                out.append(prev)
        return out


def strings_section(strings):
    """The file's strings, sorted by their UTF-8 bytes: (the section, {string: index})."""
    ordered = sorted(set(strings), key=lambda s: s.encode("utf-8"))
    b = bytearray()
    _uv(b, len(ordered))
    for s in ordered:
        e = s.encode("utf-8")
        _uv(b, len(e))
        b += e
    return bytes(b), {s: i for i, s in enumerate(ordered)}


def read_strings(data):
    r = Reader(data, [("x", "uv")])
    n = r._v()
    out = []
    for _ in range(n):
        m = r._v()
        out.append(bytes(data[r.p:r.p + m]).decode("utf-8"))
        r.p += m
    return out


def write_file(kind, sections):
    """The container: sections [(name, raw bytes)] in order, each deflated (raw) unless that is no smaller."""
    out = bytearray(MAGIC + struct.pack("<HH", VERSION, kind))
    bodies = []
    _uv(out, len(sections))
    for name, raw in sections:
        c = zlib.compressobj(9, zlib.DEFLATED, -15, 8, zlib.Z_DEFAULT_STRATEGY)
        z = c.compress(raw) + c.flush()
        comp, body = (1, z) if len(z) < len(raw) else (0, raw)
        e = name.encode("ascii")
        _uv(out, len(e))
        out += e
        out.append(comp)
        _uv(out, len(raw))
        _uv(out, len(body))
        out += struct.pack("<I", zlib.crc32(raw))
        bodies.append(body)
    for b in bodies:
        out += b
    return bytes(out)


def contents_crc(sections):
    """The name's crc: of the sections' raw bytes in order, so it follows the contents, not the compressor."""
    c = 0
    for _, raw in sections:
        c = zlib.crc32(raw, c)
    return f"{c:08x}"


def read_file(data):
    """(kind, {name: raw bytes}) of a pack; each section's crc checked."""
    if data[:4] != MAGIC:
        raise ValueError("not a timetable pack")
    version, kind = struct.unpack("<HH", data[4:8])
    if version != VERSION:
        raise ValueError(f"pack version {version}, this reader knows {VERSION}")
    r = Reader(data, [])
    r.p = 8
    n = r._v()
    heads = []
    for _ in range(n):
        m = r._v()
        name = bytes(data[r.p:r.p + m]).decode("ascii")
        r.p += m
        comp = data[r.p]
        r.p += 1
        raw_len, stored = r._v(), r._v()
        crc = struct.unpack("<I", data[r.p:r.p + 4])[0]
        r.p += 4
        heads.append((name, comp, raw_len, stored, crc))
    out, p = {}, r.p
    for name, comp, raw_len, stored, crc in heads:
        body = data[p:p + stored]
        p += stored
        raw = zlib.decompress(body, -15) if comp == 1 else bytes(body)
        if len(raw) != raw_len or zlib.crc32(raw) != crc:
            raise ValueError(f"section {name}: broken")
        out[name] = raw
    return kind, out


# ------------------------------------------------------------------ the feed
def _rows(z, name):
    if name not in z.namelist():
        return
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def _secs(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _fixed(text, digits):
    """A decimal string as an integer of 10^-digits units, exactly (no float): '50.081919', 6 -> 50081919."""
    text = (text or "0").strip()
    neg = text.startswith("-")
    a, _, b = text.lstrip("+-").partition(".")
    v = int(a or "0") * 10 ** digits + int((b + "0" * digits)[:digits] or "0")
    return -v if neg else v


def _round_div(v, q):
    """v / q rounded half away from zero, in integers."""
    return (v + q // 2) // q if v >= 0 else -((-v + q // 2) // q)


def _lattice(text):
    return _round_div(_fixed(text, 7), 100)  # (1e-7 degree to 1e-5, half away from zero)


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _color(v):
    try:
        return int(v, 16) if v else 0
    except ValueError:
        return 0


def read_feed(path, first=None, days=None):
    """The feed's window of days: (network model, timetable model). Without `first`, the feed's first day (feed_info);
    without `days`, to its last."""
    with zipfile.ZipFile(path) as z:
        info = next(_rows(z, "feed_info.txt"), {})
        f0 = info.get("feed_start_date") or ""
        f1 = info.get("feed_end_date") or ""
        if first is None:
            first = dt.date(int(f0[:4]), int(f0[4:6]), int(f0[6:]))
        if days is None:
            last = dt.date(int(f1[:4]), int(f1[4:6]), int(f1[6:]))
            days = (last - first).days + 1
        window = [first + dt.timedelta(days=i) for i in range(days)]
        ymd = [d.strftime("%Y%m%d") for d in window]
        mask = collections.defaultdict(int)
        for r in _rows(z, "calendar.txt"):
            for i, d in enumerate(window):
                if r["start_date"] <= ymd[i] <= r["end_date"] and r[WEEKDAYS[d.weekday()]] == "1":
                    mask[r["service_id"]] |= 1 << i
        at = {y: i for i, y in enumerate(ymd)}
        for r in _rows(z, "calendar_dates.txt"):
            i = at.get(r["date"])
            if i is not None:
                if r["exception_type"] == "1":
                    mask[r["service_id"]] |= 1 << i
                else:
                    mask[r["service_id"]] &= ~(1 << i)
        routes = {r["route_id"]: r for r in _rows(z, "routes.txt")}
        trips, order = {}, []
        for t in _rows(z, "trips.txt"):
            m = mask.get(t["service_id"], 0)
            if m and t["route_id"] in routes:
                trips[t["trip_id"]] = {"row": t, "days": m, "stops": []}
                order.append(t["trip_id"])
        for r in _rows(z, "stop_times.txt"):
            t = trips.get(r["trip_id"])
            if t is not None:
                t["stops"].append((int(r["stop_sequence"]), r))
        used_stops, cuts = set(), collections.defaultdict(set)
        tt = []
        for tid in order:
            t = trips[tid]
            if not t["stops"]:
                continue
            t["stops"].sort(key=lambda x: x[0])
            row = t["row"]
            calls = []
            for _, r in t["stops"]:
                dist = _fixed(r.get("shape_dist_traveled"), 6)   # (km in 1e-6: millimetres)
                calls.append({"stop": r["stop_id"], "arr": _secs(r["arrival_time"]), "dep": _secs(r["departure_time"]),
                              "pickup": _int(r.get("pickup_type")), "drop": _int(r.get("drop_off_type")),
                              "op": _int(r.get("trip_operation_type"), 1), "headsign": r.get("stop_headsign") or "",
                              "icons": r.get("stop_icons") or "", "bikes": _int(r.get("bikes_allowed")),
                              "dist": _round_div(dist, 1000)})      # (whole metres)
                used_stops.add(r["stop_id"])
                if row.get("shape_id"):
                    cuts[row["shape_id"]].add(dist)
            tt.append({"id": tid, "route": row["route_id"], "shape": row.get("shape_id") or "",
                       "headsign": row.get("trip_headsign") or "", "block": row.get("block_id") or "",
                       "direction": _int(row.get("direction_id")), "wheelchair": _int(row.get("wheelchair_accessible")),
                       "bikes": _int(row.get("bikes_allowed")), "exceptional": _int(row.get("exceptional")),
                       "icons": row.get("headsign_icons") or "", "days": t["days"], "calls": calls})
        stops_all = {r["stop_id"]: r for r in _rows(z, "stops.txt")}
        for s in list(used_stops):
            p = (stops_all.get(s) or {}).get("parent_station")
            if p:
                used_stops.add(p)
        used_routes = {t["route"] for t in tt}
        used_shapes = {t["shape"] for t in tt if t["shape"]}
        shape_pts = collections.defaultdict(list)
        for r in _rows(z, "shapes.txt"):
            if r["shape_id"] in used_shapes:
                shape_pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), _lattice(r["shape_pt_lat"]),
                                                 _lattice(r["shape_pt_lon"]), _fixed(r.get("shape_dist_traveled"), 6)))
        agencies = {r.get("agency_id", ""): r for r in _rows(z, "agency.txt")}
        walk, timed = [], []
        for r in _rows(z, "transfers.txt"):
            pair = [r["from_stop_id"], r["to_stop_id"]]
            if r.get("transfer_type") == "1" and r.get("from_trip_id") and r.get("to_trip_id"):
                timed.append(pair + [r["from_trip_id"], r["to_trip_id"], _int(r.get("max_waiting_time"))])
            elif r.get("transfer_type") == "2":
                walk.append(pair + [_int(r.get("min_transfer_time"))])
        for r in _rows(z, "pathways.txt"):
            pair = [r["from_stop_id"], r["to_stop_id"]]
            seconds = _int(r.get("traversal_time"), 60)
            walk.append(pair + [seconds])
            if r.get("is_bidirectional") == "1":
                walk.append(pair[::-1] + [seconds])
    net = {
        "agencies": {a: {"name": r.get("agency_name", ""), "url": r.get("agency_url", ""),
                         "timezone": r.get("agency_timezone", "")} for a, r in agencies.items()
                     if any((routes[x].get("agency_id") or "") == a for x in used_routes)},
        "routes": {x: {"agency": routes[x].get("agency_id") or "", "short": routes[x].get("route_short_name", ""),
                       "long": routes[x].get("route_long_name", ""), "mode": _int(routes[x].get("route_type")),
                       "color": _color(routes[x].get("route_color")), "textColor": _color(routes[x].get("route_text_color")),
                       "flags": (_int(routes[x].get("is_night")) | _int(routes[x].get("is_regional")) << 1
                                 | _int(routes[x].get("is_substitute_transport")) << 2),
                       "url": routes[x].get("route_url", "")} for x in used_routes},
        "stops": {s: {"name": r.get("stop_name", ""), "lat": _lattice(r.get("stop_lat")), "lon": _lattice(r.get("stop_lon")),
                      "parent": r.get("parent_station") or "",
                      "kind": _int(r.get("location_type")) << 2 | _int(r.get("wheelchair_boarding")),
                      "platform": r.get("platform_code") or "", "zone": r.get("zone_id") or "",
                      "aswNode": _int(r["asw_node_id"]) if r.get("asw_node_id") else None,
                      "aswStop": _int(r["asw_stop_id"]) if r.get("asw_stop_id") else None}
                  for s, r in stops_all.items() if s in used_stops},
        "shapes": {sid: cut_shape(sorted(v), cuts[sid]) for sid, v in shape_pts.items()},
    }
    sources = [{"name": os.path.basename(path), "released": f0, "first": ymd[0], "last": ymd[-1]}]
    return net, {"first": first, "days": days, "trips": tt, "runs": [], "sources": sources,
                 "transfers": {"walk": walk, "timed": timed}}


def cut_shape(pts, cuts):
    """A shape's points (sequence, lat, lon, dist) as its stop-to-stop segments: cut at the first point at or past each
    of its trips' stops' distances; each segment holds both its ends; points repeated after rounding dropped."""
    idx = sorted({next((i for i, p in enumerate(pts) if p[3] >= c), None) for c in cuts} - {None, 0})
    bounds = [0] + [i for i in idx if i < len(pts) - 1] + [len(pts) - 1]
    segs = []
    for a, b in zip(bounds, bounds[1:]):
        seg = []
        for _, la, lo, _d in pts[a:b + 1]:
            if not seg or seg[-1] != (la, lo):
                seg.append((la, lo))
        segs.append(tuple(seg))
    if not segs and pts:
        segs = [((pts[0][1], pts[0][2]),)]
    return segs


# ------------------------------------------------------------------ the trams' runs
def tram_runs(path, tmodel, layouts=()):
    """Each day's tram runs by tools/vehicle_runs.py (the order borrowed from `layouts` [(name, pieces)] where one holds
    more of the day's trips): appended to tmodel["runs"] as chainings {days: mask, runs: [...]}, alike days together."""
    import vehicle_runs as V
    facts = V.read_facts()
    by_key = {}
    for i in range(tmodel["days"]):
        d = tmodel["first"] + dt.timedelta(days=i)
        trips, stops, _ = V.load(path, d)
        lay = V.choose_layout(trips, list(layouts))
        res = V.runs(trips, stops, V.places(stops), facts, layout=lay[1] if lay else None)[0]
        order = lay[0] if lay else ""
        runs = [{"mode": 0, "group": r["group"], "number": int(r["number"]), "depot": r["depot"] or "",
                 "digit": r["digit"] or 0, "night": int(bool(r["night"])), "order": order,
                 "stitches": len(r["stitched"]), "evidence": r["how"],
                 "stretches": tuple((len(v["trips"]), v["depot"] or "", v["depotIn"] or "", v["digit"] or 0)
                                    for v in r["vehicles"]),
                 "trips": tuple(t.id for t in r["trips"])} for r in res]
        key = json.dumps(runs, sort_keys=True)
        by_key.setdefault(key, [0, runs])[0] |= 1 << i
    for mask_, runs in by_key.values():
        tmodel["runs"].append({"days": mask_, "runs": runs})
    if layouts:
        tmodel["sources"] += [{"name": n, "layout": True} for n, _ in layouts]


# ------------------------------------------------------------------ encoding
def _units(trips, routes):
    """Each mode's time unit: the greatest common divisor of its trips' times in the window (60 s for trams)."""
    g = collections.defaultdict(int)
    for t in trips:
        m = routes[t["route"]]["mode"]
        for c in t["calls"]:
            g[m] = math.gcd(g[m], c["arr"], c["dep"])
    return {m: (v or 1) for m, v in g.items()}


def encode_network(net):
    strings = [""]
    ag = sorted(net["agencies"])
    rt = sorted(net["routes"])
    st = sorted(net["stops"])
    sh = sorted(net["shapes"])
    for a in ag:
        strings += [a, *net["agencies"][a].values()]
    for r in rt:
        x = net["routes"][r]
        strings += [r, x["short"], x["long"], x["url"]]
    for s in st:
        x = net["stops"][s]
        strings += [s, x["name"], x["platform"], x["zone"]]
    strings += sh
    sbytes, six = strings_section(strings)
    spec = COLUMNS[NETWORK]
    w = Writer(spec["agencies"], six)
    w.col("id", ag)
    for c in ("name", "url", "timezone"):
        w.col(c, [net["agencies"][a][c] for a in ag])
    agencies = w.done()
    aix = {a: i for i, a in enumerate(ag)}
    w = Writer(spec["routes"], six)
    w.col("id", rt)
    w.col("agency", [aix.get(net["routes"][r]["agency"]) for r in rt])
    for c in ("short", "long", "mode", "color", "textColor", "flags", "url"):
        w.col(c, [net["routes"][r][c] for r in rt])
    routes = w.done()
    six_ = {s: i for i, s in enumerate(st)}
    w = Writer(spec["stops"], six)
    w.col("id", st)
    for c in ("name", "lat", "lon"):
        w.col(c, [net["stops"][s][c] for s in st])
    w.col("parent", [six_.get(net["stops"][s]["parent"]) for s in st])
    for c in ("kind", "platform", "zone", "aswNode", "aswStop"):
        w.col(c, [net["stops"][s][c] for s in st])
    stops = w.done()
    seg_ix, segs, refs = {}, [], []
    for s in sh:
        r = []
        for seg in net["shapes"][s]:
            if seg not in seg_ix:
                seg_ix[seg] = len(segs)
                segs.append(seg)
            r.append(seg_ix[seg])
        refs.append(r)
    w = Writer(spec["segments"], six)
    w.col("points", [len(g) for g in segs])
    w.col("lat", [p[0] for g in segs for p in g])
    w.col("lon", [p[1] for g in segs for p in g])
    segments = w.done()
    w = Writer(spec["shapes"], six)
    w.col("id", sh)
    w.col("segments", [len(r) for r in refs])
    w.col("segment", [i for r in refs for i in r])
    shapes = w.done()
    meta = {"kind": "network", "version": VERSION, "lattice": LATTICE,
            "columns": {k: [f"{n}:{e}" for n, e in v] for k, v in spec.items()}}
    return [("meta", _json(meta)), ("strings", sbytes), ("agencies", agencies), ("routes", routes), ("stops", stops),
            ("segments", segments), ("shapes", shapes)]


def _json(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _trip_id(tid):
    p = tid.split("_")
    if len(p) == 3 and all(x.isdigit() and (x == "0" or not x.startswith("0")) and len(x) <= 18 for x in p):
        return 1, int(p[0]), int(p[1]), int(p[2]), ""
    return 0, 0, 0, 0, tid


def encode_timetable(tm, net, net_crc, created):
    """The timetable's sections; `net` the network model it refers to (its sorted ids are the indices)."""
    days = tm["days"]
    rix = {r: i for i, r in enumerate(sorted(net["routes"]))}
    six = {s: i for i, s in enumerate(sorted(net["stops"]))}
    shx = {s: i for i, s in enumerate(sorted(net["shapes"]))}
    units = _units(tm["trips"], net["routes"])
    # stop sequences and profiles: each stored once, in the order of their keys
    seqs, profs, rows = {}, {}, []
    for t in tm["trips"]:
        u = units[net["routes"][t["route"]]["mode"]]
        c = t["calls"]
        skey = (rix[t["route"]], shx[t["shape"]] if t["shape"] else None,
                tuple((six[x["stop"]], x["pickup"] | x["drop"] << 2 | x["op"] << 4, x["headsign"], x["icons"], x["bikes"],
                       x["dist"]) for x in c))
        runs_ = tuple((c[i]["arr"] - c[i - 1]["dep"]) // u for i in range(1, len(c)))
        dwells = tuple((x["dep"] - x["arr"]) // u for x in c)
        seqs.setdefault(skey, None)
        pkey = (skey, runs_, dwells)
        profs.setdefault(pkey, None)
        rows.append((pkey, c[0]["arr"] // u, t))
    # (sequences and profiles in the order the trips first use them; the trips by profile, then start, then id;
    # the calendars as the trips, then the chainings, first use them: orders a writer in any language gets the same)
    seq_list = list(seqs)
    seq_ix = {k: i for i, k in enumerate(seq_list)}
    prof_list = list(profs)
    prof_ix = {k: i for i, k in enumerate(prof_list)}
    rows.sort(key=lambda r: (prof_ix[r[0]], r[1], r[2]["id"].encode("utf-8")))
    cals = list(dict.fromkeys([r[2]["days"] for r in rows] + [c["days"] for c in tm["runs"]]))
    cal_ix = {m: i for i, m in enumerate(cals)}
    strings = [""]
    for k in seq_list:
        for x in k[2]:
            strings += [x[2], x[3]]
    for _, _, t in rows:
        strings += [t["headsign"], t["block"], t["icons"], _trip_id(t["id"])[4]]
    for ch in tm["runs"]:
        for r in ch["runs"]:
            strings += [r["group"], r["depot"], r["evidence"], r["order"], *(s[1] for s in r["stretches"]),
                        *(s[2] for s in r["stretches"])]
    sbytes, sx = strings_section(strings)
    spec = COLUMNS[TIMETABLE]
    nb = (days + 7) // 8
    w = Writer(spec["calendars"], sx)
    w.col("masks", [m.to_bytes(nb, "little") for m in cals])
    calendars = w.done()
    w = Writer(spec["sequences"], sx)
    w.col("route", [k[0] for k in seq_list])
    w.col("shape", [k[1] for k in seq_list])
    w.col("stops", [len(k[2]) for k in seq_list])
    for i, c in enumerate(("stop", "flags", "headsign", "icons", "bikes", "dist")):
        w.col(c, [x[i] for k in seq_list for x in k[2]])
    sequences = w.done()
    w = Writer(spec["profiles"], sx)
    w.col("sequence", [seq_ix[k[0]] for k in prof_list])
    w.col("run", [v for k in prof_list for v in k[1]])
    w.col("dwell", [v for k in prof_list for v in k[2]])
    profiles = w.done()
    w = Writer(spec["trips"], sx)
    w.col("profile", [prof_ix[r[0]] for r in rows])
    w.col("start", [r[1] for r in rows])
    w.col("calendar", [cal_ix[r[2]["days"]] for r in rows])
    w.col("headsign", [r[2]["headsign"] for r in rows])
    w.col("block", [r[2]["block"] for r in rows])
    w.col("flags", [t["direction"] | t["wheelchair"] << 1 | t["bikes"] << 3 | t["exceptional"] << 5 for _, _, t in rows])
    w.col("icons", [r[2]["icons"] for r in rows])
    ids = [_trip_id(r[2]["id"]) for r in rows]
    for i, c in enumerate(("idKind", "idLine", "idNumber", "idDate", "idText")):
        w.col(c, [x[i] for x in ids])
    trips = w.done()
    # runs: a trip by its index among the trips that run on the chaining's days (an id is one trip on any day)
    w = Writer(spec["runs"], sx)
    by_id = collections.defaultdict(list)
    for k, (_, _, t) in enumerate(rows):
        by_id[t["id"]].append((t["days"], k))

    def index(tid, days_):
        for m, k in by_id[tid]:
            if m & days_ == days_:
                return k
        raise KeyError(f"trip {tid} runs on none of a chaining's days")
    chains = tm["runs"]
    allruns = [(c, r) for c in chains for r in c["runs"]]
    w.col("calendar", [cal_ix[c["days"]] for c in chains])
    w.col("runs", [len(c["runs"]) for c in chains])
    for c in ("mode", "group", "number", "depot", "digit", "night", "order", "stitches", "evidence"):
        w.col(c, [r[c] for _, r in allruns])
    w.col("stretches", [len(r["stretches"]) for _, r in allruns])
    w.col("stretchTrips", [s[0] for _, r in allruns for s in r["stretches"]])
    w.col("stretchDepot", [s[1] for _, r in allruns for s in r["stretches"]])
    w.col("stretchDepotIn", [s[2] for _, r in allruns for s in r["stretches"]])
    w.col("stretchDigit", [s[3] for _, r in allruns for s in r["stretches"]])
    w.col("trip", [index(tid, c["days"]) for c, r in allruns for tid in r["trips"]])
    runs = w.done()
    meta = {"kind": "timetable", "version": VERSION, "first": tm["first"].strftime("%Y%m%d"), "days": days,
            "created": created, "network": net_crc, "units": {str(m): u for m, u in sorted(units.items())},
            "sources": tm["sources"], "columns": {k: [f"{n}:{e}" for n, e in v] for k, v in spec.items()}}
    return [("meta", _json(meta)), ("strings", sbytes), ("calendars", calendars), ("sequences", sequences),
            ("profiles", profiles), ("trips", trips), ("runs", runs),
            ("transfers", _json(tm.get("transfers", {"walk": [], "timed": []})))]


def pack(net, tm, out_dir, created):
    """Both files into out_dir: their names."""
    ns = encode_network(net)
    ncrc = contents_crc(ns)
    nname = f"network-{ncrc}.ttp"
    ts = encode_timetable(tm, net, ncrc, created)
    tname = f"timetable-{tm['first']:%Y%m%d}-{tm['days']}-{contents_crc(ts)}.ttp"
    os.makedirs(out_dir, exist_ok=True)
    for name, secs, kind in ((nname, ns, NETWORK), (tname, ts, TIMETABLE)):
        tmp = os.path.join(out_dir, name + ".part")
        with open(tmp, "wb") as f:
            f.write(write_file(kind, secs))
        os.replace(tmp, os.path.join(out_dir, name))
    return nname, tname


# ------------------------------------------------------------------ decoding
def _cols(raw, spec, strings):
    r = Reader(raw, spec, strings)
    return {n: r.col(n) for n, _ in spec}


def decode_network(data):
    kind, sec = read_file(data)
    if kind != NETWORK:
        raise ValueError("not a network pack")
    strings = read_strings(sec["strings"])
    spec = COLUMNS[NETWORK]
    a = _cols(sec["agencies"], spec["agencies"], strings)
    r = _cols(sec["routes"], spec["routes"], strings)
    s = _cols(sec["stops"], spec["stops"], strings)
    g = _cols(sec["segments"], spec["segments"], strings)
    h = _cols(sec["shapes"], spec["shapes"], strings)
    ag = a["id"]
    segs, p = [], 0
    for n in g["points"]:
        segs.append(tuple(zip(g["lat"][p:p + n], g["lon"][p:p + n])))
        p += n
    shapes, p = {}, 0
    for sid, n in zip(h["id"], h["segments"]):
        shapes[sid] = [segs[i] for i in h["segment"][p:p + n]]
        p += n
    return {
        "agencies": {x: {"name": a["name"][i], "url": a["url"][i], "timezone": a["timezone"][i]} for i, x in enumerate(ag)},
        "routes": {x: {"agency": ag[r["agency"][i]] if r["agency"][i] is not None else "", **{c: r[c][i] for c in
                   ("short", "long", "mode", "color", "textColor", "flags", "url")}} for i, x in enumerate(r["id"])},
        "stops": {x: {"name": s["name"][i], "lat": s["lat"][i], "lon": s["lon"][i],
                      "parent": s["id"][s["parent"][i]] if s["parent"][i] is not None else "", "kind": s["kind"][i],
                      "platform": s["platform"][i], "zone": s["zone"][i], "aswNode": s["aswNode"][i],
                      "aswStop": s["aswStop"][i]} for i, x in enumerate(s["id"])},
        "shapes": shapes,
    }


def decode_timetable(data, net):
    """The timetable model (as read_feed gives it, with the runs) from a pack and its network's model."""
    kind, sec = read_file(data)
    if kind != TIMETABLE:
        raise ValueError("not a timetable pack")
    meta = json.loads(sec["meta"])
    strings = read_strings(sec["strings"])
    spec = COLUMNS[TIMETABLE]
    first = dt.date(int(meta["first"][:4]), int(meta["first"][4:6]), int(meta["first"][6:]))
    cal = [int.from_bytes(b, "little") for b in _cols(sec["calendars"], spec["calendars"], strings)["masks"]]
    q = _cols(sec["sequences"], spec["sequences"], strings)
    pr = _cols(sec["profiles"], spec["profiles"], strings)
    tr = _cols(sec["trips"], spec["trips"], strings)
    ru = _cols(sec["runs"], spec["runs"], strings)
    rt, st, sh = sorted(net["routes"]), sorted(net["stops"]), sorted(net["shapes"])
    seqs, p = [], 0
    for i, n in enumerate(q["stops"]):
        seqs.append((rt[q["route"][i]], sh[q["shape"][i]] if q["shape"][i] is not None else "",
                     [(st[q["stop"][j]], q["flags"][j], q["headsign"][j], q["icons"][j], q["bikes"][j], q["dist"][j])
                      for j in range(p, p + n)]))
        p += n
    profs, p = [], 0
    pr_runs = pr["run"]
    rp = dp = 0
    for si in pr["sequence"]:
        n = len(seqs[si][2])
        profs.append((si, pr_runs[rp:rp + n - 1], pr["dwell"][dp:dp + n]))
        rp += n - 1
        dp += n
    units = {int(k): v for k, v in meta["units"].items()}
    trips = []
    for k in range(len(tr["profile"])):
        si, runs_, dwells = profs[tr["profile"][k]]
        route, shape, calls_ = seqs[si]
        u = units[net["routes"][route]["mode"]]
        t = tr["start"][k] * u
        calls = []
        for i, (stop, fl, hs, ic, bk, dist) in enumerate(calls_):
            if i:
                t += runs_[i - 1] * u
            arr = t
            t += dwells[i] * u
            calls.append({"stop": stop, "arr": arr, "dep": t, "pickup": fl & 3, "drop": fl >> 2 & 3, "op": fl >> 4,
                          "headsign": hs, "icons": ic, "bikes": bk, "dist": dist})
        kind_, a, b, c, text = (tr[x][k] for x in ("idKind", "idLine", "idNumber", "idDate", "idText"))
        f = tr["flags"][k]
        trips.append({"id": f"{a}_{b}_{c}" if kind_ == 1 else text, "route": route, "shape": shape,
                      "headsign": tr["headsign"][k], "block": tr["block"][k], "direction": f & 1,
                      "wheelchair": f >> 1 & 3, "bikes": f >> 3 & 3, "exceptional": f >> 5 & 1,
                      "icons": tr["icons"][k], "days": cal[tr["calendar"][k]], "calls": calls})
    chains, ri, si_, ti = [], 0, 0, 0
    for c_ix, n in zip(ru["calendar"], ru["runs"]):
        runs_ = []
        for _ in range(n):
            ns = ru["stretches"][ri]
            stretches = tuple((ru["stretchTrips"][j], ru["stretchDepot"][j], ru["stretchDepotIn"][j], ru["stretchDigit"][j])
                              for j in range(si_, si_ + ns))
            si_ += ns
            m = sum(s[0] for s in stretches)
            runs_.append({"mode": ru["mode"][ri], "group": ru["group"][ri], "number": ru["number"][ri],
                          "depot": ru["depot"][ri], "digit": ru["digit"][ri], "night": ru["night"][ri],
                          "order": ru["order"][ri], "stitches": ru["stitches"][ri], "evidence": ru["evidence"][ri],
                          "stretches": stretches, "trips": tuple(trips[k]["id"] for k in ru["trip"][ti:ti + m])})
            ti += m
            ri += 1
        chains.append({"days": cal[c_ix], "runs": runs_})
    return {"first": first, "days": meta["days"], "trips": trips, "runs": chains, "sources": meta["sources"],
            "meta": meta, "transfers": json.loads(sec["transfers"]) if "transfers" in sec else {}}


# ------------------------------------------------------------------ merging a night's feed into the month
def shape_rename(old_net, net):
    """{old shape id: its id in the merged network}: the new feed's id of the same geometry (the first in id order);
    an id the new feed gives another geometry becomes `<id>~<crc32 of its geometry>`; else it stays."""
    by_geo = {}
    for sid in sorted(net["shapes"]):
        by_geo.setdefault(tuple(net["shapes"][sid]), sid)
    out = {}
    for sid, segs in old_net["shapes"].items():
        g = tuple(segs)
        if g in by_geo:
            if by_geo[g] != sid:
                out[sid] = by_geo[g]
        elif sid in net["shapes"]:
            text = ";".join(",".join(f"{a},{o}" for a, o in seg) for seg in segs)
            out[sid] = f"{sid.split('~')[0]}~{zlib.crc32(text.encode('ascii')):08x}"
    return out


def merge(old_net, old_tm, net, tm, today):
    """The month: the old timetable's days from the window's start (today less KEEP_DAYS) to the day before the new
    feed's first, then the new feed's days. A trip alike in both keeps one row with its days joined. The network: the
    new feed's, with what only the kept old trips use."""
    # (PID numbers a line's shapes anew in each feed: an old shape is the new feed's of the same geometry)
    rename = shape_rename(old_net, net)
    old_net = {**old_net, "shapes": {rename.get(k, k): v for k, v in old_net["shapes"].items()}}
    old_tm = {**old_tm, "trips": [{**t, "shape": rename.get(t["shape"], t["shape"])} for t in old_tm["trips"]]}
    start = min(max(today - dt.timedelta(days=KEEP_DAYS), old_tm["first"]), tm["first"])
    end = tm["first"] + dt.timedelta(days=tm["days"] - 1)
    n = (end - start).days + 1

    def shift(mask_, first, upto):
        """a mask over days from `first` as one over the month, the days before `upto` only (None: all)"""
        out = 0
        for i in range(mask_.bit_length()):
            if mask_ >> i & 1:
                d = first + dt.timedelta(days=i)
                if start <= d <= end and (upto is None or d < upto):
                    out |= 1 << (d - start).days
        return out
    rows = {}

    def key(t):
        return json.dumps({k: v for k, v in t.items() if k != "days"}, sort_keys=True)
    # (the new feed's trips and chainings first, then the old days': the host's writer adds the old into the new model)
    for src, first, upto in ((tm, tm["first"], None), (old_tm, old_tm["first"], tm["first"])):
        for t in src["trips"]:
            m = shift(t["days"], first, upto)
            if m:
                k = key(t)
                if k in rows:
                    rows[k]["days"] |= m
                else:
                    rows[k] = {**t, "days": m}
    chains = []
    for src, first, upto in ((tm, tm["first"], None), (old_tm, old_tm["first"], tm["first"])):
        for c in src["runs"]:
            m = shift(c["days"], first, upto)
            if m:
                chains.append({"days": m, "runs": c["runs"]})
    trips = list(rows.values())
    used = {"routes": {t["route"] for t in trips}, "shapes": {t["shape"] for t in trips if t["shape"]},
            "stops": {c["stop"] for t in trips for c in t["calls"]}}
    mnet = {"agencies": {}, "routes": {}, "stops": {}, "shapes": {}}
    for part in ("routes", "shapes", "stops"):
        for src in (old_net, net):   # (the new feed's wins where both have one)
            for k, v in src[part].items():
                if k in used[part] or (part == "stops" and k in net["stops"]):
                    mnet[part][k] = v
    for s in list(mnet["stops"]):
        p = mnet["stops"][s]["parent"]
        if p and p not in mnet["stops"]:
            mnet["stops"][p] = net["stops"].get(p) or old_net["stops"][p]
    ags = {r["agency"] for r in mnet["routes"].values()}
    for src in (old_net, net):
        for k, v in src["agencies"].items():
            if k in ags:
                mnet["agencies"][k] = v
    mnet["stops"] = {k: v for k, v in mnet["stops"].items() if k in used["stops"] or
                     any(x["parent"] == k for x in mnet["stops"].values() if x)}
    sources = [s for s in old_tm["sources"] if not s.get("layout")] + tm["sources"]
    return mnet, {"first": start, "days": n, "trips": trips, "runs": chains, "sources": sources,
                  "transfers": tm.get("transfers", {"walk": [], "timed": []})}


# ------------------------------------------------------------------ the command line
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("feed")
    p.add_argument("--out", required=True)
    p.add_argument("--first", type=dt.date.fromisoformat)
    p.add_argument("--days", type=int)
    p.add_argument("--layout", action="append", default=[], help="a release day's order (.order.json) to borrow")
    p.add_argument("--into", help="the timetable to merge into (its network beside it)")
    p.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    p.add_argument("--created", default=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    p.add_argument("--no-runs", action="store_true", help="leave the trams' runs out (faster)")
    s = sub.add_parser("show")
    s.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        with open(a.file, "rb") as f:
            data = f.read()
        kind, sec = read_file(data)
        print(f"{a.file}: {'network' if kind == NETWORK else 'timetable'}, {len(data)} bytes")
        for n, raw in sec.items():
            print(f"  {n:<10} {len(raw):>10} bytes raw")
        if "meta" in sec:
            m = json.loads(sec["meta"])
            print("  meta:", {k: v for k, v in m.items() if k != "columns"})
        return 0
    net, tm = read_feed(a.feed, a.first, a.days)
    if not a.no_runs:
        layouts = []
        for path in a.layout:
            with open(path, encoding="utf-8") as f:
                layouts.append((os.path.basename(path), json.load(f)["pieces"]))
        tram_runs(a.feed, tm, layouts)
    if a.into:
        with open(a.into, "rb") as f:
            old = f.read()
        meta = json.loads(read_file(old)[1]["meta"])
        with open(os.path.join(os.path.dirname(a.into), f"network-{meta['network']}.ttp"), "rb") as f:
            old_net = decode_network(f.read())
        net, tm = merge(old_net, decode_timetable(old, old_net), net, tm, a.today)
    names = pack(net, tm, a.out, a.created)
    for n in names:
        print(f"{n}: {os.path.getsize(os.path.join(a.out, n))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
