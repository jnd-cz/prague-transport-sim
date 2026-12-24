# Street lamps near the tram read from the orthophoto: how, and how far it can be trusted (#1542)

The lamps of the city's archive within 150 m of a tram track, read place by place from IPR Praha's orthophotos of 7 and 8 April and 12 and 13
August 2026. Tool: `tools/lamp_reading.py`. What each reader is told: [lamp-reading.md](lamp-reading.md). The method, the sun and the words are
those of [support-reading-2026-12.md](support-reading-2026-12.md) (#1511). **State on 24 December 2026: the calibration is done, the set is not read.**

## The set

222,878 lamp points in the archive, 46,937 within 150 m of a track above the ground, 32,783 lamps once doubles are taken together. Some lamps
stay twice under two points 2 to 5 m apart: see "Moved lamps".

| tier | lamps | what |
|---|---|---|
| 1 | 10,372 | within 20 m of a track: the tram's own streets |
| 2 | 17,157 | farther, and seen from a track past OSM's houses |
| 3 | 5,254 | hidden from every track by houses |

2,045 control places are mixed in: bare places 5 to 9 m from a lamp, one for 16 lamps. The readers are told that some places never had a lamp, not which.

## The pictures

Eight places a sheet, each on both flights where they are held. A panel is turned so that shadows fall straight up it, with the archive's point at [0, 0].
A reader marks the shadow's foot, the place where the arm leaves the column, and each luminaire's shadow; the tool works out height, arm length and the arm's way.

**The sun's height** follows from the date and the way the read shadow itself falls. In April it stands at 43 to 46 degrees, in August at 50 to 54. Two degrees of error
in the direction change a height by 0.3 to 2 %. A shadow read 0.3 m wrong makes 0.3 m of height in April and 0.4 m in August. Ground that rises or falls along the
shadow adds its slope: 5 % of slope is about 5 % of height. Shadows that fall off a bridge or up a house give no height, and the reader leaves it out.

## The calibration

152 lamps and 19 controls, each read by two readers who knew nothing of each other: 52 lamps along the six streets the maintainer photographed and 100 drawn at
random. **The random ones come only from the 974 lamps whose tiles of both flights were already held**, so from a few parts of the city; the photographed streets had
April alone.

| | two readers |
|---|---|
| stands, stands not, cannot be told: the same | 156 of 171 (91 %) |
| form, where both tell it | 67 of 72 (93 %) |
| family, where both tell it | 72 of 74 (97 %) |
| height, median and 90 % | 0.20 and 0.57 m apart (49 lamps) |
| one reader's April height against the same reader's August height | 0.35 and 1.01 m, April 0.23 m higher in the middle (39) |

Both readers are the same model on the same picture: agreement, not proof.

**How much can be told.** Of the 100 random lamps the first reader has 54 there, 6 off, 14 gone and 26 that cannot be told (roofs that lean over the pavement, crowns, deep
shade). A height comes out for 54 of the 101 places where that reader sees a lamp. In narrow streets much less: on Na Poříčí 8 of 12 cannot be told on April's photo.

**The controls.** Of 19, the first reader has 7 bare, 6 not to be told, 5 "off" and 1 lamp; the second 10, 6, 2 and 1. Two of the "off" are the real neighbour,
0.2 m from its point. The one lamp both see, at n 8448, is the neighbour 6.5 m away: both took its shadow, which begins behind a wall, for one that begins at the place. The other three "off" are the first reader's alone and `low`.

**Against the photographed streets.**

- The lamps on Štefánikův most have two luminaires, as the photo says: 4 of 4. On Hlávkův most three have three or more and two show two.
- **PR #1522's rule against them.** Three lamps beside Štefánikův most that stand on no overhead mast (n 6877, 6883, 6884) have one arm, as the rule has it. On Hlávkův
  most n 7466 and 8127 show three or more luminaires and are joined to no mast in the feature layer, so the rule gives them one.
- The lanterns of Vítězná are read as `historic` at 4 of the 7 lamps whose family one reader tells, and at all 5 the other tells. Their form was read as `top` or as a short `arm`; the instructions now describe them.
- Heights: 10.8 m on Štefánikův most and 10.0 to 10.4 m on Hlávkův most, against 10.5 and 11.1 m of the models.

**Dropped: whether a lamp holds the tram's wire.** One of the 101 records within 25 m of a track said yes. The panel is 11 m wide and the wire is not on it. #1511's pictures show it, and its reading has it.

**Changed after it:** the lantern's signature, signals on a lamp's column, and `top` for a lantern hung close under the column's tip.

## Moved lamps

Where a reader finds the lamp more than 1 m off, it mostly stands on another point of the archive: 7 of the 11 `off` lamps, within 0.7 m of that point. The archive then has one lamp at its old and at its new
place. The hand-over names the other point (`is`), and only one of the two should be drawn.

## The hand-over

`raw/lamp-reading/lamps.json.gz`, by lamp: `id` (the archive's, as `data/city.features.json` has it), `at`, `tier`, `track`; `stands`; `readers` each reader's word; `form`, `family`, `sure`, `by`; `high` m and `from` which flight;
`arms` [[length m, compass way], ...]; `foot` of a lamp that stands elsewhere, and `is`, the archive's point it stands on; `second`, the second reader's words. `extra`: lamps seen that the archive has not.
`readers.json.gz` beside it holds every reader's file and the plan, from which `--unpack` and `--gather` make it again.

**No build should take it before an independent blind re-read of a sample.** To draw one: `random.Random(SEED).sample` over the read lamps of each tier in `lamps.json.gz`, a seed of the checker's own, 40 of tier 1 and 30 of each other, with
the second reader's lamps left out; draw their panels with `--sheets` and read them before opening `lamps.json.gz`.
