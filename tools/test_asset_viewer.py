# SPDX-License-Identifier: AGPL-3.0-or-later
"""The asset viewer (#726; asset-viewer.html, src/assetViewer.js): python -P -E tools/test_asset_viewer.py [--shots DIR]

The page on a server of its own, given small models made here byte by byte: a lamp of four boxes whose triangles,
vertices, materials, texture and bounds are known. Checks: the reported numbers, the draw calls against what three.js
draws; no finding for a sound model, and the right one for each fault put into it (the origin off the foot, Z up, other
units, a compression without a loader, a file cut short, a .gltf without its files); the same rules tried on every one of
the game's own models, as they are, laid down and in other units; parts hidden and unlit, by the pixels; the light of day
and night; every model of ours in the list; a signal as the game draws it, against the game's own code, and in its real size; the T3, the staff, the mouse, the drop, the saved picture, both languages, a
phone's width. A file of several models (#1606): scenes, or top nodes that stand apart, each alone with its own numbers and
all of them set out; picked by the list, by a click and by the address; and the game's own furniture pack, every model against
the file's own numbers and the names the game takes it by. A node's name with markup stays text, and nothing leaves the page: every request is a GET with no body for one
of the site's own files by its plain address, or for a three.js file the importmap names, so none has room for a word of a
dropped file; and a word put into the files is in none. Then the viewer alone, as tools/deploy.py --viewer lays it on a host:
in a folder of its own with the files make_dist.viewer_files names, it works with nothing missing. Function only: nothing here is timed (a server without a GPU draws on SwiftShader, tools/gpu.py).
--shots keeps pictures of the page.
"""
import base64
import faulthandler
import json
import re
import struct
import sys
import tempfile
import threading
import zlib
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deploy  # noqa: E402
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MARK = "Zkouska-7319"  # (a word in the files given to the page, looked for in what it asks for)

EVIL = '<img src=x onerror="window.pwned=1">'
WATCH = """window.__csp = [];
document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));"""


def png(w, h):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + bytes([200, 205, 210]) * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def box(x0, x1, y0, y1, z0, z1):
    """A box's 24 corners with their normals and its 12 triangles."""
    lo, hi, at, way, tri = (x0, y0, z0), (x1, y1, z1), [], [], []
    for k in range(3):
        for side in (0, 1):
            a, b, n = (k + 1) % 3, (k + 2) % 3, len(at)
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                p = [0, 0, 0]
                p[k], p[a], p[b] = (lo, hi)[side][k], (lo, hi)[u][a], (lo, hi)[v][b]
                at.append(p)
                way.append([(2 * side - 1) * (j == k) for j in range(3)])
            tri += [n, n + 1, n + 2, n, n + 2, n + 3] if side else [n, n + 2, n + 1, n, n + 3, n + 2]
    return at, way, tri


# the lamp: [node, [(box, material)]]; the head is one node of two materials
LAMP = [["post", [((-0.08, 0.08, 0, 9, -0.08, 0.08), 0)]],
        ["head", [((0, 0.75, 9, 9.15, -0.15, 0.15), 0), ((0.3, 0.7, 8.9, 9, -0.1, 0.1), 1)]],
        [EVIL, [((0.45, 0.55, 8.93, 8.97, -0.05, 0.05), 2)]]]
MATERIALS = [{"name": "paint", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0}},
             {"name": "glass", "alphaMode": "BLEND", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0.3], "metallicFactor": 0}},
             {"name": "bulb", "emissiveFactor": [1, 0.7, 0.3], "pbrMetallicRoughness": {"baseColorFactor": [0, 0, 0, 1], "metallicFactor": 0}}]
WANT = {"triangles": 48, "vertices": 96, "calls": 5, "materials": ["paint", "glass", "bulb"], "nodes": ["post", "head", EVIL]}


def lamp(place=lambda p: p, change=None):
    """(the glTF's JSON, its buffer) of the lamp, each corner moved by `place`, the JSON by `change`."""
    data, views, accessors, nodes, meshes = b"", [], [], [], []

    def view(body):
        nonlocal data
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(body)})
        data += body + b"\0" * (-len(body) % 4)
        return len(views) - 1
    for name, boxes in LAMP:
        prims = []
        for corners, material in boxes:
            at, way, tri = box(*corners)
            at, way = [place(p) for p in at], [place(n) for n in way]
            zero = place([0, 0, 0])  # (a normal is turned, not moved)
            way = [[a - b for a, b in zip(n, zero)] for n in way]
            way = [[a / sum(b * b for b in n) ** 0.5 for a in n] for n in way]
            first = len(accessors)
            for rows in (at, way):
                accessors.append({"bufferView": view(b"".join(struct.pack("<3f", *r) for r in rows)), "componentType": 5126, "count": len(rows), "type": "VEC3",
                                  "min": [min(c) for c in zip(*rows)], "max": [max(c) for c in zip(*rows)]})
            accessors.append({"bufferView": view(b"".join(struct.pack("<2f", 0, 0) for _ in at)), "componentType": 5126, "count": len(at), "type": "VEC2"})
            accessors.append({"bufferView": view(struct.pack(f"<{len(tri)}H", *tri)), "componentType": 5123, "count": len(tri), "type": "SCALAR"})
            prims.append({"attributes": {"POSITION": first, "NORMAL": first + 1, "TEXCOORD_0": first + 2}, "indices": first + 3, "material": material})
        nodes.append({"name": name, "mesh": len(meshes)})
        meshes.append({"primitives": prims})
    image = view(png(8, 4))
    out = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
           "materials": json.loads(json.dumps(MATERIALS)), "textures": [{"source": 0}], "images": [{"name": "steel", "bufferView": image, "mimeType": "image/png"}],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(data)}]}
    if change:
        change(out)
    return out, data


def glb(place=lambda p: p, change=None):
    j, data = lamp(place, change)
    text = json.dumps(j).encode()
    text += b" " * (-len(text) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(data)) + struct.pack("<II", len(text), 0x4E4F534A) + text
            + struct.pack("<II", len(data), 0x004E4942) + data)


def needs(*required, used=()):
    def change(j):
        j.update(extensionsUsed=[*required, *used], extensionsRequired=list(required))
        if "KHR_texture_basisu" in used:
            j["textures"][0]["extensions"] = {"KHR_texture_basisu": {"source": 0}}
    return change


def light(j):
    j.update(extensionsUsed=["KHR_lights_punctual"], extensions={"KHR_lights_punctual": {"lights": [{"type": "point", "intensity": 500}]}})
    j["nodes"].append({"name": "Light", "extensions": {"KHR_lights_punctual": {"light": 0}}})
    j["scenes"][0]["nodes"].append(3)


def glassy(j):
    j.update(extensionsUsed=["KHR_materials_transmission"])
    j["materials"][1].update(alphaMode="OPAQUE", extensions={"KHR_materials_transmission": {"transmissionFactor": 0.9}})


def moved(x=0, y=0, z=0, by=1):
    return lambda p: [(a + b) * by for a, b in zip(p, (x, y, z))]


