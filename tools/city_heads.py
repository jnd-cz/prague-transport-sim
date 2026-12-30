# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's signal heads where they stand (#1035): the tram heads, each tied to the crossings it guards and to the
pole it stands on; the car heads on the road graph and the walkers' heads on the footway graph (tools/street_heads.py);
every head's controller for the junction's controller to read (#33).

    python -P -E tools/city_heads.py                   # data/city.heads.json
    python -P -E tools/city_heads.py --stats           # the counts per line and for the city; writes nothing
    python -P -E tools/city_heads.py --review          # reports/review/tram-heads.json: the tram heads' set by rule and sample
    python -P -E tools/city_heads.py --import          # its answers into data/truth.json tramSignals (`pole`, `head`)
    python -P -E tools/city_heads.py --street-review   # reports/review/street-heads.json: the car and walkers' heads' set
    python -P -E tools/city_heads.py --street-places   # the named places' cards (STREET_PLACES) put into that set
    python -P -E tools/city_heads.py --street-import   # its answers into data/truth.json streetHeads
    python -P -E tools/city_heads.py --approach-review # reports/review/tram-approaches.json: places with two heads or more
    python -P -E tools/city_heads.py --approach-import # its answers into data/truth.json tramHeadPlaces (#1234)

**Every head** (`heads`, of `kind` tram, car or walk) has its `id`, its controller `ctl` (one id for every head of a
junction, street_heads), its signal `group` (the heads that show the same aspect: its own id for a tram or car head
until the lanes and the turns part them, one per crossing for the walkers'), its stop line `stop` (a tram's and a car's
[edge, mm, dir] on their graph, a walkers' the end of its crossing [x, y]), the movements it lets go (`exits` [[edge,
dir]] for a tram or car head, `moves` the crossing and what it crosses for the walkers'), and its `pole`, `poleSrc`.
The crossings are keyed by street_heads.crossing_key, never by their index in data/city.roads.json. What carries the head
(a post, an arm, a mast of the overhead line or a house's front, the pole where one may stand) is its `carrier`
(tools/signal_carriers.py, last, from the `pole` this file gives it, which stays); `--stats` counts them.

**A tram head** is a signal of data/city.placement.json in use (not `drop`), at its place `at` [edge, m] and `dir` on
the track graph, keyed as tools/signal_review.py keys it (`{OSM node}@{edge}{+|-}`), so the maintainer's word on it
(data/truth.json `tramSignals`) is one record whichever review gave it. Each record holds:
- `guards`: the crossings it guards, the track's crossings of data/city.roads.json (#16: one record a crossing, for
  trams, cars and walkers) from `at` on along every route of the timetable through it, to GUARD_PAST m past the
  junction's middle (the placement's `cross`): [crossing key, m ahead of `at`], the nearest first; where no route
  passes, along its own edge; `exits` the edges the routes leave the junction by (exits_of);
