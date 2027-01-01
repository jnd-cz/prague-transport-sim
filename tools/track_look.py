# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pictures of the track in the road from the cab and from the kerb, one variant beside another, by day, in the wet and at night (#1407).

    python -I tools/heavy.py --expect 5m "#1407 pictures" -- python -P -E tools/track_look.py --out reports/1407/look
    ... --places plzenska,setts --lights day,night --views cab,kerb --variants "before=;after=bed=1"
    ... --ref ../transport-game     # the first variant drawn from another checkout
    ... --overlay reports/overlay --variants "page=bed=1;build=bed=1"    # the last one with that folder's files in the checkout's place
    ... --jpg docs/reviews/1407     # each picture's pair as a JPEG for the PR (at most 200 KB)
    python -P -E tools/track_look.py --rails --out reports/1407/look    # the rails' light on pictures already taken: a head's
                                    # against the bed inside it, left / right, RAILS_AT m ahead (no browser)

With `bed=1`, where the page makes the frames itself (tiles without the track pattern), a run also says how the tracks' frames meet over the whole city (run.json `frames`): the rows of two
neighbouring tracks' beds against each other, and what lies stretched.

One page load a variant (the city's review page, `?line=city&review`, its own server on a free port), the same cameras
in each. A variant is NAME=ADDRESS PARAMETERS (none: the game as it is). `cab` stands over the track's line at the
driver's eye, `kerb` beside the track at a walker's, `plan` looks down from 30 m.

**Night is made here, not the game's**: the game draws no night yet, only the lamps on trams. For the picture the sky and the
daylight are turned down, a street lamp hung every LAMP_EVERY m on both sides and the tram's headlight lit. It shows how a
surface takes such light, not how the game's night will look. `wet` is the game's rain without its drops.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
import gpu  # noqa: E402
from shot import BAR, HIDE, JPG_MAX, font, site  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SIZE = (1280, 720)
LAMP_EVERY = 30  # m along the track between the night picture's street lamps

# name: (label, x, y on a track's line, heading in degrees clockwise from north, the track's style there)
PLACES = {
    "plzenska": ("Plzeňská near Bertramka, asphalt", -1717.63, -1507.10, 271.8, "embedded"),
    "dlabacov": ("Dlabačov, setts", -2444.19, 262.79, 258.0, "setts"),
    "radlicka": ("Radlická, panels", -1638.61, -2031.97, 169.3, "panels"),
    "poric": ("Na Poříčí at Havlíčkova, a junction's setts", 822.23, 128.27, 202.0, "setts"),
    "border": ("Nusle, a street's setts into a junction's", 1128.22, -2901.55, 85.5, "setts"),
    "nusle": ("Nuselská radnice, a junction", 1172.76, -2861.22, 314.4, "setts"),
    "ohrada": ("Ohrada, a junction", 3345.74, -95.28, 200.5, "setts"),
    "otakarova": ("Otakarova, a junction in two styles", 1087.48, -2564.05, 249.9, "setts"),
    "narodni": ("Národní divadlo, a junction", -654.89, -581.2, 273.2, "setts"),
    "brusnice": ("Brusnice, setts into grass", -2040.21, 911.97, 267.9, "grass"),
}

SCENE = """async ([light, yaw, x, y]) => {
  const R = window.review, W = await import('/src/weather.js'), T = await import('three');
  const S = R.scene, u = W.WEATHER_UNIFORMS;
  window._look ??= S.children.filter((o) => o.isLight).map((o) => [o, o.intensity]);
  for (const l of window._lamps || []) S.remove(l);
  window._lamps = [];
  const cfg = { day: ['#b9cfe0', 1, 1, 0], wet: ['#8e99a3', 0.78, 0.34, 1], night: ['#0a0e16', 0.05, 0, 0], wetnight: ['#0a0e16', 0.05, 0, 1] }[light];
  S.background.set(cfg[0]); S.fog.color.set(cfg[0]);
  for (const [o, i] of window._look) o.intensity = i * (o.isHemisphereLight ? cfg[1] : cfg[2]);
  u.uWet.value = cfg[3];
  if (light.endsWith('night')) {
    const h = yaw * Math.PI / 180, hx = Math.sin(h), hy = Math.cos(h), z = R.ground.at(x, y);
    for (const along of [15, 45, 75]) for (const side of [-7, 7]) {
      const p = new T.PointLight(0xffd3a0, 90, 45, 2), a = along * %d / 30;
      p.position.set(x + hx * a - hy * side, z + 8, -(y + hy * a + hx * side));
      S.add(p); window._lamps.push(p);
    }
    const s = new T.SpotLight(0xfff0d8, 500, 80, 0.32, 0.8, 2);
    s.position.set(x + hx * 2, z + 1, -(y + hy * 2));
    s.target.position.set(x + hx * 25, z, -(y + hy * 25));
    S.add(s, s.target); window._lamps.push(s, s.target);
  }
}""" % LAMP_EVERY

# (the camera set and one frame drawn by the page's own loop, its own posing stopped: src/review.js _render)
CAMERA = """async ([view, yaw, x, y]) => {
  const R = window.review, c = R.camera, h = yaw * Math.PI / 180, hx = Math.sin(h), hy = Math.cos(h);
  R._render = () => {};
  const at = (along, left, up) => { const px = x + hx * along - hy * left, py = y + hy * along + hx * left; return [px, R.ground.at(px, py) + up, -py]; };
  const cams = { cab: [[0, 0, 2.3], [14, 0, 0], 62], far: [[0, 0, 2.3], [40, 0, 0.6], 24], kerb: [[0, 3.6, 1.6], [7, 0.3, 0], 50],
    plan: [[12, 0, 30], [12.5, 0, 0], 50] };
  const [from, to, fov] = cams[view];
  c.fov = fov; c.up.set(0, 1, 0);
  c.position.set(...at(...from)); c.lookAt(...at(...to));
  c.clearViewOffset(); c.updateProjectionMatrix();
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))));
}"""


# Every 3 m of every track with another beside it and going its way: how far the rows of the two lie apart halfway between them, m, by
# the period of their rows and by what the bed is (asphalt and no style have no rows: not counted). Setts lie 0.18 m apart, so by chance
# alone 22 % would be within 2 cm: `chance` says it for each. `cross`: the tracks that lie at an angle, `other`: those
# with another bed beside them; their rows cannot meet.
# `switches`: the same along every track's own line, where its bed goes over from another track's rows to its own. And how much each
# metre of s is stretched against the track's own length.
FRAMES = """() => {
  // (inside a junction's area the rows are cut at the rails on purpose, and near() draws nothing: such places are counted, not measured)
  if (!window.groundTiles.trackSurface.frame) return null; // (the tiles hold the pattern: tools/test_track_frame.py)
  const { frame: f, junctions } = window.groundTiles.trackSurface, inArea = { rows: 0, switches: 0 }, apart = {}, switches = {}, stretch = [], ROW = { panels: 6, ballast: 4 / 6, grass: 4, 'setts, junction': 4 / 21, 'setts, street': 4 / 22 };
  let cross = 0, long = 0, other = 0;
  const share = (a, q) => { a.sort((u, v) => u - v); return +(a[Math.min(a.length - 1, Math.floor(q * a.length))] ?? 0).toFixed(3); };
  const kind = (q, i) => kindAt(q, q.acc[i]), kindAt = (q, m) => { const r = q.styles.find((w) => m >= w[0] && m <= w[1]); return !r || r[2] === 'embedded' ? null : r[2] !== 'setts' ? r[2] : r[3] === 'junction' || r[3] === 'surface' ? 'setts, junction' : 'setts, street'; };
  f.edges.forEach((q, e) => {
    for (let i = 1; i < q.p.length; i++) {
      const l = q.acc[i] - q.acc[i - 1];
      if (l <= 0.05 || !kind(q, i)) continue;
      const by = Math.abs(Math.abs(q.ph[i] - q.ph[i - 1]) / l - 1);
      stretch.push(by);
      if (by > 0.2) long += l;
    }
    for (let i = 1, was = null; i < q.p.length; i++) {
      const what = kind(q, i), n = Math.max(1, Math.ceil((q.acc[i] - q.acc[i - 1]) / 0.25));
      for (let k = 0; k < n; k++) {
        const x = q.p[i - 1][0] + (q.p[i][0] - q.p[i - 1][0]) * k / n, y = q.p[i - 1][1] + (q.p[i][1] - q.p[i - 1][1]) * k / n, g = f.near(x, y);
        if (what && was && g && (was.run === q.run) !== (g.own >> 1 === q.run)) {
          const o = was.run === q.run ? g : was, c = f._along(e, i, o.edge, o.seg), P = ROW[what], s = f.place(e, i, x, y)[1], w = f.place(o.edge, o.seg, x, y)[1];
          const by = c * q.dir * f.edges[o.edge].dir < 0 ? s + w : s - w;
          if (Math.abs(c) > 0.95 && kindAt(f.edges[o.edge], f._at(o.edge, o.seg, x, y)[1]) === what) { if (junctions.has(x, y)) inArea.switches++; else (switches[what] ??= []).push(Math.abs(by - P * Math.round(by / P))); }
        }
        was = g && { edge: g.edge, seg: g.seg, run: g.own >> 1 };
      }
    }
    for (let i = 1; i < q.p.length - 1; i += 4) {
      const what = kind(q, i);
      if (!what) continue;
      const a = q.p[i - 1], b = q.p[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / l, ny = (b[0] - a[0]) / l, [x, y] = q.p[i];
      for (const side of [-1, 1]) for (let d = 1.3; d < 2; d += 0.05) {
        const u = [x + nx * side * d, y + ny * side * d], v = [x + nx * side * (d + 0.05), y + ny * side * (d + 0.05)], g = f.near(...u), h = f.near(...v);
        if (!g || !h || g.own >> 1 !== q.run) break;
        if (h.own >> 1 === q.run) continue;
        const c = f._along(e, i, h.edge, h.seg), P = ROW[what], s = f.place(g.edge, g.seg, ...u)[1], w = f.place(h.edge, h.seg, ...v)[1];
        if (Math.abs(c) <= 0.95) { cross++; break; }
        if (kindAt(f.edges[h.edge], f._at(h.edge, h.seg, ...v)[1]) !== what) { other++; break; }
        if (junctions.has(...u)) { inArea.rows++; break; }
        const o = c * q.dir * f.edges[h.edge].dir < 0 ? s + w : s - w;
        (apart[what] ??= []).push(Math.abs(o - P * Math.round(o / P)));
        break;
      }
    }
  });
  const told = (by) => Object.fromEntries(Object.entries(by).map(([k, a]) => [k, { places: a.length, under2cm: +(a.filter((v) => v < 0.02).length / a.length).toFixed(3), chance: +(0.04 / ROW[k]).toFixed(3), half: share(a, 0.5), at90: share(a, 0.9) }]));
  return { rows: told(apart), switches: told(switches), inArea, cross, other, stretch90: share(stretch, 0.9), stretch99: share(stretch, 0.99), over20percent: Math.round(long), runs: new Set(f.edges.map((q) => q.run)).size };
}"""
RAILS_AT = (5, 10, 20, 40)


def rails(path):
    """[(left, right), ...] at RAILS_AT: the light of a rail's head against the bed inside it on a `cab` picture (its camera: CAMERA)."""
    a = np.asarray(Image.open(path).convert("RGB")) / 255
    lum = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) @ [0.2126, 0.7152, 0.0722]
    f, up, pitch = SIZE[1] / 2 / math.tan(math.radians(31)), 2.3, math.atan2(2.3, 14)

    def px(left, ahead):
        z = ahead * math.cos(pitch) + up * math.sin(pitch)
        return SIZE[0] / 2 - left * f / z, SIZE[1] / 2 - (ahead * math.sin(pitch) - up * math.cos(pitch)) * f / z, f / z
    out = []
    for m in RAILS_AT:
        (l0, y, k), (r0, _, _) = px(0.4, m), px(-0.4, m)
        y = min(int(y), SIZE[1] - 5)
        bed, half = np.median(lum[y - 3:y + 4, int(l0):int(r0) + 1]), max(2, int(0.12 * k))
        out.append(tuple(round(float(lum[y - 1:y + 2, int(x) - half:int(x) + half + 1].mean(0).max() / bed), 1) for x in (px(0.72, m)[0], px(-0.72, m)[0])))
    return out


