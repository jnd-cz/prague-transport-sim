# Street objects the game does not place yet: what the sources hold (2026-12-08)

The maintainer asked on 2026-12-08 which street furniture and other objects could be placed cheaply from data, and
how detailed the sources are for them, starting with large recycling containers and traffic signs. This note lists
each source with its count, detail and licence. It also covers the survey codes and OSM tags we hold but do not place,
and a plan for traffic signs. Counted on 2026-12-08 and written up on 2026-12-18.

How each fact is known:

- **local**: counted from the pinned files of the checkout (`raw/`), for the survey's points and the local OSM extract.
  "Near the tracks" means within 60 m of the five lines' track, `features.CORRIDOR`.
- **service**: counted on a live ArcGIS service with `returnCountOnly`, or group-by statistics and at most three
  sample records. No layer was downloaded whole.
- **catalogue**: the national catalogue (NKOD) or the provider's page, read for licence and description.

Nothing was downloaded into the repo or the store. No key was used, and the public Overpass API was not called.

## What the game places now

`tools/features.py` keeps these from the archive survey (`DTMP`, code → kind): signals, light signals, stop signs,
poles, lattice masts, lights on poles and buildings, lit traffic signs (605270), warning beacons, clocks, manholes,
gutter inlets, hydrants and valve caps, phone booths, transformers and fountains. From OSM nodes it adds benches,
waste baskets, bicycle parking, post boxes, bollards and advertising columns. `tools/city_points.py` adds the
overhead wire's wall brackets (606031). `src/furniture.js` has real models for the bench, waste basket, bicycle
parking, bollard and railing. The rest are placeholders in `src/features.js`.

## Waste containers

**Sorted-waste stations** (IPR from the city's container register KSNKO, CC BY 4.0 by its catalogue entry; service):

- `https://mp.iprpraha.cz/arcgis/rest/services/Hosted/ZPK_CUR_ZPK_O_KONT_TOSTAN_B/FeatureServer/0`: 5,813 stations,
  3,438 open to all (`pristup` "volně") and 2,375 for a house's residents only.
- `.../Hosted/ZPK_CUR_ZPK_O_KONT_TOITEM_B/FeatureServer/0`: 23,455 items, one per station, waste kind and
  container type. Each item has the number of containers, and fractions mean one container split into compartments.
  Atomium rows come in 0.3/0.7 pairs (two glass colours) and GFA DUO in 0.5 pairs.
- Container types by item: 1100 normální HV 7,789; 240 normální HV 4,127; 120 normální HV 3,376; 2500 Reflex SV 2,415;
  1100 mini H SV 1,895; 3350 Atomium Reflex SV 1,098; 3000 Podzemní SV 625; 1500 M 1,5 SV 582; 3200 Schaffer SV 428;
  3300 GFA DUO SV 400; 2150 MEVA SV 294 (all for electrical waste); 2150 Reflex SV 250; 3200 Reflex SV 163.
  The number is the volume in litres. Reading the rest, `SV` (bottom emptying) is a crane-lifted bell on the
  street, and `HV` (top emptying) is a wheeled bin, mostly at residents-only stations. 135 stations have underground
  containers.
- Waste kinds: plastic 5,795, paper 5,688, coloured glass 5,235, cartons 3,011, clear glass 1,856, metal 1,576,
  electrical 294.
- **Weak point:** one point per station. An item's point is the station's (checked on station 3240), so no container
  has its own position or facing. A rule must lay them out, for example in a row along the kerb.
- Edited 2026-01-20 by the service, updated irregularly.

Compare: OSM has 329 recycling container sites near the tracks and 4,853 in Prague (local).

Golemio's `/v2/sortedwastestations` has the same stations with fill sensors. Its `/v1/bulky-waste/stations` has the
current schedule of big-volume containers. Both need a key and neither is needed to place containers. IPR's
big-volume layer (`ZPK_CUR_ZPK_O_KONT_OBJEMO_B`, 67,084 placements) ends in 2021-11 and is a schedule, not objects.
Textile and cooking-oil containers have no open data: only the collectors' web maps, and OSM's
`recycling:clothes=yes`.

## Litter bins

**TSK's bins** (`https://mp.iprpraha.cz/arcgis/rest/services/ReferencedServices/ZPK_O_OdpadKose_b/FeatureServer/0`,
provider HMP_TSK; service): 9,926 points, one per bin.

- Model, 29 codes: plastic 5,164, concrete (MEVA) 2,515, sheet metal (DP) 609, bag dispensers 560, mmcité PRAX,
  mmcité Swissbin, Špott wire and its replica, Chalupa PF220, MEVA TOPSY, IPR's sheet-metal bin and others.
