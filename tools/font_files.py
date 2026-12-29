# SPDX-License-Identifier: AGPL-3.0-or-later
"""The font files the game brings itself (assets/fonts/, #1600): what each holds and whether it is the pinned file.

    python -P -E tools/font_files.py            # each face: its files, their letters, its box; exit 1 where one is not as said
    python -P -E tools/font_files.py FILE.woff2 # one file: its letters and its box

The faces are listed once, in src/fonts.js (FACES: family, weight, and for each file the characters the page asks it
for). assets/fonts/fonts.json says where each file came from, its licence and its SHA-256. This tool reads the files
themselves (woff2: the tables it needs are stored as they are, under one brotli stream):

- the SHA-256 is the pinned one, and every file of FACES is in fonts.json and on the disk, with no file left over;
- the letters a face must draw (NEEDED: Czech's and English's, the figures, the marks the plates and boards use) are
  each in the file whose range the page asks for it, so no letter of a plate falls to another font;
- the face's box: the font names its height three times (hhea, OS/2's typographic and OS/2's Windows values), and
  systems read different ones: a label face must be as high on each (`one_height`).

Needs the `brotli` package (DATA.md's setup, as the sounds' tools).
"""
import hashlib
import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")
# every letter of Czech and English in both cases, the figures, and the marks the panel's plates, the boards and the
# signs are written with
NEEDED = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
          "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýž" " .,:;!?-–—/()+%'\"&½")
FIGURES = "0123456789 -RhZÓNAT"  # (the speed signs' and the switches' number plates: src/speedSigns.js)
# the tags a woff2 file names by a number (the format's table 5)
KNOWN = ("cmap head hhea hmtx maxp name OS/2 post cvt  fpgm glyf loca prep CFF  VORG EBDT EBLC gasp hdmx kern LTSH PCLT VDMX vhea vmtx "
         "BASE GDEF GPOS GSUB EBSC JSTF MATH CBDT CBLC COLR CPAL SVG  sbix acnt avar bdat bloc bsln cvar fdsc feat fmtx fvar gvar hsty "
         "just lcar mort morx opbd prop trak Zapf Silf Glat Gloc Feat Sill").replace("cvt  ", "cvt_ ").replace("CFF  ", "CFF_ ").replace("SVG  ", "SVG_ ").split()


def base128(data, i):
    """A woff2 length (UIntBase128) at data[i]: (the number, the index past it)."""
    n = 0
    for _ in range(5):
        b = data[i]
        i += 1
        n = (n << 7) | (b & 0x7F)
        if not b & 0x80:
            return n, i
    raise ValueError("a length of more than five bytes")


def tables(data):
    """A woff2 file's tables that are stored as they are: {tag: bytes}. (glyf, loca and a transformed hmtx are left out:
    nothing here reads them.)"""
    import brotli
    if data[:4] != b"wOF2":
        raise ValueError("not a woff2 file")
    count, packed = struct.unpack(">H", data[12:14])[0], struct.unpack(">I", data[20:24])[0]
    i, entries = 48, []
    for _ in range(count):
        flags = data[i]
        i += 1
        if flags & 0x3F == 63:
            tag, i = data[i:i + 4].decode("latin-1"), i + 4
        else:
            tag = KNOWN[flags & 0x3F].replace("_", " ")
        length, i = base128(data, i)
        changed = (flags >> 6) != 3 if tag in ("glyf", "loca") else (flags >> 6) != 0
        stored = length
        if changed:
            stored, i = base128(data, i)
        entries.append((tag, stored, changed))
    plain, at, out = brotli.decompress(data[i:i + packed]), 0, {}
    for tag, stored, changed in entries:
        if not changed:
            out[tag] = plain[at:at + stored]
        at += stored
    return out


