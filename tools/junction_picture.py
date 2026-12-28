# SPDX-License-Identifier: AGPL-3.0-or-later
"""A junction area on the orthophoto (#33): which of today's controllers tools/junction_plan.py takes as one junction, and
what joins them. For deciding how far one controller should reach at a place (data/truth.json `junctionPrograms` `apart`).

    python -P -E tools/junction_picture.py --of j1818205207            # the area that holds a controller of today's
    python -P -E tools/junction_picture.py --at=-740,-2186 --half 110 --name Výtoň --out reports/places/vyton.png
    python -P -E tools/junction_picture.py --of j3395971969 --apart j3395971969,ct5158803084/j6657426219   # try a division

Each area has a colour, each of its controllers a letter. A bar is a stop line (thick a tram's), a thin line the ways past
it, a dashed one a crossing. A red ring is where two of an area's controllers first conflict: without it they were two
junctions. A white line is a way of cars that turn left over the tracks on the full green, the ring where they give way to a
tram. Under the picture: the controllers of each area
and its stages. The image is tools/place_picture.py's (IPR Praha, CC BY 4.0), cached beside the picture in
reports/places/; a picture is looked at, never committed.
"""
import argparse
import os
import sys
import textwrap
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import junction_plan as jp  # noqa: E402
from place_picture import W, ortho, to_px  # noqa: E402

COLOURS = [(255, 225, 0), (0, 215, 255), (255, 120, 235), (120, 255, 90), (255, 160, 40), (170, 150, 255)]
RED, WHITE, BLACK = (255, 40, 40), (255, 255, 255), (0, 0, 0)
ROW = 21


def meeting(A, B):
    """Where two groups first meet: [x, y], the least way from both stop lines."""
    best = None
    near = jp.NEAR[tuple(sorted((A["kind"], B["kind"])))]
    for a in A["paths"]:
        for b in B["paths"]:
            hit = jp.meet(a, b, near, "walk" in (A["kind"], B["kind"]))
            if hit is not None:
                i, j = jp.first(a, b, hit)
                if best is None or a[i, 2] + b[j, 2] < best[0]:
                    best = a[i, 2] + b[j, 2], (a[i, :2] + b[j, :2]) / 2
    return best and best[1]


