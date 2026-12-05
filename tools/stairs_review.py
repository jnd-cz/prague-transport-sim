# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's stairs as the ground draws them: measured per line, and the worst for the user's review (#447).

    python -P -E tools/stairs_review.py [--lines 9,17,22,23,37]        # the table, and the review sets
    python -P -E tools/stairs_review.py --table [--lines ...]           # the table alone
    python -P -E tools/stairs_review.py --table --odd [--lines ...]     # and the places still steeper than 1:1
    python -P -E tools/stairs_review.py --import [--reviews reports/reviews]
    python -P -E tools/stairs_review.py --flights --before ../tg-before [--after .] [--lines ...]   # the flights' set
    python -P -E tools/stairs_review.py --import-flights [--reviews reports/reviews]

- **The table** (per line): the level-0 stairs areas with a height at every outline point; those on the stairs' own
  heights (ground_mesh.StairsHeights); those that are one flight (ground_mesh.flight, #762, on those heights); the rest,
  drawn on their outline's triangles (ground_mesh.SurveySurface); the plan area
  of the rest steeper than 1:1 on a STEP grid (no stair is: 17 / 29 cm is 0.59); the areas with ODD m² or more of it.
  It measures each area's own surface, before the ground fuses it with its neighbours. Then the stairs' sides that
  stand as an upright face (ground_mesh.stairs_sides, wall_lines.stretches `stairs`): the metres where the stairs
  stand over the ground beside them and where they lie under it (sunk), read on IPR's raster as the build reads it
  but without its covers over passages (covers.Covers).
- **--odd**: the places still steeper than 1:1 by ODD m² or more, the lines merged, the steepest first, with the
  user's answer where the stairs review has one: the stairs no rule takes (#447).
- **The cards** (reports/review/stairs-N.json): the WORST places with the most steep area, and the places the issue's
  thread asked about (ASKED). The lines are merged: an area on two lines' files (one city frame) is one card in both
  sets. Each asks what kind of stairs stand there; the kinds are what #447's rules are written for. Pins mark the
  outline's lowest and highest points.
- **--import** takes the answers (python -P -E tools/deploy.py --pull, in the deploy checkout) into data/truth.json
  `stairsReview`, keyed by place: a point inside the area, as lat/lon (survey area numbers change with a rebuild).
  An area holding an answered place gets no card again, unsure included: the maintainer answers unsure where the imagery
  does not show the stairs (a private garden, 2026-11-22), and another look would not either.
- **--flights** (reports/review/stairs-flights-N.json): the flights whose ground moved MOVED m or more between two
  builds, the build before (`--before`, a checkout or a folder holding its data/) and the one after (`--after`, this
  checkout by default; its survey files name the flights). A flight is a level-0 stairs area the stairs' rule draws on
  the survey's step lines (ground_mesh.StairsHeights.stepped, here without the lidar: flights()); #1010
  changed that rule on every line, and the maintainer asked for the flights moved over 0.5 m by rule and sample
  (#729, tools/review_rule.py; #1010's question 4, 2026-12-04). The two grounds are compared on a MOVE_GRID inside each
  flight; its fit is the 90th percentile of |the ground - the outline's own height| at its outline points, in each
  build. A class by the fit (FLIGHT_RULES): nearer its outline than before, as near, or farther (no rule: every one
  asked); an answer against a class's rule splits it by how far the flight moved (FAR_MOVE), then by line. An area on
  two lines is one place, on the first line's set. --import-flights takes the answers into data/truth.json
  `stairsFlightsReview` by place (a point inside the area, lat/lon); an area holding an answered place gets no card.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402
from geo import Frame  # noqa: E402
import ground_mesh as gm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINES = "9,17,22,23,37"
STEP = 0.25   # m: the grid the steep area is counted on
ODD = 0.5     # m²: an area with this much steeper than 1:1 is drawn wrong (rounding on the grid stays under it)
WORST = 20    # the places with the most steep area that get a card
SAME = 0.5    # two lines' areas overlapping by this share of the smaller are one place
KINDS = [  # (the answer on the card, its key in data/truth.json)
    ("one flight, or flights in a straight line with landings", "flight"),
    ("flights that turn (a dog-leg, a U, round a tower)", "turning"),
    ("sunk: steps down between walls, below the ground round them", "sunk"),
    ("a wide step or steps between two levels side by side (a terrace's edge)", "two levels"),
    ("more than stairs: a wall, a bed or a ramp inside the area", "more than stairs"),
    ("a structure: stairs in the air, on a bridge or on a building", "structure"),
    ("no stairs here", "not stairs"),
]
UNSURE = "unsure"
ANSWER = {**dict(KINDS), UNSURE: UNSURE}   # (unsure: no card again, no rule reads it)
# Places the issue's thread asked about (x, y in the city frame, metres): a card wherever they are.
ASKED = [
    (4001.4, 1411.9, "a flight's 14 step noses lead 4 m down along a building's wall, the sidewalk's level on the other "
                     "side; the lidar shows only the sidewalk's level (#447, 2026-11-20)"),
    (-619.9, -565.0, "beside the National Theatre, near the Divadelní underpass, where the user first asked for stairs' "
                     "own rule (2026-11-10)"),
    (-2126.1, -6511.4, "Modřany's stair tower on the estakáda: the stairs at its foot, the flight up to the deck beside "
                       "them at level 1 (#445, 2026-11-10)"),
    (1417.7, 2496.9, "stairs partly under a level-1 cover; IPR reads the cover's top, 3-5 m over the survey's stairs "
                     "(#444, 2026-11-11)"),
    (1458.2, 2502.8, "the pair of the stairs beside them, partly under the same cover (#444, 2026-11-11)"),
]
FOOT, TOP = "#3e9dff", "#ffffff"


def stairs(D):
    """The level-0 stairs areas of a survey file with a height at every outline point: [index]."""
    return [i for i, a in enumerate(D["areas"]) if a["c"] == "stairs" and a.get("l", 0) == 0 and len(a["r"]) >= 3
            and all(q[2] is not None for q in a["r"])]


def outline(a):
    g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
    return g if g.is_valid else shapely.make_valid(g)


def steep(z):
    """Plan area (m²) of a STEP grid of heights steeper than 1:1 (NaN outside)."""
    gy, gx = np.gradient(z, STEP)
    s = np.hypot(gx, gy)
    return float(np.count_nonzero(np.isfinite(s) & (s > 1.0)) * STEP * STEP)


def measure(D, own=None):
    """(counts, rows) of a survey file's stairs as the ground draws them (ground_mesh.SurveySurface, on the stairs' own
    heights where `own` is a ground_mesh.StairsHeights): the counts for the table, a row for each that is not one flight."""
    ids = stairs(D)
    S = gm.SurveySurface(D, ids, own)
    rest = [i for i in ids if i not in S.flights]
    n = {"stairs": len(ids), "m2": sum(outline(D["areas"][i]).area for i in ids), "flight": len(ids) - len(rest),
         "own": own.areas if own else 0, "rest": len(rest), "rest m2": 0.0, "steep": 0.0, "odd": 0, "tall": 0}
    rows = []
    for i in rest:
        a = D["areas"][i]
        g = outline(a)
        lo, hi = min(a["r"], key=lambda q: q[2]), max(a["r"], key=lambda q: q[2])
        n["tall"] += hi[2] - lo[2] > 10
        s = 0.0
        if g.area >= 0.5:
            x0, y0, x1, y1 = g.bounds
            X, Y = np.meshgrid(np.arange(x0, x1 + STEP, STEP), np.arange(y0, y1 + STEP, STEP))
            inside = shapely.contains_xy(g, X, Y)
            if inside.sum() >= 8:
                z = np.full(X.shape, np.nan)
                z[inside] = S.at(i, X[inside], Y[inside])
                s = steep(z)
        n["rest m2"] += g.area
        n["steep"] += s
        n["odd"] += s >= ODD
        p = g.representative_point()
        rows.append({"area": i, "g": g, "x": p.x, "y": p.y, "m2": g.area, "steep": s, "points": len(a["r"]),
                     "foot": lo[:3], "top": hi[:3]})
    return n, rows


def table(counts):
    out = ["| line | stairs (level 0) | m² | on their own heights | one flight | the rest | their m² | steeper than 1:1, m² | "
           f"areas with {ODD} m² or more of it | the rest rising over 10 m | sides standing as a face over / under the "
           "ground beside, m |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for ln, n in counts.items():
        out.append(f"| {ln} | {n['stairs']:,} | {n['m2']:,.0f} | {n['own']:,} | {n['flight']:,} | {n['rest']:,} | {n['rest m2']:,.0f} | "
                   f"{n['steep']:,.0f} | {n['odd']} | {n['tall']} | {n.get('face over', 0):,.0f} / {n.get('face under', 0):,.0f} |")
    return "\n".join(out)


def sides(ln, D, own, lidar):
    """The stairs' sides of line ln that stand as an upright face: {"face over": m, "face under": m}, the stairs over
    the ground beside them or under it (ground_mesh.stairs_sides, wall_lines.stretches)."""
    import wall_lines
    over = under = 0.0
    for s in wall_lines.stretches(ln, lidar=lidar, stairs=gm.stairs_sides(ln, D, own)):
        if not s.get("stairs"):
            continue
        p = s["p"]
        L = np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1]))
        zin, zout = (s["zl"], s["zr"]) if s["stairs"] == "l" else (s["zr"], s["zl"])
        h = (zin - zout)[:-1] + (zin - zout)[1:]
        over += float(L[h > 0].sum())
        under += float(L[h <= 0].sum())
    return {"face over": over, "face under": under}


