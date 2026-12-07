# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track between two style borders, piece by piece, for the maintainer to confirm or to pin exactly (#1114;
docs/decisions/2026-12-01-world-and-service.md, decision 1 and step 5: the rules' own division offered as pieces; a
piece is a start pin, an end pin and a style).

    python -P -E tools/style_pieces.py                  # the city's pieces, counted by class and by line
    python -P -E tools/style_pieces.py --cards          # reports/review/track-pieces-N.json, city-track-pieces.json
    python -P -E tools/style_pieces.py --import         # the answers into data/truth.json trackPieces

**A piece** is the track of one style between two changes of style, read off the built styles of every edge
(data/city.styles.json, tools/edge_styles.py; `panels` where no section is): an edge's sections of one style side by
side are one run (whatever laid them), a run goes on over a node onto the edge that continues it the straightest where
that edge takes it for its own straightest too (`chains`: so a piece is a way with two ends, and a junction's other
legs are pieces of their own), and the two tracks of a double track are one piece where both have the style over
PAIR of each other's length within TWIN m (`pairs`; the maintainer, 2026-12-01: a mark holds on both tracks unless it
names one). A run under SLIVER m between two others joins the longer.

**A card** asks what the piece is laid in and where it ends. Its answers: the style as drawn between the two marks
(one click), or a style with its two ends placed on the map (the answer's button, then the start, then the end:
`placeOptions`), each track differently (kept as a note, not imported), unsure. `--cards` writes
- a set a line, in route order (a piece on two lines is asked on the first), and
- the city's set by rule and sample (#729, tools/review_rule.py): a class is a style with what laid most of it, its
  rule "the styles lay it so"; SAMPLE cards a class say how far each source can be trusted, an answer against splits
  the class by the piece's length.

