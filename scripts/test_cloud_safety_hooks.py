"""Tests for the adam-anything-anywhere plugin's cloud-safety hooks.

Two Claude-only PreToolUse hooks (plugins/adam-anything-anywhere/hooks/
cloud-safety/, wired in hooks/claude-code.json), approved by the owner on
2026-12-09:

- no-disable-scheduled-task.py refuses switching off a scheduled task, which
  an agent cannot switch back on;
- no-secret-env-vars.py refuses a secret-looking variable in a Claude cloud
  environment, which every session in it can read.

Each rule is shown both blocking and allowing, plus the wiring and the
fail-open path. The value of a refused variable must never be printed.

Run with the repo's runner, never as a plain script:
    python3 -m pytest scripts/test_cloud_safety_hooks.py -q
"""

import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "adam-anything-anywhere"
HOOKS = PLUGIN / "hooks"
DIR = HOOKS / "cloud-safety"
DISABLE = DIR / "no-disable-scheduled-task.py"
SECRETS = DIR / "no-secret-env-vars.py"
CLAUDE_CODE_JSON = HOOKS / "claude-code.json"
BLOCK = 2


def run(script: Path, event) -> subprocess.CompletedProcess:
    data = event if isinstance(event, str) else json.dumps(event)
    return subprocess.run([sys.executable, str(script)], input=data,
                          capture_output=True, text=True, timeout=30)


# ---------------------------------------------------------------- wiring

def pre_tool_use_groups():
    return json.loads(CLAUDE_CODE_JSON.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]


def scripts_for(tool: str):
    """Hook scripts Claude Code would run for `tool` (matchers are regexes)."""
    hit = []
    for group in pre_tool_use_groups():
        if re.search(group["matcher"], tool):
            for handler in group["hooks"]:
                hit.append(Path(shlex.split(handler["command"])[-1]).name)
    return hit


def test_handlers_are_claude_only_python_commands_with_a_timeout():
    for group in pre_tool_use_groups():
        for handler in group["hooks"]:
            assert handler["type"] == "command"
            assert handler["timeout"] == 10
            assert not {"if", "args", "shell", "commandWindows"} & set(handler), handler
            words = shlex.split(handler["command"])
            assert words[:2] == ["/usr/bin/env", "python3"]
            assert words[2].startswith("${CLAUDE_PLUGIN_ROOT}/hooks/cloud-safety/")
            assert (HOOKS / words[2].split("/hooks/", 1)[1]).is_file()


def test_codex_never_loads_them():
    assert "cloud-safety" not in (HOOKS / "hooks.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("tool,expected", [
    ("mcp__claude-code-remote__update_trigger",
     ["no-disable-scheduled-task.py", "no-secret-env-vars.py"]),
    ("mcp__Claude_Code_Remote__update_trigger",
     ["no-disable-scheduled-task.py", "no-secret-env-vars.py"]),
    ("RemoteTrigger", ["no-disable-scheduled-task.py"]),
    ("mcp__claude-code-remote__create_environment", ["no-secret-env-vars.py"]),
    ("mcp__claude-code-remote__update_environment", ["no-secret-env-vars.py"]),
    ("mcp__claude-code-remote__delete_trigger", []),
    ("mcp__claude-code-remote__pause_this_routine", []),
    ("mcp__claude-code-remote__create_trigger", []),
    ("mcp__claude-code-remote__get_environment", []),
    ("Bash", []),
])
def test_matchers_reach_only_the_tools_meant(tool, expected):
    assert scripts_for(tool) == expected


# ---------------------------------------------------------------- disable rule

UPDATE = "mcp__claude-code-remote__update_trigger"


@pytest.mark.parametrize("event", [
    {"tool_name": UPDATE, "tool_input": {"trigger_id": "trig_x", "enabled": False}},
    {"tool_name": UPDATE, "tool_input": {"trigger_id": "trig_x", "enabled": "false"}},
    {"tool_name": "mcp__other-server__update_trigger", "tool_input": {"enabled": False}},
    {"tool_name": "RemoteTrigger",
     "tool_input": {"action": "update", "trigger_id": "trig_x", "body": {"enabled": False}}},
    {"tool_name": "RemoteTrigger", "tool_input": {"__unparsedToolInput": {
        "raw": json.dumps({"action": "update", "body": {"enabled": False}})}}},
])
def test_disabling_a_task_is_blocked(event):
    proc = run(DISABLE, event)
    assert proc.returncode == BLOCK
    assert "cannot switch it back on" in proc.stderr
    assert "ask Adam to pause it" in proc.stderr


@pytest.mark.parametrize("event", [
    {"tool_name": UPDATE, "tool_input": {"trigger_id": "trig_x", "enabled": True}},
    {"tool_name": UPDATE, "tool_input": {"trigger_id": "trig_x", "prompt": "new text"}},
    {"tool_name": "RemoteTrigger", "tool_input": {"action": "update", "body": {"enabled": True}}},
    {"tool_name": "RemoteTrigger", "tool_input": {"action": "create", "body": {"enabled": False}}},
    {"tool_name": "RemoteTrigger", "tool_input": {"action": "run", "trigger_id": "trig_x"}},
    {"tool_name": "mcp__claude-code-remote__delete_trigger", "tool_input": {"trigger_id": "t"}},
    {"tool_name": "mcp__claude-code-remote__pause_this_routine", "tool_input": {}},
    {"tool_name": UPDATE, "tool_input": "not an object"},
])
def test_other_trigger_calls_are_allowed(event):
    proc = run(DISABLE, event)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == ""


