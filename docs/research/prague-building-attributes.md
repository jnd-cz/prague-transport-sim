# What each Prague building is: open sources for age, storeys, use, construction, roof, heritage (for #55, #1097)

Researched 2026-12-07 (#1100). "Live" means queried on 2026-12-07 at the URL given; "page" means read on that page the same
day; "local" means counted in the repository's own snapshot. Counts only and samples of a few features; no data file
was downloaded. Abbreviations for the service roots:

- `HOSTED` = `https://mp.iprpraha.cz/arcgis/rest/services/Hosted` (layer at `HOSTED/<name>/FeatureServer/0`)
- `GSPUB` = `https://gs-pub.praha.eu/arcgis/rest/services`
- `AGOL` = `https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services` (IPR's ArcGIS Online account)
- `RUIAN` = `https://ags.cuzk.cz/arcgis/rest/services/RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN/MapServer`
- `NPU` = `https://geoportal.npu.cz/arcgis/rest/services`
- Prague's box in the box counts: 14.2244,49.9419,14.7068,50.1774 (WGS84). It is a box, not the city's boundary.

## The short answer

Every attribute the two issues need exists as open data, per building, city-wide, except the facade's colour and
material. The city's own planning layers (IPR's ÚAP layers, CC BY) carry storeys, roof kind, an "old tenement" flag,
age period and use per building footprint, and IPR has already joined most of them to the LOD2 model by `ID_BUD`,
the id the model the build reads carries. RÚIAN adds construction (panel or masonry), use, flats and a census age
period, keyed by a building code that 84 % of OSM's Prague buildings carry. The catalogue's "place character" (#1097)
is two more IPR layers: the localities with their structure type, and the built-up area at 1840 … 2010.

## Ranked sources

| # | source | attributes | Prague coverage (measured) | address | licence as stated | date | size | join to a building |
|---|---|---|---|---|---|---|---|---|
| 1 | IPR *Podlažnost* (`URK_CUR_URK_SS_PODLAZNOST_P`) | storeys to the cornice, storeys in all, setback or roof storeys, storeys in a slope, roof kind (pitched, flat, mixed, domed), object type (ordinary, up to 3 storeys, garage, "old buildings, high ceilings", courtyard building …), gross floor area | 178,775 footprints; storeys filled on all but 15; roof kind on all but 238 | `HOSTED/URK_CUR_URK_SS_PODLAZNOST_P/FeatureServer/0` | portal item: "CC BY"; IPR's open-data page: CC BY with the clause „datový podklad © IPR Praha" | last edit 2026-07-09; catalogue says updated every two years | not measured (2,000 records a request) | footprint overlap with the LOD2 outline; or `ID_BUD` through source 2 |
| 2 | IPR *Budovy3D_2020* attribute table (the LOD2 buildings with planning attributes joined) | per LOD2 building: storeys, roof kind, object type, use code and label, heritage flag, ownership class, the model's update stamp | 230,058 buildings, `ID_BUD` unique; storeys on 141,391 (61.5 %), use on 174,456 (75.8 %), heritage flag on 216 | `AGOL/Budovy3D_2020/FeatureServer/0` | **none stated** on the item (public, licence field empty) | 2023-06-30 | not measured | **`ID_BUD`**: the build's LOD2 layer (`Budovy_3D_WSL1`) stores it as attribute `f_1` |
| 3 | IPR *Stáří zástavby* (`URK_CUR_URK_STARIZASTAVBY_P`) | age period per footprint, 12 periods from "to 1842" to "2011–2020" (the state year in `stav_rok`); a real year in `rok` for 2,981 | 136,675 footprints (source 1's footprints less garages and yards, roughly); IPR states about 5 % wrongly classed | `HOSTED/URK_CUR_URK_STARIZASTAVBY_P/FeatureServer/0` | "CC BY" | state December 2020; next city-wide update recommended by 2030 | not measured | footprint overlap (it was made from source 1's footprints) |
| 4 | RÚIAN building objects (ČÚZK) | use (30 kinds), storeys (above **and** below ground), vertical structure (masonry, wall panels, monolith, timber …), completion date (a census period's end for older houses), flats, lift, heating, built-up area, house numbers | 150,992 buildings; of the 108,466 with a house number: storeys 97.9 %, structure 96.2 %, completion 93.0 %; of the 38,451 without: storeys 15.5 % | query: `RUIAN/3`; files: `https://vdp.cuzk.gov.cz/vymenny_format/soucasna/YYYYMMDD_OB_554782_UKSH.xml.zip`; IPR's copy: `https://mp.iprpraha.cz/arcgis/rest/services/ReferencedServices/RUIAN_StavebniObjekt_p/MapServer/0` | "licence Creative Commons CC-BY 4.0" (ČÚZK's FAQ and metadata record) | monthly state files (state of the month's last day, out on the 1st), daily change files | 119,898,844 bytes (complete set with outlines, 2026-11-30); 48,096,425 bytes (basic set) | RÚIAN building code: OSM's `ref:ruian:building` (83.8 % of OSM's Prague buildings); else its own outline against the LOD2 outline |
| 5 | IPR localities and the built-up area by year (`URK_CUR_URK_LOKALITYSTAV_P`, `MPP_CUR_MPP_300_LOKALITY_P`, `URK_CUR_URK_VYVOJZASTAVBY_P`) | per locality: structure type (grown, block, hybrid, heterogeneous, village, garden city, modernist, production, amenities, linear …), use, stability; built-up area at 1840, 1880, 1920, 1950, 1970, 1990, 2010 | 765 localities of the present state (593 of built types), 743 of the Metropolitan Plan; 14,420 polygons of the seven years | `HOSTED/<name>/FeatureServer/0` | "CC BY" | localities edited 2026-08-07 and 2026-10-13; development layer state 2010 | small | point in polygon (by block): this is #1097's place character |
| 6 | IPR present land use (`URK_CUR_URK_SS_VYUZITIZAKL_P`) | 128 use codes: apartment houses (BD), family houses (BRR), tenement villas (BRV), mixed houses (BQ), schools, offices, shops, production … | 179,877 polygons, the whole city's area (streets and green included) | `HOSTED/URK_CUR_URK_SS_VYUZITIZAKL_P/FeatureServer/0` | "CC BY" | item created and edited 2026-09-30 | not measured | point in polygon; already in source 2 as `KOD` |
| 7 | NPÚ heritage (`Hosted/kp`) and IPR's copy (`pam/pamatky`) | cultural monuments (points with the RÚIAN building code, name, register number, date of protection), national monuments, protected areas (reservations, zones, protective zones) | monuments: 2,123 in Prague, 1,215 with a RÚIAN building code; national: 57; protected-area polygons: 46 in the box; IPR's monument polygons: 2,114 | `NPU/Hosted/kp/FeatureServer/10` (monuments), `/11` (national), `/20` (areas); `GSPUB/pam/pamatky/MapServer/20` (polygons) | service: "CC-BY 4.0 Národní památkový ústav"; NPÚ's INSPIRE record: "Creative Commons BY-SA 4.0" (they differ) | edited 2026-10-19 and 2026-10-22 | small | RÚIAN building code; polygons by overlap; areas by point in polygon |
| 8 | IPR eaves heights (`urk/vysky` layer 6) | per roof edge: height over the terrain at start, middle and end, slope, the building's `ID_BUD` | 1,512,180 edges | `GSPUB/urk/vysky/MapServer/6` (the hosted copy `URK_CUR_URK_VYSKYRIMS_L` has no attributes) | portal item of the map service: a link, "http://www.geoportalpraha.cz/cs/vydej-a-prijem"; the hosted copy: "CC BY" | computed from the 3D model | large | `ID_BUD`; storey height = eaves height / storeys to the cornice |
| 9 | OSM (the build's own extract) | `building:levels`, `start_date`, `roof:shape`, colours, `building=*`, `ref:ruian:building` | of 246,806 building ways in Prague's box: levels 62.2 %, start_date 23.9 %, roof:shape 11.4 %, roof:colour 2.0 %, building:colour 1.4 %, building:material 0.2 %, RÚIAN code 83.8 % | `raw/osm/praha.osm.pbf` | ODbL | extract of 2026-11-04 | 75 MB, already in the snapshot | already joined in the build |
| 10 | IPR valuable buildings (`URK_CUR_URK_VYZNSTAVBYMISTA_B`, `URK_CUR_URK_CENNEURBSOUB_P`), Wikidata | a style word per building ("purismus", "funkcionalismus"), address, register number; 19 valued post-war estates; Wikidata: image, style, inception, architect | 781 points; 19 polygons; Wikidata: 2,384 items with a heritage id in the box, 2,325 with an image, 722 with a style | `HOSTED/…/FeatureServer/0`; `https://query.wikidata.org/sparql` | "CC BY"; Wikidata CC0 (from memory), each image its own | 2023 revision; live | small | address or point in the nearest footprint; Wikidata by register number |
| 11 | ČSÚ census 2021 | occupied houses by construction period, storeys above ground, wall material, average age | aggregated only: state down to municipality and city district (57 in Prague); houses by kind down to ZSJ | `https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data` | "licencovány v souladu s CC BY 4.0" | published 2022-11-24 to 2024-12-06 | 42.09 MB, 40.12 MB, 22.51 MB (whole country) | by district only: a check of the others, not a source per building |
| 12 | ZABAGED buildings (ČÚZK) | building kind (`druhbud`) | 219,661 in the box, 212,624 (96.8 %) "budova blíže neurčená" | `https://ags.cuzk.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/99` | "© ČÚZK" on the service; the licence of the data not read | not read | not measured | overlap; adds churches, schools, transformer stations only |
| 13 | Street-level pictures (Panoramax) | photographs of facades | 203 sequences with 152,608 pictures touch the box; none in a 1.1 × 0.55 km box on Vinohradská | `https://api.panoramax.xyz/api/` | "CC-BY-SA-4.0" on all 203 | 2006-11 to 2026-11 | per picture | by position and heading: reference for a person, not a build input |
| – | DTM street survey, `Budova` | none: no type, storeys or age | – | `raw/dtm/*ZPS_OPL.gpkg` (local) | – | – | – | – |

## What follows for the two issues

- **#55, a facade per building.** The class can come from data instead of the roof's flat share: storeys to the
  cornice, setback storeys and roof kind (source 1), the "old buildings, high ceilings" type (6,511 buildings) for the
  tenement's storey height, wall panels from RÚIAN (structure codes 4 and 41: 7,542 buildings) for the panel house,
  the use code for schools, offices, shops and production, the age period (source 3) for the style within a class,
  the heritage layers to keep a generic facade off a monument. Storey height can be measured: eaves height (source 8)
  over storeys.
- **#1097, the place character.** Structure is `struktura_stav` of the present-state localities (the same domain as
  the Metropolitan Plan's `struktura`); age is the earliest of the seven state years whose built-up polygon covers
  the place: its years 1920, 1950 and 1990 are the catalogue's three borders. The per-building periods of source 3
  do not fit those borders: "1915–1924" straddles 1920 and "1939–1953" straddles 1950.
- **Order of trust for one building,** by what was measured: IPR's footprint layers first (complete, checked in the
  field or on archive maps), RÚIAN second (three quarters filled, its storeys count cellars, its old dates are census
  periods), OSM last (its building attributes in Prague are mostly RÚIAN's, imported).

## 1. IPR *Podlažnost* (storeys and roofs)

- Layer metadata, live: `HOSTED/URK_CUR_URK_SS_PODLAZNOST_P/FeatureServer/0?f=json`. Fields: `typ` (1 objekty běžné,
  2 objekty o různých výškách, 3 objekty s nestandardní výškou podlaží, 4 atypické objekty, 5 objekty do 3NP, 6 garáže,
  7 stará zástavba, vysoké stropy, 8 objekty ve svahu, 9 terasovité objekty, 10 objekty s domovním číslem bez
  podlažnosti, 11 komín, věž, 12 sportovní stadion, tribuny, 13 vnitroblok, 99 neurčeno), `pocet_podlazi` (Počet
  podlaží po římsu), `podlaz_celk` (Počet podlaží celkem), `ustup_stres` (Počet podlaží střešních / ustupujících),
  `ve_svahu`, `strecha` (1 šikmá, 3 rovná, 4 atypická (kombinace), 5 kopulovitá, 99 neurčeno), `hpp`, `nova_budova`
  (1 nová budova, 2 výrazná změna tvaru, …). `lastEditDate` 2026-07-09.
- Count, live: `…/FeatureServer/0/query?where=1=1&returnCountOnly=true&f=json` → 178,775.
- Grouped counts, live (`query?where=1=1&groupByFieldsForStatistics=<field>&outStatistics=[count]&f=json`):
  - `strecha`: 1: 93,164; 3: 84,895; 4: 383; null: 226; 5: 95; 99: 12.
  - `typ`: 5: 81,437; 1: 48,276; 6: 22,320; 13: 15,483; 7: 6,511; 3: 3,574; 4: 588; 8: 315; 9: 104; 11: 73; 12: 70;
    2: 23; 10: 1.
  - `pocet_podlazi`: 1: 90,362; 2: 46,606; 3: 12,161; 4: 9,671; 5: 8,095; 6: 4,181; 8: 3,038; 7: 1,480; 9: 988;
    12: 852; 13: 414; 11: 322; 10: 282; 14: 87; 0: 73; null: 15; and typing errors: 2025 (2), 2026 (2), 65 (1), 100 (1).
  - `nova_budova`: null 174,523; 1: 3,814; 2: 353; 6: 85.
- Sample, live: `…/query?geometry=14.4480,50.0763&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&distance=40&units=esriSRUnit_Meter&outFields=*&returnGeometry=false&f=json`
  → one building on Vinohradská: `typ` 1, `pocet_podlazi` 6, `ustup_stres` 1, `podlaz_celk` 7, `strecha` 3, `hpp` 2687.6.
- Within 150 m of that point, live: 60 buildings; `typ` 7 (old, high ceilings): 49, 1: 10, 4: 1; storeys to the
  cornice 5: 26, 4: 19, 6: 12, 1: 3; roof pitched 52, flat 8. Within 150 m of 14.3950,50.0712 (Plzeňská): 52
  buildings; `typ` 7: 34; storeys 4: 22, 5: 17; pitched 44, flat 8.
- Portal item, live: `https://mp.iprpraha.cz/portal/sharing/rest/content/items/c0a802b47e134e499b002315d2b4bc9a?f=json`
  → `licenseInfo` "CC BY"; description: "Výška objektů vyjádřená pomocí počtu podlaží, sledovaná jen u hlavních hmot
  (nikoli u doplňkových staveb), včetně základních informací o typu střechy, ustupujících podlažích v nejvyšších
  polohách budov, případně využití podkroví."
- In the city's catalogue as "Podlažnosti" (page:
  `https://lkod.cz/catalog/praha/datasets/https%3A%2F%2Fapi.lkod.cz%2Flod%2F03bdf7d6-a255-4e22-83f9-4b17b6822602%2Fcatalog%2Fc05a8a34-0286-4e3f-9e18-63a17fdda607`):
  update frequency "dvouletý", distributions CSV, GeoJSON, KML, ZIP, ArcGIS GeoService; documentation at
  `lkod-iprpraha.hub.arcgis.com/datasets/669fb3aca4bf4129b252eac8552f6054_0`. The page shows no licence text.
- The same data as a map service with the same fields, 178,442 and 178,775 features, live: `GSPUB/urk/vysky/MapServer/5`
  and `/1`.
- IPR's licence wording, page `https://geoportalpraha.cz/data-a-sluzby/otevrena-data`: "Otevřená data můžete dále
  používat bez omezení v souladu s licencí CC BY s doložkou: „datový podklad © IPR Praha“."
- The service: `maxRecordCount` 2000, capabilities "Query,Sync,Extract", export formats "sqlite,filegdb,shapefile,csv,
  geojson" (live, on the sibling service `HOSTED/URK_CUR_URK_STARIZASTAVBY_P/FeatureServer?f=json`).

## 2. IPR *Budovy3D_2020*: the LOD2 buildings with attributes

- Found in the list of IPR's ArcGIS Online services, live: `AGOL?f=json` (82 services, among them `Budovy3D_2020`
  as a feature service and a scene service, and `Budovy_3D_WSL1`, the scene service the build reads).
- Layer, live: `AGOL/Budovy3D_2020/FeatureServer/0?f=json`: multipatch, service description "3D budovy s atributy pro
  webovou aplikaci", last edit 2023-06-30. Fields: `ID_BUD`, `AKTUALIZAC`, `ML`, `ZMENA`, `KATUZE_KOD`, `TYP`,
  `POCET_PODLAZI`, `STRECHA`, `POCET_PODLAZI_USTUP_STRES`, `POCET_PODLAZI_SVAH`, `NOVA_BUDOVA`, `HPP`, `PODLAZ_CELK`,
  `PODLAZI_SYM`, `PODLAZI_label`, `ZASTUPNA_FUNKCE`, `KOD`, `KOD_POLYFCE`, `VEREJ_PRISTUP`, `KOD_value`, `KOD_label`,
  `DRUHPOZ`, `DRUHPOZ_T`, `KATVL`, `KATHO`, `TRIDAVL`, `TRIDAOCHR_MIN`, `TRIDYOCHR`, `TRIDAHO`, `VLASTNICTVI_SYM`,
  `SPRAVA_SYM`, `PAMATKA_SYM`. The domains of `TYP`, `STRECHA` and `KOD` are those of sources 1 and 6.
- Count, live: 230,058; `…/query?where=1=1&outFields=ID_BUD&returnDistinctValues=true&returnCountOnly=true&f=json`
  → 230,058, so `ID_BUD` is unique.
- Grouped counts, live:
  - `POCET_PODLAZI`: null 88,667; 1: 58,792; 2: 43,185; 3: 10,967; 4: 9,462; 5: 7,890; 6: 3,848; 8: 2,944; 7: 1,325 …
  - `STRECHA`: 1: 90,666; null: 88,648; 3: 50,647; 5: 90; 4: 7.
  - `TYP`: null 88,416; 5: 77,903; 1: 43,983; 6: 8,101; 7: 6,390; 3: 3,910 …
  - `PODLAZI_SYM`: "0NP2" 101,053; "nepropojeno" 89,514; "3NP" 10,925; "4NP" 9,445; "5NP" 7,887; "7NP8" 4,267; "6NP"
    3,845; "9NP12" 2,359; "13NP30" 611; "nodata" 152.
  - `KOD_label`: rodinné domy 80,431; null 55,602; bytové domy 33,908; rekreační a zahrádkové osady 10,535; garáže
    7,649; činžovní vily 3,735; služby komunální 3,535; … `KOD is not null`: 174,456.
  - `PAMATKA_SYM`: null 229,842; "1": 216.
  - `AKTUALIZAC`: "200908" 202,175; "201007" 9,428; "202003" 9,213; "201109" 4,248; "201508" 2,550; "201612" 2,443.
    If this is year and month of each building's last change in the model (not stated anywhere read), 88 % of the
    "2020" model's buildings were last changed in August 2009.
- Sample, live (`where=POCET_PODLAZI is not null and PAMATKA_SYM is not null`): `ID_BUD` 65164, `TYP` 1, `POCET_PODLAZI`
  1, `STRECHA` 1, `KOD` "OKU", `KOD_label` "kultura", `DRUHPOZ_T` "zastavěná plocha a nádvoří", `PAMATKA_SYM` "1".
- The join key on the build's side, live: `AGOL/Budovy_3D_WSL1/SceneServer/layers/0?f=json` → fields `OBJECTID`,
  `ID_BUD`, `AKTUALIZAC`, `ML`, `ZMENA`, `KATUZE_KOD`; `attributeStorageInfo` has `ID_BUD` as `f_1` (Int32).
  `tools/budovy3d.py` does not mention `ID_BUD` (local grep): the build drops it today. The whole layer in the
  snapshot has 199,312 buildings (docs/knowledge.md); this table has 230,058 rows: the difference was not examined.
- A second scene layer with the same attributes inside the mesh, live:
  `https://tiles.arcgis.com/tiles/SBTXIEUGWbqzUecw/arcgis/rest/services/budovy3D_2020_2/SceneServer/layers/0?f=json`
  (alias `BD3_2020_mp_att_wgs`); its portal item says licence "http://www.geoportalpraha.cz/cs/vydej-a-prijem".
- Licence, live: `https://www.arcgis.com/sharing/rest/content/items/ea20454fcf324a4ba329e9da1a2f8537?f=json` → access
  "public", `licenseInfo` empty, `accessInformation` empty, created and modified 2023-06-30. The attributes are those
  of CC BY layers (sources 1, 6) and of the CC BY 4.0 model, but this table itself states nothing: ask IPR, or
  rebuild the join from the hosted layers.

## 3. IPR *Stáří zástavby* (age of each building)

- Layer, live: `HOSTED/URK_CUR_URK_STARIZASTAVBY_P/FeatureServer/0?f=json`. Fields: `obdobi` (Období: 0 "2011- 2020",
  1 "2002-2010", 2 "1990–2001", 3 "1976–1989", 4 "1954–1975", 5 "1939–1953", 6 "1925–1938", 7 "1915–1924",
  8 "1890–1914", 9 "1876–1889", 10 "1843–1875", 11 "do 1842", and "9+" do 1889, "8+" do 1914, "7+" do 1924, "6+" do
  1938, "5+" do 1953), `stav_rok` (Rok stavby: the period's last year), `rok` (text), `poznamka_2020`.
- Count, live: 136,675; `stav_rok is not null`: 136,675; `rok is not null`: 2,981 (sample: `rok` "1907", `obdobi` 8);
  `poznamka_2020 is not null`: 2,059 (sample "zkontrolovat").
- `obdobi`, live: 4: 27,580; 6: 23,023; 3: 18,666; 1: 11,975; 2: 11,556; 5: 9,816; 8: 6,426; 0: 6,170; 5+: 5,338;
  7: 4,676; 11: 3,960; 7+: 1,949; 8+: 1,822; 9+: 1,764; 10: 1,071; 9: 829; 6+: 54. Summed: to 1914: 15,872;
  1915–1924: 6,625; 1925–1938: 23,077; 1939–1953: 15,154; 1954–1989: 46,246; 1990–2020: 29,701.
- Portal item, live: `https://mp.iprpraha.cz/portal/sharing/rest/content/items/46068fd7db8a4daf9be58a7a5c4058bb?f=json`
  → licence "CC BY"; description: "Analýza stáří zástavby podle stavových let 2020, 2010, 2001, 1989, 1975, 1953,
  1938, 1924, 1914, 1889, 1875, 1842. Vytvořeno metodou identifikace nejstaršího období výskytu půdorysné stopy na
  archivním mapovém podkladu. Pro IPR Praha zpracováno v roce 2020 s využitím zdrojových dat URK_SS_Podlaznost_p.
  Stav dat z prosince 2020 … Doporučená plošná aktualizace nejpozději k roku 2030. Chybovost zatřídění objektů do
  správného období je cca 5 %". The method dates the footprint's first appearance on a map, not the present house: a
  house rebuilt on an old footprint reads old.
- Samples, live: the Vinohradská building (14.4480,50.0763, 40 m): `obdobi` 7, `stav_rok` 1924. Within 150 m of it:
  8: 49, 7: 8, 6: 2, 5: 1. Four buildings on Plzeňská (14.3900,50.0715, 40 m): all `obdobi` 8, 1914.

## 4. RÚIAN building objects (ČÚZK)

- Service, live: `RUIAN?f=json` (copyright "© ČÚZK", layer 3 `StavebniObjekt`, layer 8 the city districts).
- Fields of layer 3, live (`RUIAN/3?f=json`): `kod`, `cisladomovni`, `typstavebnihoobjektukod` (1 budova s číslem
  popisným, 2 s číslem evidenčním, 3 bez č.p. i č.ev.), `zpusobvyuzitikod` (1 průmyslový objekt, 2 zemědělská
  usedlost, 3 objekt k bydlení, 5 objekt občanské vybavenosti, 6 bytový dům, 7 rodinný dům, 8 stavba pro rodinnou
  rekreaci, 10 stavba pro obchod, 11 stavba ubytovacího zařízení, 12 stavba pro výrobu a skladování, 14 stavba pro
  administrativu, 15 stavba občanského vybavení, 16 stavba technického vybavení, 17 stavba pro dopravu, 18 garáž,
  19 jiná stavba, 20 víceúčelová stavba …), `dokonceni` (Datum dokončení stavebního objektu), `druhkonstrukcekod`
  (1 Cihly, tvárnice, cihlové bloky; 2 Kámen; 3 Kámen a cihly; 4 Stěnové panely; 6 Dřevo; 7 Jiné materiály a
  kombinace; 8 Nedefinováno; 9 Nezjištěno; 10 Kámen, cihly, tvárnice vč. kombinací; 11 Monolit; 41 Stěnové panely -
  beton a železobeton; 42, 43, 61–66 …), `pocetpodlazi` (Počet nadzemních a podzemních podlaží), `pocetbytu`,
  `zastavenaplocha`, `obestavenyprostor`, `podlahovaplocha`, `vybavenivytahemkod`, `zpusobvytapenikod`, the three
  connections, `isknbudovaid`, `zdroj`.
- Prague = the 57 districts of `RUIAN/8/query?where=obec=554782&outFields=kod&returnGeometry=false&f=json`; every
  count below is `RUIAN/3/query` with `where=momc in (<those 57 codes>) and (<condition>)&returnCountOnly=true&f=json`
  (sent by POST), live:

  | condition | count | share |
  |---|---|---|
  | all | 150,992 | |
  | `zpusobvyuzitikod is not null` | 150,972 | 100.0 % |
  | `zastavenaplocha is not null` | 118,992 | 78.8 % |
  | `pocetbytu is not null` | 117,803 | 78.0 % |
  | `pocetpodlazi is not null` | 113,408 | 75.1 % |
  | `vybavenivytahemkod is not null` | 113,022 | 74.9 % |
  | `druhkonstrukcekod is not null` | 110,624 | 73.3 % (104,008 other than 8 or 9: 68.9 %) |
  | `dokonceni is not null` | 108,681 | 72.0 % |
  | `obestavenyprostor is not null` | 33,301 | 22.1 % |
  | `podlahovaplocha is not null` | 30,394 | 20.1 % |
  | `typstavebnihoobjektukod=1` (house number) | 108,466 | of them storeys 106,201 (97.9 %), structure 104,304 (96.2 %), completion 100,923 (93.0 %) |
  | `typstavebnihoobjektukod=3` (no number) | 38,451 | of them storeys 5,949 (15.5 %) |
  | `typstavebnihoobjektukod=2` | 4,075 | |

- Grouped, live (the same `where`, `groupByFieldsForStatistics`):
  - `dokonceni`: 12,837 different dates. The seven commonest are the ends of the census periods: 1945-12-31: 22,863;
    1919-12-31: 8,883; 1980-12-31: 7,930; 1990-12-31: 6,380; 2000-12-31: 6,179; 1960-12-31: 5,389; 1970-12-31: 4,556
    (62,180 together, 57 % of the dated). So an older house's "completion" says "to 1919", "1920–1945", "1946–1960",
    "1961–1970", "1971–1980", "1981–1990" or "1991–2000", not a year. By #1097's classes: before 1920: 9,877;
    1920–1949: 26,972; 1950–1989: 22,198; 1990 and later: 49,634; undated 42,311.
  - `zpusobvyuzitikod`: 7: 58,434; 6: 23,785; 18: 21,795; 3: 16,204; 19: 12,983; 16: 3,638; 15: 3,500; 8: 3,315;
    12: 1,335; 5: 1,298; 14: 1,105; 20: 919; 13: 616; 1: 611; 11: 497; 17: 466; 10: 387 …
  - `druhkonstrukcekod`: 10: 69,421; null: 40,368; 1: 16,971; 4: 7,090; 7: 6,693; 9: 6,571; 11: 929; 6: 928; 3: 714;
    41: 452; 2: 213 … Wall panels (4 and 41): 7,542.
  - `pocetpodlazi`: 2: 42,102; null: 37,584; 1: 27,784; 3: 16,691; 4: 7,988; 5: 6,272; 6: 4,863; 7: 3,047; 8: 2,281 …
- Samples, live. `RUIAN/3/query?geometry=14.4480,50.0763&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&distance=40&units=esriSRUnit_Meter&outFields=*&returnGeometry=false&f=json`
  → `kod` 21689725, `cisladomovni` "2187", `zpusobvyuzitikod` 6, `dokonceni` -757468800000 (1945-12-31),
  `druhkonstrukcekod` 10, `pocetbytu` 18, `pocetpodlazi` 7, `vybavenivytahemkod` 1, `zastavenaplocha` 390. The same
  house in IPR's layers: 6 storeys to the cornice and 1 setback (7 in all), period 1915–1924: the storeys agree, the
  periods overlap.
  The same query at 14.3900,50.0715 → four apartment houses (`kod` 21942919, 21943028, 21942978, 21942684), each
  `pocetpodlazi` 5, `druhkonstrukcekod` 10, `dokonceni` 1919-12-31 for three and 1945-12-31 for one. IPR gives the
  same four 3 or 4 storeys to the cornice (4 or 5 in all) and the period 1890–1914.
- Within 150 m of the Vinohradská point, live: 60 buildings, 57 with a house number; use 6: 48; `dokonceni`
  1919-12-31: 43, null: 9, 1945-12-31: 7, 2000-12-31: 1; `pocetpodlazi` 5: 21, 6: 15, 4: 9, 7: 8, 8: 3, null: 3;
  structure 10: 53. IPR's storeys to the cornice there: 5: 26, 4: 19, 6: 12: RÚIAN's run about one higher (it counts
  the cellar: "nadzemních a podzemních"). Within 150 m of 14.3950,50.0712: 56 buildings; `dokonceni` null 13 of 56,
  `pocetpodlazi` null 10 of 56; a few real dates (1893-05-10, 1886-01-01, 2017-04-20).
- Files. HEAD requests, live: `https://vdp.cuzk.gov.cz/vymenny_format/soucasna/20261130_OB_554782_UKSH.xml.zip` →
  200, 119,898,844 bytes, Last-Modified 2026-12-01; `…20261130_OB_554782_UZSZ.xml.zip` → 200, 48,096,425 bytes;
  `…20261031_OB_554782_UKSH.xml.zip` → 200, 119,770,139 bytes. `vdp.cuzk.cz` redirects to `vdp.cuzk.gov.cz`.
  The file name's letters (ČÚZK's leaflet *Výměnný formát RÚIAN*, state 03/2021, served at
  `https://cuzk.gov.cz/ruian/RUIAN-(1)/Informace-o-RUIAN/Vymenny_format_RUIAN.aspx`): U full state / Z changes;
  Z basic / K complete data set; S current / H historical; Z basic content / G generalised boundaries / H original
  boundaries. "Základní datová sada obsahuje pouze textové (popisné) údaje … doplněny o jejich definiční body.
  Kompletní datová sada obsahuje navíc … originální nebo generalizované hranice". Monthly files hold the state of the
  month's last day and are out the next day; change files daily. XML with GML 3.2.1.
- Licence, page `https://cuzk.gov.cz/ruian/Poskytovani-udaju-ISUI-RUIAN-VDP/Vymenny-format-RUIAN-(VFR)/FAQ-casto-kladene-otazky-k-VFR/4-Je-mozne-ziskat-data-RUIAN-i-pro-komercni-ucely.aspx`:
  "ČÚZK je poskytuje od 1. 1. 2020 bezúplatně na základě licence Creative Commons CC-BY 4.0", "zdarma a bez registrace
  pro veřejnou i komerční sféru". The metadata record
  (`https://geoportal.gov.cz/php/micka/record/basic/CZ-00025712-CUZK_SERIES-MD_RUIAN-S-K-U?dlang=eng`, revised
  2026-08-14): "provided as Open Data (licence CC-BY 4.0)", atom feed `https://atom.cuzk.gov.cz/RUIAN-S-K-U/RUIAN-S-K-U.xml`.
- IPR serves the same 150,992 Prague records with the same attributes, live:
  `https://mp.iprpraha.cz/arcgis/rest/services/ReferencedServices/RUIAN_StavebniObjekt_p/MapServer/0` (portal item
  licence: "www.geoportalpraha.cz").
- ČÚZK's INSPIRE Buildings set comes "především z RÚIAN" and is "otevřená data (licence CC-BY 4.0)" (page
  `https://geoportal.gov.cz/php/micka/record/basic/CZ-00025712-CUZK_SERIES-MD_BU`; WFS
  `services.cuzk.gov.cz/wfs/inspire-bu-wfs.asp`). Its attribute list was not read; nothing suggests it holds more
  than RÚIAN.

