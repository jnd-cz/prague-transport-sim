# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether a tram that comes to a signal head off any timetabled route is given it and its call is taken (#1607): a
free ride on the city's page is stood on a track before the head, its next switch laid for one leg, driven at 6 m/s to
3 m before the stop line and held there.

    python -I tools/heavy.py --expect 4m "#1607 head calls" -- python -P -E tools/bench/head_calls.py [--json OUT] [--shots DIR]
        [--data DIR]
    python -P -E tools/bench/head_calls.py --place NAME=EDGE,OFF,DIR,HEAD,LEG [--place ...]

A place: the edge, metres along it and way the ride starts, the head's id (data/city.heads.json, or its OSM node alone:
the head of that node nearest ahead) and the edge the ride leaves the fork by (0: as the switch lies; the switch is laid
for it again wherever a contact throws it). With none, the two places of the players' notes of 23 and 25 December 2026.

Per place: `given` whether the route has the head, `line` m from the start to its stop line, `calledAt` how far before it the
call was registered (null: not on the way), `handAfter` s of standing till it was called by hand, `goAfter` s of
standing till go (null: not in 180 s; the wait goes on that long), `onLeg` whether the ride still leaves by its leg,
`why` the controller's line as F8 shows it, `lamps` the numbered switch lamps within 25 m of the line.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

# name: (edge, m, dir, head's node, the edge it leaves the fork by)
PLACES = {
    "Smíchovské nádraží, the loop's other leg": (646, 1.0, 1, "8461434480", 651),
    "Smíchovské nádraží, the leg on record": (646, 1.0, 1, "8461434480", 652),
    "Vinice, from the south": (2102, 68.0, -1, "1826281329", 2100),
    "Vinice, from the loop": (2098, 1.0, 1, "1826281329", 2100),
}

DRIVE = """async ([node, leg]) => {
  const A = window.ride, G = A.game, R = A.ride, J = A.junctions, h = 1 / 30;
  A.paused = true; A.pilot = null;
  const graph = R.graph, find = () => {
    const near = [];
    for (const d of G.lists.placement.signals) {
      if (d.drop || !(String(d.id).endsWith('/' + node) || `${String(d.id).split('/').pop()}@${d.at[0]}${d.dir > 0 ? '+' : '-'}` === node)) continue;
      const p = graph.pointAlong(d.at[0], 0, d.at[1]), pts = [];
      for (let s = R.s; s < Math.min(R.end, R.s + 250); s += 0.5) { const q = R.at(s); pts.push([Math.hypot(q[0] - p[0], q[1] - p[1]), s]); }
      pts.sort((a, b) => a[0] - b[0]);
      if (pts.length) near.push({ d, off: pts[0][0], s: pts[0][1] });
    }
    return near.sort((a, b) => a.off - b.off)[0];
  };
  // (the contact in the wire throws the switch too, as the controller stands: laid for the leg again where it did)
  const fork = leg ? R.route.pieces.find((p) => p.s1 > R.s && p.facing?.legs.some((l) => l >> 1 === leg))?.facing : null;
  const lay = (n) => {
    const l = fork?.legs.find((x) => x >> 1 === leg);
    if (!fork || fork.set === l) return;
    fork.request(l, fork.lock ?? null); if (n) A.step(h, n); R.remake();
  };
  lay(90); A.step(h, 2);
  const at = find();
  if (!at) return { error: 'no head of the node ahead' };
  const line = at.s, sig = () => G.signals.find((x) => x.key.startsWith(String(at.d.id).split('/').pop() + '@') && Math.abs(x.s - line) < 12);
  const out = { line: +(line - R.s).toFixed(1), lineOff: +at.off.toFixed(1), leaves: R.route.pieces.filter((p) => p.s0 >= line - 1 && p.s0 < line + 40).map((p) => p.edge),
    given: !!sig(), key: sig()?.key ?? null, goDir: sig()?.goDir ?? null, calledAt: null, handAfter: null, goAfter: null, contact: null, why: null };
  const stop = (sig()?.s ?? line) - 3;
  const called = () => { const x = sig(); return !!x && J.called(x.jn); };
  for (let k = 0; k < 3000 && R.s < stop - 0.05; k++) {
    A.tram.v = Math.min(6, Math.max(0.3, (stop - R.s) / 1.5));
    A.step(h); lay(0);
    if (out.calledAt === null && called()) out.calledAt = +(sig().s - R.s).toFixed(1);
  }
  const x = sig();
  out.contact = x ? J.bind(R.route).points.find((p) => p.sig === x.jn && p.kind === 'in')?.cid ?? null : null;
  out.why = x ? J.describe(x.jn) : null;
  out.stoodAt = +(line - R.s).toFixed(1);
  const was = called();
  for (let t = 0; t < 180; t += h) {
    A.tram.v = 0; A.step(h); lay(0);
    if (!was && out.handAfter === null && called()) out.handAfter = +t.toFixed(1);
    if (out.shot === undefined && t > 12) { out.shot = true; if (window.__hold) break; }
    if (sig() && sig().state === 'go') { out.goAfter = +t.toFixed(1); break; }
  }
  const face = J.heads.find((q) => q.key === (x?.key ?? '')) ?? J.heads.find((q) => Math.hypot(q.x - R.at(line)[0], q.y - R.at(line)[1]) < 12);
  out.face = face ? J.face(face, G) : null;
  out.lamps = G.lists.placement.switches.filter((w) => w.lamp && w.number && w.lampOf === undefined && Math.hypot(w.lamp[0] - R.at(line)[0], w.lamp[1] - R.at(line)[1]) < 25).map((w) => [w.trunk, w.number]);
  delete out.shot;
  if (leg) out.onLeg = R.route.pieces.some((p) => p.edge === leg && p.s0 >= line - 1);
  return out;
}"""


