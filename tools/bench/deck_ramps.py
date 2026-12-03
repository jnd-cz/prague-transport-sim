# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's ramps under a deck's end, in the raster as the readers see it and in the written ground (#996).

    python -P -E tools/bench/deck_ramps.py [--lines 9,17,22,23,37] [--json OUT]

Every ramp tools/ipr_pits.py ramp_scan finds under the survey's decks (the raster as it is, IprDtm(fills=None)),
each class's part with the rule's verdict, and per part of a SHOWN class:
- **left in the raster**: a part the rule cuts whose highest cell, read from the raster as every reader reads it
  (IprDtm with data/ipr.fills.json), still stands RAMP_HIGH or more over the street's own level. 0 once the fills
  are built (tools/ipr_pits.py).
- **shown in the ground**: the written ground (data/lineN.ground.*, tools/ground_at.py file_at) at the part's highest
  cell SHOW or more over the street's own level, per line whose tiles hold it: those the rule cuts (0 after the lines
  are rebuilt on the fills) and those it keeps, by why. Slánská's road under the bridge, line 9 (-8260, -1438), stood
  3.2 m over the survey in the data of 2026-12-02 (snapshot 2026-12-02a), the scan's nine places 1.5-5.8 m (#996).
Exit 1 when a part the rule cuts is left in the raster, or shown in a ground built after the fills file.
"""
import argparse
import json
import os
import sys
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))

SHOWN = ("road", "sidewalk", "tram", "parking")  # the classes the player's tram, cars and walkers use
SHOW = 1.0  # m over the street's own level: shown in the ground


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    import dmr5g
    import ground_at
    import ipr_pits as ip
    from geo import Frame, tile_index
    from ipr_dtm import FILLS, IprDtm
    from street_pits import ground
    survey, _ = ip.areas()
    found = ip.ramp_scan(IprDtm(fills=None), survey, dmr5g.Tiles(fetch=False).sample, log=lambda *a, **k: None)
    parts = [p for p in found if p["class"] in SHOWN]
    cut = [p for p in parts if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    F, read = Frame(), IprDtm()
    if cut:
        z = read.sample(np.array([p["x"] for p in cut]) + F.E0, np.array([p["y"] for p in cut]) + F.N0)
        for p, v in zip(cut, z):
            p["read"] = round(float(v), 2)
    left = [p for p in cut if not p["read"] - p["survey"] < ip.RAMP_HIGH]
    print(f"ramps' parts ({', '.join(SHOWN)}) under a deck's end: {len(parts)}; the rule cuts {len(cut)}; "
          f"left in the raster as read: {len(left)}")
    fills_t = os.path.getmtime(FILLS) if os.path.exists(FILLS) else None
    shown, late = {}, []
    for ln in a.lines.split(","):
        path = os.path.join(ROOT, "data", f"line{ln}.ground.json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            tiles = {(t["e"], t["n"]) for t in json.load(fh)["tiles"]}
        mine = [p for p in parts if tuple(int(v) for v in tile_index(p["x"], p["y"])) in tiles]
        G = ground_at.Ground(ln)
        rows = []
        for p in mine:
            z = float(ground(G, [p["x"]], [p["y"]])[0])
            if z == z and z - p["survey"] >= SHOW:
                rows.append({**{k: p[k] for k in ip.RAMP_META}, "kept": p["kept"], "shown": round(z - p["survey"], 2)})
        shown[ln] = rows
        after = fills_t is not None and os.path.getmtime(path) > fills_t
        if after:
            late += [r for r in rows if r["kept"] is None]
        by = Counter(r["kept"] or "cut by the rule" for r in rows)
        print(f"line {ln}: shown {SHOW} m or more: {len(rows)} ({dict(by)}){'' if after else ' (ground built before the fills)'}")
    every = {(r["x"], r["y"]): r for rows in shown.values() for r in rows}
    by = Counter(r["kept"] or "cut by the rule" for r in every.values())
    print(f"every line, each place once: {len(every)} ({dict(by)})")
    for r in sorted(every.values(), key=lambda r: -r["shown"]):
        print(f"  ({r['x']}, {r['y']}) {r['class']} {r['high']} m over the survey in the raster, shown {r['shown']} m: "
              f"{r['kept'] or 'cut by the rule'}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"left": left, "shown": shown}, fh, ensure_ascii=False, indent=1, default=str)
    return 1 if left or late else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
