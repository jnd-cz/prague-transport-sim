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

**A card** asks what the piece is laid in and where it ends, beside what tools/style_reading.py read on the orthophoto:
the built style and the read ones are strips along the track, the photo between the rails bare. A reading is a
suggestion: the first answer writes nothing; "as read" is offered only where every style read against the built one is
trusted (`trusted`: right in the maintainer's held-back answers read so, whatever was built), read for sure, the other
track of a double track was seen to be laid the same (an answer is laid on both), and nothing it would write goes
against another answer of theirs, laid in the build or not, in data/truth.json or only given (`answers_at`); it writes the
runs it names and no more. Every answer of theirs along a piece is named on its card. Else the card says what was read and how
such readings did. Then each style between the two marks, a style with its two ends placed on the map (the answer's
button, then the start, then the end: `placeOptions`), each track differently (a note, not imported). A key means one
thing on every card: it is the answer's place in the list, and every list has the same answers in the same places (where
no reading is offered, `NOT_READ` in the place of "as read"). A piece the maintainer pinned gets no card; one that another of their answers laid
gets one only where the reading differs, and one read as built against an answer that is not laid is among those against an answer.
`--cards` writes
- a set a line (a piece on two lines is asked on the first): the readings that differ and are offered, those that
  differ and are not, those against an answer of the maintainer, the pieces the photo does not show, then those read
  as they are built, a trusted reading last; each in route order, and
- the city's set by rule and sample (#729, tools/review_rule.py) of the pieces no line's set asks: a class is the built
  style with the read one (one of under SAMPLE pieces goes with its like), SAMPLE cards a class; an answer against splits
  the class by what laid the piece, then by its length.

**An answer** becomes an exact piece in data/truth.json `trackPieces`: its style between its two points (the card's
ends, or the two placed) on each of the piece's own tracks (`ends`, with points between them round a curve; the track beside a piece of one track is another
piece, or none: without them an answer would reach it), the card's id and the day; "as read" gives one for each style read (what the photo hides stays
as it is). "unsure" never takes the place of an answer in another store nor of a piece
imported before; what an import leaves out (a card that is gone, a reading that changed, a piece
of another length or number of tracks than the answer was given for: `given_for`) it counts and names. tools/track_styles.py lays it as marked (`exact`): no hole is
cut into it, no junction rule changes it, and it wins over every other section on the tracks its points name.
"""
import argparse
import json
import math
import os
import pathlib
import re
import sys
import time
from collections import Counter

import shapely
from shapely.geometry import LineString
from shapely.ops import substring

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import review_rule  # noqa: E402
import track_marks  # noqa: E402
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
UNSURE = "unsure (writes nothing)"
AS_READ = "as read: "
OTHER = "something else (say what in the note)"           # (the ninth and last key: an answer placed on the map is clicked, never keyed)
NOT_READ = "unsure: no reading offered here (writes nothing)"    # (in the place of "as read", so that every card's list is as long)
SHAPE = re.compile(r": (\d+) m of (both tracks|one track)(?: \(the shorter (\d+) m\))?")       # a card's words for its piece, kept with every answer to it
SAID = {"border": "the surface changes here", "none": "no change here", "note": "unsure"}
KIND, SWEEP = "track piece", "track pieces read as built"    # (the second asked several at once in the sets of 2026-12-23: read to be named, not taken)
PINNED = ("piece",)                             # laid by an exact piece: asked and answered
PAST = 80.0      # m: an end is placed this far from its piece at most (of 26 the maintainer placed, 2026-12-07, the farthest 74 m, the next 32 m)
MARKED = ("user", "review", "surface")          # by another of the maintainer's answers: asked where the reading differs
BESIDE = (2.5, 3.5)     # m from the track's axis: the strips of the built style and of the read one
BY = {"scheme": "IPR's network scheme", "lidar": "the lidar", "list": "the grassed-track list", "survey": "the survey's green",
      "junction": "the junction rule", "hole": "a road crossing's hole", "user": "the maintainer's mark",
      "review": "an answered grass or open-track card", "surface": "an answered surface card", "piece": "an exact piece",
      "photo": "the orthophoto's reading"}
COLOUR = {"embedded": "#2a5aff", "setts": "#e100e1", "panels": "#ff2828", "grass": "#00d73c", "ballast": "#ff8c00"}  # (place_picture.py --styles)
SAMPLE = 12      # cards a class in the city's set
SPLIT = (40.0, 150.0)   # m: a class an answer goes against parts into short, middle and long pieces
TRUTH_NOTE = ("The maintainer's exact track style pieces (reports/review/track-pieces-N.json and city-track-pieces.json, "
              "tools/style_pieces.py, #1114): the style of the track between two points, laid as marked: no hole is cut "
              "into it and no junction rule changes it. `ends` are the points on each track it is laid on, end to end. `placed` says the two points were set on the map; else they are "
              "the card's, where the rules' division ended. A `source` that says it was read on the orthophoto (#1545) is not the "
              "maintainer's own answer: two readers saw the same there, apart, on two flights (tools/style_second.py).")
UNSEEN = "track-pieces-unseen.json"   # the set of the pieces neither flight shows (#1545)
PHOTO = "read on"      # a fact's `source` begins so where a reading of the photos gave it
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


def beside(line, off):
    """The line `off` m to its left (right where negative), its points in its own order."""
    got = line.simplify(0.2).offset_curve(off, join_style="mitre", mitre_limit=2.0)
    if got.geom_type != "LineString":
        got = max(got.geoms, key=lambda g: g.length, default=None) if hasattr(got, "geoms") else None
    return line if got is None or got.is_empty else got


def outer(p, k):
    """+1 or -1: the side of track k of a piece that is away from its other track (left where it has none)."""
    if len(p["tracks"]) < 2:
        return 1
    t, m = p["tracks"][k], p["tracks"][k].interpolate(0.5, normalized=True)
    s = t.project(m)
    a, b = t.interpolate(max(0.0, s - 1)), t.interpolate(min(t.length, s + 1))
    q = p["tracks"][1 - k]
    n = q.interpolate(q.project(m))
    return -1 if (b.x - a.x) * (n.y - m.y) - (b.y - a.y) * (n.x - m.x) > 0 else 1


def strips(p, runs=(), k=0):
    """A piece's strips for the page: the built style along the outer side of each track, the read runs outside it."""
    out, named = [], set()

    def add(line, off, style, what):
        label = f"{what}: {NAME[style]}"
        out.append({"pts": [[round(x, 1), round(y, 1)] for x, y in beside(line, off).coords], "color": COLOUR[style], "w": 0.7,
                    **({} if label in named else {"label": label})})
        named.add(label)
    for i, t in enumerate(p["tracks"]):
        add(t, BESIDE[0] * outer(p, i), p["style"], "built")
    for a, b, style, _ in runs:
        if style and b - a > 0.5:
            add(substring(p["tracks"][k], a, b), BESIDE[1] * outer(p, k), style, "read")
    return out