- `pole` [x, y] where its head stands, and `poleSrc` what put it there, in this order of trust (the issue's):
  `fact` the maintainer's placed pole (tramSignals `pole`), `survey` the archive survey's signal point (a traffic
  light's pole, data/city.features.json kinds SURVEY) on the tram's right OUT_MAX m out at most, nearest the spot the
  head is expected at and within REACH m of it, `rule` that spot (a pole of its own, which no source has); `side` 1
  right of the way the tram runs, -1 left; `off` [m along from `at`, m out from the track].
A head the maintainer's word says is not there (`head` false) is left out.

**The spot** is HEAD_AHEAD m past `at`, HEAD_OUT m to the right: the median of the maintainer's 81 placed heads (#1068's set and
this one's, 2026-12-06), whose rule in their words is "signal head on a traffic light pole, hung close to tracks"
(#1035). Scored on the 70 of them on heads in use, the rule puts the pole within 3 m of the answer for 44 (within 1 m
28, median 1.7 m), the first try (the survey's point nearest `at` 5 m before to 15 m past, 1-8 m out, either side, else
a traction pole) for 28 (median 5.4 m); the traction poles were right once in 8 answers. The spot was measured on the
same answers: the review set (`--review`, by rule and sample, tools/review_rule.py) checks it on others.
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
import shapely.ops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import signal_carriers  # noqa: E402
import sources  # noqa: E402
import street_graph as sg  # noqa: E402
import street_heads as sh  # noqa: E402
import ties  # noqa: E402 (of two points at one place, the first in the survey's order, #1618)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.heads.json")
FORMAT = 1
SURVEY = ("signal", "light_signal", "signal_on_building")    # the archive survey's points of a signal (tools/features.py)
HEAD_AHEAD, HEAD_OUT = 5.5, 3.4  # m past `at` and to the right of the track where a head is expected (the answers' median)
REACH = 4.0           # m from that spot the survey's signal point is looked for
OUT_MAX = 6.0         # m out on the right at most ("hung close to tracks"); not on the track (OUT_MIN)
OUT_MIN = 0.5
TOL = 3.0             # m: an answered head this near the rule's pole keeps its class's rule
CROSS_REACH = 15.0    # m on from `at`: a footway's crossing over the track the head guards, its head at the crossing
GUARD_PAST = 25.0       # m past the junction's middle (`cross`) a head guards the crossings to
GUARD_NONE = 40.0       # m on along its own edge a head with no `cross` guards
LINES = ("9", "17", "22", "23", "37")
ISSUE, LINE, SET, KIND = 1035, "17", "tram-heads.json", "tram head pole"


def key(rec):
    """A head's identity: its OSM node, edge and way (tools/signal_review.py key)."""
    return f"{rec['id'].split('/')[-1]}@{rec['at'][0]}{'+' if rec['dir'] > 0 else '-'}"


PLACED_NEAR = 2.0    # m: a placed head's stop line from the one the maintainer placed (#1085 places it there)
SHARE = 1.5          # m: a head's pole this near a pole trusted as much or more is that pole (`share_poles`, #1234)
TRUST = {"fact": 0, "survey": 1, "crossing": 2, "rule": 3}    # a pole's source, the most trusted first
SOURCED = ("fact", "survey")    # a pole a source gives: never moved onto another


def fact_of(facts, k, node, x, y, hx, hy, placed):
    """The maintainer's fact for head `k` (OSM node `node`, its stop line (x, y), the tram running (hx, hy)), or None.
    The key's edge is where the placement stood the head, and the placement now stands an answered head where the
    answer put it (#1085): its key there, or a placed head under a nearer node's id. So: the key; else
    placement.head_fact's match (the node and the way the tram runs); else, for a placed head, the fact whose stop line
    it stands on."""
    toward = lambda f: f.get("toward") is None or f["toward"][0] * hx + f["toward"][1] * hy > 0.5  # noqa: E731
    mine = facts.get(node, ())
    f = next((f for f in mine if f["id"] == k), None) or next((f for f in mine if toward(f)), None)
    if f or not placed:
        return f
    near = [(math.dist((x, y), f["at"]), f["id"], f) for fs in facts.values() for f in fs
            if f.get("at") and f.get("head") and toward(f)]
    near = [q for q in near if q[0] <= PLACED_NEAR]
    return min(near)[2] if near else None


def share_poles(heads, moved=None, r=SHARE):
    """How many heads moved onto another's pole: a head whose pole lies within r m of a pole trusted as much or more
    (TRUST; among those the most trusted, then the nearest) stands on that pole, with its `poleSrc` and the survey's id;
    a pole of a source (SOURCED) is never moved. Each kind's rule picked its own pole, and 451 pairs of poles stood
    0.01-1.5 m apart, each drawn: 318 of two rule's poles, 226 of a car's and a walkers' head (#1234; Kobylisy, the
    tram head's placed pole and the walkers' heads' rule's 0.25 m apart). `moved(h)`: called for each head moved."""
    poles = {}
    for h in heads:
        if h.get("pole"):
            poles.setdefault((round(h["pole"][0], 2), round(h["pole"][1], 2)), []).append(h)
    trust = {k: min(TRUST.get(h["poleSrc"], len(TRUST)) for h in hs) for k, hs in poles.items()}
    cells, n = {}, 0
    for k in sorted(poles, key=lambda k: (trust[k], -len(poles[k]), k)):
        ci, cj = math.floor(k[0] / r), math.floor(k[1] / r)
        near = None
        if not any(h["poleSrc"] in SOURCED for h in poles[k]):
            near = min((q for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in cells.get((ci + di, cj + dj), ())
                        if math.dist(q, k) <= r), key=lambda q: (trust[q], math.dist(q, k)), default=None)
        if near is None:
            cells.setdefault((ci, cj), []).append(k)
            continue
        top = min(poles[near], key=lambda h: TRUST.get(h["poleSrc"], len(TRUST)))
        for h in poles[k]:
            h.update(pole=list(top["pole"]), poleSrc=top["poleSrc"])
            for f in ("poleId", "poleKind"):
                if f in top:
                    h[f] = top[f]
                else:
                    h.pop(f, None)
            if moved:
                moved(h)
            n += 1
        poles[near] = poles[near] + poles[k]
    return n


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


def spot(x, y, hx, hy, ahead=HEAD_AHEAD):
    """Where the head at track place (x, y), the tram running (hx, hy), is expected: `ahead` m on, HEAD_OUT m right."""
    return x + hx * ahead + hy * HEAD_OUT, y + hy * ahead - hx * HEAD_OUT


def pole_of(x, y, hx, hy, P, tree, crossing=None):
    """The rule's pole of the head at track place (x, y), the tram running (hx, hy): (its class, the survey's point index
    or None, [x, y]). `crossing`: m on to the footway's crossing the head guards, within CROSS_REACH m, or None."""
    ex, ey = spot(x, y, hx, hy)
    best = None
    if tree is not None:
        for i in tree.query(shapely.Point(ex, ey), predicate="dwithin", distance=REACH).tolist():
            dx, dy = P[i][0] - x, P[i][1] - y
            lat = dx * hy - dy * hx    # (+ to the right of the way the tram runs)
            if OUT_MIN < lat <= OUT_MAX:
                d = math.hypot(P[i][0] - ex, P[i][1] - ey)
                if best is None or d < best[0]:
                    best = (d, i)
    if best:
        return "survey", best[1], [round(float(P[best[1]][0]), 2), round(float(P[best[1]][1]), 2)]
    if crossing is not None:    # (with the crossing's own head, in the middle of the zebra: the maintainer, #1068)
        ex, ey = spot(x, y, hx, hy, crossing)
        return "crossing", None, [round(ex, 2), round(ey, 2)]
    return "rule", None, [round(ex, 2), round(ey, 2)]


def offsets(x, y, hx, hy, px, py):
    dx, dy = px - x, py - y
    lat = dx * hy - dy * hx
    return (1 if lat > 0 else -1), [round(dx * hx + dy * hy, 2), round(abs(lat), 2)]


def crosses(rec):
    """The junction's middles a head's routes pass: its `cross`, and for heads joined into one or moved before their
    switch (tools/city_placement.py one_head, #1234, #1399) each of its ways' by the leg it stood on: [[edge, m], ...]."""
    out = [rec["cross"]] if rec.get("cross") else []
    if rec.get("merged") or rec.get("rule") == "beforeSwitch":
        out += [w["cross"] for w in rec.get("ways", ()) if "leg" in w and w.get("cross") and w["cross"] not in out]
    return out


def middle(cs, e, lo, hi):
    """The m of the first of the middles `cs` on edge e between lo and hi, or None."""
    return next((cm for ce, cm in cs if e == ce and lo - 0.5 <= cm <= hi + 0.5), None)


def guarded(rec, net, routes_on, crossings_on):
    """The crossings head `rec` guards: {crossing index: m ahead of `at`}."""
    e0, m0 = rec["at"]
    d0 = rec["dir"]
    cs = crosses(rec)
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
            cm = middle(cs, e, lo, hi) if limit is None else None
            if cm is not None:    # (the junction's middle on this piece)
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


def exits_of(rec, net, routes_on):
    """The ways out of the junction a tram head lets the tram into, by the timetable's routes through it: [[edge, dir]]
    of each route GUARD_PAST m past the junction's middle (the placement's `cross`), sorted; none where no route
    passes or the head has no `cross` (#33's note, 3: the movements a head lets go)."""
    e0, m0 = rec["at"]
    d0 = rec["dir"]
    cs = crosses(rec)
    if not cs:
        return []
    out = set()
    for pieces in routes_on.get((e0, d0), ())[:12]:
        s, target, started = 0.0, None, False
        for e, d, f, t in pieces:
            if not started:
                if e != e0 or d != d0:
                    continue
                started, f = True, m0
            lo, hi = min(f, t), max(f, t)
            cm = middle(cs, e, lo, hi) if target is None else None
            if cm is not None:
                target = s + abs(cm - f) + GUARD_PAST
            if target is not None and s + (hi - lo) >= target:
                out.add((e, d))
                break
            s += hi - lo
    return sorted([e, d] for e, d in out)


def build(root=ROOT, log=print):
    import city_placement as cp
    t0 = time.time()
    load = lambda f: json.load(open(os.path.join(root, "data", f), encoding="utf-8"))  # noqa: E731
    g, place, feat, roads, routes, foot = (load(f) for f in ("city.graph.json", "city.placement.json", "city.features.json",
                                                             "city.roads.json", "city.routes.json", "city.footways.json"))
    for name, d in (("city.placement.json", place), ("city.roads.json", roads), ("city.features.json", feat)):
        if d.get("graph") != g["build"]:
            raise SystemExit(f"city_heads: {name} is of graph {d.get('graph')}, the graph is {g['build']}")
    truth = load("truth.json")
    net = cp.Net(g)
    facts = defaultdict(list)
    for f in truth.get("tramSignals", {}).get("facts", []):
        facts[int(f["node"])].append(f)
    S, S_ids = points(feat, SURVEY)
    S_tree = ties.STRtree(shapely.points(S)) if len(S) else None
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
    heads, gone = [], 0
    for rec in place["signals"]:
        if rec.get("drop"):
            continue
        k = key(rec)
        e, m = rec["at"]
        d = rec["dir"]
        x, y = net.at(e, m)
        hx, hy = net.heading(e, m)
        hx, hy = hx * d, hy * d
        f = fact_of(facts, k, int(rec["id"].split("/")[-1]), x, y, hx, hy, rec.get("rule") == "placedHead")
        for mk in rec.get("merged", ()) if not f else ():    # (a pole the maintainer placed for a head joined into it)
            f = next((q for q in facts.get(int(mk.split("@")[0]), ()) if q["id"] == mk and q.get("pole")), None)
            if f:
                break
        if f and f.get("head") is False:    # (the maintainer's word: no head there)
            gone += 1
            continue
        h = {"id": k, "osm": rec["id"], "kind": "tram", "at": rec["at"], "dir": d, "rule": rec.get("rule"),
             "exits": exits_of(rec, net, routes_on),
             "guards": sorted([ci, round(a, 1)] for ci, a in guarded(rec, net, routes_on, crossings_on).items())}
        cross = next((a for ci, a in h["guards"] if roads["crossings"][ci]["kind"] == "tram" and a <= CROSS_REACH), None)
        cls, i, rule_pole = pole_of(x, y, hx, hy, S, S_tree, cross)
        h["_rule"] = (cls, rule_pole)    # (the rule's, whatever the facts: the review)
        if f:
            h["fact"] = f["id"]
        if rec.get("approach") and rec.get("pole"):    # (clicked where it stands: tramHeadPlaces, #1234)
            pole, src = list(rec["pole"]), "fact"
            h["approach"] = rec["approach"]
        elif f and f.get("pole"):
            pole, src = list(f["pole"]), "fact"
        else:
            pole, src = rule_pole, cls
            if i is not None:
                h.update(poleId=str(S_ids[i][1]), poleKind=S_ids[i][0])
        side, off = offsets(x, y, hx, hy, *pole)
        h.update(pole=pole, poleSrc=src, side=side, off=off)
        for k in ("merged", "ids", "shownBy"):    # (the heads joined into it, one_head; its group's OSM signals; the
            #                                  head drawn for it: city_placement mark_approaches, one_place)
            if rec.get(k):
                h[k] = rec[k]
        heads.append(h)
    seen = Counter()
    for h in heads:    # (two records of one OSM node, edge and way, apart along it: the later one's id gets #2)
        seen[h["id"]] += 1
        if seen[h["id"]] > 1:
            h["id"] = f"{h['id']}#{seen[h['id']]}"
    log(f"{len(heads)} tram heads, {gone} left out by the maintainer's word ({time.time() - t0:.0f} s)")
    # (the controllers, #33: every head's `ctl`; the crossings by their key; the car and walkers' heads, #1035 step 2)
    R, F = sh.Graph(roads), sh.Graph(foot)
    junctions = roads["junctions"]
    of = [-1] * len(R.ids)
    for j, v in enumerate(junctions):
        for i in v:
            of[i] = j
    ctl = sh.junction_ctl(R, junctions)
    approach_signals = sh.signalled_junctions(roads["approaches"])
    by_key = {sh.crossing_key(c): c for c in roads["crossings"]}
    for h in heads:
        nearest = {}
        for ci, a in h["guards"]:    # (one crossing on several track edges: once, the nearest)
            ck = sh.crossing_key(roads["crossings"][ci])
            nearest[ck] = min(nearest.get(ck, a), a)
        h["guards"] = sorted(([ck, a] for ck, a in nearest.items()), key=lambda q: q[1])
        h["ctl"] = sh.tram_ctl(h, by_key, of, ctl, R, approach_signals)
        h["group"] = h["id"]
        h["stop"] = [h["at"][0], round(h["at"][1] * 1000), h["dir"]]
    j_of_ctl = {v: j for j, v in ctl.items()}
    signalled = sh.signalled_junctions(roads["approaches"], {j_of_ctl[h["ctl"]] for h in heads if h["ctl"] in j_of_ctl})
    tram_ctl = {}
    for h in heads:
        for ck, a in h["guards"]:
            if by_key.get(ck, {}).get("kind") == "tram":
                tram_ctl.setdefault(ck, h["ctl"])
    cars = sh.car_heads(R, junctions, of, roads["approaches"], signalled, ctl, S, S_tree)
    sfacts = {f["id"]: f for f in truth.get(STREET_SECTION, {}).get("facts", [])}
    dtm = load("city.dtm.json") if os.path.exists(os.path.join(root, "data", "city.dtm.json")) else {}
    areas, atree = sh.survey_areas(dtm)    # (the survey's street areas: a walk's segments, #1035)
    walkers, no_ends = sh.walker_heads(R, F, roads["crossings"], of, signalled, ctl, tram_ctl, S, S_tree,
                                       buttons(), net, areas, atree)
    back = sh.to_signals(R, of, cars, S, net, {i for i, f in sfacts.items() if f.get("stop") or f.get("pole") or f.get("arm")},
                         [h["pole"] for h in walkers if h["poleSrc"] in ("survey", "fact")])
    log(f"car stop lines moved back to the survey's signal before them: {len(back)} ("
        + ", ".join(f"{i} {m} m" for i, m in back) + ")")
    # (the controllers one walk crosses: one, the walk's own, sh.joined_ctls)
    into = sh.joined_ctls(walkers)
    for h in heads + cars + walkers:
        h["ctl"] = into.get(h["ctl"], h["ctl"])
    log(f"{len(into)} controllers made part of another by a walk across both")
    kept = []
    for h in cars + walkers:    # (the maintainer's word first: a pole placed, a stop line placed, or no head there)
        h["_rule"] = (h["cls"], h["pole"])
        if h["kind"] == "car":
            h["_stop"] = [round(v, 2) for v in R.point(h["stop"][0], h["stop"][1] / 1000.0)[:2]]
        if "poleId" in h:    # (the survey's own id, as the tram heads': its index is this build's)
            h["poleKind"], h["poleId"] = S_ids[h["poleId"]][0], str(S_ids[h["poleId"]][1])
        # (a walk made of two keeps the answers on the heads they had apart: street_heads.joined_walks)
        f = next((sfacts[i] for i in (h["id"], *h.get("_was", ())) if i in sfacts), None)
        if f and f.get("head") is False:
            continue
        if h["cls"] == "inner" and not (f and f.get("head")):
            continue    # (a compound junction's inner link: no head, sh.INNER)
        if f and f.get("arm"):    # (a head hung on an arm: its pole the survey's point on the right within reach)
            got = sh.survey_near(S_tree, S, *f["arm"], sh.ARM, h.get("_at"))
            h.update(arm=list(f["arm"]), pole=list(f.get("pole") or (got[1] if got else f["arm"])), poleSrc="fact")
        elif f and f.get("pole"):
            h.update(pole=list(f["pole"]), poleSrc="fact")
        if f and f.get("stop") and h["kind"] == "car":
            st = sh.stop_on(R, of, *h["_app"], f["stop"])
            if st:
                h.update(stop=st, stopSrc="fact")
            else:
                log(f"  {h['id']}: its placed stop line lies over {sh.STOP_FACT_REACH:.0f} m from its street: not taken")
        kept.append(h)
    cars, walkers = [h for h in kept if h["kind"] == "car"], [h for h in kept if h["kind"] == "walk"]

    def resided(h):    # (a tram head's side and offsets from its new pole)
        if h["kind"] == "tram":
            e, m = h["at"]
            x, y = net.at(e, m)
            hx, hy = net.heading(e, m)
            side, off = offsets(x, y, hx * h["dir"], hy * h["dir"], *h["pole"])
            h.update(side=side, off=off)
    shared = share_poles(heads + cars + walkers, resided)
    log(f"{shared} heads moved onto a pole within {SHARE} m trusted as much or more")
    # (what carries each head, a pole never in a roadway or on a track: tools/signal_carriers.py)
    styles = load("city.styles.json")
    if styles["graph"] != g["build"]:
        raise SystemExit(f"city_heads: city.styles.json is of graph {styles['graph']}, the graph is {g['build']}")
    ground = signal_carriers.ground_of(dtm, net, R, styles["styles"])
    signal_carriers.assign(heads + cars + walkers, ground, feat, net, R)
    before, after, left = signal_carriers.check(heads + cars + walkers, ground)
    log(f"poles in a roadway or on a track: {sum(before.values())} before the carriers, {sum(after.values())} after ("
        + ", ".join(f"{len(left[k])} {k}" for k in ("source", "placed", "review", "nothing")) + ")")
    log(f"{len(signalled)} signalled junctions; {len(cars)} car heads, {len(walkers)} walkers' heads, {len(no_ends)} "
        f"signalled crossings with no end found ({time.time() - t0:.0f} s)")
    return {"heads": heads, "cars": cars, "walkers": walkers, "noEnds": no_ends, "graph": g["build"],
            "roads": roads.get("build"), "footways": foot.get("build"), "placement": place.get("build"),
            "routes": routes["routes"], "crossings": roads["crossings"], "net": net, "R": R, "of": of,
            "junctions": junctions, "signalled": signalled, "by_key": by_key, "g": g, "ground": ground,
            "points": S}


def buttons():
    """OSM's crossings tagged `button_operated=yes` (their node IDs); none without the extract."""
    try:
        import osm_local
        return {n["id"] for n in osm_local.nodes(lambda t: t.get("button_operated") == "yes")}
    except (OSError, ImportError):
        return set()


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
        src = Counter(h["poleSrc"] for h in hs)
        kinds = Counter(res["by_key"][ck]["kind"] for h in hs for ck, _ in h["guards"][:1])
        rows.append({"line": ln, "heads": len(hs), "pole: fact": src.get("fact", 0), "survey's signal": src.get("survey", 0),
                     "its own, at the crossing": src.get("crossing", 0), "its own, at the spot": src.get("rule", 0),
                     "guard a crossing": sum(1 for h in hs if h["guards"]),
                     "first: road / footway": f"{kinds.get('level', 0)} / {kinds.get('tram', 0)}",
                     "guard none": sum(1 for h in hs if not h["guards"])})
    return rows


def street_stats(res):
    """Per line (its tiles, as tools/street_graph.py counts) and for the city: the car stop lines of signalled junctions
    and the signalled crossings, those with a head by rule and those without."""
    import city_tiles
    import geo
    lines = city_tiles.edges(res["g"])
    cells = {"all": set(city_tiles.tiles(lines))}
    for ln in LINES:
        es = {int(e) for r in res["routes"] if str(r.get("route")) == ln for e, *_ in r.get("edges", ())}
        cells[ln] = set(city_tiles.tiles([lines[e] for e in es]))

    def tile(x, y):
        e, n = geo.tile_index([x], [y])
        return int(e[0]), int(n[0])
    R = res["R"]
    car_t = [(h, tile(*R.point(h["stop"][0], h["stop"][1] / 1000.0)[:2])) for h in res["cars"]]
    walk_t = [(h, tile(*h["stop"])) for h in res["walkers"]]
    crossings = {sh.crossing_key(c): c for c in res["crossings"]}
    none_t = [tile(crossings[k]["xy"][0] / 1000.0, crossings[k]["xy"][1] / 1000.0) for k in res["noEnds"]]
    rows = []
    for ln in ("all",) + LINES:
        cs = [h for h, t in car_t if t in cells[ln]]
        ws = [h for h, t in walk_t if t in cells[ln]]
        src = Counter(h["stopSrc"] for h in cs)
        pole = Counter(h["poleSrc"] for h in cs)
        crossings_in = {h["group"] for h in ws}
        wc = Counter(h["cls"] for h in ws)
        rows.append({"line": ln, "signalled junctions": len({h["ctl"] for h in cs}), "car stop lines": len(cs),
                     "by rule: OSM's signal / before the zebra": f"{src.get('osm', 0)} / {src.get('zebra', 0)}",
                     "none mapped (the junction's edge)": src.get("edge", 0) + src.get("node", 0),
                     "placed (fact)": src.get("fact", 0),
                     "car poles: survey / spot / fact": f"{pole.get('survey', 0)} / {pole.get('rule', 0)} / {pole.get('fact', 0)}",
                     "walks' segments": len(crossings_in),
                     "of them from the survey": len({h["group"] for h in ws if h.get("basis") == "survey"}),
                     "crossings with no end found": sum(1 for t in none_t if t in cells[ln]),
                     "walkers' heads: survey / end / lanes": f"{wc.get('survey', 0)} / {wc.get('end', 0)} / {wc.get('lanes', 0)}",
                     "with a button": len({h["group"] for h in ws if h.get("button")})})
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
STOP_ELSE = "the stop line elsewhere: click its stop line, then the head"    # (a car head's card, #1035)
# a walkers' card asks for a segment's two heads at once (the maintainer, 2026-12-07)
WALK_RIGHT = "right: both heads at the yellow marks"
WALK_ELSE = "elsewhere: click the head at end A (orange), then the one at end B (blue)"
WALK_NONE = "no heads: this segment has no signals of its own"
WALK_SEG = "the segment is drawn wrong: say in the note where it should end"
UNSURE = "unsure"
CLASSES = {    # class: its rule
    "survey": f"the head stands on the survey's signal point (a traffic light's pole) on the tram's right, nearest the "
              f"spot {HEAD_AHEAD} m past its place and {HEAD_OUT} m out, within {REACH:.0f} m of it",
    "crossing": f"with no survey signal point there and a footway's crossing over the track it guards within "
                f"{CROSS_REACH:.0f} m on, the head stands on a pole of its own at that crossing, {HEAD_OUT} m out",
    "rule": "with neither, the head stands on a pole of its own at that spot",
}
NOTE_POLE = ("`pole`: where the head itself stands, placed on the map or the mark the answer confirmed; `poleClass`, "
             "`poleKept`, `poleAnswer`, `poleSource`: the answer on tools/city_heads.py's set that gave it (#1035), its "
             "class there and whether it kept that class's rule.")


def verdicts(res, truth):
    """{head id: whether the maintainer's pole lies within TOL m of the rule's} of the heads in use with a pole answered
    (this set's or #1068's placed head): the rule as it is now, not as it was when they answered."""
    facts = {f["id"]: f for f in truth.get("tramSignals", {}).get("facts", []) if f.get("pole")}
    return {h["id"]: math.dist(h["_rule"][1], facts[h["fact"]]["pole"]) <= TOL for h in res["heads"]
            if h.get("fact") in facts}


def card(res, h, cls, n):
    net = res["net"]
    e, m = h["at"]
    d = h["dir"]
    x, y = net.at(e, m)
    hx, hy = net.heading(e, m)
    hx, hy = hx * d, hy * d
    marks = [{"x": round(x, 2), "y": round(y, 2), "label": "the head's place on the track (the tram stops before it)",
              "color": "#ff9e31"}]
    rule, pole = h["_rule"]
    marks.append({"x": pole[0], "y": pole[1], "color": "#ffd60a",
                  "label": "the survey's signal point the rule stands it on" if rule == "survey" else
                  "where the rule stands it, on a pole of its own" + (" at the crossing" if rule == "crossing" else "")})
    for ci, ahead in h["guards"][:4]:
        c = res["crossings"][ci]
        marks.append({"x": c["xy"][0] / 1000, "y": c["xy"][1] / 1000, "color": "#3e9dff",
                      "label": f"a crossing it guards ({c['kind']}, {c['control']}, {ahead:.0f} m on)"})
    clamp = lambda v: max(0.0, min(net.length[e], v))  # noqa: E731
    way = net.cut(e, clamp(m - 30 * d), clamp(m + 30 * d))    # (30 m either side of it, the way the tram runs)
    lines = [{"pts": [[round(p[0], 2), round(p[1], 2)] for p in way], "color": "#ff9e31", "label": "the way the tram runs"}]
    options = [RIGHT, ELSE, NONE_HERE, UNSURE]
    return {"kind": KIND, "id": h["id"], "class": cls, "title": f"{h['id']} ({h['rule']})", "x": round(x, 2),
            "y": round(y, 2), "mag": 1, "status": "review", "pick": True, "marks": marks, "lines": lines,
            "options": options, "place_options": {ELSE: 1},
            "info": f"Where does this tram head stand? The rule ({CLASSES[cls]}) decides {n} heads like it.",
            "node": int(h["osm"].split("/")[-1]), "edge": e, "dir": d, "toward": [round(hx, 4), round(hy, 4)],
            "pole": pole, **({"fact": h["fact"]} if h.get("fact") else {})}


def write_set(res, root=ROOT):
    import review_rule
    truth = json.load(open(os.path.join(root, "data", "truth.json"), encoding="utf-8"))
    by = defaultdict(list)
    for h in res["heads"]:
        by[h["_rule"][0]].append(h)
    done = verdicts(res, truth)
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
           "title": "Tram heads: where each stands, on the survey's signal point or a pole of its own",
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
    kept = v == RIGHT or (v == ELSE and math.dist(pole, c["pole"]) <= TOL)    # (as the rule was on the card)
    source = f"the maintainer's answer, reports/review/{SET} ({when}, #{ISSUE})" + (f"; note: {r['note']}" if r.get("note") else "")
    return {"id": c["id"], "node": c["node"], "edge": c["edge"], "dir": c["dir"], "toward": c["toward"],
            "head": v != NONE_HERE, **({"pole": pole} if pole else {}), "class": "pole", "answer": v, "source": source,
            "poleClass": c["class"], "poleKept": kept, "poleAnswer": v, "poleSource": source, "x": c["x"], "y": c["y"]}


def merged(old, got):
    """A pole answer onto the fact the head already has (#1068's answer on it kept: its class, answer, source, stop
    line `at`); the pole and, where the answer says there is none, `head` are the newer answer's."""
    if not old:
        return got
    out = dict(old)
    out.update({k: got[k] for k in ("poleClass", "poleKept", "poleAnswer", "poleSource")})
    if "pole" in got:
        out["pole"] = got["pole"]
    if not got["head"]:
        out["head"] = False
    return out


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
        fid = found[i].get("fact") or i    # (the fact the head was matched to, under its own id)
        facts[fid] = merged(facts.get(fid), got)
        n += 1
    note = section.get("note", "")
    write_section(truth_p, "tramSignals", {"note": note if NOTE_POLE in note else (note + " " + NOTE_POLE).strip(),
                                           "facts": sorted(facts.values(), key=lambda f: f["id"])})
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in tramSignals")
    return n


STREET_SET, STREET_KIND, STREET_SECTION = "street-heads.json", "street head pole", "streetHeads"
STREET_CLASSES = {
    "car/survey": f"a car head stands on the survey's signal point nearest the spot {sh.CAR_AHEAD} m past its stop line "
                  f"and {sh.CAR_KERB} m beyond the carriageway's edge on the right, within {sh.CAR_REACH:.0f} m of it",
    "car/spot": "with no survey signal point there, a car head stands on a pole of its own at that spot",
    "car/inner": f"an approach whose street runs from another signalled junction under {sh.INNER:.0f} m (a compound "
                 "junction's inner link, across a tram reservation or a median) gets no head: one controller, its "
                 "stop lines at the outer edges (the maintainer's stop line inside one junction is an approach of "
                 "its own, data/truth.json streetJunctions)",
    "car/edge": "where no stop line or zebra is mapped along the street, the approach's stop line is at the junction's "
                f"edge: {sg.EDGE_AT['main']:.0f} m before its node on a main road, {sg.EDGE_AT['link']:.0f} m on a link, "
                f"{sg.EDGE_AT['minor']:.0f} m on a minor street, within the street",
    "walk/survey": f"a walk across a street is parted into segments where the survey's island, median or sidewalk "
                   f"lies between what it crosses ({sh.WAIT:.0f} m deep or more); each segment's two heads stand on the "
                   f"survey's signal point within {sh.WALK_REACH} m of its ends",
    "walk/end": f"with none there, a head stands {sh.BACK['survey']:.0f} m past its segment's end (where the survey's "
                "areas part the walk) on the walk's line, on the sidewalk or island",
    "walk/lanes": f"where the survey has no areas, a segment spans its road's lanes ({sh.LANE} m each) or "
                  f"{sh.TRACK_HALF} m either side of its track, its heads {sh.BACK['lanes']:.0f} m past those ends",
}
STREET_NOTE = ("The maintainer's word on the car and walkers' heads (tools/city_heads.py --street-import, #1035): by the "
               "head's id (`car@{way}{+|-}>{node}`, `walk@{crossing}>{0|1}`), `head` whether it stands there, `pole` "
               "where, placed on the map or the mark the answer confirmed; a car head's `stop` [x, y] its stop line, "
               "placed (`stopKept` whether within 3 m of the rule's), `arm` [x, y] where it hangs on a signal arm over "
               "the lane (its `pole` the card's mark within 8 m, else the survey's point the build finds on the "
               "right); tools/city_heads.py places them there."
               " A `source` that says it was read on the orthophoto (#1487) is not the maintainer's own answer."
               " `lineWas`: where the build had the stop line a fact moved; `poleWas`: the pole a later answer replaced (tools/route_review.py, #1487).")
STREET_READER = ("tools/city_heads.py: a car or walkers' head's pole, a car head's stop line, or no head there; "
                 "city_heads.py --street-import "
                 "writes it (#1035)")


def street_verdicts(res, truth):
    """{head: whether the answer keeps its class's rule}: the junction's-edge class's rule is the stop line, the others'
    the pole (a head on an arm keeps it where its pole is the card's); a walkers' answer from before the segments
    (#1035, 2026-12-07) is a fact, not a verdict on them."""
    facts = {f["id"]: f for f in truth.get(STREET_SECTION, {}).get("facts", [])}
    out = {}
    for h in res["cars"] + res["walkers"]:
        f = facts.get(h["id"])
        if not f or (h["kind"] == "walk" and not f.get("segment")):
            continue
        if f.get("head") is False:
            out[h["id"]] = False
        elif h["cls"] == "edge":
            out[h["id"]] = not (f.get("stop") and math.dist(h["_stop"], f["stop"]) > TOL)
        else:
            out[h["id"]] = bool(f.get("pole")) and math.dist(h["_rule"][1], f["pole"]) <= TOL
    return out


# heads the maintainer named for a card of their own, whatever the sample (the head: why)
STREET_PLACES = {
    "car@1561753911+>8024971825": "under a bridge: OSM's signalled crossing 8066835524 the line stands before cannot be "
                                  "seen on the orthophoto; a street view check (maintainer, 2026-12-07)",
    # (their signal on the orthophoto of April 2026 is not clear, read 2026-12-28; #1035)
    "car@4097031->21258521": "the survey has a signal before its stop line; whether it is this street's cannot be told from above",
    "car@805455651+>1165483766": "its stop line lies 33 m before the junction, and the survey has a signal before it; whether "
                                 "it is this street's cannot be told from above",
    "car@904266285->8398062857": "the survey has a signal before its stop line; whether it is this street's cannot be told from above",
    # (read 2026-12-29)
    "car@1343045353+>1826343255": "on the orthophoto its street leads out of the junction and has no stop line painted; the signals "
                                  "before its line stand at the slip road's crossing: is there a head for it at all?",
    "car@1094576469+>245572865": "its stop line went back to the survey's signal before it; from above only a lamp post is seen there",
}
SURVEY_SHOWN = 30.0  # m from a named car head's stop line its card marks the survey's signals
LANE_SHOWN = 45.0    # m of a car head's approach a card draws back from the junction


def approach_lines(res, h):
    """A car card's lines: each lane of the approach the head is for (OSM's lanes that way, else one), drawn LANE_SHOWN m
    back from the junction's node on the side the cars drive, chevrons pointing the way they run; the node marked."""
    R, of = res["R"], res["of"]
    e0, d0 = h["_app"]
    chain = sg.street_back(R, R.at, of, e0, d0, reach=LANE_SHOWN)
    P = []
    for q, dq, _ in reversed(chain):    # (the farthest first, each the way the cars run)
        pts = R.edges[q]["pts"] if dq > 0 else R.edges[q]["pts"][::-1]
        P.extend(pts if not P else pts[1:])
    line = shapely.LineString(P)
    if line.length > LANE_SHOWN:
        line = shapely.ops.substring(line, line.length - LANE_SHOWN, line.length)
    e = R.edges[e0]
    fwd, back = e.get("lanes") or [0, 0]
    k = max(1, (fwd + back) if e.get("oneway") else (fwd if d0 > 0 else back))
    width = sh.kerb_out(e, d0) * (2 if e.get("oneway") else 1)
    offs = [(-width / 2 if e.get("oneway") else 0.0) + (i + 0.5) * width / k for i in range(k)]
    out = []
    for i, off in enumerate(offs):
        lane = line.offset_curve(-off) if off else line    # (shapely: a positive offset is to the left)
        if lane.geom_type != "LineString":    # (a sharp bend parts the offset: its longest piece)
            lane = max(getattr(lane, "geoms", [line]), key=lambda q: q.length)
        pts = [[round(x, 2), round(y, 2)] for x, y in lane.coords]
        if len(pts) > 1:
            out.append({"pts": pts, "color": "#30d158",
                        **({"label": f"the lane{'s' if k > 1 else ''} this head is for, the way the cars run"} if i == 0 else {})})
        for t in range(5, int(lane.length), 10):    # (a chevron every 10 m, its tip toward the junction)
            a, b = lane.interpolate(t - 1.0), lane.interpolate(t + 1.0)
            hx, hy = b.x - a.x, b.y - a.y
            m = math.hypot(hx, hy) or 1.0
            hx, hy = hx / m, hy / m
            tip = (b.x, b.y)
            out.append({"pts": [[round(tip[0] - 2 * hx + 1.4 * hy, 2), round(tip[1] - 2 * hy - 1.4 * hx, 2)],
                                [round(tip[0], 2), round(tip[1], 2)],
                                [round(tip[0] - 2 * hx - 1.4 * hy, 2), round(tip[1] - 2 * hy + 1.4 * hx, 2)]],
                        "color": "#30d158"})
    return out


def street_card(res, h, cls, n):
    car = h["kind"] == "car"
    if h["kind"] == "car":
        x, y = h["_stop"]
        marks = [{"x": x, "y": y, "color": "#ff9e31", "label": f"the car's stop line ({h['stopSrc']})"}]
        e = res["R"].edges[h["_app"][0]]
        nx, ny = res["R"].xy[e["b"] if h["_app"][1] > 0 else e["a"]]
        marks.append({"x": round(nx, 2), "y": round(ny, 2), "color": "#ffffff", "label": "the junction's node (OSM)"})
        what = f"car head into {h['ctl']}"
    else:
        return walk_card(res, h, cls, n)
    pole = h["_rule"][1]
    marks.append({"x": pole[0], "y": pole[1], "color": "#ffd60a", "label": "where the rule stands it"})
    return {"kind": STREET_KIND, "id": h["id"], "class": cls, "title": f"{what} ({cls})", "x": round(x, 2),
            "y": round(y, 2), "mag": 1, "status": "review", "pick": True, "marks": marks,
            **({"lines": approach_lines(res, h)} if car else {}),
            "options": [RIGHT, ELSE] + ([STOP_ELSE] if car else []) + [NONE_HERE, UNSURE],
            "place_options": {ELSE: 1, **({STOP_ELSE: 2} if car else {})}, "pole": pole,
            "info": f"Where does this head stand{' and where is its stop line' if car else ''}? The rule "
                    f"({STREET_CLASSES['/'.join(cls.split('/')[:2])]}) decides {n} heads like it.",
            "head_kind": h["kind"]}


WALK_COLORS = ("#3e9dff", "#9b9b9b")    # (the segment asked about, the walk's other segments)


def walk_card(res, h, cls, n):
    """A walkers' card: one segment of a walk across a street, both its heads: the walk drawn kerb to kerb, its
    segments, the one asked about bright; its ends A (head >0) and B (head >1) and where the rule stands each head."""
    group = [g for g in res["walkers"] if g["group"] == h["group"]]
    a = next(g for g in group if g["id"].endswith(">0"))
    b = next(g for g in group if g["id"].endswith(">1"))
    lines = [{"pts": h["walk"], "color": "#ffffff", "label": "the walk across the street, as the crossings map it"}]
    seen = set()
    for g in res["walkers"]:
        if g["walk"] == h["walk"] and g["group"] != h["group"] and g["group"] not in seen and g["id"].endswith(">0"):
            seen.add(g["group"])
            lines.append({"pts": [g["stop"], g["faces"]], "color": WALK_COLORS[1],
                          **({"label": "another segment of it (its own card)"} if len(seen) == 1 else {})})
    lines.append({"pts": [a["stop"], b["stop"]], "color": WALK_COLORS[0],
                  "label": f"the segment asked about, {h['seg']:.1f} m ({'the survey' if h['basis'] == 'survey' else 'the lanes'})"})
    marks = [{"x": a["stop"][0], "y": a["stop"][1], "color": "#ff9e31", "label": "end A"},
             {"x": b["stop"][0], "y": b["stop"][1], "color": "#3e9dff", "label": "end B"},
             {"x": a["_rule"][1][0], "y": a["_rule"][1][1], "color": "#ffd60a", "label": "where the rule stands head A"},
             {"x": b["_rule"][1][0], "y": b["_rule"][1][1], "color": "#ffd60a", "label": "where the rule stands head B"}]
    x, y = (a["stop"][0] + b["stop"][0]) / 2, (a["stop"][1] + b["stop"][1]) / 2
    what = " + ".join(h["moves"].get("crossings") or [h["moves"]["crossing"]])
    return {"kind": STREET_KIND, "id": h["group"], "class": cls, "title": f"walkers' heads of {what} ({cls})",
            "x": round(x, 2), "y": round(y, 2), "mag": 1, "status": "review", "pick": True, "marks": marks,
            "lines": lines, "options": [WALK_RIGHT, WALK_ELSE, WALK_NONE, WALK_SEG, UNSURE],
            "place_options": {WALK_ELSE: 2}, "heads": [a["id"], b["id"]], "poles": [a["_rule"][1], b["_rule"][1]],
            "info": f"Where do this segment's two heads stand, one at each end facing across? The rule "
                    f"({STREET_CLASSES['/'.join(cls.split('/')[:2])]}) decides {n} heads like them.", "head_kind": "walk"}


def street_splits(res):
    """What parts a class of the set where an answer goes against its rule (review_rule.plan's `splits`)."""
    ctl_of = {h["id"]: h["ctl"][0] for h in res["cars"] + res["walkers"]}
    street_of = {h["id"]: sg.edge_group(res["R"].edges[h["_app"][0]]["cls"]) for h in res["cars"]}
    splits = {c: [("controller", ctl_of.get)] for c in STREET_CLASSES}    # (junction, crossing, place)
    splits["car/edge"] = [("street", street_of.get)]    # (EDGE_AT's groups: main road, link, minor street)
    return splits


def class_in(classes, splits, h, cls):
    """The class of a set's `classes` the head h of `cls` is in: where an answer parted it, its part."""
    of = {c["class"]: c for c in classes}
    ways = dict(splits[cls])
    while of.get(cls, {}).get("into"):
        cls = f"{cls}/{ways[of[cls]['splitBy']](h['id'])}"
    return cls


def named_card(res, h, cls, n):
    """The card of a head of STREET_PLACES: why it is asked about, and every signal the survey has round its stop line."""
    card = street_card(res, h, cls, n)
    card.update(named=True, info=f"{STREET_PLACES[h['id']]}. {card['info']}")
    x, y = card["marks"][0]["x"], card["marks"][0]["y"]
    near = [q for q in res["points"] if math.dist(q, (x, y)) <= SURVEY_SHOWN]
    card["marks"] += [{"x": round(float(q[0]), 2), "y": round(float(q[1]), 2), "color": "#ff453a",
                       **({"label": "the survey's signals"} if not i else {})} for i, q in enumerate(near)]
    return card


def write_street_places(res, root=ROOT):
    """The cards of STREET_PLACES put into the set as it stands, its other cards and its classes left as they are (the
    whole set drawn anew asks about every member of a class an answer has gone against). One the set asks about already
    as its class's sample stays that, in its class, so that the class's counts hold."""
    path = os.path.join(root, "reports", "review", STREET_SET)
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    by = defaultdict(list)
    for h in res["cars"] + res["walkers"]:
        by[f"{h['kind']}/{h['_rule'][0]}"].append(h)
    had, splits = {c["id"]: c for c in doc["findings"]}, street_splits(res)
    new = {}
    for c, v in sorted(by.items()):
        for h in v:
            if h["id"] in STREET_PLACES:
                old = had.get(h["id"])
                card = new[h["id"]] = named_card(res, h, old["class"] if old else class_in(doc["classes"], splits, h, c), len(v))
                if old and not old.get("named"):
                    del card["named"]
    doc["findings"] = [new.get(c["id"], c) for c in doc["findings"]] + [c for i, c in new.items() if i not in had]
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"{path}: {len(new)} named places, {len(new.keys() - had.keys())} of them new; {len(doc['findings'])} cards")
    return doc


def write_street_set(res, root=ROOT):
    import review_rule
    truth = json.load(open(os.path.join(root, "data", "truth.json"), encoding="utf-8"))
    by = defaultdict(list)
    for h in res["cars"] + res["walkers"]:
        by[f"{h['kind']}/{h['_rule'][0]}"].append(h)
    splits = street_splits(res)
    classes, cards, _ = review_rule.plan({c: [h["id"] for h in v] for c, v in sorted(by.items())}, dict(STREET_CLASSES),
                                         street_verdicts(res, truth), splits,
                                         rounds={c: review_rule.SAMPLE for c in ("car/edge", "walk/end", "walk/lanes")})
    # (a round, not every member: no rule holds at the junction's edge; a walk's heads miss where OSM's crossing lies
    # off the painted one, 5 of the maintainer's 40 by 3-8 m, which no rule of these sees)
    found, groups = [], set()
    for c, v in sorted(by.items()):
        for h in v:
            if h["id"] in cards and h["group"] not in groups:    # (a walkers' card is its segment's: both heads)
                groups.add(h["group"])
                found.append(street_card(res, h, cards[h["id"]], len(v)))    # (its class the part it ended in)
    for c, v in sorted(by.items()):    # (the named places, beside the sample)
        for h in v:
            if h["id"] in STREET_PLACES and h["id"] not in cards:
                found.append(named_card(res, h, class_in(classes, splits, h, c), len(v)))
    path = os.path.join(root, "reports", "review", STREET_SET)
    if not found:
        if os.path.exists(path):
            os.remove(path)
        print(f"{STREET_SET}: no card")
        return None
    out = {"schema": 1, "issue": ISSUE, "line": LINE, "graph": res["graph"], "roads": res["roads"],
           "title": "Car and walkers' heads: where each stands, on the survey's signal point or a pole of its own",
           "rule": "Where does this head stand?", "classes": classes, "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"{path}: {len(found)} cards; " + ", ".join(f"{c['class']} {c.get('members')} ({c.get('cards', 0)})"
                                                     for c in classes))
    return out


