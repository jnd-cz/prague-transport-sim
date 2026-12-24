# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram heads a rule change moved, for review by rule and sample (#1068, #729): a card a head, keyed by its OSM
node and the edge and way it stands on, and the answers into data/truth.json `tramSignals`, which the build reads
(tools/placement.py head_facts: build_line and city_placement).

    python -P -E tools/signal_review.py --before ../transport-game/data/city.placement.json   # the set
    python -P -E tools/signal_review.py --import    # the answers (reports/reviews/line*.json) into data/truth.json

`--before` is the city file of the build before the change (main's), the set's "after" data/city.placement.json as
this checkout built it. A head in use in one and not within SAME m on the same edge and way in the other is a
member of a class, each with the rule that decided it:
- `guards`: gone, its OSM signal stands for no head now (a car signal guarding no tram track at the street's level,
  or its crossing of the track passed);
- `junction`: gone, dropped inside the junction the tram has entered at a head (`inJunction`);
- `mapped`: new, OSM's head on the tram way, where it is mapped (`tramHead`);
- `crossing`: new, a signalled pedestrian crossing with no other signal within 45 m;
- `road`: new, a car signal's head where none stood before.
A head that moved over SAME m is asked where it stands now (its old place's node heads another record). Each class shows SAMPLE cards (tools/review_rule.py); an answer
against a class's rule asks every member of it (no key splits the classes). A card shows the head (red: before, gone;
green: after, new), its OSM signal, the track the tram comes along and runs on, and, for `junction`, the heads in use
within 60 m before it. It asks whether a tram head stands there for a tram running that way, and where: a gone head was removed rightly
or is missing, a new one is in its correct position, in a wrong one or false; missing and wrong place its stop line
and then the head itself on the map (the two can stand well apart: Erbenova's heads stand level with the middle of the zebra).

The import takes each card's newest answer (city_stops_review.newest_answers); unsure ones are held. A fact is
{id, node, edge, dir, toward: the way the tram runs (unit), head: bool, at: [x, y] the stop line placed, class, x, y,
pole: [x, y] the head itself, answer, source}: the build keeps or drops that node's head for a tram running within 60
degrees of `toward` (no `toward`: every way), whatever the rules say; a kept head is never dropped inside a junction,
and one with `at` has its stop line there (placement.head_at). `pole` is where the head stands, kept for drawing it.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUE, LINE, SET, KIND = 1068, "17", "tram-signals.json", "tram signal"
SAME = 8.0       # m: a head this near on the same edge and way is the same head (tools/city_placement.py SAME)
BEFORE_JUNCTION = 60.0   # m: the heads in use this far before a dropped one are shown with it
TRACK = (40.0, 15.0)     # m of track shown before and past a head
# the answers (the maintainer's, #1068): a gone head removed rightly or missing; a new one where it stands, elsewhere
# or none at all. Missing and elsewhere place two points on the map: the stop line, then the head itself (its pole or
# the mast's light, which can stand well apart from the stop line: Erbenova's, from the centre, stand level with the
# middle of the zebra, maintainer #1068)
GONE, MISSING = "removed rightly: no head here", "missing: click its stop line, then the head"
RIGHT, MOVED, FALSE = "correct position", "wrong position: click its stop line, then the head", "false: no head here"
UNSURE = "unsure"
PLACES = {MISSING: 2, MOVED: 2}
HEAD = {GONE: False, FALSE: False, MISSING: True, MOVED: True, RIGHT: True}
CLASSES = {   # class: (gone or new, its rule)
    "guards": ("gone", "an OSM car signal stands for a tram head only where what it guards (its road ahead, or a street or "
                       "footway meeting it) meets a tram track at the street's level, and not past the crossing it guards"),
    "junction": ("gone", "inside a junction the tram has entered at a head there is none, in any direction: the junction's "
                         "controller covers it whole (maintainer, #732, #1068)"),
    "mapped": ("new", "OSM's head on the tram way (railway=signal or a traffic signal there) is a head, where it is mapped"),
    "crossing": ("new", "a signalled pedestrian crossing over the track with no other signal within 45 m gives a head"),
    "road": ("new", "a car signal whose road or crossing meets the tram's track gives a head"),
}
NOTE = ("The maintainer's word on OSM's signals as tram heads (tools/signal_review.py, #1068): by the OSM node, the "
        "graph's edge and way the head stands on (`edge`, `dir`) and the way the tram runs there (`toward`, a unit "
        "vector in the city frame); `head` whether a head stands there for that tram (no `toward`: in every direction); `at` where its stop line is "
        "and `pole` where the head itself stands, placed on the map. "
        "tools/placement.py head_facts keeps or drops the node's head for a tram running within 60 degrees of "
        "`toward`, whatever its rules say, and stands it at `at`."
        " A `source` that says it was read on the orthophoto (#1487) is not the maintainer's own answer."
        " `lineWas`: where the build had the stop line a fact moved; `poleWas`: the pole a later answer replaced (tools/route_review.py, #1487).")
READER = ("tools/placement.py head_facts (tools/build_line.py, tools/city_placement.py): an OSM signal kept or dropped "
          "as a tram head; tools/signal_review.py --import writes it (#1068)")


def key(rec):
    """A head's stable identity: its OSM node, edge and way."""
    return f"{rec['id'].split('/')[-1]}@{rec['at'][0]}{'+' if rec['dir'] > 0 else '-'}"


def near(r, recs, tol=SAME):
    return [q for q in recs if q["at"][0] == r["at"][0] and q["dir"] == r["dir"] and abs(q["at"][1] - r["at"][1]) < tol]


def members(before, after, kinds):
    """{class: [(key, record, side)]}: the heads in use in one build and not the other. `kinds`: {OSM node: 'tram' on
    a tram way, 'crossing' a signalled crossing, None a car signal}."""
    live_b = [r for r in before if not r.get("drop")]
    live_a = [r for r in after if not r.get("drop")]
    junction = [r for r in after if r.get("drop") and r.get("rule") == "inJunction"]
    heads_after = {r["id"] for r in live_a}
    out = defaultdict(list)
    for r in live_b:
        if near(r, live_a):
            continue
        if near(r, junction):
            out["junction"].append((key(r), r, "before"))
        elif r["id"] not in heads_after:
            out["guards"].append((key(r), r, "before"))
    for r in live_a:
        if near(r, live_b):
            continue
        k = kinds.get(int(r["id"].split("/")[-1]))
        out["mapped" if k == "tram" else "crossing" if k == "crossing" else "road"].append((key(r), r, "after"))
    return {c: sorted(out.get(c, []), key=lambda m: m[0]) for c in CLASSES}


def verdicts(truth):
    """{key: whether the answer keeps its class's rule} of the facts this set wrote."""
    out = {}
    for f in truth.get("tramSignals", {}).get("facts", []):
        side = CLASSES.get(f.get("class"), (None,))[0]
        if side:
            out[f["id"]] = f["head"] == (side == "new") and "at" not in f
    return out


def card(net, cls, k, rec, n, lines_at, nodes, live_after):
    """The card of head `rec` (class `cls`, `n` members)."""
    side, rule = CLASSES[cls]
    e, m = rec["at"]
    d = rec["dir"]
    x, y = net.at(e, m)
    hx, hy = net.heading(e, m)
    hx, hy = hx * d, hy * d
    L = net.length[e]
    back, ahead = (max(0.0, m - TRACK[0]), min(L, m + TRACK[1])) if d > 0 else (min(L, m + TRACK[0]), max(0.0, m - TRACK[1]))
    node = int(rec["id"].split("/")[-1])
    marks = [{"x": round(x, 2), "y": round(y, 2), "color": "#ff3b30" if side == "gone" else "#34c759",
              "label": f"the head {'before the change (gone now)' if side == 'gone' else 'after the change (new)'}: {rec['rule']}"}]
    if node in nodes:
        nx, ny, tags = nodes[node]
        what = ("OSM's railway signal" if tags.get("railway") == "signal" else "OSM's signalled crossing"
                if tags.get("highway") == "crossing" else "OSM's traffic signal")
        marks.append({"x": round(nx, 2), "y": round(ny, 2), "color": "#ff9500", "label": f"{what} {node}"})
    if cls == "junction":
        for q in live_after:
            if q["at"][0] == e and q["dir"] == d and 0 < (m - q["at"][1]) * d < BEFORE_JUNCTION:
                qx, qy = net.at(*q["at"])
                marks.append({"x": round(qx, 2), "y": round(qy, 2), "color": "#ffffff",
                              "label": f"the head where the tram enters the junction ({q['rule']})"})
    track = [{"pts": [[round(a, 2), round(b, 2)] for a, b in net.cut(e, back, m)], "color": "#8e8e93",
              "label": "the tram comes along here"},
             {"pts": [[round(a, 2), round(b, 2)] for a, b in net.cut(e, m, ahead)], "color": "#0a84ff",
              "label": "and runs on this way"}]
    lines = sorted(lines_at.get((e, d), ()), key=lambda v: (len(v), v))
    yes_rule = side == "new"
    opts = [RIGHT, MOVED, FALSE, UNSURE] if yes_rule else [GONE, MISSING, UNSURE]
    return {"kind": KIND, "id": k, "title": f"{'gone' if side == 'gone' else 'new'}: {rec['rule']}, OSM {node}",
            "x": round(x, 2), "y": round(y, 2), "class": cls, "status": "review", "mag": 1,
            "lines": [t for t in track if len(t["pts"]) > 1], "marks": marks, "routes": lines,
            "node": node, "edge": e, "dir": d, "toward": [round(hx, 4), round(hy, 4)],
            # (the file's name the page reads, src/reviewFindings.js: its own `placeOptions` from a file placed nothing)
            "options": opts, "place_options": {o: n for o, n in PLACES.items() if o in opts},
            "info": (f"{'A head this change removed' if side == 'gone' else 'A head this change adds'} (lines "
                     f"{', '.join(lines) or 'none'}; the rule: {rule}; {n} such heads, the rest follow your answers here). "
                     f"Is there a tram head here, for a tram running along the blue line, and where are its stop line and the "
                     f"head itself? Placing them: first the stop line on the track, then the head (its pole, or the "
                     f"mast's light).")}


def write_set(before_path, root=ROOT):
    import city_placement as cp
    import osm_local
    import placement as pl
    import review_rule
    from geo import Frame
    d = cp.load(root)
    net = cp.Net(d["graph"])
    with open(before_path, encoding="utf-8") as f:
        before = json.load(f)
    with open(os.path.join(root, "data", "city.placement.json"), encoding="utf-8") as f:
        after = json.load(f)
    if before["graph"] != after["graph"] or after["graph"] != d["graph"]["build"]:
        raise SystemExit(f"the city files are of graphs {before['graph']}, {after['graph']}; the graph is {d['graph']['build']}")
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    F = Frame()
    ids = {int(r["id"].split("/")[-1]) for r in before["signals"] + after["signals"]}
    nodes, kinds = {}, {}
    tram_nodes = {n for w in osm_local.ways(lambda t: t.get("railway") in ("tram", "light_rail")) for n in w.get("nodes", ())}
    for el in osm_local.nodes(pl.signal_source):
        if el["id"] in ids:
            (x,), (y,) = F.xy([el["lat"]], [el["lon"]])
            nodes[el["id"]] = (float(x), float(y), el["tags"])
            kinds[el["id"]] = pl.signal_kind(el["tags"], (0, 0) if el["id"] in tram_nodes else None)
    lines_at = defaultdict(set)
    for r in d["routes"]["routes"]:
        for e, dd, *_ in r.get("edges", ()):
            lines_at[(e, dd)].add(str(r.get("route")))
    by = members(before["signals"], after["signals"], kinds)
    # (a head an answer placed may now stand where it stood before the change: it stays in its class, whose rule
    # the answer went against)
    # (a node the maintainer's word decides in every direction, as a junction whose signals were taken down, is not asked)
    whole = {f["node"] for f in truth.get("tramSignals", {}).get("facts", []) if not f.get("toward")}
    by = {c: [m for m in v if int(m[1]["id"].split("/")[-1]) not in whole] for c, v in by.items()}
    live = {key(r): r for r in after["signals"] if not r.get("drop")}
    have = {k for v in by.values() for k, _, _ in v}
    for f in truth.get("tramSignals", {}).get("facts", []):
        if f.get("class") in by and f["id"] not in have and f["id"] in live:
            by[f["class"]].append((f["id"], live[f["id"]], CLASSES[f["class"]][0] == "new" and "after" or "before"))
    done = verdicts(truth)
    classes, cards, _ = review_rule.plan({c: [k for k, _, _ in v] for c, v in by.items()},
                                         {c: CLASSES[c][1] for c in CLASSES}, done)
    live_after = [r for r in after["signals"] if not r.get("drop")]
    found = []
    for c, v in by.items():
        for k, rec, _ in v:
            if k in cards:
                found.append(card(net, c, k, rec, len(v), lines_at, nodes, live_after))
    path = os.path.join(root, "reports", "review", SET)
    if not found:
        if os.path.exists(path):
            os.remove(path)
        print(f"{SET}: no card")
        return None
    from atomic import replacing
    out = {"schema": 1, "issue": ISSUE, "line": LINE, "graph": after["graph"],
           "title": "Tram heads a rule changed: which of OSM's signals stand for a tram's head",
           "rule": "Is there a tram head here, for a tram running this way?", "classes": classes, "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"{SET}: {len(found)} cards")
    for c in classes:
        print(f"  {c['class']}: {c['members']} heads, {c['answered']} answered ({c['against']} against the rule), "
              f"{c['cards']} cards, {c['byRule']} by the rule")
    return out


def fact(c, r, when):
    """The fact of card `c`'s answer `r`, or why it is held."""
    v = r["v"]
    if v not in HEAD or v not in c["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    placed = [[round(r[f"px{k}"], 2), round(r[f"py{k}"], 2)] for k in ("", "2") if f"px{k}" in r]
    if len(placed) < PLACES.get(v, 0):
        return "its stop line and head were not both placed"
    where = {"at": placed[0], "pole": placed[1]} if PLACES.get(v) else {}
    return {"id": c["id"], "node": c["node"], "edge": c["edge"], "dir": c["dir"], "toward": c["toward"],
            "head": HEAD[v], **where, "class": c["class"], "x": c["x"], "y": c["y"],
            "answer": v, "source": f"the maintainer's answer, reports/review/{SET} ({when}, #{ISSUE})"}


def do_import(root=ROOT, reviews=None):
    import time
    from city_stops_review import newest_answers, write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    with open(truth_p, encoding="utf-8") as f:
        truth = json.load(f)
    path = os.path.join(root, "reports", "review", SET)
    if not os.path.exists(path):
        print(f"no {SET}")
        return 0
    with open(path, encoding="utf-8") as f:
        found = {c["id"]: c for c in json.load(f)["findings"]}
    facts = {f["id"]: f for f in truth.get("tramSignals", {}).get("facts", [])}
    n = 0
    for i, r in sorted(newest_answers(folder, KIND, found).items()):
        when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = fact(found[i], r, when)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        facts[i] = got
        n += 1
        print(f"  {i}: {r['v']}")
    section = {"note": truth.get("tramSignals", {}).get("note", NOTE), "facts": sorted(facts.values(), key=lambda f: f["id"])}
    if "tramSignals" not in truth.get("readers", {}):
        write_section(truth_p, "readers", {**truth["readers"], "tramSignals": READER})
    write_section(truth_p, "tramSignals", section)
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in tramSignals")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--before", help="the city file of the build before the change (main's data/city.placement.json)")
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        do_import(reviews=a.reviews)
    elif a.before:
        write_set(a.before)
    else:
        ap.error("--before or --import")
    return 0


if __name__ == "__main__":
    sys.exit(main())
