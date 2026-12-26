# Czech railway signals: rules to place signals, blocks and routes in Prague (2026-12-23, #65)

Read on the web for the [railway operation note](railway-operation.md). [The rules a program can use](#10-rules-a-program-can-apply-to-a-bare-track-graph)
are at the end. What OSM's own signals in Prague measure is in that note.

**How sure each line is**

| Mark | Meaning |
|---|---|
| **P** | I read it in the primary document (law, SŽ rule, SŽ statement, official accident report for the place) |
| **S** | I read it only in a secondary document (thesis, study, book sample, news) |
| **M** | I measured or computed it from published positions; the source of the positions is linked |
| **U** | Not verified. General knowledge or a search snippet only |

Links in square brackets lead to the source list at the end, with the full URL.
"L direction" = from the start of the line to its end (kilometres grow). "S direction" = the other way.

**Not found free online:** the full text of SŽ D1, TNŽ 34 2620, ČSN 34 2650, and the switch speed table in SŽ S3. Where a rule comes from them, I cite who repeats it.

---

## 1. Signal types

### 1.1 What each signal protects

| Signal (Czech) | Protects | Where it stands | Mark, source |
|---|---|---|---|
| Entry (vjezdové) | The station throat and the route to the platform track | On the line, before the outermost switch (krajní výhybka) | P [v173], [tp4894b] |
| Departure (odjezdové) | The far throat and the line section behind the station | At the end of a station track, before the throat | P [v173] |
| Route signal (cestové) | A route from one part of the station to another part. It also splits long platform tracks | Between station parts, or in the middle of a platform track (Praha hl.n.) | P [v173], [era_hln] |
| Block signal (oddílové) | The next block section (prostorový oddíl) on the open line | At the section border | P [v173] |
| Covering (krycí) | A dangerous place outside a station, for example a track crossing | Before that place | U; [u_d] only lists it as a main signal |
| Distant (předvěst) | Nothing. It tells what the next main signal shows | At least the braking distance before the main signal, at most twice it | P [v173] §5(3) |
| Repeater (opakovací předvěst) | Nothing. It repeats when the main signal or distant cannot be seen in time | Between the distant and the main signal. Visible from 100 m, or 50 m if a vehicle blocks the view | P [v173] §7(4) |
| Shunting (seřaďovací) | Shunting routes; also side protection of train routes | In throats and between tracks | P [v173] §9(1) |
| Inserted (vložené) | An old way to stop trains nearer to the platform when the departure signal is far away | Smíchov, Bubny in the past. No longer built | S [u_d] |

In automatic block every block signal is also the distant of the next one. So it needs no separate distants. **P** [v173], [ts1_2012].

### 1.2 Distances

| Rule | Number | Mark, source |
|---|---|---|
| Braking distance (zábrzdná vzdálenost), set per line | 400, 700 or 1000 m | P [v173] §8 |
| Distant to main signal | 1× to 2× braking distance | P [v173] §5(3) |
| Automatic block, signal to next signal | at least 1000 m; lines up to 80 km/h at least 700 m; at most 2 × 1000 m | P [ts1_2012], [v173] §5(3) |
| Over 120 km/h | braking over two sections, each at least 1000 m | P [ts1_2012] |
| Old four-aspect block (no longer designed) | at least 500 m | P [ts6_2008], [v173] |
| Braking distance in Prague | 700 m on most lines; 1000 m Praha–Kralupy; 400 m Vršovice–Záběhlice (before the rebuild) | S [upce_b] |
| Braking distance hl.n.–Smíchov | 700 m | S [vyton] |
| Sighting distance (dohlednost) of main signals and distants | at least 100 m from a standing cab, and at least 12 s at line speed. 7 s is enough with distance boards, at the end of a station track, or with cab signalling | P [v173] §7(1) |
| Example | 80 km/h: 267 m for 12 s, 156 m for 7 s | P [e_male2] |
| Distance boards before a main signal without its own distant (black boards with 3, 2, 1 white triangles) | 300 / 200 / 100 m; with 400 m braking distance 225 / 150 / 75 m | P [o14_7311] |
| Measured at Malešice | 241 / 159 / 84 m | P [e_male2] |

### 1.3 Distance from switches

"Fouling point" (námezník) is the mark between two joining tracks. A vehicle past it blocks the other track.

| Case | Number | Mark, source |
|---|---|---|
| Departure or route signal **before a trailing switch** (the track joins others, so the fouling point matters) | **15–67 m, median 22 m** before the fouling point (21 station tracks) | M from [u_c] Annex D |
| Departure or route signal **before a facing switch** (tongue tip first) | **1–14 m, median 3.5 m** before the tip (6 tracks) | M from [u_c] Annex D |
| Praha hl.n., signal Lc26b | right of track, 15 m from the fouling point of switch 59 | P [era_hln] |
| Border of a track section behind the last facing switch | 20 m from the fouling point | P [ztp1510] (cancelled 2025, still a good guide) |
| ETCS stop marker before the first facing switch | at least 20 m | P [ztp1510], [o14_7311] 4.7.7 |
| ETCS stop marker after a facing switch | at least 100 m behind that switch's fouling point | P [o14_7311] |
| **Entry signal before the outermost switch** | No rule text found. Measured: 174 m, 239 m, 367 m | P for the places [pr_jih], [e_vrs] |
| Board "end of shunting" (označník), between entry signal and outermost switch | 51–55 m behind the entry signal | P [pr_jih] |
| Entry signal to the first departure signal behind the throat | 433–1165 m, median 695 m (12 throats) | M from [u_c] Annex F |
| Departure signal past the platform end | 5–116 m in most stations. Up to 440 m at corridor stations with long tracks | M from [u_c] Annex F |

The "M" numbers come from a thesis that lists all main signals and station tracks between Benešov and Vršovice from the station rules (2017). I halved the difference "length between fouling points minus length between signals".

### 1.4 Side of the track

- Right of the track or above it, seen by the driver. **P** [o14_7311].
- Left only for the left outer track of a line with two or more tracks, on the open line. **P** [o14_7311].
- Marker boards: lower edge at least 2.3 m, upper edge at most 6.3 m above the rail. **P** [o14_7311]. This is for ETCS markers. I did not find the height of light signals in a rule.

---

## 2. Block systems

### 2.1 Types

| Type | How it works | Capacity |
|---|---|---|
| Three-aspect automatic block, AB3 (trojznakový automatický blok) | Section borders with signals; each signal follows the track sections behind it | Several trains between two stations |
| Automatic "hradlo", AH (automatické hradlo) | The free line is checked by axle counters. One section between stations, or two with one block signal | 1–2 trains between two stations |
| Semi-automatic block (hradlový / reléový poloautoblok) | Staff ask for and give consent | 1 train per section |
| Telephone (telefonické dorozumívání) | Staff agree by telephone. A backup when the block fails | 1 train between stations |

Sources: [v173] **P**, [upce_e] **S**.

### 2.2 Aspects of the three-aspect rule

Red = the section behind the signal is not free. Yellow = one section is free. Green = two or more are free. **P** [ts6_2008].

### 2.3 Which Prague line has what

SŽ map M08, state 13 November 2024. **P** [cap2026].

| Line | Block |
|---|---|
| Kralupy – Bubeneč – Stromovka – Holešovice – Rokytka – Balabenka / Libeň | AB3, both directions |
| hl.n. – Balabenka – Libeň / Vysočany | AB3 |
| Masarykovo – Hrabovka – Sluncová – Balabenka – Libeň | AB3 |
| Vysočany – Skály – Horní Počernice – Čelákovice | AB3 |
| Libeň – Běchovice – Blatov – Poříčany | AB3 |
| Běchovice – Malešice; Malešice – Zahradní Město; Malešice – Hostivař | AB3 |
| Zahradní Město – Hostivař – Uhříněves – Čerčany | AB3 |
| Smíchov – Závodiště – Radotín | AB3 |
| Vršovice – Kačerov – Krč – Tunel – Závodiště | AB3 |
| **hl.n. – Vyšehrad – Smíchov** | AH |
| **hl.n. – Vršovice – Eden – Zahradní Město** | AH |
| Vršovice – Vyšehrad; Vršovice – Praha jih; Zahradní Město – Kačerov | AH |
| Stromovka – Bubny – Masarykovo / Hrabovka; Bubny – Dejvice – Hostivice | AH |
| Libeň – Vysočany; Libeň – Malešice | AH, single track |
| Skály – Satalice – Neratovice; Smíchov – Hostivice; Smíchov – Rudná; Krč – Braník – Vrané | AH |
| Radotín – Zadní Třebaň | semi-automatic block (rebuild planned) |

The old national cab signal (LS) is on the corridor lines, but not on hl.n.–Smíchov–Radotín, Bubny, Krč and Dejvice. **P** [cap2026] map M09.

### 2.4 Section lengths

| What | Number | Mark, source |
|---|---|---|
| Benešov–Hostivař, AB3, 48 sections | min **1007 m**, median **1216 m**, mean 1285 m, max **1857 m** | M from [u_c] Annex F |
| hl.n.–Smíchov, signals towards Smíchov | km 0.800, 2.187, 3.319, 4.167 | S [vyton] |
| hl.n.–Smíchov, signals towards hl.n. | km 0.802, 1.567, 2.676, 3.499, 4.079 | S [vyton] |
| AH line longer than about 6 km | split into two sections by one block signal | S [upce_e] |
| ETCS section on lines over 60 km/h | at most 3000 m; at least 400 m on the open line | P [o14_7311] |

### 2.5 Headway

| Line or case | Headway | Mark, source |
|---|---|---|
| hl.n.–Smíchov, shortest planned | **4.0 min** | S [vyton] |
| hl.n.–Smíchov with ETCS or closer signals | 1.8–2.7 min line occupation per train, 18–20 trains/h | S [vyton] |
| Benešov–Praha (AB3) | 1.5 min (stopping train after an express) to 5 min; usually 3–5 | S [u_c] |
| Smíchov–Radotín (before the rebuild) | 2.5–5.5 min | S [upce_b] |
| Rule: how far apart | two block sections of braking distance (2 × 700 m; 2 × 400 m) | S [vyton] |

My calculation (**M**): the second train sees only green if two sections plus the length of the first train are free, plus 12 s sighting. With 1200 m sections and a 200 m train this gives about 1.8 min at 100 km/h and 1.2 min at 160 km/h. With 1000 m sections at 60 km/h it is 2.4 min. Stops at platforms add the rest.

---

## 3. What the driver sees

Two lights can be lit. **The lower part tells the speed now. The upper light tells what the next main signal wants.** All from [ts6_2008] and [v173], **P**.

### 3.1 Lower part: speed from this signal on

| Speed (km/h) | Lower part |
|---|---|
| line speed | nothing |
| 30 | yellow light + white "3" |
| 40 | yellow light |
| 50 | yellow light + "5" |
| 60 | yellow light + one yellow bar |
| 70 | yellow light + "7" |
| 80 | yellow light + one green bar |
| 90 | yellow light + "9" |
| 100 | yellow light + two green bars |
| 110 | yellow light + "11" |
| 120 | yellow light + "12" |

The speed applies in the whole switch zone behind the signal, until the end of the train has passed the last switch. It is never more than the line speed. **P** [v173] §1 t), §5(4). Under ETCS the limit applies only at the switch that needs it. **P** [kapstr].

