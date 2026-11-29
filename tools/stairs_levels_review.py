# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stairs whose survey outline lies at one level where IPR's lidar has a flight: measured per line, and some of each
width for the user's review (#653).

    python -P -E tools/stairs_levels_review.py [--lines 9,17,22,23,37]     # the table, and the review sets
    python -P -E tools/stairs_levels_review.py --table [--list N]           # the table alone (and N areas a group)
    python -P -E tools/stairs_levels_review.py --import [--reviews reports/reviews]

A stairs outline can carry the level of what it meets rather than the stairs' own: by the ramp down to the underpass at
line 17 (-407, -9170), stairs area 7675's outline lies at 280.5-280.7 m at 58 of its 60 points (the sidewalk and the
side walls' tops beside it), and IPR's lidar inside it falls 3.8 m to the ramp's floor at 276.4 m. The ground draws the
flight flat at the top and ends it in a drop of 3 m. ground_mesh.StairsHeights moves an outline point off the lidar
only where it lies on another feature's line (a building's, a wall's), and keeps a point on the stairs' own boundary:
the 1 m raster does not see a narrow flight (maintainer, 2026-11-23). These are stairs on their own boundary.

- **The table** (per line): the level-0 stairs areas read (an inside INSET m in from the outline, every GRID m); those
  drawn off the lidar (a SHARE or more of the inside over OFF m off it, the written ground: data/lineN.ground.*); of
  them the flights at one level (FLAT): the outline's points ONE or more of them within LEVEL of their median, the
  lidar inside a plane falling FALL m or more within RMS. Stairs under a level-1 survey area (a deck, a bridge) or an
  IPR LOD2 building (a roof: street_profile.lod2_plan) are left out, the lidar reads what is over them. By width
  (twice the outline's deepest inside point, every 0.25 m): narrower than NARROW, where the raster may not see the
  flight, and the rest.
- **The cards** (reports/review/stairs-levels-N.json): of each width group the PER_GROUP areas with the most area off,
  those on a line without a card of the group yet first, the lines merged (an area on two lines' files is one card in
  both sets); the places ASKED first. Each asks how the stairs run; the pins mark the lidar's top and foot of the flight
  and the survey's level. The answers are what a rule taking such a flight from the lidar is calibrated on (#653).
- **--import** takes the answers (python -P -E tools/deploy.py --pull, in the deploy checkout) into data/truth.json
  `stairsLevelsReview`, keyed by place: a point inside the area, lat/lon (survey area numbers change with a rebuild).
  An area holding an answered place gets no card again.
"""
import argparse
import collections
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402
from geo import Frame  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINES = "9,17,22,23,37"
INSET = 0.3     # m in from the outline: the inside read (a stairs' side wall and the raster's smear of it lie outside)
GRID = 0.5      # m between the points read inside
OFF = 1.0       # m: a point of the drawn ground this far off the lidar is off it
SHARE = 0.2     # of the inside off the lidar: the stairs are drawn off it
LEVEL = 0.5     # m: an outline point this near the outline's median lies at its level
ONE = 0.8       # of the outline's points at its level: the outline lies at one level
FALL = 1.5      # m: a lidar plane falling this much across the stairs is a flight (a storey's stairs rise 2.5-3.5 m)
RMS = 0.35      # m: the lidar inside lies this near its plane (a flight, not a landing beside a drop)
NARROW = 2.0    # m: a flight narrower than this the 1 m raster may not see (maintainer, 2026-11-23)
PER_GROUP = 6   # the cards of each width group
SAME = 0.5      # m: two lines' areas whose inside points lie this near are one place
NEAR = 3.0      # m: an area with an answered place inside it or this near gets no card
GROUPS = ["narrow", "wide"]
# Places the issue's thread asked about (x, y in the city frame, metres): line 17's stairs 7675 beside the ramp down to
# an underpass, 12 m from the sidewalk's card answered unsure at (-418.1, -9163.8) (data/truth.json sidewalkWallsReview,
# 2026-11-28)
ASKED = [(-406.9, -9169.9)]
ANSWERS = [  # (the answer on the card, its key in data/truth.json)
    ("down as IPR's lidar has them: from the orange pin's height to the blue pin's", "lidar"),
    ("at the survey's level, the white pin's: no flight down here (a landing, a terrace's edge)", "survey"),
    ("under a roof or a deck: the lidar reads something over them", "covered"),
    ("no stairs here", "not stairs"),
]
UNSURE = "unsure"
ANSWER = {**dict(ANSWERS), UNSURE: UNSURE}
KIND = "stairs level"   # (the cards' kind: review mode keys an answer by it and the card's place)
SURVEY, FOOT, TOP = "#ffffff", "#3e9dff", "#ffb000"


def stairs(D):
    """The level-0 stairs areas with a height at every outline point: [(index, area)]."""
    return [(i, a) for i, a in enumerate(D["areas"]) if a.get("c") == "stairs" and a.get("l", 0) == 0
            and len(a.get("r") or []) >= 3 and all(q[2] is not None for q in a["r"])]


def polygon(a):
    import shapely
    g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
    return g if g.is_valid else g.buffer(0)


def width(g):
    """Twice the depth of the outline's deepest inside point, every 0.25 m (0 where 0.25 m in is outside)."""
    w = 0.0
    while not g.buffer(-(w / 2 + 0.25) + 1e-6).is_empty and w < 20:
        w += 0.5
    return w


def inside(g):
    """The points read inside an area: INSET m in from its outline, every GRID m ((n, 2); none where it is too thin)."""
    import shapely
    inner = g.buffer(-INSET)
    if inner.is_empty:
        return np.zeros((0, 2))
    x0, y0, x1, y1 = inner.bounds
    X, Y = np.meshgrid(np.arange(x0, x1 + 1e-6, GRID), np.arange(y0, y1 + 1e-6, GRID))
    m = shapely.contains_xy(inner, X, Y)
    return np.column_stack([X[m], Y[m]])


def covered(D, roofs=None):
    """A test of points (n, 2) -> whether each lies under a level-1 survey area or an IPR LOD2 building (roofs: an
    STRtree of their triangles in plan, street_profile.lod2_plan)."""
    import shapely
    up = [polygon(a) for a in D["areas"] if a.get("l", 0) >= 1 and len(a.get("r") or []) >= 3]
    tree = shapely.STRtree(up) if up else None

    def test(P):
        out = np.zeros(len(P), bool)
        pts = shapely.points(P)
        for t in (tree, roofs):
            if t is not None and len(P):
                hit, _ = t.query(pts, predicate="within")
                out[hit] = True
        return out
    return test


def measure(D, lidar, ground, roofs=None):
    """A survey file's level-0 stairs against the lidar and the drawn ground (lidar, ground: (x, y) -> z, NaN off them):
    [{area, at, inside (a point inside), m2, wide, group, off, flat, survey (the outline's median), one, fall, rms,
    top, foot ((x, y, z) of the lidar plane's highest and lowest inside point), drawn, lidar}], covered stairs left out."""
    under = covered(D, roofs)
    found = []
    for i, a in stairs(D):
        g = polygon(a)
        P = inside(g)
        if len(P) < 4 or under(np.array([[g.representative_point().x, g.representative_point().y]]))[0]:
            continue
        found.append((i, a, g, P))
    if not found:
        return []
    allP = np.vstack([f[3] for f in found])
    k = np.repeat(np.arange(len(found)), [len(f[3]) for f in found])
    zl, zg = np.asarray(lidar(allP[:, 0], allP[:, 1]), float), np.asarray(ground(allP[:, 0], allP[:, 1]), float)
    rows = []
    for j, (i, a, g, P) in enumerate(found):
        s = k == j
        l, d = zl[s], zg[s] - zl[s]
        ok = np.isfinite(l)
        if ok.sum() < 4:
            continue
        x, y, l = P[ok, 0], P[ok, 1], l[ok]
        A = np.column_stack([x - x.mean(), y - y.mean(), np.ones(len(x))])
        fit = A @ np.linalg.lstsq(A, l, rcond=None)[0]
        rz = np.array([q[2] for q in a["r"]], float)
        one = float((np.abs(rz - np.median(rz)) <= LEVEL).mean())
        fall, rms = float(np.ptp(fit)), float(np.sqrt(np.mean((l - fit) ** 2)))
        dd = d[np.isfinite(d)]
        off = float((np.abs(dd) > OFF).mean()) if len(dd) else 0.0
        t, f = int(np.argmax(fit)), int(np.argmin(fit))
        w = width(g)
        p = g.representative_point()
        rows.append({"area": i, "at": (float(g.centroid.x), float(g.centroid.y)), "inside": (float(p.x), float(p.y)),
                     "m2": float(g.area), "wide": w, "group": "narrow" if w < NARROW else "wide", "off": off,
                     "flat": one >= ONE and fall >= FALL and rms <= RMS, "survey": float(np.median(rz)), "one": one,
                     "fall": fall, "rms": rms, "top": (float(x[t]), float(y[t]), float(fit[t])),
                     "foot": (float(x[f]), float(y[f]), float(fit[f])),
                     "drawn": float(np.median(zg[s][np.isfinite(zg[s])])) if np.isfinite(zg[s]).any() else float("nan"),
                     "lidar": float(np.median(l))})
    return rows


def flats(rows):
    """The flights at one level drawn off the lidar."""
    return [r for r in rows if r["flat"] and r["off"] >= SHARE]


def count(rows):
    bad = [r for r in rows if r["off"] >= SHARE]
    n = {"read": len(rows), "m2": sum(r["m2"] for r in rows), "off": len(bad), "off m2": sum(r["m2"] for r in bad)}
    for gname in GROUPS:
        f = [r for r in flats(rows) if r["group"] == gname]
        n[gname], n[f"{gname} m2"] = len(f), sum(r["m2"] for r in f)
    return n


def table(counts):
    out = ["| line | stairs areas read (m²) | drawn off the lidar (m²) | flights at one level, narrow (m²) | wide (m²) |",
           "|---|---|---|---|---|"]
    for ln, n in counts.items():
        out.append(f"| {ln} | {n['read']} ({n['m2']:,.0f}) | {n['off']} ({n['off m2']:,.0f}) | "
                   f"{n['narrow']} ({n['narrow m2']:,.0f}) | {n['wide']} ({n['wide m2']:,.0f}) |")
    return "\n".join(out)


def places(per_line):
    """The flights at one level of every line ({line: measure()}), an area on two lines' files once: [row + lines]."""
    out = []
    for ln in sorted(per_line, key=int):
        for r in flats(per_line[ln]):
            same = [o for o in out if np.hypot(o["inside"][0] - r["inside"][0], o["inside"][1] - r["inside"][1]) <= SAME
                    or np.hypot(o["at"][0] - r["at"][0], o["at"][1] - r["at"][1]) <= SAME]
            if same:
                same[0]["lines"].append(ln)
            else:
                out.append({**r, "line": ln, "lines": [ln]})
    return out


def answered(truth):
    """The answered places in the city frame: [(x, y)]."""
    got = truth.get("stairsLevelsReview", {}).get("answers", [])
    if not got:
        return np.zeros((0, 2))
    F = Frame()
    return np.array([[float(v) for v in F.xy(*a["place"])] for a in got], float).reshape(-1, 2)


def choose(S, done, asked=ASKED):
    """The places that get a card: those within NEAR of an asked place first, then of each width group the PER_GROUP
    with the most area off the lidar, those on a line without a card of the group yet first; none within NEAR of an
    answered place (done: (k, 2))."""
    def near(r, pts):
        return any(min(np.hypot(r[k][0] - x, r[k][1] - y) for k in ("inside", "at")) <= NEAR for x, y in pts)
    done = [tuple(p) for p in np.asarray(done, float).reshape(-1, 2)]
    free = [r for r in S if not near(r, done)]
    out = [r for r in free if near(r, asked)]
    for gname in GROUPS:
        ks = sorted((r for r in free if r["group"] == gname and all(r is not o for o in out)),
                    key=lambda r: -r["off"] * r["m2"])
        pick, seen = [], set()
        for first in (True, False):
            for r in ks:
                if len(pick) < PER_GROUP and all(r is not c for c in pick) and not (first and seen & set(r["lines"])):
                    pick.append(r)
                    seen |= set(r["lines"])
        out += pick
    return out


def end_of(r):
    """Which end of the lidar's flight the survey's level lies nearer: 'top' or 'foot' (by line 17's ramp, area 7675,
    the top: the sidewalk the stairs leave; by line 9 (2034, -628), area 3812, the foot)."""
    return "top" if abs(r["survey"] - r["top"][2]) <= abs(r["survey"] - r["foot"][2]) else "foot"


def card(r, F=None):
    F = F or Frame()
    x, y = r["inside"]
    lat, lon = (float(v) for v in F.ll(x, y))
    tx, ty, tz = r["top"]
    fx, fy, fz = r["foot"]
    shared = f" (on lines {', '.join(r['lines'])})" if len(r["lines"]) > 1 else ""
    end = end_of(r)
    info = (f"Stairs of {r['m2']:.0f} m², {r['wide']:.1f} m across{shared}. The survey has {r['one'] * 100:.0f} % of "
            f"their outline at one level, {r['survey']:.2f} m (the white pin), the lidar's {end}; IPR's lidar inside them "
            f"falls {r['fall']:.1f} m as one plane, from {tz:.2f} m (the orange pin) to {fz:.2f} m (the blue pin). The ground "
            f"draws them at the survey's level, {r['off'] * 100:.0f} % of them over {OFF:.0f} m off the lidar (area "
            f"{r['area']} of line {r['line']} in this build). How do these stairs run?")
    return {"kind": KIND, "id": f"stairs-level-{lat:.5f}-{lon:.5f}", "line": r["line"], "lines": r["lines"],
            "x": round(x, 1), "y": round(y, 1), "mag": round(r["fall"], 2), "status": "review",
            "place": [round(lat, 7), round(lon, 7)], "survey": round(r["survey"], 2), "top": round(tz, 2),
            "foot": round(fz, 2), "wide": r["wide"], "group": r["group"], "end": end,
            "marks": [{"x": round(x, 1), "y": round(y, 1), "label": f"survey {r['survey']:.2f} m", "color": SURVEY},
                      {"x": round(tx, 1), "y": round(ty, 1), "label": f"IPR's top {tz:.2f} m", "color": TOP},
                      {"x": round(fx, 1), "y": round(fy, 1), "label": f"IPR's foot {fz:.2f} m", "color": FOOT}],
            "options": [k for k, _ in ANSWERS] + [UNSURE], "info": info}


def listing(S, n):
    out = []
    for gname in GROUPS:
        ks = sorted((r for r in S if r["group"] == gname), key=lambda r: -r["off"] * r["m2"])
        out.append(f"{gname}: {len(ks)} areas, {sum(r['m2'] for r in ks):,.0f} m², by width "
                   f"{sorted(collections.Counter(r['wide'] for r in ks).items())}; the survey at the lidar's "
                   f"{dict(collections.Counter(end_of(r) for r in ks))}")
        for r in ks[:n]:
            out.append(f"    ({r['at'][0]:.1f}, {r['at'][1]:.1f}) lines {','.join(r['lines'])}: area {r['area']}, "
                       f"{r['m2']:.0f} m², {r['wide']:.1f} m across, {r['off'] * 100:.0f} % off; survey {r['survey']:.2f}, "
                       f"lidar {r['top'][2]:.2f} -> {r['foot'][2]:.2f} (rms {r['rms']:.2f}), drawn {r['drawn']:.2f}")
    return "\n".join(out)


def load(ln):
    """A line's stairs measured on its survey, IPR's lidar (covers.CoveredIpr, as the build reads it) and the written
    ground."""
    import ground_mesh as gm
    import ground_place as gp
    import street_profile as sp
    from geo import tile_index
    ctx = sp.context(ln)
    F, ipr, D = ctx["F"], ctx["ipr"], ctx["dtm"]

    def lidar(x, y):
        return np.asarray(ipr.sample(np.asarray(x) + F.E0, np.asarray(y) + F.N0), float)
    pts = np.array([q[:2] for _, a in stairs(D) for q in a["r"]], float).reshape(-1, 2)
    e, n = tile_index(pts[:, 0], pts[:, 1])
    mid = sorted(set(zip(np.asarray(e).astype(int).tolist(), np.asarray(n).astype(int).tolist())))
    w = gp.written(str(ln), mid, root=str(ROOT))

    def ground(x, y):
        return gm.mesh_at(w[0], w[1], np.asarray(x, float), np.asarray(y, float)) if w else np.full(len(x), np.nan)
    return measure(D, lidar, ground, sp.lod2_plan(ln))


def write_sets(lines, per_line):
    truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))
    S = places(per_line)
    chosen = choose(S, answered(truth))
    F = Frame()
    cards = [card(r, F) for r in chosen]
    print(f"\n{len(S)} flights at one level off the lidar; cards: {len(cards)}")
    for ln in lines:
        cs = [c for c in cards if ln in c["lines"]]
        path = ROOT / "reports" / "review" / f"stairs-levels-{ln}.json"
        if not cs:
            if path.exists():
                os.remove(path)
            print(f"line {ln}: no cards")
            continue
        body = {"schema": 1, "issue": 653, "line": ln, "title": "Stairs at one level in the survey: how they run", "findings": cs}
        with replacing(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(body, f, ensure_ascii=False, indent=1)
        print(f"line {ln}: {len(cs)} cards ({path.relative_to(ROOT).as_posix()})")


TRUTH_NOTE = ("The user's answers to the review of stairs at one level in the survey (reports/review/stairs-levels-N.json, "
              "tools/stairs_levels_review.py, #653): how stairs run whose survey outline lies at one level where IPR's "
              "lidar inside them falls as a flight. `place` is a point inside the stairs (lat, lon); `survey` the "
              "outline's level, `top` and `foot` the lidar plane's highest and lowest heights inside them the card showed "
              "(m), `wide` their width (m); `level` is lidar, survey, covered, not stairs, or unsure (which no rule reads).")
READER = ("tools/stairs_levels_review.py (an answered place gets no card); reference for a rule taking such a flight "
          "from the lidar (tools/ground_mesh.py StairsHeights, #653) until it reads it")


def do_import(lines, reviews, truth_p=None, folder=None):
    """The answers of review mode's files (reviews/lineN.json) to the cards of `folder` (reports/review) into the truth
    file's stairsLevelsReview, the newest answer of a card; an answer already there stays unless answered again."""
    import stairs_review
    truth_p = truth_p or ROOT / "data" / "truth.json"
    folder = folder or ROOT / "reports" / "review"
    cards, newest = {}, {}
    for ln in lines:
        cp = Path(folder) / f"stairs-levels-{ln}.json"
        if cp.exists():
            for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]:
                cards.setdefault(c["id"], c)
        ap = Path(reviews) / f"line{ln}.json"
        ap = ap if ap.is_absolute() else ROOT / ap
        if ap.exists():
            a = json.loads(ap.read_text(encoding="utf-8"))
            items = a.get("items", a) if isinstance(a, dict) else a
            for r in (items.values() if isinstance(items, dict) else items):
                if r.get("kind") == KIND and r.get("v") in ANSWER and r.get("id") in cards:
                    if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                        newest[r["id"]] = r
    truth = json.loads(truth_p.read_text(encoding="utf-8"))
    got = {a["id"]: a for a in truth.get("stairsLevelsReview", {}).get("answers", [])}
    for i, r in newest.items():
        c = cards[i]
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        got[i] = {"id": i, "lines": c["lines"], "place": c["place"], "survey": c["survey"], "top": c["top"],
                  "foot": c["foot"], "wide": c["wide"], "level": ANSWER[r["v"]], **({"note": r["note"]} if r.get("note") else {}),
                  "source": f"user, review of stairs at one level (reports/review/stairs-levels-{c['line']}.json), {day} (#653)"}
    if not got:
        print(f"{truth_p.name} stairsLevelsReview: no answers")
        return
    answers = sorted(got.values(), key=lambda a: a["id"])
    stairs_review.write_truth(truth_p, {"note": TRUTH_NOTE, "answers": answers}, "stairsLevelsReview")
    readers = json.loads(truth_p.read_text(encoding="utf-8")).get("readers")
    if isinstance(readers, dict) and "stairsLevelsReview" not in readers:
        stairs_review.write_truth(truth_p, {**readers, "stairsLevelsReview": READER}, "readers")
    print(f"{truth_p.name} stairsLevelsReview: {len(answers)} answers ({len(newest)} from this import)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default=LINES)
    ap.add_argument("--table", action="store_true", help="the table alone, no review sets written")
    ap.add_argument("--list", type=int, default=0, metavar="N", help="and each width group's N areas most off")
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--reviews", default="reports/reviews")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    lines = a.lines.split(",")
    if a.imp:
        do_import(lines, a.reviews)
        return
    import snapshot
    snapshot.require_current_data()  # (#835)
    t0 = time.time()
    per_line, counts = {}, {}
    for ln in lines:
        per_line[ln] = load(ln)
        counts[ln] = count(per_line[ln])
        print(f"line {ln}: {time.time() - t0:.0f} s", flush=True)
    print(table(counts))
    if a.list:
        print()
        print(listing(places(per_line), a.list))
    if not a.table:
        write_sets(lines, per_line)


if __name__ == "__main__":
    main()