def rails_table(folder):
    print("| Picture | Variant | " + " | ".join(f"{m} m" for m in RAILS_AT) + " |\n|---|---|" + "---:|" * len(RAILS_AT))
    for f in sorted(folder.glob("*/*-cab.png"), key=lambda q: (q.name, q.parent.name)):
        print(f"| {f.stem} | {f.parent.name} | " + " | ".join(f"{a} / {b}" for a, b in rails(f)) + " |")


def take(browser, root, params, shots, out, timeout, overlay=None):
    """One page load: every (place, light, view) of `shots` to out/PLACE-LIGHT-VIEW.png. Returns what the page said of the surface."""
    context = browser.new_context(viewport={"width": SIZE[0], "height": SIZE[1]}, device_scale_factor=1)
    page = context.new_page()
    errors, said = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: (said.append(m.text) if m.text.startswith("track surface") else None,
                                  errors.append(m.text) if "THREE.WebGLProgram" in m.text or "THREE.WebGLRenderer" in m.text else None))
    end = time.monotonic() + timeout

    def left():
        return max(1, (end - time.monotonic()) * 1000)

    try:
        with site(root, overlay) as url:
            _, x, y, yaw, _ = PLACES[shots[0][0]]
            page.goto(f"{url}/?line=city&seed=158{'&' + params if params else ''}&review&at={x},{y},{yaw},20,30", timeout=left())
            page.wait_for_function("() => window.review?.opened", timeout=left())
            page.add_style_tag(content=HIDE)
            page.evaluate("async () => { await window.groundTiles.trackSurface?.sheet; }")
            page.evaluate("""() => { const R = window.review;
              for (const k of ['classes', 'wire', 'source', 'kerbs', 'seams', 'findings', 'track']) R.layers[k] = false;
              R._applyLayers(); }""")
            here = None
            for place, light, view in shots:
                _, x, y, yaw, _ = PLACES[place]
                if place != here:
                    page.evaluate("""async ([x, y]) => { const g = window.groundTiles;
                      window.review.camera.position.set(x, window.review.camera.position.y, -y);
                      await g.settle([[x, y]], 400, null, 950); }""", [x, y])
                    here = place
                page.evaluate(CAMERA, [view, yaw, x, y])
                page.wait_for_function("() => { window.tileObjects?.tick(); return window.tileObjects?.settled !== false; }", timeout=left())
                page.evaluate(SCENE, [light, yaw, x, y])
                page.evaluate(CAMERA, [view, yaw, x, y])
                page.screenshot(path=str(out / f"{place}-{light}-{view}.png"), timeout=left())
                if errors:
                    raise RuntimeError("; ".join(errors[:3]))
            made = page.evaluate("() => window.groundTiles.trackSurface?.times ?? null")
            frames = page.evaluate(FRAMES) if made else None
            return {"params": params, "said": said, "times": made, "frames": frames}
    finally:
        context.close()


