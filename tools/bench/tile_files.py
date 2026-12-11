# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tiles' files as the host serves them (#1149): how many a tile brings, and their bytes raw and as brotli.

    python -I tools/heavy.py --shared 2,12 --expect 3m "tile files" -- python -P -E tools/bench/tile_files.py [--json OUT]

Counts data/tiles/ by kind (the part of a file's name between the tile and .bin: ground, objects, or a layer's name
in data from before #1149; the city's own far.bin and landmarks.bin apart), the files a tile brings (the fewest, the
median, the most, and how many tiles bring each number), and each kind's bytes raw and compressed as the host does
(brotli at its best quality, tools/deploy.py pack), every file by itself. --digests OUT writes {file: sha256}, for a
before and after of what a build rewrote.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def kinds(names):
    """{file: (tile or None, kind)} of data/tiles/'s names: TILE.KIND.bin a tile's, NAME.bin the city's."""
    out = {}
    for f in names:
        p = f.split(".")
        if len(p) == 3 and p[2] == "bin":
            out[f] = (p[0], p[1])
        elif len(p) == 2 and p[1] == "bin":
            out[f] = (None, p[0])
    return out


def measure(folder, brotli_of=None, threads=None):
    """{files, tiles, per tile {min, median, max, by count}, kinds {kind: {files, bytes, brotli}}, city {...}, digests}."""
    K = kinds(sorted(os.listdir(folder)))

    def one(f):
        with open(os.path.join(folder, f), "rb") as fh:
            b = fh.read()
        return f, len(b), (len(brotli_of(b)) if brotli_of else None), hashlib.sha256(b).hexdigest()
    with ThreadPoolExecutor(threads or os.cpu_count()) as pool:
        rows = list(pool.map(one, K))
    by = defaultdict(lambda: {"files": 0, "bytes": 0, "brotli": 0})
    city = defaultdict(lambda: {"files": 0, "bytes": 0, "brotli": 0})
    per = Counter()
    for f, n, br, _ in rows:
        tile, kind = K[f]
        d = (by if tile else city)[kind]
        d["files"] += 1
        d["bytes"] += n
        d["brotli"] += br or 0
        if tile:
            per[tile] += 1
    c = sorted(per.values())
    return {"files": sum(v["files"] for v in by.values()), "tiles": len(per),
            "per tile": {"min": c[0], "median": c[len(c) // 2], "max": c[-1], "by count": dict(sorted(Counter(c).items()))} if c else {},
            "kinds": dict(sorted(by.items())), "city": dict(sorted(city.items())),
            "digests": {f: d for f, _, _, d in rows}}


def report(folder, br, json_out=None, digests_out=None):
    m = measure(folder, br)
    digests = m.pop("digests")
    if digests_out:
        with open(digests_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(digests, f, indent=0, sort_keys=True)
    if json_out:
        with open(json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(m, f, indent=1)
    p = m["per tile"]
    print(f"{folder}: {m['files']} files for {m['tiles']} tiles: a tile brings {p.get('min')} to {p.get('max')}, the median {p.get('median')} "
          f"({', '.join(f'{k} files: {v} tiles' for k, v in (p.get('by count') or {}).items())})")
    tot = {"bytes": 0, "brotli": 0}
    for k, v in m["kinds"].items():
        print(f"  {k:10s} {v['files']:5d} files  {v['bytes'] / 1e6:8.2f} MB" + (f"  {v['brotli'] / 1e6:8.2f} MB brotli" if br else ""))
        tot["bytes"] += v["bytes"]
        tot["brotli"] += v["brotli"]
    print(f"  {'all':10s} {m['files']:5d} files  {tot['bytes'] / 1e6:8.2f} MB" + (f"  {tot['brotli'] / 1e6:8.2f} MB brotli" if br else ""))
    for k, v in m["city"].items():
        print(f"  (the city's {k}.bin: {v['bytes'] / 1e6:.2f} MB" + (f", {v['brotli'] / 1e6:.2f} MB brotli" if br else "") + ")")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--folder", action="append", help="a folder of tiles' files (default data/tiles/; several: each by itself)")
    ap.add_argument("--json", help="the numbers as JSON (several folders: OUT.1.json, OUT.2.json, ...)")
    ap.add_argument("--digests", help="{file: sha256} as JSON (the same)")
    ap.add_argument("--raw", action="store_true", help="no brotli (seconds)")
    a = ap.parse_args()
    br = None
    if not a.raw:
        import brotli
        br = lambda b: brotli.compress(b, quality=11)  # noqa: E731
    folders = a.folder or [os.path.join(ROOT, "data", "tiles")]
    nth = lambda p, i: p if not p or len(folders) == 1 else f"{os.path.splitext(p)[0]}.{i + 1}.json"  # noqa: E731
    for i, folder in enumerate(folders):
        report(folder, br, nth(a.json, i), nth(a.digests, i))
    return 0


if __name__ == "__main__":
    sys.exit(main())
