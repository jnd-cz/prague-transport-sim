# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's ground-level areas against the lidar (#446): which of the two is wrong where they part.

Read by tools/dtm.py and tools/bench/survey_ground.py.

An area of level 0 lies where lidar saw it unless something covers it (a survey area of level 1 or more, an OSM building,
bridge, tunnel or covered way). Its offset is the median of its outline vertices' heights against IPR's 1 m ground read
INNER m inside the outline (an outline along a retaining wall has the wall's top and foot by turns; inside lies the
area's own ground), its spread the 80th percentile of their distance from that median. An open area whose whole outline
sits OFFSET or more off IPR, steadily, is either the survey's error or a change since IPR's lidar (2023). Two
independent references decide, in this order:
- the tracks surveyed by DI and DTMP, where they run through the area: whichever of IPR and the survey agrees with
  their top of rail;
- DMR 5G (ČÚZK's lidar of 2009-2013): where it agrees with IPR, the ground has stayed the same for a decade and the
  survey alone differs.
Neither deciding, the area is held for the maintainer's review (reports/review/survey-ground.json); their answers are facts in
data/truth.json `surveyGround` keyed by place. An area judged wrong moves by its offset, and so do the same heights at
the same places in the other ground-level areas (they took them from the same survey line).
"""
import itertools
import math

import numpy as np
import shapely
from shapely.ops import unary_union

from survey_ground_answers import ANSWERS, KIND  # (the review cards' answers, and the verdicts they record)

# Calibrated on the five lines' level-0 areas against DI's and DTMP's top of rail at 2 m stations under open sky
# (tools/bench/survey_ground.py, 2026-11-10): IPR - rail p5/p50/p95 -0.23/-0.04/+0.21 m at worst per line, within
# 0.3 m at 97.8-100 % of the 84,387 stations; the survey within 0.3 m at 86.2-93.5 %. Where the survey was more than
# 0.5 m off the rail (2,849 stations), IPR was within 0.3 m of it at 2,738 (96 %).
OFFSET = 0.5  # m: an area this far from IPR (over twice IPR's own p95 at the rails, three kerbs)
STEADY = 0.3  # m: the spread under which the whole area moved, not a slope, a wall or a few bad points
AGREE = 0.3  # m: a reference agrees with IPR or with the survey
RAIL_MIN = 5  # rail stations in an area for the rails to decide
COVERED = 1 / 3  # share of an area's inner points under a cover that makes it covered
INNER = 1.0  # m: how far inside the outline IPR is read
# A bare-earth model leaves out what its filter takes for objects, and a 1 m raster can't hold a small one: a planter,
# a raised bed, a light well or a short flight of steps (line 37, 2026-11-10: 94 of the 158 areas DMR 5G would have
# moved were under 10 m², 137 under 50 m²). Only an area wide and large enough for lidar to see it as open ground moves.
MIN_M2 = 100.0
MIN_INNER = 2 / 3  # share of its vertices with a point INNER m inside it
# (water: lidar reads its surface, not ground; stairs: a 1 m raster reads another step 1 m in, and they have their
# own rule, #447)
NOT_GROUND = {"wall", "roof", "deck", "tunnel", "underpass", "water", "stairs"}
RAIL_STEP = 2.0  # m between rail stations
# Areas neither the rails nor DMR 5G decide: the maintainer's rule (data/truth.json surveyGround.heldRule), a courtyard to the
# lidar, greenery outside to the survey. A courtyard: OSM buildings within COURT_REACH in COURT_SHARE of COURT_RAYS
# directions from the area's point. On the maintainer's 19 answered cards of 2026-11-10: the courtyards 7 of 9 answered
# lidar; outside, greenery 4 of 7 survey, paved 3 of 3 lidar (14 of 19; "outside to the survey" alone matches 11).
COURT_RAYS, COURT_REACH, COURT_SHARE = 16, 60.0, 0.75
FLOOR = 170.0  # m: no ground under it (tools/sources.py TERRAIN_FLOOR; DI writes 0 for a missing height)
# A single outline point the survey has wrong (stray_points): on the five lines' smooth level-0 areas off the lidar,
# 291 / 377 / 282 / 141 / 166 points (lines 9, 17, 22, 23, 37; 0.1-0.2 % of their 103-214 thousand) stand STRAY_OFF or
# more off IPR between two ring neighbours within STRAY_NEAR of it. Most are the other level of a step IPR has too (a
# wall's top or foot, an underpass's cut: IPR spans 2-7 m within STRAY_ROUND of them); where IPR spans under half the
# point's own distance off it there is no step to stand on: 58 / 87 / 37 points on lines 17, 22, 37 (measured
# 2026-11-21, #548).
STRAY_OFF = 0.5  # m off IPR (OFFSET: over twice IPR's own p95 at the rails)
STRAY_NEAR = 0.2  # m: its two ring neighbours lie on IPR within this
STRAY_ROUND = 2.0  # m round the point IPR is read (at the point and on rings 1 and 2 m round it)
STRAY_STEP = 0.5  # of the point's distance off IPR: IPR spanning this share or more round it has a step there


def inner_points(xy):
    """A point INNER m inside the polygon from each vertex, along the bisector of its two edges, and whether it is
    inside (a narrow piece keeps the vertex itself). xy: (n, 2), the ring without its closing point."""
    xy = np.asarray(xy, float)
    # Keep buffer(0)'s ring order as well as its repair of invalid outlines. judge() uses the returned polygon.
    poly = shapely.buffer(shapely.polygons(xy), 0)
    a = xy - np.roll(xy, 1, axis=0)
    b = np.roll(xy, -1, axis=0) - xy
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-9)
    nrm = np.column_stack([-(a[:, 1] + b[:, 1]), a[:, 0] + b[:, 0]])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    out, inside = xy.copy(), np.zeros(len(xy), bool)
    for sgn in (1, -1):
        if inside.all():
            break
        q = xy + sgn * INNER * nrm
        ok = ~inside & shapely.contains_xy(poly, q[:, 0], q[:, 1])
        out[ok], inside[ok] = q[ok], True
    return out, inside, poly


def _building_batch(ways, frame, buildings):
    """Project closed buildings together, retaining their position among the linear covers."""
    rings = {}
    for i, w in enumerate(ways):
        if "building" not in w["tags"] or (buildings is not None and w.get("id") in buildings):
            continue
        g = w["geometry"]
        if len(g) >= 4 and g[0]["lat"] == g[-1]["lat"] and g[0]["lon"] == g[-1]["lon"]:
            rings[i] = g
    if len(rings) < 8:  # small batches cost more to assemble than to project one at a time
        return {}
    lat = [q["lat"] for g in rings.values() for q in g]
    lon = [q["lon"] for g in rings.values() for q in g]
    xy = np.column_stack(frame.xy(lat, lon))
    indices = np.repeat(np.arange(len(rings)), [len(g) for g in rings.values()])
    polys = shapely.polygons(shapely.linearrings(xy, indices=indices))
    return dict(zip(rings, shapely.buffer(polys, 0), strict=True))


def osm_covers(ways, frame, buildings=None):
    """OSM buildings, bridges, tunnels and covered ways (osm_local.ways results) as polygons in the city frame."""
    return [p for batch in itertools.batched(ways, 4096) for p in _covers(batch, frame, buildings)]


def _covers(ways, frame, buildings):
    projected = _building_batch(ways, frame, buildings)
    for i, w in enumerate(ways):
        g, t = w["geometry"], w["tags"]
        if len(g) < 2:
            continue
        # A building in the wider search is often the same cover just projected in the narrower one.
        key = w.get("id") if buildings is not None and "building" in t else None
        if key is not None and key in buildings:
            yield buildings[key]
            continue
        if i in projected:
            if key is not None:
                buildings[key] = projected[i]
            yield projected[i]
            continue
        xy = np.column_stack(frame.xy([q["lat"] for q in g], [q["lon"] for q in g]))
        if ("building" in t or t.get("man_made") == "bridge" or is_changing(t)) and len(xy) >= 4 and (xy[0] == xy[-1]).all():
            poly = shapely.buffer(shapely.polygons(xy), 0)
            if key is not None:
                buildings[key] = poly
            yield poly
        elif "highway" in t or "railway" in t or "waterway" in t:
            half = 4.0
            if t.get("bridge", "no") != "no":
                try:
                    half = float(str(t.get("width", "")).split()[0]) / 2
                except (ValueError, IndexError):
                    pass
            yield shapely.LineString(xy).buffer(half)


def is_changing(t):
    """OSM's construction sites (the extract is newer than either lidar): their ground may have moved since."""
    return any(t.get(k) == "construction" for k in ("landuse", "building", "highway", "railway"))


def is_cover(t):
    """The OSM tags osm_covers takes (for osm_local.ways)."""
    return ("building" in t or t.get("man_made") == "bridge"
            or (("highway" in t or "railway" in t or "waterway" in t)
                and any(t.get(k, "no") != "no" for k in ("bridge", "tunnel", "covered"))))


class Covers:
    """The union of polygons, asked at points and along lines without building it. A union of a line's OSM covers and
    buildings took 18-22 s (65 000-68 000 polygons, line 17) and dtm.py built three, while the questions are local
    (#517): a point lies inside the union where it lies inside one of them, or where those it lies on the edge of meet
    around it (their own union, a few polygons, says); a line meets the union where it meets one of them."""

    def __init__(self, polys):
        self.polys = [p for p in polys if not p.is_empty]
        self.is_empty = not self.polys
        self.tree, self._arr, self._local = shapely.STRtree(self.polys), np.asarray(self.polys, object), {}

    def contains_xy(self, x, y):
        pts = shapely.points(np.asarray(x, float), np.asarray(y, float))
        out = np.zeros(pts.shape, bool)
        if self.is_empty or not pts.size:
            return out
        flat = pts.reshape(-1)
        i, j = self.tree.query(flat, predicate="intersects")
        inside = shapely.contains_xy(self._arr[j], shapely.get_x(flat[i]), shapely.get_y(flat[i]))
        hit = np.zeros(flat.shape, bool)
        hit[i[inside]] = True
        edge = {}
        for a, b in zip(i[~inside].tolist(), j[~inside].tolist()):
            if not hit[a]:
                edge.setdefault(a, []).append(b)
        for a, bs in edge.items():  # (on the edges of several: inside their union where they meet around it)
            if len(bs) > 1:
                key = tuple(sorted(bs))
                if key not in self._local:
                    self._local[key] = unary_union([self.polys[b] for b in key])
                hit[a] = bool(shapely.contains_xy(self._local[key], shapely.get_x(flat[a]), shapely.get_y(flat[a])))
        out.reshape(-1)[:] = hit
        return out

    def intersects(self, geom):
        return bool(len(self.tree.query(geom, predicate="intersects")))


def covered(cover, x, y):
    """shapely.contains_xy for a geometry or a Covers."""
    return cover.contains_xy(x, y) if isinstance(cover, Covers) else shapely.contains_xy(cover, x, y)


def cover_union(areas, osm_polys=()):
    """What lidar can't see through: the survey's areas of level 1 or more and the OSM covers (a Covers)."""
    polys = [shapely.Polygon(np.asarray(a["r"])[:, :2]).buffer(0) for a in areas if a["l"] >= 1 and len(a["r"]) >= 3]
    return Covers(polys + [p for p in osm_polys if not p.is_empty])


def rail_points(paths):
    """Stations every RAIL_STEP m along surveyed tracks with heights: x, y, top of rail (arrays). paths: records with
    `coords` [(x, y, z)] in the city frame (tools/dtmp_tracks.py di_data / archive_data); a stretch between two
    vertices with heights only."""
    xs, ys, zs = [], [], []
    for p in paths:
        c = [q for q in p["coords"] if len(q) > 2 and q[2] is not None]
        for (x0, y0, z0), (x1, y1, z1) in zip(c, c[1:]):
            if z0 < FLOOR or z1 < FLOOR:
                continue
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / RAIL_STEP))
            u = np.arange(n) / n
            xs.append(x0 + (x1 - x0) * u)
            ys.append(y0 + (y1 - y0) * u)
            zs.append(z0 + (z1 - z0) * u)
    if not xs:
        return np.zeros(0), np.zeros(0), np.zeros(0)
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(zs)


