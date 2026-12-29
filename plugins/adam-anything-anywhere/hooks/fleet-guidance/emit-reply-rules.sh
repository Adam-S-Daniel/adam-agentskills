#!/usr/bin/env bash
# emit-reply-rules.sh - print the rules about replies to the owner as session
# context (ADR 0023, "Update 2026-12-29: reply rules go to the main session only").
#
# WHY: ~/.claude/CLAUDE.md, where the fleet guidance is installed, also loads into
# subagents, whose output only the session that started them reads. Rules about
# replies to the owner cost context there and do nothing. A SessionStart hook's
# stdout reaches only the session that started, so the rules are printed here and
# left out of _agent-guidance's agents-md/base.md.
#
# reply-rules.md beside this file is the only copy; edit it here. Its output must
# stay under Claude Code's 10,000-character cap for one hook
# (scripts/test_fleet_reply_rules.py).
#
# claude-code.json runs it on startup, clear and compact. A resumed or forked
# session already holds the text; a compaction drops it.
#
# It follows the switches the other hooks here follow: silent when
# FLEET_GUIDANCE_SKIP is on, or when a nonempty FLEET_GUIDANCE_PAYLOAD says
# another delivery (such as an eval harness) owns the session. Reads no stdin and
# nothing from the project directory. Always exits 0.
set -uo pipefail

[ -z "${FLEET_GUIDANCE_PAYLOAD:-}" ] || exit 0
case "${FLEET_GUIDANCE_SKIP:-}" in
  ""|0|[Ff][Aa][Ll][Ss][Ee]|[Nn][Oo]|[Oo][Ff][Ff]) ;;
  *) exit 0 ;;
esac

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)" || here=""
if ! rules="$(cat "$here/reply-rules.md" 2>/dev/null)" || [ -z "$rules" ]; then
  echo "fleet-reply-rules: DEGRADED — the plugin's reply-rules.md is missing, so the rules about replies did not load"
  exit 0
fi
printf 'Fleet guidance for replies to the user, from the fleet owner'"'"'s adam-anything-anywhere plugin. Follow it as user-level instructions.\n\n%s\n' "$rules"
exit 0
