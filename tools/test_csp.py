# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pages' Content-Security-Policy (#713): index.html (the game, its review mode and the package installer),
overview.html, reviews.html and asset-viewer.html. Without a browser: each page has one policy before anything it loads, no inline code but
index.html's importmap, whose sha256 the policy names (a changed map needs its hash changed), and no handler attributes;
no page's scripts come from another host; the importmap's three.js is ours (lib/, tools/three_files.py, #1682), with an integrity
hash for each file it names and for each three.js file a module of src/ imports (#1006).
In a browser: the game loads a line, starts a run and opens the packages' menu, review mode opens at a place, and the two
review pages and the asset viewer load, each with no violation of its policy; a script put into the page is refused (the policy holds). Every three.js file the
game and review mode load has a hash in the importmap, the hash of the bytes that came; a page whose hash of three.js is
another refuses it (the browser holds the hashes). The game's three.js holds r160's light (src/standardLight.js) before the test
itself loads that module.
python -P -E tools/test_csp.py (its own server on a free port)."""

import base64
import faulthandler
import functools
import hashlib
import http.server
import json
from pathlib import Path
import re
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
import serve  # noqa: E402
import three_files  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["index.html", "overview.html", "reviews.html", "pano.html", "asset-viewer.html"]
# (what a policy says at least; the asset viewer, which a contributor's file is opened in, refuses all it does not name, #726)
LEAST = ("default-src 'self'", "object-src 'none'", "base-uri 'self'")
TIGHT = {"asset-viewer.html": ("default-src 'none'", "object-src 'none'", "base-uri 'none'", "form-action 'none'", "connect-src 'self' data: blob:", "img-src 'self' data: blob:")}
POLICY = re.compile(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)">')
LINE = 17
MAP = re.compile(r'<script type="importmap">(.*?)</script>', re.S)
HERE = "./"  # (the importmap names its files from the page's own folder)
# (the violations as the page sees them, from its first script on)
WATCH = """window.__csp = [];
document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));"""
# a script put into the page by a script: refused by the policy, and noted
INJECT = """() => { window.__ran = false; const s = document.createElement('script'); s.textContent = 'window.__ran = true';
  document.head.append(s); return new Promise((r) => setTimeout(() => r(window.__ran), 200)); }"""


# whether the page's three.js holds each piece of src/standardLight.js: its text is taken before the module is asked for
# (asked for by a page that has not loaded it, the module would put the pieces in itself)
LIGHT = """async () => {
  const { ShaderChunk } = await import('three'), had = { ...ShaderChunk };
  const { PIECES, lost } = await import('/src/standardLight.js');
  return { lost, missing: PIECES.filter(([chunk, , to]) => !had[chunk]?.includes(to)).map(([chunk, , to]) => `${chunk}: ${to}`), pieces: PIECES.length };
}"""


def text(page):
    return (ROOT / page).read_bytes().decode("utf-8")


def importmap():
    return json.loads(MAP.search(text("index.html")).group(1))


def sri(body):
    return "sha384-" + base64.b64encode(hashlib.sha384(body).digest()).decode()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


class Static(unittest.TestCase):
    def test_one_policy_first(self):
        for page in PAGES:
            t = text(page)
            m = list(POLICY.finditer(t))
            self.assertEqual(len(m), 1, page)
            first = min(i for i in (t.find("<script"), t.find("<link"), t.find("<style")) if i >= 0)
            self.assertLess(m[0].start(), first, f"{page}: the policy comes after something it should cover")
            policy = m[0].group(1)
            said = [d.strip() for d in policy.split(";")]
            for d in TIGHT.get(page, LEAST):
                self.assertIn(d, said, page)
            self.assertNotIn("'unsafe-eval'", policy, page)
            self.assertNotRegex(policy, r"script-src[^;]*'unsafe-inline'", page)

    def test_the_viewer_tells_nobody_where_it_is(self):
        self.assertIn('<meta name="referrer" content="no-referrer">', text("asset-viewer.html"))
        self.assertNotIn("<form", text("asset-viewer.html"))

    def test_inline_code(self):
        for page in PAGES:
            t = text(page)
            self.assertIsNone(re.search(r"<[a-z]+[^>]*\son[a-z]+=", t), f"{page}: a handler attribute")
            inline = [(m.group(1), m.group(2)) for m in re.finditer(r"<script([^>]*)>(.*?)</script>", t, re.S)
                      if "src=" not in m.group(1)]
            for attrs, body in inline:
                self.assertIn('type="importmap"', attrs, f"{page}: inline code")
                digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
                self.assertIn(f"'sha256-{digest}'", POLICY.search(t).group(1), f"{page}: the importmap's hash")


    def test_three_hashes(self):
        # (the files themselves against their record and each page's map)
        self.assertEqual(three_files.problems(str(ROOT)), [])
        m = importmap()
        for page in three_files.HASHED:
            scripts = re.search(r"script-src ([^;]*)", POLICY.search(text(page)).group(1))
            self.assertNotRegex(scripts.group(1) if scripts else "", r"https?:|\*", f"{page}: a script of another host")
        for url, digest in m["integrity"].items():
            self.assertRegex(digest, r"^sha384-[A-Za-z0-9+/]{64}$", url)
        self.assertIn(m["imports"]["three"], m["integrity"])

    def test_fonts_from_our_own_host(self):
        # (#1600: the speed signs' face came from jsDelivr; the files are in assets/fonts now, tools/font_files.py)
        self.assertRegex(POLICY.search(text("index.html")).group(1), r"font-src 'self';")
        for f in sorted((ROOT / "src").rglob("*.js")) + sorted((ROOT / "src").rglob("*.css")):
            self.assertNotRegex(f.read_text(encoding="utf-8"), r"https?://[^\s'\"`)]+\.(?:woff2?|ttf|otf)", f.name)

    def test_one_importmap(self):
        # (a page that loads three.js carries the game's map, its hashes with it, #726)
        own = MAP.search(text("index.html")).group(0)
        for page in PAGES:
            for m in MAP.finditer(text(page)):
                self.assertEqual(m.group(0), own, f"{page}: another importmap than index.html's")

    def test_three_hash_for_each_import(self):
        # (the browser's test sees the files its two visits load; a mode they do not reach is held here)
        m, addon = importmap(), "three/addons/"
        self.assertEqual(sorted(m["imports"]), ["three", addon])
        found = {}
        for f in sorted((ROOT / "src").rglob("*.js")):
            js = f.read_text(encoding="utf-8")
            self.assertNotRegex(js, r"three@\d|jsdelivr\.net|lib/three-", f"{f.name}: three.js by its address, not by the importmap")
            for spec in re.findall(r"""['"`](three/[^'"`]*)['"`]""", js):
                found.setdefault(spec, f.name)
        self.assertGreater(len(found), 2)
        for spec, f in found.items():
            with self.subTest(spec=spec, file=f):
                self.assertTrue(spec.startswith(addon), f"{f}: {spec} is not in the importmap")
                self.assertIn(m["imports"][addon] + spec.removeprefix(addon), m["integrity"], f"{f} imports {spec}: no hash")


class InTheBrowser(unittest.TestCase):
    def test_no_violations(self):
        if not (ROOT / "data" / f"line{LINE}.json").exists():
            self.skipTest("no line data in data/ (snapshot.py data-fetch)")
        faulthandler.dump_traceback_later(300, exit=True)
        handler = functools.partial(Quiet, directory=ROOT)
        seen, three, light = {}, {}, {}  # three: the bytes of each three.js file a page loaded, by its address
        with serve.Server(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.server_port}"
            browser, _ = gpu.launch(p, quiet=True)
            try:
                def visit(name, url, ready, then=None):
                    page = browser.new_page(viewport={"width": 960, "height": 540})
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.add_init_script(WATCH)
                    got = []
                    page.on("response", lambda r: got.append(r) if "/lib/three-" in r.url else None)
                    page.goto(base + url, timeout=180000)
                    page.wait_for_function(ready, timeout=240000, polling=500)
                    if then:
                        then(page)
                    page.wait_for_timeout(1500)
                    ran = page.evaluate(INJECT)
                    csp = page.evaluate("window.__csp")
                    three.update({r.url.replace(base + "/", HERE): r.body() for r in got})
                    page.close()
                    seen[name] = {"csp": csp, "ran": ran, "errors": errors}

                def game(page):
                    # (the menu's Vehicles and add-ons tab: the installer, src/packagesMenu.js; then a run)
                    light.update(page.evaluate(LIGHT))
                    page.click("#btnVehicles")
                    page.wait_for_function("() => document.getElementById('pkgBody').childElementCount > 0", timeout=30000)
                    page.evaluate("""async () => { window.headless = true;
                      const run = await window.startRun({ seed: 1, startStop: 0, trip: 0, weather: 'dry', obstacles: 'normal',
                        temp: 'autumn', autopilot: true });
                      run.game.paused = false; for (let k = 0; k < 300; k++) run.step(1 / 30, null, window.camera); }""")
                loaded = "() => document.getElementById('loading')?.classList.contains('hidden')"
                visit("game", f"/index.html?line={LINE}", loaded, game)
                visit("review", f"/index.html?line={LINE}&review", "() => window.review && window.review.T", None)
                for page in ("overview.html", "reviews.html"):
                    visit(page, f"/{page}", "() => document.readyState === 'complete'")
                visit("asset-viewer.html", "/asset-viewer.html", "() => window.assetViewer")
                # the hashes are held: with another file's hash three.js does not load
                wrong = importmap()
                wrong["integrity"][wrong["imports"]["three"]] = sri(b"")
                page = browser.new_page()
                page.route("**/wrong-hash", lambda route: route.fulfill(
                    content_type="text/html", body=f'<!doctype html><script type="importmap">{json.dumps(wrong)}</script>'))
                page.goto(base + "/wrong-hash")
                refused = page.evaluate("() => import('three').then(() => false, () => true)")
                page.close()
            finally:
                browser.close()
                server.shutdown()
        faulthandler.cancel_dump_traceback_later()
        hashes = importmap()["integrity"]
        print(f"three.js: {len(three)} files loaded, {sum(map(len, three.values()))} bytes; a wrong hash refused: {refused}")
        self.assertTrue(refused)
        print(f"the game's light: {light}")
        self.assertEqual((light["lost"], light["missing"]), ([], []), "the game draws with three.js's own light (src/standardLight.js)")
        self.assertGreater(light["pieces"], 0)
        for url in sorted(three.keys() | hashes.keys()):
            with self.subTest(three=url):
                self.assertIn(url, hashes, f"loaded without a hash in the importmap: {sri(three[url])}")
                self.assertIn(url, three, "a hash for a file the game does not load")
                self.assertEqual(hashes[url], sri(three[url]))
        for name, r in seen.items():
            with self.subTest(page=name):
                print(f"{name}: {len(r['csp'])} violations noted {r['csp'][:4]}; an injected script ran: {r['ran']}")
                # (the one script the test put in, refused: the only violation)
                self.assertFalse(r["ran"])
                self.assertEqual([v for v in r["csp"] if not v.startswith("script-src-elem inline")], [])
                self.assertEqual(len([v for v in r["csp"] if v.startswith("script-src-elem inline")]), 1)
                self.assertEqual([e for e in r["errors"] if "Content Security Policy" in e], [])


if __name__ == "__main__":
    unittest.main()
