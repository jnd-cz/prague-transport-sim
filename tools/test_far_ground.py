# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's far ground on the page (src/farGround.js, src/farMesh.js, #715 stage D step 3): a far file as
tools/city_ground.py far_file writes it, read and made a tile's mesh in the page's modules; and data/tiles/far.bin
where the checkout has it (published with a batch's rebuild).

    python -P -E tools/test_far_ground.py
"""
import faulthandler
import functools
import http.server
import os
import struct
import sys
import threading
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
import tile_file  # noqa: E402

N, STEP, NONE = 3, 20.0, 65535

RUN = """async ({ bytes, real }) => {
  const { readFar, farTile, tileKey } = await import('/src/farGround.js');
  const buf = new Uint8Array(bytes).buffer;
  const far = readFar(buf);
  const styles = { terrain: { grass: [0, 0.1, 0.2, 0.3, 4], '': [0, 0.5, 0.5, 0.5] }, survey: { road: [1, 0.9, 0.8, 0.7] } };
  const m = farTile(far, '3,5', styles), none = farTile(far, '9,9', styles);
  let realOut = null;
  if (real) {
    const r = await fetch('/data/tiles/far.bin');
    if (r.ok) {
      const f = readFar(await r.arrayBuffer());
      let lo = Infinity, hi = -Infinity, keys = 0;
      for (const k of f.at.keys()) if (/^-?[0-9]+,-?[0-9]+$/.test(k)) keys++;
      for (let i = 0; i < f.at.size; i++) for (let p = 0; p < f.n * f.n; p++) {
        const zc = f.z[i * f.n * f.n + p];
        if (zc !== f.none) { const z = f.base[i] + zc * f.unit; lo = Math.min(lo, z); hi = Math.max(hi, z); }
      }
      const one = farTile(f, f.at.keys().next().value, styles);
      realOut = { tiles: f.at.size, keys, lo, hi, n: f.n, step: f.step, verts: one.pos.length / 3, tris: one.idx.length / 3 };
    }
  }
  return { key: tileKey('e-1474_n-2096'), step: far.step, n: far.n, keys: [...far.at.keys()], none,
    pos: [...m.pos], col: [...m.col], cls: [...m.cls], idx: [...m.idx], real: realOut };
}"""


def far_bytes():
    """A far file of two tiles on a 3 x 3 grid: tile e3_n5 a plane rising 0.1 m a point east, its middle row's east
    point off the ground; its styles terrain/grass and survey/road."""
    head = {"layer": "far", "graph": "g", "step": STEP, "n": N, "unit": 0.01, "none": NONE,
            "tiles": ["e3_n5", "e4_n5"], "styles": [["terrain", "grass"], ["survey", "road"]]}
    z = [[0, 10, 20, 0, 10, NONE, 0, 10, 20], [0] * 9]
    st = [[0, 0, 0, 1, 1, 0, 0, 0, 0], [0] * 9]
    payload = struct.pack("<2f", 200.0, 300.0) + struct.pack("<18H", *z[0], *z[1]) + struct.pack("<18H", *st[0], *st[1])
    return tile_file.pack(head, payload)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class FarGround(unittest.TestCase):
    def test_a_far_file_read_and_a_tile_made_a_mesh(self):
        from playwright.sync_api import sync_playwright
        import gpu  # (Chromium on the GPU where it has one, #463)
        import serve
        faulthandler.dump_traceback_later(300, exit=True)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
                g = page.evaluate(RUN, {"bytes": list(far_bytes()), "real": True})
                browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()
        self.assertEqual(errors, [])
        self.assertEqual((g["key"], g["step"], g["n"], g["keys"], g["none"]), ("-1474,-2096", STEP, N, ["3,5", "4,5"], None))
        # (8 points on the ground, x, height, -y from the tile's corner; the skirt's points 5 m under the border's)
        pos = [g["pos"][i:i + 3] for i in range(0, len(g["pos"]), 3)]
        self.assertEqual([tuple(round(v, 3) for v in q) for q in pos[:8]],
                         [(0, 200.0, 0), (20, 200.1, 0), (40, 200.2, 0), (0, 200.0, -20), (20, 200.1, -20),
                          (0, 200.0, -40), (20, 200.1, -40), (40, 200.2, -40)])
        self.assertTrue(all(abs(q[1] - (200 + q[0] / 200) + 5) < 1e-4 for q in pos[8:]))
        # (the cells drawn: the two west ones; the two east ones lose the middle row's east point)
        self.assertEqual(len(g["idx"]) // 3, 4 + 2 * (2 + 2 + 2 + 2) - 2 * 2)
        self.assertEqual([round(v, 3) for v in g["col"][:6]], [0.1, 0.2, 0.3, 0.1, 0.2, 0.3])   # (grass's colour)
        self.assertEqual([round(v, 3) for v in g["col"][9:12]], [0.9, 0.8, 0.7])                 # (the road's, row 2)
        self.assertEqual((g["cls"][0], g["cls"][3]), (4, 0))                                      # (grass's land class)
        r = g["real"]
        if r is not None:   # (the published file: every tile named on the grid, heights in Prague's range)
            self.assertEqual((r["keys"], r["n"], r["step"]), (r["tiles"], 26, 20))
            self.assertTrue(170 < r["lo"] < r["hi"] < 420, r)
            self.assertGreater(r["tris"], 2 * 25 * 25)


if __name__ == "__main__":
    unittest.main()
