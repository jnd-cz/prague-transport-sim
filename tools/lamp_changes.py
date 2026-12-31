# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which street lamps of the archive go and which new ones come by the orthophoto's reading, and what that leaves unlit (#1542).

    python -P -E tools/lamp_changes.py          # the counts and the dark stretches -> reports/lamp-build/changes.json

The readings (raw/lamp-reading, tools/lamp_reading.py and tools/lamp_search.py) say what the photo of 2026 shows. The blind check of
31 December 2026 (#1656) says how far to trust them, and the maintainer the same day what to do with them: "tell me if there are other,
new lamps nearby or do we end up with unlit main streets. I would remove only those on the top (visible from above) level", and yes to
the finds that are not marked `low`. So a lamp of the archive goes where

- every reader it had, two at least, sees none there (lamp_reading.agreed_gone(): right at 93 % of the check's sample), or the third where these two
  differed, and
- its place is open to the sky by every source (`doubt` names what speaks against it), and
- no main street is left dark by it, and no place by an off-street track: see below, and
- no lamp beside it is lost with it: of 26, 2 to 6 m off, no list knows. Where only one reader saw such a lamp and none is drawn within CLOSE m of it, the old one stays.

**The level.** The archive has no height for a lamp, so its place alone decides. tools/lamp_levels.py has taken those within 2 m of another
level off already. Here every place goes that another source leaves in doubt: another level within NEAR m, a road or path under the ground
at any depth, water, or a surface (IPR's model of 2026 less its terrain) UP m high at the place and all round it.

**A dark stretch** is a length of a street's line with no lamp beside it (within WIDE m). It counts where a removal made it, and it is
longer than TWICE the street's usual step from lamp to lamp and than LONG m: up to that a lamp is at most 25 m away along the street, as
tools/lamp_wires.py DARK has it. **A main street** is a road of MAIN, or one with a tram track within RAIL m along half of the stretch. The
gone lamps of a main street's dark stretch stay, all of them, but for one with a new lamp within PLACED m: that one takes its place. So does one
within WIDE m of a main street's line that no lamp would be within DARK m of: a fork parts a street's line, and a stretch over it is then two short ones.
**By a track** within BESIDE m a gone lamp stays too where no other would be within DARK m: mostly the tram's own way off the street, which no street's line
follows. The coordinating session's proposal of 31 December 2026, until someone has looked at them; BESIDE = 0 is the rule without it.
"""
import gzip
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import lamp_levels  # noqa: E402
import lamp_reading as L  # noqa: E402
import support_reading as SR  # noqa: E402

OUT = os.path.join(SR.ROOT, "reports", "lamp-build")
READ = os.path.join("raw", "lamp-reading", "lamps.json.gz")
FOUND = os.path.join("raw", "lamp-search", "found.json.gz")
NEAR = 5.0        # m to another level: 52 of the 2,076 lamps that are gone
UP = 2.5          # m of a roof or a deck over the terrain
ROUND = 1.5       # m round a place the surface is asked at too: a lone branch is no roof
WIDE = 20.0       # m from a street's line to its lamps: a wide street's far pavement
LONG = 50.0       # m
DARK = 25.0       # m: tools/lamp_wires.py's
TWICE = 2.0
RAIL = 12.0       # m from a street's line to a track in it
CHECKED = (1, 2)  # the tiers the blind check drew from: up to 150 m from a track
SOURCE = "lamps-found"   # tools/sources.py: the finds
BY, HUNG = 1.0, 2.5      # m from a find to the overhead mast it stands on: as tools/features.py has it, and for one read as on a mast
PLACED = 10.0     # m from a gone lamp to the new one that stands for it
CLOSE = 4.0       # m: a lamp this near the one a third reader saw is that one (tools/lamp_search.py CLOSE)
BESIDE = 30.0     # m from a track
KEPT = ("beside", "street", "alone", "track")   # why a lamp stays that is gone and open to the sky
STEP = 5.0        # m between the points a stretch is asked for a track at
MAIN = {"trunk", "primary", "secondary"}
STREETS = MAIN | {"motorway", "tertiary", "residential", "living_street", "unclassified", "pedestrian"} | {k + "_link" for k in ("trunk", "primary", "secondary", "tertiary")}


def doubts(xy, over, water, under, high):
    """What speaks against each place being open to the sky, None where nothing does. `over`, `water`: lamp_levels.everything()'s, `under`: the
    shapes of the roads under the ground, `high`: m of the surface over the terrain, the least of the place and round it."""
    points, out = shapely.points(np.asarray(xy, float).reshape(-1, 2)), [None] * len(xy)

    def say(shapes, word, **how):
        if len(shapes):
            for i in shapely.STRtree(list(shapes)).query(points, **how)[0]:
                out[i] = out[i] or word
    say([s[1] for s in over], "level", predicate="dwithin", distance=NEAR)
    say(under, "tunnel", predicate="within")
    say(water, "water", predicate="within")
    return [w or ("surface" if h >= UP else None) for w, h in zip(out, high)]


def gaps(line, lamps):
    """The stretches of a line without a lamp: [(from, to)] in m along it, its ends with them. `lamps`: places within WIDE m of it."""
    at = sorted(shapely.line_locate_point(line, shapely.points(np.asarray(lamps, float).reshape(-1, 2))).tolist()) if len(lamps) else []
    at = [0.0, *at, line.length]
    return [(a, b) for a, b in zip(at[:-1], at[1:]) if b > a]


def longest(got):
    return max((b - a for a, b in got), default=0.0)


def tracked(line, a, b, rails):
    """Whether a tram track runs within RAIL m of half of the line's stretch from `a` to `b`."""
    if rails is None:
        return False
    q = shapely.line_interpolate_point(line, np.arange(a, b + 0.1, STEP))
    return len(set(rails.query(q, predicate="dwithin", distance=RAIL)[0].tolist())) * 2 >= len(q)


def darkened(streets, before, gone, new, rails=None):
    """[{street, main, line, from, to, was, usual, gone}] of the stretches a removal leaves dark: `streets` [(name, class, line)], `before` the places
    of the lamps today, `gone` the indices of those that go, `new` the places of those that come."""
    before = np.asarray(before, float).reshape(-1, 2)
    after = np.vstack([np.delete(before, sorted(gone), 0), np.asarray(new, float).reshape(-1, 2)])
    trees, out = [shapely.STRtree(shapely.points(v)) if len(v) else None for v in (before, after)], []
    gone = np.array(sorted(gone), int)
    for name, k, line in streets:
        near = [np.sort(t.query(line, predicate="dwithin", distance=WIDE)) if t is not None else np.zeros(0, int) for t in trees]
        lost = np.intersect1d(near[0], gone)
        if not len(lost):
            continue
        was, now = gaps(line, before[near[0]]), gaps(line, after[near[1]])
        steps = [b - a for a, b in was[1:-1] if b - a > 2.0]      # (two lamps across the street are one step)
        usual = float(np.median(steps)) if steps else 0.0
        where = shapely.line_locate_point(line, shapely.points(before[lost]))
        for a, b in now:
            mine = [int(i) for i, s in zip(lost, where) if a <= s <= b]
            old = longest([(max(a, p), min(b, q)) for p, q in was if q > a and p < b])
            if mine and b - a > max(LONG, TWICE * usual) and b - a > old + 0.5:
                out.append({"street": name, "class": k, "main": k.replace("_link", "") in MAIN or tracked(line, a, b, rails), "tram": tracked(line, a, b, rails),
                            "line": line, "from": a, "to": b, "was": old, "usual": usual, "gone": mine})
    return out


def main_streets(streets, rails=None):
    """The lines of the main streets, a tree."""
    return shapely.STRtree([line for _, k, line in streets if k.replace("_link", "") in MAIN or tracked(line, 0.0, line.length, rails)])


def decide(gone, doubt, lamps, new, streets, rails=None, beside=None):
    """({index into `gone`: why it stays}, the dark stretches of main streets before any lamp was kept). `gone`: the places of the lamps every reader has as
    gone, `doubt`: doubts() of them, `lamps`: the places of all others that give light, `new`: of the finds, `beside`: per gone lamp the place of another one
    reader saw by it, or None."""
    stay = {i: w for i, w in enumerate(doubt) if w}
    go = [i for i in range(len(gone)) if i not in stay]
    lamps = np.asarray(lamps, float).reshape(-1, 2)
    before = np.vstack([lamps, np.asarray(gone, float).reshape(-1, 2)])
    dark = darkened(streets, before, {len(lamps) + i for i in go}, new, rails)
    replaced = cKDTree(np.asarray(new, float)).query(np.asarray(gone, float))[0] <= PLACED if len(new) and len(gone) else np.zeros(len(gone), bool)
    for d in dark:
        d["gone"] = [i - len(lamps) for i in d["gone"]]
        if d["main"]:
            stay.update({i: "street" for i in d["gone"] if not replaced[i]})
    drawn = np.vstack([lamps, np.asarray(new, float).reshape(-1, 2)])
    for i in go:
        if beside and beside[i] and i not in stay and (not len(drawn) or np.hypot(*(drawn - beside[i]).T).min() > CLOSE):
            stay[i] = "beside"
    rest = [i for i in go if i not in stay]
    if rest:
        points = np.asarray(gone, float)[rest]
        lit = np.vstack([lamps, np.asarray(new, float).reshape(-1, 2), *(np.asarray(gone, float)[[i]] for i in stay)])
        by_street = set(main_streets(streets, rails).query(shapely.points(points), predicate="dwithin", distance=WIDE)[0].tolist())
        by_rail = set(rails.query(shapely.points(points), predicate="dwithin", distance=BESIDE)[0].tolist()) if rails is not None and BESIDE else set()
        far = cKDTree(lit).query(points)[0] > DARK if len(lit) else np.ones(len(rest), bool)
        stay.update({i: "alone" if k in by_street else "track" for k, i in enumerate(rest) if far[k] and k in by_street | by_rail})
    return stay, dark


# ---------------------------------------------------------------------------------------------------------------------
# the city's own data

def opened(path, root=SR.ROOT):
    from lamp_wires import needed
    with gzip.open(needed(path, root), "rt", encoding="utf-8") as f:
        return json.load(f)


def certain(found):
    """The finds a build takes: not those marked `low` that no last reader confirmed (#1656: 58 of 59 right against 3 of 7)."""
    from sources import unfit
    return [f for f in found if not unfit(SOURCE, f)]


def add(features, new):
    """Puts the finds into a feature layer as a group of their own, each on the overhead mast it was read to share, and says what each was read as:
    {id: {"hang", "family"}}."""
    poles = [(i, g["xy"][2 * k:2 * k + 2]) for g in features["groups"] if g["kind"] == "catenary_pole" for k, i in enumerate(g["id"])]
    at = [f["at"] for f in new]
    d, k = cKDTree([p for _, p in poles]).query(at) if poles and new else (np.full(len(new), np.inf), np.zeros(len(new), int))
    ids = [f"read:{x:.1f},{y:.1f}" for x, y in at]
    if new:
        features["groups"].append({"kind": "light_on_pole", "source": SOURCE, "mount": "ground", "id": ids, "xy": [v for p in at for v in p],
                                   "on": [poles[j][0] if m <= (HUNG if f["hang"] == "mast" else BY) and f["hang"] != "wall" else None for f, m, j in zip(new, d, k)]})
    return {i: {"hang": f["hang"], "family": f["family"]} for i, f in zip(ids, new)}


def named_streets(xy, frame):
    """[(name, class, line)] of OSM's streets above the ground round the places, the ways of one name and class joined; one without a name goes by its way."""
    import osm_local
    xy, parts = np.asarray(xy, float), defaultdict(list)
    for w in osm_local.ways(lambda t: t.get("highway") in STREETS and not lamp_levels.yes(t, "tunnel") and t.get("area") != "yes",
                            bbox=frame.bbox([xy.min(0) - 60, xy.max(0) + 60], 20.0)):
        t, g = w["tags"], w["geometry"]
        if len(g) > 1:
            x, y = frame.xy(np.array([p["lat"] for p in g]), np.array([p["lon"] for p in g]))
            parts[t.get("name") or f"way {w['id']}", t["highway"]].append(shapely.LineString(np.c_[x, y]))
    return [(name, k, line) for (name, k), v in sorted(parts.items()) for line in shapely.get_parts(shapely.line_merge(shapely.union_all(v))) if line.length > 1]


def underground(frame):
    """The shapes of OSM's roads and paths under the ground, whatever their depth (lamp_levels.py leaves the deep ones out)."""
    import osm_local
    ways = osm_local.ways(lambda t: "highway" in t and (lamp_levels.yes(t, "tunnel") or lamp_levels.number(t.get("layer", "0"), 0) < 0))
    out = []
    for w in ways:
        g = w["geometry"]
        if len(g) > 1:
            x, y = frame.xy(np.array([p["lat"] for p in g]), np.array([p["lon"] for p in g]))
            out.append(shapely.LineString(np.c_[x, y]).buffer(lamp_levels.half(w["tags"]) + lamp_levels.AROUND))
    return out


def surface(xy):
    """m of IPR's surface model over its terrain, the least of each place and four round it."""
    from geo import ORIGIN
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    top, ground, xy = IprDsm(), IprDtm(), np.asarray(xy, float).reshape(-1, 2) + ORIGIN
    some = [xy + d for d in ((0, 0), (ROUND, 0), (-ROUND, 0), (0, ROUND), (0, -ROUND))]
    return np.nan_to_num(np.min([top.sample(q[:, 0], q[:, 1]) - ground.sample(q[:, 0], q[:, 1]) for q in some], axis=0), nan=0.0)


def tracks_of(root=SR.ROOT):
    """The tram tracks above the ground, a tree of their lines."""
    import city_placement
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    return shapely.STRtree(shapely.get_parts(shapely.union_all(city_placement.Net(g).lines).difference(SR.covered(root, g))))


def of_city(features, root=SR.ROOT, log=print):
    """What the readings change in a feature layer whose lamps tools/lamp_types.py has named: {"gone": [row], "stay": {id: why}, "go": {ids}, "new": [find],
    "dark": [stretch], "lamps": [place], ...}."""
    import lamp_wires as W
    from geo import Frame
    frame = Frame()
    rows = opened(READ, root)["lamps"]
    twin = {p["id"]: [p["id"], *p["also"]] for p in L.once(L.archive())}
    gone = [r for r in rows if L.agreed_gone(r) and r["tier"] in CHECKED]
    mine = {i: k for k, r in enumerate(gone) for i in twin.get(r["id"], [r["id"]])}
    new = certain(opened(FOUND, root)["found"])
    ids = {i for g in features["groups"] if g.get("lamp") for i, t in zip(g["id"], g["lamp"]) if t and t != "none"}
    rest = {"groups": [{**g, "lamp": ["none" if i in mine else t for i, t in zip(g["id"], g["lamp"])], "lampBy": ["same"] * len(g["id"])} for g in features["groups"] if g.get("lamp")]}
    lamps = W.lights(rest)[0]
    xy, came = [r["at"] for r in gone], [f["at"] for f in new]
    over, water = lamp_levels.everything(xy, root, log)
    doubt = doubts(xy, over, water, underground(frame), surface(xy))
    streets, rails = named_streets(xy, frame), tracks_of(root)
    lit = [k for k, r in enumerate(gone) if any(i in ids for i in twin.get(r["id"], [r["id"]]))]      # (one the build leaves dark today darkens nothing)
    stay, dark = decide([xy[k] for k in lit], [doubt[k] for k in lit], lamps, came, streets, rails,
                        [(gone[k].get("beside") or {}).get("at") for k in lit])
    stay = {lit[i]: w for i, w in stay.items()} | {k: w for k, w in enumerate(doubt) if w}
    for d in dark:
        d["gone"] = [gone[lit[i]]["n"] for i in d["gone"]]
    return {"gone": gone, "stay": {gone[k]["n"]: w for k, w in sorted(stay.items())}, "go": {i for i, k in mine.items() if k not in stay}, "new": new, "dark": dark,
            "lamps": lamps, "lit": {gone[k]["n"] for k in lit}, "streets": streets, "rails": rails, "rows": rows}


def main():
    import lamp_types
    features = lamp_types.read("city.features.json")
    lamp_types.of_city(features, changes=False)
    c = of_city(features)
    n = Counter(c["stay"].values())
    print(f"{len(c['gone'])} lamps gone for every reader, {len(c['gone']) - len(c['stay'])} go, {len(c['stay'])} stay ({dict(n)}); {len(c['new'])} new")
    at, came = {r["n"]: r["at"] for r in c["gone"]}, [f["at"] for f in c["new"]]
    top = [r for r in c["gone"] if c["stay"].get(r["n"], "street") in KEPT]
    kept = {w: [at[k] for k, v in c["stay"].items() if k in c["lit"] and (v in KEPT) == (w == "street")] for w in ("street", "other")}
    some = lambda *v: np.vstack([np.asarray(q, float).reshape(-1, 2) for q in v])  # noqa: E731
    lamps = {"before": some(c["lamps"], [at[k] for k in c["lit"]]), "all": some(c["lamps"], kept["other"], came), "after": some(c["lamps"], kept["other"], kept["street"], came)}
    seen = [r.get("foot") or r["at"] for r in c["rows"] if L.word(r) in ("there", "off") and "is" not in r]
    print(f"{len(top)} of them on the top level, {sum(r['n'] in c['lit'] for r in top)} of these lit in the game today. If all of these went:")
    far = {}
    for name, v in (("any lamp of the game", lamps["all"]), ("a lamp a reader has seen, or a new one", some(seen, came)), ("a new one", some(came))):
        d = far[name] = cKDTree(v).query([r["at"] for r in top])[0]
        print(f"  {name} within 10, 20, 30 m: " + ", ".join(str(int((d <= m).sum())) for m in (10, 20, 30)))
    dark = {}
    for d in sorted(c["dark"], key=lambda d: d["from"] - d["to"]):      # (a road's two carriageways have one stretch each: the longer one stands for both)
        if not any(set(d["gone"]) & set(q["gone"]) and q["main"] >= d["main"] for q in dark.values()):
            dark[len(dark)] = d
    dark = list(dark.values())
    print(f"dark stretches made by them: {len(dark)}, {sum(d['main'] for d in dark)} on main streets")
    for w, words in (("alone", f"by a main street and no lamp within {DARK:.0f} m, in no such stretch"), ("track", f"the same by a track within {BESIDE:.0f} m"), ("beside", "another lamp beside it on no list")):
        print(f"{words}: {[n for n, v in c['stay'].items() if v == w]}")
    os.makedirs(OUT, exist_ok=True)
    out = []
    for d in dark:
        m = shapely.line_interpolate_point(d["line"], (d["from"] + d["to"]) / 2)
        out.append({"street": d["street"], "class": d["class"], "main": d["main"], "tram": d["tram"], "at": [round(m.x, 1), round(m.y, 1)], "was": round(d["was"], 1),
                    "now": round(d["to"] - d["from"], 1), "usual": round(d["usual"], 1), "gone": d["gone"]})
    counts = {"before": lamps["before"], "removed": some([at[n["n"]] for n in top if n["n"] in c["lit"]]), "added": some(came), "all": lamps["all"], "after": lamps["after"]}
    trees = {k: shapely.STRtree(shapely.points(v)) for k, v in counts.items()}
    per = defaultdict(lambda: {"class": set(), "tram": False, **{k: set() for k in trees}, **{"longest " + k: 0.0 for k in lamps}})
    for name, k, line in c["streets"]:
        s = per[name]
        s["class"].add(k)
        s["tram"] |= tracked(line, 0.0, line.length, c["rails"])
        for q, tree in trees.items():
            near = tree.query(line, predicate="dwithin", distance=WIDE)
            s[q] |= set(near.tolist())
            if q in lamps:
                s["longest " + q] = max(s["longest " + q], longest(gaps(line, lamps[q][near])))
    table = {k: {"class": sorted(s["class"]), "tram": bool(s["tram"]), **{q: len(s[q]) for q in trees}, **{"longest " + q: round(s["longest " + q]) for q in lamps}} for k, s in sorted(per.items())}
    SR.save(os.path.join(OUT, "changes.json"), {"stay": {str(k): w for k, w in c["stay"].items()}, "dark": out, "streets": {k: s for k, s in table.items() if s["removed"] or s["added"]}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
