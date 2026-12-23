#!/usr/bin/env bash
# Launch a detached, interactive Claude Code session inside WSL — for use WHEN CLAUDE
# ITSELF IS RUNNING INSIDE WSL/Linux. It uses Windows interop (wt.exe) to open a real
# Windows Terminal window hosting the WSL session, so the result is identical to the
# Windows-host path (launch-wsl-claude.ps1): a new, interactive, remote-controllable
# Claude session in the target WSL directory.
#
# Usage:
#   ./launch-wsl-claude.sh --dir /home/<user>/repos/GHA-bench
#   ./launch-wsl-claude.sh --dir /home/<user>/repos/GHA-bench --prompt "Stand by for instructions."
set -euo pipefail

DIR=""; PROMPT=""; PROMPT_FILE=""; DISTRO="Ubuntu"; RC_NAME=""; RC_BARE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dir)                 DIR="$2"; shift 2;;
    --prompt)              PROMPT="$2"; shift 2;;
    --prompt-file)         PROMPT_FILE="$2"; shift 2;;
    --distro)              DISTRO="$2"; shift 2;;
    --remote-control-name) RC_NAME="$2"; shift 2;;
    --remote-control)
      # Optional value, like claude's own `--remote-control [name]`.
      if [ $# -ge 2 ] && [ "${2#--}" = "$2" ]; then RC_NAME="$2"; shift 2
      else RC_BARE=1; shift; fi;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done
[ -n "$DIR" ] || { echo "--dir is required (a WSL path, e.g. /home/<user>/repos/GHA-bench)" >&2; exit 2; }
if [ -n "$PROMPT" ] && [ -n "$PROMPT_FILE" ]; then
  echo "pass --prompt or --prompt-file, not both" >&2; exit 2
fi
if [ -n "$PROMPT_FILE" ]; then
  [ -f "$PROMPT_FILE" ] || { echo "prompt file not found: $PROMPT_FILE" >&2; exit 2; }
  # A long prompt travels as a path the session reads, not as argv text that
  # wt.exe re-parses.
  PROMPT="Read the file $(realpath "$PROMPT_FILE") and follow the instructions in it."
fi

# Store apps cannot activate from Windows session 0. Query a Win32 shell;
# only dry runs may override the result for hermetic tests.
SESSION0=0
owned_prompt_file=""; argv_file=""
cleanup_launch_files() {
  local result=$?
  [ -z "$argv_file" ] || rm -f -- "$argv_file"
  if [ "$result" -ne 0 ] && [ -n "$owned_prompt_file" ]; then
    rm -f -- "$owned_prompt_file"
  fi
}
trap cleanup_launch_files EXIT
WINDOWS_PS="$(command -v pwsh.exe || command -v powershell.exe || true)"
if [ -n "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ] && [ "${LAUNCH_CLAUDE_FORCE_SESSION0:-}" = 1 ]; then
  SESSION0=1
elif [ -n "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ] && [ "${LAUNCH_CLAUDE_FORCE_SESSION0:-}" = 0 ]; then
  SESSION0=0
elif [ -n "$WINDOWS_PS" ]; then
  WINDOWS_SESSION="$("$WINDOWS_PS" -NoProfile -Command '[System.Diagnostics.Process]::GetCurrentProcess().SessionId')" || {
    echo "Could not determine the Windows session id." >&2; exit 1;
  }
  WINDOWS_SESSION="${WINDOWS_SESSION//$'\r'/}"
  case "$WINDOWS_SESSION" in
    0) SESSION0=1;;
    *[!0-9]*|'') echo "Invalid Windows session id." >&2; exit 1;;
  esac
elif [ -z "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ]; then
  echo "pwsh.exe or powershell.exe is required to determine the Windows session id." >&2; exit 1
fi
if [ "$SESSION0" = 1 ] && [ -n "$PROMPT" ] && [ -z "$PROMPT_FILE" ]; then
  if [ -n "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ]; then
    PROMPT_FILE='/tmp/launch-claude-prompt-<guid>.txt'
  else
    PROMPT_FILE="$(umask 077; mktemp /tmp/launch-claude-prompt-XXXXXXXX.txt)"
    owned_prompt_file="$PROMPT_FILE"
    printf '%s' "$PROMPT" > "$PROMPT_FILE"
  fi
  PROMPT="Read the file $PROMPT_FILE and follow the instructions in it."
fi

# Resolve the absolute claude binary. command -v usually works in-context here, but a
# non-login shell may lack ~/.local/bin on PATH, so fall back to known install paths.
CLAUDE="$(command -v claude || true)"
if [ -z "$CLAUDE" ]; then
  for p in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /usr/local/bin/claude /usr/bin/claude; do
    [ -x "$p" ] && CLAUDE="$p" && break
  done
fi
[ -n "$CLAUDE" ] || { echo "claude not found in this WSL environment — is Claude Code installed?" >&2; exit 1; }

# wt.exe is reachable from WSL via Windows interop (appendWindowsPath). It gives the
# session a proper ConPTY — a bare wsl/console spawn gets a malformed TTY and an
# initial-prompt session would exit immediately.
WT="$(command -v wt.exe || true)"
[ -n "$WT" ] || { echo "wt.exe not found — needs WSL with Windows interop + Windows Terminal installed" >&2; exit 1; }

# wt.exe re-parses its OWN command line and treats an unescaped ';' as a
# subcommand separator (new-tab) — even when the ';' sits inside a single
# argv element that already arrived pre-quoted via exec. Shell/exec argv
# boundaries don't protect it; only wt's own documented escape does, a
# literal backslash before the semicolon (`\;`). So a prompt like
# "Work issue #5; it has evidence" splits: the real tab gets the prompt
# truncated at the ';', plus a stray tab trying to run the remainder as a
# command (error 0x80070002). Escape every argument handed to wt.exe, not
# just the prompt — uniform is simpler than guessing which ones could
# contain ';'.
wt_escape() { printf '%s' "${1//;/\\;}"; }

claude_args=()
[ -n "$RC_NAME" ] && claude_args+=(--remote-control "$(wt_escape "$RC_NAME")")
if [ -n "$PROMPT" ]; then
  # Initial-prompt mode: the WHOLE prompt is ONE argument or Claude gets only the first
  # word. No -p/--print, so the session stays interactive after the first turn.
  claude_args+=("$(wt_escape "$PROMPT")")
  MODE="initial-prompt"
else
  # Default: open a fresh session directly by id (skips the agents-view landing).
  claude_args+=(--session-id "$(cat /proc/sys/kernel/random/uuid)")
  MODE="session-id"
fi
# `--remote-control [name]` takes an OPTIONAL value, so a bare flag goes LAST:
# anywhere earlier it would swallow the prompt as the session's name.
[ -n "$RC_BARE" ] && [ -z "$RC_NAME" ] && claude_args+=(--remote-control)

# Give the new session the FULL login PATH (/snap/bin -> pwsh, ~/.bun/bin -> bun,
# ~/.npm-global/bin, ~/.dotnet, ~/.local/bin, ...) so the agent's own subprocesses don't
# fail with "pwsh: command not found". We capture it from an interactive login shell
# (`bash -lic` — bun/npm-global are added in ~/.bashrc, so plain `-lc` misses them) and
# inject it with `env PATH=...`. We must NOT wrap claude in an interactive shell to do
# this: an interactive bash grabs the ConPTY's process group and the claude TUI then
# exits immediately. `env` is a transparent exec, so claude stays a direct child holding
# the ConPTY (exactly like the bare-claude launch that works) — just with the right PATH.
# An interactive login shell can print a banner to STDOUT before running our command —
# e.g. Ubuntu's "sudo_root" lecture (/etc/bash.bashrc) on any HOME that lacks
# ~/.sudo_as_admin_successful or ~/.hushlogin, such as a fresh WSL user or a hermetic
# test HOME. `2>/dev/null` only drops stderr, so that banner text would otherwise land
# inside $LOGIN_PATH and get injected as (part of) the launched session's PATH. The
# final `printf %s "$PATH"` has no trailing newline and PATH itself never contains one,
# so the real value is always everything after the LAST newline in the captured output;
# any banner lines sort earlier and are discarded.
LOGIN_PATH="$(bash -lic 'printf %s "$PATH"' 2>/dev/null)"
LOGIN_PATH="${LOGIN_PATH##*$'\n'}"

# The same `env` clears CLAUDE_CODE_CHILD_SESSION and sets
# CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1 in the launched process itself: this
# shell is often a Claude Code tool shell, whose child marker would make the
# new claude a nested session, left out of --resume, --continue, history and
# `claude agents`. Never rely on what crosses wt.exe/wsl.exe on its own.
wt_args=(
  "$WT" wsl.exe -d "$(wt_escape "$DISTRO")" --cd "$(wt_escape "$DIR")" -- env \
  -u CLAUDE_CODE_CHILD_SESSION CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1 \
  "PATH=$(wt_escape "${LOGIN_PATH:-$PATH}")" "$(wt_escape "$CLAUDE")" "${claude_args[@]}"
)

if [ "$SESSION0" = 1 ]; then
  [ -n "$WINDOWS_PS" ] || { echo "A Windows PowerShell shell is required for session-0 dispatch." >&2; exit 1; }
  script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
  # NUL-delimited UTF-8 preserves every argv boundary without shell evaluation.
  # The handoff contains file paths/instructions, never the original prompt.
  argv_file="$(umask 077; mktemp /tmp/launch-claude-argv-XXXXXXXX.bin)"
  printf '%s\0' "${wt_args[@]:1}" > "$argv_file"
  helper_path="$(wslpath -w "$script_dir/launch-session0-task.ps1")"
  argv_path="$(wslpath -w "$argv_file")"
  task_flags=()
  [ -n "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ] && task_flags+=(-PrintArgs)
  "$WINDOWS_PS" -NoProfile -ExecutionPolicy Bypass -File "$helper_path" -ArgumentFile "$argv_path" "${task_flags[@]}"
  if [ -z "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ]; then
    echo "Launched detached Claude ($MODE) in ${DISTRO}:${DIR}"
  fi
  exit 0
fi

if [ -n "${LAUNCH_WSL_CLAUDE_DRY_RUN:-}" ]; then
  # Test hook: print the exact argv wt.exe would receive, one per line, and
  # stop before launching, so the escaping can be asserted on.
  printf '%s\n' "${wt_args[@]}"
  exit 0
fi

# Wait, with a limit, for wt.exe to return: "Launched" is printed only on its
# exit 0. Returning at once also loses the launch in a shell that kills its
# background processes when a command ends. A wt.exe still running at the limit
# is left alone and reported as unconfirmed.
WAIT_SECONDS="${LAUNCH_WSL_CLAUDE_WAIT_SECONDS:-10}"
"${wt_args[@]}" &
wt_pid=$!
for ((tick = 0; tick < WAIT_SECONDS * 10; tick++)); do
  [ -n "$(jobs -rp)" ] || break
  sleep 0.1
done
if [ -n "$(jobs -rp)" ]; then
  disown 2>/dev/null || true
  echo "Unconfirmed: wt.exe had not returned after ${WAIT_SECONDS}s ($MODE, ${DISTRO}:${DIR}). Check for the new tab."
  exit 0
fi
wt_status=0
wait "$wt_pid" || wt_status=$?
if [ "$wt_status" -ne 0 ]; then
  echo "wt.exe failed (exit $wt_status): Claude was not launched." >&2
  exit 1
fi
echo "Launched detached Claude ($MODE) in ${DISTRO}:${DIR}"
