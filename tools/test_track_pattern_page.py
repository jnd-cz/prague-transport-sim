# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's reader of the tiles' track pattern (src/trackPattern.js, src/groundWorker.js, src/trackSurface.js, #1407) against the tool's
(tools/track_pattern.py), in a page with no city: python -P -E tools/test_track_pattern_page.py. A page test: an exclusive turn (tools/heavy.py --expect 1m)."""
from pathlib import Path
import base64
import os
import sys
import unittest

import numpy as np
from playwright.sync_api import sync_playwright
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import site  # noqa: E402
import gpu  # noqa: E402
import ground_mesh as gm  # noqa: E402
import tile_file  # noqa: E402
import test_track_pattern as made  # noqa: E402
import track_pattern as tp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAYERS = {"setts": 0, "setts_grey": 1, "panels": 2}
BED, STREET, GROUND = 0, 1, 2      # (the groups' numbers here)
STYLES = {c: {"": [GROUND, 0, 0, 0], "road": [STREET, .1, .1, .1], "sidewalk": [GROUND, .2, .2, .2], "setts": [BED, .3, .3, .3],
              "panels": [BED, .4, .4, .4], "bed:setts": [BED, .3, .3, .3]} for c in gm.CLASS_IDS}
WORKER = """async ([tile, look, styles, names]) => {
  const w = new Worker('/src/groundWorker.js', { type: 'module' });
  w.postMessage({ init: { styles, names, cell: 10, unit: 0.001, tile: 500 } });
  if (look) w.postMessage({ pattern: look });
  const bytes = Uint8Array.from(atob(tile.bytes), (c) => c.charCodeAt(0));
  const got = await new Promise((ok, no) => { w.onmessage = (e) => ok(e.data); w.onerror = (e) => no(new Error(e.message));
    w.postMessage({ id: 1, bytes: bytes.buffer, layout: tile.layout, box: tile.box, ring: [], meshes: true, lookup: false }, [bytes.buffer]); });
  w.terminate();
  return { patterned: got.patterned, meshes: got.meshes.map((m) => Object.fromEntries(Object.entries(m).map(([k, v]) => [k, ArrayBuffer.isView(v) ? [...v] : v]))) };
}"""


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = site(ROOT)
        url = cls.host.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        importmap = (ROOT / "index.html").read_text(encoding="utf-8").split('<script type="importmap">')[1].split("</script>")[0]
        cls.page.route("**/pattern-test*", lambda route: route.fulfill(body=f'<script type="importmap">{importmap}</script>'))
        cls.page.goto(url + "/pattern-test?bed=1")
        cls.pat, (cls.V, cls.F, cls.cls_, cls.draw, cls.kind), cls.blob, cls.lay = made.Section().tile()
        cls.whole, cls.layout = tp.add(cls.blob, cls.lay, cls.V, cls.F, cls.cls_, cls.kind, cls.pat.frame)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.host.__exit__(None, None, None)

    def worker(self, blob, layout, look=True):
        names = {c: ["", *(layout["draw"].get(c) or [])] if isinstance(layout.get("draw"), dict) else [""] for c in gm.CLASS_IDS}
        about = {"layers": LAYERS, "colours": [None, [.7, .7, .7], None], "setts": [.3, .3, .3], "street": STREET, "bed": BED}
        x0, y0 = layout["x0"], layout["y1"] - 500
        return self.page.evaluate(WORKER, [{"bytes": base64.b64encode(blob).decode(), "layout": layout, "box": [x0, y0]}, about if look else None, STYLES, names])

    def test_the_two_readers_say_the_same(self):
        self.same(self.whole, self.layout)

    def test_they_do_on_the_built_tiles(self):
        # (the three with the longest sections of data/tiles; TRACK_TILES: another folder of them, tools/bench/track_tiles.py --overlay)
        folder = Path(os.environ.get("TRACK_TILES") or ROOT / "data" / "tiles")
        heads = ((tile_file.unpack(n.read_bytes())[0]["layout"], n) for n in sorted(folder.glob("*.ground.bin")))
        have = [(h["track"]["bytes"], n) for h, n in heads if h.get("track")]
        if not have:
            self.skipTest(f"no tile with the track pattern in {folder}")
        for _, n in sorted(have)[-3:]:
            head, blob = tile_file.unpack(n.read_bytes())
            self.same(bytes(blob), head["layout"])

    def same(self, whole, layout):
        per, kinds, places = tp.read(whole, layout)
        Vd, by = gm.decode_one(whole, layout)
        X, Y = (np.round((Vd[:, k] - layout[c]) * gm.Q).astype(int).tolist() for k, c in ((0, "x0"), (1, "y1")))
        got = self.page.evaluate("""async ([bytes, layout, classes, X, Y]) => {
          const { readPattern } = await import('/src/trackPattern.js'), p = readPattern(Uint8Array.from(atob(bytes), (c) => c.charCodeAt(0)), layout, classes, X, Y), places = [];
          p.at.forEach((m, r) => { for (const [v, i] of m) places.push([v, r, p.d[i], p.s[i]]); });
          return { kind: Object.fromEntries(Object.entries(p.kind).map(([c, k]) => [c, [...k]])), kinds: p.kinds, places };
        }""", [base64.b64encode(whole).decode(), layout, {c: {"tris": np.asarray(t).ravel().tolist()} for c, t in by.items()}, X, Y])
        self.assertEqual(got["kind"], per)
        self.assertEqual([k and (k["mode"], k["run"], *k["rails"]) for k in got["kinds"]], kinds)
        self.assertEqual({(v, r): (d, s) for v, r, d, s in got["places"]}, places)     # (to the last mm: the same sums)
        self.assertGreater(len(places), 100)

    def test_a_beds_vertices_lie_where_the_frame_says(self):
        got = self.worker(self.whole, self.layout)
        self.assertTrue(got["patterned"])
        beds = [m for m in got["meshes"] if "track" in m]
        self.assertEqual([m["group"] for m in beds], [BED])           # (one mesh, the area's street in it)
        m = beds[0]
        pos, track, rails = np.array(m["pos"]).reshape(-1, 3), np.array(m["track"]).reshape(-1, 2), np.array(m["rails"]).reshape(-1, 4)
        x, y = self.layout["x0"] + pos[:, 0], self.layout["y1"] - 500 - pos[:, 2]
        layer, tri = np.array(m["layer"]), np.array(m["idx"]).reshape(-1, 3)
        self.assertTrue((layer[tri] == layer[tri][:, :1]).all())       # (a layer is no number to blend)
        c = np.column_stack([x[tri].mean(1), y[tri].mean(1)])
        inside = shapely.contains_xy(self.pat.areas[0], *c.T)
        run = np.where(inside, self.pat.frame.field(*c.T), self.pat.frame.near(*c.T)[1] >> 1)      # (in an area its field, else the bed's own track)
        d, s = (v.reshape(-1, 3) for v in self.pat.frame.place(x[tri].ravel(), y[tri].ravel(), np.repeat(run, 3)))
        P = np.stack([x[tri], y[tri]], 2)
        a = np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1]))
        good = (np.abs(track[tri][:, :, 0] - d) < 0.002).all(1) & (np.abs((track[tri][:, :, 1] - s + 6) % 12 - 6) < 0.002).all(1)
        self.assertGreater(a[good].sum() / a.sum(), 0.995)             # (all but the slivers that went with their neighbours)
        inside = shapely.contains_xy(self.pat.areas[0].buffer(-0.05), *c.T)
        self.assertTrue((rails[tri[inside]] != 0).any(2).all())        # (an area's: a rail, or NO_RAIL)
        self.assertEqual(set(layer[tri[inside]].ravel()) - {LAYERS["panels"]}, {LAYERS["setts_grey"]})

    def test_the_grounds_area_is_all_there(self):
        def area(meshes):
            n = 0.0
            for m in meshes:
                P = np.array(m["pos"]).reshape(-1, 3)[np.array(m["idx"], int).reshape(-1, 3)][:, :, [0, 2]] if m["idx"] else np.zeros((0, 3, 2))
                n += np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1])).sum() / 2
            return n
        a, b = self.worker(self.whole, self.layout), self.worker(self.whole, self.layout, look=False)
        self.assertAlmostEqual(area(a["meshes"]), area(b["meshes"]), places=1)
        self.assertAlmostEqual(area(b["meshes"]), 80 * 18, delta=0.5)

    def test_the_game_as_it_is_reads_no_pattern(self):
        for blob, lay, look in ((self.whole, self.layout, False), (self.blob, self.lay, True)):   # (not asked for; not in the file)
            got = self.worker(blob, lay, look)
            self.assertFalse(got["patterned"])
            self.assertFalse([m for m in got["meshes"] if "track" in m or "from" in m or "tri" in m])
        # (and the same meshes with the section in the file as without)
        self.assertEqual(self.worker(self.whole, self.layout, False)["meshes"], self.worker(self.blob, self.lay, False)["meshes"])

    def test_another_format_is_refused(self):
        got = self.page.evaluate("""async (layout) => { const { readPattern } = await import('/src/trackPattern.js');
          try { readPattern(new Uint8Array(4), layout, {}, [], []); return null; } catch (e) { return e.message; } }""", {"classes": {}, "track": {"format": 99, "bytes": 0}})
        self.assertIn("format 99", got)

    def dressed(self, track):
        """What src/trackSurface.js asks for and makes with an index that says every tile has the pattern, or not."""
        asked = []
        on = lambda r: asked.append(r.url.split("/")[-1])  # noqa: E731
        self.page.on("request", on)
        got = self.page.evaluate("""async (track) => {
          const { dressTracks } = await import('/src/trackSurface.js'), told = [], tiles = { layout: { track }, pool: { lay: (p) => told.push(p) } };
          await dressTracks(tiles, [{ e: 0, p: [[0, 0], [50, 0]], styles: [] }], { build: 'x', edges: { a: [0], b: [1] } }, null, null);
          const s = tiles.trackSurface, m = { pos: new Float32Array(9), nor: new Float32Array(9), col: new Float32Array(9), idx: new Uint32Array([0, 1, 2]) };
          return { frame: !!s.frame, told: told.length, layers: Object.keys(told[0]?.layers ?? {}), bare: s.frame ? null : [...s.dress(m, [0, 0]).layer] };
        }""", track)
        self.page.remove_listener("request", on)
        return got, asked

    def test_neither_frame_nor_junctions_where_all_tiles_have_it(self):
        got, asked = self.dressed(1)
        self.assertEqual((got["frame"], got["told"]), (False, 1))
        self.assertIn("setts_grey", got["layers"])
        self.assertNotIn("junctions.json", asked)
        self.assertEqual(got["bare"], [255] * 3)                       # (a tile without it all the same: its colours alone, no error)

    def test_both_while_some_tiles_lack_it(self):
        got, asked = self.dressed(None)
        self.assertEqual((got["frame"], got["told"]), (True, 1))       # (the workers lay out those that have it)
        self.assertIn("junctions.json", asked)


if __name__ == "__main__":
    unittest.main()
