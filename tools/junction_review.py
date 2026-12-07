# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which of OSM's road nodes are one junction, on the orthophoto (#16): the cards that calibrate tools/street_graph.py's
junction rule, and their answers into data/truth.json.

    python -P -E tools/junction_review.py            # reports/review/street-junctions.json
    python -P -E tools/junction_review.py --import   # the answers into data/truth.json streetJunctions

A junction is where a car, once past its stop line, drives on without stopping again. OSM draws one as several nodes (a
dual carriageway's crossing is four), which street_graph.junctions joins where a short edge links two nodes of three
edges or more (street_graph.joins: JOIN m, JOIN_ONE one-way or a link; never across a stop line or crossing mapped on
the edge). No source in the snapshot says where one junction ends: OSM's signals carry no controller's number and the
survey has no road markings. So a card a sample of the main streets' joining edges, BANDS m long, PER a band and kind
(one-way, two-way), by a fixed hash of the edge's two OSM nodes; and every joining edge at the junctions the maintainer
named as known (PLACES): one junction or two. The answers are facts keyed by the two nodes, which the build follows
whatever the rule (street_graph.junction_facts), and --import prints them by band: where the answers flip is the cap.
"""
import argparse
import json
import math
import os
import sys
import time
import zlib
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import street_graph as sg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUE, LINE, SET, KIND = 16, "17", "street-junctions.json", "junction join"
ONE = "one junction: a car drives on between them, no stop line"
ONE_STOP = "one junction, but a stop line between: cars wait on this edge under the same signals"
TWO = "two junctions: a stop line between them, or a place a car waits"
UNSURE = "unsure"
OPTIONS = [ONE, ONE_STOP, TWO, UNSURE]
# The maintainer's notes on the first set's answers, read (2026-12-07; the unclear ones checked on the orthophoto):
# {id: (join, stop, why)}, `stop` the OSM node the cars on the edge wait before, or True each way it is driven. One
# junction is one controller: a large junction's inner link may still carry a stop line (Ohrada, Kbelská, Spojovací).
NOTED = {
    "junction@306268240-306268750": (True, True, "one junction, a stop line between"),
    "junction@344481243-344481246": (True, True, "one junction, a stop line between"),
    "junction@8705190881-8705246417": (True, True, "a stop line, the arm part of the larger junction"),
    "junction@21303849-8705246417": (True, True, "a stop line, the arm part of the larger junction"),
    "junction@21262875-30727076": (True, True, "a stop line, part of the larger junction"),
    "junction@306266916-344481243": (True, 306266916, "the stop line at the node's end: before the side entry's "
                                     "node, eastward (orthophoto)"),
    "junction@29527230-306266916": (True, None, "a side entry under the large junction, entered from the lane by it"),
    "junction@473232769-6269777213": (False, None, "an independent side arm: the far node a merge, the stop line at "
                                      "the near one (orthophoto)"),
    "junction@21311255-1464415432": (False, None, "an unrelated side street, not signalled"),
    "junction@25670170-475086063": (False, None, "independent arms, no signals, no stop line"),
    "junction@25936259-421940785": (False, None, "a T junction and a private property's gate across the street, "
                                    "unsignalled (orthophoto)"),
    "junction@25973399-371174513": (False, None, "the stop line at the south node, the main street's junction; the "
                                    "north node a parking lot's T (orthophoto)"),
}
BANDS = (10.0, 15.0, 20.0, 25.0, 30.0)    # m: the sample's bands of edge length (the caps tried: 15 and 20 m)
PER = 5    # cards a band and kind
MAIN = {c for c in sg.CLASSES if c.split("_")[0] in ("trunk", "primary", "secondary", "tertiary")}
# the junctions the maintainer named as known (2026-12-06): large ones, and a small one at Vozovna Žižkov; by the
# timetable's stop (its stops' middle, raw/PID_GTFS.zip); Kbelská is a bus stop, at Kbelská and Kolbenova
PLACES = (("Spojovací", "U694"), ("Vozovna Žižkov", "U837"), ("Ohrada", "U512"), ("Balabenka", "U12"),
          ("Kbelská", "U242"))
PLACE_REACH = 200.0    # m from the stop: its junctions' joining edges
PLACE_SHORT = 10.0     # m: the shortest edge asked about there (shorter ones every cap tried joins)
PLACE_LONG = 60.0      # m: the longest
PLACE_MAX = 8          # cards a place: the main streets' first, then the nearest
NOTE = ("The maintainer's word on which of OSM's road nodes are one junction (tools/junction_review.py, #16): `nodes` the "
        "two OSM nodes an edge of the road graph links, `join` whether they are one junction (one controller: a car "
        "drives on between them), `stop` where cars still wait on the edge inside it (the OSM node they wait before, "
        "or true each way the edge is driven); tools/street_graph.py junction_facts joins or parts them whatever its "
        "rule says, junction_stops makes the edge an approach of its own junction.")
READER = ("tools/street_graph.py junction_facts: two of OSM's road nodes one junction or two, whatever the rule; "
          "tools/junction_review.py --import writes it (#16)")


def place_points(root=ROOT):
    """{name: (x, y)} of PLACES: the middle of the timetable's stops of each."""
    import csv
    import io
    import zipfile
    import geo
    F = geo.Frame()
    want = {code: name for name, code in PLACES}
    pts = defaultdict(list)
    with zipfile.ZipFile(os.path.join(root, "raw", "PID_GTFS.zip")) as z, z.open("stops.txt") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")):
            code = r["stop_id"].split("Z")[0]
            if code in want and r.get("location_type", "0") in ("", "0"):
                pts[want[code]].append((float(r["stop_lat"]), float(r["stop_lon"])))
    out = {}
    for name, ll in pts.items():
        x, y = F.xy([q[0] for q in ll], [q[1] for q in ll])
        out[name] = (float(sum(x) / len(x)), float(sum(y) / len(y)))
    return out


def key(G, e):
    a, b = sg.pair(G, e)
    return f"junction@{a}-{b}"


def candidates(res):
    """The edges between two nodes of three edges or more that a junction may join: [(edge index, edge)]."""
    R = res["roads"]
    out = []
    for ei, e in enumerate(R.edges):
        if (R.nodes[e["a"]]["n"] >= 3 and R.nodes[e["b"]]["n"] >= 3 and e["a"] != e["b"] and sg.pair(R, e)
                and not e["level"] and not sg.CLASSES[e["cls"]].startswith("motorway")):
            out.append((ei, e))
    return out


def pick(res, places, facts=()):
    """The cards' edges: {edge index: (band or None, place or None)}: the sample by band and kind, and the named places'."""
    R, held = res["roads"], res["held"]
    out = {}
    for name, (px, py) in places.items():
        near = []
        for ei, e in candidates(res):
            mx, my = sg.point_at(e, e["length"] / 2)
            d = math.hypot(mx - px, my - py)
            cls = sg.CLASSES[e["cls"]]
            if d <= PLACE_REACH and PLACE_SHORT <= e["length"] <= PLACE_LONG and cls != "service":
                near.append((cls not in MAIN, d, ei))
        for *_, ei in sorted(near)[:PLACE_MAX]:
            out[ei] = (None, name)
    strata = defaultdict(list)
    for ei, e in candidates(res):
        cls = sg.CLASSES[e["cls"]]
        if ei in out or ei in held or cls not in MAIN or not BANDS[0] < e["length"] <= BANDS[-1]:
            continue
        if sg.pair(R, e) in facts:
            continue
        band = next(b for b in BANDS[1:] if e["length"] <= b)
        one = bool(e["oneway"]) or cls.endswith("_link")
        strata[(band, one)].append((zlib.crc32(key(R, e).encode()), ei))
    for (band, one), v in sorted(strata.items()):
        for _, ei in sorted(v)[:PER]:
            out[ei] = (band, None)
    return out


def card(res, ei, band, place):
    R = res["roads"]
    e = R.edges[ei]
    _, _, _, tags = R.ways[e["wi"]]
    cls = sg.CLASSES[e["cls"]]
    one = bool(e["oneway"]) or cls.endswith("_link")
    mx, my = sg.point_at(e, e["length"] / 2)
    now = sg.joins(R, e, ei in res["held"])
    j = res["of"][e["a"]]
    group = res["junctions"][j] if j >= 0 else [e["a"]]
    marks = [{"x": round(R.nodes[i]["xy"][0], 2), "y": round(R.nodes[i]["xy"][1], 2),
              "label": "the edge's end (OSM's node)", "color": "#ff9e31"} for i in (e["a"], e["b"])]
    marks += [{"x": round(R.nodes[i]["xy"][0], 2), "y": round(R.nodes[i]["xy"][1], 2),
               "label": "another node of the junction as the rule joins it now", "color": "#ffffff"}
              for i in group if i not in (e["a"], e["b"])]
    lines = [{"pts": [[round(x, 2), round(y, 2)] for x, y in e["pts"]], "color": "#ff9e31", "label": "the edge asked about"}]
    for k, f in enumerate(R.edges):
        if k != ei and ({f["a"], f["b"]} & {e["a"], e["b"]} or res["of"][f["a"]] == j >= 0 or res["of"][f["b"]] == j >= 0):
            lines.append({"pts": [[round(x, 2), round(y, 2)] for x, y in f["pts"]], "color": "#ffffff",
                          "label": sg.CLASSES[f["cls"]]})
    name = tags.get("name") or cls
    title = f"{place + ': ' if place else ''}{name}, {e['length']:.0f} m, {'one-way' if one else 'two-way'}"
    info = (f"Are the two orange nodes one junction? The rule {'joins' if now else 'parts'} them now "
            f"(an edge of {sg.JOIN:.0f} m or less joins, {sg.JOIN_ONE:.0f} m one-way or a link, never across a stop "
            f"line or crossing mapped on it). " + (f"A junction the maintainer named: {place}." if place else
                                                   f"The sample's band {band - 5:.0f}-{band:.0f} m."))
    return {"kind": KIND, "id": key(R, e), "title": title, "x": round(mx, 2), "y": round(my, 2), "mag": 1,
            "status": "review", "info": info, "options": OPTIONS, "marks": marks, "lines": lines,
            "nodes": list(sg.pair(R, e)), "length": round(e["length"], 1), "cls": cls, "oneway": int(one),
            **({"band": band} if band else {}), **({"place": place} if place else {}), "now": int(now)}


def built(root=ROOT):
    """The road graph as the build makes it, with the facts already given."""
    import city_tiles
    import geo
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    cells = set(city_tiles.tiles(city_tiles.edges(g)))
    ways, tram_nodes, tagged = sg.read_osm(cells, geo.Frame().xy)
    facts = sg.junction_facts(root)
    return sg.build(ways, tram_nodes, tagged, g, log=lambda *a: None, junction_facts=facts), facts, g


def write_set(root=ROOT):
    res, facts, g = built(root)
    places = place_points(root)
    chosen = pick(res, places, facts)
    found = [card(res, ei, band, place) for ei, (band, place) in sorted(chosen.items())]
    found = [c for c in found if tuple(c["nodes"]) not in facts]
    path = os.path.join(root, "reports", "review", SET)
    if not found:
        if os.path.exists(path):
            os.remove(path)
        print(f"{SET}: no card")
        return None
    from atomic import replacing
    out = {"schema": 1, "issue": ISSUE, "line": LINE, "graph": g["build"],
           "title": "Which of OSM's road nodes are one junction: the cap of the junction rule",
           "rule": "Are the two orange nodes one junction (one set of signals), and do cars wait on the edge between them?",
           "places": {k: [round(v[0], 2), round(v[1], 2)] for k, v in places.items()}, "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    n = defaultdict(int)
    for c in found:
        n[c.get("place") or f"{c['band'] - 5:.0f}-{c['band']:.0f} m {'one-way' if c['oneway'] else 'two-way'}"] += 1
    print(f"{path}: {len(found)} cards: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    return out


def fact(c, r, day):
    """A fact of an answer, or a str: why it is held. `stop` where cars wait on a joined edge (ONE_STOP, NOTED)."""
    v = r["v"]
    noted = NOTED.get(c["id"])
    if v not in (ONE, ONE_STOP, TWO) and not noted:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    source = f"maintainer, review reports/review/{SET}, {day} (#{ISSUE}): {v}" + (f"; note: {r['note']}" if r.get("note") else "")
    join, stop = (v in (ONE, ONE_STOP)), (True if v == ONE_STOP else None)
    if noted:
        join, stop = noted[0], noted[1]
        source += f"; read as {'one junction' if join else 'two junctions'}{', a stop line between' if stop else ''}: {noted[2]}"
    return {"id": c["id"], "nodes": c["nodes"], "join": join, **({"stop": stop} if stop else {}), "length": c["length"], "cls": c["cls"],
            "oneway": c["oneway"], **({"place": c["place"]} if c.get("place") else {}), "x": c["x"], "y": c["y"],
            "source": source}


def calibration(facts):
    """The answers by band and kind: [(band, one-way, one, two)], and the named places' [(place, one, two, the longest one)]."""
    by, at = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0, 0.0])
    for f in facts:
        if f.get("place"):
            q = at[f["place"]]
            q[0 if f["join"] else 1] += 1
            if f["join"]:
                q[2] = max(q[2], f["length"])
            continue
        band = next((b for b in BANDS[1:] if f["length"] <= b), None)
        if band:
            by[(band, f["oneway"])][0 if f["join"] else 1] += 1
    return ([(b, o, v[0], v[1]) for (b, o), v in sorted(by.items())],
            [(p, v[0], v[1], v[2]) for p, v in sorted(at.items())])


def do_import(root=ROOT, reviews=None):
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
    facts = {f["id"]: f for f in truth.get("streetJunctions", {}).get("facts", [])}
    n = 0
    for i, r in sorted(newest_answers(folder, KIND, found).items()):
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = fact(found[i], r, day)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        facts[i] = got
        n += 1
    section = {"note": NOTE, "facts": sorted(facts.values(), key=lambda f: f["id"])}
    if "streetJunctions" not in truth.get("readers", {}):
        write_section(truth_p, "readers", {**truth["readers"], "streetJunctions": READER})
    write_section(truth_p, "streetJunctions", section)
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in streetJunctions")
    bands, places = calibration(facts.values())
    for b, o, one, two in bands:
        print(f"  {b - 5:.0f}-{b:.0f} m {'one-way' if o else 'two-way'}: one junction {one}, two {two}")
    for p, one, two, longest in places:
        print(f"  {p}: one junction {one}, two {two}; the longest edge inside one {longest:.1f} m")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        do_import(reviews=a.reviews)
    else:
        write_set()
    return 0


if __name__ == "__main__":
    sys.exit(main())