def stray_points(xy, zs, ground):
    """Indexes of a smooth surface's outline points (xy, heights zs, None for none; a closed ring without its closing
    point) that the survey has wrong: STRAY_OFF or more off the lidar's ground (`ground(x, y)`: arrays, NaN outside)
    while both ring neighbours lie within STRAY_NEAR of it and the ground round the point has no step for it to be the
    other side of (it spans under STRAY_STEP of the point's distance off it within STRAY_ROUND). The median between
    Bělohorská's tracks (lines 22 and 23 (-3101.3, 152.5) and (-3101.2, 149.8), shared with the tram's and the road's
    areas) has two points at 297.91 m, the height of its end 38 m down the street, where the street stands at
    300.15 and 299.76 m: the strip between its neighbours 10 and 38 m off lay up to 1.27 m under the street, a pit
    beside the bed (#548). dtm.despike's median of six neighbours does not see it: the outline falls there anyway,
    and its points lie far apart."""
    n = len(zs)
    if n < 4:
        return []
    x, y = np.array([p[0] for p in xy], float), np.array([p[1] for p in xy], float)
    z = np.array([np.nan if v is None else v for v in zs], float)
    with np.errstate(invalid="ignore"):
        d = z - np.asarray(ground(x, y), float)
        cand = np.flatnonzero((np.abs(d) >= STRAY_OFF) & (np.abs(np.roll(d, 1)) <= STRAY_NEAR) & (np.abs(np.roll(d, -1)) <= STRAY_NEAR))
    if not len(cand):
        return []
    ang = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    rr = np.concatenate([[0.0], np.full(16, STRAY_ROUND / 2), np.full(16, STRAY_ROUND)])
    aa = np.concatenate([[0.0], ang, ang])
    out = []
    for k in cand.tolist():
        g = np.asarray(ground(x[k] + rr * np.cos(aa), y[k] + rr * np.sin(aa)), float)
        if np.isfinite(g).sum() >= len(g) // 2 and np.nanmax(g) - np.nanmin(g) < STRAY_STEP * abs(d[k]):
            out.append(k)
    return out


