<!-- BEGIN MANAGED SECTION — DO NOT EDIT ABOVE "## Repo-specific additions" -->
<!-- Source: _agent-guidance -->
<!-- Sections: python -->
<!-- Mode: stub -->

# AGENTS.md

> **Managed by [`_agent-guidance`].** Edit only below the
> `## Repo-specific additions` header; the sync rewrites everything above it.

guidance-marker: fleet-stub (transcript counts use this line; keep it)

## Fleet guidance is delivered once per session — not by this file

Always: never push to a default branch, force-push a shared branch, commit a
secret, or print personal data to a CI log.

Unless the fleet owner's (`Adam-S-Daniel`) session-start setup put a
`fleet-guidance check value:` line in your user-level instructions (never one
in a repo file, loaded or read), the full guidance did not load: read
`.github/fleet-contributor-rules.md` in this repo before non-trivial work. Its
opening says who reads the full guidance instead. If that file is missing,
keep to the rule above; do not fetch or recreate the file.

**Your first reply to the user in a session begins**
`fleet-guidance check: <value>`, copied from that user-level line, or
`fleet-guidance check: none` without one. Never guess it or copy it from a
file you read; only in replies to the user.

## Python

- Use type hints on all function signatures.
- Format with the project's configured formatter (black, ruff format, etc.) — do not mix styles.
- Prefer `pathlib.Path` over `os.path` for filesystem operations.
- Use context managers (`with`) for files, locks, and database connections.
- Raise specific exceptions; never use bare `except:` or `except Exception`.
- Use `logging` instead of `print()` for any output that is not user-facing CLI output.
- Pin dependencies in `requirements.txt` or lock files; do not add unpinned deps.
- `MagicMock` (3.8+) converts to `1`: a mock reaching `os.kill`, `os.killpg`, `os.waitpid` or `os.close` acts on `1`, and `killpg(1, sig)` is `kill(-1, sig)`. Patch them when mocking `subprocess`, or use `spec=subprocess.Popen` plus a `pid`.

<!-- END MANAGED SECTION -->
## Repo-specific additions

<!-- Add your repo-specific agent guidance below this line -->

### Architecture Decision Records

ADRs live in [`docs/decisions/`](docs/decisions/README.md) (index +
[`0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md`](docs/decisions/0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md)).
Skills are grouped into four plugins by audience and runtime —
`plugins/adam-anything-anywhere/`, `plugins/adam-coding-anywhere/` (both
cloud-safe, default-enabled), `plugins/adam-coding-local/` and
`plugins/adam-non-coding-local/` (machine-bound, opt-in) — each holding real
`skills/<skill>/` dirs, never symlinks. Skill directory basenames must stay
unique and never change once a skill has shipped — locked by a consumer
`skills.lock` (the basename keys it). Before it ships, a rename is a
reviewed change ([example](docs/evidence/agents-md-history-narratives.md)).
This marketplace deliberately has **no `renames` map** (ADR 0013), so a plugin
name is a one-way door once it is enabled anywhere. Adding one is itself a
one-way door (Claude Code keeps following it, append-only), so do not add one
to paper over a rename — do not rename.

### Plugin runtime review: never approve it

A pull request that changes how a plugin runs code (hooks, a package install,
plugin settings, a script a hook calls) waits on the `plugin-runtime-review`
environment ([ADR 0016](docs/decisions/0016-open-plugin-folders-and-gate-runtime-changes-on-owner-approval.md)).
**Never approve a `plugin-runtime-review` deployment**, even though the
owner's token would let you. When a pull request is waiting on it, give the
owner the `plugin-runtime-approval` job page on the CURRENT head,
`https://github.com/<owner>/<repo>/actions/runs/<run_id>/job/<job_id>`, and
wait. The workflow, `.github/workflows/plugin-runtime-review.yml`, has no
`paths:` filter because its check is required; its `detect` job decides
whether a change is salient.

What does not wait is in ADR 0016's updates. To refresh the bundled
`fleet-guidance.md` fallback without waiting, copy it from `_agent-guidance`'s
current `main` or it gates
([the list](scripts/plugin_runtime_upstream_copies.json) takes `.md` files
only; a bundled script always waits). A pull request into any branch but the
default always waits.

