# SPDX-License-Identifier: AGPL-3.0-or-later
"""One place watched over a seeded check's run, drawn as a picture (#1338): where a jam forms and what holds it.

    python -P -E tools/place_watch.py --line 9 --seed 2 --at=2529,-789 --from 12800 --to 13600
    python -P -E tools/place_watch.py --line 22 --seed 1 --at=-968,999 --r 80 --check autumn --params traffic=high

It drives the check's run (tools/bench/u3.js, the drive of u3, redruns, stops and traffic, or a weather's) with
tools/bench/placeWatch.js watching (x, y) within r while our tram is between --from and --to along its route, and
writes to reports/place_watch/ the record (.json) and a picture (.svg):
- per lane ending in the place, a time-distance strip: each car a dot at its metres before the lane's end, coloured by
  its speed (red standing, orange crawling, yellow slow, green going); under it a bar by what heads the queue standing
  nearest the lane's end (a light, a car, a walker, a tram, ours, a circle), and the lane's light where it has one;
- the cars inside the junction standing and the walkers there, over time;
- the trams there, ours and the timetable's.
The run's options as the check's: --params is added to the page's address (its traffic level among them, ?traffic=).
A replay address of the same moment: src/main.js replayTo (?replay=drive&seed=N&at=S).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "place_watch")
WEATHER = {"drive": None, "autumn": "leaves", "rain": "rain", "winter": "snow"}

DRIVE = """async ([seed, o, title]) => {
  const { run } = await import('/tools/bench/u3.js');
  const { placeWatch, lanesOf, drawSvg } = await import('/tools/bench/placeWatch.js');
  const res = await run(seed, { also: [placeWatch(o)], stopAt: o.to, ...(o.weather ? { weather: o.weather } : {}) });
  const rec = res.also[0], ids = new Set();
  for (const S of rec.samples) for (const c of S.cars) if (c[1] >= 0) ids.add(c[1]);
  for (const S of rec.samples) for (const k of Object.keys(S.lights)) ids.add(+k);
  const out = { ...rec, lanes: lanesOf(window.traffic, ids), stuck: res.stuck, level: window.traffic?.level ?? null };
  return { rec: out, svg: drawSvg(out, title) };
}"""


def watch(line, seed, at, r, frm, to, check="drive", params="", every=0.5, title=""):
    """(the record of the place over the run, placeWatch's, with its lanes; its picture, drawSvg's)."""
    import gpu
    import headless
    from playwright.sync_api import sync_playwright
    p, url = headless.serve(0)
    try:
        with sync_playwright() as pw:
            browser, _ = gpu.launch(pw)
            try:
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                extra = "&" + params.lstrip("&?") if params else ""
                page.goto(f"{url}/index.html?line={line}{extra}", timeout=180000)
                page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && !!window.startRun",
                                       timeout=400000, polling=1000)
                page.set_default_timeout(1800000)
                o = {"x": at[0], "y": at[1], "r": r, "every": every, "from": frm if frm is not None else -1e9,
                     "to": to if to is not None else 1e9, "weather": WEATHER.get(check)}
                got = page.evaluate(DRIVE, [seed, o, title])
                got["rec"]["errors"] = errors
                return got["rec"], got["svg"]
            finally:
                browser.close()
    finally:
        headless.stop_server(p)


def queues(rec):
    """Per lane id: [(t, standing cars, what heads the one standing nearest the lane's end)] per sample (as
    tools/bench/placeWatch.js queues, which the picture draws)."""
    out = {}
    for S in rec["samples"]:
        per = {}
        for c in S["cars"]:
            if c[1] >= 0:
                per.setdefault(c[1], []).append(c)
        for lane, cs in per.items():
            st = [c for c in cs if c[3] < 0.3]
            first = min(st, key=lambda c: c[2]) if st else None
            out.setdefault(lane, []).append((S["t"], len(st), (first[6] or first[4]) if first else None))
    return out


def summary(rec):
    """A line per lane: the longest queue standing and what headed it most."""
    out = []
    for lane, rows in sorted(queues(rec).items()):
        longest = max(n for _, n, _ in rows)
        heads = {}
        for _, n, h in rows:
            if n and h:
                heads[h] = heads.get(h, 0) + 1
        top = max(heads, key=heads.get) if heads else "-"
        out.append(f"lane {lane}: longest queue {longest}, headed most by {top} ({heads.get(top, 0) * rec['every']:.0f} s)")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--line", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--at", required=True, help="x,y (write --at=x,y: a negative x is read as an option)")
    ap.add_argument("--r", type=float, default=60, help="m round the place (default 60)")
    ap.add_argument("--from", dest="frm", type=float, help="record from where our tram is at this route s")
    ap.add_argument("--to", type=float, help="stop the run where our tram reaches this route s")
    ap.add_argument("--check", default="drive", choices=sorted(WEATHER), help="the check whose run: drive (u3, redruns, stops, traffic) or a weather")
    ap.add_argument("--params", default="", help="added to the page's address as the check's had it, e.g. traffic=high")
    ap.add_argument("--every", type=float, default=0.5, help="s between samples (default 0.5)")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    at = [float(v) for v in a.at.split(",")]
    title = f"line {a.line} {a.check} seed {a.seed}: {at[0]:.0f},{at[1]:.0f} within {a.r:.0f} m" + (f" ({a.params})" if a.params else "")
    rec, picture = watch(a.line, a.seed, at, a.r, a.frm, a.to, a.check, a.params, a.every, title)
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.join(a.out, f"line{a.line}-{a.check}-seed{a.seed}-{at[0]:.0f}_{at[1]:.0f}")
    with open(stem + ".json", "w", encoding="utf-8") as f:
        json.dump(rec, f, separators=(",", ":"))
    with open(stem + ".svg", "w", encoding="utf-8") as f:
        f.write(picture)
    print(f"{len(rec['samples'])} samples, {len(rec.get('lanes', []))} lanes; stuck {rec.get('stuck')}; errors {len(rec['errors'])}")
    for s in summary(rec):
        print(s)
    print(f"wrote {os.path.relpath(stem, ROOT)}.json and .svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
