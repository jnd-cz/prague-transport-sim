# How Prague's traffic signals are run, repaired and counted, and what other towns' designs add

Read on 24 December 2026 for #1531: the city's maintenance contract for its signals (TSK, 2022, with a list of all
installations), its maintenance order, TSK's transport yearbook for 2025, three example designs and a catalogue from other
towns, five makers' leaflets, a draft lamp standard, the Czech Wikipedia article on tram signals, and two passenger surveys.

The files are private, in `raw/reference/`. This is a paraphrase with single values, not a copy. Prices, people, contacts,
controller types and wiring are left out on purpose.

**How far to trust it.** The contract, the order and the yearbook are Prague's own. The contract says what must be done, not
what is done. The designs are of other towns: they show what is usual, not what Prague has. Wikipedia is a lead, no proof.

**Marks.** *[P]* Prague's own, *[N]* a national or European rule, *[A]* an analogue from elsewhere, *[W]* Wikipedia only.
Pages are those of the PDF.

| short name | file in `raw/reference/` | what |
|---|---|---|
| contract | `signals/docs/tsk-servis-ssz` | TSK's service contract, 2022, 110 pages; the list on p. 86–110 is of 28 February 2022 |
| order | `signals/docs/tsk-rad-udrzby-2026` | order of preventive maintenance, 9 pages |
| yearbook | `tsk/rocenka-dopravy-2025` | TSK's transport yearbook 2025, 88 pages |
| Jinočany | `signals/docs/azd-jinocany-ssz` | two walkers' crossings in a village by Prague, 2021 |
| Chrastava | `signals/docs/chrastava-ssz` | one walkers' crossing, 2017, with drawings |
| Brno | `signals/docs/brno-vykaz` | list of works for a tram junction, Koliště × Milady Horákové, 2017 |
| Hradec | `signals/docs/katalog-stozaru-ssz` | Hradec Králové's catalogue for its inventory of posts and heads, 2018 |
| preference list | `signals/docs/ssz-tram-preference-2026-11-10` | the enthusiasts' list of every installation on the tram network with its preference, 10 November 2026, one long page |
| survey 2016, survey 2018 | `operators/pid-pruzkumy/` | counts in all day trams, and in all night trams and buses |

Related, not repeated here: [designing signals, TP 81](signal-design-tp81.md),
[tram signals as the driver reads them](prazsketramvaje/signals.md),
[the forum on preference and timings](forums/tram-forum-5-priority.md),
[Prague traffic 2025](prague-traffic-2025.md), [tram operation data](tram-operation-data.md).

## The tram network's installations one by one: the preference list

A private site's list (prazsketramvaje.cz), not TSK's; careful and recent, so trust it as a good lead. All 262 rows were read; the
counts agree with the list's own totals. It uses TSK's numbers, so it joins the contract's list and ROPID's map
([tram-operation-data.md](tram-operation-data.md), section 4).

- 262 rows: 180 with conditional preference, 65 with absolute, 15 with none, 2 switched off (8.206a Sokolovská × Zenklova, 9.292
  Kolbenova × Pod Pekárnami).
- **None, by name:** all three at Karlovo náměstí (2.034, 2.041, 2.065), both at I. P. Pavlova (2.029, 2.047), Ječná × Melounova
  (2.992), four on Plzeňská and Radlická (5.511, 5.514, 5.516, 5.595), both crossings at the stop Hellichova (1.107a, b), the loop
  Depo Hostivař (0.637), Chodovská × U Plynárny (4.409) and a crossing on Sokolovská (8.206b).
- **How a tram is noticed:** a contact on the wire (PTK) at 255 places, alone at 192; with the points' control at 55, 22 of
  them also with the points' radio; video at 8, five of them walkers' crossings. At 11 places the detection is called insufficient.
- **The call light:** at 194 places it works as the city's method asks, at 33 it does not, at 32 there is none.
- How hard the traffic makes preference: simple or very simple at 230, difficult or very difficult at 31.

## How many there are, and what one installation is

- *[P]* **682 controllers run 717 signalled places** (yearbook p. 40). A comparison of places on the map belongs with 717.
  149 are crossings for walkers alone. 258 stand on the tram network. Signals switched off for long are not in that number.
- *[P]* One installation may be one junction or crossing, several junctions, or a junction with a crossing set apart
  (contract p. 31–32). A crossing may be run from the controller of another place (p. 80–81).