def said(runs):
    """Read runs in words, in metres from the card's `from` mark."""
    name = lambda st, sure: f"{NAME[st]} ({sure})" if st else {"paved": "paved, its kind not seen", "other": "none of the styles"}.get(sure, "not seen")  # noqa: E731
    if len(runs) == 1:
        return name(*runs[0][2:4]) + (" all along" if runs[0][2] else "")
    return ", ".join(f"{name(st, sure)} {a:.1f}-{b:.1f} m" for a, b, st, sure in runs)


def marked(p):
    """Whether an answer of the maintainer laid a metre or more of a piece (SLIVER joins shorter ones away)."""
    return any(p["by"].get(k, 0.0) >= 1.0 for k in MARKED + PINNED)


def group(p, c, table, mine=()):
    """Where a piece's card stands: "offered" (read otherwise, for sure, and such readings are trusted), "doubtful"
    (read otherwise, not trusted), "marked" (read otherwise than the maintainer answered there: `mine`, `answers_at`),
    "unread", "same" (as built, by a trusted reading), "likely" (as built, by one that is not), or None: no card."""
    import style_reading as R
    by = laid_by(p)
    if by in PINNED or (by in MARKED and (c is None or c["outcome"] in ("same", "unread"))):
        return None
    if c is None or c["outcome"] == "unread":
        return "unread"
    if any(q[2] for q in mine):
        return "marked"
    if c["outcome"] == "same":
        return "same" if c["sure"] and R.trusted(table, p["style"], "sure") else "likely"
    if marked(p):
        return "marked"
    if len(p["tracks"]) > 1 and c.get("twin") != "same":
        return "doubtful"
    return "offered" if all(r[2] and R.trusted(table, *r[2:4]) for r in c["runs"] if R.against(p["style"], r)) else "doubtful"


RANK = {"offered": 5, "doubtful": 4, "marked": 3, "unread": 2, "likely": 1, "same": 0}


def read_as(p, c):
    """The style most of what differs was read as, or the built one where nothing does; None unread, or where all that
    differs was seen only as paved or as none of the styles."""
    if c is None or c["outcome"] == "unread":
        return None
    m = {}
    for a, b, st, _ in c["runs"]:
        if st and (st != p["style"] or c["outcome"] == "same"):
            m[st] = m.get(st, 0.0) + b - a
    return max(m, key=m.get, default=None)


