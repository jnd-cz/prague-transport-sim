# Street lamps near the tram read from the orthophoto: how, and how far they can be trusted (#1542)

The lamps of the city's archive within 150 m of a tram track, read place by place from IPR Praha's orthophotos. Tool: `tools/lamp_reading.py`. What each reader is
told: [lamp-reading.md](lamp-reading.md). The method and the words are those of [support-reading-2026-12.md](support-reading-2026-12.md) (#1511).
**State on 25 December 2026: tier 1, the 10,372 lamps within 20 m of a track, is read and checked: fit for a build under the rules below. Of tier 2 the first quarter is read, tier 3 is not.**
**31 December: tier 2 is read whole, 17,157 lamps from 20 to 150 m from the track, and a sample of it checked blind (below). Tier 1's 261 lamps called gone in deep shade are read again: 39 stay gone (below).**

**The final state, 31 December, with a third blind reader on every doubtful record: 2,079 lamps gone, 3,033 lamps the archive has not (below, "The third reader").**

**30 December: 282 lamps read as gone stand where another level lies over or under the street, which the photo cannot show. They count as `?` now (below, "Another level"). Gone are 1,850, and 383 more stand on another point.**

## The set

222,878 lamp points in the archive, 46,937 within 150 m of a track above the ground, 32,783 lamps once doubles are taken together.

| tier | lamps | what |
|---|---|---|
| 1 | 10,372 | within 20 m of a track: the tram's own streets |
| 2 | 17,157 | farther, and seen from a track past OSM's houses |
| 3 | 5,254 | hidden from every track by houses |

2,045 control places are mixed in, one for 16 lamps: bare places 5 to 9 m from a lamp. The readers are told that some places never had a lamp, not which.

## The pictures

| flight | pixel | used for |
|---|---|---|
| 7 and 8 April 2026 | 7 cm | what stands today |
| 12 and 13 August 2026 | 10 cm | what stands today; other shadows |
| 7 and 8 April 2024 | 5 cm | form and height where 2026 is dark (the maintainer's advice, 2026-12-24) |
| 30 June 2025, true orthophoto | 10 cm | 278 places under roofs or in shade: houses do not lean there, and the morning lights other streets |

Eight places a sheet. A panel is turned so that shadows fall straight up it, with the archive's point at [0, 0]. A reader marks the shadow's foot, the place where the arm leaves the column, and
each luminaire's shadow; the tool works out height, arm length and the arm's way.

**Height** = the shadow's length x the tangent of the sun's height + the ground's rise under the shadow (IPR's 1 m terrain).

- The sun's height comes from the date and the way the shadows of DPP's poles fall round the place. **The way must be a true bearing:** the city frame's north lies 7.8 degrees west of true north. Without that August's
  heights came out 7 to 16 % under April's.
- One reader's April and August heights lie 0.31 m apart in the middle, 0.84 m at 90 % (1,813 lamps). Two degrees of error in the way are 0.3 to 2 % of the height; 0.3 m of shadow read wrong are 0.3 to 0.4 m.
- Where the foot lay in shade the archive's point was taken for it. Such a height, and one whose note calls a point a guess, is marked `rough`.

## Tier 1

| | lamps |
|---|---|
| stand at the archive's point | 7,884 |
| stand 1 to 6 m off | 310 |
| gone, the lamp stands on another point of the archive | 266 |
| **gone** | **1,385 (13 %)** |
| cannot be told | 527 (5 %) |

Of the 8,194 that stand:

| form | lamps | | family | lamps |
|---|---|---|---|---|
| one luminaire on an arm | 4,050 | | street | 7,042 |
| luminaire on the top, no arm | 2,437 | | park | 620 |
| two luminaires | 629 | | historic | 227 |
| hung on a wire | 121 | | stop | 18 |
| three or more | 62 | | cannot be told | 287 |
| on a wall | 20 | | | |
| cannot be told | 875 | | | |

| height, m (rough ones left out) | lamps | 10 % | middle | 90 % |
|---|---|---|---|---|
| street, one arm | 2,491 | 8.2 | 10.0 | 11.8 |
| street, no arm | 1,232 | 9.0 | 10.2 | 12.1 |
| street, two luminaires | 495 | 8.8 | 10.9 | 12.3 |
| park | 357 | 3.8 | 4.8 | 5.9 |
| historic | 70 | 8.2 | 10.4 | 12.0 |

An arm is 2.1 m long in the middle (1.1 to 2.9 m).

## How far it can be trusted

These figures are of the readers' own words, before the blind check's corrections. A second reader, who knew nothing of the first, had a random tenth: 1,053 places. Both are the same model on the same picture: agreement, not proof.

| | the same |
|---|---|
| stands, gone, cannot be told | 978 of 1,053 (93 %) |
| ... where the record is `high` / `medium` / `low` | 486 of 487 / 285 of 303 / 31 of 44 |
| form, where both tell it | 586 of 626 (94 %) |
| ... where the record is `high` / `medium` | 452 of 471 / 126 of 145 |
| family, where both tell it | 710 of 727 (98 %) |
| height | 0.27 m apart in the middle, 0.91 at 90 % (512) |

- **`gone` is rarely contradicted:** of 149 such lamps the second reader sees one there at 6, nearly all in deep shade, and cannot tell at 16.
- **Controls:** of 636 bare places 2 were called a lamp there. Where a reader gave a lamp aside of one instead, its foot lay within 1 m of a real lamp of the archive at 30 of the first 35: a check of the places, since readers do not see the
  archive's points.
- **What cannot be told** lies under crowns, under one long roof, and in deep shade.

**Not told: whether a lamp holds the tram's wire.** The panel is 11 m wide and the wire mostly not on it. #1511's pictures show it, and its reading has it. `wired` marks 124 lamps whose reader noted it in passing.

## Tier 2, its first quarter

Batches 119 to 168, 4,519 lamps, read on 25 December under the rules below; not yet checked blind (`unchecked`). Of all 4,575 lamps of tier 2 read so far, with the calibration's: 3,657 stand, 408 are gone, 50 stand on another point, 460 cannot be told. Of
those standing 1,920 have the luminaire on the top, 1,222 one arm, 342 two luminaires; 2,151 are street lamps and **1,433 park lamps**. Two readers say the same of 441 of 480 places (92 %), of the form at 302 of 319 (95 %), of the family at 309 of 328 (94 %);
heights lie 0.21 m apart in the middle, 0.74 at 90 %. Of 281 controls one was called a lamp.

- By paths in parks stand posts of 1.0 to 1.5 m, probably bollard lights. They are recorded as `park` lamps with that height.
- At a few places by the city's edge April 2024 was flown at another hour: its panel is turned wrongly there. Readers left its shadows out, and the check refuses a shadow over 15 degrees off.

## Tier 2 up to 40 m, and "gone" in deep shade

What tier 2 still lacked was put into new batches by distance from the track (`--bands`: 20 to 40, 40 to 80, 80 to 150 m), so that wherever the reading stops the most visible lamps are done. Batches 367 to 394 were read on 29 December
by Opus 5.6 at medium effort. With the first quarter's 932 the 3,368 lamps up to 40 m are complete:

| | lamps | | form of the 2,498 that stand | lamps |
|---|---|---|---|---|
| stand at the archive's point | 2,401 | | luminaire on the top, no arm | 1,257 |
| stand 1 to 6 m off | 97 | | one luminaire on an arm | 838 |
| gone, the lamp stands on another point | 37 | | two luminaires | 190 |
| **gone** | **324 (10 %)** | | hung on a wire / three or more / wall | 31 / 21 / 7 |
| cannot be told | 509 (15 %) | | cannot be told | 154 |

1,410 are street lamps, 943 park lamps, 58 historic. 1,623 have a height, 218 of them rough. Two hold a tram's wire by a note: past 20 m from the track there is next to none for #1511.

| two readers, batches 368 to 394 | the same |
|---|---|
| stands, gone, cannot be told | 228 of 254 (90 %); 155 of 168 (92 %) under the mended instructions |
| form / family, where both tell it | 134 of 146 (92 %) / 147 of 154 (95 %) |
| height | 0.21 m apart in the middle, 0.77 at 90 % |
| bare control places called a lamp | 1 of 163 |

**Readers called lamps gone too readily in deep shade**, where a dark column on dark ground does not show. After batch 374 the instructions ask for a sign that a lamp would show there (another lamp's streak in the same shade), and the check for it in
the note. The 69 `none` of the batches before (119 to 168, 367 to 374) that rested on shade or stood by a low post were read once more: **44 cannot be told, in 9 a lamp stands, 16 stay gone.**

**Tier 1 was read under the old instructions,** and 261 of its 1,385 gone lamps lay in deep shade or said so in the note. They were read once more on 29 December under the mended ones, with June 2025 as a fourth panel: **39 stay gone, 187 cannot be told
(20 of them seen only on an older flight, `low`), in 35 a lamp stands, 4 of these on another point of the archive.** June 2025, whose shadows fall another way, is named for 26 of the 35 that stand and 29 of the 39 gone: streets dark on the other flights lie in light there. Tier 1 has 1,163 gone lamps now
and 270 whose lamp stands on another point. The word before is kept as `was`.

### 40 to 80 m

Batches 395 to 445, read on 29 December under the mended instructions. With the first quarter's 1,289 the band's 6,184 lamps are complete:

| | lamps | | form of the 4,652 that stand | lamps |
|---|---|---|---|---|
| stand at the archive's point | 4,481 | | luminaire on the top, no arm | 2,440 |
| stand 1 to 6 m off | 171 | | one luminaire on an arm | 1,526 |
| gone, the lamp stands on another point | 73 | | two luminaires | 308 |
| **gone** | **464 (8 %)** | | hung on a wire / three or more / wall | 82 / 36 / 22 |
| cannot be told | 995 (16 %) | | cannot be told | 238 |

2,544 are street lamps, 1,911 park lamps, 39 historic. 2,917 have a height, 481 of them rough. Five hold a tram's wire by a note.

| two readers, batches 395 to 445 | the same |
|---|---|
| stands, gone, cannot be told | 408 of 453 (90 %) |
| form / family, where both tell it | 291 of 307 (95 %) / 297 of 311 (95 %) |
| height | 0.21 m apart in the middle, 0.70 at 90 % |
| bare control places called a lamp there | 1 of 272 |

**`gone` is less sure here than nearer the track:** of the first reader's 38 gone lamps the second says gone of 27, cannot tell at 3 and sees a lamp at 8 (up to 40 m: 26, 6 and 1 of 33); the other way round it is 8 again. Nobody has settled these 16. They are
small globes without a shadow, thin posts taken for signs, and feet under a crown or in shade. Of 20 readings of a control place that gave a lamp aside of it instead, 13 lie within 1 m of a real lamp of the archive (30 of 35 on tier 1).

Also learnt: posts of about 1 m by a path are bollard lamps, which the check had refused; globes side by side at the top throw one shadow, so `two` is again rather too few.

### 80 to 150 m

Read whole on 31 December, records only. The band's order was made anew first: the places all three pictures of which lay here whole came into batches 446 to 481 (3,239 lamps and 217 controls), the others, which lacked 1,787 tiles, into 482 to 506. The maintainer
then had those tiles fetched, one request at a time and none refused, and the readers went on. With the first quarter's 2,110 that is all 7,605 lamps of the band.

| | lamps | | form of the 5,690 that stand | lamps |
|---|---|---|---|---|
| stand at the archive's point | 5,521 | | luminaire on the top, no arm | 3,025 |
| stand 1 to 6 m off | 169 | | one luminaire on an arm | 1,853 |
| gone, the lamp stands on another point | 62 | | two luminaires | 339 |
| **gone** | **553 (7 %)** | | hung on a wire / three or more / wall | 77 / 66 / 34 |
| cannot be told | 1,300 (17 %) | | cannot be told | 296 |

3,131 are street lamps, 2,326 park lamps, 77 historic. 3,507 have a height, 555 of them rough. 62 more were read as gone and are off the list, because another level lies there (next section); they are among those that cannot be told.

| two readers, batches 446 to 506 | the same |
|---|---|
| stands, gone, cannot be told | 512 of 570 (90 %) |
| form / family, where both tell it | 345 of 369 (93 %) / 360 of 374 (96 %) |
| height | 0.21 m apart in the middle, 0.70 at 90 % |
| bare control places called a lamp there | 2 of 353 |

Two records (24014, 19307) keep the check's flag: columns of 18 and 16 m by their shadows, looked at twice.

### Gone lamps have a second, blind reading

A second reader had the gone lamps again (batches 5047 to 5049 and 5054 to 5079), with places that stand or cannot be told mixed among them, and did not know which was which.

| gone for the first reader | lamps | gone for both | the other cannot tell | the other sees a lamp |
|---|---:|---:|---:|---:|
| tier 1, up to 20 m | 995 | 825 | 67 | 103 |
| 20 to 40 m | 283 | 239 | 22 | 22 |
| 40 to 80 m | 427 | 356 | 36 | 35 |
| 80 to 150 m | 553 | 432 | 65 | 56 |
| **all** | **2,258** | **1,852** | 190 | 216 |

**A removal list should take the 1,852 gone for both, less four the blind check found doubtful (below).** The row's `readers` has both words; `stands` keeps the first's. Where the second sees a lamp it is often a mast near the track with its tip lost in a tree, a lamp seen in April and not in August, a garden light under 1 m, a sign post or a lamp hung on a wire;
who is right is not settled. The last 146 of tier 1 lacked 148 tiles of the closer sheets, fetched on the maintainer's word of 31 December. Both readers are one model on one picture: agreement, not proof.

## Another level: not readable from above

The photo shows the top level. The archive has a lamp's place without its height, so a lamp under a bridge is read as gone: bare carriageway, in truth the deck over it. The maintainer (30 December): such lamps come off the removal
list if there is something beneath. `tools/lamp_levels.py` finds them from the survey's areas of another level (`data/city.dtm.json`) and OSM's bridges, roofs, passages and underpasses within 2 m; its text has the rule. `data/city.decks.json` and
`city.structures.json` hold only the tram's own bridges and tunnels, which come from the same OSM ways.

| off the removal list | tier 1 | 20 to 40 m | 40 to 80 m | 80 to 150 m, read by 30 December | all |
|---|---:|---:|---:|---:|---:|
| under a bridge or a street above | 115 | 30 | 30 | 16 | 191 |
| in an underpass or a tunnel below | 53 | 10 | 7 | 1 | 71 |
| under a roof | 8 | 3 | 1 | 1 | 13 |
| in a passage through a house | 5 | 0 | 2 | 0 | 7 |
| **all** | **181** | **43** | **40** | **18** | **282** |
| gone, before and after | 1,163 / 995 | 324 / 283 | 464 / 427 | 159 / 141 | 2,114 / 1,850 |
| on another point, before and after | 270 / 257 | 37 / 35 | 73 / 70 | 20 / 20 | 401 / 383 |
| could not be told before, and have another level | 59 | 30 | 23 | 21 | 133 |

(Tier 3's 5 are in the last two "before and after" sums.)

- **The rule against the readings:** where no level is near 10 % of the lamps told are gone, at a deck 34 %, over an underpass 38 %; from 2 m past the edge on, and over the metro's tubes, it is the ordinary share again. IPR's surface model, which the
  rule does not read, stands 2.5 m or more over the terrain at 68 % of the gone lamps at a deck and at 3 % of those left.
- **About 60 of the 282 are probably gone all the same** (the ordinary share, for lamps on the deck itself). Nobody can say which.
- Over water nothing stands beneath, so a deck there takes no lamp off. Two lamps (5679, 5680) lie under the leaning roof of a house, which is no level: they stay on the list.

## Lamps the archive has not

Readers were asked for the foot of any other lamp on a panel (`others`). **By 30 December 308 were not in the archive within 2.5 m, 259 not within 4 m; with the last band it is 400 within 2.5 m** (`extra`): 144 at places of tier 1, 164 of tier 2, by one reader each. A panel is 11 x 18 m round a known
lamp, so this says nothing of streets without a record.

What other sources say, by distance from the track (OSM's 21,424 mapped lamps, the archive's nearest over 10 m away):

| | to 20 m | 20 to 80 | 80 to 150 | 150 to 300 | 300 to 500 | 500 m to 1 km | farther |
|---|---:|---:|---:|---:|---:|---:|---:|
| OSM's lamps | 1,819 | 1,365 | 1,292 | 2,303 | 2,127 | 3,304 | 9,214 |
| not in the archive | 154 (8 %) | 103 (8 %) | 127 (10 %) | 270 (12 %) | 280 (13 %) | 625 (19 %) | 2,895 (31 %) |

So the archive lacks more the farther from the track, as the maintainer expected, and still one in twelve on the tram's own streets. Of 15 such OSM lamps within 150 m, drawn at random, 11 plainly stand on April's photo, one does not, three cannot be told. Streets and lit
paths with no lamp of the archive within 30 m for 60 m and more: 36 km within 150 m of a track, 31 km from 150 to 300, 52 km from 300 to 600; a lamp shows in about 8 of 15 windows drawn from them (one quick look, not a reading).

**No shortcut:** the city's supports in the TI map service that the archive lacks are nearly all hooks on houses for hung lamps, not posts. The city's list of lamp posts by street (THMP, each quarter, `prague-geodata-2026-12.md`) is not downloaded; it has no
coordinates by its schema, but could name the streets where the archive falls short. The proposal to read for them is on PR #1624.

## Read more than once

The first batches showed three gaps in the instructions, and the places they touched were read again by one more reader (`V`), whose word goes before the first's: 286 for tram stops' lamps of flat panels and overhead masts without a
luminaire, 163 for **a second luminaire lower on the same column**, over a crossing or a platform. One sentence of the mended instructions had ruled those out; it was wrong and was in force from batch 65 to the end. **Two luminaires at different heights are therefore
rather too few than too many.** 278 undecided places were read again with the true orthophoto, which settled 137.

## Against PR #1522's rule

The rule draws 10,164 of these lamps.

- 1,330 of them are gone, and 265 more stand on another point, which the layer has too: **1,595 lamps too many (16 %)**.
- 1,612 street lamps drawn as swan-necks (`crook`, grey or green) have no arm. The rule has no type for them: a column of 9 to 12 m with the luminaire on its top.
- 474 more swan-necks have two luminaires, 93 in the centre hang on a wire, 206 are low park lamps.
- Of its 1,167 park lamps 191 are street lamps with an arm.
- The bridges are right: three or more luminaires at 14 of 14 `quad`, two or more at 8 of 8 `twin`.
- Of its 82 lanterns 14 are read as historic, and 42 as plain lamps with an arm. In all 227 lamps are read as historic.
- Of the 94 records it leaves out as doubles, 81 have a lamp standing at or beside them: the lamp is the kept record's.

## The hand-over

`raw/lamp-reading/lamps.json.gz`, by lamp (`lamps`):

| field | |
|---|---|
| `id`, `at`, `tier`, `track` | the archive's point as `data/city.features.json` names it, its place, m to the nearest track |
| `stands` | `there`, `["off", x, y]` (in the April panel's m), `none`, `?` |
| `foot`, `is` | where a lamp `off` its point stands; the archive's point it stands on, if any: then this lamp is gone |
| `form` | `arm`, `top` (within about 0.5 m of the column), `two`, `more`, `span`, `wall`, `?` |
| `family` | `street`, `park`, `historic`, `stop`, `?` |
| `sure`, `by` | how sure the reader is of the whole; what was seen (`2024`, `2025`: only there) |
| `high`, `rise`, `from`, `rough` | m to where the arm leaves the column, or the luminaire without an arm; the ground's rise in it; the flight; resting on a point nobody saw |
| `arms` | [m, compass way in the city's frame] of each luminaire from the column's top; one much lower on the column comes out too long |
| `readers`, `second` | each reader's word; the second one's form and family |
| `third`, `beside` | the third reader's word on a lamp gone for one of two: `gone`, `stands`, `?`, `no tiles`; the lamp seen 2 to 6 m from a gone one that no list has, and how many readers saw it there |
| `was` | the word before, of a lamp called gone in deep shade and read again (V-9011 on) under the stricter rule |
| `level` | [kind, source] of another level at the place, of a lamp not seen: `deck`, `low`, `roof`, `passage` (tools/lamp_levels.py). `readers` keeps what was read |
| `pair`, `unchecked` | the lamp within 2 m that may be the same one; a tier without a blind check |
| `wired`, `note` | a tram's wire noted in passing; the reader's words |

`extra`: [x, y, reader, place] of lamps seen that the archive has not within 2.5 m; one reader each, not checked. `readers.json.gz` beside it holds the same, every reader's file and the plan; `--unpack` and `--gather` make it all again, byte for byte.

## Lamps the archive lacks: the search (30 December 2026)

The maintainer approved it on 30 December. `tools/lamp_search.py`, instructions in [lamp-search.md](lamp-search.md). A window is 36 x 36 m, April and August 2026 side by side, the archive's lamps ringed; two readers mark the foot of every other lamp.
**A find counts** when both have it within 1.5 m and one is surer than `low`. What one alone has, or both doubt, gets a third reading on `tools/lamp_reading.py`'s closer sheets with 2024 beside. A find within 4 m of a lamp of the archive is that lamp.

The plan has 5,058 windows in 106 batches: 96 of the pilot, 1,330 of streets OSM tags as lit, 1,506 of other streets, 715 of lit paths, 503 of rebuilt streets, 596 of OSM's own lamps, 312 hidden ones that measure the readers in every batch.

**The pilot**, 96 windows round lamps known to stand, the rings left out:

| known lamps found | in light, of 120 | in shade, of 40 |
|---|---:|---:|
| both readers, any `sure` | 98 (82 %) | 29 |
| one or both | 111 (93 %) | 31 |
| counted, with the third reading | 107 (89 %) | 29 (73 %) |
| **counted, with the check for masts made since** | **104 (87 %)** | **28 (70 %)** |

The bar was 85 % in light. Two readers alone missed it, so the third reading was added; the pilot is measured on the windows that led to it. About 6 of 155 counted finds were false (my own look), nearly all a tram's mast without a lamp; the instructions were made stricter on masts afterwards. That went too far (readers left out masts that carry a lamp) and was taken back after batch 32.

**The waves.** Hidden windows in every batch say how many known lamps the readers find again; the bar is 85 % in light, and a wave below it stops the next.

| batches | windows | count | open | known lamps in light | in shade | on a sample of finds, my own look |
|---|---:|---:|---:|---:|---:|---|
| 1, 2: the pilot | 96 | | | 104 of 120 (87 %) | 28 of 40 | about 5 of 150 false |
| 3 to 17: lit streets | 675 | 554 | 125 | **33 of 42 (79 %)** | 20 of 25 | 36 of 40 plain |
| 18 to 32: lit streets | 675 | 550 | 76 | 30 of 35 (86 %) | 16 of 22 | 37 of 40 plain |
| 82 to 92: rebuilt streets | 495 | 136 | 58 | **21 of 32 (66 %)** | 10 of 15 | about 30 of 40 plain |
| 33 to 49: streets without a "lit" tag | 765 | 513 | 130 | 40 of 46 (87 %) | 21 of 28 | about 37 of 40 plain |
| 50 to 65: the same | 720 | 480 | 90 | **33 of 41 (80 %)** | 23 of 33 | about 18 of 20 plain |
| 66 to 81: lit paths | 720 | 562 | 157 | **27 of 35 (77 %)** | 27 of 34 | about 24 of 30 plain |
| 93 to 106: OSM's lamps the archive lacks | 600 | 698 | 126 | **18 of 25 (72 %)** | 23 of 34 | about 28 of 30 plain |
| **all, each lamp once** | 4,746 | **3,226** | 665 | 306 of 376 (81 %) | 168 of 231 (73 %) | |

**The maintainer had it go on although the third wave was under the bar** (31 December), and it was read to its end that morning. The rows count each wave by itself; 268 finds of two waves are one lamp, seen from windows of two sets. Three of the last four waves are under the 85 % too: **the search finds about four of
five lamps in light and three of four in shade, so the 3,226 are not all that is missing.**

**What was missed in light**, 70 lamps: 40 nobody marked, most of them under a crown or among a junction's signals; 15 were marked and the third reader could not tell; 10 he denied; 4 have their foot read 2.5 to 4 m off; 1 other. At the overhead line's poles 39 of 57 are found, elsewhere 267 of 319 (84 %).
In the rebuilt streets 5 of the 11 were marked and left open. "In light" is said of the whole window, so a lamp under a tree in the sun is among them. What is missed leaves a gap; it makes no wrong lamp.

**A second look at the open places (31 December) settles little.** A fourth reader at high effort had 258 of the 259 on the closer sheets, with 36 unsettled marks of the hidden windows and 42 settled places mixed in: a lamp at 27, nothing at 53, 178 stay open. With it 194 of the first three waves' 229 known lamps in light
would be found (85 %), but 8 of the 27 are doubtful to my eye (bare masts, a round sign, a bin). None is counted. More effort on the same three pictures is no way over the bar.

**The overhead line's poles.** False finds were mostly a tram's mast without a lamp. A find within 2 m of one of the 9,666 poles in the built features, or one a reader calls a mast without telling its form, counts only where the third reader makes out the luminaire.
Paths and rebuilt streets are the weakest sets: along paths about 6 of 30 finds may be a bare mast, a bin or a post; new masts at the building sites are on no list, and about 10 of 40 finds there I could not confirm.

**By kind**, of the 3,225 before the last one: 2,761 on columns, 244 on wires, 44 on masts, 17 on walls, 159 not told; height known for 1,987. 305 stand within 20 m of a track, 366 to 80 m, 541 to 150 m, 2,013 farther out.

**The archive has no class for a lamp on a wire.** None of its point codes lies at the first 90 found: the old streets' hanging lamps are missing as a kind, not one by one. Their place is the blob's on the photo, so it leans: 1 to 3 m off is likely.

## The blind check of tier 2 and of the search (31 December 2026)

A session that did none of the reading drew 254 places of its own on 31 December and had them read blind on new pictures ([#1656](https://github.com/jnd-cz/prague-transport-sim/pull/1656)):

| class | lamps | right, of those told | its verdict |
|---|---:|---:|---|
| gone for both readers | 1,852 | 71 of 76 (93 %) | fit with a caveat: some 50 to 120 probably still have a lamp |
| gone for one reader only | 406 | 15 of 19 stand or are in doubt | not fit to remove; settled since, below |
| standing | 21,489 | 40 of 41 | fit with a caveat: a small sample |
| finds, `high` or `medium` | 2,662 | 58 of 59 (98 %) | fit |
| finds, `low` | 563 | 4 of 7 | not fit; settled since, below |

Five of its places are corrected in `checked.json`, which goes before every reader: 3204, 17278, 18378 and 23370 are undecided now (a lamp stands there or within 2.2 m, or nobody can tell), 28041 is a sign. **So 1,848 lamps are left for a removal list.**

It also found a gap: a find within 4 m of a lamp of the archive counted as that lamp even where the lamp is gone, so a new one beside it was on neither list. Now the lamps gone for every reader are left out of that comparison (`lamp_reading.left()`). It gives one lamp more, beside 24099, and 14 open places without a third reading.
**1,458 of the 1,852 lie in no window of the search**, so nobody looked for a new lamp beside them but the readers of their own panels.

## The third reader (31 December 2026): the final state

The same session had a third blind reader settle the 969 records nobody could build from ([#1656](https://github.com/jnd-cz/prague-transport-sim/pull/1656)); `--final FILE` of both tools takes its words in (`final.json`), and they go before the readers':

| | lamps gone for one reader | finds marked `low` |
|---|---:|---:|
| asked | 406 | 563 |
| gone / a lamp | **228** | **373** |
| stand / refused | 34 | 76 |
| cannot be told | 125 | 111 |
| no tiles here | 19 | 3 |

- **Gone are 2,079:** 1,851 for every reader and these 228. 125 and 19 count as `?`, so the archive keeps them; the 34 have the record of the reader who saw them. 33564 and 28041 were not asked and stay with the archive.
- **Finds are 3,033:** 2,663 `high` or `medium`, 357 of the 373 at the third reader's foot, and 13 beside gone lamps. Of the 373, 13 are low posts in rows with no light seen and three are lamps found twice.
- **A lamp beside a gone one:** 88 of the 228 have another 2 to 6 m off, 62 of these the archive's own. Of the 26 on no list, 15 have a second reader's foot within 1.5 m. 13 of these are finds now (`set: beside`), two lie within 4 m of a lamp the archive has. The other
  11 rest on one reader's word: a build should keep the old lamp there. I looked at all 26 on both flights: a mast or a hung light shows at nearly every one.
- **A gone lamp hides no find any more, but its own place is none:** at Počernická two readers of the search saw the two lamps that stood in April and are gone in August.

## The blind check, and the rules it gave

An independent session read 162 places of tier 1 again, blind (25 December, [on PR #1546](https://github.com/jnd-cz/prague-transport-sim/pull/1546#issuecomment-8055424150)): fit for a build. Lamp by lamp the records held;
`none` was wrong in three clusters. The rules, applied by `--gather` to every tier:

1. **What lies over the street hides it.** 63 lamps called gone count as `?`: 49 under the white arch of a tram bridge, 8 under a leaning shop front, 6 masts on a viaduct that probably carry a small lamp (`checked.json` in the pack; no
   reader's file is changed). 30 more whose note names a roof were read again with the true orthophoto: 17 `?`, 5 gone, 8 standing. The readers' instructions say it since tier 2.
2. **`is` drops that lamp and moves nothing:** the other point has it (15 of 15 right).
3. **A lamp `off` without `is` may move to `foot`** (13 of 13 within 0.8 m). Where two standing lamps would then be within 2 m of each other, both carry `pair`, the other's id: 15 pairs. Draw one of the two.
4. **A lamp only 2024 or 2025 shows, read `low`, counts as `?`.**
5. **Form and family where `sure` is `high` or `medium`; height without `rough`** (0.33 m apart in the middle, 1.27 m at 90 %).
6. **Gone is the lamp, not the pole:** at about 120 a mast or a signal's post stands there. And it is the state of 2026: 37 notes name works, where new lamps may follow.

Lamps of a tier no blind check has passed carry `unchecked`; no build should take them. To draw a sample of a tier: a seed of the checker's own, `random.Random(SEED).sample` over the tier's lamps in `lamps.json.gz` that have one word in `readers` (the second reader's and the ones read again are left out), 40 or more,
with a dozen of the plan's controls. Cut their panels from the sheets with `again()`, read them before opening `lamps.json.gz`, and hold the two with `--agree`.