## 5. IPR localities, their structure, and the built-up area by year (#1097)

- Present-state localities, live: `HOSTED/URK_CUR_URK_LOKALITYSTAV_P/FeatureServer/0`: 765 polygons; fields
  `cislo_txt`, `nazev`, `zastavenost` (1 zastavěná, 2 nezastavěná), `vyuziti_stav` (1 obytná, 2 produkční,
  3 krajinná, 4 rekreační), `struktura_stav` (1 rostlá struktura, 2 bloková, 3 hybridní, 4 heterogenní, 5 vesnická,
  6 zahradní město, 7 modernistická, 8 areál produkce, 9 areál vybavenosti, 10 lineární, 11 parkový areál,
  12 parkové prostranství, 13–20 landscape types), `mira_stability_stav`, `typ_mesta`, `krajina`. Licence "CC BY",
  description "Stavové lokality", last edit 2026-08-07.
  `struktura_stav`, live: 6: 119; 4: 93; 5: 87; 7: 75; 8: 70; 9: 51; 12: 41; 10: 38; 19: 36; 17: 30; 2: 27; 3: 23;
  11: 20; 15: 14; 20: 11; 1: 10; 18: 10; 13: 6; 14: 2; 16: 2.
- Metropolitan Plan localities, live: `HOSTED/MPP_CUR_MPP_300_LOKALITY_P/FeatureServer/0`: 743 polygons; `lokalita`,
  `nazev`, `struktura` (the same 20 types), `vyuziti_lok`, `stabilita` (1 stabilizovaná, 2 transformační,
  3 rozvojová), `zastavitelnost_lok`. Licence "CC BY", item of 2026-10-13. The plan's target structure: for an area
  being built, this is what it is meant to become.
