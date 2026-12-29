# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's files and the tiles' index (#715 stage D, #31, #1149): what the page fetches as its window reaches a tile.

A 500 m tile (tools/geo.py TILE, named by its index: e-1474_n-2096) has two files in data/tiles/ (maintainer,
2026-12-08): TILE.ground.bin, the base everything stands on (tools/city_ground.py --publish), and TILE.objects.bin,
every other layer of the tile in one file (pack_objects). A file is

    b"TGTL", u32 version, u32 the header's bytes, the header (JSON, UTF-8, spaces to a multiple of 8), the payload

little-endian, so the payload starts 8-byte aligned and the page reads its arrays in place. The header holds what
reading the payload needs (the ground: the tile's layout as a line's ground file lists it, ground_mesh.encode_tiles),
the tile's name and the graph build it was made on (#702: the page refuses a tile of another graph build).

A layer (the buildings, the tracks, ...) is such a file of its own, written by the layer's step into the build's
folder (reports/tile-layers/TILE.LAYER.bin, put), not into data/. The objects file's header lists them as
`sections` [[layer, offset, bytes], ...], the offsets from the payload's start and multiples of 8, and its payload is
the layers' files as they are, one after another: each is read alone, by its entry of the table (a reader that wants
one layer needs no other; a new layer is one more section, and no third file a tile without a decision, #1149).

data/tiles.json, the index the page reads at the menu, lists every tile with its box, the bytes and digest of its two
files (`ground`, `objects`: the page asks for a file with the digest in its address, so a browser's copy of a tile a
batch did not change still serves) and each layer's own bytes, digest and count (a layer whose digest is the same is
not packed again, and a tile none of whose layers changed keeps its file), and what a layer's reader needs across
tiles before any is fetched (the ground: the draw and area names of each class, for the materials). The docs:
DATA.md, Tiles.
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


OBJECTS = "objects"
PUBLISHED = ("ground", OBJECTS)   # the two files a tile has in data/tiles/
# (the sections' order in an objects file; a layer not named here follows them, by its name)
ORDER = ("buildings", "trees", "walls", "tracks", "features", "zebras", "tunnels", "decks", "platforms", "network")


def name_of(tile, layer):
    """The file's name: under data/tiles/ (the ground, the objects) or in the build's folder (a layer)."""
    return f"{tile}.{layer}.bin"


def layers_dir(root=ROOT):
    """The build's own folder of the layers' files, which the objects files are packed from."""
    return os.path.join(root, "reports", "tile-layers")


def path(tile, layer, root=ROOT):
    """Where a tile's file is: its ground and its objects in data/tiles/, a layer in the build's folder."""
    if layer in PUBLISHED:
        return os.path.join(root, "data", "tiles", name_of(tile, layer))
    return os.path.join(layers_dir(root), name_of(tile, layer))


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


