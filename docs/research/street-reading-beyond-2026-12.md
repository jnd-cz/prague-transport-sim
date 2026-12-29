# Can the streets between the junctions beyond the tram streets be read? (#1541, 24 December 2026)

A calibration on 100 sections drawn at random. Part of #556. Nothing here is read by a build.

## In short

- **The readers agree with each other at 87 % of the rows, and today's build agrees with them at 24 %.** On the tram streets it was 71 % and 23 % (#1497).
- **A build from one reader's records agrees with the other two readers at 41 % of the rows**, against 23 % today. The tram streets went from 23 to 44 %.
- **The readers' lanes seldom lie where no car can drive**: 1.3 % of them reach 0.5 m or more onto another reader's kerb, island or parked cars. Of today's build it is 8.5 %, of the build from the readings 6 %.
- **Their own fault is the way of a street without arrows.** All three read 9480 as two-way, and it is one-way. OSM's `oneway` has to go before a reading there, as it does now.
- **Cost**: 9,000 tokens and 21 seconds a section for one reader; 38 million tokens for the whole set of 4,360.
- **All 1,650 primary and secondary sections are read** (25 and 29 December), once each, in a cheaper form. A second, blind reader of a random tenth agrees with the first at 86 % of the rows.

All readers and the judge are the same model on the same pictures. What they all get wrong counts as right here. Nobody has checked a section on the street.

## The set and the sample