**An answer** becomes an exact piece in data/truth.json `trackPieces`: its style between its two points (the card's
ends, or the two placed), the card's id and the day. tools/track_styles.py lays it as marked (`exact`): no hole is
cut into it, no junction rule changes it, and it wins over every other section on the tracks its points name.
"""
import argparse
import json
import math
import os
import pathlib
import sys
import time

import shapely
from shapely.geometry import LineString
from shapely.ops import substring

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import review_rule  # noqa: E402
import track_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINES = "9,17,22,23,37"
SLIVER = 4.0     # m: a run shorter than this between two others joins the longer (a section's end rounded, a pad's rim)
TWIN = 6.0       # m: the other track of a double track lies this near
PAIR = 0.7       # of each track's length within TWIN of the other, for the two to be one piece
MIN_CARD = 10.0  # m: a shorter piece gets no card (it goes with its neighbours' answers)
STYLES = {"setts": "setts", "asphalt (embedded)": "embedded", "panels": "panels", "grass": "grass", "open ballast": "ballast"}
NAME = {v: k for k, v in STYLES.items()}
AS_DRAWN = "as drawn, between the marks"
PLACED = ", its two ends placed"
TRACKS_DIFFER = "each track differently (say which in the note)"
UNSURE = "unsure"
BY = {"scheme": "IPR's network scheme", "lidar": "the lidar", "list": "the grassed-track list", "survey": "the survey's green",
      "junction": "the junction rule", "hole": "a road crossing's hole", "user": "the maintainer's mark",
      "review": "an answered grass or open-track card", "surface": "an answered surface card", "piece": "an exact piece"}
COLOUR = {"embedded": "#2a5aff", "setts": "#e100e1", "panels": "#ff2828", "grass": "#00d73c", "ballast": "#ff8c00"}  # (place_picture.py --styles)
SAMPLE = 12      # cards a class in the city's set
SPLIT = (40.0, 150.0)   # m: a class an answer goes against parts into short, middle and long pieces
TRUTH_NOTE = ("The maintainer's exact track style pieces (reports/review/track-pieces-N.json and city-track-pieces.json, "
              "tools/style_pieces.py, #1114): the style of the track between two points, laid as marked: no hole is cut "
              "into it and no junction rule changes it. `placed` says the two points were set on the map; else they are "
              "the card's, where the rules' division ended.")
READER = "tools/track_styles.py (`exact`: laid as marked over every other section); tools/style_pieces.py (no card again)"


def edge_runs(secs, length, sliver=SLIVER):
    """An edge's styles from end to end: [[from, to, style, {what laid it: metres}]], `panels` by `default` where no
    section is, sections of one style side by side joined, a run under `sliver` m joined to its longer neighbour."""
    runs, at = [], 0.0
    for s0, s1, style, source in sorted(secs):
        s0, s1 = max(at, s0), min(length, s1)
        if s0 - at > 0.5:
            runs.append([at, s0, "panels", {"default": s0 - at}])
        elif runs:
            runs[-1][1] = s0
        if s1 - s0 > 0:
            runs.append([s0, s1, style, {source: s1 - s0}])
            at = s1
    if length - at > 0.5:
        runs.append([at, length, "panels", {"default": length - at}])
    elif runs:
        runs[-1][1] = length

    def joined(rs):
        out = []
        for r in rs:
            if out and out[-1][2] == r[2]:
                out[-1][1] = r[1]
                for k, v in r[3].items():
                    out[-1][3][k] = out[-1][3].get(k, 0.0) + v
            else:
                out.append([r[0], r[1], r[2], dict(r[3])])
        return out
    runs = joined(runs)
    while len(runs) > 1:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        if runs[k][1] - runs[k][0] >= sliver:
            break
        side = [j for j in (k - 1, k + 1) if 0 <= j < len(runs)]
        j = max(side, key=lambda i: runs[i][1] - runs[i][0])
        runs[j][0], runs[j][1] = min(runs[j][0], runs[k][0]), max(runs[j][1], runs[k][1])
        del runs[k]
        runs = joined(runs)
    return runs


def chains(T, runs):
    """The runs joined over the nodes into ways of one style: [{"style", "parts": [(edge, from, to)] in order (from >
    to: against the edge), "by": {what laid it: metres}}]. Two runs at a node are one where each edge is the other's
    straightest continuation there (tools/track_paths.py `_on`) and their styles are the same."""
    def on(e, end):
        nxt = T._on(e, end, 1e-6)
        if not nxt:
            return None
        e2, d = nxt[0]
        return e2, (0 if d > 0 else 1)   # (the edge gone onto, and the end it is entered by)

    link = {}   # (edge, run index, end of the run: 0 its from, 1 its to) -> (edge, run index, end)
    for e, rs in enumerate(runs):
        for end in (0, 1):
            if not rs:
                continue
            go = on(e, end)
            if go is None or not runs[go[0]]:
                continue
            e2, k2 = go
            back = on(e2, k2)
            if back != (e, end):
                continue
            a = (e, 0 if end == 0 else len(rs) - 1, end)
            b = (e2, 0 if k2 == 0 else len(runs[e2]) - 1, k2)
            if a[:2] != b[:2] and rs[a[1]][2] == runs[e2][b[1]][2]:
                link[a] = b
    out, seen = [], set()
    starts = sorted(((e, k) for e, rs in enumerate(runs) for k in range(len(rs))),
                    key=lambda n: (((n[0], n[1], 0) in link) + ((n[0], n[1], 1) in link), n))   # (the ways' ends first)
    for e, k in starts:
        if (e, k) in seen:
            continue
        end = 0 if (e, k, 0) not in link else 1 if (e, k, 1) not in link else 0   # (walk away from a free end)
        parts, by, node, enter = [], {}, (e, k), end
        while node not in seen:
            seen.add(node)
            r = runs[node[0]][node[1]]
            parts.append((node[0], r[0], r[1]) if enter == 0 else (node[0], r[1], r[0]))
            for s, v in r[3].items():
                by[s] = by.get(s, 0.0) + v
            nxt = link.get((node[0], node[1], 1 - enter))
            if nxt is None:
                break
            node, enter = nxt[:2], nxt[2]
        out.append({"style": runs[e][k][2], "parts": parts, "by": by})
    return out


def line_of(T, parts):
    """A chain's parts as one line, in order."""
    pts = []
    for e, a, b in parts:
        seg = substring(T.lines[e], min(a, b), max(a, b))
        cs = list(seg.coords) if seg.geom_type == "LineString" else [seg.coords[0]] * 2
        if a > b:
            cs.reverse()
        pts += cs if not pts else cs[1:] if math.dist(pts[-1], cs[0]) < 0.5 else cs
    return LineString(pts) if len(pts) > 1 else None


