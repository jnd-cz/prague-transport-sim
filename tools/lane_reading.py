# SPDX-License-Identifier: AGPL-3.0-or-later
"""The carriageway's division read blind on the orthophoto and the build scored against it (#556): at sampled stations of
the tram routes' streets, what strips lie from kerb to kerb and how wide, measured on the picture before the build's own
division is looked at.

    python -P -E tools/lane_reading.py --sample                # the stations by street kind: reports/lane-reading/sample.json
    python -P -E tools/lane_reading.py --pictures              # NNN.jpg (blind) and NNN.build.jpg (with the division)
    python -P -E tools/lane_reading.py --pictures --only 3,17  # those alone
    python -P -E tools/lane_reading.py --long 11,35            # NNN.long.jpg: 360 m of the street, for what recurs along it
    python -P -E tools/lane_reading.py --gather                # the readings into reports/review/lane-reading.json, with cards
    python -P -E tools/lane_reading.py --score [--reviews reports/reviews]   # the build against them, the readers against each other
    python -P -E tools/lane_reading.py --cost                  # stations and tiles of the whole tram network, by kind

It differs from `carriageway.py --sample` in two ways. Those cards ask "is this division right?" of a picture with the
division on it; a reader of such a picture tends to agree with it. Here the reader writes down strips and metres from the
bare photo and the comparison is arithmetic. And its classes are the rules that decided a station, over the whole city;
here they are the street's kinds as a tram driver meets them.

**The stations** (`network`): the division's own (data/city.carriageway.json, every 10 m of a road edge, on the street's
laid line), of the roads open to cars that a timetable route's track runs in or beside (its axis within TRACK_NEAR m
across). KINDS puts each in the first kind that holds, so that the kinds' stations add up to the network. A kind's sample
is in the fixed order of tools/review_rule.py, one station a street at most (APART m); a station that cannot be read is
left for the kind's next and stays in the file as unreadable, for that share is a result too.

**The build's profile** (`profile`): the strips of every road edge that crosses the station's cross line along the street,
brought to the station's offsets: a street OSM draws as two ways is one carriageway on the photo.

**A picture**: the street turned so that the station's edge runs up it (a to b). Left the surroundings, right the close-up,
its ruler in m across (0 the edge's line, right positive), each metre a small tick at the station's own height. No outline
and nothing in white. The photo is tools/lane_marks.py's tiles from the machine's cache; --fetch asks IPR for a missing
one, one request at a time. No picture goes into git but the few a PR shows.

**A reading** (reports/lane-reading/read/<reader>.json): {"reader": "...", "read": [{"n": the station's number, "quality":
clear | partly | unreadable, "why": "shadow, crowns, cars ...", "strips": [[kind, direction, from m, to m, basis], ...],
"note": "..."}]}. How a station is read is in docs/research/lane-reading-2026-12.md, "How a station is read". Two readers
read each station without seeing the build's division or each other's; read/settled.json holds what a second look, with
the long view and the build's picture beside, says otherwise than the first reader ({"n", "strips", "quality", "why"}) and
the rule behind each fault of the build ("because": {n: [CAUSES' keys]}).

**The set** (`gather`, reports/review/lane-reading.json): `stations`, `readers` (each one's readings as given), `settled`,
`because`, and a card per station where the build has a fault. The build is scored against the settled reading (`final`).
**An answer writes nothing**: no answer, "unsure" and "neither" leave the reading as it is, and --score counts "the
reading is right" and "the build is right" beside the readings. Nothing here goes into data/truth.json.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "reports", "lane-reading")
SET = os.path.join(ROOT, "reports", "review", "lane-reading.json")
ISSUE = 556
TRACK_NEAR = 14.0    # m across: a route's track this near the edge's line runs in or beside its street
PARALLEL = math.cos(math.radians(30))
CROSS = 16.0         # m either side the profile is gathered over
END_CLEAR = 15.0     # m from a junction's end of the edge: a station of a street's own profile (not of turn lanes)
TURN = (8.0, 45.0)   # m before the junction a station of turn lanes lies
APART = 150.0        # m between two sampled stations of a kind
# (kind, stations asked), first that holds (`kind_of`)
LONG, LONG_HALF, LONG_SCALE = 180.0, 18.0, 10   # m either way along the street and across it, px a metre: the long view
SEE = 12.0           # m: a reading's station is the division's nearest of its OSM way within this (`station_of`)
ANSWERS = ("the reading is right", "the build is right", "neither", "unsure")
# what makes the build's faults (tools/carriageway.py's rules by their numbers there)
CAUSES = {
    "osm count": "OSM's lane count is taken whole (rule 6); the paint adds a lane only between two lines and takes none away (8)",
    "osm bus": "a bus lane comes from OSM's bus:lanes, psv:lanes or busway alone (6): OSM has none here, or one the paint does not show",
    "busway": "a busway OSM draws over the tracks is an edge of its own: its bus lanes are nominal on the tracks, and may double the "
              "street's own (4, 6)",
    "soft lane": "OSM's cycleway=soft_lane is no kind tools/street_graph.py knows (CYC): no cycle lane (5)",
    "no source": "no parking or bay in the survey, TSK's layers, OSM's tags or the bus stops (3): what is left is a shoulder",
    "bridge": "no survey under the station: OSM's line and the class's lane width (2)",
    "extent": "the kerbs: the street surface's 0.5 m cells and their neighbours' median (2)",
    "cap": "a lane is at most the class's cap wide, the rest a shoulder (6)",
    "paint": "a painted line not seen, seen at one station alone, not used (a lane under 2.3 m, a lane on the rails), or of "
             "something else (a bus stop's box); hatching taken for road (8)",
    "rails": "beside the rails or on them is told by the room left beside a tram space of 1.75 m a side (4, 6)",
    "angle": "the parking's angle goes by the strip's depth (3)",
}
KINDS = (("bridge", 4), ("turn lanes", 5), ("bus lane", 4), ("cycle lane", 5), ("parking angled", 4), ("parking parallel", 5),
         ("one-way", 3), ("tram bed beside", 4), ("rails, two car lanes", 4), ("rails, one lane beside", 4),
         ("rails, cars on them", 4), ("other", 0))
READ_KINDS = ("drive", "rails", "bus", "cycle", "parking", "angled", "tram", "shoulder", "median")
QUALITY = ("clear", "partly", "unreadable")
BASIS = ("paint", "cars", "kerb", "rails", "guess")
WIDTH_OFF = 0.5      # m: a lane's width further off than this is wrong
STRIP_MIN = 0.8      # m: a strip narrower than this in either is no strip
LANES = ("drive", "rails", "bus")
SCALE, FAR = 34, 8.5              # px a metre, the close-up and the surroundings
HALF, ALONG = 15.0, 14.0          # m either way across and along, the close-up
FAR_HALF, FAR_ALONG = 30.0, 56.0
RULER = 34           # px of the ruler above and below
COLOURS = {"drive": (255, 0, 255), "rails": (255, 90, 54), "bus": (255, 176, 0), "cycle": (58, 230, 91), "parking": (0, 200, 255),
           "angled": (0, 200, 255), "tram": (170, 90, 255), "shoulder": (255, 150, 0), "median": (0, 140, 60)}


def load(name, root=ROOT):
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        return json.load(f)


def save(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")


# ---------------------------------------------------------------------------------------------------------------------
# the stations and the build's profile across them

def strips_at(rec, q, kinds):
    """The strips of a division's edge record at its station q: [(kind, direction, from, to, source)] in m, kinds as
    READ_KINDS says them (a lane on the rails is `rails`, parking at an angle `angled`)."""
    out = []
    for s in rec["strips"]:
        a, b = s[3][q], s[4][q]
        if a is None or b is None:
            continue
        kind, src = kinds[s[0]], ""
        if kind == "drive" and len(s) > 5 and s[5][q] == "1":
            kind = "rails"
        if kind == "parking":
            src = s[5][q]
            if len(s) > 6 and s[6][q] in "ar":
                kind = "angled"
        out.append((kind, s[1], a / 100, b / 100, src))
    return sorted(out, key=lambda s: (s[2], s[3]))


def turned(strips, off, sign):
    """Another edge's strips in this station's offsets: the edge crosses at `off`, running along (sign 1) or against it."""
    out = []
    for k, d, a, b, src in strips:
        a, b = (off + a, off + b) if sign > 0 else (off - b, off - a)
        out.append((k, d * sign, a, b, src))
    return out


def merged(strips):
    """Strips of several edges as one profile: a tram's space, a median or a shoulder drawn by two edges is one."""
    out = []
    for s in sorted(strips, key=lambda s: (s[2], s[3])):
        p = next((i for i, o in enumerate(out) if o[0] == s[0] and s[0] in ("tram", "median", "parking", "angled")
                  and s[2] < o[3] - 0.3), None)
        if p is None:
            out.append(tuple(s))
        else:
            o = out[p]
            out[p] = (o[0], o[1], min(o[2], s[2]), max(o[3], s[3]), o[4])
    return out