- Samples, live (point query, no distance): 14.4480,50.0763 → both layers "Vinohrady", number "020", structure 2
  (block); 14.3900,50.0715 → "Košíře", "033", structure 2.
- Built-up area by year, live: `HOSTED/URK_CUR_URK_VYVOJZASTAVBY_P/FeatureServer/0`: 14,420 polygons, field `rok`:
  1920: 3,176; 1880: 2,357; 1950: 1,942; 1840: 1,917; 1970: 1,703; 1990: 1,694; 2010: 1,631. Licence "CC BY";
  description "Stav zástavby v roce 1840, 1880, 1920, 1950, 1970, 1990, 2010". Within 60 m of the Vinohradská point
  the polygons of 1920, 1950, 1970, 1990 and 2010 are found and those of 1840 and 1880 are not: each year is the
  whole built-up area of that year, so the earliest year covering a place dates it. The same as a map service with a
  layer a year: `GSPUB/urk/vyvoj_prahy/MapServer` (layers 0–6, "Vývoj zástavby v Praze 1840 - 2010").
- Around them, live, all "CC BY": blocks `URK_CUR_URK_BLOKY_P` (7,538 polygons: block area, built-up area, share
  built); rings of the city `URK_CUR_URK_PRSTENCESTAV_P` (5: "jádro", "střed", …, source "UAP_2024"); the plan's height
  regulation `MPP_CUR_MPP_200_VYSKOVAREG_P` (25,327 squares of 100 m with a storey level `rnp_hladina`: the plan's
  limit, and `vznik` 1 "odvozeno ze stavu" where it was derived from what stands); the old plan's functional areas
  `PUP_CUR_PVP_FVU_P` (15,442 polygons, `kodfp1_a` e.g. OB "čistě obytné", SV "všeobecně smíšené").