### 3.2 Upper light: the next signal

| Next signal shows | Upper light here | Name |
|---|---|---|
| Stop, calling-on, or dark | steady yellow | Výstraha |
| 30, 40 or 50 | slow flashing yellow | Očekávejte 40 |
| 60 or 70 | fast flashing yellow | Očekávejte 60 |
| 80 or 90 | slow flashing green | Očekávejte 80 |
| 100 or 110 | fast flashing green | Očekávejte 100 |
| 120 | fast flashing green + yellow "12" | Očekávejte 120 |
| line speed | steady green | Volno |

### 3.3 Whole signal, compact table for a program

| State | Lights |
|---|---|
| Stop (Stůj) | red |
| Clear, next clear | green |
| Clear, next stop | yellow |
| 40 now, next stop | yellow above, yellow below |
| 40 now, next line speed | green above, yellow below |
| 60 now, next stop | yellow above, yellow below + yellow bar |
| 80 now, next line speed | green above, yellow below + green bar |
| Clear now, next 40 | slow flashing yellow |
| Clear now, next 80 | slow flashing green |
| Calling-on (Přivolávací návěst) | red + slow flashing white. Drive on sight |
| Entry on an occupied track (Jízda podle rozhledových poměrů) | yellow above, slow flashing white below; + yellow for 40. The signal before shows yellow. **P** [ts5_2010] |
| Next signal nearer than the braking distance | the same lights + steady white |
| Repeater | the same light as the main signal + steady white |
| Separate distant | only the upper light: yellow or green, steady or flashing. Never red |
| Shunting forbidden / allowed | blue / white |
| Signal dark or unclear | treat as the most restrictive |

