# SPDX-License-Identifier: AGPL-3.0-or-later
"""The lines' track styles as data/truth.json's facts give them now, against those in each built file (#715;
docs/decisions/2026-12-01-world-and-service.md, decisions 1-3): what a change of the facts, or of how a fact finds
its track, moves before the lines are rebuilt.

    python -P -E tools/bench/styles_facts.py            # every built line, both tracks
    python -P -E tools/bench/styles_facts.py 9 23       # these lines
    python -P -E tools/bench/styles_facts.py --sections # and the sections gone and new

Per line and track (ours, the other direction's beside the route): the metres whose style changes, by the style at
every metre as the page reads the sections (the first that holds the position, panels where none does), and the runs
of 5 m and more. Not the sections' summed lengths: a mark laid over an answered review's grass is a new section and
no new grass (the first count of #966 took line 23's 545 m so, where 4 m change). It writes nothing; it needs the
line's survey (data/lineN.dtm.json).
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import open_track  # noqa: E402
import track_styles as TS  # noqa: E402

RUN = 5  # m: the runs listed


def at(secs, s):
    """The style at a route position, as src/heights.js reads the sections."""
    return next((x["style"] for x in secs if x["s0"] <= s <= x["s1"]), "panels")


def changes(was, now, n):
    """({(style before, style now): metres}, the runs [(s0, s1, before, now)]) over a route of n metres."""
    moved, runs = {}, []
    for s in range(n + 1):
        a, b = at(was, s), at(now, s)
        if a == b:
            continue
        moved[(a, b)] = moved.get((a, b), 0) + 1
        if runs and runs[-1][1] == s - 1 and runs[-1][2:] == [a, b]:
            runs[-1][1] = s
        else:
            runs.append([s, s, a, b])
    return moved, runs


def key(x):
    return (round(x["s0"], 1), round(x["s1"], 1), x["style"], x["source"])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    lines = args or sorted((m.group(1) for p in glob.glob(os.path.join(ROOT, "data", "line*.json"))
                            for m in [re.fullmatch(r"line(\d+)\.json", os.path.basename(p))] if m), key=lambda v: (len(v), v))
    for ln in lines:
        with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
            data = json.load(f)
        with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
            survey = TS.Survey(json.load(f))
        opens = open_track.found(data)
        n = int(sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(data["path"], data["path"][1:])))
        for track, was in (("ours", data["styles"]), ("back", data.get("stylesBack") or data["styles"])):
            now = TS.sections(data, truth, survey, opens, track)
            moved, runs = changes(was, now, n)
            what = ", ".join(f"{a} -> {b} {v} m" for (a, b), v in sorted(moved.items(), key=lambda kv: -kv[1]))
            print(f"line {ln} {track}: {sum(moved.values())} m of {n} change" + (f": {what}" if what else ""))
            for s0, s1, a, b in runs:
                if s1 - s0 + 1 >= RUN:
                    print(f"    s {s0}-{s1}: {a} -> {b}")
            if "--sections" in sys.argv:
                x, y = {key(v) for v in was}, {key(v) for v in now}
                for v in sorted(x - y):
                    print(f"    gone: {v[0]}-{v[1]} {v[2]} ({v[3]})")
                for v in sorted(y - x):
                    print(f"    new:  {v[0]}-{v[1]} {v[2]} ({v[3]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
