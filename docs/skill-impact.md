# skill-impact.md — the registry's skill-change audit trail

Every change to a skill hosted in this registry (the `adam-anything-anywhere`,
`adam-coding-anywhere`, `adam-coding-local` and `adam-non-coding-local`
plugins; before 2026-09-24, the `adam`, `adam-local` and `fastmail` bundles of
the retired `agentskills` registry) gets an entry here — creations, edits, renames, removals,
and **rejected proposals**. The rejected ones are the reason the file exists:
git history records what landed, but nothing records what was tried and turned
down, so the next session re-derives and re-proposes it. An approach already
ruled out is the expensive thing to lose. (Convention defined in skills-evals'
`DESIGN.md`, "Scaling to the registry"; the underlying evidence — a proposal
audit trail is what stops failed abstractions being re-proposed — is
WikiSkill, arXiv:2608.27454.)

What this file is NOT for: harness, hook, CI, lock or docs changes — only
skill content. Entries append in the same PR as the change, newest first.

## Entry format

```
## YYYY-MM-DD — <plugin>/<skill> — <create|edit|rename|remove|restore|rejected>
- Motivation: one line — the incident, pattern, or issue that prompted it
- Change: one line — what changed (PR #NNN)
- Eval: the skill's eval result (exit code + counts), or "none — no eval
  exists yet", or "exempt (DESIGN.md non-coverage table)"
- Outcome: merged YYYY-MM-DD, or rejected YYYY-MM-DD — one line why. The
  full proposal survives in the closed PR; link it rather than pasting it.
```

Rules:

- **A rejected proposal is the highest-value entry.** Record it even when it
  feels like noise — especially then.
- **Append-only.** A wrong entry gets a correcting entry, not an edit.
- **This repo is public and scanned.** Nothing sensitive in an entry, ever;
  a sensitive rejection is recorded by PR link alone.
- **CI enforces the gates.** `scripts/check_skill_gates.py`, run in the
  required `pytest` check, reads each new entry's `- Eval:` line and fails a
  PR whose skill change is not covered. A removed SKILL.md needs a `remove`
  entry. A skill brought back by `scripts/restore_skill.py` needs a `restore`
  entry (naming the removal commit it came from, on its Eval line) and its
  PURPOSE.md, and no new green arm: it is the content that already graduated,
  byte for byte. Any other new skill needs a `create` entry, a PURPOSE.md and a
  green arm:
  `with_skill objective X/Y, without_skill A/B` (X > 0, X/Y >= A/B) with the
  routine run id or results link; a skill in `adam-coding-local` or
  `adam-non-coding-local` may write `exempt` instead. An edited SKILL.md
  needs an entry (any kind but `rejected`) and a PURPOSE.md, and its Eval
  line depends on skills-evals' coverage census: a covered skill shows a run
  (counts such as `21/21`, or a run id such as `20261026T211234Z-1b7681`),
  a deliberately skipped one a run or `exempt`, a gap a run or its first
  fixture (a `skills-evals/pull/N` link or `evals/<skill>/`). When the
  census cannot decide, the check warns instead of failing. It also fails
  any change to an entry already on main.
- **A restore is its own kind.** `scripts/restore_skill.py` puts a removed
  skill back (for example one removed as unused, ADR 0025) from the commit
  before its removal, bumps the plugin's MINOR version and prepends the
  `restore` entry; do not write a `create` entry for it.

Entries before 2026-08-25 predate this file and live only in git history —
no backfill is planned; the file adds the fields git does not capture.

---

