# SPDX-License-Identifier: AGPL-3.0-or-later
"""Convert Karel's five pinned vehicle ZIPs for the local traffic study (#864).

    python -P -E tools/rtr_models.py path/to/zips

The inputs, terms and review controls are in tools/rtr/README.md. Only the listed text X
meshes and their images are read. Nothing from a ZIP is executed or extracted to a source path.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import zipfile

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent / "rtr" / "models"
HASHES = {
    "col-cars_pack02": "ffc2bc8af428dfc10b519523bb1ca4fc534c55c0a66e0dbbc2bc277bd7694027",
    "czech_buses": "ca04d99b822a9e1aa38a9e9c0e78887a6bd9901c14b6e400f428943440b46a5a",
    "czech_local_train": "8638aaccf24ff1e1d2a726ac42518a60965b8b2f5018b326445db190db4ba0e8",
    "810_in_other_colors": "13db6b579c932093c44fd277c8b83ea393d20a42f051e52210fd6e4f02693634",
    "810_lightblue": "9d46b8e71bec5a9f84c6d04ce7ce9bcf33cdc6f952711ddd478b101bd6d87b35",
}
# id, X file, overall length, source direction (+/-1 road, 2 rail), optional colourable DDS.
ROAD = [
    ("fabia", "Fabia_0", 3.96, -1, "fabia.dds"),
    ("octavia", "Octavia_0", 4.57, -1, "octavia.dds"),
    ("skoda120", "Stodvacet_0", 4.20, -1, "stodvacet.dds"),
]
BUS = [
    ("c734", "karosaC734", 11.055, -1, None),
    ("c734-red", "karosaC734c", 11.055, -1, None),
    ("c954", "karosaC954", 11.99, -1, None),
    ("c954-red", "karosaC954c", 11.99, -1, None),
    ("c954-region", "karosaC954m", 11.99, -1, None),
]
RED = [("810", "cd810", 13.97, 2, None), ("bdtax", "bdtax782", 13.97, 2, None)]
BLUE = [("810-blue", "810", 13.97, 2, None), ("bdtax-blue", "bdtax", 13.97, 2, None)]


def read_pack(folder, name):
    data = (folder / (name + ".zip")).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"{name}.zip differs from the reviewed archive")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {Path(f).name.lower(): archive.read(f) for f in archive.namelist() if f.lower().endswith((".dds", ".x"))}


def numbers(s):
    return np.fromstring(re.sub("[;,]+", " ", s), sep=" ")


def vectors(s):
    a = numbers(s)
    stop = 1 + 3 * int(a[0])
    faces = a[stop + 1:].astype(int).reshape(-1, 4)
    if a[stop] != len(faces) or not np.all(faces[:, 0] == 3):
        raise ValueError("expected triangular faces")
    return a[1:stop].reshape(-1, 3), faces[:, 1:]


def geometry(data, length, direction):
    """These files have one mesh, identity frames and the same indices for positions, UVs and normals."""
    s = data.decode("latin1")
    body = re.split(r"(?<!template )\bMesh\b\s*\w*\s*\{", s)[1]
    pos, tri = vectors(body.split("MeshNormals")[0])
    normal, indices = vectors(body.split("MeshNormals {")[1].split("}")[0])
    if not np.array_equal(indices, tri):
        raise ValueError("normal indices differ")
    uv = numbers(body.split("MeshTextureCoords {")[1].split("}")[0])[1:].reshape(-1, 2)
    raw = body.split("MeshMaterialList {")[1]
    ids = numbers(raw.split("Material")[0])[2:].astype(int)
    materials = re.findall(r"\bMaterial\s*\w*\s*\{([^}]+)", raw)
    parts = []
    for i, mat in enumerate(materials):
        tex = mat.split('"')[1].split("\\")[-1].lower() if '"' in mat else None
        faces = tri[ids == i]
        if tex == "005arnyaa.dds":
            # The missing game texture covers just a flat ground shadow. It would inflate
            # the Octavia's bounding length from 4.58 to 5.47 m and the C734's to 13.39 m.
            if len(faces) != 2 or np.ptp(pos[faces, 2]) > 1e-5 or abs(pos[faces, 2]).max() > 0.04:
                raise ValueError("not a ground shadow")
            continue
        parts.append((tex, faces))
    used = np.unique(np.concatenate([faces.ravel() for _, faces in parts]))
    # X files are Z-up. Use the same axes and ground-level centre as the game's road vehicles.
    # Preserve the sides the doors are on, transforming the normals with the inverse scale.
    if direction == 2:
        basis = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]])
    else:
        basis = np.array([[direction, 0, 0], [0, 0, 1], [0, -direction, 0]])
    pos = pos[used] @ basis.T
    normal = normal[used] @ basis.T
    pos -= (pos.min(0) + pos.max(0)) / 2
    pos[:, 1] -= pos[:, 1].min()
    scale = length / np.ptp(pos[:, 0])
    pos[:, 0] *= scale
    normal[:, 0] /= scale
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    if not np.isfinite(normal).all():
        raise ValueError("invalid normals")
    parts = [(t, np.searchsorted(used, f)) for t, f in parts]
    return pos, normal, uv[used], parts


def glb(files, model):
    key, source, length, direction, paint = model
    pos, norm, uv, parts = geometry(files[source.lower() + ".x"], length, direction)
    binary = bytearray()
    views, accessors, images, mats, prims = [], [], [], [], []

    def store(data):
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
        binary.extend(data)
        binary.extend(bytes(-len(binary) % 4))
        return len(views) - 1

    def attribute(a, kind, component=5126):
        acc = dict(bufferView=store(a.astype("<f4" if component == 5126 else "<u2").tobytes()),
                   componentType=component, type=kind, count=len(a))
        if a is pos:
            acc.update(min=a.astype("<f4").min(0).tolist(), max=a.astype("<f4").max(0).tolist())
        accessors.append(acc)
        return len(accessors) - 1

    attrs = {"POSITION": attribute(pos, "VEC3"), "NORMAL": attribute(norm, "VEC3"), "TEXCOORD_0": attribute(uv, "VEC2")}
    for tex, faces in parts:
        pbr = {"roughnessFactor": 0.8, "metallicFactor": 0}
        mat = {"name": "paint" if tex and tex == paint else tex or "detail", "pbrMetallicRoughness": pbr}
        if tex:
            im = Image.open(io.BytesIO(files[tex])).convert("RGBA")
            if im.getextrema()[3][0] < 255:
                mat.update(alphaMode="MASK", alphaCutoff=0.45, doubleSided=True)
            else:
                im = im.convert("RGB")
            buf = io.BytesIO()
            im.save(buf, "PNG")
            pbr["baseColorTexture"] = {"index": len(images)}
            images.append({"bufferView": store(buf.getvalue()), "mimeType": "image/png"})
        prims.append({"attributes": attrs, "indices": attribute(faces.ravel(), "SCALAR", 5123), "material": len(mats)})
        mats.append(mat)
    doc = {"asset": {"version": "2.0", "copyright": "Karel, https://rtrmodels.weebly.com/ — free use for others only. Contact Karel before financial release."},
           "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": key}],
           "meshes": [{"primitives": prims}], "materials": mats, "images": images,
           "textures": [{"source": i} for i in range(len(images))], "accessors": accessors,
           "buffers": [{"byteLength": len(binary)}], "bufferViews": views}
    head = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    head += b" " * (-len(head) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(head) + len(binary), len(head), b"JSON")
            + head + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def build(folder, out):
    cars, buses, train, alternate, blue = (read_pack(folder, name) for name in HASHES)
    out.mkdir(exist_ok=True, parents=True)
    for files, models in [(cars, ROAD), (buses, BUS), (train, RED), (alternate | blue, BLUE)]:
        for model in models:
            data = glb(files, model)
            print(model[0], len(data))
            (out / (model[0] + ".glb")).write_bytes(data)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    build(args.folder, args.out)
