# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street lamps' models and the Christmas figures on them drawn alone (#1089): a contact sheet each by day and by night,
their cost.

    python -P -E tools/street_lamps.py --out reports/1089/sheets             # every type's sheet as a JPEG
    python -P -E tools/street_lamps.py --out reports/1089/sheets crook twin  # these alone
    python -P -E tools/street_lamps.py --table                               # the parts' triangles and sizes
    python -P -E tools/street_lamps.py --cost e0_n0 e5_n1                    # what a tile's lamps are and cost, from its file

The page is tools/bench/street_lamps.js with src/lampModels.js and the game's import map, no line and no city, on
tools/street_models.py's server; run pictures through tools/heavy.py beside other jobs. Which lamp stands where is
tools/lamp_types.py's.
"""
import argparse
import base64
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_models  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("types", nargs="*", help="the types to draw (all without any)")
    ap.add_argument("--out", type=Path, help="the folder the sheets go to")
    ap.add_argument("--table", action="store_true", help="the parts' triangles and sizes")
    ap.add_argument("--cost", nargs="+", metavar="TILE", help="tiles whose lamps are counted")
    args = ap.parse_args()
    with sync_playwright() as p, street_models.bench(p, "street_lamps") as call:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            for name in [*call("TITLES"), *call("FIGURE_TITLES")]:
                if args.types and name not in args.types:
                    continue
                data = base64.b64decode(call("sheet" if name in call("TITLES") else "figureSheet", name).split(",", 1)[1])
                (args.out / f"lamp-{name}.jpg").write_bytes(data)
                print(f"lamp-{name}.jpg {len(data) // 1000} kB", flush=True)
        if args.table:
            for key, lv in call("measure").items():
                n, f = lv["near"], lv["far"]
                size = " x ".join(f"{b - a:.2f}" for a, b in zip(n["min"], n["max"]))
                print(f"{key:14} near {n['triangles']:4} triangles {n['vertices'] * 20 + n['triangles'] * 6:6} bytes, far {f['triangles']:3}  {size} m")
        for tile in args.cost or []:
            print(json.dumps(call("tileCost", tile)), flush=True)


if __name__ == "__main__":
    main()
