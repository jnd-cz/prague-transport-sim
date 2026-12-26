# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which low-floor tram types serve each line, from each depot (#1520): the shares src/cityTramTypes.js deals out by.

    python -I tools/tram_types.py            # the table a line
    python -I tools/tram_types.py --write    # writes assets/trams/service.json
    python -I tools/tram_types.py --check    # exit 1 when the committed file is not what the source gives

The timetable says of a trip only whether its tram has a low floor (trips.txt `wheelchair_accessible`), not its type.
The source is a fan database's car pages, read on 2026-12-03 for a sample of the fleet (raw/reference/web/mobilnitabla,
private reference, #1007): each page lists the car's runs with the day, the line and the run's number, whose first digit
is the depot. Counted here: the runs of the WINDOW's weekdays and weekends, each weighted by how many cars in service a
sampled one stands for (`weights`: by type and home depot, the sample being uneven in both; a pair by its low-floor cars,
each a share), so a type sampled thinly counts as it runs.
A cell of fewer than LEAST runs seen is left out: its trams take the line's shares, then the depot's, then the fleet's.
Only counts leave the source: no car, no page. The 15Tf counts as 15T, every 14T as one, every T3R.PLF as one (a T3 pair
in the game, whatever its second car).
"""
import argparse
import collections
import datetime
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "raw" / "reference" / "web" / "mobilnitabla"
READ = "2026-12-03"
OUT = ROOT / "assets" / "trams" / "service.json"
WINDOW = (datetime.date(2026, 11, 9), datetime.date(2026, 12, 2))
LEAST = 3
OUT_OF_SERVICE = {"dlouhonebylvenku", "odstaven"}
KINDS = {"15T": "15T", "15Tf": "15T", "KT8D5.RN2P": "KT8", "14T": "14T", "14Tf": "14T", "14Tp": "14T", "52T": "52T",
         "T3R.PLF": "T3R.PLF", "T3R.PLFf": "T3R.PLF", "T3R.PLFr": "T3R.PLF"}
ORDER = ["15T", "KT8", "14T", "52T", "T3R.PLF"]


def mark(group):
    """A car's type mark in the list's group ("... označení: 15Tf)")."""
    m = re.search(r"označení: (.*?)\)", group)
    return m[1] if m else group


def weights(strata, pages):
    """car number -> the cars in service it stands for: its stratum's (type mark, depot) cars over the sampled ones. The cars
    of a stratum with none sampled are shared out over the same kind's in that depot, else over the kind's everywhere."""
    size = collections.Counter(strata.values())
    seen = collections.Counter(strata[n] for n in pages if n in strata)
    stands = {s: float(size[s]) for s in seen}
    for s in sorted(set(size) - set(seen)):
        same = [q for q in seen if KINDS[q[0]] == KINDS[s[0]]]
        to = [q for q in same if q[1] == s[1]] or same
        for q in to:
            stands[q] += size[s] * seen[q] / sum(seen[x] for x in to)
    return {n: stands[strata[n]] / seen[strata[n]] for n in pages if n in strata}


def runs(html, year=WINDOW[0].year):
    """A car page's runs: (day, the lines, the run's number, the cars it ran as)."""
    text = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()  # noqa: E731
    for tr in re.findall(r'<tr class="[^"]*"[^>]*>(.*?)</tr>', html[html.find('id="vypraveni"'):], re.S):
        cell = lambda name: (re.search(rf'data-label="{name}"[^>]*>(.*?)</td>', tr, re.S) or [0, ""])[1]  # noqa: B023,E731
        lines = re.findall(r"route-badge[^>]*>([^<]+)<", cell("Linka"))
        m = re.match(r"\S+ (\d+)\.\s?(\d+)\.", text(cell("Od")))
        if not lines or not m:
            continue
        try:
            day = datetime.date(year, int(m[2]), int(m[1]))
        except ValueError:  # (29 February of a leap year: long before the window)
            continue
        yield day, [x.strip() for x in lines], text(cell("Pořadí")), re.findall(r"\d{3,4}", text(re.sub(r"<sup.*?</sup>", "", cell("Souprava"), flags=re.S)))


def count(cars, pages, window=WINDOW):
    """{(line, depot digit): {kind: (weighted runs, runs seen)}} of the cars' pages; and the fleet (kind -> in service, sampled)."""
    strata = {str(c["car"]): (mark(c["group"]), c["depot"]) for c in cars
              if not set(c["flags"]) & OUT_OF_SERVICE and mark(c["group"]) in KINDS}
    active, weight = {n: KINDS[m] for n, (m, _) in strata.items()}, weights(strata, pages)
    fleet = collections.Counter(active.values())
    sampled = collections.Counter(active[n] for n in pages if n in active)
    out = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0]))
    for number, html in pages.items():
        k = active.get(number)
        if not k:
            continue
        seen = set()
        for day, lines, run, cars_of in runs(html):
            if not window[0] <= day <= window[1] or (day, run, tuple(lines)) in seen:
                continue
            seen.add((day, run, tuple(lines)))
            share = weight[number] / max(1, sum(1 for c in cars_of if c in active))
            for line in lines:
                if line.isdigit():
                    cell = out[line, run[:1]][k]
                    cell[0] += share
                    cell[1] += 1
    return out, {k: (fleet[k], sampled[k]) for k in ORDER if fleet[k]}


