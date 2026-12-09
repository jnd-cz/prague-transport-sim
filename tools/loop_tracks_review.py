# SPDX-License-Identifier: AGPL-3.0-or-later
"""The resting tracks of terminus loops for review (#1161; before it #715, #940): on which track of a loop of several a
line's trams rest between arriving and leaving again, answered into data/truth.json `loopTracks`.

    python -P -E tools/loop_tracks_review.py            # reports/review/loop-tracks.json, the whole city's
    python -P -E tools/loop_tracks_review.py --import   # the answers (reports/reviews/*.json) into data/truth.json

A card is a line at a terminus whose turns there may rest on two loop tracks or more (data/city.rests.json, built by
tools/loop_rests.py, which finds the tracks: side by side near the stops, over the ways round of all the lines turning
there). Each of its tracks is marked on the card where the first waiting tram's front stands, and is an answer; our
guess is the track loop_rests.py gives the line (the maintainer's rule by the room its waiting trams take, 2026-12-09),
and an answer data/truth.json already records is shown as given. A note saying "diverted" (or "odklon") records the
line as diverted on that track; the newest answer of a card wins, and moves the line off the terminus's other tracks.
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
import graph_routes as R  # noqa: E402
import loop_rests as LR  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KIND = "loop track"
ISSUE = 1161
LINE = "city"    # (the set opens on the city's page: ?line=city&review=reports/review/loop-tracks.json, #1114)
SET = "loop-tracks.json"
COLORS = ["#e8452c", "#2c7be8", "#22a35a", "#c77d00", "#9b4dd6"]
UNSURE = "unsure"


def platforms():
    """{GTFS stop ID: its platform's letter}."""
    import csv
    import io
    import zipfile
    with zipfile.ZipFile(R.GTFS) as z:
        return {r["stop_id"]: r["platform_code"] for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig"))}


def owner(marks, x, y, on=None):
    """The card's mark a fact's point (x, y) belongs to, and how far: the mark whose track it lies nearest (`on(edge, x,
    y)`: m off the edge), else the nearest mark (side by side 3.5-5 m apart, a point along the track can lie nearer
    the other's mark: Starý Hloubětín's, #1161)."""
    d = (lambda m: on(m["edge"], x, y)) if on else (lambda m: math.hypot(x - m["x"], y - m["y"]))
    m = min(marks, key=d)
    return m, d(m)


def recorded(truth, terminus, arrive, line, marks, frame, on=None):
    """The track name data/truth.json loopTracks gives a line at a terminus: the card's mark its track's point belongs to."""
    for place in truth.get("loopTracks", {}).get("places", []):
        if place["terminus"] != terminus or place.get("arrive", terminus) != arrive:
            continue
        for t in place["tracks"]:
            names = {str(v) for v in t.get("lines", ())} | {str(v["line"]) for v in t.get("diverted", ())}
            if line in names and t.get("at"):
                x, y = map(float, frame.xy(*t["at"][0]))
                return owner(marks, x, y, on)[0]["label"]
    return None


def cards(rests, at, truth, frame, codes=None, on=None):
    """The city's cards: each line at each terminus whose turns there reach two loop tracks or more (`at(edge, off)`:
    the point (x, y) of a track, or (x, y, z) with its rail's height: the marks and the pin stand on it, #1168; `on`: as
    owner's)."""
    codes = codes or {}
    out = []
    for p in rests["places"]:
        tracks, arrive = p["tracks"], p.get("arrive", p["name"])
        for ln, v in sorted(p["lines"].items(), key=lambda kv: kv[0].zfill(3)):
            reach = sorted({i for k in v.get("turns", ()) for i in p["turns"].get(k, ())
                            if tracks[i]["name"] != LR.PLATFORM}, key=lambda i: tracks[i]["name"])
            if len(reach) < 2:
                continue
            marks = []
            for j, i in enumerate(reach):
                q = at(tracks[i]["edge"], tracks[i]["front"])
                mark = {"x": round(q[0], 2), "y": round(q[1], 2), "label": tracks[i]["name"], "color": COLORS[j % len(COLORS)],
                        "edge": tracks[i]["edge"]}
                if len(q) > 2 and q[2] is not None:
                    mark["z"] = round(q[2], 2)
                marks.append(mark)
            arr, dep = (v["turns"][0].split(">") + [""])[:2] if v.get("turns") else ("", "")
            where = p["name"] if arrive == p["name"] else f"{arrive} → {p['name']}"
            several = len(v.get("tracks", ())) > 1   # (a fact gives it several: the emptiest first)
            guess = " or ".join(tracks[i]["name"] for i in v.get("tracks", [v["track"]])) + (", the emptiest first" if several else "")
            why = {"rule": (f"the rule: single cars, long intervals and short stays on the shortest track, frequent lines "
                            f"and long waits on the longest; its waiting trams fill {v['need']:.0f} m on average, "
                            f"{v['most']} at once at most"),
                   "fact": "as recorded", "only": "the one its ways reach"}.get(v["by"], v["by"])
            card = {"id": f"{p['name']}|{ln}" if arrive == p["name"] else f"{arrive}>{p['name']}|{ln}", "kind": KIND,
                    "terminus": p["name"], "route": ln,
                    "x": round(sum(m["x"] for m in marks) / len(marks), 2), "y": round(sum(m["y"] for m in marks) / len(marks), 2),
                    "marks": marks, "options": [m["label"] for m in marks] + [UNSURE],
                    "info": (f"Line {ln} at {where}: on which track do its trams rest between arriving and leaving again? "
                             f"They arrive at {arrive} {codes.get(arr) or '?'} and leave from {p['name']} "
                             f"{codes.get(dep) or '?'}; the tracks are marked where the first one waiting stands. Our guess: "
                             f"{guess} ({why}). Write \"diverted\" in the note for a diversion's line.")}
            if all("z" in m for m in marks):
                card["z"] = round(sum(m["z"] for m in marks) / len(marks), 2)
            if arrive != p["name"]:
                card["arrive"] = arrive
            was = None if several else recorded(truth, p["name"], arrive, ln, marks, frame, on)
            if was:
                card["recorded"] = {"v": was, "t": 0}
            out.append(card)
    return out


def rail(heights, e, off):
    """The rail's top (m) `off` m along edge e by data/city.heights.json (mm a sample, `step` m apart), None where the
    file has none there."""
    z = heights["z"][e] or []
    f = off / heights["step"]
    i = max(0, min(len(z) - 2, int(f)))
    pair = [v for v in z[i:i + 2] if v is not None]
    if len(pair) < 2:   # (one sample, or one of the two missing: the one there is)
        return pair[0] / 1000 if pair else None
    u = min(1.0, max(0.0, f - i))
    return (pair[0] + (pair[1] - pair[0]) * u) / 1000


def edge_lines(g):
    """line(e): the graph's edge e as a LineString; on(e, x, y): m from (x, y) to it."""
    from shapely.geometry import LineString, Point
    import track_graph
    lines = {}

    def line(e):
        if e not in lines:
            lines[e] = LineString(track_graph.edge_points(g, e))
        return lines[e]
    return line, lambda e, x, y: line(e).distance(Point(x, y))


def write_set(root=ROOT):
    from geo import Frame
    rests = json.load(open(root / "data" / "city.rests.json", encoding="utf-8"))
    g = json.load(open(root / "data" / "city.graph.json", encoding="utf-8"))
    if rests["graph"] != g["build"]:
        sys.exit("data/city.rests.json is of another graph: tools/loop_rests.py first")
    truth = json.load(open(root / "data" / "truth.json", encoding="utf-8"))
    heights = json.load(open(root / "data" / "city.heights.json", encoding="utf-8"))
    if heights["graph"] != g["build"]:
        sys.exit("data/city.heights.json is of another graph: tools/rebuild.py's city phase first")
    line, on = edge_lines(g)

    def at(e, off):
        q = line(e).interpolate(off)
        return q.x, q.y, rail(heights, e, off)
    found = cards(rests, at, truth, Frame(), platforms(), on)
    path = root / "reports" / "review" / SET
    from atomic import replacing
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:   # (LF on every system, as the repository keeps it)
        # (answer_key: one terminus's lines share its point, so the page keeps their answers by the card's id, #1164)
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "graph": g["build"], "answer_key": "id",
                   "title": "Terminus loops: on which track each line's trams rest", "findings": found},
                  fh, ensure_ascii=False, indent=1)
    by = {}
    for c in found:
        by.setdefault(c.get("arrive", "") + " > " + c["terminus"] if c.get("arrive") else c["terminus"], []).append(c["route"])
    print(f"{len(found)} cards at {len(by)} termini ({sum(1 for c in found if c.get('recorded'))} answered): "
          + "; ".join(f"{k} {', '.join(v)}" for k, v in by.items()))