A main signal shows at most three lights. If three, one is white. If the next signal is dark, this one shows red instead of a permissive light that needs it. **P** [v173] §6, [ts6_2008].

Block signals of AB3 on the open line use only red, yellow and green, plus the flashing lights at the last one before a station entry. (The second half is **M**: it follows from the table above.)

---

## 4. Names and numbers

### 4.1 Signals

Letter: **L** for the L direction (kilometres grow), **S** for the S direction. **P** [o14_7311] 4.10.2.

| Signal | Name | Examples | Mark, source |
|---|---|---|---|
| Entry, single track | L or S | L, S | P [o14_7311] |
| Entry, more line tracks | line track + letter | 1L, 2L, 1S, 2S, 201S | P [o14_7311] |
| Entry from a side line | letter(s) of the neighbour station + L or S | KS, HS, 1MS | P [o14_7311]; S [u_c] |
| Departure | letter + station track | S1, L2, S102, L3a | P [o14_7311] |
| Route signal | Lc or Sc + station track (+ part) | Sc1, Lc26b, Sc302 | P [o14_7311], [era_hln] |
| Automatic block, existing style | line track – hectometre. **Odd number = L direction, even = S direction** | 1-1361 at km 136.030; 2-1362 at km 136.280 | S [u_c] |
| Automatic "hradlo" block | line track + Lo or So | 1Lo, 2So | S [u_c] |
| New style of block markers | track + Lo/So + dash + nearest odd (L) or even (S) hectometre | 2Lo-111, 2So-3502 | P [o14_7311] |
| Separate distant | Př + name of its main signal | Př 1S, Př 1Lo | S [u_c] |
| Shunting | Se + number, from the start of the line to its end | Se5, Se43 | P [o14_7311] 4.3; S [u_c] |

I checked the block rule on all 70 block signals between Benešov and Hostivař ([u_c] Annex F). Number = kilometre × 10, rounded to the nearest odd or even number. It is exact for 63. The other 7 are near ties and took the neighbour number.

### 4.2 Tracks

| Rule | Mark, source |
|---|---|
| The main station track is 1. On a line with more tracks the main tracks have the same numbers as the line tracks (1 and 2) | S [u_info], which repeats SŽ D1 part one |
| Looking from the start to the end of the line, **odd numbers are on the left, even on the right** | S [u_info]; agrees with the SŽ plan of hl.n. [pretiz] **P** |
| Numbers grow outwards from the main tracks: 1, 3, 5, 7… and 2, 4, 6, 8… | S, forum only [poradte]; agrees with [u_c] |
| A track split into parts gets a, b, c: 26 and 26b, 1 and 1a | P [era_hln]; S [u_c] |
| Other parts of a station use hundreds: 101, 102, 201, 202 | S [u_c]; P for switches [o14_7311] 4.3 |
| No number repeats inside one station | P [v173] §4(1) |
| Track 0 exists where a track lies between 1 and 2 (Senohraby, Uhříněves) | S [u_c] |

### 4.3 Switches

Numbered from the start of the line to its end. Hundreds for other station parts. **P** [o14_7311] 4.3. (Example: Hostivař switches 6–21, Vršovice 18–70. **S** [u_c].)

### 4.4 Platforms and what passengers hear

There are **two systems** today.

| | Old system | New system (SŽ directive SM118) |
|---|---|---|
| Platform | numbered from the station building: 1, 2, 3 | not shown first |
| "Kolej" for passengers | the **service** track number (kolej 26) | the **platform edge** number, 1, 2, 3… counted from the main entrance. Side bays first |
| Position on the platform | north / south part, 1A / 1B | sectors A, B, C… left to right seen from the entrance. A board about every 50 m |
| When | stations not yet rebuilt | new and rebuilt stations with platforms of at least 100 m for sectors |
| Source | S [u_info] | **P** [orient6] |

- The announcement names the platform number, then the track number, then the sectors ("nástupiště 4, kolej 7, sektor A–C"). S [u_info], which repeats the SŽ announcement directive SM100.
- So the passenger "kolej" and the service track number can differ. Keep **both** in the data: `service_track` and `passenger_track`.
- Pardubice changed to edge numbers 1–11 on 15 December 2023. **U**, snippet of a leaflet [pardubice].
- **Praha hl.n. has not changed.** A 2025 thesis shows edge numbers 1–16 only as a possible future, with a new information system. S [u_info]. I found no news of a new numbering in 2026. From 13 December 2026 trains there have fixed platforms. S [energo].

---

## 5. Speeds

### 5.1 Diverging speed by switch shape

The rule behind the table: in a switch with a fixed frog the missing cant (nedostatek převýšení) is at most 100 mm. So **v = √(R × 100 / 11.8)**, v in km/h, R in m, rounded down. Formula and limit: S [plasek], a VUT lecture on ČSN 73 6360.

| Switch | Radius | Formula | Speed in use | Mark for the speed |
|---|---|---|---|---|
| 1:7.5-150 | 150 m | 35.7 | 35 | M; type exists, P [vd5] |
| **1:9-190** | 190 m | 40.1 | **40** | S [kniha]; P for hl.n. switch 8 and Malešice 9 [e_hln16], [e_male] |
| **1:9-300** | 300 m | 50.4 | **50** | M only. Two real ones are limited to 40 for other reasons: P [e_male2], [e_mas] |
| **1:11-300** | 300 m | 50.4 | **50** | M only |
| **1:12-500** | 500 m | 65.1 | **60** (65 possible) | S [kniha], [vyton] |
| **1:14-760** | 760 m | 80.3 | **80** | M; U from a Polish snippet [pg] |
| **1:18.5-1200** | 1200 m | 100.8 | **100** | S [kniha] |
| 1:26.5-2500 | 2500 m | 145 | 120 | S [kniha] |

Law: in main tracks the diverging speed must be at least 50 km/h where the line speed is 50 or more, and at least 40 elsewhere. **P** [v177] §19(2). This is for new works. Old 1:9-190 switches with 40 are still in use at hl.n.

### 5.2 Speed into stations