class Network:
    """The division, the road graph and the tracks the timetable's routes use, with what lies across a station."""

    def __init__(self, root=ROOT):
        import shapely

        import city_lanes
        self.sh = shapely
        self.C, self.R = load("city.carriageway.json", root), load("city.roads.json", root)
        if self.C["roads"] != self.R["build"]:
            raise SystemExit("lane_reading: data/city.carriageway.json is of another road graph")
        G, routes = load("city.graph.json", root), load("city.routes.json", root)
        self.E, self.kinds = self.R["edges"], self.C["kinds"]
        self.rec = {r["e"]: r for r in self.C["edges"]}
        self.P = {e: city_lanes.laid(r["laid"]) if r.get("laid") else city_lanes.points(self.E["xy"][e]) for e, r in self.rec.items()}
        self.ids = sorted(self.P)
        self.lines = np.asarray([shapely.LineString(np.asarray(self.P[e])) for e in self.ids], dtype=object)
        self.tree = shapely.STRtree(self.lines)
        used = sorted({p[0] for r in routes["routes"] for p in r["edges"]})
        self.tracks = np.asarray([shapely.LineString(city_lanes.points(G["edges"]["xy"][e])) for e in used], dtype=object)
        self.track_tree = shapely.STRtree(self.tracks)
        self.frame = city_lanes.station_frame
        self.node_j = {n for ns in self.R["junctions"] for n in ns}
        self.frames = {}

    def at(self, e, q):
        if e not in self.frames:
            self.frames[e] = self.frame(self.P[e], self.rec[e]["n"])
        x, y, nx, ny, s = self.frames[e]
        return float(x[q]), float(y[q]), float(nx[q]), float(ny[q]), float(s[q])

    def crossing(self, x, y, nx, ny, tree, lines, half=CROSS):
        """[(line's index, offset, cosine against the edge's direction, place on the line)] along the street."""
        cut = self.sh.LineString([(x - nx * half, y - ny * half), (x + nx * half, y + ny * half)])
        out = []
        for i in tree.query(cut, predicate="intersects").tolist():
            for c in self.sh.get_coordinates(self.sh.intersection(cut, lines[i])).tolist()[:1]:
                p = self.sh.Point(c)
                m = self.sh.line_locate_point(lines[i], p)
                a = self.sh.get_coordinates(self.sh.line_interpolate_point(lines[i], [max(m - 1, 0), min(m + 1, lines[i].length)]))
                d = a[1] - a[0]
                cos = (d[0] * -ny + d[1] * nx) / (math.hypot(*d) or 1)
                if abs(cos) >= PARALLEL:
                    out.append((i, (c[0] - x) * nx + (c[1] - y) * ny, cos, m / (lines[i].length or 1)))
        return out

    def tracks_at(self, e, q):
        x, y, nx, ny, _ = self.at(e, q)
        return sorted(round(o, 2) for _, o, _, _ in self.crossing(x, y, nx, ny, self.track_tree, self.tracks))

    def profile(self, e, q, half=CROSS):
        """The build's strips across the station, of its own edge and those beside it on its level, `half` m either way."""
        x, y, nx, ny, _ = self.at(e, q)
        got = strips_at(self.rec[e], q, self.kinds)
        for i, off, cos, t in self.crossing(x, y, nx, ny, self.tree, self.lines, half):
            o = self.ids[i]
            if o == e or self.E["level"][o] != self.E["level"][e]:
                continue
            r = self.rec[o]
            got += turned(strips_at(r, min(r["n"] - 1, int(t * r["n"])), self.kinds), off, 1 if cos > 0 else -1)
        return merged(got)


