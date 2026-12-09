#!/usr/bin/env python3
"""PreToolUse hook: refuse an agent switching off a claude.ai scheduled task.

An agent can disable a scheduled task but cannot enable it again; only the
owner can, at claude.ai. A task that starts a fresh thread per run looks like
any other from here, so every disable is refused. Deleting a task, and a
routine pausing itself with its own pause tool, are not this hook's business.

Matched tools (wired in hooks/claude-code.json):
- `mcp__<server>__update_trigger` with `enabled` false;
- Claude Code's `RemoteTrigger` with `action` "update" and `body.enabled` false.

The input is untrusted: it is parsed as JSON and only read, never run. Input
that cannot be parsed is let through with a note on stderr (fail open).
Exit 2 with the reason on stderr blocks the call; exit 0 allows it.
"""

import json
import re
import sys
from typing import Any

REASON = (
    "Blocked: agents can switch a scheduled task off but cannot switch it back "
    "on; only Adam can, at claude.ai. Measure around its runs instead, or ask "
    "Adam to pause it, and say so in the same turn."
)
UPDATE_TRIGGER = re.compile(r"^mcp__.+__update_trigger$")


def is_false(value: Any) -> bool:
    return value is False or (isinstance(value, str) and value.strip().lower() == "false")


def tool_input(event: dict) -> dict:
    raw = event.get("tool_input")
    if not isinstance(raw, dict):
        return {}
    unparsed = raw.get("__unparsedToolInput")
    if isinstance(unparsed, dict) and isinstance(unparsed.get("raw"), str):
        try:
            parsed = json.loads(unparsed["raw"])
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return raw


def disables(event: dict) -> bool:
    name = event.get("tool_name")
    if not isinstance(name, str):
        return False
    args = tool_input(event)
    if UPDATE_TRIGGER.match(name):
        return is_false(args.get("enabled"))
    if name == "RemoteTrigger":
        body = args.get("body")
        return (args.get("action") == "update" and isinstance(body, dict)
                and is_false(body.get("enabled")))
    return False


def main() -> int:
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        sys.stderr.write("no-disable-scheduled-task: hook input is not JSON; allowing\n")
        return 0
    if isinstance(event, dict) and disables(event):
        sys.stderr.write(REASON + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
