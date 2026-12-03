# SPDX-License-Identifier: AGPL-3.0-or-later
"""The troughs beside the track beds, for the maintainer to review (#548).

    python -P -E tools/headless.py --lines 9,17,22,23,37 --checks canted --out reports/troughs
    python -P -E tools/bed_troughs.py --cards reports/troughs          # reports/review/bed-troughs-N.json
    python -P -E tools/bed_troughs.py --import                         # the answers into data/truth.json bedTroughReview

The `canted` check's `buriedRails` (tools/lint.js) measures every drawn track's bed: where the ground 1 m past its edge
lies lower than both the edge and the ground 4 m out, by 10 cm to 1 m, it is a trough. What it is the measure cannot
tell: a ditch or a cutting's foot is real, a missing retaining wall leaves the terrain sloping where a wall stands, and
our ground laid wrongly sinks a ring around the bed. So the places are reviewed (maintainer, #548): a screenshot on
line 37 showed a wall missing there.

A place: the deepest trough of its line within SAME m, CARD_CM deep or more (one on two lines' track is the first
line's). The places are reviewed by rule and sample (#729, tools/review_rule.py): a class by how the ground 4 m out
stands to the bed's edge (RULES, from the first answers), SAMPLE cards a class over the five lines and the rest decided
by its rule; an answer against a class's rule splits it, on the line's route or off it (NEAR), then by line. A place
answered is not asked again. The answers go to data/truth.json `bedTroughReview`, keyed by the place's lat/lon: `real`
(a ditch, a cutting: the measure leaves it), `wall` (a retaining wall missing there: evidence for the walls step),
`ours` (our ground is wrong: a defect of the ground under the beds), `unsure` (kept for its note, not asked again).
"""
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from atomic import replacing  # noqa: E402
import review_rule  # noqa: E402

LINES = "9,17,22,23,37"
CARD_CM = 40           # cm: a trough this deep gets a card (at 20 cm: 326 cards on the five lines)
SAME = 50              # m: troughs this near are one place (its deepest)
DONE = 15              # m: a card this near an answered place is not asked again
REAL, WALL, OURS, UNSURE = ("a ditch or a cutting: the ground is right", "a retaining wall is missing here",
                            "our ground is wrong here (sunk around the bed)", "unsure")
ANSWER = {REAL: "real", WALL: "wall", OURS: "ours", UNSURE: "unsure"}
# the classes, by how the ground 4 m out stands to the bed's edge (`rise`), and the answer each one's rule takes; the first
# answers (2026-11, lines 9, 23 and 37): no trough answered a ditch; the two answered a wall missing had the ground 4 m
# out 2.5 m up, and an unsure one at 1.5 m saw a wall beyond the sidewalk; the seven answered our ground had it within
# 30 cm, and the unsure ones there named a shelter's footprint, stairs to an underpass, a sign gantry's base, a kerb
HIGH, LEVEL = 1.0, 0.5   # m
NEAR = 10                # m off the line's route: a trough on its own track (the first split)
RULES = {"wall": f"the ground 4 m out stands {HIGH:.0f} m or more over the bed's edge: a retaining wall is missing there",
         "level": f"the ground 4 m out within {LEVEL * 100:.0f} cm of the bed's edge: no ditch, our ground is sunk around the bed",
         "other": None}
RULE_ANSWER = {"wall": "wall", "level": "ours"}
SET_RULE = ("Troughs beside the beds by how the ground 4 m out stands to the bed's edge: a sample of each class is asked, "
            "the rest follow the class's rule")
READER = ("tools/bed_troughs.py (an answered place gets no card); reference for the walls step (`wall`) until an issue "
          "reads it")
TRUTH_NOTE = ("The user's answers to the bed trough review (reports/review/bed-troughs-N.json, tools/bed_troughs.py, "
              "#548), by the place's lat/lon: `real` is a ditch or a cutting (the trough measure leaves it), `wall` a "
              "retaining wall missing there, `ours` our ground sunk around the bed, `unsure` not known from the imagery "
              "(kept for its note; not asked again).")


def find(o, key):
    """The first value under key anywhere in o."""
    if isinstance(o, dict):
        if key in o:
            return o[key]
        o = list(o.values())
    if isinstance(o, list):
        for v in o:
            x = find(v, key)
            if x is not None:
                return x
    return None