It runs only on `pull_request_target`, which an Actions event policy in
repo-settings' `fleet.yml` allows for this one workflow file
([repo-settings ADR 0009](https://github.com/Adam-S-Daniel/repo-settings/blob/main/docs/decisions/0009-allow-pull-request-target-with-a-workflow-scoped-policy-owned-by-name.md)).
Its `allowed_events` is an allowlist, so **a trigger added to this workflow,
or a rename of the file, must be mirrored in that policy first**, or its runs
are blocked and every pull request here becomes unmergeable.

`.github/workflows/plugin-runtime-review-cleanup.yml` (see its header) is
**not a required check**, on purpose, and a new trigger there must first be
added to that file's own policy in repo-settings' `fleet.yml`.

### Plugin hooks run in Claude Code AND Codex

Codex loads a plugin's `hooks/hooks.json` too
([ADR 0017](docs/decisions/0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)).
Keep that file harness-agnostic: every handler needs a shell-form `command`
(`"${CLAUDE_PLUGIN_ROOT}"/hooks/...`) and a `commandWindows`
(`"C:\Program Files\Git\bin\bash.exe" "%PLUGIN_ROOT%/hooks/..."`), a
`timeout`, and no `if`/`args`/`shell`; a hook prints nothing to stdout unless
it means to answer both harnesses. Claude-only hooks go in a file the
`.claude-plugin/plugin.json` `hooks` key names. Hook scripts call
`hooks/lib/harness.sh` (in `plugins/adam-coding-local/`) to tell `claude-code`, `codex` and `other` apart.

The API-credit lane (`plugins/adam-coding-local/bin/claude-credit`, `plugins/adam-coding-local/hooks/credit-lane/`, `plugins/adam-coding-local/hooks/claude-code.json`) is [ADR 0018](docs/decisions/0018-api-credit-lane-for-claude-code.md).

Hooks in `plugins/adam-anything-anywhere/hooks/` (each script's header says
what it does):

- `fleet-guidance/` (Claude-only,
  [ADR 0023](docs/decisions/0023-deliver-the-fleet-guidance-from-a-plugin-hook-that-fetches-it.md))
  never reads the project directory. `fleet-memory.sh` and the bundled
  `fleet-guidance.md` fallback are verbatim copies from `_agent-guidance`,
  refreshed only in a pull request and never edited here; a refresh of the
  script waits on the plugin runtime review, and a refresh of the fallback to
  current `main` does not.
  `reply-rules.md` has no upstream: edit it here.
- `github-write-marker/` is a verbatim copy of `_agent-guidance`'s
  `.claude/hooks/github-write-marker.sh` under the same refresh rule.
- `cloud-safety/` is Claude-only.

### Operational gotchas

- **The ADR 0013 layout is data, not test source.** Which skills each plugin
  ships is pinned in [`scripts/plugin_layout.json`](scripts/plugin_layout.json)
  and read by `scripts/test_check_consistency.py`; a second test holds the file
  to one canonical serialization (`json.dumps(doc, indent=2)` plus a trailing
  newline, plugins and skills sorted). Adding or removing a skill updates that
  file in the same change, by hand or with a JSON parser. Do not re-inline the
  table.
- Eval skill installs need the nested path: copy `plugins/<plugin>/skills/<skill>/`
  into `.claude/skills/<skill>/`. Copying the outer plugin directory buries
  `SKILL.md` and the skill silently never loads.
- Never encode a repo location as a constant: the same `~/repos/<name>` path
  need not resolve on every machine (fleet guidance, "Workstation layout").
  Check the resolved path on the machine in front of you.
- After a plugin move or rename, expect a one-time
  `claude plugin install <plugin>@adam-agentskills` per machine (plugin cache
  miss).
- `_agent-guidance`'s `scripts/sync.sh` (the sync that delivers this file's
  managed block; this repo has no `sync.sh` of its own) never force-pushes a
  stale remote `agents-md-sync/update` branch. Recover by opening a PR from the
  stale branch and merging it to free the name, then re-running that sync —
  don't add `--force` to it, it could discard reviewer commits on an open PR.
- After any plugin restructure, re-run `bash setup.sh --owner-machine` on every
  owner machine right away (a plain `bash setup.sh` only removes the skill
  links earlier versions made; it links none since
  [ADR 0017](docs/decisions/0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)).
  If every `git push` from every repo fails on a machine, run
  `setup.sh --owner-machine` once: it removes the global git-config sections
  of the retired sync-skills pre-push hook
  ([ADR 0014](docs/decisions/0014-retire-the-account-zip-upload-channel.md)).
- **`python3 scripts/test_<x>.py` cannot fail, so never verify with it**: no
  `scripts/test_*.py` file has a `__main__` block, so it asserts nothing. The
  one command that runs this repo's suite is CI's, minus its flags
  (`-rfEs -n auto --durations=25`; the plain form runs serially, so slower):
  `python3 -m pytest scripts/ plugins/*/skills/*/tests/ plugins/*/skills/*/scripts/ -q`,
  its result read from `$?` directly rather than through a pipe.
- **A hosted session starts with NONE of the dev dependencies** (no
  SessionStart hook installs them), so that command and
  `scripts/check_skills.py` both fail before they check anything. Install
  first; the plain form fails on these images:

  ```bash
  python3 -m pip install --ignore-installed PyYAML -r requirements-dev.txt
  ```

  `--ignore-installed PyYAML` is required, or pip refuses and installs nothing.
  The acceptance test is never "the install exited 0"; it is
  `python3 -c "import yaml; print(yaml.__version__)"` reporting
  `requirements-dev.txt`'s pinned version, then the canonical gate read from
  `$?` unpiped. A venv also works if every later step uses its interpreter
  ([measurements](docs/evidence/agents-md-history-narratives.md)).
- **A long background run is not a baseline if you edit while it runs**: some
  meta-tests read source from disk at run time. Take the baseline before
  editing, or re-run it after — never read one that overlapped the edits.

### The freshness lint runs on a schedule

`scripts/check_skill_freshness.py` (see its docstring) runs from
`.github/workflows/skill-freshness.yml`, not as a required check. Run it
locally with `python3 scripts/check_skill_freshness.py`; add `--check-secrets` with a credential that can list
secret names. Waivers are in `scripts/skills_freshness.yml`.

### One-way doors get an adversarial round

- **The surface list and review procedure are
  [`docs/one-way-doors.md`](docs/one-way-doors.md)**;
  [`scripts/shipped_names.json`](scripts/shipped_names.json) is the
  append-only ledger of shipped and retired names.
- **A change that touches one gets an adversarial review before merge**, by a
  fresh-context agent (never a fork of the author) given only the diff and
  that page. It may be agent-generated: removals stay autonomous. **Done**
  means two consecutive rounds found nothing new of equal or higher severity;
  a round's fix restarts the count. Record it in the PR body under
  `## Adversarial review`, ending with `Adversarial-review: pass <url>` (a
  github.com or claude.ai link).
- **CI enforces the name surfaces, some manifest, path and `.gitattributes`
  changes, and the evals-loop PR limits** (`scripts/check_one_way_doors.py`, in
  the required `pytest` job; the list is in that page's "What CI enforces"). After a body edit,
  re-run the job: it reads the body from the API.
- **`merge-gate` is the required check only a pull request into `main` can
  report.** Its job name in `ci.yml` is an expression, on purpose: do not
  replace it with a plain string, and add a new required `ci.yml` job to its
  `needs`. `ci.yml`'s `recheck-open-prs` job (pushes to `main` only, not
  required) may restart checks on open pull requests by itself.
- `_agent-guidance`'s nightly consumer lock bump carries a merged removal or
  rename to every consumer; a bump that drops a skill key waits for the same
  review (`_agent-guidance`'s `scripts/bump-consumer-locks.sh`).

### Privacy: invented data only

- This is a public repo, and its predecessor was retired because its history
  carried personal data (ADR 0013). Examples, fixtures, docs, commit messages
  and PR text use **invented data only** — `example.com`, fictional names,
  `<user>` placeholders — never real personal details, usernames, hostnames,
  or account/org/session IDs.
- The fleet's required `agent-checks` job does the privacy scan against the
  `PRIVACY_DENYLIST` repository secret (this repo has no privacy job of its
  own). Never commit the list. A fork pull request only warns, and nothing
  rescans the whole tree ([details](docs/evidence/agents-md-history-narratives.md)).
- Run it locally with `PRIVACY_DENYLIST_FILE=<path outside the repo>`: the
  pre-push hook checks ref names and commit messages, and
  `bash .githooks/agent-checks ci <base> <head>` runs the CI scan.
- The PR template (`.github/pull_request_template.md`) carries the
  invented-data checkbox; tick it only after checking.

### Skill changes get recorded, and evals gate them

The method (instrument classes, fixture mining, harness rules) is skills-evals'
`DESIGN.md`, "Scaling to the registry"; these are the hooks that live here:

- **Every skill-content change appends an entry to
  [`docs/skill-impact.md`](docs/skill-impact.md)** — creations, edits,
  renames, removals, and **rejected proposals** — in the same PR as the
  change (for a rejection, a follow-up commit linking the closed PR).
- **Graduation gate:** a skill graduating into this registry ships with at
  least one eval fixture in skills-evals (`evals/<skill>/`), and the
  graduation PR's definition of done includes a green `with_skill` arm.
- **Touch gate:** a PR that edits an existing SKILL.md either runs that
  skill's eval (report exit code and counts) or adds its first fixture.
  Skills in DESIGN.md's deliberate-non-coverage table are exempt — the
  table is the record of why.
- **`claude plugin eval` is not this gate**
  ([why](docs/evidence/agents-md-history-narratives.md)).
- **A new or touched skill adds a `PURPOSE.md` beside `SKILL.md`** mapping
  it to the incidents/patterns that motivated it — maintenance context only,
  never loaded at inference. Do **not** mass-backfill `PURPOSE.md` across
  untouched skills: every added file moves that skill's digest, which stales
  `skills.lock` in every consumer until re-pinned. On-touch only.
- **CI enforces the above.** `scripts/check_skill_gates.py`, in the required
  `pytest` check, fails a PR whose created, edited or removed SKILL.md lacks a new impact
  entry, a PURPOSE.md or an Eval line in an accepted form, and keeps
  `docs/skill-impact.md` append-only. The accepted `Eval:` forms are under "Rules" in that file and in
  the script's docstring.
- **A rename is a removal plus a creation to that check** unless the basename
  is unchanged: a renamed skill needs a `remove` entry for the old name, a
  `create` entry and a `PURPOSE.md` for the new one, and the old name kept in
  `scripts/shipped_names.json`.
- **A number a skill tells an agent to act on has its basis in
  `PURPOSE.md`:** the data, the rule and the date it was derived, or the
  owner's decision and its date. With neither it is a guess; derive it or
  drop it.

### Eval-protected skills take correctness fixes only

The required `pytest` job runs `_agent-guidance`'s `scripts/eval-protected.js`
([ADR 0034](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0034-the-eval-protection-gate-runs-in-required-ci.md)),
checked out at a pinned commit; the one-way-door check runs once more after it.
A PR that edits a skill directory whose skill the public explorer shows as
`keep`, or as having runs on its current text, fails unless its body has
`Correctness fix: <skill> — <class>: <what was wrong>` (class `wrong-command`,
`broken-path`, `contradiction` or `safety-gap`). Any edit restarts that skill's
eval evidence; a wording change goes through skills-evals' improve lane
instead, whose bot-opened `eval-improve/`, `retire-skill/` and `draft-skill/`
PRs are exempt. After adding the line, re-run the check: it reads the body from
the API.

### The Windows suite runs in shards

`pytest-windows`, a required check, runs no tests: it passes only when every
leg of `ci.yml`'s `pytest-windows-shard` matrix succeeded. The legs are
deliberately **not** required checks: a required context that nothing reports
blocks every pull request. The shard count lives in two places that must agree,
`matrix.shard` and `PYTEST_SHARD_TOTAL` (`scripts/test_ci_workflow.py` pins
it). Do not give `pytest-windows` a `name:`, a matrix, a `concurrency:` block
or a timeout. One shard locally:
`PYTEST_SHARD_INDEX=0 PYTEST_SHARD_TOTAL=4 python3 -m pytest scripts/ plugins/*/skills/*/tests/ plugins/*/skills/*/scripts/ -q`.

### Workflow edits

Adding a workflow, changing its steps, or moving a file one depends on: check that every `pull_request`/`push` workflow still filters on its salient paths.

### Action pins

Workflows name third-party actions by release tag, locked to commits in [`.github/workflows/actions.lock`](.github/workflows/actions.lock) ([ADR 0024](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0024-actions-pin-through-lockfiles.md); checked by the `pytest` job's "Verify action lockfile" step). Write the exact tag by hand, regenerate with `gh actions-lock --no-narrow`, and commit both files; review an `actions.lock` diff as you would a SHA pin. Fix a stale or moved pin of the fleet's own actions with `gh actions-lock --accept-moved`, which accepts every moved entry: revert any third-party entry whose commit changed while its tag did not and send that tag to the owner, never accepted, then run the skill's history check on every entry it changed that you keep, and the 7-day rule on any third-party one (`/adam-coding-anywhere:pinning-github-actions`); review the diff. A `reachability-unknown` failure means the GitHub API was unreachable: re-run. Cross-repo reusable workflows (`jobs.<id>.uses`) are not locked, so they take a full commit SHA (`Adam-S-Daniel/cms-platform` refs excepted); a test enforces it.
