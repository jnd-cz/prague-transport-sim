# IPR Praha's catalogue of recommended street elements, the Prague kerb standard and the gutter grates (#1095)

Read 2026-12-06 from `raw/reference/ipr-katalog/` (text layers; the booklet's tables also through `pdftotext -table`).
Our side at b92eed8b. Paraphrased; codes as the documents write them. The surface standards are in `surfaces.md`, the
track standards in `tram-track-standards.md` (this folder).

| document | title, issuer | date, version | status | pages |
|---|---|---|---|---|
| `katalog-2022-brozura.pdf` | *Katalog doporučených prvků veřejných prostranství hl. m. Prahy*, IPR Praha, Sekce detailu města, Kancelář veřejného prostoru | 1st edition, marked a test edition, April 2022 (inner title January 2022) | recommending; annexed to a city council resolution, the download page calls it the 2022 booklet, not updated; parts can be made binding (p. 7) | 72 |
| `tabulky/*.json` | the catalogue app's element table (katalogprvku.iprpraha.cz backend) and its 5 dictionaries | fetched 2026-12-06; real entries edited 2022-11-01 to 2026-02-03 | live database: 185 entries, 7 tests, **178 real**: 57 surfaces, 63 equipment, 58 details | – |
| `detaily-standard-prazskych-obrub.pdf` | *Standard pražských obrub*, IPR Praha, Sekce infrastruktury, Kancelář veřejného prostoru | version 1.2, November 2026 | recommending, part of the catalogue; organisations may adopt it as binding | 24 |
| `detaily-mrize-ulicnich-vpusti.pdf` | *Obdélníkové mříže uličních vpustí*, catalogue sheet (details, products) D013-V, D016-V | 2023, revised 2024-07-31 | heritage care's requirement in the reservation and zones | 8 |

**Figure only:** the booklet's app mock-ups (pp. 8–9), its validity table p. 32 (an image; the same table is text on
p. 24), the map sheets pp. 33–41 (every locality labelled with its structure and families), the drawings pp. 68–70 (a
trunk guard; a KS2 perpendicular parking bay with a build-out lamp, labels 470, 415, 277, 32, 25, 16, 8 cm); the kerb
standard's assemblies (pp. 11, 17: corners at a driveway crossing and at a crossing island) and joints (p. 18); the
grate sheet's shaft (p. 3) and slot sizes (labels 38–42 and 20–24 mm, p. 4).

## 1. The catalogue and its families

The catalogue ties recommendations to a place's *character of environment* (booklet pp. 10–11) in three themes:
equipment (furniture and street objects), surfaces, and details (kerbs, grates, tree pits, assemblies such as driveway
crossings). Each theme has design families; a place takes one family per theme so its elements match. The goal is a
map app that returns the set for a clicked place; the 2022 edition is a static booklet in that logic.

**How a place's character is decided** (pp. 10, 20–24):
- The unit is the locality of the city's planning analysis (ÚAP 2020), which covers Prague without gaps. Each is typed
  by its built structure: 10 types in the built-up area, 3 for landscape inside it, 7 for open landscape.
- Three structures are split by age at the milestones 1920, 1950 and 1990: blocks 02 (I/II at 1920), garden city 06
  (I/II/III at 1950, 1990), modernist estates 07 (I/II at 1990): **24 characters**. Doubtful localities were judged one
  by one: a street layout kept from the founding wins over later buildings; for estates the project's date counts.
- Transformation areas (03, 04, 08: the asterisk) follow their target state, from the Metropolitan Plan once it holds
  (pp. 20–21; rule 4, p. 42). Open landscape 14–20 shares one set, aimed at the path network.
- Choice 1 is the default per theme; choices 2 and 3 apply under stated conditions, to a part of a locality (p. 24).
  ÚAP's street hierarchy, typology, widths and protection are not used in the first edition.

**Equipment families** (pp. 12–15; binary: listed in a family = recommended):
- **PRG**, Prague's own: the competition-chosen core (benches, bin, bicycle stand, bollard, railing, stop shelter) in
  cast aluminium, RAL 7021 powder coat, expanded-metal bin skins, thermo-ash slats; plus items made for Prague.
  Streets, squares, parks, exposed places first; not where upkeep is irregular.