| Station | Speed | Mark, source |
|---|---|---|
| Praha hl.n., south throat | 40 over 1:9-190 switches | P [e_hln16] |
| Praha hl.n.–Vršovice | 55–60 (four tracks, 2020) | P [tp4404] |
| Masarykovo, before the rebuild | 40 | P [e_mas] |
| Masarykovo, after the rebuild | up to 60 from Libeň into tracks 1 and 2; 45 from the viaduct into tracks 7, 8, 9 | P [masar] |
| Smíchov | 60 on the line hl.n.–Smíchov today | P [cap2026] |
| Smíchov, after the rebuild | 60–130 on the line in the project | P [smich] |
| Blind track (kusá), Hostivař track 4 | entry at most 20 | S [u_c] |

### 5.3 Line speed limits

Highest speed in SŽ Annex E. It is the maximum on the section, not everywhere. **P** [cap2026].

| Section | km/h | Section | km/h |
|---|---|---|---|
| Kolín–Libeň | 160 | hl.n.–Smíchov | 60 |
| Benešov–Uhříněves–Zahradní Město–Vršovice | 160 | Smíchov–Radotín | 100 (140 planned, [f_rad]) |
| Libeň–hl.n. | 110 | Radotín–Beroun | 100 |
| Libeň–Masarykovo | 110 | Vršovice–hl.n. | 100 |
| Balabenka–Masarykovo | 100 | Balabenka–hl.n. | 100 |
| Stromovka–Kralupy | 120 | Lysá–Vysočany | 100 |
| Libeň–Holešovice Stromovka | 80 | Libeň–Vysočany | 80 |
| Balabenka–Holešovice Rokytka | 80 | Malešice links | 80 |
| Masarykovo–Bubny–Stromovka | 80 | Bubny–Ruzyně | 80 |
| Masarykovo Hrabovka–Viadukt | 40 | Vršovice–Vyšehrad, Vršovice–Praha jih | 40 |
| Zahradní Město–Krč–Závodiště | 75 | Krč–Vršovice | 80 |
| Smíchov–Hostivice, Smíchov–Rudná | 70 | Čerčany–Krč | 80 |

Speed boards (rychlostník): a lower speed starts at the board. A higher speed starts when the **end** of the train has passed it. The warning board (předvěstník) stands at least 300 m before (up to 60 km/h), 700 m (up to 100) or 1000 m (up to 160). **P** [v173] Annex 1.

---

## 6. ETCS in Prague

"Exclusive" (výhradní provoz) = only trains with working ETCS may run. All dates from SŽ Annex G of the 2026 statement, **P** [cap2026]. It is a plan. I did not find an SŽ report that each step really happened.

| Exclusive from | Sections in Prague | Light signals |
|---|---|---|
| before the 2026 timetable (the first big step in the country was January 2025, P [etcs25]) | Kolín–Libeň, Blatov–Běchovice | stay |
| 14 Dec 2025 | Libeň–Holešovice Stromovka–Kralupy; Libeň–Malešice; Běchovice–Malešice | stay |
| **13 Dec 2026** | Benešov–Uhříněves–Hostivař–Zahradní Město; Hostivař–Malešice | stay |
| 2026, at the latest 13 Dec | Bubny–Stromovka | **none** |
| 12 Dec 2027 | Zahradní Město–Vršovice; Malešice–Zahradní Město; Lysá–Skály | stay |
| 2027, at the latest 12 Dec | Masarykovo: to Libeň, Balabenka, Viadukt, Bubny | **none** |
| 9 Dec 2029 | Radotín–Beroun | stay |
| 2029, at the latest 9 Dec | **Libeň–hl.n.**; Balabenka–Rokytka; Libeň–Vysočany; Bubny–Ruzyně | **none** |
| 2030 | hl.n.–Vršovice, hl.n.–Balabenka, **hl.n.–Smíchov**, Smíchov–Radotín, Krč lines | not stated |

- The passenger operator page confirms ETCS as standard on Praha–Tábor–České Budějovice from 13 December 2026. S [pid_gvd].
- News says ETCS at Masarykovo in 2028, one year later than the statement. S [ctk_mas].
- An SŽ talk from 2026 shows Bubny in grey. So Bubny–Stromovka may be late. **P** but unclear [konopac26].
- **Praha hl.n., Smíchov, Vršovice, Vysočany and Masarykovo work with light signals now.** That is most of what a player would see.

What changes for the driver:

- Signals stay on most lines. They still show aspects. The driver follows the speed on the cab display. **P** [cap2026], [v173] §9(5).
- New boards: stop marker (stop značka) and location marker (lokalizační značka), 500 × 500 mm. They stand where a main signal would stand and have the same names. **P** [o14_7311].
- The train stops earlier. ETCS ends about 42 m before the signal in one measurement; odometer error is 5 m + 5 %. S [upce_mz].
- Release speed (uvolňovací rychlost) 20 km/h lets the driver creep to the signal. **P** [ztp1510].

---

## 7. Interlocking for a simple model

### 7.1 Route life

| Step | Rule | Mark, source |
|---|---|---|
| Request | Automatic route setting (ASVC): entry route **5 min** before arrival; departure route **2 min** before departure, or 5 min for a passing train | P [vts3_2020] |
| If the route is blocked | wait and try again; after 1 min warn the dispatcher | P [vts3_2020] |
| Check | all track sections free, no conflicting route, side protection set | P [v173] §9(1); S [u_f] |
| Set | 0.10 min for the command + **0.10 min for each switch that must move** | S [u_c] Annex I (SŽDC 104 method) |
| Total setting time | electronic interlocking 0.2–0.4 min; old relay 1–1.5 min as a full interval | S [u_c], [upce_e] |
| Lock (závěr jízdní cesty) | switches locked, then the signal clears | S [u_f] |
| Signal to red | when the train passes it | S [u_f] |
| Release | **section by section** behind the train (postupné uvolňování), 0.10 min after each section clears | S [u_f], [u_c] |
| End | the rest of the route is released when the train stands on its track | S [u_f] |
| Driver reaction | 0.20 min to see and use a changed signal; 0.30 min to dispatch a standing train | S [d23], [u_c] |

Worked example from [u_c] Annex I: train out, next train in at the same throat (Benešov): 0.57 (first train clears the switch) + 0.10 + 0.20 + 0.10 + 2.06 (second train runs in) + 0.20 = 3.23 min, planned as 3.5.

### 7.2 Cancelling a route (no train used it)

| Case | Time | Mark |
|---|---|---|
| Approach section free | at once; entry route after 22 s | S [u_g] |
| Approach section occupied (úplný závěr), with ETCS | 3 min 22 s | S [u_g] |
| The same without ETCS | 3 min | S [u_g], [u_f] |
| Shunting route | 1 min | S [u_g] |

### 7.3 Overlap (ochranná dráha)

