# SPDX-License-Identifier: AGPL-3.0-or-later
"""What lies on the ground along Prague's railways, found on the orthophoto by colour and shape alone, without readers (#1619): the yellow plates
between the rails (most of them in pairs 3 m apart, as balises lie) and the fouling point markers at the turnouts (námezník, a short bar in white and
black between the two tracks that part). Records only: no build reads them. What was found: docs/research/railway-reading-2026-12.md.

    python -P -E tools/railway_marks.py --plates [--only 1001-1100] [--jobs 6]   # along every row of tools/railway_reading.py's plan whose tiles are here
    python -P -E tools/railway_marks.py --spots                        # where a marker is due: at local OSM's turnouts (marks/spots.json)
    python -P -E tools/railway_marks.py --tiles [--fetch]              # the photo's tiles at those places
    python -P -E tools/railway_marks.py --markers [--jobs 6]           # the marker at each of them (marks/markers.json)
    python -P -E tools/railway_marks.py --sheets                       # the places left open, eight to a picture, with a task for their reader
    python -P -E tools/railway_marks.py --check FILE                   # that reader's file held to the rules
    python -P -E tools/railway_marks.py --settle                       # all of it by place: marks.json, which railway_reading.py --gather packs

**A plate** is a yellow or orange blob on a track that both flights show, or one flight in a pair. On 30 rows two blind readers had 69; this finds 61
of them, and 4 things that are none. What both flights show was right 47 times of 47. That each is a balise no source says.

**A marker** is looked for where the two tracks are APART from each other, in the gap's middle: a bar 1.2 m across the gap, white in both flights. SURE
was set on 48 places two blind readers had read alike: all 36 over it are right, and 5 of the 12 under it have one too. Those go to a reader.
"""
import argparse
import math
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import railway_reading as R  # noqa: E402
import support_reading as SR  # noqa: E402
import trolleybus_reading as TR  # noqa: E402

FLIGHTS = {"leafoff": "april", "summer": "august"}
ON_TRACK = 0.8                     # m from a track's middle a plate lies within
SAME = 0.9                         # m apart two flights' or two rows' plates are one
PAIR = (2.5, 3.7)                  # m along the track between the two of a pair
LONE = 0.3                         # m2 a blob that is none of a pair has at least
PLATE = 0.5                        # m2 from which a yellow thing is written as a plate, under it as a small one (the readers' plates: 0.62 to 1.42 but one; small ones: up to 0.38)

APART = 3.9                        # m between the middles of the two tracks where a marker is due, 1.95 m from each
FIRST, LAST = 8.0, 105.0           # m from a turnout's points where the two tracks are held against each other
SPOT = (24.0, 9.0, 26)             # a place's frame: m along, m across, px a metre
MIDDLE = 0.8                       # m from the gap's middle a marker lies within
SURE = 45.0                        # the two flights' scores together from which a marker is sure
SHEET = 8                          # places a picture
LOOKS = ("dots", "bar", "?")


def grown(a, like):
    return np.pad(a[:like.shape[0], :like.shape[1]], ((0, max(0, like.shape[0] - a.shape[0])), (0, max(0, like.shape[1] - a.shape[1]))), mode="edge")


