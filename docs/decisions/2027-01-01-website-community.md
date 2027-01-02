# The game's website and community: one address, a small server of its own, replays, by tiers (#1674)

Status: **proposed** (1 January 2027). What the maintainer decided that day is listed first, in two rounds of answers.
The rest is a proposal and ends in questions. No code in the repository. One page stood on the test site for a quarter
of an hour to ask the host what its PHP offers (*The host asked*, below).

It reads from [what brings a player back](2026-12-31-player-engagement.md) (#1668): the driver's book and a ride's
summary are designed there. This record says where a ride goes once it leaves the browser.

## In short

- **One host name for the front, the game and the server.** The browser's storage belongs to a host name, so settings,
  the book and installed packages stay together. Old releases kept for replays are the one thing put on another name.
- **A small server of its own,** in plain PHP with a database, in its own folder with its own tests. It grows by tiers.
- **A player is a device first, then a driver's card, then an account.** Each step joins what the earlier one sent.
- **A replay is the ride's inputs, tied to one release,** with a second, plainer form that any later release can show.
- **The site is Czech first,** with English beside it.
- **Players write on the site itself,** with no account at another service: notes first, then comments, then messages.
- **Seven tiers.** Tiers 0 to 2 are meant for the beta as far as they get. None of them holds a release.

## Decided by the maintainer (1 January 2027)

- **The name** is *MHD simulátor Praha*, in English *Prague public transport simulator*. A ride's title names the line
  and where it goes: "Linka 17 → Vozovna Kobylisy – MHD simulátor Praha".
- **Its own domain.** The alpha's address is temporary.
- **The community is the focus.** It needs a proper PHP set-up in place of single scripts. It can be developed apart from
  the game, with its own tests and a faster loop.
- **By the beta:** the address settled and the basic server features ready, as far as they get. No milestone of this
  holds the beta.
- **A driver's card before accounts.** Each device has its own number. One player on several devices with one history
  comes with accounts. A nickname is taken if the player fills one in.
- **Replays** are stored and shared. The traffic round the tram is not recorded. The old code is not kept alive inside
  the new. Old releases kept in folders or on another host name, with a replay sent there, is the way to examine.

In a second round, the same day:

- **The game at `/play/`,** old releases on another subdomain.
- **The server's code in this repository,** under `server/`.
- **Nobody registers with another service to talk about the game.** The site starts with the basics of its own:
  feedback notes from the website, comments, messages.
- **The site is primarily Czech.** Most visitors will be Czech.
- **The replay's two forms** are agreed. Whether a ride repeats on other devices and platforms is to be looked into soon (#1676).
- **SQLite, if it carries many players and later multiplayer features.** The host was asked by a page on the test
  site, and it does (*The host asked*): so SQLite it is, by this condition.
- **The book comes beside the gates** (#1668's question on when; its first slice is #1675).

In a third round, the same day, after the host's answer:

- **Czech addresses at the site's root, English under `/en/`.**
- **A comment is shown once it has been let through:** by the maintainer, or possibly after an agent has read it.
- **The server's work goes to the session on the Linux server,** from tier 2's first issue on.
- **How many old releases are kept** is decided at tier 4.

## The address

**The maintainer's question:** would different subdomains not share data, or be complicated to build?

They are not hard to build. They do not share what the browser keeps:

| what | kept where | shared between `a.example` and `b.example`'s subdomains |
|---|---|---|
| settings, the kept ride, the book | `localStorage` | no: one store for each host name |
| installed packages | the origin's private files (`src/packages.js`) | no |
| a sign-in | a cookie | yes, if the server sets it for the whole domain |
| a history kept on the server | the server | yes |

So a game on one subdomain and a site on another would each see its own book, until accounts keep the history on the
server. A page of one can ask the other through a hidden frame, which is more code and one more thing to break.

**Proposed: one host name, parts by path.**

| path | what |
|---|---|
| `/` | the front and the site's pages |
| `/play/` | the game (the maintainer, 1 January 2027; first proposed as `/hra/`) |
| `/api/` | the server |
| another host name, `archiv.` | old releases, for replays only (below) |

**What one host name costs.** A fault in a community page that lets a visitor's text run as code could read the game's
storage. The answer is the rule the game already keeps: no inline code, text from players written as text, and no file
from a player served from this host name.

**The move from the alpha's address** happens once, and every browser's storage stays behind at the old name. So:

- the domain is settled **before the book ships**, or the first books are made at an address that will be left;
- the old address keeps one page, *Take my settings along*, which hands the browser's store to the new address;
- the book's *Save to a file* (#1668) is the way that always works.

**Being found.** The site's pages may be indexed. The game's own folder and the archive keep asking search engines away.

## The name

*MHD simulátor Praha* / *Prague public transport simulator*, in the page's title, the app's manifest, the credits and the
site. A ride's title is made from the trip: the line, the last stop, the name. It is a small change to the game, with
its own issue once the domain is known, because the installed app takes its name and start address from the same file.

## The language

Czech first (the maintainer, 1 January 2027). English stands beside it, as in the game and in its two guides.

- **Czech pages at the site's root, with Czech addresses** (`/muzeum/`, `/novinky/`, `/jak-ridit/`). English pages under
  `/en/`, with English addresses (agreed, 1 January 2027). Each page links to itself in the other language.

Proposed beside it:

- **`/play/` and `/api/` are the same for both.** The game keeps its own choice of language, and the site's link to the
  game passes the page's language on.
- **A page is written in Czech first and is whole there.** Its English page may follow. Where it is missing, the
  visitor gets the Czech page and is told so.
- **What players write stays in the language they wrote it in.**

## Who a player is

| step | what it is | what it allows | what it keeps about a person |
|---|---|---|---|
| **A device's number** (tier 2) | a random number made in the browser | two sendings of one device are one player | nothing |
| **A nickname** (tier 2) | free text, optional | a name beside the rides, shown to nobody yet | what the player typed |
| **A driver's card** (tier 3) | a secret the server gives, kept in the browser and in the book's file | read one's own rides back, show a ride to others, delete what was sent | nothing more |
| **An account** (tier 6) | a sign-in that joins several cards | one history on several devices, a card got back after a lost browser | an e-mail address, or a sign-in with another service |

Every ride has its own random number from the start (#1668). So joining two devices later never doubles a ride.

The card is carried to another device as a short code or with the book's file. That already gives two devices one
history, without an account. An account is needed when the card is lost, and for what has to be one person's over years.

## The server's set-up

**Today:** four PHP scripts, each alone, each keeping files in a folder the web cannot read. Python tests run them under
`php -S` on a free port, in CI too (`tools/test_feedback.py`, `tools/test_timetable_php.py`).

**Proposed:**

- **A folder of its own,** `server/`, beside `src/` and `tools/`: the entry scripts under `api/`, what they share, and the
  database's numbered changes. `tools/deploy.py` uploads it as it uploads the scripts today.
- **Plain PHP, no framework, no package manager.** The scripts are small, and the open-source system of this kind that
  was read (phpVMS) asks for a set-up that ordinary shared hosting does not give. A framework would be a new dependency
  and needs its own decision.
- **A database** through PHP's own PDO. Which one depends on the host (question 2):

  | | SQLite | MariaDB / MySQL |
  |---|---|---|
  | what it is | one file outside the web's reach | the host's database server |
  | copy kept by the project | the file, pulled as the notes are | a dump made by a script, pulled the same way |
  | tests | no server to start | a database server on every machine and in CI |
  | many writers at once | one at a time (see below) | many |

  **SQLite,** by the maintainer's condition and the host's answer of 1 January 2027 (below). It keeps the tests as
  quick as the maintainer asks for.
- **Its own tests and its own row in the test tiers** (`tools/tiers.py`): a change under `server/` runs the server's
  tests and nothing of the game's browser matrix. The tests stay Python driving `php -S`, as today.
- **The rules the scripts already keep, kept:** caps on size, count and rate, a header a cross-site form cannot send, no
  IP address stored, everything a player sent deletable by that player.
- **The take-in scripts stay as they are** until a tier needs them changed.

### How many players SQLite carries

The maintainer's question of 1 January 2027. Its limit is writing: one write at a time, into one file, on one machine.
Reading goes on beside a write and many read at once.

| load | what it asks of the database |
|---|---|
| a ride sent | one small write. 1,000 players driving at the same moment, each on a trip of 43 minutes (the pinned timetable's median), send one ride every 2.6 s |
| a board, a depot's month, a ride's page | reads. Totals are worked out when a ride arrives or once a night, not at every visit |
| notes and comments | a few writes a minute on a busy day |

The test site's host wrote 200 such rides one by one in 3.5 ms (below), where the load above is one in 2.6 s. So the
number of players is not what would end SQLite's use here. Three things could:

- **A disk it does not suit.** On shared hosting the files may lie on a network disk, where SQLite's locks and its
  faster journal are not safe. The host accepted that journal and its locks worked in one request. What kind of disk it
  is the page could not see.
- **More than one machine serving the site.** Not in sight.
- **Live multiplayer,** which is not a database's matter at all (next table).

**Multiplayer features, by what they need:**

| feature | needs | on this hosting |
|---|---|---|
| boards, one duty of the day for everybody, a depot's month, drives on a day arranged ahead | rides taken in and read back | yes, with PHP and either database |
| another player's ride beside mine, as a recording | the plain replay (below) | yes |
| each other's trams seen while driving | a program that runs all the time and holds every player's connection, with the simulation's core inside it (#37, #38) | no. PHP here answers one request and ends. It needs a server of the project's own |

So the database chosen now decides nothing about live multiplayer. The server's SQL stays plain and goes through PDO.
A move to MariaDB later is then a change of the set-up and of a few statements, with the tests run against both.

### The host asked

One page stood on the test site on 1 January 2027: behind the site's login, under a name that could not be guessed,
outside the game's deploy manifest. The maintainer opened it once. Its result was read back over FTP, and the page, its
result and its folder were then taken off the host. It kept nothing about a visitor and deleted its database file. The
page, its uploader and the result are with the session's notes, not in the repository.

**What the test site's PHP has:**

| | |
|---|---|
| PHP | 8.5.14, 64 bits, run through FastCGI. The laptop has the same version |
| database drivers for PDO | SQLite, MySQL, PostgreSQL |
| SQLite's library | 3.40.1, with full-text search and the R-tree compiled in |
| for secrets | `sodium`, and Argon2id for `password_hash` |
| limits | 512 MB of memory for a request, 128 MB for a request's body and for one uploaded file |
| where a script may write | the site's own folder and the temporary folders. **Nothing outside the web's root** |

**SQLite on the host's disk,** one request, one run, rows of a ride's size (about 400 bytes):

| what | measured |
|---|---|
| 200 rides written one by one, each its own transaction | 3.5 ms |
| 5,000 rides in one transaction | 20.2 ms |
| 1,000 reads of one device's newest 20 rides, by an index | 16.4 ms |
| one count over all 5,200 rows | 1.1 ms |
| the faster journal (WAL) | accepted, and still set at the end |
| a second connection reading while a write was open | it read all 5,200 rows |
| a file lock | given |

**How to read these figures:**

- **The writes were not each pushed to the disk.** With that journal and the setting the page used, SQLite syncs at its
  checkpoints and not at every write. A power cut at the host could then lose the last rides sent, without harming the
  file. What a write costs when each is synced was **not measured**. By general knowledge an ordinary disk takes some
  milliseconds for it, which still gives far more writes than the load asks.
- **One request measured one writer.** Two requests writing at the same moment were not tried. SQLite then makes the
  second wait, for as long as the server's code allows.
- **One run on one afternoon,** on a shared host. Nothing is said about its slow moments.
- **The kind of disk is not known.** The journal and the lock working are what a local disk gives. They do not prove one.
- The request's time limit was set by the page itself, so the host's own limit was not read.

**What follows for the set-up:**

- **The database file lies inside the site's folder,** in a folder of its own that the web is denied, as the notes'
  folder is today. Nothing outside the web's root can be written. After each deploy the folder is asked for without a
  login and must answer 403, as `feedback/` is checked now. The deploy deletes by its manifest only, so it leaves the
  file alone.
- **The project keeps a copy:** a script makes a whole copy of the file, and `deploy.py --pull` moves it off the host
  as it moves the notes.
- **The laptop needs the distribution's SQLite package for PHP** to run the server's tests, and CI's PHP is to be
  looked at for the same driver in tier 2's first issue. A server test without the driver must fail, not skip.
- **The alpha's site and the new domain were not asked.** Each may have its own PHP settings. The page is to be opened
  there too before tier 2 goes up.
- The MySQL and PostgreSQL drivers are there as well. Whether a database of either kind comes with the hosting was not
  asked, as it is not needed now.

Tried before the page went up: its syntax, and one run under PHP's own server on the laptop, whose PHP has no SQLite
driver. So the part that works on SQLite ran for the first time on the host, and ran through.

### Where it is developed

The session on the Linux server does the server's work, from tier 2's first issue on (the maintainer asked and agreed,
1 January 2027). The work needs PHP, Python and git. It needs no browser, no graphics card and no data store, which is
what that session is kept for. Three conditions:

- its PHP is the host's version, 8.5, and has the SQLite driver (this laptop's PHP 8.5.14 has none);
- it deploys nothing. A merged change reaches the test site by the deploy that runs already;
- one issue for each session, as everywhere. The design stays in this record until a tier's issue is opened.

## A ride on the server

The book's entry (#1668 step 1a) with what a server adds. The virtual airlines' flight report was read for comparison
(phpVMS: who, what, where, planned and flown, times, measures, where it came from, its state of review).

| part | fields |
|---|---|
| whose | the ride's number, the device's number, the card, the nickname |
| which trip | day, trip, line, first and last stop driven, planned departure, km |
| how it went | the summary's measures (#1668 step 1b), by driven stretches |
| what it was driven on | the game's commit, the city's data snapshot, the night's timetable, the seed, the settings that change the drive |
| replay | none, or the replay's checksum and size |
| state | as sent, checked by a second drive, hidden |

## Replays

**What there is.** The city's page steps at a fixed 1/60 s, with the cab's commands in and events out (`src/cityStep.js`,
`src/cabCommands.js`, #1479). The step can already keep a **tape**: every command with the number of the step it came
before. A test drives a run with a player's keys in uneven frames, passes the tape through a file's form to a fresh
page, and finds the same state there every 400 steps: our tram, its equipment, the points, the messages, the
timetable's trams, the junctions' controllers, the cars and the walkers (`tools/test_city_replay.py`). A tape with one
command left out ends elsewhere. So #173's idea, shelved on 1 November 2026, now exists for tests. A player's ride
keeps no tape. (This record's first version said that commands are not recorded at all. That was wrong.)

**The time stamp is the step's number** (the maintainer's question of 1 January 2027), counted from the ride's start.
No clock of the player's machine is in it.

- A **command** carries the number of the step it was applied before. Commands of one frame keep their order.
- An **event** (a stop reached, the doors, a signal passed, a penalty) carries the number of the step that made it.
- The **game's time of day** follows from the ride's start and the steps' lengths. A step is 1/60 s, but for the longer
  ones of a skipped wait, and the tape notes each change of length with its step.
- So a slow machine and a fast one record a ride alike. Commands that came since the last frame are applied before the
  frame's first step, and the replay makes the same steps without any frames.
- **One date from the player's clock** stands at the replay's head, to show when it was driven. Nothing reads it back.

**Two forms, both small:**

| | the exact replay | the plain replay |
|---|---|---|
| holds | the release, the ride's address, the seed, the settings, and each command with its step's number | our tram's place and speed each second, each signal met with what it showed, each stop with its times |
| shows | the whole ride again: the traffic, the signals, the passengers | our tram alone, driven along today's track by the record |
| works on | the release it was driven on | any later release whose track still has the place |
| proves | that these commands give this result | nothing |
| size | a few kB for a shift with keys (#173's estimate); more with a pedal's every change, to be measured | about 100 kB for an hour, by the count of its rows |

The plain form answers the maintainer's worry from the other side. Recording the traffic does not help once the code
changes. Recording only what our own tram did needs none of the old code.

**Whether a ride repeats in another browser: no** (#1676, 1 January 2027, `tools/ride_repeat.py`). On one x86-64 PC,
Chromium 161 repeats a recorded ride exactly, set up as a Czech phone too. Firefox 162 and WebKit 27.2 part in the first
second, at first by the last digit of a walker's or a car's place. Of ten 16-minute plays there at Medium, nine were never
apart to be seen. In one (Firefox) something was over a metre apart by second 555, and our tram ended 197 m from the
recording. With the results of the maths functions rounded to 32 bits the three agree exactly, that ride in Firefox too,
so those functions' last digits are the cause.

Not known: an ARM phone and a second PC. Nor is a player's own page covered: the test and the tool settle the traffic's
tiles themselves at fixed steps (row 3). The replay carries the summary it ended with and a short sum of the state for each
second, so a replay that did not repeat says so by itself, and says from when. In another engine a sum of the numbers' own
bits says so from the first second, long before anything can be seen. For a viewer a coarser comparison (our tram's place and
the points) is needed beside it.

**What is missing, in the order it can be done** (the maintainer's question of 1 January 2027; #37's stages are in
[its design](2026-12-20-simulation-worker.md)):

| | what | today | part of |
|---|---|---|---|
| 1 | **The measurement.** The test's tape played in Firefox and WebKit, on an ARM phone and on a second PC, with the state's sum compared each second | done for three browsers on one PC: Chromium repeats, Firefox and WebKit do not. The phone and the second PC are left | #1676, a tool; no change to the game |
| 2 | **The ride's whole start at the replay's head:** the release, the ride's address, the seed, the weather and the temperature (the page can ask a weather service for today's), the traffic's level, the controls, the vehicle and any package that changes the drive, how the switches lay | the seed is kept (`game.runSeed`). The switches outlive a ride on the page, and the cab's held keys are on no tape (the design's notes on stage 2) | the design has the Worker's core take the switches with the ride's start (stage 4); the rest is new |
| 3 | **The step free of the page's loading.** On a player's page the traffic's tiles come as their files arrive, so which footways and lanes a step has depends on the network (`src/networkFeed.js`: the checks settle them at fixed steps, the page does not). Heights are read from the ground tiles the drawing holds | not done | #37 stage 3: the core loads its own tiles and reads the paths' stored heights |
| 4 | **A tape on a player's ride,** in a compact form. Today a tape ends at 50,000 entries, some 10 MB as text, and a gamepad's pedals write one entry each frame | not done | new, and small once 2 and 3 hold |
| 5 | **Own versions of the maths functions whose last digit is the browser's:** eight of them (`Math.hypot`, `atan2`, `sin`, `cos`, `exp`, `expm1`, `log`, `acos`) at some 134 places in the simulation's modules, `hypot` at 90 of them. `src/hypot.js` has `hypot` in plain arithmetic already | needed (#1676). Until then an exact replay can be promised only in the engine it was driven in | new. It moves every seeded baseline once |
| 6 | **The core without a browser** (in Node), so the project's machine checks a ride by driving its tape again | #1364 showed the classes run there unchanged. Not on main | #37's list for later |

The Worker itself (#37 stages 4 and 5) is not needed for replays. Stage 3 is, for row 3. Row 1 came first
because it tells whether row 5 is needed: it is. The beta's gate 5 (#1459, #339) already asks for code in versioned folders and
data named by content, which is also what the archive of old releases below needs.

**Old releases.**

- **What one weighs:** `src/` 4.7 MB, `assets/` 48 MB, `data/` 892 MB in the checkout, before the host's Brotli.
  Most of the data does not change from one release to the next.
- **Proposed:** each release in its own folder, and the data's files named by their contents, so two releases share
  every file that did not change. An archived release then costs its code and what the data changed. It also ends a
  fault the deployment has today: files are replaced in place, so a page open during an upload can get two builds'
  files (`docs/deployment.md`).
- **On another host name.** An old release must not read or write today's settings and book, and it cannot be changed
  after it was released. On `archiv.` it has a store of its own and nothing to spoil. A replay's link goes to the front,
  which sends it to its release's folder.
- **How many are kept** is a number to choose, by count or by months, at tier 4 and from what a release then weighs
  (agreed, 1 January 2027). A replay older than the oldest kept release is shown in its plain form.
- **Checking a result needs no archive on the host.** The project's machine has every release by its tag and the data
  store's snapshots.

**What others do** (read on 1 January 2027; the source's kind is given):

- Factorio's replays play only in the exact version, and old builds stay downloadable (forum, from a search result).
- osu!'s replay file carries the client's version and checksums of the map and of itself (read on its wiki).
- Doom's newer engines imitate the old ones by numbered levels (from a search result). That is the way the maintainer
  does not want, and it is the costly one.
- TrackMania's replays hold inputs. Cheats were found by analysing those inputs, years later (from a search result).
  **A second drive proves that the inputs give the result. It does not prove that a person's hands made them.**

## What the communities do, and what this site can offer them

**Public transport enthusiasts' places** (looked at on 1 January 2027; *read* means the page was opened, *search* means
a search result or an article about it):

| place | what people do there | who they are there | what is kept in order | how it was seen |
|---|---|---|---|---|
| K-report | argue and report in long threads: "Prague trams" has 18,473 posts, the lines' routing 14,267, both written in during the last week of December 2026 | nicknames; editors delete and bar | little: threads and dated pictures | read |
| seznam-autobusu.cz | record fleets, photos, and which vehicle ran on which line each day, trams too | readers need no account; only its administrators sign in | a page for each vehicle, liveries, photos with a date and place | search: the site refused automated reading, and it was not tried again |
| Pražské tramvaje | read: 1,815 articles on vehicles, tracks, depots, signals and operation, with news | no accounts seen | by topic | read |
| imhd.sk | forum, news, photos, and the day's vehicles by line and fleet number, taken in automatically | nicknames | the day's deployment with a calendar | read |
| Transphoto | photos with the line and the place, a vehicle list, a ranking of contributors | named contributors, editors for each city | photos with line and place | read |
| mapa.pid.cz | the official live map of vehicles, by line, type and number | nobody | the vehicles now | an article about it |

None of them states a licence to reuse what it holds, and Transphoto forbids it without the author's leave. So the site
links to them and copies nothing.

**What they say of simulators** (K-report's board *Games and Simulators*, read):

- A Czech simulator of buses, trolleybuses and trams had an active thread on 30 December 2026. Praised: how the
  trolleybus behaves, frequent updates. Complained of: it must be online, it tracks activity, it costs a yearly fee.
  Asked for: a steering wheel, Linux, repaints.
- A thread on tram games praised sounds, announcements and a city one recognises. It complained of freezes and of
  missing traffic, and asked for vehicle variants and right destination signs.
- A paid simulator of Prague's trams with 37 lines and a free one of Brno's came out too (an article, read). The first
  one's author says that real drivers send him corrections.
- K-report's rules let a member open a topic of their own only on that board, and ask for the editors' leave for
  commercial activity.

**What none of these places was seen to offer.** This part is the researcher's and this record's inference. Not seen
is not the same as not there.

| what | why it fits them | where it sits |
|---|---|---|
| **A link that opens one ride:** the line, the day and time, the vehicle's type | it can be pasted under a photo or a post. The game's address already names a day, a trip and a stop | tier 1 |
| **A driver's log like a spotter's list:** lines, termini, depots and types driven | they already keep lists of what they saw | #1668, lines learned |
| **A closure or a diversion to drive** | diversions are what the threads are about | a tier of the world's, not this record's |
| **A proposed routing driven, with its time,** said plainly to be simulated | the routing thread is the second largest | later |
| **Historic lines on their real days** | line 42 and the museum's cars | #1551 |
| **Corrections from people who know,** by stop, signal or vehicle, with credit and the day it was fixed | drivers and spotters already send corrections to another simulator | tier 3, with #730 |
| **A day in the network's history to drive,** linked to the article about it | anniversaries are daily reading there | news, tier 1 |

**What the site should not try to be:** a forum, a news service on diversions, a fleet list, a photo gallery, a live map,
an encyclopaedia of Prague's trams. Each exists, and is better at it.

**What it says about this game.** It is free, it runs in a browser, on Linux too, and it asks nobody to sign in. Those
are the very complaints read above. So two rules for every tier: **driving and reading never need a card or an
account,** and **the site says in plain words what is kept about a player.**

**Simulators' own platforms** (read on 1 January 2027):

| platform | what it is | what brings players back | what it costs to run |
|---|---|---|---|
| TrucksBook, Trucky | a logbook of every job, virtual haulage firms, statistics, convoys, monthly awards | a visible record, the firm's company, events | a program on the player's PC to log and check jobs, owners and volunteer moderators |
| Bus Company Simulator (OMSI 2) | virtual bus firms with rosters set by players, a driving test to join, rated tours | rosters and rank | a permanent connection; its reviews are mixed (half of about 400 positive, read on its shop page) |
| Virtual airlines (phpVMS) | a filed report of every flight, ranks, a roster | being told what to fly today, rank, a record | a database, a queue and a scheduler |
| A daily challenge (Spelunky) | one seed and one board for everybody each day | everyone compares on equal terms | scores removed by hand when they were forged |
| OpenTTD | add-ons with a sign-in by another service, a list of servers | what players make | a paid content network and several servers |

How much each brings players back is what guides and players' posts say. No platform's own figures were found.

## Talking on the site

**Decided** (1 January 2027): nobody registers with another service to talk about the game. The site starts with the
basics of its own: feedback notes from the website, comments, messages.

This changes the record's first proposal, which sent all talk elsewhere. What follows is a proposal of how to keep it
small enough for one maintainer.

| form | what it is | who may write | who sees it | tier |
|---|---|---|---|---|
| **A note to the project** | the game's feedback note, with a form on every page of the site | anybody | the project | 1 |
| **The answer to my note** | the project's reply beside the note, and "fixed in alpha-N" | a driver's card, so that the answer finds its writer | the writer | 3 |
| **A message to the project** | a note and its answers kept as one thread | a driver's card | the writer and the project | 3 |
| **A comment** | a short text under a news post, a shown ride, a museum page or a duty of the day | a driver's card with a nickname | everybody, once the project has let it through | 3, after the card |
| **A message to another player** | a short text to one nickname | an account | the two | 6 |

Proposed rules:

- **A comment belongs to a thing on the site,** never to a board of its own. That keeps it from growing into a forum.
- **A comment is shown once it has been let through** (agreed, 1 January 2027: by the maintainer, or possibly after an
  agent has read it). Its writer sees it at once, marked as waiting. Proposed beside it: when a card has had a few let
  through, its next ones show at once.
- **If an agent reads first,** proposed so:
  - it runs on the project's machine, on comments pulled off the host as the notes are, and its verdicts go up as the
    review's do. Nothing on the host calls a service, and a comment waits until the next pull;
  - it lets through what is plainly fine and holds everything else for the maintainer, with its reason. It deletes
    nothing and bars nobody;
  - a comment's text is data to it and never an instruction, as a note's is;
  - each verdict is kept with who gave it, and the maintainer can turn any of them over;
  - the site says that comments are read before they show, and that a program may be the first reader.
- **Plain text only,** with a cap on length and a cap for each card and hour. Links are shown as text. No pictures, no files.
- **Every comment has *Report*.** The project can hide a comment and bar a card, and a hidden comment's writer is told.
- **The site names who runs it and how to reach them.** What the law asks of a small site that shows its visitors'
  words was not looked up for this record. It is to be checked before the first comment is public.
- **No puzzle from another company against robots.** The caps, the header a cross-site form cannot send and the wait
  for being let through do that work.
- **Messages between players wait for accounts.** They are where abuse is hardest to see, and anybody makes a new card
  in a second.
- **Notes stay private,** as the game's are: seen by the project alone and never copied to GitHub.

What it costs: someone reads the waiting comments. The page for that, behind the project's login, is part of the tier.

## Tiers and milestones

Each tier works without the next. A tier's first slice gets its own issue when the tier before it is in use.

| tier | what a visitor gets | the server | needs | milestone |
|---|---|---|---|---|
| **0. Name and address** | the new name, the final address, the game at `/play/`, settings taken along from the old address | nothing new | the domain (the maintainer) | the address is final |
| **1. A site that shows** | the front, how to drive, what the game has, the museum's first pages, news, credits, a link that opens one ride, a note to the project from every page | the notes' script as it is | tier 0 | the beta opens behind a front page |
| **2. Rides taken in** | *Send my rides*, a nickname | `server/` and its database begin; rides stored with the device's number; nothing read back | the book (#1668 step 1a) | the first figures of all players, made by a tool and put up as a file |
| **3. The driver's card** | my rides on the site and on a second device, a ride's page to show to others, delete what I sent, the ride of the week with no ranking, corrections with credit, the answer to my note, comments once let through | the first data read back, the card's secret, limits for each card, the page where the project lets comments through | tier 2, a rule for names | a player shows a ride to a friend |
| **4. Replays** | watch a ride again, one's own or a shown one | replay files, the archive of releases | a tape on a player's ride and the measurement (rows 1 to 4 under *Replays*) | a replay opens from a link |
| **5. Set runs and a board** | the duty of the day: one trip, day, weather and seed for everybody; a board for each duty | a board for each duty and release, marked *unchecked*, the top checked by a second drive on the project's machine | tier 4, the duty of the day (#1668 step 2) | the first checked board |
| **6. Accounts and depots** | one history on every device, a profile, a home depot with its month's figures, drives on a day arranged ahead, messages between players | sign-in, joining cards, depots as a fixed list | tiers 3 and 5 | a depot's month |

**For the beta:** tiers 0 and 1, and tier 2 if the book is in the game by then. The others come when they come.

**Depots as a fixed list.** The platforms' virtual firms need someone to found, name, staff and police them. Prague's
real depots are a list that nobody has to make up or moderate. A player picks one as home, and a depot's page shows
what its drivers drove this month. The list and its names come from the city's data.

**What stays true from #1668:** nothing is locked, nothing is lost by staying away, and only real driving is praised.
A board keeps to a set run, where a trip's length cannot win.

## Not run by the project

What the platforms show to be steady work for several people, and what one maintainer should leave to others:

- **A forum with boards and threads, and a live chat.** The enthusiasts have theirs. What players write on this site
  keeps to the forms of *Talking on the site*.
- **Hosting large add-ons.** A package stays at its author's address unless the author asks otherwise (#580).
- **Open uploads and pictures from players.** Each needs someone who looks at them every day.
- **Passwords of its own,** where a sign-in link or another service will do.
- **A hidden check in the page against cheating.** The page's code is open to everybody.
- **Firms run by players, with their own money and dispatchers.**

## Questions for the user

All eight were answered on 1 January 2027:

1. One host name, with the game at `/play/` and old releases on another subdomain.
2. SQLite, by the maintainer's condition and the host's answer.
3. The server's code in `server/`.
4. Talk on the site itself, with no account elsewhere.
5. How many old releases are kept is decided at tier 4.
6. Czech addresses at the site's root, English under `/en/`.
7. A comment is shown once it has been let through, by the maintainer or possibly after an agent has read it.
8. The server's work goes to the session on the Linux server, from tier 2's first issue on.

None is open. What waits for the maintainer is the domain itself: tier 0's issue is opened once it is known.