def beside(paths, labels, dst, title, jpg=False):
    imgs = [Image.open(p).convert("RGB") for p in paths]
    w, h = imgs[0].size
    out = Image.new("RGB", (w * len(imgs) + 4 * (len(imgs) - 1), h + BAR), "#20242a")
    dr = ImageDraw.Draw(out)
    for i, (im, label) in enumerate(zip(imgs, labels)):
        out.paste(im, (i * (w + 4), BAR))
        dr.text((i * (w + 4) + 10, 7), f"{label}  ·  {title}", font=font(20), fill="white")
    if not jpg:
        out.save(dst)
        return
    out = out.resize((out.width * 3 // 4, out.height * 3 // 4), Image.LANCZOS)
    for q in range(88, 30, -4):
        out.save(dst, quality=q, optimize=True)
        if dst.stat().st_size <= JPG_MAX:
            return


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--places", default=",".join(PLACES), help=", ".join(PLACES))
    ap.add_argument("--lights", default="day,night", help="day, wet, night, wetnight")
    ap.add_argument("--views", default="cab", help="cab, far (the cab's zoomed on 40 m ahead), kerb, plan")
    ap.add_argument("--variants", default="before=;after=bed=1", help="NAME=ADDRESS PARAMETERS, separated by ;")
    ap.add_argument("--ref", type=Path, help="a checkout the first variant is drawn from")
    ap.add_argument("--overlay", type=Path, help="a folder whose files stand in for the checkout's in the last variant (tools/bench/track_tiles.py --overlay)")
    ap.add_argument("--out", type=Path, default=ROOT / "reports/1407/look")
    ap.add_argument("--jpg", type=Path, help="a folder for the pairs as JPEGs")
    ap.add_argument("--timeout", type=float, default=240, help="seconds a variant")
    ap.add_argument("--rails", action="store_true", help="measure the pictures in --out, take none")
    a = ap.parse_args()
    if a.rails:
        rails_table(a.out)
        return 0
    shots = [(p, li, v) for p in a.places.split(",") for li in a.lights.split(",") for v in a.views.split(",")]
    variants = [v.split("=", 1) for v in a.variants.split(";")]
    said = {}
    with sync_playwright() as pw:
        browser, name = gpu.launch(pw)
        print(name, flush=True)
        for i, (label, params) in enumerate(variants):
            folder = a.out / label.replace(" ", "-")
            folder.mkdir(parents=True, exist_ok=True)
            t0 = time.monotonic()
            said[label] = take(browser, (a.ref if a.ref and i == 0 else ROOT).resolve(), params, shots, folder, a.timeout, a.overlay if i == len(variants) - 1 else None)
            print(f"{label}: {len(shots)} pictures in {time.monotonic() - t0:.0f} s  {json.dumps(said[label])}", flush=True)
        browser.close()
    for p, li, v in shots:
        files = [a.out / label.replace(" ", "-") / f"{p}-{li}-{v}.png" for label, _ in variants]
        beside(files, [label for label, _ in variants], a.out / f"{p}-{li}-{v}.png", f"{PLACES[p][0]}, {li}")
        if a.jpg:
            a.jpg.mkdir(parents=True, exist_ok=True)
            beside(files, [label for label, _ in variants], a.jpg / f"{p}-{li}-{v}.jpg", f"{PLACES[p][0]}, {li}", jpg=True)
    (a.out / "run.json").write_text(json.dumps({"gpu": name, "variants": said}, indent=1), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
