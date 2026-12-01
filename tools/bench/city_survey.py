# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's survey against each line's own (#715 step 4): data/city.dtm.json (tools/dtm.py --city, round every track
of the graph at once) against data/lineN.dtm.json (round one line).

    python -I tools/bench/city_survey.py                 # the table
    python -I tools/bench/city_survey.py --list 20       # and the largest differences, each with its place
    python -P -E tools/bench/city_survey.py --neighbours # and whether the areas that differ lie beside one the line lacked

An area is the same one in both when its class, level and outline in plan agree. Per line: its areas, how many the
city has the same (heights, holes and kerbs too), how many with other heights (areas, vertices, the largest in
metres), how many with other holes or kerbs only, and how many the city has not with that outline (by class).
A line reads the survey 80 m round its own route; the city round every track, so an area at a line's edge has
neighbours in the city's run that the line's lacked: the kerbs, the decks and the outlines' corrections read an
area's neighbours. `--neighbours` counts it: of a line's areas that are the same and of those that differ, how many
have an area of the city's within NEAR m that the line's file lacks.
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NEAR = 3.0  # m: an area this near is a neighbour (the kerbs' walls lie within 3 m of an outline, tools/dtm.py)


def key(a):
    return (a["c"], a["l"], tuple((p[0], p[1]) for p in a["r"]))


def compare(mine, by):
    """A line's areas against the city's by outline: {same, heights: [(largest m, vertices, area)], other, missing: {class: n}}."""
    out = {"same": 0, "heights": [], "other": 0, "missing": {}}
    for a in mine:
        b = by.get(key(a))
        if b is None:
            out["missing"][a["c"]] = out["missing"].get(a["c"], 0) + 1
        elif a == b:
            out["same"] += 1
        else:
            d = [abs((p[2] or 0) - (q[2] or 0)) for p, q in zip(a["r"], b["r"]) if p[2] != q[2]]
            d += [abs((p[2] or 0) - (q[2] or 0)) for h, g in zip(a.get("h", []), b.get("h", [])) if len(h) == len(g)
                  for p, q in zip(h, g) if p[2] != q[2]]
            if d:
                out["heights"].append((max(d), len(d), a))
            else:
                out["other"] += 1
    return out


def beside(mine, city, by):
    """{same: [areas, beside an area the line lacked], differ: [...]} for a line's areas `mine` against the city's."""
    import shapely
    from shapely.geometry import Polygon

    def poly(a):
        p = Polygon([q[:2] for q in a["r"]]) if len(a["r"]) >= 3 else Polygon()
        return p if p.is_valid else p.buffer(0)

    have = {key(a) for a in mine}
    mp = [poly(a) for a in mine]
    mtree = shapely.STRtree(mp)
    extra = []
    for a in city:
        if key(a) in have:
            continue
        p = poly(a)
        # (the city's version of an area the line has with another outline is not a neighbour the line lacked)
        if not any(mine[int(k)]["c"] == a["c"] and mine[int(k)]["l"] == a["l"]
                   and mp[int(k)].intersection(p).area > 0.5 * min(p.area, mp[int(k)].area)
                   for k in mtree.query(p, predicate="intersects")):
            extra.append(p)
    tree = shapely.STRtree(extra)
    out = {"same": [0, 0], "differ": [0, 0]}
    for a, p in zip(mine, mp):
        n = out["same" if by.get(key(a)) == a else "differ"]
        n[0] += 1
        n[1] += len(tree.query(p, predicate="dwithin", distance=NEAR)) > 0
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", type=int, default=0, help="the N largest height differences, with their places")
    ap.add_argument("--neighbours", action="store_true",
                    help="whether the areas that differ lie beside one the line lacked (needs shapely: -P -E)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with open(os.path.join(ROOT, "data", "city.dtm.json"), encoding="utf-8") as f:
        city = json.load(f)
    by = {}
    for a in city["areas"]:
        by.setdefault(key(a), a)
    print(f"the city's survey: {len(city['areas'])} areas, {len(city.get('shelters') or [])} shelters")
    print("| line | areas | the same | other heights: areas, vertices, largest m | other holes or kerbs | not the city's outline |")
    print("|---|---|---|---|---|---|")
    worst, near = [], []
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "line*.dtm.json")), key=lambda p: (len(p), p)):
        m = re.fullmatch(r"line(\d+)\.dtm\.json", os.path.basename(path))
        if not m:
            continue
        with open(path, encoding="utf-8") as f:
            mine = json.load(f)["areas"]
        r = compare(mine, by)
        h = r["heights"]
        miss = ", ".join(f"{k} {v}" for k, v in sorted(r["missing"].items(), key=lambda kv: -kv[1]))
        print(f"| {m.group(1)} | {len(mine)} | {r['same']} ({100 * r['same'] / max(1, len(mine)):.1f} %) | {len(h)}, {sum(n for _, n, _ in h)}, "
              f"{max((d for d, _, _ in h), default=0):.2f} | {r['other']} | {sum(r['missing'].values())}{': ' + miss if miss else ''} |")
        worst += [(d, n, m.group(1), a) for d, n, a in h]
        if args.neighbours:
            near.append((m.group(1), beside(mine, city["areas"], by)))
    bands = {}
    for d, *_ in worst:
        b = "to 0.05 m" if d <= 0.05 else "to 0.3 m" if d <= 0.3 else "to 1 m" if d <= 1 else "over 1 m"
        bands[b] = bands.get(b, 0) + 1
    print("areas with other heights, by their largest:", ", ".join(f"{k} {bands[k]}" for k in ("to 0.05 m", "to 0.3 m", "to 1 m", "over 1 m") if k in bands))
    for d, n, ln, a in sorted(worst, key=lambda w: -w[0])[:args.list]:
        print(f"  line {ln}: {a['c']} level {a['l']} at ({a['r'][0][0]:.1f}, {a['r'][0][1]:.1f}): {n} vertices, up to {d:.2f} m")
    if near:
        print(f"| line | the same: beside an area the line lacked (within {NEAR:.0f} m) | differ: beside one |\n|---|---|---|")
        for ln, r in near:
            (s, sb), (d, db) = r["same"], r["differ"]
            print(f"| {ln} | {sb} of {s} ({100 * sb / max(1, s):.1f} %) | {db} of {d} ({100 * db / max(1, d):.1f} %) |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
