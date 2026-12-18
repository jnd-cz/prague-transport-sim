# Prague's street and track surfaces: IPR's photos and free textures that could match them (#1095)

Written 2026-12-07 from the photos in IPR Praha's standards (`raw/reference/ipr-katalog/`), with free textures scouted on
ambientCG and Poly Haven; the sizes and rules behind each surface are in `surfaces.md`, `tram-track-standards.md` and
`catalogue-kerbs-grates.md` (this folder). Our side at main 2fb1b20e. Nothing was downloaded: the user approves that.

**The reference photos.** 80 images from 11 of the 21 PDFs, extracted with pdf.js, in
`raw/reference/ipr-katalog/images/` as `<document>-p<page>-<n>` (the PDF's page, n the image's order on it);
`index.json` there gives each one's document, page, what it shows and what it is for. Swatches (400 px and less) are
PNG, larger photos JPEG at quality 90; five stored sideways in the PDFs are turned upright. Private references with no
licence, never shipped. The safety-barrier booklet (not for free distribution) was skipped; no photo shows a person
close up. Below, **TSK-** stands for `povrchy-tsk-standardy-` and **TT-** for `detaily-standardy-tramvajovych-trati-`.
Three kinds: TSK's material table (pp. 10–11; the family booklets repeat it), a top-down swatch of about 264 × 121 px
per material code; the tram standard's surfaces between grooved rails (pp. 16–17, 72–73, 148–149), 322 px squares with
a scale (groove to groove taken as 1.47 m: 6.3–6.6 mm per pixel); street views, which the tram standard credits to the
authors and mapy.cz (likely panoramas). **Colours:** daylight photos only, cropped to the surface; the median sRGB of
brightness bands, *joint* the darkest 8 %, *mid* 40–60 %, *light* 75–95 %, and the mean: what the camera saw, a target
for our tints in a picture check, not albedo. The noise report's close-ups (`povrchy-valivy-hluk-*`) were shot at night
under street light, kept for the tape measure lying on them.

**The texture libraries**, both CC0 (no attribution needed, game use allowed). **ambientCG**: "Creative Commons CC0 1.0
Universal" (`docs.ambientcg.com/license/`, which allows the raw files in a game); size and maps from its API
(`ambientcg.com/api/v2/full_json`), 1K–8K JPG or PNG (some to 16K), colour, normal GL and DX, roughness, displacement,
mostly AO; "mean" is the mean sRGB of the site's flat colour preview. **Poly Haven**: CC0 (`polyhaven.com/license`);
size from `api.polyhaven.com/info/<id>`, 8K or 16K, diffuse, normal GL and DX, roughness, displacement, AO, ARM; judged
by its rendered previews and descriptions, colours not measured. ShareTextures (said to be CC0) was not searched: a
consent wall, and its licence page answered 404 that day.

## 1. Asphalt and mastic asphalt

**Photos:** TSK-p010-3 (P008 compacted asphalt), TSK-p010-20 (P037 mastic; the same photo stands for P009 low-noise),
TT-p016-0 (mastic between the rails); street views TT-p014-3 (Spálená), TT-p024-0 (Jana Želivského), TT-p030-0 (Rašínovo
nábřeží). **Defined by:** P008 dense and dark, mean **#55585a** (our `road` #55565a, and `embedded` until #1407); P037 mastic 4 cm
(2 × 4 cm where cars drive), grey with dark specks, mean **#8d9293** in the table and **#8c9193** between the rails.

| set | source, licence | size | match |
|---|---|---|---|
| Asphalt023L | ambientCG, CC0 | 2.5 m | photoscan, smooth grey, mean #7a7971: the nearest to mastic; tint lighter and cooler |
| Asphalt033 | ambientCG, CC0 | 2.5 m | photoscan, charcoal granular, mean #565247 (a little warm): P008 roads |
| Asphalt031 | ambientCG, CC0 | not given | photoscan, light grey, mean #787878; scale unknown |
| clean_asphalt | Poly Haven, CC0 | 2.1 m | even dark fine grain with a faint seam: P008, Prague's cleaner roads |
| asphalt_02 | Poly Haven, CC0 | 3.0 m | coarse grey with sealed cracks: old roads; too worn for track |

