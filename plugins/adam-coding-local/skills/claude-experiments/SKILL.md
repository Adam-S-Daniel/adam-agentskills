---
name: claude-experiments
description: >-
  Run a scripted Claude Code experiment (a batch of `claude -p` calls, a replay,
  an A/B comparison) so the usage dashboard counts it and the weekly allowance
  survives it. Use it before launching such a batch and when planning one:
  saving the stream output, registering its folder with the collector, and
  checking the meter before and after.
license: MIT
compatibility: >-
  The owner's own machine, with the AI usage dashboard's collector running
  (its `timeline` key on in `config.json`). Not for hosted sessions, which
  keep their own logs.
---

# Claude experiments that the dashboard can count

A script that calls `claude -p --no-session-persistence` leaves no transcript.
The dashboard's collector reads transcripts, so a transcript-less batch lands
in "Chats or other apps, inferred": 123 replay runs did, about 5 points of one
week, with nothing to say what they were. The collector counts such a run only
when its `stream-json` output is saved and its folder is named in
`config.json`. This skill is that procedure, plus the allowance checks that
keep a batch from using up the week.

The owner's rule: everything is counted, and an experiment never spends
allowance it was not budgeted. The tool below reads files only; it never calls
a model.

## 1. Budget first

Before any run, state in one line: how many runs, which model and effort, and
the budget as a percent of the weekly meter. If the owner gave none, ask once;
do not invent one.

Check the meter, with the planned spend included:

```bash
python3 <skill>/scripts/experiment_tool.py meter --config-dir <config dir> --planned-pct <pct>
```

It prints the weekly and five-hour readings, the even-pace line for the week,
and a verdict. Exit 0 means go, 1 means stop (the weekly meter plus the plan
passes `--stop-at`, default 90), 2 means the reading is missing or older than
15 minutes (the collector is not running, so the meter is unknown). On 1 or 2,
do not launch; tell the owner and wait. Being over the pace line is a
warning in the output, not a stop: say so and let the owner decide.

`<config dir>` is the collector's folder, `~/.config/ai-usage` in the Windows
home. From WSL, that is under `/mnt/c/Users/<user>/`; find it, never guess.

## 2. Pilot, then scale

Run 2 or 3 of the real runs first, with the output saved as in step 3. After
the collector's next run (every 5 minutes), the dashboard's week page, surface
"Experiments", shows the pilot's spend in percent of the week. Multiply by the
run count and run `meter` again with that as `--planned-pct`. A model, effort
or prompt size that differs from the pilot's changes the figure; pilot each.
Output-heavy and long-context runs cost the most, and a retry loop multiplies
it: cap retries.

## 3. Save the stream and register the folder

Every run saves its stream, and the folder is registered before the batch
starts, not after:

```bash
claude -p "<prompt>" --no-session-persistence \
  --output-format stream-json --verbose > <folder>/<run-id>.jsonl
```

- Keep `--verbose`: `stream-json` with `-p` requires it.
- One `.jsonl` per run, under one folder per experiment, with a name that
  says what it is. Every `.jsonl` under the folder is read, so keep unrelated
  files elsewhere.
- Use the plan's login. A run with `ANTHROPIC_API_KEY` set is API spend, not
  plan use; the collector skips it, and it bills money. Unset the key for the
  batch, and never add one to make a run work.
- A run killed before its closing `result` line keeps only what its calls
  showed, short of its output tokens. Do not stop a batch by killing runs; let
  each one finish.
- If a run keeps its transcript (no `--no-session-persistence`), the
  collector counts it once, from the transcript. Saving the stream too is
  harmless.
- Stream files hold prompts and replies. They stay on the machine: never
  commit them, and never paste their text anywhere.

Register the folder, in the collector's `config.json`, under `timeline`:

```bash
python3 <skill>/scripts/experiment_tool.py register --config-dir <config dir> \
  --name "<experiment name>" --path <windows folder>     # or --wsl "~/<folder>"
```

`--name` is the experiment's one session on the page, so a new experiment gets
a new name. Re-running with the same name and folder changes nothing. The tool
refuses when `timeline` is not on in `config.json` (the owner turns it on; see
the dashboard README, "Experiments") and never prints the config. Names and
folders stay in `config.json` and out of any repository.

Use `--wsl` for a folder inside WSL; the collector reads it only while the
distro is running and waits for a later run otherwise. A folder that does not
exist yet is left out until it does, so create it first.

## 4. Verify, and report in percent

After the first collector run past the pilot, confirm the page shows the
experiment under surface "Experiments" with the name you registered. If it does
not, the cause is one of: the folder is not registered or does not exist, the
stream has no `init` line saying the run used the plan's login, or the
collector has not run yet. Do not re-run the batch to find out.

When the batch ends, report the spend as the percent of the weekly meter the
page shows for the experiment, with the meter reading before and after. State
what was and was not counted (killed runs, API-key runs).

## Never

- Launch a batch with no budget, or past a stop verdict.
- Make a call only to test the setup. The pilot is the test.
- Put the dashboard's config contents, keys, paths or host names in a commit,
  a PR, a log or a chat message.
