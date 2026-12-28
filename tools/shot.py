# SPDX-License-Identifier: AGPL-3.0-or-later
"""Render a paused view and the same camera in a reference checkout (#158).

    python -P -E tools/shot.py --line 17 --s 5064 --view cab --ref origin/main
    python -P -E tools/shot.py --line 17 --s 5064 --view review --ref ../other-checkout
    python -P -E tools/shot.py --line 17 --s 0 --view review --at 3185.9,3756.8 --dist 25   # a place off the route
python -P -E tools/shot.py --line 17 --s 18149 --view review --drawn            # from above as the game draws it, no class paint
    python -P -E tools/shot.py --line 17 --s 5064 --view chase --vehicle t3simple --livery sample.t3simple-green
    python -P -E tools/shot.py --line 22 --s 6330 --view cab --weather snow   # bare crowns, snow on the ground
    python -P -E tools/shot.py --line 37 --s 3420 --view cab --plain --ref .   # as a player sees it (the ground's
                                                                   # tiles, #30) against every tile in detail
    python -P -E tools/shot.py --line 17 --s 12568 --view review --at=-755,-1450 --ref . --overlay reports/places/rasinovo-quay/overlay
                                                                   # a place's ground (tools/ground_place.py --overlay,
                                                                   # #757) against the checkout's own
    python -P -E tools/shot.py --line 9 --view review --from=2207.4,-675.9,241.7 --at=-1422.2,589.9,298 --fov 12
                                                                   # stand in Seifertova at Lipanská, zoomed on the
                                                                   # castle 3.8 km off (the landmarks past the fog, #715)
    python -P -E tools/shot.py --line 17 --s 5064 --view cab --ref . --params gfx=front   # what a drawing switch
                                                                   # changes (src/gfx.js, #705)
    python -P -E tools/shot.py --line 37 --s 0 --view review --at 5959,688 --orbit 4 --pitch 20 --dist 40 --ref origin/main
                                                                   # four cameras round a place from one page load a
                                                                   # side, as a labelled grid (#1020)
    python -P -E tools/shot.py --line 37 --s 0 --view review --at 5959,688 --cams "110,8,20;290,8,20" --jpg
    python -P -E tools/shot.py --line 37 --s 0 --view review --at 5959,688 --out docs/reviews/1020/liben.jpg
    python -P -E tools/shot.py --line city --view review --at=-725.3,-2598.9 --cams "355,6,28" --plain
                                                                   # the city's tiles (src/cityMain.js), the window
                                                                   # round the camera alone: every tile is too many
                                                                   # one picture of at most 200 KB for docs/reviews/

Writes individual PNGs, a labelled side-by-side PNG, and camera/data hashes to reports/shots/; with several cameras
(--cams, --orbit) one picture each and a labelled grid of them. A review camera's file names carry it (-y110p8d20),
--name sets the name, --out FILE.png|.jpg writes only the picture that sums the run up (the grid, else the pair,
else the picture) and its JSON beside it, --jpg JPEGs of at most 200 KB. The reference is drawn only when --ref
names one (#1020; before, origin/main by default), at the current pictures' cameras, from one page load too.
Git references are exported temporarily and use verified published files from TRAMDATA_CACHE.
Directories use their working data. Both sites use their own free localhost port, sequential pages,
the same seed, no moving traffic and no HUD. The reference camera is locked to the current camera. A review with
--at opens the review page at once, without the game's menu and start (#1020). A hook a picture does without
(OPTIONAL) is skipped with a line where an older reference lacks it.
"""
import argparse
from contextlib import contextmanager
import functools
import http.server
import json
import math
from pathlib import Path
import re
import sys
import shutil
import threading
import time
import tempfile
import urllib.parse

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Error as PlaywrightError, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing
import gpu
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)
import snapshot
from data_reference import ROOT, checkout, digest, git


class Quiet(http.server.SimpleHTTPRequestHandler):
    overlay = None  # a folder whose files stand in for the checkout's at the same paths (--overlay)

    def translate_path(self, path):
        p = super().translate_path(path)
        if self.overlay:
            try:
                q = Path(self.overlay) / Path(p).resolve().relative_to(Path(self.directory).resolve())
            except ValueError:
                return p
            if q.is_file():
                return str(q)
        return p

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, *args):
        pass


class Site(http.server.ThreadingHTTPServer):
    # (the page asks for its modules all at once: the default backlog of 5 refuses some while the machine is busy with
    # other jobs, and the page then says its code did not load; tools/serve.py's server has the same 128)
    request_queue_size = 128


