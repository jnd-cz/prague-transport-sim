# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stop's platform as the game reads it, for any track and direction (#1058): its widths, whether the survey draws
it, the stop's kind (Vienna type, stand-in), where people stand and walk, where its sign's pole and a rule's shelter
stand. tools/city_placement.py writes them into each stop's record of data/city.placement.json; the page reads them
along a route (src/placementAlong.js `stops`).

    python -P -E tools/stop_platform.py            # the counts over the city's stops, nothing written
    python -P -E tools/stop_platform.py --check    # the five lines' own direction against what the page works out
                                                   # from their line files (reports/stop_platform.check.json)

The rules are the page's (src/platformRules.js `across`, `stopOf`, `stopWalk`; src/platforms.js `buildStop`, `nearOne`)
and their survey reads (tools/network.py `Stops`), along a walk of the graph in place of one line's route:

- **The platform** (`platform_along`): the stop's bound platform (data/city.stops.json `platform`) by its points along
  the walk: from s0 to s1, on its side, `far` its farthest point's offset (tools/placement.py `along`); the stop's own
  where it lies on the doors' side (the right) and covers the stop zone (s0 before 8 m, s1 past 20 m before the stop
  point). Its strip runs from INNER m off the axis to `outer` (`across`: an area's farthest point, 2-6 m wide; a line's
  tagged width, else twice its offset, 2.4-3.5 m).
- **A Vienna-type stop** (`vienna`: the kerb's offset, tools/placement.py `vienna`): the sidewalk is its platform, from
  the kerb 2 m out.
- **`surveyed`**: the survey draws the platform (its middle a platform, an island or a sidewalk; a Vienna-type stop's
  sidewalk): the page draws no strip. **`standIn`**: no platform of the stop's own, no Vienna type, and the survey draws
  none 16 m before the stop point 2.8 m right: the page draws a strip STAND_LEN m long, 1.5-4.1 m right.
- **`strip`** [place, place, inner, outer]: the strip the page draws, from its start to its end along the track: the
  stop's platform where the survey draws none, else the stand-in. Whether the survey draws it is read at the middle
  of OSM's rectangle and, where that finds none, along the whole platform 2.5 m right of the track (`drawn_edge`: the
  outer edge is then the survey's, no further than OSM's). A platform the survey does not draw takes from OSM
  only where it lies along the track; across it is the standard strip (STAND), and so are the stop's `inner`, `outer`
  and band (maintainer, #1058, 2026-12-11: OSM's rectangle there is not where the edge stands).
- **A stop with no platform bound** has the timetable's: GTFS_LEN m back from 1 m past its point, its width by the
  point's offset (`gtfs_platform`).
- **The maintainer's word** on a platform OSM draws and the survey does not (data/truth.json `stopPlatforms`, from
  tools/city_stops_review.py's cards): `platform` keeps the strip, `ground` leaves it out (the survey's ground is the
  platform), `street` makes the stop Vienna-type with the kerb the survey has (`kerb`).
- **`shelterOuter`**: where a platform's shelter may stand out to: the platform's outer edge, no further than the
  survey's platform at the shelter's place (OSM's island at Palackého náměstí is 6.2 m out, the survey's 4.5 m).
- **`band`** [from, to], m right of the track, where people stand, as computed (not rounded). Where those who got off
  walk along and the deepest row of those waiting are the game's rule on the band (src/platformRules.js stopWalk,
  #249; `walk_lanes` here for the check).