def built(page, folder):
    """The page reads the files a build wrote into `folder` in place of data/'s."""
    for f in sorted(Path(folder).glob("city.*.json")):
        if not f.is_symlink():
            page.route(f"**/data/{f.name}*", lambda route, _, f=f: route.fulfill(body=f.read_bytes(), content_type="application/json"))


def measure(places, shots=None, data=None):
    from playwright.sync_api import sync_playwright
    from headless import serve, stop_server
    import gpu
    server, url = serve(0)
    out = {"places": {}, "errors": []}
    try:
        with sync_playwright() as pw:
            browser, _ = gpu.launch(pw)
            for name, (e, m, d, node, leg) in places.items():
                page = browser.new_page(viewport={"width": 1280, "height": 745}, locale="en-US")
                page.set_default_timeout(300000)
                page.on("pageerror", lambda x: out["errors"].append(str(x)))
                if data:
                    built(page, data)
                page.goto(f"{url}/?line=city&place={e},{m}&dir={d}&trams=0&traffic=off&radio=0&seed=1&day=2026-10-21&time=17:08")
                page.wait_for_function("() => window.ride?.game?.lists && window.ride.junctions")
                r = page.evaluate(DRIVE, [node, leg])
                out["places"][name] = r
                print(f"{name}: {json.dumps(r, ensure_ascii=False)}", flush=True)
                if shots:
                    Path(shots).mkdir(parents=True, exist_ok=True)
                    page.wait_for_timeout(4000)
                    page.screenshot(path=str(Path(shots) / f"{list(places).index(name) + 1}.png"))
                page.close()
            browser.close()
    finally:
        stop_server(server)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--place", action="append", default=[], help="NAME=EDGE,OFF,DIR,HEAD,LEG")
    ap.add_argument("--json")
    ap.add_argument("--shots", help="a folder for a picture of each place, the tram standing at the head")
    ap.add_argument("--data", help="a folder of built city.*.json files read in place of data/'s (a rule before its rebuild)")
    a = ap.parse_args(argv)
    places = {}
    for p in a.place:
        name, _, v = p.rpartition("=")
        e, m, d, node, leg = v.split(",")
        places[name or v] = (int(e), float(m), int(d), node, int(leg))
    out = measure(places or PLACES, a.shots, a.data)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 1 if out["errors"] or any("error" in r for r in out["places"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
