# IPR Praha's surface standards: what Prague paves where (#1095)

Read 2026-12-06 from the text layers in `raw/reference/ipr-katalog/` (pdftotext; the drawings' labels come through,
often doubled or interleaved; "figure only" marks what only a picture holds). Our side at b92eed8b.

| file (`povrchy-…`) | title | issuer | date / version | PDF pages |
|---|---|---|---|---|
| `tsk-standardy` | Standardy povrchů TSK | TSK hl. m. Prahy a.s. with IPR Praha | September 2026 | 72 (printed 1–68) |
| `ks1-kamenny-standard-1` | Kamenný standard 1 (KS1) | IPR Praha, Katalog | 2026 | 12 |
| `ks2-kamenny-standard-2` | Kamenný standard 2 (KS2) | IPR Praha, Katalog | 2026 | 10 |
| `kbs-kameno-betonovy-standard` | Kameno-betonový standard (KBS) | IPR Praha, Katalog | 2026 | 14 |
| `bse-betonovy-standard-ekonomicky` | Betonový standard ekonomický (BSE) | IPR Praha, Katalog | 2023, revision 2 of 2026 | 12 |
| `bse-priklady-sparorezu` | Příklady spárořezu dlažby (BSE joint patterns) | IPR Praha, Kancelář veřejného prostoru | approved Feb 2025 | 15 (spreads, printed 3–27) |
| `ksv-kamenny-standard-vesnickych-jader` | Kamenný standard vesnických jader (KSV) | IPR Praha, Katalog | 2026 | 12 |
| `parky-cesty-v-krajine` | Parkový standard: cesty v krajině (PRK) | IPR Praha, Katalog | 2024 | 12 |
| `valivy-hluk` | CPX rolling-noise test report 2204049TE | EKOLA group for IPR Praha | measured 25–26 Apr 2022 | 9 |

The five family booklets are TSK's chapters 4–8 with a cover and TSK's page numbers (KS2's adds TSK ch. 3, KSV's two
pages of history), so pages below are TSK's unless a file is named. Material codes (P0xx) are each document's own:
TSK's and the catalogue app's element table (`tabulky/listing_povrchy.json`, 58 elements) differ on some (P041, P043),
and codes with an X are placeholders.

## How a surface is chosen (TSK ch. 1, 3, pp. 8–31)

- **Seven families**: KS1, KS2, KS3 (stone), KBS (stone + concrete), BSE (concrete), KSV (village cores), PRK (park
  and landscape paths). TSK applies five by area (KS1, KS2, KBS, BSE, KSV); KS3 and PRK go by agreement (p. 12).
- **Order**: locality → family → its "basic" table, the "supplementary" one when justified or required by a state body
  (p. 12). A repair keeps the material in place; new material comes with a block or 20 m and more (p. 13). Squares,
  village greens, embankments, pedestrian zones and forecourts of schools, stations, churches etc. are designed
  individually, from the supplementary table or KS3 (p. 13).
- **The map** (pp. 14–21, four sheets; the drawing is figure only, the text layer keeps its labels): every
  locality, numbered 001–728 with a name (409 read cleanly; the numbering looks like the Metropolitan Plan's), carries
  a built-structure code and one or two families, primary first. An exact version is the catalogue's web app (not in the store). Transformation areas
  take KS2, KBS or BSE, by default the family around them; KSV is drawn as points and areas, its extent agreed per
  village (p. 13).
- **Default sidewalk** (pp. 22–31, a second map): KS1, KS2 → limestone mosaic; KBS → concrete pavers with split
  granite mosaic; BSE → concrete pavers; KSV → split granite paving; p. 23 shows each (figure only).

Structure type → families, from the map legend and the localities' labels (665 labels over the four sheets; a locality
on two sheets counts twice):

