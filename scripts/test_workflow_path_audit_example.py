"""The always-run + early-skip example in workflow-path-audit's SKILL.md.

Agents copy that example into required checks, so a hole in it reports a check
green without running it. These tests take the "Detect salient changes" step
from the SKILL.md itself and run it against a temporary git repository.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from markdown_it import MarkdownIt

SKILL = (
    Path(__file__).resolve().parent.parent
    / "plugins/adam-coding-anywhere/skills/workflow-path-audit/SKILL.md"
)
PIN_PLACEHOLDER = "<the repo's pin form: a locked exact tag, or a full SHA in a legacy repo>"
REGEX_PLACEHOLDER = "<salient regex here>"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None,
    reason="the step runs in bash on a Linux runner",
)


def detect_step() -> str:
    """The `run:` script of the example's step with `id: salient`."""
    scripts = []
    for token in MarkdownIt().parse(SKILL.read_text(encoding="utf-8")):
        if token.type != "fence" or token.info.strip() != "yaml":
            continue
        if PIN_PLACEHOLDER not in token.content:
            continue
        doc = yaml.safe_load(token.content.replace(PIN_PLACEHOLDER, "v0"))
        for job in doc["jobs"].values():
            scripts += [s["run"] for s in job["steps"] if s.get("id") == "salient"]
    assert len(scripts) == 1, "expected one example step with `id: salient`"
    assert scripts[0].count(REGEX_PLACEHOLDER) == 1
    return scripts[0]


class Repo:
    """A repository with one commit: `src/a.py` and `docs/guide.md`."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")
        self.write("src/a.py", "".join(f"line {n}\n" for n in range(20)))
        self.write("docs/guide.md", "guide\n")
        self.base = self.commit()

    def git(self, *args: str) -> str:
        config = ("user.name=t", "user.email=t@example.com", "core.hooksPath=/dev/null")
        flags = [flag for item in config for flag in ("-c", item)]
        return subprocess.run(
            ["git", *flags, *args], cwd=self.root, check=True, capture_output=True, text=True
        ).stdout.strip()

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def gate(self, event: str = "pull_request", base: str | None = None, regex: str = "src/") -> str:
        """Run the step for base..HEAD and return its one output line."""
        base = self.base if base is None else base
        head = self.git("rev-parse", "HEAD")
        output = self.root.parent / "output"
        output.write_text("")
        pull, push = (base, head), ("", "")
        if event == "push":
            pull, push = push, pull
        env = {
            **os.environ,
            "GITHUB_OUTPUT": str(output),
            "EVENT_NAME": event,
            "PR_BASE": pull[0],
            "PR_HEAD": pull[1],
            "PUSH_BEFORE": push[0],
            "PUSH_AFTER": push[1],
        }
        script = detect_step().replace(REGEX_PLACEHOLDER, regex)
        done = subprocess.run(
            ["bash", "-e", "-c", script], cwd=self.root, env=env, capture_output=True, text=True
        )
        assert done.returncode == 0, done.stderr
        return output.read_text().strip()


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    root = tmp_path / "repo"
    root.mkdir()
    return Repo(root)


@pytest.mark.parametrize("event", ["pull_request", "push"])
@pytest.mark.parametrize(
    ("path", "expected"), [("src/b.py", "run=true"), ("docs/new.md", "run=false")]
)
def test_judges_the_changed_paths(repo: Repo, event: str, path: str, expected: str) -> None:
    repo.write(path, "new\n")
    repo.commit()
    assert repo.gate(event) == expected


def test_a_file_moved_out_of_a_salient_directory_runs(repo: Repo) -> None:
    repo.git("mv", "src/a.py", "docs/a.md")
    repo.commit()
    assert repo.gate() == "run=true"


def test_a_non_ascii_salient_path_runs(repo: Repo) -> None:
    repo.write("src/\u00e9.py", "new\n")
    repo.commit()
    assert repo.gate() == "run=true"


def test_a_broken_pattern_runs_in_full(repo: Repo) -> None:
    repo.write("docs/new.md", "new\n")
    repo.commit()
    assert repo.gate(regex="src/|[") == "run=true"


@pytest.mark.parametrize("base", ["", "0" * 40, "1" * 40])
def test_an_unreadable_push_range_runs_in_full(repo: Repo, base: str) -> None:
    repo.write("docs/new.md", "new\n")
    repo.commit()
    assert repo.gate("push", base=base) == "run=true"
