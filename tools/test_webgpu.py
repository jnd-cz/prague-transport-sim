# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the browser could draw with WebGPU, as the reports say it (src/webgpu.js, #1539): python -P -E tools/test_webgpu.py

No world data needed. A stand-in navigator.gpu gives the full level, the one for older chips, a software one, no
adapter, an error or no answer at all, and a browser has none: what a report's machine (src/perf.js) and the report's
window (src/perfReport.js, both languages) say of each. The question is asked once, after the load (src/perf.js pulse),
no device is made and nothing waits for it. Then what this machine's own Chromium answers, printed.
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# one page a case: the module holds the page's one answer
CASE = r"""async (name) => {
  const asked = [], devices = [];
  const adapter = (o = {}) => ({ info: { vendor: 'intel', architecture: 'gen-12lp', device: 'secret', description: 'secret', isFallbackAdapter: false, ...o.info },
    features: new Set(['timestamp-query', 'shader-f16', 'indirect-first-instance']), limits: { maxTextureDimension2D: 8192, maxBufferSize: 2 ** 28, maxStorageBufferBindingSize: 2 ** 27, maxBindGroups: 4 },
    requestDevice: () => { devices.push(1); return Promise.resolve({}); } });
  const answers = { yes: () => adapter(), older: (q) => (q?.featureLevel === 'compatibility' ? adapter() : null), software: () => adapter({ info: { vendor: 'google', architecture: 'swiftshader', isFallbackAdapter: true } }),
    'no adapter': () => null, failed: () => { throw new Error('the GPU process is gone'); }, silent: () => new Promise(() => {}), none: null, real: null };
  if (name !== 'real') {
    const gpu = name === 'none' ? undefined : { requestAdapter: async (q) => { asked.push({ q: q ?? null, loaded: !!window.loadTimes }); return answers[name](q); } };
    Object.defineProperty(navigator, 'gpu', { value: gpu, configurable: true });
  }
  const { machine } = await import('/src/perf.js'), { askWebGPU } = await import('/src/webgpu.js'), { reportRows } = await import('/src/perfReport.js');
  const { setLang } = await import('/src/i18n.js');
  const renderer = { getContext: () => null }; // (a lost context: the machine's other facts stay)
  await new Promise((ok) => setTimeout(ok, 1200)); // (past a heartbeat of the page's clock)
  const before = machine(renderer).webgpu, early = asked.length;
  window.loadTimes = { total: 1 }; // (the load's end, src/loading.js)
  const t0 = performance.now(), straight = machine(renderer).webgpu, took = performance.now() - t0;
  await Promise.race([askWebGPU(), new Promise((ok) => setTimeout(ok, name === 'real' ? 20000 : 300))]);
  askWebGPU();
  await new Promise((ok) => setTimeout(ok, 1200));
  const m = machine(renderer), rows = {};
  const sum = { seconds: 40, frames: 900, fps: 30, over: { 20: 1, 33: 1, 50: 0 } };
  for (const lang of ['en', 'cs']) { setLang(lang); rows[lang] = reportRows(sum, m).find((r) => r[0] === 'WebGPU')?.[1]; }
  return { before, early, straight, took, facts: m.webgpu, rows, asked, devices: devices.length };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)
    got, errors = {}, []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            for name in ("yes", "older", "software", "no adapter", "failed", "silent", "none", "real"):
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
        "none": ({"state": "none", "secure": True}, "not in this browser", "v tomto prohlížeči ne", 0),
    }
    want = {f"no page error {errors[:2]}": not errors}
    for name, (facts, en, cs, times) in wanted.items():
        r = got[name]
        said = {k: v for k, v in r["facts"].items() if k != "ms"}
        want[f"{name}: the report's machine says {said}"] = said == facts
        want[f"{name}: the report's window says {r['rows']}"] = r["rows"] == {"en": en, "cs": cs}
        want[f"{name}: asked {len(r['asked'])} times, after the load, no device made ({r['devices']})"] = (
            len(r["asked"]) == times and not r["early"] and all(a["loaded"] for a in r["asked"]) and r["devices"] == 0)
        want[f"{name}: before the load's end {r['before']}, straight after it {r['straight']}"] = (
            r["before"] == {"state": "later"} and r["straight"]["state"] == ("none" if name == "none" else "asked"))
    real = got["real"]
    print(f"  this machine's Chromium: {json.dumps(real['facts'])}; asking took the page {real['took']:.1f} ms")
    want[f"this browser's own answer is one of those ({real['facts']})"] = real["facts"]["state"] in ("yes", "none", "no adapter")
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"webgpu: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