**Recommendation:** found, as detail under our class colour: Asphalt023L for mastic (track, stops, cycle strips),
Asphalt033 or clean_asphalt for roads. Move `embedded` toward #8c9193 after a picture check; roads stay #55585a. (Done in #1407: `embedded` is #8c9193.)

## 2. Granite large setts ("Prague normal", 16C)

**Photos:** TSK-p010-0 (P001 old), TSK-p010-2 and TSK-p010-1 (P005 new, light and dark stock), TSK-p011-17 (P006 sawn),
TSK-p011-9 (P004 Řevnice quartzite); between the rails TT-p016-1 (P012 old), TT-p016-2 (P013 sawn), TT-p016-3 (P016
split 18/18), TT-p072-2 (D8 at a crossing); street views TT-p014-0, TT-p031-0, TT-p039-1, TSK-p009-1; with a tape
`povrchy-valivy-hluk-p004-1` (S1) and `-p005-4` (S5, sawn). **Defined by:** 16 cm wide, 16–30 (32) cm long, rows across
the driving direction and across the rails. **Measured** on the tram swatches (autocorrelation of the rows): row pitch
**0.196 m** (P012), **0.199 m** (P013), **0.210 m** (P016); along a P013 row about 0.27 m. Mid / light / joint: P012
#a09c96 / #c0bab0 / #3f3933; P013 #a9a5a2 / #bbb7b4 / #484440; P001 #9f9fa5 / #b1b1b5 / #5d5b58; P005 light stock
#bdbdbb / #c8c8c7, dark #83888e / #91979e; D8 #b4b7b7. Our `setts` #7a7268 is darker and browner than all of them.

| set | source, licence | size | match |
|---|---|---|---|
| cobblestone_floor_08 | Poly Haven, CC0 | 2.0 m | worn grey rectangular setts in rows, dirt joints, some moss: old Prague normal's look (P001, P012); rows about 0.2 m on the preview, to count on the map |
| PavingStones034 | ambientCG, CC0 | 2.1 m | photoscan, speckled grey granite, sawn-looking, stretcher bond, about 17 stones across (0.12 m): scale to 2.75 m for 16 cm; lengths too even; mean #939593 |
| PavingStones119 | ambientCG, CC0 | 1.15 m | photoscan, grey-green setts in rows, about 9 rows (0.13 m); mean #7f7c6c |
| PavingStones018 | ambientCG, CC0 | not given | grey rows, approximated (not a scan) |

**Recommendation: procedural**, with a found grain. None found has 16–30 cm lengths in rows at a 0.20 m pitch, and the
rows must turn with the track (and the street). The generator needs rows of 0.16 m plus a 1–4 cm joint, lengths drawn
from 0.16–0.30 m, each sett tinted within the measured mid–light range of P012 (old: rounded tops, wide dark joints) or
P013 (sawn: flat, tight joints), joints #3f3933–#484440; the stone grain from PavingStones034 or granite_tile_04.

## 3. Small setts

**Photos:** TSK-p010-4 (P028 in rings), TT-p073-2 (D7 10/10 in rows),
`povrchy-ksv-kamenny-standard-vesnickych-jader-p003-0` and `-p003-1` (a village lane, a square),
`povrchy-ks2-kamenny-standard-2-p004-0` (a carriageway in rings), `povrchy-valivy-hluk-p005-1` (S3 8/12, tape).
**Defined by:** split granite 8–12 cm (D7 10 × 10), in rings (segmental arcs, tips square to the road axis) or rows.
P028 mid #a4a4a7, light #c6c7ca, open joints #2a2825; D7 mid #a9a6a5, sand joints #7a7570.

| set | source, licence | size | match |
|---|---|---|---|
| PavingStones151 | ambientCG, CC0 | 5.4 m | photoscan of small setts in rings, arcs about 1.1 m wide, stones about 9 cm: the size and bond; mixed beige-grey, mean #766e62, warmer and darker than P028 |
| PavingStones048 | ambientCG, CC0 | not given | procedural rings, grey, black joints, mean #716e68; looks drawn |
| floor_pattern_02 | Poly Haven, CC0 | 1.2 m | grey small stones in arcs; at 1.2 m mosaic-sized: 4/6 granite mosaic rather than setts |
| stone_tiles_03 | Poly Haven, CC0 | 1.92 m | light speckled granite squares in a grid, mossy joints: D7 rows; count the stones on the map |

