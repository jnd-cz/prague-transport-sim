# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the browser could draw with WebGPU, as the reports say it (src/webgpu.js, #1539): python -P -E tools/test_webgpu.py

No world data needed. A stand-in navigator.gpu gives the full level, the one for older chips, a software one, no
adapter, an error, a slow answer or none at all, and a browser has none: what the report's window (src/perfReport.js, both
languages) and the note it sends say of each. The question is asked once and only under a report's window, for the browser
draws nothing while it finds out: not at the page's start, not after its load. No device is made; a note sent at once waits
for the answer, 2 s at most. Then what this machine's own Chromium answers, printed.
"""
import functools
import http.server
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# one page a case: the module holds the page's one answer
CASE = r"""async (name) => {
  const asked = [], devices = [];
  let R = null, opened = 0;
  const adapter = (o = {}) => ({ info: { vendor: 'intel', architecture: 'gen-12lp', device: 'secret', description: 'secret', isFallbackAdapter: false, ...o.info },
    features: new Set(['timestamp-query', 'shader-f16', 'indirect-first-instance']), limits: { maxTextureDimension2D: 8192, maxBufferSize: 2 ** 28, maxStorageBufferBindingSize: 2 ** 27, maxBindGroups: 4 },
    requestDevice: () => { devices.push(1); return Promise.resolve({}); } });
  const answers = { yes: () => adapter(), older: (q) => (q?.featureLevel === 'compatibility' ? adapter() : null), software: () => adapter({ info: { vendor: 'google', architecture: 'swiftshader', isFallbackAdapter: true } }),
    'no adapter': () => null, failed: () => { throw new Error('the GPU process is gone'); }, silent: () => new Promise(() => {}),
    slow: () => new Promise((ok) => setTimeout(() => ok(adapter()), 700)), none: null, real: null };
  if (name !== 'real') {
    const gpu = name === 'none' ? undefined : { requestAdapter: async (q) => { asked.push({ q: q ?? null, open: !!R?.isOpen, at: performance.now() - opened }); return answers[name](q); } };
    Object.defineProperty(navigator, 'gpu', { value: gpu, configurable: true });
  }
  const { machine } = await import('/src/perf.js'), { askWebGPU } = await import('/src/webgpu.js'), { PerfReport } = await import('/src/perfReport.js');
  const { setLang } = await import('/src/i18n.js'), { addFacts } = await import('/src/report.js');
  const wait = (ms) => new Promise((ok) => setTimeout(ok, ms)), renderer = { getContext: () => null }; // (a lost context: the machine's other facts stay)
  // (the page's start and its load's end, a heartbeat of the page's clock past each: src/perf.js)
  await wait(1200);
  window.loadTimes = { total: 1 };
  await wait(1200);
  const before = machine(renderer).webgpu, early = asked.length, sent = [], fetched = window.fetch;
  window.fetch = async (url, o) => {
    if (!String(url).includes('feedback.php')) return fetched(url, o);
    sent.push(JSON.parse(o.body));
    return new Response('{"id":"n1"}', { headers: { 'Content-Type': 'application/json' } });
  };
  addFacts(() => ({ machine: machine(renderer) }));
  setLang('en');
  const sum = { seconds: 40, frames: 900, fps: 30, over: { 20: 1, 33: 1, 50: 0 } };
  R = new PerfReport({ log: () => ({ sum: 40000, n: 900, summary: () => sum }), renderer, line: () => 'city' });
  const row = () => [...document.querySelectorAll('#prBox tr')].find((r) => r.cells[0].textContent === 'WebGPU')?.cells[1].textContent, rows = {};
  R.open(); opened = performance.now();
  const first = row(), atOnce = asked.length;
  if (name !== 'slow') { // (that note goes at once)
    await wait(400);
    await Promise.race([askWebGPU(), wait(name === 'real' ? 20000 : 300)]);
    for (const lang of ['en', 'cs']) { if (lang === 'cs') setLang(lang); rows[lang] = row(); }
  }
  const t0 = performance.now();
  await R.send();
  return { before, early, first, atOnce, rows, facts: sent[0]?.machine?.webgpu, sent: sent.length, took: performance.now() - t0, asked, devices: devices.length };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)
    got, errors = {}, []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            for name in ("yes", "older", "software", "no adapter", "failed", "silent", "slow", "none", "real"):
                page = browser.new_page()
                page.on("pageerror", lambda e, name=name: errors.append(f"{name}: {e}"))
                page.route(base + "/__webgpu.html", lambda route: route.fulfill(
                    content_type="text/html", body=f"<!doctype html><html><head>{importmap}</head><body></body></html>"))
                page.goto(base + "/__webgpu.html")
                got[name] = page.evaluate(CASE, name)
                page.close()
            browser.close()
    finally:
        server.shutdown()
    limits = {"maxTextureDimension2D": 8192, "maxBufferSize": 2 ** 28, "maxStorageBufferBindingSize": 2 ** 27}
    yes = {"state": "yes", "level": "core", "vendor": "intel", "architecture": "gen-12lp", "software": False,
           "features": ["timestamp-query", "indirect-first-instance"], "limits": limits}
    wanted = {
        "yes": (yes, "available (intel gen-12lp)", "k dispozici (intel gen-12lp)", 1),
        "older": ({**yes, "level": "compatibility"}, "available (intel gen-12lp)", "k dispozici (intel gen-12lp)", 2),
        "software": ({**yes, "vendor": "google", "architecture": "swiftshader", "software": True}, "only in software (google swiftshader)", "jen softwarově (google swiftshader)", 1),
        "no adapter": ({"state": "no adapter"}, "not for this graphics chip", "pro tuto grafiku ne", 2),
        "failed": ({"state": "failed", "why": "the GPU process is gone"}, "could not be found out", "nepodařilo se zjistit", 1),
        "silent": ({"state": "asked"}, "not known yet", "zatím není známo", 1),
        "slow": (yes, None, None, 1),
        "none": ({"state": "none", "secure": True}, "not in this browser", "v tomto prohlížeči ne", 0),
    }
    want = {f"no page error {errors[:2]}": not errors}
    for name, (facts, en, cs, times) in wanted.items():
        r = got[name]
        said = {k: v for k, v in r["facts"].items() if k != "ms"}
        want[f"{name}: the note sent says {said}"] = said == facts and r["sent"] == 1
        want[f"{name}: the report's window says {r['rows']}"] = r["rows"] == ({"en": en, "cs": cs} if en else {})
        want[f"{name}: asked {len(r['asked'])} times, the window open and drawn, no device made ({r['asked']}, {r['devices']})"] = (
            len(r["asked"]) == times and not r["early"] and not r["atOnce"] and r["devices"] == 0
            and all(a["open"] and (name == "slow" or a["at"] >= 200) for a in r["asked"]))
        want[f"{name}: before a report {r['before']}, as its window opens {r['first']!r}"] = r["before"] == {"state": "later"} and r["first"] == "not known yet"
        most = {"silent": 2600, "slow": 1500}.get(name, 400)
        want[f"{name}: the note goes within {most} ms ({r['took']:.0f})"] = r["took"] < most
    real = got["real"]
    print(f"  this machine's Chromium: {json.dumps(real['facts'])}; in {real['facts'].get('ms')} ms")
    want[f"this browser's own answer is one of those ({real['facts']})"] = real["facts"]["state"] in ("yes", "none", "no adapter")
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"webgpu: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
