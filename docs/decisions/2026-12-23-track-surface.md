# The track in the road: the bed's surface and the rails (#1407)

Status:
- **Decided by the maintainer (PR #1409, 2026-12):** the bed of a track embedded in asphalt keeps the road's own colour
  (`#55565a`): it is the road's surface. The groove and the rail's darker sides stay.
- **Proposed here (Claude Code, 2026-12-23):** the look below, a prototype behind `?line=city&bed=1`
  (`src/trackSurface.js`). Without the switch nothing changes and nothing more is fetched. No data was rebuilt.
- **Asked for by the maintainer (2026-12-23):** textures made from their own photographs where usable, and drawn ones after the
  photographs' look; the setts of more than one kind, those at junctions weathered grey.

## Why

A track in a road reads as missing: the bed is one flat colour, the same as the road's, and the rails are two thin lines
that fade a few tens of metres ahead. Setts, panels and grass differ by colour only. The data are right (#1407's
measurements), so the picture has to say it.

## What a driver sees

Read on IPR's tram standard (its photographs, looked at and not copied), and on the city's orthophoto of April 2026.
Factors are light against the bed beside it.

| | Seen | Drawn |
|---|---|---|
| **The rail's head, by day** | 1.2-1.5 in even light; 2-6 where it mirrors the sky, about 7 against a low sun. Often one rail of the two is bright and the other dark | mirrors the scene's sky, more at a flat look |
| **The groove** | 0.2 of the bed up to 5 m, about 0.8 at 20 m, gone at 26 m | as today: its share of the rail strip's texture (#1409) |
| **By night, under lamps** | the head 2.3, the groove 0.34 | the head keeps its gloss for the lamps; the mirrored sky is dark with the sky |
| **In the wet** | far asphalt 3.5 times as light as near | asphalt darkens as the road beside it (0.8), not as the other beds (0.62): it showed as a dark band. No sheen on either; the rails keep their dry gloss |
| **Asphalt** | no seam between or beside the rails; the bed darker by a tenth close to them | the same |
| **Setts of a street** | rows across at 0.18 m, one course along both sides of each rail, dark open joints; ochre, pink and blue-grey stones side by side | the same |
| **Setts of a junction** | rows at 0.195 m, worn smooth, the joints filled and pale; all grey | the same, where `data/city.styles.json` has the setts for a junction |
| **Panels** | 6.00 m long (± 0.03) and 2.4 m wide (± 0.1) at four places; a thin dark joint | the same |
| **Grass** | darker over the last 10 cm to the rail | the same |
| **Open ballast** | sleepers 0.66 m apart, 0.15 m of each bare | the same |

### The stones, measured

On the maintainer's photographs of October to December 2026, laid flat to scale by the track's gauge (the eye comes out 1.6-2.0 m over the ground on all of them, which is right):

| | Rows | A stone across the track (10 %, middle, 90 %) | Joint's light against a stone's | Spread of light | Spread of ln(red / blue) |
|---|---:|---:|---:|---:|---:|
| Radošovická, street | 0.18 m | 0.16, 0.21, 0.26 m | 0.30 | 0.13 | 0.16 |
| Olšanská, street, relaid | 0.18 m | 0.16, 0.20, 0.29 m | 0.15 | 0.10 | 0.16 |
| Náměstí Míru, junction | 0.195 m | 0.14, 0.19, 0.28 m | 0.44 | 0.10 | 0.06 |

**The city as a whole agrees.** On the orthophoto of April 2026, red against blue at a junction's setts is 0.95 of that of the
asphalt within 200 m (4,690 places), at a street's 1.02 (8,432 places). So the junctions' are greyer than asphalt and the streets' about like it.
It is a rule for most, not for all: some streets' setts are grey too (Vodičkova), which the data do not tell apart.

**Two things said here before were wrong.**

- *The setts keep today's brown.* That compared the brown with the orthophoto as it is, whose light is warm: its asphalt is warm too.
  Against the asphalt beside it, today's brown (`#7a7268`) is redder by 1.59, the city's setts by 1.02. The setts are now near grey
  (`#757371` in streets, `#737373` at junctions), as light as before.
- *Asphalt has seams.* They were measured on one street. Across 3,709 asphalt places on the orthophoto the bed's light has no
  line between the rails, and photographs of eight streets show none. They are gone.

No photograph of rails from a cab at night beyond 20 m, of rain-wet track or of anything beyond 60 m was found: there
the drawing follows from the material, not from a picture.

## How it is drawn

| | Triangles added | First load | A tile | Junctions | |
|---|---:|---:|---:|---|---|
| A strip with its texture over each track | two for each metre or two of track | the sheet | none (from the edges) | strips overlap and flicker | no |
| Detail in the world's frame, by position | none | the sheet | none | clean | no: rows, joints and seams must follow the track |
| **The ground's own bed in the track's frame** | none | the sheet | (d, s) a vertex | clean, each triangle by its nearest track | **chosen** |

**The frame.** Each vertex of the bed gets (d, s): metres across from the nearest track's line and along it. A
triangle takes one track; a vertex between two tracks is there twice.

**The sheet.** One picture of six layers (asphalt, a street's setts, a junction's setts, panels, grass, ballast), each 3.6 m
across and up to 6 m along. A layer is a factor on the bed's colour with a mean of 1, so its mipmaps give the plain colour far
off. It holds the light and, for the setts, the colour from stone to stone. The page makes the slopes for the light from the
same picture. The setts' own colours are in the sheet's description, the others' in `src/groundDraw.js`.

**Drawn, or cut from the photographs?** Both were made and looked at in the game. The photographs' setts are a little richer
near the cab, but the sheet weighs 217 KB for the drawn one's 153, a stain comes back every few metres (on panels every 1.35 m),
and no photograph is close enough for asphalt or grass. Once the drawn stones had the photographs' sizes, joints, grain and colours
the two looked nearly alike from the cab, by day, in rain and under lamps. **Proposed: the drawn sheet.** The other is not in the repository.

| Texels across a layer | The drawn file | On the graphics card | A texel |
|---:|---:|---:|---:|
| 256 | 38 KB | 2.1 MB | 14 mm |
| **512** | **153 KB** | **8.4 MB** | **7 mm** |
| 1024 | 514 KB | 33.6 MB | 3.5 mm |

**The rails.** Their strip and texture stay (`src/railStrip.js`). The material adds the scene's sky colour, mirrored by the
head only: 0.28 of it seen from above, 0.5 at a grazing look. The gloss in the wet that the line game gives its rails
(roughness 0.2 for 0.4) was tried and dropped: it narrows a lamp's glint, and on the wet night's pictures the head at 20 m fell from
4.3 to 2.6 of the asphalt's light.

## Cost

| | Today | With `bed=1` |
|---|---:|---:|
| First load, compressed | | +159 KB: the sheet 153 KB, the code 6 KB. Without the switch +0.3 KB |
| Files of a tile | | none |
| Triangles, draw calls | | none; bed vertices +16 % (one for each of two tracks) |
| Graphics memory | | +8.4 MB for the sheet |
| Page's time a tile | | 18-26 ms on the thread that draws (18 tiles, 279,000 vertices; a fast PC), once |
| A frame's graphics time, 3840 × 2160, Dlabačov | 1.29 ms | 1.39 ms |
| the same, Plzeňská | 1.26 ms | 1.43 ms |
| the same, 1920 × 1080 | 1.19 and 0.73 ms | 1.17 and 0.74 ms |

The graphics and tile times were taken with the first sheet (five layers, grey). The setts' colour adds one multiplication a pixel and no
texture read; it was not timed again. They are an Arc A770's, the materials switched frame by frame in one page. At 1920 × 1080 the difference is
under what the measurement shows; by the pixels of the large picture it would be 0.03-0.04 ms.

**Not measured on an N100.** Its graphics has about 1/60 of this card's arithmetic (24 units against 512, at a third of
the clock), which would make it 2-3 ms of the 33 ms a frame has at 30 a second. That is an estimate. It is to be measured
there before the look becomes the default; fewer samples at a flat look (`anisotropy` 8 to 4) is the first thing to give.