def draw(image, plans, groups, pairs, x0, y0, half, title):
    """The areas in the window drawn on `image` (W px a side): (the picture with its legend, the areas' names in order)."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font, bold, big = (ImageFont.truetype(n, s) for n, s in (("arial.ttf", 15), ("arialbd.ttf", 22), ("arialbd.ttf", 24)))
    except OSError:
        font = bold = big = ImageFont.load_default()
    P = to_px(x0, y0, half)
    k = W / (2 * half)
    inside = lambda g: any(abs(q[0, 0] - x0) < half and abs(q[0, 1] - y0) < half for q in g["paths"])  # noqa: E731
    seen = [p for p in plans if any(g["id"] in groups and inside(groups[g["id"]]) for g in p["groups"])]
    middle = {p["ctl"]: np.mean([groups[g["id"]]["paths"][0][0, :2] for g in p["groups"] if g["id"] in groups and groups[g["id"]]["paths"]], axis=0)
              for p in seen}
    seen.sort(key=lambda p: float(np.hypot(*(middle[p["ctl"]] - (x0, y0)))))
    im = image.copy()
    d = ImageDraw.Draw(im, "RGBA")
    letters, rows, labels = iter([*"ABCDEFGHIJKLMNOPQRSTUVWXYZ", *(f"A{c}" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")]), [], []
    for n, p in enumerate(seen):
        col = COLOURS[n % len(COLOURS)]
        by = defaultdict(list)
        for g in p["groups"]:
            G = groups.get(g["id"])
            if not G or not G["paths"]:
                continue
            by[G["ctl"]].append(G)
            for q in G["paths"]:
                pts = [P(*v) for v in q[:, :2]]
                if G["kind"] == "walk":
                    for i in range(0, len(pts) - 2, 4):
                        d.line(pts[i:i + 3], fill=col + (255,), width=3)
                else:
                    d.line(pts, fill=col + (110,), width=2)
            if G["kind"] != "walk":
                for x, y, _, hx, hy in {tuple(np.round(q[0], 1)) for q in G["paths"]}:
                    r = 1.7 if G["kind"] == "tram" else 1.4
                    ends = [P(x - r * hy, y + r * hx), P(x + r * hy, y - r * hx)]
                    d.line(ends, fill=BLACK + (255,), width=11 if G["kind"] == "tram" else 7)
                    d.line(ends, fill=col + (255,), width=7 if G["kind"] == "tram" else 3)
        text = []
        for c in sorted(by):
            a = next(letters)
            labels.append((P(*np.mean([q[0, :2] for G in by[c] for q in G["paths"][:1]], axis=0)), a, col))
            kinds = Counter(G["kind"] for G in by[c])
            text.append(f"{a} {c} ({', '.join(f'{v} {x}' for x, v in sorted(kinds.items()))})")
        rows += [(None if i else col, t) for i, t in enumerate(textwrap.wrap(
            f"{p['ctl']}: {len(p['stages'])} stage{'s' * (len(p['stages']) != 1)}, {p['cycle']} s.  " + ";  ".join(text), 165))]
        ids = {g["id"] for g in p["groups"]}
        for a, b, *_ in p["left"]:
            if a in groups and b in groups and groups[b]["kind"] == "tram":
                for q in groups[a]["paths"]:
                    if jp.bend(q) > jp.TURN and any(jp.meet(q, t, jp.NEAR["car", "tram"]) is not None for t in groups[b]["paths"]):
                        pts = [P(*v) for v in q[:, :2]]
                        d.line(pts, fill=BLACK + (255,), width=6)
                        d.line(pts, fill=WHITE + (255,), width=3)
        for (a, b), v in pairs.items():
            joins = v["ig"] and groups[a]["ctl"] != groups[b]["ctl"]
            if a in ids and b in ids and (joins or not v["ig"] and "tram" in (groups[a]["kind"], groups[b]["kind"])):
                m = meeting(groups[a], groups[b])
                if m is not None:
                    x, y = P(*m)
                    d.ellipse((x - 8, y - 8, x + 8, y + 8), outline=(RED if joins else WHITE) + (255,), width=3)
    for (x, y), a, col in labels:
        w = 13 * len(a)
        d.rectangle((x - w, y - 14, x + w, y + 14), fill=BLACK + (215,), outline=col + (255,), width=2)
        d.text((x, y), a, fill=col + (255,), font=bold, anchor="mm")
    d.rectangle((0, 0, 24 + 14 * len(title), 38), fill=WHITE + (225,))
    d.text((10, 6), title, fill=BLACK, font=big)
    d.line([(20, W - 24), (20 + 20 * k, W - 24)], fill=WHITE + (255,), width=5)
    d.text((24, W - 50), "20 m", fill=WHITE, font=bold)
    out = Image.new("RGB", (W, W + ROW * len(rows) + 10), WHITE)
    out.paste(im, (0, 0))
    e = ImageDraw.Draw(out)
    for i, (col, t) in enumerate(rows):
        y = W + 6 + ROW * i
        if col:
            e.rectangle((8, y + 2, 28, y + 16), fill=col, outline=BLACK)
        e.text((36, y), t, fill=BLACK, font=font)
    return out, [p["ctl"] for p in seen]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--of", help="a controller of today's: the area that holds it")
    ap.add_argument("--at", help="x,y in the city frame (write --at=-740,-2186)")
    ap.add_argument("--half", type=float, help="m from the middle to the picture's edge (else the area's reach and 15 m)")
    ap.add_argument("--apart", help="a division to try: controllers, by commas, the parts by a slash")
    ap.add_argument("--name", help="the picture's title")
    ap.add_argument("--out", help="the picture (else reports/places/junction-NAME.png)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    facts = jp.programs()
    if a.apart:
        facts = [*facts, {"id": "tried", "apart": [part.split(",") for part in a.apart.split("/")]}]
    plans, groups, pairs = jp.city(log=lambda *x: None, facts=facts)
    reach = 80.0
    if a.of:
        p = next((p for p in plans if a.of in p["of"]), None)
        if p is None:
            sys.exit(f"no area holds {a.of}")
        q = np.array([v[0, :2] for g in p["groups"] if g["id"] in groups for v in groups[g["id"]]["paths"]])
        x0, y0 = (q.min(0) + q.max(0)) / 2
        reach = float(np.ptp(q, axis=0).max()) / 2 + 15
    if a.at:
        x0, y0 = map(float, a.at.split(","))
    elif not a.of:
        sys.exit("--of or --at")
    name = a.name or a.of or f"({x0:.0f}, {y0:.0f})"
    folder = os.path.join(jp.ROOT, "reports", "places")
    out = a.out or os.path.join(folder, f"junction-{''.join(c if c.isalnum() else '-' for c in name)}.png")
    os.makedirs(folder, exist_ok=True)
    half = round(a.half or max(reach, 40))
    im, names = draw(ortho(x0, y0, half, os.path.join(folder, f"junction-{x0:.0f}_{y0:.0f}_{half}-ortho.png")), plans, groups, pairs, x0, y0, half, name)
    im.save(out)
    print(f"{out}: {', '.join(names)}")
    for p in plans:
        if p.get("across") and p["ctl"] in names:
            print(f"{p['ctl']}: {len(p['across'])} conflicts over the line, the nearest {min(max(m, n) for *_, m, n in p['across']):.0f} m past a stop line")


if __name__ == "__main__":
    main()
