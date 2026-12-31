# SPDX-License-Identifier: AGPL-3.0-or-later
"""The signals on the city's page, measured on runs over the line games' routes (#1195): for each line a trip of the
pinned feed's first day from the line game's first stop to its last (the one leaving nearest --time), opened on a dry
autumn day and driven by the autopilot to the trip's end by tools/bench/city_signals.js. A
line whose route the feed has no such trip of takes the trip of that line from the first stop that runs furthest.

    python -I tools/heavy.py --expect 25m "#1195 city signals" -- python -P -E tools/bench/city_signals.py --json OUT
    python -P -E tools/bench/city_signals.py [--lines 9,17,22,23,37] [--seeds 1] [--time 08:00] [--trams 0] [--in-back M] [--secs 7200]
                                             [--junctions FILE] [--core [--prefer-all]]

Per run: heads passed, heads the tram stood at and the seconds there, the seconds held by what the autopilot stopped
for (as the line game's `stops` check counts `held.signal`: from moving off; with the stands at a head just past the stop
served, before moving off, `heldAll`), heads passed at stop (ours, the others'), calls
by hand, seconds of two trams one inside another, the stops served. The line game has cars and walkers, the city's
page none yet.

--in-back M reads the junctions with every check-in contact M m further back along its track (the page is given the
changed file, nothing is written): what the waits would be with the contact that far before the stop's sign, where
the build puts it at the sign (#1195's question).

--junctions FILE gives the page that file for data/city.junctions.json (a local rebuild of tools/junctions.py with a
changed rule, measured before its data is published; nothing in data/ is written).

--core drives with the controller core (`?core=1`, #33); it stops where the page runs today's program all the same. Each
line's own part says what every controller near the run did: every tram's mean wait at a head, the longest red of each kind,
who was in a junction as somebody else's go began.
"""
import argparse
import faulthandler
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

# the day's trips as the page reads them: [[id, line, first, dep, last, arr, head, shape], ...] and which the graph covers
TRIPS = """async () => {
  const { readRuns } = await import('/src/runCards.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, depots, truth] = await Promise.all([j('/data/city.routes.json'), j('/data/city.depots.json'), j('/data/truth.json')]);
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const covered = new Set(routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  return { date: day.date, trips: day.trips.filter((t) => covered.has(t[7])) };
}"""


def ends(line):
    """(line's name in the feed, first stop, last stop) of the line game's route."""
    with open(ROOT / "data" / f"line{line}.json", encoding="utf-8") as f:
        d = json.load(f)
    return str(d["line"]), d["stops"][0]["name"], d["stops"][-1]["name"]


def pick(trips, line, first, last, at):
    mine = [t for t in trips if str(t[1]) == line and t[2] == first]
    full = [t for t in mine if t[4] == last]
    if full:
        return min(full, key=lambda t: abs(t[3] - at)), True
    if not mine:
        return None, False
    longest = max(t[5] - t[3] for t in mine)
    return min((t for t in mine if t[5] - t[3] >= longest - 60), key=lambda t: abs(t[3] - at)), False


def moved_back(body, m):
    """data/city.junctions.json with each check-in contact `m` m back along its track (not before the edge's start)."""
    d = json.loads(body)
    for j in d["junctions"]:
        for c in j.get("contacts", ()):
            if c["kind"] == "in":
                c["at"][1] = max(0, c["at"][1] - round(m * 1000) * c["at"][2])
    return json.dumps(d)


def open_run(page, url, day, line, seed, at, trams=True, core=False, prefer_all=False):
    """The page opened on the run over a line game's route; (the trip, whether it is the whole route) or (None, why)."""
    name, first, last = ends(line)
    trip, whole = pick(day["trips"], name, first, last, at)
    if not trip:
        return None, f"no trip of line {name} from {first} the graph covers"
    # Pause before the first frame as city_run.js does. Waiting for the trip page to load let
    # real time advance the ride before the first measured step. Keep the seed in the address.
    page.goto(f"{url}/?line=city&seed={seed}{'&core=1' if core else ''}")
    page.wait_for_function("() => window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')",
                           timeout=600000)
    if prefer_all:
        page.evaluate("() => { document.getElementById('optPreferAll').checked = true; }")
    page.evaluate("""async url => {
      if (!await window.cityPage.begin(url)) throw Error('signal test trip did not start');
      const A = window.ride;
      A.paused = true;
      if (A.traffic?.feed) A.traffic.feed.auto = false;
    }""", f"?trip={quote(trip[0])}&day={day['date']}&trams={int(trams)}&temp=autumn&weather=dry&traffic=medium")
    ran = page.evaluate("() => window.ride.junctions?.program ?? null")
    if core and (not ran or ran["runs"] != "core"):
        raise SystemExit(f"city_signals: --core, and the page runs today's program: {ran}")
    return trip, whole


