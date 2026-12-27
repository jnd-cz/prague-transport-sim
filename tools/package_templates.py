# SPDX-License-Identifier: AGPL-3.0-or-later
"""The template packages an author starts from (#726; docs/vehicles.md, Packages): a vehicle, a livery, a sound pack, a fleet.

    python -I tools/package_templates.py                # writes assets/templates/<kind>.zip
    python -I tools/package_templates.py --check        # are they what this makes? exit code 1 if not
    python -I tools/package_templates.py --folders DIR  # as folders, before packing: DIR/<kind>/

A template is its texts, tools/templates/<kind>/ (package.json as an author writes it, a README.txt in Czech and English, a
LICENSE.txt), and what is drawn and sounded here from numbers: a still tram of boxes, a striped texture, a bell, two clicks
and a hum. None of it is a recording, a photo or a real tram's paint; all of it is CC0. Each installs as it is
(tools/test_pack_package_game.py). Packed by tools/pack_package.py without compression, so that the archives are the same
bytes on every machine (tools/test_pack_package.py).
"""
import argparse
import io
import json
import math
import random
import struct
import sys
import tempfile
import wave
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_package  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEXTS, OUT = ROOT / "tools" / "templates", ROOT / "assets" / "templates"
KINDS = ("vehicle", "livery", "sounds", "fleet")
RATE = 44100  # Hz

# the still tram, about a T3 (docs/vehicles.md, What a set must be): material: (red, green, blue, alpha), its boxes as
# (from, to) in metres, x across, y up from the rail plane, z along, the front at +z
TRAM = {
    "body": ((0.10, 0.35, 0.29, 1), [((-1.25, 0.55, -7.0), (1.25, 1.50, 7.0))]),
    "band": ((0.86, 0.84, 0.76, 1), [((-1.25, 2.40, -7.0), (1.25, 2.70, 7.0))]),
    "windows": ((0.10, 0.13, 0.16, 0.75), [((-1.22, 1.50, -6.95), (1.22, 2.40, 6.95))]),
    "roof": ((0.35, 0.37, 0.39, 1), [((-1.10, 2.70, -6.80), (1.10, 3.05, 6.80))]),
    "bogies": ((0.12, 0.12, 0.13, 1), [((-1.00, 0.0, z - 1.25), (1.00, 0.55, z + 1.25)) for z in (-3.2, 3.2)]),
}


def tram():
    """A .glb of TRAM: a node, a mesh and a material each."""
    binary, doc = bytearray(), {"asset": {"version": "2.0", "generator": "tools/package_templates.py"}, "scene": 0, "scenes": [{"nodes": list(range(len(TRAM)))}],
                                "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": []}

    def data(values, fmt, kind, component, target, **more):
        while len(binary) % 4:
            binary.append(0)
        raw = b"".join(struct.pack(f"<{len(v)}{fmt}", *v) for v in values)
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(raw), "target": target})
        doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": component, "count": len(values), "type": kind, **more})
        binary.extend(raw)
        return len(doc["accessors"]) - 1
    for i, (name, (colour, boxes)) in enumerate(TRAM.items()):
        at, normals, corners = [], [], []
        for low, high in boxes:
            for axis in range(3):
                u, v = (axis + 1) % 3, (axis + 2) % 3  # (so that u, v, axis is right-handed)
                for side in (0, 1):
                    first = len(at)
                    for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0.0] * 3
                        p[axis], p[u], p[v] = (low, high)[side][axis], (low, high)[a][u], (low, high)[b][v]
                        at.append(p)
                        normals.append([(2 * side - 1) * float(k == axis) for k in range(3)])
                    corners += [[first + k] for k in ((0, 1, 2, 0, 2, 3) if side else (0, 2, 1, 0, 3, 2))]
        single = [struct.unpack("<3f", struct.pack("<3f", *p)) for p in at]  # (the bounds as the file has the numbers)
        position = data(at, "f", "VEC3", 5126, 34962, min=[min(p[k] for p in single) for k in range(3)], max=[max(p[k] for p in single) for k in range(3)])
        doc["meshes"].append({"name": name, "primitives": [{"attributes": {"POSITION": position, "NORMAL": data(normals, "f", "VEC3", 5126, 34962)},
                                                           "indices": data(corners, "H", "SCALAR", 5123, 34963), "material": i}]})
        doc["nodes"].append({"name": name, "mesh": i})
        doc["materials"].append({"name": name, "pbrMetallicRoughness": {"baseColorFactor": list(colour), "metallicFactor": 0, "roughnessFactor": 0.6},
                                 **({"alphaMode": "BLEND"} if colour[3] < 1 else {})})
    while len(binary) % 4:
        binary.append(0)
    doc["buffers"] = [{"byteLength": len(binary)}]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(binary), 0x004E4942) + bytes(binary)
    return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body