| code | structure | families | labels | code | structure | families | labels |
|---|---|---|---|---|---|---|---|
| 01 | grown (historic core) | KS1 | 12 | 06/II | garden city 1950–90 | BSE, KBS | 47 |
| 02/I | block, to 1920 | KS2, KS1 | 12 | 06/III | garden city 1990+ | BSE, KBS | 9 |
| 02/II | block, 1920–50 | KS2, KBS | 12 | 07/I | modernist (estates) to 1990 | BSE | 56 |
| 02/III | block, 21st c. | KBS | 13 | 07/II | modernist 1990+ | BSE, KBS | 13 |
| 03 | hybrid | BSE, KBS | 8 | 08 | production areas | BSE | 97 |
| 04/I–III | heterogeneous | KBS+KS2 / KBS+BSE / BSE+KBS | 4 | 09/I–III | amenity areas | KS2+KS1 / KBS+KS2 / KBS+BSE | 6 |
| 04/IV | heterogeneous | BSE, KBS | 75 | 09/IV | amenity areas | BSE | 30 |
| 05 | village structure | BSE (village cores KSV) | 108 | 10/I, 10/II | linear | KS2+KBS / BSE | 81 |
| 06/I a–d | garden city to 1950 | KS2+KBS … BSE+KBS | 67 | | | | |

The legend and the labels disagree on 06/I a–c (legend: a KBS+KS2, b KBS+BSE, c BSE+KBS; labels: a KS2+KBS, b KBS+KS2,
c KBS+BSE, d BSE+KBS); the web app would settle it. BSE is the primary family of 571 of the 665 labels (86 %).

## The families

**KS1, stone standard 1** (TSK pp. 34–39). The Prague Conservation Area (structure 01). Natural stone, mostly granite,
limestone, quartzite, mostly reused hand-worked pieces, new ones only as replicas. Sidewalks in Prague mosaic, cut
limestone 6×6 cm (P032), split limestone 5/7 only when reused. Carriageway in granite large setts 16C, the "Prague
normal" (new P005; old stock P001–P003, finite, for low-traffic lanes and sidewalk crossings) or asphalt (P008), as
IPR's 2015 *Koncepce živičných a dlážděných povrchů PPR* sets per street; small setts (P028) for lanes under 12 t. A
cycle strip needing a smooth ride is new Prague normal, the strip alone in bond or the whole carriageway (p. 35).
Model sections: figure only (pp. 38–39).

**KS2, stone standard 2** (pp. 40–45). The compact block city and conservation zones (02/I, 02/II). New and reused
granite and limestone plus asphalt. Limestone mosaic 6×6 on compact streets, split granite mosaic 5/7 (P031a) in
garden cities; evenness comes from small unworked setts rather than worked large ones. Main carriageway kerbs OP1 or
OP3. Each part of the street between two firm edges (kerb or facade) has one build-up edge to edge. Sidewalk crossings
stay at sidewalk level, the kerb ramped at 1:3 or flatter, paved in small split setts or new Prague normal (p. 41).
Model (pp. 44–45, labels): 25 cm smooth granite slabs lining polymer-concrete tactile 6×6, two rows of large setts or
an OP1/OP3 kerb at the edge, large setts across the driving direction, a door zone ≥ 25 cm of small setts at the
facade, tree pits in gravel (P051) lined with one row of large setts.

**KBS, stone-concrete standard** (pp. 46–55). Transformation and development areas at the compact city's edge and new
centres round transit hubs (named: Smíchov station, Bubny–Zátory, Žižkov freight station); garden cities by situation
3. Sidewalks in **bands**: a coarse split-granite band along buildings (the "bordura", to stay in), a smooth walking
band of concrete pavers (P038, 20×20×8, from 3 pavers wide; narrower sidewalks all in P031a), a coarse infrastructure
band of granite along the kerb for poles, trees, signs and stands. Concrete laid in rows across the main walking
direction, half bond (1/2, at least 1/3). Before-1950 garden cities take more or full-width granite mosaic.
Carriageway asphalt; bus bays cement concrete; parking bays small, wide-joint or large setts; cycle lanes asphalt
(optionally coloured) or coloured pavers. Situations 1–2 (pp. 50–53): raised crossings, OP3 kerbs, sunk OP6/OP7 (0 cm,
2 cm only for drainage) at crossings, white or black tactile concrete 20×10×8 (warning strip 30 cm), optional 50×25
border slabs, a door zone ≥ 25 cm. Situation 3 (pp. 54–55, 30 km/h and residential zones): asphalt, granite mosaic 5/7
sidewalks in rows, the junction raised in small setts in segmental (ring) bond, sunk OP6/OP7 kerbs.

