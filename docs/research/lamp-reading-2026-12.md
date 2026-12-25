# Street lamps near the tram read from the orthophoto: how, and how far they can be trusted (#1542)

The lamps of the city's archive within 150 m of a tram track, read place by place from IPR Praha's orthophotos. Tool: `tools/lamp_reading.py`. What each reader is
told: [lamp-reading.md](lamp-reading.md). The method and the words are those of [support-reading-2026-12.md](support-reading-2026-12.md) (#1511).
**State on 25 December 2026: tier 1, the 10,372 lamps within 20 m of a track, is read. Tiers 2 and 3 are not.**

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
| stand at the archive's point | 7,971 |
| stand 1 to 6 m off | 312 |
| gone, the lamp stands on another point of the archive | 266 |
| **gone** | **1,473 (14 %)** |
| cannot be told | 350 (3 %) |

Of the 8,283 that stand:

| form | lamps | | family | lamps |
|---|---|---|---|---|
| one luminaire on an arm | 4,070 | | street | 7,076 |
| luminaire on the top, no arm | 2,459 | | park | 636 |
| two luminaires | 629 | | historic | 231 |
| hung on a wire | 123 | | stop | 18 |
| three or more | 62 | | cannot be told | 322 |
| on a wall | 22 | | | |
| cannot be told | 918 | | | |

| height, m (rough ones left out) | lamps | 10 % | middle | 90 % |
|---|---|---|---|---|
| street, one arm | 2,490 | 8.2 | 10.0 | 11.8 |
| street, no arm | 1,232 | 9.0 | 10.2 | 12.1 |
| street, two luminaires | 495 | 8.8 | 10.9 | 12.3 |
| park | 357 | 3.8 | 4.8 | 5.9 |
| historic | 70 | 8.2 | 10.4 | 12.0 |

An arm is 2.1 m long in the middle (1.1 to 2.9 m).

## How far it can be trusted

A second reader, who knew nothing of the first, had a random tenth: 1,053 places. Both are the same model on the same picture: agreement, not proof.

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

## Read more than once

The first batches showed three gaps in the instructions, and the places they touched were read again by one more reader (`V`), whose word goes before the first's: 286 for tram stops' lamps of flat panels and overhead masts without a
luminaire, 163 for **a second luminaire lower on the same column**, over a crossing or a platform. One sentence of the mended instructions had ruled those out; it was wrong and was in force from batch 65 to the end. **Two luminaires at different heights are therefore
rather too few than too many.** 278 undecided places were read again with the true orthophoto, which settled 137.

## Against PR #1522's rule

The rule draws 10,164 of these lamps.

- 1,408 of them are gone, and 265 more stand on another point, which the layer has too: **1,673 lamps too many (16 %)**.
- 1,616 street lamps drawn as swan-necks (`crook`, grey or green) have no arm. The rule has no type for them: a column of 9 to 12 m with the luminaire on its top.
- 474 more swan-necks have two luminaires, 95 in the centre hang on a wire, 206 are low park lamps.
- Of its 1,167 park lamps 191 are street lamps with an arm.
- The bridges are right: three or more luminaires at 14 of 14 `quad`, two or more at 8 of 8 `twin`.
- Of its 82 lanterns 14 are read as historic, and 42 as plain lamps with an arm. In all 231 lamps are read as historic.
- Of the 94 records it leaves out as doubles, 82 have a lamp standing at or beside them: the lamp is the kept record's.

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
| `wired`, `note` | a tram's wire noted in passing; the reader's words |

`extra`: [x, y, reader, place] of lamps seen that the archive has not within 2.5 m; one reader each, not checked. `readers.json.gz` beside it holds the same, every reader's file and the plan; `--unpack` and `--gather` make it all again, byte for byte.

**No build should take it before an independent blind re-read of a sample.** To draw one: a seed of the checker's own, `random.Random(SEED).sample` over the tier's lamps in `lamps.json.gz` that have one word in `readers` (the second reader's and the ones read again are left out), 40 or more,
with a dozen of the plan's controls. Cut their panels from the sheets with `again()`, read them before opening `lamps.json.gz`, and hold the two with `--agree`.
