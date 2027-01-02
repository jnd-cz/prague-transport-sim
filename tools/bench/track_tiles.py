# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the track pattern in the tiles' ground (tools/track_pattern.py, #1407) costs and saves the page, tile by tile: the page's thread and the
worker's ms, the bed's vertices, triangles and draw calls, and what the first load fetches; and the files' bytes.

    python -I tools/heavy.py --expect 2m "track tiles" -- python -P -E tools/bench/track_tiles.py --built reports/city-ground e-1478_n-2084 ...
    python -P -E tools/bench/track_tiles.py --built DIR --overlay reports/overlay e-1478_n-2084    # only the files and the index laid out
                                                                                                    # as data/ has them (tools/shot.py site)

--built: the folder of tiles built by tools/city_ground.py --build --out, or of tools/track_pattern.py --out. The checkout's own data/tiles are the other side, and nothing there is
written: the page gets the built tiles from an overlay. Four pages: the game as it is and ?bed=1, each with both sides' tiles. --rounds: how often
each tile is made; the least of them stands (the machine's other work only adds). Its own server on a free port."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # (python -P leaves it out)
import brotli  # noqa: E402
from atomic import replacing  # noqa: E402
import tile_file  # noqa: E402
import track_pattern  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BENCH = """async ([names, rounds]) => {
  const g = window.groundTiles, out = {};
  await g.trackSurface?.sheet;
  g.update = () => {}; // (the window asks for and drops nothing meanwhile)
  await Promise.all([...g.busy.values()]);
  g.drain();
  for (const name of names) {
    const key = [...g.tiles].find(([, t]) => t.name === name)[0], make = [], work = [];
    let bed = null;
    for (let i = 0; i < rounds; i++) {
      if (g.drawn.has(key)) { g.drop(g.drawn.get(key)); g.drawn.delete(key); }
      const before = g.times.decode + g.times.meshes;
      await g._want(key, true);
      work.push(g.times.decode + g.times.meshes - before);
      const [, ms] = g.ready.pop(), t = performance.now();
      g._make(key, ms);
      make.push(performance.now() - t);
      const all = g.drawn.get(key), beds = all.filter((m) => m.userData.surfaceKind === 'bed');
      bed = { meshes: all.length, bedVertices: beds.reduce((n, m) => n + m.geometry.attributes.position.count, 0), bedTriangles: beds.reduce((n, m) => n + m.geometry.index.count / 3, 0),
        triangles: all.reduce((n, m) => n + m.geometry.index.count / 3, 0) };
    }
    out[name] = { make: Math.min(...make), makes: make, worker: Math.min(...work), ...bed };
  }
  return { tiles: out, dress: g.trackSurface?.times ?? null, frame: !!g.trackSurface?.frame };
}"""


def plain_beds(names, root=ROOT):
    """The tiles whose bed wants the pattern and whose file has none, but for `names`: beside an index that says every tile has it the page draws
    those plain. (A bed in asphalt has no pattern of its own, #1409.)"""
    out, beds = [], {*track_pattern.PATTERNED, "setts"}
    for p in sorted((root / "data" / "tiles").glob("*.ground.bin")):
        with open(p, "rb") as f:
            head = f.read(12)
            layout = tile_file.unpack(head + f.read(int.from_bytes(head[8:12], "little")))[0]["layout"]
        name = p.name.removesuffix(".ground.bin")
        if name not in names and beds & set(layout.get("draw", {}).get("bed", ())) and (layout.get("track") or {}).get("format") != track_pattern.FORMAT:
            out.append(name)
    return out


def overlay(built, names, to, root=ROOT):
    """The built tiles and an index with their digests, that says every tile has the pattern, as files of data/ under `to`."""
    index = tile_file.load_index(str(root))
    entries = {t["name"]: t for t in index["tiles"]}
    (to / "data" / "tiles").mkdir(parents=True, exist_ok=True)
    for name in names:
        packed = built / f"{name}.ground.bin"      # (tools/track_pattern.py's own output: a published tile with the pattern)
        if packed.exists():
            blob = packed.read_bytes()
            entries[name]["ground"] |= {"bytes": len(blob), "digest": tile_file.digest(blob), "triangles": sum(tile_file.unpack(blob)[0]["layout"]["classes"].values())}
            with replacing(str(to / "data" / "tiles" / packed.name), "wb") as f:
                f.write(blob)
            continue
        layout = json.loads((built / f"{name}.json").read_text(encoding="utf-8"))["layout"]
        if (layout.get("track") or {}).get("format") != track_pattern.FORMAT:
            raise SystemExit(f"{built / name}.json: no track pattern of format {track_pattern.FORMAT}")
        blob = tile_file.pack({"tile": name, "layer": "ground", "graph": index["graph"], "layout": layout}, (built / f"{name}.bin").read_bytes())
        with replacing(str(to / "data" / "tiles" / f"{name}.ground.bin"), "wb") as f:
            f.write(blob)
        entries[name]["ground"] |= {"bytes": len(blob), "digest": tile_file.digest(blob), "triangles": sum(layout["classes"].values())}
    index["layers"]["ground"]["track"] = track_pattern.FORMAT
    with replacing(str(to / "data" / "tiles.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, separators=(",", ":"), ensure_ascii=False)
    return to


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tiles", nargs="+")
    ap.add_argument("--built", type=Path, required=True)
    ap.add_argument("--overlay", type=Path, help="lay the built tiles out here and end")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    if a.overlay:
        overlay(a.built, a.tiles, a.overlay)
        if left := plain_beds(set(a.tiles)):
            print(f"{len(left)} more tiles have a bed of setts, panels, grass or ballast and are not laid out: with ?bed=1 the page draws them without the pattern. "
                  "Pictures and rides that see them need all the tiles.")
        return
    import tempfile
    from playwright.sync_api import sync_playwright
    import gpu
    from shot import site
    res = {}
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        new = overlay(a.built, a.tiles, Path(tmp))
        files = {n: [((r / "data" / "tiles" / f"{n}.ground.bin").read_bytes()) for r in (ROOT, new)] for n in a.tiles}
        sizes = {n: {"raw": [len(b) for b in q], "brotli": [len(brotli.compress(b, quality=9)) for b in q]} for n, q in files.items()}
        br, _ = gpu.launch(pw)
        try:
            for side, over in (("now", None), ("built", new)):
                with site(ROOT, over) as url:
                    for look in ("", "&bed=1"):
                        page, asked = br.new_page(viewport={"width": 1280, "height": 720}), []
                        page.on("request", (lambda to: lambda r: to.append(r.url.split("/", 3)[-1].split("?")[0]))(asked))
                        page.goto(f"{url}/?line=city&seed=158{look}&review&at=-2444,263,258,20,30", timeout=120000)
                        page.wait_for_function("() => window.review?.opened", timeout=120000)
                        got = page.evaluate(BENCH, [a.tiles, a.rounds])
                        got["junctions fetched"] = "assets/track/junctions.json" in asked
                        res[side + (" bed=1" if look else "")] = got
                        page.close()
        finally:
            br.close()
    res["bytes"] = sizes
    if a.json:
        with replacing(str(a.json), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    pair = lambda look, k, n: " -> ".join(f"{res[s + look]['tiles'][n][k]:.0f}" for s in ("now", "built"))  # noqa: E731
    print("tile | page's thread ms | worker ms | bed vertices | bed triangles | meshes | page's thread ms, today's look | file bytes | brotli")
    for n in a.tiles:
        print(" | ".join([n, *(pair(" bed=1", k, n) for k in ("make", "worker", "bedVertices", "bedTriangles", "meshes")), pair("", "make", n),
                          *(" -> ".join(str(v) for v in sizes[n][k]) for k in ("raw", "brotli"))]))
    for s in ("now bed=1", "built bed=1"):
        print(s, "frame made by the page:", res[s]["frame"], "junctions.json fetched:", res[s]["junctions fetched"], "start:", res[s]["dress"])


if __name__ == "__main__":
    main()
