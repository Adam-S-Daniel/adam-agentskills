---
name: pinning-github-actions
description: "Pin GitHub Actions `uses:` refs the fleet's way: actions.lock or full SHA, reusable workflows, annotated tags, the cms-platform exception, release age. Use when adding or editing a workflow or action.yml, writing or bumping a `uses:` line, regenerating actions.lock, or when verify-actions-lock, action-release-age or SHA pinning rejects a pin. Not for repo Actions settings."
---

# Pinning GitHub Actions

Reasons and tool behavior: [_agent-guidance ADR 0024](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0024-actions-pin-through-lockfiles.md).
These rules cover `.github/workflows/`, `.github/actions/` and every `action.yml`/`action.yaml`.
Never turn off a repository's `sha_pinning_required` setting to get a pin through;
follow the form below that applies. In a lockfile repo, a tag locked in
`actions.lock` satisfies it.

## Which form

A repo with `.github/workflows/actions.lock` uses the **lockfile** form, the
target. A repo without one uses the **legacy** form until it migrates.
Keep a repo legacy when actionlint meets `$/` refs there, when it has `./`
refs into a checkout made at run time (`cms-platform`), or when it references
a `cms-platform` composite action or calls a `cms-platform` reusable workflow.
Do not add a `cms-platform` ref to a lockfile repo; if you find one there,
stop and report it.

## Lockfile form

- Write each step's `uses:` (and each `uses:` in an action.yml/action.yaml)
  by hand on the action's most exact tag: `vX.Y.Z`, else
  the most specific tag it has. A branch pin needs the owner's sign-off. Never
  a bare SHA. A cross-repo
  reusable-workflow call is different: see below.
- Write local actions `$/<path>`, not `./<path>`. A call to a reusable
  workflow in the same repo stays `./.github/workflows/<name>.yml`.
- Then run `gh actions-lock --no-narrow` and commit the workflows and
  `actions.lock` together. The lockfile covers every workflow.
- **The runner runs whatever commit the lockfile names, even off the tag.**
  Review an `actions.lock` diff as you would a SHA pin. Require the
  `Adam-S-Daniel/verify-actions-lock` check and GitHub's Require lockfile
  policy.
- A stale pin, or a moved tag of the fleet's own actions: `gh actions-lock
  --accept-moved`, then review the diff.
- A moved third-party tag names a different commit, the sign of a retagged
  release. Never accept it yourself: keep the previously locked commit
  (discard the lockfile change, or pin an exact tag that has not moved), and
  report the old and new SHAs to the owner. `reachability-unknown` means the API did not answer: re-run.

## Legacy form

`uses: owner/repo@<full 40-hex commit SHA>`, with **no trailing version
comment**: it goes stale and then misleads. Except `Adam-S-Daniel/cms-platform`
refs, which stay on their release tag (below).

## Cross-repo reusable workflows

`jobs.<id>.uses` naming another repo takes a full commit SHA **in both
forms**, with no trailing version comment: the lockfile does not cover it.

**Exception: `Adam-S-Daniel/cms-platform` refs stay on its release tag**,
reusable workflows and composite actions alike. Do not rewrite them to a SHA:
the platform bump only moves version literals and would skip it silently.
If the SHA-pinning policy refuses a `cms-platform` tag ref, stop and report;
do not SHA-pin it and do not change the setting.
A lockfile repo cannot reference `cms-platform` at all, reusable workflow or
composite action (see Which form; ADR 0024, addendum on repos without a lockfile).

## Resolving a tag

```bash
git ls-remote https://github.com/<owner>/<repo> 'refs/tags/<tag>' 'refs/tags/<tag>^{}'
```

An annotated tag prints two lines. Pin the `^{}` one, the commit; the other is
the tag object. A lightweight tag prints one line.

## Wait 7 days after a third-party release

Pin the newest release, by version on the major line you use, that is not a
draft or prerelease and was published at least 7 days ago. If two releases landed within the week, the previous one
may be too new as well.

```bash
gh api repos/<owner>/<repo>/releases --jq '.[] | select(.draft or .prerelease | not) | "\(.tag_name) \(.published_at)"'
```

It lists 30 per page; add `?per_page=100` for a busy repo. An action with no
GitHub Releases: stop and ask; a commit's date says nothing about when its tag
was published.

In CI, agent-checks' `action-release-age` refuses a third-party pin under 7
days old. Exempt: the fleet's own actions (`Adam-S-Daniel/*`, `jodidaniel/*`),
Dependabot pull requests, and a pull request whose description has a line
`Release-age-exempt: <advisory URL>` for a security fix.
