# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops' shelters and signs on the city's tiles (#1058; src/platforms.js buildShelters and buildStopFurniture
from src/tileObjects.js):
python -P -E tools/test_tile_shelters.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and their feature files, tools/tile_features.py).
The free ride opens at the tile with the most shelters; each shelter record of the tiles the page holds is drawn, once,
where the record is, by its heading, on the ground the build found under it (`gz`), named for its stop, of the model
the build chose (`variant`). And each sign and rule's shelter of the held tiles' platforms layer
(tools/tile_platforms.py furniture) once, where its record is, the sign facing the tram coming, the shelter the track."""
import faulthandler
import json
import math
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import tile_file  # noqa: E402


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


SHELTERS = """async () => {
  const O = window.tileObjects;
  const wait = async (f) => { for (let i = 0; i < 300 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  await wait(() => O && O.held.size && O.settled);
  const out = [];
  for (const m of O.group.children) {
    if (!m.userData.feature) continue;
    const names = [];
    for (const { object } of m.levels) object.traverse((o) => { if (o.name === 'stop-name') names.push(o.name); });
    out.push({ id: m.userData.feature, stop: m.userData.stop, x: m.position.x, y: -m.position.z, z: m.position.y,
      yaw: m.rotation.y, variant: m.name, plates: names.length, part: m.userData.part });
  }
  const things = [];
  for (const m of O.group.children) {
    if (!m.userData.sign && !m.userData.rule) continue;
    things.push({ id: m.userData.stop, kind: m.userData.sign ? 'signs' : 'shelters', x: m.position.x, y: -m.position.z, z: m.position.y,
      yaw: m.rotation.y, part: m.userData.part, model: m.userData.rule || null, known: O.signs.get(m.userData.stop) === m });
  }
  return { held: [...O.held.keys()], shelters: out, things, furniture: O.hasStopFurniture };
}"""


def records(index):
    """{tile key 'e,n': [shelter records]} of the tiles' feature layers."""
    out = {}
    for t in index["tiles"]:
        if "features" not in t:
            continue
        header, _ = tile_file.read(t["name"], "features", serve.ROOT)
        for g in header["groups"]:
            if g["kind"] != "shelter":
                continue
            for i, k in enumerate(g["id"]):
                rec = {c: g[c][i] for c in ("heading", "length", "width", "gz", "name", "variant") if c in g}
                rec.update(id=k, x=g["xy"][2 * i], y=g["xy"][2 * i + 1])
                out.setdefault(f"{t['e']},{t['n']}", []).append(rec)
    return out


def furniture(index):
    """{tile key: {"signs": [...], "shelters": [...]}} of the tiles' platforms layers."""
    out = {}
    for t in index["tiles"]:
        if "platforms" in t:
            header, _ = tile_file.read(t["name"], "platforms", serve.ROOT)
            out[f"{t['e']},{t['n']}"] = {k: header.get(k) or [] for k in ("signs", "shelters")}
    return out


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    path = os.path.join(serve.ROOT, "data", "tiles.json")
    index = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    if not (index.get("layers") or {}).get("features"):
        print("no tiles' feature files in data/tiles.json: python -P -E tools/tile_features.py (skipped)")
        return 0
    recs = records(index)
    key, here = max(recs.items(), key=lambda kv: (sum(1 for r in kv[1] if r.get("name")), kv[0]))
    if not any(r.get("name") for r in here):
        # (tiles built before #1058: the shelters' records carry no stop's name yet)
        print("the tiles' feature files name no shelter's stop: python -P -E tools/tile_features.py, or the next batch (skipped)")
        return 0
    at = next(r for r in here if r.get("name"))
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 900, "height": 600}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&at={at['x']},{at['y']}", timeout=120000)
            page.wait_for_function("() => window.ride && window.tileObjects", timeout=120000)
            r = page.evaluate(SHELTERS)
            browser.close()
    finally:
        server.shutdown()

    def check(ok, what):
        if not ok:
            fails.append(what)
    want = {rec["id"]: rec for k in r["held"] for rec in recs.get(k, ()) if rec.get("variant") not in (None, "none")}
    got = {s["id"]: s for s in r["shelters"]}
    check(key in r["held"], f"the tile {key} with the most shelters not held: {r['held']}")
    check(want and sorted(got) == sorted(want), f"shelters drawn {len(got)}, the held tiles' records {len(want)}: "
                                                f"missing {sorted(set(want) - set(got))[:3]}, more {sorted(set(got) - set(want))[:3]}")
    check(len(r["shelters"]) == len(got), f"{len(r['shelters'])} shelters drawn for {len(got)} records")
    for k, s in got.items():
        w = want.get(k)
        if not w:
            continue
        check(math.hypot(s["x"] - w["x"], s["y"] - w["y"]) < 0.01, f"{k} at {s['x']:.2f}, {s['y']:.2f}, its record {w['x']}, {w['y']}")
        check(w.get("gz") is None or abs(s["z"] - w["gz"]) < 0.005, f"{k} at {s['z']:.3f} m, the ground under it {w.get('gz')}")
        yaw = math.pi - math.radians(w.get("heading") or 0)
        check(abs(math.remainder(s["yaw"] - yaw, 2 * math.pi)) < 1e-3, f"{k} turned {s['yaw']:.3f}, its heading's {yaw:.3f}")
        check(s["stop"] == (w.get("name") or ""), f"{k} named {s['stop']!r}, its stop {w.get('name')!r}")
        check(not w.get("name") or s["plates"] >= 1, f"{k}: no name plate for {w.get('name')!r}")
        check(s["part"] == "furniture", f"{k}: part {s['part']}")
        check(s["variant"] == f"shelter {w['variant']}", f"{k}: drawn as {s['variant']}, the build's model {w['variant']}")
    # the stops' signs and rule's shelters of the platforms layer
    signs = 0
    if (index["layers"].get("platforms") or {}).get("furniture") != 1:
        print("the tiles' platforms layer has no signs: python -P -E tools/tile_platforms.py, or the next batch (not checked)")
    else:
        furn = furniture(index)
        check(r["furniture"], "the page does not read the tiles' signs")
        for kind in ("signs", "shelters"):
            wantf = {x["id"]: x for k in r["held"] for x in furn.get(k, {}).get(kind, ())}
            gotf = [x for x in r["things"] if x["kind"] == kind]
            check(sorted(x["id"] for x in gotf) == sorted(wantf), f"{kind} drawn {len(gotf)}, the held tiles' records {len(wantf)}")
            for x in gotf:
                w = wantf.get(x["id"])
                if not w:
                    continue
                check(math.hypot(x["x"] - w["x"], x["y"] - w["y"]) < 0.01 and abs(x["z"] - w["z"]) < 0.005,
                      f"{kind} {x['id']} at {x['x']:.2f}, {x['y']:.2f}, {x['z']:.2f}, its record {w['x']}, {w['y']}, {w['z']}")
                # (a sign's face, its local +Z, against the way trams run; a shelter's to the track on its left)
                fx, fy = math.sin(x["yaw"]), -math.cos(x["yaw"])
                hx, hy = math.cos(w["h"]), math.sin(w["h"])
                want_face = (-hx, -hy) if kind == "signs" else (-hy, hx)
                check(abs(fx - want_face[0]) < 1e-3 and abs(fy - want_face[1]) < 1e-3, f"{kind} {x['id']} faces {fx:.2f}, {fy:.2f}, not {want_face}")
                check(x["part"] == "platforms", f"{kind} {x['id']}: part {x['part']}")
                check(kind != "signs" or x["known"], f"sign {x['id']} not found by its stop")
                check(kind != "shelters" or x["model"] == w.get("model"), f"shelter {x['id']}: {x['model']}, the record's {w.get('model')}")
            signs += len(gotf) if kind == "signs" else 0
        check(signs > 0, "no sign on the held tiles")
    check(not errors, f"page errors: {errors[:3]}")
    named = sum(1 for s in got.values() if s["stop"])
    print(f"{len(got)} shelters on {len(r['held'])} tiles ({named} named), {signs} signs and "
          f"{sum(1 for x in r['things'] if x['kind'] == 'shelters')} rule's shelters, the start at {at['name']} in tile {key}")
    for f in fails:
        print("FAIL", f)
    print("the tiles' shelters:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