def apply(truth, card, answer, note, day, frame, on=None):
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
    near = None   # (the fact's track with a point that belongs to this mark: owner's)
    for t in place["tracks"]:
        for la, lo in t.get("at", []):
            m, d = owner(card["marks"], *map(float, frame.xy(la, lo)), on)
            if m is mark and d <= R.REST_NEAR + (0.0 if on else 1.0):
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
                      + f"user, review of loop tracks (reports/review/{SET}), {day}: line {ln}"
                      + (f" ({note})" if note else ""))
    return truth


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
            if r and r.get("kind") == KIND and c and r.get("v") in c["options"] and r.get("v") != UNSURE:
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    return out


def do_import(reviews, truth_p=None, folder=None):
    """The newest answer of each card into data/truth.json loopTracks, those already recorded as they are."""
    from geo import Frame
    frame = Frame()
    truth_p = Path(truth_p or ROOT / "data" / "truth.json")
    cp = Path(folder or ROOT / "reports" / "review") / SET
    found = {c["id"]: c for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]} if cp.exists() else {}
    reviews = Path(reviews) if Path(reviews).is_absolute() else ROOT / reviews
    truth = json.loads(truth_p.read_text(encoding="utf-8"))
    on = edge_lines(json.load(open(ROOT / "data" / "city.graph.json", encoding="utf-8")))[1]
    n = 0
    for i, r in sorted(newest(str(reviews), found).items(), key=lambda kv: kv[1].get("t", 0)):
        if found[i].get("recorded", {}).get("v") == r["v"] and not r.get("note"):
            continue   # (the answer the facts already give)
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        apply(truth, found[i], r["v"], r.get("note"), day, frame, on)
        n += 1
    import stairs_review
    stairs_review.write_truth(truth_p, truth["loopTracks"], "loopTracks")
    print(f"{truth_p.name} loopTracks: {n} answers imported")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--reviews", default="reports/reviews")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.imp:
        do_import(a.reviews)
    else:
        write_set()


if __name__ == "__main__":
    main()
