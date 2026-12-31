# SPDX-License-Identifier: AGPL-3.0-or-later
"""An independent blind re-read of the railways' reading (#1619): a folder of its own with the sample's pictures, the questions and the answers' form
and nothing a first reader or a detector found, and the comparison of what comes back. The first reading: tools/railway_reading.py and
tools/railway_marks.py; what the re-read found: docs/research/railway-reading-2026-12.md.

    python -P -E tools/railway_blind.py --package DIR --seed N [--times 3] [--but FILE]   # DIR must be empty; the key stays in reports/railway-reading/blind/
    python -P -E tools/railway_blind.py --package DIR --of FILE                           # not a sample: {"track": [n], "yard": [n], "yellow": [n]}, batches in the file's order
    python -P -E tools/railway_blind.py --check DIR/read/R-P01.json                       # a reader's file held to the rules (all the readers run)
    python -P -E tools/railway_blind.py --compare DIR [--differ FILE]                     # against the first reading, per class; each difference a line of JSON
    python -P -E tools/railway_blind.py --confirm DIR [DIR ...] [--third DIR] [--keep FILE] [--settled FILE]             # the first reading's weak records: what second readers say, and a third of both
    python -P -E tools/railway_blind.py --pack DIR FILE                                   # the answers, the plan and the key in one file

**The sample** is `times` the numbers of railway_reading.BLIND, of the pictures neither the calibration nor the second reader had. The yellow plates are
asked for on some of its rows, by readers of their own; the fouling point markers on sheets of turnouts, some where the detector was sure and some where
a reader had to say, in no order that tells which. `--but`: {"pictures": [n], "spots": [[x, y]]}, what the detectors were set on, left out of these two.
The folder's plan holds each picture's number, size and rows and no place, name or anything of OSM's.
"""
import argparse
import glob
import gzip
import hashlib
import json
import math
import os
import random
import shutil
import sys
from collections import Counter, defaultdict

import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import railway_marks as M  # noqa: E402
import railway_reading as R  # noqa: E402
import support_reading as SR  # noqa: E402
import trolleybus_reading as TR  # noqa: E402

LETTER = "R"
READINGS = os.path.join(R.RAW, "readings.json.gz")
YELLOW = {"track": 30, "yard": 15}  # pictures of the sample whose rows are asked for yellow plates too
SPOTS = {"photo": 96, "reader": 48}  # turnouts where the detector was sure, and where a reader said
SHEETS = 8001                       # the first sheet's number
BATCH = {"platform": 10, "track": 10, "crossing": 12, "yard": 10, "yellow": 9, "marks": 6}
NAMES = {"platform": "P", "track": "T", "crossing": "X", "yard": "Y", "yellow": "E", "marks": "K"}
SET = {"platform": "P (platforms)", "track": "T (main tracks)", "crossing": "X (level crossings)", "yard": "Y (sidings and yards, read by the words of set T)"}
THINGS = ("plate", "small", "other")
SAME_PLATE = 1.2                    # m between a detector's plate and a reader's
OSM_NEAR = 4.0                      # m from a signal's foot to OSM's node on the track, at most
SAME_MARK = 1.1                     # m between two readers' markers, or a detector's and a reader's

YELLOW_BRIEF = """# Yellow plates between the rails (set E)

You look at orthophoto pictures of railways in Prague. Read them yourself with the Read tool and read the metres off the rulers and the yellow dots (each 5 m; the dots are drawn, not on the ground) by eye, to 0.3 m or so. No scripts, no crops.
A picture has up to three rows, `a` at the top, then `b`, `c`: `u` is metres from the row's left edge, `v` metres up from its middle line. `NNNN.jpg` is April 2026, `NNNN.other.jpg` August 2026: open both.

Write every yellow or orange thing that lies BETWEEN THE TWO RAILS of a track, near the track's middle, on any track of the row: [u, v, what, sure].
- what: `plate` a bright yellow rectangle, about as long as broad, up to a metre or so, lying across one or two sleepers; `small` a small or narrow orange or yellow thing, clearly less than a plate; `other` paint, leaves, a cover, a vehicle's part: say in the note what it looks like.
- sure: `high`, `medium` or `low`. Only what you see; [] where there is none, as on many rows.

{"reader": "R", "batch": "E01", "pictures": [{"n": 1012, "rows": {"a": {"yellow": [[4.6, -14.6, "small", "high"]], "note": ""}, "b": {"yellow": [], "note": ""}}}]}
"""

