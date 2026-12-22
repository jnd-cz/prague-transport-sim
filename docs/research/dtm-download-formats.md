# The regional DTM's download formats (2026-12-22, #63)

**The Geoportál's JVF links work again and our reader reads them.** Every package of every listed set has a download
code, all at the state 2026-11-30 (on 2026-12-07 GeoPackage, JVF and plain SHP had none). Praha 1's detail points
(set 1) read alike from JVF 1.5.0.2 and from the GeoPackage: 320,358 records in 3 layers, every ID and every 3D point
the same. The street survey the build uses (sets 2 and 3) is not compared in one month yet: see [Open](#open).

**Recommendation:** pin JVF for the survey from the next refresh, from ČÚZK's DMVS, as for the tracks. Until then the
GeoPackages of 2026-10-31 stay.

"Measured" is from the five links of Praha 1, set 1, four of which gave a file. "Listed" is what the index says.

## What was fetched

Praha 1 (500054), ZPS set 1, state 2026-11-30, from `https://geoportalpraha.cz/api/get-dtm-download-metadata?code=01`
on 2026-12-22. Sizes equal the index's. The files are not in `raw/` or the store.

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

What broke and is fixed in `tools/zps_jvf.py`, each with a test:

- **Set 1's texts were read as numbers**: a point's number `000000000000003` as 3, a height's label `219.60` as 219.6.
  Texts now stay as written, spaces included. On the six JVF packages of the snapshot this changes 13 descriptions,
  which no tool reads, and no geometry.
- **`--compare` took the GeoPackage's early dates for changes** and left those records out: 59,877 of 320,358 were
  compared before, all of them now. It also says which attributes differ.

For sets 2 and 3 the evidence is indirect. The snapshot's six JVF packages (Slivenec, Štěrboholy and Zličín, from DMVS)
are the same version and state, have the sizes the Geoportál now lists, and read whole: 340 layers and 255,221 records in
the six. Praha 13's November JVF matched October's GeoPackage in every layer (#715).

## The formats, for ZPS

All are in S-JTSK / Krovak East North (EPSG:5514), metres, heights in Bpv, made monthly for the state of the month's
last day. The catalogue pages of sets 1 to 4 say "Otevřená data" and "CC BY", linked to
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.en). The licence is the set's, not the format's.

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
| Gain for us | no conversion, smallest | 3D outlines, the provider's exchange format, the same as DI's, the first to be out | none | the provider's drawing key |
| Loss for us | no 3D outlines; the index had no code for it on 2 and 7 December | areas have no `ZpusobPorizeniZPS`, which no tool reads | names, types; a new reader | IDs and attributes; a new reader |

- **The 3D outline** (`Obvod3D`): all 29,697 areas of the three JVF districts have one, with a height at each vertex
  and every vertex of the 2D area's outer ring in it. The GeoPackage leaves it out and so does our reader. It could give
  a street area its heights directly instead of from the lines around it. That is untried.
- **SHP** is large because every attribute is text 254 wide, among them the geometry again (`GeometrieO`). Its texts are
  UTF-8 with no `.cpg` file to say so (on 2026-12-02 the `_tmp` copy mixed encodings).
- **Guides** on the download page: [SHP's fields](https://geoportalpraha.cz/backend/getdokument/131) and
  [DGN's drawing key](https://geoportalpraha.cz/backend/getdokument/132), both `.xlsx`.

## The other sets

Listed sizes for all 57 districts, in MB. "Page" is whether the catalogue page has a download button.

| Set | Content | Catalogue says | Page | DMVS | GPKG | JVF | SHP | DGN |
|---|---|---|---|---|---:|---:|---:|---:|
| 1 ZPS_PB | detail points | open, CC BY | yes | yes | 282 | 456 | 718 | 432 |
| 2 ZPS_OPL | derived areas | open, CC BY | yes | yes | 126 | 253 | 205 | 147 |
| 3 ZPS_KR | lines, points | open, CC BY | yes | yes | 261 | 357 | 689 | 320 |
| 4 ZPS_DOP | accompanying records | open, CC BY | yes | yes | 669 | 6 | 1,612 | 886 |
| 6 TI_ZMOPBP | technical layer with zones and plans, **public and non-public part** | not open, IPR's rules | no | no | 510 | 568 | 867 | 566 |
| 7 DI | transport layer, public part | not open, IPR's rules | no | yes | 30 | 33 | 42 | 30 |
| 8 DI_ZMOPBP | transport layer with zones and plans, **public and non-public part** | not open, IPR's rules | no | no | 34 | 37 | 46 | 34 |

- **For the railways (#65): use set 7.** `tools/dtm_di.py` reads its JVF, old and new. Its GeoPackage and SHP are new
  since December and unread. DMVS lists set 7 among the region's public data, which supports the licence reading in the
  [track source decision](../decisions/2026-10-27-track-source.md).
- **Do not fetch sets 6 and 8.** The index gives them download codes, but the provider describes them as containing
  non-public data and offers no download on their pages. Whether that is meant is the provider's to say. For the
  technical layer the build has the public map service's answers (`raw/dtm-ti-wms`).

## Why JVF from DMVS

- **It is there when needed.** The index had no GeoPackage or JVF code on 2 and 7 December, while DMVS served the new month (fetched 2026-12-03). DMVS lists three states today (2026-09-30, 10-31 and
  11-30), 285 packages each: 57 districts, sets 1, 2, 3, 4 and 7. The Geoportál lists one, and October vanished from it
  in November.
- **One format and one state for all.** Tracks are JVF already. The survey is now 17 GeoPackage districts of October and
  3 JVF districts of November.
- **Nothing the build reads is lost**, as far as measured.

It costs 157 MB more per month for our 20 districts and one conversion per package. It also needs a refresh by DMVS in
`tools/dtm_packages.py`: `--dmvs` fetches missing pairs only, and `--refresh` takes GeoPackages only.

## Open

- **The same-month check of sets 2 and 3.** Praha 1 in GPKG and JVF is 25.0 MB (3.2 + 6.7 and 6.2 + 8.9). It was not in
  the approved download, so it waits for the maintainer. The recommendation depends on it.
- The GeoPackage of set 1 is version 1.4 (`user_version` 10400), September's packages of sets 2 and 3 were 1.3.1
  (10301). `gpkg.py` reads both; whether sets 2 and 3 changed too shows in the same check.
