# SPDX-License-Identifier: AGPL-3.0-or-later
"""The walkers' footways from the tiles' `network` layer (src/footways.js, #1192): runs joined where the graph's edges
meet and along an edge across a tile's edge, whichever tile comes first; a dropped tile's walks gone with their links;
crossings, doors, platforms and a sidewalk's offset, on made-up layers (no data needed).

    python -P -E tools/test_footways.py
A browser test (a few seconds): the module is the page's, imported as the page imports it.
"""
import faulthandler
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# Two tiles, A (x < 35) and B. Edge 1 along x from (0, 0) to (60, 0), a point every 10 m: A's run its points 0..4 (the
# point after the tile's edge), B's 3..6 (the point before). Edge 2 from (60, 0) north to (60, 30), in B; edge 3 from
# (0, 0) south to (0, -20), in A, with a door and its sidewalks (3 m right, 2 m left) at its 3 m stations. A crossing at
# (60, 0) with a walkers' group and a button, written in A's layer; edge 4 in A walked on a platform (an access at 0 cm);
# edge 5 in A with no station's height (a bridge or a tunnel).
CASES = """async () => {
  const { Footways } = await import('/src/footways.js');
  const run = (edge, pts, p0 = 0, opts = {}) => ({ edge, p0, points: Float64Array.from(pts.flat()), k0: opts.k0 ?? 0,
    z: Float64Array.from(opts.z ?? [100, 100]), sides: opts.sides ? Int16Array.from(opts.sides) : null });
  const line = (a, b, n) => Array.from({ length: n }, (_, i) => [a[0] + ((b[0] - a[0]) * i) / (n - 1), a[1] + ((b[1] - a[1]) * i) / (n - 1)]);
  const e1 = line([0, 0], [60, 0], 7);
  const layer = (runs, extra = {}) => ({ header: {}, runs, ways: [], crossings: extra.crossings || [], groups: extra.groups || [],
    doors: extra.doors || [], accesses: extra.accesses || [], stopLanes: [] });
  const A = () => layer([
    run(1, e1.slice(0, 5)),
    run(3, line([0, 0], [0, -20], 3), 0, { sides: [200, 300, 200, 300, 200, 300, 200, 300, 200, 300, 200, 300, 200, 300], z: [100, 100, 100, 100, 100, 100, 100] }),
    run(4, line([0, -20], [10, -20], 2)),
    run(5, line([10, -20], [20, -20], 2), 0, { z: [NaN, NaN, NaN, NaN] }),
  ], { crossings: [[77, 0, 0, 6000, 0, 9, 3, 0, -1, -1, [0], 1, [11, 12, 13]]], groups: ['walk@r77'],
    doors: [[3, 10000, 0, -1000, 500, -1000, 0]], accesses: [[0, 1234, 4, 0, 0], [0, 1234, 1, 0, 150]] });
  const B = () => layer([run(1, e1.slice(3), 3), run(2, line([60, 0], [60, 30], 4))]);
  const key = (w) => `${w.edge}@${w.p0}`;
  const links = (F) => {
    const out = {};
    for (const T of [...F.byTile.values()]) for (const w of T.walks) out[key(w)] = w.links.map((l) => l.map((o) => `${key(o.walk)}:${Math.round(o.s * 10) / 10}`));
    return Object.keys(out).sort().map((k) => [k, out[k]]);
  };
  const cells = (F) => [...F.index.entries()].sort().map(([k, l]) => [k, l.map(([w, s]) => `${key(w)}:${s}`)]);
  const r = {};
  let F = new Footways({ step: 3 });
  F.set('A', A()); F.set('B', B());
  r.links = links(F);
  r.cells = cells(F);
  const all = [...F.byTile.values()].flatMap((T) => T.walks);
  const find = (k, tile) => all.find((w) => key(w) === k && (!tile || w.tile === tile));
  r.cross = all.filter((w) => w.cross).map((w) => `${key(w)}:${w.cross.id}:${w.cross.groups.join()}:${w.cross.button}:${Math.round(w.cross.kerb * 100) / 100}`).sort();
  r.door = find('3@0').doors.map((d) => [d.s, d.ix, d.iy]);
  r.flags = { plat: all.filter((w) => w.plat).map(key), under: all.filter((w) => w.under).map(key) };
  const w3 = find('3@0');
  // (a footway's own height between its stations, NaN off a known one; a street's sidewalk and an unseen way have none)
  const Z = new Footways({ step: 3 });
  Z.set('A', layer([run(6, line([0, 0], [9, 0], 2), 0, { z: [100, 106, 106, NaN] }), { ...run(7, line([0, 5], [9, 5], 2), 0, { z: [100, 100, 100, 100] }), on: 1 },
    run(8, line([0, 9], [9, 9], 2), 0, { z: [NaN, NaN] })]));
  const [z6, z7, z8] = [6, 7, 8].map((e) => Z.byEdge.get(e)[0]);
  r.heights = [...[0, 1.5, 4, 8].map((s) => z6.zAt(s)).map((z) => (z === z ? z : null)), !!z7.zAt, !!z8.zAt];
  r.offsets = [[1, 0.6], [1, -0.6], [1, 0.3], [19, -0.6]].map(([s, side]) => Math.round(w3.offAt(s, side) * 100) / 100);
  // the other order: B first
  const G = new Footways({ step: 3 });
  G.set('B', B()); G.set('A', A());
  r.sameLinks = JSON.stringify(links(G)) === JSON.stringify(r.links);
  r.sameCells = JSON.stringify(cells(G)) === JSON.stringify(r.cells);
  const allG = [...G.byTile.values()].flatMap((T) => T.walks);
  r.sameCross = JSON.stringify(allG.filter((w) => w.cross).map((w) => `${key(w)}:${w.cross.id}`).sort()) === JSON.stringify(r.cross.map((x) => x.split(':').slice(0, 2).join(':')));
  // a level crossing at its road's node (0, -10), which edge 3's walk passes mid-way; a tram one at (10, -20), edges 4 and 5's ends
  const H = new Footways({ step: 3 });
  H.set('A', A());
  H.set('C', layer([], { crossings: [[90, 2, 3, 0, -1000, -1, -1, 5, 7, 500, [], 0, []], [91, 1, 3, 1000, -2000, -1, -1, -1, 7, 900, [], 0, []]] }));
  const allH = [...H.byTile.values()].flatMap((T) => T.walks);
  r.midway = allH.filter((w) => w.cross).map((w) => `${key(w)}:${w.cross.id}:${w.cross.kind}`).sort();
  H.set('C', null);
  r.midwayDropped = allH.filter((w) => w.cross).map(key);
  // B dropped: its walks gone, the links to them, its index entries; A's crossing stays on A's walks only
  const b1 = find('1@3');
  F.set('B', null);
  r.dropped = { gone: b1.gone, links: links(F), cells: cells(F).filter(([, l]) => l.some((x) => x.startsWith('1@3') || x.startsWith('2@'))).length,
    cross: [...F.byTile.values()].flatMap((T) => T.walks).filter((w) => w.cross).map(key) };
  F.set('A', null);
  r.empty = [F.byTile.size, F.byEdge.size, F.ends.size, F.index.size, F.doorIdx.size, F.groups.size, F.crossAt.size];
  // The run in D ends where A's does. Only D links to A, at D's start (30 m along A).
  F.set('D', layer([run(1, e1.slice(3, 5), 3)]));
  F.set('A', A());
  r.before = links(F);
  F.set('A', null);
  r.alone = links(F);
  F.set('A', A());
  r.after = links(F);
  // The neighbouring tile also includes point zero. A retained tile must not win a tie.
  F = new Footways({ step: 3 });
  const starts = () => [...F.index.values()].flat().filter(([w, s]) => w.edge === 1 && s === 0).map(([w]) => w.tile);
  F.set('A', A());
  F.set('C', layer([run(1, e1.slice(0, 2))]));
  r.fresh = starts();
  F.set('A', null);
  F.set('A', A());
  r.reused = starts();
  return r;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class Footways(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        faulthandler.dump_traceback_later(120, exit=True)
        server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
        server.identity, server.rate, server.lan = None, 0, False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.errors = []
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                try:
                    page = browser.new_context().new_page()
                    page.on("pageerror", lambda e: cls.errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/src/footways.js", timeout=60000)
                    cls.r = page.evaluate(CASES)
                finally:
                    browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()

    def test_runs_joined(self):
        """Where edges meet, each end to the others there; along edge 1 across the tiles' edge, A's run's end (its point
        4, 40 m) on into B's run at that point (10 m along it), and B's start (point 3) back into A's at 30 m."""
        self.assertEqual(dict(self.r["links"]), {
            "1@0": [["3@0:0"], ["1@3:10"]],
            "1@3": [["1@0:30"], ["2@0:0"]],
            "2@0": [["1@3:30"], []],
            "3@0": [["1@0:0"], ["4@0:0"]],
            "4@0": [["3@0:20"], ["5@0:0"]],
            "5@0": [["4@0:10"], []],
        })

    def test_either_order(self):
        """The tiles in the other order give the same links, index and crossings (a seed's run draws alike)."""
        self.assertTrue(self.r["sameLinks"])
        self.assertTrue(self.r["sameCells"])
        self.assertTrue(self.r["sameCross"])

    def test_crossing(self):
        """The crossing at (60, 0) is on the walks ending there, though B brought them: its group, its button, its kerb
        (three lanes at 3.2 m, halved, and 0.8 m)."""
        self.assertEqual(self.r["cross"], ["1@3:77:walk@r77:true:5.6", "2@0:77:walk@r77:true:5.6"])

    def test_a_track_crossing_mid_way(self):
        """A crossing over the tracks whose place a walk passes mid-way (a level crossing's road node) is on that walk;
        one ending at a walk's end too (edge 4 starts at (0, -20), 91 at (10, -20) is its end); dropped with its tile."""
        self.assertEqual(self.r["midway"], ["3@0:90:level", "4@0:91:tram", "5@0:91:tram"])
        self.assertEqual(self.r["midwayDropped"], [])

    def test_door_platform_unseen(self):
        self.assertEqual(self.r["door"], [[10, 5, -10]])
        self.assertEqual(self.r["flags"], {"plat": ["4@0"], "under": ["5@0"]})

    def test_a_footways_own_height(self):
        # between its 3 m stations (#449: a deck's, which the ground under it is not); a sidewalk's are the street's line's
        self.assertEqual(self.r["heights"], [100, 103, 106, None, False, False])

    def test_sidewalk_offsets(self):
        """On a sidewalk: right of the line by the layer's right offset (3 m), left by its left (2 m), the walker's own
        0.3 m within it by its side; m right of the line."""
        self.assertEqual(self.r["offsets"], [3.3, -2.3, 3.0, -2.3])

    def test_drop(self):
        """B dropped: its walks gone, A's links to them, their index entries and the crossing's walks with them."""
        d = self.r["dropped"]
        self.assertTrue(d["gone"])
        self.assertEqual(dict(d["links"])["1@0"], [["3@0:0"], []])
        self.assertEqual(d["cells"], 0)
        self.assertEqual(d["cross"], [])
        self.assertEqual(self.r["empty"], [0, 0, 0, 0, 0, 0, 0])

    def test_one_way_link_dropped(self):
        self.assertEqual(dict(self.r["before"])["1@3"], [["1@0:30"], []])
        self.assertEqual(dict(self.r["alone"])["1@3"], [[], []])
        self.assertEqual(self.r["after"], self.r["before"])

    def test_overlapping_starts_after_restart(self):
        self.assertEqual(self.r["fresh"], ["A", "C"])
        self.assertEqual(self.r["reused"], self.r["fresh"])

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