def surface_at(r, x, y):
    """The area's surface at a point from its three nearest outline vertices with heights, weighted by 1 / distance."""
    d = np.hypot(r[:, 0] - x, r[:, 1] - y)
    d = np.where(np.isfinite(r[:, 2]), d, np.inf)
    o = np.argsort(d, kind="stable")[:3]   # (of corners as far off, the first: numpy's own order of ties is the processor's, #1618)
    o = o[np.isfinite(d[o])]
    if not len(o):
        return math.nan
    w = 1 / np.maximum(d[o], 0.1)
    return float((r[o, 2] * w).sum() / w.sum())


def enclosed(x, y, buildings):
    """The share of COURT_RAYS directions from a point in which a building (a geometry, or None) lies within COURT_REACH."""
    if buildings is None or buildings.is_empty:
        return 0.0
    a = np.arange(COURT_RAYS) * 2 * np.pi / COURT_RAYS
    rays = [shapely.LineString([(x, y), (x + COURT_REACH * np.cos(t), y + COURT_REACH * np.sin(t))]) for t in a]
    return float(np.mean([buildings.intersects(ray) for ray in rays]))


def held_verdict(v, rule, buildings):
    """The maintainer's rule for an area nothing else decides: the verdict, or None without the rule."""
    if not rule:
        return None
    v["enclosed"] = round(enclosed(v["x"], v["y"], buildings), 2)
    if v["enclosed"] >= COURT_SHARE:
        return rule["courtyard"]
    return rule["outsideGreen"] if v["c"] == "green" else rule["outside"]


