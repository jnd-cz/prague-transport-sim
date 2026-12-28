# SPDX-License-Identifier: AGPL-3.0-or-later
"""The way a switch's lamp shows where its ways part to both sides (#1252), for the maintainer's review, answered into
data/truth.json `switchLamps`.

    python -P -E tools/switch_lamps_review.py            # reports/review/switch-lamps.json
    python -P -E tools/switch_lamps_review.py --signals reports/lamp-directions.json   # test_city_lamps.py --audit output
    python -P -E tools/switch_lamps_review.py --import   # the answers (reports/reviews/*.json) into data/truth.json

**Why:** the page names a switch's ways by where they lead LEG_LOOK m on (src/cityLamps.js _names, as the free ride
names a corner's ways): the one most in line straight, the others left or right of it. Where the two ways part to
both sides, each at least Y_MIN degrees off the way in (a Y switch, a branch into a street that goes both left and
right), the lamp may show left and right with no straight one; the rule shows one as straight (the maintainer, #1252:
"branching to streets which go both left and right can be displayed as such, no straight lamp sign there"; the fans
of switches before a depot's hall often have no lamp, worked by hand).

**The rule ahead** (the maintainer, 2026-12-14, the answers in: "the signals were right all along, that points to
changing the switch aspect rule to read the same way ahead like the signals already do"): tools/city_placement.py
hang_lamps shows left and right where the two ways turn over 0.45 rad to opposite sides 30 m on (ways_ahead,
sides_ahead), as a signal's GO aspect reads the route. On graph dc3f5662 it gives all 32 switch records answered left
and right so, and none of the 7 answered straight as marked.

**A card** a facing switch of two ways parting to both sides (data/city.placement.json `switches`, the graph's ways)
that the rule ahead does not show left and right (it cannot tell), or whose answer the rule does not give (no lamp,
the other way straight, straight where the rule shows left and right): 19 of the 48 first cards, all answered;
keyed by its fork's place (lat, lon to 1e-5) and the heading of the way in: its ways drawn 30 m on in the colour of
the name the rule gives them, the way in grey. **The answers:** left and right (no straight); the way the rule names
straight is (as marked); the other way is; no lamp (worked by hand); unsure. Each goes into `switchLamps` `places`,
which tools/city_placement.py hang_lamps reads (`lampShows` on the switch's record: src/cityLamps.js draws it so).
"""
import argparse
import glob
import json
import math
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)

ROOT = Path(__file__).resolve().parent.parent
KIND, ISSUE, LINE, SET = "switch lamp", 1252, "city", "switch-lamps.json"
SIGNALS = "switch-lamp-signals.json"
LEG_LOOK = 14.0                 # m along a way for where it leads (src/cityLamps.js LEG_LOOK)
Y_MIN = 3.0                     # degrees off the way in, each of the two ways, for a card
DRAW = 30.0                     # m of each way drawn
COLORS = {"left": "#2c7be8", "straight": "#30d158", "right": "#e8452c"}
SIDES = "left and right: no straight"
RULE = "straight: the green way (as marked)"
OTHER = "straight: the other way"
NONE = "no lamp: worked by hand"
UNSURE = "unsure"
SHOWS = {SIDES: "sides", RULE: "rule", OTHER: "other", NONE: "none"}   # (the answer as the fact records it)
NEAR, TURN = 3.0, 30.0          # m and degrees: a fact holds for the switch whose fork lies this near, its way in this


def ways(net, g, rec):
    """The switch's fork, the way in's heading (unit) and its ways: [(name, angle in degrees, points DRAW m on)], named
    as src/cityLamps.js _names names them; None where it has not two ways."""
    a, b = g["edges"]["a"], g["edges"]["b"]
    t = rec["trunk"]
    node = (a if t & 1 == 0 else b)[t >> 1]

    def run(k, d):
        e, L = k >> 1, net.length[k >> 1]
        return net.cut(e, 0, min(L, d)) if k & 1 == 0 else net.cut(e, L, max(0.0, L - d))
    back = run(t, 3.0)
    (nx, ny), (px, py) = back[0], back[-1]
    hl = math.hypot(nx - px, ny - py) or 1e-9
    hx, hy = (nx - px) / hl, (ny - py) / hl
    out = []
    for i in range(len(a)):
        for k, n in ((i * 2, a[i]), (i * 2 + 1, b[i])):
            if n != node or k == t:
                continue
            q = run(k, DRAW)
            if len(q) < 2 or (q[1][0] - nx) * hx + (q[1][1] - ny) * hy <= 0:
                continue
            from shapely.geometry import LineString
            p = LineString(q).interpolate(min(LEG_LOOK, LineString(q).length))
            vx, vy = p.x - nx, p.y - ny
            out.append([None, math.degrees(math.atan2(hx * vy - hy * vx, hx * vx + hy * vy)), q])
    if len(out) != 2:
        return None
    k = min(range(2), key=lambda i: abs(out[i][1]))
    for i, w in enumerate(out):
        w[0] = "straight" if i == k else "left" if w[1] > out[k][1] else "right"
    return (nx, ny), (hx, hy), out