# a fault, the file that has it, the findings wanted: [code, {fact: value}]
FAULTS = [
    ("the origin in the middle", glb(moved(y=-4.5)), [["sunk", {"m": 4.5}]]),
    ("hanging over the street", glb(moved(y=0.4)), [["floating", {"m": 0.4}]]),
    ("the origin beside the foot", glb(moved(x=1.2)), [["aside", {"m": 1.2}]]),
    ("8 mm under the street", glb(moved(y=-0.008)), []),
    ("2 cm under the street", glb(moved(y=-0.02)), [["post", {"m": 0.02}]]),  # (told, and nothing to mend: NOTES)
    ("a post 25 cm into the paving", glb(moved(y=-0.25)), [["post", {"m": 0.25, "most": 0.251}]]),
    ("a post 27 cm into the paving", glb(moved(y=-0.27)), [["sunk", {"m": 0.27}]]),
    # (0.46 m high: a fifth of it is 0.0915 m)
    ("a small one, 8 cm into the paving", glb(lambda p: [p[0] * 0.05, p[1] * 0.05 - 0.08, p[2] * 0.05]), [["post", {"m": 0.08}]]),
    ("a small one, 11 cm into the paving", glb(lambda p: [p[0] * 0.05, p[1] * 0.05 - 0.11, p[2] * 0.05]), [["sunk", {"m": 0.11}]]),
    ("Z up", glb(lambda p: [p[0], -p[2], p[1]]), [["lying", {"axis": "Z", "long": 9.15}]]),
    ("Z up, turned the other way", glb(lambda p: [p[0], p[2], -p[1]]), [["lying", {"axis": "Z", "long": 9.15}]]),
    ("centimetres", glb(moved(by=100)), [["largeUnits", {"unit": "cm", "by": 100, "m": 915}]]),
    ("millimetres", glb(moved(by=1000)), [["largeUnits", {"unit": "mm", "by": 1000}]]),
    ("a hundredth", glb(moved(by=0.01)), [["smallUnits", {"by": 100, "m": 0.0915}]]),
    ("Draco", glb(change=needs("KHR_draco_mesh_compression")), [["packed", {"what": ["Draco"]}]]),
    ("Draco, not required", glb(change=needs(used=["KHR_draco_mesh_compression"])), [["packed", {"what": ["Draco"]}]]),
    ("meshopt", glb(change=needs("EXT_meshopt_compression", "KHR_mesh_quantization")), [["packed", {"what": ["meshopt"]}]]),
    ("KTX2 textures", glb(change=needs("KHR_texture_basisu")), [["packed", {"what": ["KTX2"]}]]),
    ("KTX2 textures with a plain copy", glb(change=needs(used=["KHR_texture_basisu"])), [["packedCopy", {"what": ["KTX2"]}]]),
    ("an unknown extension", glb(change=needs("ACME_fur")), [["unknown", {"what": ["ACME_fur"]}]]),
    ("a light in the file", glb(change=light), [["lights", {"n": 1}]]),
    ("glass by transmission", glb(change=glassy), [["transmission", {"what": ["glass"]}]]),
    ("two scenes of the same nodes", glb(change=lambda j: j["scenes"].append({"nodes": [0, 1]})), []),  # (a pack: below)
    ("cut short", glb()[:-200], [["cut", {}]]),
    ("not a model", b"hello", [["notGltf", {}]]),
    ("version 1", glb(change=lambda j: j["asset"].update(version="1.0")), [["old", {}]]),
    ("no mesh", glb(change=lambda j: j["scenes"][0].update(nodes=[])), [["empty", {}]]),
]

# Files of several models (#1606). In scenes: one top node, one of two materials, two nodes that other scenes have too under a
# name of the scene's own, a name with markup, a scene with nothing in it. In one scene: two nodes 5 m apart
SCENES = glb(change=lambda j: j.update(scenes=[{"nodes": [0]}, {"nodes": [1]}, {"name": "both", "nodes": [0, 1]}, {"nodes": [2]}, {"nodes": []}]))
SCENES_WANT = [("post", 12, 1, [0.16, 9, 0.16], ["paint"], ["steel"], ["post"]), ("head", 24, 3, [0.75, 0.25, 0.3], ["paint", "glass"], ["steel"], ["head"]),
               ("both", 36, 4, [0.83, 9.15, 0.3], ["paint", "glass"], ["steel"], ["post", "head"]), (EVIL, 12, 1, [0.1, 0.04, 0.1], ["bulb"], [], [EVIL])]
APART = glb(change=lambda j: (j["scenes"][0].update(nodes=[0, 1]), j["nodes"][1].update(translation=[5, 0, 0])))
OUR_PACK = "assets/furniture/ipr-street.glb"
PICK = "(k) => { window.assetViewer.pick(k); window.assetViewer.draw(); return window.assetViewer.facts(); }"
# where on the page the middle of the k-th model of a pack set out is drawn
WHERE = """(k) => { const v = window.assetViewer; v.draw(); const root = v.right.children[0].children[k], m = new v.THREE.Box3().setFromObject(root).getCenter(new v.THREE.Vector3()).project(v.camera), r = document.getElementById('gl').getBoundingClientRect();
  return [r.left + (m.x + 1) / 2 * r.width, r.top + (1 - m.y) / 2 * r.height]; }"""