With light signals there is no general overlap in the sources I read. Under ETCS (**P** [ztp1510], cancelled in 2025, and [l1ls]):

- With 20 km/h release speed: 100 m (at least 75 m) from the signal to the first shared switch, **or** the crossing route is forbidden at the same time, **or** a trap track.
- Without it: release speed 10 km/h.
- Add 30 % for each 5 ‰ of falling gradient.

A route with a longer overlap (VCP) forbids routes over 60 km/h across the overlap until a timer ends. S [u_g].

### 7.4 Two trains at one platform

| Way | How | Mark, source |
|---|---|---|
| Route signals in the middle of the track | Track 26 has parts 26 and 26b. Each part is its own section with its own signals. The first train goes to the far part. The second enters the near part on a normal aspect, and its mid signal shows red | P [era_hln], [pretiz] |
| Entry on an occupied track (VCRP) | Special aspect: yellow above, flashing white below. On sight, at most 40 or 30 km/h. The signal before shows yellow | P [ts5_2010] |
| When it is allowed | Only after the first train stands and the opposite routes are locked out. Used at Praha hl.n. | S [u_g] |
| Never | A route from the other side to the same track while a train route to it is set | S [u_g] |
| Normal route | Never to an occupied track | S [u_f] |

SŽ says the mid signals at hl.n. add only a little capacity, and only sometimes. **P** [pretiz].

### 7.5 Where the train stops

- Before a red signal: front at least **10 m** before it. S [u_d]; also quoted from D1 in [e_bech] **P**.
- At a platform: at the stopping boards, which must match the sectors. **P** [orient6].
- Example Libeň: a train stood 104 m before the departure signal. **P** [e_lib11].
- Usable track length = train length + 10 m. **P** [ztp1510].

---

## 8. Stations in Prague

### 8.1 Praha hlavní nádraží

Interlocking ESA 11 with electronic panels, in service since **2008**. **P** [e_hln16]. Tracks and platforms from the SŽ plan, **P** [pretiz] page 20. The platform number is counted from the station building; one point is confirmed (track 26 = platform 6, [era_hln]) and the whole count agrees with the drawing in [u_info].

| Platform | Service tracks | Length | Edge number if SM118 comes (M) |
|---|---|---|---|
| 1A (south bays) | 13a, 11a | 79 m, 94 m | 1, 2 |
| 1B (north bay) | 13b | 102 m | 3 |
| 1 | 9 | 418 m | 4 |
| 2 | 7, 1 | 418 m | 5, 6 |
| 3 | 2, 8 | | 7, 8 |
| – | 12 | no platform | – |
| 4 | 14, 20 | | 9, 10 |
| 5 | 22, 24 | | 11, 12 |
| 6 | 26, 28 | | 13, 14 |
| 7 | 30, 32 | 400 m | 15, 16 |
| – | 34 | no platform | – |

- Through tracks are split near the middle: "9" is the south part, "9b" the north part. Signals: Lc9 ends the south part for northbound trains, Sc9b ends the north part for southbound trains. **P** [pretiz].
- Example: 26b is 220 m long between Sc26b and Lc26b. 301 is 188 m between Sc301 and Lc301. **P** [era_hln].
- L direction at hl.n. = north (away from Vršovice and Smíchov). M from the signal names.

### 8.2 Other stations

| Station | Tracks and platforms | Interlocking, year | Mark, source |
|---|---|---|---|
| Masarykovo (under rebuild 2024–2028) | 7 → **9 platform tracks, 6 platforms** (3 outer, 3 tongue), 550 mm. Track 9 open since 13 Dec 2026, track 8 in summer 2027 | was ESA 11; new electronic, run from CDP Praha, later only ETCS | P [masar], [e_mas]; S [ctk_mas] |
| Libeň | tracks 5 (401 m), 5a (499 m), 103 (349 m) | ESA 33, made 2011 | P [e_male] |
| Vysočany | track 5 usable 770 m | ESA 44, 2022 | P [e_male] |
| Malešice (freight) | track 1 589 m, 3 608 m, 6 512 m | ESA 44, 2023 | P [e_male], [e_male2] |
| Běchovice | tracks 0a, 1a, 358 m | ESA 11, remote from CDP | P [e_bech] |
| Holešovice | not found | ESA 11 (state 2012) | P [e_roz] |
| Smíchov (rebuild to 2028) | 5 platforms of about 320 m before; project: 3 rebuilt + 1 new island | relay, about 50 years old in 2014; new electronic planned | S [u_d]; P [smich] |
| Vršovice | platform 1: track 2 (350 m); 2: tracks 1, 3 (350 m); 3: tracks 5, 7 (300 m), state 2017. **Platform 4** (220 m) since 15 Dec 2019 | relay in 2017; new one with the rebuild | S [u_c]; P [f_host] |
| Zahradní Město | platform 1: track 201; 2: tracks 202, 101; 3: track 102. All 350 m, 550 mm. Usable tracks 502 m | electronic, remote from Vršovice | S [u_c], from the project |
| Hostivař | platform 1: tracks 1, 3 (220 m); 2: track 2 (319 m), 6 (200 m), 4 (102 m, blind) | ESA 11 | S [u_c] |
| Uhříněves | platform 1: track 2; 2: tracks 0, 1. 200 m | not checked | S [u_c] |
| Krč | platform 1: track 3; 2: tracks 1, 2. 250 m. Closed since 13 Dec 2026 for metro D | relay in 2014 | S [u_d], [pid_gvd] |
| Bubny | **4 tracks, 3 platforms**, inside the building. Open since Aug 2025 | new, AH line; type not found | P [f_bubny]; S [pid_bubny] |
| Výstaviště | stop on a two-track line. Platforms not numbered in the sources | – | P [f_bubny] |
| Radotín | 2 outer platforms (220 m), 1 island (211 and 319 m), 1 tongue (100 m) | new remote-controlled one; type not found | P [f_rad] |
| Velká Chuchle | 2 outer platforms, 220 m, 550 mm | – | P [f_rad] |

### 8.3 Capacity and trains per day

SŽ presentation, July 2024, timetable 2025. Both directions together. **P** [pretiz].

| Place and time | Best | Critical | Planned |
|---|---|---|---|
| Běchovice–Libeň, 5–20 h | 255 | 385 | **395** |
| Libeň throat towards Běchovice, 16–18 h | 40 | 49 | **72** |
| **Libeň–hl.n.**, 5–20 h | 195 | 295 | **315** |
| **hl.n. platform tracks**, 16–18 h | 92 | 102 | **125** |

