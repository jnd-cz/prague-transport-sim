# SPDX-License-Identifier: AGPL-3.0-or-later
"""The wires that hold the air nodes, as the tiles' page draws them (src/tileOverhead.js, #1234): each once, from the
height its node is tied at to the height of the pole or node it is tied to, on a made-up bridge that climbs and on every
tile of data/ that has a node. Run with python -P -E tools/test_air_wires.py. The city's part is skipped without
data/tiles.json; where a wire's far end stands in another tile the wire goes on at the slope of the node's
other one, and how near that comes to the pole there is held too.
"""
import faulthandler
import json
import math
import os
from pathlib import Path
import re
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
from headless import ROOT, serve, stop_server  # noqa: E402
import tile_file  # noqa: E402

KINDS = ("catenary_pole", "wall_rosette", "catenary_node")
NEAR = 0.1    # m in plan: a tie and the support it names
OFF = 0.002   # m

# the pieces of wire a set of supports is drawn as, over one track that climbs 1 m in 40 along x: [[x, y, z, x, y, z], ...]
MADE = """async ([supports, on]) => {
  const { buildOverhead, pieces } = await import('/src/tileOverhead.js'), kit = on ? await import('/src/supportModels.js') : null;
  const v = []; for (let i = 0; i <= 30; i++) v.push(i * 2, 0, i * 0.05, 0, 0);
  const o = buildOverhead(pieces({ o: [0, 0, 200], pieces: [[7, 31, 0, 0]] }, Float32Array.from(v)), supports, kit);
  return WIRES(o);
}"""
# the same of some tiles, by their names
TILES = """async ([names, fields, roofs, on]) => {
  const { readObjects } = await import('/src/tileObjects.js'), { Features } = await import('/src/features.js');
  const { buildOverhead, pieces } = await import('/src/tileOverhead.js'), kit = on ? await import('/src/supportModels.js') : null, out = {};
  for (const name of names) {
    const f = readObjects(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer()), rails = f.layer('tracks'), feats = new Features(f.layer('features').header);
    if (!rails) continue;
    const P = pieces(rails.header, new Float32Array(rails.buf, rails.at, (rails.end - rails.at) >> 2), fields, roofs);
    out[name] = WIRES(buildOverhead(P, ['catenary_pole', 'wall_rosette', 'catenary_node'].flatMap((k) => feats.of(k)), kit, null, null, feats.of('catenary_rope')));
  }
  return out;
}"""
WIRES = """((o) => o.meshes.filter((m) => m.isLineSegments).flatMap((m) => {
  const p = m.geometry.attributes.position.array, s = [];
  for (let i = 0; i < p.length; i += 6) s.push([p[i], -p[i + 2], p[i + 1], p[i + 3], -p[i + 5], p[i + 4]]);
  return s; }))"""


def rail(x):
    return 200 + x / 40


def pole(x, y, **more):
    return {"kind": "catenary_pole", "x": x, "y": y, "gz": rail(x), "edge": 7, "span": x, "side": 1 if y > 0 else -1, "lat": abs(y), "hz": rail(x) + 6.74, **more}


def node(x, y, *ties):
    return {**pole(x, y), "kind": "catenary_node", "ties": [list(t) for t in ties]}


def height(o):
    """The height a support's rope is tied at, by its record: the highest of its spans' and its web's; None without one."""
    z = [v for v in (o.get("hz"), o.get("rope"), *(a[4] for a in o.get("also") or [] if len(a) > 4)) if v is not None]
    return max(z, default=None)


def between(wires, a, b):
    """The heights [at a, at b] of each wire drawn between two places, whichever way it runs."""
    near = lambda x, y, p: abs(x - p[0]) < 0.02 and abs(y - p[1]) < 0.02  # noqa: E731
    return ([[w[2], w[5]] for w in wires if near(w[0], w[1], a) and near(w[3], w[4], b)]
            + [[w[5], w[2]] for w in wires if near(w[0], w[1], b) and near(w[3], w[4], a)])


def supports(tile):
    """A tile's supports, one dict each, straight from its file."""
    out = []
    for g in tile_file.read(tile, "features", ROOT)[0]["groups"]:
        if g["kind"] not in KINDS:
            continue
        n = len(g["id"])
        column = {k: g[k] for k in ("hz", "rope", "also", "ties") if isinstance(g.get(k), list) and len(g[k]) == n}
        out += [{"kind": g["kind"], "id": g["id"][i], "x": g["xy"][2 * i], "y": g["xy"][2 * i + 1], **{k: c[i] for k, c in column.items()}} for i in range(n)]
    return out