def kind_of(net, e, q, strips, turns):
    """The first of KINDS that holds at the station."""
    E, rec = net.E, net.rec[e]
    s, length = net.at(e, q)[4], E["length"][e] / 1000
    ends = [(E["b"][e] in net.node_j, length - s, 1), (E["a"][e] in net.node_j, s, -1)]
    if E["level"][e] > 0:
        return "bridge"
    way = turns.get(E["way"][e], {})
    if any(j and TURN[0] <= m <= TURN[1] and way.get(d, 0) >= 2 for j, m, d in ends):
        return "turn lanes"
    if any(j and m < END_CLEAR for j, m, _ in ends) or rec["src"][q] != "s":
        return None    # (a junction's mouth, or no survey under it: no street profile to hold to)
    got = {k for k, *_ in strips}
    if "bus" in got:
        return "bus lane"
    if set(E["cyc"][e]) & {1, 4, 5}:
        return "cycle lane"
    if "angled" in got:
        return "parking angled"
    if "parking" in got:
        return "parking parallel"
    dirs = Counter(d for k, d, *_ in strips if k in LANES)
    if len([d for d in dirs if d]) == 1 and 0 not in dirs:
        return "one-way"
    tram = rec["tram"][q]
    if tram == "1":
        return "tram bed beside"
    if tram in "23":
        if max(dirs.values(), default=0) >= 2:
            return "rails, two car lanes"
        return "rails, cars on them" if tram == "3" else "rails, one lane beside"
    return "other"


