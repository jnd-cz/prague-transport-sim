# SPDX-License-Identifier: AGPL-3.0-or-later
"""The line's track styles, built offline (#276 step 2, #479): one implementation of the maintainer's marks and the survey's
grass track, read by the page (src/heights.js) and the height import (tools/track_decks.py).

    python -P -E tools/track_styles.py --line 22     # writes `styles` into data/line22.json

- **The maintainer's marks** (data/truth.json `trackStyles`), each between two points on the track (`between`: lat,
  lon; docs/decisions/2026-12-01-world-and-service.md): the way between them over the city's graph on both tracks of a
  double track (tools/track_marks.py), and a line takes the part of it its route shares, whichever line asked. A mark
  with `track` is the one track its points lie on. The stops a mark was first given by (`from`, `to`, `via`) stay as
  its words and are not read: a line without a route over the graph (a test's) falls back on them, each pass between
  the closest stops of the two names, and on the older `track` (ours or back, by the asking line's direction).
- **The grassed-track list** (data/truth.json `grassTrack`, prazsketramvaje.cz): a stretch between its two points,
  as a mark (its stops' places when it was converted; the list's own stop names are kept beside them, and where the
  timetable no longer has a stop so named, `placed` says where the maintainer puts that end). Where the maintainer's marks cover the track they
  win, and what is left of a stretch stays if MIN_GRASS long.
- **The survey's grass track:** a `green` area under the track axis (the survey's ground-level area at the route,
  data/lineN.dtm.json) for MIN_GRASS metres and more, read every SAMPLE m, runs less than JOIN m apart one section.
  The facts (the maintainer's marks, the list) win where they overlap (line 22 Koh-i-noor - Slavia, whose bank fell 0.5 m
  across the rails). Not on a bridge (more than BRIDGE_HEAD m inside its ends) nor in a tunnel: the ground-level area
  there is the ground under the deck or over the tunnel, not the track's bed (the Hlubočepy viaduct's sleepers were
  grass by the valley's green under it; 596 m of the city's 1,346 m of the survey's grass lay so, 2026-12-22).

- **The answered review** (data/truth.json `grassReview`, tools/grass_review.py): OSM's grass the maintainer confirmed,
  between the card's two points, on every line passing them (#715 step 3); as strong as the maintainer's marks.
- **The holes** (#503, maintainer; open ballast may run beside stops): grass and ballast stop at streets, paths and
  footways crossing at street level and OSM's crossing nodes; grass also at the platforms beside either track. Not at
  switches and diamonds (open ballast runs through them; one in a street lies in its hole). HOLE metres past each,
  measured on OSM's grass areas inside the known spans (tools/grass_review.py prints how near). A street across the
  track is an `embedded` section; pieces under MIN_PIECE between two holes are left out.

- **Junctions and road crossings** (#546, maintainer: embedded asphalt at junctions, a carriageway across the track
  in its full width): where no section says otherwise, the track is `embedded` over a carriageway crossing it
  (the survey's carriageway at our axis through the crossing point, CROSS_REACH m past OSM's width at most, else
  OSM's width at its angle; a way without OSM's car flag counts where the survey has carriageway at the crossing
  point, a service road at Řepy), a switch (SWITCH_PAD m before it to SWITCH_PAD past its frog) and a diamond (a drawn
  track crossing ours at DIAMOND_MIN° or more, where the two beds overlap). Pieces less than MIN_PIECE apart join.
  Grass yields to them too (embedded asphalt by default at road crossings and junctions; maintainer, 2026-11-13); open
  ballast keeps its switches (#503) and the maintainer's marks of another style win. The
  survey's carriageway is read at crossing
  points only: along the route its road areas run over grass track it does not map (line 22 at Pohořelec). Embedded
  and panels stand the same height over the bed (`railAboveDeck`), so this moves no height.

- **Every other drawn track** (`track_sections`, written as the track's `styles`, [[s0, s1, style]] along its `p`; the
  page draws a track within NEAR_ROUTE m of our route in the route's style): embedded at its own road crossings,
  diamonds and switches by the same rule, grass where the survey's green lies under it, panels elsewhere. The survey
  reaches only near our route and OSM maps almost no grass over these tracks (0-380 m of 14-21 km per line), so
  they get no grass where neither has it.

- **The baseline** (#1112, the maintainer, 2026-12-07: the gathered data as the baseline where no fact says): IPR's
  network scheme (data/city.scheme.json, tools/ipr_track_scheme.py; `Scheme`) where none of the above has a section.
  Its open track and its grass as sections the holes and junctions cut like the others'; its asphalt and concrete
  as `embedded`, its setts as `setts`, its panels and pavers as `panels` (`source: "scheme"`). Runs under SCHEME_MIN m
  join their neighbours. Its borders lie a median 45 m off along the track (against the lidar's change, 95 places),
  so a piece of its open track or grass under SCHEME_BORDER m beside a section whose source saw the border (the
  maintainer's marks and answers, the lidar) is not track of its own: it takes the scheme's paved class beyond it. A
  junction's or a road crossing's piece is one surface: setts where the scheme says setts on most of it, else
  embedded as before. On a bridge and in a tunnel its open track and grass are not laid (its open track is a bare
  slab on Trojský most, sleepers on the Hlubočepy viaduct; the orthophoto, 2026-12-07). A hole cut into grass or ballast (a platform's, a footway's) takes the scheme's paved class
  where it names one. Track the scheme does not name (depots, yards) has no section, as before. The other drawn
  tracks take its grass, setts and asphalt (`schemed`: the lidar's ballast, laid after the heights, still wins there).

- **The orthophoto's readings** (#1114, the maintainer, 2026-12-24; tools/style_reading.py `settled`): ballast, grass and
  setts read for sure, on whole pieces of track where none of the above has a section, so where the default panels lay.
  They are laid once for the whole city (tools/edge_styles.py), after everything else, and a line takes them from
  data/city.styles.json along its route (`with_photo`, `source: "photo"`). No hole is cut into them: they
  end where the photo shows the surface change. They win over nothing: a fact or an answer given later takes their place.

- **The exact pieces** (#1114; truth.json `trackPieces`, the answers to tools/style_pieces.py's cards): the style
  between two points, on each of the tracks it names (`ends`: that track's points, two or more), laid as marked over everything above (`exact`): a piece's ends are the style's real borders.

`styles` is a list of {s0, s1, style, source, mark | stretch | card | hole}, by s0: `source` 'user', 'review', 'list',
'survey', 'lidar', 'scheme', 'junction', 'hole', 'photo' or 'piece'; `mark` is the index of the maintainer's mark in truth.json `trackStyles`, `stretch` the index in
`grassTrack.stretches`, `card` the review card's id. How high the rails stand over each style is a fact in truth.json (`railAboveDeck`), which the
page reads with the sections. Where ground-level areas overlap at a point, the higher rank counts. The page picked the
one whose surface lay nearest the lidar ground, then the rank (src/terrain.js DtmSurface._hitTri): on all five lines
the two agree at every sample (21,641, #479).
"""
from collections import ChainMap
import json
import math
from pathlib import Path
import sys