def facts_to_areas(areas, facts, frame, hits=None):
    """{area index: verdict} for the maintainer's answers: the ground-level area that holds the answer's point (its holes
    left out: a courtyard's lawn is a hole in the sidewalk around it), of the card's class, the nearest the card's size.
    `hits`, a dict: filled with {the fact's index: its area index} (#670)."""
    if not facts:
        return {}
    ground = [(i, a) for i, a in enumerate(areas) if a["l"] == 0 and a["c"] not in NOT_GROUND and len(a["r"]) >= 3]
    polys = [with_holes(a) for _, a in ground]
    trees = [shapely.STRtree(polys)]
    out = {}
    for k, f in enumerate(facts):
        x, y = frame.xy(f["lat"], f["lon"])
        p = shapely.Point(float(np.ravel(x)[0]), float(np.ravel(y)[0]))
        # (then the outlines alone: cards before 2026-11-10's last build took their point from the outline, and one,
        # an island in the water on line 9, fell into a hole of its own area)
        for layer in (0, 1):
            if layer == len(trees):
                trees.append(shapely.STRtree([with_holes({"r": a["r"]}) if a.get("h") else poly
                                             for (_, a), poly in zip(ground, polys)]))
            hit = [j for j in trees[layer].query(p, predicate="intersects") if f.get("c") in (None, ground[j][1]["c"])]
            if hit:
                j = min(hit, key=lambda j: abs(polys[j].area - f.get("m2", 0)))
                out[ground[j][0]] = f["verdict"]
                if hits is not None:
                    hits[k] = ground[j][0]
                break
    return out