def network(net, turns=None):
    """Every station of the tram routes' streets: [{"e", "q", "kind"}]."""
    import carriageway
    turns = carriageway.turn_counts() if turns is None else turns
    cls = net.R["classes"]
    near = np.unique(net.tree.query(net.tracks, predicate="dwithin", distance=TRACK_NEAR)[1]).tolist()
    out = []
    for i in near:
        e = net.ids[i]
        if not net.E["car"][e] or cls[net.E["cls"][e]] in ("service", "busway"):
            continue
        for q in range(net.rec[e]["n"]):
            if net.rec[e]["src"][q] not in "sb" or not any(abs(o) <= TRACK_NEAR for o in net.tracks_at(e, q)):
                continue
            k = kind_of(net, e, q, net.profile(e, q), turns)
            if k:
                out.append({"e": e, "q": q, "kind": k})
    return out


def station_id(net, e, q):
    """OSM's way and the place to the metre (tools/carriageway.py `station_id`'s form)."""
    x, y, *_ = net.at(e, q)
    return f"w{net.E['way'][e]}@{round(x)},{round(y)}"


def sample(net, stations, had=None, passed=(), more=None):
    """The sample's stations, KINDS' numbers of each kind, in review_rule's fixed order, APART m from each other. had: the
    file's stations, which keep their numbers; passed: the ids that could not be read, each kind's next in their stead."""
    import review_rule
    of = {}
    for s in stations:
        of.setdefault(station_id(net, s["e"], s["q"]), s)
    out = list(had or ())
    places = [(s["x"], s["y"]) for s in out]
    for kind, n in KINDS:
        n = (more or {}).get(kind, n)
        have = sum(1 for s in out if s["kind"] == kind and s["id"] not in passed)
        for key in review_rule.order([k for k, s in of.items() if s["kind"] == kind]):
            if have >= n:
                break
            s = of[key]
            x, y, *_ = net.at(s["e"], s["q"])
            if any(math.dist((x, y), p) < APART for p in places):
                continue
            places.append((x, y))
            have += 1
            out.append({"n": len(out) + 1, "id": key, "kind": kind, "e": s["e"], "q": s["q"], "x": round(x, 2), "y": round(y, 2)})
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

def font(size):
    from PIL import ImageFont
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def view(photo, at, half, along, scale):
    """The photo round the station, its edge running up the picture; None where a tile is missing."""
    x, y, nx, ny = at
    w, h = int(round(2 * half * scale)), int(round(2 * along * scale))
    c, r = np.meshgrid((np.arange(w) + 0.5) / scale - half, along - (np.arange(h) + 0.5) / scale)
    got = photo.at(x + nx * c - ny * r, y + ny * c + nx * r)    # (up the edge: the normal turned left)
    return None if got is None else np.clip(got, 0, 255).astype(np.uint8)


def lifted(img):
    """The dark parts brighter, the lit ones as they are."""
    a = img.astype(np.float32) / 255
    return np.clip(255 * a ** (0.5 + 0.5 * a.mean(axis=2, keepdims=True)), 0, 255).astype(np.uint8)


def picture(photo, at, n, strips=None, tracks=(), lift=False):
    """The station's picture (PIL), blind, or with the build's strips where given."""
    from PIL import Image, ImageDraw
    far, near = view(photo, at, FAR_HALF, FAR_ALONG, FAR), view(photo, at, HALF, ALONG, SCALE)
    if far is None or near is None:
        return None
    if lift:
        far, near = lifted(far), lifted(near)
    fw, nw, h = far.shape[1], near.shape[1], near.shape[0]
    img = Image.new("RGB", (fw + 8 + nw, h + 2 * RULER), (20, 20, 20))
    img.paste(Image.fromarray(far), (0, RULER))
    img.paste(Image.fromarray(near), (fw + 8, RULER))
    d = ImageDraw.Draw(img)
    f, small = font(17), font(14)
    X = lambda off: fw + 8 + (off + HALF) * SCALE     # noqa: E731
    mid = RULER + h / 2
    d.text((6, 6), f"No. {n}   surroundings, {2 * FAR_HALF:.0f} x {2 * FAR_ALONG:.0f} m", fill=(255, 225, 0), font=f)
    u, v = FAR_HALF * FAR, RULER + FAR_ALONG * FAR
    a, b = HALF * FAR, ALONG * FAR
    d.rectangle((u - a, v - b, u + a, v + b), outline=(255, 225, 0), width=1)
    for m in range(-int(HALF), int(HALF) + 1):
        x, even = X(m), m % 2 == 0
        for y0, y1 in ((RULER - (12 if even else 6), RULER), (RULER + h, RULER + h + (12 if even else 6)), (mid - (7 if even else 4), mid + (7 if even else 4))):
            d.line((x, y0, x, y1), fill=(255, 225, 0), width=2)
        if even:
            for y in (2, RULER + h + 14):
                d.text((x, y), f"{m}", fill=(255, 225, 0), font=small, anchor="ma")
    if strips is not None:
        for off in tracks:
            d.line((X(off), RULER, X(off), RULER + h), fill=(0, 220, 230), width=1)
        for i, (kind, dr, a, b, _) in enumerate(strips):
            col = COLOURS[kind]
            top, bot = mid - 4.8 * SCALE, mid + 4.8 * SCALE
            d.rectangle((X(a) + 2, top, X(b) - 2, bot), outline=col, width=3)
            t = {"drive": "lane", "rails": "on rails"}.get(kind, kind) + {1: " ^", -1: " v", 0: ""}[dr]
            d.text(((X(a) + X(b)) / 2, bot + 4 + 34 * (i % 2)), f"{t}\n{b - a:.1f}", fill=col, font=small, anchor="ma",
                   align="center", stroke_width=2, stroke_fill=(0, 0, 0))
    return img


