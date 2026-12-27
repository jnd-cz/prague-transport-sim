# k-report.net: what the forum says about the open T3SUCS points

Read 2026-12-23 for #1488. Forum posts are recollections, not documents. Roles are given only as a poster
states or plainly shows them ("unknown" otherwise). No member names are recorded. Each link opens the exact post.
Our notes meant below are t3-manuals.md and prazsketramvaje/t3-accelerator.md.

## 1. Coverage

- About 240 requests, one at a time, at least 4 s apart. robots.txt was respected: no search, profile, posting or
  tree pages. Nothing was refused (no 403, 429 or bot check). Only 404s: the simulators thread in the 2016-2020 archives and one index page.
- Pages were found by reading whole threads and by a general web search engine limited to k-report.net. Its index is thin.
- About 10,700 posts were saved and searched by keyword; the hits and their neighbours were read, not every post.

| Thread | Read | Not read |
|---|---|---|
| Tramvaje Tatra typů T a K (48/24410) | archives 2006-2020 with sub-archives, live page and 9 live sub-archives | - |
| Všeobecná tramvajová diskuse (48/49827) | archives 2006-2020 with sub-archives, live page and 4 live sub-archives | - |
| Tramvaje v Praze (48/513) | all of 2006; 2009 main page; 2010 parts 38-40 and 71-73; 2018 part 41; live page and 3 live sub-archives | most of 2007-2020: hundreds of pages |
| Tramvaje v Ostravě (48/385) | 2008 part 30; 2010 parts 30-34; 2012 part 17; 2 live sub-archives | the rest |
| Brno (48/109972) | 2006, 2007 main pages; 2008 part 6 | the rest |
| KT8D5 (48/575), Nehody MHD (48/462), Nehody (28/174), trolley wire (2484/43812), Liberec (48/59), Slovakia (48/568) | single years or single pages | the rest |
| Hry a simulátory (238/108755), SIMT MHD (238/265676) | what exists | - |

The gap that matters: Prague drivers mostly write in 48/513, and most of its 2007-2020 pages were not read.
"Nothing found" below means "not in the pages listed above".

## 2. Answers by open point