- **MOD**, modern market products of the same quality: solid metal (hollow sections only with walls ≥ 3 mm), RAL 7021,
  hardwood or natural composite; no concrete bench feet, WPC or opaque varnish. Exposed places that cannot have PRG.
- **ODO**, durable economical: slats ≥ 4 cm, RAL 7021, black-grey plastic bins allowed, rough timber in near-natural
  places. Less exposed places, suburban landscape, cycle paths, woods; not significant places.
- **ORN**, ornamental: surviving late-19th to mid-20th-century cast or wrought pieces (old-Prague green, about RAL
  6009) and replicas (RAL 7021). Only beside real originals or to replace pieces where it already prevails; never a
  full renewal or a newly furnished place.

**Surface families** (pp. 16–19; details p. 20 follow them: D-KS1, D-KS2, D-KS3, D-BS for both concrete ones, D-PRK):
KS1, the heritage reservation's stone (mostly recycled hand-worked granite, limestone, quartzite; Prague mosaic on
sidewalks, 16C large setts, the "Prague normal", on roads); KS2, compact city and heritage zones (recycled and new stone,
asphalt in places, a wider kerb range than OP1–OP3); KS3, new machine-worked stone of the 21st century; BS-E, concrete
economical (unchamfered blocks ≥ 8 cm in 10 cm modules: 10x10, 10x20, 20x20, 20x30 cm; asphalt; grass pavers); BS-I,
BS-E plus permeable, photovoltaic and recycled surfaces; PARK, hoggin, aggregate and other natural materials.

Families by character (p. 24; details mirror the surfaces with a D- prefix):

| code | character | equipment 1 / 2 / 3 | surfaces 1 / 2 / 3 | conditions for choices 2, 3 (paraphrased) |
|---|---|---|---|---|
| 01 | organic old town, all inside the reservation (PPR) | PRG / ORN | KS1 / KS3 | KS3 on places of metropolitan significance |
| 02/I | blocks before 1920 (street ~18–18.5 m) | PRG / MOD / ORN | KS2 / KS1 / KS3 | KS1 on significant historic places, KS3 on other significant ones |
| 02/II | blocks from 1920 (streets 19–20 m, main 24–25 m) | PRG / MOD | KS2 / KS3 / BS-E | – |
| 03* | hybrid (transformation) | ODO / PRG / MOD | BS-E / KS3 / KS2 | – |
| 04* | heterogeneous | PRG / MOD / ODO | KS2 / BS-E | – |
| 05 | village | PRG / ORN / MOD | KS2 / PARK / BS-E | PARK next to parks; BS-E outside historic village cores |
| 06/I | garden city to 1950 | PRG / ORN / MOD | KS2 / BS-I / BS-E | – |
| 06/II | garden city 1950–90 | ODO / PRG / MOD | BS-E / BS-I / KS2 | BS-I on significant places; KS2 where it adjoins 02, 05, 06/I |
| 06/III | garden city from 1990 | MOD / ODO | BS-E | ODO at the built edge against open landscape |
| 07/I | estates designed before 1990 (panel systems) | ODO / MOD / PRG | BS-E / PARK | MOD off the asphalt; PARK at the edge of open landscape or of 11 |
| 07/II | estates from 1990 (developers) | PRG / MOD | BS-E / KS3 / PARK | PARK at the edge of open landscape or of 11 |
| 08* | production areas | ODO | BS-E | – |
| 09 | amenity areas (hospitals, sport) | PRG / MOD | BS-I / KS2 / BS-E | – |
| 10 | transport corridors | – | BS-E | – |
| 11 / 12 / 13 | city parks / walled parks, cemeteries / park forest | PRG, MOD, ORN / ODO / ODO | PARK | – |
| 14–20 | open landscape | ODO | PARK | – |

