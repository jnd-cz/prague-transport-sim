# SPDX-License-Identifier: AGPL-3.0-or-later
"""The deck check sees a raised walkway under a tile's parapet, and an ordinary wall (#720); the outline check sees a
street under a deck's outline, not the deck's own underside (#733).
Run with python -P -E tools/test_lint_decks.py. No map data needed.
"""
import faulthandler
import os
from pathlib import Path
import re
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
from headless import serve, stop_server  # noqa: E402
from tile_decks import parapet_tris  # noqa: E402

CHECK = """async tris => {
  const THREE = await import('three'), { groundUnderDecks } = await import('/tools/lint.js');
  const profile = { bridges: [[0, 20]], heightAt: () => 0, lift: () => 0 };
  const route = { ground: { profile }, offset: (s, l) => ({ x: s, y: l }) };
  const world = new THREE.Group();
  function add(points, kind) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(points.flatMap(([x, y, z]) => [x, z, -y]), 3));
    const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }));
    mesh.userData = { part: 'decks', surface: 'dtm', surfaceRanges: [[0, points.length / 3, kind, 1, null]] };
    world.add(mesh);
    return mesh;
  }
  const count = () => groundUnderDecks({ route }, world).triangles.deck;
  const wall = add(tris.slice(0, 5).flat(), 'wall'), single = count();
  const other = add(tris[5], 'wall'), cap = count();
  const walk = add([[0, 2.9, 0.6], [20, 2.9, 0.6], [10, 3.1, 0.6]], 'paved');
  const under = count();
  walk.userData.surfaceRanges[0][2] = 'wall';
  const survey = count();
  world.remove(walk);
  wall.userData.surfaceRanges[0][2] = 'tram';
  other.userData.surfaceRanges[0][2] = 'tram';
  return [single, cap, under, survey, count()];
}"""

# (a deck's concrete top over its own underside 1.02 m down, then a carriageway 0.3 m under that top)
OUTLINE = """async () => {
  const THREE = await import('three'), { outlineOverStreets } = await import('/tools/lint.js');
  const profile = { bridges: [[0, 20]], heightAt: () => 0 };
  const route = { ground: { profile }, offset: (s, l) => ({ x: s, y: l }) };
  const world = new THREE.Group();
  function add(z, kind) {
    const q = [[-1, -4, z], [21, -4, z], [21, 4, z], [-1, -4, z], [21, 4, z], [-1, 4, z]];
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(q.flatMap(([x, y, h]) => [x, h, -y]), 3));
    const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }));
    mesh.userData = { part: 'decks', surface: 'dtm', surfaceRanges: [[0, 2, kind, 1, null]] };
    world.add(mesh);
  }
  add(0.02, 'deck');
  add(-1.0, 'slab');
  const own = outlineOverStreets({ route }, world).count;
  add(-0.28, 'road');
  return [own, outlineOverStreets({ route }, world).count];
}"""


class Decks(unittest.TestCase):
    def test_only_the_parapet_is_left_out(self):
        tris = parapet_tris(((0, 3.15, 0), (20, 3.15, 0), 1, 0, -1))
        server, url = serve(0)
        try:
            with sync_playwright() as pw:
                browser = gpu.launch(pw)[0]
                page = browser.new_page()
                page.goto(f"{url}/README.md")
                html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
                page.set_content(re.search(r'<script type="importmap">.*?</script>', html, re.S)[0])
                self.assertEqual(page.evaluate(CHECK, tris), [1, 0, 1, 1, 2])
                browser.close()
        finally:
            stop_server(server)

    def test_a_decks_own_underside_is_no_street_under_its_outline(self):
        server, url = serve(0)
        try:
            with sync_playwright() as pw:
                browser = gpu.launch(pw)[0]
                page = browser.new_page()
                page.goto(f"{url}/README.md")
                html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
                page.set_content(re.search(r'<script type="importmap">.*?</script>', html, re.S)[0])
                own, street = page.evaluate(OUTLINE)
                self.assertEqual(own, 0)
                self.assertGreater(street, 0)    # (one place per span and 10 m: 0-20 m across s 0-20)
                browser.close()
        finally:
            stop_server(server)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(120, exit=True)
    unittest.main()
