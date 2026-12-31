# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Christmas greasing car's day (#1554): the operator's two run sheets of car 5572, read and put on the city's
platforms: python -I tools/greasing_run.py [--raw DIR] [--out FILE] [--check] [--legs]

The sheets (raw/reference/dpp/vanoce-2026/Mazacka/, listed in raw/reference/SOURCES.md; private reference, only the
timetable's facts leave them) name the 238 stops the car passes in order and the minute it passes each; the few with two
times are where it stands. They give no platform and no track. Written to src/greasingRun.json, which the city's page
fetches on a day of the Christmas season alone (src/greasingCar.js): for each stop its platform's ID, the minutes of
both sheets, and the places the car stands at where no platform is (data/truth.json greasingCar).

**The platform of each stop:** of the platforms of its name, the ones that make the shortest way through all stops in
their order, driven forward only over the city's track graph (tools/graph_routes.py shortest_way, the search the routes
are mended with). A leg a line of the timetable drives from the same platform to the same platform counts HOP m less: the
car follows the lines' tracks where two ways are about as long. After the last stop it goes into its depot, so that way
counts too (data/city.depots.json `in`): it ends at the platform the trams going in stop at, not in the loop where others
wait for their next trip (Vozovna Pankrác, #1608). A platform's place on the track is where the timetable's
routes stop at it (data/city.routes.json `stops`), its sign's own only where none does.

**A stop named again without a move of its own** (Florenc after the stand in the Těšnov loop, the second of three rows
Olšanské hřbitovy): no platform (null): the car passes it on its way round the loop.

--check: writes nothing, exits 1 where src/greasingRun.json is not what the sheets and the graph give. --legs: every
leg with its metres, minutes and the lines that drive it. Needs data/ (the city's graph, routes, stops, speeds, depots)."""
import argparse
import json
import math
import os
import re
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import graph_routes  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "reference", "dpp", "vanoce-2026", "Mazacka")
OUT = os.path.join(ROOT, "src", "greasingRun.json")
# (the working days' sheet of 4 January 2027 took the place of the one of 23 December, a holiday-timetable day: the same
# 238 stops, 97 of them at other minutes; read 2026-12-31, #1436)
SHEETS = {"workday": ("mazacka_PD_4.1.2027.pdf", "2027-01-04"), "weekend": ("mazacka_SONE_25.12.2026.pdf", "2026-12-25")}
HOP = 60.0      # m: how much further a leg of the timetable's may be than one no line drives
BOUND = 9000.0  # m: the longest leg looked for
SAME = 1.0      # m: a place this little behind the start is where it stands (src/cityRuns.js SAME)


# ------------------------------------------------------------------------------------------------ the sheets' text
def pdf_objects(b):
    """{number: (dictionary, stream or None)} of a PDF file's bytes, the ones in object streams too"""
    objs = {}
    for m in re.finditer(rb"(\d+) 0 obj\b", b):
        start = m.end()
        end, s = b.find(b"endobj", start), b.find(b"stream", start)
        if s != -1 and s < end:
            ds = s + 6 + (2 if b[s + 6:s + 8] == b"\r\n" else 1)
            objs[int(m.group(1))] = (b[start:s], b[ds:b.find(b"endstream", ds)])
        else:
            objs[int(m.group(1))] = (b[start:end], None)
    for head, data in list(objs.values()):
        if data is None or b"/ObjStm" not in head:
            continue
        d, first = zlib.decompress(data), int(re.search(rb"/First (\d+)", head).group(1))
        nums = [int(x) for x in d[:first].split()]
        for k in range(len(nums) // 2):
            z = first + nums[2 * k + 3] if 2 * k + 3 < len(nums) else len(d)
            objs[nums[2 * k]] = (d[first + nums[2 * k + 1]:z], None)
    return objs


def pdf_stream(objs, n):
    head, data = objs[n]
    return zlib.decompress(data) if b"FlateDecode" in head else data


def to_unicode(text):
    """{code: text} of a font's ToUnicode map"""
    out, say = {}, lambda u: bytes.fromhex(u.decode()).decode("utf-16-be")
    for blk in re.findall(rb"beginbfchar(.*?)endbfchar", text, re.S):
        out.update((int(a, 16), say(u)) for a, u in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk))
    for blk in re.findall(rb"beginbfrange(.*?)endbfrange", text, re.S):
        for a, z, rest in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]+>|\[.*?\])", blk, re.S):
            a, z = int(a, 16), int(z, 16)
            if rest.startswith(b"["):
                out.update((a + k, say(u)) for k, u in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", rest)))
            else:
                out.update((a + k, chr(int(rest[1:-1], 16) + k)) for k in range(z - a + 1))
    return out


LITERAL = rb"\((?:\\.|[^\\()])*\)"
SHOWN = re.compile(rb"\[((?:" + LITERAL + rb"|[-\d.\s])*)\]\s*TJ|/([^\s/\[\]()<>]+)\s+[\d.]+\s+Tf", re.S)
PART = re.compile(LITERAL + rb"|-?[\d.]+", re.S)
ESCAPED = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
GAP = -200  # thousandths of the letters' size: a wider gap between two letters is a space


def literal(s):
    """a PDF string's bytes, from between its brackets"""
    return re.sub(rb"\\([0-7]{1,3}|.)", lambda m: bytes([int(m[1], 8) & 255]) if m[1].isdigit() else ESCAPED.get(m[1], m[1]), s, flags=re.S)


def pdf_lines(path):
    """The sheet's lines in their order: its producer shows each line by one operator, top down, its letters in an
    embedded font's one-byte codes (a sheet written otherwise gives no stops, and `rows` says so)"""
    with open(path, "rb") as f:
        objs = pdf_objects(f.read())
    find = lambda pat, h: re.search(pat, h, re.S)  # noqa: E731

    def leaves(n):
        h = objs[n][0]
        if not find(rb"/Type\s*/Pages\b", h):
            yield h
            return
        for k in re.findall(rb"(\d+) 0 R", find(rb"/Kids\s*\[(.*?)\]", h).group(1)):
            yield from leaves(int(k))

    root, out = next(h for h, _ in objs.values() if find(rb"/Type\s*/Catalog\b", h)), []
    for page in leaves(int(find(rb"/Pages\s*(\d+) 0 R", root).group(1))):
        ref = find(rb"/Font\s*(\d+) 0 R", page)
        named = objs[int(ref.group(1))][0] if ref else find(rb"/Font\s*<<(.*?)>>", page).group(1)
        fonts = {}
        for name, k in re.findall(rb"/([^\s/]+)\s+(\d+) 0 R", named):
            u = find(rb"/ToUnicode\s*(\d+) 0 R", objs[int(k)][0])
            fonts[name] = to_unicode(pdf_stream(objs, int(u.group(1)))) if u else {}
        text = b"\n".join(pdf_stream(objs, int(k)) for k in re.findall(rb"(\d+) 0 R", find(rb"/Contents\s*(\[.*?\]|\d+ 0 R)", page).group(1)))
        font = {}
        for shown, tf in SHOWN.findall(text):
            if tf:
                font = fonts.get(tf, {})
                continue
            line = ""
            for x in PART.findall(shown):
                if x[:1] == b"(":
                    line += "".join(font.get(k, "\ufffd") for k in literal(x[1:-1]))
                elif float(x) < GAP:
                    line += " "
            out.append(line)
    return out


def rows(lines):
    """[(stop, minute it arrives, minute it leaves), ...] of a sheet's lines, the two alike where it gives one time;
    minutes of the service day (past midnight on from 24:00)"""
    out = []
    for text in lines:
        m = re.fullmatch(r"\s*(.*?\S)\s+(\d{1,2}):(\d\d)(?:\s+(\d{1,2}):(\d\d))?\s*", text)
        if not m:
            continue
        t = [int(h) * 60 + int(k) for h, k in ((m[2], m[3]), (m[4], m[5])) if h]
        last = out[-1][2] if out else 0
        while t[0] < last - 720:
            t = [x + 1440 for x in t]
        if t[0] < last or t[-1] < t[0]:
            sys.exit(f"greasing_run.py: the sheet's times run back at {m[1]} {m[2]}:{m[3]}")
        out.append((m[1], t[0], t[-1]))
    if len(out) < 2:
        sys.exit("greasing_run.py: no stops read: the sheet is not written as the two of the season 2026/27")
    return out


# ------------------------------------------------------------------------------------------------ the way
class City:
    """The city's track graph, the way trams run on it, its platforms by their stop's name and the timetable's legs"""

    def __init__(self, root=ROOT):
        read = lambda n: json.load(open(os.path.join(root, "data", n), encoding="utf-8"))  # noqa: E731
        self.graph, speeds, routes, stops = read("city.graph.json"), read("city.speeds.json"), read("city.routes.json"), read("city.stops.json")
        depots = read("city.depots.json")
        for name, d in (("speeds", speeds), ("routes", routes), ("depots", depots)):
            if d["graph"] != self.graph["build"]:
                sys.exit(f"data/city.{name}.json is of another graph build")
        self.oneway, self.passes = speeds["dir"], graph_routes.passes_of(self.graph)
        self.points = [track_graph.edge_points(self.graph, e) for e in range(len(self.oneway))]
        self.lengths = [sum(math.dist(p, q) for p, q in zip(ps, ps[1:])) for ps in self.points]
        self.byname, self.at, self.hops, self.ways = {}, {}, {}, {}
        self.into = {stop: dict(x.get("in", ())) for stop, x in depots["stops"].items()}
        for s in stops["stops"]:
            self.byname.setdefault(s["name"], []).append(s["id"])
        for r in routes["routes"]:
            if r["status"] != "covered":
                continue
            for k, (stop, s, *_) in enumerate(r["stops"]):
                i, off = graph_routes._at(r["edges"], s)
                self.at.setdefault(stop, {}).setdefault((r["edges"][i][0], r["edges"][i][1]), off)
                if k:
                    self.hops.setdefault((r["stops"][k - 1][0], stop), set()).add(str(r["route"]))
        for stop, (e, off) in ((k, v[:2]) for k, v in routes["signs"].items() if v):
            if stop not in self.at:
                self.at[stop] = {(e, d): off for d in ((self.oneway[e],) if self.oneway[e] else (1, -1))}

    def places(self, stop):
        """[(edge, dir, metres), ...]: where a tram at platform `stop` stands on the track"""
        return [(e, d, off) for (e, d), off in self.at.get(stop, {}).items()]

    def home(self, stop, depot):
        """metres from platform `stop` into the depot, BOUND where it is not among the stop's nearest"""
        return self.into.get(stop, {}).get(depot, BOUND)

    def near(self, x, y):
        """the places on the track nearest a point, either way trams run there"""
        best = None
        for e, (L, pts) in enumerate(zip(self.lengths, self.points)):
            s = 0.0
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                l2 = (bx - ax) ** 2 + (by - ay) ** 2
                u = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l2)) if l2 else 0.0
                far = math.hypot(ax + u * (bx - ax) - x, ay + u * (by - ay) - y)
                if best is None or far < best[0]:
                    best = (far, e, min(L, s + u * math.sqrt(l2)))
                s += math.sqrt(l2)
        far, e, off = best
        if far > 3.0:
            sys.exit(f"greasing_run.py: no track within 3 m of {x}, {y}")
        return [(e, d, off) for d in ((self.oneway[e],) if self.oneway[e] else (1, -1))]

    def way(self, a, b):
        """metres from place a to place b driven forward, or None"""
        if (a, b) not in self.ways:
            (e, d, t), (f, fd, u) = a, b
            if e == f and d == fd and (u - t) * d >= -SAME:
                self.ways[a, b] = max(0.0, (u - t) * d)
            else:
                w = graph_routes.shortest_way(self.lengths, self.passes, self.oneway, e, d, t, f, fd, u, BOUND)
                self.ways[a, b] = w and w[0]
        return self.ways[a, b]


