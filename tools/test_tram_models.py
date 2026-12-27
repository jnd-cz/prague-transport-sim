# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's modern trams built in code (#1520): python -P -E tools/test_tram_models.py

The 15T, KT8D5R.N2P, 14T and 52T (src/tramShapes.js, src/tramTypes.js, src/cityTramTypes.js), loaded in a bare page by
tools/tram_models.py. Checks:
- the figures of docs/research/tram-models.md: the geometry's length, width and height, the wheels, the bogies' places and
  wheelbase, the doors of the right side; the running gear passes src/articulated.js's own checks;
- each level's triangles within a budget, the far one a third of the near at most; no face whose winding goes against its
  normal, no number that is not finite, no vertex of a bone the type has not; built twice, the same bytes;
- posed by the game's own code on a curve of 18 m, the network's tightest (docs/knowledge.md, the graph's bends): each
  bogie's middle on the track, the bodies' points over their pivots by it, two sections' ends at a joint in one place;
- the collector's head at the wire's height with its arms their own lengths, from 4.2 to 6.0 m over the rail;
- the line number's segments; the types dealt to vehicles: the shares met, the same twice, what stays a T3 and why;
- the shader compiles and a sheet of each type draws (an error of the page fails the test)."""
import faulthandler
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tram_models  # noqa: E402

DOC = Path(__file__).resolve().parents[1] / "docs/research/tram-models.md"
ROW = re.compile(r"^\| `(\w+)` \| `([^`]+)` \|", re.M)
BUDGET = {"near": 3300, "far": 800}  # triangles: a type that grows past it is a decision, not a slip
TIGHTEST = 18  # m
SERVICE = {"lines": {"9": {"all": {"15T": 3, "KT8": 1}, "4": {"KT8": 5}}}, "depots": {"2": {"14T": 1}}, "all": {"T3R.PLF": 1}}
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


def near(a, b, tol):
    return abs(a - b) <= tol


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    sheets = {t: json.loads(v) for t, v in ROW.findall(DOC.read_text(encoding="utf-8"))}
    with sync_playwright() as p, tram_models.bench(p) as call:
        shapes, m, curve, wires = (call(*a) for a in (("shapes",), ("measure",), ("onCurve", TIGHTEST), ("collectors",)))
        panels = call("displays")
        digits = call("digits", ["17", "9", "X"])
        low = [["9", 3, 2, [1, 0], n] for n in range(1, 9)]
        rows = low + [["9", 4, 2, [1], 1], ["9", 3, 1, [1], 9], ["9", 3, 2, [0, 0], 10], ["9", 3, 2, [None], 11], ["50", 2, 2, [1], 1], ["50", 6, 2, [1], 1]]
        dealt, again = call("assigned", rows, SERVICE), call("assigned", rows, SERVICE)
        drawn = {t: len(call("sheet", t)) for t in shapes}
    check(set(sheets) == set(shapes), f"the document's types are the module's: {sorted(sheets)}")
    for t, d in sheets.items():
        s, box = shapes[t], m[t]["near"]["box"]
        got = {"length": box["d1"] - box["d0"], "width": 2 * box["x"], "over": box["y"]}
        want = {"length": d["length"], "width": d["width"], "over": d.get("over", d["height"])}
        # (the KT8D5R.N2P's length is over its couplers; its rear collector lies folded on the roof's boxes; the width is read at 1 m)
        tol = {"length": 0.02, "width": 0.05, "over": 0.11}
        check(all(near(got[k], want[k], tol[k]) for k in want), f"{t}: " + ", ".join(f"{k} {got[k]:.3f} for {want[k]}" for k in want))
        check(near(s["height"], d["height"], 1e-6) and near(2 * s["wheel"], d["wheel"], 1e-6) and s["doors"] == d["doors"]
              and [b[0] for b in s["bogies"]] == d["bogies"] and all(near(b[1], d["wheelbase"], 1e-6) for b in s["bogies"]) and not s["problems"],
              f"{t}: roof {s['height']}, wheel {2 * s['wheel']:.3f}, {s['doors']} doors, bogies at {[b[0] for b in s['bogies']]}, gear problems {s['problems']}")
        for lv, most in BUDGET.items():
            g = m[t][lv]
            check(g["triangles"] <= most and g["bad"] == g["nan"] == 0 and g["hash"] == g["again"] and g["bone"] < g["bones"],
                  f"{t} {lv}: {g['triangles']} triangles (at most {most}), {g['bad']} faces wound wrong, {g['nan']} not finite, the same built twice")
        check(3 * m[t]["far"]["triangles"] <= m[t]["near"]["triangles"], f"{t}: the far level a third of the near at most")
        c = curve[t]
        check(c["bogie"] < 0.03 and c["pivot"] < 0.08 and c["joint"] < 0.02 and c["yaw"] < 0.6,
              f"{t} on {TIGHTEST} m: bogies' middles {c['bogie'] * 1000:.0f} mm off the track, the bodies over them {c['pivot'] * 1000:.0f} mm, "
              f"joints apart {c['joint'] * 1000:.1f} mm and turned {c['yaw']:.2f} rad; the body reaches {c['body']:.2f} m from the track's middle")
        check(all(near(w["head"], w["wire"], 0.011) and abs(w["lower"]) < 1e-6 and abs(w["upper"]) < 1e-6 for w in wires[t]),
              f"{t}: the collector at the wire: {[(w['wire'], round(w['head'], 3)) for w in wires[t]]}")
        check(drawn[t] > 50_000, f"{t}: its sheet drawn ({drawn[t] // 1000} kB)")
    check(len(set(digits)) == 3 and digits[0].bit_count() == 5, f"line 17 lights 2 + 3 segments: {digits}")
    check(panels["profiles"] == [[112, 112, 28, 19], [120, 120, 32, 19], [144, 120, 32, 20], [144, 120, 32, 19]],
          "actual green and amber grid families, narrow and wide, original and retrofit")
    check(all(panels["doors"].values()), f"15T boarding page, hold and return without uploads: {panels['doors']}")
    check(panels["long"], "52T long equipment layout and default stacked layout")
    for p in panels["result"]:
        check(p["short"] == (p["id"] in ("52T", "15T")), f"{p['id']}: stacked page in the spare part of the number band only on 52T and 15T")
        check(p["stable"] and p["diff"] == [False, True, False] and p["next"] == "Flora [A]" and p["row"] == 0,
              f"{p['id']}: only the side mask changes at departure, skipped call omitted, transfer retained")
        check(p["draws"] == 1 and p["lit"] > 100, f"{p['id']}: rendered sign inside the vehicle draw, {p['lit']} bright pixels")
    kinds = [k for k, _ in dealt[:8]]
    check(kinds.count("15T") == 6 and kinds.count("KT8") == 2, f"eight runs by the line's shares, 3 to 1: {kinds}")
    check([k for k, _ in dealt[8:]] == ["KT8", None, None, None, "14T", None], f"the depot's shares first; a single car, no low floor, no flag, a T3R.PLF stay T3s; a line not seen by its depot's: {dealt[8:]}")
    check(dealt == again, "dealt twice, the same")
    print("PASS" if not fails else f"FAIL: {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
