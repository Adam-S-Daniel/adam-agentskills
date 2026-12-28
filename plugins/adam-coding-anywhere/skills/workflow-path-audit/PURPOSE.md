# Purpose — workflow-path-audit

Maintenance context only; never loaded at inference.

## What it is for

Audits GitHub Actions workflows so every `pull_request`/`push` workflow filters on the paths its steps depend on, and skips with success when nothing salient changed, while keeping required checks always-firing.

## Changes

- Prompt-audit fix (adam-agentskills issue #56): the salience grep uses a here-string (a `printf | grep -q` pipe under pipefail turns a match into a miss past the 64 KiB pipe buffer); required checks are read from `rules/branches/main` (the union of rulesets); the checkout placeholder no longer shows only the legacy SHA pin form.
- Prompt-audit fix (adam-agentskills issue #128): Output item 2 said AGENTS.md "has an up-to-date salient-paths reference" while Step 5 says to create no workflow doc when none exists. Step 5 governs, because an audit tightens filters and does not introduce a documentation convention; Output item 2 now says the same.
- Correctness fix (adam-agentskills issue #232, item B7; found in wsl-automation issue #158): the always-run + early-skip example handled only `pull_request` and `workflow_dispatch`, though the skill says every `pull_request`/`push` workflow filters. Copied onto a `push` trigger, its `git diff "$BASE_SHA" "$HEAD_SHA"` got two empty strings, exited 128 and failed the job under `set -e`; repositories that patched around it ran their full suite on every push to `main`. The example now diffs `github.event.before`..`github.sha` on a push and runs in full on an empty or all-zero base or a failed diff, so `run=false` needs a diff that was read. Checked on 2026-12-14 by running the example's step body, taken from SKILL.md, against a fixture repository in nine cases (pull request and push, salient and docs-only; branch-creating push, empty base, unknown base, `workflow_dispatch`, a pull request with no shas).
- Correctness fix (safety-gap): the example gate could report a required check green without running it, in three ways. `git diff --name-only` pairs renames and lists only the new path, so moving a file out of a salient directory was not seen; git quotes a non-ASCII path, so it never matched the anchored pattern; and an `if grep` read any `grep` failure as "not salient". The same holes had been fixed in fleet workflows (cms-platform `2d1beb6f` and `a645029b`, this repo's `19bec1d`) but not in the example they came from. Found by an audit of real cases on 2026-12-18. `scripts/test_workflow_path_audit_example.py` runs the example's step, taken from SKILL.md, against a temporary repository.
- Prompt-audit fix (adam-agentskills issue #276): the early-skip check offered `workflow_dispatch` as a way to see the skip, but the example runs every dispatch in full. Only the draft PR shows it.