@contextmanager
def site(root, overlay=None):
    # The kernel reserves this ephemeral socket before any browser is started.
    handler = type('Overlaid', (Quiet,), {'overlay': str(overlay)}) if overlay else Quiet
    server = Site(('127.0.0.1', 0), functools.partial(handler, directory=str(root)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


HIDE = 'body > :not(#view):not(#gl):not(#cab) { display:none !important }'
# The game internals this tool drives (src/main.js, run.js, review.js); a renamed one fails here
# by name instead of as a timeout or a blank picture.
HOOKS = {'game': ['window.game.route.at', 'window.game.route.heading', 'window.game.tram', 'window.drawCount'],
         'review': ['window.review.ready', 'window.review.T', 'window.review._render', 'window.review.camera']}
# (hooks a picture does without: an older checkout lacks them, and its pictures are taken all the same, with one line
# saying what was skipped, #1020: alpha-4 has no trafficView.dispose, which only takes the traffic's cars off)
OPTIONAL = {'game': {'window.run.trafficView.dispose': "its traffic's cars are not taken off"}}
BAR = 36  # label strip above the pair
JPG_MAX = 200_000  # (bytes: a picture for docs/reviews/, DEVELOPING.md)
CAPTION = 50  # (px: the strip under every picture, #1020: what it shows, from which commit and data, north and metres)


def missing(page, names):
    return page.evaluate('''names => names.filter(n => {
      try { return (0, eval)(n) === undefined; } catch { return true; } })''', names)


def require(page, part):
    if lost := missing(page, HOOKS[part]):
        raise RuntimeError(f"the page lacks {', '.join(lost)}: shot.py drives these, update it with the game")
    for name in missing(page, list(OPTIONAL.get(part, {}))):
        print(f'the page lacks {name}: {OPTIONAL[part][name]}', flush=True)


def cam_name(c):
    """A review camera in a file name: 'y110p8d20' (yaw and pitch in degrees, distance in m); a section its own ('sec1')."""
    if 'section' in c or 'from' in c:
        return c.get('slug') or ('section' if 'section' in c else 'from')
    return f"y{c['yaw']:g}p{c['pitch']:g}d{c['dist']:g}"


def parse_cams(text):
    """--cams 'yaw,pitch,dist;…' as review cameras; ValueError when a camera is not three numbers."""
    out = []
    for part in text.split(';'):
        v = [float(x) for x in part.split(',')]
        if len(v) != 3 or not all(math.isfinite(x) for x in v) or v[2] <= 0:
            raise ValueError(part)
        out.append({'yaw': v[0], 'pitch': v[1], 'dist': v[2]})
    return out


def orbit(n, yaw, pitch, dist):
    """N cameras round the target, the first at `yaw`, each 360/N degrees on."""
    return [{'yaw': round((yaw + i * 360 / n) % 360, 1), 'pitch': pitch, 'dist': dist} for i in range(n)]


def font(size=20):
    for name in ('DejaVuSans.ttf', 'arial.ttf', 'Arial.ttf', 'LiberationSans-Regular.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def capture(browser, root, line, s, view, output, timeout, pose=None, target=None, dist=60, pitch=45, picks=(), plain=False, weather='dry',
            overlay=None, params='', drawn=False, cams=None, page_view='', fov=None):
    """One page load, one picture or several. cams: [(output, camera)] for several, each camera a review camera
    ({'yaw', 'pitch', 'dist'}: degrees and m round the target) or {'pose': a captured camera} (a reference locked to
    the current one's) or {'section': [x1, y1, x2, y2, w]} (a side view of a slab, src/reviewView.js); then a list of
    the pictures' infos is returned, else the one picture's info. A review view with a target (--at) opens the review
    page at once, without the game's menu (#1020). page_view: the review page's view parameters (page_view), on both sides ('&hide=decks',
    '&from=x,y,z': then the target is the point looked at, its z given or the ground's)."""
    single = cams is None
    if single:
        cams = [(output, {'pose': pose} if pose else ({'yaw': target['yaw'], 'pitch': pitch, 'dist': dist}
                                                       if view == 'review' and target else None))]
    first = cams[0][1] or {}
    context = browser.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1)
    context.add_init_script('''window.headless = true;
      let state = 158; Math.random = () => ((state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296);''')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    deadline = time.monotonic() + timeout * len(cams)

    def remaining():
        return max(1, (deadline - time.monotonic()) * 1000)

    try:
        with site(root, overlay) as url:
            print(f'Loading line {line}, {view}: {root}' + (f' under {overlay}' if overlay else ''), flush=True)
            keep = '' if plain else '&keepgeo'  # (plain: the ground's tiles round the camera only, as a player loads, #30)
            keep += ''.join(f'&{q}' for q in params.split('&') if q)  # (--params: a drawing switch, src/gfx.js)
            if not (view == 'review' and target):  # (the route's point at s, from the game)
                page.goto(f'{url}/?line={line}&seed=158{keep}', timeout=remaining())
                page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && "
                                       "!document.getElementById('menu')?.classList.contains('hidden')", timeout=remaining())
                menu_ui.select(page, '#optWeather', weather)
                menu_ui.select(page, '#optObst', 'off')
                if page.locator('#selStop').count():
                    menu_ui.select(page, '#selStop', index=0)
                    menu_ui.select(page, '#selTrip', index=0)
                if page.locator('#optTemp').count():
                    menu_ui.select(page, '#optTemp', 'autumn')
                # the menu's vehicle and livery, where this checkout offers them (a reference before #529 has no liveries)
                for sel, value in picks:
                    if value and page.locator(f'{sel} option[value="{value}"]').count():
                        menu_ui.select(page, sel, value)
                        page.dispatch_event(sel, 'change')
                page.click('#btnStart', timeout=remaining())
                page.wait_for_function('() => window.game && window.camera', timeout=remaining())
                require(page, 'game')
                point = page.evaluate('''s => {
                  const g = window.game;
                  if (s < 0 || s > g.route.length) throw new Error(`s ${s} outside route 0..${g.route.length}`);
                  g.tram.s = s; g.tram.v = 0; g.tram.a = 0; g.paused = true;
                  window.run?.trafficView?.dispose?.(); window.traffic.update = () => {};
                  const p = g.route.at(s), h = g.route.heading(s);
                  return {x: p.x, y: p.y, yaw: Math.atan2(h.hx, h.hy) * 180 / Math.PI};
                }''', s)
                target = target or point
            if view == 'review':
                c = first if 'yaw' in first else {'yaw': target['yaw'], 'pitch': pitch, 'dist': dist}
                at = f"{target['x']},{target['y']},{c['yaw']},{c['pitch']},{c['dist']}"
                if 'from=' in page_view:  # (stand at `from`, look at the target: its height given, else the ground's)
                    at = f"{target['x']},{target['y']}" + (f",{target['z']}" if target.get('z') is not None else '')
                page.goto(f'{url}/?line={line}&seed=158{keep}&review&at={at}{page_view}', timeout=remaining())
                page.wait_for_function('() => window.review', timeout=remaining())
                require(page, 'review')
                page.evaluate('''() => { window._shotReady = false;
                  window.review.ready.then(() => { window._shotReady = true; }); }''')
                page.wait_for_function('() => window._shotReady', timeout=remaining())
                page.add_style_tag(content=HIDE)
                if drawn:  # (the place as the game draws it: none of the review's own layers over it, #13)
                    page.evaluate('''() => { const R = window.review;
                      for (const k of ['classes', 'wire', 'source', 'kerbs', 'seams', 'findings', 'track']) R.layers[k] = false;
                      R._applyLayers(); }''')
                # (its own render kept: each camera renders with it, then it is stopped so that the picture holds)
                page.evaluate('() => { window._shotRender = window.review._render.bind(window.review); window._shotRender(); }')
            else:
                if view == 'chase':
                    # V is handled before pause. The zero wheel event makes the native orbit snap
                    # to its target, rather than easing from the menu preview camera.
                    page.evaluate('window.game.paused = false')
                    page.keyboard.press('v')
                    page.evaluate("window.game.paused = true; document.getElementById('gl').dispatchEvent(new WheelEvent('wheel', {deltaY:0}));")
                page.add_style_tag(content=HIDE)
                count = page.evaluate('window.drawCount')
                page.evaluate('window.headless = false')
                page.wait_for_function('n => window.drawCount >= n + 2', arg=count, timeout=remaining())
                page.evaluate('window.headless = true')
            out = []
            for dst, cam in cams:
                cam = cam or {}
                if 'section' in cam:  # (a side view of a slab along a line: the page's own, src/reviewView.js)
                    x1, y1, x2, y2, w = cam['section']
                    if not page.evaluate('() => !!window.review.views?.setSection'):
                        raise RuntimeError("the page draws no sections (src/reviewView.js, #1020): the reference is older")
                    page.evaluate('''s => { window.review.views.setSection({a: [s[0], s[1]], b: [s[2], s[3]], w: s[4]});
                      window.review.dirty = true; }''', [x1, y1, x2, y2, w])
                if 'yaw' in cam and view == 'review':  # (the review's own camera round the target)
                    page.evaluate('''c => { const R = window.review;
                      R.yaw = c.yaw * Math.PI / 180; R.pitch = c.pitch * Math.PI / 180; R.dist = c.dist;
                      R._render = window._shotRender; R._render(); }''', cam)
                if fov and not cam.get('pose'):  # (--fov: the camera's field of view, a zoomed view; a reference takes the pose's)
                    # (window.freeCam: the game's own posing, src/cameras.js poseCamera, would set its field of view back)
                    page.evaluate('''f => { const R = window.review, c = R ? R.camera : window.camera; window.freeCam = true;
                      c.fov = f; c.updateProjectionMatrix(); if (R) { R._render = window._shotRender; R._render(); } }''', fov)
                info = page.evaluate('''pose => {
                  const R = window.review, cam = R ? R.camera : window.camera;
                  cam.clearViewOffset(); cam.updateProjectionMatrix();
                  const native = {position: cam.position.toArray(), quaternion: cam.quaternion.toArray(),
                                  up: cam.up.toArray(), fov: cam.fov, near: cam.near, far: cam.far,
                                  zoom: cam.zoom, aspect: cam.aspect};
                  if (pose) {
                    cam.position.fromArray(pose.position); cam.quaternion.fromArray(pose.quaternion);
                    cam.up.fromArray(pose.up); Object.assign(cam, {fov:pose.fov, near:pose.near, far:pose.far,
                                                                 zoom:pose.zoom, aspect:pose.aspect});
                    cam.clearViewOffset(); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
                  }
                  if (R) { R._render = () => {}; R.dirty = true; } // the captured camera stays fixed through the next draw
                  const g = window.game;
                  return {camera: pose || native, native_camera: native, target: R ? R.T : null,
                          tram_s: g ? g.tram.s : null, paused: g ? g.paused : true, view_offset_enabled:!!cam.view?.enabled,
                          canvas_visible: document.getElementById('gl').getBoundingClientRect().width > 0,
                          hud_visible: [...document.body.children].some(e => !['view','gl','cab'].includes(e.id) &&
                            getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().height > 0)};
                }''', cam.get('pose'))
                if not info['canvas_visible']:
                    raise RuntimeError('the scene canvas is hidden; refusing a blank screenshot')
                # (the caption's north and metres: where the target and points 10 m from it lie, src/reviewView.js)
                info['scale'] = page.evaluate('() => window.review?.views?.scale?.() ?? null')
                if plain:  # (the window round the captured camera and the route ahead, waited for: src/groundFile.js)
                    page.evaluate('''async () => {
                      const g = window.groundTiles, cam = window.review ? window.review.camera : window.camera;
                      if (!g) return;
                      const pts = [[cam.position.x, -cam.position.z]], r = window.game?.route, s = window.game?.tram.s ?? 0;
                      if (r) for (let d = 0; d <= 1000; d += 100) { const p = r.at(Math.min(r.length, s + d)); pts.push([p.x, p.y]); }
                      g.last = Infinity;
                      await g.update(pts, g.reach(window.scene?.fog.far ?? 950));
                      g.drain();
                    }''')
                # (what stands on the drawn tiles comes in files of its own after their ground, src/tileObjects.js: waited for,
                # or a picture now and then held a place without its trees, tracks and buildings, #1234)
                page.wait_for_function('() => window.tileObjects?.settled ?? true', timeout=remaining())
                # the small things drawn near the camera (src/nearbatch.js, #610) refill only once the camera has moved a
                # tenth of their range: refilled round the captured camera before the drawn frame, so the picture does not
                # hold where the camera was before it (#689)
                page.evaluate('() => { for (const s of window.nearBatches?.sets ?? []) s.dirty = true; }')
                count = page.evaluate('window.drawCount')
                if count is None:  # (the city's page counts no draws: it draws every frame, src/cityMain.js)
                    page.evaluate('() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))')
                else:
                    page.wait_for_function('n => window.drawCount > n', arg=count, timeout=remaining())
                page.screenshot(path=str(dst), timeout=remaining())
                # what of them the picture holds: per name its range, drawn and kept instances, and how far its fill is from
                # the camera (0: filled round it). Every tile adds sets of its own under the same names
                # (src/tileObjects.js), in the order its files arrive: summed by name, the farthest fill kept, so two
                # captures of one view say the same whichever tile came first (#1597)
                info['near'] = page.evaluate('''() => {
                  const nb = window.nearBatches, cam = window.review ? window.review.camera : window.camera;
                  if (!nb) return null;
                  const out = {};
                  for (const s of nb.sets) {
                    const o = out[s.name] ??= {range: 0, drawn: 0, total: 0, fill_from_camera: null};
                    o.range = Math.max(o.range, Math.round(s.range)); o.drawn += s.mesh.count; o.total += s.total;
                    if (s.at) o.fill_from_camera = Math.max(o.fill_from_camera ?? 0,
                      Math.round(Math.hypot(s.at[0] - cam.position.x, s.at[1] - cam.position.z) * 10) / 10);
                  }
                  return out;
                }''')
                if errors:
                    raise RuntimeError('; '.join(errors))
                inputs = [*sorted((root / 'data').glob(f'line{line}.*')), root/'data/truth.json', root/'data/MANIFEST.json']
                info.update(target_xy=target, review_camera=cam if 'yaw' in cam else None, section=cam.get('section'),
                            page_errors=errors,
                            image_sha256=digest(dst), settings={'viewport':[1280,720], 'seed':158, 'trip_index':0, 'weather':weather},
                            data_sha256={p.name: digest(p) for p in inputs if p.is_file()})
                out.append(info)
            return out[0] if single else out
    finally:
        context.close()


