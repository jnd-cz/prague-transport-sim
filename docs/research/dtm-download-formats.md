# The regional DTM's download formats (2026-12-22, #63)

**The Geoportál's JVF links work again and our reader reads them.** Every package of every listed set has a download
code, all at the state 2026-11-30 (on 2026-12-07 GeoPackage, JVF and plain SHP had none). Praha 1 reads alike from JVF
1.5.0.2 and from the GeoPackage in all three survey sets: 492,141 records, every ID and every geometry the same to 1
mm, the attributes our tools read the same in every one.

**Decided (maintainer, 2026-12-23): the GeoPackage first, JVF where it is newer.** At a refresh the months of both
sources are compared (`python -I tools/dtm_packages.py --dates`) and then one is chosen. What a refresh would change:
[dtm-refresh-2026-11.md](dtm-refresh-2026-11.md).

"Measured" is from Praha 1's packages. "Listed" is what the index says.

## Do the formats hold the same?

Yes for what the build uses, no in the details around it.

| | Same as the GeoPackage | More | Less |
|---|---|---|---|
| **JVF** | objects, IDs, geometry, attributes (measured, sets 1 to 3) | the time of day of each change; a 3D outline for every area; the accompanying records (set 4) | nothing |
| **SHP** | objects and geometry (measured, points of set 1) | – | names cut to 10 characters, every value a text |
| **DGN** | the drawing | the provider's drawing key | IDs and attributes |

**Why the sizes differ.** The content is the same, the writing is not. Praha 1's detail points, 320,358 records:

| | Zipped | Unpacked | Why |
|---|---:|---:|---|
| GPKG | 8.3 MB | 45 MB | a database: a coordinate is 8 bytes, a column's name is written once |
| DGN | 13.1 MB | 23 MB | a drawing: no attributes, but the points again in a text list |
| JVF | 13.5 MB | 614 MB | text: each value stands between two tags with its name, in every record. It packs 45 to 1 |
| SHP | 21.8 MB | 1,170 MB | a table of fixed width: each text takes 254 characters, mostly spaces, and the geometry is there twice |

**What each is for.**

- **JVF** is the exchange format the decree on the technical maps prescribes. Surveyors and network owners hand in
  their changes in it and the regions pass data on in it. It is made to be complete and checkable, not to be worked
  on: a program has to read the whole file to find one street.
- **GPKG** is for GIS programs (QGIS, ArcGIS), databases and scripts: open, one file, with types and a spatial index.
  It is the best to compute from directly.
- **SHP** is the old common format of GIS programs, for tools that read nothing newer.
- **DGN** is a CAD drawing (MicroStation) for designers, who draw over the map.

