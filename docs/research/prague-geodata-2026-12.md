# Prague geodata not used yet, or due a refresh (2026-12-07, #1100)

How to read this note. "live" means queried in the night of 6 to 7 December 2026 (from 00:40 CET on 2026-12-07) with `curl`, the address given.
"page" means read on the page named. "report" means read in the PDF named (text taken with `pdftotext`). Anything else
is marked "inferred" or "not verified". No data file was downloaded and nothing entered the store (#1100). Service hosts, shortened below:

- `S5` = `https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services` (IPR's ArcGIS Online organisation)
- `T5` = `https://tiles.arcgis.com/tiles/SBTXIEUGWbqzUecw/arcgis/rest/services`
- `MP` = `https://mp.iprpraha.cz/arcgis/rest/services/Hosted`
- `GS` = `https://gs-pub.praha.eu/imgs/rest/services`
- `AGS` = `https://ags.cuzk.gov.cz`
- `ITEM/<id>` = `https://www.arcgis.com/sharing/rest/content/items/<id>?f=json`
- `HUB` = `https://opendata.geoportalpraha.cz/api/search/v1/collections/all/items` (IPR's open-data catalogue: 230 items,
  live, `?limit=100&sortBy=-properties.modified` and `&startindex=101`, `201`)

Two corrections to what the task assumed, both from live answers:

- The building model is of **2020, not 2023**: per-building update stamps end at 2020-03 (G2). 2023 is the year the
  scene layer was cached, as `docs/knowledge.md` already says.
- IPR's 2023 lidar is **not published as a point cloud or a lidar surface model**. It is in the terrain raster (bare earth)
  and in the textured mesh (G1).

---

## G1. Heights of bridge decks and overpasses

**Answer in short.** There is no open lidar surface or classified lidar point cloud of Prague newer than ČÚZK's
scan of 2010. Three open sources hold decks and are not in the build: IPR's textured 3D mesh of summer 2023 (oblique
photogrammetry with lidar, true 3D: deck, sides, piers, what is under the deck), ČÚZK's DMP OK of June 2025 (image
matching, 0.2 m points with a "Bridge Deck" class), and ČÚZK's DMP 1G (lidar 2010, sparse). ČÚZK's new lidar
campaign (2026–2028, 15 points/m² or more) has no published product yet.

