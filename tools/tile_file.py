# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's file and the tiles' index (#715 stage D, #31): what the page fetches as its window reaches a tile.

Each layer of a 500 m tile (tools/geo.py TILE, named by its index: e-1474_n-2096) is a file of its own,
data/tiles/TILE.LAYER.bin, written by the layer's step (the ground: tools/city_ground.py --publish). A file is

    b"TGTL", u32 version, u32 the header's bytes, the header (JSON, UTF-8, spaces to a multiple of 8), the payload

little-endian, so the payload starts 8-byte aligned and the page reads its arrays in place. The header holds what
reading the payload needs (the ground: the tile's layout as a line's ground file lists it, ground_mesh.encode_tiles),
the tile's name and the graph build it was made on (#702: the page refuses a tile of another graph build).

data/tiles.json, the index the page reads at the menu, lists every tile with its box, and per layer its file's bytes
and digest (the page asks for the file with the digest in its address, so a browser's copy of a tile a batch did not
change still serves), and what a layer's reader needs across tiles before any is fetched (the ground: the draw and
area names of each class, for the materials). The docs: DATA.md, Tiles.
"""
import hashlib
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "tiles")
INDEX = os.path.join(ROOT, "data", "tiles.json")
MAGIC, VERSION = b"TGTL", 1


def pack(header, payload):
    """A tile's file: the header (a dict) and the payload (bytes)."""
    h = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    h += b" " * (-(12 + len(h)) % 8)
    return MAGIC + struct.pack("<II", VERSION, len(h)) + h + bytes(payload)


def unpack(blob):
    """(header, payload) of a tile's file."""
    if blob[:4] != MAGIC:
        raise ValueError("not a tile's file")
    version, n = struct.unpack_from("<II", blob, 4)
    if version != VERSION:
        raise ValueError(f"a tile's file of version {version}, this reader reads {VERSION}")
    return json.loads(blob[12:12 + n].decode("utf-8")), blob[12 + n:]


def name_of(tile, layer):
    """The file's name under data/tiles/."""
    return f"{tile}.{layer}.bin"


def path(tile, layer, root=ROOT):
    return os.path.join(root, "data", "tiles", name_of(tile, layer))


def digest(blob):
    """A file's digest in the index: the first 16 hex digits of its SHA-256."""
    return hashlib.sha256(blob).hexdigest()[:16]


def load_index(root=ROOT):
    """data/tiles.json, or None."""
    try:
        with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def read(tile, layer, root=ROOT):
    """(header, payload) of a tile's layer file, or None where the tile has none."""
    try:
        with open(path(tile, layer, root), "rb") as f:
            return unpack(f.read())
    except FileNotFoundError:
        return None
