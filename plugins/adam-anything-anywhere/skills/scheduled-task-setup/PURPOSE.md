# Purpose — scheduled-task-setup

Maintenance context only; never loaded at inference.

## What it is for

The rules that kept biting when agents set up or changed claude.ai scheduled
tasks (routines) and Claude cloud environments. Promoted from
memory-promotion issue #221, on the owner's request of 2026-12-09 that
lessons applying beyond one project go into skills.

## The failure shapes behind each rule

- **Writes ordered only by a spec file were refused.** Auto mode reads the
  task prompt as the owner's words and a spec file the task reads as data.
- **A paused task became an outage.** An agent disabled a task that starts a
  fresh thread per run; agents cannot re-enable one, and the pause starved a
  loop guard for four days before anyone saw it.
- **Cloud environment variables are readable by every session** in the
  environment and everything it runs, so a secret there is exposed to all of
  them.
- Keeping the real setup in a repo with a stub prompt makes it reviewable and
  versioned.
- **Six owner-hand steps in seven weeks were task chores** (recreating three
  tasks at account level, attaching repos to three), found by the 2026-12-08
  loop sweep. The owner decided on 2026-12-09 that agents create, delete and
  attach repos to tasks themselves, keeping these guards: an explicit model,
  the loop's spend cap (25% of the weekly allowance, his 2026-11-15 rule),
  never switching off a fresh-thread task, and plugin-runtime reviews staying
  his. Record: `_agent-guidance` ADR 0053. Until then the skill said the owner
  pastes the setup, because his account preferences said so.
- **A delete takes the task's sessions with it** (the `delete_trigger` tool's
  own contract), so an in-place edit keeps history a recreate loses.

## Spec-merging tasks (2026-12-14)

The rule that a task which may merge pull requests in the repo holding its
own spec keeps every grant and limit in its prompt came from the session
working on routine prompts on 2026-12-14, relayed as item B8 of
adam-agentskills#232. The case: such a task reads its spec from `origin/main`,
so a pull request it opens and merges can rewrite the spec it obeys next run,
widening its own writes with nobody reading the change. Keeping the grants in
the prompt, which only the owner edits, closes that loop. The owner approved
the wording on 2026-12-14 ("B8 ok" on #232).

## What the tools refuse, and what a green run hides (2026-12-18)

Three gaps found by an audit of real sessions since September:

- **"Edit in place" met a tool that refuses it.** For a task that starts a
  fresh thread per run, an edit, or a fire with added text, is refused with
  advice to delete and recreate. 20 such calls in 16 sessions were refused
  between 2026-10-28 and 2026-11-23, each session learning it again. On
  2026-12-14 the owner pasting the new prompt worked, and kept the history
  (skills-evals#1374).
- **A read-back of the task missed its real model.** A task set to Sonnet ran
  on its project thread's Opus (skills-evals#1374).
- **A fixer never ran for a month.** 9 of 9 fires were refused, each inside a
  green workflow run (skills-evals#1038).

## Why `adam-anything-anywhere`

Scheduled tasks are set up from any surface and are not only for coding
work.

## Sessions that start sessions (2026-12-16)

On 2026-12-14 one Remote Control session started 18 Opus cloud sessions, one
per repo, each told to own every item of its handoff issue to the end (review,
CI, merge, measure later runs, the whole backlog). None had a context limit.
In a cloud container `opus` gets a 1M window that auto-compacts at 784k, and
PR subscriptions, `send_later` check-ins and owner replies kept them waking
for days: 17 of 18 passed 150k, 11 passed 400k, the largest reached 777k, and
the family cost $668 API-equivalent, almost all cache reads. The ~150k
handoff line is the owner's rule of 2026-11-19 ("hand off past ~150k
context"), also in `_agent-guidance`'s base.md, which those sessions did not
follow. The owner chose this fix, with the 200k cloud auto-compact window,
on 2026-12-16.

On 2026-12-19 the cloud window moved from 200000 to 400000: the 200000
window made 19-repo scheduled tasks thrash (they started above their compact
point and died). The compact point is 0.8 x (window - 20,000), so 144,000
tokens before and 304,000 after. SKILL.md no longer states the figure; it
lives in `scripts/cloud-env-setup.sh` and its test.