**Recommendation:** PavingStones151 for rings, tinted toward #a4a4a7; stone_tiles_03 for rows. The street's direction
must set the arcs' orientation.

## 4. Limestone mosaic (and granite mosaic)

**Photos:** TSK-p010-6 (P032 cut 6 × 6, white with a dark pattern), TSK-p011-3 and TSK-p011-0 (P031b split 5/7),
TSK-p022-0 (the default KS sidewalk, dark dashes), `povrchy-ks1-kamenny-standard-1-p001-0` (diamonds beside a setts
lane), `povrchy-ks2-kamenny-standard-2-p001-0`, TSK-p004-0 (an ornament round a tree); granite TSK-p010-5 (P031a 5/7),
TT-p073-0 (D3 4/6 in rings). **Defined by:** stones 6 × 6 cm cut (4 × 6, split 5/7), joints 5–10 mm; split mosaic in
rows up to 10 rows wide, rings beyond; patterns by place (dashes, diamonds, zigzags, squares). P032 white #c7c2bf, dark
stones #7a7c7f, joint #4f4f4c; P031b white #cfcac6; P031a granite mid #adaaaa, light #c3c0c0; D3 mid #9a9b99.

| set | source, licence | size | match |
|---|---|---|---|
| PavingStones041 | ambientCG, CC0 | not given | photoscan, small blue-grey stones in fine arcs, sandy joints, mean #8c8a85: granite mosaic in rings (D3, KSV), not limestone |
| floor_pattern_02 | Poly Haven, CC0 | 1.2 m | as in 3: granite mosaic in arcs |
| PavingStones046 | ambientCG, CC0 | not given | irregular small grey squares, mean #9a9b99: granite mosaic in rows at best |

**Recommendation: procedural.** No free texture has the white limestone mosaic or its two-colour patterns. The
generator needs a 6 cm cell grid (arcs for split mosaic), each stone jittered ±10 % in size and a few degrees in angle,
joints of 5–10 mm in #4f4d49, two palettes (limestone #c7c2bf–#dfdcda with dark #7a7c7f; granite #9a9b99–#c3c0c0) and a
pattern mask in metres (dashes, a diamond band, a zigzag) traced from the photos above.

## 5. Concrete pavers 20 × 20

**Photos:** TSK-p010-7 (P038), TSK-p010-24, -22, -25, -23 (P039a–d), TSK-p011-14 (PX4X blasted); street views
`povrchy-bse-priklady-sparorezu-p014-0` (Mrštíkova), `-p014-1` (a corner, tactile pavers), `-p014-2` (the facade
border), `-p014-4`, `povrchy-bse-betonovy-standard-ekonomicky-p001-0`. **Defined by:** 200 × 200 × 80 mm, microbevel to
2 mm, half bond, rows across the walking direction; a facade border of three rows of 60 × 60 split granite. P038 mid
**#c2bdb6** (joint #928d86; our `sidewalk` #a39d90 is darker); P039a brick #b2684a, b sand #b69565, c anthracite
#5c595b, d white #ddd9d5; PX4X #dfdbd4.

| set | source, licence | size | match |
|---|---|---|---|
| PavingStones038 | ambientCG, CC0 | not given | photoscan, square grey pavers in half bond, about 8 across (1.6 m if 20 cm): the bond and bevel; cooler and darker (#939393) |
| PavingStones035 | ambientCG, CC0 | not given | 1:2 pavers in stretcher bond, #949596: the 20 × 10 cycle and tactile pavers |
| concrete_pavement_02 | Poly Haven, CC0 | 1.8 m | square sidewalk slabs, shallow joints; likely larger than 20 cm |

**Recommendation:** PavingStones038, scaled so a paver is 0.20 m (count on the map first), tinted to #c2bdb6; a plain
procedural grid is the fallback.

## 6. Concrete with granite bands (KBS)

**Photos:** `povrchy-kbs-kameno-betonovy-standard-p004-0`, `-p001-0`, TSK-p023-1. **Defined by:** from the facade a
split granite band (door zone at least 0.25 m), a walking band of 20 × 20 concrete at least three pavers (0.6 m) wide, a
coarse granite band along the kerb. **Recommendation: composition** of sections 4 and 5 by the distance to the building
line and to the kerb, which the ground build has to give per vertex or by splitting the sidewalk into bands.

## 7. Granite kerb top

**Photos:** TSK-p010-19 (POXV sawn granite slab, 25 cm wide), `katalog-2022-brozura-p064-1` (a kerb top), `-p064-2`,
`-p064-6`, `-p064-7`, `povrchy-ks2-kamenny-standard-2-p004-0`. **Defined by:** a band 0.32 m (OP1) or 0.25 m (OP3)
wide, pieces 0.8–1.6 m, a 2 × 1 cm chamfer; kerb top mid #a5a8ad, the boarding kerb's #9d9c9f, POXV #8c96a2 (blue, in
shade); our `KERB_SIDE` #8e8a82 is browner.