def odd(rows, truth):
    """The places still steeper than 1:1 by ODD m² or more (places()), the steepest first: a table."""
    F = Frame()
    got = [(shapely.Point(*(float(v) for v in F.xy(*a["place"]))), a["kind"]) for a in truth.get("stairsReview", {}).get("answers", [])]
    P = sorted((p for p in places(rows) if p["steep"] >= ODD), key=lambda p: -p["steep"])
    out = [f"{len(P)} places, {sum(p['steep'] for p in P):,.0f} m² steeper than 1:1 (area numbers index this build's files)", "",
           "| # | line(s) | at (x, y) | lat, lon | m² | across, m | rise, m | steeper than 1:1, m² | line:area | the user's answer |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for k, p in enumerate(P, 1):
        lat, lon = (float(v) for v in F.ll(p["x"], p["y"]))
        kind = next((kd for q, kd in got if p["g"].covers(q)), "")
        out.append(f"| {k} | {'/'.join(p['lines'])} | ({p['x']:.0f}, {p['y']:.0f}) | {lat:.5f}, {lon:.5f} | {p['m2']:.0f} | "
                   f"{2 * p['g'].area / p['g'].length:.1f} | {p['top'][2] - p['foot'][2]:.2f} | {p['steep']:.1f} | "
                   f"{p['line']}:{p['area']} | {kind} |")
    return "\n".join(out)


def places(rows):
    """{line: rows} merged into places: [{row of the first line, 'lines'}], an area on several lines once."""
    out = []
    for ln in sorted(rows, key=int):
        for r in rows[ln]:
            for p in out:
                if p["g"].intersects(r["g"]):
                    shared = p["g"].intersection(r["g"]).area
                    if shared >= SAME * min(p["g"].area, r["g"].area):
                        p["lines"].append(ln)
                        p["steep"] = max(p["steep"], r["steep"])
                        break
            else:
                out.append({**r, "line": ln, "lines": [ln]})
    return out


def answered(truth):
    """The answered places in the city frame: [(x, y)]."""
    got = truth.get("stairsReview", {}).get("answers", [])
    if not got:
        return []
    F = Frame()
    return [tuple(float(v) for v in F.xy(*a["place"])) for a in got]


def choose(P, truth):
    """The places that get a card: the WORST by steep area, and those ASKED; none holding an answered place."""
    done = [shapely.Point(x, y) for x, y in answered(truth)]
    todo = [p for p in P if not any(p["g"].covers(q) for q in done)]
    pick = {id(p): (p, None) for p in sorted((p for p in todo if p["steep"] >= ODD), key=lambda p: -p["steep"])[:WORST]}
    for x, y, why in ASKED:
        q = shapely.Point(x, y)
        hit = min(todo, key=lambda p: p["g"].distance(q), default=None)
        if hit is not None and hit["g"].distance(q) <= 5:
            pick[id(hit)] = (hit, why)   # (one of the worst keeps its place in the list)
    return list(pick.values())


def card(p, why=None):
    F = Frame()
    lat, lon = (float(v) for v in F.ll(p["x"], p["y"]))
    (fx, fy, fz), (tx, ty, tz) = p["foot"], p["top"]
    drawn = (f"{p['steep']:.1f} m² of it steeper than 1:1, which no stair is" if p["steep"] >= ODD else
             "none of it steeper than 1:1")
    info = (f"A survey stairs area of {p['m2']:.0f} m², its outline from {fz:.2f} m to {tz:.2f} m ({p['points']} points; "
            f"area {p['area']} of line {p['line']} in this build). The game draws it on the outline's triangles, "
            f"{drawn}. What stands here? The pins are the outline's lowest and highest points.")
    if why:
        info += f" Asked in #447: {why}."
    return {"kind": "stairs", "id": f"stairs-{lat:.5f}-{lon:.5f}", "line": p["line"], "lines": p["lines"],
            "x": round(p["x"], 1), "y": round(p["y"], 1), "mag": round(p["steep"], 1), "status": "review",
            "place": [round(lat, 7), round(lon, 7)],
            "marks": [{"x": round(fx, 1), "y": round(fy, 1), "label": f"lowest {fz:.2f} m", "color": FOOT},
                      {"x": round(tx, 1), "y": round(ty, 1), "label": f"highest {tz:.2f} m", "color": TOP}],
            "options": [k for k, _ in KINDS] + [UNSURE], "info": info}


def load(lines):
    import wall_lines
    lidar = wall_lines.ipr_lidar()
    counts, rows = {}, {}
    for ln in lines:
        D = json.loads((ROOT / "data" / f"line{ln}.dtm.json").read_text(encoding="utf-8"))
        own = gm.StairsHeights(D, gm.survey_edges(ln), lidar)
        counts[ln], rows[ln] = measure(D, own)
        counts[ln].update(sides(ln, D, own, lidar))
    return counts, rows


def write_sets(lines, counts, rows):
    truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))
    P = places(rows)
    chosen = choose(P, truth)
    print(f"\n{len(P)} places not one flight, {sum(p['steep'] >= ODD for p in P)} with {ODD} m² or more steeper than "
          f"1:1 ({sum(p['steep'] for p in P):,.0f} m²); cards: {len(chosen)}")
    cards = [card(p, why) for p, why in chosen]
    for ln in lines:
        cs = [c for c in cards if ln in c["lines"]]
        path = ROOT / "reports" / "review" / f"stairs-{ln}.json"
        if not cs:
            if path.exists():
                os.remove(path)
            print(f"line {ln}: no cards")
            continue
        body = {"schema": 1, "issue": 447, "line": ln, "title": "Stairs: what kind stands here", "findings": cs}
        with replacing(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(body, f, ensure_ascii=False, indent=1)
        print(f"line {ln}: {len(cs)} cards ({path.relative_to(ROOT).as_posix()})")


TRUTH_NOTE = ("The user's answers to the stairs review (reports/review/stairs-N.json, tools/stairs_review.py, #447): what "
              "kind of stairs stand at a place, for the rules that draw the ground under the survey's stairs. `place` is a "
              "point inside the survey's stairs area (lat, lon); `kind` is one of flight, turning, sunk, two levels, more "
              "than stairs, structure, not stairs, or unsure (the imagery does not show them; no rule reads it).")


def do_import(lines, reviews):
    cards, newest = {}, {}
    for ln in lines:
        cp = ROOT / "reports" / "review" / f"stairs-{ln}.json"
        if cp.exists():
            for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]:
                cards.setdefault(c["id"], c)
        ap = ROOT / reviews / f"line{ln}.json"
        if ap.exists():
            a = json.loads(ap.read_text(encoding="utf-8"))
            items = a.get("items", a) if isinstance(a, dict) else a
            for r in (items.values() if isinstance(items, dict) else items):
                if r.get("kind") == "stairs" and r.get("v") in ANSWER and r.get("id") in cards:
                    if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                        newest[r["id"]] = r
    truth_p = ROOT / "data" / "truth.json"
    old = json.loads(truth_p.read_text(encoding="utf-8")).get("stairsReview", {}).get("answers", [])
    got = {a["id"]: a for a in old}
    for i, r in newest.items():
        c = cards[i]
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        got[i] = {"id": i, "lines": c["lines"], "place": c["place"], "kind": ANSWER[r["v"]],
                  **({"note": r["note"]} if r.get("note") else {}),
                  "source": f"user, stairs review (reports/review/stairs-{c['line']}.json), {day} (#447)"}
    answers = sorted(got.values(), key=lambda a: a["id"])
    write_truth(truth_p, {"note": TRUTH_NOTE, "answers": answers})
    print(f"data/truth.json stairsReview: {len(answers)} answers ({len(newest)} from this import)")