class AirWires(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.goto(f"{url}/README.md")
        html = Path(ROOT, "index.html").read_text(encoding="utf-8")
        cls.page.set_content(re.search(r'<script type="importmap">.*?</script>', html, re.S)[0])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)

    def drawn(self, js, *args):
        return self.page.evaluate(js.replace("WIRES", WIRES), list(args))

    def held(self, wires, a, za, b, zb):
        """One wire between two places, at these heights."""
        got = between(wires, a, b)
        self.assertEqual(len(got), 1, f"{a} to {b}: {got}")
        self.assertAlmostEqual(got[0][0], za, delta=OFF, msg=f"{a} to {b}")
        self.assertAlmostEqual(got[0][1], zb, delta=OFF, msg=f"{a} to {b}")

    def test_a_bridge_that_climbs(self):
        # (two nodes between two poles on either side, Štefánikův most's bays: the wire between the nodes is recorded by both)
        row = lambda y: [pole(6, y), pole(54, y), node(22, y, (6, y), (38, y)), node(38, y, (22, y), (54, y))]  # noqa: E731
        for on in (False, True):
            wires = self.drawn(MADE, [*row(5), *row(-5)], on)
            for y in (5, -5):
                for a, b in ((6, 22), (22, 38), (38, 54)):
                    with self.subTest(models=on, y=y, a=a, b=b):
                        self.held(wires, (a, y), rail(a) + 6.74, (b, y), rail(b) + 6.74)

    def test_what_a_wire_is_tied_to(self):
        # (a pole that carries a second span higher up; one tied by a web's rope alone; a tie rounded on its own; one whose
        # support stands in another tile: on at the slope of the node's other wire; both in others: level)
        for on in (False, True):
            wires = self.drawn(MADE, [pole(10, 5, also=[[9, 3, 1, 4, 207.9]]), {"kind": "catenary_pole", "x": 40, "y": 5, "gz": 201, "rope": 207.2},
                                      node(24, 5, (10.007, 4.995), (40, 5)), pole(24, -5), pole(50, -5), node(50, 5, (40, 5), (70, 5)),
                                      pole(58, -5), node(58, 5, (75, 5), (80, 5))], on)
            with self.subTest(models=on):
                z24, z50 = rail(24) + 6.74, rail(50) + 6.74
                self.held(wires, (24, 5), z24, (10, 5), 207.9)
                self.held(wires, (24, 5), z24, (40, 5), 207.2)
                self.held(wires, (50, 5), z50, (40, 5), 207.2)
                self.held(wires, (50, 5), z50, (70, 5), z50 + 2 * (z50 - 207.2))
                self.held(wires, (58, 5), rail(58) + 6.74, (75, 5), rail(58) + 6.74)
                self.held(wires, (58, 5), rail(58) + 6.74, (80, 5), rail(58) + 6.74)

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "data", "tiles.json")), "no data/tiles.json")
    def test_every_node_of_the_city(self):
        index = json.loads(Path(ROOT, "data", "tiles.json").read_text(encoding="utf-8"))
        held = {t["name"]: supports(t["name"]) for t in index["tiles"] if "features" in t}
        every = [o for s in held.values() for o in s]
        held = {name: s for name, s in held.items() if any(o.get("ties") and o["kind"] == "catenary_node" for o in s)}
        tracks = index["layers"]["tracks"]
        for on in (False, True):
            drawn = self.drawn(TILES, list(held), tracks["fields"], bool(tracks.get("roofs")), on)
            count, bad, miss = {"wires": 0, "on at the other's slope": 0, "level": 0, "nodes whose track lies in the next tile": 0}, [], []
            for name, wires in drawn.items():
                seen = set()
                for o in held[name]:
                    if o["kind"] != "catenary_node" or height(o) is None:
                        continue
                    ends = [(t, next((q for q in held[name] if q is not o and math.dist((q["x"], q["y"]), t) < NEAR), None)) for t in o["ties"]]
                    ends = [((q["x"], q["y"]) if q and height(q) is not None else tuple(t), q) for t, q in ends]
                    got = [between(wires, (o["x"], o["y"]), at) for at, _ in ends]
                    if not any(got):      # (that tile draws its span)
                        count["nodes whose track lies in the next tile"] += 1
                        continue
                    z, high = height(o), [height(q) if q else None for _, q in ends]
                    slope = next(((h - z) / math.dist((o["x"], o["y"]), at) for (at, _), h in zip(ends, high) if h is not None), None)
                    for (at, _), zf, g in zip(ends, high, got):
                        want = [z, zf if zf is not None else z - (slope or 0) * math.dist((o["x"], o["y"]), at)]
                        if len(g) != 1 or max(abs(a - b) for a, b in zip(g[0], want)) > OFF:
                            bad.append((o["id"], at, "drawn", g, "tied at", want))
                        key = frozenset(((o["x"], o["y"]), at))
                        if key not in seen:
                            seen.add(key)
                            count["wires"] += 1
                            if zf is None:
                                count["level" if slope is None else "on at the other's slope"] += 1
                                there = next((height(p) for p in every if math.dist((p["x"], p["y"]), at) < NEAR), None)
                                if slope is not None and there is not None and g:
                                    miss.append(round(abs(g[0][1] - there), 2))
            print(f"models {'on' if on else 'off'}: {len(drawn)} tiles, {count}, off the pole in the next tile {sorted(miss)} m", flush=True)
            with self.subTest(models=on):
                self.assertFalse(bad, f"{len(bad)} wires not drawn once between the heights they are tied at")
                self.assertTrue(count["wires"] or not held, "no node's wire drawn")
                # (0.03 m at most in the published data, 0.10 m in the batch's after it; level they are 1.3 and 0.9 m off)
                self.assertLess(max(miss, default=0), 0.25, "a wire that goes on at the other's slope misses its pole")


if __name__ == "__main__":
    faulthandler.dump_traceback_later(280, exit=True)
    unittest.main()