def stripes(w=1024, h=64):
    """A .png for the hull of t3h, whose u runs along the car and whose v carries nothing: green, light stripes at both ends."""
    palette, row = bytes((26, 90, 74, 214, 226, 208, 20, 60, 52, 255, 255, 255)), bytearray(w)
    for x in range(w):
        end = min(x, w - 1 - x)
        row[x] = 1 if 150 <= end < 176 or 194 <= end < 208 else 2 if end < 28 else 0  # (clear of the fleet number on the side)
    packed = bytes(row[x] << 6 | row[x + 1] << 4 | row[x + 2] << 2 | row[x + 3] for x in range(0, w, 4))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 2, 3, 0, 0, 0)) + chunk(b"PLTE", palette)
            + chunk(b"IDAT", zlib.compress((b"\0" + packed) * h, 0)) + chunk(b"IEND", b""))  # (level 0: the same bytes by any zlib)


def sound(seconds, at):
    """A mono 16-bit .wav of `at`(seconds) from -1 to 1."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", round(32767 * max(-1, min(1, at(i / RATE))))) for i in range(round(seconds * RATE))))
    return buf.getvalue()


def waves(t, *partials):
    return sum(a * math.sin(2 * math.pi * f * t) for f, a in partials)


def click(seed):
    rand = random.Random(seed)
    return sound(0.08, lambda t: 0.5 * (2 * rand.random() - 1) * math.exp(-t * 90) + waves(t, (140 + 15 * seed, 0.3)) * math.exp(-t * 45))


def made():
    """{kind: {path: bytes}}: what a template holds besides its texts."""
    return {"vehicle": {"tram.glb": tram()}, "livery": {"body.png": stripes()}, "fleet": {},
            "sounds": {"bell.wav": sound(0.6, lambda t: waves(t, (1180, 0.4), (2790, 0.2), (4150, 0.1)) * math.exp(-t * 6)),
                       "start-1.wav": click(1), "start-2.wav": click(2),
                       # (whole waves: its end joins its start)
                       "motor-30kmh.wav": sound(0.25, lambda t: waves(t, (120, 0.25), (240, 0.12), (840, 0.05)))}}


def folders(where):
    """The templates as folders, as an author has them before packing."""
    for kind, files in made().items():
        folder = Path(where) / kind
        folder.mkdir(parents=True, exist_ok=True)
        for path in sorted((TEXTS / kind).iterdir()):
            (folder / path.name).write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))  # (as git has it, whatever the system)
        for name, data in files.items():
            (folder / name).write_bytes(data)


def archives():
    """{kind: the bytes of its .zip}"""
    with tempfile.TemporaryDirectory() as tmp:
        folders(tmp)
        return {kind: pack_package.archive(pack_package.packages(Path(tmp, kind))[0], stored=True) for kind in KINDS}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare, write nothing")
    ap.add_argument("--folders", type=Path, metavar="DIR", help="write the templates as folders there instead")
    args = ap.parse_args()
    if args.folders:
        folders(args.folders)
        print(f"{', '.join(KINDS)}: in {args.folders}")
        return 0
    old = []
    OUT.mkdir(exist_ok=True)
    for kind, data in archives().items():
        path = OUT / f"{kind}.zip"
        if path.exists() and path.read_bytes() == data:
            continue
        old.append(path.name)
        if not args.check:
            path.write_bytes(data)
    print(f"{', '.join(old)}: {'not what this makes (python -I tools/package_templates.py)' if args.check else 'written'}" if old else "the templates are as this makes them")
    return 1 if old and args.check else 0


if __name__ == "__main__":
    sys.exit(main())
