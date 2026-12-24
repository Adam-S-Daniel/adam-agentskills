"""Tests for adam-anything-anywhere's emit-context.sh (ADR 0023, "Update 2026-12-23").

It prints the installed fleet guidance as session context, one part per call, in
the one kind of session that cannot read the installed file: a claude.ai project
thread, whose container only serves tools (CLAUDE_CODE_MCP_SERVE_CHILD=1).

Hermetic: HOME is a tmp dir, the environment is built from scratch, and the wait
for a missing block is 0 unless a case plants a fake `sleep`.

Run: python3 -m pytest scripts/test_fleet_guidance_context.py -q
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
EMIT = HOOKS / "fleet-guidance" / "emit-context.sh"
BUNDLED = HOOKS / "fleet-guidance" / "fleet-guidance.md"
BEGIN = "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->"
END = "<!-- END FLEET GUIDANCE -->"
CHECK = "fleet-guidance check value: 0123abcd"
PARTS = 3
# What Claude Code accepts from one hook before it keeps only a preview.
HOOK_OUTPUT_CAP = 10_000
BASH = shutil.which("bash")

posix_only = pytest.mark.skipif(os.name == "nt" or BASH is None,
                                reason="drives the hook script with a POSIX bash")


def install(home: Path, body: str, newline: str = "\n") -> Path:
    path = home / ".claude" / "CLAUDE.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = f"my own notes\n{BEGIN}\n{body}{CHECK}\n{END}\nmore of my notes\n"
    path.write_bytes(text.replace("\n", newline).encode())
    return path


def run(home: Path, part: str, path: str = os.defpath, **extra: str) -> str:
    env = {"PATH": path, "HOME": str(home), "CLAUDE_CODE_MCP_SERVE_CHILD": "1",
           "FLEET_GUIDANCE_CONTEXT_WAIT": "0", "LC_ALL": "C.UTF-8", **extra}
    proc = subprocess.run([str(BASH), str(EMIT), *([part] if part else [])], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True,
                          encoding="utf-8", timeout=60, check=False)
    assert (proc.returncode, proc.stderr) == (0, ""), proc
    return proc.stdout


def bodies(home: Path, **extra: str) -> list[str]:
    """Each nonempty part without its one-line heading."""
    out = [run(home, str(n), **extra) for n in range(1, PARTS + 1)]
    return [text.split("\n\n", 1)[1] for text in out if text]


@posix_only
def test_the_parts_together_are_the_bundled_guidance_and_each_fits_the_cap(tmp_path: Path):
    body = BUNDLED.read_text(encoding="utf-8")
    install(tmp_path, body)
    assert "".join(bodies(tmp_path)) == body + CHECK + "\n"
    for n in range(1, PARTS + 1):
        text = run(tmp_path, str(n))
        assert len(text) < HOOK_OUTPUT_CAP
        assert text.startswith(f"Fleet guidance, part {n} of {PARTS}. ")
        assert "longer than this hook can print" not in text


@posix_only
def test_the_largest_guidance_the_fleet_allows_still_fits(tmp_path: Path):
    # base.md must stay under 26 KiB (its own opening paragraph).
    body = ("x" * 79 + "\n") * (26 * 1024 // 80)
    install(tmp_path, body)
    assert "".join(bodies(tmp_path)) == body + CHECK + "\n"


@posix_only
def test_short_guidance_uses_fewer_parts(tmp_path: Path):
    install(tmp_path, "one rule\n")
    assert run(tmp_path, "1").startswith("Fleet guidance, part 1 of 1. ")
    assert run(tmp_path, "2") == run(tmp_path, "3") == ""


@posix_only
def test_guidance_too_long_for_the_parts_says_where_the_rest_is(tmp_path: Path):
    path = install(tmp_path, ("y" * 99 + "\n") * 400)
    last = run(tmp_path, str(PARTS))
    assert last.endswith(f"Read the rest in {path} now.\n")
    assert len(last) < HOOK_OUTPUT_CAP


@posix_only
@pytest.mark.parametrize("value", ["", "0", "true"])
def test_any_other_session_gets_nothing(tmp_path: Path, value: str):
    install(tmp_path, "one rule\n")
    assert run(tmp_path, "1", CLAUDE_CODE_MCP_SERVE_CHILD=value) == ""


@posix_only
@pytest.mark.parametrize("extra", [{"FLEET_GUIDANCE_SKIP": "1"},
                                   {"FLEET_GUIDANCE_PAYLOAD": "/x.md"}])
def test_skip_and_another_delivery_are_honored(tmp_path: Path, extra: dict[str, str]):
    install(tmp_path, "one rule\n")
    assert run(tmp_path, "1", **extra) == ""


@posix_only
@pytest.mark.parametrize("part", ["", "0", "4", "x", "1 1"])
def test_a_part_that_does_not_exist_prints_nothing(tmp_path: Path, part: str):
    install(tmp_path, "one rule\n")
    assert run(tmp_path, part) == ""


@posix_only
def test_only_the_block_is_printed_and_crlf_is_tolerated(tmp_path: Path):
    install(tmp_path, "one rule\n", newline="\r\n")
    assert bodies(tmp_path) == [f"one rule\n{CHECK}\n"]


@posix_only
@pytest.mark.parametrize("text", [None, "my notes\n", f"{BEGIN}\nhalf a block\n"])
def test_a_missing_block_is_reported_once(tmp_path: Path, text: str | None):
    if text is not None:
        path = install(tmp_path, "")
        path.write_text(text, encoding="utf-8")
    assert run(tmp_path, "1").startswith("fleet-guidance: DEGRADED")
    assert run(tmp_path, "2") == run(tmp_path, "3") == ""


@posix_only
def test_it_waits_for_the_install_hook_that_runs_beside_it(tmp_path: Path):
    ready = tmp_path / "ready.md"
    ready.write_text(f"{BEGIN}\none rule\n{END}\n", encoding="utf-8")
    (tmp_path / ".claude").mkdir()
    fake = tmp_path / "bin" / "sleep"  # the first wait is when the install lands
    fake.parent.mkdir()
    fake.write_text(f"#!/bin/sh\ncp {shlex.quote(str(ready))} "
                    f"{shlex.quote(str(tmp_path / '.claude' / 'CLAUDE.md'))}\n", encoding="utf-8")
    fake.chmod(0o755)
    out = run(tmp_path, "1", path=f"{fake.parent}{os.pathsep}{os.defpath}",
              FLEET_GUIDANCE_CONTEXT_WAIT="2")
    assert out.endswith("\n\none rule\n")


def test_claude_code_json_runs_every_part_when_a_context_starts_empty():
    groups = json.loads((HOOKS / "claude-code.json").read_text(encoding="utf-8"))["hooks"]
    group = groups["SessionStart"][2]
    # resume and fork keep the conversation, which already holds the text.
    assert group["matcher"] == "startup|clear|compact"
    script = "${CLAUDE_PLUGIN_ROOT}/hooks/fleet-guidance/emit-context.sh"
    assert [shlex.split(h["command"]) for h in group["hooks"]] == [
        ["/usr/bin/env", "bash", script, str(n)] for n in range(1, PARTS + 1)]
    assert all(h["type"] == "command" and h["timeout"] == 30 for h in group["hooks"])
    assert f"\nPARTS={PARTS}\n" in EMIT.read_text(encoding="utf-8")
