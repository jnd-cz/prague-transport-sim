# Tram-fórum (tram-forum.prazsketramvaje.cz): what it says about the open T3 points

Read 2026-12-23, public pages only. Every link is to one post; the date is the post's. Writers are named by role only, as they
describe themselves or as their posts show ("role unknown" otherwise). Short names used below:

- **workshop electrician**: says they work on the cars' electrics in the workshops
- **workshop technician**: central-workshop knowledge, quotes type drawings
- **fault-support driver**: drives T3s, advises other drivers on faults by phone
- **driver**: writes as an active driver
- **scheme reader**: enthusiast with electrical training who reads ČKD's TR 37 scheme and hosts the T3SU scans. Our notes use the
  same scans, so this person confirms our reading but is **not an independent source**

Confidence: **high** = someone with first-hand work on it, uncontradicted; **medium** = one such person, or a reading of the scheme;
**low** = second hand, unsure or role unknown.

## 1 Coverage

285 requests (front page + 284), all answered 200, one at a time, about 4.3 s apart. Nothing refused. Images and attached diagrams need
an account ("no permission to view attachments"), so the scheme cut-outs in the long circuit posts were not seen.

| thread | board | pages fetched | dates |
|---|---|---|---|
| [Technologie v tramvaji](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=20&t=585) | Archive | all, 545 posts | 2005 – 21.2.2011 |
| [Otázky a odpovědi k technologii v tramvaji](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=548) | Vehicles | all, ~1045 posts | 2005 – 14.3.2026 |
| [T3, T3M, T3SU, T3SUCS](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=574) | Vehicles | first page, start 3765–4065, every 8th page from 1530 to 3690; ~4076 posts | 2005 – 17.9.2026 |
| [Výhybky](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=20&t=794) | Archive | all, 387 posts | 2005 – 2011 |
| [Trolejové vedení, napájení](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=13&t=1445) | Tracks | all | 2007 – 26.4.2025 |
| [Chci se stát řidičem](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=16&t=1517) | Operation | start 0, 345–825 | – (sampled) |
| t=1304 Elektrotechnika, 1257 skluz/smyk, 906 Spojovací kabel, 909 Couvání, 1499 Kolo–kolejnice, 869 Kurzy, 1023 Tram-zvuky, 1278 Pantografy, 1436 Vozový park a oprávnění, 1065 Simulátory, 555, 1393, 1590, 1897 | mostly Archive | all | 2005 – 2012 |

**How it was read:** all fetched text was searched by technical words; long threads were read through that filter, so a relevant post
without any of the words can be missed. Topic lists were read for boards 13, 14, 16, 17, 20 and the first page of 23.

**Not read:** the rest of t=574; T3R.P (868), T6A5 (1448), KT8 (543), 15T (1231), 14T (544), Návěsti (754), D 1/2 amendments (1373),
forum operation (570) and the boards outside Prague. *Tram-zvuky* is about stop announcements, not equipment noise.
*Simulátory* has nothing technical about the T3.

## 2 Answers by open point

### 1 LO relay and the hand-over to the shoes: partly answered
- **Full shoes only on step 5 (parked), after the electric brake falls below 120 A. On steps 3 and 4 only the first stage can come in**,
  and its trigger is the accelerator roller returning past finger 3, not the falling current. Below step 3 the shoes never come in; after
  unparking, the first stage holds until the first drive press. Scheme reader, ([141489](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489), 5.2.2011). Medium (from the scheme, not observed).