def measure(lines, seeds, at, trams=True, in_back=0.0, opts=None, junctions=None, core=False, prefer_all=False):
    from playwright.sync_api import sync_playwright
    from headless import serve, stop_server
    import gpu
    faulthandler.dump_traceback_later(3000, exit=True)
    server, url = serve(0)
    out = {"runs": []}
    try:
        with sync_playwright() as pw:
            browser, renderer = gpu.launch(pw)
            out["browser"], out["renderer"] = browser.version, renderer
            page = browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
            page.set_default_timeout(1500000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            if in_back or junctions:
                def changed(route):
                    r = route.fetch()
                    body = Path(junctions).read_text(encoding="utf-8") if junctions else r.text()
                    route.fulfill(response=r, body=moved_back(body, in_back) if in_back else body)
                page.route("**/data/city.junctions.json", changed)
            page.goto(url + "/tools/bench/batch.html")
            day = page.evaluate(TRIPS)
            out["date"] = day["date"]
            for line in lines:
                for seed in seeds:
                    trip, whole = open_run(page, url, day, line, seed, at, trams, core, prefer_all)
                    if not trip:
                        out["runs"].append({"line": line, "error": whole})
                        print(row(out["runs"][-1]), flush=True)
                        break
                    r = page.evaluate("async (o) => { const { run } = await import('/tools/bench/city_signals.js'); return await run(o); }", opts or {})
                    r.update({"gameLine": line, "seed": seed, "whole": whole, "dep": trip[3]})
                    out["runs"].append(r)
                    print(row(r), flush=True)
            out["errors"] = errors
            browser.close()
    finally:
        stop_server(server)
        faulthandler.cancel_dump_traceback_later()
    return out


def row(r):
    if "error" in r:
        return f"line {r['line']}: {r['error']}"
    h, ha = r["held"], r.get("heldAll", {})
    a, c = r["all"], r["caught"]
    longest = ", ".join(f"{k} {v[0][0]:.0f} s at {v[0][1]} ({v[0][3]}, {v[0][4]})" for k, v in r["reds"].items() if v)
    return (f"line {r['gameLine']} seed {r['seed']} ({r['from']} > {r['to']}{'' if r['whole'] else ', not the whole route'}): {r['km']} km in {r['minutes']} min"
            f"{'' if r['done'] else ' NOT DONE at ' + str(r['atS']) + ' m (' + str(r['pilotWhy']) + ')'}; heads {r['signals']}, stood at {r['metStop']} for {r['waitSum']} s"
            f" (longest {max(r['waits'], default=0)}; at a shared section's entry {r.get('atSection', 0)} s); held signal {h.get('signal', 0)} s (with the stands before moving off {ha.get('signal', 0)} s), tram {h.get('tram', 0)} s, none {h.get('none', 0)} s;"
            f" passed at stop: ours {r['passedAtStop']}, others {r['othersAtStop']}; by hand {r['byHand']}; overlaps {r['overlaps']} s, conflicting groups open {r['conflictsOpen']} s;"
            f" stops {r['stops']['served']}/{r['stops']['done']} (needed {r['stops']['needed']}), late mean {r['devMean']} s, max {r['devMax']} s;"
            f" near trams up to {r['nearMax']}, the latest {r['lateMax']} s ({r['latest']}), their longest stands at a head {r['otherWaits'][:3]};"
            f" stood before a crossing tram {r['crossHeld']} s, stops served from behind {r['servedBehind']}, our collisions {r['collisions']};"
            f" {r['controllers']} controllers ({r['program']['runs']}), {r['stepMs']} ms a second; every tram: {a['passed']} heads passed, {a['stood'] / max(1, a['passed']):.1f} s at each, {a['over60']} stands over 60 s;"
            f" the longest red: {longest}; still in the junction at another's go: cars {c['car']}, walkers {c['walk']} of {c['starts']} starts; {r['wallS']} s")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--time", default="08:00")
    ap.add_argument("--trams", default="1")
    ap.add_argument("--in-back", type=float, default=0.0, help="m every check-in contact is read further back")
    ap.add_argument("--secs", type=float, default=7200.0, help="s of the game's time a run may take (a run not done by then says so)")
    ap.add_argument("--junctions", help="a file the page reads for data/city.junctions.json (a local rebuild)")
    ap.add_argument("--core", action="store_true", help="the controller core runs the junctions (?core=1)")
    ap.add_argument("--prefer-all", action="store_true", help="with --core: trams have preference at every junction (the menu's option)")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    hh, mm = a.time.split(":")
    out = measure([x for x in a.lines.split(",") if x], [int(x) for x in a.seeds.split(",")], int(hh) * 3600 + int(mm) * 60, a.trams != "0", a.in_back, {"secs": a.secs}, a.junctions, a.core, a.prefer_all)
    for e in out.get("errors", []):
        print("page error:", e)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
            f.write("\n")
    bad = [r for r in out["runs"] if "error" in r or not r["done"] or r["passedAtStop"] or r["othersAtStop"] or r["overlaps"] or r["conflictsOpen"] or r["collisions"]]
    return 1 if bad or out.get("errors") else 0


if __name__ == "__main__":
    sys.exit(main())
