# IPR's open data, entry by entry (December 2026, #63)

What each of the 234 entries of Prague's Geoportál holds, whether the build uses it, and which layers nobody had
noticed. Asked for by the maintainer on 2026-12-23.

**How it was read.** The catalogue is IPR's open-data site (`opendata.geoportalpraha.cz`, 230 entries, all of them
listed) and the four sets of the regional technical map on the Geoportál's download page. On 22 and 23 December 2026
each entry's description was read and each map layer was asked for its record count, fields, coded values and last
edit; 217 layers answered, the rest are pictures, rasters and 3D scenes. Layers that looked useful were then sampled
at 50 even points of our track network (records within 60 m) or compared with what we build. Nothing entered the
store.

**Licence.** All 234 entries are CC BY. A layer that is taken up has to join the attribution in the README and the
game.

**The verdicts.**

| | Entries | Meaning |
|---|---:|---|
| **used** | 20 | the build reads it; the last column says for what |
| held | 7 | in `raw/`, no reader yet |
| known | 20 | assessed in an earlier note or listed on #732, not in the build |
| **new** | 23 | not noted anywhere before, and of some use |
| – | 164 | nothing for the game, or a poorer copy of what we have; the last column says why, or is empty when the content says it |

"Changed" is the day the layer's data was last edited on the server. For many layers this is the day of an upload
(2026-01-20), not the age of the content.

## What is new and useful

The most useful first. Each is a proposal; nothing is built.