def card(p, frame, where, c=None, table=(), flight="", mine=(), **extra):
    """A piece's card: its marks at the two ends of the track that was read (its first where none was), its style and
    what laid it, what was read (`c`: tools/style_reading.py `compared`) and how such readings stood to the
    maintainer's answers (`table`), what they answered there before (`mine`: `answers_at`), the answers."""
    import style_reading as R
    how, k = group(p, c, table, mine) or "unread", c["track"] if c else 0
    ln, m = p["tracks"][k], p["tracks"][0].interpolate(0.5, normalized=True)
    a, b = ln.coords[0], ln.coords[-1]
    ll = lambda x, y: [round(float(v), 7) for v in frame.ll(x, y)]  # noqa: E731
    lat, lon = ll(m.x, m.y)
    drawn = NAME[p["style"]]
    by = ", ".join(f"{BY.get(s, s)} {v:.0f} m" for s, v in sorted(p["by"].items(), key=lambda kv: -kv[1]))
    runs = [r for r in c["runs"]] if c else []
    against = [r for r in runs if R.against(p["style"], r)]
    differs = sorted({(st, sure) for _, _, st, sure in against if st})
    points = [[*r, r in against and how == "offered", ends_on(p, k, r[0], r[1], ll)] for r in runs if r[2]]
    if how == "unread":
        text = "The photo does not tell" + (", only that it is flat paving, in shade" if c and c["paved"] >= 0.5 else "")
        if c and c["paved"] >= 0.5 and p["style"] in ("grass", "ballast"):
            text += f", so not {drawn}"
        text += f"; read of it: {said(runs)}." if points else "."
    else:
        text = f"Read on the photo{f' of {flight}' if flight else ''}{', one of the two tracks' if len(p['tracks']) > 1 else ''}: {said(runs)}."
        if len(runs) > 1:
            text += f" Metres from the mark \"from\", within {R.ERROR} m."
        for kind, what in (("paved", "seen only as flat paving"), ("", "hidden")):
            got = [f"{a:.1f}-{b:.1f} m" for a, b, q in c.get("taken", ()) if q == kind and (q or b - a >= 3.0)]    # (a mast's shadow is not worth a word)
            text += f" Of it {', '.join(got)} {what}, taken as the style on both sides." if got else ""
        told = []
        for st, sure in differs or sorted({(r[2], r[3]) for r in runs if r[2]}):
            right, n, was = R.record(table, st, sure)
            told.append(f"{NAME[st]} ({sure}) " + (f"right in {right} of {n}" + (
                f" (else {', '.join(NAME.get(k, k) for k in was)})" if was else "") if n else "untested"))
        text += f" Your earlier answers where it was read so: {', '.join(told)}." if told else ""
        if against and c.get("twin"):
            text += {"same": " The other track looked the same to one look that knew this reading: an answer is laid on BOTH tracks, so look at both.", "differs": " THE OTHER TRACK IS LAID IN SOMETHING ELSE along it."}.get(
                c["twin"], " The other track was not judged.")
        if how == "doubtful":
            text += " Not offered: judge by the picture."
    if mine:
        text += " Your own answers along it: " + ", ".join(f"{i} says {SAID.get(v) or NAME.get(v, v)}" + (f" (\"{note}\")" if note else "") for i, v, _, note in mine) + "."
        if how == "marked":
            no = [q[0] for q in mine if q[2]]
            text += (f" The reading goes against {', '.join(no)}" if no else " The reading differs from the build beside it") + f" and is not offered: {drawn} stays built unless you answer."
    writes = [r for r in against if r[2]] if how == "offered" else []
    rest = how == "offered" and sum(r[1] - r[0] for r in writes) < ln.length - 1.0
    as_read = AS_READ + ", ".join(f"{NAME[st]} {a:.0f}-{b:.0f} m" for a, b, st, _ in writes) + "; the rest stays" if rest else (
        AS_READ + NAME[writes[0][2]] if len(writes) == 1 else AS_READ + ", ".join(f"{NAME[st]} {a:.0f}-{b:.0f} m" for a, b, st, _ in writes))
    if len(p["tracks"]) > 1:
        t = p["tracks"][1 - k]
        beside_it = sum(abs(t.project(ln.interpolate(r[1])) - t.project(ln.interpolate(r[0]))) for r in writes)
        less = sum(r[1] - r[0] for r in writes) - beside_it >= 3.0 or not rest and t.length - beside_it >= 3.0
        as_read += ", on both tracks" + (f" (on the other {beside_it:.0f} m of its {t.length:.0f}, what lies beside it)" if less else "")
    # (a key is an answer's place in the list: every card has the same thing in the same place)
    options = ([UNSURE] + [f"{n}, {AS_DRAWN}" if n == drawn else n for n in STYLES] + [TRACKS_DIFFER]
               + [as_read if how == "offered" else NOT_READ, OTHER] + [n + PLACED for n in STYLES])
    return {"kind": KIND, "id": f"piece-{lat:.5f}-{lon:.5f}", "x": round(m.x, 1), "y": round(m.y, 1),
            "status": "review", "place": [round(lat, 6), round(lon, 6)], "between": [ll(*a[:2]), ll(*b[:2])],
            "ends": [[ll(*q) for q in legs(t)] for t in p["tracks"]],
            "style": p["style"], "by": laid_by(p), "class": klass(p), "length": round(p["length"]), "tracks": len(p["tracks"]),
            "flat": True,
            "marks": [{"x": round(a[0], 1), "y": round(a[1], 1), "label": "from", "color": "#3e9dff"},
                      {"x": round(b[0], 1), "y": round(b[1], 1), "label": "to", "color": "#ffffff"}],
            **({"yours": [i for i, *_ in mine]} if mine else {}), **({"counter": [q[0] for q in mine if q[2]]} if any(q[2] for q in mine) else {}),
            "title": ("against your own answer: " if how == "marked" else "") + f"{drawn} by {laid_by(p)}, {p['length']:.0f} m: " + ("not seen" if how == "unread" else "read " + (
                "as built" if not against else ", ".join(dict.fromkeys(NAME.get(r[2], "paved" if r[3] == "paved" else "something else")
                                                                       for r in runs if r[2] or r in against)))),
            **({"read": [{"from": r[0], "to": r[1], "style": r[2], "sure": r[3], **({"write": True} if r[4] else {}), "between": [r[5][0][0], r[5][0][-1]], "ends": r[5]}
                         for r in points], "how": how} if c else {}),
            "lines": strips(p, runs, k),
            "options": options, "place_options": {n + PLACED: 2 for n in STYLES},
            "info": f"{where}: {p['length']:.0f} m of {f"both tracks (the shorter {min(t.length for t in p['tracks']):.0f} m)" if len(p['tracks']) > 1 else 'one track'} built as "
                    f"{drawn} ({by}). {text} What {'are both tracks' if len(p['tracks']) > 1 else 'is it'} laid in between the two marks?",
            **extra}