import shapely
from shapely.geometry import LineString, Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402
from geo import Frame  # noqa: E402
from route import Route  # noqa: E402
import sources  # noqa: E402
from step_inputs import there  # noqa: E402
import track_beds  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SAMPLE, MIN_GRASS, JOIN = 4, 20, 30   # m (src/heights.js trackStyles until #479)
# The holes (#503), m beyond the thing itself: where OSM maps grass inside the known spans (2026-11-12), its areas
# end 2-5 m short of a footway crossing, 5-15 m of a street's edge and 3-4 m of a platform.
HOLE = {"footway": 3, "road": 8, "node": 5, "platform": 3}
PLATFORM_NEAR = 6      # m from our axis: our platform and the other direction's beside the other track
MIN_PIECE = MIN_GRASS  # m: a shorter piece left between two holes is not laid (OSM maps none of the 12-14 m ones)
MIN_EMBEDDED = 5       # m: a street's hole the section's end cuts shorter is not an embedded section of its own
# Junctions and road crossings in paved track (#546): embedded over the junction and the carriageway's width
SWITCH_PAD = 3         # m before a switch's start and past its frog: the switch's own length beyond the two points
DIAMOND_MIN = 20       # degrees: another track crossing ours more shallowly is a turnout leaving it, not a diamond
BED = 2.7              # m: a bed's width (src/world.js), the extent a diamond covers on ours
PAVED_IN = ("embedded", "setts")   # the styles a junction's pieces join across (#574: setts as embedded)
SURFACE_STYLE = {"setts": "setts", "embedded": "embedded", "panels": "panels", "grass": "grass"}  # answer -> style
STYLE_MATCH = 0.9      # of an answer's stretch the styles laid without the answers give its style, for it to match (#670)
DATA_SECTIONS = ("survey", "lidar", "list", "scheme")  # the sections a source lays (not a rule's, nor the maintainer's marks or answers)
# IPR's network scheme as the baseline (#1112; its classes' styles are tools/ipr_track_scheme.py STYLE, in the file)
NO_STYLE = {"pavers": "panels"}   # a scheme class with no style of ours yet (concrete pavers, 5.6 km) is laid as
SCHEME_NEAR = 1.5      # m: a point this near an edge of the graph is on it (a line's path runs 0.1-0.3 m beside)
SCHEME_STEP = 2.0      # m between the scheme's readings along a track (its own runs are 5 m samples)
SCHEME_MIN = 15.0      # m: a shorter run of one class joins its longer neighbour
SCHEME_BORDER = 60.0   # m: a shorter piece of its open track or grass beside a section that saw the border is its border lying off
BORDER_SOURCES = ("user", "review", "surface", "lidar")   # the sections whose ends were looked at or measured
SCHEME_PAVED = ("embedded", "setts", "panels")
SCHEME_DECK = 10.0     # m past a bridge's or a tunnel's ends: none of the scheme's open track or grass (tools/open_track.py skip_of)
CROSS_REACH = 6        # m past OSM's carriageway half-width that the survey's road at the axis may still extend it
BRIDGE_HEAD = 6        # m inside a bridge's ends (OSM's) where a way across still meets the track at grade (on_bridge)
CARRIAGEWAY = ("road", "parking")   # survey classes of a carriageway
NEAR_ROUTE = 6         # m: a drawn track this near our route takes the route's style (src/world.js styleAt)
SLIVER = 2.0           # m: a gap or a stub under this at an exact piece's end is two borders that disagree, not a surface (#1545)
BRANCH = 15            # m of a track along where another one leaves it, or it leaves another: the switch
RAMP, LIFT_STEP = 15, 2  # m: a style's offset blends in over RAMP inside its section; `lift` every LIFT_STEP m
# Another track's open ballast where IPR reads it (#548): the rails over IPR's ground at the axis, their running median
# over BALLAST_WIN m, BALLAST_BAND for BALLAST_RUN m or more. On the five lines' route, whose styles are the maintainer's
# marks, the grassed-track list and the survey, that calls 92 % of the 33.7 km of ballast (its rails 0.16-0.21 m over
# IPR, the middle half), 3 % of the 86 km of panels, 2 % of the 28 km of embedded track and none of the setts
BALLAST_BAND = (0.12, 0.35)
BALLAST_WIN = 20.0
BALLAST_RUN = 40.0
RANK = {"tram": 9, "road": 8, "island": 7, "median": 7, "platform": 7, "sidewalk": 6, "parking": 5, "cycle": 5, "paved": 4,
        "stairs": 3, "green": 2, "water": 1}   # (src/terrain.js SURFACE_RANK)


def ground_area(a):
    """A survey area the page lays at ground level (src/terrain.js groundArea)."""
    return a.get("l") == 0 and a["c"] not in ("wall", "roof", "deck") and (a["c"] != "rail" or a.get("g"))


class Survey:
    """The survey's ground-level class at a point."""

    def __init__(self, dtm):
        self.areas, polys = [], []
        for a in dtm.get("areas", []):
            if not ground_area(a) or len(a["r"]) < 3:
                continue
            p = Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
            if not p.is_valid:
                p = p.buffer(0)
            if p.is_empty:
                continue
            self.areas.append(a["c"])
            polys.append(p)
        self.polys = polys
        self.tree = shapely.STRtree(polys) if polys else None

    def class_at(self, x, y):
        if self.tree is None:
            return None
        pt = Point(x, y)
        hits = [int(k) for k in self.tree.query(pt) if self.polys[int(k)].covers(pt)]
        if not hits:
            return None
        return self.areas[max(hits, key=lambda k: RANK.get(self.areas[k], 1))]

    def classes_at(self, x, y):
        if self.tree is None:
            return set()
        pt = Point(x, y)
        return {self.areas[int(k)] for k in self.tree.query(pt) if self.polys[int(k)].covers(pt)}

    def carriageway(self, x, y):
        """Only a carriageway at the point: a road or parking area and no track or green area over it. Read where a way
        crosses the route, not along it: the survey's road areas run over grass track it does not map (line 22 at
        Pohořelec, 522 m of the maintainer's grass with no green or tram area within 4 m of the axis)."""
        c = self.classes_at(x, y)
        return bool(c & set(CARRIAGEWAY)) and not c & {"tram", "green", "rail"}


class Scheme:
    """IPR's network scheme on the city's graph (data/city.scheme.json, tools/ipr_track_scheme.py): the style it gives a
    track at a point, read along any track drawn on the graph's geometry (a line's route, another drawn track, an edge)."""

    def __init__(self, doc, graph):
        import track_graph
        if doc.get("graph") != graph.get("build"):
            raise SystemExit(f"data/city.scheme.json is of graph {doc.get('graph')}, the graph is {graph.get('build')}: "
                             "tools/ipr_track_scheme.py first")
        style = {**doc["classes"], **NO_STYLE}
        self.lines, self.runs = [], []
        for e, rs in doc["runs"].items():
            pts = track_graph.edge_points(graph, int(e))
            if len(pts) < 2:
                continue
            self.lines.append(LineString(pts))
            # (a class on 49E1 rails is the same surface)
            self.runs.append([(a, b, style.get(c[:-5] if c.endswith("_49e1") else c)) for a, b, c in rs])
        self.tree = shapely.STRtree(self.lines)

    @classmethod
    def load(cls, root=ROOT):
        """The built file's, or None where there is none (a checkout before its first city build, a test's)."""
        p = Path(root) / "data" / "city.scheme.json"
        if not there(p, root):
            return None
        return cls(json.loads(p.read_text(encoding="utf-8")), json.loads((Path(root) / "data" / "city.graph.json").read_text(encoding="utf-8")))

    def along(self, rt, step=SCHEME_STEP, least=SCHEME_MIN):
        """[(s0, s1, style or None)] from end to end of a Route: the style at the nearest edge within SCHEME_NEAR m
        every `step` m, runs under `least` m joined to their longer neighbour."""
        n = max(1, int(math.ceil(rt.length / step)))
        ss = [min(rt.length, (k + 0.5) * step) for k in range(n)]
        pts = shapely.points([rt.at(v)[:2] for v in ss])
        got = [None] * n
        qi, ti = self.tree.query_nearest(pts, max_distance=SCHEME_NEAR, all_matches=False)
        for q, t in zip(qi, ti):
            at = self.lines[int(t)].project(pts[int(q)])
            got[int(q)] = next((st for a, b, st in self.runs[int(t)] if a <= at <= b), None)
        runs = []
        for k, st in enumerate(got):
            a, b = k * step, min(rt.length, (k + 1) * step)
            if runs and runs[-1][2] == st:
                runs[-1][1] = b
            else:
                runs.append([a, b, st])
        return [tuple(r) for r in smooth(runs, least)]


def smooth(runs, least):
    """Runs [[s0, s1, class]] with every one shorter than `least` joined to its longer neighbour, the shortest first."""
    runs = [list(r) for r in runs]
    while len(runs) > 1:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        if runs[k][1] - runs[k][0] >= least:
            break
        side = [j for j in (k - 1, k + 1) if 0 <= j < len(runs)]
        j = max(side, key=lambda i: runs[i][1] - runs[i][0])
        runs[j][0], runs[j][1] = min(runs[j][0], runs[k][0]), max(runs[j][1], runs[k][1])
        del runs[k]
        out = []
        for r in runs:   # (two runs of one class now side by side are one)
            if out and out[-1][2] == r[2]:
                out[-1][1] = r[1]
            else:
                out.append(r)
        runs = out
    return runs