def caption(path, lines, scale):
    """A strip under the picture (#1020): its lines of text on the left; on the right a scale bar of round metres and
    a north arrow (a section: the bar along its line, and its line's bearing), from `scale` (src/reviewView.js
    ReviewView.scale: where the target and the points 10 m from it lie in the picture); without it the text alone."""
    with Image.open(path) as im:
        out = Image.new('RGB', (im.width, im.height + CAPTION), '#20242b')
        out.paste(im, (0, 0))
        y0 = im.height
    d, f = ImageDraw.Draw(out), font(15)
    for k, t in enumerate(lines[:2]):
        d.text((10, y0 + 13 + k * 20), t, fill='white', font=f, anchor='lm')
    if scale:
        side, at = bool(scale.get('section')), scale['at']
        to = scale.get('along' if side else 'east')
        per = math.dist(at, to) / 10 if to else 0  # (pixels a metre at the target)
        cx, cy = out.width - 34, y0 + CAPTION // 2
        if per > 0:
            m = next((m for m in (1, 2, 5, 10, 20, 50, 100, 200, 500) if m * per >= 60), 500)
            x1 = out.width - 80
            x0, yb = max(out.width // 2, x1 - m * per), y0 + 32
            d.line([(x0, yb), (x1, yb)], fill='white', width=3)
            for x in (x0, x1):
                d.line([(x, yb - 6), (x, yb + 2)], fill='white', width=2)
            d.text(((x0 + x1) / 2, yb - 12), f'{m} m' + ('' if side else ' at the target'), fill='white', font=font(13), anchor='mm')
        if side:
            d.text((cx, cy), f"{scale['heading']}°", fill='white', font=f, anchor='mm')
            d.text((cx, cy + 15), 'bearing', fill='#aab', font=font(10), anchor='mm')
        elif scale.get('north'):
            dx, dy = scale['north'][0] - at[0], scale['north'][1] - at[1]
            r = math.hypot(dx, dy)
            if r > 1e-6:
                ux, uy = dx / r, dy / r
                tip, tail = (cx + ux * 15, cy + uy * 15), (cx - ux * 15, cy - uy * 15)
                d.line([tail, tip], fill='white', width=3)
                d.polygon([tip, (tip[0] - ux * 8 - uy * 6, tip[1] - uy * 8 + ux * 6), (tip[0] - ux * 8 + uy * 6, tip[1] - uy * 8 - ux * 6)], fill='white')
                d.text((cx + ux * 25, cy + uy * 25), 'N', fill='white', font=font(12), anchor='mm')
    out.save(path)


def combine(current, reference, output, labels):
    with Image.open(current) as a, Image.open(reference) as b:
        image = Image.new('RGB', (a.width + b.width, max(a.height, b.height) + BAR), '#20242b')
        image.paste(a, (0, BAR))
        image.paste(b, (a.width, BAR))
        draw, f = ImageDraw.Draw(image), font()
        draw.text((12, BAR // 2), labels[0], fill='white', font=f, anchor='lm')
        draw.text((a.width + 12, BAR // 2), labels[1], fill='white', font=f, anchor='lm')
        image.save(output)


def grid(cells, output, cols):
    """The pictures [(path, label)] in rows of `cols`, each under its label's strip (#1020: several cameras at once)."""
    ims = [Image.open(p) for p, _ in cells]
    try:
        w, h = max(i.width for i in ims), max(i.height for i in ims) + BAR
        rows = math.ceil(len(ims) / cols)
        image = Image.new('RGB', (w * min(cols, len(ims)), h * rows), '#20242b')
        draw, f = ImageDraw.Draw(image), font()
        for k, (im, (_, label)) in enumerate(zip(ims, cells)):
            x, y = (k % cols) * w, (k // cols) * h
            image.paste(im, (x, y + BAR))
            draw.text((x + 12, y + BAR // 2), label, fill='white', font=f, anchor='lm')
        image.save(output)
    finally:
        for im in ims:
            im.close()


def jpg(src, dst, limit=JPG_MAX):
    """A PNG as a JPEG of at most `limit` bytes (DEVELOPING.md's size for docs/reviews/): the quality lowered to 60,
    then the picture made smaller, until it fits. Returns its size in bytes."""
    import io
    with Image.open(src) as im:
        im = im.convert('RGB')
        while True:
            for q in (90, 85, 80, 75, 70, 65, 60):
                buf = io.BytesIO()
                im.save(buf, 'JPEG', quality=q, optimize=True)
                if buf.tell() <= limit:
                    with replacing(dst, 'wb') as f:
                        f.write(buf.getvalue())
                    return buf.tell()
            im = im.resize((round(im.width * 0.85), round(im.height * 0.85)), Image.LANCZOS)


def snapshot_of(checkout_root):
    """The data snapshot a checkout's data/MANIFEST.json names ('2026-12-03c'), or '?'."""
    try:
        with open(Path(checkout_root) / 'data' / 'MANIFEST.json', encoding='utf-8') as f:
            return json.load(f).get('snapshot') or '?'
    except (OSError, ValueError):
        return '?'


def place_of(root, name):
    """A ground place of data/truth.json (groundPlaces, tools/ground_place.py) by its name; KeyError with the names."""
    with open(Path(root) / 'data' / 'truth.json', encoding='utf-8') as f:
        places = {k: v for k, v in json.load(f).get('groundPlaces', {}).items() if isinstance(v, dict)}
    if name not in places:
        raise KeyError(f"no ground place {name!r} in data/truth.json (groundPlaces): {', '.join(sorted(places))}")
    return places[name]


def numbers(text, n, m=None):
    """'1,2,3' as n to m floats, or ValueError."""
    v = [float(x) for x in str(text).split(',')]
    if not n <= len(v) <= (m or n) or not all(math.isfinite(x) for x in v):
        raise ValueError(text)
    return v


def line_arg(v):
    """--line: a line's number, or `city`."""
    return v if v == 'city' else int(v)


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--line', type=line_arg, help='the line (with --place, the place\'s), or `city`: the city\'s tiles in a '
                    'review view with --at (src/cityMain.js, #1152)')
    ap.add_argument('--s', type=float, help='the route position (not needed by a review view with --at or --place)')
    ap.add_argument('--view', choices=('cab', 'chase', 'review'), default='cab')
    ap.add_argument('--ref', help='reference directory or git revision, drawn at the same cameras (none unless given; '
                    'before #1020 origin/main)')
    ap.add_argument('--cache', help='read-only machine cache (default TRAMDATA_CACHE)')
    ap.add_argument('--timeout', type=float, default=240, help='seconds per capture, including loading')
    ap.add_argument('--out', type=Path, default=root / 'reports/shots',
                    help='a folder (default reports/shots), or a .png or .jpg file for the one picture that sums the run up')
    ap.add_argument('--name', help='the files\' name before -current, -reference, -pair, -grid (default from the line, s, '
                    'view, place and camera)')
    ap.add_argument('--jpg', action='store_true', help=f'JPEGs of at most {JPG_MAX // 1000} KB, as docs/reviews/ takes them')
    ap.add_argument('--at', help='review: the place to look at, X,Y in the local frame (default the route at s); with '
                    '--from X,Y,Z, the point looked at (its height, else the ground\'s)')
    ap.add_argument('--dist', type=float, default=60, help='review: the camera\'s distance in m (default 60)')
    ap.add_argument('--pitch', type=float, default=45, help='review: degrees down from level (default 45)')
    ap.add_argument('--yaw', type=float, default=0, help='review with --at: the heading looked along, degrees')
    ap.add_argument('--cams', help='review: several cameras from one page load, "yaw,pitch,dist;…" (degrees, m)')
    ap.add_argument('--orbit', type=int, help='review: N cameras round the place, from --yaw on, at --pitch and --dist')
    # (#1020: the review page's views, src/reviewView.js, on both sides)
    ap.add_argument('--from', dest='from_', help='review: stand at X,Y,Z and look at --at (under a deck: Z under it)')
    ap.add_argument('--fov', type=float, help='the camera\'s vertical field of view in degrees: a zoomed view under the '
                    'page\'s own (the reference drawn through the same)')
    ap.add_argument('--hide', help='review: the world\'s parts left out, e.g. decks,buildings (src/reviewView.js PARTS)')
    ap.add_argument('--xray', help='review: the world\'s parts drawn see-through, e.g. decks')
    ap.add_argument('--section', action='append', help='review: a side view of a slab X1,Y1,X2,Y2[,W] (W m wide, '
                    'default 2), square on, with a grid of heights; one picture each, from one page load')
    ap.add_argument('--mark', action='append', help='review: a pin X,Y[,Z]:label (repeatable)')
    ap.add_argument('--path', action='append', help='review: a line laid on the ground, "X1,Y1;X2,Y2;…" (repeatable)')
    ap.add_argument('--heights', nargs='?', const='z', choices=('z', 'dem', 'survey'),
                    help='review: the ground coloured by its height (z), or by its height over the line\'s bare-earth grid '
                    '(dem) or over the survey (survey), with a legend')
    ap.add_argument('--place', help='review: a ground place of data/truth.json (groundPlaces) by name: its line, --at and '
                    'overlay (reports/places/NAME/overlay, where built), and a section picture for each of its sections')
    ap.add_argument('--plain', action='store_true', help='the current checkout without ?keepgeo: the ground as a player sees it (#30)')
    ap.add_argument('--ref-plain', action='store_true', help='the reference without ?keepgeo')
    ap.add_argument('--vehicle', help='the tram model picked in the menu (assets/vehicles.json; default the first)')
    ap.add_argument('--weather', choices=('dry', 'rain', 'leaves', 'snow'), default='dry',
                    help="the menu's weather in both pictures (snow: winter, bare crowns; leaves: autumn)")
    ap.add_argument('--livery', help='the livery picked in the menu (#529; default the vehicle\'s own)')
    ap.add_argument('--overlay', type=Path, help='a folder whose files stand in for the current checkout\'s at the same paths '
                    '(a place\'s ground: tools/ground_place.py --overlay); the reference is drawn without it')
    ap.add_argument('--params', default='', help='added to the current checkout\'s page address, e.g. gfx=front (src/gfx.js); '
                    'the reference is drawn without it, so --ref . shows what a switch changes')
    ap.add_argument('--drawn', action='store_true', help='review: as the game draws the place, without the surface classes, '
                    'kerbs, seams and track line painted over it, in both pictures')
    a = ap.parse_args(argv)
    sections, place = [], None
    if a.place:
        try:
            place = place_of(root, a.place)
        except (KeyError, OSError, ValueError) as e:
            ap.error(f'--place: {e}')
        a.view = 'review'
        a.line = a.line or int(place['line'])
        a.at = a.at or f"{place['at'][0]},{place['at'][1]}"
        built = root / 'reports' / 'places' / a.place / 'overlay'
        if a.overlay is None and built.is_dir():
            a.overlay = built
        sections = [{'section': [*sec['from'], *sec['to'], 2.0], 'slug': f'sec{k + 1}', 'label': sec.get('name', f'section {k + 1}')}
                    for k, sec in enumerate(place.get('sections') or [])]
    if a.line is None:
        ap.error('--line, or --place')
    review_only = [o for o, v in (('--from', a.from_), ('--hide', a.hide), ('--xray', a.xray), ('--section', a.section),
                                  ('--mark', a.mark), ('--path', a.path), ('--heights', a.heights)) if v]
    if review_only and a.view != 'review':
        ap.error(f"{', '.join(review_only)}: the review view's, not cab's or chase's")
    if a.drawn and a.view != 'review':
        ap.error('--drawn takes the review view\'s layers off: cab and chase have none')
    if a.overlay and not a.overlay.is_dir():
        ap.error(f'--overlay: no folder {a.overlay}')
    if a.view == 'review' and a.weather != 'dry':
        ap.error('--weather: the review view paints the surface classes and draws no weather; --view cab or chase shows it')
    if (a.cams or a.orbit) and a.view != 'review':
        ap.error('--cams and --orbit place the review view\'s camera: cab and chase follow the tram')
    if sum(bool(x) for x in (a.cams, a.orbit, a.from_)) > 1:
        ap.error('one of --cams, --orbit and --from (--section adds its pictures after theirs)')
    if a.orbit is not None and a.orbit < 1:
        ap.error('--orbit takes a number of cameras, 1 or more')
    if a.from_ and not a.at:
        ap.error('--from needs --at, the point looked at')
    one = a.out.suffix.lower() in ('.png', '.jpg', '.jpeg')  # (--out a file: the one picture that sums the run up)
    if a.out.suffix and not one:
        ap.error('--out is a folder, or a .png or .jpg file')
    want_jpg = a.jpg or (one and a.out.suffix.lower() != '.png')
    cams = None
    try:
        if a.cams:
            cams = parse_cams(a.cams)
        elif a.orbit:
            cams = orbit(a.orbit, a.yaw, a.pitch, a.dist)
        if a.section:  # (the sections' pictures after the others, from the same page load)
            sections = [{'section': [*v[:4], v[4] if len(v) > 4 and v[4] > 0 else 2.0], 'slug': f'sec{k + 1}',
                         'label': f'section {k + 1}'} for k, v in enumerate(numbers(t, 4, 5) for t in a.section)]
        frm = numbers(a.from_, 3) if a.from_ else None
        for m in a.mark or []:
            numbers(m.partition(':')[0], 2, 3)
        for p in a.path or []:
            [numbers(q, 2) for q in p.split(';')]
    except ValueError as e:
        ap.error(f'a camera, section, --from, --mark or --path is not well formed: "{e}"')
    q = functools.partial(urllib.parse.quote, safe=',;:.-')
    page_view = ''.join([f'&from={q(a.from_)}' if frm else '', f'&hide={q(a.hide)}' if a.hide else '',
                         f'&xray={q(a.xray)}' if a.xray else '', *(f'&mark={q(m)}' for m in a.mark or []),
                         *(f'&path={q(p)}' for p in a.path or []), f'&heights={a.heights}' if a.heights else ''])
    snapshot.require_current_data(str(root))  # (#835; a reference revision's data is fetched from the store)
    if a.ref and Path(a.ref).is_dir():
        snapshot.require_current_data(str(Path(a.ref).resolve()))
    at = None
    if a.at:
        try:
            v = numbers(a.at, 2, 3 if frm else 2)
        except ValueError:
            ap.error('--at takes X,Y' + (' or X,Y,Z' if frm else ''))
        at = {'x': v[0], 'y': v[1], 'yaw': a.yaw, **({'z': v[2]} if len(v) > 2 else {})}
    if a.s is None and not (a.view == 'review' and at):
        ap.error('--s, or a review view with --at or --place')
    s = 0.0 if a.s is None else a.s
    if a.line == 'city' and not (a.view == 'review' and at):
        ap.error('--line city: the city\'s page has no route, only its review view with --at')
    if (a.line != 'city' and a.line <= 0) or not math.isfinite(s) or s < 0 or not math.isfinite(a.timeout) or a.timeout <= 0:
        ap.error('s must be finite and nonnegative; timeout must be finite and positive')
    if cams is None and a.view == 'review' and at:  # (the camera is known before the page: it goes into the name)
        if frm:
            cams = [{'from': frm, 'slug': 'from', 'label': f'from {frm[0]:g}, {frm[1]:g}, {frm[2]:g}'}]
        elif not sections or not a.place:  # (a place's sections alone, unless a camera is asked for)
            cams = [{'yaw': a.yaw, 'pitch': a.pitch, 'dist': a.dist}]
    if sections:
        cams = (cams or []) + sections
    folder = a.out.parent if one else a.out
    folder.mkdir(parents=True, exist_ok=True)
    stem = a.name or (f'line{a.line}' + (f'-{a.place}' if a.place else '') + (f'-s{a.s:g}' if a.s is not None else '') + f'-{a.view}'
                      + (f"-at{at['x']:g}_{at['y']:g}" if at and not a.place else '')
                      + (f"-from{frm[0]:g}_{frm[1]:g}_{frm[2]:g}" if frm else '') + (f'-fov{a.fov:g}' if a.fov else '')
                      + ''.join(f'-{x}' for x in (a.vehicle, a.livery, a.weather if a.weather != 'dry' else None, re.sub(r'[^\w.,]+', '_', a.params), 'drawn' if a.drawn else None) if x)
                      + (f'-{cam_name(cams[0])}' if cams and len(cams) == 1 else ''))
    names = [stem] if not cams or len(cams) == 1 else [f'{stem}-{cam_name(c)}' for c in cams]
    picks = (('#optModel', a.vehicle), ('#optLivery', a.livery or ''))
    where = a.place or (f"at {at['x']:g}, {at['y']:g}" if at else f's {s:g}')
    labels = [c.get('label') or cam_name(c) for c in cams] if cams else ['']
    try:
        reference_rev = (git(root, 'rev-parse', '--verify', a.ref + '^{commit}')
                         if a.ref and not Path(a.ref).is_dir() else None)
        with tempfile.TemporaryDirectory(prefix='.shot-', dir=folder) as tmp, sync_playwright() as pw:
            work = Path(tmp)
            currents = [work / f'{n}-current.png' for n in names]
            # (both pictures drawn the same way, on the GPU where there is one, #411)
            browser, renderer = gpu.launch(pw)
            try:
                nows = capture(browser, root, a.line, s, a.view, currents[0], a.timeout, target=at, dist=a.dist,
                               pitch=a.pitch, picks=picks, plain=a.plain, weather=a.weather,
                               overlay=a.overlay and a.overlay.resolve(), params=a.params, drawn=a.drawn,
                               cams=list(zip(currents, cams or [None])), page_view=page_view, fov=a.fov)
                commit = git(root, 'rev-parse', 'HEAD')
                changes = git(root, 'status', '--porcelain', '--', 'src', 'index.html', 'data/truth.json', 'data/MANIFEST.json')
                report = {'line': a.line, 's': a.s, 'view': a.view, 'renderer': renderer, 'current': nows[0], 'params': a.params,
                          'page_view': page_view, 'place': a.place, 'current_commit': commit, 'working_changes': changes,
                          'current_data': snapshot_of(root)}
                if len(nows) > 1:
                    report['shots'] = [{'name': n, 'current': x} for n, x in zip(names, nows)]
                # (#1020: what each picture shows, under it)
                said = f'{commit[:7]}' + (' with changes' if changes else '')
                for c, x, lab in zip(currents, nows, labels):
                    caption(c, [f'line {a.line} · {where} · {lab or a.view}',
                                f"current {said}{' ?' + a.params if a.params else ''} · data {report['current_data']}"], x.get('scale'))
                main_picture = currents[0]
                if a.ref:
                    refs = [work / f'{n}-reference.png' for n in names]
                    with checkout(root, reference_rev or a.ref, a.cache, None if a.line == 'city' else a.line) as other:
                        theirs = capture(browser, other, a.line, s, a.view, refs[0], a.timeout, target=nows[0]['target_xy'],
                                         dist=a.dist, pitch=a.pitch, picks=picks, plain=a.ref_plain, weather=a.weather,
                                         drawn=a.drawn, page_view=page_view,
                                         cams=[(r, {k: c[k] for k in ('section',)} if c and 'section' in c else {'pose': x['camera']})
                                               for r, x, c in zip(refs, nows, cams or [None])])
                        report['reference'] = theirs[0]
                        report['reference_data'] = snapshot_of(other)
                        for sh, x in zip(report.get('shots', []), theirs):
                            sh['reference'] = x
                        if reference_rev is None:
                            try:
                                report['reference_commit'] = git(other, 'rev-parse', 'HEAD')
                                report['reference_working_changes'] = git(other, 'status', '--porcelain', '--',
                                                                         'src', 'index.html', 'data/truth.json', 'data/MANIFEST.json')
                            except (OSError, ValueError):
                                report['reference_commit'] = None  # an unpacked distribution need not be a git checkout
                    report['reference_spec'] = a.ref
                    if not Path(a.ref).is_dir():
                        report['reference_commit'] = reference_rev
                    theirs_said = f"reference {a.ref} ({(report.get('reference_commit') or '?')[:7]})"
                    for r, x, lab in zip(refs, theirs, labels):
                        caption(r, [f'line {a.line} · {where} · {lab or a.view}', f"{theirs_said} · data {report['reference_data']}"],
                                x.get('scale'))
                    sides = ['Current checkout' + (f' ?{a.params}' if a.params else ''), f'Reference: {a.ref}']
                    for n, c, r, lab in zip(names, currents, refs, labels):
                        main_picture = work / f'{n}-pair.png'
                        combine(c, r, main_picture, [f'{side}  {lab}'.rstrip() for side in sides])
                    if len(names) > 1:
                        main_picture = work / f'{stem}-grid.png'
                        grid([(p, f'{side}  {lab}') for c, r, lab in zip(currents, refs, labels)
                              for p, side in ((c, sides[0]), (r, sides[1]))], main_picture, 2)
                elif len(names) > 1:
                    main_picture = work / f'{stem}-grid.png'
                    grid(list(zip(currents, labels)), main_picture, math.ceil(math.sqrt(len(names))))
                report['picture'] = main_picture.name
                # Temp directories are private on Windows. Copy to an atomic sibling in the report directory so images
                # inherit its access rights and the user can open them.
                for image in [main_picture] if one else sorted(work.glob('*.png')):
                    dst = a.out if one else folder / (image.stem + ('.jpg' if want_jpg else '.png'))
                    if want_jpg:
                        print(f'{dst.name}: {jpg(image, dst) // 1000} KB', flush=True)
                    else:
                        with image.open('rb') as src, replacing(dst, 'wb') as f:
                            shutil.copyfileobj(src, f)
                with replacing(a.out.with_suffix('.json') if one else folder / f'{stem}.json', 'w', encoding='utf-8') as f:
                    json.dump(report, f, ensure_ascii=False, indent=2)
                print(f'Shot: {a.out if one else folder / (main_picture.stem + (".jpg" if want_jpg else ".png"))}')
                return report
            finally:
                browser.close()
    except (OSError, ValueError, RuntimeError, PlaywrightError) as e:
        ap.exit(1, f'shot: {e}\n')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
