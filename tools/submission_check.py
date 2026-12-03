# SPDX-License-Identifier: AGPL-3.0-or-later
"""A submitted package checked as the game checks it, and pictured (#580): tools/submissions.py --check ID.

Usage: python -P -E tools/submissions.py --check ID [--out DIR]

Its pack (pack.zip, or the files at its address, fetched here and kept as pack.zip beside its meta.json so an accepted
one can be hosted) is installed in a fresh headless Chromium through the page's own code (src/packages.js install),
and each vehicle in it is pictured from the fixed views of tools/test_t3simple.py --shots, beside the hybrid
for scale. Writes DIR/report.json (each package's problems, warnings and measures; its version, kind, names, authors and
licence, and the sha256 of its package.json: what --accept pins in the catalogue, #713; the pack's sha256; its images
with their sizes and its sounds with their lengths as the page decodes them, `media`) and DIR/*.png: the vehicles'
views, and textures.png, every image of the pack on one sheet for the reviewer (#713). Exit code 1 when the check
refuses a package. Needs data/line17.json (python -I tools/snapshot.py data-fetch).
"""
import base64
import datetime
import functools
import hashlib
import http.server
import io
import json
import os
import sys
import threading
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
import submissions  # noqa: E402

ADDRESS = "/__submission.zip"   # where the page reads the pack (a route of the test browser, not a file)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def get(url, cap):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "prague-transport-sim review"}), timeout=60) as r:
        data = r.read(cap + 1)
    if len(data) > cap:
        raise SystemExit(f"submission_check: {url} is over the package cap")
    return data


def fetch_pack(url, r):
    """The files at a submission's address as a .zip: the .zip itself, or the package.json and the files it lists."""
    cap = r["caps"]["package"]
    if urllib.parse.urlsplit(url).path.endswith(".zip"):
        return get(url, cap)
    text = get(url, r["caps"]["data"])
    man = json.loads(text)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("package.json", text)
        for f in man.get("files", []):
            path = f.get("path", "")
            if path.startswith("/") or ".." in path.split("/") or "\\" in path:
                continue
            z.writestr(path, get(urllib.parse.urljoin(url, path), cap))
    return buf.getvalue()