def baseline(runs, have, barred=()):
    """The scheme's sections where none of `have` lies (#1112): `runs` its styles along the track (Scheme.along),
    `barred` the stretches the maintainer answered paved (no open track or grass of the scheme's there). A piece of its
    open track or grass needs MIN_GRASS m; one under SCHEME_BORDER m that touches a section whose source saw the
    border (BORDER_SOURCES) is the scheme's border lying off, and takes the scheme's paved class on its far side."""
    looked = [x for x in have if x.get("source") in BORDER_SOURCES]
    paved_at = lambda s: next((st for a, b, st in runs if a <= s <= b and st in SCHEME_PAVED), None)  # noqa: E731
    out = []
    for s0, s1, st in runs:
        if st is None:
            continue
        for a, b in minus(s0, s1, have):
            if b - a < 1:
                continue
            if st in SCHEME_PAVED:
                out.append({"s0": a, "s1": b, "style": st, "source": "scheme"})
                continue
            for p, q in minus(a, b, barred):
                before = any(abs(x["s1"] - p) < 0.5 for x in looked)
                after = any(abs(x["s0"] - q) < 0.5 for x in looked)
                if q - p < SCHEME_BORDER and (before or after):
                    far = None if before and after else paved_at(q + SCHEME_STEP) if before else paved_at(p - SCHEME_STEP)
                    if far and q - p >= 1:
                        out.append({"s0": p, "s1": q, "style": far, "source": "scheme", "border": st})
                elif q - p >= MIN_GRASS:
                    out.append({"s0": p, "s1": q, "style": st, "source": "scheme"})
    return out


def passes(stops, a, b, via=()):
    """Each pass of the route between stop names a and b, either way: (s0, s1), no other stop of either name between,
    and each of the `via` names among the stops between."""
    idx = [(i, st["name"]) for i, st in enumerate(stops) if st["name"] in (a, b)]
    return [(min(stops[i]["s"], stops[j]["s"]), max(stops[i]["s"], stops[j]["s"]))
            for (i, n), (j, m) in zip(idx, idx[1:])
            if n != m and all(v in {st["name"] for st in stops[min(i, j) + 1:max(i, j)]} for v in via)]


def minus(s0, s1, cover):
    """What of [s0, s1] the sections in cover leave."""
    out = [(s0, s1)]
    for c in cover:
        out = [p for a, b in out for p in ((a, min(b, c["s0"])), (max(a, c["s1"]), b)) if p[1] > p[0]]
    return out


def holes(data, survey=None):
    """Where grass and ballast track stop along the route (#503): [{s0, s1, kind, grass}], `grass` the holes only grass
    track has (platforms). The route is walked every metre, so a place passed twice (an out-and-back line) has a hole
    on each pass."""
    rt = Route(data["path"], data.get("pathExt"))
    n = int(rt.length) + 1
    pts = [rt.at(min(s, rt.length))[:2] for s in range(n + 1)]
    out = []
    # platforms beside either track: both directions' (PLATFORM_NEAR of the axis), and our stops' own extents. Both
    # tracks: at most stops in grass track both are paved, the platforms staggered or not (#584: line 37 at
    # Českomoravská and line 9 at s 15500 in the orthophoto); where one track stays grass (Drinopol) a mark for that
    # track says so (spans, cut)
    plats = [Polygon([q[:2] for q in pl["p"]]) for pl in data.get("platforms", []) if len(pl["p"]) >= 3]
    plats = [p if p.is_valid else p.buffer(0) for p in plats]
    if plats:
        tree, run, hit = shapely.STRtree(plats), None, set()
        for s in range(n + 2):
            near = {int(k) for k in tree.query(Point(pts[s]), predicate="dwithin", distance=PLATFORM_NEAR)} if s <= n else set()
            if near and run is None:
                run = s
            hit |= near
            if not near and run is not None:
                # (the platforms' own length along this pass, not the reach of PLATFORM_NEAR past their ends)
                a = max(0, run - 2 * PLATFORM_NEAR)
                piece = LineString(pts[a:min(n, s + 2 * PLATFORM_NEAR) + 1])
                # (every point of the platform: a ring that crosses itself is a MultiPolygon after buffer(0), #1301)
                ss = [a + piece.project(Point(q)) for k in hit for q in shapely.get_coordinates(plats[k])]
                out.append({"s0": min(ss) - HOLE["platform"], "s1": max(ss) + HOLE["platform"], "kind": "platform", "grass": True})
                run, hit = None, set()
    for st in data["stops"]:
        if st.get("p0") is not None:
            out.append({"s0": st["p0"] - HOLE["platform"], "s1": st["p1"] + HOLE["platform"], "kind": "platform", "grass": True})
    # streets, paths and footways across the route at street level (as src/game.js _routeConflicts finds them)
    segs, kinds = [], []
    for r in data.get("roads", []):
        if r.get("t") or r.get("b"):
            continue
        # (a way that is no footway is a road where OSM lets cars on it, or where the survey has carriageway where it
        # crosses: a service road, #546)
        kind = "road" if r.get("c") and not r.get("f") else "footway" if r.get("f") else "way"
        for a, b in zip(r["p"], r["p"][1:]):
            segs.append(LineString([a[:2], b[:2]]))
            kinds.append((kind, r.get("w") or 3))
    bridged = on_bridge(data)
    if segs:
        tree = shapely.STRtree(segs)
        for s in range(n):
            step = LineString([pts[s], pts[s + 1]])
            for k in tree.query(step, predicate="intersects"):
                seg, (kind, w) = segs[int(k)], kinds[int(k)]
                (ax, ay), (bx, by) = seg.coords
                L = seg.length or 1e-9
                hx, hy = pts[s + 1][0] - pts[s][0], pts[s + 1][1] - pts[s][1]
                hl = (hx * hx + hy * hy) ** 0.5 or 1e-9
                cos = abs(((bx - ax) * hx + (by - ay) * hy) / (L * hl))
                if cos >= 0.95:   # (a street along the track, not across it)
                    continue
                at = seg.intersection(step).representative_point()
                c = s + step.project(at)
                if bridged(c):
                    continue
                if kind == "way":
                    kind = "road" if survey is not None and survey.carriageway(at.x, at.y) else "footway"
                half = w / 2 / max(0.3, (1 - cos * cos) ** 0.5)
                out.append({"s0": c - half - HOLE[kind], "s1": c + half + HOLE[kind], "kind": kind, "grass": False})
    for s in data.get("crossings", []):   # (OSM's crossing nodes on the track)
        out.append({"s0": s - HOLE["node"], "s1": s + HOLE["node"], "kind": "footway", "grass": False})
    # (no holes at switches and diamonds (maintainer, #503): the branch to the Depo Hostivař loop has open ballast
    # through its switches; they are covered where they lie on a paved surface, which the streets' holes already are)
    return sorted(out, key=lambda h: h["s0"])


def crossing_roads(data, rt):
    """Ways across the route at street level that may be carriageways (not footways; as `holes` finds them):
    [(s, half, w, cars)], `half` the half length a way of width w covers along the route at its angle, `cars` OSM's
    car road flag."""
    segs, ws = [], []
    for r in data.get("roads", []):
        if r.get("t") or r.get("b") or r.get("f"):
            continue
        for a, b in zip(r["p"], r["p"][1:]):
            segs.append(LineString([a[:2], b[:2]]))
            ws.append((r.get("w") or 3, bool(r.get("c"))))
    out = []
    if not segs:
        return out
    bridged = on_bridge(data)
    tree = shapely.STRtree(segs)
    n = int(rt.length) + 1
    pts = [rt.at(min(s, rt.length))[:2] for s in range(n + 1)]
    for s in range(n):
        step = LineString([pts[s], pts[s + 1]])
        for k in tree.query(step, predicate="intersects"):
            seg, (w, cars) = segs[int(k)], ws[int(k)]
            (ax, ay), (bx, by) = seg.coords
            hx, hy = pts[s + 1][0] - pts[s][0], pts[s + 1][1] - pts[s][1]
            cos = abs(((bx - ax) * hx + (by - ay) * hy) / ((seg.length or 1e-9) * ((hx * hx + hy * hy) ** 0.5 or 1e-9)))
            if cos >= 0.95:
                continue
            c = s + step.project(seg.intersection(step).representative_point())
            if bridged(c):
                continue
            out.append((c, w / 2 / max(0.3, (1 - cos * cos) ** 0.5), w, cars))
    return out


def on_bridge(data):
    """Whether route position s lies on one of the route's bridges (`bridges`, OSM's, build_line.py) more than BRIDGE_HEAD
    m inside its ends: a way the route crosses there runs under the deck, not across the track (line 37's Krejcárek
    viaduct: two streets under it, 25 and 53 m inside, were embedded sections and would cut holes in its ballast; line
    17's bridges in Modřany, 8-18 m inside, #549). Nearer the ends the street meets the bridge's head at grade (line 9 at
    Jiráskovo náměstí 1.6 m inside, Janáčkovo nábřeží 3.9 m)."""
    spans = data.get("bridges") or []
    return lambda s: any(a + BRIDGE_HEAD < s < b - BRIDGE_HEAD for a, b in spans)


