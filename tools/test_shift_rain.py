# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line game's shift in rain starts (#1188, #1315): python -P -E tools/test_shift_rain.py [--line 23] [--seeds 1,2]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). Line 23 in rain, seeds 1 and 2, driven as
the seeded checks drive it (tools/bench/u3.js, its autopilot; drawing off, as tools/headless.py has it): the drive
reaches AT m along the route within START s, and the page throws nothing. In the second pack's compare both seeds
stopped at the start: the shift's programs were awaited with renderer.compileAsync, whose poll in a timer threw on a
material disposed meanwhile ("Cannot read properties of undefined (reading 'isReady')"), past the caller's try, and
never settled (src/main.js compileAhead now).
compileAhead reads three.js's own record of a material's program (`currentProgram`, `isReady`), which is no public
interface (#1006): on the line's page and on the shift's scene every compiled material must have both, and a program
held back HELD ms must hold compileAhead back as long. Without them it would take every material as done and wait for none.
"""
import argparse
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = 300  # s: the drive to AT done by then
AT = 1500     # m along the route the drive goes
HELD = 400    # ms a program is said not to be ready

RUN = """async ([seed, most, at]) => {
  // (the seeded checks' own drive, tools/bench/u3.js, as the rain check runs it, to `at` m along the route)
  const t0 = performance.now(), { run } = await import('/tools/bench/u3.js');
  const done = run(seed, { weather: 'rain', stopAt: at }).then((r) => ({ ok: true, steps: r.steps, s: Math.round(window.game.tram.s) }),
    (e) => ({ ok: false, why: String(e?.message || e) }));
  const r = await Promise.race([done, new Promise((ok) => setTimeout(() => ok({ ok: false, why: 'timeout' }), most * 1000))]);
  return { ...r, ms: Math.round(performance.now() - t0), shown: document.getElementById('menu').classList.contains('hidden'),
    weather: window.game?.opts?.weather ?? null };
}"""

# a material disposed while the programs are awaited (its renderer properties empty: no program), for three's
# compileAsync and for src/compileAhead.js: what each does, in at most 5 s
HAZARD = """async () => {
  const THREE = await import('three'), { compileAhead } = await import('/src/compileAhead.js'), R = window.renderer;
  const scene = () => {
    const s = new THREE.Scene(), cam = new THREE.PerspectiveCamera(60, 1, 0.1, 100), mats = [];
    for (let i = 0; i < 6; i++) {
      const m = new THREE.MeshStandardMaterial({ color: 0x404040 + i });
      m.customProgramCacheKey = () => `hazard-${i}-${performance.now()}`;
      m.onBeforeCompile = (sh) => { sh.fragmentShader = `// ${i} ${performance.now()}
` + sh.fragmentShader; };
      s.add(new THREE.Mesh(new THREE.BoxGeometry(), m)); mats.push(m);
    }
    cam.position.set(0, 0, 5);
    return { s, cam, victim: mats[3] };
  };
  const outcome = async (wait) => {
    const { s, cam, victim } = scene(), get = R.properties.get;
    R.properties.get = function (o) { return o === victim ? {} : get.call(this, o); };
    try {
      return await Promise.race([wait(s, cam).then(() => 'settled', (e) => 'rejected: ' + (e?.message || e)),
        new Promise((ok) => setTimeout(() => ok('never settled in 5 s'), 5000))]);
    } finally { R.properties.get = get; }
  };
  return { three: await outcome((s, c) => R.compileAsync(s, c)), ours: await outcome((s, c) => compileAhead(R, s, c)) };
}"""


# the materials compiled in a scene of three, how many have no program compileAhead can ask, and how long compileAhead
# waits for one that says for `held` ms that it is not ready
WAITS = """async (held) => {
  const THREE = await import('three'), { compileAhead } = await import('/src/compileAhead.js'), R = window.renderer;
  const s = new THREE.Scene(), cam = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
  s.add(new THREE.HemisphereLight());
  for (const M of [THREE.MeshStandardMaterial, THREE.MeshLambertMaterial, THREE.MeshBasicMaterial]) s.add(new THREE.Mesh(new THREE.BoxGeometry(), new M()));
  const mats = [...R.compile(s, cam)], progs = mats.map((m) => R.properties.get(m).currentProgram);
  const none = progs.filter((p) => typeof p?.isReady !== 'function').length;
  if (none) return { mats: mats.length, none, ms: null };
  const p = progs[0], own = p.isReady, t0 = performance.now();
  p.isReady = function () { return performance.now() - t0 >= held && own.call(this); };
  try { await compileAhead(R, s, cam); } finally { p.isReady = own; }
  return { mats: mats.length, none, ms: Math.round(performance.now() - t0) };
}"""
SHIFT = """() => { const R = window.renderer, mats = [...R.compile(window.scene, window.camera)];
  return { mats: mats.length, none: mats.filter((m) => typeof R.properties.get(m).currentProgram?.isReady !== 'function').length }; }"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="23")
    ap.add_argument("--seeds", default="1,2")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json")):
        print(f"(skipped: no data/line{args.line}.json; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # page.evaluate has no time limit of its own
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}", flush=True)
            # the hazard itself, on the line's page (its renderer): three's wait, ours
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line={args.line}", timeout=300000)
            page.wait_for_function("() => !!window.renderer", timeout=300000)
            hz = page.evaluate(HAZARD)
            page.wait_for_timeout(200)
            print(f"a material disposed while awaited: three's compileAsync {hz['three']!r}, compileAhead {hz['ours']!r};"
                  f" page errors {errors[:2]}", flush=True)
            if hz["ours"] != "settled":
                fails.append(f"compileAhead with a disposed material: {hz['ours']}")
            w = page.evaluate(WAITS, HELD)
            print(f"compiled: {w['mats']} materials, {w['none']} with no program to ask; one held back {HELD} ms: compileAhead took {w['ms']} ms", flush=True)
            if w["none"] or not w["mats"] or w["ms"] < HELD:
                fails.append(f"compileAhead does not wait for the programs: {w}")
            page.close()
            for seed in (int(x) for x in args.seeds.split(",")):
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                page.add_init_script("window.headlessDraw = false")
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/?line={args.line}", timeout=300000)
                page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden') && !!window.startRun", timeout=300000)
                r = page.evaluate(RUN, [seed, START, AT])
                print(f"line {args.line} rain seed {seed}: {r}, page errors {errors[:2]}", flush=True)
                if not r["ok"] or not r["shown"]:
                    fails.append(f"seed {seed}: the drive did not reach {AT} m ({r.get('why')}, shown {r['shown']}, {r['ms']} ms)")
                elif r["weather"] != "rain":
                    fails.append(f"seed {seed}: the shift's weather {r['weather']}")
                if errors:
                    fails.append(f"seed {seed}: page errors {errors[:3]}")
                if r["ok"]:
                    c = page.evaluate(SHIFT)
                    print(f"  the shift's scene: {c['mats']} materials, {c['none']} with no program to ask", flush=True)
                    if c["none"] or not c["mats"]:
                        fails.append(f"seed {seed}: the shift's scene has materials with no program: {c}")
                page.close()
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print(f"line {args.line} in rain: every seed's drive reached {AT} m, no page errors: pass")


if __name__ == "__main__":
    main()
