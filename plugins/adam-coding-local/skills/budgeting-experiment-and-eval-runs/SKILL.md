---
name: budgeting-experiment-and-eval-runs
description: >-
  Use before launching a scripted batch of `claude -p` runs or subagents
  (experiment, eval, replay, A/B, benchmark) so it fits the weekly allowance
  and the usage dashboard counts it.
license: MIT
compatibility: >-
  The owner's own machine, with the AI usage dashboard's collector running.
  Not for hosted sessions.
---

# Budget a batch of headless runs and get it counted

A script that launches many `claude -p` runs can use up the plan's weekly
allowance in minutes, and a run that keeps no transcript is invisible to the
usage dashboard. One replay of 123 runs took about 5 points of the week in 30
minutes and showed up only as "Chats or other apps, inferred".

The owner's rule: every run is counted, and a batch spends only the allowance
it was budgeted. The rule holds whether you write the loop or a tool launches
the runs for you: an eval harness, skill-creator's description loop,
`claude plugin eval`, a benchmark script. Tools multiply quietly (queries x
runs per query x iterations x arms), so count the calls before you start one.

The tool in `scripts/` reads and edits files only. It never calls a model.
`<skill-dir>` below is this skill's directory.

## 1. Budget

State in one line how many calls, which model and effort, and the budget as a
percent of the weekly meter. If the owner gave no budget, ask once; do not
invent one.

Check the meter with the planned spend included:

```bash
python3 <skill-dir>/scripts/experiment_tool.py meter --config-dir <config dir> --planned-pct <pct>
```

It prints the weekly and five-hour readings, the even-pace line and a verdict:

- **Exit 0, go.**
- **Exit 1, stop.** The weekly meter plus the plan passes 93% (`--stop-at`).
  That is the owner's line. Do not launch; tell the owner and wait.
- **Exit 2, unknown.** The collector's last fetch failed, or its newest
  reading is more than 8 minutes old (`--max-age-minutes`). A healthy
  collector's reading is never that old, and the meter has risen 4 points in
  10 minutes. Do not launch, and do not raise the limit to get a "go". The
  usual cause is an expired login or a rate-limit hold, which lasts from
  minutes to hours and which retrying does not fix: give the owner the
  tool's first line, and wait.

Being over the even-pace line is a warning in the output, not a stop. Say so
and let the owner decide.

`<config dir>` is the collector's folder, `~/.config/ai-usage` in the Windows
home. From WSL that is under `/mnt/c/Users/<user>/`. Find it; never guess.

## 2. Make the runs countable

The collector counts a run from its transcript. Which case are you in?

- **The runs keep transcripts** (plain `claude -p`, and any tool that does not
  pass `--no-session-persistence`). Nothing to set up: they are counted as
  ordinary sessions. Go to step 3.
- **Your own command passes `--no-session-persistence`.** Save each run's
  stream and register the folder before the first run, as below.
- **A tool owns the command and keeps no transcript.** See "Eval runs".

Save the stream:

```bash
claude -p "<prompt>" --no-session-persistence \
  --output-format stream-json --verbose > <folder>/<run-id>.jsonl
```

- Keep `--verbose`: `stream-json` with `-p` requires it.
- One `.jsonl` per run, under one folder per batch. Every `.jsonl` under the
  folder is read, so keep unrelated files elsewhere.
- Use the plan's login. A run with `ANTHROPIC_API_KEY` set is API spend, not
  plan use: the collector skips it, and it bills money. Unset the key for the
  batch, and never add one to make a run work.
- Let every run finish. A run killed before its closing `result` line is
  counted short of its output tokens.
- Stream files hold prompts and replies. They stay on the machine: never
  commit them, and never paste their text anywhere.

Register the folder in the collector's `config.json`:

```bash
python3 <skill-dir>/scripts/experiment_tool.py register --config-dir <config dir> \
  --name "<batch name>" --path <windows folder>     # or --wsl "~/<folder>"
```

`--name` is the batch's one session on the page, so a new batch gets a new
name. Re-running with the same name and folder changes nothing. The tool
refuses when `timeline` is not on in `config.json` (the owner turns it on; see
the dashboard README, "Experiments") and never prints the config. Create the
folder first: one that does not exist is left out until it does. A `--wsl`
folder is read only while the distro is running.

## 3. Pilot, then scale

Run 2 or 3 of the real runs first: one run cannot show how much runs differ.
With a tool, use its smallest setting (one query, one run per query, one
iteration). After the collector's next pass (every 5 minutes), read the
pilot's spend in percent of the week from the dashboard's week page: surface
"Experiments" for a registered folder, `sdk-cli` for runs that kept their
transcripts. Multiply by the call count and run `meter` again with that as
`--planned-pct`.

A different model, effort or prompt size changes the figure, so pilot each.
Output-heavy and long-context runs cost the most. A retry loop multiplies the
spend: cap retries. In a long batch, run `meter` again between chunks and stop
on exit 1 or 2.

## 4. Verify, and report in percent

After the first collector pass past the pilot, confirm the page shows the
batch. If a registered batch is missing, the cause is one of: the folder is
not registered or does not exist, the stream has no `init` line saying the
run used the plan's login, or the collector has not run yet. Do not re-run
the batch to find out.

When the batch ends, report its spend in percent of the weekly meter, with
the meter reading before and after, and say what was not counted (killed
runs, API-key runs, runs with no transcript and no stream).

## Eval runs

- **skill-creator's loops and other tools that keep transcripts.** Steps 1, 3
  and 4 apply as written. At its defaults the description loop makes hundreds
  of calls.
- **The skills-evals harness** (`scripts/local_eval.py`,
  `harness/run_eval.py`). It enforces the owner's own, stricter limits from
  its `evals/budget.yml`. Never raise, bypass or re-implement them, and never
  edit its `claude` flags to save a stream. A loop over many fixtures is
  still a batch, so step 1 applies to the loop. Its one-turn arms keep no
  transcript and its output is not a stream, so do not register its results
  folder. Its record of what a run spent is the `usage` block of each
  `summary.json`: report from that, with the meter before and after.

## A batch of subagents

A batch of subagents is a batch: budget, pilot and report it as above.

- **Price it from the transcripts.** Sum every call's tokens, weighted by
  type. The subagent tool's per-run token total leaves out each call's
  re-read of its own growing context and can understate the work tens of
  times over.
- **Run the batch from a session on a cheaper model** than the arms when you
  can: its own calls re-read its whole context and can cost a third of the
  batch.
- **Each model can have its own weekly limit.** Using one up stops every call
  on that model across the account, an eval judge included, until the reset.
  Check that model's room before a batch on it. A fan-out can use it up
  before a later stage on the same model runs: 16 pipelines spent one model's
  week and the review pass planned after them never started. Put the later
  stage on another model, or hold back its share before the fan-out starts.
- **A cloud session another session started cannot merge on relayed
  instructions.** Its permission check wants the owner's own request, made
  in that session. A handoff prompt for finishing sessions ends each one at
  "green and waiting on the owner"; the orchestrator keeps one list of those
  for the owner, with a link to each session, and never relays approval.
- **More effort is not more yield.** Pilot each effort level before scaling
  one.

## Never

- Launch a batch with no budget, or past a stop or unknown verdict.
- Make a call only to test the setup. The pilot is the test.
- Put the dashboard's config contents, keys, paths or host names in a commit,
  a PR, a log or a chat message.
