# adam-agentskills

Adam Daniel's reusable agent skills, packaged as **Claude Code plugins** and as
cross-agent skills that follow the
[Agent Skills specification](https://agentskills.io/specification).

Skills are grouped into four **plugins** under `plugins/<plugin>/skills/<skill>/`,
named by audience and runtime (`[adam|adam-private]-[coding|non-coding|anything]-[local|anywhere]`;
see [ADR 0013](docs/decisions/0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md)),
and the repo root is a Claude Code **plugin marketplace**, `adam-agentskills`
(`.claude-plugin/marketplace.json`). The marketplace also publishes one
**federated plugin** — `cms-platform`, whose plugin root is that repo itself, so
it keeps its skills, its cadence and its review path there while this stays the
one marketplace to add. The exact same `SKILL.md` files are consumed
unchanged by Codex, Cursor, VS Code, and any other agent that reads the Agent Skills
format — so a skill is authored once and installs everywhere.

This repo is the **canonical upstream registry** for reusable skills. For where
skills live across repos, the public/private rule, and how a skill graduates into
this registry, see [`STRATEGY.md`](STRATEGY.md).

## Install — Claude Code

One command, on **Claude Code v2.1.275 or later** — it resolves the source,
offers to add the marketplace, then installs the plugin:

```bash
/plugin install adam-coding-anywhere --marketplace Adam-S-Daniel/adam-agentskills
```

On Claude Code versions before v2.1.275, add the marketplace first and install
by `plugin@marketplace`:

```bash
/plugin marketplace add Adam-S-Daniel/adam-agentskills
/plugin install adam-coding-anywhere@adam-agentskills
```

Either way the marketplace is added once, so the other plugins install from it
by name:

```bash
/plugin install adam-anything-anywhere@adam-agentskills
/plugin install adam-coding-local@adam-agentskills        # opt-in, machine-bound
/plugin install adam-non-coding-local@adam-agentskills    # opt-in, local Cowork
/plugin install cms-platform@adam-agentskills   # federated — fetched from Adam-S-Daniel/cms-platform
# …or browse and pick interactively:
/plugin
```

Skills are namespaced by plugin — invoke them as `/<plugin>:<skill>`, e.g.
`/adam-anything-anywhere:finding-unknowns`. To refresh later, update the
catalog and then the installed plugin caches explicitly:

```bash
claude plugin marketplace update adam-agentskills
claude plugin update adam-coding-anywhere@adam-agentskills
```

Starting with Claude Code v2.1.232, installing by `plugin@marketplace` also
refreshes the registered marketplace catalog automatically.
Run `claude plugin update` for each installed plugin that should be refreshed;
update `cms-platform@adam-agentskills` separately to refresh the federated
plugin from its own repository. Catalog refresh alone does not update installed
plugin caches. In Claude Code v2.1.268 and later, installs, enables, and
disables made in the interactive plugin menu apply when the menu closes. The
menu reloads plugins when it is safe; otherwise changes may wait for the next
session. Shell installs and updates can also need a new session or
`/reload-plugins`. See the [v2.1.232 release notes](https://github.com/anthropics/claude-code/releases/tag/v2.1.232),
[v2.1.268 release notes](https://github.com/anthropics/claude-code/releases/tag/v2.1.268),
and [plugin update guidance](https://code.claude.com/docs/en/discover-plugins#keep-plugins-updated).

### Plugins

Membership follows two questions: **who** the skill is for (coding work,
non-coding work, or anything) and **where** it can run (only on the owner's
machines, or anywhere). Each skill lives in exactly one real directory; no
plugin contains a symlink.

| Plugin | Default | For | Surfaces |
| --- | --- | --- | --- |
| `adam-anything-anywhere` | enabled | general thinking and writing skills, plus a startup hook that installs the fleet guidance and hooks that block unmarked GitHub writes, disabling a scheduled task and secrets in cloud environment variables | claude.ai web, iOS, Chrome, Desktop, and Claude Code |
| `adam-coding-anywhere` | enabled | CI, GitHub and skill-delivery skills | Claude Code terminals and cloud sessions |
| `adam-coding-local` | opt-in | machine-bound coding skills (WSL/Windows homes): settings sync, session and memory management, elevation from WSL | Claude Code on the owner's machines |
| `adam-non-coding-local` | opt-in; on in Windows, off in WSL/Linux on the owner's machines ([below](#which-bundles-on-which-os)) | PDF and Fastmail skills | the Claude Desktop app's local Cowork |

Sensitive skills live in the private sibling registry,
`Adam-S-Daniel/adam-agentskills-private`, as `adam-private-*` plugins.

`cms-platform` is the exception to that layout: it is **federated**, not
vendored — its entry names `Adam-S-Daniel/cms-platform` as the plugin root, so
its skills are never copied into this repo and never drift from it. It is
opt-in because it is platform-scoped (useful in cms-platform's own consumer
sites, noise everywhere else) and every enabled skill costs always-on context.

**Publishing and delivering are independent axes, on purpose.** The marketplace
says a plugin *exists* and *where it lives*; a consumer's
[`skills.lock`](skills.lock) says which plugins *that repo* installs and pins.
So `cms-platform` is published here and delivered by nothing in this repo's own
lock — which carries only the cloud-safe pair, `adam-anything-anywhere` and
`adam-coding-anywhere` — and that is the intended state rather than an
omission: the platform plugin is opt-in per consumer, and which plugins
another repo installs is not this repo's business.
Nothing cross-checks the two files against each other, and nothing should; a
gate coupling them would be enforcing a rule that isn't true. Written down here
because a deliberate gap nobody recorded is indistinguishable from an oversight.

**A federated `source` carries exactly `source` and `repo`** — never a
`ref`, `commit`, `version` or `path` key — and `scripts/check_consistency.py`
fails the build on one rather than leaving a reader to spot it. Checked against
the CLI's own plugin-source schema rather than assumed: a `github` plugin source
declares `repo` plus optional `ref` and `sha`, and nothing else. `path` belongs
to the separate *marketplace* source schema and `version` to the `npm`/`pip`
variants, so on a github source those two — and `commit`, and `branch` — are
undeclared and silently discarded. `ref`/`sha` may well be honoured, but this
repo refuses them too, as policy: pinning a federated plugin to a revision is
`skills.lock`'s job, where the pin is an immutable commit plus a sha256 per
skill that this repo can actually verify. A key that reads as a pin while
nothing here stands behind it is worse than no key at all.

This marketplace has **no `renames` map**: it is new, and the plugin names of
the retired `Adam-S-Daniel/agentskills` registry never existed in it. A plugin
name is a one-way door once enabled anywhere — renaming it means every app
that enabled it loses it.

**Migrating from the retired `agentskills` registry:** re-pin each consumer
repo's `skills.lock` to `Adam-S-Daniel/adam-agentskills` and the new plugin
names, then on each of the owner's durable machines re-run
`bash setup.sh --owner-machine` (in each home, Windows Git Bash and WSL).
That registers the new marketplaces, enables the new plugins and writes
`false` for the retired registry's plugins (`adam`, `adam-local`, `fastmail`,
`adam-personal`, `adam-private`), so nothing loads twice; it leaves the old
marketplace entries themselves in place — remove those with
`claude plugin marketplace remove`. Re-running it also cleans up the retired global sync-skills
pre-push hook ([ADR 0014](docs/decisions/0014-retire-the-account-zip-upload-channel.md)), which
otherwise points at a script that no longer exists and **blocks every `git push` from any repo**.

Available skills:

<!-- BEGIN GENERATED PLUGIN TABLE -->
| Plugin | Invocation | Description |
| --- | --- | --- |
| `adam-anything-anywhere` | `/adam-anything-anywhere:finding-unknowns` | Surface and resolve a task's ambiguities before, during and after implementation: blind-spot pass, self-interview, reference-driven specs, implementation notes, post-hoc explainer or quiz. |
| `adam-anything-anywhere` | `/adam-anything-anywhere:scheduled-task-setup` | Rules for a claude.ai scheduled task (routine) and a Claude cloud environment. |
| `adam-anything-anywhere` | `/adam-anything-anywhere:writing-adrs` | Write a Nygard-style Architecture Decision Record in docs/decisions/ for a non-obvious decision whose context won't fit a code comment and would rot in a PR description. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:audit-by-tracing` | Find hidden defects in a system or pipeline by tracing real items through one part at a time, with a second agent checking every finding. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:ci-job-performance` | Speed up a slow GitHub Actions job or test step using measurements, not guesses. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:disarm-inherited-reach` | Sever a scratch tree's inherited push path before anything runs in it. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:fan-out-triage` | Triage a large list of items (release notes, issues, alerts, findings; dozens to thousands) against one or more repos with parallel subagents, guarding against ID drift and a thin inventory. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:github-actions-repo-settings` | Configure and enforce GitHub repository security settings as code: require actions to be pinned to full-length commit SHAs, require approval for all outside collaborators' fork pull-request workflow runs, and protect the default branch via a repository ruleset. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:pinning-github-actions` | Pin GitHub Actions `uses:` refs the fleet's way: actions.lock lockfile or full commit SHA, reusable workflows, annotated tags, the cms-platform tag exception and the wait after a release. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:red-ci-adamdaniel-ai` | Diagnose and fix a red or blocked CI result after pushing to a cms-platform-style Jekyll site such as adamdaniel.ai. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:review-bash-ci-reliability` | Review bash scripts for CI/CD reliability issues. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:skills-doctor` | Diagnose skill DELIVERY health for the current session: name the surface, diff the expected set in `skills.lock` against what actually loaded (the session's own skill listing, `~/.claude/skills/`, the account `synced/<bucket>/manifest.json`, `claude plugin list`), attribute every skill to the registry and bundle it came from by reading the bootstrap hook's own install record rather than guessing, and flag silent shadowing and dangling payload references. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:vendor-release-impact-issues` | File or rewrite GitHub issues tracking how a vendor's or upstream project's release notes may affect your repos. |
| `adam-coding-anywhere` | `/adam-coding-anywhere:workflow-path-audit` | Audit GitHub Actions workflows for salient-path conditionals: every workflow triggered on pull_request or push must filter on the files/directories its steps depend on and skip with success when nothing salient changed. |
| `adam-coding-local` | `/adam-coding-local:budgeting-experiment-and-eval-runs` | Use before launching a scripted batch of `claude -p` runs or subagents (experiment, eval, replay, A/B, benchmark) so it fits the weekly allowance and the usage dashboard counts it. |
| `adam-coding-local` | `/adam-coding-local:launch-top-level-claude-session` | Launch a new top-level interactive Claude Code session in a new Windows Terminal tab, on Windows or in WSL, in a chosen folder, optionally remote-controllable and seeded with a prompt or handoff file. |
| `adam-coding-local` | `/adam-coding-local:migrate-claude-memory` | Inventory and clean up Claude Code auto-memory stores under ~/.claude/projects/*/memory/ on this machine: decoded paths, counts, sizes, freshness, orphaned stores for review, never deleting ambiguous ones. |
| `adam-coding-local` | `/adam-coding-local:sync-cc-settings-between-wsl-and-windows` | Sync Claude Code settings.json between the Windows and WSL homes, merging per property and keeping OS-bound keys per file. |
| `adam-coding-local` | `/adam-coding-local:tool-powershell` | Use when a PowerShell tool call fails with a bare "Exit code 1", fails the same way twice, or is refused as blocked or protected. |
| `adam-coding-local` | `/adam-coding-local:windows-elevation-from-wsl` | Handle "Access is denied" from powershell.exe or pwsh.exe run inside WSL: scheduled-task registration, service changes, LSA rights grants such as SeBatchLogonRight, HKLM writes or any other Windows state change from WSL. |
| `adam-non-coding-local` | `/adam-non-coding-local:add-from-address` | Add email addresses to a Fastmail account as "From" sending identities by triggering the add-from-address workflow in Adam-S-Daniel/fastmail-actions, with a dry-run preview. |
| `adam-non-coding-local` | `/adam-non-coding-local:add-received-from-addresses` | Find the Fastmail alias addresses you actually correspond through (distinct X-Delivered-To, minus existing identities) and add them as "From" identities via the add-received-from-addresses workflow in Adam-S-Daniel/fastmail-actions, with a dry-run preview. |
| `adam-non-coding-local` | `/adam-non-coding-local:compare-pdfpairs` | Compare PDF pairs (name.pdf + name<suffix>.pdf) under a folder to tell whether they print identically and whether their text differs, e.g. before deleting "-signed" or "-needsocr" duplicates. |
| `adam-non-coding-local` | `/adam-non-coding-local:fastmail` | Automate Fastmail via a local browser session: search mail, read threads and attachments, compose, send and reply. |
| `adam-non-coding-local` | `/adam-non-coding-local:ocr-pdfs` | OCR scanned PDFs with OCRmyPDF, preserve the originals, and review page appearance and searchable text before replacing any files. |
| `adam-non-coding-local` | `/adam-non-coding-local:pdf-ocr-audit` | Audit PDFs to see whether OCR is needed to make them text-searchable. |
| `adam-non-coding-local` | `/adam-non-coding-local:rename-pdfs` | Rename already-searchable PDFs in a specified folder to descriptive, date-prefixed names, proposing each name from the PDF's own content and prompting for per-file confirmation or edit before applying. |
| `cms-platform` | `/cms-platform:<skill>` — skills live in [Adam-S-Daniel/cms-platform](https://github.com/Adam-S-Daniel/cms-platform) | The cms-platform site machinery's own skills, federated from that repo rather than mirrored here: Decap /admin config rendering, AWS bootstrap and PR preview environments, Playwright e2e, CI watcher loops, stuck-PR triage, and the platform release/consumer-bump flow. |
<!-- END GENERATED PLUGIN TABLE -->

## Install — Codex, and what `setup.sh` does now

Codex installs these plugins from the same marketplace: register the catalog
with `codex plugin marketplace add Adam-S-Daniel/adam-agentskills` (see
[marketplace catalogs](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli))
and install the plugins you want.

**`setup.sh` no longer links skills anywhere**
([ADR 0017](docs/decisions/0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)).
It used to link every skill into `~/.agents/skills/`, `~/.agent/skills/` and
`~/.cursor/skills/`. With Codex installing the plugins, a link in
`~/.agents/skills/` would load every skill there twice; nothing on the owner's
machines reads `~/.agent/skills/`, and Cursor is not installed on them. Run it
once **in each environment** (Windows Git Bash *and* WSL — they have separate
`$HOME`s) to clean up after earlier versions:

```bash
bash setup.sh
```

On Windows, run it from Git Bash, or from PowerShell by full path:
`& 'C:\Program Files\Git\bin\bash.exe' setup.sh`. A bare `bash`
in PowerShell is WSL's launcher (`C:\Windows\System32\bash.exe`), so it sets up
the WSL home and leaves the Windows one untouched.

It **sweeps** `~/.agents/skills/`, `~/.agent/skills/`, `~/.cursor/skills/`,
`~/.gemini/skills/` and `~/.gemini/antigravity/skills/`: it removes only links
whose target lies in this repo's `plugins/` tree or in a retired `agentskills`
checkout beside this one, then removes each directory only if that left it
empty. Your own files and links there are untouched, and a home that is itself
a link somewhere else is left alone without looking inside.

> **Gemini / Antigravity was retired as a target (2026-08-14).** That is an owner
> **scope decision, not** a finding that those paths were dead — the Antigravity
> IDE genuinely does read `~/.gemini/antigravity/skills`.

**Claude Code never was in that list** — it's served by the marketplace
above. Linking the same skills into `~/.claude/skills` too would double-load them
(once as a namespaced plugin, once as a personal skill), so `setup.sh` also removes
any such links it created in earlier versions. Background and rationale:
[`docs/2026-06-05-skill-discovery-and-centralized-strategy.md`](docs/2026-06-05-skill-discovery-and-centralized-strategy.md).

On Windows it removes junctions through PowerShell — no admin required. The
script is idempotent.

### Owner machines only: `--owner-machine`

`bash setup.sh --owner-machine` (or `AGENTSKILLS_OWNER_MACHINE=1 bash setup.sh`)
additionally configures a machine the way the registry's owner runs it, and
is **not** for anyone else's machine:

- removes the retired global sync-skills pre-push hook (`hook.sync-skills-reminder`
  and `hook.sync-skills-private-reminder` in `git config --global`) if a
  previous run left it registered — idempotent, and a no-op on a machine that
  never had it ([ADR 0014](docs/decisions/0014-retire-the-account-zip-upload-channel.md));
- installs the fleet agent-checks git hooks with `scripts/install-agent-hooks.sh`
  ([ADR 0020](docs/decisions/0020-git-runs-the-checks-from-a-fleet-scoped-config-include.md));
- writes the empty fleet-guidance owner marker, `fleet-guidance/owner` under the
  config dir;
- installs the local Codex fleet-guidance launcher under `fleet-guidance/` in
  the data dir;
- in WSL, gives WSL git `core.autocrlf = true` for the Windows clones under
  `/mnt/`: it writes `~/.gitconfig-windows-clones` and adds
  `includeIf.gitdir:/mnt/.path` pointing at it when no include is set (an
  include pointing elsewhere is reported, not overwritten). Windows git checks
  files out with CRLF through its system config, which WSL git never reads, so
  without this WSL git reports every file in those clones as modified;
- converges `~/.claude/settings.json`: registers this marketplace and the
  owner's **private** one, enables the owner's plugins
  (`adam-anything-anywhere`, `adam-coding-anywhere`, `adam-coding-local`,
  `adam-private-anything-anywhere`), writes `false` for the account-synced
  copies and for the retired registry's plugins, and sets
  `syncClaudeAiSkills: false` — which turns off claude.ai account skills in
  that machine's terminals ([ADR 0010](docs/decisions/0010-let-pinned-channels-own-the-terminal.md),
  [ADR 0013](docs/decisions/0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md)),
  and sets `disableSkillShellExecution: true`, so `` !`cmd` `` lines and
  ```` ```! ```` blocks in a skill never run as shell commands
  ([docs](https://code.claude.com/docs/en/skills); no skill here uses them);
  and applies the per-OS bundle policy below;
- in Windows Git Bash, registers the `adam-clone-sync` scheduled task by
  running `plugins/adam-coding-local/hooks/clone-sync/Register-CloneSyncTask.ps1`
  through `pwsh.exe` (warns if PowerShell 7 is missing). See "Clone sync" below.

Without the flag none of these steps runs, and the script says how to opt in.

#### Clone sync

`adam-coding-local` ships two hooks that keep this machine's clean clones on
the remote default branch
([ADR 0017](docs/decisions/0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)):
after a successful `gh pr merge` or `*merge_pull_request` tool call, and at
session start, they start `hooks/clone-sync/clone-sync.sh` detached for that
repo. It fast-forwards only a clone that is on the default branch, has no
tracked changes, has no operation in progress and is not a linked worktree,
and never stashes, resets or forces. The hooks run in Claude Code and in Codex
(which asks once to trust each hook definition). On Windows the
`adam-clone-sync` scheduled task runs the INSTALLED plugin's
`clone-sync.sh --all` every 30 minutes and at logon, and the same inside any
WSL distro that is already running. Logs are under `~/.cache/clone-sync/`.

#### API-credit lane (Claude Code only)

When a weekly subscription window is more than half elapsed and ahead of pace,
or at 98% or more, or a credit grant is in its last 7 days with more than $10
left, `adam-coding-local` tells Claude Code sessions to delegate
with `claude-credit -p "<task>"` instead of the Agent tool, and the child is
billed to the owner's monthly API credit grant through workload identity
federation
([ADR 0018](docs/decisions/0018-api-credit-lane-for-claude-code.md)). The
gate reads the usage collector's `usage.json`, spreads each grant over the
weeks it has left, and allows two runs at a time across Windows and WSL. The
hooks print nothing while the lane is closed. The owner's settings live in
`<Windows home>/.config/claude-credit/config.json`, outside this repo;
`hooks/credit-lane/config.example.json` shows its shape. Exit 75 (closed or
busy) and 76 (credit unavailable) mean: use the Agent tool.

#### Which bundles on which OS

The two `-anywhere` bundles and `adam-coding-local` are the same on every
durable machine. `adam-non-coding-local` is not, so the default for any new
machine of the owner's is:

| Bundle | Windows | WSL / Linux | macOS |
| --- | --- | --- | --- |
| `adam-anything-anywhere`, `adam-coding-anywhere`, `adam-coding-local` | on, from the marketplace | on, from the marketplace | on, from the marketplace |
| `adam-non-coding-local` | **on**, left as it arrives | **off** | untouched (no decision) |

Why: its seven skills (add-from-address, add-received-from-addresses, fastmail,
ocr-pdfs, pdf-ocr-audit, rename-pdfs, compare-pdfpairs) are Windows, browser
and document workflows. `/skill-doctor` on WSL measured them at about 1.3k
tokens of always-on descriptions per turn and zero uses in 7 days (2026-10-05).

On WSL and Linux, `setup.sh --owner-machine` writes `false` for
`adam-non-coding-local@synced` (the claude.ai account sync, which brings the
bundle in even with `syncClaudeAiSkills: false`) and for
`adam-non-coding-local@adam-agentskills` (a marketplace install), because
disabling one source leaves the other loading. It installs nothing, and it
writes `false` on every run, so a manual `claude plugin enable` on Linux lasts
only until the next run. On Windows it writes nothing and never turns off a
copy it finds. Rationale and alternatives:
[ADR 0015](docs/decisions/0015-turn-the-non-coding-local-bundle-off-on-linux-and-wsl.md).

### Agent Plugins v1 — the root `plugin.json`

Each plugin ships **two** manifests, on purpose:

| File | Read by |
| --- | --- |
| `plugins/<plugin>/plugin.json` | [Agent Plugins 1.0.0](https://agent-plugins.org) clients — Codex, VS Code, Cursor, GitHub Copilot |
| `plugins/<plugin>/.claude-plugin/plugin.json` | Claude Code |

Claude Code is **not** an Agent Plugins conformant client and is absent from the
spec's client roster, so it keeps its own manifest; the two coexist rather than
one replacing the other. Neither declares the skills — the spec discovers them
by convention at `<plugin-root>/skills/`, which this repo's layout already
satisfies. Because both are shipped, both can drift, so
`scripts/check_agent_plugins.py` validates the root manifests against the
schema **vendored** at `schemas/agent-plugins-1.0.0-plugin.schema.json` (the
spec repo publishes no tags or releases, so there is nothing to pin a fetch to)
and cross-checks `name` + `version` between each pair. It runs in CI.

The schema is closed, and requires only `$schema` and `name`. The
marketplace-only keys `category` and `defaultEnabled` are **invalid** in a root
manifest, and there is no `skills` key at all.

Measured minimum client versions:

- **Codex ≥ 0.147.0 (historical measurement)** — established by source-diffing release tags
  `rust-v0.146.0` vs `rust-v0.147.0`. It accepts **only** the exact canonical
  `$schema` string; anything else is rejected as "unsupported Agent Plugins
  schema".
- **VS Code ≥ 1.131.0** — established by tag-bisecting
  `src/vs/platform/agentPlugins/common/agentPluginParser.ts`. Never announced
  in the release notes.
- **Cursor** — reads it (verified in the newest CLI build); no changelog names
  it and no minimum is established.
- **GitHub Copilot** — has read a root `plugin.json` as its own long-standing
  format; declaring `$schema` is what opts into Agent Plugins v1 semantics
  (GA 2026-08-12). No minimum established; measured working on 1.0.79 and 1.0.80.

**Codex needs no extra marketplace file.** Its marketplace search path includes
`.claude-plugin/marketplace.json` alongside `.agents/plugins/marketplace.json`,
so the file this repo already has is the one it reads — verified live
(`codex plugin add <plugin>@<marketplace>` installed every skill of the
plugin; measured against the retired `agentskills` registry, whose
marketplace file had the same layout). That is historical compatibility
evidence, not a current test of remote installation from this registry.

As checked against the [current Codex plugin documentation on 2026-10-06](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli),
register the catalog with `codex plugin marketplace add Adam-S-Daniel/adam-agentskills`.
Since 2026-10-08 Codex installs this registry's plugins from that catalog,
which is why `setup.sh` no longer links skills for it (ADR 0017).

<!-- Do NOT add .agents/plugins/marketplace.json. Codex 0.147.0's
     MARKETPLACE_MANIFEST_RELATIVE_PATHS is [".agents/plugins/marketplace.json",
     ".agents/plugins/api_marketplace.json", ".claude-plugin/marketplace.json",
     ".cursor-plugin/marketplace.json"] — this repo's existing
     .claude-plugin/marketplace.json is already read. A second marketplace file
     would create a second source of truth for zero gain. -->


## Hosted agents — Claude Code on the web, claude.ai

Hosted sessions start with **no user plugins and no marketplace adds** — but
`~/.claude` is not empty: the claude.ai account store is already present at
`~/.claude/skills/synced/` and loads from turn one (see "The claude.ai account
store" below). The repo clone can additionally *write* into `~/.claude`; that
write is the delivery channel for ephemeral surfaces. What works where:

- **Claude Code on the web / cloud sessions**: files committed to the repo being
  worked on — `CLAUDE.md`, `AGENTS.md`, `.claude/settings.json`, `.claude/skills/` — are all picked up. Repo-declared `extraKnownMarketplaces` +
  `enabledPlugins` are honored for *local* teammate sessions, but as of 2026-07
  they do **not** install anything in cloud sessions (verified by experiment —
  see [ADR 0001](docs/decisions/0001-consolidate-plugins-into-bundles.md),
  "Experiment evidence"; matches anthropics/claude-code#32606).
  Re-checked 2026-12-15 on Claude Code 2.1.347, whose release notes say
  plugins in a person's own `enabledPlugins` that were not on the computer yet
  now load: still true. A fresh cloud session on a scratch repo that commits
  both keys had an empty `installed_plugins.json`, no `known_marketplaces.json`
  and none of the plugin's skills. In headless runs with the same keys in
  user settings, the plugin usually installed in the background, but its
  skills loaded only from the next start, which an ephemeral cloud container
  would not reach
  ([#251](https://github.com/Adam-S-Daniel/adam-agentskills/issues/251)).
- **The bootstrap hook** — [`.claude/hooks/skills-bootstrap.sh`](.claude/hooks/skills-bootstrap.sh),
  armed as a `SessionStart` hook in `.claude/settings.json`. It fetches the
  registry and copies the locked plugins' skill directories into `~/.claude/skills`, so
  the skills are live for **turn one** of a hosted session and are inherited by
  any subagent that session spawns. A committed hook, not a vendored mirror, is
  therefore all a consumer repo needs (experiment
  [E2](docs/experiments/E2-sessionstart-skill-bootstrap.md), incl. why
  `claude plugin install` is *not* a substitute).
  What it installs is pinned and integrity-checked by
  [`skills.lock`](skills.lock) — registry, an immutable commit SHA, and a sha256
  per skill — because fetching instruction text at session start is a
  supply-chain surface; re-pin it with
  `python3 scripts/generate_skills_lock.py --repin`, which inherits the lock's
  registry, bundles and federated `sources` instead of taking them off the
  command line (a bare re-run drops every source the command line does not
  repeat, and exits 0). The hook is a no-op on a durable
  machine (the marketplace install is authoritative there), it skips any skill
  the project already owns in `.claude/skills/` (personal skills shadow project
  ones), and it always exits 0 — a failure downgrades to a one-line
  `skills: DEGRADED — …` notice naming the knob to fix.
  It also **removes** a skill that later leaves the lock, so a withdrawn or
  renamed one stops loading instead of living on under a clean verdict — but
  only one it installed itself and nobody has edited since, tracked in
  `~/.claude/skills/.skills-bootstrap-installed.json` and scoped to the
  registries and bundles the locks still declare. A hand-placed skill, the
  skills of a repo that is **not in this session**, and the account-sync
  `synced/` store are never touched; an edited one is kept and named in the
  verdict rather than deleted.

  In a session opened on several repos it reads **every** repo's lock and
  installs the union, so a repo in the same session is no longer "another
  repo" — its skills are this run's too. Two locks naming one skill directory
  at the same digest collapse to one install. At different digests neither
  installs, and the verdict names the locks that disagree. The one exception:
  when both locks pin the same registry, one pin descends from the other, and
  the newer pin is on the registry's default branch with the same copy of the
  skill the default branch has today, the newer pin installs, verified against
  its own lock
  ([ADR 0022](docs/decisions/0022-install-the-newer-pin-when-one-lock-descends-from-the-other.md)).
  See
  [ADR 0007](docs/decisions/0007-install-the-union-of-every-discovered-lock.md),
  and [`docs/multi-repo-delivery.md`](docs/multi-repo-delivery.md) for the
  wiring such a session needs before any of it runs.
- **Codex Cloud**: invoke the same script during environment setup and
  maintenance with `bash .claude/hooks/skills-bootstrap.sh --codex-cloud` from
  the project root (or set `CLAUDE_PROJECT_DIR` to that root). This explicit
  mode reads only that project's `skills.lock`, verifies the same pinned
  sources and digests, and installs into `~/.agents/skills/`. A project
  without its own lock opts out cleanly, even when a child or the script's
  registry has one. A degraded delivery exits nonzero so setup stops; the
  no-argument Claude hook stays fail-soft. Codex Cloud mode does not write to
  `~/.claude`.
- **The claude.ai account store** is the *only* channel that reaches claude.ai
  chat, Cowork, Claude in Chrome, and mobile, and it also loads in Claude Code
  on the web / cloud sessions alongside whatever the repo delivers; where both
  carry the same skill NAME the hook's copy wins
  ([E5](docs/experiments/E5-account-store-vs-hook-precedence.md)). It can't be
  repo-scoped ([ADR 0002](docs/decisions/0002-limit-account-store-to-repo-independent-skills.md)).
  The account's skills now come from this repo as a repo-synced personal
  marketplace — enabled once on claude.ai and once in the Desktop app, and
  updated by hand ("Check for updates" plus a Desktop restart) — rather than
  from ZIP uploads. The uploader and its drift loop were retired once that
  channel was confirmed on every surface:
  [ADR 0014](docs/decisions/0014-retire-the-account-zip-upload-channel.md)
  (background: [ADR 0013](docs/decisions/0013-start-a-fresh-public-registry-grouped-by-audience-and-runtime.md),
  [E6](docs/experiments/E6-account-plugin-channel.md)).
- **Memory**: this repo keeps none in git, and hosted sessions do not see
  machine-local stores (see the Memory section in [`STRATEGY.md`](STRATEGY.md)).
  Durable repo facts live in `AGENTS.md`; the `migrate-claude-memory` plugin
  still inventories machine-local stores.

## Repo layout

```
.claude-plugin/marketplace.json       # catalog: 4 local plugins + 1 federated (no renames map)
plugins/
  <plugin>/                           # adam-anything-anywhere | adam-coding-anywhere |
                                      # adam-coding-local | adam-non-coding-local —
                                      # LOCAL plugins only; cms-platform is federated
    plugin.json                       # Agent Plugins 1.0.0 manifest
    .claude-plugin/plugin.json        # Claude Code plugin manifest
    skills/<skill>/SKILL.md           # one real dir per skill (+ scripts/, tests/, hooks/)
    hooks/hooks.json                  # harness-agnostic hooks (ADR 0017): coding-local, anything-anywhere
    hooks/claude-code.json            # Claude-only hooks (ADR 0018, 0023): coding-local, anything-anywhere
    bin/claude-credit                 # adam-coding-local: the API-credit lane wrapper
schemas/                              # vendored Agent Plugins schema (pinned by sha256)
scripts/                              # checks (consistency, …) and their tests
docs/decisions/                       # ADRs (see 0013 for the current plugin layout)
setup.sh                              # sweep old skill links; --owner-machine configures a machine
```

Validate the marketplace and any plugin with `claude plugin validate <path>`.

## Global Instructions

I put the following in Claude desktop app -> Settings -> Cowork -> Global instructions 🤞:

> When it seems likely to be beneficial, create/update skills. Follow
> https://agentskills.io/specification and validate with `claude plugin validate`.
> Skills live in plugins grouped by audience and runtime: add a new skill as
> `plugins/<plugin>/skills/<skill>/SKILL.md` in the right plugin —
> `adam-anything-anywhere` for general skills usable everywhere,
> `adam-coding-anywhere` for cloud-safe coding skills, `adam-coding-local` for
> machine-bound coding skills, `adam-non-coding-local` for local non-coding
> ones — no new plugin.json or marketplace entry needed.
> Do **not** use `claude plugin init` — it
> scaffolds into `.claude/skills`, which is not this repo's marketplace layout.
> Never rename skill directories or plugins. Open a PR against `main` in
> https://github.com/Adam-S-Daniel/adam-agentskills. Then fetch and pull in WSL and Windows
> under `~/repos` and `%USERPROFILE%\repos`, and run `bash setup.sh --owner-machine` in both WSL and
> Windows Git Bash so each home is converged — Claude Code and Codex install the
> plugins from the marketplace, not from `.claude/skills` or per-agent skill
> directories.
