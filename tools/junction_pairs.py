# SPDX-License-Identifier: AGPL-3.0-or-later
"""Arms of the junctions read, held to another flight cheaply (#1505): small pictures of both flights side by side and one question, are the lanes
the same or changed. Only what changed is then read close up (`junction_reading.py --arms`).

    python -P -E tools/junction_pairs.py --out DIR --sheets hold.json             # DIR/pairs/sheet-NNN.jpg and sheets.json, from the tiles here (--fetch: ask IPR)
    python -P -E tools/junction_pairs.py --out DIR --check pairs/read/Y-001.json  # is a reader's file whole and well formed
    python -P -E tools/junction_pairs.py --out DIR --words Y Z                    # the readers' words into DIR/draws.json, and how far they agree

DIR is a set's folder (tools/junction_reading.py --out) with its legends NNNN.json. hold.json: [[junction, arm], ...]; those near each other
one after the other spare tiles. A reader's file (docs/research/junction-comparing.md, the readers' instructions): {"reader": "Y", "batch": "001", "sheets": [names],
"arms": [[junction, arm, word, why, note], ...]}, in DIR/pairs/read/<reader>-<batch>.json.

December 2026, April against August: 4,750 arms at about 2,000 tokens each, 8,000 for a close reading. Two readers gave the same word at 431 of 463 arms. On a random
tenth the second found 9 changed arms the first had not, so some changes stay unseen."""
import argparse
import glob
import json
import os
import sys
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import junction_reading as jr  # noqa: E402

WORDS = {"same": ("",), "changed": ("repainted", "works", "rebuilt", "other"), "cannot": ("",)}
COMPARED = "august: same or changed, by reader"   # of draws.json: what `junction_reading.gather` reads of August's flight (#1538)
IN, OUT, SCALE = 6.0, 22.0, 17.0    # m into the junction and out of it, px a metre of a small picture
SHEET, GAP = 1560, 12               # px: a sheet's longest side, and between two pairs
WIDE = 11.5                         # m either way of the ruler's middle at the most


