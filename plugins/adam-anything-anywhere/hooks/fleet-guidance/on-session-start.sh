#!/usr/bin/env bash
# on-session-start.sh - install the fleet guidance into Claude Code's user
# memory when a session starts (ADR 0023).
#
# WHY: the fleet's managed guidance (agents-md/base.md in
# Adam-S-Daniel/_agent-guidance) reaches a session through a fleet-memory.sh
# SessionStart hook that each fleet repo carries. A session that starts with no
# fleet repo attached runs no such hook and gets no guidance. This plugin's
# hook closes that gap.
#
# HOW: it asks git for the HEAD commit of main (a commit-only shallow fetch into
# a private temp bare repo, under a watchdog), downloads agents-md/base.md at
# that commit from raw.githubusercontent.com (bounded by curl's own limits), and
# installs it through the bundled fleet-memory.sh, stamped with the commit's
# committer time so deliveries order correctly against any other. Only the
# guidance text is fetched; the code that writes it is bundled and gated. When
# the fetch is off or fails, the bundled fleet-guidance.md beside it is
# installed instead and one extra line says so.
#
# Why git and not the REST API: in claude.ai cloud sessions the egress proxy
# answers api.github.com with HTTP 403 for any repo not attached to the session,
# public ones included, while git smart-HTTP and raw.githubusercontent.com pass.
#
# It reads no file from the session's project directory. A repo the user opens
# can carry any data file, and this hook writes the GLOBAL user memory, so a
# file found there must not be able to reach it. The one exception is indirect:
# the git config lookups made while installing the git hook include (see
# FLEET_GIT_HOOKS below) may read the current repo's config.
#
# fleet-memory.sh and fleet-guidance.md next to this file are verbatim copies
# from _agent-guidance, refreshed only by a reviewed pull request. Never edit
# them here.
#
# Opt-in: installing this plugin is the user's opt-in to the guidance, so every
# run of the bundled fleet-memory.sh below passes FLEET_GUIDANCE_OWNER=1 in that
# command's environment only. The copy of fleet-memory.sh that fleet repos
# deliver is gated on a durable machine: it installs nothing there without an
# owner signal (see
# https://github.com/Adam-S-Daniel/_agent-guidance/blob/main/docs/decisions/0042-the-guidance-hooks-are-opt-in-on-a-durable-machine.md).
# The variable is ignored by a bundled copy that predates the gate.
#
# Knobs: FLEET_GUIDANCE_FETCH=0|false|no|off installs the bundled copy without
# touching the network. FLEET_GUIDANCE_SKIP (any value fleet-memory.sh treats as
# on) removes the block and installs nothing. A nonempty FLEET_GUIDANCE_PAYLOAD
# means another delivery owns the session, so this hook does nothing.
# FLEET_GUIDANCE_FETCH_TIMEOUT=<1-60> is how many seconds the git fetch may run
# before the watchdog stops it and the bundled copy is installed (default 15;
# any other value means 15). Raise it for a slow link, but the plugin's hook
# entry allows 30 s in all, and the downloads can take up to 10 s of that
# (base.md 5 s, the experiment's schedule 2 s and trimmed file 3 s), so a value
# above 20 can outlast the hook and leave no verdict. The tests set it to 1 and
# stall the fetch to exercise the watchdog.
# FLEET_GIT_HOOKS=off opts out of the git hook install. Without it, in a hosted
# session (CLAUDE_CODE_REMOTE=true, git 2.54+), the refreshed fleet-memory.sh
# writes ~/.config/git/agent-hooks.inc and adds includeIf entries for
# Adam-S-Daniel and jodidaniel repos to /etc/gitconfig (or the global git config
# when /etc/gitconfig is not writable), so commits and pushes in any clone of
# those repos run that repo's .githooks/agent-checks.
#
# EXPERIMENT SWITCH (temporary, 2026-12; ADR 0023 "Update 2026-12"): while the
# schedule file experiments/trimmed-guidance/schedule.json exists on
# _agent-guidance main and today (America/New_York) is inside its window, the
# schedule's laptop_arms list picks, per day, whether this hook installs
# base.md ("full") or the trimmed file the schedule names ("trimmed"). Both go
# through fleet-memory.sh with the same stamp, so the arms replace each other.
# It ends when the schedule's end date passes or the file is deleted on main,
# and it FAILS TO THE FULL FILE: a missing or malformed schedule or a failed
# trimmed download installs base.md as before. The schedule is read in bash with
# no JSON tool, and anything it does not fully understand counts as malformed.
# Knobs: FLEET_GUIDANCE_ARM=full|trimmed forces an arm (opt-out and tests);
# FLEET_GUIDANCE_TODAY=YYYY-MM-DD replaces today's date (tests). Each choice is
# appended to ${XDG_STATE_HOME:-$HOME/.local/state}/fleet-guidance/arm-log.tsv;
# a logging failure never changes what is installed (XDG_STATE_HOME counts only
# when it is an absolute path). The day is read with TZ=America/New_York and used
# only when `date +%Z` says EST or EDT: a machine without zoneinfo would answer
# in UTC, so the schedule then counts as unavailable (full).
# In a claude.ai cloud session (CLAUDE_CODE_REMOTE=true) the per-session arm hook
# that scripts/cloud-env-setup.sh writes to ~/.claude/fleet-guidance-arm/ is the
# one experiment writer: when it exists this hook does nothing after the skip and
# payload checks above, so a resume or fork cannot reinstall the day's arm; when
# it does not (an old environment snapshot) this hook installs the FULL file only.
# When a failure falls back to the bundled copy while an arm-log entry shows the
# installed block is a trimmed one, the bundled copy is installed at the block's
# own stamp so it replaces the trimmed block instead of being kept out by it.
#
# RESUME AND FORK (--keep-installed): claude-code.json runs this hook with
# --keep-installed for a resumed or forked session. When ~/.claude/CLAUDE.md
# already holds a fleet guidance block, it keeps that block and writes nothing.
# Rewriting it there swapped in that day's version or experiment arm, and Claude
# Code then attached the whole new file while the old copy stayed in the
# conversation: every later call carried two versions of the guidance (2026-12-08
# transcript check: about 11k tokens on WSL, 16k on Windows, per resume). When
# the block is missing (a cloud resume or fork landing in a fresh container) it
# installs as on startup.
#
# Never reads stdin. Always exits 0: a broken delivery must not break a session.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)" || HERE=""
if [ -z "$HERE" ]; then
  echo "fleet-guidance: DEGRADED — the adam-anything-anywhere plugin hook cannot resolve its own directory"
  exit 0