| source | what it is | flight over Prague | resolution | stated accuracy | licence | tiles, size for Prague | decks in it |
|---|---|---|---|---|---|---|---|
| IPR "Texturovaný 3D mesh" / "Fotorealistický model Prahy" | textured triangle mesh from oblique aerial images and airborne laser scanning (page) | summer 2023 (page; item snippet "léto 2023") | texture about 5 cm/px; vertex density varies (page, item) | none stated | "CC BY" (items `1d468ed856cb4361bc034863c212cba4`, `92d2d376599c4fd2b6600ed46db7402e`) | OBJ: 541 sheets, 589,231 MB in all, largest 3,130 MB (live, `S5/3D_mesh_klad`); I3S scene service: 343,296,062,468 B (item size) | yes by construction (everything seen from the air and obliquely); not sampled |
| ČÚZK DMP OK ("z obrazové korelace") | surface model by image matching of the Ortofoto ČR images (SURE Aerial), point cloud on a regular 0.2 m grid with RGB+NIR, classes 1, 2, 5, 6, 7, 9, **17 Bridge Deck**; raster 0.5 m (report, January 2026) | 2025 ("Rok aktualizace 2025", live); the images are the orthophoto's: 14, 15, 18 and 21 June 2025 over Prague (live) | LAZ 0.2 m grid; TIFF 0.5 m; ImageServer 0.5 m | **none stated** (report; a VUT Brno talk of February 2026 found decimetre biases that differ by place) | ATOM page: "Creative Commons CC-BY 4.0"; feed `rights`: "žádné podmínky neplatí" | SM5 sheets 2.5 × 2 km; 182 sheets touch Prague's bounding box; LAZ 354–373 MB a sheet (3 sheets seen: about 66 GB for 182, inferred), TIFF 60–67 MB a sheet (about 11.5 GB, inferred) | yes: points inside ZTM 5 bridge polygons are kept and classed 17 (report) |
| ČÚZK DMP 1G | lidar surface model (RIEGL LMS-Q680), irregular points: terrain points of DMR 5G plus points on buildings and vegetation (report, September 2025) | zone "Střed": 22 March to 10 October 2010 (report); "Rok aktualizace 2010" on sheet PRAH71 (live) | PRAH71: 2,027,142 points on 5 km² = 0.41 /m²; 182 sheets: 198,997,897 points (live) | mH = 0.40 m on solid surfaces ("převážně střech budov a povrchu mostovek"), 0.70 m on tree crowns, an estimate (report) | as DMP OK | SM5 sheets, LAZ; 182 sheets = 653,283,382 B (live) | the accuracy sentence names decks and the processing made a class "mostovky"; the content list names terrain, buildings and vegetation only. Not verified on a tile |
| IPR lidar point cloud 2023 | "LIDAR pointcloud 20 bodů/m2", an output of the oblique-imaging project (IPR's GIS Day talk, 15 November 2023) | 2023 | 20 points/m² | terrain model from it: "v řádu jednotek cm" (page) | not published | none found: not among the catalogue's 230 items, not among IPR's public ArcGIS Online items, not on the 3D-data pages | unknown |
| IPR DSM, native | image-matching surface model, 0.25 m, made once a year with the leaf-off orthophoto (page) | yearly; the open file is of spring 2026 | native 0.25 m; **open data only 1 m** (the build's `ipr-dsm`); a 0.25 m hillshade service exists (`GS/map/dsm_hls`, 8-bit, no heights) | none stated | "CC BY" (the 1 m file) | — | yes (already measured in `docs/knowledge.md`) |
| ČÚZK new lidar (LLS 2026+) for the ZMVP | new airborne laser scanning, 29 areas of 2,200–3,300 km², framework agreement of 16 October 2025 for three years (ZÚ talk, October 2025; leaflet, October 2026) | not known for Prague (the schedule is a picture in the leaflet) | ≥ 15 points/m² (last return); leaflet: "15-20 bodů na m2" | absolute mXY ≤ 0.20 m, mH ≤ 0.10 m (talk); "cca 10 cm" in height (leaflet) | nothing said about publishing the points | none yet; the ZMVP (LOD2 buildings, bridges) is due "k počátku roku 2030" | — |

### Queries and answers

IPR mesh.

- Page `https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model/3D-mesh`: "souvislou texturovanou trojúhelníkovou
  síť vznikající fotogrammetricky z šikmých leteckých snímků a dat leteckého laserového skenování"; "rozlišení textur
  (přibližně 5 cm/px)"; "snímkování proběhlo v létě 2023"; it holds vegetation, poles, street furniture and vehicles,
  with wires and moving objects filtered out; open data in OBJ by a sheet index of its own; download application
  `https://iprpraha.maps.arcgis.com/apps/instant/basic/index.html?appid=effad01e0b3d49a58f1d64e8a10928b4`.
- Sheet index, live: `S5/3D_mesh_klad/FeatureServer/0`, 541 polygons, S-JTSK (wkid 5514), fields `CML`, `file_name`,
  `file_size_MB`, `file_url`, `direct_download_url`, `NML_FILE`; data last edited 2025-08-18. Sample: `CML` "21-81",
  `file_name` "ML-21-81.zip", `file_size_MB` 481.34, `direct_download_url` on `iprprahaeu.sharepoint.com` (`…?download=1`).
  Statistics query (`outStatistics` sum, count, max of `file_size_MB`): `{"s": 589231.32, "n": 541, "mx": 3130.19}`.
- Catalogue record: `MP/D3M_CUR_MESHMTDT/FeatureServer/0` (1 polygon, created 2026-11-12; hub item
  `1d468ed856cb4361bc034863c212cba4`, licence "CC BY", access code `CZ-70883858-D3M_CUR.D3M_mesh`).
- Scene service, live: `T5/praha2023_merged_WM/SceneServer` (item `92d2d376599c4fd2b6600ed46db7402e`, "Texturovaný 3D
  mesh města Prahy, léto 2023", "CC BY", size 343,296,062,468 B, created 2024-02-18, modified 2026-05-15). Layer 0:
  `layerType` "IntegratedMesh", I3S 1.9, profile "meshpyramids", wkid 3857, `heightModelInfo`
  `{"heightModel": "gravity_related_height", "vertCRS": "Baltic_1957_height", "heightUnit": "meter"}`, z 167.04 to
  592.95 m, node pages of 64 nodes, textures JPEG, geometry buffers: one uncompressed (position, uv0) and one Draco.
  So single nodes can be read along the tracks, as `tools/budovy3d.py` reads the building layer, without the 589 GB.

ČÚZK DMP OK.

- Index search, live: `https://atom.cuzk.gov.cz/get.ashx?format=json&searchTerms=korelace&bbox=14.42,50.08,14.43,50.085`
  answers 10 entries, among them
  `https://openzu.cuzk.gov.cz/opendata/DMPOK-LAZ/epsg-5514/PRAH61.zip` 354,324,115 B (updated 2026-04-02), `PRAH62`
  373,221,296 B, `PRAH71` 366,948,041 B; `…/DMPOK-TIFF/epsg-5514/PRAH61.zip` 60,305,802 B, `PRAH62` 66,549,548 B,
  `PRAH71` 62,711,999 B; and ETRS89 tiles of 2 × 2 km (`epsg-3045/458_5546.zip`, updated 2026-07-10 and 07-12).
  The feed names `DMPOK-SJTSK` and `DMPOK-TIFF-SJTSK` answer 404; the files are found through the index search.
- Image service, live: `AGS/arcgis2/rest/services/dmp/ImageServer?f=json`: "DMP OK", `pixelSizeX` 0.5, F32, wkid 5514,
  vertical 8357 (Bpv), "© ČÚZK", capabilities "Catalog,Image,Metadata".
- Year, live: `AGS/arcgis/rest/services/Metadata/MapServer/19/query?geometry=-743000,-1043000&…` answers
  `{"Rok aktualizace": 2025}`. Flight days, live: layer 12 (Ortofoto ČR) grouped by `DATUM_AKTUALIZACE` over the envelope
  (-757400, -1059900, -722600, -1034100): 2025-06-14 33 sheets, 06-15 6, 06-18 22, 06-21 121; pixel "0.125".
- Report `https://geoportal.cuzk.gov.cz/Dokumenty/TECHNICKA_ZPRAVA_K_DMP_OK.pdf` (issued 27 January 2026, "po zpracování
  DMP OK z LMS 2025"): west in odd years, east in even; image GSD 0.125 m, 65 % / 35 % overlap, nadir images only; the
  points get the time of the nearest image; water is flattened from a 3D water layer (class 9); "Jako další v pořadí
  jsou klasifikovány mosty do klasifikační třídy 17 – Bridge Deck (mostovka). Klasifikace probíhá tak, že všem bodům,
  spadajícím do příslušné vektorové vrstvy, je přiřazena zmíněná klasifikační třída." (the layer is ZTM 5's bridges);
  ground is what lies within ±2 m of DMR 5G; heights Bpv (EPSG 8357); it "nahradila model odvozený z dat leteckého
  laserového skenování". No accuracy figure anywhere in it.
- Independent test (talk, `https://geodesy.fce.vutbr.cz/wp-content/uploads/sites/34/files/GNSS/Prezentace2026/07_Barta.pdf`,
  February 2026): DMP OK "bez uvedení přesnosti"; "Model je průřezově všemi lokalitami vysoce nehomogenní v
  decimetrových hodnotách"; "DMP OK je v řádově nižší geometrické kvalitě v porovnání s DMR 5G"; DMR 5G within 0.10 m
  standard deviation on its test sites.

ČÚZK DMP 1G.

- Feed, live: `https://atom.cuzk.gov.cz/DMP1G-SJTSK/DMP1G-SJTSK.xml`, "LAZ, S-JTSK … po mapových listech kladu SM5",
  updated 2023-06-12. File: `https://openzu.cuzk.cz/opendata/DMP1G/epsg-5514/PRAH61.zip` 7,549,512 B.
- Metadata, live: `AGS/arcgis/rest/services/Metadata/MapServer/21` at (-743000, -1043000): `{"Jméno listu SM5": "PRAH71",
  "Jméno souboru": "CPS.SJTSKBPV.PRAH71", "Rok aktualizace": "2010", "Velikost souboru laz [Bajt]": 7012473, "Počet bodů v
  souboru": 2027142}`; count over the envelope 182; sums `{"bytes": 653283382, "pts": 198997897}`.
- Report `https://geoportal.cuzk.gov.cz/Dokumenty/TECHNICKA_ZPRAVA_DMP_1G.pdf` (30 September 2025, titled "DMP 1G v Pásmu
  Západ do náhrady DMP OK v roce 2026"): scanned from 1,200 or 1,400 m; "Skenování pásma Střed se uskutečnilo v období od
  22. března do 10. října 2010"; "deklarovaná přesnost mH = 0,40 m na pevných plochách (převážně střech budov a povrchu
  mostovek) a mH = 0,70 m (na vrchních plochách korun stromů) odvozena kvalifikovaným odhadem"; "Výsledný DMP 1G je tedy
  tvořen sjednocením množin výškových bodů na terénu (výběr bodů z DMR 5G), na budovách a na vegetaci".
- DMR 5G for comparison, live: Metadata layer 20 at the same point: `{"Rok aktualizace": 2010}`: ČÚZK's terrain under
  Prague is still the 2010 scan. The DMR 5G and DMR 4G files were re-issued on 2026-01-19 (ATOM index).

IPR lidar.

- `HUB?q=lidar&limit=50` answers `"numberMatched":0`, and the titles of all 230 items were read: no point cloud and no
  lidar surface among them.
- Page `…/3D-model/3D-model-dtm`: "V roce 2023 byl pořízen nový DTM, pro jehož vznik byla použita nová technologie
  vyhodnocení lidarových dat s požadovanou hustotou minimálně 20 bodů na m2."
- Talk `https://storm.fsv.cvut.cz/data/files/Konference/GISday/2023_GISday_prednasky/01_IPR_jiri_ctyroky(1).pdf`:
  "Šikmé letecké snímkování. Výstupy projektu: Šikmé letecké měřické snímky; LIDAR pointcloud 20 bodů/m2; Digitální model
  terénu; Mesh texturovaný model povrchu (SLPK, 3DTiles, Obj)".
- Page `…/3D-model/3D-model-dsm`: "DSM vzniká metodou autokorelace obrazových bodů z leteckých měřických snímků. Rozlišení
  DSM je 0,25 m. … Vytváří se jedenkrát ročně spolu s aktualizací mimovegetační ortofotomapy."

ČÚZK new lidar.

- Leaflet `https://cuzk.gov.cz/Urady/Zememericky-urad/Dalsi-informace/Projekt-ZMVP-–-technicke-reseni/ZMVP_A4_2026_zakladni_info_a_technicke_reseni.aspx`
  (PDF of 2 October 2026): "data nového leteckého laserového skenování (LLS) České republiky (ČR), které se provádí s
  hustotou 15-20 bodů na m2 a přesností ve výšce cca 10 cm"; DMP OK "nově pokrývá celé území ČR od roku 2026"; "Zavedení a
  poskytování ZMVP bylo stanoveno k počátku roku 2030"; for Prague a memorandum with IPR, "směřující k jednotnému vedení a
  vytváření ZMVP na území Hlavního města Prahy"; exchange format to be based on CityGML.
- Talk `https://pagis.npu.cz/wordpress/wp-content/uploads/2025/10/20251016_DUSANEK_ZU_NPU_Becov.pdf`: scanning season
  15 October to 15 April below 900 m; "≥ 15.0 bodů/m2"; relative |ΔXY| ≤ 0.20 / |Δh| ≤ 0.08 m; absolute mXY ≤ 0.20 /
  mH ≤ 0.10 m; "29 oblastí"; LOD 2.2 buildings derived with Geoflow/Roofer.

---

## G2. Newer buildings and streets

**Answer in short.** No newer building model exists. What is newer than the 2020 model, and open: the mesh of summer
2023 (G1), the surface model of spring 2026 (in the build), IPR's two orthophotos of 2026, ČÚZK's orthophoto and DMP OK
of June 2025, and the registers that change daily (RÚIAN, ČÚZK's INSPIRE buildings), which say where a new building
stands but not its shape.

| source | what | date | resolution / count | address | licence | size |
|---|---|---|---|---|---|---|
| IPR Budovy 3D (in the build) | LOD2 model, scene layer alias `BD3_2020_mp` | per-building stamps `AKTUALIZAC`: 200908 on 202,175 buildings, 201007 on 9,428, 201109 on 4,248, 201202 on 1, 201508 on 2,550, 201612 on 2,443, **202003 on 9,213** (live) | 230,058 multipatch features | `S5/Budovy_3D_WSL1/SceneServer/layers/0` (the build's); the same model with attributes: `S5/Budovy3D_2020/FeatureServer/0` | web scene item "CC BY" | 972 MB (already held) |
| IPR orthophoto, leaf-off (in the build) | "Barevná mimovegetační ortofotomapa Prahy. Rozlišení je 7 cm/px Termíny snímkování: 7.–8. 4. 2026" (item, modified 2026-08-04) | 7–8 April 2026 | 7 cm (item); the service reports `pixelSizeX` 0.05 and its own description still says "5 cm/px … 5.3.2025, 8.3.2025, 9.3.2025 a 10.3.2025" | `GS/ort/mimovegetacni_letecke_snimkovani/ImageServer` (2,229 mosaic sheets of 625 × 500 m, S-JTSK) | "CC BY" (item `58f81453af4143b8be33d7dbab9dd387`) | read by tile |
| IPR orthophoto, summer | "Barevná ortofotomapa Prahy. Rozlišení je 10 cm/px Datum snímkování: 12.-13.8.2026" (item, modified 2026-11-26) | **12–13 August 2026** (leaf-on; newer than the leaf-off one) | 10 cm; the service description still says "8.6.2024" | `GS/ort/letecke_snimkovani/ImageServer` | "CC BY" (item `325519f7f44a4172bb0925e217be2ba7`) | read by tile |
| IPR orthophoto, infrared | "z posledního dostupného snímkování", 10 cm | not stated (item modified 2026-11-23) | 10 cm | `GS/ort/infracervene_letecke_snimkovani/ImageServer` | "CC BY" (hub) | read by tile |
| ČÚZK Ortofoto ČR | national orthophoto | Prague: 14, 15, 18, 21 June 2025 (live) | 0.125 m | view: `AGS/arcgis1/rest/services/ORTOFOTO/MapServer` (REST, WMTS, WMS); files `https://openzu.cuzk.gov.cz/opendata/ORTOFOTO/WRTO24.2025.PRAH61.zip` | ATOM page: "Creative Commons CC-BY 4.0" | 57–61 MB a SM5 sheet (3 seen) |
| IPR mesh | G1 | summer 2023 | 5 cm texture | G1 | "CC BY" | G1 |
| ČÚZK INSPIRE buildings, Praha | footprints from the cadastre and RÚIAN | file of 2026-12-04 | whole city in one file | `https://services.cuzk.gov.cz/gml/inspire/bu/epsg-5514/554782.zip` | as above | 46,834,749 B |
| RÚIAN, Praha, complete | addresses, buildings, streets, parcels | state 2026-11-30 | one file | `https://vdp.cuzk.gov.cz/vymenny_format/soucasna/20261130_OB_554782_UKSH.xml.zip` | as above | 119,898,844 B |
| IPR "Podlažnosti" | floors per building: to the eaves, in the roof, on a slope; roof shape; flag `nova_budova` ("Úprava oproti podkladu") | layer last edited 2026-07-09 | 178,775 polygons | `MP/URK_CUR_URK_SS_PODLAZNOST_P/FeatureServer/0` | "CC BY" | not measured |
| IPR "Výška obvodových linií střech" | 3D roof-edge lines "vzniklé výpočtem na základě 3D modelu" (so of the 2020 model) | layer last edited 2026-01-20 | 1,512,180 lines with z | `MP/URK_CUR_URK_VYSKYRIMS_L/FeatureServer/0` | "CC BY" | not measured |

### Queries and answers

- Scene services, live: `S5/Budovy_3D_WSL1/SceneServer?f=json` layer "Budovy 3D", alias `BD3_2020_mp`, I3S 1.9.
  `S5/Budovy_3D_WSL2/SceneServer` is **not** a second building release: its layer is "Mosty 3D" (the web scene "Budovy
  3D / Buildings 3D model", item `7e6316e95cfe4f36ae06bbfb687bf34b`, uses it for the bridges). `S5/Budovy3D_2020/SceneServer`
  is the same model in WGS 84 with attributes (alias `BD3_2020_mp_att_wgs`).
- Update stamps, live: `S5/Budovy3D_2020/FeatureServer/0/query?where=1=1&groupByFieldsForStatistics=AKTUALIZAC&outStatistics=[count]`
  answers `202003:9213 201612:2443 201508:2550 201202:1 201109:4248 201007:9428 200908:202175` (sum 230,058; layer last
  edited 2023-06-30). Other fields there: `ID_BUD`, `ML`, `ZMENA`, `TYP`, `POCET_PODLAZI`, `STRECHA`, `NOVA_BUDOVA`, `HPP`,
  `PODLAZ_CELK`, function and ownership codes.
- Page `…/3D-model/3d-model-budovy-mosty`: "Model vznikal postupně od roku 2001 do roku 2008 … Aktualizace v roce 2020 byla
  spojena i s významným zlepšením vnitřní kvality dat"; "výsledná přesnost je minimálně 0,5 m"; files by 1 : 5,000 sheets in
  SHP, multipatch, DGN, DWG, and "Od roku 2023 … v otevřeném formátu CityGML". No later update is named. IPR's talk of
  19 November 2025 (`https://www.cuzk.gov.cz/O-resortu/Nemoforum/Akce-Nemofora/Seminare/Modelovani-vystaveneho-prostredi/Nemoforum_2025_Ctyroky.aspx`)
  plans a base model in CityGML 3.0 (LOD2 buildings, bridges, trees) and a Prague supplement (LOD3 buildings, transport,
  vegetation), with no dates.
- Geoportál news `https://geoportalpraha.cz/aktuality`: 23 July 2026, a new "3D model Prahy" application with the object
  model or the mesh as its base; nothing in 2026 about a new building model or lidar.
- Orthophoto services, live: `GS/ort?f=json` lists three services (`letecke_snimkovani`, `mimovegetacni_letecke_snimkovani`,
  `infracervene_letecke_snimkovani`); capabilities "Catalog,Image,Metadata"; mosaic catalogue of the leaf-off one:
  `…/ImageServer/query?where=1=1&returnCountOnly=true` → 2229, sheet names `Bero_0_0_11` …
- Whole-city image files on IPR's open-data account (ArcGIS Online items, type "Image Collection", public, no licence
  on the items): `All.zip` 70,374,492,052 B created 2026-07-14 (item `41df81da113841fda2cdce13f5251c9f`); two `All.zip` of
  53,557,068,809 B and 52,148,374,830 B created 2026-11-21 (`a35af0fa697a46f6be65eeadeddd41f1`,
  `6e217ec034b7425bb087037496d552d2`), with one zip per sheet beside them (`Prah_9-9-44.zip` 22,555,442 B,
  `Krav_9-9-44.zip` 27,286,214 B). By their dates and sizes these are the leaf-off 2026 orthophoto and the summer 2026
  colour and infrared ones (inferred: the items carry no description).
- Other rasters in the catalogue, all derived from the 2020 building model and the terrain: "Nadmořské výšky terén a
  budovy" (item `a8b308d0fa7d48e09042596d5bb9f3d8`, 4,196,192,828 B, 1 m, F32: "výpočtem z digitálního modelu terénu a
  digitálního modelu zástavby"), "Absolutní výšky budov" (146,502,468 B), "Relativní výšky budov" (214,008,578 B, "výšky
  budov (mostů)").

---

## G3. The technical map's packages after the JVF 1.5.0.2 switch

**The index answers today exactly what it answered on 2026-12-02: the 2026-11-30 state is listed, and GeoPackage, JVF
and plain SHP have no download code.** No December state is listed.

Requests, live, 4 s apart: `https://geoportalpraha.cz/api/get-dtm-download-metadata?code=02`, `code=03`, `code=07`. Each
answered HTTP 200, `application/json`, an array of 57 districts (102,546 B, 94,539 B, 99,771 B).

| set | `platnost` | format | file name pattern | `kod_stazeni` | records | sum of `velikost` |
|---|---|---|---|---|---:|---:|
| 02 ZPS_OPL | 2026-11-30T00:00 | GPKG | `…_ZPS_OPL.gpkg.zip` | **empty string** | 57 | 126.2 MB |
| | | JVF | `…_ZPS_OPL.jvf.zip` | empty | 57 | 253.3 MB |
| | | SHP | `…_ZPS_OPL.shp.zip` | empty | 57 | 204.9 MB |
| | | SHP | `…_ZPS_OPL_tmp.shp.zip` | UUID/filename | 57 | 204.9 MB |
| | | DGN | `…_ZPS_OPL_tmp.dgn.zip` | UUID/filename | 57 | 147.1 MB |
| 03 ZPS_KR | 2026-11-30T00:00 | GPKG | `…_ZPS_KR.gpkg.zip` | **empty string** | 57 | 261.0 MB |
| | | JVF | `…_ZPS_KR.jvf.zip` | empty | 57 | 356.6 MB |
| | | SHP | `…_ZPS_KR.shp.zip` | empty | 57 | 688.9 MB |
| | | SHP | `…_ZPS_KR_tmp.shp.zip` | UUID/filename | 57 | 688.9 MB |
| | | DGN | `…_ZPS_KR_tmp.dgn.zip` | UUID/filename | 57 | 320.2 MB |
| 07 DI | 2026-11-30T00:00 | GPKG | `…_DI.gpkg.zip` | **empty string** | 57 | 29.8 MB |
| | | JVF | `…_DI.jvf.zip` | empty | 57 | 33.4 MB |
| | | SHP | `…_DI.shp.zip` | empty | 57 | 41.7 MB |
| | | SHP | `…_DI_tmp.shp.zip` | UUID/filename | 57 | 41.7 MB |
| | | DGN | `…_DI_tmp.dgn.zip` | UUID/filename | 57 | 29.5 MB |

Praha 2 (500089), as listed: `VS_CZ010_MOMC_500089_20261130_ZPS_OPL.gpkg.zip` `kod_stazeni` `''` `velikost` 2512565;
`…_ZPS_KR.gpkg.zip` `''` 5353358; `…_ZPS_OPL.jvf.zip` `''` 5052819; `…_ZPS_KR.jvf.zip` `''` 7273186; `…_DI.gpkg.zip` `''`
1025697; `…_DI.jvf.zip` `''` 1123427; `…_ZPS_OPL_tmp.shp.zip`
`628136ab-78c6-47af-9ea2-b8fcd61c0c40/VS_CZ010_MOMC_500089_20261130_ZPS_OPL_tmp.shp.zip` 3948004; `…_ZPS_KR_tmp.shp.zip`
`5e0ba5e2-…` 14161016. The GeoPackage and JVF sizes are the ones the issue recorded on 2026-12-02, so the listing has not
been regenerated since.

Not asked: the download paths (nothing was downloaded), and ČÚZK's DMVS, which DATA.md names as the place the JVF pairs
come from meanwhile. The provider's news pages (`https://portal.dtm-praha-sck.cz/archiv-zprav?typ=Praha`) render in the
browser only and gave no text to a plain request. Geoportál's news (page, 10 October 2026) only announces the switch:
intake stopped 10 November 2026 17:00, resumed 18 November 2026 23:59.

---

## G4. New on the Geoportál and in the city's catalogue for a street-level 3D city

| dataset | what | date | count | address | licence | use |
|---|---|---|---:|---|---|---|
| IPR "Stromy pro 3D model, 2D body s atributy" | **a point per tree with its height**: `vyska_ter` (ground), `vyska_abs` (top), `vyska_rel` (height) | data last edited 2023-02-15 | 2,015,944; the "nad5m" copy 1,559,460 | `S5/stromy_b_DTM_PRO_3D_2d_wgs/FeatureServer/1`; `S5/stromy_b_DTM_PRO_3D_2d_wgs_nad5m/FeatureServer/0` (also a SceneServer) | none stated on the items (public, owner an IPR staff account) | tree heights the register lacks |
| IPR "Sdílená data o zeleni - vegetační prvky - body" (in the build as `trees`) | green-space register points | edited 2026-12-04 | 358,127: Strom 308,964, Keř 48,213, Zeleň v nádobách 875, Popínavá dřevina 75; 216,180 with `id_strom` | `MP/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0` | "CC BY" | **no species, no height**: only `kod_drevin` (Jehličnatý, Listnatý, Ovocný, Smíšený, Vřesovištní), `kod_tvar` (Tvarovaný, Volně rostlý), keeper codes |
| "Preference BUS a TRAM na SSZ v Praze" | **signalled junctions** with their number, name and tram / bus priority (whether the 655 are all of Prague's is not stated) | edited 2026-12-01 | 655 points | `https://services7.arcgis.com/TFW8U4NY7aHqgcr7/arcgis/rest/services/Preference_BUS_a_TRAM_na_SSZ_v_Praze/FeatureServer/1` (layers 0, 1 and 8 each count 655; layer 3 was not counted) | none stated (item `00e51b72ec64466db1574e919a327929`, public, owner account "Saskova383", no organisation named) | signal junctions and which give trams priority (#64) |
| IPR "Protihlukové bariéry" | noise walls with height `vyska` (m) | edited 2026-01-20 | 731 lines | `MP/HM_CUR_HM_HLUKOCHR_BARIERY_L/FeatureServer/0` | "CC BY" | walls along roads and railways |
| IPR "Protihlukové valy" | noise embankments with `vyska` | edited 2026-01-20 | 61 polygons | `MP/HM_CUR_HM_HLUKOCHR_VALY_P/FeatureServer/0` | "CC BY" (hub) | few |
| IPR "Liniové překážky prostupnosti" | fences and other barriers to walking, by kind | edited 2026-07-09 | 54,631 lines: plot 52,053, ostatní 1,725, protihluková zeď 520, terénní val 217, technická překážka 60, plot pod mostem 56 | `MP/URK_CUR_URK_SS_PREKPROST_L/FeatureServer/0` | "CC BY" | fences (no height) |
| IPR "Sdílená data o zeleni - technické prvky" | objects in maintained green areas | edited 2026-12-04 | points 33,817 (Umělecký artefakt jiný 22,341, Socha 75, no kind 11,401; **0** benches, bins, lamps, poles, bollards); lines 1,800 (Oplocení 691, Opěrná zeď 97, Zábradlí 21); polygons 46,892 | `MP/OPK_CUR_OPK_SMZ_TP_B`, `_TP_L`, `_TP_P` `/FeatureServer/0` | "CC BY" | little: the code list has benches and bins, the data has none |
| "Veřejné osvětlení MHMP" | list of the lamp poles THMP keeps for the city: pole number, street name, cadastral area, parcel | file last modified 2026-06-30; "aktualizována vždy v den ukončení čtvrtletí" | not known (not downloaded) | `https://opendata-storage.praha.eu/enoproxio/Verejne_osvetleni_MHMP.zip` (CSV); documentation `https://opendata-storage.praha.eu/EVM_verejne_osvetleni/Verejne_osvetleni_MHMP_dokumentace.html` | national catalogue: terms of use matched to CC0 ("není autorskoprávně chráněnou databází", "neobsahuje autorská díla", "není chráněna zvláštním právem pořizovatele databáze") | 2,101,888 B. The published schema has **no coordinates, pole type or height** (5 fields); the documentation speaks of "druh sloupu" and GPS coordinates |
| IPR archive DTM, administrators' points (in the build) | THMP's lamps and others, "Stav k 30.6.2024, dále neaktualizované" | 2024-06-30 | 651,900; of them "silnoproud - svítidlo na stožáru" THMP 99,194, "svítidlo slav. osvět. na objektu" 1,680, "na soklu" 607, "zapínací bod veř. osvět." 1,533, "plynová lampa VO" 384, "venkovní hodiny" 269, DPP's "stožár, sloup" 7,627 | `MP/DTMP_CUR_TMISZNAK_ADS_B/FeatureServer/0` | "CC BY" | already read; position, angle and size only: no pole type or height |
| IPR "Cyklistická doprava - značky" | cycling signs | edited 2026-01-20 | 1,929 points, field `druh` | `MP/DOP_CUR_DOP_CYKLOZNACKY_B/FeatureServer/0` | "CC BY" (hub) | the only sign layer found |

Not found as open data (searched: the 230 hub items, the 217 services of `MP`, IPR's public ArcGIS Online items, an
ArcGIS Online search, the national catalogue, two web searches): TSK's passport of traffic signs ("svislé dopravní
značení"), road markings ("vodorovné dopravní značení"), signal heads, kerb lines other than the technical map's, a tree
register with species, street furniture beyond the archive's points.

### Queries and answers

- Trees with heights, live: `S5/stromy_b_DTM_PRO_3D_2d_wgs/FeatureServer?f=json` → `serviceDescription` "Stromy pro 3D model,
  2D body s atributy", one layer, id 1. `…/FeatureServer/1/query?where=1=1&returnCountOnly=true` → 2015944. Fields:
  `OBJECTID`, `id_stromu` (Integer), `vyska_ter` (Single), `vyska_abs` (Double), `vyska_rel` (Double). Sample:
  `{"id_stromu": 146155, "vyska_ter": 219.805, "vyska_abs": 222.988929275, "vyska_rel": 3.18392927538}` at S-JTSK
  (-751719.45, -1057951.65). The "nad5m" layer, sample: `{"id_stromu": 146163, "vyska_ter": 233.904, "vyska_abs":
  248.382734594, "vyska_rel": 14.4787345936}`, count 1559460. Items created 2023-02-15 and -16. How the heights were made
  is not stated (the name suggests the technical map's tree points with heights from a surface model).
- Greenery register, live: `MP/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0`: multipoint, fields `kod_sprav` (Správce),
  `kod_r_pece`, `kod_udrz`, `kod_vp` (Vegetační prvek), `kod_drevin`, `kod_zapoj`, `kod_tvar`, `kod_sk_vp`, `id_strom` ("ID strom
  v uličním stromořad"), `aktualizace`. Sample: `{"kod_udrz": 67, "aktualizace": 1739145600000, "kod_vp": 51, "kod_sprav":
  62, "id_strom": null, "kod_drevin": null, "kod_sk_vp": 50}`. Grouped count by `kod_vp`: Strom 308964, Keř 48213, Zeleň v
  nádobách 875, Popínavá dřevina 75. `where=id_strom is not null` → 216180.
- Technical elements, live: `MP/OPK_CUR_OPK_SMZ_TP_B/FeatureServer/0` count 33817; `kod_tp` list: 11 Cesta, 21 Chodník,
  31 Opěrná zeď, 41 Oplocení, 71 Schodiště, 81 Zábradlí, 91–93 art, 101–108 water, 201–210 small buildings, 301
  Informační tabule, 303 Lavička, 304 Odpadkový koš, 306 Osvětlení, 308 Sloup, stožár, 309 Sloupek, 401 Stromová mísa;
  `kod_k_mat`: Beton, Cihla, Dřevo, Kámen, Kov, Pletivo … Counts: `kod_tp=303` → 0, `304` → 0, `306` → 0, `308` → 0,
  `309` → 0, `401` → 0, `kod_tp is null` → 11401.
- Signals, live: `…/Preference_BUS_a_TRAM_na_SSZ_v_Praze/FeatureServer/1` ("Preference TRAM"), count 655, fields `SSZ`,
  `Nazev`, `Pref_BUS`, `detekce_BUS`, `typ_pref_TRAM`, `Pref_TRAM`, `stav_BUS`, `poznamka`, `vizualizace`, `vlastnik`. Sample:
  `{"SSZ": "2.013", "Nazev": "Palackého nám.", "Pref_BUS": "ANO", "detekce_BUS": "P", "typ_pref_TRAM": "P", "Pref_TRAM":
  "ANO", "stav_BUS": "ANO, vhodné optimalizovat - žlutá", "vlastnik": "Praha"}` at Web Mercator (1604557.37, 6458933.58).
  Grouped: `Pref_TRAM` ANO 244, NE 15, VYP 7, two blank, the other 387 without a value (inferred: junctions with no
  tram); `typ_pref_TRAM` P 179, A 65, "-" 15. What P and A stand for is not stated in the service.
- Noise walls, live: `MP/HM_CUR_HM_HLUKOCHR_BARIERY_L/FeatureServer/0`, count 731, fields `ulice` (Umístění), `popis`,
  `vyska` (Výška), `kat_uzemi`, `poskyt`, `id_clona`. Sample: `{"vyska": 2.5, "popis": "Pražský okruh", "ulice": "Pražský
  okruh", "id_clona": "clona-001", "kat_uzemi": "Slivenec"}`. Item `d7442b3254ef40768599f328b7f3270f`, "CC BY",
  access code `CZ-70883858-HM_CUR.HM_hlukochr_bariery_l`. Embankments: 61, sample `{"vyska": 5, "ulice": "Bucharova",
  "id_val": "VAL-01"}`.
- Barriers, live: `MP/URK_CUR_URK_SS_PREKPROST_L/FeatureServer/0`, count 54631, field `typ`: 1 plot, 2 plot pod mostem,
  3 protihluková zeď, 4 technická překážka pohybu, 6 terénní val, 7 ostatní překážka pohybu, 99 neurčeno.
- Lamps: national catalogue (SPARQL at `https://data.gov.cz/sparql`, titles matching "osv.tlen") → "Veřejné osvětlení
  MHMP", publisher HLAVNÍ MĚSTO PRAHA, dataset
  `https://data.gov.cz/zdroj/datové-sady/00064581/780644b0dc13a425afe039dac383e5b1`, quarterly, keywords "majetek",
  "lampy", "veřejné osvětlení", description "Seznam a umístění veřejného osvětlení ve správě MHMP (bez MČ)". Schema
  `https://opendata-storage.praha.eu/EVM_verejne_osvetleni/Verejne_osvetleni_schema.json`: `CISLO_SLOUP` ("6místné
  identifikační číslo, unikátní v rámci MHMP"), `NAZEV_SLOUP` ("ulice, na které je sloup umístěn + 4místné číslo ZM"),
  `KATASTRALNI_UZEMI`, `PARCELNI_CISLO`, `PODDELENI`. Documentation: "Každý sloup má svůj jednoznačný identifikátor …
  Poloha jednotlivých sloupů je určena též na základě GPS souřadnic. Souřadnice nemusí být vždy v datové sadě v danou
  chvíli k dispozici". `HEAD` of the zip: 200, `Content-Length: 2101888`, `Last-Modified: Tue, 30 Jun 2026`.
- The archive's administrators' points, live: grouped by `ctmtp_popis` and `poskyt` (43 groups), the lamp and pole rows as
  in the table; the largest others are water valves 158,586 and sewer shafts 156,036 (HMP-PVS), gas boxes 101,367.

---

## Worth storing, ranked by use

1. **IPR's mesh of summer 2023, read by node from the scene service** `T5/praha2023_merged_WM/SceneServer/layers/0`.
   "CC BY". 343 GB in all, but only the nodes along the tracks and under the bridges are needed (size not measured). The
   one open source with a deck's sides, piers and what passes under it, and with buildings newer than 2020 as they
   stood in 2023. It is photogrammetry: calibrate it against the survey's decks, as the 1 m surface was (+0.13 m there).
   The OBJ sheets (`S5/3D_mesh_klad`, 541 zips, 589 GB, on SharePoint) are the same model.
2. **ČÚZK DMP OK, LAZ, the sheets with bridges and viaducts.**
   `https://openzu.cuzk.gov.cz/opendata/DMPOK-LAZ/epsg-5514/<SM5>.zip`, about 365 MB a sheet (182 sheets over Prague's box:
   about 66 GB; the TIFF, 0.5 m, about 63 MB a sheet). ATOM: "Creative Commons CC-BY 4.0". June 2025. A second,
   independent surface to judge IPR's 2026 one on decks, with the deck points already classed (17). No stated accuracy;
   decimetre biases by place.
3. **IPR's tree points with heights**, `S5/stromy_b_DTM_PRO_3D_2d_wgs/FeatureServer/1`, 2,015,944 points, five fields: a
   few tens of MB as JSON (estimate). No licence stated: ask IPR, or treat as the Geoportál's "CC BY" only once they say so.
4. **The signalled junctions with tram priority**, `…/Preference_BUS_a_TRAM_na_SSZ_v_Praze/FeatureServer/1`, 655 points,
   well under 1 MB. No licence and no named owner: the holder has to be found before it is used (the content points to
   the city's transport organiser).
5. **Noise walls with heights**, `MP/HM_CUR_HM_HLUKOCHR_BARIERY_L` (731) and embankments `…_VALY_P` (61): "CC BY", under
   1 MB. **Barriers**, `MP/URK_CUR_URK_SS_PREKPROST_L` (54,631): "CC BY", a few MB (estimate).
6. **Building update stamps and floors**: `S5/Budovy3D_2020/FeatureServer/0` (attributes only, 230,058 rows) and
   `MP/URK_CUR_URK_SS_PODLAZNOST_P` (178,775): "CC BY"; which buildings of the model are of 2020, and floor counts for
   façades.
7. **Fresh footprints to find what the 2020 model lacks** (#986): ČÚZK's INSPIRE buildings for Praha,
   `https://services.cuzk.gov.cz/gml/inspire/bu/epsg-5514/554782.zip`, 46.8 MB, daily; or RÚIAN, 119.9 MB, monthly.
8. **IPR's summer orthophoto of 12–13 August 2026**, `GS/ort/letecke_snimkovani/ImageServer`, "CC BY", read by tile as the
   leaf-off one is: for what the April flight shows under bare trees it adds nothing; for crowns and summer textures it
   is the newest picture.
9. **The city's lamp-pole list**, `https://opendata-storage.praha.eu/enoproxio/Verejne_osvetleni_MHMP.zip`, 2.1 MB: only
   worth it if the file holds more than its schema says (look at its header first).
10. **ČÚZK DMP 1G**, 653 MB for the 182 sheets: the only open lidar surface, of 2010, 0.2–0.4 points/m², 0.40 m: low use
    beside the three above.

## What could not be found or verified

- **A lidar point cloud or lidar surface model of Prague from IPR's 2023 flight.** Not in the open-data catalogue, not
  among IPR's public ArcGIS Online items, not offered on the 3D-data pages. `https://evydej.iprpraha.cz/` (IPR's data
  desk) answered 403 to a plain request and was left alone. Whether IPR gives it on request is not known; the terrain
  article names a contact.
- **When ČÚZK's new lidar covers Prague, and whether its points will be open.** The schedule is a picture in the
  leaflet; no text source gives it.
- **Whether DMP 1G's LAZ files hold deck points**, and how DMP OK reads on a Prague bridge: no tile was downloaded, and
  `AGS/arcgis2/rest/services/{dmp,dmp1g,dmr5g}/ImageServer/getSamples` answered "403 Forbidden. Request forbidden by
  administrative rules." (not retried in another form).
- **The dates the IPR orthophoto services really serve.** The catalogue items say April 2026 (7 cm) and August 2026
  (10 cm); the services' own descriptions still say March 2025 (5 cm) and 8 June 2024. No image was fetched to settle it.
- **What the three `All.zip` image files are**: no description on the items; the assignment to the orthophotos is by date
  and size.
- **The columns of the lamp-pole CSV** beyond the five in its schema, and its row count.
- **Licences** of the tree-height layer, the mesh's sheet index and the signal layer: the items state none.
- **TSK's sign and marking passports, signal heads, a tree register with species**: no open service found. The national
  catalogue's SPARQL endpoint answered some title searches with 0 rows that should have matched ("strom" with a Prague
  publisher, though IPR's "Stromořadí" is listed there), so its negatives are weak. Golemio's catalogue was not read
  (its documentation page gave no machine-readable list to a plain request), nor the pages of TSK and THMP themselves.
- **Geoportál's own search** (`https://geoportalpraha.cz/vyhledavani?…`) and the DTM portal's news render in the browser
  only; the catalogue was read through the hub's API instead, which may list less than the site.
- **Accuracy of DMP OK and of the mesh**: neither source states one.
