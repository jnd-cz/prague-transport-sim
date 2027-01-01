# SPDX-License-Identifier: AGPL-3.0-or-later
"""What tree crowns cover in the outside view (the V key's) along a ride (#1665; tools/bench/outside_view.js).

    python -I tools/heavy.py --expect 8m "outside view" -- python -P -E tools/outside_view.py
    ... tools/outside_view.py --ride ride --ride U872Z2P:U362Z2P:22 --every 5 --json reports/outside.json
    ... tools/outside_view.py --ride ride --shots 3105,3230 --out reports/1665/before

--ride   a first ride of src/welcome.js (`ride`, `drive`) or FROM:TO:LINE by two platforms' ids; several, each a page
         (without: the first screen's ride and two avenues, RIDES)
--every  m between two samples
--span   FROM-TO: only these metres of the ride (its parts can be measured side by side: it counts pixels, no times)
--weather  the trees' season (src/weather.js: dry in full leaf, leaves, snow ...)
--shots  metres of the ride to take the page's picture at (the first --ride's), into --out

Its own server on a free port. The autopilot drives the ride with no traffic; at each sample the bench
counts, in pixels: how much of the picture crowns take, how much of our tram and of the street beside it stands behind
one, and whether the camera is inside one. Prints a row per ride and its stretches where a quarter of the tram or more is
covered, by the metres and the stop ahead. It takes no turn among the heavy jobs by itself.
"""
import argparse
import faulthandler
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
from atomic import replacing  # noqa: E402
from shot import site  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# the first screen's ride; Bělohorská, U Kaštanu - Marjánka; Evropská, Nad Džbánem - Divoká Šárka: the avenues with the
# most crowns between the camera and a pair, of the whole network (#1665)
RIDES = ["ride", "U778Z1P:U366Z1P:22", "U283Z1P:U85Z1P:20"]
COVERED = 0.25  # (of the tram's pixels: a stretch is named from here)
READY = "() => window.ride?.game && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"
CALL = "async ([f, o]) => (await import('/tools/bench/outside_view.js'))[f](o)"


def opened(browser, base, ride, size):
    """The page with the ride begun, no traffic (its trams are the day's: without a day a run is a single car, not a pair)."""
    page = browser.new_page(viewport={"width": size[0], "height": size[1]})
    page.set_default_timeout(180_000)
    page.on("pageerror", lambda e: print("  page error:", str(e)[:300], flush=True))
    if ":" in ride:
        a, b, line = ride.split(":")
        page.goto(f"{base}/?line=city&from={a}&to={b}&served={line}&traffic=off")
    else:
        page.goto(f"{base}/src/welcome.js")
        url = page.evaluate("async (k) => (await import('/src/welcome.js')).firstRideUrl(k)", ride)
        page.goto(f"{base}/{url}&traffic=off")
    page.wait_for_function(READY)
    return page


def stretches(rows, stops, every):
    """[(from m, to m, the worst share, the stop ahead)] of the rows whose tram is covered, those under 20 m apart as one."""
    out = []
    for r in rows:
        if r["tram"] < COVERED:
            continue
        if out and r["s"] - out[-1][1] < 20 + every:
            out[-1][1:3] = [r["s"], max(out[-1][2], r["tram"])]
        else:
            out.append([r["s"], r["s"], r["tram"]])
    return [(a, b, w, next((s["name"] for s in stops if s["at"] >= a - 5), "")) for a, b, w in out]


def summary(rows):
    n = max(1, len(rows))
    mean = {k: sum(r[k] for r in rows) / n for k in ("screen", "tram", "street")}
    return {"samples": len(rows), "mean": mean, "worst": {k: max((r[k] for r in rows), default=0) for k in mean},
            "covered": sum(r["tram"] >= COVERED for r in rows), "street": sum(r["street"] >= COVERED for r in rows), "inside": sum(r["inside"] for r in rows)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ride", action="append")
    ap.add_argument("--every", type=float, default=5)
    ap.add_argument("--span", default="0-1e9", help="metres of the ride, FROM-TO")
    ap.add_argument("--weather", default="dry")
    ap.add_argument("--shots", default="", help="metres, by commas")
    ap.add_argument("--only-shots", action="store_true", help="drive to the last --shots place and no further")
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "outside-view")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--size", default="1280x720")
    a = ap.parse_args()
    faulthandler.dump_traceback_later(3000, exit=True)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rides, places, size = a.ride or RIDES, sorted(float(s) for s in a.shots.split(",") if s), [int(v) for v in a.size.split("x")]
    lo, hi = (float(v) for v in a.span.split("-"))
    result = {}
    with site(ROOT) as base, sync_playwright() as pw:
        browser, gl = gpu.launch(pw)
        print(gl, flush=True)
        for i, ride in enumerate(rides):
            page = opened(browser, base, ride, size)
            info = page.evaluate(CALL, ["ready", {"weather": a.weather, "from": lo}])
            rows, want = [], places if i == 0 else []
            while True:
                got = page.evaluate(CALL, ["along", {"every": a.every, "n": 20, "until": want}])
                rows += got["rows"]
                if got["at"] is not None:
                    a.out.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(a.out / f"{ride.replace(':', '-')}-{got['at']:.0f}.jpg"), type="jpeg", quality=82)
                    print(f"  picture at {got['rows'][-1]}", flush=True)
                    want = [s for s in want if s > got["at"]]
                    if a.only_shots and not want:
                        break
                if got["end"] or (rows and rows[-1]["s"] >= hi):
                    break
            page.close()
            r = result[ride] = {**summary(rows), "stretches": stretches(rows, info["stops"], a.every), "stops": info["stops"], "rows": rows}
            m, w = r["mean"], r["worst"]
            print(f"{ride}: {r['samples']} samples {a.every:g} m apart, {rows[-1]['s'] if rows else 0:.0f} m; crowns take {m['screen']:.1%} of the picture (at most {w['screen']:.0%}), "
                  f"cover {m['tram']:.1%} of our tram (at most {w['tram']:.0%}) and {m['street']:.1%} of the street beside it (at most {w['street']:.0%}); "
                  f"a quarter of the tram or more at {r['covered']} samples, of the street at {r['street']}; the camera inside a crown at {r['inside']}", flush=True)
            for s0, s1, worst, stop in r["stretches"]:
                print(f"  {s0:.0f}-{s1:.0f} m, before {stop}: up to {worst:.0%} of the tram", flush=True)
        browser.close()
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        with replacing(a.json, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