def walk_facts(c, r, when):
    """The two facts of a walkers' segment card's answer, or why it is held."""
    v = r["v"]
    if v not in (WALK_RIGHT, WALK_ELSE, WALK_NONE):
        return ("unsure" if v == UNSURE else f"the segment drawn wrong: {r.get('note') or '(no note)'}" if v == WALK_SEG
                else f"not one of the card's answers ({v})")
    if v == WALK_ELSE and "px2" not in r:
        return "its two heads were not both placed"
    source = f"the maintainer's answer, reports/review/{STREET_SET} ({when}, #{ISSUE})" + (
        f"; note: {r['note']}" if r.get("note") else "")
    out = []
    clicks = [[round(r["px"], 2), round(r["py"], 2)], [round(r["px2"], 2), round(r["py2"], 2)]] if v == WALK_ELSE else None
    if clicks:    # (each click is its nearer end's head, in either order: the maintainer clicked B first on 18 of 29)
        ends = [(m["x"], m["y"]) for m in c["marks"][:2]]
        if (math.dist(clicks[0], ends[1]) + math.dist(clicks[1], ends[0])
                < math.dist(clicks[0], ends[0]) + math.dist(clicks[1], ends[1])):
            clicks.reverse()
    for k, (hid, rule) in enumerate(zip(c["heads"], c["poles"])):
        pole = rule if v == WALK_RIGHT else clicks[k] if clicks else None
        out.append({"id": hid, "kind": "walk", "head": v != WALK_NONE, **({"pole": pole} if pole else {}),
                    "class": c["class"], "kept": bool(pole) and math.dist(pole, rule) <= TOL, "segment": c["id"],
                    "x": c["x"], "y": c["y"], "answer": v, "source": source})
    return out


