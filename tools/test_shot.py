# SPDX-License-Identifier: AGPL-3.0-or-later
"""Screenshot controls and isolation: python -P -E tools/test_shot.py."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image
from playwright.sync_api import sync_playwright, TimeoutError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import capture, combine, site
import gpu
import shot


HTML = '''<!doctype html><div id="view"><canvas id="gl" width="1280" height="720"></canvas></div>
<div id="loading" class="hidden"></div><div id="menu"><button id="btnStart">Start</button></div>
<select id="optWeather"><option value="dry">Dry</option></select>
<select id="optObst"><option value="off">Off</option></select>
<div id="top">HUD</div><div id="dash">Dashboard</div><div id="pausePanel">Pause</div><div id="msgs">Message</div>
<button id="touchToggle">Game controller</button>
<script>
const params = new URLSearchParams(location.search);
const vec = (values) => ({values, toArray() {return [...this.values]}, fromArray(a) {this.values = [...a]}});
window.camera = {position:vec([1,2,3]), quaternion:vec([0,0,0,1]), up:vec([0,1,0]), fov:60, near:.1, far:10000,
                zoom:1, aspect:1280/720, view:{enabled:true},
                clearViewOffset() {this.view.enabled=false}, updateProjectionMatrix() {}, updateMatrixWorld() {}};
window.drawCount = 0;
let chase = false;
document.addEventListener('keydown', e => {if (e.key === 'v') chase = true});
btnStart.onclick = () => {
  window.game = {paused:false, tram:{s:0,v:0,a:0}, route:{length:10000,
    at:s=>({x:s,y:s/2}), heading:()=>({hx:0,hy:1})}};
  window.traffic = {update() {}};
  window.run = {trafficView: {dispose() {}, }};
  menu.classList.add('hidden');
};
if (params.has('review')) {
  const at = params.get('at').split(',').map(Number);
  window.review = {camera, T:{x:at[0],y:at[1],z:99}, yaw:at[2]*Math.PI/180, ready:Promise.resolve(),
    layers:{classes:true, wire:false, source:false, kerbs:true, seams:true, findings:true, track:true, buildings:true},
    _applyLayers() {this.painted = this.layers.classes;}, painted:true,
    _render() {camera.position.fromArray([this.T.x + Math.round(this.yaw * 180 / Math.PI),this.T.z,this.T.y]);}};
  review._render();
  const box = document.createElement('div'); box.id='review'; document.body.append(box);
}
function frame() {
  if (window.game && !window.headless) {
    if (!game.paused) game.tram.s++;
    camera.position.fromArray([game.tram.s, chase ? 20 : 2, 3]);
  }
  const ctx = gl.getContext('2d'); ctx.fillStyle = '#344455'; ctx.fillRect(0,0,1280,720);
  ctx.fillStyle = '#778899'; ctx.fillRect(camera.position.values[0] % 400,20,50,50);
  if (window.review?.painted) { ctx.fillStyle = '#ff0000'; ctx.fillRect(600,300,40,40); }
  drawCount++; requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>'''


def fake(seen=None, key=None, calls=None, kws=None):
    """A capture for main()'s tests: a red picture a camera; seen gets each call's `key`, calls its cameras, kws its line
    and keywords."""
    def fake_capture(browser, root, line, s, view, dst, timeout, cams=None, **kwargs):
        if seen is not None:
            seen.append(kwargs.get(key))
        if calls is not None:
            calls.append(cams)
        if kws is not None:
            kws.append({'line': line, 's': s, 'view': view, **kwargs})
        out = []
        for d, _ in cams or [(dst, None)]:
            Image.new('RGB', (1280, 720), 'red').save(d)
            out.append({'camera': {'at': Path(d).name}, 'target_xy': {'x': 1, 'y': 2, 'yaw': 0}})
        return out if cams is not None else out[0]
    return fake_capture


class Shots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser, _ = gpu.launch(cls.pw, quiet=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'index.html').write_text(HTML, encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_cab_chase_and_review_are_paused_without_hud_and_reference_camera_is_locked(self):
        for view in ('cab', 'chase', 'review'):
            output = self.root / (view + '.png')
            before = (self.root / 'index.html').read_bytes()
            a = capture(self.browser, self.root, 17, 5064, view, output, 10)
            self.assertTrue(a['paused'])
            self.assertFalse(a['hud_visible'])
            self.assertTrue(a['canvas_visible'])
            self.assertFalse(a['view_offset_enabled'])
            if view != 'review':
                self.assertEqual(a['tram_s'], 5064)
            frozen = {**a['camera'], 'position': [11,22,33]}
            b = capture(self.browser, self.root, 17, 5064, view, self.root / ('ref-' + view + '.png'), 10,
                        pose=frozen, target=a['target_xy'])
            self.assertEqual(b['camera'], frozen)
            self.assertNotEqual(b['native_camera']['position'], frozen['position'])
            self.assertEqual((self.root / 'index.html').read_bytes(), before)
            with Image.open(output) as image:
                self.assertEqual(image.size, (1280,720))

    def test_load_timeout_closes_context_and_its_own_server(self):
        (self.root / 'index.html').write_text('<title>never ready</title>')
        count = len(self.browser.contexts)
        with self.assertRaises(TimeoutError):
            capture(self.browser, self.root, 17, 0, 'cab', self.root / 'no.png', .2)
        self.assertEqual(len(self.browser.contexts), count)
        self.assertFalse((self.root / 'no.png').exists())

    def test_servers_use_distinct_free_ports_and_pair_preserves_pixels(self):
        with site(self.root) as a, site(self.root) as b:
            self.assertNotEqual(a, b)
        for name, colour in [('a', 'red'), ('b', 'blue')]:
            Image.new('RGB', (20,10), colour).save(self.root / f'{name}.png')
        pair = self.root / 'pair.png'
        combine(self.root/'a.png', self.root/'b.png', pair, ['A','B'])
        with Image.open(pair) as image:
            self.assertEqual(image.size, (40,10 + shot.BAR))
            self.assertEqual(image.getpixel((0,shot.BAR)), (255,0,0))
            self.assertEqual(image.getpixel((20,shot.BAR)), (0,0,255))

    def test_an_overlays_files_stand_in_for_the_checkouts_at_the_same_paths(self):
        """#757: a place's ground file served over the checkout's; every other file, and a path out of the overlay, as ever."""
        import urllib.request
        (self.root / 'data').mkdir(exist_ok=True)
        (self.root / 'data' / 'a.bin').write_bytes(b'checkout')
        (self.root / 'data' / 'b.bin').write_bytes(b'only here')
        with tempfile.TemporaryDirectory() as over:
            (Path(over) / 'data').mkdir()
            (Path(over) / 'data' / 'a.bin').write_bytes(b'overlay')
            with site(self.root, over) as url, site(self.root) as plain:
                read = lambda u: urllib.request.urlopen(u, timeout=10).read()  # noqa: E731
                self.assertEqual(read(f'{url}/data/a.bin'), b'overlay')
                self.assertEqual(read(f'{url}/data/b.bin'), b'only here')
                self.assertEqual(read(f'{plain}/data/a.bin'), b'checkout')

    def test_a_missing_game_hook_is_named(self):
        (self.root / 'index.html').write_text(HTML.replace('window.drawCount = 0;', ''), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'window.drawCount'):
            capture(self.browser, self.root, 17, 5064, 'cab', self.root / 'x.png', 10)
        self.assertFalse((self.root / 'x.png').exists())

    def test_a_hook_the_picture_does_without_is_skipped_with_a_line(self):
        """#1020: alpha-4 has no trafficView.dispose, which only takes the traffic's cars off."""
        (self.root / 'index.html').write_text(HTML.replace('dispose() {}, ', ''), encoding='utf-8')
        with patch('builtins.print') as said:
            a = capture(self.browser, self.root, 17, 5064, 'cab', self.root / 'x.png', 10)
        self.assertTrue((self.root / 'x.png').exists())
        self.assertEqual(a['tram_s'], 5064)
        self.assertIn("the page lacks window.run.trafficView.dispose: its traffic's cars are not taken off",
                      [c.args[0] for c in said.call_args_list])

    def test_failed_reference_preserves_previous_images_and_removes_staging(self):
        output = self.root/'shots'
        output.mkdir()
        prior = output/'line17-s5064-cab-current.png'
        prior.write_bytes(b'previous successful image')
        fake_capture = fake()
        with patch.object(shot,'git',return_value='reference'), patch.object(shot,'capture',fake_capture), \
             patch.object(shot,'checkout',side_effect=FileNotFoundError('cache blob absent')), self.assertRaises(SystemExit):
            shot.main(['--line','17','--s','5064','--ref','origin/main','--out',str(output)], self.root)
        self.assertEqual(prior.read_bytes(), b'previous successful image')
        self.assertEqual(list(output.iterdir()), [prior])

    def test_weather_reaches_both_captures_and_names_the_files(self):
        output, seen = self.root/'shots-w', []
        fake_capture = fake(seen, 'weather')
        with patch.object(shot,'git',return_value='reference'), patch.object(shot,'capture',fake_capture), \
             patch.object(shot,'checkout',return_value=nullcontext(self.root)), \
             patch.object(shot,'sync_playwright',return_value=nullcontext()), \
             patch.object(shot.gpu,'launch',return_value=(MagicMock(),'fake')):
            shot.main(['--line','17','--s','5064','--weather','snow','--ref','origin/main','--out',str(output)], self.root)
        self.assertEqual(seen, ['snow', 'snow'])
        self.assertTrue((output/'line17-s5064-cab-snow-pair.png').exists())

    def test_drawn_takes_the_reviews_own_layers_off_in_both_pictures(self):
        """The review view paints the surface classes over the place; --drawn shows it as the game draws it (#13)."""
        red = lambda path: Image.open(path).convert('RGB').getpixel((620, 320)) == (255, 0, 0)
        capture(self.browser, self.root, 17, 10, 'review', self.root / 'painted.png', 10)
        capture(self.browser, self.root, 17, 10, 'review', self.root / 'drawn.png', 10, drawn=True)
        self.assertTrue(red(self.root / 'painted.png'))
        self.assertFalse(red(self.root / 'drawn.png'))
        output, seen = self.root / 'shots-d', []
        fake_capture = fake(seen, 'drawn')
        with patch.object(shot, 'git', return_value='reference'), patch.object(shot, 'capture', fake_capture), \
             patch.object(shot, 'checkout', return_value=nullcontext(self.root)), \
             patch.object(shot, 'sync_playwright', return_value=nullcontext()), \
             patch.object(shot.gpu, 'launch', return_value=(MagicMock(), 'fake')):
            shot.main(['--line', '17', '--s', '10', '--view', 'review', '--drawn', '--ref', 'origin/main', '--out', str(output)], self.root)
        self.assertEqual(seen, [True, True])
        self.assertTrue((output / 'line17-s10-review-drawn-pair.png').exists())
        with patch.object(shot, 'capture') as capture_, self.assertRaises(SystemExit) as e:
            shot.main(['--line', '17', '--s', '10', '--view', 'cab', '--drawn'], self.root)
        self.assertEqual(e.exception.code, 2)
        capture_.assert_not_called()

    def test_the_review_view_refuses_weather(self):
        """It paints the surface classes: a weather's pictures would be the same on both sides (#707, #835)."""
        with patch.object(shot, 'capture') as capture_, self.assertRaises(SystemExit) as e:
            shot.main(['--line','17','--s','5064','--view','review','--weather','snow'], self.root)
        self.assertEqual(e.exception.code, 2)
        capture_.assert_not_called()

    def loads(self):
        """The page addresses the sites serve while the `with` lasts: (a list, the patch)."""
        seen = []
        return seen, patch.object(shot.Quiet, 'log_message',
                                  lambda h, fmt, *a: seen.append(a[0].split()[1]) if a and str(a[0]).startswith('GET /?') else None)

    def test_several_cameras_from_one_review_page_opened_at_once(self):
        """#1020: one page load for any number of cameras, the review page at once, without the game's menu."""
        cams = [{'yaw': y, 'pitch': 20, 'dist': 30} for y in (0, 90, 200)]
        outs = [self.root / f'c{k}.png' for k in range(3)]
        seen, p = self.loads()
        with p:
            infos = capture(self.browser, self.root, 17, 0, 'review', outs[0], 10, target={'x': 5, 'y': 6, 'yaw': 0},
                            cams=list(zip(outs, cams)))
        self.assertEqual(len(seen), 1, seen)
        self.assertIn('&review&at=5,6,0,20,30', seen[0])
        self.assertEqual([i['native_camera']['position'][0] for i in infos], [5, 95, 205])  # (the fake's x: T.x + yaw)
        self.assertEqual([i['review_camera'] for i in infos], cams)
        self.assertTrue(all(i['tram_s'] is None for i in infos))  # (no game started)
        with Image.open(outs[0]) as a, Image.open(outs[1]) as b:
            self.assertNotEqual(a.tobytes(), b.tobytes())
        # (the reference: the same cameras as fixed poses, from one load of its own)
        seen.clear()
        with p:
            ref = capture(self.browser, self.root, 17, 0, 'review', self.root / 'r0.png', 10, target={'x': 5, 'y': 6, 'yaw': 0},
                          cams=[(self.root / f'r{k}.png', {'pose': i['camera']}) for k, i in enumerate(infos)])
        self.assertEqual(len(seen), 1, seen)
        self.assertEqual([i['camera'] for i in ref], [i['camera'] for i in infos])

    def test_orbit_names_the_files_by_camera_and_grids_them_with_the_reference(self):
        output, calls = self.root / 'shots-o', []
        with patch.object(shot, 'git', return_value='reference'), patch.object(shot, 'capture', fake(calls=calls)), \
             patch.object(shot, 'checkout', return_value=nullcontext(self.root)), \
             patch.object(shot, 'sync_playwright', return_value=nullcontext()), \
             patch.object(shot.gpu, 'launch', return_value=(MagicMock(), 'fake')):
            report = shot.main(['--line', '37', '--s', '0', '--view', 'review', '--at', '5959,688', '--orbit', '4',
                                '--yaw', '110', '--pitch', '8', '--dist', '20', '--ref', 'alpha-4', '--out', str(output)], self.root)
        self.assertEqual(len(calls), 2)  # (one capture a side, each with every camera)
        self.assertEqual([c['yaw'] for _, c in calls[0]], [110, 200, 290, 20])
        self.assertEqual([c['pose'] for _, c in calls[1]], [{'at': d.name} for d, _ in calls[0]])
        stem = 'line37-s0-review-at5959_688'
        for cam in ('y110p8d20', 'y200p8d20', 'y290p8d20', 'y20p8d20'):
            for side in ('current', 'reference', 'pair'):
                self.assertTrue((output / f'{stem}-{cam}-{side}.png').is_file(), (cam, side))
        with Image.open(output / f'{stem}-grid.png') as g:
            self.assertEqual(g.size, (2560, 4 * (720 + shot.CAPTION + shot.BAR)))  # (a camera a row: current | reference)
        self.assertEqual((report['picture'], len(report['shots'])), (f'{stem}-grid.png', 4))
        self.assertTrue((output / f'{stem}.json').is_file())

    def test_one_camera_named_and_out_a_jpg_file(self):
        output = self.root / 'one'
        with patch.object(shot, 'git', return_value='abc'), patch.object(shot, 'capture', fake()), \
             patch.object(shot, 'sync_playwright', return_value=nullcontext()), \
             patch.object(shot.gpu, 'launch', return_value=(MagicMock(), 'fake')):
            shot.main(['--line', '37', '--s', '0', '--view', 'review', '--at', '5959,688', '--yaw', '110', '--pitch', '8',
                       '--dist', '20', '--out', str(output)], self.root)
            self.assertEqual(sorted(p.name for p in output.iterdir()),  # (no reference unless asked)
                             ['line37-s0-review-at5959_688-y110p8d20-current.png', 'line37-s0-review-at5959_688-y110p8d20.json'])
            shot.main(['--line', '37', '--s', '0', '--view', 'review', '--at', '5959,688', '--name', 'liben',
                       '--out', str(output / 'docs' / 'liben.jpg')], self.root)
        self.assertEqual(sorted(p.name for p in (output / 'docs').iterdir()), ['liben.jpg', 'liben.json'])
        with Image.open(output / 'docs' / 'liben.jpg') as im:
            self.assertEqual(im.format, 'JPEG')

    def test_a_jpg_fits_200_kb(self):
        import random
        rnd = random.Random(1020)
        noise = Image.frombytes('RGB', (1280, 720), bytes(rnd.getrandbits(8) for _ in range(1280 * 720 * 3)))
        noise.save(self.root / 'noise.png')
        size = shot.jpg(self.root / 'noise.png', self.root / 'noise.jpg')
        self.assertLessEqual(size, shot.JPG_MAX)
        self.assertEqual((self.root / 'noise.jpg').stat().st_size, size)

    def test_cameras_parsed_and_refused(self):
        self.assertEqual(shot.parse_cams('110,8,20;290,8.5,20'),
                         [{'yaw': 110, 'pitch': 8, 'dist': 20}, {'yaw': 290, 'pitch': 8.5, 'dist': 20}])
        self.assertEqual(shot.cam_name({'yaw': 290, 'pitch': 8.5, 'dist': 20}), 'y290p8.5d20')
        self.assertEqual([c['yaw'] for c in shot.orbit(3, 300, 10, 20)], [300, 60, 180])
        for bad in (['--view', 'cab', '--cams', '0,8,20'], ['--view', 'review', '--cams', '0,8'],
                    ['--view', 'review', '--cams', '0,8,20', '--orbit', '2'], ['--view', 'review', '--out', 'x.gif']):
            with patch.object(shot, 'capture') as capture_, self.assertRaises(SystemExit) as e:
                shot.main(['--line', '17', '--s', '0', *bad], self.root)
            self.assertEqual(e.exception.code, 2, bad)
            capture_.assert_not_called()


