# SPDX-License-Identifier: AGPL-3.0-or-later
"""The driver's signs that are not speed plates, each where a rule or a fact puts it on the city's tracks (#1521).

    python -P -E tools/track_plates.py            # data/city.plates.json
    python -P -E tools/track_plates.py --lines    # and how many signs of each kind the five line games' routes pass

The speed and gradient boards are tools/edge_limits.py's (data/city.limits.json `signs`), the contact signs and the speed
switches' plates stand at the places of data/city.placement.json `switches`. Here, by rule:

- `insulator`: the section insulator's diamond (D 1/2 § 45.23) at each of the overhead line's section insulators, the
  supports DPP labels ÚD and a number (data/city.features.json `label`, #277). One a number, between its two tracks, read
  from both sides as the photos have most of them; beside the wire (BESIDE m right of it) where one track is near. Its
  kind is `section` unless a fact says `diode`: no source has it. A support's tracks are those its spans cross, and in a
  junction's web (tools/overhead_webs.py), where it has no span of its own, the wires the ropes tied to it hold, past a
  knot where one rope alone goes on (`by` `web`); one with no rope read and no span left takes the tracks round it (`by`
  `near`, within NEAREST m). One whose ropes lead to no wire so is reported and has no diamond.
- `receiver`: the radio receiver's sign (§ 45.1) where the simulation's receiver stands, RECEIVER m before each facing
  switch a tram may set (src/switchRadio.js), on every track that leads there: the regulation has it right of the track 25
  to 35 m before (data/truth.json `radio-switch-distances`), so 5 m or more nearer here. None for a speed switch, which its
  number plate marks (§ 46.1).
- `photo`: a sign only a photo shows (data/truth.json `trackSigns`, tools/sign_facts.py), at its fact's place.

The file: `plates` [{id, kind, edge, m, dir, at, rule, ...}] in the placement record's words
(docs/decisions/2026-12-09-placement-record.md): `kind` a face of assets/signs/atlas.json, `edge`, `m`, `dir` the track and
the way the sign is read (0: both ways), `at` [x, y] where a sign does not hang right of its track's clearance (the
diamonds), `twin` the other track [edge, m] a diamond hangs beside, `by` what gave a diamond its tracks where no span did and `on` that rope's or support's id, `mount` what a photo shows it on, `fact` its id in data/truth.json, `fixed` what the fact set over the rule.
`counts` by rule and kind. Built after the placement and the features (tools/rebuild.py); the page reads it with the
signs' plates on only (src/signPlates.js, off with `?gfx=nosigns`).
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import edge_limits  # noqa: E402
import features as layer  # noqa: E402
import overhead_webs  # noqa: E402
import sign_facts  # noqa: E402
import sources  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.plates.json")
FORMAT = 1
RECEIVER = 20.0        # m before the switch's tip (src/switchRadio.js RECEIVER: tools/test_track_plates.py holds them alike)
TWIN = (2.0, 6.0)      # m between the axes of two tracks one diamond hangs between
ALONG = 20.0           # degrees between two such tracks
BESIDE = 0.9           # m right of a single track's axis its diamond hangs
NEAREST = 25.0         # m from a support with neither span nor rope to its tracks (16.1 at the one there is, ÚD 102; the farthest of the 254 stands over 20)
SAME = 3.0             # m along an edge within which two receivers' signs are one
LINES = ("9", "17", "22", "23", "37")


def r2(v):
    return float(round(v, 2))


class Carried(NamedTuple):
    """A track a support carries: `off` m from the support, `on` the id of what carries it (the support by its own span, a
    rope), `by` what said so (None a span, `web`, `near`)."""
    edge: int
    m: float
    off: float
    on: str = ""
    by: str | None = None


def held(records):
    """{support's id: [Carried]} of every support a rope is tied to (tools/overhead_webs.py): the wires its own ropes hold;
    where they hold none, those of the rope that goes on from a rope's far knot, as long as it is the only one that does.
    [] where no wire is found so: a knot of three ropes or more does not say which the support carries."""
    ropes = [o for o in records if o["kind"] == overhead_webs.KIND]
    at = defaultdict(list)        # an end, a support or a web's knot -> [(rope, which of its ends)]
    for o in ropes:
        for k, end in enumerate(o["ends"]):
            if end is not None:
                at[end if isinstance(end, str) else (o["web"], end)].append((o, k))

    def wires(o, k, before):
        """The wires rope o holds, by their way from its end k and the `before` m of the ropes up to it."""
        long = math.dist(o["line"][:2], o["line"][2:])
        return [Carried(e, m, before + (long - d if k else d), o["id"], "web") for e, m, d, _ in o.get("holds") or ()]

    def onward(o, k):
        before = 0.0
        while True:   # (it ends: a way through knots of two ropes never comes back to one of them)
            before += math.dist(o["line"][:2], o["line"][2:])
            far = o["ends"][1 - k]
            on = [q for q in at[o["web"], far] if q[0]["id"] != o["id"]] if isinstance(far, int) else []
            if len(on) != 1:
                return []
            (o, k), = on
            if o.get("holds"):
                return wires(o, k, before)

    return {end: [q for o, k in tied for q in wires(o, k, 0.0)] or [q for o, k in tied for q in onward(o, k)]
            for end, tied in at.items() if isinstance(end, str)}


def insulators(G, features):
    """{ÚD number: [Carried]} of the supports so labelled, with every track they carry: those their spans cross and their
    ropes hold; for one with neither span nor rope those within NEAREST m. [] where there is none, and where a rope is tied
    to it and no wire is found along it: the tracks round it are then a guess the rope may contradict."""
    records = layer.records(features["groups"])
    ropes, by_label = held(records), defaultdict(list)
    for o in records:
        if o.get("label", "").startswith("ÚD"):
            by_label[o["label"]].append(o)
    out = {}
    for label, poles in by_label.items():
        on = [Carried(o["edge"], o["span"], o["lat"], o["id"]) for o in poles if o.get("edge") is not None]
        on += [Carried(e, m, lat, o["id"]) for o in poles for e, m, _, lat in o.get("also") or ()]
        on += [q for o in poles for q in ropes.get(o["id"], ())]
        if not on and not any(o["id"] in ropes for o in poles):
            on = [Carried(e, m, d, o["id"], "near") for o in poles for d, e, m in sign_facts.near_edges(G, o["x"], o["y"], NEAREST)]
        out[label] = on
    return out


def diamond_at(G, on):
    """(the Carried track nearest its support, x, y, twin) of a diamond among the tracks `on` [Carried]: between that track
    and the one beside it on the same rope or support (`twin` [edge, m]), else BESIDE m right of it (`twin` None)."""
    q = min(on, key=lambda q: (abs(q.off), q.edge))
    x, y = G.at(q.edge, q.m)
    hx, hy = sign_facts.heading(G, q.edge, q.m)
    twins = []
    for f in sorted({c.edge for c in on if c.on == q.on} - {q.edge}):
        d, t = sign_facts.project(G, f, x, y)
        fx, fy = sign_facts.heading(G, f, t)
        if TWIN[0] <= d <= TWIN[1] and abs(hx * fx + hy * fy) >= math.cos(math.radians(ALONG)):
            twins.append((d, f, t))
    if twins:
        _, f, t = min(twins)
        qx, qy = G.at(f, t)
        return q, (x + qx) / 2, (y + qy) / 2, [f, r2(t)]
    return q, x + hy * BESIDE, y - hx * BESIDE, None


def walk_back(G, e, m, d, back):
    """[(edge, m, dir)] `back` m before (e, m) for a tram running the way d, on every track that leads there."""
    out, todo, seen = [], [(e, m, d, back)], set()
    while todo:
        e, m, d, left = todo.pop()
        room = m if d > 0 else G.length[e] - m
        if room >= left:
            out.append((e, m - d * left, d))
            continue
        entry = edge_limits.end_key(e, 0 if d > 0 else 1)
        for k in G.passes.get(entry) or ():
            if (k, left - room) not in seen:
                seen.add((k, left - room))
                todo.append((k >> 1, G.length[k >> 1] if k & 1 else 0.0, 1 if k & 1 else -1, left - room))
    return sorted(out)


def receivers(G, switches):
    """The receivers' places: [{id, edge, m, dir}], one where two switches' lie within SAME m the same way."""
    out = []
    for rec in switches:
        if rec.get("speed"):
            continue
        for k, (e, m, d) in enumerate(walk_back(G, *rec["at"], rec.get("dir", 1), RECEIVER)):
            if any(q["edge"] == e and q["dir"] == d and abs(q["m"] - m) <= SAME for q in out):
                continue
            out.append({"id": f"receiver:{rec['id']}" + (f":{k}" if k else ""), "edge": e, "m": r2(m), "dir": d})
    return out


def face(fact):
    """The atlas's key of a fact's sign (tools/sign_atlas.py signs)."""
    parts = [fact["kind"]]
    if fact["kind"] == "risk":
        parts.append(str(fact["length"]))
    parts += [str(fact[k]) for k in ("v", "types", "arrow") if fact.get(k) is not None]
    return ":".join(parts)


def build(G, features, placement, truth, xy, log=print):
    """(plates, counts by rule and kind)"""
    known = [f for f in sign_facts.facts(truth) if f["kind"] not in sign_facts.SPEED]
    by_label = {f["label"]: f for f in known if f.get("label")}
    plates = []
    for label, on in sorted(insulators(G, features).items(), key=lambda q: (len(q[0]), q[0])):
        if not on:
            log(f"{label}: its support's ropes lead to no wire for certain, or no track lies within {NEAREST:g} m; no diamond "
                "(a fact with its place in data/truth.json trackSigns gives it one)")
            by_label.pop(label, None)
            continue
        q, x, y, twin = diamond_at(G, on)
        rec = {"id": label, "kind": "section", "edge": q.edge, "m": r2(q.m), "dir": 0, "at": [r2(x), r2(y)], "rule": "insulator"}
        if twin:
            rec["twin"] = twin
        if q.by:
            rec.update(by=q.by, on=q.on)
        f = by_label.pop(label, None)
        if f:
            rec.update(kind=f["kind"], fact=f["id"], fixed=["kind"])
        plates.append(rec)
    for label, f in by_label.items():
        log(f"data/truth.json trackSigns {f['id']}: no support is labelled {label}")
    plates += [{"id": q["id"], "kind": "receiver", "edge": q["edge"], "m": q["m"], "dir": q["dir"], "rule": "receiver"}
               for q in receivers(G, placement["switches"])]
    for f, e, m, d in sign_facts.placed(G, [f for f in known if f.get("heading") is not None], xy, log):
        plates.append({"id": f["id"], "kind": face(f), "edge": e, "m": r2(m), "dir": d, "rule": "photo", "fact": f["id"],
                       **({"mount": f["mount"]} if f.get("mount") else {})})
    for f in known:
        if f.get("heading") is None and not f.get("label"):
            plates += own_diamonds(G, f, xy, log)
    counts = Counter((p["rule"], p["kind"]) for p in plates)
    return plates, {rule: {k: n for (r, k), n in sorted(counts.items()) if r == rule} for rule in ("insulator", "receiver", "photo")}


def own_diamonds(G, f, xy, log):
    """The diamonds of an insulator no support is labelled for (a fact between its two tracks): one between them, or with
    `each` one right of each track, read the way its trams run."""
    x, y = (float(v) for v in xy(*f["at"]))
    near = sign_facts.near_edges(G, x, y, TWIN[1] / 2 + 1)
    if not near:
        log(f"data/truth.json trackSigns {f['id']}: no track near its place")
        return []
    if not f.get("each"):
        _, e, m = near[0]
        return [{"id": f["id"], "kind": f["kind"], "edge": e, "m": r2(m), "dir": 0, "at": [r2(x), r2(y)], "rule": "photo", "fact": f["id"]}]
    out = []
    for _, e, m in near[:2]:
        px, py = G.at(e, m)
        hx, hy = sign_facts.heading(G, e, m)
        # (trams keep right: the way in which the other track lies on the left)
        d = 1 if (x - px) * -hy + (y - py) * hx > 0 else -1
        out.append({"id": f"{f['id']}:{len(out)}", "kind": f["kind"], "edge": e, "m": r2(m), "dir": d,
                    "at": [r2(px + hy * d * BESIDE), r2(py - hx * d * BESIDE)], "rule": "photo", "fact": f["id"]})
    return out


def by_line(plates, limits, routes, lines=LINES):
    """{line: {kind: n}}: the signs read along the most frequent route of each line there and back, each sign once; a
    board by its kind (`limits` `signs`), those a photo gave apart (`…, photo`), a diamond by either of its two tracks."""
    out = {}
    for line in lines:
        boards, signs = set(), set()
        for way in (0, 1):
            some = [r for r in routes if r["route"] == line and r["direction"] == way and r.get("edges")]
            if not some:
                continue
            edges = [(e, 1 if d > 0 else -1, min(a, b), max(a, b)) for e, d, a, b in max(some, key=lambda r: r["trips"])["edges"]]
            came = [-1] + [edge_limits.end_key(e, 1 if d > 0 else 0) for e, d, _, _ in edges]
            for i, (e, d, lo, hi) in enumerate(edges):
                boards |= {k for k, b in enumerate(limits["signs"]) if b["at"][0] == e and b["dir"] == d and lo <= b["at"][1] <= hi and came[i] in b["from"]}
                signs |= {k for k, p in enumerate(plates) if p["dir"] in (0, d) and any(q == e and lo <= m <= hi for q, m in ((p["edge"], p["m"]), p.get("twin") or (None, 0)))}
        n = Counter(limits["signs"][k]["kind"] + (", photo" if limits["signs"][k].get("fact") else "") for k in boards)
        n.update(plates[k]["kind"] + (", photo" if plates[k]["rule"] == "photo" else "") for k in signs)
        out[line] = dict(sorted(n.items()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", action="store_true", help="the signs the five line games' routes pass, by kind")
    a = ap.parse_args()

    def load(name):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            return json.load(f)
    from geo import Frame
    G = edge_limits.Graph(load("city.graph.json"))
    features, placement = load("city.features.json"), load("city.placement.json")
    for name, d in (("features", features), ("placement", placement)):
        if d.get("graph") != G.build:
            raise SystemExit(f"data/city.{name}.json is of graph {d.get('graph')}, the graph is {G.build}: python -P -E tools/rebuild.py")
    plates, counts = build(G, features, placement, load("truth.json"), Frame().xy)
    n = {rule: sum(k.values()) for rule, k in counts.items()}
    prov = sources.stamp("track_plates.py", {"plates": sources.entry("furniture", [
        {"truth": n["photo"], "dtm-ti-wms": n["insulator"], "rule:placement": n["receiver"]}.get(level, 0)
        for level in sources.LAYERS["furniture"]], "signs")})
    out = {"format": FORMAT, "graph": G.build, "receiver": RECEIVER, "counts": counts, "plates": plates,
           "provenance": prov, "attribution": sources.attribution(prov)}
    with replacing(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"the driver's signs ({G.build}): {counts}; wrote {os.path.basename(OUT)} ({os.path.getsize(OUT) / 1000:.0f} kB)")
    if a.lines:
        for line, n in by_line(plates, load("city.limits.json"), load("city.routes.json")["routes"]).items():
            print(f"  line {line}: " + ", ".join(f"{k} {v}" for k, v in n.items()))


if __name__ == "__main__":
    main()