The free ride at Brusnice (`tools/cityframe.py --free --from U46Z2P`; main, branch, branch, main) took 3.9, 3.6, 2.5 and 2.5 ms a
frame: main differs from itself by more than from the branch, so it shows no cost and no gain.

## What the rails gain

The light of a head against the bed inside it, the track's own rails 20 m ahead (left / right), on the cab's pictures:

| | Asphalt, Plzeňská | Setts, Dlabačov | Panels, Radlická |
|---|---:|---:|---:|
| Day, today | 2.7 / 2.5 | 1.9 / 1.7 | 1.0 / 1.0 |
| **Day, `bed=1`** | **5.7 / 5.5** | **3.3 / 3.1** | **1.2 / 1.3** |
| Rain, today | 3.7 / 3.6 | 2.5 / 2.3 | 1.0 / 1.0 |
| **Rain, `bed=1`** | **6.4 / 6.3** | **4.6 / 4.4** | **1.8 / 1.9** |
| Night, today | 2.7 / 2.6 | 1.4 / 1.4 | 1.0 / 1.0 |
| **Night, `bed=1`** | **2.7 / 2.7** | **1.3 / 1.3** | **0.8 / 0.8** |
| Wet night, today | 4.3 / 4.3 | 2.2 / 2.2 | 1.1 / 1.2 |
| **Wet night, `bed=1`** | **3.4 / 3.4** | **2.2 / 2.1** | **1.1 / 1.1** |