- Size: 50 l 6,085, large 2,271, small 664, plus Mediabox, BigBelly and the 30–100 l classes.
- Mounting: free-standing 2,747, on a street-lamp pole 2,309, on a post 2,056, other fixed brackets 1,034, on a
  railing 626, loose post 543, in a bus shelter 299, on a sign post 279, and on a stop pole.
- The photo field is empty in every record.
- **Licence: not open.** The `ReferencedServices` folder answers without a token, but the Geoportál lists the layer as
  "Neotevřená data" of TSK, under IPR's rules for providing data (seen 2026-12-23). The sirens' layer is listed the
  same way, from the fire service. Whether the rules' point I.8 (CC BY 4.0 for download services) covers them is IPR's
  to say, before the game uses them.

The game now places 966 OSM waste baskets near the tracks, all one model. The TSK layer would give their models and
mountings, and with the mounting, which pole or railing a bin hangs on.

## Traffic signs

**What exists:**

- **TSK keeps a sign passport with numbered poles** but gives it out only on request under law 106/1999. One of its
  published replies (https://cdn.tsk-praha.cz/portal/2025/12/2025-10-22-086.pdf, 2025-10-24) answers for one pole by
  its number, from "dostupného pasportu DZ". There is no layer of it in IPR's two service folders, in NKOD (nothing from
  TSK's IČO 03447286) or in Golemio's API.
- **The survey has positions but no types.** Code 605270 (lit traffic sign) has 10,036 points city-wide and 4,749
  near the tracks (local). The game already places them, as blue placeholder poles.
- **OSM has almost no signs here.** About 30 `traffic_sign` nodes lie near the tracks, and no road near the tracks is
  tagged `priority_road` (local). The main-road sign is not in OSM.
- **OSM implies many signs** (local, road ways near the tracks):

| OSM tag | count | sign it implies |
|---|---:|---|
| `maxspeed` (50: 3,626; 30: 1,192; 20: 160) | 5,169 ways | speed limits |
| `zone:maxspeed` | 312 ways | 30 km/h zone entry and exit |
| `oneway=yes` | 5,168 ways | one-way and no-entry |
| `maxheight` / `maxweight` | 443 / 301 ways | height and weight limits |
| `highway=crossing` | about 3,900 nodes | pedestrian crossing, a pair per crossing |
| `highway=give_way` / `stop` | 252 / 38 nodes | give way, stop |
| `highway=traffic_signals` | 959 nodes | lights, and where a main road's sign usually ends |

- **ŘSD's road database** covers state roads only. Prague's streets are local roads under TSK. No open sign dataset.
- **Mapillary** has detected signs as map features with their type (`object_value`), facing (`aligned_direction`), and
  first and last seen dates, through vector tiles
  (`https://tiles.mapillary.com/maps/vtp/mly_map_feature_traffic_sign/2/{z}/{x}/{y}`, zoom 14). It needs a token.
  Its legal page puts users' content under CC BY-SA unless marked otherwise and has a special permission for deriving
  data for OSM. Whether the detections may be used in a game is not stated.
- **Panoramax** (open street imagery, CC BY-SA 4.0, readable with no account) covers central Prague: the first 100
  pictures in a 3.5 × 3.3 km box near the centre came from two series, 2025-10 and 2026-04. It has no sign detections.
- **IPR's mobile mapping** (laser scans and panoramas of all public paved streets) exists, but its page is gone and its
  terms were not found. Asking IPR about it is another way to sign types.

**Plan:**

1. Keep the survey's poles, which are already placed, and give each pole its signs by rules from OSM. Examples: a
   crossing sign at each end of a marked crossing, a speed sign where `maxspeed` changes, and a main-road sign by road
   class at unsignalled junctions.
2. Take a few hundred poles near the tracks and read their real signs from Mapillary's detections, or from Panoramax
   pictures by eye. Measure how often the rules are right, per sign kind.
3. Improve the weak rules. Record the poles we know as facts in `data/truth.json`.
4. For real data along the tram lines, ask TSK for the passport. That request is the maintainer's to make.

## Other objects with open positions

All are points, CC BY 4.0 by IPR's catalogue unless noted (service). Low effort unless noted.

| object | count | detail | address |
|---|---:|---|---|
| drinking fountains | 320 | name, operator, season | `Hosted/AGD_CUR_AGD_OCH_PITKA_B` |
| fountains | 297 | fontána, kašna or kaskáda | `Hosted/AGD_CUR_AGD_OCH_FONTANY_B` |
| street hand pumps | 94 | kind of water | `Hosted/AGD_CUR_AGD_OCH_PUMPY_B` |
| misting points | 52 | | `Hosted/AGD_CUR_AGD_OCH_MLZITKA_B` |
| public toilets | 458 | WC kiosk, a column with a toilet, metro, indoors | `Hosted/FSV_CUR_FSV_VEREJNAWC_B` |
| metro entrances | 341 | stairs, escalator and lift flags | `Hosted/DOP_CUR_DOP_PID_VSTUPY_B` |
| parking machines | 1,337 | number, street; Golemio's copy adds the machine type (key) | `Hosted/DOP_CUR_DOP_ZPS_PARKOMATY_B` |
| PID stop poles | all PID | platform code, lines; no shelter, bench or panel | `data.pid.cz/stops/json/stops.json`, CC BY |
| ticket machines | not counted | address-level positions, many indoors | `data.pid.cz/pointsOfSale/json/pointsOfSale.json`, CC BY |
| nextbike stations | 1,621 | capacity; mostly marked stands | nextbike GBFS `nextbike_tg`, CC0 |
| EV chargers | 1,065 | operator, connectors | the ministry's register via gis.brno.cz, licence not checked |
| sirens | 429 | kind, owner, on a building | `ReferencedServices/BEZ_Sireny_b`, **listed as not open** (above) |
| playgrounds | 1,772 | no equipment listed: high effort | `Hosted/FSV_CUR_RV_VYBAVENOSTVPP_B` |
| paid-parking bays | 16,876 polygons | number of spaces, zone; weekly | `Hosted/DOP_CUR_DOP_ZPS_USEKY_P` |
| no-stopping areas | 13,141 polygons | entrances, bin bays; weekly | `Hosted/DOP_CUR_DOP_ZPS_ZM_P` |

The bays and no-stopping areas are the nearest thing to road markings in open data. `Hosted/` and
`ReferencedServices/` are folders of `https://mp.iprpraha.cz/arcgis/rest/services/`.

OSM near the tracks (local; Prague in brackets): 727 memorials (3,449), 215 artworks (1,568), 408 surveillance cameras
(1,559), 271 ATMs (830), 224 parcel lockers (2,239), vending machines 567 (2,171), of them 360 for parking tickets and
147 for public-transport tickets.

## Survey codes we hold but do not place

From `DTMP_CUR_TMISZNAK_B` in the snapshot, city-wide (local). The second layer `DTMP_CUR_TMISZNAK_ADS_B` adds
administrators' points, given in brackets where it has the code.

| code | object | count |
|---|---|---:|
| 606661 | power distribution cabinet | 100,420 (+543) |
| 706661 | telecom distribution cabinet | 24,238 |
| 306661 | gas distribution box | 19,311 (+101,367) |
| 306421 | gas distribution regulator | 11,375 (+14,644) |
| 106210 | sewer ventilation shaft | 5,598 |
| 606563 | light at road level (tunnels, underpasses) | 3,972 |
| 306431 | gas network regulator | 3,234 (+102) |
| 606580 | decorative light on a plinth | 2,788 (+607) |
| 306451 | gas vent pipe | 2,191 (+54) |
| 606562 | light on a tunnel or underpass ceiling | 1,159 |
| 706790 | loudspeaker on a pole | 431 |
| 306560 | gas street lamp | 268 (+384) |
| 606692 | EV charging stand | 238 |
| 906081 | pneumatic-post manhole | 27 |

The cabinets are the largest group: boxes of known kind by every wall and kerb, at no data cost. The survey points
are positions only, with no size or facing.

The newer JVF survey packages (`raw/dtm/`, 17 districts) hold small objects near the tracks too (local). Counts:
poles of technological structures 2,864, footings and plinths 930, carriers of technical equipment 602 and roofed
structures 542. Also planting bowls 237, wells on public land 236, roofs 116, playgrounds 110, small cultural
structures 104 points and 70 outlines, and pavement lifts 94.

- **Roofed structures** are outlines. Where the surveyors described them, they name tram stop shelters, metro
  entrances and air vents, lifts down to an underpass, site huts, a covered car park and a gazebo.
- **Pavement lifts** (`Výtah v chodníku`) are points with no description, 293 in the 17 districts. By the name, they
  are lifts set into the pavement: in the centre, usually the steel hatch of a goods lift to a shop's cellar. Not
  checked on pictures.

## Not found as open data

Ad panels and billboards (only IPR's regulation polygons `URK_RegReklamy_p`; JCDecaux publishes nothing), stop
shelters, benches and information panels at PID stops, AED positions (OSM `emergency=defibrillator` is the open route),
kiosks, textile and oil containers, and public art outside Praha 12's list. Also road markings and traffic-camera
positions. The lighting list `Verejne_osvetleni_MHMP.zip` has no coordinates, per
`docs/research/prague-geodata-2026-12.md`.

## Licences to confirm

- TSK's litter bins and the sirens (`ReferencedServices`): no licence stated. The tree-height layer of #732's
  comments has none either. One question to IPR can cover all three.
- Mapillary's detections: whether they may be used in a game, beyond its CC BY-SA for users' pictures.
