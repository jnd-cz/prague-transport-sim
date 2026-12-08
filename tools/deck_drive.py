# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's car roads and tram tracks driven over the survey's decks every metre, the deck read as the page reads it
(#1018): where a way crumples, steps, tilts or falls through a gap in its deck, ranked by place.

    python -P -E tools/deck_drive.py                         # data/city.dtm.json, the road and track graphs
    python -P -E tools/deck_drive.py --at 1123,197 --radius 150   # one place: every event, its ways
    python -P -E tools/deck_drive.py --out reports/decks/deck-drive.json
    python -P -E tools/deck_drive.py --dtm OTHER/city.dtm.json --heights OTHER/city.heights.json   # another build's

**The deck as the page reads it**: zps_decks.PageDecks (src/terrain.js DtmSurface), the build's own reading; a way
follows the deck nearest the height it came at (PageDecks.follow: src/traffic.js reads the deck nearest its span),
a car road coming onto the deck nearest IPR's surface model where OSM tags its bridge (the highest level-1
deck where the model sees none) and at the ground's height elsewhere; a
tram track reads the deck within 1 m of its rails (data/city.heights.json, PageDecks.at_level).

**What is counted**, per way's run over decks (STEP m samples; the lanes check's limits, tools/bench/lanes.js):
- `step`: the height between two samples off the grade either side by more than STEP_Z;
- `steep`: a car road's grade over GRADE across 2 m (a track's grade is its rails', not its deck's);
- `off`: a track's deck more than OFF from its rails (the rails stand out of it or lie buried);
- `rails` (no event: metres of track): the deck at the track's axis more than RAIL_OVER over top of rail (the rails
  buried: the drawn rail head stands 1.2 cm over it, src/heights.js RAIL_HEAD), more than RAIL_OVER under it (the rails
  stand out), and each over RAIL_DEEP; the places over are listed (#1134);
- `tilt`: the deck across the way (half its width less 0.5 m each side) over ROLL;
- `gap`: a sample with no deck between two on a deck within GAP_SPAN m, the ground more than GAP_DROP under them (the
  car or the tram falls through), and a side of the way with no deck where its middle has one, the ground as far down
  (the deck narrower than the way over a structure);
- `kink`: a car road's grade changing by more than KINK in a metre.
Events within CLUSTER m are one place; a place lists its ways (OSM's way of the road graph, the track graph's edge),
whether a tram track crosses its decks, and the decks (areas) under it.

Writes the places as JSON (--out); prints the places ranked by events. Stdlib, numpy, shapely; IPR's terrain for the
ground under a gap (bench/deck_planes._ground)."""
import argparse
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEP = 1.0        # m between a way's samples
STEP_Z = 0.15     # m off the grade either side between two samples: a step (tools/bench/lanes.js STEP_Z)
GRADE = 0.12      # a car's grade (lanes.js GRADE)
OFF = 0.10        # m between a track's deck and its rails (on a real 6.2 % at Libeň the deck wobbles 8 cm round them)
RAIL_OVER = 0.02  # m a deck over (or under) top of rail at the track's axis: counted in metres of track (`rails`)
RAIL_DEEP = 0.05  # m: the deeper count of the same
ROLL = 0.08       # the deck across a way (lanes.js ROLL)
KINK = 0.08       # grade change in a metre (lanes.js)
GAP_SPAN = 10.0   # m: a gap between two samples on a deck at most this long is a hole in it, not its end
GAP_DROP = 2.5    # m of ground under the deck: a structure, the way falls through a gap
LANE_W = 3.25     # m a lane where the graph has no width
TRACK_HW = 1.6    # m either side of a track's axis its decks carry (the tram's body, 2.5 m wide, and the rails)
CLUSTER = 30.0    # m: events this near are one place
MM = 1000.0


def decode(flat):
    """A graph's `xy`: the first point in mm, the rest as steps in mm (tools/track_graph.py edge_points)."""
    a = np.asarray(flat, float).reshape(-1, 2)
    return np.cumsum(a, axis=0) / MM


def drive(decks, xy, hw, ground, grade_max, kind, way, raised=None, level=None, surface=None, rails=None):
    """One way over the decks: its events as dicts (x, y, kind of event, value, the way, the deck's area), and the
    metres driven on a deck. raised(s) -> bool per sample: the way on a structure there (OSM's bridge, the track
    graph's structure spans), where it comes onto the highest level-1 deck; elsewhere it comes on at the ground's
    height (a street under a bridge stays under it). level(s) -> heights: the way's own (a track's rails), the deck
    within zps_decks.TRAM_JOIN of it. rails (a dict, a track's): the metres its deck stands over and under its rails
    are added to it (`over`, `under`, `over_deep`, `under_deep`, `worst`), each sample over to its `at`."""
    P = np.asarray(xy, float)
    seg = np.hypot(*np.diff(P, axis=0).T)
    cum = np.r_[0, np.cumsum(seg)]
    if cum[-1] < 2 * STEP:
        return [], 0.0
    s = np.r_[np.arange(0, cum[-1], STEP), cum[-1]]
    x, y = np.interp(s, cum, P[:, 0]), np.interp(s, cum, P[:, 1])
    dx, dy = np.gradient(x), np.gradient(y)
    n = np.hypot(dx, dy) + 1e-9
    nx, ny = -dy / n, dx / n
    if decks.tree is None or not len(decks.tree.query(__import__("shapely").LineString(np.column_stack([x, y])))):
        return [], 0.0
    side = max(hw - 0.5, 0.5)
    lc = decks.candidates(x + nx * side, y + ny * side)
    rc = decks.candidates(x - nx * side, y - ny * side)
    g = np.asarray(ground(x, y), float)
    lev = level(s) if level is not None else None
    if lev is not None:
        z, dk, _ = decks.at_level(x, y, lev)
    else:
        sf = np.asarray(surface(x, y), float) if surface is not None else None
        z, dk, _ = decks.follow(x, y, g, raised(s) if raised is not None else np.zeros(len(s), bool), sf)
    on = np.isfinite(z)
    ev = []
    if rails is not None and lev is not None:
        d = np.where(on, z - lev, 0.0)
        for key, m in (("over", d > RAIL_OVER), ("under", d < -RAIL_OVER), ("over_deep", d > RAIL_DEEP),
                       ("under_deep", d < -RAIL_DEEP)):
            rails[key] = rails.get(key, 0.0) + float(m.sum()) * STEP
        rails["worst"] = max(rails.get("worst", 0.0), float(d.max(initial=0.0)))
        rails.setdefault("at", []).extend(
            {"x": round(float(x[i]), 1), "y": round(float(y[i]), 1), "v": round(float(d[i]), 3), "way": way,
             "area": decks.ids[dk[i]]} for i in np.flatnonzero(d > RAIL_OVER))

    def add(i, what, v):
        ev.append({"x": round(float(x[i]), 1), "y": round(float(y[i]), 1), "kind": kind, "what": what,
                   "v": round(float(v), 3), "way": way, "area": decks.ids[dk[i]] if dk[i] >= 0 else None})
    # (gaps: a hole between two samples on a deck, the ground far under them)
    idx = np.flatnonzero(on)
    for a, b in zip(idx[:-1], idx[1:]):
        if b - a > 1 and s[b] - s[a] <= GAP_SPAN:
            m = (a + b) // 2
            zm = z[a] + (z[b] - z[a]) * (s[m] - s[a]) / (s[b] - s[a])
            if np.isfinite(g[m]) and zm - g[m] > GAP_DROP:
                dk[m] = dk[a]
                add(m, "gap", s[b] - s[a])
    for i in range(1, len(s) - 1):
        if not (on[i - 1] and on[i] and on[i + 1]):
            continue
        gr = (z[i + 1] - z[i - 1]) / (s[i + 1] - s[i - 1])
        if lev is None and abs(gr) > grade_max:
            add(i, "steep", gr)
        if lev is not None and abs(z[i] - lev[i]) > OFF:
            add(i, "off", z[i] - lev[i])
        if i >= 2 and i + 2 < len(s) and on[i - 2] and on[i + 2]:
            d0, d1, d2 = z[i] - z[i - 1], z[i + 1] - z[i], z[i + 2] - z[i + 1]
            if abs(d1 - (d0 + d2) / 2) > STEP_Z:
                add(i, "step", d1)
            if lev is None and abs((d2 - d0) / 2) > KINK:
                add(i, "kink", (d2 - d0) / 2)
        # (across: each side's deck nearest the middle's height; none on a side over the ground's drop: the deck
        # narrower than the way)
        zs = []
        for c in (lc[i], rc[i]):
            jj, zz = decks.pick(c, z[i])
            zs.append(zz)
        if zs[0] is not None and zs[1] is not None:
            roll = (zs[0] - zs[1]) / (2 * side)
            if abs(roll) > ROLL:
                add(i, "tilt", roll)
        elif zs[0] is None or zs[1] is None:
            if np.isfinite(g[i]) and z[i] - g[i] > GAP_DROP:
                add(i, "edge", z[i] - g[i])
    return ev, float((on.sum()) * STEP)


def places(events, lines=None):
    """Events within CLUSTER m as places (single linkage on a CLUSTER grid), the most events first."""
    if not events:
        return []
    xy = np.array([[e["x"], e["y"]] for e in events])
    parent = list(range(len(events)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cell = {}
    for i, (px, py) in enumerate(xy):
        cell.setdefault((int(px // CLUSTER), int(py // CLUSTER)), []).append(i)
    for (cx, cy), mem in cell.items():
        near = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in cell.get((cx + dx, cy + dy), ())]
        for i in mem:
            for j in near:
                if j > i and math.hypot(*(xy[i] - xy[j])) <= CLUSTER:
                    parent[root(i)] = root(j)
    groups = {}
    for i in range(len(events)):
        groups.setdefault(root(i), []).append(events[i])
    out = []
    for evs in groups.values():
        c = np.mean([[e["x"], e["y"]] for e in evs], axis=0)
        count = {}
        for e in evs:
            k = f"{e['kind']} {e['what']}"
            count[k] = count.get(k, 0) + 1
        out.append({"x": round(float(c[0]), 1), "y": round(float(c[1]), 1), "events": len(evs), "count": count,
                    "car": sorted({e["way"] for e in evs if e["kind"] == "car"}),
                    "tram": sorted({e["way"] for e in evs if e["kind"] == "tram"}),
                    "areas": sorted({e["area"] for e in evs if e["area"] is not None}),
                    "worst": {w: max((abs(e["v"]) for e in evs if e["what"] == w), default=None)
                              for w in ("steep", "step", "tilt", "kink", "gap", "edge", "off", "over")
                              if any(e["what"] == w for e in evs)},
                    "lines": [ln for ln, box in (lines or {}).items()
                              if box[0] <= c[0] <= box[2] and box[1] <= c[1] <= box[3]]})
    out.sort(key=lambda p: -p["events"])
    return out


def line_boxes():
    """Each line's decks' extent (its dtm file's level-1+ areas), for the places' `lines`."""
    out = {}
    for ln in ("9", "17", "22", "23", "37"):
        p = os.path.join(ROOT, "data", f"line{ln}.dtm.json")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            r = np.array([q[:2] for a in json.load(f)["areas"] for q in a["r"]], float)
        out[ln] = [float(r[:, 0].min()), float(r[:, 1].min()), float(r[:, 0].max()), float(r[:, 1].max())]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dtm", default=os.path.join(ROOT, "data", "city.dtm.json"))
    ap.add_argument("--heights", default=os.path.join(ROOT, "data", "city.heights.json"),
                    help="the tracks' heights (another build's, to drive its rails)")
    ap.add_argument("--at", help="x,y: only the ways within --radius of it")
    ap.add_argument("--radius", type=float, default=150.0)
    ap.add_argument("--out")
    ap.add_argument("--top", type=int, default=40)
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
    import deck_planes as dp
    from geo import Frame
    ground = dp._ground()
    from ipr_dsm import IprDsm
    dsm, F0 = IprDsm(), Frame()

    def surf(x, y):
        return np.asarray(dsm.sample(*F0.to_jtsk(x, y)), float) - 0.13
    with open(a.dtm, encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    import zps_decks
    decks = zps_decks.PageDecks(areas)
    with open(os.path.join(ROOT, "data", "city.roads.json"), encoding="utf-8") as f:
        R = json.load(f)["edges"]
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        G = json.load(f)["edges"]
    with open(a.heights, encoding="utf-8") as f:
        H = json.load(f)
    heights, hstep = H["z"], float(H["step"])
    at = [float(v) for v in a.at.split(",")] if a.at else None

    def near(P):
        return at is None or np.min(np.hypot(P[:, 0] - at[0], P[:, 1] - at[1])) <= a.radius
    events, driven, rails = [], {"car": 0.0, "tram": 0.0}, {}
    for i in range(len(R["a"])):
        if not R["car"][i]:
            continue
        P = decode(R["xy"][i])
        if not near(P):
            continue
        ln = R["lanes"][i]
        lanes = (ln[0] + ln[1]) or (1 if R["oneway"][i] else 2)
        lv = R["level"][i]
        if lv < 0:
            continue
        ev, m = drive(decks, P, lanes * LANE_W / 2, ground, GRADE, "car", int(R["way"][i]),
                      (lambda s: np.ones(len(s), bool)) if lv > 0 else None, surface=surf)
        events += ev
        driven["car"] += m
    for i in range(len(G["a"])):
        P = decode(G["xy"][i])
        if not near(P):
            continue
        zh = np.asarray(heights[i], float) / MM
        ev, m = drive(decks, P, TRACK_HW, ground, GRADE, "tram", i,
                      level=lambda s, zh=zh: np.interp(s, np.arange(len(zh)) * hstep, zh), rails=rails)
        events += ev
        driven["tram"] += m
    pl = places(events, line_boxes())
    F = Frame()
    for p in pl:
        lat, lon = F.ll(p["x"], p["y"])
        p["ll"] = [round(float(lat), 5), round(float(lon), 5)]
    print(f"driven over decks: cars {driven['car'] / 1000:.1f} km, trams {driven['tram'] / 1000:.1f} km; "
          f"{len(events)} events at {len(pl)} places ({sum(1 for p in pl if p['tram'])} with a tram track)")
    tot = {}
    for e in events:
        k = f"{e['kind']} {e['what']}"
        tot[k] = tot.get(k, 0) + 1
    print("   " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())))
    over = places([{**e, "kind": "tram", "what": "over"} for e in rails.get("at", [])])
    print(f"   rails: the deck more than {RAIL_OVER * 100:.0f} cm over top of rail {rails.get('over', 0):.0f} m "
          f"(over {RAIL_DEEP * 100:.0f} cm {rails.get('over_deep', 0):.0f} m, worst {rails.get('worst', 0) * 100:.0f} cm) "
          f"at {len(over)} places, more than {RAIL_OVER * 100:.0f} cm under {rails.get('under', 0):.0f} m "
          f"(over {RAIL_DEEP * 100:.0f} cm {rails.get('under_deep', 0):.0f} m)")
    for p in over[:a.top]:
        print(f"      over ({p['x']:.0f}, {p['y']:.0f}): {p['events']} m, worst {p['worst'].get('over', 0) * 100:.0f} cm, "
              f"tram edges {p['tram'][:4]}, areas {p['areas'][:4]}")
    for p in pl[:a.top]:
        print(f"({p['x']:.0f}, {p['y']:.0f}) {p['ll'][0]} N {p['ll'][1]} E lines {','.join(p['lines']) or '-'}: "
              f"{p['events']} events {p['count']}; worst {p['worst']}; ways {p['car'][:6]}"
              + (f", tram edges {p['tram'][:4]}" if p["tram"] else ""))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"driven": driven, "places": pl, "events": events, "rails": {**rails, "places": over}}, f,
                      ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
