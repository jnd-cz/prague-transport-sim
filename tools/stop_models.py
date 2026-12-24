# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops' furniture of src/stopModels.js drawn alone (#889): contact sheets, a viewer, the parts' sizes.

    python -P -E tools/stop_models.py --out reports/889/sheets            # every sheet as a JPEG
    python -P -E tools/stop_models.py --out reports/889/sheets post small  # these alone
    python -P -E tools/stop_models.py --table                             # the parts' triangles and sizes, a stop's cost
    python -P -E tools/stop_models.py --stops                             # three stops on the city's page, the switch off and on
    python -P -E tools/stop_models.py --stops "Albertov A" --shots        # another, with the arguments for its picture
    python -P -E tools/stop_models.py --serve                             # the viewer page, on a free port

A sheet has a thing from fixed cameras (front, three-quarter, side, back, close, beside a T3 and a person), its far level
and what the game draws in its place without ?gfx=stops. The page is tools/bench/stop_models.js in the bare page of
tools/street_models.py: no line, no city. `--stops` opens the city's page from the cab, BEFORE m short of each stop's post, and
counts what is in view of its furniture and shelters: draw calls and triangles, today's and the models'. Pictures by tools/gpu.py's browser, so run them through tools/heavy.py.
"""
import argparse
import base64
import contextlib
import functools
import http.server
import json
import math
import sys
import threading
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
import street_models  # noqa: E402
import tile_file  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# an island on a wide street, a kerbside stop, a stop with the long shelter
STOPS = ["Kobylisy B", "Královský letohrádek A", "Vozovna Žižkov A"]
BEFORE, ASIDE, EYE = 24, 2.4, 2.3  # m: the camera short of the post, towards the track from it, over the platform

SEEN = """async () => {
  const THREE = await import('three'), T = window.tileObjects, cam = window.review.camera;
  const F = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
  const out = { calls: 0, triangles: 0, materials: new Set(), held: 0 };
  const own = (m) => ['furniture', 'platforms'].includes(m.userData.part) && !m.userData.surface;
  for (const ms of T.held.values()) for (const top of ms) {
    if (!own(top)) continue;
    top.traverse((o) => {
      if (!o.isMesh) return;
      for (let q = o; q !== top.parent; q = q.parent) if (!q.visible) return;
      out.held++;
      if (o.isInstancedMesh ? !o.count : false) return;
      if (o.frustumCulled && !F.intersectsObject(o)) return;
      out.calls++; out.materials.add(o.material.uuid);
      out.triangles += (o.geometry.index ?? o.geometry.attributes.position).count / 3 * (o.count ?? 1);
    });
  }
  const { calls, triangles } = window.review.renderer?.info.render ?? window.renderer.info.render;
  return { ...out, materials: out.materials.size, frame: { calls, triangles } };
}"""


def signs():
    """{"name code": sign} of the tiles' platforms layers."""
    index = json.loads((ROOT / "data/tiles.json").read_text(encoding="utf-8"))
    out = {}
    for t in index["tiles"]:
        if "platforms" in t:
            header, _ = tile_file.read(t["name"], "platforms", str(ROOT))
            out.update({f"{s['name']} {s.get('code') or ''}".strip(): s for s in header.get("signs") or []})
    return out


def view(s):
    """(from, at) as the page's address takes them: from the cab, before the stop, at its post."""
    c, n = math.cos(s["h"]), math.sin(s["h"])
    eye = (s["x"] - BEFORE * c - ASIDE * n, s["y"] - BEFORE * n + ASIDE * c, s["z"] + EYE)
    return ",".join(f"{v:.1f}" for v in eye), ",".join(f"{v:.1f}" for v in (s["x"], s["y"], s["z"] + 1.6))


def at_stops(names, shots):
    known = signs()
    if shots:
        for n in names:
            a, b = view(known[n])
            print(f"--from={a} --at={b}  # {n}", flush=True)
        return
    with sync_playwright() as p:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(street_models.Handler, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser, _ = gpu.launch(p)
        try:
            for n in names:
                a, b = view(known[n])
                for switch in ("", "&gfx=stops"):
                    page = browser.new_context(viewport={"width": 1920, "height": 1080}).new_page()
                    errors, sizes = [], []
                    page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                    page.on("requestfailed", lambda r, errors=errors: errors.append(f"{r.url}: {r.failure}"))
                    page.on("response", lambda r, sizes=sizes: sizes.append(r.url.rsplit("/", 1)[-1].split("?")[0]))
                    page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review&at={b}&from={a}{switch}", timeout=60000)
                    try:
                        page.wait_for_function("() => window.review?.opened", timeout=90000)
                        page.wait_for_function("() => window.tileObjects?.held.size && window.tileObjects.settled", timeout=60000)
                    except PlaywrightTimeout:
                        raise SystemExit(f"{n}{switch}: the page did not open in time; its errors: {errors or 'none'}") from None
                    page.wait_for_timeout(1500)
                    got = page.evaluate(SEEN)
                    got["fetched"] = [f for f in ("ipr-street.glb", "stopModels.js") if f in sizes]
                    print(f"{n:20} {'models' if switch else 'today ':6} {json.dumps(got)}{' ERRORS ' + '; '.join(errors) if errors else ''}", flush=True)
                    page.context.close()
        finally:
            browser.close()
            server.shutdown()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sheets", nargs="*", help="the sheets to draw (all without any)")
    ap.add_argument("--out", type=Path, help="the folder the sheets go to")
    ap.add_argument("--table", action="store_true", help="the parts' triangles and sizes, and a stop's draw calls")
    ap.add_argument("--stops", nargs="*", metavar="STOP", help='what the city\'s page draws at these stops ("name code")')
    ap.add_argument("--shots", action="store_true", help="with --stops: tools/shot.py's arguments for the same view instead")
    ap.add_argument("--serve", action="store_true", help="the viewer, until Ctrl+C")
    args = ap.parse_args()
    if args.serve:
        with street_models.server() as url:
            print(f"{url}?stop_models", flush=True)
            with contextlib.suppress(KeyboardInterrupt):
                threading.Event().wait()
        return
    if args.stops is not None:
        at_stops(args.stops or STOPS, args.shots)
        return
    with sync_playwright() as p, street_models.bench(p, "stop_models") as call:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            for name in call("SHEETS"):
                if not args.sheets or name in args.sheets:
                    data = base64.b64decode(call("sheet", name).split(",", 1)[1])
                    (args.out / f"{name}.jpg").write_bytes(data)
                    print(f"{name}.jpg {len(data) // 1000} kB", flush=True)
        if args.table:
            for key, lv in call("measure").items():
                n, f, g = lv["near"], lv["far"], lv["glass"]
                size = " x ".join(f"{b - a:.3f}" for a, b in zip(n["min"], n["max"]))
                print(f"{key:22} near {n['triangles']:4}{f' + {g['triangles']} glass' if g else '':10} far {f['triangles']:4}  {size} m")
            for kind in ("P.3", "P.7"):
                print(json.dumps(call("stopCost", kind)))


if __name__ == "__main__":
    main()