### 1. LO relay: hand-over to the shoe brake from step 3 or from step 5, stops or creeps - NOT ANSWERED
- Only the general rule. With the pedal on the floor the shoes join below about 5 km/h. Technically versed, [2008-02-06](https://www.k-report.net/discus/archiv2008/48/49827-archiv-2.html#POST955484). Confidence: medium. Fits our 4 km/h.
- Nobody says from which step LO holds by its current coil alone, or whether a car left on steps 1-2 stops.
- Related: with the second car's pedal left unparked the shoes stay off the whole set, because the drop-out of contactors BR1 is blocked. Technically versed, [2008-04-21](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1026655). Confidence: high (agrees with a quoted textbook, see 17).

### 2. First stage of the shoe brake, rolling back uphill - NOTHING FOUND
- Rolling back is discussed only for the 14T.

### 3. Drive step 1: 220 or 240 A - WEAK HINT
- A press of the drive pedal draws "about 220 A", said about contact-worked switches. Reads as a Prague driver, [2008-10-11](https://www.k-report.net/discus/archiv2008/48/49827-archiv-6.html#POST1192971). Confidence: low (a passing figure, step not named).

### 4. Currents of brake steps 1-4, ammeter, coasting current - COASTING PARTLY ANSWERED
Brake steps 1-4 in amperes: nothing found. One indirect statement: with the second car unparked the limiting relay sits at
"the smallest current value, that is step 1", [2008-04-21](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1026655).

Coasting current ("příprava"). The posts disagree, and they explain why:
| Value | Said by | Post |
|---|---|---|
| about 60 A | unknown, Ostrava thread | [2010-11-04](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1947827) |
| about 35 A, not drawn from the wire | technically versed | [2010-11-04](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1948529) |
| often up to 100 A, at speeds not over 60 km/h | reads as driving staff, town not named | [2010-11-06](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1949902) |
| 200 A above 40 km/h with badly worn wheels (about 630 mm) | observer, Bratislava | [2010-11-07](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1951061) |
| 250 A at 60 km/h after an overhaul, wheels near full size; called not unusual there and a workshop fault | unknown, knows the workshop, Košice | [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1951956) |
| 350 A on release of the drive pedal far above 80 km/h downhill, a strong jolt; full brake was then only 360 A | rider in the cab, Bratislava, T3SUCS | [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070) |

- Mechanism: in coasting the accelerator turns so that a steady small brake current flows, [2010-11-05](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1948804).
- Purpose: pre-excitation for a quick brake, and keeping the accelerator where the current of step 1 of drive or brake would be right. Without that the car jerks or hesitates, [2010-11-05](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1949153). Confidence: high.
- It cannot be set by itself. It follows from the setting of **drive step 1** and from the mechanical adjustment of the limiting relay, unless that relay was replaced by an electronic regulator ERPM3, [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1952081). Confidence: medium-high (one well-informed voice, not disputed).
- Reading for us: 35-60 A is a healthy car at town speeds. The high values come with worn wheels, high speed or poor adjustment. [Inference: the accelerator is then at its end position and cannot hold the current down.]

### 5. Steps drivers use, how a stop is done - PARTLY ANSWERED
- Five steps each way plus two track-brake stages at the bottom of the brake pedal's travel, [2010-06-22](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1826449). Confidence: high.
- The pedal chooses acceleration, not speed. The car keeps accelerating to its top speed, [2009-01-18](https://www.k-report.net/discus/archiv2009/48/49827-archiv-1.html#POST1292614).
- Holding 40 km/h with an accelerator car means pressing again and again between 30 and 40; running to 50 and coasting is better. Argues as Prague driving staff, [2006-07-31](https://www.k-report.net/discus/archiv2006/48/107121.html#POST516224), [2006-07-03](https://www.k-report.net/discus/archiv2006/48/106514.html#POST501150). Confidence: medium.
- It cannot be driven steadily at 5 km/h; that would wreck it, [2006-05-22](https://www.k-report.net/discus/archiv2006/48/94109.html#POST476661). Confidence: medium.
- A driver says they slow down early so as not to need the full electric brake, and do not start on the highest step even on good rail, [2006-09-20](https://www.k-report.net/discus/archiv2006/48/108913.html#POST548160). Another reply there: the highest steps are fine if reached smoothly, [2006-09-20](https://www.k-report.net/discus/archiv2006/48/108913.html#POST548215).
- Pedal feel: the T3's brake pedal is soft, so the foot must be held up, not rested; the leg aches after a shift. Driver, Ostrava, [2012-09-13](https://www.k-report.net/discus/archiv2012/48/49827.html#POST2598342); part-time driver, Brno, [2012-09-13](https://www.k-report.net/discus/archiv2012/48/49827.html#POST2598349). Confidence: medium.
- A Brno driver of an accelerator T3 keeps the foot at the ready over the brake, [2009-11-24](https://www.k-report.net/discus/archiv2009/48/462.html#POST1603293).
- Nobody describes a normal stop step by step (which steps, when to park). The same question was asked in 2012, [2012-04-12](https://www.k-report.net/discus/archiv2012/48/49827-archiv-1.html#POST2466009), and got only a link to a ČKD manual.

### 6. Easing a pedal to a lower step, burnt fingers - NOT ANSWERED
- Nothing on what easing does. On fingers only:
  - A finger that sticks after burning stops the whole accelerator. ČKD tried a finger puller without success, [2017-12-29](https://www.k-report.net/discus/archiv2017/48/24410.html#POST3850021).
  - A stuck finger cannot take away the electric brake or the other brakes, [2013-12-23](https://www.k-report.net/discus/archiv2013/28/174-archiv-67.html#POST2982190). Confidence: medium (one voice).
  - With fingers stuck the ammeter goes off scale and passengers fall at the start, [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1951701), [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1952340).

### 7. Track brakes from the pedal - PARTLY ANSWERED
- Which bogie comes first: nothing found.
- Pedal to the floor = track brakes + electric brake, shoes below about 5 km/h. Rescue button = track brakes + shoes, **no electric brake**. The button's stop should be shorter but depends on adjustment and linings, [2008-02-06](https://www.k-report.net/discus/archiv2008/48/49827-archiv-2.html#POST955484), [2006-03-12](https://www.k-report.net/discus/archiv2006/48/76596.html#POST433939). Confidence: high (two threads agree). At least one reader understood the distances the other way round.
- Newer equipment (Progress, Europulse, ELIN, Škoda) keeps the electric brake with the rescue button, [2006-03-12](https://www.k-report.net/discus/archiv2006/48/76596.html#POST433972).
- The driver's button drops the safety relay at once, the saloon buttons with a slight delay. T3 saloon buttons make a contact, K2's break one, [2008-02-05](https://www.k-report.net/discus/archiv2008/48/49827-archiv-2.html#POST954944). Confidence: medium-high.
- The bell: only with the rescue button in one town, [2008-02-03](https://www.k-report.net/discus/archiv2008/48/49827-archiv-2.html#POST953087); also at the second track-brake stage in some, [2008-02-05](https://www.k-report.net/discus/archiv2008/48/49827-archiv-2.html#POST954325). Differs by operator; Prague not stated.
- Track brake alone from 50 km/h: only about 0.8 m/s2. It works best at low speed and jerks at the end, [2006-03-12](https://www.k-report.net/discus/archiv2006/48/76596.html#POST433939). One magnet pulls with about 7 t and retards with at most about 1 t, [2006-03-12](https://www.k-report.net/discus/archiv2006/48/76596.html#POST434357). Attraction 60 kN on a T3, 90 kN on a KT8N, [2006-05-15](https://www.k-report.net/discus/archiv2006/48/24410.html#POST472425).
  Both are attraction, not braking force. 60 kN is about the 7 t given for one magnet, so it probably means one magnet, not the car (my reading).
- T3 with magnets 2.5 m/s2, service brake 1.5 at most, quoting a named expert, [2006-08-13](https://www.k-report.net/discus/archiv2006/48/107683.html#POST524241); the reply counts with about 1.8 in service (that place is uphill) and says magnets must not be used just to stop at a signal, [2006-08-13](https://www.k-report.net/discus/archiv2006/48/107683.html#POST524248). Confidence: medium.
- Distances: about 7 m from 15 km/h plus reaction, [2006-06-06](https://www.k-report.net/discus/archiv2006/48/105776.html#POST486181); 5-7 m from 10 km/h, [2006-08-24](https://www.k-report.net/discus/archiv2006/48/108077.html#POST530921). Confidence: low.
- First stage only: a standing passenger could still hold on, [2006-08-24](https://www.k-report.net/discus/archiv2006/48/108325.html#POST531194). Confidence: low.
- Prague drivers try the track brake when they take over a car, [2014-12-22](https://www.k-report.net/discus/archiv2014/48/49827.html#POST3244995); the check covers emergency brake, battery and charging, [2006-07-29](https://www.k-report.net/discus/archiv2006/48/107037.html#POST514879). Confidence: medium.
- Shoes and track brakes together take about 160 A from the 24 V battery, [2016-08-27](https://www.k-report.net/discus/archiv2016/48/24410.html#POST3614088).

### 8. Quick change from drive to brake - INDIRECT ONLY
- The coasting current exists for exactly this ([2010-11-05](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1949153)). At very high speed releasing the drive gave a jolt of 350 A before any braking, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070).
- The line contactor of a T3 takes about 750 ms to drop out, against about 200 ms for a high-speed breaker, [2014-01-31](https://www.k-report.net/discus/archiv2014/48/24410-archiv-1.html#POST3015024). Technically versed, said in passing about regeneration. Confidence: medium.
- No driver's account of what a fast change does.

### 9. Top speed - PARTLY ANSWERED, and it supports our model
- **92 km/h with a pair of T3SUCS** at the official speed test of the new Novolíšeňská line in Brno. The pedal was held from the start of the section to its end, curves were taken under power, and drive was cut only at the section insulators. Eyewitness, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073915). The car was chosen for its working speedometer and unturned wheels, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073976). Another post says that line climbs towards Líšeň; the direction of the run is not given, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074016). Confidence: medium-high.
- 80 km/h "without problems", with a T3G, not an accelerator car, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073916).
- Design speed 65 km/h, reached reliably by every car. The poster knows of no records for 80, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073898).
- The result depends on gradient, distance and wire voltage (600, 720 or 830 V), [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074011).
- Bratislava, down a long hill at night: the needle stuck at its 80 km/h end stop and the car kept gaining; the poster guesses 100 or more, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070). Confidence: low for the figure.
- Prague: 72 km/h with an accelerator car towards Řepy, [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1952359). Confidence: medium.
- Worn wheels: starts like a rocket but strong pull ends at 25 km/h, [2010-11-07](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1951061).
- Run-out distances: nothing found.

### 10. Section insulators - PARTLY ANSWERED
- Duty: drive off over a section. Former Prague driver, [2006-08-24](https://www.k-report.net/discus/archiv2006/48/108077.html#POST530804). In the Brno speed test drive was also cut only there, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073915). Confidence: high.
- Place in Prague where drivers drew arcs by not doing so: I. P. Pavlova towards Karlovo náměstí (2006), [2006-08-24](https://www.k-report.net/discus/archiv2006/48/108077.html#POST530804). No other place named.
- Drawn arcs are worst for pantograph and insulator; braking with regeneration flashes too, [2006-08-24](https://www.k-report.net/discus/archiv2006/48/108325.html#POST531176).
- Stuck on an insulator with a T3: the "mycí stroj" button overrides the voltage relay. One would have to hold it and keep the pantograph down while being pushed; otherwise the accelerator runs to its end and the first touch of 600 V is a bang. Former driver, technically versed, [2010-06-20](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1824959); the button's effect also in [2010-06-22](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1826404). Confidence: medium-high.
- The T3's "nouzovka" is something else: it cuts out a car's drive, [2010-06-21](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1825207).
- While crossing, the battery keeps the motor-generator going, [2016-08-27](https://www.k-report.net/discus/archiv2016/48/24410.html#POST3614088).
- Later cars: the duty to switch regeneration off at insulators was dropped, and some new insulators use diodes. Seen only in search-engine extracts, not on a page I could open: unverified.

### 11. Contact-worked switches - WELL ANSWERED except the distance
- To throw: hold the switch button while the pantograph passes the contact. To keep: do nothing. The button closes a contactor that puts a resistor across the wire, set to about **80 A**. Reads as Prague driving staff, [2008-10-11](https://www.k-report.net/discus/archiv2008/48/49827-archiv-6.html#POST1192971). Confidence: high.
- On the oldest ones that current moved the switch directly. Full heating is close to 80 A and could throw it by mistake; so could a press of the drive (about 220 A), which sometimes broke it. Newer ones only detect the current (same post).
- Prague: single coil, so **current always throws to the other direction**. Brno: two coils, buttons Z and O; O switches off heating and other loads. Speed limit at the contact 5 km/h, [2007-04-13](https://www.k-report.net/discus/archiv2007/48/123783.html#POST707257). Confidence: medium-high.
- Cars with regeneration need a second button for "do not throw" ([2008-10-11](https://www.k-report.net/discus/archiv2008/48/49827-archiv-6.html#POST1192971)).
- With two switches in a row it is hard to judge where the pantograph is.
- Radio switches: transmitter at the lower front step, range about 1.5 m, receiver outside the right rail, set automatically by the on-board computer (same post).
- Signal at the switch (Prague, 2010): arrow = locked in that direction; dot = mid-position or not proven locked; **flashing** arrow or dot = remote throwing is blocked, so a following tram cannot throw it under the one passing, [2010-12-03](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1976388). Confidence: high (three posts agree). The block comes from track circuits or a blocking contact on the wire, [2010-12-06](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1979617).
- With a dot the driver throws it over and back, cleans it, checks the lock with the bar, then passes slowly; it may take a supervisor, [2010-12-02](https://www.k-report.net/discus/archiv2010/48/513-archiv-71.html#POST1974866), [2010-12-03](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1976388).
- Contact-to-blade distance and time limits of the button: nothing found.

### 12. Doors - PARTLY ANSWERED
- T3: the doors close at the end of the warning. Its length is simply how long the driver holds the signal button before closing, [2012-09-10](https://www.k-report.net/discus/archiv2012/48/49827-archiv-2.html#POST2595880). Buses use a timer. Confidence: medium-high.
- A door that does not close should keep the drive blocked, if adjusted properly (same post). Confidence: medium.
- The driver cannot see the rear doors of either car of a pair in the mirror (same post).
- Riders say the doors shut together with the warning, with no margin, [2012-09-10](https://www.k-report.net/discus/archiv2012/48/49827-archiv-2.html#POST2595776).
- NEVYSTUPUJTE lamps by period: lit plate in the door cover (from 1962), emergency-lamp type (after about 1965), round lamp (after about 1973), side-indicator type from Liaz (after 1987); Prague added a lamp visible to boarding passengers with the honour system, [2021-07-13](https://www.k-report.net/discus/messages/48/331354.html#POST4351570). Another post dates the flat round factory lamp to 1986-87, [2019-09-22](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-3.html#POST4107881). Confidence: medium.
- A self-holding door circuit, broken by the signal relay with the "all doors" switch off, appears in a search extract only: unverified.

### 13. Panel - LITTLE
- MYCÍ STROJ: see 10.
- FUNKCE ČB: only a question whether it releases the shoe brakes on a T3R.P, never answered, [2010-06-22](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1826592).
- Speedometers: the first Prague T3s came with a tachograph that failed within weeks, was removed and blanked off. People drove by estimate; tacho-generators came later, mostly without recording, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073943). Confidence: medium.
- Bratislava's T3SUCS speedometer ended at 80 km/h, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070).
- In 2006 the recorder logged speed, drive or brake, bell and indicators, [2006-11-15](https://www.k-report.net/discus/archiv2006/48/110744.html#POST584523); every car had to have a working one in 2010, [2010-12-05](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1977659).
- SVĚTELNÁ VÝSTRAHA, VENTILÁTOR, the BRZDY I/II/VLAK lamps: nothing found.

### 14. Sand, slip, leaves - PARTLY ANSWERED
- Dry leaves leave a black grease, worse than rain, which washes it off. Sand helps some but fills the grooves, and too much insulates the car. Ostrava, [2010-10-31](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1943982), [2010-10-31](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1944060). Confidence: medium.
- On a standard T3 the driver has little control over slip, [2006-12-29](https://www.k-report.net/discus/archiv2006/48/109972.html#POST617157); a K2 spins on hills, [2006-12-29](https://www.k-report.net/discus/archiv2006/48/109972.html#POST617176). Brno.
- Leaves weaken the track brakes noticeably, [2006-05-14](https://www.k-report.net/discus/archiv2006/48/24410.html#POST471997). Another thread disputes how far rail condition matters: "not at all", [2013-02-23](https://www.k-report.net/discus/archiv2013/48/49827-archiv-1.html#POST2736999), against "less on an oily rail, since shoe and wheel both slide", [2013-02-23](https://www.k-report.net/discus/archiv2013/48/49827-archiv-1.html#POST2737488).
- Nothing on when a T3 sands by itself.

### 15. Prague changes to the TR 37 equipment after 1987 - TWO FINDS
- A change that lets a pair brake normally with the second car's pedal left unparked was being fitted in 1993; cars with the old wiring were still about in 1998, [2010-12-08](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1981822).
- Line contactor SL11A replaced the old type and sounds different (see 16), [2009-05-01](https://www.k-report.net/discus/archiv2009/48/49827-archiv-2.html#POST1398753).
- Regulator ERPM3 instead of the limiting relay exists somewhere; town not stated, [2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1952081).

### 16. Sounds - PARTLY ANSWERED
- The clack at start and cut-off is the line contactor. Old type: sounds on closing (contacts bounce), opens silently. SL11A: mechanical click on closing, a smack of the arc on opening. Contactors M1, R1, R2 under the floor merge with it. Some cars cut drive silently, depending on adjustment. Technically versed, [2009-05-01](https://www.k-report.net/discus/archiv2009/48/49827-archiv-2.html#POST1398753). Confidence: high.
- The motor-generator's note is **not constant**. It sinks with the wire voltage when drive is pressed and changes from one feeding section to the next; plainer on a K2 than on a T3, [2023-02-14](https://www.k-report.net/discus/messages/48/333307.html#POST4516615). Confidence: medium-high.
- At high speed the gear sound rises almost in step with speed, [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070).
- A recording of an accelerator car (Brno, 2010) is attached to [2010-02-20](https://www.k-report.net/discus/archiv2010/238/108755-archiv-1.html#POST1700558). Not downloaded; rights unknown.

### 17. Two-car sets - WELL ANSWERED on one fault
- In service the second car's brake pedal is **parked**, [2010-12-08](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1981457).
- If left unparked with the original wiring: coasting looks normal, but the pedal gives no electric brake and parking gives no shoe brake. Only the track brakes work. A Prague driver quoting the operator's 1993 textbook, p. 68, [2010-12-08](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1981822). Tried in Brno with the same result; a T3M is not affected, [2008-04-21](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1026599). Confidence: high.
- Why: BR1 cannot drop, contactors F2 of both cars are held from the rear car, and both limiting relays sit at the step 1 value, [2008-04-21](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1026655). Confidence: high.
- With control switched on in both cars as well, only the red button stops the set, [2008-04-20](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1025602).
- One operator changed the wiring so the pair brakes normally and cannot be started from the rear post if anything is unparked, [2008-04-20](https://www.k-report.net/discus/archiv2008/48/24410-archiv-1.html#POST1025628).
- Reversing from the rear post with passengers is said to be forbidden for accelerator T3s and T3Ms, [2010-12-08](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1981126); disputed in the same thread, [2010-12-08](https://www.k-report.net/discus/archiv2010/48/513-archiv-72.html#POST1981611).

## 3. Against our notes

1. **Constant motor-generator hum** (t3-accelerator.md, sounds): the pitch follows wire voltage, [2023-02-14](https://www.k-report.net/discus/messages/48/333307.html#POST4516615).
2. **Coasting current**: our range (25-90 A) holds at town speed only. Reports of 200-350 A at high speed or on worn wheels mean the coasting brake is then no longer weak ([2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1951956), [2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4074070)). Worth checking what our model does above 60 km/h: once the accelerator reaches its end position the current should rise.
3. **Source of the coasting value**: tied to drive step 1 ([2010-11-08](https://www.k-report.net/discus/archiv2010/48/385-archiv-32.html#POST1952081)), not a setting of its own.
4. **Top speed**: 92 km/h ([2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073915)) speaks for our 80.6 km/h on the level against ČKD's 65, which is the design speed ([2019-06-19](https://www.k-report.net/diskuse/archiv2019/48/24410-archiv-2.html#POST4073898)). Gradient unknown, so not proof.
5. **Rescue button with the pedal parked**: posts say no electric brake, without the exception for a parked pedal in the DPP material. Not a contradiction; nobody mentions the case.
6. No post supports or denies LO at step 3 against step 5, the brake currents 140/170/210/250 A, or the order of the bogies.

## 4. Other types

- 14T: two emergency modes; HP2 overrides the dead-man and door checks and releases the brakes without wire voltage. A car left in drive on an insulator, pushed off it, ran away in June 2010, [2010-06-15](https://www.k-report.net/discus/archiv2010/48/513-archiv-38.html#POST1820009), [2010-06-20](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1824959), [2010-06-22](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1827061). The hand controller stays where it is put, [2010-06-21](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1825452).
- With emergency drive on modern cars the only control that always works is the red hard-wired button, [2010-06-20](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1824959).
- TV8 (T3G, KT8): regenerates up to a set wire voltage, then sends the rest to the resistor, and does not check for a dead wire, [2014-01-31](https://www.k-report.net/discus/archiv2014/48/24410-archiv-1.html#POST3015024). TV8 hand controller about 8 + 8 steps (poster unsure); TV1 (T3M) stepless, [2010-06-22](https://www.k-report.net/discus/archiv2010/48/513-archiv-39.html#POST1826449).
- T3M: Prague drivers handle it like an accelerator car; it can hold about 100 A through a curve without a jerk. Former driver, [2012-09-13](https://www.k-report.net/discus/archiv2012/48/49827.html#POST2598563).
- T6A5 and KT8D5 both use TV3; the KT8 has it twice and can run on half, [2007-11-04](https://www.k-report.net/discus/archiv2007/48/132207.html#POST868897).
- T6A5 doors: separate buttons for front, all, pre-selected and close all, independent of each other, [2010-12-14](https://www.k-report.net/discus/archiv2010/48/513-archiv-73.html#POST1987159). In a T6A5 pair everything is worked from the front; in a T3 the rear cab must be visited for lights and heating, [2016-08-27](https://www.k-report.net/discus/archiv2016/48/24410.html#POST3614131).
- K2: resistor bands up to 500 C on a heavy start and 600 C climbing at creep, test in Prague, [2021-10-13](https://www.k-report.net/discus/messages/48/328653.html#POST4379012). Descent failures: an RT6N2 lost its electric brake to a motor short and the discs could not carry the whole descent alone; KT8N had water in its cabling, [2025-11-13](https://www.k-report.net/discus/messages/48/24410.html#POST4756658).
- Gearboxes: T3 and T6 single-stage, KT8 two-stage, [2017-09-04](https://www.k-report.net/discus/archiv2017/48/49827.html#POST3796446).
- 15T against KT8N, play in the drive, [2022-08-01](https://www.k-report.net/discus/messages/48/575.html#POST4461108).
- T2: dead-man pedal, stiff brake pedal on which the foot could rest, [2013-12-24](https://www.k-report.net/discus/archiv2013/48/462.html#POST2982498), [2012-09-13](https://www.k-report.net/discus/archiv2012/48/49827.html#POST2598342).
- Barrandov: the equipment was changed for the new line and sounds different, [2014-05-28](https://www.k-report.net/discus/archiv2014/48/24410-archiv-2.html#POST3101929).

## 5. The network

- Prague substations: 22 kV in, about 660 V DC without load, [2009-02-05](https://www.k-report.net/discus/archiv2009/48/49827-archiv-1.html#POST1312777) (2009). Nominal 660 V +-10 % and regeneration peaks near 900 V, [2012-06-21](https://www.k-report.net/discus/archiv2012/48/49827-archiv-2.html#POST2528910) (2012); another post gives 600 V +20/-30 %, [2012-06-22](https://www.k-report.net/discus/archiv2012/48/49827-archiv-2.html#POST2530237) (2012).
- Regenerated energy reaches other sections over the substation's busbar, so braking resistors are rarely needed, [2013-11-21](https://www.k-report.net/discus/archiv2013/48/49827.html#POST2955618) (2013). Barrandov is named as an exception, [2013-11-24](https://www.k-report.net/discus/archiv2013/48/49827.html#POST2958020) (2013).
- A braking car with regeneration briefly fed a dead section and a standing accelerator T3's motor-generator came to life; a driver's tale from Slovakia, [2014-01-30](https://www.k-report.net/discus/archiv2014/48/24410-archiv-1.html#POST3014758) (2014); the mechanism is confirmed as possible, [2014-01-31](https://www.k-report.net/discus/archiv2014/48/24410-archiv-1.html#POST3015024).
- Switch signals and blocking: see 11 (2010).
- Night limit of 40 km/h in chosen zones from 22:00 (2006); an observer saw 90 % of drivers in the centre under 30 km/h at night, [2006-07-31](https://www.k-report.net/discus/archiv2006/48/107121.html#POST515772).
- Modřany line in 2006: 50 km/h between Belárie and Černý kůň, 40 km/h on the bridge past Nádraží Modřany, two 20 km/h restrictions between Pobřežní cesta and Přístaviště, [2006-09-22](https://www.k-report.net/discus/archiv2006/48/108913.html#POST549072). Old: context only.
- Evropská, 2006: about 13 min to Dejvická with signals and 10.5 min without; about 2.5 min lost at signals each way even with skilled drivers, [2006-05-25](https://www.k-report.net/discus/archiv2006/48/94835.html#POST478949).
- The bell before starting was a rule of D 1/2 in 2006, [2006-08-09](https://www.k-report.net/discus/archiv2006/48/107555.html#POST522217).
- First T3 pairs ran in 1964 with a separate door attendant, [2016-06-25](https://www.k-report.net/discus/archiv2016/48/49827-archiv-1.html#POST3583957).

## 6. Where to ask

| Thread | State on 2026-12-23 | Verdict |
|---|---|---|
| [Tramvaje Tatra typů T a K](https://www.k-report.net/discus/messages/48/24410.html) | 591 posts, last 30 Nov 2026 | **Best.** Technical and helpful; people who know the T3's circuits write there |
| [Všeobecná tramvajová diskuse](https://www.k-report.net/discus/messages/48/49827.html) | last 15 Dec 2026 | second choice |
| [Tramvaje v Praze](https://www.k-report.net/discus/messages/48/513.html) | 18,455 posts, last 23 Dec 2026 | drivers read it, but it moves fast and drifts |
| [Tramvajové hry a simulátory](https://www.k-report.net/discus/messages/238/108755.html) | last 2 Feb 2022 | dead |

- Tone: short, direct, informal. A 2023 request for drawings for a simulator was met with "what will you do with them?" and long, useful advice, [2023-02-13](https://www.k-report.net/discus/messages/48/333307.html#POST4516197). Say what is already read, then ask few exact questions. "How do you drive a T3" got only a link to a manual in 2012, [2012-04-12](https://www.k-report.net/discus/archiv2012/48/49827-archiv-1.html#POST2466009).
- Posting: a form below the thread asks for user name and password; e-mail is optional; the poster must agree to processing of personal data. Attachments are possible. No length limit is shown.
- Registration: posts by unregistered guests appear in this thread's 2018 archive and in all nine later sub-archives, so guest posting has been possible. The help section now says only registered users may post here, guests only to the editors.
- The rules are in the help section's ["Úvod"](https://www.k-report.net/cgi-bin/discus/discus.pl?pg=instructions): use the thread that fits best, no advertising without the editors' consent, and a post can be edited for 30 minutes.

Worth asking, since the forum has not answered it: LO and which step hands over to the shoes (1), currents of brake
steps 1-4 (4), what easing the pedal does (6), which bogie's track brakes come first (7), a fast change from drive to
brake (8), FUNKCE ČB and the brake lamps (13).