- *[P]* **The list names each by number and place**: number, first street, second street or a word such as "crossing", type of
  controller (contract p. 86–110). The number's first digit is the part of the city. It gives no coordinates, no preference, no
  detectors, no night program and no fault category.
- *[P]* It has 670 numbered entries. 77 carry a star: not in TSK's care. The total printed at the foot, 593, is the rest.
- *[P]* Places whose division matters to our junctions (p. 89–92, 96, 104):

| place | installations |
|---|---|
| Výtoň | **three**: 2.020 embankment × Libušina, 2.021 Výtoň, 2.076 crossing at Vnislavova. Svobodova has its own two, 2.022 and 2.023 |
| Karlovo náměstí | four: 1.036 Žitná, 2.034 Resslova, 2.041 Ječná, 2.065 Odborů |
| I. P. Pavlova | two: 2.029 Sokolská, 2.047 Legerova |
| Palackého náměstí | two: 2.013 the square, 2.017 its crossing |
| Národní divadlo, Olšanské náměstí | one each: 1.010, 3.306 |

- *[P]* **Some tram places have an installation of their own**, though no larger junction is there. The list has them at
  loops (Černokostelecká, Plzeňská, Hlubočepy, Karlovarská, Liboc, Vypich, Milady Horákové), at depot gates (Motol 5.527,
  Evropská 6.161), at single exits and turn-offs (V Olšinách, Chodovská, Generála Šišky), and at two level crossings of the
  tram line (Bešťákova 8.254, Trojská 8.267) (p. 86–105).
- *[P]* 1.088, the crossing at Bílá labuť, is **gone**. It had been off since mid-2024 and was removed in 2025. Trams pass there
  without a signal (yearbook p. 40–41, 51). It is still in the list of 2022.
- *[P]* New in 2025: a provisional crossing 8.985 on Voctářova. Rebuilt, among others: 7.171 U Výstaviště × Bubenská with shorter
  crossings, and 5.527 at the Motol depot (yearbook p. 40–41).

## When a signal fails

- *[P]* Junctions are sorted into three categories, by junction (contract p. 38):

| category | work starts within | fault removed within |
|---|---|---|
| I, also any danger to health and any dead controller | 40 min | 24 h |
| II | 70 min | 3 days |
| III | 120 min | 5 days |

- *[P]* Which junction is in which category is handed over apart and is not in the file (p. 38).
- *[P]* In category I the contractor works with **the police, who direct the junction** (p. 38).
- *[P]* Faults are taken day and night (p. 36). Repairs are done outside the peaks if possible, best at weekends (p. 37).
- *[P]* A signal that is not safe to run is switched off and stays off until repaired. If it is safe, it stays on
  (order p. 7). So a *faulty* signal that still works is normal, a dark one is the exception.
- *[P]* A fault of the tram's detection needs the overhead line's people and those of the points as well (contract p. 34).
- *[P]* The controller watches its red lamps and the length of its cycle, and falls to a fault state by itself (order p. 4).
  What the fault state shows, dark or flashing, is not said. How it behaves when the power fails and returns is tested (p. 5).
- *[N]* A European draft on lamps takes a red as failed when it gives about 10 cd or less, and counts a green as wrongly lit from
  0.05 cd (fpren-12368-2015, p. 6).

What a driver would meet: a dark signal, a policeman in the junction, or a working signal that does not find the tram.
For the last one the driver calls by hand. How often each happens is not in the documents. TSK gets monthly statistics of
faults, arrival times and dead loops (contract p. 38), so the number exists.

## Day, night and weak traffic

- *[P]* Installations have day and night programs, switched by a daily and weekly timetable (contract p. 3, order p. 5).
- *[P]* **67 % run without a break** (yearbook p. 40). The other third is off or flashing for part of the time.
- *[P]* **139 places use the flashing-yellow stage** at weak traffic. A walker or a blind person starts the signals for a limited
  time. Tram and bus preference as a rule does not work while they start, as the walker comes first (yearbook p. 40).
- *[P]* Flashing yellow also has a switch by hand (contract p. 66). Manual control has stages of its own (order p. 5).
- *[P]* Switching on and off has its own fixed sequence, checked every month (order p. 5).
- The hours are not given, nor which places. TP 81 has [guidance on both](signal-design-tp81.md).

## Trams at the signal

### Equipment

- *[P]* An installation may have tram heads, call heads and tram detectors, and **the control of the electric points may be
  wired into the controller** (contract p. 3–4). The controller can then know which way the tram will go.
