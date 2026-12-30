# SPDX-License-Identifier: AGPL-3.0-or-later
"""The windows of the city's buildings run unbroken along each wall (src/wallRuns.js, src/tileObjects.js buildingArrays,
#732): python -P -E tools/test_wall_windows.py, in a turn of the heavy queue.

Made-up walls, laid on the tiles' 5 cm grid 250 m from their tile's middle: one cut into 1 m pieces, one with a gate cut
through it, one with half its faces wound the other way, a front that bends, a leaning face, a corner. Then every
building of the built tiles (skipped without data/tiles.json): where two faces of a wall share an edge, or a corner of
one stands on the other, the texture must lie in one place.

    python -P -E tools/test_wall_windows.py --count [--root DIR] [--tiles DIR] [--worst N]

prints that count for the city and the time the page takes to make the largest tiles' buildings. --root: another
checkout, its page and its data (a change before and after); --tiles: a folder of tiles' objects files in the place of
data/tiles.
"""
import argparse
import faulthandler
import functools
import http.server
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = 0.05          # m: the tiles' grid (tools/tile_objects.py)
APART = 0.5       # m: windows further apart than this are torn (a window is 1.2 to 1.6 m wide)
# (the most that may be out in the city, of all and of the faces over 1 m long: see `test_the_city`)
MOST, MOST_LONG = 0.002, 0.001

# Where the faces of each wall of a building meet, and how many of those places are torn. `edges`: two faces share an
# edge, their normals within 15 degrees either way, one's corners within 12 cm of the other's plane; `bends`: the same
# but further off (a front that bends); `stands`: a corner of one lies on the other's edge or face and is none of its
# corners (a cut wall). `long`: of them all, those of two faces over 1 m long in plan.
METER = r"""(pos, uv, w, far) => {
  const n = pos.length / 9, F = [], R = { edges: 0, edgesTorn: 0, bends: 0, bendsTorn: 0, stands: 0, standsTorn: 0, long: 0, longTorn: 0 };
  const COS = Math.cos(15 * Math.PI / 180), PLANE = 0.12, ON = 0.06, SLACK = 0.011;
  for (let f = 0; f < n; f++) {
    const p = pos.subarray(9 * f, 9 * f + 9), ux = p[3] - p[0], uy = p[4] - p[1], uz = p[5] - p[2], vx = p[6] - p[0], vy = p[7] - p[1], vz = p[8] - p[2];
    const nx = uy * vz - uz * vy, nz = ux * vy - uy * vx, l = Math.hypot(nx, nz) || 1, cx = nx / l, cz = nz / l, s = [0, 3, 6].map((i) => p[i] * cz - p[i + 2] * cx), y = [p[1], p[4], p[7]];
    F.push({ p, cx, cz, s, y, a: (s[1] - s[0]) * (y[2] - y[0]) - (s[2] - s[0]) * (y[1] - y[0]), u: [0, 1, 2].map((i) => uv[6 * f + 2 * i]),
      s0: Math.min(...s), s1: Math.max(...s), y0: Math.min(...y), y1: Math.max(...y) });
  }
  const off = (A, x, z) => Math.abs((x - A.p[0]) * A.cx + (z - A.p[2]) * A.cz), flat = (A, B) => [0, 3, 6].every((i) => off(A, B.p[i], B.p[i + 2]) <= PLANE);
  const apart = (a, b) => { const d = Math.abs(a - b) % 1; return Math.min(d, 1 - d) * w; };
  for (let f = 0; f < n; f++) for (let g = 0; g < n; g++) {
    const A = F[f], B = F[g];
    if (f === g || A.y0 > B.y1 + SLACK || A.y1 < B.y0 - SLACK || Math.abs(A.cx * B.cx + A.cz * B.cz) < COS || Math.abs(B.a) < 1e-4) continue;
    const long = A.s1 - A.s0 > 1 && B.s1 - B.s0 > 1;
    let own = 0, torn = false;
    for (let i = 0; i < 3; i++) {
      const x = A.p[3 * i], y = A.p[3 * i + 1], z = A.p[3 * i + 2], j = [0, 1, 2].find((k) => Math.abs(B.p[3 * k] - x) + Math.abs(B.p[3 * k + 1] - y) + Math.abs(B.p[3 * k + 2] - z) < 0.01);
      if (j !== undefined) { own++; torn ||= apart(A.u[i], B.u[j]) > far; continue; }
      const s = x * B.cz - z * B.cx;
      if (s < B.s0 - SLACK || s > B.s1 + SLACK || y < B.y0 - SLACK || y > B.y1 + SLACK || off(B, x, z) > ON) continue;
      const a = ((B.s[1] - s) * (B.y[2] - y) - (B.s[2] - s) * (B.y[1] - y)) / B.a, b = ((B.s[2] - s) * (B.y[0] - y) - (B.s[0] - s) * (B.y[2] - y)) / B.a, e = SLACK / Math.max(B.s1 - B.s0, 0.05);
      if (a < -e || b < -e || 1 - a - b < -e) continue;
      const t = apart(a * B.u[0] + b * B.u[1] + (1 - a - b) * B.u[2], A.u[i]) > far;
      R.stands++; R.standsTorn += t;
      if (long) { R.long++; R.longTorn += t; }
    }
    if (own < 2 || f > g) continue;
    const k = flat(A, B) || flat(B, A) ? 'edges' : 'bends';
    R[k]++; R[`${k}Torn`] += torn;
    if (long) { R.long++; R.longTorn += torn; }
  }
  return R;
}"""

