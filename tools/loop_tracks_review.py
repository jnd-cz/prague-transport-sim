# SPDX-License-Identifier: AGPL-3.0-or-later
"""The resting tracks of terminus loops for review (#715, #940): on which track of a loop of several a line's trams rest
between arriving and leaving again, answered into data/truth.json `loopTracks`.

    python -P -E tools/loop_tracks_review.py            # reports/review/loop-tracks-N.json for the five lines
    python -P -E tools/loop_tracks_review.py --import   # the answers (reports/reviews/lineN.json) into data/truth.json

A card is a line of any number at a terminus within a page's world (WITHIN m of the page's line's path), the page's own
line first: the ways round from the line's arrival to its next departure the other way (by the stop's name, or where it
leaves from no stop of that name, from one within PAIR_NEAR m: Sídliště Modřany to Levského) over the city's track graph
(data/city.routes.json's routes, tools/graph_routes.py), those up to SLACK times the shortest; the tracks are the edges
that tell them apart, named by their distance from the loop's middle (outer, middle, inner), and a card asks only where
they lie side by side (SIDE) near the stops (NEAR). Where the timetable's platforms put a line on one track there is no
card (Bílá Hora: line 22 on the outer track's B and A, 25 on the inner one's D and C). Each track is marked on the card
and is an answer; our guess, the shortest way's, is in its text, and an answer data/truth.json already records is shown
as given. A note saying "diverted" (or "odklon") records the line as diverted on that track; the newest answer of a card
wins, and moves the line off the terminus's other tracks.
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_routes as R  # noqa: E402
import track_graph  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINES = "9,17,22,23,37"
KIND = "loop track"
ISSUE = 715
WITHIN = 500.0   # m from a line's path or opposite path: a terminus in its world, shown on its page
SLACK, EXTRA, CAP, MOST = 1.8, 100.0, 2000.0, 12   # the ways round: up to SLACK x the shortest + EXTRA m, CAP m, MOST of them
NEAR = 250.0     # m: a loop's tracks lie this near the stops the line turns between (22-154 m at the 14 loops of 2026-11-30;
                 # line 5's way round from Nádraží Holešovice, which has no loop, runs through Výstaviště's 862 m on)
SIDE = 22.0      # m: a loop's tracks run side by side, each one's points this near each other track on average (6-19 m at
                 # the 14 loops; 29 m round Vozovna Motol's hall, 272 m by other streets)
NAMES = {1: ["the track"], 2: ["outer", "inner"], 3: ["outer", "middle", "inner"]}
COLORS = ["#e8452c", "#2c7be8", "#22a35a", "#c77d00", "#9b4dd6"]
UNSURE = "unsure"


def ways_round(lengths, passes, oneway, a, b):
    """The ways a tram runs, never reversing, from route a's end onto route b's first edge (its way), each a list of
    edges, up to SLACK times the shortest (graph_routes.way_on) and at most MOST."""
    s0 = R.way_on(lengths, passes, oneway, a, b)
    if s0 is None:
        return []
    bound = min(CAP, s0 * SLACK + EXTRA)
    e, d, _, t = a[-1]
    f, fd = b[0][0], b[0][1]
    out = []

    def walk(x, end, dist, trail):
        if len(out) >= MOST or dist > bound:
            return
        for (y, yend) in sorted(passes.get((x, end), ())):
            yd = 1 if yend == 0 else -1
            if oneway[y] and oneway[y] != yd:
                continue
            if y == f and yd == fd:
                out.append(trail)
                continue
            if y in trail:
                continue
            walk(y, 1 - yend, dist + lengths[y], trail + [y])
    walk(e, 1 if d > 0 else 0, (lengths[e] - t) if d > 0 else t, [e])
    return out


def pairs(routes, names, end, near=R.PAIR_NEAR):
    """{(arrival's stop name, departure's stop name, line): (route a, route b)}: each line's arrival at a terminus and its
    next departure the other way, from a stop of the same name or, where the line leaves from none, from one within `near`
    m (`end(route, 0 or 1)`: its start or end (x, y)); of each the most frequent. Pull-ins and pull-outs turn in a depot."""
    ok = [r for r in routes if r["status"] == "covered" and r["edges"] and r["stops"]]
    first = lambda r: names.get(r["stops"][0][0])  # noqa: E731
    last = lambda r: names.get(r["stops"][-1][0])  # noqa: E731
    by = {}
    for a in ok:
        if a.get("pullIn", 0) >= 0.5 or last(a) is None:
            continue
        back = [b for b in ok if b["route"] == a["route"] and b.get("direction") != a.get("direction")
                and b.get("pullOut", 0) < 0.5 and first(b) is not None]
        same = [b for b in back if first(b) == last(a)]
        for b in same or [b for b in back if math.dist(end(a, 1), end(b, 0)) <= near]:
            k = (last(a), first(b), a["route"])
            if k not in by or a["trips"] + b["trips"] > by[k][0]["trips"] + by[k][1]["trips"]:
                by[k] = (a, b)
    return by


def side_by_side(named, lines):
    """How far apart a loop's tracks run (m): the most, over each track and each other, of the mean distance of its points
    from the other."""
    return max((sum(lines[y].distance(lines[x].interpolate(k / 10, normalized=True)) for k in range(11)) / 11
                for x in named for y in named if x != y), default=0.0)


def platforms():
    """{GTFS stop ID: its platform's letter}."""
    import csv
    import io
    import zipfile
    with zipfile.ZipFile(R.GTFS) as z:
        return {r["stop_id"]: r["platform_code"] for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig"))}


def tracks_of(ways, lines):
    """{edge: name}: the edges that tell the ways apart (in some, not all), one a way (its longest such edge), named by
    their middles' distance from the middle of all the ways (the farthest outer)."""
    if len(ways) < 2:
        return {}
    common = set.intersection(*(set(w) for w in ways))
    picks = []
    for w in ways:
        own = [e for e in w if e not in common]
        if own:
            picks.append(max(own, key=lambda e: lines[e].length))
    picks = list(dict.fromkeys(picks))
    if len(picks) < 2:
        return {}
    # (the loop's middle from the tracks alone, sampled evenly: the way's long edges before and after would pull it off,
    # Spojovací's arrival edge reaching 1.7 km west; the outer track's points lie farthest from it on the whole)
    samples = {e: [lines[e].interpolate(k / 10, normalized=True) for k in range(11)] for e in picks}
    pts = [p for s in samples.values() for p in s]
    cx, cy = sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts)
    spread = {e: sum(math.hypot(p.x - cx, p.y - cy) for p in s) / len(s) for e, s in samples.items()}
    order = sorted(picks, key=lambda e: -spread[e])
    names = NAMES.get(len(order)) or [f"track {i + 1}" for i in range(len(order))]
    return dict(zip(order, names))


def recorded(truth, terminus, arrive, line, marks, frame):
    """The track name data/truth.json loopTracks gives a line at a terminus: its track's point nearest a card's mark."""
    for place in truth.get("loopTracks", {}).get("places", []):
        if place["terminus"] != terminus or place.get("arrive", terminus) != arrive:
            continue
        for t in place["tracks"]:
            names = {str(v) for v in t.get("lines", ())} | {str(v["line"]) for v in t.get("diverted", ())}
            if line in names and t.get("at"):
                x, y = map(float, frame.xy(*t["at"][0]))
                return min(marks, key=lambda m: math.hypot(m["x"] - x, m["y"] - y))["label"]
    return None


def cards(line, data, routes, names, codes, lines, lengths, passes, oneway, truth, frame):
    """The cards of a line's set: each line at each terminus within WITHIN m of the line's paths whose way round has two
    tracks or more side by side near its stops; the page's own line first."""
    from shapely.geometry import LineString, Point
    paths = [LineString([p[:2] for p in data[k]]) for k in ("path", "pathBack") if len(data.get(k) or ()) > 1]

    def end(r, i):
        e, _, t0, t1 = r["edges"][-1] if i else r["edges"][0]
        p = lines[e].interpolate(t1 if i else t0)
        return (p.x, p.y)
    out = []
    order = lambda kv: (kv[0][2] != line, kv[0][1], kv[0][0], kv[0][2].zfill(3))  # noqa: E731
    for (arrive, terminus, ln), (a, b) in sorted(pairs(routes, names, end).items(), key=order):
        p0, p1 = Point(end(a, 1)), Point(end(b, 0))
        if not any(p.distance(p0) <= WITHIN for p in paths):
            continue
        ways = ways_round(lengths, passes, oneway, a["edges"], b["edges"])
        named = tracks_of(ways, lines)
        if len(named) < 2:
            continue
        mids = [lines[x].interpolate(0.5, normalized=True) for x in named]
        if any(min(m.distance(p0), m.distance(p1)) > NEAR for m in mids):
            continue   # (a way round through a loop farther on: another terminus's tracks)
        if side_by_side(named, lines) > SIDE:
            continue   # (ways round by other streets, junction legs or a depot's hall, not a loop's tracks side by side)
        marks = []
        for i, (edge, name) in enumerate(named.items()):
            m = lines[edge].interpolate(0.5, normalized=True)
            marks.append({"x": round(m.x, 2), "y": round(m.y, 2), "label": name, "color": COLORS[i % len(COLORS)], "edge": edge})
        guess = next((named[x] for x in min(ways, key=lambda w: sum(lengths[x] for x in w)) if x in named), None)
        where = terminus if arrive == terminus else f"{arrive} → {terminus}"
        whose = "" if ln == line else f" (another line's terminus in line {line}'s world)"
        card = {"id": f"{terminus}|{ln}" if arrive == terminus else f"{arrive}>{terminus}|{ln}", "kind": KIND,
                "terminus": terminus, "route": ln, "x": round(p0.x, 2), "y": round(p0.y, 2), "marks": marks,
                "options": [m["label"] for m in marks] + [UNSURE],
                "info": (f"Line {ln} at {where}{whose}: on which track do its trams rest between arriving and leaving "
                         f"again? They arrive at {arrive} {codes.get(a['stops'][-1][0]) or '?'} and leave from {terminus} "
                         f"{codes.get(b['stops'][0][0]) or '?'}. The tracks are marked on the map. Our guess: {guess} (the "
                         f"shortest way round). Write \"diverted\" in the note for a diversion's line.")}
        if arrive != terminus:
            card["arrive"] = arrive
        was = recorded(truth, terminus, arrive, ln, marks, frame)
        if was:
            card["recorded"] = {"v": was, "t": 0}
        out.append(card)
    return out


def write_sets(lines_):
    from geo import Frame
    frame = Frame()
    g = json.load(open(ROOT / "data" / "city.graph.json", encoding="utf-8"))
    rs = json.load(open(ROOT / "data" / "city.routes.json", encoding="utf-8"))
    sp = json.load(open(ROOT / "data" / "city.speeds.json", encoding="utf-8"))
    if rs["graph"] != g["build"] or sp["graph"] != g["build"]:
        sys.exit("data/city.routes.json or city.speeds.json is of another graph: tools/rebuild.py's city phase first")
    from shapely.geometry import LineString
    glines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    lengths = [x.length for x in glines]
    passes, names, codes = R.passes_of(g), R.stop_names(), platforms()
    truth = json.load(open(ROOT / "data" / "truth.json", encoding="utf-8"))
    from atomic import replacing
    for ln in lines_:
        data = json.load(open(ROOT / "data" / f"line{ln}.json", encoding="utf-8"))
        found = cards(ln, data, rs["routes"], names, codes, glines, lengths, passes, sp["dir"], truth, frame)
        path = ROOT / "reports" / "review" / f"loop-tracks-{ln}.json"
        if not found:   # (no set without a card)
            path.unlink(missing_ok=True)
            print(f"line {ln}: no card")
            continue
        with replacing(path, "w", encoding="utf-8", newline="\n") as fh:   # (LF on every system, as the repository keeps it)
            json.dump({"schema": 1, "issue": ISSUE, "line": ln, "graph": g["build"],
                       "title": "Terminus loops: on which track each line's trams rest", "findings": found},
                      fh, ensure_ascii=False, indent=1)
        print(f"line {ln}: {len(found)} cards: " + ", ".join(
            f"{c['route']} at {c.get('arrive', '') + ' > ' if c.get('arrive') else ''}{c['terminus']} ({len(c['marks'])} tracks)"
            for c in found))


def apply(truth, card, answer, note, day, frame):
    """data/truth.json `loopTracks` with a card's answer: the line on the answered track (regular, or diverted when the
    note says so), off the terminus's other tracks; the track made where the facts have none near its mark."""
    sec = truth.setdefault("loopTracks", {"note": "", "approach": 60, "places": []})
    arrive = card.get("arrive", card["terminus"])
    place = next((p for p in sec["places"] if p["terminus"] == card["terminus"]
                  and p.get("arrive", p["terminus"]) == arrive), None)
    if place is None:
        place = {"terminus": card["terminus"], "tracks": [], "source": ""}
        if arrive != card["terminus"]:
            place["arrive"] = arrive
        sec["places"].append(place)
    mark = next(m for m in card["marks"] if m["label"] == answer)
    diverted = any(w in (note or "").lower() for w in ("divert", "odklon"))
    ln = card["route"]
    for t in place["tracks"]:
        t["lines"] = [v for v in t.get("lines", []) if str(v) != ln]
        t["diverted"] = [v for v in t.get("diverted", []) if str(v["line"]) != ln]
        if not t["diverted"]:
            t.pop("diverted")
    near = None
    for t in place["tracks"]:
        for la, lo in t.get("at", []):
            x, y = map(float, frame.xy(la, lo))
            if math.hypot(x - mark["x"], y - mark["y"]) <= R.REST_NEAR + 1.0:
                near = t
    if near is None:
        la, lo = frame.ll(mark["x"], mark["y"])
        near = {"name": answer, "at": [[round(float(la), 7), round(float(lo), 7)]], "lines": []}
        place["tracks"].append(near)
    if diverted:
        near.setdefault("diverted", []).append({"line": ln, "since": day[:7]})
    else:
        near.setdefault("lines", []).append(ln)
    near["source"] = (near.get("source", "") + ("; " if near.get("source") else "")
                      + f"user, review of loop tracks (reports/review/loop-tracks-*.json), {day}: line {ln}"
                      + (f" ({note})" if note else ""))
    return truth


def do_import(lines_, reviews, truth_p=None, folder=None):
    """The newest answer of each card (reviews/lineN.json) into data/truth.json loopTracks."""
    from geo import Frame
    frame = Frame()
    truth_p = Path(truth_p or ROOT / "data" / "truth.json")
    folder = Path(folder or ROOT / "reports" / "review")
    found, newest = {}, {}
    for ln in lines_:
        cp = folder / f"loop-tracks-{ln}.json"
        if cp.exists():
            for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]:
                found.setdefault(c["id"], c)
        ap = Path(reviews) / f"line{ln}.json"
        ap = ap if ap.is_absolute() else ROOT / ap
        if ap.exists():
            a = json.loads(ap.read_text(encoding="utf-8"))
            items = a.get("items", a) if isinstance(a, dict) else a
            for r in (items.values() if isinstance(items, dict) else items):
                c = found.get(r.get("id"))
                if r.get("kind") == KIND and c and r.get("v") in c["options"] and r.get("v") != UNSURE:
                    if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                        newest[r["id"]] = r
    truth = json.loads(truth_p.read_text(encoding="utf-8"))
    for i, r in sorted(newest.items(), key=lambda kv: kv[1].get("t", 0)):
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        apply(truth, found[i], r["v"], r.get("note"), day, frame)
    import stairs_review
    stairs_review.write_truth(truth_p, truth["loopTracks"], "loopTracks")
    print(f"{truth_p.name} loopTracks: {len(newest)} answers imported")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default=LINES)
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--reviews", default="reports/reviews")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.imp:
        do_import(a.lines.split(","), a.reviews)
    else:
        write_sets(a.lines.split(","))


if __name__ == "__main__":
    main()
