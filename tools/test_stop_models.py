# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops' furniture built in code (#889): python -P -E tools/test_stop_models.py

src/stopModels.js, loaded in the bare page of tools/street_models.py through tools/bench/stop_models.js. Checks: DIM against
the table of docs/research/stop-furniture.md, key by key; every part's size by those figures; its triangles within a
budget, the far level fewer than the near; no face without area, none turned inside out, none whose back is seen from
outside, by pictures of every part; the glass within its part; the glyphs for every stop's name, letter and line of
data/city.stops.json, no name narrowed past reading; a shelter's name by DIM.shelterName, and while that is the size
src/shelters.js letters, as large as there; the records of a made-up tile drawn at the same places as without the switch,
with what is written on them; three materials and no more; a pair of near and far
levels drawing each thing once, the glass with the near one alone.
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

# near, far and glass triangles at most: a part that grows past its budget is a decision, not a slip
BUDGET = {"post": (270, 80, 0), "shelter": (430, 170, 20), "shelter:long": (700, 170, 34), "rail": (190, 60, 4), "bench": (570, 90, 0),
          "bin": (260, 30, 0), "cycle-stand": (90, 20, 0), "bollard": (20, 12, 0), "board": (60, 26, 0), "clock": (520, 175, 0), "machine": (32, 14, 0)}
LONG = {"P.5", "P.6", "P.7"}
COLUMNS = {"P.2": (-0.61, 1.83), "P.3": (-1.83, 1.83), "P.7": (-3.35, 0), "P.12": (-1.83, 1.83)}  # m along the shelter: those its name stands between
TODAYS_NAME, CAPITAL = 0.1875, 0.716  # the em of a shelter's name in src/shelters.js, m, and a capital's share of an em
SEEN = 45       # pixels of a part's pictures (16 or more of 240 x 240) that may show a face's back: the seams' own
NARROWEST = 0.55  # of its width: a stop's name narrowed further is not read


def table():
    text = (ROOT / "docs/research/stop-furniture.md").read_text(encoding="utf-8")
    return {k: json.loads(v) for k, v in ROW.findall(text[text.index("## Dimensions the models use"):])}


