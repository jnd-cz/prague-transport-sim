# SPDX-License-Identifier: AGPL-3.0-or-later
"""How much of the screen the drive's overlays cover during the city's reference test (#1469).

    python -I tools/heavy.py --shared 6,4 --expect 8m "#1469 covered share" -- \\
        python -P -E tools/drive_screen.py [--ref origin/main] [--langs cs,en] [--sizes portrait,landscape,desktop]
                                           [--seconds 75] [--out reports/1469/share.json] [--pictures reports/1469/pics]

Its own server on a free port, headless Chromium (tools/gpu.py). The city's page begins the reference test's run (line 17
from Palackého náměstí near 8:00, seed 1, the autopilot; src/perfTest.js CityPerfTest); the test's clock is then left out
and the ride stepped a quarter of a second at a time for --seconds of the game's time, so the numbers do not depend on the
machine's speed. At each step the boxes the page draws are read:
- `hud`: the top bar's boxes, the chips, the messages, the key line (or the hint in its place), the skip-wait button; the
  part of the screen their union covers, each kind's own part beside it;
- `scene`: the same area as a part of what the desk, the pedals and buttons, the mirror and the minimap leave of the
  screen: the window the player sees the street through;
- `free`: what nothing covers, the desk and the controls counted too.
Printed: the busiest moment (the most covered by `hud`), the mean, the most chips at once, and with --langs' first language
how often each chip showed. --pictures saves the busiest moment of each run; --ref measures that git revision's code first,
over this checkout's data, and draws this checkout at the reference's busiest moment too; --before takes the reference's
numbers from an earlier run's --out instead of driving it again. The bound the page test holds is
in tools/test_drive_screen.py, which measures with this file.
"""
import argparse
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

from playwright.sync_api import TimeoutError as PageTimeout  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# a phone's CSS pixels in both orientations (tools/test_city_menu.py's), and the desktop the issue names
SIZES = {"portrait": (390, 844, True), "landscape": (844, 390, True), "desktop": (1280, 800, False)}
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"

# window.driveScreen: measure() one moment; run(seconds, at) steps on until the covered part reaches a new most, the
# game's clock passes `at`, or the time is up
SETUP = r"""async () => {
  const css = document.createElement('style');
  css.textContent = '#msgs div { animation: none !important }'; // (a message grows as it comes: its box at full size)
  document.head.append(css);
  await window.perfTest.start();
  const R = window.ride;
  R.paused = true;         // (the frames draw, this steps)
  window.perfTest.cancel(); // (no result card after a minute of the wall's clock)
  const KINDS = { top: '#top > div', chips: '#assist .chip', messages: '#msgs > div', keys: '#help, #helpHint', wait: '#skipWait' };
  const FIXED = '#dash, #mirror, #minimap, #touch .pedal, #touch button';
  const boxes = (sel) => [...document.querySelectorAll(sel)].flatMap((e) => {
    if (getComputedStyle(e).visibility === 'hidden') return [];
    const r = e.getBoundingClientRect();
    const b = [Math.max(0, r.left), Math.max(0, r.top), Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)];
    return b[2] > b[0] && b[3] > b[1] ? [b] : [];
  });
  const area = (list) => { // of the boxes' union
    const xs = [...new Set(list.flatMap((b) => [b[0], b[2]]))].sort((a, b) => a - b);
    let sum = 0;
    for (let i = 0; i + 1 < xs.length; i++) {
      const col = list.filter((b) => b[0] <= xs[i] && b[2] >= xs[i + 1]).sort((a, b) => a[1] - b[1]);
      let end = -Infinity, h = 0;
      for (const b of col) { if (b[3] > end) { h += b[3] - Math.max(end, b[1]); end = b[3]; } }
      sum += h * (xs[i + 1] - xs[i]);
    }
    return sum;
  };
  const S = window.driveScreen = { n: 0, sum: 0, most: null, chipsMost: 0, seen: {}, from: R.game.clock };
  S.measure = () => {
    const screen = innerWidth * innerHeight, part = (a) => Math.round(1e4 * a / screen) / 100;
    const by = Object.fromEntries(Object.entries(KINDS).map(([k, sel]) => [k, boxes(sel)])), hud = Object.values(by).flat(), fixed = boxes(FIXED);
    const all = area([...hud, ...fixed]), under = area(fixed);
    const chips = [...document.querySelectorAll('#assist .chip')].map((c) => c.textContent);
    return { t: Math.round(4 * (R.game.clock - S.from)) / 4, clock: R.game.clock, hud: part(area(hud)), ...Object.fromEntries(Object.entries(by).map(([k, b]) => [k, part(area(b))])),
      scene: Math.round(1e4 * (all - under) / (screen - under)) / 100, free: part(screen - all), chipTexts: chips,
      messageTexts: [...document.querySelectorAll('#msgs > div')].map((c) => c.textContent) };
  };
  S.run = async (seconds, at) => {
    while (R.game.clock - S.from < seconds) {
      R.step(1 / 60, 15);
      R.hud.update(R.game, R.game.opts);
      const m = S.measure();
      S.n++; S.sum += m.hud;
      S.chipsMost = Math.max(S.chipsMost, m.chipTexts.length);
      for (const c of m.chipTexts) { const k = c.replace(/\d+/g, '#'); S.seen[k] = (S.seen[k] || 0) + 1; }
      const most = !S.most || m.hud > S.most.hud;
      if (most) S.most = m;
      if (at != null && m.clock >= at) return { at: m };
      if (most) return { most: m };
      if (S.n % 4 === 0) await new Promise((r) => setTimeout(r)); // (the tiles on the way come in)
    }
    return { done: { mean: Math.round(100 * S.sum / S.n) / 100, most: S.most, chipsMost: S.chipsMost, samples: S.n, seen: S.seen } };
  };
}"""
FRAMES = "new Promise((ok) => { let n = 0; const f = () => (++n >= 5 ? ok() : requestAnimationFrame(f)); requestAnimationFrame(f); })"


