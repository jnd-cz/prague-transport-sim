# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street's models built in code (#1234): python -P -E tools/test_street_models.py

The supports (src/supportModels.js) and the signal heads (src/signalModels.js), loaded in a bare page by
tools/street_models.py. Checks: the modules' DIM against the tables of docs/research/overhead-supports.md and
signal-heads.md, key by key; every part's size by those figures; its triangles within a budget, the far level fewer than
the near; no face without area, none whose winding goes against its normal, no number that is not finite; the lamps lit by
each aspect against the decree's; what src/tileOverhead.js builds from made-up records with the models and without them;
a pair of near and far meshes of src/nearbatch.js drawing each instance exactly once; no face's back seen from outside,
by pictures of every part; the gate's mitres, the stay's foot at its eye, a rosette flat on its wall.
"""
import faulthandler
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_models  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\| `(\w+)` \| `([^`]+)` \|", re.M)

# near and far triangles at most: a part that grows past its budget is a decision, not a slip
BUDGET = {"mast": (190, 65), "arm": (60, 10), "rope-end": (65, 0), "rosette": (120, 10), "lamp": (80, 25), "gate": (490, 130), "gate:twin": (1000, 300), "pull-off": (45, 15), "section": (150, 15), "seat": (40, 0), "diamond": (70, 18), "cable": (22, 10), "bead": (24, 0), "arrester": (115, 15),
          "car": (185, 75), "walk": (130, 55), "cycle": (185, 75), "tram": (125, 70), "call": (35, 25), "p-plate": (30, 25),
          "button": (15, 10), "lock": (16, 10), "post": (55, 35)}
SEEN = 6  # pixels of a part's pictures (8 of 240 x 240 or more) that may show a face's back: the seams' own
# the decree's drawings, S 15a-g
LIT = {"stop": "LR", "straight": "BM", "left": "BL", "right": "BR", "straight-right": "BMR", "straight-left": "BLM", "left-right": "BLR"}


def table(name):
    text = (ROOT / "docs/research" / name).read_text(encoding="utf-8")
    text = text[text.index("## Dimensions the models use"):]
    return {k: json.loads(v) for k, v in ROW.findall(text)}


def sizes(d, s):
    """Each part's size (x, y, z) by the documents' figures; None where a side is not one of them."""
    H, col = d["mastHeight"], 2 * d["collarOver"]
    head = lambda c, n: (c["w"], n * c["pitch"] + c["caps"], None)  # noqa: E731
    return {
        "supports": {
            "mast:three-step": (d["threeStep"][0][0] + col, H, None), "mast:three-step-light": (d["threeStepLight"][0][0] + col, H, None),
            "mast:two-step": (d["twoStep"][0][0] + col, H, None), "mast:octagon": (d["octagon"][0], H, d["octagon"][0]),
            "mast:heb": (d["heb"][1], H + d["heb"][1] / 2, d["heb"][0]), "rosette": (None, d["rosette"][1], d["rosette"][0]),
            "gate:arch": (None, d["archHeight"] + d["archTube"] / 2, None),
            "section": (d["runners"], None, None), "diamond": (None, None, d["diamond"] * 2 ** 0.5), "cable": (1.0, d["cable"], d["cable"]),
            "gate:twin": (None, d["archHeight"] + d["archTube"] / 2, None),
            "gate:portal": (None, d["portalHeight"] + d["portalTube"] / 2, None)},
        "signals": {
            "car:200:3": head(s["car200"], 3), "car:200:1": head(s["car200"], 1), "car:300:3": head(s["car300"], 3),
            "walk:200:2": head(s["car200"], 2), "cycle:100:3": head(s["cycle100"], 3),
            "tram:old": (*s["boardOld"], None), "tram:new": (*s["boardNew"], None), "call": (*s["tramFace"], None),
            "p-plate": (*s["pPlate"], None), "button": (*s["button"][:2], None), "lock": (*s["lock"][:2], None),
            "post": (s["post"][0][0], s["post"][1][1], s["post"][0][0])}}


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    with sync_playwright() as p, street_models.bench(p) as call:
        dims, m, aspects, tiles, split, inside, joints, ropes, sunk = (call(f) for f in ("dims", "measure", "litAspects", "madeUp", "splitCheck", "insideOut", "joints", "ropes", "sunkMasts"))
    docs = {"supports": table("overhead-supports.md"), "signals": table("signal-heads.md")}
    fails = []
    for group, want in docs.items():
        for k in sorted(want.keys() | dims[group].keys()):
            if want.get(k) != dims[group].get(k):
                fails.append(f"{group} DIM.{k}: the module has {dims[group].get(k)}, its document {want.get(k)}")
    for group, parts in sizes(docs["supports"], docs["signals"]).items():
        for key, want in parts.items():
            for lv, slack in (("near", 0.012), ("far", 0.06)):
                if (key, lv) in (("rosette", "far"), ("section", "far")):
                    continue  # (a square of the star's area; the insulator's body alone)
                p = m[group][key][lv]
                got = [b - a for a, b in zip(p["min"], p["max"])]
                # (a round part of few sides is narrower across its flats, and the far level has no sleeve at the foot)
                bad = [f"{g:.3f} for {w:.3f}" for g, w in zip(got, want) if w is not None and abs(g - w) > slack * max(1, w * 0.5)]
                if bad:
                    fails.append(f"{key}/{lv}: {', '.join(bad)} m")
    for group in ("supports", "signals"):
        for key, levels in m[group].items():
            for lv, most in zip(("near", "far"), BUDGET.get(key) or BUDGET[key.split(":")[0]]):
                p = levels[lv]
                if p is None:
                    if most:
                        fails.append(f"{key}/{lv}: no geometry")
                    continue
                if p["triangles"] > most:
                    fails.append(f"{key}/{lv}: {p['triangles']} triangles, at most {most}")
                if p["bad"] or p["flipped"] or not p["finite"]:
                    fails.append(f"{key}/{lv}: {p['bad']} faces without area, {p['flipped']} turned inside out, finite {p['finite']}")
            if levels["far"] and levels["far"]["triangles"] >= levels["near"]["triangles"]:
                fails.append(f"{key}: the far level is no simpler")
    for key, p in m["lamps"].items():
        if p["bad"] or p["flipped"] or not p["finite"]:
            fails.append(f"lamp {key}: {p}")
    if aspects["tram"] != LIT:
        fails.append(f"the four lamps: {aspects['tram']}")
    if aspects["car"] != {"red": ["red"], "redamber": ["amber", "red"], "amber": ["amber"], "green": ["green"], "dark": []}:
        fails.append(f"the car's lamps: {aspects['car']}")
    if aspects["hidden"] != 0:
        fails.append(f"a head without a height is drawn {aspects['hidden']} m large")
    for name, t in tiles.items():
        # (the models change what a support looks like, never which ones are drawn)
        if t["today"] != t["models"]:
            fails.append(f"{name}: today {t['today']}, with the models {t['models']}")
        if not t["armOver"] or any(not 0.2 < v < 0.5 for v in t["armOver"]):
            if "arm" in name or name == "centre":
                fails.append(f"{name}: arms {t['armOver']} m over the wire")
        if any(v > 1 for v in t["off"]) or ("wall" in name) != bool(t["off"]):
            fails.append(f"{name}: rosettes {t['off']} degrees off the track's square")
        if any(v < 8.49 for v in t["heights"]) or t["heights"] and name in ("portal", "arch", "twin"):
            fails.append(f"{name}: masts {t['heights']} m")
    for key, red in inside.items():
        if red > SEEN:
            fails.append(f"{key}: the back of its faces seen from outside, {red} pixels")
    if joints["gate"] > 0.001 or joints["eye"] > 0.001:
        fails.append(f"joints: {joints}")
    # (nothing that holds the wire ends in the air: staggered masts, a tight curve on a grade, two tracks not level, #1234)
    for name, spans, bent in (("plain", 10, 0), ("models", 6, 0), ("astray", 2, 1)):
        r = ropes[name]
        if r["loose"] or r["bent"] != bent or r["spans"] != spans:
            fails.append(f"ropes, {name}: {len(r['loose'])} of {r['ends']} ends hold nothing, {r['loose'][:3]}; {r['bent']} bent, {r['spans']} spans")
    # (0.30 m over each wire; a higher wire between two takes the rope closer; beside a mast a hanger; a rope over 4.5 m)
    if ropes["heights"] != [[5.64, 5.64], [5.64, 5.64, 5.64], [6.29], [4.94]]:
        fails.append(f"the ropes' heights over their wires: {ropes['heights']}")
    if ropes["random"]["sag"] < -1e-6 or ropes["random"]["over"] < 0.119:
        fails.append(f"20,000 ropes at random: bent downwards by up to {-ropes['random']['sag']} m, {ropes['random']['over']} m over a wire at least")
    # (a mast on ground high over the track stands out of it as far as its rope asks, whole masts to 2 m over the rail: #1234)
    for s, plain, top, foot in zip(sunk, (7.14, 5.24, 4.64, 4.14, 2.84, 0.9, 1.4), (8.5, 8.5, 6.72, 4.31, 2.84, 0.9, 1.4), (0, 0, -1.78, -4.19, -5.66, -7.6, -7.1)):
        if max(abs(s["plain"] - plain), abs(s["models"][0] - top), abs(s["models"][1] - foot)) > 0.02 or s["sunk"] != (s["d"] > 2.1):
            fails.append(f"a mast on ground {s['d']} m over the rail: {s}")
    if split["wrong"] or not split["near"] or not split["far"]:
        fails.append(f"near and far: {split}")
    print(f"{sum(len(m[g]) for g in ('supports', 'signals'))} parts at two levels, {len(m['lamps'])} lamps, "
          f"{sum(len(v) for v in docs.values())} documented dimensions, {len(tiles)} made-up places")
    for f in fails:
        print("FAIL", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
