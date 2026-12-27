# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the city's track can be seen (#1407): its rails as the page draws them over the tiles' ground, and its bed
against the street round it.

    python -P -E tools/track_cover.py                    # the counts
    python -P -E tools/track_cover.py --edges 296,284    # those edges alone, each buried sample listed
    python -P -E tools/track_cover.py --out reports/track_cover.json   # every buried sample, the track by style and area

**Reads** the tiles' tracks layer (tools/tile_tracks.py: the rails' points, straight between them as src/tileObjects.js
draws them), the tiles' ground (tools/tile_objects.py CityGround: every ground triangle under a point), and for what
the rails should be, the city's track graph, its top of rail, cross level and cant, and its styles.

**Measures:**
- **a rail under the ground:** every EVERY m along each drawn piece, at each rail head (HALF m either side, its lean,
  RAIL_HEAD over the top of rail), the highest ground triangle within REACH m of it, over it at all (a deck more than
  REACH m over the rails is a bridge over the track). Each is the drawn rail's (`chord`: the rail drawn straight
  between its points lies under its profile, which stands over the ground) or the ground's (`ground`: a triangle over
  the rail's profile too); `junction` where another edge's line lies within JUNCTION m.
- **the bed under the track's line:** every 2 m the highest ground triangle within REACH m of the top of rail: its
  kind (`bed`, `survey`, `terrain`; `none`: a deck, which the decks layer draws), the survey area a bed lies in, and
  the track's style there.
- **rails not drawn:** edges with no piece in any tile's tracks layer.

Main 32a41e4, 2026-12-18: all 2,582 edges have rails. 12,052 of 729,204 rail samples lie under the ground (1.65 %),
by 1 mm to 1.5 m, 4,217 of them at junctions; 12,008 are the chord: the graph's points follow the plan alone, 26 m
apart on a straight, and the profile bends between them (Plzeňská by Bertramka, where the road falls). With the
tracks layer's points where the profile bends (tools/tile_tracks.py edge_points, #1407): 75, the ground over the
rail's profile at 74 (a survey area over the track, a bed at a seam). 93.7 of 364.6 km is embedded track in a road.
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
EVERY = 1.0          # m between a drawn rail's samples
BED_EVERY = 2.0      # m between the track's line's samples (its bed)
HALF = tile_tracks.HALF
RAIL_HEAD = 0.012    # m: the drawn rail over the top of rail (src/heights.js RAIL_HEAD)
REACH = 1.5          # m from the rail head: ground farther off is another level (a bridge over it, a cutting's floor)
JUNCTION = 2.5       # m: another edge's line this near a buried rail sample makes it a junction's
PLACE = 20           # m along an edge: one place of buried samples


def samples(pts, every=BED_EVERY):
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


def drawn_pieces(index, root=ROOT):
    """The rails as the tiles draw them: (edge, m of the first point, x, y, z, tilt arrays) per piece of every tile's
    tracks layer (tools/tile_tracks.py tracks_file)."""
    fields = len(index["layers"]["tracks"]["fields"])
    for t in index["tiles"]:
        if "tracks" not in t:
            continue
        got = tile_file.read(t["name"], "tracks", root)
        if not got:
            continue
        head, buf = got
        A = np.frombuffer(buf, dtype="<f4")
        ox, oy, oz = head["o"]
        v = 0
        for p in head["pieces"]:
            Q = A[v:v + p[1] * fields].reshape(p[1], fields).astype(float)
            v += p[1] * fields
            yield p[0], p[3], Q[:, 0] + ox, Q[:, 1] + oy, Q[:, 2] + oz, Q[:, 3]


def profile(heights, crosslevel, cant, e):
    """f(m array) -> (top of rail, tilt) of edge e from its per-edge files, as tools/tile_tracks.py reads them, or None."""
    z = tile_tracks.heights_of(heights["z"][e])
    if z is None:
        return None
    lean = [(d[k][e], d["step"], d["unit"]) for d, k in ((crosslevel, "crossLevel"), (cant, "cant")) if d[k][e]]

    def f(m):
        top = np.interp(m, np.arange(len(z)) * heights["step"], z)
        c = np.array([sum(tile_tracks.along(v, st, u, q) for v, st, u in lean) for q in m.tolist()]) if lean else np.zeros(len(m))
        return top, -HALF * np.clip(c, -tile_tracks.LEAN_MAX, tile_tracks.LEAN_MAX) / tile_tracks.RAIL_BASE
    return f