def write_truth(p, section, key="stairsReview"):
    """data/truth.json's `key` section, the rest of the file as it is (as tools/grass_review.py write_truth)."""
    text = p.read_text(encoding="utf-8")
    before = json.loads(text)
    k = f'\n "{key}": '
    body = json.dumps(section, ensure_ascii=False, indent=1).replace("\n", "\n ")
    if k in text:
        i = text.index(k) + len(k)
        text = text[:i] + body + text[json.JSONDecoder().raw_decode(text, i)[1]:]
    else:
        text = text.rstrip()[:-1].rstrip() + "," + k + body + "\n}\n"
    after = json.loads(text)
    assert after[key] == section
    assert {a: v for a, v in after.items() if a != key} == {a: v for a, v in before.items() if a != key}
    with replacing(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# The flights that moved between two builds (--flights; #729, the stairs' rule of #1010)
MOVED = 0.5       # m: a flight whose ground moved this far between the builds gets into the set (maintainer, #1010)
MOVE_GRID = 0.5   # m: the grid inside a flight its two grounds are compared on
MOVE_INSET = 0.1  # m: that far inside the outline (on it the ground meets its neighbours')
FIT_SAME = 0.05   # m: a fit that changed less than this is as near as before
FAR_MOVE = 1.0    # m: the first split of a class: the flights that moved under this, and this or more
FLIGHT_ISSUE = 715   # (the stairs' rule changed under #715's tiles, #1010; the set waits for its answers there)
DRAWN = "as drawn: the flight's foot and top lie where the stairs' do, and it rises the way they do"
WRONG = "wrong: the flight lies too high or too low, or rises the wrong way, or these are no such stairs"
FLIGHT_ANSWER = {DRAWN: "drawn", WRONG: "wrong", UNSURE: UNSURE}
FLIGHT_RULE = "the flight as the stairs' rule draws it now (#1010): on its steps, each end at its own side"
FLIGHT_RULES = {"nearer": f"{FLIGHT_RULE}; its ground lies nearer its outline's heights than before",
                "same": f"{FLIGHT_RULE}; its ground lies as near its outline's heights as before",
                "farther": None}   # (farther from the outline than before, or not measured: every one asked)
FLIGHT_SET_RULE = (f"Stairs flights whose ground moved {MOVED} m or more with the stairs' rule of #1010, by how near "
                   "their outline's heights they lie now: a sample of each class is asked, its rule decides the rest; an "
                   "answer against it splits the class and asks again.")
FLIGHT_READER = ("tools/stairs_review.py --flights (an answered flight gets no card); `wrong` is evidence against the "
                 "stairs' rule (ground_mesh.StairsHeights.stepped) for #715")
FLIGHT_NOTE = ("The user's answers to the stairs flights review (reports/review/stairs-flights-N.json, tools/stairs_review.py "
               "--flights, #729): whether a flight the stairs' rule of #1010 moved lies as the real stairs do. `place` is a "
               "point inside the survey's stairs area (lat, lon); `answer` is drawn, wrong or unsure (kept for its note, "
               "not asked again).")


def flights(D, lines):
    """The level-0 stairs areas of a survey file (stairs()) that the stairs' rule draws on the survey's step lines
    (ground_mesh.StairsHeights.stepped; lines: ground_mesh.survey_edges'), judged without the lidar: the heights at the
    first and last step come from the outline's points near them, as the rule takes them where IPR sees no flight.
    {index: outline}. (On line 9, 748 areas hold three step lines or more; #1010 counted 174 flights.)"""
    sh = gm.StairsHeights(D, lines, lambda x, y: np.full(len(x), np.nan))
    return {i: outline(D["areas"][i]) for i in stairs(D) if sh.stepped(D["areas"][i], None) is not None}


def mesh(V, F):
    """(x, y) -> a mesh's height at points (V (n, 3) m, F triangles; ground_mesh.mesh_at: NaN off it, the highest where
    triangles overlap), on the triangles round the points asked."""
    Vq = np.round(np.asarray(V) * gm.Q).astype(np.int64)
    F = np.asarray(F)
    cx = [V[F[:, j], 0] for j in range(3)]
    cy = [V[F[:, j], 1] for j in range(3)]
    lo = np.column_stack([np.minimum.reduce(cx), np.minimum.reduce(cy)])
    hi = np.column_stack([np.maximum.reduce(cx), np.maximum.reduce(cy)])
    del cx, cy

    def at(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        if not len(x):
            return np.zeros(0)
        m = (hi[:, 0] >= x.min()) & (lo[:, 0] <= x.max()) & (hi[:, 1] >= y.min()) & (lo[:, 1] <= y.max())
        return gm.mesh_at(Vq, F[m], x, y) if m.any() else np.full(len(x), np.nan)
    return at


def ground_of(root, ln):
    """A build's ground of line ln (root/data/lineN.ground.json and .bin) as mesh(), or None where it has none."""
    p = Path(root) / "data" / f"line{ln}.ground.json"
    if not p.exists():
        return None
    V, by = gm.decode((Path(root) / "data" / f"line{ln}.ground.bin").read_bytes(), json.loads(p.read_text(encoding="utf-8")))
    F = [f for f in by.values() if len(f)]
    return mesh(V, np.vstack(F)) if F else None


def moved(a, g, before, after, grid=MOVE_GRID):
    """How a stairs area's ground moved from one build to the other (before, after: (x, y) -> height): {"move": the
    largest |dz| inside it (m), "dz": that dz, "at": (x, y) of it, "fit": (before, after) the 90th percentile of
    |ground - the outline's own height| at the outline's points (NaN where a ground has none)}, or None where the two
    grounds share no point inside it."""
    inner = g.buffer(-MOVE_INSET)
    inner = g if inner.is_empty else inner
    x0, y0, x1, y1 = inner.bounds
    X, Y = np.meshgrid(np.arange(x0, x1 + 1e-6, grid), np.arange(y0, y1 + 1e-6, grid))
    m = shapely.contains_xy(inner, X, Y)
    if m.any():
        x, y = X[m], Y[m]
    else:   # (narrower than the grid)
        p = inner.representative_point()
        x, y = np.array([p.x]), np.array([p.y])
    d = after(x, y) - before(x, y)
    ok = np.flatnonzero(np.isfinite(d))
    if not len(ok):
        return None
    j = int(ok[np.argmax(np.abs(d[ok]))])
    P = np.array([q[:3] for q in a["r"]], float)
    fit = []
    for h in (before, after):
        e = np.abs(h(P[:, 0], P[:, 1]) - P[:, 2])
        fit.append(float(np.percentile(e[np.isfinite(e)], 90)) if np.isfinite(e).any() else float("nan"))
    return {"move": float(abs(d[j])), "dz": float(d[j]), "at": (float(x[j]), float(y[j])), "fit": tuple(fit)}


def flight_class(r):
    """A moved flight's class by its fit, before against after (FLIGHT_RULES)."""
    b, a = r["fit"]
    if not (np.isfinite(a) and np.isfinite(b)):
        return "farther"
    return "nearer" if a <= b - FIT_SAME else "farther" if a >= b + FIT_SAME else "same"


def flight_card(p, frame):
    """The card of a moved flight p (a place: its line, area, outline g, x, y, the survey area a, moved()'s r)."""
    lat, lon = (float(v) for v in frame.ll(p["x"], p["y"]))
    a, r = p["a"], p["r"]
    lo, hi = min(a["r"], key=lambda q: q[2]), max(a["r"], key=lambda q: q[2])
    b, f = r["fit"]
    info = (f"The stairs' rule changed (#1010): this flight's ground moved {r['dz']:+.2f} m at the red pin from the build "
            f"before. Its outline runs from {lo[2]:.2f} m (blue pin) to {hi[2]:.2f} m (white pin); the ground at the outline "
            f"lies {f:.2f} m from those heights (90th percentile), {b:.2f} m before. Does the flight lie as the real "
            f"stairs do? (area {p['area']} of line {p['line']} in this build)")
    return {"kind": "stairs flight", "id": f"flight-{lat:.5f}-{lon:.5f}", "line": p["line"], "lines": p["lines"],
            "x": round(p["x"], 1), "y": round(p["y"], 1), "mag": round(r["move"] * 100), "status": "review",
            "place": [round(lat, 7), round(lon, 7)],
            "marks": [{"x": round(lo[0], 1), "y": round(lo[1], 1), "label": f"lowest {lo[2]:.2f} m", "color": FOOT},
                      {"x": round(hi[0], 1), "y": round(hi[1], 1), "label": f"highest {hi[2]:.2f} m", "color": TOP},
                      {"x": round(r["at"][0], 1), "y": round(r["at"][1], 1), "label": f"moved {r['dz']:+.2f} m",
                       "color": "#ff5a3e"}],
            "options": [DRAWN, WRONG, UNSURE], "info": info}


def compare(lines, before, after):
    """{line: [row]} of the flights of each line (the survey files of `after`) and how they moved from `before` to
    `after` (roots holding data/), and the counts per line for the log."""
    import place_files
    rows, counts = {}, {}
    for ln in lines:
        D = json.loads(Path(place_files.data(str(after), ln, "dtm.json")).read_text(encoding="utf-8"))
        fl = flights(D, gm.survey_edges(ln, root=str(after)))
        hb, ha = ground_of(before, ln), ground_of(after, ln)
        n = {"flights": len(fl), "compared": 0, "moved": 0, "fit": []}
        rows[ln] = []
        if hb is None or ha is None:
            counts[ln] = {**n, "missing": "before" if hb is None else "after"}
            continue
        for i, g in fl.items():
            r = moved(D["areas"][i], g, hb, ha)
            if r is None:
                continue
            n["compared"] += 1
            if r["move"] >= MOVED:
                n["moved"] += 1
                n["fit"].append(r["fit"])
                p = g.representative_point()
                rows[ln].append({"area": i, "g": g, "x": p.x, "y": p.y, "a": D["areas"][i], "r": r, "steep": r["move"]})
        counts[ln] = n
    return rows, counts


def flight_plan(P, answers):
    """(classes, {id: class} of the places that get a card, leaf, verdicts) over the places P (places() of compare()'s
    rows, each with its card's id as "id"), the answered ones (answers: [(Point, answer)], inside the area) as
    verdicts."""
    import review_rule
    members, verdicts, by = {c: [] for c in FLIGHT_RULES}, {}, {}
    for p in P:
        k, cls = p["id"], flight_class(p["r"])
        members[cls].append(k)
        by[k] = p
        got = next((v for pt, v in answers if p["g"].contains(pt)), None)
        if got is not None:
            verdicts[k] = None if got == UNSURE else got == "drawn"
    splits = [("moved", lambda k: f"{FAR_MOVE:.0f} m or more" if by[k]["r"]["move"] >= FAR_MOVE else f"under {FAR_MOVE:.0f} m"),
              ("line", lambda k: by[k]["line"])]
    leaf = {}
    classes, ask, _ = review_rule.plan(members, FLIGHT_RULES, verdicts, {c: splits for c in FLIGHT_RULES if FLIGHT_RULES[c]},
                                       leaf=leaf)
    return classes, ask, leaf, verdicts


def flight_sets(lines, before, after, frame=None):
    """reports/review/stairs-flights-N.json of the flights that moved MOVED m or more from `before` to `after`."""
    import review_rule
    frame = frame or Frame()
    rows, counts = compare(lines, before, after)
    for ln, n in counts.items():
        f = np.array(n["fit"]).reshape(-1, 2)
        fit = (f"; their fit at the median {np.nanmedian(f[:, 0]):.2f} -> {np.nanmedian(f[:, 1]):.2f} m" if len(f) else "")
        print(f"line {ln}: {n['flights']} flights on the survey's steps, {n['compared']} compared, {n['moved']} moved "
              f"{MOVED} m or more{fit}" + (f" (no ground {n['missing']})" if n.get("missing") else ""))
    P = places(rows)
    for p in P:
        p["card"] = flight_card(p, frame)
        p["id"] = p["card"]["id"]
    truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))
    answers = [(shapely.Point(*(float(v) for v in frame.xy(*a["place"]))), a["answer"])
               for a in (truth.get("stairsFlightsReview") or {}).get("answers", [])]
    classes, ask, leaf, verdicts = flight_plan(P, answers)
    for c in classes:
        print(f"  {c['class']}: {c['members']} flights, {c['answered']} answered ({c['against']} against the rule)"
              + (f", split by {c['splitBy']}" if c.get("into") else f", {c['cards']} cards, {c['byRule']} by the rule"))
    for ln in lines:
        mine = [p["id"] for p in P if p["line"] == ln]
        cs = [{**p["card"], "class": ask[p["id"]]} for p in P if p["line"] == ln and p["id"] in ask]
        path = ROOT / "reports" / "review" / f"stairs-flights-{ln}.json"
        if not cs:   # (a set with no card left goes, #729)
            if path.exists():
                path.unlink()
            print(f"line {ln}: no cards")
            continue
        body = {"schema": 1, "issue": FLIGHT_ISSUE, "line": ln, "title": "Stairs flights the stairs' rule moved: as drawn?",
                "rule": FLIGHT_SET_RULE, "classes": review_rule.restrict(classes, leaf, verdicts, ask, mine), "findings": cs}
        with replacing(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(body, f, ensure_ascii=False, indent=1)
        print(f"line {ln}: {len(cs)} cards of {len(mine)} flights")
    return P, classes


def import_flights(lines, reviews, frame=None):
    """Each flight card's newest answer into data/truth.json `stairsFlightsReview`; an answer to a card no set holds
    now (written again since) is taken at the x, y the answer keeps."""
    found, newest, gone = {}, {}, {}
    for ln in lines:
        cp = ROOT / "reports" / "review" / f"stairs-flights-{ln}.json"
        if cp.exists():
            for c in json.loads(cp.read_text(encoding="utf-8"))["findings"]:
                found.setdefault(c["id"], c)
        ap = ROOT / reviews / f"line{ln}.json"
        if ap.exists():
            a = json.loads(ap.read_text(encoding="utf-8"))
            items = a.get("items", a) if isinstance(a, dict) else a
            for r in (items.values() if isinstance(items, dict) else items):
                if r.get("kind") == "stairs flight" and r.get("v") in FLIGHT_ANSWER and str(r.get("id", "")).startswith("flight-"):
                    if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                        newest[r["id"]] = r
                        if r["id"] not in found and isinstance(r.get("x"), (int, float)) and isinstance(r.get("y"), (int, float)):
                            gone[r["id"]] = (ln, r["x"], r["y"])
    newest = {i: r for i, r in newest.items() if i in found or i in gone}
    for i in newest:
        if i not in found:
            frame = frame or Frame()
            ln, x, y = gone[i]
            found[i] = {"line": ln, "lines": [ln], "place": [round(float(v), 7) for v in frame.ll(x, y)]}
    truth_p = ROOT / "data" / "truth.json"
    got = {a["id"]: a for a in json.loads(truth_p.read_text(encoding="utf-8")).get("stairsFlightsReview", {}).get("answers", [])}
    for i, r in newest.items():
        c = found[i]
        day = time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
        got[i] = {"id": i, "lines": c.get("lines") or [c["line"]], "place": c["place"], "answer": FLIGHT_ANSWER[r["v"]],
                  **({"note": r["note"]} if r.get("note") else {}),
                  "source": f"user, stairs flights review (reports/review/stairs-flights-{c['line']}.json), {day} (#729)"}
    write_truth(truth_p, {"note": FLIGHT_NOTE, "answers": sorted(got.values(), key=lambda a: a["id"])}, "stairsFlightsReview")
    readers = json.loads(truth_p.read_text(encoding="utf-8"))["readers"]
    if "stairsFlightsReview" not in readers:
        write_truth(truth_p, {**readers, "stairsFlightsReview": FLIGHT_READER}, "readers")
    print(f"data/truth.json stairsFlightsReview: {len(got)} answers ({len(newest)} from this import)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default=LINES)
    ap.add_argument("--table", action="store_true", help="the table alone, no review sets written")
    ap.add_argument("--odd", action="store_true", help="and the places still steeper than 1:1")
    ap.add_argument("--import", dest="imp", action="store_true", help="the user's answers into data/truth.json")
    ap.add_argument("--reviews", default="reports/reviews")
    ap.add_argument("--flights", action="store_true", help="the flights that moved between two builds: their review set")
    ap.add_argument("--before", help="--flights: the build before (a checkout or a folder holding its data/)")
    ap.add_argument("--after", default=str(ROOT), help="--flights: the build after (this checkout)")
    ap.add_argument("--import-flights", dest="imp_flights", action="store_true", help="the flights' answers into data/truth.json")
    a = ap.parse_args()
    lines = a.lines.split(",")
    if a.imp:
        do_import(lines, a.reviews)
        return
    if a.imp_flights:
        import_flights(lines, a.reviews)
        return
    if a.flights:
        if not a.before:
            ap.error("--flights needs --before")
        t0 = time.time()
        flight_sets(lines, a.before, a.after)
        print(f"({time.time() - t0:.0f} s)")
        return
    import snapshot
    snapshot.require_current_data()  # (#835)
    t0 = time.time()
    counts, rows = load(lines)
    print(table(counts))
    print(f"({time.time() - t0:.0f} s)")
    if a.odd:
        print()
        print(odd(rows, json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))))
    if not a.table:
        write_sets(lines, counts, rows)


if __name__ == "__main__":
    main()
