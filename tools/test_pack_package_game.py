# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pack tool and the templates as the game takes them (#726): python -P -E tools/test_pack_package_game.py

In a page with the game's modules and no city: each published template (assets/templates/) installed from its .zip as a
player does (src/packages.js install), without a warning but the still tram's none; the page loaded again, all four there
and in use: the tram built and measured, the livery's texture and colours on t3h, the pack's bell and motor decoded, the
fleet's numbers dealt. The four together as one bundle. Then the tool as an author runs it, by its exit code and what it
says: a folder packed and its archive installed; a folder the game's check refuses (no licence, another's licence, a model
lying across the track, a slot t3h lacks) not packed, an older archive left standing; a livery for a vehicle that is a
package itself, refused alone and packed beside it; a personal livery, packed. No data is needed. Function only.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright  # noqa: F401  (a browser test: tools/test_all.py)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_package as P  # noqa: E402
import package_templates as T  # noqa: E402

TOOL = str(Path(__file__).resolve().with_name("pack_package.py"))
START = """async () => { const P = await import('/src/packages.js'), V = await import('/src/vehicles.js'); await V.loadRegistry(); await P.loadInstalled(); return [...P.state.values()].map((s) => [s.id, s.ok, s.problems]); }"""
INSTALL = """async (address) => { const P = await import('/src/packages.js'); return (await P.install(await P.readZip(await (await fetch(address)).arrayBuffer()), 'file')).map((r) => ({ id: r.id, ok: r.ok, problems: r.problems, warnings: r.warnings })); }"""
REMOVE = """async () => { const P = await import('/src/packages.js'), ids = [...P.state.keys()]; for (const id of ids.reverse()) await P.remove(id); return P.state.size; }"""
USED = """async () => {
  const V = await import('/src/vehicles.js'), M = await import('/src/models.js'), { TramAudio } = await import('/src/audio.js'), { rng } = await import('/src/random.js'), wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const own = V.byId.get('author.tram'), t3h = V.byId.get('t3h');
  await M.loadVehicle(own); await M.loadVehicle(t3h);
  const fit = M.vehicleFit(own), worn = M.makeT3({ vehicle: 't3h', cars: 1, line: '17', run: '801', variant: 'T3SUCS', livery: 'author.t3-livery' }), look = {};
  const of = () => { worn.traverse((o) => { if (o.isMesh && ['Red_Hull', 'Beige'].includes(o.material?.name)) look[o.material.name] = { colour: o.material.color.getHexString(), width: o.material.map?.image?.width ?? 0 }; }); return look; };
  for (let i = 0; i < 100 && !(of().Red_Hull?.width === 1024); i++) await wait(50);
  const audio = new TramAudio(); await audio.usePack(V.soundsFor(t3h, 'author.t3-sounds'));
  const deal = new V.FleetDealer(t3h, rng(1)), dealt = new Set(); for (let i = 0; i < 40; i++) { const s = deal.deal(2); s.numbers.forEach((n) => dealt.add(n)); deal.give(s.numbers); }
  return { fit: { size: fit.size.map((x) => +x.toFixed(2)), low: +fit.low.toFixed(3), triangles: fit.triangles, kind: fit.kind }, livery: worn.userData.livery, look,
    bell: +audio.pack.events.get('bell')[0].duration.toFixed(3), starts: audio.pack.events.get('lineContactor.close').length, loops: Object.keys(audio.pack.loops),
    fleet: t3h.fleet.package, dealt: [Math.min(...dealt), Math.max(...dealt), dealt.has(9113)] };
}"""
IDS = {"vehicle": "author.tram", "livery": "author.t3-livery", "sounds": "author.t3-sounds", "fleet": "author.t3-fleet"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    fails = []

    def check(what, ok, got=""):
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": {got}"))
        if not ok:
            fails.append(what)

    def edit(path, **change):
        m = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({k: v for k, v in {**m, **change}.items() if v is not None}, ensure_ascii=False), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        T.folders(tmp / "templates")

        def tool(*args):
            r = subprocess.run([sys.executable, "-P", "-E", "-X", "utf8", TOOL, *map(str, args)], cwd=tmp, capture_output=True, text=True, encoding="utf-8", timeout=900)
            return r.returncode, r.stdout + r.stderr

        # ---- the tool as an author runs it
        code, said = tool(tmp / "templates" / "sounds")
        mine = tmp / "author.t3-sounds-1.0.0.zip"
        check("a folder packed under its id and version, the template's name pointed out", code == 0 and mine.is_file() and hashlib.sha256(mine.read_bytes()).hexdigest() in said and "put your own name there" in said, said)
        kept = mine.read_bytes()
        lic = json.loads((T.TEXTS / "sounds" / "package.json").read_text(encoding="utf-8"))["licence"]
        for name, kind, change, why in (("no licence", "sounds", {"licence": None}, "licence undefined is none of"), ("a licence that forbids changes", "sounds", {"licence": {**lic, "spdx": "CC-BY-ND-4.0"}}, "licence CC-BY-ND-4.0 is none of"),
                                        ("no author", "sounds", {"licence": {**lic, "authors": []}}, "licence without authors"), ("an event the game has not", "sounds", {"events": {"gong": "bell.wav"}}, "event gong"),
                                        ("a model across the track", "vehicle", {"forward": "+X"}, "wide, over its type's"), ("a slot t3h has not", "livery", {"textures": {"roof": "body.png"}}, "texture slot roof"),
                                        ("a type t3h has not", "fleet", {"types": {"T9": {"list": [1, 2]}}, "sets": None}, "type T9")):
            folder = tmp / name
            T.folders(folder)
            edit(folder / kind / "package.json", **change)
            before = sorted(p.name for p in tmp.iterdir())
            code, said = tool(folder / kind)
            check(f"refused and not packed: {name}", code == 1 and "REFUSED" in said and why in said and "not packed" in said and sorted(p.name for p in tmp.iterdir()) == before, said)
        check("the archive packed before still stands", mine.read_bytes() == kept)
        check("nothing to pack: exit code 2", [tool(tmp / "none")[0], tool(Path(TOOL).parent / "templates" / "nothing")[0]] == [2, 2])

        # ---- a livery for a vehicle that is a package itself; a personal one
        T.folders(tmp / "own")
        edit(tmp / "own" / "livery" / "package.json", id="author.tram-livery", requires={"author.tram": ">=1"}, textures=None, colours=None, types=["T3"])
        alone = tool(tmp / "own" / "livery", "--out", tmp / "own.zip")
        beside = tool(tmp / "own" / "livery", "--out", tmp / "own.zip", "--with", T.OUT / "vehicle.zip")
        check("for another package: refused alone, packed beside it", alone[0] == 1 and "author.tram is not installed" in alone[1] and beside[0] == 0 and "1 package," in beside[1] and "author.tram\n" not in beside[1], (alone, beside))
        T.folders(tmp / "private")
        edit(tmp / "private" / "livery" / "package.json", licence={**lic, "spdx": "LicenseRef-Private", "commercial": False})
        code, said = tool(tmp / "private" / "livery", "--out", tmp / "private.zip")
        check("a personal livery is packed, for the player's own disk", code == 0, said)

        # ---- the published templates, installed as a player does
        with P.bare_page() as (page, serve):
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            check("nothing installed at first", page.evaluate(START) == [])
            for kind in T.KINDS:
                r = page.evaluate(INSTALL, serve((T.OUT / f"{kind}.zip").read_bytes()))
                check(f"the {kind} template installs without a warning", r == [{"id": IDS[kind], "ok": True, "problems": [], "warnings": []}], r)
            page.reload()
            again = page.evaluate(START)
            check("all four there after a reload", sorted(again) == sorted([i, True, []] for i in IDS.values()), again)
            u = page.evaluate(USED)
            check("the tram: 2.5 x 3.05 x 14 m on the rail plane", u["fit"]["size"][0] == 2.5 and u["fit"]["size"][2] == 14 and 3 <= u["fit"]["size"][1] <= 3.3 and abs(u["fit"]["low"]) < 0.001 and u["fit"]["kind"] == "gltf", u["fit"])
            check("the livery's texture and colour on t3h", u["livery"] == IDS["livery"] and u["look"].get("Red_Hull", {}).get("width") == 1024 and u["look"].get("Beige", {}).get("colour") == "e6e4d8", (u["livery"], u["look"]))
            check("the pack's bell, two starts and motor", (u["bell"], u["starts"], u["loops"]) == (0.6, 2, ["motor"]), u)
            check("the fleet's numbers dealt, but for the hole in them", u["fleet"] == IDS["fleet"] and 9101 <= u["dealt"][0] and u["dealt"][1] <= 9120 and not u["dealt"][2], (u["fleet"], u["dealt"]))
            check("all removed", page.evaluate(REMOVE) == 0)

            # ---- what the tool packed: one, and the four as one bundle
            r = page.evaluate(INSTALL, serve(kept))
            check("the packed folder installs", [x["ok"] for x in r] == [True], r)
            page.evaluate(REMOVE)
            r = page.evaluate(INSTALL, serve(P.archive(P.packages(tmp / "templates")[0])))
            check("the four as one bundle", sorted((x["id"], x["ok"]) for x in r) == sorted((i, True) for i in IDS.values()), r)
            check("no error on the page", not errors, errors)
    print(f"{len(fails)} failed" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    sys.exit(main())