MARKS_BRIEF = """# Fouling point markers (set K)

Each picture has eight places, `a` to `h` (a b in the first line, c d in the second and so on), each 24 m along the tracks and 9 m across, with its own rulers: u from the left edge, v up from the middle, metres.

Where two tracks part, a **fouling point marker** may lie on the ground between them: a short bar across the gap, about 1.2 m long and 0.2 to 0.3 m wide, white with black stripes. From above it looks like three white dots one
above the other, or one white bar; in both photos it lies at the same spot. Not one: a lamp, a cabinet, a sleeper's end, a white stone or bag, a single dot. Not every place has one.

NNNN.jpg is April 2026, NNNN.other.jpg August 2026. Read both of each with the Read tool, by eye: no scripts, no crops.

{"reader": "R", "batch": "K01", "pictures": [{"n": 8001, "places": {"a": [[12.1, 0.6, "dots", "high"]], "b": [], "c": "hidden"}}]}: u and v of its middle (to 0.3 m), look `dots`, `bar` or `?`, sure `high`, `medium` or `low`.
Every marker you see in the place, usually one or none; [] where there is none. Where something hides the ground between the tracks, or the picture shows no turnout there, the word "hidden" in place of the list.
"""

TASK = """You are reader R of orthophoto pictures of railways in Prague. Your instructions are in the file {brief} : read it first, in full, and follow it exactly.

Your batch is {batch}{which}. The pictures' folder is {folder}/ . Your pictures are {ns} (files NNNN.jpg there{other}).

Your file is {file} with "reader": "R", "batch": "{batch}". Write it with the Write tool and mend it with Edit. Open nothing else: no other file in read/ or tasks/, nothing in any other folder.

The check, to run at the end (and the only command you run):
cd {folder} && python -P -E {root}/tools/railway_blind.py --check {file}

Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable.
"""

README = """# Blind re-read of Prague's railways: the sample (#1619)

{pictures} pictures and {sheets} sheets of eight turnouts each, for a session that has not seen the first reading. Seed {seed}, `times` {times}; made by `tools/railway_blind.py --package` of branch `1619-railways-read`.
Nothing in this folder says what a first reader or a detector found, nor where a picture lies.

**Do not open before your answers are in**: `docs/research/railway-reading-2026-12.md`, PR #1621 and its comments, issue #1619's comments, the store's `railway-reading-*` packs, and anything in the worktree `prague-transport-sim-1619`. The check runs a tool there; nobody has to read it.

## What to do

1. Start one reader for each file in `tasks/` ({tasks} of them), with nothing but this prompt: "Read the file {folder}/tasks/R-P01.md and do exactly what it says: it is your whole task." Opus 5.6 only (`model: "opus"`), effort medium. They do not depend on each other.
2. Each writes `read/R-<batch>.json` and holds it to the rules itself. When all are back run the check over all of them: `for f in {folder}/read/*.json; do python -P -E {root}/tools/railway_blind.py --check $f; done`. Each must say `0 with something wrong`; a reader mends its own file by looking again.
3. Write `runs.json`: {{"R-P01": tokens, ...}} as the harness reports them, and anything out of the ordinary as "notes".
4. Seal it: `cd {folder} && sha256sum read/*.json > sealed.txt`. Change nothing after that, and say on the issue that it is sealed: `python -I tools/session.py tell 1619 "..."`.

You need not judge or correct the answers, and please do not look a picture up in the first reading. The session of #1619 compares.

## What is asked

| Tasks | Set | Pictures | Instructions |
|---|---|---:|---|
{table}

The answers' form stands in the instructions, set by set, and an empty one in `form/`.
"""


def bare(p):
    """A picture of the plan as the folder has it: what the rules need and no place."""
    return {"n": p["n"], "set": p["set"], "row": p.get("row") or p["size"], **({"size": p["size"]} if "size" in p else {}), **({"rows": [{} for _ in p["rows"]]} if "rows" in p else {})}


def brief(text):
    """The first readers' instructions without what points to their results."""
    head, rest = text.split("\n## For every set\n", 1)
    return head.split("\n")[0] + "\n\n## For every set\n" + rest


