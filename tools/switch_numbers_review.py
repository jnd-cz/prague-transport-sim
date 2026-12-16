# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which fork a row of the site's switch register is, for the maintainer's review (#1252), answered into data/truth.json
`switchNumbers`.

    python -P -E tools/switch_numbers_review.py [--placement P] [--register R] [--hints H]   # reports/review/switch-numbers.json
    python -P -E tools/switch_numbers_review.py --import   # the answers (reports/reviews/*.json) into data/truth.json

**Why:** a facing switch's number goes on a plate under its lamp (tools/city_placement.py number_switches): a `switchNumbers`
fact, else OSM's `ref` at its fork. The register of radio-controlled switches on prazsketramvaje.cz
(raw/reference/web/prazsketramvaje/2006041262.html: number, place and way in, "647P Palackého náměstí od Výtoně") was
matched to the forks by the stops and streets their ways pass (2026-12-14); the rows that did not match clearly are
cards here (the maintainer: "Not sure if it should be made into review cards" ... "yes please").

**A card** a live register row no plate accounts for (`number`, `speed.number`, and the fact's `rows` where a
plate serves two switches on one graph fork or the maintainer identified a replacement number), keyed
by the number (`switchnumber:550`): the open (unnumbered) facing switches within NEAR m of the stops and streets named
as its place, the nearest MAX_CANDS, each a letter, drawn with its way in (WAY_BACK m) and its ways out (WAY_ON m) in
its colour, the stops and streets its way in passes named. `--hints`: a JSON list of {n, reason} shown as a first
reading. **The answers:** a letter, "not on our track", "unsure". A letter goes into `switchNumbers` (the fork's
place and the heading of its way in, the number), which number_switches reads.
"""
import argparse
import glob
import html
import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)

ROOT = Path(__file__).resolve().parent.parent
KIND, ISSUE, LINE, SET = "switch number", 1252, "city", "switch-numbers.json"
REGISTER = ROOT / "raw" / "reference" / "web" / "prazsketramvaje" / "2006041262.html"
NEAR = 200.0                    # m from a stop or street named as the place a candidate fork lies
MAX_CANDS = 4
WAY_BACK, WAY_ON = 40.0, 30.0   # m of its way in and of each way out drawn
COLORS = ["#e8452c", "#2c7be8", "#30d158", "#f2a900"]
LETTERS = "ABCD"
OFF = "not on our track"
UNSURE = "unsure"
STOPWORDS = {"od", "do", "v", "z", "a", "ulice", "x", "u", "na", "ze", "k", "obratiste", "obratisti", "vozovny", "vozovna"}


def register(path=REGISTER):
    """The register's rows: [{n, place, cancelled, new}] (cancelled: marked red; new: green)."""
    s = Path(path).read_bytes().decode("utf-8", "replace")
    txt = lambda x: html.unescape(re.sub("<[^>]+>", "", x)).strip()  # noqa: E731
    out = []
    for r in re.findall(r"<tr>(.*?)</tr>", s, re.S):
        tds = re.findall(r"<td([^>]*)>(.*?)</td>", r, re.S)
        if len(tds) < 3:
            continue
        num = txt(tds[0][1])
        if not re.fullmatch(r"[A-Z]?\s?\d{1,3}[A-Z]?\d?", num):
            continue
        bg = re.search(r'bgcolor="([^"]+)"', tds[0][0])
        bg = bg.group(1).lower() if bg else None
        out.append({"n": num.replace(" ", ""), "place": txt(tds[1][1]), "cancelled": bg == "#ff0000", "new": bg == "#00ff00"})
    return out


def fold(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")


def words(t):
    return [w for w in re.findall(r"[a-z0-9]+", fold(t)) if w not in STOPWORDS]


def wmatch(x, y):
    """Two words alike up to a Czech case ending."""
    if x.isdigit() or y.isdigit():
        return x == y
    if abs(len(x) - len(y)) > 3:
        return False
    k = max(4, min(len(x), len(y)) - 2) if min(len(x), len(y)) >= 4 else min(len(x), len(y))
    return x[:k] == y[:k]


def phrase(ws, name):
    nw = words(name)
    return bool(ws) and all(any(wmatch(r, w) for w in nw) for r in ws)


def place_words(place):
    """The words of a row's place, without its way in ("od Výtoně"), its order ("1"), its bracket ("(dolní)")."""
    p = re.sub(r"\([^)]*\)", " ", place)
    p = re.sub(r"\s+\d+$", "", p).strip()
    m = re.match(r"(.*?)\s+(od|do|z|v)\s+(.*)$", p)
    return words(m.group(1) if m else p)


def runs(net, passes, k, reach):
    """The track from end k on for `reach` m, straight on (most in line) at further forks: its points."""
    def pt(j, d):
        e, L = j >> 1, net.length[j >> 1]
        return net.at(e, min(L, d)) if j & 1 == 0 else net.at(e, max(0.0, L - d))
    pts, d = [pt(k, 0.0)], 0.0
    for _ in range(20):
        e, L = k >> 1, net.length[k >> 1]
        pts += (net.cut(e, 0, L) if k & 1 == 0 else net.cut(e, L, 0))[1:]
        d += L
        nxt = [j for j in passes.get(k ^ 1, []) if j != (k ^ 1)]
        if d >= reach or not nxt:
            break
        if len(nxt) > 1:
            ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]

            def dev(j, ux=ux, uy=uy, x=pts[-1]):
                c = pt(j, min(5.0, net.length[j >> 1]))
                vx, vy = c[0] - x[0], c[1] - x[1]
                return abs(math.atan2(ux * vy - uy * vx, ux * vx + uy * vy))
            nxt = [min(nxt, key=dev)]
        k = nxt[0]
    import shapely
    ln = shapely.LineString(pts)
    return [tuple(map(float, ln.interpolate(min(ln.length, s)).coords[0])) for s in [i * 2.0 for i in range(int(min(reach, ln.length) / 2) + 1)]]