def legs(ln, step=40.0):
    """The points that name a track from end to end: its two ends, and where it curves one every `step` m or less, so that
    no other way between the ends is as short."""
    n = 1 if ln.length < 1.005 * math.dist(ln.coords[0][:2], ln.coords[-1][:2]) + 0.05 else math.ceil(ln.length / step)
    return [ln.interpolate(i / n, normalized=True).coords[0][:2] for i in range(n + 1)]


def ends_on(p, k, a, b, ll):
    """[[from, ..., to], ...] of a stretch a..b m along a piece's track k: its points on that track, then those beside it
    on the other (`legs`; `ll`: city metres to lat, lon)."""
    ln, out = p["tracks"][k], []
    q = [ln.interpolate(a), ln.interpolate(min(b, ln.length))]
    for t in [ln, *(t for t in p["tracks"] if t is not ln)]:
        s = [a, min(b, ln.length)] if t is ln else [t.project(x) for x in q]
        part = substring(t, *s)
        out.append([ll(*x) for x in (legs(part) if part.length > 0 else [part.coords[0][:2]] * 2)])
    return out


def placed_on(T, passes, ends, pts):
    """The two points placed on the map (`pts`, city metres) as points on each of a piece's tracks (`ends`: the piece's
    own points on each): beside them on that track, and past its end on the way trams run on from it (`beyond`). None
    where they hold less than a metre of every one, or one lies over PAST m from them all: not placed for this piece."""
    out, own = [], [LineString(q) for q in (track_marks.one_track(T, passes, q) for q in ends) if len(q) > 1]
    if not own or any(shapely.distance(own, shapely.Point(p)).min() > PAST for p in pts):
        return None
    for ln in own:
        s, more = zip(*[(ln.project(p), beyond(T, passes, ln, p)) for p in map(shapely.Point, pts)])
        if None in more or abs(s[0] - s[1]) < 1.0:
            continue
        lo, hi = (0, 1) if s[0] < s[1] else (1, 0)
        line = more[lo][::-1] + [x[:2] for x in substring(ln, s[lo], s[hi]).coords] + more[hi]
        out.append(legs(LineString([p for p, r in zip(line, [None, *line]) if r is None or math.dist(p, r) > 0.01])))
    return out or None


def beyond(T, passes, ln, p, aside=0.5):
    """The way on from the end of a track `ln` to beside a point placed past it ([(x, y), ...]); [] for one beside it, None for one
    off it that no way leads to.
    The nearest way on counts, and each metre the point lies beside it as two."""
    s, beside = ln.project(p), [] if ln.distance(p) <= track_marks.REACH else None
    if 0.05 < s < ln.length - 0.05:
        return beside
    end, back = (ln.interpolate(s), ln.interpolate(min(1.0, ln.length) if s <= 0.05 else max(0.0, ln.length - 1.0)))
    if (p.x - end.x) * (end.x - back.x) + (p.y - end.y) * (end.y - back.y) < aside:    # (beside the end, not past it)
        return beside
    best, bound = None, track_marks.SLACK * p.distance(end) + track_marks.MARGIN
    for a in track_marks.near(T, (end.x, end.y), 0.1):
        for b in track_marks.near(T, (p.x, p.y)):
            for w, turned in ((track_marks.way(T, passes, a, b, bound), False), (track_marks.way(T, passes, b, a, bound), True)):
                pts = track_marks.along(T, w or ())
                if len(pts) < 2 or LineString(pts).intersection(ln.buffer(0.1)).length > 1.0:   # (back along the piece)
                    continue
                score = LineString(pts).length + 2 * T.lines[b[0]].distance(p)
                if best is None or score < best[0]:
                    best = (score, pts[::-1] if turned else pts)
    return best[1] if best else None


def answers_at(p, ev, c=None, near=4.5, least=1.0):
    """[(id, answer, does the reading `c` go against it?, their note)] of the maintainer's answers (tools/style_reading.py
    `evidence`) along a piece's tracks, `least` m or more within `near` m (an answer that names one track: on that track) or where the build holds it (`held`: on every
    track within track_marks.REACH m of its two points), laid in the build or not. Against it goes a
    metre of another style that an easy answer to the card would write there ("as read", or as built where it reads so);
    against a change of surface, one style all along; against no change, two (both beside the answer's own place: the build
    lays neither)."""
    import style_reading as R
    k = c["track"] if c else 0
    ln, out = p["tracks"][k], []
    runs = [] if c is None or c["outcome"] == "unread" else [(0.0, ln.length, p["style"])] if c["outcome"] == "same" else [
        r[:3] for r in c["runs"] if r[2] and R.against(p["style"], r)]
    for e in ev:
        by = track_marks.ONE if e.get("one") else near      # (an answer that names one track says nothing of the one beside it: Drinopol, #1545)
        if all(t.distance(e["line"]) > by and (e.get("held") is None or t.distance(e["held"]) > 0.3) for t in p["tracks"]):
            continue        # (out of reach: most are, and the bands below cost a hundred times as much)
        band, along, no = e["line"].buffer(by, cap_style="flat"), 0.0, False
        if e.get("held") is not None:
            band = band.union(e["held"].buffer(0.3, cap_style="flat"))
        for t in p["tracks"]:
            on = t.intersection(band).length if t.intersects(band) else 0.0
            by_it = t.intersection(e["line"].buffer(by, cap_style="flat")).length if on >= least and e["answer"] in ("border", "none") else 0.0
            if on < least:
                continue
            along, m = max(along, on), {}
            for a, b, st in runs:
                q = [ln.interpolate(a), ln.interpolate(min(b, ln.length))]
                part = substring(t, *((a, min(b, t.length)) if t is ln else (t.project(x) for x in q)))
                m[st] = m.get(st, 0.0) + part.intersection(band).length
            if runs:
                m[p["style"]] = m.get(p["style"], 0.0) + max(0.0, on - sum(m.values()))
            seen = [st for st, v in m.items() if v >= least]
            if e["answer"] == "border":
                no |= len(seen) == 1 and by_it >= 0.9 * e["line"].length
            elif e["answer"] == "none":
                no |= len(seen) > 1 and by_it >= least
            elif e["answer"] != "note":
                fits = {"paved": R.PAVED, "not grass": [s for s in R.READ if s != "grass"]}.get(e["answer"], (e["answer"],))
                no |= any(st not in fits for st in seen if any(st == r[2] for r in runs))
        if along:
            out.append((e["id"], e["answer"], no, e.get("note", "")))
    return out