def spots(marks, but, rnd):
    """Turnouts by who said what is there first, in an order that does not tell."""
    far = [m for m in marks if not any(math.dist(m["due"], q) < 0.5 for q in but)]
    out = []
    for who, k in SPOTS.items():
        them = [m for m in far if (m["by"] == "photo") == (who == "photo")]
        out += rnd.sample(them, min(k, len(them)))
    rnd.shuffle(out)
    return out


def key_of(folder, out=R.OUT):
    """Where the key of a folder's package is: the first sample's is key.json, a package of named pictures has its folder's name."""
    own = os.path.join(out, "blind", os.path.basename(os.path.abspath(folder)) + ".key.json")
    return own if os.path.exists(own) else os.path.join(out, "blind", "key.json")


def package(folder, seed, times, but, out=R.OUT, log=print, of=None):
    if os.path.exists(folder) and os.listdir(folder):
        raise SystemExit(f"railway_blind: {folder} is not empty")
    at = lambda *k: os.path.join(folder, *k)   # noqa: E731
    for k in ("read", "tasks", "form"):
        os.makedirs(at(k), exist_ok=True)
    plan, held = SR.load(os.path.join(out, "plan.json")), SR.load(os.path.join(out, "draws.json"))
    by, first = {p["n"]: p for p in plan["pictures"]}, SR.reader("A", out)
    drawn = R.sample(plan, held, set(first), seed, times) if of is None else {k: [n for n in v if n in first] for k, v in of.items() if v}
    rnd = random.Random(f"{seed} marks")
    chosen, made = [], []
    if of is None:
        drawn["yellow"] = sorted(n for which, k in YELLOW.items() for n in rnd.sample([n for n in drawn[which] if n not in but.get("pictures", ())], k))
        marks, where = SR.load(os.path.join(out, "marks.json"))["markers"], {tuple(q["at"]): q for q in SR.load(os.path.join(out, "marks", "spots.json"))}
        chosen = spots(marks, but.get("spots", ()), rnd)
        made = M.as_pictures([where[tuple(m["due"])] for m in chosen], SHEETS)
        drawn["marks"] = [p["n"] for p in made]
        M.draw(made, folder)
    ours = sorted({n for which, ns in drawn.items() if which != "marks" for n in ns})
    for n in ours:
        for end in ("", ".other"):
            if os.path.exists(p := os.path.join(out, f"{n:04d}{end}.jpg")):
                shutil.copyfile(p, at(f"{n:04d}{end}.jpg"))
    SR.save(at("plan.json"), {"pictures": [bare(by[n]) for n in ours] + [bare(p) for p in made]})
    with open(os.path.join(ROOT, "docs", "research", "railway-reading.md"), encoding="utf-8") as f:
        texts = {"railways.md": brief(f.read()), "yellow.md": YELLOW_BRIEF, "markers.md": MARKS_BRIEF}
    for name, text in texts.items():
        with open(at(name), "w", encoding="utf-8") as f:
            f.write(text)
    batches, table = {}, []
    for which, ns in drawn.items():
        names, doc = [], {"yellow": "yellow.md", "marks": "markers.md"}.get(which, "railways.md")
        for i in range(0, len(ns), BATCH[which]):
            name, them = f"{NAMES[which]}{i // BATCH[which] + 1:02d}", sorted(ns[i:i + BATCH[which]])
            batches[name] = {"set": which, "pictures": them}
            names.append(name)
            with open(at("tasks", f"R-{name}.md"), "w", encoding="utf-8") as f:
                f.write(TASK.format(brief=at(doc), batch=name, which=f", set {SET[which]}" if which in SET else "", folder=folder, ns=", ".join(f"{n:04d}" for n in them), root=ROOT,
                                    other=", which holds both months" if which == "crossing" else " and NNNN.other.jpg for August", file=at("read", f"R-{name}.json")))
            SR.save(at("form", f"R-{name}.json"), {"reader": LETTER, "batch": name, "pictures": [{"n": n} for n in them]})
        table.append(f"| R-{names[0]} to R-{names[-1]} | {SET.get(which, {'yellow': 'E (yellow plates, on pictures of T and Y)', 'marks': 'K (fouling point markers)'}.get(which))} | {len(ns)} | `{doc}` |")
    SR.save(at("batches.json"), batches)
    with open(at("README.md"), "w", encoding="utf-8") as f:
        f.write(README.format(pictures=len(ours), sheets=len(made), seed=seed, times=times, tasks=len(batches), folder=folder, root=ROOT, table="\n".join(table)))
    os.makedirs(os.path.join(out, "blind"), exist_ok=True)
    SR.save(os.path.join(out, "blind", "key.json" if of is None else os.path.basename(folder) + ".key.json"), {"seed": seed, "times": times, "but": but, "drawn": drawn, "sheets": made, "markers": chosen})
    log(f"{folder}: {', '.join(f'{k} {len(v)}' for k, v in drawn.items())}; {len(batches)} tasks")
    return drawn