def cards(rows, switches, net, g, frame, stops, streets, hints=None, facts=()):
    """The cards: each row whose place has open forks near it (and the rows with none, for the log)."""
    import numpy as np
    import shapely
    import city_placement as cp
    passes = cp.passes_of(g)
    have = {s.get("number") for s in switches if s.get("number")}
    have.update(s["speed"]["number"] for s in switches if s.get("speed"))
    for fact in facts:
        if fact["number"] in have:
            have.update(fact.get("rows", []))
    open_sw = [s for s in switches if not s.get("number") and not s.get("speed")]
    xy = np.array([net.at(*s["at"]) for s in open_sw], float).reshape(-1, 2)
    lines = [(nm, shapely.LineString(p)) for nm, p in streets if len(p) > 1]
    tree = shapely.STRtree([ln for _, ln in lines])
    hints = {h["n"]: h.get("reason") for h in (hints or [])}
    out, none = [], []
    for row in rows:
        if row["cancelled"] or row["n"] in have:
            continue
        pw = place_words(row["place"])
        anchors = [st["q"] for st in stops if phrase(pw, st["name"])]
        anchors += [c for nm, ln in lines if phrase(pw, nm) for c in shapely.get_coordinates(ln)[::3].tolist()]
        anchors = np.array(anchors, float).reshape(-1, 2)
        if not len(anchors) or not len(xy):
            none.append(row)
            continue
        d = np.min(np.hypot(xy[:, None, 0] - anchors[None, :, 0], xy[:, None, 1] - anchors[None, :, 1]), axis=1)
        pick = [int(i) for i in np.argsort(d) if d[i] <= NEAR]
        # (one fork drawn once: records of one fork reached by two ways in lie on the same spot)
        seen, cands = set(), []
        for i in pick:
            r = open_sw[i]
            spot = tuple(np.round(xy[i], 0))
            key = (spot, r["trunk"])
            if key in seen:
                continue
            seen.add(key)
            cands.append(r)
            if len(cands) == MAX_CANDS:
                break
        if not cands:
            none.append(row)
            continue
        marks, draw, keys = [], [], []
        for j, r in enumerate(cands):
            c, L = COLORS[j], LETTERS[j]
            x, y = net.at(*r["at"])
            back = runs(net, passes, r["trunk"], WAY_BACK)
            hx, hy = back[0][0] - back[min(2, len(back) - 1)][0], back[0][1] - back[min(2, len(back) - 1)][1]
            hl = math.hypot(hx, hy) or 1e-9
            names = []
            bl = shapely.LineString(runs(net, passes, r["trunk"], 300.0))
            for k in tree.query(bl, predicate="dwithin", distance=12):
                nm, sl = lines[k]
                if sl.buffer(12).intersection(bl).length >= 15:
                    names.append((bl.project(shapely.Point(shapely.get_coordinates(sl.buffer(12).intersection(bl))[0])), nm))
            names += [(bl.project(shapely.Point(st["q"])), st["name"]) for st in stops if bl.distance(shapely.Point(st["q"])) < 35]
            seen_n, way_in = set(), []
            for _, nm in sorted(names):
                if nm not in seen_n:
                    seen_n.add(nm)
                    way_in.append(nm)
            marks.append({"x": round(x, 2), "y": round(y, 2), "color": c, "label": f"{L}: {r['id']}"})
            draw.append({"pts": [[round(px, 2), round(py, 2)] for px, py in back[::-1]], "color": c,
                         "label": f"{L} way in: {', '.join(way_in[:4]) or '-'}"})
            for leg in passes.get(r["trunk"], ()):
                draw.append({"pts": [[round(px, 2), round(py, 2)] for px, py in runs(net, passes, leg, WAY_ON)], "color": c,
                             "label": f"{L} a way out"})
            la, lo = frame.ll(x, y)
            keys.append({"key": L, "switch": r["id"], "at": [round(float(la), 6), round(float(lo), 6)],
                         "heading": round(math.degrees(math.atan2(hy / hl, hx / hl)), 1), "in": way_in[:4]})
        cx = sum(m["x"] for m in marks) / len(marks)
        cy = sum(m["y"] for m in marks) / len(marks)
        info = (f"The register's switch {row['n']}: \"{row['place']}\" (\"od\": trams coming from; \"do\": leading into; "
                f"\"v obratišti\": in the loop; L/P the left- and right-turning switch of a pair). Which fork is it? "
                + " ".join(f"{k['key']}: in from {', '.join(k['in']) or '-'}." for k in keys))
        if hints.get(row["n"]):
            info += f" First reading (Claude, 2026-12-14): {hints[row['n']]}"
        out.append({"id": f"switchnumber:{row['n']}", "kind": KIND, "title": f"{row['n']} {row['place']}",
                    "x": round(cx, 2), "y": round(cy, 2), "status": "review", "marks": marks, "lines": draw,
                    "options": [f"{k['key']}: the {['red', 'blue', 'green', 'yellow'][i]} fork" for i, k in enumerate(keys)] + [OFF, UNSURE],
                    "info": info, "number": row["n"], "cands": keys})
    return out, none