- Also on IPR's ArcGIS Online, licence not checked: `AGOL/UAP_Storymapa_TaxonomickyUsporadaneUrbanniVzorce_all_WFL1/FeatureServer/1`:
  137,399 building polygons with a `cluster` number and diversity indices (a ÚAP story map's urban patterns, last
  edit 2022-08-11). What the clusters mean is not in the service.

## 6. IPR present land use

- Layer, live: `HOSTED/URK_CUR_URK_SS_VYUZITIZAKL_P/FeatureServer/0`: 179,877 polygons; `kod` (Využití, 128 codes),
  `zastupna_funkce` (Využití celek), `verej_pristup`, `forma` (passage, arcade, underpass …), `prekryta_funkce`.
  Licence "CC BY"; description "Současný stav využití území, zachycuje skutečné využití území, nikoliv vlastnické
  vztahy"; item created 2026-09-30.
- `kod`, live, the commonest: BRR (rodinné domy) 70,581; ZHB (zahrady … v rezidenční výstavbě) 19,124; BD (bytové
  domy) 12,819; RPU 10,828; VPP 5,424; VPM 5,271; BRV (činžovní vily) 3,951; ZHV 3,417; … BQ (polyfunkční rodinné a
  bytové domy) 1,192; OSZ (školy mateřské a základní) 1,159; SAM (kanceláře, komerční služby) 1,627; SOL (obchody
  lokální) 590; PND (nerušící výroba, dílny) 641; DHT is "tramvajové vozovny".