def match(names, city, places, depot=None):
    """[(platform or place's key or None, metres from the one before), ...] of the stops `names` in their order.
    `places`: {stop: (key, (x, y))}, where the car turns at a stop of that name off its platforms: come from a stop and
    going back to it (Bílá labuť, Florenc, Bílá labuť); passed on the way to another, the stop's own platform. `depot`: where
    it goes after the last"""
    at = [None] * len(names)   # per row its candidates [(id, place), ...], None: no platform of its own
    for i, name in enumerate(names):
        if name not in city.byname:
            sys.exit(f"greasing_run.py: no stop named {name} in data/city.stops.json")
        first, end = i, i
        while first and names[first - 1] == name:
            first -= 1
        while end + 1 < len(names) and names[end + 1] == name:
            end += 1
        if name in places and 0 < first and end + 1 < len(names) and names[first - 1] == names[end + 1]:
            at[i] = [(places[name][0], q) for q in city.near(*places[name][1])] if i == first else None
        elif not first < i < end:
            at[i] = [(s, q) for s in city.byname[name] for q in city.places(s)]
    kept = [i for i, c in enumerate(at) if c is not None]
    states, best = [], [(0.0, None, 0.0)] * len(at[kept[0]])
    for a, b in zip(kept, kept[1:]):
        states.append(best)
        nxt = []
        for stop, q in at[b]:
            top = None
            for k, (was, p) in enumerate(at[a]):
                if best[k] is None or (names[a] == names[b] and p[:2] == q[:2] and abs(p[2] - q[2]) < 1.0):
                    continue
                m = city.way(p, q)
                if m is None:
                    continue
                cost = best[k][0] + m + (0.0 if (was, stop) in city.hops else HOP)
                if top is None or cost < top[0]:
                    top = (cost, k, m)
            nxt.append(top)
        if not any(nxt):
            sys.exit(f"greasing_run.py: no way forward from {names[a]} to {names[b]} (row {b + 1})")
        best = nxt
    states.append(best)
    ends = [x and x[0] + (city.home(at[kept[-1]][j][0], depot) if depot else 0.0) for j, x in enumerate(best)]
    out, k = [(None, 0.0)] * len(names), min((j for j, x in enumerate(best) if x), key=lambda j: ends[j])
    for i, st in zip(reversed(kept), reversed(states)):
        out[i] = (at[i][k][0], st[k][2])
        k = st[k][1]
    return out


