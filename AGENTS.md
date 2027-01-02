# Working on the Prague tram simulator

Plain ES modules and Three.js run without a build step. Python tools build Prague from pinned sources.
Use [DEVELOPING.md](DEVELOPING.md) for procedures and [tools/INDEX.md](tools/INDEX.md) to find a tool.
Keep mandatory cross-session rules here. Link to procedures, thresholds and command tables where they are maintained.
[Where the rules came from](docs/working-rules.md) holds each rule's issue, date and measured cost.

## Start

1. Keep the main checkout on `main`. Use Python 3.12+ and **GitHub CLI (`gh`) by default** for GitHub work
   in `jnd-cz/prague-transport-sim`. Use `tools/session.py` for worktrees and merges.
2. Run `python -I tools/board.py`. Respect the [lanes' limits](DEVELOPING.md#start-an-issue), blocked-by links
   and the holder of the `rebuild` label. Resolve file clashes first by waiting, stacking or taking another issue.
3. Work on one issue per session. Run `python -I tools/session.py start N` (Codex adds `--agent codex`).
   Add `--fetch-raw` for builds and tests that need pinned sources. Read `gh issue view N --comments`.
   Sign the issue, so the overview names your chat: [`session.py claim N`](DEVELOPING.md#signing-an-issue) with
   the chat's title and what opens it. When you stop to wait, sign it again with `--waits`.
4. Send what the maintainer or you have to say to another issue's session with `session.py tell N "…"`. Never
   ask the maintainer to carry it. When you stop to wait, start `session.py wait N` in the background. A note is
   read as a PR comment. A merge word counts only when the maintainer types it in your own chat.
5. Follow [ROADMAP.md](ROADMAP.md) and the order in #1147. Add no per-line file or per-line build step: write
   the city's file instead. The milestones W4 and Backlog wait.

## Scope and evidence

- Issues state current measurements, relevant code, acceptance criteria and checks. Group related user reports.
- Log a finding outside your issue in one line on its lane's list: #732 world, #733 simulation, #734 assets or
  #735 tooling. Search existing issues first. Open a separate issue only for a roadmap dependency or a failing check or build.
- Fix the rule that produces a fault. Measure affected behaviour across lines before and after. Calibrate checks
  by case against independent evidence. Expose decisions made for missing data in F8 or `window.game`.
- Put realism before convenience: keep the driver's real skills (contacts, coasting, signals). Maintainer facts
  take precedence over heuristics. Cite the issue or PR, otherwise the date. Quote only where the words are evidence.
- Ask few numbered questions with recommendations under “Questions for the user”. Mark blocked issues `needs-user`.
  Use [review cards](docs/review.md#review-findings-files) for repeated decisions, stable IDs and importable answers.

## Data

- Never hand-edit generated files. Use [DATA.md](DATA.md) and pinned `raw/` only, including local OSM.
  Never call public Overpass or bypass a provider refusal. Register new sources in
  `tools/sources.py` and the snapshot with URL, licence and date.
- Put place-specific facts in `data/truth.json`, with stable keys, reader, citation and any overridden source value.
  Keep exemptions, audits and generated indexes out ([the file's rules](docs/world-build.md#facts-in-datatruthjson)).
  Use `tools/geo.py` for coordinates. Write files whole and atomically.
- A city-wide file holds only what the city-wide simulation reads or what says where something may travel.
  What is drawn goes in its tile's ground or objects file (#1149). What stands where is the placement record's (#1150).
- Only the batch owner, the holder of the `rebuild` label, rebuilds all lines for publication and publishes.
  The batch's PR names the owner's machine and session. Publish before committing `data/MANIFEST.json`.
  Verify the store. The owner runs `ground_place.py --all --rings` and the full rebuild (#757).
- The hold passes to another machine only by a [hand-over note](DEVELOPING.md#a-hand-over-note). Before it passes,
  put every input the build read in a snapshot, or in the store with its hash.
- Any other session or machine builds and tests locally and publishes nothing. Its work reaches the batch as a
  branch, never as built files. Prove a ground rule on
  [the locality set and the rule's places](docs/world-build.md#which-places-a-ground-change-runs).
- Name the machine that built a PR's data figures. Compare two builds of one machine, or say which differences
  are the machine's (#1618).

## Running and checking

- Use `python -I` for standard-library tools and `python -P -E` for tools that need user-site packages. Put multiline
  scripts in files. Use port 8743 for Codex, 8742 for Claude. Never use or stop 8740. Tests start their own free-port servers.
- Start with `python -I tools/test_all.py --quick --list`, then `--quick`. Complete outstanding
  [checks](docs/testing.md) from `tools/tiers.py` for every changed category.
- Require Python CI, tests for each changed or new tool, and smoke coverage for game changes. Shared startup,
  loaders, format changes, unknown changes, pinned nightly runs and releases require the full `--browser` matrix.
  Keep seeded comparisons and locality checks. A [world checkpoint](ROADMAP.md#world-checkpoints) runs every check on every line.
- Use `--resume` for verified unchanged inputs only. `--failed` is partial. Account for each skip.
  Preserve failed assertions and existing coverage. Compare [known failures](docs/known-failures.md) by signature.
  Explain every mean outside the seeds' spread, every stuck, unfinished or penalty run and every move of a
  seedless check ([how a comparison is judged](docs/testing.md#baselines)).
- Use the [heavy queue](docs/heavy-jobs.md). Queue each batch at its start, shared work separate from exclusive
  turns. Page tests need a timeout and an exclusive turn, including filtered runs. Never bypass the queue.
- Start the tool or `heavy.py` directly in a monitored background session. Never detach (`Start-Process`,
  `start`, `nohup … &`). While the job runs, run `python -I tools/heavy.py --alerts` alongside and restart it
  after each line it prints. A running job pins its checkout: other work goes in another worktree. Unless the maintainer
  authorizes daytime work, all-line rebuilds, all-line seeded comparisons and checkpoints wait for 23:00–07:00 local time.
- Put scratch output under `reports/`. Turn repeatable measurements into checks.

## Branches and review

- Default to one `N-short-name` branch per issue and a PR to main. Small docs or data facts may go straight to main.
  For deliberate stacks follow [stacked work](DEVELOPING.md#stacked-work). Never force-push.
- Explain changes and measurements in commits. Begin the PR with a verdict, before/after checks by line,
  rebuilt data changes per line and questions ([its form](DEVELOPING.md#the-pr-description)). Link pictures by
  commit SHA. Review in PR comments and answer each point.
- Use `Closes #N` only when every criterion holds. Otherwise use `Part of #N` and list remaining work on
  both the PR and issue. CI checks the title's `(#N)` and the keyword (`tools/pr_text.py`). It refuses any other
  closing word (`close #N`, `fixes #N`): GitHub would close that issue on the merge (#1027).
  A ground rule's issue closes on the proof at its places. The batch tracks the rule's rebuild.
- Merge only on the maintainer's word via `python -I tools/session.py merge N`. Otherwise report readiness and wait.
  Close or park drafts idle for 48 h, within what [unattended runs](#unattended-runs) may do.
- Keep security details private in a draft advisory. Use a plain public title and omit details from public history.

## Unattended runs

- Unless explicitly directed otherwise, push only the issue branch, open or update a draft PR and record findings.
  Do not publish data, mark a PR ready, merge, push to main, force-push, or edit or close other issues.
- Keep progress in the draft with dated comments, questions, checks and remaining decisions. Commit no logs.
  Fix unrelated defects only if they prevent the issue's checks, in separate commits.
  Commit an investigation script only when it runs like the other tools: its own server on a free port,
  no fixed agent port, a usage line at the top.

## Code and docs

- Match surrounding code. Avoid unrelated reformatting. Use metres, seconds and m/s unless named otherwise.
  Begin new files under `src/` and `tools/` with `SPDX-License-Identifier: AGPL-3.0-or-later`.
- New dependencies or build steps require an issue deciding them. Use Python and Playwright for tests and benches.
  Use `src/random.js` for simulation randomness, never `Math.random`. Write text from a package, a player's
  note or built data as text, never into `innerHTML` as it is.
- Keep one authoritative location per fact. Use [knowledge](docs/knowledge.md) for data quirks and
  [decisions](docs/decisions/) for rationale. Update both player guides together, Czech first.
  Regenerate the tool index after tool or documentation changes with `python -I tools/tools_index.py`.
- Write each text for its reader, in [plain language](docs/plain-language.md) (ISO 24495-1): what they need first,
  in words they know, so that they can act on it. Read it as that reader before you send it.
