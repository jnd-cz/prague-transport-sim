# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where a tram's front stops: the stop points of the city's tracks, a fact of the world (#715 step 4;
docs/decisions/2026-12-01-world-and-service.md, decision 4), and the point each stop of a timetable uses.

    python -P -E tools/test_stop_points.py        # its tests; tools/city_platforms.py builds with it

**The world's points** (`world`): a stop point is a stop sign beside a track, on the doors' side of the way trams run
there:
- the maintainer's placed signs (data/truth.json `stopSigns`: their points; the stop names they were asked by are
  not read), within TRUTH_SIDE m of a track, a platform's reach; on a track with no way of its own, on either side of
  it (Libuš: one track, a platform on either side, #967);
- the survey's signs (raw/dtmpoints/city.signs.json, tools/city_signs.py), within SIDE m of a track. Signs whose
  track points lie within SAME m are one point: a placed sign is the newer word on the survey's pole, and the survey's
  two layers hold most signs twice;
- for a platform with neither along it (from BACK m before its rear end to AHEAD m past its front): OSM's stop
  position on its track there, else the rule: END m inside its front end (as the page stood the other direction's sign,
  src/platforms.js).
Each point: {on: the point of the track where the front stops, edge: the track's edge (this build's number), src:
"truth" | "dtm" | "osm" | "rule"}, and where a source gives the pole beside the track, at: its place and off: its
metres from the track's centre (negative: right of travel); a sign placed at a pin on the track has no pole of its
own and takes the survey's beside it. And for a platform served in both directions (a
place of data/truth.json `platformsBothWays`, tools/city_platforms.py) a second point for the other direction at its
rear end (`back`: 1; the maintainer, #965, 2026-12-01).
A platform lists the points along it (`points`), a terminus's arrival and departure signs both, a sign's pole only on
its doors' side.

**A stop's point** (`bind`): a sign the maintainer placed for the stop in the city's review (`id`) is its point (#967).
Else of its platform's points (the placed ones first) the nearest along the track to its
reference: OSM's stop position of the stop's name on that track within NAMED m of the timetable's point, else, or
where no point stands within ASK m of that, the timetable's point. Without a platform, of the signs on its own track
within ALONG m. `far` records the metres when the survey's sign lies over ASK m from the reference: asked in review,
as are stops with no sign (the maintainer, #962, 2026-12-01: the survey's sign is
taken without asking up to 5 m).
"""
import math

import shapely

import platform_match as pm

SIDE = 6.0                    # m from a track: the survey's sign (tools/build_line.py)
# m: the maintainer's placed sign stands on its platform, and a platform lies within pm.SIDE of its track (a line's
# build takes 8 m, tools/build_line.py, which left out Výtoň C's at 8.15 m, #967)
TRUTH_SIDE = pm.SIDE
SAME = 2.0                    # m: a survey sign this near a placed one is the same sign (tools/stop_signs_review.py MATCH)
BACK = 5.0                    # m before a platform's rear end that its sign may stand
END = 0.5                     # m inside a platform's front end: the rule's point
ON_TRACK, NAMED = 1.5, 100.0  # m: OSM's stop position on the track, and along it from the timetable's point
ALONG = 40.0                  # m along the track from a stop's reference to its point (tools/build_line.py)
ASK = 5.0                     # m: a point farther from its reference is asked in review
PLATFORM = 120.0              # m along the track from a stop's reference: its platform's points (a platform's length and AHEAD)
OWN = 0.5                     # m off a path's centre line: a point of the same track


def lateral(rt, s, x, y):
    """Metres left of travel (negative: right) of a point beside the path at s."""
    qx, qy, hx, hy = rt.at(s)
    return hx * (y - qy) - hy * (x - qx)


def on_track(T, x, y, reach, either=False):
    """(edge, s on its path, d, whether the place is a pole beside the track) of the track a sign at (x, y) belongs
    to, within `reach`; None with none. A point within ON_TRACK of a track's centre line is that track's stop point
    itself (OSM's stop position, a sign confirmed at such a pin: no pole there); else the track whose doors' side it
    stands on, the nearest by the edge itself. `either` (the maintainer's placed signs): where no track has it on its
    doors' side, also a track with no way of its own (T.run 0), the sign on its left: one track run both ways with a
    platform on either side serves each from its own (Libuš C, #965, #967; `along` gives a platform the poles on its
    side)."""
    centre = right = left = None
    for e in T.near([(x, y)], reach):
        rt, _ = T.path(e)
        s, d = rt.nearest(x, y)
        if s is None or d > reach:
            continue
        own = T.lines[e].distance(shapely.Point(x, y))
        if d <= ON_TRACK:
            if centre is None or (own, e) < centre[:2]:
                centre = (own, e, s, d, False)
        elif lateral(rt, s, x, y) < 0:
            if right is None or (own, e) < right[:2]:
                right = (own, e, s, d, True)
        elif either and not T.run[e] and (left is None or (own, e) < left[:2]):
            left = (own, e, s, d, True)
    hit = centre or right or left
    return hit and hit[1:]


def signs(T, truth, dtm):
    """The world's stop points from the signs: the placed ones, then the survey's. Two signs whose track points lie
    within SAME are one point, the first's: a placed sign is the newer word on the survey's pole, and the survey's two
    layers hold most signs twice, a metre or two apart. A placed sign at a pin on the track takes the survey's pole
    beside it as its place (`at`)."""
    out = []
    for src, reach, places in (("truth", TRUTH_SIDE, truth), ("dtm", SIDE, dtm)):
        for x, y in places:
            hit = on_track(T, x, y, reach, either=src == "truth")
            if not hit:
                continue
            e, s, d, pole = hit
            qx, qy, _, _ = T.path(e)[0].at(s)
            same = next((p for p in out if math.hypot(p["on"][0] - qx, p["on"][1] - qy) <= SAME), None)
            if same is None:
                out.append({"on": [round(float(qx), 2), round(float(qy), 2)], "edge": e, "src": src,
                            **({"at": [round(x, 2), round(y, 2)], "off": round(-d, 2)} if pole else {})})
            elif pole and "at" not in same:
                same["at"], same["off"] = [round(x, 2), round(y, 2)], round(-d, 2)
    return out


def along(rt, pts, own=OWN):
    """[(s, index)] of the points whose track point lies on the path `rt` (within `own` of its centre line), a sign's
    pole only on the path's doors' side: on one track run both ways the two directions' platforms and signs stand on
    either side of it (Libuš: D's sign at its platform's front is the rear end of C's, across the track, #967)."""
    out = []
    for k, p in enumerate(pts):
        s, d = rt.nearest(*p["on"])
        if s is not None and d <= own and not (p.get("at") and lateral(rt, s, *p["at"]) > 0):
            out.append((s, k))
    return out


def world(T, platforms, beside, truth, dtm, nodes, both=()):
    """(the points, each platform's `points`): the signs (`signs`), and for a platform with none along it OSM's stop
    position (`nodes`: [(x, y)]) or the rule's point. `both`: the platforms (indices) on track run both ways, which
    get the other direction's point at their rear end."""
    pts = signs(T, truth, dtm)
    tree = shapely.STRtree(shapely.points([p["on"] for p in pts])) if pts else None
    ntree = shapely.STRtree(shapely.points(nodes)) if nodes else None
    both = set(both)
    for j, pl in enumerate(platforms):
        on = pm.nearest_path([q[:2] for q in pl["p"]], beside)
        if not on:
            continue
        rt, (_, s0, s1, _) = on
        lo, hi = s0 - BACK, s1 + pm.AHEAD
        box = shapely.box(*shapely.total_bounds(shapely.points([q[:2] for q in pl["p"]]))).buffer(pm.AHEAD + BACK + SIDE)
        near = sorted(int(k) for k in tree.query(box, predicate="intersects")) if tree is not None else []
        mine = [near[k] for s, k in along(rt, [pts[i] for i in near]) if lo <= s <= hi]
        if not mine:
            cand = []
            for k in (ntree.query(box, predicate="intersects") if ntree is not None else ()):
                s, d = rt.nearest(*nodes[int(k)])
                if s is not None and d < ON_TRACK and lo <= s <= hi:
                    cand.append((abs(s - s1), s))
            s, src = (min(cand)[1], "osm") if cand else (max(s0, s1 - END), "rule")
            qx, qy, _, _ = rt.at(s)
            pts.append({"on": [round(float(qx), 2), round(float(qy), 2)], "edge": pl["edge"], "src": src})
            mine = [len(pts) - 1]
        if j in both:
            qx, qy, _, _ = rt.at(min(s1, s0 + END))
            pts.append({"on": [round(float(qx), 2), round(float(qy), 2)], "edge": pl["edge"], "src": "rule", "back": 1})
            mine.append(len(pts) - 1)
        pl["points"] = mine
    return pts


def nearest_in(rt, x, y, lo, hi, step=1.0):
    """(s, d) of the point of the path between lo and hi nearest (x, y), to `step`: a loop's path passes a place twice,
    and a stop is measured on the pass its platform lies beside."""
    lo, hi = max(0.0, lo), min(rt.length, hi)
    best = (None, math.inf)
    k = 0
    while lo + k * step <= hi:
        s = lo + k * step
        qx, qy, _, _ = rt.at(s)
        d = math.hypot(qx - x, qy - y)
        if d < best[1]:
            best = (s, d)
        k += 1
    return best


def placed_point(pts, xy, near=SAME + ON_TRACK):
    """The index of the point the maintainer's sign at `xy` made (its pole there, or its track point within ON_TRACK
    of it; or the placed sign it was one with, within SAME), or None."""
    best = min(((min(math.dist(p.get("at") or p["on"], xy), math.dist(p["on"], xy)), k)
                for k, p in enumerate(pts) if p["src"] == "truth"), default=None)
    return best[1] if best and best[0] <= near else None


def bind(T, platforms, bound, pts, beside, named, placed_for=None):
    """Each stop's point, in place: `point` (the index, or None), `ref` ("osm" | "gtfs", or "placed"), `far` (metres,
    when over ASK). `bound`: tools/city_platforms.py's stops with their platforms; `named`: {stop name: [OSM stop
    position (x, y)]}; `placed_for`: {stop ID: (x, y)} of the signs the maintainer placed for a stop (data/truth.json
    stopSigns `id`, the city's review, #967).
    A sign placed for the stop is its point, within PLATFORM of it: the maintainer's word where the platform's window
    ends short (Lazarská A's 9.8 m behind the piece of its platform OSM drew) or lies on another track (Olšanské
    hřbitovy D's, on its own track across the platform's). Else a stop with a platform takes the nearest of the
    platform's points within PLATFORM (`far` says how far); one without takes a sign of its own track within ALONG of its
    reference."""
    free = shapely.STRtree(shapely.points([p["on"] for p in pts])) if pts else None
    several = {}
    for st in bound:
        if st["platform"] is not None:
            several[st["platform"]] = several.get(st["platform"], 0) + 1
    for st in bound:
        mine = (placed_for or {}).get(st["id"])
        k = placed_point(pts, mine) if mine else None
        if k is not None and math.dist(pts[k]["on"], st["q"]) <= PLATFORM:
            st["point"], st["ref"] = k, "placed"
            continue
        pl = platforms[st["platform"]] if st["platform"] is not None else None
        on = pm.nearest_path([q[:2] for q in pl["p"]], beside) if pl is not None else None
        if on:
            rt, (_, s0, s1, _) = on
            cand = [k for k in pl.get("points", ()) if not pts[k].get("back")]
            lo, hi = s0 - BACK - ALONG, s1 + pm.AHEAD + ALONG
            reach = PLATFORM
        else:
            near = T.near([st["q"]], 10.0)
            if not near:
                st["point"] = None
                continue
            rt = T.path(min(near, key=lambda e: T.lines[e].distance(shapely.Point(st["q"]))))[0]
            gs0, _ = rt.nearest(*st["q"])
            if gs0 is None:
                st["point"] = None
                continue
            lo, hi = gs0 - NAMED, gs0 + NAMED
            cand = [int(k) for k in free.query(shapely.Point(st["q"]), predicate="dwithin", distance=ALONG + NAMED)] if free is not None else []
            cand = [k for k in cand if pts[k]["src"] in ("truth", "dtm")]
            reach = ALONG
        gs, _ = nearest_in(rt, *st["q"], lo, hi)
        if gs is None:
            st["point"] = None
            continue
        # a platform's placed signs are the maintainer's word on where its stop's front stands: they come before the
        # survey's there (Hercovka's placed sign is 85 m from the timetable's point, which the maintainer found wrong),
        # unless the platform holds several stops, each with a sign of its own
        placed = [k for k in cand if pts[k]["src"] == "truth"]
        if on and placed and several.get(st["platform"], 0) < 2:
            cand = placed
        at = [(s, k) for k in cand for s, d in [nearest_in(rt, *pts[k]["on"], lo, hi)] if s is not None and d <= OWN + 0.5]
        # the references, as a line's build takes them: OSM's stop position of the stop's name on this track (the one
        # nearest the timetable's point), then the timetable's point. The point nearest OSM's, unless that is over ASK
        # away and one stands within ASK of the timetable's (OSM draws a terminus's position mid-platform, 19 m behind
        # Královka G's sign, where the timetable's point stands at it)
        osm = min(((abs(s - gs), s) for x, y in named.get(st["name"], ()) for s, d in [nearest_in(rt, x, y, lo, hi)]
                   if s is not None and d < ON_TRACK and abs(s - gs) < NAMED), default=None)
        best = None
        for which, r in ((("osm", osm[1]),) if osm else ()) + (("gtfs", gs),):
            m = min(((abs(s - r), which, k) for s, k in at if abs(s - r) < reach), default=None)
            if m and (best is None or (best[0] > ASK and m[0] <= ASK)):
                best = m
        if best is None and on:
            # (its platform's points all stand on another pass of a loop's track, the island's other face: Nádraží
            # Braník D; then a sign of its own track near it, as a stop without a platform)
            near = [int(k) for k in free.query(shapely.Point(st["q"]), predicate="dwithin", distance=ALONG + NAMED)] if free is not None else []
            at = [(s, k) for k in near if pts[k]["src"] in ("truth", "dtm")
                  for s, d in [nearest_in(rt, *pts[k]["on"], lo, hi)] if s is not None and d <= OWN + 0.5]
            for which, r in ((("osm", osm[1]),) if osm else ()) + (("gtfs", gs),):
                m = min(((abs(s - r), which, k) for s, k in at if abs(s - r) < ALONG), default=None)
                if m and (best is None or (best[0] > ASK and m[0] <= ASK)):
                    best = m
        st["point"] = best[2] if best else None
        st["ref"] = best[1] if best else ("osm" if osm else "gtfs")
        if best and best[0] > ASK and pts[best[2]]["src"] != "truth":
            st["far"] = round(best[0], 1)
    return bound


def summary(pts, bound):
    """The counts the tools print."""
    by = {}
    for p in pts:
        by[p["src"]] = by.get(p["src"], 0) + 1
    used = [pts[s["point"]]["src"] for s in bound if s.get("point") is not None]
    return {"points": by, "back": sum(1 for p in pts if p.get("back")),
            "stops": {k: used.count(k) for k in ("truth", "dtm", "osm", "rule")},
            "none": sum(1 for s in bound if s.get("point") is None), "far": sum(1 for s in bound if "far" in s),
            "ask": sum(1 for s in bound if "far" in s or s.get("point") is None or pts[s["point"]]["src"] in ("osm", "rule"))}


def line_check(line, bound, pts):
    """A built line's stop signs against the city's points: [(stop, the line's source, the city's, metres apart)] for
    the line's stops (data/lineN.json: `sign` along its `path`), each against the city's stop of that name nearest it."""
    from placement import Route
    rt = Route(line["path"])
    rows = []
    for st in line.get("stops") or []:
        if st.get("sign") is None:
            mine = None
        else:
            x, y, _, _ = rt.at(st["sign"])
            mine = (x, y)
        gx, gy, _, _ = rt.at(st["s"])
        same = [s for s in bound if s["name"] == st["name"]]
        if not same:
            rows.append((st["name"], st.get("signSrc"), None, None))
            continue
        c = min(same, key=lambda s: math.hypot(s["q"][0] - gx, s["q"][1] - gy))
        p = pts[c["point"]] if c.get("point") is not None else None
        d = math.hypot(p["on"][0] - mine[0], p["on"][1] - mine[1]) if p and mine else None
        rows.append((st["name"], st.get("signSrc"), p and p["src"], d))
    return rows