| set | source, licence | size | match |
|---|---|---|---|
| granite_tile_04 | Poly Haven, CC0 | 2.0 m | weathered grey-brown granite tiles, coarse grain: the grain, not the kerb |
| granite_tile | Poly Haven, CC0 | 2.3 m | dark grey granite tiles: too dark |
| Granite001A–007B | ambientCG, CC0 | not given | procedural polished countertops: the wrong finish |

**Recommendation: procedural band** along the kerb line (joints every 0.8–1.6 m, the chamfer as a normal), grain from
granite_tile_04 tinted to about #a0a1a4.

## 8. BKV panels and other concrete track panels

**Photos:** none in IPR's documents: the catalogue's sample cells for BKV panels (P023), large panels (P024) and
cement-concrete track (P025) are empty (catalogue p. 56). The nearest is TSK-p010-16, cement concrete for bus bays
(PXXX): mean **#9b8f81**, warmer than our `panels` #a3a097. **Defined by:** reinforced concrete 180 mm thick, lengths
0.7, 1.5, 3.0 and 6.0 m, rails in steel troughs; smooth until 1990, roughened since (prazsketramvaje.cz, article
2006041296). No width given: measure it on the orthophoto (`tools/place_picture.py`) before drawing joints across.

| set | source, licence | size | match |
|---|---|---|---|
| Concrete048 | ambientCG, CC0 | not given | photoscan, clean beige concrete floor, mean #a29887: the nearest to PXXX |
| Concrete025 | ambientCG, CC0 | not given | photoscan, light grey #b7b6b5: newer, paler panels |
| Rails001 | ambientCG, CC0 | 1.25 m | photoscan, rails in concrete with a slab joint; rails about 0.75 m apart, not a tram's gauge: its concrete only |
| concrete_floor_03 | Poly Haven, CC0 | 2.5 m | exposed aggregate, grey-brown: the roughened face |

**Recommendation:** Concrete048's grain plus **procedural joints** in the track's frame, across every 3.0 m (or 6.0 m)
and along the rail troughs.

## 9. Grass and sedum track

**Photos:** TT-p017-1 (P020 intensive lawn), TT-p017-2 (P021 extensive lawn), TT-p017-3 (P022 sedum); street views
TT-p014-1, TT-p028-0, TT-p035-1. **Defined by:** P020 mean **#5b6f3a** (our `grass` #5d7c3a is close); P021 dry grass
on soil, mean #877b6b; P022 by hue 51 % yellow-green #9d9958, 19 % red-brown #695440, 16 % bare soil #8d8076; the
extensive kinds change colour through the year.

| set | source, licence | size | match |
|---|---|---|---|
| Grass004 | ambientCG, CC0 | 1.4 m | procedural dense lawn, mean #616d30: P020 |
| Grass005 | ambientCG, CC0 | not given | short lawn, brighter #66842c |
| withered_grass | Poly Haven, CC0 | 2.0 m | dry tan grass on earth: P021 |
| grass_ground | Poly Haven, CC0 | 2.5 m | worn grass on soil: a tired P020 |

**Recommendation:** Grass004 (P020) and withered_grass (P021). **Sedum procedural**, as no free sedum texture turned up
on either library or in a web search: clumps of 3–8 cm rosettes in the three measured colours over soil, the mix
shifted by season; or a photo the maintainer takes and gives as CC0.

## 10. Ballast