def parts(w):
    """Whether the two ways part to both sides, each Y_MIN degrees off the way in or more."""
    return w[0][1] * w[1][1] < 0 and min(abs(w[0][1]), abs(w[1][1])) >= Y_MIN


def fact_for(facts, frame, at, h):
    """The `switchLamps` fact for a switch whose fork is at `at` and whose way in heads `h` (unit), or None."""
    for f in facts:
        x, y = map(float, frame.xy(*f["at"]))
        fh = math.radians(f["heading"])
        if math.hypot(x - at[0], y - at[1]) <= NEAR and math.cos(fh) * h[0] + math.sin(fh) * h[1] >= math.cos(math.radians(TURN)):
            return f
    return None


def heading(h):
    return round(math.degrees(math.atan2(h[1], h[0])), 1)


def cards(switches, net, g, frame, facts=(), signals=None):
    """The cards: each facing switch whose two ways part to both sides where the rule ahead cannot tell, or whose
    answer it does not give. With signals, only the forks where a route and its switch disagree."""
    import city_placement as cp
    passes = cp.passes_of(g)
    out = []
    for rec in switches:
        rows = signals.get(rec["trunk"], []) if signals is not None else []
        if signals is not None and not rows:
            continue
        got = ways(net, g, rec)
        if not got or (not rows and not parts(got[2])):
            continue
        (x, y), h, w = got
        ahead = cp.sides_ahead(cp.ways_ahead(net, passes, rec["trunk"]))
        f = fact_for(facts, frame, (x, y), h)
        if not rows and ahead and (not f or f["shows"] == "sides"):
            continue
        la, lo = frame.ll(x, y)
        st = next(v for v in w if v[0] == "straight")
        turn = next(v for v in w if v[0] != "straight")
        card = {"id": f"switch@{float(la):.5f},{float(lo):.5f}>{heading(h):.0f}", "kind": KIND,
                "title": f"a switch parting {abs(st[1]):.0f}° {'left' if st[1] > 0 else 'right'} and {abs(turn[1]):.0f}° "
                         f"{'left' if turn[1] > 0 else 'right'}",
                "x": round(x, 2), "y": round(y, 2), "status": "review",
                "marks": [{"x": round(x, 2), "y": round(y, 2), "color": "#ffffff", "label": "the switch's fork"}],
                "lines": [{"pts": [[round(px, 2), round(py, 2)] for px, py in v[2]], "color": COLORS[v[0]],
                           "label": f"{v[0]} by the rule, {v[1]:+.0f}° {LEG_LOOK:.0f} m on"} for v in w]
                         + [{"pts": [[round(x - h[0] * DRAW, 2), round(y - h[1] * DRAW, 2)], [round(x, 2), round(y, 2)]],
                             "color": "#888888", "label": "the way in"}],
                "options": [SIDES, RULE, OTHER, NONE, UNSURE],
                "info": (f"What does this switch's lamp show for its two ways? The rule names the way most in line with the "
                         f"way in straight (green, {st[1]:+.0f}°) and the other {turn[0]} ({turn[1]:+.0f}°), measured "
                         f"{LEG_LOOK:.0f} m on. Where a branch goes both left and right, the lamp may show left and right "
                         f"with no straight. A fan before a depot's hall may have no lamp at all."),
                "heading": heading(h), "at": [round(float(la), 6), round(float(lo), 6)]}
        if rows:
            label = f"Switch {rec['number']}" if rec.get("number") else "Unnumbered switch"
            card["title"] = f"{label} and its signal"
            detail = []
            for row in rows:
                leg = row["leg"]
                px, py = net.at(leg >> 1, max(0, net.length[leg >> 1] - DRAW) if leg & 1 else min(DRAW, net.length[leg >> 1]))
                label = f"Lamp {row['lamp']}, signal {row['signal']}"
                card["marks"].append({"x": round(px, 2), "y": round(py, 2), "label": label, "color": "#ffffff"})
                detail.append(f"{label} on {', '.join(row['lines'])}.")
            card["info"] = (" ".join(detail) + " The signal can describe a bend beyond the fork. Which ways does the "
                            "switch lamp show? Green marks the leg closest to straight at the fork. Add a note if the "
                            "signal needs separate review. Unsure leaves the placement unchanged.")
        if f:
            card["recorded"] = {"v": next(k for k, v in SHOWS.items() if v == f["shows"]), "t": 0}
        out.append(card)
    return out


def load(root=ROOT):
    import city_placement as cp
    g = json.load(open(root / "data" / "city.graph.json", encoding="utf-8"))
    p = json.load(open(root / "data" / "city.placement.json", encoding="utf-8"))
    if p.get("graph") != g["build"]:
        sys.exit("data/city.placement.json is of another graph: tools/city_placement.py first")
    truth = json.load(open(root / "data" / "truth.json", encoding="utf-8"))
    return g, p, cp.Net(g), truth.get("switchLamps", {}).get("places", [])


