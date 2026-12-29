"""Tests for adam-anything-anywhere's emit-reply-rules.sh (ADR 0023, "Update 2026-12-29:
reply rules go to the main session only").

Hermetic: the environment is built from scratch and HOME is a tmp dir.

Run: python3 -m pytest scripts/test_fleet_reply_rules.py -q
"""

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOKS = REPO / "plugins" / "adam-anything-anywhere" / "hooks"
EMIT = HOOKS / "fleet-guidance" / "emit-reply-rules.sh"
RULES = HOOKS / "fleet-guidance" / "reply-rules.md"
# What Claude Code accepts from one hook before it keeps only a preview.
HOOK_OUTPUT_CAP = 10_000
BASH = shutil.which("bash")

posix_only = pytest.mark.skipif(os.name == "nt" or BASH is None,
                                reason="drives the hook script with a POSIX bash")


def run(home: Path, script: Path = EMIT, **extra: str) -> str:
    env = {"PATH": os.defpath, "HOME": str(home), "LC_ALL": "C.UTF-8", **extra}
    proc = subprocess.run([str(BASH), str(script)], env=env, cwd=home,
                          stdin=subprocess.DEVNULL, capture_output=True,
                          encoding="utf-8", timeout=60, check=False)
    assert (proc.returncode, proc.stderr) == (0, ""), proc
    return proc.stdout


@posix_only
def test_it_prints_the_rules_under_the_cap(tmp_path: Path) -> None:
    out = run(tmp_path)
    heading, body = out.split("\n\n", 1)
    assert heading.startswith("Fleet guidance for replies to the user")
    assert body == RULES.read_text(encoding="utf-8")
    assert len(out.encode()) < HOOK_OUTPUT_CAP
    assert "## Anything you name gets its link" in body


@posix_only
@pytest.mark.parametrize("extra", [
    {"FLEET_GUIDANCE_SKIP": "1"},
    {"FLEET_GUIDANCE_SKIP": "yes"},
    {"FLEET_GUIDANCE_PAYLOAD": "/tmp/other.md"},
])
def test_skip_and_another_delivery_are_honored(tmp_path: Path, extra: dict[str, str]) -> None:
    assert run(tmp_path, **extra) == ""


@posix_only
@pytest.mark.parametrize("value", ["", "0", "False", "no", "OFF"])
def test_an_off_spelling_of_skip_does_not_skip(tmp_path: Path, value: str) -> None:
    assert run(tmp_path, FLEET_GUIDANCE_SKIP=value) != ""


@posix_only
def test_a_missing_rules_file_is_reported(tmp_path: Path) -> None:
    script = shutil.copy(EMIT, tmp_path / EMIT.name)
    assert run(tmp_path, Path(script)).startswith("fleet-reply-rules: DEGRADED")


def test_it_runs_whenever_a_context_starts_empty_and_in_claude_code_only() -> None:
    groups = json.loads((HOOKS / "claude-code.json").read_text(encoding="utf-8"))["hooks"]
    script = "${CLAUDE_PLUGIN_ROOT}/hooks/fleet-guidance/emit-reply-rules.sh"
    matchers = [g["matcher"] for g in groups["SessionStart"] for h in g["hooks"]
                if shlex.split(h["command"]) == ["/usr/bin/env", "bash", script]]
    assert matchers == ["startup|clear|compact"]
    assert EMIT.name not in (HOOKS / "hooks.json").read_text(encoding="utf-8")