def put(tile, layer, blob, root=ROOT):
    """A tile's file written whole: its index entry {bytes, digest}."""
    from atomic import replacing
    p = path(tile, layer, root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with replacing(p, "wb") as fh:
        fh.write(blob)
    return {"bytes": len(blob), "digest": digest(blob)}


def prune(layers, keep, root=ROOT, tiles=None):
    """The build's folder without the files of `layers` that are not in `keep` (names): a tile with none of a layer
    now loses its file of an earlier build. The files looked for are those of `tiles` (the index's entries the step
    holds; else data/tiles.json's), by name: the folder is not listed, as its listing holds the other layers' files, and a layer's step in a rebuild is
    keyed by what it reads (tools/stepcache.py: every layer after the first ran again on a rebuild with nothing
    changed, #1243). A file of a tile no longer in the index stays, unread (the objects files are packed from the
    index's entries)."""
    d = layers_dir(root)
    names = {t["name"] for t in (tiles if tiles is not None else (load_index(root) or {}).get("tiles") or [])}
    for name in sorted(names):
        for layer in layers:
            f = name_of(name, layer)
            if f not in keep and os.path.exists(os.path.join(d, f)):
                os.remove(os.path.join(d, f))


def _bytes(p):
    try:
        with open(p, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def sections(blob):
    """{layer: its file's bytes} of an objects file."""
    header, payload = unpack(blob)
    return {layer: bytes(payload[at:at + n]) for layer, at, n in header["sections"]}


def objects_file(tile, graph, blobs):
    """A tile's objects file of its layers' files [(layer, bytes)], each from a multiple of 8."""
    table, parts, at = [], [], 0
    for layer, b in blobs:
        table.append([layer, at, len(b)])
        parts.append(bytes(b) + bytes(-len(b) % 8))
        at += len(parts[-1])
    return pack({"tile": tile, "layer": OBJECTS, "graph": graph, "sections": table}, b"".join(parts))


def object_layers(entry):
    """The layers of a tile's index entry that its objects file holds, in the file's order."""
    ls = [k for k, v in entry.items() if k not in PUBLISHED and isinstance(v, dict) and "digest" in v]
    return sorted(ls, key=lambda k: (ORDER.index(k) if k in ORDER else len(ORDER), k))


def blob(tile, layer, root=ROOT):
    """A tile's layer as its file's bytes, or None: the ground's file, or the layer's section of the objects file
    (what is published; the build's folder is the packing's own)."""
    if layer in PUBLISHED:
        return _bytes(path(tile, layer, root))
    whole = _bytes(path(tile, OBJECTS, root))
    return sections(whole).get(layer) if whole is not None else None


def read(tile, layer, root=ROOT):
    """(header, payload) of a tile's layer, or None where the tile has none."""
    b = blob(tile, layer, root)
    return unpack(b) if b is not None else None


def layer_blob(entry, layer, root=ROOT):
    """A layer of a tile's index entry as its file's bytes, for a build step: the build folder's file where its digest is the
    entry's, else the section of the tile's objects file (which holds what the last run's later steps left too: no input of a
    step, as in pack_objects, #1243)."""
    b = _bytes(path(entry["name"], layer, root))
    return b if b is not None and digest(b) == entry[layer]["digest"] else blob(entry["name"], layer, root)


def pack_objects(index, root=ROOT):
    """Every tile's objects file from the layers its index entry lists, and the entry's `objects` {bytes, digest}
    (`index` is changed, not written). A layer's bytes are the build folder's file where its digest is the entry's,
    else the section of the tile's objects file as it stands (a layer not built in this checkout, or since the file
    was fetched), else the layer's file in data/tiles/ (data from before #1149, removed from there once every tile is
    packed). A tile whose file would be the bytes its entry's `objects` already names is not written; one with no layer
    now loses its file. The file as it stands is read only for a layer found nowhere else: a layer's step in a rebuild
    is keyed by what it reads (tools/stepcache.py), and the objects files the last run's later steps left are none of
    its inputs (#1243). {tiles, written, removed, bytes, layer files removed}."""
    tdir = os.path.join(root, "data", "tiles")
    os.makedirs(tdir, exist_ok=True)
    res = {"tiles": 0, "written": 0, "removed": 0, "bytes": 0, "layer files removed": 0}
    keep = set()
    for t in index.get("tiles") or []:
        name, layers = t["name"], object_layers(t)
        if not layers:
            t.pop(OBJECTS, None)
            continue
        had = None
        blobs = []
        for layer in layers:
            want = t[layer]["digest"]
            b = _bytes(path(name, layer, root))
            if b is None or digest(b) != want:
                if had is None:
                    try:
                        old = _bytes(path(name, OBJECTS, root))
                        had = sections(old) if old is not None else {}
                    except (ValueError, KeyError):
                        had = {}
                b = had.get(layer)
            if b is None or digest(b) != want:
                b = _bytes(os.path.join(tdir, name_of(name, layer)))
            if b is None or digest(b) != want:
                raise ValueError(f"tile {name}: its {layer} layer ({want}) is neither in the build's folder nor in the "
                                 f"tile's objects file: build the layer again (its tools/tile_*.py)")
            blobs.append((layer, b))
        new = objects_file(name, index.get("graph"), blobs)
        if (t.get(OBJECTS) or {}).get("digest") != digest(new):
            put(name, OBJECTS, new, root)
            res["written"] += 1
        t[OBJECTS] = {"bytes": len(new), "digest": digest(new)}
        keep.add(name_of(name, OBJECTS))
        res["tiles"] += 1
        res["bytes"] += len(new)
    for f in os.listdir(tdir):
        part = f.split(".")
        if len(part) != 3 or part[2] != "bin" or part[1] == "ground":
            continue   # (the city's own files: far.bin, landmarks.bin; a tile's ground)
        if part[1] == OBJECTS:
            if f not in keep:
                os.remove(os.path.join(tdir, f))
                res["removed"] += 1
        else:   # (a layer's file of data before #1149)
            os.remove(os.path.join(tdir, f))
            res["layer files removed"] += 1
    return res


GROUND_TOOL = "city_ground.py"   # (the tool that writes the tiles' ground and their entries in the index)


def ground_only(index, root=ROOT):
    """The index as the tiles' ground left it: every other layer's part dropped (a tile's layer entries and its objects
    file's, the layers' fields in `layers`, the provenance of the tools that wrote them; `sources` and `attribution`
    then of the ground's alone). A rebuild starts the layers' steps from it (tools/rebuild.py city_tiles), each adding
    its own: a step then reads only what the steps before it wrote in this run, not what the steps after it wrote in
    the last, and a rebuild with nothing changed skips every one (#1243). A tile with no ground leaves the index."""
    import sources
    out = dict(index)
    tiles = []
    for t in index.get("tiles") or []:
        drop = set(object_layers(t)) | {OBJECTS}
        if "ground" in t:
            tiles.append({k: v for k, v in t.items() if k not in drop})
    out["tiles"] = tiles
    out["layers"] = {k: v for k, v in (index.get("layers") or {}).items() if k == "ground"}
    prov = index.get("provenance") or {}
    mine = {"lists": {k: e for k, e in (prov.get("lists") or {}).items() if e.get("tool") == GROUND_TOOL},
            "facts": {k: e for k, e in (prov.get("facts") or {}).items() if e.get("tool") == GROUND_TOOL}}
    out["provenance"] = sources.stamp(GROUND_TOOL, {}, prev=mine, root=root)
    out["attribution"] = sources.attribution(out["provenance"])
    return out


def write_index(index, root=ROOT):
    """data/tiles.json written whole."""
    from atomic import replacing
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)


def main():
    """python -I tools/tile_file.py [--check]: pack every tile's objects file again from the index's layers and write
    the index (after a layer's tool it is already done: each ends with it); --check: say what would change only."""
    import argparse
    ap = argparse.ArgumentParser(description="Pack every tile's objects file (data/tiles/TILE.objects.bin) from its layers.")
    ap.add_argument("--check", action="store_true", help="write nothing: exit 1 where a tile's objects file is not its index entry's")
    a = ap.parse_args()
    index = load_index()
    if not index:
        raise SystemExit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if a.check:
        bad = []
        for t in index["tiles"]:
            b, e = _bytes(path(t["name"], OBJECTS)), t.get(OBJECTS)
            if (b is None) != (e is None) or (b is not None and (digest(b) != e["digest"] or len(b) != e["bytes"])):
                bad.append(t["name"])
            elif b is not None:
                got = sections(b)
                if list(got) != object_layers(t) or any(digest(got[k]) != t[k]["digest"] for k in got):
                    bad.append(t["name"])
        print(f"{len(index['tiles'])} tiles, {sum(1 for t in index['tiles'] if OBJECTS in t)} with an objects file; "
              f"{len(bad)} not as the index says{': ' + ', '.join(bad[:5]) if bad else ''}")
        return 1 if bad else 0
    from atomic import replacing
    res = pack_objects(index)
    with replacing(INDEX, "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    print(f"objects: {res['tiles']} tiles' files, {res['bytes'] / 1e6:.1f} MB; {res['written']} written, {res['removed']} removed"
          + (f"; {res['layer files removed']} layer files of an earlier layout removed from data/tiles/" if res["layer files removed"] else ""))
    return 0


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
