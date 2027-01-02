# Heavy jobs

[Developer guide](../DEVELOPING.md) · [Test selection](testing.md)

## Choose a queue turn

Use the queue for work that occupies several cores or gigabytes for over a minute and for every page test.
Check `python -I tools/board.py` for current owners, start estimates, warnings and older checkouts.
Keep a running job's checkout pinned. Use another worktree for other work.

<!-- self-queuing tools -->
- `headless.py`, `rebuild.py`, `frametime.py`, `city_terrain.py`, `ground_mesh.py` and `city_ground.py`
- `build_line.py`, `dtm.py`, `line_heights.py`, `deck_fit.py`, `import_track_heights.py`,
  `street_profile.py` and `ground_partition.py` when run alone
- `ground_place.py` for several places or `--rings`
- `other_machine.py`, a shared turn for the steps it runs
- `test_all.py` for whole suites and every selection with a page test, including `-k`
<!-- end self-queuing tools -->

These tools take their own turns. For other heavy commands use `tools/heavy.py`.
A page test run directly needs an exclusive wrapper even if it is the only file (#1336).

```bash
python -I tools/heavy.py --expect 5m "focused page" -- python -P -E tools/test_review.py
python -I tools/heavy.py --history
```

- **Exclusive** is the default for timings, page tests and unknown resource use.
  `test_all.py` rejects browser work inside a shared turn. Preserve fresh contexts and deterministic seeds.
- **Shared** work produces the same result alongside other jobs. For independent builds and counts
  use `--shared GB,CORES` with measured peak memory and cores. The queue checks both against reservations
  and available resources. Let the tool size its workers when its turn starts.
- **Batches** enter the queue at the start. Give independent steps separate tickets. Group dependent steps
  under one wrapper with their combined expected time and peak resources. Queue a dependent timing after
  shared inputs, exclusively. Keep work consuming an exclusive result in its chain because shared work can
  start ahead of a waiting exclusive job. Never put page tests into a shared chain.

## Scheduling

All-line rebuilds, all-line seeded comparisons and checkpoints need the night window (23:00–07:00 local)
or the maintainer's explicit authorization. A job already running at 07:00 continues.
By day, an estimate over 30 minutes or an unknown estimate normally holds a job until night.
The full functional browser suite and filtered `--browser` runs have a daytime exception (#1019).
They still wait for an exclusive turn. See `tools/baseline_store.py` (`DAY_KINDS`, `rank`, `schedule`).

Use `--expect 20m` for a new command with a measured estimate. The queue reconciles stated times with
recent history. A job of 10 minutes or less goes before a longer one queued up to two hours earlier and keeps
that place. One queued later than that waits for it, so short jobs never pass a long one for good. The
price is a longer wait at the worst: with 4 min jobs arriving 13 an hour behind a 133 min rebuild, a 25 min job
waited up to 4.6 h in a simulation, 2.1 h by the order before (#1489). Long jobs
go among themselves by queue time. Towards the short ones, a job held for the night counts from the start of the first
night that let it go. While a checkout with an older queue waits, every newer one orders by the older rule
(`turn_key`). The order can change as that ticket goes; a job looks at the queue once more after it has taken its
turn, so two do not both run, except where the other's code is from before #1489. Shared work may
use idle capacity when it fits before a waiting exclusive job. Never bypass the queue to resolve a wait.

With the user's permission, use `--day` for one wrapper or `TRAM_HEAVY_DAY=1` for a self-queuing tool.
Record the override in the PR. Only when authorized for the whole queue, `python -I tools/heavy.py --night`
starts the night early until 07:00. Use `--night off` to end it early.

## Monitor and recover

Launch the tool or wrapper directly as a monitored background command. Never detach (`Start-Process`, `start`,
`nohup … &`): the job ends as orphaned (#815). Never launch a bare shell script as the background program:
a stop leaves its shells and python running, while stopping `heavy.py` or the tool stops everything it started.
Use a wrapper for a chain. Record the native exit status. In PowerShell
capture `$LASTEXITCODE` immediately and exit with it. In Bash preserve `$?` before printing it.

Run this companion in another monitored session and restart after each line while the job remains active.
For a multi-phase run, restart it when the next phase begins even if the previous queue ticket ended.

```bash
python -I tools/heavy.py --alerts
```

- `--alerts PID` follows a specific job. Report warnings that hold up other sessions. Inspect a job before
  asking it to stop with `python -I tools/heavy.py --stop PID`. Only stop your own work.
- The watchdog reports late jobs, memory pressure, inactivity and orphaned jobs. Its warning identifies
  the limit and stop condition. Exit 86 means it stopped the process tree. Preserve the reason, then
  correct the cause before resuming. See `HeavyJob.verdict` for exact thresholds and `--history` for calibration.
  `--no-limit` keeps warnings but disables automatic stops.
- If the board flags older queue code, update that checkout before its next job. A job waiting only on
  its own wrapper indicates a queue bug. Stop it and report the parent and child tickets.
- Compare queue wait separately from execution. The scheduling, resource and watchdog rules are exercised
  by `tools/test_baseline_store.py` and `tools/test_heavy.py` (#516, #728, #815, #1019, #1336).
