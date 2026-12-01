# SPDX-License-Identifier: AGPL-3.0-or-later
"""The lines' track style sections as data/truth.json's facts give them now, against those in each built file
(#715; docs/decisions/2026-12-01-world-and-service.md, decisions 1-3): what a change of the facts, or of how a fact
finds its track, moves before the lines are rebuilt.

    python -P -E tools/bench/styles_facts.py            # every built line, both tracks
    python -P -E tools/bench/styles_facts.py 9 23       # these lines

Per line and track (ours, the other direction's beside the route): the sections and each style's metres in the built
file (`styles`, `stylesBack`) -> as tools/track_styles.py `sections` lays them now; then the sections gone and new
(route positions, style, source). It writes nothing; it needs the line's survey (data/lineN.dtm.json).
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


def key(x):
    return (round(x["s0"], 1), round(x["s1"], 1), x["style"], x["source"])


def metres(secs):
    out = {}
    for x in secs:
        out[x["style"]] = out.get(x["style"], 0) + x["s1"] - x["s0"]
    return ", ".join(f"{k} {round(v)}" for k, v in sorted(out.items()))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    lines = sys.argv[1:] or sorted((m.group(1) for p in glob.glob(os.path.join(ROOT, "data", "line*.json"))
                                    for m in [re.fullmatch(r"line(\d+)\.json", os.path.basename(p))] if m), key=lambda v: (len(v), v))
    moved = 0
    for ln in lines:
        with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
            data = json.load(f)
        with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
            survey = TS.Survey(json.load(f))
        opens = open_track.found(data)
        for track, was in (("ours", data["styles"]), ("back", data.get("stylesBack") or data["styles"])):
            now = TS.sections(data, truth, survey, opens, track)
            a, b = {key(x) for x in was}, {key(x) for x in now}
            print(f"line {ln} {track}: {len(was)} sections ({metres(was)}) -> {len(now)} ({metres(now)}): "
                  + ("the same" if a == b else f"{len(a - b)} gone, {len(b - a)} new"))
            for x in sorted(a - b):
                print(f"    gone: {x[0]}-{x[1]} {x[2]} ({x[3]})")
            for x in sorted(b - a):
                print(f"    new:  {x[0]}-{x[1]} {x[2]} ({x[3]})")
            moved += a != b
    return 0


if __name__ == "__main__":
    sys.exit(main())