def places(troughs, card_cm=CARD_CM, same=SAME):
    """The troughs ([x, y, depth m, track, rise m]) as places: the deepest first, none within `same` m of a deeper
    one, `card_cm` deep or more."""
    out = []
    for t in sorted(troughs, key=lambda t: -t[2]):
        if t[2] * 100 < card_cm:
            break
        if all(math.hypot(t[0] - o[0], t[1] - o[1]) >= same for o in out):
            out.append(t)
    return out


def card(line, t, frame, stops_near):
    x, y, depth, track, rise = (list(t) + [None])[:5]
    lat, lon = (float(v) for v in frame.ll(x, y))
    beyond = ("the ground 4 m out stands {:.0f} cm over the bed's edge".format(rise * 100) if rise is not None and rise > 0
              else "the ground 4 m out lies {:.0f} cm under the bed's edge".format(-rise * 100) if rise is not None else "")
    return {
        "kind": "bed trough", "id": f"trough-{lat:.5f}-{lon:.5f}", "line": line, "x": x, "y": y,
        "mag": round(depth * 100), "status": "review", "place": [round(lat, 6), round(lon, 6)],
        "marks": [{"x": x, "y": y, "label": "the trough", "color": "#3e9dff"}],
        "options": [REAL, WALL, OURS, UNSURE],
        "info": f"{stops_near}: beside track {track}'s bed the ground 1 m past its edge lies {depth * 100:.0f} cm under "
                f"the edge and under the ground 4 m out" + (f" ({beyond})" if beyond else "") +
                ". What is there in reality: a ditch or a cutting's side, a retaining wall, or is our ground sunk "
                "around the bed?"}


def klass(t):
    """A trough's class ([x, y, depth, track, rise]): by its rise, the ground 4 m out over the bed's edge (m)."""
    rise = t[4] if len(t) > 4 else None
    return "other" if rise is None else "wall" if rise >= HIGH else "level" if abs(rise) < LEVEL else "other"


def near_stop(data, x, y):
    """Where (x, y) is: the nearest route position and the stop nearest to it, and how far off the route."""
    d, s = route_at(data, x, y)
    st = min(data["stops"], key=lambda q: abs(q["s"] - s))
    return f"near {st['name']} (route s {s:.0f}, {d:.0f} m off the route)"


def route_at(data, x, y):
    """(m off the line's route, the route position nearest) of (x, y)."""
    best, s0 = None, 0.0
    p = data["path"]
    for a, b in zip(p, p[1:]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey) or 1e-9
        u = max(0.0, min(1.0, ((x - a[0]) * ex + (y - a[1]) * ey) / L / L))
        d = math.hypot(x - a[0] - ex * u, y - a[1] - ey * u)
        if best is None or d < best[0]:
            best = (d, s0 + u * L)
        s0 += L
    return best


def plan(every, answers):
    """(the classes over the five lines, {id: class} of the places that get a card, the classes' leaves): every place
    ({line, t, off, card}) by its class, those answered (answers: [((x, y), answer)], within DONE m) as verdicts."""
    members, verdicts, by = {c: [] for c in RULES}, {}, {}
    for e in every:
        k, cls = e["card"]["id"], klass(e["t"])
        members[cls].append(k)
        by[k] = e
        a = next((v for xy, v in answers if math.hypot(e["t"][0] - xy[0], e["t"][1] - xy[1]) < DONE), None)
        if a is not None:
            verdicts[k] = None if a == "unsure" or cls not in RULE_ANSWER else a == RULE_ANSWER[cls]
    splits = [("route", lambda k: "on" if by[k]["off"] <= NEAR else "off"),
              ("line", lambda k: by[k]["line"])]
    leaf = {}
    classes, ask, _ = review_rule.plan(members, RULES, verdicts, {c: splits for c in RULES if RULES[c]}, leaf=leaf)
    return classes, ask, leaf, verdicts


