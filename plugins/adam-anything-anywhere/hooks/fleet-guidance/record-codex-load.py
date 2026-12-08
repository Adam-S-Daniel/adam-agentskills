#!/usr/bin/env python3
"""record-codex-load.py - append one guidance-load line for a Codex session.

Run by scripts/codex-session-start.sh (the launcher setup.sh --owner-machine
installs) right after on-session-start.sh has written ~/.codex/AGENTS.md. It
writes the same record _agent-guidance's guidance-load-record.sh writes for
Claude Code (its header documents the shape), with surface "codex", to
${XDG_STATE_HOME:-$HOME/.local/state}/fleet-guidance/sessions.jsonl, so
skills-evals' per-surface guidance-version rows can see Codex.

What it reads from that file:
  state             "full" when ${CODEX_HOME:-~/.codex}/AGENTS.md carries
                    `guidance-marker: fleet-full` (or the legacy signature),
                    "stub-only" for `guidance-marker: fleet-stub`, "neither"
                    for a file with neither, "unknown" for a missing or
                    unreadable file;
  guidance_version  the 8 hex of `<!-- fleet-guidance-version: ... -->`;
  check_expected    whether a `fleet-guidance check value: <8 hex>` line is
                    there (null when the state is unknown).
Fields Codex cannot supply (cli, sources, listing, registry_sha, uploaded) are
null or absent, and check_reported is "absent": the launcher never sees the
model's reply. `repos` is 0 for the same reason.

One line per session: the session id comes from the hook event's `session_id`
(env CODEX_HOOK_INPUT, set by the launcher) and only its sha256 prefix is
recorded; a flag file under done/ keeps a resume from writing a second line.
With no session id every run is its own session. Best effort and silent: it
prints nothing and always exits 0.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import uuid

MAX_AGENTS_MD = 4 * 1024 * 1024
# The same signatures guidance-load-record.sh counts: the marker, or the text a
# file carried before the marker existed.
FULL = ("guidance-marker: fleet-full", "## Working in these repos")
STUB = ("guidance-marker: fleet-stub", "Fleet guidance is delivered once per session")
VERSION_RE = re.compile(r"<!-- fleet-guidance-version: ([0-9a-f]{8}) -->")
CHECK_RE = re.compile(r"fleet-guidance check value: [0-9a-f]{8}")


def state_dir() -> str:
    base = os.environ.get("XDG_STATE_HOME") or ""
    if not os.path.isabs(base):
        base = os.path.join(os.environ.get("HOME") or os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "fleet-guidance")


def read_lines(path: str) -> list | None:
    """The file's lines, or None when it is missing, not a regular file, too
    big or unreadable."""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > MAX_AGENTS_MD:
            return None
        with open(path, encoding="utf-8", errors="replace") as handle:
            return [line.rstrip("\r\n") for line in handle]
    except OSError:
        return None


def classify(lines: list | None) -> tuple:
    if lines is None:
        return "unknown", None, None
    text = "\n".join(lines)
    state = ("full" if any(sig in text for sig in FULL)
             else "stub-only" if any(sig in text for sig in STUB) else "neither")
    version = next((m.group(1) for m in map(VERSION_RE.fullmatch, lines) if m), None)
    return state, version, any(CHECK_RE.fullmatch(line) for line in lines)


def session_id() -> str | None:
    try:
        event = json.loads(os.environ.get("CODEX_HOOK_INPUT") or "")
    except ValueError:
        return None
    sid = event.get("session_id") if isinstance(event, dict) else None
    return sid if isinstance(sid, str) and sid else None


def main() -> None:
    codex = os.environ.get("CODEX_HOME") or os.path.join(
        os.environ.get("HOME") or os.path.expanduser("~"), ".codex")
    state, version, expected = classify(read_lines(os.path.join(codex, "AGENTS.md")))
    sid = session_id()
    digest = hashlib.sha256((sid or uuid.uuid4().hex).encode("utf-8")).hexdigest()
    states = state_dir()
    os.makedirs(os.path.join(states, "done"), exist_ok=True)
    if sid is not None:
        try:
            os.close(os.open(os.path.join(states, "done", digest), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError:
            return
    record = {
        "v": 1,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "kind": "guidance-load",
        "session": digest[:16],
        "surface": "codex",
        "remote": False,
        "cli": None,
        "state": state,
        "repos": 0,
        "guidance_version": version,
        "check_expected": expected,
        "check_reported": "absent",
        "registry_sha": None,
        "sources": None,
        "sources_dropped": None,
        "uploaded": None,
    }
    fd = os.open(os.path.join(states, "sessions.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(record, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError):
        pass
    sys.exit(0)