def pictures(net, doc, only=None, fetch=False, lift=False, out=OUT, log=print):
    import lane_marks
    photo = lane_marks.Photo(fetch=fetch, log=log)
    done, missing = 0, []
    for s in doc["stations"]:
        if only and s["n"] not in only:
            continue
        at = net.at(s["e"], s["q"])[:4]
        for name, strips in ((".lift" if lift else "", None), (".build", net.profile(s["e"], s["q"]))):
            img = picture(photo, at, s["n"], strips, net.tracks_at(s["e"], s["q"]), lift)
            if img is None:
                missing.append(s["n"])
                break
            os.makedirs(out, exist_ok=True)
            img.save(os.path.join(out, f"{s['n']:03d}{name}.jpg"), quality=92)
            done += 1
    log(f"{done} pictures in {out}; tiles fetched {photo.asked}" + (f"; a tile missing at {sorted(set(missing))} (--fetch)" if missing else ""))
    return missing


def longs(net, doc, only, fetch=False, out=OUT, log=print):
    """NNN.long.jpg: the street over LONG m either way in three columns, the earlier part left, the dark lifted. A bus
    lane's word stands 20 to 60 m apart on most lanes, but may be worn, in the shade or further on (tools/bus_words.py)."""
    from PIL import Image

    import lane_marks
    photo = lane_marks.Photo(fetch=fetch, log=log)
    for s in doc["stations"]:
        if s["n"] not in only:
            continue
        x, y, nx, ny = net.at(s["e"], s["q"])[:4]
        cols, part = [], LONG / 3
        for k in (-2, 0, 2):   # (each column's middle this many parts up the street; up the edge: the normal turned left)
            img = view(photo, (x - ny * k * part, y + nx * k * part, nx, ny), LONG_HALF, part, LONG_SCALE)
            shape = (int(round(2 * part * LONG_SCALE)), int(round(2 * LONG_HALF * LONG_SCALE)), 3)
            cols.append(np.pad(np.zeros(shape, np.uint8) if img is None else lifted(img), ((0, 0), (0, 8), (0, 0))))
        Image.fromarray(np.concatenate(cols, axis=1)).save(os.path.join(out, f"{s['n']:03d}.long.jpg"), quality=90)


def tiles_of(net, stations):
    """The photo's tiles the stations' pictures need."""
    import lane_marks
    need = set()
    r = math.hypot(FAR_HALF, FAR_ALONG)
    for s in stations:
        x, y, nx, ny, _ = net.at(s["e"], s["q"])
        for a in np.linspace(-FAR_ALONG, FAR_ALONG, 5):
            for c in np.linspace(-FAR_HALF, FAR_HALF, 3):
                need.add((math.floor((x + nx * c - ny * a) / lane_marks.TILE), math.floor((y + ny * c + nx * a) / lane_marks.TILE)))
    assert r < lane_marks.TILE
    return need


# ---------------------------------------------------------------------------------------------------------------------
# the comparison: plain strips in, faults out (tools/test_lane_reading.py)

FAULTS = ("lane count", "on the rails", "bus lane", "cycle lane", "parking missing", "parking extra", "parking angle", "width", "place")


def within(strips, span, slack=1.0):
    """The strips whose middle lies in the span read (a reading stops at a separate bed or an island)."""
    return [s for s in strips if span[0] - slack <= (s[2] + s[3]) / 2 <= span[1] + slack]


def span_of(read):
    return min(s[2] for s in read), max(s[3] for s in read)


def lanes_of(strips):
    return sorted((s for s in strips if s[0] in LANES), key=lambda s: s[2] + s[3])