def junctions(data, survey):
    """Where paved track is embedded (#546, maintainer: embedded asphalt at junctions, a carriageway across the track in
    its full width): [{s0, s1, kind}].
    - a road crossing: a car road of OSM's, or another way (a service road; not a footway) where the survey has
      carriageway at the crossing point (line 9 s 360, Řepy). Over the survey's carriageway at our axis around it (its
      run through the crossing point, within CROSS_REACH m past OSM's half-width), else OSM's width at its angle;
    - a switch: from SWITCH_PAD m before it to SWITCH_PAD m past its frog;
    - a diamond: another drawn track crossing ours at DIAMOND_MIN° or more, over where the two beds overlap."""
    rt = Route(data["path"], data.get("pathExt"))
    out = []
    road = (lambda s: survey.class_at(*rt.at(min(max(s, 0), rt.length))[:2]) in CARRIAGEWAY) if survey else None
    for c, half, _, cars in crossing_roads(data, rt):
        if not cars and not (road and road(c)):
            continue
        s0, s1 = c - half, c + half
        if road:
            if road(c):
                a = c
                while a > c - half - CROSS_REACH and road(a - 1):
                    a -= 1
                b = c
                while b < c + half + CROSS_REACH and road(b + 1):
                    b += 1
                s0, s1 = min(s0, a), max(s1, b)
        out.append({"s0": s0, "s1": s1, "kind": "road"})
    for w in data.get("switches") or []:
        out.append({"s0": w["s"] - SWITCH_PAD, "s1": w["s"] + (w.get("frog") or 0) + SWITCH_PAD, "kind": "switch"})
    path = LineString([p[:2] for p in data["path"]])
    for tr in data.get("tracks") or []:
        if len(tr.get("p") or []) < 2:
            continue
        tl = LineString([q[:2] for q in tr["p"]])
        x = path.intersection(tl)
        for g in [g for g in getattr(x, "geoms", [x]) if g.geom_type == "Point"] if not x.is_empty else []:
            s = path.project(g)
            h = rt.at(min(max(s, 0), rt.length))[2:]
            d = tl.project(g)
            a, b = tl.interpolate(max(0, d - 1)), tl.interpolate(min(tl.length, d + 1))
            v = (b.x - a.x, b.y - a.y)
            vl = (v[0] ** 2 + v[1] ** 2) ** 0.5 or 1e-9
            sin = abs(h[0] * v[1] - h[1] * v[0]) / vl
            if sin < math.sin(math.radians(DIAMOND_MIN)):
                continue
            half = BED / 2 / sin + BED / 2 * (1 - sin * sin) ** 0.5 / sin
            out.append({"s0": s - half, "s1": s + half, "kind": "diamond"})
    return sorted(out, key=lambda j: j["s0"])


def track_sections(data, survey, scheme=None, schemed=None):
    """Every drawn track's own style sections beyond our route (#546, maintainer: the tracks that branch off and run
    elsewhere had no consistent styles): {track index: [[s0, s1, style], ...]}, s along the
    track's `p`. Grass where the survey's green lies under the track (MIN_GRASS m or more, gaps under JOIN m joined),
    embedded over a carriageway crossing it, a diamond (another track or our route crossing it at DIAMOND_MIN° or more)
    and a switch (BRANCH m from where another track's end meets it, or it ends on another), panels elsewhere (no
    section). The page draws a track within NEAR_ROUTE m of our route in the route's style instead.
    With `scheme` (#1112): a junction piece is setts where the scheme says setts on most of it; where no section is,
    the scheme's grass, setts and asphalt (its open track is left to the lidar's rule after the heights, ballast_runs;
    `schemed` takes {track index: [[s0, s1], ...]} of the scheme's paved sections, which that rule's ballast overrides)."""
    near = LineString([q[:2] for q in data["path"]]).buffer(NEAR_ROUTE)
    lines = []
    for tr in data.get("tracks") or []:
        pts = [q[:2] for q in tr.get("p") or []]
        lines.append(LineString(pts) if len(pts) >= 2 else None)
    out = {}
    for i, (tr, tl) in enumerate(zip(data.get("tracks") or [], lines)):
        if tl is None or tl.length < 1 or near.covers(tl):
            continue
        rt = Route(tr["p"])
        L = rt.length
        secs = []
        if survey is not None:
            run, s = None, 0.0
            while s <= L + SAMPLE:
                green = s <= L and survey.class_at(*rt.at(s)[:2]) == "green"
                if green and run is None:
                    run = s
                if not green and run is not None:
                    s1 = min(s - SAMPLE, L)
                    if secs and run - secs[-1][1] < JOIN:
                        secs[-1][1] = s1
                    elif s1 - run >= MIN_GRASS:
                        secs.append([run, s1, "grass"])
                    run = None
                s += SAMPLE
        js = []
        road = (lambda v, rt=rt, L=L: survey.carriageway(*rt.at(min(max(v, 0), L))[:2])) if survey else None
        for c, half, _, cars in crossing_roads(data, rt):
            if cars or (road and road(c)):
                js.append((c - half, c + half))
        for j, ol in enumerate(lines):
            if j == i or ol is None:
                continue
            for other in (ol,):
                x = tl.intersection(other)
                for g in [g for g in getattr(x, "geoms", [x]) if g.geom_type == "Point"] if not x.is_empty else []:
                    s = tl.project(g)
                    d = other.project(g)
                    a, b = other.interpolate(max(0, d - 1)), other.interpolate(min(other.length, d + 1))
                    h = rt.at(min(max(s, 0), L))[2:]
                    v = (b.x - a.x, b.y - a.y)
                    sin = abs(h[0] * v[1] - h[1] * v[0]) / ((v[0] ** 2 + v[1] ** 2) ** 0.5 or 1e-9)
                    if sin >= math.sin(math.radians(DIAMOND_MIN)):
                        half = BED / 2 / sin + BED / 2 * (1 - sin * sin) ** 0.5 / sin
                        js.append((s - half, s + half))
            # (a switch: the other track's end on this one, or this one's end on the other)
            for e in (Point(ol.coords[0]), Point(ol.coords[-1])):
                s = tl.project(e)
                if tl.distance(e) < 0.5 and 1 < s < L - 1:
                    js.append((s - BRANCH / 2, s + BRANCH / 2))
            for k, e in ((0, Point(tl.coords[0])), (1, Point(tl.coords[-1]))):
                if ol.distance(e) < 0.5 and 1 < ol.project(e) < ol.length - 1:
                    js.append((0, BRANCH) if k == 0 else (L - BRANCH, L))
        js = sorted((max(0.0, a), min(L, b)) for a, b in js if b > 0 and a < L)
        emb = []
        for a, b in js:
            if emb and a - emb[-1][1] < MIN_PIECE:
                emb[-1][1] = max(emb[-1][1], b)
            else:
                emb.append([a, b])
        grass = [[a, b, "grass"] for g in secs for a, b in minus(g[0], g[1], [{"s0": e[0], "s1": e[1]} for e in emb])
                 if b - a >= MIN_PIECE]
        runs = scheme.along(rt) if scheme is not None else []
        setts = lambda a, b, runs=runs: sum(max(0.0, min(b, y) - max(a, x)) for x, y, st in runs if st == "setts") > (b - a) / 2  # noqa: E731
        own = sorted(grass + [[a, b, "setts" if setts(a, b) else "embedded"] for a, b in emb if b - a >= 1])
        soft = []
        for x, y, st in runs:
            if st not in ("grass", "setts", "embedded"):
                continue
            for a, b in minus(x, y, [{"s0": o[0], "s1": o[1]} for o in own]):
                if b - a >= (MIN_PIECE if st == "grass" else 1):
                    soft.append([a, b, st])
        own = sorted(own + soft)
        if schemed is not None and any(st != "grass" for *_, st in soft):
            schemed[i] = [[round(a, 1), round(b, 1)] for a, b, st in soft if st != "grass"]
        if own:
            out[i] = [[round(a, 1), round(b, 1), st] for a, b, st in own]
    return out


