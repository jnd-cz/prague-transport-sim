# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line game's shift in rain starts (#1188, #1315): python -P -E tools/test_shift_rain.py [--line 23] [--seeds 1,2]

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). Line 23 in rain, seeds 1 and 2, started as
the seeded checks start a run (tools/bench/u3.js: window.startRun with the autopilot; drawing off, as tools/headless.py
has it): the shift shows within START s, its game steps on for a few seconds, and the page throws nothing. In the second
pack's compare both seeds stopped at the start: the shift's programs were awaited with renderer.compileAsync, whose
poll in a timer threw on a material disposed meanwhile ("Cannot read properties of undefined (reading 'isReady')"),
past the caller's try, and never settled (src/main.js compileAhead now).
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
START = 120  # s: the shift shown by then

RUN = """async ([seed, most]) => {
  window.headless = true;
  const t0 = performance.now();
  const started = window.startRun({ seed, startStop: 0, trip: 40, weather: 'rain', obstacles: 'normal', temp: 'autumn', autopilot: true })
    .then(() => 'ok', (e) => 'failed: ' + (e?.message || e));
  const r = await Promise.race([started, new Promise((ok) => setTimeout(() => ok('timeout'), most * 1000))]);
  const shown = document.getElementById('menu').classList.contains('hidden') && !!window.game;
  const s0 = window.game ? window.game.clock : null;
  await new Promise((ok) => setTimeout(ok, 3000));
  return { r, ms: Math.round(performance.now() - t0), shown, weather: window.game?.opts?.weather ?? null,
    stepped: window.game && s0 !== null ? +(window.game.clock - s0).toFixed(2) : null };
}"""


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
            for seed in (int(x) for x in args.seeds.split(",")):
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                page.add_init_script("window.headlessDraw = false")
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/?line={args.line}", timeout=300000)
                page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden') && !!window.startRun", timeout=300000)
                r = page.evaluate(RUN, [seed, START])
                print(f"line {args.line} rain seed {seed}: {r}, page errors {errors[:2]}", flush=True)
                if r["r"] != "ok" or not r["shown"]:
                    fails.append(f"seed {seed}: the shift did not start ({r['r']}, shown {r['shown']}, {r['ms']} ms)")
                elif r["weather"] != "rain":
                    fails.append(f"seed {seed}: the shift's weather {r['weather']}")
                elif not r["stepped"]:
                    fails.append(f"seed {seed}: the game did not step after the start")
                if errors:
                    fails.append(f"seed {seed}: page errors {errors[:3]}")
                page.close()
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print(f"line {args.line} in rain: every seed's shift started and stepped, no page errors: pass")


if __name__ == "__main__":
    main()