def with_holes(a):
    """An area's polygon with its holes."""
    outer = np.asarray(a["r"], float)[:, :2]
    holes = [np.asarray(h, float)[:, :2] for h in a.get("h", []) if len(h) >= 3]
    return shapely.buffer(shapely.Polygon(outer, holes) if holes else shapely.polygons(outer), 0)


def judge(areas, ground, older, cover, rails, frame, facts=(), changing=None, rule=None, buildings=None, states=None):
    """A verdict per ground-level area (the index into areas): "fits" (within OFFSET of IPR), "small" (too small or
    narrow for the lidar), "covered", "uneven" (no steady offset), "lidar" (the survey is wrong: move it), "survey" (IPR
    is out of date there), "changing" (a construction site), "review" (held).
    ground / older: IPR and DMR 5G at S-JTSK arrays (NaN where none); cover: cover_union; rails: rail_points; frame:
    tools/geo.Frame (areas in its city frame); facts: data/truth.json surveyGround.places ({lat, lon, verdict});
    changing: the union of OSM's construction sites; rule: data/truth.json surveyGround.heldRule, with buildings (the
    union of OSM's building footprints) for what neither the rails nor DMR 5G decide, else such an area is held.
    states, a dict: filled with each fact's state by its index (#670): matches where a source decides as the maintainer
    did without the answer (the area fits IPR now, or the rails or DMR 5G give the same verdict), holds where none does,
    the maintainer's held rule included (a rule is no source catching up), with the verdict and what gives it: (state,
    verdict, by: fits, rails, dmr5g, rule or None); a fact whose point lies in none of these areas is left out (its area
    is on another line, or gone)."""
    out = {}
    rx, ry, rz = rails
    rtree = shapely.STRtree(shapely.points(rx, ry)) if len(rx) else None
    hits = {}
    fact_of = facts_to_areas(areas, facts, frame, hits)
    decided = {}  # area index: (state, what the sources decide, by which) for the areas the maintainer answered

    def by_sources(v, r, pin, inside, poly, E, N, g):
        """The verdict the sources and the rules give an area off IPR, and by which (None: by its size or cover)."""
        if poly.area < MIN_M2 or inside.mean() < MIN_INNER:
            return "small", None
        if not cover.is_empty and covered(cover, pin[:, 0], pin[:, 1]).mean() > COVERED:
            return "covered", None
        if v["spread"] >= STEADY:
            return "uneven", None
        # the rails through it, under open sky
        if rtree is not None:
            k = rtree.query(poly, predicate="contains")
            if len(k) and not cover.is_empty:
                k = k[~covered(cover, rx[k], ry[k])]
            if len(k) >= RAIL_MIN:
                sv = np.array([surface_at(r, rx[j], ry[j]) for j in k]) - rz[k]
                gE, gN = frame.to_jtsk(rx[k], ry[k])
                iv = np.asarray(ground(gE, gN), float) - rz[k]
                s_off, i_off = float(np.nanmedian(sv)), float(np.nanmedian(iv))
                v["rails"] = {"n": int(len(k)), "survey": round(s_off, 2), "ipr": round(i_off, 2)}
                if abs(i_off) <= AGREE < abs(s_off):
                    return "lidar", "rails"
                if abs(s_off) <= AGREE < abs(i_off):
                    return "survey", "rails"
        if changing is not None and not changing.is_empty and covered(changing, pin[:, 0], pin[:, 1]).mean() > COVERED:
            return "changing", None
        o = np.asarray(older(E, N), float) - g
        o = o[np.isfinite(o)]
        if len(o) >= 3:
            v["older"] = round(float(np.median(o)), 2)
            if abs(v["older"]) <= AGREE:
                return "lidar", "dmr5g"
        held = held_verdict(v, rule, buildings)
        return (held, "rule") if held else ("review", None)

    for i, a in enumerate(areas):
        if a["l"] != 0 or a["c"] in NOT_GROUND or len(a["r"]) < 3:
            continue
        r = np.array([[q[0], q[1], math.nan if q[2] is None else q[2]] for q in a["r"]], float)
        pin, inside, poly = inner_points(r[:, :2])
        E, N = frame.to_jtsk(pin[:, 0], pin[:, 1])
        g = np.asarray(ground(E, N), float)
        d = r[:, 2] - g
        ok = np.isfinite(d)
        c = with_holes(a).representative_point() if a.get("h") else poly.representative_point()
        v = {"c": a["c"], "m2": round(poly.area, 1), "x": round(c.x, 1), "y": round(c.y, 1)}
        out[i] = v
        if ok.sum() < 3:
            v["verdict"] = "fits"  # (nothing to compare: outside IPR)
            if i in fact_of:  # (the maintainer's verdict decides nothing here)
                decided[i] = ("matches", "fits", "fits")
            continue
        off = float(np.median(d[ok]))
        v["offset"], v["spread"] = round(off, 2), round(float(np.percentile(np.abs(d[ok] - off), 80)), 2)
        if abs(off) < OFFSET:
            v["verdict"] = "fits"
            if i in fact_of:  # the survey fits IPR now: the maintainer's verdict decides nothing
                decided[i] = ("matches", "fits", "fits")
            continue
        kept = dict(v)
        verdict, by = by_sources(v, r, pin, inside, poly, E, N, g)
        if i in fact_of:
            # the maintainer's verdict holds; the sources' without it says whether it is still needed (#670)
            decided[i] = ("matches" if verdict == fact_of[i] and by in ("rails", "dmr5g") else "holds", verdict, by)
            v.clear()
            v.update(kept)
            v["verdict"], v["by"] = fact_of[i], "fact"
            continue
        v["verdict"] = verdict
        if by is not None:
            v["by"] = by
    if states is not None:
        states.update({k: decided[i] for k, i in hits.items() if i in decided})
    # the places of the areas a report names, in one call (lat/lon needs the projection grid: not for every area)
    named = [v for v in out.values() if v["verdict"] != "fits"]
    if named:
        try:
            lat, lon = frame.ll(np.array([v["x"] for v in named]), np.array([v["y"] for v in named]))
        except SystemExit as e:  # (tools/geo.py without its projection grid: a test's stand-in root)
            print(f"survey ground: the areas named without their places ({e})")
            return out
        for v, la, lo in zip(named, np.atleast_1d(lat), np.atleast_1d(lon)):
            v["lat"], v["lon"] = round(float(la), 6), round(float(lo), 6)
    return out




