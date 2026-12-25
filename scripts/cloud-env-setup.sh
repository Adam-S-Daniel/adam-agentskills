#!/bin/bash
# The claude.ai cloud environment setup, kept here so it changes by reviewed
# pull request instead of by re-pasting. The environment's Setup script field
# holds only the short launcher in docs/multi-repo-delivery.md, which runs this
# file from the attached checkout (or from main when this repo is not attached).
#
# It delivers the fleet's pinned skills in a multi-repo session. Hooks resolve
# from <cwd>/.claude and $HOME/.claude only, never from the repos below cwd, so
# the wiring it writes cannot be committed to any of them (ADR 0005).
#
# THE PROJECT DIR IS HARDCODED, and the two obvious ways to derive it are both
# wrong HERE. A setup script runs as root before Claude Code launches, and
# measured in a hosted session: `CLAUDE_PROJECT_DIR` is UNSET — Claude Code sets
# it when it invokes a hook, which this is not — and `HOME` is `/root`, not the
# project dir's parent.
#
# THE WIRING GOES IN USER SCOPE, `/root/.claude/settings.json`. Project threads
# (claude.ai Projects) ignore `<project>/.claude/settings.json` but honor the
# user-scope file, measured 2026-10-31 with a Stop hook in each: only the
# user-scope one fired. The harness's own hooks in `launcher-settings.json`
# kept firing beside it, so the two merge rather than displace each other.
#
# Getting it right the first time matters more than usual, because the setup
# script runs ONCE. Anthropic snapshots the filesystem afterwards and later
# sessions skip the script, so a wrong path is baked into the snapshot and
# persists until the pasted launcher changes or the cache expires (~7 days).
# A merged change to THIS file reaches an environment on that same schedule.
#
# Safe in a single-repo session too: every command looks only in the project
# dir's CHILDREN, and there the project dir IS the repo, which has none, so the
# commands do nothing and the repo's own committed `.claude/settings.json`
# fires as it does today.
project=/home/user
user_claude=/root/.claude

# NOT `set -eu`. A setup script that exits non-zero makes the SESSION FAIL TO
# START, and skills not loading is by far the lesser failure — hence `|| true`
# here and the unconditional `exit 0` at the end.
mkdir -p "$user_claude" || true

# An older copy of this script wired the project scope instead. Remove that
# file, but only if it is ours, so a multi-repo session does not run each hook
# twice.
if grep -qs 'skills-bootstrap.sh' "$project/.claude/settings.json"; then
  rm -f "$project/.claude/settings.json"
fi

# The eval harness (skills-evals' run_eval.py) runs every agent trial under
# Claude Code's sandbox with failIfUnavailable, which needs bubblewrap and
# socat; without them every trial ends `sandbox_unavailable` (eval runner
# routine, 2026-10-20). Needs the environment's default package-manager list.
apt-get update -q >/dev/null 2>&1 && apt-get install -y -q bubblewrap socat >/dev/null 2>&1 \
  || echo "wiring: bubblewrap/socat install failed; sandboxed evals will refuse to run"

