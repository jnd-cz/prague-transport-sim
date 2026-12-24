# SPDX-License-Identifier: AGPL-3.0-or-later
"""Browser regression tests for #111: python -P -E tools/test_headless_timeout.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import headless
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)


HTML = """<!doctype html><title>9</title><div id="loading" class="hidden"><span id="loadPct">45 %</span><span id="loadStep">Building the city</span></div>
<input id="selStop"><input id="selTrip"><input id="optWeather"><input id="optObst"><input id="optTemp">
<button id="btnStart"></button><div id="menu"></div><script>
const mode = location.pathname.split('/')[1];
if (mode === 'loading' || mode === 'cannot') document.getElementById('loading').className = '';
if (mode === 'loading') { console.error('a tile without its index'); fetch('/gone/tile.bin'); }
if (mode === 'cannot') document.getElementById('loadPct').textContent = 'Cannot start';
// (as the real page: Start makes a new game, after an await, #400)
const start = async () => {
  await (mode === 'late' ? new Promise((r) => setTimeout(r, 3000)) : null); // (8 pages loading at once, #735)
  window.traffic = {oncoming: [], ahead: [], backStops: [], cars: [], focus: () => [0, 0], update() {}};
  window.camera = {position: {set() {}}};
  window.game = {
    clock: 0, tram: {s: 11221, v: 0}, route: {length: 20000, at: () => ({x: 0, y: 0})},
    profile: {height: () => 0}, penalties: {}, signals: [], nextStop: 0,
    stops: mode === 'scheduled' ? [{arrived: true, sched: 1800}] : [], _atStop: () => true,
    update(h) { this.clock += h; if (mode === 'finish') this.tram.s += 100; }
  };
};
document.getElementById('btnStart').onclick = async () => { await start(); document.getElementById('menu').className = 'hidden'; };
// (the benches start their run as the real page's window.startRun does, src/run.js, #226)
window.startRun = async () => {
  await start();
  const { game, traffic } = window, pilot = {input: {}, step() {}};
  return { game, traffic, pilot, step(h) { game.update(h); traffic.update(h); } };
};
</script>"""


class Handler(BaseHTTPRequestHandler):
    started = Event()

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/started':
            self.started.set()
        if path in ('/tools/bench/redruns.js', '/tools/bench/stuck.js', '/tools/bench/shift.js'):
            body = (Path(__file__).parent / 'bench' / path.rsplit('/', 1)[1]).read_bytes()
            mime = 'text/javascript'
        elif path == '/src/waits.js':  # (stuck.js names each chain's head with it, #560)
            body = (Path(__file__).parent.parent / 'src' / 'waits.js').read_bytes()
            mime = 'text/javascript'
        elif path == '/tools/bench/heights.js':  # (a static check's reading of the game, whatever it reads)
            body, mime = b"export const run = () => ({ s: window.game.tram.s });", 'text/javascript'
        elif path == '/src/autopilot.js':
            body = b'export class Autopilot { constructor() { this.input = {}; } step() {} }'
            mime = 'text/javascript'
        else:
            body, mime = HTML.encode(), 'text/html'
        self.send_response(404 if path.startswith('/gone/') else 200)
        self.send_header('Content-Type', mime)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TimeoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}'
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def run_bench(self, mode='', timeout=5):
        result, _ = headless.run_single(self.browser, self.url + '/' + mode, '9', 'redruns', 2, timeout)
        self.assertEqual(self.browser.contexts, [], 'each job must close its page/context')
        return result

    def test_timeout_then_next_job(self):
        Handler.started.clear()
        with patch.dict(headless.CALLS, redruns="await fetch('/started'); return await new Promise(() => {});"):
            start = time.monotonic()
            self.assertEqual(self.run_bench(timeout=0.5), {'error': 'timeout'})
            self.assertLess(time.monotonic() - start, 3)
            self.assertTrue(Handler.started.is_set(), 'the hanging bench must start before its timeout')
        result = self.run_bench('finish')
        self.assertIsNone(result['stuck'])
        self.assertTrue(headless.judge('redruns', result)[0])

    def test_loading_uses_same_deadline(self):
        start = time.monotonic()
        self.assertTrue(self.run_bench('loading', timeout=0.5)['error'].startswith('timeout'))
        self.assertLess(time.monotonic() - start, 3)

    def test_a_load_that_does_not_end_says_where_it_stood(self):
        """#735, 2026-12-19: a page given up after 600 s left the word 'timeout' and nothing of its cause."""
        for limit in (2, 10):  # (a busy machine: the file's answer may come later than the first)
            got = self.run_bench('loading', timeout=limit)
            if any(s.startswith('HTTP 404') for s in got.get('said', ())):
                break
        self.assertIn('timeout; the loading screen: 45 % Building the city', got['error'])
        self.assertIn('error: a tile without its index', got['said'])
        self.assertTrue([s for s in got['said'] if s.startswith('HTTP 404: ') and s.endswith('/gone/tile.bin')], got)
        start = time.monotonic()
        got = self.run_bench('cannot', timeout=30)
        self.assertIn('the page cannot start; the loading screen: Cannot start', got['error'])
        self.assertLess(time.monotonic() - start, 10)  # (not the load's limit)

    def test_a_page_error_ends_the_run_after_its_grace(self):
        """#851: an error in a step stops the game; the run ends PAGE_ERROR_GRACE after it, not at the timeout."""
        js = "setTimeout(() => { throw new Error('in a step'); }, 50); return await new Promise(() => {});"
        with patch.dict(headless.CALLS, redruns=js), patch.object(headless, 'PAGE_ERROR_GRACE', 0.5):
            start = time.monotonic()
            result = self.run_bench(timeout=30)
            self.assertLess(time.monotonic() - start, 10)
        self.assertEqual(result['error'], 'page error, the run stopped 0.5 s after it: Error: in a step')

    def test_a_run_that_finishes_after_a_page_error_keeps_its_result(self):
        js = "setTimeout(() => { throw new Error('once'); }, 0); await new Promise((r) => setTimeout(r, 200)); return {stuck: null};"
        with patch.dict(headless.CALLS, redruns=js):
            result = self.run_bench(timeout=30)
        self.assertNotIn('error', result, result)
        self.assertIsNone(result['stuck'])
        self.assertEqual(len(result['pageErrors']), 1)

    def test_a_static_check_waits_for_its_shift(self):
        """#735: Start clicked, then 2 s by the clock: a shift that takes longer was none yet ('start a shift first',
        'Cannot read properties of undefined') and the run an error."""
        for mode in ('', 'late'):
            with self.subTest(mode=mode):
                result, _ = headless.run_single(self.browser, self.url + '/' + mode, '9', 'heights', 0, 30)
                self.assertEqual(result, {'s': 11221})
        self.assertEqual([c for c, js in headless.CALLS.items() if 'btnStart' in js], [])  # (each check, not this one alone)

    def test_rejection_is_a_result(self):
        with patch.dict(headless.CALLS, redruns="await Promise.resolve(); throw new Error('bench failed');"):
            self.assertEqual(self.run_bench(), {'error': 'Error: bench failed'})

    def test_stuck_and_scheduled_wait(self):
        for mode, departure in [('', 0), ('scheduled', 1800)]:
            with self.subTest(mode=mode):
                # Include the fixture clock in the result to check scheduled waits, not only the position.
                js = headless.CALLS['redruns'].replace('return await run(SEED);',
                    'const r = await run(SEED); return {...r, clock: window.game.clock};')
                with patch.dict(headless.CALLS, redruns=js):
                    result = self.run_bench(mode)
                self.assertNotIn('error', result, result)  # (a page error ends as a timeout: say which)
                self.assertEqual(result['stuck'], 11221)
                self.assertGreater(result['clock'], departure + 600)
                self.assertLess(result['clock'], departure + 630)
                self.assertIn('stuck at 11221', headless.judge('redruns', result)[1])
                self.assertEqual(headless.counts('redruns', result)['stuck'], 11221)
                self.assertEqual(result['stuckScene']['s'], 11221)

    def test_stuck_at_zero_fails_both_judges(self):
        self.assertFalse(headless.judge('redruns', {'stuck': 0})[0])
        batch = (Path(__file__).parent / 'bench' / 'batch.html').read_text(encoding='utf-8')
        judge = batch[batch.index('function judge('):batch.index('function render()')]
        page = self.browser.new_page()
        try:
            result = page.evaluate('() => { ' + judge + ' return judge("redruns", {stuck: 0}); }')
            self.assertFalse(result['ok'])
            self.assertIn('stuck at 0', result['text'])
        finally:
            page.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
