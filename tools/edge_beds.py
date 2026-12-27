# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bed of every edge of the city's track graph (#715 step 4, stage C): how far the track's style reaches to each
side, every 2 m, as a line's drawn tracks have it (tools/track_beds.py, #547).

    python -P -E tools/edge_beds.py            # writes data/city.beds.json
    python -P -E tools/edge_beds.py --check    # the written file against each built line's `tracks[].bed`

The rule is tools/track_beds.py's, unchanged: each edge is a drawn track with its own styles (data/city.styles.json),
the survey is the city's (data/city.dtm.json), and the tracks beside it are the graph's other edges (a line knows the
tracks within 60 m of its route; the graph knows them all). No route's style reaches in: an edge's styles are its own.

data/city.beds.json: {format, graph, step, bed: [per edge {l, r (cm, left and right as the edge is drawn), meet} or
null]}, a sample every `step` m from the edge's first node, the last at its end.
"""
import argparse
import glob
import json
import math
import os
import re
import sys
import time

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import track_beds  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.beds.json")
FORMAT = 1
STEP = 2.0
FAR = [[9e8, 9e8], [9e8 + 1.0, 9e8]]   # a route no edge is near: every sample takes its edge's own style
NEAR = 0.3   # m in plan: a line's track sample and an edge are one track (--check)


def samples(length, step=STEP):
    """How many samples an edge of this drawn length has: one every `step` m from its first node, and one at its end."""
    return max(1, math.ceil(length / step - 1e-9)) + 1


def as_tracks(g, styles, step=STEP):
    """The graph's edges as a line's drawn tracks for tools/track_beds.py: {path, heights, tracks: [{p, zs, styles}]}.
    `zs` only says how many samples an edge has: one every `step` m and one at its end."""
    tracks = []
    for e in range(len(g["edges"]["a"])):
        p = [[float(x), float(y)] for x, y in track_graph.edge_points(g, e)]
        # (as the heights count them, tools/line_heights.py `along`: from the drawn line's own length. By the
        # graph's length in whole mm an edge of 18.000 m drawn 17.9997 m long had 11 bed samples for its 10
        # heights, and the two city blocks it lies in did not build: 1 edge of 2,582, 2026-12-11)
        n = samples(shapely.LineString(p).length if len(p) > 1 else 0.0, step)
        tracks.append({"p": p, "zs": [0.0] * n, "styles": [[float(a), float(b), s] for a, b, s, *_ in styles[e]]})
    return {"path": FAR, "heights": {"step": step}, "tracks": tracks}


def build(g, styles, dtm, step=STEP, folder=None):
    """{format, graph, step, bed}: tools/track_beds.py's beds of every edge."""
    data = as_tracks(g, styles, step)
    store = None
    if folder:
        import city_cache
        # A nearby track can change the bisector even when its own style is irrelevant.
        store = city_cache.Store(folder, ("edge_beds", "track_beds", "track_styles", "route", "track_graph"),
                                 [step, data["path"], [t["p"] for t in data["tracks"]]])
    b = track_beds.beds(data, dtm, store=store)
    return {"format": FORMAT, "graph": g["build"], "step": step, "bed": [b.get(e) for e in range(len(data["tracks"]))]}


def compare(g, bed, line, step=STEP):
    """A line's drawn tracks' beds against the edges': {samples, both (a bed on each), dl/dr (cm: the edge's less the
    line's, the sides swapped where the line's track runs against the edge), meet (samples whose sides that meet a
    paired track are the same)}. A sample of the line's every `step` m, the edge within NEAR."""
    edges = [shapely.LineString(track_graph.edge_points(g, e)) for e in range(len(g["edges"]["a"]))]
    tree = shapely.STRtree(edges)
    out = {"samples": 0, "both": 0, "d": [], "meet": 0}
    for t in line.get("tracks", []):
        if len(t["p"]) < 2 or not t.get("bed"):
            continue
        tl = shapely.LineString([q[:2] for q in t["p"]])
        n = len(t["bed"]["l"])
        for k in range(n):
            s = min(k * step, tl.length)
            q = tl.interpolate(s)
            j = int(tree.nearest(q))
            if edges[j].distance(q) > NEAR:
                continue
            out["samples"] += 1
            b = bed[j]
            if not b:
                continue
            u = edges[j].project(q)
            i = min(int(round(u / step)), len(b["l"]) - 1)
            if abs(min(i * step, edges[j].length) - u) > step / 2 + 0.01:
                continue
            # (the line's track against the edge's direction: its left is the edge's right)
            a2, b2 = tl.interpolate(min(tl.length, s + 0.5)), edges[j].interpolate(min(edges[j].length, u + 0.5))
            a1, b1 = tl.interpolate(max(0.0, s - 0.5)), edges[j].interpolate(max(0.0, u - 0.5))
            same = (a2.x - a1.x) * (b2.x - b1.x) + (a2.y - a1.y) * (b2.y - b1.y) >= 0
            el, er, em = (b["l"][i], b["r"][i], b["meet"][i]) if same else (b["r"][i], b["l"][i], ((b["meet"][i] & 1) << 1) | (b["meet"][i] >> 1))
            out["both"] += 1
            out["d"] += [el - t["bed"]["l"][k], er - t["bed"]["r"][k]]
            out["meet"] += em == t["bed"]["meet"][k]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="the written file against each built line's tracks' beds")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with open(track_graph.OUT, encoding="utf-8") as f:
        g = json.load(f)
    if a.check:
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
        if doc["graph"] != g["build"]:
            raise SystemExit(f"data/city.beds.json is of graph {doc['graph']}, the graph is {g['build']}: tools/edge_beds.py first")
        print("| line | its bed samples on an edge | with a bed of the edge | sides within 5 cm | within 20 cm | median apart | the same sides meeting a paired track |")
        print("|---|---|---|---|---|---|---|")
        for q in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")), key=lambda q: (len(q), q)):
            m = re.fullmatch(r"line(\d+)\.json", os.path.basename(q))
            if not m:
                continue
            with open(q, encoding="utf-8") as f:
                r = compare(g, doc["bed"], json.load(f), doc["step"])
            d = np.abs(np.array(r["d"])) if r["d"] else np.array([0])
            print(f"| {m.group(1)} | {r['samples']} | {r['both']} | {100 * (d <= 5).mean():.1f} % | {100 * (d <= 20).mean():.1f} % | "
                  f"{np.median(d):.0f} cm | {100 * r['meet'] / max(1, r['both']):.1f} % |")
        return 0
    t0 = time.time()
    with open(os.path.join(ROOT, "data", "city.styles.json"), encoding="utf-8") as f:
        st = json.load(f)
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        dtm = json.load(f)
    for name, doc in (("city.styles.json", st), ("city.dtm.json", dtm)):
        if doc.get("graph") != g["build"]:
            raise SystemExit(f"data/{name} is of graph {doc.get('graph')}, the graph is {g['build']}")
    import city_cache
    out = build(g, st["styles"], dtm, folder=city_cache.directory("track-beds"))
    with replacing(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    beds = [b for b in out["bed"] if b]
    w = np.array([v for b in beds for v in b["l"] + b["r"]])
    meet = sum(bool(v) for b in beds for v in b["meet"])
    print(f"the beds of {len(beds)} of {len(out['bed'])} edges, {sum(len(b['l']) for b in beds)} samples: half width median {np.median(w):.0f} cm "
          f"({np.percentile(w, 5):.0f} to {np.percentile(w, 95):.0f}); {meet} samples meet a paired track; {time.time() - t0:.0f} s -> "
          f"data/city.beds.json ({os.path.getsize(OUT) / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