# ------------------------------------------------------------------------------------------------ the file
def build(raw, city, facts):
    sheets = {k: rows(pdf_lines(os.path.join(raw, name))) for k, (name, _) in SHEETS.items()}
    a, b = sheets["workday"], sheets["weekend"]
    names = [r[0] for r in a]
    if names != [r[0] for r in b]:
        sys.exit("greasing_run.py: the two sheets name other stops: one way will not do for both")
    places = {p["stop"]: (p["id"], p["at"]) for p in facts["places"]}
    way = match(names, city, places, facts["depot"])
    doc = {"format": 1, "car": facts["car"], "depot": facts["depot"],
           "about": "Written by tools/greasing_run.py from the operator's run sheets of the Christmas greasing car (#1554); do not edit.",
           "source": "Dopravní podnik hl. m. Prahy, run sheets of car 5572 linked from https://www.dpp.cz/vanoce, read 2026-12-31",
           "sheets": {k: date for k, (_, date) in SHEETS.items()},
           "places": {p["id"]: {"stop": p["stop"], "name": p["name"], "at": p["at"]} for p in facts["places"]},
           "columns": ["platform", "workday arrives", "workday leaves", "weekend arrives", "weekend leaves"],
           "rows": [[w[0], x[1], x[2], y[1], y[2]] for w, x, y in zip(way, a, b)]}
    return doc, names, way


