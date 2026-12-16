# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's reader of the feature layer (src/features.js, #14): python -P -E tools/test_features_page.py

On a made-up file (no data needed):
- a kind's records come back from the file's groups with their columns, a record without a heading has none;
- the counts per kind and source;
- `yaw` turns a model's +Z to the heading: 0 faces north (the world's -z), 90 east (+x).
The page draws the layer from the city's tiles (#1145): their street detail, furniture, shelters and the overlay's
placeholders are tools/test_line_tile_objects.py's, tools/test_tile_objects.py's and tools/test_tile_shelters.py's.
"""
import argparse
import faulthandler
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
from shot import site  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

READER = """async () => {
  const { Features, yaw, VERSION } = await import('/src/features.js');
  const file = { version: VERSION, groups: [
    { kind: 'gutter_inlet', source: 'dtmpoints', mount: 'ground', id: ['dtmp:3', 'dtmp:2'], xy: [20, 900, 30, 1], headingFrom: 'street', heading: [null, 90] },
    { kind: 'light_on_building', source: 'dtmpoints', mount: 'wall', id: ['dtmp:4'], xy: [5, 5] },
    { kind: 'shelter', source: 'zps', mount: 'ground', id: ['shelter:zps:-742766,-1043022'], xy: [40, 2], headingFrom: 'footprint', heading: [0],
      z: [193.2], length: [4.07], width: [1.43], stop: ['U110Z2P'] },
    { kind: 'shelter', source: 'osm', mount: 'ground', id: ['osm:node/1'], xy: [1, 2] }] };
  const f = new Features(file);
  // (a turn by a about +Y takes +Z to (sin a, 0, cos a))
  const face = (h) => [Math.sin(yaw(h)), 0, Math.cos(yaw(h))].map((v) => Math.round(v * 1000) / 1000 + 0);
  return { kinds: f.kinds(), inlets: f.of('gutter_inlet'), wall: f.of('light_on_building'), shelters: f.of('shelter'), none: f.of('bench'),
    count: [f.count('gutter_inlet'), f.count('shelter'), f.count('bench')], counts: f.counts(),
    north: face(0), east: face(90), south: face(180) };
}"""

def reader(page, fails):
    r = page.evaluate(READER)
    if r["inlets"] != [{"id": "dtmp:3", "kind": "gutter_inlet", "x": 20, "y": 900, "mount": "ground", "source": "dtmpoints"},
                       {"id": "dtmp:2", "kind": "gutter_inlet", "x": 30, "y": 1, "mount": "ground", "source": "dtmpoints", "heading": 90, "headingFrom": "street"}]:
        fails.append(f"a kind's records: {r['inlets']}")
    if r["wall"][0]["mount"] != "wall" or "heading" in r["wall"][0] or r["none"] != []:
        fails.append(f"a wall record, a kind the file has not: {r['wall']}, {r['none']}")
    s = r["shelters"]
    if not (len(s) == 2 and s[0] | {"x": 0, "y": 0} == {"id": "shelter:zps:-742766,-1043022", "kind": "shelter", "x": 0, "y": 0, "mount": "ground", "source": "zps",
                                                      "heading": 0, "headingFrom": "footprint", "z": 193.2, "length": 4.07, "width": 1.43, "stop": "U110Z2P"}
            and s[1] == {"id": "osm:node/1", "kind": "shelter", "x": 1, "y": 2, "mount": "ground", "source": "osm"}):
        fails.append(f"a kind from two sources: {s}")
    if r["count"] != [2, 2, 0] or r["counts"] != {"gutter_inlet": {"dtmpoints": 2}, "light_on_building": {"dtmpoints": 1}, "shelter": {"zps": 1, "osm": 1}}:
        fails.append(f"counts {r['count']}, {r['counts']}")
    if (r["north"], r["east"], r["south"]) != ([0, 0, -1], [1, 0, 0], [0, 0, 1]):
        fails.append(f"yaw: a model's +Z at headings 0, 90, 180 faces {r['north']}, {r['east']}, {r['south']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test
    fails = []
    with sync_playwright() as pw, site(ROOT) as url:
        browser, _ = gpu.launch(pw, quiet=True)
        try:
            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = context.new_page()
            page.goto(f"{url}/src/features.js")
            reader(page, fails)
            page.close()
        finally:
            browser.close()
    faulthandler.cancel_dump_traceback_later()
    if fails:
        sys.exit("; ".join(fails))
    print("feature layer: the reader: pass")


if __name__ == "__main__":
    main()
