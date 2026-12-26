# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track beds' colour and lines on the city's orthophoto, by style: what tools/track_textures.py's colours are set by (#1407).

    python -P -E tools/track_colours.py                 # the local tiles only (tools/lane_marks.py Photo), nothing is fetched
    python -P -E tools/track_colours.py --out reports/1407/colours.json

Every STEP m of every edge the bed between the rails is read (data/city.graph.json, data/city.styles.json), out of deep shade.
**Colour** is red / blue in linear light, against the asphalt beds' within NEAR m: the photograph's own warm cast, and a
flight's or a street's light, fall out. **Lines**: the light across the track against the bed's middle, the median of all
places, and how often a place is darker there than DARK of what is round it.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
import lane_marks  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STEP, NEAR = 3.0, 200.0
SHADE = 0.10  # linear light: darker is a tree's or a house's shade
DARK = 0.88
ACROSS = np.arange(-1.5, 1.501, 0.05)
INNER = np.abs(ACROSS) < 0.55
ALONG = np.linspace(-0.6, 0.6, 9)


def linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def patch(photo, p, acc, s):
    """The linear colour round a track's point s m along it: ALONG x ACROSS x 3; None where no tile is or the track ends."""
    q = np.c_[np.interp(s + ALONG, acc, p[:, 0]), np.interp(s + ALONG, acc, p[:, 1])]
    d = q[-1] - q[0]
    if np.hypot(*d) < 0.3:
        return None, None
    n = np.array([-d[1], d[0]]) / np.hypot(*d)
    c = photo.at(q[:, None, 0] + ACROSS * n[0], q[:, None, 1] + ACROSS * n[1])
    return None if c is None else linear(np.asarray(c, float) / 255), q[len(q) // 2]


def read(photo, graph, styles):
    """[(style, why, x, y, red / blue, the light across), ...]"""
    out = []
    for e, runs in enumerate(styles):
        if not any(r[2] in ("setts", "embedded", "panels") for r in runs or []):
            continue
        p = np.cumsum(np.array(graph["edges"]["xy"][e], float).reshape(-1, 2), 0) / 1000
        acc = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        for a, b, style, why in runs:
            if style not in ("setts", "embedded", "panels"):
                continue
            for s in np.arange(a + 1, b, STEP):
                c, at = patch(photo, p, acc, s)
                if c is None:
                    continue
                bed = c[:, INNER].mean((0, 1))
                if bed.mean() > SHADE:
                    out.append((style, why, *at, bed[0] / bed[2], np.median(c.mean(-1), 0)))
    return out


def against_asphalt(rows, least=8):
    """{(style, why): [red / blue against the asphalt beds' median within NEAR m, ...]}"""
    grey = [r for r in rows if r[0] == "embedded"]
    tree, rb = cKDTree([r[2:4] for r in grey]), np.array([r[4] for r in grey])
    out = {}
    for r in rows:
        near = tree.query_ball_point(r[2:4], NEAR)
        if r[0] != "embedded" and len(near) >= least:
            out.setdefault((r[0], r[1]), []).append(r[4] / np.median(rb[near]))
    return out


def lines(rows):
    """{style: (places, the median light across, the share of places dark there)}, the light against the bed's middle."""
    out = {}
    for style in sorted({r[0] for r in rows}):
        a = np.array([r[5] / np.median(r[5][INNER]) for r in rows if r[0] == style])
        around = np.array([np.convolve(np.pad(r, 5, "edge"), np.ones(11) / 11, "valid") for r in a])
        out[style] = (len(a), np.median(a, 0), (a < DARK * around).mean(0))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    graph, styles = (json.loads((ROOT / "data" / f"city.{n}.json").read_text(encoding="utf-8")) for n in ("graph", "styles"))
    rows = read(lane_marks.Photo(fetch=False), graph, styles["styles"])
    if not rows:
        raise SystemExit("track_colours: no local orthophoto tile under a track")
    told = {"places": len(rows), "colour": {}, "lines": {}}
    print("| Bed | Why | Places | red / blue against asphalt: 25 %, middle, 75 % |\n|---|---|---:|---|")
    for (style, why), v in sorted(against_asphalt(rows).items(), key=str):
        q = [round(float(x), 3) for x in np.percentile(v, (25, 50, 75))]
        told["colour"][f"{style} {why}"] = [len(v), *q]
        print(f"| {style} | {why} | {len(v)} | {q[0]:.2f}, **{q[1]:.2f}**, {q[2]:.2f} |")
    print("\n| m from the middle | " + " | ".join(f"{d:+.1f}" for d in ACROSS[::2]) + " |\n|---|" + "---:|" * len(ACROSS[::2]))
    for style, (n, light, dark) in lines(rows).items():
        told["lines"][style] = {"places": n, "light": light.round(3).tolist(), "dark": dark.round(3).tolist()}
        print(f"| {style} ({n}): light | " + " | ".join(f"{v:.2f}" for v in light[::2]) + " |")
        print("| darker than its surroundings, % | " + " | ".join(f"{100 * v:.0f}" for v in dark[::2]) + " |")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with replacing(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(told, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
