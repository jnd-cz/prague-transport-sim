# SPDX-License-Identifier: AGPL-3.0-or-later
"""The poles the maintainer placed at a gate that the build would move over 1 m, or leave out, for their review (#1234): a
card a pole, the answers into data/truth.json `supportGates` `placed`.

    python -P -E tools/gate_feet_review.py            # reports/review/gate-feet.json
    python -P -E tools/gate_feet_review.py --import   # the answers (reports/reviews/city.json) into data/truth.json

tools/support_fit.py stands a gate's two feet square to the track at DPP's foot. Where that would take a pole the
maintainer placed on the orthophoto (`tractionPoles`) farther than its HOLD, or leave it out because DPP's own foot stands
beside it, the pole stays as placed and the build waits for the answer here. A card shows the placed pole (purple), where
the build would have it (green) and the supports round them (blue DPP's). **The answers:** the green place is right (the
pole goes there, or was DPP's foot a second time); mine stands where I put it (it stays); unsure (nothing is written). A
card with an answer is not made again. The eight of 2026-12-24 at Krejcárek were settled on two flights of the photo
(docs/knowledge.md, "The orthophoto shifts a raised deck").
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import support_fit as S  # noqa: E402
from city_stops_review import write_section  # noqa: E402

ROOT = S.ROOT
ISSUE, LINE, KIND = 1234, "city", "gate feet"
SET = os.path.join("reports", "review", "gate-feet.json")
FIT = "the green place is right"
STAYS = "mine is right: it stays where I placed it"
UNSURE = "unsure"
NEAR = 30.0     # m round a card's pole: the supports shown


def cards(points, held, placed=()):
    """A card a pole of `held` (tools/support_fit.py's report) without an answer in `placed`, the farthest first."""
    out = []
    for i, to, what in sorted(held, key=lambda h: -math.dist(points[h[0]][:2], h[1])):
        x, y, _, meta = points[i]
        if any(math.dist((q["x"], q["y"]), (x, y)) < 0.05 for q in placed):
            continue
        d = math.dist((x, y), to)
        twice = "second time" in what
        marks = [{"x": round(x, 2), "y": round(y, 2), "color": "#c070ff", "label": "your pole"},
                 {"x": round(to[0], 2), "y": round(to[1], 2), "color": "#3ad15b", "label": "where the build would have it"}]
        marks += [{"x": round(q[0], 2), "y": round(q[1], 2), "color": "#3e9dff" if q[3]["source"] == "dtm-ti-wms" else "#ffffff",
                   "label": ("DPP's pole " + (q[3].get("label") or "")).strip() if q[3]["source"] == "dtm-ti-wms" else "another placed pole"}
                  for k, q in enumerate(points) if k != i and not q[2] and math.dist(q[:2], (x, y)) <= NEAR and math.dist(q[:2], to) > 0.05]
        out.append({"kind": KIND, "id": f"gate-foot@{x:.2f},{y:.2f}", "title": f"{d:.1f} m: {'DPP has a foot beside it' if twice else 'off square to its gate'}",
                    "x": round(x, 2), "y": round(y, 2), "mag": round(d, 2), "status": "review", "marks": marks,
                    "options": [FIT, STAYS, UNSURE],
                    "info": ((f"DPP's own survey has a foot of a portal {d:.1f} m from the pole you placed (purple). The build would keep DPP's (green) and leave yours out."
                              if twice else
                              f"This pole you placed (purple) is one foot of a portal. A portal stands square across the tracks, which puts the foot {d:.1f} m away (green).")
                             + " The photo is right on the ground but shifts a raised deck, by 1 to 2.5 m on this bridge and the other way in another flight. Until you answer, your pole stays where it is. \"Unsure\" writes nothing.")})
    return out


def on_deck(found, edges, heights):
    """Each card's and each mark's `z`: the rail's height (data/city.heights.json) beside it. Without one review mode
    stands them on the ground under the bridge, and seen aslant the poles were in the track."""
    from loop_tracks_review import rail
    tracks = S.Tracks(edges)
    for q in [q for c in found for q in (c, *c["marks"])]:
        z = rail(heights, *tracks.nearest(q["x"], q["y"])[:2])
        if z is not None:
            q["z"] = round(z, 2)
    return found


def write_set(root=ROOT):
    from atomic import replacing
    points, *rest = S.load(root)
    _, rep = S.fit(points, *rest)
    found = cards(points, rep["held"], (rest[-2] or {}).get("placed", ()))
    with open(os.path.join(root, "data", "city.heights.json"), encoding="utf-8") as fh:
        on_deck(found, rest[0], json.load(fh))
    path = os.path.join(root, SET)
    if not found:   # (a set with no card left is deleted, #729)
        if os.path.exists(path):
            os.remove(path)
        print("no pole waits for an answer: no set")
        return found
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "title": "Gates' feet you placed that the build would move",
                   "rule": "Is the gate's foot at the green place?", "findings": found}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"{len(found)} cards -> {SET}")
    return found


def do_import(root=ROOT, reviews=None):
    """Each card's newest answer into `supportGates` `placed`; an unsure one, or one the set does not offer, writes nothing."""
    path, truth_p = os.path.join(reviews or os.path.join(root, "reports", "reviews"), "city.json"), os.path.join(root, "data", "truth.json")
    with open(os.path.join(root, SET), encoding="utf-8") as fh:
        found = {c["id"]: c for c in json.load(fh)["findings"]}
    items = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
        items = got.get("items", got) if isinstance(got, dict) else got
    newest = {}
    for r in items.values() if isinstance(items, dict) else items:
        if r.get("kind") == KIND and r.get("id") in found and r.get("t", 0) >= newest.get(r["id"], {}).get("t", 0):
            newest[r["id"]] = r
    with open(truth_p, encoding="utf-8") as fh:
        sec = json.load(fh)["supportGates"]
    placed, n = {(q["x"], q["y"]): q for q in sec.get("placed", ())}, 0
    for k, r in sorted(newest.items()):
        if r.get("v") not in (FIT, STAYS):
            print(f"  held: {k}: {r.get('v')}")
            continue
        c = found[k]
        placed[c["x"], c["y"]] = {"x": c["x"], "y": c["y"], "fit": r["v"] == FIT,
                                  "source": f"maintainer, gate feet review, {r.get('d') or r.get('t') or 'undated'} (#{ISSUE})"}
        n += 1
    if n:
        write_section(truth_p, "supportGates", {**sec, "placed": [placed[k] for k in sorted(placed)]})
    print(f"data/truth.json supportGates: {n} answers imported")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    if a.imp:
        do_import(reviews=a.reviews)
    else:
        write_set()


if __name__ == "__main__":
    main()
