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

## Real-case fixes (2026-12-18, owner approved)

- **A refused edit was retried again and again.** A task that starts a fresh
  thread per run refuses edits and refuses a fire with added text; the tool
  says to delete and recreate, which the "edit in place" rule contradicted.
  Across 16 sessions, 20 calls hit the refusal. The skill now says to fire it
  with no text, keep changing instructions in the spec file, recreate from the
  repo's setup when the prompt itself must change, and not retry. Origin: the
  fresh-thread task paused in [skills-evals#1138](https://github.com/Adam-S-Daniel/skills-evals/issues/1138).
- **A task meant for one model stayed on "Default"**
  ([acsi-kit#41](https://github.com/Adam-S-Daniel/acsi-kit/issues/41)), and
  **a task that posts into a project thread was served by the thread's model**,
  not its own ([skills-evals#1374](https://github.com/Adam-S-Daniel/skills-evals/issues/1374)).
  The model rule now says to check the first run's session too.

## Spec-merging tasks (2026-12-14)

The rule that a task which may merge pull requests in the repo holding its
own spec keeps every grant and limit in its prompt came from the session
working on routine prompts on 2026-12-14, relayed as item B8 of
adam-agentskills#232. The case: such a task reads its spec from `origin/main`,
so a pull request it opens and merges can rewrite the spec it obeys next run,
widening its own writes with nobody reading the change. Keeping the grants in
the prompt, which only the owner edits, closes that loop. The owner approved
the wording on 2026-12-14 ("B8 ok" on #232).

## Why `adam-anything-anywhere`

Scheduled tasks are set up from any surface and are not only for coding
work.