def shares(cells):
    """The counts summed as whole runs in ORDER; None under LEAST runs seen."""
    t = collections.defaultdict(lambda: [0.0, 0])
    for c in cells:
        for k, (w, n) in c.items():
            t[k][0] += w
            t[k][1] += n
    if sum(n for _, n in t.values()) < LEAST:
        return None
    return {k: max(1, round(t[k][0])) for k in ORDER if k in t}


def table(counts):
    lines, depots = {}, {}
    for line in sorted({x for x, _ in counts}, key=int):
        row = {"all": shares([c for (x, _), c in counts.items() if x == line])}
        row.update({d: shares([c]) for (x, d), c in sorted(counts.items()) if x == line and d.isdigit()})
        row = {k: v for k, v in row.items() if v}
        if row:
            lines[line] = row
    for d in sorted({d for _, d in counts if d.isdigit()}):
        s = shares([c for (_, x), c in counts.items() if x == d])
        if s:
            depots[d] = s
    return {"lines": lines, "depots": depots, "all": shares(counts.values())}


def read(source=SOURCE):
    cars = json.loads((source / f"list-{READ}.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(source / f"car-pages-{READ}.zip") as z:
        pages = {m[1]: z.read(n).decode("utf-8", "replace") for n in z.namelist() if (m := re.search(r"(\d+)\.html$", n))}
    return cars, pages


def dump(data):
    row = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    head = {k: v for k, v in data.items() if k not in ("lines", "depots", "all")}
    body = [f'"{k}":{row(v)}' for k, v in head.items()]
    for part in ("lines", "depots"):
        body.append(f'"{part}":{{\n' + ",\n".join(f'"{k}":{row(v)}' for k, v in data[part].items()) + "\n}")
    body.append(f'"all":{row(data["all"])}')
    return "{\n" + ",\n".join(body) + "\n}\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--write", action="store_true", help="write assets/trams/service.json")
    ap.add_argument("--check", action="store_true", help="compare the committed file with the source")
    args = ap.parse_args(argv)
    counts, fleet = count(*read(args.source))
    data = {"source": f"tram.mobilnitabla.cz car pages read on {READ} (#1007): runs of {WINDOW[0]} to {WINDOW[1]}, weighted to the fleet; tools/tram_types.py",
            "fleet": {k: list(v) for k, v in fleet.items()}, **table(counts)}
    print("fleet in service / cars sampled:", ", ".join(f"{k} {a}/{b}" for k, (a, b) in fleet.items()))
    for line, row in data["lines"].items():
        print(f"line {line:>3}: " + "; ".join(f"{'all' if d == 'all' else 'depot ' + d} " + " ".join(f"{k} {n}" for k, n in s.items()) for d, s in row.items()))
    print("depots:", data["depots"], "\nall:", data["all"])
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(dump(data), encoding="utf-8", newline="\n")
        tmp.replace(OUT)
        print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes)")
    if args.check and (not OUT.exists() or OUT.read_text(encoding="utf-8") != dump(data)):
        print("FAIL: assets/trams/service.json is not what the source gives (--write)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
