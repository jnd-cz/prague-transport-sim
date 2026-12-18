# SPDX-License-Identifier: AGPL-3.0-or-later
"""A file's list of records read by box (#715 stage C: the city's survey inputs cut once, read per tile).

    import boxed
    head, recs = boxed.read(path, "areas", bbox_of, box)   # [(index in the file, record)] of those reaching the box

The city's survey is one file for the whole network (data/city.dtm.json, 69,079 areas, 69 MB; data/city.zps.json,
51 MB), and a tile's build wants the records in its box: a few thousand. Parsed whole, the two held 1.0 GB of a
build's process and took 10 s of it (2026-12-03, a tile from 200 m: 2.9 GB, 60 s). Here a file is cut once per machine
into its records' text, their boxes and where each starts, kept under TRAMDATA_CACHE/boxed/ by the file's path, size
and time of change; a read takes the boxes, picks the records that reach the box and parses those alone, in the file's
order. A record comes back as json.load gave it (the same text parsed).

Without TRAMDATA_CACHE there is nowhere to keep the cut: read() returns None and the caller parses the file whole,
as before.
"""
import hashlib
import json
import os
import shutil

import numpy as np

FORMAT = 1
_KEPT = {}  # {a cut's folder: (the file's other keys, where each record starts, each one's box)}, once per process


def folder(path):
    """Where `path`'s cut is kept: by its place, size and time of change; None without TRAMDATA_CACHE."""
    cache = os.environ.get("TRAMDATA_CACHE")
    if not cache:
        return None
    st = os.stat(path)
    k = hashlib.sha256(f"{FORMAT}\n{os.path.abspath(path)}\n{st.st_size}\n{st.st_mtime_ns}".encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache, "boxed", f"{os.path.basename(path)}-{k}")


def cut(path, key, bbox_of, dst, *, data=None):
    """`path`'s list `key` cut into dst: rec.bin (each record's JSON text), off.npy (where each starts, and the end),
    box.npy ((n, 4): x0, y0, x1, y1 of each, NaN for a record with no place), head.json (the file's other keys). Written
    to a folder of this process's and renamed: a reader sees the whole cut or none."""
    if data is None:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    else:
        d = dict(data)   # the street build has just read this file to classify the areas and tunnels
    recs = d.pop(key)
    tmp = f"{dst}.{os.getpid()}.part"
    os.makedirs(tmp, exist_ok=True)
    off, boxes = [0], np.full((len(recs), 4), np.nan)
    with open(os.path.join(tmp, "rec.bin"), "wb") as f:
        for i, r in enumerate(recs):
            b = bbox_of(r)
            if b is not None:
                boxes[i] = b
            f.write(json.dumps(r, separators=(",", ":")).encode("utf-8"))
            off.append(f.tell())
    np.save(os.path.join(tmp, "off.npy"), np.asarray(off, np.int64))
    np.save(os.path.join(tmp, "box.npy"), boxes)
    with open(os.path.join(tmp, "head.json"), "w", encoding="utf-8") as f:
        json.dump(d, f)
    try:
        os.rename(tmp, dst)
    except OSError:          # (another process cut it meanwhile: its folder is the same)
        shutil.rmtree(tmp, ignore_errors=True)
        if not os.path.exists(os.path.join(dst, "head.json")):
            raise


def read(path, key, bbox_of, box=None, dst=None):
    """(the file's other keys, [(index, record)] of its list `key` whose box reaches `box` (x0, y0, x1, y1), all of them
    without one, in the file's order); None where there is nowhere to keep the cut (folder())."""
    dst = dst or folder(path)
    if dst is None:
        return None
    if not os.path.exists(os.path.join(dst, "head.json")):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        cut(path, key, bbox_of, dst)
    if dst not in _KEPT:
        with open(os.path.join(dst, "head.json"), encoding="utf-8") as f:
            head = json.load(f)
        _KEPT[dst] = (head, np.load(os.path.join(dst, "off.npy")), np.load(os.path.join(dst, "box.npy")))
    head, off, b = _KEPT[dst]
    if box is None:
        hit = np.arange(len(b))
    else:
        hit = np.nonzero((b[:, 0] <= box[2]) & (b[:, 2] >= box[0]) & (b[:, 1] <= box[3]) & (b[:, 3] >= box[1]))[0]
    out = []
    with open(os.path.join(dst, "rec.bin"), "rb") as f:
        for i in hit.tolist():
            f.seek(int(off[i]))
            out.append((i, json.loads(f.read(int(off[i + 1] - off[i])))))
    return dict(head), out


def load(path, key, bbox_of, box=None):
    """The file as json.load gives it, its list `key` holding the records that reach the box alone; the whole file
    where no box is given or there is nowhere to keep the cut."""
    got = read(path, key, bbox_of, box) if box is not None else None
    if got is None:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    head, recs = got
    head[key] = [r for _, r in recs]
    return head


def ring_box(a):
    """A survey area's box: its outline's (`r`)."""
    xs, ys = [q[0] for q in a["r"]], [q[1] for q in a["r"]]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def line_box(r):
    """A survey line's box (data/*.zps.json `lines`: kind, level, then x, y, z a point). One with a point of no place
    reaches every box: its readers' own tests decide (tools/wall_lines.py `_reaches` takes it, tools/ground_mesh.py
    `survey_edges` leaves it out)."""
    xs, ys = r[3::3], r[4::3]
    if not xs or any(v is None for v in xs) or any(v is None for v in ys):
        return (-np.inf, -np.inf, np.inf, np.inf)
    return (min(xs), min(ys), max(xs), max(ys))
