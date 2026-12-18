# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the city's track can be seen (#1407): its rails over the tiles' ground, and its bed against the street round it.

    python -P -E tools/track_cover.py                    # the counts
    python -P -E tools/track_cover.py --edges 296,284    # those edges alone, each buried sample listed
    python -P -E tools/track_cover.py --out reports/track_cover.json   # every buried sample, the track by style and area

**Reads** the city's track graph and the per-edge files the tiles' rails are built from (tools/tile_tracks.py: the top
of rail, the cross level and the cant), the styles (data/city.styles.json), the tiles' tracks layer (which edges have
rails) and the tiles' ground (tools/tile_objects.py CityGround: every ground triangle under a point).

**Measures**, every EVERY m along each edge:
- **a rail under the ground:** at each rail head (HALF m either side of the edge's line, leaning as tools/tile_tracks.py
  leans it, RAIL_HEAD over the top of rail as the page draws it), the highest ground triangle within REACH m of it,
  over it by more than TOL m. A deck more than REACH m over the rails is a bridge over the track, not ground on it.
- **the bed under the track's line:** the highest ground triangle within REACH m of the top of rail there: its kind
  (`bed`, `survey`, `terrain`; `none` where there is no ground: a deck, which the decks layer draws), the survey area a
  bed lies in, and the track's style there. Embedded track in a `road` area was drawn in the road's own colour until
  #1407 (src/groundDraw.js STYLE_BED_HEX), and from the cab its rails read as lane lines.
- **rails not drawn:** edges with no piece in any tile's tracks layer.

Main 32a41e4, 2026-12-18: all 2,582 edges have rails. 24 of 364,592 rail samples are under the ground, by 0.6 to
7.3 cm; 11 of them are line 17's at Modřany (#1219). 93.7 of 364.6 km is embedded track in a road area.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402
import tile_tracks  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVERY = 2.0          # m between samples along an edge
HALF = tile_tracks.HALF
RAIL_HEAD = 0.012    # m: the drawn rail over the top of rail (src/heights.js RAIL_HEAD)
REACH = 1.5          # m from the rail head: ground farther off is another level (a bridge over it, a cutting's floor)
TOL = 0.005          # m: ground this far over a rail head buries it
PLACE = 20           # m along an edge: one place of buried samples


def samples(pts, every=EVERY):
    """(s, x, y, nx, ny): points every `every` m along a polyline, from every/4 in, with the unit normal to its left."""
    P = np.asarray(pts, float)
    keep = np.concatenate([[True], np.hypot(*np.diff(P, axis=0).T) > 1e-6])
    P = P[keep]
    if len(P) < 2:
        e = np.zeros(0)
        return e, e, e, e, e
    acc = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    s = np.arange(every / 4, acc[-1] - every / 4, every)
    x, y = np.interp(s, acc, P[:, 0]), np.interp(s, acc, P[:, 1])
    j = np.clip(np.searchsorted(acc, s, side="right"), 1, len(P) - 1)
    d = P[j] - P[j - 1]
    n = np.hypot(d[:, 0], d[:, 1])
    return s, x, y, -d[:, 1] / n, d[:, 0] / n


def highest(levels, n, ref, reach=REACH):
    """Per sample (n of them) the highest ground triangle within `reach` m of its height `ref[i]`: (z, kind, area) arrays,
    -inf and '' where there is none. `levels`: (the sample's index, the height, the kind, the survey area) arrays, as
    tools/tile_objects.py CityGround.levels gives them."""
    P, Z, K, C = levels
    top, kind, area = np.full(n, -np.inf), np.full(n, "", object), np.full(n, "", object)
    ok = np.abs(Z - ref[P]) < reach
    o = np.argsort(Z[ok], kind="stable")    # (the highest assigned last: it stays)
    top[P[ok][o]], kind[P[ok][o]], area[P[ok][o]] = Z[ok][o], K[ok][o], C[ok][o]
    return top, kind, area


def style_at(sections, s):
    """The track's style at each of `s` (m along its edge) from its sections [[s0, s1, style, source]], '-' where none."""
    out = np.full(len(s), "-", object)
    for sec in sections or []:
        out[(s >= sec[0]) & (s <= sec[1])] = sec[2]
    return out


