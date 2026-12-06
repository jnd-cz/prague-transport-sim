# The overhead line's supports: from the survey where a source has them, the rule where none does (#277)

Status: **proposed** (PR #1062), with the maintainer's answers to its questions (2026-12-05).

## Why

Every pole and rosette stood by the game's rule (`tools/catenary.py`, `rule:placement`). The rule puts a span every
12–32 m by the curve's radius and finds an anchor on each side. Its supports are 4 to 9 m from the real ones at the
median (docs/knowledge.md, "Catenary poles"). Nothing told a section insulator (`ÚD`) or a feeder point (`NB`) apart.
The rules want both: `section-insulator-coast` and `start-gap-bunched` in data/truth.json, and the line voltage by
the distance to the supply (the maintainer, #277).

## The sources, per object

| object | source | why |
|---|---|---|
| DPP's tram poles, with number, `NB n`, `ÚD n` | the public TI map service (`raw/dtm-ti-wms/`) | asked at the archive's 7,593 second-layer poles: 7,349 are DPP's overhead line poles. Asked again along every track (`tools/ti_scan.py`), which adds those built since June 2024 |
| other owners' overhead line poles (the city's, THMP's) | the same | 109 along the tram; only where no DPP pole stands within 20 m (the sample, 2026-12-06: 6 of 12 hold a lamp only, 4-15 m from DPP's; the 3 carrying both stand 2.5-3.4 m from DPP's, the same pole recorded twice; one carrying both 27.6 m from any) |
| wall rosettes | the archive's wall brackets (606031) | 3,069 in June 2024. The service draws no rosettes |
| poles no source has | the maintainer's pole review (`data/truth.json` `tractionPoles`) | 198 placed on the orthophoto |
| everything else | the rule | the gaps |

Not used:

- the trolleybus's poles: DPP's numbers 6xx–8xx, against the tram's 0xx–2xx;
- Správa železnic's poles;
- the hooks on buildings (THMP's, 1,285): 11 of the 12 sampled hold a lamp's span wire only (the maintainer's sample
  review, 2026-12-06, #277);
- OSM's catenary masts, a check only (the maintainer, #15);
- the archive's first-layer poles. At Trojanova their 9 asked had no overhead line pole in the service.

## The rule over them

- **A span:** the surveyed supports on the two sides of a run within 12 m along each other hang one span. Prague's spans
  are often staggered: of the supports alone on their side, 21 % had one across within 12 m.
- **A centre pole:** a pole between the two tracks, 1 m or more off a track's axis, carries too.
- **A pole alone:** a pole alone within 9 m of the route carries a bracket arm (as the page draws one); further out it
  takes the rule's anchor across, or carries nothing.
- **A rosette alone, or a pole further out:** it hangs a span to the rule's anchor across.
- **The rule's own spans:** the rule fills a gap between surveyed spans longer than 1.5 of its intervals, evenly. Past
  the survey's first and last span it goes on at its interval.
- **The interval on straight track:** 25 m, the surveyed median (it was 32 m; the maintainer, 2026-12-05).
- **The records:** a support from the survey keeps its source's id (`ti:`, `dtmp:`, `placed:`), `source` its source
  (`dtm-ti-wms`, `dtmpoints`, `truth`), and `label` (the number, `NB n`, `ÚD n`).

The page draws the records as before.

## What it does (2026-12-05, along the lines' routes, the rule at 25 m in both)

| line | spans by the rule → with the survey | the service's poles | the archive's rosettes | rule poles left | NB / ÚD |
|---|---|---|---|---|---|
| 9 | 1,139 → 1,243 | 712 | 443 | 912 | 101 / 39 |
| 17 | 797 → 850 | 857 | 183 | 299 | 95 / 38 |
| 22 | 750 → 854 | 824 | 332 | 324 | 91 / 30 |
| 23 | 348 → 417 | 275 | 266 | 168 | 49 / 15 |
| 37 | 374 → 392 | 429 | 32 | 161 | 51 / 15 |

On line 17 the rule carries 5 stretches more than 60 m from any surveyed span (17 spans), on line 22 one (Újezd).
Line 9's route runs both tracks, and 339 of its spans pair a surveyed support alone with the rule's anchor across.

## Questions

1. **The trolleybus's poles by their number (600 and up):** kept; the maintainer does not know the numbering
   (2026-12-05). Each support's record keeps its number (`label`), so a pole sorted wrongly can be found.
2. **The hooks:** answered (the maintainer, 2026-12-05): rosettes until the sample cards are answered. The cards
   answered (2026-12-06): 11 of 12 a lamp's span wire only, so no tram support; the city's overhead line poles kept
   only away from DPP's; DPP's `NB` and `ÚD` accepted as the service gives them (the trolleybus's too new for Street
   View, the older ones right).
3. **The rule's interval on straight track:** answered (the maintainer, 2026-12-05): 25 m, to match the real spans.
