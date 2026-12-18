"""scripts/plugin_runtime_cleanup.py and the workflow that runs it (#232, item B5).

The cleanup may cancel only plugin-runtime-review runs that can no longer decide
the required `plugin-runtime-approval` context. Every condition in
select_superseded has a test that breaks it alone; main() is driven through a
fake API so the order of its reads (the live head after the listing) and its
failure paths are pinned without the network.
"""

import ast
import sys
import urllib.error
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plugin_runtime_cleanup as prc  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "plugin-runtime-review-cleanup.yml"

HEAD_REPO, HEAD_REF = "Example/registry", "claude/some-change"
OLD, PUSHED, LIVE = "a" * 40, "b" * 40, "c" * 40
OWN_ID, OWN_AT = 900, "2026-12-14T18:00:00Z"


def run(run_id, sha=OLD, created="2026-12-14T17:00:00Z", **over):
    base = {"id": run_id, "event": "pull_request_target", "path": prc.GATE_PATH,
            "status": "waiting", "head_repository": {"full_name": HEAD_REPO},
            "head_branch": HEAD_REF, "head_sha": sha, "created_at": created}
    base.update(over)
    return base


def select(runs, event_sha=PUSHED, live_sha=PUSHED):
    return prc.select_superseded(runs, head_repo=HEAD_REPO, head_ref=HEAD_REF,
                                 event_sha=event_sha, live_sha=live_sha,
                                 own_run_id=OWN_ID, own_created_at=OWN_AT)


def test_a_waiting_run_on_an_earlier_head_is_cancelled():
    assert select([run(1)]) == [1]


@pytest.mark.parametrize("override", [
    {"head_sha": PUSHED},                                   # the pushed head
    {"created_at": OWN_AT},                                 # not strictly older
    {"created_at": "2026-12-14T18:00:01Z"},                 # a later push's run
    {"status": "completed"},
    {"status": "in_progress"},
    {"event": "pull_request"},
    {"path": ".github/workflows/ci.yml"},
    {"head_branch": "claude/another-change"},
    {"head_repository": {"full_name": "Fork/registry"}},
    {"head_repository": None},
    {"created_at": None},
    {"id": OWN_ID},
], ids=lambda o: next(iter(o)) + "=" + str(next(iter(o.values())))[:20])
def test_a_run_that_fails_any_one_condition_is_kept(override):
    assert select([run(1, **override)]) == []


def test_the_live_head_is_kept_even_when_the_push_moved_away_from_it():
    """A force-push back to an older sha makes that sha live again: its run
    decides the context and must survive, though the event named another sha."""
    assert select([run(1, sha=LIVE)], event_sha=PUSHED, live_sha=LIVE) == []
    assert select([run(1, sha=LIVE)], event_sha=PUSHED, live_sha=PUSHED) == [1]


def test_runs_are_cancelled_oldest_first():
    runs = [run(3, created="2026-12-14T17:30:00Z"), run(2, created="2026-12-14T16:00:00Z")]
    assert select(runs) == [2, 3]


class FakeApi:
    def __init__(self, runs, live_sha=PUSHED, fail=None, cancel_codes=None):
        self.runs, self.live_sha, self.fail = runs, live_sha, fail
        self.cancel_codes = cancel_codes or {}
        self.calls = []

    def __call__(self, method, path, token):
        self.calls.append((method, path))
        if self.fail and self.fail in path:
            raise urllib.error.HTTPError(path, 502, "bad gateway", {}, None)
        if path.endswith(f"/actions/runs/{OWN_ID}"):
            return {"id": OWN_ID, "created_at": OWN_AT}
        if "/workflows/" in path:
            return {"workflow_runs": self.runs}
        if "/pulls/" in path:
            return {"head": {"sha": self.live_sha}}
        if path.endswith("/cancel") or path.endswith("/force-cancel"):
            code = self.cancel_codes.get(int(path.split("/")[-2]))
            if code:
                raise urllib.error.HTTPError(path, code, "nope", {}, None)
            return None
        raise AssertionError(path)


ENV = {"REPO": "Example/registry", "GH_TOKEN": "x", "PR_NUMBER": "7", "RUN_ID": str(OWN_ID),
       "HEAD_REPO": HEAD_REPO, "HEAD_REF": HEAD_REF, "EVENT_SHA": PUSHED}