**Photos:** TT-p017-0 (top-down with sleepers), TT-p029-0 (Patočkova), TT-p036-0 (Nádražní). **Defined by:** crushed
stone 32/64 mm, angular, up to the sleepers' tops. **Measured:** sleeper pitch **0.66 m**, about 0.15 m of each top
visible; ballast between sleepers **#8e8070** (rust and dust), sleepers #c2ae8c in sun; our `ballast` #6e6457 is darker.

| set | source, licence | size | match |
|---|---|---|---|
| gravel_stones | Poly Haven, CC0 | 2.0 m | coarse, jagged dark grey stones: the shape; tint browner and lighter |
| Gravel022 | ambientCG, CC0 | 1.5 m | procedural mixed grey-brown stones, mean #807b70: the colour, rounder |
| Gravel020 | ambientCG, CC0 | 0.8 m | river pebbles, #737371: rounded, wrong for ballast (#308's candidate) |

**Recommendation:** gravel_stones tinted toward #8e8070; sleepers procedural in the track's frame (0.66 m) or modelled.

## 11. Hoggin and park paths

**Photos:** TSK-p010-15 (P051 hoggin), `povrchy-parky-cesty-v-krajine-p004-1` (P058 vibrated gravel), `-p004-11` (P057
stabilised aggregate), `-p006-1`, `-p006-3` (paths), TSK-p011-19 (P054 gravel lawn), TSK-p011-15 (P046 offcuts).
**Defined by:** P051 pinkish light grey-beige, mean **#b4a8a6** (#b1a6a5 on the park sheet); P058 #a19d9a; P057 #878485
with dark stones; P054 #7c865f.

| set | source, licence | size | match |
|---|---|---|---|
| Gravel038 | ambientCG, CC0 | 1.5 m | photoscan, light beige fine gravel, mean #b69d8a: P051 after a cooler tint |
| Ground091 | ambientCG, CC0 | not given | photoscan, fine grey gravel, #b3a58f |
| gravel_floor_04 | Poly Haven, CC0 | 2.46 m | sandy gravel with grit: P058 |
| park_dirt | Poly Haven, CC0 | 3.0 m | compacted sandy soil with leaves: worn park paths |

**Recommendation:** Gravel038 for hoggin, gravel_floor_04 for vibrated gravel.

## 12. Stop platform edge

**Photos:** TT-p148-0 (D1 island body), TT-p148-1 (the edge: kerb, dark band, grey mosaic), TT-p148-2 and TT-p148-3
(tactile), TT-p149-1 (granite mosaic, slab, tactile edging), TT-p146-2 and TT-p146-3 (stops by setts track).
**Defined by:** cut mosaic 6/6 (4/6), grey: light #dfdcda, mid #c4c1be, joint #4f4d49; the dark safety band mid
**#929598**, joint #434747; the OP3/35-40 kerb top #9d9c9f. **Measured on TT-p148-1:** stone pitch 50 px; the kerb
110 px (0.14 m at a 6.5 cm pitch; the page says 15 cm); the dark band about six rows, 295 px (0.38 m); together about
0.52 m, the 50 cm safety strip (`tram-track-standards.md` says four rows; this photo shows about six).

**Recommendation: procedural**: the mosaic generator of section 4 with a band mask by distance from the platform's
edge (known in `src/platforms.js`): 0.15 m kerb, about 0.38 m of dark mosaic, then grey; tactile strips at the ends.

## Applying them

1. **Detail, not colour.** A texture enters as luminance detail centred on 1 with its normal and roughness; the colour
   stays our class tint, retuned to the values above, so textures swap without recolouring. 1K–2K maps, fading to the
   flat colour beyond about 60–100 m against shimmer on setts and mosaic.
2. **World-space UVs** where there is no direction (asphalt, concrete, grass, gravel, hoggin): u, v = x, y / size in
   metres, from the world position in the shader (`onBeforeCompile` on the Lambert materials of `src/groundDraw.js`,
   `src/streets.js` and `src/worldMesh.js` `flatMat`), so ground tiles meet without seams.
3. **A frame where there is one.** Track beds (setts across the rails, panel joints, sleepers): s along the route, d
   across, as UVs from the bed's builder (`ChunkedGeometry` carries UVs). Carriageway setts, paver rows, mosaic
   patterns: an angle per area from the nearest street axis (as `tools/features.py` `along_streets` turns inlets).
