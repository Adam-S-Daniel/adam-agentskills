# 0023. Deliver the fleet guidance from a plugin hook that fetches it

- **Status:** Accepted
- **Date:** 2026-11-01
- **Deciders:** Adam Daniel

Builds on [ADR 0016](0016-open-plugin-folders-and-gate-runtime-changes-on-owner-approval.md),
which gates a plugin's runtime changes on the owner's approval, and
[ADR 0017](0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md),
which keeps Claude-only hooks out of `hooks/hooks.json`.

## Context

The fleet's managed guidance is `agents-md/base.md` in the public repo
Adam-S-Daniel/_agent-guidance. It reaches a Claude Code session through one
path: a `fleet-memory.sh` SessionStart hook that each fleet repo carries in its
own `.claude/hooks/`. The hook writes a marked block into `~/.claude/CLAUDE.md`
(user memory), and the same session then loads it.

**A session that starts with no fleet repo attached runs no such hook, so it
gets no guidance.** Three shapes follow from how the hook is found:

- a cloud session started from claude.ai chat, which has no repo at start;
- a project thread whose environment has no user-scope wiring;
- a local session in a folder that is not a fleet repo.

`adam-anything-anywhere` is default-enabled, and claude.ai syncs it into cloud
sessions, so it is a delivery path that reaches those sessions without a repo.

**Bundling a copy of `base.md` and syncing it would cost an owner approval and
a version bump on every change.** A hook change waits on the
`plugin-runtime-review` environment (ADR 0016), and a release needs a version
bump so `plugin update` can fire ([ADR 0009](0009-bump-bundle-versions-on-every-release.md)).
`base.md` had 47 commits in October 2026.

