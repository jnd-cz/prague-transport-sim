# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track style cards read a second time, on two flights, and what both readings settle without asking (#1545).

    python -P -E tools/style_second.py --pictures [--fetch]    # the sheets to read (a shared turn in the heavy queue)
    python -P -E tools/style_second.py --keep                  # the readers' rows -> track-style-second.json
    python -P -E tools/style_second.py --figures               # the two readings against each other and the answers

tools/style_reading.py read every track once, on the leaf-off flight of April 2026. This reads the track of the pieces
that have a card (tools/style_pieces.py) again, by readers who see neither the first reading, nor what is built, nor an
answer: April above, August below, straightened along the same strips. Stretches the maintainer answered for lie
among them unmarked, so that what the two readings agree on is judged by them (`figures`).

**The sheets** (reports/style-second/sheets/NNN.jpg): ROWS rows of up to ROW m, short stretches side by side in one row,
each with a ruler from 0 of its own. **A reader** writes one line a stretch into reports/style-second/read/*.jsonl:
    {"n": 412, "runs": [[0, 31.5, "ballast", "sure"], [31.5, 80, "paved", "likely"]], "other": "same",
     "april": "clear", "august": "crowns 40-80", "note": ""}
`runs` as in tools/style_reading.py, of the track in the middle; `other` whether the track beside it is laid in the same
all along ("same", "differs", "unseen", "none" where there is no other); `april` and `august` what each flight shows
("clear", or what hides it and where), "changed" where the later flight shows a rebuild. The file's last line of a
stretch wins. The two readers of single tracks by themselves write into own/read/ and own/read2/. The blind third reading of a fifth of what was settled has its own sheets and files, in third/ beside them.

**--keep** writes them by place into reports/review/track-style-second.json. **What is settled** (`settle`, asked by
tools/style_pieces.py --cards): a piece of whose length two readers who did not know of each other saw SEEN and more alike, before
any gap is filled, each stretch to be laid by itself (`holds`), and
- all of it as it is built: its card goes, nothing is written;
- something else in one of TRUSTED (where two readings agree on these they are nearly always the maintainer's answer, `--figures`),
  the other track of a double track seen laid the same by two (`other_track`): a fact (`--facts`), its source the photo's, never
  the maintainer's;
- asphalt over panels, grass or ballast: a fact too (the maintainer, 2026-12-24, #1545: "yes to asphalt"), on the track that was
  read alone where two did not see the other laid the same, and only where a reader of the leaf-off flights of 2024 and 2025
  (`OLDER`, which show the rows of worn setts that 2026 loses) says asphalt of that very stretch as well;
- built as setts and read as asphalt: its card goes and the setts stay (the maintainer, 2026-12-24, #1114).
Each of these of the very track the words are of (`its_own`): a strip shows the track beside it too, so where the build has the two tracks of a
street as two pieces, one of them was read only beside the other's strip. It counts as read where two saw it laid the same, as the second track of a pair
does; else two more readers read it by itself, on strips too narrow to show another track (`--own`), and only what they say of it counts (`by_itself`).
Never against an answer of the maintainer, never what one reader could not see. **Asphalt is the weakest reading**: where both
read it the maintainer's answer is that in 16 of 21, and worn setts are most of the rest (their rows show on the flight of March 2025). A blind third reading of a piece puts its card back where it goes against what was
settled, and settles with either of the first two what one of them could not tell.

**The cards still waiting, read again** (`again`, `again2`, the waves of #1545 from 30 December 2026): every track of each by itself, by two
more who knew neither what is built nor what was read, on the flights of April 2024, April and August 2026. The rule was fixed before they
read (`once_more`): on SEEN of every track the same style by both and both sure of it, each stretch laid otherwise borne out by itself,
nothing against the maintainer's answers or against what two earlier readers said alike of that very track. Asphalt over anything
waits for the maintainer: of the four hidden answers both were sure are asphalt one is panels. `looked` is a last look at what they would
lay, by one who knew their readings: it settles nothing and holds what it goes against.

    python -P -E tools/style_second.py --facts                 # what is read otherwise than built -> data/truth.json trackPieces
    python -P -E tools/style_second.py --third                 # which stretches a third reads (before --facts: they change what is built)
    python -P -E tools/style_second.py --third --pictures      # ... and their sheets
    python -P -E tools/style_second.py --beside --pictures     # the other tracks fewer than two have seen
    python -P -E tools/style_second.py --own --pictures        # the single tracks whose neighbour alone was read
    python -P -E tools/style_second.py --older --pictures [--fetch]   # the asphalt and the unsure on the flights of 2024 and 2025
"""
import argparse
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.ops import substring

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import style_pieces as SP  # noqa: E402
import style_reading as R  # noqa: E402

ROOT = R.ROOT
OUT = os.path.join(ROOT, "reports", "style-second")
KEPT = os.path.join("reports", "review", "track-style-second.json")
FLIGHTS = (("leafoff", "April 2026"), ("summer", "August 2026"))
ROW = 80.0       # m a row of a sheet shows
WIDE = 6.0       # m either side of the axis: the other track of a double track whole
SCALE = 20       # px a metre
OLDER = (("older2025", "March 2025"), ("leafoff2024", "7-8 April 2024"))
OLDER_FLOWN = "7-8 April 2024 and March 2025, leaf-off"
ALONE = 40.0, 1.9, 40    # m a row, m either side, px a metre: one track by itself, the rails of the one beside it out of the picture (`owns`)
CLOSE = 40.0, 3.0, 40    # m a row, m either side, px a metre: the sheets of the older flights, near enough to see a sett's rows
KEYS = ("second", "third", "older", "beside", "own", "own2", "again", "again2", "looked")   # the readings KEPT holds
VERY = ("beside", "own", "own2", "again", "again2", "looked")    # ... those of each track by itself
FEW = 6          # of the maintainer's answers of each style, 18 m of them, among the stretches of other tracks unmarked
KNOWN = 20       # of the maintainer's answers of setts and of asphalt each, 18 m of them, among the older flights' stretches unmarked
ROWS = 3         # rows a sheet, each on both flights
JOIN = 12.0      # m: stretches of one strip this near are read as one
OVER = 3.0       # m read past a piece's ends, to see what it borders on
GAP = 3.0        # m between two stretches side by side in a row
SEEN = 2 / 3     # of a piece's length read alike by two for it to be settled
TRUSTED = ("setts", "panels", "ballast", "grass")   # read alike by two readers: right in 87 of the maintainer's 89 answers
FLOWN = "7-8 April and 12-13 August 2026"
AGAIN_FLOWN = "7-8 April 2024, " + FLOWN
ASKED = ("piece-50.10297-14.51381",)   # Podkovářská: the maintainer's mark of grass ran on through the stop, which lies in open ballast (2026-12-28)
ASPHALT = 'asphalt read so is laid on the maintainer\'s word, "yes to asphalt", 2026-12-24'
FIFTH = 5        # one settled piece in FIFTH is read by a third


def stretches(reading, ps, cs, ev, row=ROW):
    """[(strip, from, to)] to read: along the kept strips (`reading`: tools/style_reading.py `Reading`) the pieces `ps`
    with their first reading `cs`, and the maintainer's answers `ev`, joined where they meet and cut into rows."""
    spans = {}

    def add(line):
        run = None
        for q in R.samples(line, 1.0) + [None]:
            g = q and reading.seen.near(*q[1:])
            if g and run and run[0] == g[0] and abs(g[1] - run[2]) < 4.0:
                run[1], run[2], run[3] = min(run[1], g[1]), g[1], max(run[3], g[1])
                continue
            if run and run[3] - run[1] >= 1.0:
                spans.setdefault(run[0], []).append((run[1] - OVER, run[3] + OVER))
            run = [g[0], g[1], g[1], g[1]] if g else None
    for p, c in zip(ps, cs):
        add(p["tracks"][c["track"] if c else 0])
    for e in ev:
        add(e["line"])
    out = []
    for k in sorted(spans):
        ln, got = reading.lines[k].length, []
        for a, b in sorted(spans[k]):
            a, b = max(0.0, a), min(ln, b)
            if got and a <= got[-1][1] + JOIN:
                got[-1][1] = max(got[-1][1], b)
            else:
                got.append([a, b])
        for a, b in got:
            n = max(1, math.ceil((b - a) / row - 0.05))
            out += [(k, a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n)]
    return out


def packed(rows, room=ROW * 1.05, gap=GAP):
    """The stretches as rows of a sheet: [[n, ...]], short ones side by side, the longest first into the first row with
    room."""
    out, left = [], []
    for n in sorted(range(len(rows)), key=lambda n: rows[n][1] - rows[n][2]):
        need = rows[n][2] - rows[n][1]
        at = next((i for i, v in enumerate(left) if v >= need + gap), None)
        if at is None:
            out.append([n])
            left.append(room - need)
        else:
            out[at].append(n)
            left[at] -= need + gap
    return out


def band(photos, line, a, b, n, WIDE=WIDE, SCALE=SCALE):
    """One stretch on both flights under its ruler and number, as a picture; "no photo" where a tile is missing."""
    from PIL import Image, ImageDraw
    w, h = max(1, round((b - a) * SCALE)), round(2 * WIDE * SCALE)
    img = Image.new("RGB", (max(w, 60), 2 * h + R.RULER + 4), (24, 24, 24))
    d, f = ImageDraw.Draw(img), R.font(17)
    d.text((2, 1), f"n {n}", fill=(255, 220, 0), font=f)
    for m in range(0, int(b - a) + 1, 5):
        x = m * SCALE
        d.line([(x, R.RULER - (10 if m % 10 == 0 else 5)), (x, R.RULER)], fill=(230, 230, 230), width=2)
        if m % 10 == 0 and m:
            d.text((x + 4, 2), str(m), fill=(230, 230, 230), font=f)
    missing = 0
    for i, photo in enumerate(photos):
        y = R.RULER + i * (h + 4)
        got = R.strip_photo(photo, line, a, b, WIDE, SCALE)
        if got is None:
            missing += 1
            d.text((4, y + h // 2), "no photo", fill=(255, 220, 0), font=f)
        else:
            img.paste(Image.fromarray(lifted(got)), (0, y))
    return img, missing


def lifted(img, floor=0.42):
    """A dark strip made as bright as a lit one: where the middle of the picture lies under `floor` of full brightness it
    is raised by a gamma, so that a street in shade reads; else as it is."""
    v = float(np.median(img)) / 255
    if v >= floor or v <= 0.01:
        return img
    g = max(0.45, math.log(floor) / math.log(v))
    return np.clip(255 * (img / 255.0) ** g, 0, 255).astype(np.uint8)


def asked(root=ROOT):
    """(the first reading, the pieces with a card or a class of cards, what was read of them, the maintainer's answers)."""
    from geo import Frame
    reading, body = R.kept(root)
    _, st, T, read = SP.load(root)
    ps = [p for p in SP.pieces(T, st["styles"]) if p["length"] >= SP.MIN_CARD]
    cs = R.compared(ps, reading)
    ids = SP.standing_in(os.path.join(root, "reports", "review"))
    F, out = Frame(), []
    for p, c in zip(ps, cs):
        lat, lon = F.ll(*p["tracks"][0].interpolate(0.5, normalized=True).coords[0][:2])
        if f"piece-{lat:.5f}-{lon:.5f}" in ids or f"piece-{lat:.6f}-{lon:.6f}" in ids:
            out.append((p, c))
    return reading, [p for p, _ in out], [c for _, c in out], R.evidence(T, read("truth.json"), F, root)


def listed(out, reading, ps, cs, ev, log=print, row=ROW, lines=None):
    """The stretches to read, and which sheet shows which, into `out`/rows.json; `lines`: these, each whole, off the strips."""
    if lines is None:
        rows = [[k, round(a, 2), round(b, 2)] for k, a, b in stretches(reading, ps, cs, ev, row)]   # (rounded first: the drawing packs what is read back)
    else:
        rows, ps, ev = [[k, 0.0, round(ln.length, 2)] for k, ln in enumerate(lines)], lines, ()
    sheets = packed(rows, row * 1.05)
    order = sorted(range(len(sheets)), key=lambda i: min(sheets[i]))
    os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
    with replacing(os.path.join(out, "rows.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"rows": rows,
                   "sheets": [[n for i in order[q:q + ROWS] for n in sheets[i]] for q in range(0, len(order), ROWS)],
                   **({"lines": [[[round(x, 2), round(y, 2)] for x, y, *_ in ln.coords] for ln in lines]} if lines else {})}, f, separators=(",", ":"))
    log(f"{len(rows)} stretches of {sum(b - a for _, a, b in rows) / 1000:.0f} km for {len(ps)} pieces and {len(ev)} answers on "
        f"{math.ceil(len(order) / ROWS)} sheets")


def pictures(fetch=False, only=None, out=OUT, log=print, again=False, old=False, beside=False, own=False):
    from PIL import Image
    from lane_marks import Photo
    reading = R.kept()[0]
    row, wide, scale = CLOSE if old else ALONE if own else (ROW, WIDE, SCALE)
    lines = reading.lines
    if beside or own:      # (the lines are the other tracks' own: the strips follow the track that was read)
        out = os.path.join(out, "own" if own else "beside")
        path = os.path.join(out, "rows.json")
        if not os.path.exists(path):
            lines = (owns if own else besides)(log=log)
            listed(out, None, None, None, None, log, row, lines)
        with open(path, encoding="utf-8") as f:
            lines = [shapely.LineString(q) for q in json.load(f)["lines"]]
    elif old:
        out = os.path.join(out, "older")
        if not os.path.exists(os.path.join(out, "rows.json")):
            listed(out, reading, [], [], older(log=log), log, row)
    elif again:     # (listed before: what is settled since changes no sheet)
        out = os.path.join(out, "third")
        if not os.path.exists(os.path.join(out, "rows.json")):
            listed(out, reading, *third(log=log), [], log)
    else:
        listed(out, *asked(), log)
    with open(os.path.join(out, "rows.json"), encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    sheets = packed(rows, row * 1.05)
    order = sorted(range(len(sheets)), key=lambda i: min(sheets[i]))
    photos = [Photo(f, fetch=fetch, log=log) for f, _ in (OLDER if old else FLIGHTS)]
    missing = 0
    drawn = 0
    for q in range(0, len(order), ROWS):
        if only is not None and q // ROWS not in only:
            continue
        page_rows, drawn = [], drawn + 1
        for i in order[q:q + ROWS]:
            got = []
            for n in sheets[i]:
                k, a, b = rows[n]
                img, miss = band(photos, lines[k], a, b, n, wide, scale)
                got.append(img)
                missing += miss
            page_rows.append(got)
        w = max(sum(g.width for g in got) + round(GAP * scale) * (len(got) - 1) for got in page_rows)
        page = Image.new("RGB", (w, sum(got[0].height + 8 for got in page_rows)), (0, 0, 0))
        y = 0
        for got in page_rows:
            x = 0
            for g in got:
                page.paste(g, (x, y))
                x += g.width + round(GAP * scale)
            y += got[0].height + 8
        page.save(os.path.join(out, "sheets", f"{q // ROWS:03d}.jpg"), quality=88)
    log(f"{drawn} sheets drawn; {sum(p.asked for p in photos)} tiles asked for, {missing} pictures without a photo")


OTHER = ("same", "differs", "unseen", "none")


def wrong(r, rows):
    """What is wrong with a reader's line, or None."""
    try:
        _, a, b = rows[int(r["n"])]
    except (KeyError, IndexError, ValueError, TypeError):
        return "no such stretch"
    if r.get("other") not in OTHER:
        return f"other: {r.get('other')!r}"
    return R.check_row(r, b - a)


def read_file(path, rows, log=print):
    """{n: the line} of a reader's file, the last of a stretch winning; what is wrong is said and left out."""
    got, bad = {}, 0
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                try:
                    r = json.loads(line)
                    why = wrong(r, rows)
                except ValueError as err:
                    r, why = {}, f"not JSON: {err}"
                if why:
                    bad += 1
                    log(f"{os.path.basename(path)}:{i} n {r.get('n')}: {why}")
                else:
                    got[int(r["n"])] = r
    return got, bad


def check(path, sheets, out=OUT, log=print):
    """A reader's file held to the rules, and the stretches of its sheets without a line."""
    with open(os.path.join(out, "rows.json"), encoding="utf-8") as f:
        d = json.load(f)
    got, bad = read_file(path, d["rows"], log)
    left = [n for q in sorted(sheets or ()) if q < len(d["sheets"]) for n in d["sheets"][q] if n not in got]
    log(f"{len(got)} stretches read, {bad} lines wrong, {len(left)} missing{': ' + ', '.join(map(str, left)) if left else ''}")
    return 1 if bad or left else 0


class Agreed:
    """What two readings say alike at a place, for tools/style_reading.py `compared`: a style both read; "paved" where both
    saw flat paving of two kinds; None else, both marked "differ" where two name what cannot both be. With more readings:
    what two say, and no other two something else."""

    along, seen = R.Reading.along, None

    def __init__(self, *readings):
        self.readings = [r for r in readings if r is not None]

    def at(self, *q):
        got = [r.at(*q) for r in self.readings]
        off = next((g[3] for g in got if g), None)
        if off is None:
            return None
        said = [g for g in got if g and g[0] in R.READ]
        for st in dict.fromkeys(g[0] for g in said):
            two = [g[1] for g in said if g[0] == st]
            if len(two) > 1 and 2 * len(two) > sum(1 for g in said if g[0] == st or [h[0] for h in said].count(g[0]) > 1):    # (two against two is no word)
                return st, "sure" if two.count("sure") > 1 else "likely", "", off
        named = [g[0] for g in got if g and g[0] in (*R.READ, "paved", "other")]
        how = "differ" if any(unlike(x, y) for x in named for y in named) else ""
        return ("paved", how or "likely", "", off) if sum(1 for x in named if x in (*R.PAVED, "paved")) > 1 else (None, how, "", off)

    def twin(self, line, a, b):
        """The other track as those who looked at it say: "differs" if one says so, "same" if two do and none else: one who
        does lays nothing on a track (the review of PR #1553)."""
        said = [r.twin(line, a, b) for r in self.readings]
        return "differs" if "differs" in said else "same" if said.count("same") > 1 else "unseen"


class OfTrack(Agreed):
    """What two readings say alike of the very track asked for. A strip shows the track beside it too, and `Reading.at` gives that one
    the words read of the strip's own: here a reader is heard on a track only where it lies in the axis of the strip, or where
    the same reader saw it laid the same as the one that was read; where one saw it laid otherwise nothing is agreed on (#1545: 63
    facts lay on a track nobody had looked at, the review of PR #1553 of 2026-12-28)."""

    def at(self, *q):
        said = [r.at_twin(*q) for r in self.readings]
        if "differs" in said:
            return None, "differ", "", 0.0
        heard = [r for r, w in zip(self.readings, said) if w in ("own", "same")]
        return heard[0].at(*q) if heard and len(self.readings) == 1 else Agreed(*heard).at(*q)     # (one alone: what he says of this track)


class Own(R.Reading):
    """A reading that speaks of the very tracks its lines follow, not of the one beside them."""

    def at(self, *q):
        g = super().at(*q)
        return g if g and abs(g[3]) <= R.OWN else None


def unlike(x, y):
    """Whether two words for one place cannot both be right: "paved" is any flat paving, "other" none of the styles."""
    return x != y and not ("paved" in (x, y) and {x, y} <= {*R.PAVED, "paved"})


def borne(run, raw):
    """(m of a run that were read as its style, m read as something else), of what was read before gaps were filled (`raw`)."""
    yes = no = 0.0
    for a, b, st, how in raw:
        m = max(0.0, min(b, run[1]) - max(a, run[0]))
        if st == run[2]:
            yes += m
        elif how == "differ" or st in (*R.READ, "paved", "other") and unlike(st, run[2]):
            no += m
    return yes, no


def holds(run, raw):
    """Whether what was read bears a run out by itself: its style over SEEN of it, something else over no more than R.NEAR m
    and a tenth of it. Each run by itself: one that is borne out says nothing of another along the same piece."""
    (yes, no), ln = borne(run, raw), run[1] - run[0]
    return yes >= SEEN * ln and no < R.NEAR + 0.1 * ln


def other_track(p, c, r, readings, *besides):
    """How the tracks beside the one that was read are laid along a run of it: "same" as the run where two say so and nobody
    says otherwise: the `readings` by their word for the track beside theirs, the `besides` by what each read on that track itself."""
    t = p["tracks"][c["track"]]
    said = [q.twin(t, *r[:2]) for q in readings if q is not None]
    for own in besides:
        for x in beside_of(p, c, r) if own is not None else ():
            run, raw = [0.0, x.length, r[2]], own.along(x)
            said.append("same" if holds(run, raw) else "differs" if borne(run, raw)[1] >= R.NEAR + 0.1 * x.length else "unseen")
    return "differs" if "differs" in said else "same" if said.count("same") > 1 else "unseen"


def beside_of(p, c, r):
    """The stretches of a piece's other tracks that lie beside a run of the one that was read."""
    t = p["tracks"][c["track"]]
    q = [t.interpolate(r[0]), t.interpolate(min(r[1], t.length))]
    out = [substring(x, *sorted(x.project(a) for a in q)) for x in p["tracks"] if x is not t]
    return [x for x in out if x.length >= 1.0]


def settle(p, c, mine=(), third=None):
    """(what becomes of a piece's card, why) from what two readers say alike of it (`c`: tools/style_reading.py `compared`
    of `Agreed`): "built" (its card goes), "read" (a fact), "ruled" (setts that read as asphalt), else None and why it stays
    a card. `mine`: the maintainer's answers along it (tools/style_pieces.py `answers_at`); `third`: the same comparison
    with the third reading alone, None where nobody read it a third time."""
    ln = c.get("of") or p["tracks"][c["track"]].length
    seen = sum(borne(r, c["raw"])[0] for r in c["runs"] if r[2])     # (a gap filled is no agreement)
    other = [r for r in c["runs"] if R.against(p["style"], r)]
    lay = written(p, c)
    if any(q[2] for q in mine):
        return None, "answer"
    if c["outcome"] == "unread":     # (nothing agreed on: not seen, or seen and named otherwise by each over a third of it)
        return None, "differ" if sum(b - a for a, b, _, how in c["raw"] if how == "differ") >= ln / 3 else "unseen"
    if seen < SEEN * ln:
        return None, "differ"
    if not other:
        got = "built"
    elif any(r[2] not in (*TRUSTED, "embedded") for r in other):
        return None, "differ"
    elif not lay:
        got = "ruled"
    elif not all(holds(r, c["raw"]) for r in lay):
        return None, "differ"
    elif len(p["tracks"]) > 1 and c["twin"] != "same" and any(r[2] != "embedded" for r in lay):
        return None, "twin"
    else:
        got = "read"
    return (None, "third") if third is not None and against_third(p, c, third) else (got, "")


def written(p, c):
    """The runs of a comparison that are laid otherwise than built: all read so, but asphalt over setts, which stay."""
    return [r for r in c["runs"] if R.against(p["style"], r) and not (p["style"] == "setts" and r[2] == "embedded")]


def its_own(p, c, *sets):
    """Whether each run that would be laid was read by two of the very track it is laid on (`OfTrack`, `holds`, by one of the
    `sets` of readings): a piece whose strip follows the track beside it is held to what is asked of the second track of a
    pair (`other_track`)."""
    raws = [OfTrack(*rs).along(p["tracks"][c["track"]]) for rs in sets]
    return all(any(holds(r, raw) for raw in raws) for r in written(p, c))


def said_other(p, readings):
    """Whether a piece of one track, read on the strip of the track beside it, is laid otherwise than that one as a reader saw it: nothing
    read of the other settles it, not even as it is built."""
    return len(p["tracks"]) == 1 and any(r.at_twin(*q) == "differs" for _, *q in R.samples(p["tracks"][0], 1.0) for r in readings if r is not None)


def in_doubt(p, c):
    """The stretches [(from, to)] of the track a comparison is of that are read by themselves where only the track beside it was read:
    what it would lay, OVER m past each end, or the whole track where it would leave it as it is built."""
    ln, out = p["tracks"][c["track"]].length, []
    for r in written(p, c) or [(0.0, ln)]:
        a, b = max(0.0, r[0] - OVER), min(ln, r[1] + OVER)
        if out and a <= out[-1][1] + JOIN:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def by_itself(p, c, own, own2):
    """The comparison of a piece with two readings of the very track by itself, over its stretches `in_doubt` alone (`of`: their
    metres); None where neither reader was shown them."""
    t, spans = p["tracks"][c["track"]], in_doubt(p, c)
    if not any(r.at(*q) for r in (own, own2) for s, *q in R.samples(t, 2.0) if any(a <= s <= b for a, b in spans)):
        return None
    every = Agreed(own, own2).along(t)
    raw = [[max(r[0], a), min(r[1], b), *r[2:]] for a, b in spans for r in every if min(r[1], b) - max(r[0], a) > 0.01]
    parts = [[r for r in raw if a <= r[0] < b] for a, b in spans]
    how, sure = R.outcome(p["style"], [r for x in parts for r in R.cleaned(x)])
    return {**c, "runs": [r for x in parts for r in R.cores(x)], "raw": raw, "outcome": how, "sure": sure, "of": sum(b - a for a, b in spans), "own": True}


def confirmed(p, c, old):
    """Whether each stretch of asphalt a piece would be laid in is asphalt on the older flights too (`old`: the comparison
    with their reading alone; `holds`)."""
    runs = [r for r in written(p, c) if r[2] == "embedded"]
    if not runs:
        return True
    return old is not None and old["track"] == c["track"] and all(holds(r, old["raw"]) for r in runs)


def against_third(p, c, third, least=R.NEAR):
    """Whether a third reading says something else than two agreed on, over `least` m and a tenth of the piece in all, or of one
    stretch that would be laid otherwise (its asphalt for their setts counts too: the third is no less blind than they)."""
    if third["track"] != c["track"]:
        return False
    no = lambda rs: sum(borne(r, third["raw"])[1] for r in rs if r[2])  # noqa: E731
    return no(c["runs"]) >= least + 0.1 * p["tracks"][c["track"]].length or any(
        no([r]) >= least + 0.1 * (r[1] - r[0]) for r in written(p, c))


WHY = {"answer": "two readings on the flights of April and August 2026 go against an answer of yours",
       "unseen": "looked for twice, on the flights of April and August 2026: neither shows it",
       "differ": "read twice, on the flights of April and August 2026: the two readers do not say the same of enough of it",
       "twin": "read twice, on the flights of April and August 2026: the other track of the two is laid in something else, or was not seen",
       "older": "read as asphalt on both flights of 2026, but not so, or not to be seen, on the flights of 2024 and 2025, where worn setts show their rows",
       "beside": "read on the flights of April and August 2026 only on the track beside it: fewer than two saw this very track, or one saw it laid otherwise",
       "third": "read three times, on the flights of April and August 2026: a third reader saw something else than the first two"}


AGAIN = {"answer": "what they show goes against an answer of yours", "unseen": "too little of it is to be seen",
         "differ": "the readers do not say the same", "unsure": "what it is laid in cannot be told for sure on them",
         "earlier": "the readers say the same, two earlier ones said otherwise", "asphalt": "read as asphalt by both, which waits for your word",
         "looked": "the readers say the same, a last look at the picture does not bear them out", "once": "one reader is sure, a second has not looked"}
READ_AGAIN = "Each track read once more by itself on the flights of April 2024, April and August 2026: "


def once_more(p, mine, a, b, earlier=(), looked=None):
    """(settled as, why not, a comparison) of a waiting piece by the two readings of each of its tracks by itself (`a`, `b`): "built", "read" or
    "ruled" as `settle` says them; the comparison has its stretches to be laid in `lays`, [(track, run)], and each track's runs in `sides`.
    None where nobody read it. A track the second was not shown is judged by the first alone, and then settles nothing ("once").
    `earlier`: the readings before these; `looked`: the last look."""
    if a is None or not any(a.at(*q) for t in p["tracks"] for _, *q in R.samples(t, 2.0)):
        return None
    sides, lays, why, ruled, alone = [], [], [], False, False
    old = OfTrack(*earlier)
    for k, t in enumerate(p["tracks"]):
        second = b if b is not None and any(b.at(*q) for _, *q in R.samples(t, 2.0)) else None
        alone |= second is None
        raw, ln = Agreed(a, second or a).along(t), t.length
        runs = [r for r in R.cores(raw) if r[2]]
        how, sure = R.outcome(p["style"], R.cleaned(raw))
        sides.append({"track": k, "runs": runs, "raw": raw, "outcome": how, "sure": sure})
        alike = sum(r[1] - r[0] for r in raw if r[2] in R.READ)
        no = [r for r in runs if R.against(p["style"], r)]
        lay = [r for r in no if not (p["style"] == "setts" and r[2] == "embedded")]
        ruled |= len(lay) < len(no)
        sure_of = lambda r, of: borne(r, [x for x in raw if x[3] == "sure"])[0] >= SEEN * of  # noqa: E731,B023
        said = lambda r: borne([*r[:2], r[2]], [x for x in old.along(t) if x[2] in R.READ])[1]  # noqa: E731,B023
        if any(q[2] for q in mine(p, sides[-1])):
            why.append("answer")
        elif alike < SEEN * ln:
            why.append("differ" if sum(r[1] - r[0] for r in raw if r[3] == "differ") >= ln / 6 else "unseen")
        elif sum(r[1] - r[0] for r in raw if r[2] in R.READ and r[3] == "sure") < SEEN * ln:
            why.append("unsure")
        elif not all(holds(r, raw) for r in lay):
            why.append("differ")
        elif not all(sure_of(r, r[1] - r[0]) for r in lay):
            why.append("unsure")
        elif any(said(r) >= R.NEAR + 0.1 * (r[1] - r[0]) for r in lay) or not no and any(said(r) >= R.NEAR + 0.1 * ln for r in runs):
            why.append("earlier")
        elif looked is not None and any(borne(r, looked.along(t))[1] >= R.NEAR + 0.1 * (r[1] - r[0]) for r in runs):
            why.append("looked")
        elif any(r[2] == "embedded" for r in lay):
            why.append("asphalt")
        lays += [(k, r) for r in lay]
    c = {**sides[lays[0][0] if lays else 0], "twin": "same", "sides": sides, "lays": lays}
    if why or alone:
        return None, next((w for w in AGAIN if w in why), "once"), c
    return "read" if lays else "ruled" if ruled else "built", "", c


def kept(root=ROOT):
    """(the second reading, the third, that of the older flights, that of the tracks beside those, the two of single tracks by
    themselves, the two of the cards still waiting and the last look at those, each None where nobody read, {one of KEYS: the kept rows}) of KEPT, or None where nothing is kept."""
    path = os.path.join(root, KEPT)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        body = json.load(f)
    out = []
    for key in KEYS:
        rows = body.get(key) or []
        lines = [shapely.LineString(r["line"]) for r in rows]
        z = [ln.length / r["length"] for ln, r in zip(lines, rows)]
        out.append((Own if key in VERY else R.Reading)(lines, {i: [[a * z[i], b * z[i], st, sure, ""] for a, b, st, sure in r["runs"]] for i, r in enumerate(rows)},
                             {i: [[0.0, lines[i].length, {"none": "unseen"}.get(r["other"], r["other"])]] for i, r in enumerate(rows)}) if rows else None)
    for key, r in zip(KEYS, out):
        if r is not None and key in KEYS[6:]:     # (stretches of one track that meet end to end)
            r.seen.ends = {i: ln.length for i, ln in enumerate(r.lines)}
    return *out, body


def verdicts(ps, mine, root=ROOT):
    """[(settled as (`settle`; "ruling": setts by the maintainer's word alone, read as asphalt once), why not, the comparison, the
    rows read there)] of the pieces, the maintainer's answers along each found by
    mine(piece, comparison); None where no second reading is kept."""
    first, got = R.kept(root), kept(root)
    if not first or not got:
        return None
    alone = lambda p, c: (p["style"] == "setts" and settle(p, c, mine(p, c))[0] == "ruled")  # noqa: E731
    second, third, old, beside, own, own2, again, again2, looked, body = got
    all4 = [r for r in (first[0], second, third, old) if r is not None]

    def seen(p, c):     # (the other track by all who looked, whichever of them read this one)
        said = {other_track(p, c, r, (first[0], second, third, old), beside, own, own2) for r in written(p, c)} if len(p["tracks"]) > 1 else ()
        return {**c, "twin": next((w for w in ("differs", "unseen", "same") if w in said), None)}
    two, three, all_ = Agreed(first[0], second), Agreed(first[0], second, third), Agreed(first[0], second, third, old)
    none = [None] * len(ps)
    out = []
    for p, one, c, c3, only, c4, was in zip(ps, R.compared(ps, first[0]), R.compared(ps, two), R.compared(ps, three),
                                            R.compared(ps, third) if third else none, R.compared(ps, all_) if old else none,
                                            R.compared(ps, old) if old else none):
        if not any(second.at(*q[1:]) for q in R.samples(p["tracks"][c["track"]], 5.0)):
            out.append(("ruling", "", one, []) if alone(p, one) else (None, "", c, []))      # (no card when the second reading was made: nobody looked)
            continue
        read, c, c3 = only is not None and only["outcome"] != "unread", seen(p, c), seen(p, c3)
        c4 = c4 and seen(p, c4)
        how, why = settle(p, c, mine(p, c), only if read else None)
        if how is None and why in ("differ", "unseen") and read:
            how, why2 = settle(p, c3, mine(p, c3))
            c, why = c3 if how else c, why2
        if how is None and why in ("differ", "unseen", "third") and was is not None and was["outcome"] != "unread":
            how, why2 = settle(p, c4, mine(p, c4), was)       # (two of the four alike, and the older flights not against them)
            c, why = {**c4, "older": True} if how else c, why if why == "third" else why2
        if how == "read" and not its_own(p, c, (first[0], second), [r for r in (first[0], second, third) if r is not None], all4) or (
                how in ("built", "ruled") and said_other(p, all4)):
            how, why = None, "beside"
        if why == "beside" and own is not None and own2 is not None:     # (this very track read by two more, by itself)
            c5 = by_itself(p, c, own, own2)
            if c5:
                c = seen(p, c5)
                how, why = settle(p, c, mine(p, c))
                was = {"track": c["track"], "raw": OfTrack(old).along(p["tracks"][c["track"]])} if old else None
        if how == "read" and not confirmed(p, c, was):
            how, why = None, "older"
        if how is None and alone(p, one):     # (the ruling asks for no second reading)
            how, why, c = "ruling", "", one
        rows = {}
        for key, r in (("own", own), ("own2", own2), ("older", old)) if c.get("own") else (
                ("second", second), ("third", third), ("older", old)):     # (`beside` tells of the other track)
            for _, *q in R.samples(p["tracks"][c["track"]], 5.0) if r else ():
                g = r.seen.near(*q)
                if g and (abs(g[2]) <= R.OWN or key[:3] != "own"):
                    rows[key, g[0]] = {**body[key][g[0]], "by": key}
        out.append((how, why, c, list(rows.values())))
    before = [r for r in (first[0], second, third, old, beside, own, own2) if r is not None]
    for n, (p, (how, why, c, rows)) in enumerate(zip(ps, out)):     # (the cards still waiting, read once more)
        got = once_more(p, mine, again, again2, before, looked) if how is None else None
        if got and got[0]:
            out[n] = (*got, by_place(p, body, {"again": again, "again2": again2}))
        elif got:
            out[n] = (how, why, {**c, "again": got[1]}, rows)
    return out


def by_place(p, body, readings):
    """The kept rows, each with whose it is (`by`), of the readings that followed a piece's very tracks."""
    rows = {}
    for t in p["tracks"]:
        for key, r in readings.items():
            for _, *q in R.samples(t, 5.0) if r else ():
                g = r.seen.near(*q)
                if g and abs(g[2]) <= R.OWN:
                    rows[key, g[0]] = {**body[key][g[0]], "by": key}
    return list(rows.values())


def once(c, rows):
    """The same of setts that stay by the ruling alone: what the first reading saw, which nobody bears out."""
    return (f"{SP.said(c['runs'])}: read once, on the flight of April 2026; "
            + ("a second reading does not say the same" if rows else "nobody looked a second time") + ", and the ruling asks for none")


def look(c, rows):
    """A settled piece's evidence in words: what two readers saw alike, and what each flight showed."""
    show = lambda k, old=False: "; ".join(dict.fromkeys(r[k] for r in rows if r.get(k) and (r.get("by") == "older") is old))  # noqa: E731
    was = f"; March 2025: {show('april', True)}; April 2024: {show('august', True)}" if show("april", True) else ""
    if "sides" in c:
        said = [SP.said(x["runs"]) for x in c["sides"]]
        return (said[0] if len(set(said)) < 2 else "; ".join(f"track {k + 1}: {x}" for k, x in enumerate(said))) + (
            f"; April 2026: {show('april')}; August 2026: {show('august')}; April 2024: {show('april2024')}")
    return f"{SP.said(c['runs'])}; April 2026: {show('april')}; August 2026: {show('august')}{was}"     # (an older row's names: `OLDER`)


def facts(p, c, card, day):
    """The exact pieces (data/truth.json trackPieces) of what was read otherwise than built, a style each."""
    from geo import Frame
    F = Frame()
    ll = lambda x, y: [round(float(v), 7) for v in F.ll(x, y)]  # noqa: E731
    alone = len(p["tracks"]) > 1 and c["twin"] != "same"   # (asphalt on a track whose other one is laid otherwise, or was not seen)
    out = []
    again = "lays" in c    # (each track by what was read of it alone)
    for k, (a, b, st, sure) in c["lays"] if again else [(c["track"], r) for r in written(p, c)]:
        ends = SP.ends_on(p, k, a, b, ll)
        if alone or again:
            ends = SP.ends_on({**p, "tracks": [p["tracks"][k]]}, 0, a, b, ll)
        out.append({"id": f"{card}-p{len(out)}", "card": card, "style": st, "between": [ends[0][0], ends[0][-1]], "ends": ends, "asRead": True,
                    "drawn": p["style"], "by": SP.laid_by(p), "read": sure,
                    "source": f"{SP.PHOTO} IPR's orthophoto of "
                              + (f"{AGAIN_FLOWN} by two readers apart" if again else f"{FLOWN} and of {OLDER_FLOWN}, two of the four readings alike" if c.get("older") else f"{FLOWN} by two readers apart")
                              + (", this very track by itself" if c.get("own") or again else "")
                              + (f", borne out on those of {OLDER_FLOWN} by another" if st == "embedded" and not c.get("older") else "")
                              + (", the other track seen the same by two" if len(ends) > 1 else "")
                              + (f"; {ASPHALT}" if st == "embedded" else "")
                              + f" (tools/style_second.py), {day} (#1545)"})
    return out


def pieces_of(root=ROOT):
    """(T, the pieces of MIN_CARD m and more, {the card's id: its number}, mine(piece, comparison)) of the checkout's data."""
    from geo import Frame
    F = Frame()
    _, st, T, read = SP.load(root)
    ps = [p for p in SP.pieces(T, st["styles"]) if p["length"] >= SP.MIN_CARD]
    ev = R.evidence(T, read("truth.json"), F, root, notes=True)
    cs = [SP.card(p, F, "") for p in ps]
    SP.own_ids(cs)
    return T, ps, {c["id"]: n for n, c in enumerate(cs)}, lambda p, c: SP.answers_at(p, ev, c)


def write_facts(root=ROOT, day=None, log=print):
    """What is settled otherwise than built into data/truth.json trackPieces: each card's earlier facts of a reading give way,
    an answer of the maintainer never does. A fact that says what it said keeps its day."""
    import pathlib
    import re
    import time
    from cross_level import write_truth
    _, ps, ids, mine = pieces_of(root)
    vs = verdicts(ps, mine, root)
    if vs is None:
        raise SystemExit(f"{KEPT} is missing: --keep writes it")
    path = pathlib.Path(root, "data", "truth.json")
    with open(path, encoding="utf-8") as f:
        sec = json.load(f)["trackPieces"]
    photo = lambda a: str(a.get("source", "")).startswith(SP.PHOTO)  # noqa: E731
    theirs = {a.get("card", a["id"]) for a in sec["answers"] if not photo(a)}
    said = lambda a: (a["id"], a["style"], json.dumps(a["ends"]))  # noqa: E731
    since = {said(a): m[1] for a in sec["answers"] if photo(a) and (m := re.search(r", (\d{4}-\d\d-\d\d) \(#1545\)$", a["source"]))}
    today, new = day or time.strftime("%Y-%m-%d"), []
    for i, n in ids.items():
        for f in facts(ps[n], vs[n][2], i, today) if vs[n][0] == "read" and i not in theirs else ():
            new.append({**f, "source": f["source"].replace(f", {today} (#1545)", f", {since.get(said(f), today)} (#1545)")})
    # (written again; a card again; or settled as it is built, where no fact of the build says so)
    gone = {f["card"] for f in new} | {i for i, n in ids.items() if not vs[n][0] or vs[n][0] != "read" and "piece" not in ps[n]["by"]}
    old = [a for a in sec["answers"] if not (photo(a) and a.get("card") in gone)]
    write_truth(path, {**sec, "note": SP.TRUTH_NOTE, "answers": sorted(old + new, key=lambda a: a["id"])}, "trackPieces")
    log(f"data/truth.json trackPieces: {len(new)} facts read on the photos of {len({f['card'] for f in new})} pieces, {len(old)} others kept")


def third(root=ROOT, out=OUT, log=print):
    """The pieces a third reader reads blind: a FIFTH of what is settled, drawn by their ids' hashes, and those the two
    readers did not agree on or one of them did not see."""
    import review_rule
    _, ps, ids, mine = pieces_of(root)
    vs = verdicts(ps, mine, root)
    done = [i for i, n in ids.items() if vs[n][0] and vs[n][0] != "ruling"]
    pick = review_rule.order(done)[::FIFTH]
    differ = [i for i, n in ids.items() if vs[n][1] == "differ"]
    log(f"{len(pick)} of {len(done)} settled pieces and {len(differ)} the two readings differ on")
    return [ps[ids[i]] for i in (*pick, *differ)], [vs[ids[i]][2] for i in (*pick, *differ)]


def older(root=ROOT, log=print):
    """What a reader of the older flights reads blind, as lines: the asphalt that would be laid, the pieces that are cards because
    the readers differ or a third or the maintainer's answer stands against them, and 18 m of KNOWN answers of setts and of asphalt."""
    import review_rule
    from geo import Frame
    T, ps, ids, mine = pieces_of(root)
    vs, out = verdicts(ps, mine, root), []
    for n in ids.values():
        how, why, c, _ = vs[n]
        ln = ps[n]["tracks"][c["track"]]
        if how == "read" or why == "older":
            out += [substring(ln, a, b) for a, b, st, _ in written(ps[n], c) if st == "embedded"]
        elif why in ("differ", "third", "answer"):
            out.append(ln)
    asked_ = len(out)
    ev = R.evidence(T, SP.load(root)[3]("truth.json"), Frame(), root)
    for st in ("setts", "embedded"):
        of = {e["id"]: e["line"] for e in ev if e["answer"] == st and e["line"].length >= 15}
        out += [substring(of[i], max(0.0, of[i].length / 2 - 9), of[i].length / 2 + 9) for i in review_rule.order(of)[:KNOWN]]
    log(f"{asked_} places to look at again and {len(out) - asked_} answers of the maintainer among them")
    return [{"line": ln} for ln in out]


def besides(root=ROOT, log=print):
    """The other tracks a reader reads blind, as lines: beside each run that would be laid where nobody saw the other track
    laid otherwise but fewer than two saw it the same; and of the maintainer's answers of each style FEW."""
    import review_rule
    from geo import Frame
    T, ps, ids, mine = pieces_of(root)
    vs, out = verdicts(ps, mine, root), []
    for n in ids.values():
        how, why, c, _ = vs[n]
        if (how == "read" or why == "twin") and c["twin"] == "unseen":
            out += [x for r in written(ps[n], c) for x in beside_of(ps[n], c, r)]
    asked_ = len(out)
    ev = R.evidence(T, SP.load(root)[3]("truth.json"), Frame(), root)
    for st in R.READ:
        of = {e["id"]: e["line"] for e in ev if e["answer"] == st and e["line"].length >= 15}
        out += [substring(of[i], max(0.0, of[i].length / 2 - 9), of[i].length / 2 + 9) for i in review_rule.order(of)[-FEW:]]
    log(f"{asked_} stretches of other tracks, {sum(x.length for x in out[:asked_]) / 1000:.1f} km, and {len(out) - asked_} answers of the maintainer among them")
    return [x for ln in out for x in (substring(ln, ln.length * i / k, ln.length * (i + 1) / k) for k in [math.ceil(ln.length / ROW - 0.05) or 1] for i in range(k))]


def owns(root=ROOT, log=print):
    """The tracks two readers read blind, each by itself, as lines: every piece whose neighbour's reading alone would settle it
    (`its_own`, `said_other`; `in_doubt`: what would be laid, and what lies beside it on the other track of a pair), those ASKED, and of the maintainer's answers of each style FEW."""
    import review_rule
    from geo import Frame
    T, ps, ids, mine = pieces_of(root)
    vs = verdicts(ps, mine, root)
    out = []
    for i, n in ids.items():
        p, c = ps[n], vs[n][2]
        if vs[n][1] == "beside" or i in ASKED:
            t = p["tracks"][c["track"]]
            out += [substring(t, a, b) for a, b in in_doubt(p, c)] + [x for a, b in in_doubt(p, c) for x in beside_of(p, c, (a, b))]
    asked_ = len(out)
    ev = R.evidence(T, SP.load(root)[3]("truth.json"), Frame(), root)
    for st in R.READ:
        of = {e["id"]: e["line"] for e in ev if e["answer"] == st and e["line"].length >= 15}
        out += [substring(of[i], max(0.0, of[i].length / 2 - 9), of[i].length / 2 + 9) for i in review_rule.order(of)[FEW:2 * FEW]]
    log(f"{asked_} tracks to read by themselves, {sum(x.length for x in out[:asked_]) / 1000:.1f} km, and {len(out) - asked_} answers of the maintainer among them")
    room = ALONE[0]
    return [x for ln in out for x in (substring(ln, ln.length * i / k, ln.length * (i + 1) / k) for k in [math.ceil(ln.length / room - 0.05) or 1] for i in range(k))]


def figures(root=ROOT, log=print):
    """How the readings stand to each other and to the maintainer's answers, and what they settle."""
    from collections import Counter
    from geo import Frame
    first, got = R.kept(root), kept(root)
    T, ps, ids, mine = pieces_of(root)
    ev = R.evidence(T, SP.load(root)[3]("truth.json"), Frame(), root)
    two = R.judged(ev, Agreed(first[0], got[0]))
    for st in R.READ:
        of = Counter(m["answer"] for m in two if m["read"] == st and m["answer"] in R.READ)
        if of:
            log(f"{st} read by both: the maintainer's answer in {of[st]} of {sum(of.values())}" + "".join(f"; {n} {k}" for k, n in of.items() if k != st))
    if got[2]:
        for m, k in Counter((m["answer"], m["read"]) for m in R.judged(ev, got[2]) if m["answer"] in ("setts", "embedded")).most_common():
            log(f"on the older flights {m[1]} where the maintainer's answer is {m[0]}: {k}")
    vs = verdicts(ps, mine, root)
    log("settled: " + ", ".join(f"{k} {n}" for k, n in Counter(v[0] for v in vs if v[0]).most_common())
        + "; cards left: " + ", ".join(f"{k} {n}" for k, n in Counter(v[1] for v in vs if v[1] and not v[0]).most_common()))
    if got[1]:
        c3 = R.compared(ps, got[1])
        c2 = R.compared(ps, Agreed(first[0], got[0]))
        n = Counter()
        for p, a, b in zip(ps, c2, c3):
            how = settle(p, a, mine(p, a))[0]
            if how and b["outcome"] != "unread":
                n[how, "against" if against_third(p, a, b) else "same"] += 1
        log("the third reading of what the first two settled: " + ", ".join(f"{h} {s} {k}" for (h, s), k in sorted(n.items())))


def keep(root=ROOT, out=OUT, log=print):
    """The readers' lines into KEPT, by place; what is kept of a reading whose sheets are not on this computer stays as it is."""
    import glob
    reading, body = R.kept(root)
    was, both = (kept(root) or [{}])[-1], {}
    for key, folder in (("second", out), ("third", os.path.join(out, "third")), ("older", os.path.join(out, "older")),
                        ("beside", os.path.join(out, "beside")), ("own", os.path.join(out, "own")), ("own2", os.path.join(out, "own")),
                        ("again", os.path.join(out, "again")), ("again2", os.path.join(out, "again")), ("looked", os.path.join(out, "looked"))):
        path = os.path.join(folder, "rows.json")
        if not os.path.exists(path):
            if was.get(key):
                both[key] = was[key]
            continue
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        rows, lines = d["rows"], [shapely.LineString(q) for q in d["lines"]] if "lines" in d else reading.lines
        got = {}
        for name in sorted(glob.glob(os.path.join(folder, "read2" if key in ("own2", "again2") else "read", "*.jsonl"))):
            got.update(read_file(name, rows, log)[0])
        both[key] = []
        for n, r in sorted(got.items()):
            k, a, b = rows[n]
            ln = substring(lines[k], a, b)
            both[key].append({"line": [[round(x, 1), round(y, 1)] for x, y in ln.simplify(0.05).coords], "length": round(ln.length, 1),
                              "runs": [[x, y, st, sure] for x, y, st, sure, *_ in r["runs"]], "other": r["other"],
                              **{q: r[q] for q in ("april", "august", "april2024", "note") if r.get(q)}})
        log(f"{key}: {len(got)} of {len(rows)} stretches, {sum(r['length'] for r in both[key]) / 1000:.0f} km")
    about = ("What the track of the style cards is laid in, read by eye (Claude) a second time on two flights of IPR's orthophoto by readers who "
             "knew neither the first reading nor what is built (tools/style_second.py, #1545); `third` a blind third reading of a fifth of "
             "what the two settled and of what they did not agree on; `older` a blind reading of the leaf-off flights of 2024 and 2025; `beside` one of the tracks beside those, where fewer than two had seen them; `own` and `own2` two blind readings, apart, of single tracks "
             "whose neighbour alone had been read, each track by itself on the picture; `again` and `again2` two more, apart, of each track of the cards still waiting, on the flight of April 2024 too; `looked` a last look, not blind, at what those two would lay. Each stretch by its line in city metres, `runs` in metres along it.")
    with replacing(os.path.join(root, KEPT), "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n" + f' "about": {json.dumps(about)},\n "flown": {json.dumps(FLOWN)}')
        for key, rows in both.items():
            f.write(f',\n "{key}": [\n' + ",\n".join("  " + json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n ]")
        f.write("\n}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--pictures", action="store_true", help="draw the sheets")
    ap.add_argument("--fetch", action="store_true", help="ask IPR for the tiles the cache has not")
    ap.add_argument("--only", type=R.numbers, help="sheets, as 0-40,55")
    ap.add_argument("--third", action="store_true", help="which stretches a third reads, into third/; with --pictures their sheets")
    ap.add_argument("--older", action="store_true", help="the asphalt and the unsure on the flights of 2024 and 2025, in older/; with --pictures")
    ap.add_argument("--beside", action="store_true", help="the other tracks only one reader looked at, in beside/; with --pictures")
    ap.add_argument("--own", action="store_true", help="the single tracks whose neighbour alone was read, each by itself, in own/; with --pictures")
    ap.add_argument("--keep", action="store_true", help="the readers' lines into " + KEPT.replace(os.sep, "/"))
    ap.add_argument("--facts", action="store_true", help="what is settled otherwise than built into data/truth.json")
    ap.add_argument("--figures", action="store_true", help="the readings against each other and the answers")
    ap.add_argument("--check", metavar="FILE", help="a reader's file held to the rules")
    ap.add_argument("--sheets", type=R.numbers, help="... and the sheets it is to have read, as 0-35")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.pictures:
        pictures(a.fetch, a.only, again=a.third, old=a.older, beside=a.beside, own=a.own)
    elif a.keep:
        keep()
    elif a.facts:
        write_facts()
    elif a.figures:
        figures()
    elif a.third and not a.check:
        listed(os.path.join(OUT, "third"), R.kept()[0], *third(), [])
    elif a.check:
        return check(a.check, a.sheets, os.path.join(OUT, *(k for k in KEYS if getattr(a, k, False))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