def own_ids(cs):
    """Gives cards that share an id (their pieces' middles within a metre) a longer one each, and says which ids they
    shared; stops where they share that too: a card must not take another's place, nor its answer."""
    def shared():
        n = Counter(c["id"] for c in cs)
        return sorted(i for i, k in n.items() if k > 1)
    both = shared()
    for c in cs:
        if c["id"] in both:
            c["id"] = "piece-{:.6f}-{:.6f}".format(*c["place"])
    if shared():
        raise SystemExit(f"two pieces of one place, their answers cannot be told apart: {', '.join(shared())}")
    return both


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
    head = {k: v for k, v in body.items() if k not in ("findings", "settled")}
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "findings": [\n')
        f.write(",\n".join("  " + json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in body["findings"]))
        f.write("\n ]")
        if body.get("settled"):
            f.write(',\n "settled": [\n' + ",\n".join("  " + json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in body["settled"]) + "\n ]")
        f.write("\n}\n")


def withdrawn(i, p, c, how, evidence):
    """A card settled on the photos as its set keeps it: what it was, what it is settled as, what was seen (#1545)."""
    v = {"ruling": "setts stay by the ruling alone (the maintainer, 2026-12-24, #1114): asphalt was read once",
         "built": f"stays as built: {NAME[p['style']]}", "ruled": "setts stay, which read as asphalt (the maintainer, 2026-12-24, #1114)",
         "read": "as read on the photos (data/truth.json trackPieces)"}[how]
    return {"id": i, "title": c["title"], "x": c["x"], "y": c["y"], "class": c["class"], "v": v, "by": "ruling" if how == "ruling" else "photo", "look": evidence}


def in_a_row(cs, at=None):
    """Cards in an order to walk them: each the nearest to the one before it, from `at` (their westernmost without it)."""
    left, out = list(cs), []
    while left:
        c = min(left, key=lambda c: (c["x"], c["y"]) if at is None else (math.hypot(c["x"] - at[0], c["y"] - at[1]), c["id"]))
        left.remove(c)
        out.append(c)
        at = c["x"], c["y"]
    return out


def write_unseen(path, dark, graph, log=print):
    """The pieces neither flight shows, [(line or None, m along it, card)], as one set: along each line, then the city's others
    each beside the last (the maintainer, 2026-12-24, #1545: "I can still check the places where no flight shows the track")."""
    got = [{**c, "title": f"line {ln}, {s} m: {c['title']}", "s0": s} for ln, s, c in dark if ln]
    got += in_a_row([c for ln, _, c in dark if not ln], (got[-1]["x"], got[-1]["y"]) if got else None)
    if not got:
        if os.path.exists(path):
            os.remove(path)
        return
    out = [{**{k: v for k, v in c.items() if k not in ("class", "mag")}, "mag": len(got) - n} for n, c in enumerate(got)]
    write_set(path, {"schema": 1, "issue": 1114, "line": "city", "graph": graph,
                     "title": "Track no flight shows (crowns, shade, roofs), along the lines and then across the city: what is it laid in? "
                              "The first answer writes nothing",
                     "findings": out})
    log(f"{len(out)} cards of track neither flight shows, {sum(1 for ln, *_ in dark if ln)} of them along the lines")


def standing_in(review, settled=False):
    """The ids of the pieces that have a card in the sets as they lie there; `settled`: or had one, that was withdrawn."""
    out = set()
    for n in os.listdir(review):
        if n.startswith("track-pieces-") or n == "city-track-pieces.json":
            with open(os.path.join(review, n), encoding="utf-8") as f:
                body = json.load(f)
            out |= {c["id"] for c in body["findings"] + (body.get("settled", []) if settled else [])}
    return out


def cards(lines, root=ROOT, log=print):
    import style_reading as R
    from geo import Frame
    F = Frame()
    g, st, T, read = load(root)
    ps = [p for p in pieces(T, st["styles"]) if p["length"] >= MIN_CARD]
    reading, kept = R.kept(root) or (None, {})
    cs = R.compared(ps, reading) if reading else [None] * len(ps)
    table, flight = kept.get("agreement") or (), kept.get("flown", "")
    truth = read("truth.json")
    done = {a.get("card", a["id"]): a for a in (truth.get("trackPieces") or {}).get("answers", [])}
    names = read("city.stops.json")["stops"]
    near = lambda x, y: "near " + min(names, key=lambda q: math.hypot(q["q"][0] - x, q["q"][1] - y))["name"]  # noqa: E731
    made, how, saw, all_ = {}, {}, {}, []
    ev = R.evidence(T, truth, F, root, notes=True)
    for p, r in zip(ps, cs):
        m = p["tracks"][0].interpolate(0.5, normalized=True)
        mine = answers_at(p, ev, r)
        all_.append((p, card(p, F, near(m.x, m.y), r, table, flight, mine), group(p, r, table, mine), read_as(p, r)))
    both = own_ids([c for _, c, _, _ in all_])
    log(f"{len(all_)} pieces, {len(both)} ids shared by two and lengthened{': ' if both else ''}{', '.join(both)}")
    import style_second
    seen_twice = style_second.verdicts([q[0] for q in all_], lambda p, c: answers_at(p, ev, c), root) or [(None, "", None, [])] * len(all_)
    gone = {}
    photo = lambda i: i in done and str(done[i].get("source", "")).startswith(PHOTO)  # noqa: E731
    for (p, c, h, was), (settled, why, two, rows) in zip(all_, seen_twice):
        i = c["id"]
        made[i], how[i], saw[i] = (p, c), h, was
        if settled and h:
            gone[i] = withdrawn(i, p, c, settled, style_second.look(two, rows) if settled != "ruling" else style_second.once(two, rows))
        elif why:
            c["info"] += " " + style_second.WHY[why][0].upper() + style_second.WHY[why][1:] + "."
        if not settled and two and two.get("again"):
            c["info"] += " " + style_second.READ_AGAIN + style_second.AGAIN[two["again"]] + "."
    asked, review = set(), os.path.join(root, "reports", "review")
    standing, back = standing_in(review), standing_in(review, settled=True)    # (what was settled and is not any more is asked again)
    unseen, dark = {i for i, q in zip(made, seen_twice) if not q[0] and q[1] == "unseen"}, []    # (asked in a set of their own, UNSEEN)
    for ln in sorted({*lines, *LINES.split(",")}, key=int):    # (every line, whichever are written: a piece is asked in one set)
        along = {}
        route = read(f"line{ln}.json")["route"]
        for key in ("path", "pathBack"):
            for x in route.get(key) or []:
                along.setdefault(x[0], []).append(x)
        mine = {}
        for i, (p, c) in made.items():
            s = route_s(p, along)
            if s is not None and i not in asked and (i not in done or i in gone and photo(i)) and how[i]:
                mine.setdefault(how[i], []).append((s, i))
        for v in mine.values():
            v.sort()
        asked |= {i for v in mine.values() for _, i in v}
        off = [gone[i] for v in mine.values() for _, i in v if i in gone]
        mine = {h: got for h, v in mine.items() if (got := [q for q in v if q[1] not in gone])}
        if ln not in lines:
            continue
        path = os.path.join(review, f"track-pieces-{ln}.json")
        if not mine and not off:
            if os.path.exists(path):
                os.remove(path)
            log(f"line {ln}: no cards")
            continue
        rows = [(RANK[h], s, made[i][1]) for h, v in mine.items() for s, i in v]
        rows.sort(key=lambda r: (-r[0], r[1]))
        dark += [(ln, round(s), c) for _, s, c in sorted(rows, key=lambda r: r[1]) if c["id"] in unseen]
        rows = [r for r in rows if r[2]["id"] not in unseen]
        out = [{**c, "line": ln, "s0": round(s), "mag": len(rows) - n} for n, (_, s, c) in enumerate(rows)]   # (the list's order)
        body = {"schema": 1, "issue": 1114, "line": ln, "graph": g["build"],
                "title": "Track style pieces along the line: what each is laid in, and where it begins and ends; read otherwise than "
                         "built first", "findings": out, **({"settled": off} if off else {})}
        write_set(path, body)
        log(f"line {ln}: {len(out)} cards (" + ", ".join(
            f"{h} {len(mine[h])}" for h in RANK if h in mine) + f"), {len(off)} settled on the photos")
    # the city's set by rule and sample: a class is a built style with the one read there
    # Two readings alike count as an answer that keeps the class's rule: no other card in its place. The maintainer's ruling on setts is
    # none, it says nothing of the readings; and a card that stands in the sets now stays one until it is settled or answered.
    members, rules, verdicts = {}, {}, {}
    ruled = {i for i, q in zip(made, seen_twice) if q[0] in ("ruled", "ruling")}
    must = {i for i, q in zip(made, seen_twice) if i in back and not q[0] and q[1]}

    def put(i, k, rule):
        members.setdefault(k, []).append(i)
        rules[k] = rule
    ours = lambda i: NAME[made[i][0]["style"]]  # noqa: E731
    otherwise = {}
    for i, (p, c) in made.items():
        if i in asked:
            continue
        if (i in gone or photo(i)) and i not in ruled:
            verdicts[i] = True
        elif i in done and not photo(i):
            verdicts[i] = how[i] == "offered" if done[i].get("asRead") else verdict(
                saw[i] if how[i] == "offered" else p["style"], done[i].get("style"))
        if how[i] in ("offered", "doubtful"):
            otherwise.setdefault((how[i], p["style"], saw[i]), []).append(i)
        elif how[i] == "marked":
            put(i, "read otherwise than you answered", "not offered: what is built stays until you answer")
        elif laid_by(p) == "photo" and i not in done:   # (it agrees with itself: no proof of the readings beside the others)
            put(i, f"{ours(i)}, laid as read", f"the photo reads {ours(i)}, where only the default panels lay")
        elif how[i] in ("same", "likely") or i in done:
            put(i, f"{ours(i)}, read so", f"the photo reads {ours(i)} as it is built")
        elif how[i]:
            put(i, f"{ours(i)}, not told", f"the photo does not tell: {ours(i)} stays as built")
    for (h, _, read_style), ids in otherwise.items():
        for i in ids:
            k = f"{ours(i)}, read {NAME[read_style] if read_style and len(ids) >= SAMPLE else 'otherwise'}" + (", in doubt" if h == "doubtful" else "")
            put(i, k, f"the photo reads something else, for sure, than {ours(i)}; the build keeps {ours(i)} until readings may lay it"
                if h == "offered" else f"the photo reads something else, but not for sure or in a way that is too often wrong: {ours(i)} stays")
    size = lambda i: "short" if made[i][0]["length"] < SPLIT[0] else "middle" if made[i][0]["length"] < SPLIT[1] else "long"  # noqa: E731
    source = lambda i: laid_by(made[i][0])  # noqa: E731
    classes, ask, _ = review_rule.plan(members, rules, verdicts, {c: [("laid by", source), ("length", size)] for c in rules}, n=SAMPLE,
                                       must=must, ruled=ruled)
    out = [{**made[i][1], "class": k, "mag": RANK[how[i]] * 1e4 + made[i][0]["length"]} for i, k in ask.items() if how[i]]
    if lost := sorted(i for i in must if how[i] and i not in done and i not in asked and i not in ask):
        raise SystemExit(f"{len(lost)} pieces asked before and not settled would lose their card: {', '.join(lost[:5])}")
    path = os.path.join(review, "city-track-pieces.json")
    if sorted(lines, key=int) == sorted(LINES.split(","), key=int):
        dark += [(None, None, c) for c in out if c["id"] in unseen]
        write_unseen(os.path.join(review, UNSEEN), dark, g["build"], log)
    for k in classes:
        if n := sum(c["class"] == k["class"] and c["id"] in unseen for c in out):
            k["cards"], k["elsewhere"] = k["cards"] - n, n
    out = [c for c in out if c["id"] not in unseen]
    if out:
        body = {"schema": 1, "issue": 1114, "line": "city", "graph": g["build"],
                "title": "Track style pieces of the city off the lines with sets of their own, by what is built and what the photo reads: a sample "
                         "of each",
                "rule": "A piece is the track of one style between two style borders; its class is the built style with the "
                        "one read on the orthophoto. The sample says how far the readings can be trusted; by themselves they enter "
                        "the build only where the default panels alone lay.",
                "classes": classes, "findings": sorted(out, key=lambda c: (c["class"], -c["mag"])),
                "settled": [gone[i] for i, q in zip(made, seen_twice) if i in gone and i not in asked and (i in standing or q[3])]}   # (else never a card)
        write_set(path, body)
    elif os.path.exists(path):
        os.remove(path)
    log(f"the city: {len(made)} pieces of {MIN_CARD:.0f} m and more in {len(members)} classes; {len(out)} cards by rule and sample, "
        f"{len(asked)} pieces along the lines {', '.join(sorted(lines, key=int))}")
    for k, v in sorted(members.items(), key=lambda kv: -len(kv[1])):
        log(f"  {k}: {len(v)}")
    return made


def answers_of(reviews, stores, found):
    """({card id: the newest answer record} of the track piece cards in the review stores, [the ids answered that no set
    holds any more]). An answer that writes nothing gives way to one of another store that does, whichever is newer:
    not knowing is no answer against knowing."""
    newest, gone = {}, set()
    for name in stores:
        ap = os.path.join(ROOT, reviews, f"{name}.json")
        if not os.path.exists(ap):
            continue
        with open(ap, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") not in (KIND, SWEEP) or not r.get("id") or not r.get("v"):
                continue
            if r["id"] not in found:
                gone.add(r["id"])
                continue
            rank = lambda q: (not q["v"].startswith("unsure"), q.get("t", 0))  # noqa: E731
            if r["id"] not in newest or rank(r) > rank(newest[r["id"]]):
                newest[r["id"]] = r
    return newest, sorted(gone)


def given_for(c, r):
    """Whether an answer was given for the piece its card holds now: as many tracks and, unless its ends were placed on
    the map, the length (of two tracks each one's, where the card said both) within 2 m, by the card's words the page kept with it. A piece whose ends moved keeps its id
    where its middle stays."""
    was, now = (SHAPE.search(x.get("info") or "") for x in (r, c))
    return bool(was and now) and was[2] == now[2] and (r["v"].endswith(PLACED) or all(
        abs(int(was[i]) - int(now[i])) <= 2 for i in (1, 3) if was[i] and now[i]))


def exact(c, r, frame, graph=None):
    """A card's answer as exact pieces for data/truth.json: one, one for each style read ("as read": what the photo
    hides gives none); none where it gives none (unsure, each track differently, a placed answer without its two points or with them off the piece's track, "as read" of a card written
    again without its reading). `graph`: (Tracks, its passes), for the tracks two placed points name."""
    v = r.get("v") or ""
    day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
    end = {**({"note": r["note"]} if r.get("note") else {}), "source": f"user, track piece review (tools/style_pieces.py), {day} (#1114)"}
    if v.startswith(AS_READ):
        if v not in c.get("options", ()):
            return []
        return [{"id": f"{c['id']}-r{k}", "card": c["id"], "style": q["style"], "between": q["between"], "ends": q["ends"], "asRead": True, "drawn": c["style"],
                 "by": c["by"], **end} for k, q in enumerate(c["read"]) if q.get("write")]
    placed = v.endswith(PLACED)
    name = v[:-len(PLACED)] if placed else v.split(", " + AS_DRAWN)[0]
    if name not in STYLES:
        return []
    between, ends = c["between"], c["ends"]
    if placed:
        if any(r.get(k) is None for k in ("px", "py", "px2", "py2")):
            return []
        ll = lambda q: [round(float(v), 7) for v in frame.ll(*q)]  # noqa: E731
        pts = [(r["px"], r["py"]), (r["px2"], r["py2"])]
        ends = placed_on(*graph, [[tuple(map(float, frame.xy(*q))) for q in t] for t in ends], pts)
        if ends is None:
            return []
        between, ends = [ll(q) for q in pts], [[ll(q) for q in t] for t in ends]
    return [{"id": c["id"], "style": STYLES[name], "between": between, "ends": ends, **({"placed": True} if placed else {}),
             "drawn": c["style"], "by": c["by"], **end}]


def do_import(lines, reviews):
    from geo import Frame
    from cross_level import write_truth
    F = Frame()
    found = {}
    for name in [f"track-pieces-{ln}" for ln in lines] + [UNSEEN[:-5], "city-track-pieces"]:
        cp = os.path.join(ROOT, "reports", "review", f"{name}.json")
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as f:
                for c in json.load(f)["findings"]:
                    found.setdefault(c["id"], c)
    newest, gone = answers_of(reviews, [f"line{ln}" for ln in lines] + ["city"], found)
    truth_p = pathlib.Path(ROOT, "data", "truth.json")  # (write_truth reads it as a path)
    with open(truth_p, encoding="utf-8") as f:
        truth = json.load(f)
    got = {a["id"]: a for a in (truth.get("trackPieces") or {}).get("answers", [])}
    n, changed, kept, off, half, other, wrote, graph = 0, [], [], [], [], [], [], None
    for i, r in newest.items():
        if r["v"].endswith(PLACED) and graph is None:
            T = load()[2]
            graph = T, track_marks.passes_of(T)
        es = exact(found[i], r, F, graph)
        if es and not given_for(found[i], r):
            other.append(i)
        elif es:   # (the card's own earlier answer gives way whole: "as read" is several pieces)
            got = {k: a for k, a in got.items() if a.get("card", k) != i}
            got.update((e["id"], e) for e in es)
            n += 1
            m = [[LineString([F.xy(*q) for q in t]).length for t in e["ends"]] for e in es]
            wrote.append((i, sum(map(sum, m)), "; ".join(f"{e['style']} {' + '.join(f'{x:.0f}' for x in v)} m" for e, v in zip(es, m)), SHAPE.search(found[i]["info"])[0][2:]))
            if len(es) == 1 and len(es[0]["ends"]) < len(found[i].get("ends", ())):
                half.append(i)
        elif r["v"].startswith(AS_READ):
            changed.append(i)
        elif r["v"].endswith(PLACED):
            off.append(i)
        elif any(i in (k, a.get("card")) for k, a in got.items()):
            kept.append(i)
    write_truth(truth_p, {"note": TRUTH_NOTE, "answers": sorted(got.values(), key=lambda a: a["id"])}, "trackPieces")
    with open(truth_p, encoding="utf-8") as f:
        readers = json.load(f)["readers"]
    if "trackPieces" not in readers:
        write_truth(truth_p, {**readers, "trackPieces": READER}, "readers")
    print(f"data/truth.json trackPieces: {len(got)} exact pieces ({n} answers in this import; {len(newest) - n} answers give none)")
    for i, _, what, card in sorted(wrote, key=lambda w: -w[1]):     # (the longest first; each track's metres, between the points that name it)
        print(f"  {i} writes {what} (its card: {card})")
    gone = [i for i in gone if not any(i in (k, a.get("card")) for k, a in got.items())]
    for ids, what in ((gone, "answers whose card no set holds any more, NOT imported: ask them again"),
                      (changed, "\"as read\" answers whose reading has changed since, NOT imported: ask them again"),
                      (other, "answers given for a piece of another length or number of tracks than the card has now, NOT imported: ask them again"),
                      (off, f"answers whose two placed points are missing, off the piece's track or over {PAST:.0f} m from it, NOT imported: place them again"),
                      (half, "answers for a double track whose placed points hold on one of its tracks only, imported for that one"),
                      (kept, "cards answered with nothing to write now, the piece imported before kept: take it out of data/truth.json by hand if meant")):
        if ids:
            print(f"{len(ids)} {what}: {', '.join(ids)}")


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