`tools/street_corridors.py --plan`: main streets (tertiary and up) and streets with 20 bus trips a working day, up to 800 m along them from a tram junction, from one read junction (#1505, #1524) to another. They are
cut into sections of up to 50 m as #1497 cut the tram streets. Left out: what lies within 15 m of a route's track or 50 m of a tram junction, because #1497 has read it.

| | sections | km | in the sample | rows right in today's build | in the build from A's readings | reader against reader |
|---|---:|---:|---:|---:|---:|---:|
| trunk | 143 | 6.6 | 3 | 7 of 14 | 7 of 14 | 40 of 42 |
| primary | 649 | 29.9 | 15 | 9 of 78 | 21 of 78 | 152 of 198 |
| secondary | 1,001 | 43.4 | 23 | 20 of 116 | 47 of 116 | 258 of 304 |
| tertiary | 1,769 | 74.8 | 41 | 52 of 184 | 81 of 184 | 476 of 524 |
| other streets with buses | 798 | 33.0 | 18 | 22 of 77 | 35 of 77 | 196 of 220 |
| **all** | **4,360** | **187.8** | **100** | **110 of 469** | **191 of 469** | **1,122 of 1,288** |

(The build's columns are held to readers B and C.)

The sample: `--draw 100 --seed 1541`, each class by its share, 4.4 km. Two or three readers found road works at six sections (6874, 7420, 8745, 9072, 9264, 10158), which are left out as in #1497. Only 8745 was
unreadable. That leaves 94 sections.

**The pictures** are #1497's, 36 m across at 5 cm a pixel, with two additions: the same frame on the August flight, and a long view of 100 m before and after. The tram streets' readers had the neighbouring
pictures instead, and without either a bus lane cannot be told. The record is #1497's with a field for road works ([instructions](street-reading.md#single-sections-on-two-flights-1541)).

Flights: IPR's leaf-off orthophoto of 7-8 April 2026 (7 cm) and its summer one of 12-13 August 2026 (10 cm). Fetched for this: 65 tiles of April and 169 of August, about 170 MB.

## Who agrees with whom

Share of the rows; a row can have more than one fault. The spread is over sections (95 of 100 draws).

| | Rows | Right | Width or place | Lane count | Bus lane | Cycle lane | Parking | On the rails |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| *tram streets (#1497): today's build* | *343* | *23 %* | *41 %* | *27 %* | *13 %* | *12 %* | *12 %* | *5 %* |
| *tram streets: the build from the readings* | *343* | *44 %* | *26 %* | *24 %* | *13 %* | *4 %* | *4 %* | *3 %* |
| *tram streets: a reader against a reader* | *286* | *71 %* | *7 %* | *15 %* | *5 %* | *3 %* | *2 %* | *3 %* |
| **today's build** against readers B and C | 469 | **23 %** (17-30) | 47 % | 21 % | 2 % | 11 % | 18 % | 0 |
| **the build from A's readings** against B and C | 469 | **41 %** (33-48) | 35 % | 19 % | 3 % | 6 % | 13 % | 0 |
| **a reader against a reader**, all pairs | 1,288 | **87 %** (83-91) | 3 % | 7 % | 0 | 1 % | 2 % | 0 |
| today's build against the judge | 268 | 25 % (18-32) | 51 % | 17 % | 3 % | 11 % | 17 % | 0 |
| the build from A's readings against the judge | 268 | 42 % (34-49) | 38 % | 15 % | 3 % | 6 % | 13 % | 0 |
| the readers against the judge | 706 | 91 % (87-94) | 2 % | 6 % | 0 | 0 | 1 % | 0 |

- **The build from A's readings** is a trial in a scratch folder with #1497's `tools/carriageway.py` and today's road graph. The same build with no reading at all scores as today's, row for row, so the gain is the readings'. It is
  likely a low figure: one section of a street was read and not its neighbours, and an edge keeps the rules' count of lanes while under a third of its stations are read.
- **The build loses more than half of what the readers have** (87 to 41 %), mostly in the lanes' widths. The tram streets lose as much (71 to 44 %).
- **Why the readers agree more than on the tram streets**: no rails, few bus lanes, and two flights. How much each of them adds was not measured.
- **Whether something is there at all**, of the 94 sections, all three readers / only one or two: a bus lane 9 / 0, a cycle lane 17 / 2, cars along the kerb 28 / 4, cars at an angle 8 / 0, a median 29 / 1, a short island 4 / 3, a painted bus
  stop 5 / 1. **Where the count of lanes changes inside a section they agree least**: 17 / 10. A bus stop's own bay is a `parking` strip in this format, and only its painted box tells it apart.
- At the 33 sections that all three call clear they agree at 91 % of the rows, at the others 85 %.

**The judge** saw the readers' answers and the build's without names. By its verdicts the readers' rows are right at 630 of 706, wrong at 30 and not to be settled at 46; the build's are right at 35 of 268. Of the readers' 30 wrong rows
14 have the wrong way.

## Would cars drive over kerbs or into parked cars?

| Car lanes that lie 0.5 m or more on ... | parked cars | an island | past the kerb | any |
|---|---:|---:|---:|---:|
| today's build, by the readers | 44 | 40 | 76 | 159 of 1,860 (8.5 %) |
| the build from A's readings, by B and C | 21 | 22 | 35 | 76 of 1,248 (6.1 %) |
| a reader, by another reader | 8 | 14 | 27 | 46 of 3,487 (1.3 %) |

**Against IPR's survey**, which no reader has a hand in: 12 of 448, 16 of 446 and 10 of 437 lanes of the three readers lie 0.5 m or more off the surveyed road (2 to 4 %), and 17 of 413 of the build's, which takes its kerbs from that survey.
A third of the lanes lie where the survey has no road at all, and there it says nothing.

**The way.** Cars parked nose to tail do not always tell it, and where nothing is painted a reader halves the road. At six sections a reader had a way that OSM's one-way street does not: 9480, 8409 and 6962 (all three
readers), 8051 and 8339 (two), 7545 (one). The judge sides with OSM at four of them, with the readers at 8409, and leaves 6962 open. Built as read, cars would meet head-on there. #1497's rule refuses such a lane, so none is built.

## The sections' ends and the junctions

Of the 36 mouths that lie in a picture and that the junction readings hand over, three have a guessed lane. At the other 33 the reader's nearest row (at most 14 m away) has the junction's lanes each way at 32, 32 and 31, their middles a median
0.1 m apart and all within 0.5 m at 27, 31 and 30. The two that differ: 8051 (two readers have the way wrong) and 8159 (a lane that opens towards the junction). The junctions' readers saw the same April photo.

## Cost

| | tokens | time, one after another |
|---|---:|---:|
| a section, one reader | 8,960 | 21 s |
| the calibration: three readers and the judge | 3.55 million | 2.1 h (about 20 minutes, up to twelve at once) |
| **the whole set, one reader** (4,260 more) | **38 million** | 25 h (about 4 h with six at once) |
| primary and secondary streets alone (1,612 more) | 14 million | 9 h |
| a second reader on a tenth of the set | 4 million | 2.5 h |

Tokens as the readers' runs report them, without what is read again from the cache. #1497's readers took some 3,200 a picture: one flight, the street's pictures in order, 95 to a run. In that form the set would take about 14 million. Whether it is read as
well then was not tried. The whole set needs 266 tiles of April and 1,708 of August more, about 1.4 GB, and some 3 hours of drawing on one core.

## The cheaper form, and the primary and secondary streets (25 December)

The maintainer's answers of 25 December: try the cheaper form first, and read these streets. In half an hour both were begun. **The cheaper form**: April's picture alone, August's only where a fifth of April is
dark, no long view, the sections in order along their street.

**The test**: 109 sections, the sample's 38 primary and secondary ones with a neighbour on either side. On the 37 without road works (reader D the cheaper form, A to C the full one):

| | Rows | Right | Lane count | Width or place | Bus lane | Cycle lane | Parking |
|---|---:|---:|---:|---:|---:|---:|---:|
| D against A, B and C | 504 | 80 % | 12 % | 4 % | 3 % | 2 % | 3 % |
| A, B and C against each other, the same sections | 502 | 82 % | 10 % | 7 % | 1 % | 1 % | 3 % |

So it reads about as well. The judge agrees with D at 77 % of 92 rows and with A to C at 89 %, but it had seen the answers of A to C and not D's.

**What was read**: all 1,650 sections, 73.4 km: 649 primary, 1,001 secondary, once each. 783 clear, 858 partly, 9 not readable, 55 with road works. 1,432 of them on 25 December, the last 218 (9586 to 10356) on 29 December.

| Today's build against these readings, without the road works | Rows | Right | Width or place | Lane count | Cycle lane | Parking | Bus lane | Lanes on a kerb, an island or parked cars |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| primary | 1,510 | 16 % | 50 % | 27 % | 11 % | 11 % | 5 % | 9.3 % |
| secondary | 2,379 | 18 % | 47 % | 23 % | 31 % | 18 % | 5 % | 8.0 % |
| both | 3,889 | 17 % | 48 % | 24 % | 23 % | 16 % | 5 % | 8.5 % |

- **The way**: where the build has one way alone, by OSM (332 sections), the reading has another at 53. OSM's stands there, and each is worth a look.
- **Haste.** The batches of 25 December after the test had a time limit, 4 to 10 minutes. Readers of three of the later ones (m41, m45, m47) say they left out the second look at each picture, so small marks and shaded kerbs may be missing there.
  Those of 29 December had no limit.
- **Cost**: on 25 December 7.8 million tokens, 5,400 a section (6,300 in the test) for the full form's 9,000, and 12 seconds; on 29 December 1.7 million, 7,600 a section.

## A second reader on a random tenth (29 December)

156 sections, 7.0 km, drawn with seed 1541 from the 1,541 outside the test, in runs of up to three along a street. Reader E had D's pictures and instructions and not its answers. Six have road works by either reader or cannot be read, which leaves 150.

| D and E, each held to the other | Sections | Rows | Right | Lane count | Width or place | Cycle lane | Parking | Bus lane |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **all** | 150 | 704 | **86 %** (81-90) | 6 % | 6 % | 3 % | 1 % | 1 % |
| primary | 48 | 232 | 83 % | 7 % | 9 % | 0 | 1 % | 1 % |
| secondary | 102 | 472 | 87 % | 5 % | 4 % | 5 % | 0 | 0 |
| both readers say clear | 69 | 324 | 90 % | 2 % | 6 % | 0 | 1 % | 1 % |
| the others | 81 | 380 | 82 % | 8 % | 5 % | 6 % | 1 % | 0 |
| read under the time limit or in the first batches | 133 | 622 | 87 % (82-92) | 4 % | 6 % | 2 % | 1 % | 0 |
| of the last 218 | 17 | 82 | 73 % (56-88) | 15 % | 2 % | 10 % | 0 | 2 % |

- **As good as the full form**, whose readers agree with each other at 87 % (and at 82 % on the primary and secondary sections of the test). 1.6 % of one reader's lanes lie on the other's kerb, island or parked cars; it was 1.3 %.
- **Haste did not show.** The sections read under the limit agree at least as well as those read without. Of the three batches without a second look only two sections are in the tenth (8814, 8815): D has a cycle strip there and E none, and the look below sides with D.
- The last 218 agree less, but 17 sections are few, and their spread takes in the others' figure.

**Where they differ, a second look.** 39 sections differ in something, 27 of them in lanes, a bus lane, a cycle lane or parking. Reader J looked at those 27: at the pictures first, then at the answers of D, E and the build, shuffled and without names, as the judge of the calibration did.

| Answers at the 27 sections | Right | Wrong | Open |
|---|---:|---:|---:|
| reader D | 50 | 14 | 11 |
| reader E | 43 | 21 | 12 |
| today's build | 3 | 78 | 3 |
| D, at the 36 heights where the two differ | 18 | 9 | 9 |
| E, at the same heights | 9 | 18 | 9 |

- **So about 4 % of D's 372 rows at the tenth are wrong and 3 % cannot be settled from the pictures.** What both readers get wrong alike is not in that, nor are the 12 sections that differ in a width alone.
- **What stays open** is mostly what counts as this street: a ramp or a carriageway beside it, a pale strip without paint, a lane that has only begun to open, and the way of a street without arrows (10239).
- With the three readers put together by `street_reading.py`'s rule (two of them have the same lanes) 364 of the 372 rows stand. Eight do not, at 7712, 7739, 8064, 8065, 8788 and 10239.
- **Cost**: 0.9 million tokens for E, 5,900 a section, and 0.4 million for J, 14,500 a section.

The records: `street_corridors.py --unpack --pack docs/research/street-reading-main-2026-12.json.gz --out FOLDER`.

## Doing it again

```bash
python -P -E tools/street_corridors.py --unpack               # the sample and every record, from the .json.gz beside this note
python -P -E tools/street_corridors.py --table A B C --judge J
python -P -E tools/street_corridors.py --ends A B C
python -P -E tools/street_corridors.py --kerbs A B C J
```

`--ends` needs `raw/junction-reading/corridors.json.gz`. The verdicts on each answer are in the judge's records (`verdict`, by height and by whose answer it was). The figures of the build from A's readings need that build: `street_reading.py --gather A`, then
`carriageway.py --out` into a folder given as `--root`.