def write_set(placement=None, reg_path=REGISTER, hints=None, root=ROOT):
    import city_placement as cp
    from geo import Frame
    g = json.load(open(root / "data" / "city.graph.json", encoding="utf-8"))
    p = json.load(open(placement or root / "data" / "city.placement.json", encoding="utf-8"))
    if p.get("graph") != g["build"]:
        sys.exit("the placement is of another graph: tools/city_placement.py first")
    names = json.load(open(root / "data" / "city.names.json", encoding="utf-8"))
    stops = json.load(open(root / "data" / "city.stops.json", encoding="utf-8"))["stops"]
    hints = json.load(open(hints, encoding="utf-8")) if hints else None
    facts = json.loads((root / "data" / "truth.json").read_text(encoding="utf-8"))["switchNumbers"]["places"]
    found, none = cards(register(reg_path), p["switches"], cp.Net(g), g, Frame(), stops,
                        [(s["n"], s["p"]) for s in names["streets"]], hints, facts)
    from atomic import replacing
    with replacing(root / "reports" / "review" / SET, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "graph": g["build"], "answer_key": "id",
                   "title": "Switch numbers: which fork is the register's switch", "findings": found}, fh, ensure_ascii=False, indent=1)
    print(f"{len(found)} cards; {len(none)} rows with no open fork near their place: "
          + ", ".join(f"{r['n']} {r['place']}" for r in none))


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
            if c and r.get("kind") == KIND and isinstance(r.get("v"), str):
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    # A later "unsure" or "not on our track" withdraws the earlier pick, even on another page.
    return {i: r for i, r in out.items() if r["v"] in found[i]["options"] and r["v"] not in (OFF, UNSURE)}


def apply(section, card, answer, note, day):
    """`switchNumbers` with a card's answer: the number's fact made or replaced."""
    k = next(c for c in card["cands"] if c["key"] == answer[:1])
    places = section.setdefault("places", [])
    for f in places:
        if f["number"] != card["number"] and f["at"] == k["at"] and f["heading"] == k["heading"]:
            raise ValueError(f"{card['number']} and {f['number']} name the same fork {k['switch']}: check both notes")
    places[:] = [f for f in places if f["number"] != card["number"]]
    places.append({"at": k["at"], "heading": k["heading"], "number": card["number"],
                   "source": f"user, review of switch numbers (reports/review/{SET}), {day}: \"{card['title']}\" is {k['switch']}"
                             + (f": {note}" if note else "")})
    return section


READER = "tools/city_placement.py number_switches: a switch's record `number` (src/cityLamps.js: the plate under its lamp)"


def do_import(reviews, truth_p=None, folder=None):
    truth_p = Path(truth_p or ROOT / "data" / "truth.json")
    cp_ = Path(folder or ROOT / "reports" / "review") / SET
    found = {c["id"]: c for c in json.loads(cp_.read_text(encoding="utf-8"))["findings"]} if cp_.exists() else {}
    reviews = Path(reviews) if Path(reviews).is_absolute() else ROOT / reviews
    truth = json.loads(truth_p.read_text(encoding="utf-8"))
    section = truth.get("switchNumbers") or {"note": "", "places": []}
    n = 0
    for i, r in sorted(newest(str(reviews), found).items(), key=lambda kv: kv[1].get("t", 0)):
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        apply(section, found[i], r["v"], r.get("note"), day)
        n += 1
    if not n:
        print(f"{truth_p.name} switchNumbers: no answers to import")
        return
    import stairs_review
    if "switchNumbers" not in truth["readers"]:
        truth["readers"]["switchNumbers"] = READER
        stairs_review.write_truth(truth_p, truth["readers"], "readers")
    stairs_review.write_truth(truth_p, section, "switchNumbers")
    print(f"{truth_p.name} switchNumbers: {n} answers imported")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--reviews", default="reports/reviews")
    ap.add_argument("--placement", help="a placement with the build's `number`s (default data/city.placement.json)")
    ap.add_argument("--register", default=str(REGISTER))
    ap.add_argument("--hints", help="JSON [{n, reason}]: a first reading shown on each card")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.imp:
        do_import(a.reviews)
    else:
        write_set(a.placement, a.register, a.hints)


if __name__ == "__main__":
    main()
