# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prague's historic trams built in code (#1519): python -P -E tools/test_historic_trams.py

src/historicTrams.js loaded in a bare page by tools/historic_trams.py. Checks: the cars' figures against the table of
docs/research/historic-trams.md, key by key; each body's width, length and height, and the wheels on the rail, by those
figures; triangles and draw calls within a budget, the far level fewer and of the same size; no face without area, none
whose winding goes against its normal, no back of a face seen from outside; a second copy of the module makes the same
shapes to the tenth of a millimetre; the collector on the wire over its range; the running gear accepted by
src/articulated.js, both axles on the track of a straight and of the network's tightest curve; and 2272 with 1419 and 412
with 723 coupled through the five tightest curves of the city's graph both ways (data/city.curvature.json, those of one long edge): the
bodies apart, the drawbars' length kept, each axle on the track. The switch's show (src/historicShow.js) on the city's
data: 349's front at its stop, each stop of the pair's served, the run done, its speed, its draws near and far.
The cars of docs/research/museum-trams, which the game does not load: no face without area or against its normal, the
width and the length of their figures, a budget of triangles, and the tables of that folder's README against them.
"""
import faulthandler
import json
import math
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import historic_trams  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\| `(\d+)\.(\w+)` \| `([^`]+)` \|", re.M)
# near and far triangles and draw calls at most: a car that grows past its budget is a decision, not a slip
BUDGET = {"motor": (5600, 300, 5), "trailer": (2600, 200, 5), "723": (4200, 260, 5)}  # (723: a motor car's body, small)
# a row of the museum cars' README: its id, its year, its drawing
MUSEUM = re.compile(r"^\| `([a-z0-9-]+)` [^|]*\| ([^|]+) \| \[(\d{5})\]\(https://sbirkytmb\.museion\.cz/\?kolekce=150533260&id=(\d+)\) \|", re.M)
MUSEUM_MOST = 5600  # triangles
SEEN = 0.002      # of a car's pixels that may show a face's back: the seams' own
WINDOW = 5.0      # m of the curvature's mean
PAIRS = [["2272", "1419"], ["412", "723"]]


def table():
    text = (ROOT / "docs/research/historic-trams.md").read_text(encoding="utf-8")
    out = {}
    for car, key, value in ROW.findall(text):
        out.setdefault(car, {})[key] = json.loads(value)
    return out


def tightest(least, n=5):
    """The edges of the city's graph with the smallest radius over WINDOW, long enough for the set: [(edge, radius)]."""
    c = json.loads((ROOT / "data/city.curvature.json").read_text(encoding="utf-8"))
    length = json.loads((ROOT / "data/city.graph.json").read_text(encoding="utf-8"))["edges"]["length"]
    k, found = max(1, round(WINDOW / c["step"])), []
    for e, row in enumerate(c["curvature"]):
        if not row or length[e] / 1000 < least or len(row) <= k:
            continue
        # (a straight's mean over the window, signed: a wriggle of the drawing is no curve)
        top = max(abs(sum(v or 0 for v in row[i:i + k]) / k) for i in range(len(row) - k))
        if top > 0:
            found.append((e, c["K"] / top if c["K"] > 1 else 1 / top))
    return sorted(found, key=lambda x: x[1])[:n]


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    want, fails = table(), []

    def check(ok, text):
        if not ok:
            fails.append(text)

    with sync_playwright() as p, historic_trams.bench(p) as call:
        m, again, bad = call("measure"), call("measure", "copy"), call("problems")
        lengths = {i: c["length"] for i, c in m["cars"].items()}
        curves = tightest(sum(lengths[i] for i in PAIRS[0]) + 5)
        shows, museum = {"+".join(ids): call("show", ids) for ids in PAIRS}, call("museum")
        pair = {f"{'+'.join(ids)} on {k}": r for ids in PAIRS for k, r in call("through", ids, [e for e, _ in curves]).items()}
        radius = curves[0][1]
        on = {i: (call("onCurve", i, 0), call("onCurve", i, radius)) for i in m["cars"]}
        backs = {f"{i} {lv}": call("insideOut", i, lv) for i in m["cars"] for lv in ("near", "far")}
        wires = {i: call("collector", i, [4.2, 4.6, 5.0, 5.34, 5.6, 6.0]) for i, c in m["cars"].items() if c["kind"] == "motor"}

    check(set(want) == set(m["cars"]), f"the document's cars {sorted(want)}, the module's {sorted(m['cars'])}")
    for i, c in m["cars"].items():
        for key in ("length", "body", "width", "height", "wheelbase", "wheel"):
            check(want.get(i, {}).get(key) == c[key], f"{i}.{key}: the module has {c[key]}, the document {want.get(i, {}).get(key)}")
        s, (near, far, draws) = m["shapes"][i], BUDGET.get(i, BUDGET[c["kind"]])
        check(s["car"]["triangles"] <= near and s["car"]["draws"] <= draws, f"{i}: {s['car']} near, the budget {near} triangles and {draws} draws")
        check(s["far"]["triangles"] <= far, f"{i}: {s['far']['triangles']} triangles far, the budget {far}")
        for name, g in [*s["near"].items(), ("far", s["far"])]:
            check(g["finite"] and not g["bad"] and not g["flipped"], f"{i} {name}: {g['bad']} faces without area, {g['flipped']} against their normal, finite {g['finite']}")
        for lv in ("near", "far"):
            other = again["shapes"][i][lv]
            same = {k: g["hash"] for k, g in s[lv].items()} == {k: g["hash"] for k, g in other.items()} if lv == "near" else s[lv]["hash"] == other["hash"]
            check(same, f"{i} {lv}: made twice, not the same shape")
        a, b = s["near"]["body"]["min"], s["near"]["body"]["max"]
        # (the eaves stand past the walls: 0.1 m a side at most; the roof, the bumper and the guards past the dashes)
        check(c["width"] <= b[0] - a[0] <= c["width"] + 0.32, f"{i}: {b[0] - a[0]:.3f} m wide, the car {c['width']}")
        check(c["body"] <= b[2] - a[2] <= c["length"], f"{i}: {b[2] - a[2]:.3f} m long, its body {c['body']} and {c['length']} over the couplers")
        check(-0.03 <= a[1] <= 0.06, f"{i}: its lowest point {a[1]:.3f} m over the rail")
        check(abs(s["roof"] - c["height"]) < 0.02, f"{i}: its roof {s['roof']:.3f} m over the rail, the car {c['height']}")
        for k, tol in ((0, 0.16), (1, 0.5), (2, 0.35)):
            d = abs((s["far"]["max"][k] - s["far"]["min"][k]) - (b[k] - a[k]))
            check(d < tol, f"{i}: the far level {d:.2f} m off the near one's size along {'xyz'[k]}")
        check(not bad[i], f"{i}: running gear {bad[i]}")
        line, curve = on[i]
        off = c["wheelbase"] / 2
        check(max(line["rests"]) < 1e-4 and max(curve["rests"]) < 2e-3, f"{i}: axles {line['rests']} and {curve['rests']} m off the track")
        # (the body's middle inside the curve by the chord's height; the axles across the rails by half the chord's angle)
        inside = radius - math.sqrt(radius ** 2 - off ** 2)
        check(abs(curve["middle"] - inside) < 5e-3, f"{i}: its middle {curve['middle']:.4f} m off the curve, by the chord {inside:.4f}")
        check(all(abs(abs(v) - math.asin(off / radius)) < 5e-3 for v in curve["attack"]) and not any(curve["yaw"]), f"{i}: axles' angles {curve['attack']}")
    for key, views in backs.items():
        for az, el, red, all_ in views:
            check(red <= SEEN * all_, f"{key}: {red} of {all_} pixels show a face's back from {az}, {el}")
    for i, rows in wires.items():
        for wire, top, bars in rows:
            check(abs(top - wire) < 1e-6 and abs(bars - wire) < 0.012, f"{i}: the collector's top {bars:.3f} m under a wire at {wire}")
    for key, r in pair.items():
        check(r["n"] > 5, f"{key}: only {r['n']} places")
        check(r["gap"] > 0.25, f"{key}: the bodies {r['gap']:.2f} m apart")
        check(r["link"][1] - r["link"][0] < 1e-3, f"{key}: the drawbars {r['link']} m")
        check(r["rest"] < 0.03, f"{key}: an axle {r['rest']:.3f} m off the track")
        check(r["bar"] < 0.9, f"{key}: a drawbar at {math.degrees(r['bar']):.0f} degrees to its car")

    for key, show in shows.items():
        check(show["calls"] == show["stops"] == len(show["off"]) and all(abs(v) < 0.1 for v in show["off"]), f"the show of {key}: {show['calls']} calls of {show['stops']} stops, off by {show['off']} m")
        check(60 < show["time"] < 599 and show["vMax"] <= 25 / 3.6 + 1e-6, f"the show of {key}: a run of {show['time']:.0f} s at up to {show['vMax'] * 3.6:.1f} km/h")
        check(abs(show["stand"]) < 0.05, f"the show of {key}: 349's front {show['stand']:.2f} m from its stop")
        check(show["gap"] > 2.6 and show["z"] < 0.1, f"the show of {key}: the pair {show['gap']:.2f} m past 349, {show['z']:.2f} m off the rail")
        check(show["near"]["draws"] <= 15 and show["far"]["draws"] == 3, f"the show of {key}: draws {show['near']} near, {show['far']} far")

    rows = MUSEUM.findall((ROOT / "docs/research/museum-trams/README.md").read_text(encoding="utf-8"))
    listed = {i: (year, inv) for i, year, inv, _ in rows}
    check(len(rows) == len(listed) == len({x for *_, x in rows}), "the museum cars' README: a car or a drawing's link stands twice")
    check(listed == {i: (c["year"], c["inv"]) for i, c in museum.items()}, f"the museum cars' README and cars.js: {sorted(set(listed.items()) ^ {(i, (c['year'], c['inv'])) for i, c in museum.items()})}")
    for i, c in museum.items():
        for g in (c["body"], c["glass"]):
            check(not g or g["finite"] and not g["bad"] and not g["flipped"], f"museum {i}: {g and (g['finite'], g['bad'], g['flipped'])}")
        a, b = c["body"]["min"], c["body"]["max"]
        # (steps, mouldings and running boards stand past the walls, a transformer's beams further)
        check(-0.02 <= (b[0] - a[0]) - c["width"] <= (0.66 if i == "praha-transformatorovy" else 0.52), f"museum {i}: {b[0] - a[0]:.2f} m wide, its figure {c['width']:.2f}")
        check(abs((b[2] - a[2]) - c["length"]) < 0.45, f"museum {i}: {b[2] - a[2]:.2f} m long, its figure {c['length']:.2f}")
        check(-0.05 <= a[1] <= 0.06, f"museum {i}: its lowest point {a[1]:.3f} m over the rail")
        check(c["body"]["triangles"] + (c["glass"]["triangles"] if c["glass"] else 0) <= MUSEUM_MOST, f"museum {i}: {c['body']['triangles']} triangles")

    print(f"museum: {len(museum)} cars, {min(c['body']['triangles'] for c in museum.values()):.0f} to {max(c['body']['triangles'] for c in museum.values()):.0f} triangles")
    for key, show in shows.items():
        print(f"the show of {key}:", json.dumps({k: show[k] for k in ("time", "near", "far", "gap")}))
    for i, s in m["shapes"].items():
        print(f"{i}: near {s['car']['triangles']:.0f} triangles in {s['car']['draws']} draws, far {s['far']['triangles']:.0f} in 1")
    print("tightest curves:", ", ".join(f"edge {e} {r:.1f} m" for e, r in curves))
    for key, r in pair.items():
        print(f"  {key}: bodies {r['gap']:.2f} m apart at least, drawbars to {math.degrees(r['bar']):.0f} degrees")
    for f in fails:
        print("FAIL", f)
    print(f"{'FAILED' if fails else 'OK'}: {len(fails)} failures")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