By night the rails gain nothing: they were as light as the photographs' (2.3) on asphalt already, and on panels the head is as
light as the concrete and only the groove marks it. On a wet night the asphalt bed is lighter than today, so the ratio
falls; the head's own light is the same.

## What the build takes over

The prototype finds (d, s) in the page, because no data may be rebuilt here. As the game's own there are two ways:

1. **The build writes (d, s) into the tiles' ground files.** On 13 tiles: 13-19 % more vertices in the bed; the median tile
   15.6 KB more compressed (+7.5 %), a tile at the 90th percentile 39 KB, the largest 212 KB.
2. **The page's ground worker finds them**, from the tracks the page already has: no bytes, 18-26 ms a
   tile on a fast PC, off the thread that draws.

**Recommended: the second.** It needs no rebuild and adds nothing to a first load, where the first tiles would add
15-39 KB each. The build is the better place if a slow machine's worker shows it late (an N100 takes some five times as long: about
0.1 s a tile). The prototype does it on the thread that draws, which must change before the look is the default.

## Limits

- Panels are drawn at one length, 6.00 m. Joints 1.36 m (Na Poříčí), 1.43 m (Chodovská) and 0.70 m (Hlávkův most) apart exist and
  would need their own layer and a fact in the data that says where.
- Setts are of two kinds. The small ones by the Castle (rows at 0.108 m) and the large sawn ones at Muzeum have none,
  nor do grey setts away from a junction.
- A panel's joints start at the edge's own start, not where the street has them.
- Tracks on bridges' decks and the prebuilt lines' page keep today's look.
- The game has no night. The night pictures are lit by stand-in lamps of `tools/track_look.py`.
- three.js r188 (#1482) changes the light of the rails' standard material: their gloss is to be looked at again there.

## Sources

IPR's tram standard, `raw/reference/ipr-katalog` (read, not shipped; [surface textures](../research/ipr-katalog/surface-textures.md));
the city's orthophoto of April 2026 (read, not shipped); the maintainer's photographs of October to December 2026 (not in the
repository); [track surface sources](../research/track-surface-sources.md).