| Other figures | Number | Mark, source |
|---|---|---|
| Smíchov–Vyšehrad, 2023, both directions | 315 trains a day; 350 in 2018 | S [vyton] |
| Vyšehrad–hl.n. | 305 a day, about 11 per hour and direction in the peak | S [vyton] |
| Český Brod–Libeň, plan 2027 | 207 a day each direction | P [kapstr] |
| Libeň–Kralupy, plan 2027 | 149 / 151 a day | P [kapstr] |
| Krč, 2014 | 85 a day, 46 of them passenger | S [u_d] |
| Occupation limits, period over 6 h | 0.4 best, 0.6 critical | P [metkap] |
| Occupation limits, 2 h peak | 0.69 best, 0.79 critical | S [vyton] |

A useful check: the sim must run **125 trains in 2 hours** through 13 through edges + 3 bays at hl.n. That is about 8 per platform track, or one every 15 minutes.

---

## 9. What I could not verify

1. The rule text for the **entry signal distance before the first switch**. I have three measured cases only.
2. Czech tables for **1:9-300, 1:11-300 and 1:14-760**. The numbers follow from the cant formula.
3. The exact text of SŽ D1, TNŽ 34 2620, ČSN 34 2650 and ČSN 73 6360. I used documents that repeat them.
4. If the ETCS step of 13 December 2026 really started on every section, above all **Bubny–Stromovka**.
5. Interlocking type of Bubny, Radotín, Vršovice (today) and Smíchov (today). Tracks and platforms of Holešovice.
6. The exact order of tracks outside the platforms at hl.n. (12, 34 and the 100 / 300 groups).
7. The map of block systems is from November 2024. Bubny and Radotín may have changed since.

---

## 10. Rules a program can apply to a bare track graph

Input: tracks as edges with length, switches as nodes with tongue tip, fouling point and radius, platform edges, line speed, and the direction of kilometres. **(C)** = calibrated by me from cases, not a rule text.

**Zones**

1. Find stations: groups of switches less than about 1000 m apart, with at least two parallel tracks. **Outermost switch** = the first switch a train meets from the open line.
2. Direction L = kilometres grow. S = the other way. Every signal belongs to one direction.
3. Braking distance B per line: 400 m up to 60 km/h (C), 700 m up to 100 km/h, 1000 m above (C). In Prague use 700 m, and 1000 m for Libeň–Běchovice, Praha–Kralupy and Hostivař–Benešov.

**Placing signals**

4. **Entry signal**: on each line track, **200 m before the outermost switch** (C; seen 174–367 m). Never less than 100 m (C); 20 m is the ETCS minimum.
5. **Departure signal**: at both ends of each station track. Trailing switch ahead: **20 m before the fouling point** (seen 15–67). Facing switch ahead: **5 m before the tongue tip** (seen 1–14). Use 20 m for both on new ETCS lines.
6. **Route signal instead of departure signal** when another signal for the same direction follows inside the station.
7. **Route signals in the middle of a platform track** when both halves are at least 180 m long and the station is a big one (hl.n.: 188 and 220 m). Two signals, one for each direction, at the same place (C).
8. A signal should not stand less than 100 m behind the fouling point of a facing switch in its own route (ETCS rule; older stations can break it).
9. **Blind track**: buffer stop with a fixed red or blue signal. Stop at least 10 m before it (C). Entry at most 20–30 km/h (C).
10. **Side**: right of the track. Left only for the left outer track on the open line. If two tracks are too close, use a gantry (C).
11. **Shunting signals**: skip them in the first version. Side protection can come from rule 24.

**Blocks**

12. Automatic block line: distance D between the departure signal and the next entry signal. Number of sections **n = round(D / 1200)**, at least 1. Every section 1000–2000 m; 700 m is allowed up to 80 km/h. Signals for both directions, on both tracks.
13. AH line: one section between stations. If D is over 6 km, put one block signal in the middle.
14. On AH lines put a **separate distant** at B before the entry and block signals. If the signal before is nearer than 2B, it does the job of the distant.
15. Boards with 3, 2, 1 triangles 300, 200 and 100 m before entry signals (225, 150, 75 if B = 400).
16. Sighting: the driver sees the signal from max(100 m, 12 s × speed); 7 s in stations.

**Aspects**

17. Red if the next section or route is not free and locked. Otherwise: lower part = speed of the slowest switch in the route (none if line speed). Upper light = from the next signal: stop → yellow; 30–50 → slow flashing yellow; 60–70 → fast flashing yellow; 80–90 → slow flashing green; 100–120 → fast flashing green; line speed → green.
18. The speed of rule 17 is valid from the signal until the train's **end** has passed the last switch.
19. If the next signal is nearer than B, add a white light, and the signal before must already show the warning.

**Speed**

20. Diverging speed: **v = √(R × 100 / 11.8)**, then the lower of 40, 50, 60, 80, 100, 120. So R190 → 40, R300 → 50, R500 → 60, R760 → 80, R1200 → 100. Straight = line speed. Unknown radius → 40 in old throats (hl.n., Smíchov), 50 on rebuilt lines (C).

**Routes**

21. A route goes from one main signal to the next one in the same direction. List them all with a graph search; two routes conflict if they share a section, a switch or a crossing.
22. Sections: every switch, every track between signals, and every block section is one section.
23. Set a route **5 min** before arrival, **2 min** before departure (5 min for a passing train). In a busy station shorten the first number, or trains block each other (C).
24. Conditions: all sections free, no conflicting route, no opposite route to the same track, and side switches turned away where possible.
25. Time to set: **6 s + 6 s for each switch that moves**. Then lock and clear the signal. The driver needs 12 s more to react, 18 s for a standing train.
26. Signal to red when the front passes. Release each section **6 s** after the end of the train has left it. The next route may use released switches at once.
27. Cancel: at once if no train is on the approach section, otherwise after **3 min**.
28. Overlap: none on lines with light signals. On ETCS lines keep 100 m behind the signal free, or forbid the crossing route.
29. Second train to an occupied platform track: only in big stations, only when the first train stands, at most 40 km/h, on sight, special aspect. With mid signals use normal routes to the free half.
30. **Choosing a track**: planned track first. If it is not free 2 minutes before arrival, take a free edge of the same platform, then the nearest platform with enough length (train + 10 m). Then change the announcement (C).

**Stopping**

31. At a red signal: front **10 m** before it. At a platform: train centred on the sectors of the plan (C), but never past the platform end or the 10 m.

**Following trains**