def compare(read, other):
    """What of `other` (the build's strips, or a second reader's) is not as `read` has it: {fault: detail}; `lanes`: per
    lane where the counts agree (width less, middle to the right) in m, not a fault."""
    other = within(other, span_of(read))
    a, b = lanes_of(read), lanes_of(other)
    out = {}
    na, nb = Counter(s[1] for s in a), Counter(s[1] for s in b)
    if na != nb:
        say = lambda n: "+".join(f"{n[d]}{m}" for d, m in ((-1, " down"), (0, " both ways"), (1, " up")) if n[d]) or "none"   # noqa: E731
        out["lane count"] = f"{say(nb)}, read {say(na)}"
    else:
        offs = [((y[3] - y[2]) - (x[3] - x[2]), (y[2] + y[3] - x[2] - x[3]) / 2) for x, y in zip(a, b)]
        out["lanes"] = [(round(w, 2), round(c, 2)) for w, c in offs]
        # (a lane on the rails has no width of its own in the build, 3 m on the track: only its place is held to the
        # photo; a lane whose edge was guessed is held to neither)
        sure = [(w, c, "rails" not in (x[0], y[0])) for (w, c), x, y in zip(offs, a, b) if "guess" not in (x[4], y[4])]
        worst, away = max((abs(w) for w, _, own in sure if own), default=0), max((abs(c) for _, c, _ in sure), default=0)
        if worst > WIDTH_OFF + 1e-9:
            out["width"] = f"{worst:.1f} m"
        elif away > WIDTH_OFF + 1e-9:
            out["place"] = f"{away:.1f} m"
        for kind, name in (("rails", "on the rails"), ("bus", "bus lane")):
            if [s[0] == kind for s in a] != [s[0] == kind for s in b]:
                out[name] = f"{sum(s[0] == kind for s in b)}, read {sum(s[0] == kind for s in a)}"
    if "lane count" in out and ("bus" in {s[0] for s in a}) != ("bus" in {s[0] for s in b}):
        out["bus lane"] = f"{sum(s[0] == 'bus' for s in b)}, read {sum(s[0] == 'bus' for s in a)}"

    def wide(strips, kinds):
        return [s for s in strips if s[0] in kinds and s[3] - s[2] >= STRIP_MIN]

    def met(s, others):
        return next((o for o in others if min(s[3], o[3]) - max(s[2], o[2]) >= 0.5 * min(s[3] - s[2], o[3] - o[2])), None)
    if bool(wide(read, ("cycle",))) != bool(wide(other, ("cycle",))):
        out["cycle lane"] = "missing" if wide(read, ("cycle",)) else "extra"
    pa, pb = wide(read, ("parking", "angled")), wide(other, ("parking", "angled"))
    if any(met(s, pb) is None for s in pa):
        out["parking missing"] = f"{sum(met(s, pb) is None for s in pa)}"
    if any(met(s, pa) is None for s in pb):
        out["parking extra"] = f"{sum(met(s, pa) is None for s in pb)}"
    if any((o := met(s, pb)) and o[0] != s[0] for s in pa):
        out["parking angle"] = "1"
    return out


def faults_of(got):
    return [f for f in FAULTS if f in got]


def agreement(one, two):
    """Two readers over the stations both read: {what: (agreed, of)}, those either calls unreadable left out."""
    n = Counter()
    of = {r["n"]: r for r in two}
    for r in one:
        o = of.get(r["n"])
        if not o:
            continue
        n["stations"] += 1
        n["readable to both or to neither"] += (r["quality"] == "unreadable") == (o["quality"] == "unreadable")
        if "unreadable" in (r["quality"], o["quality"]):
            continue
        got = compare(r["strips"], o["strips"])
        n["judged"] += 1    # (what follows is of these)
        n["lane count"] += "lane count" not in got
        n["lanes on the rails"] += "on the rails" not in got
        n["bus lane"] += "bus lane" not in got
        n["cycle lane"] += "cycle lane" not in got
        n["parking"] += not any(f.startswith("parking") for f in got)
        for (w, c), s, t in zip(got.get("lanes", ()), lanes_of(r["strips"]), lanes_of(within(o["strips"], span_of(r["strips"])))):
            if s[0] == "rails" or "guess" in (s[4], t[4]):
                continue
            n["lanes"] += 1
            n["lane width within 0.5 m"] += abs(w) <= WIDTH_OFF
            n["lane middle within 0.5 m"] += abs(c) <= WIDTH_OFF
        n["all of it"] += not faults_of(got)
    return n


# ---------------------------------------------------------------------------------------------------------------------
# the set and the score

def final(doc):
    """{station's number: the reading the build is scored against}: the first reader's, or what a second look settled."""
    first = next(iter(doc["readers"].values()))
    out = {r["n"]: r for r in first}
    for r in doc.get("settled", ()):
        out[r["n"]] = {**out.get(r["n"], {}), **r}
    return out


def station_of(net, key):
    """(edge, station) of a station's id on the road graph as it is now: the nearest of its OSM way's, None over SEE m."""
    way, at = key[1:].split("@")
    x, y = (float(v) for v in at.split(","))
    best = None
    for e in net.ids:
        if net.E["way"][e] != int(way):
            continue
        for q in range(net.rec[e]["n"]):
            p = net.at(e, q)
            d = math.hypot(p[0] - x, p[1] - y)
            if d <= SEE and (best is None or d < best[0]):
                best = (d, e, q)
    return best and best[1:]