@contextmanager
def code_of(ref):
    """The page and its code at a git revision, exported to a folder served over this checkout's data."""
    if subprocess.run(["git", "diff", "--quiet", ref, "--", "data/MANIFEST.json"], cwd=ROOT).returncode:
        raise SystemExit(f"{ref} is of other published data: measure it in its own checkout")
    with tempfile.TemporaryDirectory(prefix="drive-screen-") as tmp:
        tar = os.path.join(tmp, "code.tar")
        subprocess.run(["git", "archive", "--format=tar", "-o", tar, ref, "index.html", "src"], cwd=ROOT, check=True)
        out = os.path.join(tmp, "code")
        os.mkdir(out)
        with tarfile.open(tar) as t:
            t.extractall(out, filter="data")
        yield out


def open_page(browser, url, size, lang):
    """The city's page with the reference test's ride begun and held for drive(): (context, page)."""
    w, h, phone = SIZES[size]
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone, device_scale_factor=2 if phone else 1)
    ctx.add_init_script(f"try {{ localStorage.setItem('tram.lang', '{lang}'); }} catch {{}}")
    page = ctx.new_page()
    page.set_default_timeout(300000)
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    # (index.html by its name: for "/" the server would send this checkout's, not the reference's laid over it)
    page.goto(f"{url}/index.html?line=city", timeout=300000)
    try:
        page.wait_for_function(READY, timeout=180000)
    except PageTimeout:
        raise SystemExit(f"{size} {lang}: the city's page did not open its menu in 3 min; page errors {page.errors[:3]}") from None
    page.evaluate(SETUP)
    return ctx, page


def drive(page, seconds=75, stem=None, at=None):
    """The ride of an open page driven to `seconds` from its start: its numbers so far; with `stem` a picture of the busiest
    moment (stem.jpg) and of the clock `at` (stem-same-moment.jpg)."""
    while True:
        r = page.evaluate("([s, at]) => window.driveScreen.run(s, at)", [seconds, at])
        if "done" in r:
            return r["done"]
        if "at" in r:
            at = None
        if stem:
            page.evaluate(FRAMES)
            page.screenshot(path=f"{stem}{'-same-moment' if 'at' in r else ''}.jpg", type="jpeg", quality=82)


def measure(browser, url, size, lang, seconds=75, stem=None, at=None):
    """One run in a page of its own: its numbers."""
    ctx, page = open_page(browser, url, size, lang)
    try:
        r = drive(page, seconds, stem, at)
        if page.errors:
            raise SystemExit(f"{size} {lang}: page errors {page.errors[:3]}")
        return r
    finally:
        ctx.close()


def row(name, r):
    m = r["most"]
    return (f"{name:28} busiest at {m['t']:5.1f} s: {m['hud']:5.2f} % of the screen (top bar {m['top']}, chips {m['chips']}, messages {m['messages']}, "
            f"keys {m['keys']}, wait {m['wait']}); {m['scene']:5.2f} % of the street's window; free {m['free']:5.2f} %; mean {r['mean']:5.2f} %; "
            f"most chips {r['chipsMost']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", help="a git revision measured first, over this checkout's data")
    ap.add_argument("--only-ref", action="store_true", help="the reference alone")
    ap.add_argument("--before", help="the --out of an earlier run with --ref, instead of --ref")
    ap.add_argument("--langs", default="cs")
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--seconds", type=float, default=75, help="the game's time driven")
    ap.add_argument("--out", help="write the numbers here (JSON)")
    ap.add_argument("--pictures", help="a folder for the busiest moments' pictures")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from playwright.sync_api import sync_playwright

    from shot import site
    sizes, langs, out = a.sizes.split(","), a.langs.split(","), {}
    if a.pictures:
        os.makedirs(a.pictures, exist_ok=True)
    if a.before:
        with open(a.before, encoding="utf-8") as f:
            out["before"] = json.load(f)["before"]

    def side(browser, label, overlay):
        with site(ROOT, overlay) as url:
            for size in sizes:
                for lang in langs:
                    before = out.get("before", {}).get(f"{size} {lang}")
                    stem = a.pictures and os.path.join(a.pictures, f"{size}-{lang}-{label}")
                    r = measure(browser, url, size, lang, a.seconds, stem, before and before["most"]["clock"])
                    out.setdefault(label, {})[f"{size} {lang}"] = r
                    print(row(f"{label} {size} {lang}", r), flush=True)
                    if a.out:
                        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
                        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
                            json.dump(out, f, indent=1, ensure_ascii=False)

    with sync_playwright() as pw:
        browser = gpu.launch(pw)[0]
        if a.ref:
            with code_of(a.ref) as code:
                side(browser, "before", code)
        if not (a.ref and a.only_ref):
            side(browser, "after", None)
        browser.close()
    for label, runs in out.items():
        for name, r in runs.items():
            if name.endswith(langs[0]):
                print(f"{label} {name}, the chips by the part of the ride they showed:")
                for text, n in sorted(r["seen"].items(), key=lambda x: -x[1]):
                    print(f"  {round(100 * n / r['samples']):3} %  {text}")


if __name__ == "__main__":
    main()
