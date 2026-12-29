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
Keep a repo legacy when its own CI runs an actionlint that refuses `$/` refs, when it has `./`
refs into a checkout made at run time (`cms-platform`), or when it references
a `cms-platform` composite action or calls a `cms-platform` reusable workflow.
Do not add a `cms-platform` ref to a lockfile repo; if you find one there,
stop and report it. A lockfile repo whose own CI runs an actionlint that
refuses `$/`: stop and report before adding a local action.

## Lockfile form

- Write each step's `uses:` (and each `uses:` in an action.yml/action.yaml)
  by hand on the action's most exact tag: `vX.Y.Z`, else
  the most specific tag it has. A branch pin needs the owner's sign-off. Never
  a bare SHA. A cross-repo
  reusable-workflow call is different: see below.
- Write local actions `$/<path>`, not `./<path>`. A call to a reusable
  workflow in the same repo stays `./.github/workflows/<name>.yml`.
- Then run `gh actions-lock --no-narrow`. The lockfile covers every workflow.
  Before you commit, run the history check in *Resolving a tag* on each commit
  `actions.lock` adds or changes, the fleet's own actions included; stop and
  report on anything but `ahead` or `identical`. Then commit the workflows and
  `actions.lock` together. A third-party entry whose commit changed under an unchanged tag is a moved tag: handle
  it by the moved third-party tag bullet below, whatever the history check
  says.
- **The runner runs whatever commit the lockfile names, even off the tag.**
  Review an `actions.lock` diff as you would a SHA pin. Both the
  `Adam-S-Daniel/verify-actions-lock` check and GitHub's Require lockfile
  policy must be required (managed in repo-settings); if a lockfile repo
  lacks either, report it rather than changing settings.
- A stale or moved pin of the fleet's own actions (`Adam-S-Daniel/*`, `jodidaniel/*`):
  `gh actions-lock --accept-moved`. It accepts every moved entry in the file,
  so then revert each third-party entry whose commit changed while its tag
  did not, and handle it by the moved third-party tag bullet below. Run the
  history check on every entry it changed that you keep, and the 7-day rule on
  any third-party one.
- A stale third-party entry whose tag has not moved (the workflow now names
  another tag): regenerate with `gh actions-lock --no-narrow`, then run the
  history check and the 7-day rule on the new commit.
- A moved third-party tag names a different commit, the sign of a retagged
  release (a floating tag such as `v4` moves by design, but is treated the
  same). Never accept it yourself: keep the previously locked commit
  (restore that entry's locked commit and leave the rest of the regenerated
  lockfile, or pin an exact tag that has not moved), and
  report the old and new SHAs to the owner. If you restore the locked commit,
  `verify-actions-lock` keeps failing on that entry: leave the pull request blocked for the owner, and
  never run `--accept-moved` to clear it. If you switch to an exact tag that
  has not moved, run the history check and the 7-day rule on it, then
  regenerate.
- `reachability-unknown` means the API did not answer: re-run.

## Legacy form

`uses: owner/repo@<full 40-hex commit SHA>`, with **no trailing version
comment**: it goes stale and then misleads. Run the history check in
*Resolving a tag* on every SHA you write, and the 7-day rule on a third-party one. Except `Adam-S-Daniel/cms-platform`
refs, which stay on their release tag (below).

## Cross-repo reusable workflows

`jobs.<id>.uses` naming another repo takes a full commit SHA **in both
forms**, with no trailing version comment: the lockfile does not cover it.
Run the history check on that SHA too, and the 7-day rule if it is third-party.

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
the tag object. A lightweight tag prints one line. Use only lines whose ref is exactly
`refs/tags/<tag>` or `refs/tags/<tag>^{}`; any other line: stop and report.

A release's age does not vouch for a tag moved after it. Check that the
commit is in the upstream repo's own history:

```bash
gh api repos/<owner>/<repo> --jq .default_branch   # stop if empty or an error
gh api repos/<owner>/<repo>/branches/<default-branch> --jq .commit.sha   # <head>; stop if empty or an error
gh api repos/<owner>/<repo>/compare/<sha>...<head> --jq .status
```

`ahead` or `identical` passes. A release cut from another branch (a
backport, a `releases/vN` branch) reads `diverged`: stop and report it, since
anyone who can move the tag can also name that branch. `diverged`, `behind` or any other output, an error included: stop
and report.

## Wait 7 days after a third-party release

The fleet's own actions and workflows (`Adam-S-Daniel/*`, `jodidaniel/*`) are
exempt, as in CI; still run the history check on them.

Pin the newest release, by version on the major line you use, that is not a
draft or prerelease and was published at least 7 days ago. If two releases landed within the week, the previous one
may be too new as well. For a security fix, pin the fixed release and add
`Release-age-exempt: <advisory URL>` to the pull request description.

```bash
gh api --paginate 'repos/<owner>/<repo>/releases?per_page=100' --jq '.[] | select(.draft or .prerelease | not) | "\(.tag_name) \(.published_at)"'
```

An action with no
GitHub Releases: stop and ask; a commit's date says nothing about when its tag
was published.

In CI, agent-checks' `action-release-age` refuses a third-party pin under 7
days old. Exempt: the fleet's own actions (`Adam-S-Daniel/*`, `jodidaniel/*`),
Dependabot pull requests, and a pull request whose description has a line
`Release-age-exempt: <advisory URL>` for a security fix.
