# History moved out of AGENTS.md

Dated incident narratives that `AGENTS.md` used to carry inline. They explain
why a rule exists; they give an agent nothing to do, so `AGENTS.md` keeps the
rule and a one-clause pointer here (prompt-audit issue #56, 2026-10). Nothing
was dropped.

## Skill rename before upload or lock

`launch-wsl-claude-session` became `launch-top-level-claude-session` on
2026-09-25, before it had been uploaded or locked.

## Hardcoded `~/repos/<name>` broke sync-skills

That assumption once broke sync-skills: it guessed `~/repos/<name>` ahead of
the checkout it was actually running from, a decoy outranked the real clone,
and `--all` enumerated nothing.

## The deleted `test_account_zip_selection.py` example

This repo's own earlier example of a test that cannot fail,
`test_account_zip_selection.py`, left base.md when it was condensed and was
deleted with the account-zip channel (ADR 0014). The fleet guidance's worked
example is `test_foo.py`.

## Hosted-session PyYAML install measurements

- Measured on `remote_mobile`, 2026-08-25: without `--ignore-installed
  PyYAML`, pip refuses with `Cannot uninstall PyYAML 6.0.1, RECORD file not
  found. Hint: The package was installed by debian.` and installs nothing
  else either.
- Verified 2026-08-30 on a hosted session that started with `yaml` at
  Debian's 6.0.1 and `pytest`, `jsonschema` and `markdown_it` all absent: pip
  lands the pinned wheel in `/usr/local/lib/python3.11/dist-packages`, Debian's
  lives in `/usr/lib/python3/dist-packages`, the former precedes the latter on
  `sys.path`, `import yaml` gives 6.0.3 (`requirements-dev.txt`'s pin), and the
  full suite was green (1943 passed, 11 skipped; counts change every PR).

- Reasoning moved from AGENTS.md: a hook that installed only the three
  genuinely missing modules would exit 0 and look correct while leaving the
  session testing against Debian's unpinned PyYAML 6.0.1, so the acceptance
  test checks the imported version, not the install's exit code. A venv is the
  other measured-good answer; `--break-system-packages` was not tried.

## Dangling test citation during a long run

Measured 2026-08-25: a "pre-existing" red in
`test_every_test_this_repo_cites_by_name_exists` turned out to be a dangling
test citation written 90 seconds into the run.

## `claude plugin eval` assessment

skills-evals' `DESIGN.md` ("`claude plugin eval`", assessed 2026-08-30)
decided to monitor Claude Code 2.1.269+'s `claude plugin eval` rather than
wrap it: no scriptable grader, so it cannot host the objective scorers.
Whether to revisit it is the owner's call.

## `autoMemoryDirectory` and machine-dependent paths (the setting is retired here)

- A path setting that accepts only absolute or `~/` paths
  (`autoMemoryDirectory` is one) cannot name a checkout portably. Don't assume a `~/repos/<name>` path resolves
  identically on every machine just because repos "live at `~/repos/<name>` everywhere" — the fleet
  guidance's "Workstation layout" section (Windows `D:\repos\<owner>\<repo>`,
  WSL `~/repos/<repo>`) is the counterexample (the sync-skills failure it caused is in the evidence
  file linked above). Check the resolved path on the machine in front of you;
  never encode a repo location as a constant.

## Why a skill-removal pull request can edit the layout file

file in the same change, by hand or with a JSON parser — skills-evals'
  `scripts/retire_skill.py` edits it that way so a skill-removal pull request
  can pass these checks with no human edit. Do not re-inline the table.

## The one test file that does run directly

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
  auditing each file for a footer.

## Why each skill change is recorded

change (for a rejection, a follow-up commit linking the closed PR). Git
  records what landed; that file records motivation, eval result, and what
  was tried and turned down, which is the part the next session cannot
  re-derive.

## The unsupported skill limit

- **A number a skill tells an agent to act on has its basis in
  `PURPOSE.md`:** the data, the rule and the date it was derived, or the
  owner's decision and its date. With neither it is a guess; derive it or
  drop it (one skill shipped a 15-minute limit nothing supported, and the
  data put it at 8).

## What the privacy scan covers

- The fleet's `agent-checks` job (a required check, `.github/workflows/agent-checks.yml`,
  running the synced `.githooks/agent-checks`) covers privacy: it scans each
  pull request's and push's added lines, commit messages and identities,
  branch name, and pull request title and body against the `PRIVACY_DENYLIST`
  repository secret, and prints only the place and a pattern number, never the
  matched text. Never commit the list. This repo has no privacy job of its
  own. A run with no secret (a fork pull request) warns instead of failing,
  and nothing rescans the whole tree, so a pattern added to the secret checks
  only changes made after it.

## What the lockfile verify step tolerates

The `pytest` job's "Verify action lockfile" step is the shared action [`Adam-S-Daniel/verify-actions-lock`](https://github.com/Adam-S-Daniel/verify-actions-lock); it runs only when a PR touches workflow dependencies and fails on any `--verify` finding except `cooldown-config-ignored` (dependabot.yml's cooldown `exclude`, which the tool ignores). It is not the only guard: the runner rejects forged pins, and GitHub's Require lockfile policy is on.