- Sample, live: within 40 m of 14.3900,50.0715 → BQ, RPH (hřbitovy), VM (ulice, silnice), VN (významné ulice,
  silnice), BD.
- Street-level use, live, "CC BY": `HOSTED/URK_CUR_URK_SS_PARTERY_B/FeatureServer/0`: 18,108 points of ground-floor
  premises (`poloha`: in the street, in a yard, in a passage …; `forma`: basement, 1st floor …): where a facade has a
  shop front.

## 7. Heritage (NPÚ, and IPR's copy)

- NPÚ's services, live: `NPU?f=json` (folders Hosted, INSPIRE, Tematicke, …); `NPU/Hosted/kp/FeatureServer?f=json` →
  copyright "CC-BY 4.0 Národní památkový ústav", layers 10 kulturní památka, 11 národní kulturní památka, 19 UNESCO,
  20 PCHU; `maxRecordCount` 2000, capabilities "Query".
- Layer 10, live: points, 39,065 in the country, last edit 2026-10-19; fields `kodstavobjruian` (KodStavObjRUIAN),
  `nazevprvku`, `nazevprstavu`, `ulice`, `cislodomovni`, `cisloorientacni`, `obec`, `typochranynazev`,
  `fazeochranynazev`, `chraneno`, `datumochranyod`, `rejstrikovecislouskp`, `hlavniprvek`. `where=obec='Praha'`:
  2,123; with `kodstavobjruian is not null`: 1,215; in the box: 2,414. One point is a monument's main element; a
  monument of several houses has one point.
  Sample (60 m round 14.4215,50.0875): "dům U Bílého jednorožce", Staroměstské nám. 603/15, `kodstavobjruian`
  21646732, register number "38691/1-332", "památkově chráněno".