# ---------------------------------------------------------------------------------------------------------------------
# the answers

def yellow_problems(r, p):
    names = "abcdef"[:len(p["rows"])]
    if set(r.get("rows", {})) != set(names) or any(not isinstance(x.get("yellow"), list) for x in r["rows"].values()):
        return [f"rows: one entry for each of {list(names)}, each with its yellow"]
    return [f"row {k}: yellow: [u, v, one of {THINGS}, sure], not {q}" for k, x in r["rows"].items() for q in x["yellow"]
            if not (isinstance(q, list) and len(q) == 4 and TR.place(q[:2], *p["row"][:2]) and q[2] in THINGS and q[3] in SR.SURE)]


def check(path, log=print):
    """How many records of a reader's file are not by the rules."""
    folder = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    plan, doc = SR.load(os.path.join(folder, "plan.json")), SR.load(path)
    batch = SR.load(os.path.join(folder, "batches.json"))[os.path.basename(path)[2:-5]]
    if batch["set"] == "marks":
        bad = M.checked(doc, [p for p in plan["pictures"] if p["n"] in batch["pictures"]], log)
    elif batch["set"] == "yellow":
        by, bad = {p["n"]: p for p in plan["pictures"]}, 0
        for r in doc["pictures"]:
            wrong = yellow_problems(r, by[r["n"]]) if r.get("n") in batch["pictures"] else ["no such picture"]
            for w in wrong:
                log(f"{r.get('n')}: {w}")
            bad += bool(wrong)
        log(f"{len(doc['pictures'])} records, {bad} with something wrong")
    else:
        return R.checked(path, plan, batch["pictures"], log, before=set())
    left = set(batch["pictures"]) - {r.get("n") for r in doc["pictures"]}
    if left:
        log(f"not read yet: {sorted(left)}")
    return bad + len(left)


def answers(folder, which):
    """{picture: record} of the blind readers' files of the sets named."""
    batches = SR.load(os.path.join(folder, "batches.json"))
    return {r["n"]: r for p in sorted(glob.glob(os.path.join(folder, "read", "R-*.json"))) if batches[os.path.basename(p)[2:-5]]["set"] in which for r in SR.load(p)["pictures"]}


def first_reading(out=R.OUT, who=("A", "S")):
    """A reader's records (the first's), with the signals of the second pass where the first did not ask for them."""
    got, seen = (SR.reader(k, out) for k in who)
    for n, r in seen.items():
        for k, x in r["rows"].items():
            if n in got and "signals" not in got[n]["rows"][k]:
                got[n]["rows"][k]["signals"] = x["signals"]
    return got


def met(one, two, far, note):
    """Of each of two lists of [u, v, word, sure], by its own `sure`, how many the other has: note(side, sure, has, thing)."""
    got = SR.pairs([q[:2] for q in one], [q[:2] for q in two], far)
    for side, them in enumerate((one, two)):
        hit = {g[side] for g in got}
        for i, q in enumerate(them):
            note(side, q[3], i in hit, q)
    return got


def things(x):
    """A row's feet and signals as [u, v, word, sure]."""
    return {"supports": [[*f, s[0], s[-1]] for s in x.get("supports", ()) for f in R.feet(s) if 1 <= f[0] <= R.ROW[0] - 1], "signals": [[q[1], q[2], q[0], q[5]] for q in x.get("signals", ())]}