def letters(cmap):
    """The characters a font's cmap gives a glyph to."""
    out = set()
    for k in range(struct.unpack(">H", cmap[2:4])[0]):
        platform, encoding, offset = struct.unpack(">HHI", cmap[4 + 8 * k:12 + 8 * k])
        if (platform, encoding) not in ((0, 3), (0, 4), (0, 6), (3, 1), (3, 10)):
            continue
        t, form = cmap[offset:], struct.unpack(">H", cmap[offset:offset + 2])[0]
        if form == 4:
            n = struct.unpack(">H", t[6:8])[0] // 2
            ends, starts = struct.unpack(f">{n}H", t[14:14 + 2 * n]), struct.unpack(f">{n}H", t[16 + 2 * n:16 + 4 * n])
            deltas, at = struct.unpack(f">{n}h", t[16 + 4 * n:16 + 6 * n]), 16 + 6 * n
            ranges = struct.unpack(f">{n}H", t[at:at + 2 * n])
            for s in range(n):
                for c in range(starts[s], ends[s] + 1):
                    if c == 0xFFFF:
                        continue
                    if ranges[s]:
                        j = at + 2 * s + ranges[s] + 2 * (c - starts[s])
                        g = struct.unpack(">H", t[j:j + 2])[0]
                        g = (g + deltas[s]) & 0xFFFF if g else 0
                    else:
                        g = (c + deltas[s]) & 0xFFFF
                    if g:
                        out.add(c)
        elif form == 12:
            for g in range(struct.unpack(">I", t[12:16])[0]):
                first, last, glyph = struct.unpack(">III", t[16 + 12 * g:28 + 12 * g])
                out.update(c for c in range(first, last + 1) if glyph + c - first)
    return out


def box(t):
    """A font's three sayings of its height, in parts of its size: {hhea, typo, win: (ascent, descent)}, and whether it
    asks for the typographic one (OS/2's USE_TYPO_METRICS)."""
    em = struct.unpack(">H", t["head"][18:20])[0]
    up, down = struct.unpack(">hh", t["hhea"][4:8])
    typo_up, typo_down, _, win_up, win_down = struct.unpack(">hhhHH", t["OS/2"][68:78])
    r = lambda a, d: (round(a / em, 3), round(d / em, 3))  # noqa: E731
    return {"hhea": r(up, -down), "typo": r(typo_up, -typo_down), "win": r(win_up, win_down), "useTypo": bool(struct.unpack(">H", t["OS/2"][62:64])[0] & 0x80)}


def one_height(b):
    """Whether every system reads the same height: macOS and Linux take hhea's, Windows its own or, where the font asks
    for it, the typographic."""
    return b["hhea"] == (b["typo"] if b["useTypo"] else b["win"])


def read(path):
    with open(path, "rb") as f:
        data = f.read()
    t = tables(data)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "letters": letters(t["cmap"]), "box": box(t)}


def in_range(c, ranges):
    """Whether a character is in a CSS unicode-range ('U+0000-00FF,U+0131')."""
    for part in ranges.replace(" ", "").split(","):
        lo, _, hi = part[2:].partition("-")
        if int(lo, 16) <= c <= int(hi or lo, 16):
            return True
    return False


def faces(source):
    """src/fonts.js's FACES as the page loads them: [{family, weight, files: [(file, its range or None)]}]."""
    ranges = {m.group(1): m.group(2) for m in re.finditer(r"const (\w+) = '(U\+[0-9A-Fa-f,U+ -]+)';", source)}
    out = []
    for m in re.finditer(r"\{\s*family:\s*'([^']+)',\s*weight:\s*'(\d+)',\s*files:\s*\[(.*?)\]\s*\}", source, re.S):
        files = [(f, ranges.get(r) if r else None) for f, r in re.findall(r"\['([^']+)'(?:,\s*(\w+))?\]", m.group(3))]
        out.append({"family": m.group(1), "weight": m.group(2), "files": files})
    return out