# ---------------------------------------------------------------- secrets rule

ENV_TOOLS = ["mcp__claude-code-remote__create_environment",
             "mcp__claude-code-remote__update_environment", UPDATE]

# Invented values in each known shape; none is a real credential.
SHAPED_VALUES = [
    "sk-ant-api03-" + "x" * 30,
    "ghp_" + "A1b2C3d4E5" * 3,
    "gho_" + "A1b2C3d4E5" * 3,
    "github_pat_" + "A1b2C3d4E5" * 3,
    "AKIA" + "ABCDEFGHIJKLMNOP",
    "-----BEGIN OPENSSH PRIVATE KEY-----\nabc",
    "xoxb-" + "1234567890-" * 2 + "abc",
    "postgres" + "://app:" + "not-real" + "@db.example.com:5432/app",
    "postgresql+psycopg" + "://app:" + "not-real" + "@db.example.com/app",
    "mongodb+srv" + "://app:" + "not-real" + "@db.example.com/app",
    "redis" + "://:" + "not-real" + "@cache.example.com:6379/0",
]


def env_event(tool, variables):
    return {"tool_name": tool, "tool_input": {"set_environment_variables": variables}}


@pytest.mark.parametrize("tool", ENV_TOOLS)
@pytest.mark.parametrize("name", [
    "GITHUB_TOKEN", "my_secret", "DB_PASSWORD", "SMTP_PASSWD", "OPENAI_API_KEY",
    "APIKEY", "AWS_ACCESS_KEY_ID", "PRIVATE_KEY_PATH", "SERVICE_CREDENTIALS",
    "DEPLOY_PEM", "SIGNING_KEY", "key", "GH_PAT", "github_pat", "PAT_FOR_CI"])
def test_a_secret_looking_name_is_blocked(tool, name):
    proc = run(SECRETS, env_event(tool, {"LOG_LEVEL": "debug", name: "plain-value-123"}))
    assert proc.returncode == BLOCK
    assert "Actions secret" in proc.stderr
    assert name in proc.stderr
    assert "plain-value-123" not in proc.stderr and "plain-value-123" not in proc.stdout


@pytest.mark.parametrize("value", SHAPED_VALUES)
def test_a_secret_shaped_value_is_blocked_and_never_printed(value):
    proc = run(SECRETS, env_event(ENV_TOOLS[0], {"INNOCENT_NAME": value}))
    assert proc.returncode == BLOCK
    assert "INNOCENT_NAME" in proc.stderr
    for part in value.split("\n"):
        assert part[:12] not in proc.stderr and part[:12] not in proc.stdout


@pytest.mark.parametrize("tool", ENV_TOOLS)
def test_plain_configuration_is_allowed(tool):
    proc = run(SECRETS, env_event(tool, {
        "LOG_LEVEL": "debug", "NODE_ENV": "production", "KEYBOARD_LAYOUT": "us",
        "MONKEY_COUNT": "3", "TEMPERATURE": "0.2", "REGION": "us-east-1",
        "PATH": "/usr/bin", "REPO_PATH": "/srv/app", "PATTERN": "a.*", "GIT_PATCH": "1",
        "DATABASE_URL": "postgres://db.example.com:5432/app?contact=a@example.com",
        "DB_USER_URL": "postgres://app@db.example.com/app",
        "DB_TEMPLATE": "postgres://app:${DB_PASS}@db.example.com/app",
        "CACHE_URL": "redis://cache.example.com:6379?client=a@b",
        "SLACK_PREFIX": "xoxb-",
        "DOCS_URL": "https://example.com:8443/a@b"}))
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize("event", [
    {"tool_name": ENV_TOOLS[1], "tool_input": {"unset_environment_variables": ["API_TOKEN"]}},
    {"tool_name": ENV_TOOLS[1], "tool_input": {"add_allowed_hosts": ["example.com"]}},
    {"tool_name": "Bash", "tool_input": {"set_environment_variables": {"API_TOKEN": "x"}}},
    {"tool_name": ENV_TOOLS[0], "tool_input": {"set_environment_variables": ["API_TOKEN"]}},
])
def test_calls_that_set_no_variables_are_allowed(event):
    assert run(SECRETS, event).returncode == 0


def test_a_refused_name_is_printed_inert():
    proc = run(SECRETS, env_event(ENV_TOOLS[0], {"X_TOKEN\n$(touch /tmp/x)": "v"}))
    assert proc.returncode == BLOCK
    assert "\n$(" not in proc.stderr and "$(" not in proc.stderr


# ---------------------------------------------------------------- fail open

@pytest.mark.parametrize("script", [DISABLE, SECRETS])
@pytest.mark.parametrize("data", ["", "{not json", "[1, 2]", "null"])
def test_unparseable_or_odd_input_fails_open(script, data):
    proc = run(script, data)
    assert proc.returncode == 0
    assert proc.stdout == ""


@pytest.mark.skipif(shutil.which("python3") is None, reason="needs python3 on PATH")
def test_scripts_run_under_the_wired_interpreter():
    proc = subprocess.run(["python3", str(DISABLE)], input=json.dumps(
        {"tool_name": UPDATE, "tool_input": {"enabled": False}}),
        capture_output=True, text=True, timeout=30)
    assert proc.returncode == BLOCK