For us GPKG and JVF are equal after reading: `tools/zps_jvf.py` turns a JVF package into a GeoPackage once (22 s for
Praha 1's set 1) and everything reads that. GeoPackage is smaller and needs no conversion, so it is taken first. JVF
matters when it is out earlier ([below](#geopackage-or-jvf-from-dmvs)).

**Point numbers and height labels are texts.** They are names, not amounts. `000000000000003` and `3` are two
different point numbers, and as numbers they would become one; `219.60` says the height was given to the centimetre,
`219.6` does not. The GeoPackage declares both columns as text too. Nothing is lost for computing: a point's height is
the third coordinate of its geometry, a number in every format. No tool reads the two columns.

## What was fetched

Praha 1 (500054), ZPS set 1, state 2026-11-30, from `https://geoportalpraha.cz/api/get-dtm-download-metadata?code=01`
on 2026-12-22. Sizes equal the index's. The files are not in `raw/` or the store. After the maintainer's yes of
2026-12-23: Praha 1's sets 2 and 3 in GPKG and JVF (25.0 MB) and the November JVF of sets 2, 3 and 7 for all our
districts (460 MB). Set 4 was read for Praha 1 (GPKG and JVF, 18.3 MB) and, in JVF, for our other districts (3.4 MB).

| Link on the page | File | Bytes | Result |
|---|---|---:|---|
| DGN | `…ZPS_PB_tmp.dgn.zip` | 13,089,229 | `e09884fb…` |
| GPKG | `…ZPS_PB.gpkg.zip` | 8,281,039 | `62ecdde4…` |
| JVF | `…ZPS_PB.jvf.zip` | 13,524,477 | `3f8a60b2…`, header 1.5.0.2, written 2026-12-01 |
| SHP, first link | `…ZPS_PB_tmp.shp.zip` | 21,797,495 (listed) | **HTTP 404**: "not found, or its validity has run out" |
| SHP, second link | `…ZPS_PB.shp.zip` | 21,797,495 | `08fdeadc…` |

**The two SHP links** list the same size in all 57 districts of all seven sets; only the name (`_tmp`) and the code
differ. The first is most likely the export's temporary copy: in early December it was the only one with a code, now
it has expired. Take the one without `_tmp`. DGN has only a `_tmp` link, which still worked.

## JVF against the GeoPackage

Same district, same state (`python -P -E tools/zps_jvf.py --compare JVF GPKG`):

| | Result |
|---|---|
| Layers | 3 and 3, the same names and type codes (`010000021801`, `…21901`, `…22001`) |
| Records | 280,258 + 39,919 + 181 in each, every ID in both |
| Geometry | 3D points in both, all 320,358 the same to 1 mm |
| Attributes | the same names; the same values in all but 4 records (a description's text) |
| Dates | the GeoPackage's are the **UTC day** of JVF's local time: one entered as midnight is a day early. This explains all 640,716 dates. No tool reads the survey's dates |

Sets 2 and 3, the street survey (`…_OPL` and `…_KR`, same district and state):

| | Areas (set 2) | Lines and points (set 3) |
|---|---|---|
| Layers | 50 and 50 | 88 and 88 |
| Records | 14,470 in each, every ID in both | 157,313 in each, every ID in both |
| Geometry | all the same | all the same |
| Attributes | all the same | the same in all but 2 (utility connections without `StavObjektu` in one of them) |

What broke and is fixed in `tools/zps_jvf.py`, each with a test:

- **Set 1's texts were read as numbers**: a point's number `000000000000003` as 3, a height's label `219.60` as 219.6.
  Texts now stay as written, spaces included. On the six JVF packages of the snapshot this changes 13 descriptions,
  which no tool reads, and no geometry.
- **`--compare` took the GeoPackage's early dates for changes** and left those records out: 59,877 of 320,358 were
  compared before, all of them now. It also says which attributes differ.

**Between October and November the schema changed with JVF 1.5.0.2**, in every format: areas lost `ZpusobPorizeniZPS`
(how they were surveyed), utility connections lost `ZpusobPorizeniTI` and gained a level. No tool reads the first two;
the level moves underground connections out of level 0, where they do not belong.

## The formats, for ZPS

All are in S-JTSK / Krovak East North (EPSG:5514), metres, heights in Bpv, made monthly for the state of the month's
last day. The catalogue pages of sets 1 to 4 say "Otevřená data" and "CC BY", linked to [CC BY
4.0](https://creativecommons.org/licenses/by/4.0/deed.en). The licence is the set's, not the format's.

| | GPKG | JVF 1.5.0.2 | SHP | DGN |
|---|---|---|---|---|
| Form | one SQLite file, a layer per object type | one XML file | a shapefile per object type | MicroStation V8 drawings, one per level (-3 to 3) |
| Attributes | all, typed | all, with times of day | all, as text 254 wide; names cut to 10 characters | drawing key (level, colour, cell); points also in a text list with number, height, accuracy and description, no ID |
| Areas (set 2) | 2D | 2D and a **3D outline** | not measured | not measured |
| Lines and points | 3D | 3D | points measured 3D, the same as GPKG's | the points' list has heights |
| Set 1, Praha 1: unpacked | 45 MB | 614 MB | 1,170 MB | 23 MB |
| Sets 2 + 3, our 20 districts | 278 MB | 435 MB | 639 MB | 330 MB |
| Sets 2 + 3, all 57 | 387 MB | 610 MB | 894 MB | 467 MB |
| Read today by | `gpkg.py` and everything on it | `zps_jvf.py`, converted once (22 s for set 1), then as GPKG | nothing | nothing |
| Gain for us | no conversion, smallest | the provider's exchange format, the same as DI's, the first to be out | none | the provider's drawing key |
| Loss for us | the index had no code for it on 2 and 7 December | none | names, types; a new reader | IDs and attributes; a new reader |

- **The 3D outline** (`Obvod3D`): every area has one, with a height at each vertex. The GeoPackage leaves it out and
  so does our reader. It adds nothing: at ground level it repeats the lines' heights with their errors, and on bridges
  it often has the height of the ground below
  ([measured](dtm-refresh-2026-11.md#would-jvfs-3d-outlines-make-the-heights-better)).
- **SHP** is large because every attribute is text 254 wide, among them the geometry again (`GeometrieO`). Its texts
  are UTF-8 with no `.cpg` file to say so (on 2026-12-02 the `_tmp` copy mixed encodings).
- **Guides** on the download page: [SHP's fields](https://geoportalpraha.cz/backend/getdokument/131) and [DGN's
  drawing key](https://geoportalpraha.cz/backend/getdokument/132), both `.xlsx`.

## The other sets

Listed sizes for all 57 districts, in MB. "Page" is whether the catalogue page has a download button.

| Set | Content | Catalogue says | Page | DMVS | GPKG | JVF | SHP | DGN |
|---|---|---|---|---|---:|---:|---:|---:|
| 1 ZPS_PB | detail points, spot heights on the ground | open, CC BY | yes | yes | 282 | 456 | 718 | 432 |
| 2 ZPS_OPL | derived areas | open, CC BY | yes | yes | 126 | 253 | 205 | 147 |
| 3 ZPS_KR | lines, points | open, CC BY | yes | yes | 261 | 357 | 689 | 320 |
| 4 ZPS_DOP | GPKG, SHP, DGN: sets 1 to 3 in one file; JVF: accompanying records | open, CC BY | yes | yes | 669 | 6 | 1,612 | 886 |
| 6 TI_ZMOPBP | technical layer with zones and plans, **public and non-public part** | not open, IPR's rules | no | no | 510 | 568 | 867 | 566 |
| 7 DI | transport layer, public part | not open, IPR's rules | no | yes | 30 | 33 | 42 | 30 |
| 8 DI_ZMOPBP | transport layer with zones and plans, **public and non-public part** | not open, IPR's rules | no | no | 34 | 37 | 46 | 34 |

- **Set 1** has more than the corners of set 3's lines: 39,919 spot heights in Praha 1, 8,741 of them over 1 m from
  any line. What they are worth: [the spot heights note](spot-heights-2026-12.md).
- **Set 4** is two different things. In Praha 1's GeoPackage it is all 492,141 records of sets 1 to 3 in 141 layers,
  every geometry the same. In JVF it is what the others leave out: the areas surveyed completely, by level, the last
  changes handed in (dates and job names) and the identification numbers of structures with their objects (2,609 in
  Praha 1).
- **For the railways (#65): use set 7.** `tools/dtm_di.py` reads its JVF, old and new. Its GeoPackage and SHP are new
  since December and unread. DMVS lists set 7 among the region's public data, which supports the licence reading in
  the [track source decision](../decisions/2026-10-27-track-source.md).
- **Do not fetch sets 6 and 8.** The index gives them download codes, but the provider describes them as containing
  non-public data and offers no download on their pages. Whether that is meant is the provider's to say. For the
  technical layer the build has the public map service's answers (`raw/dtm-ti-wms`).

## GeoPackage or JVF from DMVS

The GeoPackage is taken first: 157 MB less a month for our 20 districts, and no conversion. JVF is the second source:

- **It can be out earlier.** The index had no GeoPackage or JVF code on 2 and 7 December, while DMVS served the new
  month (fetched 2026-12-03).
- **It keeps older months.** DMVS lists three states today (2026-09-30, 10-31 and 11-30), 285 packages each: 57
  districts, sets 1, 2, 3, 4 and 7. The Geoportál lists one, and October vanished from it in November.
- **Nothing the build reads is lost** (measured for Praha 1, sets 1 to 3), so districts of both formats can stand side
  by side, as now: 17 of October as GeoPackage, 3 of November as JVF.

`tools/dtm_packages.py --dates` prints each source's newest month for every district held and says which is ahead. On
2026-12-23 all three have 2026-11-30. `--fetch --refresh` then takes the GeoPackages, `--fetch --dmvs --refresh` the
JVF. Either replaces the older pair, whatever its format.

## Open

- SHP and DGN of sets 2 and 3 were not fetched. Nothing depends on them.
