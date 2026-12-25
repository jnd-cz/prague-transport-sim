# IPR Praha's catalogue of recommended street elements and its standards (#1095)

IPR's page *Katalog doporučených prvků veřejných prostranství* (https://iprpraha.cz/page/4141): the catalogue the city
council approved in 2022 (resolution 2170) and the booklets IPR wrote around it since, without official status. All
21 PDFs, each with its text layer, and the catalogue app's element table are in the reference store,
`raw/reference/ipr-katalog/` (snapshot 2026-12-06c; `raw/reference/SOURCES.md`). Private reference: no licence
cleared, so the notes paraphrase and cite pages. Read 2026-12-06 by four parallel readers, one note each; the
claims marked "checked" were confirmed against our code.

| note | documents |
|---|---|
| [tram-track-standards.md](tram-track-standards.md) | *Standardy tramvajových tratí* (v1.00, September 2026, 320 pp.) |
| [surfaces.md](surfaces.md) | BSE, BSE joint patterns, KS1, KS2, KBS, KSV, park paths, TSK's surface standards, rolling noise |
| [catalogue-kerbs-grates.md](catalogue-kerbs-grates.md) | the 2022 catalogue booklet, the element table (178 real entries of 185), the Prague kerb standard, gutter grates |
| [furniture-equipment.md](furniture-equipment.md) | *Nový městský mobiliář*, bench placement, parcel boxes, charging (ZZDI, slow chargers), the EV-ready lamp brief, drinking fountains, safety barriers |
| [standards-vs-ours.md](standards-vs-ours.md) | the notes' dimensions beside the constants in `src/` and `tools/` (#1100): 81 rows, 18 differ, 22 not drawn |

## What was used before

