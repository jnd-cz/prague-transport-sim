# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shares of the low-floor types by line and depot (tools/tram_types.py, #1520): python -I tools/test_tram_types.py

On made-up car pages: a run's day, lines, number and cars read; the window's ends; a pair counted once; the weights by type
and depot, a stratum without a sampled car shared out; a cell seen under LEAST times left to the line's. The committed
assets/trams/service.json: its shape, known types only, every day line of the network among its lines or its depots; and,
where the private source is there (raw/, --fetch-raw), what the tool gives from it."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tram_types as T  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def row(day, line, run, cars):
    badges = "".join(f'<span class="route-badge x">{x}</span>' for x in line)
    return (f'<tr class="a"><td data-label="Od">po {day}. 06:00</td><td data-label="Linka">{badges}</td>'
            f'<td data-label="Pořadí">{run}</td><td data-label="Souprava">{"+".join(cars)}<sup>1</sup></td></tr>')


def page(*rows):
    return '<table><tr class="a"><td data-label="Od">po 10.11</td></tr></table><div id="vypraveni">' + "".join(rows) + "</div>"


def car(n, group, depot, *flags):
    return {"car": n, "depot": depot, "group": f"Tram (typ: x, označení: {group})", "flags": list(flags)}


def main():
    got = list(T.runs(page(row("10.11", ["9", "10"], "301", ["9201"]), row("29.2", ["9"], "302", ["9201"]))))
    check(got == [(datetime.date(2026, 11, 10), ["9", "10"], "301", ["9201"])], f"a run's day, lines, number and cars; a day that is none left out: {got}")

    cars = [car(9201, "15T", "M"), car(9202, "15T", "M"), car(9203, "15Tf", "K"), car(9204, "15T", "M", "odstaven"),
            car(8251, "T3R.PLFf", "S"), car(8252, "T3R.PLFf", "S"), car(8100, "T3R.P", "S")]
    three = [row(f"{d}.11", ["9"], "301", ["9201"]) for d in (9, 10, 11)]
    pages = {"9201": page(*three, row("8.11", ["9"], "301", ["9201"]), row("12.11", ["22"], "701", ["9201"])),
             "8251": page(*[row(f"{d}.11", ["22"], "501", ["8251", "8252"]) for d in (9, 10, 11)]),
             "8252": page(*[row(f"{d}.11", ["22"], "501", ["8251", "8252"]) for d in (9, 10, 11)]), "8100": page(*three)}
    counts, fleet = T.count(cars, pages)
    check(fleet == {"15T": (3, 1), "T3R.PLF": (2, 2)}, f"the fleet in service and its sampled cars: {fleet}")
    check(abs(counts["9", "3"]["15T"][0] - 9) < 1e-9 and counts["9", "3"]["15T"][1] == 3, f"a car stands for the three, the unsampled depot's too: {dict(counts['9', '3'])}")
    check(abs(counts["22", "5"]["T3R.PLF"][0] - 3) < 1e-9, f"a pair seen from both its cars counts once: {dict(counts['22', '5'])}")
    t = T.table(counts)
    check(t["lines"]["22"] == {"all": {"15T": 3, "T3R.PLF": 3}, "5": {"T3R.PLF": 3}}, f"a cell seen once goes to its line's: {t['lines']['22']}")
    check(json.loads(T.dump({"source": "x", **t})) == {"source": "x", **t}, "the file reads back as what was written")

    data = json.loads(T.OUT.read_text(encoding="utf-8"))
    cells = [c for r in data["lines"].values() for c in r.values()] + list(data["depots"].values()) + [data["all"]]
    check(all(c and set(c) <= set(T.ORDER) and all(isinstance(n, int) and n > 0 for n in c.values()) for c in cells), f"{len(cells)} cells of the committed file: known types, whole counts")
    check(all("all" in r for r in data["lines"].values()) and set(data["depots"]) == set("1234578"), "every line has its own shares, all seven depots theirs")
    if (T.SOURCE / f"list-{T.READ}.json").exists():
        check(T.main(["--check"]) == 0, "the committed file is what the source gives")
    else:
        print("skip  the source is not here (raw/reference/web/mobilnitabla, session.py --fetch-raw): the committed file not made again")
    print("PASS" if not fails else f"FAIL: {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