- LO is held by any one of: ≥ 120 A in the electric brake; emergency drive (HP) on; brake pedal at step 4 or lower. Same post.
- An earlier version by the same writer: first stage when the roller reaches the lowest finger, second below about 140 A; an edit adds that
  this may apply to step 5 only ([91934](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91934#p91934), 16.3.2008). The 2011 post is the later one.
- A reader (role unknown): the first stage does come briefly before the second; stopping on it alone is possible but hard and depends
  on the car ([91901](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91901#p91901), 15.3.2008). Low to medium.
- **From service:** in August 1998 (type not stated, the LO points to a T3) the shoes did not come in, and the car, though braking, **kept rolling until the track brakes were used**. The
  driver thinks an arc chute had fallen in the LO relay, and says that switching control off would have stopped it ([174984](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=174984#p174984), 13.1.2013). Our inference:
  the electric brake alone does not finish a stop. One case; brake step and gradient not stated. Low to medium.
- **Not answered:** whether a T3 held on step 3 or 4 on the level stops or creeps. No driver says it.

### 2 First shoe-brake stage: partly answered, no force
- Second stage = no current in the actuator, full spring. First stage = reduced current through a resistor, partly overcoming the spring.
  Released = full current. **The first stage must hold the tram in normal circumstances.** All actuators work together. The drive press
  closes M1, before the line contactor, and that releases the shoes. Role unknown, well informed, correcting the fault-support driver
  ([86599](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86599#p86599), 9.12.2007); the resistor and two contactors also in ([86582](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86582#p86582), 9.12.2007). Medium to high.
- F2 with the partly released shoes is what makes the start smooth. Fault-support driver ([86586](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86586#p86586), 9.12.2007).
- Rolling back at the start is a known weakness of T3 and T3R.P; the 14T was the first to solve it. Same person ([86588](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86588#p86588), 9.12.2007). Medium.
- Trojská: one reader expects the shoes (full stage) to hold there without wedges, even with one actuator out ([78133](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78133#p78133), 22.6.2007); wedges are the
  rule there ([78128](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78128#p78128), 22.6.2007). A T3R.PV set did slide down at Hadovka with badly adjusted brakes ([78166](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78166#p78166), 22.6.2007). Low for numbers.
- **Not answered:** any force, percentage or gradient for the first stage alone.

### 3 Drive step 1: mostly answered, 220 A
- **220 – 290 – 360 – 420 – 480 A**, workshop technician ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008). A driver: a classic T3 never draws less than about 220 A ([47634](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47634#p47634), 2.12.2005).
- The workshop electrician says 240–260 A for the smallest press ([73211](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73211#p73211), 30.3.2007). Two against one; medium to high for 220 A as the set value.

### 4 Brake steps, ammeter, coasting current: answered
- **140 – 170 – 210 – 250 – 340 A**, then two track-brake steps with the electric brake kept at step 5; the pedal latches below step 5.
  Workshop technician ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008). High.
- **Coasting ("preparation") current 40–60 A, but up to 200 A at higher speed, when it clearly brakes the car.** It flows through one bogie
  (the writer thinks the front), the ammeter shunt, B1, the accelerator and B2. Workshop electrician ([73190](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73190#p73190), 30.3.2007). High for the behaviour.
- So the ammeter does show the current in the brake circuit. A viewer describes the needle dropping to 0 on release and then
  jumping to 50 ([73206](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73206#p73206), 30.3.2007). A driver sees the motor current on it ([130216](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=130216#p130216), 15.7.2010).
- On a descent the accelerator adds resistance so that the coasting current stays under about 80 A. Role unknown ([74517](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74517#p74517), 19.4.2007). Low to medium;
  it does not fit 200 A unless the 200 A is a short peak. **Worth asking.**
- The only difference between coasting and brake step 1 is field shunt F2, which opens when the brake pedal leaves 0. Scheme reader
  ([142729](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=142729#p142729), 21.2.2011). If F2 fails to close, the car brakes as soon as drive is released and the ammeter jumps ([141496](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141496#p141496), 6.2.2011), ([141511](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141511#p141511), 6.2.2011).

### 5 Which steps drivers use: thin
- **Trojská uphill: full drive is ordered. Downhill 20–25 km/h, and the speed must keep varying**: holding one step at constant speed can
  overheat the accelerator. Workshop electrician ([73211](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73211#p73211), 30.3.2007). High.
- Standing or creeping on a low drive step uphill risks welding a finger to the drum. Driver's question ([130314](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=130314#p130314), 17.7.2010), answer ([130336](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=130336#p130336), 18.7.2010). Medium.
- Many drivers do not use the parked position at a stop. The car still holds, but the stop lamps are off ([78109](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78109#p78109), 22.6.2007), ([78110](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78110#p78110), 22.6.2007). Medium to high.
- Drivers new to the T3R.P make about 75 % more drive presses than a classic T3 driver would. Role unknown ([74391](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74391#p74391), 17.4.2007). Low for the number.
- **Not answered:** the usual steps for a normal stop or start.

### 6 Easing the pedal to a lower step: nothing found
- No post says that easing from a higher to a lower step is forbidden or harmful. Point 1's trick (easing the brake just before the second
  stage) implies drivers do it ([91934](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91934#p91934), 16.3.2008).

### 7 Track brakes: partly answered
- **Step 6 = rear bogie, step 7 = rear and front.** Scheme reader ([91541](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91541#p91541), 10.3.2008). Agrees with ČKD, but is not independent of it. Medium.
- Pedal emergency braking = electric brake at step 5 plus the magnets; **no shoes on top**. Driver ([204099](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=204099#p204099), 26.4.2016), confirmed for the principle by
  the fault-support driver ([204102](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=204102#p204102), 26.4.2016). High.
- **Rescue button:** drops the safety relay; shoes and track magnets on. The electric brake works too if the pedal is off 0. Its
  purpose is that the driver can brake and leave the cab. Workshop electrician ([89344](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=89344#p89344), 30.1.2008); traction cut ([89234](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=89234#p89234), 28.1.2008). High.
- Current: 60 A fuse a bogie ([74454](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74454#p74454), 18.4.2007); about 38 A (magnet FC33) or 41 A (FC34) each, and the on-board voltage sags whenever they are on.
  Workshop technician ([74584](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74584#p74584), 20.4.2007). High. With control off and repeated use the battery voltage falls steeply ([82473](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82473#p82473), 6.9.2007).
- Some T3SU have a collared push-button instead of a mushroom for the rescue brake ([155992](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=155992#p155992), 29.9.2011).
- **Not answered:** how strong it feels, how often drivers use it.

### 8 Fast change from drive to brake: partly answered
- Releasing drive: resistors R1/R2 come back in, then LS and M1 (and M2) open, then **B1/B2 close at once**: the car goes straight into
  coasting current. The brake then needs only F2 to open. Scheme reader ([142729](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=142729#p142729), 21.2.2011). Medium.
- If the electric brake does not build up, the shoes come in instead; their lamps go out again on releasing the pedal while moving.
  Fault-support driver ([84831](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=84831#p84831), 26.10.2007). High.
- **Not answered:** any time in seconds, or how long drivers coast in between.

### 9 Top speed and run-out: thin
- Second hand: a classic T3 was measured at 100 km/h downhill towards Vokovice depot ([41823](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=41823#p41823), 8.7.2005); a T3M set reached 82 km/h ([41899](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=41899#p41899), 9.7.2005). Low.
- **Uphill:** Modřany climb (U Libušského potoka – Modřanská rokle) no more than about 50 km/h for a classic or a T3R.P. Driver ([38323](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=38323#p38323), 18.5.2005).
  Usable as a check of tractive effort. Medium.
- On the Barrandov climb the accelerator is fully out only above about 35 km/h. Workshop electrician ([61894](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=61894#p61894), 20.10.2006). Medium.
- **Not answered:** run-out distances.

### 10 Section insulators: well answered
- Rule: all pantographs up, no traction current, regeneration off (D 1/2, as quoted in ([185275](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=185275#p185275), 21.1.2014)).
- On a T3 the MG contactor SN drops and **its rest contact sounds the buzzer briefly**; now rarely heard, because pantographs have two strips
  and pass quickly. Fault-support driver ([78003](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78003#p78003), 21.6.2007). High. The 600 V saloon tubes go out, emergency lamps stay ([35610](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=35610#p35610), 14.4.2005). A pass lasts at most
  about 0.2 s ([73754](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73754#p73754), 7.4.2007).
- Taken under power it kicks. The new diode insulators kick too ([146850](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146850#p146850), 21.4.2011), though one driver felt nothing at Bulhar ([153117](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=153117#p153117), 4.8.2011).
- **Diode insulator:** only about 10 cm is insulated ([146806](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146806#p146806), 21.4.2011). It exists so that nobody gets stuck, not so that one may draw current
  ([146850](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146850#p146850), 21.4.2011). Medium: drivers' view, against the signal's "with magnets" meaning.
- **Stopped on one:** the second car helps a set, a second pantograph helps a KT8, otherwise the next train. Role unknown ([35613](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=35613#p35613), 14.4.2005). Medium.
- With no line voltage a T3 must stop, since the accelerator loses its cooling ([35610](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=35610#p35610), 14.4.2005). Medium.
- In winter drivers press "Výhybka 0" under an insulator so that heating and regeneration do not burn it ([185256](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=185256#p185256), 20.1.2014), ([185280](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=185280#p185280), 21.1.2014).
- **Places.** Diode: Prašný most ([146806](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146806#p146806), 21.4.2011); Špejchar loop exit ([146845](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146845#p146845), 21.4.2011); I. P. Pavlova towards the centre ([146850](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=146850#p146850), 21.4.2011); Bulhar underpass
  ([153117](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=153117#p153117), 4.8.2011); below Královský letohrádek towards the centre ([216588](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=216588#p216588), 27.1.2019) (fitted 27.1.2019, a driver had nearly got stuck there ([216628](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=216628#p216628), 31.1.2019)).
  Ordinary: leaving Radošovická towards the centre ([198942](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=198942#p198942), 15.7.2015); Radlická after Křížová and after Braunova, both towards the centre and uphill,
  Braník, and Pankrác depot ([198943](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=198943#p198943), 15.7.2015); after Březiněveská towards the centre, two in a row, the first unwired ([219788](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=219788#p219788), 7.6.2020); Maniny, moved there
  in autumn 2018 ([226260](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=226260#p226260), 26.4.2025); near the top of Trojská ([38325](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=38325#p38325), 18.5.2005); on the Modřany climb ([38323](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=38323#p38323), 18.5.2005); Hlubočepy ([167481](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=167481#p167481), 16.6.2012).

### 11 Contact switches: mostly answered
- The switch reacts to a defined current of about **75 A**. Newer drives cannot be thrown by a drive press (overcurrent protection), and
  a diode stops regeneration from throwing them. Driver ([65304](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=65304#p65304), 18.12.2006). Medium. Another remembers 200 A, unsure ([47629](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47629#p47629), 2.12.2005): low.
- A T3's 220 A drive press is too much for an old switch and may damage it ([47634](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47634#p47634), 2.12.2005). **Throwing by drive current is strictly forbidden**, on
  pain of losing the licence; historic cars excepted ([47638](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47638#p47638), 2.12.2005). High.
- **MG + heating + cab heater + tubes together could throw an old switch**, hence the T3SU button that drops the heaters, a kind of
  "Výhybka 0" ([47634](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47634#p47634), 2.12.2005). It sits above the heater switches ([87510](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=87510#p87510), 31.12.2007). High.
- Speed: where the contact is far enough from the switch, well over 30 km/h ([55220](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=55220#p55220), 2.4.2006), even 35 km/h ([57746](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=57746#p57746), 3.7.2006). Bad ones need 5 km/h and the
  heating on, e.g. Lazarská from Národní třída ([57746](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=57746#p57746), 3.7.2006). High.
- "Výhybka 1" exists on every car. It also cuts traction on T6, KT8, T3R.P and 14T; the T3 is not in that list ([87510](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=87510#p87510), 31.12.2007).
- Contact order: setting, blocking, holding, release. **On a two-car T3 set both pantographs count; only the last one releases**
  ([56806](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=56806#p56806), 10.6.2006), ([56813](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=56813#p56813), 10.6.2006). High.
- **Not answered:** the distance in metres (one poster says about 30 m in passing ([47645](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47645#p47645), 2.12.2005)) and which direction the current sets.

### 12 Doors: mostly answered
- "Výstraha" sounds the buzzers **only at doors that are open**; "Bzučák" always sounds, including the one in the fuse cabinet.
  Workshop electrician ([72913](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=72913#p72913), 27.3.2007), corrected in ([72961](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=72961#p72961), 28.3.2007) (Výstraha sounds the cabinet too while any door is open). High.
- With the switch turned to closed, **the doors stay open until the warning is given**; the passengers' "signal to driver" button does the
  same, which drivers use when they check the second car ([72935](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=72935#p72935), 27.3.2007), ([72936](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=72936#p72936), 27.3.2007). High.
- The rule is 2 s of warning before closing (D 1/2, quoted in ([78595](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78595#p78595), 2.7.2007)). Medium.
- An open door blocks traction. The old panel switch that bypassed this is gone; pulling the signalling fuse defeats it. A door fault in the
  second car may not show in the cab at all. Fault-support driver ([98198](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=98198#p98198), 11.7.2008). High.

### 13 Panel: partly answered
- **FUNKCE ČB** (described for the T3R.P): releases the shoes, to roll off without a drive press or, pressed just before it, to start
  without a jerk ([74132](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74132#p74132), 12.4.2007), ([74141](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74141#p74141), 13.4.2007). Medium to high; whether it does the same on a T3 is not said.
- **MYCÍ STROJ:** bridges SN, so that the car can release and drive without a running MG ([78003](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78003#p78003), 21.6.2007), ([77927](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=77927#p77927), 20.6.2007). The Žižkov washer wire is nominally
  60 V, peaks 90 V ([77983](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=77983#p77983), 20.6.2007). In today's cars it no longer bridges the door block ([142729](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=142729#p142729), 21.2.2011). High.
- **Brake lamps in a set:** all three lit = leading car, only the third = towed car. Fault-support driver ([84831](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=84831#p84831), 26.10.2007). High.
- **Accelerator lamp:** lights on unparking; that alone does not mean the accelerator has moved ([141489](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489), 5.2.2011).
- **Tachograph:** since May 2001 required on every leading and single car; some old cars were excepted ([107098](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=107098#p107098), 16.2.2009), ([107105](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=107105#p107105), 16.2.2009). Medium.
- SVĚTELNÁ VÝSTRAHA, VENTILÁTOR, speedometer types: nothing found.

### 14 Sanding: partly answered
- **On old T3s the driver sands through a mechanical linkage, in front of the first wheels of the first bogie only**; the boxes are under
  the seats. T3R.P and T6A5 also sand at the second bogie on the left, electrically. Workshop technician ([79213](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=79213#p79213), 13.7.2007). High.
- In a slide: release the brake, sand, then brake again. Sanding locked wheels makes flats. Role unknown ([70374](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=70374#p70374), 22.2.2007). Medium.
- Grip is worst on half-wet or drying rail ([124025](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=124025#p124025), 26.2.2010). Low to medium.
- **Not answered:** what lever or pedal it is, how much sand, how often.

### 15 Prague changes to TR 37: best new material
- **The limiting relay OR is gone. An electronic regulator of the pilot motor (ERPM) replaces it.** Workshop electrician ([73190](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73190#p73190), 30.3.2007). High. A
  driver says that with an electronic relay the car brakes almost as smoothly as a thyristor one, but the accelerator stands still under HP ([78109](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78109#p78109), 22.6.2007), ([78112](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78112#p78112), 22.6.2007).
- The reverser of the led car is disabled on all cars ([82938](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82938#p82938), 15.9.2007). High.
- The maximum relay once needed a reset button on the T3 as well; now it resets on releasing drive ([84831](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=84831#p84831), 26.10.2007). High.
- MYCÍ STROJ bridges SN only ([142729](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=142729#p142729), 21.2.2011); the door-block bypass switch is gone ([98198](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=98198#p98198), 11.7.2008).
- Accelerator fingers were silver or silver-plated; today's copper ones stick ([138880](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=138880#p138880), 23.12.2010). Medium.

### 16 Sounds: partly answered
- **Drive press: LS, M1, R2, R1. At about 30 km/h F1, F4, F3, F2 in quick succession.** Workshop electrician ([73131](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73131#p73131), 29.3.2007). High. A listener counts
  four clicks, varying by car in loudness and speed ([73125](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73125#p73125), 29.3.2007).
- **Breaking 500 A is far louder than 250 A**; a short circuit is like a cannon ([108169](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=108169#p108169), 20.3.2009). The noise is the arc, not the contactor's metal;
  the track-brake contactors are loud too, but not heard in the car ([108172](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=108172#p108172), 20.3.2009). Role unknown, workshop knowledge. Medium.
- In a classic T3 the motor-generator's hum dominates ([73121](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73121#p73121), 29.3.2007). The classic T3 is the only type that does not whine ([38769](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=38769#p38769), 25.5.2005).
- Links to recordings of the accelerator and contactors ([73123](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73123#p73123), 29.3.2007) (not opened; 2007 hosting) and a US accelerator film ([88864](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=88864#p88864), 21.1.2008).

### 17 Two-car sets and faults: well answered
- **Through the coupler cable:** control, drive and brake steps with direction, track brakes, rescue brake, buzzer, direction and stop lamps,
  doors, information system. **Not:** side lights, saloon tubes, emergency lights, heating, cab items; the driver walks back to switch these.
  Role unknown ([55285](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=55285#p55285), 5.4.2006). Medium to high.
- The two 24 V supplies are not joined; each circuit is fed from its own car or from the leading one ([82938](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82938#p82938), 15.9.2007). Switching control on in both
  joins the charging, **and then the rescue button does not work and the stop lamps stay on** ([82942](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82942#p82942), 15.9.2007). High.
- Cable lost while moving: the second car stops on its shoes, the first drives on; if the cable tears, the first usually stops too ([82995](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82995#p82995), 16.9.2007). High.
- Maximum relay: only the faulty car loses traction and is dragged. The driver sees a brief full deflection on the ammeter and hears the bang if
  it is the front car ([84831](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=84831#p84831), 26.10.2007). High.
- Stuck R contactors: the car drives by itself at step 1. HP is the wrong answer ([74175](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74175#p74175), 14.4.2007). Medium.

## 3 Contradictions with our notes

1. **Steps 3–4.** Our notes have LO from step 5 and no stopping by shoes on 3–4. ([141489](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489), 5.2.2011) has the first stage coming in on 3–4. This would also
   explain ČKD's "from the 3rd step" beside drawings that show it past the 4th.
2. **Brake currents.** ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008) gives 140/170/210/250/340 A; the game has 160/211/262/306/350 A.
3. **Drive step 1.** 220 A here, twice, against 240 A.
4. **Coasting current** depends on speed: up to 200 A, not a constant 40–60 A ([73190](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73190#p73190), 30.3.2007).
5. **MYCÍ STROJ** bridges both SN and the door relay in ČKD's papers; in service only SN ([142729](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=142729#p142729), 21.2.2011).
6. **Buttons.** NEVYSTUPOVAT in our notes corresponds to "Výstraha" here; BZUČÁK also works at the doors, as a fallback ([72962](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=72962#p72962), 28.3.2007).
7. **Which bogie first:** rear ([91541](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91541#p91541), 10.3.2008), as in ČKD.
8. **Pantographs of a 2×T3:** here both cars' are up and pass the contacts in turn ([56813](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=56813#p56813), 10.6.2006); our web notes speak of the second car's only.
9. **Rescue brake and electric brake:** ([36514](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=36514#p36514), 20.4.2005) says shoes, track brakes and bell only; ([89344](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=89344#p89344), 30.1.2008) adds the electric brake when the pedal is
   pressed. The second writer works on the cars and explains the circuit.
10. **Buzzer at a section insulator** on a T3SUCS: only inferred in our notes, confirmed here ([78003](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78003#p78003), 21.6.2007).

## 4 Other types

- **T3M:** 28 drive and 12 brake positions, 100–520 A drive, 80–360 A brake ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008). Its fan runs on 600 V, so with no line voltage it may
  not go down Barrandov ([61787](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=61787#p61787), 19.10.2006). Weakest service brake of all types; the training car is held to 30 km/h down Barrandov ([61898](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=61898#p61898), 20.10.2006).
- **KT8D5:** drive 240–420–600–780–960–1140–1420 A, seven brake steps 240–1000 A including two with track brakes, latch below 5 ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008).
- **T6A5:** seven drive steps, the first latched for creeping; seven brake steps plus two of maximum and track brakes ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008).
- **Motor power:** T3 to T3R.P 40 kW, newer T3R.P and PLF 44, KT8D5 45, KT8D5.RN2P about 48, T6A5 about 50 ([91697](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697), 12.3.2008); T3 types TE022 and
  TE022J; other figures come from drawings and brochures that differ ([86243](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86243#p86243), 1.12.2007).
- **Progress (T3R.P):** original series motors; the digital version can brake to 0 but this is disabled for coupling ([74631](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74631#p74631), 23.4.2007), ([74638](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74638#p74638), 23.4.2007). Regulator
  cuts traction at 65 km/h, of no use on a descent ([226143](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=226143#p226143), 20.1.2025). Slip control works by itself; the skluz/smyk button turns it off and sands
  fully ([79232](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=79232#p79232), 14.7.2007). Whistling by variant ([73635](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73635#p73635), 4.4.2007).
- **Regeneration:** T3R.P family and 14T yes, T6A5 no ([79213](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=79213#p79213), 13.7.2007). Savings about 20 % for thyristor cars, 30 % for Progress (recalled) ([78313](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78313#p78313), 25.6.2007).
- **14T downhill at Modřany:** the car itself changes its speed limit between about 35 and 45 km/h, where other types run at about 50 ([139295](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=139295#p139295), 2.1.2011).
- **14T/15T:** emergency braking gives more electric brake than full service; discs only with the rescue brake or a bogie cut out ([204102](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=204102#p204102), 26.4.2016).

## 5 The network

- **Wire voltage:** regeneration lifts it to about 800 V as seen by a driver ([78575](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78575#p78575), 1.7.2007), over 900 V by hearsay ([78556](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=78556#p78556), 1.7.2007). That broke the 600 V tubes of
  old T3s until diodes were fitted ([66782](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=66782#p66782), 10.1.2007).
- **Substations** take 22 kV; when one fails, sections can only be bridged, there is no back-up supply ([68325](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=68325#p68325), 25.1.2007). Neither the rails nor the
  negative pole is deliberately earthed ([75137](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=75137#p75137), 4.5.2007).
- **Weak feeding, 2025:** Ohrada – Vozovna Žižkov – Spojovací ([226229](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=226229#p226229), 7.4.2025). Malovanka – Drinopol and Břevnovský klášter – Tomanova trip when
  several bunched trams start at once ([226235](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=226235#p226235), 8.4.2025). Drivers. High. A good rule for the simulation: starts of bunched trains add up.
- **T3 with accelerator not on Barrandov:** an empty one manages it, but the long descent overheats the accelerator plates ([61894](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=61894#p61894), 20.10.2006); the talk
  was of 4 minutes' cooling at the bottom ([61898](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=61898#p61898), 20.10.2006). Medium.
- **Switches:** built for up to 40 km/h as one driver heard; the lower limit comes from the law treating them as unsecured ([57756](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=57756#p57756), 3.7.2006). The holding
  contacts had to be lengthened for longer sets ([119767](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=119767#p119767), 1.12.2009). Contacts at Palmovka and elsewhere were removed in spring 2007 ([73908](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73908#p73908), 10.4.2007).
- **Radio switches:** the on-board computer sends the next direction once a stop is signed off ([55227](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=55227#p55227), 2.4.2006). A driver's figures ([185176](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=185176#p185176), 17.1.2014): four
  signals (left, right, straight and one more), extra beacons where two switches follow closely.
- **Rough or badly canted curves**: a driver's list of about a dozen places, useful for checking our track ([124025](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=124025#p124025), 26.2.2010).
- **Reversing** with passengers more than 30 m needs a service order (D 1/2 § 47, quoted ([55627](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=55627#p55627), 14.4.2006)).
- **Track-brake test** at the last stop before an 8 % gradient was dropped on 1.2.2005; at safety stops only the service brake is tested ([73078](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73078#p73078), 29.3.2007).

## 6 Where to ask

1. **[Otázky a odpovědi k technologii v tramvaji](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=548)** (Vehicles): the thread
   for exactly this; latest post 14.3.2026. Drivers and workshop people have answered here for twenty years. **Best place.**
2. [T3, T3M, T3SU, T3SUCS](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=574): latest post 17.9.2026, but mostly about which car is where.
3. [Trolejové vedení, napájení](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=13&t=1445) for section insulators; latest 26.4.2025.
4. *Technologie v tramvaji*, the best old source, is in the Archive and ended in 2011.

Tone: informal, helpful to concrete questions that show the asker has read up; some brusque remarks about the wrong thread. A few short
numbered questions suit it better than a list of seventeen. Posting and viewing attachments need registration. The rules page and any length
limit were not read. The forum is quiet, so an answer may take long.

**Still worth asking** (not answered here): does a T3 on step 3 or 4 stop on the level; does it roll back on the first shoe stage, and on what
gradient; the steps used for a normal stop; coasting time between drive and brake; run-out; how the sanding is worked; the direction a contact
switch takes with current; SVĚTELNÁ VÝSTRAHA.