def test_main_reads_the_live_head_after_listing_and_cancels_only_superseded_runs(monkeypatch):
    api = FakeApi([run(1), run(2, sha=PUSHED), run(3, sha=LIVE)], live_sha=LIVE)
    monkeypatch.setattr(prc, "_api", api)
    assert prc.main(ENV) == 0
    order = [p for _, p in api.calls]
    listing = next(i for i, p in enumerate(order) if "/workflows/" in p)
    pull = next(i for i, p in enumerate(order) if "/pulls/" in p)
    assert listing < pull, order
    assert [p for m, p in api.calls if m == "POST"] == [
        "/repos/Example/registry/actions/runs/1/force-cancel"], (
        "a run waiting at the approval gate ignores a plain cancel; only "
        "force-cancel ends it")


@pytest.mark.parametrize("fail", ["/workflows/", "/pulls/", f"/actions/runs/{OWN_ID}"])
def test_main_cancels_nothing_when_it_cannot_read(monkeypatch, fail):
    api = FakeApi([run(1)], fail=fail)
    monkeypatch.setattr(prc, "_api", api)
    assert prc.main(ENV) == 1
    assert not [c for c in api.calls if c[0] == "POST"]


def test_a_run_that_finished_meanwhile_is_not_a_failure(monkeypatch):
    monkeypatch.setattr(prc, "_api", FakeApi([run(1)], cancel_codes={1: 409}))
    assert prc.main(ENV) == 0


def test_a_cancel_the_api_refuses_fails_the_job(monkeypatch):
    monkeypatch.setattr(prc, "_api", FakeApi([run(1)], cancel_codes={1: 403}))
    assert prc.main(ENV) == 1


def test_main_refuses_malformed_input(monkeypatch):
    monkeypatch.setattr(prc, "_api", FakeApi([run(1)]))
    assert prc.main({**ENV, "RUN_ID": "not-a-number"}) == 2


def test_the_workflow_runs_only_on_synchronize_with_the_least_it_needs():
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    on = doc.get("on", doc.get(True))
    assert on == {"pull_request_target": {"types": ["synchronize"]}}, (
        "a new trigger needs repo-settings' Actions policy for this file first, and "
        "`closed` or `reopened` could cancel a run on the current head")
    assert doc["permissions"] == {"contents": "read", "pull-requests": "read",
                                  "actions": "write"}
    (job,) = doc["jobs"].values()
    assert "permissions" not in job and "concurrency" not in job and "concurrency" not in doc
    checkout = next(s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/checkout@"))
    assert checkout.get("with") == {"persist-credentials": False}, (
        "check out the base branch only: nothing from the pull request may run here")
    for step in job["steps"]:
        assert "${{" not in step.get("run", ""), "pass event data through env, never into run"
    (script,) = [s for s in job["steps"] if "run" in s]
    assert script["run"] == "python3 scripts/plugin_runtime_cleanup.py"
    assert set(script["env"]) == {"GH_TOKEN", "REPO", "PR_NUMBER", "RUN_ID",
                                  "HEAD_REPO", "HEAD_REF", "EVENT_SHA"}


def test_the_script_logs_no_event_text_or_token():
    """It logs run ids, counts and status codes only: the branch name, the
    shas, the repository names and the token stay out of a public log. Parsed,
    not scanned: every argument of every log.* call is checked for a name that
    holds event data."""
    tree = ast.parse((REPO_ROOT / "scripts" / "plugin_runtime_cleanup.py").read_text(encoding="utf-8"))
    banned = {"head_ref", "head_repo", "event_sha", "live_sha", "token", "repo", "env", "own", "runs"}
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
             and n.func.value.id == "log"]
    assert calls
    def names(node):
        # A count is fine: len(runs) prints a number, never what runs holds.
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len":
            return set()
        found = {node.id} if isinstance(node, ast.Name) else set()
        for child in ast.iter_child_nodes(node):
            found |= names(child)
        return found

    for call in calls:
        used = set().union(*(names(arg) for arg in call.args))
        assert not used & banned, (ast.unparse(call), used & banned)