def by_hand(path):
    """{the name of each scene's top node: (triangles, [width, height, depth])} of a GLB, by its JSON alone (no node of it is moved)."""
    data = Path(path).read_bytes()
    j, out = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]]), {}

    def under(i):
        return [i, *(k for c in j["nodes"][i].get("children", ()) for k in under(c))]
    for s in j["scenes"]:
        prims = [p for r in s["nodes"] for i in under(r) if "mesh" in j["nodes"][i] for p in j["meshes"][j["nodes"][i]["mesh"]]["primitives"]]
        at = [j["accessors"][p["attributes"]["POSITION"]] for p in prims]
        low, high = [min(c) for c in zip(*(a["min"] for a in at))], [max(c) for c in zip(*(a["max"] for a in at))]
        out[j["nodes"][s["nodes"][0]]["name"]] = (sum(j["accessors"][p["indices"]]["count"] // 3 for p in prims), [b - a for a, b in zip(low, high)])
    return out


NOTES = {"post"}

# The rules on every one of the game's own models: as it is, laid down (Z up), in centimetres, millimetres and at a
# hundredth. A lamp's part is taken alone; what stands on a mast (HEADS), hangs on a wall or on a wire has no foot of its own
RULES = """async () => {
  const THREE = window.assetViewer.THREE, { OURS, build, sizesOf } = await import('/src/assetOurs.js'), { measure, oddities } = await import('/src/assetReport.js');
  const { HEADS, lampPart, lampMaterial } = await import('/src/lampModels.js'), out = [];
  for (const [kind, keys] of Object.entries(OURS)) for (const key of keys) for (const size of sizesOf(kind, key).length ? sizesOf(kind, key) : ['']) {
    if (HEADS.includes(key) || key === 'rosette' || key === 'span') continue;
    const make = async () => (kind === 'lamp' ? new THREE.Mesh(lampPart(key), lampMaterial()) : (await build(kind, key, window.assetViewer.field, size)).group);
    const codes = async (change) => {
      const o = await make(), scene = new THREE.Group(), g = new THREE.Group(); g.add(o); scene.add(g); change(g);
      const r = await measure({ scene, parser: { associations: new Map(), extensions: {}, plugins: {} } }, {}), plain = new THREE.Box3().setFromObject(o);
      return oddities(r, Math.max(...plain.getSize(new THREE.Vector3()).toArray()) / (g.scale.x || 1)).filter((f) => f.level !== 'note').map((f) => (f.by ? `${f.code} ${f.by}` : f.code)).join();
    };
    out.push([`${kind}.${key} ${size}`.trim(), await codes(() => {}), await codes((g) => { g.rotation.x = Math.PI / 2; }), await codes((g) => { g.rotation.x = -Math.PI / 2; }),
      await codes((g) => g.scale.setScalar(100)), await codes((g) => g.scale.setScalar(1000)), await codes((g) => g.scale.setScalar(0.01))]);
  }
  return out;
}"""
RULES_WANT = ["", "lying", "lying", "largeUnits 100", "largeUnits 1000", "smallUnits 100"]
# our signals in the sizes they have: how wide, and whether each of a signal's aspects gives a picture of its own
SIZES = """async () => {
  const v = window.assetViewer, $ = (id) => document.getElementById(id), out = {}, W = 1000, px = new Uint8Array(4 * W * W), words = new Uint32Array(px.buffer), target = new v.THREE.WebGLRenderTarget(W, W);
  const picture = () => { const eye = v.camera.clone(), b = new v.THREE.Box3().setFromObject(v.left), m = b.getCenter(new v.THREE.Vector3()), far = 12; eye.aspect = 1; eye.fov = 2 * Math.atan((b.max.y - b.min.y) / 2 / far) * 180 / Math.PI; eye.position.set(m.x, m.y, far); eye.lookAt(m.x, m.y, 0); eye.updateProjectionMatrix(); eye.updateMatrixWorld();
    v.renderer.setRenderTarget(target); v.renderer.render(v.scene, eye); v.renderer.readRenderTargetPixels(target, 0, 0, W, W, px); v.renderer.setRenderTarget(null); return words.reduce((h, x) => Math.imul(h ^ x, 16777619), 0); }; // (fine enough for the call signal's LEDs on a mast)
  for (const o of $('ours').querySelectorAll('[data-kind=signal] option')) {
    $('ours').value = o.value; await $('ours').onchange();
    const one = out[o.value.slice(7)] = { fixed: $('size').disabled, first: v.facts().ours.shown };
    for (const size of $('size').disabled ? ['real'] : ['game', 'real']) {
      if (!$('size').disabled) { $('size').value = size; await $('size').onchange(); }
      const f = v.facts().ours, seen = new Set(), n = $('aspect').options.length;
      for (let i = 0; i < n; i++) { $('aspect').value = i; $('aspect').onchange(); seen.add(picture()); }
      one[size] = { shown: f.shown, wide: f.size[0], widths: f.widths, aspects: n, pictures: seen.size, help: $('sizeHelp').textContent, head: $('report').rows[0].cells[1].textContent, beside: $('summaryText').value.split('\\n')[1] };
    }
    if (!$('size').disabled) { $('size').value = 'game'; await $('size').onchange(); }
  }
  return out;
}"""
# the heads the city stands, by the game's own code: how wide each is (its boards and boxes, and its own scale)
CITY = """async () => {
  const { THREE } = window.assetViewer, { makeTramSignal } = await import('/src/models.js'), { StreetLights } = await import('/src/streetLights.js'), { DIM } = await import('/src/signalModels.js');
  const wide = (o) => new THREE.Box3().setFromObject(o).getSize(new THREE.Vector3()).x, street = (kind) => { const L = new StreetLights([{ x: 0, z: 0, h: 0, face: 0 }], kind); L.near(0, 0); L.solid.computeBoundingBox(); return L.solid.boundingBox.getSize(new THREE.Vector3()).x; };
  return { game: { tram: wide(makeTramSignal({ whole: true })), distant: wide(makeTramSignal({ distant: true, whole: true })), car: street('car'), walk: street('walk') }, real: { new: DIM.boardNew[0], old: DIM.boardOld[0], car: DIM.car200.w } };
}"""

OPEN = """async ([files]) => { const v = window.assetViewer;
  await v.open(files.map(([name, b64]) => new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], name))); return v.facts(); }"""
# what three.js draws of the model alone
DRAWN = """() => { const v = window.assetViewer, was = v.scene.children.map((o) => o.visible);
  for (const o of v.scene.children) o.visible = o === v.right; v.renderer.render(v.scene, v.camera);
  const { calls, triangles } = v.renderer.info.render; v.scene.children.forEach((o, i) => { o.visible = was[i]; }); return { calls, triangles }; }"""
# the colour of the pixel where a point of the model is drawn, seen from below at 2 m
PIXEL = """([x, y, z]) => { const v = window.assetViewer, p = new v.THREE.Vector3(x + v.right.position.x, y, z), e = v.eye;
  e.at.copy(p); e.far = 2; e.round = 0.3; e.up = -0.6; v.draw();
  const gl = v.renderer.getContext(), px = new Uint8Array(4), q = p.project(v.camera);
  gl.readPixels(Math.floor((q.x + 1) / 2 * gl.drawingBufferWidth), Math.floor((q.y + 1) / 2 * gl.drawingBufferHeight), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return [...px].slice(0, 3); }"""
DROP = """([name, b64]) => { const t = new DataTransfer(); t.items.add(new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], name));
  dispatchEvent(new DragEvent('dragenter', { dataTransfer: t })); const over = !document.getElementById('drop').classList.contains('hidden');
  dispatchEvent(new DragEvent('drop', { dataTransfer: t, cancelable: true })); return over; }"""


FOOT = "() => ['licence', 'source', 'game'].map((id) => document.getElementById(id).getAttribute('href'))"
REPO_URL = f"https://github.com/{deploy.REPO}"
FOLDER = """([name, files]) => window.assetViewer.openFolder(name, files.map(([path, b]) => ({ path, file: new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], path) })))"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


# the page as it stands, for a browser that is only to lay it out: no script, so no WebGL is needed
STILL = """() => { const d = document.documentElement.cloneNode(true), texts = document.querySelectorAll('textarea');
  d.querySelectorAll('textarea').forEach((t, i) => { t.textContent = texts[i].value; });
  for (const e of d.querySelectorAll('script, link, meta[http-equiv]')) e.remove();
  return '<!doctype html>' + d.outerHTML; }"""
NARROW = "() => document.documentElement.scrollWidth <= innerWidth && document.getElementById('side').scrollWidth <= innerWidth"
PHONE = {"width": 390, "height": 844}


def narrow_in_firefox(p, html):
    """Whether the page (STILL) stays within a phone's width in Firefox too: it adds the side's padding to what sticks out of
    its content (a field's margins), Chromium does not. None without a Firefox (python -m playwright install firefox)."""
    try:
        browser = gpu.in_english(p.firefox.launch(headless=True))
    except Exception as e:
        print(f"(the phone's width in Firefox skipped: {str(e).splitlines()[0]})")
        return None
    page = browser.new_page(viewport=PHONE)
    page.set_content(html)
    got = page.evaluate(NARROW)
    browser.close()
    return got


def b64(data):
    return base64.b64encode(data).decode()


def ask(r):
    """A request as `strays` reads it."""
    return r.method, r.url, r.post_data


def strays(asked, origin, own, more=()):
    """The requests [(method, address, body)] with room for something of the visitor's: all but a GET without a body for a
    file under `own`, for `more` or for a three.js file the importmap names, each by its plain address, and what stays in the
    page (blob:, data:)."""
    three = json.loads(re.search(r'<script type="importmap">(.*?)</script>', (ROOT / "asset-viewer.html").read_text(encoding="utf-8"), re.S)[1])["integrity"]

    def known(url):
        rel = url[len(origin) + 1:] if url.startswith(origin + "/") else ""
        return url in three or rel in more or re.fullmatch(r"[\w./-]+", rel) and ".." not in rel and (own / rel).is_file()
    return [(m, u, b) for m, u, b in asked if not u.startswith(("blob:", "data:")) and (m != "GET" or b or not known(u))]


def carrying(asked):
    """The requests in which MARK is, plain or in base64."""
    marks = [MARK, *(b64(b" " * k + MARK.encode())[4 * (k > 0):-4] for k in range(3))]
    return [(m, u) for m, u, b in asked if not u.startswith("blob:") and any(x in unquote(u) or x in (b or "") for x in marks)]


def on_a_site(folder):
    """A server of this machine for `folder`, and its address."""
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=str(folder), **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def near(a, b, slack=0.006):
    return abs(a - b) <= slack * max(1, abs(b))


def main():
    faulthandler.dump_traceback_later(600, exit=True)  # (page.evaluate has no time limit)
    shots = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
    server, origin = on_a_site(serve.ROOT)
    fails = []

    def check(what, ok, got=""):
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": {got}"))
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser, renderer = gpu.launch(p, quiet=True)
        print(f"drawn on {renderer}")
        page = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-GB", accept_downloads=True).new_page()
        page.set_default_timeout(120_000)
        errors, asked = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: asked.append(ask(r)))
        page.add_init_script(WATCH)
        page.goto(origin + "/asset-viewer.html")
        page.wait_for_function("() => window.assetViewer")

        def give(*files):
            return page.evaluate(OPEN, [[[n, b64(d)] for n, d in files]])

        def codes(facts):
            return [f["code"] for f in facts["findings"]]

        def clock(minutes):
            page.evaluate("(m) => { const t = document.getElementById('time'); t.value = m; t.dispatchEvent(new Event('input')); window.assetViewer.draw(); }", minutes)
            return page.evaluate("() => window.assetViewer.facts().light")

        def shot(name, **how):
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                page.evaluate("() => window.assetViewer.draw()")
                page.screenshot(path=str(shots / f"{name}.png"), **how)

        # ---- a sound model: its numbers, by the report and on the page
        text = "() => document.getElementById('summaryText').value"
        check("no summary and nothing to copy before a model", page.evaluate(text) == "" and page.is_disabled("#copy"))
        good = glb()
        f = give(("my lamp.glb", good))
        m = f["model"]
        for k, want in WANT.items():
            check(f"{k}: {want if k != 'nodes' else len(want)}", m[k] == want, m[k])
        check("its texture: 8 x 4 px, a PNG, its bytes", [(t["name"], t["width"], t["height"], t["type"], t["bytes"]) for t in m["textures"]] == [("steel", 8, 4, "png", len(png(8, 4)))], m["textures"])
        check("its bounds in metres", all(near(a, b) for a, b in zip(m["min"] + m["max"], [-0.08, 0, -0.15, 0.75, 9.15, 0.15])), (m["min"], m["max"]))
        check("the file's size", m["bytes"] == len(good), m["bytes"])
        check("nothing odd", f["findings"] == [] and page.inner_text("#warnings") == "The model is in order: nothing odd was found.", f["findings"])
        told = page.evaluate(text)
        check("the summary to hand on: the file, what to fix, the numbers of both, what the game expects",
              all(w in told for w in ("my lamp.glb", "\n\nThe model is in order: nothing odd was found.\n\n", "- Triangles: ", " → ", "the origin at the foot")) and "To fix" not in told and "{" not in told and "undefined" not in told and not page.is_disabled("#copy"), told)
        page.click("#copy")
        page.wait_for_function("() => document.getElementById('copied').textContent")
        check("the copy says how it went", page.inner_text("#copied") in ("Copied.", "Copying failed: select the text and copy it by hand."), page.inner_text("#copied"))
        drawn = page.evaluate(DRAWN)
        # (the glass is drawn from both sides, its 12 triangles twice)
        check("three.js draws it with as many calls", drawn == {"calls": 5, "triangles": 60}, drawn)
        table = page.inner_text("#report")
        check("the table says so", all(s in table for s in ("48", "96", "0.83 × 9.15 × 0.30 m", "steel: 8 × 4, png", "my lamp.glb")), table)
        check("a name with markup stays text", page.evaluate("() => window.pwned") is None and page.locator("#side img").count() == 0 and EVIL in page.inner_text("#parts"))
        shot("lamp")

        # ---- the staff, ours beside it at one scale
        staff = page.evaluate("() => window.assetViewer.scene.getObjectByName('staff').children.map((m) => { m.geometry.computeBoundingBox(); const b = m.geometry.boundingBox; return [b.min.y, b.max.y].map((v) => +v.toFixed(3)); })")
        check("the staff: 1.8 m in bands of 0.5 m", staff == [[0, 0.5], [0.5, 1], [1, 1.5], [1.5, 1.8]], staff)
        scale = page.evaluate("() => { const v = window.assetViewer; return [v.left, v.right].map((g) => g.getWorldScale(new v.THREE.Vector3()).toArray()); }")
        check("both at the scale of their files", scale == [[1, 1, 1], [1, 1, 1]], scale)

        # ---- parts hidden and unlit
        bulb, lens, post = [0.5, 8.93, 0], [0.5, 8.9, 0], [0.02, 4, 0.08]

        def alike(a, b):
            return max(abs(x - y) for x, y in zip(a, b)) <= 3

        def tick(name, column, on):
            page.locator("#parts tr", has_text=name).locator("input").nth(column).set_checked(on)

        clock(23 * 60)
        dark = page.evaluate(PIXEL, lens)
        tick("glass", 1, False)
        unlit = page.evaluate(PIXEL, lens)
        check("at night the glass unlit is brighter than lit", sum(unlit) > sum(dark) + 30, (dark, unlit))
        tick("glass", 1, True)
        check("and as before when lit again", page.evaluate(PIXEL, lens) == dark)
        tick(EVIL, 0, False)
        check("a node hidden is not drawn", page.evaluate(DRAWN) == {"calls": 4, "triangles": 48} and not alike(page.evaluate(PIXEL, lens), dark), page.evaluate(DRAWN))
        tick(EVIL, 0, True)
        tick("glass", 0, False)
        check("a material hidden, the rest of its node drawn", page.evaluate(DRAWN) == {"calls": 3, "triangles": 36}, page.evaluate(DRAWN))
        # (without the glass before it: a bulb and the post, each by day and by night)
        for part, at in (("bulb", bulb), ("paint", post)):
            pair = {}
            for lit in (True, False):
                tick(part, 1, lit)
                pair[lit] = [(clock(h * 60), page.evaluate(PIXEL, at))[1] for h in (12, 23)]
            check(f"{part}: unlit the same by day and by night", alike(*pair[False]), pair)
            if part == "paint":
                check("paint: lit it follows the hour", not alike(*pair[True]) and not alike(pair[True][1], pair[False][1]), pair)
            tick(part, 1, True)
        tick("glass", 0, True)
        page.click("#reset")
        shot("night")

        # ---- the light of the hour
        ground = "() => { const v = window.assetViewer; return v.scene.children.find((o) => o.isHemisphereLight).intensity; }"
        night, low = clock(23 * 60), page.evaluate(ground)
        day, high = clock(12 * 60), page.evaluate(ground)
        dusk = clock(18 * 60 + 15)
        check("noon: the full day's light, the lamps off", day["height"] > 35 and day["lamps"] == 0 and high == 1.6, (day, high))
        check("23:00: the sun down, the lamps on, the sky's light a quarter", night["height"] < -30 and night["lamps"] == 1 and near(low, 0.4), (night, low))
        check("18:15: the sun at the horizon", -2 < dusk["height"] < 1, dusk)
        check("the page says it", "18:15" in page.inner_text("#light"), page.inner_text("#light"))
        clock(12 * 60)

        # ---- a fault each
        for name, data, want in FAULTS:
            got = give((f"{name}.glb", data))["findings"]
            ok = [g["code"] for g in got] == [c for c, _ in want] and all(near(g[k], v) if isinstance(v, float) else g[k] == v for g, (_, facts) in zip(got, want) for k, v in facts.items())
            check(f"{name}: {', '.join(c for c, _ in want) or 'nothing'}", ok, got)
            said = page.inner_text("#warnings")
            check("  in words", bool(said) and "{" not in said and "undefined" not in said and not re.search(r"\bw\.\w", said), said)
            told = page.evaluate(text)
            fix = [c for c, _ in want if c not in NOTES]
            fine, *notes = said.splitlines() if not fix else ["To fix:", *said.splitlines()]
            check("  and in the summary", "\n\n" + "\n".join([fine, *(f"- {line}" for line in notes)]) + "\n\n" in told and ("To fix" in told) == bool(fix) and (page.locator("#warnings li.bad").count() > 0) == bool(fix), told)
        give(("a light.glb", glb(change=light)))
        lit = page.evaluate("() => { let n = 0; window.assetViewer.scene.traverse((o) => { n += !!o.isLight; }); return n; }")
        check("a file's light does not light the street", lit == 2, lit)
        gone = give(("Draco.glb", next(d for n, d, _ in FAULTS if n == "Draco")))
        check("a file that cannot be read leaves no model behind", gone["model"] is None and "not read" in page.inner_text("#report") and page.evaluate(DRAWN)["calls"] == 0, gone["model"])
        check("its summary names the file and why", "Draco.glb" in page.evaluate(text) and page.inner_text("#warnings") in page.evaluate(text), page.evaluate(text))

        # ---- a .gltf and its files; what it names is never fetched
        j, data = lamp(change=lambda j: (j["buffers"][0].update(uri="parts/lamp%20one.bin"), j["images"].__setitem__(0, {"uri": "steel.png"})))
        gltf = json.dumps(j).encode()
        f = give(("lamp.gltf", gltf), ("lamp one.bin", data), ("steel.png", png(8, 4)))
        check("a .gltf with its files", f["findings"] == [] and f["model"]["triangles"] == 48 and f["model"]["textures"][0]["width"] == 8, f)
        f = give(("lamp.gltf", gltf), ("lamp one.bin", data))
        check("without its texture: shown, and said", codes(f) == ["pictureMissing"] and f["findings"][0]["files"] == ["steel.png"] and f["model"]["triangles"] == 48, f["findings"])
        f = give(("lamp.gltf", gltf))
        check("without its buffer: what is missing", codes(f) == ["missing"] and "lamp one.bin" in f["findings"][0]["files"], f["findings"])
        j["buffers"][0]["uri"], j["images"][0]["uri"] = "https://example.invalid/lamp.bin", "https://example.invalid/steel.png"
        check("an address in a .gltf is a file that is missing", codes(give(("far.gltf", json.dumps(j).encode()))) == ["missing"])
        f = give(("far.gltf", json.dumps(j).encode()), ("lamp.bin", data))
        check("and is taken from the files given alone", codes(f) == ["pictureMissing"], f["findings"])
        check("no model among the files", codes(give(("notes.txt", b"x"))) == ["noModel"])

        # ---- a file of several models: each alone, and all of them set out
        def hash_():
            return page.evaluate("() => decodeURIComponent(location.hash)")

        f = give(("lamp.glb", good))
        kept = page.evaluate("() => { window.assetViewer.draw(); return window.assetViewer.renderer.info.memory.geometries; }")
        check("one model: no list, nothing in the address", f["model"]["many"] is None and page.locator("#modelsBox.hidden").count() == 1 and hash_() == "", (f["model"]["many"], hash_()))
        f = give(("pack.glb", SCENES))
        many = f["model"]["many"]
        check("a pack of scenes: its models by name, the empty one left out, all of them shown", many["set"] and many["k"] is None and [m["name"] for m in many["models"]] == [w[0] for w in SCENES_WANT], many)
        check("  as many triangles and calls as three.js draws", (f["model"]["triangles"], f["model"]["calls"]) == (84, 9) and page.evaluate(DRAWN) == {"calls": 9, "triangles": 108}, (f["model"], page.evaluate(DRAWN)))
        check("  no size of its own", re.search(r"depth\s+\S.* m\s+–", page.inner_text("#report")) is not None, page.inner_text("#report"))
        check("  what is odd, model by model", ["head", EVIL] == sorted({g["of"] for g in f["findings"]}, key=len) and "head: The origin is not at the foot" in page.inner_text("#warnings") and page.evaluate("() => window.pwned") is None, page.inner_text("#warnings"))
        for k, (name, triangles, calls, size, materials, textures, nodes) in enumerate(SCENES_WANT):
            f = page.evaluate(PICK, k)
            m = f["model"]
            got = (m["triangles"], m["calls"], m["materials"], [t["name"] for t in m["textures"]], m["nodes"])
            check(f"  {name} alone: its own numbers", m["many"]["k"] == k and got == (triangles, calls, materials, textures, nodes) and all(near(b - a, s) for a, b, s in zip(m["min"], m["max"], size)), (got, m["min"], m["max"]))
            check("    drawn alone, and named by the page and the address", page.evaluate(DRAWN)["calls"] == calls and f"pack.glb, {name}" in page.inner_text("#report") and f"pack.glb, {name}" in page.evaluate(text) and hash_() == f"#model={name}".replace(" ", "+"), (page.evaluate(DRAWN), hash_()))
        page.evaluate(PICK, 1)
        tick("glass", 0, False)
        check("  a part hidden in one", page.evaluate(DRAWN)["calls"] == 1)
        page.select_option("#models", "all")
        check("  is there again in all of them", page.evaluate(DRAWN) == {"calls": 9, "triangles": 108} and hash_() == "", (page.evaluate(DRAWN), hash_()))
        f = give(("lamp.glb", good))
        now = page.evaluate("() => { window.assetViewer.draw(); return window.assetViewer.renderer.info.memory.geometries; }")
        check("  nothing of it kept on the graphics card", now == kept, (kept, now))
        f = give(("apart.glb", APART))
        many = f["model"]["many"]
        check("two top nodes 5 m apart: two models, shown as the file has them", many and not many["set"] and [m["name"] for m in many["models"]] == ["post", "head"] and near(f["model"]["max"][0], 5.75), f["model"])
        alone_ = page.evaluate(PICK, 1)["model"]
        check("  one of them alone at its own origin", near(alone_["min"][0], 0) and near(alone_["max"][0], 0.75), (alone_["min"], alone_["max"]))
        check("  and back in its place", near(page.evaluate(PICK, None)["model"]["max"][0], 5.75))

        # ---- the game's own pack, by the button and by a link
        page.click("#ourPack")
        page.wait_for_function("() => window.assetViewer.facts().model?.many?.models.length > 50")
        hand, m = by_hand(ROOT / OUR_PACK), page.evaluate("() => window.assetViewer.facts().model")
        got = {x["name"]: (x["triangles"], x["size"]) for x in m["many"]["models"]}
        poor = [n for n, (t, size) in hand.items() if n not in got or got[n][0] != t or not all(near(a, b) for a, b in zip(got[n][1], size))]
        check(f"the furniture pack: {len(hand)} models, each with the triangles and the size its file gives", len(hand) == 57 and set(got) == set(hand) and not poor, poor)
        taken = page.evaluate("async () => { const { loadFurniturePack } = await import('/src/furniture.js'); return [...(await loadFurniturePack()).keys()]; }")
        check("  by the names the game takes them by", sorted(taken) == sorted(got), set(taken) ^ set(got))
        check("  with IPR's credit, and no advice on our own models", "© IPR Praha" in page.inner_text("#credit") and page.evaluate("() => window.assetViewer.facts().findings") == [], page.inner_text("#credit"))
        guest = give(("bins.glb", (ROOT / OUR_PACK).read_bytes()))["findings"]
        check("  as a visitor's file it gets the advice, but none on its posts, up to 0.20 m into the paving", {f["code"] for f in guest} == {"aside"} and {f["of"].split("--")[0] for f in guest} == {"bin-small-canopied"}, guest)
        page.click("#ourPack")
        page.wait_for_function("() => window.assetViewer.facts().model?.file === 'ipr-street.glb'")
        check("  the levels of a kind under its name", page.evaluate("() => [...document.querySelectorAll('#models optgroup')].map((g) => g.children.length)") == [3] * 19)
        shot("pack")
        k = next(i for i, x in enumerate(m["many"]["models"]) if x["name"] == "bin-recycling--middle")
        x, y = page.evaluate(WHERE, k)
        page.mouse.move(x, y)
        check("  the pointer says which it is over", page.get_attribute("#gl", "title") == "bin-recycling--middle", page.get_attribute("#gl", "title"))
        page.mouse.down()
        page.mouse.move(x + 40, y)
        page.mouse.up()
        check("  a drag picks none", page.evaluate("() => window.assetViewer.facts().model.many.k") is None)
        x, y = page.evaluate(WHERE, k)
        page.mouse.click(x, y)
        check("  a click picks it", page.evaluate("() => window.assetViewer.facts().model.many.k") == k and page.input_value("#models") == str(k) and hash_() == "#pack=ipr-street&model=bin-recycling--middle", hash_())
        k = next(i for i, x in enumerate(m["many"]["models"]) if x["name"] == "railing-tubular-bars--near")
        deep = page.evaluate(PICK, k)["findings"]
        check("  one of ours says how much of it is in the paving", [f["code"] for f in deep] == ["post"] and near(deep[0]["m"], 0.2) and "0.20 m of the model is under the street" in page.inner_text("#warnings") and page.locator("#warnings li.bad").count() == 0, (deep, page.inner_text("#warnings")))
        shot("pack-one")
        page.evaluate("() => { location.hash = '#pack=ipr-street&model=bollard--far'; }")
        page.wait_for_function("() => window.assetViewer.facts().model.triangles === 40")
        check("  another name in the address picks another", "bollard--far" in page.inner_text("#report"))
        page.goto("about:blank")
        page.goto(origin + "/asset-viewer.html#pack=ipr-street&model=railing-glass--far")
        page.wait_for_function("() => window.assetViewer?.facts().model")
        check("  a link opens the pack at its model", page.evaluate("() => { const m = window.assetViewer.facts().model; return [m.many.models[m.many.k].name, m.triangles]; }") == ["railing-glass--far", 42])
        page.goto("about:blank")
        page.goto(origin + "/asset-viewer.html#pack=cars&model=estate--street")
        page.wait_for_function("() => window.assetViewer?.facts().model?.many")
        car = page.evaluate("() => window.assetViewer.facts().model")
        models = car["many"]["models"]
        check("the car pack opens the named level in metres", len(models) == 30
              and models[car["many"]["k"]]["name"] == "estate--street"
              and abs(car["max"][0] - car["min"][0] - 4.70) < .003, car["file"])
        page.goto("about:blank")
        page.goto(origin + "/asset-viewer.html#model=head")
        page.wait_for_function("() => window.assetViewer")
        check("a link to a model of the visitor's own file asks for the file", "Choose the file it is in" in page.inner_text("#status") and "head" in page.inner_text("#status"), page.inner_text("#status"))
        f = give(("pack.glb", SCENES))
        check("  and picks the model once it is there", f["model"]["many"]["k"] == 1 and hash_() == "#model=head", (f["model"]["many"]["k"], hash_()))
        page.evaluate("() => { location.hash = '#model=' + encodeURIComponent('<i>none</i>'); }")
        page.wait_for_function("() => window.assetViewer.facts().findings.some((f) => f.code === 'notInFile')")
        check("  and says so where there is none of that name", "<i>none</i>" in page.inner_text("#warnings") and page.locator("#side i").count() == 0, page.inner_text("#warnings"))
        page.evaluate("() => { location.hash = '#pack=toString&model='; }")
        page.wait_for_timeout(300)
        check("  a pack that is none of ours is not asked for", page.evaluate("() => window.assetViewer.facts().model.file") == "pack.glb" and errors == [], errors)

        # ---- the rules on the game's own models
        for name, *got in page.evaluate(RULES):
            check(f"the rules on {name}", got == RULES_WANT, got)

        # ---- every one of ours
        wide = page.evaluate("""async () => { const s = document.getElementById('ours'), out = [];
          for (const o of s.options) { s.value = o.value; await s.onchange(); window.assetViewer.draw(); out.push([o.value, o.textContent, window.assetViewer.facts().ours]); } return out; }""")
        poor = [w for w in wide if not (w[2]["triangles"] > 10 and w[2]["calls"] and all(0.05 < s < 13 for s in w[2]["size"]) and w[1] and "." not in w[1][:7])]
        check(f"each of ours stands ({len(wide)})", len(wide) >= 27 and not poor, poor)
        page.select_option("#ours", "signal.car")
        page.wait_for_function("() => window.assetViewer.facts().ours.key === 'car'")
        aspects = page.locator("#aspect option").all_inner_texts()
        check("a signal shows its aspects", aspects == ["red", "red and amber", "amber", "green", "dark"], aspects)

        # ---- our signals: as the game draws them first, or in their real size
        sizes, city = page.evaluate(SIZES), page.evaluate(CITY)
        for key, like, real in (("tram-new", "tram", "new"), ("tram-old", "tram", "old"), ("distant", "distant", "new"), ("car", "car", "car"), ("walk", "walk", "car")):
            s, widths = sizes[key], {"game": city["game"][like], "real": city["real"][real]}
            check(f"{key}: {widths['game']:.2f} m wide in the game, {widths['real']:.2f} m real", not s["fixed"] and all(near(s[k]["wide"], widths[k]) and near(s[k]["widths"][k], widths[k]) and s[k]["shown"] == k for k in widths), (s, widths))
            check("  each aspect lights something else, in both", all(s[k]["pictures"] == s[k]["aspects"] > 1 for k in widths), s)
            check("  the numbers and the summary say which it is", all(w in s[k]["head"] and w in s[k]["beside"] for k, w in (("game", "as in the game"), ("real", "real size"))) and f"{widths['game']:.2f} m wide" in s["game"]["help"], s)
        check("as the game draws them before anything is chosen", all(s["first"] == ("real" if s["fixed"] else "game") for s in sizes.values()), {k: s["first"] for k, s in sizes.items()})
        only = {k: v for k, v in sizes.items() if v["fixed"]}
        check(f"what the game does not draw stands in its real size and says so: {', '.join(only)}", len(only) == len(sizes) - 5 and all(v["real"]["shown"] == "real" and "does not draw" in v["real"]["help"] and v["real"]["pictures"] == v["real"]["aspects"] for v in only.values()), only)
        page.select_option("#ours", "lamp.crook")
        page.wait_for_function("() => window.assetViewer.facts().ours.key === 'crook'")
        check("a lamp has no such choice", page.locator("#sizeRow.hidden").count() == 1 and "size" not in page.inner_text("#report tr").split("\n")[0])
        page.select_option("#ours", "signal.car")
        page.wait_for_function("() => window.assetViewer.facts().ours.key === 'car'")
        page.select_option("#aspect", "3")
        page.select_option("#size", "real")
        page.wait_for_function("() => window.assetViewer.facts().ours.shown === 'real'")
        check("another size keeps the aspect", page.input_value("#aspect") == "3")
        page.select_option("#ours", "signal.walk")
        page.wait_for_function("() => window.assetViewer.facts().ours.key === 'walk'")
        check("the size chosen stays for the next signal", page.evaluate("() => window.assetViewer.facts().ours.shown") == "real" and page.input_value("#size") == "real")
        # (both changed before the first of them stands: the last asked for is what is shown, whichever came first)
        both = """async ([key, size, first]) => { const $ = (id) => document.getElementById(id), v = window.assetViewer, set = { ours: `signal.${key}`, size }, done = [];
          for (const id of first === 'ours' ? ['ours', 'size'] : ['size', 'ours']) { $(id).value = set[id]; done.push($(id).onchange()); }
          await Promise.all(done); const o = v.facts().ours; return [o.key, o.shown, $('ours').value, $('size').value, v.left.children.length, o.widths && Math.abs(o.size[0] - o.widths[size]) < 0.001, $('aspect').value]; }"""
        page.select_option("#aspect", "1")
        for key, size, first in (("car", "game", "ours"), ("tram-new", "real", "ours"), ("walk", "game", "size"), ("distant", "real", "size"), ("car", "game", "ours")):
            got = page.evaluate(both, [key, size, first])
            check(f"{key} and {size} chosen at once, the {'list' if first == 'ours' else 'size'} first", got == [key, size, f"signal.{key}", size, 1, True, "0"], got)
        page.select_option("#ours", "signal.tram-new")
        page.select_option("#size", "game")
        page.wait_for_function("() => window.assetViewer.facts().ours.key === 'tram-new' && window.assetViewer.facts().ours.shown === 'game'")

        # ---- the T3, the mouse, the turn, the drop
        page.check("#tram")
        page.wait_for_function("() => window.assetViewer.scene.children.some((g) => g.visible && g.children.some((c) => c.userData.line === '22'))")
        check("dropped on the page", page.evaluate(DROP, ["dropped.glb", b64(good)]))
        page.wait_for_function("() => window.assetViewer.facts().model?.file === 'dropped.glb'")
        check("the drop's sign goes away", page.locator("#drop.hidden").count() == 1)
        shot("signal-t3")
        eye = "() => { const e = window.assetViewer.eye; return [e.round, e.up, e.far, ...e.at.toArray()]; }"
        a = page.evaluate(eye)
        page.mouse.move(400, 400)
        page.mouse.down()
        page.mouse.move(500, 440)
        page.mouse.up()
        b = page.evaluate(eye)
        page.mouse.wheel(0, -300)
        page.wait_for_function("(far) => window.assetViewer.eye.far < far", arg=b[2])
        page.keyboard.down("Shift")
        page.mouse.down()
        page.mouse.move(450, 400)
        page.mouse.up()
        page.keyboard.up("Shift")
        c = page.evaluate(eye)
        check("a drag turns, the wheel comes closer, Shift moves", a[:2] != b[:2] and a[2:] == b[2:] and c[2] < b[2] and c[:2] == b[:2] and c[3:] != b[3:], (a, b, c))
        page.click("#turn")
        check("turned by 90 degrees", near(page.evaluate("() => window.assetViewer.right.rotation.y"), 1.5708))
        page.click("#reset")

        # ---- the picture
        with page.expect_download() as d:
            page.click("#save")
        saved = Path(d.value.path()).read_bytes()
        size = page.evaluate("() => { const c = document.getElementById('gl'); return [c.width, c.height]; }")
        w, h = struct.unpack(">II", saved[16:24])
        check(f"the picture saved: {d.value.suggested_filename}, {w} x {h}", saved[:8] == b"\x89PNG\r\n\x1a\n" and w == size[0] and h == size[1] + 30 and d.value.suggested_filename == "dropped-1200.png" and len(saved) > 20_000, (size, len(saved)))

        # ---- the languages, a phone
        same = page.evaluate("async () => { const { LANGS } = await import('/src/assetText.js'), k = Object.keys(LANGS.en), c = Object.keys(LANGS.cs), holes = (s) => (s.match(/{\\w+}/g) ?? []).sort().join(); return [...k.filter((x) => !(x in LANGS.cs)), ...c.filter((x) => !(x in LANGS.en)), ...k.filter((x) => holes(LANGS.en[x]) !== holes(LANGS.cs[x] ?? ''))]; }")
        check("the same words in both languages", same == [], same)
        page.click("#language")
        check("in Czech", page.inner_text("h1") == "Prohlížeč modelů" and "Trojúhelníky" in page.inner_text("#report") and page.title() == "Prohlížeč modelů")
        check("the summary in Czech too", "Model je v pořádku, nic zvláštního jsme nenašli." in page.evaluate(text) and "Opravit:" not in page.evaluate(text) and "jako ve hře" in page.evaluate(text) and "Co hra od modelu čeká" in page.evaluate(text), page.evaluate(text))
        shot("czech")
        report = page.inner_text("#report")
        check("sizes with a decimal comma in Czech", re.search(r"hloubka\s+\d+,\d+ × \d+,\d+ × \d+,\d+ m\s+\d+,\d+ × \d+,\d+ × \d+,\d+ m", report), report)
        page.click("#ourPack")
        page.wait_for_function("() => window.assetViewer.facts().model?.many")
        page.evaluate(PICK, 33)
        check("a pack in Czech", "Modely v souboru" in page.inner_text("#modelsBox") and "Balík ze hry (vpravo)" in page.inner_text("#report") and "{" not in page.inner_text("#side"), page.inner_text("#modelsBox"))
        page.set_viewport_size(PHONE)
        check("no sideways scroll on a phone", page.evaluate(NARROW))
        firefox = narrow_in_firefox(p, page.evaluate(STILL))
        check("nor in Firefox", firefox in (None, True), firefox)
        shot("phone")

        # ---- the page's version (a checkout has none), its licence and its source
        page.click("#language")
        foot = page.inner_text("#about")
        check("the foot: nothing is uploaded, no version here, the licence", "nothing is uploaded" in foot and "without a version" in foot and "AGPL-3.0-or-later" in foot, foot)
        check("its links", page.evaluate(FOOT) == [f"{REPO_URL}/blob/main/LICENSE", REPO_URL, "./"], page.evaluate(FOOT))

        # ---- nothing left the page
        marked = {"file": f"{MARK}.glb", "data": glb(change=lambda j: j["nodes"][0].update(name=MARK))}
        page.evaluate(OPEN, [[[marked["file"], b64(marked["data"])]]])
        check("a file with the word in it is open", MARK in page.inner_text("#side"))
        page.evaluate(FOLDER, [MARK, [[marked["file"], b64(marked["data"])], ["CREDITS.txt", b64(f"Author: {MARK}".encode())]]])
        check("a folder with the word in it is checked", MARK in page.inner_text("#pack"))
        # (a model's name stands in the address: the requests after it have none of it)
        page.evaluate(OPEN, [[[marked["file"], b64(glb(change=lambda j: (j["nodes"][0].update(name=MARK), j.update(scenes=[{"nodes": [0]}, {"nodes": [1]}]))))]]])
        page.evaluate(PICK, 0)
        check("a model with the word in its name is in the address", MARK in page.evaluate("() => location.href"))
        page.click("#ourPack")
        page.wait_for_function("() => window.assetViewer.facts().model?.many?.models.length > 50")
        away = strays(asked, origin, ROOT, ("version.json",))
        check(f"every request has room for nothing of a file: {len(asked)}, the site's own files and three.js's", not away, away)
        check("the word is in none of them", carrying(asked) == [], carrying(asked))
        tried = [("GET", f"{origin}/src/gfx.js?x={MARK}", None), ("POST", f"{origin}/submit.php", MARK), ("GET", f"{origin}/{MARK}", None), ("GET", "https://cdn.jsdelivr.net/npm/three@0.188.0/x.js", None),
                 ("GET", f"{origin}/src/gfx.js", b64(MARK.encode())), ("GET", f"{origin}/src/../{MARK}", None)]
        check("each of these would be caught", strays(tried, origin, ROOT) == tried and len(carrying(tried)) == 5, (strays(tried, origin, ROOT), carrying(tried)))
        city = [u for _, u, _ in asked if u.startswith((origin + "/data/", origin + "/index.html"))]
        check("no city loaded", not city, city)
        csp = page.evaluate("() => window.__csp")
        check("the page keeps its policy", csp == [], csp)
        check("no error on the page", errors == [], errors)
        page.close()

        # ---- the viewer alone, in its folder on a host without the game
        with tempfile.TemporaryDirectory() as tmp:
            laid = deploy.viewer_site("f" * 40)
            for rel, v in laid.items():
                to = Path(tmp, rel)
                to.parent.mkdir(parents=True, exist_ok=True)
                to.write_bytes(v if isinstance(v, bytes) else Path(v).read_bytes())
            alone, origin = on_a_site(tmp)
            page = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-GB").new_page()
            page.set_default_timeout(120_000)
            errors, asked, missing = [], [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: asked.append(ask(r)))
            page.on("response", lambda r: missing.append(r.url) if r.status >= 400 else None)
            page.add_init_script(WATCH)
            page.goto(origin + "/viewer/")
            page.wait_for_function("() => window.assetViewer")
            page.wait_for_function("() => document.getElementById('version').textContent.startsWith('Version fffffff')")
            check("alone: its version, its links", page.evaluate(FOOT) == [f"{REPO_URL}/blob/{'f' * 40}/LICENSE", f"{REPO_URL}/tree/{'f' * 40}", "../"], page.evaluate(FOOT))
            every = page.evaluate("() => [...document.querySelectorAll('#ours option')].map((o) => o.value)")
            for value in every:
                page.select_option("#ours", value)
                page.wait_for_function("([k, q]) => { const o = window.assetViewer.facts().ours; return o.kind === k && o.key === q; }", arg=value.split(".", 1))
            page.check("#tram")
            page.wait_for_function("() => window.assetViewer.scene.children.some((g) => g.visible && g.children.some((c) => c.userData.line === '22'))")
            page.evaluate(FOLDER, [MARK, [[marked["file"], b64(marked["data"])], ["LICENSE.txt", b64(b"CC BY 4.0")], ["CREDITS.txt", b64(f"Author: {MARK}".encode())]]])
            check(f"alone: {len(every)} models of ours, the T3 and a folder", len(every) > 20 and "It can be sent." in page.inner_text("#pack"), page.inner_text("#pack"))
            page.wait_for_timeout(1000)
            away = strays(asked, origin, Path(tmp), ("viewer/",))
            check(f"alone: every request is for one of its {len(laid)} files or three.js's, none missing", not away and not missing and carrying(asked) == [], (away, missing))
            unused = sorted(set(laid) - {u[len(origin) + 1:] for _, u, _ in asked} - {"viewer/index.html", "viewer/assets/icons/icon-32.png"})
            check("alone: and it has no file it does not ask for", unused == [], unused)
            check("alone: no error, its policy kept", errors == [] and page.evaluate("() => window.__csp") == [], errors)
            # (the game's pack comes from the game beside it, and is asked for by its button or a link alone)
            page.click("#ourPack")
            page.wait_for_function("() => window.assetViewer.facts().findings.some((f) => f.code === 'notHere')")
            check("alone: without the game beside it the pack is said to be missing", "ipr-street.glb" in page.inner_text("#warnings"), page.inner_text("#warnings"))
            Path(tmp, OUR_PACK).parent.mkdir(parents=True)
            Path(tmp, OUR_PACK).write_bytes((ROOT / OUR_PACK).read_bytes())
            page.click("#ourPack")
            page.wait_for_function("() => window.assetViewer.facts().model?.many")
            check("alone: with it the pack opens", page.evaluate("() => window.assetViewer.facts().model.many.models.length") == 57 and errors == [] and page.evaluate("() => window.__csp") == [], errors)
            alone.shutdown()
        browser.close()
    server.shutdown()
    print(f"{len(fails)} failed" if fails else "all passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
