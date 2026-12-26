# Historic trams modelled from their type drawings

57 cars, drawn from the works' type drawings in the "Výkresy MHD" collection of the Technical Museum in Brno
(TMB, [the collection](https://sbirkytmb.museion.cz/?kolekce=150533260), read on 2026-12-24) for #1519. Nothing in the game
loads them. They wait here for a use: #1530 proposes a museum in the game.

**The drawings are kept in Brno, but the cars are nearly all Prague's.** Of the collection's 1,027 records one shows a Brno car
and nine show cars of other places. Every other whole car is Prague's, most of them built by Ringhoffer in Smíchov;
the one exception is the T4D (00613), which ČKD made for East Germany.

| Whose cars | Modelled |
|---|---|
| Prague, passenger motor cars | 18 |
| Prague, passenger trailers | 13 |
| Prague, works, goods and post cars | 16 |
| **Brno** | **1** |
| Vienna 2, Vienna–Baden 1, Copenhagen 3, Düsseldorf 1, Paris 1, a metre-gauge line 1 | 9 |

Prague's 349, 412, 2272, 723 and 1419 are not among them: they are the game's own models, with a finer build
([historic-trams.md](../historic-trams.md)). The series of 412 and 723 are here as their drawings show them.

- `cars.js`: each car's figures. `models.js`: what builds a car from them, on the game's `src/solids.js`.
- To see them: `python -P -E tools/historic_trams.py --serve`, then the list at the top left.
- `tools/test_historic_trams.py` holds them: no face without area or against its normal, the width and length of `cars.js`,
  this file's tables against it.
- A car is 900 to 5,300 triangles in one or two draws. It has no far level, no lettering, no lamps that light and no doors that move.

![Prague's motor cars](../../reviews/1519/museum-praha-motor.jpg)
![Prague's trailers](../../reviews/1519/museum-praha-trailer.jpg)
![Prague's works cars](../../reviews/1519/museum-praha-works.jpg)
![Brno's car and the other places'](../../reviews/1519/museum-elsewhere.jpg)

## What is read and what is assumed

**Read on the drawing**, by a metre grid laid over the scan, to about 0.03 m: every window, door, post and seat along the car, all
heights, axles, wheels, the ends' shape in plan. Where the drawing or the lists of cars write a length out, that figure is used.
Four scans had no scale that could be read. They are sized by one written length: 00141, 00690, 00712 and 00732.
On others no written length can be made out, so the scale is that of the sheet's own size, which can be 3 % off (349's sheet,
whose lengths are known, read 2.7 % short): 00030, 00752, 00954, 00974, 00979, 01056, 01060 and 01061. 00318 and 00404 were
off by 2.7 and 1.8 % and are corrected by the car's width and by a length that is half legible.

**Years and what became of a car** are the museum's records'. They are not checked against another source.

**Assumed:**

- **All colours but one car's.** The drawings are line drawings. Prague's passenger cars wear the red, ivory and yellow that
  349, 2272 and 1419 wear on the maintainer's photos of 2026-11-21 to 2026-12-19. Whether each series wore it in the year of its
  drawing is not checked. Works cars are a plain grey-green, the hearse and the cars of Brno and other places a plain grey: **not
  their colours**. Only the post trailer's drawing is coloured (ochre canvas, blue-grey frame).
- The collector where the drawing shows none, and everywhere the height it is raised to.
- Headlamps, handrails, step boards, springs, motors and couplers: one simple pattern for all, at the drawn heights where shown.
- The axles of 00088 (2.35 m apart, unclear on the scan). The far side of the 1946 design, which is not drawn.

## Prague: motor cars

Doors on the left of the cars of 1936 and 1937 are no mistake: traffic kept left until 1939.

| Car | Built | Drawing | Its shape |
|---|---|---|---|
| `praha-1-11` Motor cars 1–11 | 1897 | [00002](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147821290) | four axles, seven arched windows a side, lattice gates, three-sided ends. In service to 1919; trailers from 1921 |
| `praha-hlavacek-1-5` Hlaváček's line, motor cars 1–5 | 1897 | [01062](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150223151) | from the line of the Smíchov builder Hlaváček: open platforms, a lamp and a bell on brackets not drawn. In service to 1900, then the city's 167–171 |
| `praha-12-15` Motor cars 12–15 | 1897 | [00011](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147823838) | 1–11 on two axles. In service to 1919; 13–15 became the sprinklers 2502–2506 |
| `praha-18-166` Motor cars 18–31 and 122–166 | 1898–1901 | [00015](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147824174) | bogies with one large and one small wheelset. In service to 1933, some then in Plzeň |
| `praha-pohrebni` Four-axle car rebuilt as a hearse | 1917 | [00030](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147826094) | a four-axle car taken out of passenger service to carry the dead of the war's last years: boarded windows, wide openings in its sides. October 1917 to June 1919; a passenger car again in 1922 |
| `praha-173-177` Motor cars 173–177 | 1903 | [00044](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147826815) | short, wheelbase 2.8 m. Rebuilt from Hlaváček's trailers |
| `praha-178-193` Motor cars 178–193 | 1905 | [00049](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147830413) | four wide windows, open entrances, wheelbase 3.6 m. In service to 1950, most then in Košice and Olomouc |
| `praha-195-347` Motor cars 195–347 | 1910 | [00104](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147843786) | the large series before 349's; the drawing is of 1908. In service to 1963 |
| `praha-200` Saloon car 200 | 1900 | [00079](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147832213) | saloon car, as built on four axles: wide panes, folding doors. In service from 1901; on two axles since 1921 |
| `praha-276` Saloon car 276 | 1908 | [00082](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147833730) | saloon car: one door in the middle, the raised roof curving down at its ends. In service to 1951, then Ostrava |
| `praha-359-418` Motor cars 359–418 | 1920 | [00141](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147842985) | narrow and wide windows in turn, double doors, arched panes at the ends. The drawings of 1922 for the next series ([00143](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147848490), [00146](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147849856)) show the same body to a few centimetres. In service to 1965 |
| `praha-500` Open sightseeing car 500 | 1913 | [00158](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147856196) | open sightseeing car, 27 seats. In the city's tram museum since 1966 |
| `praha-dvojcity` Two-part car with a low middle entrance | 1931 | [00314](https://sbirkytmb.museion.cz/?kolekce=150533260&id=148108589) | low entrance in the middle, tapered ends. In service to 1939, then trailers |
| `praha-3005` One-direction cars 3005 and on | 1936 | [00316](https://sbirkytmb.museion.cz/?kolekce=150533260&id=148108845) | one direction, **doors on the left**. In service to 1967; one is in the TMB |
| `praha-3009` One-direction car 3009 | 1937 | [00318](https://sbirkytmb.museion.cz/?kolekce=150533260&id=148108942) | one direction, **doors on the left**, the front one in the tapered end. In service to 1966 |
| `praha-1940` One-direction car, doors on the right | 1939 | [00322](https://sbirkytmb.museion.cz/?kolekce=150533260&id=148109089) | one direction, doors on the right; the drawing is of 1940. In service to 1967 |
| `praha-navrh-1946` Design of a one-direction car with three doors | 1946 | [00404](https://sbirkytmb.museion.cz/?kolekce=150533260&id=149870210) | one direction, three double doors, by Tatra. A design, not built like this |
| `praha-krizik-15` Křižík's line, motor car 15 | 1908 | [00088](https://sbirkytmb.museion.cz/?kolekce=150533260&id=147835507) | from the Libeň line, rebuilt at Ringhoffer's: transoms over the windows, bowed ends. In service to 1915 |

## Prague: trailers

| Car | Built | Drawing | Its shape |
|---|---|---|---|
| `praha-konka-586` Open former horse car (586) | rebuilt by 1901 | [00707](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150108343) | an open horse car taken over in 1898. 1901 to 1929; 586 is kept |
| `praha-podelne-lavice` Open trailer with benches along it | undated | [00690](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150099871) | open, two benches back to back along the car |
| `praha-pricne-lavice` Open trailer with seven cross benches | undated | [00703](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150108182) | open, seven cross benches, a scalloped edge to the roof |
| `praha-krizik-otevreny` Křižík's line, open trailer | 1890 | [00728](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150109197) | his first open motor cars, of the Letná line, as he rebuilt them into trailers: six cross benches |
| `praha-letni-1921` Summer trailers made from motor cars 1–12 | 1921 | [00752](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150178629) | motor cars 1–12 with a new open body, eight cross benches. In service to 1932; two then became shops on wheels |
| `praha-krizik-1908` Open trailer of Křižík's Libeň line | undated | [00730](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150108885) | open, six cross benches, a rope along the side. The city's from 1908 to 1927 |
| `praha-krizik-zavreny` Křižík's line, closed trailer | 1897 | [00743](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150178277) | closed, open platforms with gates. The city's from 1910 to 1933 |
| `praha-konka-1898` Closed former horse car | 1898 | [00699](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150100360) | a closed horse car taken over. In service to 1930 |
| `praha-596-615` Trailers 596–615 | 1908 | [00712](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150108468) | closed, open bowed platforms. In service to 1963; 608 is in the city's tram museum |
| `praha-623-692` Trailers 623–692 | 1909 | [00732](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150109416) | three wide windows, glazed platforms. In service to 1964; 624 is in the city's tram museum |
| `praha-708-767` Trailers 708–767 (723) | 1920 | [00750](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150178558) | the series of **723**, closed platforms. In service to 1963; 728 is in the city's tram museum |
| `praha-855-1134` Trailers 855–1134 | 1925–1928 | [00803](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150186684) | steel body, doors at the ends. In service to 1973 |
| `praha-1135-1219` Trailers 1135–1219 | 1929–1931 | [00850](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150191484) | steel body, wide doors at the ends, by Ringhoffer and by the Kolín works. In service to 1973 |

Of the historic cars that run today, **723** and 412 belong to series that are here. 412 has had new bodies since a
crash in 1944, but today's windows stand as on 00141.

## Prague: works, goods and post cars

| Car | Built | Drawing | Its shape |
|---|---|---|---|
| `praha-kropici-2502` Sprinkler motor cars 2502–2506 | 1921–1922 | [00926](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150201054) | sprinkler on the underframes of 13–15, the collector on a frame over the tank. In service to 1956 |
| `praha-kropici-2501` Sprinkler trailer 2501 | 1905 | [00983](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150212758) | sprinkler trailer, 9 m³. In service to 1930 |
| `praha-pluh-2001` Snow ploughs 2001–2003 | 1899 | [00936](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150204018) | snow plough, a roof on posts over planked sides. In service to 1958 |
| `praha-pluh-2005` Snow ploughs 2005–2008 | 1907–1910 | [00940](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150204858) | snow plough with a planked cab. In service to 1953 |
| `praha-nakladni-4051` Goods motor cars 4051–4055 | 1917 | [00943](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150205042) | goods motor car, 9 m³, the collector on a portal. 1918 to 1958 |
| `praha-vyklopny-4058` Tipping motor cars 4058–4060 | 1927 | [00961](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150208786) | tipping car on Ochsner's system, a cab at each end. In service to 1979 |
| `praha-cistici-4056` Groove cleaning car 4056 | 1921 | [00954](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150208334) | rail groove cleaner by Isola of Berlin. 1922 to 1971 |
| `praha-cistici-4057` Groove cleaning car 4057 | 1925 | [00955](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150208551) | the second one, as rebuilt in 1948. In service to 1967, then Olomouc, now the TMB |
| `praha-nakladni-1001` Goods trailers 1001–1005 | 1898–1899 | [00971](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150211342) | flat goods trailer. 5003 still in use, 5001 in the city's tram museum |
| `praha-nakladni-1006` Goods trailers 1006–1010 | 1909–1910 | [00974](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150211595) | on the underframes of 167–171, Hlaváček's 1–5. In service to 1970; 5007 is in the city's tram museum |
| `praha-nakladni-1022` Goods trailers 1022–1031 | 1917 | [00986](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150212918) | goods trailer, 0.66 m sides. Some still in use, 4525 in the city's tram museum |
| `praha-popelovy-1011` Snow trailers 1011–1021, later for ash | 1902 | [00979](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150211785) | planked box on a horse car's underframe, one platform. For snow, for ash 1916 to 1925 |
| `praha-vyklopny-5032` Tipping trailers 5032–5033 | 1926 | [00995](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150213955) | tipping trailer to go with it. In service to 1978 |
| `praha-postovni-vozik` Post trailer | 1920 | [01005](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150215475) | the post's canvas-covered cart, drawn behind a tram. Through the 1920s |
| `praha-chlebovy-vozik` Bread trailer of the Odkolek bakery | 1922 | [01007](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150215549) | the Odkolek bakery's bread cart with its advertisement board. Through the 1920s |
| `praha-transformatorovy` Transformer trailer | 1919 | [01011](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150215736) | trailer for carrying transformers. 1920 to 1961 |

## Brno

The only Brno car in the collection. It is a **design** with no date, and nothing here says it was built. It is no relation of
Prague's cars: 2.54 m wide to their 2.1, for one direction, one double door in the middle of the left side only, long tapered ends.

| Car | Built | Drawing | Its shape |
|---|---|---|---|
| `brno-jednosmerny` Design of a one-direction car | undated | [01049](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222196) | Společnost brněnských pouličních elektrických drah, 36 seats |

More of Brno's own cars need another source than this collection.

## Other places

| Car | Built | Drawing | Its shape |
|---|---|---|---|
| `wien-baden` Wien–Baden: Four-axle car of the Vienna–Baden line | 1906 | [01043](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150221191) | four axles, gangways, pantograph, by Ringhoffer of Prague. The museum's title says "Baden-Baden"; the drawing is of the line from Vienna to Baden |
| `wien-motor` Wien: Two-axle motor car, glazed platforms | 1909 | [01058](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222941) | the city's own workshops at Rudolfsheim: nine windows, separate doors for getting on and off |
| `wien-trailer` Wien: Two-axle trailer | 1909 | [01060](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150223088) | the same workshops |
| `paris-trailer` Paris: Trailer on bogies, doors in the middle | 1912 | [01056](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222817) | four small axles, a low wide entrance in the middle, tapered ends |
| `metre-gauge` metre gauge: Two-axle trailer for the metre gauge | 1919 | [01061](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150223120) | the only narrow gauge here. The museum's record gives its origin as "Bremenden", which is not identified |
| `dusseldorf` Düsseldorf: Two-axle motor car | undated | [01051](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222619) | bowed ends, 18 seats |
| `kobenhavn-675-694` København: Motor cars 675–694 | 1918 | [01054](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222705) | motor car, long destination boards on the roof |
| `kobenhavn-837-876` København: Trailers 837–876 | 1919 | [01053](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222720) | closed trailer |
| `kobenhavn-aaben` København: Open trailer | 1919 | [01052](https://sbirkytmb.museion.cz/?kolekce=150533260&id=150222669) | open trailer, ten cross benches |

## Left out

- Parts, not cars: a guard from Dortmund (01050), a hand sander from Plzeň (01057), a platform from Vienna (01059), a
  cross-section from Copenhagen (01055).
- Seven designs for the cars of the Petřín funicular (01034–01040): stepped bodies, no trams.
- Prague's series that the game's own models show: 348–358 (00111, 00112, 00125) for 349, 2051–2317 (00307, 00308) for 2272, the
  trailers of 1933 to 1946 (00875, 00876, 00877) for 1419.
- Designs that differ little from what was built: motor cars without the raised roof (00108, 00109), the 1948 design (00405).
- Trailers made from motor cars 32–86 (00754): the scan is too faint. The saloon car of 1906 (00058): the record shows only a list
  of its data.
- The rail grinder of 1961 (00969), the workshop's battery shunter (00967), the rail bogies (01008, 01009), a light cart (01001).
- Cars like one that is here: plough 2004 (00937), the snow trailer with two platforms (00978), second drawings and outline sketches.
- Prague's cars of after 1950 (the T3 and its relatives, the K1 and K2 prototypes 00621 and 00622): the game's own types, or #1520's matter.

## Rights

The scans carry the museum's watermark and no open licence. Reproducing one needs the museum's consent, by the steps on its website.
So no scan, crop or tracing is kept here or anywhere in the project: only sizes read off them, and models built from those.
Lettering, crests and the bakery's advertisement are left out.
