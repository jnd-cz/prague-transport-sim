# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track no support of the overhead line is known along, for review (#277): a card a window, the poles placed on
the orthophoto, and the answers into data/truth.json.

    python -P -E tools/pole_review.py            # reports/review/pole-gaps.json
    python -P -E tools/pole_review.py --import   # the answers (reports/reviews/line*.json) into data/truth.json
    python -P -E tools/pole_review.py --photo    # the poles two readers saw on the photos into data/truth.json (#1545)

**The supports known** (`known`): the archive's poles and wall brackets (raw/dtmpoints/city.json, of June 2024), the
supports the TI map service drew in the archive's gaps (raw/dtm-ti-wms/supports.json `gaps`, tools/ti_supports.py
--gaps: DPP's, numbered or not) and along every track (raw/dtm-ti-wms/scan.json, tools/ti_scan.py), OSM's catenary masts, the poles placed in this review (data/truth.json
`tractionPoles`) and, on a bridge, the archive's lamp posts within REACH of its track: a bridge's lamp posts carry the
wire (the maintainer, 2026-12-02, #277).

**The gaps**: the city's track (data/city.graph.json) GAP m and more with no support known within REACH m
(tools/ti_supports.py `gaps`), but for the track under a roof: inside a building of OSM's (a depot's hall) or in a
tunnel of data/city.structures.json, where the wire hangs from the roof (2.3 and 1.3 km of the 17.6 km, 2026-12-02).
**A card** a window: the squares of 2 HALF m of a grid that the gaps pass through, CELL_MIN m of them or more (the two
tracks of a pair share theirs, neighbours do not overlap), keyed by its centre in S-JTSK to the metre: the review's
orthophoto is a 150 m square round its target. Its marks are the supports known within MARKS m, by source, and where a gap begins or ends in it;
its `lines` the gaps' track in its square (the page draws them: two ends close together are often one track's gap ending
and the other's, the stretch running out of the square, #1046);
`mag` the metres of gap in the window. With IPR's surface model in raw/ it shows hints, in pink, never counted as a
support known: its pole-like spikes in the square no source explains (EXPLAINED of a support or a standing thing of the
archive's, tools/dsm_spikes.py) and its brackets over the track (tools/dsm_bars.py). The answers:
- the poles placed on the map, each clicked (the page's answer of many points; a page that keeps one point only
  holds the answer: they are placed again). Placing again starts from those saved; one clicked again is taken away,
  and a pole an earlier answer placed (`placed`, from data/truth.json) clicked is marked to be taken away (`rm`): the
  import drops each pole of `tractionPoles` within TAKEN of one (#1046). A pole placed in two neighbouring cards (TWICE)
  is kept once, and one placed on a support already known (ON_KNOWN) is kept with `on`, the source it confirms (#277);
- the wire hangs from the buildings there (wall brackets), the window's centre kept as the place;
- unsure: held.
**Read on the photos** (`photo_facts`, #1545): reports/review/pole-readings.json has the supports two readers who did not know of
each other saw at the gaps on the flights of April and August 2026 (#1511's reading, tools/support_reading.py, and one more).
A mast or a gate's foot both saw within READ_NEAR m, neither unsure of it, is a fact where no support is known; where the
archive has a standing thing (a lamp post, a pole) that near, at the archive's place. What only one saw is a mark on its card.
The card's line is LINE: the sets open on that line's page, whose orthophoto shows the whole city.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import ti_supports as T  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SET = os.path.join("reports", "review", "pole-gaps.json")
ISSUE, LINE, KIND = 277, "17", "pole gap"
HALF = 70.0      # m: half a window's side (the review's orthophoto: a 150 m square round the target)
CELL_MIN = 5.0   # m of gap in a window for a card
MARKS = 100.0    # m round a window's centre: the supports shown on its card
LAMP = 606560    # the archive's lamp post (tools/city_points.py)
POLES = "the poles: click each on the map, then this button again to save"
WALLS = "no poles: the wire hangs from the buildings (wall brackets)"
UNSURE = "unsure"
TAKEN = 0.05     # m: a pole of data/truth.json this near a point an answer takes away (`rm`) goes (the page's marks: cm)
TWICE = 2.5      # m: a pole another card's answer placed this near is the same pole (the first 13 answers: 16 pairs
                 # across neighbours 0.0-1.95 m apart; two poles of one card 2.26 m apart, a pair in a depot)
ON_KNOWN = 1.5   # m: a pole placed this near a support known (the cards' marks) is that support (16 of the first 213,
                 # 0.06-1.44 m, all the archive's)
READINGS = os.path.join("reports", "review", "pole-readings.json")
READ_NEAR = 1.0  # m: two readers' supports this near are one (half of the pairs 0.1 m apart, nine in ten 0.3 m; the next pole 2 m off and more)
READ_SURE = ("high", "medium")
COLORS = {"archive": "#ffffff", "service": "#3e9dff", "osm": "#7cff6b", "lamp": "#ffd60a", "placed": "#c070ff",
          "gap": "#ff9e31", "dsm": "#ff4fd8", "one": "#00e0c8"}
LABELS = {"archive": "the archive's support (June 2024)", "service": "the map service's support, newer than the archive",
          "osm": "OSM's catenary mast", "lamp": "a lamp post on a bridge (carries the wire)", "placed": "a pole you placed",
          "gap": "a stretch with no support known begins or ends",
          "dsm": "the surface model's spike no source explains: a pole, a lamp or a tree (look on the photo)",
          "one": "a mast one of two readers saw on the photos",
          "bracket": "the surface model's arm over the track: a pole's bracket or a span's hangers, the pole at one end"}
EXPLAINED = 2.5  # m: a spike of the surface model this near a support or a standing thing known is that one
STANDING = (606560, 606570, 706010, 606021, 605250, 605161, 605240, 605270, 605280, 606780, 736750, 606650)
# (the archive's lamps, low-voltage poles, lattice masts, traffic lights, signs, beacons, clocks, booths, transformers)
READER = ("tools/pole_review.py: a placed pole is a support known, its gap closes (no card where it does); --import "
          "writes it (#277)")
NOTE = ("The overhead line's supports the maintainer placed on the orthophoto where no source has one (#277): `poles` "
        "each by place, `walls` the windows where the wire hangs from the buildings. x, y in the city frame "
        "(tools/geo.py); `id` the review card's window (tools/pole_review.py), `source` the answer; `on` where the pole "
        "placed is a support a source has already (within 1.5 m): it confirms that one, which carries the wire. On a "
        "bridge and at a gate the build moves a placed pole across the track onto its row, by at most 1 m (tools/support_fit.py "
        "prints which and how far; #1234); farther only on an answer (`supportGates` `placed`)."
        " A `source` that says it was read on the orthophoto (#1487) is not the maintainer's own answer."
        " `how`: placed on the map, confirmed as marked (the mark's source in brackets) or read on the orthophoto.")


def read_supports(root=ROOT):
    """(the supports of READINGS as [{"x", "y", "kind", "by", "sure"}], when the photos were flown); none without the file."""
    path = os.path.join(root, READINGS)
    if not os.path.exists(path):
        return [], ""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return [dict(zip(d["fields"], q)) for q in d["supports"]], d["flown"]


def agreed(read, near=READ_NEAR):
    """([(x, y)] of the supports two readers saw, halfway between their two places, [(x, y)] that one did): masts and the feet of
    gates, a support of each reader in one pair at most, the nearest pairs first; an unsure one pairs with none."""
    ok = [q for q in read if q["kind"] in ("mast", "gate") and q["sure"] in READ_SURE]
    pairs = sorted((np.hypot(a["x"] - b["x"], a["y"] - b["y"]), i, j) for i, a in enumerate(ok) for j, b in enumerate(ok[i + 1:], i + 1)
                   if a["by"] != b["by"] and abs(a["x"] - b["x"]) <= near and abs(a["y"] - b["y"]) <= near)
    used, two = set(), []
    for d, i, j in pairs:
        if d <= near and i not in used and j not in used:
            used |= {i, j}
            two.append((round((ok[i]["x"] + ok[j]["x"]) / 2, 2), round((ok[i]["y"] + ok[j]["y"]) / 2, 2)))
    apart = lambda q, ps, m: all(np.hypot(q[0] - x, q[1] - y) > m for x, y in ps)  # noqa: E731
    out, one = [], []
    for q in two:     # (a place on two pictures is read twice by each)
        if apart(q, out, ON_KNOWN):
            out.append(q)
    for i, q in enumerate(ok):
        if i not in used and apart((q["x"], q["y"]), out + one, ON_KNOWN):
            one.append((q["x"], q["y"]))
    return out, one


def photo_facts(two, sup, standing, stretch, frame, source, half=HALF):
    """`two` (`agreed`) as facts of `tractionPoles`: those within REACH m of the track without a support known (`stretch`, a
    geometry) that are none of the supports known (`sup`, (n, 2)), at the archive's place where a standing thing of its
    (`standing`) is within READ_NEAR m; each with the card's id of its square."""
    import shapely
    out = []
    for x, y in two:
        if len(sup) and np.min(np.hypot(sup[:, 0] - x, sup[:, 1] - y)) <= ON_KNOWN or stretch.distance(shapely.Point(x, y)) > T.REACH:
            continue
        how = "read on the orthophoto"
        if len(standing):
            d = np.hypot(standing[:, 0] - x, standing[:, 1] - y)
            if d.min() <= READ_NEAR:
                (x, y), how = standing[int(np.argmin(d))], how + ", at the archive's standing point there"
        c = [(np.floor(v / (2 * half)) + 0.5) * 2 * half for v in (x, y)]
        e, n = (float(v) for v in frame.to_jtsk(*c))
        out.append({"id": f"poles@{e:.0f},{n:.0f}", "x": round(float(x), 2), "y": round(float(y), 2), "how": how, "source": source})
    return out


def do_photo(root=ROOT, day=None):
    """The poles two readers saw at the gaps into data/truth.json `tractionPoles`, in place of those an earlier reading of
    these gave; the maintainer's stay."""
    import time

    import shapely
    from shapely.ops import substring
    from city_stops_review import write_section
    read, flown = read_supports(root)
    lines, sources, F, covered = load(root)
    source = f"read on IPR's orthophoto of {flown} by two readers apart (tools/pole_review.py --photo), {day or time.strftime('%Y-%m-%d')} (#1545)"
    truth_p = os.path.join(root, "data", "truth.json")
    with open(truth_p, encoding="utf-8") as f:
        sec = json.load(f)["tractionPoles"]
    old = [q for q in sec["poles"] if "pole_review.py --photo" not in q.get("source", "")]
    sources["placed"] = np.array([[q["x"], q["y"]] for q in old], float).reshape(-1, 2)
    st = T.gaps(lines, known(sources), covered=covered)
    stretch = shapely.MultiLineString([substring(lines[e], a, b) for e, a, b, _ in st])
    with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as f:
        standing = archive_points(json.load(f), F, STANDING)
    new = photo_facts(agreed(read)[0], known(sources), standing, stretch, F, source)
    write_section(truth_p, "tractionPoles", {**sec, "poles": sorted(old + new, key=lambda q: (q["id"], q["x"], q["y"]))})
    print(f"data/truth.json tractionPoles: {len(new)} poles read on the photos ({sum('archive' in q['how'] for q in new)} at a point of the "
          f"archive's), {len(old)} others kept")


def archive_points(raw, frame, kods):
    """The archive's points of the kinds `kods` as an (n, 2) array in the city frame."""
    pts = [(f["geometry"]["y"], f["geometry"]["x"]) for f in raw["features"]
           if f["attributes"].get("ctmtp_kod") in kods and "geometry" in f]
    if not pts:
        return np.zeros((0, 2))
    a = np.asarray(pts, float)
    x, y = frame.xy(a[:, 0], a[:, 1])
    return np.column_stack([np.ravel(x), np.ravel(y)])


def service_points(doc, frame, scan=None):
    """The supports the map service drew (tools/ti_supports.py's dots; tools/ti_scan.py's, `scan`) that carry the wire, as
    an (n, 2) array in the city frame: DPP's poles, the trolleybus's too, and other owners' overhead line poles where no
    DPP pole stands near; not the hooks on buildings, a lamp's span wire (tools/catenary.py `ti_support`, `alone`: the
    maintainer's sample review, #277)."""
    import catenary
    found = list((doc.get("gaps") or {}).get("found", {}).values()) + list((scan or {}).get("found", {}).values())
    dpp, others = [], []
    for r in found:
        got = catenary.ti_support(r)
        if got is None:
            continue
        x, y = (float(v) for v in frame.from_jtsk(r["e"], r["n"]))
        (others if got[0] == "other" else dpp).append((x, y))
    pts = dpp + [q[:2] for q in catenary.alone(others, dpp)]
    return np.array(pts, float).reshape(-1, 2)


def bridge_lamps(lamps, lines, bridges, reach=T.REACH):
    """The lamp posts within `reach` of a track's bridge runs (`bridges`: per edge [[from, to], ...] m along it)."""
    import shapely
    from shapely.ops import substring
    if not len(lamps):
        return lamps
    runs = [substring(lines[e], a, b) for e, rs in enumerate(bridges) for a, b, *_ in (rs or []) if b > a]
    if not runs:
        return np.zeros((0, 2))
    tree = shapely.STRtree(runs)
    near = tree.query(shapely.points(lamps), predicate="dwithin", distance=reach)[0]
    return lamps[np.unique(near)]


def roofs(lines, tunnels, buildings, reach=T.REACH):
    """covered(points (n, 2)) -> which lie under a roof: in a building polygon (`buildings`, city frame) or within 1 m
    of a tunnel's run of its track (`tunnels`: per edge [[from, to], ...] m along it)."""
    import shapely
    from shapely.ops import substring
    tree = shapely.STRtree(lines)
    near = [b for b in buildings if tree.query(b, predicate="dwithin", distance=reach).size]
    tun = [substring(lines[e], a, b) for e, rs in enumerate(tunnels) for a, b, *_ in (rs or []) if b > a]
    parts = near + [t.buffer(1.0) for t in tun]
    if not parts:
        return lambda p: np.zeros(len(p), bool)
    roof = shapely.STRtree(parts)

    def covered(p):
        hit = roof.query(shapely.points(np.asarray(p, float)), predicate="within")[0]
        out = np.zeros(len(p), bool)
        out[hit] = True
        return out
    return covered


def osm_buildings(frame):
    """OSM's building polygons in the city frame (the local extract, tools/osm_local.py)."""
    import osm_local
    import shapely
    out = []
    for w in osm_local.ways(lambda t: "building" in t):
        g = w["geometry"]
        if len(g) < 4:
            continue
        x, y = frame.xy([q["lat"] for q in g], [q["lon"] for q in g])
        poly = shapely.Polygon(np.column_stack([np.ravel(x), np.ravel(y)]))
        if poly.is_valid and poly.area > 0:
            out.append(poly)
    return out


def dsm_hints(cards, sources, standing, half=HALF, scan=None):
    """{card ID: [(x, y, h)]}: the surface model's pole-like spikes (tools/dsm_spikes.py) in each card's square that
    stand EXPLAINED or more from every support known (`sources`) and every standing thing of the archive (`standing`,
    (n, 2)). Hints only: a spike is no support known, on the maintainer's 13 cards two in three stood on a pole (#277)."""
    import dsm_spikes as D
    from geo import ORIGIN
    if not cards:
        return {}
    sp = (scan or D.scan)(box=[(c["x"] - half, c["y"] - half, c["x"] + half, c["y"] + half) for c in cards],
                          log=lambda s: None)
    k = np.vstack([known(sources), standing]) if len(standing) else known(sources)
    out = {}
    for q in sp:
        x, y = q["e"] - ORIGIN[0], q["n"] - ORIGIN[1]
        if len(k) and np.min(np.hypot(k[:, 0] - x, k[:, 1] - y)) < EXPLAINED:
            continue
        for c in cards:
            if abs(x - c["x"]) <= half and abs(y - c["y"]) <= half:
                out.setdefault(c["id"], []).append((round(x, 2), round(y, 2), q["h"]))
    return out


def bracket_hints(cards, half=HALF, scan=None):
    """{card ID: [bar]}: the surface model's brackets (tools/dsm_bars.py: a bar over a tram track, a pole's arm or a
    span's hangers) whose middle lies in each card's square."""
    import dsm_bars as B
    from geo import ORIGIN
    if not cards:
        return {}
    out = {}
    for q in (scan or B.scan)(box=[(c["x"] - half, c["y"] - half, c["x"] + half, c["y"] + half) for c in cards],
                              log=lambda s: None):
        if q["kind"] != "bracket":
            continue
        x, y = (q["a"][0] + q["b"][0]) / 2 - ORIGIN[0], (q["a"][1] + q["b"][1]) / 2 - ORIGIN[1]
        for c in cards:
            if abs(x - c["x"]) <= half and abs(y - c["y"]) <= half:
                out.setdefault(c["id"], []).append(q)
    return out


def known(sources):
    """All the supports of `sources` ({kind: (n, 2)}) as one (n, 2) array."""
    parts = [v for v in sources.values() if len(v)]
    return np.vstack(parts) if parts else np.zeros((0, 2))


def tiles(pieces, half=HALF, step=2.0):
    """The centres of the grid's squares of side 2 `half` that the lines `pieces` pass through, in their order."""
    out, seen = [], set()
    for p in pieces:
        for v in np.append(np.arange(0.0, p.length, step), p.length):
            q = p.interpolate(v)
            key = (int(np.floor(q.x / (2 * half))), int(np.floor(q.y / (2 * half))))
            if key not in seen:
                seen.add(key)
                out.append(((key[0] + 0.5) * 2 * half, (key[1] + 0.5) * 2 * half))
    return out


def cards(lines, stretches, sources, frame, names=None, half=HALF, marks=MARKS):
    """A card a window along the stretches (ti_supports.gaps), in the gaps' order (the longest first)."""
    import shapely
    from shapely.ops import substring
    pieces = [substring(lines[e], a, b) for e, a, b, _ in stretches]
    ends = [(p.coords[0], p.coords[-1]) for p in pieces]
    out = []
    for x, y in tiles(pieces, half):
        box = shapely.box(x - half, y - half, x + half, y + half)
        m = sum(p.intersection(box).length for p in pieces)
        if m < CELL_MIN:
            continue
        e, n = (float(v) for v in frame.to_jtsk(x, y))
        mk = []
        for kind, pts in sources.items():
            for px, py in pts[np.hypot(pts[:, 0] - x, pts[:, 1] - y) <= marks] if len(pts) else []:
                mk.append({"x": round(float(px), 2), "y": round(float(py), 2), "label": LABELS[kind], "color": COLORS[kind]})
        for a in ends:
            for px, py in a:
                if abs(px - x) <= half and abs(py - y) <= half:
                    mk.append({"x": round(px, 2), "y": round(py, 2), "label": LABELS["gap"], "color": COLORS["gap"]})
        where = f" near {names(x, y)}" if names else ""
        runs = []
        for p in pieces:
            g = p.intersection(box)
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "LineString" and q.length > 0:
                    runs.append({"pts": [[round(a, 2), round(b, 2)] for a, b in q.coords], "color": COLORS["gap"],
                                 "label": "track with no support known"})
        out.append({"kind": KIND, "id": f"poles@{e:.0f},{n:.0f}", "title": f"{m:.0f} m{where}", "x": round(x, 2), "y": round(y, 2),
                    "mag": round(m / 100, 2), "status": "review", "pick": True, "marks": mk, "lines": runs,
                    "options": [POLES, WALLS, UNSURE], "place_options": {POLES: "many"}, "place_option": POLES,
                    "info": (f"{m:.0f} m of track in this {2 * half:.0f} m square{where} has no support of the overhead line known "
                             f"within {T.REACH:.0f} m: the archive is of June 2024, and neither the map service nor OSM has one "
                             f"here. Click each pole (or the wall bracket of a span wire) you see on the orthophoto in this "
                             f"square ({half:.0f} m each way from the pin: the neighbouring squares have cards of their own), "
                             f"then press the answer's button again; the known supports are "
                             f"marked (white the archive's, blue the map service's, green OSM's, yellow a bridge's lamp posts); pink "
                             f"the surface model's narrow spikes no source explains, a pole about two times in three, "
                             f"and its arms over the track (a pole's bracket or a span, the pole at one end)."
                             f" A page that keeps one point only keeps the first: such an answer is held.")})
    return out


def platform_names(root=ROOT):
    """names(x, y): the name of the nearest platform (data/city.platforms.json), or None without the file."""
    p = os.path.join(root, "data", "city.platforms.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        pl = [q for q in json.load(f)["platforms"] if q.get("name")]
    xy = np.array([np.mean(np.asarray(q["p"], float)[:, :2], 0) for q in pl])

    def names(x, y):
        return pl[int(np.argmin(np.hypot(xy[:, 0] - x, xy[:, 1] - y)))]["name"]
    return names


def load(root=ROOT):
    """(lines, the supports by source, the frame, covered: the track under a roof) of the checkout's files."""
    import city_tiles
    import osm_local
    from geo import Frame
    F = Frame()
    with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as f:
        raw = json.load(f)
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(os.path.join(root, "data", "city.structures.json"), encoding="utf-8") as f:
        st = json.load(f)
    if st.get("graph") != g["build"]:
        raise SystemExit(f"data/city.structures.json is of graph {st.get('graph')}, the graph is {g['build']}")
    # (the map service's supports are no snapshot's: tools/ti_supports.py --gaps writes them. Without them the set came
    # out with 141 cards for 108, the 327 supports they hold unknown, #1046)
    out = os.path.join(root, os.path.relpath(T.OUT, T.ROOT))
    if not os.path.exists(out):
        raise SystemExit(f"{os.path.relpath(out, root)} is missing: python -P -E tools/ti_supports.py --gaps writes it (or copy "
                         "it from the checkout that has it)")
    with open(out, encoding="utf-8") as f:
        doc = json.load(f)
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        placed = json.load(f).get("tractionPoles", {}).get("poles", [])
    lines = city_tiles.edges(g)
    ms = osm_local.nodes(lambda t: t.get("power") == "catenary_mast")
    mx, my = F.xy([m["lat"] for m in ms], [m["lon"] for m in ms]) if ms else ([], [])
    scan = None
    sp = os.path.join(root, "raw", "dtm-ti-wms", "scan.json")
    if os.path.exists(sp):   # (tools/ti_scan.py: the service's drawings along every track, 2026-12-05)
        with open(sp, encoding="utf-8") as f:
            scan = json.load(f)
    sources = {"archive": archive_points(raw, F, (T.POLE, T.WALL)), "service": service_points(doc, F, scan),
               "osm": np.column_stack([np.ravel(mx), np.ravel(my)]) if ms else np.zeros((0, 2)),
               "lamp": bridge_lamps(archive_points(raw, F, (LAMP,)), lines, st["bridges"]),
               "placed": np.array([[q["x"], q["y"]] for q in placed], float).reshape(-1, 2)}
    return lines, sources, F, roofs(lines, st["tunnels"], osm_buildings(F))


def write_set(root=ROOT):
    from atomic import replacing
    lines, sources, F, covered = load(root)
    st = T.gaps(lines, known(sources), covered=covered)
    found = cards(lines, st, sources, F, platform_names(root))
    if os.path.exists(os.path.join(root, "raw", "ipr-dsm", "DSM", "DSM_1m_voda.tif")):
        with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as f:
            standing = archive_points(json.load(f), F, STANDING)
        hints = dsm_hints(found, sources, standing)
        for c in found:
            for x, y, h in hints.get(c["id"], []):
                c["marks"].append({"x": x, "y": y, "label": f"{LABELS['dsm']}, {h:.0f} m", "color": COLORS["dsm"]})
        print(f"{sum(len(v) for v in hints.values())} spikes of the surface model on {len(hints)} cards")
        from geo import ORIGIN
        arms = bracket_hints(found)
        for c in found:
            for q in arms.get(c["id"], []):
                c["lines"].append({"pts": [[round(q["a"][0] - ORIGIN[0], 2), round(q["a"][1] - ORIGIN[1], 2)],
                                           [round(q["b"][0] - ORIGIN[0], 2), round(q["b"][1] - ORIGIN[1], 2)]],
                                   "color": COLORS["dsm"], "label": f"{LABELS['bracket']}, {q['h']:.0f} m high"})
        print(f"{sum(len(v) for v in arms.values())} brackets of the surface model on {len(arms)} cards")
    else:
        print("no raw/ipr-dsm: the cards go without the surface model's spikes (python -I tools/snapshot.py fetch)")
    read, flown = read_supports(root)
    if read:
        sup = known(sources)
        for c in found:
            one = [q for q in agreed([r for r in read if np.hypot(r["x"] - c["x"], r["y"] - c["y"]) <= MARKS])[1]
                   if not len(sup) or np.min(np.hypot(sup[:, 0] - q[0], sup[:, 1] - q[1])) > ON_KNOWN]
            c["marks"] += [{"x": x, "y": y, "label": LABELS["one"], "color": COLORS["one"]} for x, y in one]
            c["info"] += (f" Two readers looked for them on the photos of {flown}: what both saw is known by now"
                          + (f", {len(one)} that only one saw {'is' if len(one) == 1 else 'are'} marked in green-blue." if one else "; neither saw more."))
    path = os.path.join(root, SET)
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "title": "The overhead line's supports where no source has one",
                   "findings": found}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    tot = sum(ln.length for ln in lines)
    print(f"{', '.join(f'{len(v)} {k}' for k, v in sources.items())} supports known; {len(st)} gaps of {T.GAP:.0f} m and more, "
          f"{sum(r[3] for r in st) / 1000:.1f} km of {tot / 1000:.0f} km of track; {len(found)} cards -> {SET}")


def newest_answers(folder, found):
    """{card ID: the newest answer} of the cards `found` ({ID: card}) in every line's answers."""
    out = {}
    for path in sorted(glob.glob(os.path.join(folder, "line*.json"))):
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == KIND and r.get("id") in found and r.get("v"):
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    return out


def facts_of(card, r, source):
    """{"poles": [...]} or {"walls": [...]} of an answer, or why it is held (a string)."""
    if r["v"] == POLES:
        if not isinstance(r.get("pts"), list):
            return "one point kept (a page without the answer of many points): place them again"
        # (every point taken away: no poles of its own, its removals all the same, #1046)
        return {"poles": [{"id": card["id"], "x": round(float(x), 2), "y": round(float(y), 2), "how": "placed on the map",
                           "source": source} for x, y in r["pts"]],
                "rm": [(float(x), float(y)) for x, y in r.get("rm") or []]}
    if r["v"] == WALLS:
        return {"walls": [{"id": card["id"], "x": card["x"], "y": card["y"], "source": source}]}
    return "unsure" if r["v"] == UNSURE else f"an answer this set does not offer: {r['v']}"


def corrected(new, old, none=()):
    """The poles `new` of an answer, each as `old` (the truth's) has it where that was corrected since: a pole whose
    `poleWas` is the place the answer has (a photo's shift on a raised deck, #1234), or the answer would undo it; those
    at a place of `none` (a mark confirmed and taken out since) left out."""
    gone = {(q["id"], round(q["x"], 1), round(q["y"], 1)) for q in none}
    new = [q for q in new if (q["id"], round(q["x"], 1), round(q["y"], 1)) not in gone]
    was = {(q["id"], *(round(v, 1) for v in q["poleWas"])): q for q in old if q.get("poleWas")}
    return [was.get((q["id"], round(q["x"], 1), round(q["y"], 1)), q) for q in new]


def dedupe(poles, known_src=None, twice=TWICE, on_known=ON_KNOWN):
    """(kept, dropped) of `poles` ([{id, x, y}], in order): one within `twice` m of a pole another card placed and kept
    before it goes (the neighbours' squares overlap on the page's photo); two poles of one card stay, the answer placed
    both. A pole within `on_known` m of a support known (`known_src` {source: (n, 2)}, OSM's left out: a check only) is
    kept with `on`, the source it confirms: the archive's poles of the first layer are lamps and others as often as the
    wire's (#277), so a click on one says it carries the wire, and the build places it once."""
    kept, dropped = [], []
    for q in poles:
        q = {k: v for k, v in q.items() if k != "on"}
        for kind, k in (known_src or {}).items():
            if kind != "osm" and len(k) and np.min(np.hypot(k[:, 0] - q["x"], k[:, 1] - q["y"])) <= on_known:
                q["on"] = kind
                break
        other = next((p for p in kept if p["id"] != q["id"] and np.hypot(p["x"] - q["x"], p["y"] - q["y"]) <= twice), None)
        if other is not None:
            dropped.append((q, f"placed in {other['id']} too"))
            continue
        kept.append(q)
    return kept, dropped


def do_import(root=ROOT, reviews=None, known_src=None):
    """Each card's newest answer into data/truth.json `tractionPoles`, the facts of the cards answered again replaced;
    then a pole placed twice (in two cards) kept once, and one on a support known (`known_src`) marked `on` (dedupe)."""
    from city_stops_review import write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    with open(truth_p, encoding="utf-8") as f:
        sec = json.load(f).get("tractionPoles") or {"note": NOTE, "poles": [], "walls": []}
    with open(os.path.join(root, SET), encoding="utf-8") as f:
        found = {c["id"]: c for c in json.load(f)["findings"]}
    n = 0
    for i, r in sorted(newest_answers(folder, found).items()):
        got = facts_of(found[i], r, f"maintainer, pole review ({SET}), {r.get('d') or r.get('t') or 'undated'} (#{ISSUE})")
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        if "poles" in got:
            got["poles"] = corrected(got["poles"], sec.get("poles", []), sec.get("none", ()))
        for k in ("poles", "walls"):
            sec[k] = [q for q in sec.get(k, []) if q["id"] != i] + got.get(k, [])
        gone = [q for q in sec["poles"] if any(np.hypot(q["x"] - x, q["y"] - y) <= TAKEN for x, y in got.get("rm", []))]
        if gone:
            sec["poles"] = [q for q in sec["poles"] if q not in gone]
        n += 1
        print(f"  {i}: {r['v']}" + (f" ({len(got['poles'])} poles)" if "poles" in got else "")
              + (f", {len(gone)} taken away" if gone else ""))
    for k in ("poles", "walls"):
        sec[k] = sorted(sec.get(k, []), key=lambda q: (q["id"], q["x"], q["y"]))
    sec["poles"], dropped = dedupe(sec["poles"], known_src)
    for q, why in dropped:
        print(f"  left out: {q['id']} ({q['x']}, {q['y']}): {why}")
    on = {}
    for q in sec["poles"]:
        if q.get("on"):
            on[q["on"]] = on.get(q["on"], 0) + 1
    if on:
        print("  on a support known (kept, marked `on`): " + ", ".join(f"{n} the {k}'s" for k, n in on.items()))
    write_section(truth_p, "tractionPoles", {**sec, "note": sec.get("note", NOTE)})
    with open(truth_p, encoding="utf-8") as f:
        readers = json.load(f)["readers"]
    if "tractionPoles" not in readers:   # (the section's reader, tools/test_truth.py)
        write_section(truth_p, "readers", {**readers, "tractionPoles": READER})
    print(f"data/truth.json tractionPoles: {n} answers imported, {len(sec['poles'])} poles, {len(sec['walls'])} windows of wall brackets")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    ap.add_argument("--photo", action="store_true", help="the poles two readers saw on the photos into data/truth.json")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.photo:
        do_photo()
    elif a.imp:
        _, sources, _, _ = load()
        do_import(reviews=a.reviews, known_src={k: v for k, v in sources.items() if k != "placed"})
    else:
        write_set()
    return 0


if __name__ == "__main__":
    sys.exit(main())