# one building's walls as the page lays them: [[x, y, z, u in m], ...] a corner, in the build's axes
MADE = """async ([xyz, w]) => {
  const { buildingArrays } = await import('/src/tileObjects.js');
  const { pos, uv } = buildingArrays({ q: %s, o: [0, 0, 0], b: [xyz.length / 3], c: [0] }, Int16Array.from(xyz), ['old'], { old: { w, h: 3 } }).walls.old;
  return Array.from({ length: uv.length / 2 }, (_, i) => [pos[3 * i], -pos[3 * i + 2], pos[3 * i + 1], uv[2 * i] * w]);
}""" % Q

CITY = """async ([names, base, far]) => {
  const { buildingArrays, readObjects } = await import('/src/tileObjects.js'), { lod2Materials } = await import('/src/buildings.js');
  const meter = METER, classes = (await (await fetch('/data/tiles.json')).json()).layers.buildings.classes;
  const sizes = Object.fromEntries(Object.entries(lod2Materials().classes).map(([k, c]) => [k, { w: c.w, h: c.h }]));
  const sum = { buildings: 0, tornBuildings: 0 }, worst = [], held = [];
  for (const name of names) {
    const l = readObjects(await (await fetch(`${base}/${name}.objects.bin`)).arrayBuffer()).layer('buildings');
    if (!l) continue;
    const h = l.header, xyz = new Int16Array(l.buf, l.at, (l.end - l.at) >> 1);
    held.push([name, h, xyz]);
    let v = 0;
    for (let i = 0; i < h.b.length; i++) {
      const n = h.b[i], cls = classes[h.c[i]], own = xyz.subarray(3 * v, 3 * (v + n));
      v += n;
      if (h.k?.[i] === 1 || !sizes[cls]) continue;
      const W = buildingArrays({ ...h, b: [n], c: [h.c[i]], k: undefined, lift: h.lift && [h.lift[i]] }, own, classes, sizes).walls[cls], r = meter(W.pos, W.uv, sizes[cls].w, far);
      sum.buildings++;
      if (r.edgesTorn + r.standsTorn) sum.tornBuildings++;
      for (const k in r) sum[k] = (sum[k] || 0) + r[k];
      if (r.longTorn) worst.push([r.longTorn, name, i, cls, Math.round(h.o[0] + W.pos[0]), Math.round(h.o[1] - W.pos[2])]);
    }
  }
  // (each tile whole, the fastest of some runs: the machine's other work left out)
  const ms = ([, h, xyz], runs) => { let best = Infinity; for (let i = 0; i < runs; i++) { const t = performance.now(); buildingArrays(h, xyz, classes, sizes, true); best = Math.min(best, performance.now() - t); } return best; };
  for (const t of held) ms(t, 1);
  const times = held.map((t) => [ms(t, 10), t[0], t[2].length / 9]).sort((a, b) => b[0] - a[0]);
  return { sum, worst: worst.sort((a, b) => b[0] - a[0]), times: times.slice(0, 5), all: times.reduce((s, t) => s + t[0], 0), tiles: held.length };
}""".replace("METER", METER)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Page:
    """An empty page of a checkout with the game's import map: its modules load, no game does."""

    def __init__(self, root=ROOT):
        self.server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.pw = sync_playwright().start()
        self.browser = gpu.launch(self.pw)[0]
        self.root = root
        self.page = self.tab()

    def tab(self):
        """A new page of the same browser: its modules as they are before any building."""
        page = self.browser.new_page()
        page.goto(f"http://127.0.0.1:{self.server.server_port}/README.md")
        html = Path(self.root, "index.html").read_text(encoding="utf-8")
        page.set_content(re.search(r'<script type="importmap">.*?</script>', html, re.S)[0])
        return page

    def made(self, faces, w, page=None):
        return (page or self.page).evaluate(MADE, [[round(v / Q) for face in faces for p in face for v in p], w])

    def city(self, base="data/tiles"):
        names = sorted(f.name[:-len(".objects.bin")] for f in Path(self.root, base).glob("*.objects.bin"))
        return self.page.evaluate(CITY, [names, f"/{base}", APART])

    def close(self):
        self.browser.close()
        self.pw.stop()
        self.server.shutdown()