1. **Cycle and bus lanes from the city's cycle map** (`DOP_CUR_DOP_CYKLOTRASY_L`, edited 11 December 2026). Its lines
   say what kind of street space a route uses, mostly each side of the street by itself, drawn about where the lane
   is. The street division (#556) takes cycle and bus lanes from OSM only. Along the streets we model:

   | On the map | Length | We have such a strip | OSM has a tag |
   |---|---:|---:|---:|
   | painted cycle lane (`cyklopruh`) | 76.5 km | 52 % | 92 % |
   | protective lane (`ochranný cyklopruh`) | 95.9 km | 26 % | 52 % |
   | bus lane (`buspruh`) | 35.7 km | 78 % | not compared |

   (12 to 31 % of each length lies beside no street of ours and is left out of the shares.) So the map adds protective
   lanes OSM does not know, and shows that our division loses painted lanes OSM does have. Along 28.5 km of painted
   and 56.8 km of protective lanes we have no cycle strip within 14 m. At 16 such places picked at random the 2026
   orthophoto shows the paint at 12; at 4 it was not there or could not be seen. So the map is a list of places to
   look at and a second vote, not a replacement. It also has contraflow cycling (81.0 km) and bicycle symbols in a
   lane (47.6 km). The meaning of its field `realizace` (0 or 1) is not explained.
2. **Measured spot heights on the ground** (set 1 of the regional map, the package the build does not read). Our 20
   districts have 504,292 points "height on the terrain"; 211,982 of them lie over 1 m from any line we read, inside
   roads, sidewalks and squares, where our surface is only interpolated. So they check the built ground independently:
   the roads are typically 3.5 cm off them, the sidewalks 5.2 cm, and 555 places on street surfaces are over 20 cm
   off. The results and the places: [spot-heights-2026-12.md](spot-heights-2026-12.md).
3. **What grows beside the track** (`OPK_CUR_OPK_SMZ_VP_P`, 212,480 areas). Lawn, shrub group, hedge, flower bed,
   meadow. At 39 of the 50 sample points something is recorded within 60 m: lawns at 33, shrub groups at 23, hedges at
   3, beds at about 3 each. The register was on #732 for bare parks only. It could dress the survey's plain "green"
   areas (#14).
4. **Tree pits** (`OPK_CUR_OPK_SMZ_TP_P`, 12,214 of its 46,892 areas): the outline of each, typically 3.3 m²; 713 say
   "cast-iron grate". 2,842 lie within 25 m of a track. The survey has few of them: in Praha 1 it has a green area or
   a pit at 24 of the register's 137 by the tracks; the others are not in the ground we draw.
5. **What covers a public space** (`URK_CUR_URK_SS_VERPRISPROST_P`, field `forma`): bridge 1,754, footbridge 1,026,
   culvert 520, arcade 367, underpass 345, passage 260. A list of where one space lies over another, made apart from
   the survey: a cross-check for its levels, for decks and underpasses, and the first list of arcades, which our tools
   do not know.
6. **Where the survey is complete** (set 4 of the regional map in JVF, 0.15 MB a district). It outlines the areas the
   keeper declares surveyed in full, by level. All 364.6 km of our track lie in such areas. So by the survey's own
   word a kerb, wall or post it lacks beside a track is not there, or is newer than the survey.
7. **True outlines of cabinets and shafts** (`DTMP_CUR_TMISZNAK_L`, 54,247 outlines in 3D). They give a cabinet's
   size, facing and height, where the point layer gives only a place. But only the larger ones have an outline: in
   three 500 m squares, 11 of 272 power cabinets had one within 1 m. Power cabinets there measure from 0.42 x 0.45 m
   to 0.51 x 1.93 m, telecom boxes about 0.95 x 1.25 m. Good for typical sizes, not for every cabinet.
8. **Lines of planned tram tracks** (`MPP_CUR_MPP_600_DI_TRASY_L`): 64 lines of 50 named projects, 72.6 km planned or
   being built and 25.7 km of land reserve, among them Vypich–Motol, Václavské náměstí–Vinohradská, Podbaba–Suchdol,
   Kobylisy–Bohnice, Budějovická–Dvorce, Olšanská–Jarov and Dědinská–Terminál 3. They are not schematic, as this note
   first said: on lines in service the axis lies 0.11 m (median) from the middle of our surveyed track pairs, and on
   four of the five lines being built 0.2–0.8 m from the middle of OSM's tracks. One axis stands for a double track.
   There are no stops, switches or heights. Ask for them in WGS 84: the server's S-JTSK output is about 10 m off.
   **Stops** come from OSM's planned stops and platforms and from ROPID's published maps. Each stop being built, the
   sources and what could be drawn of the later plans: [planned-tracks-2026-12.md](planned-tracks-2026-12.md) (#1499).
9. **Schools with their number of pupils** (`FSV_CUR_OV_SKOLSTVI_B`, 1,493): the morning peak by stop, for the
   passengers (#40).

Smaller finds: licensed stalls and restaurant gardens with size and opening hours (1,823 points, at 7 of 50 sample
points); building sites in the land-use layer (629), which explain a ground that no longer fits; the fixed flood walls
(100 lines) as a check of the embankments; the Vltava as one surface without gaps under the bridges; 254 named
viewpoints with the direction of view; stalls for disabled drivers with measured sizes (2,192).

**A correction for our own notes.** The bridges we use (Mosty 3D) carry the label "photogrammetry 2001–2008" in
`docs/knowledge.md` and `tools/sources.py`. IPR's scene of the 2020 release has the same 672 bridges and the same
height range (169.389 to 395.551 m), and IPR's page says the model was made 2001–2008 and updated in 2020. Ours is the
2020 release.

## The whole catalogue

### 1. The technical maps

The regional DTM is the survey the build stands on. The archive is the city's own technical map up to 30 June 2024, no
longer updated (its descriptions say so).

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| DTM kraje: ZPS sada 1 |  |  | points (`ZPS_PB`) in 3D with number, height label and accuracy; Praha 1: 280,258 detail points, every one a corner of a line of set 3, **39,919 spot heights on the ground** and 181 control points | **new** | spot heights inside roads and sidewalks, where the lines have none: an independent check of the built ground; see [above](#what-is-new-and-useful) |
| DTM kraje: ZPS sada 2 |  |  | areas (`ZPS_OPL`): roads, sidewalks, tram areas, green, buildings, walls, water; level, accuracy; no use, material or height of a building | **used** | the streets, sidewalks, platforms, decks, walls and green of the ground: 20 of 57 districts (`raw/dtm/`) |
| DTM kraje: ZPS sada 3 |  |  | lines and points (`ZPS_KR`) in 3D: kerbs, area outlines, fences, walls, posts | **used** | every height of the areas above, kerbs, railings, walls, posts; the same 20 districts |
| DTM kraje: ZPS sada 4 |  |  | (`ZPS_DOP`) in GPKG, DGN and SHP: sets 1 to 3 in one file. In JVF: the accompanying records only: **areas where the survey is complete**, by level, and the latest changes handed in, with their dates and job names, without outlines | **new** | a place with no record is a place with nothing there, not a gap in the survey: all 364.6 km of our track lie in complete areas |
| Archivní DTM Prahy - inženýrské sítě - povrchové znaky zobrazené symbolem<br>`DTMP_CUR_TMISZNAK_B` | 1,387,674 points | 2026-01-20 | network objects on the surface as points: covers, lamps, poles, signals, stop signs, cabinets, with a kind | **used** | furniture, signs, lamps, signals, covers (`raw/dtmpoints/`); kinds not placed yet are in [street-objects.md](street-objects.md) |
| Archivní DTM Prahy - inženýrské sítě - autorizovaná data správců - povrchové znaky zobrazené symbolem<br>`DTMP_CUR_TMISZNAK_ADS_B` | 651,900 points | 2026-01-20 | the same from the networks' owners | **used** | stop signs, lamps; the second half of the layer above |
| Archivní DTM Prahy - inženýrské sítě - povrchové znaky zaměřené obvodem<br>`DTMP_CUR_TMISZNAK_L` | 54,247 lines | 2026-01-20 | the **true outline** of larger objects, in 3D: power cabinets 25,514 lines, sewer 8,685, gas 5,678, collectors 3,356, heat 2,985, telecom and phone boxes 2,962, water 2,909 | **new** | size, facing and height of the larger cabinets and shafts; see [above](#what-is-new-and-useful) |
| Archivní DTM Prahy - inženýrské sítě - průběh | 2,521,399 lines | 2026-01-20 | underground and overhead network lines with kind and owner, in 3D | – | underground; overhead wires are few (low voltage 1,401 lines, lighting 1,340, telephone 2,336) |
| Archivní DTM Prahy - inženýrské sítě - autorizovaná data správců - průběh | 2,359,066 lines | 2026-01-20 | the same from the owners, 2D | – | as above |

### 2. Terrain, 3D models and pictures

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Digitální model terénu - rastr |  |  | bare ground, 1 m raster, from lidar of about 40 points/m² (the page's text) | **used** | the ground everywhere the survey has none, and the check on the survey's heights (`raw/ipr-dtm/`) |
| Model terénu 3D / Elevation model |  |  | a web scene of the same model | **used** | the same data |
| Digitální model povrchu - 1m |  |  | surface with houses, bridges and trees, from the spring flight's photos | **used** | bridge decks without surveyed heights, landmarks, corridors (`raw/ipr-dsm/`) |
| Vrstevnice 1 m | 176,056 lines | 2026-01-20 | contours of the 2023 terrain model | – | drawn from the raster we read |
| Vrstevnice 2 m | 87,221 lines | 2026-01-20 | the same, 2 m | – | as above |
| Vrstevnice 5 m | 35,482 lines | 2026-01-20 | the same, 5 m | – | as above |
| Budovy 3D / Buildings 3D model |  |  | LOD2 buildings (roof shapes), 230,058, release 2020 | **used** | all buildings (`raw/geoportal/`) |
| Mosty 3D / Bridges 3D model |  |  | 672 bridges as coarse solids | **used** | bridge bodies. Looks like the 2020 release, not "2001–2008"; see [above](#what-is-new-and-useful) |
| Výška obvodových linií střech<br>`URK_CUR_URK_VYSKYRIMS_L` | 1,512,180 lines | 2026-01-20 | roof edges in 3D, computed from the buildings model; no fields | known | storey heights for #55 come better from the map service's copy, which has attributes |
| Absolutní výšky budov |  |  | raster: roof heights above sea level, in classes | – | computed from the buildings model |
| Relativní výšky budov |  |  | raster: building heights over the ground, in classes | – | as above |
| Nadmořské výšky terén a budovy |  |  | raster: ground and roofs together, in classes | – | as above |
| Texturovaný 3D mesh<br>`D3M_CUR_MESHMTDT` | 1 areas | 2026-11-12 | one record: the extent. The textured mesh itself (summer 2023, about 5 cm texture) is a separate scene service | known | decks and a look at any place in 3D ([geodata note](prague-geodata-2026-12.md), G1) |
| Ortofotomapa Prahy - poslední snímkování - mimovegetační |  |  | leaf-off aerial photo, 7 cm, 7–8 April 2026 | **used** | road paint, lanes, review pictures |
| Ortofotomapa Prahy - poslední snímkování (pixel 10 cm) |  |  | summer aerial photo, 10 cm, 12–13 August 2026 | **used** | a second look for road paint (`tools/lane_marks.py`) |
| Ortofotomapa Prahy - poslední snímkování - infračervená (pixel 10 cm) |  |  | the same flight in infrared | **new** | could tell living green from paint and artificial turf, grassed track from gravel; not tried |
| Základní mapa 1: 25 000 - rastr barevný |  |  | a finished map picture | – | the game draws its own map |
| Základní mapa černobílá WGS |  |  | a web map put together from other maps | – | as above |
| Klad mapových listů 1:500 | 15,646 areas | 2026-01-20 | map sheet outlines | – | sheet numbers |
| Klad mapových listů 1:1000 | 2,112 areas | 2026-01-20 | the same | – | as above |
| Klad mapových listů 1:2000 | 547 areas | 2026-01-20 | the same | – | as above |
| Klad mapových listů 1:5000 | 609 areas | 2026-01-20 | the same | – | as above |
| Klad mapových listů 1:10000 | 16 areas | 2026-01-20 | the same | – | as above |
| Klad mapových listů 1:50000 | 9 areas | 2026-01-20 | the same | – | as above |

### 3. Streets, parking and transport

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Uliční úseky TSK včetně zatřídění komunikací<br>`DOP_CUR_DOP_TSK_ULICUSPAKOM_L` | 51,361 lines | 2026-12-02 | street sections with road class (motorway, class I–III, local class I–IV) | **used** | the street division (`tools/carriageway.py`) |
| Úseky parkování v zónách placeného stání<br>`DOP_CUR_DOP_ZPS_USEKY_P` | 16,927 areas | 2026-12-18 | a polygon per stretch of kerb with tariff and stall count | **used** | parking strips of the street division |
| Vyhrazené stání pro zásobování<br>`DOP_CUR_DOP_ZPS_ZAS_P` | 1,148 areas | 2026-12-18 | loading bays | **used** | as above |
| Vyhrazené stání speciální<br>`DOP_CUR_DOP_ZPS_SPEC_P` | 1,126 areas | 2026-12-18 | reserved stalls (police, embassies) | **used** | as above |
| Vyhrazená stání pro invalidy - sdružená<br>`DOP_CUR_DOP_ZPS_ZTP_SDR_P` | 1,472 areas | 2026-12-18 | shared stalls for disabled drivers | **used** | as above |
| Vyhrazené stání pro invalidy s registrační značkou<br>`DOP_CUR_DOP_ZPS_ZTP_RZ_P` | 2,032 areas | 2026-12-18 | stalls for one car | **used** | as above |
| Zákaz stání<br>`DOP_CUR_DOP_ZPS_ZM_P` | 13,190 areas | 2026-12-18 | no-stopping areas: driveways, bin bays | held | in `raw/ipr-layers/`, no reader yet |
| Zóny placeného stání vymezené tarifem | 5,577 areas | 2026-12-18 | the paid sections with the tariff written out and stall count | – | the sections above suffice |
| Zóny parkování města | 26 areas | 2026-03-06 | zoning for building rules | – | planning |
| Zóny parkování města 2016 | 63 areas | 2026-03-13 | the older zoning | – | planning |
| Vyhrazená parkovací stání pro držitele průkazu ZTP/P bez vazby na registrační značku vozidla<br>`DOP_CUR_DOP_TSK_STANI_ZTP_B` | 2,192 points | 2026-01-20 | stalls for disabled drivers as points with length, width, slopes, surface and direction; 56 perpendicular | **new** | measured stall sizes to check the parking rule against; few near tracks (2 of 50 sample points) |
| Parkovací automaty<br>`DOP_CUR_DOP_ZPS_PARKOMATY_B` | 1,322 points | 2026-12-18 | parking machines | known | [street-objects.md](street-objects.md) |
| Záchytná parkoviště PR | 28 points | 2026-01-20 | P+R car parks with capacity | – | 28 points |
| Cyklistické trasy<br>`DOP_CUR_DOP_CYKLOTRASY_L` | 6,399 lines | 2026-12-11 | cycle routes **with the kind of street space**: painted lane 284, protective lane 407, contraflow 419, bicycle symbols in the lane 323, **bus lane 135**, shared paths 690 | **new** | a second source for cycle and bus lanes; see [above](#what-is-new-and-useful) |
| Cyklistická doprava - značky<br>`DOP_CUR_DOP_CYKLOZNACKY_B` | 1,929 points | 2026-01-20 | points: photo spots 1,161, bicycle racks 452, signposts 47, narrow or steep places | known | racks, beside OSM's |
| Generel cyklistických tras hl. m. Prahy | 3,224 lines | 2026-01-20 | the planned cycle network | – | planning |
| Pěší trasy<br>`DOP_CUR_DOP_PESITRASY_L` | 101,941 lines | 2026-12-07 | walking network: sidewalks 95,024, trodden paths 3,456, unpaved 1,946, over- and underpasses 666, passages 310, with walking minutes | known | on #732 for the footway network (#683) |
| Pražská integrovaná doprava - linky (aktuální stav) | 819 lines | 2026-08-20 | the course of each PID line: bus 690, train 81, tram 35, metro 3, ferry 5, trolleybus 5; dated 20 August 2026 | – | the timetable we hold has newer courses |
| Pražská integrovaná doprava - vstupy do metra<br>`DOP_CUR_DOP_PID_VSTUPY_B` | 341 points | 2026-07-14 | metro entrances: name, label, stairs, escalators, lifts | known | on #732 |
| Pražská integrovaná doprava - tarifní pásma | 14 areas | 2026-01-20 | tariff zone outlines | – |  |
| Letní údržba komunikací TSK<br>`DOP_CUR_DOP_TSK_LU_TERMINY_P` | 6,402 areas | 2026-07-15 | street cleaning blocks with this year's dates | **new** | days when a street has no parked cars; an idea only |
| Zimní údržba komunikací TSK<br>`DOP_CUR_DOP_TSK_ZIMNIUDRZBA_L` | 35,128 lines | 2026-12-02 | street sections by their order of clearing | **new** | which streets stay white longest, should winter be simulated |

### 4. Street objects, green and water

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Sdílená data o zeleni - vegetační prvky - body<br>`OPK_CUR_OPK_SMZ_VP_B` | 358,127 points | 2026-12-04 | trees and single shrubs with their keeper; most without species | **used** | the trees |
| Stromořadí<br>`URK_CUR_URK_SS_STROMORADI_L` | 8,051 lines | 2026-10-02 | tree rows as lines, no fields | **used** | tree rows |
| Sdílená data o zeleni - vegetační prvky - plocha<br>`OPK_CUR_OPK_SMZ_VP_P` | 212,480 areas | 2026-12-04 | **what grows where**: lawns 118,948, shrub groups 49,666, tree groups 9,678, hedges 8,644, shrubs 6,790, flower beds 9,780, meadows 4,716 | **new** | shrubs, hedges and flower beds beside the track; see [above](#what-is-new-and-useful) |
| Sdílená data o zeleni - vegetační prvky - linie<br>`OPK_CUR_OPK_SMZ_VP_L` | 755 lines | 2026-12-04 | hedges 718 and rows 37 as lines; three keepers | **new** | a small addition to the areas; none at the 50 sample points |
| Sdílená data o zeleni - technické prvky - plochy<br>`OPK_CUR_OPK_SMZ_TP_P` | 46,892 areas | 2026-12-04 | **tree pits 12,214**, paths 17,914, sidewalks 5,743, stairs 2,569, paved areas; surface where stated: asphalt 5,857, concrete paving 5,235, paving 3,744, cast-iron grates 713 | **new** | tree pits: 2,842 within 25 m of a track; park paths and their surface; see [above](#what-is-new-and-useful) |
| Sdílená data o zeleni - technické prvky - linie<br>`OPK_CUR_OPK_SMZ_TP_L` | 1,800 lines | 2026-12-04 | fences 691, retaining walls 97, railings 21, with material | **new** | a material for fences; few |
| Sdílená data o zeleni - technické prvky - body<br>`OPK_CUR_OPK_SMZ_TP_B` | 33,817 points | 2026-12-04 | objects in maintained green: "other artwork" 22,341, sculptures 75, no bench | known | too vague to draw ([geodata note](prague-geodata-2026-12.md), G4) |
| Sdílená data o zeleni - základní plochy zeleně | 21,112 areas | 2026-12-04 | maintained green by function (roadside 6,106, estates 1,350, parks 530) | – | the areas above say more |
| Sdílená data o zeleni - plochy správy | 255,626 areas | 2026-12-04 | who keeps which plot | – | tells which districts take part |
| Liniové překážky prostupnosti<br>`URK_CUR_URK_SS_PREKPROST_L` | 54,631 lines | 2026-07-09 | fences 52,053, noise walls 520, banks 217, other barriers 1,841 | held | in `raw/ipr-layers/`, no reader yet (#14) |
| Plošné překážky prostupnosti | 3,540 areas | 2026-07-09 | impassable areas, no fields | – | the survey's areas say more |
| Protihlukové bariéry<br>`HM_CUR_HM_HLUKOCHR_BARIERY_L` | 731 lines | 2026-01-20 | noise walls with height and place | held | in `raw/ipr-layers/`, no reader yet (#14) |
| Protihlukové valy | 61 areas | 2026-01-20 | noise banks with height | – | in the terrain model already |
| Opěrné zdi<br>`HM_CUR_HM_HLUKOCHR_OPERNEZDI_L` | 111 lines | 2026-01-20 | retaining walls with height | **used** | walls of the ground and the scenery |
| Protipovodňová ochrana<br>`TIV_CUR_TIV_VDS_PPO_L` | 243 lines | 2026-01-20 | flood walls: mobile 143, fixed 100 | **new** | the fixed walls on the embankments, a cross-check of the survey's walls |
| Protipovodňová ochrana ( pytle s pískem ) | 18 lines | 2026-01-20 | where sandbags would go | – |  |
| Stanoviště tříděného odpadu<br>`ZPK_CUR_ZPK_O_KONT_TOSTAN_B` | 5,813 points | 2026-01-20 | recycling stations, public or residents' | known | [street-objects.md](street-objects.md) |
| Stanoviště tříděného odpadu - položky<br>`ZPK_CUR_ZPK_O_KONT_TOITEM_B` | 23,455 points | 2026-01-20 | their containers: waste kind, type, number | known | as above |
| Velkoobjemové kontejnery | 67,084 points | 2026-01-20 | skip placements by day, 2017 to 2021 | – | old schedule |
| Veřejné toalety<br>`FSV_CUR_FSV_VEREJNAWC_B` | 458 points | 2026-03-18 | public toilets with their kind | known | [street-objects.md](street-objects.md) |
| Oázy chladu - pítka<br>`AGD_CUR_AGD_OCH_PITKA_B` | 320 points | 2026-08-04 | drinking fountains | known | as above |
| Oázy chladu - pumpy<br>`AGD_CUR_AGD_OCH_PUMPY_B` | 94 points | 2026-07-31 | street hand pumps | known | as above |
| Oázy chladu - kašny, fontány<br>`AGD_CUR_AGD_OCH_FONTANY_B` | 297 points | 2026-08-31 | fountains by kind | known | as above |
| Oázy chladu - mlžítka<br>`AGD_CUR_AGD_OCH_MLZITKA_B` | 52 points | 2026-07-31 | misting points, May to September | known | as above |
| Oázy chladu - studánky, prameny | 213 points | 2026-07-31 | springs | – | in woods and parks |
| Oázy chladu - místa ke koupání | 51 points | 2026-07-31 | bathing places | – |  |
| Oázy chladu - vodní plochy a toky<br>`AGD_CUR_AGD_OCH_VODNIPLOCHYTOKY_P` | 3,524 areas | 2026-10-05 | water areas in 3D with name and kind | **new** | outline of rivers and ponds with a height, to check the water we draw |
| Voda spojitá<br>`URK_CUR_URK_SS_VODASPOJITA_P` | 1,200 areas | 2026-10-05 | water joined into one surface under bridges, no fields | **new** | the Vltava without gaps at the bridges |
| Tržní řád<br>`AGD_CUR_AGD_TRZNIRAD_B` | 1,823 points | 2026-02-20 | licensed selling places: market spots 628, markets 439, goods 358, **restaurant gardens 234**, with size, hours and months | **new** | stalls and gardens with opening times; a point and an address each; at 7 of 50 sample points |
| Pietní místa a válečné hroby | 5,931 points | 2025-09-12 | memorials and war graves, no fields in the open copy | – | OSM's 3,449 have names |
| Veřejná hřiště<br>`FSV_CUR_RV_VYBAVENOSTVPP_B` | 1,772 points | 2026-09-01 | playgrounds, no equipment | known | [street-objects.md](street-objects.md) |
| Vstupy - body | 9,027 points | 2026-07-09 | gates of parks, hospitals, cemeteries and closed estates, no fields in the open copy | – | not entrances of houses |
| Uzavřené rezidenční areály - body | 58 points | 2025-09-12 | closed estates | – |  |

### 5. Buildings and land use

Most of these were assessed for the facades (#55) and the places' character (#1097) in
[prague-building-attributes.md](prague-building-attributes.md).

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Podlažnosti<br>`URK_CUR_URK_SS_PODLAZNOST_P` | 178,775 areas | 2026-07-09 | storeys, setback storeys and roof kind per building | held | in `raw/ipr-layers/`, for #55 |
| Stáří zástavby<br>`URK_CUR_URK_STARIZASTAVBY_P` | 136,675 areas | 2026-01-20 | period per building, twelve to 2020 | held | as above |
| Vývoj zástavby v Praze v letech 1840 - 2010<br>`URK_CUR_URK_VYVOJZASTAVBY_P` | 14,420 areas | 2026-01-20 | built-up area at seven years | held | for #1097 |
| Stavové lokality<br>`URK_CUR_URK_LOKALITYSTAV_P` | 765 areas | 2026-08-07 | localities with structure, use, stability | held | for #1097 |
| Partery<br>`URK_CUR_URK_SS_PARTERY_B` | 18,108 points | 2026-01-20 | ground-floor premises: on a street 17,405, in a yard 418, kiosks 123, in passages 126; ground floor or basement | known | where shop windows go (#55); at 26 of 50 sample points |
| Současný stav využití území<br>`URK_CUR_URK_SS_VYUZITIZAKL_P` | 179,877 areas | 2026-09-30 | present use of every plot, 128 codes, among them building sites (629) and railway land (725) | known | use of a building for #55. New: the building sites explain a ground that no longer fits |
| Veřejně přístupná prostranství<br>`URK_CUR_URK_SS_VERPRISPROST_P` | 60,610 areas | 2026-07-09 | public space by access and kind, **with what covers it**: bridge 1,754, footbridge 1,026, culvert 520, arcade 367, underpass 345, passage 260, arcade hall 99, tunnel 72 | **new** | a check of our levels: where one space lies over another; see [above](#what-is-new-and-useful) |
| Bloky | 7,538 areas | 2026-01-20 | city blocks with area and built-up share | – | from the streets |
| Náměstí, návsi, prostranství | 402 areas | 2026-01-20 | squares, no names in the open copy | – |  |
| Urbanistická síť | 26,214 lines | 2025-09-12 | the street network as lines, no fields | – | OSM's roads say more |
| Parky (ÚAP) | 1,064 areas | 2026-10-13 | parks with name, rank, access | – | names; OSM has them |
| Databáze významných staveb a míst<br>`URK_CUR_URK_VYZNSTAVBYMISTA_B` | 781 points | 2026-04-24 | 781 notable buildings with name, style, address, some with year | known | #55: a landmark is not given a generic facade |
| Cenné poválečné obytné soubory<br>`URK_CUR_URK_CENNEURBSOUB_P` | 19 areas | 2026-01-20 | 19 valued post-war estates | known | #55 |
| Významné stavební dominanty<br>`URK_CUR_URK_STAVDOMINANTY_B` | 432 points | 2025-09-12 | 432 landmark points, no fields | **new** | which buildings should be seen from far away |
| Budovy ve vlastnictví hl. m. Prahy - evidence MHMP | 2,292 areas | 2026-01-20 | the city's buildings: name, manager | – | ownership |
| Parcely ve vlastnictví hl. m. Prahy - evidence MHMP | 53,883 areas | 2026-01-20 | the city's plots | – | ownership |
| Cenová mapa Hl. m. Prahy - plochy | 9,282 areas | 2026-01-20 | land prices | – |  |
| Plochy potenciálu recyklace území | 391 areas | 2026-01-20 | brownfields | – | planning |

### 6. Facilities

Addresses of institutions. They could weight where passengers go by the hour (#40); no other use.

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Školská zařízení<br>`FSV_CUR_OV_SKOLSTVI_B` | 1,493 points | 2026-09-01 | schools with kind, address, **capacity and number of pupils** | **new** | the morning peak: pupils per stop (#40) |
| Vysoké školy<br>`FSV_CUR_OV_SKOLYVS_B` | 289 points | 2026-01-20 | university buildings: kind, halls of residence, canteens | **new** | as above, without numbers |
| Kulturní zařízení | 523 points | 2026-09-01 | theatres, cinemas, museums | – | no capacity, so no crowd size |
| Kulturně komunitní centra | 303 points | 2026-09-01 | community centres | – |  |
| Sakrální objekty | 478 points | 2026-01-20 | churches and chapels | – |  |
| Potravinářské plnosortimentní prodejny | 378 points | 2026-09-01 | food shops by chain and size | – |  |
| Polikliniky a zdravotní střediska | 67 points | 2026-09-01 | health centres | – |  |
| Pošty | 70 points | 2026-01-20 | post offices | – |  |
| Ubytovací zařízení | 883 points | 2026-01-20 | hotels | – |  |
| Ubytování Airbnb | 7,953 points | 2026-01-20 | listings, positions blurred | – |  |
| Hřbitovy | 85 areas | 2026-09-01 | cemeteries with size | – |  |
| Ochranná pásma hřbitovů | 1 areas | 2026-01-20 | their protection zones | – |  |
| Věznice | 2 points | 2026-01-20 | 2 prisons | – |  |
| Objekty Městské policie Praha (body) | 105 points | 2026-01-20 | city police stations | – |  |
| Okrsky Městské policie Praha | 225 areas | 2026-01-20 | city police beats | – |  |
| Odpadní zařízení pro občany | 42 points | 2026-12-14 | recycling yards with hours | – |  |
| Svoz komunálního odpadu | 4 areas | 2026-01-20 | which company collects where | – |  |
| Subjekty EVVO | 119 points | 2026-12-11 | environmental education organisations | – |  |
| Včelnice Lesů hl. m. Prahy a další podobné objekty jiných organizací na území Prahy | 5 points | 2026-04-24 | 5 apiaries | – |  |
| Zookoutky Lesů HMP a dále farmy, terária, záchranné stanice a další podobné objekty jiných organizací na území Prahy | 11 points | 2026-10-06 | 11 small zoos | – |  |
| Naučné stezky na území hl. m. Prahy ve správě odboru ochrany prostředí MHMP | 15 lines | 2026-01-20 | nature trails | – |  |
| Naučné stezky na území hl. m. Prahy ve správě odboru ochrany prostředí MHMP - Zastávky | 154 points | 2026-03-04 | their stops | – |  |
| Volný pohyb psů - psí zóny | 2,066 areas | 2026-01-23 | where dogs may run free or not at all | – |  |
| Zákaz používání pyrotechniky - Silvestr | 1,372 areas | 2026-11-23 | where fireworks are banned on New Year's Eve | – |  |
| Zákaz používání pyrotechniky - celoroční | 11 areas | 2026-11-23 | the same for the rest of the year | – |  |

### 7. Environment and risks

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| Hluková mapa - den | 19 areas | 2026-01-27 | noise of all surface traffic by day, 5 dB bands, 2024 | – | computed by a model, not measured |
| Hluková mapa - noc | 18 areas | 2026-01-27 | the same by night | – | as above |
| Hluková mapa automobilové dopravy - den | 44,716 areas | 2026-01-20 | car noise, 2010 | – |  |
| Hluková mapa automobilové dopravy - noc | 47,239 areas | 2026-01-20 | the same by night | – |  |
| Bonita klimatu | 106 areas | 2026-01-20 | climate quality, 25 m grid, 2008 | – |  |
| Bonita klimatu z hlediska míry zastavěnosti území | 239 areas | 2026-01-20 | part of it: density | – |  |
| Bonita klimatu z hlediska oslunění | 409 areas | 2026-01-20 | part of it: sunshine | – |  |
| Bonita klimatu z hlediska přirozené ventilace území | 96 areas | 2026-01-20 | part of it: ventilation | – |  |
| Bonita klimatu z hlediska rychlosti proudění | 38 areas | 2026-01-20 | part of it: wind speed | – |  |
| Bonita klimatu z hlediska výskytu bezvětří | 79 areas | 2026-01-20 | part of it: calm | – |  |
| Bonita klimatu z hlediska znečištění ovzduší | 221 areas | 2026-01-20 | part of it: air pollution | – |  |
| Hranice klimatických regionů | 9 areas | 2026-01-20 | climate regions | – |  |
| Vyjmenované stacionární zdroje znečišťování ovzduší - REZZO 1 | 333 points | 2026-11-23 | large air polluters with emissions | – |  |
| Vyjmenované stacionární zdroje znečišťování ovzduší - REZZO 2 | 1,382 points | 2026-11-23 | smaller ones | – |  |
| IPPC - Integrované povolení | 33 points | 2026-01-20 | plants with an integrated permit | – |  |
| Zóny havarijního plánování | 4 areas | 2026-03-06 | emergency zones of 4 plants | – |  |
| Geologické jednotky | 1,660 areas | 2026-01-20 | geology 1 : 25,000 | – |  |
| Kategorie radonového rizika | 749 areas | 2026-01-20 | radon index | – |  |
| PanGeo | 119 areas | 2026-01-20 | ground movement seen by satellites, to 2013 | – |  |
| Záplavové území ( Q5 ) | 3 areas | 2026-01-20 | flood extent, 5-year | – |  |
| Záplavové území ( Q20 ) | 1 areas | 2026-01-20 | 20-year | – |  |
| Záplavové území ( Q50 ) | 2 areas | 2026-01-20 | 50-year | – |  |
| Záplavové území ( Q100 ) | 2 areas | 2026-01-20 | 100-year | – |  |
| Záplavové území 2013 | 86 areas | 2026-01-20 | extent of the 2013 flood | – |  |
| Záplavové území (Vltava, Berounka) | 231 areas | 2026-01-20 | flood zones by category | – |  |
| Záplavové území ( drobné vodní toky ) | 2,201 areas | 2026-01-20 | flood zones of small streams | – |  |
| Říční niva | 1 areas | 2026-01-20 | the river plain | – |  |
| Přírodní parky | 12 areas | 2026-01-20 | nature parks | – |  |
| Významný krajinný prvek - registrovaný | 26 areas | 2026-01-20 | registered landscape features | – |  |
| Významný krajinný prvek - test | 26 areas | 2026-04-24 | a test copy | – |  |
| Plán ÚSES | 574 areas | 2026-01-20 | ecological network plan | – |  |
| Plán ÚSES -Interakční prvky | 195 areas | 2026-01-20 | its small elements | – |  |
| Plán ÚSES - kritická místa | 83 areas | 2026-01-20 | its gaps | – |  |
| Územní systém ekologické stability | 579 areas | 2026-09-14 | ecological corridors | – |  |

### 8. City planning

What may be built, not what stands. MPP is the Metropolitan Plan, ZÚR the regional principles, ÚP SÚ the land-use plan
in force before it.

| Entry | Records | Changed | What it holds | | For us |
|---|---:|---|---|---|---|
| MPP - Dopravní infrastruktura — liniové značky<br>`MPP_CUR_MPP_600_DI_TRASY_L` | 570 lines | 2026-10-08 | planned roads, rail, metro, cycle routes, and **64 lines of planned or reserved tram track** with names | **new** | axes of future tram lines; see [above](#what-is-new-and-useful) and [the note on them](planned-tracks-2026-12.md) |
| MPP - Dopravní infrastruktura — bodové značky | 198 points | 2026-10-09 | planned stations, junctions, P+R | – |  |
| MPP - Dopravní infrastruktura — plochy a koridory | 248 areas | 2026-10-07 | their corridors | – |  |
| MPP - Stávající dopravní infrastruktura — liniové značky | 3,084 lines | 2026-10-09 | existing roads, rail, metro, tram as one axis each | – | the tram axes lie 0.11 m (median) from the middle of our tracks; the survey has each track |
| MPP - Stávající dopravní infrastruktura — bodové značky | 276 points | 2026-10-12 | existing stations and junctions | – |  |
| MPP – Dopravní a technická infrastruktura — územní rezervy dodatek | 28 areas | 2026-10-06 | land reserves, some for trams | – |  |
| MPP - Technická infrastruktura — plochy a koridory | 146 areas | 2026-10-13 | utilities: areas | – |  |
| MPP - Technická infrastruktura — bodové značky | 168 points | 2026-10-13 | utilities: points | – |  |
| MPP - Technická infrastruktura — liniové značky | 122 lines | 2026-10-13 | utilities: lines | – |  |
| MPP - Stávající technická infrastruktura — bodové značky | 437 points | 2026-10-13 | existing utilities: points | – |  |
| MPP - Stávající technická infrastruktura — liniové značky | 10,236 lines | 2026-09-01 | existing utilities: lines | – |  |
| MPP - Lokality<br>`MPP_CUR_MPP_300_LOKALITY_P` | 743 areas | 2026-10-13 | the plan's localities with structure and use | known | #1097; the present-state localities serve better |
| MPP - Ulice, cesty | 31,919 lines | 2026-08-31 | the street network with names and rank, existing and planned | – | OSM has the names |
| MPP - Výšková regulace | 25,327 areas | 2026-08-31 | allowed heights, 100 m grid | – |  |
| MPP - Transformační a rozvojové plochy | 1,850 areas | 2026-10-13 | development areas | – |  |
| MPP - Oblasti nových struktur | 47 areas | 2026-10-13 | groups of them | – |  |
| MPP - Plochy podmíněné plánovací smlouvou | 159 areas | 2026-10-13 | areas needing a contract | – |  |
| MPP - Referenční koeficient | 810 areas | 2026-10-13 | floor-area coefficients | – |  |
| MPP - Městské parky | 953 areas | 2026-10-05 | parks, existing and planned | – |  |
| MPP - Městské parky vymezené bodem | 37 points | 2026-10-05 | parks to be placed | – |  |
| MPP - Náměstí | 412 areas | 2026-08-31 | squares | – |  |
| MPP - Náměstí vymezená bodem | 26 points | 2026-08-31 | squares to be placed | – |  |
| MPP - Plochy podrobnějšího členění stavebních bloků | 9,095 areas | 2026-08-31 | gardens in blocks | – |  |
| MPP - Plochy podrobnějšího členění uličních prostranství | 204 areas | 2026-08-31 | green and water parts of squares | – |  |
| MPP - Plochy podrobnějšího strukturálního členění | 25 areas | 2026-10-05 | special open land | – |  |
| MPP - Plochy veřejné vybavenosti | 291 areas | 2026-10-13 | land for public services | – |  |
| MPP - Veřejná vybavenost vymezená bodem | 90 points | 2026-10-13 | services to be placed | – |  |
| MPP - Stávající veřejná vybavenost — body | 1,706 points | 2026-10-13 | existing services: points | – |  |
| MPP - Stávající veřejná vybavenost — plochy | 1,178 areas | 2026-10-13 | existing services: areas | – |  |
| MPP - Veřejně prospěšné stavby a veřejně prospěšná opatření | 715 areas | 2026-10-14 | works in the public interest | – |  |
| MPP - Samoty | 712 areas | 2026-10-13 | lone houses outside the city | – |  |
| MPP - Zastavitelné území | 1 areas | 2026-10-13 | land that may be built on | – |  |
| MPP - Zastavěné území | 1 areas | 2026-10-13 | built-up land, February 2023 | – |  |
| MPP - Záplavová území | 279 areas | 2026-10-13 | flood land | – |  |
| MPP - Územní systém ekologické stability | 579 areas | 2026-10-06 | ecological corridors | – |  |
| ZÚR – Dopravní infrastruktura – plochy a koridory | 41 areas | 2026-10-21 | corridors of regional roads and rail | – |  |
| ZÚR – Technická infrastruktura – plochy a koridory | 16 areas | 2026-10-21 | corridors of utilities | – |  |
| ZÚR - Rozvojová oblast a rozvojová osa | 1 areas | 2026-10-21 | development area | – |  |
| ZÚR – Specifická oblast | 13 areas | 2026-10-21 | special areas | – |  |
| ZÚR – Sídelní struktura jiná | 72 areas | 2026-10-21 | settlement structure | – |  |
| ZÚR – Plocha a koridor jiné | 10 areas | 2026-10-21 | other development land | – |  |
| ZÚR – Krajina | 12 areas | 2026-10-21 | landscapes | – |  |
| ZÚR – Vodní hospodářství | 1 areas | 2026-10-21 | one flood basin | – |  |
| ZÚR – Územní rezerva | 7 areas | 2026-10-21 | land reserves | – |  |
| ZÚR – Územní systém ekologické stability | 52 areas | 2026-10-21 | ecological corridors | – |  |
| ZÚR – Doplňkový typ objektu – body | 34 points | 2026-10-21 | existing large utilities: points | – |  |
| ZÚR – Doplňkový typ objektu – linie | 84 lines | 2026-10-21 | the same: lines | – |  |
| ZÚR – Doplňkový typ objektu – plochy | 11 areas | 2026-10-21 | green infrastructure | – |  |
| Plán využití ploch - funkční plochy (ÚP SÚ) | 15,442 areas | 2026-05-11 | land-use plan areas | – |  |
| Plán využití ploch - podměrečné funkční plochy (plovoucí) - body (ÚP SÚ) | 252 points | 2026-10-05 | its small areas without a place | – |  |
| Plán využití ploch - podměrečné funkční plochy (stabilizované) - body (ÚP SÚ) | 328 points | 2026-10-05 | its small areas with a place | – |  |
| Územně plánovací podklady a územně plánovací dokumentace - plochy | 82 areas | 2025-09-12 | where detailed plans exist | – |  |
| Stavební uzávěry | 20 areas | 2025-09-12 | building bans, some for tram and metro routes | – |  |
| Stavební uzávěry - dopravní | 18 lines | 2025-09-12 | the same for roads | – |  |
| Bilanční územní celky (BUC) | 120 areas | 2026-01-20 | statistical units | – |  |
| Městské části | 57 areas | 2026-02-13 | 57 district outlines | – | we take OSM's |
| Prstence města | 5 areas | 2026-01-20 | rings from the core outwards | – |  |
| Vnitřní zóna města | 106 areas | 2025-09-12 | the inner zone for daylight rules | – |  |
| Základní kompoziční trojúhelník a oblast posuzování | 2 areas | 2026-01-20 | the protected panorama | – |  |
| Významné vyhlídkové body<br>`URK_CUR_URK_VYZNVYHLBODY_B` | 254 points | 2026-11-25 | 254 named viewpoints | **new** | places for the free camera or menu pictures |
| Významné vyhlídkové body - pohledové výseče<br>`URK_CUR_URK_VYZNVYHLBODYVYS_P` | 254 areas | 2026-11-25 | the sector seen from each | **new** | which way to look from them |
| Významné svahy | 101 areas | 2025-09-12 | slopes seen from afar | – |  |
| Hrany svahů | 29 lines | 2026-01-20 | their edges | – |  |
| Přírodní osy zeleně | 23 lines | 2026-01-20 | green axes | – |  |
| Potenciál bezmotorových tahů | 2,813 lines | 2026-03-27 | possible walking and cycling routes | – |  |
| Historické správní hranice | 10 lines | 2026-01-20 | the city's borders since 1883 | – |  |
| Historické trasy cest | 34 lines | 2026-01-20 | historic roads, 11th to 19th century | – |  |
| Zaniklé cesty dle Císařských otisků stabilního katastru - pro hl. m. Praha | 1,165 lines | 2026-11-20 | lost paths by the 19th-century cadastre | – |  |
| Zaniklé cesty dle II.vojenského mapování - pro metropolitní oblast Prahy na území Středočeského kraje | 6,851 lines | 2026-11-20 | the same around Prague | – |  |

## Not open, but can be asked for

The Geoportál has a request form ("Žádost o data") with a longer list than the open catalogue. From it, of use to us:

- **true orthophotos** of 2025, 2023 and 2021–22, where houses do not lean over the street: lane marks and kerbs
  beside tall houses, which the ordinary photo hides;
- **litter bins** of the city's road administration (TSK), which no layer of the open catalogue has. The entry
  "Odpadkové koše" is marked "Neotevřená data" and is the same layer as the open map server's
  ([street-objects.md](street-objects.md#litter-bins));
- the night orthophoto of 2020 and the points of public lighting: where the street is lit, and how brightly;
- axes of the metro and railways, and the tram depots;
- older orthophotos.

Small areas need no request: IPR's e-výdej gives registered users up to 125 ha free of charge, and the pages of the
true orthophotos of 2025 and 2021 link to it. The strip 25 m to each side of all our tracks is 832 ha.

Asking is the maintainer's to decide: it means writing to IPR (`vydej@ipr.praha.eu`). A letter is drafted
(2026-12-23).

## Public layers that the catalogue does not list

IPR's online organisation also shows layers without a catalogue entry. They have no licence stated, so none was
downloaded.

- `data_01`, created 17 December 2026: a survey of buildings in Nové Město and Vinohrady. Building entrances 6,962,
  facades 4,728 with material, colour and height, buildings 2,784 keyed by the technical map's own building number,
  and a footway layer. Many fields give a confidence, a source picture or the lidar's coverage, so it was probably
  read by machine from street pictures. This is what the facades (#55, #1097) lack. Ask IPR what it is and whether it
  may be used.
- `kasny_fontany`: 529 fountains, more than the open layer's 297.
- `SZ_GAD_krajska_DTM_aktualizovana`: 176 sections where the Railway Administration updated the regional map.

## What was not checked

- Fields without a description were read from their values; where the meaning stayed open, the entry says so.
- Counts and samples were taken in the night of 22 to 23 December 2026. Several layers change daily.
- The orthophoto check of the cycle map is 16 places, a first impression and not a measured hit rate.
- The city-planning entries were read by title, description and fields, not looked at on a map.