# Compact cloud sessions early: a 400000 window, not the 1M window `opus` gets
# in a cloud container. Claude Code compacts at 0.8 x (window - 20,000)
# tokens: 784,000 by default, 304,000 here. On 2026-12-14, 18 cloud sessions
# that one session started ran to 150k-777k context: 17 of 18 passed the
# fleet's ~150k handoff point, and every call re-read the whole context ($668
# API-equivalent, 1.84B cache-read tokens). The written handoff rule did not
# stop them; this does.
#
# THE COMPACT POINT MUST STAY ABOVE WHAT A SESSION STARTS WITH. The first
# value, 200000, compacted at 0.8 x 180,000 = 144,000. A scheduled task that
# attaches the 19 fleet repos starts at about 157,000 tokens, and its
# instruction files are sent again after each compaction, so every compaction
# rebuilt past the point. On 2026-12-19 the Fleet worker died that way 3.5
# minutes in, on its third compaction in a row ("Autocompact is thrashing").
# scripts/test_generate_skills_lock.py holds the compact point above the
# largest recorded start; raise that record when a task's start grows.
cat > "$user_claude/settings.json" <<'JSON'
{
  "skillListingBudgetFraction": 0.02,
  "env": {
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "400000"
  },
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|fork",
        "hooks": [
          {
            "type": "command",
            "command": "bash -c 'for h in \"${CLAUDE_PROJECT_DIR:-/home/user}\"/*/.claude/hooks/skills-bootstrap.sh; do [ -f \"$h\" ] && exec bash \"$h\"; done; exit 0'",
            "timeout": 90
          }
        ]
      },
      {
        "matcher": "startup",
        "hooks": [
          {
            "type": "command",
            "command": "bash -c 'f=/root/.claude/fleet-guidance-arm/on-session-start.sh; [ -f \"$f\" ] && exec bash \"$f\"; exit 0'",
            "timeout": 45
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "bash -c 'for h in \"${CLAUDE_PROJECT_DIR:-/home/user}\"/*/.claude/hooks/agent-checks-guard.sh; do [ -f \"$h\" ] && exec bash \"$h\"; done; exit 0'",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
JSON
echo "wiring: wrote $user_claude/settings.json"

# Config-based git hooks need Git 2.54+ (ADR 0020). Never fatal: without them
# CI still runs the same checks.
# The build needs the OpenSSL, zlib, expat and libcurl headers, and NO_RUST=1
# where there is no `cargo`: on Ubuntu 24.04 it stopped at `openssl/ssl.h: No
# such file or directory`, then at `cargo: not found` (both reproduced
# 2026-11-21), leaving Ubuntu's Git 2.43, which also fails skills-evals' tests
# of `fleet_hooks: true` fixtures. The flags match skills-evals'
# `scripts/dev_setup.sh --build-git`.
if ! git version | awk '{split($3,v,"."); exit !(v[1]>2 || (v[1]==2 && v[2]>=54))}'; then
  apt-get install -y -q libcurl4-openssl-dev libssl-dev zlib1g-dev libexpat1-dev \
    >/dev/null 2>&1 || true
  src=$(mktemp -d)
  if git clone -q --depth 1 --branch v2.56.0 https://github.com/git/git "$src/git" \
     && make -C "$src/git" -j"$(nproc)" prefix=/usr/local sysconfdir=/etc \
          NO_GETTEXT=1 NO_TCLTK=1 NO_PERL=1 NO_PYTHON=1 NO_RUST=1 install >"$src/build.log" 2>&1; then
    echo "git: $(/usr/local/bin/git version)"
  else
    echo "git: build failed; local hooks will not run, CI still checks" >&2
    grep -m 1 -E 'fatal error|Error [0-9]' "$src/build.log" >&2 || true
  fi
  rm -rf "$src"
fi
for f in "$project"/*/scripts/install-agent-hooks.sh; do
  [ -f "$f" ] && { bash "$f" --system || true; break; }
done

# A repo whose tests need more than its checkout (pinned pip packages, fixture
# `npm ci` directories, gems) ships `scripts/dev_setup.sh`, which installs what
# its CI test job installs; skills-evals' does. Run each one here so the
# snapshot carries the installs and a session's tests do not fail for want of
# them. Never fatal, and bounded, like everything else here.
for f in "$project"/*/scripts/dev_setup.sh; do
  [ -f "$f" ] || continue
  repo=${f%/scripts/dev_setup.sh}
  if (cd "$repo" && timeout 1200 bash scripts/dev_setup.sh) >/dev/null 2>&1; then
    echo "dev-setup: ${repo##*/} installed"
  else
    echo "dev-setup: ${repo##*/} failed; its tests may skip or fail for missing installs"
  fi
done

# ---- BEGIN owner block: fleet guidance (_agent-guidance ADR 0043) ----
# The pin is these two variables and nothing else. To bump it, fetch first,
# then take _agent-guidance's current main commit and that file's digest:
#   git -C <checkout> rev-parse origin/main
#   git -C <checkout> show origin/main:.claude/hooks/fleet-memory.sh | sha256sum
# Merge the bump; environments pick it up when their setup snapshot expires.
fleet_pin_commit=214c94aded6061c14f75663125a1cc02848c8192
fleet_pin_sha256=81e4e2b8fd7822555f83b582ed835d0ec1181aa434f9155c7d2ae89e9d216dac
# The verified installer stays here: it re-reads its own file after it exits
# (to write a delivery receipt), so it must outlive this script's temp dir.
fleet_hook_dir=/opt/fleet-guidance
fleet_guidance_install() (
  fail() { echo "fleet-guidance: setup skipped ($1)"; exit 0; }
  raw=https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance
  command -v curl >/dev/null 2>&1 && command -v git >/dev/null 2>&1 \
    && command -v sha256sum >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1 \
    || fail "curl, git, timeout or sha256sum missing"
  case "$user_claude" in
    */.claude) ;;
    *) fail "unexpected Claude directory" ;;
  esac
  umask 077
  mkdir -p "$fleet_hook_dir" && chmod 700 "$fleet_hook_dir" || fail "no installer directory"
  tmp=$(mktemp -d) || fail "no temporary directory"
  dl=$(mktemp "$fleet_hook_dir/.download.XXXXXX") || fail "no installer directory"
  trap 'rm -rf "$tmp"; rm -f "$dl"' EXIT
  hook="$fleet_hook_dir/fleet-memory-$fleet_pin_sha256.sh"
  # The installer: reuse a verified copy, else fetch the pin, verify, then move
  # it into place (same directory, so the move is atomic). Run only verified bytes.
  if [ -f "$hook" ] && [ ! -L "$hook" ] \
      && [ "$(sha256sum < "$hook" | cut -d' ' -f1)" = "$fleet_pin_sha256" ]; then
    :
  else
    curl -q -fsS --proto '=https' --connect-timeout 5 --max-time 20 \
      --max-filesize 4194304 -o "$dl" \
      "$raw/$fleet_pin_commit/.claude/hooks/fleet-memory.sh" || fail "installer download failed"
    [ "$(sha256sum < "$dl" | cut -d' ' -f1)" = "$fleet_pin_sha256" ] \
      || fail "installer digest mismatch; not run"
    mv -f "$dl" "$hook" || fail "installer could not be stored"
  fi
  # The payload: main's HEAD commit (a commit-only fetch; the proxy refuses the
  # REST API for repos not attached to the session), base.md at that commit, and
  # its committer time as the stamp, as the plugin's hook does.
  g=(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE
     -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES
     -u GIT_SHALLOW_FILE -u GIT_NAMESPACE -u GIT_GRAFT_FILE
     GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never GIT_ASKPASS=)
  "${g[@]}" git init -q --bare --template= "$tmp/g" >/dev/null 2>&1 || fail "commit lookup failed"
  "${g[@]}" timeout -k 5 30 git --git-dir="$tmp/g" \
    -c credential.helper= -c core.askPass= -c core.hooksPath=/dev/null \
    -c protocol.allow=never -c protocol.https.allow=always \
    fetch -q --no-tags --depth=1 --filter=tree:0 \
    https://github.com/Adam-S-Daniel/_agent-guidance refs/heads/main >/dev/null 2>&1 \
    || fail "commit lookup failed"
  line=$("${g[@]}" git --git-dir="$tmp/g" log -1 --no-show-signature --format='%H %ct' FETCH_HEAD 2>/dev/null) \
    || fail "commit lookup failed"
  line=${line//$'\r'/}
  head_sha=${line%% *}
  stamp=${line#* }
  [[ "$head_sha" =~ ^[0-9a-f]{40}$ && "$stamp" =~ ^[1-9][0-9]{0,9}$ ]] || fail "commit lookup failed"
  curl -q -fsS --proto '=https' --connect-timeout 5 --max-time 20 \
    --max-filesize 1048576 -o "$tmp/base.md" \
    "$raw/$head_sha/agents-md/base.md" || fail "base.md download failed"
  # The plugin's own check: the exact header every base.md starts with.
  header=$'# AGENTS.md\n\n> **Managed by [`_agent-guidance`].**'
  n="$(LC_ALL=C; printf '%s' "${#header}")"
  [ "$(head -c "$n" "$tmp/base.md"; printf x)" = "${header}x" ] || fail "base.md failed validation"
  # Kept beside the per-session arm hook (below), which puts this copy back when
  # a trimmed block would otherwise stay installed. Never fatal.
  { mkdir -p "$user_claude/fleet-guidance-arm" \
      && cp "$tmp/base.md" "$user_claude/fleet-guidance-arm/saved-base.md" \
      && printf '%s\n' "$stamp" > "$user_claude/fleet-guidance-arm/saved-stamp"; } 2>/dev/null || true
  # HOME is the home the session runs as, the parent of the .claude dir above.
  env HOME="${user_claude%/.claude}" FLEET_GUIDANCE_OWNER=1 \
    FLEET_GUIDANCE_PAYLOAD="$tmp/base.md" FLEET_GUIDANCE_PAYLOAD_STAMP="$stamp" \
    bash "$hook" || fail "installer exited nonzero"
  echo "fleet-guidance-source: _agent-guidance@$head_sha"
)
fleet_out=$(fleet_guidance_install) || fleet_out+=$'\n'"fleet-guidance: setup skipped (unexpected failure)"
printf '%s\n' "${fleet_out#$'\n'}"
# ---- END owner block ----

# ---- BEGIN arm switch hook (trimmed-guidance experiment, ADR 0023) ----
# TEMPORARY. The snapshot above holds the FULL guidance. This writes a small
# per-session script that, while _agent-guidance's experiment schedule is in its
# window, draws the arm for each new session and installs the trimmed file or
# re-installs the full one. The settings.json above registers it for `startup`
# only. It runs the same verified installer the owner block keeps in
# $fleet_hook_dir and checks its digest again; it prints nothing to stdout. It is
# the ONLY experiment writer in a cloud session: the plugin's own hook stands
# aside when this file exists (the two would otherwise race). Never fatal.
arm_dir="$user_claude/fleet-guidance-arm"
if mkdir -p "$arm_dir" 2>/dev/null; then
  {
    printf '#!/bin/bash\nhook=%q\npin=%q\nhome=%q\n' \
      "$fleet_hook_dir/fleet-memory-$fleet_pin_sha256.sh" "$fleet_pin_sha256" "${user_claude%/.claude}"
    cat <<'ARMHOOK'
# fleet-guidance arm switch, run at the start of every session (not on resume or
# compaction: the settings.json matcher is "startup"). Written by
# cloud-env-setup.sh; the three variables above come from it.
#
# TEMPORARY EXPERIMENT (2026-12, ADR 0023 "Update 2026-12-07"). The setup script
# installs the FULL guidance into the environment snapshot. This script then
# draws an arm for THIS session when the schedule on _agent-guidance main says
# the experiment is running: trimmed installs the trimmed file, full re-installs
# base.md (so a trimmed block left by an earlier session in a reused container
# cannot linger). Both use the same stamp, so each replaces the other. Outside
# the window, or when the schedule is unusable, it installs base.md at main's
# HEAD: the plugin's own hook stands aside in a cloud session when this file
# exists, so this is also the refresh. When the network or base.md fails and the
# installed block is a trimmed one this hook put there, it puts back the full
# copy setup saved (saved-base.md, at the higher of its stamp and the block's),
# so no failure leaves a trimmed block in place. It prints nothing to stdout (a
# SessionStart hook's stdout becomes session context); the installer's verdict
# goes to stderr.
# Knobs: FLEET_GUIDANCE_SKIP, FLEET_GUIDANCE_ARM=full|trimmed, and for tests
# FLEET_GUIDANCE_RANDOM=0-99, FLEET_GUIDANCE_RANDOM_SOURCE=<file the draw is read
# from instead of /dev/urandom>, FLEET_GUIDANCE_TODAY=YYYY-MM-DD and
# FLEET_GUIDANCE_TZ=<zone name>. Every curl and git call is bounded; the worst
# case is about 10 s (git) + 3 s + 5 s + 5 s, well inside the hook's timeout.
set -uo pipefail

case "${FLEET_GUIDANCE_SKIP:-}" in
  ""|0|[Ff][Aa][Ll][Ss][Ee]|[Nn][Oo]|[Oo][Ff][Ff]) ;;
  *) exit 0 ;;
esac
[ -z "${FLEET_GUIDANCE_PAYLOAD:-}" ] || exit 0
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)" || exit 0
log="$here/arm-log.tsv"
for tool in curl git timeout sha256sum; do command -v "$tool" >/dev/null 2>&1 || exit 0; done
# Only the verified installer runs: the digest is the one cloud-env-setup.sh pins.
[ -f "$hook" ] && [ ! -L "$hook" ] \
  && [ "$(sha256sum < "$hook" | cut -d' ' -f1)" = "$pin" ] || exit 0

tmp="$(umask 077 && mktemp -d 2>/dev/null)" || exit 0
trap 'rm -rf -- "$tmp"' EXIT
raw=https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance
trimmed_path=experiments/trimmed-guidance/base-trimmed.md
header=$'# AGENTS.md\n\n> **Managed by [`_agent-guidance`].**'
n="$(LC_ALL=C; printf '%s' "${#header}")"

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

# Today in America/New_York, only when the zone really is Eastern: without
# zoneinfo `date` answers in UTC and the day could be wrong, so the schedule then
# counts as unavailable. FLEET_GUIDANCE_TODAY (tests) replaces it.
zone="${FLEET_GUIDANCE_TZ:-America/New_York}"
today=""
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

# One tab-separated line; a failure to write it changes nothing.
record() { # arm reason payload-file-or-empty
  local d=-
  if [ -n "${3:-}" ]; then
    d="$(sha256sum < "$3" 2>/dev/null)"; d="${d:0:8}"
    [[ "$d" =~ ^[0-9a-f]{8}$ ]] || d=-
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${today:--}" "$1" "$2" "$d" "${sha:--}" \
    >> "$log"
}
safely_record() { { record "$@"; } >/dev/null 2>&1 || true; }

install_payload() { # file stamp
  env HOME="$home" FLEET_GUIDANCE_OWNER=1 \
    FLEET_GUIDANCE_PAYLOAD="$1" FLEET_GUIDANCE_PAYLOAD_STAMP="$2" \
    bash "$hook" >&2 </dev/null || true
}

# When the installed block is a TRIMMED one this hook installed (its version is
# the digest of a trimmed row in the arm log), put the full copy setup saved
# back, at the higher of its stamp and the block's so it replaces that block. A
# full block from anywhere else is never touched.
restore_saved() { # why
  local saved="$here/saved-base.md" dest="${CLAUDE_CONFIG_DIR:-$home/.claude}/CLAUDE.md"
  local meta ver del sstamp use
  [ -f "$saved" ] && [ -f "$dest" ] && [ -f "$log" ] || return 0
  meta="$(awk '
    $0 == "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->" { inside=1; next }
    $0 == "<!-- END FLEET GUIDANCE -->" { inside=0 }
    inside && /^<!-- fleet-guidance-version: / && !v { v=$0 }
    inside && /^<!-- fleet-guidance-delivered: / && !d { d=$0 }
    END { print v; print d }
  ' "$dest" 2>/dev/null)" || return 0
  ver="${meta%%$'\n'*}"; del="${meta#*$'\n'}"
  ver="${ver#<!-- fleet-guidance-version: }"; ver="${ver% -->}"
  del="${del#<!-- fleet-guidance-delivered: }"; del="${del% -->}"
  [[ "$ver" =~ ^[0-9a-f]{8}$ && "$del" =~ ^[0-9]{1,10}$ ]] || return 0
  awk -F'\t' -v v="$ver" '$3 == "trimmed" && $5 == v { f=1 } END { exit !f }' "$log" 2>/dev/null \
    || return 0
  sstamp="$(cat "$here/saved-stamp" 2>/dev/null)"
  [[ "$sstamp" =~ ^[0-9]{1,10}$ ]] || sstamp=0
  use=$((10#$sstamp))
  [ $((10#$del)) -le "$use" ] || use=$((10#$del))
  install_payload "$saved" "$use"
  safely_record full "restored-$1" "$saved"
}
# The network or main's commit is not reachable: nothing new can be installed.
network_down() {
  safely_record full network-unavailable ""
  restore_saved network-unavailable
  exit 0
}

# main's HEAD commit and its committer time (the stamp), as the setup script does.
g=(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE
   -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES
   -u GIT_SHALLOW_FILE -u GIT_NAMESPACE -u GIT_GRAFT_FILE
   GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never GIT_ASKPASS=)
"${g[@]}" git init -q --bare --template= "$tmp/g" >/dev/null 2>&1 || network_down
"${g[@]}" timeout -k 2 10 git --git-dir="$tmp/g" \
  -c credential.helper= -c core.askPass= -c core.hooksPath=/dev/null \
  -c protocol.allow=never -c protocol.https.allow=always \
  fetch -q --no-tags --depth=1 --filter=tree:0 \
  https://github.com/Adam-S-Daniel/_agent-guidance refs/heads/main >/dev/null 2>&1 || network_down
line="$("${g[@]}" git --git-dir="$tmp/g" log -1 --no-show-signature --format='%H %ct' FETCH_HEAD 2>/dev/null)" || network_down
line="${line//$'\r'/}"
sha="${line%% *}"
stamp="${line#* }"
[[ "$sha" =~ ^[0-9a-f]{40}$ && "$stamp" =~ ^[1-9][0-9]{0,9}$ ]] || network_down

fetch() { # url out maxbytes seconds
  curl -q -fsS --proto '=https' --proto-redir '=https' --connect-timeout 3 --max-time "$4" \
    --max-filesize "$3" -o "$2" "$1" >/dev/null 2>&1
}
valid() { # file: nonempty, within 1 MiB, starting with the header every base.md has
  local size
  size="$(wc -c < "$1" 2>/dev/null | tr -d ' ')"
  [[ "$size" =~ ^[0-9]+$ ]] && [ "$size" -gt 0 ] && [ "$size" -le 1048576 ] \
    && [ "$(head -c "$n" "$1"; printf x)" = "${header}x" ]
}

arm=""
reason=""
case "${FLEET_GUIDANCE_ARM:-}" in
  full|trimmed) arm="$FLEET_GUIDANCE_ARM"; reason=override ;;
  *)
    draw="${FLEET_GUIDANCE_RANDOM:-}"
    if ! [[ "$draw" =~ ^[0-9]{1,2}$ ]]; then
      draw="$(od -An -N4 -tu4 "${FLEET_GUIDANCE_RANDOM_SOURCE:-/dev/urandom}" 2>/dev/null | tr -d ' \n')"
      if [[ "$draw" =~ ^[0-9]{1,10}$ ]]; then draw=$((10#$draw % 100)); else draw=; fi
    fi
    reason=schedule-unavailable
    # No draw (no /dev/urandom) or no Eastern date means no experiment:
    # read_schedule would take an empty draw for a laptop.
    if [ -n "$draw" ] && [ -n "$today" ] \
        && fetch "$raw/$sha/experiments/trimmed-guidance/schedule.json" "$tmp/schedule.json" 65536 3; then
      verdict="$(read_schedule "$tmp/schedule.json" "$today" "$trimmed_path" "$draw")" || verdict=""
      case "$verdict" in
        outside-window) reason=outside-window ;;
        "schedule full") arm=full; reason=schedule ;;
        "schedule trimmed") arm=trimmed; reason=schedule ;;
      esac
    fi
    ;;
esac
# Not in the experiment (or the schedule is unusable): the full file.
[ -n "$arm" ] || arm=full

payload=""
if [ "$arm" = trimmed ]; then
  if fetch "$raw/$sha/$trimmed_path" "$tmp/trimmed.md" 1048576 5 && valid "$tmp/trimmed.md"; then
    payload="$tmp/trimmed.md"
  else
    arm=full
    reason=trimmed-download-failed
  fi
fi
if [ -z "$payload" ]; then
  if fetch "$raw/$sha/agents-md/base.md" "$tmp/base.md" 1048576 5 && valid "$tmp/base.md"; then
    payload="$tmp/base.md"
  else
    safely_record full base-download-failed ""
    restore_saved base-download-failed
    exit 0
  fi
fi
safely_record "$arm" "$reason" "$payload"
install_payload "$payload" "$stamp"
exit 0
ARMHOOK
  } > "$arm_dir/on-session-start.sh" 2>/dev/null \
    && echo "wiring: wrote $arm_dir/on-session-start.sh" \
    || echo "wiring: could not write the arm switch hook; sessions keep the full guidance"
fi
# ---- END arm switch hook ----

# ---- BEGIN setup record ----
# Which launcher and which version of this script ran, so a cached environment
# can be traced. The record goes to $user_claude/cloud-env-setup.json only: a
# setup script cannot read the environment's variables or network secrets, so
# it cannot reach the usage sink. adam-agentskills-private's plugin sends the
# file from a Stop hook (hooks/cloud-setup-record/on-stop.sh), which expects
# exactly this line's shape: change both together. The launcher passes the
# CLOUD_SETUP_* values. Every value is checked against a fixed shape before it
# is written, so nothing needs escaping. Never fails setup.
setup_record() (
  hex() { [[ "$1" =~ ^[0-9a-f]{$2}$ ]] && printf '%s' "$1"; }
  rand() { od -An -N16 -tx1 /dev/urandom | tr -d ' \n'; }
  version=${CLOUD_SETUP_LAUNCHER_VERSION:-}
  source=${CLOUD_SETUP_SOURCE:-}
  [[ "$version" =~ ^[1-9][0-9]{0,3}$ && "$source" =~ ^(checkout|download)$ ]] \
    || { echo "cloud-env-setup: no launcher values; record skipped"; exit 0; }
  # The installer's own outcome, or `failed` when this script's block gave up.
  status=$(sed -n -e 's/^fleet-guidance: setup skipped.*/failed/p' \
    -e 's/^fleet-guidance: DEGRADED.*/degraded/p' \
    -e 's/^fleet-guidance: \(installed\|current\|skipped\)[ (].*/\1/p' <<<"$fleet_out" | head -n 1)
  guidance_commit=$(sed -n 's/^fleet-guidance-source: _agent-guidance@\([0-9a-f]\{40\}\)$/\1/p' <<<"$fleet_out" | head -n 1)
  id=$(hex "$(rand)" 32) || { echo "cloud-env-setup: no random id; record skipped"; exit 0; }
  ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  launcher_sha=$(hex "${CLOUD_SETUP_LAUNCHER_SHA256:-}" 64)
  script_sha=$(hex "$(sha256sum < "$0" 2>/dev/null | cut -c1-64)" 64) \
    || { echo "cloud-env-setup: cannot hash this script; record skipped"; exit 0; }
  script_commit=$(hex "${CLOUD_SETUP_COMMIT:-}" 40)
  pin=$(hex "${fleet_pin_commit:-}" 40)
  record=$(printf '{"id":"%s","ts":"%s","launcher_version":%s,"launcher_sha256":"%s","script_source":"%s","script_sha256":"%s","script_commit":"%s","fleet_pin_commit":"%s","fleet_guidance_commit":"%s","fleet_guidance":"%s"}' \
    "$id" "$ts" "$version" "$launcher_sha" "$source" "$script_sha" "$script_commit" "$pin" "$guidance_commit" "$status")
  printf '%s\n' "$record" > "$user_claude/cloud-env-setup.json" 2>/dev/null || true
  short=${launcher_sha:0:12}
  echo "cloud-env-setup: launcher v$version ${short:-(no hash)}, script ${script_sha:0:12} from $source${script_commit:+ @${script_commit:0:12}}"
)
setup_record || echo "cloud-env-setup: record skipped (unexpected failure)"
# ---- END setup record ----
exit 0