- Layer 11, live: 370 national monuments, 57 with `obec='Praha'`. Layer 20, live: 1,330 protected areas (památková
  zóna 630, ochranné pásmo 563, památková rezervace 137), 46 in the box, each with `urlext` to the catalogue.
- NPÚ's INSPIRE layer, live: `NPU/INSPIRE/ProtectedSites/MapServer/0`: 38,780 polygons; in the box 2,342 (monument
  2,319, settlement 22, cultural 1). At the Vinohradská point: the zone "Vinohrady, Žižkov, Vršovice" (declared by the
  city's decree of 1993-09-28). Its record (page
  `https://geoportal.npu.cz/metadataserver/record/basic/9AF3DF58-E157-4641-8D81-A1E525F0B47D`): "Památkové prvky pro
  INSPIRE", licence "Creative Commons BY-SA 4.0", "bez omezení veřejného přístupu", published 2018-12-07.
- IPR's copy, live: `GSPUB/pam/pamatky/MapServer`: layer 20 monument polygons 2,114 and layer 2 points 2,127
  (`PAMATKA`, `REJSTC`, `URL_PAM1`, `POSKYT` "NPU"), layer 5 national monuments 56 polygons, layer 7 reservations 3,
  layer 8 zones 18. Its portal item's licence is a link ("http://www.geoportalpraha.cz/cs/vydej-a-prijem"). The
  polygons mark the monument's plots or outlines, which the NPÚ points do not.
