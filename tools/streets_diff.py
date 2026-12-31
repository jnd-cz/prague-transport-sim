# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two builds of the city's streets compared by content (#449): which crossings, junctions and approaches went, came or
changed, without the graphs' numbers (a split less numbers every node and edge after it anew).

    python -P -E tools/streets_diff.py OLD/city.roads.json data/city.roads.json [--over] [--json reports/streets-diff.json]

Compared as multisets: a crossing by its kind, control, `touch`, OSM node, track place [edge, mm], xy and the ways of its
road place; a junction by its nodes' places; an approach by its street's way, end, stop place, source, kind and lanes.
The track's edges are the track graph's numbers, so both files must be of one graph (`graph`). `--over` is the check of
the rule for ways over a track's tunnel: every crossing that went is a place of the new file's `over` (its track, within
NEAR m), every such place had one, and none came; exit 1 where one of these fails or a junction or approach changes
(including a stop moving more than 2 mm). Without it the exit is 0 and the lists are for reading.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402

STOP_MM = 2    # rounding the geometry and the distance along it after a split can move a stop by 1 mm on each axis
NEAR = 3000    # mm along the track: a crossing's node and the place its way meets the track (street_graph.py SNAP)


def nodes(R):
    """The road nodes' places [(x, y)] in mm."""
    v = R["nodes"]["xy"]
    return list(zip(v[::2], v[1::2]))


def crossings(R):
    """Counter of the crossings by content."""
    E, at = R["edges"], defaultdict(set)
    for w, a, b in zip(E["way"], E["a"], E["b"]):
        at[a].add(w)
        at[b].add(w)
    out = Counter()
    for c in R["crossings"]:
        r = c.get("road")
        ways = () if r is None else (E["way"][r[0]],) if isinstance(r, list) else tuple(sorted(at[r]))
        out[(c["kind"], c.get("control"), c.get("touch", 0), c["id"], tuple(c.get("track") or ()), tuple(c["xy"]), ways)] += 1
    return out


def junctions(R):
    P = nodes(R)
    return Counter(tuple(sorted(P[n] for n in j)) for j in R["junctions"])


def stop_xy(E, a):
    """Stop position in mm from the delta-coded edge, including a stop upstream of the approach edge."""
    edge, _ = a.get("stopEdge") or (a["edge"], a["dir"])
    p, left = E["xy"][edge], a["stop"]    # distance from the edge's a in either direction
    x, y = p[:2]
    for dx, dy in zip(p[2::2], p[3::2]):
        length = math.hypot(dx, dy)
        if length and left <= length:
            return round(x + dx * left / length), round(y + dy * left / length)
        x, y, left = x + dx, y + dy, left - length
    return x, y


def approaches(R):
    E = R["edges"]
    P = nodes(R)
    return Counter((E["way"][a["edge"]], a["dir"], P[(E["b"] if a["dir"] > 0 else E["a"])[a["edge"]]],
                    a["src"], a["kind"], a["lanes"], stop_xy(E, a))
                   for a in R["approaches"])


def match_rounding(gone, came):
    """After exact matches, pair remaining stops one to one within the tolerance, even across a rounding boundary."""
    by_approach = defaultdict(list)
    for key in came:
        by_approach[key[:-1]].append(key)
    for key in gone:
        for other in by_approach.get(key[:-1], ()):
            if math.dist(key[-1], other[-1]) <= STOP_MM:
                n = min(gone[key], came[other])
                gone[key] -= n
                came[other] -= n
                if not gone[key]:
                    break


def diff(old, new):
    """{what: (gone, came)}, each a sorted list with repeats."""
    if old["graph"] != new["graph"]:
        raise ValueError(f"of two track graphs, {old['graph']} and {new['graph']}: their edges' numbers say nothing of each other")
    out = {}
    for what, f in (("crossings", crossings), ("junctions", junctions), ("approaches", approaches)):
        a, b = f(old), f(new)
        gone, came = a - b, b - a
        if what == "approaches":
            match_rounding(gone, came)
        out[what] = tuple(sorted(c.elements(), key=repr) for c in (gone, came))
    return out


def unexplained(gone, came, over):
    """What the rule for ways over a tunnel does not explain: (crossings gone at no place of `over`, places of `over`
    where none went, crossings that came)."""
    def on(track, c):
        return bool(c) and c[0] == track[0] and abs(c[1] - track[1]) <= NEAR
    lost = [c for c in gone if not any(on(o["track"], c[4]) for o in over)]
    idle = [o for o in over if not any(on(o["track"], c[4]) for c in gone)]
    return lost, idle, came


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--over", action="store_true", help="fail unless exactly the crossings of the new file's `over` went")
    ap.add_argument("--json")
    a = ap.parse_args()
    old, new = (json.load(open(p, encoding="utf-8")) for p in (a.old, a.new))
    try:
        d = diff(old, new)
    except ValueError as e:
        sys.exit(str(e))
    print(f"roads {old['build']} -> {new['build']}, track graph {new['graph']}")
    for what, (gone, came) in d.items():
        kinds = [dict(Counter((c[0] + (" touch" if c[2] else "")) for c in v)) for v in (gone, came)] if what == "crossings" else ["", ""]
        print(f"{what}: {len(old[what])} -> {len(new[what])}, {len(gone)} went {kinds[0] or ''}, {len(came)} came {kinds[1] or ''}")
        for s, v in (("-", gone), ("+", came)):
            for q in v[:200]:
                print(" ", s, *q)
    if a.json:
        with replacing(a.json, "w", encoding="utf-8") as fh:
            json.dump({k: {"gone": g, "came": c} for k, (g, c) in d.items()}, fh, ensure_ascii=False)
    if not a.over:
        return 0
    over = new.get("over", [])
    lost, idle, came = unexplained(*d["crossings"], over)
    tracks = {(o["track"][0], round(o["track"][1], -2)) for o in over}
    same = not any(d["approaches"]) and not any(d["junctions"])
    print(f"over a track's tunnel: {len(over)} places, {len(tracks)} on the tracks; gone at none of them {len(lost)}, places where "
          f"none went {len(idle)}, came {len(came)}; junctions and approaches {'unchanged' if same else 'changed'}")
    for name, v in (("gone at no such place", lost), ("none went at", idle), ("came", came)):
        for q in v:
            print(f"  {name}: {q}")
    return 1 if lost or idle or came or not same else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
