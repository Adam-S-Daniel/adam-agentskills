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
reviewed change (an example is in
[`docs/evidence/agents-md-history-narratives.md`](docs/evidence/agents-md-history-narratives.md)).
This marketplace has no `renames` map, so a plugin name is a one-way door once
it is enabled anywhere.

### Plugin runtime review: never approve it

A pull request that changes how a plugin runs code (hooks, a package install,
plugin settings, a script a hook calls) waits on the `plugin-runtime-review`
environment ([ADR 0016](docs/decisions/0016-open-plugin-folders-and-gate-runtime-changes-on-owner-approval.md)).
**Never approve a `plugin-runtime-review` deployment**, even though the
owner's token would let you. When a pull request is waiting on it, give the
owner the `plugin-runtime-approval` job page on the CURRENT head,
`https://github.com/<owner>/<repo>/actions/runs/<run_id>/job/<job_id>`, and
wait. The workflow, `.github/workflows/plugin-runtime-review.yml`, has no
`paths:` filter because its check is required; whether a change is salient is
decided in its `detect` job.

Two changes do not wait (ADR 0016, its "two changes" update): a file listed in
[`scripts/plugin_runtime_upstream_copies.json`](scripts/plugin_runtime_upstream_copies.json)
whose bytes equal its upstream branch tip (the bundled
`fleet-guidance.md` fallback is the one listed, so copy it from `_agent-guidance`'s current
`main` or it gates), and an `actions.lock` change that leaves every entry for
the actions `plugin-runtime-review.yml` uses untouched. The list takes `.md`
files only; a bundled script always waits. In that lockfile change, every
`adam-s-daniel/*` entry added or moved must be confirmed by GitHub as a
published, immutable, non-prerelease release whose commit is on the action's
default branch, or it waits with `own-action-unverified`. The gate also
re-reads the pull request after listing its files and fails closed when the
head, base or base branch has moved, or the base is not the default branch, so
a pull request into any other branch always waits.

A Dependabot bump of the actions `plugin-runtime-review.yml` itself uses does
not wait either (ADR 0016, its Dependabot update), so third-party bumps land
unreviewed after the cooldown as the fleet policy wants: every commit must be
Dependabot's, committed and signed by GitHub (`web-flow`), the workflow may
change only on its `uses:` lines, and GitHub must confirm each new pin's
repository, that its tag is at the locked commit, and that it is a higher,
published, non-prerelease release at least 7 days old. Otherwise it waits with
`dependabot-bump-unverified`.

