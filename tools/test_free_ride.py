# SPDX-License-Identifier: AGPL-3.0-or-later
"""The free ride on the city's tiles (?line=city without review, src/cityDrive.js, src/freeRide.js; #715, #32):
python -P -E tools/test_free_ride.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles). The page opens with no line's file on
the tiles round the tram, the tram stands on the city's rails, drives on over a switch by the leg it lies in, and
takes the other leg once the switch is thrown."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (50.0768 N 14.4895 E: the junction by the Černokostelecká depot, 520 m from the nearest of the five lines' routes)
AT = (4673.84, -1830.48)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


DRIVE = """async () => {
  const A = window.ride, R = A.ride, T = A.tram;
  const G = window.groundTiles;
  const wait = async (f) => { for (let i = 0; i < 200 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  const p0 = R.at(R.s);
  await wait(() => G.lookups.has(G.keyAt(p0[0], p0[1])));
  // (what stands on the tiles, where the build has it, tools/tile_objects.py: with the tiles the ground draws)
  const O = window.tileObjects;
  const objects = () => ({ held: [...O.held.keys()].sort(), drawn: [...G.drawn.keys()].filter((k) => O.at.has(k)).sort(), fetched: { ...O.fetched },
    overhead: O.hasTracks && O.hasFeatures, wire: O.group.children.filter((m) => m.isLineSegments).reduce((n, m) => n + m.geometry.attributes.position.count / 2, 0),
    meshes: O.group.children.length, parts: [...new Set(O.group.children.map((m) => m.userData.part))].sort() });
  if (O) await wait(() => O.settled);
  const objects0 = O ? objects() : null;
  A.paused = true; // (the test steps the simulation itself; the tiles follow the camera with the frames)
  const lookup = window.groundTiles.lookup;
  const here = () => { const p = R.at(R.s); return { s: R.s, edge: R.place.edge, x: p[0], y: p[1], z: p[2], ground: lookup.height(p[0], p[1]) }; };
  const out = { opened: A.opened, objects0, start: here(), car: A.model.userData.cars[0].position.y };
  // (the overhead line at the build's wire height, src/tileOverhead.js: a made-up tile of one track along x at z 200
  // whose points carry the wire, 4.2 m over the rails from x 20 on, and two spans, one where it is low)
  {
    const { pieces, buildOverhead, trackAt } = await import('/src/tileOverhead.js');
    const fields = ['x', 'y', 'z', 'tilt', 'lift', 'wire'], vals = [];
    for (let i = 0; i <= 20; i++) vals.push(i * 2, 0, 0, 0, 0, i < 10 ? 5.34 : 4.2);
    const header = { o: [0, 0, 200], pieces: [[7, 21, 0, 0]] };
    const P6 = pieces(header, Float32Array.from(vals), fields);
    const five = [];
    for (let i = 0; i <= 20; i++) five.push(i * 2, 0, 0, 0, 0);
    const P5 = pieces(header, Float32Array.from(five));
    const sup = [{ kind: 'catenary_pole', x: 6, y: 5, gz: 200, edge: 7, span: 6, side: 1, lat: 5 }, { kind: 'catenary_pole', x: 6, y: -5, gz: 200, edge: 7, span: 6, side: -1, lat: 5 },
      { kind: 'catenary_pole', x: 30, y: 5, gz: 200, edge: 7, span: 30, side: 1, lat: 5 }, { kind: 'catenary_pole', x: 30, y: -5, gz: 200, edge: 7, span: 30, side: -1, lat: 5 }];
    const o6 = buildOverhead(P6, sup), o5 = buildOverhead(P5, sup);
    const ys = (o) => { const a = o.meshes.find((m) => m.isLineSegments).geometry.attributes.position, v = []; for (let i = 0; i < a.count; i++) v.push([a.getX(i), a.getY(i), a.getZ(i)]); return v; };
    const byE = new Map([[7, P6]]);
    out.overheadWire = { at6: trackAt(byE, 7, 6).wire, at30: trackAt(byE, 7, 30).wire, spans6: o6.spans, under6: o6.under, spans5: o5.spans, under5: o5.under,
      low: Math.min(...ys(o6).filter((v) => Math.abs(v[2]) < 1e-6 && v[0] >= 22).map((v) => v[1])), high: Math.min(...ys(o5).filter((v) => Math.abs(v[2]) < 1e-6).map((v) => v[1])),
      poles6: o6.poles, poles5: o5.poles };
  }
  // over the first switch faced, as it lies
  const past = (n, cap = 6000) => { for (let i = 0; i < cap && !(R.place.i > n.piece && R.s > n.s + 25); i++) A.step(0.05); };
  const n1 = R.nextSwitch(4000);
  out.first = n1 && { dist: n1.dist, legs: n1.legs.length, set: n1.set };
  // (the rails' lean under the tram: the edge's cant and cross level, as the tiles' rails are laid)
  let leanMost = 0, leanAt = 0;
  for (let q = R.s; q < R.route.length; q += 5) { const v = R.rollAt(q); if (Math.abs(v) > Math.abs(leanMost)) { leanMost = v; leanAt = q; } }
  out.lean = { most: leanMost, at: leanAt - R.s, here: R.at(leanAt)[3], limit: Math.atan2(0.1, 1.5) };
  // (what stands along the route: the city's stops and signals in the route's order, a post for each; the limit where
  // it stands, at a faced switch and over the whole route)
  const L = A.lists;
  if (L) {
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    let lo = Infinity, hi = 0;
    for (const v of L.limit) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    out.lists = { stops: L.stops.length, names: L.stops.slice(0, 3).map((st) => st.name), signals: L.signals.length, posts: A.posts.children.length,
      ordered: L.stops.every((st, i) => !i || st.target >= L.stops[i - 1].target), start: L.limitAt(R.s), lo, hi,
      atSwitch: n1 ? L.limitAt(n1.s + 2) : null, facing: L.facts.facing, general: L.facts.general, floor: L.facts.smallRadius,
      next: L.nextStop(R.s)?.name ?? null, made: [L.made, R.made] };
  }
  if (!n1) return out;
  const leg1 = n1.legs[n1.set];
  T.eq.setLever(5);
  A.step(0.05, 400); // (20 s on the last drive step)
  out.after20 = { v: T.v, s: R.s - out.start.s };
  past(n1);
  out.took1 = { edge: R.route.pieces[n1.piece + 1].edge, leg: leg1 >> 1, at: here(), wrong: R.place.log.wrong };
  // the next one thrown to its other leg
  const n2 = R.nextSwitch(4000);
  out.second = n2 && { dist: n2.dist, legs: n2.legs.length, set: n2.set };
  if (!n2) return out;
  const want = n2.legs[(n2.set + 1) % n2.legs.length];
  out.thrown = R.throwNext(null, 4000);
  out.routed = R.route.pieces[n2.piece + 1].entry === want;
  past(n2);
  out.took2 = { edge: R.route.pieces[n2.piece + 1].edge, leg: want >> 1, lies: n2.sw.set === want, at: here(), wrong: R.place.log.wrong, passed: R.place.log.passed };
  // braked to a stand
  T.eq.setLever(-5);
  A.step(0.05, 600);
  out.stopped = { v: T.v, at: here() };
  // (the frames bring the tiles round where it stands)
  const p1 = R.at(R.s);
  out.followed = await wait(() => G.lookups.has(G.keyAt(p1[0], p1[1])) && G.drawn.has(G.keyAt(p1[0], p1[1])));
  out.stopped.at = here();
  if (O) { await wait(() => O.settled); out.objects1 = objects(); }
  await new Promise((ok) => setTimeout(ok, 300));
  out.panel = document.getElementById('rideBox').textContent;
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    if not os.path.exists(os.path.join(serve.ROOT, "data", "tiles.json")):
        print("no data/tiles.json: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors, asked = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda q: asked.append(q.url))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&at={AT[0]},{AT[1]}", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=120000)
            r = page.evaluate(DRIVE)
            browser.close()
        line_files = [u for u in asked if "/data/line" in u and "lines.json" not in u]

        def check(ok, what):
            if not ok:
                fails.append(what)

        def on_rail(h, what):
            check(150 < h["z"] < 400, f"{what}: the rail at {h['z']} m")
            check(h["ground"] is None or abs(h["z"] - h["ground"]) < 0.6, f"{what}: the rail at {h['z']:.2f} m, the ground {h['ground']}")
        check(not line_files, f"a line's file read: {line_files[:3]}")
        check(1 <= r["opened"]["tiles"] <= 4, f"the page opened on {r['opened']['tiles']} tiles (the tram's, four at most)")
        check(abs(r["start"]["x"] - AT[0]) < 80 and abs(r["start"]["y"] - AT[1]) < 80, f"the tram starts at {r['start']}")
        on_rail(r["start"], "the start")
        check(abs(r["car"] - r["start"]["z"]) < 2.5, f"the car's body at {r['car']:.2f} m over a rail at {r['start']['z']:.2f} m")
        check(r.get("first"), "no switch faced within 4 km of the start")
        if r.get("took1"):
            check(3 < r["after20"]["v"] < 20 and r["after20"]["s"] > 40, f"20 s on drive: {r['after20']}")
            check(r["took1"]["edge"] == r["took1"]["leg"] and r["took1"]["wrong"] == 0, f"the first switch as it lay: {r['took1']}")
            on_rail(r["took1"]["at"], "past the first switch")
        check(r.get("second"), "no second switch faced within 4 km")
        if r.get("took2"):
            check(r["thrown"] and r["routed"], f"the switch thrown: {r['thrown']}, the route by its new leg: {r['routed']}")
            t = r["took2"]
            check(t["edge"] == t["leg"] and t["lies"] and t["wrong"] == 0 and t["passed"] >= 2, f"the thrown switch's leg taken: {t}")
            on_rail(t["at"], "past the thrown switch")
            check(r["followed"] and r["stopped"]["at"]["ground"] is not None, f"the tiles did not follow the tram to {r['stopped']['at']}")
            on_rail(r["stopped"]["at"], "where it stands")
            check(r["start"]["ground"] is not None, "no ground under the start")
            check(abs(r["stopped"]["v"]) < 0.05, f"braked for 30 s: {r['stopped']['v']} m/s")
            check("km/h" in r["panel"] and "edge" in r["panel"], f"the panel: {r['panel']!r}")
        if r.get("objects0"):
            check(r["objects0"]["fetched"]["tiles"] <= 12, f"the objects of {r['objects0']['fetched']['tiles']} tiles fetched before the ride began (the window round the tram alone)")
        for name in ("objects0", "objects1"):
            o = r.get(name)
            if o:
                check(o["held"] == o["drawn"], f"{name}: the tiles with objects held {o['held']}, drawn {o['drawn']}")
                check(not o["held"] or (o["meshes"] > 0 and set(o["parts"]) <= {"buildings", "trees", "rail", "furniture", "catenary"}), f"{name}: {o['meshes']} meshes of {o['parts']}")
        o0 = r.get("objects0")
        if o0 and o0["overhead"]:
            # (the overhead line over the tiles' tracks: the contact wire, the spans of the supports the build stood, their poles)
            check(o0["wire"] > 100 and o0["fetched"]["spans"] > 10 and o0["fetched"]["poles"] > 10 and "catenary" in o0["parts"],
                  f"the overhead line at the start: {o0['wire']} pieces of wire, {o0['fetched']['spans']} spans, {o0['fetched']['poles']} poles")
        w = r["overheadWire"]
        # (the wire at the height the track's points carry: 4.2 m over the rails where the build lowered it, 5.34 m on
        # data without it; the span where it is low left out with its poles, the other drawn)
        check(abs(w["at6"] - 5.34) < 1e-5 and abs(w["at30"] - 4.2) < 1e-5 and abs(w["low"] - 204.2) < 1e-4 and abs(w["high"] - 205.34) < 1e-4,
              f"the tiles' wire by its points' height: {w}")
        check((w["spans6"], w["under6"], w["poles6"]) == (1, 1, 2) and (w["spans5"], w["under5"], w["poles5"]) == (2, 0, 4), f"the spans under a low wire: {w}")
        if r.get("objects1"):
            check(r["objects1"]["fetched"]["tiles"] > r["objects0"]["fetched"]["tiles"], f"no tile's objects fetched on the way: {r['objects1']['fetched']}")
        else:
            print("(no buildings in data/tiles.json: the tiles' objects not checked)")
        le = r.get("lean")
        if le:
            check(0.002 < abs(le["most"]) <= le["limit"] + 1e-9 and le["here"] == le["most"], f"the rails' lean along the route: {le}")
        li = r.get("lists")
        if li:
            check(li["stops"] >= 1 and li["ordered"] and li["next"], f"the stops along the route: {li['stops']}, in order {li['ordered']}, the next {li['next']}")
            check(li["posts"] == li["stops"] + li["signals"], f"{li['posts']} posts for {li['stops']} stops and {li['signals']} signals")
            check(li["floor"] <= li["lo"] and li["hi"] <= li["general"] and li["floor"] <= li["start"] <= li["general"], f"the limits {li['lo']}-{li['hi']} km/h, {li['start']} at the start (the rules: {li['floor']}-{li['general']})")
            check(li["atSwitch"] is None or li["atSwitch"] <= li["facing"], f"{li['atSwitch']} km/h at a faced switch, the rule {li['facing']}")
            check(li["made"][0] == li["made"][1], f"the lists of route {li['made'][0]}, the ride's {li['made'][1]}")
            check("limit" in r.get("panel", "limit") and "next stop" in r.get("panel", "next stop"), f"the panel: {r.get('panel')!r}")
        else:
            fails.append("the ride has no lists: data/city.placement.json or data/truth.json not read")
        check(not errors, f"page errors: {errors[:3]}")
        print(json.dumps(r))
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("free ride on the city's tiles:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