def compare(folder, out=R.OUT, log=print):
    """The blind answers against the first reading: the fields of railway_reading.agree, then per thing whether the other has it, by how sure its reader was;
    the plates and the markers against what is kept of them. The differences, each with its place."""
    plan, key = SR.load(os.path.join(out, "plan.json")), SR.load(key_of(folder, out))
    first, blind = first_reading(out), answers(folder, R.SETS)
    result = {"fields": R.agree(first, blind, plan, log=log)}
    n, differ, by = defaultdict(Counter), [], {p["n"]: p for p in plan["pictures"]}
    said = ("the first reading's", "the blind reader's")

    def tell(what, p, k, v):
        def note(side, sure, has, q):
            n[f"{what}: {said[side]}, {sure}"][has] += 1
            if what.endswith("signals"):
                n[f"signals by kind: {q[2]}, {said[side]}, {sure}"][has] += 1
            if not has:
                differ.append({"what": what, "picture": p["n"], "row": k, "of": "AR"[side], "uv": q[:2], "at": R.located(v, q), "word": q[2], "sure": sure})
        return note
    for num, r in sorted(blind.items()):
        p, a = by[num], first[num]
        if p["set"] not in R.ROWED:
            for f in ("q", "way", "barrier", "deck", "tracks") if p["set"] == "crossing" else ("q", "surface"):
                if a.get(f) != r.get(f):
                    differ.append({"what": f"{p['set']}: {f}", "picture": num, "A": a.get(f), "R": r.get(f)})
            if p["set"] == "platform":
                for f in ("from", "to"):
                    if bool(a[f]) != bool(r[f]) or a[f] and abs(R.chained(p, a[f]) - R.chained(p, r[f])) > 2:
                        differ.append({"what": f"platform: {f}", "picture": num, "A": a[f], "R": r[f]})
                if len(a["roofs"]) != len(r["roofs"]):
                    differ.append({"what": "platform: roofs", "picture": num, "A": a["roofs"], "R": r["roofs"]})
            continue
        for k, v in zip("abcdef", TR.views(p)):
            x, y = a["rows"][k], r["rows"][k]
            if "unreadable" in (x["q"], y["q"]):
                if x["q"] != y["q"]:
                    differ.append({"what": "row: q", "picture": num, "row": k, "A": x["q"], "R": y["q"]})
                continue
            for i, j, _ in SR.pairs([(0.0, q[0]) for q in x["tracks"]], [(0.0, q[0]) for q in y["tracks"]], 2.0):
                s, t = x["tracks"][i], y["tracks"][j]
                if "?" not in (s[1], t[1]):
                    n[f"{p['set']}: the bed alike, the first said {s[1]}, {s[3]}"][s[1] == t[1]] += 1
                    if s[1] != t[1]:
                        differ.append({"what": "bed", "picture": num, "row": k, "A": s, "R": t})
            one, two = things(x), things(y)
            for what, far in (("supports", R.SAME_MAST), ("signals", R.SAME_SIGNAL)):
                met(one[what], two[what], far, tell(f"{p['set']} {what}", p, k, v))
    plates, seen = SR.load(os.path.join(out, "marks", "plates.json")), answers(folder, ("yellow",))
    for num, r in sorted(seen.items()):
        for k, v in zip("abcdef", TR.views(by[num])):
            mine = [[*(float(c) for c in v.uv(*q["at"])), "plate" if q["m2"] >= M.PLATE else "small", q["flights"]] for q in plates.get(str(num), ()) if q["row"] == k]
            met(mine, [q for q in r["rows"][k]["yellow"] if q[2] != "other"], SAME_PLATE, tell("plates", by[num], k, v))
    seen, i = answers(folder, ("marks",)), 0
    for p in key["sheets"]:
        for k, v in zip("abcdefgh", TR.views(p)):
            m, i = key["markers"][i], i + 1
            if p["n"] not in seen:
                continue
            got, who = seen[p["n"]]["places"][k], "the detector" if m["by"] == "photo" else "a reader" if m["by"] else "nobody"
            mid = [] if got == "hidden" else got
            if got == "hidden" or m["by"] is None:
                n[f"markers: hidden to the blind reader or to the first, {who} had {'one' if m['at'] else 'none'} (a count)"][True] += 1
            elif m["at"]:
                has = any(math.dist(v.uv(*m["at"]), q[:2]) <= SAME_MARK for q in mid)
                n[f"markers: one by {who}, the blind reader has it"][has] += 1
                if not has:
                    differ.append({"what": "marker", "picture": p["n"], "row": k, "A": [round(float(c), 2) for c in v.uv(*m["at"])], "R": got, "by": m["by"]})
            else:
                has = any(abs(q[1]) < 1.5 for q in mid)
                n[f"markers: none by {who}, none to the blind reader"][not has] += 1
                if has:
                    differ.append({"what": "marker", "picture": p["n"], "row": k, "A": None, "R": got, "by": m["by"]})
    result["things"] = {k: (c[True], c[True] + c[False]) for k, c in sorted(n.items())}
    for k, (a, b) in result["things"].items():
        log(f"  {k}: {a} of {b}")
    return result, differ


