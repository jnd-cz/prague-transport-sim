# What brings a player back: the driver's book first, then a short duty, then the working day (#1668)

Status: **step 1 chosen by the maintainer on 1 January 2027** (the driver's book and its summary come first). Steps 2
and 3 stay proposed (31 December 2026). No code. The maintainer's answers of 1 January are written in below, each with
that date: the summary's measures, rides left early, the list sent on the player's word, the autopilot by stretches,
the device's number and a nickname. Question 2 (when) was answered the same day: beside the gates. The first slice has
its issue, #1675. Its two points were answered that day too: a ride left early is kept by itself after a minimum time
(question 7), and a stretch is *ridden* if the autopilot held the controls at any moment of it. No question is open. The
website, the community and replays are designed in their own record,
[the website and community](2027-01-01-website-community.md).

The inventory of what the game has today, the list of earlier ideas and the table of options A to J are in
[#1668](https://github.com/jnd-cz/prague-transport-sim/issues/1668). This record holds the design of the options that are
recommended, and the reasons for the order. Read on main `910ff4c9`, in the code; nothing was run.

## In short

1. **First, in one of the next alphas: the driver's book and a better end card.** Every ride is kept in the
   browser, one left early too. The end card is a summary of how it was driven, beside your last trip on that line.
   Menu and HUD only.
2. **With or after one game (gate 3): a short duty** of 15, 30 or 60 minutes, then the duty of the day and more lessons.
3. **After the beta:** the driver's whole working day, vehicle types, economy.

The beta's five gates do not change. None of this is a gate.

## What it must keep to

- **The city's page only.** The line game's own end screen (`src/main.js` `showResults`) gets nothing new.
- **Only real driving is praised.** A passed signal, a collision, a derailment or speeding never sits under a good result.
- **Everything stays open.** No line, vehicle or ride is locked behind progress.
- **Nothing is lost by staying away.** No streaks, no rewards by the day.
- **Nothing leaves the browser without the player's click.** Until 1 January 2027 this line read "No account, no server
  part, no player ID". The maintainer then asked for the list of rides to be sent to the server on the player's word:
  first for the project's own reading, later to share results with others. Accounts, a leaderboard and all players'
  figures are named for the game's website, later. They are designed there, not in this step.

## Step 1a: the driver's book

**What the player does.** They drive as today. After a trip's last stop the book has one more line. A new part of the menu
shows the trips, newest first, and totals by line: trips, stops on time, clean trips, the best share on time.

**What it rests on.** #559: the maintainer asked for it on 13 November 2026, with the time left open. It was then folded
into #733's list.

**One entry**, about 420 bytes as JSON:

| part | fields |
|---|---|
| which trip | the day, trip, line, first and last stop driven, planned departure, km |
| times | the stops driven, and each timed stop's deviation in seconds |
| passengers and comfort | passengers carried, comfort points lost |
| faults | the penalties by kind, as `src/rideGame.js` counts them |
| how it was driven | which stretches between stops the autopilot drove, waits skipped, goes back to an earlier stop, controls, the rail's state, traffic, vehicle |
| for later readers | the entry's version, the game's version, and the ride's own random number, so two devices' lists join later without doubles |

**What counts**, #559's open points, proposed:

- **A trip, not a run.** A vehicle's run can last from morning to night. The game already closes each
  trip by itself (`tripEnd`, and `ended` for the run's last).
- **Finished** means its last stop was reached. A trip begun at a later stop counts from there and says so.
- **A ride left early is kept too, by itself, after some minimum time** (the maintainer, 1 January 2027). A ride left
  sooner leaves nothing in the book. Proposed for the minimum: 3 minutes of the trip's own time, a pause and a skipped
  wait not counted. That is about two stops, as ten stops take about 15 minutes by the pinned timetable. The figure is
  one constant, readable in F8 or `window.game`. From then on the entry is written at each stop's departure, at every
  pause and on the way to the menu, and written over until the trip ends or is left. So a closed tab loses one stop at
  most, and nobody is asked anything. It is marked *left at* its last stop, shows the same summary for the part driven, and
  stays out of the totals by line, which count whole trips. A trip ended by a derailment is kept the same way, with
  its cause. This reads "save" as keeping the ride's record. Its place is already kept for Continue
  (`src/rideKeep.js`).
- **The autopilot, by stretches** (the maintainer, 1 January 2027: a ride can be part driven and part ridden, and a stop
  counts where the player drove to it). Each stretch from one stop to the next is marked *driven* or *ridden*. It is
  ridden if the autopilot held the controls at any moment of it (agreed, 1 January 2027): a stop's time and stopping
  are the work of the whole stretch before it. Every measure of the summary counts the driven stretches only, and the entry says
  "18 of 29 stops driven". A trip ridden all the way is kept as *ridden* and stays out of the totals.
- **Rides without a timetable** (first drive, Take a ride, the free ride), replays and tests are not entered.
- **Going back to an earlier stop** is allowed and marked. Such a trip is not a clean one.

**Where it is kept.** `localStorage`, one key, the last 500 trips in full (about 210 kB) and the totals for good. What
follows from that:

- *Reset all settings* must not clear it. The book gets its own Clear, which asks first.
- It belongs to one address and one browser. The test site and the alpha each have their own. **If the beta moves to
  another address, every book stays behind.** So it needs *Save to a file* and *Load from a file* from the start.
- Safari may clear a site's storage after about a week without a visit. That is from general knowledge and is to be
  checked. The file is the remedy there too.
- Two open tabs: read again before each write, so neither loses the other's trip.

**The list of rides** (the maintainer, 1 January 2027). The menu's part lists the rides, newest first. Each opens its
summary, the one its end card showed. One ride can be deleted, or the whole list cleared. *Save to a file*, *Load from a
file* and *Send my rides* sit beside it.

**Sending the list** (the maintainer, 1 January 2027: first for the project's private analysis, later as a way to
share results). Proposed for the first form:

- **It goes the way a note goes** (#350). `feedback.php` takes it in as a note of kind `book`, within its caps, stores
  no IP address, and nothing reads it back over HTTP. `deploy.py --pull` moves it off the host. No new endpoint, and
  nothing public. 500 entries are about 210 kB, under a note's 2 MB.
- **The form shows what goes** before it goes, as the performance report does.
- **The device's random number goes with it** (agreed, 1 January 2027: devices must be told apart; one player on
  several devices with one history comes later, with accounts). It is made in the browser, named in the form and tied
  to no name or address. *Clear* makes a new one. It is the project's first player ID. An account would later join
  several devices' numbers, so nothing sent before it is lost.
- **A nickname, if the player fills one in** (the maintainer's question of 1 January 2027; proposed: yes). It is
  optional, at most 24 characters, kept as text. It is shown to nobody while nothing is public. Before any page shows
  it to others it needs a rule on what a name may be and a way to hide one.
- **Sharing comes later and is not this step.** A page that others read needs a store that is read back over HTTP, a
  name the player chooses, and a way to tell a driven result from a typed one. That belongs to the website's design.

## Step 1b: the end card

Today the card shows points, penalties and a deviation for each stop. Proposed, in this order:

1. **On time: 26 of 29 stops.** Each stop in a colour:

   | colour | departure |
   |---|---|
   | green | 0 to 179 s late |
   | yellow | 180 to 299 s late |
   | red | early |

   These are the colours of the operator's dispatching screen as a post of 2009 gives them
   ([prague-time.md](../research/forums/topics/prague-time.md), PV22). The rule in force has the same 179 s at a stop on
   the way and 59 s at the first stop ([rules-d1-2.md](../research/prazsketramvaje/rules-d1-2.md), D12-J1). The game's own
   grace of 5 s before the time stays.
2. **Ride: calm, or where it was rough.** From the comfort points already counted, per kilometre.
3. **Clean trip**, or what broke it: signal, collision, speed, derailment, doors, a missed stop.
4. **Against your last trip on this line,** once the book has one: "3 more stops on time than on 28 December".
5. **One thing to try next,** chosen by a fixed rule from the largest loss: "You left Anděl 12 s early. Wait for the time."
6. **Next:** the next trip of this run, the same trip again, the menu.

**The points stay** on the card, smaller. They cannot be the measure: a stop is worth up to 55 and each passenger one
more, so a trip of 44 stops beats a better driven one of 18. Shares do compare.

**The measures of the summary** (the maintainer, 1 January 2027: not one number but a summary of several, and he named
these). The same rows are the ride's entry in the book, so the list shows them for every kept ride.

| measure | what the game has today | what is to be added |
|---|---|---|
| stops served | a missed stop is a penalty (`src/stopRules.js` `missed`) | served of those that had to be served, as a count |
| on time | each stop's deviation in seconds | the colours above |
| stopping accuracy | within 3 m of the stop point earns a bonus, over 4 m past it a penalty (`arrived`) | the distance in metres at each stop. **Not judged where another tram stood ahead at the platform** (the maintainer): the game has to note that at the moment of stopping |
| passengers' comfort | points lost for acceleration over 1.5 m/s², jerk over 2.2 m/s³ and 1.0 m/s² sideways (`src/rideGame.js`) | as rough moments per kilometre, and where the worst was |
| top speed | not kept | the highest speed, and the most over a limit |
| penalties | counted by kind | nothing |
| emergency brake applications | the cab's command exists (`emergency`, `src/cabCommands.js`); not counted | a count, and where each was (the maintainer, 1 January 2027) |
| drive pedal presses per stop | not counted on the page. A bench counted them for the autopilot (#431) | counted for the player |
| energy drawn | not counted on the page. The same bench gave it (#431) | kWh for the trip and per kilometre |

Pedal presses and energy are **shown, not judged**, beside the last trip on that line. No source in the repository says
what figure a good driver reaches, and a colour on them would reward coasting into lateness. The list is open: a new
measure is one more row in the entry, and the entry carries its version.

## Step 1c, optional: what is on today

One line in the menu on a day with something real: the Christmas trams until 6 January, car 5572's round, later line 42
(#1551) or a new timetable. It takes the dates the game already holds (`src/season.js`) and opens the trip where there is
one to drive. A day with nothing on shows nothing.

## Step 2: a short duty

**Why it comes first in step 2.** Of the 7,286 tram trips on Wednesday 21 October 2026:

| | shortest tenth | median | longest tenth |
|---|---:|---:|---:|
| a trip, minutes | up to 25 | 43 | from 61 |
| a trip, stops | up to 18 | 30 | from 44 |
| ten stops in a row, minutes | up to 12 | 15 | from 19 |

Two trips in a hundred take 15 minutes or less. The game lets a run start at a later stop, but not end at an earlier one.
So a player with a quarter of an hour has only the first screen's two rides, or a trip they will not finish.

**What the player does.** They choose 15, 30 or 60 minutes, and a line or "any". The game offers three stretches of real
runs leaving soon. At the last stop a colleague takes over, and the end card comes.

**What it rests on.** Drivers really are relieved on the way: at Palmovka, Anděl, I. P. Pavlova, Hradčanská and Nádraží
Braník on working days ([operating-practice.md](../research/operating-practice.md), 35, a list of 2018). The changeover
takes under two minutes ([stops.md](../research/forums/topics/stops.md), B69). The feed has the trams' runs, not the
drivers' duties, so **which stretch is one duty is our choice, and the game should say so.** A stretch ending at one of
these five places is preferred; a 15 minute one often will not.

**What it needs.** An end stop for a run (`src/cityRun.js`, `src/rideGame.js`), a small change of the rules and a page
test. The menu's part should wait for gate 3, which rebuilds the Drive tab as the line games leave it (#1413). The loading
screen between rides is #1315.

## Step 2: the duty of the day

The same stretch for everyone on that date, picked from the date alone, as the greasing car's sheet is. A new one each day,
or one a week. At the end the player can **copy the result as text** and send it to whomever they like:

> Tram duty of 14 January · line 22, Národní divadlo – Pohořelec · 8 of 8 on time · calm ride · clean

No table of players and nothing sent to us. Anyone can type a false line; among friends that does not matter.

**What makes two results comparable, and what does not:**

- **The same trip for all** needs the timetable the game ships, not the newest one a player's page fetched. It is being
  changed now (#1436), so this waits for it.
- **The rail and the seed** are fixed by the date.
- **Traffic is not the same.** "Automatic" lowers it on a slow computer (`src/trafficAuto.js`). The text should name the
  level, or the duty should set Low for all.
- **It is not the same drive to the second.** The junctions answer to when the tram comes, as in reality.

## Step 2: more lessons

The first lesson's engine (`src/lesson.js`) waits for what the tram does, so more scripts can use it. In order:

1. **A calm ride:** gentle starts and braking with passengers aboard. The maintainer's idea of 24 December 2026 (#1450).
2. **Signals and switches:** calling a signal, the contact, the switch iron.
3. **A wet rail:** sand before the slippery place, longer braking.

A lesson done is a line in the book. It unlocks nothing.

## Step 2: lines learned

A map of the network with what you have driven, from the book's trips: 37 lines and 630 platforms on that Wednesday. New
drivers in Prague drive at least 50 hours on a line with an instructor
([web-notes.md](../research/prazsketramvaje/web-notes.md), § 4.3). **No source in the repository says that a driver must
be signed off for each line,** so the game should not claim it. It is a map of where you have been.

## Step 3: after the beta

- **A driver's working day.** Sign on at the depot, take over the tram, drive, break, relief, sign off. The shifts are
  known roughly, with one example from 3:53 at Motol ([web-notes.md](../research/prazsketramvaje/web-notes.md), § 4.2 and
  4.3). A break needs 15 minutes and the time to turn round
  ([prague-time.md](../research/forums/topics/prague-time.md), PV71). It needs the desk's dead controls for the
  start-up (#640) and the short duty. Few will drive eight hours, so it must be possible to leave and continue.
- **Vehicle types** you have driven and met. Only the T3 can be driven now. It waits for #1520's types and for car 2272
  (#1552). The other trams' fleet numbers are dealt by the game, so a notebook of numbers seen would be false.
- **An economy score** in the advanced controls (the maintainer, 4 November 2026, #221). It needs the energy drawn, and no
  source in the repository says that Prague judges a T3's driver by it.

## Not done, and why

- **Streaks, daily rewards, offers that expire.** They work by pressure, not by the drive.
- **Levels, coins, locked lines or vehicles.** Everything is open now. A lock takes it from the people who already play.
- **A leaderboard before the beta.** The browser counts the result, so anyone can send any number. Making it true needs a
  replay on a server or accounts. It would also store names. The maintainer names a leaderboard, accounts and all
  players' figures as later parts of the game's website (1 January 2027). This step only keeps what they would read.
- **Points for speed or for catching up.** They reward the driving the rules forbid. Drivers win time at stops and signals,
  not with 70 instead of 50 ([prague-time.md](../research/forums/topics/prague-time.md), PV19).
- **A quiz from DPP's exam.** The tests are private reference and are not reproduced.

## How we would know that it works

Nothing is sent without a click. So **how many players come back cannot be measured** for all of them, only for those
who send something. The four numbers were agreed on 1 January 2027 (question 5).

| what | how | what it tells |
|---|---|---|
| Four numbers from the book: trips begun, trips finished, days played, lines driven | added to a note or a performance report the player sends, named in the form's list of what is sent | whether those who write play on more than one day, and whether trips are too long to finish |
| A sent list of rides | *Send my rides*, at the player's click (step 1a) | days played, rides left early and where, whether a player's stops on time improve |
| A question in the changelog | an ordinary note | what they would miss |

Only people who write are counted, and they are the keenest. A counter on the server, one number a day with nothing about
who, would count everybody. It would send something from each player without a click, which the game does not do today.
**It is not proposed.**

**The first step works if,** some weeks after its alpha, notes come from people with trips on three or more days, and some
of them mention the book. If nobody opens it, step 2 is thought over again before it is built.

## Why this order

- **The book comes first because everything later reads it.** Lines learned, duties and types are views of the same
  entries. A trip driven before the book exists is lost for good.
- **It is the smallest piece** and touches the menu and the end card, not the simulation. It can go beside gate 2's lane.
- **The short duty is worth more to a casual player,** but it belongs in the menu that gate 3 leaves behind.
- **The working day is what this game could do best,** and the one that needs most of what is missing.

## Questions for the user

1. **Which direction first?** Recommended: the driver's book with the better end card. The other candidate is the short
   duty, if you would rather serve the casual player before the enthusiast. *Answered, 1 January 2027: the book of
   rides in the game comes first.*
2. **When?** Recommended: in one of the next alphas, beside the gates, once a menu lane is free. The alternative is after
   gate 3, all together. *Answered, 1 January 2027: beside the gates. The first slice is #1675. Said of the server
   side the same day: ready by the beta as far as it gets, holding no release.*
3. **Do the points stay the main number?** Recommended: no. Stops on time, a calm ride and a clean trip come first, the
   points below them. *Answered, 1 January 2027: a summary of several measures, listed in step 1b.*
4. **Does a trip under the autopilot count?** Recommended: it is entered as ridden and left out of the totals.
   *Answered, 1 January 2027: by stretches. Ridden stretches are marked, driven ones count (step 1a).*
5. **May a note carry four numbers from the book?** Recommended: yes, named in the form, sent only with a note or report
   the player sends. *Answered, 1 January 2027: yes.*
6. **Does a sent list of rides carry a random number made in the browser?** Recommended: yes, named in the form and
   renewed by Clear. Without it two sendings of one player cannot be told from two players. *Answered, 1 January 2027:
   yes, a number for each device.*
7. **Is a ride left early kept by itself, or only when the player says so?** Recommended: by itself, at each stop, pause
   and menu. Deleting a ride from the list is the player's way to say no. *Answered, 1 January 2027: by itself, after
   some minimum time. Proposed: 3 minutes of the trip's own time (step 1a).*