def measure(graph, heights, styles, crosslevel, cant, ground, pieces, every=EVERY, only=None):
    """{'buried': [{edge, s, rail, over, kind, area, style, cause, junction, x, y}], 'bed': Counter{(style, area or
    kind): m}, 'samples': rail samples}. `ground`: an object with `levels(xs, ys)` (tools/tile_objects.py CityGround);
    `pieces`: the drawn rails (drawn_pieces)."""
    from scipy.spatial import cKDTree
    buried, bed, n_rails = [], Counter(), 0
    lines, owner = [], []
    for e in range(len(graph["edges"]["a"])):
        pts = track_graph.edge_points(graph, e)
        if len(pts) < 2:
            continue
        s, x, y, _, _ = samples(pts, 1.0)
        lines += list(zip(x.tolist(), y.tolist()))
        owner += [e] * len(s)
        if only and e not in only:
            continue
        f = profile(heights, crosslevel, cant, e)
        if f is None:
            continue
        s, x, y, _, _ = samples(pts, BED_EVERY)
        if not len(s):
            continue
        _, kind, area = highest(ground.levels(x, y), len(s), f(s)[0])
        for k, a, st in zip(kind.tolist(), area.tolist(), style_at(styles["styles"][e], s).tolist()):
            bed[(st, a if k == "bed" else (k or "none"))] += BED_EVERY
    tree, owner = (cKDTree(np.array(lines)), np.array(owner)) if lines else (None, None)
    for e, m0, x, y, z, tilt in pieces:
        if only and e not in only:
            continue
        acc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
        f = profile(heights, crosslevel, cant, e)
        if acc[-1] < 1e-6 or f is None:
            continue
        s = np.arange(every / 2, acc[-1], every)
        j = np.clip(np.searchsorted(acc, s, side="right"), 1, len(x) - 1)
        dx, dy = x[j] - x[j - 1], y[j] - y[j - 1]
        n = np.maximum(np.hypot(dx, dy), 1e-9)
        nx, ny = -dy / n, dx / n
        sx, sy, sz, st = (np.interp(s, acc, v) for v in (x, y, z, tilt))
        top, lean = f(m0 + s)
        style = style_at(styles["styles"][e], m0 + s)
        for side, rail in ((1, "left"), (-1, "right")):
            rx, ry = sx + side * HALF * nx, sy + side * HALF * ny
            head = sz + side * st + RAIL_HEAD
            zg, kind, area = highest(ground.levels(rx, ry), len(s), head)
            true = top + side * lean + RAIL_HEAD
            n_rails += len(s)
            for i in np.nonzero(zg > head)[0].tolist():
                near = {int(owner[q]) for q in tree.query_ball_point((rx[i], ry[i]), JUNCTION)} - {e} if tree is not None else set()
                buried.append({"edge": e, "s": round(float(m0 + s[i]), 1), "rail": rail, "over": round(float(zg[i] - head[i]), 3),
                               "kind": kind[i], "area": area[i], "style": style[i],
                               "cause": "chord" if zg[i] <= true[i] else "ground", "junction": bool(near),
                               "x": round(float(rx[i]), 1), "y": round(float(ry[i]), 1)})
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
                read("city.cant.json"), CityGround(index, ROOT), drawn_pieces(index), a.every, only or None)
    n = len(graph["edges"]["a"])
    drawn = drawn_edges(index)
    missing = [e for e in (sorted(only) if only else range(n)) if e not in drawn]
    total = sum(r["bed"].values())
    print(f"edges {len(only) if only else n}: rails drawn in the tiles for all but {len(missing)}"
          + (f" ({', '.join(map(str, missing[:20]))})" if missing else ""))
    P = places(r["buried"])
    print(f"rails under the ground: {len(r['buried'])} of {r['samples']} rail samples, {len(P)} places"
          + (f", {min(b['over'] for b in r['buried']) * 1000:.0f}-{max(b['over'] for b in r['buried']) * 1000:.0f} mm" if P else ""))
    if r["buried"]:
        by = Counter((b["cause"], "junction" if b["junction"] else "plain") for b in r["buried"])
        print("  by cause (chord: drawn under its own profile; ground: over the profile too): "
              + ", ".join(f"{c} {w} {v}" for (c, w), v in sorted(by.items())))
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