def weak(x):
    """What of a row no build takes on one reader's word: [(class, record, its place)]: beds read `low`, dwarf signals and signals read `low`."""
    return ([("bed", t, (0.0, t[0])) for t in x["tracks"] if t[3] == "low"]
            + [("dwarf" if q[0] == "dwarf" else "signal low", q, tuple(q[1:3])) for q in x.get("signals", ()) if q[0] == "dwarf" or q[5] == "low"])


def again(kind, q, at, row):
    """Whether another reader's row has a weak record too: True, False, or None where that reader could not say. Of a bed: the same word at the same track;
    of a signal: a foot at the same spot."""
    if row is None or row["q"] == "unreadable":
        return None
    if kind == "bed":
        near = min((t for t in row["tracks"] if abs(t[0] - q[0]) <= 2.0), key=lambda t: abs(t[0] - q[0]), default=None)
        return None if near is None or "?" in (near[1], q[1]) else near[1] == q[1]
    return any(math.dist(at, s[1:3]) <= R.SAME_SIGNAL for s in row.get("signals", ()))


def by_osm(rows, nodes, log=print):
    """Whether local OSM, which no reader saw, has a signal within OSM_NEAR of each weak signal's foot (`osm`), and how often it has one by chance: the
    same places moved 8 to 20 m aside. OSM's node lies on the track, the foot beside it."""
    tree, rnd, n = shapely.STRtree([shapely.Point(q) for q in nodes]), random.Random(1), defaultdict(Counter)
    near = lambda at: len(tree.query(shapely.Point(at), predicate="dwithin", distance=OSM_NEAR)) > 0   # noqa: E731
    for r in rows:
        if r["what"] == "bed":
            continue
        r["osm"] = near(r["at"])
        name = f"{r['what']}, {({True: 'confirmed', False: 'contradicted'}).get(r['confirmed'], 'open')}"
        n[name][r["osm"]] += 1
        for _ in range(20):
            far, turn = rnd.uniform(8, 20), rnd.uniform(0, 2 * math.pi)
            n[name + ", moved aside"][near((r["at"][0] + far * math.cos(turn), r["at"][1] + far * math.sin(turn)))] += 1
    for k, c in sorted(n.items()):
        log(f"  {k}: a signal of OSM's within {OSM_NEAR:g} m at {c[True]} of {c[True] + c[False]} ({c[True] / (c[True] + c[False]):.0%})")
    return n


def keep(path, folders, weak_, plates):
    """All folders' answers with their plans, batches, seals and runs, and what came of them, in one file."""
    doc = {"weak": weak_, "plates": plates, "folders": {}}
    for folder in folders:
        got = {"read": {os.path.basename(p): SR.load(p) for p in sorted(glob.glob(os.path.join(folder, "read", "*.json")))}}
        for name in ("plan.json", "batches.json", "runs.json", "sealed.txt"):
            if os.path.exists(p := os.path.join(folder, name)):
                with open(p, encoding="utf-8") as f:
                    got[name] = f.read()
        doc["folders"][os.path.basename(os.path.abspath(folder))] = got
    return SR.squeezed(path, doc)


