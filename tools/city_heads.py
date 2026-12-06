# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's signal heads where they stand (#1035), step 1: the tram heads, each tied to the crossings it guards and
to the pole it stands on.

    python -P -E tools/city_heads.py            # data/city.heads.json
    python -P -E tools/city_heads.py --stats    # the counts per line and for the city; writes nothing
    python -P -E tools/city_heads.py --review   # reports/review/tram-heads.json: the review set by rule and sample
    python -P -E tools/city_heads.py --import   # its answers into data/truth.json tramSignals (`pole`, `head`)

**A tram head** is a signal of data/city.placement.json in use (not `drop`), at its place `at` [edge, m] and `dir` on
the track graph, keyed as tools/signal_review.py keys it (`{OSM node}@{edge}{+|-}`), so the maintainer's word on it
(data/truth.json `tramSignals`) is one record whichever review gave it. Each record holds:
- `guards`: the crossings it guards, the track's crossings of data/city.roads.json (#16: one record a crossing, for
  trams, cars and walkers) from `at` on along every route of the timetable through it, to GUARD_PAST m past the
  junction's middle (the placement's `cross`): [crossing index, m ahead of `at`]; where no route passes, along its
  own edge;
- `pole` [x, y] where its head stands, and `poleSrc` what put it there, in this order of trust (the issue's):
  `fact` the maintainer's placed pole (tramSignals `pole`), `survey` the archive survey's signal point on the tram's
  side (data/city.features.json kinds SURVEY), `catenary` a traction pole there (heads hang on them: a heuristic),
  null none found; `side` 1 right of the way the tram runs, -1 left; `off` [m along from `at`, m out from the track].

**The window** a head's pole is looked for in: ALONG m from `at` the way the tram runs, SIDE m out, the right side
first. Measured on main's data (2026-12-06, 664 heads in use): the survey's nearest signal point lies 2-10 m past `at`
for 379 of the 568 with one within 20 m, and 1.5-6 m out on the right for 320 (the head's pole at the kerb or
platform); 72 lie over 6 m out on the left. The window is a heuristic standing in for the head's own record until the
review set (`--review`, by rule and sample, tools/review_rule.py) has calibrated it.
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.heads.json")
FORMAT = 1
SURVEY = ("signal", "light_signal", "signal_on_building")    # the archive survey's points of a signal (tools/features.py)
POLES = ("catenary_pole",)    # the poles a head may hang on where the survey has no signal point
ALONG = (-5.0, 15.0)    # m from `at` the way the tram runs where its head's pole is looked for
SIDE = (1.0, 8.0)       # m out from the track's centre, each side
GUARD_PAST = 25.0       # m past the junction's middle (`cross`) a head guards the crossings to
GUARD_NONE = 40.0       # m on along its own edge a head with no `cross` guards
LINES = ("9", "17", "22", "23", "37")
ISSUE, LINE, SET, KIND = 1035, "17", "tram-heads.json", "tram head pole"


def key(rec):
    """A head's identity: its OSM node, edge and way (tools/signal_review.py key)."""
    return f"{rec['id'].split('/')[-1]}@{rec['at'][0]}{'+' if rec['dir'] > 0 else '-'}"


def points(feat, kinds):
    """The feature file's points of `kinds`: (array of [x, y], [(kind, id)])."""
    xy, ids = [], []
    for g in feat["groups"]:
        if g["kind"] not in kinds:
            continue
        v = g["xy"]
        for k, i in enumerate(g["id"]):
            xy.append((v[2 * k], v[2 * k + 1]))
            ids.append((g["kind"], i))
    return np.asarray(xy, float).reshape(-1, 2), ids


def pole_of(x, y, hx, hy, P, ids, tree):
    """The point of P in the window round the head at (x, y) running (hx, hy): (index, along, out, side) or None: the
    right side's nearest first, then the left's."""
    if tree is None:
        return None
    idx = tree.query(shapely.Point(x, y), predicate="dwithin", distance=math.hypot(max(map(abs, ALONG)), SIDE[1]))
    best = {1: None, -1: None}
    for i in idx.tolist():
        dx, dy = P[i][0] - x, P[i][1] - y
        along, lat = dx * hx + dy * hy, dx * hy - dy * hx    # (lat + to the right of the way the tram runs)
        side = 1 if lat > 0 else -1
        if ALONG[0] <= along <= ALONG[1] and SIDE[0] <= abs(lat) <= SIDE[1]:
            d = math.hypot(along, lat)
            if best[side] is None or d < best[side][0]:
                best[side] = (d, i, along, abs(lat), side)
    got = best[1] or best[-1]
    return got[1:] if got else None


def guarded(rec, net, routes_on, crossings_on):
    """The crossings head `rec` guards: {crossing index: m ahead of `at`}."""
    e0, m0 = rec["at"]
    d0 = rec["dir"]
    ce, cm = rec.get("cross") or (None, None)
    out = {}
    walks = routes_on.get((e0, d0)) or [[(e0, d0, 0.0 if d0 > 0 else net.length[e0], net.length[e0] if d0 > 0 else 0.0)]]
    for pieces in walks[:12]:
        s, limit, started = 0.0, None, False
        for e, d, f, t in pieces:
            if not started:
                if e != e0 or d != d0:
                    continue
                started, f = True, m0
            lo, hi = min(f, t), max(f, t)
            if limit is None and e == ce and lo - 0.5 <= cm <= hi + 0.5:    # (the junction's middle on this piece)
                limit = s + abs(cm - f) + GUARD_PAST
            for m, ci in crossings_on.get(e, ()):
                if lo <= m <= hi:
                    ahead = s + abs(m - f)
                    if limit is None or ahead <= limit:
                        out[ci] = min(out.get(ci, ahead), ahead)
            s += hi - lo
            if limit is None and s > GUARD_NONE + 100 or limit is not None and s > limit:
                break
        if limit is None:    # (no `cross` met: the crossings within GUARD_NONE m)
            out = {ci: a for ci, a in out.items() if a <= GUARD_NONE}
    return out


def build(root=ROOT, log=print):
    import city_placement as cp
    t0 = time.time()
    load = lambda f: json.load(open(os.path.join(root, "data", f), encoding="utf-8"))  # noqa: E731
    g, place, feat, roads, routes = (load(f) for f in ("city.graph.json", "city.placement.json", "city.features.json",
                                                       "city.roads.json", "city.routes.json"))
    for name, d in (("city.placement.json", place), ("city.roads.json", roads), ("city.features.json", feat)):
        if d.get("graph") != g["build"]:
            raise SystemExit(f"city_heads: {name} is of graph {d.get('graph')}, the graph is {g['build']}")
    truth = load("truth.json")
    net = cp.Net(g)
    facts = {f["id"]: f for f in truth.get("tramSignals", {}).get("facts", [])}
    S, S_ids = points(feat, SURVEY)
    C, C_ids = points(feat, POLES)
    S_tree = shapely.STRtree(shapely.points(S)) if len(S) else None
    C_tree = shapely.STRtree(shapely.points(C)) if len(C) else None
    crossings_on = defaultdict(list)
    for ci, c in enumerate(roads["crossings"]):
        if c.get("track"):
            crossings_on[c["track"][0]].append((c["track"][1] / 1000.0, ci))
    routes_on = defaultdict(list)
    for r in routes["routes"]:
        P = [(int(e), int(d), float(f), float(t)) for e, d, f, t in r.get("edges", ())]
        for e, d, _, _ in P:
            if len(routes_on[(e, d)]) < 12 and P not in routes_on[(e, d)]:
                routes_on[(e, d)].append(P)
    heads = []
    for rec in place["signals"]:
        if rec.get("drop"):
            continue
        k = key(rec)
        e, m = rec["at"]
        d = rec["dir"]
        x, y = net.at(e, m)
        hx, hy = net.heading(e, m)
        hx, hy = hx * d, hy * d
        h = {"id": k, "osm": rec["id"], "kind": "tram", "at": rec["at"], "dir": d, "rule": rec.get("rule"),
             "guards": sorted([ci, round(a, 1)] for ci, a in guarded(rec, net, routes_on, crossings_on).items())}
        f = facts.get(k)
        if f and f.get("pole"):
            px, py = f["pole"]
            dx, dy = px - x, py - y
            h.update(pole=[px, py], poleSrc="fact", side=1 if dx * hy - dy * hx > 0 else -1,
                     off=[round(dx * hx + dy * hy, 2), round(abs(dx * hy - dy * hx), 2)])
        else:
            for src, P, ids, tree in (("survey", S, S_ids, S_tree), ("catenary", C, C_ids, C_tree)):
                got = pole_of(x, y, hx, hy, P, ids, tree)
                if got:
                    i, along, lat, side = got
                    h.update(pole=[round(float(P[i][0]), 2), round(float(P[i][1]), 2)], poleSrc=src,
                             poleId=str(ids[i][1]), poleKind=ids[i][0], side=side, off=[round(along, 2), round(lat, 2)])
                    break
            else:
                h.update(pole=None, poleSrc=None)
        heads.append(h)
    log(f"{len(heads)} tram heads ({time.time() - t0:.0f} s)")
    return {"heads": heads, "graph": g["build"], "roads": roads.get("build"), "placement": place.get("build"),
            "routes": routes["routes"], "crossings": roads["crossings"], "net": net}


def line_of(res):
    """{head id: set of the five lines whose routes pass its place}."""
    on = defaultdict(set)
    for r in res["routes"]:
        ln = str(r.get("route"))
        if ln in LINES:
            for e, d, *_ in r.get("edges", ()):
                on[(int(e), int(d))].add(ln)
    return {h["id"]: on.get((h["at"][0], h["dir"]), set()) for h in res["heads"]}


def stats(res):
    """Per line and for the city: heads, their poles by source, those guarding a crossing and by its kind."""
    lines = line_of(res)
    rows = []
    for ln in ("all",) + LINES:
        hs = [h for h in res["heads"] if ln == "all" or ln in lines[h["id"]]]
        src = Counter(h["poleSrc"] or "none" for h in hs)
        kinds = Counter(res["crossings"][ci]["kind"] for h in hs for ci, _ in h["guards"][:1])
        rows.append({"line": ln, "heads": len(hs), "pole: fact": src.get("fact", 0), "survey's signal": src.get("survey", 0),
                     "catenary pole": src.get("catenary", 0), "none": src.get("none", 0),
                     "guard a crossing": sum(1 for h in hs if h["guards"]),
                     "first: road / footway": f"{kinds.get('level', 0)} / {kinds.get('tram', 0)}",
                     "guard none": sum(1 for h in hs if not h["guards"])})
    return rows


def table(rows):
    keys = list(rows[0])
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    out += ["| " + " | ".join(f"{r[k]:,}" if isinstance(r[k], int) else str(r[k]) for k in keys) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------- the review set (by rule and sample, #729)
RIGHT = "right: the head stands at the yellow mark"
ELSE = "elsewhere: click where the head stands"
NONE_HERE = "no head here"
UNSURE = "unsure"
CLASSES = {    # class: its rule
    "survey": "the head stands on the survey's signal point nearest it on the tram's side, 5 m before its place to 15 m "
              "past, 1-8 m out (the right side first)",
    "catenary": "with no survey signal point there, the head hangs on the traction pole nearest it in that window",
    "none": "with neither there, the head stands on a pole of its own in that window, which no source has",
}
NOTE_POLE = ("`pole`: where the head itself stands, placed on the map or the mark the answer confirmed (tools/city_heads.py "
             "--import, #1035; `class` pole:<the rule's class>, `kept` whether the answer kept its rule).")


def verdicts(truth):
    """{head id: whether the answer kept its class's rule} of the facts this set wrote."""
    return {f["id"]: f.get("kept") for f in truth.get("tramSignals", {}).get("facts", [])
            if str(f.get("class", "")).startswith("pole:")}


def card(res, h, cls, n):
    net = res["net"]
    e, m = h["at"]
    d = h["dir"]
    x, y = net.at(e, m)
    hx, hy = net.heading(e, m)
    hx, hy = hx * d, hy * d
    marks = [{"x": round(x, 2), "y": round(y, 2), "label": "the head's place on the track (the tram stops before it)",
              "color": "#ff9e31"}]
    if h.get("pole"):
        marks.append({"x": h["pole"][0], "y": h["pole"][1], "label": f"the pole the rule ties it to ({h['poleSrc']})",
                      "color": "#ffd60a"})
    for ci, ahead in h["guards"][:4]:
        c = res["crossings"][ci]
        marks.append({"x": c["xy"][0] / 1000, "y": c["xy"][1] / 1000, "color": "#3e9dff",
                      "label": f"a crossing it guards ({c['kind']}, {c['control']}, {ahead:.0f} m on)"})
    clamp = lambda v: max(0.0, min(net.length[e], v))  # noqa: E731
    way = net.cut(e, clamp(m - 30 * d), clamp(m + 30 * d))    # (30 m either side of it, the way the tram runs)
    lines = [{"pts": [[round(p[0], 2), round(p[1], 2)] for p in way], "color": "#ff9e31", "label": "the way the tram runs"}]
    options = [RIGHT, ELSE, NONE_HERE, UNSURE] if h.get("pole") else [ELSE, NONE_HERE, UNSURE]
    return {"kind": KIND, "id": h["id"], "class": cls, "title": f"{h['id']} ({h['rule']})", "x": round(x, 2),
            "y": round(y, 2), "mag": 1, "status": "review", "pick": True, "marks": marks, "lines": lines,
            "options": options, "place_options": {ELSE: 1},
            "info": f"Where does this tram head stand? The rule ({CLASSES[cls]}) decides {n} heads like it.",
            "node": int(h["osm"].split("/")[-1]), "edge": e, "dir": d, "toward": [round(hx, 4), round(hy, 4)],
            **({"pole": h["pole"]} if h.get("pole") else {})}


def in_window(h, x, y, net):
    e, m = h["at"]
    px, py = net.at(e, m)
    hx, hy = net.heading(e, m)
    hx, hy = hx * h["dir"], hy * h["dir"]
    dx, dy = x - px, y - py
    along, lat = dx * hx + dy * hy, abs(dx * hy - dy * hx)
    return ALONG[0] <= along <= ALONG[1] and SIDE[0] <= lat <= SIDE[1]


def write_set(res, root=ROOT):
    import review_rule
    truth = json.load(open(os.path.join(root, "data", "truth.json"), encoding="utf-8"))
    by = defaultdict(list)
    for h in res["heads"]:
        by[h["poleSrc"] if h["poleSrc"] in CLASSES else "none"].append(h)
    by.pop("fact", None)
    done = verdicts(truth)
    side = {h["id"]: h.get("side") for h in res["heads"]}
    rule = {h["id"]: h["rule"] for h in res["heads"]}
    split = [("side", side.get), ("rule", rule.get)]    # (an answer against a class's rule parts it by these)
    classes, cards, _ = review_rule.plan({c: [h["id"] for h in v] for c, v in by.items()}, dict(CLASSES), done,
                                         {c: split for c in CLASSES})
    found = [card(res, h, c, len(v)) for c, v in by.items() for h in v if h["id"] in cards]
    path = os.path.join(root, "reports", "review", SET)
    if not found:
        if os.path.exists(path):
            os.remove(path)
        print(f"{SET}: no card")
        return None
    out = {"schema": 1, "issue": ISSUE, "line": LINE, "graph": res["graph"],
           "title": "Tram heads: where each stands, on the survey's signal point, a traction pole or a pole of its own",
           "rule": "Where does this tram head stand?", "classes": classes, "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"{path}: {len(found)} cards; " + ", ".join(f"{c['class']} {c.get('members')} ({c.get('cards', 0)} cards)" for c in classes))
    return out


def fact(c, r, when, res):
    """The fact of card `c`'s answer `r`, or why it is held."""
    v = r["v"]
    if v not in (RIGHT, ELSE, NONE_HERE) or v not in c["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    if v == ELSE and "px" not in r:
        return "its head was not placed"
    pole = c.get("pole") if v == RIGHT else [round(r["px"], 2), round(r["py"], 2)] if v == ELSE else None
    h = next((h for h in res["heads"] if h["id"] == c["id"]), None)
    if v == RIGHT:
        kept = c["class"] != "none"
    elif v == ELSE:
        kept = c["class"] == "none" and h is not None and in_window(h, pole[0], pole[1], res["net"])
    else:
        kept = False
    return {"id": c["id"], "node": c["node"], "edge": c["edge"], "dir": c["dir"], "toward": c["toward"],
            "head": v != NONE_HERE, **({"pole": pole} if pole else {}), "class": f"pole:{c['class']}", "kept": kept,
            "x": c["x"], "y": c["y"], "answer": v, "source": f"the maintainer's answer, reports/review/{SET} ({when}, #{ISSUE})"}


def do_import(res, root=ROOT, reviews=None):
    from city_stops_review import newest_answers, write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    truth = json.load(open(truth_p, encoding="utf-8"))
    path = os.path.join(root, "reports", "review", SET)
    if not os.path.exists(path):
        print(f"no {SET}")
        return 0
    found = {c["id"]: c for c in json.load(open(path, encoding="utf-8"))["findings"]}
    section = truth.get("tramSignals", {"note": "", "facts": []})
    facts = {f["id"]: f for f in section.get("facts", [])}
    n = 0
    for i, r in sorted(newest_answers(folder, KIND, found).items()):
        when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = fact(found[i], r, when, res)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        facts[i] = {**facts.get(i, {}), **got}
        n += 1
    note = section.get("note", "")
    write_section(truth_p, "tramSignals", {"note": note if NOTE_POLE in note else (note + " " + NOTE_POLE).strip(),
                                           "facts": sorted(facts.values(), key=lambda f: f["id"])})
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in tramSignals")
    return n


def write(res, out=OUT):
    heads = res["heads"]
    prov = sources.stamp("city_heads.py", {"heads": sources.entry(
        "signals", [len(heads), len(heads)], "heads")})
    doc = {"format": FORMAT, "graph": res["graph"], "roads": res["roads"], "placement": res["placement"],
           "heads": heads, "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stats", action="store_true", help="the counts per line and for the city; writes nothing")
    ap.add_argument("--review", action="store_true", help="the review set, reports/review/" + SET)
    ap.add_argument("--import", dest="imp", action="store_true", help="its answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = build()
    if a.stats:
        print(table(stats(res)))
        return 0
    if a.review:
        write_set(res)
        return 0
    if a.imp:
        do_import(res, reviews=a.reviews)
        return 0
    write(res)
    print(f"wrote {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