**City-wide rules** (p. 42): (1) elements named "Prague" (Prague mosaic, Prague bench) are the default among the
admissible ones; (2) sidewalk kerbs are stone everywhere, in the concrete standards and at tram islands and platform
edges too, except in structures 08 and 10; (3) laid surfaces of tram tracks and stops are always stone, never concrete;
(4) transformation areas follow the target state; (5) lighting, catenary and signal poles and furniture metal are RAL
7021 (black-grey) city-wide, another colour only by a written decision. Surfaces and details are rated per family on a
scale (p. 25; the table's `pouziti`): recommended, conditionally recommended, conditionally admissible, inadmissible, no
statement (the table adds 99, not given).

## 2. The element table (fetched 2026-12-06)

| list | entries | tests | real | public / working group / internal / undetermined | photos |
|---|---|---|---|---|---|
| surfaces | 58 | P087 "TEST" | 57 (P000–P056) | 23 / 1 / 1 / 32 | 45 |
| equipment | 65 | V416, V417 ("Testovaci vybaveni") | 63 | 13 / 17 / 33 / 0 | 38 |
| details | 62 | D027 "TEST"; D016 (code D911, filler text); D011, D012 (codes D105/D106, an unaccented placeholder) | 58 (44 drawn details, 14 products) | 15 / 5 / 11 / 27 | 28 |

- Only P087, V416, V417 and D027 are hidden as internal: D016 is marked public, D011/D012 undetermined. Four real
  entries carry test edits (stray characters in V03MO's and D004-D's names, V24MO's name and description, V17MO's
  description).
- A record has a database `id` (V002, P001, D057) and a code `kod` (V01PR, P001, D001-V). Equipment codes end in the
  family (PR, MO, OR, OD, ODP); detail codes in -V (product) or -D (drawn detail). Each record rates itself per family.
  Equipment by family: MOD 25, PRG 16, ORN 10, ODO 3, UNI 2, none 7.
- **The 2022 booklet's detail codes are not the table's:** booklet D013-V is a kerb OP8 (15x20, 10x25 or 10x20 cm) and
  D055-V–D059-V are grates and the round Prague manhole cover; in the table D013-V is the 392x592 mm grate and D055–D057
  are drainage details. Surface and equipment codes match (V07, V11 renamed). Key on the table's `kod` and its date.

Surfaces by use, the table's recommended and conditionally recommended (`listing_povrchy.json`):

| family | carriageway | sidewalk | tram track |
|---|---|---|---|
| KS1 | 16C granite setts (P001); new Prague normal 16/16–30/16 (P005) where a smooth ride is needed | Prague mosaic split 4/6 (P031), small split setts 8/11 (P028) | P013 new Prague normal; P014 sawn; recycled 16C (P012) not at junctions, crossings, cycle routes |
| KS2 | P001, P005, sawn blasted setts (P006), asphalt (P008, low-noise P009) | cut mosaic 6x6 (P032), P028, half-height setts 16/16–30/8 (P030) | P013; P012, P014, split 18/18/18 (P016) on separate track; asphalt (P017); grass/sedum (P020–P022) |
| KS3 | P005, P006, P008, P009 | 21st-century cut mosaic (P033), P028, P030 | P013, sedum premium (P021); P012, P014, P016, P020, P022 conditionally |
| BS-E | asphalt P008; concrete blocks 12 cm (P011) for heavy loads | concrete blocks 80 mm, 20x20 default (P038, coloured P039), slabs 60x40 (P040), grass blocks (P043) | asphalt P017 (not in curves), vegetation P020–P022, open ballast P027; concrete paving P018 (internal, against rule 3) |
| BS-I | P008, P009, P011 | recycled slabs (P041), permeable blocks (P042), grass strips (P044, P045) | P017, P021 |
| PARK | mastic asphalt (P037) | hoggin (P051), P028, gravel 16/32 (P050) | intensive grass (P020) |

Equipment with numbers (`listing_vybaveni.json`; booklet pp. 44–51), against our models:

| codes | element | numbers | our model |
|---|---|---|---|
| V01PR, V02PR | Prague bench, four- and two-legged, with table | seat 449–450 mm, back 100–105° | UL.1–UL.3, `src/benches.js` |
| V03MO, V04OR, V05OR, V06OD, V07ODP | benches MOD, cast ORN, ODO | seat 430 mm, senior 500 (±10); ODO slats ≥ 40 mm | none |
| V08PR, V09PR, V10PR | Prague bins: 100 L standing, 3x40 L recycling, 50 L hung | skin expanded metal ≥ 2 mm | UK.2, UK.4, UK.5 |
| V11ODP, V14MO–V20MO, V21 | plastic hung 50 L; modern 50–120 L; compressor bin | compressor ≤ 61x61x116 cm | none |
| V23PR, V24MO, V25MO | bicycle stands | ≥ 1 m apart; anchored 60 cm (25 cm on a buried frame) | US.4 |
| V26PR | Prague bollard | 1.10 m, oval 60x100 mm, long axis across the kerb | US.3 |
| V27MO, V28OR, V29MO | bollards modern, cast "P7", flexible | ≤ 80 mm round, 0.8–1.0 m; cast ≤ 90 mm, domed, 3 rings; flexible 0.8 m | none |
| V44PR–V48PR, V49PR, V50PR | Prague shelter, stop pole, obelisk, totem, sign; street and traffic railings | (internal, no data) | P.1–P.12, Z.1–Z.14 |

**Lighting** (all internal, 2022-11-01; the only lamp source here): V51OR a historicist grey cast-iron pole under 6 m
with a hexagonal lantern hatted to throw light down, one lantern or 2–4 arms, RAL 7021, on an anchor set in concrete
(supplier types Eltodo HS 02 and HL 052 "Vyšehrad"); V52OR the same lantern on a cast wall bracket; V53MO a low bollard
light; V54MO a post-top lamp under 6 m without a base (galvanised steel, round or hexagonal shaft, RAL 7021, one- or
two-way head, BEGA named; in unpaved ground a round concrete cap 0–2 cm proud); V55MO under 6 m with a base; V56MO,
V57MO 6–10 m without and with a base; V58MO, V59PR EV-ready bases; V61MO a combined catenary and lighting pole; V62
catenary pole and V64 its bracket arm (no family). No spacing, luminaire shape or dimensions beyond the height classes.
Detail D024-D is a build-out with an EV-ready lamp. (The 2020 EV-ready brief here gives today's base as about
130x40x65 cm on a pole of about 15 cm, both marked uncertain there.)

Other details: tree pits D017-V (the Prague segment grate, 240x160 or 180x130 cm, 10 mm under the paving, slots not
along the walking line), D019-D paved ≥ 10 m², D020-D unpaved ≥ 3 m² (gravel 8/16–16/32), D021-D hoggin ≥ 3 m²; D025-D
driveway crossing: a rectangle or trapezoid of large setts in rows (P005, P001) or small setts (P028), or two sett rows
in mortar instead of a bevelled kerb; a bevel of 1:3 or flatter needs no warning strip.

## 3. Kerbs (`Standard pražských obrub` v1.2; table D001–D012)

| type | section w x h (cm) | laid | length (cm) | lock w x d (cm) | where |
|---|---|---|---|---|---|
| OP1z historic, hand-dressed / OP1 sawn, blasted | 32x24 | lying | 80–160 | 16x3 / none | default of organic and compact city: PPR, heritage zones, block districts; old pieces mostly where built before and just after WW2 |
| OP2z / OP2 | 30x20 (old ones 22) | lying | 80–160 | 15x3 / none | supplementary, rare; repairs of OP1 runs revert to the prevailing section |
| OP3z / OP3 | 25x20 | lying | 80–160 | 13x3 / none | default after WW2: estates of the 1950s–70s, villa quarters, village cores |
| OP4, OP5 (table only) | 20x25, 20x20 | – | 80–120 | – | not for main sidewalk kerbs (booklet pp. 64–65) |
| OP6 | 15x25 | standing | 80–100 | – | secondary edges with an upstand (tree pits, beds), flush kerbs |
| OP7 | 12x25 | standing | 80–100 | – | flush kerbs paving/asphalt, cycle-separator ends |
| park kerb | 10x25 | standing | 80–100 | – | path and vegetation edges |
| split edge stones KS10, KS3 | 11x20, 13x20 | standing | 30–80 | – | village cores, with split setts; lengths make radii |
| historic marble | – | – | – | – | pink Slivenec marble, each piece judged with the heritage office |

All granite or granodiorite; lying sections have a 2x1 cm chamfer, standing 1x1 cm. Table ratings: used OP1z
recommended in KS1, new OP1 in KS3; OP3–OP7 recommended in KS3, conditionally in KS2, admissible in KS1; no statement
in BSE, BSI, PARK (rule 2 still makes them stone). Special pieces, OP1 (OP3 the same with a 25 cm top):
- **Kassel** boarding kerb (bus stops): upstand 20 cm, a lowered one 16 cm, widened by a 15 cm run-up, 100 cm pieces,
  with approach and departure transitions; top lines continuous with the plain kerb.
- **Raised:** OP1 tram boarding edge 32x32; OP3 raised 25x25; OP3 tram boarding edge 25 wide, 35–40 tall.
- **Bevelled 1:3** (driveways): upstand at most 12 cm (OP1), 8 cm (OP3); half-rounded corners with a bevel, same limits.
- **Curves:** corner rounding r 32 cm (OP1) / 25 cm (OP3); 0.5 m corner pieces (outer r 50 cm, inner 18 / 25 cm); 45°
  segments r 68/100 (OP1), 75/100 cm (OP3); curved segments for radii under 25 m (OP1) / 20 m (OP3); cycle-separator end
  r 12.5 cm; OP6 r 50 cm; table D003-D: a build-out's nose in new OP1 at r 50 cm.

**Rules** (pp. 5, 7): granite has been the default since the mid-19th century (rail brought it; it replaced Slivenec
marble); concrete costs about half but lasts much shorter, so it is not cheaper over a life cycle. One section and one
material round a whole block, no steps or teeth in a line. Old locks point the tenon left, seen from road to sidewalk;
old pieces are never cut: a new straight piece meets them with a mortar plug (the table's D004-D still says cut square).
**Upstands:** the standard gives stones, not the visible height of a plain kerb at a carriageway, crossing, driveway or
cycle path (those are in its figures, or in other documents); it gives Kassel 20/16 cm, bevels ≤ 12/8 cm and the
raised tram edge stones. The BSE and KBS sheets label flush kerbs at crossings 0 cm, at most 2 cm only with a tactile
pattern (see `surfaces.md`).

## 4. Gutter grates (sheet D013-V/D016-V; table D013-V–D016-V)

| code | grate (cast iron, D400 = 25 t, ČSN EN 124-2) | slots | inflow | where |
|---|---|---|---|---|
| D013-V_m1 | 392x592 mm, replica of a pre-1914 grate (Josefov, Kampa), fits old frames | across | ≈ 1240 cm² | cycle routes, pedestrian, shared and residential zones; recommended in PPR, zones, KS1–KS3 |
| D013-V_m2 | 392x592 mm, laid since the interwar republic | three rows along | ≈ 1000 cm² | elsewhere; recommended in PPR, zones, KS1–KS3 |
| D016-V_m1 | 405x530 in a 430x530 frame, certified 2023 | across | ≈ 820 cm² | as m1; admissible in PPR, zones, KS |
| D016-V_m2 | 405 (430)x530 mm | along | ≈ 720 cm² | as m2; admissible |
| D014-V, D015-V | square 50x50x16 cm; D015 hinged | across the travel direction | ≈ 910 / 1300 cm²; ribs 3.6 / 3.2 cm; 98 / 68 kg | recommended BSE, BSI, KS2, KS3; KS1 only with heritage consent |

- Heritage care requires rectangular grates in the reservation and the zones, **laid with the long side along the
  kerb** (sheet p. 2). 392x592 is the older and commoner size, 430 (405)x530 the newer.
- Most existing grates have slots along the kerb, which catch bicycle tyres: on cycle routes all are to become the
  across version, the removed ones stored for repairs. Square grates also go slots-across, though water enters worse.
- A road re-levelled resets its inlets with recycled-plastic rings. The documents give no inlet spacing or offset.
- The 2022 booklet (pp. 65–66) also rated a plastic square grate, two- and three-row rectangular ones (two-row only
  where such exist), and the round Prague manhole cover, recommended in all six families (no size); the table dropped them.

## 5. Against what we do

- **Grates turned the wrong way.** `src/streets.js` `buildStreetDetail` draws `gutter_inlet` as a 0.62 x 0.36 m plane
  whose 0.36 m side lies along the record's heading, the nearest carriageway's bearing (`tools/features.py`
  `along_streets`): the long side lies across the street (#914 said so; the decision note's next step 1 waits for
  photos). The sheet settles it for the PPR and the zones: the long side along the kerb. Neither size is ours: 0.592 x
  0.392 or 0.530 x 0.430 rectangular, 0.50 x 0.50 square.
- **Manholes:** a 0.64 m disc; the catalogue's round Prague cover has no size here. No conflict.
- **Kerb height:** `tools/kerbs.py` `KERB` 0.10 m (the measured median), crossings 0.02 m over 4 m with 1:8 ramps
  (`data/truth.json` kerbFacts.crossing, ČSN 73 6110), platforms their measured step within `PLATFORM` 0.08–0.40 m
  (line 17: +0.17 m). The standard has no plain upstand to set against 0.10 m; a 20–24 cm stone fits it. Not modelled:
  the 1:3 driveway bevel (≤ 0.12 / 0.08 m) and Kassel 0.20 m at bus-only stops.
- **Kerb drawing:** `src/groundDraw.js` draws a kerb's side only (`KERB_SIDE` #8e8a82); its top is the sidewalk's. The
  standard's top is a 0.32 m (OP1) or 0.25 m (OP3) granite band, one width round a block.
- **Furniture:** our IPR models (P.x, UL.x, UK.x, US.3, US.4, Z.x from *Nový městský mobiliář*) are the PRG family; MOD,
  ODO and ORN have none, and #889's placement chooses by footprint, not by family.
- **Lamps:** `src/features.js` `PLACEHOLDER` stands `light_on_pole` 9 m, `decorative_light_on_pole` 5 m: the
  catalogue's 6–10 m and under 6 m classes. No models; 160,907 archive lamps carry no type (#1089).
- **Pole colour:** `src/catenary.js` poles 0x4b5a4f, `src/models.js` `signOnPole` 0x6a6a6a; rule 5 says RAL 7021 for
  new and renewed lighting, catenary and signal poles.
- **Track and ground surfaces:** `tools/track_styles.py` has embedded (asphalt), panels, grass, ballast, no setts
  (#574); the ground's materials go by surface class (`src/groundDraw.js`), not by family. Nothing reads a locality.

## 6. Proposals

1. Draw the gutter inlet with its long side along the heading, at 0.592 x 0.392 m. lane:world, #14
2. Give inlets a `variant` by place: rectangular in the PPR, zones and KS localities, square 0.50 m elsewhere. lane:world, #14
3. Draw a kerb's top as its own granite band, 0.32 m in 01/02/04 and the PPR and zones, 0.25 m elsewhere. lane:assets, new (#734's list)
4. Measure IPR's step at driveways (OSM service ways meeting a kerb); if a bevel shows, lower them to ≤ 0.12 m at 1:3. lane:world, new (#732's list)
5. Draw a tram platform's edge as the boarding stone (OP1 32x32, OP3 25x35–40) and hold the measured steps against it. lane:world, #1058
6. Use the table's tram surfaces as the prior of the setts style: setts in KS localities, asphalt in BS, never in tight curves. lane:world, #574
7. Choose lamp models by archive code and street class: 606570 cast lantern, 606561 wall lantern, 606560 post-top. lane:assets, #1089
8. Check the maintainer's photos for RAL 7021 poles, then colour catenary, sign and lamp poles by it. lane:assets, new (#734's list)
9. Store the catalogue code with each furniture model (P.x V44PR, UL.x V01PR/V02PR, UK.x V08–V10PR, US.3 V26PR, US.4 V23PR, Z.x V49/V50PR). lane:assets, #889
10. Turn OSM bollards with the Prague oval's long axis across the nearest kerb. lane:assets, #889
11. Texture sidewalks by family once a locality is known: mosaic 4/6, cut mosaic 6x6, concrete 20x20, hoggin. lane:assets, new (#734's list)
12. Fetch the ÚAP localities (structure, age class) and the PPR and zone boundaries into a snapshot. lane:world, new (#732's list)
13. Hold the p. 24 table as one rule table in a tool, read by the inlets, kerbs and furniture. lane:world, new (#1095 Done when 4)

## 7. For newly built areas

The idea (the user, #1095): where the survey (archive points 2024-06-30, ZPS by district) does not yet show a newly
built street, draw it as the catalogue says it should be built. Concretely:

**Input, per place** (each logged as a heuristic in the F8 overlay, `source: rule:catalogue`):
1. *The locality code* (24 characters): the ÚAP 2020 locality polygon (IPR; whether its open data hold structure and
   age class is to be checked); for transformation areas the Metropolitan Plan's target locality. A maintainer's fact
   in `data/truth.json` overrides.
2. *Fallback* where no polygon answers: PPR polygon → 01; OSM `landuse=industrial`, `railway` → 08, motorway and rail
   corridors → 10; `leisure=park` → 11, `landuse=cemetery` or a walled garden → 12, forest inside the city → 13, farmland
   outside → 14–20; hospitals, campuses, sports grounds → 09; housing by form and age (IPR LOD2 footprints, OSM
   `building=*`, `start_date`): closed perimeter blocks → 02 (02/II has no upper date, so new blocks take it),
   detached houses → 06/III after 1990, free-standing blocks → 07/II after 1990, brownfield mixes → 03 or 04 at target.
3. *Conditions*: significant place (OSM `place=square`, `highway=pedestrian`), next to a park or open landscape (distance
   to 11 or 14–20), adjoining 02/05/06/I, heritage zone, cycle route (OSM), bus-only or tram stop (GTFS).

**Output** (choice 1 unless a condition holds; families from p. 24, elements from §2–4):

| element | stone families (KS1–KS3) | concrete families (BS-E, BS-I) | PARK |
|---|---|---|---|
| carriageway | asphalt P008/P009; setts P005/P006 on shared spaces and cycle-route roads; KS1 setts P001 | asphalt P008; blocks P011 for heavy loads | mastic asphalt P037 |
| sidewalk | mosaic P031 (KS1), P032 (KS2), P033 (KS3), half setts P030 | concrete 20x20x8 P038 (BS-I: P041, P042) | hoggin P051 |
| driveway | D025-D setts in rows, 1:3 bevel ≤ 0.12 / 0.08 m | the same, granite kerb | – |
| kerb (our mapping of the standard's descriptions) | granite OP1 32 cm in 01, 02, 04; OP3 25 cm in 05–07, 03, 09; KS10/KS3 edge stones in village cores; 0.10 m upstand, 0.02 at crossings, 0.20 Kassel at bus stops | granite OP3 (concrete only in 08, 10) | park kerb 10x25 |
| gutter inlet | rectangular 392x592, long side along the kerb, slots across on cycle routes | square 500x500, slots across | – |
| tram track | setts P013 | asphalt P017 (not in curves), grass or sedum on separate track | grass P020 |

- *Furniture* by the equipment family of choice 1: PRG → our IPR models (P.x, UL.x, UK.x, US.3, US.4, Z.x); MOD and
  ODO → plain market-style models in RAL 7021, still to make; ORN never in a newly furnished place.
- *Lamps*: the documents tie no lamp to a character. A MOD post-top lamp in RAL 7021, 6–10 m on main streets and
  under 6 m on residential streets, footways and parks; an EV-ready lamp at parking build-outs (D024-D).
- *Tree pits*: the D017-V grate (2.4 x 1.6 m) in paved places, an unpaved pit of at least 3 m² (D020-D) elsewhere.

**What the documents do not give**, to be measured per locality code where the survey exists and applied where it does
not: sidewalk widths, kerb upstand by code (0.10 m is two lines' median), inlet spacing along a kerb, lamp spacing and
height by street class (#1089's step 3), bench, bin and tree spacing. Measured per code on surveyed localities, these
are calibrated against an independent source before they hold (AGENTS.md). The catalogue is advisory, and private
builders use it by contract only when the space passes to the city (p. 8): the drawn result is checked against the
2026 orthophoto and photos at a few new places (a 07/II estate, a 03 brownfield) before it runs city-wide.

**Where it would live:** the rule table and the fallback in one tool (proposal 13), its locality input a snapshot source
(proposal 12, DATA.md), its readers `tools/features.py` (inlets, furniture, lamps as `rule:placement`-like records),
`tools/kerbs.py` (kerb type and width), `tools/track_styles.py` (the track prior) and the ground's materials. The places
to try it are those #1089's step 2 finds: streets newer than June 2024.