def review_set(line, verdicts):
    """The findings file of a line's held areas (reports/review/survey-ground-N.json), or None when none is held."""
    held = sorted([v for v in verdicts.values() if v["verdict"] == "review" and "lat" in v], key=lambda v: -v["m2"])
    if not held:
        return None
    return {
        "title": f"Survey ground off the lidar, line {line}", "issue": 446, "line": str(line),
        "about": "Ground-level survey areas that sit steadily off IPR's 2023 lidar where no surveyed rail runs and DMR 5G "
                 "(2009-2013) disagrees with IPR too, so the ground changed between the two lidars. The survey may be "
                 "newer than both; the orthophoto shows which. Answers become data/truth.json surveyGround "
                 "(python -I tools/survey_ground_answers.py).",
        "options": list(ANSWERS),
        "findings": [{"kind": KIND, "x": v["x"], "y": v["y"], "lat": v["lat"], "lon": v["lon"], "c": v["c"], "m2": v["m2"],
                      "mag": round(abs(v["offset"]), 2),
                      "info": f"{v['c']}, {v['m2']:.0f} m²: the survey {v['offset']:+.2f} m off IPR (2023); DMR 5G "
                              f"{v['older']:+.2f} m off IPR"
                              + (", with the survey" if abs(v["older"] - v["offset"]) <= AGREE else "")} for v in held],
    }