32. Two block sections must be free for green. Expected result: 2–3 min on automatic block, **4 min on hl.n.–Smíchov**. If the sim gives much less, the blocks are too short.

**Names**

33. Entry: line track + L or S. Departure: L or S + station track. Route: Lc or Sc + track. Block: line track – hectometre, odd for L, even for S. AH block: 1Lo, 1So. Distant: Př + name.
34. Station tracks without a number in OSM: main tracks 1 and 2 as on the line. Looking in direction L: odd to the left (3, 5, 7), even to the right (4, 6, 8). Part of a track: a, b. Other station part: +100.
35. Platforms: count from the station building. Store the service track and the passenger track number separately.

**Checks**

36. hl.n. 125 trains in 2 h at the platforms; Libeň–hl.n. 315 trains between 5 and 20 h; hl.n.–Smíchov 11 per hour and direction. The sim should manage these without a jam, but with little reserve: the first two are above SŽ's own critical values (102 and 295).

---

## 11. Sources

**Law and SŽ rules**
[v173] decree 173/1995 with changes to 2022 ·
[v177] decree 177/1995 ·
[ts6_2008] SŽDC TS 6/2008, aspects ·
[ts1_2012] SŽDC TS 1/2012, automatic block ·
[ts5_2010] SŽDC TS 5/2010, entry on an occupied track ·
[o14_7311] SŽ 7311/2025, ETCS markers and names ·
[ztp1510] ETCS project conditions with the 2018 principles ·
[l1ls] ETCS L1 LS conditions ·
[tp4894b] ETCS L2 technical requirements ·
[tp4404] requirements with line speeds, 2020 ·
[orient6] SŽ wayfinding manual, chapter 6 ·
[metkap] SŽ capacity method ·
[vd5] ministry bulletin 5/2021 with switch types

**SŽ statements and presentations**
[cap2026] network statement 2026 ·
[kapstr] capacity strategy 2027 ·
[pretiz] overload meeting, July 2024 (hosted by a news site) ·
[vts3_2020] SŽ technical journal 3/2020 ·
[konopac26] SŽ talk on ETCS, 2026 ·
[etcs25] SŽ press release, December 2024 ·
[masar] Masarykovo leaflet ·
[smich] Smíchov slides ·
[f_bubny] Bubny leaflet, November 2025 ·
[f_rad] Smíchov–Černošice leaflet, August 2022 ·
[f_host] Vršovice press release, December 2019 ·
[pr_jih] ČD rules for Praha jih

**Accident reports**
[era_hln] hl.n. 2012 ·
[e_hln16] hl.n. 2016 ·
[e_male] Malešice, first report ·
[e_male2] Malešice, second report ·
[e_mas] Masarykovo ·
[e_lib11] Libeň 2011 ·
[e_bech] Běchovice 2019 ·
[e_roz] Roztoky 2012 ·
[e_vrs] Vršovice 2018

**Theses, studies, books**
[u_c] UPCE 2017, line Benešov–Praha ·
[u_d] UPCE 2014, Krč and Smíchov ·
[u_f] UPCE 2025, relay interlocking ·
[u_g] UPCE 2025, routes and cancelling ·
[upce_b] UPCE 2011, Prague node ·
[upce_e] UPCE 2017, intervals ·
[upce_mz] UPCE, ETCS stopping ·
[u_info] UPCE 2025, passenger information ·
[d23] UPCE, copy of the ČD D23 time table ·
[vyton] study hl.n.–Smíchov 2023 ·
[plasek] VUT lecture on cant ·
[kniha] book sample with switch speeds ·
[pg] Polish paper, snippet only

**News and web**
[pid_gvd] PID, December 2026 timetable ·
[pid_bubny] PID, Bubny opening ·
[ctk_mas] ČTK, Masarykovo ·
[energo] fixed platforms ·
[pardubice] leaflet, snippet only ·
[poradte] forum on track numbers