Only *Nový městský mobiliář*, by URL: the shelters, benches, bins, bicycle stand, bollard and railings modelled for the
game (#252, #886, #889; ASSETS.md). None of the other 20 booklets nor the element table was read or cited, and no issue
drew on them. Their topics touch open issues: platforms (#1058, #776), track styles and setts (#574, #739), the bed
widths (`tools/track_beds.py`), the overhead line's poles (#1060), crossings (#683), the feature layer's grates and
benches (#14, #889), kerbs and sidewalks (#21, #302, #556), textures (#308's line on #734), lamps (#1089).

## What they give us, most useful first

1. **Gutter grates lie across the street; they should lie along the kerb** (grate sheet p. 2; checked:
   `src/streets.js` draws a 0.62 x 0.36 m plane whose long side `yaw(heading)` turns perpendicular to the street's
   bearing). Rectangular grates 392 x 592 mm (older) or 405(430) x 530 mm in the heritage reservation and zones, square
   500 mm elsewhere. #14 holds "a grate's long side lies along its street" as done.
2. **Tram stops** (track standards pp. 150–155, 200, 208, 230–239): the boarding edge 24 cm high, 1.35 m from the
   track's axis, 67.0 m long for two trams (35.3 m for one), islands 2.38–3.75 m wide, 1:9 ramps at their ends. Ours:
   a platform strip from 1.5 m off the axis (`src/platformRules.js`, checked), stand-ins 30 m, kerb faces at the ends.
   For new and rebuilt stops; existing ones are measured where the survey has them. #1058, #776.
3. **Track band and spacing** (pp. 24–42): the band's edge 1.75 m from the axis where raised, 2.00 m behind thresholds;
   axes 3.50 m apart, 4.00 m with a pole between. `track_beds.WIDTH` for embedded track is 1.7 m (checked): an
   independent source within 5 cm. Surfaces by place: mastic asphalt, granite setts 16 x 16–32 cm, sedum or lawn,
   ballast to the sleeper tops; the standard names no panels for new track (the element table keeps BKV panels for
   bridges), while much existing track is laid in them. #574, #739.
4. **Overhead line poles** (pp. 94–131): RAL 7021 (near black), usually 8.5 m over the ground, stepped 324 / 245 /
   168 mm. Ours: one 7.4 m cylinder, 0.12–0.17 m radius, grey-green `0x4b5a4f` (`src/catenary.js`, checked); centre
   poles where the axes are 3.9–4.1 m apart. #1060.
5. **Street lamps** (EV-ready lamp brief pp. 6–13, figure only; element table V51OR–V64): swan-neck road lamps
   8.5–9.5 m, post-top about 8 m, park lamps 3.5–4 m, historic cast candelabra with a hexagonal lantern, wall lanterns;
   poles RAL 7021 city-wide, dark green in the historic centre. The archive's codes map onto these: 606570 decorative
   → candelabra, 606561 → wall lantern, 606560 → by street class. The first source for the lamp models #1089 lacked.
6. **The survey's own surface code is unread** (surfaces): `PrevazujiciPovrch` (codes 1–7, 99 unknown) is filled on
   8 % of carriageways, 6 % of sidewalks and 92 % of driveways in the 17 districts of `raw/dtm/`; no tool reads it,
   and the packages carry no code list.
7. **A place's character decides its family** (booklet pp. 10–24; TSK pp. 14–23): ÚAP 2020 localities typed by built
   structure and split by age at 1920, 1950 and 1990 give 24 characters; each has an equipment family (PRG, MOD, ODO,
   ORN), a surface family (KS1, KS2, KS3, BS-E, BS-I, PARK) and a detail family. TSK labels about 700 localities with
   one or two families (BSE first for 86 %) and gives each family's default sidewalk: limestone mosaic 6 x 6 (KS1,
   KS2), concrete 20 x 20 x 8 with granite bands (KBS), concrete 20 x 20 x 8 (BSE), granite (KSV).
8. **Kerbs** (kerb standard v1.2 pp. 5–21; booklet p. 42): always granite; OP1 32 x 24 cm the default in the old and
   compact city, OP3 25 x 20 cm after the Second World War; bus stop kerbs 16 or 20 cm high; driveway bevels at most
   12 or 8 cm. We draw no kerb top (`tools/kerbs.py` gives heights only).
9. **Benches** (bench rules pp. 4–6): back 0.5 m from the kerb, facing the walk, not the road; at a stop facing the
   track on a platform of at least 2.9 m. `tools/features.py` turns a bench toward the nearest carriageway. #14, #889.
10. **Pedestrian crossings over the track** (pp. 70–85): at least 4 m wide (5 m recommended), grey setts, tactile
    strips 80 and 40 cm. #683.
11. **Smaller:** cars' tyre noise on setts +7.5 to +8.3 dB over asphalt at 30 km/h, +2.0 dB on sawn setts (rolling
    noise p. 9; not the tram's); drinking fountains: IPR's 2019 list has 81 places, the survey 155 points (408170) to
    calibrate first; parcel lockers 2.15 m, RAL 7048 / 7044; bollard rows; the furniture's catalogue codes (P.x V44PR,
    UL.x V01PR/V02PR, UK.x V08–V10PR, US.4 V23PR, Z.x V49/V50PR) to key our models; the bench note says
    `src/benches.js` draws UL.1, UL.2 and UL.5, not UL.1–UL.3 (to check against p. 29).

Each note ends with its proposals, one line each with its lane and issue; they are on the lane lists (#732, #734).

## Drawing newly built areas by these standards

The user's idea (2026-12-06): where the survey does not yet show a new street, draw it as the catalogue says such a
place is built. The rule is the booklet's table (p. 24): place character → families → elements, with the locality from
ÚAP (to fetch) or a fallback from OSM's landuse, building form and age. The detail is in
[catalogue-kerbs-grates.md](catalogue-kerbs-grates.md) §7 and [surfaces.md](surfaces.md); the issue is #1097. The
places to try it are the 211 km of streets the archive never surveyed (#1089, docs/knowledge.md).

## The track surface maps (track standards pp. 18–22)

Four maps, all vector drawings:

| pages | what | read |
|---|---|---|
| 18–19 | *schéma kolejové sítě: povrchy a rekonstrukce*, the network as it was at 31 December 2025: each track a black hairline (its rail), its surface's colour drawn beside it on its own side, a thin colour for the surface with 49E1 rails; the years of reconstruction (figures drawn as outlines, not text) | `tools/ipr_track_scheme.py` |
| 20–21 | the recommended cover per section (*přehledová mapa*, recommendation): 13 kinds by where the track lies (in the carriageway, separate in the middle or at the side, off the street, tunnel) and its cover (cast, laid, grass, open) | not yet: for #1097 |
| 22 | existing lines and the planned ones (state, proposal, reserve, to be removed, rebuild) | not yet |

The legend of pp. 18–19, by colour (thick: the surface; thin: the same with 49E1 rails): red BKV large panels, crimson
precast concrete, light grey granite setts, cyan concrete (interlocking) pavers, blue asphalt, yellow infill panels,
green grass, black open track, brown concrete, orange drainage concrete (49E1), purple unpaved. The drawing is to
scale at the city's size: 21.4 m a point, no turn against our frame (12 termini). It is displaced locally where the
network is dense: the centre's two tracks are drawn ~50 m apart and lines up to ~100 m off. The tool fits it page by
page, then by a field of local shifts, and reads each track's colour on its own side.

**Calibrated** (`--calibrate`, 2026-12-07; the numbers and what they give the styles are in
[../track-surface-sources.md](../track-surface-sources.md), #1100):
- **Coverage:** the scheme names a class on 320 of the graph's 346 km; the rest is depots and yards. (285 km until a thin black line was read as open track on 49E1, #1100.)
- **The user's 17 track-surface answers:** the scheme agrees at 15.
- **OSM:** setts on 80 % of OSM's setts, asphalt on 73 % of OSM's asphalt.
- **The lidar:** the rails stand a median 0.18 m over the lidar's ground on the scheme's open track, 0.00-0.02 m on its paved classes and its grass.
- **The user's style marks:** grass on 4.8 of 4.8 km. Its setts never meet those marks: they predate the setts style (#574), when every paved track was marked embedded.
- **Where it adds most:** panels on 30 km, where the game draws 192; setts on 66 km, where it draws 1. Our styles have no section on 190 km of the graph.
- **Two pages:** each page's drawing holds the whole spread, clipped to its page; the tool keeps each page's own part, or the tracks near the gutter come in twice.

The maintainer judged the source (#1095): the scheme exaggerates the junctions' size and the tracks' spacing, but
is a very useful source of where each surface lies; the exact borders are refined later by reviews and orthophoto
comparisons. It is a candidate for those, and for #574's review cards where it parts from OSM or our sections. It is not a fact over the user's marks. Its output is `reports/ipr-track-scheme.json`. The strokes are in `raw/reference/ipr-katalog/derived/`, dumped once with pdf.js.

## What could not be read

The pages that are only figures were looked at as pictures on 24 December 2026; what they show of furniture, lamps,
kerbs and platforms is in [ipr-catalogue.md](../ipr-catalogue.md). Figures only: some width splits (track standards pp. 32, 82), booklet pp. 8–9, 32–41, 68–70, kerb standard pp. 11,
17, 18, grate sheet pp. 3–4, the TSK territorial maps (the drawings: [drawings.md](drawings.md)). The scheme's
reconstruction years are drawn as outlines, not text. The track standards' chapter 10 (stop signs) is missing from
v1.00, and what the 24 cm stop edge is measured from is not stated. The barriers booklet is photos only and marked not
for free distribution.
