# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track beds' surface detail, drawn from parameters: one small sheet for asphalt, setts, panels, grass and ballast (#1407).

    python -P -E tools/track_textures.py                 # assets/track/bed.webp and bed.json
    python -P -E tools/track_textures.py --check         # the committed sheet is what the parameters give
    python -P -E tools/track_textures.py --preview reports/1407/bed.png    # each layer in its style's colour, the rails' place marked
    python -P -E tools/track_textures.py --sizes         # what other sizes and qualities would weigh

**The frame is the track's**, not the world's: u runs across the track (ACROSS m, the track's line in the middle), v along
it (each layer's own period, `along`). So a layer may hold what lies at a fixed place of a track: the seal beside each rail,
the setts' course along it, a panel's joints, the sleepers. src/trackSurface.js gives each bed vertex its (d, s) m.

**A layer is detail, not colour** (docs/research/ipr-katalog/surface-textures.md, "Applying them"): `lum`, a linear factor on
the bed's own colour with a mean of 1, so that far off, where the mipmaps average it, the bed is the colour it is today. The
page makes the surface's slopes from the same picture (`relief`: the m that a factor of 1 stands over 0): what lies low, a
joint or a seal, is dark. A height of its own beside it weighed as much again and showed nothing more. Nothing is taken
from a photo: the numbers below are measured on or read in the sources named beside them, the drawing is ours (AGPL-3.0,
as the code).

**The sheet:** grey, SIZE px wide, a layer under the other in LAYERS' order. `lum` is stored as factor / 2, so 0.5 is no
change and a factor over 2 is cut.
"""
import argparse
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/track"
SIZE = 512          # px: a layer's side, 7 mm a texel across the track
QUALITY = 35        # WebP's, lossy
MOST_BYTES = 160_000  # the sheet's limit: it is fetched with the first tiles (small first downloads matter)
ACROSS = 3.6        # m: a layer across the track, past the middle between two tracks (their lines 3.0-3.6 m apart)
RAIL = 0.72         # m: a rail's middle from the track's line (src/cityRails.js HALF)
STRIP = 0.0713      # m: half the drawn rail strip (src/railStrip.js WIDE / 2)
SEED = 1407

# Each layer: `along` m (its period along the track), `relief` m (see above) and its drawing's numbers. Where they are from:
# - asphalt: IPR's tram standard p. 14 (Spálená): it runs to the rail with no seal seen; seams about 5 cm wide, 0.6 of the
#   bed's light, one 0.19 m off the track's middle and one outside each rail (there 1.05 m, at the bed's edge: here
#   inside the narrowest beds);
# - setts: the same, p. 16 (P012, old large setts): rows across at 0.20 m, four stones to a row, a course along both sides of
#   each rail, the filler beside the head 30-50 mm, the stones' light spread by 0.21 of its mean;
# - panels: IPR's orthophoto of April 2026 at Radlická, Revoluční, Seifertova and Chodovská: joints 6.00 m apart (+- 0.03),
#   panels 2.4 m wide (+- 0.1), a joint's darkness that of a black line 13-20 mm wide;
# - grass: darker over the last 10 cm to the rail (p. 17); ballast: surface-textures.md 10 (sleepers at 0.66 m, 0.15 m bare).
LAYERS = {
    "embedded": {"along": 4.0, "relief": 0.004, "grain": 0.07, "patches": 0.02, "seams": (0.19, 1.3, -1.3), "seam_wide": 0.045,
                 "seam_lum": 0.6, "dust": 0.06},
    "setts": {"along": 4.0, "relief": 0.012, "pitch": 0.20, "length": (0.20, 0.32), "course": 0.155, "fill": 0.035, "gap": 0.022,
              "round": 0.03, "tint": 0.21, "joint_lum": 0.45, "grain": 0.07},
    "panels": {"along": 6.0, "relief": 0.006, "length": 6.0, "joint_wide": 0.018, "joint_lum": 0.4, "seal": 0.02,
               "seal_lum": 0.5, "side": 1.2, "slab_tint": 0.04, "grain": 0.05, "patches": 0.012, "stain": 0.12},
    "grass": {"along": 4.0, "relief": 0.03, "blades": 0.20, "clumps": 0.14, "bare": 0.3},
    "ballast": {"along": 3.96, "relief": 0.03, "stone": 0.05, "tint": 0.22, "joint_lum": 0.35, "sleepers": 0.66,
                "sleeper_wide": 0.15, "sleeper_half": 1.2, "sleeper_lum": 1.45},
}


def noise(rng, shape, lo, hi, px):
    """Periodic noise, mean 0 and deviation 1, of features between `lo` and `hi` m: white noise through a band of its
    spectrum. `px`: (m a texel down, m a texel across)."""
    f = np.fft.rfft2(rng.standard_normal(shape))
    fy = np.fft.fftfreq(shape[0], px[0])[:, None]
    fx = np.fft.rfftfreq(shape[1], px[1])[None, :]
    k = np.hypot(fx, fy)
    band = np.exp(-(k * lo) ** 2) - np.exp(-(k * hi) ** 2)
    out = np.fft.irfft2(f * np.clip(band, 0, None), shape)
    return (out - out.mean()) / (out.std() or 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grid(n, along):
    """(d, s, px): each texel's metres across the track (+ = the left as v runs) and along it."""
    d = ((np.arange(n) + 0.5) / n - 0.5) * ACROSS
    s = (np.arange(n) + 0.5) / n * along
    return np.broadcast_to(d, (n, n)), np.broadcast_to(s[:, None], (n, n)), (along / n, ACROSS / n)


def band(x, at, wide, px):
    """1 within `wide` m round `at`, its edges a texel soft."""
    return 1 - smooth(wide / 2 - px / 2, wide / 2 + px, np.abs(x - at))


def beside_rail(d, wide, px):
    """1 on the seal's `wide` m on both sides of each drawn rail strip (and under it)."""
    return band(np.abs(d), RAIL, 2 * (STRIP + wide), px)


def embedded(rng, n, p):
    """Rolled asphalt up to the rails: fine grain, faint patches, the seams of its laying, a little dust by the rails."""
    d, _, px = grid(n, p["along"])
    fine, wide = noise(rng, (n, n), 0.02, 0.06, px), noise(rng, (n, n), 0.25, 0.9, px)
    lum = 1 + p["grain"] * fine + p["patches"] * wide
    wander = 0.004 * noise(rng, (n, n), 0.8, 2.5, px)[:, :1]
    worn = np.clip(0.85 + 0.15 * noise(rng, (n, n), 0.4, 1.5, px)[:, 1:2], 0, 1)
    seam = np.max([band(d + wander, at, p["seam_wide"], px[1]) for at in p["seams"]], axis=0) * worn
    dust = np.exp(-np.maximum(0, np.abs(np.abs(d) - RAIL) - STRIP) / 0.08)
    return lum * (1 - (1 - p["seam_lum"]) * seam) * (1 - p["dust"] * dust * (1 + 0.5 * wide))


def stones_row(rng, a, b, lengths):
    """Cuts from a to b m into stones of `lengths` (least, most), scaled to end at b."""
    out, x = [], a
    while x < b - lengths[0] / 2:
        out.append(rng.uniform(*lengths))
        x += out[-1]
    k = (b - a) / sum(out)
    cuts = a + np.concatenate([[0], np.cumsum(out) * k])
    return list(zip(cuts[:-1], cuts[1:]))


def setts(rng, n, p):
    """Large granite setts: a course along both sides of each rail, rows across the track between them, the filler by the rail."""
    d, s, px = grid(n, p["along"])
    a, c = RAIL - STRIP - 0.012, RAIL + STRIP + p["fill"]  # (the stones' ends: by the lip, by the filler outside the head)
    stones = []  # (middle and half size, along and across, m)
    for r in range(round(p["along"] / p["pitch"])):
        mid = (r + 0.5) * p["pitch"]
        for span in ((-ACROSS / 2, -c - p["course"]), (-a + p["course"], a - p["course"]), (c + p["course"], ACROSS / 2)):
            stones += [(mid + rng.uniform(-0.006, 0.006), p["pitch"] / 2 * rng.uniform(0.93, 1.03), (x0 + x1) / 2, (x1 - x0) / 2)
                       for x0, x1 in stones_row(rng, *span, p["length"])]
    for at in (-c - p["course"] / 2, -a + p["course"] / 2, a - p["course"] / 2, c + p["course"] / 2):
        shift = rng.uniform(0, 0.2)
        stones += [((y0 + y1) / 2 + shift, (y1 - y0) / 2, at + rng.uniform(-0.004, 0.004), p["course"] / 2)
                   for y0, y1 in stones_row(rng, 0, p["along"], p["length"])]
    inside = np.full((n, n), -1.0)   # m from the stone's edge inwards (under 0: the joint)
    tint = np.ones((n, n))
    wobble = 0.004 * noise(rng, (n, n), 0.03, 0.12, px)
    for cs, hs, cd, hd in stones:
        hs, hd = hs - p["gap"] / 2 * rng.uniform(0.7, 1.3), hd - p["gap"] / 2 * rng.uniform(0.7, 1.3)
        ii = np.arange(math.floor((cs - hs - 0.03) / px[0]), math.ceil((cs + hs + 0.03) / px[0]))
        jj = np.arange(max(0, math.floor((cd - hd - 0.03 + ACROSS / 2) / px[1])), min(n, math.ceil((cd + hd + 0.03 + ACROSS / 2) / px[1])))
        at = np.ix_(ii % n, jj)
        y, x = np.abs((ii + 0.5) * px[0] - cs)[:, None], np.abs(d[at] - cd)
        qx, qy = x - hd + p["round"], y - hs + p["round"]
        sd = p["round"] - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0) + wobble[at]
        better = sd > inside[at]
        inside[at] = np.where(better, sd, inside[at])
        tint[at] = np.where(better & (sd > 0), 1 + p["tint"] * float(np.clip(rng.standard_normal(), -2, 1.8)), tint[at])
    on = smooth(-0.004, 0.008, inside)
    dome = np.sqrt(np.clip(inside / 0.05, 0, 1))
    grain = noise(rng, (n, n), 0.012, 0.05, px)
    lum = p["joint_lum"] * (1 - on) + on * tint * (0.86 + 0.16 * dome) * (1 + p["grain"] * grain)
    return lum


def panels(rng, n, p):
    """Large concrete panels: a joint across every `length` m, the rails in their troughs, the outer panels' edge."""
    d, s, px = grid(n, p["along"])
    fine, wide = noise(rng, (n, n), 0.012, 0.05, px), noise(rng, (n, n), 0.3, 1.2, px)
    k = np.floor(s / p["length"]).astype(int) % round(p["along"] / p["length"])
    slab = np.where(np.abs(d) < RAIL, 0, np.where(d > 0, 1, 2))
    shade = 1 + p["slab_tint"] * rng.uniform(-1, 1, (round(p["along"] / p["length"]), 3))
    across = band((s + p["length"] / 2) % p["length"], p["length"] / 2, p["joint_wide"], px[0])
    side = band(np.abs(d), p["side"], p["joint_wide"], px[1])
    seal = beside_rail(d, p["seal"], px[1])
    # (dirt gathers along the rails and the joints)
    dirt = np.exp(-np.maximum(0, np.abs(np.abs(d) - RAIL) - STRIP) / 0.10) * (0.8 + 0.12 * wide)
    lum = shade[k, slab] * (1 + p["grain"] * fine + p["patches"] * wide) * (1 - p["stain"] * np.clip(dirt, 0, 1.4))
    joint = np.maximum(across, side)
    lum = lum * (1 - (1 - p["joint_lum"]) * joint) * (1 - (1 - p["seal_lum"]) * seal)
    return lum


def grass(rng, n, p):
    """A mown lawn: blades, clumps, thinner beside the rails."""
    d, _, px = grid(n, p["along"])
    blades = noise(rng, (n, n), 0.02, 0.06, px)
    clumps = noise(rng, (n, n), 0.08, 0.35, px)
    by = np.exp(-np.maximum(0, np.abs(np.abs(d) - RAIL) - STRIP) / 0.05)
    return (1 + p["blades"] * blades + p["clumps"] * clumps) * (1 - p["bare"] * by)


def ballast(rng, n, p):
    """Crushed stone between the sleepers, their tops bare."""
    d, s, px = grid(n, p["along"])
    count = int(p["along"] * ACROSS / p["stone"] ** 2)
    pts = rng.uniform(0, 1, (count, 2)) * [p["along"], ACROSS]
    tree = cKDTree(pts, boxsize=[p["along"], ACROSS])
    (r1, r2), idx = (lambda q: (q[0].T, q[1]))(tree.query(np.c_[s.ravel(), (d + ACROSS / 2).ravel()], k=2))
    gap = (r2 - r1).reshape(n, n)
    first = idx[:, 0].reshape(n, n)
    on = smooth(0.0, 0.014, gap)
    # (a stone's face tilts: its own plane of light, and a tint)
    face = rng.uniform(-1, 1, (count, 2))
    centre = pts[first]
    ds = (s - centre[..., 0] + p["along"] / 2) % p["along"] - p["along"] / 2
    dd = (d + ACROSS / 2 - centre[..., 1] + ACROSS / 2) % ACROSS - ACROSS / 2
    tilt = (ds * face[first, 0] + dd * face[first, 1]) / p["stone"]
    tint = 1 + p["tint"] * rng.uniform(-1, 1, count)[first]
    lum = p["joint_lum"] * (1 - on) + on * tint * (1 + 0.25 * tilt)
    sl = band((s + p["sleepers"] / 2) % p["sleepers"], p["sleepers"] / 2, p["sleeper_wide"], px[0]) * band(d, 0, 2 * p["sleeper_half"], px[1])
    # (stones lie over a sleeper's edges here and there)
    sl = sl * smooth(-1.6, -0.6, noise(rng, (n, n), 0.05, 0.2, px))
    concrete = p["sleeper_lum"] * (1 + 0.06 * noise(rng, (n, n), 0.012, 0.05, px))
    return lum * (1 - sl) + concrete * sl


DRAW = {"embedded": embedded, "setts": setts, "panels": panels, "grass": grass, "ballast": ballast}


def layers(size=SIZE):
    """{name: lum}, each with a mean of 1. Drawn at twice the size and averaged."""
    out = {}
    for i, (name, p) in enumerate(LAYERS.items()):
        lum = np.clip(DRAW[name](np.random.default_rng([SEED, i]), size * 2, p), 0, 2).reshape(size, 2, size, 2).mean((1, 3))
        out[name] = np.clip(lum / lum.mean(), 0, 2)
    return out


def sheet(size=SIZE):
    return Image.fromarray(np.round(np.vstack(list(layers(size).values())) / 2 * 255).astype(np.uint8), "L")


def packed(img, quality=QUALITY):
    b = io.BytesIO()
    img.convert("RGB").save(b, "WEBP", quality=quality, method=6)
    return b.getvalue()


def about(size=SIZE):
    """What the page needs to read the sheet (assets/track/bed.json)."""
    return {"format": 1, "size": size, "across": ACROSS, "layers": {k: {"along": p["along"], "relief": p["relief"]} for k, p in LAYERS.items()}}


def off(a, b):
    """The mean difference of two sheets, of 255."""
    a, b = (np.asarray(i.convert("L"), float) for i in (a, b))
    return float("inf") if a.shape != b.shape else float(np.abs(a - b).mean())


CHECK_OFF = 2.0  # of 255: the committed sheet against a fresh one, both through WebP (another numpy or libwebp may round)


def check():
    f, j = OUT / "bed.webp", OUT / "bed.json"
    if not f.is_file() or not j.is_file():
        return [f"no {f.relative_to(ROOT).as_posix()} or bed.json: run tools/track_textures.py"]
    out = []
    if json.loads(j.read_text(encoding="utf-8")) != json.loads(json.dumps(about())):
        out.append("assets/track/bed.json is not what the parameters give")
    d = off(Image.open(f), Image.open(io.BytesIO(packed(sheet()))))
    if d > CHECK_OFF:
        out.append(f"assets/track/bed.webp is {d:.1f} of 255 off the parameters' drawing (at most {CHECK_OFF})")
    return out


STYLE_HEX = {"embedded": "#55565a", "setts": "#7a7268", "panels": "#a3a097", "grass": "#5d7c3a", "ballast": "#6e6457"}  # (src/groundDraw.js)


def preview(path):
    """Each layer over 4 m in its style's colour, the rail strips in grey."""
    got, tiles = layers(), []
    for name, lum in got.items():
        c = np.array([int(STYLE_HEX[name][i:i + 2], 16) / 255 for i in (1, 3, 5)]) ** 2.2
        img = Image.fromarray(np.round(np.clip(lum[..., None] * c, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        w = round(SIZE * ACROSS / 4)
        img = img.resize((w, round(SIZE * LAYERS[name]["along"] / 4)))
        dr = ImageDraw.Draw(img)
        for side in (-1, 1):
            x = (side * RAIL / ACROSS + 0.5) * w
            dr.rectangle([x - STRIP / ACROSS * w, 0, x + STRIP / ACROSS * w, img.height], fill=(150, 152, 156))
        dr.text((6, 6), name, fill=(255, 255, 255))
        tiles.append(img)
    out = Image.new("RGB", (sum(t.width + 8 for t in tiles), max(t.height for t in tiles)))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 8
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--sizes", action="store_true")
    a = ap.parse_args()
    if a.check:
        bad = check()
        print("\n".join(bad) or "assets/track: as the parameters give")
        return 1 if bad else 0
    if a.preview:
        preview(a.preview)
        print(a.preview)
        return 0
    if a.sizes:
        print("| px a layer | mm a texel | WebP q25 | q35 | q60 | on the card with mipmaps |\n|---|---|---|---|---|---|")
        for size in (256, 512, 1024):
            img = sheet(size)
            kb = " | ".join(f"{len(packed(img, q)) / 1000:.0f} KB" for q in (25, 35, 60))
            print(f"| {size} | {ACROSS / size * 1000:.1f} | {kb} | {len(LAYERS) * size * size * 4 * 4 / 3 / 1e6:.1f} MB |")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    data = packed(sheet())
    with replacing(OUT / "bed.webp", "wb") as f:
        f.write(data)
    with replacing(OUT / "bed.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(about()) + "\n")
    print(f"assets/track/bed.webp {len(data)} bytes, {len(LAYERS)} layers of {SIZE} px")
    return 0


if __name__ == "__main__":
    sys.exit(main())