It runs only on `pull_request_target`, which GitHub blocks by default on public
repos. An Actions event policy declared in repo-settings'
`fleet.yml` allows that event for this one workflow file
([repo-settings ADR 0009](https://github.com/Adam-S-Daniel/repo-settings/blob/main/docs/decisions/0009-allow-pull-request-target-with-a-workflow-scoped-policy-owned-by-name.md)).
The policy's `allowed_events` is an allowlist, so **a trigger added to this
workflow, or a rename of the file, must be mirrored in that policy first**.
Otherwise its runs are blocked and every pull request here becomes
unmergeable.

`.github/workflows/plugin-runtime-review-cleanup.yml` cancels the gate's runs
left `waiting` on a pull request's superseded heads. It runs on
`pull_request_target` type `synchronize` only, with `actions: write`, and cancels
a run only when it is older than its own run and on neither the pushed head nor
the pull request's live head, so it never leaves a cancelled run owning
`plugin-runtime-approval`. It is **not a required check**, on purpose: it is
housekeeping, and a required context a skipped cleanup never reported would
block every merge. repo-settings' `fleet.yml` holds a separate Actions event
policy for this file, so a new trigger here must be added there first.
`scripts/test_plugin_runtime_cleanup.py` pins every condition.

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

The fleet-guidance hook (`plugins/adam-anything-anywhere/hooks/fleet-guidance/`, wired in that plugin's `hooks/claude-code.json`) is [ADR 0023](docs/decisions/0023-deliver-the-fleet-guidance-from-a-plugin-hook-that-fetches-it.md). It is Claude-only: at session start it fetches `_agent-guidance`'s `main` HEAD commit with a commit-only git fetch and `base.md` at that commit from `raw.githubusercontent.com`, and installs it through the bundled `fleet-memory.sh`. It never reads the project directory. A claude.ai project thread cannot read the installed file, so `emit-context.sh` prints it there as session context, in three parts, and nowhere else (`scripts/test_fleet_guidance_context.py`). `fleet-memory.sh` and the bundled `fleet-guidance.md` fallback are verbatim copies from `_agent-guidance`, refreshed only in a pull request and never edited here; a refresh of the script waits on the plugin runtime review, and a refresh of the fallback to current `main` does not.

The write-marker hook (`plugins/adam-anything-anywhere/hooks/github-write-marker/github-write-marker.sh`, wired as a `PreToolUse` hook on the shell and GitHub MCP tools in that plugin's harness-agnostic `hooks/hooks.json`, so Claude Code and Codex both run it) enforces the fleet guidance's agent-marker rule: it blocks (exit 2) a GitHub issue, PR, comment or review write whose body lacks `on behalf of @Adam-S-Daniel`, and any APPROVE review. It also blocks a GitHub write (including a `git push` ref name) that holds a term from the privacy denylist (`PRIVACY_DENYLIST_FILE`, else `~/.config/privacy-denylist.txt`) or this machine's account or host name, naming only the field and pattern number. It is a verbatim copy of `_agent-guidance`'s `.claude/hooks/github-write-marker.sh` under the same refresh rule; `scripts/test_github_write_marker_hook.py` pins what it blocks and what it never blocks.

The cloud-safety hooks (`plugins/adam-anything-anywhere/hooks/cloud-safety/`, wired as Claude-only `PreToolUse` hooks in that plugin's `hooks/claude-code.json`) block (exit 2) two things an agent cannot take back: switching off a scheduled task (`mcp__*__update_trigger` with `enabled` false, or `RemoteTrigger` `update` with `body.enabled` false), which only the owner can switch back on, and a secret-looking name or value in a cloud environment's `set_environment_variables` (`create_environment`, `update_environment`, `update_trigger`), which every session in it can read. They never print a value, fail open on input they cannot parse, and leave `delete_trigger` and a routine's own `pause_this_routine` alone. `scripts/test_cloud_safety_hooks.py` pins both rules.

### Operational gotchas

- **The ADR 0013 layout is data, not test source.** Which skills each plugin
  ships is pinned in [`scripts/plugin_layout.json`](scripts/plugin_layout.json)
  and read by `scripts/test_check_consistency.py`; a second test holds the file
  to one canonical serialization (`json.dumps(doc, indent=2)` plus a trailing
  newline, plugins and skills sorted). Adding or removing a skill updates that
  file in the same change, by hand or with a JSON parser — skills-evals'
  `scripts/retire_skill.py` edits it that way so a skill-removal pull request
  can pass these checks with no human edit. Do not re-inline the table.
- Eval skill installs need the nested path: copy `plugins/<plugin>/skills/<skill>/`
  into `.claude/skills/<skill>/`. Copying the outer plugin directory buries
  `SKILL.md` and the skill silently never loads.
- A path setting that accepts only absolute or `~/` paths
  (`autoMemoryDirectory` is one) cannot name a checkout portably. Don't assume a `~/repos/<name>` path resolves
  identically on every machine just because repos "live at `~/repos/<name>` everywhere" — the fleet
  guidance's "Workstation layout" section (Windows `D:\repos\<owner>\<repo>`,
  WSL `~/repos/<repo>`) is the counterexample (the sync-skills failure it caused is in the evidence
  file linked above). Check the resolved path on the machine in front of you;
  never encode a repo location as a constant.
- After a plugin move or rename, expect a one-time
  `claude plugin install <plugin>@adam-agentskills` per machine (plugin cache
  miss).
- `_agent-guidance`'s `scripts/sync.sh` (the sync that delivers this file's
  managed block; this repo has no `sync.sh` of its own) never force-pushes a
  stale remote `agents-md-sync/update` branch (the push is non-fast-forward and
  it deliberately won't override). Recover by opening a PR from the stale branch
  and merging it to free the name, then re-running that sync — don't add
  `--force` to it, it could discard reviewer commits on an open PR.
- This marketplace deliberately has **no `renames` map** (ADR 0013): it is new,
  and the retired `agentskills` registry's plugin names never existed here.
  Adding one would be a one-way door (Claude Code keeps following it,
  append-only), so do not add one to paper over a rename — do not rename.
- After any plugin restructure, re-run `bash setup.sh --owner-machine` on every
  owner machine right away (a plain `bash setup.sh` only removes the skill
  links earlier versions made; it links none since
  [ADR 0017](docs/decisions/0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)).
  If every `git push` from every repo fails on a machine, run
  `setup.sh --owner-machine` once: it removes the global git-config sections
  of the retired sync-skills pre-push hook
  ([ADR 0014](docs/decisions/0014-retire-the-account-zip-upload-channel.md)).
- **`python3 scripts/test_<x>.py` cannot fail, so never verify with it.** This
  is the fleet guidance's "Prove the verifier can fail first" rule. Its
  worked example there is `test_foo.py` (this repo's own deleted example is in
  the evidence file linked above). Repo-specific facts: unless a test
  file ends in an `if __name__ == "__main__"` block that invokes a runner,
  running it directly imports the module and exits 0 having asserted nothing.
  None of the `scripts/test_*.py` files has such a block, so every one is that
  trap.
  Exactly one test file in the repo does not:
  `plugins/adam-non-coding-local/skills/rename-pdfs/scripts/test_extract_pdf_context.py`
  ends with `unittest.main()`, and running THAT one directly really does run
  its tests — which is why the habit to build is naming the runner rather than
  auditing each file for a footer. The one command that actually runs this
  repo's suite is the one CI runs, minus its flags:
  `python3 -m pytest scripts/ plugins/*/skills/*/tests/ plugins/*/skills/*/scripts/ -q`
  (CI adds `-rfEs -n auto --durations=25`, parallel through `pytest-xdist`; the plain form
  is the same tests run serially, so slower),
  and read its result from `$?` directly rather than through a pipe.
- **A hosted session starts with NONE of the dev dependencies**, so that command
  and `scripts/check_skills.py` both fail before they check anything. CI installs
  `requirements-dev.txt` per job; nothing installs it here, and no SessionStart
  hook does either.
  Install it first — and expect the plain form to fail on these images:

  ```bash
  python3 -m pip install --ignore-installed PyYAML -r requirements-dev.txt
  ```

  `--ignore-installed PyYAML` is required: the distro's PyYAML has no installer
  metadata, so without the flag pip refuses and installs nothing else either.
  The pinned wheel then wins on `sys.path`. The acceptance test is never "the
  install exited 0"; it is `python3 -c "import yaml; print(yaml.__version__)"`
  reporting `requirements-dev.txt`'s pinned version, then the canonical gate
  read from `$?` unpiped. A venv also works, at the cost of a
  `PATH`/interpreter decision every later step has to honor. Measurements and
  the reasoning are in the evidence file linked above ("Hosted-session PyYAML
  install measurements").

- **A long background run is not a baseline if you edit while it runs.** The
  suite takes several minutes, and several meta-tests READ THE SOURCE FROM DISK at
  run time rather than from the collected module — `test_every_test_this_repo_cites_by_name_exists`
  is one. Edit during the run and it judges the new tree against the old run,
  so a failure it reports may be from a file the run never started with.
  Take the baseline before editing, or re-run it after — never read one that overlapped the edits.

### The freshness lint runs on a schedule

`scripts/check_skill_freshness.py` checks that every repo file and workflow a
skill cites still exists in the repo it names (skills-evals#661); skills-evals
replaced the evals of reference-heavy skills with it. It reads each cited repo
with a shallow, blob-less `git clone`, so it runs from
`.github/workflows/skill-freshness.yml` (schedule and dispatch, no
`pull_request`/`push` trigger, not a required check) and files or updates one
`Skill freshness lint is failing` issue when it fails. Run it locally the same
way; add `--check-secrets` to check cited secret names with a credential that
can list them (the workflow's token cannot, so it checks files and workflows
only). Which repo a bare path resolves in, and the reasoned waivers, are in
`scripts/skills_freshness.yml`.

### One-way doors get an adversarial round

- **The surface list is [`docs/one-way-doors.md`](docs/one-way-doors.md)**:
  the marketplace name, plugin names (no `renames` map; owner-enabled plugins
  on claude.ai and Desktop drop out), skill basenames and plugin membership
  (lock key `<bundle>/<skill>`, invocation `/<plugin>:<skill>`), the registry's
  identity and layout, reachability of pinned commits, the bootstrap hook and
  lock schema, public history, and records elsewhere keyed by a skill's name.
  [`scripts/shipped_names.json`](scripts/shipped_names.json) is the
  append-only ledger of shipped and retired names (what it covers is in
  that page).
- **A change that touches one gets an adversarial review before merge**, by a
  fresh-context agent (never a fork of the author) given only the diff and
  that page. It may be agent-generated: removals stay autonomous. **Done**
  means two consecutive rounds found nothing new of equal or higher severity;
  a round's fix restarts the count (two of the four rounds that hardened
  `.claude/hooks/skills-bootstrap.sh` found defects the previous fix added).
  Record it in the PR body under `## Adversarial review`, ending with
  `Adversarial-review: pass <url>` (a github.com or claude.ai link).
- **CI enforces the name surfaces.** `scripts/check_one_way_doors.py`, in the
  required `pytest` job, compares the base with the would-be merge result
  and fails when a shipped marketplace, plugin or `<plugin>/<skill>` name
  disappears (removal, rename, move between plugins) or a retired name comes
  back, without that line, and fails an evals-loop PR (`draft-skill/`,
  `eval-improve/`, `retire-skill/`) outside
  [ADR 0021](docs/decisions/0021-automated-skill-changes-merge-without-review.md)'s
  limits or not opened by the App [`scripts/loop_prs.json`](scripts/loop_prs.json)
  names. The other surfaces rely on the review alone. After a body edit,
  re-run the job: it reads the body from the API.
- **`merge-gate` is the required check only a pull request into `main` can
  report** (#137). Its job name in `ci.yml` is an expression, on purpose:
  on any other base or event it reports under another name, so a second pull
  request from the same head into an older branch cannot turn the required
  context green. Do not replace the name with a plain string, and add a new
  required `ci.yml` job to its `needs`. After a push to `main` that changes
  what the one-way-door check reads, `ci.yml`'s `recheck-open-prs` job re-runs
  `pytest` on every open pull request, so expect checks on an open pull
  request to restart by themselves. It runs on pushes to `main` only, so it
  shows as skipped on pull requests and is not a required check.
- **Two automatic paths cross these doors.** The evals loop's PRs merge by
  auto-merge; improvements and new skills lose no name, and a removal carries
  the review line written by skills-evals' removal reviewer. `_agent-guidance`'s
  nightly consumer lock bump carries a merged removal or rename to every
  consumer, and a bump that drops a skill key waits for the same review
  (`_agent-guidance`'s `scripts/bump-consumer-locks.sh`).

### Privacy: invented data only

- This is a public repo, and its predecessor was retired because its history
  carried personal data (ADR 0013). Examples, fixtures, docs, commit messages
  and PR text use **invented data only** — `example.com`, fictional names,
  `<user>` placeholders — never real personal details, usernames, hostnames,
  or account/org/session IDs.
- The fleet's `agent-checks` job (a required check, `.github/workflows/agent-checks.yml`,
  running the synced `.githooks/agent-checks`) covers privacy: it scans each
  pull request's and push's added lines, commit messages and identities,
  branch name, and pull request title and body against the `PRIVACY_DENYLIST`
  repository secret, and prints only the place and a pattern number, never the
  matched text. Never commit the list. This repo has no privacy job of its
  own. A run with no secret (a fork pull request) warns instead of failing,
  and nothing rescans the whole tree, so a pattern added to the secret checks
  only changes made after it.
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
  change (for a rejection, a follow-up commit linking the closed PR). Git
  records what landed; that file records motivation, eval result, and what
  was tried and turned down, which is the part the next session cannot
  re-derive.
- **Graduation gate:** a skill graduating into this registry ships with at
  least one eval fixture in skills-evals (`evals/<skill>/`), and the
  graduation PR's definition of done includes a green `with_skill` arm.
- **Touch gate:** a PR that edits an existing SKILL.md either runs that
  skill's eval (report exit code and counts) or adds its first fixture.
  Skills in DESIGN.md's deliberate-non-coverage table are exempt — the
  table is the record of why.
- **`claude plugin eval` is not this gate** (no scriptable grader; assessment
  in the evidence file linked above).
- **A new or touched skill adds a `PURPOSE.md` beside `SKILL.md`** mapping
  it to the incidents/patterns that motivated it — maintenance context only,
  never loaded at inference. Do **not** mass-backfill `PURPOSE.md` across
  untouched skills: every added file moves that skill's digest, which stales
  `skills.lock` in every consumer until re-pinned. On-touch only.
- **CI enforces the above.** `scripts/check_skill_gates.py`, run in the
  required `pytest` check, fails a PR whose created, edited or removed
  SKILL.md lacks a new impact entry, a PURPOSE.md or an Eval line in an
  accepted form, and keeps `docs/skill-impact.md` append-only. The accepted
  forms are under "Rules" in that file and in the script's docstring.
- **A rename is a removal plus a creation to that check.** It pairs a move
  only when the basename is unchanged, so a renamed skill needs a `remove`
  entry for the old name, a `create` entry and a `PURPOSE.md` for the new
  one, and the old name kept in `scripts/shipped_names.json`.
- **A number a skill tells an agent to act on has its basis in
  `PURPOSE.md`:** the data, the rule and the date it was derived, or the
  owner's decision and its date. With neither it is a guess; derive it or
  drop it (one skill shipped a 15-minute limit nothing supported, and the
  data put it at 8).

### Eval-protected skills take correctness fixes only

The required `pytest` job ends with `_agent-guidance`'s `scripts/eval-protected.js`
([ADR 0034](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0034-the-eval-protection-gate-runs-in-required-ci.md)),
checked out at a pinned commit. A PR that edits a skill directory whose skill the
public explorer shows as `keep`, or as having runs on its current text, fails
unless its body has `Correctness fix: <skill> — <class>: <what was wrong>`
(class `wrong-command`, `broken-path`, `contradiction` or `safety-gap`). Any edit
restarts that skill's eval evidence; a wording change goes through skills-evals'
improve lane instead, whose bot-opened `eval-improve/`, `retire-skill/` and
`draft-skill/` PRs are exempt. After adding the line, re-run the check: it reads
the body from the API.

### The Windows suite runs in shards

`pytest-windows`, a required check, runs no tests: it passes only when every
leg of `ci.yml`'s `pytest-windows-shard` matrix succeeded. The legs report as
`pytest-windows-shard (N)` and are deliberately **not** required checks: a
matrix leg's context changes whenever the matrix does, and a required context
that nothing reports blocks every pull request. The shard count lives in two
places that must agree, `matrix.shard` and `PYTEST_SHARD_TOTAL`
(`scripts/test_ci_workflow.py` pins it); `conftest.py` keeps the tests whose
node id hashes to the leg's index and ends the run on a value it cannot use.
Do not give `pytest-windows` a `name:`, a matrix, a `concurrency:` block or a
timeout. One shard locally:
`PYTEST_SHARD_INDEX=0 PYTEST_SHARD_TOTAL=4 python3 -m pytest scripts/ plugins/*/skills/*/tests/ plugins/*/skills/*/scripts/ -q`.

### Workflow edits

Adding a workflow, changing its steps, or moving a file one depends on: run `/adam-coding-anywhere:workflow-path-audit` first, so every `pull_request`/`push` workflow keeps filtering on its salient paths.

### Action pins

Workflows name third-party actions by release tag; [`.github/workflows/actions.lock`](.github/workflows/actions.lock) locks each tag to an exact commit, and the runner runs the locked commit even when it disagrees with the tag. The `pytest` job's "Verify action lockfile" step is the shared action [`Adam-S-Daniel/verify-actions-lock`](https://github.com/Adam-S-Daniel/verify-actions-lock); it runs only when a PR touches workflow dependencies and fails on any `--verify` finding except `cooldown-config-ignored` (dependabot.yml's cooldown `exclude`, which the tool ignores). It is not the only guard: the runner rejects forged pins, and GitHub's Require lockfile policy is on. Write the exact tag by hand, regenerate with `gh actions-lock --no-narrow`, and commit both files; review an `actions.lock` diff as you would a SHA pin. A stale or moved pin is fixed with `gh actions-lock --accept-moved`; review the diff. A `reachability-unknown` failure means the GitHub API was unreachable: re-run. Cross-repo reusable workflows (`jobs.<id>.uses`) are not locked, so they take a full commit SHA (`Adam-S-Daniel/cms-platform` refs excepted); a test enforces it. Fleet rule: [ADR 0024](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0024-actions-pin-through-lockfiles.md).
