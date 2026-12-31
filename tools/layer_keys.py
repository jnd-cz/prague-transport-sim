# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's layers keyed by tile (#1243): what a tile's objects read, kept with the layers' files it built, so that a
change builds again the tiles it reaches and keeps the others' files as they were.

    python -P -E tools/tile_objects.py --plan   # the tiles whose key changed, and why
    python -P -E tools/tile_objects.py          # those built again, the others kept (--all: every tile)

A tile's key has two parts, as a ground tile's (tools/tile_keys.py):

- **The city's files by place** (`places`): tile_keys.places over every tile, each with the records within MARGIN of
  it, and five sources of the layers' own (Extra): each tile's ground by its file's digest (the ground the objects
  stand on, built before them: tools/city_ground.py), the feature layer's shelters by their outline (a solid of IPR's
  that is a shelter is left out, tools/tile_objects.py surrogate), the survey's buildings by their outline (the walls
  set back to them, tools/tile_walls.py, #984), its staircases, posts, columns and walks by the tracks (what stands under
  a roof and in a passage, tools/zps_pieces.py, #199) and the contact wire's records by their place (the bridge models' cutter,
  tools/tile_bridges.py). An object reaches past its tile (a building up to 199 m, a bridge
  model up to 542 m, data 2026-12-12), so a tile's key holds the places of every tile its objects reach (`deps`), and
  each of those the records within MARGIN of it: what an object reads lies within MARGIN of it (its ground, the
  tracks within 2.5 m, the survey's buildings under it, the roofs over a tree, the trees a tree is thinned against).
- **What the run read** (`reads`): the modules, the packages and every other file it read, traced in the process
  (tools/stepcache.py), but the files keyed by place (tile_keys.PLACED, the tiles' ground and index, the shelters'
  and the wire's files: NOT_READS) and the layers' own folder. A module or a file that changed since makes each tile
  built by that run stale.

A layer whose inputs are cheap to read and costly to lay on the ground (tools/tile_decks.py, tools/tile_zebras.py)
keys a tile by what it computed of them before the costly part: the records that reach the tile as the step holds
them (an area with what lies within its reach, a bar's corners), and the tiles' ground they are laid on by its files'
digests (`ground`). The files read before those records were made are then held by them and are no part of its reads
(`taken`).

The keys and the layers' files of the tiles built are kept in the machine's data cache (TRAMDATA_CACHE/tile-layers/,
else reports/layer-keys/ of the checkout): a batch's rebuild runs in a fresh worktree, and its tiles not stale come
from there. keys.json: per tile its key, the dependencies' digests, its reads (by their hash) and its layers' index
entries; blobs/: the layers' files by digest.
"""
import hashlib
import json
import os
import sys
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import tile_keys  # noqa: E402

FORMAT = 1
MARGIN = 100.0   # m round a tile: what its objects read past themselves (tile_keys.places' reach)
# (read by a layer's step and keyed by place here: no input of its reads)
NOT_READS = ("data/tiles.json", "data/city.features.json", "data/city.wire.json")
NOT_READS_UNDER = ("data/tiles/", "raw/dtm/", "snapshots/", "reports/tile-layers/", "reports/layer-keys/")
BOOKKEEPING = ("tools/stepcache.py", "tools/tile_keys.py", "tools/layer_keys.py")   # (the keys' own code: FORMAT)
KEYS = "keys.json"


def cache_dir(tool, root=ROOT):
    """Where a layer step's keys and files are kept: the machine's data cache, else the checkout's reports/."""
    c = os.environ.get("TRAMDATA_CACHE")
    return os.path.join(c, "tile-layers", tool) if c else os.path.join(root, "reports", "layer-keys", tool)


# ---------------------------------------------------------------- the layers' own sources
class Extra(tile_keys.Sums):
    """Sums of the sources tile_keys has none of."""
    SOURCES = ("ground tiles", "shelters", "survey buildings", "survey pieces", "wire")

    def __init__(self, cells):
        super().__init__(cells)
        self.s = {k: np.zeros((len(self.cells), 3), np.uint64) for k in self.SOURCES}

    def digests(self):
        return {self.name(*c): {k: "%016x%016x.%d" % tuple(int(v) for v in self.s[k][i]) for k in self.SOURCES}
                for i, c in enumerate(self.cells)}


def _point_box(r):
    """A record's place as a box: [x, y, ...] or {x, y, ...}; None where it has none."""
    if isinstance(r, (list, tuple)) and len(r) >= 2 and all(isinstance(v, (int, float)) for v in r[:2]):
        return (r[0], r[1], r[0], r[1])
    if isinstance(r, dict) and isinstance(r.get("x"), (int, float)) and isinstance(r.get("y"), (int, float)):
        return (r["x"], r["y"], r["x"], r["y"])
    return None


def extras(cells, index, root=ROOT, reach=MARGIN):
    """{tile's name: {source: digest}} of the layers' own sources (Extra)."""
    E = Extra(cells)
    at = {E.cells[i]: i for i in range(len(E.cells))}
    with np.errstate(over="ignore"):
        for t in index.get("tiles") or []:   # (a tile's ground by its file: in that tile alone; deps reach the others)
            i = at.get((t["e"], t["n"]))
            if i is not None and t.get("ground"):
                h1, h2 = tile_keys.h128({"ground": t["ground"].get("digest")})
                E.s["ground tiles"][i] += np.array([h1, h2, 1], np.uint64)
    p = os.path.join(root, "data", "city.features.json")
    if os.path.exists(p):
        import features
        with open(p, encoding="utf-8") as f:
            groups = [g for g in json.load(f)["groups"] if g["kind"] == "shelter"]
        B, H = [], []
        for o in features.records(groups):
            r = ((o.get("length") or 0) ** 2 + (o.get("width") or 0) ** 2) ** 0.5 / 2
            B.append((o["x"] - r, o["y"] - r, o["x"] + r, o["y"] + r))
            H.append(tile_keys.h128({"shelter": o}))
        if B:
            H = np.array(H, np.uint64).reshape(-1, 2)
            E.add("shelters", np.array(B, float), H[:, 0], H[:, 1], reach)
    import tile_walls
    B, H = [], []
    for r in tile_walls.outlines(root):
        if r[2]:
            xs, ys = zip(*r[2][0])
            B.append((min(xs), min(ys), max(xs), max(ys)))
            H.append(tile_keys.h128({"building": r}))
    if B:
        H = np.array(H, np.uint64).reshape(-1, 2)
        E.add("survey buildings", np.array(B, float), H[:, 0], H[:, 1], reach)
    import zps_pieces
    pieces = zps_pieces.city(root, log=lambda *a: None) if B else None   # (no survey here: none of its pieces)
    B, H = [], []
    for kind, gs in (pieces.of.items() if pieces is not None else ()):
        for g in gs:
            B.append(g.bounds)
            H.append(tile_keys.h128({"piece": [kind, g.wkb_hex]}))
    if B:
        H = np.array(H, np.uint64).reshape(-1, 2)
        E.add("survey pieces", np.array(B, float), H[:, 0], H[:, 1], reach)
    p = os.path.join(root, "data", "city.wire.json")
    if os.path.exists(p):
        import track_graph
        with open(p, encoding="utf-8") as f:
            W = json.load(f)
        with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
            g = json.load(f)
        B, H, rest = [], [], {}
        for k, v in W.items():
            if k in tile_keys.NOT_CONTENT:
                continue
            if k == "h" and isinstance(v, dict):   # (the wire's height along each edge: by the edge's box)
                for e, z in v.items():
                    pts = np.asarray(track_graph.edge_points(g, int(e)), float)
                    B.append((pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()))
                    H.append(tile_keys.h128({"h": [e, z]}))
            elif isinstance(v, list) and v and all(_point_box(r) for r in v):
                for r in v:
                    B.append(_point_box(r))
                    H.append(tile_keys.h128({k: r}))
            else:
                rest[k] = v
        if B:
            H = np.array(H, np.uint64).reshape(-1, 2)
            E.add("wire", np.array(B, float), H[:, 0], H[:, 1], reach)
        E.every("wire", *tile_keys.h128({"rest": rest, "graph": g.get("build")}))
    return E.digests()


def now(cells, index, root=ROOT, reach=MARGIN):
    """{tile's name: {source: digest}}: tile_keys.places (no city mesh: the objects stand on the tiles' ground, keyed
    by its files) and extras()."""
    P = tile_keys.places(cells, root, reach, mesh=False, leave=(tile_keys.FRAME,))
    X = extras(cells, index, root, reach)
    return {k: {**v, **X[k]} for k, v in P.items()}


def digest(places):
    """A tile's places as one hash."""
    return "%016x%016x" % tile_keys.h128(places)


# ---------------------------------------------------------------- what the run read
def taken(tracer):
    """The files a traced process read so far: what the records it keys a tile by were made of (reads' `taken`)."""
    with tracer.lock:
        return set(tracer.inputs) | set(tracer.lists)


def layer_inputs(record):
    """pack_objects lists the output directory to clean it. New tiles there must not invalidate
    every layer key. Ground and dependencies are already keyed by place. Also handles older records."""
    listings = record.get("listings", {})
    if "data/tiles" not in listings:
        return record
    return {**record, "listings": {k: v for k, v in listings.items() if k != "data/tiles"}}


def reads(tracer, modules, packages, root=ROOT, taken=()):
    """tile_keys.reads_of without what is keyed by place here, the files `taken` and the keys' own code."""
    r = tile_keys.reads_of(tracer, {m for m in modules if m not in BOOKKEEPING}, packages,
                           os.path.join(root, "reports", "tile-layers"), root)
    out = lambda k: k in NOT_READS or k.startswith(NOT_READS_UNDER) or k in taken  # noqa: E731
    r["inputs"] = {k: v for k, v in r["inputs"].items() if not out(k)}
    r["listings"] = {k: v for k, v in r["listings"].items() if not out(k)}
    return layer_inputs(r)


# ---------------------------------------------------------------- a key from what the step computed
def hash_of(obj):
    """A record as one hash (numpy arrays by their values)."""
    return "%016x%016x" % tile_keys.h128(obj)


def ground(index):
    """{(e, n): the tile's ground file's digest} (None where it has none)."""
    return {(t["e"], t["n"]): (t.get("ground") or {}).get("digest") for t in index.get("tiles") or []}


def plan(K, deps, every=False, ask=(), tool="", log=print):
    """(the keys {tile: key}, the stale tiles {tile: [reasons]}) of tiles keyed by `deps` {tile: {part: digest}}.
    every: each tile stale; ask: these tiles too."""
    keys = {t: key_of(d) for t, d in deps.items()}
    stale = {t: ["--all"] for t in keys} if every else K.stale(keys, deps)
    for t in ask:
        if t not in keys:
            raise SystemExit(f"{tool}: no tile {t} has this layer")
        stale.setdefault(t, ["asked"])
    why = Counter(w.split(" of ")[0] for ws in stale.values() for w in ws)
    log(f"the keys of {len(keys)} tiles: {len(stale)} to build" +
        (f" ({', '.join(f'{k} {v}' for k, v in why.most_common())})" if stale else ""))
    return keys, stale


def kept(K, tiles, stale, layer):
    """{tile: (its index entry, its file)} of `layer` for the tiles not stale, as the run that built them wrote them;
    a tile with none of the layer is left out."""
    out = {}
    for t in tiles:
        if t in stale:
            continue
        e = (K.k["tiles"][t].get("entries") or {}).get(layer)
        if e is not None:
            out[t] = (e, K.blob(e["digest"]))
    return out


# ---------------------------------------------------------------- the keys and the files kept
class Keys:
    """A layer step's keys.json and blobs/ (cache_dir)."""

    def __init__(self, tool, root=ROOT, d=None):
        self.root, self.dir = root, d or cache_dir(tool, root)
        try:
            with open(os.path.join(self.dir, KEYS), encoding="utf-8") as f:
                k = json.load(f)
        except (OSError, ValueError):
            k = {}
        self.k = k if k.get("format") == FORMAT else {"format": FORMAT, "tiles": {}, "reads": {}}
        # keys.json sorts fields. Restore the packers' entry order so a cache hit writes the same
        # index bytes and does not invalidate all subsequent layers (#1381).
        for tile in self.k["tiles"].values():
            entries = tile.get("entries") or {}
            for name, entry in entries.items():
                entries[name] = {k: entry[k] for k in ("bytes", "digest", "count") if k in entry} | entry

    def blob_path(self, d):
        return os.path.join(self.dir, "blobs", d[:2], f"{d}.bin")

    def put_blob(self, blob):
        import tile_file
        d = tile_file.digest(blob)
        p = self.blob_path(d)
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            tmp = f"{p}.{os.getpid()}.part"
            with open(tmp, "wb") as f:
                f.write(blob)
            os.replace(tmp, p)
        return d

    def blob(self, d):
        try:
            with open(self.blob_path(d), "rb") as f:
                b = f.read()
        except OSError:
            return None
        import tile_file
        return b if tile_file.digest(b) == d else None

    def stale(self, keys, deps, root=None):
        """{tile: [reasons]} of the tiles whose key differs from the one kept, or whose kept files are not there; a
        tile with no key kept has "not built"."""
        seen, out = {}, {}
        for t, key in keys.items():
            k = self.k["tiles"].get(t)
            if k is None:
                out[t] = ["not built"]
                continue
            why = []
            if k["key"] != key:
                was = k.get("deps") or {}
                moved = sorted(d for d in set(was) | set(deps[t]) if was.get(d) != deps[t].get(d))
                why.append("places of " + ", ".join(moved[:4]) + (f" and {len(moved) - 4} more" if len(moved) > 4 else ""))
            r = k["reads"]
            if r not in seen:
                rec = self.k["reads"].get(r)
                seen[r] = tile_keys.changed_reads(layer_inputs(rec), root or self.root) if rec else ["no reads"]
            why += seen[r]
            if any(self.blob(e["digest"]) is None for e in (k.get("entries") or {}).values()):
                why.append("its files not kept")
            if why:
                out[t] = why
        return out

    def note(self, built, keys, deps, reads, entries, blobs, more=None):
        """The tiles `built` with their keys, their reads and their layers ({tile: {layer: entry}}, {digest: bytes});
        `more`: {tile: {name: value}} the step keeps with a tile."""
        h = tile_keys.reads_hash(reads)
        self.k["reads"][h] = reads
        for t in built:
            for layer, e in (entries.get(t) or {}).items():
                self.put_blob(blobs[e["digest"]])
            self.k["tiles"][t] = {"key": keys[t], "deps": deps[t], "reads": h, "entries": entries.get(t) or {},
                                  **((more or {}).get(t) or {})}

    def save(self):
        """keys.json whole; the reads and the blobs no tile names left out."""
        used = {t["reads"] for t in self.k["tiles"].values()}
        self.k["reads"] = {k: v for k, v in self.k["reads"].items() if k in used}
        os.makedirs(self.dir, exist_ok=True)
        p = os.path.join(self.dir, KEYS)
        tmp = f"{p}.{os.getpid()}.part"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.k, f, separators=(",", ":"), sort_keys=True)
        os.replace(tmp, p)
        keep = {e["digest"] for t in self.k["tiles"].values() for e in (t.get("entries") or {}).values()}
        bd = os.path.join(self.dir, "blobs")
        for sub in os.listdir(bd) if os.path.isdir(bd) else ():
            for f in os.listdir(os.path.join(bd, sub)):
                if f.endswith(".bin") and f[:-4] not in keep:
                    os.remove(os.path.join(bd, sub, f))


def key_of(deps_digests):
    """A tile's key from its dependencies' digests {tile: digest}."""
    return hashlib.sha256(json.dumps(deps_digests, sort_keys=True).encode("utf-8")).hexdigest()[:32]