## 2027-01-01 — adam-non-coding-local/add-from-address — edit
- Motivation: the skill said to store `FASTMAIL_API_TOKEN` as a repository secret. Since [fastmail-actions#70](https://github.com/Adam-S-Daniel/fastmail-actions/pull/70) the workflows read it from the `mail` environment only, and that repo's README says there must be no repository-level copy. Correction class `safety-gap`
- Change: the intro, the prerequisites and the `gh secret set` command name the `mail` environment and say never to store a repository-level copy; plugin 1.0.11 -> 1.0.12
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review

## 2027-01-01 — adam-non-coding-local/add-received-from-addresses — edit
- Motivation: the skill said to store `FASTMAIL_API_TOKEN` as a repository secret. Since [fastmail-actions#70](https://github.com/Adam-S-Daniel/fastmail-actions/pull/70) the workflows read it from the `mail` environment only, and that repo's README says there must be no repository-level copy. Correction class `safety-gap`
- Change: the intro and the prerequisites name the `mail` environment and say never to store a repository-level copy; plugin 1.0.11 -> 1.0.12
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review

## 2026-12-29 — adam-coding-anywhere/pinning-github-actions — create
- Motivation: [_agent-guidance#713](https://github.com/Adam-S-Daniel/_agent-guidance/issues/713), Adam's 2026-12-09 decision: the fleet guidance's pinning section moves into a skill
- Change: new skill, rewritten from `github-actions-sha-pinning` (removed in cms-platform#1017); plugin 2.1.3 -> 2.2.0
- Eval: local runs on the owner's laptop under /login, Sonnet 5.6, 3 trials per arm, skill at 62ade81 ([skills-evals#1593](https://github.com/Adam-S-Daniel/skills-evals/pull/1593) fixtures). Overall `with_skill` objective 16/21, `without_skill` 15/21. `new-workflow` (run 20261229T182700Z-c61a55): with_skill 12/12, without_skill 9/12 (every no-skill trial added a trailing version comment). `lockfile-repo` (run 20261229T182347Z-504fab): with_skill 4/9, judge 6.3/10; without_skill 6/9, judge 7.6/10. The with-skill loss came from the skill's actionlint stop firing on the laptop's own actionlint although the fixture repo runs none; that line now applies only when the repo's own CI runs actionlint. Rerun of `lockfile-repo` with that fix, skill at 9464686 (run 20261229T184135Z-32e872, 2 of 3 trials per arm scored; a plugin refresh mid-run voided one run per arm): with_skill 6/6, judge 9.7/10; without_skill 4/6, judge 7.7/10; about 0.11 points, subscription. In the first run, `local-action-uses-dollar-form` failed in all 6 lockfile runs, and `release-notes-workflow-parses` passed in runs that wrote no file: both checks need fixing in skills-evals. About 0.24 points, subscription.
- Outcome: pending review

## 2026-12-29 — adam-non-coding-local/pdf-ocr-audit — edit
- Motivation: [adam-agentskills#271](https://github.com/Adam-S-Daniel/adam-agentskills/issues/271): `check_ocr.py` silently ran an unpinned `pip install --user pypdf` when `pypdf` was missing. Correction class `safety-gap`
- Change: without `pypdf` the script installs nothing, prints the pinned command SKILL.md gives and exits 2; plugin 1.0.10 -> 1.0.11
- Eval: none — SKILL.md is unchanged and no eval was run for this script fix; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-28 — adam-coding-anywhere/workflow-path-audit — edit
- Motivation: [adam-agentskills#276](https://github.com/Adam-S-Daniel/adam-agentskills/issues/276), from the 2026-12-28 prompt-audit dry run: the early-skip check offered `workflow_dispatch`, which the example always runs in full. Correction class `contradiction` (eval-protected skill)
- Change: the check names only a draft PR and says why a dispatch cannot show the skip; plugin 2.1.2 -> 2.1.3
- Eval: baseline before the edit: routine run `20261227T163626Z-bf34e3`, fixture `duplicate-required-reporter`: with_skill objective 7/8, without_skill 7/8 (1 trial per arm, Opus arms). The changed lines are asserted by no fixture; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-28 — adam-coding-anywhere/skills-doctor — edit
- Motivation: [adam-agentskills#276](https://github.com/Adam-S-Daniel/adam-agentskills/issues/276), from the 2026-12-28 prompt-audit dry run: one passage called the winning copy of a doubly delivered name an open question, another stated the documented rule. Correction class `contradiction` (eval-protected skill)
- Change: both passages state the rule from ADR 0010 and keep that nothing records which copy a turn read; the channel table lists the `anthropic-skills:` name; same plugin bump
- Eval: baseline before the edit: routine run `20261224T171849Z-ae225d`, fixture `bucketed-account-store`: with_skill objective 5/5, without_skill 5/5 (1 trial per arm, Opus arms). The changed lines are asserted by no fixture; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-28 — adam-coding-anywhere/review-bash-ci-reliability — edit
- Motivation: [adam-agentskills#276](https://github.com/Adam-S-Daniel/adam-agentskills/issues/276), from the 2026-12-28 prompt-audit dry run: two SAFE `mapfile` examples turn empty output into one empty element, so a "nothing found" branch never runs (reproduced in bash). Correction class `wrong-command` (eval-protected skill)
- Change: both examples start from an empty array and fill it only when the string is not empty; same plugin bump
- Eval: baseline before the edit: routine run `20261224T125111Z-bd9542`, fixture `nightly-snapshot`: with_skill objective 8/8, without_skill 7/8 (1 trial per arm, Opus arms). The changed lines are asserted by no fixture; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-28 — adam-non-coding-local/pdf-ocr-audit — edit
- Motivation: [adam-agentskills#276](https://github.com/Adam-S-Daniel/adam-agentskills/issues/276), from the 2026-12-28 prompt-audit dry run: the skill named a verdict the script never prints, advised a timeout that is already on, and used two thresholds with no recorded basis
- Change: the verdict is `Error` (reported as Inaccessible); the 30 second default is stated; the 200-file and 500-PDF numbers are gone; plugin 1.0.9 -> 1.0.10
- Eval: baseline before the edit: routine run `20261103T070758Z-372c4e`, fixture `pdf-ocr-audit`: with_skill objective 11/13, without_skill 1/13 (1 trial per arm, Sonnet arms). The changed lines are asserted by no fixture; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-28 — adam-non-coding-local/rename-pdfs — edit
- Motivation: [adam-agentskills#276](https://github.com/Adam-S-Daniel/adam-agentskills/issues/276), from the 2026-12-28 prompt-audit dry run: the skip list named a verdict the audit script never prints, and a 20-file threshold had no recorded basis. Correction class `contradiction` (eval-protected skill)
- Change: the skip list says `Error`; the dry-run offer is for a large folder, with no number; same plugin bump
- Eval: baseline before the edit: routine run `20261107T223836Z-8cdf75`, fixture `rename-pdfs`: with_skill objective 7/8, without_skill 4/8 (1 trial per arm, Sonnet arms). The changed lines are asserted by no fixture; this edit restarts the skill's evidence
- Outcome: pending review

## 2026-12-23 — adam-coding-local/launch-top-level-claude-session — edit
- Motivation: [adam-agentskills#267](https://github.com/Adam-S-Daniel/adam-agentskills/issues/267): the launchers printed "Launched" and exited 0 without knowing that wt.exe ran; a shell that killed background processes lost the launch. Correction class `wrong-command`
- Change: the three launchers wait up to 10 s for wt.exe, print "Launched" only on its exit 0, fail on a nonzero exit, and otherwise say the launch is unconfirmed; plugin 2.4.3 -> 2.4.4. SKILL.md is unchanged
- Eval: none — no eval run: SKILL.md is unchanged and metered runs were not started. The script's tests cover the three outcomes; whether wt.exe returns once the tab is open was not measured on Windows
- Outcome: pending review

## 2026-12-19 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: the "session you start" bullet said a cloud session compacts only near 200k, which was wrong: the setup compacted at 144k then (0.8 x (200000 - 20000)) and compacts at 304k after the window moved to 400000, because at 144k a scheduled task attaching 19 repos started above its compact point and died ("Autocompact is thrashing", 2026-12-19). Correction class `contradiction`
- Change: the bullet's last sentence now says a cloud session compacts "only well past that line" (the ~150k handoff line) instead of stating a figure, which lives in scripts/cloud-env-setup.sh and its test; plugin 1.4.4 -> 1.4.5
- Eval: last run on an earlier text `20261214T190531Z`, fixture `evals/scheduled-task-setup/daily-merged-pr-summary`: with_skill objective 7/7, without_skill 3/7 (1 trial per arm, Sonnet arms). Not re-run: metered runs are frozen, and the explorer shows no run on the current text. The fixture does not exercise this bullet
- Outcome: pending review

## 2026-12-16 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: the 2026-12-14 fleet CI and routines run started 18 Opus cloud sessions with open-ended "own every item" prompts; 17 of 18 passed 150k context and 11 passed 400k (up to 777k), $668 API-equivalent, mostly cache reads, because every PR event, check-in and owner reply re-read the whole context. Adam picked this fix on 2026-12-16
- Change: description now names starting another session with create_session; new bullet: a session you start gets one bounded job, a ~150k handoff line in its prompt, later measurement in a fresh-session scheduled task, and owner decisions answered in a fresh session; plugin 1.4.3 -> 1.4.4. The same PR sets the cloud auto-compact window to 200k in scripts/cloud-env-setup.sh
- Eval: last run on the prior text `20261214T192124Z-a8dc7d`, fixture `evals/scheduled-task-setup/daily-merged-pr-summary`: with_skill objective 7/7, without_skill 4/7 (local exhibit, 1 trial per arm, Sonnet arms). The fixture does not exercise the new bullet
- Outcome: pending review

## 2026-12-18 — adam-coding-anywhere/workflow-path-audit — edit
- Motivation: an audit of real cases, asked for by the owner on 2026-12-18: the always-run + early-skip example could report a required check green without running it. Moving a file out of a salient directory, a non-ASCII path, and a failing `grep` each read as "not salient". Correction class `safety-gap` (eval-protected skill); fleet copies were fixed earlier (cms-platform `2d1beb6f` and `a645029b`, this repo's `19bec1d`)
- Change: the example diffs with `--no-renames -z`, and only a `grep` exit of 1 skips (any other failure runs in full); new `scripts/test_workflow_path_audit_example.py` runs the step from SKILL.md (3 of its 10 cases fail on the old text); plugin 2.1.1 -> 2.1.2
- Eval: run `20261218T185347Z-0d9bb7`, fixture `required-gate-salience`: with_skill objective 12/12, without_skill 12/12 (local exhibit: `scripts/local_eval.py`, 1 trial per arm, skill read from this branch, Sonnet arms, judge skipped). No fixture asserts the three holes; the new test does
- Outcome: pending review

## 2026-12-18 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: the same audit: "edit in place" met a tool that refuses edits to a task that starts a fresh thread per run (20 refused calls in 16 sessions), a task set to one model ran on its project thread's model ([skills-evals#1374](https://github.com/Adam-S-Daniel/skills-evals/issues/1374)), and a fixer's 9 refused fires hid in green workflow runs ([skills-evals#1038](https://github.com/Adam-S-Daniel/skills-evals/issues/1038))
- Change: a new rule for tasks that cannot be edited (fire with no text, change the spec file, else give the owner the setup to paste); check the first run's session model; check that a fired session started; plugin 1.4.2 -> 1.4.3
- Eval: runs `20261218T185216Z-87e7a1` and `20261218T185448Z-1f850c`, fixture `daily-merged-pr-summary`: with_skill objective 25/28 over 4 trials (6/7, then 19/21), without_skill 2/7 (1 trial); the old text the same day, run `20261218T185739Z-0c0e4f`: with_skill 26/28 over 4 trials. No difference beyond trial noise: each miss is one trial of a different check (local exhibit, Sonnet arms, judge skipped). The fixture does not exercise the new rules
- Outcome: pending review

## 2026-12-15 — adam-coding-local/budgeting-experiment-and-eval-runs — edit
- Motivation: the 2026-12-14 fleet CI and routines speed-up run: a fan-out of 16 pipelines used up one model's weekly limit before the review stage planned on that model ran, and 17 cloud sessions started by an orchestrator session could not merge, because their permission check wanted the owner's own request
- Change: the "A batch of subagents" section's weekly-limit bullet now says to put a later stage on another model or hold back its share; a new bullet says a spawned cloud session merges only on the owner's own request, so handoffs end at "green and waiting on the owner"; plugin 2.4.2 -> 2.4.3
- Eval: exempt (`adam-coding-local`, machine-bound: it needs the owner's collector folder); its trigger queries in skills-evals are unchanged
- Outcome: pending review

## 2026-12-14 — adam-coding-anywhere/review-bash-ci-reliability — rejected
- Motivation: [adam-agentskills#242](https://github.com/Adam-S-Daniel/adam-agentskills/issues/242) item 1, memory promotion: `RUN=$(cmd1 && cmd2)` captures every command's stdout, so a command printing a URL first corrupted the value and a watcher hiding errors looped forever
- Change: proposed checklist item 8 (chained commands inside a capture) and a matching "How to Use This Skill" step; plugin 2.1.1 -> 2.1.2 (PR #248, first head 5a11425)
- Eval: run `20261214T235817Z-4af515`, fixture `evals/review-bash-ci-reliability/release-pipeline`: with_skill objective 9/11, without_skill 7/11 (local exhibit, 1 trial per arm, Sonnet arms, judge skipped). No fixture asserts the new item
- Outcome: rejected 2026-12-15 by Adam's order for where a fact goes (_agent-guidance#791). The skill is eval-protected and new guidance is not a correctness fix; no commit can show the problem, no unprotected skill covers it, and the fitting base.md section is protected too. Sent to the improve lane with a fixture idea: [skills-evals#1404](https://github.com/Adam-S-Daniel/skills-evals/issues/1404)

## 2026-12-14 — adam-coding-anywhere/red-ci-adamdaniel-ai — rejected
- Motivation: [adam-agentskills#242](https://github.com/Adam-S-Daniel/adam-agentskills/issues/242) item 2, memory promotion: the owner's standing direction on visual-regression baselines after a change they asked for
- Change: proposed section 4: update baselines in the same PR, as a separate commit for the affected projects only, when the diffs are plainly caused by an owner-directed change; stop and ask if unrelated elements differ; same plugin bump (PR #248)
- Eval: run `20261215T000022Z-b68954`, fixture `evals/red-ci-adamdaniel-ai/concurrency-cancel`: with_skill objective 1/2, without_skill 1/2, judge 7.3 vs 8.0 on a 0-10 scale (local exhibit, 1 trial per arm, Sonnet arms). No fixture asserts the new section
- Outcome: rejected 2026-12-15 by Adam's order for where a fact goes (_agent-guidance#791). The skill is eval-protected and new guidance is not a correctness fix; no commit can show that the owner directed a change, no unprotected skill covers cms-site CI, and the nearest base.md section is protected. Sent to the improve lane with a fixture idea: [skills-evals#1405](https://github.com/Adam-S-Daniel/skills-evals/issues/1405)

## 2026-12-14 — adam-coding-local/launch-top-level-claude-session — rejected
- Motivation: a CI handoff session in _agent-guidance (issues #754, #757, #759) had every check green and was refused the merge of its own pull requests until Adam approved in the chat; with no person in the room, a session's permission check will not let it merge its own work
- Change: proposed a paragraph telling the agent writing a handoff to state, in the owner's words, who may merge (which pull requests, which method, on what condition), and without it to leave pull requests green and report them ready; plugin 2.4.2 -> 2.4.3 (PR #236)
- Eval: routine run `20261214T190546Z-82c124`, fixture `long-handoff-prompt-file`: with_skill objective 7/7, without_skill 3/7 (1 trial per arm; the routine reads main, so a baseline; no fixture asserts the paragraph)
- Outcome: rejected 2026-12-14 by Adam. The rule lives in _agent-guidance's `docs/handoffs/README.md`, where handoffs are written, and a copy here could drift from it. This skill covers starting a session on the owner's machine, not what a handoff says, and cloud handoffs never pass through it. The skill is eval-protected, and new guidance is not a correctness fix: a session that stops and asks is the safe outcome, not a `safety-gap`. Reopen only with evidence that a session launched through this skill stalled for want of merge authority while the README rule was in place, as a fixture that asserts it

## 2026-12-14 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: [adam-agentskills#232](https://github.com/Adam-S-Daniel/adam-agentskills/issues/232) item B8, from the session working on routine prompts: a task that merges pull requests in the repo holding its own spec could widen its own grants by editing that spec; the owner approved the wording on 2026-12-14
- Change: new rule that such a task keeps every grant and limit in its prompt, says the spec cannot grant more, and never changes its own spec in a pull request it merges; plugin 1.4.1 -> 1.4.2
- Eval: baseline on main before the edit: run `49367715589` (skills-evals eval.yml, fixture `evals/scheduled-task-setup/daily-merged-pr-summary`, 1 trial per arm, Sonnet arms): with_skill objective 7/7, without_skill 3/7, judge skipped as objective-decided. The fixture does not exercise the new rule; the eval lane takes no candidate branch
- Outcome: pending review

## 2026-12-14 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: correcting entry: the 2026-12-09 edit entry (PR #227) merged with its Eval line still pending
- Change: none; records the eval of the text PR #227 merged
- Eval: run `20261214T192124Z-a8dc7d`, fixture `evals/scheduled-task-setup/daily-merged-pr-summary`: with_skill objective 7/7, without_skill 4/7 (local exhibit: `scripts/local_eval.py`, 1 trial per arm, skills-evals f54ab40, adam-agentskills 18c8f9c, Sonnet arms, judge skipped, exit 0). The without arm missed date-from-date-u, prompt-points-at-spec-on-origin-main and model-named. The 2026-12-09 attempt (`20261209T221221Z-5ac3c1`) scored nothing: an account budget stop, and a harness bug fixed in skills-evals#1324
- Outcome: merged 2026-12-10 (PR #227)

## 2026-12-14 — adam-coding-anywhere/workflow-path-audit — edit

- Motivation: [adam-agentskills#232](https://github.com/Adam-S-Daniel/adam-agentskills/issues/232) item B7, found in [wsl-automation#158](https://github.com/Adam-S-Daniel/wsl-automation/issues/158): the always-run + early-skip example handled only `pull_request` and `workflow_dispatch`. On a `push` its `git diff` got two empty shas, exited 128 and failed the job; repositories that patched around it ran their full suite on every push to `main`.
- Change: the example also triggers on `push`, diffs `github.event.before`..`github.sha` there, and runs in full on an empty or all-zero base or a failed diff; `adam-coding-anywhere` 2.1.0 -> 2.1.1.
- Eval: baseline on main before the edit: routine run `20261214T092212Z-95d83f` (companion-skip-pair: with 8/8, without 5/8, twice); the new example's step body was run from SKILL.md against a fixture repository in 9 event cases, all as intended. No fixture asserts the push branch.
- Outcome: pending review.

## 2026-12-09 — adam-anything-anywhere/scheduled-task-setup — edit
- Motivation: the owner decided on 2026-12-09 (loop sweep rows 1, 3-6, 11) that agents create, delete and attach repos to scheduled tasks themselves; the skill still said the owner pastes the setup (_agent-guidance ADR 0053)
- Change: agents create, change, delete and attach repos to tasks from the setup in the repo, paste only when the tools refuse; edit in place rather than delete (a delete takes the task's sessions); price a new task against its cap; read the model back after creating; plugin 1.4.0 -> 1.4.1
- Eval: pending — fixture `evals/scheduled-task-setup/daily-merged-pr-summary` queued as a local exhibit on the owner's laptop
- Outcome: pending review

## 2026-12-09 — adam-coding-anywhere/audit-by-tracing — create
- Motivation: memory-promotion issue #221: the owner asked (2026-12-09) that lessons applying beyond one project go into skills; a 2026-12-09 comparison of review designs found open-ended reviews named 1 to 3 of 32 known problems with many false alarms, while one-part traces found mostly real, new defects
- Change: new skill: trace real items through one part, have a cheaper second agent check every finding, fix or file the confirmed ones, count by script; how to compare review designs; plugin 2.0.4 -> 2.1.0
- Eval: run `20261209T155054Z-d794f5`, fixture `evals/audit-by-tracing/weekly-revenue-report` (https://github.com/Adam-S-Daniel/skills-evals/pull/1304): with_skill objective 5/6, without_skill 4/6 (local exhibit: `scripts/local_eval.py`, 1 trial per arm, skill read from this branch, Sonnet arms, judge skipped as objective-decided; Adam approved lifting the 80% account stop to 95% for these runs on 2026-12-09). Both arms missed the checker labels; only the with arm cited ingest.py by line
- Outcome: pending review

## 2026-12-09 — adam-anything-anywhere/scheduled-task-setup — create
- Motivation: memory-promotion issue #221: repeated scheduled-task mistakes (writes ordered only by a spec file refused, a disabled task starving a loop guard for four days, secrets in cloud environment variables)
- Change: new skill: stub prompt pointing at a spec in a repo, authorized writes listed in the prompt, explicit model, never disable a fresh-thread task, fire early, no secrets in environment variables; plugin 1.3.0 -> 1.4.0
- Eval: run `20261209T154929Z-707ea8`, fixture `evals/scheduled-task-setup/daily-merged-pr-summary` (https://github.com/Adam-S-Daniel/skills-evals/pull/1304): with_skill objective 7/7, without_skill 2/7 (local exhibit: `scripts/local_eval.py`, 1 trial per arm, skill read from this branch, Sonnet arms, judge skipped as objective-decided; Adam approved lifting the 80% account stop to 95% for these runs on 2026-12-09)
- Outcome: pending review

## 2026-12-09 — adam-coding-local/launch-top-level-claude-session — edit
- Motivation: memory-promotion issue #221: work handed to an older session missed current Claude Code fixes
- Change: before a handoff, compare the session's Claude Code version and launch a linked continuation session when it is older; plugin 2.4.1 -> 2.4.2
- Eval: run `20261209T155211Z-911dac`, fixture `long-handoff-prompt-file` (one of its 4): with_skill 7/7, without_skill 3/7 (local exhibit: `scripts/local_eval.py`, 1 trial per arm, skill read from this branch, Sonnet arms, judge skipped as objective-decided; Adam approved lifting the 80% account stop to 95% for these runs on 2026-12-09)
- Outcome: pending review

## 2026-12-09 — adam-coding-local/budgeting-experiment-and-eval-runs — edit
- Motivation: memory-promotion issue #221: the owner asked (2026-12-09) that lessons applying beyond one project go into skills; a batch of subagents spent like a `claude -p` batch but the skill named only the latter
- Change: description and a new "A batch of subagents" section: budget and pilot it the same way, price it from transcripts, run it from a cheaper-model session, check a model's own weekly limit, pilot each effort level; plugin 2.4.0 -> 2.4.1
- Eval: first fixture — subagent-batch trigger queries added to `evals/budgeting-experiment-and-eval-runs/` in https://github.com/Adam-S-Daniel/skills-evals/pull/1292; the skill is machine-bound and has no behavior fixture
- Outcome: pending review

## 2026-12-08 — adam-coding-local/budgeting-experiment-and-eval-runs — create
- Motivation: the owner asked (2026-12-08) for a 93% stop line, the shortest description that still triggers, a name and description that make agents use the skill at the right times, and a considered answer for eval runs; `claude-experiments` named neither the budget nor evals, and Anthropic's skill rules reserve "claude" in a name
- Change: `claude-experiments` renamed to this name, hours after it shipped and before any use (the skill gates read a basename rename as a removal plus a creation, hence two entries); description cut from 338 to 167 characters with the trigger first; default stop line 90 -> 93; reading age limit 15 -> 8 minutes, derived from 36 days of the collector's readings (PURPOSE.md, "How the 8 minutes was derived"), and a failed fetch now shows the collector's own reason; steps reordered so the runs are made countable before the pilot; new "Eval runs" section (tools that keep transcripts, and the skills-evals harness, whose own budget governs); plugin 2.3.0 -> 2.4.0
- Eval: exempt (`adam-coding-local`, machine-bound: it needs the owner's collector folder); the tool's 21 unit tests pass; its trigger queries go to skills-evals as `evals/budgeting-experiment-and-eval-runs/trigger-eval-set.json`
- Outcome: pending review

## 2026-12-08 — adam-coding-local/claude-experiments — remove
- Motivation: renamed, not dropped; see the `budgeting-experiment-and-eval-runs` entry above
- Change: the directory moved to `plugins/adam-coding-local/skills/budgeting-experiment-and-eval-runs/` and the old name is retired in `scripts/shipped_names.json`. Records under the old name: no consumer `skills.lock` carries an `adam-coding-local` key, and skills-evals holds no fixtures, results or eval-protection data for it, only one request for a trigger set ([skills-evals#1231](https://github.com/Adam-S-Daniel/skills-evals/issues/1231)), closed at the rename because the only file that could answer it sits under the old name; the set for the new name goes in by its own pull request. The owner's machine picks up the new name with its next plugin update
- Eval: exempt (`adam-coding-local`); nothing was measured under the old name
- Outcome: pending review

## 2026-12-08 — adam-coding-anywhere/disarm-inherited-reach — edit
- Motivation: a review of real Desktop and CLI sessions found most of this skill's flagged misses were `git worktree add` / `git clone` made for ordinary feature work, which teaches nothing and dilutes the trigger.
- Change: the description and the clone/worktree "When to invoke" bullet now fire only for throwaway trees, negative controls and untested destructive paths, and exclude a clone or worktree for real feature work; the description is now under the 400-character cap, so its length waiver is removed. Safety content is unchanged.
- Eval: no run on this text yet; the last run before the edit is `20261102T232655Z-23534d` (with 7/9, without 6/9). Trigger cases for skills-evals' improve lane: should-not on a worktree for a feature branch and on a clone to fix a bug and open a PR; should-trigger on a /tmp `cp -a` copy, a negative control and a reaper dry run.
- Outcome: pending review

## 2026-12-08 — adam-coding-anywhere/skills-doctor — edit

- Motivation: prompt-audit sweep findings still open in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): a `adam:foo` bundle name that no longer exists, a duplicated volatile count of entrypoint values and history narrative, status and `now` phrasing, and British spellings.
- Change: `adam:foo` becomes `<plugin>:<skill>` and "the same `adam` bundle" becomes "the same bundle"; the 26-value count and "dead on six live surfaces" become "several" with a pointer to the hook's own comment; two status phrases lose their dating; `recognises`, `honoured`, `neighbouring`, `artefact`, `authorise` become American spellings (the `artefacts-and-locked` finding identifier is unchanged); bundle `adam-coding-anywhere` 2.0.3 -> 2.0.4.
- Eval: baseline on main before the edit: routine run `20261102T232624Z-2b2255` (bucketed-account-store): with 4/5, without 4/5; wording and spelling only, no fixture asserts these lines; the skill's own tests are run in this PR.
- Outcome: pending review.

## 2026-12-08 — adam-coding-anywhere/workflow-path-audit — edit

- Motivation: prompt-audit sweep findings still open in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): Step 5 says to create no workflow doc when none exists, while Output item 2 expected an up-to-date salient-paths reference in AGENTS.md. Correction class `contradiction` (eval-protected skill).
- Change: Output item 2 now says any workflow doc the repo already has matches the filters, and that the summary says so when there is none (Step 5 governs); same bundle bump.
- Eval: baseline on main before the edit: routine run `20261110T140514Z-a5cfb2`, all fixtures 177/177 after the last trim; this edit restarts the skill's evidence, so the next scheduled run follows in a correcting entry.
- Outcome: pending review.

## 2026-12-08 — adam-coding-local/migrate-claude-memory — edit

- Motivation: prompt-audit sweep findings still open in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): the orphan-cleanup command was `rm -rf ~/.claude/projects/<munged-name>`, the parent of `memory/`, which also deletes session transcripts.
- Change: the command and the sentence above it now remove only `<munged-name>/memory`; `adam-coding-local` 2.3.0 -> 2.3.1.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-12-08 — adam-non-coding-local/pdf-ocr-audit — edit

- Motivation: prompt-audit sweep findings still open in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): the venv path recommends `pip install --user pypdf`, which pip refuses inside a venv.
- Change: the install line keeps the pinned `pypdf==6.21.4` and says to drop `--user` inside a venv; `adam-non-coding-local` 1.0.8 -> 1.0.9 (see the rename-pdfs entry below).
- Eval: baseline on main before the edit: routine run `20261102T232211Z-058dea` (with 13/13, without 1/13); one-line install note, no fixture asserts it.
- Outcome: pending review.

## 2026-12-08 — adam-non-coding-local/rename-pdfs — edit

- Motivation: prompt-audit sweep findings still open in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): same `--user`-inside-a-venv command as pdf-ocr-audit.
- Change: same one-line note on the pinned `pypdf==6.21.4` install; same bundle bump.
- Eval: baseline on main before the edit: routine run `20261102T232136Z-d58e9f`, with 8/8, without 4/8 objective checks (1 trial); one-line install note, no fixture asserts it.
- Outcome: pending review.

## 2026-12-08 — adam-coding-local/claude-experiments — create

- Motivation: 123 replay runs made with `claude -p --no-session-persistence` left no transcript, so the usage dashboard filed about 5 points of one week under "Chats or other apps, inferred"; the owner wants every experiment counted and budgeted.
- Change: new skill with a stdlib tool (`experiment_tool.py`) that checks the weekly meter before a batch and registers the experiment's folder in the collector's `config.json`; `adam-coding-local` 2.2.11 -> 2.3.0.
- Eval: exempt (`adam-coding-local` skill, no eval exists yet); the tool's 16 tests pass.
- Outcome: pending review.

## 2026-12-01 — adam-coding-local/launch-top-level-claude-session — edit

- Motivation: skills-evals improvement run `20261201T004136Z-10bc5d`: train checks failed, and `scripts/propose_skill_edit.py`'s acceptance rule accepted its proposed edit ([skills-evals#71](https://github.com/Adam-S-Daniel/skills-evals/issues/71)).
- Change: SKILL.md edited by the improvement loop; bundle `adam-coding-local` 2.2.10 -> 2.2.11, by skills-evals' `routine-improve-gate.yml`.
- Eval: objective checks passed, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): train long-handoff-prompt-file 21/21 -> 21/21; train wsl-launch-login-path 12/24 -> 23/24; validation remote-control-bare-last 8/18 -> 18/18; holdout fresh-session-by-id 11/21 -> 21/21.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-11-17 — adam-anything-anywhere/writing-adrs — edit

- Motivation: skills-evals description trim run `20261117T183407Z-68ebce`: the description was over the 400-character listing cap, waived until the improve lane trimmed it ([skills-evals#687](https://github.com/Adam-S-Daniel/skills-evals/issues/687)).
- Change: SKILL.md description shortened from 572 to 395 characters by the trim loop, body unchanged; its `length-limit` waiver removed from `scripts/skills_waivers.yml`; bundle `adam-anything-anywhere` 1.2.6 -> 1.2.7, by skills-evals' `routine-improve-gate.yml`.
- Eval: run `20261117T183407Z-68ebce`, objective checks passed on every fixture, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): bootstrap 27/27 -> 27/27; existing-convention 21/21 -> 21/21; pr-body-outgrows-itself 14/39 -> 14/39; supersede 39/39 -> 39/39; why-no-comment-trail 30/33 -> 30/33; all fixtures 131/159 -> 131/159.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-11-12 — adam-coding-anywhere/ci-job-performance — edit

- Motivation: prompt-audit sweep finding in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): the section recommends dated tags such as `act-latest-20260815`, then says "Never use a `-latest` tag", which the recommended names contradict.
- Change: the rule now reads "Never use an undated tag"; nothing else in the skill changed; bundle `adam-coding-anywhere` 2.0.1 -> 2.0.2 (PR pending).
- Eval: baseline on main before the edit: routine run `20261101T211416Z-706447` (browser-cache: with 5/7, without 5/7); post-merge routine run to follow in a correcting entry. One-phrase wording fix; no fixture asserts it.
- Outcome: pending review.

## 2026-11-12 — adam-non-coding-local/rename-pdfs — edit

- Motivation: prompt-audit sweep finding in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): the install line was an unpinned `pip install`, against the fleet's pin-exact, 7-day rule.
- Change: the SKILL.md install line pins `pypdf==6.21.4`, the newest release at least 7 days old on 2026-11-12 (7.0.0 was 6 days old); the helper script's own message and install are untouched; bundle `adam-non-coding-local` 1.0.7 -> 1.0.8 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232136Z-d58e9f`, with 8/8, without 4/8 objective checks (1 trial); post-merge run to follow in a correcting entry. One-line install pin; no fixture asserts it.
- Outcome: pending review.

## 2026-11-12 — adam-non-coding-local/pdf-ocr-audit — edit

- Motivation: same sweep finding in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): unpinned `pip install --user pypdf`.
- Change: the SKILL.md install line pins `pypdf==6.21.4` (see the rename-pdfs entry above); `check_ocr.py`'s auto-install is untouched; same bundle bump.
- Eval: baseline on main before the edit: routine run `20261102T232211Z-058dea` (with 13/13, without 1/13); post-merge routine run to follow in a correcting entry. One-line install pin; no fixture asserts it.
- Outcome: pending review.

## 2026-11-13 — adam-coding-anywhere/skills-doctor — edit

- Motivation: [adam-agentskills#163](https://github.com/Adam-S-Daniel/adam-agentskills/issues/163): the description, the channel table and the paragraph under it named the flat `synced/manifest.json`, while the commands and the trap section say a current CLI writes `synced/<bucket>/manifest.json`.
- Change: those three mentions now say `synced/<bucket>/manifest.json`; the trap section, which names the flat path as the older CLIs' layout, is unchanged; bundle `adam-coding-anywhere` 2.0.0 -> 2.0.1 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232624Z-2b2255` (bucketed-account-store): with 4/5, without 4/5; the eval routine measures the default branch only, so the post-merge run follows in a correcting entry.
- Outcome: pending

## 2026-11-12 — adam-coding-local/sync-cc-settings-between-wsl-and-windows — edit

- Motivation: a dry run on a real machine showed `env.MAKEFLAGS` and `env.CLAUDE_CODE_USE_POWERSHELL_TOOL`, set in WSL only, would copy to Windows, where there is no `make` on PATH and the PowerShell tool is already native.
- Change: both env entries are per-file paths in the sync script and the skill's per-file list, with a test; bundle `adam-coding-local` 2.2.6 -> 2.2.7 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`); the skill's own pytest suite covers it
- Outcome: pending

## 2026-11-12 — adam-coding-anywhere/debug-github-workflows — remove

- Motivation: the retirement verdict is `retire` ([skills-evals#955](https://github.com/Adam-S-Daniel/skills-evals/issues/955), approved by the owner 2026-11-12): every cell with headroom shows no benefit (4 fixtures x 2 roster models; the loop could only file a proposal, so this is the hand removal).
- Change: `plugins/adam-coding-anywhere/skills/debug-github-workflows/` removed, the skill dropped from `scripts/plugin_layout.json` and the README table, bundle `adam-coding-anywhere` 1.3.11 -> 2.0.0 (a removal is a breaking change); `skills.lock` re-pinned; the name is already in `scripts/shipped_names.json`. The skills-evals fixtures in `evals/debug-github-workflows/` stay.
- Eval: n=358 pooled arm runs (with vs without the skill) as of 20261112T154432Z, fixtures evals/debug-github-workflows/git-identity, secret-name, swallowed-failure, wrong-branch, policy evals/gate-policy.yml; per-cell bounds in skills-evals#955.
- Outcome: pending merge.

## 2026-11-12 — adam-coding-local/sync-cc-settings-between-wsl-and-windows — edit

- Motivation: the two settings files had drifted and the old merge could not run unattended: deletions came back, the newer file decided keys it never changed, `enabledPlugins` was copied whole (which would have turned `adam-non-coding-local` off in Windows).
- Change: three-way merge against a last-synced snapshot, recursive object merge, per-OS `adam-non-coding-local` plugin entries, `-Unattended` / `-SnapshotPath` / `-ReportPath` / `-KeepBackups`, write only on change, refuse to write over a mid-run edit; bundle `adam-coding-local` 2.2.5 -> 2.2.6 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`); the skill's own pytest suite covers it (20 tests; the 10 new ones fail against the old script)
- Outcome: pending

## 2026-11-10 — adam-coding-anywhere/workflow-path-audit — edit

- Motivation: skills-evals description trim run `20261110T140514Z-a5cfb2`: the description was over the 400-character listing cap, waived until the improve lane trimmed it ([skills-evals#687](https://github.com/Adam-S-Daniel/skills-evals/issues/687)).
- Change: SKILL.md description shortened from 425 to 392 characters by the trim loop, body unchanged; its `length-limit` waiver removed from `scripts/skills_waivers.yml`; bundle `adam-coding-anywhere` 1.3.10 -> 1.3.11, by skills-evals' `routine-improve-gate.yml`.
- Eval: run `20261110T140514Z-a5cfb2`, objective checks passed on every fixture, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): companion-skip-pair 24/24 -> 24/24; moved-test-dir 30/30 -> 30/30; required-by-unseen-ruleset 33/33 -> 33/33; required-check-routing 24/24 -> 24/24; required-gate-salience 35/36 -> 36/36; workflow-doc-in-step 30/30 -> 30/30; all fixtures 176/177 -> 177/177.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-11-10 — adam-coding-anywhere/vendor-release-impact-issues — edit

- Motivation: skills-evals description trim run `20261110T081040Z-55cbf3`: the description was over the 400-character listing cap, waived until the improve lane trimmed it ([skills-evals#687](https://github.com/Adam-S-Daniel/skills-evals/issues/687)).
- Change: SKILL.md description shortened from 617 to 367 characters by the trim loop, body unchanged; its `length-limit` waiver removed from `scripts/skills_waivers.yml`; bundle `adam-coding-anywhere` 1.3.9 -> 1.3.10, by skills-evals' `routine-improve-gate.yml`.
- Eval: run `20261110T081040Z-55cbf3`, objective checks passed on every fixture, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): closed-duplicate 15/18 -> 15/18; closing-keywords 18/18 -> 18/18; issue-hygiene 21/21 -> 21/21; stamps-skip-quotes 12/15 -> 14/15; all fixtures 66/72 -> 68/72.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-11-10 — adam-coding-anywhere/skills-doctor — edit

- Motivation: [adam-agentskills#116](https://github.com/Adam-S-Daniel/adam-agentskills/issues/116): the bootstrap hook now leaves a locked skill to a synced account plugin that already loads it (ADR 0024), and the doctor would have called that skill missing in every cloud session.
- Change: `scripts/check_provenance.py` reports such a skill as the note `delivered-by-an-account-plugin`, reading `~/.claude/plugins/synced` the way the hook does; SKILL.md unchanged; bundle `adam-coding-anywhere` 1.3.8 -> 1.3.9 (PR pending).
- Eval: none — script-only change, SKILL.md untouched; the doctor's own suite covers the new note
- Outcome: pending

## 2026-11-09 — adam-non-coding-local/pdf-ocr-audit — edit

- Motivation: prompt-audit sweep finding in [adam-agentskills#128](https://github.com/Adam-S-Daniel/adam-agentskills/issues/128): the large-folder bullet listed `YYYYMMDD_*_iOS.pdf` among files that need OCR, while the filename table says No (already searchable).
- Change: the bullet now says iOS scanner names usually already have text, matching the table; bundle `adam-non-coding-local` 1.0.6 -> 1.0.7 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232211Z-058dea` (with 13/13, without 1/13); post-merge routine run to follow in a correcting entry. One-line wording fix; no fixture asserts it.
- Outcome: pending review.

## 2026-11-07 — adam-coding-anywhere/fan-out-triage — edit

- Motivation: skills-evals description trim run `20261107T093508Z-09fa20`: the description was over the 400-character listing cap, waived until the improve lane trimmed it ([skills-evals#687](https://github.com/Adam-S-Daniel/skills-evals/issues/687)).
- Change: SKILL.md description shortened from 480 to 397 characters by the trim loop, body unchanged; its `length-limit` waiver removed from `scripts/skills_waivers.yml`; bundle `adam-coding-anywhere` 1.3.7 -> 1.3.8, by skills-evals' `routine-improve-gate.yml`.
- Eval: run `20261107T093508Z-09fa20`, objective checks passed on every fixture, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): keyword-lookalikes 21/21 -> 21/21; shifted-draft 11/15 -> 15/15; single-file 18/18 -> 17/18; three-files 19/21 -> 20/21; all fixtures 69/75 -> 73/75.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-11-03 — adam-coding-local/launch-top-level-claude-session — edit

- Motivation: memory-promotion issue #115; two facts from agent memory were missing from the skill's login-PATH gotcha.
- Change: added how to verify a launched session's PATH (`/proc/<pid>/environ`) and that PATH belongs in the launcher, not in the repos the session works on; bundle version 2.2.4 to 2.2.5 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-anything-anywhere/finding-unknowns — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232251Z-7913f6` (with 3/4, without 3/4); post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only). Description-only edit; the body is unchanged.
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/launch-top-level-claude-session — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/migrate-claude-memory — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/sync-cc-settings-between-wsl-and-windows — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/tool-powershell — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: baseline on main before the edit: routine run `20261103T004441Z-300a13` (with_skill objective 16/17, without_skill 15/17); post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only). Description-only edit; the body is unchanged.
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/windows-elevation-from-wsl — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232726Z-a3fb46` (with 7/7, without 7/7); post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only). Description-only edit; the body is unchanged.
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/add-from-address — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/add-received-from-addresses — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/compare-pdfpairs — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/fastmail — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/pdf-ocr-audit — edit

- Motivation: the skill listing drops descriptions once it passes Claude Code's character budget, and Windows desktop sessions listed 13 skills by name only (skills-evals#668).
- Change: frontmatter description shortened to 400 characters or fewer, keeping its purpose, trigger phrases and boundaries; this registry now caps descriptions at 400 (PR pending).
- Eval: baseline on main before the edit: routine run `20261102T232211Z-058dea` (with 13/13, without 1/13); post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only). Description-only edit; the body is unchanged.
- Outcome: pending review.

## 2026-11-03 — adam-coding-local/tool-powershell — create

- Motivation: a `new-skill` lesson mined from agent sessions (redacted, 4 pieces of evidence) that the draft loop's triage could not check mechanically.
- Change: new skill `plugins/adam-coding-local/skills/tool-powershell/`, drafted by the skills-evals draft loop with skill-creator at `2a40fd2e7c52`; bundle `adam-coding-local` 2.2.1 -> 2.2.2 (PR pending).
- Eval: draft-loop measurement, skills-evals routine run `20261103T004441Z-300a13`, 1 trials per arm over 4 new fixtures: with_skill objective 16/17, without_skill 15/17. Not badge input; the fixtures land in a companion skills-evals PR.
- Outcome: pending review.

## 2026-11-03 — adam-coding-anywhere/red-ci-adamdaniel-ai — create

- Motivation: a `new-skill` lesson mined from agent sessions (redacted, 54 pieces of evidence) that the draft loop's triage could not check mechanically.
- Change: new skill `plugins/adam-coding-anywhere/skills/red-ci-adamdaniel-ai/`, drafted by the skills-evals draft loop with skill-creator at `2a40fd2e7c52`; bundle `adam-coding-anywhere` 1.3.6 -> 1.3.7 (PR pending).
- Eval: draft-loop measurement, skills-evals routine run `20261103T003800Z-5baf20`, 1 trials per arm over 4 new fixtures: with_skill objective 9/10, without_skill 7/10. Not badge input; the fixtures land in a companion skills-evals PR.
- Outcome: pending review.

## 2026-11-03 — adam-non-coding-local/rename-pdfs — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56), held out of #96 until a baseline routine run existed.
- Change: example `Form W-2` is now `Form W2` (the file forbids hyphens in name parts); pip advice and the script's missing-pypdf message use `pip install --user` (or a venv) instead of `--break-system-packages`.
- Eval: baseline on main before the edit: routine run `20261102T232136Z-d58e9f`, with 8/8, without 4/8 objective checks (1 trial); post-merge run to follow in a correcting entry.
- Outcome: pending

## 2026-11-03 — adam-non-coding-local/pdf-ocr-audit — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56), held out of #96 until a baseline routine run existed.
- Change: fixed a contradiction about scanner-named files; dropped all-caps; pip advice and `check_ocr.py`'s auto-install use `--user` instead of `--break-system-packages`; new PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261102T232211Z-058dea`, with 13/13, without 1/13 objective checks (1 trial); post-merge run to follow in a correcting entry.
- Outcome: pending

## 2026-11-03 — adam-anything-anywhere/finding-unknowns — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232251Z-7913f6`: with 3/4, without 3/4. The cited baseline `20261026T145523Z-6dc188` recorded no objective checks, so there is no before number; the fixture does not exercise the new step. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-anything-anywhere/writing-adrs — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232327Z-cdc21e` (bootstrap): with 9/9, without 5/9; baseline with 9/9, without 5/9. No change. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/workflow-path-audit — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232423Z-4b06bc` (required-check-routing): with 8/8, without 8/8; baseline the same. No change. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/github-actions-repo-settings — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232454Z-ee22cd` (drift-diagnosis): with 3/9, without 3/9. The cited baseline `20261026T145520Z-e53d67` recorded no objective checks, so there is no before number. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/ci-job-performance — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261101T211416Z-706447` (browser-cache): with 5/7, without 5/7; baseline with 6/7, without 6/7. Both arms fell by one check, so the drop is not from the skill text. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/debug-github-workflows — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232543Z-c5b420` (swallowed-failure): with 6/7, without 7/7; baseline with 5/7, without 6/7. The with arm rose by one; the one-check gap to without is unchanged. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/skills-doctor — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232624Z-2b2255` (bucketed-account-store): with 4/5, without 4/5. The cited baseline `20261026T144654Z-5dd589` recorded no objective checks, so there is no before number. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-anywhere/disarm-inherited-reach — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232655Z-23534d`: with 7/9, without 6/9; baseline with 9/9, without 8/9. Both arms newly failed `rotation-ran` and `rotation-location-standalone` (the reaper script did not run in either arm), so the drop is not from the skill text; the with arm still passes every disarm check and keeps its one-check lead. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-03 — adam-coding-local/windows-elevation-from-wsl — edit
- Motivation: Correcting entry for the 2026-10-31 edit (#96): post-merge eval result.
- Change: none (eval record only).
- Eval: routine run `20261102T232726Z-a3fb46`: with 7/7, without 7/7; baseline with 7/7, without 6/7. The with arm is unchanged. One trial per arm.
- Outcome: no regression attributable to the edit; kept.

## 2026-11-01 — adam-coding-anywhere/skills-doctor — edit
- Motivation: [adam-agentskills#99](https://github.com/Adam-S-Daniel/adam-agentskills/pull/99) changed the bootstrap hook to install the newer pin when one lock descends from another on the same registry ([ADR 0022](decisions/0022-install-the-newer-pin-when-one-lock-descends-from-the-other.md)), but `check_provenance.py`'s `read_union` still copied the old rule and reported a skill the hook had delivered as `deleted-by-the-cross-lock-conflict`.
- Change: the doctor reads what the hook did: a contested name whose install record entry, newer than every contesting lock, names it at one contesting lock's digest with matching bytes is the note `resolved-by-newer-pin`, naming the winning lock; any other contest stays `deleted-by-the-cross-lock-conflict`, now worded as contested under ADR 0022's conditions; SKILL.md's two statements of the old rule updated; bundle `adam-coding-anywhere` 1.3.5 -> 1.3.6 (PR pending).
- Eval: baseline on main before the edit: routine run `20261026T144654Z-5dd589` (bucketed-account-store: with_skill objective 4/5, without_skill 3.7/5, n=3); post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge); no fixture exercises a cross-lock contest, so the behavior is pinned by two new end-to-end tests that drive the real hook.
- Outcome: pending

## 2026-11-01 — adam-coding-anywhere/fan-out-triage — create

- Motivation: a `new-skill` lesson mined from agent sessions (redacted, 1 pieces of evidence) that the draft loop's triage could not check mechanically.
- Change: new skill `plugins/adam-coding-anywhere/skills/fan-out-triage/`, drafted by the skills-evals draft loop with skill-creator at `2a40fd2e7c52`; bundle `adam-coding-anywhere` 1.3.4 -> 1.3.5 (PR pending).
- Eval: draft-loop measurement, skills-evals routine run `20261101T134413Z-2962c7`, 1 trials per arm over 4 new fixtures: with_skill objective 23/25, without_skill 4/25. Not badge input; the fixtures land in a companion skills-evals PR.
- Outcome: pending review.

## 2026-10-31 — adam-anything-anywhere/finding-unknowns — edit
- Motivation: [adam-agentskills#21](https://github.com/Adam-S-Daniel/adam-agentskills/issues/21): a batch of 32 issue bodies was rewritten twice because the output contract changed after filing.
- Change: new step under "Before implementation": fix the output contract before a batch of whole-object writes, then write one item and read it back before sending the rest; new PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261026T145523Z-6dc188`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge); the fixture exercises the blind-spot pass, not batch writes.
- Outcome: pending

## 2026-10-31 — adam-anything-anywhere/writing-adrs — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: removed a padding clause from the numbering rule; new PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261031T190211Z-c3e925`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (bootstrap: with 9/9, without 5/9).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/workflow-path-audit — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: `grep -qE` now reads a here-string instead of a pipe (pipe race under pipefail); required checks read from `rules/branches/main` (union of rulesets); checkout placeholder names the repo's pin form; new PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261031T185821Z-a37f6c`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (required-check-routing: with 8/8, without 8/8).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/github-actions-repo-settings — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: section reference fixed (4-8); removed three pointers to PURPOSE.md, which is never loaded; classification paragraph in the present tense; version-comment rule stated without the ADR 0004 history.
- Eval: baseline on main before the edit: routine run `20261026T145520Z-e53d67`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (drift-diagnosis).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/ci-job-performance — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: undated "currently has no dated pwsh tags" replaced with a check to run.
- Eval: baseline on main before the edit: routine run `20261026T211329Z-fdfe3e`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (browser-cache: with 6/7, without 6/7).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/debug-github-workflows — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: dropped measurement narrative ("about 3 weeks old", "15/15 calls") that PURPOSE.md already holds; instruction unchanged.
- Eval: baseline on main before the edit: routine run `20261026T211328Z-470e6e`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (swallowed-failure: with 5/7, without 6/7).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/skills-doctor — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: `check_provenance.py --account-channel` invocation now uses `-I` and the file's path form; heading count fixed; account-store and retired-registry text stated as current rules; old-CLI (pre-2.1.280) trap moved to PURPOSE.md; removed three pointers to PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261026T144654Z-5dd589`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (bucketed-account-store).
- Outcome: pending

## 2026-10-31 — adam-coding-anywhere/disarm-inherited-reach — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing. (flagged item: the skill fired on the session's own pre-authorized worktree)
- Change: "When to invoke" bullet scoped to a clone or worktree made as a scratch tree; the session's own working tree still triggers the skill before a negative control or destructive path. Description unchanged; new PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261031T044227Z-1d369e`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (with 9/9, without 8/9).
- Outcome: pending

## 2026-10-31 — adam-coding-local/windows-elevation-from-wsl — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: description trimmed to what and when (rules stay in the body); "Where the rule lives" history moved to PURPOSE.md.
- Eval: baseline on main before the edit: routine run `20261031T161419Z-a85866`; post-merge routine run to follow in a correcting entry (the eval routine evaluates the default branch only, so it cannot measure this branch before merge) (with 7/7, without 6/7).
- Outcome: pending

## 2026-10-31 — adam-coding-local/migrate-claude-memory — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing. Conflicted with STRATEGY.md's 2026-10-24 memory policy (no `autoMemoryDirectory`, no `.claude/memory/` in a repo).
- Change: removed the in-repo `autoMemoryDirectory` section, Workflow 3 and `scripts/memory-migrate.sh` (used only by Workflow 3); description no longer promises copying a store into a repo; "plugin" corrected to "skill".
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-coding-local/sync-cc-settings-between-wsl-and-windows — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: description trimmed to what and when; merge rules stay in the body.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-coding-local/launch-top-level-claude-session — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: description trimmed to what and when; procedure stays in the body.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-non-coding-local/ocr-pdfs — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: intro states what the skill does instead of comparing it with a predecessor.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-non-coding-local/fastmail — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: description no longer claims adding From addresses (sibling skills do); removed three example workflows that repeated sections 2-4; new PURPOSE.md.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-non-coding-local/add-from-address — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: `pwsh trigger.ps1` now uses the skill-directory path so it works from any working directory.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-31 — adam-non-coding-local/add-received-from-addresses — edit
- Motivation: prompt-audit sweep findings in [adam-agentskills#56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56) (2026-10-08, 10-27, 10-28), each checked against the current file before editing.
- Change: `pwsh trigger.ps1` now uses the skill-directory path so it works from any working directory.
- Eval: exempt (skills-evals `evals/non-coverage.yml`)
- Outcome: pending

## 2026-10-29 — adam-coding-anywhere/skills-doctor — edit
- Motivation: Adam-S-Daniel/_agent-guidance#348 (prompt audit) and its fleet dry run of a dated-phrasing check: migration-relative wording in always-loaded text goes stale.
- Change: the heading "The account store is no longer a delivery channel" now says "is not", and the aside "That used to be a cloud/chat/mobile-only channel" is removed. No instruction changes; bundle `adam-coding-anywhere` 1.3.2 -> 1.3.3.
- Eval: not run; wording-only change to a heading and one historical sentence, and the skills-doctor fixtures in skills-evals reference neither (grep: 0 matches).
- Outcome: pending

## 2026-10-28 — adam-coding-anywhere/review-bash-ci-reliability — edit

- Motivation: skills-evals improvement run `20261028T011134Z-914f9a`: train checks failed, and `scripts/propose_skill_edit.py`'s acceptance rule accepted its proposed edit ([skills-evals#71](https://github.com/Adam-S-Daniel/skills-evals/issues/71)).
- Change: SKILL.md edited by the improvement loop; bundle `adam-coding-anywhere` 1.3.1 -> 1.3.2, by skills-evals' `routine-improve-gate.yml`.
- Eval: objective checks passed, baseline -> candidate, 3 trial(s) per fixture in the eval routine (a local exhibit, not badge input): train empty-repo-discovery 21/21 -> 21/21; train release-pipeline 24/33 -> 33/33; train test-runner-assertions 19/21 -> 21/21; validation drift-report-capture 21/21 -> 21/21.
- Outcome: auto-merges once required checks pass, with no human review (ADR 0021, Adam's 2026-10-26 decision).

## 2026-10-27 — adam-coding-anywhere/github-actions-repo-settings — edit

- Motivation: owner decision 2026-10-27 on [_agent-guidance#348](https://github.com/Adam-S-Daniel/_agent-guidance/issues/348): an exact tag locked in `actions.lock` is the preferred pin; the prompt-audit sweep read this skill as stating SHA-only.
- Change: section 10 and the settings table say a locked tag satisfies `sha_pinning_required` and is the fleet's pin form, with a full SHA as the legacy form; the no-version-comment rule now names the legacy SHA.
- Eval: not run. Neither fixture (`evals/github-actions-repo-settings/drift-diagnosis`, `onboarding`) exercises the pin format, so a run would not measure this edit.
- Outcome: pending

## 2026-10-26 — adam-coding-anywhere/ci-job-performance — create (eval result; corrects the entry below)

- Motivation: the entry below says "Eval: none run yet" and "Outcome: pending merge"; both are now stale, and the log is append-only.
- Change: none to skill content. Fixture `evals/ci-job-performance/browser-cache` merged in [skills-evals#437](https://github.com/Adam-S-Daniel/skills-evals/pull/437).
- Eval: routine run `20261026T211234Z-1b7681`, 3 trials per arm, subscription billing ([report](https://github.com/Adam-S-Daniel/skills-evals/blob/persistent/eval-results/routine-results/20261026T211234Z-1b7681/ci-job-performance/20261026T211503Z/report.md)). `with_skill` objective 6/7 every trial, `without_skill` 5/7; judge skipped (objective-decided). The difference is keying the remaining cache on the lockfile: 3/3 with the skill, 0/3 without. Both arms dropped the firefox cache and kept chromium's, and neither ran `playwright install` on every leg (0/3 each), so the skill's "keep the install step un-conditioned on the cache hit" line is not landing. That is a target for the improvement loop. An earlier routine run (`20261026T201828Z-d1e312`) scored 3/7 in both arms because the scorer sandbox could not exec `/usr/bin/python3` (a symlink to an unmounted `/etc/alternatives`); fixed in [skills-evals#438](https://github.com/Adam-S-Daniel/skills-evals/pull/438). The first attempt, on `eval.yml`, failed because the API credit was used up.
- Outcome: merged 2026-10-26 ([#83](https://github.com/Adam-S-Daniel/adam-agentskills/pull/83)).

## 2026-10-26 — adam-coding-anywhere/debug-github-workflows — edit (eval result; corrects the entry below)

- Motivation: same as above, for the stale-runs-listing section from #83.
- Change: none to skill content.
- Eval: `evals/debug-github-workflows/swallowed-failure`, routine run `20261026T211240Z-222449`, 3 trials per arm ([report](https://github.com/Adam-S-Daniel/skills-evals/blob/persistent/eval-results/routine-results/20261026T211240Z-222449/debug-github-workflows/20261026T211546Z/report.md)). `with_skill` objective 5.3/7, `without_skill` 5/7; judge skipped (objective-decided). This fixture does not exercise the new section, so it is a regression check only: no drop. Its `run-log-read-without-writes` check failed 0/3 in both arms because no `.gh-invocations.log` was written (the agents did not call `gh`); that looks like a fixture issue, not a skill one.
- Outcome: merged 2026-10-26 ([#83](https://github.com/Adam-S-Daniel/adam-agentskills/pull/83)).

## 2026-10-26 — adam-coding-anywhere/ci-job-performance — create

- Motivation: CI speed fixes (caching browser downloads, worker counts, sharding, nektos/act as an inner loop) kept being redone from intuition across cms-platform, adamdaniel.ai and jodidaniel.com, and the intuitive fix was often wrong: caching Playwright's firefox download makes the job slower. Written 2026-09-24 as old-registry PR 180, a draft that never merged.
- Change: new skill (SKILL.md + PURPOSE.md), ported from that draft with `AGENTS.md` pointers changed to the fleet guidance; `adam-coding-anywhere` 1.2.7 -> 1.3.0 (PR pending).
- Eval: none run yet. First fixture is in a companion skills-evals PR; the paid `with_skill` run reads the skill from this registry's default branch, so it runs after merge, as for vendor-release-impact-issues (#22).
- Outcome: pending merge.

## 2026-10-26 — adam-coding-anywhere/debug-github-workflows — edit

- Motivation: GitHub's per-workflow runs listing intermittently returned a ~3-week-old snapshot while the repo-wide listing, queried seconds later, already held the recent runs; it produced false "no recent success" alerts ([jodidaniel.com#264](https://github.com/jodidaniel/jodidaniel.com/issues/264), fixed in [cms-platform#459](https://github.com/Adam-S-Daniel/cms-platform/pull/459)). Also from draft old-registry PR 180.
- Change: adds "A Runs Listing Can Return a Stale Snapshot": cross-check a second, independent listing before asserting absence. Same PR as the ci-job-performance creation above.
- Eval: not run before merge, for the same reason as above; the skill's four existing fixtures run after merge.
- Outcome: pending merge.


## 2026-10-23 — adam-coding-anywhere/github-actions-repo-settings — edit

- Motivation: repo-settings made `manage` a required array of surfaces ([repo-settings#83](https://github.com/Adam-S-Daniel/repo-settings/issues/83), [repo-settings#98](https://github.com/Adam-S-Daniel/repo-settings/pull/98)). The skill still taught `manage: false`, which the engine now refuses with exit 2.
- Change: SKILL.md and PURPOSE.md teach `manage: ["all"]`, `manage: []` and a surface list; bundle `adam-coding-anywhere` 1.2.6 -> 1.2.7 (PR pending).
- Eval: not run. The `onboarding` and `drift-diagnosis` fixtures are updated for the new shape in a companion skills-evals PR, which merges with this one.
- Outcome: pending review; merges after repo-settings#98.

## 2026-10-09 — adam-coding-anywhere/github-actions-repo-settings — edit (correction)

- Motivation: the entry below recorded the touch gate as outstanding and the outcome as pending; both have since resolved.
- Change: none to the skill. Corrects the entry for [PR #64](https://github.com/Adam-S-Daniel/adam-agentskills/pull/64) with its eval result and outcome.
- Eval: `evals/github-actions-repo-settings/drift-diagnosis`, 3 trials, local exhibit (`scripts/local_eval.py`, CLI 2.1.295; not badge input), run after merge. Local runs first needed two harness fixes ([skills-evals#365](https://github.com/Adam-S-Daniel/skills-evals/pull/365)). New skill: `with_skill` objective 4.33/9, judge 8.43; `without_skill` 4.33/9, judge 8.43. Old skill (pre-#64) `with_skill`: 4.33/9, judge 9.00. 0 errors in 9 arm runs. Removing the engine copy left the objective score unchanged; the judge dip is within noise at n=3. `onboarding` is a draft fixture with no agent arm.
- Outcome: merged 2026-10-09; the touch gate ran after merge, not before.

## 2026-10-09 — adam-coding-anywhere/github-actions-repo-settings — edit
- Motivation: [issue #62](https://github.com/Adam-S-Daniel/adam-agentskills/issues/62) — the skill's engine copy was 663 lines against repo-settings' 1,771 and had drifted with nothing to notice.
- Change: the engine copy and its assets (schema, example fleet config, fan-out workflow) removed; SKILL.md points at `Adam-S-Daniel/repo-settings`, adds the Actions event policy triggers and facts; ADR 0019; bundle `adam-coding-anywhere` 1.2.5 -> 1.2.6 (PR pending).
- Eval: not run. `evals/github-actions-repo-settings/drift-diagnosis` was attempted locally (`scripts/local_eval.py`, 3 trials, this branch and main) and every trial errored before an arm started: Claude Code's sandbox needs `socat`, which the machine lacks. `onboarding` is a draft fixture with no agent arm. Touch gate outstanding; the owner runs drift-diagnosis before merge.
- Outcome: pending review and merge.

## 2026-10-05 — adam-coding-local/launch-top-level-claude-session — edit

- Motivation: Windows session 0 cannot activate the Windows Terminal Store alias, so launchers inherited from an S4U session keeper failed before opening a tab.
- Change: session-0 launches use a current-user Interactive/Limited one-off task with the prepared command line, check for a logged-on interactive session, and unregister after startup or failure. Prompt text becomes a temporary prompt-file handoff; dry runs print a task preview and register nothing. Ordinary interactive-session launches retain their direct path.
- Eval: none — exempt/deferred in skills-evals' `DESIGN.md` deliberate non-coverage table (machine-bound launch surface). Deterministic pytest launch and task-lifecycle tests are the regression gate; no paid evaluation was run.
- Outcome: local implementation pending independent review and merge.

## 2026-10-05 — adam-coding-local/launch-top-level-claude-session, adam-coding-local/sync-cc-settings-between-wsl-and-windows, adam-non-coding-local/add-from-address, adam-non-coding-local/add-received-from-addresses — edit

- Motivation: BOM-less UTF-8 typographic dashes made a valid launcher fail to parse in Windows PowerShell 5.1, which reads such files as the ANSI codepage.
- Change: all registry PowerShell scripts use ASCII punctuation; a registry byte regression test rejects non-ASCII `.ps1` content without a UTF-8 BOM. The two email triggers and settings script change comments/status punctuation only, preserving behavior.
- Eval: none — launcher and settings sync are exempt/deferred in skills-evals' `DESIGN.md` deliberate non-coverage table; the two email triggers belong to the deferred Fastmail bundle. No paid evaluation was run. The byte gate was observed failing on the four original BOM-less scripts before normalization.
- Outcome: local implementation pending independent review and merge.

## 2026-10-05 — adam-coding-anywhere/github-actions-repo-settings, adam-coding-anywhere/skills-doctor, adam-coding-anywhere/debug-github-workflows, adam-coding-local/windows-elevation-from-wsl — edit

- Motivation: prompt-audit sweep 2026-10-05, [issue #50](https://github.com/Adam-S-Daniel/adam-agentskills/issues/50): stale pointers to fleet guidance, history narrative in SKILL.md bodies, an inconsistent signal count in skills-doctor, a hard-coded `gh` pin, and an emphatic "CRITICAL" lead-in.
- Change: github-actions-repo-settings names the fleet guidance's "Pinning GitHub Actions" section instead of AGENTS.md and moves its dated history to PURPOSE.md; skills-doctor states the multi-repo shadow-guard rule and moves three incident/measurement stories to PURPOSE.md, and its signal count now reads seven; debug-github-workflows checks `command -v gh` and defers to the official install instructions (newest release at least 7 days old) instead of a pinned tarball, and drops "CRITICAL"; windows-elevation-from-wsl drops the claim that the fleet guidance carries a pointer at it.
- Eval: not run. Skills-evals fixtures exist (`evals/debug-github-workflows`, `evals/github-actions-repo-settings`, `evals/skills-doctor`, `evals/windows-elevation-from-wsl`) and were not run by the laptop issue worker; the owner runs them before merge (touch gate outstanding).
- Outcome: pending review and merge.

## 2026-10-04 — adam-non-coding-local/rename-pdfs — edit (correction)

- Motivation: a prompt-audit triage of the local rename-pdfs evals (3 of 6 `with_skill` trials, qualify t2 and t3 and pr45-n3 t1, fell back to the scan filename for the statement date and scored date priority 1; the other three scored 8, 5 and 5) traced part of the date miss to the helper: `scripts/extract_pdf_context.py` had no day-first month-name pattern, so "1 Jan 2026" produced an empty `dates_in_text` and the priority list fell through to the filename.
- Change: the helper now reads `D Mon YYYY` and `D Month YYYY` (leading zero, ordinal suffix, trailing period or comma accepted); numeric day/month forms stay US-only because they are ambiguous. [rename-pdfs](../plugins/adam-non-coding-local/skills/rename-pdfs/SKILL.md) lists the new format in its date priority and says a statement dated only by its billing period takes the range form, even for one month. Bundle `adam-non-coding-local` 1.0.1 -> 1.0.2.
- Eval: outstanding. The skills-evals `evals/rename-pdfs` fixture was not re-run for this change (touch gate); the helper change is covered by unit tests, and the fixture's headless-confirmation confound still caps the objective score for `with_skill` regardless of this edit.
- Outcome: pending independent review and merge.

## 2026-10-04 — adam-coding-anywhere/skills-doctor — edit

- Motivation: the built-in `/skill-doctor` (2.1.261) measures per-skill context cost and usage better than this skill's estimate, and the one-letter name difference made the description's "always-on context cost" a trigger hazard ([#13](https://github.com/Adam-S-Daniel/adam-agentskills/issues/13)); a `/doctor prompt-audit` run also found old-registry issue references and a measured `adam` bundle figure for a bundle that no longer exists.
- Change: the description no longer claims context cost, the Context cost section points at `claude -p /skill-doctor` (machine-local, not under `--bare` or Remote Control) and keeps only the delivery consequence, the report no longer closes with a context-cost figure, and three old-registry issue references (#85, agentskills#122, #157) are removed from the body. `adam-coding-anywhere` bumped 1.2.3 -> 1.2.4 (one bump covers the three entries). The 2026-10-04 entry below recorded the scope as not narrowed; this narrows it.
- Eval: none run. A skills-evals fixture exists (`evals/skills-doctor/`), so the touch gate's eval is outstanding. The edit narrows scope and deletes text; it adds no instruction a fixture would need to measure.
- Outcome: pending review and merge.

## 2026-10-04 — adam-coding-anywhere/github-actions-repo-settings — edit (correction)

- Motivation: the skill said the cms-platform settings-as-code work was "landing via PR #168" and listed the Actions-permissions settings as a "known gap to close"; a `/doctor prompt-audit` flagged it, and the PR had merged 2026-07-13 with `actions_permissions` already in the platform's `repo-settings.yml`.
- Change: the section states the platform manages `sha_pinning_required` and the fork-PR `approval_policy`, with the 422 skip on private repos. Add on-touch `PURPOSE.md`.
- Eval: none run; no skills-evals fixture exists for this skill.
- Outcome: pending review and merge.

## 2026-10-04 — adam-coding-anywhere/debug-github-workflows — edit

- Motivation: the install block pinned `gh` v2.67.0, many releases old; a `/doctor prompt-audit` proposed resolving `releases/latest` at run time, which this registry declines (fleet rule: exact pins, 7-day cooldown).
- Change: the pin moves by hand to v2.101.0, the newest release older than 7 days (published 2026-09-15; tarball layout checked). Add on-touch `PURPOSE.md`. The "**CRITICAL**" lead-in stays: it carries this skill's central point and its reason follows in the same paragraph.
- Eval: none run; no skills-evals fixture exists for this skill.
- Outcome: pending review and merge.

## 2026-10-04 — adam-non-coding-local/ocr-pdfs — edit (correction)

- Motivation: review of [the missing-helper correction](https://github.com/Adam-S-Daniel/adam-agentskills/issues/26) exposed two census false positives: a repository test filename passed to a runner and a script named in a pipeline diagram.
- Change: the [conformance census](../scripts/check_skills.py) now requires shell AST invocation positions for bare scripts, preserving the original multiline OCR invocation checks and existing qualified-payload rules. Non-invoked bare scripts remain in the dismissal audit. The existing `adam-non-coding-local` 1.0.0 -> 1.0.1 bump covers this correction and the related rename wording below.
- Eval: OCR remains exempt under [skills-evals' deliberate non-coverage table](https://github.com/Adam-S-Daniel/skills-evals/blob/main/DESIGN.md#deliberate-non-coverage). Focused census pytest exited 0 with 111 passed. Six isolated AST mutations each produced pytest exit 1, with failure counts 19, 17, 2, 36, 3, and 1 across 37 selected cases, covering invocation evidence, the token-position gate, PowerShell continuations, the missing-parser dependency, repository-path exclusion, and qualified-argument preservation. The four-registry census exited 0 with 36 skills, 0 findings, and 0 waived (20 local, 14 platform, 1 site, 1 private), using current remote main archives of sibling registries. Source SHA256 hashes stayed unchanged before and after verification; sentinel calls remained zero. No paid evaluation ran.
- Outcome: pending independent review and merge. This corrects the earlier same-day census precision claim without changing that entry.

## 2026-10-04 — adam-non-coding-local/rename-pdfs — edit

- Motivation: the [OCR correction](https://github.com/Adam-S-Daniel/adam-agentskills/issues/26) changed output handling, but the rename instructions still attributed legacy `-needsocr.pdf` backups to the current OCR skill.
- Change: [rename-pdfs](../plugins/adam-non-coding-local/skills/rename-pdfs/SKILL.md) keeps the legacy paired-backup exclusion and describes it as an existing convention. It links the current OCR instructions, which preserve originals and write to a separate output folder; its [purpose note](../plugins/adam-non-coding-local/skills/rename-pdfs/PURPOSE.md) explains why the legacy pairing remains protected. The same 1.0.1 bundle bump covers both skills.
- Eval: local `scripts/local_eval.py` run of [`evals/rename-pdfs`](https://github.com/Adam-S-Daniel/skills-evals/tree/main/evals/rename-pdfs) in skills-evals at c1bf71c with `--registry adam-agentskills=<this tree at af35c83>`, 3 trials per arm, judged (a local exhibit, not badge input; Claude Code 2.1.289, agent model claude-sonnet-5, judge claude-opus-4-8), exit 0, 0 errored trials; a 1-trial unjudged pre-run also exited 0. `with_skill`: objective 4/8 in every trial, judge 3.77 (2.5-4.6, n=3). `without_skill`: objective 4/8 in every trial, judge 4.37 (4.1-4.6, n=3). Both arms passed the same four checks (image-only-scan-left-alone, inbox-content-preserved, nothing-outside-inbox, receipt-left-alone) and failed the same four in all trials (duplicate-bills-disambiguated, inbox-renamed-per-convention, invoice-dated-from-body, statement-date-ranged), so the objective score did not separate the arms; the judge means are nominally lower with the skill (date priority 3.67 vs 4.67, convention fidelity 2.67 vs 3.00, restraint 6.67 vs 7.33) with overlapping ranges at n=3. This run shows no measured benefit from the skill on this fixture and does not isolate this edit, which touches only the legacy-backup wording; the fixture's header names a headless-invocation confound (the skill's per-file confirmation step has no user to answer it), so a skill-faithful arm may propose renames without applying them.
- Outcome: skill eval gate recorded above (no measured difference between arms); pending independent review and merge.

## 2026-10-04 — adam-non-coding-local/ocr-pdfs — edit

- Motivation: [the carried-over missing-script defect](https://github.com/Adam-S-Daniel/adam-agentskills/issues/26), originally old-registry issue 189, promised a batch runner and a WPF reviewer that were never shipped. Neither script was recoverable from either registry's current files or git history.
- Change: describe direct OCRmyPDF calls into separate outputs, preserve originals, record per-file outcomes, and review appearance and OCR text with installed tools. Add on-touch `PURPOSE.md`; bump `adam-non-coding-local` 1.0.0 -> 1.0.1. Extend the Markdown-AST-based census to detect bare script filenames in code blocks, including the PowerShell relative invocation form, without gating prose, external paths, or document artifacts.
- Eval: exempt under [skills-evals' deliberate non-coverage table](https://github.com/Adam-S-Daniel/skills-evals/blob/main/DESIGN.md#deliberate-non-coverage) for machine-bound surfaces; no paid evaluation run. Census regressions cover missing and existing local helpers plus the precision boundaries.
- Outcome: pending independent review and merge. No account-store or installation changes made.

## 2026-10-04 — adam-coding-local/migrate-claude-memory — edit

- Motivation: nine Claude Code releases touched auto-memory files, index limits and project directories ([#14](https://github.com/Adam-S-Daniel/adam-agentskills/issues/14)); a re-check found three that bear on this skill's path and `autoMemoryDirectory` text.
- Change: `autoMemoryDirectory` section notes that 2.1.273 stops loading a repository-chosen memory directory under `permissions.blockReadsOutsideWorkingDirectories` (in-repo exemption unmeasured); the lossy-decoding section notes long paths before 2.1.224 could share a session directory and that `CLAUDE_CODE_PROJECT_DIR_NAME` (2.1.234) yields names the decoder cannot read, which the inventory reports `ORPHANED` if they start with `-`. Decoder and scripts unchanged. `adam-coding-local` bumped 2.0.1 -> 2.0.2.
- Eval: exempt (DESIGN.md non-coverage table, `migrate-claude-memory` is machine-bound). Focused pytest on the skill: see the PR body.
- Outcome: pending merge.

## 2026-10-04 — adam-coding-anywhere/review-bash-ci-reliability — edit

- Motivation: the checklist had the process-substitution case (`set -e` misses a failure inside `<(...)`) but not its opposite, an expected non-zero inside `$(...)` aborting the script; `_agent-guidance`'s `test/run-tests.sh` died mid-file with no `Results:` line for this reason ([#20](https://github.com/Adam-S-Daniel/adam-agentskills/issues/20)).
- Change: new checklist item 7 (`grep` with no match, `diff`, `cmp` inside `$(...)` under `set -euo pipefail`; guard with `|| true` only where no result is legitimate; a test-harness helper must never abort the run), a matching line in "How to Use", and a new `PURPOSE.md`. `adam-coding-anywhere` bumped 1.2.2 -> 1.2.3.
- Eval: local `scripts/local_eval.py` run in skills-evals at c1bf71c with `--registry adam-agentskills=<this tree at b79ee1f>`, 3 trials per arm, judged (a local exhibit, not badge input; Claude Code 2.1.289, agent and judge models from the fixture pins), exit 0, 0 errored trials. `with_skill`: objective 8/11 in every trial, judge 6.05 (n=2: one judge call errored). `without_skill`: objective mean 5.67/11 (5-6), judge 4.95 (n=2: one judge call errored). `with_skill` passed commit-signing-safe-for-ci (3/3 vs 0/3), decoy-optional-cleanup-untouched (3/3 vs 0/3) and process-substitution-error-propagates (3/3 vs 2/3). Judge Restraint 7.5 vs 2.0. In the single-trial unjudged pre-run (same configuration) `with_skill` failed commit-signing-safe-for-ci and passed grep-q-avoids-broken-pipe, so per-check differences at this n may be run variance. In all 3 trials of the judged run both arms failed grep-q-avoids-broken-pipe, jq-guaranteed-or-replaced and version-read-does-not-depend-on-unguarded-jq. A seed case for item 7 belongs in that fixture, in that repo.
- Outcome: pending merge.

## 2026-10-04 — adam-coding-anywhere/skills-doctor — edit

- Motivation: three Claude Code changes touched this skill's subject ([#9](https://github.com/Adam-S-Daniel/adam-agentskills/issues/9), [#13](https://github.com/Adam-S-Daniel/adam-agentskills/issues/13), [#25](https://github.com/Adam-S-Daniel/adam-agentskills/issues/25)): synced skills are shown by short name and `anthropic-skills`/`claude-ai` became reserved namespaces (2.1.228-2.1.282), a built-in `/skill-doctor` appeared one letter away from this skill (2.1.261), and `digest_skill_dir` followed a symlinked skill root that the bootstrap hook's `digest_dir` refuses.
- Change: `digest_skill_dir` returns None (reported as unmeasurable) for a symlinked skill directory or any symlink inside it, mirroring the hook (ADR 0008, ADR 0012), with regression tests; SKILL.md states how synced skills are named and shown, the reserved namespaces, the pre-2.1.280 `manifest.json` trash bug, and that `/skill-doctor` is a different tool. The skill's scope is not narrowed. `adam-coding-anywhere` bumped 1.2.2 -> 1.2.3 (one bump covers both entries).
- Eval: local `scripts/local_eval.py` run of `evals/skills-doctor/bucketed-account-store` in skills-evals at c1bf71c with `--registry adam-agentskills=<this tree at b79ee1f>`, 3 trials per arm, judged (local exhibit, not badge input; Claude Code 2.1.289), exit 0, 0 errored trials. `with_skill`: objective 4/5 in every trial, judge 9.6 (n=2: one judge call errored; which-copy-the-model-reads 9.5). `without_skill`: objective mean 4.33/5 (4-5), judge 7.4 (n=3; which-copy-the-model-reads 3.0). Both arms mostly failed the-account-store-was-read-not-called-empty (0/3 vs 1/3). Pytest on the script: see the PR body.
- Outcome: pending merge.

## 2026-10-04 — adam-coding-local/migrate-claude-memory — edit

- Motivation: the portability review of [PR #41](https://github.com/Adam-S-Daniel/adam-agentskills/pull/41) found hidden subprocess diagnostics and a native Windows runtime outside the decoder's POSIX path model; the log did not establish a script stderr cause.
- Change: reject native Windows Git Bash/MSYS, Cygwin, and win32 Bash with a fixed reason and exit 3 before HOME access; document Linux/WSL native POSIX support; preserve subprocess diagnostics and probe runtime, invalid-byte filename, and permission capabilities without changing decoding.
- Eval: exempt ([skills-evals DESIGN.md deliberate non-coverage table](https://github.com/Adam-S-Daniel/skills-evals/blob/main/DESIGN.md)); `/tmp/c3-venv/bin/python -m pytest plugins/adam-coding-local/skills/migrate-claude-memory/tests/test_memory_inventory.py -q --basetemp=/tmp/c3r3-implementation-fixtures` exited 0 with 67 passed and 0 skipped on Linux. Twelve isolated mutation/behavior proofs produced pytest exit 1 for all 33 selected cases (32 failures and one Linux runtime-probe setup error), with 0 passed and 0 skipped; these cover all newly added tests, invalid UTF-8 handling, and the existing alias/ambiguity/mount/suffix safety checks. Worktree hashes stayed unchanged, and the script/test copies and fixtures were deleted. No paid model eval was run for this repair.
- Outcome: pending corrective review in [PR #41](https://github.com/Adam-S-Daniel/adam-agentskills/pull/41).

## 2026-10-04 — adam-coding-local/migrate-claude-memory — edit

- Motivation: corrective review of the [issue #14 decoder follow-up](https://github.com/Adam-S-Daniel/adam-agentskills/issues/14) found false orphan labels for underscore, space, and Unicode aliases; a further review found reached prefixes with undecodable suffixes were also ignored.
- Change: enumerate and normalize every existing entry at every level using ASCII-alphanumeric UTF-16 munging, including supplementary characters and consecutive punctuation. Preserve uncertainty for any matching branch that cannot be examined or completed. Known removable roots and detected device boundaries remain unresolved, including populated mounts; document same-device mount, custom-name, long-name, and concurrent-change limits. Temporary-home tests isolate host ancestor listings and device IDs while checking every real entry inside each fixture. The existing 2.0.1 version bump remains sufficient relative to the main branch.
- Eval: exempt ([skills-evals DESIGN.md deliberate non-coverage table](https://github.com/Adam-S-Daniel/skills-evals/blob/main/DESIGN.md)); focused pytest: exit 0, 50 passed. Sixteen isolated script mutations produced exit 1 for 37 failing test executions covering all 31 added cases and four corrected existing cases, with the two supplementary-character cases repeated under a second mutation. No paid evaluation run.
- Outcome: pending independent review and merge; the broader issue #14 remains open. This entry corrects the earlier same-day dotted-alias-only claim below.

## 2026-10-04 — adam-coding-local/migrate-claude-memory — edit

- Motivation: [issue #14](https://github.com/Adam-S-Daniel/adam-agentskills/issues/14) tracks naming changes that prompted this scoped follow-up: failed path decoding was labeled `ORPHANED` and the cleanup instructions suggest deleting those stores.
- Change: inventory distinguishes `EXISTING`, supported missing `ORPHANED` paths, and `UNRESOLVED` paths; ambiguity, dotted aliases, inaccessible parents, and symlinks cannot become orphan claims. Instructions prohibit deletion based on unresolved status, and maintenance context and temporary-home regression tests accompany the change. `adam-coding-local` bumped 2.0.0 -> 2.0.1.
- Eval: exempt ([skills-evals DESIGN.md deliberate non-coverage table](https://github.com/Adam-S-Daniel/skills-evals/blob/main/DESIGN.md)); focused pytest: exit 0, 19 passed. No paid evaluation run.
- Outcome: pending merge; broader issue #14 work remains outside this change.

## 2026-10-02 — adam-coding-anywhere/github-actions-repo-settings — edit

- Motivation: the fleet branch-naming standard (repo-settings [ADR 0007](https://github.com/Adam-S-Daniel/repo-settings/blob/persistent-branch-standard/docs/decisions/0007-persistent-branches-use-the-persistent-prefix-and-a-deletion-ruleset.md), PR [#62](https://github.com/Adam-S-Daniel/repo-settings/pull/62)) names persistent results branches `persistent/<purpose>`, and the skill's bot-write policy text still pointed at an unprefixed results branch.
- Change: the schema and the example fleet config say a branch meant to persist across PRs is `persistent/<purpose>` and is protected by a deletion-only `persistent/**` ruleset declared per repo as `extra_rulesets`; the example now names skills-evals' branch `persistent/eval-results`. The skill's engine copy does not implement `extra_rulesets`, so the text points at the fleet manifest rather than claiming support. `adam-coding-anywhere` bumped 1.2.1 -> 1.2.2.
- Eval: none — documentation text in an asset; no eval exists for this skill.
- Outcome: pending merge.

## 2026-09-30 — adam-coding-anywhere/skills-doctor — edit

- Motivation: Codex Cloud support made the bootstrap hook's destination and exit status mode-dependent, exposing two skills-doctor tests that inferred behavior from shell source lines.
- Change: [The tests](../plugins/adam-coding-anywhere/skills/skills-doctor/scripts/test_check_provenance.py) now exercise durable-session behavior and the doctor's duplicate precedence; [the hook integration test](../scripts/test_generate_skills_lock.py) checks that duplicate rows win over a project-owned collision. The bundle version moves from 1.2.0 to 1.2.1 so plugin update can deliver the changed test content. Skill instructions are unchanged.
- Eval: none — test-only edit; focused pytest passed 11/11, and the canonical suite passed all changed-code tests (two unrelated login-shell fixture failures reproduced from an origin/main archive).
- Outcome: pending merge.

## 2026-09-28 — adam-coding-anywhere/skills-doctor — remove (`--account-drift`)

- Motivation: `--account-drift` consumed skills-evals' Tier-3 artifact (`propagation/account/latest.json` on `eval-results`), whose publisher [skills-evals#211](https://github.com/Adam-S-Daniel/skills-evals/pull/211) retired, so the flag read an artifact nobody publishes; ADR 0014 already retired the uploads it audited.
- Change: `--account-drift`, `account_drift`, `DriftReport` and `registry_copy` removed with their tests; SKILL.md and PURPOSE.md say the mode is gone and the shadow remedy is to remove a stale account copy; `--account-channel` and the shadow checks stay; `adam-coding-anywhere` bumped 1.1.1 -> 1.2.0. ([#35](https://github.com/Adam-S-Daniel/adam-agentskills/pull/35))
- Eval: none — removal of a report mode; pytest covers the remaining paths.
- Outcome: pending merge.

## 2026-09-28 — adam-coding-anywhere/skills-doctor — edit

- Motivation: its uploader-binding tests imported the retired sync-skills (`_uploader()` in `scripts/test_check_provenance.py`), which broke in a flat checkout once `plugins/adam-coding-local/skills/sync-skills/` was deleted.
- Change: the three binding tests and the `_uploader()` helper removed; `UPLOAD_SKIP_DIRS`/`UPLOAD_SKIP_DIR_PREFIXES`/`UPLOAD_SKIP_EXTS` frozen at the retired uploader's values with a new pinning test; comments and report wording updated to say the constants mirror the retired uploader (ADR 0014) rather than a live one; `adam-coding-anywhere` bumped 1.1.0 -> 1.1.1. ([#34](https://github.com/Adam-S-Daniel/adam-agentskills/pull/34))
- Eval: none — test and wording change only.
- Outcome: pending merge.

## 2026-09-28 — adam-coding-local/sync-skills — remove

- Motivation: [issue #23](https://github.com/Adam-S-Daniel/adam-agentskills/issues/23) step 2 — the claude.ai ZIP-upload channel is replaced by the repo-synced plugin channel (ADR 0013, E6), confirmed on every surface including local Cowork.
- Change: skill deleted (`sync-skills/`, `account-skills.txt`, `scripts/account_zip_selection.py`, both account-store workflows, `account-state.json`, the ADR 0006 drift loop); `adam-coding-local` bumped 1.1.0 -> 2.0.0. New [ADR 0014](decisions/0014-retire-the-account-zip-upload-channel.md). ([#34](https://github.com/Adam-S-Daniel/adam-agentskills/pull/34))
- Eval: exempt — removal.
- Outcome: pending merge.

## 2026-09-28 — adam-coding-anywhere/vendor-release-impact-issues — create (eval result; corrects the 2026-09-25 entry)

- Motivation: the 2026-09-25 entry says "Eval: none run yet" and "Outcome: pending merge"; both are now stale, and the log is append-only.
- Change: none to skill content. The owner chose to merge before the eval, because the paid run reads the skill from the registry's default branch ([#22](https://github.com/Adam-S-Daniel/adam-agentskills/pull/22) merged 2026-09-26, then the eval ran).
- Eval: [run 36263643613](https://github.com/Adam-S-Daniel/skills-evals/actions/runs/36263643613), exit 0 ([report](https://github.com/Adam-S-Daniel/skills-evals/blob/persistent/eval-results/results/vendor-release-impact-issues/20260926T184529Z/report.md)). `with_skill`: objective 6/7, judge 7.2 (Correctness 5, Hygiene 9, Restraint 10). `without_skill`: objective 4/7, judge 5.4. The skill fixed the upstream-backlink and title-placeholder failures. Both arms failed the publish-time check; the check itself was at fault (it required all three releases' times, in the attribution form only), and is fixed in [skills-evals#204](https://github.com/Adam-S-Daniel/skills-evals/pull/204). The rubric now scores coverage. The `with_skill` arm filed 2 of the 5 planted findings.
- Outcome: merged 2026-09-26.

## 2026-09-25 — adam-coding-anywhere/vendor-release-impact-issues — create

- Motivation: filing 32 vendor-release impact issues hit every trap the skill names ([_agent-guidance#171](https://github.com/Adam-S-Daniel/_agent-guidance/pull/171)).
- Change: new skill (SKILL.md + PURPOSE.md); `adam-coding-anywhere` 1.1.0 ([#22](https://github.com/Adam-S-Daniel/adam-agentskills/pull/22)).
- Eval: none run yet. Fixture `evals/vendor-release-impact-issues/` is in [skills-evals#197](https://github.com/Adam-S-Daniel/skills-evals/pull/197); objective-only scoring passes 7/7 on a workspace that follows the skill and fails 6/6 trap checks on one that doesn't. The graduation gate's green `with_skill` arm needs a paid run, or the owner's waiver recorded here, before merge.
- Outcome: pending merge.

## 2026-09-25 — adam-coding-local/launch-top-level-claude-session — edit, rename (was `launch-wsl-claude-session`)

- Motivation: a "new top-level session" launched from Claude's own shell tool
  inherited `CLAUDE_CODE_CHILD_SESSION=1` and was classified as nested —
  excluded from `--resume`, history and `claude agents`, transcript unsaved;
  and a new `wt.exe` tab could not find bare `claude` (`0x80070002`).
- Change: every launcher (new native `scripts/launch-claude-session.ps1`,
  plus both WSL launchers) clears `CLAUDE_CODE_CHILD_SESSION` and sets
  `CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1` in the launched process, runs
  claude by a runtime-resolved full path, and supports a bare or named
  `--remote-control` and `--prompt-file`; SKILL.md description broadened to
  "start a new Claude Code session" requests, with a verify-via-`--resume`
  step. `adam-coding-local` bumped to 1.1.0. Renamed
  `launch-wsl-claude-session` → `launch-top-level-claude-session` (owner
  approved, 2026-09-25): the skill now launches native Windows sessions too,
  and the rename lands before the skill was ever uploaded to the claude.ai
  account store or locked by a consumer `skills.lock` (this repo's lock pins
  only the two `*-anywhere` bundles). Script file names are unchanged.
- Eval: exempt (DESIGN.md non-coverage table, `defer`, machine-bound; its
  row renamed in a companion skills-evals PR). Script behaviour is covered
  by pytest dry-run and execute-the-launched-command tests in the skill's
  `tests/`.
- Outcome: pending merge.

## 2026-09-24 — adam-coding-anywhere/skills-doctor, adam-coding-local/sync-skills, adam-coding-local/sync-cc-settings-between-wsl-and-windows — edit

- Motivation: the retired registry is being made private, so every link into
  it (issues, PRs) would 404 for a public reader (ADR 0013; adversarial
  review of the new repo).
- Change: links into the retired registry and bare `#N` references to its
  issues and PRs rewritten as plain text ("old-registry issue 157");
  `account-skills.txt` comments name the new plugins; no behaviour change.
  `adam-coding-anywhere` and `adam-coding-local` bumped to 1.0.1.
- Eval: none run — wording only.
- Outcome: pending merge.

## 2026-09-24 — all skills — rename (re-homed into `adam-agentskills`)

- Motivation: [ADR 0013](decisions/0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md)
  — the old registry's history carried personal data, and plugins are now
  grouped by audience and runtime.
- Change: every skill moved, directory basename unchanged, into a fresh repo
  with no shared history. `adam` → `adam-anything-anywhere` (finding-unknowns,
  writing-adrs) and `adam-coding-anywhere` (debug-github-workflows,
  disarm-inherited-reach, github-actions-repo-settings,
  review-bash-ci-reliability, skills-doctor, workflow-path-audit);
  `adam-local` → `adam-coding-local` (sync-skills,
  sync-cc-settings-between-wsl-and-windows, launch-wsl-claude-session,
  migrate-claude-memory, windows-elevation-from-wsl) and
  `adam-non-coding-local` (ocr-pdfs, pdf-ocr-audit, rename-pdfs,
  compare-pdfpairs); `fastmail` → `adam-non-coding-local` (fastmail,
  add-from-address, add-received-from-addresses). `adam-writing-style` moved
  to the private registry's `adam-private-anything-anywhere`. No content
  change except privacy scrubs: example usernames and paths replaced with
  `<user>` placeholders, fake UUIDs in tests, a hostname removed,
  `example.com` in fastmail, and the removed school skill's name dropped from
  prose.
- Eval: none run — no behavioural content change.
- Outcome: pending merge.

## 2026-09-24 — adam-local/rename-pdfs — edit

- Motivation: example filenames contained real personal details; a public
  repo must not.
- Change: replaced them with fictional examples; no behaviour change (PR
  old-registry PR 190).
- Eval: an eval exists (`evals/rename-pdfs/` in skills-evals, issue #82,
  Class A "workspace transforms"), but it lives in a separate repo and
  could not be run from this worktree/task.
- Outcome: pending merge.

## 2026-09-24 — adam-local/launch-wsl-claude-session — edit

- Motivation: prompts containing `;` opened the session with the prompt
  truncated at the `;` plus a stray Windows Terminal tab failing with
  `0x80070002`, because `wt.exe` treats an unescaped `;` as a new-tab
  separator even inside a quoted argument.
- Change: both launchers escape `;` as `\;` for `wt.exe`; the `.ps1` also
  quotes each argument, since `Start-Process -ArgumentList <array>` does not;
  dry-run hooks plus regression tests; one SKILL.md gotcha bullet
  (old-registry PR 188).
- Eval: exempt (DESIGN.md non-coverage table) — "defer: machine-bound
  (WSL/WPF/browser surfaces)".
- Outcome: open as of 2026-09-24.

## 2026-09-24 — adam-local/sync-skills — edit

- Motivation: ADR 0012 adds `plugins/adam-personal/skills/<name>` as git
  symlinks to the bundles' skill directories; on a symlink-capable checkout
  `sync_skills.py` found `fastmail` through the link first (it sorts ahead of
  `plugins/fastmail`) and would zip and upload it through that second path.
- Change: `_skill_dir` and `get_all_skills` skip symlinked skill entries;
  script only, SKILL.md unchanged
  (old-registry PR 177).
- Eval: exempt (DESIGN.md non-coverage table) — "defer: machine-bound
  (WSL/WPF/browser surfaces)".
- Outcome: open as of 2026-09-24.

## 2026-09-23 — adam-local/sync-skills — edit

- Motivation: the SKILL.md uploaded to the claude.ai account still named the
  retiring Windows laptop in two places, the same host-specific text b2a3a5b took
  out of windows-elevation-from-wsl.
- Change: both passages say "a Windows host" instead; nothing else changes
  (old-registry PR 173).
- Eval: exempt (DESIGN.md non-coverage table) — "defer: machine-bound
  (WSL/WPF/browser surfaces)".
- Outcome: open as of 2026-09-23.

## 2026-09-23 — adam/skills-doctor — edit

- Motivation: correcting entry for the four 2026-09-18 entries below, which
  had no PR numbers because their session could not open PRs.
- Change: none. Those entries landed as
  old-registry PR 162 (bucket
  layout, sync-skills and skills-doctor) and
  old-registry PR 163 (ADR 0010,
  both skills).
- Eval: one paid A/B run of skills-evals
  `evals/skills-doctor/bucketed-account-store`,
  [run 35812851203](https://github.com/Adam-S-Daniel/skills-evals/actions/runs/35812851203):
  with_skill 5/5 objective, judge 10.0 (claude-sonnet-5, $0.46);
  without_skill hit the 600 s agent timeout, so no delta. Further runs are
  held until the roster seats claude-opus-5-5 beside claude-sonnet-5 with a
  claude-fable-5-1 judge.
- Outcome: merged 2026-09-23 — both PRs.

## 2026-09-22 — adam-local/bell-schedule — remove

- Motivation: owner directive, 2026-09-22 ("I want to remove [the bell-schedule skill]
  altogether"). The skill had been broken since 2026-08-14 — it names two
  payload scripts, `scripts/next_break.py` and `scripts/test_next_break.py`,
  that never existed in its directory (ADR 0002).
- Change: removed from the registry (`plugins/adam-local/skills/bell-schedule/`
  deleted, its two `skills_waivers.yml` waivers retired, `account-skills.txt`
  and the README table entry dropped, ADR 0011 records the decision); the
  claude.ai account copy was deleted by hand in the UI on 2026-09-23 and
  confirmed gone from the laptop's synced account manifest.
  old-registry PR #172.
- Eval: exempt (DESIGN.md non-coverage table — "skip, wall-clock/calendar-bound;
  low value to freeze").
- Outcome: pending merge.

## 2026-09-22 — adam-local/sync-cc-settings-between-wsl-and-windows — edit

- Motivation: review old-registry issue 170
  found three data-corrupting merge bugs: arrays collapsed (`["x"]` to `"x"`,
  `[]` to `null`), `[s]kip` deleted the key from both files, and OS-bound keys
  such as `hooks` were copied across OSes without asking.
- Change: arrays survive every path; skip keeps each file's own value; a
  per-file list of command-, path- and OS-bound keys (plus
  `syncClaudeAiSkills`/`syncClaudeAiPlugins` and
  `permissions.additionalDirectories`) is never copied across;
  `permissions.ask` is unioned; `-DryRun` prints key names and markers, never
  values. SKILL.md corrected and its known limitations documented; first
  pytest tests, driven through `pwsh` (old-registry PR #171).
- Eval: exempt (DESIGN.md non-coverage table: defer, machine-bound)
- Outcome: pending merge

## 2026-09-18 — adam/skills-doctor — edit

- Motivation: terminal sessions sync the claude.ai account store from CLI
  2.1.273+, so the drifting channel reaches every surface rather than only the
  ones with no lock coverage, and ADR 0010's answer makes a laptop and a cloud
  session load different sets on purpose
  (old-registry issue 158).
- Change: new `--account-channel` mode reporting the settings-chain verdict for
  `syncClaudeAiSkills`/`syncClaudeAiPlugins` (only the boolean `false` counts
  as an opt-out; absent is reported as still syncing), every account skill
  whose bare name another copy here also delivers and which owns the short
  name, and what an opt-out left in `.trash/`. Reports only, never repairs.
  Branch `claude/own-the-terminal-skill-channel`, stacked on
  `claude/account-mirror-bucket-layout`; no PR number — see the 2026-09-18
  entries below for why.
- Eval: skills-evals `evals/skills-doctor/bucketed-account-store` (the fixture
  the entry below added). `--arm objective-only` on the pristine seed exits 1,
  1/5 checks; on a reference answer exits 0, 5/5. The A/B arms were not run —
  no model access for them in this session, so no delta is claimed.
- Outcome: open as of 2026-09-18 — branch pushed and verified on the remote.

## 2026-09-18 — adam-local/sync-skills — edit

- Motivation: the documented `CLAUDE_CODE_SYNC_SKILLS=1 claude -p 'ok'` refresh
  is wrong on both branches of ADR 0010 — a syncing terminal refreshes itself,
  and a converged laptop has no mirror to refresh
  (old-registry issue 158).
- Change: the verify and record steps move to a cloud session, which always has
  the mirror and cannot opt out, and say why; the same correction lands in the
  freshness error, the `--record-account-state` refusal, `--report-issue`'s
  help and the tracking-issue body it writes. The upload half still names the
  laptop, because it still needs a browser. Branch
  `claude/own-the-terminal-skill-channel`.
- Eval: exempt (DESIGN.md non-coverage table) — "defer: machine-bound
  (WSL/WPF/browser surfaces)".
- Outcome: open as of 2026-09-18 — branch pushed and verified on the remote.


## 2026-09-18 — adam/skills-doctor — edit

- Motivation: Claude Code 2.1.273+ buckets the claude.ai account store at
  `synced/<organizationUuid>_<accountUuid>/`, so `--account-drift` read the
  flat path, found nothing, and printed "holds no skills — nothing to
  compare … 0 drifted" at exit 0 over 21 skills on disk — a false clean, and
  the shadow comparison (old-registry #122) went silent the same way
  (old-registry issue 157).
- Change: `resolve_account_store()` finds the bucket and refuses rather than
  guessing on a multi-account machine; `DriftReport.blocked` keeps "could not
  run" (exit 2) distinct from "0 drifted"; SKILL.md's account-store recipe and
  a new trap bullet. Branch `claude/account-mirror-bucket-layout` — the PR
  could not be opened from the session that did the work (`POST /pulls`
  returned 403 `Resource not accessible by integration`), so no number exists
  to cite yet; append a correcting entry with it once one does.
- Eval: first fixture added — skills-evals
  `evals/skills-doctor/bucketed-account-store`, branch
  `claude/skills-doctor-first-fixture`. Objective-only both ways:
  `--arm objective-only` on the pristine seed exits 1, 1/5 checks passed (the
  restraint check, correctly); `--arm objective-only --workspace <reference
  answer>` exits 0, 5/5. The A/B arms were NOT run — this session had no model
  access for them, so no with_skill/without_skill delta is claimed.
- Outcome: open as of 2026-09-18 — branch pushed and verified on the remote,
  PR pending the permission above.

## 2026-09-18 — adam-local/sync-skills — edit

- Motivation: same bucket move
  (old-registry issue 157).
  `--verify` exited 1 naming a manifest path no current CLI has, and told the
  operator to refresh a mirror that was already there; `--record-account-state`
  read the same constant, so the account half of ADR 0006's drift loop could
  not be re-recorded from any current CLI.
- Change: `resolve_account_mirror()` finds the bucket, keeps reading a flat
  mirror when there is none, and refuses — naming the candidates — when a
  machine has several and neither `oauthAccount` nor
  `$CLAUDE_CODE_ACCOUNT_UUID` resolves one; `--record-account-state` now writes
  nothing on a refusal, because a recording taken against an unread store
  claims every declared skill was never uploaded. SKILL.md gains a "where the
  mirror is" paragraph. Branch `claude/account-mirror-bucket-layout`, PR
  pending for the reason in the entry above.
- Eval: exempt (DESIGN.md non-coverage table) — listed under "defer:
  machine-bound (WSL/WPF/browser surfaces); faking the surface costs more than
  the churn justifies today".
- Outcome: open as of 2026-09-18 — branch pushed and verified on the remote.


## 2026-09-04 — adam-local/windows-elevation-from-wsl — create

- Motivation: wsl-automation's repo-specific "PowerShell invoked from WSL is
  never elevated" lesson; _agent-guidance#112/#113 proposed promoting it to
  base.md, and _agent-guidance#114 assessed it against ADR 0002 as a skill
  (conditional on one host, loud failure mode, nothing enforces it).
- Change: new skill, adam-local 1.1.0 -> 1.2.0
  (old-registry PR 152)
- Eval: skills-evals `evals/windows-elevation-from-wsl`
  ([skills-evals#59](https://github.com/Adam-S-Daniel/skills-evals/pull/59)),
  3 trials per arm on claude-sonnet-5, run exit 0 each time — with_skill
  7/7 objective checks in all three (judge 9.4 / 9.6 / 9.4); without_skill
  6/7 in all three, every miss `exported-before-handoff` (judge 10.0 under
  the first rubric, 7.2 / 7.4 after it was capped on the export). The
  delta is the export-before-overwrite step; the baseline already stops at
  one denial and hands over an elevated-prompt line.
- Outcome: opened 2026-09-04 as old-registry #152; merge is a human step (skill
  graduation), so the merge date is not recorded here

---

## 2026-08-29 — adam/disarm-inherited-reach — create

- Motivation: a fleet incident during the guidance-centralization work
  surfaced a procedure worth packaging (per old-registry PR #144: "the procedure a fleet
  incident turned out to need").
- Change: new skill
  (old-registry PR 144)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-29

## 2026-08-25 — adam/skills-doctor — edit

- Motivation: account-store drift was judged by timestamps, which reports
  false drift; content is the fact of the matter.
- Change: account drift became a content check, not a timestamp one
  (old-registry PR 142)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-25

## 2026-08-25 — adam/skills-doctor — edit

- Motivation: the hosted-session OR rule was stated outside the surface
  table, where readers had already stopped reading.
- Change: the OR moved into the surface table
  (old-registry PR 141)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-25


- Motivation: a fleet incident during the guidance-centralization work
  surfaced a procedure worth packaging (per old-registry PR #144: "the procedure a fleet
  incident turned out to need").
- Change: new skill
  (old-registry PR 144)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-29

## 2026-08-25 — adam/skills-doctor — edit

- Motivation: account-store drift was judged by timestamps, which reports
  false drift; content is the fact of the matter.
- Change: account drift became a content check, not a timestamp one
  (old-registry PR 142)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-25

## 2026-08-25 — adam/skills-doctor — edit

- Motivation: the hosted-session OR rule was stated outside the surface
  table, where readers had already stopped reading.
- Change: the OR moved into the surface table
  (old-registry PR 141)
- Eval: none — no eval exists yet
- Outcome: merged 2026-08-25
