# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's points inside a deck's outline: on the deck, or on the street under it? (#1174 point 2)

    python -P -E tools/deck_points_review.py             # the counts, and reports/review/deck-points.json
    python -P -E tools/deck_points_review.py --import    # its answers into data/truth.json deckPoints

The survey's points (covers, inlets, lights, poles, signs; data/city.features.json) carry no level. A point inside a
deck's outline (the survey's areas of level 1 or more as the page reads them) whose deck stands more than
tools/tile_features.py DECK_OVER m over the tiles' ground there may lie on the deck or on the ground under it
(tile_features.py Decks, on_decks). Over the water or ground the survey has no surface for, the build lays it on the
deck (src/terrain.js deckOver's rule for a line's own world, #1138); over a surveyed street it keeps the ground's
height until this set calibrates a rule.

**The set, by rule and sample** (tools/review_rule.py, #729): a class a group of kinds (tile_features.py GROUPS) and
what lies under the deck (`open`, `street`); every class's rule is "on the deck", the build's for `open` and the
issue's proposal for `street`. An answer against a class's rule splits it by the deck's class, then by the kind. A
card shows the point and the deck's outline and asks where it lies.

**The answers** become facts in data/truth.json `deckPoints` by the point's id, which tile_features.py reads: the
maintainer's word on a point stands over any rule.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_features as tf  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUE, LINE, SET, KIND = 1174, "17", "deck-points.json", "deck point"
SECTION = "deckPoints"
ON, UNDER, UNSURE = "on the deck: on the bridge or the raised surface", "under the deck: on the ground or the street below", "unsure"
RULES = {"open": "on the deck: under it the survey has the water or no surface (the build's rule, #1138's deckOver)",
         "street": "on the deck, though the survey has a street under it too (the issue's proposal; until it is "
                   "confirmed the build keeps these on the ground)"}
NAMES = {"cover": "covers and inlets", "light": "lights on poles", "post": "poles, signs and bollards", "other": "other things"}
READER = ("tools/tile_features.py on_decks: a survey point inside a deck's outline lies on the deck (`deck`) or on the "
          "ground under it (`ground`) as the maintainer answered, over any rule; tools/deck_points_review.py --import "
          "writes it (#1174)")


def members(root=ROOT):
    """[point] inside a deck's outline over the ground (tile_features.Decks.over): id, kind, group, x, y, the ground's
    height, the deck's class, height, index and outline, and what lies under it; with the Decks."""
    from tile_objects import CityGround
    import tile_file
    with open(os.path.join(root, "data", "city.features.json"), encoding="utf-8") as f:
        features = json.load(f)
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        decks = tf.Decks(json.load(f)["areas"])
    groups = [g for g in features["groups"] if len(g["id"]) and g["kind"] not in tf.NOT_ON_DECKS]
    rec = [(g, i) for g in groups for i in range(len(g["id"]))]
    xy = np.concatenate([np.asarray(g["xy"], float).reshape(-1, 2) for g in groups])
    gz = CityGround(tile_file.load_index())(xy[:, 0], xy[:, 1])   # (the ground asked once, tile by tile: tile_features.cut)
    out = []
    for k, o in enumerate(decks.over(xy[:, 0], xy[:, 1], gz)):
        if o is None:
            continue
        (g, i), (cls, zd, under, j) = rec[k], o
        out.append({"id": g["id"][i], "kind": g["kind"], "group": tf.GROUPS.get(g["kind"], "other"),
                    "x": round(float(xy[k, 0]), 2), "y": round(float(xy[k, 1]), 2), "gz": round(float(gz[k]), 2),
                    "deck": cls, "dz": round(zd, 2), "j": j, "under": under})
    return out, decks


def verdicts(points, truth):
    """{point id: whether the answer keeps its class's rule (on the deck)} of the points answered."""
    facts = {f["id"]: f for f in truth.get(SECTION, {}).get("facts", [])}
    return {p["id"]: facts[p["id"]]["on"] == "deck" for p in points if p["id"] in facts and facts[p["id"]].get("on")}


def card(p, cls, n, decks):
    poly = decks.decks.polys[p["j"]]
    if poly.geom_type != "Polygon":   # (an outline buffer(0) split in two: its largest part)
        poly = max(poly.geoms, key=lambda q: q.area)
    ring = [[round(float(a), 2), round(float(b), 2)] for a, b in poly.exterior.coords]
    return {"kind": KIND, "id": p["id"], "class": cls, "title": f"{p['kind']}: on the deck or under it? ({p['deck']}, {p['under']})",
            "x": p["x"], "y": p["y"], "mag": 1, "status": "review",
            "marks": [{"x": p["x"], "y": p["y"], "color": "#ffd60a", "label": f"the survey's {p['kind']}"}],
            "lines": [{"pts": ring, "color": "#3e9dff", "label": f"the deck's outline ({p['deck']}, {p['dz'] - p['gz']:.1f} m over the ground)"}],
            "options": [ON, UNDER, UNSURE],
            "info": (f"Does this {p['kind']} lie on the deck ({p['deck']}, {p['dz'] - p['gz']:.1f} m up) or under it? "
                     f"Under the deck the survey has {'the water or no surface' if p['under'] == 'open' else 'a street too'}. "
                     f"The rule ({RULES[p['under']]}) decides {n} points like it."),
            "pointKind": p["kind"], "deck": p["deck"], "under": p["under"], "dz": p["dz"], "gz": p["gz"]}


def write_set(points, decks, root=ROOT):
    import review_rule
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    by = defaultdict(list)
    for p in points:
        by[f"{p['under']}/{p['group']}"].append(p)
    of = {p["id"]: p for p in points}
    split = [("deck", lambda k: of[k]["deck"]), ("kind", lambda k: of[k]["kind"])]
    classes, cards, _ = review_rule.plan({c: [p["id"] for p in v] for c, v in sorted(by.items())},
                                         {c: RULES[c.split("/")[0]] for c in by}, verdicts(points, truth), {c: split for c in by})
    found = [card(p, c, len(v), decks) for c, v in sorted(by.items()) for p in v if p["id"] in cards]
    path = os.path.join(root, "reports", "review", SET)
    out = {"schema": 1, "issue": ISSUE, "line": LINE, "title": "Points on decks: on the bridge, or on the street under it",
           "rule": "Does this point lie on the deck or under it?", "classes": classes, "findings": found}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"{path}: {len(found)} cards; " + ", ".join(f"{c['class']} {c.get('members')} ({c.get('cards', 0)} cards)" for c in classes))
    return out


def fact(c, r, when):
    """The fact of card `c`'s answer `r`, or why it is held."""
    v = r["v"]
    if v not in (ON, UNDER) or v not in c["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    source = f"the maintainer's answer, reports/review/{SET} ({when}, #{ISSUE})" + (f"; note: {r['note']}" if r.get("note") else "")
    return {"id": c["id"], "kind": c["pointKind"], "x": c["x"], "y": c["y"], "on": "deck" if v == ON else "ground",
            "class": c["class"], "deck": c["deck"], "under": c["under"], "kept": v == ON, "answer": v, "source": source}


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
    facts = {f["id"]: f for f in truth.get(SECTION, {}).get("facts", [])}
    n = 0
    for i, r in sorted(newest_answers(folder, KIND, found).items()):
        when = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "undated"
        got = fact(found[i], r, when)
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        facts[i] = got
        n += 1
    note = ("A survey point inside a deck's outline, on the deck or on the ground under it, by the maintainer's answer on "
            f"tools/deck_points_review.py's set (#{ISSUE}), keyed by the point's id in data/city.features.json.")
    write_section(truth_p, SECTION, {"note": note, "facts": sorted(facts.values(), key=lambda f: f["id"])})
    with open(truth_p, encoding="utf-8") as f:
        readers = json.load(f).get("readers", {})
    if readers.get(SECTION) != READER:
        write_section(truth_p, "readers", {**readers, SECTION: READER})
    print(f"data/truth.json: {n} answers imported, {len(facts)} facts in {SECTION}")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help=f"its answers into data/truth.json {SECTION}")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        do_import(reviews=a.reviews)
        return
    t0 = time.time()
    points, decks = members()
    by = Counter((p["under"], p["group"]) for p in points)
    print(f"{len(points)} points inside a deck's outline more than {tf.DECK_OVER:g} m over the ground ({time.time() - t0:.0f} s)")
    for (u, g), c in sorted(by.items()):
        print(f"  {u}/{g} ({NAMES[g]}): {c}; by the deck's class " +
              ", ".join(f"{k} {v}" for k, v in Counter(p["deck"] for p in points if (p["under"], p["group"]) == (u, g)).most_common()))
    write_set(points, decks)


if __name__ == "__main__":
    main()
