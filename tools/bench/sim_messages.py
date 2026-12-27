# SPDX-License-Identifier: AGPL-3.0-or-later
"""What it costs to send the simulation's snapshots from a worker to the page (#37, stage 1 of
docs/decisions/2026-12-20-simulation-worker.md): 60 buffers a second by message, in Chromium and Firefox.

Usage: python -P -E tools/bench/sim_messages.py [--browsers chromium,firefox] [--seconds 8] [--kb 10,40]
           [--busy 0,40] [--throttle 1] [--out reports/sim_messages/dev.json]
       python -P -E tools/bench/sim_messages.py --show reports/sim_messages/dev.json

A worker (tools/bench/sim_messages_worker.js) steps by its own clock at --hz and posts a buffer a step, each value
written; the page reads every eighth value and, where the buffer was moved, sends it back. One run for each size
(--kb: 10 is Medium's cars, walkers and trams, the design's estimate), each way of sending (moved as a transferable,
or copied) and each load of the page's thread (--busy: ms a frame spent in a loop, a frame's drawing).
For each run:
- `rate`: snapshots a second that arrived (60 asked for); in the saved numbers also `missing` (steps whose snapshot
  did not arrive) and `inOrder`;
- `late ms`: from a snapshot's post to the page's handler starting, the mean, the 99th percentile and the longest;
- `handle`: the page's time in its handler, µs a snapshot and ms a second;
- `a frame`: snapshots that arrived between two frames, the mean and the most;
- `age ms`: how old the newest snapshot was at a frame's start, the mean and the 99th percentile;
- `wake ms`: the gaps between the worker's timer wakes (4 ms asked), the 99th percentile and the longest; the most
  steps one wake took; steps dropped at the cap;
- `fill`: µs to write a buffer; `made`: buffers the worker had to make (2 or 3 when they come back in time).
The clocks of the two threads are compared through performance.timeOrigin: `clock ms` is the smallest step each
browser's clock shows, the floor of every time here. --throttle slows the page's thread only (Chromium).
The times are this machine's: it takes its turn among the heavy jobs, alone. Its own server on a free port.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

MEASURE = r"""async ({ bytes, hz, seconds, transfer, busy }) => {
  const w = new Worker('/tools/bench/sim_messages_worker.js', { type: 'module' });
  const late = [], handle = [], perFrame = [], age = [], frames = [], ticks = [];
  let got = 0, sum = 0, newest = null, since = 0, on = true, done;
  const fin = new Promise((r) => { done = r; });
  w.onmessage = ({ data }) => {
    const h0 = performance.now();
    if (data.type === 'done') { on = false; done(data); return; }
    late.push(performance.timeOrigin + h0 - data.sent);
    const a = new Float32Array(data.buffer);
    for (let i = 0; i < a.length; i += 8) sum += a[i];
    newest = data.sent; got++; since++; ticks.push(data.tick);
    if (transfer) w.postMessage({ type: 'back', buffer: data.buffer }, [data.buffer]);
    handle.push(performance.now() - h0);
  };
  let lastFrame = null;
  const frame = (now) => {
    if (!on) return;
    if (lastFrame !== null) { frames.push(now - lastFrame); perFrame.push(since); }
    lastFrame = now; since = 0;
    if (newest !== null) age.push(performance.timeOrigin + performance.now() - newest);
    if (busy > 0) { const t = performance.now(); while (performance.now() - t < busy) { /* a frame's other work */ } }
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
  // the smallest step the page's clock shows
  let clock = Infinity;
  for (let i = 0, a = performance.now(); i < 20000; i++) { const b = performance.now(); if (b > a) { clock = Math.min(clock, b - a); a = b; } }
  w.postMessage({ type: 'start', bytes, hz, seconds, transfer });
  const worker = await fin;
  w.terminate();
  return { got, late, handle, perFrame, age, frames, ticks, worker, clock, sum };
}"""


def pct(a, q):
    s = sorted(a)
    return s[min(len(s) - 1, int(q * len(s)))] if s else 0.0


def mean(a):
    return sum(a) / len(a) if a else 0.0


def summarize(raw, seconds):
    """One run's numbers from what the page and the worker recorded (see the module's text)."""
    w = raw["worker"]
    r = lambda x, n=2: round(x, n)  # noqa: E731
    t = raw.get("ticks", [])
    return {
        "rate": r(raw["got"] / seconds, 1),
        # (every step's snapshot arrived, once and in its order)
        "missing": w.get("ticks", raw["got"]) - raw["got"], "inOrder": all(b == a + 1 for a, b in zip(t, t[1:])),
        "late": {"mean": r(mean(raw["late"])), "p99": r(pct(raw["late"], 0.99)), "max": r(max(raw["late"], default=0))},
        "handle": {"us": r(1000 * mean(raw["handle"]), 1), "msPerS": r(sum(raw["handle"]) / seconds)},
        "perFrame": {"mean": r(mean(raw["perFrame"])), "max": max(raw["perFrame"], default=0)},
        "age": {"mean": r(mean(raw["age"])), "p99": r(pct(raw["age"], 0.99))},
        "frame": r(mean(raw["frames"])),
        "wake": {"p99": r(pct(w["wakes"], 0.99)), "max": r(max(w["wakes"], default=0)),
                 "steps": max(w["perWake"], default=0), "dropped": w["dropped"]},
        "fillUs": r(1000 * mean(w["fills"]), 1), "made": w["made"], "clock": r(raw["clock"], 3),
    }


def table(res):
    rows = [f"{'browser':9} {'kB':>4} {'sent':6} {'busy':>4} {'rate':>5} {'late ms mean/p99/max':>22} {'handle µs, ms/s':>16} "
            f"{'a frame':>8} {'age ms mean/p99':>16} {'frame':>6} {'wake ms p99/max':>16} {'steps':>5} {'drop':>4} {'fill µs':>7} {'made':>4} {'clock ms':>8}"]
    for x in res["runs"]:
        s = x["summary"]
        rows.append(f"{x['browser']:9} {x['kb']:>4} {'moved' if x['transfer'] else 'copied':6} {x['busy']:>4} {s['rate']:>5} "
                    f"{s['late']['mean']:>8}/{s['late']['p99']:>6}/{s['late']['max']:>6} {s['handle']['us']:>8}, {s['handle']['msPerS']:>6} "
                    f"{s['perFrame']['mean']:>4}/{s['perFrame']['max']:>3} {s['age']['mean']:>8}/{s['age']['p99']:>7} {s['frame']:>6} "
                    f"{s['wake']['p99']:>8}/{s['wake']['max']:>7} {s['wake']['steps']:>5} {s['wake']['dropped']:>4} {s['fillUs']:>7} {s['made']:>4} {s['clock']:>8}")
    return rows


def measure(browsers, seconds, kbs, busies, hz, throttle, say=print):
    from playwright.sync_api import sync_playwright

    from headless import serve, stop_server
    server, url = serve(0)
    runs = []
    try:
        with sync_playwright() as pw:
            for name in browsers:
                try:
                    browser = getattr(pw, name).launch(headless=True)
                except Exception as e:  # (not installed: python -m playwright install <name>, from an outside terminal)
                    say(f"{name}: not launched ({str(e).splitlines()[0]})")
                    continue
                version = browser.version
                for kb in kbs:
                    for transfer in (True, False):
                        for busy in busies:
                            page = browser.new_page()
                            errors = []
                            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                            page.goto(f"{url.rstrip('/')}/tools/bench/sim_messages.html")
                            if throttle > 1 and name == "chromium":
                                page.context.new_cdp_session(page).send("Emulation.setCPUThrottlingRate", {"rate": throttle})
                            raw = page.evaluate(MEASURE, {"bytes": kb * 1024, "hz": hz, "seconds": seconds, "transfer": transfer, "busy": busy})
                            page.close()
                            if errors:
                                raise SystemExit(f"{name}: page errors {errors[:3]}")
                            runs.append({"browser": name, "version": version, "kb": kb, "transfer": transfer, "busy": busy,
                                         "summary": summarize(raw, seconds)})
                            say(table({"runs": runs[-1:]})[1])
                browser.close()
    finally:
        stop_server(server)
    return {"hz": hz, "seconds": seconds, "throttle": throttle, "runs": runs}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--browsers", default="chromium,firefox")
    ap.add_argument("--seconds", type=float, default=8)
    ap.add_argument("--kb", default="10,40", help="the snapshot's sizes, kB")
    ap.add_argument("--busy", default="0,40", help="ms a frame the page's thread is kept busy")
    ap.add_argument("--hz", type=int, default=60)
    ap.add_argument("--throttle", type=float, default=1, help="Chromium's CPU throttle of the page's thread")
    ap.add_argument("--out", help="write the numbers here (JSON)")
    ap.add_argument("--show", help="print a saved run's table")
    a = ap.parse_args()
    if a.show:
        with open(a.show, encoding="utf-8") as f:
            print("\n".join(table(json.load(f))))
        return
    from baseline_store import HeavyJob
    with HeavyJob("sim messages bench"):  # (a timing: alone)
        res = measure(a.browsers.split(","), a.seconds, [int(x) for x in a.kb.split(",")],
                      [int(x) for x in a.busy.split(",")], a.hz, a.throttle)
    print("\n".join(table(res)))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)
        print(a.out)


if __name__ == "__main__":
    main()