def write_set(root=ROOT, audit=None):
    from geo import Frame
    g, p, net, facts = load(root)
    signals = None
    title = "Switch lamps where the ways part to both sides: left and right, or one straight"
    if audit is not None:
        import city_placement as cp
        if audit["graph"] != g["build"]:
            raise ValueError("lamp audit is of another graph")
        signals = {}
        passes = cp.passes_of(g)
        for row in audit["differences"]:
            if row["leg"] not in passes.get(row["trunk"], ()):
                raise ValueError(f"unknown leg of switch {row['trunk']}")
            signals.setdefault(row["trunk"], []).append(row)
        title = "Switch lamps that differ from a signal on the same approach"
    found = cards(p["switches"], net, g, Frame(), facts, signals)
    path = root / "reports" / "review" / (SET if signals is None else SIGNALS)
    if signals is not None and len(found) != len(signals):
        raise ValueError("not all signal differences have two-way forks for review")
    if not found:
        path.unlink(missing_ok=True)
        print("no switch lamps to review")
        return
    from atomic import replacing
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:   # (LF on every system, as the repository keeps it)
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "graph": g["build"], "answer_key": "id",
                   "title": title,
                   "findings": found}, fh, ensure_ascii=False, indent=1)
    print(f"{len(found)} cards ({sum(1 for c in found if c.get('recorded'))} answered) of {len(p['switches'])} facing switches")


def newest(reviews, found):
    """{card ID: the newest answer} of the cards `found` ({ID: card}) in every page's answers (reviews/*.json)."""
    out = {}
    for path in sorted(glob.glob(os.path.join(reviews, "*.json"))):
        try:
            a = json.loads(Path(path).read_text(encoding="utf-8"))
        except ValueError:
            continue
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items if isinstance(items, list) else ()):
            c = found.get(r.get("id")) if isinstance(r, dict) else None
            if c and r.get("kind") == KIND and r.get("v") in SHOWS:
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    return out


def apply(section, card, answer, note, day):
    """`switchLamps` with a card's answer: the switch's fact made or replaced."""
    places = section.setdefault("places", [])
    places[:] = [f for f in places if f["at"] != card["at"] or f["heading"] != card["heading"]]
    places.append({"at": card["at"], "heading": card["heading"], "shows": SHOWS[answer],
                   "source": f"user, review of switch lamps (reports/review/{card.get('source', SET)}), {day}" + (f": {note}" if note else "")})
    return section


NOTE = ("How a facing switch's lamp shows its two ways where they part to both sides (#1252): `at` its fork (lat, lon), "
        "`heading` the way in (degrees, east 0, north 90; the fact holds within 3 m and 30 degrees), `shows`: `sides` left and "
        "right with no straight, `rule` the way most in line straight as the rule has it, `other` the other way straight, "
        "`none` no lamp (worked by hand). From the maintainer's review (tools/switch_lamps_review.py).")


READER = ("tools/city_placement.py hang_lamps: a switch's record `lampShows` (src/cityLamps.js draws its lamp so); "
          "tools/switch_lamps_review.py --import writes it")


def do_import(reviews, truth_p=None, folder=None):
    """The newest answer of each card into data/truth.json switchLamps, those already recorded as they are."""
    truth_p = Path(truth_p or ROOT / "data" / "truth.json")
    found = {}
    for name in (SET, SIGNALS):
        path = Path(folder or ROOT / "reports" / "review") / name
        if path.exists():
            for card in json.loads(path.read_text(encoding="utf-8"))["findings"]:
                found[card["id"]] = dict(card, source=name)
    reviews = Path(reviews) if Path(reviews).is_absolute() else ROOT / reviews
    truth = json.loads(truth_p.read_text(encoding="utf-8"))
    section = truth.get("switchLamps") or {"note": NOTE, "places": []}
    n = 0
    for i, r in sorted(newest(str(reviews), found).items(), key=lambda kv: kv[1].get("t", 0)):
        if found[i].get("recorded", {}).get("v") == r["v"] and not r.get("note"):
            continue
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        apply(section, found[i], r["v"], r.get("note"), day)
        n += 1
    if not n:
        print(f"{truth_p.name} switchLamps: no answers to import")
        return
    import stairs_review
    if "switchLamps" not in truth["readers"]:
        truth["readers"]["switchLamps"] = READER
        stairs_review.write_truth(truth_p, truth["readers"], "readers")
    stairs_review.write_truth(truth_p, section, "switchLamps")
    print(f"{truth_p.name} switchLamps: {n} answers imported")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--signals", type=Path, help="write the separate set from test_city_lamps.py --audit FILE")
    ap.add_argument("--reviews", default="reports/reviews")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.imp:
        do_import(a.reviews)
    else:
        write_set(audit=json.loads(a.signals.read_text(encoding="utf-8")) if a.signals else None)


if __name__ == "__main__":
    main()
