# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the public TI map service's supports really are, by sample (#277; the maintainer, 2026-12-05: "Newly found
points of each category should be looked on by sample to check what they really represent"): a review card for each
of N supports of every kind the service names, drawn at random (seeded) from what tools/ti_scan.py and
tools/ti_supports.py --gaps/--along asked, and the answers counted per kind.

    python -P -E tools/ti_review.py           # reports/review/ti-samples.json
    python -P -E tools/ti_review.py --tally   # the answers (reports/reviews/line*.json) per kind

A card's mark is the support where the service has it; its text says what the service says (the kind, the owner, the
description, when it was changed). The answers are what the reviewer sees there (the orthophoto, Street View); the
tally says per kind how often the service's word holds. A kind whose word holds is taken as it is; one that does not
gets a rule or stays out. No fact of the world is written from a sample: the kinds are judged, not the places.
"""
import argparse
import glob
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import ti_supports as T  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SET = os.path.join("reports", "review", "ti-samples.json")
SCAN = os.path.join("raw", "dtm-ti-wms", "scan.json")
ISSUE, LINE, KIND, N, SEED = 277, "17", "ti sample", 12, 277
SZ, CETIN, AIR, PRE = "Správa železnic", "CETIN", "Letiště Praha", "PREdistribuce"
UNSURE = "unsure"
# (what the reviewer may see at each kind's place; the first is what the service's word means)
WIRE = ["a pole of the tram's or trolleybus's overhead line", "a lamp's pole", "a pole carrying both", "another pole",
        "nothing there", UNSURE]
KINDS = {
    "hook": ("a hook on a building (`hák`)", ["a span wire of the tram's or trolleybus's line tied there",
                                              "a span wire with a lamp only", "both: the line's span wire and a lamp",
                                              "a hook with nothing on it", "nothing there", UNSURE]),
    "traction-city": ("an overhead line pole of the city's or THMP's", WIRE),
    "traction-sz": ("an overhead line pole of Správa železnic", ["a pole of the railway's overhead line", "another pole",
                                                                "nothing there", UNSURE]),
    "sz-other": ("another pole of Správa železnic (`sloup jiný`)", ["a lighting mast", "a signal", "a pole of the railway's "
                                                                    "overhead line", "another pole", "nothing there", UNSURE]),
    "ud-nb": ("a section insulator's (ÚD) or feeder point's (NB) pole of the trolleybus line",
              ["the insulator or the feeder cable seen", "a plain pole of the line", "nothing there", UNSURE]),
    "lattice-airport": ("a lattice mast of Letiště Praha", ["a lighting mast", "a radio or radar mast", "another mast",
                                                            "nothing there", UNSURE]),
    "lattice-power": ("a lattice mast of PREdistribuce or ČEZ", ["a high-voltage pylon", "a lighting mast", "another mast",
                                                                 "nothing there", UNSURE]),
    "lighting": ("a public lighting pole", ["a lamp's pole", "a pole of the tram's overhead line carrying a lamp",
                                            "another pole", "nothing there", UNSURE]),
    "cetin": ("a pole of CETIN (`sloup jiný`)", ["a telecom pole", "a lamp's pole", "another pole", "nothing there", UNSURE]),
}


def supports(rec):
    return [f for f in rec["features"] if f.get("layer") == "sdil_st_ti_podp_zar"]


def kind(rec):
    """The sample kind of an answer (KINDS), or None."""
    sup = supports(rec)
    if not sup:
        return None
    w = T.what(rec)
    f = sup[0]
    t, own = f.get("podpernezarizeni_t") or "", f.get("nazevvlastnika") or ""
    if w == "hook":
        return "hook"
    if w in ("ÚD", "NB") and rec.get("phase") == "trolleybus":
        return "ud-nb"
    if w == "traction":
        return "traction-sz" if SZ in own else "traction-city"
    if t == "stožár příhradový":
        return "lattice-airport" if AIR in own else "lattice-power" if PRE in own or "ČEZ" in own else None
    if t == "sloup elektrického veřejného osvětlení":
        return "lighting"
    if t in ("sloup jiný", "stožár jiný"):
        return "sz-other" if SZ in own else "cetin" if CETIN in own else None
    return None


def records(root=ROOT):
    """Every support asked, by place: tools/ti_scan.py's and tools/ti_supports.py's dots (the second's phase `along`)."""
    out = {}
    p = os.path.join(root, os.path.relpath(T.OUT, T.ROOT))
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for r in json.load(f).get("gaps", {}).get("found", {}).values():
                out[f"{r['e']:.1f},{r['n']:.1f}"] = {**r, "phase": "along"}
    with open(os.path.join(root, SCAN), encoding="utf-8") as f:
        for k, r in json.load(f)["found"].items():
            out[k] = r
    return out


def describe(rec):
    f = supports(rec)[0]
    own, man = f.get("nazevvlastnika"), f.get("nazevspravce")
    bits = [f.get("podpernezarizeni_t"), f.get("typsloupu_t"), f"owner {own}" if own else None,
            f"managed by {man}" if man and man != own else None,
            (f.get("popisobjektu") or "").strip() or None, f"changed {f.get('datumzmeny')}" if f.get("datumzmeny") else None]
    return "; ".join(str(b) for b in bits if b)


def cards(recs, frame, n=N, seed=SEED):
    rng = random.Random(seed)
    by = {}
    for k, r in sorted(recs.items()):
        c = kind(r)
        if c:
            by.setdefault(c, []).append(r)
    out = []
    for c in KINDS:
        pool = by.get(c, [])
        what, options = KINDS[c]
        for r in rng.sample(pool, min(n, len(pool))):
            x, y = (float(v) for v in frame.from_jtsk(r["e"], r["n"]))
            out.append({"kind": KIND, "id": f"ti@{r['e']:.1f},{r['n']:.1f}", "title": f"{what} ({len(pool)} of this kind)",
                        "x": round(x, 2), "y": round(y, 2), "mag": 1.0, "status": "review", "sample": c,
                        "marks": [{"x": round(x, 2), "y": round(y, 2), "label": "the map service's support", "color": "#ff2fd0"}],
                        "options": options,
                        "info": (f"The public TI map service has {what} at the mark: {describe(r)}. What stands there? "
                                 f"The orthophoto shows the place; Street View or Mapillary often shows what the pole carries. "
                                 f"One card of {min(n, len(pool))} sampled from the {len(pool)} of this kind.")})
    return out, {c: len(v) for c, v in by.items()}


def tally(root=ROOT, reviews=None):
    """{kind: {answer: count}} of the newest answer of each card."""
    with open(os.path.join(root, SET), encoding="utf-8") as f:
        found = {c["id"]: c for c in json.load(f)["findings"]}
    newest = {}
    for path in sorted(glob.glob(os.path.join(reviews or os.path.join(root, "reports", "reviews"), "line*.json"))):
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == KIND and r.get("id") in found and r.get("v"):
                if r["id"] not in newest or r.get("t", 0) > newest[r["id"]].get("t", 0):
                    newest[r["id"]] = r
    out = {}
    for i, r in newest.items():
        c = found[i]["sample"]
        out.setdefault(c, {})
        out[c][r["v"]] = out[c].get(r["v"], 0) + 1
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tally", action="store_true", help="the answers per kind")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.tally:
        for c, got in tally(reviews=a.reviews).items():
            print(f"{c}: " + ", ".join(f"{n} {v}" for v, n in sorted(got.items(), key=lambda kv: -kv[1])))
        return 0
    from atomic import replacing
    from geo import Frame
    found, pools = cards(records(), Frame())
    path = os.path.join(ROOT, SET)
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "issue": ISSUE, "line": LINE, "title": "What the TI map service's supports really are, by sample",
                   "findings": found}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"{len(found)} cards -> {SET}; the kinds' pools: " + ", ".join(f"{n} {c}" for c, n in pools.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