def text_of(doc):
    head = json.dumps({k: v for k, v in doc.items() if k != "rows"}, ensure_ascii=False, indent=1)
    lines = ",\n".join("  " + json.dumps(r, separators=(",", ":")) for r in doc["rows"])
    return head[:-2] + ',\n "rows": [\n' + lines + "\n ]\n}\n"


def legs(names, way, doc, city):
    clock = lambda m: f"{m // 60}:{m % 60:02d}"  # noqa: E731
    last = None
    for i, (name, (stop, m), r) in enumerate(zip(names, way, doc["rows"])):
        q = doc["rows"][i - 1] if i else None
        by = city.hops.get((last, stop)) if stop else None
        note = "" if not i else "no platform" if stop is None else f"lines {','.join(sorted(by, key=lambda x: (len(x), x)))}" if by else "NO LINE"
        mins = f"{r[1] - q[2]}/{r[3] - q[4]}" if q else ""
        stand = "".join(f" stands {clock(x)}-{clock(y)}" for x, y in ((r[1], r[2]), (r[3], r[4])) if y > x)
        print(f"{i + 1:4d} {name:34s} {stop or '-':12s} {m:6.0f} m {mins:>6s} min  {clock(r[1])} {clock(r[3])}  {note}{stand}")
        last = stop or last
    print(f"{sum(m for _, m in way) / 1000:.1f} km")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", default=RAW, help="the folder of the two sheets")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 where the file is not this one")
    ap.add_argument("--legs", action="store_true", help="print every leg")
    a = ap.parse_args()
    facts = json.load(open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8"))["greasingCar"]
    city = City()
    doc, names, way = build(a.raw, city, facts)
    if a.legs:
        legs(names, way, doc, city)
    text = text_of(doc)
    if a.check:
        same = os.path.exists(a.out) and open(a.out, encoding="utf-8").read() == text
        print(f"{os.path.relpath(a.out, ROOT)}: {'as the sheets and the graph give it' if same else 'NOT what the sheets and the graph give'}")
        sys.exit(0 if same else 1)
    with replacing(a.out, encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{os.path.relpath(a.out, ROOT)}: {len(names)} stops, {len(text.encode())} bytes")


if __name__ == "__main__":
    main()