- `NPU/TematickeMapy` answers "Token Required" (live); it was left alone.

## 8. IPR eaves heights

- `GSPUB/urk/vysky/MapServer/6`, live: "Výšky obvodových linií střech", 1,512,180 lines; fields `ID_BUD`, `TYP`
  ("Strecha"), `Z_START_ABS`, `Z_START_TER`, `Z_START_REL`, `Z_END_*`, `Z_MID_*`, `AVG_SLOPE`, `UROVNE_VYSKY`.
  Sample: `ID_BUD` "211386", `Z_MID_ABS` 201.46, `Z_MID_TER` 195.03, `Z_MID_REL` 6.42, `AVG_SLOPE` 0.0, class
  "6,01 - 9,00". Description: "Střední výšky ulic vzniklé výpočtem na základě 3D modelu".
- The hosted copy `HOSTED/URK_CUR_URK_VYSKYRIMS_L/FeatureServer/0` (licence "CC BY") has the same 1,512,180 lines but
  only `objectid`, `id_poskyt`, `globalid` (live).
- The build has the LOD2 mesh itself, so it can compute eaves heights; the layer saves that and says which edge is a
  roof edge.

## 9. OSM, from the build's extract (local)

Counted with osmium over `raw/osm/praha.osm.pbf` (cut from Geofabrik's extract of 2026-11-04), building ways whose
first node lies in Prague's box: 246,806 (the extract holds 337,686 building ways, 10,178 `building:part` ways and
1,341 building relations).

| tag | ways | share |
|---|---|---|
| `ref:ruian:building` | 206,753 | 83.8 % |
| `building:ruian:type` | 204,157 | 82.7 % |
| `building:levels` | 153,556 | 62.2 % |
| `building:flats` | 138,632 | 56.2 % |
| `start_date` | 58,940 | 23.9 % |
| `roof:shape` | 28,082 | 11.4 % |
| `roof:levels` | 11,393 | 4.6 % |
| `roof:colour` | 4,834 | 2.0 % |
| `roof:material` | 3,566 | 1.4 % |
| `building:colour` | 3,423 | 1.4 % |
| `roof:orientation` | 1,935 | 0.8 % |
| `wikidata` | 1,666 | 0.7 % |
| `height` | 1,347 | 0.5 % |
| `building:material` | 526 | 0.2 % |
| `heritage` | 183 | 0.1 % |
| `building:architecture` | 168 | 0.1 % |

- `building=*`: house 29.0 %, residential 27.2 %, yes 20.8 %, garage 11.3 %, civic 1.8 %, industrial 1.7 %,
  apartments 1.5 %, …, church 175 buildings.
- `source`: "cuzk:ruian" 205,971, "cuzk:km" 24,154: the footprints and their levels, flats and types are an import
  of RÚIAN. `start_date` has 10,589 different values, mostly real dates after 2000; RÚIAN's period ends are rare
  here (1945-12-31: 472, 1919-12-31: 162), so OSM does not carry the age of old houses.
- `roof:shape`: gabled 11,060; flat 10,373; hipped 3,070; half-hipped 1,141; many 511; skillion 490; pyramidal 458;
  mansard 260. `building:colour`: 1,583 different values (white 269, sand 104, grey 77 …).
