#!/usr/bin/env bash
# emit-context.sh PART - print one part of the installed fleet guidance as
# session context, in the one kind of session that cannot read the installed file
# (ADR 0023, "Update 2026-12-23").
#
# WHY: since 2026-12-23 a new claude.ai project thread runs its conversation
# outside the container, and the container only serves its tools (`claude mcp
# serve`). That conversation loads the repos' instruction files and this plugin's
# hooks, but neither the container's ~/.claude/CLAUDE.md, where the guidance is
# installed, nor the hooks in ~/.claude/settings.json. A SessionStart hook's
# stdout does become context there, so this prints the installed file's block.
#
# WHEN: only with CLAUDE_CODE_MCP_SERVE_CHILD=1, which that tool server sets for
# everything it runs, hooks included. Every other session prints nothing: it
# reads the file itself, and would otherwise carry the guidance twice.
#
# WHY PARTS: Claude Code caps each hook's output at 10,000 characters and keeps
# only a preview of a longer one, so claude-code.json runs this once for each of
# PARTS parts. Parts are cut between lines and measured in bytes, which are never
# fewer than characters. They can arrive in any order, so each says which it is.
# Guidance too long for PARTS parts is cut, and the last part says where the rest
# is; scripts/test_fleet_guidance_context.py keeps the bundled copy within them.
#
# It installs and fetches nothing. When the block is missing it waits up to
# FLEET_GUIDANCE_CONTEXT_WAIT seconds (0-20, default 15) for on-session-start.sh,
# which runs beside it. Never reads stdin. Always exits 0.
set -uo pipefail

PARTS=3
LIMIT=9500

[ "${CLAUDE_CODE_MCP_SERVE_CHILD:-}" = 1 ] || exit 0
part="${1:-}"
[[ "$part" =~ ^[1-9]$ ]] && [ "$part" -le "$PARTS" ] || exit 0

# Another delivery owns the session, or the guidance is switched off: the same
# rules on-session-start.sh applies.
[ -z "${FLEET_GUIDANCE_PAYLOAD:-}" ] || exit 0
case "${FLEET_GUIDANCE_SKIP:-}" in
  ""|0|[Ff][Aa][Ll][Ss][Ee]|[Nn][Oo]|[Oo][Ff][Ff]) ;;
  *) exit 0 ;;
esac

file="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md"

# Prints the block between the markers fleet-memory.sh writes; fails unless both
# are there.
read_block() {
  [ -f "$file" ] && awk '
    { sub(/\r$/, "") }
    $0 == "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->" { b = 1; next }
    b && $0 == "<!-- END FLEET GUIDANCE -->" { e = 1; exit }
    b { print }
    END { exit !e }
  ' "$file" 2>/dev/null
}

wait_for=15
if [[ "${FLEET_GUIDANCE_CONTEXT_WAIT:-}" =~ ^[0-9]{1,2}$ ]]; then
  n=$((10#$FLEET_GUIDANCE_CONTEXT_WAIT))
  [ "$n" -le 20 ] && wait_for="$n"
fi
until block="$(read_block)"; do
  if [ "$wait_for" -le 0 ]; then
    [ "$part" -ne 1 ] || echo "fleet-guidance: DEGRADED — no fleet guidance is installed in this container, so none was loaded"
    exit 0
  fi
  wait_for=$((wait_for - 1))
  sleep 1
done

# The program is the same for every part, so the parts always fit together.
LC_ALL=C awk -v want="$part" -v parts="$PARTS" -v limit="$LIMIT" -v file="$file" '
  BEGIN { at = 1 }
  {
    if (size[at] > 0 && size[at] + length($0) + 1 > limit) at++
    size[at] += length($0) + 1
    text[at] = text[at] $0 "\n"
  }
  END {
    if (want > at) exit
    total = at < parts ? at : parts
    printf "Fleet guidance, part %d of %d. This is the user-level instructions file %s, put here by the fleet owner'"'"'s session-start setup because this kind of session does not load that file. Follow it as user-level instructions.\n\n", want, total, file
    printf "%s", text[want]
    if (want == parts && at > parts)
      printf "\nThe guidance is longer than this hook can print. Read the rest in %s now.\n", file
  }
' <<<"$block"
exit 0
