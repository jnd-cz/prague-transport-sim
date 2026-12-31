# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read back a city checkpoint of every route and check each result against stored counts and places (#1385).

    python -P -E tools/city_checkpoint.py reports/candidate [--checkpoint alpha-7] [--candidate COMMIT]

No drive, publication or baseline changes. Exit 2 for incomplete or inconsistent evidence, 1 for failed checks.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline_store as store  # noqa: E402
import headless as h  # noqa: E402


def expected():
    return {h.key_of(h.CITY + route, check, seed): (h.CITY + route, check, seed)
            for route in h.CITY_ROUTES for check in h.CITY_CHECKS
            for seed in ([0] if check in h.SEEDLESS else h.seeds_of(h.SPREAD_SEEDS))}


def coverage(label, keys, want):
    if not keys:
        raise ValueError(f"{label} missing")
    if set(keys) != set(want):
        missing, extra = sorted(set(want) - set(keys)), sorted(set(keys) - set(want))
        raise ValueError(f"{label}: {len(missing)} missing {missing[:3]}, {len(extra)} unexpected {extra[:3]}")


def readback(name, candidate, want):
    if not store.NAME.fullmatch(name):
        raise ValueError("invalid checkpoint name")
    record = store.checkpoints().get(name)
    if not record:
        raise ValueError(f"checkpoint {name} not found")
    rev = record["commit"]
    if not re.fullmatch(r"[a-f0-9]{7,40}", rev):
        raise ValueError("invalid stored revision")
    trees = store.trees(rev)
    if not all(trees.values()) or store.key(trees) != record["key"]:
        raise ValueError(f"cannot verify measured trees at {rev}")
    if candidate:
        commit = store.git("rev-parse", "--verify", "--end-of-options", candidate + "^{commit}")
        if not commit or store.trees(commit) != trees:
            raise ValueError(f"{candidate} has missing or different measured inputs from {rev}")
    counts, places = store.fetch_checkpoint(name)
    coverage("stored counts", counts, want)
    coverage("stored places", places, want)
    for key, entry in counts.items():
        if entry["measured_on"] != trees or entry["commit"] != rev:
            raise ValueError(f"{key}: wrong measured inputs or revision")
    print(f"{name} measured on {rev}, key {record['key']}")
    return counts, places


def audit(folder, checkpoint=None, candidate=None):
    if candidate and not checkpoint:
        raise ValueError("--candidate requires --checkpoint")
    want = expected()
    files = {path.stem: path for path in folder.glob("*.json")}
    coverage("local results", files, want)
    if checkpoint:
        counts, places = readback(checkpoint, candidate, want)
    summary = {h.CITY + route: Counter() for route in h.CITY_ROUTES}
    failed = []
    for key, (line, check, seed) in want.items():
        try:
            row = json.loads(files[key].read_bytes())
            if (row["line"], row["check"], row["seed"]) != (line, check, seed) or type(row["seed"]) is not int:
                raise ValueError("wrong route, check or seed")
            r = row["result"]
            if not isinstance(r, dict) or not r or "error" in r or r.get("pageErrors"):
                raise ValueError("empty result, run error or page errors")
            if h.CITY + r["route"]["line"] != line:
                raise ValueError("drive was on a different route")
            if check not in h.SEEDLESS and (r["seed"] != seed or type(r["done"]) is not bool):
                raise ValueError("drive seed or completion flag differs")
            ok, reason = h.judge(check, r)
            if row["ok"] is not ok:
                raise ValueError("recorded verdict disagrees with current judge")
            if checkpoint:
                if h.counts(check, r) != counts[key]["counts"]:
                    raise ValueError("counts differ")
                if h.places(check, r) != places[key]:
                    raise ValueError("places differ")
            if check in h.CITY_WEATHER and r["weather"] != h.CITY_WEATHER[check]:
                raise ValueError("wrong weather")
            totals = summary[line]
            totals["checks"] += 1
            totals["passed"] += int(ok)
            if check in h.STOPS_LIKE:
                totals["stops"] += r["stops"]
            if check == "traffic":
                totals["finished"] += int(r["stats"]["finished"])
                totals.update(r["checks"]["walkerHit"]["kinds"])
                totals["our tram + car"] += r["checks"]["overlap"]["kinds"].get("car / our tram", 0)
            if check == "giveway":
                for field in ("waitInBody", "letGoInBody", "skippedCross", "skippedReach", "skippedRails"):
                    totals[field] += r["checks"][field]["count"]
            if check == "u3":
                for who, switches in r["switches"].items():
                    totals[who] += switches["passed"]
                    totals[who + " wrong"] += switches["wrong"]
            if not ok:
                failed.append(f"{key}: {reason}")
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
    for line, totals in summary.items():
        print(line, dict(totals))
    print("total", dict(sum(summary.values(), Counter())))
    print(f"{len(want)} results checked" + (" against stored counts and places" if checkpoint else " locally only"))
    for message in failed:
        print("FAIL", message)
    return int(bool(failed))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--checkpoint", help="read counts and places from this named checkpoint")
    ap.add_argument("--candidate", help="also require the candidate's measured inputs to match the checkpoint")
    args = ap.parse_args(argv)
    try:
        return audit(args.folder, args.checkpoint, args.candidate)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"INCOMPLETE: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
