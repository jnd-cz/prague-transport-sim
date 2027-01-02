# Where the working rules came from

[Agent rules](../AGENTS.md) · [Developer guide](../DEVELOPING.md)

[AGENTS.md](../AGENTS.md) states each rule in a line. This table keeps where it was said and what it cost
before it held. Add a row when a rule is added or changed. Remove one only with its rule.

| rule | from |
|---|---|
| `Closes #N` only with every point met | #146 was nearly closed with six places still awaiting the maintainer's answers |
| no other closing word before an issue's number | GitHub closes that issue on the merge, whatever the PR meant (#1027) |
| calibrate a check before it holds data | #119's survey check held 4.6 km of line 17's open track: it was calibrated on street track only |
| don't reformat what you don't change | #119's reflow buried its changes |
| no seeded checks on a world change | they measure traffic reshuffled by the new data (#156); the static world is built up first, the traffic checks come where they make sense (maintainer, 2026-11-05) |
| the world first, a lane may pause | the simulation lane paused after its open PRs (maintainer, 2026-11-05), waited for checkpoint W2 and resumed there (#414) |
| where built data goes: city-wide files, a tile's two files, the placement record | maintainer, 2026-12-08; [ROADMAP.md](../ROADMAP.md), #1149, #1150 |
| heavy jobs take turns | a comparison measured beside another heavy job is spoilt (#516) |
| count runs and builds share the machine | when memory allows, timings staying alone (#728). A night's sessions waited in one line: 33 min behind another job's count run (PR #461) |
| a page test takes an exclusive turn, `-k` too | page tests failed or timed out beside a compare or a rebuild and passed alone, 2026-12-14 and 12-15 (#1336) |
| a batch is queued at its start, shared steps apart from alone ones | a loop sends each step to the back of the queue: #800's last of five 5-min street builds waited nearly 4 h; its chain of builds ran alone and three shared jobs of 9-21 min waited 3 h behind it (maintainer, 2026-11-24) |
| by day a job over 30 min, or of unknown time, waits for the night | on 2026-11-24 three 6-min test suites waited 27-97 min behind a 95-min job (#851) |
| never start a job detached; a background command's program is `heavy.py` or the tool | a detached job ends as orphaned (#815); a stopped task whose program was `bash chain.sh` ran on whole, shells and python, measured 2026-12-02 |
| `heavy.py --alerts` beside each heavy job | a session reads a background command's output when it ends: on 2026-12-02 a rebuild ran 2.9× its expected time while other sessions' jobs waited, and nobody was told (#815) |
| one rebuild at a time | two branches publishing rebuilt data overwrite each other's lines (#280) |
| findings off the path go on a lane's list | issues opened faster than closed: 410 against 251 in 26 days (#731) |
| a finding's own issue only for the next step or a failing check, after a search; one issue for a place's or a batch's reports | 202 open on 2026-11-21, 120-129 opened a week against 41-87 closed; a session opened #797 and #800 in a day and reported a build race on #735 that #701 already held (maintainer, 2026-11-21) |
| merges in batches, the heaviest work at night | the other lanes' sessions were stopped to save machine time and the maintainer's attention, and resumed on this rule (maintainer, 2026-11-21); night from 22:00 to 07:00, from 23:00 since 2026-11-23, plus any time the maintainer says go |
| a ground rule's issue closes at the rule's merge | it stayed open as "Part of" until the batch's rebuild, 5-10 issues between batches, while #757 tracks the batch (maintainer, 2026-11-21) |
| a ground change runs the locality set and its rules' places, `--all --rings` the batch | #812's proof, 61 places with one ring and two, took 2 h 10 min of the queue a round and ran six times as main's merges brought rules and places; the places to check kept growing (#865) |
| a security hole is not written up in public | the repository is public and the alpha is live (maintainer, 2026-11-19) |
| every text is written for its reader, in plain language (ISO 24495-1) | the project grew in scope, and what sessions write is shared between agents and read by people (maintainer, 2027-01-02, #1688); the last 30 merged PR descriptions had 1,101 words in the middle and a first sentence of up to 65 words |
| an older document is corrected to plain language where it is touched, and not rewritten otherwise | the guide was adopted for new text; a pass went over the rules and forms only (maintainer, 2027-01-02, #1688) |
| the batch owner is the holder of the `rebuild` label, and the batch names its machine | the home PC failed on 2026-12-28 and the batches moved to a laptop and back; "the batch owner" and "the `rebuild` holder" stood as two names (maintainer, 2027-01-02, #1688) |
| the hold passes between machines by a hand-over note, with every input pinned first | the lamp readings and 21 GB of orthophoto tiles were on the laptop only when the batch came back to the PC (2027-01-01, #1658) |
| other machines build locally and publish nothing; their work comes as a branch | one published data line, whichever machine builds (maintainer, 2027-01-02, #1688) |
| data figures name their machine; two builds are compared on one machine, or the machine's differences are named | the batch of 2027-01-02, built on the PC, differs from the laptop's published data in files no PR touches: line ends, an archive's bytes, a value rounded at the half, the tenth decimal place (#1618, #1687) |
