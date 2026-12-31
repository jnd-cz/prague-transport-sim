# SPDX-License-Identifier: AGPL-3.0-or-later
"""The review page's views from its address (src/reviewView.js, #1020): &from with &at, &hide, &xray, &section, &mark,
&path and &heights, on line 17 at the tram's and the railway's bridges over U Kina by Nádraží Modřany (-2535, -9066),
each checked in the page, the mark and the path also in its picture. Needs data/ (python -I tools/snapshot.py data-fetch).
python -P -E tools/test_review_view.py"""
import io
import math
from pathlib import Path
import sys
import unittest

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
from shot import site  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 180_000  # (ms a page load may take)
# (U Kina under the bridges: the street at 191.4-191.9 m, the survey's decks over it at 195.8-197.3 m, #1638; until
# line 37 was retired, #1436, Libeň's railway deck)
PLACE = 'line=17&seed=158&keepgeo&review'
VIEW = (f'{PLACE}&from=-2560,-9067,194&at=-2523,-9065,195&hide=buildings&xray=decks&mark=-2535,-9066:under%20the%20deck'
        '&path=-2545,-9070;-2535,-9066;-2525,-9064&heights=dem')
SECTION = f'{PLACE}&at=-2535,-9066,132,25,45&section=-2567,-9098,-2503,-9034,3'
MAGENTA, CYAN = (255, 43, 214), (0, 229, 255)


def near(rgb, want, tol=60):
    return all(abs(a - b) <= tol for a, b in zip(rgb, want))


