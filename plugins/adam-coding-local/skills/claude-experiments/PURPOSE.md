# Purpose — claude-experiments

Maintenance context only; never loaded at inference.

## What it is for

Running scripted Claude Code batches (replays, comparisons) so the AI usage
dashboard counts them and the weekly allowance is not spent by surprise. It
turns the dashboard's "Experiments" feature (README, "Experiments") into a
procedure an agent follows before it launches anything.

## Why it is `adam-coding-local`

It reads and writes the collector's config folder and the stream files on the
owner's own machine. Nothing in it works in a hosted session.

## The failure shapes it was built against

- **Uncounted runs (2026-12-06).** A replay of 123 `claude -p` runs used
  `--no-session-persistence` and saved nothing, so no transcript existed. The
  dashboard filed about 5 points of that week under "Chats or other apps,
  inferred". The owner then asked that everything be counted (2026-12-07), and
  the collector learned to read saved `stream-json` from folders named in
  `config.json`. This skill makes the next experiment follow that on its own.
- **Allowance as a shared budget.** An unbudgeted batch can use a week's
  allowance. The owner's standing rule for the dashboard work is no new calls
  that cost money or allowance, so the skill checks the meter before, pilots
  before scaling, and its tool never calls a model.

## Choices worth keeping

- `experiment_tool.py` is stdlib-only and reads `usage.json` and edits
  `config.json` only. `register` refuses to turn the timeline on, never prints
  the config (it holds the gist key), and writes atomically.
- The default stop line (90% of the week, planned spend included) and the
  15-minute staleness limit are the author's, not the owner's; change them
  there if the owner states others.
- Names and folders are config, never repository content; the skill's
  examples use placeholders only.
