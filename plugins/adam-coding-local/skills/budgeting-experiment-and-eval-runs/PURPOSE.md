# Purpose — budgeting-experiment-and-eval-runs

Maintenance context only; never loaded at inference.

## What it is for

Running a scripted batch of headless runs (a replay, a comparison, an eval, a
benchmark) so the weekly allowance is not spent by surprise and the AI usage
dashboard counts the runs. It turns the dashboard's "Experiments" feature
(README, "Experiments") and the owner's budget rule into a procedure an agent
follows before it launches anything.

## Why it is `adam-coding-local`

It reads and writes the collector's config folder and the stream files on the
owner's own machine. Nothing in it works in a hosted session.

## The failure shapes it was built against

- **Uncounted runs (2026-12-06).** A replay of 123 `claude -p` runs used
  `--no-session-persistence` and saved nothing, so no transcript existed. The
  dashboard filed about 5 points of that week under "Chats or other apps,
  inferred". The owner then asked that everything be counted (2026-12-07), and
  the collector learned to read saved `stream-json` from folders named in
  `config.json`.
- **Allowance as a shared budget.** That replay took about 5 points of the
  week in 30 minutes. An unbudgeted batch can use a week's allowance, so the
  skill checks the meter first, pilots before scaling, and its tool never
  calls a model.
- **Eval runs (2026-12-08).** An eval is the same shape as an experiment: a
  tool launches many runs. The skills-evals harness passes
  `--no-session-persistence` and prints one JSON document per call, so its
  one-turn arms leave neither a transcript nor a stream the collector can
  read; skill-creator's description loop keeps transcripts and makes hundreds
  of calls at its defaults. The first version said nothing about either, and
  its name and description said only "experiment".

## Why this name and this description

Renamed from `claude-experiments` on 2026-12-08, hours after it shipped and
before any use, on the owner's instruction to maximize correct triggering:

- Claude Code drops the descriptions of the least-used skills first when the
  session's skill list is over its budget, so a rarely used skill has to
  trigger on its name alone. The old name named neither the budget nor evals.
- Anthropic's skill-authoring rules reserve "claude" in a skill name. That
  is the lesser reason: the rule is enforced on upload to claude.ai or the
  API, and Claude Code loads a plugin skill that breaks it without complaint.
- The description leads with the trigger ("Use before launching ...") and
  names the act (`claude -p` batch) and its kinds, because the published
  measurements agree that skills fail by not being used far more often than by
  being used wrongly. It is 167 characters, from 338: only the trigger and the
  two reasons to care.

Wording alone is a weak lever. skills-evals' trigger lane tunes and checks
this description against `evals/budgeting-experiment-and-eval-runs/trigger-eval-set.json`
on held-out queries; change the description there, with evidence, not by hand.

## The two numbers

- **Stop line, 93% of the week** (`--stop-at`). The owner's decision
  (2026-12-08), raised from the author's first 90.
- **Reading age limit, 8 minutes** (`--max-age-minutes`). Derived on
  2026-12-08 from the collector's own reading history, below. It replaced
  the author's first value, 15, which rested on nothing.

### How the 8 minutes was derived

The rule: the smallest whole number of minutes that a healthy collector's
reading has never reached, checked against how far the meter can rise in
that time. The first half keeps a working collector from ever reading
"unknown". The second is what the limit is for: a reading must not be so old
that the margin above the stop line could already be gone.

The sample: 36 days of the collector's readings, about 8,500 five-minute
cycles, one account, a meter that reports whole points.

- **How old a healthy reading gets.** The collector runs every 5 minutes, and
  a reading was never older than 7.6 minutes when its replacement landed. It
  passed 7 minutes four times and 8 never. So 7 would have called a healthy
  collector stale, and 8 never has.
- **How far the weekly meter rises while a reading ages.** The largest rise
  seen was 4 points in 10 minutes, 6 in 15 and 7 in 20. From the 93% stop
  line to 100% is 7 points. A reading up to 8 minutes old has hidden at most
  4 of them. One 15 minutes old has hidden up to 6, which leaves 1 on a
  whole-point meter, and one 20 minutes old has hidden all 7.
- **Why not longer.** Readings arrive 5 minutes apart or the collector is in
  an outage, with little in between, so a longer limit changes the answer
  almost never. A false "unknown" at 8 clears with the next reading, at most
  5 minutes later.
- **What "unknown" really is.** A failing fetch (an expired login, or a
  rate-limit hold), not a slow collector. Those outages last from tens of
  minutes to hours, and no limit worth having would cover them. So the skill
  says to tell the owner and wait, and the tool prints the collector's own
  reason.
- **Limits.** One account and 36 days. Each largest rise is a single event,
  and more sessions in parallel than the sample held would beat it. Derive
  it again when the collector's interval, the stop line or the plan changes.
  The readings and the full tables are the owner's and are kept out of this
  public repository.

## Choices worth keeping

- `experiment_tool.py` is stdlib-only, reads `usage.json` and edits
  `config.json` only. `register` refuses to turn the timeline on, never prints
  the config (it holds the gist key), and writes atomically.
- `meter` answers "unknown" whenever the collector's last fetch failed, even
  if the reading it kept is still fresh, and shows the collector's reason
  (a short fixed vocabulary, cut to one line of 120 characters).
- The skill defers to the skills-evals harness's own budget file and never
  restates its numbers: those are the owner's spending decisions and they
  change there.
- The steps run in the order an agent does them: budget, make the runs
  countable, pilot, verify. The first version put the pilot before the setup
  the pilot depends on.
- Names and folders are config, never repository content; the skill's
  examples use placeholders only.

## A batch of subagents (2026-12-09)

Added from memory-promotion issue #221, on the owner's request of 2026-12-09
that lessons applying beyond one project go into skills. The source is a
2026-12-09 comparison of review designs run as subagent batches:

- The subagent tool's per-run token total counted each run's new tokens but
  not each call's re-read of its own growing context, so it can understate
  the work tens of times over against the transcripts. Hence "price it from
  the transcripts".
- The orchestrating session's own calls re-read its whole context and can
  come to a third of a batch's spend. Hence "a session on a
  cheaper model".
- Fable has its own weekly limit; using it up stops every Fable call on the
  account, the eval judge included, until the reset.
- Extra effort widened the reviews and added false alarms, not findings.

None of these is a threshold an agent acts on; they are reasons to measure.
The issue suggests moving this part to a plugin hosted sessions load, since
subagent batches run there too. A move between plugins is a one-way door
(docs/one-way-doors.md, item 3), so it is left for a separate, reviewed
change.

## Later stages and spawned sessions (2026-12-15)

From the owner's fleet CI and routines speed-up run on 2026-12-14:

- **A later stage on the same model never ran.** 16 analysis pipelines on one
  model used up that model's weekly limit at about 11:35 AM ET, and the
  review pass planned after them on the same model posted nothing. The
  number 16 is that run's count, a record of what happened, not a threshold.
- **Spawned cloud sessions could not merge.** 17 cloud sessions started by
  an orchestrator session could not merge on its instructions: their
  permission check wanted the owner's own request, made in that session, and
  refused one relayed from another session. The work finished once the owner
  approved merges session by session, so a handoff should plan for that.