**BSE, economic concrete standard** (pp. 56–61). Housing estates, production areas, later garden cities, village
structure outside the cores (03, 04/IV, 05, 06/II–III, 07, 08, 09/IV, 10/II). Industrial materials chosen for
life-cycle cost; all main kerbs still granite; small split setts fill in so that few pavers are cut on site. Sidewalk:
natural concrete 20×20×8 (P038), microbevel up to 2 mm; a facade border of split granite 6×6 cm (p. 57; the table
names mosaic 5/7, P031a) in rows parallel to the paving; the field in right angles and multiples of 100 mm; half bond,
rows across the walking direction (p. 57). Coloured pavers P039 a brick, b sand, c anthracite, d white: cycle lanes on the
sidewalk and Danish strips (a, b), sidewalk crossings (c), contrast strips (d). Model (pp. 60–61, labels): concrete +
asphalt and concrete + concrete streets, a cycle path in brick-coloured 20×10 pavers laid along the riding direction
where utility networks are frequent, parking bays in wide-joint concrete (3 cm joint) or small setts in ring bond.

**BSE joint patterns** (`bse-priklady-sparorezu`, printed pp. 6–27). Base paver 200×200 mm, half bond, alternatively
stack bond; areas orthogonal in modules of 100 (50) mm; no cut sharper than 45° or narrower than 50 mm. Edge against
lawn: split granite edging or 80/100 mm concrete or sawn granite kerbs, rounded at R 1.0/0.5 m (segments) or over
3 m (0.5 m straight pieces), with two rows of small pavers along them. Facade border 200–400 mm of split granite
60×60 mm, at least three rows, straight if the facade wanders within ±20 cm, else following it; roof-water gullies sit
in it. Direction changes by angle and room (a table, patterns A–F): a zip of alternating rows for kinks over 12°;
carpet paving through curves under R 6 m; 200×200 with rows parallel to walking from R 6 m (joints ≤ 10 mm); bending
in the joints only from R = 25 × width (a 3 m sidewalk: 75 m), for 100×100 pavers R 1.6 m and 12.5 × width.
Corners are laid in the direction of the more important street; warning strip 400 mm, signal strip 800 mm, in a
contrasting grey, not red (p. 22). Examples: Mrštíkova, Nad Olšinami (dark grey 200×100 tactile pavers, p. 26).

**KSV, village cores** (pp. 62–67; booklet pp. 10–11). Former villages with a documented history (not new
satellites). One level, typically no raised sidewalks; corridors once set by carts; rainwater drains into the green.
Mostly granite, new or reused, roughly worked. Carriageway asphalt or small split setts in ring bond (P028; lanes
under 12 t where noise need not be limited), the rings' tip lines kept perpendicular to the road axis through curves.
Stone offcuts (P046) laid at random or with triangular gravel joints for parking and soft edges; parking stalls
marked by a row of small setts; gutters of small setts; road markings preferably laid in contrasting stone; split
granite edging 10/20/30–80 (D030). The booklet names concrete interlocking pavers with coloured tactile items and
excess kerbs (Slivenec) as the wrong treatment.

**PRK, landscape paths** (`parky-cesty-v-krajine`). Four types: A shared path, bound smooth strip plus an unbound soft
one, 3.5 m+, load classes IV–VI (TP 170); B reinforced landscape path 3.5 m+ (vibrated gravel, mechanically
stabilised aggregate MZK, gravel lawn, concrete track slabs); C natural footpath 1.5–3 m (gravel lawn, wood chips);
D path or cycle path beside a road, 2 m+ (gravel, MZK, macadam). Planting bands: trees 3 m (C: 2 m), shrubs 2 m,
grass 1.5 m; lights only on A and D. Defaults P057, P061, P058, P046; asphalt and concrete as alternatives. Cost per
surface: figure only (p. 3).

