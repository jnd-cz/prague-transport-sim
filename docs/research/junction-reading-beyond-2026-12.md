# Reading the junctions beyond the tram streets (#1505), 24 December 2026

The same method as for the tram junctions ([results](junction-reading-2026-12.md), [the readers' instructions](junction-reading.md)), used
unchanged on the junctions beyond them that the city's traffic drives. Drawn and read on the maintainer's server. The set:
`tools/junction_corridors.py`.

## The set

Junctions of the published lanes, over 15 m from a timetabled route's track, on the ground, with three arms or more that are streets, on a main street
(two arms tertiary or higher) or a street with 20 bus trips or more a working day, up to 800 m along those streets from a junction of the tram's set.

| | junctions |
|---|---|
| beyond the tram's, three streets or more | 6,049 |
| on a main street or a bus street | 2,151 |
| within 500 / **800** / 1,200 / 2,000 m along them of a tram junction | 783 / **1,122** / 1,495 / 1,925 |

1,122 junctions, 3,963 arms, 8,000 paths, numbered from 2001. 17 lie on tram tracks no timetabled route uses.

## What was read

| | |
|---|---|
| usable | 1,112 of 1,122. Not usable: 2139, 2304, 2469, 3027, 3076 and 3082 (works), 2349, 2669, 2676 and 3097 (shade, crowns, a bridge) |
| lanes, of them a guess | 7,646, 2,262 |
| arms with every lane seen / some / every one a guess | 2,321 / 231 / 1,179 |
| arms unreadable or taken back / under road works / without a car lane | 111 / 85 / 3 |
| street ends handed over by `read_mouths` with OSM's ways | 2,562, of them 2,363 with no lane left out as a guess |
| arms cars come in by, with a left turn, with a lane of its own for it | 3,403, 2,221, 267 |
| the published build's paths: right / not judged / something wrong | 4,713 / 410 / 2,877 (36 %) |

What is wrong with the paths, most often: a lane it should not start or end on 1,654, an island 626, a way not allowed 450, a corner 436, the oncoming lane 352, a
kerb 324. 75 ways have no path. The build is main's division, not #1497's.

**Guesses are many here**: at 1,179 arms, 30 %, no lane was seen by paint, kerb, rails or cars, mostly side streets without paint. On the tram junctions it was 656 of 3,419 before
those arms were read again on two flights, 300 after. The same second reading is not done here.

## Two readers

| field | calibration, 30 junctions | random tenth, 109 junctions (seed 1524) |
|---|---|---|
| lanes in, an arm | 116 of 122 | 353 of 364 |
| lanes out | 116 of 122 | 349 of 364 |
| lanes' places within 0.5 m | 210 of 244 | 640 of 728 |
| arrows | 115 of 122 | 349 of 364 |
| which way is allowed | 398 of 422 | 893 of 938 |
| from which lanes | 331 of 334 | 685 of 688 |
| a left turn has its own lane | 109 of 112 | 216 of 218 |
| stop line there | 121 of 122 | 361 of 364 |
| path of the build right | 304 of 329 | 676 of 722 |

One model twice on one picture: agreement, not proof. In all 131 runs every first part was saved before the build was opened, by the readers' tool calls. An independent check has been done since
([on the PR](https://github.com/jnd-cz/prague-transport-sim/pull/1524)): fit for a build on a set of places, on the conditions met below.

## What to know when using it

- **One-way side streets.** Where a street has no paint, a reader often writes two ways. In the calibration the readers split so at nine arms, and OSM has a one-way street at all nine.
  OSM's `oneway` stands, as on the tram junctions.
- **Readings taken back to agree with the build.** In 2201 to 2390 readers withdrew guesses because the build has the street one-way, not for anything in the picture (35 of the first 402
  junctions have something withdrawn). From 2391 on their task said that this is no reason: 22 of 720. Withdrawn arms and ways are built from nowhere; the first reading is in the pack.
- **Road works.** 100 arms at 51 junctions are marked `works` and hand nothing over, 3 of them by hand (works.json) as neither the field nor the words named them.
- **The street beside.** A lane of the neighbouring street that runs the same way as this one is still handed over (2007 D).
- **An overlooked mark.** Of three records I held to their pictures (2769, 2806, 2975), eight of nine arms stand; at 2975 C the reader missed a painted triangle 21 m out.

## Handing the lanes to the streets

`junction_paths.street_ends(reading, edges)` is the one way to the street division (#556), for both sets: OSM's ways, no lane that was a guess, nothing from an arm under works. Now 3,186 street ends of the
tram set and 2,562 of this one.

**A lane of a road beside is left out.** At 2030 C the only lane seen is the aisle of a car park, 12 m from the street whose end it was handed to. The roads' file has that aisle closed to cars, so its line
was not asked for. A lane that lies on the line of such a road (a busway, a car park's aisle), 2 m or more from the street's own line, is now that road's. Counted on both sets: lanes left out at 132 and 12 street
ends, 75 of the lanes bus lanes, mostly of a busway that is an edge of its own; with nothing else seen the end is not handed over (2030 C, 2079 A; tram set 1007 B, a car park's aisle again, and 28 F, 73 A, 92 A, tracks).

### Lanes shut by works

2490 B's strip of worn concrete, read as a bus stop's bay, is a lane shut by beacons. **A rule can list such strips, not decide.** The list (`junction_reading.py --shut`): a strip 2.5 m wide or more
that the reader took for no lane by guess, beside a lane in that was seen. It named 30 arms of both sets; the 24 that hand lanes over were looked at on both flights:

| | arms |
|---|---|
| a lane shut by works in April, open in August | 3: 2490 B, 23 A, 420 A |
| repainted since, two lanes in where April has one wide surface | 1: 508 A, left as it was read |
| a bus stop's bay, hatching, parking, a roundabout's middle, the flare of a corner | 20 |

Painted strips as wide are not listed: this set's 52 on the kerb side of a lane in were looked at on April's picture and none is a shut lane. The tram set's 29, and those on a lane's left, were not looked at. One more arm, 311 B, came out of the notes (a fence over half the street). The four under works are marked in works.json
beside their set's plan ([2490 B, 23 A, 420 A and 508 A, April left, August right](../reviews/1505-shut-lanes.jpg)). The list still names the other 27: it is to look at, and nothing is built from it.

**The summer flight is the newer one.** It was flown on 12-13 August 2026, not in June 2024 as its service says and as the readers of both sets were told
([data](prague-geodata-2026-12.md)). The lanes stay April's, but where a note says that the summer has other paint, August's is what lies there now: the notes of 157 junctions speak of a second flight or of older paint, many only for what a shadow or a roof hid.
The arms under works in April (127 and 100) are worth reading again on August's picture: for this set done since, below.

## Held to August's picture

The same day 637 arms of this set were read again on both flights, with August's as the newer: those under works, those guessed for shade, crowns or a blur, and all of the junctions not
usable before. [How such looks are taken in](junction-reading.md) is one rule for both sets: August's lanes only where two readers saw the same, April's lanes where the works came after April.

| | April alone | one reader enough | both readers |
|---|---:|---:|---:|
| junctions that can be used, of 1,122 | 1,112 | 1,120 | 1,113 |
| arms under works, left out | 100 | 46 | 92 |
| street ends handed over | 2,562 | 2,899 | 2,613 |
| of them with no guess left out and every lane's way told | 2,261 | 2,487 | 2,303 |
| of them whose lanes were seen in August | 0 | 301 | 45 |

No street end is lost, and none of the 2,562 has other lanes than before. **286 more rest on one reader's word**: at 267 arms nobody looked a second time (only 127 of the 637, a random fifth, were read twice), at 12 the two differ. The other 2,568 rest on April's picture
alone until the rest of this set is held to August's.

Of the 127 arms two readers held to August, they differ at 15: at 3 on whether it is under works (2437 B, 2671 A, 2874 C), at 12 on the lanes seen (2015 A and B, 2027 D, 2056 B, 2086 D, 2150 C, 2219 A,
2475 D, 2571 C, 2700 C, 2791 B, 3092 A). None of them takes August's lanes.

The gathered file is not in use: it waits for an independent check, made blind. `corridors.json.gz` is still April's.

## Built on both divisions

The night of 24 to 25 December, with April's files: main's published division, where only the arrows and closed ways of a junction act, and #1497's (`87c2a8ab`), where its street ends act too. Each without readings, with the tram's set and
with both. The paths are held to the survey's street surface; nothing was driven.

| | main: none | tram | both | #1497: none | tram | both |
|---|---:|---:|---:|---:|---:|---:|
| all junctions: paths | 34,777 | 34,688 | 34,668 | 34,921 | 34,819 | 34,797 |
| over an obstacle | 4,761 | 4,743 | 4,742 | 4,638 | 4,608 | 4,540 |
| of an unnatural shape | 3,857 | 3,842 | 3,840 | 3,865 | 3,835 | 3,829 |
| junctions of this set: paths | 4,481 | 4,481 | 4,462 | 4,484 | 4,484 | 4,461 |
| over an obstacle | 447 | 447 | 446 | 440 | 440 | 374 |
| of an unnatural shape | 209 | 209 | 207 | 208 | 208 | 200 |
| approaches with a junction's arrows taken | 0 | 491 | 877 | 0 | 519 | 909 |
| ways closed by the picture | 0 | 70 | 102 | 0 | 70 | 102 |

- **The street ends mend paths, the arrows hardly do**: 66 fewer over an obstacle on #1497's division, 1 fewer on main's. Of the paths there in both builds 74 lose an obstacle's fault and 9 get one.
- **1,102 more street ends stand as the junction's picture was read** on #1497's division (538 with the tram's set, 1,640 with both).

### Parking lost beside the street ends: not to be built so

#1497's `run_on` carries a station's reading up to 30 m to stations nobody read. Beyond the tram streets no street was read, so a junction's reading runs on along the street, with no parking or with that of its own place:

- **Parking goes where cars stand**: 6.9 km of strips along the street at 559 stations of 218 edges, 6.0 km of it from TSK's survey; 1.6 km more go at the street ends themselves. In 20 of 20 streets drawn at random from those with TSK's strips April's picture shows cars parked on the
  strips lost ([four of them](../reviews/1505-parking-run-on.jpg), the tram's set left, both right).
- **Parking comes into the crossing**, 2.7 km, where the station the junction was read at had some.
- Lanes over 4.5 m wide grow from 105.6 to 110.5 km, shoulders shrink from 322.0 to 309.6 km.

A junction's reader wrote down lanes, not parking. The rule belongs to #556. Two forms of it were tried in a scratch copy, for a station nobody read beside one taken from a junction (25 December):

| on #1497's division | tram's set | both sets, as #1497 has it | form 1: keeps the parking it would lose | form 2: keeps its own unless both have as many strips |
|---|---:|---:|---:|---:|
| parking gone beside the street ends, km | | 6.9 | 0.1 | 0.4 |
| parking come there, km | | 2.7 | 2.9 | 0.3 |
| parking gone at the street ends themselves, km | | 1.6 | 1.6 | 1.6 |
| lanes over 4.5 m wide, km | 105.6 | 110.5 | 109.1 | 108.8 |
| shoulders, km | 322.0 | 309.6 | 310.1 | 313.8 |
| paths beyond the tram streets over an obstacle | 440 | 374 | 374 | 375 |
| of an unnatural shape | 208 | 200 | 200 | 200 |
| street ends as the junction was read | 538 | 1,640 | 1,640 | 1,640 |

- **Form 2 is the one to take.** It costs one path. The parking form 1 adds beside it is wrong in 15 of 19 streets drawn at random: it lies on the zebra or in the mouth. In the other 4 cars stand on at least part of it ([five streets, upper row](../reviews/1505-parking-two-forms.jpg): form 1 left, form 2 right).
- **Neither mends the street ends themselves.** At the station the junction was read at, its lanes replace the station's own division, parking too. In 15 of 19 streets drawn at random cars stand on the strip that goes; in 4 none is clearly seen (same picture, lower row: the tram's set left, form 2 right). Such a station needs its own parking kept wherever the read lanes fit beside it. Not tried.

## The files

`raw/junction-reading/corridors.json.gz` (for the build, the form of `readings.json.gz`) and `corridors-readers.json.gz` (every reader's file, the legends, the plan, the draws, works.json). The second is in the
store as `store/handoff/junction-reading-server-2026-12-24e.json.gz`. On another machine:
`junction_corridors.py --unpack THAT_FILE`, then `--keep S T`: it has a folder of its own and leaves the tram set's files alone. Orthophoto: 1,408 tiles fetched, 985 MB. Readers: 23.7 million tokens.