class Views(unittest.TestCase):
    """#1020: the review page's views from shot.py, the same on both sides; a place's sections; the caption."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'data' / 'truth.json').write_text(json.dumps({'groundPlaces': {
            'note': 'the places', 'liben-deck': {'line': '37', 'at': [5947.0, 694.0], 'reach': 60, 'sections': [
                {'name': 'along the deck', 'from': [5915, 662], 'to': [5979, 726]},
                {'name': 'across it', 'from': [5930, 710], 'to': [5965, 675]}]}}}), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, args):
        calls, kws = [], []
        with patch.object(shot, 'git', return_value='abcdef0123'), patch.object(shot, 'capture', fake(calls=calls, kws=kws)), \
             patch.object(shot, 'checkout', return_value=nullcontext(self.root)), \
             patch.object(shot, 'sync_playwright', return_value=nullcontext()), \
             patch.object(shot.gpu, 'launch', return_value=(MagicMock(), 'fake')):
            report = shot.main([*args, '--out', str(self.root / 'out')], self.root)
        return report, calls, kws

    def test_the_views_reach_both_sides(self):
        report, calls, kws = self.run_main(['--line', '37', '--view', 'review', '--at', '5947,694', '--hide', 'buildings',
                                            '--xray', 'decks', '--mark', '5947,694:under the deck', '--path', '5935,684;5947,694',
                                            '--heights', 'dem', '--section', '5915,662,5979,726,3', '--ref', 'origin/main'])
        want = '&hide=buildings&xray=decks&mark=5947,694:under%20the%20deck&path=5935,684;5947,694&heights=dem'
        self.assertEqual([k['page_view'] for k in kws], [want, want])
        self.assertEqual(report['page_view'], want)
        # (the camera, then the section after it; the reference: the camera's pose, the section's own)
        self.assertEqual([sorted(c) for _, c in calls[0]], [['dist', 'pitch', 'yaw'], ['label', 'section', 'slug']])
        self.assertEqual(calls[1][1][1], {'section': [5915, 662, 5979, 726, 3]})
        self.assertIn('pose', calls[1][0][1])
        self.assertTrue((self.root / 'out' / 'line37-review-at5947_694-sec1-pair.png').is_file())

    def test_from_stands_and_looks_at_the_point_given(self):
        report, calls, kws = self.run_main(['--line', '37', '--view', 'review', '--at', '5960,700,207', '--from', '5925,672,206'])
        self.assertEqual(kws[0]['page_view'], '&from=5925,672,206')
        self.assertEqual(kws[0]['target'], {'x': 5960, 'y': 700, 'yaw': 0, 'z': 207})
        self.assertEqual(calls[0][0][1]['slug'], 'from')
        self.assertTrue((self.root / 'out' / 'line37-review-at5960_700-from5925_672_206-from-current.png').is_file())
        for bad in (['--from', '5925,672,206'], ['--at', '1,2', '--from', '1,2'], ['--at', '1,2', '--orbit', '2', '--from', '1,2,3']):
            with patch.object(shot, 'capture') as capture_, self.assertRaises(SystemExit) as e:
                shot.main(['--line', '37', '--view', 'review', *bad], self.root)
            self.assertEqual(e.exception.code, 2, bad)
            capture_.assert_not_called()
        with patch.object(shot, 'capture') as capture_, self.assertRaises(SystemExit):
            shot.main(['--line', '37', '--s', '0', '--hide', 'decks'], self.root)  # (cab: no review views)

    def test_a_place_gives_its_line_place_and_a_picture_a_section(self):
        report, calls, kws = self.run_main(['--place', 'liben-deck'])
        self.assertEqual((kws[0]['line'], kws[0]['view'], kws[0]['target']['x']), (37, 'review', 5947))
        self.assertEqual([c['label'] for _, c in calls[0]], ['along the deck', 'across it'])
        self.assertEqual(calls[0][0][1]['section'], [5915, 662, 5979, 726, 2.0])
        self.assertTrue((self.root / 'out' / 'line37-liben-deck-review-grid.png').is_file())
        with self.assertRaises(SystemExit):
            shot.main(['--place', 'nowhere'], self.root)

    def test_the_caption_says_what_and_where_north_lies(self):
        p = self.root / 'a.png'
        Image.new('RGB', (1280, 720), 'black').save(p)
        shot.caption(p, ['line 37 · at 1, 2 · y0p45d60', 'current abc1234 · data 2026-12-03c'],
                     {'at': [640, 360], 'north': [640, 300], 'east': [700, 360]})
        with Image.open(p) as im:
            self.assertEqual(im.size, (1280, 720 + shot.CAPTION))
            strip = im.crop((0, 720, 1280, 720 + shot.CAPTION)).convert('L')
            self.assertGreater(sum(1 for v in strip.crop((0, 0, 400, shot.CAPTION)).tobytes() if v > 128), 200)  # (the text)
            # (north straight up the picture: the arrow's shaft is upright in the strip's last 34 px)
            x = 1280 - 34
            self.assertTrue(all(strip.getpixel((x, y)) > 128 for y in range(720 + shot.CAPTION // 2 - 10 - 720,
                                                                              720 + shot.CAPTION // 2 + 10 - 720)))
            # (10 m are 60 px at the target: a 10 m bar, under 120 px long)
            bar = [x for x in range(1280 // 2, 1280 - 60) if strip.getpixel((x, 32)) > 128]
            self.assertTrue(55 <= len(bar) <= 70, len(bar))


class SameCheckout(unittest.TestCase):
    """Two captures of the real game in one checkout at one camera are the same picture (#689: a pair once differed in
    its trees). Needs data/ (python -I tools/snapshot.py data-fetch)."""
    ROOT = Path(__file__).resolve().parent.parent

    @unittest.skipUnless((ROOT / 'data' / 'line17.json').is_file(), 'needs data/: python -I tools/snapshot.py data-fetch')
    def test_two_captures_of_one_checkout_are_pixel_equal(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
            browser, _ = gpu.launch(pw, quiet=True)
            try:
                shots = [capture(browser, self.ROOT, 23, 0, 'cab', Path(tmp) / f'{k}.png', 240) for k in range(2)]
            finally:
                browser.close()
            with Image.open(Path(tmp) / '0.png') as a, Image.open(Path(tmp) / '1.png') as b:
                self.assertEqual(a.tobytes(), b.tobytes(), 'two captures of one checkout differ')
            self.assertEqual(shots[0]['near'], shots[1]['near'])
            self.assertTrue(all(s['fill_from_camera'] == 0 for s in shots[0]['near'].values() if s['fill_from_camera'] is not None),
                            shots[0]['near'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