def yellow(a, v):
    """[u, v, m2, how yellow] of each yellow or orange blob of a photo in frame v, against what lies around it: a track's rust is not one."""
    from scipy import ndimage as nd
    a, k = a[..., :3].astype(np.float32), int(v.scale)

    def around(q):
        return grown(nd.zoom(nd.median_filter(q[::3, ::3], size=(2 * k // 3 | 1, 5 * k // 3 | 1)), 3, order=0), q)
    warm, light = a[..., 0] - a[..., 2], a.mean(axis=2)
    more = warm - around(warm)
    mask = (more > 18) & (light - around(light) > 5) & (a[..., 1] > 0.6 * a[..., 0])
    label, _ = nd.label(mask)
    out = []
    for i, box in enumerate(nd.find_objects(label), 1):
        blob = label[box] == i
        area = blob.sum() / v.scale ** 2
        high, wide = ((s.stop - s.start) / v.scale for s in box)
        if 0.1 < area < 1.8 and 0.25 < wide < 1.9 and 0.3 < high < 1.4:
            y, x = (box[j].start + blob.nonzero()[j].mean() for j in (0, 1))
            out.append((float(x / v.scale), float(v.high / 2 - y / v.scale), float(area), float(more[box][blob].mean())))
    return out


def settled(seen):
    """[(blob, flights, whether one of a pair)] of {flight: blobs}: what both flights show, and what one shows in a pair."""
    all_ = [(q, f) for f, them in seen.items() for q in them]
    out = []
    for q, f in all_:
        both = any(g != f and math.dist(q[:2], k[:2]) <= SAME for k, g in all_)
        pair = any(PAIR[0] <= abs(q[0] - k[0]) <= PAIR[1] and abs(q[1] - k[1]) <= 0.4 for k, _ in all_)
        if (both and (pair or q[2] >= LONE) or pair) and not any(math.dist(q[:2], k[0][:2]) <= SAME for k in out):
            out.append((q, "both" if both else FLIGHTS[f], pair))
    return out


def once(plates):
    """The plates of all rows, each place once, as the row shows it that has it further from its edge."""
    out, tree = [], {}
    for q in sorted(plates, key=lambda q: (-q["edge"], q["picture"], q["row"], q["at"])):
        i, j = (math.floor(c / SAME) for c in q["at"])
        if not any(math.dist(q["at"], k["at"]) <= SAME for a in (-1, 0, 1) for b in (-1, 0, 1) for k in tree.get((i + a, j + b), ())):
            tree.setdefault((i, j), []).append(q)
            out.append({**{k: x for k, x in q.items() if k != "edge"}, "k": "plate" if q["m2"] >= PLATE else "small"})
    return sorted(out, key=lambda q: (q["picture"], q["row"], q["at"]))


def white(a, v):
    """[u, v, score] of each short white bar across the gap (three white dots, or one bar) of a photo in frame v: lighter than what lies on both its
    sides and past its two ends, so that no sleeper, no rail and no kerb is one."""
    from scipy import ndimage as nd
    from PIL import Image
    k = v.scale
    g = a[..., :3].astype(np.float32).min(axis=2)
    base = np.asarray(Image.fromarray(nd.median_filter(g[::4, ::4], size=9)).resize((g.shape[1], g.shape[0])))
    e = np.clip(g - base, 0, None)
    bar, beside, cap = (nd.uniform_filter(e, size=(int(h * k), int(w * k))) for h, w in ((1.15, 0.26), (1.15, 0.3), (0.3, 0.26)))
    side = np.maximum(np.roll(beside, int(0.42 * k), 1), np.roll(beside, -int(0.42 * k), 1))
    ends = np.maximum(np.roll(cap, int(0.95 * k), 0), np.roll(cap, -int(0.95 * k), 0))
    r = bar - side - ends
    top = nd.maximum_filter(r, size=int(1.2 * k))
    return [(float(x / k), float(v.high / 2 - y / k), float(r[y, x])) for y, x in zip(*np.nonzero((r == top) & (r > 9)))]


def marker(seen, wide):
    """(u, v, score, flights) of a place's marker out of {flight: bars}, None where there is none: the best two flights show at one spot, or else the
    best of one flight, which is never sure."""
    a, b = (sorted((q for q in seen[f] if abs(q[1]) < MIDDLE and 0.7 < q[0] < wide - 0.7), key=lambda q: -q[2])[:4] for f in FLIGHTS)
    two = [(p, q) for p in a for q in b if math.dist(p[:2], q[:2]) < 0.6]
    if two:
        p, q = max(two, key=lambda t: t[0][2] + t[1][2])
        return p[0], p[1], p[2] + q[2], "both"
    if a or b:
        q = max(a + b, key=lambda q: q[2])
        return (*q, "april" if q in a else "august")
    return None


# ---------------------------------------------------------------------------------------------------------------------
# where a marker is due

class Net:
    """The tracks as ways that meet at shared nodes. lines: [[(x, y), ...]]"""

    def __init__(self, lines):
        self.lines, self.at = [list(q) for q in lines], {}
        for i, q in enumerate(self.lines):
            for k, p in enumerate(q):
                self.at.setdefault(self.key(p), []).append((i, k))

    @staticmethod
    def key(p):
        return round(p[0], 1), round(p[1], 1)

    def arms(self, p):
        return [(i, k, d) for i, k in self.at.get(self.key(p), ()) for d in (1, -1) if 0 <= k + d < len(self.lines[i])]

    def along(self, i, k, d, far):
        """The way from node k of line i in direction d for `far` m, past a line's end into the one that goes straightest on; None if it has no length."""
        way, seen, gone = [self.lines[i][k]], {i}, 0.0
        while gone < far:
            if not 0 <= k + d < len(self.lines[i]):
                turn = lambda a, b: (a[0] * b[0] + a[1] * b[1]) / (math.hypot(*a) * math.hypot(*b) + 1e-9)  # noqa: E731
                last = (way[-1][0] - way[-2][0], way[-1][1] - way[-2][1])
                on = [(turn(last, tuple(b - a for a, b in zip(self.lines[j][q], self.lines[j][q + e]))), j, q, e) for j, q, e in self.arms(way[-1]) if j not in seen]
                if not on or max(on)[0] < 0.8:
                    break
                _, i, k, d = max(on)
                seen.add(i)
                continue
            gone += math.dist(self.lines[i][k], self.lines[i][k + d])
            k += d
            way.append(self.lines[i][k])
        return shapely.LineString(way) if gone > 0 else None


def spots(net, points):
    """[{"at", "heading", "from", "points"}]: at each turnout the place in the middle between the two tracks that part, where they are APART, the heading
    away from the points, and how far it is from them. Two turnouts whose places fall within 4 m have one."""
    out = []
    for s in points:
        ways = [w for w in (net.along(*arm, LAST + 5) for arm in net.arms(s)) if w is not None and w.length > FIRST + 4]
        for x, a in enumerate(ways):
            for b in ways[:x]:
                if a.interpolate(FIRST).distance(b.interpolate(FIRST)) > 4:      # (one of them is the stem)
                    continue
                for m in np.arange(FIRST, min(a.length, LAST), 0.5):
                    p = a.interpolate(m)
                    if b.distance(p) < APART:
                        continue
                    far = b.project(p)
                    q, p0, q0 = b.interpolate(far), a.interpolate(m - 4), b.interpolate(max(0.0, far - 4))
                    h = (p.x + q.x - p0.x - q0.x, p.y + q.y - p0.y - q0.y)
                    size = math.hypot(*h)
                    at = [round((p.x + q.x) / 2, 2), round((p.y + q.y) / 2, 2)]
                    if size > 0 and not any(math.dist(at, o["at"]) < 4 for o in out):
                        out.append({"at": at, "heading": [round(h[0] / size, 5), round(h[1] / size, 5)], "from": float(m), "points": [round(c, 2) for c in s]})
                    break
    return out


def due():
    """Every place in the city where a marker is due, by local OSM's tracks and turnouts."""
    import osm_local
    W = R.Railway()
    lines = [g for g, t in W.rails if not t.get("tunnel")]
    near = shapely.STRtree(lines)
    points = [tuple(R.xy(W.frame, [n])[0]) for n in osm_local.nodes(lambda t: t.get("railway") == "switch")]
    points = [p for p in points if W.city.contains(shapely.Point(p)) and len(near.query(shapely.Point(p), predicate="dwithin", distance=1))]
    return spots(Net([list(shapely.get_coordinates(g)) for g in lines]), points)


def as_pictures(places, first=7001):
    """The places as pictures of SHEET rows each, for the tiles and the sheets."""
    return [{"n": first + i // SHEET, "set": "marks", "late": False, "row": list(SPOT), "rows": [{"at": p["at"], "heading": p["heading"]} for p in places[i:i + SHEET]]} for i in range(0, len(places), SHEET)]


# ---------------------------------------------------------------------------------------------------------------------
# over the city

HELD = {}


def held():
    """A process's own photos and tracks."""
    if not HELD:
        import lane_marks
        HELD["photos"] = {f: lane_marks.Photo(f, fetch=False, log=lambda *_, **__: None) for f in FLIGHTS}
        HELD["rails"] = shapely.STRtree([g for g, t in R.Railway().rails if not t.get("tunnel")])
    return HELD["photos"], HELD["rails"]


def here(p, photos):
    need = TR.tiles_of([p])
    return all(photo.has(*q) for photo in photos.values() for q in need)


def plates_of(p):
    """A picture's plates, None while a tile of it is missing."""
    photos, rails = held()
    if not here(p, photos):
        return p["n"], None
    out = []
    for k, v in zip("abcdef", TR.views(p)):
        def on(q, v=v):
            return len(rails.query(shapely.Point(v.place(*q[:2])), predicate="dwithin", distance=ON_TRACK)) > 0
        for q, flights, pair in settled({f: [q for q in yellow(v.photo(photo), v) if on(q)] for f, photo in photos.items()}):
            out.append({"picture": p["n"], "row": k, "at": [round(float(c), 2) for c in v.place(*q[:2])], "m2": round(q[2], 2),
                        "flights": flights, "pair": pair, "edge": round(min(q[0], v.wide - q[0], v.high / 2 - abs(q[1])), 2)})
    return p["n"], out


def marker_of(place):
    """A place's marker: {"at", "score", "flights"}, {} where there is none, None while a tile is missing."""
    photos, _ = held()
    p = as_pictures([place])[0]
    if not here(p, photos):
        return None
    v = TR.views(p)[0]
    got = marker({f: white(photo_, v) for f, photo_ in ((f, v.photo(photo)) for f, photo in photos.items())}, v.wide)
    return {} if got is None else {"at": [round(float(c), 2) for c in v.place(*got[:2])], "score": round(got[2], 1), "flights": got[3]}


def sure(m):
    return bool(m) and m["flights"] == "both" and m["score"] >= SURE


def over(jobs, fn, items):
    with ProcessPoolExecutor(jobs) as pool:
        yield from pool.map(fn, items, chunksize=4)


TASK = """You are reader {r} of orthophoto pictures of railway turnouts in Prague. Each picture has up to eight places, `a` to `h` (a b in the first line, c d in the second and so on), each {wide:.0f} m along
the tracks and {high:.0f} m across, with its own rulers: u from the left edge, v up from the middle, metres.

Where two tracks part, a **fouling point marker** may lie on the ground between them: a short bar across the gap, about 1.2 m long and 0.2 to 0.3 m wide, white with black stripes. From above it looks like three white dots one
above the other, or one white bar; in both photos it lies at the same spot. Not one: a lamp, a cabinet, a sleeper's end, a white stone or bag, a single dot. These are the places a program could not settle: many have none.

Pictures: {ns} in {folder}/ : NNNN.jpg is April 2026, NNNN.other.jpg August 2026. Read both of each with the Read tool, by eye: no scripts, no crops. Open nothing else in that folder or any other.

Write {file} with the Write tool: {{"reader": "{r}", "batch": "{batch}", "pictures": [{{"n": 7001, "places": {{"a": [[u, v, look, sure]], "b": [], ...}}}}]}}: u and v of its middle (to 0.3 m), look `dots`, `bar` or `?`,
sure `high`, `medium` or `low`. Every marker you see in the place, usually one or none; [] where there is none. Where something hides the ground between the tracks, or the picture shows no turnout there, the word "hidden" in place of the list.

The check, to run at the end (and the only command you run):
cd {root} && python -P -E tools/railway_marks.py --check {file}

Answer at the end in one line of at most 15 words.
"""


def draw(made, out):
    """Sheets of places (as_pictures) as files, both flights."""
    from PIL import Image, ImageDraw
    photos, _ = held()
    wide, high, px = SPOT
    W, H = int(wide * px) + 50, int(high * px) + 40
    big, small = SR.font(26), SR.font(16)
    for p in made:
        for f, end in (("leafoff", ""), ("summer", ".other")):
            sheet = Image.new("RGB", (2 * W, SHEET // 2 * H), (20, 20, 20))
            d = ImageDraw.Draw(sheet)
            for j, v in enumerate(TR.views(p)):
                x, y = j % 2 * W + 34, j // 2 * H + 20
                sheet.paste(Image.fromarray(SR.stretched(v.photo(photos[f]))), (x, y))
                d.text((x - 32, y), "abcdefgh"[j], fill=(255, 60, 255), font=big)
                for u in range(0, int(wide) + 1, 4):
                    d.line((x + u * px, y - 6, x + u * px, y), fill=(255, 60, 255))
                    d.text((x + u * px, y + high * px + 1), str(u), fill=(255, 60, 255), font=small, anchor="ma")
                for w in (-4, 0, 4):
                    d.text((x - 4, y + (high / 2 - w) * px), str(w), fill=(255, 60, 255), font=small, anchor="rm")
            sheet.save(os.path.join(out, f"{p['n']}{end}.jpg"), quality=90)


def sheets(places, out, batch=6):
    """The places left open drawn SHEET to a picture, both flights, and their readers' tasks. The sheets' places are kept in marks/sheets.json."""
    made = as_pictures(places)
    wide, high, _ = SPOT
    draw(made, out)
    SR.save(os.path.join(out, "sheets.json"), made)
    names = []
    for i in range(0, len(made), batch):
        for r, k in (("V", "K"), *((("W", "SK"),) if i == 0 else ())):       # (a second reader has the first batch too)
            name = f"{r}-{k}{i // batch + 1:03d}"
            with open(os.path.join(out, f"task-{name}.md"), "w", encoding="utf-8") as f:
                f.write(TASK.format(r=r, batch=name[2:], wide=wide, high=high, ns=", ".join(str(p["n"]) for p in made[i:i + batch]), folder=out, file=os.path.join(out, "read", name + ".json"), root=ROOT))
            names.append(name)
    return names


def checked(doc, made, log=print):
    """How many of a reader's records are not by the rules."""
    by, bad = {p["n"]: p for p in made}, 0
    for r in doc["pictures"]:
        p = by.get(r.get("n"))
        wrong = ["no such picture"] if p is None else [] if set(r.get("places", {})) == set("abcdefgh"[:len(p["rows"])]) else ["places: one entry for each"]
        for k, x in r.get("places", {}).items():
            if x != "hidden" and not (isinstance(x, list) and all(isinstance(q, list) and len(q) == 4 and TR.place(q[:2], *SPOT[:2]) and q[2] in LOOKS and q[3] in ("high", "medium", "low") for q in x)):
                wrong.append(f"{k}: [[u, v, one of {LOOKS}, sure]] or \"hidden\", not {x}")
        for w in wrong:
            log(f"{r.get('n')}: {w}")
        bad += bool(wrong)
    log(f"{len(doc['pictures'])} records, {bad} with something wrong")
    return bad


def by_place(places, found, made, read):
    """Each place where a marker is due with what stands there: `by` "photo" (sure by itself) or a reader's letter, `at` null where there is none; `by`
    null where nobody could say. read: {picture: {place: markers}} of the first reader, by letter."""
    looked = {}
    for name, them in sorted(read.items()):
        for n, got in them.items():
            p = next(q for q in made if q["n"] == n)
            for k, v, row in zip("abcdefgh", TR.views(p), p["rows"]):
                looked.setdefault(tuple(row["at"]), (name, v, got[k]))
    out = []
    for place, m in zip(places, found):
        q = {"due": place["at"], "points": place["points"], "at": None, "by": None}
        if sure(m):
            q.update(at=m["at"], by="photo", score=m["score"])
        elif tuple(place["at"]) in looked:
            name, v, got = looked[tuple(place["at"])]
            mid = [k for k in got if abs(k[1]) < 1.5] if got != "hidden" else []
            if got != "hidden":
                q["by"] = name
            if mid:
                best = min(mid, key=lambda k: abs(k[0] - v.wide / 2))
                q.update(at=[round(float(c), 2) for c in v.place(*best[:2])], sure=best[3])
        out.append(q)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("plates", "spots", "tiles", "fetch", "markers", "sheets", "settle"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--only", help="--plates: these pictures: 1001,1020-1031")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=R.OUT)
    a = ap.parse_args(argv)
    folder = os.path.join(a.out, "marks")
    os.makedirs(os.path.join(folder, "read"), exist_ok=True)

    def at(name):
        return os.path.join(folder, name)

    def load(name, other):
        return SR.load(at(name)) if os.path.exists(at(name)) else other
    if a.plates:
        only, done = SR.ranged(a.only) if a.only else None, load("plates.json", {})
        todo = [p for p in SR.load(os.path.join(a.out, "plan.json"))["pictures"] if p["set"] in R.ROWED and str(p["n"]) not in done and (only is None or p["n"] in only)]
        for i, (n, got) in enumerate(over(a.jobs, plates_of, todo), 1):
            if got is not None:
                done[str(n)] = got
            if i % 50 == 0 or i == len(todo):
                SR.save(at("plates.json"), done)
        print(f"{len(done)} pictures looked through, {sum(p['set'] in R.ROWED for p in SR.load(os.path.join(a.out, 'plan.json'))['pictures']) - len(done)} without; {sum(map(len, done.values()))} plates on their rows")
    if a.spots:
        SR.save(at("spots.json"), due())
    places = load("spots.json", [])
    if a.tiles and not TR.tiles(as_pictures(places), a.fetch, step=30, said=(lambda **kw: TR.journal(a.out, what="tiles", **kw)) if a.fetch else None):
        return 1
    if a.markers:
        found = list(over(a.jobs, marker_of, places))
        SR.save(at("markers.json"), found)
        print(f"{len(places)} places: {Counter('no tile' if m is None else 'sure' if sure(m) else 'open' for m in found)}")
    if a.sheets:
        found = load("markers.json", [])
        print(*sheets([p for p, m in zip(places, found) if m is not None and not sure(m)], folder))
    if a.check:
        return 1 if checked(SR.load(a.check), load("sheets.json", [])) else 0
    if a.settle:
        read = {}
        for name in sorted(os.listdir(at("read"))):
            read.setdefault(name[0], {}).update({p["n"]: p["places"] for p in SR.load(at(os.path.join("read", name)))["pictures"]})
        doc = {"plates": once([q for them in load("plates.json", {}).values() for q in them]), "markers": by_place(places, load("markers.json", []), load("sheets.json", []), read)}
        SR.save(os.path.join(a.out, "marks.json"), doc)
        print(f"{len(doc['plates'])} plates, {dict(Counter((q['k'], q['flights'], q['pair']) for q in doc['plates']))}")
        print(f"markers: {dict(Counter((q['by'], q['at'] is not None) for q in doc['markers']))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