FAR = (171.3, -182.6)    # (a building's first corner, 250 m from its tile's middle)


def panel(s0, s1, z0, z1):
    """A rectangle of a wall in (along it, up), as two faces."""
    return [[(s0, z0), (s1, z0), (s1, z1)], [(s0, z0), (s1, z1), (s0, z1)]]


def stand(faces, degrees, at=FAR):
    """Faces in (along, up) as a wall from `at` that runs `degrees` from east."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[(at[0] + a * c, at[1] + a * s, z) for a, z in f] for f in faces]


class Walls(unittest.TestCase):
    W = 3.5

    @classmethod
    def setUpClass(cls):
        cls.page = Page()

    @classmethod
    def tearDownClass(cls):
        cls.page.close()

    def laid(self, faces, along, name, sense=None):
        """Every corner's place in the texture is its place along the wall (`along(x, y)` m), but for where it starts."""
        got = self.page.made(faces, self.W)
        self.assertEqual(len(got), 3 * len(faces), name)
        off = [(u - k * along(x, y)) for k in (1, -1) for x, y, _, u in got]
        n = len(got)
        spread = [max(o) - min(o) for o in (off[:n], off[n:])]
        self.assertLess(min(spread), 0.12, f"{name}: the texture lies up to {min(spread):.2f} m off")
        if sense is not None:
            self.assertEqual(spread[0] < spread[1], sense, f"{name}: its texture is laid from the wrong side")

    def test_a_building_without_walls_met_first(self):
        # (a page of its own: the tables are made by the first building that has a wall)
        tab = self.page.tab()
        try:
            self.assertEqual(self.page.made([[(0, 0, 200), (8, 0, 200), (8, 9, 200)]], self.W, tab), [])   # (a roof alone)
            self.assertEqual(len(self.page.made(stand(panel(0, 8, 200, 212), 0), self.W, tab)), 6)
        finally:
            tab.close()

    def test_a_wall_in_small_pieces(self):
        for degrees in (0, 17, 45, 73, 161):
            c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            along = lambda x, y: (x - FAR[0]) * c + (y - FAR[1]) * s  # noqa: E731, B023
            pieces = [f for k in range(40) for z in range(3) for f in panel(k, k + 1, 200 + 4 * z, 204 + 4 * z)]
            random.Random(7).shuffle(pieces)
            whole = stand(panel(0, 40, 200, 212), degrees)
            self.laid(whole, along, f"whole at {degrees}")
            self.laid(whole + stand(pieces, degrees), along, f"in pieces beside the whole at {degrees}")
            self.laid(stand(pieces, degrees), along, f"in pieces at {degrees}")
            # (wound either way: a model's faces are not all wound alike)
            self.laid(stand([f if k % 2 else f[::-1] for k, f in enumerate(pieces)], degrees), along, f"wound both ways at {degrees}")

    def test_a_gate_through_a_wall(self):
        # (what stands over it keeps the wall's own corners: those beside the gate lie on its edge)
        parts = panel(0, 11.3, 200, 205) + panel(15.8, 31, 200, 205) + panel(0, 31, 205, 216) + panel(4.4, 4.6, 216, 217)
        c, s = math.cos(math.radians(28)), math.sin(math.radians(28))
        self.laid(stand(parts, 28), lambda x, y: (x - FAR[0]) * c + (y - FAR[1]) * s, "a gate")

    def test_the_sides_of_a_block_are_laid_from_outside(self):
        # (counter-clockwise from above, faces wound to look out: seen from outside a wall runs left to right as it is walked)
        ring = [(0, 0), (20, 0), (20, 12), (0, 12)]
        for k, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
            deg = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            side = stand(panel(0, math.dist(a, b), 200, 210), deg, (FAR[0] + a[0], FAR[1] + a[1]))
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            along = lambda x, y: x * c + y * s  # noqa: E731, B023
            self.laid(side, along, f"side {k}", sense=True)
            # (one face of it wound the other way does not turn it)
            self.laid(side + [f[::-1] for f in stand(panel(3, 4, 210, 211), deg, (FAR[0] + a[0], FAR[1] + a[1]))], along, f"side {k} with a face turned", sense=True)

    def test_a_front_that_bends(self):
        # (nine sides 4 m long, 10 degrees each: the windows go on round every corner)
        faces, at, walked = [], FAR, {}
        for k in range(9):
            walked[tuple(round(v / Q) for v in at)] = 4 * k
            faces += stand(panel(0, 4, 200, 209), 10 * k, at)
            at = faces[-1][1][:2]
        walked[tuple(round(v / Q) for v in at)] = 36
        self.laid(faces, lambda x, y: walked[(round(x / Q), round(y / Q))], "a front that bends")

    def test_a_face_that_leans(self):
        # (6 m wide, 20 m up, 3 m back: its windows run level, not towards its far corner)
        x, y = FAR
        for up in ([(x, y, 200), (x + 6, y, 200), (x + 6, y + 3, 220)], [(x + 6, y + 3, 220), (x, y + 3, 220), (x, y, 200)]):
            self.laid([up], lambda x, _: x, "a leaning face")

    def test_the_city(self):
        if not os.path.exists(os.path.join(ROOT, "data", "tiles.json")):
            self.skipTest("no data/tiles.json: python -I tools/snapshot.py data-fetch")
        r = self.page.city()
        report(r)
        s = r["sum"]
        self.assertGreater(s["buildings"], 1000)
        # (what is left is round: a tower or a spire whose girth is no whole number of windows has one edge out, and
        # so has the 5 cm grain of a statue. Before #732 it was 18 % of either)
        self.assertLess(s["edgesTorn"] + s["standsTorn"], MOST * (s["edges"] + s["stands"]))
        self.assertLess(s["longTorn"], MOST_LONG * s["long"])