def sizes(d):
    """Each part's size (x, y, z) by the document's figures; None where a side is not one of them."""
    head = d["postHeight"]
    rail = {f"rail:{k}{s}": (n * d["railBay"], d["railHeight"], None) for k in ("red-white", "glass", "bars") for s, n in (("", 1), ("-short", 0.5))}
    return {"post:straight": (d["postFoot"][0], head, d["postFoot"][1]), "post:exit": (d["postFoot"][0], head, d["postFoot"][1]),
            "post:island": (None, head, d["postFoot"][0]), **rail, "rail:black": (d["railBay"], None, None),
            "shelter:old": (d["oldShelter"][0] + 0.2, None, None), "bench:concrete": (d["concreteBench"][0], d["concreteBench"][2], d["concreteBench"][1]),
            "bin": (d["bin"][0], d["bin"][2], d["bin"][1]), "cycle-stand": (*d["cycleStand"], None), "bollard": (*d["bollard"], None),
            "clock:pole": (None, d["clockPole"], None), "machine": (None, d["machine"][2], None),
            **{f"shelter:{k}": (7.08 if k in LONG else 4.04, 2.455, None) for k in ("P.1", "P.3", "P.6", "P.7", "P.12")}}


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    stops = json.loads((ROOT / "data/city.stops.json").read_text(encoding="utf-8"))["stops"]
    texts = sorted({t for s in stops for t in (s["name"], s.get("code") or "", *(s.get("lines") or []))} | {"na znamení", "Výstupní", "Exit only"})
    with sync_playwright() as p, street_models.bench(p, "stop_models") as call:
        dims, m, inside, turned, levels, made, glyphs = (call("dims"), call("measure"), call("insideOut"), call("insideOut", 3, "bin"),
                                                         call("levels"), call("madeUp"), call("glyphs", texts))
        names = call("nameRows", sorted({(s["name"], s.get("code") or "") for s in stops}))
        longest = sorted({s["name"] for s in stops}, key=len)[-10:]
        lettered = call("shelterNames", list(COLUMNS), ["H", "Kobylisy", "Královský letohrádek", *longest])
        cost = call("stopCost", "P.3")
    doc, fails = table(), []
    for k in sorted(doc.keys() | dims.keys()):
        if doc.get(k) != dims.get(k):
            fails.append(f"DIM.{k}: the module has {dims.get(k)}, the document {doc.get(k)}")
    for key, want in sizes(doc).items():
        for lv, slack in (("near", 0.015), ("far", 0.05)):
            part = m[key][lv]
            got = [b - a for a, b in zip(part["min"], part["max"])]
            if key.startswith("post") and lv == "far":
                want = (None, want[1], None)  # (no foot plate)
            bad = [f"{g:.3f} for {w:.3f}" for g, w in zip(got, want) if w is not None and abs(g - w) > slack * max(1, w * 0.5)]
            if bad:
                fails.append(f"{key}/{lv}: {', '.join(bad)} m")
    for key, levels_of in m.items():
        kind, _, form = key.partition(":")
        near, far, glass = BUDGET["shelter:long" if form in LONG else kind]
        if kind == "rail" and not form.startswith("glass"):
            glass = 0  # (tubes and bars alone)
        for lv, most in (("near", near), ("far", far)):
            part = levels_of[lv]
            if part["triangles"] > most:
                fails.append(f"{key}/{lv}: {part['triangles']} triangles, at most {most}")
            if part["bad"] or part["flipped"] or not part["finite"]:
                fails.append(f"{key}/{lv}: {part['bad']} faces without area, {part['flipped']} turned inside out, finite {part['finite']}")
            if part["min"][1] < -0.001 and lv == "near":
                fails.append(f"{key}: {-part['min'][1]:.3f} m under the paving")
        if levels_of["far"]["triangles"] >= levels_of["near"]["triangles"]:
            fails.append(f"{key}: the far level is no simpler")
        g = levels_of["glass"]
        if bool(g) != bool(glass):
            fails.append(f"{key}: {'glass nobody expects' if g else 'no glass'}")
        elif g:
            if g["triangles"] > glass:
                fails.append(f"{key}/glass: {g['triangles']} triangles, at most {glass}")
            if any(a < b - 0.02 for a, b in zip(g["min"], levels_of["near"]["min"])) or any(a > b + 0.02 for a, b in zip(g["max"], levels_of["near"]["max"])):
                fails.append(f"{key}: its glass stands out of it")
    for key, red in inside.items():
        if red > SEEN:
            fails.append(f"{key}: the back of its faces seen from outside, {red} pixels")
    if not all(v > SEEN for v in turned.values()):
        fails.append(f"a face turned round is not told: {turned}")
    if levels["wrong"] or not levels["near"] or not levels["far"]:
        fails.append(f"near and far: {levels}")
    # the text
    if glyphs["missing"] or glyphs["blank"] or glyphs["used"] > glyphs["height"]:
        fails.append(f"the glyphs' sheet: {glyphs}")
    for name, rows, k in names:
        if " ".join(rows).split() != name.split() or k < NARROWEST:
            fails.append(f"{name}: set as {rows}, narrowed to {k:.2f}")
    # a shelter's name (#889): between the columns, a capital by DIM.shelterName; while that is the size src/shelters.js
    # letters, each name as high and as long as there (another size is the document's to say)
    as_today = dims["shelterName"] == TODAYS_NAME
    for kind, name, high, long, model_high, model_long, left, right in lettered:
        if left < COLUMNS[kind][0] or right > COLUMNS[kind][1] or name == "H" and abs(model_high - CAPITAL * dims["shelterName"]) > 0.008:
            fails.append(f"{kind} {name}: {model_high:.3f} m high, from {left:.2f} to {right:.2f}; the em is {dims['shelterName']}")
        if as_today and (abs(model_high - high) > 0.008 or abs(model_long - long) > 0.03 * long + 0.01):
            fails.append(f"{kind} {name}: {model_high:.3f} x {model_long:.3f} m, today's shelter {high:.3f} x {long:.3f}")
    capital = next(r for r in lettered if r[1] == "H")
    # the made-up tile: the same things at the same places; and only the clocks more, one of them round its mast
    models = dict(made["models"])
    posts = sorted(models.pop("post:island", []) + models.pop("post:straight", []))
    if posts != sorted(made["today"].pop("post")) or not made["models"].get("post:island") or not made["models"].get("post:straight"):
        fails.append(f"the posts: {posts}, by kind {made['models']}")
    if models.pop("clock", None) != [[40.4, 200, 0, 3.142]] or len(models.pop("clock:pole", [])) != 1:
        fails.append("the clocks: one round the mast beside it, one on its own pole")
    for key in sorted(models.keys() | made["today"].keys()):
        if sorted(models.get(key, [])) != sorted(made["today"].get(key, [])):
            fails.append(f"{key}: today at {made['today'].get(key)}, the models at {models.get(key)}")
    for key, at in made["glass"].items():
        if at != made["models"].get(key):
            fails.append(f"{key}: its glass at {at}")
    said = made["said"]
    if sorted(made["signs"]) != ["S1", "S2"] or said.get("stop:text S1", [])[:1] != ["Kobylisy"] or not {"B", "3", "10", "17"} <= set(said["stop:text S1"]) \
            or not {"Těšnov", "8", "na znamení"} <= set(said.get("stop:text S2", [])):
        fails.append(f"what is written: {said}, the stops known {made['signs']}")
    if len(made["materials"]) != 3:
        fails.append(f"materials: {made['materials']}")
    if cost["models"]["calls"] > 4 or cost["far"]["calls"] > 2:
        fails.append(f"a stop's draw calls: {cost}")
    print(f"{len(m)} parts at two levels, {len(doc)} documented dimensions, {len(texts)} texts, {len(names)} names on posts; "
          f"a capital on a shelter {1000 * capital[4]:.0f} mm, on today's {1000 * capital[2]:.0f} mm; "
          f"a post and a shelter {cost['today']['calls']} draw calls today, {cost['models']['calls']} near, {cost['far']['calls']} far")
    for f in fails:
        print("FAIL", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