**`fleet-memory.sh` orders writes to the shared block by a stamp**: the
payload's git commit time, or 0 outside git. A block with a higher stamp is
kept. A payload downloaded to a temp file sits in no checkout, so it would
stamp 0 and lose every contest. The companion `_agent-guidance` change
([#392](https://github.com/Adam-S-Daniel/_agent-guidance/pull/392)) adds
`FLEET_GUIDANCE_PAYLOAD_STAMP`: set to decimal epoch seconds together with
`FLEET_GUIDANCE_PAYLOAD`, it is the payload's stamp. The script ignores a
stamp with more than ten digits or more than a day in the future, because an
installed stamp never decreases and one implausible value (a millisecond epoch,
a date written `YYYYMMDDhhmmss`) would keep every later delivery out. A rejected
stamp behaves as an unset one.

## Decision

**The plugin's own SessionStart hook fetches the current `base.md` from GitHub
and installs it through a bundled `fleet-memory.sh`.** The hook code stays
bundled and gated; only the guidance text is fetched. A bundled copy of
`base.md` is the offline fallback.

**Files** under `plugins/adam-anything-anywhere/hooks/`:

- `claude-code.json`, named by `.claude-plugin/plugin.json`'s `hooks` key. One
  SessionStart group, matcher `startup|resume|fork`, one command hook,
  `timeout` 30 (split in two on 2026-12-08: see the update below). `clear` and `compact` are left out because the block was
  installed when the session began. There is **no `hooks/hooks.json`**: both
  Claude Code and Codex load that file, and this hook is Claude-only by design
  (ADR 0017). Codex reads neither the Claude manifest nor this file, and Codex
  already gets the guidance through its own registration in `_agent-guidance`.
  The root Agent Plugins `plugin.json` gets no `hooks` key.
- `fleet-guidance/on-session-start.sh`, the plugin's own hook.
- `fleet-guidance/fleet-memory.sh` and `fleet-guidance/fleet-guidance.md`:
  verbatim copies from `_agent-guidance` (the script from the companion
  change's commit, the payload from `main`'s `agents-md/base.md`). They are
  refreshed only by a reviewed pull request and never edited here.

**The command line** is `/usr/bin/env bash "${CLAUDE_PLUGIN_ROOT}/hooks/fleet-guidance/on-session-start.sh"`.

- The first word is `/usr/bin/env`, not a bare `bash`, so the rule in
  `scripts/check_consistency.py` that rejects a bare `bash` (ADR 0016) accepts
  it. On Windows, Claude Code runs a shell-form hook in Git Bash, where
  `/usr/bin/env` resolves Git Bash's own `bash` and not WSL's launcher.
- Naming the interpreter means the script's execute bit is not needed. The hook
  also runs the bundled `fleet-memory.sh` as `"$BASH" "$HERE/fleet-memory.sh"`
  for the same reason. **Measured:** the claude.ai-synced copy of this plugin
  (version 1.0.1, which predates the hook) holds every file at mode 0644 with
  1980 dates, so a synced copy has no execute bits. That supports `/usr/bin/env bash`, at the
  cost of one extra process.
- **UNVERIFIED:** whether claude.ai's sync carries `hooks/` and the manifest's
  `hooks` key into cloud sessions, and runs them. The synced copy that was
  measured has no hook, so the question stays open until a hooked version has
  synced.

**What the hook does, in order.** It never reads stdin, never exits non-zero,
and prints the verdict line, plus one source line when it falls back.

1. A nonempty `FLEET_GUIDANCE_PAYLOAD` in the environment means another
   delivery owns the session (an eval harness, for example): print nothing and
   exit.
2. `FLEET_GUIDANCE_SKIP` set to anything `fleet-memory.sh` treats as on
   (it treats `""`, `0`, `false`, `no` and `off`, in any case, as off): run the
   bundled script with no payload override, which removes any installed block
   and prints the skipped verdict. No network.
3. `FLEET_GUIDANCE_FETCH` set to `0`, `false`, `no` or `off`, a missing `curl`,
   a missing `git`, or no temp directory: fall back.
4. Ask git for the commit at the HEAD of `main`: a commit-only shallow fetch
   into a bare repository that exists only inside the run's private temp
   directory, then read the commit's sha and committer time.

   ```
   git init -q --bare --template= "$tmp/g"
   git --git-dir="$tmp/g" \
     -c credential.helper= -c core.askPass= -c core.hooksPath=/dev/null \
     -c protocol.allow=never -c protocol.https.allow=always \
     -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=5 \
     fetch -q --no-tags --depth=1 --filter=tree:0 \
     https://github.com/Adam-S-Daniel/_agent-guidance refs/heads/main
   git --git-dir="$tmp/g" log -1 --no-show-signature --format='%H %ct' FETCH_HEAD
   ```

   All three commands run under `env -u GIT_DIR -u GIT_WORK_TREE -u
   GIT_COMMON_DIR -u GIT_INDEX_FILE -u GIT_OBJECT_DIRECTORY -u
   GIT_ALTERNATE_OBJECT_DIRECTORIES -u GIT_SHALLOW_FILE -u GIT_NAMESPACE -u
   GIT_GRAFT_FILE GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never GIT_ASKPASS=`.

   - **Repository location.** It uses `--git-dir` and never `-C`, and drops every
     variable that names a repository. An inherited `GIT_OBJECT_DIRECTORY` would
     write the fetch's pack into another repository, and an inherited
     `GIT_WORK_TREE`, `GIT_COMMON_DIR` or `GIT_SHALLOW_FILE` makes the fetch
     fail. `GIT_CONFIG_*` is kept, because a cloud session's settings can live
     there.
   - **No prompt of any kind.** `GIT_TERMINAL_PROMPT=0` and `credential.helper=`
     do not stop `GIT_ASKPASS` or `SSH_ASKPASS`, which VS Code terminals and
     Linux desktops set, so a 401 (the repository going private, say) would raise
     a dialog. An empty `GIT_ASKPASS` ends git's askpass chain, `SSH_ASKPASS` and
     `core.askPass` included, and `-c core.askPass=` repeats it.
   - **https only.** `protocol.allow=never` with `protocol.https.allow=always`
     means a user's `url."git@github.com:".insteadOf https://github.com/` cannot
     send the fetch over ssh with their key; the fetch fails and the hook falls
     back. A user who exports `GIT_ALLOW_PROTOCOL` chooses their own protocols:
     it takes precedence over these settings and the hook leaves it alone.
   - **Signatures.** `--no-show-signature` keeps a user's `log.showSignature=true`
     from putting gpg's report ahead of the `%H %ct` line, which would make every
     session fall back.
   - **The user's other git config is kept**, because a cloud session's proxy
     authentication may live there.

   **The fetch runs under a watchdog, on every platform.** git has no connect
   timeout (`http.lowSpeedLimit` and `http.lowSpeedTime` apply only once data
   flows), macOS has no `timeout`, and bash defers a trap while a foreground
   child runs, so a blackholed proxy would hold the hook until git gave up and a
   SIGTERM would have no effect until then. The hook starts git in the background
   and a watcher beside it (`sleep "$limit"`, then `kill -TERM` on git, with its
   stdio detached so a leftover sleep cannot hold the hook's stdout open, and a
   TERM trap that stops and reaps its own sleep), and waits for git with the `wait` builtin, which lets the HUP, INT and TERM trap
   fire at once. When git ends the hook stops the watcher. When the limit passes
   first, git is stopped and the hook falls back. Every pid is checked as an
   integer above 1 before any `kill`, and a stop also reaches the stopped
   process's direct children where `pgrep` exists, because `git fetch` hands the
   transfer to a `git remote-https` child that otherwise outlives it. The EXIT
   trap stops any job running in the background, then removes the temp
   directory. The watcher signals git only while the hook's own shell is still
   alive, so a hook killed outright (SIGKILL runs no trap) cannot leave it
   signalling a pid that has since been reused, and the cleanup ignores further
   HUP, INT and TERM once it starts, so a second signal cannot cut it short.

   **The limit is 15 seconds, or `FLEET_GUIDANCE_FETCH_TIMEOUT` when that is an
   integer from 1 to 60.** Any other value means 15. Raise it for a slow link,
   but the hook's own `timeout` is 30 seconds and the download can take 5 of
   them, so a value above 25 can outlast the hook and leave no verdict. The
   tests set it to 1 and put a `git` first on `PATH` whose `fetch` hangs for 30
   seconds, so they exercise the watchdog without waiting out the default; a
   second case sends SIGTERM to the hook while that fetch hangs.

   Measured, the fetch transfers one object, the commit, in under a second. The
   hook strips carriage returns from the `log` output, because a Windows git can
   end the line with `\r\n`, and checks it in bash: the sha is 40 lowercase hex
   digits and the epoch is one to ten digits with no leading zero, which is the
   range the script accepts. A failed or stopped fetch, a failed `log`, or output
   that fails the check, falls back with the reason `the commit lookup failed`.

   **Why git and not the REST API.** In claude.ai cloud sessions the egress
   proxy answers `api.github.com` with HTTP 403 ("GitHub access to this
   repository is not enabled for this session") for any repo not attached to the
   session, public ones included. `raw.githubusercontent.com` and git
   smart-HTTP pass.
5. Download `agents-md/base.md` **at that commit's sha**, so the bytes are the
   ones the stamp describes and not whatever `main` has moved to.
6. Accept the download only if it is nonempty, at most 1 MiB, and starts with
   the exact bytes `# AGENTS.md`, a blank line, and
   ``> **Managed by [`_agent-guidance`].**``.
7. Run the bundled `fleet-memory.sh` with `FLEET_GUIDANCE_PAYLOAD` set to the
   download and `FLEET_GUIDANCE_PAYLOAD_STAMP` set to the commit epoch. Its
   verdict line passes through unchanged.

**The hook never reads anything from the session's project directory.** It
consults neither `CLAUDE_PROJECT_DIR` nor any file under it. A repo the user
opens can carry any data file, and this hook writes the user's GLOBAL
`~/.claude/CLAUDE.md`. A repo's own SessionStart hook needs a settings entry
that workspace trust gates; a plain data file would need nothing, and could be a
symlink to a secrets file or carry arbitrary instructions with a far-future git
commit date that pins the stamp.

**A fallback** runs the bundled script on the bundled `fleet-guidance.md`, then
prints one line: `fleet-guidance-source: the adam-anything-anywhere plugin's
bundled copy (<reason>), which can be older than _agent-guidance main`. The
reason is one of: fetching is off, curl is not installed, git is not installed,
cannot create a temporary directory, the commit lookup failed, the base.md
download failed, or the downloaded base.md failed validation.

**The stamp is the committer date of `main`'s HEAD, not of the last commit that
touched `base.md`.** The HEAD commit's date is never earlier than the merge that
delivered the current `base.md`. A history filtered to the file returns the
commit that authored the change, and for a merged branch that commit predates
the merge, so a delivery stamped from it could lose to an older copy.

**Transport.** The download uses `curl -q -fsS --proto '=https' --proto-redir
'=https' --connect-timeout 3 --max-time 5 --max-filesize 1048576`. `-q` is the
first argument so curl ignores `~/.curlrc`: a `write-out` there would print into
the session's context and `location` would turn redirects back on. There is no
`-L`, so no redirect is followed, and curl is given no token or auth header of
any kind. The git step adds no credentials, disables credential helpers and
prompts, and allows only https, but git applies the user's own config, such as
`url.<base>.insteadOf` between https URLs or `http.extraHeader`.

`adam-anything-anywhere` moves from 1.0.1 to 1.1.0 (ADR 0009). The hook and the
three files above are runtime changes, so the pull request waits on the
`plugin-runtime-review` environment, which only the owner approves.

## Consequences

- Every session with the plugin enabled makes a commit-only git fetch and one
  raw download at start, about 25 kB of `base.md` and one git object. The worst
  case is bounded at about 20 seconds (the watchdog's 15 for the fetch, set by
  `FLEET_GUIDANCE_FETCH_TIMEOUT`, and `--max-time 5` for the download), inside
  the hook's 30-second `timeout`, on every platform. A failure is bounded the
  same way, and a SIGTERM ends the hook at once. No GitHub API call is made.
- In a fleet repo session both this hook and the repo's own `fleet-memory`
  hook run, and the higher stamp wins. The repo's hook stamps its checkout's
  copy with that checkout's git time; this hook stamps `main`'s copy with
  `main`'s HEAD time, which is usually the higher. So a branch checkout of
  `_agent-guidance` can load `main`'s guidance once `main` has moved past the
  branch's last commit. **Read the branch's `base.md` directly when that
  matters.** An equal version only refreshes an older stamp, and when two writes
  race the last atomic rename wins, which `_agent-guidance`'s
  [ADR 0016](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0016-the-freshest-delivery-wins-the-shared-global-block.md)
  accepts.
- The plugin never reads the project directory, so no repo a user opens can
  steer what reaches the global `~/.claude/CLAUDE.md` through this hook.
- The bundled `fleet-memory.sh` and `fleet-guidance.md` are refreshed only by a
  reviewed pull request, so the fallback can lag `main`. The extra
  `fleet-guidance-source:` line is how a session tells.
- **The text a session loads is whatever `_agent-guidance`'s `main` holds when
  it starts.** It arrives outside this repo's runtime-review gate, so the trust
  rests on `_agent-guidance`'s branch protection and on GitHub. The validation
  checks the header and the size, not the meaning.
- This marketplace is public. Anyone who installs the plugin gets the fleet
  guidance in their user memory, unless they set `FLEET_GUIDANCE_SKIP` or
  disable the plugin. Content outside the managed markers is left untouched.
- Codex is not covered by this file. It keeps its own registration in
  `_agent-guidance`.
- Hosts that block `raw.githubusercontent.com`, or git smart-HTTP to
  `github.com`, get the bundled copy every time.

## Update 2026-12-07: a temporary trimmed-guidance experiment switch

For a three-week test, the laptop hook and the cloud sessions choose between
`base.md` and a trimmed file. Both fetch
`experiments/trimmed-guidance/schedule.json` from `_agent-guidance` at the same
commit as `base.md` and read it in bash, with no JSON tool. The trimmed file is
installed with the same stamp as `base.md`, so a session with the other arm
replaces the block in either direction. `FLEET_GUIDANCE_ARM=full|trimmed` forces
an arm.

- **Laptop:** `on-session-start.sh` follows the schedule's `laptop_arms` for
  today's date in America/New_York and appends each choice to
  `${XDG_STATE_HOME:-$HOME/.local/state}/fleet-guidance/arm-log.tsv`.
- **Cloud:** arms are drawn **per session**, not per setup. The setup script
  still installs the full file into the environment snapshot, exactly as before
  (and keeps that copy and its stamp beside the hook), and additionally writes
  `/root/.claude/fleet-guidance-arm/on-session-start.sh` and registers it as a
  user-scope `SessionStart` hook (matcher `startup` only, so a resume or
  compaction never switches arms mid-session). Inside the schedule's window it
  draws trimmed with the schedule's `cloud_trimmed_share` and installs the
  trimmed file, or installs `base.md` so a trimmed block left by an earlier
  session in a reused container cannot linger; outside the window, or when the
  schedule is unusable, it installs `base.md` too. When the network or `base.md`
  fails and the installed block is a trimmed one this hook put there, it puts the
  saved full copy back at the higher of the two stamps. It prints nothing to
  stdout and logs to `fleet-guidance-arm/arm-log.tsv`. Nothing at setup time
  tells a scheduled routine session from an interactive one, so every session
  draws. A merged change to the setup script reaches an environment when its
  roughly 7-day setup cache expires or its setup text changes.
- **One writer in the cloud:** the plugin hook also runs in cloud sessions, so
  when `CLAUDE_CODE_REMOTE=true` and the arm hook file exists the plugin hook
  does nothing after its skip and payload checks (a resume or fork cannot reinstall
  the day's laptop arm), and the arm hook does the refresh. On an old snapshot
  without the arm hook, the plugin hook installs the full file only.
- **Fallbacks:** a plugin-hook fallback to the bundled copy after a trimmed
  install passes the block's own stamp, so the bundled copy replaces it instead
  of being kept out by it. The day is read only when `date +%Z` says EST or EDT in
  America/New_York; without zoneinfo the schedule counts as unavailable.

This is an experiment switch, not a new delivery design. **End it** by letting
the schedule's end date pass or by deleting the schedule file on `_agent-guidance`
main; then remove the switch from both scripts in a later pull request. **It fails
to the full file**: a missing, malformed or out-of-range schedule, a schedule
naming any other payload path, or a trimmed download that fails or lacks the
header installs `base.md` exactly as before.

## Update 2026-12-08: a resume or fork keeps the installed block

`claude-code.json` now has two SessionStart groups: `startup` runs the hook as
before, and `resume|fork` runs it with `--keep-installed`, which exits without
writing when `~/.claude/CLAUDE.md` already holds a complete fleet guidance block
and installs as on startup when it does not.

Why: a transcript check of the last 30 days (WSL and Windows homes) found that
when a resumed session's `~/.claude/CLAUDE.md` differed from the copy already in
its conversation, Claude Code attached the whole new file and kept the old one,
so every later call carried two versions of the guidance: median +11k tokens of
context on WSL and +16k on Windows at the resume, against +1–2k when the file
was unchanged. Resuming re-ran this hook, which installs the day's version and
experiment arm. Most of those changed copies had already been written by
another session's startup before the resume, which this change cannot prevent;
it stops the resume itself from rewriting the file, and from mixing two
experiment arms in one session.

The fork rule from Claude Code 2.1.214 still holds: `fork` stays matched, so a
cloud resume or fork landing in a fresh container, which has no block, still
gets the guidance. The cloud stand-aside (the arm hook present) and the
skip/payload checks run before the new check and are unchanged.

## Update 2026-12-23: project threads get the installed block as context

New claude.ai project threads (session kind `ccs`, first seen 2026-12-23) run
the conversation outside the container, which only serves tools through
`claude mcp serve`. The conversation loads the attached repos' instruction files
and the hooks of synced plugins. It reads neither the container's
`~/.claude/CLAUDE.md` nor the hooks in its `~/.claude/settings.json`, so the
guidance was installed and never loaded
([_agent-guidance#854](https://github.com/Adam-S-Daniel/_agent-guidance/issues/854)).
Threads started earlier, and scheduled tasks, still run inside the container.

`emit-context.sh` closes that gap. A third SessionStart group
(`startup|clear|compact`) runs it once per part, and it prints the installed
block, which Claude Code adds to the context. It prints only when
`CLAUDE_CODE_MCP_SERVE_CHILD=1`, which the tool server sets for each hook it
runs, so every other session stays as it was. There are three parts because
Claude Code caps each hook's output at 10,000 characters. `resume` and `fork`
are left out because the conversation already holds the text; `compact` is in
because a summary drops it.

It prints what the setup script installed, which is the full file. The
trimmed-guidance experiment's per-session draw is a `settings.json` hook, so it
does not run in these threads: they belong to neither arm, before or after this
change.

A project's coordinator is covered too: on 2026-12-29 one reported all three
parts after a compaction (its first start was not observed). In both kinds of
session the hook output arrives after the first tool calls, not before the first
model step, so a check that looks only at the opening context reports it missing.
(Corrected 2026-12-29; this said a coordinator has no container and no hook.)

Considered instead: a line in the fleet stub telling the session to read the file
(it changes every repo, depends on the model obeying, and is lost at
compaction), and a `CLAUDE.md` written into the workspace root (scheduled tasks
start in the same directory and would load the guidance twice).

## Update 2026-12-29: the experiment switch is removed

The trimmed-guidance test ended on 2026-12-28, so both halves of its switch are
gone: the laptop's arm choice in `on-session-start.sh` and the per-session arm
hook that `scripts/cloud-env-setup.sh` wrote. The 2026-12-07 update above is
history. Every session installs `base.md` again, or the bundled copy when the
fetch fails.

- **Cloud sessions are refreshed by the plugin hook again.** It no longer stands
  aside. An environment snapshot made earlier keeps its arm hook for up to about
  7 days; past the test's window that hook also installs `base.md`, so when both
  run they install the same file. A cloud session the plugin does not reach loses
  the per-session refresh the arm hook gave it and keeps the setup copy until the
  snapshot expires, as before 2026-12-07.
- **Project threads keep the block setup installed.** With
  `CLAUDE_CODE_MCP_SERVE_CHILD=1` the hook now acts as it does on a resume.
  Until this change it stood aside there because the arm hook file existed.
  Refreshing instead would run beside the three `emit-context.sh` parts and could
  give one session parts of two versions. The cost is unchanged: a project thread
  can load guidance as old as its snapshot.
- **The test's records stay.** Nothing here deletes or writes the laptop's
  `arm-log.tsv` or a container's `fleet-guidance-arm/` folder. An arm hook left in
  an older snapshot still adds `outside-window` rows to its own container's log,
  so read those logs by date.
- **One gap, accepted:** a machine whose last session installed the trimmed file
  keeps it while every fetch fails, because the bundled copy carries stamp 0. The
  first fetch that works replaces it.

## Update 2026-12-29: reply rules go to the main session only

Rules about replies to the owner (link anything you name, give paste text in
full, use `adam-writing-style`) sat in `base.md`, so every subagent that loads
user memory carried about 1 KB of rules for replies it never writes
([_agent-guidance#710](https://github.com/Adam-S-Daniel/_agent-guidance/issues/710)).
A skill does not fit: a reply rule applies on almost every turn.

`emit-reply-rules.sh` prints them from `reply-rules.md` on `startup`, `clear`
and `compact`. A SessionStart hook's output goes to the session that started,
not to its subagents.

- **`reply-rules.md` is the only copy**, edited here. A copy in
  `_agent-guidance` would need a fetch or a drift check for text that rarely
  changes. The cost: each edit waits on the plugin runtime review and needs a
  version bump.
- **Codex loses these rules.** Codex support is best effort, and a hook in
  `hooks/hooks.json` would bring a trust prompt (ADR 0017). It keeps them until
  `base.md` drops the text
  ([_agent-guidance#890](https://github.com/Adam-S-Daniel/_agent-guidance/pull/890)).
- **A session without this plugin gets none of them.** `base.md` reaches a few
  such sessions through the cloud setup script.
- **Order:** this ships before `base.md` drops the text. In between, a session
  carries the rules twice, which is harmless.
- **Checked on 2026-12-29, plugin 1.4.8:** the rules reached a project thread, a
  scheduled task, a regular cloud session, a coordinator (after a compaction) and
  the laptop's WSL and Windows sessions. Windows had stayed on 1.4.5 with
  marketplace auto-update on, and got them only after a manual `claude plugin
  marketplace update` and `claude plugin update`.

## Alternatives considered

- **Bundle `base.md` and sync it by opening a pull request for each change.**
  It keeps the guidance text inside the gate, but each change then waits on the
  owner's approval and a version bump, 47 times in October 2026, and a local
  install gets it only after `plugin update`.
- **Sync straight to `main`.** It skips the gate and the version bump, so local
  installs stay stale until someone bumps the version; fleet repos are also
  pull-request-only on their default branch.
- **Wire the cloud environment's setup script to the user scope.** It reaches
  only environments that have that wiring, and only repos present at session
  start. A session started from chat has no repo to read the wiring from.
- **Put the hook in `hooks/hooks.json`.** Codex would load it too, which means a
  `commandWindows`, a harness check and a trust prompt for each definition
  (ADR 0017), to deliver something Codex already gets.
- **Prefer the session's own checkout.** If the project directory carries
  `.claude/hooks/fleet-guidance.md`, install that file and skip the network, so
  a fleet repo session gets its branch's guidance. Rejected: a data file any
  repo can carry would reach the global memory with a stamp nothing bounds (the
  script bounds a caller-supplied stamp, not one read from git history, so a
  far-future commit date pins it), and it could be a symlink to a secrets file. It also mixes two stamp
  sources, a checkout's git time and `main`'s HEAD time, which misorders
  deliveries across sessions.
- **The REST commits API for the sha and date.** One request
  (`commits?sha=main&per_page=1`) and a JSON parse. Rejected: the cloud proxy
  answers `api.github.com` with HTTP 403 for any repo not attached to the
  session, so it fails in the sessions this hook exists for. It also needs a
  JSON parser on the host.
- **Fetch `main`'s `base.md` in one request.** It saves a request but carries no
  commit time, so the stamp would be 0 and lose every ordering contest, and the
  bytes could change between the stamp and the download.

## References

- [ADR 0009](0009-bump-bundle-versions-on-every-release.md),
  [ADR 0016](0016-open-plugin-folders-and-gate-runtime-changes-on-owner-approval.md),
  [ADR 0017](0017-harness-aware-plugin-hooks-because-codex-loads-them-too.md)
- `_agent-guidance`'s
  [ADR 0016, the freshest delivery wins the shared global block](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0016-the-freshest-delivery-wins-the-shared-global-block.md)
- The `fleet-memory.sh` copied here:
  [`_agent-guidance` main bf85a32](https://github.com/Adam-S-Daniel/_agent-guidance/commit/bf85a32ed141fd9e089a168a4f9578d0a7a4a88e)
  (keeps `FLEET_GUIDANCE_PAYLOAD_STAMP` and its bound, and adds the check
  value: the installed block ends with a plain-text line
  `fleet-guidance check value: <last 8 hex of the payload's sha256>`, which
  the fleet stub asks sessions to quote;
  [`_agent-guidance` ADR 0035](https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0035-sessions-prove-the-guidance-loaded-with-a-check-value.md))
- `plugins/adam-anything-anywhere/hooks/`,
  `scripts/test_fleet_guidance_hook.py`, `docs/multi-repo-delivery.md`
