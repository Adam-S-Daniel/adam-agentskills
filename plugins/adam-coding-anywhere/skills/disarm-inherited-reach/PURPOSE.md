# Purpose — disarm-inherited-reach

Maintenance context only; never loaded at inference.

## What it is for

Severs a scratch tree's inherited push path to the real repository before
anything runs in it, and warns that a worktree must never be disarmed because it
shares the parent's `.git`.

## Changes

- Prompt-audit fix (adam-agentskills issue #56): the "When to invoke" bullet for
  `git clone` / `git worktree add` now scopes to scratch or throwaway trees. The
  fleet guidance pre-authorizes one worktree per coding session that the session
  pushes from on purpose, so the skill must not tell the agent to stop using it.
  Step 3 ("Worktree — do not disarm it") and the negative-control and
  destructive-path bullets are unchanged and still apply to every tree. The
  frontmatter description was left as is.
- Trigger narrowing (desktop skill-use review, 2026-12-08): a review of real
  sessions found most of this skill's flagged misses were worktrees and clones
  made for ordinary feature work, which teaches nothing and dilutes the trigger.
  The description and the "When to invoke" clone/worktree bullet now fire only
  for throwaway trees, negative controls and untested destructive paths, and say
  outright that a clone or worktree for real feature work is out of scope. The
  description fell under the 400-character listing cap, so its length waiver in
  `scripts/skills_waivers.yml` is removed. All worktree-vs-copy safety content is
  unchanged.