[v173]: https://md.gov.cz/getattachment/Dokumenty/Drazni-doprava/Legislativa-v-drazni-doprave/Narizeni-vlady-a-vyhlasky-v-drazni-doprave/Vyhlaska-173_1995-Sb_229_2022-Sb_20220824.pdf.aspx?lang=cs-CZ
[v177]: https://md.gov.cz/getattachment/Dokumenty/Drazni-doprava/Legislativa-v-drazni-doprave/Narizeni-vlady-a-vyhlasky-v-drazni-doprave/Vyhlaska-c-177_1995.pdf.aspx?lang=cs-CZ
[ts6_2008]: https://vrtky.cz/documents/50004227/50157646/ts6-2008-z.pdf
[ts1_2012]: https://vrtky.cz/documents/50004227/50157646/20130101-ts-01l2012-z-vydani-i.pdf
[ts5_2010]: https://vrtky.cz/documents/50004227/50157646/ts5-2010-z.pdf
[o14_7311]: https://spravazeleznic.cz/documents/50004227/142705238/7311-2025-SZ-GR-O14_priloha+1.pdf/33bbdd2a-2b1d-4ed6-b452-ec3b6e3f74c5
[ztp1510]: https://smlouvy.gov.cz/smlouva/soubor/11915391/E618-S-1510_2019_P%C5%99%C3%ADloha%20ZTP%201.pdf
[l1ls]: https://vrtky.cz/documents/50004227/142705238/Podm%C3%ADnky+a+technick%C3%A9+po%C5%BEadavky+p%C5%99%C3%ADpravy+nebo+implementace+ETCS+L1+LS.pdf/007be3c0-539d-4878-8288-a387a56c6d4f
[tp4894b]: https://smlouvy.gov.cz/smlouva/soubor/10547143/E618-S-4894_2018_PH_Technick%C3%A9%20po%C5%BEadavky.pdf
[tp4404]: https://smlouvy.gov.cz/smlouva/soubor/19014286/TP%20E618-S-4404_2020_PH.pdf
[orient6]: https://www.spravazeleznic.cz/documents/50004227/113614401/Kapitola+6.pdf/
[metkap]: https://www.spravazeleznic.cz/documents/50004227/117048102/Nov%C3%A1+metodika+zji%C5%A1%C5%A5ov%C3%A1n%C3%AD+kapacity+dr%C3%A1hy.pdf/565cc8d6-4571-486a-9f60-20b8fcce6c14
[vd5]: https://md.gov.cz/getattachment/Dokumenty/Ministerstvo/Vestniky-dopravy/Vestniky-dopravy-2021/Vestnik-dopravy-5-2021/VD5-7-5-2021.pdf.aspx
[cap2026]: https://spravazeleznic.cz/documents/50004227/173758690/cj086632_Prohl%C3%A1%C5%A1en%C3%AD+2026_CaR_web.pdf/5a4db1c2-f7c6-4836-a10c-31de9c8ccfcf
[kapstr]: https://spravazeleznic.cz/documents/50004227/150667312/Kapacitn%C3%AD+strategie+pro+j%C3%ADzdn%C3%AD+%C5%99%C3%A1d+2027/a1406478-987c-4b90-bfdb-9e202ff4d30e
[pretiz]: https://zdopravy.cz/wp-content/uploads/2024/07/2027-07-18-SZ_jednani-k-problematice-hroziciho-pretizeni-drahy-15.-7.-2024.pdf
[vts3_2020]: https://www.spravazeleznic.cz/documents/50004227/117048102/VTS+Spr%C3%A1vy+%C5%BEeleznic+3-2020.pdf/c23181d5-bb63-466c-93ad-009205f44933
[konopac26]: https://zabtech.zcu.cz/files/sem_de_2026/01%20Konop%C3%A1%C4%8D_Strategie%20ETCS.pdf
[etcs25]: https://spravazeleznic.cz/documents/50004227/174483989/tiskov%C3%A1+zpr%C3%A1va+ke+sta%C5%BEen%C3%AD.pdf/c1acce75-d02b-49eb-92b4-cd1b78c6063f
[masar]: https://spravazeleznic.cz/documents/50004227/53831301/Modernizace+a+dostavba+zst.+Masarykovo+nadrazi/2a0bec53-4397-4986-a865-0aefc6af979e
[smich]: https://spravazeleznic.cz/documents/50004227/150745767/Rekonstrukce+%C5%BEst.+Praha-Sm%C3%ADchov.PDF/ee9a6919-c4cf-4048-a6cb-0ad4d930c105
[f_bubny]: https://mapy.spravazeleznic.cz/letaky/S631500650_202511181044.pdf
[f_rad]: https://mapy.spravazeleznic.cz/letaky/S631500293_202210071021.pdf
[f_host]: https://www.spravazeleznic.cz/documents/50004227/82802801/tiskov%C3%A1+zpr%C3%A1va+ke+sta%C5%BEen%C3%AD.pdf/4bd40bfd-c613-4908-acf9-86438e411d38
[pr_jih]: https://ceskedrahy.cz/sites/default/files/soubory-ke-stazeni/provozni-rady/PR_Praha_jih_zmena3_20250701.pdf
[era_hln]: https://www.era.europa.eu/system/files/2023-07/ZZ_Praha_hl_n-290312.pdf
[e_hln16]: https://era.europa.eu/system/files/2023-07/CZ%2026.05.2016%2020160527_DI_Praha_hl_n.pdf
[e_male]: https://www.era.europa.eu/sites/default/files/2025-05/final_report_praha-malesice_cz-10497.pdf
[e_male2]: https://www.era.europa.eu/sites/default/files/2025-08/final_report_praha-malesice_cz-10620.pdf
[e_mas]: https://www.era.europa.eu/system/files/2023-07/CZ-6183%20-%20220207_Final_report_Praha_Masarykovo_%20n.pdf
[e_lib11]: https://era.europa.eu/system/files/2023-07/Final_report_Praha_Liben-230811.pdf
[e_bech]: https://www.era.europa.eu/system/files/2023-07/CZ-6131%20-%2020201108_Praha_Bechovice_191127.pdf
[e_roz]: https://www.era.europa.eu/system/files/2023-07/ZZ_Roztoky_u_Prahy-270313.pdf
[e_vrs]: https://www.era.europa.eu/system/files/2023-07/CZ%2015.08.2018%20ZZ%20Praha-Vr%C3%85%C2%A1ovice.pdf
[u_c]: https://dk.upce.cz/server/api/core/bitstreams/61d60782-6f27-4f13-8b7c-823c30f55266/content
[u_d]: https://dk.upce.cz/server/api/core/bitstreams/e0040b71-aab7-4cef-8a92-6b37160e0e6f/content
[u_f]: https://dk.upce.cz/server/api/core/bitstreams/e4c6602b-f872-4af9-aeac-840ac2e4e2ad/content
[u_g]: https://dk.upce.cz/server/api/core/bitstreams/89071adc-0d9c-4026-b015-3bbb1dbb93ee/content
[upce_b]: https://dk.upce.cz/server/api/core/bitstreams/41a739f5-9f60-45bd-92ed-e13cf8dab892/content
[upce_e]: https://dk.upce.cz/server/api/core/bitstreams/47793417-fe93-48b0-b372-2045932dc789/content
[upce_mz]: https://dk.upce.cz/bitstreams/4038cfb0-e90e-40ad-81d3-5be335f42a8a/download
[u_info]: https://dk.upce.cz/server/api/core/bitstreams/e3440061-c720-4848-8552-1b5b1aede990/content
[d23]: https://dk.upce.cz/server/api/core/bitstreams/0a3cd451-da5d-4137-a219-5a761dc01daa/content
[vyton]: https://zdopravy.cz/wp-content/uploads/2023/11/Studie-dvoukolejka-Vyton-8_11-10_00_corr-1.pdf
[plasek]: https://www.fce.vutbr.cz/zel/plasek.o/studium/2_Prevyseni_a_vzestupnice.pdf
[kniha]: https://cdn.albatrosmedia.cz/Files/Sample/28028050/
[pg]: https://pub.pg.edu.pl/pl/download/118555-rozjazdy-do-duzych-predkosci-o-zmiennej-krzywiznie-toru-zwrotnego
[pid_gvd]: https://pid.cz/prosincova-zmena-jizdnich-radu-nove-vlaky-rychlejsi-spojeni-i-zmeny-na-nekterych-tratich/
[pid_bubny]: https://pid.cz/zacina-provoz-na-nejmodernejsim-nadrazi-v-cesku-bubny-odstartuji-rozvoj-nove-ctvrti/
[ctk_mas]: https://www.ceskenoviny.cz/zpravy/2914546
[energo]: https://energozrouti.cz/clanek/sprava-zeleznic-zavede-stala-nastupiste-pro-vlaky
[pardubice]: https://dabpraha.rozhlas.cz/sites/default/files/documents/ace78724a6220036d39324be10d1f453.pdf
[poradte]: https://www.poradte.cz/volna-diskuze/25601-co-znamena-vlak-prijede-sluzebne-na-kolej-xx.html