def street_fact(c, r, when):
    """The fact of street card `c`'s answer `r`, or why it is held. A car card's "the stop line elsewhere" carries two
    points: the stop line (`stop`, the importer's [x, y]; city_heads.py takes it onto the street), then the head."""
    if c.get("heads"):
        return walk_facts(c, r, when)
    v = r["v"]
    if v not in (RIGHT, ELSE, NONE_HERE, STOP_ELSE) or v not in c["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    if v == ELSE and "px" not in r:
        return "its head was not placed"
    if v == STOP_ELSE and "px2" not in r:
        return "its stop line and its head were not both placed"
    stop = [round(r["px"], 2), round(r["py"], 2)] if v == STOP_ELSE else None
    # (the second click is the head where it hangs, mid-arm over the lane: its pole the card's within sh.ARM m, else
    # the survey's point nearest it on the right, found by the build; the maintainer, 2026-12-07)
    arm = [round(r["px2"], 2), round(r["py2"], 2)] if v == STOP_ELSE else None
    pole = (c["pole"] if v == RIGHT or (arm and math.dist(arm, c["pole"]) <= sh.ARM)
            else [round(r["px"], 2), round(r["py"], 2)] if v == ELSE else None)
    source = f"the maintainer's answer, reports/review/{STREET_SET} ({when}, #{ISSUE})" + (
        f"; note: {r['note']}" if r.get("note") else "")
    return {"id": c["id"], "kind": c["head_kind"], "head": v != NONE_HERE, **({"pole": pole} if pole else {}),
            **({"arm": arm} if arm else {}),
            **({"stop": stop, "stopKept": math.dist(stop, (c["x"], c["y"])) <= TOL} if stop else {}),
            "class": c["class"], "kept": v == RIGHT or (v in (ELSE, STOP_ELSE) and bool(pole)
                                                        and math.dist(pole, c["pole"]) <= TOL
                                                        and not (stop and math.dist(stop, (c["x"], c["y"])) > TOL)),
            "x": c["x"], "y": c["y"], "answer": v, "source": source}


def street_import(root=ROOT, reviews=None):
    from city_stops_review import newest_answers, write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    truth = json.load(open(truth_p, encoding="utf-8"))
    path = os.path.join(root, "reports", "review", STREET_SET)
    if not os.path.exists(path):
        print(f"no {STREET_SET}")
        return 0
    found = {c["id"]: c for c in json.load(open(path, encoding="utf-8"))["findings"]}
    facts = {f["id"]: f for f in truth.get(STREET_SECTION, {}).get("facts", [])}
    n = 0
    for i, r in sorted(newest_answers(folder, STREET_KIND, found).items()):
        when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = street_fact(found[i], r, when)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        for f in got if isinstance(got, list) else [got]:
            facts[f["id"]] = f
        n += 1
    if STREET_SECTION not in truth.get("readers", {}):
        write_section(truth_p, "readers", {**truth["readers"], STREET_SECTION: STREET_READER})
    write_section(truth_p, STREET_SECTION, {"note": STREET_NOTE, "facts": sorted(facts.values(), key=lambda f: f["id"])})
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in {STREET_SECTION}")
    return n


# ---------------------------------------------------------------- the heads of an approach (#1234)
APPROACH_SET, APPROACH_KIND, APPROACH_SECTION, APPROACH_ISSUE = ("tram-approaches.json", "tram heads of an approach",
                                                                 "tramHeadPlaces", 1234)
AS_DRAWN = "right: the heads stand at the yellow marks"
HEADS_AT = "elsewhere: click each head where it stands, one or more, then here"
APPROACH_PAST = 70.0  # m past a facing switch: heads on two or more of its legs within this are one card (Kobylisy from
                      # Klapkova: the turn's head 39 m past, the straight one's 66 m)
SIDE_BY_SIDE = 8.0    # m between the stop lines of two heads on two tracks running the same way: one card
ONE_AFTER = 55.0      # m: a head this near past another on its way: one card (Kobylisy's from Klapkova, 51 m)
NOTE_APPROACH = ("The maintainer's tram heads of an approach (tools/city_heads.py --approach-review, #1234): each "
                 "answer's OSM signals (`nodes`; `heads` the heads its card showed, `stops` their stop lines and ways) "
                 "stand as the heads clicked where they stand (`poles`, lat/lon), or as drawn (`asDrawn`). Read from "
                 "an answer's note by hand (`hand` says what, kept by later imports): no head this way (`none`), one "
                 "head for the tracks side by side (`common`), as drawn but one head (`oneHead`). Every stop line stands "
                 "before its head and clear of the other tracks (the maintainer's notes, 2026-12-12).")
READER_APPROACH = ("tools/city_placement.py approach_heads, placed_approaches: an approach's OSM signals replaced by the "
                   "heads the maintainer clicked where they stand; tools/city_heads.py --approach-import writes it (#1234)")


def approach_groups(res):
    """The places whose tram heads go on a card: [(class, [heads], (x, y))]: `switch`, heads on two or more legs of a
    facing switch within APPROACH_PAST m past its fork (the place: the fork); `side by side`, two on two tracks running
    the same way, their stop lines within SIDE_BY_SIDE m; `one after another`, a head within ONE_AFTER m past another
    on its way. A head is on one card."""
    import city_placement as cp
    net, g, H = res["net"], res["g"], res["heads"]
    passes, L = cp.passes_of(g), net.length
    out, taken = [], set()
    legs = defaultdict(list)
    for h in H:
        b = cp.facing_behind(passes, L, h["at"][0], h["at"][1], h["dir"], APPROACH_PAST)
        if b:
            legs[b[0]].append((h, b[1]))
    xy = g["nodes"]["xy"]
    for t, hs in sorted(legs.items()):
        if len({leg for _, leg in hs}) >= 2:
            n = g["edges"]["b" if t % 2 else "a"][t // 2]
            out.append(("switch", [h for h, _ in hs], (xy[2 * n] / 1000.0, xy[2 * n + 1] / 1000.0)))
            taken |= {h["id"] for h, _ in hs}
    at = {h["id"]: net.at(*h["at"]) for h in H}
    way = {h["id"]: tuple(v * h["dir"] for v in net.heading(*h["at"])) for h in H}
    free = [h for h in H if h["id"] not in taken]
    for i, a in enumerate(free):
        for b in free[i + 1:]:
            if a["id"] in taken or b["id"] in taken or a["at"][0] == b["at"][0]:
                continue
            if math.dist(at[a["id"]], at[b["id"]]) <= SIDE_BY_SIDE and sum(u * v for u, v in zip(way[a["id"]], way[b["id"]])) > 0.7:
                out.append(("side by side", [a, b], tuple((p + q) / 2 for p, q in zip(at[a["id"]], at[b["id"]]))))
                taken |= {a["id"], b["id"]}
    on = defaultdict(list)
    for h in H:
        on[(h["at"][0], h["dir"])].append(h)
    for h in H:
        if h["id"] in taken:
            continue
        e, m = h["at"]
        d = h["dir"]
        prev = [(abs(m - o["at"][1]), o) for o in on[(e, d)] if o is not h and 0 < (m - o["at"][1]) * d <= ONE_AFTER]
        todo, seen = [(e * 2 + (0 if d > 0 else 1), m if d > 0 else L[e] - m)], set()
        while todo:    # (back along every way the trams come by)
            leg, dist = todo.pop()
            for c in passes.get(leg, ()):
                f, back_end = c // 2, c % 2
                if (c, round(dist)) in seen:
                    continue
                seen.add((c, round(dist)))
                for o in on[(f, 1 if back_end else -1)]:
                    back = L[f] - o["at"][1] if back_end else o["at"][1]
                    if dist + back <= ONE_AFTER:
                        prev.append((dist + back, o))
                if dist + L[f] < ONE_AFTER:
                    todo.append((c ^ 1, dist + L[f]))
        prev = [q for q in prev if q[1]["id"] not in taken]
        if prev:
            _, o = min(prev, key=lambda q: q[0])
            out.append(("one after another", [o, h], tuple((p + q) / 2 for p, q in zip(at[o["id"]], at[h["id"]]))))
            taken |= {o["id"], h["id"]}
    return out


def ways_out(net, h):
    """The ways a head lets trams go, in words: straight on, left or right of the way the tram runs at its stop line,
    by its exits (`exits`, an edge GUARD_PAST m past the junction's middle) 25 m into them."""
    e0, m0 = h["at"]
    hx, hy = (v * h["dir"] for v in net.heading(e0, m0))
    words = []
    for e, d in h.get("exits", ()):
        if e == e0:
            words.append("straight on")
            continue
        m = min(25.0, net.length[e] / 2)
        ex, ey = (v * d for v in net.heading(e, m if d > 0 else net.length[e] - m))
        turn = math.atan2(hx * ey - hy * ex, hx * ex + hy * ey)
        words.append("left" if turn > 0.45 else "right" if turn < -0.45 else "straight on")
    return ", ".join(sorted(set(words))) or "no timetable route passes"


def approach_card(res, cls, hs, place):
    import geo
    net = res["net"]
    hx = sum(net.heading(*h["at"])[0] * h["dir"] for h in hs)
    hy = sum(net.heading(*h["at"])[1] * h["dir"] for h in hs)
    n = math.hypot(hx, hy) or 1.0
    hx, hy = hx / n, hy / n
    la, lo = (float(v[0]) for v in geo.Frame().ll([place[0]], [place[1]]))
    marks, lines = [], []
    for k, h in enumerate(hs, 1):
        e, m = h["at"]
        d = h["dir"]
        x, y = net.at(e, m)
        marks.append({"x": round(x, 2), "y": round(y, 2), "color": "#ff9e31", "label": f"head {k}'s stop line"})
        marks.append({"x": h["pole"][0], "y": h["pole"][1], "color": "#ffd60a",
                      "label": f"head {k} ({h['poleSrc']}): trams going {ways_out(net, h)}"})
        f, t = (max(0.0, min(net.length[e], v)) for v in (m - 40 * d, m + 30 * d))
        lines.append({"pts": [[round(p[0], 2), round(p[1], 2)] for p in net.cut(e, f, t)],
                      "color": "#ff9e31", "label": f"head {k}'s track, the way the tram runs"})
    nodes = sorted({int(h["osm"].split("/")[-1]) for h in hs} | {int(k.split("@")[0]) for h in hs for k in h.get("merged", ())}
                   | {int(i) for h in hs for i in h.get("ids", ())})
    stops = []
    for h in hs:
        sx, sy = net.at(*h["at"])
        a, b = (float(v[0]) for v in geo.Frame().ll([sx], [sy]))
        stops.append([round(a, 7), round(b, 7), *(round(v * h["dir"], 4) for v in net.heading(*h["at"]))])
    what = {"switch": "past a switch, on its branches", "side by side": "side by side on two tracks",
            "one after another": "one after another on one track"}[cls]
    return {"kind": APPROACH_KIND, "id": f"approach-{la:.5f}-{lo:.5f}", "class": cls,
            "title": f"{len(hs)} tram heads {what}", "x": round(place[0], 2), "y": round(place[1], 2), "mag": len(hs),
            "status": "review", "pick": True, "marks": marks, "lines": lines,
            "options": [AS_DRAWN, HEADS_AT, UNSURE], "place_options": {HEADS_AT: "many"},
            "info": (f"Trams running the orange way meet {len(hs)} heads here, {what} (yellow: where each stands; orange: "
                     "its stop line). Is that how they stand? If not, click each head where it stands, one or more, then "
                     "this answer again to save. A head serves the track it stands on the right of: click one for each "
                     "track. A head before a switch serves every branch without a head of its own past the switch."),
            "near": [round(la, 7), round(lo, 7)], "toward": [round(hx, 4), round(hy, 4)], "heads": [h["id"] for h in hs],
            "nodes": nodes, "stops": stops}


def write_approach_set(res, root=ROOT):
    groups = approach_groups(res)
    found = [approach_card(res, c, hs, p) for c, hs, p in groups]
    path = os.path.join(root, "reports", "review", APPROACH_SET)
    out = {"schema": 1, "issue": APPROACH_ISSUE, "line": "city", "graph": res["graph"],
           "title": "Tram heads of an approach: one head or several, and where each stands",
           "rule": "How many tram heads stand here, and where?", "options": [AS_DRAWN, HEADS_AT, UNSURE], "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"{path}: {len(found)} cards, " + ", ".join(f"{k} {v}" for k, v in Counter(c for c, _, _ in groups).items()))
    return out


def approach_fact(c, r, when, xy_to_ll):
    """The fact of card `c`'s answer `r`, or why it is held."""
    v = r["v"]
    if v not in (AS_DRAWN, HEADS_AT) or v not in c["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    f = {"id": c["id"], "near": c["near"], "toward": c["toward"], "nodes": c["nodes"], "heads": c["heads"], "stops": c["stops"],
         "source": f"the maintainer's answer, reports/review/{APPROACH_SET} ({when}, #{APPROACH_ISSUE})"
                   + (f"; note: {r['note']}" if r.get("note") else "")}
    if v == AS_DRAWN:
        return {**f, "asDrawn": True}
    pts = [q for q in r.get("pts") or () if len(q) >= 2]
    if not pts:
        return "no head clicked"
    lats, lons = xy_to_ll([q[0] for q in pts], [q[1] for q in pts])
    return {**f, "poles": [[round(float(a), 7), round(float(b), 7)] for a, b in zip(lats, lons)]}


def approach_import(root=ROOT, reviews=None):
    """Each card's newest answer (the city's store and the lines') into data/truth.json `tramHeadPlaces`, with its reader
    in `readers`."""
    import glob
    import geo
    from city_stops_review import write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    path = os.path.join(root, "reports", "review", APPROACH_SET)
    if not os.path.exists(path):
        print(f"no {APPROACH_SET}")
        return 0
    found = {c["id"]: c for c in json.load(open(path, encoding="utf-8"))["findings"]}
    answers = {}
    for p in sorted(glob.glob(os.path.join(folder, "line*.json"))) + glob.glob(os.path.join(folder, "city.json")):
        with open(p, encoding="utf-8") as fh:
            a = json.load(fh)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == APPROACH_KIND and r.get("id") in found and r.get("v"):
                if r["id"] not in answers or r.get("t", 0) > answers[r["id"]].get("t", 0):
                    answers[r["id"]] = r
    truth_p = os.path.join(root, "data", "truth.json")
    truth = json.load(open(truth_p, encoding="utf-8"))
    facts = {f["id"]: f for f in (truth.get(APPROACH_SECTION) or {}).get("facts", [])}
    frame, n = geo.Frame(), 0
    for i, r in sorted(answers.items()):
        if (facts.get(i) or {}).get("hand"):    # (a fact read from the answer's note by hand: kept as it is)
            print(f"  kept by hand: {i}: {facts[i]['hand']}")
            continue
        when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = approach_fact(found[i], r, when, frame.ll)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        facts[i] = got
        n += 1
    if not facts:
        print("no answer to import")
        return 0
    write_section(truth_p, APPROACH_SECTION, {"note": NOTE_APPROACH, "facts": sorted(facts.values(), key=lambda f: f["id"])})
    readers = json.load(open(truth_p, encoding="utf-8"))["readers"]
    if APPROACH_SECTION not in readers:
        write_section(truth_p, "readers", {**readers, APPROACH_SECTION: READER_APPROACH})
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in {APPROACH_SECTION}")
    return n


def write(res, out=OUT):
    heads = res["heads"]
    for h in res["cars"]:    # (a stop line on an edge before its approach's own: whose head it is, city_lanes.head_of)
        if tuple(h["_app"]) != (h["stop"][0], h["stop"][2]):
            h["app"] = [int(v) for v in h["_app"]]
    prov = sources.stamp("city_heads.py", {"heads": sources.entry(
        "signals", [len(heads), len(heads)], "heads")})
    doc = {"format": FORMAT, "graph": res["graph"], "roads": res["roads"], "placement": res["placement"],
           "heads": [{k: v for k, v in h.items() if not k.startswith("_")} for h in heads + res["cars"] + res["walkers"]],
           "noEnds": res["noEnds"], "footways": res["footways"], "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stats", action="store_true", help="the counts per line and for the city; writes nothing")
    ap.add_argument("--review", action="store_true", help="the review set, reports/review/" + SET)
    ap.add_argument("--import", dest="imp", action="store_true", help="its answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    ap.add_argument("--street-review", action="store_true", help="the car and walkers' heads' set, reports/review/" + STREET_SET)
    ap.add_argument("--street-places", action="store_true", help="only the named places' cards (STREET_PLACES), put into that set")
    ap.add_argument("--street-import", action="store_true", help="its answers into data/truth.json " + STREET_SECTION)
    ap.add_argument("--approach-review", action="store_true", help="places with two tram heads or more, reports/review/" + APPROACH_SET)
    ap.add_argument("--approach-import", action="store_true", help="its answers into data/truth.json " + APPROACH_SECTION)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.street_import:
        street_import(reviews=a.reviews)
        return 0
    if a.approach_import:
        approach_import(reviews=a.reviews)
        return 0
    res = build()
    if a.stats:
        print(table(stats(res)))
        print(table(street_stats(res)))
        signal_carriers.report(res["heads"] + res["cars"] + res["walkers"], res["ground"], res["net"], res["R"])
        return 0
    if a.street_places:
        write_street_places(res)
        return 0
    if a.street_review:
        write_street_set(res)
        return 0
    if a.approach_review:
        write_approach_set(res)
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
