# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whose track the trams rest on at the termini, their order there and what the driver is told (#1608):
python -P -E tools/test_terminus_tracks.py [--root CHECKOUT] [--counts] (its own server on a free port; needs data/ with
the city's tiles, data/city.rests.json, data/city.routes.json and data/tram.gtfs.zip). --counts: only the table per
terminus of the pinned feed's first day, no check.

The maintainer (2026-12-24, #733): the player's tram always takes its own line's track at a terminus where a fact names
it, even when it then waits behind its own line, and the page says whom it stands behind and when that tram leaves.
- Over the day (tools/bench/terminus_tracks.js, src/cityRuns.js Fleet): the trams on a track a fact gives another line,
  at most THEIRS, and the pairs resting in the wrong order, at most WRONG; with each of DRIVEN the player's, no rest of
  it off its line's track where a fact names one, and nobody held longer for it.
- The next run stays behind a late player (the notes of 25 December: 26/19 563 s late, 26/20 before it): held up by a
  car, out of the player's reach and back, it is never before the player's front.
- Line 18 at Vozovna Pankrac rests on the outer track, and on the inner only where that is full (the maintainer, 2026-12-29):
  its trips end at that track's platform D and not the timetable's B. Counted over the day and driven on the page, with
  the fact written into data/city.rests.json as tools/loop_rests.py does where the built file has it not yet.
- Beside a full terminus (Olsanske hrbitovy, Vozovna Pankrac) no tram is taken off the track where its trip was cut
  short behind the queue, and at Vozovna Pankrac none stands across the way out of those before it, which held line 18
  for good (over JAM s late).
- A queue over a terminus's entry switch makes nobody leave late, and a tram on another line's track by a fact fits there.
- A tram held up on its way in keeps its delay past a reversal, and its layover takes it up; one whose place the player's
  takes back to where it cannot stand waits, its time standing.
- On the page: run 17/2 of the note at Brezineveska rests on line 17's outer track, and the top bar names the tram it
  waits behind and its departure, in both languages, as text, in one row clear of the button to skip the wait and the minimap."""
import argparse
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import Quiet  # noqa: E402

NEEDS = ["tiles.json", "city.routes.json", "city.rests.json", "tram.gtfs.zip"]
JAM = 600                     # s (at most 554 on the pinned day; 2,393 and more where they block each other)
THEIRS, WRONG = 1, 1          # (the pinned feed of 2026-10-21; 86 and 1 before #1608)
DRIVEN = ["17/2", "3/2", "30/5", "8/7"]
LINE18 = ["18/3", "18/4"]     # (18/3 on the outer track at every turn there, 18/4 on both)
DEPOT, TURN = "Vozovna Pankrác", "U866Z2P>U866Z1P"
DRIVE18, DRIVE18_STOP = "18_18622_260921", "Vozovna Pankrác"   # (18/3, from the stop before, there at 12:05)
NOTE, NOTE_STOP = "17_38949_261007", "Kobylisy"   # (the note of 20 December at Brezineveska)

COUNT = """async () => {
  const { termini } = await import('/tools/bench/terminus_tracks.js');
  return termini(window.ride.trams.fleet);
}"""

OURS = """async (run) => {
  const { termini } = await import('/tools/bench/terminus_tracks.js'), { Fleet } = await import('/src/cityRuns.js');
  const F = window.ride.trams.fleet, truth = await (await fetch('/data/truth.json')).json();
  const v = F.vehicles.filter((x) => `${x.line}/${x.run}` === run).sort((a, b) => b.trips.length - a.trips.length)[0];
  const G = new Fleet(F.ways, [...F.shapes.values()], F.day, { rests: F.rests, single: truth.singleCars, limits: F.limits, ours: v.trips[0].id });
  const r = termini(G), o = G.vehicles.find((x) => x.trips[0].id === v.trips[0].id);
  return { run, ...r.ours, held: Math.round(o.held), stats: r.stats };
}"""

# line 18's day by the plan, each of LINE18 the player's: its rests at DEPOT by track, and where its run's trips end there
PLAN18 = """async ([runs, place]) => {
  const { termini } = await import('/tools/bench/terminus_tracks.js'), { Fleet, Ways } = await import('/src/cityRuns.js'), { runRoute, forward } = await import('/src/cityRun.js');
  const F = window.ride.trams.fleet, get = async (f) => (await fetch(`/data/${f}`)).json(), truth = await get('truth.json'), rests = await get('city.rests.json');
  const make = (ours) => new Fleet(F.ways, [...F.shapes.values()], F.day, { rests, single: truth.singleCars, limits: F.limits, ours });
  const D = make(null), out = { by: rests.places.find((p) => p.name === place).lines['18'].by, day: termini(D).at[place], stats: D.restStats().places[place], runs: {} };
  for (const run of runs) {
    const v = D.vehicles.find((x) => `${x.line}/${x.run}` === run), id = v.trips[0].id, G = make(id), plan = G.plan(G.vehicles.find((x) => x.trips[0].id === id));
    const rec = runRoute(F.day, F.shapes, forward(Ways, F.g, F.ways.way), id, Infinity, plan).rec, L = F.g.length, e = rec.edges;
    out.runs[run] = { ...termini(G).ours, trips: rec.trips.length, of: v.trips.length,
      ends: rec.turns.filter((t) => t.place === place).map((t) => [t.how, t.track, rec.stops.filter((s) => s[4] === t.after).at(-1)[0]]),
      // (each piece going on where the last one's edge ends)
      breaks: e.slice(1).filter((q, i) => Math.abs(e[i][3] - (e[i][1] > 0 ? L[e[i][0]] : 0)) > 1.1 || Math.abs(q[2] - (q[1] > 0 ? 0 : L[q[0]])) > 1.1).length };
  }
  return out;
}"""

FOLLOW = """async (o) => { const { follow } = await import('/tools/bench/terminus_tracks.js'); return follow(window.ride.trams.fleet, o); }"""
FULL = """async (o) => { const { full } = await import('/tools/bench/terminus_tracks.js'); return full(window.ride.trams.fleet, o); }"""

LATE = """async (list) => {
  const { shut, delayed, hidden } = await import('/tools/bench/terminus_tracks.js'), F = window.ride.trams.fleet;
  return { shut: shut(F), delayed: list.map((o) => [o.place, delayed(F, o)]), hidden: hidden(F) };
}"""
HELD_UP = [{"place": "Spojovací"}, {"place": "Sídliště Řepy"}, {"place": "Pankrác", "turns": True, "hold": 1200}]   # (the last past a reversal, longer than its layover)

# whom the hint names where the tram we give way to is nearer than the one ahead, and what it says of a late one
NEARER = """async () => {
  const G = window.ride.game, T = G.trams, { chipsOf } = await import('/src/chips.js'), i18n = await import('/src/i18n.js');
  const own = ['yieldAhead', 'leaves', 'meYield', 'aheadOf'].map((k) => [k, Object.getOwnPropertyDescriptor(T, k)]), out = { late: {} };
  const put = (k, value) => Object.defineProperty(T, k, { value, configurable: true, writable: true });
  put('meYield', { at: 0, to: 'yield' }); put('aheadOf', 'ahead'); put('leaves', (u) => ({ line: '1', run: u, dep: G.clock - 120, late: 180, m: 0 }));
  put('yieldAhead', () => 9);
  out.yield = G.waitsBehind(9)?.run ?? null;
  put('yieldAhead', () => 20);
  out.ahead = G.waitsBehind(9)?.run ?? null;
  for (const [k, d] of own) { delete T[k]; if (d) Object.defineProperty(T, k, d); }
  const was = G.waitsBehind, gap = G.tramAheadGap, lang = i18n.getLang(), near = { st: null, sw: null, ct: null, ahead: null, ready: false, touch: false };
  G.tramAheadGap = () => 12;
  for (const late of [0, 180]) {
    G.waitsBehind = () => ({ line: '17', run: '17/1', dep: 30660, late, m: 0, gap: 12 });
    out.late[late] = ['cs', 'en'].map((l) => { i18n.setLang(l); return chipsOf(G, true, near).find((c) => c.id === 'tram')?.text; });
  }
  i18n.setLang(lang); G.waitsBehind = was; G.tramAheadGap = gap;
  return out;
}"""

# the run driven by the autopilot into its terminus: whom the top bar has it wait behind, in both languages
HINT = """async ([dt, n, acc]) => {
  const A = window.ride, G = A.game;
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); G.pilot = A.pilot; }
  const { chipsOf } = await import('/src/chips.js'), i18n = await import('/src/i18n.js');
  acc.said ??= {}; acc.steps ??= 0;
  const near = { st: null, sw: null, ct: null, ahead: null, ready: false, touch: false };
  for (let i = 0; i < n && !acc.done; i++) {
    A.step(dt);
    acc.steps++;
    if (i % 20) continue;
    const w = G.waitsBehind?.() ?? null;
    if (w) {
      const lang = i18n.getLang();
      const text = {};
      for (const l of ['cs', 'en']) { i18n.setLang(l); text[l] = chipsOf(G, true, near).find((c) => c.id === 'tram')?.text ?? null; }
      i18n.setLang(lang);
      acc.said[w.run] ??= { dep: w.dep, clock: Math.round(G.clock), gap: Math.round(w.gap), ...text };
    }
    acc.track ??= G.restTrack?.() ?? null;
    acc.last ??= G.stops[G.nextStop]?.last ? G.nextStop : null;
    const h = G.restHold();
    if (h && Math.abs(h.s - G.tram.s) < 5 && G.tram.v < 0.05) { acc.stood = { clock: Math.round(G.clock), until: h.until }; acc.done = true;
      const p = A.ride.route.placeAt(G.tram.s), e = G.stops[acc.last]; acc.end = { id: e?.id, done: !!e?.done, edge: p.edge, penalties: Object.keys(G.penalties || {}) }; }
  }
  acc.clock = Math.round(G.clock);
  acc.done ||= acc.steps > 60000;
  return acc;
}"""

# the hints as the page draws them there: how many rows, whether the button to skip the wait or the minimap covers one, and a run's name
# with a tag in it, which stays text
DRAWN = """async () => {
  const G = window.ride.game, frame = () => new Promise((r) => setTimeout(r, 1300)), chips = () => [...document.querySelectorAll('#assist .chip')];
  const was = G.waitsBehind, gap = G.tramAheadGap;
  G.tramAheadGap = () => 12;
  G.waitsBehind = () => ({ line: '17', run: '17/<b>1</b>', dep: 30660, m: 0, gap: 12 });
  window.headlessDraw = undefined;
  await frame(); await frame();
  const box = chips().map((c) => c.getBoundingClientRect()), b = document.getElementById('skipWait')?.getBoundingClientRect(), m = document.getElementById('minimap').getBoundingClientRect();
  const out = { chips: chips().map((c) => c.textContent), rows: new Set(box.map((r) => Math.round(r.top))).size, button: !!b?.height,
    under: b?.height ? box.filter((r) => r.bottom > b.top && r.top < b.bottom).length : 0,
    map: m.height ? box.filter((r) => r.right > m.left && r.left < m.right && r.bottom > m.top && r.top < m.bottom).length : 0, tags: document.querySelectorAll('#assist b').length };
  G.waitsBehind = was; G.tramAheadGap = gap;
  return out;
}"""


def with_fact(rests):
    """data/city.rests.json with line 18's fact (data/truth.json loopTracks) as tools/loop_rests.py writes it, for a built file
    from before it: the same where the file has it."""
    p = next(p for p in rests["places"] if p["name"] == DEPOT)
    line, names = p["lines"]["18"], [t["name"] for t in p["tracks"]]
    if line["by"] != "fact":
        outer, inner = names.index("outer"), names.index("inner")
        line.update(track=outer, overflow=[inner], by="fact")
        p["turns"][TURN] = sorted([outer, inner])
        p["off"][TURN][str(outer)]["stop"] = "U866Z4P"
    return rests


def table(at):
    for k, o in sorted(at.items()):
        print(f"  {k}: {o['rests']} rests, own {o['own']}, its overflow {o['over']}, another line's by a fact {o['theirs']}, another {o['free']}, spare {o['spare']}, wrong order {o['wrong']}; "
              + ", ".join(f"{line} {by}" for line, by in sorted(o["by"].items())))


def main_test(base, root, counts=False):
    errors, fails = [], []
    with open(os.path.join(root, "data", "city.rests.json"), encoding="utf-8") as f:
        fact18 = json.dumps(with_fact(json.load(f)))

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode(), flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&radio=0&at=3203,3902")
        page.wait_for_function("() => window.ride && window.ride.trams")
        page.evaluate("() => { window.ride.paused = true; window.headlessDraw = false; }")
        r = page.evaluate(COUNT)
        table(r["at"])
        print("  " + json.dumps(r["stats"]))
        if counts:
            browser.close()
            return []
        theirs, wrong = (sum(o[k] for o in r["at"].values()) for k in ("theirs", "wrong"))
        check(sum(o["rests"] for o in r["at"].values()) > 5000, "the day's rests counted")
        check(theirs <= THEIRS, f"trams on a track a fact gives another line: {theirs} (at most {THEIRS})")
        check(wrong <= WRONG, f"pairs resting in the wrong order: {wrong} (at most {WRONG}) {r['pairs'][:5]}")
        for run in DRIVEN:
            o = page.evaluate(OURS, run)
            check(o["named"] > 0 and o["own"] == o["named"], f"{run} the player's: {o['own']} of {o['named']} rests on its line's track where a fact names it {o['off']}")
            check(o["held"] <= 60 and o["stats"]["held"] <= r["stats"]["held"] + 1, f"{run} the player's: held {o['held']} s, {o['stats']['held']} of the day's trams held")
        f = page.evaluate(FOLLOW, {"trip": "26_20805_261012", "next": "26/20", "late": 563})
        check(f["near"] > 0 and f["dropped"] > 0, f"the next run came up behind the late player and fell out of its reach: {f}")
        check(f["ahead"] is None, f"the next run never before the late player: {f['ahead']} m")
        for place, hour in (("Olšanské hřbitovy", 15), (DEPOT, 15), (DEPOT, 9)):
            g = page.evaluate(FULL, {"place": place, "from": hour * 3600, "secs": 3600})
            check(g["most"] > 1 and g["gone"] == 0, f"trams taken off the track beside {place} from {hour}:00 for an hour: {g['gone']} {g['ex']} (past a reversal {g['turned']})")
            if place == DEPOT:
                check(g["late"] < JAM, f"none stands for good there: the latest {g['late']} s behind (under {JAM})")
        x = page.evaluate(LATE, HELD_UP)
        print("  " + json.dumps(x))
        check(x["shut"]["stands"] > 1000 and x["shut"]["late"] == 0 and x["shut"]["theirs"] == 0,
              f"a queue over an entry switch makes nobody late, and a tram on another line's track fits there: {x['shut']}")
        *ups, (_, o) = x["delayed"]
        check(bool(o) and o["dropped"] == 1 and (o["seen"] or 0) > 300 and (o["left"] or 0) > 300, f"held up past what its layover takes up, it is late still past a reversal: {o}")
        for place, o in ups:
            check(bool(o) and o["held"] > 200 and o["seen"] is not None and o["seen"] > 100, f"{o and o['run']} held up into {place} comes in late still: {o}")
            check(bool(o) and o["left"] is not None and o["left"] < 30, f"and its layover there takes the delay up: leaves {o and o['left']} s after its time")
        check(x["hidden"] == "behind", f"a tram with no place behind the one before it waits, its time standing: {x['hidden']}")
        page.route("**/data/city.rests.json*", lambda route: route.fulfill(status=200, content_type="application/json", body=fact18))
        o = page.evaluate(PLAN18, [LINE18, DEPOT])
        d18, every = o["day"], [e for x in o["runs"].values() for e in x["ends"]]
        print("  " + json.dumps(o))
        check(o["by"] == "fact" and d18["own"] > d18["over"] > 0 and d18["own"] + d18["over"] == d18["rests"] and d18["wrong"] == 0,
              f"line 18 at {DEPOT} on the outer track, on the inner where that is full: {d18}")
        check(all(x["over"] + x["own"] == x["named"] > 0 and x["trips"] == x["of"] and x["breaks"] == 0 for x in o["runs"].values()), f"each run of {LINE18} driven to its end, on those tracks")
        check({tuple(e) for e in every} == {("plan", "outer", "U866Z4P"), ("plan", "inner", "U866Z2P")}, f"their trips end at the platform of the track they rest on: {every}")
        date = page.evaluate("() => window.ride.trams.fleet.day.date")
        stop18, stop = (page.evaluate("""([id, name]) => { const D = window.ride.trams.fleet.day, i = D.trips.findIndex((t) => t[0] === id), c = D.calls[i];
          for (let k = c.length / 2 - 1; k >= 0; k--) if (D.names[c[2 * k]] === name) return k - 1; return 0; }""", x) for x in ([DRIVE18, DRIVE18_STOP], [NOTE, NOTE_STOP]))
        page.goto(f"{base}/index.html?line=city&radio=0&traffic=off&trip={DRIVE18}&day={date}&stop={stop18}")
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.ride.line")
        acc = {}
        while not acc.get("done"):
            acc = page.evaluate(HINT, [0.05, 4000, acc])
        print("  " + json.dumps(acc))
        t18, end = acc.get("track") or {}, acc.get("end") or {}
        check(t18.get("track") == "outer" and t18.get("own") and t18.get("by") == "fact", f"18/3 driven rests on line 18's outer track, by the fact: {t18}")
        check(end.get("id") == "U866Z4P" and end.get("done") and end.get("edge") == json.loads(fact18)["places"][[p["name"] for p in json.loads(fact18)["places"]].index(DEPOT)]["tracks"][1]["edge"],
              f"having let its passengers off at that track's platform D: {end}")
        page.unroute("**/data/city.rests.json*")
        page.goto(f"{base}/index.html?line=city&radio=0&traffic=off&trip={NOTE}&day={date}&stop={stop}")
        page.wait_for_function("() => window.ride && window.ride.game && window.ride.ride.line")
        acc = {}
        while not acc.get("done"):
            acc = page.evaluate(HINT, [0.05, 4000, acc])
        print("  " + json.dumps(acc))
        check((acc.get("track") or {}).get("track") == "outer" and acc["track"]["by"] == "fact" and acc["track"]["own"], f"17/2 rests on line 17's outer track, by the fact: {acc.get('track')}")
        said = acc["said"]
        check(bool(said) and all(x["cs"] and run in x["cs"] and x["en"] and run in x["en"] and f":{x['dep'] // 60 % 60:02d}" in x["cs"] for run, x in said.items()),
              f"the top bar names the tram it waits behind and its departure: {said}")
        check(all(run.startswith("17/") for run in said), "and that is its own line's")
        h = page.evaluate(NEARER)
        check(h["yield"] == "yield" and h["ahead"] == "ahead", f"the hint names the nearer of the tram ahead and the one we give way to: {h}")
        check(h["late"]["0"][0] == "Čekáte za 17/1, odjíždí 8:31 · 12 m" and "zpoždění" in h["late"]["180"][0] and "late" in h["late"]["180"][1], f"and says of a late one that it is: {h['late']}")
        d = page.evaluate(DRAWN)
        check(any("<b>1</b>" in c for c in d["chips"]) and d["tags"] == 0, f"the hint is written as text: {d['chips']}")
        check(d["rows"] == 1 and d["button"] and d["under"] == 0 and d["map"] == 0, f"the hints in one row, none under the button to skip the wait or the minimap: {d}")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=serve.ROOT, help="the checkout to serve (default this one; another: the base's numbers)")
    ap.add_argument("--counts", action="store_true", help="the table per terminus alone, no check")
    args = ap.parse_args()
    if not all(os.path.exists(os.path.join(args.root, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=args.root))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}", args.root, args.counts)
    finally:
        server.shutdown()
    print("the termini's tracks:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