4. **Which class reads which:** `road`, `parking` asphalt (setts where the survey's surface code or OSM says so); the
   bed styles `embedded` mastic, `setts` Prague normal, `panels` concrete and joints, `grass` lawn or sedum, `ballast`
   ballast and sleepers; `sidewalk`, `island`, `median`, `paved` by the locality's family once known (`surfaces.md`),
   pavers until then; `platform` the stop mosaic and edge band; `cycle` asphalt tinted RAL 3011 or 1011; `green` lawn;
   OSM `fine_gravel` and `compacted` paths hoggin; the kerb's top a new granite band (#734's list).
5. **Picture check** with `tools/shot.py` from cameras matching the photos: Spálená (TT-p014-3), Senovážné náměstí
   (TT-p039-1), Milady Horákové (TT-p014-0, -p014-1), Patočkova (TT-p029-0), Jana Želivského (TT-p024-0), a Malá Strana
   lane (`povrchy-ks1-kamenny-standard-1-p001-0`), Mrštíkova (`povrchy-bse-priklady-sparorezu-p014-0`): the 0.20 m sett
   rows and 0.66 m sleepers on the render, its colours by the same bands, render and photo side by side by commit SHA
   (DEVELOPING.md); frame time by `tools/frametime.py` under `heavy.py`.

**Downloaded** on the user's word (2026-12-07): `raw/reference/textures-cc0/` in snapshot 2026-12-07b, 342 MB, all
CC0 1.0. It holds ambientCG's 2K-JPG zips as served and Poly Haven's colour, normal (GL), roughness and displacement
maps at 2k, each size checked against the library's API (`_downloaded.json`, SOURCES.md):
- **ambientCG:** Asphalt023L, Asphalt033, PavingStones034, PavingStones038, PavingStones151, Concrete048, Grass004, Gravel038.
- **Poly Haven:** cobblestone_floor_08, stone_tiles_03, granite_tile_04, gravel_stones, withered_grass, gravel_floor_04.

The game takes 1K cuts of the chosen maps into `assets/` with their ASSETS.md entries when the texture step applies them.

## What they cost the player's browser (2026-12-07, #1100)

Measured on the 14 stored sets (colour, normal, roughness: 42 maps), each cut to a square and saved as JPEG at
quality 82; the memory is plain arithmetic for uncompressed 8-bit RGBA with its mipmaps (4/3 of the top level).

| | download, 42 maps | on the graphics card, a map | 42 maps | packed, 14 layers |
|---|---|---|---|---|
| 1024 px | 11.2 MB (colour 3.9, normal 4.4, roughness 2.9) | 5.6 MB | 235 MB | 78 MB |
| 512 px | 2.4 MB (0.9, 0.9, 0.6) | 1.4 MB | 59 MB | 20 MB |

- **Three maps a set at 1024 px is too much** for the weak machines of #705: 235 MB beside the world's own buffers.
- **Packed, one layer a set:** point 1 above takes only the colour map's luminance, so a set fits one RGBA layer
  (luminance, the normal's x and y, roughness): a third of the memory. As two JPEGs a set (luminance and roughness
  in one, the normal in the other) and packed at load.
- **One array for the ground, not a material a surface.** The ground is drawn with a colour per vertex in a few
  material groups (`src/groundDraw.js`). A material per texture would cut every tile's draws by surface, against
  #908's count. A `DataArrayTexture` (WebGL2; in three.js 0.160) with the layer's index per vertex keeps the draws
  as they are: every layer the same size, one sampler, the lookup in the `onBeforeCompile` patch of point 2.
- **A start that fits:** the packed array at 512 px (20 MB on the card, 2.4 MB to fetch; a 2 m repeat is 4 mm a
  texel), 1024 px as the higher step of #705's quality setting (78 MB).
- **Compressed textures (KTX2 / Basis) would quarter the memory again** (8 bits a texel: a 1024 px layer 1.4 MB). They
  need an encoder on the build machine and the transcoder's wasm in the page (the page's CSP has no
  `'wasm-unsafe-eval'`): a dependency, so an issue decides it (AGENTS.md), and only if the packed array does not fit.