def manifests(pack):
    """Each package.json in a pack (.zip bytes) by its package's id: the sha256 of its bytes (it lists every other file's
    sha256: the catalogue's pin, #713), its version, kind, names, authors and licence."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(pack)) as z:
        for name in z.namelist():
            if name != "package.json" and not name.endswith("/package.json"):
                continue
            raw = z.read(name)
            try:
                m = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(m, dict) or not isinstance(m.get("id"), str):
                continue
            lic = m.get("licence") if isinstance(m.get("licence"), dict) else {}
            out[m["id"]] = {"sha256": hashlib.sha256(raw).hexdigest(), "version": m.get("version"), "kind": m.get("kind"),
                            "names": m.get("names") or {}, "authors": lic.get("authors") or [], "licence": lic.get("spdx")}
    return out


INSTALL = r"""async (address) => {
  const p = await import('/src/packages.js');
  const reports = await p.install(await p.fetchEntries(address), 'review');
  return reports.map((r) => ({ id: r.id, ok: r.ok, problems: r.problems || [], warnings: r.warnings || [], fit: r.fit || null,
    kind: p.state.get(r.id)?.manifest?.kind ?? null }));
}"""


# (#713) the pack's images and sounds as the page decodes them: an image's size and a thumbnail (240 px at most a side, a
# data URL), a sound's length in s and channels; one that does not decode, why
MEDIA = r"""async (address) => {
  const p = await import('/src/packages.js'), out = [], IMG = /\.(png|jpe?g|webp)$/i, SND = /\.(ogg|opus|mp3|wav)$/i;
  const url = (blob) => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });
  for (const pkg of p.unpack(await p.fetchEntries(address))) {
    const id = pkg.manifest?.id ?? pkg.root;
    for (const [path, bytes] of pkg.files) {
      if (IMG.test(path)) {
        try {
          const bmp = await createImageBitmap(new Blob([bytes])), k = Math.min(1, 240 / Math.max(bmp.width, bmp.height));
          const c = new OffscreenCanvas(Math.max(1, Math.round(bmp.width * k)), Math.max(1, Math.round(bmp.height * k)));
          c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
          out.push({ pkg: id, path, kind: 'image', w: bmp.width, h: bmp.height, thumb: await url(await c.convertToBlob({ type: 'image/png' })) });
        } catch (e) { out.push({ pkg: id, path, kind: 'image', error: String(e) }); }
      } else if (SND.test(path)) {
        try {
          const a = await new OfflineAudioContext(1, 1, 48000).decodeAudioData(bytes.slice().buffer);
          out.push({ pkg: id, path, kind: 'sound', seconds: +a.duration.toFixed(2), channels: a.numberOfChannels });
        } catch (e) { out.push({ pkg: id, path, kind: 'sound', error: String(e) }); }
      }
    }
  }
  return out;
}"""


def contact_sheet(media, path):
    """The pack's images on one sheet (#713): each thumbnail over a checker (its transparency shows), its package, path
    and size beneath. False without images."""
    from PIL import Image, ImageDraw
    imgs = [m for m in media if m["kind"] == "image" and m.get("thumb")]
    if not imgs:
        return False
    W, H, cols = 256, 284, min(6, len(imgs))
    sheet = Image.new("RGB", (cols * W, -(-len(imgs) // cols) * H), "white")
    d = ImageDraw.Draw(sheet)
    for i, m in enumerate(imgs):
        im = Image.open(io.BytesIO(base64.b64decode(m["thumb"].split(",", 1)[1]))).convert("RGBA")
        x0, y0 = (i % cols) * W + (W - im.width) // 2, (i // cols) * H + 8 + (240 - im.height) // 2
        for cy in range(0, im.height, 12):
            for cx in range(0, im.width, 12):
                d.rectangle([x0 + cx, y0 + cy, x0 + min(im.width, cx + 12) - 1, y0 + min(im.height, cy + 12) - 1],
                            fill=(205, 205, 205) if (cx // 12 + cy // 12) % 2 else (245, 245, 245))
        sheet.paste(im, (x0, y0), im)
        x, y = (i % cols) * W + 6, (i // cols) * H + 252
        d.text((x, y), f"{m['pkg']}/{m['path']}"[-40:], fill="black")
        d.text((x, y + 14), f"{m['w']} x {m['h']} px", fill="black")
    sheet.save(path)
    return True


def run(row, out):
    from playwright.sync_api import sync_playwright
    import gpu
    from test_t3simple import SHOTS, montage
    site, folder, meta, _ = row
    if not os.path.exists(os.path.join(ROOT, "data", "line17.json")):
        raise SystemExit("submission_check: no data/line17.json (python -I tools/snapshot.py data-fetch)")
    r = submissions.rules()
    path = os.path.join(folder, "pack.zip")
    if os.path.isfile(path):
        pack = open(path, "rb").read()
    else:
        pack = fetch_pack(meta["url"], r)
        with open(path, "wb") as f:
            f.write(pack)
    why = submissions.zip_problem(pack, r)
    os.makedirs(out, exist_ok=True)
    report = {"id": meta["id"], "site": site, "submitted": meta.get("packages"), "zip": why, "packages": [],
              "pack": hashlib.sha256(pack).hexdigest(), "checked": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    if not why:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_context(viewport={"width": 1100, "height": 700}).new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.route(f"**{ADDRESS}", lambda route: route.fulfill(status=200, body=pack, content_type="application/zip"))
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=17", timeout=300000)
                page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
                report["packages"] = page.evaluate(INSTALL, ADDRESS)
                found = manifests(pack)
                for x in report["packages"]:
                    x.update({k: v for k, v in found.get(x["id"], {}).items() if k != "kind" or x.get("kind") is None})
                media = page.evaluate(MEDIA, ADDRESS)
                report["media"] = [{k: v for k, v in m.items() if k != "thumb"} for m in media]
                report["textures"] = contact_sheet(media, os.path.join(out, "textures.png"))
                kinds = [x["id"] for x in report["packages"] if x["ok"] and x["kind"] == "vehicle"]
                if kinds:
                    shots = page.evaluate(SHOTS, {"kinds": ["hybrid", *kinds]})
                    import base64
                    for k, v in shots.items():
                        if not k.endswith("-kind"):
                            open(os.path.join(out, f"{k}.png"), "wb").write(base64.b64decode(v.split(",", 1)[1]))
                    montage(out, ["hybrid", *kinds], sorted({k.split("-", 1)[1] for k in shots if k.startswith("hybrid-") and not k.endswith("-kind")}))
                report["errors"] = errors[:5]
                browser.close()
        finally:
            server.shutdown()
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    ok = not why and report["packages"] and all(x["ok"] for x in report["packages"])
    for x in report["packages"]:
        print(f"{x['id']}: {'passes' if x['ok'] else 'refused'}" + "".join(f"\n    {m}" for m in x["problems"] + x["warnings"]))
    for m in report.get("media", []):
        if m["kind"] == "sound":
            print(f"sound {m['pkg']}/{m['path']}: " + (f"{m['seconds']} s, {m['channels']} channel(s)" if "seconds" in m else m.get("error", "")))
        elif m.get("error"):
            print(f"image {m['pkg']}/{m['path']}: {m['error']}")
    if why:
        print(f"{meta['id']}: its zip is refused ({why})")
    print(f"{os.path.relpath(out, ROOT)}: report.json and the pictures (compare-*.png: the hybrid above, for scale"
          + ("; textures.png: its images" if report.get("textures") else "") + ")")
    return 0 if ok else 1
