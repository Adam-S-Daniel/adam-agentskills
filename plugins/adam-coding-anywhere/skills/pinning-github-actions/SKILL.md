---
name: pinning-github-actions
description: "Pin GitHub Actions `uses:` refs the fleet's way: actions.lock lockfile or full commit SHA, reusable workflows, annotated tags, the cms-platform tag exception and the wait after a release. Use when adding, bumping or auditing a `uses:` pin in a workflow or action.yml, or regenerating actions.lock."
---

# Pinning GitHub Actions

Reasons and tool behavior: [_agent-guidance ADR 0024](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0024-actions-pin-through-lockfiles.md).
These rules cover `.github/workflows/`, `.github/actions/` and every `action.yml`.
The repository's `sha_pinning_required: true` setting stays on.

## Which form

A repo with `.github/workflows/actions.lock` uses the **lockfile** form, the
target. A repo without one uses the **legacy** form until it migrates.
Keep a repo legacy when actionlint meets `$/` refs there, when it has `./`
refs into a checkout made at run time (`cms-platform`), or when it references
a `cms-platform` composite action.

## Lockfile form

- Write each `uses:` by hand on the action's most exact tag: `vX.Y.Z`, else
  the most specific tag it has, else a branch. Never a bare SHA.
- Write local actions `$/<path>`, not `./<path>`. A call to a reusable
  workflow in the same repo stays `./.github/workflows/<name>.yml`.
- Then run `gh actions-lock --no-narrow` and commit the workflows and
  `actions.lock` together. The lockfile covers every workflow, so a new one
  must be onboarded.
- **The runner runs whatever commit the lockfile names, even off the tag.**
  Review an `actions.lock` diff as you would a SHA pin. Require the
  `Adam-S-Daniel/verify-actions-lock` check and GitHub's Require lockfile
  policy.
- A stale or moved pin: `gh actions-lock --accept-moved`, then review the
  diff. `reachability-unknown` means the API did not answer: re-run.

## Legacy form

`uses: owner/repo@<full 40-hex commit SHA>`, with **no trailing version
comment**: it goes stale and then misleads.

## Cross-repo reusable workflows

`jobs.<id>.uses` naming another repo takes a full commit SHA **in both
forms**: no lockfile covers it, and nothing flags a tag there.

**Exception: `Adam-S-Daniel/cms-platform` refs stay on its release tag**,
reusable workflows and composite actions alike. Do not rewrite them to a SHA:
the platform bump only moves version literals and would skip it silently.
A lockfile repo cannot call a `cms-platform` reusable workflow at all (ADR 0024,
addendum on repos without a lockfile).

## Resolving a tag

```bash
git ls-remote https://github.com/<owner>/<repo> 'refs/tags/<tag>' 'refs/tags/<tag>^{}'
```

An annotated tag prints two lines. Pin the `^{}` one, the commit; the other is
the tag object. A lightweight tag prints one line.

## Wait 7 days after a third-party release

If the newest release is younger, pin the previous one.

```bash
gh api repos/<owner>/<repo>/releases --jq '.[] | "\(.tag_name) \(.published_at)"'
```

In CI, agent-checks' `action-release-age` refuses a third-party pin under 7
days old. Exempt: the fleet's own actions (`Adam-S-Daniel/*`, `jodidaniel/*`),
Dependabot pull requests, and a pull request whose description has a line
`Release-age-exempt: <advisory URL>` for a security fix.