def report(r, worst=0):
    s = r["sum"]
    share = lambda a, b: f"{s[a]:,} of {s[b]:,} ({100 * s[a] / max(s[b], 1):.3f} %)"  # noqa: E731
    print(f"{r['tiles']} tiles, {s['buildings']:,} buildings, torn in {s['tornBuildings']:,}; over {APART} m apart: "
          f"{share('edgesTorn', 'edges')} edges within a wall, {share('standsTorn', 'stands')} corners on another face, "
          f"{share('bendsTorn', 'bends')} edges of a bend; {share('longTorn', 'long')} where both faces are over 1 m long", flush=True)
    print(f"  the buildings' arrays: {r['all']:.0f} ms for all tiles; the slowest " + ", ".join(f"{n} {ms:.1f} ms ({int(k):,} triangles)" for ms, n, k in r["times"]), flush=True)
    for w in r["worst"][:worst]:
        print("  " + json.dumps(w))


if __name__ == "__main__":
    faulthandler.dump_traceback_later(280, exit=True)   # the whole test: page.evaluate has no time limit
    if "--count" in sys.argv:
        ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
        ap.add_argument("--count", action="store_true")
        ap.add_argument("--root", default=ROOT)
        ap.add_argument("--tiles", default="data/tiles", help="under --root")
        ap.add_argument("--worst", type=int, default=0)
        args = ap.parse_args()
        page = Page(os.path.abspath(args.root))
        try:
            report(page.city(args.tiles.strip("/")), args.worst)
        finally:
            page.close()
    else:
        unittest.main()
