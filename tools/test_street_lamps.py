# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street lamps' models (src/lampModels.js, #1089): python -P -E tools/test_street_lamps.py

Loaded in a bare page by tools/street_lamps.py's bench, no data. Checks: DIM against the table of
docs/research/street-lamps.md, key by key; every type's height and reach by those figures; the triangles of each level
within a budget; no face without area, turned inside out or not finite, none whose back is seen from outside; a shining
face and a light's place at each luminaire; the same bytes from a second load; the field of a page's tiles
(LampField): each lamp once, near or far, none past its reach or after its tile, heads on their masts' tops, arms the way
their record says, a wire from house to house over its lamps, the light of a lamp left out and nothing drawn of it. The Christmas figures
the same way, and the light on the street (src/nightLight.js) read back.
"""
import faulthandler
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lamp_types  # noqa: E402
import lamp_wires  # noqa: E402
import street_models  # noqa: E402
from test_street_models import table  # noqa: E402

# near and far triangles at most: a part that grows past its budget is a decision, not a slip
BUDGET = {"crook": (240, 45), "level": (180, 35), "lantern": (560, 40), "park": (140, 30), "head": (140, 35), "twin": (270, 65),
          "quad": (540, 130), "lantern-head": (405, 40), "span": (175, 35),
          "star": (1250, 110), "comet": (455, 110), "angel": (1015, 200), "girl": (1085, 220), "bell": (625, 140),
          "tree": (765, 65), "gift": (530, 65), "reindeer": (705, 115), "snowman": (705, 115), "nicholas": (485, 80),
          "church": (330, 50), "carp": (610, 115), "ribbon": (790, 95), "wave": (950, 95), "sheaf": (1085, 100),
          "fountain": (1010, 175), "arc": (930, 180), "trio": (675, 155), "band": (960, 100), "kite": (980, 205),
          "butterfly": (950, 180)}
FIGURES = lamp_types.FIGURES
LIGHTS = {"twin": 2, "quad": 4}
SEEN = 6  # pixels of a part's pictures that may show a face's back: the seams' own (tools/test_street_models.py)


def sizes(d):
    """{type: (its top, its farthest point along +x)} by the document's figures, None where they give none."""
    up = d["luminaire"][2] * 0.6
    return {"crook": (d["crookCrest"] + up, d["crookReach"]), "level": (d["levelTop"] - 0.05 + up, d["levelReach"]),
            "lantern": (d["lanternTop"], None), "park": (d["parkTop"], None), "head": (d["headCrest"] + up, d["headReach"]),
            "twin": (d["twinCrest"][0] + up, None), "quad": (d["quadCrest"][0] + up, None),
            "lantern-head": (d["lanternTop"] - d["lantern"][1][1], None),
            "span": (d["spanHigh"] + d["spanBar"][2] + d["spanBar"][1] / 2, d["spanRim"][0] / 2), **{k: (d[k][1], d[k][2]) for k in FIGURES}}


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    with sync_playwright() as p, street_models.bench(p, "street_lamps") as call:
        dims, parts, inside, one, two, field, night = call("dims"), call("measure"), call("insideOut"), call("digests", 1), call("digests", 2), call("fieldCheck", list(lamp_types.TYPES)), call("nightCheck")
        bridge = call("bridgeCheck")
    fails = []
    if bridge != {"east": [6, 7, 9, 9, 11, 11], "west": [1, 1, 3, 3, 5], "day": 1, "night": 2, "glow": 3,
                  "gone": 0, "repeat": [6, 7, 9, 9, 11, 11], "lights": [2, 2]}:
        fails.append(f"bridge seam, opening, shared mast and lights: {bridge}")
    want = table("street-lamps.md")
    for k in sorted(want.keys() | dims.keys()):
        if want.get(k) != dims.get(k):
            fails.append(f"DIM.{k}: the module has {dims.get(k)}, its document {want.get(k)}")
    size = sizes(want)
    if parts.keys() != BUDGET.keys():
        fails.append(f"parts {sorted(parts)}")
    for key, levels in parts.items():
        top, reach = size[key]
        for lv, most in zip(("near", "far"), BUDGET[key]):
            q = levels[lv]
            if q["triangles"] > most:
                fails.append(f"{key}/{lv}: {q['triangles']} triangles, at most {most}")
            if q["bad"] or q["flipped"] or not q["finite"]:
                fails.append(f"{key}/{lv}: {q['bad']} faces without area, {q['flipped']} turned inside out, finite {q['finite']}")
            slack = 0.02 if lv == "near" else 0.55 if "lantern" in key else 0.45 if key in FIGURES else 0.06   # (the far lantern has no finial)
            if abs(q["max"][1] - top) > slack:
                fails.append(f"{key}/{lv}: {q['max'][1]:.2f} m high, {top:.2f} documented")
            if reach and abs(q["max"][0] - reach) > (0.02 if lv == "near" or key not in FIGURES else 0.35):
                fails.append(f"{key}/{lv}: reaches {q['max'][0]:.2f} m, {reach:.2f} documented")
            foot = -want["socket"] if q["head"] else want[key][0] if key in FIGURES else want["spanHigh"] - want["spanRim"][2] - want["spanBowl"][2] if key == "span" else 0
            if abs(q["min"][1] - foot) > (0.01 if lv == "near" or key not in FIGURES else 0.35):
                fails.append(f"{key}/{lv}: its lowest point at {q['min'][1]:.2f} m, not {foot}")
            if (len(q["lights"]) != LIGHTS.get(key, 1) if key not in FIGURES else len(q["lights"]) < 10) or not q["lit"]:
                fails.append(f"{key}/{lv}: {len(q['lights'])} lights, {q['lit']} shining corners")
            for x, y, z, *_ in q["lights"]:
                if not (q["min"][0] <= x <= q["max"][0] and q["min"][1] < y < q["max"][1] and q["min"][2] - 0.01 <= z <= q["max"][2] + 0.01):
                    fails.append(f"{key}/{lv}: a light at {x:.2f}, {y:.2f}, {z:.2f}, outside the lamp")
        if levels["far"]["triangles"] * 3 > levels["near"]["triangles"]:
            fails.append(f"{key}: the far level is no simpler")
    for key, red in inside.items():
        if red > SEEN:
            fails.append(f"{key}: the back of its faces seen from outside, {red} pixels")
    if one != two:
        fails.append(f"two loads differ: {[k for k in one if one[k] != two.get(k)]}")
    f = field
    if f["mastPaints"] != [["1,2", 0x3F5A4C], ["3,4", 0xA3A8AA]]:
        fails.append(f"the masts' paints by their lamps: {f['mastPaints']}")
    inside_reach = [i * 10 for i in range(200) if i * 10 <= f["reach"] + f["switch"] / 10]
    if sorted(f["xs"]) != inside_reach or f["near"] != sum(1 for x in inside_reach if x < f["switch"]):
        fails.append(f"near {f['near']}, far {f['far']} of {len(inside_reach)} lamps within {f['reach']} m")
    if f["head"] != [[5.2, 208.5, -20]] or f["twin"] != [[6, 209, -40]]:
        fails.append(f"heads at {f['head']} and {f['twin']}: not on their masts' tops")
    if f["sunk"] != [200.9, 208.5, 208.5]:
        fails.append(f"heads on masts 0.9, 7.1 and 8.5 m out of the ground at 200 m: {f['sunk']}")
    if f["counts"] != {"crook/street": 201, "twin/street": 1, "none/same": 1, "park/street": 1} or f["unknown"] is not None:
        fails.append(f"counts {f['counts']}, an unknown type {f['unknown']}")
    if f["still"] != 0 or f["moved"] != 1 or f["gone"] != 0:
        fails.append(f"refills: {f['still']} after 3 m, {f['moved']} after 1000 m; {f['gone']} lamps drawn of a tile that is gone")
    if f["ways"] != [[0, 0, -1], [1, 0, 0]]:
        fails.append(f"arms to north and east point {f['ways']}")
    if any(not a or b != (lamp if lamp in lamp_types.ON_MAST else "lantern-head" if lamp == "lantern" else "head")
           for lamp, a, b in f["types"]):
        fails.append(f"types without a part: {f['types']}")
    up = 200 + want["spanHigh"] + want["spanBar"][2]
    if abs(up + want["spanSag"] - 200 - lamp_wires.ENDS) > 0.005:
        fails.append(f"a wire is drawn tied {up + want['spanSag'] - 200:.2f} m up, and the build looks for a wall at {lamp_wires.ENDS}")
    line = [[1000, up + want["spanSag"], -30], [1000, up, -35], [1000, up, -45], [1000, up + want["spanSag"], -50]]
    if f["hung"] != [[1000, 200, -35], [1000, 200, -45]] or f["loose"] is not None or f["wires"] != 1 or f["unhung"] != [0, False]:
        fails.append(f"two lamps on a wire at {f['hung']}, {f['wires']} wires drawn, {f['unhung']} after their tile; without a wire {f['loose']}")
    if len(f["line"]) != 18 or any(abs(a - b) > 0.011 for a, b in zip(f["line"], [v for i in range(3) for q in line[i:i + 2] for v in q])):
        fails.append(f"the wire runs {f['line']}")
    u, high = f["unseen"], want["spanHigh"] - want["spanRim"][2] - want["spanBowl"][2] / 2
    if (f["unseenByDay"] != [0, 0] or len(u["cast"]) != 1 or u["cast"][0][:3] != [1010, -7, 200] or abs(u["cast"][0][3] - high) > 0.002 or u["cast"][0][4:] != [0xFFB060, 1]
            or (u["drawn"], u["bodies"], u["glow"]) != (1, 0, 0) or f["unseenGone"] != [0, 0]):
        fails.append(f"a lamp left out with its light kept: by day {f['unseenByDay']}, after dark {u}, after its tile {f['unseenGone']}; "
                     f"one light from {high:.3f} m over (1010, -7), no body, no glow")
    if u["counts"].get("light/roadway") != 1 or u["counts"].get("none/gone") != 1:
        fails.append(f"the lamps left out, counted by their rule: {u['counts']}")
    if f["paints"] != [0xa3a8aa, 0x3f5a4c]:
        fails.append(f"paints {[hex(c) for c in f['paints']]}")
    if f["figure"] != [[1002, 200, -3]]:
        fails.append(f"a figure at {f['figure']}, not at its mast's foot")
    n = night
    if abs(n["foot"][0] - 1) > 0.03 or abs(n["foot"][3] / n["foot"][0] + 6) > 0.05 or abs(n["away"] - 0.354) > 0.03 or n["past"] != 0:
        fails.append(f"the light on the street: {n['foot']} at a lamp's foot, {n['away']} its height away, {n['past']} past its edge")
    if n["draws"] != [1, 1, 2]:
        fails.append(f"the light's picture drawn {n['draws']} times")
    if n["off"] != [n["bare"]] * 2 or n["dark"] != n["bare"] or n["behind"] != n["bare"] or n["beamOff"] != n["bare"]:
        fails.append(f"a dark ground without the lamps' code {n['bare']}, with it and the lamps off {n['off']}, with them on away from any {n['dark']}, "
                     f"behind the headlights {n['behind']}, with those off {n['beamOff']}: all should be alike")
    if n["lamp"] < n["bare"] + 60 or n["beam"] < n["bare"] + 40:
        fails.append(f"a dark ground of {n['bare']}: under a lamp {n['lamp']}, in the headlights {n['beam']}")
    print(f"{len(parts)} parts at two levels, {len(want)} documented dimensions, {f['first']['calls']} draw calls for {f['near'] + f['far'] + 2} lamps")
    for x in fails:
        print("FAIL", x)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