def cards(folder, lines, frame=None):
    if frame is None:
        from geo import Frame
        frame = Frame()
    F = frame
    truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))
    answers = [(F.xy(*a["place"]), a["answer"]) for a in (truth.get("bedTroughReview") or {}).get("answers", [])]
    # (a place on two lines' track is asked once, on the first line: lines 22 and 23 share Malostranská to Klárov)
    every, taken = [], []
    for line in sorted(lines, key=int):
        r = json.loads((ROOT / folder / f"line{line}-canted.json").read_text(encoding="utf-8"))
        b = find(r, "buriedRails")
        if not b or "all" not in (b.get("sunken") or {}):
            sys.exit(f"{folder}/line{line}-canted.json: no trough places (run the canted check with this lint.js)")
        data = json.loads((ROOT / "data" / f"line{line}.json").read_text(encoding="utf-8"))
        for t in places(b["sunken"]["all"]):
            if any(math.hypot(t[0] - d[0], t[1] - d[1]) < SAME for d in taken):
                continue
            taken.append((t[0], t[1]))
            every.append({"line": line, "t": t, "off": route_at(data, t[0], t[1])[0],
                          "card": card(line, t, F, near_stop(data, t[0], t[1]))})
    classes, ask, leaf, verdicts = plan(every, answers)
    for c in classes:
        print(f"  {c['class']}: {c['members']} places, {c['answered']} answered ({c['against']} against the rule)"
              + (f", split by {c['splitBy']}" if c.get("into") else f", {c['cards']} cards, {c['byRule']} by the rule"))
    for line in sorted(lines, key=int):
        mine = [e["card"]["id"] for e in every if e["line"] == line]
        cs = [{**e["card"], "class": ask[e["card"]["id"]]} for e in every if e["line"] == line and e["card"]["id"] in ask]
        p = ROOT / "reports" / "review" / f"bed-troughs-{line}.json"
        if not cs:   # (a set with no card left goes, #729)
            if p.exists():
                p.unlink()
            print(f"line {line}: no cards")
            continue
        body = {"schema": 1, "issue": 548, "line": line, "title": "Troughs beside the track beds: ditch, wall or our ground",
                "rule": SET_RULE, "classes": review_rule.restrict(classes, leaf, verdicts, ask, mine), "findings": cs}
        with replacing(p, "w", encoding="utf-8", newline="\n") as f:
            json.dump(body, f, ensure_ascii=False, indent=1)
        print(f"line {line}: {len(cs)} cards of {len(mine)} places")


def do_import(lines, reviews, frame=None):
    """Each card's newest answer into data/truth.json. An answer to a card no set holds now (a set written again since, by
    rule and sample or on a new build, #729) is taken at its own place: the answer keeps the card's x, y."""
    found, newest, gone = {}, {}, {}
    for line in lines:
        cp = ROOT / "reports" / "review" / f"bed-troughs-{line}.json"
        if cp.exists():
            for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]:
                found.setdefault(c["id"], c)
        ap = ROOT / reviews / f"line{line}.json"
        if ap.exists():
            a = json.loads(ap.read_text(encoding="utf-8"))
            items = a.get("items", a) if isinstance(a, dict) else a
            for r in (items.values() if isinstance(items, dict) else items):
                if r.get("kind") == "bed trough" and r.get("v") in ANSWER and str(r.get("id", "")).startswith("trough-"):
                    if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                        newest[r["id"]] = r
                        if r["id"] not in found and isinstance(r.get("x"), (int, float)) and isinstance(r.get("y"), (int, float)):
                            gone[r["id"]] = (line, r["x"], r["y"])
    newest = {i: r for i, r in newest.items() if i in found or i in gone}
    if any(i not in found for i in newest):
        if frame is None:
            from geo import Frame
            frame = Frame()
        for i in newest:
            if i not in found:
                line, x, y = gone[i]
                found[i] = {"line": line, "place": [round(float(v), 6) for v in frame.ll(x, y)]}
    truth_p = ROOT / "data" / "truth.json"
    sec = json.loads(truth_p.read_text(encoding="utf-8")).get("bedTroughReview", {})
    got = {a["id"]: a for a in sec.get("answers", [])}
    for i, r in newest.items():
        c = found[i]
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        got[i] = {"id": i, "line": c["line"], "place": c["place"], "answer": ANSWER[r["v"]],
                  **({"note": r["note"]} if r.get("note") else {}),
                  "source": f"user, bed trough review (reports/review/bed-troughs-{c['line']}.json), {day} (#548)"}
    from cross_level import write_truth
    write_truth(truth_p, {"note": TRUTH_NOTE, "answers": sorted(got.values(), key=lambda a: a["id"])}, "bedTroughReview")
    readers = json.loads(truth_p.read_text(encoding="utf-8"))["readers"]
    if "bedTroughReview" not in readers:
        write_truth(truth_p, {**readers, "bedTroughReview": READER}, "readers")
    print(f"data/truth.json bedTroughReview: {len(got)} answers ({len(newest)} from this import)")


def main():
    lines = (sys.argv[sys.argv.index("--lines") + 1] if "--lines" in sys.argv else LINES).split(",")
    if "--cards" in sys.argv:
        cards(sys.argv[sys.argv.index("--cards") + 1], lines)
    elif "--import" in sys.argv:
        do_import(lines, sys.argv[sys.argv.index("--reviews") + 1] if "--reviews" in sys.argv else "reports/reviews")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