def ballast_runs(data, terrain, step=2.0):
    """Every other drawn track's open ballast where IPR reads it (#548), into its `styles` (after the heights: each
    track's top of rail `zs`, every `step` m along its `p`). Where its rails stand BALLAST_BAND over IPR's ground at the
    axis (`terrain(xs, ys)`), as the running median over BALLAST_WIN m, for BALLAST_RUN m or more, the track is ballast,
    except where its own sections say otherwise (embedded at its crossings, switches and diamonds; grass on the survey's
    green; track_sections). Elsewhere it stays panels, the default. The scheme's paved sections (the track's `schemed`,
    #1112) yield to it: the lidar read the place, the scheme's borders lie tens of metres off. Until #548 every other track was panels or grass,
    its bed at the rails' height: another line's open ballast stood 0.17 m over the ballast IPR reads, and the ground
    beside it lay in a trough (54 of batch D's 236 sunken places beside a bed). Returns the metres laid."""
    near = LineString([q[:2] for q in data["path"]]).buffer(NEAR_ROUTE)
    lo, hi = BALLAST_BAND
    h = max(1, int(round(BALLAST_WIN / step / 2)))
    laid = 0.0
    for tr in data.get("tracks") or []:
        own = [s for s in (tr.get("styles") or []) if s[2] != "ballast"]  # (a rerun lays it anew)
        zs, pts = tr.get("zs"), [q[:2] for q in tr.get("p") or []]
        if len(pts) < 2 or not zs or near.covers(LineString(pts)):
            if own or tr.get("styles"):
                tr["styles"] = own
            continue
        rt = Route(tr["p"])
        L = rt.length
        s = [min(k * step, L) for k in range(len(zs))]
        xy = [rt.at(v)[:2] for v in s]
        g = terrain([p[0] for p in xy], [p[1] for p in xy])
        d = [z - q if z is not None and q is not None and q == q else None for z, q in zip(zs, g)]
        med = []
        for k in range(len(d)):
            w = sorted(v for v in d[max(0, k - h):k + h + 1] if v is not None)
            med.append(w[len(w) // 2] if w else None)
        runs, k = [], 0
        while k < len(med):
            if med[k] is None or not lo <= med[k] <= hi:
                k += 1
                continue
            j = k
            while j + 1 < len(med) and med[j + 1] is not None and lo <= med[j + 1] <= hi:
                j += 1
            if s[j] - s[k] >= BALLAST_RUN:
                runs.append((s[k], s[j]))
            k = j + 1
        soft = {(x[0], x[1]) for x in tr.get("schemed") or []}
        hard = [x for x in own if (x[0], x[1]) not in soft]
        bal = [[a, b, "ballast"] for r0, r1 in runs for a, b in minus(r0, r1, [{"s0": x[0], "s1": x[1]} for x in hard])
               if b - a >= MIN_PIECE]
        laid += sum(b - a for a, b, _ in bal)
        under = [[round(a, 1), round(b, 1), x[2]] for x in own if (x[0], x[1]) in soft
                 for a, b in minus(x[0], x[1], [{"s0": v[0], "s1": v[1]} for v in bal]) if b - a >= 1]
        if soft:
            tr["schemed"] = [[a, b] for a, b, _ in under]
        secs = sorted(hard + under + [[round(a, 1), round(b, 1), st] for a, b, st in bal])
        if secs:
            tr["styles"] = secs
        else:
            tr.pop("styles", None)
    return laid


def own_lifts(data, off):
    """Every drawn track's own rails' height over its bed (`lift`, {step, unit, v} every LIFT_STEP m along its `p`),
    from its own sections' styles (`styles`) blended in as the route's (lift; #548): read where the track lies off our
    route (src/world.js, tools/bed_surface.py). None where every section's style stands at its bed's height."""
    for tr in data.get("tracks") or []:
        secs = [{"s0": a, "s1": b, "style": st} for a, b, st in tr.get("styles") or []]
        if len(tr.get("p") or []) < 2 or not any(off.get(x["style"], 0) for x in secs):
            tr.pop("lift", None)
            continue
        n = int(Route(tr["p"]).length / LIFT_STEP) + 2
        tr["lift"] = {"step": LIFT_STEP, "unit": 0.001, "v": [round(lift(secs, off, k * LIFT_STEP) * 1000) for k in range(n)]}


def embed(secs, js):
    """Embedded over the junctions `js`, whatever the section there, but open ballast (maintainer, #503: the branch to the
    Depo Hostivař loop has open ballast through its switches) and the maintainer's own marks of another style than
    grass. Grass yields to them (maintainer, 2026-11-13: embedded asphalt by default at road crossings and junctions,
    which also makes it easier to judge whether the change happens at the right place). Embedded pieces less than
    MIN_PIECE apart join over the panels between."""
    # (an answered asphalt stretch yields to a junction inside it: the junction is one surface from fork to fork,
    # maintainer, #574, and the card's ends are OSM's surface changes, metres off)
    # (so does the scheme's paving, #1112: a junction is one surface, setts where the scheme says setts on most of it)
    base = lambda x: x.get("source") == "scheme" and x["style"] in SCHEME_PAVED  # noqa: E731
    yields = lambda x: base(x) or (x.get("source") == "surface" and x["style"] == "embedded")  # noqa: E731
    wins = [x for x in secs if not yields(x) and (x["style"] in ("ballast", "embedded", "setts")
            or (x["source"] in ("user", "surface") and x["style"] != "grass"))]
    free = []
    for j in js:
        free += [(a, b, j["kind"]) for a, b in minus(j["s0"], j["s1"], wins)]
    free.sort()
    merged = []
    for a, b, k in free:
        if merged and a - merged[-1][1] < MIN_PIECE and not any(
                x["s1"] > merged[-1][1] and x["s0"] < a and x.get("source") != "hole" and x["style"] not in PAVED_IN
                and not base(x) for x in secs):
            merged[-1][1] = max(merged[-1][1], b)
            merged[-1][2].add(k)
        else:
            merged.append([a, b, {k}])
    # (a piece joined across a section that wins keeps out of it: a setts stretch through a junction, #574)
    add = [{"s0": p, "s1": q, "style": "embedded", "source": "junction", "junction": sorted(k)} for a, b, k in merged
           for p, q in minus(a, b, wins) if q - p >= 1]
    for j in add:
        if sum(max(0.0, min(j["s1"], x["s1"]) - max(j["s0"], x["s0"])) for x in secs if base(x) and x["style"] == "setts") > (j["s1"] - j["s0"]) / 2:
            j.update(style="setts", by="scheme")
    # (the grass around them keeps what is left, MIN_PIECE or longer; the holes they cover go)
    out = []
    for x in secs:
        if x["style"] == "grass":
            out += [{**x, "s0": a, "s1": b} for a, b in minus(x["s0"], x["s1"], add) if b - a >= MIN_PIECE]
        elif x.get("source") == "hole" and any(y["s0"] <= x["s0"] and x["s1"] <= y["s1"] for y in add):
            continue
        elif yields(x):
            out += [{**x, "s0": a, "s1": b} for a, b in minus(x["s0"], x["s1"], add) if b - a >= 1]
        else:
            out.append(x)
    return sorted(out + add, key=lambda x: x["s0"])


def cut(secs, hs):
    """The grass and ballast sections with their holes cut out; a road crossing inside one is embedded track."""
    out = []
    for x in secs:
        if x["style"] not in ("grass", "ballast"):
            out.append(x)
            continue
        # (a mark for one track says what that track is beside a platform: Drinopol, #584)
        mine = [h for h in hs if (x["style"] == "grass" or not h["grass"]) and h["s1"] > x["s0"] and h["s0"] < x["s1"]
                and not (h["kind"] == "platform" and x.get("track"))]
        out += [{**x, "s0": a, "s1": b} for a, b in minus(x["s0"], x["s1"], mine) if b - a >= MIN_PIECE]
        out += [{"s0": max(h["s0"], x["s0"]), "s1": min(h["s1"], x["s1"]), "style": "embedded", "source": "hole", "hole": h["kind"]}
                for h in mine if h["kind"] == "road" and min(h["s1"], x["s1"]) - max(h["s0"], x["s0"]) >= MIN_EMBEDDED]
    out.sort(key=lambda x: x["s0"])
    merged = []   # (road holes overlapping one another: one section)
    for x in out:
        last = merged[-1] if merged else None
        if last and x["source"] == "hole" and last["source"] == "hole" and x["s0"] <= last["s1"]:
            last["s1"] = max(last["s1"], x["s1"])
        else:
            merged.append(dict(x))
    return merged


def answer_places(data, a, path):
    """The route positions [(s0, s1)] of an answered card's place (`between`: its two points): the part of the track
    between them this line's route shares (`mark_places`), so an answer holds on every line and every track's edge that
    passes a part of its place; on a line without a route over the city's graph, between the points' places on its
    path where both lie within 15 m of it."""
    places = mark_places(data, a, turn=False)
    if places is not None:
        return places
    pts = [Point(*map(float, Frame().xy(*e))) for e in a["between"]]
    if any(path.distance(p) > 15 for p in pts):
        return []
    return [tuple(sorted(path.project(p) for p in pts))]


def reviewed(data, truth):
    """The maintainer's answers to the OSM grass review (truth.json `grassReview`, tools/grass_review.py): grass between
    the card's two points on every line it lists."""
    path = LineString([p[:2] for p in data["path"]])
    out = []
    for a in truth.get("grassReview", {}).get("answers", []):
        if a.get("answer") != "grass":   # (on every line passing its points, whichever line's card asked: #715 step 3)
            continue
        out += [{"s0": s0, "s1": s1, "style": "grass", "source": "review", "card": a["id"]} for s0, s1 in answer_places(data, a, path)]
    return out


def answer_states(data, truth, survey, opens=(), scheme=None):
    """The maintainer's grass and surface answers this line lays (grassReview `grass`, trackSurfaceReview's styles) against
    the styles laid without them: matches where a source's sections (DATA_SECTIONS: the survey, the lidar, the grassed-
    track list) give the answer's style over STYLE_MATCH of its stretch (a junction answer: of its place), else holds,
    with what lays it there most (a rule's or the maintainer's own count for `by`, not for a match) (#670). {truth.json
    section: [state entry]}."""
    # (the two sections without their answers over the rest, not a copy of it: the step cache keys this step by the
    # sections of truth.json it reads, and a copy reads every one, #816)
    bare = ChainMap({"grassReview": {**truth.get("grassReview", {}), "answers": []},
                     "trackSurfaceReview": {**truth.get("trackSurfaceReview", {}), "answers": []}}, truth)
    without = sections(data, bare, survey, opens, scheme=scheme)

    def entry(i, style, s0, s1):
        if s1 - s0 < 1:  # (a place, not a stretch)
            s0, s1 = (s0 + s1) / 2 - 0.5, (s0 + s1) / 2 + 0.5
        by = {}
        for x in without:
            if x["style"] == style:
                by[x.get("source")] = by.get(x.get("source"), 0.0) + max(0.0, min(s1, x["s1"]) - max(s0, x["s0"]))
        sh = sum(by.values()) / (s1 - s0)
        data = sum(v for k, v in by.items() if k in DATA_SECTIONS) / (s1 - s0)
        return {"id": i, "state": "matches" if data >= STYLE_MATCH else "holds", "style": style, "share": round(sh, 2),
                "by": max(by, key=by.get) if sh > 0 else None}
    return {"grassReview": [entry(r["card"], "grass", r["s0"], r["s1"]) for r in reviewed(data, truth)],
            "trackSurfaceReview": [entry(i, st, s0, s1) for s0, s1, what, st, i in surface_places(data, truth)]}


def sections(data, truth, survey, opens=(), track="ours", scheme=None):
    """The style sections along the route, by s0, with their holes (src/heights.js trackStyles until #479), the
    paved track embedded at junctions and road crossings (#546), and the junctions the maintainer's surface answers lay in
    setts (#574). `opens`: the lidar's runs of open ballast (tools/open_track.py `found`, #591). `track`: ours, or
    back for the other direction's track beside the route (#584), by route s: the maintainer's marks for that track."""
    secs = setts_junctions(embed(cut(spans(data, truth, survey, opens, track, scheme), holes(data, survey)),
                                 junctions(data, survey)), data, truth)
    if scheme is None:
        return exact(secs, data, truth)
    # (what the holes left open, a platform's or a footway's in grass or ballast: the scheme's paved class there, #1112)
    runs = scheme.along(Route(data["path"], data.get("pathExt")))
    fill = [{"s0": a, "s1": b, "style": st, "source": "scheme"} for s0, s1, st in runs if st in SCHEME_PAVED
            for a, b in minus(s0, s1, secs) if b - a >= 1]
    return exact(sorted(secs + fill, key=lambda x: x["s0"]), data, truth)


def with_photo(secs, data, root=ROOT):
    """A line's sections with what the orthophoto's readings laid along its route in the city's styles
    (data/city.styles.json, tools/edge_styles.py `lay_photo`, #1114), where the line has none. A line on no graph, or on
    another than the city's styles, has none of them."""
    route, p = data.get("route") or {}, Path(root) / "data" / "city.styles.json"
    if not route.get("path") or not there(p, root):
        return secs
    doc = json.loads(p.read_text(encoding="utf-8"))
    if doc.get("graph") != route.get("graph"):
        return secs
    import edge_lists
    out = list(secs)
    for style in sorted({x[2] for v in doc["styles"] for x in v if x[3] == "photo"}):
        runs = edge_lists.intervals(route["path"], [[x for x in v if x[3] == "photo" and x[2] == style] for v in doc["styles"]])
        out += [{"s0": a, "s1": b, "style": style, "source": "photo"} for s0, s1 in runs for a, b in minus(s0, s1, secs) if b - a >= 1]
    return sorted(out, key=lambda x: x["s0"])


def exact(secs, data, truth):
    """The maintainer's exact pieces over the sections (truth.json `trackPieces`, tools/style_pieces.py, #1114;
    docs/decisions/2026-12-01-world-and-service.md, decision 1): the style between an answer's two points on the
    tracks they name, laid as marked: no hole is cut into it, no junction rule changes it, and every other section
    gives way to it. A later answer's piece wins where two overlap. An answer names its tracks by `ends`: the
    points on each in order, two or, round a curve, more; one without (those of 2026-12-07, each of both tracks of a street) holds on every track within
    track_marks.REACH m of its two points. Under SLIVER m between a piece and a section of its own style, left open
    or left of a third section, is no surface of its own: that section is drawn up to the piece (#1545: 43 gaps of
    0.1-1.7 m and 18 remainders of 0.9-1.9 m in the city; in ballast the bed came up to the rails there and down again)."""
    answers = truth.get("trackPieces", {}).get("answers", [])
    if not answers:
        return secs
    path = LineString([p[:2] for p in data["path"]])
    mine = []
    for a in answers:
        if a.get("style") not in SURFACE_STYLE and a.get("style") != "ballast":
            continue
        named = [[{**a, "between": q, "track": "one"} for q in zip(t, t[1:])] for t in a.get("ends", ())] or [[a]]
        spans = []
        for s0, s1 in sorted(x for t in named for leg in t for x in answer_places(data, leg, path)):
            if spans and s0 - spans[-1][1] < 0.5:    # (the legs of one track, end to end)
                spans[-1][1] = max(spans[-1][1], s1)
            else:
                spans.append([s0, s1])
        for s0, s1 in spans:
            if s1 - s0 < 0.5:
                continue
            mine = [{**x, "s0": p, "s1": q} for x in mine for p, q in minus(x["s0"], x["s1"], [{"s0": s0, "s1": s1}]) if q - p >= 0.5]
            mine.append({"s0": s0, "s1": s1, "style": a["style"], "source": "piece", "card": a["id"]})
    if not mine:
        return secs
    rest = [{**x, "s0": p, "s1": q} for x in secs for p, q in minus(x["s0"], x["s1"], mine) if q - p >= 0.5]
    out = sorted(rest + mine, key=lambda x: x["s0"])
    joins = lambda x, y: x["style"] == y["style"] and "piece" in (x.get("source"), y.get("source")) and 0 <= y["s0"] - x["s1"] < SLIVER  # noqa: E731
    left = set()
    for k in range(1, len(out) - 1):   # (one of two neighbours: each is what the other's sides would close over)
        if k - 1 not in left and out[k].get("source") != "piece" and joins(out[k - 1], out[k + 1]) and out[k]["s1"] <= out[k + 1]["s0"]:
            left.add(k)
    out = [x for k, x in enumerate(out) if k not in left]
    for x, y in zip(out, out[1:]):
        if joins(x, y):
            if x.get("source") == "piece":   # (the piece stays as marked)
                y["s0"] = x["s1"]
            else:
                x["s1"] = y["s0"]
    return out


def surface_places(data, truth):
    """The maintainer's answers to the track surface review (truth.json `trackSurfaceReview`, tools/surface_review.py, #574)
    that lie on this line's route, whichever line's card asked: [(s0, s1, what, answer, id)]. A place both of whose
    ends lie within 15 m of the route."""
    path = LineString([p[:2] for p in data["path"]])
    out = []
    for a in truth.get("trackSurfaceReview", {}).get("answers", []):
        if a.get("answer") not in SURFACE_STYLE:
            continue
        out += [(s0, s1, a["what"], SURFACE_STYLE[a["answer"]], a["id"]) for s0, s1 in answer_places(data, a, path)]
    return out


def surfaced(data, truth):
    """The answered stretches as sections: the style the maintainer gave between the card's two points (as strong
    as the maintainer's marks)."""
    return [{"s0": s0, "s1": s1, "style": st, "source": "surface", "card": i}
            for s0, s1, what, st, i in surface_places(data, truth) if what == "stretch"]


def setts_junctions(secs, data, truth):
    """A junction the maintainer answered setts is setts over its whole junction section, from the switches' forks to
    the others' (maintainer, #574: setts in a junction usually cover the whole junction from fork to fork, for easy
    repairs and replacements); so is a
    junction section that touches a setts stretch. #546's junction sections already run from SWITCH_PAD before the
    first switch to past the last frog, its pieces less than MIN_PIECE apart joined."""
    places = surface_places(data, truth)
    setts = [(s0, s1, i) for s0, s1, what, st, i in places if what == "junction" and st == "setts"]
    # (not the scheme's or a junction's own by it: the scheme said what the junction is, embed)
    stretches = [x for x in secs if x["style"] == "setts" and x.get("source") not in ("scheme", "junction")]
    out = []
    for x in secs:
        if x.get("source") == "junction" and x["style"] == "embedded":
            card = next((i for s0, s1, i in setts if s1 >= x["s0"] and s0 <= x["s1"]), None)
            near = any(y["s1"] >= x["s0"] - 1 and y["s0"] <= x["s1"] + 1 for y in stretches)
            if card or near:
                x = {**x, "style": "setts", **({"card": card} if card else {"beside": "setts"})}
        out.append(x)
    return out


_CITY = {}  # (the city's tracks by the graph's build, once a process)
_STRETCH = {}  # (each fact's stretches of the graph, tools/track_marks.py)


def city_tracks(build, root=ROOT):
    """(tools/track_paths.py Tracks, its passes) of the city's graph of this build; None without its files or of
    another build (a line built against another graph has other edge numbers)."""
    if build not in _CITY:
        _CITY[build] = None
        gp, sp = root / "data" / "city.graph.json", root / "data" / "city.speeds.json"
        if build and gp.exists() and sp.exists():
            g = json.loads(gp.read_text(encoding="utf-8"))
            if g.get("build") == build:
                import track_marks
                import track_paths
                T = track_paths.Tracks(g, json.loads(sp.read_text(encoding="utf-8"))["dir"])
                _CITY[build] = (T, track_marks.passes_of(T))
    return _CITY[build]


def mark_places(data, t, track="ours", turn=True):
    """The route positions [(s0, s1)] of a fact between two points on the track (`between`: lat, lon each), on this
    line's track `track`: the part of the way between the points over the city's graph that the line's route shares
    (tools/track_marks.py; docs/decisions/2026-12-01-world-and-service.md, decisions 1-3). The fact holds on both
    tracks of a double track, the other direction's at the same route positions; with `track` it is the one track its
    points lie on: this line's own where its route runs it, the other direction's (at the points' places along the
    route) where its opposite route does. None where the fact has no two points or the line no route over the city's
    graph: the caller's older rule then. `turn` False: no track's way turns round past an end (tools/track_marks.py;
    a maintainer's mark or answered card, whose points are its ends)."""
    ends, route = t.get("between"), data.get("route") or {}
    if not ends or any(isinstance(e, str) for e in ends) or not route.get("path"):
        return None
    city = city_tracks(route.get("graph"))
    if city is None:
        return None
    import track_marks
    T, P = city
    pts = [tuple(map(float, Frame().xy(*e))) for e in ends]
    one = "track" in t
    key = (route.get("graph"), json.dumps(ends), one, turn)   # (once a fact: every edge of the city asks, tools/edge_styles.py)
    if key not in _STRETCH:
        _STRETCH[key] = track_marks.stretch(T, P, pts[0], pts[1], reach=track_marks.ONE if one else track_marks.REACH,
                                            turn=turn)
    mark = _STRETCH[key]
    ours = [tuple(x) for x in track_marks.on_route(route["path"], mark)]
    if not one or track == "ours":
        return ours
    if ours or not track_marks.on_route(route.get("pathBack") or [], mark):
        return []
    path = LineString([p[:2] for p in data["path"]])
    return [tuple(sorted(round(float(path.project(Point(p))), 1) for p in pts))]


def spans(data, truth, survey, opens=(), track="ours", scheme=None):
    """The style sections from end to end, before the holes. A mark with a `track` (ours, back) is that track's only
    (#584). `scheme`: IPR's network scheme (Scheme), the baseline where nothing else has a section (#1112); the other
    direction's track takes the route's reading of it."""
    user = []
    for mark, t in enumerate(truth.get("trackStyles", [])):
        # (a mark holds wherever its place is, on whichever line passes it; one for a track names it by the asking line's
        # direction, so it keeps to that line: #715 step 3)
        places = mark_places(data, t, track, turn=False)
        if places is not None:   # (two points on the track: the part of the way between them this line's route shares)
            user += [{"s0": s0, "s1": s1, "style": t["style"], "source": "user", "mark": mark,
                      **({"track": t["track"]} if "track" in t else {})} for s0, s1 in places]
            continue
        # (the older keys, where a line has no route over the city's graph: a mark for a track by the asking line's
        # direction, kept to that line; ends by the line's stops)
        if t.get("track", track) != track or ("track" in t and str(t["line"]) != str(data["line"])):
            continue
        places = []
        if "between" in t:   # (two ends, each a lat, lon point or a stop: points within 15 m of the route, by position)
            path = LineString([p[:2] for p in data["path"]])
            pts = [None if isinstance(e, str) else Point(*map(float, Frame().xy(*e))) for e in t["between"]]
            if any(p is not None and path.distance(p) > 15 for p in pts):
                continue
            ss = [None if p is None else path.project(p) for p in pts]
            known = [v for v in ss if v is not None]
            for i, e in enumerate(t["between"]):
                if isinstance(e, str):   # (the stop of that name nearest the point end)
                    at = [st["s"] for st in data["stops"] if st["name"] == e]
                    ss[i] = min(at, key=lambda v: abs(v - known[0]) if known else v) if at else None
            if None in ss:
                continue
            places = [tuple(sorted(ss))]
        else:   # (between the closest stops of its two names, each pass either way: the maintainer, 2026-11-30)
            places = passes(data["stops"], t["from"], t["to"], t.get("via", ()))
        user += [{"s0": s0, "s1": s1, "style": t["style"], "source": "user", "mark": mark,
                  **({"track": t["track"]} if "track" in t else {})} for s0, s1 in places]
    # (a mark for one track wins over the marks for both under it)
    one = [x for x in user if x.get("track")]
    user = one + [{**x, "s0": a, "s1": b} for x in user if not x.get("track") for a, b in minus(x["s0"], x["s1"], one)
                  if b - a >= 1]
    user += reviewed(data, truth)
    # (the surface answers where no mark or grass answer says otherwise, #574)
    user += [{**x, "s0": a, "s1": b} for x in surfaced(data, truth) for a, b in minus(x["s0"], x["s1"], user) if b - a >= 1]
    user.sort(key=lambda x: x["s0"])
    listed = []
    for k, t in enumerate(truth.get("grassTrack", {}).get("stretches", [])):
        if "from" not in t or t.get("removed"):
            continue
        places = mark_places(data, t)
        for s0, s1 in passes(data["stops"], t["from"], t["to"]) if places is None else places:
            listed += [{"s0": a, "s1": b, "style": "grass", "source": "list", "stretch": k}
                       for a, b in minus(s0, s1, user) if b - a >= MIN_GRASS]
    facts, found = user + listed, []
    if survey is not None:
        rt = Route(data["path"], data.get("pathExt"))
        bridged = on_bridge(data)   # (the ground under a deck and over a tunnel is not the track's: no grass of it there)
        tunnels = [(float(a), float(b)) for a, b in data.get("tunnels") or []]
        start, s = None, 0
        while s <= rt.length + SAMPLE:
            x, y = rt.at(s)[:2]
            green = (s <= rt.length and not bridged(s) and not any(a <= s <= b for a, b in tunnels)
                     and survey.class_at(x, y) == "green")
            if green and start is None:
                start = s
            if not green and start is not None:
                s1 = s - SAMPLE
                last = found[-1] if found else None
                if last and start - last["s1"] < JOIN:
                    last["s1"] = s1
                elif s1 - start >= MIN_GRASS and not any(s1 > x["s0"] and start < x["s1"] for x in facts):
                    found.append({"s0": start, "s1": s1, "style": "grass", "source": "survey"})
                start = None
            s += SAMPLE
    # The lidar's open ballast (tools/open_track.py, #591) where nothing above says what the track is: the sure runs,
    # pieces of MIN_GRASS m and more; a place the maintainer answered on its card decides there (truth.json openTrackReview).
    have = facts + found
    ans = open_answers(data, truth)
    lid = []
    for r in opens:
        if not r["sure"] and not any(a["s0"] < r["s1"] and a["s1"] > r["s0"] for a in ans):
            continue
        lid += [{"s0": a, "s1": b, "style": "ballast", "source": "lidar", "median": r["median"]}
                for a, b in minus(r["s0"], r["s1"], have + ans) if b - a >= MIN_GRASS]
    out = have + lid + [a for a in ans if a["style"] != "paved"]
    if scheme is not None:
        # (no open track or grass of the scheme's on a bridge or in a tunnel: its open track is a bare slab on Trojský
        # most and sleepers on the Hlubočepy viaduct, and nothing else has looked at a deck; SCHEME_DECK m past its ends)
        decks = [{"s0": a - SCHEME_DECK, "s1": b + SCHEME_DECK}
                 for a, b in (data.get("bridges") or []) + [list(t) for t in data.get("tunnels") or []]]
        out += baseline(scheme.along(Route(data["path"], data.get("pathExt"))), out,
                        [a for a in ans if a["style"] == "paved"] + decks)
    return sorted(out, key=lambda x: x["s0"])


def open_answers(data, truth):
    """The maintainer's answers to the open track review (truth.json `openTrackReview`, tools/open_track.py --cards, #591)
    on this line's route: the style between the card's two points (`paved` leaves the track to the rules)."""
    path = LineString([p[:2] for p in data["path"]])
    out = []
    for a in truth.get("openTrackReview", {}).get("answers", []):
        out += [{"s0": s0, "s1": s1, "style": a["answer"], "source": "review", "card": a["id"]} for s0, s1 in answer_places(data, a, path)]
    return out


def offsets(truth):
    """How high the rails stand over each style's bed, m (truth.json trackHeights.railAboveDeck, scope all), as
    src/heights.js trackStyleOffsets reads them: one value per style, else an error."""
    out = {}
    for style in ("embedded", "setts", "panels", "grass", "ballast"):
        fs = [f for f in truth.get("trackHeights", {}).get("railAboveDeck", [])
              if f.get("scope") == "all" and (not f.get("styles") or style in f["styles"])]
        if not fs or len({f["metres"] for f in fs}) != 1:
            raise SystemExit(f"missing or conflicting rail offset facts: {style}")
        out[style] = fs[0]["metres"]
    return out


def lifted(secs, off):
    """The stretches whose rails stand off their bed: [[s0, s1, offset]], sections of one offset that touch as one
    (#1112: the lidar's ballast and the scheme's beside it are one bed; each blended inside its own ends, the bed came
    up to the rails and down again over 30 m where they met, as it did between two touching sections before: line 9
    at s 26526, line 22 at s 3714 and 17472)."""
    out = []
    for x in sorted(secs, key=lambda x: x["s0"]):
        d = off.get(x["style"], 0)
        if not d:
            continue
        if out and out[-1][2] == d and x["s0"] - out[-1][1] <= 0.5:
            out[-1][1] = max(out[-1][1], x["s1"])
        else:
            out.append([x["s0"], x["s1"], d])
    return out


def lift(secs, off, s, spans=None):
    """The rails' height over the bed at route position s: the section's style offset, blended in over RAMP m inside
    each end of its stretch (`lifted`: touching sections of one offset are one; #480: blended outside, the ballast bed
    fell 8-12 cm under the footway crossing before line 17's open ballast at s 3236, a hole of #503); a stretch shorter
    than 2 RAMP blends over half its length. `spans`: `lifted(secs, off)` where the caller has it."""
    v = 0.0
    for a, b, d in (lifted(secs, off) if spans is None else spans):
        if s < a or s > b:
            continue
        r = min(RAMP, (b - a) / 2)
        k = min(1.0, (s - a) / r, (b - s) / r) if r > 0 else 1.0
        v = max(v, d * k * k * (3 - 2 * k))
    return v


def lift_series(data, secs, off):
    """`lift` every LIFT_STEP m of the route (the page's profile step), in mm."""
    n = int(Route(data["path"], data.get("pathExt")).length / LIFT_STEP) + 2
    spans = lifted(secs, off)
    return {"step": LIFT_STEP, "unit": 0.001, "v": [round(lift(secs, off, k * LIFT_STEP, spans) * 1000) for k in range(n)]}


def differ(data, runs=False):
    """Where our track's style and the other direction's differ (#584): metres, or with `runs` the pieces
    [(s0, s1, ours, back)] (every metre, panels where no section is)."""
    if "stylesBack" not in data:
        return [] if runs else 0.0
    at = lambda secs, s: next((x["style"] for x in secs if x["s0"] <= s <= x["s1"]), "panels")  # noqa: E731
    L = int(Route(data["path"], data.get("pathExt")).length)
    out = []
    for s in range(L + 1):
        a, b = at(data["styles"], s), at(data["stylesBack"], s)
        if a == b:
            continue
        if out and out[-1][1] == s - 1 and out[-1][2:] == [a, b]:
            out[-1][1] = s
        else:
            out.append([s, s, a, b])
    return [tuple(r) for r in out] if runs else float(sum(r[1] - r[0] + 1 for r in out))


def main():
    if "--line" not in sys.argv:
        sys.exit(__doc__)
    line = sys.argv[sys.argv.index("--line") + 1]
    p = ROOT / "data" / f"line{line}.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))
    dp = ROOT / "data" / f"line{line}.dtm.json"
    dtm = json.loads(dp.read_text(encoding="utf-8")) if there(dp, ROOT) else None
    survey = Survey(dtm) if dtm else None
    import open_track
    opens = open_track.found(data)
    scheme = Scheme.load(ROOT)
    data["styles"] = with_photo(sections(data, truth, survey, opens, scheme=scheme), data)
    # (the other direction's track beside the route, by route s, where it differs from ours: #584)
    back = with_photo(sections(data, truth, survey, opens, "back", scheme), data) if len(data.get("pathBack") or []) > 1 else data["styles"]
    if back != data["styles"]:
        data["stylesBack"] = back
    else:
        data.pop("stylesBack", None)
    soft = {}
    own = track_sections(data, survey, scheme, soft)
    for i, tr in enumerate(data.get("tracks") or []):
        if i in own:
            tr["styles"] = own[i]
        else:
            tr.pop("styles", None)
        if i in soft:
            tr["schemed"] = soft[i]
        else:
            tr.pop("schemed", None)
    # (every drawn track's bed width by its style, #547: tools/track_beds.py)
    bs = track_beds.beds(data, dtm)
    for i, tr in enumerate(data.get("tracks") or []):
        if i in bs:
            tr["bed"] = bs[i]
        else:
            tr.pop("bed", None)
    data["provenance"] = sources.stamp("track_styles.py", {}, data.get("provenance"),
                                       facts=answer_states(data, truth, survey, opens, scheme))
    data["lift"] = lift_series(data, data["styles"], offsets(truth))
    if "stylesBack" in data:
        data["liftBack"] = lift_series(data, data["stylesBack"], offsets(truth))
    else:
        data.pop("liftBack", None)
    # (the other tracks' own lift; their open ballast is laid after the heights, tools/line_heights.py, #548)
    own_lifts(data, offsets(truth))
    with replacing(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"line {line}: " + ", ".join(f"{x['style']} {x['s0']:.0f}-{x['s1']:.0f} ({x['source']})" for x in data["styles"]) or "none")
    print(f"line {line}: the tracks differ over {differ(data):.0f} m: " + ", ".join(
        f"{a:.0f}-{b:.0f} {x}/{y}" for a, b, x, y in differ(data, True)))
    print(f"line {line}: other tracks: " + ", ".join(f"{st} {sum(b - a for v in own.values() for a, b, s in v if s == st):.0f} m"
                                                    for st in ("grass", "embedded")) + f" on {len(own)} tracks")
    print(f"line {line}: beds: " + json.dumps(track_beds.report(data, dtm, bs)))


if __name__ == "__main__":
    main()
