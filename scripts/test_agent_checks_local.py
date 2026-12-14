"""This repo's own agent-checks, `.agent-checks/local.sh` (issue 232, item B3).

At pre-push it runs the `consistency` job's lock and version checks; on every
other event it must exit 0 and print nothing, because the required
`agent-checks` CI job calls it with `ci` and has no PyYAML.

Hermetic: each test builds a throwaway git repo holding a copy of local.sh
and stub check scripts whose exit code and output the test chooses, and puts
a stub `yaml` module (or one that fails to import) on PYTHONPATH.

Run: python3 -m pytest scripts/test_agent_checks_local.py -q
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
LOCAL = REPO / ".agent-checks" / "local.sh"
CI = REPO / ".github" / "workflows" / "ci.yml"

if os.name == "nt":
    _git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
    BASH = str(_git_bash) if _git_bash.exists() else None
else:
    BASH = shutil.which("bash")

needs_bash = pytest.mark.skipif(BASH is None, reason="needs bash (Git Bash on Windows)")

# A stub check: exits with STUB_<NAME>_RC and prints STUB_<NAME>_OUT.
STUB = """\
import os, sys
name = {name!r}
out = os.environ.get("STUB_" + name + "_OUT", "")
if out:
    print(out, file=sys.stderr)
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(name + " " + " ".join(sys.argv[1:]) + "\\n")
sys.exit(int(os.environ.get("STUB_" + name + "_RC", "0")))
"""


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".agent-checks").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "plugins" / "bundle").mkdir(parents=True)
    shutil.copyfile(LOCAL, repo / ".agent-checks" / "local.sh")
    (repo / "scripts" / "generate_skills_lock.py").write_text(
        STUB.replace("{name!r}", "'LOCK'"), encoding="utf-8")
    (repo / "scripts" / "check_plugin_versions.py").write_text(
        STUB.replace("{name!r}", "'VERSIONS'"), encoding="utf-8")
    (repo / "plugins" / "bundle" / "SKILL.md").write_text("x\n", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "add", "-A")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "commit", "-q", "-m", "base")
    # A remote-tracking default branch for the version check's merge base.
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo


def _yaml_dir(tmp_path, importable=True):
    d = tmp_path / ("yaml-ok" if importable else "yaml-broken")
    d.mkdir(exist_ok=True)
    (d / "yaml.py").write_text(
        "" if importable else "raise ImportError('no PyYAML here')\n",
        encoding="utf-8")
    return d


def run_local(repo, tmp_path, event="pre-push", rev=None, importable=True, **stub):
    log = tmp_path / "stub.log"
    log.write_text("", encoding="utf-8")
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("STUB_", "AGENT_CHECKS_", "PYTHON"))}
    env.update({
        "AGENT_CHECKS_REV": head if rev is None else rev,
        "AGENT_CHECKS_PYTHON": sys.executable,
        "PYTHONPATH": str(_yaml_dir(tmp_path, importable)),
        "STUB_LOG": str(log),
        **{f"STUB_{k}": str(v) for k, v in stub.items()},
    })
    proc = subprocess.run([BASH, ".agent-checks/local.sh", event], cwd=str(repo),
                          env=env, capture_output=True, text=True, check=False)
    return proc, log.read_text(encoding="utf-8").split()


@needs_bash
@pytest.mark.parametrize("event", ["ci", "pre-commit", "tree", "", "something-new"])
def test_every_event_but_pre_push_exits_zero_and_prints_nothing(repo, tmp_path, event):
    proc, calls = run_local(repo, tmp_path, event=event, importable=False,
                            LOCK_RC=1, VERSIONS_RC=1)
    assert (proc.returncode, proc.stdout, proc.stderr, calls) == (0, "", "", [])


@needs_bash
def test_pre_push_runs_all_three_checks_and_passes_when_they_pass(repo, tmp_path):
    proc, calls = run_local(repo, tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "--check" in calls and "--check-current" in calls and "--base" in calls


@needs_bash
def test_pre_push_refuses_a_stale_lock(repo, tmp_path):
    proc, _ = run_local(repo, tmp_path, LOCK_RC=1,
                        LOCK_OUT="FAIL: the working tree no longer matches the pinned ref")
    assert proc.returncode == 1
    assert "no longer matches" in proc.stderr and "--repin" in proc.stderr


@needs_bash
def test_pre_push_refuses_a_bundle_whose_version_did_not_move(repo, tmp_path):
    proc, _ = run_local(repo, tmp_path, VERSIONS_RC=1, VERSIONS_OUT="FAIL: bundle unchanged version")
    assert proc.returncode == 1 and "bundle unchanged version" in proc.stderr


@needs_bash
def test_a_missing_pinned_commit_is_a_skip_not_a_refusal(repo, tmp_path):
    proc, _ = run_local(repo, tmp_path, LOCK_RC=1,
                        LOCK_OUT="ERROR: cannot resolve ref 'abc' in /x: unknown revision")
    assert proc.returncode == 0, proc.stderr
    assert "skipped" in proc.stderr and "shallow clone" in proc.stderr


@needs_bash
@pytest.mark.parametrize("why", ["rev-is-not-head", "dirty-tracked", "untracked-plugin", "no-pyyaml"])
def test_pre_push_skips_with_a_notice_when_its_answer_could_be_wrong(repo, tmp_path, why):
    rev = None
    importable = True
    if why == "rev-is-not-head":
        rev = "0" * 40
    elif why == "dirty-tracked":
        (repo / "plugins" / "bundle" / "SKILL.md").write_text("changed\n", encoding="utf-8")
    elif why == "untracked-plugin":
        (repo / "plugins" / "bundle" / "new.md").write_text("new\n", encoding="utf-8")
    else:
        importable = False
    proc, calls = run_local(repo, tmp_path, rev=rev, importable=importable,
                            LOCK_RC=1, VERSIONS_RC=1)
    assert proc.returncode == 0, proc.stderr
    assert "skipped the lock and version checks" in proc.stderr
    assert calls == []


@needs_bash
def test_an_untracked_file_outside_plugins_does_not_skip(repo, tmp_path):
    (repo / "notes.txt").write_text("scratch\n", encoding="utf-8")
    proc, calls = run_local(repo, tmp_path, LOCK_RC=1)
    assert proc.returncode == 1 and calls, proc.stderr


def test_local_sh_runs_the_same_commands_as_the_consistency_job():
    """If ci.yml's consistency job changes a lock or version command, this file
    must change with it, or pre-push checks something CI no longer does."""
    steps = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["consistency"]["steps"]
    runs = [s["run"] for s in steps if "run" in s]
    text = LOCAL.read_text(encoding="utf-8")
    wanted = [r for r in runs if "generate_skills_lock.py --check" in r
              or "check_plugin_versions.py" in r]
    assert len(wanted) == 3, wanted
    for run in wanted:
        command = run.replace("python3 ", "", 1).split(' "$')[0]
        assert command in text, f"{command!r} from ci.yml is not in local.sh"