def summary(verdicts, moved):
    """The build's record (provenance checks.surveyGround): areas and m² per verdict, the vertices moved, and the
    places of the areas moved, kept against IPR and held."""
    out = {"areas": {}, "m2": {}, "movedVertices": moved}
    for v in verdicts.values():
        k = v["verdict"]
        out["areas"][k] = out["areas"].get(k, 0) + 1
        out["m2"][k] = round(out["m2"].get(k, 0) + v["m2"])
    for k, name in (("lidar", "moved"), ("survey", "kept"), ("review", "review")):
        out[name] = [{f: v[f] for f in ("c", "m2", "offset", "spread", "lat", "lon", "by", "rails", "older", "enclosed") if f in v}
                     for v in sorted(verdicts.values(), key=lambda v: -v["m2"]) if v["verdict"] == k]
    return out


def apply(areas, verdicts):
    """Moves the areas judged "lidar" by their offset, holes included, and the same heights at the same places in the
    other ground-level areas (not those the rails or a fact keep). Returns how many vertices moved, in all."""
    moves = {}
    for i, v in verdicts.items():
        if v["verdict"] != "lidar":
            continue
        for ring in [areas[i]["r"], *areas[i].get("h", [])]:
            for q in ring:
                if q[2] is not None:
                    moves[(q[0], q[1], q[2])] = round(q[2] - v["offset"], 2)
    keep = {i for i, v in verdicts.items() if v["verdict"] == "survey"}
    n = 0
    for i, a in enumerate(areas):
        if a["l"] != 0 or i in keep:
            continue
        for ring in [a["r"], *a.get("h", [])]:
            for q in ring:
                z = moves.get((q[0], q[1], q[2])) if q[2] is not None else None
                if z is not None:
                    q[2] = z
                    n += 1
    return n
