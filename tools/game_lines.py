# SPDX-License-Identifier: AGPL-3.0-or-later
"""The line games that are built and played, and those that are retired: what tools/rebuild.py builds, data/lines.json
(the menu) lists, the nightly measures and tools/tiers.py asks for.

The line games go one by one until the city's page is the only game (the maintainer, 31 December 2026, #1436: "in general
work towards retiring line games altogether"; docs/one-game.md is the plan, #1413). No line is added.

A retired line is not built, listed or measured any more. Its last built files stay in data/ as they are, because the
city's own build still reads them (docs/one-game.md B1, B2): tools/ipr_pits.py fills the pits of every
data/line*.dtm.json, and tools/line_heights.py and tools/track_decks.py take decks, styles and lifts from the lines'
files. They go when those tools read the city's survey.
"""
LINES = ("9", "17", "22", "23")
RETIRED = ("37",)   # (a substitute line of the Žižkov closure: no trip in the timetable of 4 January 2027)


def listed(rows):
    """The entries of data/lines.json without the retired lines'."""
    return [r for r in rows if str(r["line"]) not in RETIRED]