def judged(net, doc):
    """[(station, reading, {fault: detail})] of the stations read; no faults of one that is not on the graph now."""
    read, out = final(doc), []
    for s in doc["stations"]:
        r = read.get(s["n"])
        at = station_of(net, s["id"])
        if not r or r["quality"] == "unreadable" or at is None:
            continue
        got = compare(r["strips"], net.profile(*at))
        out.append((s, r, {f: got[f] for f in faults_of(got)}))
    return out


def group(faults):
    """The four answers of the score a station can have, worst first: a station counts in each that holds."""
    names = set()
    for f in faults:
        names.add("lane count" if f in ("lane count", "on the rails") else "width or place" if f in ("width", "place") else
                  "bus lane" if f == "bus lane" else "strip missing" if f in ("parking missing", "cycle lane") else "other")
    return names


def table(rows, key):
    """{the key's value: Counter of stations, right, and each of `group`}, for a table by street kind or quality."""
    out = defaultdict(Counter)
    for s, r, faults in rows:
        for c in (out[key(s, r)], out["all"]):
            c["stations"] += 1
            c["right"] += not faults
            for g in group(faults):
                c[g] += 1
    return out


def said(strips):
    names = {"drive": "lane", "rails": "lane on the rails", "bus": "bus lane", "cycle": "cycle lane", "angled": "angled parking",
             "tram": "tram space"}
    arrow = {1: " \u2191", -1: " \u2193", 0: ""}
    return ", ".join(f"{names.get(s[0], s[0])}{arrow[s[1]]} {s[3] - s[2]:.1f} m" for s in sorted(strips, key=lambda s: s[2]))


def card(net, s, r, faults, because):
    """A faulty station's card: the reading's strips drawn at their widths, the build's in words."""
    e, q = station_of(net, s["id"])
    x, y, nx, ny, _ = net.at(e, q)
    lines = []
    for kind, d, a, b, *_ in r["strips"]:
        c = (a + b) / 2
        pts = [[round(x + nx * c - v * ny, 2), round(y + ny * c + v * nx, 2)] for v in (-6.0, 6.0)]
        lines.append({"pts": pts, "w": round(max(0.3, b - a - 0.15), 2), "label": said([(kind, d, a, b)]),
                      "color": "#%02x%02x%02x" % COLOURS[kind]})
    build = within(net.profile(e, q), span_of(r["strips"]))
    return {"kind": "lane-reading", "id": s["id"], "x": round(x, 2), "y": round(y, 2), "way": net.E["way"][e],
            "title": f"{s['kind']}: {', '.join(faults)}",
            "info": f"Drawn: the reading, left to right {said(r['strips'])}. The build has: {said(build)}. "
                    + "Of the build: " + "; ".join(f"{f} ({v})" for f, v in faults.items()) + "."
                    + (" Made by: " + "; ".join(CAUSES[k] for k in because) + "." if because else "")
                    + (f" {r['note']}." if r.get("note") else ""),
            "lines": lines, "options": list(ANSWERS)}


def gather(net, out=OUT):
    """The set from the working folder's files."""
    with open(os.path.join(out, "sample.json"), encoding="utf-8") as f:
        doc = json.load(f)
    readers = {}
    for name in sorted(os.listdir(os.path.join(out, "read"))):
        with open(os.path.join(out, "read", name), encoding="utf-8") as f:
            d = json.load(f)
        if name == "settled.json":
            settled = d
        else:
            readers[d["reader"]] = sorted(d["read"], key=lambda r: r["n"])
    got = {"schema": 1, "issue": ISSUE, "line": "city", "roads": net.R["build"], "answer_key": "id",
           "title": "The carriageway read blind on the orthophoto: where the build's division differs",
           "rule": "Each card is a station where the division read on the photo and the build's differ. Turn the orthophoto on: "
                   "the strips drawn are the reading's, the build's are in the text. No answer writes a fact: they are "
                   "counted beside the readings (tools/lane_reading.py --score).",
           "network": doc["network"],
           "stations": [{k: s[k] for k in ("n", "id", "kind", "passed") if k in s} for s in doc["stations"]],
           "readers": readers, "settled": settled["read"], "because": settled["because"]}
    rows = judged(net, got)
    got["findings"] = [card(net, s, r, f, got["because"].get(str(s["n"]), ())) for s, r, f in rows if f]
    return got


