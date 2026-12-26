# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's light on the standard materials (src/standardLight.js, #1006): python -P -E tools/test_standard_light.py

A ball of each of six materials under the game's two lights (src/cityMain.js), drawn in a page with index.html's
importmap and read at nine points: the colours three.js r160 gave there (R160: `--print` with r160's importmap in the
page wrote them, 2026-12-22), within 2 of 255. Every piece of three.js the module changes is found, and without the
module the colours part from r160's by more than that (so the check would see the module left out).
Without a browser: the module is the first of the game's own that src/main.js imports, so nothing compiles before it
(tools/test_csp.py asks the game's page whether three.js holds the pieces).
"""
import json
from pathlib import Path
import re
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import site  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = Path(__file__).resolve().parent.parent
NEAR = 2  # (of 255: two drivers' rounding)
# colour, roughness, metalness: cloth, a shelter's frame, its wood, rails, the T3's paint and its glossy trim
MATERIALS = [[0x7a4a3a, 0.85, 0], [0x35383a, 0.72, 0.23], [0x584434, 0.87, 0], [0x979f9b, 0.4, 0.6], [0xb01c18, 0.5, 0], [0xd8d2c0, 0.2, 0.1]]
R160 = json.loads("""[
  [[93,57,44],[113,70,55],[47,27,19],[100,61,47],[66,40,31],[112,70,55],[106,65,51],[57,33,26],[78,47,35]],
  [[39,40,40],[49,50,50],[13,15,16],[43,43,42],[22,25,27],[56,56,54],[52,52,51],[18,20,22],[30,31,30]],
  [[68,52,40],[83,65,50],[32,24,16],[74,57,43],[46,36,28],[83,65,50],[78,60,46],[39,30,22],[56,43,32]],
  [[79,82,78],[95,98,94],[37,40,39],[83,86,80],[53,58,58],[170,170,154],[174,174,157],[45,50,49],[62,65,62]],
  [[134,25,21],[160,31,27],[72,6,5],[143,26,21],[98,12,10],[168,65,58],[159,63,57],[85,9,7],[112,16,13]],
  [[156,150,135],[187,180,162],[85,85,76],[167,160,142],[115,116,108],[192,184,163],[187,178,159],[101,101,94],[132,127,113]]]""")
DRAW = """async ([materials, module]) => {
  const T = await import('three');
  const lost = module ? (await import('/src/standardLight.js')).lost : [];
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 96;
  const r = new T.WebGLRenderer({ canvas, preserveDrawingBuffer: true }), gl = r.getContext();
  r.setSize(96, 96, false);
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(30, 1, 0.1, 50);
  camera.position.set(0, 1.2, 4.4); camera.lookAt(0, 0, 0);
  const hemi = new T.HemisphereLight(0xdfe9f5, 0x6b6a5c, 1.6), sun = new T.DirectionalLight(0xfff1dc, 1.6);
  sun.position.set(-300, 500, 200); scene.add(hemi, sun);
  const ball = new T.Mesh(new T.SphereGeometry(1, 64, 48)); scene.add(ball);
  const px = new Uint8Array(4);
  const rows = materials.map(([color, roughness, metalness]) => {
    ball.material = new T.MeshStandardMaterial({ color, roughness, metalness });
    r.render(scene, camera);
    return [[48, 48], [48, 82], [48, 14], [16, 48], [80, 48], [30, 68], [38, 60], [66, 30], [28, 28]].map(([x, y]) => {
      gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return [...px.slice(0, 3)]; });
  });
  r.dispose();
  return { rows, lost, revision: T.REVISION };
}"""


def draw(importmap=None):
    """What a page draws without the module and with it (the module changes three.js for good: in that order)."""
    importmap = importmap or (ROOT / 'index.html').read_text(encoding='utf-8').split('<script type="importmap">')[1].split('</script>')[0]
    with site(ROOT) as url, sync_playwright() as p:
        browser = gpu.launch(p)[0]
        try:
            page = browser.new_page()
            page.route('**/light-test', lambda route: route.fulfill(
                content_type='text/html', body=f'<!doctype html><script type="importmap">{importmap}</script>'))
            page.goto(url + '/light-test')
            return page.evaluate(DRAW, [MATERIALS, False]), page.evaluate(DRAW, [MATERIALS, True])
        finally:
            browser.close()


def apart(rows):
    """The largest difference from r160's colours, of 255, per material."""
    return [max(abs(a - b) for p, q in zip(m, n) for a, b in zip(p, q)) for m, n in zip(rows, R160, strict=True)]


class Static(unittest.TestCase):
    def test_the_game_loads_it_first(self):
        main = (ROOT / 'src/main.js').read_text(encoding='utf-8')
        own = re.findall(r"""^import\s[^;]*?['"](\./[^'"]+)['"]""", main, re.M)
        self.assertEqual(own[0], './standardLight.js', 'src/main.js must import the light before its other modules')


class StandardLight(unittest.TestCase):
    def test_as_r160(self):
        plain, ours = draw()
        print(f"three.js r{ours['revision']}: apart from r160's {apart(ours['rows'])} of 255, without the module {apart(plain['rows'])}")
        self.assertEqual(ours['lost'], [])
        self.assertLessEqual(max(apart(ours['rows'])), NEAR)
        self.assertGreater(min(apart(plain['rows'])), NEAR)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--print']:  # (--print [IMPORTMAP.json]: the colours without the module, as R160 holds them)
        print(json.dumps(draw(Path(sys.argv[2]).read_text(encoding='utf-8') if sys.argv[2:] else None)[0], separators=(',', ':')))
    else:
        unittest.main()