def pairs(lines, styles, twin=TWIN, share=PAIR):
    """[(i, j)] of the chains that are the two tracks of one piece: the same style, `share` of each one's length
    within `twin` m of the other; each chain in one pair at most, the nearest in length first."""
    tree = shapely.STRtree([ln if ln is not None else shapely.Point(1e9, 1e9) for ln in lines])
    cand = []
    for i, ln in enumerate(lines):
        if ln is None:
            continue
        near = ln.buffer(twin)
        for j in tree.query(near, predicate="intersects"):
            j = int(j)
            if j <= i or lines[j] is None or styles[j] != styles[i]:
                continue
            a = lines[j].intersection(near).length / lines[j].length
            b = ln.intersection(lines[j].buffer(twin)).length / ln.length
            if a >= share and b >= share:
                cand.append((-(a + b), i, j))
    out, used = [], set()
    for _, i, j in sorted(cand):
        if i not in used and j not in used:
            used |= {i, j}
            out.append((i, j))
    return out


def pieces(T, styles):
    """The city's pieces from every edge's sections: [{"style", "tracks": [line, ...], "parts": [[(edge, from, to)],
    ...], "by", "length"}], a double track's two ways as one piece."""
    runs = [edge_runs(styles[e], T.length[e]) for e in range(len(T.lines))]
    cs = chains(T, runs)
    lines = [line_of(T, c["parts"]) for c in cs]
    twin = pairs(lines, [c["style"] for c in cs])
    mate = {i: j for i, j in twin} | {j: i for i, j in twin}
    out = []
    for i, c in enumerate(cs):
        if lines[i] is None or (i in mate and mate[i] < i):
            continue
        both = [i] + ([mate[i]] if i in mate else [])
        by = {}
        for k in both:
            for s, v in cs[k]["by"].items():
                by[s] = by.get(s, 0.0) + v
        out.append({"style": c["style"], "tracks": [lines[k] for k in both], "parts": [cs[k]["parts"] for k in both],
                    "by": by, "length": max(lines[k].length for k in both)})
    return out


def laid_by(p):
    return max(p["by"], key=p["by"].get)


def klass(p):
    return f"{p['style']}, {laid_by(p)}"


def card(p, frame, where, **extra):
    """A piece's card: its marks at the two ends of its first track, its style and what laid it, the answers."""
    ln = p["tracks"][0]
    a, b, m = ln.coords[0], ln.coords[-1], ln.interpolate(0.5, normalized=True)
    ll = lambda x, y: [round(float(v), 7) for v in frame.ll(x, y)]  # noqa: E731
    lat, lon = ll(m.x, m.y)
    drawn = NAME[p["style"]]
    by = ", ".join(f"{s} {v:.0f} m" for s, v in sorted(p["by"].items(), key=lambda kv: -kv[1]))
    others = [n for n in STYLES if n != drawn]
    options = [f"{drawn}, {AS_DRAWN}"] + others + [n + PLACED for n in [drawn] + others] + [TRACKS_DIFFER, UNSURE]
    return {"kind": "track piece", "id": f"piece-{lat:.5f}-{lon:.5f}", "x": round(m.x, 1), "y": round(m.y, 1),
            "status": "review", "place": [round(lat, 6), round(lon, 6)], "between": [ll(*a[:2]), ll(*b[:2])],
            "style": p["style"], "by": laid_by(p), "class": klass(p), "length": round(p["length"]), "tracks": len(p["tracks"]),
            "marks": [{"x": round(a[0], 1), "y": round(a[1], 1), "label": "from", "color": "#3e9dff"},
                      {"x": round(b[0], 1), "y": round(b[1], 1), "label": "to", "color": "#ffffff"}],
            "title": f"{drawn} by {laid_by(p)}, {p['length']:.0f} m",
            "lines": [{"pts": [[round(x, 1), round(y, 1)] for x, y in t.simplify(0.4).coords], "color": COLOUR[p["style"]],
                       "label": drawn} for t in p["tracks"]],
            "options": options, "place_options": {n + PLACED: 2 for n in STYLES},
            "info": f"{where}: {p['length']:.0f} m of {'both tracks' if len(p['tracks']) > 1 else 'one track'} drawn as "
                    f"{drawn} ({by}). What is it laid in between the two marks? Where an end lies elsewhere: a style "
                    f"with \"its two ends placed\", then the start and the end on the map. Two tracks that differ: say "
                    f"which in the note (kept, not imported).",
            **extra}


def route_s(piece, along):
    """The least route position a piece's parts share with a line's route pieces ([[edge, dir, from, to, s0, s1]]), or
    None off the route."""
    best = None
    for parts in piece["parts"]:
        for e, a, b in parts:
            lo, hi = min(a, b), max(a, b)
            for x, d, t0, t1, s0, s1 in along.get(e, ()):
                u0, u1 = max(lo, min(t0, t1)), min(hi, max(t0, t1))
                if u1 - u0 < 1.0 or t1 == t0:
                    continue
                s = min(s0 + (u - t0) / (t1 - t0) * (s1 - s0) for u in (u0, u1))
                best = s if best is None else min(best, s)
    return best


