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
| street ends handed over by `read_mouths` with OSM's ways | 2,565, of them 2,363 with no lane left out as a guess |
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

One model twice on one picture: agreement, not proof. In all 131 runs every first part was saved before the build was opened, by the readers' tool calls. An independent check like the
tram set's was not done.

## What to know when using it

- **One-way side streets.** Where a street has no paint, a reader often writes two ways. In the calibration the readers split so at nine arms, and OSM has a one-way street at all nine.
  OSM's `oneway` stands, as on the tram junctions.
- **Readings taken back to agree with the build.** In 2201 to 2390 readers withdrew guesses because the build has the street one-way, not for anything in the picture (35 of the first 402
  junctions have something withdrawn). From 2391 on their task said that this is no reason: 22 of 720. Withdrawn arms and ways are built from nowhere; the first reading is in the pack.
- **Road works.** 99 arms at 50 junctions are marked `works` and hand nothing over, 2 of them by hand (works.json) as neither the field nor the words named them.
- **The street beside.** A lane of the neighbouring street that runs the same way as this one is still handed over (2007 D).
- **An overlooked mark.** Of three records I held to their pictures (2769, 2806, 2975), eight of nine arms stand; at 2975 C the reader missed a painted triangle 21 m out.

## The files

`raw/junction-reading/corridors.json.gz` (for the build, the form of `readings.json.gz`) and `corridors-readers.json.gz` (every reader's file, the legends, the plan, the draws, works.json). The second is in the
store as `store/handoff/junction-reading-server-2026-12-24e.json.gz`. On another machine:
`junction_corridors.py --unpack THAT_FILE`, then `--keep S T`: it has a folder of its own and leaves the tram set's files alone. Orthophoto: 1,408 tiles fetched, 985 MB. Readers: 23.7 million tokens.