- **`post`** [place, off]: the sign's pole: at the sign where the build knows its pole clear of the track (`signOff`),
  else POST_AHEAD m past the stop point, POST_OFF m right (a Vienna-type stop's POST_KERB m past the kerb).
- **`shelter`** [place, off, model]: a rule's shelter, only where OSM tags the stop's platform with one
  (`shelter=yes`) and no surveyed shelter stands within SHELTER_NEAR m along the track on its side, within
  SHELTER_ACROSS m across (the survey's own is drawn by its tile): SHELTER_BACK m behind the stop point at the
  platform's back (a Vienna-type stop's SHELTER_KERB m past the kerb), its front to the track. A stop with neither has
  none (maintainer, PR #1198, 2026-12-10: "Put them where the survey marked space for them and when OSM tags it,
  leave the rest without shelter"; before, the page's rule stood one at every stop of ours: 470 of 634, 267 of them
  where OSM tags none).
"""
import argparse
import json
import math
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import placement as pl  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = os.path.join(ROOT, "reports", "stop_platform.check.json")
INNER = 1.5           # m off the track's axis: a platform's inner edge
STAND = (1.5, 4.1)    # m right: a stand-in platform's strip
BARE = (1.5, 3.9)     # m right: the band at a stop the survey draws and OSM does not (OSM's narrowest width, 2.4 m)
STAND_LEN = 30        # m: a stand-in platform's length, ending 1 m before the stop point
SHELTER_BACK = 12     # m: a rule's shelter's middle behind the stop point
RULE_DEPTH = 1.858    # m: the depth of the P.3 a rule stands (src/shelters.js)
RULE_MODEL = "P.3"
SHELTER_KERB, SHELTER_OFF = 2.4, 3.4
SHELTER_NEAR, SHELTER_ACROSS = 25.0, 4.0
POST_AHEAD, POST_OFF, POST_KERB = 0.5, 2.3, 0.6
SURVEYED = {"platform", "island", "sidewalk"}  # (where the survey draws the platform: no strip of the page's)
NEAR = pl.NEAR        # m: a platform this near the track on average is drawn along it
LEN = (8.0, 120.0)    # m: a platform shorter or longer is not drawn (tools/placement.py along)
GTFS_LEN = 32.0       # m: the platform of a stop known by its timetable point alone
ZONE = (8.0, 20.0)    # m before the stop point: a platform starting before the first and ending past the second is the stop's


def r2(v):
    return round(float(v), 2)


def across(area, w, far, gtfs=False):
    """(inner, outer) of a platform's strip across its track (src/platformRules.js across)."""
    if area:
        return INNER, min(INNER + 6, max(INNER + 2, far))
    return INNER, INNER + (w or max(2.4, min(3.5, far + 1 - INNER if gtfs else 2 * far - 2 * INNER)))


def platform_along(proj):
    """A platform by its points along a walk (`proj`: [(s, distance, lateral + left)] of its points): {s0, s1, side,
    far}, or None where it is not drawn along it (farther than NEAR on average, shorter or longer than LEN)."""
    if not proj:
        return None
    s0, s1 = min(q[0] for q in proj), max(q[0] for q in proj)
    if sum(q[1] for q in proj) / len(proj) > NEAR or not LEN[0] <= s1 - s0 <= LEN[1]:
        return None
    side = 1 if sum(q[2] for q in proj) > 0 else -1
    return {"s0": s0, "s1": s1, "side": side, "far": max(q[2] * side for q in proj)}


def gtfs_platform(s, off, side):
    """The platform of a stop with none bound (OSM draws none, the maintainer gave none): by the timetable's point at
    the walk's `s`, `off` m to its `side`: GTFS_LEN m back from 1 m past it, room for a two-car set (tools/placement.py
    along, a line's `gtfs` platform)."""
    return {"s0": s + 1 - GTFS_LEN, "s1": s + 1, "side": 1 if side == "left" else -1, "far": off, "gtfs": True}


def kerb(R, survey, s0, s1):
    """The kerb's offset along s0..s1, m right of the track: the first raised class out from 3.4 to 12 m, the mean over
    the stretch, 6.0 where none (tools/placement.py vienna's measure, without its test of the lane)."""
    found, s = [], s0 + 3
    while s < s1 - 2:
        off = 3.4
        while off <= 12 + 1e-9:
            if survey.class_at(*pl.offset(R, s, -off)) in pl.RAISED:
                found.append(off)
                break
            off += 0.4
        s += 4
    return sum(found) / len(found) if found else 6.0


def own(P, target):
    """Whether the platform along the walk is the stop's own: on the doors' side, over the stop zone."""
    return bool(P) and P["side"] < 0 and P["s0"] < target - ZONE[0] and P["s1"] > target - ZONE[1]


def walk_lanes(band, kerb):
    """(lane, wait) of a stop's band (src/platformRules.js stopWalk)."""
    if kerb is not None:
        return kerb + 0.9, kerb - 0.5
    inner, outer = band
    lane = inner + max(1.4, min(2.2, outer - inner - 0.55))
    return lane, min(outer - 0.35, lane - 0.45)


def near_shelter(shelters, x, y, hx, hy, lat):
    """Whether a surveyed shelter ([x, y]) stands near a rule's spot `lat` m left of the track's point x, y, heading hx,
    hy (src/platforms.js nearOne)."""
    for sx, sy in shelters:
        dx, dy = sx - x, sy - y
        al, ac = dx * hx + dy * hy, -dx * hy + dy * hx
        if abs(al) < SHELTER_NEAR and (ac > 0) == (lat > 0) and ac != 0 and abs(ac - lat) < SHELTER_ACROSS:
            return True
    return False


DRAWN_OFF, DRAWN_STEP, DRAWN_SHARE = 2.5, 2.0, 0.5


def drawn(cls, s0, s1):
    """Whether the survey draws a platform between s0 and s1: a platform, an island or a sidewalk DRAWN_OFF m right of
    the track at DRAWN_SHARE of the places DRAWN_STEP m apart along it. The one point at the middle of OSM's rectangle
    missed 14 of the 23 it found undrawn (graph of 573a550f): a shelter's roof cuts a hole in the survey's area there
    (Výstaviště B, Kolbenova B, Pankrác B), or OSM's rectangle is wider than the platform and its middle lies past it
    (Lotyšská A: the survey's platform 1.4-3.6 m, the middle 4.5 m out) (maintainer, PR #1221)."""
    return drawn_edge(cls, s0, s1) is not None


PAVED = SURVEYED | {"paved"}   # (read along the platform, paving beside the track is the platform too: drawn_edge)


def drawn_edge(cls, s0, s1, classes=SURVEYED):
    """The outer edge, m right of the track, of the platform the survey draws between s0 and s1 (`drawn`): the median
    of where its area ends past DRAWN_OFF at the places that have it; None where the survey draws none. `classes`:
    PAVED where a platform, island or sidewalk was not found: the survey draws some platforms as plain paving
    (Perunova B, a strip 1.3-3.0 m out between the track and the road: maintainer, PR #1221; Lihovar A)."""
    n = max(1, int((s1 - s0) / DRAWN_STEP))
    at = [s0 + (s1 - s0) * (k + 0.5) / n for k in range(n)]
    edges = []
    for s in at:
        lat = DRAWN_OFF
        while lat < INNER + 6 and cls(s, -lat) in classes:
            lat += 0.1
        if lat > DRAWN_OFF:
            edges.append(lat)
    return sorted(edges)[len(edges) // 2] if len(edges) >= DRAWN_SHARE * len(at) else None


def stop_things(R, survey, target, vienna, P, plat, sign=None, sign_off=None, shelters=(), tagged=None, said=None):
    """One stop's things along the route `R` (tools/placement.py Route) at its stop point `target`: `vienna` its kerb's
    offset or None, `P` its bound platform along R (platform_along) or None, `plat` the platform's record ({area, w}),
    `sign`, `sign_off` its sign's s and its pole's offset where known, `shelters` the surveyed ones' [x, y], `tagged`
    whether OSM tags the platform with a shelter (None: the platform's record says, `shelter`), `said` the maintainer's
    word on a platform the survey does not draw (data/truth.json stopPlatforms: "ground", no strip). Returns
    {inner, outer, surveyed, standIn, shelterOuter, strip, band, lane, wait, post: (s, off), shelter: (s, off, model) or None}
    (inner, outer, surveyed None where the stop has no platform of its own and is no Vienna type)."""
    cls = lambda s, lat: survey.class_at(*pl.offset(R, s, lat))  # noqa: E731
    osm = P if own(P, target) else None
    inner = outer = surveyed = shelter_outer = None
    if vienna is not None:
        inner, outer, surveyed = vienna, vienna + 2, True
    elif osm:
        inner, outer = across(plat.get("area"), plat.get("w"), osm["far"], osm.get("gtfs"))
        surveyed = said == "ground" or cls((osm["s0"] + osm["s1"]) / 2, -(inner + outer) / 2) in SURVEYED
        if not surveyed:
            # (the survey read along the platform: its edge is the survey's there, no further than OSM's)
            edge = drawn_edge(cls, osm["s0"], osm["s1"]) or drawn_edge(cls, osm["s0"], osm["s1"], PAVED)
            if edge is not None:
                surveyed, outer = True, min(outer, max(INNER + 1.5, round(edge, 2)))
        if not surveyed:
            # (a platform the survey does not draw: OSM's rectangle says only where it lies along the track, its edge
            # stands at the standard distance, as a stand-in's strip: maintainer, #1058, 2026-12-11)
            inner, outer = STAND
    if osm:
        # (out to the survey's platform at the shelter's place, where it has one there)
        shelter_outer, lat, last = outer, inner + 0.5, None
        while lat <= outer + 0.01:
            if cls(target - SHELTER_BACK, -lat) == "platform":
                last = lat
            elif last is not None:
                break
            lat += 0.25
        if last is not None:
            shelter_outer = min(outer, last + 0.25)
    stand = not osm and vienna is None and cls(target - STAND_LEN / 2 - 1, -2.8) not in SURVEYED
    # (a platform's band out to its shelter's edge in whole centimetres, as a line's file keeps it: tools/network.py cm)
    band = [vienna, vienna + 2] if vienna is not None else [inner, math.floor(shelter_outer * 100 + 0.5) / 100] if osm         else list(STAND if stand else BARE)
    lane, wait = walk_lanes(band, vienna)
    post = (sign, sign_off) if sign is not None and sign_off is not None else \
        (target + POST_AHEAD, -(vienna + POST_KERB) if vienna is not None else -POST_OFF)
    lat = -(vienna + SHELTER_KERB) if vienna is not None else -(shelter_outer - 0.1 - RULE_DEPTH / 2) if osm else -SHELTER_OFF
    x, y, hx, hy = R.at(target - SHELTER_BACK)
    tagged = bool((plat or {}).get("shelter")) if tagged is None else tagged
    shelter = (target - SHELTER_BACK, lat, RULE_MODEL) if tagged and not near_shelter(shelters, x, y, hx, hy, lat) else None
    # (the strip the page draws: the stop's platform where the survey draws none, else a stand-in)
    strip = (osm["s0"], osm["s1"], inner, outer) if osm and not surveyed else (target - STAND_LEN - 1, target - 1, *STAND) if stand else None
    return {"inner": inner, "outer": outer, "surveyed": surveyed, "standIn": stand, "shelterOuter": shelter_outer, "strip": strip,
            "band": band, "lane": lane, "wait": wait, "post": post, "shelter": shelter}


FIELDS = ("inner", "outer", "shelterOuter")


def record(t, at):
    """A stop's things as its record keeps them (data/city.placement.json `stops`): `at(s)` the place [edge, m] of the
    walk's s. Null widths are left out."""
    out = {k: r2(t[k]) for k in FIELDS if t[k] is not None}
    # (the band as it was computed, not rounded: the passengers' places come from it, and a last digit's difference
    # from the page's own value moved a boarding on some seeds: 3.3499999999999996 against 3.35 at Dvorce, line 17
    # seeds 3 and 5. The lanes they walk are the game's rule on the band, src/platformRules.js stopWalk)
    out["band"] = [float(v) for v in t["band"]]
    if t["surveyed"] is not None:
        out["surveyed"] = bool(t["surveyed"])
    if t["standIn"]:
        out["standIn"] = True
    if t["strip"]:
        out["strip"] = [at(t["strip"][0]), at(t["strip"][1]), r2(t["strip"][2]), r2(t["strip"][3])]
    out["post"] = [at(t["post"][0]), r2(t["post"][1])]
    if t["shelter"]:
        out["shelter"] = [at(t["shelter"][0]), r2(t["shelter"][1]), t["shelter"][2]]
    return out


def counts(stops):
    """What the city's stops hold, for the log and the PR: how many have each field."""
    c = Counter()
    for st in stops:
        c["stops"] += 1
        c["Vienna-type"] += st.get("vienna") is not None
        c["stand-in"] += bool(st.get("standIn"))
        c["own platform"] += st.get("vienna") is None and "inner" in st
        c["no platform, the survey's"] += st.get("vienna") is None and "inner" not in st and not st.get("standIn")
        c["drawn by the survey"] += bool(st.get("surveyed"))
        c["band"] += "band" in st
        c["post at the sign's pole"] += "post" in st and st.get("signOff") is not None
        c["post by rule"] += "post" in st and st.get("signOff") is None
        c["strip drawn by the page"] += "strip" in st
        c["rule's shelter"] += "shelter" in st
        c["sign"] += st.get("sign") is not None
        c["platform ends"] += "p0" in st
    return dict(c)


# ---------------------------------------------------------------- the check: the page's rules on a line's files
def page_stops(data, network):
    """What the page works out for a line's own stops from its files (src/platformRules.js platformsOf, stopOf;
    src/platforms.js buildStop, without the shelter's giving way): per stop {name, target, kerb, inner, outer, surveyed,
    standIn, shelterOuter, band, lane, wait, post: (s, off), shelter: (s, off)}."""
    net = {r["i"]: r for r in network.get("platforms") or []}
    plats = []
    for i, p in enumerate(data.get("platforms") or []):
        if not p.get("path"):
            continue
        inner, outer = across(p.get("area"), p.get("w"), p["far"], p.get("gtfs"))
        q = {"back": p["path"] == "back", "s0": p["s0"], "s1": p["s1"], "side": p["side"], "inner": inner, "outer": outer,
             "ours": p.get("ours"), "kerb": p.get("vienna") if p["side"] < 0 else None, "surveyed": net[i]["surveyed"]}
        if q["kerb"] is not None:
            q.update(inner=q["kerb"], outer=q["kerb"] + 2, surveyed=True)
        plats.append(q)
        for a in p.get("also") or []:
            plats.append({**q, "back": a["path"] == "back", "s0": a["s0"], "s1": a["s1"], "side": a["side"], "ours": None})
    length = pl.Route(data["path"]).length
    out = []
    for i, st in enumerate(data["stops"]):
        N = network["stops"][i]
        t = min(st["sign"] if st.get("sign") is not None else st["s"] + pl.STOP_AHEAD, length - 2)
        osm = next((p for p in plats if not p["back"] and p["side"] < 0 and p["s0"] < t - 8 and p["s1"] > t - 20), None) or \
            next((p for p in plats if p["back"] and p["ours"] and p["ours"][0] < t - 8 and p["ours"][1] > t - 20), None)
        kerb = osm["kerb"] if osm else st.get("vienna")
        so = N["outer"] / 100 if osm and N.get("outer") is not None else None
        band = [kerb, kerb + 2] if kerb is not None else [osm["inner"], so if so is not None else osm["outer"]] if osm \
            else list(STAND if N["stand"] else BARE)
        lane, wait = walk_lanes(band, kerb)
        post = (st["sign"], st["signOff"]) if st.get("signOff") is not None else (t + POST_AHEAD, -(kerb + POST_KERB) if kerb is not None else -POST_OFF)
        lat = -(kerb + SHELTER_KERB) if kerb is not None else -(so - 0.1 - RULE_DEPTH / 2) if so is not None else -SHELTER_OFF
        out.append({"name": st["name"], "target": t, "kerb": kerb, "inner": osm["inner"] if osm else kerb,
                    "outer": osm["outer"] if osm else kerb + 2 if kerb is not None else None,
                    "surveyed": osm["surveyed"] if osm else True if kerb is not None else None, "standIn": bool(N["stand"]),
                    "shelterOuter": so, "band": band, "lane": lane, "wait": wait, "post": post, "shelter": (t - SHELTER_BACK, lat),
                    "borrowed": bool(osm and osm["back"]),
                    "several": sum(1 for p in plats if not p["back"] and p["side"] < 0 and p["s0"] < t - 8 and p["s1"] > t - 20) > 1})
    return out


WIDTH_TOL, PLACE_TOL, MATCH = 0.01, 1.0, 30.0   # m: the issue's "widths within 1 cm, places within 1 m"; a stop this near is the line's
BEGINS = 40.0   # m: a line's stop this near its route's start has its platform behind the route (tools/city_placement.py BEHIND)
WHY = {"begins": "the line's route begins at the stop: the page sees nothing behind it, the build measures the track continued behind",
       "point": "the two builds' stop points differ (the city's lists', #1026): what stands by the point follows it",
       "borrowed": "the line draws this platform along its back path: its width is measured from the other track there",
       "several": "OSM draws the platform as several ways: the page takes the first in the line file, the build the one the stop is bound to",
       "read": "the page reads the survey at one point, the middle of OSM's rectangle (a shelter's hole, or past a narrow platform); the build along the platform, with the survey's edge",
       "undrawn": "the survey does not draw the platform: the page takes its width from OSM's rectangle, the build the standard strip (maintainer, #1058)"}


def check_line(line, net, city, shelters, root=ROOT):
    """A line's own stops, the page's against the city's records: {stops, matched, same, differences: [{stop, s, field,
    page, city, why}], unmatched: [{stop, s, why}], untagged: the stops where the page's rule stands a shelter and the
    build none (OSM tags none; not a difference)} (`city`: data/city.placement.json `stops`; `net`:
    tools/city_placement.py Net). `why`: the reason a difference is expected (WHY's key), None where it has none."""
    rd = lambda n: json.load(open(os.path.join(root, "data", n), encoding="utf-8"))  # noqa: E731
    data = rd(f"line{line}.json")
    R = pl.Route(data["path"])
    by = {}
    for c in city:
        by.setdefault(c["name"], []).append((net.at(*c["point"]), c))

    def xy(s, lat):
        return pl.offset(R, s, lat)

    def city_xy(place, lat, d):
        x, y = net.at(*place)
        hx, hy = net.heading(*place)
        return x - hy * lat * d, y + hx * lat * d

    out = {"stops": 0, "matched": 0, "same": 0, "untagged": 0, "differences": [], "unmatched": []}
    for p in page_stops(data, rd(f"line{line}.network.json")):
        out["stops"] += 1
        tx, ty, hx, hy = R.at(p["target"])
        best = min(((math.hypot(q[0] - tx, q[1] - ty), c) for q, c in by.get(p["name"], ())
                    if (lambda h: h[0] * hx * c["dir"] + h[1] * hy * c["dir"] > 0)(net.heading(*c["point"]))),
                   key=lambda e: e[0], default=None)
        if best is None or best[0] > MATCH:
            out["unmatched"].append({"stop": p["name"], "s": round(p["target"]), "why": "begins" if p["target"] < BEGINS else None})
            continue
        dist, c = best
        out["matched"] += 1
        diffs, untagged = [], False
        if dist > PLACE_TOL:
            diffs.append(("stop point", 0.0, r2(dist)))
        if (p["kerb"] is None) != (c.get("vienna") is None) or (p["kerb"] is not None and abs(p["kerb"] - c["vienna"]) > WIDTH_TOL):
            diffs.append(("kerb", p["kerb"] and r2(p["kerb"]), c.get("vienna")))
        for k in FIELDS:
            a, b = p[k], c.get(k)
            if (a is None) != (b is None) or (a is not None and abs(a - b) > WIDTH_TOL + 0.005):
                diffs.append((k, a and r2(a), b))
        if any(abs(a - b) > WIDTH_TOL for a, b in zip(p["band"], c["band"])):
            diffs.append(("band", [r2(v) for v in p["band"]], c["band"]))
        for k in ("surveyed", "standIn"):
            a, b = p[k], c.get(k, False if k == "standIn" else None)
            if a != b:
                diffs.append((k, a, b))
        a, b = xy(*p["post"]), city_xy(c["post"][0], c["post"][1], c["dir"])
        if math.hypot(a[0] - b[0], a[1] - b[1]) > PLACE_TOL:
            diffs.append(("post", [r2(p["post"][0]), r2(p["post"][1])], r2(math.hypot(a[0] - b[0], a[1] - b[1]))))
        # (the page's shelter gives way to the same surveyed ones)
        x, y, hx, hy = R.at(p["shelter"][0])
        ps = None if near_shelter(shelters, x, y, hx, hy, p["shelter"][1]) else xy(*p["shelter"])
        cs = city_xy(c["shelter"][0], c["shelter"][1], c["dir"]) if c.get("shelter") else None
        if ps and cs is None:
            untagged = True
        elif (ps is None) != (cs is None) or (ps and math.hypot(ps[0] - cs[0], ps[1] - cs[1]) > PLACE_TOL):
            diffs.append(("shelter", ps and [r2(v) for v in ps], cs and [r2(v) for v in cs]))
        if not diffs:
            out["same"] += 1
        out["untagged"] += untagged
        why = "begins" if p["target"] < BEGINS else "point" if dist > PLACE_TOL else None
        out["differences"] += [{"stop": p["name"], "id": c["id"], "s": round(p["target"]), "field": k, "page": a, "city": b,
                                "why": why or ("read" if c.get("surveyed") and p["surveyed"] is False and (k == "surveyed" or not p["several"] and k in ("outer", "shelterOuter", "band", "shelter")) else None) or next((w for w in ("borrowed", "several", "undrawn") if (p[w] if w in p else "strip" in c and not c.get("standIn")) and k in ("outer", "shelterOuter", "band", "lane", "wait", "shelter")), None)}
                               for k, a, b in diffs]
    return out


def main():
    import city_placement as cp
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="the five lines' own stops against the page's rules on their line files")
    ap.add_argument("--placement", default=cp.OUT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    plc = json.load(open(a.placement, encoding="utf-8"))
    for k, v in counts(plc["stops"]).items():
        print(f"{v:5d}  {k}")
    if not a.check:
        return
    net = cp.Net(json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8")))
    res = {}
    print("\nline  stops  matched  same  differences by field")
    for line in cp.LINES:
        r = res[line] = check_line(line, net, plc["stops"], plc.get("shelters") or [])
        by = Counter(d["field"] for d in r["differences"])
        print(f"{line:>4}  {r['stops']:5d}  {r['matched']:7d}  {r['same']:4d}  (the page's rule's shelter and none built: {r['untagged']})  " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
        stops = {}
        for d in r["differences"] + r["unmatched"]:
            stops.setdefault((d["stop"], d.get("id", "no city stop within 30 m"), d["why"]), []).append(d.get("field", "-"))
        for (name, sid, why), fields in stops.items():
            print(f"        {name} {sid}: {', '.join(fields)}: {WHY.get(why, 'NO REASON')}")
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(f"wrote {os.path.relpath(REPORT, ROOT)}")


if __name__ == "__main__":
    main()
