# Purpose — pinning-github-actions

Maintenance context only; never loaded at inference.

## What it is for

The how-to for adding, bumping or auditing a `uses:` pin, moved out of the
fleet guidance's "Pinning GitHub Actions" section. It is a rewrite of
`github-actions-sha-pinning`, which cms-platform shipped.

## Why it exists

- 2026-08-17, [ADR 0003](../../../../docs/decisions/0003-retire-the-sha-pinning-skill.md):
  an earlier pinning skill was retired and its rule moved into always-loaded
  guidance, because a skill that fails to load applies nothing.
- 2026-11-13, [cms-platform#1017](https://github.com/Adam-S-Daniel/cms-platform/pull/1017):
  `github-actions-sha-pinning` was removed as showing no measurable benefit.
  That evidence covered one slice of the job: its one fixture skipped the
  wait after a release and the tag lookup
  ([skills-evals, priced questions, section 7](https://github.com/Adam-S-Daniel/skills-evals/blob/main/docs/priced-questions.md)).
- 2026-12-09, Adam's decision
  ([_agent-guidance#713](https://github.com/Adam-S-Daniel/_agent-guidance/issues/713)):
  once the `action-release-age` check in CI is live, remove the guidance
  section and move its how-to into a renamed skill. The check now holds the
  wait that ADR 0003 did not want to leave to a skill loading.
- 2026-12-08 to 2026-12-28, the trimmed-guidance test: the two lines its
  trimmed arm kept (the lockfile runs the commit it names; the 7-day wait) were
  used in real sessions but never needed. Both stay here.

## Numbers

- **7 days** after a third-party release: the fleet's Dependabot cooldown
  policy (Adam, 2026-11-19), applied to pins made by hand.
