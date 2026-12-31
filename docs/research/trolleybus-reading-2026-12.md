# The trolleybus routes read from the orthophoto: what is there, and how far it can be trusted (#1543)

Records for later, asked by the maintainer on 24 December 2026. **No build reads them yet.** The independent blind re-read is done: [what is fit to build from](#the-blind-re-read-of-29-december-2026).
Read on 24 and 25 December 2026 from IPR Praha's two flights of 7 and 8 April and 12 and 13 August 2026. Tool: `tools/trolleybus_reading.py`; the junctions with `tools/junction_reading.py`.
What each reader was told: [trolleybus-reading.md](trolleybus-reading.md) and [junction-reading.md](junction-reading.md).

## The routes, and which were built before the photos

Lines 51, 52, 53, 58, 59 and 275 of the pinned timetable (feed of 21 October 2026, route type 11).

| Line | Wire finished | With passengers | Full service | Source | Photo to go by |
|---|---|---|---|---|---|
| 58 | before full service | | 1 February 2024 | [pid.cz](https://pid.cz/trolejbusy/) | April |
| 59 | before full service | | 6 March 2024 | [pid.cz](https://pid.cz/pravidelny-provoz-nejdelsich-trolejbusu-v-cr-zahajen-autobusova-linka-c-119-se-zmenila-na-trolejbusovou-c-59/) | April |
| 52 | by January 2026 | 1 April 2026 | 21 September 2026 | [fdrive.cz](https://fdrive.cz/clanky/v-praze-je-hotova-dalsi-trolejbusova-trat-svezeme-se-uz-na-jare-15961), [pid.cz](https://pid.cz/trolejbusy/), [kurzy.cz](https://zpravy.kurzy.cz/875208-linka-137-se-od-21-zari-meni-na-trolejbusovou-linku-52/) | April |
| 51, 53 | June 2026 | 26 June 2026 | 2 November 2026 | [fdrive.cz](https://fdrive.cz/clanky/repriza-po-pulstoleti-na-strahov-a-borislavku-projel-vlastni-silou-prvni-trolejbus-16844), [DPP](https://pid.cz/dpp-zahajil-zkusebni-provoz-na-trolejbusovych-linkach-51-a-53/), [pid.cz](https://pid.cz/trolejbusy/) | **August**: April shows the building site |
| 275 | none of its own | not found | | no wire is read along it | April |

All six existed when at least one of the photos was taken, so none is left out.

| Streets the routes use, each once | 45.0 km |
|---|---|
| looked at closely, 54 m a picture: local OSM has a trolley wire there, or a piece beside has | 24.6 km |
| in strips, 125 m a row: thought to have none | 18.4 km |
| left to the tram's reading (#1511): within 12 m of a tram route's track and on a picture its readers had | 1.95 km, 41 of its pictures |

53 more of the tram's pictures lie on these routes but were only planned, never read, so those streets are read here.

## What was read

| Set | Pictures | Unreadable |
|---|---|---|
| the wire's supports | 495 | 0 (208 partly hidden) |
| strips | 58 (171 rows), and 10 controls (15 rows) | 2 rows |
| stops | 145, 7 of them on a second picture | 2 |
| loops and terminals | 30 | 0 (20 partly hidden or cut by the frame) |
| junctions neither of #1505's sets holds | 65 | 1 (5013, road works) |

Of the 163 junctions on the routes with three streets or more, 34 are in #1505's tram set and 64 in its set beyond it. They are not read again.

### The wire and its supports

| Masts and gates read `high` or `medium`, each once | 1,046 |
|---|---|
| on one of DPP's trolleybus poles (`dpp`) | 757 |
| on a support of the tram's sources (`tram`), in streets shared with trams | 215 |
| on another pole or lamp post of the city's archive (`archive`) | 35 |
| on nothing known | 39 |

- 511 hold the wire by an arm, 469 by a cross wire, 29 by both, 36 stand between the ways with an arm to each side. 479 carry a lamp as well.
- 543 more tall poles are read with no wire seen on them (`pole`), mostly lamp posts.
- **The wire** is read over 22.8 km of these streets: both ways 19.8 km, one way 3.1 km. Over 1.8 km there is none, and 0.13 km cannot be told.
- **House fronts are not read.** A cross wire that runs to a front, or to something unseen, is one of 334 `loose` wires. 106 `nodes` mark cross wires that end in the air.
- **Starts and ends** (`ends`): 30 marks, some of one place on two pictures, only one of them `high`. The stretches in `wire` are the better source for where the battery sections begin.

### Stops

| How the bus stands | bay 62, running lane 62, bus lane 10, road of its own 6, island 3, not to be told 2 |
|---|---|
| shelter seen | at 93 of 145; 4.1 m long in the middle (80 % between 3.3 and 8.3 m) |
| bay, taper to taper | 55 m in the middle (40 to 82 m); some run on past the frame |
| the stop's paint on the road | at 88 |
| the post's place | at 116, of them 60 `high` and 40 `medium` |
| a trolley wire along the stop | yes at 70, no at 61, not to be told at 14 |
| a bus lane before and after | at 13; at one side only 6 or not to be told on the other |

### Loops, terminals and junctions

30 pictures: 15 show an ordinary street with stops and no turning place, 7 a loop of its own, 7 a bus station, one a way round a block. 162 stands, 50 platforms, 39 shelters. Nine pictures lie where local OSM has a wire off every trip's way, as
the timetable's shapes end at the last stop and not in the loop.

Junctions: 64 usable, 232 arms, 14 of them under road works, 496 lanes of which 127 are a guess. At 77 arms every lane is a guess (33 %; 30 % in #1505's set beyond the tram). Of the published build's 523 paths 274 are right, 225 have something wrong, 24 are not judged.

## How far it can be trusted

### Two readers

The same model twice on the same picture: agreement, not proof. The first 20 pictures of each set were read by both, then a random tenth.

| | Calibration and tenth |
|---|---|
| supports both have / one alone has | 247 / 33, of which 3 are masts |
| their places, median and 90 % | 0.14 and 0.41 m |
| what a mast holds | 136 of 143 |
| a wire or none, a place each 5 m | 698 of 720 |
| a strip's row has a wire or not | 82 of 84 |
| **stops**: how the bus stands | 33 of 33 |
| as many shelters; their length | 31 of 33; within 0.1 m at 90 % |
| the same post, where both have one | 23 of 24 |
| a bay's four places along the street, 90 % | 2 m (calibration), 5 m (tenth) |
| **loops**, on 10 pictures after the instructions were changed: the form | 7 of 10 |
| as many stands, platforms, shelters | 5, 4 and 6 of 10 |
| **junctions**, 20 of 65: lanes in, lanes out | 65 and 64 of 65 arms |
| arrows, ways allowed, path of the build right | 64 of 65, 153 of 158, 129 of 135 |

### Against what the readers were not shown

- **DPP's trolleybus poles** (city's technical map, asked in December 2026). Of the 828 on these pictures 785 are read (95 %), 757 as a mast and 28 as a pole with no wire seen. 0.20 m off in the middle, 0.56 m at 90 %. The 43 missed stand mostly under trees or in deep shade.
- **Masts on nothing known**: I looked at 12 of the 39, drawn at random. Ten have a mast at the mark, one is a road sign's gantry (picture 136), one lies in shade too deep to tell (68).
- **Local OSM's wire**: both have a wire over 22.1 km and none over 1.2 km. Eight pictures differ over their whole length, and DPP's poles side with the reading at all eight. OSM lacks the wire at 69, 296, 373 and 495 and draws one that is not there at 84, 85, 363 and 364.
- **Strips miss wires.** Fifteen rows of wired streets were mixed in unsaid. The first reader found the wire in 10, the second in 11. So an empty row is weak evidence by itself. DPP has a trolleybus pole on 5 of the 171 rows. Those are three places, read closely then: two do have a wire over one way (493 on line 58, 495 on line 51), one has none (494).
  The other 166 rows rest on three things together: none read, next to none in OSM, no pole of DPP's.
- **The timetable's stop points are no place for a bus stop's post**: 5 m from the read post in the middle, 21 m at 90 %, over 10 m at 25 of 100. The post stands 0.3 m from the front end of the stop's paint in the middle.

## What could not be read

- Anchors on house fronts, and which of two wires a shared cross wire carries.
- The two stops at Terminál 2 (pictures 2605 and 2606), under a roof; whatever stands under crowns in August on lines 51 and 53, whose April photo shows no finished wire.
- The post at 29 stops, and most shelters under trees.
- How buses turn where the way leaves the frame or runs under a roof: Terminál 1 and 2, Nádraží Veleslavín, Na Knížecí, Bořislavka.
- The wire over pale paving: at Stadion Strahov and Letiště.

## Three things a later user must know

1. **On lines 51 and 53 April is wrong.** Lamp posts seen there in April are gone in August, and masts seen in August were not up. Take August's reading, and do not fill its gaps from April.
2. **A mast in a tram street is not proof of a trolleybus wire on it.** Where `tram` is set, the reader often saw only that both wires hang on the same cross wires. #1511's own reading there did not ask about the trolleybus at all, and it waits for its blind re-read too.
3. **The stands in the loops are the weakest part**: two readers had as many at 5 of 10. Use a loop's `form`, `wire` and what is `high`. Do not count buses by its stands.

Also: the junctions' instructions and pictures call the second flight "summer 2024". It is August 2026 (#1511).

## The blind re-read of 29 December 2026

43 pictures and 8 junctions, seed 20261229, drawn as [below](#before-any-use-a-blind-re-read) before anything was looked at: nine readers (Opus 5.6, high effort), 0.98 million tokens. They had a folder outside the repository with the pictures, the briefs and a plan without the reasons; their logs show nothing else opened,
and their files were hashed before the pack was unpacked in full. The junctions' readers saved what they saw on the plain photo before they opened the build's lines. I then looked at each difference on both flights, knowing which reading was which.

| | Blind and first agree | Where they differ: first right / blind right / either, or cannot be read | Verdict |
|---|---|---|---|
| **wire**, 20 pictures: a support of the first reading found again | 73 of 77 (0.14 m in the middle, 0.40 m at 90 %); 5 more by the blind reader alone | 7 / 0 / 2 | fit |
| a mast or a pole without a wire | 67 of 73 | 0 / 0 / 6 | fit |
| **what a mast holds** | **38 of 50 (76 %)** | 1 / 7 / 4 | `arm` fit, **`span` not**; [read again since](#what-each-mast-holds-read-again) |
| a wire or none, a place each 5 m; over which ways | 208 of 215; 198 of 207 | 1 / 0 / 0; 1 / 1 / 1 | fit |
| **strips**, 4 pictures: a row has a wire; a mast | 12 of 12; 12 of 12 | | fit as before: an empty row is weak evidence |
| **stops**, 15: how the bus stands | 13 of 14 | 0 / 0 / 1 | fit |
| a shelter or none; its length within 1 m | 14 of 14; 7 of 7 | | fit |
| the post seen or not; the same post within 1.5 m | 13 of 14; 10 of 10 | 1 / 0 / 0 | fit, but `low` as for the bus stops |
| a bus lane before / after; a wire over it | 12 of 12 / 14 of 14; 12 of 12 | | fit |
| **loops**, 4: the form; the wire; as many shelters | 4 of 4 each | | fit |
| as many stands; the same stand within 5 m | 3 of 4; 10 of 13 (77 %) | 1 / 0 / 0 | `high` fit, the count not |
| as many platforms | 1 of 4 | 0 / 1 / 2 | not fit |
| **junctions**, 8 with 29 arms: lanes in; out; arrows | 27; 28; 27 of 29 | 5 / 0 / 0 | fit |
| the lanes' places | 50 of 58 (86 %) | 3 / 0 / 5 | fit; a `guess` is a guess |
| ways allowed | 74 of 84 (88 %) | 1 / 0 / 9 | fit with that caveat |
| a path of the build right | 38 of 42 (90 %) | 0 / 3 / 1 | fit |

- **`span` against `arm`**: of the 20 masts for which the first reading writes `span` and the blind one a hold too, six have an arm (95, 486 twice, 492 three times). Of its 28 with `arm`, 27 have one. So the field was [read again](#what-each-mast-holds-read-again).
- **Against DPP's poles**: on the 20 pictures the first reading has 34 of 37, the blind one 35.
- **Small samples**: four strips, four loops and 14 stops can show a field to be bad, not prove it good.

## What each mast holds, read again

**Fit to build from since 29 December 2026, with the three caveats below.** The maintainer decided that day that the pictures with a `span` are read again for this one field. `--holds` takes every mast on them, each once by place: 626 masts of 231 pictures. Each has [a picture of its own](trolleybus-reading.md#what-a-mast-holds-set-m), both flights side by side, over the road's whole width.
18 runs and two for the calibration (Opus 5.6, high effort), 5.3 million tokens. No reader was told the first word; their logs show nothing opened but the masts' pictures, the brief and their own crops.

On 31 December a third reader (O, ten runs, 3.0 million tokens) looked at 313 of them, not told what the others had said: all 112 whose word had been overturned, all 169 whose word was kept without a `high`, and 32 controls. **Now the word that most of the readings say counts, the first one among them.**

| The first word | Masts | The same now | Has an arm after all | Other |
|---|---|---|---|---|
| `span` | 476 | 429 (90 %) | 24 (12 `arm`, 12 `arm+span`) | 11 `none`, 12 `?` |
| `arm` | 117 | 95 (81 %) | 6 `arm+span` | 10 `span`, 4 `none`, 2 `?` |
| `arm+span` | 30 | 17 | 2 `arm` | 9 `span`, 2 `?` |
| `both` | 3 | 3 | | |

| The third reader against the other two | Masts | Says the new word | Says the first word | Neither |
|---|---|---|---|---|
| overturned on 29 December | 112 | 68 | 32 | 12 |
| kept, not `high` | 169 | 150 | | 19 |
| controls | 32 | 31 | | 1 |

So three in ten of the overturned words were the second reader's slip: one reader alone should not overturn another.

| Check | Result |
|---|---|
| calibration, 32 masts with a settled answer, two readers | 28 and 26 right; the main reading, later, 29 |
| the second reader's 64 masts, drawn by the seed | 58 the same (91 %): `span` 42 of 47, `arm` 11 of 11, `arm+span` 4 of 4, `both` 1 of 2 |
| 16 overturned masts drawn by the seed, looked at with the names known | the new word right at 11, five cannot be read |
| the 16 masts the main reader turned from `arm` to `span` | the new word right at 6, the first at 2, eight cannot be read |
| 8 of the 412 that stayed `span` | 7 right, one cannot be read |

- **Most readings count**, two at the least: a support keeps `first`, the first reading's word, beside `hold` and `held` (how sure, the surest of those who say so), and `said`, every reader's word, where they are not all the same. With no such word `hold` is `?`.
- **Leave out what went from `arm` to `span`** (10 masts, `first` is `arm`): the photo mostly does not tell, though two readers now say the same. On a road with tram tracks in the middle a line's end is lost over the ballast.
- **`arm+span` is the weakest word**: that something holds the wire there is safe, whether an arm or a wire besides is not.
- **`none` (15) holds no wire**: lamp posts and traffic lights that a wire passes by. No support of the wire. `?` (16) is unknown.
- The other 435 masts, on pictures without a `span`, keep their first word (402 `arm`, 33 `both`).

## Before any use: a blind re-read

An independent session, on a machine with the tiles or the right to fetch them:

```
python -P -E tools/trolleybus_reading.py --unpack trolleybus-reading-server-2026-12-25c.json.gz --blind   # the plan and the draws, no reading
python -P -E tools/trolleybus_reading.py --sample SEED          # a seed of its own, chosen before it looks at anything
python -P -E tools/trolleybus_reading.py --tiles --fetch --only …   # the numbers it printed
python -P -E tools/trolleybus_reading.py --pictures --only …
```

The sample is 20 pictures of the wire (four a line), 4 strips, 15 stops, 4 loops and 8 junctions; what both readers had already is left out. Read them, save the reading with its hash, and only then unpack without `--blind` and compare (`--agree`).
A junction's picture needs `tools/junction_reading.py --out …/junctions --pictures`.

## The files

`store/handoff/trolleybus-reading-server-2026-12-25c.json.gz` (size and hash in the pull request): every reader's file (the first round's stops and loops, on narrower frames and other words, under `calibration/`), the plan, the draws, and the readings by place (`readings`, `junctions`). `--unpack`, then `--gather`, make on another machine:

- `raw/trolleybus-reading/readings.json.gz`, city frame, m: `supports` (`at`, `k`, `hold`, `by`, `sure`, `with`, `read` [how many have it, of how many], `pictures`, `lines`, `dpp`, `tram`, `archive`), `wire` stretches, `ends`, `loose`, `nodes`, `strips`, `stops`, `loops`.
- `raw/trolleybus-reading/junctions.json.gz`: the form of #1505's `readings.json.gz`.

The blind re-read: `store/handoff/trolleybus-reading-blind-laptop-2026-12-29a.json.gz`, 21,043 bytes, SHA-256 `744b9a619554dd6a80c26bfd1432a11c64bd5e108d5baa948f60b9889ee4df22`: the readers' files, each difference with its place, and `blind.json` (seed, sample, runs, verdicts).
`--differ A X` lists the differences, `--blind-pack FILE A X` makes the file, `--unpack` puts it back.

What the masts hold: `store/handoff/trolleybus-holds-laptop-2026-12-29a.json.gz`, 88,151 bytes, SHA-256 `cd5dcb5dc7f817cdcd14c964dfdef4e9a4b9fd7f259497e9dbb2a4153245c457`: the masts, every answer, the notes (runs, calibration, looks) and all supports by place with the new words in.
With the third reader's answers and the new rule: `store/handoff/trolleybus-holds-laptop-2026-12-31a.json.gz`, 99,576 bytes, SHA-256 `de70d68d40891ef9e070053c0bbe9d3c194d45ca570eef36523129ee2c42b6a4`. **Use this one.**
Unpacked beside the reading's own pack, `--gather` puts them in again.

Orthophoto: IPR Praha, CC BY 4.0. 847 tiles asked for, 0.62 GB, one request at a time, no refusal. They stay in the machine's cache. Readers: 90 runs, 13.1 million tokens.

## What the same method would cost elsewhere

The maintainer named two later readings. Neither is started. Counts are from the pinned timetable and local OSM; tokens are this reading's own per picture, with a tenth read twice.

| | Bus routes' stops | Railways |
|---|---|---|
| what there is in Prague | 3,463 stop points with a bus, 132 of them read here: **3,331 left** (3,062 of all have 20 calls or more a working day) | 611 km of track outside tunnels, 362 km of it main track; 418 km under a contact line; 183 platforms at 81 stations |
| pictures | 3,331 | 5,231 of 54 x 44 m, 3,790 on main tracks alone; about 200 for the platforms |
| tokens | **about 26 million** (6,800 a stop) | **about 75 million**, or 54 million on main tracks alone (13,000 a picture) |
| tiles to fetch | about 8,000 of both flights, 6 GB | up to 6,500 of both flights, 5 GB |
| drawing, one process | about 3 hours | about 5 hours |
| what to hold it to | OSM's few shelters, the stop's own paint | Správa železnic's supports in the map service (942 known, scanned near trams and yards only) |

**Recommended**: the bus stops, as their calibration is the best of all sets here. For the railways not this way first: ask the map service for Správa železnic's supports along the tracks (`tools/ti_scan.py`, phase `rail`), then read only a sample of them, and the platforms.