def settled(readings, sha, weak_, plates):
    """What later readers and OSM say of the reading's weak records, list by list in the readings' own order (tools/sources.py `settled` puts it on them):
    `beds` {row's number: [for each track true, false, or null: not asked or nobody could say]}, `signals` {number: {"osm", "second"}}, `plates` a word for
    each; `plates_alone` what a reader alone has. `of`: the readings' SHA-256, for the numbers hold for that file only."""
    beds, feet = defaultdict(list), [w for w in weak_ if w["what"] != "bed"]
    for w in weak_:
        if w["what"] == "bed":
            beds[w["picture"], w["row"]].append(w)
    doc = {"format": 1, "of": sha, "beds": {}, "signals": {}, "plates": [None] * len(readings["plates"]), "plates_alone": [q for q in plates if "confirmed" not in q]}
    for i, r in enumerate(readings["rows"]):
        low = [t for t in r["tracks"] if t[-1] == "low"]
        if low:                                                     # (both in the reader's order; the place is mid-row there, at the row's end here)
            them = beds[r["picture"], r["row"]]
            if [t[2] for t in low] != [w["first"][1] for w in them]:
                raise SystemExit(f"railway_blind: {r['picture']} {r['row']}: the readings' `low` tracks are not the first reader's")
            said = iter(them)
            doc["beds"][str(i)] = [next(said)["confirmed"] if t[-1] == "low" else None for t in r["tracks"]]
    for i, r in enumerate(readings["signals"]):
        them = [w for w in feet if r.get("at") and (r["k"] == "dwarf" or r["sure"] == "low") and math.dist(w["at"], r["at"]) < 0.05]
        if them:
            said = [w["confirmed"] for w in them]
            doc["signals"][str(i)] = {"osm": any(w["osm"] for w in them), "second": True if True in said else False if False in said else None}
    word = {(q["picture"], *q["at"]): q["confirmed"] for q in plates if "confirmed" in q}
    for i, r in enumerate(readings["plates"]):
        doc["plates"][i] = word.get((r["picture"], *r["at"]))
    return doc


def once(alone):
    """Plates a reader alone has, each place once."""
    out = []
    for q in alone:
        if not any(math.dist(q["at"], m["at"]) <= SAME_PLATE for m in out):
            out.append(q)
    return out


def confirmed(second, third=None, out=R.OUT, log=print):
    """Each weak record of the first reading with what a second reader says of it, and how far two who agree can be trusted: by the third readers alone.
    `second`, `third`: folders of this tool's; the first reading's own second reader (B) counts as a second one."""
    first, other = first_reading(out), first_reading(out, ("B", "U"))
    for folder in second:
        other.update(answers(folder, R.ROWED))
    last, plan = answers(third, R.ROWED) if third else {}, {p["n"]: p for p in SR.load(os.path.join(out, "plan.json"))["pictures"]}
    n, m, rows = defaultdict(Counter), defaultdict(Counter), []
    for num, a in sorted(first.items()):
        p = plan[num]
        if p["set"] not in R.ROWED:
            continue
        for k, v in zip("abcdef", TR.views(p)):
            if a["rows"][k]["q"] == "unreadable":
                continue
            for kind, q, at in weak(a["rows"][k]):
                two = again(kind, q, at, other[num]["rows"][k]) if num in other else None
                name = f"{p['set']}: {kind}"
                n[name]["nobody asked" if num not in other else {True: "confirmed", False: "contradicted", None: "open"}[two]] += 1
                rows.append({"what": kind, "set": p["set"], "picture": num, "row": k, "at": R.located(v, at), "first": q, "confirmed": two})
                if num in last and two is not None:
                    three = again(kind, q, at, last[num]["rows"][k])
                    m[f"{name}, {'two agree' if two else 'two differ'}"][three] += 1
                    rows[-1]["third"] = three
    for k, c in sorted(n.items()):
        log(f"{k}: {dict(c)}")
    for k, c in sorted(m.items()):
        log(f"  {k}: the third has the first's {c[True]} of {c[True] + c[False]}, could not say {c[None]}")
    by_osm(rows, [q["node"] for q in SR.load(os.path.join(out, "plan.json"))["signals"]], log)
    return n, m, rows