## The families side by side

| | KS1 | KS2 | KBS | BSE | KSV |
|---|---|---|---|---|---|
| where | historic core (01) | blocks to 1950, conservation zones | transformation areas, new hubs, older garden cities | estates, production, most of the outer city | former village cores |
| carriageway | setts 16C or asphalt (by the PPR concept) | asphalt; setts 16C | asphalt | asphalt | asphalt or small setts, ring bond |
| sidewalk | limestone mosaic 6×6 cut | limestone 6×6; granite mosaic 5/7 in garden cities | concrete 20×20×8 band + granite mosaic bands | concrete 20×20×8, 6×6 granite border | granite mosaic 5/7, ring bond; often no raised sidewalk |
| parking bay | setts 16C (old stock) | setts 16C, small setts | small setts, wide-joint | small setts, wide-joint concrete | small setts, offcuts in gravel |
| sidewalk crossing | old 16C, small setts | small setts or new 16C, at sidewalk level | concrete across the driving direction, anthracite P039c | as KBS; 12 cm heavy-load concrete P011 | small setts |
| main kerb | OP1 (32 cm top) | OP1 or OP3 (25 cm) | OP3; sunk OP6 / OP7 (15 / 12 cm) | OP3; sunk OP6 / OP7 | split edging, few kerbs |
| colours | white limestone, grey granite | white / grey | grey concrete, grey granite, brick / sand cycle | natural grey, brick, sand, anthracite, white | grey granite, gravel |

Kerb tops from the kerb standard (`detaily-standard-prazskych-obrub` pp. 2–3): OP1 in the centre, OP3 post-war.

## Materials (TSK ch. 2, pp. 10–11; prices from the app's table)

| code | material | size, cm (w × l × h) | price, app table |
|---|---|---|---|
| P001–P003 (P004) | granite large sett 16C, old Prague normal (reused Řevnice quartzite) | 16 × 16–28 × 16, rows | P001 ~5,000 Kč/m² |
| P005 / P006 (P034) | new Prague normal, split / sawn and blasted (sawn, minimal joint) | 16 × 16–30 × 16, P006 h 12–16 (15 × 15 × 8) | ~7,500 / 7,000 Kč/m² (stone only) |
| P028 | small split granite sett ("desítka") | ~8–12; ring (mixed) or row (sorted) | ~1,000 Kč/m² |
| P031a / P031b | split mosaic, granite / limestone | 5/7, h ≥ 4; rows up to 10 rows wide, rings beyond | — |
| P032 | cut limestone mosaic | 6 × 6, h ≥ 4 | — |
| P038 / P039a–d | concrete paver, natural / coloured | 20 × 20 × 8 (20 × 10 × 8) | 400–450 Kč/m² (2021) |
| P011 | heavy-load concrete paver, 12+ t | h 12 | ~800 Kč/m² |
| P041 / P029 | concrete / stone large slab | multiples of 20, h 8 | — |
| P043 / P007 | wide-joint concrete / granite | joint 3 cm, h 8 / 16 | — |
| P008 / P037 / P009 | asphalt ACO / mastic / low-noise | — | — |
| P0AXa / b | colour coating on asphalt or concrete | RAL 3011 / RAL 1011, PMMA with 0.5–1 mm bauxite | — |
| PNBP / PCBP | tactile concrete, white / black | 20 × 10 × 8 | — |
| P051 / P054 / P046 | mlat (fine gravel) / gravel lawn / stone offcuts in gravel | — | — |