fi

# Another delivery (for example an eval harness) already owns this session.
if [ -n "${FLEET_GUIDANCE_PAYLOAD:-}" ]; then
  exit 0
fi

# The same rule fleet-memory.sh applies: these values mean off, anything else on.
case "${FLEET_GUIDANCE_SKIP:-}" in
  ""|0|[Ff][Aa][Ll][Ss][Ee]|[Nn][Oo]|[Oo][Ff][Ff]) ;;
  *)
    env -u FLEET_GUIDANCE_PAYLOAD -u FLEET_GUIDANCE_PAYLOAD_STAMP FLEET_GUIDANCE_OWNER=1 \
      "$BASH" "$HERE/fleet-memory.sh"
    exit 0
    ;;
esac

# In a cloud session the arm hook is the single experiment writer (see the header).
remote_full=0
if [ "${CLAUDE_CODE_REMOTE:-}" = true ]; then
  [ -f "$HOME/.claude/fleet-guidance-arm/on-session-start.sh" ] && exit 0
  remote_full=1
fi

# A resume or fork keeps an installed block (see the header). The markers are the
# ones fleet-memory.sh writes; a trailing \r is ignored. Anything unreadable
# counts as missing, which installs as before.
if [ "${1:-}" = "--keep-installed" ]; then
  dest="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md"
  if [ -f "$dest" ] && awk '
      { sub(/\r$/, "") }
      $0 == "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->" { b = 1; next }
      b && $0 == "<!-- END FLEET GUIDANCE -->" { e = 1 }
      END { exit !e }
    ' "$dest" 2>/dev/null; then
    echo "fleet-guidance: kept the installed block (resume or fork)"
    exit 0
  fi
fi

