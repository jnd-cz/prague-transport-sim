# SPDX-License-Identifier: AGPL-3.0-or-later
"""All-line parity between the game's rules and built placement. Needs the pinned line and city data."""
import faulthandler
import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class GameAgrees(unittest.TestCase):
    """The game's own rules on each line agree with the build's placement (src/game.js placementDiffs), on the line
    file's lists (?lists=line): the game's rules run on the line file's raw signals, and the page reads the city's lists
    since #32 (src/cityLists.js), which test_placement_along and test_city_lists hold."""

    def test_no_line_differs(self):
        built = [p.stem[4:] for p in sorted((ROOT / 'data').glob('line*.json'))
                 if p.stem[4:].isdigit() and json.loads(p.read_text(encoding='utf-8')).get('signalsRaw')]
        if not built:
            self.skipTest('no line data with the placement step (tools/rebuild.py; python -I tools/snapshot.py data-fetch)')
        faulthandler.dump_traceback_later(900, exit=True)
        import headless
        from playwright.sync_api import sync_playwright
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                b = gpu.launch(pw)[0]
                for line in built:
                    page = b.new_page()
                    page.goto(f"{url}/?line={line}&lists=line", wait_until='load')
                    page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden')", timeout=180000)
                    r = page.evaluate("""async () => { window.headless = true;
                        const { startShift } = await import('/tools/bench/shift.js'); const g = await startShift();
                        return { diffs: g.placementDiffs, supports: g.data.citySupports?.length, cityLists: !!g.data.cityLists }; }""")
                    page.close()
                    with self.subTest(line=line):
                        self.assertGreater(r['supports'], 0)
                        self.assertFalse(r['cityLists'])
                        self.assertEqual(r['diffs'], [])
                b.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


class BuildAgrees(unittest.TestCase):
    """What the build places of the page's rules (tools/city_placement.py, #1057): the facing switches' contacts and
    speed switches (`switches`), the signals' way out, distant signals and the opposite track's crossing (`goDir`,
    `distant`, `backCross`), are the game's own rules' on each line's own direction, within 1 m (a turn's end within
    2 m, the step the rule looks in; src/game.js switchDiffs, wayDiffs, on the city's lists: src/cityLists.js). A way out
    the maintainer's answer on the switch's lamp names (data/truth.json switchLamps, tools/city_placement.py signal_ways,
    #1415) is the build's alone: the game's rule knows the track's bend only."""

    # Differences the next data batch takes away, by line: a rule changed here and in tools/city_placement.py, the published
    # data still the old rule's. Each only while the published record holds the old place, so none hides a later one:
    # (the difference, the switch's trunk, its way out, its old contact). Take an entry out with the batch that rebuilds it.
    AWAITS_BUILD = {
        # (#1607: line 17 passes the stop line of head 8810434@806+ before this fork and now stands at it, not 18 m further
        # on past the fork. So its contact keeps clear of that line, 30 m before the fork as for the way right)
        '17': [('s 11200: contact 11178.2 (build), 11170.4 (rule)', 1613, 1728, [806, 386.05])],
    }

    @classmethod
    def awaited(cls, line, switches):
        """The line's differences that wait for a rebuild: those whose published record still has the old contact."""
        return [text for text, trunk, leg, old in cls.AWAITS_BUILD.get(line, ())
                if any(w['trunk'] == trunk and any(x.get('leg') == leg and x.get('contact') == old for x in w.get('ways', ()))
                       for w in switches)]

    @staticmethod
    def lamp_names(points, facts):
        """Whether one of the answered lamps stands at a fork of the route's points (x, y, heading) at a signal."""
        import switch_lamps_review as slr
        turn = math.cos(math.radians(slr.TURN))
        return any(math.hypot(x - fx, y - fy) <= slr.NEAR and hx * fhx + hy * fhy >= turn
                   for x, y, hx, hy in points for fx, fy, fhx, fhy, _ in facts)

    def test_no_line_differs(self):
        path = ROOT / 'data' / 'city.placement.json'
        switches = json.loads(path.read_text(encoding='utf-8')).get('switches') if path.exists() else None
        if switches is None:
            self.skipTest('no switches in data/city.placement.json (python -P -E tools/city_placement.py)')
        lines = [p.stem[4:] for p in sorted((ROOT / 'data').glob('line*.json')) if p.stem[4:].isdigit()]
        import geo
        if not geo.have_grid():  # (the lamps' places are lat, lon)
            self.skipTest(geo.NO_GRID)
        faulthandler.dump_traceback_later(900, exit=True)
        import city_placement
        import headless
        from playwright.sync_api import sync_playwright
        truth = json.loads((ROOT / 'data' / 'truth.json').read_text(encoding='utf-8'))
        facts = city_placement.lamp_facts(truth['switchLamps']['places'])
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                b = gpu.launch(pw)[0]
                for line in lines:
                    page = b.new_page()
                    page.goto(f"{url}/?line={line}", wait_until='load')
                    page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden')", timeout=180000)
                    r = page.evaluate("""async (past) => { window.headless = true;
                        const { startShift } = await import('/tools/bench/shift.js'); const g = await startShift();
                        // (a differing way out with the route's points where signal_ways looks for its switch)
                        const at = (t) => { const x = g.signals.find((q) => t.startsWith(`s ${q.s.toFixed(0)}: goDir `)), out = [];
                          for (let s = x ? Math.min(x.s0 ?? x.s, x.s) : 1; x && s <= x.cross + past; s += 1) {
                            const p = g.route.at(s); out.push([p.x, p.y, p.hx, p.hy]); }
                          return out; };
                        return { diffs: g.switchDiffs, ways: g.wayDiffs.map((t) => [t, at(t)]), n: g.switches.length, city: g.data.citySwitches?.length ?? null,
                          signals: g.signals.length, theirs: g.signals.filter((x) => x.goDir !== undefined && 'distant' in x).length,
                          distants: g.distants.length }; }""", city_placement.LAMP_SIGNAL)
                    page.close()
                    named = [t for t, points in r['ways'] if self.lamp_names(points, facts)]
                    r['ways'] = [t for t, _ in r['ways'] if t not in named]
                    waiting = [t for t in self.awaited(line, switches) if t in r['diffs']]
                    r['diffs'] = [t for t in r['diffs'] if t not in waiting]
                    print(f"line {line}: {r['n']} facing switches, {r['city']} of the city's along the route, "
                          f"{len(r['diffs'])} differ{': ' + '; '.join(r['diffs']) if r['diffs'] else ''}; {r['signals']} signals, "
                          f"{r['theirs']} with the build's ways, {r['distants']} distant signals, {len(r['ways'])} differ"
                          f"{': ' + '; '.join(r['ways']) if r['ways'] else ''}"
                          f"{'; by an answered lamp: ' + '; '.join(named) if named else ''}"
                          f"{'; waits for the data batch: ' + '; '.join(waiting) if waiting else ''}")
                    with self.subTest(line=line):
                        self.assertIsNotNone(r['city'])
                        self.assertEqual(r['diffs'], [])
                        self.assertEqual(r['ways'], [])
                b.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


if __name__ == '__main__':
    unittest.main(verbosity=2)