def plates_seen(folder, out=R.OUT, log=print):
    """Each plate kept, on the pictures a reader of plates had, with whether there is one to the reader; and what the reader alone calls a plate, `high` or
    `medium`, each place once. A plate counts as seen where the reader has one on any of the pictures that show the place."""
    plan, kept = {p["n"]: p for p in SR.load(os.path.join(out, "plan.json"))["pictures"]}, SR.load(os.path.join(out, "marks.json"))["plates"]
    asked = answers(folder, ("yellow",))
    seen = [(R.located(v, q), q, num, k) for num, r in sorted(asked.items()) for k, v in zip("abcdef", TR.views(plan[num])) for q in r["rows"][k]["yellow"] if q[2] != "other"]
    rows, n, near = [], defaultdict(Counter), lambda at: any(math.dist(at, q[0]) <= SAME_PLATE for q in seen)
    for q in kept:
        if q["picture"] in asked:
            hit = near(q["at"])
            n[f"plates, {'both flights' if q['flights'] == 'both' else 'one flight'}"][hit] += 1
            rows.append({"what": "plate", "picture": q["picture"], "row": q["row"], "at": q["at"], "flights": q["flights"], "confirmed": hit})
    alone = []
    for at, q, num, k in seen:
        if q[2] == "plate" and q[3] != "low" and not any(math.dist(at, m["at"]) <= SAME_PLATE for m in kept) and not any(math.dist(at, m["at"]) <= SAME_PLATE for m in alone):
            alone.append({"what": "plate, the reader alone", "picture": num, "row": k, "at": at, "sure": q[3]})
    for k, c in sorted(n.items()):
        log(f"{k}: the reader sees {c[True]} of {c[True] + c[False]}")
    if asked:
        log(f"plates the reader alone has, high or medium: {len(alone)} on {len({q['picture'] for q in alone})} of {len(asked)} pictures")
    return n, rows + alone


def pack(folder, path, out=R.OUT):
    """The answers with the folder's plan, tasks' batches, seal and runs, the key, and the comparison."""
    doc = {"read": {os.path.basename(p): SR.load(p) for p in sorted(glob.glob(os.path.join(folder, "read", "*.json")))}, "plan": SR.load(os.path.join(folder, "plan.json")),
           "batches": SR.load(os.path.join(folder, "batches.json")), "key": SR.load(key_of(folder, out))}
    for name in ("runs.json", "sealed.txt"):
        if os.path.exists(p := os.path.join(folder, name)):
            with open(p, encoding="utf-8") as f:
                doc[name] = f.read()
    doc["compared"], doc["differ"] = compare(folder, out, log=lambda *_: None)
    return SR.squeezed(path, doc)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", metavar="DIR")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--of", metavar="FILE", help="--package: these pictures and no sample")
    ap.add_argument("--times", type=int, default=3)
    ap.add_argument("--but", metavar="FILE")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--compare", metavar="DIR")
    ap.add_argument("--differ", metavar="FILE")
    ap.add_argument("--confirm", nargs="+", metavar="DIR", help="what second readers say of the first reading's weak records, and of the plates of one flight")
    ap.add_argument("--third", metavar="DIR", help="--confirm: the third readers' folder")
    ap.add_argument("--settled", metavar="FILE", help="--confirm: the outcome record by record of the readings gathered in raw/railway-reading/")
    ap.add_argument("--keep", metavar="FILE", help="--confirm: the answers and what came of them in one file")
    ap.add_argument("--pack", nargs=2, metavar=("DIR", "FILE"))
    ap.add_argument("--out", default=R.OUT)
    a = ap.parse_args(argv)
    if a.package:
        if a.seed is None and not a.of:
            ap.error("--package needs a --seed fixed before the sample is seen")
        package(os.path.abspath(a.package), a.seed, a.times, SR.load(a.but) if a.but else {}, a.out, of=SR.load(a.of) if a.of else None)
    if a.check:
        return 1 if check(a.check) else 0
    if a.compare:
        _, differ = compare(a.compare, a.out)
        if a.differ:
            with SR.replacing(a.differ, "w", encoding="utf-8") as f:
                f.write("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in differ))
    if a.confirm:
        rows, plates = confirmed(a.confirm, a.third, a.out)[2], []
        for folder in a.confirm:
            plates += plates_seen(folder, a.out)[1]
        if a.settled:
            with open(READINGS, "rb") as f:
                raw = f.read()
            alone = once([q for q in plates if "confirmed" not in q])
            print(f"{a.settled}: {SR.squeezed(a.settled, settled(json.loads(gzip.decompress(raw)), hashlib.sha256(raw).hexdigest(), rows, [q for q in plates if 'confirmed' in q] + alone))} bytes")
        if a.keep:
            print(f"{a.keep}: {keep(a.keep, a.confirm + ([a.third] if a.third else []), rows, plates)} bytes")
    if a.pack:
        print(f"{a.pack[1]}: {pack(a.pack[0], a.pack[1], a.out)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