TSK gives **no layer build-ups**, thicknesses or road classes: a material's use is only "lanes without weight or
traffic limit", "lanes under 12 t" or "mild traffic". **No tram track surface** is in these documents; the app's
table lists track surfaces P012–P027 (16C setts with continuous joints, small setts 8/12, split 18/18 setts, asphalt,
concrete pavers, grass and sedum, BKV panels, cement concrete, open ballast), the tram track standard has the rest. Of
markings, only KSV's laid-in stone marks, the cycle surfaces' RAL colours and grey (not red) tactile strips.

## Rolling noise (`valivy-hluk`)

CPX method (ČSN EN ISO 11819-2), SRTT P1 tyre on a trailer, 30 km/h, night of 25–26 April 2022, air 10 °C, road 8 °C;
8–10 runs per section; uncertainty ±1.0 dB (pp. 6–7). Results, quietest first (p. 9):

| section | surface | L_CPX dB | over asphalt |
|---|---|---|---|
| S4 Na Bojišti | compacted asphalt, old, joints sealed | 81.2 | 0.0 |
| S5 Václavské nám. (bottom) | large granite sett, sawn, blasted, bevelled edge | 83.2 | +2.0 |
| S6 Jaselská | Prague normal 16/16-28, reused | 88.7 | +7.5 |
| S1 Apolinářská | Prague normal 16C, split, worked (Prague's usual state) | 89.0 | +7.8 |
| S2 Apolinářská | quartzite large sett (Řevnice) | 89.5 | +8.3 |
| S3 Viničná | small split granite 8/12 | 89.5 | +8.3 |

The report puts the spread down to evenness and joint filling. These are tyre-on-road levels (cars, buses), not a
tram's wheel on rail. Under S1, S5 and S6 the survey's surface code is 99 (S2–S4's GPS ends do not pair up).

## Against what we do

- **One colour per survey class, city-wide**: `src/groundDraw.js` `DTM_COLORS` via `groundStyles`, OSM ribbons in
  `src/streets.js` `buildRoads`. The standards: white limestone mosaic in the centre, grey concrete on the estates.
- **No textures yet.** #308 (ambientCG) was folded into #734's list; #574 asks for a sett sample. The standards give the
  patterns: 6×6 mosaic, 5/7 mosaic in rows or rings, 20×20 half bond, 16C setts in rows, small setts in rings.
- **The survey's own surface code is not read.** Its traffic areas carry `PrevazujiciPovrch` (in the GeoPackages and
  `tools/zps_jvf.py`'s conversion; no tool reads it). Over the 17 districts in `raw/dtm/`: codes 1–7 or 99 (unknown);
  known on 8 % of carriageways (776 of 9,597), 6 % of sidewalks (1,972 of 34,630), 8 % of parking, 92 % of driveways,
  93 % of associated areas; of the first three, 17 % of records entered in 2026 against 4 % of 2025's. Carriageways
  are mostly 1, sidewalks, driveways and parking mostly 3 (likely asphalt and paving); the code list is not in them.
- **Driveways are road** (`tools/zps_layers.py`, Nájezd); every family lays them at sidewalk level, behind 0–2 cm.
- **Kerbs are a face, no top.** `tools/kerbs.py` steps 0.10 m, a grey side (`KERB_SIDE`); Prague's are granite, 12–32 cm.
- **Track setts (#574)** come from OSM's surface and the user's answers (`tools/surface_review.py`); the standards
  keep setts carriageways in KS1, KS2 and KSV places, the 2015 PPR concept per street (not in the store).
- **Sound.** `src/audio.js` rolls by speed only, and cars make no sound; nothing uses the surface.

## OSM `surface=*` and survey classes against the standards

| OSM / survey | standard material | family hint |
|---|---|---|
| `asphalt` / road class, code 1 (?) | P008, P037 mastic on cycle lanes | any |
| `sett` | 16C Prague normal P001–P006; P034 sawn 15×15 | KS1, KS2, KSV |
| `unhewn_cobblestone`, `cobblestone` | P028 small split sett (rings), P046 offcuts | KSV, parking bays everywhere |
| `paving_stones` | P038/P039 concrete 20×20; also mosaic as tagged by some | BSE, KBS (mosaic: KS1, KS2) |
| `concrete`, `concrete:plates` | PXXX bus bays; P041/P029 slabs | any |
| `compacted`, `fine_gravel`, `gravel` | P051 mlat, P057 MZK, P058 vibrated gravel | PRK, tree pits |
| `grass_paver` | P043/P007 wide-joint, P054 gravel lawn | BSE, KBS parking |
| sidewalk class, code 3 (?) | the family's default sidewalk | by locality |
| driveway (Nájezd) / parking class | the sidewalk's material, P039c in BSE/KBS / small setts or wide-joint | by locality |

How Prague's mappers tag mosaic, and what codes 2 and 4–7 mean, need a count against the store's OSM extract.

## Proposals

- Read `PrevazujiciPovrch` into each survey area, calibrate its codes against OSM `surface` and photos, and colour or
  texture an area by it where known. `lane:world`, new.
- Snapshot the web app's locality → family layer (or parse TSK pp. 14–21's labels), give each ground area its family
  and pick sidewalk, parking and driveway material by it, a fallback under the survey's code. `lane:world`, new.
- Make the street textures by these patterns, world-space, rows across the walking direction on sidewalks and across
  the driving direction on setts carriageways. `lane:assets`, #734 (the line from #308).
- Draw the granite kerb top as a band 25 cm wide (OP3), 32 cm in KS1 and KS2 places (OP1), 12–15 cm at sunk kerbs.
  `lane:assets`, #734.
- Draw a sidewalk's facade border (three rows of 6×6 granite, 0.2–0.4 m) and KBS's bands as a texture or vertex-colour
  strip along building lines. `lane:assets`, new.
- Draw driveways (Nájezd) in the adjoining sidewalk's material at its level, lowered kerb 0–2 cm. `lane:world`, new.
- Fetch IPR's *Koncepce živičných a dlážděných povrchů PPR* (2015), which centre streets keep setts, and check our
  track styles against the app's track surfaces P012–P027. `lane:world`, #574.
- Lay parking strips in small setts or wide-joint concrete per family when the carriageway is divided. `lane:world`,
  #556.
- Give sidewalks outside the survey the family's default material. `lane:world`, #302.
- If traffic gets sound: tyre noise +7.5 to +8.3 dB on setts over asphalt at 30 km/h, +2.0 on sawn setts.
  `lane:assets`, new.

## For newly built areas

What the standards would draw on a street the survey does not describe yet, from its outline and its locality:

1. **Family**: the locality's primary family; a transformation area takes the family around it; KBS near a new hub.
2. **Carriageway**: asphalt; bus bays cement concrete; parking bays small setts (KBS, BSE: or wide-joint concrete);
   in residential and 30 km/h zones the junction raised and laid in small setts in rings (KBS situation 3).
3. **Sidewalk (KBS)**: from the facade a door zone ≥ 25 cm, a border of granite mosaic, a walking band of concrete
   20×20×8 in half bond across the walk (at least 3 pavers, else all mosaic), a granite band along the kerb with tree
   pits in fine gravel lined by one row of large setts. **BSE**: concrete 20×20 to a 0.2–0.4 m border of 6×6 granite.
4. **Kerbs**: granite OP3 along the road; sunk OP6/OP7 (0–2 cm) at crossings and sidewalk crossings.
5. **Crossings and corners**: tactile warning 30–40 cm and signal 80 cm strips in dark or light concrete 20×10;
   a corner's paving follows the more important street. **Curves**: under R 6 m the pattern runs on, cut at the
   curve's end; from 6 m the rows follow the walk; from 25 × width they bend in the joints.
6. **Cycle**: asphalt, optionally RAL 3011 or 1011 coated; on the sidewalk brick or sand concrete pavers.
7. **Village cores and parks**: one level, small setts or asphalt, offcuts in gravel at the edges (KSV); paths by
   PRK type and width.