def check(root=ROOT):
    """What is not as said, as sentences ([] where all is), and each face's lines for the eye."""
    bad, lines = [], []
    fonts = os.path.join(root, "assets", "fonts")
    with open(os.path.join(fonts, "fonts.json"), encoding="utf-8") as f:
        pinned = json.load(f)["files"]
    with open(os.path.join(root, "src", "fonts.js"), encoding="utf-8") as f:
        listed = faces(f.read())
    if not listed:
        bad.append("src/fonts.js: no face read from FACES")
    used = set()
    for face in listed:
        name, boxes, held = f"{face['family']} {face['weight']}", [], {}
        for file, rng in face["files"]:
            used.add(os.path.basename(file))
            path = os.path.join(root, file)
            if os.path.basename(file) not in pinned or not os.path.exists(path):
                bad.append(f"{file}: {'not on the disk' if os.path.basename(file) in pinned else 'not in assets/fonts/fonts.json'}")
                continue
            got = read(path)
            if got["sha256"] != pinned[os.path.basename(file)]["sha256"]:
                bad.append(f"{file}: not the pinned file (SHA-256 {got['sha256'][:12]}…, fonts.json says {pinned[os.path.basename(file)]['sha256'][:12]}…)")
            boxes.append(got["box"])
            held[file] = (got, rng)
            lines.append(f"{name}: {file}, {got['bytes']} bytes, {len(got['letters'])} characters" + (f", asked for {rng[:40]}…" if rng else ""))
        draws = pinned.get(os.path.basename(face["files"][0][0]), {}).get("draws")
        for c in FIGURES if draws == "figures" else NEEDED:
            # the file the page asks for this character: the last whose range has it (as CSS takes the later rule)
            asked = [f for f, (got, rng) in held.items() if rng is None or in_range(ord(c), rng)]
            if not asked:
                bad.append(f"{name}: no file is asked for {c!r} (U+{ord(c):04X})")
            elif ord(c) not in held[asked[-1]][0]["letters"]:
                bad.append(f"{name}: {asked[-1]} is asked for {c!r} (U+{ord(c):04X}) and has no glyph for it")
        if boxes:
            b = boxes[0]
            if any(x != b for x in boxes):
                bad.append(f"{name}: its files say different heights: {boxes}")
            same = one_height(b)
            if not same and draws != "figures":  # (the signs' figures are placed by their ink, src/speedSigns.js fit)
                bad.append(f"{name}: a line would be as high as the system reads (hhea {b['hhea']}, typographic {b['typo']}, Windows {b['win']}, the typographic asked for: {b['useTypo']})")
            lines.append(f"{name}: ascent {b['hhea'][0]}, descent {b['hhea'][1]}: a box of {round(sum(b['hhea']), 3)} of the size" + (" on every system" if same else f", on Windows {round(sum(b['win']), 3)}"))
    for file in sorted(set(pinned) - used):
        bad.append(f"assets/fonts/fonts.json: {file} is no face of src/fonts.js")
    for file in sorted(f for f in os.listdir(fonts) if f.endswith(".woff2") and f not in pinned):
        bad.append(f"assets/fonts/{file}: not in fonts.json")
    for file, entry in pinned.items():
        if not os.path.exists(os.path.join(fonts, entry.get("licenceFile", ""))) or not entry.get("licenceFile"):
            bad.append(f"assets/fonts/fonts.json: {file} names no licence file that is there")
    return bad, lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sys.stdout.reconfigure(encoding="utf-8")
    if argv:
        for path in argv:
            got = read(path)
            czech = [c for c in NEEDED if ord(c) not in got["letters"]]
            print(f"{path}: {got['bytes']} bytes, {len(got['letters'])} characters, SHA-256 {got['sha256']}")
            print(f"  box {got['box']}")
            print(f"  of the letters the game needs it lacks: {''.join(czech) or 'none'}")
        return 0
    bad, lines = check()
    print("\n".join(lines))
    for b in bad:
        print("NOT AS SAID:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