def measure(graph, heights, styles, crosslevel, cant, ground, every=EVERY, only=None):
    """{'buried': [{edge, s, rail, over, kind, area, style, x, y}], 'bed': Counter{(style, area or kind): m},
    'samples': rail samples}. `ground`: an object with `levels(xs, ys)` (tools/tile_objects.py CityGround)."""
    buried, bed, n_rails = [], Counter(), 0
    for e in range(len(graph["edges"]["a"])):
        if only and e not in only:
            continue
        z = tile_tracks.heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        if z is None or len(pts) < 2:
            continue
        s, x, y, nx, ny = samples(pts, every)
        if not len(s):
            continue
        top = np.interp(s, np.arange(len(z)) * heights["step"], z)
        lean = [(d[k][e], d["step"], d["unit"]) for d, k in ((crosslevel, "crossLevel"), (cant, "cant")) if d[k][e]]
        c = np.array([sum(tile_tracks.along(v, st, u, m) for v, st, u in lean) for m in s.tolist()]) if lean else np.zeros(len(s))
        tilt = -HALF * np.clip(c, -tile_tracks.LEAN_MAX, tile_tracks.LEAN_MAX) / tile_tracks.RAIL_BASE
        style = style_at(styles["styles"][e], s)
        _, kind, area = highest(ground.levels(x, y), len(s), top)
        for k, a, st in zip(kind.tolist(), area.tolist(), style.tolist()):
            bed[(st, a if k == "bed" else (k or "none"))] += every
        for side, rail in ((1, "left"), (-1, "right")):
            head = top + side * tilt + RAIL_HEAD
            zg, kind, area = highest(ground.levels(x + side * HALF * nx, y + side * HALF * ny), len(s), head)
            n_rails += len(s)
            for i in np.nonzero(zg - head > TOL)[0].tolist():
                buried.append({"edge": e, "s": round(float(s[i]), 1), "rail": rail, "over": round(float(zg[i] - head[i]), 3),
                               "kind": kind[i], "area": area[i], "style": style[i],
                               "x": round(float(x[i]), 1), "y": round(float(y[i]), 1)})
    return {"buried": buried, "bed": bed, "samples": n_rails}


def places(buried):
    """The buried samples by place (an edge's PLACE m): [(edge, s0, s1, samples, the most over, x, y)], deepest first."""
    by = defaultdict(list)
    for b in buried:
        by[(b["edge"], math.floor(b["s"] / PLACE))].append(b)
    out = [(e, min(b["s"] for b in L), max(b["s"] for b in L), len(L), max(b["over"] for b in L), L[0]["x"], L[0]["y"])
           for (e, _), L in by.items()]
    return sorted(out, key=lambda p: -p[4])


def drawn_edges(index, root=ROOT):
    """The edges with a piece in some tile's tracks layer."""
    out = set()
    for t in index["tiles"]:
        if "tracks" not in t:
            continue
        got = tile_file.read(t["name"], "tracks", root)
        if got:
            out.update(p[0] for p in got[0]["pieces"])
    return out


def table(bed):
    """The track by style (rows) and by the area its bed lies in (columns), km, the larger first."""
    styles = sorted({k[0] for k in bed}, key=lambda st: -sum(v for k, v in bed.items() if k[0] == st))
    areas = sorted({k[1] for k in bed}, key=lambda a: -sum(v for k, v in bed.items() if k[1] == a))
    areas = [a for a in areas if sum(v for k, v in bed.items() if k[1] == a) >= 1000] + ["other"]
    label = {"": "off the survey", "none": "deck"}
    lines = ["| style | " + " | ".join(label.get(a, a) for a in areas) + " | total |", "|---" * (len(areas) + 2) + "|"]
    for st in styles:
        row = {a: bed.get((st, a), 0) for a in areas[:-1]}
        row["other"] = sum(v for k, v in bed.items() if k[0] == st and k[1] not in row)
        lines.append(f"| {'no style' if st == '-' else st} | " + " | ".join(f"{row[a] / 1000:.1f}" if row[a] else "" for a in areas) +
                     f" | {sum(row.values()) / 1000:.1f} |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--edges", default="", help="these edges alone (comma-separated), each buried sample listed")
    ap.add_argument("--every", type=float, default=EVERY, help="m between samples (default %(default)s)")
    ap.add_argument("--out", help="write every buried sample and the track by style and area as JSON")
    a = ap.parse_args(argv)
    from tile_objects import CityGround

    def read(name):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            return json.load(f)
    graph, index = read("city.graph.json"), read("tiles.json")
    only = {int(v) for v in a.edges.split(",") if v}
    r = measure(graph, read("city.heights.json"), read("city.styles.json"), read("city.crosslevel.json"),
                read("city.cant.json"), CityGround(index, ROOT), a.every, only or None)
    n = len(graph["edges"]["a"])
    drawn = drawn_edges(index)
    missing = [e for e in (sorted(only) if only else range(n)) if e not in drawn]
    total = sum(r["bed"].values())
    print(f"edges {len(only) if only else n}: rails drawn in the tiles for all but {len(missing)}"
          + (f" ({', '.join(map(str, missing[:20]))})" if missing else ""))
    P = places(r["buried"])
    print(f"rails under the ground: {len(r['buried'])} of {r['samples']} rail samples, {len(P)} places"
          + (f", {min(b['over'] for b in r['buried']) * 100:.1f}-{max(b['over'] for b in r['buried']) * 100:.1f} cm" if P else ""))
    for e, s0, s1, k, over, x, y in P[: (len(P) if only else 15)]:
        print(f"  edge {e} s {s0:.0f}-{s1:.0f}: {k} samples, up to {over * 100:.1f} cm, at ({x}, {y})")
    print(f"\nthe track by its style and the area its bed lies in, km of {total / 1000:.1f}:")
    print(table(r["bed"]))
    if a.out:
        from atomic import replacing
        with replacing(a.out, encoding="utf-8") as f:
            json.dump({"buried": r["buried"], "samples": r["samples"], "missing": missing,
                       "bed": [[k[0], k[1], round(v, 1)] for k, v in sorted(r["bed"].items())]}, f)
        print(f"\nwritten {a.out}")


if __name__ == "__main__":
    main()