@unittest.skipUnless((ROOT / 'data' / 'line17.json').is_file(), 'needs data/: python -I tools/snapshot.py data-fetch')
class Views(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser, _ = gpu.launch(cls.pw, quiet=True)
        cls.site = site(ROOT)
        cls.url = cls.site.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.site.__exit__(None, None, None)
        cls.browser.close()
        cls.pw.stop()

    def load(self, query):
        page = self.browser.new_page(viewport={'width': 1280, 'height': 720})
        self.addCleanup(page.close)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'{self.url}/?{query}', timeout=LIMIT)
        page.wait_for_function('() => window.review', timeout=LIMIT)
        page.evaluate('() => { window._ready = false; window.review.ready.then(() => { window._ready = true; }); }')
        page.wait_for_function('() => window._ready', timeout=LIMIT)
        n = page.evaluate('window.drawCount')
        page.wait_for_function('n => window.drawCount > n + 1', arg=n, timeout=LIMIT)
        self.assertEqual(errors, [])
        return page

    def test_the_address_is_read(self):
        page = self.load(f'{PLACE}&at=-2535,-9066,132,25,45')
        v = page.evaluate('''async () => (await import('/src/reviewView.js')).parseView(
          '?from=1,2,3&at=4,5,6&hide=decks,bogus,trees&xray=decks&section=0,0,10,0,3&mark=1,2:a%20b&mark=3,4,5&mark=x&path=0,0;1,1;2,2'
          + '&path=7,7&heights=nonsense')''')
        self.assertEqual((v['from'], v['look']), ([1, 2, 3], [4, 5, 6]))
        self.assertEqual((v['hide'], v['xray']), (['decks', 'trees'], ['decks']))  # (a name it does not know left out)
        self.assertEqual(v['section'], {'a': [0, 0], 'b': [10, 0], 'w': 3})
        self.assertEqual(v['marks'], [{'x': 1, 'y': 2, 'z': None, 'label': 'a b'}, {'x': 3, 'y': 4, 'z': 5, 'label': ''}])
        self.assertEqual(v['paths'], [[[0, 0], [1, 1], [2, 2]]])  # (a path of one point left out)
        self.assertEqual(v['heights'], 'z')
        o = page.evaluate('''async () => (await import('/src/reviewView.js')).orbitOf([0, -10, 5], [0, 0, 0])''')
        self.assertAlmostEqual(o[2], 0)  # (looks north)
        self.assertAlmostEqual(o[3], math.atan2(5, 10))
        self.assertAlmostEqual(o[4], math.hypot(10, 5))

    def test_from_at_hide_xray_marks_paths_and_heights(self):
        page = self.load(VIEW)
        r = page.evaluate('''async () => {
          const R = window.review, cam = R.camera, d = new cam.position.constructor();
          cam.getWorldDirection(d);
          const parts = {};
          // (the world's parts and the tiles' objects', the line's default, #1145)
          for (const o of (await import('/src/reviewView.js')).partsOf(R.world)) {
            const p = parts[o.userData.part] ||= {visible: 0, hidden: 0, xray: 0, solid: 0};
            p[o.visible ? 'visible' : 'hidden']++;
            o.traverse((m) => { if (m.isMesh) p[m.material.transparent && m.material.opacity < 0.3 ? 'xray' : 'solid']++; });
          }
          return {pos: cam.position.toArray(), dir: d.toArray(), T: R.T, parts, at: location.search,
                  heights: R.views.heightAt, legend: !!document.querySelector('#view #rvHeightLegend'),
                  ground: R.ground.at(-2535, -9066)};
        }''')
        # (&from=-2560,-9067,194&at=-2523,-9065,195: stands there, looks at the point, its height given)
        self.assertEqual([round(v, 3) for v in r['pos']], [-2560, 194, 9067])
        want = [-2523 + 2560, 195 - 194, -(-9065 + 9067)]
        L = math.hypot(*want)
        for a, b in zip(r['dir'], want):
            self.assertAlmostEqual(a, b / L, places=3)
        self.assertEqual(r['T']['z'], 195)
        self.assertIn('from=-2560,-9067,194', page.evaluate('location.search'))  # (kept: the camera was not moved by hand)
        p = r['parts']
        self.assertEqual(p['buildings']['visible'], 0)
        self.assertGreater(p['buildings']['hidden'], 0)
        # (decks: see-through; the survey's decks are the tiles' on a line's page by default, #1145, as they come)
        self.assertEqual((p['decks']['solid'], p['bridges + tunnels']['solid']), (0, 0))
        self.assertGreater(p['decks']['xray'], 0)
        self.assertEqual(p['OSM roads']['xray'], 0)
        self.assertEqual(p['trees']['hidden'], 0)
        self.assertEqual(r['heights']['mode'], 'dem')
        self.assertGreater(r['heights']['cells'], 1000)
        # (over the 10 m grid itself, not over the ground file's lookup, which the page puts in terrain.height: that
        # read 0 wherever a tile is held. The street under the deck lies metres under the grid's average of the cells)
        h = r['heights']
        print(f"dem: {h['min']:.2f} to {h['max']:.2f} m")
        self.assertGreater(h['max'] - h['min'], 1)
        self.assertTrue(r['legend'])
        # the mark and the path where they are: their points on the screen hold their colours in the picture
        pts = page.evaluate('''() => {
          const R = window.review, cv = R.canvas, cam = R.camera, V = cam.position.constructor;
          const px = (x, y, z) => { const v = new V(x, z, -y).project(cam);
            return [Math.round((v.x + 1) / 2 * cv.clientWidth), Math.round((1 - v.y) / 2 * cv.clientHeight)]; };
          return {mark: px(-2535, -9066, R.ground.at(-2535, -9066)), path: px(-2540, -9068, R.ground.at(-2540, -9068) + 0.12)};
        }''')
        with Image.open(io.BytesIO(page.screenshot())) as im:
            im = im.convert('RGB')

            def seen(at, want, r=6):
                x0, y0 = at
                return any(near(im.getpixel((x, y)), want) for x in range(x0 - r, x0 + r + 1) for y in range(y0 - r, y0 + r + 1)
                           if 0 <= x < im.width and 0 <= y < im.height)
            self.assertTrue(seen(pts['mark'], MAGENTA), pts)
            self.assertTrue(seen(pts['path'], CYAN), pts)
            self.assertFalse(seen((40, 40), MAGENTA) or seen((40, 40), CYAN))  # (the sky's corner: neither)

    def test_a_section_is_a_slab_seen_square_on(self):
        page = self.load(SECTION)
        r = page.evaluate('''() => {
          const R = window.review, V = R.camera.position.constructor, planes = R.views.renderer.clippingPlanes;
          const inSlab = (x, y, z) => planes.every((p) => p.distanceToPoint(new V(x, z, -y)) >= 0);
          const o = R.views.ortho, d = new V();
          o.getWorldDirection(d);
          return {planes: planes.length, ortho: !!o?.isOrthographicCamera, dir: d.toArray(),
                  mid: inSlab(-2535, -9066, 198), off: inSlab(-2535 + 3, -9066 - 3, 198), scale: R.views.scale(),
                  labels: R.views.sectionGroup.children.filter((c) => c.isSprite).length,
                  url: location.search};
        }''')
        self.assertEqual((r['planes'], r['ortho']), (2, True))
        self.assertTrue(r['mid'])  # (on the line, inside the 3 m slab)
        self.assertFalse(r['off'])  # (4.2 m across from it)
        # (the line runs at 45° from north, north-east: the camera looks across it, to the north-west)
        self.assertAlmostEqual(r['dir'][0], -math.sqrt(0.5), places=2)
        self.assertAlmostEqual(r['dir'][2], -math.sqrt(0.5), places=2)
        self.assertEqual((r['scale']['section'], r['scale']['heading']), (True, 45))
        self.assertGreater(r['labels'], 10)  # (heights every 5 m, distances every 5 m)
        # (10 m along the line and 10 m up are the same on the screen: square on)
        s = r['scale']
        self.assertAlmostEqual(math.dist(s['at'], s['along']), math.dist(s['at'], s['up']), delta=1.5)
        page.evaluate('() => window.review.views.setSection(null)')
        self.assertEqual(page.evaluate('() => window.review.views.renderer.clippingPlanes.length'), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
