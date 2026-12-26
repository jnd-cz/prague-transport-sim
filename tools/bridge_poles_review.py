# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overhead line's supports on the bridges, for the maintainer's review (#1174): a card a window along each bridge's
track, the supports the build stands there marked, the answers into data/truth.json `tractionPoles`.

    python -P -E tools/bridge_poles_review.py            # reports/review/bridge-poles.json
    python -P -E tools/bridge_poles_review.py --import   # the answers (reports/reviews/city.json, line*.json) into data/truth.json

**Why** (the maintainer, 2026-12-10): on the river bridges the poles are to stand at the edges, the parapets or the
places a source has for them. The pole review (tools/pole_review.py, `pole-gaps.json`) counted a bridge's lamp posts as
supports known and made no card on a bridge, while the build stood its rule's poles 8.4 m from one track there: on the
eight river bridges with trams 160 of 196 poles were the rule's. The build now stands them at the deck's edge and lets a
bridge's lamp posts carry the wire where no pole of a source stands near (tools/catenary.py deck_edge, bridge_lamps);
this set asks where they really stand.

**A card** a window of 2 HALF m along a bridge's track (data/city.structures.json `bridges`, the bridges of BRIDGE_MIN m
and more), keyed by its centre in S-JTSK to the metre, as the pole review's: the review's orthophoto is a 150 m square
round its target. Its marks are the supports the build stands there (data/city.features.json: DPP's poles from the map
service, the lamp posts that carry the wire, the rule's poles, the poles placed before), the archive's other lamp posts
and, with IPR's surface model in raw/, its pole-like spikes no source explains (pink, a hint only); its lines the
bridge's track and, thin, the deck's outline (the survey's areas of level 1 and more; the review's layer "Card lines"
hides them). The cards open on the city's tiles (`?line=city&review=...`), their answers in the city's store.

**The answers:** right as marked (the rule's poles and the lamp posts that carry the wire in the card's square become
placed poles; DPP's and the ones placed before are sources already), or the poles clicked on the map (the pole review's
answer of many points; a purple pole placed before can be taken away). Both go into `tractionPoles` `poles` with the
card's id, which tools/catenary.py survey_points reads: a bridge's lamp posts with a placed pole within 20 m are lamps
again (bridge_lamps), and the rule stands its own only where no surveyed one stands.
"""
import argparse
import glob
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import pole_review as PR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUE, LINE, KIND = 1174, "city", "bridge poles"   # (on the city's tiles: ?line=city&review=…, the maintainer, 2026-12-10)
SET = os.path.join("reports", "review", "bridge-poles.json")
HALF = PR.HALF          # m: half a window's side
CELL_MIN = 10.0         # m of a bridge's track in a window for a card
BRIDGE_MIN = 40.0       # m: a bridge this long and longer gets cards (the river bridges and the viaducts; a street's
                        # bridge over a stream is two spans of the rule at most)
MARKS = 80.0            # m round a window's centre: the supports shown on its card
NAME_NEAR = 8.0         # m from a named bridge's road or track: its name
STREET_NEAR = 30.0      # m from a street's bridge: "a bridge by" the street (a tram's bridge beside a road's)
BRIDGE_WORD = re.compile(r"\b(most|viadukt|estakáda|lávka)\b", re.I)
RIGHT = "right as marked: the marked poles carry the wire"
CONFIRMS = ("rule:placement", "dtmpoints:lamp")   # the supports a "right as marked" turns into placed poles
POLES = "the poles: click each on the map, then this button again to save"
UNSURE = "unsure"
SOURCES = {   # a support's source in data/city.features.json: its mark's colour and label
    "dtm-ti-wms": ("#3e9dff", "DPP's pole (the map service)"),
    "dtmpoints:lamp": ("#ffd60a", "a lamp post that carries the wire"),
    "rule:placement": ("#bbbbbb", "the rule's pole"),
    "truth": ("#c070ff", "a pole placed before"),
    "dtmpoints": ("#ffffff", "the archive's wall bracket"),
}
LAMP = ("#806a00", "a lamp post (carrying nothing now)")


def bridge_pieces(lines, spans, shortest=BRIDGE_MIN, edges=False):
    """The bridges' track as shapely lines: each edge's bridge runs of `shortest` m and more; with `edges`, (edge, m
    along it where the piece starts, the line) each."""
    from shapely.ops import substring
    out = []
    for e, rs in enumerate(spans or ()):
        for u, v, *_ in rs or ():
            if v - u >= shortest and lines[e] is not None:
                q = substring(lines[e], u, v)
                out.append((e, u, q) if edges else q)
    return out


def rail_heights(cards, pieces, heights):
    """Each card's `z`: the rail's height (data/city.heights.json) at the bridge's track point nearest its middle, so
    that review mode lays the card's pins and its flat photo at the bridge's height, not at the ground under it (the
    river under Palackého most, 11 m down, #1174). `pieces`: bridge_pieces(..., edges=True)."""
    import shapely
    for c in cards:
        p = shapely.Point(c["x"], c["y"])
        e, u, q = min(pieces, key=lambda t: t[2].distance(p))
        z = heights["z"][e]
        if not z:
            continue
        k = min(len(z) - 1, round((u + q.project(p)) / heights["step"]))
        if z[k] is not None:
            c["z"] = round(z[k] / 1000, 2)


def bridge_names(frame):
    """names(x, y): the name of the bridge at a point, from OSM's local extract: a named bridge's outline
    (man_made=bridge) holding it, else a bridge's road or track within NAME_NEAR m: its `bridge:name` or a name that
    is a bridge's (most Legií's road is named so), else "a bridge by" the street's `name` within STREET_NEAR m
    (Chodovská's, K Barrandovu's); None where none is."""
    import osm_local
    import shapely
    shapes, names = [], []
    for w in osm_local.ways(lambda t: (t.get("man_made") == "bridge" and t.get("name"))
                            or (t.get("bridge") and (t.get("highway") or t.get("railway")) and (t.get("bridge:name") or t.get("name")))):
        pts = [frame.xy(g["lat"], g["lon"]) for g in w["geometry"]]
        pts = [(float(x), float(y)) for x, y in pts]
        t = w["tags"]
        if t.get("man_made") == "bridge" and len(pts) >= 4:
            shapes.append(shapely.Polygon(pts).buffer(0))
            names.append((0, t["name"]))
        elif len(pts) >= 2:
            own = t.get("bridge:name") or (t["name"] if BRIDGE_WORD.search(t.get("name") or "") else None)
            shapes.append(shapely.LineString(pts).buffer(NAME_NEAR if own else STREET_NEAR))
            names.append((1, own) if own else (2, f"a bridge by {t['name']}"))
    tree = shapely.STRtree(shapes)

    def name(x, y):
        got = sorted(names[k] for k in tree.query(shapely.Point(x, y), predicate="intersects").tolist())
        return got[0][1] if got else None
    return name


def supports(root=ROOT):
    """The supports the build stands (data/city.features.json's catenary_pole and wall_rosette): [(x, y, source, id,
    label)]; and the archive's lamp posts the build does not use as supports: (n, 2)."""
    with open(os.path.join(root, "data", "city.features.json"), encoding="utf-8") as f:
        feat = json.load(f)
    sup, lamps = [], []
    for g in feat["groups"]:
        if g["kind"] in ("catenary_pole", "wall_rosette"):
            src = "dtmpoints" if g["kind"] == "wall_rosette" and g["source"] == "dtmpoints" else g["source"]
            for i in range(len(g["id"])):
                sup.append((g["xy"][2 * i], g["xy"][2 * i + 1], src, g["id"][i], (g.get("label") or [None] * len(g["id"]))[i]))
        elif g["kind"] in ("light_on_pole", "decorative_light_on_pole"):
            lamps += [(g["xy"][2 * i], g["xy"][2 * i + 1]) for i in range(len(g["id"]))]
    used = np.array([(x, y) for x, y, s, *_ in sup if s == "dtmpoints:lamp"], float).reshape(-1, 2)
    L = np.array(lamps, float).reshape(-1, 2)
    if len(used) and len(L):   # (a lamp the build uses is marked as a support: not again as a lamp)
        d = np.min(np.hypot(L[:, None, 0] - used[None, :, 0], L[:, None, 1] - used[None, :, 1]), axis=1)
        L = L[d > 1.0]
    return sup, L


def cards(pieces, sup, lamps, decks, frame, names=None, half=HALF, marks=MARKS, bridges=None):
    """A card a window along the bridges' track (`pieces`), in their order; `bridges`(x, y) names the bridge at a point
    (bridge_names), `names`(x, y) the nearest stop."""
    import shapely
    out = []
    for x, y in PR.tiles(pieces, half):
        box = shapely.box(x - half, y - half, x + half, y + half)
        m = sum(p.intersection(box).length for p in pieces)
        if m < CELL_MIN:
            continue
        e, n = (float(v) for v in frame.to_jtsk(x, y))
        mk = []
        for sx, sy, src, sid, label in sup:
            if abs(sx - x) <= marks and abs(sy - y) <= marks:
                col, lab = SOURCES.get(src, ("#ff4040", src))
                mk.append({"x": round(sx, 2), "y": round(sy, 2), "color": col, "label": lab + (f" {label}" if label else ""),
                           "src": src, "sid": sid})
        for lx, ly in lamps[(np.abs(lamps[:, 0] - x) <= marks) & (np.abs(lamps[:, 1] - y) <= marks)] if len(lamps) else []:
            mk.append({"x": round(float(lx), 2), "y": round(float(ly), 2), "color": LAMP[0], "label": LAMP[1]})
        lines = []
        for p in pieces:
            g = p.intersection(box)
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "LineString" and q.length > 0:
                    lines.append({"pts": [[round(a, 2), round(b, 2)] for a, b in q.coords], "color": "#ff9e31", "w": 0.4,
                                  "label": "the bridge's track"})
        if decks is not None:
            for k in decks.tree.query(box, predicate="intersects").tolist():
                g = decks.polys[k].intersection(box.buffer(10))
                for q in getattr(g, "geoms", [g]):
                    if q.geom_type == "Polygon" and q.area > 20:
                        lines.append({"pts": [[round(a, 2), round(b, 2)] for a, b in q.exterior.coords], "color": "#3e9dff",
                                      "w": 0.15, "label": "the deck's outline (the survey)"})
        here = [q for q in mk if q.get("src") and abs(q["x"] - x) <= half and abs(q["y"] - y) <= half]
        by = {}
        for q in here:
            by[q["src"]] = by.get(q["src"], 0) + 1
        where = f" near {names(x, y)}" if names else ""
        bn = None
        if bridges:   # (the bridge's name at the middle of its track's longest piece in the square)
            best = max((q for p in pieces for q in getattr(p.intersection(box), "geoms", [p.intersection(box)])
                        if q.geom_type == "LineString"), key=lambda q: q.length, default=None)
            if best is not None:
                c = best.interpolate(0.5, normalized=True)
                bn = bridges(c.x, c.y)
        what = bn or "a bridge"
        out.append({"kind": KIND, "id": f"bridge@{e:.0f},{n:.0f}", "title": f"{what}: {m:.0f} m of track{where}",
                    "x": round(x, 2), "y": round(y, 2), "mag": round(m / 100, 2), "status": "review", "pick": True,
                    "marks": mk, "lines": lines, "options": [RIGHT, POLES, UNSURE], "place_options": {POLES: "many"},
                    "place_option": POLES, "supports": [[q["x"], q["y"], q["src"]] for q in here],
                    "info": (f"Where do the overhead line's poles stand on {bn or 'this bridge'}{where}? In this {2 * half:.0f} m square "
                             f"(the neighbouring squares have cards of their own) the build stands "
                             + ", ".join(f"{c} {SOURCES.get(s, ('', s))[1]}{'s' if c > 1 else ''}" for s, c in sorted(by.items()))
                             + ": blue DPP's poles (the map service), yellow the lamp posts that carry the wire, grey the "
                             "rule's poles (at the deck's edge), purple the poles placed before; dark yellow the other lamp "
                             "posts, pink the surface model's spikes no source explains. If they stand right, answer so; "
                             "else click each pole on the map (a lamp post that carries the wire too) and press the "
                             "answer's button again. A page that keeps one point only keeps the first: such an answer is held.")})
    return out


def write_set(root=ROOT):
    import catenary
    from atomic import replacing
    lines, sources, F, _ = PR.load(root)
    with open(os.path.join(root, "data", "city.structures.json"), encoding="utf-8") as f:
        st = json.load(f)
    with_edges = bridge_pieces(lines, st["bridges"], edges=True)
    pieces = [q for *_, q in with_edges]
    sup, lamps = supports(root)
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        decks = catenary.Decks.of(json.load(f)["areas"])
    found = cards(pieces, sup, lamps, decks, F, PR.platform_names(root), bridges=bridge_names(F))
    with open(os.path.join(root, "data", "city.heights.json"), encoding="utf-8") as f:
        rail_heights(found, with_edges, json.load(f))
    # (the squares where the build guesses most first: the rule's poles and the lamp posts it lets carry the wire)
    found.sort(key=lambda c: -sum(1 for *_, s in c["supports"] if s in CONFIRMS))
    if os.path.exists(os.path.join(root, "raw", "ipr-dsm", "DSM", "DSM_1m_voda.tif")):
        with open(os.path.join(root, "raw", "dtmpoints", "city.json"), encoding="utf-8") as f:
            standing = PR.archive_points(json.load(f), F, PR.STANDING)
        here = {**sources, "built": np.array([(x, y) for x, y, *_ in sup], float).reshape(-1, 2)}
        hints = PR.dsm_hints(found, here, standing)
        for c in found:
            for x, y, h in hints.get(c["id"], []):
                c["marks"].append({"x": x, "y": y, "label": f"{PR.LABELS['dsm']}, {h:.0f} m", "color": PR.COLORS["dsm"]})
        print(f"{sum(len(v) for v in hints.values())} spikes of the surface model on {len(hints)} cards")
    path = os.path.join(root, SET)
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "title": "The overhead line's poles on the bridges",
                   "rule": "Where do the poles stand on this bridge?", "findings": found}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    n = {}
    for c in found:
        for *_, s in c["supports"]:
            n[s] = n.get(s, 0) + 1
    print(f"{len(pieces)} bridges' runs of {BRIDGE_MIN:.0f} m and more, {sum(p.length for p in pieces) / 1000:.1f} km of track; "
          f"{len(found)} cards -> {SET}; supports in their squares: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items())))
    return found


def facts_of(card, r, source):
    """{"poles": [...]} of an answer, or why it is held (a string)."""
    if r["v"] == RIGHT:
        return {"poles": [{"id": card["id"], "x": x, "y": y, "how": f"confirmed as marked ({s})", "source": source}
                          for x, y, s in card["supports"] if s in CONFIRMS], "rm": []}
    if r["v"] == POLES:
        return PR.facts_of({**card}, {**r, "v": PR.POLES}, source)
    return "unsure" if r["v"] == UNSURE else f"an answer this set does not offer: {r['v']}"


def do_import(root=ROOT, reviews=None, known_src=None):
    """Each card's newest answer into data/truth.json `tractionPoles` `poles`, the card's earlier facts replaced; a pole
    placed twice (two cards' squares overlap on the page's photo) kept once, and one on a support known (`known_src`, as
    tools/pole_review.py's import has it) marked `on` (tools/pole_review.py dedupe)."""
    from city_stops_review import write_section
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    with open(truth_p, encoding="utf-8") as f:
        sec = json.load(f).get("tractionPoles") or {"note": PR.NOTE, "poles": [], "walls": []}
    with open(os.path.join(root, SET), encoding="utf-8") as f:
        found = {c["id"]: c for c in json.load(f)["findings"]}
    answers = {}
    # (the city's store, where the cards open since 2026-12-10, and the lines' stores, where the first answers went)
    for path in sorted(glob.glob(os.path.join(folder, "line*.json"))) + glob.glob(os.path.join(folder, "city.json")):
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == KIND and r.get("id") in found and r.get("v"):
                if r["id"] not in answers or r.get("t", 0) > answers[r["id"]].get("t", 0):
                    answers[r["id"]] = r
    n = 0
    for i, r in sorted(answers.items()):
        got = facts_of(found[i], r, f"maintainer, bridge pole review ({SET}), {r.get('d') or r.get('t') or 'undated'} (#{ISSUE})")
        if isinstance(got, str):
            print(f"  held: {i}: {got}")
            continue
        sec["poles"] = [q for q in sec.get("poles", []) if q["id"] != i] + PR.corrected(got["poles"], sec.get("poles", []), sec.get("none", ()))
        gone = [q for q in sec["poles"] if any(np.hypot(q["x"] - x, q["y"] - y) <= PR.TAKEN for x, y in got.get("rm", []))]
        sec["poles"] = [q for q in sec["poles"] if q not in gone]
        n += 1
        print(f"  {i}: {r['v']} ({len(got['poles'])} poles)" + (f", {len(gone)} taken away" if gone else ""))
    sec["poles"], dropped = PR.dedupe(sorted(sec["poles"], key=lambda q: (q["id"], q["x"], q["y"])), known_src)
    for q, why in dropped:
        print(f"  left out: {q['id']} ({q['x']}, {q['y']}): {why}")
    write_section(truth_p, "tractionPoles", {**sec, "note": sec.get("note", PR.NOTE), "walls": sec.get("walls", [])})
    print(f"data/truth.json tractionPoles: {n} answers imported, {len(sec['poles'])} poles")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        _, sources, _, _ = PR.load()
        do_import(reviews=a.reviews, known_src={k: v for k, v in sources.items() if k != "placed"})
    else:
        write_set()
    return 0


if __name__ == "__main__":
    sys.exit(main())
