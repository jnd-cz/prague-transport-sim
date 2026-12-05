# The overhead line's supports: from the survey where a source has them, the rule where none does (#277)

Status: **proposed** (PR #1062). The maintainer's word is wanted on the questions at the end.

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
| other owners' overhead line poles (the city's, THMP's) | the same | 109 along the tram |
| wall rosettes | the archive's wall brackets (606031) | 3,069 in June 2024. The service draws no rosettes |
| hooks on buildings (THMP's) | the map service | 1,285. They count as rosettes until the sample (`ti-samples.json`) says what they carry |
| poles no source has | the maintainer's pole review (`data/truth.json` `tractionPoles`) | 198 placed on the orthophoto |
| everything else | the rule | the gaps |

Not used:

- the trolleybus's poles: DPP's numbers 6xx–8xx, against the tram's 0xx–2xx;
- Správa železnic's poles;
- OSM's catenary masts, a check only (the maintainer, #15);
- the archive's first-layer poles. At Trojanova their 9 asked had no overhead line pole in the service.

## The rule over them

- **A span:** the surveyed supports on the two sides of a run within 12 m along each other hang one span. Prague's spans
  are often staggered: of the supports alone on their side, 21 % had one across within 12 m.
- **A pole alone:** a pole alone within 9 m of the outer track carries a bracket arm.
- **A rosette alone, or a pole further out:** it hangs a span to the rule's anchor across.
- **The rule's own spans:** the rule's stations fill where no surveyed station stands within 0.6 of their interval.
- **The records:** a support from the survey keeps its source's id (`ti:`, `dtmp:`, `placed:`), `source`
  its source (`dtm-ti-wms`, `dtmpoints`, `truth`), and `label` (the number, `NB n`, `ÚD n`).

The page draws the records as before.

## What it does (2026-12-05, along the lines' routes)

| line | spans by the rule → with the survey | the service's poles | the archive's rosettes | rule poles left | NB / ÚD |
|---|---|---|---|---|---|
| 9 | 912 → 1,081 | 691 | 445 | 692 | 99 / 38 |
| 17 | 636 → 770 | 637 | 182 | 560 | 69 / 29 |
| 22 | 602 → 773 | 813 | 336 | 194 | 87 / 29 |
| 23 | 295 → 392 | 277 | 266 | 112 | 49 / 15 |
| 37 | 294 → 352 | 370 | 33 | 188 | 39 / 11 |

The spans grow by 18 to 33 %. On straight track the surveyed spans follow each other at a median of 24–26 m, against
the rule's 32 m.

## Questions

1. **The trolleybus's poles by their number (600 and up):** does every trolleybus section number lie there, and every
   tram one under 300?
2. **The hooks:** keep them as rosettes until the sample is answered? (Recommended: yes.)
3. **The rule's interval on straight track:** shorten it from 32 m to 25 m, the surveyed median, where it still fills?
   (Recommended: yes, in its own step, measured on the five lines.)