- Use: the RÚIAN code on 84 % of buildings is the cheapest join to source 4 (`buildingClass` already takes the OSM
  building under each LOD2 building's centroid). OSM's own levels add nothing over sources 1 and 4.
- taginfo's regional statistics were not used: the local extract answers for Prague alone.

## 10. Style words and landmarks

- `HOSTED/URK_CUR_URK_VYZNSTAVBYMISTA_B/FeatureServer/0`, live: 781 points; `nazev`, `nazev_alt`, `adresa`, `typ`
  (1 stavba, 2 drobná stavba, 3 část stavby, 4 prostranství, 5 soubor staveb, 6 urbanistický soubor …), `popis`,
  `pam_rejstc`. Samples: "modlitebna Bratrské jednoty baptistů", `popis` "purismus", "Na Topolce 1012/12, Podolí";
  "rodinný dům" (alt "Hruškova vila"), `popis` "funkcionalismus", "Zavadilova 1722/40, Dejvice". Licence "CC BY";
  made in 2023 from the 2008 layers of architecturally valuable and historically significant buildings (ÚAP item
  A013a).
- `HOSTED/URK_CUR_URK_CENNEURBSOUB_P/FeatureServer/0`, live: 19 polygons, the most valued modernist estates of the
  second half of the 20th century ("sídliště Nový Barrandov I.", "sídliště Petřiny"); "CC BY".
- `HOSTED/URK_CUR_URK_STAVDOMINANTY_B/FeatureServer/0`, live: 432 points of landmark buildings, no attributes.
- Wikidata, live (one count query at `https://query.wikidata.org/sparql`: items with coordinates in the box and the
  Czech heritage id P762): 2,384 items; with an image (P18) 2,325; with an architectural style (P149) 722; with an
  inception date (P571) 661; with an architect (P84) 480. The images are on Wikimedia Commons, each under its own
  licence: reference for modelling a landmark's facade by hand.

## 11. ČSÚ census 2021

- Page `https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data`: `sldb2021_obydomy_druh_obdobi.csv`
  (occupied houses by construction period and kind, 42.09 MB, 2022-11-24), `sldb2021_obydomy_podlazi_druh.csv`
  (storeys above ground, 40.12 MB, 2022-12-21), `sldb2021_obydomy_druh_zdi.csv` (wall material, 22.51 MB),
  `sldb2021_obydomy_stari.csv` (average age, 790 kB, 2024-12-06). Levels: state, cohesion region, region, district,
  ORP, Prague's administrative districts, municipality, city districts. Only `sldb2021_domy_obydlen_druh.csv` (houses
  by occupancy and kind) goes down to municipality parts and ZSJ.
- No file per house was found. RÚIAN's census-period dates (source 4) are where the census's house data surface per
  building.
- Licence, page `https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu`: "jsou
  licencovány v souladu s CC BY 4.0"; changed or derived figures must be marked as such.
- Use: the 57 districts' counts by period and storeys as a check of sources 3 and 4.

## 12. ZABAGED (ČÚZK)

- `https://ags.cuzk.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/99`, live: "Budova jednotlivá nebo blok
  budov (plocha)", fields `fid_zbg`, `jmeno`, `druhbud`. In the box: 219,661; `druhbud`: budova blíže neurčená
  212,624; rozvodna, transformovna 2,546; škola 1,358; další zdravotní a sociální zařízení 453; správní a soudní
  budova 253; kostel 225; čerpací stanice pohonných hmot 214; obchodní středisko s potravinami 213; kaple 204; …
- Sample: within 40 m of 14.4480,50.0763 one building, `druhbud` "škola".
- Little over the land use of source 6; the transformer stations and chapels are its own.

## 13. Street-level pictures

- Panoramax, live: `https://api.panoramax.xyz/api/collections?bbox=14.2244,49.9419,14.7068,50.1774&limit=1000` → 203
  sequences, `license` "CC-BY-SA-4.0" on all, 152,608 pictures in them (a sequence that only touches the box counts
  whole), first 2006-11-01, last 2026-11-27. `https://api.panoramax.xyz/api/search?bbox=14.4400,50.0740,14.4560,50.0790&limit=3`
  → 0 pictures (Vinohradská round the sample point); `…bbox=14.40,50.07,14.46,50.10&limit=5` → pictures of 2025-11
  in the centre. Coverage is patchy.
- Mapillary: its API needs a token, so nothing was queried. The OSM wiki's table
  (`https://wiki.openstreetmap.org/wiki/Street-level_imagery_services`, read through a search summary) lists its
  pictures and KartaView's as CC BY-SA.
- A share-alike licence on pictures matters only if textures are cut from them; looking at them to choose a facade
  class does not copy them. No open dataset of facade textures or colours for Prague was found.

## What could not be found or verified

1. **Facade colour and material per building:** no city-wide source. OSM has `building:colour` on 1.4 % and
   `building:material` on 0.2 % of buildings. Colour stays a palette by class and age.
2. **A licence for `Budovy3D_2020`'s attribute table** (source 2): the item's licence field is empty. The other
   IPR map services on `gs-pub.praha.eu` give a link ("http://www.geoportalpraha.cz/cs/vydej-a-prijem") instead of a
   licence name; only the `Hosted` layers say "CC BY". IPR's open-data page says "CC BY" with no version number;
   `tools/sources.py` writes "CC BY 4.0".
3. **NPÚ's licence:** "CC-BY 4.0" in the hosted service's copyright text, "Creative Commons BY-SA 4.0" in the INSPIRE
   record. Which one binds the monument points was not settled.
4. **Whether RÚIAN's basic VFR set (48 MB) holds the technical attributes** (storeys, structure, completion) or only
   the complete one (120 MB): the leaflet says the basic set holds "textové (popisné) údaje"; no file was opened. The
   building outlines are in the complete set only.
5. **Download sizes of the IPR layers:** not measured (no file fetched). Feature counts are given; the services page
   2,000 records a request.
6. **ČSÚ's geodata portal** (`https://geodata.csu.gov.cz/as/dp-gis/`): a script-built page, its dataset list could not
   be read; a guessed REST address gave 404 (curl) and Python failed on its certificate. Whether it offers the
   register of census districts and buildings per building with the census's attributes is open.
7. **Mapillary's coverage** in Prague (token needed) and its licence text from its own site.
8. **The 230,058 rows of `Budovy3D_2020` against the snapshot's 199,312 LOD2 buildings:** not reconciled. Nor whether
   `AKTUALIZAC` "200908" means August 2009.
9. **How IPR's age layer and RÚIAN's periods agree** beyond the two sample places (60 and about 50 buildings): there
   they agree on "before 1920" for most, and RÚIAN has no date for 15–23 % of the buildings.
10. **"Typologie zástavby", "Atlas 5000":** no layer of that name exists on the portal (search "typologie": 0 items;
    live, `https://mp.iprpraha.cz/portal/sharing/rest/search?q=typologie&f=json`). The Atlas application was not
    opened; the structure types of the localities (source 5) are the typology the catalogue uses.
11. **The built-up layer at the Old Town Square** (30 m round 14.4215,50.0875) returned only the 2010 polygon: the
    older years' polygons may leave squares out. Its exact rule was not read.
12. **ÚAP's raster drawings** (`GSPUB/uap/uap_platne/MapServer`, "Výkresy UAP 2020 - rastry") were not examined.