def load(root=ROOT):
    def read(name):
        with open(os.path.join(root, "data", name), encoding="utf-8") as f:
            return json.load(f)
    g, st = read("city.graph.json"), read("city.styles.json")
    if st["graph"] != g["build"]:
        sys.exit(f"data/city.styles.json is of graph {st['graph']}, the graph is {g['build']}: tools/edge_styles.py first")
    return g, st, track_paths.Tracks(g, read("city.speeds.json")["dir"]), read


def verdict(card_style, answer):
    """Whether an answer keeps the styles' rule for its class: True (the style as drawn), False (another), None."""
    return None if answer is None else answer == card_style


def write_set(path, body):
    """A set's file, a card a line: a card that changes is one line of a diff, and the file is half as long."""
    head = {k: v for k, v in body.items() if k != "findings"}
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "findings": [\n')
        f.write(",\n".join("  " + json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in body["findings"]))
        f.write("\n ]\n}\n")


def cards(lines, root=ROOT, log=print):
    from geo import Frame
    F = Frame()
    g, st, T, read = load(root)
    ps = [p for p in pieces(T, st["styles"]) if p["length"] >= MIN_CARD]
    truth = read("truth.json")
    done = {a["id"]: a for a in (truth.get("trackPieces") or {}).get("answers", [])}
    names = read("city.stops.json")["stops"]
    near = lambda x, y: min(names, key=lambda q: math.hypot(q["q"][0] - x, q["q"][1] - y))["name"]  # noqa: E731
    made = {}
    for p in ps:
        m = p["tracks"][0].interpolate(0.5, normalized=True)
        c = card(p, F, f"near {near(m.x, m.y)}")
        made[c["id"]] = (p, c)
    asked, review = set(), os.path.join(root, "reports", "review")
    for ln in sorted(lines, key=int):
        along = {}
        route = read(f"line{ln}.json")["route"]
        for key in ("path", "pathBack"):
            for x in route.get(key) or []:
                along.setdefault(x[0], []).append(x)
        mine = []
        for i, (p, c) in made.items():
            s = route_s(p, along)
            if s is not None and i not in asked and i not in done:
                mine.append((s, i))
        mine.sort()
        asked |= {i for _, i in mine}
        path = os.path.join(review, f"track-pieces-{ln}.json")
        if not mine:
            if os.path.exists(path):
                os.remove(path)
            log(f"line {ln}: no cards")
            continue
        top = mine[-1][0] + 1.0
        cs = [{**made[i][1], "line": ln, "s0": round(s), "mag": round(top - s)} for s, i in mine]   # (the list in route order)
        body = {"schema": 1, "issue": 1114, "line": ln, "graph": g["build"],
                "title": "Track style pieces along the line: what each is laid in, and where it begins and ends", "findings": cs}
        write_set(path, body)
        by = {}
        for c in cs:
            by[c["class"]] = by.get(c["class"], 0) + 1
        log(f"line {ln}: {len(cs)} cards (" + ", ".join(f"{k} {v}" for k, v in sorted(by.items(), key=lambda kv: -kv[1])) + ")")
    # the city's set by rule and sample: a class is a style with what laid most of it
    members, rules, verdicts = {}, {}, {}
    for i, (p, c) in made.items():
        members.setdefault(c["class"], []).append(i)
        rules[c["class"]] = (f"the styles lay {NAME[p['style']]} where {BY.get(c['by'], c['by'])} says so"
                             if c["by"] != "default" else "no source names the track: panels by default")
        if i in done:
            verdicts[i] = verdict(p["style"], done[i].get("style"))
    size = lambda i: "short" if made[i][0]["length"] < SPLIT[0] else "middle" if made[i][0]["length"] < SPLIT[1] else "long"  # noqa: E731
    classes, ask, _ = review_rule.plan(members, rules, verdicts, {c: [("length", size)] for c in rules}, n=SAMPLE)
    cs = [{**made[i][1], "class": k, "mag": made[i][0]["length"]} for i, k in ask.items()]
    path = os.path.join(review, "city-track-pieces.json")
    if cs:
        body = {"schema": 1, "issue": 1114, "line": "city", "graph": g["build"],
                "title": "Track style pieces of the city by what laid them: a sample of each source's",
                "rule": "A piece is the track of one style between two style borders; its class is the style with what "
                        "laid most of it. The sample says how far each source can be trusted.",
                "classes": classes, "findings": sorted(cs, key=lambda c: (c["class"], -c["mag"]))}
        write_set(path, body)
    elif os.path.exists(path):
        os.remove(path)
    log(f"the city: {len(made)} pieces of {MIN_CARD:.0f} m and more in {len(members)} classes; {len(cs)} cards by rule and sample, "
        f"{len(asked)} along the lines {', '.join(sorted(lines, key=int))}")
    return made


def answers_of(reviews, stores, found):
    """{card id: the newest answer record} of the track piece cards in the review stores."""
    newest = {}
    for name in stores:
        ap = os.path.join(ROOT, reviews, f"{name}.json")
        if not os.path.exists(ap):
            continue
        with open(ap, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == "track piece" and r.get("id") in found and (
                    r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0)):
                newest[r["id"]] = r
    return newest


def exact(c, r, frame):
    """A card's answer as an exact piece for data/truth.json, or None where it gives none (unsure, each track
    differently, a placed answer without its two points)."""
    v = r.get("v") or ""
    placed = v.endswith(PLACED)
    name = v[:-len(PLACED)] if placed else v.split(", " + AS_DRAWN)[0]
    if name not in STYLES:
        return None
    between = c["between"]
    if placed:
        if any(r.get(k) is None for k in ("px", "py", "px2", "py2")):
            return None
        between = [[round(float(q), 7) for q in frame.ll(r["px"], r["py"])], [round(float(q), 7) for q in frame.ll(r["px2"], r["py2"])]]
    day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
    return {"id": c["id"], "style": STYLES[name], "between": between, **({"placed": True} if placed else {}),
            "drawn": c["style"], "by": c["by"], **({"note": r["note"]} if r.get("note") else {}),
            "source": f"user, track piece review (tools/style_pieces.py), {day} (#1114)"}


def do_import(lines, reviews):
    from geo import Frame
    from cross_level import write_truth
    F = Frame()
    found = {}
    for name in [f"track-pieces-{ln}" for ln in lines] + ["city-track-pieces"]:
        cp = os.path.join(ROOT, "reports", "review", f"{name}.json")
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as f:
                for c in json.load(f)["findings"]:
                    found.setdefault(c["id"], c)
    newest = answers_of(reviews, [f"line{ln}" for ln in lines] + ["city"], found)
    truth_p = pathlib.Path(ROOT, "data", "truth.json")  # (write_truth reads it as a path)
    with open(truth_p, encoding="utf-8") as f:
        truth = json.load(f)
    got = {a["id"]: a for a in (truth.get("trackPieces") or {}).get("answers", [])}
    n = 0
    for i, r in newest.items():
        e = exact(found[i], r, F)
        if e:
            got[i] = e
            n += 1
    write_truth(truth_p, {"note": TRUTH_NOTE, "answers": sorted(got.values(), key=lambda a: a["id"])}, "trackPieces")
    with open(truth_p, encoding="utf-8") as f:
        readers = json.load(f)["readers"]
    if "trackPieces" not in readers:
        write_truth(truth_p, {**readers, "trackPieces": READER}, "readers")
    print(f"data/truth.json trackPieces: {len(got)} exact pieces ({n} from this import; {len(newest) - n} answers give none)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cards", action="store_true", help="write the review sets")
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json trackPieces")
    ap.add_argument("--lines", default=LINES)
    ap.add_argument("--reviews", default="reports/reviews", help="the folder of the review stores (lineN.json, city.json)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    lines = [x for x in a.lines.split(",") if x]
    if a.imp:
        do_import(lines, a.reviews)
        return 0
    if a.cards:
        cards(lines)
        return 0
    g, st, T, read = load()
    ps = pieces(T, st["styles"])
    by = {}
    for p in ps:
        k = by.setdefault(klass(p), [0, 0.0, 0, 0])
        k[0] += 1
        k[1] += p["length"]
        k[2] += len(p["tracks"]) > 1
        k[3] += p["length"] < MIN_CARD
    print(f"the city's track in {len(ps)} pieces ({sum(1 for p in ps if p['length'] >= MIN_CARD)} of {MIN_CARD:.0f} m and more):")
    print("| class (style, what laid most of it) | pieces | of both tracks | under 10 m | km of way |\n|---|---|---|---|---|")
    for k, (n, m, two, short) in sorted(by.items(), key=lambda kv: -kv[1][1]):
        print(f"| {k} | {n} | {two} | {short} | {m / 1000:.1f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