def dumped(doc):
    """The set's text: a station's reading a line, or the file is one number a line."""
    flat = lambda v: json.dumps(v, ensure_ascii=False)   # noqa: E731
    parts = []
    for k, v in doc.items():
        if k == "readers":
            t = "{\n" + ",\n".join(f"  {flat(n)}: [\n" + ",\n".join("   " + flat(r) for r in rs) + "\n  ]" for n, rs in v.items()) + "\n }"
        elif isinstance(v, list) and v:
            t = "[\n" + ",\n".join("  " + flat(r) for r in v) + "\n ]"
        else:
            t = flat(v)
        parts.append(f" {flat(k)}: {t}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def answers(doc, folder):
    """{station's id: the newest answer} from the answer stores (reports/reviews/*.json)."""
    out, ids = {}, {c["id"] for c in doc["findings"]}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if not name.endswith(".json"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            items = json.load(f).get("items", {})
        for rec in items.values():
            if rec.get("kind") == "lane-reading" and rec.get("id") in ids and rec.get("v") in ANSWERS:
                if rec["id"] not in out or rec.get("t", 0) > out[rec["id"]].get("t", 0):
                    out[rec["id"]] = rec
    return out


def score(net, doc, folder, log=print):
    """The tables: the build by street kind and by the picture's quality, the faults by their rule, the readers."""
    rows = judged(net, doc)
    cols = ("stations", "right", "lane count", "bus lane", "strip missing", "width or place", "other")
    for name, key, order in (("street kind", lambda s, r: s["kind"], [k for k, _ in KINDS]),
                             ("the picture", lambda s, r: r["quality"], QUALITY)):
        t = table(rows, key)
        log(f"| {name} | " + " | ".join(cols) + " |\n|---|" + "---:|" * len(cols))
        for k in [*order, "all"]:
            if k in t:
                log(f"| {k} | " + " | ".join(str(t[k][c]) for c in cols) + " |")
        log("")
    why = defaultdict(list)
    for s, _, faults in rows:
        if faults:
            for k in doc["because"].get(str(s["n"]), ["not told"]):
                why[k].append(s["n"])
    for k, ns in sorted(why.items(), key=lambda kv: -len(kv[1])):
        log(f"{len(ns)} by {k}: stations {', '.join(map(str, ns))}. {CAUSES.get(k, '')}")
    unread = sum(r["quality"] == "unreadable" for r in final(doc).values())
    log(f"\n{len(final(doc))} stations read, {unread} of them unreadable; {len(rows)} scored")
    names = list(doc["readers"])
    of = {**doc["readers"], "settled": list(final(doc).values())}
    for a, b in [(a, b) for i, a in enumerate(names) for b in [*names[i + 1:], "settled"]]:
        n = agreement(of[a], of[b])
        log(f"{a} and {b}: " + ", ".join(f"{k} {v}" for k, v in n.items()))
        if b != "settled":
            n = agreement(*([r for r in of[c] if r["quality"] == "clear"] for c in (a, b)))
            log("    clear to both: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    had = Counter(rec["v"] for rec in answers(doc, folder).values())
    log("answers: " + (", ".join(f"{k} {v}" for k, v in had.items()) or "none"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sample", action="store_true", help="choose the stations (those in the file keep their numbers)")
    ap.add_argument("--pictures", action="store_true")
    ap.add_argument("--only", help="the stations' numbers, by commas")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for a tile the cache has not")
    ap.add_argument("--lift", action="store_true", help="the dark lifted, as NNN.lift.jpg")
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--long", help="the stations' numbers, by commas: 360 m of their street")
    ap.add_argument("--gather", action="store_true", help="the readings into the review set")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--reviews", default=os.path.join(ROOT, "reports", "reviews"), help="the answer stores")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    path = os.path.join(OUT, "sample.json")
    net = Network()
    if a.sample or a.cost:
        got = network(net)
        count = Counter(s["kind"] for s in got)
        print(f"{len(got)} stations on the tram routes' streets: " + ", ".join(f"{k} {count[k]}" for k, _ in KINDS))
        if a.cost:
            import lane_marks
            photo, need = lane_marks.Photo(fetch=False), tiles_of(net, got)
            print(f"{len(need)} tiles, {sum(photo.has(*t) for t in need)} of them held")
        if a.sample:
            had, passed = [], ()
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    doc = json.load(f)
                had, passed = doc["stations"], [s["id"] for s in doc["stations"] if s.get("passed")]
            doc = {"roads": net.R["build"], "network": dict(count), "stations": sample(net, got, had, passed)}
            save(path, doc)
            print(f"{len(doc['stations'])} stations in {path}")
    if a.pictures:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        pictures(net, doc, {int(v) for v in a.only.split(",")} if a.only else None, a.fetch, a.lift)
    if a.long:
        with open(path, encoding="utf-8") as f:
            longs(net, json.load(f), {int(v) for v in a.long.split(",")}, a.fetch)
    if a.gather:
        doc = gather(net)
        with replacing(SET, "w", encoding="utf-8", newline="\n") as f:
            f.write(dumped(doc))
        print(f"{len(doc['stations'])} stations, {len(doc['findings'])} cards in {SET}")
    if a.score:
        with open(SET, encoding="utf-8") as f:
            score(net, json.load(f), a.reviews)
    return 0


if __name__ == "__main__":
    sys.exit(main())