# Today in America/New_York, only when the zone really is Eastern: without
# zoneinfo `date` answers in UTC and the day could be wrong. FLEET_GUIDANCE_TODAY
# (tests) replaces it.
today=""
zone="${FLEET_GUIDANCE_TZ:-America/New_York}"  # FLEET_GUIDANCE_TZ is for tests
# Git Bash on Windows has no zoneinfo, so the name reads as GMT there; the US
# Eastern rules (since 2007) written out as a POSIX zone need no zone file.
case "$(TZ="$zone" date +%Z 2>/dev/null)" in
  EST|EDT) ;;
  *) [ -n "${FLEET_GUIDANCE_TZ:-}" ] || zone="EST5EDT,M3.2.0,M11.1.0" ;;
esac
case "$(TZ="$zone" date +%Z 2>/dev/null)" in
  EST|EDT) today="$(TZ="$zone" date +%F 2>/dev/null)" ;;
esac
if [[ "${FLEET_GUIDANCE_TODAY:-}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  today="$FLEET_GUIDANCE_TODAY"
fi

# The arm log's directory: XDG_STATE_HOME only when it is an absolute path.
state_dir() {
  local base="${XDG_STATE_HOME:-}"
  case "$base" in /*) ;; *) base="$HOME/.local/state" ;; esac
  printf '%s/fleet-guidance' "$base"
}

sha8_of() { # file -> first 8 hex of its sha256, or -
  local d=""
  if command -v sha256sum >/dev/null 2>&1; then d="$(sha256sum < "$1" 2>/dev/null)"
  elif command -v shasum >/dev/null 2>&1; then d="$(shasum -a 256 < "$1" 2>/dev/null)"; fi
  d="${d:0:8}"
  [[ "$d" =~ ^[0-9a-f]{8}$ ]] && printf '%s' "$d" || printf -- '-'
}

# One tab-separated line per session: time, today, arm, reason, payload digest,
# _agent-guidance commit. Any failure here is ignored.
log_row() { # arm reason payload-file sha
  { local dir
    dir="$(state_dir)"
    mkdir -p -- "$dir" \
      && printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${today:--}" \
        "$1" "$2" "$(sha8_of "$3")" "${4:--}" >> "$dir/arm-log.tsv"
  } >/dev/null 2>&1 || true
}

# Prints the delivered stamp of the installed block when that block is a trimmed
# one this hook installed (its version is the digest of a trimmed row in the arm
# log); fails otherwise. The block is read the way fleet-memory.sh reads it.
trimmed_installed_stamp() {
  local dest="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md" log meta ver del
  log="$(state_dir)/arm-log.tsv"
  [ -f "$log" ] && [ -f "$dest" ] || return 1
  meta="$(awk '
    $0 == "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->" { inside=1; next }
    $0 == "<!-- END FLEET GUIDANCE -->" { inside=0 }
    inside && /^<!-- fleet-guidance-version: / && !v { v=$0 }
    inside && /^<!-- fleet-guidance-delivered: / && !d { d=$0 }
    END { print v; print d }
  ' "$dest" 2>/dev/null)" || return 1
  ver="${meta%%$'\n'*}"; del="${meta#*$'\n'}"
  ver="${ver#<!-- fleet-guidance-version: }"; ver="${ver% -->}"
  del="${del#<!-- fleet-guidance-delivered: }"; del="${del% -->}"
  [[ "$ver" =~ ^[0-9a-f]{8}$ && "$del" =~ ^[0-9]{1,10}$ ]] || return 1
  awk -F'\t' -v v="$ver" '$3 == "trimmed" && $5 == v { f=1 } END { exit !f }' "$log" 2>/dev/null \
    || return 1
  printf '%s' "$del"
}

# Install the bundled copy, say so, and stop. A trimmed block this hook installed
# would outrank the bundled copy's stamp 0 and be kept, so the bundled copy goes
# in at that block's own stamp, which replaces it.
fall_back() {
  local keep
  if keep="$(trimmed_installed_stamp)"; then
    env -u FLEET_GUIDANCE_PAYLOAD FLEET_GUIDANCE_OWNER=1 \
      FLEET_GUIDANCE_PAYLOAD="$HERE/fleet-guidance.md" FLEET_GUIDANCE_PAYLOAD_STAMP="$keep" \
      "$BASH" "$HERE/fleet-memory.sh"
    log_row full fallback "$HERE/fleet-guidance.md" -
  else
    env -u FLEET_GUIDANCE_PAYLOAD -u FLEET_GUIDANCE_PAYLOAD_STAMP FLEET_GUIDANCE_OWNER=1 \
      "$BASH" "$HERE/fleet-memory.sh"
  fi
  printf "fleet-guidance-source: the adam-anything-anywhere plugin's bundled copy (%s), which can be older than _agent-guidance main\n" "$1"
  exit 0
}

case "$(printf '%s' "${FLEET_GUIDANCE_FETCH:-}" | tr '[:upper:]' '[:lower:]')" in
  0|false|no|off) fall_back "fetching is off (FLEET_GUIDANCE_FETCH)" ;;
esac
command -v curl >/dev/null 2>&1 || fall_back "curl is not installed"
command -v git >/dev/null 2>&1 || fall_back "git is not installed"

# umask 077 in a subshell, so it never reaches the fleet-memory.sh run below.
tmp="$(umask 077 && mktemp -d "${TMPDIR:-/tmp}/fleet-guidance.XXXXXX" 2>/dev/null)" \
  || fall_back "cannot create a temporary directory"

# Signal one process with TERM, and only an integer pid above 1: an empty, zero,
# negative or 1 pid would address a process group or init, not one process. Its
# direct children get the same signal first where pgrep exists: git fetch hands
# the transfer to a `git remote-https` child that outlives it, still waiting on
# the network, when only git is stopped.
stop_pid() {
  [[ "${1:-}" =~ ^[1-9][0-9]{0,9}$ ]] && [ "$1" -gt 1 ] || return 1
  local child
  if command -v pgrep >/dev/null 2>&1; then
    for child in $(pgrep -P "$1" 2>/dev/null); do
      if [[ "$child" =~ ^[1-9][0-9]{0,9}$ ]] && [ "$child" -gt 1 ]; then
        kill -TERM "$child" 2>/dev/null
      fi
    done
  fi
  kill -TERM "$1" 2>/dev/null
}

# Stop whatever this shell has running in the background and wait for it. It
# walks the job table instead of saved pids, so a signal that lands between a
# fork and the line that records its pid still finds the job. It waits for each
# of those pids once, never with a bare `wait`: bash 5.3 can keep a job it has
# already reaped marked running when a trap interrupts `wait "$!"`, and a bare
# `wait` then retries it forever ("pid N is not a child of this shell"), so the
# watcher spun and the hook never returned (adam-agentskills#182).
# shellcheck disable=SC2329  # invoked by traps only
stop_jobs() {
  local p pids
  pids="$(jobs -rp 2>/dev/null)"
  for p in $pids; do stop_pid "$p"; done
  for p in $pids; do { wait "$p"; } 2>/dev/null; done
}

# Runs on every exit, a signal included: stops the fetch and its watcher if they
# are still running, then removes the temp dir. It ignores HUP, INT and TERM from
# its first line, so a second signal cannot cut it short half-way (the `exit 0`
# trap below would end the shell with the jobs still running and the dir left).
# shellcheck disable=SC2329  # invoked by the EXIT trap below
cleanup() {
  trap '' HUP INT TERM
  stop_jobs
  rm -rf -- "$tmp"
}
trap cleanup EXIT
trap 'exit 0' HUP INT TERM

# The fetch's time limit, in seconds: FLEET_GUIDANCE_FETCH_TIMEOUT when it is an
# integer from 1 to 60 (10# so a leading zero is not octal), else 15.
limit=15
if [[ "${FLEET_GUIDANCE_FETCH_TIMEOUT:-}" =~ ^[0-9]{1,2}$ ]]; then
  n=$((10#$FLEET_GUIDANCE_FETCH_TIMEOUT))
  if [ "$n" -ge 1 ] && [ "$n" -le 60 ]; then limit="$n"; fi
fi

# How every git call here is run. It drops the variables that name a repository
# (an inherited GIT_OBJECT_DIRECTORY would send the fetch's pack into another
# repo; GIT_WORK_TREE, GIT_COMMON_DIR and GIT_SHALLOW_FILE would make it fail),
# and it cannot ask a person for anything: no terminal prompt, and an empty
# GIT_ASKPASS, which ends git's askpass chain, so neither SSH_ASKPASS nor
# core.askPass is consulted (a VS Code terminal or a Linux desktop sets one, and
# a 401 would otherwise pop a dialog). GIT_CONFIG_* stays: a cloud session's
# settings can live there. GIT_ALLOW_PROTOCOL stays too: a user who exports it
# chooses their own protocols, and it takes precedence over the protocol.*
# settings below.
git_env=(env
  -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE
  -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES
  -u GIT_SHALLOW_FILE -u GIT_NAMESPACE -u GIT_GRAFT_FILE
  GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never GIT_ASKPASS=)

# The commit at the HEAD of main, not the last one touching base.md: its
# committer date is never earlier than the merge that delivered the current
# base.md, which a path-filtered history would get wrong for a merged branch.
# A commit-only fetch (depth 1, no trees, no blobs, no tags) into a bare repo
# only this run can see. --git-dir and never -C, so an inherited GIT_DIR cannot
# redirect it; no credential helper, no hooks, and https only (protocol.allow
# never, https always), so a user's url.<ssh>.insteadOf cannot send it over ssh
# with their key. The hook adds no token. The user's other git config stays (a
# cloud session's proxy authentication may live there), so git still applies
# their own url.<base>.insteadOf between https URLs or http.extraHeader.
bare="$tmp/g"
"${git_env[@]}" git init -q --bare --template= "$bare" >/dev/null 2>&1 \
  || fall_back "the commit lookup failed"

# The fetch runs in the background under a watchdog, on every platform. git has
# no connect timeout (http.lowSpeed* applies only once data flows), macOS has no
# `timeout`, and bash defers a trap while a foreground child runs, so a
# blackholed proxy would hold the hook until git gave up and a SIGTERM would sit
# unhandled. `wait` is a builtin, so the trap above fires at once. The watcher's
# stdio is detached so a sleep it leaves behind can never hold the hook's stdout
# open, and its TERM trap stops that sleep and waits for it. A hook killed
# outright (SIGKILL, or two TERMs landing inside the cleanup) runs no cleanup and
# leaves the watcher to wake at the limit, when git's pid may belong to an
# unrelated process; so the watcher signals git only while the hook's own shell
# is still alive. In a ( ) subshell `$$` is that shell's pid (`$BASHPID`, which
# bash 3.2 lacks, would be the subshell's own), and `kill -0` sends no signal.
"${git_env[@]}" git --git-dir="$bare" \
    -c credential.helper= -c core.askPass= -c core.hooksPath=/dev/null \
    -c protocol.allow=never -c protocol.https.allow=always \
    -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=5 \
    fetch -q --no-tags --depth=1 --filter=tree:0 \
    https://github.com/Adam-S-Daniel/_agent-guidance refs/heads/main >/dev/null 2>&1 &
gpid=$!
(
  trap 'stop_jobs; exit 0' HUP TERM
  sleep "$limit" &
  # Only a sleep that ran its full length stops git: a sleep stopped by the hook
  # (git ended first) must not signal a pid that has been reaped. And only while
  # the hook's own shell is alive: if it is gone, nothing reaps or waits for git,
  # and its pid may have been reused.
  { wait "$!"; } 2>/dev/null && kill -0 "$$" 2>/dev/null && stop_pid "$gpid"
) </dev/null >/dev/null 2>&1 &
wpid=$!
{ wait "$gpid"; } 2>/dev/null
git_status=$?
stop_pid "$wpid"
{ wait "$wpid"; } 2>/dev/null
[ "$git_status" -eq 0 ] || fall_back "the commit lookup failed"

# --no-show-signature: a user's log.showSignature=true would put gpg output
# ahead of the line.
commit="$("${git_env[@]}" git --git-dir="$bare" log -1 --no-show-signature \
    --format='%H %ct' FETCH_HEAD 2>/dev/null)" \
  || fall_back "the commit lookup failed"
# A Windows git can end the line with \r\n, and $(...) keeps the \r.
commit="${commit//$'\r'/}"
sha="${commit%% *}"
epoch="${commit#* }"
[[ "$sha" =~ ^[0-9a-f]{40}$ && "$epoch" =~ ^[1-9][0-9]{0,9}$ ]] \
  || fall_back "the commit lookup failed"

# -q first, so curl ignores ~/.curlrc: a write-out there would print into the
# session, and a location line would turn redirects back on. No -L, and no token
# or auth header of any kind.
curl -q -fsS --proto '=https' --proto-redir '=https' --connect-timeout 3 --max-time 5 \
    --max-filesize 1048576 \
    -o "$tmp/base.md" \
    "https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance/$sha/agents-md/base.md" \
  || fall_back "the base.md download failed"

# Nonempty, at most 1 MiB, and starting with the exact header every base.md has
# (compared as bytes, the way fleet-memory.sh's emit_payload does).
header=$'# AGENTS.md\n\n> **Managed by [`_agent-guidance`].**'
size="$(wc -c < "$tmp/base.md" 2>/dev/null | tr -d ' ')"
n="$(LC_ALL=C; printf '%s' "${#header}")"
if [[ ! "$size" =~ ^[0-9]+$ ]] || [ "$size" -eq 0 ] || [ "$size" -gt 1048576 ] \
    || [ "$(head -c "$n" "$tmp/base.md"; printf x)" != "${header}x" ]; then
  fall_back "the downloaded base.md failed validation"
fi

# ---- Experiment switch (temporary; see the header). Every failure keeps base.md.
# The only payload path ever fetched besides base.md; a schedule naming another
# one is rejected.
trimmed_path="experiments/trimmed-guidance/base-trimmed.md"
raw="https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance/$sha"
payload="$tmp/base.md"
arm=full
reason=outside-window

# Day number (days since 1970-01-01) of a YYYY-MM-DD date, in $REPLY; fails on
# anything that is not a real calendar date.
days_of() {
  [[ "$1" =~ ^([0-9]{4})-([0-9]{2})-([0-9]{2})$ ]] || return 1
  local y=$((10#${BASH_REMATCH[1]})) m=$((10#${BASH_REMATCH[2]})) d=$((10#${BASH_REMATCH[3]}))
  local md era yoe doy
  [ "$m" -ge 1 ] && [ "$m" -le 12 ] && [ "$d" -ge 1 ] || return 1
  case "$m" in
    1|3|5|7|8|10|12) md=31 ;;
    4|6|9|11) md=30 ;;
    *) if (( y % 4 == 0 && (y % 100 != 0 || y % 400 == 0) )); then md=29; else md=28; fi ;;
  esac
  [ "$d" -le "$md" ] || return 1
  if [ "$m" -le 2 ]; then y=$((y - 1)); m=$((m + 9)); else m=$((m - 3)); fi
  era=$((y / 400)); yoe=$((y - era * 400))
  doy=$(( (153 * m + 2) / 5 + d - 1 ))
  REPLY=$(( era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468 ))
}

# Reads the schedule file (arguments: file, today, the one payload path it may
# name, and the 0-99 draw for a cloud session) and prints `outside-window` or
# `schedule <arm>`. It prints nothing and fails on anything it does not fully
# understand, so the caller keeps base.md. No JSON tool is needed (a laptop may
# have none): the file is flattened and must be ONE flat object of the plain
# values the schedule holds, each key exactly once, or it is rejected.
read_schedule() {
  local file=$1 today=$2 want=$3 draw=${4:-} c t k start end share arms a
  local -a list
  local t0 t1 te idx
  c="$(tr -d ' \t\r\n' < "$file" 2>/dev/null)" || return 1
  [[ "$c" =~ ^\{[][A-Za-z0-9_\":.,/-]*\}$ ]] || return 1
  for k in start end timezone laptop_arms cloud_trimmed_share trimmed_payload; do
    t="${c//\"$k\":/}"
    [ $(( ${#c} - ${#t} )) -eq $(( ${#k} + 3 )) ] || return 1
  done
  [[ "$c" =~ \"timezone\":\"America/New_York\" ]] || return 1
  [[ "$c" == *'"trimmed_payload":"'"$want"'"'* ]] || return 1
  [[ "$c" =~ \"start\":\"([0-9-]+)\" ]] && start="${BASH_REMATCH[1]}" || return 1
  [[ "$c" =~ \"end\":\"([0-9-]+)\" ]] && end="${BASH_REMATCH[1]}" || return 1
  [[ "$c" =~ \"cloud_trimmed_share\":(0|1|0\.[0-9]+|1\.0+)[,\}] ]] && share="${BASH_REMATCH[1]}" || return 1
  [[ "$c" =~ \"laptop_arms\":\[(\"(full|trimmed)\"(,\"(full|trimmed)\")*)\] ]] && arms="${BASH_REMATCH[1]}" || return 1
  arms="${arms//\"/}"
  IFS=, read -r -a list <<< "$arms"
  days_of "$start" && t0=$REPLY || return 1
  days_of "$end" && t1=$REPLY || return 1
  days_of "$today" && te=$REPLY || return 1
  [ "$t0" -le "$t1" ] || return 1
  if [ "$te" -lt "$t0" ] || [ "$te" -gt "$t1" ]; then
    echo outside-window
    return 0
  fi
  if [ -n "$draw" ]; then
    # Cloud: trimmed when the draw (0-99) is below the share, in percent.
    [[ "$draw" =~ ^[0-9]{1,2}$ ]] || return 1
    a=${share#*.}; [ "$a" = "$share" ] && a=0
    a="${a}00"; a=$((10#${a:0:2}))
    [ "$share" = 1 ] || [[ "$share" =~ ^1\.0+$ ]] && a=100
    if [ "$((10#$draw))" -lt "$a" ]; then echo "schedule trimmed"; else echo "schedule full"; fi
    return 0
  fi
  idx=$((te - t0))
  [ "$idx" -lt "${#list[@]}" ] || return 1
  echo "schedule ${list[$idx]}"
}

if [ "$remote_full" = 1 ]; then
  # A cloud session on an old snapshot (no arm hook): the full file only.
  reason=cloud-full
else
case "${FLEET_GUIDANCE_ARM:-}" in
  full) reason=override ;;
  trimmed) arm=trimmed; reason=override ;;
  *)
    reason=schedule-unavailable
    if [ -n "$today" ] \
        && curl -q -fsS --proto '=https' --proto-redir '=https' --connect-timeout 2 --max-time 2 \
        --max-filesize 65536 -o "$tmp/schedule.json" \
        "$raw/experiments/trimmed-guidance/schedule.json" >/dev/null 2>&1; then
      verdict="$(read_schedule "$tmp/schedule.json" "$today" "$trimmed_path")" || verdict=""
      case "$verdict" in
        "outside-window") reason=outside-window ;;
        "schedule full") reason=schedule ;;
        "schedule trimmed") arm=trimmed; reason=schedule ;;
      esac
    fi
    ;;
esac
fi

if [ "$arm" = trimmed ]; then
  # The same limits and the same header check as base.md; any failure is full.
  if curl -q -fsS --proto '=https' --proto-redir '=https' --connect-timeout 3 --max-time 3 \
        --max-filesize 1048576 -o "$tmp/trimmed.md" "$raw/$trimmed_path" >/dev/null 2>&1 \
      && size="$(wc -c < "$tmp/trimmed.md" 2>/dev/null | tr -d ' ')" \
      && [[ "$size" =~ ^[0-9]+$ ]] && [ "$size" -gt 0 ] && [ "$size" -le 1048576 ] \
      && [ "$(head -c "$n" "$tmp/trimmed.md"; printf x)" = "${header}x" ]; then
    payload="$tmp/trimmed.md"
  else
    arm=full
    reason=trimmed-download-failed
  fi
fi

log_row "$arm" "$reason" "$payload" "$sha"

env -u FLEET_GUIDANCE_PAYLOAD_STAMP FLEET_GUIDANCE_OWNER=1 \
  FLEET_GUIDANCE_PAYLOAD="$payload" \
  FLEET_GUIDANCE_PAYLOAD_STAMP="$epoch" "$BASH" "$HERE/fleet-memory.sh"
exit 0