- *[P]* **Contact locks are the exception, and they are for choosing a direction** (p. 4). TSK keeps them in stock (p. 66, 68).
- *[P]* One type of tram detector is in the parts list, and loops, video and other detectors for cars (p. 50–51, 66).
- *[P]* Tram heads hang on a post or on an arm, with or without a contrast board. The call head has a holder for the post only
  (p. 66, 68).
- *[P]* Heads with one LED source exist for both tram and call heads (p. 68). Older bulb heads were still in stock in 2022 (p. 67).
- *[P]* An extra plate warns walkers of trams, with a tram's symbol (p. 65).
- *[P]* Tram detectors, call buttons and hand control are tried every month (order p. 5).
- *[W]* In Prague a direction with no regular line is **left out of the cycle** unless the driver calls it by a button or lock.
- *[W]* The call signal blinks when the go is near.
- *[W]* The tram's stop has by law the meaning of a car's amber: there is no warning before it. A tram at full speed may pass up to
  about 7 s after its go ended, a car about 3 s.

### Preference

- *[P]* Absolute preference: all trams pass without stopping, except several close behind one another. Conditional: markedly less
  delay and fewer stops than without (yearbook p. 51). 64 and 179 installations; 15 on the network have none.
- *[P]* It grew from 1 installation in 1990 to 59 in 2000, 145 in 2010, 189 in 2015 and 243 in 2025 (p. 41).
- *[P]* Changed in 2025: 1.108 Újezd × Hellichova is new and conditional, the first of three planned round Újezd. Better by new
  software: Nuselská × Vladimírova, Pod Lisem × the ramp of Nová Povltavská, Hartigova × Spojovací (p. 51).
- *[P]* Buses are found at 316 installations. 308 hear the bus by radio at set points, found by infrared beacons or satellite
  position. 8 only by a loop or video (p. 53).
- *[P]* 557 installations are joined to ten area centres; about 70 % of all can be run from the main one (p. 42).

### The track kept clear

- *[P]* 13,850 m of raised separators stand along tram tracks. The first, 50 m of square kerb, came in 1996 to Bělehradská before
  Anglická. Later ones are rounded and narrower, so that an ambulance can cross them (p. 54).
- *[P]* 20.0 of the 74.8 km of bus lanes lie on tram track. New in 2025: buses straight through the middle of Vítězné náměstí,
  and 160 m more in Pod Lisem (p. 54).

## Posts and heads

Only what the draft on heads (`docs/research/signal-heads.md`, on the stop-furniture branch) does not have.

- *[P]* **Prague's standard arm is 3.5 m** (contract p. 3). In stock: arms from 1 to 6 m, extensions of 1–3 m, an arm post called
  "6.3 m without the arm", stronger posts of 6–9 m, walkers' posts of 3.5, 3.6 and 3.8 m (p. 64).
- *[A]* **What such a post is, on a drawing** (Chrastava p. 14, a light type with 6.3 in its name):
  - the steel tube is 6.5 m, of which 1.5 m stands in the ground. So its **upright ends 5.0 m above ground**;
  - Ø 159 mm up to about 1.5 m, then Ø 114 mm;
  - the arm is a curved piece of Ø 89 mm with a Ø 60 mm extension, rising by 8°;
  - its tip is at 6.27 m with a 2 m arm, **6.47 m with 3.5 m**, 6.82 m with 6 m;
  - the door is 100 × 400 mm, 0.6 m above ground; the foundation 0.6 × 0.6 × 1.6 m.
- *[A]* Jinočany's post is the same: Ø 159 then 114 mm, upright 5.0 m, foundation of the same size (p. 9). Two makers' drawings
  agree, but whether Prague's "6.3 m" is this type is not said.
- *[A]* The post for hand control is 1.55 m high, Ø 133 mm below and 89 mm above (Chrastava p. 15).
- *[A]* Post numbers are 100 mm high (Brno p. 10).
- *[A]* A head stands at least 2 m past the stop line and 0.5–2 m from the road's edge. Heads that repeat each other hang at one
  height. Contrast boards only on the arm's heads (Chrastava p. 10–11).
- *[A]* Lower edge 5.20 m over the road, 2.20 m over the footway. Heads of 300 mm on arms, 200 mm elsewhere. Buttons
  1.0–1.2 m high (Jinočany p. 5, Chrastava p. 10).
