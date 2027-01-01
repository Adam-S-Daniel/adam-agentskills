#!/usr/bin/env python3
"""PreToolUse hook: refuse a secret in a Claude cloud environment's variables.

Every session in a cloud environment, and everything it runs, can read its
variables, so a secret there is exposed to all of them. A variable is refused
when its NAME looks secret or its VALUE has a known secret shape. The reason
names the variable, never its value.

Matched tools (wired in hooks/claude-code.json): `mcp__<server>__`
`create_environment`, `update_environment` and `update_trigger`, each of
which takes `set_environment_variables` (name -> value).

The input is untrusted: it is parsed as JSON and only read, never run. Input
that cannot be parsed is let through with a note on stderr (fail open).
Exit 2 with the reason on stderr blocks the call; exit 0 allows it.
"""

import json
import re
import sys
from typing import List

REASON = (
    "Blocked: every session in a cloud environment, and everything it runs, "
    "can read its variables. Use a proxy-signed network secret, or make the "
    "call from a GitHub Actions workflow with an Actions secret."
)
TOOLS = re.compile(r"^mcp__.+__(create_environment|update_environment|update_trigger)$")
SECRET_NAME = re.compile(
    r"TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL"
    r"|(^|_)PEM(_|$)|(^|_)PAT(_|$)|(^|_)KEY$",
    re.IGNORECASE)
SECRET_VALUE = re.compile(
    r"sk-ant-|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|\bAKIA[0-9A-Z]{16}\b|-----BEGIN"
    r"|\bxox[abeprs]-[A-Za-z0-9-]{10,}"
    # A password inside a database URL: scheme://user:password@host. One that
    # starts with `$`, `<` or `{` is a placeholder.
    r"|\b(?:postgres(?:ql)?|mysql|mariadb|mongodb|rediss?|mssql|sqlserver|cockroachdb|clickhouse)"
    r"(?:\+[a-z0-9_]+)?://[^/\s:@?#]*:(?![$<{])[^/\s@?#,]+@")
MAX_NAME_SHOWN = 64


def flagged(variables: dict) -> List[str]:
    """Names of the variables that look secret, by name or by value."""
    hits = []
    for name, value in variables.items():
        name = str(name)
        if SECRET_NAME.search(name) or (isinstance(value, str) and SECRET_VALUE.search(value)):
            # The name only, cut and made printable; never the value.
            hits.append(re.sub(r"[^A-Za-z0-9_.-]", "?", name[:MAX_NAME_SHOWN]))
    return hits


def main() -> int:
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        sys.stderr.write("no-secret-env-vars: hook input is not JSON; allowing\n")
        return 0
    if not isinstance(event, dict):
        return 0
    name = event.get("tool_name")
    args = event.get("tool_input")
    if not (isinstance(name, str) and TOOLS.match(name) and isinstance(args, dict)):
        return 0
    variables = args.get("set_environment_variables")
    if not isinstance(variables, dict):
        return 0
    hits = flagged(variables)
    if hits:
        sys.stderr.write(f"{REASON} Variables refused: {', '.join(sorted(hits))}.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