def laid(widths, height, most=SHEET, gap=GAP):
    """Pairs of these widths, all of one height, on sheets in rows: [[[index]]]."""
    rows, x = [[]], 0
    for i, w in enumerate(widths):
        if rows[-1] and x + w > most:
            rows.append([])
            x = 0
        rows[-1].append(i)
        x += w + gap
    each = max(1, most // (height + gap))
    return [rows[k:k + each] for k in range(0, len(rows), each)] if widths else []


def pair(photos, n, name, leg):
    """An arm on both flights, or None without a tile."""
    from PIL import Image, ImageDraw

    import lane_reading
    a = leg["arms"][name]
    way = np.asarray(a["in"], float)
    arm = {"o": np.asarray(a["o"], float), "in": way, "r": np.array([way[1], -way[0]]), "half": min(a["half"], WIDE) - 1.0, "name": ""}
    got = [jr.arm_close(p, arm, (IN, OUT, SCALE, SHEET // 2 - 6)) for p in photos]
    if any(g is None for g in got):
        return None
    im = Image.new("RGB", (got[0].width + got[1].width + 3, got[0].height), jr.YELLOW)
    im.paste(got[0], (0, 0))
    im.paste(got[1], (got[0].width + 3, 0))
    jr.outlined(ImageDraw.Draw(im), (8, 6), f"{n}{name}", jr.YELLOW, lane_reading.font(26), "la")
    return im


def sheets(arms, out, flights=("leafoff", "summer"), fetch=False, log=print):
    """The arms' pairs on sheets, the first of `flights` left."""
    import lane_marks
    from PIL import Image
    photos = [lane_marks.Photo(flight=f, fetch=fetch, log=log) for f in flights]
    folder = os.path.join(out, "pairs")
    os.makedirs(os.path.join(folder, "read"), exist_ok=True)
    height, index, lacking = int((IN + OUT) * SCALE), {}, []
    held, names = [], []

    def flush(last=False):
        while held:
            page = laid([im.width for im in held], height)
            if len(page) < 2 and not last:
                return
            rows = page[0]
            im = Image.new("RGB", (SHEET, len(rows) * (height + GAP)), (20, 20, 20))
            for y, row in enumerate(rows):
                x = 0
                for i in row:
                    im.paste(held[i], (x, y * (height + GAP)))
                    x += held[i].width + GAP
            name = f"sheet-{len(index) + 1:03d}.jpg"
            im.save(os.path.join(folder, name), quality=90)
            k = sum(map(len, rows))
            index[name] = names[:k]
            del held[:k], names[:k]

    for n, name in arms:
        im = pair(photos, n, name, jr.legend_of(n, out))
        if im is None:
            lacking.append([n, name])
            continue
        held.append(im)
        names.append([n, name])
        flush()
    flush(last=True)
    jr.save(os.path.join(folder, "sheets.json"), {"flights": list(flights), "sheets": index, "lacking": lacking})
    log(f"{len(index)} sheets, {sum(map(len, index.values()))} arms; without a tile {len(lacking)}; tiles fetched {[p.asked for p in photos]}")


def problems(doc, index):
    """What is wrong with a reader's file against the sheets it names, as sentences."""
    out, have = [], Counter()
    want = {tuple(a) for s in doc.get("sheets", ()) for a in index.get(s, ())}
    out += [f"no sheet {s}" for s in doc.get("sheets", ()) if s not in index]
    for r in doc.get("arms", ()):
        if not (isinstance(r, list) and len(r) == 5 and r[2] in WORDS and r[3] in WORDS[r[2]] and isinstance(r[4], str) and (r[4] or r[2] == "same")):
            out.append(f"wrong: {r}")
        else:
            have[(r[0], r[1])] += 1
    out += [f"twice: {a}" for a, k in have.items() if k > 1] + [f"not on the sheets: {a}" for a in have if a not in want]
    return out + [f"missing: {a}" for a in sorted(want) if a not in have]


def words(reader, out):
    """{(junction, arm): [junction, arm, word, why, note]} of a reader's files; of two on one arm the later file's."""
    got = {}
    for p in sorted(glob.glob(os.path.join(out, "pairs", "read", f"{reader}-*.json"))):
        with open(p, encoding="utf-8") as f:
            got.update({(a[0], a[1]): a for a in json.load(f)["arms"]})
    return got


def agreement(one, two):
    """(arms read by both, the same word, changed to the first alone, to the second alone)."""
    both = set(one) & set(two)
    changed = [(one[q][2] == "changed", two[q][2] == "changed") for q in both]
    return len(both), sum(one[q][2] == two[q][2] for q in both), sum(a and not b for a, b in changed), sum(b and not a for a, b in changed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, help="the set's folder, with its legends")
    ap.add_argument("--sheets", metavar="JSON", help="the arms to compare, [[junction, arm], ...]")
    ap.add_argument("--flights", nargs=2, default=("leafoff", "summer"), help="tools/lane_marks.py FLIGHTS, the older first")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for a tile the cache does not have")
    ap.add_argument("--check", nargs="+", metavar="FILE")
    ap.add_argument("--words", nargs="+", metavar="READER")
    a = ap.parse_args(argv)
    if a.sheets:
        with open(a.sheets, encoding="utf-8") as f:
            sheets([(q[0], q[1]) for q in json.load(f)], a.out, a.flights, a.fetch)
    if a.check:
        with open(os.path.join(a.out, "pairs", "sheets.json"), encoding="utf-8") as f:
            index = json.load(f)["sheets"]
        bad = 0
        for p in a.check:
            with open(p, encoding="utf-8") as f:
                doc = json.load(f)
            got = problems(doc, index)
            bad += bool(got)
            print(*got, f"{os.path.basename(p)}: {len(doc.get('arms', ()))} arms, {len(got)} with something wrong", sep="\n")
        return int(bool(bad))
    if a.words:
        got = {r: words(r, a.out) for r in a.words}
        for r, w in got.items():
            print(r, len(w), "arms", dict(Counter(x[2] for x in w.values())), dict(Counter(x[3] for x in w.values() if x[2] == "changed")))
        if len(got) > 1:
            print("read twice {}, the same word {}, changed to the first alone {}, to the second alone {}".format(*agreement(*list(got.values())[:2])))
        path, doc = os.path.join(a.out, "draws.json"), {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        jr.save(path, {**doc, COMPARED: {r: [w[q] for q in sorted(w)] for r, w in got.items()}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