- *[A]* A tram junction in Brno (p. 7–9, 13): nine straight posts of 3.4 and 3.8 m, four with arms of 4.5–6 m, one for hand
  control; 4 tram heads on posts and 2 on arms, 16 walkers' heads, 28 signal groups, 14 loops, 2 cameras, 16 sound units.
  It was tuned again after a trial run (p. 9).
- *[A]* Hradec sorts posts into kinds a survey can use (p. 5–8): plain, with an arm, with a short arm, repeater, **a foreign post
  (lighting or overhead line)**, two arms joined into a portal, gantry, on a wall. It gives no sizes.
- *[A]* Night dimming halves the light in two makers' heads (futurled3 p. 4, yunex-yulux2-cz p. 2). *[P]* Dimmable heads are
  among the kinds Prague keeps (contract p. 47–48).
- *[A]* A public-transport head of one maker is 27 × 36 × 24 cm, 3 kg, with white LEDs. One dead strip is made up by the other;
  with both dead the lamp is dark (siemens-led-navestidlo-mhd p. 2).

**No example design has a phase plan.** Chrastava, Jinočany and the Brno list give no greens, no intergreens and no detector
distances. The only such numbers we have on paper are in [TP 81's Prague example](signal-design-tp81.md).

## Care of an installation

- *[P]* Every month a technician checks intergreens, stage changes, switching times, detectors, buttons, sound for the blind,
  the aim of heads, and the posts (order p. 4–5). Every two months there is a visual check (p. 8).
- *[P]* Heads are cleaned every 14 days at tunnel mouths, monthly on multi-lane roads, every 2 months on ordinary streets and
  every 3 months on quiet ones (p. 8–9). A dirty head is a matter of weeks, not years.

## Accidents and cameras

- *[P]* 133 accidents in 2025 came from passing a red light. The limit for reporting damage rose to 200,000 Kč in July 2025, so
  later counts are lower (yearbook p. 55–57). Maps by junction are on p. 58–60.
- *[P]* Red-light cameras stand at 18 junctions (p. 48).
- Accidents with trams are not counted apart anywhere in the yearbook.

## What the passenger surveys hold for a simulator

[Tram operation data](tram-operation-data.md) has the totals. This is what the tables' columns are.

- **For every line, both surveys**: by hour the load on the busiest stretch, places offered, trips, planned and real interval.
  By stop and direction: trips, off, on, turnover, and **the share of trips where nobody got off or on**.
- That share says how often a request stop is passed. *Computed by a script from all of the 2016 tables* (105 rows of request
  stops, 28 names, 11,389 passes, 6–23 h): **29 % of passes had nobody getting off or on**. By row the middle is 24 %, a
  tenth lie under 10 % and a tenth over 55 %. At the other stops it was 6 %.
  On line 1, for example, it was 25 and 27 % at Sibeliova and 0 % at Hradčanská (p. 12–15).
- **Samples of other tables** (survey 2016, p. 153–163): single trips with planned and real time and load at each stop, passes
  over a stretch with the type of car, quarter-hour loads, and **one table with arrival and departure to the second** (p. 162).
- *Computed from p. 162:* I. P. Pavlova towards Štěpánská, 9 November 2016, 16–17 h, 45 trams on five lines. 43 have two
  different times. They stood **46 to 155 s, half of them 79 s or more, mean 86 s**. The time does not grow with the number of
  people getting off and on, so much of it is likely waiting for the signal or the tram ahead. They left 0 to 16 min after the
  timetable, half of them under 3 min.
- *Computed from the night survey, p. 237:* Václavské náměstí to Jindřišská, 23–6 h, 76 trips. The run took **46 to 100 s, half of
  them 56 s or less**, against 60 s in the timetable. One left early, by 4 s. Half left within 25 s, the last 2 min 46 s late.
- A wire torn by a lorry's load on 30 November 2018 stopped two night lines from 22:01 to 0:44; they turned short and a bus ran
  instead (survey 2018, p. 4). An example of a disturbance's size.

## What they do not say

- Which junctions are in category I, II or III, and how often a signal fails.
- Which places flash or go off, and when.
- Any green, intergreen, cycle or detector distance of a Prague installation.
- What a controller does when its tram detector is dead: call always on, fixed time, or nothing.
- Whether the points are wired to the controller at a given place, and where the contact locks are. The contract refers to a
  list of installations (p. 4), but the list has no such column.
- The look of the call head, and how long before go it blinks.
- Dimensions of Prague's own posts beyond the names in the parts list.
